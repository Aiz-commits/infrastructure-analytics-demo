"""Site navigation: Home first, the two product pages, and the older saved-report pages behind one entry."""
import hashlib

import streamlit as st

from ui.lang import current, t
from ui.portfolio_section import PORTFOLIO_PAGE
from ui.style import html, pill

HOME = '🏠 Home'
CONTROLLER_PAGE = '🤖 AI Controller'
OLDER = '🗂️ Saved reports (older demo)'
OLD_PAGES = ('Overview', 'Financial Audit', 'Technical Monitoring', 'Document Analysis', 'Report Center')
MAIN_PAGES = (HOME, CONTROLLER_PAGE, PORTFOLIO_PAGE, OLDER)


def _key(name):
    return name if current() == 'en' else f'{name}_{current()}'


def _menu(label, options, name, **args):
    """A menu with one widget per language: a menu whose labels change looks empty after a switch otherwise."""
    key = _key(name)
    if key not in st.session_state:
        st.session_state[key] = st.session_state.get(f'saved_{name}', options[0])
    names = {option: t(option) for option in options}
    st.session_state[f'saved_{name}'] = st.sidebar.radio(t(label), options, key=key, format_func=names.get, **args)
    return st.session_state[f'saved_{name}']


def go_to(page):
    """For on_click callbacks: change the page before the rerun, so the menu follows the button."""
    st.session_state['saved_nav'] = page
    st.session_state[_key('nav')] = page


def set_source(name, data, example):
    """The décompte the AI Controller works on (example or upload)."""
    st.session_state['ctrl_source'] = {'name': name, 'data': data, 'example': example,
                                       'digest': hashlib.sha256(data).hexdigest()}
    st.session_state['ctrl_site_example'] = False


def load_example(path, site=False):
    set_source(path.name, path.read_bytes(), True)
    st.session_state['ctrl_site_example'] = site


def navigation():
    """Render the sidebar menu and return the page to show (never OLDER itself)."""
    with st.sidebar:
        html('<div class="aic-brand">🏗️ AI Controller</div>'
             f'<div class="aic-brand-sub">{t("Public-works payment checks · demo")}</div>')
    page = _menu('Menu', MAIN_PAGES, 'nav', label_visibility='collapsed')
    if page == OLDER:
        page = _menu('Saved reports', OLD_PAGES, 'nav_old')
        st.sidebar.caption(t('The first version of the project: saved Excel reports. Uploads do not change them.'))
    with st.sidebar:
        html(pill(t('All data is synthetic')))
    return page
