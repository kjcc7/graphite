"""Logika podliczania czasu pracy – czyste funkcje, bez bazy i sieci."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Iterable, Protocol
from zoneinfo import ZoneInfo

# Kody klawiszy funkcyjnych ZKTeco. Wyjście na przerwę kończy odcinek pracy,
# powrót z przerwy zaczyna nowy.
CODE_DIRECTION = {0: "in", 1: "out", 2: "out", 3: "in", 4: "in", 5: "out"}

OK, REVIEW, IN_PROGRESS, EMPTY = "ok", "review", "in_progress", "empty"


class PunchLike(Protocol):
    id: int
    timestamp: datetime
    punch_code: int | None
    direction: str | None
    edited: bool
    source: str


@dataclass
class Pair:
    start: PunchLike | None
    end: PunchLike | None


@dataclass
class DayResult:
    pairs: list[Pair] = field(default_factory=list)
    worked_minutes: int = 0
    status: str = EMPTY
    alerts: list[str] = field(default_factory=list)
    ignored_ids: list[int] = field(default_factory=list)


def workday(ts: datetime, day_start_hour: int) -> date:
    """Doba pracownicza: przy day_start_hour=4 odbicie o 02:15 należy do poprzedniego dnia."""
    return (ts - timedelta(hours=day_start_hour)).date()


def elapsed_seconds(start: datetime, end: datetime, tz: ZoneInfo) -> int:
    """Rzeczywisty czas między odbiciami, poprawny także w noc zmiany czasu."""
    a = start.replace(tzinfo=tz).astimezone(timezone.utc)
    b = end.replace(tzinfo=tz).astimezone(timezone.utc)
    return max(0, int((b - a).total_seconds()))


def punch_direction(punch: PunchLike) -> str | None:
    if punch.direction:
        return punch.direction
    return CODE_DIRECTION.get(punch.punch_code) if punch.punch_code is not None else None


def _drop_repeats(
    punches: list[PunchLike], window: int, use_status: bool
) -> tuple[list[PunchLike], list[int]]:
    """Usuwa przypadkowe podwójne odbicia. Wpisy administratora są zawsze respektowane."""
    kept: list[PunchLike] = []
    ignored: list[int] = []
    for punch in punches:
        if kept and window and punch.source == "device" and not punch.edited:
            close = (punch.timestamp - kept[-1].timestamp).total_seconds() <= window
            same = not use_status or punch_direction(punch) == punch_direction(kept[-1])
            if close and same:
                ignored.append(punch.id)
                continue
        kept.append(punch)
    return kept, ignored


def _pair_chronologically(punches: list[PunchLike]) -> list[Pair]:
    return [
        Pair(punches[i], punches[i + 1] if i + 1 < len(punches) else None)
        for i in range(0, len(punches), 2)
    ]


def _pair_by_status(punches: list[PunchLike]) -> tuple[list[Pair], bool]:
    pairs: list[Pair] = []
    open_in: PunchLike | None = None
    unknown = False
    for punch in punches:
        direction = punch_direction(punch)
        if direction is None:  # np. kod 255 – terminal nie zapisał kierunku
            unknown = True
            direction = "out" if open_in else "in"
        if direction == "in":
            if open_in:
                pairs.append(Pair(open_in, None))
            open_in = punch
        else:
            pairs.append(Pair(open_in, punch))
            open_in = None
    if open_in:
        pairs.append(Pair(open_in, None))
    return pairs, unknown


def analyze_day(
    punches: Iterable[PunchLike],
    *,
    mode: str = "chronological",
    duplicate_window: int = 60,
    tz: ZoneInfo = ZoneInfo("Europe/Warsaw"),
    is_today: bool = False,
) -> DayResult:
    ordered = sorted(punches, key=lambda p: (p.timestamp, p.id))
    if not ordered:
        return DayResult()

    use_status = mode == "status"
    kept, ignored = _drop_repeats(ordered, duplicate_window, use_status)
    result = DayResult(ignored_ids=ignored)
    if use_status:
        result.pairs, unknown = _pair_by_status(kept)
        if unknown:
            result.alerts.append("Terminal nie zapisał kierunku odbicia")
    else:
        result.pairs = _pair_chronologically(kept)

    seconds = 0
    at_work = False
    for index, pair in enumerate(result.pairs):
        if pair.start and pair.end:
            seconds += elapsed_seconds(pair.start.timestamp, pair.end.timestamp, tz)
        elif pair.start:
            if is_today and index == len(result.pairs) - 1:
                at_work = True  # zmiana trwa, to jeszcze nie jest błąd
            else:
                result.alerts.append(f"Brak wyjścia po {pair.start.timestamp:%H:%M}")
        else:
            result.alerts.append(f"Brak wejścia przed {pair.end.timestamp:%H:%M}")

    result.worked_minutes = seconds // 60
    result.status = REVIEW if result.alerts else IN_PROGRESS if at_work else OK
    return result


def rate_on(rates: list[tuple[date, int]], day: date) -> int | None:
    """Stawka (gr/godz.) z danego dnia. `rates` rosnąco wg daty; pierwsza działa też wstecz."""
    if not rates:
        return None
    current = rates[0][1]
    for valid_from, grosze in rates:
        if valid_from <= day:
            current = grosze
    return current


def to_grosze(minute_grosze: int) -> int:
    """Suma minut × (gr/godz.) zamieniona na grosze, zaokrąglona od połowy w górę."""
    return (minute_grosze + 30) // 60


def is_at_work(result: DayResult) -> bool:
    return bool(result.pairs) and result.pairs[-1].start is not None and result.pairs[-1].end is None
