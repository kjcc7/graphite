from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Numer pracownika z terminala. Tekst, bo ZKTeco dopuszcza np. zera wiodące.
    device_user_id: Mapped[str] = mapped_column(String(32), unique=True)
    device_name: Mapped[str] = mapped_column(String(64), default="")
    custom_name: Mapped[str | None] = mapped_column(String(128))
    card_number: Mapped[str | None] = mapped_column(String(32))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    on_device: Mapped[bool] = mapped_column(Boolean, default=True)

    punches: Mapped[list["Punch"]] = relationship(back_populates="employee")
    rates: Mapped[list["HourlyRate"]] = relationship(
        order_by="HourlyRate.valid_from", lazy="selectin", cascade="all, delete-orphan"
    )

    @property
    def name(self) -> str:
        return self.custom_name or self.device_name or f"Pracownik {self.device_user_id}"


class HourlyRate(Base):
    """Stawka godzinowa obowiązująca od danego dnia, w groszach (bez błędów zaokrągleń)."""

    __tablename__ = "hourly_rates"
    __table_args__ = (UniqueConstraint("employee_id", "valid_from", name="uq_rate_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    valid_from: Mapped[date] = mapped_column(Date)
    grosze: Mapped[int] = mapped_column(Integer)


class Shift(Base):
    """Zaplanowany dzień pracy. Godziny są opcjonalne (grafik elastyczny):
    brak obu = sam dzień, tylko start = „od”. end_minute <= start_minute to koniec nazajutrz."""

    __tablename__ = "shifts"
    __table_args__ = (UniqueConstraint("employee_id", "day", name="uq_shift_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    day: Mapped[date] = mapped_column(Date, index=True)
    start_minute: Mapped[int | None] = mapped_column(Integer)
    end_minute: Mapped[int | None] = mapped_column(Integer)
    absent: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str] = mapped_column(String(60), default="")


class EmployeePin(Base):
    """Dostęp pracownika do strony /moje. Brak wiersza = brak dostępu."""

    __tablename__ = "employee_pins"

    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), primary_key=True)
    salt: Mapped[str] = mapped_column(String(32))
    pin_hash: Mapped[str] = mapped_column(String(128))


class PortalSession(Base):
    __tablename__ = "portal_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class Punch(Base):
    """Jedno odbicie.

    `device_timestamp` to niezmienny oryginał z terminala i zarazem klucz deduplikacji.
    Korekta zmienia tylko `timestamp`, a usunięcie tylko `deleted`, więc kolejna
    synchronizacja nie przywróci ani nie zdubluje poprawionego odbicia.
    Wpisy ręczne mają device_timestamp = NULL.
    """

    __tablename__ = "punches"
    __table_args__ = (
        UniqueConstraint("employee_id", "device_timestamp", name="uq_punch_device"),
        Index("ix_punch_employee_ts", "employee_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    device_timestamp: Mapped[datetime | None] = mapped_column(DateTime)
    device_serial: Mapped[str | None] = mapped_column(String(64))
    punch_code: Mapped[int | None] = mapped_column(Integer)  # 0 wejście, 1 wyjście, ...
    verify_mode: Mapped[int | None] = mapped_column(Integer)  # palec / karta / hasło / twarz
    direction: Mapped[str | None] = mapped_column(String(3))  # "in"/"out" ustawione ręcznie
    edited: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime)

    employee: Mapped[Employee] = relationship(back_populates="punches")

    @property
    def source(self) -> str:
        return "device" if self.device_timestamp is not None else "manual"


class PunchAudit(Base):
    """Historia ręcznych zmian – tylko dopisywana, nigdy nieedytowana."""

    __tablename__ = "punch_audit"

    id: Mapped[int] = mapped_column(primary_key=True)
    punch_id: Mapped[int] = mapped_column(ForeignKey("punches.id"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    action: Mapped[str] = mapped_column(String(16))  # create / edit / delete / restore
    old_timestamp: Mapped[datetime | None] = mapped_column(DateTime)
    new_timestamp: Mapped[datetime | None] = mapped_column(DateTime)
    old_direction: Mapped[str | None] = mapped_column(String(3))
    new_direction: Mapped[str | None] = mapped_column(String(3))
    note: Mapped[str] = mapped_column(String(500), default="")
    author: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime)


class SyncLog(Base):
    __tablename__ = "sync_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime)
    finished_at: Mapped[datetime] = mapped_column(DateTime)
    trigger: Mapped[str] = mapped_column(String(8))  # manual / auto
    ok: Mapped[bool] = mapped_column(Boolean)
    message: Mapped[str] = mapped_column(String(1000), default="")
    device_users: Mapped[int] = mapped_column(Integer, default=0)
    device_logs: Mapped[int] = mapped_column(Integer, default=0)
    new_punches: Mapped[int] = mapped_column(Integer, default=0)
