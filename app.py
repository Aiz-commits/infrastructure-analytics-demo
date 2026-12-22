"""Public synthetic demo. Uploaded workbooks stay in the current session's memory."""
import hashlib
import logging
from datetime import datetime, timezone
import pandas as pd
import streamlit as st
from scripts.ai_reader import read_with_ai
from scripts.ai_writer import Texts, findings_json, write_texts
from scripts.bpu import line_rows
from scripts.controller_checks import (AI_SOURCES, EXAMPLES_DIR, FIELDS, LABELS, SOURCE_AI, SOURCE_EDITED, SOURCE_PDF_TEXT,
                                       SOURCE_VISION, apply_edits, from_extractor, from_workbook, parse_edits,
                                       previous_from_history, review_count, run_checks)
from scripts.controller_review import email_eml, memo_markdown, trail_row
from scripts.decompte_extractor import extract_decompte
from scripts.documents import check_limits, detect_kind
from ui.document_section import (AI_CALL_LIMIT, UNAVAILABLE, NotCached, ai_call_allowed, read_document,
                                 upload_problem)
from scripts.policy import load_policy
from scripts.workbooks import workbook_bytes
from ui.history_section import mark_values_edited, render_public_history, save_decision
from ui.site_section import site_section
from ui.portfolio_section import PORTFOLIO_PAGE, portfolio_section
from ui.home_section import home_section
from ui.lang import choose_language, message, t, table
from ui.nav import CONTROLLER_PAGE, HOME, load_example, navigation, set_source
from ui.style import apply_style, page_header
from ui.saved_pages import saved_reports_page
from ui.controller_tables import findings_frame, full_height, responsive_table, summary_box, values_frame, values_table

st.set_page_config(page_title='AI Controller · public-works payment checks', page_icon='🏗️', layout='wide')
apply_style()
choose_language()
page = navigation()

try:
    policy = load_policy()
except (ValueError, KeyError, OSError) as error:
    st.error(f'Invalid project configuration: {error}')
    st.stop()

with st.sidebar.expander(t('Demo settings (VAT, retention)', 'Réglages de la démo (TVA, retenue)')):
    st.write(t(policy.name))
    base = {'net_after_retention': 'net après retenue'}.get(policy.vat_base, 'travaux HT')
    st.write(t(f'Retention: {policy.retention_rate:.0%}; VAT: {policy.vat_rate:.0%}; '
               f'VAT base: {policy.vat_base.replace("_", " ")}; tolerance: {policy.tolerance} DH; '
               f'rounding: half up to two decimal places. Rule version: {policy.version}.',
               f'Retenue : {policy.retention_rate:.0%} ; TVA : {policy.vat_rate:.0%} ; base de la TVA : {base} ; '
               f'tolérance : {str(policy.tolerance).replace(".", ",")} DH ; arrondi : au centime le plus proche. '
               f'Version des règles : {policy.version}.'))
    st.caption(t('Demo settings only — not legal or tax advice. Negative corrections are not supported.',
                 'Réglages de démo seulement — pas un conseil juridique ou fiscal. Corrections négatives non prises en charge.'))


AI_NOTE = ('AI (Google Gemini) runs only on the built-in synthetic examples. A file you upload is read by Python '
           'only: it is never sent to an AI service and never saved.')
VISION_NOTICE = ('These numbers were typed by the AI from the picture. '
                 'Compare each one with the document before confirming.')
AI_TEXT_FAILED = 'AI text unavailable or failed the number check; template text shown.'
AI_TEXT_FAILED_FR = "Texte de l'IA indisponible ou refusé au contrôle des chiffres ; texte modèle affiché."
AI_NOTE_FR = ("L'IA (Google Gemini) marche seulement sur les exemples fictifs fournis. Un fichier que vous déposez est lu par "
              "Python seulement : il n'est jamais envoyé à une IA et jamais gardé.")
VISION_NOTICE_FR = ("Ces chiffres ont été tapés par l'IA à partir de l'image. "
                    'Comparez chacun avec le document avant de confirmer.')


def gemini_key():
    try:
        return st.secrets.get('GEMINI_API_KEY') or None
    except Exception:  # No secrets file locally or in CI: template mode.
        return None



@st.cache_data(show_spinner=False, max_entries=100)
def cached_ai_read(digest, _data, _key):
    statement = read_with_ai(_data, _key)
    if statement is None:
        raise NotCached()
    return statement


@st.cache_data(show_spinner=False, max_entries=200)
def cached_texts(digest, language, payload, _findings, _key, project, number):
    texts = write_texts(_findings, language, policy, _key, project=project, number=number)
    if not texts.ai_used:
        raise NotCached()
    return texts


def read_values(source, key, allow_ai):
    """-> (statement, problem, read_method)."""
    kind = detect_kind(source['data'])
    check_limits(kind, source['data'])
    if kind != 'xlsx':
        return read_document(source, kind, key, allow_ai)
    statement, problem = read_workbook(source, key, allow_ai)
    return statement, problem, None


def read_workbook(source, key, allow_ai):
    data = source['data']
    workbook_bytes(data)
    try:
        return from_workbook(data, policy=policy), None
    except ValueError:
        pass
    if not allow_ai:
        return None, ('Layout not supported by the fixed reader. In this public demo, AI reading is kept for the '
                      'built-in examples: try ▶ New layout above, or upload a standard-layout décompte.')
    if not key:
        return None, 'Layout not supported by the fixed reader, and AI is offline (template mode). Use a standard-layout décompte.'
    cache_key = (source['digest'], 'read')
    if cache_key in st.session_state.setdefault('ctrl_ai_failed', set()):
        return None, UNAVAILABLE
    if not ai_call_allowed(cache_key):
        return None, f'AI limit reached for this session ({AI_CALL_LIMIT} calls). Use a standard-layout décompte.'
    try:
        with st.spinner(t('Gemini is locating the values…', 'Gemini cherche les valeurs…')):
            return cached_ai_read(source['digest'], data, key), None
    except NotCached:
        st.session_state['ctrl_ai_failed'].add(cache_key)
        return None, UNAVAILABLE


def confirm_values(statement, digest, source=None):
    confirmed = st.session_state.setdefault('ctrl_confirmed', {})
    if digest in confirmed:
        return confirmed[digest]
    st.warning(t('These values were read by AI (or taken from its saved answer for this example). Check them, '
                 'correct them if needed, then click **Confirm values**. No check runs before you confirm.',
                 "Ces valeurs ont été lues par l'IA (ou viennent de sa réponse enregistrée pour cet exemple). Vérifiez-les, "
                 'corrigez si besoin, puis cliquez sur **Confirmer les valeurs**. Aucun contrôle avant votre confirmation.'))
    sources = {v.source for v in statement.values.values()}
    if SOURCE_VISION in sources:
        st.warning(t(VISION_NOTICE, VISION_NOTICE_FR))
        if source is not None and detect_kind(source['data']) in ('jpeg', 'png'):
            try:
                st.image(source['data'], caption=source['name'], width=520)
            except Exception:  # A broken image body must not stop the review: show the file name only.
                st.caption(source['name'])
        else:
            st.caption(t('PDF page sent to AI', "Page du PDF envoyée à l'IA"))
    elif SOURCE_PDF_TEXT in sources:
        st.caption(t('Values marked "PDF text (AI located)" were matched by Gemini; Python read each number from '
                     'the PDF text itself. Uncertain = the line or column header label does not match.',
                     "Les valeurs « texte du PDF (repéré par l'IA) » ont été repérées par Gemini ; Python a lu chaque nombre "
                     'dans le texte du PDF. Incertain = le libellé de la ligne ou de la colonne ne correspond pas.'))
    else:
        st.caption(t('Values marked "found by AI" were located by Gemini; Python read each one from its cell. '
                     'Uncertain = the row or column label does not match.',
                     "Les valeurs « trouvé par l'IA » ont été repérées par Gemini ; Python a lu chacune dans sa cellule. "
                     'Incertain = le libellé de la ligne ou de la colonne ne correspond pas.'))
    frame = values_frame(statement)
    shown = table(frame).set_axis(frame.columns, axis=1)  # Same column names in both languages: edits are read back by name.
    edited = st.data_editor(shown, disabled=['Field', 'Cell', 'Source', 'Uncertain'],
                            column_config={name: t(name) for name in frame.columns},
                            hide_index=True, width='stretch', key=f'ctrl_editor_{digest[:12]}')
    a, b = st.columns(2)
    project = a.text_input(t('Project'), value=statement.project, key=f'ctrl_project_{digest[:12]}')
    number = b.number_input(t('Décompte number (D5 = 5)', 'Numéro du décompte (D5 = 5)'), min_value=0, max_value=10000, step=1,
                            value=statement.number or 0, key=f'ctrl_number_{digest[:12]}')
    if not st.button(t('Confirm values', 'Confirmer les valeurs'), key='ctrl_confirm', type='primary'):
        return None
    edits, bad = parse_edits(dict(zip(FIELDS, edited['Value DH'].tolist())))
    if bad:
        st.error(t('Not a valid amount: ', 'Montant non valide : ') + ', '.join(t(LABELS[f]) for f in bad) +
                 t('. Type digits only, with a dot for decimals (e.g. 900000.00), or leave the cell empty.',
                   '. Tapez seulement des chiffres, avec un point pour les décimales (ex. 900000.00), ou laissez vide.'))
        return None
    confirmed[digest] = apply_edits(statement, edits, project=project.strip(), number=int(number) or None)
    result = confirmed[digest]
    if (any(v.source == SOURCE_EDITED for v in result.values.values())
            or (result.project, result.number) != (statement.project, statement.number)):
        mark_values_edited(digest)
    return result


def previous_values(source, previous_upload):
    if source['example']:
        return previous_from_history(st.session_state['ctrl_statement'])
    if previous_upload is None:
        return None
    try:
        return from_extractor(extract_decompte(workbook_bytes(previous_upload), policy=policy))
    except ValueError as error:
        st.warning(t(f'Previous décompte not used: {error}', f'Décompte précédent non utilisé : {message(error)}'))
        return None


def review_texts(texts, source, statement, tag):
    memo = st.text_area(t('📝 Audit memo', "📝 Note d'audit"), texts.memo, height=280, key=f'ctrl_memo_{tag}')
    subject = st.text_input(t('✉️ Email subject', "✉️ Objet de l'e-mail"), texts.email_subject, key=f'ctrl_subject_{tag}')
    body = st.text_area(t('✉️ Email to contractor', "✉️ E-mail à l'entreprise"), texts.email_body, height=280, key=f'ctrl_body_{tag}')
    st.caption(t('Your decision on this memo and email. Approving records it and lets you download both files — '
                 'nothing is sent or paid.',
                 'Votre décision sur cette note et cet e-mail. Valider garde une trace et permet de télécharger les deux '
                 "fichiers — rien n'est envoyé ni payé."))
    a, b = st.columns(2)
    clicked = 'Approved' if a.button(t('✅ Approve memo & email', "✅ Valider la note et l'e-mail"), key='ctrl_approve', width='stretch') else None
    clicked = 'Rejected' if b.button(t('❌ Reject draft', '❌ Refuser le brouillon'), key='ctrl_reject', width='stretch') else clicked
    decisions = st.session_state.setdefault('ctrl_decisions', {})
    new_click = None
    if clicked:
        now = datetime.now(timezone.utc)
        decisions[tag] = (clicked, Texts(memo, subject, body, texts.ai_used), now)
        new_click = decisions[tag]
        st.session_state.setdefault('ctrl_trail', []).append(trail_row(source['name'], now, texts.ai_used, clicked))
    if tag not in decisions:
        return None, None
    decision, final, now = decisions[tag]
    if decision == 'Rejected':
        st.info(t(f'Rejected by reviewer — {now:%Y-%m-%d %H:%M UTC}. Nothing was sent.',
                  f"Refusé par vous — {now:%d/%m/%Y %H:%M UTC}. Rien n'a été envoyé."))
        return decision, new_click
    st.success(t(f'Approved by reviewer — {now:%Y-%m-%d %H:%M UTC}. Nothing was emailed; download the files below.',
                 f"Validé par vous — {now:%d/%m/%Y %H:%M UTC}. Aucun e-mail n'est parti ; téléchargez les fichiers ci-dessous."))
    stem = f'D{statement.number}' if statement.number else 'decompte'
    c, d = st.columns(2)
    c.download_button(t('⬇ Download memo (.md)', '⬇ Télécharger la note (.md)'), memo_markdown(final, statement.project, statement.number, decision, now),
                      file_name=f'audit_memo_{stem}.md', mime='text/markdown', key='ctrl_dl_memo')
    d.download_button(t('⬇ Download email (.eml)', "⬇ Télécharger l'e-mail (.eml)"), email_eml(final, now), file_name=f'email_{stem}.eml',
                      mime='message/rfc822', key='ctrl_dl_eml')
    return decision, new_click


def controller_page():
    page_header(CONTROLLER_PAGE, t(
        'A décompte (DP) is the monthly payment statement a contractor sends — "D5" is '
        'statement no. 5. Python does every calculation; the AI only reads and drafts text. You decide.',
        "Un décompte (DP) est la demande de paiement que l'entreprise envoie chaque mois — « D5 » est le décompte n° 5. "
        "Python fait tous les calculs ; l'IA lit et rédige seulement. Vous décidez."))
    key = gemini_key()
    if not key:
        st.info(t('AI offline right now: the examples use saved AI answers and the memo uses a template. '
                  'Every check still runs in Python.',
                  "IA hors ligne en ce moment : les exemples utilisent des réponses de l'IA enregistrées et la note suit un "
                  'modèle. Tous les contrôles tournent quand même en Python.'))
    progress = st.empty()
    steps = {'Receive': '⏳', 'Read': '⏳', 'Check': '⏳', 'Explain': '⏳', 'Decide': '⏳'}
    show = lambda: progress.markdown('  '.join(f'**{t("Step", "Étape")} {i} {t(name)}** {mark}' for i, (name, mark) in
                                               enumerate(steps.items(), start=1)))
    if st.button(t('▶ Try example: D5 + site photos', "▶ Essayer l'exemple : D5 + photos de chantier"), key='ctrl_example_site', type='primary'):
        load_example(EXAMPLES_DIR / 'DEMO_DP_N5.xlsx', site=True)
    with st.expander(t('More examples (Excel, new layout, PDF, photo)', "Plus d'exemples (Excel, autre modèle, PDF, photo)")):
        a, b, c, d = st.columns(4)
        for column, (label, name, button_key) in zip((a, b, c, d), (
                ('Excel D5', 'DEMO_DP_N5.xlsx', 'ctrl_example'),
                (t('New layout (uses AI)', "Autre modèle (avec l'IA)"), 'DEMO_DP_N5_NEW_LAYOUT.xlsx', 'ctrl_example_new'),
                ('PDF', 'DEMO_DP_N5.pdf', 'ctrl_example_pdf'), (t('Phone photo', 'Photo de téléphone'), 'DEMO_DP_N5_PHOTO.jpg', 'ctrl_example_photo'))):
            if column.button(f'▶ {label}', key=button_key, width='stretch'):
                set_source(name, (EXAMPLES_DIR / name).read_bytes(), True)
    uploaded = st.file_uploader(t('Or upload your own synthetic Excel décompte (.xlsx, standard layout)',
                                  'Ou déposez votre décompte Excel fictif (.xlsx, modèle standard)'),
                                type=['xlsx'], key='ctrl_upload')
    st.caption(t(AI_NOTE, AI_NOTE_FR))
    with st.expander(t('Options: memo language, previous décompte', 'Options : langue de la note, décompte précédent')):
        language = 'fr' if st.selectbox(t('Memo language', 'Langue de la note'), ['Français', 'English'], key='ctrl_lang') == 'Français' else 'en'
        previous_upload = st.file_uploader(t('Optional: the previous décompte, for continuity and sequence checks',
                                             'Facultatif : le décompte précédent, pour vérifier la continuité et la suite'),
                                           type=['xlsx'], key='ctrl_prev_upload')
    if uploaded is not None:
        data = uploaded.getvalue()
        digest = hashlib.sha256(data).hexdigest()
        problem = upload_problem(data)
        if problem:
            st.error(message(problem))
            show()
            return
        if st.session_state.get('ctrl_upload_digest') != digest:
            st.session_state['ctrl_upload_digest'] = digest
            set_source(uploaded.name, data, False)
    source = st.session_state.get('ctrl_source')
    if source is None:
        show()
        return
    steps['Receive'] = '✅'
    allow_ai = bool(source['example'])  # Public demo: no visitor file ever goes to the AI.
    st.caption(t('File: ', 'Fichier : ') + source['name']
               + ('' if allow_ai else t(' • read by Python only (no AI)', ' • lu par Python seulement (sans IA)')))
    summary = st.container()  # Filled once the checks have run: the answer sits above the detailed tables.
    try:
        statement, problem, read_method = read_values(source, key, allow_ai)
    except ValueError as error:
        statement, problem, read_method = None, str(error), None
    if statement is None:
        steps['Read'] = '⚠️'
        show()
        st.warning(message(problem))
        return
    if any(v.source in AI_SOURCES for v in statement.values.values()):
        statement = confirm_values(statement, source['digest'], source)
        if statement is None:
            show()
            return
    steps['Read'] = '✅'
    st.session_state['ctrl_statement'] = statement
    st.subheader(t('Values read', 'Valeurs lues'))
    values_table(statement)
    site_findings, photos_key = site_section(statement, source, key, allow_ai, policy)
    findings = run_checks(statement, previous_values(source, previous_upload), policy) + site_findings
    review_tag = f'{source["digest"][:12]}{photos_key[:8]}_{language}'
    # First time the checks were shown for this file and language: start of 'time to decision' (Phase 2.5).
    opened_at = st.session_state.setdefault('ctrl_opened', {}).setdefault(
        review_tag, datetime.now(timezone.utc))
    steps['Check'] = '⚠️' if review_count(findings) else '✅'
    with summary:
        summary_box(findings)
    st.subheader(t('Checks', 'Contrôles'))
    responsive_table(findings_frame(findings), 'checks', ['Status', 'Check'], 'Status', height=full_height(len(findings)))
    lines = line_rows(statement, policy)
    if lines:
        st.subheader(t('Lines vs price list (BPU)', 'Lignes et bordereau des prix (BPU)'))
        line_table = pd.DataFrame(lines)
        if 'Status' in line_table:
            line_table = line_table[['Status'] + [c for c in line_table.columns if c != 'Status']]
        responsive_table(line_table, 'bpu', ['Status', 'Code'], 'Status', height=full_height(len(line_table)),
                         column_config={'Status': st.column_config.TextColumn(width='medium')})
    texts, cache_key = None, (source['digest'] + photos_key, language)
    if key and allow_ai:
        failed = st.session_state.setdefault('ctrl_ai_failed', set())
        if cache_key in failed:
            st.caption(t(AI_TEXT_FAILED, AI_TEXT_FAILED_FR))
        elif ai_call_allowed(cache_key):
            payload = findings_json(findings, statement.project, statement.number)
            try:
                with st.spinner(t('Gemini is drafting the memo and email…', "Gemini rédige la note et l'e-mail…")):
                    texts = cached_texts(source['digest'] + photos_key, language, payload, findings, key,
                                         statement.project, statement.number)
            except NotCached:
                failed.add(cache_key)
                st.caption(t(AI_TEXT_FAILED, AI_TEXT_FAILED_FR))
        else:
            st.caption(t(f'AI limit reached for this session ({AI_CALL_LIMIT} calls); template text shown.',
                         f"Limite de l'IA atteinte pour cette session ({AI_CALL_LIMIT} appels) ; texte modèle affiché."))
    if texts is None:
        texts = write_texts(findings, language, policy, None, project=statement.project, number=statement.number)
    steps['Explain'] = '✅'
    st.caption(t('Drafted by AI (number-checked)', "Rédigé par l'IA (chiffres vérifiés)") if texts.ai_used
               else t('Template text (no AI)', 'Texte modèle (sans IA)'))
    decision, new_click = review_texts(texts, source, statement, review_tag)
    if new_click:
        clicked, final, decided_at = new_click
        ai_read = any(v.source in (SOURCE_AI, SOURCE_EDITED) for v in statement.values.values())
        read_method = read_method or ('found by AI' if ai_read else 'fixed layout')
        save_decision(source=source, statement=statement, findings=findings, app_texts=texts, final_texts=final,
                      decision=clicked, decided_at=decided_at, opened_at=opened_at, language=language,
                      read_method=read_method, rule_version=policy.version)
    steps['Decide'] = {'Approved': '✅', 'Rejected': '❌'}.get(decision, '👉')
    show()
    trail = st.session_state.get('ctrl_trail', [])
    if trail:
        st.subheader(t('Audit trail (this session)', 'Historique de la session'))
        st.dataframe(table(pd.DataFrame(trail)), hide_index=True, width='stretch')


if page == HOME:
    home_section()
elif page == CONTROLLER_PAGE:
    try:
        controller_page()
    except Exception:
        logging.exception('AI Controller page failed')
        st.error(t('Cannot analyze this file. Check its format, or try one of the examples above.',
                   "Impossible d'analyser ce fichier. Vérifiez son format, ou essayez un exemple ci-dessus."))
    try:
        render_public_history()
    except Exception:
        st.info(t('Public history is temporarily unavailable.'))
elif page == PORTFOLIO_PAGE:
    portfolio_section()
else:
    saved_reports_page(page, policy)
