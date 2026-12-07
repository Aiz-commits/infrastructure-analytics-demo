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
