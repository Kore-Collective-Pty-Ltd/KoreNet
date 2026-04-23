# Kore Academy — Custody & Treasury — Engineer (KN-E-CT) — Student Handbook

## 1. Abstract

This handbook treats the custody plane as a design surface. It focuses on how to
harden KoreVault, KoreTreasury, PayLockX, Escrow, and KoreSettlement so that
release, sweep, and closure remain bounded even when dependencies degrade.

## 2. Sovereign Pillars

1. Release safety must survive degraded dependencies.
2. Proof incompleteness must remain visible.
3. Reconciliation is an engineering requirement.
4. Rehypothecation defence must be systemic.
5. Every redesign must preserve later audit.

## 3. Historical & Doctrinal Context

Custody engineering exists because simple correctness at steady state is not
enough. The real risk is failure: stale locks, partial anchors, contradictory
quorum records, degraded posture signals, or settlement and vault state falling
out of step.

## 4. Module Deep-Dive

Engineer treatment covers compartment modelling, APO hardening, quorum durability,
sweep-planner safety, escrow rollback, settlement reconciliation, and retention
design. Named components include `VaultCompartment`, `ApoStateMachine`,
`ExtractionQuorum`, `TreasurySweepJob`, `CorridorBalancer`, `PayLockX Lock`,
`EscrowContract`, `DoubleAnchorReceipt`, and `SettlementFingerprint`.

## 5. Cross-Module Flows

1. Recover from partial anchor failure after release.
2. Rework a sweep plan under live posture deterioration.
3. Stabilise custody after contradictory quorum records.

## 6. Regulatory & Standards Anchors

Engineers interpret Basel III, ISO 20022, EMIR / Dodd-Frank, MiFID II, and UCC
Article 9 through Kore's stronger evidence, quorum, and chain-witness posture.

## 7. Concept Catalogue

`RiskWeightedPosture` shapes treasury safety. `LiquidityStressKit` is the
engineered stress surface. `RehypothecationGuard` is a system-level protection,
not a report flag. `DoubleAnchorReceipt` and `SettlementFingerprint` together
define defensible custody closure.

## 8. Worked Exemplars

1. Designing safer anchor retry behaviour.
2. Narrowing release after escrow recovery.
3. Hardening sweep planning against misclassification.
4. Repairing a stale lock expiry mechanism.
5. Writing a custody incident postmortem with corrective doctrine.

## 9. Common Pitfalls & Corrective Doctrine

1. Optimising for speed over proof.
2. Automating recovery too broadly.
3. Treating planner output as execution authority.
4. Designing retention as an afterthought.
5. Hiding settlement mismatch in reconciliation tooling.
6. Under-specifying quorum durability.
7. Ignoring treaty-bound compartment variation.
8. Failing to model post-stress degraded posture.
9. Weakening rehypothecation controls during redesign.
10. Forgetting Sentinel implications during custody freezes.

## 10. Exam Preparation Map

Prepare each outcome with one design diagram, one failure branch, and one proof
or retention consequence.

## 11. Reading List

Engineer syllabus, practitioner handbook, custody doctrine, treasury doctrine,
PayLockX and Escrow engineering notes, settlement reconciliation guides, Basel
III and ISO 20022 references, and postmortem exemplars.

## 12. Closing Statement

Custody engineering is the craft of making safe release remain safe when the
environment around it stops cooperating.