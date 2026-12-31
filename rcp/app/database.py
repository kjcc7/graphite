"""Połączenie z SQLite.

Tryb symulatora używa osobnego pliku (rcp_mock.db), żeby wygenerowane dane
nigdy nie wymieszały się z prawdziwą ewidencją (rcp.db).
"""
from __future__ import annotations

import threading
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from .config import DATA_DIR, store
from .models import Base

_factories: dict[bool, sessionmaker[Session]] = {}
_lock = threading.Lock()


def _create(mock: bool) -> sessionmaker[Session]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / ("rcp_mock.db" if mock else "rcp.db")
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _pragmas(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=10000")
        cursor.close()

    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def open_session(mock: bool | None = None) -> Session:
    mock = store.get().mock_mode if mock is None else mock
    with _lock:
        if mock not in _factories:
            _factories[mock] = _create(mock)
    return _factories[mock]()


def get_db() -> Iterator[Session]:
    with open_session() as session:
        yield session
