"""Testy od protokołu ZKTeco po CSV, na udawanym terminalu TCP."""
import json
from datetime import datetime, time, timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook
from fastapi.testclient import TestClient

from app import device, portal, sync
from app.config import Settings, store
from app.database import open_session
from app.main import app
from app.models import Base, Employee, EmployeePin, PortalSession, Punch, SyncLog

from .fake_device import FakeDevice

AUTH = ("admin", "zażółć")
DAY = datetime(2026, 3, 10)


def t(hour, minute=0, second=0, day=0):
    return DAY + timedelta(days=day, hours=hour, minutes=minute, seconds=second)


@pytest.fixture
def terminal():
    fake = FakeDevice()
    fake.users = [(1, "12", "Łucja Żak", 777), (2, "007", "", 0)]
    fake.logs = [("12", t(8), 1, 0), ("12", t(16, 30), 1, 1), ("007", t(9), 15, 0)]
    fake.now = lambda: store.get().now()
    yield fake
    fake.close()


@pytest.fixture
def client(terminal, monkeypatch):
    monkeypatch.setattr(device.time, "sleep", lambda _: None)
    for mock in (False, True):
        with open_session(mock) as db:
            for table in reversed(Base.metadata.sorted_tables):
                db.execute(table.delete())
            db.commit()
    store.save(Settings(device_ip="127.0.0.1", device_port=terminal.port, device_timeout=1,
                        device_protocol="tcp", sync_interval_minutes=0))
    sync.reset_state()
    with TestClient(app, base_url="http://rcp.local") as c:
        c.auth = AUTH
        yield c


def employee(client, user_id):
    return next(e for e in client.get("/api/employees").json() if e["device_user_id"] == user_id)


def report(client, user_id="12", month="2026-03"):
    return client.get("/api/reports/monthly", params={
        "month": month, "employee_id": employee(client, user_id)["id"]}).json()


def configure(client, **changes):
    r = client.put("/api/settings", json={**store.get().model_dump(), **changes})
    assert r.status_code == 200, r.text


# --- terminal ---------------------------------------------------------------
def test_device_info_and_polish_names(client):
    info = client.post("/api/device/test").json()
    assert (info["name"], info["serial"], info["platform"]) == (
        "ZMM220_TFT", "SN123", "ZMM220_TFT")
    assert info["firmware"] == "Ver 8.0.4.1-20171116"
    assert (info["users"], info["logs"], info["protocol"]) == (2, 3, "TCP")
    assert abs(info["time_drift_seconds"]) <= 2
    client.post("/api/sync")
    assert employee(client, "12")["name"] == "Łucja Żak"
    assert employee(client, "12")["card_number"] == "777"
    assert employee(client, "007")["name"] == "Pracownik 007"


def test_resync_adds_only_new_logs(client, terminal):
    assert client.post("/api/sync").json()["new_punches"] == 3
    assert client.post("/api/sync").json()["new_punches"] == 0
    terminal.logs.append(("007", t(17), 15, 1))
    assert client.post("/api/sync").json()["new_punches"] == 1


def test_terminal_is_locked_then_released_even_after_error(client, terminal):
    client.post("/api/sync")
    assert terminal.commands.count(1003) == terminal.commands.count(1002) == 1
    terminal.commands.clear()
    original = terminal.log_blob
    terminal.log_blob = lambda: 1 / 0  # terminal zrywa połączenie w trakcie odczytu logów
    assert client.post("/api/sync").status_code == 502
    terminal.log_blob = original
    assert client.post("/api/sync").json()["ok"]


def test_retry_after_dropped_connection(client, terminal):
    terminal.drop_connections = 2
    assert client.post("/api/sync").json()["new_punches"] == 3


def test_comm_key(client, terminal):
    terminal.comm_key = 1234
    r = client.post("/api/sync")
    assert r.status_code == 502 and "Comm Key" in r.json()["detail"]
    assert terminal.commands.count(1000) == 1  # złego klucza nie ponawiamy
    configure(client, comm_key=1234)
    assert client.post("/api/sync").json()["ok"]


def test_offline_is_reported_and_logged(client, terminal):
    client.post("/api/sync")
    terminal.close()
    assert client.post("/api/sync").status_code == 502
    d = client.get("/api/dashboard").json()
    assert d["device"]["online"] is False and d["device"]["error"]
    assert d["sync_logs"][0]["ok"] is False and d["last_ok_sync"]["ok"] is True


def test_corrupted_log_does_not_block_others(client, terminal):
    # 31 lutego: format terminala dopuszcza taką liczbę, a datetime już nie
    terminal.logs.append(("12", ((26 * 12 + 1) * 31 + 30) * 86400, 1, 0))
    r = client.post("/api/sync").json()
    assert r["new_punches"] == 3 and "uszkodzone rekordy: 1" in r["message"]


def test_log_of_user_removed_from_terminal(client, terminal):
    terminal.logs.append(("99", t(8), 1, 0))
    client.post("/api/sync")
    assert employee(client, "99")["on_device"] is False


def test_clock_drift_warning_and_auto_fix(client, terminal):
    terminal.now = lambda: store.get().now() - timedelta(hours=1)
    assert "różni się" in client.post("/api/sync").json()["message"]
    assert 202 not in terminal.commands
    configure(client, auto_set_device_time=True)
    assert "Skorygowano" in client.post("/api/sync").json()["message"]
    assert 202 in terminal.commands


# --- czas pracy i korekty -------------------------------------------------------
def test_monthly_report(client):
    client.post("/api/sync")
    r = report(client)
    assert len(r["days"]) == 31
    assert r["totals"] == {"worked_minutes": 510, "days_worked": 1, "days_to_review": 0,
                           "amount_grosze": None}
    client.patch(f"/api/employees/{r['employee']['id']}", json={"active": True})
    assert employee(client, "12")["name"] == "Łucja Żak"  # PATCH nie rusza innych pól


def test_missing_out_fixed_manually_with_history(client):
    client.post("/api/sync")
    r = report(client, "007")
    assert r["days"][9]["status"] == "review"
    emp = r["employee"]["id"]
    body = {"employee_id": emp, "timestamp": "2026-03-10T17:00:00", "note": "zapomniał karty"}
    assert client.post("/api/punches", json=body).status_code == 201
    assert client.post("/api/punches", json=body).status_code == 409
    day = report(client, "007")["days"][9]
    assert (day["status"], day["worked_minutes"], day["manual"]) == ("ok", 480, True)
    audit = client.get(f"/api/employees/{emp}/audit", params={"day": "2026-03-10"}).json()
    assert [(a["action"], a["note"], a["author"]) for a in audit] == [
        ("create", "zapomniał karty", "admin")]


def test_corrections_survive_resync(client):
    client.post("/api/sync")
    first, last = report(client)["days"][9]["punches"]
    client.patch(f"/api/punches/{first['id']}", json={"timestamp": "2026-03-10T07:30:00"})
    client.delete(f"/api/punches/{last['id']}")
    assert client.post("/api/sync").json()["new_punches"] == 0
    day = report(client)["days"][9]
    assert day["status"] == "review"
    assert day["punches"][0]["timestamp"] == "2026-03-10T07:30:00"
    assert day["punches"][0]["device_timestamp"] == "2026-03-10T08:00:00"
    client.post(f"/api/punches/{last['id']}/restore")
    assert report(client)["days"][9]["worked_minutes"] == 540


def test_future_and_timezone_aware_punches_rejected(client):
    client.post("/api/sync")
    emp = employee(client, "12")["id"]
    for ts in ("2099-01-01T08:00:00", "2026-03-10T08:00:00Z"):
        r = client.post("/api/punches", json={"employee_id": emp, "timestamp": ts})
        assert r.status_code == 422


def test_night_shift_over_month_end(client, terminal):
    terminal.logs = [("12", datetime(2026, 3, 31, 18), 1, 0), ("12", datetime(2026, 4, 1, 2), 1, 1)]
    client.post("/api/sync")
    assert report(client)["totals"]["days_to_review"] == 1
    configure(client, day_start_hour=4)
    assert report(client)["totals"]["worked_minutes"] == 480
    assert report(client, month="2026-04")["totals"]["days_worked"] == 0


# --- CSV --------------------------------------------------------------------------
def test_csv_for_polish_excel(client):
    client.post("/api/sync")
    emp = employee(client, "12")["id"]
    client.patch(f"/api/employees/{emp}", json={"custom_name": "=Żółć;1"})
    r = client.get("/api/reports/monthly.csv", params={"month": "2026-03", "employee_id": emp})
    assert r.content.startswith(b"\xef\xbb\xbf")
    assert 'filename="rcp_2026-03_12.csv"' in r.headers["content-disposition"]
    lines = r.content.decode("utf-8-sig").split("\r\n")
    assert len(lines) == 1 + 31 + 1 + 1
    assert lines[10] == '12;"\'=Żółć;1";2026-03-10;wt;08:00 - 16:30;8:30;8,50;OK;'
    everyone = client.get("/api/reports/monthly.csv", params={"month": "2026-03"})
    assert everyone.content.decode("utf-8-sig").count("RAZEM") == 2


# --- symulator i ustawienia ---------------------------------------------------------
def test_mock_data_is_repeatable_and_kept_apart(client):
    client.post("/api/sync")
    configure(client, mock_mode=True)
    assert client.get("/api/employees").json() == []
    assert client.post("/api/sync").json()["new_punches"] > 200
    assert client.post("/api/sync").json()["new_punches"] <= 1  # zegar mógł przejść dalej
    configure(client, mock_mode=False)
    assert {e["device_user_id"] for e in client.get("/api/employees").json()} == {"12", "007"}


def test_settings_validation_and_persistence(client):
    base = store.get().model_dump()
    for bad in ({"device_port": 0}, {"device_ip": "1.2.3.4; rm"}, {"timezone": "Mars/X"}):
        assert client.put("/api/settings", json={**base, **bad}).status_code == 422
    configure(client, duplicate_window_seconds=455)
    assert store._load().duplicate_window_seconds == 455


# --- dostęp ---------------------------------------------------------------------------
def test_authentication_and_csrf(client):
    anonymous = TestClient(app)
    assert anonymous.get("/api/health").status_code == 200
    for path in ("/", "/api/employees", "/static/app.js", "/api/reports/monthly.csv?month=2026-03"):
        assert anonymous.get(path).status_code == 401
    assert client.get("/").status_code == 200
    assert client.post("/api/sync", headers={"Origin": "http://evil.example"}).status_code == 403
    assert client.post("/api/sync", headers={"Origin": "http://rcp.local"}).status_code == 200


def test_database_models_have_no_device_passwords():
    columns = {c.name for m in (Employee, Punch) for c in m.__table__.columns}
    assert not any("password" in c for c in columns)


# --- bez nadgodzin i Excel ---------------------------------------------------------
def workbook(client, **params):
    r = client.get("/api/reports/monthly.xlsx", params={"month": "2026-03", **params})
    assert r.status_code == 200 and '.xlsx"' in r.headers["content-disposition"]
    return load_workbook(BytesIO(r.content))


def test_no_overtime_anywhere_and_old_config_accepted(client):
    client.post("/api/sync")
    # config.json z poprzedniej wersji ma pola, których już nie ma
    old = {**store.get().model_dump(), "flexible_hours": False, "default_daily_norm_minutes": 480}
    store._path.write_text(json.dumps(old))
    assert store._load() == store.get()
    assert "overtime" not in json.dumps(report(client))
    csv = client.get("/api/reports/monthly.csv", params={"month": "2026-03"})
    lines = csv.content.decode("utf-8-sig").split("\r\n")
    assert "Nadgodziny" not in lines[0]
    assert {line.count(";") for line in lines if line} == {8}


def test_excel(client):
    client.post("/api/sync")
    emp = employee(client, "12")["id"]
    client.patch(f"/api/employees/{emp}", json={"custom_name": "=Jan/Żak[1]"})
    book = workbook(client)
    assert book.sheetnames == ["Podsumowanie", "=Jan Żak 1", "Pracownik 007"]
    ws = book["=Jan Żak 1"]
    assert (ws["A3"].value, ws["A3"].data_type) == ("=Jan/Żak[1]", "s")
    assert "Nadgodziny" not in [c.value for c in ws[6]]
    row = [c.value for c in ws[16]]
    assert row[2:4] == [time(8), time(16, 30)] and row[5] == timedelta(hours=8, minutes=30)
    assert ws["F38"].value == timedelta(hours=8, minutes=30)
    assert len(ws._images) == 1
    assert len(workbook(client, employee_id=emp).sheetnames) == 1


def test_excel_totals_over_24_hours_and_same_names(client, terminal):
    terminal.users = [(1, "12", "Jan", 0), (2, "007", "jan", 0)]
    terminal.logs = [("12", t(8, day=d), 1, 0) for d in range(5)]
    terminal.logs += [("12", t(18, day=d), 1, 1) for d in range(5)]
    client.post("/api/sync")
    book = workbook(client)
    assert len({n.casefold() for n in book.sheetnames}) == 3
    cell = book["Podsumowanie"]["C9"]
    assert cell.value == timedelta(hours=50) and cell.number_format == "[h]:mm"


# --- stawka godzinowa --------------------------------------------------------------------
def set_rate(client, employee_id, grosze, day):
    return client.put(f"/api/employees/{employee_id}/rates",
                      json={"grosze": grosze, "valid_from": day})


def show_amounts(client):
    assert client.put("/api/settings", json={**client.get("/api/settings").json(), "show_amounts": True}).status_code == 200


def test_rate_change_keeps_earlier_days(client, terminal):
    show_amounts(client)
    terminal.logs = []
    for d in (0, 1):  # 10 i 11 marca po 8 h 20 min
        terminal.logs += [("12", t(8, day=d), 1, 0), ("12", t(16, 20, day=d), 1, 1)]
    client.post("/api/sync")
    assert report(client)["totals"]["amount_grosze"] is None
    emp = employee(client, "12")["id"]
    assert set_rate(client, emp, 3050, "2026-06-01").json()["rates"][0]["grosze"] == 3050
    assert report(client)["totals"]["amount_grosze"] == 50833  # pierwsza stawka działa wstecz
    set_rate(client, emp, 3000, "2026-03-01")
    rates = set_rate(client, emp, 4000, "2026-03-11").json()["rates"]
    r = report(client)
    assert [d["amount_grosze"] for d in r["days"][9:11]] == [25000, 33333]
    assert r["totals"]["amount_grosze"] == 58333 and r["month_rates"] == [3000, 4000]
    set_rate(client, emp, 6000, "2026-03-11")  # ta sama data = poprawka, nie duplikat
    assert report(client)["totals"]["amount_grosze"] == 75000
    client.delete(f"/api/employees/{emp}/rates/{rates[1]['id']}")
    assert report(client)["totals"]["amount_grosze"] == 50000


def test_rate_validation(client):
    client.post("/api/sync")
    emp = employee(client, "12")["id"]
    for grosze, day in ((0, "2026-03-01"), (-5, "2026-03-01"), (3000, "0001-01-01")):
        assert set_rate(client, emp, grosze, day).status_code == 422
    assert client.delete(f"/api/employees/{emp}/rates/999").status_code == 404


def test_amounts_hidden_by_default(client):
    client.post("/api/sync")
    emp = employee(client, "12")["id"]
    set_rate(client, emp, 3150, "2026-01-01")
    r = report(client)
    assert r["totals"]["amount_grosze"] is None and r["month_rates"] == []
    assert r["totals"]["worked_minutes"] == 510
    cells = [str(c.value) for ws in workbook(client) for row in ws for c in row]
    csv = client.get("/api/reports/monthly.csv", params={"month": "2026-03"}).content.decode("utf-8-sig")
    for text in ("Kwota", "Stawka", "stawka", "31,50", "267"):
        assert not any(text in c for c in cells) and text not in csv
    assert employee(client, "12")["rate_grosze"] == 3150  # stawka nie została skasowana


def test_amounts_in_excel_and_csv(client):
    show_amounts(client)
    client.post("/api/sync")
    emp = employee(client, "12")["id"]
    set_rate(client, emp, 3150, "2026-01-01")
    book = workbook(client)
    assert [c.value for c in book["Podsumowanie"][6]][3:5] == ["Stawka", "Kwota"]
    assert "Kwota" not in [c.value for c in book["Pracownik 007"][6]]  # bez stawki
    ws = book["Łucja Żak"]
    assert ws["G16"].value == ws["G38"].value == 267.75 and "31,50 zł" in ws["A4"].value
    csv = client.get("/api/reports/monthly.csv", params={"month": "2026-03"})
    lines = [x for x in csv.content.decode("utf-8-sig").split("\r\n") if x]
    assert any(";8:30;8,50;267,75;OK;" in x for x in lines)
    assert {x.count(";") for x in lines} == {9}


# --- grafik --------------------------------------------------------------------------------
def plan(client, employee_id, days, start=None, end=None, **extra):
    return client.put("/api/schedule", json={
        "employee_id": employee_id, "days": days, "start": start, "end": end, **extra})


def week(client, day="2026-03-11"):
    return client.get("/api/schedule", params={"day": day}).json()


def test_schedule_week_edit_and_copy(client):
    client.post("/api/sync")
    a, b = employee(client, "12")["id"], employee(client, "007")["id"]
    assert plan(client, a, ["2026-03-09", "2026-03-10"], "16:00", "01:00", note="bar").status_code == 200
    plan(client, a, ["2026-03-10"], "08:00", "12:00")  # nadpisuje, nie dubluje
    plan(client, b, ["2026-03-09"], absent=True)
    data = week(client)
    assert data["start"] == "2026-03-09" and data["people"] == [1, 1, 0, 0, 0, 0, 0]
    row = next(e for e in data["employees"] if e["id"] == a)
    assert row["days_planned"] == 2
    assert row["shifts"]["2026-03-09"]["label"] == "16:00–01:00"
    plan(client, a, ["2026-03-16"], "09:00", "10:00")
    copied = client.post("/api/schedule/copy", params={"day": "2026-03-18"}).json()
    assert copied == {"added": 1}  # zajęte pole i nieobecność pominięte
    row = next(e for e in week(client, "2026-03-16")["employees"] if e["id"] == a)
    assert row["shifts"]["2026-03-16"]["start"] == "09:00"
    client.delete("/api/schedule", params={"employee_id": a, "day": "2026-03-16"})
    row = next(e for e in week(client, "2026-03-16")["employees"] if e["id"] == a)
    assert list(row["shifts"]) == ["2026-03-17"]


def test_schedule_validation(client):
    client.post("/api/sync")
    a = employee(client, "12")["id"]
    assert plan(client, a, ["2026-03-09"], None, "18:00").status_code == 422
    assert plan(client, a, ["2026-03-09"], "25:00").status_code == 422
    assert plan(client, a, ["2026-03-09"], "10:00", "10:00").status_code == 422
    assert plan(client, a, []).status_code == 422
    assert plan(client, 9999, ["2026-03-09"]).status_code == 404


def test_planned_day_without_punches_needs_review(client, terminal):
    client.post("/api/sync")
    a = employee(client, "12")["id"]
    set_rate(client, a, 3000, "2026-01-01")
    plan(client, a, ["2026-03-10", "2026-03-12"])  # elastycznie, bez godzin
    r = report(client)
    day = r["days"][11]
    assert day["status"] == "review" and day["alerts"] == ["Brak odbić, w grafiku: pracuje"]
    assert day["amount_grosze"] is None
    assert r["days"][9]["status"] == "ok"
    assert (r["totals"]["days_worked"], r["totals"]["days_to_review"]) == (1, 1)
    plan(client, a, ["2026-03-12"], absent=True)
    assert report(client)["totals"]["days_to_review"] == 0


def test_no_absence_alarm_until_clock_was_read(client, terminal):
    client.post("/api/sync")
    a = employee(client, "12")["id"]
    today = store.get().now().date()
    tomorrow = today + timedelta(days=1)
    plan(client, a, [tomorrow.isoformat()])
    days = report(client, month=f"{tomorrow:%Y-%m}")["days"]
    assert days[tomorrow.day - 1]["status"] == "empty"
    plan(client, a, ["2026-03-12"])
    with open_session(False) as db:  # ostatni udany odczyt sprzed zmiany
        for entry in db.query(SyncLog):
            entry.finished_at = datetime(2026, 3, 12, 20)
        db.commit()
    assert report(client)["days"][11]["status"] == "empty"


def test_dashboard_shows_who_is_scheduled(client):
    client.post("/api/sync")
    a = employee(client, "12")["id"]
    today = store.get().now().date().isoformat()
    plan(client, a, [today], "00:00", "23:59")
    rows = client.get("/api/dashboard").json()["scheduled"]
    assert [(r["employee_id"], r["hours"]) for r in rows] == [(a, "00:00–23:59")]
    plan(client, a, [today])
    row = client.get("/api/dashboard").json()["scheduled"][0]
    assert (row["hours"], row["state"]) == ("pracuje", "waiting")  # bez godzin nie ma spóźnień


def test_schedule_excel(client):
    client.post("/api/sync")
    a = employee(client, "12")["id"]
    plan(client, a, ["2026-03-10"], "10:00", note="kuchnia")
    r = client.get("/api/schedule.xlsx", params={"day": "2026-03-10"})
    ws = load_workbook(BytesIO(r.content)).active
    assert ws["C6"].value == "wt 10.03" and ws["C8"].value == "od 10:00\nkuchnia"
    assert ws["I8"].value == 1
    sheet = workbook(client, employee_id=a).active
    assert [c.value for c in sheet[6]][-2:] == ["Grafik", "Uwagi"]
    assert sheet["G16"].value == "od 10:00"


# --- strona pracownika /moje ------------------------------------------------------------------
@pytest.fixture
def worker(client):
    """Przeglądarka pracownika: bez hasła administratora."""
    portal._failures.clear()
    client.post("/api/sync")
    return TestClient(app, base_url="http://rcp.local")


def give_pin(client, user_id="12"):
    return client.post(f"/api/employees/{employee(client, user_id)['id']}/pin").json()["pin"]


def login(worker, number, pin):
    return worker.post("/api/moje/login", json={"number": number, "pin": pin})


def mine(worker):
    return worker.get("/api/moje/godziny", params={"month": "2026-03"})


def test_worker_sees_only_own_hours(client, worker):
    emp = employee(client, "12")["id"]
    set_rate(client, emp, 3000, "2026-01-01")
    plan(client, emp, ["2026-03-20"], note="bar")
    assert worker.get("/moje").status_code == 200
    assert mine(worker).status_code == 401
    assert login(worker, "12", "000000").status_code == 401  # dostęp nienadany
    pin = give_pin(client)
    assert employee(client, "12")["has_pin"] and not employee(client, "007")["has_pin"]
    assert login(worker, "12", pin).status_code == 200
    r = mine(worker)
    data = r.json()
    assert data["name"] == "Łucja Żak" and data["totals"]["worked_minutes"] == 510
    assert data["days"][19]["shift"] == {"label": "pracuje", "absent": False, "note": "bar"}
    for secret in ("grosze", "rate", "amount", "Pracownik 007", "punch_code"):
        assert secret not in r.text
    # cudzy numer w zapytaniu niczego nie zmienia, a panel administratora jest zamknięty
    other = worker.get("/api/moje/godziny", params={
        "month": "2026-03", "employee_id": employee(client, "007")["id"]})
    assert other.json()["name"] == "Łucja Żak"
    for path in ("/", "/api/employees", "/api/dashboard", "/api/schedule?day=2026-03-10",
                 "/api/moje/", "/api/moje/../employees", "/static/app.js"):
        assert worker.get(path).status_code == 401, path
    assert worker.post("/api/punches", json={}).status_code == 401


def test_worker_access_can_be_revoked(client, worker):
    emp = employee(client, "12")["id"]
    old = give_pin(client)
    login(worker, "12", old)
    new = give_pin(client)  # nowy PIN wylogowuje stare urządzenia
    assert mine(worker).status_code == 401
    assert old == new or login(worker, "12", old).status_code == 401
    assert login(worker, "12", new).status_code == 200
    client.patch(f"/api/employees/{emp}", json={"active": False})
    assert mine(worker).status_code == 401 and login(worker, "12", new).status_code == 401
    client.patch(f"/api/employees/{emp}", json={"active": True})
    assert mine(worker).status_code == 200
    client.delete(f"/api/employees/{emp}/pin")
    assert mine(worker).status_code == 401


def test_worker_logout_and_expiry(client, worker):
    pin = give_pin(client)
    login(worker, "12", pin)
    token = worker.cookies.get("rcp_moje")
    worker.post("/api/moje/logout")
    worker.cookies.set("rcp_moje", token, path="/api/moje")
    assert mine(worker).status_code == 401  # skradzione ciasteczko po wylogowaniu nie działa
    worker.cookies.clear()
    login(worker, "12", pin)
    with open_session(False) as db:
        db.query(PortalSession).update({"expires_at": datetime(2020, 1, 1)})
        db.commit()
    assert mine(worker).status_code == 401


def test_pin_guessing_is_limited(client, worker):
    pin = give_pin(client)
    wrong = "111111" if pin != "111111" else "222222"
    assert [login(worker, "12", wrong).status_code for _ in range(6)] == [401] * 5 + [429]
    assert login(worker, "12", pin).status_code == 429  # nawet dobry PIN czeka
    assert login(worker, "12", give_pin(client)).status_code == 200  # nowy PIN zdejmuje blokadę
    evil = worker.post("/api/moje/login", json={"number": "12", "pin": pin},
                       headers={"Origin": "http://evil.example"})
    assert evil.status_code == 403
    with open_session(False) as db:
        assert pin not in str([vars(p) for p in db.query(EmployeePin)])


def test_public_port_serves_only_employee_page(client):
    from app.public import app as public_app

    portal._failures.clear()
    client.post("/api/sync")
    pin = give_pin(client)
    assert len(pin) == 8
    web = TestClient(public_app, base_url="https://rsp.example.ts.net")
    assert web.get("/").url.path == "/moje"
    for path in ("/static/moje.js", "/static/tailwind.css", "/static/logo.png", "/static/icon.png"):
        assert web.get(path).status_code == 200
    r = web.post("/api/moje/login", json={"number": "12", "pin": pin},
                 headers={"Origin": "https://rsp.example.ts.net"})
    assert r.status_code == 200 and mine(web).json()["name"] == "Łucja Żak"
    for path in ("/api/employees", "/api/dashboard", "/api/settings", "/static/app.js", "/docs",
                 "/openapi.json", "/static/../api/employees", "/moje/", "//api/employees"):
        assert web.get(path, auth=AUTH).status_code == 404, path
    assert web.post("/api/sync", auth=AUTH).status_code == 404
