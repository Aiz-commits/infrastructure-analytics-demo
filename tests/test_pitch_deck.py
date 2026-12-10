"""Phase 6: the pitch deck builds with 10 slides and keeps the public-content rules."""
import pytest

pptx = pytest.importorskip('pptx')


def slide_text(slide):
    return ' '.join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)


def test_deck_has_ten_slides(tmp_path):
    from scripts.pitch_deck import build_deck
    out = tmp_path / 'deck.pptx'
    build_deck(out)
    slides = list(pptx.Presentation(str(out)).slides)
    assert len(slides) == 10
    assert 'AI Controller' in slide_text(slides[0])
    assert 'pilot' in slide_text(slides[8]).lower()
    assert all('@' not in slide_text(s) for s in slides)
    assert 'synthetic' in ' '.join(slide_text(s) for s in slides).lower()
