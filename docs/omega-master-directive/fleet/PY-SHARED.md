# PY-SHARED — Python Settlement-Truth Controls

Fleet work item: implement the Python settlement-truth controls in
`services/shared/` (FastAPI is the primary dev service). Delivered under Benjii
Prime orchestration. Extends the existing shared-module family — it duplicates
none of `bank_acknowledgement_guard` (counterparty statements), `decision_log`
(governance decisions), `saga_orchestrator` (compensation), or `execution_guard`
(approval binding). No PNR / gate logic was touched or weakened.

## Files

| File | Purpose |
|---|---|
| `services/shared/payment_truth.py` | Settlement-truth controls (all below) |
| `tests/test_payment_truth.py` | 32 pytest cases covering every control |

## Controls provided (`payment_truth.py`)

- **`BeneficiaryDestinationGuard`** — classifies the observed terminal outcome
  of a `PaymentInstruction` (beneficiary account + optional `final_destination`
  + ordered `DestinationAmendment` chain) into exactly one of:
  `intermediate`, `beneficiary_credited`, `vault_delivered_instructed`,
  `vault_delivered_violation`. Vault delivery counts as instructed ONLY when the
  effective instruction (instruction or last **authorised** amendment) names
  that vault. Unauthorised amendments are never honoured. Delivery to an
  unnamed account raises `DestinationViolation` rather than being mislabelled.
- **`EvidenceClass` + `FactLedger.record_fact()`** — five strictly independent
  evidence classes: `TRANSPORT_ACK`, `RAIL_SETTLEMENT`, `DESTINATION_POSTING`,
  `BENEFICIARY_CREDIT`, `END_TO_END`. One class never implies another.
  `BENEFICIARY_CREDIT` requires the payment to be registered (instructed
  amount/currency), `authenticated=True`, and an exact payment_id + amount +
  currency match. `END_TO_END` requires a recorded beneficiary-credit fact or an
  instructed-vault terminal delivery backed by a destination-posting fact.
- **`InternalOutcomeDecision` + `OutcomeDecisionLog`** — durable, KoreID-chained
  records `{decision, scope, rule_id, rule_version, evidence_ref, decider,
  next_authorised_action, ts}` (`decision ∈ {fail_closed,
  accept_for_purpose}`). `require_decision(scope, authorised_deciders=…)`
  returns the fail-closed default whenever authority is absent or ambiguous
  (conflicting records for a scope). Decisions are strictly scoped. A decision
  id (`KID-IOD-*`) is an internal opinion and is **rejected** as
  beneficiary-credit / end-to-end evidence by `record_fact`.
- **`AtomicLegLedger`** — persists each external leg (`open_leg` /
  `transition`) under an explicit transition table. `SETTLED` and `REVERSED`
  require `evidence_ref` — no finality or reversal claim without evidence.
  `INDETERMINATE` is first-class and re-resolvable; `REVERSED` is terminal.
  `payment_outcome()` honestly reports `partial` / `indeterminate` / `failed`
  / `reversed` / `complete` / `in_flight`. Storage is any `MutableMapping`
  (file/DB-agnostic).
- **`PaymentDedupe`** — idempotency on `(payment_id, instruction_hash)` across
  retries, callbacks and failover. Repeat = `duplicate=True` (do not resubmit);
  same payment_id under a different hash = `DedupeConflict` (fail closed).
  Storage-hook protocol (`DedupeStore`) with `InMemoryDedupeStore` and
  fsynced `JsonlDedupeStore` provided. `instruction_digest()` gives a canonical
  sha256 of the instruction payload.
- **`require_live_posture()`** — owner directive encoded: simulation / dry-run /
  shadow is NEVER the default posture for money-moving flows; ambiguous or
  simulated modes raise `ExecutionPostureError`. All existing gates (PNR
  preflight, approval matrix, execution guard) remain fail-closed and intact.

## Test results

```
python -m pytest tests/test_payment_truth.py
32 passed in ~24s
```

Coverage: internal credit fail-closed (unauthenticated, unregistered,
amount/currency mismatch), instructed vs uninstructed vault (incl. authorised
and rogue amendments, misdelivery), evidence-class independence, END_TO_END
gating, internal-decision-ids rejected as credit evidence, dual-fact partial
and indeterminate leg outcomes, settled/reversed evidence requirements, dedupe
across retry/callback/failover (in-memory + JSONL store), decision-ledger
scoping/authority/conflict, ambiguous-timeout no-resubmit, and live-posture
enforcement.

## Conventions followed

Pure standard library; deterministic; offline-testable; `koreid` minting for
fact/leg/decision ids; `clock`/`event_sink` injection; `__all__`; fail-closed
error hierarchy rooted at `PaymentTruthError` — matching the shared-module
style of `bank_acknowledgement_guard`, `decision_log`, `saga_orchestrator`,
`execution_guard`.
