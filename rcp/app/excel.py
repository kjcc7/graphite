"""Zestawienie miesięczne w Excelu: arkusz zbiorczy i arkusz na każdego pracownika.

Sumy są zapisane jako gotowe wartości, a nie formuły, bo podgląd plików na iPadzie
nie przelicza formuł i pokazałby puste komórki.
"""
from __future__ import annotations

import io
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .reports import WEEKDAYS, has_amounts, money

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
LOGO = Path(__file__).parent / "static" / "logo.png"
MONTHS = ["Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec", "Lipiec", "Sierpień",
          "Wrzesień", "Październik", "Listopad", "Grudzień"]

GREEN = PatternFill("solid", fgColor="1C3528")
LIGHT = PatternFill("solid", fgColor="DBE7DF")
WEEKEND = PatternFill("solid", fgColor="F3F3F0")
WARNING = PatternFill("solid", fgColor="FDE9B8")
THIN = Side(style="thin", color="B8C4BC")
THICK = Side(style="medium", color="1C3528")
GRID = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
TOTAL = Border(left=THIN, right=THIN, top=THICK, bottom=THICK)
TEXT_COLUMNS = ("Pracownik", "Uwagi")  # do lewej, pozostałe wyśrodkowane
HOURS = "[h]:mm"
MONEY = '#,##0.00 "zł"'


def _put(ws: Worksheet, row: int, column: int, value, fmt: str | None = None):
    cell = ws.cell(row, column, value)
    if isinstance(value, str):
        cell.data_type = "s"  # nazwisko zaczynające się od „=” to nie formuła
    if fmt:
        cell.number_format = fmt
    return cell


def _sheet_name(name: str, used: set[str]) -> str:
    base = re.sub(r"[\[\]:*?/\\\x00-\x1f]", " ", name).strip(" '")[:31] or "Pracownik"
    candidate, number = base, 2
    while candidate.casefold() in used:
        suffix = f" ({number})"
        candidate, number = base[: 31 - len(suffix)] + suffix, number + 1
    used.add(candidate.casefold())
    return candidate


def _align(label: str) -> Alignment:
    if label in TEXT_COLUMNS:
        return Alignment(horizontal="left", vertical="center", indent=1, wrap_text=True)
    return Alignment(horizontal="center", vertical="center")


def _header(ws: Worksheet, title: str, subtitle: str, columns: list[tuple[str, int]]) -> int:
    """Pas z logo, tytuł i nagłówki tabeli. Zwraca numer pierwszego wiersza danych."""
    ws.sheet_view.showGridLines = False
    for index, (_, width) in enumerate(columns, 1):
        ws.column_dimensions[get_column_letter(index)].width = width
        ws.cell(1, index).fill = GREEN
    ws.row_dimensions[1].height = 54
    logo = Image(str(LOGO))
    logo.height, logo.width = 62, round(62 * logo.width / logo.height)
    ws.add_image(logo, "A1")

    _put(ws, 3, 1, title).font = Font(name="Calibri", size=16, bold=True)
    _put(ws, 4, 1, subtitle).font = Font(name="Calibri", color="57534E")
    for index, (label, _) in enumerate(columns, 1):
        cell = _put(ws, 6, index, label)
        cell.font = Font(name="Calibri", bold=True, color="FFFFFF")
        cell.fill = GREEN
        cell.border = GRID
        cell.alignment = _align(label)
    ws.row_dimensions[6].height = 26
    ws.freeze_panes = "A7"
    ws.print_title_rows = "6:6"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    return 7


def _time(punch: dict | None) -> datetime | None:
    return datetime.fromisoformat(punch["timestamp"]) if punch else None


def _breaks(pairs: list[dict]) -> timedelta:
    total = timedelta()
    for current, following in zip(pairs, pairs[1:]):
        if current["end"] and following["start"]:
            total += _time(following["start"]) - _time(current["end"])
    return total


def _style_row(ws: Worksheet, row: int, columns: list[tuple[str, int]],
               fill: PatternFill | None = None, total: bool = False) -> None:
    ws.row_dimensions[row].height = 24 if total else 19
    for index, (label, _) in enumerate(columns, 1):
        cell = ws.cell(row, index)
        cell.border = TOTAL if total else GRID
        cell.alignment = _align(label)
        cell.font = Font(name="Calibri", size=12 if total else 11,
                         bold=total or label in ("Czas pracy", "Kwota"))
        if fill:
            cell.fill = fill


def _zl(grosze: int | None) -> float | None:
    return None if grosze is None else grosze / 100


def _rates_label(rates: list[int]) -> str:
    return " / ".join(f"{money(r)} zł" for r in rates)


def _employee_sheet(ws: Worksheet, report: dict, month_label: str) -> None:
    paid = report["totals"]["amount_grosze"] is not None
    planned = any(d["shift"] for d in report["days"])
    columns = [("Data", 14), ("Dzień", 8), ("Wejście", 11), ("Wyjście", 11), ("Przerwy", 11),
               ("Czas pracy", 13), *([("Kwota", 14)] if paid else []),
               *([("Grafik", 14)] if planned else []), ("Uwagi", 38)]
    subtitle = f"Czas pracy: {month_label}"
    if report["month_rates"]:
        subtitle += f", stawka za godzinę: {_rates_label(report['month_rates'])}"
    row = _header(ws, report["employee"]["name"], subtitle, columns)
    last = len(columns)

    for day in report["days"]:
        current = date.fromisoformat(day["date"])
        pairs, notes = day["pairs"], list(day["alerts"])
        _put(ws, row, 1, current, "dd.mm.yyyy")
        _put(ws, row, 2, day["weekday"])
        if pairs:
            start, end = _time(pairs[0]["start"]), _time(pairs[-1]["end"])
            _put(ws, row, 3, start.time() if start else "brak", "hh:mm")
            missing = "w pracy" if day["status"] == "in_progress" else "brak"
            _put(ws, row, 4, end.time() if end else missing, "hh:mm")
            if end and end.date() > current:
                notes.append("Wyjście następnego dnia")
            pause = _breaks(pairs)
            if pause:
                _put(ws, row, 5, pause, HOURS)
            _put(ws, row, 6, timedelta(minutes=day["worked_minutes"]), HOURS)
            if paid:
                _put(ws, row, 7, _zl(day["amount_grosze"]), MONEY)
        shift = day["shift"]
        if shift:
            _put(ws, row, last - 1, shift["label"])
        if day["manual"]:
            notes.append("Korekta ręczna")
        _put(ws, row, last, "; ".join(notes) or None)
        _style_row(ws, row, columns, WARNING if day["status"] == "review"
                   else WEEKEND if day["weekend"] else None)
        row += 1

    totals = report["totals"]
    _put(ws, row, 1, "Razem")
    _put(ws, row, 3, f"Dni: {totals['days_worked']}")
    _put(ws, row, 6, timedelta(minutes=totals["worked_minutes"]), HOURS)
    if paid:
        _put(ws, row, 7, _zl(totals["amount_grosze"]), MONEY)
    if totals["days_to_review"]:
        _put(ws, row, last, f"Dni do weryfikacji: {totals['days_to_review']}")
    _style_row(ws, row, columns, LIGHT, total=True)


def _summary_sheet(ws: Worksheet, reports: list[dict], month_label: str) -> None:
    paid = has_amounts(reports)
    columns = [("Pracownik", 34), ("Dni", 9), ("Czas pracy", 14),
               *([("Stawka", 20), ("Kwota", 16)] if paid else []), ("Do weryfikacji", 16)]
    row = _header(ws, "Zestawienie czasu pracy", month_label, columns)
    total = {
        key: sum(r["totals"][key] or 0 for r in reports)
        for key in ("days_worked", "worked_minutes", "amount_grosze", "days_to_review")
    }
    lines = [(r["employee"]["name"], r["totals"], _rates_label(r["month_rates"])) for r in reports]
    for name, totals, rate in [*lines, ("Razem", total, "")]:
        values = [(name, None), (totals["days_worked"], None),
                  (timedelta(minutes=totals["worked_minutes"]), HOURS)]
        if paid:
            values += [(rate or None, None), (_zl(totals["amount_grosze"]), MONEY)]
        values.append((totals["days_to_review"], None))
        for column, (value, fmt) in enumerate(values, 1):
            _put(ws, row, column, value, fmt)
        _style_row(ws, row, columns)
        if totals["days_to_review"]:
            ws.cell(row, len(columns)).fill = WARNING
        row += 1
    _style_row(ws, row - 1, columns, LIGHT, total=True)


def _save(book: Workbook) -> bytes:
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def schedule_xlsx(week: dict) -> bytes:
    """Grafik tygodnia na jednej poziomej stronie A4, do powieszenia w lokalu."""
    days = [date.fromisoformat(d) for d in week["days"]]
    book = Workbook()
    ws = book.active
    ws.title = "Grafik"
    columns = [("Pracownik", 28), *((f"{WEEKDAYS[d.weekday()]} {d:%d.%m}", 14) for d in days),
               ("Dni", 9)]
    row = _header(ws, "Grafik pracy", f"{days[0]:%d.%m.%Y} – {days[-1]:%d.%m.%Y}", columns)
    ws.page_setup.orientation = "landscape"
    for employee in week["employees"]:
        tall = False
        _put(ws, row, 1, employee["name"])
        for column, day in enumerate(week["days"], 2):
            shift = employee["shifts"].get(day)
            if shift:
                text = shift["label"]
                tall = tall or bool(shift["note"])
                _put(ws, row, column, f"{text}\n{shift['note']}" if shift["note"] else text)
        _put(ws, row, 9, employee["days_planned"])
        _style_row(ws, row, columns)
        for column, day in enumerate(days, 2):
            cell = ws.cell(row, column)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            if day.weekday() >= 5:
                cell.fill = WEEKEND
        ws.row_dimensions[row].height = 36 if tall else 24
        row += 1
    _put(ws, row, 1, "Osób na zmianie")
    for column, people in enumerate(week["people"], 2):
        _put(ws, row, column, people)
    _put(ws, row, 9, sum(week["people"]))
    _style_row(ws, row, columns, LIGHT, total=True)
    return _save(book)


def to_xlsx(reports: list[dict], month: str) -> bytes:
    year, number = month.split("-")
    month_label = f"{MONTHS[int(number) - 1]} {year}"
    book = Workbook()
    first = book.active
    used: set[str] = set()
    if len(reports) != 1:
        first.title = _sheet_name("Podsumowanie", used)
        _summary_sheet(first, reports, month_label)
    for report in reports:
        ws = first if len(reports) == 1 else book.create_sheet()
        ws.title = _sheet_name(report["employee"]["name"], used)
        _employee_sheet(ws, report, month_label)
    return _save(book)
