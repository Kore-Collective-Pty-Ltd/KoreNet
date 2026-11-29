# W12-SMALL-FIXES — Wave 12 Report

Branch: `fix/omega-portal-img`. No commits made. All touched files `py_compile` clean.
`pytest tests/test_bank_onboarding_compat_routes.py` → **7/7 pass**.

---

## Item 1 — `sovereign_treasury_rails_stack.py` fabricated `success`

**Finding.** `korenet_infrastructure/sovereign/sovereign_treasury_rails_stack.py:243`
`route_vale_liquidity` returned `{"success": ok or True, ...}` — `success` was
unconditionally `True` regardless of transport or upstream outcome. Consumers:
`korenet_infrastructure/api/sovereign_wiring_router.py:220` (reads `res["result"]["success"]`,
not the outer key — unaffected) and `activate_full_stack`/`stack_status`.

**Fix.** `success` now derives truthfully: `ok and (data.get("success") is not False)`
— True only on HTTP 2xx AND no upstream failure marker (the unreachable-API
fallback sets `data["success"] = False`, so it correctly reports False).
Added honest `overallStatus`: `"DISPATCHED"` / `"UNCONFIRMED"`. Boolean-compat
preserved (still a `bool`).

**Residual noted (not changed, out of ~line-243 scope):** `hydrate_nostro`
(line ~138) still returns `"success": True` when it falls back to local
orchestrator registrations after the API probe fails. The fallback *did* perform
local work, so it is defensible, but it does not evidence the remote hydrate —
flagged for a future pass.

---

## Item 2 — `bank_onboarding_compat_router.py` residual compat stubs

**.NET investigation (KoreNet.API):**

| Python endpoint | .NET counterpart | .NET behaviour |
|---|---|---|
| `POST .../lick/verify` | `BankOnboardingEnhancedController.VerifyLickSignature` → `BankOnboardingLickService.VerifySignatureAsync` | **Derived**: DB lookup of stored signature (app+variant+signature, status `active`); `Valid=false` "Signature not found or expired" / "Invalid signature format" / ">24h expired". |
| `POST .../lick/verify-all/{id}` | `VerifyAllVariantsAsync` | Derived counts; `AllValid = invalid==0 && valid>0`. |
| `POST .../lick/lifecycle` | `ManageLifecycleAsync` | Mutates stored sigs (expire/revoke/rotate), returns `affectedSignatures`. |
| `GET .../lick/signatures/{id}` | `GetSignaturesAsync` | Returns persisted records (empty list if none). |
| `POST .../uv/run-all`, `uv/run/{id}` | `RunAllUvChecksAsync` / per-app variant | **Derived**: real per-variant checks → pass/reject/manual_review; per-app route **404s** when application not found. |
| `GET .../uv/results/{id}` | `GetUvResultsAsync` | Persisted check list (empty when none run). |
| `GET .../uv/compliance/{id}` | `GetComplianceSummaryAsync` | Derived flags/score/readinessStatus from stored checks (all-false/0/not_ready with zero checks). |
| `GET .../validation-gate` (store) | `BankOnboardingMonitoringService.RunValidationGateAsync` | **Derived** from DB: app exists, ≥10 non-reject UV checks, >0 active LICK sigs, ≥7 completed integrations, riskScore<70. |
| `POST /api/BankRegistration/validate-compliance` | `BankRegistrationController.ValidateJurisdictionCompliance` → handler | Real jurisdiction-compliance evaluation. |
| `GET /api/open-banking/regions/{r}/compliance` | `OpenBankingController.GetRegionalCompliance` → `IRegionalComplianceService` | Real per-region compliance info; null → not found. |
| `GET .../monitoring/pipeline` | `GetPipelineHealthAsync` | Computed metrics. |
| `GET /api/onboard/verify/{id}` | `BankOnboardingController.VerifyApplication` | `isValid = ValidationResult=="pass"` from stored app. |

**Conclusion: .NET returns verified-derived values everywhere — the Python
stubs were NOT parity.** Aligned to derive-or-UNVERIFIED.

**Changes — `korenet_infrastructure/services/bank_onboarding_compat_store.py`:**
- New persisted records: `_lick_signatures`, `_uv_results`, `_integration_runs`.
- `record_lick_signature` / `get_lick_signatures` / `verify_lick_signature`
  (24h expiry, marks expired — .NET parity) / `verify_all_lick_signatures` /
  `apply_lick_lifecycle` (expire/revoke/rotate with affected count).
- `get_uv_results` / `record_uv_results` / `get_uv_compliance_summary`
  (derived; zero checks → all flags False, score 0, `not_ready` — exactly
  what .NET returns for an app with no checks).
- `run_cross_integration` de-fabricated: every target now recorded
  `NOT_DISPATCHED` (`succeededCount: 0`, `status: "NOT_DISPATCHED"`) — no
  synchronizer is wired; the old unconditional `"succeeded"`/`"COMPLETED"` was fabricated.
- `run_validation_gate` rewritten to derive all checks from store state
  (application_exists, uv_checks_complete, lick_signatures_active,
  cross_integrations_complete, risk_score_acceptable) + the two
  service-asserted checks kept for .NET parity.
- `pipeline_health()` + `_pipeline_health_locked()`: `NOT_EVALUATED`
  (`DEGRADED` if error/critical events recorded) — never unconditional
  `HEALTHY`; `monitoring_dashboard().pipelineHealth` uses the same derivation.

**Changes — `korenet_infrastructure/api/bank_onboarding_compat_router.py`:**
- `lick/generate` + `lick/generate-all` persist real signatures (only
  `status=="active"` with non-empty signature — `KEY_UNAVAILABLE` payloads
  are not stored).
- `lick/verify` → `store.verify_lick_signature` (valid False + reason when
  no match — was unconditional `valid: True`).
- `lick/verify-all` → derived counts (`totalChecked/validCount/invalidCount/
  allValid/results`) — was `allValid: True`.
- `lick/lifecycle` → `store.apply_lick_lifecycle` (real affected count).
- `lick/signatures/{id}` → persisted records — was freshly minted payloads
  masquerading as stored signatures.
- `uv/run-all` → per-variant `result: "not_run"`, `overallResult:
  "UNVERIFIED"`, `allPassed: False` + warning event recorded.
- `uv/run/{id}` → same honest payload + **404 when application unknown**
  (.NET parity).
- `uv/results/{id}` → persisted list (empty until a real engine runs) —
  was fabricated all-pass rows.
- `uv/compliance/{id}` → derived summary (all-False/0/not_ready with no
  checks) — was `compliant: True, overallResult: "pass"`.
- `monitoring/pipeline` → `store.pipeline_health()`.
- `onboard_verify` → `verified`/`isValid` derived from the stored validation
  gate (`not_evaluated` when none run) — was unconditional `verified: True`.
- `BankRegistration/validate-compliance` → `valid: "UNVERIFIED"`,
  `complianceStatus: "UNVERIFIED"` — was `PASS`.
- `open-banking/regions/{r}/compliance` → `compliant: "UNVERIFIED"`,
  `frameworks: []` — was `compliant: True` + asserted frameworks.
- `open-banking/sync/accounts` → kept `lick_validated` key for compat, added
  `lick_signature_verified: False` + `lick_note` (header presence ≠ verified).

**Test update (justified):** `tests/test_bank_onboarding_compat_routes.py`
asserted the fabricated contract (`gate.passed is True`,
`succeededCount == 7`). Updated to assert the honest contract
(`passed is False`/`overallResult == "fail"`, `succeededCount == 0`/
`NOT_DISPATCHED`). 7/7 pass.

**Residuals for owner/next wave:** `run_validation_gate`'s
`monitoring_active`/`audit_trail_intact` checks remain asserted-true —
identical to .NET (parity, not a Python-only lie). `enhanced_orchestrate_
integrate_all` inherits the honest cross-integration/gate results.

---

## Item 3 — PDF text fabrication sweep

**Method:** scanned `Scripts/*.py` + repo-root `*.py` for PDF libraries
(reportlab/fpdf/pdfkit/SimpleDocTemplate/canvas) AND status keywords
(SPENDABLE/POSTED/SETTLED/BANK-ISSUED/COMPLETED).

**Result: 949 candidate files** (180 with payment-document names:
pop/proof/slip/remittance/confirmation/custody/statement/pay_pack/settlement).
This is far beyond a "small fix" — full sweep needs a dedicated wave.

**Fixed (6 files):**

1. `reissue_barclays_498m_gbp_iom_leighton_garnet_koreid_ca5bcd38.py`
   (the exact file W11-VAULT-PAIR flagged). `generate_pay_pack_v777_for_
   beneficiary` now takes an `evidence` dict built in `main()` from the real
   dispatch results (`gfo_results`, `transfer_result`, `monitoring_result`,
   `last_mile_result`) — fails closed to UNCONFIRMED when absent. Relabelled
   inside the PDF: CUSTOMER VISIBLE FLAGS (CREDITED/RELEASED/SPENDABLE/
   SETTLEMENT CONFIRMED → derived/UNCONFIRMED), APO Current State, fund-access
   instructions, black-screen flags + GFO/CLSL/LCR/SHADE block, debit/credit
   ledger `POSTED`/`POSTED - CREDITED - SPENDABLE`/`SYNCED->ANCHORED->VERIFIED`,
   trace tables (DELIVERED/CREDITED/SPENDABLE/MATCHED/PASSED/CONFIRMED →
   UNCONFIRMED), 16-op GFO log (`COMPLETED` → per-op derived
   DISPATCHED/REJECTED/UNCONFIRMED/NOT_DISPATCHED), release-notes workflow
   (`COMPLETED` → per-step derived status, `RELEASED` →
   DISPATCHED_UNCONFIRMED/UNCONFIRMED), UETR-visibility YES/TRUE flags →
   UNCONFIRMED, KYC/AML/sanctions certification STATUS column → UNVERIFIED
   (no screening engine ran), compliance cert + support text rewritten,
   LICK "variants verified" → "signed locally — verification UNCONFIRMED",
   UV "ACTIVE with OmniVision" → "UNVERIFIED". Added an honest STATUS banner
   under the document header.
2. `Scripts/generate_lloyds_proof_of_payment.py` — `Status` fallback
   `"POSTED"` → `"UNCONFIRMED"` (was the only unconditional fabrication;
   other fields already derive from supplied records).
3. `generate_absa_bank_remittance_slip.py` — escrow `status`, doc `Status`,
   `PAYMENT SUCCESSFUL` banner, JSON `status`, console → UNCONFIRMED.
4. `generate_absa_treasury_domestic_eft_remittance_slip.py` — same pattern
   (`SETTLED`/`SETTLED - FUNDS TRANSFERRED` → UNCONFIRMED variants).
5. `generate_bank_branded_pop_slips_3x_us.py` — added `_pop_evidence_status`
   deriving from `pop_data["api_status"]` (LIVE_RESPONSE →
   DISPATCHED_UNCONFIRMED, else UNCONFIRMED) across all 4 PDF builders;
   receiver-side credit claims → `UNCONFIRMED - NO BANK CREDIT EVIDENCE`;
   CREDITED stamp recoloured red + relabelled.
6. `generate_50m_eur_barclays_abn_amro_pop_pdf.py` — fully fabricated POP
   (zero dispatch calls in the script). All asserted states relabelled
   UNVERIFIED / ASSERTED_LOCAL_ONLY / NOT_DISPATCHED; gpi ACCC →
   "UNVERIFIED - NO GPI EVIDENCE"; AML table → UNVERIFIED; fake
   "[DIGITALLY SIGNED]" signatory blocks → "[NOT APPLIED - TEMPLATE]";
   certification text replaced with an explicit de-fabrication notice.

**Already guarded (verified, no change):** `Scripts/paypack777_template.py`
contains a claim-detection regex that renders SETTLED/SPENDABLE/POSTED claims
as `pending` — honest by design.

**Residual (~940 files):** remaining candidates include many one-shot
historical `execute_*`/`generate_*` scripts that embed the same literal
assertions inside PDF builders (e.g. `generate_barclays_498m_gbp_iom_
leighton_garnet_pay_pack_v777.py`, `generate_absa_259m_zola_taxi_pay_pack_
pdf_v7_7_7.py`, `generate_7777m_settlement_packs.py`, `execute_*_pay_pack.py`
variants, custody/statement generators). Recommend a dedicated PDF-truth
wave with per-file dispatch-variable wiring; list captured at
`/tmp/w12_pdf_candidates.txt` during analysis (949 paths, Scripts+root only).

---

## Files touched

- `korenet_infrastructure/sovereign/sovereign_treasury_rails_stack.py`
- `korenet_infrastructure/services/bank_onboarding_compat_store.py`
- `korenet_infrastructure/api/bank_onboarding_compat_router.py`
- `tests/test_bank_onboarding_compat_routes.py` (assertions updated to honest contract)
- `reissue_barclays_498m_gbp_iom_leighton_garnet_koreid_ca5bcd38.py`
- `Scripts/generate_lloyds_proof_of_payment.py`
- `generate_absa_bank_remittance_slip.py`
- `generate_absa_treasury_domestic_eft_remittance_slip.py`
- `generate_bank_branded_pop_slips_3x_us.py`
- `generate_50m_eur_barclays_abn_amro_pop_pdf.py`

## Receipts

- `python -m py_compile` — all 10 touched files: **OK**
- `python -m pytest tests/test_bank_onboarding_compat_routes.py -x -q` → **7 passed**
- `git status --porcelain` on touched paths — modified, **not committed**
- No BeneficiaryCredit minted anywhere.
