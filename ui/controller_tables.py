"""AI Controller tables: values read and check results, laid out to read well on a laptop and a phone.

Each table is drawn twice: a normal Streamlit table for wide screens, and a list of small cards for phones (CSS in
ui/style.py shows one or the other), so no column is ever cut off on a narrow screen."""
from html import escape

import pandas as pd
import streamlit as st

from scripts.controller_checks import FIELDS, LABELS
from ui.lang import column, columns, evidence_of, message, num, t, table, title_of

ICONS = {'OK': '✅ OK', 'WARNING': '⚠️ WARNING', 'REVIEW': '⚠️ REVIEW', 'SKIPPED': '⏭️ SKIPPED'}
PROBLEM_SEVERITIES = ('REVIEW', 'WARNING')
SUMMARY_LIMIT = 6


def _text(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ''
    if isinstance(value, float):
        return num(f'{value:,.2f}')
    return message(value)


def _flagged(status):
    """A row needs a look unless its status is OK or SKIPPED (or there is no status column)."""
    return status is not None and status not in ('OK', ICONS['OK'], ICONS['SKIPPED'])


def phone_cards(frame, title_columns, status_column=None):
    """HTML cards, one per row: the title columns in bold on top, every other non-empty column below it.
    Rows whose status is not OK get an orange edge, so problems stand out while scrolling."""
    cards = []
    for row in frame.to_dict('records'):
        title = ' · '.join(escape(_text(row[c])) for c in title_columns if _text(row.get(c)))
        details = ' · '.join(f'<span>{escape(column(str(c)))}</span> {escape(_text(v))}'
                             for c, v in row.items() if c not in title_columns and _text(v))
        flag = ' flag' if _flagged(row.get(status_column) if status_column else None) else ''
        cards.append(f'<div class="aic-row{flag}"><div class="aic-row-title">{title}</div>{details}</div>')
    return f'<div class="aic-phone">{"".join(cards)}</div>'


def responsive_table(frame, key, title_columns, status_column=None, **dataframe_args):
    """Streamlit table on wide screens, cards on phones."""
    with st.container(key=f'aicwide_{key}'):
        if 'column_config' in dataframe_args:
            dataframe_args['column_config'] = columns(dataframe_args['column_config'])
        st.dataframe(table(frame), hide_index=True, width='stretch', **dataframe_args)
    st.markdown(phone_cards(frame, title_columns, status_column), unsafe_allow_html=True)


def values_table(statement):
    """Read-only view of the values: thousands separators, 'Uncertain' only when something is uncertain."""
    frame = values_frame(statement)
    if not frame['Uncertain'].astype(bool).any():
        frame = frame.drop(columns='Uncertain')
    responsive_table(frame, 'values', ['Field', 'Value DH'],
                     column_config={'Value DH': st.column_config.NumberColumn(format='localized')})
    st.caption(t('Amounts in dirhams (DH). HT = before VAT · TTC = including VAT.',
                 'Montants en dirhams (DH). HT = hors taxes · TTC = toutes taxes comprises.'))


def full_height(rows):
    """Table height that shows every row (no inner scroll box)."""
    return 38 + 35 * max(1, rows)


def values_frame(statement):
    return pd.DataFrame([{'Field': LABELS[f], 'Value DH': None if v.value is None else float(v.value),
                          'Cell': v.cell or 'not found', 'Source': v.source, 'Uncertain': 'yes' if v.uncertain else ''}
                         for f, v in ((f, statement.values[f]) for f in FIELDS)])


def findings_frame(findings):
    return pd.DataFrame([{'Status': ICONS[f.severity], 'Check': title_of(f),
                          'Difference DH': '' if f.difference is None else num(f'{f.difference:,.2f}'),
                          'Evidence': evidence_of(f)} for f in findings])


def summary_lines(findings):
    """One short plain line per problem (REVIEW first, then WARNING)."""
    problems = sorted((f for f in findings if f.severity in PROBLEM_SEVERITIES),
                      key=lambda f: PROBLEM_SEVERITIES.index(f.severity))
    lines = []
    for f in problems:
        amount = '' if f.difference is None else f' — {num(f"{f.difference:,.2f}")} DH'
        lines.append(f'{title_of(f)}{amount} ({evidence_of(f)})')
    return lines


def summary_box(findings):
    """The answer first: how many problems, and one line each, before the detailed tables."""
    lines = summary_lines(findings)
    if not lines:
        skipped = any(f.severity == 'SKIPPED' for f in findings)
        tail = (t('Some checks were skipped — see below.', "Certains contrôles n'ont pas pu être faits — voir plus bas.")
                if skipped else t('Every check passed.', 'Tous les contrôles sont bons.'))
        body = f'<div class="aic-summary ok"><b>✅ {t("No problem found.", "Aucun problème trouvé.")}</b> {tail}</div>'
    else:
        shown = ''.join(f'<li>{escape(line)}</li>' for line in lines[:SUMMARY_LIMIT])
        more = '<li>' + t(f'… and {len(lines) - SUMMARY_LIMIT} more below',
                             f'… et {len(lines) - SUMMARY_LIMIT} de plus en dessous') + '</li>' if len(lines) > SUMMARY_LIMIT else ''
        word = 'problem' if len(lines) == 1 else 'problems'
        s = '' if len(lines) == 1 else 's'
        head = t(f'<b>⚠️ {len(lines)} {word} found</b> — details in the tables below.',
                 f'<b>⚠️ {len(lines)} problème{s} trouvé{s}</b> — détails dans les tableaux plus bas.')
        body = (f'<div class="aic-summary">{head}'
                f'<ul>{shown}{more}</ul></div>')
    st.markdown(body, unsafe_allow_html=True)
