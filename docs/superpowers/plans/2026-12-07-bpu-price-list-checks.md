# Phase 4 — BPU price-list checks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Check every work line of an Excel décompte against a synthetic contract price list (BPU): unit price, contract quantity, line amount, and line total.

**Architecture:** A new pure-Python module `scripts/bpu.py` loads the BPU CSV and returns four `Finding`s. The fixed-layout extractor also reads a line table (rows 9–35 of the `DP` sheet) into `Statement.lines`. The checks run as one more check id `'bpu'` through `run_one_check`, so Streamlit, the Phase 3 agent (new tool + guard), the memo writer, the phone review page and the history all pick them up.

**Tech Stack:** Python 3.14, openpyxl, Decimal, pytest, Streamlit, FastAPI (existing).

**Spec:** `docs/superpowers/specs/2026-12-07-bpu-price-list-checks-design.md`

## Global Constraints

- Synthetic data only; no real company, project or price.
- Python computes every amount; the AI never computes or passes one.
- Money: `policy.amount()` (2 decimals, ROUND_HALF_UP); compare with `policy.tolerance` (0.01 DH).
- Unknown or unreadable must be REVIEW or SKIPPED with a reason, never OK.
- Every file under 500 lines. No Streamlit inside `scripts/`.
- Never stage `outputs/*`, `scripts/reports.py`, `screenshots/*`, `docs/linkedin/*`.
- Commit with `git -c user.name=Aiz-commits -c user.email=312724055+Aiz-commits@users.noreply.github.com commit`, no Co-Authored-By trailer. Git: `"/c/Program Files/Git/cmd/git.exe"`.
- Tests: `.venv/Scripts/python.exe -m pytest -q` (baseline 312 passed).
- Check ids: `bpu_price`, `bpu_quantity`, `bpu_line_amounts`, `bpu_total`. Agent tool `check_bpu`, check name `'bpu'`.
- Line table: header `A9 == 'Code'`, columns A–G = Code, Désignation, Unité, Qté cumulée précédente, Qté du mois, Prix unitaire HT, Montant du mois HT; rows 10–35.

## Review Focus

1. Code cell with lower case or spaces (`' demo-vr-01 '`) → matched as `DEMO-VR-01` (strip + upper). Test in Task 2.
2. An empty row in the middle of the table (row 12 empty, row 13 filled) → row 13 is still read; a row with values but no code → REVIEW "code missing". Tests in Tasks 2 and 3.
3. Quantity typed as text (`'350'`, `'350,5'`) → read as Decimal; `'abc'` → `None` and REVIEW "unreadable". Test in Task 2.
4. Same code on two lines → quantities summed per code for `bpu_quantity`; evidence names both rows. Test in Task 3.
5. Reviewer edits works HT in Streamlit → lines kept, `bpu_total` compares against the edited works. Tests in Task 2 (`apply_edits` keeps lines) and Task 3.

---

### Task 1: BPU file, loader, policy settings

**Files:**
- Create: `contract/DEMO_BPU.csv`, `scripts/bpu.py`, `tests/test_bpu.py`
- Modify: `project_config.json`, `scripts/policy.py`

**Interfaces:**
- Produces: `BpuItem(code: str, designation: str, unit: str, contract_qty: Decimal, unit_price: Decimal)` (frozen dataclass); `load_bpu(path) -> dict[str, BpuItem]`; `default_bpu(policy) -> dict[str, BpuItem] | None` (None when `policy.bpu_file` is None; path relative to `ROOT`); `Policy.bpu_file: str | None = None`, `Policy.bpu_project: str | None = None`.

- [ ] **Step 1: Write failing tests** in `tests/test_bpu.py`:
  - `test_load_demo_bpu`: `load_bpu(ROOT/'contract/DEMO_BPU.csv')` has ≥ 8 items; every `unit_price > 0`, `contract_qty > 0`, unit non-empty; keys are upper-case codes.
  - `test_bpu_matches_technical_file`: for every code in `scripts/demo_technical.csv`, `items[code].contract_qty == Decimal(row['Quantite marche D4'])` and unit equals `Unite D4`.
  - `test_load_bpu_rejects_duplicate_code`, `test_load_bpu_rejects_zero_price` (tmp CSV) → `pytest.raises(ValueError)`.
  - `test_policy_reads_bpu_settings`: `load_policy().bpu_file == 'contract/DEMO_BPU.csv'` and `bpu_project == 'DEMO PROJECT'`; a config without those keys gives `None` (existing configs keep loading).
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_bpu.py -q` → FAIL (module missing).
- [ ] **Step 3: Implement.** CSV header `Code,Designation,Unit,Contract quantity,Unit price HT`; the 6 codes of `demo_technical.csv` with the same units and contract quantities, plus ≥ 2 BPU-only codes (e.g. `DEMO-VR-03` asphalt surfacing m2, `DEMO-GC-01` concrete kerbs ml). Prices are synthetic DH. `load_bpu` uses `csv.DictReader` (utf-8), `Decimal` for quantity, `amount()` for price. `policy.py`: add the two optional fields (default None) read with `values.get`. `project_config.json`: add `"bpu_file"` and `"bpu_project"`.
- [ ] **Step 4: Run** the tests → PASS; full suite still green.
- [ ] **Step 5: Commit** `feat(bpu): synthetic contract price list and loader`.

### Task 2: Read the line table into `Statement.lines`

**Files:**
- Modify: `scripts/decompte_extractor.py`, `scripts/controller_checks.py` (Statement, from_extractor, apply_edits, value_warnings)
- Test: `tests/test_bpu_lines.py`

**Interfaces:**
- Produces: `Line(row: int, code: str, designation: str, unit: str, previous_qty: Decimal | None, month_qty: Decimal | None, unit_price: Decimal | None, amount: Decimal | None)` frozen dataclass in `scripts/decompte_extractor.py`; `read_lines(sheet) -> tuple[Line, ...]` (empty tuple when `A9 != 'Code'`); `extract_decompte(...)` record gains key `'Lines'`; `Statement.lines: tuple = ()` (last field, default); `from_extractor` passes `record.get('Lines', ())`.

- [ ] **Step 1: Write failing tests** (build workbooks in tmp with openpyxl; identity cells like `generate_demo_decomptes._identity_sheet`, totals on row 37):
  - `test_no_header_gives_no_lines`: sheet without `A9 == 'Code'` → `read_lines(sheet) == ()`.
  - `test_reads_lines`: row 10 → `Line(10, 'DEMO-VR-01', 'Road excavation', 'm3', Decimal('750'), Decimal('100'), Decimal('85.00'), Decimal('8500.00'))`.
  - `test_code_is_normalised`: `' demo-vr-01 '` → `'DEMO-VR-01'`.
  - `test_gap_row_does_not_stop_reading`: rows 10 and 13 filled, 11–12 empty → 2 lines (rows 10, 13).
  - `test_row_without_code_is_kept`: a row with quantities but empty code → `Line` with `code == ''`.
  - `test_text_quantities`: `'350'` → `Decimal('350')`, `'350,5'` → `Decimal('350.5')`, `'abc'` → `None`.
  - `test_from_extractor_carries_lines`, `test_apply_edits_keeps_lines` (edit `works`, lines unchanged), `test_value_warnings_keeps_lines`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Rows 10–35; skip a row only when A–G are all empty. Quantity/price cells: number → `Decimal(str(v))`; text → strip, remove spaces and U+00A0, `','`→`'.'`, then Decimal; invalid, non-finite or negative → `None`. `unit_price`/`amount` through `amount()` when readable. `apply_edits`/`value_warnings` use `dataclasses.replace` (or pass `lines=`) so lines survive.
- [ ] **Step 4: Run** new tests + `tests/test_controller_checks.py tests/test_controller_examples.py` → PASS.
- [ ] **Step 5: Commit** `feat(bpu): read the décompte line table`.

### Task 3: The four BPU checks and `run_checks(with_bpu=...)`

**Files:**
- Modify: `scripts/bpu.py`, `scripts/controller_checks.py`, `scripts/portfolio.py`
- Test: `tests/test_bpu.py`

**Interfaces:**
- Consumes: Task 1 `BpuItem`, `default_bpu`; Task 2 `Line`, `Statement.lines`.
- Produces: `check_bpu(statement, policy, items=None) -> list[Finding]` (always 4 findings, ids in order `bpu_price, bpu_quantity, bpu_line_amounts, bpu_total`; `items=None` → `default_bpu(policy)`); `line_rows(statement, policy, items=None) -> list[dict]` with keys `Row, Code, Designation, Qty month, Qty cumulative, Contract qty, Billed price, BPU price, Status` (Status: `OK`, `price ≠ BPU`, `over contract qty`, `not in BPU`, `unreadable`); `run_one_check('bpu', ...)` → `check_bpu`; `CHECK_ORDER` += the 4 ids; `run_checks(current, previous, policy, with_bpu=True)`.

- [ ] **Step 1: Write failing tests** with a small in-test `items` dict and `Statement('DEMO PROJECT', 5, values, lines)`:
  - `test_all_ok`: matching prices, quantities within contract, right amounts, sum = works → 4 × OK.
  - `test_price_above_bpu`: one line 189.00 vs BPU 180.00, month qty 100 → `bpu_price` REVIEW, `difference == Decimal('900.00')`, evidence contains `'DEMO-VR-02 row 11: billed 189.00, BPU 180.00'`.
  - `test_unknown_code_is_review`: code `DEMO-XX-99` → `bpu_price` REVIEW, evidence contains `'code not in the BPU'`; `code == ''` → evidence contains `'code missing'`.
  - `test_quantity_over_contract`: previous 18 + month 10 on contract 25 → `bpu_quantity` REVIEW, evidence contains `'cumulative 28 > contract 25'`, difference = 3 × BPU price.
  - `test_duplicate_code_quantities_summed`: same code on rows 10 and 12 → summed; evidence names `rows 10, 12`.
  - `test_line_amount_wrong` → `bpu_line_amounts` REVIEW; `test_total_differs_from_works` → `bpu_total` REVIEW with `amounts == {'stated': works, 'expected': Σ amounts}`.
  - `test_total_uses_edited_works`: after `apply_edits(statement, {'works': ...})`, `check_bpu` compares against the edited value.
  - `test_unreadable_cell_is_review`: one `month_qty=None` → `bpu_quantity` REVIEW with `'row 12: unreadable quantity'`; unit price unreadable on every line → `bpu_price` SKIPPED.
  - `test_no_lines_skipped`: `lines=()` → 4 × SKIPPED, titles contain `'no line table (lines are only read from Excel files in this demo)'`.
  - `test_other_project_skipped`: project `'OTHER'` → 4 × SKIPPED with `'no price list for project OTHER'`; project `'demo project'` matches (casefold).
  - `test_run_checks_with_and_without_bpu`: `run_checks(...)` contains the 4 ids; `with_bpu=False` does not.
  - `test_portfolio_has_no_bpu_rows`: `portfolio.generate(policy)` findings contain no `check_id` starting with `bpu_`.
  - `test_line_rows_status`: statuses for an OK line, a price line and an over-quantity line.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** in `scripts/bpu.py` (import `Finding` from `controller_checks`; `controller_checks.run_one_check` imports `check_bpu` inside the function to avoid the import cycle). Quantities compared exactly (no tolerance); money with `policy.tolerance`. `amounts` is `{}` for the first three checks. Quantities printed without trailing zeros (`format(q.normalize(), 'f')`). `portfolio.py`: call `run_checks(..., with_bpu=False)`.
- [ ] **Step 4: Run** `tests/test_bpu.py tests/test_portfolio.py tests/test_controller_checks.py` → PASS.
- [ ] **Step 5: Commit** `feat(bpu): price, quantity, line amount and total checks`.

### Task 4: Agent tool + guard, saved runs, history group

**Files:**
- Modify: `scripts/agent.py`, `scripts/agent_store.py`, `scripts/history.py`
- Test: `tests/test_agent.py`, `tests/test_agent_store.py`, `tests/test_history.py`

**Interfaces:**
- Consumes: Task 3 `run_one_check('bpu', ...)`, the 4 ids in `CHECK_ORDER`.
- Produces: `TOOLS['check_bpu'] = ('bpu', 'Compare every line with the contract price list: unit prices, quantities, line amounts and their total.')`; guard runs `CORE_CHECKS + ('bpu',)`; `CHECK_GROUP_SQL` maps `bpu%` ids to `'price list'`.

- [ ] **Step 1: Write failing tests:**
  - `test_agent_runs_bpu_tool`: fake `ask` calls `check_bpu` then `finish` → trace has `('AI', 'ran', 'bpu')`, 4 bpu findings.
  - `test_guard_adds_bpu_when_lines`: fake AI runs only the core checks then `finish`, statement has lines → trace has `('guard', 'added', 'bpu')`.
  - `test_no_lines_bpu_run_by_python`: AI skips `check_bpu`, no lines → 4 SKIPPED findings, trace step `('Python', 'ran', 'bpu')` (not a guard step).
  - `test_store_round_trips_lines`: save a run whose statement has 2 lines (one with `None`); load → `statement.lines` equal.
  - `test_store_old_rows_load`: a stored statement JSON without `'lines'` loads with `lines == ()`.
  - `test_store_closes_connections` (deferred minor #9): after `RunStore` save + load, `os.remove(db_path)` succeeds on Windows.
  - `test_findings_view_price_list_group` (history): a saved `bpu_price` finding → `v_controller_findings.check_group == 'price list'`; `retention` stays `'arithmetic'`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** `agent_store._dump_statement` adds `'lines'` (Decimals as str, like values); `_load_statement` uses `raw.get('lines', [])`. `_connect` callers wrapped in `contextlib.closing`. `CHECK_GROUP_SQL`: add `WHEN {col} LIKE 'bpu%' THEN 'price list'` before `ELSE`. Do **not** add bpu ids to `OPTIONAL_CHECKS` (`api/main.save_public` filter stays as it is).
- [ ] **Step 4: Run** `tests/test_agent.py tests/test_agent_store.py tests/test_history.py tests/test_api.py` → PASS.
- [ ] **Step 5: Commit** `feat(bpu): agent tool, guard, saved lines, history group`.

### Task 5: French texts, phone page labels, Streamlit line table

**Files:**
- Modify: `scripts/ai_writer.py`, `api/review_page.py`, `app.py`
- Test: `tests/test_controller_writer.py`, `tests/test_api.py`, `tests/test_controller_app.py`

**Interfaces:**
- Consumes: Task 3 ids, evidence phrases and `line_rows`.

- [ ] **Step 1: Write failing tests:**
  - `test_bpu_titles_in_french`: French `_label` per id: `bpu_price` « Prix unitaires conformes au BPU », `bpu_quantity` « Quantités dans les limites du marché », `bpu_line_amounts` « Montants des lignes = quantité × prix », `bpu_total` « Total des lignes = travaux du mois ».
  - `test_bpu_evidence_in_french`: `'billed'`→`'facturé'`, `'code not in the BPU'`→`'code absent du BPU'`, `'code missing'`→`'code manquant'`, `'cumulative'`→`'cumul'`, `'contract'`→`'marché'`, `'row'`→`'ligne'`, and both skip reasons translated.
  - `test_template_memo_mentions_bpu_review`: offline template for a REVIEW `bpu_price` finding names the code and passes the number guard.
  - `test_review_page_shows_bpu`: review page HTML for a run with a REVIEW `bpu_price` finding contains the French title; `CHECK_NAMES['fr']['bpu'] == 'BPU (prix et quantités)'`, `CHECK_NAMES['en']['bpu'] == 'price list (BPU)'`.
  - `test_app_shows_line_table` (AppTest, like the existing controller app tests): loading the D5 example shows a dataframe with a `BPU price` column.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Add the EVIDENCE_FR pairs, longest first. In `app.py` after the Checks dataframe: `if statement.lines:` subheader `'Lines vs price list (BPU)'` and `st.dataframe(pd.DataFrame(line_rows(statement, policy)), hide_index=True, width='stretch')`.
- [ ] **Step 4: Run** the three test files → PASS.
- [ ] **Step 5: Commit** `feat(bpu): French texts, phone page labels, line table`.

### Task 6: D5 example with two planted BPU problems

**Files:**
- Modify: `generate_demo_decomptes.py`; regenerate `controller_examples/DEMO_DP_N5.xlsx` only
- Test: `tests/test_controller_examples.py`

**Interfaces:**
- Consumes: Task 1 BPU, Task 2 layout, Task 3 checks.
- Produces: `controller_example_lines() -> list[tuple]` of (code, designation, unit, previous_qty, month_qty, unit_price), written to rows 9+ of `DEMO_DP_N5.xlsx` with amount = month qty × unit price.

- [ ] **Step 1: Write failing tests:**
  - `test_d5_lines_sum_to_works`: Σ amounts == `Decimal('900000.00')`.
  - `test_d5_previous_qty_matches_technical`: for codes in `demo_technical.csv`, previous qty == `Cumul D4`.
  - `test_d5_planted_bpu_problems`: `run_checks` on the D5 example → `bpu_price` REVIEW on exactly one line (+5 %), `bpu_quantity` REVIEW on exactly one line, `bpu_line_amounts` OK, `bpu_total` OK; continuity and VAT still REVIEW; retention, net, ttc, cumulative OK.
  - `test_document_examples_bpu_skipped`: the PDF and photo saved answers → 4 bpu findings SKIPPED.
  - Existing `test_committed_examples_match_generator` passes after regeneration.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Choose quantities and prices so the lines total exactly 900,000.00 DH (BPU-only codes absorb the remainder). Regenerate with `.venv/Scripts/python.exe generate_demo_decomptes.py --controller-dir`; `git status` must show only `DEMO_DP_N5.xlsx` changed in `controller_examples/`.
- [ ] **Step 4: Run** the full suite → all PASS.
- [ ] **Step 5: Commit** `feat(bpu): D5 example with planted price and quantity problems`.

### Task 7: Docs and live smoke

**Files:**
- Modify: `README.md` (short Phase 4 section: what is checked, Excel-only scope, synthetic BPU)

- [ ] **Step 1:** Start Streamlit locally, open the AI Controller page in the built-in browser, load the D5 example: 2 BPU REVIEW findings and the line table; the PDF example shows BPU SKIPPED.
- [ ] **Step 2:** Start `automation/start_api.ps1`, `POST` the D5 xlsx to `/intake` → the review page lists the BPU findings in French.
- [ ] **Step 3:** README section; commit `docs: Phase 4 BPU checks`.
