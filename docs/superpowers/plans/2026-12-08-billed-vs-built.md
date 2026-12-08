# Phase 5 — Billed vs built (site photos) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add optional site photos to the AI Controller page: Python flags billed lines with no photo, Gemini gives one rough reading per photo, Python flags only big "billed more than seen" gaps as "check this zone" WARNINGs.

**Architecture:** New pure module `scripts/site_photos.py` (tagging, validation, AI read, checks, table rows) plus `scripts/generate_site_photos.py` for the bundled synthetic D5 photo set. New Streamlit module `ui/site_section.py` returns extra findings that `app.py` appends before the Checks table. Small edits in `scripts/ai_writer.py` (French titles, evidence, email guard) and `scripts/history.py` (new 'site photos' group).

**Tech Stack:** Python 3, Streamlit (AppTest for UI tests), Pillow (already installed with Streamlit), Gemini via `scripts/llm.py`, pytest.

**Spec:** `docs/superpowers/specs/2026-12-08-billed-vs-built-design.md`

## Global Constraints

- Never edit `project_config.json`, `scripts/policy.py`, `scripts/decompte_extractor.py`, `scripts/workbooks.py`, `scripts/audit.py`, `scripts/reports.py`, `scripts/report_styles.py` (report manifest fingerprint).
- `app.py` must stay ≤ 500 lines (480 today). Every file < 500 lines.
- Site findings: severity only `WARNING`, `OK` or `SKIPPED`; `amounts={}`, `difference=None`. Never REVIEW, never a DH amount.
- Wording is "check this zone" (fr: "à vérifier sur site"); never "fraud", "over-billed" or proof words.
- Site findings never appear in the contractor email.
- No photos attached → page, findings, memo, history exactly as today (existing 365 tests pass unchanged).
- Thresholds: count gap ≥ max(3, 20 % of billed cumulative); percent gap ≥ 25 points; only when billed > seen.
- Upload limits: ≤ 12 photos, ≤ 5 MB each, must open with Pillow; jpg/jpeg/png only.
- Bundled images carry the banner "SYNTHETIC SITE VIEW — DEMO".
- AI: bundled photos use saved answers only; uploaded photos go live only with privacy tick + key, and photo reads stop when 1 call of `AI_CALL_LIMIT` is left.
- Commit as `git -c user.name=Aiz-commits -c user.email=312724055+Aiz-commits@users.noreply.github.com commit` (git at `C:\Program Files\Git\cmd\git.exe`). No Co-Authored-By. Never stage `outputs/*`, `scripts/reports.py`, `screenshots/*`.

## Review Focus

1. A photo file name with no `_` or with a code in lower case (`demo-ep-02.jpg`) → tagged to `DEMO-EP-02` (case-insensitive; no `_` means the whole stem is the code). Test in Task 1.
2. A photo tagged to a code that is billed this month with qty 0 or not in the décompte → row "not matched", no finding. Test in Task 1.
3. Gemini returns a count as a string (`"20"`), a float (`19.6`) or a percent over 100 → no reading, never rounded or clipped. Test in Task 1.
4. A corrupt or renamed non-image file among good photos → listed as a problem, the good ones still checked, no crash. Test in Task 4.
5. Language switch or adding photos after a decision → memo regenerated (no stale cached text that lacks the site warnings). Test in Task 4.

---

### Task 1: Site photo checks (pure logic)

**Files:**
- Create: `scripts/site_photos.py`
- Modify: `scripts/bpu.py` (rename `_cumulative_by_code` → `cumulative_by_code`, update its 2 callers)
- Test: `tests/test_site_photos.py`

**Interfaces:**
- Consumes: `scripts.bpu.BpuItem`, `scripts.bpu.cumulative_by_code(lines, items) -> {code: (rows, cumulative)}`, `scripts.bpu_lines.Line`, `scripts.controller_checks.Finding`, `Statement`.
- Produces:
  - `@dataclass(frozen=True) SitePhoto(name: str, data: bytes, code: str | None, mime_type: str)`
  - `@dataclass(frozen=True) Observation(kind: str, value: Decimal, note: str)` — `kind` in `{'count', 'percent'}`
  - `photo_code(file_name: str) -> str | None` — stem before first `_`, upper-cased; `None` for empty.
  - `expected_kind(unit: str) -> str | None` — `'U'` → `'count'`; `ml/m2/m3` (case-insensitive) → `'percent'`; else `None`.
  - `parse_observation(answer, unit: str) -> Observation | None`
  - `billed_codes(statement, items) -> dict[str, Decimal]` — code → billed cumulative, only codes with a line where `month_qty > 0` and code in items.
  - `check_site(statement, photos: list[SitePhoto], observations: dict[str, Observation | None], items) -> list[Finding]` — exactly `[site_photo_missing, site_progress]`; `observations` keyed by `SitePhoto.name`.
  - `site_rows(statement, photos, observations, items) -> list[dict]` — keys `'Photo', 'Code', 'Item', 'Billed', 'AI saw', 'Status'`.
  - Constants: `COUNT_MIN_GAP = Decimal('3')`, `COUNT_GAP_SHARE = Decimal('0.20')`, `PERCENT_GAP_POINTS = Decimal('25')`, `TITLES = {'site_photo_missing': 'Every billed line has a site photo', 'site_progress': 'Billed progress matches the site photos'}`.

- [ ] **Step 1: Write the failing tests** (reuse the `line(...)`/ITEMS helper style of `tests/test_bpu.py`)

```python
def test_photo_code_tagging():
    assert photo_code('DEMO-EP-02_manholes_north.jpg') == 'DEMO-EP-02'
    assert photo_code('demo-ep-02.jpg') == 'DEMO-EP-02'
    assert photo_code('.png') is None

@pytest.mark.parametrize('answer,unit,expected', [
    ({'kind': 'count', 'value': 20, 'note': ''}, 'U', Observation('count', Decimal('20'), '')),
    ({'kind': 'percent', 'value': 60.5, 'note': 'x'}, 'm2', Observation('percent', Decimal('60.5'), 'x')),
    ({'kind': 'percent', 'value': 20, 'note': ''}, 'U', None),      # kind must match unit
    ({'kind': 'count', 'value': 19.6, 'note': ''}, 'U', None),      # count must be whole
    ({'kind': 'count', 'value': '20', 'note': ''}, 'U', None),      # a string is not a number
    ({'kind': 'count', 'value': True, 'note': ''}, 'U', None),
    ({'kind': 'percent', 'value': 101, 'note': ''}, 'ml', None),
    ({'kind': 'count', 'value': -1, 'note': ''}, 'U', None),
    ({'kind': 'count', 'value': None, 'note': ''}, 'U', None),
    ('not a dict', 'U', None)])
def test_parse_observation(answer, unit, expected):
    assert parse_observation(answer, unit) == expected
```

Plus these tests (assertions in the comment):
- `test_count_gap_flagged_at_threshold` — billed cumulative 27, seen 20 → `site_progress` WARNING; evidence contains `DEMO-EP-02`, `27`, `20`, `check this zone`.
- `test_count_gap_below_threshold_ok` — billed 27, seen 22 (gap 5 < 5.4) → OK.
- `test_small_count_uses_min_gap_3` — billed 5, seen 3 → OK; seen 2 → WARNING.
- `test_percent_gap_flagged` — cumulative 1050 / contract 1200 (88 %), seen 60 → WARNING; evidence contains `88 %` and `60 %`.
- `test_percent_gap_24_points_ok` — 88 % vs 64 → OK.
- `test_seen_more_than_billed_not_flagged`.
- `test_counts_add_up_across_photos` — two photos of 10 vs billed 20 → OK.
- `test_percent_uses_highest_reading` — 40 and 85 vs 88 % → OK.
- `test_missing_photo_lists_codes` — billed code without photo → `site_photo_missing` WARNING, evidence `no photo for <code>`.
- `test_month_qty_zero_needs_no_photo`.
- `test_unmatched_photo_no_finding_and_row_status` — photo for a code not billed → its row Status `not matched`, findings unaffected.
- `test_progress_skipped_when_nothing_readable` — all observations None → `site_progress` SKIPPED.
- `test_site_findings_never_carry_money` — every finding `amounts == {}`, `difference is None`, severity in `{'OK','WARNING','SKIPPED'}`.
- `test_rows_statuses` — rows show `OK`, `check this zone`, `no reading`, `not matched`.

- [ ] **Step 2: Run** `python -m pytest tests/test_site_photos.py -q` — Expected: FAIL (module missing).

- [ ] **Step 3: Implement `scripts/site_photos.py`** per the Interfaces. Exact evidence formats (Task 3's French translation relies on them):
  - missing: `no photo for DEMO-GC-01, DEMO-XX-00`
  - count gap: `DEMO-EP-02: billed 27 U, photo shows about 20 — check this zone`
  - percent gap: `DEMO-VR-03: billed 61 %, photo shows about 30 % — check this zone`
  - several zones joined with `'; '`; OK evidence `every billed line has a photo` / `every photographed zone is in line with the bill`; SKIPPED evidence `no photo could be read`.
  - Billed % = cumulative ÷ contract qty × 100, rounded half-up to a whole number (used for display and comparison). Numbers printed with `format(value.normalize(), 'f')`.

- [ ] **Step 4: Run** `python -m pytest tests/test_site_photos.py tests/test_bpu.py -q` — Expected: PASS.

- [ ] **Step 5: Commit** `feat: Phase 5 site photo checks (pure logic)`.

---

### Task 2: AI photo read + bundled synthetic D5 photo set

**Files:**
- Modify: `scripts/site_photos.py`
- Create: `scripts/generate_site_photos.py`; generated `controller_examples/site_photos/*.png` + `*.png.answer.json`
- Test: `tests/test_site_photos.py`

**Interfaces:**
- Consumes: Task 1 (`Observation`, `parse_observation`, `SitePhoto`, `photo_code`, `check_site`), `scripts.llm.ask_json_file`, `scripts.bpu.default_bpu`, `scripts.controller_checks.from_workbook`.
- Produces:
  - `SITE_EXAMPLES_DIR = ROOT / 'controller_examples' / 'site_photos'`
  - `PHOTO_SCHEMA` (Gemini JSON schema: `kind` string enum `count|percent`, `value` number nullable, `note` string)
  - `build_photo_prompt(item: BpuItem) -> str`
  - `read_photo(photo: SitePhoto, item: BpuItem, api_key, ask=llm.ask_json_file) -> Observation | None`
  - `example_photos() -> list[SitePhoto]` (sorted by name, `.png` only)
  - `saved_observation(name: str, unit: str) -> Observation | None` (reads `<name>.answer.json` through `parse_observation`; missing/bad file → None)

- [ ] **Step 1: Write the failing tests**

```python
def test_prompt_names_item_and_forbids_money():
    text = build_photo_prompt(ITEMS['DEMO-EP-02'])
    assert 'DEMO-EP-02' in text and 'Drainage manholes' in text and 'count' in text
    assert 'whole work item' in text and 'null' in text and 'money' in text.lower()

def test_d5_example_gives_exactly_two_planted_flags():
    statement = from_workbook((ROOT / 'controller_examples' / 'DEMO_DP_N5.xlsx').read_bytes())
    items, photos = default_bpu(), example_photos()
    obs = {p.name: saved_observation(p.name, items[p.code].unit) for p in photos}
    found = {f.id: f for f in check_site(statement, photos, obs, items)}
    assert found['site_photo_missing'].severity == 'WARNING' and 'DEMO-GC-01' in found['site_photo_missing'].evidence
    assert found['site_progress'].severity == 'WARNING'
    assert found['site_progress'].evidence.count('check this zone') == 1
    assert 'DEMO-EP-02' in found['site_progress'].evidence
```

Plus: `test_read_photo_parses_fake_ai` (fake `ask` returns `{'kind':'count','value':20,'note':'n'}` → `Observation('count', Decimal('20'), 'n')`, and receives `photo.data` and `photo.mime_type`); `test_read_photo_ai_down_is_none` (fake returns None); `test_example_set_files` (7 photos, none for `DEMO-GC-01`, all `image/png` with a code); `test_example_images_are_synthetic_png` (Pillow opens each, size ≥ 800×500).

- [ ] **Step 2: Run** `python -m pytest tests/test_site_photos.py -q` — Expected: new tests FAIL.

- [ ] **Step 3: Implement** the four functions. The prompt: a top-down site view (may be a synthetic drawing) of one BPU item, giving code, designation and unit; for `U`, count the finished items visible; for `ml/m2/m3`, estimate the % of the **whole work item** that looks finished; never compute money or quantities in money; return `null` when unsure; `note` is one short sentence.

- [ ] **Step 4: Implement `scripts/generate_site_photos.py`** (run `python -m scripts.generate_site_photos`). Pillow, 1000×625 PNG, grey ground, banner "SYNTHETIC SITE VIEW — DEMO" + code + designation at the top. Percent items: a long strip, the done part filled dark, the rest a dashed outline, at the drawn %. Count items: N filled circles in a grid plus a few dashed empty spots. Writes each image and its `.answer.json` (`{"kind", "value", "note"}`):

| File | kind | value |
|---|---|---|
| `DEMO-VR-01_excavation.png` | percent | 85 |
| `DEMO-VR-02_foundation.png` | percent | 95 |
| `DEMO-VR-03_asphalt.png` | percent | 60 |
| `DEMO-EP-01_storm_pipes.png` | percent | 90 |
| `DEMO-EP-02_manholes.png` | count | 20 |
| `DEMO-EU-01_waste_pipes.png` | percent | 90 |
| `DEMO-EU-02_chambers.png` | count | 19 |

Run it; open 2 images with the Read tool to check they look right.

- [ ] **Step 5: Run** `python -m pytest tests/test_site_photos.py -q` — Expected: PASS.

- [ ] **Step 6: Commit** `feat: Phase 5 AI photo read and synthetic D5 site photos` (include generated files).

---

### Task 3: Memo wording, email guard, history group

**Files:**
- Modify: `scripts/ai_writer.py`, `scripts/history.py`
- Test: `tests/test_controller_writer.py`, `tests/test_history.py`

**Interfaces:**
- Consumes: Task 1 ids and evidence formats; Task 2 D5 set (for a fixture of D5 + site findings).
- Produces: `SITE_WORDS` regex in `ai_writer.py`; `write_texts` signature unchanged.

- [ ] **Step 1: Write the failing tests**
  - `test_site_titles_in_french` — French `_label`: `site_photo_missing` → `Chaque ligne facturée a une photo de chantier`; `site_progress` → `Avancement facturé conforme aux photos de chantier`.
  - `test_site_evidence_in_french` — `no photo for` → `pas de photo pour`; `billed` → `facturé`; `photo shows about` → `la photo montre environ`; `check this zone` → `à vérifier sur site`.
  - `test_template_memo_lists_site_zones_email_does_not` (parametrized en/fr) — memo contains `DEMO-EP-02` and `DEMO-GC-01`; email body contains none of `photo`, `check this zone`, `vérifier sur site`.
  - `test_ai_email_with_site_words_falls_back` — fake `ask` returns valid sections whose email mentions `photo` → `ai_used is False`.
  - `test_ai_email_without_site_words_kept` — same findings, clean email → `ai_used is True`.
  - `test_site_guard_only_when_site_findings` — no site findings: an email mentioning `photo` is still accepted.
  - `test_findings_view_site_photos_group` (in `tests/test_history.py`, same style as `test_findings_view_price_list_group`) — a `site_progress` finding → `check_group == 'site photos'`.

- [ ] **Step 2: Run** `python -m pytest tests/test_controller_writer.py tests/test_history.py -q` — Expected: new tests FAIL.

- [ ] **Step 3: Implement**
  - `TITLES_FR`: the two titles above. `_label`: `site_` ids use them in French.
  - `SITE_EVIDENCE_FR` pairs: the four above, `('every billed line has a photo', 'chaque ligne facturée a une photo')`, `('every photographed zone is in line with the bill', 'chaque zone photographiée est cohérente avec la facture')`, `('no photo could be read', 'aucune photo lisible')`, `(': ', ' : ')`, `('; ', ' ; ')`. `_evidence` uses it for `site_` ids.
  - `_line`: `site_` WARNING findings show their evidence in both languages (same pattern as the BPU REVIEW line).
  - `write_texts`: `SITE_WORDS = re.compile(r'photo|check this zone|vérifier sur site', re.I)`; when a `site_` finding has severity WARNING, an AI reply whose subject or email body matches counts as a failed attempt (same retry-then-template path as invented numbers).
  - `build_prompt`: add "Never mention site photos in the email."
  - `history.CHECK_GROUP_SQL`: add `WHEN {col} LIKE 'site%' THEN 'site photos'` before `ELSE`.

- [ ] **Step 4: Run** `python -m pytest tests/test_controller_writer.py tests/test_history.py tests/test_history_app.py -q` — Expected: PASS.

- [ ] **Step 5: Commit** `feat: Phase 5 site warnings in memo, never in email; history group`.

---

### Task 4: Streamlit — one-click example and photo uploader

**Files:**
- Modify: `scripts/site_photos.py` (add `validate_photos`), `app.py`
- Create: `ui/site_section.py`
- Test: `tests/test_site_photos.py`, `tests/test_controller_app.py`

**Interfaces:**
- Consumes: Tasks 1–2; `ui.document_section.ai_call_allowed`, `AI_CALL_LIMIT`, `NotCached`; `scripts.bpu.line_rows`.
- Produces:
  - `validate_photos(files: list[tuple[str, bytes]]) -> tuple[list[SitePhoto], list[str]]` — `MAX_PHOTOS = 12`, `MAX_PHOTO_BYTES = 5 * 1024 * 1024`; each problem is a plain sentence naming the file; files past the 12th get one message.
  - `ui/site_section.py`: `site_section(statement, source, key, allow_ai) -> tuple[list[Finding], str]` — `([], '')` when `line_rows(statement, policy)` is empty or no photos; else `(check_site(...), photo_set_digest)`. Renders subheader "📷 Site photos (optional)", uploader `key='ctrl_site_upload'` (`accept_multiple_files=True`, jpg/jpeg/png), problems as `st.warning`, the `site_rows` table, caption "Rough AI reading — a hint where to look, not proof.", and an "AI limit reached" / "AI offline" caption when readings are missing for those reasons.
  - Session flag `st.session_state['ctrl_site_example']` (bool).

- [ ] **Step 1: Write the failing tests**
  - `test_validate_photos_mixed` — a good PNG, `b'not an image'` named `x.jpg`, a 6 MB file → 1 photo, 2 problems naming the files.
  - `test_validate_photos_cap` — 13 good files → 12 photos, 1 problem.
  - In `tests/test_controller_app.py`:

```python
def test_d5_with_site_photos_one_click():
    app = click(open_page(), 'ctrl_example_site')
    assert not app.exception
    text = all_text(app)
    assert 'check this zone' in text and 'DEMO-GC-01' in text and 'not proof' in text
    body = [a.value for a in app.text_area if a.key.startswith('ctrl_body_')][0]
    assert 'photo' not in body.lower()
```

  - `test_plain_d5_example_has_no_site_findings` — `ctrl_example` → no `check this zone`, no `Site photos` subheader content rows.
  - `test_switching_example_clears_site_photos` — `ctrl_example_site` then `ctrl_example` → no `check this zone`.
  - `test_site_example_never_on_other_workbook` — `ctrl_example_site`, then upload a different `.xlsx` with lines → no `check this zone`.
  - `test_language_switch_memo_keeps_site_warnings` — after the site example, switch to Français → memo contains `à vérifier sur site`.
  - `test_broken_image_preview_falls_back` — deferred minor #6: a broken image body in `confirm_values` shows the caption, no exception.

- [ ] **Step 2: Run** `python -m pytest tests/test_site_photos.py tests/test_controller_app.py -q` — Expected: new tests FAIL.

- [ ] **Step 3: Implement `validate_photos`** (Pillow `Image.open(BytesIO(data)).verify()`; `JPEG` → `image/jpeg`, `PNG` → `image/png`, other formats refused).

- [ ] **Step 4: Implement `ui/site_section.py`**
  - Photo set = `example_photos()` when `st.session_state.get('ctrl_site_example')` **and** `source['digest'] == sha256(DEMO_DP_N5.xlsx bytes)`; else validated uploads.
  - Example photos → `saved_observation`, no AI call. Uploads → an `st.cache_data` function keyed by photo digest + code that calls `read_photo` and raises `NotCached` on None; called only when `allow_ai` and `key`, the code is billed, and (request already seen **or** `st.session_state.get('ctrl_ai_calls', 0) < AI_CALL_LIMIT - 1`) and `ai_call_allowed(('site', digest))`. Record failures in `ctrl_ai_failed` like `app.py`.
  - Photo-set digest = sha256 over the sorted `name + ':' + sha256(data)` strings.

- [ ] **Step 5: Wire `app.py`** (stay ≤ 500 lines):
  - `set_source(...)` sets `st.session_state['ctrl_site_example'] = False`.
  - New button `'▶ Try example: D5 + site photos'`, `key='ctrl_example_site'`, with the other example buttons: `set_source('DEMO_DP_N5.xlsx', ...)` then flag `True`.
  - After "Values read", before `st.subheader('Checks')`: `site_findings, photos_key = site_section(statement, source, key, allow_ai)`; `findings = run_checks(...) + site_findings`.
  - `review_tag = f'{source["digest"][:12]}{photos_key[:8]}_{language}'` for the `opened_at` key and the `review_texts` tag; `cache_key = (source['digest'] + photos_key, language)`; pass `source['digest'] + photos_key` as the `cached_texts` digest.
  - Deferred minor #6: wrap `st.image` in `confirm_values` in `try/except Exception`, falling back to the caption.

- [ ] **Step 6: Run** `python -m pytest -q` — Expected: all PASS (365 old + new). Check `app.py` ≤ 500 lines.

- [ ] **Step 7: Commit** `feat: Phase 5 one-click site photo example and uploader`.

---

### Task 5: README + live check in the browser

**Files:**
- Modify: `README.md` (new section "## Phase 5 — billed vs built (site photos)" after the Phase 4 section)

- [ ] **Step 1: Write the README section**: the 2 checks, the one-click example, the file-name rule `<CODE>_<anything>.jpg`, limits (12 photos, 5 MB), "rough hint, not proof", never in the contractor email, regenerate with `python -m scripts.generate_site_photos`.
- [ ] **Step 2: Run the app** (preview_start with the Streamlit config in `.claude/launch.json`), open 🤖 AI Controller, click "▶ Try example: D5 + site photos". Expected: photo table with 7 rows, 2 site WARNINGs in Checks, memo warnings mention DEMO-EP-02 and DEMO-GC-01, email does not. Screenshot as proof.
- [ ] **Step 3: Run** `python -m pytest -q` — Expected: PASS.
- [ ] **Step 4: Commit** `docs: Phase 5 README section`.
