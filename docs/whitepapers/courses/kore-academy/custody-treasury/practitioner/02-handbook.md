# Kore Academy — Custody & Treasury — Practitioner (KN-P-CT) — Student Handbook

## 1. Abstract

This handbook is the operational text for practitioners working in the sovereign
custody and treasury corridor. It explains how live compartment review, locking,
escrow, quorum, posture, and evidence closure interact when value is actually at
stake.

## 2. Sovereign Pillars

1. Operational competence is measured by safe refusal as much as safe release.
2. Treasury planning remains subordinate to compartment law.
3. Every practitioner action must leave a clean evidence trail.
4. Stress posture changes operational decisions in real time.
5. Custody review and settlement review must converge before closure.

## 3. Historical & Doctrinal Context

Practitioners inherit custody doctrine from the associate tier but must now run
it under pressure. The risk is no longer misunderstanding in the abstract, but
using partial evidence to justify irreversible release or sweep behaviour.

## 4. Module Deep-Dive

The practitioner view of `KoreVault`, `KoreTreasury`, `PayLockX`, `Escrow`, and
`KoreSettlement` focuses on live decision sequencing. Named components include
`VaultCompartment`, `ApoStateMachine`, `ExtractionQuorum`, `LiquidityTierLadder`,
`TreasurySweepJob`, `PayLockX Lock`, `EscrowContract`, and `SettlementFingerprint`.
Operational records must preserve jurisdiction, classification, state, witnesses,
and proof references. APO remains canonical, and where custody action intersects
Sentinel, `TransactionState` and `SentinelState` must be read exactly.

## 5. Cross-Module Flows

1. High-value release with lock, escrow, quorum, and final settlement check.
2. Treasury sweep denial under deteriorating stress posture.
3. NCD maturity handling with compartment evidence and double anchor closure.

## 6. Regulatory & Standards Anchors

Practitioners must map Basel III HQLA classification, ISO 20022 `camt.*`
records, EMIR / Dodd-Frank custody expectations, MiFID II safeguarding, and UCC
Article 9 style escrow thinking to Kore's stricter evidence and quorum posture.

## 7. Concept Catalogue

`CorridorBalancer` proposes movement but never creates authority. `CustodyAttestation`
confirms held state independently. `RiskWeightedPosture` expresses treasury
resilience. `DoubleAnchorReceipt` proves custody finality. `RehypothecationGuard`
blocks prohibited reuse of held value.

## 8. Worked Exemplars

1. Pause a release on incomplete quorum.
2. Refuse a sweep on low-tier liquidity.
3. Close an NCD event only after full proof retrieval.
4. Detect and escalate a rehypothecation attempt.
5. Reconcile settlement and custody after a delayed completion marker.

## 9. Common Pitfalls & Corrective Doctrine

1. Treating a planner recommendation as authority.
2. Overriding lock contention verbally.
3. Closing events without reconciliation.
4. Ignoring attestation age.
5. Misreading mature instruments as automatically releasable.
6. Under-documenting denial reasons.
7. Missing chain-proof retrieval.
8. Confusing liquidity availability with custody availability.
9. Overlooking corridor constraints during balancing.
10. Skipping Honour implications in risky conduct.

## 10. Exam Preparation Map

Prepare each learning outcome with one operational example, one failure branch,
and one evidence bundle expected in review.

## 11. Reading List

1. CT Practitioner syllabus.
2. CT Associate handbook.
3. KoreVault doctrine pack.
4. KoreTreasury posture guide.
5. PayLockX operator guide.
6. Escrow operational guide.
7. Settlement reconciliation guide.
8. Basel III HQLA note.
9. ISO 20022 cash-management references.
10. Bond of Honour code.

## 12. Closing Statement

Practitioner custody work is the discipline of acting slowly enough to remain
lawful while the corridor around you demands speed.