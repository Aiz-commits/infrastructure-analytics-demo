"""Phase 4: the contract price list (BPU) and the line checks. Pure Python; the AI never computes an amount."""
import csv
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from .policy import ROOT, amount


@dataclass(frozen=True)
class BpuItem:
    code: str
    designation: str
    unit: str
    contract_qty: Decimal
    unit_price: Decimal


def _positive(text, what, code):
    try:
        value = Decimal(str(text).strip())
    except (InvalidOperation, TypeError) as error:
        raise ValueError(f'BPU {code}: invalid {what}.') from error
    if not value.is_finite() or value <= 0:
        raise ValueError(f'BPU {code}: {what} must be positive.')
    return value


def load_bpu(path):
    """-> {code: BpuItem}. A bad file raises ValueError: it is our own contract data, so fail loudly."""
    items = {}
    with open(path, encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle):
            code = (row.get('Code') or '').strip().upper()
            unit = (row.get('Unit') or '').strip()
            if not code or not unit:
                raise ValueError('BPU row without code or unit.')
            if code in items:
                raise ValueError(f'BPU code {code} appears twice.')
            quantity = _positive(row.get('Contract quantity'), 'contract quantity', code)
            price = amount(_positive(row.get('Unit price HT'), 'unit price', code))
            items[code] = BpuItem(code, (row.get('Designation') or '').strip(), unit, quantity, price)
    if not items:
        raise ValueError('BPU file is empty.')
    return items


def default_bpu(policy):
    """The configured BPU, or None when the policy names no BPU file."""
    if not policy.bpu_file:
        return None
    return load_bpu(ROOT / Path(policy.bpu_file))
