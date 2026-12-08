"""Draw the synthetic D5 site photo set (Phase 5) and its saved AI answers. Run: python -m scripts.generate_site_photos

Top-down sketches, clearly fake: banner 'SYNTHETIC SITE VIEW — DEMO'. No real site, company or photo."""
import json

from PIL import Image, ImageDraw, ImageFont

from .bpu import default_bpu
from .site_photos import SITE_EXAMPLES_DIR

WIDTH, HEIGHT = 1000, 625
# file name -> (kind, value drawn and saved). DEMO-GC-01 has no photo on purpose (planted problem 2);
# DEMO-EP-02 shows 20 manholes while 27 are billed (planted problem 1).
PHOTOS = {'DEMO-VR-01_excavation.png': ('percent', 85), 'DEMO-VR-02_foundation.png': ('percent', 95),
          'DEMO-VR-03_asphalt.png': ('percent', 60), 'DEMO-EP-01_storm_pipes.png': ('percent', 90),
          'DEMO-EP-02_manholes.png': ('count', 20), 'DEMO-EU-01_waste_pipes.png': ('percent', 90),
          'DEMO-EU-02_chambers.png': ('count', 19)}
NOTES = {'count': 'About {v} finished items visible; some planned spots are still empty.',
         'percent': 'About {v} % of the work item looks finished; the rest is outlined only.'}
GROUND, DONE, TODO, INK = (196, 188, 170), (70, 72, 78), (120, 120, 120), (30, 30, 30)


def _font(size):
    for name in ('arialbd.ttf', 'arial.ttf', 'DejaVuSans-Bold.ttf', 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _dashed_rect(draw, box, step=14):
    x0, y0, x1, y1 = box
    for x in range(int(x0), int(x1), step * 2):
        draw.line([(x, y0), (min(x + step, x1), y0)], fill=TODO, width=3)
        draw.line([(x, y1), (min(x + step, x1), y1)], fill=TODO, width=3)
    for y in range(int(y0), int(y1), step * 2):
        draw.line([(x0, y), (x0, min(y + step, y1))], fill=TODO, width=3)
        draw.line([(x1, y), (x1, min(y + step, y1))], fill=TODO, width=3)


def _banner(draw, code, designation):
    draw.rectangle([0, 0, WIDTH, 90], fill=(20, 40, 70))
    draw.text((24, 12), 'SYNTHETIC SITE VIEW — DEMO', font=_font(30), fill=(255, 210, 60))
    draw.text((24, 54), f'{code} · {designation}', font=_font(24), fill=(255, 255, 255))


def _strip(draw, percent):
    """A long work strip: the finished part filled, the rest a dashed outline."""
    x0, y0, x1, y1 = 60, 260, WIDTH - 60, 400
    done = x0 + (x1 - x0) * percent / 100
    draw.rectangle([x0, y0, done, y1], fill=DONE)
    _dashed_rect(draw, (done, y0, x1, y1))
    draw.text((x0, y1 + 24), 'finished', font=_font(22), fill=INK)
    draw.text((x1 - 170, y1 + 24), 'not started', font=_font(22), fill=INK)


def _items(draw, count, empty=5):
    """count finished round items in a grid, then a few dashed empty spots."""
    columns, size, gap = 10, 44, 38
    for index in range(count + empty):
        row, col = divmod(index, columns)
        x, y = 70 + col * (size + gap), 150 + row * (size + gap + 20)
        box = [x, y, x + size, y + size]
        if index < count:
            draw.ellipse(box, fill=DONE, outline=INK, width=3)
        else:
            draw.ellipse(box, outline=TODO, width=3)


def draw_photo(code, designation, kind, value):
    image = Image.new('RGB', (WIDTH, HEIGHT), GROUND)
    draw = ImageDraw.Draw(image)
    _banner(draw, code, designation)
    if kind == 'count':
        _items(draw, value)
    else:
        _strip(draw, value)
    draw.text((24, HEIGHT - 40), 'Synthetic drawing for a public demo — not a real site.', font=_font(18), fill=INK)
    return image


def main(folder=SITE_EXAMPLES_DIR):
    folder.mkdir(parents=True, exist_ok=True)
    items = default_bpu()
    for name, (kind, value) in PHOTOS.items():
        code = name.split('_', 1)[0]
        draw_photo(code, items[code].designation, kind, value).save(folder / name, optimize=True)
        answer = {'kind': kind, 'value': value, 'note': NOTES[kind].format(v=value)}
        (folder / f'{name}.answer.json').write_text(json.dumps(answer, indent=1) + '\n', encoding='utf-8')
    return folder


if __name__ == '__main__':
    print(f'Wrote {len(PHOTOS)} synthetic site photos to {main()}')
