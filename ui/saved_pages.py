"""The five 'Saved reports (older demo)' pages: the first version of the project, restyled to match the new site.

Saved reports are read from outputs/ (verified against the manifest); nothing here changes them."""
from datetime import datetime
from decimal import Decimal
from io import BytesIO

import altair as alt
import pandas as pd
import streamlit as st

from scripts import reports
from scripts.audit import all_passed, audit_batch, display_frame
from scripts.decompte_extractor import extract_decompte
from scripts.workbooks import MAX_FILES, preview_workbook, workbook_bytes
from ui.style import html, page_header, stat

# The saved Excel reports keep their original (French) column names; the site shows them in English.
COLUMNS = {'Decompte': 'Décompte', 'Cumul actuel HT': 'Cumulative HT', 'Cumul precedent HT': 'Previous cumulative HT',
           'Travaux du mois HT': 'Works this month HT', 'Travaux HT': 'Works HT', 'Statut': 'Status',
           'Retenue calculée': 'Retention (computed)', 'Retenue déclarée': 'Retention (stated)',
           'HT net calculé': 'Net HT (computed)', 'HT net déclaré': 'Net HT (stated)',
           'TVA calculée': 'VAT (computed)', 'TVA déclarée': 'VAT (stated)', 'TTC calculé': 'TTC (computed)',
           'TTC déclaré': 'TTC (stated)', 'Écart maximum DH': 'Largest difference DH', 'Categorie': 'Category',
           'Designation D4': 'Item', 'Unite D4': 'Unit', 'Quantite marche D4': 'Contract qty',
           'Precedent D4': 'Previous qty', 'Actuel D4': 'This month qty', 'Cumul D4': 'Cumulative qty',
           'Statut validation': 'Status', 'Review reason': 'Why flagged', 'Manual review note': 'Reviewer note',
           'Declared previous HT': 'Stated previous HT'}
SUBTITLES = {
    'Overview': 'The first version of the project: saved reports for 4 synthetic décomptes (D1–D4).',
    'Financial Audit': 'Continuity between décomptes, and retention / VAT / total (TTC) arithmetic.',
    'Technical Monitoring': 'Quantities on décompte D4 compared with D3 and with the contract quantities.',
    'Document Analysis': 'Upload synthetic Excel décomptes and check their arithmetic in Python.',
    'Report Center': 'Download the saved Excel reports. Each file is checked against its manifest first.',
}


@st.cache_data(show_spinner=False)
def read_table(data, sheet):
    return pd.read_excel(BytesIO(data), sheet_name=sheet)


def _when(stamp):
    try:
        return datetime.fromisoformat(str(stamp)).strftime('%d %b %Y, %H:%M UTC')
    except ValueError:
        return str(stamp)


def report_table(filename, columns, sheet='Sheet1'):
    data, manifest = reports.verified_report(filename)
    frame = read_table(data, sheet)
    if frame.empty or not set(columns).issubset(frame.columns):
        raise ValueError('Report is empty or its required columns are missing.')
    st.caption(f"Saved synthetic report · generated {_when(manifest['generated_at_utc'])} · "
               f"rules {manifest['rule_version']}")
    return frame


def _show(frame, **kwargs):
    """English column names, '—' for blanks, thousands separators on every number column."""
    frame = frame.rename(columns=COLUMNS)
    numbers = {c: st.column_config.NumberColumn(format='localized')
               for c in frame.columns if pd.api.types.is_numeric_dtype(frame[c])}
    st.dataframe(frame.fillna({c: '—' for c in frame.columns if c not in numbers}), hide_index=True,
                 width='stretch', column_config=numbers, **kwargs)


def show_status(statuses, success_message):
    values = list(statuses)
    if all_passed(values):
        st.success(success_message)
    else:
        count = sum(value != 'OK' for value in values)
        st.warning(f'{count} row(s) need review or have a missing status. No overall pass is confirmed.')


def _overview(policy):
    frame = report_table('financial_analysis.xlsx', ['Decompte', 'Cumul actuel HT', 'Travaux du mois HT'])
    frame['Number'] = pd.to_numeric(frame['Decompte'].astype(str).str.extract(r'^D(\d+)$')[0], errors='raise')
    if frame['Number'].isna().any() or frame['Number'].duplicated().any():
        raise ValueError('Invalid or duplicate statement numbers in overview report.')
    frame = frame.sort_values('Number')
    cumulative = Decimal(str(frame['Cumul actuel HT'].iloc[-1]))
    ratio = cumulative * (Decimal('1') + policy.vat_rate) / policy.contract_ttc
    a, b, c = st.columns(3)
    a.markdown(stat(f'{cumulative:,.0f}', 'Cumulative works (DH, before VAT)'), unsafe_allow_html=True)
    b.markdown(stat(f'{policy.contract_ttc:,.0f}', 'Contract value (DH, incl. VAT)'), unsafe_allow_html=True)
    c.markdown(stat(f'{ratio:.0%}', 'Share of the contract billed (incl. VAT)'), unsafe_allow_html=True)
    st.caption('Billed amount grossed up for VAT, before retention. Not physical progress or a payment amount.')
    order = frame['Decompte'].tolist()
    for title, column, kind in (('Cumulative works by décompte', 'Cumul actuel HT', 'line'),
                                ('Works per décompte', 'Travaux du mois HT', 'bar')):
        st.subheader(title)
        chart = alt.Chart(frame).mark_line(point=True) if kind == 'line' else alt.Chart(frame).mark_bar()
        st.altair_chart(chart.encode(
            x=alt.X('Decompte:N', sort=order, title='Décompte'),
            y=alt.Y(f'{column}:Q', axis=alt.Axis(format=',.0f'), title='DH (before VAT)'),
            tooltip=['Decompte', alt.Tooltip(f'{column}:Q', format=',.2f')]), width='stretch')
    _show(frame.drop(columns='Number'))


def _financial_audit():
    continuity = report_table('financial_audit.xlsx', ['Comparison', 'Difference DH', 'Status'])
    st.subheader('Continuity between décomptes')
    st.caption("Each décompte's 'previous cumulative' must equal the cumulative of the one before.")
    _show(continuity)
    show_status(continuity['Status'], 'All saved continuity checks passed.')
    taxes = report_table('verification_retention_tva.xlsx', ['Décompte', 'Statut'])
    st.subheader('Retention, VAT and total (TTC)')
    short = [c for c in ('Décompte', 'Retenue déclarée', 'TVA déclarée', 'TTC déclaré', 'Écart maximum DH', 'Statut')
             if c in taxes.columns]
    _show(taxes[short])
    with st.expander('Show every computed and stated amount'):
        _show(taxes)
    show_status(taxes['Statut'], 'All saved arithmetic checks passed under the demo settings.')


def _technical():
    technical = report_table('audit_technique_valide.xlsx', ['Categorie', 'Statut validation', 'Review reason'],
                             'Controle_D3_D4')
    passed = int((technical['Statut validation'] == 'OK').sum())
    a, b, c = st.columns(3)
    a.markdown(stat(len(technical), 'Work items examined'), unsafe_allow_html=True)
    b.markdown(stat(passed, 'Passed'), unsafe_allow_html=True)
    c.markdown(stat(len(technical) - passed, 'Need review'), unsafe_allow_html=True)
    categories = technical['Categorie'].dropna().unique().tolist()
    selected = st.selectbox('Work category (code)', categories)
    shown = technical[technical['Categorie'] == selected].drop(columns=['Categorie'])
    first = [c for c in ('Statut validation', 'Code', 'Designation D4') if c in shown.columns]
    shown = shown[first + [c for c in shown.columns if c not in first]]
    _show(shown)
    st.caption('Quantity arithmetic and contract-quantity check only (D3 → D4). A flag means "look at this", '
               'not a proven construction error.')


def _document_analysis(policy):
    html('<div class="aic-card"><div class="title">Tip</div><div class="body">The <b>🤖 AI Controller</b> does '
         'this with one click, for Excel, PDF and photos. This older page checks Excel files only.</div></div>')
    st.subheader('One décompte')
    st.caption('Files stay in this session only. Limit: 10 MB per file. Formulas use the values last saved by Excel.')
    uploaded = st.file_uploader('Choose a synthetic Excel décompte', type=['xlsx'], key='decompte_upload')
    if uploaded is not None:
        try:
            data = workbook_bytes(uploaded)
            names, _ = preview_workbook(data)
            selected_sheet = st.selectbox('Worksheet to check', names)
            _, rows = preview_workbook(data, selected_sheet)
            preview = pd.DataFrame(rows).dropna(how='all').dropna(axis=1, how='all')
            with st.expander('Worksheet preview (first 30 rows)'):
                st.dataframe(preview.fillna('').astype(str), hide_index=True, width='stretch')
            result = extract_decompte(data, sheet_name=selected_sheet, policy=policy)
            a, b, c = st.columns(3)
            a.markdown(stat(f"{result['Works HT']:,.2f}", 'Works (DH, before VAT)'), unsafe_allow_html=True)
            b.markdown(stat(f"{result['Retention']:,.2f}", 'Retention (DH)'), unsafe_allow_html=True)
            c.markdown(stat(f"{result['TTC']:,.2f}", 'Total incl. VAT (DH)'), unsafe_allow_html=True)
            if result['Status'] == 'OK':
                st.success('Arithmetic and cumulative identity passed under the demo settings.')
            else:
                st.warning(f"{result['Status']}: {result['Validation issues']}")
            st.dataframe(display_frame([result]), hide_index=True, width='stretch')
            st.caption('A single décompte cannot show continuity with another one — use the section below.')
        except ValueError as error:
            st.error(str(error))
        except Exception:
            st.error('Cannot analyze this workbook. Check its format and supported summary layout.')

    st.subheader('Several décomptes (continuity)')
    st.caption(f'Upload 2–{MAX_FILES} consecutive décomptes from one project (50 MB in total).')
    multi_files = st.file_uploader('Choose several synthetic Excel décomptes', type=['xlsx'],
                                   accept_multiple_files=True, key='multi_decompte_upload')
    if multi_files:
        batch = audit_batch([(file.name, file) for file in multi_files], policy)
        if batch.records:
            st.dataframe(display_frame(batch.records), hide_index=True, width='stretch')
        if batch.comparisons:
            st.caption('Continuity between consecutive décomptes')
            st.dataframe(display_frame(batch.comparisons), hide_index=True, width='stretch')
        a, b, c = st.columns(3)
        a.metric('Files received', batch.requested)
        b.metric('Files read', len(batch.records))
        c.metric('Continuity checks passed', sum(row['Status'] == 'OK' for row in batch.comparisons))
        if batch.status == 'OK':
            st.success('All uploaded statements and all continuity checks passed under the demo settings.')
        else:
            st.warning('Not complete, or something needs review. No overall pass is confirmed.')
            for issue in batch.issues:
                st.write(f'• {issue}')


def _report_center():
    for label, filename in reports.REPORT_NAMES.items():
        try:
            data, _ = reports.verified_report(filename)
            st.download_button(label=f'⬇ {label}', data=data, file_name=filename, key=filename,
                               mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        except ValueError as error:
            st.warning(f'{label}: {error}')


def saved_reports_page(page, policy):
    page_header(f'🗂️ {page}', SUBTITLES[page])
    if page == 'Document Analysis':
        _document_analysis(policy)
        return
    try:
        {'Overview': lambda: _overview(policy), 'Financial Audit': _financial_audit,
         'Technical Monitoring': _technical, 'Report Center': _report_center}[page]()
    except (ValueError, KeyError, OSError, IndexError) as error:
        st.error(f'Demo report unavailable: {error}')
        st.info('To rebuild the saved reports locally: python -m scripts.reports. Document Analysis still works.')
