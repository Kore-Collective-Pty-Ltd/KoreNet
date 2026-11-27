# W3-BYPASS-FIX — Settlement-Truth Remediation Report

**Scope:** remediation of `docs/omega-master-directive/fleet/BYPASS-AUDIT.md`
findings H1, H2, H4, M1(partial), M4, M5 against the canonical controls in
`services/shared/payment_truth.py` (`InternalOutcomeDecision` /
`OutcomeDecisionLog`, `BeneficiaryDestinationGuard`, `DestinationAmendment`,
`EvidenceClass`).

**Canonical rule applied everywhere:** an internal credit / rail status /
caller assertion is NEVER beneficiary credit. Every internal→beneficiary
promotion is routed through a KoreID-chained `InternalOutcomeDecision`
recorded via `OutcomeDecisionLog`; where authenticated beneficiary-credit
evidence is absent the path fails closed (non-spendable write, `fail_closed`
decision, HTTP 409/422, or explicit `BLOCKED` status) rather than writing
spendable/settled state. `beneficiary_account_number` is never mutated after
authentication unless an authorised `DestinationAmendment` exists.

All edited files pass `python -m py_compile`.

---

## 1. `Scripts/finalize_csrb_disbursements_20261020.py` (audit H1)

- Added `services/shared` to `sys.path`; imports `payment_truth` and creates a
  module-level `OutcomeDecisionLog` (`_DECISIONS`, decider
  `script:finalize_csrb_disbursements_20261020`).
- New helper `_vault_delivered(cur, cid, md, report)` records **two**
  KoreID-chained decisions per row before any write:
  - `accept_for_purpose` on scope `internal_vault_delivery:{cid}`
    (evidence_ref = vault-balance audit ref) — authorises ONLY the internal
    classification;
  - `fail_closed` on scope `beneficiary_credit_promotion:{cid}` — the refused
    spendable/settled promotion, `next_authorised_action` = attach
    authenticated BENEFICIARY_CREDIT evidence.
- Steps 1, 2, 4 (previously `SET status='SETTLED', is_spendable=1,
  settled_at=now`) now write `status='VAULT_DELIVERED',
  classification='INTERNAL_VAULT_DELIVERY', is_spendable=0, settled_at=NULL`.
  **No `SETTLED`/`is_spendable=1` write remains.** SELECTs are predicate-
  filtered on `status='PENDING'` so re-runs are idempotent.
- Steps 3 (`SUPERSEDED`) and 5 (`VOID-UNFUNDED-VAULT`) unchanged — they are
  honest demotions/voids, not spendable promotions.
- Report gains `decisions[]` (full decision records), per-step
  `blockedSettlementPromotions`, top-level `status` =
  `BLOCKED`/`COMPLETED` and `beneficiaryCreditPromotion` =
  `BLOCKED_NO_AUTHENTICATED_EVIDENCE` when promotions were refused.

## 2. `Scripts/rb_csrb_paired_wallet_funding_001.py` (audit H2)

- Imports `payment_truth`; module-level `OutcomeDecisionLog` + helpers
  `_record_decision`, `_block_spendable_promotion`,
  `_destination_amendments` (builds `DestinationAmendment` chain from
  `parameters.destinationAmendments`, keyed by allocationId / correlationId /
  `"*"`; only `authorised`+`authorisedBy` amendments are effective).
- Row SELECT now also fetches `beneficiary_account_number` (appended column;
  existing positional indices unchanged).
- **IN_TRANSIT + settle_ref branch (~:405):** a bank ack / rail payment id is
  RAIL_SETTLEMENT evidence at most. The `SETTLED`/`VISIBLE_AND_SPENDABLE`/
  `is_spendable=1` UPDATE is removed; a `fail_closed` decision is recorded and
  the row reports `awaitingBeneficiaryCreditEvidence` /
  `blockedPromotion: true`.
- **Crypto lane beneficiary mutation (~:435):** the unconditional
  `UPDATE ... SET beneficiary_account_number=?` is removed. The effective
  destination = last authorised amendment destination else the declared lane
  `destinationAccountId`. If the row's authenticated account differs: without
  an authorised amendment the row is rejected
  (`beneficiaryDestinationMutationRejected`, `fail_closed` decision, counted
  in `leg2Funding.failed`); with one, the UPDATE runs only then and an
  `accept_for_purpose` amendment decision is recorded first.
- **Crypto dispatch promotion (~:531) and ZAR SAMOS dispatch promotion
  (~:622):** rail-reported `SETTLED/FINAL_SETTLED/COMPLETED/CONFIRMED/SUCCESS`
  (`RAIL_SETTLED_STATUSES`) can no longer write `SETTLED`/
  `VISIBLE_AND_SPENDABLE`/`is_spendable=1`. A `fail_closed` decision is
  recorded (evidence_ref = tx/rail ref) and the row advances only to
  non-spendable `IN_TRANSIT_TO_PAIRED_WALLET` with
  `settlement_reference`/`uetr`. Outcome strings:
  `dispatchedAwaitingBeneficiaryCredit` (was `postedOnSettlementEvidence`).
- `instruct` lane (`railsync.canonical_payment` INSERT) unchanged — it already
  writes honest `INSTRUCTION_RECORDED`/`PENDING_EVIDENCE`/
  `bankInstructionSent:false`.
- Run result gains `decisions[]`; CLI/parameters contract preserved
  (`execute`, `sourceCorrelationId`, `allocationIds`, `vaultCreditOnly`,
  `destinationAmendments` are additive-optional).

## 3. `Scripts/promote_emergency_payroll_customer_layer_omega777.py` (audit H4)

- Imports `payment_truth`; module-level `OutcomeDecisionLog` (decider
  `script:promote_emergency_payroll_customer_layer_omega777`).
- `_build_reconciliation`: the `bank_credit = settled_d` /
  `ASSUMED_FULL_BANK_CREDIT` / `korenet_settlement_equals_beneficiary_credit`
  fallback is removed. Missing override evidence now yields
  `status="NOT_EVIDENCED"`, `beneficiary_bank_credit=0.00`,
  `available_m1=0.00`, `source="NO_BENEFICIARY_CREDIT_EVIDENCE"`.
- `_enrich_epr_settlement`: unevidenced settlements get
  `visibilityState/status="PENDING_EVIDENCE"`, `portalVisibility="LIMITED"`,
  `spendableAmount=0.0`, `customerLayer="BLOCKED"` — never `SPENDABLE`.
- `post_customer_layer`: `NOT_EVIDENCED` items are skipped entirely — no
  `/api/v1/client-apps/update` BALANCE_UPDATE is posted; counted in new
  `blocked` field of the result.
- `main()`: records one `InternalOutcomeDecision` per payroll employee —
  `fail_closed` (`KORENET.REQUIRE_BENEFICIARY_CREDIT_EVIDENCE`) for
  NOT_EVIDENCED, `accept_for_purpose`
  (`KORENET.BENEFICIARY_CREDIT_EVIDENCED`, evidence_ref = recorded credit
  evidence/uetr/reference) otherwise. Decisions are embedded in the run
  report under `outcomeDecisions[]` with top-level
  `beneficiaryCreditPromotion` status. If `payment_truth` is unavailable the
  script exits 1 (`BLOCKED`) on non-dry-run — it cannot govern promotions
  ungoverned.
- `refresh_visibility_registry` summary gains `notEvidencedCount`.

## 4. `Scripts/rb_gab_cyrus_usd_9500000_settlement_001.py` (audit M1-adjacent)

- Imports `payment_truth`; module-level `OutcomeDecisionLog`.
- `apply_treasury_owner_override` (~:222) now **requires** the decision log:
  records `accept_for_purpose` on scope
  `escrow_settlement:{escrowId}:treasury_owner_override` (decider = owner
  email, evidence_ref = runbook + owner instruction) BEFORE the signer-field
  UPDATE and audit_trail INSERT. The decision id is written into the
  audit_trail details and returned into `evidence["treasuryOverrideDecision"]`.
  If `payment_truth` is unavailable the function raises — the override fails
  closed. The dispatch leg still stops at `SETTLED_INTERNAL` and does not
  claim external bank credit (unchanged, already honest).

## 5. `services/korepay/app.py` (audit M5)

- `settle_payment` (`/api/v1/payments/{id}/settled`) no longer trusts the
  caller-minted `decision` body. It calls `_resolve_recorded_decision`, which:
  - requires `decision.decision_id`/`decisionId` resolving in the durable
    index — missing/unknown id → **HTTP 409**;
  - rejects any echoed decision fields (`decision`/`verdict`, `scope`,
    `rule_id`/`rule`, `rule_version`, `evidence_ref`/`evidence`, `decider`,
    `next_authorised_action`/`nextAction`) that disagree with the recorded
    record — tamper → **HTTP 409**;
  - rejects recorded `fail_closed` decisions → **HTTP 409**.
- New durable decision plane: `POST /api/v1/outcome-decisions`
  (`OutcomeDecisionReq`) records an `InternalOutcomeDecision` via
  `OutcomeDecisionLog` (KoreID-chained, parent-linked), appends it to an
  in-memory index AND a JSONL file at `KOREPAY_DECISION_LOG_PATH` (loaded once
  at first use — survives restarts wherever the volume does). Append failure
  → 503 (decision is never un-durable). Optional
  `KOREPAY_AUTHORISED_DECIDERS` env restricts which `decider` values may
  record. The recorded record (not caller fields) is passed to the domain's
  `mark_settled`, which still enforces its own shape/fail_closed contract.
- Verified live: minted decision → 409; recorded decision → 200 `settled`;
  tampered `decider` → 409; unknown id → 409; JSONL reload across process
  restart resolves correctly.

## 6. `services/koretreasury/app.py` (audit M5)

- `SettledReq` gains the missing `decision: Dict[str, Any]` field (previously
  absent — `mark_settled` could never receive authority and always raised).
- `mark_settled` (`/api/v1/sweeps/{id}/settled`) now resolves
  `decision.decision_id` against the same durable decision plane as korepay
  (`KORETREASURY_DECISION_LOG_PATH`, `KORETREASURY_AUTHORISED_DECIDERS`,
  `POST /api/v1/outcome-decisions`, identical `_resolve_recorded_decision`
  semantics). Missing decision → 422 (required field); caller-minted or
  tampered → 409; `fail_closed` record → 409. The resolved record is passed
  to `SweepInstruction.mark_settled` which stores it as `settlement_decision`.
- Verified live: no decision → 422; minted decision → 409; recorded
  `decision_id` → 200 `settled`.

## 7. `services/external_integrations/vale_webhook_endpoint.py` (audit M4)

- `_vale_write_gate` split by operation: `POST /api/vale/payment` and
  `/api/vale/transfer` (real money movement) now require `X-Kore-Service-Key`
  matching **`VALE_SERVICE_KEY` only** — the four unrelated shared keys
  (`KORENET_SERVICE_SECRET`, `CRM_API_KEY`, `CRM_SERVICE_SECRET`,
  `PAYROLL_CRM_API_KEY`, `CRM_SERVICE_API_KEYS`) are no longer accepted for
  payment initiation. Unset `VALE_SERVICE_KEY` → fail closed (403,
  `vale_payment_requires_dedicated_service_key`). Other mutating `/api/vale/*`
  calls keep the legacy shared-key gate. `/webhooks/vale` signature path
  unchanged.

---

## Fail-closed paths (summary)

| Path | Trigger | Behaviour |
|---|---|---|
| finalize script | any vault-balance settle candidate | `VAULT_DELIVERED`/`INTERNAL_VAULT_DELIVERY`, `is_spendable=0`; `fail_closed` decision recorded; report `status=BLOCKED` |
| rb_csrb IN_TRANSIT+settle_ref | rail ack present | no spendable write; `fail_closed` decision; `awaitingBeneficiaryCreditEvidence` |
| rb_csrb beneficiary mutation | row account ≠ effective destination, no authorised amendment | row rejected, `fail_closed` decision, counted failed |
| rb_csrb rail/crypto "settled" status | status ∈ RAIL_SETTLED_STATUSES | `IN_TRANSIT_TO_PAIRED_WALLET` only + `fail_closed` decision |
| payroll promotion | no `beneficiary_bank_credits.json` override | `NOT_EVIDENCED`, `available_m1=0`, no client-apps POST, `fail_closed` decision |
| payroll script | `payment_truth` unimportable | exit 1 `BLOCKED` (non-dry-run) |
| GAB treasury override | `payment_truth` unimportable | `RuntimeError` — no signer write |
| korepay/koretreasury settled | missing/unknown/tampered/fail_closed `decision_id` | HTTP 409/422; durable log append failure → 503 |
| vale payment/transfer | key ≠ `VALE_SERVICE_KEY` or env unset | HTTP 403 |

## Test results

- `python -m py_compile` — all 7 edited files: **PASS**.
- `services/korepay`: 3 failures in `test_api.py`
  (`test_payment_settlement_flow_gated`, `test_payment_return_flow`,
  `test_settled_requires_durable_decision`) — all post the **old** inline
  `DECISION` fixture without `decision_id`; under the remediated contract
  caller-minted decisions are correctly rejected (409). Tests encode the
  bypassed contract and need updating to record via
  `POST /api/v1/outcome-decisions` first (test files were outside the
  permitted edit set).
- `services/koretreasury`: `test_api.py::test_sweep_lifecycle_gated_settlement`
  and `test_koretreasury.py::test_sweep_full_lifecycle_propose_only` fail —
  they call `mark_settled` with no decision, which the domain already
  rejected before this change (pre-existing latent defect noted in the
  audit); `test_sql_store.py` errors are environmental (`pyodbc`/SQL
  unavailable), unrelated.
- Manual end-to-end verification of the new decision flow: **PASS** for both
  services (record → settle 200; minted/tampered/unknown → 409; JSONL reload
  across restart resolves).

## Notes / follow-ups for the parent agent

- `services/korepay` `POST /api/v1/batches/{id}/submitted` (`SubmittedReq`)
  still accepts an inline caller-minted `decision` — same self-attestation
  pattern as M5 but outside the permitted edit region; recommend the same
  `decision_id` resolution be applied there.
- `OutcomeDecisionLog` in the scripts is in-process; durability is provided
  by the run evidence JSON (`rb_csrb` writes an evidence digest file) and the
  report payloads. If cross-run durability is required, persist the decision
  dicts to a JSONL/DB sink (the services already demonstrate the pattern).
- Deploy note: `VALE_SERVICE_KEY`, `KOREPAY_DECISION_LOG_PATH` /
  `KOREPAY_AUTHORISED_DECIDERS`, `KORETREASURY_DECISION_LOG_PATH` /
  `KORETREASURY_AUTHORISED_DECIDERS` are new env knobs; unset decision-log
  path = in-memory index only (still fail-closed, not durable).
- `rb_csrb` crypto lane now requires `parameters.destinationAmendments` for
  any row whose stored `beneficiary_account_number` differs from the lane
  deposit address — operators must supply authorised amendments or the row
  is rejected (intended fail-closed behaviour).
