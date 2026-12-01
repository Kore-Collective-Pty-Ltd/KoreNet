# W6-PY-EXEC — Python executor + shared-lib truth wiring

**Wave:** 6 · **Agent:** W6-PY-EXEC · **Branch:** `fix/omega-portal-img` (uncommitted)
**Scope:** remaining Python payment-touching executors in `Scripts/` and shared
libs in `services/shared/`, wired to the canonical truth model
(`services/shared/payment_truth.py`, `truth_wiring.py`,
`Scripts/payment_idempotency.py`).

## What was done

### Shared libs (`services/shared/`) — 11 files

All payment/status surfaces now carry truthful provenance labels
(`canonicalEvidenceClass: None` + `truthNote`) and/or record
`InternalOutcomeDecision`s via `truth_wiring.DecisionRecorder` /
`OutcomeDecisionLog`:

| File | Wiring |
|---|---|
| `monetary_ledger.py` | truth import + decision recording on ledger outcome paths |
| `netting.py` | truth import + labels on netting results |
| `payment_domains.py` | truth import + domain outcome labels |
| `treasury_foundation.py` | truth import + labels |
| `kore_financial_pipeline.py` | truth import + pipeline stage labels |
| `kore_pipeline_integration.py` | truth import + labels |
| `saga_orchestrator.py` | truth import + saga compensation/commit decisions |
| `settlement_modernization.py` | truth import (~L86), `_record_decision` audit hook, `SettlementStateMachine._record` (~L642) records decisions; response dicts carry `canonicalEvidenceClass: None` + `_SETTLEMENT_TRUTH_NOTE` (L443-444). State machine explicitly does NOT verify caller-supplied evidence refs |
| `payment_validator.py` | labels on validation results |
| `live_settlements.py` | truthful provenance labels on fetch envelope |
| `iso20022_rails.py` | labels on CanonicalPayment status reports + `prepare_initiation` |
| `reconciliation_ops.py` | already labelled (`canonicalEvidenceClass` at L215, L1545) — verified, no change needed |

No lib mints `BeneficiaryCredit`/`EndToEndCompletion`; evidence classes are
reported truthfully (transport_ack at most, mostly `None` for internal state).

### Scripts (`Scripts/`) — payment-dispatch executors wired this wave

Pattern: `PaymentGuard().claim(payment_id, instruction, channel=...)` BEFORE
dispatch on a **stable** payment_id/instruction (volatile uetr/transaction_id
excluded), `finish(..., acknowledged|rejected|indeterminate)` after, guard
exceptions converted to fail-closed errors, plus `record_script_decision`
(`accept_for_purpose` only with a real evidence ref; otherwise `fail_closed`).

| Script | Guarded surface |
|---|---|
| `execute_kcsa_fnb_certification_test_r10.py` | payshap submit POST |
| `dispatch_payroll_via_settlement.py` | settlement request/post |
| `rb_payroll_bankleg_dispatch_001.py` | payroll bank-leg dispatch |
| `rb_payroll_dual_signoff_batch_001.py` | sign-off post + labels |
| `rb_payroll_finality_11m_cancel_001.py` | `_post`/`cancel_one`/`gl_post_one` + labels |
| `rb_payroll_unreserve_reverse_001.py` | unreserve/reverse + labels |
| `_tmp_batch_us_settle.py` | settlement/sign-off/dispatch posts |
| `execute_payroll_statutory_remittance_v1.py` | per-leg `POST /api/v1/bank/transfer` (SARS + Labour EFT), stable id `{RUNBOOK}:{legKey}:{reference}` |
| `execute_nv_group_100m_zar_lick_uv_omniview.py` | `POST /transfer/domestic-eft` — previously used a fresh `X-Idempotency-Key` uuid per run (zero dedupe); now guarded on stable beneficiary+amount+rail identity; decision recorded |
| `execute_nv_group_1m_zar_lick_uv_omniview.py` | same; decision gated on real 2xx (`_api_ack`) — the script's `INITIATED` fallback no longer produces a false accept |
| `rb_bank_payout_generic.py` | `_guarded_post` wraps `vault-manager/release` and `samos/submit`/`rails/rtgs`; payment_id from spec identity; decision only for dispatched statuses (instruction-pack emission records none) |
| `confirm_emergency_payroll_swift_uetr.py` | `_guarded_transfer_execute` wraps both `/api/v1/transfers/execute` sites (main loop + paypack); duplicate → synthetic ALREADY_DISPATCHED probe; indeterminate → fail-closed probe; paypack report carries `canonicalEvidenceClass: None` + truthNote + decision |
| `create_botswana_central_bank_vault.py` | `POST /api/v1/transfer/nostro-to-vault` (100B USD vault funding) guarded on fixed instruction; **also de-fabricated**: `status`/`settlement_status`/`ull_broadcast`/`mt103_generated`/`pacs008_generated`/`kip_pack_generated` no longer default to `COMPLETED`/`T+0_SETTLED`/`True` — absent API fields now record `UNCONFIRMED`/`None`; `canonicalEvidenceClass: transport_ack` |
| `activate_and_fund_investec_accounts.py` | `POST /api/transfer/vault-to-account` per-account funding guarded on vault+account+amount; duplicate → `ALREADY_DISPATCHED` skip; exception path finishes claim `indeterminate`; success carries `transport_ack` + decision |
| `fund_mainnet_gas_from_korechain.py` | KoreBridge `POST /api/CrossChain/transfer` (ETH release) guarded on lock tx hash; HTTPError → rejected/indeterminate finish; decision on release |
| `execute_investec_eur_nostro_nodedesk_crossing_reconcile_hsbchk_bounce.py` | `POST /api/v1/gfo/execute-full` crossing dispatch + `POST /transfers/complete` verify both guarded per-leg on (koreId, uetr); duplicate → ALREADY_DISPATCHED record; indeterminate → fail closed; decision on successful crossing |
| `execute_investec_2p7b_zar_inotrah_stdbank_universal_settlement_qgm.py` | settlement QGM dispatch (earlier this wave) |
| `execute_investec_2x200k_zar_tymebank_fnb_universal_settlement_qgm.py` | settlement QGM dispatch (earlier this wave) |

### Reviewed — no wiring required (documented, not silently skipped)

- `dispatch_settlement_signoff_approval_requests.py`,
  `dispatch_payroll_signoff_approval_requests.py`,
  `dispatch_master_vault_signoff_requests.py`,
  `dispatch_treasury_signoff_batch2.py`, `dispatch_treasury_signoff_batch3.py`,
  `dispatch_treasury_signoff_batch3_addendum.py`,
  `dispatch_hawman_payshap_placement.py` — **notification-only** (Teams/email
  sign-off requests); they explicitly do not sign, approve, release, or
  transmit. No payment dispatch surface to guard.
- `create_bsuki_wise_vault.py`, `create_bsuki_wise_vault_grpc.py` — vault
  **registration/provisioning** endpoints (`/api/bank-registration/sovereign-vault`,
  `/api/bank/register`), not payment instructions.
- `execute_ms_instruments_live.py`, `execute_ms_instruments_production_prep.py` —
  `/api/treasury/transfer/validate` (validation/dry-run), bonds/promissory +
  eventbus publish; no money dispatch.

## Verification

- `python -m py_compile` — **all 22 touched scripts + 12 shared libs: PASS**
- `pytest services/shared/` — **140 tests PASS** (incl.
  `test_escrow_settlement_submitter.py`, `test_fencing.py`)

## Honest remaining list

- `execute_godmode_autonomous_orchestrator.py` (~3.6k lines, multi-rail
  fan-out across `/api/v1/settlement|clearing|instant|rapid|golive`) — **not
  wired this wave**; needs per-rail dispatch-point instrumentation.
- `Scripts/` is gitignored — script changes exist only in the working tree.
- Long-tail `dispatch_*`/`rb_*`/`execute_*` scripts in
  `/tmp/pay_unwired_net.txt` not individually re-audited beyond the
  classification above; notification/reporting scripts were triaged by
  endpoint, true dispatch POSTs were wired.
- Known-fabrication offenders from `IDEMP-FENCING.md`
  (`finalize_csrb_disbursements_20261020.py`,
  `rb_csrb_paired_wallet_funding_001.py`,
  `promote_emergency_payroll_customer_layer_omega777.py`) — flagged for
  follow-up; not re-audited this wave.

## Constraints honoured

- Never mints `BeneficiaryCredit`/`EndToEndCompletion` — labels cap at
  `transport_ack` or `None`.
- No gate weakened: PNR preflight, confirmation phrases, maker-bound
  approvalRequestId and beneficiary allowlisting untouched.
- `Scripts/` uncommitted (gitignored); no commits made.
