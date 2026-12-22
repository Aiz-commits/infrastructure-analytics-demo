"""Streamlit side of Phase 6: what the AI Controller shows a client with many projects (synthetic data only).

One risk list, one price table, one 'how it works' expander. Every number comes from scripts/benchmark.py."""
import csv

import pandas as pd
import streamlit as st

from scripts import benchmark
from scripts.portfolio import LABEL, PROJECTS, TARGET_DAYS
from ui.lang import columns, num, t, table
from ui.style import page_header

PORTFOLIO_PAGE = '📊 Portfolio & Risk'
BAND_COLOURS = {'Low': 'background-color: #d9f2e3', 'Medium': 'background-color: #fff1c7',
                'High': 'background-color: #f9d6d5'}
FLAG_STYLE = 'background-color: #f9d6d5; font-weight: 600'
HOW = f"""Each contractor gets **0–25 points** on four things, so the score is **0–100**:

| Factor | What is measured | Points |
|---|---|---|
| Statement errors | Share of its statements with at least one error needing review | 50% of statements → 25 |
| Missing statements | Statement numbers that were never sent | 12.5 per missing number |
| Prices above the median | Share of its prices more than {benchmark.ABOVE_MARKET_PCT:.0f}% above the median of all projects | 25% of prices → 25 |
| Slow approvals | Median days from submission to decision, above the {TARGET_DAYS:.0f}-day target | 5 per extra day |

Bands: **0–33 Low**, **34–66 Medium**, **67–100 High**. Python computes everything; no AI is used on this page.
Demo assumption: in this simulation, slow approvals follow the quality of the contractor's files."""

HOW_FR = f"""Chaque entreprise reçoit **0 à 25 points** sur quatre sujets, donc le score va de **0 à 100** :

| Sujet | Ce qui est mesuré | Points |
|---|---|---|
| Erreurs de décompte | Part de ses décomptes avec au moins une erreur à revoir | 50 % des décomptes → 25 |
| Décomptes manquants | Numéros de décompte jamais envoyés | 12,5 par numéro manquant |
| Prix au-dessus de la médiane | Part de ses prix à plus de {benchmark.ABOVE_MARKET_PCT:.0f} % au-dessus de la médiane des projets | 25 % des prix → 25 |
| Validations lentes | Jours (médiane) entre l'envoi et la décision, au-delà de l'objectif de {TARGET_DAYS:.0f} jours | 5 par jour en plus |

Niveaux : **0–33 Faible**, **34–66 Moyen**, **67–100 Élevé**. Python calcule tout ; aucune IA sur cette page.
Hypothèse de la démo : dans cette simulation, les validations lentes viennent de la qualité des dossiers de l'entreprise."""


UNITS = {'ml': 'm (linear)', 'U': 'unit', 'm2': 'm²', 'm3': 'm³'}
CONTRACTOR = {p.project: p.contractor.split()[0] for p in PROJECTS}  # 'Gamma Infra (fictional)' -> 'Gamma'


def _header(project):
    return f'{project} · {CONTRACTOR[project]}' if project in CONTRACTOR else project


def _money(value):
    return num(f'{value:,.2f}')


def _risk_frame(rows):
    return pd.DataFrame([{'Contractor': r.contractor, 'Score': f'{r.score:.0f} / 100', 'Band': r.band,
                          'Main reason': r.reasons[0], 'Also': r.reasons[1]} for r in rows])


def _price_frame(rows, projects):
    records = []
    for row in rows:
        record = {'Item': f'{t(row.designation)} ({row.code})', 'Unit': UNITS.get(row.unit, row.unit)}
        for project in projects:
            price, pct = row.prices[project], row.pct_vs_median[project]
            record[_header(project)] = '—' if price is None else f'{_money(price)} ({num(f"{pct:+.1f}")}%)'
        record['Median'] = _money(row.median)
        records.append(record)
    return pd.DataFrame(records)


def _flag_styles(frame, rows, projects):
    styles = pd.DataFrame('', index=frame.index, columns=frame.columns)
    for index, row in enumerate(rows):
        for project in row.flagged & set(projects):
            styles.loc[index, _header(project)] = FLAG_STYLE
    return styles


def portfolio_section():
    page_header(t(PORTFOLIO_PAGE), t('What the AI Controller shows a client with many projects: which prices stand out, '
                                     'and which contractor to check first.',
                                     "Ce que l'AI Controller montre à un client qui a plusieurs projets : quels prix "
                                     'sortent du lot, et quelle entreprise contrôler en premier.'))
    try:
        risks, prices = benchmark.benchmark_view()
    except (ValueError, OSError, KeyError, csv.Error):
        st.error(t('Portfolio data unavailable.', 'Données du portefeuille indisponibles.'))
        return
    projects = list(prices[0].prices) if prices else []

    st.subheader(t('Contractor risk', 'Risque par entreprise'))
    risk = table(_risk_frame(risks))
    colours = {t(band): colour for band, colour in BAND_COLOURS.items()}
    st.dataframe(risk.style.map(lambda band: colours.get(band, ''), subset=[t('Band')]),
                 hide_index=True, width='stretch',
                 column_config=columns({'Contractor': st.column_config.TextColumn(width='medium'),
                                        'Score': st.column_config.TextColumn(width='small'),
                                        'Band': st.column_config.TextColumn(width='small')}))

    st.subheader(t('Price check', 'Contrôle des prix'))
    st.caption(t(f'Unit price HT (DH) paid on each project (column = project · contractor), and its % vs the median. '
                 f'Red = more than {benchmark.ABOVE_MARKET_PCT:.0f}% above the median.',
                 f'Prix unitaire HT (DH) payé sur chaque projet (colonne = projet · entreprise), et son écart en % avec '
                 f'la médiane. Rouge = plus de {benchmark.ABOVE_MARKET_PCT:.0f} % au-dessus de la médiane.'))
    shown = table(_price_frame(prices, projects))
    st.dataframe(shown.style.apply(lambda frame: _flag_styles(frame, prices, projects), axis=None),
                 hide_index=True, width='stretch')

    with st.expander(t('How the score is calculated', 'Comment le score est calculé')):
        st.markdown(t(HOW, HOW_FR))
    st.caption(t(f'{LABEL}. A score says where to look first, not that anything is wrong.',
                 f'{t(LABEL)}. Un score dit où regarder en premier, pas que quelque chose est faux.'))
