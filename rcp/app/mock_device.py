"""Symulator terminala.

Dane są deterministyczne (ziarno = pracownik + dzień), więc kolejne odczyty zwracają
te same logi, tak jak prawdziwy zegar – można na nim sprawdzić deduplikację.
Obejmują bieżący miesiąc i dwa poprzednie, łącznie z typowymi problemami:
brakiem wyjścia, podwójnym odbiciem i pracownikiem bez nazwiska.
"""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta

from .config import Settings
from .device import DeviceData, DeviceInfo, DevicePunch, DeviceUser

USERS = [
    DeviceUser("1", "Anna Żółkiewska", "1200451"),
    DeviceUser("2", "Łukasz Gęśla", "1200452"),
    DeviceUser("3", "Michał Ćwik", "1200453"),
    DeviceUser("4", "Zofia Świątek", None),
    DeviceUser("5", "", "1200455"),
    DeviceUser("6", "Paweł Źródlak", None),
]
START_HOURS = {"1": 7, "2": 8, "3": 8, "4": 6, "5": 9, "6": 14}


def _day(user_id: str, day: date) -> list[DevicePunch]:
    rnd = random.Random(f"{user_id}|{day.isoformat()}")
    if rnd.random() < (0.92 if day.weekday() >= 5 else 0.06):
        return []  # weekend albo nieobecność

    start = datetime.combine(day, time(START_HOURS[user_id])) + timedelta(
        minutes=rnd.randint(-12, 9), seconds=rnd.randint(0, 59)
    )
    end = start + timedelta(minutes=480 + rnd.choice([-20, 0, 3, 6, 10, 15, 45, 90]))
    entry = [(start, 0)]
    if rnd.random() < 0.05:
        entry.append((start + timedelta(seconds=rnd.randint(3, 20)), 0))  # podwójne odbicie
    if rnd.random() < 0.25:
        leave = start + timedelta(hours=4, minutes=rnd.randint(0, 30))
        entry += [(leave, 2), (leave + timedelta(minutes=rnd.randint(15, 35)), 3)]
    if rnd.random() > 0.05:  # 5% dni bez odbicia wyjścia
        entry.append((end, 1))
    return [DevicePunch(user_id, ts, code, 1) for ts, code in entry]


class MockDeviceClient:
    def __init__(self, settings: Settings):
        self.s = settings

    def _punches(self) -> list[DevicePunch]:
        now = self.s.now()
        day = now.date().replace(day=1)
        for _ in range(2):
            day = (day - timedelta(days=1)).replace(day=1)
        result = []
        while day <= now.date():
            for user in USERS:
                result += [p for p in _day(user.user_id, day) if p.timestamp <= now]
            day += timedelta(days=1)
        return sorted(result, key=lambda p: p.timestamp)

    def info(self) -> DeviceInfo:
        return DeviceInfo(
            name="Symulator ZMM220_TFT", serial="MOCK0000001", firmware="Ver 8.0.4.1 (mock)",
            platform="ZMM220_TFT", protocol="MOCK", users=len(USERS), logs=len(self._punches()),
            logs_capacity=100_000, device_time=self.s.now(), time_drift_seconds=0,
        )

    def fetch(self) -> DeviceData:
        return DeviceData(info=self.info(), users=list(USERS), punches=self._punches())

    def set_time(self, value: datetime) -> None:
        return None
