"""Phase 6: multi-project price benchmark and contractor risk score. Pure Python: no Streamlit, no AI, no database.

Reads the synthetic portfolio (`scripts.portfolio.generate()`, fixed seed) and a generated price file with one unit
price per project and price-list code. Nothing here is real data. A score says where to look first, not that
anything is wrong.

    python -m scripts.benchmark --prices contract/PORTFOLIO_PRICES.csv   # regenerate the synthetic price file
"""
import argparse
import csv
import random
import statistics
from collections import defaultdict
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from . import portfolio
from .bpu import BPU_FILE, load_bpu
from .policy import ROOT, amount

PRICES_FILE = ROOT / 'contract' / 'PORTFOLIO_PRICES.csv'
PRICE_SEED = 2026
ABOVE_MARKET_PCT = Decimal('10')  # A price strictly more than this % above the code's median is flagged.
NORMAL_SPREAD = (0.95, 1.06)      # Normal prices: contract BPU price × a seeded factor in this range.
# Planted outliers (project, code) -> % above the median. Fixed, so the answer key is readable in one place.
PLANTED_PRICES = {
    ('DEMO SCHOOL S4', 'DEMO-EP-02'): Decimal('22'),
    ('DEMO BRIDGE B2', 'DEMO-VR-03'): Decimal('15'),
    ('DEMO SCHOOL S4', 'DEMO-GC-01'): Decimal('12'),
}
COLUMNS = ('Project', 'Code', 'Unit price HT')

FACTORS = ('Statement errors', 'Missing statements', 'Prices above the median', 'Slow approvals')
FACTOR_CAP = Decimal('25')
ERRORS_WEIGHT = Decimal('50')     # 50 % of statements with a REVIEW finding -> 25 points.
GAP_POINTS = Decimal('12.5')      # Per statement number never sent.
PRICES_WEIGHT = Decimal('100')    # 25 % of price cells flagged -> 25 points.
SLOW_PER_DAY = Decimal('5')       # Per day of median approval time above the target.
BANDS = ((Decimal('33'), 'Low'), (Decimal('66'), 'Medium'), (Decimal('100'), 'High'))


@dataclass(frozen=True)
class PriceRow:
    code: str
    designation: str
    unit: str
    prices: dict         # project -> Decimal | None
    median: Decimal
    pct_vs_median: dict  # project -> Decimal | None
    flagged: frozenset   # projects strictly above ABOVE_MARKET_PCT


@dataclass(frozen=True)
class RiskRow:
    contractor: str
    score: Decimal
    band: str
    points: dict         # factor -> Decimal (0..FACTOR_CAP)
    reasons: tuple       # two plain-English sentences


def _project_names(projects=None):
    return [p.project for p in (projects or portfolio.PROJECTS)]


def generate_prices(bpu, projects=None, seed=PRICE_SEED):
    """-> rows {'Project', 'Code', 'Unit price HT'} for every project × code (projects order, then BPU order)."""
    rng = random.Random(seed)
    names = _project_names(projects)
    prices = {}
    for code, item in bpu.items():
        for name in names:  # One draw per cell, planted or not, so the sequence never shifts.
            factor = Decimal(str(round(rng.uniform(*NORMAL_SPREAD), 4)))
            prices[(name, code)] = amount(item.unit_price * factor)
    for (name, code), pct in PLANTED_PRICES.items():
        if (name, code) not in prices:
            continue
        others = sorted(prices[(other, code)] for other in names if other != name)
        # With the outlier on top, the median of all prices is the mean of the two highest others:
        # set the outlier so it lands exactly `pct` above that median.
        middle = (others[-2] + others[-1]) / 2 if len(others) >= 2 else others[0]
        prices[(name, code)] = amount(middle * (1 + pct / 100))
    return [{'Project': name, 'Code': code, 'Unit price HT': prices[(name, code)]}
            for name in names for code in bpu]


def write_prices(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(COLUMNS)
        writer.writerows([r['Project'], r['Code'], str(r['Unit price HT'])] for r in rows)


def load_prices(path=None):
    """-> {(project, code): Decimal}. A bad file raises ValueError: it is our own synthetic data, so fail loudly."""
    prices = {}
    with open(path or PRICES_FILE, encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            project = (row.get('Project') or '').strip()
            code = (row.get('Code') or '').strip().upper()
            if not project or not code:
                raise ValueError('Price row without project or code.')
            try:
                price = Decimal((row.get('Unit price HT') or '').strip())
            except InvalidOperation as error:
                raise ValueError(f'Invalid price for {project} {code}.') from error
            if not price.is_finite() or price <= 0:
                raise ValueError(f'Price for {project} {code} must be positive.')
            if (project, code) in prices:
                raise ValueError(f'Price for {project} {code} appears twice.')
            prices[(project, code)] = amount(price)
    if not prices:
        raise ValueError('Price file is empty.')
    return prices


def price_table(prices, bpu, projects=None):
    """One PriceRow per BPU code: price per project, median of the prices present, % vs median, flags."""
    names = _project_names(projects)
    rows = []
    for code, item in bpu.items():
        cells = {name: prices.get((name, code)) for name in names}
        present = [v for v in cells.values() if v is not None]
        if not present:
            continue
        median = amount(statistics.median(present))
        pct = {name: None if v is None else amount((v - median) / median * 100) for name, v in cells.items()}
        flagged = frozenset(name for name, p in pct.items()  # Flag on the % as shown (1 decimal).
                            if p is not None and p.quantize(Decimal('0.1'), ROUND_HALF_UP) > ABOVE_MARKET_PCT)
        rows.append(PriceRow(code, item.designation, item.unit, cells, median, pct, flagged))
    return rows


def _cap(value):
    return amount(min(FACTOR_CAP, max(Decimal('0'), Decimal(value))))


def _band(score):
    shown = score.quantize(Decimal('1'), ROUND_HALF_UP)  # Band follows the score as shown (no decimals).
    return next(label for limit, label in BANDS if shown <= limit)


def _reason(factor, points, facts, first=True):
    if points == 0:
        return 'No issue found' if first else 'No other issue found'
    if factor == 'Statement errors':
        return f'{facts["errors"]} of {facts["statements"]} statements need review'
    if factor == 'Missing statements':
        gaps = facts['gaps']
        return f'{gaps} statement number{"" if gaps == 1 else "s"} never sent'
    if factor == 'Prices above the median':
        return f'{facts["flagged"]} of {facts["cells"]} prices over {ABOVE_MARKET_PCT:.0f}% above median'
    return f'Median approval {facts["median_days"]:.1f} days (target {portfolio.TARGET_DAYS:.0f})'


def risk_scores(generated=None, table=None):
    """-> [RiskRow] for every contractor, highest score first. Four factors, 0-25 points each."""
    projects, statements, _ = generated or portfolio.generate()
    table = table if table is not None else price_table(load_prices(), load_bpu(BPU_FILE))
    contractor_of = {p['project']: p['contractor'] for p in projects}
    by_contractor = defaultdict(list)
    for s in statements:
        by_contractor[contractor_of[s['project']]].append(s)
    rows = []
    for contractor in sorted(set(contractor_of.values())):
        own = by_contractor[contractor]
        own_projects = {name for name, c in contractor_of.items() if c == contractor}
        numbers = defaultdict(list)
        for s in own:
            numbers[s['project']].append(s['statement_number'])
        gaps = sum(max(n) - len(n) for n in numbers.values())
        errors = sum(s['review_count'] > 0 for s in own)
        cells = [(row, name) for row in table for name in sorted(own_projects) if row.prices.get(name) is not None]
        flagged = sum(name in row.flagged for row, name in cells)
        days = [s['days_to_decision'] for s in own if s['days_to_decision'] is not None]
        median_days = statistics.median(days) if days else None
        points = {
            'Statement errors': _cap(Decimal(errors) / len(own) * ERRORS_WEIGHT) if own else _cap(0),
            'Missing statements': _cap(GAP_POINTS * gaps),
            'Prices above the median': _cap(Decimal(flagged) / len(cells) * PRICES_WEIGHT) if cells else _cap(0),
            'Slow approvals': _cap((median_days - portfolio.TARGET_DAYS) * SLOW_PER_DAY)
            if median_days is not None else _cap(0),
        }
        facts = {'errors': errors, 'statements': len(own), 'gaps': gaps, 'flagged': flagged, 'cells': len(cells),
                 'median_days': median_days}
        top = sorted(FACTORS, key=lambda f: -points[f])[:2]  # Stable sort: ties keep the FACTORS order.
        score = sum(points.values())
        rows.append(RiskRow(contractor, score, _band(score), points,
                            tuple(_reason(f, points[f], facts, i == 0) for i, f in enumerate(top))))
    return sorted(rows, key=lambda r: (-r.score, r.contractor))


def benchmark_view():
    """The one call the Portfolio & Risk page makes -> (risk rows, price rows)."""
    bpu = load_bpu(BPU_FILE)
    table = price_table(load_prices(), bpu)
    return risk_scores(portfolio.generate(), table), table


@dataclass(frozen=True)
class PlantedResults:
    """How the real checks did on the synthetic portfolio, whose problems were planted on purpose."""
    statements: int        # statements received
    planted: int           # planted statement problems (a missing statement counts once)
    caught: int            # planted problems that got a REVIEW finding
    clean: int             # statements with no planted problem
    knock_on: int          # clean statements flagged only because the one before had a planted error
    false_alarms: int      # other clean statements flagged
    prices_planted: int
    prices_caught: int
    prices_false: int      # price cells flagged that were not planted


def planted_results(generated=None, table=None):
    """Counted from the generated data and the real checks, so the numbers on the Home page stay true."""
    _, statements, findings = generated or portfolio.generate()
    by_key = {(s['project'], s['statement_number']): s for s in statements}
    reviews = defaultdict(set)
    for f in findings:
        if f['severity'] == 'REVIEW':
            reviews[f['statement_id']].add(f['check_id'])
    caught = 0
    for (project, number), kind in portfolio.PLANTED.items():
        if kind == 'missing statement':  # Caught when the next statement shows the gap in the numbering.
            after = by_key.get((project, number + 1))
            caught += bool(after and 'sequence' in reviews[after['statement_id']])
        else:
            caught += bool(reviews[by_key[(project, number)]['statement_id']])
    clean = [s for s in statements if s['planted_problem'] is None]
    flagged = [s for s in clean if reviews[s['statement_id']]]
    knock_on = sum(1 for s in flagged if by_key.get((s['project'], s['statement_number'] - 1), {}).get('planted_problem')
                   and reviews[s['statement_id']] <= {'continuity'})
    table = table if table is not None else price_table(load_prices(), load_bpu(BPU_FILE))
    flagged_cells = {(name, row.code) for row in table for name in row.flagged}
    planted_cells = set(PLANTED_PRICES)
    return PlantedResults(len(statements), len(portfolio.PLANTED), caught, len(clean), knock_on,
                          len(flagged) - knock_on, len(planted_cells), len(planted_cells & flagged_cells),
                          len(flagged_cells - planted_cells))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--prices', type=Path, required=True, help='write the synthetic price file here')
    args = parser.parse_args(argv)
    write_prices(args.prices, generate_prices(load_bpu(BPU_FILE)))
    print(f'Wrote {args.prices}')


if __name__ == '__main__':
    main()
