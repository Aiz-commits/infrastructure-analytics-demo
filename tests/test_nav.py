"""Final polish: the site opens on Home; the 5 older pages sit behind one menu entry."""
from streamlit.testing.v1 import AppTest
from scripts.policy import ROOT
from tests.test_controller_app import all_text
from ui.nav import HOME, OLD_PAGES, OLDER


def start():
    return AppTest.from_file(str(ROOT / 'app.py')).run(timeout=30)


def test_default_page_is_home():
    app = start()
    assert not app.exception
    assert app.sidebar.radio[0].value == HOME
    assert 'Check a public-works payment statement in seconds' in all_text(app)


def test_old_pages_behind_older_entry():
    app = start()
    app.sidebar.radio[0].set_value(OLDER).run(timeout=30)
    assert not app.exception
    assert list(app.sidebar.radio[1].options) == list(OLD_PAGES)


def test_back_to_home_hides_old_radio():
    app = start()
    app.sidebar.radio[0].set_value(OLDER).run(timeout=30)
    app.sidebar.radio[0].set_value(HOME).run(timeout=30)
    assert not app.exception
    assert len(app.sidebar.radio) == 1
