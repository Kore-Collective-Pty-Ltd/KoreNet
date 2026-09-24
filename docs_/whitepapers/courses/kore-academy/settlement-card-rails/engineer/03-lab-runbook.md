# Kore Academy — Settlement, Card & Rails — Engineer (KN-E-SCR) — Lab Runbook

## 1. Abstract

The Engineer lab requires candidates to design, test, and defend hardening work
across wire framing, card boundaries, settlement services, failover engines,
correspondent reconciliation, and dispute tooling.

## 2. Sovereign Pillars

1. Design for attributable corridor truth.
2. Design for PCI-safe failure handling.
3. Design for explicit finality.
4. Test route and fee correctness.
5. Record hardening rationale.

## 3. Laboratory Objective

The Engineer laboratory proves that the candidate can turn a real rail defect
into a durable engineering correction. Labs should end with a hardening package
that includes changed design reasoning, test evidence, rollback discipline, and
an explanation of why the fix preserves route truth, fee truth, boundary
integrity, or finality more reliably than the prior design.

## 4. Corridor Topology

Sandbox corridor: `corridor:sandbox:ka-scr-e` with engineering entitlements over
message, card, settlement, bridge, and fee services.

### 4.1 Surface Ownership

The candidate must know which surfaces are being changed directly, which are
only being observed, and which remain protected by policy or registrar control.
Engineers may redesign system behavior, but they may not silently redesign
governance.

## 5. Pre-Flight Checklist

1. Practitioner dossier reviewed.
2. Engineering sandbox profile loaded.
3. Message harness ready.
4. Token-boundary harness ready.
5. Settlement and finality harness ready.
6. Route and fee maps loaded.
7. Correspondent stores reachable.
8. Evidence directory created.
9. Bond reaffirmed.
10. Failure-injection plan acknowledged.
11. Rollback note prepared.
12. Rubric read aloud.
13. Existing baseline captured.
14. Dispute store reachable.
15. Invigilator approves exercise order.

### 5.1 Baseline Capture Rule

Before any hardening change, the candidate must capture the failing condition in
a way that can be rerun after the fix. A defect that disappears without a
baseline has not been proven fixed.

## 6. Lab Exercises

1. Diagnose and harden weak message linkage.
2. Refactor a PAN-isolation defect in sandbox.
3. Design a tariff-aware failover regression test.
4. Harden settlement-window cutoff enforcement.
5. Refactor finality certificate handling.
6. Improve correspondent reconciliation thresholds.
7. Test CBDC bridge throttles under stress.
8. Repair chargeback evidence storage and retrieval.
9. Harden perpetual ledger-rail sync across UV, event-bus, and Graph projections.
10. Produce a postmortem for a corridor tooling defect.
11. Defend the hardening package to faculty.

### 6.1 Exercise Completion Standard

Every exercise must end with:

1. The original failure claim.
2. The engineering hypothesis.
3. The hardening change.
4. The proving test or inspection.
5. The residual risk and rollback note.

## 7. Advanced Exercises

1. Multi-rail route selection under load.
2. Card dispute platform degraded during active chargeback surge.
3. RTGS and CBDC mixed-failover simulation.

### 7.1 Exercise Matrix

| Exercise | Defect surface | Hardening expectation | Proof of success |
|---|---|---|---|
| Message linkage | RailSync translation and message identity | Preserve attributable source-message truth | Stable linkage under replay and failover tests |
| PAN isolation | Card boundary and evidence tooling | Restore PCI-safe separation | No boundary leakage in test and review paths |
| Tariff-aware failover | Bridge and route logic | Preserve service continuity without fee concealment | Explicit route-cost outcome under failover |
| Settlement cutoff enforcement | Settlement window and scheduling | Prevent premature or ambiguous closure | Deterministic cutoff behavior across test windows |
| Finality certificate logic | Finality service and state mapping | Separate processed from final | Finality proof survives delayed settlement conditions |
| Reconciliation thresholds | Correspondent and balance drift logic | Prevent one-sided confidence | Bilateral reconciliation remains explainable |
| Sync convergence | UETR lineage, UV sync, event-bus propagation, and Graph API projection | Preserve two-way attributable truth between rail and ledger surfaces | Divergent projections reconcile without duplicate execution or authority inversion |
| Chargeback evidence store | Dispute chronology and retrieval | Preserve forensic legibility | Full chronology reconstructable after stress tests |

### 7.2 Sync Convergence Exercise Standard

Candidates must prove that a UETR entering the corridor can be followed through
source message capture, ledger mutation, event-bus publication, UV sync state,
and Graph API projection without creating a second authority plane. Strong
submissions identify the idempotency key, replay rule, projection lag policy,
and the bilateral evidence used when ledger and rail views disagree.

## 8. Laboratory Invariants

Every change must remain attributable, token-safe, rollbackable, fee-aware,
finality-explicit, and suitable for later audit.

No candidate should be allowed to improve resilience by degrading reviewability.
Any fix that hides route consequence, compresses chronology, or weakens dispute
evidence should be treated as a failed lab outcome.

## 9. Incident Doctrine

When a hardening experiment degrades evidence quality or PCI safety, the
candidate stops, reverts, captures before and after states, and opens an
engineering incident note.

The incident note should state whether the failed experiment created customer
harm risk, fee opacity, finality ambiguity, or evidence contamination. This
keeps postmortem review tied to constitutional payment concerns rather than only
technical symptoms.

## 10. Submission & Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Design quality | 20% |
| Test rigor | 20% |
| Boundary and evidence integrity | 20% |
| Finality / failover correctness | 20% |
| Postmortem quality | 20% |

### 10.1 Automatic Fail Conditions

Faculty should consider automatic failure where the candidate:

1. Cannot reproduce the original defect.
2. Introduces a fix with no rollback note.
3. Preserves uptime by hiding fee or route consequences.
4. Weakens PCI or dispute-evidence boundaries.
5. Claims finality without proving settlement truth.
6. Treats event-bus or Graph API projections as authoritative over rail or ledger evidence.

## 11. References

Engineer handbook, Practitioner artefacts, Academy engineering standards.

## 12. Closing Statement

The Engineer lab proves that a candidate can not only identify payment-system
failure but shape and test durable corrections.