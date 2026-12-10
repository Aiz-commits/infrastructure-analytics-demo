"""Site navigation: Home first, the two product pages, and the older saved-report pages behind one entry."""
import hashlib

import streamlit as st

from ui.portfolio_section import PORTFOLIO_PAGE
from ui.style import html, pill

HOME = '🏠 Home'
CONTROLLER_PAGE = '🤖 AI Controller'
OLDER = '🗂️ Saved reports (older demo)'
OLD_PAGES = ('Overview', 'Financial Audit', 'Technical Monitoring', 'Document Analysis', 'Report Center')
MAIN_PAGES = (HOME, CONTROLLER_PAGE, PORTFOLIO_PAGE, OLDER)


def go_to(page):
    """For on_click callbacks: change the page before the rerun, so the menu follows the button."""
    st.session_state['nav'] = page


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
             '<div class="aic-brand-sub">Public-works payment checks · demo</div>')
    page = st.sidebar.radio('Menu', MAIN_PAGES, key='nav', label_visibility='collapsed')
    if page == OLDER:
        page = st.sidebar.radio('Saved reports', OLD_PAGES, key='nav_old')
        st.sidebar.caption('The first version of the project: saved Excel reports. Uploads do not change them.')
    with st.sidebar:
        html(pill('All data is synthetic'))
    return page
