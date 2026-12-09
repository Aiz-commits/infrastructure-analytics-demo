from decimal import Decimal
import pytest
from scripts.ai_writer import (Texts, allowed_numbers, extract_numbers, findings_json, format_amount,
                               template_texts, unsupported_numbers, write_texts)
from scripts.controller_checks import EXAMPLES_DIR, from_extractor, previous_from_history, run_checks
from scripts.decompte_extractor import extract_decompte
from scripts.policy import load_policy

POLICY = load_policy()


@pytest.fixture(scope='module')
def n5_findings():
    current = from_extractor(extract_decompte(EXAMPLES_DIR / 'DEMO_DP_N5.xlsx'))
    return run_checks(current, previous_from_history(current), POLICY)


def answer(memo_extra='', email_extra=''):
    return ('### MEMO\nAudit memo D5. Continuity D4 → D5 differs by 12,300.00 DH. '
            f'VAT 20% differs by 1 000,00 DH.{memo_extra}\n'
            '### EMAIL\nSubject: Statement D5 — request for justification\n'
            f'Dear Sir or Madam,\n- Continuity: difference 12 300,00 DH requires justification.{email_extra}\n')


class FakeAsk:
    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def __call__(self, prompt, api_key):
        self.prompts.append(prompt)
        return self.replies.pop(0) if self.replies else None


@pytest.mark.parametrize('text,expected', [
    ('12 300,00 DH', [Decimal('12300.00')]),
    ('12 300,00 DH', [Decimal('12300.00')]),
    ('12 300,00 DH', [Decimal('12300.00')]),
    ('12,300.00', [Decimal('12300.00')]),
    ('1.000,00', [Decimal('1000.00')]),
    ('162 000', [Decimal('162000')]),
    ('TVA 20%', [Decimal('20')]),
    ('D4 → D5', [Decimal('4'), Decimal('5')]),
    ('total 2025, then 10.', [Decimal('2025'), Decimal('10')]),
])
def test_extract_numbers(text, expected):
    assert extract_numbers(text) == expected


def test_format_amount():
    assert format_amount(Decimal('12300'), 'en') == '12,300.00'
    assert format_amount(Decimal('12300'), 'fr') == '12 300,00'


def test_guard_accepts_finding_numbers_and_rejects_invented(n5_findings):
    allowed = allowed_numbers(n5_findings, POLICY, number=5)
    assert unsupported_numbers(answer(), allowed, POLICY.tolerance) == []
    assert unsupported_numbers('gap of 99,999.00 DH', allowed, POLICY.tolerance) == [Decimal('99999.00')]


def test_good_text_first_try(n5_findings):
    ask = FakeAsk(answer())
    texts = write_texts(n5_findings, 'en', POLICY, 'k', ask=ask, project='DEMO PROJECT', number=5)
    assert texts.ai_used is True and len(ask.prompts) == 1
    assert texts.email_subject == 'Statement D5 — request for justification'
    assert texts.email_body.startswith('Dear Sir or Madam')


def test_invented_number_triggers_retry_then_template(n5_findings):
    bad = answer(memo_extra=' Total 99,999.00 DH.')
    ask = FakeAsk(bad, bad)
    texts = write_texts(n5_findings, 'en', POLICY, 'k', ask=ask, project='DEMO PROJECT', number=5)
    assert texts.ai_used is False and len(ask.prompts) == 2
    assert texts == template_texts(n5_findings, 'en', POLICY, project='DEMO PROJECT', number=5)


def test_bad_then_good_uses_second(n5_findings):
    ask = FakeAsk('no sections at all', answer())
    texts = write_texts(n5_findings, 'en', POLICY, 'k', ask=ask, project='DEMO PROJECT', number=5)
    assert texts.ai_used is True and len(ask.prompts) == 2


def test_ai_down_uses_template_no_retry(n5_findings):
    ask = FakeAsk()
    texts = write_texts(n5_findings, 'fr', POLICY, 'k', ask=ask, project='DEMO PROJECT', number=5)
    assert texts.ai_used is False and len(ask.prompts) == 1


def test_no_key_never_calls_ai(n5_findings):
    ask = FakeAsk(answer())
    assert write_texts(n5_findings, 'en', POLICY, None, ask=ask).ai_used is False
    assert ask.prompts == []


@pytest.mark.parametrize('language', ['fr', 'en'])
def test_templates_pass_their_own_guard(n5_findings, language):
    texts = template_texts(n5_findings, language, POLICY, project='DEMO PROJECT', number=5)
    allowed = allowed_numbers(n5_findings, POLICY, number=5)
    for part in (texts.memo, texts.email_subject, texts.email_body):
        assert unsupported_numbers(part, allowed, POLICY.tolerance) == []
    assert format_amount(Decimal('12300.00'), language) in texts.memo
    assert format_amount(Decimal('1000.00'), language) in texts.email_body


@pytest.mark.parametrize('language', ['fr', 'en'])
def test_template_never_says_fraud(n5_findings, language):
    texts = template_texts(n5_findings, language, POLICY, project='DEMO PROJECT', number=5)
    text = f'{texts.memo} {texts.email_subject} {texts.email_body}'.lower()
    assert not any(word in text for word in ('fraud', 'fraude', 'error confirmed', 'erreur confirmée'))


def test_french_findings_json_has_french_titles(n5_findings):
    payload = findings_json(n5_findings, project='DEMO PROJECT', number=5, language='fr')
    assert '"title": "TVA 20% du net HT"' in payload
    assert '"title": "Continuité avec le décompte précédent (D4 → D5)"' in payload
    for english in ('Continuity', 'VAT', 'of net HT', 'Retention', 'Statement sequence'):
        assert english not in payload


def test_french_prompt_forbids_severity_jargon(n5_findings):
    ask = FakeAsk(answer())
    write_texts(n5_findings, 'fr', POLICY, 'k', ask=ask, project='DEMO PROJECT', number=5)
    assert 'Continuity' not in ask.prompts[0]
    assert 'Never write the words OK, WARNING, REVIEW or SKIPPED' in ask.prompts[0]


def test_ai_text_with_severity_jargon_falls_back(n5_findings):
    jargon = answer(memo_extra=' Aucun élément WARNING ou SKIPPED.')
    ask = FakeAsk(jargon, jargon)
    texts = write_texts(n5_findings, 'fr', POLICY, 'k', ask=ask, project='DEMO PROJECT', number=5)
    assert texts.ai_used is False and len(ask.prompts) == 2


@pytest.mark.parametrize('language', ['fr', 'en'])
def test_templates_have_no_severity_jargon(n5_findings, language):
    texts = template_texts(n5_findings, language, POLICY, project='DEMO PROJECT', number=5)
    text = f'{texts.memo} {texts.email_subject} {texts.email_body}'
    assert not any(word in text.split() for word in ('WARNING', 'REVIEW', 'SKIPPED'))


def test_prompt_contains_findings_json_only(n5_findings):
    ask = FakeAsk(answer())
    write_texts(n5_findings, 'fr', POLICY, 'k', ask=ask, project='DEMO PROJECT', number=5)
    assert findings_json(n5_findings, project='DEMO PROJECT', number=5, language='fr') in ask.prompts[0]
    assert 'French' in ask.prompts[0]
    assert '163000' not in ask.prompts[0].replace('163000.00', '')  # only JSON strings, no raw cells


def test_texts_dataclass_fields():
    assert Texts('m', 's', 'b', True).ai_used is True


def test_contract_ceiling_has_french_title_and_evidence():
    from scripts.controller_checks import check_contract_ceiling, from_extractor
    from scripts.decompte_extractor import extract_decompte
    from scripts.controller_checks import EXAMPLES_DIR
    from scripts.ai_writer import findings_json
    finding = check_contract_ceiling(from_extractor(extract_decompte(EXAMPLES_DIR / 'DEMO_DP_N5.xlsx')), POLICY)
    text = findings_json([finding], language='fr')
    assert 'Plafond du marché' in text and 'du marché TTC' in text and 'Contract ceiling' not in text


def test_french_evidence_uses_french_number_format():
    from scripts.ai_writer import _evidence
    from scripts.controller_checks import Finding
    finding = Finding('contract_ceiling', 'OK', 't', {}, None, '80.84 % of contract TTC 5,400,000.00; cumulative HT B37')
    assert _evidence(finding, 'fr') == '80,84 % du marché TTC 5 400 000,00; cumul HT B37'
    assert _evidence(finding, 'en') == finding.evidence


# ---- Phase 4: BPU texts ------------------------------------------------------------------------------------
from scripts.ai_writer import _evidence, _label, template_texts as _template  # noqa: E402
from scripts.bpu import NO_LINES, TITLES as BPU_TITLES  # noqa: E402
from scripts.controller_checks import Finding as _Finding  # noqa: E402

BPU_FR = {'bpu_price': 'Prix unitaires conformes au BPU', 'bpu_quantity': 'Quantités dans les limites du marché',
          'bpu_line_amounts': 'Montants des lignes = quantité × prix',
          'bpu_total': 'Total des lignes = travaux du mois'}
PRICE_REVIEW = _Finding('bpu_price', 'REVIEW', BPU_TITLES['bpu_price'], {}, Decimal('900.00'),
                        'DEMO-VR-02 row 11: billed 189.00, BPU 180.00; DEMO-XX-99 row 12: code not in the BPU; '
                        'row 13: code missing')


def test_bpu_titles_in_french():
    for check_id, french in BPU_FR.items():
        assert _label(_Finding(check_id, 'OK', BPU_TITLES[check_id], {}, None, ''), 'fr') == french


def test_bpu_evidence_in_french():
    text = _evidence(PRICE_REVIEW, 'fr')
    assert text == ('DEMO-VR-02 ligne 11 : facturé 189,00, BPU 180,00 ; DEMO-XX-99 ligne 12 : code absent du BPU ; '
                    'ligne 13 : code manquant')
    quantity = _Finding('bpu_quantity', 'REVIEW', '', {}, None, 'DEMO-EP-02 rows 10, 12: cumulative 28 > contract 25')
    assert _evidence(quantity, 'fr') == 'DEMO-EP-02 lignes 10, 12 : cumul 28 > marché 25'


def test_bpu_skip_reasons_in_french():
    skipped = _Finding('bpu_price', 'SKIPPED', f'{BPU_TITLES["bpu_price"]} — skipped, {NO_LINES}', {}, None, NO_LINES)
    assert _label(skipped, 'fr') == ('Prix unitaires conformes au BPU — non vérifié : pas de tableau de lignes '
                                     '(lignes lues uniquement dans les fichiers Excel dans cette démo)')
    other = 'no price list for project OTHER'
    skipped = _Finding('bpu_total', 'SKIPPED', f'{BPU_TITLES["bpu_total"]} — skipped, {other}', {}, None, other)
    assert _label(skipped, 'fr').endswith('non vérifié : pas de bordereau de prix pour le projet OTHER')


def test_template_names_the_bpu_lines():
    for language in ('fr', 'en'):
        texts = _template([PRICE_REVIEW], language, project='DEMO PROJECT', number=5)
        assert 'DEMO-VR-02' in texts.memo and 'DEMO-VR-02' in texts.email_body


# ---- Phase 5: site photo texts -----------------------------------------------------------------------------
from scripts.site_photos import TITLES as SITE_TITLES  # noqa: E402

SITE_FR = {'site_photo_missing': 'Photo de chantier par ligne facturée',
           'site_progress': 'Avancement facturé vs photos de chantier'}
SITE_MISSING = _Finding('site_photo_missing', 'WARNING', SITE_TITLES['site_photo_missing'], {}, None,
                        'no photo for DEMO-GC-01')
SITE_GAP = _Finding('site_progress', 'WARNING', SITE_TITLES['site_progress'], {}, None,
                    'DEMO-EP-02: billed 27 U, photo shows about 20 — check this zone')
SITE_WORDS_IN_EMAIL = ('photo', 'check this zone', 'vérifier sur site')


def test_site_titles_in_french():
    for check_id, french in SITE_FR.items():
        assert _label(_Finding(check_id, 'OK', SITE_TITLES[check_id], {}, None, ''), 'fr') == french


def test_site_evidence_in_french():
    assert _evidence(SITE_MISSING, 'fr') == 'pas de photo pour DEMO-GC-01'
    assert _evidence(SITE_GAP, 'fr') == 'DEMO-EP-02 : facturé 27 U, la photo montre environ 20 — à vérifier sur site'


@pytest.mark.parametrize('language', ['en', 'fr'])
def test_template_memo_lists_site_zones_email_does_not(n5_findings, language):
    texts = _template(n5_findings + [SITE_MISSING, SITE_GAP], language, POLICY, project='DEMO PROJECT', number=5)
    assert 'DEMO-EP-02' in texts.memo and 'DEMO-GC-01' in texts.memo
    email = (texts.email_subject + texts.email_body).lower()
    assert not any(word in email for word in SITE_WORDS_IN_EMAIL)


def test_ai_email_with_site_words_falls_back(n5_findings):
    ask = FakeAsk(answer(email_extra=' Please also send a photo.'), answer(email_extra=' A photo is missing.'))
    texts = write_texts(n5_findings + [SITE_GAP], 'en', POLICY, 'key', ask=ask)
    assert texts.ai_used is False and len(ask.prompts) == 2


def test_ai_email_without_site_words_kept(n5_findings):
    ask = FakeAsk(answer(memo_extra=' Check zone DEMO-EP-02 on site.'))
    texts = write_texts(n5_findings + [SITE_GAP], 'en', POLICY, 'key', ask=ask)
    assert texts.ai_used is True


def test_site_titles_read_as_checks_not_results():
    # The AI copied 'Every billed line has a site photo' as if the check had passed (live, 2026-12-09).
    for title in SITE_TITLES.values():
        assert not title.lower().startswith(('every', 'all')) and 'matches' not in title


def test_site_findings_stay_out_of_the_ai_prompt(n5_findings):
    ask = FakeAsk(answer())
    write_texts(n5_findings + [SITE_GAP, SITE_MISSING], 'en', POLICY, 'key', ask=ask)
    assert 'site_' not in ask.prompts[0] and 'DEMO-GC-01' not in ask.prompts[0]
    assert 'photo' not in ask.prompts[0].lower()


@pytest.mark.parametrize('language', ['en', 'fr'])
def test_python_writes_the_site_zones_into_the_ai_memo(n5_findings, language):
    texts = write_texts(n5_findings + [SITE_GAP, SITE_MISSING], language, POLICY, 'key', ask=FakeAsk(answer()))
    assert texts.ai_used is True
    for finding in (SITE_GAP, SITE_MISSING):
        assert f'- {_evidence(finding, language)}' in texts.memo
    assert 'photo' not in (texts.email_subject + texts.email_body).lower()


def test_ai_memo_must_keep_every_review_amount(n5_findings):
    bare = ('### MEMO\nAudit memo D5. Continuity D4 → D5 differs by 12,300.00 DH.\n'
            '### EMAIL\nSubject: Statement D5\nDear Sir or Madam,\n- Continuity: 12 300,00 DH.\n')
    ask = FakeAsk(bare, bare)
    texts = write_texts(n5_findings, 'en', POLICY, 'key', ask=ask)
    assert texts.ai_used is False and len(ask.prompts) == 2


def test_site_guard_only_when_site_findings(n5_findings):
    texts = write_texts(n5_findings, 'en', POLICY, 'key', ask=FakeAsk(answer(email_extra=' Photo attached.')))
    assert texts.ai_used is True


def test_email_guard_runs_for_any_site_finding(n5_findings):
    skipped = _Finding('site_progress', 'SKIPPED', SITE_TITLES['site_progress'], {}, None, 'no photo could be read')
    ask = FakeAsk(answer(email_extra=' Photo needed.'), answer(email_extra=' Photo needed.'))
    assert write_texts(n5_findings + [skipped], 'en', POLICY, 'key', ask=ask).ai_used is False


def test_email_naming_a_site_only_zone_falls_back(n5_findings):
    ask = FakeAsk(*[answer(memo_extra=' DEMO-GC-01.', email_extra=' Please justify DEMO-GC-01.')] * 2)
    assert write_texts(n5_findings + [SITE_MISSING], 'en', POLICY, 'key', ask=ask).ai_used is False


def test_email_may_name_a_zone_that_is_also_a_review_line(n5_findings):
    site = _Finding('site_progress', 'WARNING', SITE_TITLES['site_progress'], {}, None,
                    'DEMO-VR-02: billed 97 %, photo shows about 60 % — check this zone')
    ask = FakeAsk(answer(memo_extra=' Prices DEMO-VR-02 differ by 900.00 DH.', email_extra=' Line DEMO-VR-02 price.'))
    assert write_texts(n5_findings + [PRICE_REVIEW, site], 'en', POLICY, 'key', ask=ask).ai_used is True
