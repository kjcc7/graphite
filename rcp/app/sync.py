"""Synchronizacja terminal → baza oraz harmonogram w tle."""
from __future__ import annotations

import logging
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .config import Settings, store
from .database import open_session
from .device import (
    DeviceClient, DeviceData, DeviceError, DeviceInfo, device_lock, make_client, with_retry,
)
from .models import Employee, Punch, SyncLog

log = logging.getLogger("rcp.sync")

MAX_DRIFT_SECONDS = 60
KEEP_SYNC_LOGS = 1000


class SyncBusy(Exception):
    pass


@dataclass
class DeviceState:
    """Wynik ostatniego kontaktu z terminalem (None = jeszcze nie próbowano)."""

    online: bool | None = None
    checked_at: datetime | None = None
    error: str = ""
    info: DeviceInfo | None = None

    def to_dict(self) -> dict:
        return asdict(self)


state = DeviceState()


def _remember(settings: Settings, info: DeviceInfo | None, error: str = "") -> None:
    global state
    state = DeviceState(
        online=not error, checked_at=settings.now(), error=error,
        info=info or state.info,
    )


def reset_state() -> None:
    global state
    state = DeviceState()


def info_warnings(info: DeviceInfo) -> list[str]:
    warnings = []
    if info.logs_capacity and info.logs >= 0.9 * info.logs_capacity:
        warnings.append(
            f"Pamięć logów terminala zapełniona w {100 * info.logs // info.logs_capacity}% "
            f"({info.logs}/{info.logs_capacity})"
        )
    if info.time_drift_seconds is not None and abs(info.time_drift_seconds) > MAX_DRIFT_SECONDS:
        warnings.append(f"Zegar terminala różni się od serwera o {info.time_drift_seconds} s")
    return warnings


def test_connection(settings: Settings, remember: bool) -> DeviceInfo:
    if not device_lock.acquire(timeout=2):
        raise SyncBusy
    try:
        info = make_client(settings).info()
        if remember:
            _remember(settings, info)
        return info
    except DeviceError as exc:
        if remember:
            _remember(settings, None, str(exc))
        raise
    finally:
        device_lock.release()


def set_device_time(settings: Settings) -> DeviceInfo:
    if not device_lock.acquire(timeout=2):
        raise SyncBusy
    try:
        client = make_client(settings)
        client.set_time(settings.now())
        info = client.info()
        _remember(settings, info)
        return info
    finally:
        device_lock.release()


def store_data(db: Session, data: DeviceData, now: datetime) -> int:
    """Zapisuje pracowników i nowe odbicia. Zwraca liczbę dodanych odbić."""
    employees = {e.device_user_id: e for e in db.scalars(select(Employee))}

    current_ids = {u.user_id for u in data.users}
    for user in data.users:
        employee = employees.get(user.user_id)
        if employee is None:
            employee = Employee(device_user_id=user.user_id)
            db.add(employee)
            employees[user.user_id] = employee
        employee.device_name = user.name  # custom_name z panelu pozostaje nietknięte
        employee.card_number = user.card
        employee.on_device = True

    # Logi mogą należeć do osób już skasowanych z terminala.
    for user_id in {p.user_id for p in data.punches} - employees.keys():
        employees[user_id] = Employee(device_user_id=user_id, device_name="", on_device=False)
        db.add(employees[user_id])
    if data.users:
        for user_id, employee in employees.items():
            employee.on_device = user_id in current_ids
    db.flush()

    known = {
        (employee_id, ts)
        for employee_id, ts in db.execute(
            select(Punch.employee_id, Punch.device_timestamp).where(
                Punch.device_timestamp.is_not(None)
            )
        )
    }
    added = 0
    for item in data.punches:
        employee_id = employees[item.user_id].id
        key = (employee_id, item.timestamp)
        if key in known:
            continue
        known.add(key)
        db.add(Punch(
            employee_id=employee_id, timestamp=item.timestamp, device_timestamp=item.timestamp,
            device_serial=data.info.serial or None, punch_code=item.punch_code,
            verify_mode=item.verify_mode, created_at=now,
        ))
        added += 1
    return added


def _maybe_set_time(settings: Settings, client: DeviceClient, info: DeviceInfo) -> str | None:
    drift = info.time_drift_seconds
    if not settings.auto_set_device_time or drift is None or abs(drift) <= MAX_DRIFT_SECONDS:
        return None
    try:
        client.set_time(settings.now())
    except DeviceError as exc:
        return f"Nie udało się ustawić zegara terminala: {exc}"
    info.time_drift_seconds = 0
    return f"Skorygowano zegar terminala (odchyłka {drift} s)"


def run_sync(trigger: str) -> SyncLog:
    """Pełna synchronizacja. Błąd terminala jest zapisywany w historii, nie rzucany."""
    if not device_lock.acquire(blocking=False):
        raise SyncBusy
    try:
        # Jedna migawka ustawień: zmiana w panelu w trakcie nie pomiesza baz.
        settings = store.get()
        entry = SyncLog(started_at=settings.now(), trigger=trigger, ok=False,
                        device_users=0, device_logs=0, new_punches=0)
        with open_session(settings.mock_mode) as db:
            try:
                client = make_client(settings)
                data = with_retry(client.fetch, settings.connect_retries)
                notes = list(data.warnings)
                future = settings.now() + timedelta(days=1)
                odd = sum(1 for p in data.punches if p.timestamp.year < 2015 or p.timestamp > future)
                if odd:
                    notes.append(f"Logi z podejrzaną datą (błędny zegar terminala): {odd}")
                time_note = _maybe_set_time(settings, client, data.info)
                if time_note:
                    notes.append(time_note)
                notes += info_warnings(data.info)
                entry.new_punches = store_data(db, data, settings.now())
                entry.device_users = len(data.users)
                entry.device_logs = len(data.punches)
                entry.ok = True
                entry.message = "; ".join(notes)[:1000]
                _remember(settings, data.info)
            except DeviceError as exc:
                db.rollback()
                entry.message = str(exc)[:1000]
                _remember(settings, None, str(exc))
            except Exception as exc:
                db.rollback()
                log.exception("Nieoczekiwany błąd synchronizacji")
                entry.message = f"Błąd wewnętrzny: {exc}"[:1000]
            entry.finished_at = settings.now()
            db.add(entry)
            db.flush()
            db.execute(delete(SyncLog).where(SyncLog.id <= entry.id - KEEP_SYNC_LOGS))
            db.commit()
        log.info("Synchronizacja (%s): ok=%s, nowe=%s %s",
                 trigger, entry.ok, entry.new_punches, entry.message)
        return entry
    finally:
        device_lock.release()


class Scheduler:
    """Wątek w tle. Zmiana ustawień (wake) działa od razu, bez restartu aplikacji."""

    def __init__(self) -> None:
        self._event = threading.Event()
        self._stop = False
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop = False
        self._thread = threading.Thread(target=self._loop, name="rcp-sync", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop = True
        self._event.set()
        if self._thread:
            self._thread.join(timeout=5)

    def wake(self) -> None:
        self._event.set()

    def _loop(self) -> None:
        while not self._stop:
            self._event.clear()
            interval = store.get().sync_interval_minutes
            if interval:
                try:
                    run_sync("auto")
                except SyncBusy:
                    pass
                except Exception:
                    log.exception("Synchronizacja w tle nie powiodła się")
            self._event.wait(interval * 60 if interval else None)


scheduler = Scheduler()
