# Kore Academy — Ledger, Chain & Bridge — Associate (KN-A-LCB) — Mock Examination

## 1. Abstract

This mock examination rehearses the written assessment for the Associate
credential. It follows the live pattern: Section A short answers, Section B
scenarios, Section C artefact inspection, and Section D doctrinal essays. The
paper is closed-book, formally written, and anchored to named Kore Nation
subsystems.

## 2. Sovereign Pillars

1. Closed-book discipline.
2. Named subsystems in every answer.
3. Proof fidelity over narrative flourish.
4. Checkpoint and quorum references must stay canonical.
5. Regulatory anchors are cited where relevant.
6. The sitting is under Bond of Honour.

## 3. Examination Instructions

- Duration: 3 hours.
- Total marks: 200.
- Pass: 120 marks.
- Distinction: 160 marks.
- Section B minimum: 35 of 70.

## 4. Section A — Short-Answer Questions

### A.01 — What does `DoubleAnchorReceipt` prove?

Model answer: it proves that a business or bridge event has both a persisted
operational record and a committed KoreChain reference, allowing later review to
link database state to chain state.

### A.02 — What is `ValidatorQuorum`?

Model answer: it is the threshold of active validators required to ratify block
or checkpoint state; a single signer cannot create sovereign truth.

### A.03 — Why is `ExternalAnchor` not a replacement for KoreChain?

Model answer: because external confirmation extends proof reach but does not
redefine the sovereign source of committed truth, which remains KoreChain.

### A.04 — Define `MerkleProof`.

Model answer: a reproducible branch showing how a leaf hashes up to a committed
root, supporting inclusion or exclusion verification.

### A.05 — What does `ProofService` return?

Model answer: proof material, the relevant root reference, and verification data
adequate for independent checking.

### A.06 — What is a `CheckpointManifest`?

Model answer: a periodic continuity artefact containing checkpoint identifiers,
quorum references, and state needed to support replay or drift review.

### A.07 — What does `ChainObserver` do?

Model answer: it independently watches external-anchor progression and records
confirmation-depth evidence without replacing validator authority.

### A.08 — What is `ReplayLedger` used for?

Model answer: deterministic reconstruction of event order after divergence,
delay, dispute, or audit challenge.

### A.09 — Why does `BridgeCustodyKey` matter in this track?

Model answer: because bridge claims and attestations are not lawful unless
custody authority remains threshold-controlled and attributable.

### A.10 — What is `ChainEpoch`?

Model answer: the bounded period over which a validator membership set remains
active for quorum and checkpoint duties.

### A.11 — Define `ForkRecoveryKit`.

Model answer: the doctrine and tooling set used to recover forward progress when
chain participants diverge.

### A.12 — What does `SlashingPolicy` govern?

Model answer: attributable penalties for validator malfeasance or severe
governance breaches.

### A.13 — Why are screenshots inadequate proof?

Model answer: because they cannot be independently replayed or cryptographically
verified like raw proof material can.

### A.14 — What is the relationship between bridge attestation and chain commit?

Model answer: the bridge attestation describes or summarises a bridge event,
while chain commit makes the evidence durable and independently inspectable.

### A.15 — Why must checkpoint freshness be checked first?

Model answer: because stale checkpoint context can make an otherwise valid proof
misleading when continuity has changed.

### A.16 — What does `GenesisPipeline` refer to?

Model answer: the ordered activation path for validator service prior to normal
epoch participation.

### A.17 — What distinguishes inclusion from exclusion proof?

Model answer: inclusion shows a leaf is present under a root; exclusion shows a
leaf is absent under the stated root and scope.

### A.18 — Why is quorum latency reportable?

Model answer: because delayed quorum threatens checkpoint freshness and the
timeliness of committed truth.

### A.19 — What is `HTLC` in bridge terms?

Model answer: a hashed time-locked contract used to control claim or refund
rights on a bridge flow.

### A.20 — What does observer independence protect against?

Model answer: false comfort created when the same actors both produce and verify
external confirmation evidence.

### A.21 — What should an Associate record from a proof response?

Model answer: request identifier, root reference, branch material, verification
result, timestamp, and related checkpoint if relevant.

### A.22 — Why does replay require checkpoint context?

Model answer: because replay without a known continuity reference may reproduce
noise rather than the authoritative sequence.

### A.23 — What makes an anchor provisional?

Model answer: insufficient confirmation depth, unresolved observer disagreement,
or missing link back to committed KoreChain material.

### A.24 — Why is treaty-route separation important?

Model answer: because evidence and permissions differ by corridor and
jurisdiction, and mixing them contaminates later review.

### A.25 — What belongs in an Associate evidence envelope?

Model answer: proof artefacts, checkpoint references, replay extracts, bridge or
observer notes, and candidate annotations tying each to named subsystems.

## 5. Section B — Scenario Questions

### B.01 — Delayed external BTC confirmations

Scenario: a bridge attestation is committed on KoreChain but the BTC external
anchor remains at two confirmations after the expected window.

Questions: identify the authoritative truth source; state the operator's next
evidence step; explain what not to overstate.

Model answer: KoreChain commitment remains authoritative; the operator records
current confirmation depth and observer digest, then monitors for threshold
completion without describing the sovereign commitment as missing.

### B.02 — Missing receipt-to-row linkage

Scenario: a receipt exists but the candidate cannot recover the originating row
reference from the application dossier.

Model answer: the event is evidentially incomplete and must be escalated for row
mapping before closure.

### B.03 — Checkpoint freshness breach

Scenario: proof verification succeeds but the latest checkpoint is 42 minutes
old in a corridor that expects 15-minute cadence.

Model answer: the proof may be technically valid yet operationally concerning;
the candidate flags checkpoint staleness before drawing downstream conclusions.

### B.04 — Observer disagreement

Scenario: two observer feeds disagree on external confirmation depth.

Model answer: candidate records both digests, checks treaty route and feed age,
and refrains from declaring finality until the discrepancy is resolved.

### B.05 — Bridge claim timing dispute

Scenario: claimant asserts a valid claim while replay suggests HTLC expiry was
already reached.

Model answer: candidate compares expiry, claim timestamp, and attestation chain;
if expiry preceded claim, lawful outcome is refund or dispute escalation.

### B.06 — Validator membership drift

Scenario: the quorum certificate references a signer absent from the current
registry view.

Model answer: candidate checks epoch context first, then escalates if signer
membership cannot be reconciled with the active or immediately prior epoch.

### B.07 — Replay sequence gap

Scenario: replay export contains a timestamp gap without corresponding incident
note.

Model answer: candidate marks the gap as unresolved and requests the missing
event or incident dossier before treating the replay as complete.

### B.08 — Exclusion proof misuse

Scenario: operator uses exclusion proof for a different root than the one in the
case file.

Model answer: conclusion is invalid; proof scope must match the committed root
under review.

### B.09 — Treaty-route contamination

Scenario: evidence bundle contains observer events from a separate corridor.

Model answer: bundle fails evidentiary hygiene and must be rebuilt with route
purity restored.

### B.10 — Slashing rumour without case file

Scenario: dashboard notes imply slashing but no case dossier exists.

Model answer: candidate does not assert slashing occurred; only an attributable
case file or registry update is sufficient.

## 6. Section C — Artefact Inspection

### C.01 — Inspect a receipt header

Candidate identifies missing `checkpoint_id`, stale `committed_at`, and absent
route notation.

### C.02 — Inspect a proof response

Candidate identifies mismatched root and branch hash order.

### C.03 — Inspect an external anchor note

Candidate identifies missing confirmation depth and observer digest.

### C.04 — Inspect a replay extract

Candidate identifies an unexplained sequence gap.

### C.05 — Inspect a quorum certificate summary

Candidate identifies missing epoch reference and signer count.

## 7. Section D — Doctrinal Essays

1. Why committed sovereign memory must outrank dashboard narratives.
2. Why observer independence and validator independence solve different risks.
3. Why replay is a constitutional discipline rather than a post-incident luxury.

## 8. Marking Matrix

| Section | Weight | Marks |
|---|---:|---:|
| A | 30% | 60 |
| B | 35% | 70 |
| C | 15% | 30 |
| D | 20% | 40 |

## 9. Marking Guidance

Strong answers identify the decisive proof surface, distinguish committed from
provisional evidence, and explain what can be safely asserted at Associate tier.

Top scripts also make the closure threshold explicit. Weak scripts often find
the right issue but never say which checkpoint, receipt, observer record, or
proof branch would justify the conclusion.

## 10. Appeals Doctrine

Appeals must identify the question, the candidate answer, and the alleged
marking inconsistency. General dissatisfaction is not grounds for appeal.

## 11. Closing Statement

The mock examination conditions the candidate to answer with evidence,
subsystems, and doctrinal precision. Passing it signals readiness for the live
written paper; failing it identifies the exact areas where handbook and lab work
must be repeated before progression.