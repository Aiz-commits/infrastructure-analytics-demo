"""Streamlit side of Phase 5 (billed vs built): the one-click example photos, own uploads, AI readings, the table.

Returns extra findings for app.py. With no photos it returns nothing, so the page behaves exactly as before."""
import hashlib

import pandas as pd
import streamlit as st

from scripts.bpu import default_bpu, line_rows
from scripts.controller_checks import EXAMPLES_DIR
from scripts.site_photos import (billed_codes, check_site, example_photos, read_photo, saved_observation, site_rows,
                                 validate_photos)
from ui.controller_tables import responsive_table
from ui.lang import message, t
from ui.document_section import AI_CALL_LIMIT, NotCached, ai_call_allowed

EXAMPLE_DIGEST = hashlib.sha256((EXAMPLES_DIR / 'DEMO_DP_N5.xlsx').read_bytes()).hexdigest()
CAPTION = 'Rough AI reading — a hint where to look, not proof. Never sent to the contractor.'


@st.cache_data(show_spinner=False, max_entries=100)
def cached_photo_read(digest, code, _photo, _item, _key):
    observation = read_photo(_photo, _item, _key)
    if observation is None:
        raise NotCached()
    return observation


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def photo_set_digest(photos):
    return hashlib.sha256('|'.join(sorted(f'{p.name}:{_digest(p.data)}' for p in photos)).encode()).hexdigest()


def _live_reading(photo, item, key):
    """One Gemini call per new photo; always leaves one call of the session limit for the memo."""
    request = ('site', _digest(photo.data), photo.code)
    failed = st.session_state.setdefault('ctrl_ai_failed', set())
    seen = request in st.session_state.get('ctrl_ai_seen', set())
    if request in failed:
        return None, 'failed'
    if not seen and st.session_state.get('ctrl_ai_calls', 0) >= AI_CALL_LIMIT - 1:
        return None, 'limit'
    if not ai_call_allowed(request):
        return None, 'limit'
    try:
        return cached_photo_read(request[1], photo.code, photo, item, key), None
    except NotCached:
        failed.add(request)
        return None, 'failed'


def _photos(source):
    if st.session_state.get('ctrl_site_example') and source['digest'] == EXAMPLE_DIGEST:
        st.caption(t('Want to try your own photos? Open **More examples → Excel D5** (or upload your own Excel '
                     'décompte), then add photos named by price-list code, like `DEMO-EP-02_north.jpg`.',
                     "Vous voulez essayer vos photos ? Ouvrez **Plus d'exemples → Excel D5** (ou déposez votre décompte "
                     'Excel), puis ajoutez des photos nommées avec le code du bordereau, comme `DEMO-EP-02_nord.jpg`.'))
        return example_photos(), True
    uploads = st.file_uploader(t('Add site photos, named like DEMO-EP-02_north.jpg (max 12, 5 MB each)',
                                 'Ajoutez des photos de chantier, nommées comme DEMO-EP-02_nord.jpg (12 max, 5 Mo chacune)'),
                               type=['jpg', 'jpeg', 'png'], accept_multiple_files=True, key='ctrl_site_upload') or []
    photos, problems = validate_photos([(u.name, u.getvalue()) for u in uploads])
    for problem in problems:
        st.warning(message(problem))
    return photos, False


def site_section(statement, source, key, allow_ai, policy):
    """-> (site findings, photo-set digest); ([], '') when there is no BPU line table or no photo."""
    if not line_rows(statement, policy):
        return [], ''
    st.subheader(t('📷 Site photos (optional)', '📷 Photos de chantier (facultatif)'))
    photos, example = _photos(source)
    if not photos:
        return [], ''
    items = default_bpu()
    billed = billed_codes(statement, items)
    observations, reasons = {}, set()
    for photo in photos:
        item = items.get(photo.code)
        if example and item:
            observations[photo.name] = saved_observation(photo.name, item.unit)
        elif photo.code in billed and key and allow_ai:
            observations[photo.name], reason = _live_reading(photo, item, key)
            reasons.add(reason)
        else:
            observations[photo.name] = None
            reasons.add('offline' if photo.code in billed else None)
    responsive_table(pd.DataFrame(site_rows(statement, photos, observations, items)), 'site', ['Status', 'Code'], 'Status',
                     column_config={'Status': st.column_config.TextColumn(width='medium')})
    st.caption(t(CAPTION, "Lecture approximative par l'IA — une piste pour savoir où regarder, pas une preuve. Jamais "
                          "envoyée à l'entreprise.")
               + (t(' Saved example readings (no AI call).', " Lectures d'exemple enregistrées (sans appel à l'IA).")
                  if example else ''))
    if 'limit' in reasons:
        st.caption(t(f'AI limit reached for this session ({AI_CALL_LIMIT} calls); some photos were not read.',
                     f"Limite de l'IA atteinte pour cette session ({AI_CALL_LIMIT} appels) ; des photos n'ont pas été lues."))
    if 'offline' in reasons:
        st.caption(t('Your photos were not read: in this public demo, AI reads only the example photos.',
                     "Vos photos n'ont pas été lues : dans cette démo publique, l'IA lit seulement les photos d'exemple."))
    findings = check_site(statement, photos, observations, items)
    # The review key follows the readings too, so a memo never stays stale when readings change.
    state = photo_set_digest(photos) + repr([(f.id, f.severity, f.evidence) for f in findings])
    return findings, hashlib.sha256(state.encode()).hexdigest()
