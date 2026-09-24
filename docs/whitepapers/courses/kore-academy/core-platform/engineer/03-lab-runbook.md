# Kore Academy — Core Platform — Engineer (KN-E-CP) — Laboratory Corridor Runbook

## 1. Abstract

This runbook governs the laboratory corridor for the Core Platform Engineer credential. It assumes prior familiarity with the platform and focuses on evidence-driven execution, failure diagnosis, compensation review, and controlled operational judgement. Every exercise is assessed not only for task completion but for the correctness of the evidentiary trail the candidate leaves behind.

## 2. Sovereign Pillars

1. Deny before uncertainty becomes loss.
2. Record evidence before claiming success.
3. Promote APO state only when proofs align.
4. Preserve idempotency and replay discipline.
5. Treat observability as part of constitutional readiness.

## 3. Corridor Topology

### 3.1 Core Services

| Component | Role |
|---|---|
| KoreNet.API | Ingress, policy, identity, idempotency |
| KoreOrchestrator | Saga execution and compensation |
| KoreVault | Custody and encumbrance proof |
| RailSync | APO state and evidence merge |
| LICK | Envelope verification and signing receipts |
| KoreChain | Chain receipt publication |
| OmniView | Multi-ledger reconciliation |
| KorePulse | Signal and incident telemetry |

### 3.2 Mandatory Data References

The candidate must correlate request ID, UETR, corridor identifier, lock identifier, signing envelope, and anchor receipt in every exercise. Missing correlation is grounds for mark reduction even where the task outcome is otherwise correct.

### 3.3 Port Map and Credential Handling Policy

| Surface | Purpose | Handling rule |
|---|---|---|
| Gateway ingress port | request admission and refusal testing | candidate may call only through issued test persona and signed envelope |
| Observability dashboard endpoint | trace, metric, and denial-path review | read-only during all exercises unless instructor authorises replay drill reset |
| Vault query interface | custody and encumbrance inspection | no direct mutation permitted from candidate role |
| Chain mirror endpoint | anchor and receipt inspection | evidence retrieval only; no synthetic anchor creation outside designated drills |

All credentials are sandbox-scoped, candidate-specific, time-bounded, and must
be destroyed at the end of the sitting. LICK key handles may be referenced but
must not be copied into external notes. Reset discipline is corridor-first: the
candidate must never manually clear evidence stores unless the instructor has
declared the exercise invalid and issued a corridor reset order.

## 4. Pre-Flight Checklist

1. Confirm environment identity and date.
2. Confirm candidate workspace is isolated.
3. Confirm ingress endpoints resolve.
4. Confirm signature validation service is reachable.
5. Confirm persona certificate fixtures load correctly.
6. Confirm corridor manifest fixtures match the exercise pack.
7. Confirm replay store is empty or reset as instructed.
8. Confirm orchestrator queues are healthy.
9. Confirm vault ledger projections are current.
10. Confirm chain anchor simulator or mirror is reachable.
11. Confirm OmniView dashboard load.
12. Confirm KorePulse event stream is readable.
13. Confirm exercise-specific secrets are valid.
14. Confirm clocks are within permitted skew.
15. Confirm logging and trace capture are enabled.
16. Confirm recovery script availability.
17. Confirm evaluator observer presence.

## 5. Laboratory Invariants

1. The only valid APO order is VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE.
2. Duplicate UETR values must be denied and evidenced.
3. TransactionState FROZEN remains 12 and cannot be casually lifted.
4. Policy denial always prevails over optimistic downstream behaviour.
5. A successful compensation must be proved, not presumed.
6. KORS.GoLive readiness cannot be asserted with incomplete telemetry.

## 6. Core Exercises

### 6.1 L-01 — Validate Signed Ingress

Objective: prove a request is admitted only when envelope, identity, and policy all align.

Learning outcome mapping: `KN-E-CP-LO-002`, `KN-E-CP-LO-003`.

Pre-conditions: issued persona certificate, valid LICK envelope, active policy
scope, empty replay state for target UETR.

Procedure:
1. Submit a correctly signed request.
2. Capture middleware progression.
3. Record policy resolution output.
4. Correlate request ID and UETR.
5. Document final admission result.

Expected observable state: ingress trace completes; policy evaluation records an
allow; request remains admissible and is eligible for orchestrator dispatch.

Pass criteria: all evidence artefacts are captured and the candidate can name
which check would have failed first had the envelope or policy been invalid.

Failure branches: invalid signing floor, stale policy binding, missing persona
claim, malformed counterparty.

Evidence required: request envelope, verifier output, policy decision, trace
span, audit event.

Time budget: 20 minutes.

### 6.2 L-02 — Trigger Policy Denial

Objective: show fail-closed behaviour for an entitlement violation.

Learning outcome mapping: `KN-E-CP-LO-003`.

Pre-conditions: valid identity, invalid corridor entitlement, fresh request ID.

Procedure:
1. Submit a request with valid identity but invalid corridor entitlement.
2. Capture gateway refusal.
3. Confirm no downstream saga plan is created.
4. Record KorePulse denial emission.

Expected observable state: denial occurs before route dispatch; no vault or
orchestrator evidence is created.

Pass criteria: candidate identifies the refusal boundary and shows why it is
healthy rather than erroneous.

Failure branches: denial without correlation metadata, accidental dispatch,
stale entitlement cache.

Evidence required: request envelope, denial log, policy decision, KorePulse
signal.

Time budget: 18 minutes.

### 6.3 L-03 — Idempotency and Replay Refusal

Objective: prove duplicate UETR handling is deterministic.

Learning outcome mapping: `KN-E-CP-LO-008`.

Pre-conditions: one original admissible request already recorded.

Procedure:
1. Submit a valid request.
2. Re-submit with the same UETR.
3. Inspect IdempotencyTicket and ReplayLedger evidence.
4. Confirm the second request is denied without duplicate execution.

Expected observable state: original request remains singular; duplicate request
is denied; replay telemetry increments.

Pass criteria: candidate proves no second orchestration or custody effect was
created.

Failure branches: changed payload with same UETR, stale replay record, weak log
correlation.

Evidence required: idempotency ticket, replay denial record, request hashes,
telemetry counter.

Time budget: 20 minutes.

### 6.4 L-04 — Orchestrator Step Review

Objective: examine a complete saga plan and identify compensation boundaries.

Learning outcome mapping: `KN-E-CP-LO-004`.

Pre-conditions: one completed or partially completed plan available.

Procedure:
1. Open the generated plan.
2. Mark each step, dependency, and compensation action.
3. Identify the first irreversible step.
4. Explain what evidence proves completion.

Expected observable state: dependency order and compensation boundary are
explicitly recoverable from the plan dossier.

Pass criteria: candidate distinguishes planned compensation from proved
compensation.

Failure branches: ambiguous terminal step, missing compensation references,
stale plan projection.

Evidence required: plan dossier, step graph, compensation references,
completion receipts.

Time budget: 25 minutes.

### 6.5 L-05 — Vault Encumbrance Verification

Objective: verify custody and lock evidence before APO promotion.

Procedure:
1. Trigger a custody-bearing transaction.
2. Retrieve lock and encumbrance receipts.
3. Compare balance-of-record projection.
4. Determine whether custody evidence is sufficient for further promotion.

Expected observable state: lock, encumbrance, and balance-of-record values are
correlated but not yet treated as final spendability proof.

Pass criteria: candidate articulates why custody is necessary but not
sufficient.

Failure branches: lock mismatch, stale balance projection, orphaned encumbrance.

Evidence required: vault receipt, lock projection, balance-of-record snapshot,
promotion rationale.

Time budget: 22 minutes.

### 6.6 L-06 — APO Promotion Inspection

Objective: inspect why a transaction did or did not promote.

Procedure:
1. Select a transaction at DEPENDABLE.
2. Review available evidence.
3. Decide whether AVAILABLE is justified.
4. Compare your conclusion to the runtime result.

Expected observable state: the candidate can tie promotion or refusal to
explicit proof classes rather than general intuition.

Pass criteria: candidate names the decisive evidence boundary correctly.

Failure branches: missing settlement proof, stale anchor, contradictory ledgers.

Evidence required: APO dossier, settlement proof, anchor reference, concordance
view.

Time budget: 25 minutes.

### 6.7 L-07 — Missing Anchor Fault

Objective: diagnose a transaction stalled by absent double-anchor evidence.

Procedure:
1. Introduce or inspect a missing anchor condition.
2. Review RailSync evidence merge results.
3. Confirm no premature SPENDABLE transition occurs.
4. Draft the corrective action.

Expected observable state: final promotion is blocked with an explicit reason.

Pass criteria: candidate classifies the fault as evidence insufficiency rather
than infrastructure success or failure alone.

Failure branches: hidden fallback, stale anchor cache, incomplete denial record.

Evidence required: anchor review packet, APO refusal event, remediation note.

Time budget: 20 minutes.

### 6.8 L-08 — Mid-Flight Policy Revocation

Objective: explain the interaction between revocation, compensation, and vault state.

Procedure:
1. Admit a transaction under a valid policy.
2. Apply policy revocation before completion.
3. Observe orchestrator behaviour.
4. Capture resulting receipts.

Expected observable state: forward execution halts or compensates, and final
promotion does not occur.

Pass criteria: candidate explains how revocation changes lawful posture across
orchestrator, vault, and APO decisions.

Failure branches: stale policy cache, silent compensation, improper release.

Evidence required: revocation notice, plan halt record, compensation evidence,
vault posture note.

Time budget: 28 minutes.

### 6.9 L-09 — Freeze Handling Review

Objective: inspect how a transaction reaches FROZEN and what authority is required thereafter.

Procedure:
1. Open a freeze scenario dossier.
2. Confirm TransactionState 12.
3. Identify the external authority required for release.
4. Document why no fabricated state names are permitted.

Expected observable state: transaction remains frozen pending lawful external
review.

Pass criteria: candidate preserves the canonical state vocabulary exactly.

Failure branches: attempted internal release, invented state labels, missing
authority packet.

Evidence required: freeze dossier, `TransactionState` reference, authority
escalation note.

Time budget: 18 minutes.

### 6.10 L-10 — Observability Concordance Drill

Objective: reconcile logs, traces, metrics, and ledger evidence for a single transaction.

Procedure:
1. Select a completed or denied transaction.
2. Collect telemetry across all available surfaces.
3. Compare with ledger and chain evidence.
4. Produce a concordance report.

Expected observable state: report identifies whether telemetry and evidence tell
one coherent story or where divergence begins.

Pass criteria: candidate classifies drift by layer and recommends correct
escalation.

Failure branches: incomplete trace linkage, missing metric dimensions, chain
lag misread as final failure.

Evidence required: log extract, trace ID set, metric snapshot, ledger packet,
chain receipt reference.

Time budget: 30 minutes.

## 7. Advanced Exercises

### 7.1 A-01 — Diagnose a Multi-Ledger Drift Event

The candidate is given a transaction whose edge and core views appear healthy while vault and chain evidence lag. The candidate must classify the drift, identify the confidence boundary, and recommend the correct operational posture.

### 7.2 A-02 — Review Go-Live Section Failure

The candidate receives a KORS.GoLive dossier with one failed section. The candidate must determine whether the failure is blocking, what evidence is absent, and whether rollback or remediation is constitutionally required.

### 7.3 A-03 — Evaluate a Signing Policy Misbinding

The candidate receives a valid signature attached to the wrong policy binding. The candidate must explain why cryptographic validity does not save the request and identify the correct refusal path.

## 8. Incident Doctrine

During the runbook the candidate must distinguish four incident classes: admissibility failure, execution failure, evidence failure, and observability failure. Each class requires a different reporting emphasis. Admissibility failures prioritise ingress proof. Execution failures prioritise saga and compensation evidence. Evidence failures prioritise ledgers and anchors. Observability failures prioritise deployment readiness and confidence boundaries.

If the corridor misbehaves, the candidate must pause further mutation, preserve
current evidence, notify the evaluator, and record the last known good request
ID, UETR, and trace correlation set. No candidate may self-remediate a corridor
fault by deleting history, clearing receipts, or forcing a compensating action
unless the instructor explicitly converts the incident into a supervised
exercise.

## 9. Submission and Evaluation Rubric

| Dimension | Weight | Standard |
|---|---|---|
| Technical correctness | 25% | Actions and conclusions match runtime facts |
| Evidentiary completeness | 25% | All required artefacts are captured and correlated |
| Doctrinal correctness | 15% | Fail-closed, policy, and authority rules are respected |
| State-machine literacy | 15% | APO and transaction states are used correctly |
| Operational judgement | 10% | Escalation and remediation are proportionate |
| Clarity of report | 10% | Findings are concise, testable, and reviewable |

## 10. References

1. Engineer syllabus.
2. Engineer handbook.
3. KORS.GoLive section register.
4. UniversalVisibilityService APO notes.
5. Replay and idempotency operational notes.
6. LICK signing policy notes.
7. KoreVault custody notes.
8. OmniView reconciliation guidance.
9. Gateway policy scope notes.
10. ReplayLedger review note.
11. KORS.GoLive section matrix.

## 11. Closing Statement

The laboratory corridor exists to prove that the candidate can preserve sovereign correctness when runtime signals are incomplete, contradictory, or operationally expensive to obtain. Completion without evidence is failure. Correct refusal with evidence is success.
