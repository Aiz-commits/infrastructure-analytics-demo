"""Phase 6: build the 10-slide AI Controller pitch deck (16:9 PPTX). Dev-only tool: needs python-pptx.

    python -m scripts.pitch_deck docs/pitch/pitch_deck.pptx

Numbers match docs/pitch/business_plan.md (sources and assumptions are listed there). Product data is synthetic.
"""
import sys
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / 'docs' / 'pitch' / 'img'
NAVY, BLUE, GREY, LIGHT, WHITE = (RGBColor(0x0F, 0x17, 0x2A), RGBColor(0x1D, 0x4E, 0xD8), RGBColor(0x47, 0x55, 0x69),
                                  RGBColor(0xEF, 0xF6, 0xFF), RGBColor(0xFF, 0xFF, 0xFF))
DEMO = 'infrastructure-analytics-demo-4mfqpmmrpqmf9hamcevdrf.streamlit.app'
LINKEDIN = 'linkedin.com/in/ilyass-aizzi'
FOOTER = 'AI Controller · student project · product data shown is synthetic'
W, H = Inches(13.333), Inches(7.5)

# (title, bullets, image, big numbers [(value, label)])
SLIDES = (
    ('AI Controller', ['Check a public-works payment statement (décompte) in seconds — safely.',
                       'Ilyass Aizzi · BBA, Al Akhawayn University · Data & Finance Intern, Excelium'], None, []),
    ('The problem', ['Every month, each public-works contract sends a décompte — usually checked by hand',
                     'Errors in VAT, retention or prices get paid — or delay payment',
                     'Paper says nothing about what is really built on site'], None,
     [('380 bn DH', 'public investment planned in Morocco for 2026 (+12%)'),
      ('21%', 'of supplier complaints to the Payment Delays Observatory come from BTP')]),
    ('The solution', ['The AI reads and writes text — it never computes money',
                      'Built and working in 6 phases, live as a public demo'], None,
     [('1 Read', 'Excel, PDF or phone photo — the AI reads, you confirm'),
      ('2 Check', 'Every rule in Python: VAT, retention, continuity, price list, site photos'),
      ('3 Decide', 'Clear memo and email; a human approves — on the web, or by phone in the email demo')]),
    ('Live demo', ['Every check, its status, the difference in DH and the exact cell'], 'controller_result.png', []),
    ('How it stays safe', ['Python computes every amount — the AI never does',
                           'AI text is checked against the Python numbers before it is shown',
                           'Photo and risk findings are hints, never accusations',
                           'Nothing is paid or sent without a human decision'], None, []),
    ('New: Portfolio & Risk', ['Prices compared across projects · contractor risk score 0–100 with reasons'],
     'portfolio_risk.png', []),
    ('The market', ['Buyers: engineering offices (BET), public owners and companies, large contractors'], None,
     [('380 bn DH', 'public investment 2026'), ('~6%', 'of GDP from construction & public works'),
      ('1M+', 'people work in the sector')]),
    ('Business model', ['Subscription per active project: 1,500 DH HT / month (assumption)',
                        'Portfolio & Risk included from 10 projects',
                        'Illustrative scenario: 36k → 360k → 1.26M DH revenue in 3 years',
                        'Every assumption listed in the business plan'], None, []),
    ('Our ask: a 3-month pilot', ['One engineering office or public owner',
                                  'Test AI Controller on real décomptes, privately',
                                  'We measure time saved and errors caught',
                                  'Goal: a first reference and a first paid contract'], None, []),
    ('Thank you', ['Try the live demo: ' + DEMO, 'Let’s connect: ' + LINKEDIN,
                   'All product data in this deck is synthetic'], None, []),
)


def _text(slide, left, top, width, height, lines, size, color=NAVY, bold=False, align=PP_ALIGN.LEFT, gap=8):
    frame = slide.shapes.add_textbox(left, top, width, height).text_frame
    frame.word_wrap = True
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.space_after = Pt(gap)
        run = paragraph.add_run()
        run.text = line
        run.font.size, run.font.bold, run.font.color.rgb, run.font.name = Pt(size), bold, color, 'Segoe UI'
    return frame


def _box(slide, left, top, width, height, color):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    return shape


def _image(slide, name, top):
    path = IMG / name
    with Image.open(path) as image:
        ratio = image.width / image.height
    max_w, max_h = W - Inches(1.4), H - top - Inches(0.7)
    width = min(max_w, int(max_h * ratio))
    height = int(width / ratio)
    slide.shapes.add_picture(str(path), int((W - width) / 2), top, width, height)


def _title_slide(slide, title, lines):
    _box(slide, 0, 0, W, H, NAVY)
    _box(slide, Inches(0.8), Inches(2.3), Inches(0.15), Inches(2.6), BLUE)
    _text(slide, Inches(1.2), Inches(2.1), Inches(11), Inches(1.4), [title], 60, WHITE, bold=True)
    _text(slide, Inches(1.2), Inches(3.5), Inches(11), Inches(2), lines, 22, RGBColor(0xCB, 0xD5, 0xE1), gap=14)


def _content_slide(slide, number, title, bullets, image, numbers):
    _box(slide, 0, 0, Inches(0.18), H, BLUE)
    _text(slide, Inches(0.7), Inches(0.45), Inches(12), Inches(1), [title], 36, NAVY, bold=True)
    _text(slide, Inches(0.7), H - Inches(0.5), Inches(10), Inches(0.4), [FOOTER], 11, GREY)
    _text(slide, W - Inches(1.2), H - Inches(0.5), Inches(0.6), Inches(0.4), [str(number)], 11, GREY,
          align=PP_ALIGN.RIGHT)
    top = Inches(1.5)
    if image:
        _text(slide, Inches(0.7), top - Inches(0.1), Inches(12), Inches(0.5), bullets, 18, GREY)
        _image(slide, image, top + Inches(0.55))
        return
    if numbers:
        width = (W - Inches(1.4) - Inches(0.3) * (len(numbers) - 1)) / len(numbers)
        for index, (value, label) in enumerate(numbers):
            left = Inches(0.7) + index * (width + Inches(0.3))
            _box(slide, left, top, width, Inches(2.1), LIGHT)
            _text(slide, left + Inches(0.3), top + Inches(0.2), width - Inches(0.6), Inches(1), [value],
                  44 if len(numbers) < 3 else 34, BLUE, bold=True)
            _text(slide, left + Inches(0.3), top + Inches(1.2), width - Inches(0.6), Inches(0.9), [label], 16, GREY)
        top += Inches(2.5)
    _text(slide, Inches(0.7), top + (0 if numbers else Inches(0.4)), Inches(11.8), H - top - Inches(0.8),
          ['•  ' + b for b in bullets], 24 if numbers else 30, NAVY, gap=16 if numbers else 26)


def build_deck(out):
    deck = Presentation()
    deck.slide_width, deck.slide_height = W, H
    blank = deck.slide_layouts[6]
    for number, (title, bullets, image, numbers) in enumerate(SLIDES, start=1):
        slide = deck.slides.add_slide(blank)
        if number in (1, len(SLIDES)):
            _title_slide(slide, title, bullets)
        else:
            _content_slide(slide, number, title, bullets, image, numbers)
    deck.save(str(out))


if __name__ == '__main__':
    target = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'docs' / 'pitch' / 'pitch_deck.pptx')
    build_deck(target)
    print(f'Wrote {target}')
