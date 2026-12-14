"""Final polish: the Home page tells the story in seconds and opens the product in one click."""
from streamlit.testing.v1 import AppTest
from scripts.controller_checks import CHECK_ORDER, OPTIONAL_CHECKS
from scripts.policy import ROOT
from scripts.site_photos import TITLES as SITE_TITLES
from tests.test_controller_app import all_text
from ui.home_section import PHASES, home_stats, tested_stats
from ui.nav import CONTROLLER_PAGE, HOME
from ui.portfolio_section import PORTFOLIO_PAGE


def start():
    return AppTest.from_file(str(ROOT / 'app.py')).run(timeout=30)


def click(app, key):
    return next(b for b in app.button if b.key == key).click().run(timeout=60)


def test_home_stats_are_true():
    stats = dict((label, value) for value, label in home_stats())
    assert stats['automatic checks'] == str(len(CHECK_ORDER) - len(OPTIONAL_CHECKS) + len(SITE_TITLES))
    assert stats['document formats read (Excel, new layout, PDF, photo)'] == '4'
    assert stats['amounts computed by AI'] == '0'


def test_home_renders_cards():
    app = start()
    assert not app.exception
    text = all_text(app)
    for word in ('Read', 'Check', 'Decide', 'synthetic'):
        assert word in text, word
    assert len(PHASES) == 6
    for title, _, _ in PHASES:
        assert title in text, title


def test_try_it_now_opens_controller_with_example():
    app = click(start(), 'home_try')
    assert not app.exception
    assert app.sidebar.radio[0].value == CONTROLLER_PAGE
    text = all_text(app)
    assert 'Checks' in text
    assert 'check this zone' in text


def test_try_it_now_twice():
    app = click(start(), 'home_try')
    app.sidebar.radio[0].set_value(HOME).run(timeout=30)
    app = click(app, 'home_try')
    assert not app.exception
    assert app.sidebar.radio[0].value == CONTROLLER_PAGE


def test_portfolio_button():
    app = click(start(), 'home_portfolio')
    assert not app.exception
    assert app.sidebar.radio[0].value == PORTFOLIO_PAGE
    assert 'Contractor risk' in all_text(app)


def test_phase_cards_in_reading_order_on_phone():
    """Cards are built one row at a time, so they stack 1-2-3-4-5-6 on a phone."""
    text = all_text(start())
    positions = [text.index(f'{n} · {title}') for n, (title, _, _) in enumerate(PHASES, start=1)]
    assert positions == sorted(positions)


def test_tested_stats_are_counted_from_the_checks():
    stats = tested_stats()
    assert stats[0][0] == '10 / 10' and '31 synthetic statements' in stats[0][1]
    assert stats[1] == ('3 / 3', 'planted overpriced items flagged, and no other price')
    assert stats[2][0] == '0' and '22 clean statements' in stats[2][1] and '1 extra flag' in stats[2][1]


def test_home_shows_tested_section():
    text = all_text(start())
    assert 'Planted problems, caught' in text and '10 / 10' in text
