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

At Engineer tier the candidate is no longer assessed only on whether a custody
control works in nominal conditions. The deeper question is whether release,
sweep, freeze, rollback, and closure remain bounded when proof quality degrades,
posture worsens, or multiple state surfaces disagree.

Custody systems often fail by remaining operationally persuasive while becoming
reviewably weak. A sweep plan can optimise liquidity while silently widening
authority. A recovery path can restore progress while degrading proof lineage. A
closure can look complete while settlement fingerprints and retained artefacts no
longer agree. Engineering doctrine exists to stop those hidden failures from
becoming sovereign routine.

## 4. Module Deep-Dive

Engineer treatment covers compartment modelling, APO hardening, quorum durability,
sweep-planner safety, escrow rollback, settlement reconciliation, and retention
design. Named components include `VaultCompartment`, `ApoStateMachine`,
`ExtractionQuorum`, `TreasurySweepJob`, `CorridorBalancer`, `PayLockX Lock`,
`EscrowContract`, `DoubleAnchorReceipt`, and `SettlementFingerprint`.

### 4.1 Release and lock engineering

Engineers must prove that locks, expiry logic, and release gates fail closed
rather than degrading into operator discretion under stress.

### 4.2 Sweep and posture engineering

Planner output is not execution authority. Treasury optimisation remains lawful
only when posture, classification, and authority boundaries remain explicit.

### 4.3 Proof and retention engineering

Proof continuity includes anchor, archive, retrieval, and post-incident replay.
Any redesign that improves throughput while weakening later reviewability is
still a bad custody design.

### 4.4 Reconciliation and closure engineering

Closure must remain proof-complete. Settlement and vault state are not allowed to
drift apart behind friendly dashboards or convenience summaries.

## 5. Cross-Module Flows

1. Recover from partial anchor failure after release.
2. Rework a sweep plan under live posture deterioration.
3. Stabilise custody after contradictory quorum records.

### 5.1 Engineering Review Method

For each redesign, candidates should record:

1. The failure mode being contained.
2. The control boundary that must not widen.
3. The proof or retention surface that must survive.
4. The rollback path if the redesign weakens custody truth.
5. The audit consequence of the new design.

This keeps engineering work grounded in sovereign reviewability rather than local
performance gain.

### 5.2 Bounded Recovery Rule

Recovery must remain narrower than failure. A redesign that restores service by
granting wider authority than the failure itself is constitutionally unsafe.

## 6. Regulatory & Standards Anchors

Engineers interpret Basel III, ISO 20022, EMIR / Dodd-Frank, MiFID II, and UCC
Article 9 through Kore's stronger evidence, quorum, and chain-witness posture.

### 6.1 Proof Continuity as Engineering Duty

Proof continuity is not only an audit concern. It is the engineering property
that lets future reviewers reconstruct why custody action remained lawful.

### 6.2 Reconciliation as Closure Requirement

Reconciliation is a design requirement because a mismatch hidden at closure time
becomes a later sovereignty defect.

### 6.3 Freeze and Recovery as Constitutional Controls

Custody freezes, Sentinel escalations, and recovery branches must be written as
bounded authority paths, not only emergency operations patterns.

## 7. Concept Catalogue

`RiskWeightedPosture` shapes treasury safety. `LiquidityStressKit` is the
engineered stress surface. `RehypothecationGuard` is a system-level protection,
not a report flag. `DoubleAnchorReceipt` and `SettlementFingerprint` together
define defensible custody closure.

### 7.1 Design Vocabulary Candidates Must Use Precisely

Terms such as `bounded recovery`, `proof continuity`, `closure completeness`,
`planner authority`, `rehypothecation defence`, and `rollback-safe redesign`
should be used precisely. Loose wording usually predicts permissive design.

## 8. Worked Exemplars

1. Designing safer anchor retry behaviour.
2. Narrowing release after escrow recovery.
3. Hardening sweep planning against misclassification.
4. Repairing a stale lock expiry mechanism.
5. Writing a custody incident postmortem with corrective doctrine.

### 8.1 Exemplar Review Pattern

Each exemplar should be read in this order:

1. The original failure branch.
2. The boundary the redesign must preserve.
3. The proof or reconciliation consequence.
4. The rollback path.
5. The residual risk that remains.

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

The corrective doctrine is consistent: restore proof continuity, preserve narrow
authority, make reconciliation explicit, and prove the redesign under degraded
conditions rather than only in nominal flow.

## 10. Reporting Standard

Engineer outputs should explain what failed, why the redesign is narrower and
safer, what proof or retention surface is preserved, and how rollback remains
possible. Strong reports read like defensible design review, not generic fix
notes.

Minimum report structure:

1. Failure mode reviewed.
2. Boundary preserved.
3. Redesign decision.
4. Proof or reconciliation consequence.
5. Rollback and residual risk.

## 11. Exam Preparation Map

Prepare each outcome with one design diagram, one failure branch, and one proof
or retention consequence.

Candidates should also expect pressure on whether the redesign widened
authority, weakened auditability, or concealed mismatch behind operational
success.

## 12. Reading List

Engineer syllabus, practitioner handbook, custody doctrine, treasury doctrine,
PayLockX and Escrow engineering notes, settlement reconciliation guides, Basel
III and ISO 20022 references, and postmortem exemplars.

## 13. Closing Statement

Custody engineering is the craft of making safe release remain safe when the
environment around it stops cooperating.