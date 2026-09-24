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

At Practitioner tier the key question is whether the candidate can remain lawful
while value is actually in motion. A release may be commercially desirable, a
sweep may look prudent, and a maturity event may appear straightforward, yet the
practitioner is required to stop when quorum, posture, lock state, or proof
continuity is weak.

This tier therefore exists to normalise bounded refusal. Treasury planning,
compartment convenience, and operational impatience must never outrank custody
law. A practitioner who cannot explain why an event is blocked, what evidence is
still missing, and where the packet goes next is not ready to hold the boundary.

## 4. Module Deep-Dive

The practitioner view of `KoreVault`, `KoreTreasury`, `PayLockX`, `Escrow`, and
`KoreSettlement` focuses on live decision sequencing. Named components include
`VaultCompartment`, `ApoStateMachine`, `ExtractionQuorum`, `LiquidityTierLadder`,
`TreasurySweepJob`, `PayLockX Lock`, `EscrowContract`, and `SettlementFingerprint`.
Operational records must preserve jurisdiction, classification, state, witnesses,
and proof references. APO remains canonical, and where custody action intersects
Sentinel, `TransactionState` and `SentinelState` must be read exactly.

### 4.1 KoreVault operational review

Practitioners should test compartment eligibility, attestation freshness,
encumbrance posture, and witness continuity before any release decision.

### 4.2 KoreTreasury operational review

Treasury posture should be read as a live constraint on movement, not as a
planner preference that can be overridden verbally.

### 4.3 PayLockX and Escrow operational review

Lock contention and escrow conditions should be treated as legal-operational
boundaries. Near-complete paperwork is still incomplete doctrine.

### 4.4 KoreSettlement reconciliation review

Settlement signals support closure only when the custody record, proof retrieval,
and final fingerprint remain aligned.

## 5. Cross-Module Flows

1. High-value release with lock, escrow, quorum, and final settlement check.
2. Treasury sweep denial under deteriorating stress posture.
3. NCD maturity handling with compartment evidence and double anchor closure.

### 5.1 Practitioner Review Method

For each operational review, candidates should record:

1. The event claim being tested.
2. The decisive source artefacts.
3. The blocker or control sufficiency discovered.
4. The lawful practitioner conclusion.
5. The escalation path or closure action.

This keeps custody work handoff-ready and reviewable.

### 5.2 Authority Boundary Rule

Practitioners may reconcile, pause, deny, and escalate, but they must not invent
authority, treat a planner proposal as permission, or convert incomplete proof
into release confidence.

## 6. Regulatory & Standards Anchors

Practitioners must map Basel III HQLA classification, ISO 20022 `camt.*`
records, EMIR / Dodd-Frank custody expectations, MiFID II safeguarding, and UCC
Article 9 style escrow thinking to Kore's stricter evidence and quorum posture.

### 6.1 Quorum as Custody Legibility

Quorum matters because later review depends on proving that no single impatient
actor silently converted proposal into sovereign release.

### 6.2 Posture as Live Constraint

Posture matters because treasury resilience can lawfully narrow what action is
safe even when a movement remains directionally plausible.

### 6.3 Double Anchor as Closure Requirement

An event that looks complete operationally is still incomplete if the proof and
archive path cannot be reconstructed later.

## 7. Concept Catalogue

`CorridorBalancer` proposes movement but never creates authority. `CustodyAttestation`
confirms held state independently. `RiskWeightedPosture` expresses treasury
resilience. `DoubleAnchorReceipt` proves custody finality. `RehypothecationGuard`
blocks prohibited reuse of held value.

### 7.1 Working Vocabulary Candidates Must Use Precisely

Terms such as `release eligibility`, `posture denial`, `quorum insufficiency`,
`proof continuity`, `encumbrance`, and `custody availability` should be used
precisely. Loose wording usually predicts weak escalation packets.

## 8. Worked Exemplars

1. Pause a release on incomplete quorum.
2. Refuse a sweep on low-tier liquidity.
3. Close an NCD event only after full proof retrieval.
4. Detect and escalate a rehypothecation attempt.
5. Reconcile settlement and custody after a delayed completion marker.

### 8.1 Exemplar Review Pattern

Each exemplar should be read in this order:

1. The event claim.
2. The decisive source evidence.
3. The blocker or sufficiency proof.
4. The lawful practitioner action.
5. The closure or escalation output.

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

The corrective doctrine is consistent: return to source artefacts, preserve
quorum and proof continuity, keep posture visible, and escalate with the narrow
truth the case can actually support.

## 10. Reporting Standard

Practitioner reports should explain what is known, what remains blocked, what
evidence is decisive, and where the packet goes next. Strong reports are calm,
specific, and explicit about why safe refusal may be the correct operational
result.

Minimum report structure:

1. Event or packet reviewed.
2. Decisive source artefacts.
3. Blocker or sufficiency conclusion.
4. Authority boundary.
5. Escalation path or closure decision.

## 11. Exam Preparation Map

Prepare each learning outcome with one operational example, one failure branch,
and one evidence bundle expected in review.

Candidates should also expect pressure on why a release was paused, what proof
is still missing, and how the next tier can act without repairing the record.

## 12. Reading List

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

## 13. Closing Statement

Practitioner custody work is the discipline of acting slowly enough to remain
lawful while the corridor around you demands speed.