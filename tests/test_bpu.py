import csv
from decimal import Decimal

import pytest

from scripts.bpu import BPU_PROJECT, default_bpu, load_bpu
from scripts.policy import ROOT

BPU_PATH = ROOT / 'contract' / 'DEMO_BPU.csv'
HEADER = 'Code,Designation,Unit,Contract quantity,Unit price HT\n'


def test_load_demo_bpu():
    items = load_bpu(BPU_PATH)
    assert len(items) >= 8
    for code, item in items.items():
        assert code == code.upper() == item.code
        assert item.unit_price > 0 and item.contract_qty > 0 and item.unit


def test_bpu_matches_technical_file():
    items = load_bpu(BPU_PATH)
    with open(ROOT / 'scripts' / 'demo_technical.csv', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            item = items[row['Code']]
            assert item.contract_qty == Decimal(row['Quantite marche D4'])
            assert item.unit == row['Unite D4']


def test_load_bpu_rejects_duplicate_code(tmp_path):
    path = tmp_path / 'bpu.csv'
    path.write_text(HEADER + 'A-1,X,m3,10,5.00\nA-1,Y,m3,10,5.00\n', encoding='utf-8')
    with pytest.raises(ValueError):
        load_bpu(path)


def test_load_bpu_rejects_zero_price(tmp_path):
    path = tmp_path / 'bpu.csv'
    path.write_text(HEADER + 'A-1,X,m3,10,0\n', encoding='utf-8')
    with pytest.raises(ValueError):
        load_bpu(path)


def test_default_bpu_is_the_demo_contract():
    # The BPU settings live in scripts/bpu.py: project_config.json is fingerprinted by the old report manifest.
    assert BPU_PROJECT == 'DEMO PROJECT'
    assert default_bpu() == load_bpu(BPU_PATH)


# ---- Task 3: the four checks -------------------------------------------------------------------------------
from scripts.bpu import BpuItem, check_bpu, line_rows  # noqa: E402
from scripts.bpu_lines import Line  # noqa: E402
from scripts.controller_checks import (FIELDS, SOURCE_FIXED, ReadValue, Statement, apply_edits,  # noqa: E402
                                       run_checks)
from scripts.policy import load_policy  # noqa: E402

POLICY = load_policy()
ITEMS = {'DEMO-VR-02': BpuItem('DEMO-VR-02', 'Road foundation layer', 'm3', Decimal('900'), Decimal('180.00')),
         'DEMO-EP-02': BpuItem('DEMO-EP-02', 'Drainage manholes', 'U', Decimal('25'), Decimal('6500.00'))}
IDS = ['bpu_price', 'bpu_quantity', 'bpu_line_amounts', 'bpu_total']


def line(row, code, previous, month, price, total=None):
    month, price = Decimal(str(month)), Decimal(str(price))
    total = month * price if total is None else Decimal(str(total))
    return Line(row, code, '', '', Decimal(str(previous)), month, price.quantize(Decimal('0.01')),
                total.quantize(Decimal('0.01')))


def statement(lines, works=None, project='DEMO PROJECT'):
    if works is None:
        works = sum(l.amount for l in lines if l.amount is not None)
    values = {f: ReadValue(f, None, None, SOURCE_FIXED) for f in FIELDS}
    values['works'] = ReadValue('works', Decimal(works).quantize(Decimal('0.01')), 'D37', SOURCE_FIXED)
    return Statement(project, 5, values, tuple(lines))


def by_id(findings):
    assert [f.id for f in findings] == IDS
    return {f.id: f for f in findings}


OK_LINES = [line(10, 'DEMO-VR-02', 300, 100, 180), line(11, 'DEMO-EP-02', 8, 2, 6500)]


def test_all_ok():
    assert {f.severity for f in check_bpu(statement(OK_LINES), POLICY, ITEMS)} == {'OK'}


def test_price_above_bpu():
    found = by_id(check_bpu(statement([OK_LINES[1], line(11, 'DEMO-VR-02', 300, 100, 189)]), POLICY, ITEMS))
    assert found['bpu_price'].severity == 'REVIEW'
    assert found['bpu_price'].difference == Decimal('900.00')
    assert 'DEMO-VR-02 row 11: billed 189.00, BPU 180.00' in found['bpu_price'].evidence


def test_unknown_code_is_review():
    found = by_id(check_bpu(statement([line(10, 'DEMO-XX-99', 0, 1, 10), line(11, '', 0, 1, 10)]), POLICY, ITEMS))
    assert found['bpu_price'].severity == 'REVIEW'
    assert 'DEMO-XX-99 row 10: code not in the BPU' in found['bpu_price'].evidence
    assert 'row 11: code missing' in found['bpu_price'].evidence


def test_quantity_over_contract():
    found = by_id(check_bpu(statement([line(10, 'DEMO-EP-02', 18, 10, 6500)]), POLICY, ITEMS))
    assert found['bpu_quantity'].severity == 'REVIEW'
    assert 'DEMO-EP-02 row 10: cumulative 28 > contract 25' in found['bpu_quantity'].evidence
    assert found['bpu_quantity'].difference == Decimal('19500.00')


def test_duplicate_code_quantities_summed():
    lines = [line(10, 'DEMO-EP-02', 18, 4, 6500), line(11, 'DEMO-VR-02', 0, 1, 180), line(12, 'DEMO-EP-02', 18, 6, 6500)]
    found = by_id(check_bpu(statement(lines), POLICY, ITEMS))
    assert 'DEMO-EP-02 rows 10, 12: cumulative 28 > contract 25' in found['bpu_quantity'].evidence


def test_line_amount_wrong():
    found = by_id(check_bpu(statement([line(10, 'DEMO-VR-02', 0, 10, 180, 1900)]), POLICY, ITEMS))
    assert found['bpu_line_amounts'].severity == 'REVIEW'
    assert found['bpu_line_amounts'].difference == Decimal('100.00')


def test_total_differs_from_works():
    found = by_id(check_bpu(statement(OK_LINES, works=30000), POLICY, ITEMS))
    assert found['bpu_total'].severity == 'REVIEW'
    assert found['bpu_total'].amounts == {'stated': Decimal('30000.00'), 'expected': Decimal('31000.00')}


def test_total_uses_edited_works():
    edited = apply_edits(statement(OK_LINES, works=30000), {'works': Decimal('31000')})
    assert by_id(check_bpu(edited, POLICY, ITEMS))['bpu_total'].severity == 'OK'


def test_unreadable_cell_is_review():
    bad = Line(12, 'DEMO-VR-02', '', '', Decimal('0'), None, Decimal('180.00'), Decimal('0.00'))
    found = by_id(check_bpu(statement([OK_LINES[0], bad]), POLICY, ITEMS))
    assert found['bpu_quantity'].severity == 'REVIEW'
    assert 'row 12: unreadable quantity' in found['bpu_quantity'].evidence
    no_price = [Line(10, 'DEMO-VR-02', '', '', Decimal('0'), Decimal('1'), None, Decimal('180.00'))]
    assert by_id(check_bpu(statement(no_price), POLICY, ITEMS))['bpu_price'].severity == 'SKIPPED'


def test_no_lines_skipped():
    findings = check_bpu(statement([], works=100), POLICY, ITEMS)
    assert {f.severity for f in by_id(findings).values()} == {'SKIPPED'}
    assert all('no line table (lines are only read from Excel files in this demo)' in f.title for f in findings)


def test_other_project_skipped():
    findings = check_bpu(statement(OK_LINES, project='OTHER'), POLICY, ITEMS)
    assert all(f.severity == 'SKIPPED' and 'no price list for project OTHER' in f.title for f in findings)
    assert by_id(check_bpu(statement(OK_LINES, project='demo project'), POLICY, ITEMS))['bpu_price'].severity == 'OK'


def test_default_items_are_the_demo_bpu():
    assert check_bpu(statement(OK_LINES), POLICY) == check_bpu(statement(OK_LINES), POLICY, default_bpu())


def test_run_checks_with_and_without_bpu():
    ids = {f.id for f in run_checks(statement(OK_LINES), None, POLICY)}
    assert set(IDS) <= ids
    assert not set(IDS) & {f.id for f in run_checks(statement(OK_LINES), None, POLICY, with_bpu=False)}


def test_portfolio_has_no_bpu_rows():
    from scripts.portfolio import generate
    _, _, findings = generate(POLICY)
    assert not [f for f in findings if f['check_id'].startswith('bpu_')]


def test_line_rows_status():
    lines = [OK_LINES[0], line(11, 'DEMO-VR-02', 0, 1, 189), line(12, 'DEMO-EP-02', 20, 10, 6500)]
    rows = line_rows(statement(lines), POLICY, ITEMS)
    assert [r['Status'] for r in rows] == ['OK', 'price ≠ BPU', 'over contract qty']
    assert rows[0]['BPU price'] == Decimal('180.00') and rows[0]['Qty cumulative'] == Decimal('400')


def test_line_rows_empty_for_project_without_price_list():
    # The table must never judge another project's lines against the demo BPU.
    assert line_rows(statement(OK_LINES, project='OTHER'), POLICY, ITEMS) == []
