"""Phase 4: the contract price list (BPU) and the line checks. Pure Python; the AI never computes an amount."""
import csv
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from .policy import ROOT, amount

# Kept here, not in project_config.json: that file (with policy.py and decompte_extractor.py) is fingerprinted by
# the report manifest (scripts/reports.py RULE_FILES), so editing it would mark the published reports stale.
BPU_FILE = ROOT / 'contract' / 'DEMO_BPU.csv'
BPU_PROJECT = 'DEMO PROJECT'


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


def default_bpu():
    """The demo contract's BPU."""
    return load_bpu(BPU_FILE)


# ---- The four line checks (Phase 4) -------------------------------------------------------------------------
TITLES = {'bpu_price': 'Unit prices match the BPU', 'bpu_quantity': 'Quantities within the contract',
          'bpu_line_amounts': 'Line amounts = quantity × price', 'bpu_total': 'Lines add up to works of the month'}
NO_LINES = 'no line table (lines are only read from Excel files in this demo)'


def _qty(value):
    return format(value.normalize(), 'f')


def _finding(check_id, problems, difference, amounts=None):
    from .controller_checks import Finding
    severity = 'REVIEW' if problems else 'OK'
    evidence = '; '.join(problems) if problems else 'every line checked'
    return Finding(check_id, severity, TITLES[check_id], amounts or {}, difference if problems else None, evidence)


def _skip(check_id, reason):
    from .controller_checks import Finding
    return Finding(check_id, 'SKIPPED', f'{TITLES[check_id]} — skipped, {reason}', {}, None, reason)


def _price(lines, items, policy):
    if all(line.unit_price is None for line in lines):
        return _skip('bpu_price', 'no readable unit price')
    problems, money = [], Decimal('0.00')
    for line in lines:
        if not line.code:
            problems.append(f'row {line.row}: code missing')
        elif line.code not in items:
            problems.append(f'{line.code} row {line.row}: code not in the BPU')
        elif line.unit_price is None:
            problems.append(f'row {line.row}: unreadable unit price')
        elif abs(line.unit_price - items[line.code].unit_price) > policy.tolerance:
            problems.append(f'{line.code} row {line.row}: billed {line.unit_price:.2f}, '
                            f'BPU {items[line.code].unit_price:.2f}')
            if line.month_qty is not None:
                money += abs(amount((line.unit_price - items[line.code].unit_price) * line.month_qty))
    return _finding('bpu_price', problems, money)


def _cumulative_by_code(lines, items):
    """code -> (rows, cumulative qty): previous qty of the first line plus every month qty of that code."""
    groups = {}
    for line in lines:
        if line.code in items and line.previous_qty is not None and line.month_qty is not None:
            rows, total = groups.get(line.code, ([], line.previous_qty))
            groups[line.code] = (rows + [line.row], total + line.month_qty)
    return groups


def _quantity(lines, items):
    if all(line.previous_qty is None or line.month_qty is None for line in lines):
        return _skip('bpu_quantity', 'no readable quantity')
    problems = [f'row {line.row}: unreadable quantity' for line in lines
                if line.previous_qty is None or line.month_qty is None]
    money = Decimal('0.00')
    for code, (rows, cumulative) in _cumulative_by_code(lines, items).items():
        contract = items[code].contract_qty
        if cumulative > contract:
            where = f'row {rows[0]}' if len(rows) == 1 else f'rows {", ".join(map(str, rows))}'
            problems.append(f'{code} {where}: cumulative {_qty(cumulative)} > contract {_qty(contract)}')
            money += amount((cumulative - contract) * items[code].unit_price)
    return _finding('bpu_quantity', problems, money)


def _line_amounts(lines, policy):
    if all(None in (line.month_qty, line.unit_price, line.amount) for line in lines):
        return _skip('bpu_line_amounts', 'no line with readable quantity, price and amount')
    problems, money = [], Decimal('0.00')
    for line in lines:
        if line.amount is None:
            problems.append(f'row {line.row}: unreadable amount')
        elif line.month_qty is not None and line.unit_price is not None:
            expected = amount(line.month_qty * line.unit_price)
            if abs(line.amount - expected) > policy.tolerance:
                problems.append(f'{line.code or "?"} row {line.row}: amount {line.amount:.2f}, expected {expected:.2f}')
                money += abs(line.amount - expected)
    return _finding('bpu_line_amounts', problems, money)


def _total(lines, works, policy):
    if works is None:
        return _skip('bpu_total', 'missing works of month HT')
    total = amount(sum((line.amount for line in lines if line.amount is not None), Decimal('0')))
    problems = [f'row {line.row}: unreadable amount' for line in lines if line.amount is None]
    if abs(total - works) > policy.tolerance:
        problems.append(f'lines total {total:.2f}, works of month HT {works:.2f}')
    return _finding('bpu_total', problems, abs(total - works), {'stated': works, 'expected': total})


def _skip_reason(statement):
    if not statement.lines:
        return NO_LINES
    if (statement.project or '').casefold() != BPU_PROJECT.casefold():
        return f'no price list for project {statement.project or "unknown"}'
    return None


def check_bpu(statement, policy, items=None):
    """Always four findings, in the order of TITLES. Python computes every amount."""
    reason = _skip_reason(statement)
    if reason:
        return [_skip(check_id, reason) for check_id in TITLES]
    items = default_bpu() if items is None else items
    works = statement.values['works'].value if statement.values.get('works') else None
    lines = statement.lines
    return [_price(lines, items, policy), _quantity(lines, items), _line_amounts(lines, policy),
            _total(lines, works, policy)]


def line_rows(statement, policy, items=None):
    """One row per line for the Streamlit table; none when the BPU checks are skipped (no lines, other project)."""
    if _skip_reason(statement):
        return []
    items = default_bpu() if items is None else items
    cumulative = _cumulative_by_code(statement.lines, items)
    rows = []
    for line in statement.lines:
        item = items.get(line.code)
        if None in (line.previous_qty, line.month_qty, line.unit_price):
            status = 'unreadable'
        elif item is None:
            status = 'not in BPU'
        elif abs(line.unit_price - item.unit_price) > policy.tolerance:
            status = 'price ≠ BPU'
        elif cumulative[line.code][1] > item.contract_qty:
            status = 'over contract qty'
        else:
            status = 'OK'
        rows.append({'Row': line.row, 'Code': line.code, 'Designation': line.designation or (item.designation if item else ''),
                     'Qty month': line.month_qty,
                     'Qty cumulative': None if None in (line.previous_qty, line.month_qty) else line.previous_qty + line.month_qty,
                     'Contract qty': item.contract_qty if item else None, 'Billed price': line.unit_price,
                     'BPU price': item.unit_price if item else None, 'Status': status})
    return rows
