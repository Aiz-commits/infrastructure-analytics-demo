"""Home page: what the AI Controller is, in seconds, and one click to try it. Every number shown is true."""
import streamlit as st

from scripts.benchmark import planted_results
from scripts.controller_checks import CHECK_ORDER, EXAMPLES_DIR, OPTIONAL_CHECKS
from scripts.site_photos import TITLES as SITE_TITLES
from ui.lang import t
from ui.nav import CONTROLLER_PAGE, go_to, load_example
from ui.portfolio_section import PORTFOLIO_PAGE
from ui.style import card, html, pill, stat

REPO = 'https://github.com/Aiz-commits/infrastructure-analytics-demo'
LINKS = (('Business plan (PDF)', f'{REPO}/blob/main/docs/pitch/business_plan.pdf'),
         ('Pitch deck (PDF)', f'{REPO}/blob/main/docs/pitch/pitch_deck.pdf'),
         ('Source code', REPO),
         ('LinkedIn', 'https://www.linkedin.com/in/ilyass-aizzi/'))
STEPS = (('📄', 'Read', 'Excel, PDF or a phone photo. The AI reads it; you confirm the values.'),
         ('🧮', 'Check', 'Every rule runs in Python: VAT, retention, continuity, price list, site photos.'),
         ('✅', 'Decide', 'A clear memo and email. A human approves — on the web, or by phone in the email demo.'))
# (title, one line, where to see it)
PHASES = (('Controller', 'Reads a décompte, runs every rule in Python and writes the memo.', 'AI Controller'),
          ('PDF & photo reading', 'Scans and phone photos read by AI; you confirm every value.', 'AI Controller'),
          ('Email + phone approval', 'A décompte sent by email is checked; approve on your phone.', 'README (local demo)'),
          ('Price list (BPU)', 'Every line checked against the contract unit prices and quantities.', 'AI Controller'),
          ('Billed vs built', 'Site photos compared with billed quantities: "check this zone".', 'AI Controller'),
          ('Portfolio & Risk', 'Prices across projects and a 0–100 contractor risk score.', 'Portfolio & Risk'))
PHASE_ICONS = ('🧠', '📷', '📲', '📋', '🏗️', '📊')
FILE_TYPES = ('Excel', 'Excel, new layout', 'PDF', 'photo')


def home_stats():
    """-> [(value, label)]. Counted from the code, so they stay true."""
    return [(str(len(CHECK_ORDER) - len(OPTIONAL_CHECKS) + len(SITE_TITLES)), 'automatic checks'),
            (str(len(FILE_TYPES)), 'document formats read (Excel, new layout, PDF, photo)'),
            ('0', 'amounts computed by AI'),
            ('1', 'human approval per decision')]


@st.cache_data(show_spinner=False)
def tested_stats():
    """-> [(value, label)]: the real checks run on the synthetic portfolio, where problems were planted on purpose."""
    r = planted_results()
    knock_on = (f' ({r.knock_on} extra flag right after a planted error, as expected)' if r.knock_on == 1 else
                f' ({r.knock_on} extra flags right after a planted error, as expected)' if r.knock_on else '')
    return [(f'{r.caught} / {r.planted}', f'planted statement errors caught, in {r.statements} synthetic statements'),
            (f'{r.prices_caught} / {r.prices_planted}', 'planted overpriced items flagged'
             + ('' if r.prices_false else ', and no other price')),
            (str(r.false_alarms), f'false alarms on the {r.clean} clean statements{knock_on}')]


def _try_it():
    load_example(EXAMPLES_DIR / 'DEMO_DP_N5.xlsx', site=True)
    go_to(CONTROLLER_PAGE)


def _grid(items, columns):
    """One st.columns row per line of cards, so on a phone they stack in reading order."""
    for start in range(0, len(items), columns):
        for col, markup in zip(st.columns(columns), items[start:start + columns]):
            with col:
                html(markup)


def home_section():
    html(pill(t('Student project · all data is synthetic')))
    html(t('<div class="aic-h1">Check a public-works payment statement in seconds.</div>'
           '<div class="aic-sub">The <b>AI Controller</b> reads a Moroccan décompte, runs every check in Python and tells '
           'you what needs review — with the exact cell or line. The AI never computes money; a human always decides.</div>',
           '<div class="aic-h1">Contrôlez un décompte de travaux publics en quelques secondes.</div>'
           "<div class=\"aic-sub\">L'<b>AI Controller</b> lit un décompte marocain, fait tous les contrôles en Python et vous "
           "dit quoi revoir — avec la cellule ou la ligne exacte. L'IA ne calcule jamais d'argent ; un humain décide "
           'toujours.</div>'))
    with st.container(horizontal=True, wrap=True, gap='small'):  # Buttons size to their text; wrap on phones.
        st.button(t('▶ Try it now', '▶ Essayer maintenant'), key='home_try', type='primary', on_click=_try_it, width='content')
        st.button(t('📊 See the portfolio view', '📊 Voir le portefeuille'), key='home_portfolio', on_click=go_to, args=(PORTFOLIO_PAGE,),
                  width='content')
    st.caption(t('One click loads a synthetic example: 4 planted problems in the décompte + 2 in the site photos.',
                 'Un clic charge un exemple fictif : 4 problèmes cachés dans le décompte + 2 dans les photos de chantier.'))

    _grid([stat(value, t(label)) for value, label in home_stats()], 4)

    html(t('<div class="aic-eyebrow">Tested</div><div class="aic-h2">Planted problems, caught</div>'
           '<div class="aic-sub">Synthetic statements with errors planted on purpose, run through the same checks.</div>',
           '<div class="aic-eyebrow">Testé</div><div class="aic-h2">Problèmes cachés, trouvés</div>'
           '<div class="aic-sub">Des décomptes fictifs avec des erreurs mises exprès, passés dans les mêmes contrôles.</div>'))
    _grid([stat(value, t(label)) for value, label in tested_stats()], 3)

    html(t('<div class="aic-eyebrow">How it works</div><div class="aic-h2">Read · Check · Decide</div>',
           '<div class="aic-eyebrow">Comment ça marche</div><div class="aic-h2">Lire · Contrôler · Décider</div>'))
    _grid([card(t(title), t(body), icon) for icon, title, body in STEPS], 3)

    html(t('<div class="aic-eyebrow">What\'s inside</div><div class="aic-h2">Built in 6 phases</div>',
           '<div class="aic-eyebrow">Ce qu\'il y a dedans</div><div class="aic-h2">Construit en 6 étapes</div>'))
    _grid([card(f'{number} · {t(title)}',
                f'{t(body)}<div class="aic-where">{t("On:", "Où :")} {t(where)}</div>', icon)
           for number, ((title, body, where), icon) in enumerate(zip(PHASES, PHASE_ICONS), start=1)], 3)

    links = ''.join(f'<a href="{url}" target="_blank">{t(label)}</a>' for label, url in LINKS)
    html(f'<div class="aic-footer">{links}<br><br>' +
         t('Student project by Ilyass Aizzi (BBA, Al Akhawayn University). '
           'All companies, projects and amounts are synthetic. Nothing here is real data.',
           "Projet étudiant d'Ilyass Aizzi (BBA, Université Al Akhawayn). "
           "Les entreprises, projets et montants sont tous fictifs. Aucune donnée réelle ici.") + '</div>')
