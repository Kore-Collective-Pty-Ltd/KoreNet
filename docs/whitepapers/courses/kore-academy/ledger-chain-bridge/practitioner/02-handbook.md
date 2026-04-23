# Kore Academy — Ledger, Chain & Bridge — Practitioner (KN-P-LCB) — Student Handbook

## 1. Abstract

This handbook develops the operational posture required at Practitioner level.
It focuses on how teams review checkpoints, validate quorum, reconcile bridge
and chain evidence, classify anchor states, and prepare escalation-ready replay
packages.

## 2. Sovereign Pillars

1. Operational action follows committed evidence.
2. Bounded authority must be explicit in every incident note.
3. Replay begins with scope discipline.
4. Quorum anomalies are never normalised away.
5. Bridge evidence without custody context is incomplete.
6. Observer disagreement must be recorded before it is interpreted.
7. Every dossier must be moderation-ready.

## 3. Historical & Doctrinal Context

Practitioner work exists because most bridge and chain incidents do not begin as
catastrophic failures; they begin as subtle mismatches between checkpoint age,
observer confirmation, quorum membership, route purity, or bridge attestation
context. The Nation requires Practitioners who can stabilise interpretation and
package the matter correctly before Engineer or Architect intervention.

## 4. Module Deep-Dive

### 4.1 KoreChain operational review

- `CheckpointScheduler` and `ReceiptIndexer` define the continuity context.
- Practitioners read lag, staleness, and proof-response shape rather than merely
  verifying that an endpoint answered.
- Key records: `checkpoint_id`, `receipt_id`, `block_height`, `merkle_root`.

### 4.2 KoreBridge evidence reconciliation

- `BridgeAttestationPublisher`, `ClaimWitness`, and `RefundConductor` are common
  incident surfaces.
- Bridge evidence must always tie back to custody, HTLC timing, and chain
  commitment.
- Key records: `swap_id`, `attestation_id`, `hash_lock`, `expiry_at`.

### 4.3 KoreMesh observer and replay surfaces

- `ObserverFeed`, `ProofBroker`, and `ReplayStream` expose the evidence needed
  for classification.
- Mesh delay is not itself a chain failure, but it can obscure timely judgment.

### 4.4 KoreChain.Validators review surfaces

- `ValidatorRegistry`, `QuorumSigner`, and `EpochRotator` define whether a
  certificate is interpretable.
- Practitioner work focuses on reading membership and certificate sufficiency,
  not altering governance.

## 5. Cross-Module Flows

1. Bridge attestation to checkpointed receipt review.
2. Observer disagreement to replay initiation.
3. Quorum anomaly to Engineer escalation.

## 6. Regulatory & Standards Anchors

Practitioner operations are particularly sensitive to evidence retention,
originator/beneficiary traceability, and key-control discipline. FATF Rec 16,
MAS PS-N02, Basel prudential treatment, and NIST key-management guidance remain
the dominant anchors at this level.

## 7. Concept Catalogue

Expanded focus: `ValidatorQuorum`, `CheckpointManifest`, `ExternalAnchor`,
`ReplayLedger`, `ForkRecoveryKit`, `BridgeCustodyKey`, `HTLC`, and
`ChainObserver`.

## 8. Worked Exemplars

1. Stale checkpoint with otherwise valid proof.
2. Quorum certificate signed by a member from the prior epoch.
3. Bridge refund dispute where replay resolves the claim.
4. Observer disagreement caused by route lag rather than false commitment.
5. Evidence-bundle contamination across treaty routes.

## 9. Common Pitfalls & Corrective Doctrine

1. Treating provisional anchors as final.
2. Skipping replay because the dashboard appears clear.
3. Escalating with screenshots instead of raw identifiers.
4. Ignoring bridge custody context on attestation review.
5. Misreading epoch rollover as malfeasance.
6. Failing to record the precise checkpoint freshness gap.
7. Mixing route evidence.
8. Using exclusion proof against the wrong root.
9. Omitting moderator-ready summaries.
10. Taking actions outside Practitioner authority.

## 10. Exam Preparation Map

Expect written questions on state classification, replay initiation, bridge
evidence linkage, and quorum inspection. Labs and viva align to those same
surfaces.

## 11. Reading List

1. Associate handbook and runbook
2. Academy operational escalation doctrine
3. RFC 6962
4. NIST SP 800-57
5. FATF Rec 16 interpretive guidance
6. MAS PS-N02

## 12. Closing Statement

The Practitioner handbook trains candidates to stabilise evidence and judgement
in the first operational minutes of a bridge or chain concern. It is the core
manual for bounded sovereign response.