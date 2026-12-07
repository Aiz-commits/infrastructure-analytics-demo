# Phase 4 — Contract price list (BPU) checks — design

Date: 2026-12-07. Branch: `feat/phase4-bpu-checks`. Roadmap item from
`2026-11-21-ai-controller-design.md` section 10. All data is synthetic.

## 1. Intent and why

A real payment controller does not only check the totals of a décompte (retention, VAT, TTC). They check each
**line of work** against the contract's **Bordereau des Prix Unitaires (BPU)**: is the contractor billing the
agreed unit price, and has the billed quantity gone past what the contract allows? Overbilling usually hides here,
not in the VAT line.

Phase 4 adds these line checks to the AI Controller, so the demo shows the controller doing the real job. It is a
portfolio / LinkedIn piece (Excelium internship), so it must be easy to show: one example file, clear REVIEW
findings, the same flow as today (Streamlit page, memo, phone review page, public history).

## 2. Goals

1. A synthetic contract BPU for DEMO PROJECT: code, description, unit, contract quantity, unit price HT.
2. Décompte Excel files can carry a **line table** (works of the month by BPU code).
3. Four Python checks on those lines (section 7.3). Python computes everything; the AI never computes an amount.
4. The D5 example workbook carries lines with **two planted BPU problems** (one price above the BPU, one quantity
   over the contract), so the demo shows them.
5. The checks appear everywhere findings already appear: Streamlit AI Controller page, French memo/email, the
   Phase 3 agent (as a tool, with the guard), the phone review page, saved runs, public history.

## 3. Non-goals

- Reading line tables from PDFs, photos or email bodies (scope choice: **Excel only**). For those inputs the BPU
  checks show as SKIPPED with a clear reason. A later phase can add AI table reading.
- Editing line values in the UI (reviewers can only edit the 7 totals today; that stays).
- Contract amendments (avenants), price revision formulas (révision des prix), several BPUs per project.
- Changing the older report pipeline (`scripts/reports.py`, `outputs/*.xlsx`, Power BI). Those files have
  uncommitted local changes and must not be touched or committed.
- `scripts/portfolio.py` generated statements: no lines, so BPU checks are SKIPPED there.

## 4. Anti-goals (a failure even if it "works")

- The AI inventing or computing a price, quantity or amount.
- Any real company, project or price in the data.
- A décompte with lines that silently passes because a BPU code was unknown or a cell was unreadable. Unknown or
  unreadable must be REVIEW or SKIPPED with a reason, never OK.
- Breaking the existing flows: D1–D4 history, PDF/photo examples, email automation, Neon history.

## 5. Constraints

- Keep the existing pattern: pure-Python checks returning `Finding` with OK / WARNING / REVIEW / SKIPPED, no
  Streamlit inside `scripts/`.
- Amounts are `Decimal` rounded with `policy.amount`; money comparisons use `policy.tolerance` (0.01 DH).
- Files under 500 lines. `controller_checks.py` is 246 lines: the BPU logic goes in a new module `scripts/bpu.py`.
- TDD for every new behaviour. Existing tests stay green.
- Commits without a Co-Authored-By trailer; never include `outputs/*`, `scripts/reports.py`, `screenshots/*`.

## 6. Approaches (decided)

Scope options shown to the user: **A. Excel only**, B. Excel + PDF (AI reads the table), C. every input including
photo and email. The user said "use what is best for this project", so **A** is my call: reliable, testable
without the AI, enough for the demo. B and C depend on AI table reading, the least reliable part, and roughly
double the work.

Building approach (my call): the line table is read from **fixed cells**, like the totals today (header row found
by its label), and the BPU lives in a **CSV file** next to the contract settings. Rejected: asking the AI to locate
line rows in Excel (needless risk for a file we generate); putting the BPU inside `project_config.json` (a price
list is a table, and CSV is how a controller would receive it).

## 7. The design

### 7.1 BPU file — `contract/DEMO_BPU.csv`

Columns: `Code,Designation,Unit,Contract quantity,Unit price HT`. About 8 synthetic items, reusing the codes of
`scripts/demo_technical.csv` (DEMO-VR-01 road excavation, DEMO-VR-02 foundation layer, DEMO-EP-01 stormwater
pipes, DEMO-EP-02 manholes, …) plus a few more so a month of works can add up to 900,000.00 DH.
**Consistency (my call):** for codes that are in `demo_technical.csv`, the BPU contract quantity equals its
`Quantite marche D4`, and the D5 line's previous cumulative quantity equals its `Cumul D4`, so the demo never shows
two contract quantities for the same code. A test checks this. Extra BPU-only codes give the room to reach exactly
900,000.00 DH.
`project_config.json` gets `"bpu_file": "contract/DEMO_BPU.csv"` and `"bpu_project": "DEMO PROJECT"`.
Loader `load_bpu(path) -> dict[code, BpuItem]` checks: unique codes, positive Decimal quantity and price, non-empty
unit. A bad file raises `ValueError` (fail loudly: it is our own contract data).

### 7.2 Line table in the décompte Excel (fixed layout)

On the same `DP` sheet, above the totals (totals stay at rows 37/39, so `layout_row` is unchanged):

- Row 9 headers, columns A–G: `Code | Désignation | Unité | Qté cumulée précédente | Qté du mois |
  Prix unitaire HT | Montant du mois HT`.
- Rows 10–35: one line per row; reading stops at the first empty Code cell.
- Found by `A9 == 'Code'`. No header means no lines, so the BPU checks are SKIPPED ("no line table in this file").

Each line becomes `Line(code, designation, unit, previous_qty, month_qty, unit_price, amount, row)` with Decimal
values. A non-numeric quantity, price or amount cell keeps the line with `None` in that field; the checks report it
(7.3) and never guess it.

`Statement` gets a new optional field `lines: tuple = ()`; the default keeps every existing caller working.
`from_extractor` fills it when lines exist; `agent_store` dumps and loads lines with the statement (Decimals as
strings, like the values).

### 7.3 The four checks (module `scripts/bpu.py`, one `Finding` per check)

Each check returns **one** Finding for all lines: OK if every line passes, otherwise REVIEW with the failing lines
named in `evidence` (code and row, e.g. `DEMO-VR-02 row 11: billed 189.00, BPU 180.00`) and `difference` = total
money at stake. Titles are short English; French titles go in `ai_writer` and the review page, as for the existing
checks.

| id | Title | Rule | REVIEW when |
|---|---|---|---|
| `bpu_price` | Unit prices match the BPU | each line's unit price = BPU price for its code | price differs by more than tolerance, **or the code is not in the BPU**. difference = Σ (billed − BPU price) × month qty |
| `bpu_quantity` | Quantities within the contract | previous qty + month qty ≤ contract qty | cumulative qty > contract qty (strict, no % allowance in this demo). difference = excess qty × BPU price |
| `bpu_line_amounts` | Line amounts = quantity × price | amount = month qty × unit price, rounded | differs by more than tolerance |
| `bpu_total` | Lines add up to works of the month | Σ line amounts = stated works HT | differs by more than tolerance |

SKIPPED cases (reason in the title, like `_skipped`): no line table; no BPU for this project (project ≠
`bpu_project`); the needed cell is unreadable on every line; `bpu_total` when works HT is missing. If only some
lines have an unreadable cell, those lines make the check REVIEW ("row 12: unreadable quantity").

### 7.4 Agent, guard and order

- `CHECK_ORDER` gets the 4 ids after `contract_ceiling`.
- New agent tool `check_bpu` ("Compare every line with the contract price list: unit prices, quantities, line
  amounts and their total."), running all four checks via `run_one_check('bpu', …)`.
- Guard: `bpu` counts as a **core check when the statement has lines** (the guard adds it if the AI skipped it).
  With no lines Python still runs it once, so the report always says why the BPU was not checked.
- `api/main.py` `save_public` drops `OPTIONAL_CHECKS` (`contract_ceiling`) before writing to Neon, so email and
  Streamlit approvals save the same rows. Keep that filter as it is. BPU ids are **never** added to
  `OPTIONAL_CHECKS`, so they are saved from both paths. (Builder-check answer, my call.)
- Streamlit uses `run_checks`; it gets a `with_bpu=True` parameter that runs `bpu` after the core checks.
  `scripts/portfolio.py` calls it with `with_bpu=False`, so the portfolio tables and `powerbi/data` CSVs stay
  exactly as they are today. (My call.)
- `scripts/history.py` `CHECK_GROUP_SQL`: add a new group `'price list'` for ids starting with `bpu_` (an addition;
  existing groups are unchanged). (My call.)
- `apply_edits` and `value_warnings` rebuild `Statement`: they must carry `lines` across (use `dataclasses.replace`
  or pass `lines=`), or the reviewer-edit path in `app.py` silently drops them. Test it.

### 7.5 Where it shows

- Streamlit AI Controller page: the 4 findings in the existing findings list, plus a small **line table** under
  them (code, description, qty, billed price, BPU price, status per line) when the file has lines.
- French memo / email (`ai_writer`): « Prix unitaires conformes au BPU », « Quantités dans les limites du
  marché », « Montants des lignes = quantité × prix », « Total des lignes = travaux du mois ». The offline template
  text covers the new ids.
- Phone review page (`api/review_page.py`): French and English labels for the new ids.
- Neon public history and sqlite agent runs store findings as JSON, so new ids need no schema change; prove it with
  a test.

### 7.6 Example data (`generate_demo_decomptes.py --controller-dir`)

- `DEMO_DP_N5.xlsx` gets a line table whose amounts add up exactly to works 900,000.00 DH, with **two planted BPU
  problems**: (1) one line billed at a unit price 5 % above the BPU; (2) one line whose cumulative quantity goes
  past the contract quantity. The existing two planted problems (continuity gap, +1,000 DH VAT) stay. Line amounts
  are correct quantity × billed price, so `bpu_line_amounts` and `bpu_total` are OK: the demo shows that the
  arithmetic can be perfect while the prices are wrong.
- `DEMO_DP_N5_NEW_LAYOUT.xlsx`, the PDF and the photo stay without lines, so BPU is SKIPPED with a reason.
- D1–D4 in `demo_decomptes/` are not regenerated (history needs only their totals).

### 7.7 Deferred minors to fix in touched files

From the deferred-minors list: #9 `agent_store._connect` (close sqlite connections with `contextlib.closing`),
because `agent_store.py` is touched. Others only if their file is touched.

## 8. Success looks like

1. Upload `DEMO_DP_N5.xlsx` in the live app: 2 BPU REVIEW findings (price, quantity) and the line table, next to
   the 2 old findings; the French memo names both lines.
2. Same file by email: phone alert, review page lists the BPU findings, PIN approve, public history.
3. PDF/photo examples: BPU checks SKIPPED "lines are only read from Excel in this demo".
4. All tests green, with new tests for the loader, line reading, each check, agent tool + guard, store round-trip.

## 9. Left to the builder

- Exact synthetic BPU items, prices and D5 line quantities (must sum to 900,000.00 DH and produce exactly the two
  planted problems).
- Exact English wording of skip reasons and evidence strings; Streamlit table styling.
- Whether the extractor returns lines or a separate `read_lines(sheet)` is called from `intake`.
