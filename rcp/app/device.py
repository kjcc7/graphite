"""Komunikacja z terminalem ZKTeco / ZMM220_TFT przez bibliotekę pyzk.

Specyfika urządzenia uwzględniona w tym module:
  * TCP i UDP na porcie 4370 – tryb „auto” próbuje TCP, a potem UDP.
  * pyzk: `status` to METODA weryfikacji (palec/karta/hasło), a kierunek
    wejście/wyjście siedzi w polu `punch`.
  * Protokół nie ma odczytu przyrostowego – zawsze pobierana jest cała pamięć,
    a deduplikacja odbywa się w bazie.
  * Na czas odczytu terminal jest blokowany (disable_device), żeby nowe odbicie nie
    rozjechało liczby rekordów; odblokowanie następuje zawsze, także po błędzie.
  * Terminal podaje czas lokalny bez strefy. Mierzymy odchyłkę od czasu serwera.
  * Aplikacja nigdy nie kasuje logów z terminala, tylko ostrzega o zapełnieniu pamięci.
"""
from __future__ import annotations

import logging
import socket
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Iterator, Protocol, TypeVar

from zk import ZK
from zk.base import ZK_helper
from zk.exception import ZKErrorResponse

from .config import Settings

log = logging.getLogger("rcp.device")
T = TypeVar("T")

# Terminal obsługuje niewiele sesji naraz, więc w aplikacji jest zawsze najwyżej jedna.
device_lock = threading.Lock()


class DeviceError(Exception):
    """Błąd komunikacji, który warto ponowić."""


class DeviceAuthError(DeviceError):
    """Zły klucz komunikacji – ponawianie nic nie da."""


@dataclass
class DeviceInfo:
    name: str = ""
    serial: str = ""
    firmware: str = ""
    platform: str = ""
    protocol: str = ""
    users: int = 0
    logs: int = 0
    logs_capacity: int = 0
    device_time: datetime | None = None
    time_drift_seconds: int | None = None


@dataclass
class DeviceUser:
    user_id: str
    name: str
    card: str | None


@dataclass
class DevicePunch:
    user_id: str
    timestamp: datetime
    punch_code: int | None
    verify_mode: int | None


@dataclass
class DeviceData:
    info: DeviceInfo
    users: list[DeviceUser] = field(default_factory=list)
    punches: list[DevicePunch] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class DeviceClient(Protocol):
    def info(self) -> DeviceInfo: ...
    def fetch(self) -> DeviceData: ...
    def set_time(self, value: datetime) -> None: ...


class _Helper(ZK_helper):
    """Oryginał ma sztywny timeout 10 s, a błąd połączenia TCP jest po cichu ignorowany."""

    def __init__(self, ip: str, port: int, timeout: int):
        super().__init__(ip, port)
        self._timeout = timeout

    def test_tcp(self) -> int:
        try:
            socket.create_connection(self.address, timeout=self._timeout).close()
        except OSError as exc:
            raise DeviceError(f"Brak połączenia TCP z {self.ip}:{self.port} ({exc})") from exc
        return 0


class _SafeZK(ZK):
    """pyzk przerywa cały odczyt, gdy jeden log ma niemożliwą datę (np. 31 lutego
    po rozładowaniu baterii). Tutaj taki rekord dostaje None i jest pomijany."""

    def _ZK__decode_time(self, raw):  # noqa: N802 – nadpisanie metody prywatnej pyzk
        try:
            return ZK._ZK__decode_time(self, raw)
        except ValueError:
            return None

    def close_socket(self) -> None:
        try:
            self._ZK__sock.close()
        except Exception:
            pass


class ZkDeviceClient:
    def __init__(self, settings: Settings):
        self.s = settings

    # --- połączenie -------------------------------------------------------
    def _connect(self, udp: bool) -> _SafeZK:
        s = self.s
        zk = _SafeZK(
            s.device_ip, port=s.device_port, timeout=s.device_timeout, password=s.comm_key,
            force_udp=udp,
            ommit_ping=True,  # ICMP bywa zablokowany, a w Dockerze nie ma polecenia ping
            encoding=s.device_encoding,
        )
        zk.helper = _Helper(s.device_ip, s.device_port, s.device_timeout)
        try:
            zk.connect()
        except ZKErrorResponse as exc:
            zk.close_socket()
            if "Unauthenticated" in str(exc):
                raise DeviceAuthError("Terminal odrzucił klucz komunikacji (Comm Key)") from exc
            raise DeviceError(f"Terminal odmówił połączenia: {exc}") from exc
        except DeviceError:
            zk.close_socket()
            raise
        except Exception as exc:
            zk.close_socket()
            proto = "UDP" if udp else "TCP"
            raise DeviceError(
                f"Brak odpowiedzi terminala {s.device_ip}:{s.device_port} po {proto} ({exc})"
            ) from exc
        return zk

    @contextmanager
    def _session(self) -> Iterator[tuple[_SafeZK, str]]:
        order = {"tcp": [False], "udp": [True], "auto": [False, True]}[self.s.device_protocol]
        errors: list[str] = []
        zk = None
        for udp in order:
            try:
                zk = self._connect(udp)
                break
            except DeviceAuthError:
                raise
            except DeviceError as exc:
                errors.append(str(exc))
        if zk is None:
            raise DeviceError("; ".join(errors))
        try:
            yield zk, "UDP" if udp else "TCP"
        except DeviceError:
            raise
        except Exception as exc:
            raise DeviceError(f"Przerwana komunikacja z terminalem: {exc}") from exc
        finally:
            try:
                if not zk.is_enabled:
                    zk.enable_device()
            except Exception:
                log.warning("Nie udało się odblokować klawiatury terminala")
            try:
                zk.disconnect()
            except Exception:
                pass
            zk.close_socket()

    # --- odczyt -----------------------------------------------------------
    @staticmethod
    def _optional(call: Callable[[], T], default: T) -> T:
        """Część firmware'ów nie zna niektórych pytań; błędy sieci przepuszczamy dalej."""
        try:
            return call()
        except (ZKErrorResponse, UnicodeDecodeError, ValueError):
            return default

    def _read_info(self, zk: _SafeZK, proto: str) -> DeviceInfo:
        zk.read_sizes()
        device_time = self._optional(zk.get_time, None)
        drift = int((device_time - self.s.now()).total_seconds()) if device_time else None
        platform = self._optional(zk.get_platform, "")
        return DeviceInfo(
            # Część egzemplarzy ma fabrycznie puste pole „Device Name”
            name=self._optional(zk.get_device_name, "").strip() or platform or "(bez nazwy)",
            serial=self._optional(zk.get_serialnumber, ""),
            firmware=self._optional(zk.get_firmware_version, ""),
            platform=platform,
            protocol=proto,
            users=zk.users,
            logs=zk.records,
            logs_capacity=zk.rec_cap,
            device_time=device_time,
            time_drift_seconds=drift,
        )

    def info(self) -> DeviceInfo:
        with self._session() as (zk, proto):
            return self._read_info(zk, proto)

    def fetch(self) -> DeviceData:
        with self._session() as (zk, proto):
            info = self._read_info(zk, proto)
            if self.s.lock_device_during_read:
                try:
                    zk.disable_device()
                    zk.is_enabled = False
                except ZKErrorResponse:
                    log.warning("Terminal nie pozwala na blokadę – czytam bez niej")
            raw_users = zk.get_users()
            raw_logs = zk.get_attendance()
            expected = zk.records

        data = DeviceData(info=info)
        for user in raw_users:
            user_id = str(user.user_id).strip()
            if not user_id:
                continue
            # pyzk wstawia „NN-<id>”, gdy na terminalu nie wpisano nazwiska
            name = "" if user.name == f"NN-{user.user_id}" else user.name
            data.users.append(DeviceUser(user_id, name, str(user.card) if user.card else None))

        broken = 0
        for entry in raw_logs:
            user_id = str(entry.user_id).strip()
            if entry.timestamp is None or not user_id:
                broken += 1
                continue
            data.punches.append(
                DevicePunch(user_id, entry.timestamp, entry.punch, entry.status)
            )
        if broken:
            data.warnings.append(f"Pominięto uszkodzone rekordy: {broken}")
        if len(raw_logs) < expected:
            data.warnings.append(
                f"Terminal zgłosił {expected} logów, odczytano {len(raw_logs)} – "
                "brakujące zostaną pobrane przy kolejnej synchronizacji"
            )
        return data

    def set_time(self, value: datetime) -> None:
        with self._session() as (zk, _):
            zk.set_time(value)


def make_client(settings: Settings) -> DeviceClient:
    if settings.mock_mode:
        from .mock_device import MockDeviceClient

        return MockDeviceClient(settings)
    return ZkDeviceClient(settings)


def with_retry(call: Callable[[], T], attempts: int, base_delay: float = 1.0) -> T:
    """Ponawia przy błędach sieci, z przerwami 1 s, 2 s, 4 s... (maks. 30 s)."""
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except DeviceAuthError:
            raise
        except DeviceError as exc:
            if attempt == attempts:
                raise
            delay = min(base_delay * 2 ** (attempt - 1), 30)
            log.warning("Próba %s/%s nieudana: %s. Ponawiam za %.0f s", attempt, attempts, exc, delay)
            time.sleep(delay)
    raise AssertionError("attempts >= 1")
