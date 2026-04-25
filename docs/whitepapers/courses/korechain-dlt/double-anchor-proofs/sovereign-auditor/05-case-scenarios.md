# KoreChain-DLT — Double Anchor & Proofs — Sovereign Auditor (KN-SA-DLT-DAP) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT Double Anchor & Proofs Sovereign Auditor credential (`KN-SA-DLT-DAP`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the Double Anchor & Proofs track, a candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates defend their answers under oral examination conditions; the panel assesses doctrinal clarity, sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Cross-ledger reconciliation with cryptographic witness.
6. Audit-chain integrity under institutional review.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before reading the model. After self-preparation, compare your path with the model and identify gaps. Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates cite production-faithful evidence handling, name real enum values, and make self-consistent sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the model defence path is acceptable if the candidate's path is doctrinally sound and cites the correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

### C-01 — `DoubleAnchorReceipt`: Incident Response

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `DoubleAnchorReceipt`

**Scenario.** A production operator invokes ``DoubleAnchorReceipt`` in ``KoreChain`` during a live settlement window. Midway through the operation, ``KoreChain.Validators`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``DoubleAnchorReceipt`` has entered an inconsistent state. ``KoreChain`` shows `state_code=2` but ``KoreChain.Validators`` shows the corridor as `state_code=0`. Sentinel is escalating to `CASE_ELEVATED`.

**Regulatory context.** ISO 20022 — asset tokenisation messaging. Doctrinal pillar: *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.

**Model defence path.** (1) Halt the operation and preserve current state. (2) Open an incident dossier citing both ``DoubleAnchorReceipt`` and ``MerkleRoot``. (3) Escalate to Sovereign Auditor with a timeline. (4) Do not release any downstream evidence until contradicting states are reconciled by quorum. (5) Produce a KoreChain-anchored resolution record.

**Panel brief — targeted questions.**

- Why does the contradiction between ``KoreChain`` and ``KoreChain.Validators`` require a Sovereign Auditor?
- What regulatory anchor (ISO 20022 — asset tokenisation messaging) requires you to preserve state during reconciliation?
- What happens to the operation if reconciliation fails within the time-bound?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-02 — `MerkleRoot`: Anchor Gap Remediation

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `KoreChain.Validators` | **Concept.** `MerkleRoot`

**Scenario.** An audit inspection reveals that 12 ``MerkleRoot`` records in ``KoreChain.Validators`` have `anchor_tx_id=null`. They were written but never anchored to KoreChain.

**Candidate brief.** You are the operator responsible. The audit team requests an explanation and a corrective action plan within 24 hours.

**Regulatory context.** Basel Committee — cryptoasset prudential treatment. Doctrinal pillar: *'Merkle root construction and witness retention.'*.

**Model defence path.** (1) Identify the anchor failure window from the compaction logs. (2) Re-queue all 12 records for anchoring via the compaction service. (3) Escalate records older than 48 hours to Sovereign Auditor. (4) Write a corrective action plan: root cause, timeline, and controls. (5) Submit the plan to the Board of Examiners via the Academy Registrar.

**Panel brief — targeted questions.**

- What is the sovereign evidence SLO for ``MerkleRoot`` anchoring?
- Which doctrinal pillar is violated by un-anchored records?
- What is the difference between a `CASE_OPEN` and a `CASE_ELEVATED` in this context?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-03 — `InclusionProof`: Corridor Onboarding Gate

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `InclusionProof`

**Scenario.** A new corridor is being onboarded for the Double Anchor & Proofs track. The ``InclusionProof`` configuration in ``PostgreSQL (Fabric.Data)`` has not yet been ratified by the Corridor Chamber.

**Candidate brief.** You are the operator preparing the corridor onboarding. The ``InclusionProof`` configuration is staged but not ratified. A counterparty is requesting a test operation.

**Regulatory context.** NIST SP 800-107 (hash function security recommendations). Doctrinal pillar: *'Inclusion/exclusion proof production and verification.'*.

**Model defence path.** (1) Refuse the test operation until the ``InclusionProof`` configuration is ratified. (2) Escalate the ratification request to the Corridor Chamber with a complete dossier. (3) The dossier must include: ``ExclusionProof`` configuration review, regulatory anchor mapping (NIST SP 800-107 (hash function security recommendations)), and a dry-run report from the sandbox environment. (4) Do not allow production-equivalent operations on an un-ratified corridor.

**Panel brief — targeted questions.**

- What is the difference between a staged and a ratified ``InclusionProof`` configuration?
- Which sovereign body ratifies corridor configurations?
- What evidence must the ratification dossier contain?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-04 — `ExclusionProof`: Sequence Anomaly

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `ExclusionProof`

**Scenario.** A ``ProofRetentionPolicy`` event is received from ``KoreChain.Validators`` that was not preceded by the expected ``ExclusionProof`` event from ``KoreChain``. The sequence is out of order.

**Candidate brief.** You are on watch when the out-of-sequence event arrives. ``KoreChain.Validators`` has accepted the ``ProofRetentionPolicy`` event. ``KoreChain`` has no corresponding ``ExclusionProof`` record.

**Regulatory context.** RFC 6962 (Certificate Transparency, Merkle tree patterns). Doctrinal pillar: *'Proof retention, rotation, and revocation.'*.

**Model defence path.** (1) Flag the ``ProofRetentionPolicy`` record as `sequence_anomaly=true`. (2) Open a Sentinel case with the anomaly evidence. (3) Investigate ``KoreChain`` logs for the missing ``ExclusionProof`` event. (4) If found, reconcile and close the case with a resolution record. (5) If not found, escalate to Sovereign Auditor; preserve both records.

**Panel brief — targeted questions.**

- Why must ``ExclusionProof`` precede ``ProofRetentionPolicy`` in the sovereign state machine?
- What regulatory obligation (RFC 6962 (Certificate Transparency, Merkle tree patterns)) requires you to flag the anomaly?
- What is the retention period for the anomaly evidence?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-05 — `ProofRetentionPolicy`: Re-attestation Gap

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `KoreChain.Validators` | **Concept.** `ProofRetentionPolicy`

**Scenario.** A Sovereign Auditor inspection reveals that the ``ProofRetentionPolicy`` rubric in ``KoreChain.Validators`` has not been re-attested for 26 months — two months past the 24-month renewal window.

**Candidate brief.** You are the operator responsible for the overdue re-attestation. The Sovereign Auditor has flagged the gap and is requesting immediate corrective action.

**Regulatory context.** ISO/IEC 27037 (digital evidence handling). Doctrinal pillar: *'Cross-ledger reconciliation with cryptographic witness.'*.

**Model defence path.** (1) Acknowledge the gap in writing to the Sovereign Auditor. (2) Initiate the full 24-month re-attestation process for ``ProofRetentionPolicy``. (3) Compile evidence of all operations on ``KoreChain.Validators`` during the gap period. (4) Submit a gap analysis report to the Board of Examiners. (5) Do not certify new ``ProofRetentionPolicy`` operations until re-attestation is signed off.

**Panel brief — targeted questions.**

- What are the Bond of Honour consequences of operating on an expired ``ProofRetentionPolicy`` re-attestation?
- Which regulatory anchor (ISO/IEC 27037 (digital evidence handling)) requires regular re-attestation?
- What is the minimum evidence required for a gap analysis report?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-06 — `ProofRevocation`: Evidence Chain Corruption

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `ProofRevocation`

**Scenario.** A ``ProofRevocation`` evidence chain in ``PostgreSQL (Fabric.Data)`` is found to have a hash mismatch at position 7 of an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.

**Candidate brief.** You are the evidence custodian. The hash mismatch was detected during nightly reconciliation. The affected records are from three days ago.

**Regulatory context.** ISO 20022 — asset tokenisation messaging. Doctrinal pillar: *'Audit-chain integrity under institutional review.'*.

**Model defence path.** (1) Isolate the affected records immediately; flag as `evidence_suspect=true`. (2) Open a Sentinel `CASE_ELEVATED` with the hash mismatch evidence. (3) Retrieve the canonical record from the KoreChain anchor via the proof service. (4) Replace the corrupted local record with the chain-recovered version after Sovereign Auditor sign-off. (5) Document the chain of custody for the replacement and anchor the corrective record.

**Panel brief — targeted questions.**

- How does the KoreChain anchor establish the canonical version of a corrupted record?
- What regulatory obligation (ISO 20022 — asset tokenisation messaging) applies to evidence chain integrity?
- Can an evidence chain with a known corruption gap satisfy a Board inspection?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-07 — `AnchorCompactor`: Regulatory Escalation

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `AnchorCompactor`

**Scenario.** A regulator requests a full audit trail of all ``AnchorCompactor`` operations on corridor `double-anchor-proofs` for the past 18 months. The request window is 72 hours.

**Candidate brief.** You are the compliance officer responsible for responding to the regulator. The ``KoreChain`` audit trail has 14,200 records covering the period.

**Regulatory context.** Basel Committee — cryptoasset prudential treatment. Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Model defence path.** (1) Confirm scope with the regulator: which ``AnchorCompactor`` operation types and which personas. (2) Extract the canonical audit trail from ``KoreChain`` using the evidence retrieval API. (3) Verify each record has a valid `anchor_tx_id` before including it in the response. (4) Package the response as a signed bundle with a custodian attestation. (5) Deliver within 72 hours; retain a copy for seven years.

**Panel brief — targeted questions.**

- Which API endpoint produces the canonical audit trail extract?
- What regulatory anchor (Basel Committee — cryptoasset prudential treatment) governs the regulator's request?
- What happens if some records in the audit trail have `anchor_pending=true`?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-08 — `ChainWitness`: Sovereign Intervention Request

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `KoreChain.Validators` | **Concept.** `ChainWitness`

**Scenario.** A ``ChainWitness`` operation in ``KoreChain.Validators`` has entered `state_code=5` (STUCK) due to a counterparty timeout. The operation cannot be automatically resolved.

**Candidate brief.** You are the operator. The stuck operation is blocking corridor settlement. A Sovereign Intervention request has been raised.

**Regulatory context.** NIST SP 800-107 (hash function security recommendations). Doctrinal pillar: *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.

**Model defence path.** (1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty correspondence, and evidence of the original operation. (2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). (3) Await quorum sign-off; do not act unilaterally. (4) Execute the intervention only after quorum and witness committee sign-off. (5) Anchor the intervention record on KoreChain; notify the regulator under NIST SP 800-107 (hash function security recommendations).

**Panel brief — targeted questions.**

- What is the minimum quorum for a Sovereign Intervention on ``ChainWitness``?
- What regulatory obligation (NIST SP 800-107 (hash function security recommendations)) applies to a sovereign intervention?
- What is the retention period for the intervention dossier?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-09 — `HashChainLedger`: Cross-Module Atomicity Failure

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `HashChainLedger`

**Scenario.** A cross-module operation requires ``HashChainLedger`` in ``PostgreSQL (Fabric.Data)`` and ``RootCommitSchedule`` in ``KoreChain`` to complete atomically. ``PostgreSQL (Fabric.Data)`` succeeds; ``KoreChain`` rejects with `reason=validation_gap`.

**Candidate brief.** You are the operator. The composite operation is now in a split state: one leg accepted, one leg rejected.

**Regulatory context.** RFC 6962 (Certificate Transparency, Merkle tree patterns). Doctrinal pillar: *'Merkle root construction and witness retention.'*.

**Model defence path.** (1) Flag the ``HashChainLedger`` record as `cross_module_anomaly=true`. (2) Open an incident dossier citing both records. (3) Do not release any downstream evidence from the accepted leg. (4) Investigate ``KoreChain`` rejection reason and resolve the validation gap. (5) If the gap cannot be resolved within the SLO, invoke the rollback path and anchor both the attempt record and the rollback record on KoreChain.

**Panel brief — targeted questions.**

- Why is the accepted leg of a split state not usable as sovereign evidence?
- What regulatory anchor (RFC 6962 (Certificate Transparency, Merkle tree patterns)) requires cross-module atomicity?
- How does the rollback path differ from the Sovereign Intervention path?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-10 — `RootCommitSchedule`: Quorum Dispute

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `RootCommitSchedule`

**Scenario.** The Double Anchor & Proofs track's witness committee cannot reach quorum: two of five witnesses are offline. A ``RootCommitSchedule`` operation awaiting witness attestation has been pending for 45 minutes.

**Candidate brief.** You are the senior operator on duty. The ``RootCommitSchedule`` operation cannot complete without witness committee attestation. The corridor SLO is 60 minutes.

**Regulatory context.** ISO/IEC 27037 (digital evidence handling). Doctrinal pillar: *'Inclusion/exclusion proof production and verification.'*.

**Model defence path.** (1) Notify the Sovereign Auditor of the quorum gap immediately. (2) Do not force the operation through without attestation. (3) Contact the offline witnesses through the emergency contact protocol. (4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. (5) Document the quorum gap, the notifications, and the suspension in the incident dossier; anchor on KoreChain; notify the regulator under ISO/IEC 27037 (digital evidence handling).

**Panel brief — targeted questions.**

- What is the minimum quorum size for the Double Anchor & Proofs witness committee?
- What regulatory obligation (ISO/IEC 27037 (digital evidence handling)) applies when a quorum gap suspends operations?
- What is the difference between a corridor suspension and a Sovereign Intervention?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---



## 5. Self-Study Cases (C-11 — C-20)

### C-11 — Self-Study: `DisputeResolutionPack` in `KoreChain.Validators`

**Scenario brief.** A `DisputeResolutionPack` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *ISO 20022 — asset tokenisation messaging*.  The applicable pillar is *'Proof retention, rotation, and revocation.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-12 — Self-Study: `ProofPortal` in `PostgreSQL (Fabric.Data)`

**Scenario brief.** A `ProofPortal` operation in `PostgreSQL (Fabric.Data)` enters an unexpected state.  The regulatory anchor is *Basel Committee — cryptoasset prudential treatment*.  The applicable pillar is *'Cross-ledger reconciliation with cryptographic witness.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-13 — Self-Study: `AuditBundleEnvelope` in `KoreChain`

**Scenario brief.** A `AuditBundleEnvelope` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *NIST SP 800-107 (hash function security recommendations)*.  The applicable pillar is *'Audit-chain integrity under institutional review.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-14 — Self-Study: `ForensicReplayKit` in `KoreChain.Validators`

**Scenario brief.** A `ForensicReplayKit` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *RFC 6962 (Certificate Transparency, Merkle tree patterns)*.  The applicable pillar is *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `WitnessLedger` in `PostgreSQL (Fabric.Data)`

**Scenario brief.** A `WitnessLedger` operation in `PostgreSQL (Fabric.Data)` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27037 (digital evidence handling)*.  The applicable pillar is *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-16 — Self-Study: `DoubleAnchorReceipt` in `KoreChain`

**Scenario brief.** A `DoubleAnchorReceipt` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *ISO 20022 — asset tokenisation messaging*.  The applicable pillar is *'Merkle root construction and witness retention.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-17 — Self-Study: `MerkleRoot` in `KoreChain.Validators`

**Scenario brief.** A `MerkleRoot` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *Basel Committee — cryptoasset prudential treatment*.  The applicable pillar is *'Inclusion/exclusion proof production and verification.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-18 — Self-Study: `InclusionProof` in `PostgreSQL (Fabric.Data)`

**Scenario brief.** A `InclusionProof` operation in `PostgreSQL (Fabric.Data)` enters an unexpected state.  The regulatory anchor is *NIST SP 800-107 (hash function security recommendations)*.  The applicable pillar is *'Proof retention, rotation, and revocation.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-19 — Self-Study: `ExclusionProof` in `KoreChain`

**Scenario brief.** A `ExclusionProof` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *RFC 6962 (Certificate Transparency, Merkle tree patterns)*.  The applicable pillar is *'Cross-ledger reconciliation with cryptographic witness.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-20 — Self-Study: `ProofRetentionPolicy` in `KoreChain.Validators`

**Scenario brief.** A `ProofRetentionPolicy` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27037 (digital evidence handling)*.  The applicable pillar is *'Audit-chain integrity under institutional review.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*



## 6. Assessment Rubric

| Criterion | Weight |
|---|---:|
| Doctrinal accuracy | 25% |
| Evidence discipline | 25% |
| Regulatory anchoring | 20% |
| Escalation procedure | 15% |
| Bond of Honour posture | 15% |

Viva sessions are 20–30 minutes per candidate.  Two panel members minimum.  Written notes are prohibited during the viva; the candidate speaks from sovereign understanding.

## 7. Closing Statement

The case scenarios in this casebook are not thought experiments — they are production-faithful representations of the situations Double Anchor & Proofs operators encounter. The candidate who defends them well is the candidate who has internalised the sovereign doctrine of the track, not merely studied for an examination.

*End of case defence scenarios.*
