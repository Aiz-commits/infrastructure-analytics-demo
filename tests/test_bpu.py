import csv
import json
from decimal import Decimal

import pytest

from scripts.bpu import load_bpu
from scripts.policy import ROOT, load_policy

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


def test_policy_reads_bpu_settings(tmp_path):
    policy = load_policy()
    assert policy.bpu_file == 'contract/DEMO_BPU.csv'
    assert policy.bpu_project == 'DEMO PROJECT'
    values = json.loads((ROOT / 'project_config.json').read_text(encoding='utf-8'))
    values.pop('bpu_file')
    values.pop('bpu_project')
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(values), encoding='utf-8')
    old = load_policy(path)
    assert old.bpu_file is None and old.bpu_project is None
