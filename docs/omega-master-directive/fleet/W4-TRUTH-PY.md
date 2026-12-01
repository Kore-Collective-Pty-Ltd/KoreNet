# W4-TRUTH-PY — Wave-4 Payment-Truth Remediation (Python services)

Scope: the PARTIAL Python rows of `TRUTH-ADOPTION.md` that carry a real payment
path. Canonical controls: `services/shared/payment_truth.py`
(`PaymentDedupe`/`JsonlDedupeStore`, `OutcomeDecisionLog`/`InternalOutcomeDecision`,
`EvidenceClass` vocabulary, `BeneficiaryDestinationGuard` semantics).

Wave-3 pattern followed (`services/korepay`): optional shared import with a
`services/shared` `sys.path` fallback, durable JSONL decision/dedupe stores
gated on env paths, fail-closed when a required control is unavailable.

---

## Per-service status

### WIRED

| Service | Controls wired | Where |
|---|---|---|
| `services/escrow-webhook` | `PaymentDedupe` (+`JsonlDedupeStore` when `ESCROW_DEDUPE_PATH` set) replacing the volatile `_claim_delivery` dict; same-identity/different-payload now returns **409 conflict** instead of silent re-record | `app.py` `_get_dedupe`/`_claim_delivery`; `Dockerfile` copies `shared/koreid.py`+`payment_truth.py` |
| `services/finalisation-orchestrator` | `OutcomeDecisionLog` — a durable `InternalOutcomeDecision` (`accept_for_purpose`, KoreID-chained, JSONL-appended to `FIN_DECISION_LOG_PATH`) is now recorded **before** every convergence action dispatch and before the terminal-complete claim; unrecordable decision ⇒ action refused | `app.py` `_record_cycle_decision`, `run_cycle`; `Dockerfile` build context moved to `services/` to ship shared modules |
| `services/inward-confirmation-ingestor` | `EvidenceClass` labels — new `ici/truth_labels.py` maps every captured confirmation/statement/system-ack onto canonical classes (`destination_posting`, `rail_settlement`, `transport_ack`); **never** `beneficiary_credit`/`end_to_end` (service holds no instruction match). Labels surface in `evidence_dict()`/`to_dict()` and telemetry payloads | `ici/truth_labels.py`, `ici/models.py`, `ici/service.py`; test expectation updated in `tests/test_service.py` |
| `services/payment-confirmation-fabric` | `EvidenceClass` mapping — `pcf/ledger_api.py` derives canonical classes **only from the authoritative state** of `LedgerTruthDecision` (POSTED→`destination_posting`, IN_CLEARING/SETTLED→`rail_settlement`, CREDITED/AVAILABLE→`beneficiary_credit`, FINAL→full chain); observed-but-unauthoritative states get no label | `pcf/ledger_api.py`; `Dockerfile` copies shared modules |
| `services/bank-agent-node` | RTN envelopes now carry `canonicalEvidenceClass` (`CREDIT_EVIDENCE`→`beneficiary_credit`, `DEBIT_ADVICE`→`rail_settlement`, all else→`None`) + `beneficiaryDestination` preservation; **delivered-once dedupe** on evidence + early-ack envelopes — canonical `PaymentDedupe` when shared importable, identical-semantics JSONL/in-memory local store otherwise (`RTN_DEDUPE_PATH`); only 2xx counterparty acceptance marks delivery, failures leave the key open for retry | `bank_agent/rtn.py`, `bank_agent/app.py` |
| `services/fnb-agent-node` | Same envelope labels (`canonicalEvidenceClass`, `beneficiaryDestination`); dedupe already covered by its shadow-ledger semantics | `rtn.py` |
| `services/postman` | Delivery envelope gains `canonicalEvidenceClass: null` (postbox delivery is KoreNet-internal transport — explicitly never rail/credit evidence) + `beneficiaryDestination`/`creditorBic`; **postbox mutation conflict**: same instruction id with different payload → `PostboxConflict` → HTTP 409, never overwrites bank-consumed evidence (was silent overwrite) | `postman/rtn.py`, `postman/kv.py`, `postman/app.py` |

### REVIEWED — no change required (PARTIAL → relay)

| Service | Rationale |
|---|---|
| `services/fnb-bank-node` | Pure transport relay: HMAC-verified inbound callback forwarded verbatim to `fnb-agent-node` `/ledger-event`, which now carries the canonical wiring. No evidence classification or outcome decision happens at this hop; adding controls here would duplicate, not narrow, the truth surface. Its fail-closed posture (503 unprovisioned, 401 bad signature, 503 agent-unreachable "NOT stored") is already truthful. |

### Canonical module change

`services/shared/payment_truth.py`: added `PaymentDedupe.seen()` (read-only
probe) and `PaymentDedupe.mark_delivered()` — the two-phase pattern
*probe → deliver → mark-on-acceptance* so transport failures never suppress a
legitimate retry while mutation conflicts still raise `DedupeConflict`.

---

## Docker / build-context notes

- `escrow-webhook`, `payment-confirmation-fabric`: repo-root/`services` context
  already in place — shared COPY lines added.
- `finalisation-orchestrator`: **build context changed** from the service dir
  to `services/` (mirrors korepay). Build command is now
  `cd services && az acr build --file finalisation-orchestrator/Dockerfile .`
  — deploy pipelines referencing the old context must be updated.
- `bank-agent-node`: canonical dedupe activates automatically once
  `services/shared` ships in the image; until then the local JSONL dedupe
  (`RTN_DEDUPE_PATH`) provides identical delivered-once semantics. Image
  context unchanged (service dir) — upgrade later if canonical store desired.
- `fnb-agent-node`, `postman`, `inward-confirmation-ingestor`: no shared-module
  imports — labels are literal strings pinned to `EvidenceClass.value`
  (documented in each module); no Dockerfile changes needed.

## Test results

| Service | Result |
|---|---|
| finalisation-orchestrator | 17 passed |
| fnb-agent-node | 139 passed |
| postman | 6 passed |
| escrow-webhook | 3 passed |
| inward-confirmation-ingestor | 131 passed (`ICI_ALLOW_IN_MEMORY=true`; SQL store requires `ICI_SQL_CONNECTION_STRING`) |
| bank-agent-node | 8 passed; `test_pairing.py` + `test_rtn.py` pairing-gated tests **fail identically on unmodified HEAD** — pre-existing manifest op-name mismatch (`PAYMENT_INSTRUCTION` vs `payment_receive`), unrelated to this wave |
| payment-confirmation-fabric | `test_assurance.py::test_protected_match_exact_identifiers_only` fails — pre-existing, in `pcf.protected` registry (untouched module); MSSQL state tests require live SQL env |

`python -m py_compile` clean on all 14 edited Python files.

## Remaining gaps (next waves)

- `payment-confirmation-reconciler`, `inward-collector`, `bank-node`,
  `event-compliance-monitor`, `shared/escrow_settlement_submitter.py` remain
  PARTIAL per `TRUTH-ADOPTION.md` — not in this wave's scope.
- `bank-agent-node` canonical `PaymentDedupe` activates only when
  `services/shared` is added to its image (context change deferred).
- RTN `EARLY_ACK` FactLedger-gating suggested by TRUTH-ADOPTION was **not**
  applied — early-ack is a transport signal, not a settlement claim; gating it
  on credit evidence would be an upgrade, which the fail-closed doctrine forbids.
