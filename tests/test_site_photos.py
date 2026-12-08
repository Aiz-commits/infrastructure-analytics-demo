"""Phase 5: billed vs built — site photo checks. The AI only gives a rough reading; Python flags big gaps."""
from decimal import Decimal

import pytest

from scripts.bpu import BpuItem
from scripts.bpu_lines import Line
from scripts.controller_checks import FIELDS, SOURCE_FIXED, ReadValue, Statement
from scripts.site_photos import (Observation, SitePhoto, check_site, parse_observation, photo_code, site_rows)

ITEMS = {'DEMO-VR-01': BpuItem('DEMO-VR-01', 'Road excavation', 'm3', Decimal('1200'), Decimal('85.00')),
         'DEMO-EP-02': BpuItem('DEMO-EP-02', 'Drainage manholes', 'U', Decimal('25'), Decimal('6500.00')),
         'DEMO-EU-02': BpuItem('DEMO-EU-02', 'Inspection chambers', 'U', Decimal('20'), Decimal('4800.00'))}
IDS = ['site_photo_missing', 'site_progress']


def line(row, code, previous, month):
    return Line(row, code, '', '', Decimal(str(previous)), Decimal(str(month)), Decimal('1.00'), Decimal('1.00'))


def statement(lines):
    values = {f: ReadValue(f, None, None, SOURCE_FIXED) for f in FIELDS}
    return Statement('DEMO PROJECT', 5, values, tuple(lines))


def photo(name):
    return SitePhoto(name, b'img', photo_code(name), 'image/png')


def count(value):
    return Observation('count', Decimal(str(value)), '')


def percent(value):
    return Observation('percent', Decimal(str(value)), '')


def run(lines, readings):
    """readings: [(file name, Observation | None)] -> {id: Finding}."""
    photos = [photo(name) for name, _ in readings]
    findings = check_site(statement(lines), photos, dict(readings), ITEMS)
    assert [f.id for f in findings] == IDS
    return {f.id: f for f in findings}


MANHOLES = [line(14, 'DEMO-EP-02', 18, 9)]  # billed cumulative 27


def test_photo_code_tagging():
    assert photo_code('DEMO-EP-02_manholes_north.jpg') == 'DEMO-EP-02'
    assert photo_code('demo-ep-02.jpg') == 'DEMO-EP-02'
    assert photo_code('.png') is None


@pytest.mark.parametrize('answer,unit,expected', [
    ({'kind': 'count', 'value': 20, 'note': ''}, 'U', Observation('count', Decimal('20'), '')),
    ({'kind': 'percent', 'value': 60.5, 'note': 'x'}, 'm2', Observation('percent', Decimal('60.5'), 'x')),
    ({'kind': 'percent', 'value': 20, 'note': ''}, 'U', None),
    ({'kind': 'count', 'value': 19.6, 'note': ''}, 'U', None),
    ({'kind': 'count', 'value': '20', 'note': ''}, 'U', None),
    ({'kind': 'count', 'value': True, 'note': ''}, 'U', None),
    ({'kind': 'percent', 'value': 101, 'note': ''}, 'ml', None),
    ({'kind': 'count', 'value': -1, 'note': ''}, 'U', None),
    ({'kind': 'count', 'value': None, 'note': ''}, 'U', None),
    ({'kind': 'count', 'value': 3}, 'kg', None),
    ('not a dict', 'U', None)])
def test_parse_observation(answer, unit, expected):
    assert parse_observation(answer, unit) == expected


def test_count_gap_flagged_at_threshold():
    found = run(MANHOLES, [('DEMO-EP-02_a.png', count(20))])
    assert found['site_progress'].severity == 'WARNING'
    assert found['site_progress'].evidence == 'DEMO-EP-02: billed 27 U, photo shows about 20 — check this zone'


def test_count_gap_below_threshold_ok():
    assert run(MANHOLES, [('DEMO-EP-02_a.png', count(22))])['site_progress'].severity == 'OK'


def test_small_count_uses_min_gap_3():
    small = [line(16, 'DEMO-EU-02', 2, 3)]  # billed 5
    assert run(small, [('DEMO-EU-02_a.png', count(3))])['site_progress'].severity == 'OK'
    assert run(small, [('DEMO-EU-02_a.png', count(2))])['site_progress'].severity == 'WARNING'


def test_percent_gap_flagged():
    found = run([line(10, 'DEMO-VR-01', 750, 300)], [('DEMO-VR-01_a.png', percent(60))])  # 1050 / 1200 = 88 %
    assert found['site_progress'].severity == 'WARNING'
    assert found['site_progress'].evidence == 'DEMO-VR-01: billed 88 %, photo shows about 60 % — check this zone'


def test_percent_gap_24_points_ok():
    found = run([line(10, 'DEMO-VR-01', 750, 300)], [('DEMO-VR-01_a.png', percent(64))])
    assert found['site_progress'].severity == 'OK'


def test_seen_more_than_billed_not_flagged():
    assert run(MANHOLES, [('DEMO-EP-02_a.png', count(30))])['site_progress'].severity == 'OK'


def test_counts_add_up_across_photos():
    lines = [line(14, 'DEMO-EP-02', 10, 10)]  # billed 20
    found = run(lines, [('DEMO-EP-02_north.png', count(10)), ('DEMO-EP-02_south.png', count(10))])
    assert found['site_progress'].severity == 'OK'


def test_percent_uses_highest_reading():
    found = run([line(10, 'DEMO-VR-01', 750, 300)],
                [('DEMO-VR-01_a.png', percent(40)), ('DEMO-VR-01_b.png', percent(85))])
    assert found['site_progress'].severity == 'OK'


def test_several_zones_joined():
    lines = MANHOLES + [line(10, 'DEMO-VR-01', 750, 300)]
    found = run(lines, [('DEMO-EP-02_a.png', count(20)), ('DEMO-VR-01_a.png', percent(30))])
    assert found['site_progress'].evidence.count('check this zone') == 2
    assert '; ' in found['site_progress'].evidence


def test_missing_photo_lists_codes():
    lines = MANHOLES + [line(10, 'DEMO-VR-01', 750, 300)]
    found = run(lines, [('DEMO-EP-02_a.png', count(27))])
    assert found['site_photo_missing'].severity == 'WARNING'
    assert found['site_photo_missing'].evidence == 'no photo for DEMO-VR-01'


def test_all_photos_present_ok():
    found = run(MANHOLES, [('DEMO-EP-02_a.png', count(27))])
    assert found['site_photo_missing'].severity == 'OK'
    assert found['site_photo_missing'].evidence == 'every billed line has a photo'
    assert found['site_progress'].evidence == 'every photographed zone is in line with the bill'


def test_month_qty_zero_needs_no_photo():
    lines = MANHOLES + [line(10, 'DEMO-VR-01', 750, 0)]
    assert run(lines, [('DEMO-EP-02_a.png', count(27))])['site_photo_missing'].severity == 'OK'


def test_unmatched_photo_no_finding_and_row_status():
    lines = MANHOLES + [line(10, 'DEMO-VR-01', 750, 0)]
    readings = [('DEMO-EP-02_a.png', count(27)), ('DEMO-VR-01_a.png', percent(1)), ('OTHER-1_x.png', count(1))]
    found = run(lines, readings)
    assert found['site_progress'].severity == 'OK'
    photos = [photo(name) for name, _ in readings]
    rows = site_rows(statement(lines), photos, dict(readings), ITEMS)
    assert [r['Status'] for r in rows] == ['OK', 'not matched', 'not matched']


def test_progress_skipped_when_nothing_readable():
    found = run(MANHOLES, [('DEMO-EP-02_a.png', None)])
    assert found['site_progress'].severity == 'SKIPPED'
    assert found['site_progress'].evidence == 'no photo could be read'


def test_site_findings_never_carry_money():
    for readings in ([('DEMO-EP-02_a.png', count(5))], [('DEMO-EP-02_a.png', count(27))], [('DEMO-EP-02_a.png', None)],
                     [('OTHER_x.png', None)]):
        for finding in run(MANHOLES, readings).values():
            assert finding.amounts == {} and finding.difference is None
            assert finding.severity in {'OK', 'WARNING', 'SKIPPED'}


def test_rows_statuses():
    lines = MANHOLES + [line(10, 'DEMO-VR-01', 750, 300), line(16, 'DEMO-EU-02', 14, 5)]
    readings = [('DEMO-EP-02_a.png', count(20)), ('DEMO-VR-01_a.png', percent(85)), ('DEMO-EU-02_a.png', None)]
    rows = site_rows(statement(lines), [photo(n) for n, _ in readings], dict(readings), ITEMS)
    assert [r['Status'] for r in rows] == ['check this zone', 'OK', 'no reading']
    assert rows[0]['Billed'] == '27 U' and rows[0]['AI saw'] == '20'
    assert rows[1]['Billed'] == '88 %' and rows[1]['AI saw'] == '85 %'
    assert rows[2]['AI saw'] == '' and rows[0]['Item'] == 'Drainage manholes'
    assert set(rows[0]) == {'Photo', 'Code', 'Item', 'Billed', 'AI saw', 'Status'}
