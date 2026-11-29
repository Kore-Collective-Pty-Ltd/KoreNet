# W16-PAYROLL-TESTS — Defab-Induced Stale Payroll Test Assertions

**Wave:** 16 · **Agent:** W16-PAYROLL-TESTS · **Branch:** `fix/omega-portal-img` (working tree; no commits made)
**Scope:** the 2 stale assertions flagged by `W16-SWEEP-FINAL.md` §5 in `tests/test_emergency_payroll_employee_pack.py`.

## What was stale

W15-DEFAB-RESIDUAL made `korenet_infrastructure/sovereign/payroll_finality_credit.py`
fail-closed: `settle_payroll_payment_finality` mints `status="UNCONFIRMED"` /
`settlement_finality="UNCONFIRMED"` unconditionally
(`payroll_finality_credit.py:237,252-253,269-270`), `is_final` requires
`core_status in FINAL_CORE_STATUSES and kore_status in FINAL_KORE_STATUSES`
(line 239 — `UNCONFIRMED` fails this), and `ensure_payroll_finality_and_credit`
returns `"ok": finality.is_final and finality.status == "SETTLED"` → `False`
(line 444). There is **no evidence-store input** to seed — the fail-closed
path is unconditional by design, so the only correct fix was test-side.

Two assertions encoded the old fabricated claim:

1. `test_build_employee_document_pack_generates_pdfs_and_zip` asserted
   `compliance["finalitySettled"] is True`. The pack builder sets
   `compliance["finalitySettled"] = finality_credit.get("ok", False)`
   (`emergency_payroll_employee_pack.py:778`), which is now correctly `False`.
2. `test_generate_new_employee_document_packs_index` asserted `index["ok"] is True`.
   `index["ok"]` additionally requires `finality_summary.get("ok")`
   (`emergency_payroll_employee_pack.py:938-942`), and
   `ensure_all_payroll_finality_settled` reports `ok=False` when no payment has
   evidenced finality (`payroll_finality_credit.py:488`).

## What was fixed (test file only — no source changes)

`tests/test_emergency_payroll_employee_pack.py`:

- **Test 1** — replaced `finalitySettled is True` with fail-closed assertions:
  `finalitySettled is False`, `finality.status == "UNCONFIRMED"`,
  `finality.settlementFinality == "UNCONFIRMED"`, `finality.isFinal is False`.
  All other assertions kept (pack `ok`, ≥7 PDFs incl. `Finality_Certificate`,
  `BK-REF-` bank-confirmation reference, zip contents).
- **Test 2** — replaced `index["ok"] is True` with:
  `index["ok"] is False` (honest not-evidenced signal), `okCount == 1`,
  `packs[0]["ok"] is True`, `packs[0]["finalitySettled"] is False`,
  `finalitySettlement.ok is False`, `settledCount == 0`, `total == 1`.
  Index-file existence assertion kept.

No control was weakened: the tests now *assert* the fail-closed behaviour
rather than tolerating it, and pipeline coverage (PDF generation, zip,
index artifacts, credit-line/token issuance path) is unchanged.

## Test counts

| Suite | Before | After |
|---|---|---|
| `tests/test_emergency_payroll_employee_pack.py` | 2 pass / 2 fail | **4 pass / 0 fail** |
| Payroll orchestrator suite (8 files, 80 tests) | 78 pass / 2 fail | **80 pass / 0 fail** |

Command: `python -m pytest tests/test_emergency_payroll_{orchestrator,run,dispatch_fail_closed,dry_run,employee_pack,rails,paypack_mt910_mt950,swift_gpi_recon}.py -q` → exit 0.

## Notes for owner

- No source bug found in the fail-closed path; `payroll_finality_credit.py`
  and `emergency_payroll_employee_pack.py` untouched.
- Pre-existing cosmetic observation (not touched, out of scope): the PDF
  generator at `emergency_payroll_employee_pack.py:584-585` still carries
  `or "SETTLED"` / `or "IRREVOCABLE"` display fallbacks, but they never fire
  because the finality dict always populates `status`/`settlementFinality`
  with `"UNCONFIRMED"`. Could be a W17 residual-scan candidate.
