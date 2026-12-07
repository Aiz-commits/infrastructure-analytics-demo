"""Phase 4: read the décompte line table (BPU codes) from the fixed Excel layout. No AI.

Kept apart from decompte_extractor.py, which the report manifest fingerprints (scripts/reports.py RULE_FILES)."""
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from .policy import amount
from .workbooks import open_workbook, workbook_bytes

HEADER_ROW, FIRST_ROW, LAST_ROW = 9, 10, 35


@dataclass(frozen=True)
class Line:
    row: int
    code: str
    designation: str
    unit: str
    previous_qty: Decimal | None
    month_qty: Decimal | None
    unit_price: Decimal | None
    amount: Decimal | None


def _number(value):
    """A non-negative Decimal, or None when the cell cannot be read. Never guessed."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip().replace(' ', '').replace(' ', '')
    if isinstance(value, str):
        # '1.234,5' or '1,234' could be read two ways (thousands vs decimal mark): unreadable, never guessed.
        if (',' in text and '.' in text) or re.fullmatch(r'\d+,\d{3}', text):
            return None
        text = text.replace(',', '.')
    try:
        result = Decimal(text)
    except InvalidOperation:
        return None
    return result if result.is_finite() and result >= 0 else None


def _money(value):
    number = _number(value)
    try:
        return None if number is None else amount(number)
    except ValueError:
        return None


def _text(value):
    return '' if value is None else str(value).strip()


def read_lines(sheet):
    """Rows 10–35 under a 'Code' header in A9. Fully empty rows are skipped, not treated as the end."""
    if _text(sheet.cell(HEADER_ROW, 1).value) != 'Code':
        return ()
    lines = []
    for row in range(FIRST_ROW, LAST_ROW + 1):
        cells = [sheet.cell(row, column).value for column in range(1, 8)]
        if all(_text(cell) == '' for cell in cells):
            continue
        code, designation, unit, previous, month, price, total = cells
        lines.append(Line(row, _text(code).upper(), _text(designation), _text(unit), _number(previous),
                          _number(month), _money(price), _money(total)))
    return tuple(lines)


def read_workbook_lines(data, sheet_name):
    workbook = open_workbook(workbook_bytes(data))
    try:
        return read_lines(workbook[sheet_name]) if sheet_name in workbook.sheetnames else ()
    finally:
        workbook.close()
