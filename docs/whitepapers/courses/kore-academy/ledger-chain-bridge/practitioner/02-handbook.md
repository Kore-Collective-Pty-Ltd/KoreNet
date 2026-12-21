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

At Practitioner tier the problem is not yet redesigning the mesh, bridge, or
validator topology. It is recognising when the evidence plane is too weak,
stale, mixed, or poorly scoped to support confident narrative. A practitioner
who rushes past that weakness can contaminate the incident packet before the next
tier ever sees it.

This tier therefore exists to normalise bounded interpretation. A healthy
endpoint, attractive dashboard, or almost-complete attestation is not enough.
Practitioners must keep replay scope explicit, preserve route purity, record raw
identifiers before explanation, and escalate only what the evidence actually
supports.

## 4. Module Deep-Dive

### 4.1 KoreChain operational review

- `CheckpointScheduler` and `ReceiptIndexer` define the continuity context.
- Practitioners read lag, staleness, and proof-response shape rather than merely
  verifying that an endpoint answered.
- Key records: `checkpoint_id`, `receipt_id`, `block_height`, `merkle_root`.
- Checkpoint health should be judged by freshness and explainability, not by the
  mere presence of a returned proof.

### 4.2 KoreBridge evidence reconciliation

- `BridgeAttestationPublisher`, `ClaimWitness`, and `RefundConductor` are common
  incident surfaces.
- Bridge evidence must always tie back to custody, HTLC timing, and chain
  commitment.
- Key records: `swap_id`, `attestation_id`, `hash_lock`, `expiry_at`.
- Bridge confidence is weak if custody linkage or expiry discipline has to be
  inferred rather than shown directly.

### 4.3 KoreMesh observer and replay surfaces

- `ObserverFeed`, `ProofBroker`, and `ReplayStream` expose the evidence needed
  for classification.
- Mesh delay is not itself a chain failure, but it can obscure timely judgment.
- Replay should stabilise interpretation before narrative, not be treated as a
  cosmetic confirmation step.

### 4.4 KoreChain.Validators review surfaces

- `ValidatorRegistry`, `QuorumSigner`, and `EpochRotator` define whether a
  certificate is interpretable.
- Practitioner work focuses on reading membership and certificate sufficiency,
  not altering governance.
- Epoch and membership context should be read as explanation surfaces, not as
  excuses for ignoring certificate weakness.

## 5. Cross-Module Flows

1. Bridge attestation to checkpointed receipt review.
2. Observer disagreement to replay initiation.
3. Quorum anomaly to Engineer escalation.

### 5.1 Practitioner Review Method

For each operational review, candidates should record:

1. The event or claim being tested.
2. The decisive source artefacts.
3. The scope, route, or freshness weakness discovered.
4. The lawful Practitioner conclusion.
5. The escalation path or bounded closure action.

This keeps chain and bridge work moderation-ready.

### 5.2 Authority Boundary Rule

Practitioners may classify, stabilise, replay, and escalate, but they must not
invent governance meaning, convert provisional anchors into final ones, or make
recovery claims beyond the evidence plane.

## 6. Regulatory & Standards Anchors

Practitioner operations are particularly sensitive to evidence retention,
originator/beneficiary traceability, and key-control discipline. FATF Rec 16,
MAS PS-N02, Basel prudential treatment, and NIST key-management guidance remain
the dominant anchors at this level.

### 6.1 Replay as Operational Legibility

Replay matters because later review depends on reconstructing what the corridor
actually knew and when it knew it, rather than accepting a dashboard summary.

### 6.2 Quorum as Governance Boundary

Quorum matters because a technically well-formed certificate can still be
insufficient if its membership context is stale or mis-scoped.

### 6.3 Route Purity as Incident Discipline

Route purity matters because mixed treaty evidence can silently contaminate an
otherwise plausible bridge or chain narrative.

## 7. Concept Catalogue

Expanded focus: `ValidatorQuorum`, `CheckpointManifest`, `ExternalAnchor`,
`ReplayLedger`, `ForkRecoveryKit`, `BridgeCustodyKey`, `HTLC`, and
`ChainObserver`.

### 7.1 Working Vocabulary Candidates Must Use Precisely

Terms such as `checkpoint freshness`, `provisional anchor`, `epoch boundary`,
`route contamination`, `replay scope`, and `custody linkage` should be used
precisely. Loose language usually predicts weak escalation packets.

## 8. Worked Exemplars

1. Stale checkpoint with otherwise valid proof.
2. Quorum certificate signed by a member from the prior epoch.
3. Bridge refund dispute where replay resolves the claim.
4. Observer disagreement caused by route lag rather than false commitment.
5. Evidence-bundle contamination across treaty routes.

### 8.1 Exemplar Review Pattern

Each exemplar should be read in this order:

1. The event claim.
2. The decisive source evidence.
3. The scope, freshness, or route weakness.
4. The lawful Practitioner action.
5. The escalation or bounded closure output.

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

The corrective doctrine is consistent: preserve raw identifiers, stabilise replay
scope, keep bridge evidence tied to custody context, and escalate with the
narrowest truthful interpretation the case can support.

## 10. Reporting Standard

Practitioner reports should explain what is known, what remains weak, what raw
artefacts are decisive, and where the packet should go next. Strong reports are
calm, route-pure, replay-aware, and explicit about authority limits.

Minimum report structure:

1. Event or packet reviewed.
2. Decisive source artefacts.
3. Scope, freshness, or route blocker.
4. Authority boundary.
5. Escalation path or closure decision.

## 11. Exam Preparation Map

Expect written questions on state classification, replay initiation, bridge
evidence linkage, and quorum inspection. Labs and viva align to those same
surfaces.

Candidates should also expect pressure on why replay was required, what evidence
is still missing, and how the next tier can act without rebuilding the record.

## 12. Reading List

1. Associate handbook and runbook
2. Academy operational escalation doctrine
3. RFC 6962
4. NIST SP 800-57
5. FATF Rec 16 interpretive guidance
6. MAS PS-N02

## 13. Closing Statement

The Practitioner handbook trains candidates to stabilise evidence and judgement
in the first operational minutes of a bridge or chain concern. It is the core
manual for bounded sovereign response.