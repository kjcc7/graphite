"""Zestawienia miesięczne, dane pulpitu i eksport CSV."""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import schedule
from .config import Settings
from .models import Employee, Punch, Shift
from .worktime import DayResult, analyze_day, is_at_work, rate_on, to_grosze, workday

WEEKDAYS = ["pn", "wt", "śr", "cz", "pt", "so", "nd"]
STATUS_LABELS = {"ok": "OK", "review": "Do weryfikacji", "in_progress": "W pracy", "empty": ""}


def month_bounds(month: str) -> tuple[date, date]:
    first = datetime.strptime(month, "%Y-%m").date()
    if first.year < 2000 or first.year > 2100:
        raise ValueError("Rok poza zakresem")
    return first, (first + timedelta(days=32)).replace(day=1)


def load_punches(
    db: Session, settings: Settings, first: date, end: date, employee_id: int | None = None
) -> dict[tuple[int, date], list[Punch]]:
    """Odbicia (także usunięte) z dni [first, end), pogrupowane wg pracownika i doby."""
    shift = timedelta(hours=settings.day_start_hour)
    query = select(Punch).where(
        Punch.timestamp >= datetime.combine(first, time()) + shift,
        Punch.timestamp < datetime.combine(end, time()) + shift,
    )
    if employee_id is not None:
        query = query.where(Punch.employee_id == employee_id)
    grouped: dict[tuple[int, date], list[Punch]] = defaultdict(list)
    for punch in db.scalars(query.order_by(Punch.timestamp, Punch.id)):
        grouped[punch.employee_id, workday(punch.timestamp, settings.day_start_hour)].append(punch)
    return grouped


def analyze(punches: list[Punch], employee: Employee, settings: Settings, day: date) -> DayResult:
    return analyze_day(
        [p for p in punches if not p.deleted],
        mode=settings.pairing_mode,
        duplicate_window=settings.duplicate_window_seconds,
        tz=ZoneInfo(settings.timezone),
        is_today=day == workday(settings.now(), settings.day_start_hour),
    )


def punch_dict(punch: Punch, ignored: bool = False) -> dict:
    return {
        "id": punch.id,
        "timestamp": punch.timestamp.isoformat(),
        "device_timestamp": punch.device_timestamp.isoformat() if punch.device_timestamp else None,
        "source": punch.source,
        "punch_code": punch.punch_code,
        "direction": punch.direction,
        "edited": punch.edited,
        "deleted": punch.deleted,
        "ignored": ignored,
    }


def _rates(employee: Employee) -> list[tuple[date, int]]:
    return [(r.valid_from, r.grosze) for r in employee.rates]


def employee_dict(employee: Employee, settings: Settings) -> dict:
    return {
        "id": employee.id,
        "device_user_id": employee.device_user_id,
        "name": employee.name,
        "device_name": employee.device_name,
        "custom_name": employee.custom_name,
        "card_number": employee.card_number,
        "rate_grosze": rate_on(_rates(employee), settings.now().date()),
        "rates": [
            {"id": r.id, "valid_from": r.valid_from.isoformat(), "grosze": r.grosze}
            for r in employee.rates
        ],
        "active": employee.active,
        "on_device": employee.on_device,
    }


def _monthly(
    employee: Employee, settings: Settings, first: date, end: date,
    grouped: dict[tuple[int, date], list[Punch]],
    shifts: dict[tuple[int, date], Shift], synced_until: datetime | None,
) -> dict:
    days = []
    rates = _rates(employee) if settings.show_amounts else []
    used_rates: list[int] = []
    earned = 0  # minuty × grosze; zaokrąglamy dopiero sumę
    totals = {"worked_minutes": 0, "days_worked": 0, "days_to_review": 0}
    for offset in range((end - first).days):
        day = first + timedelta(days=offset)
        punches = grouped.get((employee.id, day), [])
        result = analyze(punches, employee, settings, day)
        shift = shifts.get((employee.id, day))
        if (shift and not shift.absent and not result.pairs
                and synced_until and synced_until > schedule.ends_at(shift, settings.day_start_hour)):
            result.status = "review"
            result.alerts.append(f"Brak odbić, w grafiku: {schedule.hours_label(shift)}")
        rate = rate_on(rates, day)
        amount = None
        if rate is not None and result.pairs:
            amount = to_grosze(result.worked_minutes * rate)
            earned += result.worked_minutes * rate
            if rate not in used_rates:
                used_rates.append(rate)
        ignored = set(result.ignored_ids)
        by_id = {p.id: punch_dict(p, p.id in ignored) for p in punches}
        days.append({
            "date": day.isoformat(),
            "weekday": WEEKDAYS[day.weekday()],
            "weekend": day.weekday() >= 5,
            "pairs": [
                {"start": by_id[p.start.id] if p.start else None,
                 "end": by_id[p.end.id] if p.end else None}
                for p in result.pairs
            ],
            "punches": list(by_id.values()),
            "worked_minutes": result.worked_minutes,
            "amount_grosze": amount,
            "shift": schedule.shift_dict(shift) if shift else None,
            "status": result.status,
            "alerts": result.alerts,
            "manual": any(p.edited or p.deleted or p.source == "manual" for p in punches),
        })
        totals["worked_minutes"] += result.worked_minutes
        totals["days_worked"] += bool(result.pairs)
        totals["days_to_review"] += result.status == "review"
    totals["amount_grosze"] = to_grosze(earned) if rates else None
    return {
        "employee": employee_dict(employee, settings),
        "month_rates": used_rates,
        "month": f"{first:%Y-%m}",
        "days": days,
        "totals": totals,
    }


def monthly_report(db: Session, settings: Settings, employee: Employee, month: str) -> dict:
    first, end = month_bounds(month)
    return _monthly(employee, settings, first, end,
                    load_punches(db, settings, first, end, employee.id),
                    schedule.load(db, first, end, employee.id), schedule.synced_until(db))


def all_reports(db: Session, settings: Settings, month: str) -> list[dict]:
    """Raporty aktywnych pracowników oraz nieaktywnych, którzy w tym miesiącu pracowali."""
    first, end = month_bounds(month)
    grouped = load_punches(db, settings, first, end)
    shifts, known = schedule.load(db, first, end), schedule.synced_until(db)
    with_punches = {employee_id for employee_id, _ in grouped}
    employees = [e for e in db.scalars(select(Employee)) if e.active or e.id in with_punches]
    employees.sort(key=lambda e: e.name.casefold())
    return [_monthly(e, settings, first, end, grouped, shifts, known) for e in employees]


def presence(db: Session, settings: Settings) -> list[dict]:
    today = workday(settings.now(), settings.day_start_hour)
    grouped = load_punches(db, settings, today, today + timedelta(days=1))
    employees = {e.id: e for e in db.scalars(select(Employee))}
    rows = []
    for (employee_id, day), punches in grouped.items():
        result = analyze(punches, employees[employee_id], settings, day)
        if not result.pairs:
            continue
        first, last = result.pairs[0], result.pairs[-1]
        rows.append({
            "employee_id": employee_id,
            "name": employees[employee_id].name,
            "first": (first.start or first.end).timestamp.isoformat(),
            "last": (last.end or last.start).timestamp.isoformat(),
            "at_work": is_at_work(result),
            "status": result.status,
        })
    return sorted(rows, key=lambda r: (not r["at_work"], r["name"].casefold()))


# --- CSV -------------------------------------------------------------------
def hhmm(minutes: int) -> str:
    return f"{minutes // 60}:{minutes % 60:02d}"


def _decimal(minutes: int) -> str:
    return f"{minutes / 60:.2f}".replace(".", ",")


def money(grosze: int | None) -> str:
    return "" if grosze is None else f"{grosze // 100},{grosze % 100:02d}"


def _safe(text: str) -> str:
    """Nazwisko zaczynające się od = + - @ Excel potraktowałby jak formułę."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _clock(punch: dict | None, day: str) -> str:
    if punch is None:
        return "BRAK"
    ts = datetime.fromisoformat(punch["timestamp"])
    suffix = "" if ts.date().isoformat() == day else " (+1)"
    manual = "*" if punch["edited"] or punch["source"] == "manual" else ""
    return f"{ts:%H:%M}{suffix}{manual}"


def has_amounts(reports: list[dict]) -> bool:
    return any(r["totals"]["amount_grosze"] is not None for r in reports)


def to_csv(reports: list[dict]) -> bytes:
    """Separator „;”, przecinek dziesiętny, CRLF i UTF-8 z BOM – format polskiego Excela."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    paid = has_amounts(reports)
    writer.writerow([
        "ID", "Pracownik", "Data", "Dzień", "Wejścia i wyjścia",
        "Czas pracy (g:mm)", "Czas pracy (godz.)",
        *(["Kwota (zł)"] if paid else []), "Status", "Uwagi",
    ])
    for report in reports:
        ident = _safe(report["employee"]["device_user_id"])
        name = _safe(report["employee"]["name"])
        for day in report["days"]:
            notes = list(day["alerts"])
            if day["manual"]:
                notes.append("Korekta ręczna")
            if day["shift"] and day["shift"]["absent"]:
                notes.append("Nieobecność w grafiku")
            spans = ", ".join(
                f"{_clock(p['start'], day['date'])} - {_clock(p['end'], day['date'])}"
                for p in day["pairs"]
            )
            worked = day["worked_minutes"]
            filled = day["status"] != "empty"
            writer.writerow([
                ident, name, day["date"], day["weekday"], spans,
                hhmm(worked) if filled else "", _decimal(worked) if filled else "",
                *([money(day["amount_grosze"])] if paid else []),
                STATUS_LABELS[day["status"]], "; ".join(notes),
            ])
        totals = report["totals"]
        writer.writerow([
            ident, name, "RAZEM", "", f"Dni z odbiciami: {totals['days_worked']}",
            hhmm(totals["worked_minutes"]), _decimal(totals["worked_minutes"]),
            *([money(totals["amount_grosze"])] if paid else []),
            f"Do weryfikacji: {totals['days_to_review']}" if totals["days_to_review"] else "OK",
            "* = godzina wpisana lub poprawiona ręcznie",
        ])
    return buffer.getvalue().encode("utf-8-sig")
