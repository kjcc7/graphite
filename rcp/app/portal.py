"""Strona /moje: pracownik widzi wyłącznie własne godziny i grafik, tylko do odczytu.

Logowanie numerem z zegara i PIN-em nadanym przez administratora. W bazie jest tylko
skrót PIN-u i skrót tokenu sesji. Stawki, kwoty, historia zmian i dane innych osób
nie są tu zwracane.
"""
from __future__ import annotations

import hashlib
import secrets
import threading
import time
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import reports
from .config import store
from .database import get_db
from .models import Employee, EmployeePin, PortalSession

COOKIE = "rcp_moje"
SESSION_DAYS = 30
MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60

router = APIRouter(prefix="/api/moje")
Db = Annotated[Session, Depends(get_db)]

_failures: dict[int, list[float]] = {}  # id pracownika -> czasy nieudanych prób
_failures_lock = threading.Lock()


def _hash_pin(pin: str, salt: bytes) -> str:
    return hashlib.scrypt(pin.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def assign_pin(db: Session, employee_id: int) -> str:
    """Losuje nowy PIN i wylogowuje dotychczasowe urządzenia. PIN widać tylko teraz."""
    revoke(db, employee_id)
    pin = f"{secrets.randbelow(10**8):08d}"  # 8 cyfr, bo strona może być dostępna z internetu
    salt = secrets.token_bytes(16)
    db.add(EmployeePin(employee_id=employee_id, salt=salt.hex(), pin_hash=_hash_pin(pin, salt)))
    with _failures_lock:
        _failures.pop(employee_id, None)
    return pin


def revoke(db: Session, employee_id: int) -> None:
    db.execute(delete(EmployeePin).where(EmployeePin.employee_id == employee_id))
    db.execute(delete(PortalSession).where(PortalSession.employee_id == employee_id))


def _reserve_attempt(employee_id: int) -> None:
    """Liczy próbę PRZED sprawdzeniem PIN-u, żeby równoległe żądania nie ominęły limitu."""
    now = time.monotonic()
    with _failures_lock:
        recent = [t for t in _failures.get(employee_id, []) if now - t < LOCK_SECONDS]
        if len(recent) >= MAX_FAILURES:
            raise HTTPException(429, "Za dużo prób. Spróbuj za 15 minut albo poproś o nowy PIN.")
        _failures[employee_id] = [*recent, now]


class Login(BaseModel):
    number: str = Field(min_length=1, max_length=32)
    pin: str = Field(min_length=1, max_length=12)


@router.post("/login")
def login(body: Login, response: Response, db: Db):
    employee = db.scalar(select(Employee).where(Employee.device_user_id == body.number.strip()))
    access = db.get(EmployeePin, employee.id) if employee and employee.active else None
    if access:
        _reserve_attempt(employee.id)
        valid = secrets.compare_digest(
            _hash_pin(body.pin.strip(), bytes.fromhex(access.salt)), access.pin_hash
        )
    else:
        _hash_pin(body.pin, b"0" * 16)  # podobny czas odpowiedzi dla nieznanego numeru
        valid = False
    if not valid:
        raise HTTPException(401, "Nieprawidłowy numer lub PIN")
    with _failures_lock:
        _failures.pop(employee.id, None)

    now = store.get().now()
    token = secrets.token_urlsafe(32)
    db.execute(delete(PortalSession).where(PortalSession.expires_at < now))
    db.add(PortalSession(token_hash=_hash_token(token), employee_id=employee.id,
                         expires_at=now + timedelta(days=SESSION_DAYS)))
    db.commit()
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True,
                        samesite="strict", path="/api/moje")
    return {"name": employee.name}


@router.post("/logout")
def logout(response: Response, db: Db, token: Annotated[str, Cookie(alias=COOKIE)] = ""):
    db.execute(delete(PortalSession).where(PortalSession.token_hash == _hash_token(token)))
    db.commit()
    response.delete_cookie(COOKIE, path="/api/moje")
    return {"ok": True}


def current_employee(db: Db, token: Annotated[str, Cookie(alias=COOKIE)] = "") -> Employee:
    session = db.get(PortalSession, _hash_token(token))
    employee = db.get(Employee, session.employee_id) if session else None
    if employee is None or not employee.active or session.expires_at < store.get().now():
        raise HTTPException(401, "Zaloguj się")
    return employee


def _punch(punch: dict | None) -> dict | None:
    return punch and {
        "timestamp": punch["timestamp"],
        "manual": punch["edited"] or punch["source"] == "manual",
    }


@router.get("/godziny")
def my_hours(month: Annotated[str, Query(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")], db: Db,
             employee: Annotated[Employee, Depends(current_employee)]):
    full = reports.monthly_report(db, store.get(), employee, month)
    # Jawna lista pól: nowe dane w raporcie administratora nie wyciekną tu same.
    return {
        "name": employee.name,
        "month": full["month"],
        "totals": {k: full["totals"][k] for k in ("worked_minutes", "days_worked", "days_to_review")},
        "days": [
            {
                **{k: d[k] for k in ("date", "weekday", "weekend", "worked_minutes", "status", "alerts")},
                "pairs": [{"start": _punch(p["start"]), "end": _punch(p["end"])} for p in d["pairs"]],
                "shift": d["shift"] and {k: d["shift"][k] for k in ("label", "absent", "note")},
            }
            for d in full["days"]
        ],
    }
