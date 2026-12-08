"""Phase 5: billed vs built. Site photos per billed line; the AI gives one rough reading per photo, Python compares.

Findings are hints ('check this zone'), never proof: severity WARNING at most, no money, never in the contractor email.
Thresholds live here, not in project_config.json (fingerprinted by the report manifest, see scripts/bpu.py)."""
import json
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from . import llm
from .bpu import cumulative_by_code
from .policy import ROOT

SITE_EXAMPLES_DIR = ROOT / 'controller_examples' / 'site_photos'
PHOTO_SCHEMA = {'type': 'object', 'properties': {
    'kind': {'type': 'string', 'enum': ['count', 'percent']},
    'value': {'type': 'number', 'nullable': True},
    'note': {'type': 'string'}}}

COUNT_MIN_GAP = Decimal('3')
COUNT_GAP_SHARE = Decimal('0.20')
PERCENT_GAP_POINTS = Decimal('25')
TITLES = {'site_photo_missing': 'Every billed line has a site photo',
          'site_progress': 'Billed progress matches the site photos'}
CHECK_ZONE = 'check this zone'


@dataclass(frozen=True)
class SitePhoto:
    name: str
    data: bytes
    code: str | None
    mime_type: str


@dataclass(frozen=True)
class Observation:
    kind: str  # 'count' or 'percent'
    value: Decimal
    note: str


def photo_code(file_name):
    """'DEMO-EP-02_north.jpg' -> 'DEMO-EP-02'. Case-insensitive; no '_' means the whole stem is the code."""
    name = str(file_name)
    stem = name.rsplit('.', 1)[0] if '.' in name else name
    code = stem.split('_', 1)[0].strip().upper()
    return code or None


def expected_kind(unit):
    unit = (unit or '').strip().lower()
    if unit == 'u':
        return 'count'
    return 'percent' if unit in ('ml', 'm2', 'm3') else None


def parse_observation(answer, unit):
    """A reading must match the unit and be in range; anything else is 'no reading', never rounded or clipped."""
    if not isinstance(answer, dict):
        return None
    kind, value = answer.get('kind'), answer.get('value')
    if kind != expected_kind(unit) or isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = Decimal(str(value))
    if not number.is_finite() or number < 0:
        return None
    if kind == 'count' and number != number.to_integral_value():
        return None
    if kind == 'percent' and number > 100:
        return None
    note = answer.get('note')
    return Observation(kind, number, note.strip() if isinstance(note, str) else '')


def _text(value):
    return format(value.normalize(), 'f')


def billed_codes(statement, items):
    """code -> billed cumulative quantity, for codes billed this month (month qty > 0) that are in the BPU."""
    cumulative = cumulative_by_code(statement.lines, items)
    billed = {line.code for line in statement.lines
              if line.code in items and line.month_qty is not None and line.month_qty > 0}
    return {code: cumulative[code][1] for code in sorted(billed) if code in cumulative}


def _billed_percent(code, cumulative, items):
    return (cumulative / items[code].contract_qty * 100).quantize(Decimal('1'), ROUND_HALF_UP)


def _seen(code, photos, observations):
    """Counts add up across photos (each may show another part); percent takes the highest. None: nothing read."""
    readings = [observations.get(p.name) for p in photos if p.code == code]
    readings = [r for r in readings if r is not None]
    if not readings:
        return None
    if readings[0].kind == 'count':
        return sum((r.value for r in readings), Decimal('0'))
    return max(r.value for r in readings)


def _gap(code, billed, seen, items):
    """-> evidence text when billed is clearly more than seen, else None."""
    if expected_kind(items[code].unit) == 'count':
        if billed - seen >= max(COUNT_MIN_GAP, billed * COUNT_GAP_SHARE):
            return f'{code}: billed {_text(billed)} {items[code].unit}, photo shows about {_text(seen)} — {CHECK_ZONE}'
        return None
    billed_pct = _billed_percent(code, billed, items)
    if billed_pct - seen >= PERCENT_GAP_POINTS:
        return f'{code}: billed {_text(billed_pct)} %, photo shows about {_text(seen)} % — {CHECK_ZONE}'
    return None


def _finding(check_id, severity, evidence):
    from .controller_checks import Finding
    return Finding(check_id, severity, TITLES[check_id], {}, None, evidence)


def check_site(statement, photos, observations, items):
    """Always [site_photo_missing, site_progress]. observations: {photo name: Observation | None}."""
    billed = billed_codes(statement, items)
    photographed = {p.code for p in photos}
    missing = [code for code in billed if code not in photographed]
    first = (_finding('site_photo_missing', 'WARNING', 'no photo for ' + ', '.join(missing)) if missing else
             _finding('site_photo_missing', 'OK', 'every billed line has a photo'))
    gaps, read_any = [], False
    for code, quantity in billed.items():
        seen = _seen(code, photos, observations)
        if seen is None:
            continue
        read_any = True
        gap = _gap(code, quantity, seen, items)
        if gap:
            gaps.append(gap)
    if gaps:
        second = _finding('site_progress', 'WARNING', '; '.join(gaps))
    elif read_any:
        second = _finding('site_progress', 'OK', 'every photographed zone is in line with the bill')
    else:
        second = _finding('site_progress', 'SKIPPED', 'no photo could be read')
    return [first, second]


def site_rows(statement, photos, observations, items):
    """One row per photo for the Streamlit table."""
    billed = billed_codes(statement, items)
    rows = []
    for photo in photos:
        code, reading = photo.code, observations.get(photo.name)
        item = items.get(code)
        row = {'Status': 'not matched', 'Code': code or '', 'Item': item.designation if item else '', 'Billed': '',
               'AI saw': '', 'Photo': photo.name}  # Status first: the answer is visible on a narrow screen
        if code in billed:
            count = expected_kind(item.unit) == 'count'
            row['Billed'] = (f'{_text(billed[code])} {item.unit}' if count else
                             f'{_text(_billed_percent(code, billed[code], items))} %')
            if reading is None:
                row['Status'] = 'no reading'
            else:
                row['AI saw'] = _text(reading.value) if count else f'{_text(reading.value)} %'
                seen = _seen(code, photos, observations)
                row['Status'] = CHECK_ZONE if _gap(code, billed[code], seen, items) else 'OK'
        rows.append(row)
    return rows


# ---- AI reading (one rough observation per photo) and the bundled synthetic D5 set ----------------------------
def build_photo_prompt(item):
    if expected_kind(item.unit) == 'count':
        ask = (f'Count the finished {item.designation.lower()} you can see. Answer kind "count" and a whole number.')
    else:
        ask = ('Estimate the percent (0 to 100) of the whole work item that looks finished, not only the part in '
               'frame. Answer kind "percent".')
    return ('This is a top-down view of a construction site (it may be a synthetic drawing). It shows one work item '
            f'of the contract price list: code {item.code}, "{item.designation}", unit {item.unit}.\n'
            f'{ask}\n'
            'Judge the whole work item shown in the image. Give a rough visual reading only. Never compute money or prices. '
            'If you are not sure, return null for value. '
            'Add a note of one short sentence about what you see.')


def read_photo(photo, item, api_key, ask=llm.ask_json_file):
    answer = ask(build_photo_prompt(item), photo.data, photo.mime_type, PHOTO_SCHEMA, api_key)
    return parse_observation(answer, item.unit)


def example_photos():
    """The bundled synthetic D5 photo set (one PNG per photographed code), sorted by name."""
    return [SitePhoto(path.name, path.read_bytes(), photo_code(path.name), 'image/png')
            for path in sorted(SITE_EXAMPLES_DIR.glob('*.png'))]


def saved_observation(name, unit):
    """The committed answer for a bundled photo (no AI call). Bundled names only."""
    if name not in {path.name for path in SITE_EXAMPLES_DIR.glob('*.png')}:
        return None
    try:
        answer = json.loads((SITE_EXAMPLES_DIR / f'{name}.answer.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return parse_observation(answer, unit)


# ---- Upload checks ------------------------------------------------------------------------------------------
MAX_PHOTOS = 12
MAX_PHOTO_BYTES = 5 * 1024 * 1024
_MIME = {'JPEG': 'image/jpeg', 'PNG': 'image/png'}


def validate_photos(files):
    """files: [(name, bytes)] -> (photos, problems). Bad files are named and skipped, never crash the page."""
    from io import BytesIO
    from PIL import Image
    photos, problems = [], []
    for index, (name, data) in enumerate(files):
        if index >= MAX_PHOTOS:
            problems.append(f'Only the first {MAX_PHOTOS} photos are checked; {len(files) - MAX_PHOTOS} ignored.')
            break
        if len(data) > MAX_PHOTO_BYTES:
            problems.append(f'{name}: larger than 5 MB, skipped.')
            continue
        try:
            with Image.open(BytesIO(data)) as image:
                kind = image.format
                image.verify()
        except Exception:
            problems.append(f'{name}: not a readable image, skipped.')
            continue
        if kind not in _MIME:
            problems.append(f'{name}: only JPG and PNG photos are accepted, skipped.')
            continue
        photos.append(SitePhoto(name, data, photo_code(name), _MIME[kind]))
    return photos, problems
