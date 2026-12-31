from dataclasses import dataclass
from datetime import date, datetime

import pytest

from app.worktime import analyze_day, workday


@dataclass
class P:
    timestamp: datetime
    punch_code: int | None = 0
    direction: str | None = None
    source: str = "device"
    edited: bool = False
    id: int = 0


def at(text, code=0, day="2026-03-10", **kw):
    fmt = "%Y-%m-%d %H:%M:%S" if text.count(":") == 2 else "%Y-%m-%d %H:%M"
    ts = datetime.strptime(f"{day} {text}", fmt)
    return P(ts, code, id=int(ts.timestamp()), **kw)


def run(*punches, **kw):
    return analyze_day(punches, norm_minutes=kw.pop("norm", 480), **kw)


def test_simple_day_with_overtime_and_unsorted_input():
    r = run(at("16:30"), at("08:00"))
    assert (r.worked_minutes, r.overtime_minutes, r.status) == (510, 30, "ok")


def test_break_is_not_counted():
    r = run(at("08:00"), at("12:00"), at("12:30"), at("16:30"))
    assert (r.worked_minutes, r.overtime_minutes, len(r.pairs)) == (480, 0, 2)


def test_odd_count_goes_to_review():
    r = run(at("08:00"), at("12:00"), at("12:30"))
    assert r.status == "review" and r.worked_minutes == 240
    assert r.alerts == ["Brak wyjścia po 12:30"]


def test_open_shift_today_is_in_progress():
    r = run(at("08:00"), is_today=True)
    assert r.status == "in_progress" and not r.alerts


def test_double_tap_ignored_but_manual_kept():
    assert run(at("08:00:00"), at("08:00:20"), at("16:00")).worked_minutes == 480
    r = run(at("08:00:00"), at("08:00:20", source="manual"), at("16:00"))
    assert r.status == "review"
    assert run(at("08:00:00"), at("08:00:20"), duplicate_window=0).status == "ok"


def test_status_mode():
    r = run(at("08:00", 0), at("12:00", 2), at("12:30", 3), at("16:30", 1), mode="status")
    assert (r.worked_minutes, r.status) == (480, "ok")


def test_status_mode_detects_missing_out_and_missing_in():
    r = run(at("08:00", 0), at("12:00", 0), at("16:00", 1), at("17:00", 1), mode="status")
    assert r.worked_minutes == 240
    assert r.alerts == ["Brak wyjścia po 08:00", "Brak wejścia przed 17:00"]


def test_status_mode_unknown_code_is_flagged_and_override_wins():
    assert run(at("08:00", 255), at("16:00", 255), mode="status").status == "review"
    r = run(at("08:00", 255, direction="in"), at("16:00", 0, direction="out"), mode="status")
    assert (r.worked_minutes, r.status) == (480, "ok")


def test_workday_boundary():
    assert workday(datetime(2026, 3, 11, 2, 15), 4) == date(2026, 3, 10)
    assert workday(datetime(2026, 3, 11, 4, 0), 4) == date(2026, 3, 11)


@pytest.mark.parametrize("day,following,hours", [
    ("2026-03-28", "2026-03-29", 7),  # czas letni: noc krótsza o godzinę
    ("2026-10-24", "2026-10-25", 9),  # czas zimowy: noc dłuższa
])
def test_dst_night(day, following, hours):
    assert run(at("22:00", day=day), at("06:00", day=following)).worked_minutes == hours * 60


def test_empty():
    assert run().status == "empty"
