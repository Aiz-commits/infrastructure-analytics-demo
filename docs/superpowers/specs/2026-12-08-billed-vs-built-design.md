# Phase 5 — Billed vs built (site photos) — design

Date: 2026-12-08 · Branch: `feat/phase5-billed-vs-built` (from main b991265) · Status: approved by the user 2026-12-08

## 1. Intent and why

Phases 1–4 check the **paperwork**: the arithmetic, retention, VAT, continuity, and (Phase 4) prices and
quantities against the contract price list (BPU). A décompte can pass all of that and still **bill work that is
not built yet**. Phase 5 adds site photos: for each billed line, is there a photo, and does the photo roughly
show the progress that is billed? The goal is to tell the controller **which zone to go and look at first**.
It never proves anything and never changes an amount.

It is also the most visual phase so far, so it makes a strong LinkedIn demo (internship project, synthetic data
only).

## 2. Goals

1. **Missing photo:** every billed line (month quantity > 0) with a BPU code must have at least one site photo.
   Python checks this. No AI.
2. **Rough visible progress:** Gemini looks at each photo and gives one rough observation:
   - unit items (BPU unit `U`, e.g. manholes): a **count** of what it sees;
   - length/area/volume items (`ml`, `m2`, `m3`): the **% of the zone that looks done**.
3. **Compare in Python:** put the observation next to what is billed (cumulative quantity, or cumulative ÷
   contract quantity as a %). Flag only **big** gaps where more is billed than seen, as **"check this zone"**.
4. Show it in the Streamlit AI Controller page: a site-photo table and findings in the checks list and memo.
5. A bundled D5 photo set with **2 planted problems**, for tests and the demo video.

## 3. Non-goals

- No photo checks in the email inbox, the API, the agent (`scripts/agent.py`) or the phone review page. Streamlit
  only. (A later phase can add them.)
- No photo date check: the décompte has no date or period field.
- No GPS, no EXIF reading, no "is this photo from this site" check.
- No PDF or photo décomptes: site checks need the line table, which is only read from Excel (Phase 4 rule).
- No storing of photos: they stay in the session's memory, like uploaded décomptes.

## 4. Anti-goals (a failure even if it "works")

- The AI computing or changing any money amount, or a photo gap turning into a DH figure.
- A photo finding written as proof or accusation ("the contractor over-billed"). Wording is always
  "check this zone" / "à vérifier sur site".
- Photo findings in the **contractor email**. A rough photo guess is not something to send to the contractor.
- Flagging small differences. The AI reading is rough; only big gaps count.
- Seeing *more* than billed raised as a problem (that is not over-billing).
- Breaking existing behaviour: with no photos attached, the page, checks, memo, history and tests are exactly as
  today.
- Real photos, real sites or real companies in the bundled data.

## 5. Constraints

- **Do not edit** `project_config.json`, `scripts/policy.py`, `scripts/decompte_extractor.py` or any other
  `scripts/reports.py` `RULE_FILES` file: the `outputs/manifest.json` fingerprint goes stale and 3 report pages
  error (also live). Thresholds live in the new module.
- `app.py` is 480 lines (limit 500): the Phase 5 UI goes in a new `ui/site_section.py`; `app.py` gets only a few
  lines.
- Files under 500 lines.
- Gemini model and wrapper as today (`scripts/llm.py`, `ask_json_file`); every AI failure means "no reading",
  never a crash.
- Synthetic data only. Every bundled image carries the banner **"SYNTHETIC SITE VIEW — DEMO"**.
- Do not commit the pre-existing changes in `outputs/*.xlsx`, `outputs/manifest.json`, `scripts/reports.py`,
  `screenshots/`.

## 6. Approaches (decided)

| # | Approach | Trade-off |
|---|---|---|
| 1 | Photo coverage only (Python: every billed line has a photo) | Safe and simple, but says nothing about progress. |
| 2 | AI estimates the built quantity and the app compares it with the bill | Impressive, but the AI is in effect measuring the work — too much trust in a rough guess; risks a "proof" reading. |
| **3** | **Python coverage check + AI rough visible progress per photo, flagged only as "check this zone"** | **Picked by the user (2026-12-08).** Useful signal, human stays the judge, AI never touches money. |

## 7. The design

### 7.1 Photos in, tagged by filename (my call)

- A photo belongs to a BPU code by its **file name**: `<CODE>_<anything>.<jpg|jpeg|png>`, e.g.
  `DEMO-EP-02_manholes_north.jpg`. Match is case-insensitive on the code part (everything before the first `_`).
- Several photos per code are allowed. A photo whose code is not a billed line is listed as "not matched" in the
  table, with no finding.
- Upload limits (my call): at most **12 photos**, each at most **5 MB**, must open as an image with Pillow.
  Bad files are listed and ignored, never crash the page.
- Why filename tagging: no extra form to fill, and it is how site teams often name photos. Reading the code from
  the image itself is left out (more AI, more errors).

### 7.2 New module `scripts/site_photos.py` (pure logic + AI read)

- `photo_code(file_name) -> str | None`
- `read_photo(data, mime_type, item, api_key, ask=llm.ask_json_file) -> Observation | None`
  - Prompt gives the BPU code, designation and unit, and asks for **one** rough observation. It must not
    compute money and must answer `null` when unsure.
  - JSON schema: `{"kind": "count" | "percent", "value": number | null, "note": short string}`.
  - Python validates: `kind` must match the unit (`U` → count, `ml/m2/m3` → percent); count is a whole number
    ≥ 0; percent is 0–100. Anything else → no reading (never guessed or fixed).
- `check_site(statement, photos, observations, items) -> [Finding, Finding]`, always two findings, in this order:

| id | Title | Severity rule |
|---|---|---|
| `site_photo_missing` | Every billed line has a site photo | `WARNING` when ≥ 1 billed line (month qty > 0, code in BPU) has no photo; evidence lists the codes. `OK` otherwise. |
| `site_progress` | Billed progress matches the site photos | `WARNING` when ≥ 1 zone has a big gap (7.3); evidence lists each zone, e.g. `DEMO-EP-02: billed 27 U, photo shows about 20 — check this zone`. `OK` when every read zone is fine. `SKIPPED` when no photo could be read. |

- Findings have **no amounts and no difference** (`amounts={}`, `difference=None`).
- Severity is **WARNING, not REVIEW**: so it lands in the memo's "Warnings" part and **not** in the contractor
  email (the email lists REVIEW only — existing rule in `scripts/ai_writer.py`). It also does not change the
  "needs review" count.
- `site_rows(...)` → one row per photo for the Streamlit table: file, code, designation, billed (cumulative qty
  or %), AI saw, status (`OK` / `check this zone` / `no reading` / `not matched`).

### 7.3 "Big gap" rules (my call; constants at the top of `scripts/site_photos.py`)

Only flagged when **billed is more than seen**:

- **Count (`U`):** billed cumulative − seen ≥ **max(3, 20 % of billed cumulative)**.
  D5 manholes: 27 − 20 = 7 ≥ max(3, 5.4) → flagged.
- **Percent (`ml/m2/m3`):** billed % (cumulative ÷ contract qty × 100) − seen % ≥ **25 points**.
- Several photos of one code (my call, after the builder check): each photo may show a different part of the
  site. **Counts are added up** across photos (two photos of 10 manholes = 20 seen). **Percent uses the highest**
  reading. Both choices lean toward fewer false flags: overlapping photos can only make "seen" bigger.
- The percent prompt asks for the share of the **whole work item** that looks done, not just what is in frame,
  so it compares with cumulative ÷ contract quantity.
- Why these numbers: the AI reading is rough; a gap must be clearly bigger than reading noise before a human is
  sent to site.

### 7.4 Where it shows (Streamlit only)

- New `ui/site_section.py`, called from `controller_page()` right **after "Values read" and before the Checks
  table** (my call, after the builder check), only when the statement has BPU lines. That way the site findings
  appear in the Checks table and the step icons, not only in the memo:
  - **One-click example (user's choice, 2026-12-08):** a new button next to the other examples,
    **"▶ Try example: D5 + site photos"**. One click loads DEMO_DP_N5.xlsx **and** attaches the bundled photo set,
    so the checks, the photo table and both warnings appear at once (ChatGPT-simple: one way in, one answer out).
    The bundled photos are only ever attached to the DEMO_DP_N5 workbook (matched by its file digest): the saved
    answers only make sense against D5's quantities. The plain "Try example: DEMO_DP_N5" button stays as today
    (no photos);
  - a small "📷 Site photos (optional)" uploader (multiple files) for people who want to try their own photos;
  - the site table (7.2) and a one-line caption: "Rough AI reading — a hint where to look, not proof."
- When photos are attached, the two site findings are **appended** to `findings` before the memo, the
  approve/reject step and the history save. Without photos nothing is appended (today's behaviour exactly).
- **Cache key:** the memo/email cache and the review keys today use the décompte digest + language. With photos
  they must also include a digest of the photo set, or a stale memo would be shown after adding photos.
- **A new photo set = a new review** (my call). Approving D5, then adding photos, then approving again saves two
  history rows, the same as reviewing two versions of a file today. The `opened_at` key (time to decision) also
  includes the photo-set digest, so the clock restarts with the new evidence.
- AI use (my call):
  - **Bundled example photos** always use their saved answers (`<photo>.answer.json`), no AI call: stable demo,
    no quota use. Read method shown as "AI vision (saved)".
  - **Uploaded photos** go to Gemini only when the privacy box is ticked and a key is set, one call per photo,
    counted against the existing session AI limit (`AI_CALL_LIMIT = 10`). Photo reads **always leave 1 call for
    the memo** (my call): they stop once only one call is left. Over the limit or AI off → "no reading" rows and
    `site_progress` SKIPPED if nothing could be read. Results cached per photo digest.
- **Email guard** (my call, after the builder check): the prompt already tells the AI to put only REVIEW items in
  the email. On top of that, Python checks it: when site findings are present and the AI email contains site
  wording (`photo`, `check this zone`, `à vérifier sur site`), the AI email is dropped and the template email is
  used (the template only lists REVIEW). This goes in `write_texts` in `scripts/ai_writer.py`, with tests.
- **Memo:** WARNING findings already go to the memo. Add French titles for the two ids in `TITLES_FR`
  (`ai_writer.py` is not a RULE_FILE), and make the evidence (zone list) show in both languages, like BPU lines.
  The AI memo number check must accept the numbers in the site evidence (they come from the findings JSON).
- **History (Neon):** findings are saved as today. Add a group in `CHECK_GROUP_SQL`
  (`scripts/history.py`): `WHEN {col} LIKE 'site%' THEN 'site photos'`. No new columns.

### 7.5 Example data — D5 site photo set

- Generator: `scripts/generate_site_photos.py` (Pillow, by code). Draws simple top-down site sketches: a road or
  trench with a done part and a not-done part, or a row of manhole circles to count. Each image has the banner
  "SYNTHETIC SITE VIEW — DEMO" and the BPU code.
- Output: `controller_examples/site_photos/` with one image per code + `.answer.json` saved answers.
- D5 has 8 billed lines. The set has 7 photos:

| Code | Billed cumulative | Drawn | Result |
|---|---|---|---|
| DEMO-VR-01 excavation | 1050/1200 m3 = 88 % | ~85 % | OK |
| DEMO-VR-02 foundation | 870/900 m3 = 97 % | ~95 % | OK |
| DEMO-VR-03 asphalt | 3660/6000 m2 = 61 % | ~60 % | OK |
| DEMO-EP-01 storm pipes | 750/800 ml = 94 % | ~90 % | OK |
| **DEMO-EP-02 manholes** | **27 U** | **20 manholes** | **check this zone** (planted 1) |
| DEMO-EU-01 waste pipes | 600/650 ml = 92 % | ~90 % | OK |
| DEMO-EU-02 chambers | 19 U | 19 chambers | OK |
| **DEMO-GC-01 kerbs** | 1270/2400 ml | **no photo** | **missing photo** (planted 2) |

- Manholes also keep their Phase 4 REVIEW (27 > contract 25), so the demo shows paper and site flags together.

### 7.6 Tests (TDD)

- `tests/test_site_photos.py`: filename tagging; observation validation (wrong kind, out-of-range, null,
  non-numbers); gap rules at and around the thresholds; highest-reading rule; billed-less-than-seen not flagged;
  missing-photo rule (month qty 0 not required); no amounts on findings; SKIPPED when nothing readable; the D5 set
  with saved answers gives exactly the 2 planted flags.
- AI is faked in tests (no network), like Phase 2.
- Existing test suite (365 tests) must still pass unchanged.

## 8. Success looks like

1. One click on "Try example: D5 + site photos": the site table shows 7 photos, the checks
   show 2 site WARNINGs (manholes zone, kerbs missing photo), the memo lists them under warnings, and the
   contractor email does not mention them.
2. Without photos, everything is exactly as before.
3. All tests pass; CI green; the live app works after merge.

## 9. Left to the builder

- Exact drawing style of the synthetic images (keep them clearly fake and readable for Gemini).
- Exact prompt wording and table column names.
- How the photo-set digest is built for the cache key.
- Where the "AI limit reached" message for photos is shown.
