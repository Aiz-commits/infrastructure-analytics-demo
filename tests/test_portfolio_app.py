"""Phase 6: the Portfolio & Risk page renders from Python only and fails softly on bad data."""
from unittest.mock import patch
from tests.test_app import run_page
from tests.test_controller_app import all_text

PAGE = '📊 Portfolio & Risk'


def test_portfolio_page_renders():
    app = run_page(PAGE)
    assert not app.exception
    assert not app.error
    text = all_text(app)
    for expected in ('Contractor risk', 'Price check', 'Gamma Infra (fictional)', 'High',
                     'Synthetic portfolio — generated, not real', '+22.0%'):
        assert expected in text, expected


def test_portfolio_page_bad_prices_file(tmp_path):
    bad = tmp_path / 'prices.csv'
    bad.write_text('Project,Code,Unit price HT\nDEMO ROAD R1,DEMO-VR-01,junk\n', encoding='utf-8')
    with patch('scripts.benchmark.PRICES_FILE', bad):
        app = run_page(PAGE)
    assert not app.exception
    assert 'Portfolio data unavailable.' in [e.value for e in app.error]


def test_portfolio_page_csv_error(tmp_path):
    bad = tmp_path / 'prices.csv'
    bad.write_text('Project,Code,Unit price HT\n"DEMO ROAD R1' + 'x' * 140000 + '\n', encoding='utf-8')
    with patch('scripts.benchmark.PRICES_FILE', bad):
        app = run_page(PAGE)
    assert not app.exception
    assert 'Portfolio data unavailable.' in [e.value for e in app.error]


def test_risk_columns_split():
    app = run_page(PAGE)
    columns = list(app.dataframe[0].value.columns)
    assert 'Main reason' in columns and 'Also' in columns and 'Why' not in columns


def test_price_table_names_contractor_and_plain_units():
    app = run_page(PAGE)
    prices = app.dataframe[1].value
    assert 'DEMO SCHOOL S4 · Gamma' in prices.columns
    assert 'ml' not in set(prices['Unit']) and 'm (linear)' in set(prices['Unit']) and 'unit' in set(prices['Unit'])
