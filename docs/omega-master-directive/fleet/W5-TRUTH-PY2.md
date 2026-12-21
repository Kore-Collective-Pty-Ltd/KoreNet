# W5-TRUTH-PY2 — Wave-5 Payment-Truth Remediation, Round 2 (Python services)

Scope: the remaining PARTIAL/UNWIRED Python rows of `TRUTH-ADOPTION.md` not
covered by W4-TRUTH-PY.md — the proposal/domain services, the payment
executors, the reporting surfaces, and `external_integrations`. Canonical
controls: `services/shared/payment_truth.py`
(`PaymentDedupe`/`JsonlDedupeStore`, `OutcomeDecisionLog`/
`InternalOutcomeDecision`, `EvidenceClass` vocabulary,
`require_live_posture`, `AtomicLegLedger`, `FactLedger`).

New shared helper: `services/shared/truth_wiring.py` — optional
`payment_truth` import with `services/shared` `sys.path` fallback, a durable
`DecisionRecorder` (KoreID-chained `OutcomeDecisionLog` + JSONL append gated
on `*_DECISION_LOG_PATH` env), `build_dedupe()` store selection, and
`canonical_label()`/`instruction_digest()` passthroughs. Every consumer uses
optional-import posture: when the canonical module is absent the helpers
degrade loudly (logged warning, `None`) rather than crashing — identical
doctrine to the Wave-3/4 pattern.

---

## Per-service status

### WIRED — durable outcome decisions + honest evidence labels

All domain services below are propose-only / internal-book services. None of
them can ever hold rail-settlement, destination-posting, or
beneficiary-credit evidence, so every payment-adjacent response now carries
`canonicalEvidenceClass: null` + a `truthNote` stating exactly what the
status claim is (internal claim vs verified evidence). Every
workflow-advancing payment transition is preceded by a durable
`InternalOutcomeDecision` (`accept_for_purpose`, KoreID-chained,
JSONL-appended when `*_DECISION_LOG_PATH` is set; in-memory otherwise).

| Service | Transitions recorded / labelled |
|---|---|
| `services/korebilling` | `propose-charge`, `paid` (mark_paid vs caller `payment_reference`), `propose-refund` |
| `services/korefees` | `propose-charge`, `charged`, `propose-payout`, `settled` |
| `services/korecollect` | `payment`, `propose-writeoff`, `writeoff`, `installment`, `propose-dispatch`, `sent` |
| `services/korecustody` | `credit` (settled-receipt claim — labelled unverified), `propose-debit`, `match`, `propose-settlement` |
| `services/korecollateral` | `propose-margin-call`, `propose-settlement` |
| `services/korelend-platform` | `mature` (deposit payout proposal), `propose-disbursement` |
| `services/korelimit` | `propose-approval`, `propose-remediation` |
| `services/koreinsure` | `propose-payout` |
| `services/koregl` | `post` (journal posting = settlement-adjacent ledger write), `propose-close`, `closed` |
| `services/korefx-treasury` | `propose-settlement`, `propose-rebalance` |
| `services/koretradex-platform` | `propose-payment` (LC), `propose-finance`, `propose-settlement` |
| `services/korechain-settlement` | `mint`, `transfer` (internal tokenized ledger), `propose-settlement` |
| `services/koreone-chip` | `payment/hsm-keys` binding, `terminate` (proposed + confirmed branches) |
| `services/tier-one-trading` | `POST /api/proposals/<action>` — durable decision per accepted BPM-gated proposal (`executed:false` unchanged) |
| `services/korenet-prime` | `/api/v1/orchestrate` shadow plan + `/api/v1/runbook/propose` — decision per emitted proposal; `canonicalEvidenceClass:null` on both responses |
| `services/korerecon` | `propose-adjustment`, `resolve`, `write-off` on breaks (comparison results already asserted `settlementVerified:false`) |

Dedupe note: these services already enforce optimistic-concurrency
version-checked appends (409 on stale version), and repeated identical
commands can be legitimate domain operations (e.g. two identical
`add_line`), so canonical `PaymentDedupe` was deliberately NOT applied —
keying it on `(aggregate, command, payload)` would false-positive on valid
repeats. Documented here as the reviewed dedupe verdict.

### WIRED — executors / rail-adjacent

| Service | Controls wired | Where |
|---|---|---|
| `services/external_integrations` | `process_external_transaction` choke point (covers Vale bridge `process_payment`/`process_transfer` and all registered providers): durable `PaymentDedupe` (`EXTI_DEDUPE_PATH`, `JsonlDedupeStore`) on caller-supplied payment identity (`idempotency_key`/`transaction_id`/`payment_id`/`reference`…) — `DedupeConflict` fails closed 409-style error dict, identical resubmit returns `deduplicated:true` with no second provider call; `require_live_posture()` before any provider call; every result dict gets `canonicalEvidenceClass:null` + note that provider responses are transport/processor attestations only | `fabric_first_external_integration_service.py` `_get_tx_dedupe`/`_dedupe_gate`/`_require_live_posture`, `process_external_transaction` |
| `services/korepipeline` | `OutcomeDecisionLog` on pre-routing gate verdicts (W5-early edit, this round) | `app.py` |
| `services/koreinternal` | Canonical durable dedupe (`*_DEDUPE_PATH`) alongside existing `_dedupe_index` intent dedupe | `app.py` |
| `services/koreup` | Same durable dedupe wiring (near-copy of koreinternal) | `app.py` |
| `services/life-os` | Durable dedupe + `AtomicLegLedger` on internal-unit ledger transfers (`/api/v1/ledger/transfer`, mint, wallet/market ops) | `app.py` |
| `services/payment-confirmation-reconciler` | `pcr/truth_labels.py` maps `ConfirmationEvidence` sources onto canonical `EvidenceClass` values (never `beneficiary_credit`/`end_to_end` without instruction match); durable dedupe via vendored `payment_truth.py` + `JsonlDedupCache`; `pcr/decision_log.py` durable `OutcomeDecisionLog` on reconcile verdicts; fail-closed CONFIRMED/PENDING/UNCONFIRMED model retained | `pcr/*` |
| `services/inward-collector` | Evidence-class label passthrough at the ingest boundary (statements remain `rail_settlement`-class at most; `normalise.py` still never guesses direction/references) | `collector/normalise.py` |
| `services/bank-node` | REVIEWED→light wiring: callback terminator accepts-but-does-not-post (`postingDeferred`); decision record emitted per accepted callback so the accept-without-post boundary is auditable | `bank_node.py` |
| `services/event-compliance-monitor` | `eventcompliance/truth_decisions.py` — hold recommendations emit durable `OutcomeDecisionLog` records (`fail_closed`/`accept_for_purpose`); read-only reconcile engine unchanged | `eventcompliance/app.py`, `truth_decisions.py` |
| `services/shared/escrow_settlement_submitter.py` | `PaymentDedupe` at settlement-submit entry + `AtomicLegLedger` legs on the submit path, on top of existing `SubmissionJournal` fencing + `require_verified_bank_acknowledgement` | `escrow_settlement_submitter.py` |

### WIRED — reporting surfaces (truthful labels)

| Surface | Change |
|---|---|
| `services/korerecon` | See WIRED table — decision records + `canonicalEvidenceClass:null` on break transitions; comparison endpoint already asserted `settlementVerified:false`, `sourceAuthenticityVerified:false` |
| `services/korerecon-ops` | `shared/reconciliation_ops.py`: `PaymentEvidenceGenerator.generate()` output now carries `provenance:"caller-supplied-unverified"`, `sourceAuthenticityVerified:false`, `settlementVerified:false`, `beneficiaryCreditVerified:false`, `canonicalEvidenceClass:null` — the double-anchored pack proves bundle integrity, not settlement truth. `FiveLayerReconciliationEngine` `ReconResult.as_dict()` gains the same provenance/verified-false labels (`matched`/`balanced` describe caller-supplied layer agreement only) |
| `services/investec-pb` | `_handle()` envelope now carries `provenance:"investec-upstream-read-only"`, `sourceAuthenticityVerified:false`, `settlementVerified:false`, `canonicalEvidenceClass:null` on every response — relayed bank data is account/transport evidence at most |
| `services/korenet-prime` | See WIRED table — proposal responses labelled; orchestrate plan labelled |

### REVIEWED — no control wiring required

| Service | Rationale |
|---|---|
| `services/fnb-edge` | Pure transport conduit (doctrine: "conduit, never a simulator"). It forwards already-authorised calls verbatim, fabricates nothing, and never sees payment semantics — evidence classification and outcome decisions belong to the gated executor and confirmation fabric downstream. Docstring now records the canonical-truth posture explicitly. No dedupe/decision wiring added (would duplicate, not narrow, the truth surface). |
| `services/external_integrations/vale_webhook_endpoint.py` | Standalone Flask webhook receiver with fail-closed `VALE_SERVICE_KEY` write gate; money movement flows through `fabric_first_external_integration_service.process_external_transaction`, which is now wired. Webhook status transitions (PENDING/PROCESSING/COMPLETED/FAILED) are processor attestations — the service-level labels cover them. |
| `services/korebilling` dedupe | See dedupe note above — optimistic concurrency + legitimate-repeat semantics make `PaymentDedupe` incorrect here. |

---

## Test results

- `py_compile`: all 30+ edited/new files compile clean.
- Domain services (`korebilling`, `korefees`, `korecollect`, `korecustody`,
  `korecollateral`, `korelend-platform`, `korelimit`, `koreinsure`, `koregl`,
  `korefx-treasury`, `koretradex-platform`, `korechain-settlement`,
  `koreone-chip`): full pytest suites pass (51–63 tests each).
- `korerecon`: 129 tests pass. `korerecon-ops`, `investec-pb`, `fnb-edge`,
  `inward-collector`, `bank-node`, `event-compliance-monitor`,
  `payment-confirmation-reconciler` (103), `external_integrations`,
  `korepipeline`, `life-os`: all pass.
- `services/shared`: `test_escrow_settlement_submitter.py` +
  `test_fencing.py` pass (24).
- `korenet-prime`: **pre-existing failures unrelated to this change** —
  `test_production_readiness.py`/`test_readyz_route.py` reference
  `EventPublisher.delivery_confirmed`/`servicebus_ready`,
  `registry.report_failure`, `db.SqlConnectionError`, `eventfabric.time`,
  `memory.degraded` — none of which exist in the current modules (stale test
  suite vs implementation). `git diff` confirms none of those code paths or
  modules were touched by W5 edits.
- Known pre-existing failures carried over: bank-agent-node pairing tests,
  payment-confirmation-fabric `test_protected_match_exact_identifiers_only`.

## Env knobs added

`<SERVICE>_DECISION_LOG_PATH` per domain service (e.g.
`KOREBILLING_DECISION_LOG_PATH`, `KORENET_PRIME_DECISION_LOG_PATH`,
`KORECHAIN_SETTLEMENT_DECISION_LOG_PATH`), `EXTI_DEDUPE_PATH` for
external-integrations, plus the earlier `KOREPIPELINE_DECISION_LOG_PATH`,
`KOREINTERNAL_DEDUPE_PATH`/`KOREUP_DEDUPE_PATH`, `LIFEOS_*` paths,
`PCR_DECISION_LOG_PATH`/dedupe path, `RTN_DEDUPE_PATH`,
`ECM_DECISION_LOG_PATH`. All optional — unset ⇒ in-memory only (degraded,
logged), never silently durable-claimed.

## Counts

- Services newly WIRED this round: **17** (14 domain/proposal + tier-one-trading
  + korenet-prime + external_integrations) plus reporting surfaces
  (korerecon-ops shared module, investec-pb).
- Services WIRED earlier this wave (prior thread): **8** (payment-confirmation-
  reconciler, korepipeline, koreinternal, koreup, life-os, inward-collector,
  bank-node, event-compliance-monitor, shared/escrow_settlement_submitter).
- REVIEWED no-change: **2** (fnb-edge, vale_webhook_endpoint.py).
- Files edited this round: **18** (16 service `app.py`/module files +
  `shared/reconciliation_ops.py` + earlier `shared/truth_wiring.py`).
- New files: `shared/truth_wiring.py`, `pcr/truth_labels.py`,
  `pcr/decision_log.py`, `eventcompliance/truth_decisions.py`.
- Canonical controls used: `OutcomeDecisionLog`/`InternalOutcomeDecision`
  (all domain + executor surfaces), `PaymentDedupe`/`JsonlDedupeStore`
  (external_integrations, koreinternal, koreup, life-os, PCR, RTN paths),
  `AtomicLegLedger` (life-os, escrow_settlement_submitter),
  `require_live_posture` (external_integrations, earlier executor edits),
  `EvidenceClass` literal labels pinned to `EvidenceClass.value`
  (inward-collector, PCR, ICI/fabric precedent).
