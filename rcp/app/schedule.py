"""Grafik pracy: jedna zmiana na pracownika i dzień, porównywana z odbiciami."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import Settings
from .models import Employee, Shift, SyncLog

LATE_AFTER = timedelta(minutes=10)  # po tylu minutach pulpit pokazuje „nie odbił się”


def parse_time(text: str) -> int:
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)


def label(minute: int | None) -> str | None:
    return None if minute is None else f"{minute // 60:02d}:{minute % 60:02d}"


def hours_label(shift: Shift) -> str:
    if shift.absent:
        return "nieobecność"
    if shift.start_minute is None:
        return "pracuje"
    if shift.end_minute is None:
        return f"od {label(shift.start_minute)}"
    return f"{label(shift.start_minute)}–{label(shift.end_minute)}"


def starts_at(shift: Shift) -> datetime | None:
    if shift.start_minute is None:
        return None
    return datetime.combine(shift.day, time()) + timedelta(minutes=shift.start_minute)


def ends_at(shift: Shift, day_start_hour: int) -> datetime:
    """Bez podanego końca czekamy z oceną do końca doby pracowniczej."""
    if shift.start_minute is None or shift.end_minute is None:
        return datetime.combine(shift.day, time()) + timedelta(days=1, hours=day_start_hour)
    length = (shift.end_minute - shift.start_minute) % 1440
    return starts_at(shift) + timedelta(minutes=length)


def shift_dict(shift: Shift) -> dict:
    return {
        "start": label(shift.start_minute), "end": label(shift.end_minute),
        "absent": shift.absent, "note": shift.note, "label": hours_label(shift),
    }


def load(db: Session, first: date, end: date, employee_id: int | None = None
         ) -> dict[tuple[int, date], Shift]:
    query = select(Shift).where(Shift.day >= first, Shift.day < end)
    if employee_id is not None:
        query = query.where(Shift.employee_id == employee_id)
    return {(s.employee_id, s.day): s for s in db.scalars(query)}


def synced_until(db: Session) -> datetime | None:
    """Do kiedy znamy odbicia. Bez tego awaria zegara wyglądałaby jak nieobecność wszystkich."""
    return db.scalar(select(func.max(SyncLog.finished_at)).where(SyncLog.ok))


def monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def week(db: Session, day: date) -> dict:
    first = monday(day)
    days = [first + timedelta(days=i) for i in range(7)]
    shifts = load(db, first, first + timedelta(days=7))
    planned = {employee_id for employee_id, _ in shifts}
    employees = [e for e in db.scalars(select(Employee)) if e.active or e.id in planned]
    employees.sort(key=lambda e: e.name.casefold())
    rows = []
    for employee in employees:
        own = {d: shifts[employee.id, d] for d in days if (employee.id, d) in shifts}
        rows.append({
            "id": employee.id, "name": employee.name,
            "shifts": {d.isoformat(): shift_dict(s) for d, s in own.items()},
            "days_planned": sum(not s.absent for s in own.values()),
        })
    return {
        "start": first.isoformat(), "days": [d.isoformat() for d in days],
        "previous": (first - timedelta(days=7)).isoformat(),
        "next": (first + timedelta(days=7)).isoformat(),
        "employees": rows,
        "people": [sum(1 for e in employees if (e.id, d) in shifts and not shifts[e.id, d].absent)
                   for d in days],
    }


def copy_previous_week(db: Session, day: date) -> int:
    """Kopiuje poprzedni tydzień w puste miejsca. Istniejących wpisów nie rusza."""
    first = monday(day)
    source = load(db, first - timedelta(days=7), first)
    target = load(db, first, first + timedelta(days=7))
    active = set(db.scalars(select(Employee.id).where(Employee.active)))
    added = 0
    for (employee_id, source_day), shift in source.items():
        new_day = source_day + timedelta(days=7)
        if shift.absent or employee_id not in active or (employee_id, new_day) in target:
            continue
        db.add(Shift(employee_id=employee_id, day=new_day, start_minute=shift.start_minute,
                     end_minute=shift.end_minute, absent=False, note=shift.note))
        added += 1
    return added


def today_rows(db: Session, settings: Settings, today: date, present: set[int]) -> list[dict]:
    known = synced_until(db)
    rows = []
    for (employee_id, _), shift in load(db, today, today + timedelta(days=1)).items():
        if shift.absent:
            continue
        start = starts_at(shift)  # przy elastycznych godzinach nie ma spóźnień
        late = bool(known and start and known > start + LATE_AFTER)
        state = "present" if employee_id in present else "missing" if late else "waiting"
        rows.append({"employee_id": employee_id, "name": db.get(Employee, employee_id).name,
                     "hours": hours_label(shift), "note": shift.note, "state": state,
                     "start_minute": -1 if shift.start_minute is None else shift.start_minute})
    return sorted(rows, key=lambda r: (r["start_minute"], r["name"].casefold()))
