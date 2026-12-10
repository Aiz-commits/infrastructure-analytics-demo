# Phase 6 — Startup pitch (portfolio benchmark + contractor risk + business plan) — design

Date: 2026-12-10 · Branch: `feat/phase6-startup-pitch` (from main 8fd0c38) · Status: draft, waiting for the user's approval

## 1. Intent and why

Phases 1–5 built a working AI Controller for **one** décompte at a time. Phase 6 turns the project into a
**startup pitch**: it shows what the same tool becomes across **many projects** (price comparison, contractor
risk), and writes the business case around it.

Three readers (the user's words):
1. **Excelium** (internship) — wants to see it really works.
2. **LinkedIn** — must get it in seconds; needs a visual.
3. **Al Akhawayn University** (the user's own university, English, American-style) — wants business thinking
   with honest numbers. Also useful later for the user's US master's application.

The user's rule: the pitch explains **the whole project (Phases 1–5) as one product**; the new page is just the
last piece. At the very end of all phases there is a separate polish round; everything made here must already
be correct and clear, so the polish only makes it prettier.

User picked approach **B** (small feature + pitch). Approved direction 2026-12-10.

**Name and ask (my calls; the user said "decide what's best", 2026-12-10):**
- Product name stays **"AI Controller"** — it matches the live site and the past LinkedIn posts.
- The ask is a **pilot**, not funding: "Looking for one public owner or engineering office (BET) to test the AI
  Controller on real décomptes for 3 months." So the plan has no raise amount and no use-of-funds; the 3-year
  plan is an illustrative scenario built from the Assumptions table, clearly labelled as such.

## 2. Goals

1. **New app page "📊 Portfolio & Risk"** (one page, simple like a ChatGPT tool, no uploads, no buttons needed):
   - **Price check table:** for each price-list item (the 8 `DEMO_BPU.csv` codes), the unit price paid on each
     of the 4 portfolio projects, the median, and each project's % vs the median. A price more than
     **+10 % above the median** is flagged "above market".
   - **Contractor risk score (0–100)** for the 3 fictional contractors, with a band (Low / Medium / High) and the
     top reasons in plain words.
   - The formula is shown on the page in a short expander. Every number comes from Python.
2. **Business plan** (English) as Markdown source + PDF: `docs/pitch/business_plan.md` → `docs/pitch/business_plan.pdf`.
3. **Pitch deck** (10 slides, English) as `docs/pitch/pitch_deck.pptx` + `docs/pitch/pitch_deck.pdf` (the PDF is the
   LinkedIn carousel), using real screenshots of the app (`docs/pitch/img/`).

## 3. Non-goals

- No database: the page is computed in Python from `scripts.portfolio.generate()` (fixed seed) + a new synthetic
  price file. It works offline and never depends on Neon.
- No Power BI change, no change to `scripts/portfolio.py` or `powerbi/expected_totals.json` (that file is a
  tested contract with the Power BI report).
- No AI on this page at all (no Gemini call).
- No login, company accounts, pricing page or fake "product" screens.
- No LinkedIn post or video in this phase (they come after the final polish, user's decision 2026-12-10).

## 4. Anti-goals (a failure even if it "works")

- A risk score worded as an accusation ("this contractor cheats"). Wording: "risk to watch", "check first".
- Real company names, real prices presented as real, or any real person's data. All bundled data is labelled
  **"Synthetic portfolio — generated, not real"**.
- Business-plan numbers with no source and no "assumption" label. Every market figure has a cited source
  (URL + date accessed); every guess is in an **Assumptions** table.
- Promising things the product does not do. The plan describes Phases 1–5 as built, and Phase 6 benchmark /
  risk as a demo on synthetic data.
- Clutter on the page (more than one table + one score list + one expander).
- Breaking anything existing: every current page, test and the manifest stay as today.

## 5. Constraints

- **Do not edit** `project_config.json`, `scripts/policy.py`, `scripts/decompte_extractor.py` or other
  `scripts/reports.py` `RULE_FILES` (manifest fingerprint goes stale, 3 report pages error, also live).
- `app.py` is 490 lines (limit 500): the page lives in a new `ui/portfolio_section.py`; `app.py` gets at most
  ~6 new lines (radio entry + dispatch). If that does not fit, move an existing block out to make room.
- Files under 500 lines. Python only computes; Decimal for money (`policy.amount`).
- Do not commit the pre-existing changes in `outputs/*.xlsx`, `outputs/manifest.json`, `scripts/reports.py`,
  `screenshots/powerbi_1_live.png`, `docs/linkedin/`.
- English for the page, plan and deck (the app's other pages are English; memo stays French as before).

## 6. Approaches considered

- **A. Business plan only** (PDF + deck, no code). Fastest, but nothing anyone can click; weak for Excelium.
- **B. Small feature + pitch** — one new page (price benchmark + risk score) + plan + deck with real screenshots.
  Proof and story support each other. **Picked by the user.**
- **C. Full fake SaaS** (login, accounts, pricing). Much work, against the "simple" goal, looks like pretending.

## 7. Design

### 7.1 Synthetic project prices — `contract/PORTFOLIO_PRICES.csv` (generated, committed)

- Columns: `Project,Code,Unit price HT`. 4 projects × 8 codes = 32 rows.
- Generated by `python -m scripts.benchmark --prices contract/PORTFOLIO_PRICES.csv` from `DEMO_BPU.csv` unit
  prices × a seeded factor in **[0.95, 1.06]**, rounded to 2 decimals, plus **3 planted outliers** (fixed, readable
  in one place like `portfolio.PLANTED`):
  - `DEMO SCHOOL S4` / `DEMO-EP-02` (manholes) **+22 %**
  - `DEMO BRIDGE B2` / `DEMO-VR-03` (asphalt) **+15 %**
  - `DEMO SCHOOL S4` / `DEMO-GC-01` (kerbs) **+12 %**
- **My call (builder check):** an outlier % is measured against the **final median of the other 3 projects**
  for that code: generate the 3 normal prices first, then set the outlier = their median × (1 + %). So +12 % shows
  as ≥ +10 % above the median and is flagged; normal prices (≤ 6 % spread) never are.
- **My call:** the planted outliers (this file is new data, not `portfolio.py`) may be moved or one added so the
  3 contractors land in 3 different bands; record the final list in `benchmark.PLANTED_PRICES`.
- A test regenerates it and asserts the committed file is identical (same pattern as `expected_totals.json`).

### 7.2 Logic — new `scripts/benchmark.py` (pure Python, no Streamlit, no AI)

- `price_table(prices, bpu)` → one row per code: designation, unit, price per project, median, % vs median per
  project, flagged cells (> +10 %). Threshold constant `ABOVE_MARKET_PCT = 10`.
- `risk_scores(portfolio_rows, price_rows)` → one row per contractor: score, band, the 4 factor points, top 2
  reasons as sentences. Inputs come from `portfolio.generate()` and the price table.

**Risk score = sum of 4 factors, 0–25 points each (capped):**

| Factor | Measure (per contractor, all its projects) | Points |
|---|---|---|
| Statement errors | share of its statements with ≥ 1 REVIEW finding | share × 50, cap 25 (50 % → 25) |
| Missing statements | statement-number gaps (a number never sent) | 12.5 per gap, cap 25 |
| Prices above market | share of its price cells flagged > +10 % | share × 100, cap 25 (25 % → 25) |
| Slow approvals | median days submitted → decision vs target 5 days (`portfolio.TARGET_DAYS`) | 0 if ≤ 5; (median − 5) × 5, cap 25 |

Bands: **0–33 Low**, **34–66 Medium**, **67–100 High**. Reasons: the 2 factors with most points, as sentences
with the real numbers (e.g. "3 of 6 statements had errors needing review"). The exact scaling numbers are the
builder's/plan's to tune **only** so that the 3 fictional contractors land in 3 different bands with the planted
data — record the final numbers in the module and on the page.

Note on "slow approvals": in the simulation the delay follows the contractor's file quality
(`Project.speed_days`), so it is fair to count. The page says this is a demo assumption.

### 7.3 UI — new `ui/portfolio_section.py`

Order on the page:
1. One line: what this page is ("What the AI Controller shows a client with many projects. Synthetic data.").
2. **Contractor risk** — 3 rows: contractor, score, band (coloured), top reasons.
3. **Price check** — the table; flagged cells highlighted, % shown.
4. Expander "How the score is calculated" — the factor table above, in plain English.
5. Caption: "Synthetic portfolio — generated, not real. A score says where to look first, not that anything is wrong."

### 7.4 Business plan — `docs/pitch/business_plan.md` → PDF

Sections: 1 Summary · 2 Problem (manual décompte checking in Moroccan public works: slow, error-prone) ·
3 Solution (Phases 1–6, what each does, with 1 screenshot) · 4 Market (Morocco public investment / public works
spending, number of public buyers and contractors — **sourced**) · 5 Customers (public owners, engineering
offices/BET, large contractors) · 6 Business model & pricing (assumption: subscription per active project per
month) · 7 Competition (generic construction software vs. this décompte-specific tool) · 8 Costs & 3-year plan
(small table, every input in an **Assumptions** table) · 9 Risks & how they are handled (AI errors → Python
checks + human approval; data privacy; adoption) · 10 Team & next steps · Sources.
Length: ~6–8 pages. Market facts come from web research during execution, each with URL + access date.

### 7.5 Deck — `docs/pitch/pitch_deck.pptx` + PDF

10 slides: Title · Problem · Solution · Demo (screenshots) · How it stays safe (Python computes, human
approves) · Portfolio & Risk (new page) · Market · Business model · Plan & ask (the pilot) · Thank you / contact + demo link.
Clean, one idea per slide, few words. Square-friendly layout is not required; 16:9 is fine for the LinkedIn PDF
carousel.

### 7.6 Screenshots

**My call — public details:** Excelium may be named as the internship host (the user named it publicly in the
Phase 2.5 LinkedIn post); never as a customer or pilot partner without its OK. The contact slide shows the user's
name, LinkedIn and the live demo link only — no email or phone.

Taken from the local app with the built-in browser at 150 % zoom (see memory linkedin-video-tips): Controller
result, BPU findings, site photos, Portfolio & Risk page. Saved in `docs/pitch/img/`.

## 8. Testing

- `tests/test_benchmark.py`: price file regenerates identical; 3 planted outliers flagged and nothing else;
  median/% maths exact (Decimal); risk factors capped 0–25; scores in 0–100; 3 contractors in 3 different bands;
  reasons mention real numbers; deterministic.
- A Streamlit smoke test like the existing ones (page renders with no error, shows the label).
- Full suite stays green (currently ~425 tests).

## 9. Left to the builder

- Exact colours/formatting of the table highlight; exact wording of reasons (plain English, non-accusing).
- Deck visual style (simple, consistent; the final polish may restyle).
- Which tool makes the PDF/PPTX (repo has no tool yet; use the available pdf/pptx skills or python-pptx in dev
  requirements only — never in `requirements.txt` for the live app).
- Where in the sidebar the new page sits (after "🤖 AI Controller" is the default).
