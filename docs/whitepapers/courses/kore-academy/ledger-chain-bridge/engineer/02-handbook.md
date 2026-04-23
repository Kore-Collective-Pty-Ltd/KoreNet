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

## 4. Module Deep-Dive

### 4.1 KoreChain hardening

- Merkle-tree construction, receipt indexing, checkpoint cadence, and proof-job
  isolation.
- Failure modes: root mismatch, stale checkpoints, slow proof assembly, receipt
  indexing drift.

### 4.2 KoreBridge engineering

- Attestation publication, bridge recovery, HTLC edge conditions, custody-link
  persistence, and evidence routing.

### 4.3 KoreMesh engineering

- Observer fanout, proof brokering, replay stream durability, and route-segment
  isolation.

### 4.4 Validator engineering

- Epoch rotation design, quorum signer management, slashing evidence, and
  registry propagation.

## 5. Cross-Module Flows

1. Post-incident deterministic replay.
2. External-anchor delay under multi-route load.
3. Quorum anomaly from membership-propagation lag.

## 6. Regulatory & Standards Anchors

At Engineer level the dominant question is whether technical design choices
still uphold traceability, resilience, and key-control expectations under the
relevant frameworks.

## 7. Concept Catalogue

Expanded: `ForkRecoveryKit`, `SlashingPolicy`, `CheckpointManifest`,
`ValidatorQuorum`, `BridgeCustodyKey`, `ReplayLedger`, `ProofService`,
`ExternalAnchor`, and `ChainObserver` topology.

## 8. Worked Exemplars

1. Designing replay after partial proof-index failure.
2. Hardening observer independence without route latency blowout.
3. Refactoring bridge attestation persistence.
4. Engineering checkpoint freshness alerts.
5. Building a slashing-evidence pipeline.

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

## 10. Exam Preparation Map

Expect engineering design reviews, threat-model questions, and labs that require
candidate-built corrective packages.

## 11. Reading List

Practitioner artefacts, Academy engineering doctrine, STRIDE references, NIST
SP 800-57, FIPS 140-3, FATF Rec 16, MAS PS-N02.

## 12. Closing Statement

The Engineer handbook equips candidates to shape sovereign memory systems that
remain reproducible, governable, and recoverable under real operational stress.