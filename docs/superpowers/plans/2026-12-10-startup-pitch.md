# Phase 6 — Startup pitch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a "📊 Portfolio & Risk" page (price benchmark across 4 synthetic projects + contractor risk score), then write the business plan (PDF) and 10-slide pitch deck (PPTX + PDF) for the AI Controller.

**Architecture:** New pure-Python `scripts/benchmark.py` reads `scripts.portfolio.generate()` (fixed seed, no DB) and a generated `contract/PORTFOLIO_PRICES.csv`. New `ui/portfolio_section.py` renders it; `app.py` only adds the radio entry and dispatch. Pitch documents live in `docs/pitch/`, built by `scripts/pitch_deck.py` (python-pptx, dev-only) and pandoc + headless Edge.

**Tech Stack:** Python 3.14 (`.venv`), Decimal, Streamlit + AppTest, pytest, python-pptx (dev only), pandoc, Edge `--print-to-pdf`, PowerPoint COM for PPTX→PDF.

**Spec:** `docs/superpowers/specs/2026-12-10-startup-pitch-design.md`

## Global Constraints

- Never edit `project_config.json`, `scripts/policy.py`, `scripts/decompte_extractor.py`, `scripts/portfolio.py`, `powerbi/expected_totals.json` or other `scripts/reports.py` RULE_FILES.
- `app.py` stays ≤ 500 lines (now 490); every file < 500 lines.
- Money is `Decimal`, rounded with `policy.amount`; no AI call on the new page.
- Label everywhere: **"Synthetic portfolio — generated, not real"** (`portfolio.LABEL`).
- Wording: "risk to watch / check first", never an accusation.
- Product name **"AI Controller"**; the ask is a **3-month pilot**; no raise amount.
- Excelium only as internship host; contact = name, LinkedIn, live demo link (no email/phone).
- Do not commit pre-existing changes in `outputs/*.xlsx`, `outputs/manifest.json`, `scripts/reports.py`, `screenshots/powerbi_1_live.png`, `docs/linkedin/`.
- python-pptx goes in `requirements-dev.txt` only, never `requirements.txt`.
- Commit as `git -c user.name=Aiz-commits -c user.email=312724055+Aiz-commits@users.noreply.github.com`, no Co-Authored-By trailer.

## Review Focus

1. A code with a price on fewer than 4 projects — the table shows a blank, median uses the prices present, no crash. → test in Task 1.
2. Corrupt/missing `PORTFOLIO_PRICES.csv` on the live app — the page shows a short error, other pages keep working. → test in Task 3.
3. A contractor with no decided statements (all pending) — "slow approvals" factor is 0, not a crash. → test in Task 2.
4. Ties in the top-2 reasons — deterministic order (factor table order). → test in Task 2.
5. Exactly +10.00 % above median is **not** flagged (strictly greater). → test in Task 1.

## Reference numbers (from `portfolio.generate()`, seed 2025)

| Contractor | Statements | With REVIEW | Gaps | Median days |
|---|---|---|---|---|
| Alpha Works (fictional) | 19 | 4 | 0 | 3.30 |
| Beta Build (fictional) | 6 | 2 | 1 | 5.77 |
| Gamma Infra (fictional) | 6 | 4 | 0 | 12.17 |

With the spec formula and the 3 planted price outliers: Alpha ≈ 10.5 (Low), Beta ≈ 45.5 (Medium), Gamma = 75 (High). No retune needed.

---

### Task 1: Synthetic project prices + price table

**Files:**
- Create: `scripts/benchmark.py`, `contract/PORTFOLIO_PRICES.csv` (generated), `tests/test_benchmark.py`

**Interfaces:**
- Produces:
  - `PRICES_FILE = ROOT / 'contract' / 'PORTFOLIO_PRICES.csv'`, `ABOVE_MARKET_PCT = Decimal('10')`, `PRICE_SEED = 2026`
  - `PLANTED_PRICES = {('DEMO SCHOOL S4', 'DEMO-EP-02'): Decimal('22'), ('DEMO BRIDGE B2', 'DEMO-VR-03'): Decimal('15'), ('DEMO SCHOOL S4', 'DEMO-GC-01'): Decimal('12')}`
  - `generate_prices(bpu: dict[str, BpuItem], projects=portfolio.PROJECTS, seed=PRICE_SEED) -> list[dict]` rows `{'Project', 'Code', 'Unit price HT'}` (Decimal), projects in `PROJECTS` order, codes in BPU order.
  - `load_prices(path=None) -> dict[tuple[str, str], Decimal]` (None → module `PRICES_FILE`, read at call time so tests can patch it); bad file → `ValueError`.
  - `price_table(prices, bpu) -> list[PriceRow]`; `@dataclass(frozen=True) PriceRow(code, designation, unit, prices: dict[str, Decimal|None], median: Decimal, pct_vs_median: dict[str, Decimal|None], flagged: frozenset[str])`.
  - CLI: `python -m scripts.benchmark --prices contract/PORTFOLIO_PRICES.csv`.
- Consumes: `bpu.load_bpu(BPU_FILE)`, `portfolio.PROJECTS`, `policy.amount`.

Algorithm (generate_prices): for each code, normal price = BPU price × `rng.uniform(0.95, 1.06)` rounded with `amount`, for each project in order (draw for every project, even planted ones, so the sequence is stable). Then for each planted (project, code): price = `amount(median(normal prices of the other 3 projects) × (1 + pct/100))`.
`pct_vs_median = amount((price − median) / median × 100)` where median is over all prices present for that code; flagged when `pct > ABOVE_MARKET_PCT` (strict).

- [ ] **Step 1: Write failing tests** in `tests/test_benchmark.py`:
  - `test_committed_prices_match_generator` — `load_prices()` == dict built from `generate_prices(load_bpu(BPU_FILE))`; failure message tells to rerun the CLI.
  - `test_32_rows_all_positive` — 4 × 8 rows, every price > 0.
  - `test_only_planted_cells_flagged` — `{(p, row.code) for row in table for p in row.flagged} == set(PLANTED_PRICES)`.
  - `test_pct_exact_decimal` — a hand-made 4-price row (100, 100, 100, 130) → median 100.00, pct 30.00 for the last, flagged.
  - `test_exactly_ten_percent_not_flagged` — (100, 100, 100, 110) → 110 not flagged.
  - `test_missing_price_is_blank` — drop one (project, code) from prices → that cell `None`, median from the other 3, no exception.
  - `test_bad_file_raises` — tmp CSV with price `abc` → `ValueError`.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_benchmark.py -q` → FAIL (module missing).
- [ ] **Step 3: Implement** the Task 1 parts of `scripts/benchmark.py` and the CLI; run the CLI to write `contract/PORTFOLIO_PRICES.csv` (`Unit price HT` as plain `123.45`).
- [ ] **Step 4: Run** the tests → PASS.
- [ ] **Step 5: Commit** `feat: Phase 6 synthetic project prices and price benchmark`.

### Task 2: Contractor risk score

**Files:**
- Modify: `scripts/benchmark.py`; Test: `tests/test_benchmark.py`

**Interfaces:**
- Consumes: `portfolio.generate()` → `(projects, statements, findings)` rows; `price_table` from Task 1.
- Produces:
  - `FACTORS = ('Statement errors', 'Missing statements', 'Prices above market', 'Slow approvals')`, `FACTOR_CAP = Decimal('25')`, bands: score ≤ 33 Low, ≤ 66 Medium, else High.
  - `@dataclass(frozen=True) RiskRow(contractor: str, score: Decimal, band: str, points: dict[str, Decimal], reasons: tuple[str, str])`
  - `risk_scores(generated=None, table=None) -> list[RiskRow]` sorted by score descending (defaults: `portfolio.generate()`, `price_table(load_prices(), load_bpu(BPU_FILE))`).
  - `benchmark_view() -> tuple[list[RiskRow], list[PriceRow]]` — the one call the UI makes.

Points (each `min(cap, …)`, rounded with `amount`): errors = share of statements with `review_count > 0` × 50; missing = 12.5 × Σ over its projects of `max(statement_number) − count`; prices = share of its price cells flagged × 100; slow = `max(0, median(days_to_decision of decided) − TARGET_DAYS) × 5`, 0 when nothing decided. Reasons: 2 factors with most points (ties keep `FACTORS` order), as sentences with real numbers, e.g. `"4 of 6 statements had errors needing review"`, `"1 statement number was never sent"`, `"2 of 8 prices are more than 10% above the median"`, `"Median approval time 12.2 days (target 5)"`. A factor with 0 points gives `"No issue found on <factor lower>"`.

- [ ] **Step 1: Write failing tests:**
  - `test_three_contractors_three_bands` — bands == `{'Gamma Infra (fictional)': 'High', 'Beta Build (fictional)': 'Medium', 'Alpha Works (fictional)': 'Low'}`; order Gamma, Beta, Alpha.
  - `test_points_capped_and_score_in_range` — every point 0 ≤ p ≤ 25; 0 ≤ score ≤ 100; score == sum(points).
  - `test_gamma_points` — Gamma: errors 25, missing 0, prices 25, slow 25 → 75.00.
  - `test_beta_has_one_gap` — Beta missing == 12.50.
  - `test_reasons_use_real_numbers` — Gamma reasons contain "4 of 6"; no reason contains "cheat", "fraud", "wrong".
  - `test_no_decided_statements_slow_is_zero` — generated rows with every `days_to_decision=None` → slow points 0 for all.
  - `test_tie_order_follows_factors` — Gamma reasons are errors then prices.
  - `test_deterministic` — two calls equal.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** in `scripts/benchmark.py`.
- [ ] **Step 4: Run** `tests/test_benchmark.py` → PASS.
- [ ] **Step 5: Commit** `feat: Phase 6 contractor risk score`.

### Task 3: Portfolio & Risk page

**Files:**
- Create: `ui/portfolio_section.py`, `tests/test_portfolio_app.py`
- Modify: `app.py` (radio list lines 31–32; dispatch near line 420)

**Interfaces:**
- Consumes: `benchmark.benchmark_view()`, `portfolio.LABEL`, `benchmark.ABOVE_MARKET_PCT`.
- Produces: `PORTFOLIO_PAGE = '📊 Portfolio & Risk'` and `portfolio_section()` in `ui/portfolio_section.py`.

Page order (spec 7.3): intro line → subheader "Contractor risk" + dataframe (Contractor, Score, Band, Why) with band colour via `Styler` → subheader "Price check" + dataframe (Item, Unit, one column per project with "4,950.00 (+22.0%)" style text, Median), flagged cells highlighted → expander "How the score is calculated" with the factor table text → caption with `portfolio.LABEL` + "A score says where to look first, not that anything is wrong." Wrap the body: `except (ValueError, OSError)` → `st.error('Portfolio data unavailable.')`.
`app.py`: add `PORTFOLIO_PAGE` after `CONTROLLER_PAGE` in the radio; dispatch `elif page == PORTFOLIO_PAGE: portfolio_section()` before the `saved_page` branch.

- [ ] **Step 1: Write failing tests** (AppTest, pattern of `tests/test_app.py::run_page`, `all_text` from `tests/test_controller_app.py`):
  - `test_portfolio_page_renders` — no `app.exception`; text contains "Contractor risk", "Price check", "Gamma Infra (fictional)", "High", "Synthetic portfolio — generated, not real".
  - `test_portfolio_page_bad_prices_file` — patch `scripts.benchmark.PRICES_FILE` to a tmp CSV with junk → error "Portfolio data unavailable." and no exception.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `ui/portfolio_section.py`, wire `app.py`; check `wc -l app.py` ≤ 500.
- [ ] **Step 4: Run** full suite `.venv/Scripts/python.exe -m pytest -q` → all pass (incl. `tests/test_app.py::test_pages_load`).
- [ ] **Step 5: Commit** `feat: Phase 6 Portfolio & Risk page`.

### Task 4: Screenshots

**Files:** Create `docs/pitch/img/{controller_result,bpu_findings,site_photos,portfolio_risk}.png`

- [ ] **Step 1:** Start the app locally via `.claude/launch.json` entry `streamlit` (`.venv/Scripts/python.exe -m streamlit run app.py --server.port 8501 --server.headless true`), open with `preview_start`.
- [ ] **Step 2:** Capture the 4 screens (example "D5 + site photos" for the first three; the new page for the last), saving PNGs.
- [ ] **Step 3:** Check each image shows "synthetic"/"DEMO" labelling. Commit `docs: Phase 6 pitch screenshots`.

### Task 5: Business plan

**Files:** Create `docs/pitch/business_plan.md`, `docs/pitch/pitch.css`, `docs/pitch/business_plan.pdf`

- [ ] **Step 1: Research** (web) Moroccan market facts, each with URL + access date: public investment budget (Loi de Finances 2026/2025), BTP sector size / share of GDP, number of construction companies, public procurement volume, payment-delay data. Competitors (generic construction software). Anything not found → Assumptions table.
- [ ] **Step 2: Write** `business_plan.md`: the 10 sections of spec 7.4 + Assumptions table + Sources; screenshots from Task 4; Phase 6 numbers taken from `benchmark_view()`. 6–8 pages.
- [ ] **Step 3: Build PDF:** in `docs/pitch`: `pandoc business_plan.md -s --css pitch.css --embed-resources -o business_plan.html`, then `msedge --headless --print-to-pdf=business_plan.pdf --no-pdf-header-footer business_plan.html`; delete the HTML.
- [ ] **Step 4: Check** the PDF pages: images show, tables fit, every market number sourced or "assumption". Commit `docs: Phase 6 business plan`.

### Task 6: Pitch deck

**Files:** Create `scripts/pitch_deck.py`, `tests/test_pitch_deck.py`, `docs/pitch/pitch_deck.pptx`, `docs/pitch/pitch_deck.pdf`; Modify `requirements-dev.txt` (+ pinned `python-pptx`)

**Interfaces:** `build_deck(out: Path) -> None`; CLI `python -m scripts.pitch_deck docs/pitch/pitch_deck.pptx`. Slide text lives in a module-level `SLIDES` tuple (title, ≤ 4 short bullets, optional image) — the 10 slides of spec 7.5, numbers consistent with the business plan.

- [ ] **Step 1:** Install python-pptx in `.venv`, pin it in `requirements-dev.txt`.
- [ ] **Step 2: Test** `test_deck_has_ten_slides` — build to tmp → 10 slides; slide 1 contains "AI Controller"; slide 9 contains "pilot"; no text contains "@". `pytest.importorskip('pptx')`.
- [ ] **Step 3: Implement** `scripts/pitch_deck.py` (16:9, one consistent theme, big titles, images scaled to fit). Tests → PASS.
- [ ] **Step 4: Build PPTX, export PDF** via PowerPoint COM (`SaveAs(..., 32)`).
- [ ] **Step 5: Check** PDF pages visually. Commit `docs: Phase 6 pitch deck`.

### Task 7: README + final checks

**Files:** Modify `README.md` (short "Phase 6 — Portfolio & Risk + pitch" section linking `docs/pitch/`).

- [ ] **Step 1:** Update README; run full suite → all pass; `git status` shows only intended files.
- [ ] **Step 2:** Commit `docs: README Phase 6`.
