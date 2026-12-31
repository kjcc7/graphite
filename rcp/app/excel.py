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

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
LOGO = Path(__file__).parent / "static" / "logo.png"
MONTHS = ["Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec", "Lipiec", "Sierpień",
          "Wrzesień", "Październik", "Listopad", "Grudzień"]

GREEN = PatternFill("solid", fgColor="1C3528")
LIGHT = PatternFill("solid", fgColor="DBE7DF")
WEEKEND = PatternFill("solid", fgColor="F3F3F0")
WARNING = PatternFill("solid", fgColor="FDE9B8")
LINE = Border(bottom=Side(style="thin", color="D6D3D1"))
HOURS = "[h]:mm"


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
        text = label in ("Data", "Dzień", "Pracownik", "Uwagi")
        cell.alignment = Alignment(horizontal="left" if text else "right", vertical="center",
                                   indent=label == "Uwagi")
    ws.row_dimensions[6].height = 22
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


def _total_row(ws: Worksheet, row: int, columns: int) -> None:
    for column in range(1, columns + 1):
        ws.cell(row, column).font = Font(name="Calibri", bold=True)
        ws.cell(row, column).fill = LIGHT


def _employee_sheet(ws: Worksheet, report: dict, month_label: str) -> None:
    overtime = report["norm_minutes"] is not None
    columns = [("Data", 13), ("Dzień", 8), ("Wejście", 11), ("Wyjście", 11), ("Przerwy", 11),
               ("Czas pracy", 13), *([("Nadgodziny", 13)] if overtime else []), ("Uwagi", 42)]
    row = _header(ws, report["employee"]["name"], f"Czas pracy: {month_label}", columns)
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
            if overtime and day["overtime_minutes"]:
                _put(ws, row, 7, timedelta(minutes=day["overtime_minutes"]), HOURS)
        if day["manual"]:
            notes.append("Korekta ręczna")
        _put(ws, row, last, "; ".join(notes)).alignment = Alignment(
            wrap_text=True, vertical="top", indent=1)
        for column in range(1, last + 1):
            cell = ws.cell(row, column)
            cell.border = LINE
            if column < last:
                cell.alignment = Alignment(horizontal="left" if column < 3 else "right",
                                           vertical="top")
            if day["status"] == "review":
                cell.fill = WARNING
            elif day["weekend"]:
                cell.fill = WEEKEND
        row += 1

    totals = report["totals"]
    _put(ws, row, 1, "Razem")
    _put(ws, row, 3, f"Dni: {totals['days_worked']}")
    _put(ws, row, 6, timedelta(minutes=totals["worked_minutes"]), HOURS)
    if overtime:
        _put(ws, row, 7, timedelta(minutes=totals["overtime_minutes"]), HOURS)
    if totals["days_to_review"]:
        _put(ws, row, last, f"Dni do weryfikacji: {totals['days_to_review']}")
        ws.cell(row, last).alignment = Alignment(indent=1)
    _total_row(ws, row, last)


def _summary_sheet(ws: Worksheet, reports: list[dict], month_label: str) -> None:
    overtime = any(r["norm_minutes"] is not None for r in reports)
    columns = [("Pracownik", 34), ("Dni", 9), ("Czas pracy", 14),
               *([("Nadgodziny", 14)] if overtime else []), ("Do weryfikacji", 16)]
    row = _header(ws, "Zestawienie czasu pracy", month_label, columns)
    keys = ["days_worked", "worked_minutes", *(["overtime_minutes"] if overtime else []),
            "days_to_review"]
    lines = [(r["employee"]["name"], r["totals"]) for r in reports]
    lines.append(("Razem", {k: sum(r["totals"][k] for r in reports) for k in keys}))
    for name, totals in lines:
        _put(ws, row, 1, name)
        for column, key in enumerate(keys, 2):
            is_time = key.endswith("minutes")
            _put(ws, row, column, timedelta(minutes=totals[key]) if is_time else totals[key],
                 HOURS if is_time else None)
        for column in range(1, len(columns) + 1):
            ws.cell(row, column).border = LINE
        if totals["days_to_review"]:
            ws.cell(row, len(columns)).fill = WARNING
        row += 1
    _total_row(ws, row - 1, len(columns))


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
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()
