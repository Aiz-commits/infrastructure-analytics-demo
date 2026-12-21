import json
from decimal import Decimal
import pytest
from openpyxl import load_workbook
from generate_demo_decomptes import generate_controller_examples
from scripts.decompte_extractor import extract_decompte
from scripts.policy import ROOT


def test_standard_example_reads_with_fixed_extractor(tmp_path):
    standard, _ = generate_controller_examples(tmp_path)
    record = extract_decompte(standard)
    assert record['Statement number'] == 5
    assert record['Project'] == 'DEMO PROJECT'
    assert record['Works HT'] == Decimal('900000.00')
    assert record['Previous cumulative HT'] == Decimal('2737700.00')
    assert record['Cumulative HT'] == Decimal('3637700.00')
    assert record['Retention'] == Decimal('90000.00')
    assert record['Net HT'] == Decimal('810000.00')
    assert record['VAT'] == Decimal('163000.00')
    assert record['TTC'] == Decimal('973000.00')


def test_new_layout_is_rejected_by_fixed_extractor(tmp_path):
    _, new_layout = generate_controller_examples(tmp_path)
    with pytest.raises(ValueError):
        extract_decompte(new_layout)
    sheet = load_workbook(new_layout).active
    assert sheet.title == 'Situation'
    assert (sheet['F15'].value, sheet['H15'].value) == ('TVA 20%', 163000)


def test_committed_examples_match_generator(tmp_path):
    for generated in generate_controller_examples(tmp_path):
        committed = ROOT / 'controller_examples' / generated.name
        values = lambda path: [[c.value for c in row] for row in load_workbook(path).active.iter_rows()]
        assert values(committed) == values(generated)


def test_document_examples_generated(tmp_path):
    from generate_demo_decomptes import generate_document_examples
    paths = {p.name: p for p in generate_document_examples(tmp_path)}
    assert set(paths) == {'DEMO_DP_N5.pdf', 'DEMO_DP_N5_PHOTO.jpg', 'DEMO_DP_N5.pdf.answer.json',
                          'DEMO_DP_N5_PHOTO.jpg.answer.json'}
    assert paths['DEMO_DP_N5.pdf'].read_bytes().startswith(b'%PDF')
    assert paths['DEMO_DP_N5_PHOTO.jpg'].read_bytes().startswith(b'\xff\xd8\xff')
    photo = json.loads(paths['DEMO_DP_N5_PHOTO.jpg.answer.json'].read_text(encoding='utf-8'))
    assert photo['vat'] == {'value': '163 000,00', 'label': 'TVA 20%'}
    assert (photo['project'], photo['number']) == ('DEMO PROJECT', '5')


def test_committed_document_examples_match_generator(tmp_path):
    from generate_demo_decomptes import generate_document_examples
    from pypdf import PdfReader
    for generated in generate_document_examples(tmp_path):
        committed = ROOT / 'controller_examples' / generated.name
        if generated.suffix == '.json':
            assert json.loads(committed.read_text(encoding='utf-8')) == json.loads(generated.read_text(encoding='utf-8'))
        elif generated.suffix == '.pdf':
            text = lambda path: PdfReader(path).pages[0].extract_text()
            assert text(committed) == text(generated)
        else:
            assert committed.read_bytes()[:3] == b'\xff\xd8\xff'


# ---- Phase 4: D5 lines and the two planted BPU problems -----------------------------------------------------
def _d5_checks():
    from scripts.controller_checks import from_workbook, previous_from_history, run_checks
    from scripts.policy import load_policy
    statement = from_workbook((ROOT / 'controller_examples' / 'DEMO_DP_N5.xlsx').read_bytes())
    return statement, {f.id: f for f in run_checks(statement, previous_from_history(statement), load_policy())}


def test_d5_lines_sum_to_works():
    from generate_demo_decomptes import controller_example_lines
    total = sum(Decimal(str(month)) * Decimal(str(price)) for *_, month, price in controller_example_lines())
    assert total == Decimal('900000.00')
    statement, _ = _d5_checks()
    assert sum(line.amount for line in statement.lines) == Decimal('900000.00')


def test_d5_previous_qty_matches_technical():
    import csv
    statement, _ = _d5_checks()
    with open(ROOT / 'scripts' / 'demo_technical.csv', encoding='utf-8') as handle:
        technical = {row['Code']: Decimal(row['Cumul D4']) for row in csv.DictReader(handle)}
    lines = {line.code: line for line in statement.lines}
    assert set(technical) <= set(lines)
    assert all(lines[code].previous_qty == quantity for code, quantity in technical.items())


def test_d5_planted_bpu_problems():
    _, found = _d5_checks()
    assert found['bpu_price'].severity == 'REVIEW' and found['bpu_price'].evidence.count(' row ') == 1
    assert 'billed 997.50, BPU 950.00' in found['bpu_price'].evidence
    assert found['bpu_quantity'].severity == 'REVIEW' and found['bpu_quantity'].evidence.count(' row ') == 1
    assert 'cumulative 27 > contract 25' in found['bpu_quantity'].evidence
    assert found['bpu_line_amounts'].severity == found['bpu_total'].severity == 'OK'
    assert found['continuity'].severity == found['vat'].severity == 'REVIEW'
    assert {found[i].severity for i in ('retention', 'net', 'ttc', 'cumulative')} == {'OK'}


@pytest.mark.parametrize('name', ['DEMO_DP_N5.pdf', 'DEMO_DP_N5_PHOTO.jpg'])
def test_document_examples_bpu_skipped(name):
    from scripts.controller_checks import run_checks
    from scripts.intake import read_file
    from scripts.policy import load_policy
    statement = read_file((ROOT / 'controller_examples' / name).read_bytes(), None).statement
    bpu = [f for f in run_checks(statement, None, load_policy()) if f.id.startswith('bpu_')]
    assert len(bpu) == 4 and {f.severity for f in bpu} == {'SKIPPED'}


def test_statements_are_readable_by_a_person(tmp_path):
    from generate_demo_decomptes import generate_demo_decomptes
    standard, new_layout = generate_controller_examples(tmp_path / 'c')
    for path in [standard, *generate_demo_decomptes(tmp_path / 'd')]:
        sheet = load_workbook(path).active
        assert [sheet[c].value for c in ('B36', 'C36', 'D36')] == ['Cumul actuel HT', 'Cumul précédent HT', 'Travaux du mois HT']
        assert [sheet[c].value for c in ('A37', 'A44', 'A45', 'A46')] == ['Total HT', 'Net HT', 'TVA 20%', 'Total TTC']
        assert sheet['D46'].number_format == '#,##0.00' and sheet['D46'].font.b and not sheet.sheet_view.showGridLines
        assert sheet['B36'].fill.fill_type == 'solid' and sheet.column_dimensions['A'].width > 20
    situation = load_workbook(new_layout).active
    assert situation['F8'].fill.fill_type == 'solid' and situation['H16'].number_format == '#,##0.00'
