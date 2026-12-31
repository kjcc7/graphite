"""Zestawienia miesięczne, dane pulpitu i eksport CSV."""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings
from .models import Employee, Punch
from .worktime import DayResult, analyze_day, is_at_work, workday

WEEKDAYS = ["pn", "wt", "śr", "cz", "pt", "so", "nd"]
STATUS_LABELS = {"ok": "OK", "review": "Do weryfikacji", "in_progress": "W pracy", "empty": ""}


def month_bounds(month: str) -> tuple[date, date]:
    first = datetime.strptime(month, "%Y-%m").date()
    if first.year < 2000 or first.year > 2100:
        raise ValueError("Rok poza zakresem")
    return first, (first + timedelta(days=32)).replace(day=1)


def norm_for(employee: Employee, settings: Settings) -> int | None:
    if settings.flexible_hours:
        return None
    if employee.daily_norm_minutes is None:
        return settings.default_daily_norm_minutes
    return employee.daily_norm_minutes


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
        norm_minutes=norm_for(employee, settings),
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


def employee_dict(employee: Employee, settings: Settings) -> dict:
    return {
        "id": employee.id,
        "device_user_id": employee.device_user_id,
        "name": employee.name,
        "device_name": employee.device_name,
        "custom_name": employee.custom_name,
        "card_number": employee.card_number,
        "daily_norm_minutes": employee.daily_norm_minutes,
        "effective_norm_minutes": norm_for(employee, settings),
        "active": employee.active,
        "on_device": employee.on_device,
    }


def _monthly(
    employee: Employee, settings: Settings, first: date, end: date,
    grouped: dict[tuple[int, date], list[Punch]],
) -> dict:
    days = []
    totals = {"worked_minutes": 0, "overtime_minutes": 0, "days_worked": 0, "days_to_review": 0}
    for offset in range((end - first).days):
        day = first + timedelta(days=offset)
        punches = grouped.get((employee.id, day), [])
        result = analyze(punches, employee, settings, day)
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
            "overtime_minutes": result.overtime_minutes,
            "status": result.status,
            "alerts": result.alerts,
            "manual": any(p.edited or p.deleted or p.source == "manual" for p in punches),
        })
        totals["worked_minutes"] += result.worked_minutes
        totals["overtime_minutes"] += result.overtime_minutes
        totals["days_worked"] += result.status != "empty"
        totals["days_to_review"] += result.status == "review"
    return {
        "employee": employee_dict(employee, settings),
        "month": f"{first:%Y-%m}",
        "norm_minutes": norm_for(employee, settings),
        "days": days,
        "totals": totals,
    }


def monthly_report(db: Session, settings: Settings, employee: Employee, month: str) -> dict:
    first, end = month_bounds(month)
    return _monthly(employee, settings, first, end,
                    load_punches(db, settings, first, end, employee.id))


def all_reports(db: Session, settings: Settings, month: str) -> list[dict]:
    """Raporty aktywnych pracowników oraz nieaktywnych, którzy w tym miesiącu pracowali."""
    first, end = month_bounds(month)
    grouped = load_punches(db, settings, first, end)
    with_punches = {employee_id for employee_id, _ in grouped}
    employees = [e for e in db.scalars(select(Employee)) if e.active or e.id in with_punches]
    employees.sort(key=lambda e: e.name.casefold())
    return [_monthly(e, settings, first, end, grouped) for e in employees]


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


def to_csv(reports: list[dict]) -> bytes:
    """Separator „;”, przecinek dziesiętny, CRLF i UTF-8 z BOM – format polskiego Excela."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    # Przy czasie nienormowanym kolumny nadgodzin w ogóle nie powstają.
    overtime = any(r["norm_minutes"] is not None for r in reports)
    writer.writerow([
        "ID", "Pracownik", "Data", "Dzień", "Wejścia i wyjścia",
        "Czas pracy (g:mm)", "Czas pracy (godz.)",
        *(["Nadgodziny (g:mm)", "Nadgodziny (godz.)"] if overtime else []),
        "Status", "Uwagi",
    ])
    for report in reports:
        ident = _safe(report["employee"]["device_user_id"])
        name = _safe(report["employee"]["name"])
        for day in report["days"]:
            notes = list(day["alerts"])
            if day["manual"]:
                notes.append("Korekta ręczna")
            spans = ", ".join(
                f"{_clock(p['start'], day['date'])} - {_clock(p['end'], day['date'])}"
                for p in day["pairs"]
            )
            worked, over = day["worked_minutes"], day["overtime_minutes"]
            filled = day["status"] != "empty"
            writer.writerow([
                ident, name, day["date"], day["weekday"], spans,
                hhmm(worked) if filled else "", _decimal(worked) if filled else "",
                *([hhmm(over), _decimal(over)] if filled else ["", ""])[: 2 * overtime],
                STATUS_LABELS[day["status"]], "; ".join(notes),
            ])
        totals = report["totals"]
        writer.writerow([
            ident, name, "RAZEM", "", f"Dni z odbiciami: {totals['days_worked']}",
            hhmm(totals["worked_minutes"]), _decimal(totals["worked_minutes"]),
            *[hhmm(totals["overtime_minutes"]), _decimal(totals["overtime_minutes"])][: 2 * overtime],
            f"Do weryfikacji: {totals['days_to_review']}" if totals["days_to_review"] else "OK",
            "* = godzina wpisana lub poprawiona ręcznie",
        ])
    return buffer.getvalue().encode("utf-8-sig")
