import json
from unittest.mock import patch
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from scripts.policy import ROOT
from tests.test_app import upload

PAGE = '🤖 AI Controller'
CELLS = {'works': 'H10', 'previous': 'H11', 'cumulative': 'H12', 'retention': 'H13',
         'net': 'H14', 'vat': 'H15', 'ttc': 'H16', 'project': 'B3', 'number': 'B4'}


@pytest.fixture(autouse=True)
def clear_cache():
    st.cache_data.clear()


def open_page(single=None, secret=None):
    def uploader(*args, **kwargs):
        return single if kwargs.get('key') == 'ctrl_upload' else None
    with patch('streamlit.file_uploader', side_effect=uploader):
        app = AppTest.from_file(str(ROOT / 'app.py'))
        if secret:
            app.secrets['GEMINI_API_KEY'] = secret
        app.run(timeout=30)
        app.sidebar.radio[0].set_value(PAGE).run(timeout=30)
    return app


def click(app, key, single=None):
    def uploader(*args, **kwargs):
        return single if kwargs.get('key') == 'ctrl_upload' else None
    with patch('streamlit.file_uploader', side_effect=uploader):
        return app.button(key=key).click().run(timeout=30)


def all_text(app):
    parts = []
    for kind in ('markdown', 'info', 'warning', 'error', 'success', 'caption', 'header', 'subheader'):
        parts += [str(element.value) for element in getattr(app, kind)]
    parts += [element.value.to_string() for element in app.dataframe]
    return '\n'.join(parts)


def test_try_example_template_mode():
    app = click(open_page(), 'ctrl_example')
    assert not app.exception
    text = all_text(app)
    assert 'AI offline right now' in text
    assert text.count('REVIEW') >= 2
    assert '12,300.00' in text or '12 300,00' in text
    assert any('demande de justification' in area.value or 'request for justification' in area.value
               for area in app.text_input) or app.text_area


def test_new_layout_without_ai_explains_why():
    app = click(open_page(), 'ctrl_example_new')
    assert not app.exception
    assert 'AI is offline' in all_text(app)


def test_approve_adds_trail_row():
    app = click(click(open_page(), 'ctrl_example'), 'ctrl_approve')
    assert not app.exception
    assert 'Approved' in all_text(app)
    assert 'Approved by reviewer' in all_text(app)


def test_fake_ai_reader_needs_confirm():
    def fake_generate(prompt, api_key, config, client_factory):
        return json.dumps(CELLS) if 'locate values' in prompt else None
    with patch('scripts.llm._generate', side_effect=fake_generate):
        app = click(open_page(secret='test-key'), 'ctrl_example_new')
        assert not app.exception
        assert app.button(key='ctrl_confirm') is not None
        assert 'REVIEW' not in all_text(app)
        assert 'found by AI' in all_text(app)
        app = click(app, 'ctrl_confirm')
    assert not app.exception
    assert all_text(app).count('REVIEW') >= 2


def test_failed_ai_text_is_not_retried_on_every_rerun():
    calls = []

    def invented_numbers(prompt, api_key, config, client_factory):
        calls.append(prompt)
        return '### MEMO\nGap 99,999.00 DH.\n### EMAIL\nSubject: x\nBody 99,999.00 DH.'
    with patch('scripts.llm._generate', side_effect=invented_numbers):
        app = click(open_page(secret='test-key'), 'ctrl_example')
        after_click = len(calls)
        for _ in range(3):
            app.run(timeout=30)
    assert after_click == 2  # one try + one retry, then template
    assert len(calls) == after_click
    assert not app.exception


def test_upload_too_big_is_rejected():
    app = open_page(single=upload('DP_N5.xlsx', b'0' * (2 * 1024 * 1024 + 1)))
    assert not app.exception
    assert any('2 MB' in message.value for message in app.error)


def test_unexpected_error_shows_message():
    with patch('scripts.controller_checks.run_checks', side_effect=RuntimeError('boom')):
        app = click(open_page(), 'ctrl_example')
    assert not app.exception
    assert any('Cannot analyze this file' in message.value for message in app.error)
    assert 'boom' not in all_text(app)


PDF_BYTES = (ROOT / 'controller_examples' / 'DEMO_DP_N5.pdf').read_bytes()
PHOTO_BYTES = (ROOT / 'controller_examples' / 'DEMO_DP_N5_PHOTO.jpg').read_bytes()
PHOTO_ANSWER = (ROOT / 'controller_examples' / 'DEMO_DP_N5_PHOTO.jpg.answer.json').read_text(encoding='utf-8')
BADGE = 'Saved AI answer for this example (AI offline right now)'


def confirm_then_check(app):
    assert not app.exception
    assert app.button(key='ctrl_confirm') is not None
    assert 'REVIEW' not in all_text(app)
    app = click(app, 'ctrl_confirm')
    assert not app.exception
    text = all_text(app)
    assert text.count('REVIEW') >= 2
    assert '12,300.00' in text or '12 300,00' in text
    return app


def test_pdf_example_offline_uses_saved_answer():
    app = click(open_page(), 'ctrl_example_pdf')
    assert BADGE in all_text(app)
    assert 'PDF text (AI located)' in all_text(app)
    confirm_then_check(app)


def test_photo_example_offline_uses_saved_answer():
    app = click(open_page(), 'ctrl_example_photo')
    text = all_text(app)
    assert BADGE in text
    assert 'These numbers were typed by the AI from the picture' in text
    assert len(app.get('image')) >= 1
    confirm_then_check(app)


def test_photo_example_live():
    def fake_generate(contents, api_key, config, client_factory):
        return PHOTO_ANSWER if isinstance(contents, list) else None
    with patch('scripts.llm._generate', side_effect=fake_generate):
        app = click(open_page(secret='test-key'), 'ctrl_example_photo')
        text = all_text(app)
        assert BADGE not in text
        assert 'read by AI from image' in text
        confirm_then_check(app)


def test_own_pdf_is_never_sent_to_ai():
    def fake_generate(*args, **kwargs):
        raise AssertionError('a visitor file reached the AI')
    with patch('scripts.llm._generate', side_effect=fake_generate):
        app = open_page(single=upload('x.pdf', PDF_BYTES), secret='test-key')
    assert not app.exception
    assert 'PDF and photo reading (AI) runs only on the built-in examples' in all_text(app)


def test_own_photo_is_never_sent_to_ai():
    def fake_generate(*args, **kwargs):
        raise AssertionError('a visitor file reached the AI')
    with patch('scripts.llm._generate', side_effect=fake_generate):
        app = open_page(single=upload('x.jpg', PHOTO_BYTES), secret='test-key')
    assert not app.exception
    assert 'runs only on the built-in examples' in all_text(app)


def test_upload_notice_says_python_only():
    app = open_page()
    assert 'never sent to an AI service' in all_text(app)
    assert not app.checkbox


def test_own_odd_layout_is_never_sent_to_ai():
    data = (ROOT / 'controller_examples' / 'DEMO_DP_N5_NEW_LAYOUT.xlsx').read_bytes()

    def fake_generate(*args, **kwargs):
        raise AssertionError('a visitor file reached the AI')
    with patch('scripts.llm._generate', side_effect=fake_generate):
        app = open_page(single=upload('mine.xlsx', data), secret='test-key')
    assert not app.exception
    assert 'AI reading is kept for the built-in examples' in all_text(app)


def test_not_a_pdf_upload():
    app = open_page(single=upload('x.pdf', b'hello'))
    assert not app.exception
    assert 'Unsupported file' in all_text(app)


def test_upload_with_lines_shows_line_table():
    from tests.test_bpu_lines import ROW, workbook_data
    app = open_page(single=upload('DEMO_DP_N5.xlsx', workbook_data({10: ROW})))
    assert not app.exception
    assert any('BPU price' in frame.value.columns for frame in app.dataframe)
    assert 'Lines vs price list (BPU)' in all_text(app)


# ---- Phase 5: site photos ----------------------------------------------------------------------------------
def email_body(app):
    return [a.value for a in app.text_area if a.key.startswith('ctrl_body_')][0]


def memo_text(app):
    return [a.value for a in app.text_area if a.key.startswith('ctrl_memo_')][0]


def test_d5_with_site_photos_one_click():
    app = click(open_page(), 'ctrl_example_site')
    assert not app.exception
    text = all_text(app)
    assert 'check this zone' in text and 'DEMO-GC-01' in text and 'not proof' in text
    assert 'DEMO-EP-02' in memo_text(app) and 'DEMO-GC-01' in memo_text(app)
    assert 'photo' not in email_body(app).lower()


def test_site_example_explains_how_to_add_own_photos():
    app = click(open_page(), 'ctrl_example_site')
    text = all_text(app)
    assert 'Want to try your own photos?' in text and 'More examples' in text and '_north.jpg' in text


def test_plain_d5_example_has_no_site_findings():
    app = click(open_page(), 'ctrl_example')
    assert not app.exception
    text = all_text(app)
    assert 'check this zone' not in text and 'Site photo for each billed line' not in text


def test_switching_example_clears_site_photos():
    app = click(click(open_page(), 'ctrl_example_site'), 'ctrl_example')
    assert not app.exception
    assert 'check this zone' not in all_text(app)


def test_site_example_never_on_other_workbook():
    from tests.test_bpu_lines import ROW, workbook_data
    app = click(open_page(), 'ctrl_example_site')
    other = upload('OTHER.xlsx', workbook_data({10: ROW}))

    def uploader(*args, **kwargs):
        return other if kwargs.get('key') == 'ctrl_upload' else None
    with patch('streamlit.file_uploader', side_effect=uploader):
        app.run(timeout=30)
    assert not app.exception
    assert 'Lines vs price list (BPU)' in all_text(app)
    assert 'check this zone' not in all_text(app)


def test_language_switch_memo_keeps_site_warnings():
    app = click(open_page(), 'ctrl_example_site')
    app.selectbox(key='ctrl_lang').set_value('Français').run(timeout=30)
    assert not app.exception
    assert 'à vérifier sur site' in memo_text(app)
    assert 'photo' not in email_body(app).lower()


def test_broken_image_preview_falls_back():
    def fake_generate(contents, api_key, config, client_factory):
        return PHOTO_ANSWER if isinstance(contents, list) else None
    with patch('scripts.llm._generate', side_effect=fake_generate), \
            patch('streamlit.image', side_effect=RuntimeError('broken image')):
        app = click(open_page(secret='test-key'), 'ctrl_example_photo')
    assert not app.exception
    assert 'DEMO_DP_N5_PHOTO.jpg' in all_text(app)
    assert app.button(key='ctrl_confirm') is not None


def test_own_site_photos_are_never_sent_to_ai():
    """A visitor's own photos with a key configured: no AI call, a plain caption, and no site finding in the memo."""
    from io import BytesIO as _BytesIO
    from PIL import Image as _Image
    buffer = _BytesIO()
    _Image.new('RGB', (8, 8)).save(buffer, format='PNG')
    d5 = upload('MY_D5.xlsx', (ROOT / 'controller_examples' / 'DEMO_DP_N5.xlsx').read_bytes())
    photos = [upload('DEMO-EP-02_x.png', buffer.getvalue())]

    def uploader(*args, **kwargs):
        return {'ctrl_upload': d5, 'ctrl_site_upload': photos}.get(kwargs.get('key'))

    def fake_generate(*args, **kwargs):
        raise AssertionError('a visitor photo reached the AI')
    with patch('streamlit.file_uploader', side_effect=uploader), patch('scripts.llm._generate', side_effect=fake_generate):
        app = AppTest.from_file(str(ROOT / 'app.py'))
        app.secrets['GEMINI_API_KEY'] = 'test-key'
        app.run(timeout=30)
        app.sidebar.radio[0].set_value(PAGE).run(timeout=30)
    assert not app.exception
    assert 'AI reads only the example photos' in all_text(app)
    assert 'check this zone' not in memo_text(app)


# ---- Launch polish: summary box first, tables that fit a phone ----------------------------------------------
def test_summary_box_lists_the_problems_first():
    app = click(open_page(), 'ctrl_example_site')
    boxes = [m.value for m in app.markdown if str(m.value).startswith('<div class="aic-summary')]
    assert len(boxes) == 1 and '6 problems found' in boxes[0]
    assert 'VAT 20% of net HT — 1,000.00 DH' in boxes[0] and 'check this zone' in boxes[0]


def test_phone_cards_escape_and_flag():
    import pandas as pd
    from ui.controller_tables import phone_cards
    markup = phone_cards(pd.DataFrame([{'Status': 'check this zone', 'Code': '<b>x</b>', 'Photo': '<script>a</script>'},
                                       {'Status': 'OK', 'Code': 'C', 'Photo': ''}]), ['Status', 'Code'], 'Status')
    assert '<script>' not in markup and '&lt;script&gt;' in markup and '&lt;b&gt;x' in markup
    assert markup.count('aic-row flag') == 1 and markup.count('class="aic-row"') == 1


def test_summary_box_when_clean():
    from ui.controller_tables import summary_lines
    assert summary_lines([]) == []
