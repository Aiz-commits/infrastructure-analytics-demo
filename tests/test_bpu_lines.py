import io
from decimal import Decimal

from openpyxl import Workbook

from scripts.bpu_lines import Line, read_lines
from scripts.controller_checks import apply_edits, from_workbook, value_warnings

HEADERS = ('Code', 'Désignation', 'Unité', 'Qté cumulée précédente', 'Qté du mois', 'Prix unitaire HT',
           'Montant du mois HT')


def sheet_with(rows, header=True):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'DP'
    if header:
        for column, text in enumerate(HEADERS, start=1):
            sheet.cell(9, column, text)
    for row, values in rows.items():
        for column, value in enumerate(values, start=1):
            sheet.cell(row, column, value)
    return workbook, sheet


def workbook_data(rows):
    workbook, sheet = sheet_with(rows)
    sheet['A1'] = 'DEMO PROJECT — DECOMPTE D5'
    sheet['A3'], sheet['B3'] = 'Project ID', 'DEMO PROJECT'
    sheet['A4'], sheet['B4'] = 'Statement number', 5
    sheet['A39'] = 'Retenue de Garantie'
    for cell, value in {'B37': 1100, 'C37': 1000, 'D37': 100, 'D39': 10, 'D44': 90, 'D45': 18, 'D46': 108}.items():
        sheet[cell] = value
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


ROW = ('DEMO-VR-01', 'Road excavation', 'm3', 750, 100, 85, 8500)


def test_no_header_gives_no_lines():
    _, sheet = sheet_with({10: ROW}, header=False)
    assert read_lines(sheet) == ()


def test_reads_lines():
    _, sheet = sheet_with({10: ROW})
    assert read_lines(sheet) == (Line(10, 'DEMO-VR-01', 'Road excavation', 'm3', Decimal('750'), Decimal('100'),
                                      Decimal('85.00'), Decimal('8500.00')),)


def test_code_is_normalised():
    _, sheet = sheet_with({10: (' demo-vr-01 ',) + ROW[1:]})
    assert read_lines(sheet)[0].code == 'DEMO-VR-01'


def test_gap_row_does_not_stop_reading():
    _, sheet = sheet_with({10: ROW, 13: ROW})
    assert [line.row for line in read_lines(sheet)] == [10, 13]


def test_row_without_code_is_kept():
    _, sheet = sheet_with({10: (None,) + ROW[1:]})
    assert read_lines(sheet)[0].code == ''


def test_text_quantities():
    _, sheet = sheet_with({10: ROW[:3] + ('350', '350,5', 'abc', ROW[6])})
    line = read_lines(sheet)[0]
    assert (line.previous_qty, line.month_qty, line.unit_price) == (Decimal('350'), Decimal('350.5'), None)


def test_negative_quantity_is_unreadable():
    _, sheet = sheet_with({10: ROW[:4] + (-5,) + ROW[5:]})
    assert read_lines(sheet)[0].month_qty is None


def test_from_workbook_carries_lines():
    statement = from_workbook(workbook_data({10: ROW, 11: ROW}))
    assert [line.row for line in statement.lines] == [10, 11]
    assert statement.values['works'].value == Decimal('100.00')


def test_apply_edits_keeps_lines():
    statement = from_workbook(workbook_data({10: ROW}))
    edited = apply_edits(statement, {'works': Decimal('200')})
    assert edited.lines == statement.lines
    assert edited.values['works'].value == Decimal('200.00')


def test_value_warnings_keeps_lines():
    statement = from_workbook(workbook_data({10: ROW}))
    _, filled = value_warnings(statement)
    assert filled.lines == statement.lines


def test_intake_keeps_lines():
    from scripts.intake import read_file
    assert len(read_file(workbook_data({10: ROW}), None).statement.lines) == 1


def test_ambiguous_thousands_text_is_unreadable():
    # '1,234' could be 1234 (English thousands) or 1.234 (French decimal): never guess.
    _, sheet = sheet_with({10: ROW[:3] + ('1,234', '1.234,5', '12,50', ROW[6])})
    line = read_lines(sheet)[0]
    assert (line.previous_qty, line.month_qty, line.unit_price) == (None, None, Decimal('12.50'))
