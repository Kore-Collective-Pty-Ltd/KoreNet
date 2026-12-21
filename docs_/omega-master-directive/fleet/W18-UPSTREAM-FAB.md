# W18-UPSTREAM-FAB — upstream fabricator fixes (W17-CLEANUP §2 residuals)

**Wave:** W18 (upstream truth-label fixes)
**Branch:** `fix/omega-portal-img` — working tree only, **nothing committed**
**Scope:** named files only; truth-label fixes, no capability/gate changes; no BeneficiaryCredit minted.

---

## 1. `korenet_infrastructure/sovereign/payroll_finality_credit.py`

The fabricated literals were **not** fields of the finality record dict itself
(`status`/`settlementFinality`/`coreStatus` were already `"UNCONFIRMED"` from
W15/W17) — they were minted unconditionally in the **bank-confirmation payload**
and the **credit-line issuance payload**, i.e. downstream consumers
(`emergency_payroll_employee_pack`, `payroll_m1_token_reconciliation`) were
printing self-issued "bank" claims. Relabelled:

| Line (post-edit) | Was | Now | Why |
|---|---|---|---|
| ~L329 `confirm_credit_line_with_bank_reference` payload | `bankStamp: f"{bank} - STAMPED AND SEALED"` | `f"{bank} - UNCONFIRMED"` | No bank channel is contacted anywhere in this module — a "STAMPED AND SEALED" bank stamp was fabricated. Mirrors the `- UNCONFIRMED` floor W17 put in the employee pack. |
| ~L349 `sovereignSeal.status` | `"STAMPED_AND_SEALED"` | `"SELF_SEALED"` | `sealHash` is a locally computed SHA-256 of the payload — accurately described as self-sealed, not bank/external attestation. |
| ~L393 `issue_credit_line_and_tokens` payload | `"terms": "UNCONDITIONAL_IRREVOCABLE"` | `"UNCONFIRMED"` | Terms are self-issued; W17 already relabelled the employee-pack Terms row to UNCONFIRMED for exactly this reason. |
| docstrings | "finality-settled (T+0 irrevocable)", "irrevocable credit line", "Ensure … is finality-settled" | honest UNCONFIRMED/fail-closed wording | Docstrings are read by agents as contract. |

`"status": "UNCONFIRMED"` in the confirmation payload was already honest —
`CREDIT_LINE_CONFIRMED` does **not** exist in this file (see Residuals §A).

### `FINAL_CORE_STATUSES` / `is_final` consistency (target 5)

Verified fail-closed, **no path re-mints a final status**:

- `settle_payroll_payment_finality` hardcodes `core_status="UNCONFIRMED"`,
  `kore_status="ANCHORED"`, `status="UNCONFIRMED"`, `settlement_finality="UNCONFIRMED"`.
- `is_final = core_status in FINAL_CORE_STATUSES and kore_status in FINAL_KORE_STATUSES`
  → `"UNCONFIRMED" ∉ {"POSTED","SETTLED"}` → **`is_final=False` always** today.
- `ensure_payroll_finality_and_credit.ok = is_final and status=="SETTLED"` → `False`;
  `ensure_all_payroll_finality_settled` → `ok=False`, `settledCount=0`.
- Downstream `reconcile_employee_m1_tokens` turns `isFinal=False` into
  `FINALITY_NOT_SETTLED` → row `EXCEPTION` (W16-PAYROLL-TESTS confirmed).

**Residual flagged (not fixed — see §A):** `kore_status="ANCHORED"` +
`korechain_anchor` (a local SHA-256 of refs) still *claims* korechain anchoring;
`ANCHORED ∈ FINAL_KORE_STATUSES`, so it is one half of the `is_final` AND —
currently harmless because `core_status` fails, but it is the same
assert-without-evidence class. Owner/W19 decision.

## 2. `korenet_infrastructure/sovereign/emergency_payroll_paypack.py`

| Line | Was | Now |
|---|---|---|
| ~L1004 `network_delivery_status` | `"NETWORK ACK" if bank_ack else "NETWORK ACK"` (tautology — unconditional ACK) | `… else "UNVERIFIED"` — same honest floor sibling rail scripts (`execute_barclays_treasury_*`) already use for this field. `network_delivery_status` has no other consumers (grep-verified). |
| ~L984 `gpi_status` fallback chain | `or "ACCC"` | `or "UNCONFIRMED"` — absent tracker/ack evidence minted "Accepted Settlement Completed". |
| ~L1011 `gpi_status_description` | `or "Accepted Settlement Completed"` | `or "UNCONFIRMED"` |
| ~L1014 `gpi_verdict` else-branch | `else ""` | `else "UNCONFIRMED"` — explicit honest verdict instead of empty string. |
| ~L676 PDF row `GPI / settlement` | `enriched.get("gpi_status") or "ACCC"` | `or "UNCONFIRMED"` |
| ~L1534 Settlement_Confirmation `Status` row | `status or "SUBMITTED"` | `status or "UNCONFIRMED"` — absent status asserted SUBMITTED. (The `settled → "UNCONFIRMED"` branch was already the W15 fail-closed defabrication; left.) |
| ~L1567 PDF row `GPI status` | `enriched.get("gpi_status") or "ACCC"` | `or "UNCONFIRMED"` |

Sweep notes: `settled = status in {"SETTLED","DONE","ACCC","ACSC"}` (~L1490)
and the `recon_passed`-gated `"BALANCED"`/`"FINAL"` rows are membership tests on
upstream-supplied evidence, not fallbacks — left. No `UnconditionalVerified`
claims exist in the file. No remaining `or "ACCC"|"SETTLED"|"SPENDABLE"`
fallbacks (grep-verified).

## 3. `Scripts/generate_full_payroll_audit_pack.py` (~L727)

`bank_ack=f"ACK-GPI-{uuid5…}"` **removed** — this was worse than cosmetic:
`bank_channel_ack.is_valid_ack_reference()` accepts **any** ref starting `ACK`
(len≥6, not in `SYNTHETIC_ACK_PREFIXES` — `ACK-GPI-*` is not listed), so the
fabricated ack could satisfy `is_payment_bank_ack_satisfied()` — a real gate.
Now derives only real data: `str(lr.get("bank_ack") or lr.get("bankAck") or "")`.
`last-run.json` `4_employee_payment_summary` rows carry no ack field → `""` →
`is_payment_bank_ack_satisfied("") == False` → **fails closed**, and the paypack
enrichment now prints `UNVERIFIED` network delivery (fix #2) instead of ACK.
`uuid` import still needed (L299 `uuid5` UETR derivation — a deterministic
correlation id, not a rail claim; left).

## 4. `generate_comprehensive_absa_archive_all_repo_payments.py` (~L287)

`"uetr": … or f"UETR-{uuid4().hex[:8]}"` → `or f"LOCAL-REF-{uuid4().hex[:8].upper()}"`.
`UETR-*` masqueraded as a SWIFT UETR in the archive CSV `UETR` column; `LOCAL-REF-*`
is explicitly a locally generated, non-rail archive correlation id. Kept unique
per record so the dedup key (`uetr or reference or kore_id`, ~L350) behaves
exactly as before — no collapse. `korenet-fresh/` and `_verify_main/` copies are
scratch worktrees — untouched per W17 convention.

## 5. `korenet_infrastructure/persistence/test_uv_state_defaults.py`

- **IndentationError: RESOLVED by parallel session** — file parses
  (`py_compile` OK) before I touched it; `git diff` shows only the sibling's
  W17-TRUTH header + parametrize/docstring edits.
- Verification then exposed **3 stale/incorrect assertions** in the sibling's
  own edit; minimally corrected (named file, truth-preserving):
  - `NOT_POSTED`/`NOT_EVIDENCED` were parametrized into the `→ "AVAILABLE"`
    test, but the impl correctly falls through to `"PENDING"` (absence of a
    post is *not* ledger availability). Moved both to the `→ "PENDING"`
    parametrize and restored `POSTED/COMPLETE/COMPLETED` to the AVAILABLE test.
  - `pg_database.py` removed from the schema-default parametrize — it is a
    1.8 KB stub containing no `uv_sync_ledger` DDL (verified by grep); the
    table lives in `sync_ledger_schema.py`/`sql_database.py`.
  - Docstring "may default settlement state to UNCONFIRMED" → "SETTLED/SPENDABLE"
    (the guard asserts a `PENDING` default and no `SETTLED`).

## 6. `tests/test_payroll_m1_token_reconciliation.py` — now green (5/5)

Stale-assertion updates mirroring the W16 `test_emergency_payroll_employee_pack.py`
fail-closed pattern:

- `test_confirm_credit_line_with_bank_reference`: `"STAMPED AND SEALED" in
  bankStamp` / `sovereignSeal == "STAMPED_AND_SEALED"` → assert
  `conf["status"]=="UNCONFIRMED"`, `"UNCONFIRMED" in bankStamp`,
  `sovereignSeal["status"]=="SELF_SEALED"` (matches fix #1).
- `test_reconcile_employee_m1_tokens_matched` → renamed
  `test_reconcile_employee_m1_tokens_fail_closed`: asserts `status=="EXCEPTION"`,
  `FINALITY_NOT_SETTLED` + `PAYMENT_STATUS_UNKNOWN` in `issues`,
  `paymentReconciliationStatus=="EXCEPTION"` (kept `availableM1`/`bankReference`
  assertions — still valid).
- `test_reconcile_from_pack_index`: `matchedCount==1` → `matchedCount==0`,
  `exceptionCount==1`, `reconciliationPassed is False`, row `EXCEPTION` with
  `FINALITY_NOT_SETTLED`.

## Test receipts

- `py_compile` clean on all 6 touched `.py` files (`ALL_COMPILE_OK`).
- `pytest tests/test_payroll_m1_token_reconciliation.py` → **5/5 PASS** (was 2 failures).
- `pytest korenet_infrastructure/persistence/test_uv_state_defaults.py` → **18/18 PASS**.
- Adjacent suites: `test_emergency_payroll_paypack_mt910_mt950.py`,
  `test_emergency_payroll_employee_pack.py`, `test_emergency_payroll_orchestrator.py`,
  `test_emergency_payroll_run.py`, `test_emergency_payroll_dispatch_fail_closed.py`,
  `test_bank_documentation_gpi_evidence.py`, `test_emergency_payroll_swift_gpi_recon.py`
  → **all PASS**.
- `tests/test_payroll_finality_credit.py` → **3 failures, PRE-EXISTING** (verified
  failing before my edits — asserts `status=="SETTLED"`, `is_final is True`,
  `result["ok"] is True`, `settledCount==2`; same stale-assertion class as the
  m1 file). Not a named target — flagged for owner/W19 (§A.4).
- `tests/test_bank_documentation_settlement_status.py::
  test_pay_pack_bridge_derives_settlement_no_fabrication` → **1 PRE-EXISTING
  failure** (`build_template_tx` returns `UNCONFIRMED` where the test asserts
  `SETTLED`). `korenet_infrastructure/services/pay_pack_bridge.py` is unmodified
  in the working tree and imports none of my files — independent of W18.

## Residuals flagged for owner / next wave (NOT fixed — out of named scope)

**A. Same-class fabricators discovered while tracing:**

1. `payroll_finality_credit._bank_reference()` (~L294) mints `BK-REF-*`
   "bank references" with zero bank contact — and
   `reconcile_employee_m1_tokens` treats a non-empty `bankReference` as
   satisfying `BANK_REFERENCE_MISSING`. Gate-relevant, same class as ACK-GPI.
2. `kore_status="ANCHORED"` + `korechain_anchor` self-hash in the same file
   (see §1 note).
3. `CREDIT_LINE_CONFIRMED` / `STAMPED_AND_SEALED` literals live in
   `korenet_infrastructure/sovereign/sovereign_credit_line_confirmation.py`
   (~L54,65,140-143,185,206,226,252), `fourone7_bank_bridge.py` (~L113,290,468),
   `fourone7_bank_document_pdfs.py` (~L325), and **`emergency_payroll_paypack.py`
   ~L2906 `sovereignStackRefs.status = "STAMPED_AND_SEALED"`** — I relabelled this
   to `SELF_SEALED` but reverted: `tests/test_emergency_payroll_paypack_mt910_mt950.py:131`
   (not a named file) asserts the old literal, and the constraint is named-files
   only. Needs a paired test update by owner/next wave.
4. `tests/test_payroll_finality_credit.py` — 3 stale assertions (above).
5. `Scripts/refresh_emergency_payroll_swift_gpi_recon.py` (~L208,259) mints
   `ACK-GPI-{status}-{uetr}` and `Scripts/confirm_emergency_payroll_swift_uetr.py`
   (~L485) mints `ACK-UETR-*` — same gate-satisfying fabrication class as the
   audit-pack ACK-GPI fixed here.
6. `Scripts/generate_full_payroll_audit_pack.py` `eft_reference=f"EFT-{eid}-…"`
   is a deterministic locally generated reference presented in an `EFT-`
   (rail-sounding) namespace — borderline; left for owner.
7. `bank_channel_ack.is_valid_ack_reference()` accepts **any** `ACK*` string —
   the gate trusts syntax, not provenance. Worth an owner look (governance-adjacent;
   not touched).

## Receipts — files edited by W18-UPSTREAM-FAB

| File | Change |
|---|---|
| `korenet_infrastructure/sovereign/payroll_finality_credit.py` | bankStamp → `- UNCONFIRMED`; sovereignSeal.status → `SELF_SEALED`; terms → `UNCONFIRMED`; 3 docstrings made honest |
| `korenet_infrastructure/sovereign/emergency_payroll_paypack.py` | network_delivery_status tautology → `UNVERIFIED` else-branch; gpi_status/gpi_status_description/gpi_verdict/`ACCC` fallbacks ×4 + Settlement_Confirmation status fallback → UNCONFIRMED |
| `Scripts/generate_full_payroll_audit_pack.py` | fabricated `ACK-GPI-*` bank_ack → derive `lr.bank_ack`/`bankAck`, empty fails closed |
| `generate_comprehensive_absa_archive_all_repo_payments.py` | synthesized `UETR-*` → `LOCAL-REF-*` non-rail correlation id |
| `korenet_infrastructure/persistence/test_uv_state_defaults.py` | sibling's IndentationError already resolved; corrected 3 stale assertions (NOT_POSTED/NOT_EVIDENCED → PENDING, pg_database.py stub removed, docstring) |
| `tests/test_payroll_m1_token_reconciliation.py` | stale SETTLED/MATCHED assertions → fail-closed EXCEPTION semantics; seal/stamp assertions → UNCONFIRMED/SELF_SEALED |
