"""API i serwer panelu. Uruchomienie: python -m app"""
from __future__ import annotations

import asyncio
import base64
import binascii
import logging
import re
import secrets
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from . import excel, portal, reports, schedule, sync
from .config import ADMIN_PASSWORD, ADMIN_USER, Settings, store
from .database import get_db
from .device import DeviceError
from .models import Employee, EmployeePin, HourlyRate, Punch, PunchAudit, Shift, SyncLog
from .worktime import workday

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

STATIC = Path(__file__).parent / "static"
Db = Annotated[Session, Depends(get_db)]
Month = Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]


@asynccontextmanager
async def lifespan(_: FastAPI):
    sync.scheduler.start()
    yield
    sync.scheduler.stop()


app = FastAPI(title="RCP", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


# --- bezpieczeństwo ----------------------------------------------------------
def _authorized(request: Request) -> bool:
    scheme, _, encoded = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "basic":
        return False
    try:
        user, _, password = base64.b64decode(encoded, validate=True).decode("utf-8").partition(":")
    except (binascii.Error, UnicodeDecodeError):
        return False
    good_user = secrets.compare_digest(user.encode(), ADMIN_USER.encode())
    good_password = secrets.compare_digest(password.encode(), ADMIN_PASSWORD.encode())
    return good_user and good_password


def _cross_site(request: Request) -> bool:
    """Przeglądarka dołącza hasło Basic także do żądań z obcych stron (CSRF)."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return False
    origin = request.headers.get("origin")
    return bool(origin) and urlsplit(origin).netloc != request.headers.get("host")


# Bez hasła administratora: ikona ekranu początkowego i strona pracownika (ma własne logowanie).
PUBLIC_PATHS = {
    "/api/health", "/static/icon.png", "/static/logo.png", "/static/tailwind.css",
    "/moje", "/static/moje.js",
    "/api/moje/login", "/api/moje/logout", "/api/moje/godziny",
}


@app.middleware("http")
async def guard(request: Request, call_next):
    if _cross_site(request):
        return JSONResponse({"detail": "Żądanie z obcej strony odrzucone"}, 403)
    if request.url.path not in PUBLIC_PATHS:
        if not _authorized(request):
            if "authorization" in request.headers:
                await asyncio.sleep(1)  # spowalnia zgadywanie hasła
            return Response("Wymagane logowanie", 401,
                            {"WWW-Authenticate": 'Basic realm="RCP", charset="UTF-8"'})
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/api/health")
def health():
    return {"ok": True}


# --- pulpit i terminal -------------------------------------------------------
def _log_dict(entry: SyncLog | None) -> dict | None:
    if entry is None:
        return None
    return {c.name: getattr(entry, c.name) for c in SyncLog.__table__.columns}


@app.get("/api/dashboard")
def dashboard(db: Db):
    settings = store.get()
    logs = db.scalars(select(SyncLog).order_by(SyncLog.id.desc()).limit(8)).all()
    last_ok = db.scalar(select(SyncLog).where(SyncLog.ok).order_by(SyncLog.id.desc()).limit(1))
    present = reports.presence(db, settings)
    info = sync.state.info
    return {
        "device": sync.state.to_dict(),
        "warnings": sync.info_warnings(info) if info else [],
        "mock_mode": settings.mock_mode,
        "sync_interval_minutes": settings.sync_interval_minutes,
        "last_ok_sync": _log_dict(last_ok),
        "sync_logs": [_log_dict(entry) for entry in logs],
        "active_employees": len(db.scalars(select(Employee.id).where(Employee.active)).all()),
        "scheduled": schedule.today_rows(
            db, settings, workday(settings.now(), settings.day_start_hour),
            {p["employee_id"] for p in present}),
        "present": present,
        "present_count": len(present),
        "at_work_count": sum(p["at_work"] for p in present),
        "now": settings.now(),
    }


BUSY = HTTPException(409, "Trwa już komunikacja z terminalem – spróbuj za chwilę")


@app.post("/api/sync")
def sync_now():
    try:
        entry = sync.run_sync("manual")
    except sync.SyncBusy:
        raise BUSY from None
    if not entry.ok:
        raise HTTPException(502, entry.message)
    return _log_dict(entry)


@app.post("/api/device/test")
def device_test(candidate: Settings | None = None):
    """Bez treści testuje zapisane ustawienia, z treścią – wartości z formularza."""
    settings = candidate or store.get()
    try:
        info = sync.test_connection(settings, remember=settings == store.get())
    except sync.SyncBusy:
        raise BUSY from None
    except DeviceError as exc:
        raise HTTPException(502, str(exc)) from exc
    return {**asdict(info), "warnings": sync.info_warnings(info)}


@app.post("/api/device/set-time")
def device_set_time():
    try:
        return asdict(sync.set_device_time(store.get()))
    except sync.SyncBusy:
        raise BUSY from None
    except DeviceError as exc:
        raise HTTPException(502, str(exc)) from exc


# --- pracownicy ----------------------------------------------------------------
class EmployeePatch(BaseModel):
    custom_name: str | None = Field(None, max_length=128)
    active: bool | None = None


def _employee(db: Session, employee_id: int) -> Employee:
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(404, "Nie ma takiego pracownika")
    return employee


@app.get("/api/employees")
def list_employees(db: Db):
    settings = store.get()
    with_pin = set(db.scalars(select(EmployeePin.employee_id)))
    rows = [{**reports.employee_dict(e, settings), "has_pin": e.id in with_pin}
            for e in db.scalars(select(Employee))]
    return sorted(rows, key=lambda r: (not r["active"], r["name"].casefold()))


@app.patch("/api/employees/{employee_id}")
def update_employee(employee_id: int, patch: EmployeePatch, db: Db):
    employee = _employee(db, employee_id)
    changes = patch.model_dump(exclude_unset=True)
    if "custom_name" in changes:
        employee.custom_name = (changes["custom_name"] or "").strip() or None
    if changes.get("active") is not None:
        employee.active = changes["active"]
    db.commit()
    return reports.employee_dict(employee, store.get())


@app.post("/api/employees/{employee_id}/pin")
def assign_pin(employee_id: int, db: Db):
    """Nadaje nowy PIN do strony /moje. Jest widoczny tylko w tej odpowiedzi."""
    pin = portal.assign_pin(db, _employee(db, employee_id).id)
    db.commit()
    return {"pin": pin}


@app.delete("/api/employees/{employee_id}/pin")
def revoke_pin(employee_id: int, db: Db):
    portal.revoke(db, _employee(db, employee_id).id)
    db.commit()
    return {"ok": True}


class RateIn(BaseModel):
    grosze: int = Field(gt=0, le=1_000_000)
    valid_from: date

    @field_validator("valid_from")
    @classmethod
    def _range(cls, value: date) -> date:
        if not 2000 <= value.year <= 2100:
            raise ValueError("Data poza zakresem")
        return value


@app.put("/api/employees/{employee_id}/rates")
def set_rate(employee_id: int, body: RateIn, db: Db):
    """Dodaje stawkę od podanego dnia albo poprawia już wpisaną z tą samą datą."""
    employee = _employee(db, employee_id)
    existing = next((r for r in employee.rates if r.valid_from == body.valid_from), None)
    if existing:
        existing.grosze = body.grosze
    else:
        employee.rates.append(HourlyRate(valid_from=body.valid_from, grosze=body.grosze))
    db.commit()
    db.refresh(employee, ["rates"])
    return reports.employee_dict(employee, store.get())


@app.delete("/api/employees/{employee_id}/rates/{rate_id}")
def delete_rate(employee_id: int, rate_id: int, db: Db):
    employee = _employee(db, employee_id)
    rate = next((r for r in employee.rates if r.id == rate_id), None)
    if rate is None:
        raise HTTPException(404, "Nie ma takiej stawki")
    employee.rates.remove(rate)
    db.commit()
    return reports.employee_dict(employee, store.get())


# --- raporty ---------------------------------------------------------------------
@app.get("/api/reports/monthly")
def report_monthly(month: Month, employee_id: int, db: Db):
    return reports.monthly_report(db, store.get(), _employee(db, employee_id), _valid(month))


@app.get("/api/reports/summary")
def report_summary(month: Month, db: Db):
    return [
        {"employee": r["employee"], "month_rates": r["month_rates"], "totals": r["totals"]}
        for r in reports.all_reports(db, store.get(), _valid(month))
    ]


def _export(month: str, db: Session, employee_id: int | None) -> tuple[list[dict], str]:
    settings = store.get()
    _valid(month)
    if employee_id is None:
        data, suffix = reports.all_reports(db, settings, month), "wszyscy"
    else:
        employee = _employee(db, employee_id)
        data = [reports.monthly_report(db, settings, employee, month)]
        suffix = re.sub(r"[^A-Za-z0-9_-]", "_", employee.device_user_id)
    return data, f"rcp_{month}_{suffix}"


def _attachment(content: bytes, media_type: str, filename: str) -> Response:
    return Response(content, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/api/reports/monthly.csv")
def report_csv(month: Month, db: Db, employee_id: int | None = None):
    data, name = _export(month, db, employee_id)
    return _attachment(reports.to_csv(data), "text/csv; charset=utf-8", f"{name}.csv")


@app.get("/api/reports/monthly.xlsx")
def report_xlsx(month: Month, db: Db, employee_id: int | None = None):
    data, name = _export(month, db, employee_id)
    return _attachment(excel.to_xlsx(data, month), excel.MEDIA_TYPE, f"{name}.xlsx")


def _valid(month: str) -> str:
    try:
        reports.month_bounds(month)
    except ValueError as exc:
        raise HTTPException(422, "Nieprawidłowy miesiąc") from exc
    return month


# --- grafik ------------------------------------------------------------------------
Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class ShiftIn(BaseModel):
    employee_id: int
    days: list[date] = Field(min_length=1, max_length=31)
    start: Clock | None = None  # None = godziny elastyczne
    end: Clock | None = None
    absent: bool = False
    note: str = Field("", max_length=60)


@app.get("/api/schedule")
def get_schedule(day: date, db: Db):
    return schedule.week(db, _plan_day(day))


@app.get("/api/schedule.xlsx")
def schedule_xlsx(day: date, db: Db):
    data = schedule.week(db, _plan_day(day))
    return _attachment(excel.schedule_xlsx(data), excel.MEDIA_TYPE, f"grafik_{data['start']}.xlsx")


@app.put("/api/schedule")
def set_shifts(body: ShiftIn, db: Db):
    _employee(db, body.employee_id)
    start = schedule.parse_time(body.start) if body.start and not body.absent else None
    end = schedule.parse_time(body.end) if body.end and not body.absent else None
    if start is None and end is not None:
        raise HTTPException(422, "Podaj też godzinę rozpoczęcia")
    if start is not None and start == end:
        raise HTTPException(422, "Początek i koniec zmiany nie mogą być takie same")
    for day in sorted({_plan_day(d) for d in body.days}):
        shift = db.scalar(select(Shift).where(Shift.employee_id == body.employee_id, Shift.day == day))
        if shift is None:
            shift = Shift(employee_id=body.employee_id, day=day)
            db.add(shift)
        shift.start_minute, shift.end_minute = start, end
        shift.absent, shift.note = body.absent, body.note.strip()
    db.commit()
    return {"ok": True}


@app.delete("/api/schedule")
def delete_shift(employee_id: int, day: date, db: Db):
    shift = db.scalar(select(Shift).where(Shift.employee_id == employee_id, Shift.day == day))
    if shift:
        db.delete(shift)
        db.commit()
    return {"ok": True}


@app.post("/api/schedule/copy")
def copy_schedule(day: date, db: Db):
    added = schedule.copy_previous_week(db, _plan_day(day))
    db.commit()
    return {"added": added}


def _plan_day(day: date) -> date:
    if not 2000 <= day.year <= 2100:
        raise HTTPException(422, "Data poza zakresem")
    return day


# --- korekty odbić --------------------------------------------------------------
class PunchIn(BaseModel):
    timestamp: datetime
    direction: Literal["in", "out"] | None = None
    note: str = Field("", max_length=500)

    @field_validator("timestamp")
    @classmethod
    def _local(cls, value: datetime) -> datetime:
        if value.tzinfo is not None:
            raise ValueError("Podaj czas lokalny, bez strefy")
        if not 2000 <= value.year <= 2100:
            raise ValueError("Data poza zakresem")
        return value.replace(microsecond=0)


class PunchCreate(PunchIn):
    employee_id: int


def _punch(db: Session, punch_id: int) -> Punch:
    punch = db.get(Punch, punch_id)
    if punch is None:
        raise HTTPException(404, "Nie ma takiego odbicia")
    return punch


def _reject_conflict(db: Session, employee_id: int, ts: datetime, skip: int | None = None) -> None:
    if ts > store.get().now() + timedelta(minutes=1):
        raise HTTPException(422, "Nie można wpisać odbicia z przyszłości")
    query = select(Punch.id).where(
        Punch.employee_id == employee_id, Punch.timestamp == ts, Punch.deleted.is_(False)
    )
    if skip is not None:
        query = query.where(Punch.id != skip)
    if db.scalar(query.limit(1)) is not None:
        raise HTTPException(409, "Ten pracownik ma już odbicie o tej godzinie")


def _audit(db: Session, punch: Punch, action: str, note: str,
           old: tuple[datetime | None, str | None], new: tuple[datetime | None, str | None]) -> None:
    db.add(PunchAudit(
        punch_id=punch.id, employee_id=punch.employee_id, action=action, note=note.strip(),
        old_timestamp=old[0], old_direction=old[1], new_timestamp=new[0], new_direction=new[1],
        author=ADMIN_USER, created_at=store.get().now(),
    ))


@app.post("/api/punches", status_code=201)
def create_punch(body: PunchCreate, db: Db):
    _employee(db, body.employee_id)
    _reject_conflict(db, body.employee_id, body.timestamp)
    punch = Punch(employee_id=body.employee_id, timestamp=body.timestamp,
                  direction=body.direction, edited=False, deleted=False,
                  created_at=store.get().now())
    db.add(punch)
    db.flush()
    _audit(db, punch, "create", body.note, (None, None), (punch.timestamp, punch.direction))
    db.commit()
    return reports.punch_dict(punch)


@app.patch("/api/punches/{punch_id}")
def edit_punch(punch_id: int, body: PunchIn, db: Db):
    punch = _punch(db, punch_id)
    if punch.deleted:
        raise HTTPException(409, "Najpierw przywróć to odbicie")
    old = (punch.timestamp, punch.direction)
    new = (body.timestamp, body.direction)
    if old != new:
        _reject_conflict(db, punch.employee_id, body.timestamp, skip=punch.id)
        punch.timestamp, punch.direction = new
        punch.edited = True
        _audit(db, punch, "edit", body.note, old, new)
        db.commit()
    return reports.punch_dict(punch)


@app.delete("/api/punches/{punch_id}")
def delete_punch(punch_id: int, db: Db, note: Annotated[str, Query(max_length=500)] = ""):
    punch = _punch(db, punch_id)
    if not punch.deleted:
        punch.deleted = True
        _audit(db, punch, "delete", note, (punch.timestamp, punch.direction), (None, None))
        db.commit()
    return reports.punch_dict(punch)


@app.post("/api/punches/{punch_id}/restore")
def restore_punch(punch_id: int, db: Db):
    punch = _punch(db, punch_id)
    if punch.deleted:
        _reject_conflict(db, punch.employee_id, punch.timestamp, skip=punch.id)
        punch.deleted = False
        _audit(db, punch, "restore", "", (None, None), (punch.timestamp, punch.direction))
        db.commit()
    return reports.punch_dict(punch)


@app.get("/api/employees/{employee_id}/audit")
def audit_for_day(employee_id: int, day: date, db: Db):
    start = datetime.combine(day, time()) + timedelta(hours=store.get().day_start_hour)
    end = start + timedelta(days=1)
    rows = db.scalars(
        select(PunchAudit).where(
            PunchAudit.employee_id == employee_id,
            or_(PunchAudit.old_timestamp.between(start, end - timedelta(seconds=1)),
                PunchAudit.new_timestamp.between(start, end - timedelta(seconds=1))),
        ).order_by(PunchAudit.id)
    )
    return [{c.name: getattr(r, c.name) for c in PunchAudit.__table__.columns} for r in rows]


# --- ustawienia ---------------------------------------------------------------------
@app.get("/api/settings")
def get_settings() -> Settings:
    return store.get()


@app.put("/api/settings")
def put_settings(new: Settings) -> Settings:
    old = store.get()
    store.save(new)
    if (old.mock_mode, old.device_ip, old.device_port) != (
        new.mock_mode, new.device_ip, new.device_port
    ):
        sync.reset_state()
    sync.scheduler.wake()
    return new


# --- panel ------------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/moje", include_in_schema=False)
def employee_page():
    return FileResponse(STATIC / "moje.html")


app.include_router(portal.router)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
