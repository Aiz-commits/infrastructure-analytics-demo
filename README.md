# AI Controller — public-works payment checks (demo)

**Live demo:** <https://infrastructure-analytics-demo-4mfqpmmrpqmf9hamcevdrf.streamlit.app/> · Business plan and pitch
deck: [`docs/pitch/`](docs/pitch/)

> **All data here is synthetic.** Every company, project, statement, photo and amount was generated for this demo.
> It is a student portfolio project, not a production financial approval system.

## Why I built this

Paying a bill means trusting it. But a bill does not always match the work that was agreed or done: a number is
mistyped, something is forgotten, nobody has time to check every line, and sometimes too much is billed. Often nobody
notices until the money is paid. Anyone who funds or manages projects, public or private, needs to know that each bill
matches the work actually done.

I built this project over the past few months, during my internship at Excelium, a construction company working on
pipes, water networks, sanitation and roads. My goal is a tool people can trust: it checks every number, shows where
each problem is, and leaves the decision to a person. It is not there to accuse anyone. Clear checks protect the one
who pays and the contractor who bills correctly.

## The problem

On a public-works contract, the contractor sends a monthly payment statement (*décompte*): works done, previous
total, 10 % retention, 20 % VAT, amount to pay. A controller checks it by hand, often in Excel, under time pressure.
Small errors slip through — a VAT line 1,000 DH too high, a previous total that does not match last month, a unit
price above the contract, manholes billed that are not built yet. Each one is real money.

## What it does

The AI Controller reads the statement, runs every rule in Python, says exactly what needs review (with the cell or
line), drafts the audit memo and the contractor email, and **waits for a human to approve or reject**.

```mermaid
flowchart LR
    A["Décompte<br/>Excel · PDF · phone photo"] --> B["READ<br/>AI locates the values<br/>human confirms"]
    B --> C["CHECK<br/>13 rules in Python<br/>VAT · retention · continuity<br/>price list · site photos"]
    C --> D["EXPLAIN<br/>AI drafts memo + email<br/>every number re-checked"]
    D --> E["DECIDE<br/>human approves or rejects<br/>web or phone"]
    C -. no AI .-> F["Portfolio & Risk<br/>prices vs median<br/>contractor score 0–100"]
    E --> G[("SQL memory<br/>Postgres")]
    G --> H["Power BI<br/>dashboard for managers"]
```

**The AI never computes money.** It only (1) finds where the values are and (2) writes the text. Python does every
calculation with `Decimal`, and a guard rejects any AI text whose numbers are not in the findings.

## The whole project

| Part | What it does, in plain words | Built with |
|---|---|---|
| **Reading** | Reads a statement from Excel, PDF or a phone photo. A human confirms every value the AI located. | Python, Gemini |
| **Checks** | Recalculates VAT, retention, totals and the link with last month's statement, and points to the exact cell. | Python (`Decimal`) |
| **Price list** | Compares each line with the contract: a price 5 % too high, a quantity above the contract. | Python |
| **Billed vs built** | Compares the bill with site photos: 27 manholes billed, about 20 visible → "check this zone". | Gemini + Python |
| **Memo and email** | Drafts the audit memo and the contractor email, in French or English. A human approves or rejects. | Gemini + Python guard |
| **SQL memory** | Saves each approve/reject decision on the demo examples in an online database, so the history survives a restart. | SQL, Postgres (Neon) |
| **Power BI dashboard** | Shows managers what is billed vs the contract, where the problems are and how long decisions take. | Power BI, DAX, SQL views |
| **Email to phone** | A statement arrives by email, is checked, and sends a phone alert; the reviewer approves with a PIN. Runs on a local PC. | n8n, FastAPI, Gemini |
| **Portfolio & Risk** | Compares prices across projects and gives each contractor a 0–100 risk score. | Python |

### For managers: the Power BI dashboard

Four pages, fed by SQL views. The two below use the synthetic portfolio (4 projects, 31 statements).

| Billed vs contract | Where the problems are |
|---|---|
| ![Power BI: contract value and billed amount by project](screenshots/readme_powerbi_overview.png) | ![Power BI: findings by contractor and amount](screenshots/readme_powerbi_findings.png) |

Open it: [PDF](powerbi/infrastructure_dashboard.pdf) · [Power BI file](powerbi/infrastructure_dashboard.pbix) ·
[how it is built](powerbi/README.md)

## Tested on planted problems

The synthetic portfolio (4 projects, 31 statements) has errors planted on purpose. The same checks the app uses
catch them; the numbers below are counted by `scripts.benchmark.planted_results()` and shown on the Home page.

| Test | Result |
|---|---|
| Planted statement errors (VAT, retention, continuity, cumulative, TTC, a missing statement) | **10 / 10 caught** |
| Planted overpriced items (+22 %, +15 %, +12 % vs the median) | **3 / 3 flagged**, no other price flagged |
| Clean statements wrongly flagged | **0 of 22** (plus 1 expected knock-on flag on the statement right after a planted error) |
| One-click example D5 | 4 planted problems in the statement + 2 in the site photos, all shown |

These are synthetic tests of the rules, not a measure of accuracy on real statements. The code itself has more than
460 automated tests, run on GitHub at every change.

## Screenshots

| Home | The answer first | Every check, with its cell |
|---|---|---|
| ![Home page](screenshots/app_home.png) | ![Problems found summary](screenshots/app_summary.png) | ![Checks table](screenshots/app_checks.png) |

| Portfolio: price check | On a phone: summary | On a phone: checks |
|---|---|---|
| ![Price check across projects](screenshots/app_portfolio.png) | ![Phone summary](screenshots/app_phone_summary.png) | ![Phone check cards](screenshots/app_phone_checks.png) |

## Try it

Open the live demo and click **▶ Try it now**: it loads a synthetic statement with site photos and shows the
problems found in a few seconds. **More examples** has the same statement as a new Excel layout, a PDF and a phone
photo.

## Run locally

Supports Python **3.12–3.14**, including the existing Streamlit deployment’s Python 3.14 runtime.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --only-binary=:all: -r requirements.lock
streamlit run app.py
```

No key is needed: without one the app runs in **template mode** (examples use saved AI answers, the memo uses a
template, every check still runs). Optional keys go in `.streamlit/secrets.toml` (git-ignored): `GEMINI_API_KEY`
for live AI, `DATABASE_URL` for the public history. Run the tests with `python -m pytest`.

## Limits (read this before trusting it)

- **Synthetic only.** The rules (20 % VAT on net, 10 % retention, the price list) are demo settings, not legal or tax
  advice, and the examples were generated for the demo.
- **AI is for the built-in examples only.** In the public demo, a file you upload is read by Python only (standard
  Excel layout) and never sent to an AI service; PDF and photo reading runs on the bundled examples. The live AI uses
  Google Gemini's free tier.
- **AI readings can be wrong.** Values read by AI must be confirmed by a human before any check runs; site-photo
  readings are a hint ("check this zone"), never proof, and never go into the contractor email.
- **No accounts or audit-grade storage.** No login, no access control, no certified archive. A real deployment needs
  its own security, retention and legal review.
- **Free hosting.** The app may sleep; the first visit can take a minute to wake it.

---

## Details

`requirements.txt` pins the direct runtime dependencies. `requirements.lock` pins
the resolved Linux runtime dependencies, tested on Python 3.12 and 3.14. Other platforms may add platform-specific dependencies. The repository contains regenerated reports so rebuilding is only necessary after
changing source statements, technical input, calculation code or project configuration.

### Pages and data separation

The menu has four entries:

- **🏠 Home:** what the project does, with a one-click **▶ Try it now**.
- **🤖 AI Controller:** reads one new statement (Excel, PDF or photo), checks it, drafts an audit memo and
  contractor email, and waits for a human Approve/Reject (see below).
- **📊 Portfolio & Risk:** price comparison across projects and a contractor risk score (Phase 6).
- **🗂️ Saved reports (older demo):** the first version of the project, five pages:

- **Overview:** saved synthetic financial totals, ordered numerically by statement.
- **Financial Audit:** saved continuity and arithmetic checks; only explicit `OK`
  statuses pass. Empty, missing and unknown statuses never constitute success.
- **Technical Monitoring:** quantity arithmetic, contract quantity screening and
  explicitly explained illustrative manual review flags.
- **Document Analysis:** session-only preview and validation of uploaded XLSX files.
  Uploads are not saved to disk, cached globally, sent to AI services or included
  in saved demo reports. Choose the worksheet to use for both preview and single-file
  analysis. Multi-file analysis requires one unambiguous supported DP sheet per file.
- **Report Center:** downloads saved synthetic reports with validated provenance.

Saved reports are deliberately separate from uploaded analysis. The app displays
their generation time and rule version. Every saved report has a `Metadata` sheet;
`outputs/manifest.json` records source, rule and report SHA-256 hashes. Changed,
missing or stale source/report files prevent saved results from being presented
as verified. Upload analysis remains available if saved reports are missing.
This is a consistency check, not a digital signature or evidence of authenticity.

## AI Controller

An AI controller that reads construction payment statements, checks them with Python,
and drafts the audit memo and contractor email for human approval.

- **The AI never calculates.** Every check is Python with `Decimal` and the rules in
  `project_config.json`. Gemini only (1) names the cells that hold each value in an
  unknown layout, and (2) writes the memo and email from the list of findings.
- **Trace rule:** Python reads every AI-located cell itself. Empty or non-numeric
  cells become "not found", never guessed. AI-read values must be confirmed by a human
  before any check runs.
- **Number guard:** every number in the AI text must match a number in the findings;
  otherwise it retries once, then falls back to template text.
- **Human in control:** nothing is emailed. Approve gives a memo `.md` and email `.eml`
  to download, and adds a row to the session audit trail.
- **Privacy:** only the bundled synthetic examples use AI (Google Gemini). In the public demo a visitor's upload
  is Excel only, read by Python, and never sent to an AI service; use synthetic files only.
- **PDFs and photos (Phase 2):** the controller now reads PDFs and phone photos too,
  and tells you which numbers it read itself and which ones a human must confirm.
  - *Digital PDF:* Python extracts the text and numbers every amount; Gemini only says
    which numbered amount is which field. Values show as "PDF text (AI located)", each
    traced to its page and line, with a label check against the line or column header.
  - *Photo or scanned PDF:* Gemini transcribes the printed amounts and labels; Python
    parses them. Values show as "read by AI from image", the picture is shown next to
    them, and nothing is checked until you click **Confirm values**.
  - *Examples:* **More examples → ▶ PDF** and **▶ Phone photo** call Gemini live. With
    no key, after the session limit, or if the call fails, they use a saved example answer
    (badge: "Saved AI answer for this example (AI offline right now)") that goes through the same Python checks.
    PDF and photo reading is not offered for your own files in the public demo.
- **Limits:** `.xlsx` up to 2 MB, first sheet, max 2,000 non-empty cells sent to AI;
  PDF up to 2 MB and 3 pages; JPEG/PNG up to 5 MB. 10 AI calls per browser session,
  results cached per file and language.
- **Key:** put `GEMINI_API_KEY = "..."` in `.streamlit/secrets.toml` (git-ignored) or in
  Streamlit Cloud → Settings → Secrets. No key = "AI offline — template mode".
- **Examples:** `controller_examples/` (not `demo_decomptes/`, so saved reports do not
  change). Rebuild with `python generate_demo_decomptes.py --controller-dir`.
  `DEMO_DP_N5.xlsx` has two planted problems: a 12,300.00 DH continuity gap with D4,
  and VAT 1,000.00 DH above 20% of net. `DEMO_DP_N5.pdf` and `DEMO_DP_N5_PHOTO.jpg`
  hold the same statement, each with a `.answer.json` saved example answer.

## Public history and uptime

- **What is saved:** each Approve/Reject on the bundled synthetic examples, with the values
  read, every check, the app-produced memo and email, and the decision (Postgres on Neon free plan).
  Power BI reads the views `v_controller_decisions` and `v_controller_findings` (see below).
- **Never saved:** uploaded files, runs whose values were edited in "Confirm values", and any text
  a visitor types into the memo or email (only an `edited` yes/no flag is kept).
- **Limits:** 5 saved decisions per browser session, one per file and language; identical runs
  within 10 minutes are skipped; at most 200 runs per UTC day; texts capped at 5,000 characters.
- **Key:** `DATABASE_URL = "postgresql://..."` in `.streamlit/secrets.toml` (git-ignored) or
  Streamlit Cloud → Settings → Secrets. Tables are created on first use. Without it the section
  says "Public history not configured"; if the database is down the page keeps working.
  After changing the secret on Streamlit Cloud, reboot the app so the new connection is used.
- **Uptime:** Neon wakes on the next query by itself. Streamlit Community Cloud sleeps quiet apps,
  so `.github/workflows/keep-awake.yml` opens the app every 6 hours. Set the repository variable
  `APP_URL` (Settings → Secrets and variables → Actions → Variables). GitHub pauses scheduled
  workflows after 60 days without commits; push any commit, or re-enable it when GitHub emails you.

## Phase 3 — email automation (local demo)

Email a décompte to a demo inbox and get a phone alert with a review link. The AI picks the
checks; Python does every calculation; a guard runs any core check the AI skipped; you approve
or reject on the phone with a PIN. Nothing is emailed or paid automatically.

- **Plain-language guide (how it works, what each word means, setup, troubleshooting):**
  [docs/phase3-automation-guide.md](docs/phase3-automation-guide.md)
- **Parts:** `api/` (FastAPI, `requirements-api.txt`), `scripts/agent.py` (AI tool calls + guard),
  `scripts/intake.py`, `scripts/agent_store.py` (local SQLite in git-ignored `data/`),
  `automation/n8n/decompte_inbox.json` (IMAP → API → ntfy), `automation/start_*.ps1`.
- **Runs on your PC only.** The live Streamlit site is unchanged; approvals of the bundled demo
  files are saved to the same database, marked "via email" (visible in Power BI).

## Phase 4 — contract price list (BPU) checks

Each work line of an Excel décompte is compared with the contract's synthetic price list
(`contract/DEMO_BPU.csv`, Bordereau des Prix Unitaires). Python runs four checks:

1. **Unit prices match the BPU** — a price above (or below) the contract price, or a code not in the BPU, is flagged.
2. **Quantities within the contract** — previous cumulative + this month must not exceed the contract quantity.
3. **Line amounts = quantity × price.**
4. **Lines add up to works of the month.**

- **Where the lines are:** the `DP` sheet, header `Code` in A9, one line per row from row 10 to 35
  (code, designation, unit, previous cumulative qty, month qty, unit price HT, amount HT). Totals stay on row 37.
- **Excel only:** PDFs and photos keep working; their BPU checks show as skipped, with the reason.
- **Try it:** *More examples → ▶ Excel D5* has two planted BPU problems — one line billed 5 % above the BPU and one
  line past its contract quantity — next to the two older planted problems (continuity, VAT). The arithmetic of
  every line is right: the prices are what is wrong.
- **Everywhere:** the checks appear in the app, the French memo and email (naming the lines), the Phase 3 agent
  (tool `check_bpu`; the guard adds it when the file has lines), the phone review page and the public history
  (Power BI group "price list"). The generated portfolio data is unchanged.

## Phase 5 — billed vs built (site photos)

A décompte can be right on paper and still bill work that is not built yet. Phase 5 adds optional site photos
to an Excel décompte with a line table. Two checks:

1. **Every billed line has a site photo** — Python only, no AI. A line billed this month without a photo is named.
2. **Billed progress matches the site photos** — Gemini gives one rough reading per photo (a count for unit items
   such as manholes, the % of the work item that looks finished for ml/m²/m³). Python compares it with the billed
   cumulative quantity and flags only big gaps (count: at least 3 and 20 %; percent: 25 points), and only when
   more is billed than seen.

- **Try it in one click:** *▶ Try example: D5 + site photos* (or **▶ Try it now** on Home) loads DEMO_DP_N5 with 7 synthetic site drawings
  (banner "SYNTHETIC SITE VIEW — DEMO") and saved readings (no AI call). Two planted problems: manholes billed 27,
  drawing shows 20 → "check this zone"; concrete kerbs billed with no photo.
- **Your own photos:** name each file `<CODE>_<anything>.jpg` or `.png` (e.g. `DEMO-EP-02_north.jpg`); at most 12
  photos, 5 MB each. In the public demo they are never sent to the AI: the table shows them as "no reading" and
  only the missing-photo check runs. Photos stay in the session's memory.
- **A hint, not proof:** site findings are warnings, carry no DH amount, appear in the checks and the memo
  ("à vérifier sur site"), and **never in the contractor email** (a Python guard drops any AI email that mentions
  photos). Public history groups them as "site photos". Streamlit only: not in the email agent or phone page.
- **Regenerate the drawings:** `python -m scripts.generate_site_photos`.

## Phase 6 — Portfolio & Risk + startup pitch

The **📊 Portfolio & Risk** page shows what the AI Controller gives a client with many projects. Python only,
no AI, no database (it reads the fixed-seed synthetic portfolio and `contract/PORTFOLIO_PRICES.csv`).

- **Price check:** the unit price of each price-list item on 4 synthetic projects, the median, and each price's
  % vs the median. More than +10 % is highlighted. Three planted outliers (manholes +22 %, asphalt +15 %, kerbs +12 %).
- **Contractor risk (0–100):** four factors of 0–25 points — statement errors, missing statements, prices above
  the median, slow approvals. Bands Low / Medium / High, with the top two reasons in plain words. A score says where to
  look first, not that anything is wrong. The formula is on the page.
- **Regenerate the prices:** `python -m scripts.benchmark --prices contract/PORTFOLIO_PRICES.csv`.

The pitch documents are in [`docs/pitch/`](docs/pitch/): the [business plan](docs/pitch/business_plan.pdf)
(sources and assumptions included) and the 10-slide [pitch deck](docs/pitch/pitch_deck.pdf)
([PPTX](docs/pitch/pitch_deck.pptx), rebuilt with `python -m scripts.pitch_deck docs/pitch/pitch_deck.pptx`,
dev requirements only). The ask is a 3-month pilot.

## Power BI management dashboard

A 4-page Power BI report built on SQL views. Streamlit stays the working tool; Power BI is the
management view: billed vs contract, findings by type and contractor, and time to decision.

- **Page 1, live app activity:** decisions saved by the live app. Each run now records `opened_at`
  (when the checks were first shown), so time to decision is measured.
- **Pages 2–4, synthetic portfolio:** 4 fictional projects, 3 contractors and 31 statements generated by
  `scripts/portfolio.py`. Every finding comes from the same Python checks the app uses. Decisions and
  timings are simulated. Each page is labelled "Synthetic portfolio — generated, not real".
- Power BI reads views only, with a read-only login, and never recalculates an audit result.
  `powerbi/expected_totals.json` holds the numbers the report must show.

Build guide, measures, theme and offline CSVs: [`powerbi/README.md`](powerbi/README.md). Click-by-click: [`powerbi/STEP_BY_STEP.md`](powerbi/STEP_BY_STEP.md).

```bash
python -m scripts.portfolio --load
python -m scripts.portfolio --csv powerbi/data --expected powerbi/expected_totals.json
```

## Financial assumptions

`project_config.json` explicitly defines the demonstration rules:

- Retention: 10% of current-period works HT, with no cap by default.
- Net HT: works HT less retention.
- VAT: 20% of net HT after retention, rounded half up to two decimal places.
- TTC: net HT plus VAT. Allowed discrepancy: at most 0.01 DH.
- Synthetic gross contract value: 5,400,000 DH TTC.

These are demonstration assumptions, **not a tax or contractual opinion**.
The VAT base can be `net_after_retention` or `works_ht`. An optional retention cap
is applied cumulatively, using current and previous cumulative works amounts.
Negative corrections, retention releases, advances, price revisions and mixed tax
rates need additional documented rules and are unsupported by this demonstration.
The overview ratio uses gross works valuation before retention, not net payments
or physical construction progress.

Checks use `Decimal` through calculation and continuity comparison; conversion to
floating point occurs only for presentation/export. Financial cells must be finite,
numeric and no larger than 1 trillion DH in absolute value. Formula cells are read
from saved cached values: openpyxl does not recalculate Excel formulas. Save an
up-to-date recalculated workbook before importing. Missing cached values produce
an actionable error; cache freshness cannot be certified by this app.

The extractor checks current cumulative HT = previous cumulative HT + current
works HT, as well as expected retention/net/VAT/TTC and declared total identities.
A blank opening balance is treated as zero only for a source-identified statement 1;
other missing previous balances remain incomplete.

## Supported statements and identity

Supported summary layouts have `Retenue de Garantie` in A39 or A41. Works totals
are read from row 37 or 39 respectively (B=current cumulative, C=previous cumulative,
D=current-period works); retention is two rows below and net/VAT/TTC are seven,
eight and nine rows below. Results display source worksheet and cell references.

The supplied heading format is `DEMO PROJECT — DECOMPTE D1` in A1. Newly generated
examples also include `Project ID` in A3 / its value in B3 and `Statement number`
in A4 / its integer value in B4. Conflicting heading/metadata numbers are rejected.
Other layouts need an explicit adapter; a filename alone cannot establish identity.

Batch checks require a single identified project, distinct source statement numbers
from 1 to 10000, and at least two consecutive statements. Filename numbers, when
present, must agree with the source. Renamed files with valid source identity are
still checked. All uploaded inputs are accounted for. Invalid, unidentified,
duplicate, missing, mixed-project or discrepant inputs block an overall pass.
A passing subset does not certify statements outside the uploaded interval.
Gap checks compare adjacent numbers without allocating a potentially huge range.

## Upload limits

10 MiB compressed per workbook; 50 MiB expanded; 1024 ZIP entries; 20 worksheets;
10,000 declared rows and 200 declared columns per worksheet; 20 files and 50 MiB
compressed per batch. Preview iteration is bounded to 30 rows and 200 columns.
Encrypted, macro-enabled and invalid XLSX archives are rejected. XML parsing uses
`defusedxml`. Upload errors are reported without tracebacks or document dumps.

This public demo does not provide user/project authorization or certified audit
storage. A confidential production version requires a separate access-control and
retention design before using real records.

## Rebuild synthetic reports

```bash
python -m scripts.reports
```

This regenerates all six saved reports from the bundled statements and
`scripts/demo_technical.csv`, then writes a provenance manifest. The previously
unreconciled D2→D3 report discrepancy is removed: the source previous cumulative
amount is 1,120,000 DH, and all three bundled source transitions reconcile.
The technical CSV preserves the six original synthetic work items and explains
three illustrative manual review flags. It does not supply real D3 evidence.

To explicitly regenerate the four source statements (overwriting those demo files):

```bash
python generate_demo_decomptes.py
python -m scripts.reports
```

Importing the generator is safe and performs no writes. Custom policy changes may
require regenerating the synthetic sources so their stated amounts match the rules.

## Tests and dependency checks

```bash
python -m pip install --only-binary=:all: -r requirements.lock -r requirements-dev.txt
python -m pytest
python -m pip_audit -r requirements.lock
python -m pip check
```

CI installs runtime dependencies as binary wheels and tests Python 3.12 and 3.14, preventing a repeat of the pandas source-build problem on Python 3.14.

Tests cover financial rounding and policy variants, both layouts, cumulative
identities, source selection, missing/duplicate/conflicting identity, gaps, resource
limits, report provenance, safe imports and every Streamlit page (Home, AI Controller, Portfolio & Risk and the five saved-report pages). GitHub Actions
runs these checks on push and pull requests. Chromium browser checks were also run
locally for the fixes; Playwright is not a runtime dependency.

This remains an academic portfolio demonstration. AI reading and drafting are built (see AI Controller);
every amount is still computed and checked by Python, and a human makes every decision.

## Downloaded report design

Excel downloads open on a `Report Overview` tab with summary metrics, an audit
status, a chart, links to the schedules, and the stated demonstration assumptions.
Detailed tables have filters, frozen headers, readable number formats, status
colors and landscape print settings. The technical table retains the duplicate
manual-note source column as a hidden column; its content remains visible in the
combined `Review reason` field. Existing source sheet names, row-one headers,
values and first-sheet access remain unchanged for dashboard compatibility.
Generation times on the overview use Africa/Casablanca; provenance retains UTC.

## Licence

© 2026 Ilyass Aizzi. All rights reserved. This code is shared as a portfolio demonstration: you may read it and run it locally to evaluate it, but not copy, modify or redistribute it without written permission. See [LICENSE](LICENSE).
