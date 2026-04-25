# Kore Academy — Ledger, Chain & Bridge — Engineer (KN-E-LCB) — Student Handbook

## 1. Abstract

This handbook focuses on chain and bridge evidence-system design. It examines
how quorum, proof services, replay tooling, route-isolation controls, and
bridge-recovery mechanisms can fail and how Engineers harden them.

## 2. Sovereign Pillars

1. Design for deterministic recovery.
2. Design for attributable proof reproduction.
3. Separate governance, observation, and custody concerns cleanly.
4. Build route isolation into the substrate.
5. Engineer failure visibility, not silent optimism.
6. Anchor every hardening choice to doctrine and threat model.

## 3. Historical & Doctrinal Context

Engineer work exists because sovereign memory surfaces become constitutional
liabilities when they are only partially reproducible, weakly isolated, or too
fragile to survive route stress, epoch rollover, or bridge turbulence. The
Engineer must therefore design for failure visibility, replay fidelity, and
operable hardening.

At Engineer level the candidate is no longer assessed only on whether a proof or
bridge defect was spotted. The deeper question is whether the evidence plane can
be redesigned so nondeterministic replay, route leakage, stale membership, or
custody-link loss become harder to create and easier to review.

Chain and bridge systems fail in ways that look acceptable until challenged. A
proof can verify while still being assembled from weak lineage. A bridge retry
can succeed while silently losing custody continuity. A quorum certificate can
look structurally valid while being produced against stale membership truth.
Engineer doctrine exists to force those hidden weaknesses into explicit design
and testing obligations.

## 4. Module Deep-Dive

### 4.1 KoreChain hardening

- Merkle-tree construction, receipt indexing, checkpoint cadence, and proof-job
  isolation.
- Failure modes: root mismatch, stale checkpoints, slow proof assembly, receipt
  indexing drift.
- Engineers must prove that proofs remain reproducible under route load, delayed
  indexing, and partial recovery rather than only in clean-path conditions.

### 4.2 KoreBridge engineering

- Attestation publication, bridge recovery, HTLC edge conditions, custody-link
  persistence, and evidence routing.
- Bridge hardening is unsafe if recovery can proceed faster than later evidence
  can explain what happened and why custody linkage remained sound.

### 4.3 KoreMesh engineering

- Observer fanout, proof brokering, replay stream durability, and route-segment
  isolation.
- Route isolation must therefore be structural. Tagging or summarising routes is
  not sufficient if evidence services can still leak across corridor boundaries.

### 4.4 Validator engineering

- Epoch rotation design, quorum signer management, slashing evidence, and
  registry propagation.
- Validator policy is governance-sensitive because stale membership truth can
  convert a technically plausible certificate into constitutional weakness.

## 5. Cross-Module Flows

1. Post-incident deterministic replay.
2. External-anchor delay under multi-route load.
3. Quorum anomaly from membership-propagation lag.

### 5.1 Engineering Review Method

When reviewing a chain or bridge design, candidates should record:

1. The engineering claim being made.
2. The decisive evidence surface that proves the claim.
3. The failure mode the design prevents.
4. The proving test that demonstrates the hardening.
5. The rollback or containment path if the design weakens replayability.

This keeps design review grounded in reproducible evidence rather than runtime
confidence.

### 5.2 Deterministic Replay Rule

No evidence-plane design is acceptable if later replay depends on manual rescue,
hidden operator memory, or route-blind stitching. Determinism is a first-order
engineering property.

## 6. Regulatory & Standards Anchors

At Engineer level the dominant question is whether technical design choices
still uphold traceability, resilience, and key-control expectations under the
relevant frameworks.

### 6.1 Replayability as Engineering Obligation

Replay determinism is not only an incident convenience. It is part of how the
corridor proves what it knew, when it knew it, and what evidence it relied on.

### 6.2 Route Isolation as Structural Control

Route isolation matters because sovereignty breaks down when evidence from one
policy lane can contaminate another under load or recovery.

### 6.3 Custody Linkage as Recovery Constraint

Bridge recovery is only trustworthy when custody linkage remains attributable
through retry, delay, and partial failure.

## 7. Concept Catalogue

Expanded: `ForkRecoveryKit`, `SlashingPolicy`, `CheckpointManifest`,
`ValidatorQuorum`, `BridgeCustodyKey`, `ReplayLedger`, `ProofService`,
`ExternalAnchor`, and `ChainObserver` topology.

### 7.1 Design Vocabulary Candidates Must Use Precisely

Terms such as `deterministic replay`, `route-pure evidence`, `membership
freshness`, `custody continuity`, `checkpoint drift`, and `proof lineage` should
be used with precision. Loose vocabulary usually predicts weak engineering
claims.

## 8. Worked Exemplars

1. Designing replay after partial proof-index failure.
2. Hardening observer independence without route latency blowout.
3. Refactoring bridge attestation persistence.
4. Engineering checkpoint freshness alerts.
5. Building a slashing-evidence pipeline.

### 8.1 Exemplar Review Pattern

Each exemplar should be read in this order:

1. The design defect.
2. The operational harm it creates.
3. The hardening principle applied.
4. The proving test.
5. The residual risk that remains.

## 9. Common Pitfalls & Corrective Doctrine

1. Designing proof services that are irreproducible at scale.
2. Confusing route tagging with actual route isolation.
3. Treating epoch rollover as a purely administrative event.
4. Hardening only dashboards rather than source evidence.
5. Ignoring custody linkage on bridge redesign.
6. Relying on manual replay assembly.
7. Failing to test exclusion-proof scope handling.
8. Weak postmortem attribution.
9. Over-centralising observer trust.
10. Forgetting treaty-specific anchor policies.

The corrective doctrine is consistent: return to the decisive evidence surface,
restore replay determinism and route purity structurally, and prove the repair
under hostile conditions rather than only nominal ones.

## 10. Reporting Standard

Engineer findings should explain why a design is accepted, rejected, or requires
hardening. Strong reports identify the first disqualifying weakness, connect it
to replay, custody, or route risk, and specify the proving test or rollback
discipline that governs the correction.

Minimum report structure:

1. Engineering claim reviewed.
2. Decisive defect or accepted control.
3. Replay, route, and custody impact.
4. Required hardening or acceptance rationale.
5. Test and rollback expectations.

## 11. Exam Preparation Map

Expect engineering design reviews, threat-model questions, and labs that require
candidate-built corrective packages.

Candidates should also expect pressure on how the design behaves when index lag,
route contention, stale membership, or bridge retry all occur together.

## 12. Reading List

Practitioner artefacts, Academy engineering doctrine, STRIDE references, NIST
SP 800-57, FIPS 140-3, FATF Rec 16, MAS PS-N02.

## 13. Closing Statement

The Engineer handbook equips candidates to shape sovereign memory systems that
remain reproducible, governable, and recoverable under real operational stress.