"""Phase 6: synthetic project prices, price benchmark and contractor risk score (pure Python)."""
from decimal import Decimal
import pytest
from scripts import benchmark, portfolio
from scripts.bpu import BPU_FILE, BpuItem, load_bpu

BPU = load_bpu(BPU_FILE)
PROJECTS = [p.project for p in portfolio.PROJECTS]


def table(prices=None, bpu=None):
    return benchmark.price_table(prices if prices is not None else benchmark.load_prices(), bpu or BPU)


def one_code(values):
    bpu = {'X-01': BpuItem('X-01', 'Test item', 'U', Decimal('1'), Decimal('100'))}
    prices = {(project, 'X-01'): Decimal(v) for project, v in zip(PROJECTS, values)}
    return benchmark.price_table(prices, bpu)[0]


# --- Task 1: prices and price table ---

def test_committed_prices_match_generator():
    generated = {(r['Project'], r['Code']): r['Unit price HT'] for r in benchmark.generate_prices(BPU)}
    assert benchmark.load_prices() == generated, \
        'Run: python -m scripts.benchmark --prices contract/PORTFOLIO_PRICES.csv'


def test_32_rows_all_positive():
    rows = benchmark.generate_prices(BPU)
    assert len(rows) == len(PROJECTS) * len(BPU) == 32
    assert all(r['Unit price HT'] > 0 for r in rows)


def test_only_planted_cells_flagged():
    flagged = {(project, row.code) for row in table() for project in row.flagged}
    assert flagged == set(benchmark.PLANTED_PRICES)


def test_pct_exact_decimal():
    row = one_code(['100', '100', '100', '130'])
    assert row.median == Decimal('100.00')
    assert row.pct_vs_median[PROJECTS[3]] == Decimal('30.00')
    assert row.flagged == frozenset({PROJECTS[3]})


def test_exactly_ten_percent_not_flagged():
    row = one_code(['100', '100', '100', '110'])
    assert row.pct_vs_median[PROJECTS[3]] == Decimal('10.00')
    assert row.flagged == frozenset()


def test_missing_price_is_blank():
    prices = benchmark.load_prices()
    del prices[(PROJECTS[0], 'DEMO-VR-01')]
    row = next(r for r in table(prices) if r.code == 'DEMO-VR-01')
    assert row.prices[PROJECTS[0]] is None and row.pct_vs_median[PROJECTS[0]] is None
    others = sorted(prices[(p, 'DEMO-VR-01')] for p in PROJECTS[1:])
    assert row.median == others[1]


def test_bad_file_raises(tmp_path):
    bad = tmp_path / 'prices.csv'
    bad.write_text('Project,Code,Unit price HT\nDEMO ROAD R1,DEMO-VR-01,abc\n', encoding='utf-8')
    with pytest.raises(ValueError):
        benchmark.load_prices(bad)


# --- Task 2: risk score ---

def scores(generated=None):
    return {r.contractor: r for r in benchmark.risk_scores(generated)}


def test_three_contractors_three_bands():
    rows = benchmark.risk_scores()
    assert [r.contractor for r in rows] == ['Gamma Infra (fictional)', 'Beta Build (fictional)',
                                            'Alpha Works (fictional)']
    assert {r.contractor: r.band for r in rows} == {'Gamma Infra (fictional)': 'High',
                                                    'Beta Build (fictional)': 'Medium',
                                                    'Alpha Works (fictional)': 'Low'}


def test_points_capped_and_score_in_range():
    for row in benchmark.risk_scores():
        assert set(row.points) == set(benchmark.FACTORS)
        assert all(Decimal('0') <= p <= benchmark.FACTOR_CAP for p in row.points.values())
        assert Decimal('0') <= row.score <= Decimal('100')
        assert row.score == sum(row.points.values())


def test_gamma_points():
    gamma = scores()['Gamma Infra (fictional)']
    assert gamma.points == {'Statement errors': Decimal('25.00'), 'Missing statements': Decimal('0.00'),
                            'Prices above the median': Decimal('25.00'), 'Slow approvals': Decimal('25.00')}
    assert gamma.score == Decimal('75.00')


def test_beta_has_one_gap():
    assert scores()['Beta Build (fictional)'].points['Missing statements'] == Decimal('12.50')


def test_reasons_use_real_numbers():
    rows = benchmark.risk_scores()
    assert '4 of 6' in scores()['Gamma Infra (fictional)'].reasons[0]
    text = ' '.join(' '.join(r.reasons) for r in rows).lower()
    assert not any(word in text for word in ('cheat', 'fraud', 'wrong'))


def test_no_decided_statements_slow_is_zero():
    projects, statements, findings = portfolio.generate()
    pending = [{**s, 'days_to_decision': None} for s in statements]
    assert all(r.points['Slow approvals'] == 0 for r in benchmark.risk_scores((projects, pending, findings)))


def test_tie_order_follows_factors():
    gamma = scores()['Gamma Infra (fictional)']
    assert gamma.reasons[0] == '4 of 6 statements need review'
    assert gamma.reasons[1] == '2 of 8 prices over 10% above median'


def test_zero_second_factor_reads_no_other_issue():
    assert scores()['Alpha Works (fictional)'].reasons == ('4 of 19 statements need review', 'No other issue found')


def test_deterministic():
    assert benchmark.risk_scores() == benchmark.risk_scores()
    assert benchmark.benchmark_view() == benchmark.benchmark_view()


# --- Final polish: Phase 6 deferred fixes ---

def test_band_uses_shown_score():
    assert benchmark._band(Decimal('33.4')) == 'Low'
    assert benchmark._band(Decimal('33.6')) == 'Medium'
    assert benchmark._band(Decimal('66.5')) == 'High'


def test_flag_uses_shown_pct():
    row = one_code(['100', '100', '100', '110.04'])
    assert row.flagged == frozenset()


def test_bom_file_loads(tmp_path):
    path = tmp_path / 'prices.csv'
    path.write_text('Project,Code,Unit price HT\nDEMO ROAD R1,DEMO-VR-01,85.00\n', encoding='utf-8-sig')
    assert benchmark.load_prices(path) == {('DEMO ROAD R1', 'DEMO-VR-01'): Decimal('85.00')}


def test_zero_statement_contractor():
    projects, statements, findings = portfolio.generate()
    projects = projects + [{**projects[0], 'project': 'DEMO EMPTY E5', 'contractor': 'Delta New (fictional)'}]
    rows = scores((projects, statements, findings))
    assert rows['Delta New (fictional)'].score == Decimal('0.00')
    assert rows['Delta New (fictional)'].band == 'Low'


def test_factor_label_says_median():
    assert 'Prices above the median' in benchmark.FACTORS


def test_planted_results_match_the_answer_key():
    from scripts.benchmark import planted_results
    r = planted_results()
    assert (r.planted, r.caught) == (len(portfolio.PLANTED), len(portfolio.PLANTED))
    assert (r.prices_planted, r.prices_caught, r.prices_false) == (3, 3, 0)
    assert r.false_alarms == 0 and r.knock_on == 1
    assert r.clean + r.planted - 1 == r.statements  # The missing statement was never received.
