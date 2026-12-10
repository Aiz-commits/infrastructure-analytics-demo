"""AI Controller tables: values read and check results, laid out to read well on a laptop and a phone."""
import pandas as pd
import streamlit as st

from scripts.controller_checks import FIELDS, LABELS

ICONS = {'OK': '✅ OK', 'WARNING': '⚠️ WARNING', 'REVIEW': '⚠️ REVIEW', 'SKIPPED': '⏭️ SKIPPED'}


def values_table(statement):
    """Read-only view of the values: thousands separators, 'Uncertain' only when something is uncertain."""
    frame = values_frame(statement)
    if not frame['Uncertain'].astype(bool).any():
        frame = frame.drop(columns='Uncertain')
    st.dataframe(frame, hide_index=True, width='stretch',
                 column_config={'Value DH': st.column_config.NumberColumn(format='localized')})
    st.caption('Amounts in dirhams (DH). HT = before VAT · TTC = including VAT.')


def full_height(rows):
    """Table height that shows every row (no inner scroll box)."""
    return 38 + 35 * max(1, rows)


def values_frame(statement):
    return pd.DataFrame([{'Field': LABELS[f], 'Value DH': None if v.value is None else float(v.value),
                          'Cell': v.cell or 'not found', 'Source': v.source, 'Uncertain': 'yes' if v.uncertain else ''}
                         for f, v in ((f, statement.values[f]) for f in FIELDS)])


def findings_frame(findings):
    return pd.DataFrame([{'Status': ICONS[f.severity], 'Check': f.title,
                          'Difference DH': '' if f.difference is None else f'{f.difference:,.2f}',
                          'Evidence': f.evidence} for f in findings])
