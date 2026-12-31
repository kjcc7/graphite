"""Konfiguracja aplikacji.

Kolejność (późniejsze nadpisuje wcześniejsze):
  1. wartości domyślne z klasy Settings,
  2. zmienne środowiskowe RCP_* (także z pliku .env),
  3. data/config.json – zapisywany z panelu „Ustawienia”.

Hasło administratora celowo NIE jest częścią Settings, żeby nigdy nie trafiło do API.
"""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import threading
from datetime import datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

log = logging.getLogger("rcp.config")

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = Path(os.getenv("RCP_DATA_DIR") or BASE_DIR / "data").resolve()
CONFIG_FILE = DATA_DIR / "config.json"
PASSWORD_FILE = DATA_DIR / "admin_password.txt"


class Settings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    # Terminal
    device_ip: str = "192.168.1.201"
    device_port: int = Field(4370, ge=1, le=65535)
    comm_key: int = Field(0, ge=0, le=999_999_999)
    device_timeout: int = Field(10, ge=1, le=120)
    device_protocol: Literal["auto", "tcp", "udp"] = "auto"
    device_encoding: Literal["utf-8", "cp1250", "iso-8859-2"] = "utf-8"
    connect_retries: int = Field(3, ge=1, le=10)
    lock_device_during_read: bool = True
    auto_set_device_time: bool = False
    mock_mode: bool = False

    # Synchronizacja w tle (0 = wyłączona)
    sync_interval_minutes: int = Field(15, ge=0, le=1440)

    # Czas pracy
    # Nienormowany czas pracy: liczymy same godziny, bez normy i nadgodzin.
    flexible_hours: bool = True
    default_daily_norm_minutes: int = Field(480, ge=0, le=1440)
    pairing_mode: Literal["chronological", "status"] = "chronological"
    duplicate_window_seconds: int = Field(60, ge=0, le=3600)
    day_start_hour: int = Field(0, ge=0, le=12)
    timezone: str = "Europe/Warsaw"

    @field_validator("device_ip")
    @classmethod
    def _host(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.\-]{0,252})", value):
            raise ValueError("Nieprawidłowy adres IP lub nazwa hosta")
        return value

    @field_validator("timezone")
    @classmethod
    def _tz(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except Exception as exc:
            raise ValueError("Nieznana strefa czasowa") from exc
        return value

    def now(self) -> datetime:
        """Bieżący czas lokalny firmy, bez tzinfo – tak samo zapisuje go terminal."""
        return datetime.now(ZoneInfo(self.timezone)).replace(tzinfo=None, microsecond=0)


def _from_env() -> dict:
    values = {}
    for name in Settings.model_fields:
        raw = os.getenv(f"RCP_{name.upper()}")
        if raw not in (None, ""):
            values[name] = raw
    return values


class SettingsStore:
    """Trzyma aktualne ustawienia w pamięci i zapisuje je atomowo na dysk."""

    def __init__(self, path: Path = CONFIG_FILE):
        self._path = path
        self._lock = threading.Lock()
        self._current = self._load()

    def _load(self) -> Settings:
        values = _from_env()
        if self._path.exists():
            try:
                values.update(json.loads(self._path.read_text(encoding="utf-8")))
            except (ValueError, TypeError) as exc:
                raise SystemExit(f"Uszkodzony plik {self._path}: {exc}") from exc
        try:
            return Settings(**values)
        except ValidationError as exc:
            raise SystemExit(f"Błędna konfiguracja (.env / {self._path}):\n{exc}") from exc

    def get(self) -> Settings:
        return self._current

    def save(self, new: Settings) -> Settings:
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(new.model_dump_json(indent=2), encoding="utf-8")
            os.replace(tmp, self._path)
            self._current = new
        return new


store = SettingsStore()


def _load_password() -> str:
    from_env = os.getenv("RCP_ADMIN_PASSWORD")
    if from_env:
        return from_env
    if PASSWORD_FILE.exists():
        saved = PASSWORD_FILE.read_text(encoding="utf-8").strip()
        if saved:
            return saved
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_urlsafe(9)
    PASSWORD_FILE.write_text(generated + "\n", encoding="utf-8")
    try:
        PASSWORD_FILE.chmod(0o600)
    except OSError:
        pass
    log.warning("Wygenerowano hasło administratora – zapisane w %s", PASSWORD_FILE)
    return generated


ADMIN_USER = os.getenv("RCP_ADMIN_USER") or "admin"
ADMIN_PASSWORD = _load_password()
