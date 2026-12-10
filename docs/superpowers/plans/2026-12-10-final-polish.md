# Final polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Home page + 4-item menu + calmer AI Controller + one visual system + Phase 6 minor fixes, mobile-friendly.

**Architecture:** Streamlit stays. Theme in `.streamlit/config.toml`; one CSS block + small HTML helpers in `ui/style.py`; Home in `ui/home_section.py`; navigation in `ui/nav.py` (main radio `key='nav'`, second radio `key='nav_old'` for the 5 older pages). `app.py` keeps page bodies and dispatch.

**Tech Stack:** Streamlit 1.67 (theme `font`, `baseRadius`), pandas Styler, pytest + AppTest.

**Spec:** `docs/superpowers/specs/2026-12-10-final-polish-design.md`

## Global Constraints

- Never edit `project_config.json`, `scripts/policy.py`, `scripts/decompte_extractor.py`, other `scripts/reports.py` RULE_FILES, or `scripts/portfolio.py`.
- `app.py` ≤ 500 lines; every file < 500 lines; no new runtime dependency.
- Every number on Home is true: checks counted at run time (`len(CHECK_ORDER) + len(site_photos.TITLES)` = 14 today), "6 phases", "0 amounts computed by AI", "1 human approval on every decision". No test count, no social proof.
- The 6 phases are those of the README/pitch: 1 Controller, 2 PDF & photo reading, 3 Email + phone approval, 4 Price list (BPU), 5 Billed vs built, 6 Portfolio & Risk.
- Footer LinkedIn: https://www.linkedin.com/in/ilyass-aizzi/ (user's public profile, already in the pitch).
- Synthetic-data notice visible on every page (pill or caption). HTML only from our fixed strings.
- All existing widget keys unchanged (`ctrl_example*`, `ctrl_lang`, `ctrl_upload`, `ctrl_prev_upload`, `ctrl_privacy`).
- Commit as Aiz-commits (no Co-Authored-By); don't commit pre-existing `outputs/*`, `scripts/reports.py`, `screenshots/powerbi_1_live.png`, `docs/linkedin/`.

## Review Focus

1. Clicking "Try it now" twice / after already using the controller — lands on the controller with the D5 site example, no error. → Task 2 test.
2. Switching from an old page back to Home — second radio disappears, Home renders. → Task 1 test.
3. Narrow phone width — Home cards stack, nothing wider than the screen. → Task 4 visual check.
4. Theme font URL unreachable — falls back to sans-serif, page still renders. → Task 1 config.
5. Score at a band edge after rounding (33.4 → "33" → Low; 33.6 → "34" → Medium). → Task 3 test.

---

### Task 1: Theme, style helpers, navigation

**Files:** Modify `.streamlit/config.toml`, `app.py` (header/nav lines 27–36, dispatch ~420–445); Create `ui/style.py`, `ui/nav.py`; Modify `tests/test_app.py` (`run_page`); Test `tests/test_nav.py`.

**Produces:**
- `ui/nav.py`: `HOME='🏠 Home'`, `CONTROLLER_PAGE='🤖 AI Controller'` (moved from app.py), `OLDER='🗂️ Saved reports (older demo)'`, `OLD_PAGES=('Overview','Financial Audit','Technical Monitoring','Document Analysis','Report Center')`, `navigation() -> str` (renders the sidebar; returns HOME, CONTROLLER_PAGE, PORTFOLIO_PAGE or one of OLD_PAGES), `go_to(page)` (sets `st.session_state['nav']`, for `on_click`), `load_example(name, site=False)` (sets `ctrl_source` + `ctrl_site_example` exactly like app.py `set_source(..., True)`; app.py's buttons use it too).
- `ui/style.py`: `apply_style()`, `pill(text) -> str`, `card(title, body, icon='') -> str`, `stat(value, label) -> str`, `page_header(title, subtitle)`.

Theme: `primaryColor="#1D4ED8"`, `backgroundColor="#FFFFFF"`, `secondaryBackgroundColor="#F5F8FC"`, `textColor="#0F172A"`, Inter via Google Fonts with sans-serif fallback (if 1.67 rejects the syntax: `font="sans serif"`, ruling), `baseRadius="0.75rem"`. Remove the global `st.title` and blue DEMO banner; each page calls `page_header`; sidebar = brand line + synthetic pill.

- [ ] Step 1: tests `test_default_page_is_home` (no exception; text has "Check a public-works payment statement in seconds"), `test_old_pages_behind_older_entry` (radio[0]=OLDER → sidebar.radio[1].options == list(OLD_PAGES)), `test_back_to_home_hides_old_radio`. Update `run_page`: old page → radio[0]=OLDER, run, radio[1]=page, run.
- [ ] Step 2: run → FAIL. Step 3: implement (Home = headline stub). Step 4: full suite PASS; app.py ≤ 500 lines. Step 5: commit `feat: polish — theme, style helpers, 4-item menu`.

### Task 2: Home page

**Files:** Create `ui/home_section.py`, `tests/test_home.py`; Modify `app.py` dispatch.

**Produces:** `home_section()`, `home_stats() -> list[tuple[str, str]]`.

Sections: hero (pill "Student project · synthetic data", h1, one sentence, `st.button('▶ Try it now', key='home_try', type='primary', on_click=...)` → `load_example('DEMO_DP_N5.xlsx', site=True)` + `go_to(CONTROLLER_PAGE)`; `st.button('See the portfolio view', key='home_portfolio', on_click=go_to, args=(PORTFOLIO_PAGE,))`), stat row (4 stat cards from `home_stats()`), "How it works" (Read · Check · Decide), "What's inside" (6 phase cards), footer (business plan + deck PDFs on GitHub, LinkedIn, README) + synthetic caption.

- [ ] Step 1: tests `test_home_stats_are_true`, `test_home_renders_cards`, `test_try_it_now_opens_controller_with_example` (radio value == CONTROLLER_PAGE; text has "Checks" and "check this zone"), `test_try_it_now_twice`, `test_portfolio_button`.
- [ ] Step 2: FAIL. Step 3: implement. Step 4: full suite PASS. Step 5: commit `feat: polish — Home page`.

### Task 3: Calmer AI Controller + Phase 6 fixes

**Files:** Modify `app.py` controller top, `scripts/benchmark.py`, `ui/portfolio_section.py`; tests in `tests/test_benchmark.py`, `tests/test_portfolio_app.py`.

Controller: `page_header`; primary `ctrl_example_site` first; `st.expander('More examples (Excel, new layout, PDF, photo)')` with the other 4; upload + privacy visible; `st.expander('Options')` with `ctrl_lang` and `ctrl_prev_upload`. Keys unchanged.
Benchmark (only `scripts/benchmark.py` decides bands/flags; nothing else consumes them): `_band` on the score rounded to 0 dp (ROUND_HALF_UP); flag when the 1-dp % > 10; factor label 'Prices above the median'; `load_prices` uses `utf-8-sig`. Page: columns `Main reason` and `Also` instead of `Why`; HOW text updated.

- [ ] Step 1: tests `test_band_uses_shown_score`, `test_flag_uses_shown_pct` (110.04 → +10.0 → not flagged), `test_bom_file_loads`, `test_zero_statement_contractor` (score 0.00, Low, no error), `test_risk_columns_split`; update label expectations.
- [ ] Step 2: FAIL. Step 3: implement. Step 4: full suite PASS. Step 5: commit `feat: polish — calmer controller, Phase 6 fixes`.

### Task 4: Visual check + README

- [ ] Step 1: local app + Playwright screenshots at 1440×900 and 375×812 (Home, Controller top, Portfolio); fix overflow/spacing with CSS; tests still PASS.
- [ ] Step 2: README "Site tour" line; commit `docs: polish README + visual fixes`.
