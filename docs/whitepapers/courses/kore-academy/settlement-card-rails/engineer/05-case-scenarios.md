# Kore Academy — Settlement, Card & Rails — Engineer (KN-E-SCR) — Case Scenarios

## 1. Abstract

These cases require Engineer candidates to defend corrective design decisions
for sovereign payment-rail failures.

## 2. Sovereign Pillars

1. Diagnose root cause.
2. Redesign for attributable rail truth.
3. Preserve route, fee, and finality clarity.
4. Justify hardening choices.

## 3. Case Defence Format

Read, design, defend, and answer Board-style challenges.

The panel should require a full engineering defence: root cause, redesign
principle, proving test, residual risk, and rollback path. A candidate who only
describes the defect has not completed the Engineer task.

## 4. Cases

### 4.1 SCR-E-01 — Weak Settlement Linkage Through Message Translation

Scenario: a rail translation service preserves customer-visible success but drops
one reference edge needed to prove settlement linkage across the corridor.

Model defence: redesign translation and envelope validation so linkage remains
lossless under normal and failover paths, then prove it with regression tests.

### 4.2 SCR-E-02 — Failover Engine Hides Material Fee Consequences

Scenario: an alternate route restores uptime but silently changes fee exposure
and correspondent cost structure.

Model defence: reject the current failover design and require tariff-aware route
evaluation with explicit fee consequence surfacing before route activation.

### 4.3 SCR-E-03 — PCI Boundary Contamination in Dispute Tooling

Scenario: a card dispute support tool copies boundary-sensitive details into a
broader evidence store to simplify investigator workflow.

Model defence: redesign the tooling so forensic review remains possible without
contaminating the evidence plane with PAN-bearing or overly sensitive material.

### 4.4 SCR-E-04 — Finality Service Collapses Processed and Settled States

Scenario: a finality microservice promotes a payment to a customer-facing final
state once internal processing succeeds, even though external settlement proof is
still pending.

Model defence: reject the current state model and rebuild finality certification
to preserve exact separation between processing progress and settlement truth.

### 4.5 SCR-E-05 — One-Sided Correspondent Confidence Treated as Reconciliation

Scenario: the reconciliation engine accepts local ledger confidence as enough to
close a correspondent case even when external confirmation trails.

Model defence: redesign closure logic so bilateral evidence remains mandatory
for settlement truth.

### 4.6 SCR-E-06 — Dispute Tooling Cannot Preserve Chronology

Scenario: a chargeback platform stores outcome summaries but not enough ordered
evidence to reconstruct the case path later.

Model defence: redesign storage and retrieval so chronology, actor steps, and
supporting artefacts remain reconstructable under later review.

### 4.7 SCR-E-07 — Projection Drift Splits Ledger and Rail Truth

Scenario: a corridor emits a correct ledger mutation and correct rail message,
but UV shows stale sync state while an event-bus consumer republishes a delayed
Graph API projection as if it were current truth.

Model defence: reject the projection hierarchy, restore UETR-linked two-way
reconciliation between rail and ledger surfaces, and redesign projection rules
so event-bus and Graph consumers can lag safely without becoming authority
surfaces.

## 5. Panel Challenge Prompts

Panels should press candidates on:

1. The single disqualifying defect.
2. The redesign principle, not just the patch.
3. The proving test that confirms the redesign.
4. The route, fee, finality, or evidence harm if the defect persists.
5. The rollback path if the new design fails.
6. The idempotency and replay rule that keeps UETR lineage singular across projections.

## 6. Composite Drill

Present a combined corridor failure where fee-obscuring failover, weak finality
logic, and thin dispute chronology all coexist. Candidates must prioritise the
first disqualifying design issue, then describe the sequencing of the remaining
fixes.

Panels may extend the drill by adding UV drift and a stale Graph API consumer.
Candidates should explain why projections can inform review without replacing
ledger-rail reconciliation truth.

## 7. Panel Notes

Reward coherent design remediation and penalise patches that do not preserve
auditability, fee truth, and finality clarity.

Top marks should go to candidates who defend why their design survives hostile
review rather than only friendly runtime testing.

Candidates should also be marked down if they improve service continuity by
hiding route cost, compressing chronology, or weakening later evidentiary
reconstruction.

## 8. Evidentiary Recording

Each viva record should preserve the defect named, the redesign principle, the
proving test proposed, the residual risk identified, and the rollback path if
the hardening fails.

Where SCR-E-07 is used, the viva record should also preserve the UETR, the
projection surfaces challenged, the event-bus lag or replay condition, and the
candidate's stated authority order.

## 9. Closing Statement

The Engineer viva tests whether the candidate can repair sovereign rail systems
rather than merely describe their failure.