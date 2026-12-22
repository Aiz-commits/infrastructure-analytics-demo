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
from ui.lang import message, num, t, table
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
        return datetime.fromisoformat(str(stamp)).strftime(t('%d %b %Y, %H:%M UTC', '%d/%m/%Y, %H:%M UTC'))
    except ValueError:
        return str(stamp)


def report_table(filename, columns, sheet='Sheet1'):
    data, manifest = reports.verified_report(filename)
    frame = read_table(data, sheet)
    if frame.empty or not set(columns).issubset(frame.columns):
        raise ValueError('Report is empty or its required columns are missing.')
    when, rules = _when(manifest['generated_at_utc']), manifest['rule_version']
    st.caption(t(f'Saved synthetic report · generated {when} · rules {rules}',
                 f'Rapport fictif enregistré · créé le {when} · règles {rules}'))
    return frame


def _show(frame, **kwargs):
    """English column names, '—' for blanks, thousands separators on every number column."""
    frame = table(frame.rename(columns=COLUMNS))
    numbers = {c: st.column_config.NumberColumn(format='localized')
               for c in frame.columns
               if pd.api.types.is_numeric_dtype(frame[c]) and not pd.api.types.is_bool_dtype(frame[c])}
    frame = frame.astype({c: str for c in frame.columns if pd.api.types.is_datetime64_any_dtype(frame[c])})
    st.dataframe(frame.fillna({c: '—' for c in frame.columns if c not in numbers}), hide_index=True,
                 width='stretch', column_config=numbers, **kwargs)


def show_status(statuses, success_message):
    values = list(statuses)
    if all_passed(values):
        st.success(success_message)
    else:
        count = sum(value != 'OK' for value in values)
        st.warning(t(f'{count} row(s) need review or have a missing status. No overall pass is confirmed.',
                     f'{count} ligne(s) à revoir ou sans statut. Rien ne confirme que tout est bon.'))


def _overview(policy):
    frame = report_table('financial_analysis.xlsx', ['Decompte', 'Cumul actuel HT', 'Travaux du mois HT'])
    frame['Number'] = pd.to_numeric(frame['Decompte'].astype(str).str.extract(r'^D(\d+)$')[0], errors='raise')
    if frame['Number'].isna().any() or frame['Number'].duplicated().any():
        raise ValueError('Invalid or duplicate statement numbers in overview report.')
    frame = frame.sort_values('Number')
    cumulative = Decimal(str(frame['Cumul actuel HT'].iloc[-1]))
    ratio = cumulative * (Decimal('1') + policy.vat_rate) / policy.contract_ttc
    a, b, c = st.columns(3)
    a.markdown(stat(num(f'{cumulative:,.0f}'), t('Cumulative works (DH, before VAT)', 'Travaux cumulés (DH, HT)')), unsafe_allow_html=True)
    b.markdown(stat(num(f'{policy.contract_ttc:,.0f}'), t('Contract value (DH, incl. VAT)', 'Montant du marché (DH, TTC)')), unsafe_allow_html=True)
    c.markdown(stat(f'{ratio:.0%}', t('Share of the contract billed (incl. VAT)', 'Part du marché facturée (TTC)')), unsafe_allow_html=True)
    st.caption(t('Billed amount grossed up for VAT, before retention. Not physical progress or a payment amount.',
                 "Montant facturé avec la TVA, avant retenue. Ce n'est ni l'avancement réel ni un montant à payer."))
    order = frame['Decompte'].tolist()
    for title, column, kind in ((t('Cumulative works by décompte', 'Travaux cumulés par décompte'), 'Cumul actuel HT', 'line'),
                                (t('Works per décompte', 'Travaux par décompte'), 'Travaux du mois HT', 'bar')):
        st.subheader(title)
        chart = alt.Chart(frame).mark_line(point=True) if kind == 'line' else alt.Chart(frame).mark_bar()
        st.altair_chart(chart.encode(
            x=alt.X('Decompte:N', sort=order, title='Décompte'),
            y=alt.Y(f'{column}:Q', axis=alt.Axis(format=',.0f'), title=t('DH (before VAT)', 'DH (HT)')),
            tooltip=['Decompte', alt.Tooltip(f'{column}:Q', format=',.2f')]), width='stretch')
    _show(frame.drop(columns='Number'))


def _financial_audit():
    continuity = report_table('financial_audit.xlsx', ['Comparison', 'Difference DH', 'Status'])
    st.subheader(t('Continuity between décomptes', 'Continuité entre décomptes'))
    st.caption(t("Each décompte's 'previous cumulative' must equal the cumulative of the one before.",
                 'Le « cumul précédent » de chaque décompte doit être égal au cumul de celui d\'avant.'))
    _show(continuity)
    show_status(continuity['Status'], t('All saved continuity checks passed.', 'Tous les contrôles de continuité enregistrés sont bons.'))
    taxes = report_table('verification_retention_tva.xlsx', ['Décompte', 'Statut'])
    st.subheader(t('Retention, VAT and total (TTC)', 'Retenue, TVA et total (TTC)'))
    short = [c for c in ('Décompte', 'Retenue déclarée', 'TVA déclarée', 'TTC déclaré', 'Écart maximum DH', 'Statut')
             if c in taxes.columns]
    _show(taxes[short])
    with st.expander(t('Show every computed and stated amount', 'Voir tous les montants calculés et déclarés')):
        _show(taxes)
    show_status(taxes['Statut'], t('All saved arithmetic checks passed under the demo settings.',
                                        'Tous les calculs enregistrés sont bons avec les réglages de la démo.'))


def _technical():
    technical = report_table('audit_technique_valide.xlsx', ['Categorie', 'Statut validation', 'Review reason'],
                             'Controle_D3_D4')
    passed = int((technical['Statut validation'] == 'OK').sum())
    a, b, c = st.columns(3)
    a.markdown(stat(len(technical), t('Work items examined', 'Ouvrages vérifiés')), unsafe_allow_html=True)
    b.markdown(stat(passed, t('Passed', 'Bons')), unsafe_allow_html=True)
    c.markdown(stat(len(technical) - passed, t('Need review', 'À revoir')), unsafe_allow_html=True)
    categories = technical['Categorie'].dropna().unique().tolist()
    selected = st.selectbox(t('Work category (code)', 'Catégorie de travaux (code)'), categories)
    shown = technical[technical['Categorie'] == selected].drop(columns=['Categorie'])
    first = [c for c in ('Statut validation', 'Code', 'Designation D4') if c in shown.columns]
    shown = shown[first + [c for c in shown.columns if c not in first]]
    _show(shown)
    st.caption(t('Quantity arithmetic and contract-quantity check only (D3 → D4). A flag means "look at this", '
                 'not a proven construction error.',
                 'Calcul des quantités et comparaison avec le marché seulement (D3 → D4). Un signalement veut dire '
                 '« à regarder », pas une erreur de chantier prouvée.'))


def _document_analysis(policy):
    html(t('<div class="aic-card"><div class="title">Tip</div><div class="body">The <b>🤖 AI Controller</b> does '
           'this with one click, for Excel, PDF and photos. This older page checks Excel files only.</div></div>',
           '<div class="aic-card"><div class="title">Astuce</div><div class="body">Le <b>🤖 AI Controller</b> fait '
           'cela en un clic, pour Excel, PDF et photos. Cette ancienne page vérifie seulement les fichiers Excel.</div></div>'))
    st.subheader(t('One décompte', 'Un décompte'))
    st.caption(t('Files stay in this session only. Limit: 10 MB per file. Formulas use the values last saved by Excel.',
                 'Les fichiers restent dans cette session. Limite : 10 Mo par fichier. Pour les formules, on lit la '
                 'dernière valeur enregistrée par Excel.'))
    uploaded = st.file_uploader(t('Choose a synthetic Excel décompte', 'Choisissez un décompte Excel fictif'), type=['xlsx'], key='decompte_upload')
    if uploaded is not None:
        try:
            data = workbook_bytes(uploaded)
            names, _ = preview_workbook(data)
            selected_sheet = st.selectbox(t('Worksheet to check', 'Feuille à vérifier'), names)
            _, rows = preview_workbook(data, selected_sheet)
            preview = pd.DataFrame(rows).dropna(how='all').dropna(axis=1, how='all')
            with st.expander(t('Worksheet preview (first 30 rows)', 'Aperçu de la feuille (30 premières lignes)')):
                st.dataframe(preview.fillna('').astype(str), hide_index=True, width='stretch')
            result = extract_decompte(data, sheet_name=selected_sheet, policy=policy)
            a, b, c = st.columns(3)
            a.markdown(stat(num(f"{result['Works HT']:,.2f}"), t('Works (DH, before VAT)', 'Travaux (DH, HT)')), unsafe_allow_html=True)
            b.markdown(stat(num(f"{result['Retention']:,.2f}"), t('Retention (DH)', 'Retenue (DH)')), unsafe_allow_html=True)
            c.markdown(stat(num(f"{result['TTC']:,.2f}"), t('Total incl. VAT (DH)', 'Total TTC (DH)')), unsafe_allow_html=True)
            if result['Status'] == 'OK':
                st.success(t('Arithmetic and cumulative identity passed under the demo settings.',
                             'Les calculs et le cumul sont bons avec les réglages de la démo.'))
            else:
                st.warning(f"{t(result['Status'])}: {message(result['Validation issues'])}")
            st.dataframe(table(display_frame([result])), hide_index=True, width='stretch')
            st.caption(t('A single décompte cannot show continuity with another one — use the section below.',
                         'Un seul décompte ne montre pas la continuité avec un autre — utilisez la partie en dessous.'))
        except ValueError as error:
            st.error(message(error))
        except Exception:
            st.error(t('Cannot analyze this workbook. Check its format and supported summary layout.',
                       "Impossible d'analyser ce fichier. Vérifiez son format et son modèle."))

    st.subheader(t('Several décomptes (continuity)', 'Plusieurs décomptes (continuité)'))
    st.caption(t(f'Upload 2–{MAX_FILES} consecutive décomptes from one project (50 MB in total).',
                 f'Déposez 2 à {MAX_FILES} décomptes qui se suivent, du même projet (50 Mo au total).'))
    multi_files = st.file_uploader(t('Choose several synthetic Excel décomptes', 'Choisissez plusieurs décomptes Excel fictifs'), type=['xlsx'],
                                   accept_multiple_files=True, key='multi_decompte_upload')
    if multi_files:
        batch = audit_batch([(file.name, file) for file in multi_files], policy)
        if batch.records:
            st.dataframe(table(display_frame(batch.records)), hide_index=True, width='stretch')
        if batch.comparisons:
            st.caption(t('Continuity between consecutive décomptes', 'Continuité entre décomptes qui se suivent'))
            st.dataframe(table(display_frame(batch.comparisons)), hide_index=True, width='stretch')
        a, b, c = st.columns(3)
        a.metric(t('Files received', 'Fichiers reçus'), batch.requested)
        b.metric(t('Files read', 'Fichiers lus'), len(batch.records))
        c.metric(t('Continuity checks passed', 'Contrôles de continuité bons'), sum(row['Status'] == 'OK' for row in batch.comparisons))
        if batch.status == 'OK':
            st.success(t('All uploaded statements and all continuity checks passed under the demo settings.',
                         'Tous vos décomptes et tous les contrôles de continuité sont bons avec les réglages de la démo.'))
        else:
            st.warning(t('Not complete, or something needs review. No overall pass is confirmed.',
                         'Incomplet, ou quelque chose est à revoir. Rien ne confirme que tout est bon.'))
            for issue in batch.issues:
                st.write(f'• {message(issue)}')


def _report_center():
    for label, filename in reports.REPORT_NAMES.items():
        try:
            data, _ = reports.verified_report(filename)
            st.download_button(label=f'⬇ {t(label)}', data=data, file_name=filename, key=filename,
                               mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        except ValueError as error:
            st.warning(f'{t(label)}: {message(error)}')


def saved_reports_page(page, policy):
    page_header(f'🗂️ {t(page)}', t(SUBTITLES[page]))
    if page == 'Document Analysis':
        _document_analysis(policy)
        return
    try:
        {'Overview': lambda: _overview(policy), 'Financial Audit': _financial_audit,
         'Technical Monitoring': _technical, 'Report Center': _report_center}[page]()
    except (ValueError, KeyError, OSError, IndexError) as error:
        st.error(t(f'Demo report unavailable: {error}', f'Rapport indisponible : {message(error)}'))
        st.info(t('To rebuild the saved reports locally: python -m scripts.reports. Document Analysis still works.',
                  "Pour recréer les rapports sur votre PC : python -m scripts.reports. L'analyse de documents marche toujours."))
