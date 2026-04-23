# KoreChain-DLT - Double Anchor & Proofs - Sovereign Auditor (KN-SA-DLT-DAP) - Laboratory Corridor Runbook

## 1. Abstract

This laboratory runbook is the sovereign procedural companion to the Double Anchor & Proofs Sovereign Auditor credential. It defines the sandbox or orientation topology, the pre-flight checks, the required exercises, the invariants that bind every sitting, the incident doctrine used when the corridor goes off-nominal, and the scoring logic by which the faculty marks the practical component.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Cross-ledger reconciliation with cryptographic witness.
6. Audit-chain integrity under institutional review.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Corridor Topology

The issued training environment is `corridor:sandbox:double-anchor-proofs:sovereign-auditor`. Candidates receive a KoreID training persona, a faculty-issued signing handle, a bounded evidence workspace, and access only to the modules listed in the curriculum for this track. Reset discipline follows the Academy rule: evidence survives, mutable working state does not.

## 4. Pre-Flight Checklist

1. Verify KoreChain is reachable and its evidence surfaces are current.
2. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
3. Verify PostgreSQL (Fabric.Data) is reachable and its evidence surfaces are current.
4. Verify KoreChain is reachable and its evidence surfaces are current.
5. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
6. Verify PostgreSQL (Fabric.Data) is reachable and its evidence surfaces are current.
7. Verify KoreChain is reachable and its evidence surfaces are current.
8. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
9. Verify PostgreSQL (Fabric.Data) is reachable and its evidence surfaces are current.
10. Verify KoreChain is reachable and its evidence surfaces are current.
11. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
12. Verify PostgreSQL (Fabric.Data) is reachable and its evidence surfaces are current.
13. Verify KoreChain is reachable and its evidence surfaces are current.
14. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
15. Verify PostgreSQL (Fabric.Data) is reachable and its evidence surfaces are current.

## 5. Lab Exercises

### 5.1 L-01 - DoubleAnchorReceipt

Outcome mapping: `LO-DAP-SA-01`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain` evidence surface are active and attributable.

Objective: inspect or operate `DoubleAnchorReceipt` in `KoreChain` and show why the following concept description matters in practice: Pair (DB write, chain anchor) emitted atomically..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain`.
2. Retrieve the signed identifier or evidence reference for `DoubleAnchorReceipt`.
3. Compare observed state against the doctrinal pillar 'Atomic double-anchor — DB write and chain anchor as one receipt.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `DoubleAnchorReceipt` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 38 minutes.
### 5.2 L-02 - MerkleRoot

Outcome mapping: `LO-DAP-SA-02`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators` evidence surface are active and attributable.

Objective: inspect or operate `MerkleRoot` in `KoreChain.Validators` and show why the following concept description matters in practice: Committed root over a block of sovereign events..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators`.
2. Retrieve the signed identifier or evidence reference for `MerkleRoot`.
3. Compare observed state against the doctrinal pillar 'Merkle root construction and witness retention.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `MerkleRoot` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 41 minutes.
### 5.3 L-03 - InclusionProof

Outcome mapping: `LO-DAP-SA-03`.

Pre-conditions: candidate persona, corridor entitlement, and the `PostgreSQL (Fabric.Data)` evidence surface are active and attributable.

Objective: inspect or operate `InclusionProof` in `PostgreSQL (Fabric.Data)` and show why the following concept description matters in practice: Merkle path proving membership of a leaf in a root..

Procedure:

1. Open the issued corridor or workshop lane for `PostgreSQL (Fabric.Data)`.
2. Retrieve the signed identifier or evidence reference for `InclusionProof`.
3. Compare observed state against the doctrinal pillar 'Inclusion/exclusion proof production and verification.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `InclusionProof` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 44 minutes.
### 5.4 L-04 - ExclusionProof

Outcome mapping: `LO-DAP-SA-04`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain` evidence surface are active and attributable.

Objective: inspect or operate `ExclusionProof` in `KoreChain` and show why the following concept description matters in practice: Proof that a claimed leaf is not in a committed root..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain`.
2. Retrieve the signed identifier or evidence reference for `ExclusionProof`.
3. Compare observed state against the doctrinal pillar 'Proof retention, rotation, and revocation.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `ExclusionProof` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 47 minutes.
### 5.5 L-05 - ProofRetentionPolicy

Outcome mapping: `LO-DAP-SA-05`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators` evidence surface are active and attributable.

Objective: inspect or operate `ProofRetentionPolicy` in `KoreChain.Validators` and show why the following concept description matters in practice: Retention schedule for proof artefacts per asset class..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators`.
2. Retrieve the signed identifier or evidence reference for `ProofRetentionPolicy`.
3. Compare observed state against the doctrinal pillar 'Cross-ledger reconciliation with cryptographic witness.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `ProofRetentionPolicy` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 50 minutes.
### 5.6 L-06 - ProofRevocation

Outcome mapping: `LO-DAP-SA-06`.

Pre-conditions: candidate persona, corridor entitlement, and the `PostgreSQL (Fabric.Data)` evidence surface are active and attributable.

Objective: inspect or operate `ProofRevocation` in `PostgreSQL (Fabric.Data)` and show why the following concept description matters in practice: Documented revocation of a previously published proof..

Procedure:

1. Open the issued corridor or workshop lane for `PostgreSQL (Fabric.Data)`.
2. Retrieve the signed identifier or evidence reference for `ProofRevocation`.
3. Compare observed state against the doctrinal pillar 'Audit-chain integrity under institutional review.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `ProofRevocation` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 53 minutes.
### 5.7 L-07 - AnchorCompactor

Outcome mapping: `LO-DAP-SA-07`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain` evidence surface are active and attributable.

Objective: inspect or operate `AnchorCompactor` in `KoreChain` and show why the following concept description matters in practice: Periodic compaction of anchor artefacts into audit bundles..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain`.
2. Retrieve the signed identifier or evidence reference for `AnchorCompactor`.
3. Compare observed state against the doctrinal pillar 'Atomic double-anchor — DB write and chain anchor as one receipt.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `AnchorCompactor` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 56 minutes.
### 5.8 L-08 - ChainWitness

Outcome mapping: `LO-DAP-SA-08`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators` evidence surface are active and attributable.

Objective: inspect or operate `ChainWitness` in `KoreChain.Validators` and show why the following concept description matters in practice: Independent observer co-signing external anchor confirmations..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators`.
2. Retrieve the signed identifier or evidence reference for `ChainWitness`.
3. Compare observed state against the doctrinal pillar 'Merkle root construction and witness retention.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `ChainWitness` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 59 minutes.
### 5.9 L-09 - HashChainLedger

Outcome mapping: `LO-DAP-SA-09`.

Pre-conditions: candidate persona, corridor entitlement, and the `PostgreSQL (Fabric.Data)` evidence surface are active and attributable.

Objective: inspect or operate `HashChainLedger` in `PostgreSQL (Fabric.Data)` and show why the following concept description matters in practice: SHA-256 forward-chained audit log..

Procedure:

1. Open the issued corridor or workshop lane for `PostgreSQL (Fabric.Data)`.
2. Retrieve the signed identifier or evidence reference for `HashChainLedger`.
3. Compare observed state against the doctrinal pillar 'Inclusion/exclusion proof production and verification.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `HashChainLedger` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 62 minutes.
### 5.10 L-10 - RootCommitSchedule

Outcome mapping: `LO-DAP-SA-10`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain` evidence surface are active and attributable.

Objective: inspect or operate `RootCommitSchedule` in `KoreChain` and show why the following concept description matters in practice: Cadence at which roots are committed and externally anchored..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain`.
2. Retrieve the signed identifier or evidence reference for `RootCommitSchedule`.
3. Compare observed state against the doctrinal pillar 'Proof retention, rotation, and revocation.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `RootCommitSchedule` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 65 minutes.


## 6. Advanced Exercises

1. Advanced drill on `DisputeResolutionPack` under mixed evidence and escalated review posture.
2. Advanced drill on `ProofPortal` under mixed evidence and escalated review posture.
3. Advanced drill on `AuditBundleEnvelope` under mixed evidence and escalated review posture.

## 7. Laboratory Invariants

1. Preserve attributable evidence for `DoubleAnchorReceipt` at every step.
2. Preserve attributable evidence for `MerkleRoot` at every step.
3. Preserve attributable evidence for `InclusionProof` at every step.
4. Preserve attributable evidence for `ExclusionProof` at every step.
5. Preserve attributable evidence for `ProofRetentionPolicy` at every step.
6. Preserve attributable evidence for `ProofRevocation` at every step.

## 8. Incident Doctrine

If the corridor, workshop surface, or role lane behaves unexpectedly, the candidate pauses immediately, records the last healthy identifier set, timestamps the deviation, captures the affected module, and alerts the invigilator. No candidate may improvise escalation powers or rewrite evidence after the fact.

## 9. Submission and Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Corridor and entitlement discipline | 20% |
| Evidence and identifier quality | 20% |
| Doctrinal reasoning | 20% |
| Module-state interpretation | 20% |
| Submission quality | 20% |

## 10. References

1. docs/whitepapers/korechain-certification.md
2. docs/whitepapers/build/courses/curriculum.py
3. ISO 20022 — asset tokenisation messaging
4. Basel Committee — cryptoasset prudential treatment
5. NIST SP 800-107 (hash function security recommendations)
6. RFC 6962 (Certificate Transparency, Merkle tree patterns)
7. ISO/IEC 27037 (digital evidence handling)
8. KoreChain doctrine and production operating notes
9. KoreChain.Validators doctrine and production operating notes
10. PostgreSQL (Fabric.Data) doctrine and production operating notes

## 11. Closing Statement

The laboratory component exists to teach candidates how to handle real subsystem evidence under institutional discipline. The candidate who completes it can work inside the track's corridor without losing attribution, doctrine, or reviewability.
