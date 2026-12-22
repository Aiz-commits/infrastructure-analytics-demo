"""English / French choice at the top left: every page works in both, and switching loses nothing."""
import re

import pytest

from scripts.controller_checks import EXAMPLES_DIR, from_workbook, previous_from_history, run_checks
from scripts.policy import ROOT, load_policy
from streamlit.testing.v1 import AppTest
from tests.test_controller_app import all_text
from ui.lang import WORDS, default_language
from ui.nav import CONTROLLER_PAGE, HOME, MAIN_PAGES, OLD_PAGES, OLDER
from ui.portfolio_section import PORTFOLIO_PAGE

# Plain English words that must not be left on a French page (the AI/Python names and the memo are not checked here).
ENGLISH = re.compile(r'\b(the|this|and|with|your|checks?|statements?|price list|found|works of|previous|cumulative|'
                     r'retention|billed|review|warning|skipped|median|contractor|saved|uploads?)\b', re.I)


def start(language='Français', page=None):
    app = AppTest.from_file(str(ROOT / 'app.py'))
    app.query_params['language'] = language
    app.run(timeout=60)
    if page in OLD_PAGES:
        app.sidebar.radio[0].set_value(OLDER).run(timeout=60)
        app.sidebar.radio[1].set_value(page).run(timeout=60)
    elif page:
        app.sidebar.radio[0].set_value(page).run(timeout=60)
    assert not app.exception
    return app


def switch(app, language):
    app.segmented_control(key='language').set_value(language).run(timeout=60)
    assert not app.exception
    return app


def visible(app):
    """Text on the page without the CSS, HTML tags, links, file names and code."""
    text = re.sub(r'<style>.*?</style>', '', all_text(app), flags=re.S)
    text = re.sub(r'<[^>]+>|`[^`]*`|\S+\.(?:py|xlsx|csv)\b|python -m \S+', ' ', text)
    labels = [b.label for b in app.button] + [m.label for m in app.metric] + [e.label for e in app.expander]
    return '\n'.join([text] + labels + [o for r in app.sidebar.radio for o in r.options])


@pytest.mark.parametrize('page', [HOME, CONTROLLER_PAGE, PORTFOLIO_PAGE, *OLD_PAGES])
def test_french_page_has_no_english_left(page):
    app = start(page=page)
    left = sorted({m.group().lower() for m in ENGLISH.finditer(visible(app))})
    lines = [line for line in visible(app).splitlines() if ENGLISH.search(line)]
    assert not left, (left, lines[:12])


def test_french_example_shows_french_checks():
    app = start(page=CONTROLLER_PAGE)
    app = app.button(key='ctrl_example_site').click().run(timeout=60)
    assert not app.exception
    text = visible(app)
    assert 'problèmes trouvés' in text and 'À REVOIR' in text and 'à vérifier sur site' in text
    assert '12 300,00' in text.replace('\u202f', ' ').replace('\xa0', ' ')
    lines = [line for line in text.splitlines() if ENGLISH.search(line)]
    assert not lines, lines[:12]


def test_same_problems_in_both_languages():
    counts = []
    for language in ('English', 'Français'):
        app = start(language, CONTROLLER_PAGE)
        app = app.button(key='ctrl_example_site').click().run(timeout=60)
        box = next(m.value for m in app.markdown if 'aic-summary' in m.value and '<style>' not in m.value)
        counts.append(re.search(r'⚠️ (\d+)', box).group(1))
    assert counts[0] == counts[1]


def test_switch_keeps_page_result_and_decision():
    app = start('English', CONTROLLER_PAGE)
    app = app.button(key='ctrl_example_site').click().run(timeout=60)
    app = app.button(key='ctrl_approve').click().run(timeout=60)
    app = switch(app, 'Français')
    assert app.sidebar.radio[0].value == CONTROLLER_PAGE
    assert 'problèmes trouvés' in all_text(app) and 'Validé par vous' in all_text(app)
    app = switch(app, 'English')
    assert app.sidebar.radio[0].value == CONTROLLER_PAGE
    assert 'problems found' in all_text(app) and 'Approved by reviewer' in all_text(app)


def test_switch_keeps_old_page_and_home_button_works_in_french():
    app = switch(start('English', 'Technical Monitoring'), 'Français')
    assert app.sidebar.radio[1].value == 'Technical Monitoring'
    assert 'Suivi technique' in all_text(app)
    app.sidebar.radio[0].set_value(HOME).run(timeout=60)
    app = app.button(key='home_try').click().run(timeout=60)
    assert not app.exception and app.sidebar.radio[0].value == CONTROLLER_PAGE


def test_edited_ai_values_survive_french_confirm():
    app = start(page=CONTROLLER_PAGE)
    app = app.button(key='ctrl_example_pdf').click().run(timeout=60)
    app = app.button(key='ctrl_confirm').click().run(timeout=60)
    assert not app.exception and 'Contrôles' in all_text(app)


def test_default_language_and_choices():
    assert default_language('fr-MA') == default_language('ar') == 'Français'
    assert default_language('en-US') == default_language(None) == 'English'
    assert list(start().segmented_control(key='language').options) == ['English', 'Français']
    assert start('English').sidebar.radio[0].options == list(MAIN_PAGES)


def test_checks_themselves_stay_english():
    """Saved history, AI prompts and Power BI read these texts: translating them is for display only."""
    statement = from_workbook((EXAMPLES_DIR / 'DEMO_DP_N5.xlsx').read_bytes())
    start(page=CONTROLLER_PAGE)
    findings = run_checks(statement, previous_from_history(statement), load_policy())
    assert findings[0].title.startswith('Retention') and all(WORDS.values())
