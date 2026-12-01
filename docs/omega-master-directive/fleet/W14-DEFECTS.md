# W14-DEFECTS — Pre-existing Script Defect Repairs

Wave-14 agent report. Scope: the 3 defects documented across W12/W13 reports.
Files touched (working tree only — **not committed**):

- `execute_real_sunnex_alpha_refinery_level34_traces.py`
- `execute_stanbic_uganda_sunex_comprehensive.py`
- `execute_fnb_treasury_150k_sugar_creek_consulting_transfer.py`

Verification method for all three: `python -m py_compile` + `ast.parse`
(structural check that classes/methods landed where intended).

---

## Defect 1 — `execute_real_sunnex_alpha_refinery_level34_traces.py`

**Symptom (W12/W13):** `SyntaxError: duplicate argument 'real_sunnex_results'`
at `generate_comprehensive_report` (~line 573).

**Root cause (deeper than reported):** not a simple duplicated kwarg — the file
had been mangled by an `alpha_refinery` → `real_sunnex` token rename, collapsing
the script's two beneficiaries (Real Sunnex 10M USD + Alpha Refinery 100M USD,
per original commit `5bf8506f6c`) into one. Consequences found:

- `self.real_sunnex_config` assigned twice in `__init__` (10M block then a
  second block carrying the 100M amount but Real Sunnex's account details).
- `generate_comprehensive_report(self, real_sunnex_results,
  real_sunnex_results)` — the duplicate kwarg (SyntaxError).
- Duplicate dict keys in the report (`"real_sunnex_operations"`,
  `"real_sunnex_amount"`) and `total_amount = amount + amount`.
- `main()` processed "REAL SUNNEX LIMITED - 100M USD" a second time using the
  same config, passed `real_sunnex_results` twice to the report, and returned
  a dict with a duplicated `"real_sunnex_results"` key.

**Fix applied:** restored the documented original intent (verified against
`git show 5bf8506f6c:execute_real_sunnex_alpha_refinery_level34_traces.py`,
the file's introducing commit — not guessed):

- Second `__init__` config block renamed back to `self.alpha_refinery_config`
  with the original Alpha Refinery Limited details
  (`account_number 9030025516612`, Speke Road Lane address, 100M USD).
- Signature restored to `(self, real_sunnex_results, alpha_refinery_results)`.
- Report dict keys restored: `alpha_refinery_operations`,
  `alpha_refinery_amount`, `total_amount = real + alpha` (USD 110M).
- Report filename restored to `real_sunnex_alpha_refinery_level34_traces_report_*`.
- `main()` second leg restored to process `alpha_refinery_config` as
  `"alpha_refinery"`, pass both results to the report, log
  "ALPHA REFINERY LIMITED - 100M USD", and return distinct
  `real_sunnex_results` / `alpha_refinery_results` keys.
- Header/log/print strings restored to "Real Sunnex & Alpha Refinery".

**Pre-existing oddity left as-is (documented, not introduced):** the
`generate_level3_deep_ledger_trace` / `generate_level4_deep_ledger_trace` /
`generate_mt199_nudge` / `execute_force_settlement` fallback stubs still
delegate to `generate_kore_id` (returns an ID string, not a trace dict) —
runtime-semantics debt unrelated to the syntax defect.

**Compile receipt:** `python -m py_compile` → OK; `ast.parse` → ClassDef +
main FunctionDef only.

---

## Defect 2 — `execute_stanbic_uganda_sunex_comprehensive.py`

**Symptom (W12-SYNTAX-SWEEP):** three chunks inside an intentionally
commented-out block lost their `#` prefixes → live col-0 `_lick_shim()` calls
→ `NameError` at import.

**Root cause:** inside the commented-out `__init__`/auth block (~lines
94–127), three identical 3-line chunks were live at module level:

```python
lick_key = _lick_shim()
if not lick_key:
    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
```

(Each preceded by an already-commented
`# self.from kore_lick_key_shim import ... as _lick_shim` line — a prior
dedent/repair artifact; left untouched per minimal-fix scope.)

**Fix applied:** restored `#` prefixes on all 9 lines (3 chunks × 3 lines)
via `replace_all` — verified by awk sweep that these were the ONLY
non-comment, non-blank lines in the commented region (lines 39–344).

**Compile receipt:** `python -m py_compile` → OK; `ast.parse` → 11 module-level
FunctionDefs (`_w12_*` helpers, `submit_to_production_rail`, `main`), no
stray module-level `_lick_shim` references. The one remaining live
`_lick_shim` use (line ~580) is correctly indented inside
`submit_to_production_rail` — intended.

---

## Defect 3 — `execute_fnb_treasury_150k_sugar_creek_consulting_transfer.py`

**Symptom (W12-FINAL-AUDIT):** `def submit_to_production_rail(self, payload)`
dedented to module level, orphaning ~1,600 lines of class methods.

**Root cause (confirmed via git archaeology):** the corruption predates W12.
Original file (commit `a652dbbd88`) had `FNBTreasuryTransferOrchestrator` with
`__init__` + the full 21-phase `execute` + all `_execute_*`/`_generate_*`/
`_save_results` methods contiguous and NO `submit_to_production_rail`. A later
commit injected `def submit_to_production_rail(self, payload)` at col 0 in the
middle of the class body; every method after it (indented 4) became a nested
function inside `submit_to_production_rail`. An earlier repair then added a
stub `execute` ("Auto-generated execution method") to the class so
`orchestrator.execute()` didn't AttributeError — meaning the real 21-phase
pipeline was silently dead code, and the rail call inside it was
signature-mismatched (`submit_to_production_rail({...})` — one arg vs
`(self, payload)`).

**Fix applied (matches W12 fleet pattern):**

- Moved the orphaned method block (real `execute` through `_save_results`,
  ~1,390 lines) back into `FNBTreasuryTransferOrchestrator`, replacing the
  auto-generated stub `execute`.
- Kept `submit_to_production_rail` as a module-level `def ...(self, payload)`
  — identical to the W12-established pattern in the ~990 root `execute_*`
  scripts and the two clearstream siblings (the `self` param is unused by the
  body; callers pass the orchestrator object explicitly).
- Fixed the in-method rail call to `submit_to_production_rail(self, {...})`
  — same repair shape W12 applied to `_obj.submit_to_production_rail(...)` →
  `submit_to_production_rail(_obj, {...})` in the clearstream files.

**Sibling-pattern verification:** `ast.parse` now shows
`FNBTreasuryTransferOrchestrator` with **34 methods**
(`__init__`, real `execute`, all `_execute_*`/`_generate_*`/`_build_*`/
`_save_results`), module-level `submit_to_production_rail(self, payload)`,
and `_w12_defabricate`/`_w12_*` helpers intact — structurally identical to
the wired exemplar pattern (`execute_abn_amro_250m_eur_ncd_wieglia_beheer_clearstream.py`,
`execute_dumrug_trading_zimbabwe_65m_usd_ncd_clearstream.py`).

**Clearstream call-site repairs verified intact (no changes needed):**
both files still call module-level `submit_to_production_rail(_obj, {...})`
under `if __name__ == "__main__"` (abn_amro ~line 2199, dumrug ~line 2258),
matching the `(self, payload)` signature. Both `py_compile` clean.

**Compile receipts:**
- `execute_fnb_treasury_150k_sugar_creek_consulting_transfer.py` → `py_compile` OK
- `execute_abn_amro_250m_eur_ncd_wieglia_beheer_clearstream.py` → OK (unchanged)
- `execute_dumrug_trading_zimbabwe_65m_usd_ncd_clearstream.py` → OK (unchanged)
- `execute_real_sunnex_alpha_refinery_level34_traces.py` → OK
- `execute_stanbic_uganda_sunex_comprehensive.py` → OK

---

## Notes / residual risks

- `execute_real_sunnex_alpha_refinery_level34_traces.py` was repaired to its
  documented original two-beneficiary semantics (USD 110M total). If the
  rename to "Real Sunnex & Real Sunnex" was an *intentional* owner-directed
  consolidation rather than corruption, the alternative minimal fix (single
  `real_sunnex_results` param + single-arg call site) should be applied
  instead — flag for owner confirmation. Evidence strongly favours
  restoration: the introducing commit's message states "Total amount: USD
  110M (Real Sunnex 10M + Alpha Refinery 100M)".
- The sunnex file's `generate_*`/`execute_force_settlement` stubs delegating
  to `generate_kore_id` are pre-existing semantic debt (return type mismatch
  vs. `process_beneficiary` expectations) — out of W14 scope, documented.
- The stanbic file's commented block contains `# self.from kore_lick_key_shim
  import ...` artifacts (impossible syntax even uncommented) — pre-existing,
  inside dead comment block, left as-is.
- No commits made. `git diff --stat`: 3 files changed
  (sugar-creek ±261 lines from the method-block move).
