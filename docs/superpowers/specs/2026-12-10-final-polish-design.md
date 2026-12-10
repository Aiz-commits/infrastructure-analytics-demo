# Final polish — simple, interesting, professional site — design

Date: 2026-12-10 · Branch: `feat/final-polish` (from main 085b678) · Status: draft, waiting for the user's approval

## 1. Intent and why

All 6 phases are built and live, but the site still opens on the **oldest** part of the project (saved-report charts)
and the real product, the 🤖 AI Controller, is the 6th of 7 menu items. Visitors from Excelium, Al Akhawayn and
LinkedIn must understand the project **in seconds** and try it in **one click**. The user's goals (2026-12-08):
simple to understand, interesting, professional design; flow as easy as a ChatGPT tool. The user asked for a
stronger visual design using 21st.dev references and the UI design skills, and handed the "how" to me
("do your best").

User picked **approach A** (home page + tidy menu, older pages kept but out of the way). After the polish comes a
"before → after" video and a final LinkedIn post, so the site must look good on a laptop **and** on a phone.

## 2. Goals

1. **New Home page** (first page a visitor sees), in the style of clean fintech landing pages (21st references:
   [Syntra Hero](https://21st.dev/@clevision/components/syntra-hero) for the hero + stat row,
   [Financial Platform Feature Grid](https://21st.dev/@uiable/components/block-feature-32) for the cards):
   - **Hero:** small pill "Student project · synthetic data"; headline *"Check a public-works payment statement in
     seconds."*; one sentence under it; primary button **"▶ Try it now"** (opens the AI Controller with the
     D5 + site photos example already loaded); secondary button **"See the portfolio view"**.
   - **Stat row (true numbers only):** e.g. "15+ automatic checks", "6 phases built", "446 tests", "0 amounts
     computed by AI". The builder counts the real numbers from the code and uses those.
   - **How it works:** 3 cards — Read · Check · Decide (same words as the pitch deck).
   - **What's inside:** 6 small cards, one per phase (title + one line + the page to open).
   - **Footer:** links to the business plan PDF and pitch deck PDF (GitHub), LinkedIn, the synthetic-data notice.
2. **Tidy menu:** sidebar = `🏠 Home`, `🤖 AI Controller`, `📊 Portfolio & Risk`, `🗂️ Saved reports (older demo)`.
   Choosing the last one shows a second small radio in the sidebar with the 5 old pages (Overview, Financial
   Audit, Technical Monitoring, Document Analysis, Report Center). Nothing is deleted.
3. **Calmer AI Controller page:** one primary button "▶ Try example: D5 + site photos" at the top; the other 4
   example buttons move into an expander "More examples (Excel, new layout, PDF, photo)"; the upload box stays
   visible; the previous-décompte uploader and the language picker move into an expander "Options". Results
   section unchanged. All widget keys unchanged.
4. **One visual system** (`ui/style.py`): theme colours in `.streamlit/config.toml` (navy text `#0F172A`, blue
   accent `#1D4ED8`, soft background `#F5F8FC`), Inter font via the theme if Streamlit 1.67 supports it (else the
   system sans), and one small CSS block: card style (white, 1px `#E2E8F0` border, 12 px radius, soft shadow),
   pill style, button radius, page max-width, hidden Streamlit footer. The big title + blue "DEMO VERSION" banner on
   every page are replaced by a slim header line per page and the small synthetic pill.
5. **Phase 6 deferred fixes:** band from the shown (rounded) score; red flag from the shown 1-decimal %;
   "Prices above market" → "Prices above the median"; `utf-8-sig` for the price file; test for a contractor with
   zero statements; the risk table "Why" column split into "Main reason" and "Also" so it is not cut on small
   screens.
6. **Works on a phone** (375 px): cards stack, buttons full width, no horizontal scroll on the Home page.

## 3. Non-goals

- No React / Next.js rebuild; no 21st.dev code is installed (it is React). 21st is a **visual reference** only.
- No change to checks, money logic, AI prompts, history, the email/phone automation or the Power BI files.
- No new runtime dependency in `requirements.txt`.
- No animations beyond Streamlit's own; no dark mode.
- The pitch PDFs are not redesigned here.

## 4. Anti-goals (a failure even if it "works")

- Fake social proof or invented numbers ("10K users", "4.9 rating"). Every number on Home must be true and
  traceable to the code or tests.
- The demo no longer making clear that all data is synthetic.
- Breaking the live site, any existing test, or the one-click example flow.
- Clutter coming back: more than one primary button per screen, long paragraphs on Home.
- Editing `project_config.json`, `scripts/policy.py`, `scripts/decompte_extractor.py`, or other
  `scripts/reports.py` RULE_FILES (manifest goes stale, 3 report pages error).

## 5. Constraints

- Streamlit 1.67; Streamlit Cloud deploy from `main`.
- `app.py` is 493 lines (limit 500): Home goes in `ui/home_section.py`, CSS in `ui/style.py`; navigation code may
  move to a small `ui/nav.py` to make room. Every file < 500 lines.
- Tests pick pages with `app.sidebar.radio[0].set_value(...)`: the shared helper `tests/test_app.py::run_page`
  is updated to the new menu (old pages: radio[0] = "Saved reports (older demo)", then radio[1] = the page).
- Do not commit the pre-existing changes in `outputs/*.xlsx`, `outputs/manifest.json`, `scripts/reports.py`,
  `screenshots/powerbi_1_live.png`, `docs/linkedin/`.
- Use `st.html` / `st.markdown(unsafe_allow_html=True)` only with our own fixed strings (no user text in HTML).

## 6. Approaches considered

- **A. Streamlit + theme + small CSS + HTML cards, styled after 21st references (picked, my call).** Keeps the
  live demo, the tests and the one-click flow; big visual gain for little risk.
- **B. New React/Next.js front-end with real 21st components, calling the FastAPI.** Most "designed" look, but a
  second deployment, a rewrite of every page, and the live demo and 446 tests would be at risk for weeks.
- **C. Theme colours only.** Safe but does not fix the first impression (old page first, crowded controller).

Menu structure: the user picked option A of the earlier question (Home + 3-item menu + older pages kept).

## 7. Details

- **"Try it now"**: sets the radio to `🤖 AI Controller` (via `st.session_state` on the radio key before rerun)
  and loads the D5 + site photos example exactly like the existing button (`set_source(...)` +
  `ctrl_site_example`). "See the portfolio view" switches to `📊 Portfolio & Risk`.
- **My call (navigation):** the main radio gets `key='nav'`; Home buttons use `on_click` callbacks that set
  `st.session_state['nav']` (and load the example) **before** the rerun, so the radio never fights the button.
- **My call (stat row):** only numbers that cannot drift or that are computed at run time: the number of automatic
  checks (counted from the code's check lists), "6 phases", "1 human approval on every decision", "0 amounts
  computed by AI". No test count (it changes every PR).
- Home text is short: hero ≤ 2 lines, each card ≤ 15 words.
- The phase cards link by button/label to the page where the phase is visible; phases with no page of their own
  (email automation, Power BI) say "see README" with a GitHub link.
- The pitch links point to `https://github.com/Aiz-commits/infrastructure-analytics-demo/blob/main/docs/pitch/...`.

## 8. Testing

- Home renders with no exception; contains the headline, the synthetic pill, 3 "how it works" cards and 6 phase
  cards; every stat number on Home matches a value computed in the test (no hard-coded marketing numbers).
- "Try it now" lands on the AI Controller with the D5 example result (Checks visible).
- Every old page still loads through the new menu (existing `test_pages_load`, updated helper).
- Controller: existing tests pass unchanged apart from the helper; the extra examples still work from the
  expander.
- Phase 6 fixes: one test each (band at 33.4 → shown 33 → Low; 10.04 % not red when shown "+10.0%"; BOM file
  loads; zero-statement contractor scores 0 with no crash).
- Visual check: screenshots of Home at 1440 px and 375 px, AI Controller top, Portfolio page.

## 9. Left to the builder

- Exact CSS values within the palette above, icon emoji choice, card wording (plain English, ≤ 15 words).
- Whether the stat row uses `st.metric` or HTML cards.
- Small layout choices on the AI Controller as long as keys and flow stay the same.
