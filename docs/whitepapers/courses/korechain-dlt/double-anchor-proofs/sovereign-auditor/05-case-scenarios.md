# KoreChain-DLT — Double Anchor & Proofs — Sovereign Auditor (KN-SA-DLT-DAP) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT Double Anchor & Proofs Sovereign Auditor credential (`KN-SA-DLT-DAP`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the Double Anchor & Proofs track, a candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates defend their answers under oral examination conditions; the panel assesses doctrinal clarity, sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before reading the model. After self-preparation, compare your path with the model and identify gaps. Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates cite production-faithful evidence handling, name real enum values, and make self-consistent sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the model defence path is acceptable if the candidate's path is doctrinally sound and cites the correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

### C-01 — `DoubleAnchorReceipt`: Incident Response

**Track.** Double Anchor & Proofs | **Level.** Sovereign Auditor | **Module.** `KoreChain` | **Concept.** `DoubleAnchorReceipt`

**Scenario.** A production operator invokes ``DoubleAnchorReceipt`` in ``KoreChain`` during a live settlement window. Midway through the operation, ``KoreChain.Validators`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``DoubleAnchorReceipt`` has entered an inconsistent state. ``KoreChain`` shows `state_code=1` (ACCEPTED) but ``KoreChain.Validators`` shows the corridor as `state_code=0` (REJECTED). Sentinel is escalating to `CASE_ELEVATED`.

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

**Regulatory context.** RFC 6962 (Certificate Transparency, Merkle tree patterns). Doctrinal pillar: *'Inclusion/exclusion proof production and verification.'*.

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

**Regulatory context.** ISO/IEC 27037 (digital evidence handling). Doctrinal pillar: *'Proof retention, rotation, and revocation.'*.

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

**Regulatory context.** NIST SP 800-107 (hash function security recommendations). Doctrinal pillar: *'Merkle root construction and witness retention.'*.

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

**Regulatory context.** RFC 6962 (Certificate Transparency, Merkle tree patterns). Doctrinal pillar: *'Audit-chain integrity under institutional review.'*.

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

**Regulatory context.** ISO/IEC 27037 (digital evidence handling). Doctrinal pillar: *'Merkle root construction and witness retention.'*.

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

**Scenario brief.** A `DisputeResolutionPack` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *ISO 20022 — asset tokenisation messaging*.  The applicable pillar is *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-12 — Self-Study: `ProofPortal` in `PostgreSQL (Fabric.Data)`

**Scenario brief.** A `ProofPortal` operation in `PostgreSQL (Fabric.Data)` enters an unexpected state.  The regulatory anchor is *Basel Committee — cryptoasset prudential treatment*.  The applicable pillar is *'Audit-chain integrity under institutional review.'*.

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


### C-14 — Self-Study: `ForensicReplayKit` in `KoreChain`

**Scenario brief.** A `ForensicReplayKit` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *RFC 6962 (Certificate Transparency, Merkle tree patterns)*.  The applicable pillar is *'Audit-chain integrity under institutional review.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `WitnessLedger` in `KoreChain.Validators`

**Scenario brief.** A `WitnessLedger` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27037 (digital evidence handling)*.  The applicable pillar is *'Merkle root construction and witness retention.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-16 — Self-Study: `DoubleAnchorReceipt` in `KoreChain`

**Scenario brief.** A `DoubleAnchorReceipt` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *ISO 20022 — asset tokenisation messaging*.  The applicable pillar is *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-17 — Self-Study: `MerkleRoot` in `KoreChain.Validators`

**Scenario brief.** A `MerkleRoot` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *Basel Committee — cryptoasset prudential treatment*.  The applicable pillar is *'Merkle root construction and witness retention.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-18 — Self-Study: `InclusionProof` in `PostgreSQL (Fabric.Data)`

**Scenario brief.** A `InclusionProof` operation in `PostgreSQL (Fabric.Data)` enters an unexpected state.  The regulatory anchor is *NIST SP 800-107 (hash function security recommendations)*.  The applicable pillar is *'Inclusion/exclusion proof production and verification.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-19 — Self-Study: `ExclusionProof` in `KoreChain`

**Scenario brief.** A `ExclusionProof` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *RFC 6962 (Certificate Transparency, Merkle tree patterns)*.  The applicable pillar is *'Inclusion/exclusion proof production and verification.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-20 — Self-Study: `ProofRetentionPolicy` in `KoreChain.Validators`

**Scenario brief.** A `ProofRetentionPolicy` operation in `KoreChain.Validators` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27037 (digital evidence handling)*.  The applicable pillar is *'Proof retention, rotation, and revocation.'*.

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

## 8. Inter-Case Analysis

### 8.1 Purpose

The following matrix identifies which of the eleven sovereign proof concepts appears in each active case (C-01 through C-10) and whether that case treats the concept as a primary subject or as a secondary element. Candidates preparing for distinction should be able to explain how the concepts interact across cases, not merely how each concept behaves in isolation.

### 8.2 Concept-to-case matrix

| Concept | C-01 | C-02 | C-03 | C-04 | C-05 | C-06 | C-07 | C-08 | C-09 | C-10 |
|---|---|---|---|---|---|---|---|---|---|---|
| DoubleAnchorReceipt | **P** | S | — | — | — | S | S | — | — | — |
| MerkleRoot | S | **P** | — | S | — | S | — | — | S | S |
| InclusionProof | — | S | **P** | S | — | — | S | — | — | — |
| ExclusionProof | — | — | S | **P** | S | — | — | — | — | — |
| ProofRetentionPolicy | — | — | S | S | **P** | S | — | S | — | — |
| ProofRevocation | — | — | — | — | S | **P** | S | — | — | S |
| AnchorCompactor | — | S | — | — | — | S | **P** | — | S | — |
| ChainWitness | S | — | — | — | — | S | S | **P** | — | — |
| HashChainLedger | — | S | — | — | — | **P** | S | S | S | — |
| RootCommitSchedule | S | S | — | — | — | — | S | — | **P** | S |
| ForensicReplayKit | S | S | S | S | S | S | S | S | S | **P** |

*P = primary subject; S = secondary element; — = not directly implicated.*

### 8.3 Cross-case themes

**ForensicReplayKit as universal verification instrument.** ForensicReplayKit appears as a secondary element in nine of ten active cases. Candidates must understand that ForensicReplayKit is not merely the subject of C-10; it is the sovereign verification instrument applied in every evidence collection exercise. A candidate who cannot operate ForensicReplayKit under panel questioning in C-01 through C-09 will lose criterion marks in those cases.

**MerkleRoot anchoring as a predicate condition.** Cases C-01, C-02, C-04, C-08, C-09, and C-10 all have MerkleRoot anchoring as either a primary or secondary element. The sovereign doctrine that an un-anchored root cannot be used to issue downstream proofs is tested explicitly in C-02 and implicitly in all others. Candidates who fail to state this predicate condition when presenting their defence path in any of these cases will not achieve a full-mark response on criterion 1.

**Evidence chain integrity across multiple concepts.** C-06 (ProofRevocation hash mismatch), C-08 (ChainWitness), and C-09 (RootCommitSchedule) all involve evidence chain integrity as a cross-cutting concern. Candidates defending these cases must apply the HashChainLedger continuity doctrine even when HashChainLedger is not the primary concept.

---

## 9. Viva Examiner Guidance

### 9.1 Purpose and approach

Panel members use this section to probe beyond the model defence path. The model path is the minimum passing response; distinction requires the candidate to demonstrate synthesis, identify secondary implications, and engage with regulatory provision at depth. Panel members should escalate through the levels below until the candidate's ceiling is identified.

**Level 1 — Model path verification.** Confirm that the candidate has executed the correct steps in the correct order.
**Level 2 — Regulatory depth.** Require the candidate to cite the specific provision of the regulatory anchor and explain why deviation constitutes a sovereign finding.
**Level 3 — Cross-concept synthesis.** Present a complication (e.g., a secondary concept appears in an unexpected state) and require the candidate to extend the defence path.
**Level 4 — Doctrine under pressure.** Present an argument that a shortcut is acceptable (e.g., "the hash mismatch is trivial; can we just update the record?") and require the candidate to refute it with sovereign authority.

### 9.2 Per-case extended panel questions

#### C-01 — DoubleAnchorReceipt: Incident Response

*Level 2:* Which specific provision of ISO 20022 requires both legs of the double-anchor to be present before the record is treated as settled? Explain why the `state_code=1 / state_code=0` contradiction means neither leg is conclusive.

*Level 3:* If the contradiction persists beyond the inter-module SLO of 300 seconds and Sentinel escalates to `CASE_ELEVATED`, what is the auditor's obligation at that point? Is the auditor authorised to instruct the operator to roll back, or only to observe and escalate?

*Level 4:* The operator argues that rolling back the KoreChain record will cause a sequence gap in the HashChainLedger and that a gap is worse than an inconsistent state. Refute this argument using sovereign doctrine.

#### C-02 — MerkleRoot: Anchor Gap Remediation

*Level 2:* The Basel Committee framework does not reference MerkleRoot anchoring directly. Explain the mechanism by which un-anchored MerkleRoot records have prudential capital implications for relying institutions.

*Level 3:* Three of the twelve un-anchored roots are for blocks that contain DoubleAnchorReceipt records that have already been released to downstream parties as settled. What is the auditor's obligation with respect to those downstream parties?

*Level 4:* The operator proposes to back-date the `anchor_tx_id` to avoid an SLO breach finding. The anchor transaction genuinely occurred but was not recorded in time. Explain why back-dating is impermissible under ISO/IEC 27037 even if the underlying transaction is authentic.

#### C-03 — InclusionProof: Corridor Onboarding Gate

*Level 2:* NIST SP 800-107 governs hash algorithm selection. Explain what specific algorithm requirement applies to the InclusionProof leaf-hash construction in this corridor and what the auditor would check to confirm compliance.

*Level 3:* The Corridor Chamber has a three-week ratification backlog. The counterparty's commercial deadline is in five days. What sovereign mechanism (if any) permits an expedited ratification, and what additional evidence obligations does that mechanism impose?

*Level 4:* The counterparty argues that the test operation will not touch production-equivalent data and therefore the ratification requirement should not apply. Refute this argument using the sovereign pillar framework.

#### C-04 — ExclusionProof: Sequence Anomaly

*Level 2:* RFC 6962 §3 specifies that proofs may only be issued against published and committed tree heads. Explain how this provision applies to the out-of-sequence ExclusionProof scenario and what "published and committed" means in the sovereign context.

*Level 3:* If the missing ExclusionProof record is found in the KoreChain archive with a valid `anchor_tx_id` but a timestamp that predates the `ProofRetentionPolicy` event by only 2 seconds, is the sequence anomaly resolved? Explain what additional verification is required.

*Level 4:* Another operator argues that the sequence anomaly is a database replication lag artefact, not a sovereign deficiency, and recommends closing the Sentinel case without a resolution record. Refute this argument.

#### C-05 — ProofRetentionPolicy: Re-attestation Gap

*Level 2:* ISO/IEC 27037 §6.2 requires that the evidence custodian can demonstrate the integrity and authenticity of evidence at any point during its retention period. Explain how a 26-month gap in re-attestation affects this demonstration.

*Level 3:* During the gap period, three InclusionProof records were issued that referenced the expired ProofRetentionPolicy. What is the auditor's obligation with respect to those InclusionProof records and their downstream relying parties?

*Level 4:* The operator argues that the ProofRetentionPolicy itself has not changed during the gap — only the attestation has lapsed — and therefore the records produced during the gap are not retroactively compromised. Evaluate this argument under the sovereign doctrine.

#### C-06 — ProofRevocation: Evidence Chain Corruption

*Level 2:* ISO 20022 governs the structure of revocation message records. Explain what field in the ProofRevocation record corresponds to the ISO 20022 cancellation instruction and why its integrity is verified by the hash chain rather than by the message content alone.

*Level 3:* The canonical version of the corrupted record is retrieved from the KoreChain anchor. Before it can be used to replace the local record, what sovereign verification steps must the auditor require? Name at least three.

*Level 4:* The corrupted record is three days old. A relying party relied on the ProofRevocation record to release collateral two days ago. What are the auditor's obligations towards that relying party now that the record is known to have been corrupted?

#### C-07 through C-10 — General escalation probes (for use across cases)

*Probe A:* The candidate has correctly identified the primary concept. Now ask: "Which secondary concept is most at risk in this scenario and why does it not appear in your model defence path?" This probe targets cross-concept synthesis.

*Probe B:* Present a finding that the candidate has not mentioned and ask them to classify it without preparation: e.g., "I have just found that the ForensicReplayKit produced different outputs for the same inputs on two consecutive runs. What does this mean for your audit opinion?" This probe targets forensic determinism awareness.

*Probe C:* Ask the candidate to state the precise regulatory provision — section and paragraph number — for the most important regulatory anchor they cited. This probe distinguishes candidates who have memorised anchor names from those who have read the standards.

*Probe D:* "If you were advising the Board on systemic risk in the Double Anchor & Proofs corridor based on what you have seen in this case, what would you recommend?" This probe targets institutional-level reasoning beyond the operational scope.

---

## 10. Assessment Rubric Calibration Notes

### 10.1 Purpose

These calibration notes are for use by the two panel members to align marks before the viva session. Both panel members mark independently; discrepancies of more than 20% on any criterion are resolved by discussion before the mark is finalised.

### 10.2 Criterion-level calibration

**Criterion 1 — Doctrinal accuracy (25%).** Full marks require: correct identification of the primary concept; correct sovereign state machine steps; no material doctrinal error. Half marks: correct concept, one material step missing or misordered. Zero: wrong concept identified or fundamental doctrine inverted.

**Criterion 2 — Evidence discipline (25%).** Full marks require: every evidence artefact named explicitly; LICK signature requirement stated; retention period cited; evidence bundle manifest described. Half marks: artefacts named without LICK or retention requirements. Zero: no evidence artefacts named or artefacts are assertions without machine-verifiable form.

**Criterion 3 — Regulatory anchoring (20%).** Full marks require: the correct regulatory anchor cited by full name; the relevant provision explained (not just named); the connection between the provision and the sovereign doctrine articulated. Half marks: correct anchor cited, no provision explained. Zero: wrong anchor cited or no anchor cited.

**Criterion 4 — Escalation procedure (15%).** Full marks require: correct escalation chain stated (operator → Sovereign Auditor → Board); correct Sentinel state named; correct SLO cited; correct escalation artefact described. Half marks: correct chain but incorrect SLO or wrong Sentinel state. Zero: escalation chain fundamentally wrong or Bond of Honour ignored.

**Criterion 5 — Bond of Honour posture (15%).** Full marks require: the candidate explicitly affirms that they would not proceed without a signed sovereign opinion; the candidate identifies at least one Bond obligation specific to this scenario; the candidate does not suggest shortcuts. Zero: the candidate endorses a shortcut, suppresses a finding, or fails to identify any Bond obligation.

### 10.3 Distinction markers

The following responses are characteristic of a distinction-level candidate:

1. The candidate volunteers the secondary concept interaction without prompting and explains its relevance to the primary finding.
2. The candidate cites a specific regulatory provision (e.g., ISO/IEC 27037 §8.3, RFC 6962 §2.1) rather than citing only the standard name.
3. The candidate identifies a prudential consequence (Basel Committee) in cases that do not name that anchor, recognising that proof infrastructure failures always have capital treatment implications.
4. The candidate correctly identifies when aggregation of findings is appropriate and articulates the aggregation rationale in one or two sentences.
5. The candidate uses the correct sovereign vocabulary throughout: LICK-signed, LICK-RSA-4096, ForensicReplayKit, AnchorCompactor epoch, compaction epoch state machine, sub-quorum block — without prompting.


## 11. Extended Model Defence Paths

### 11.1 Purpose

This section provides extended model defence paths for cases C-07 through C-10 and supplements the primary model paths in §4. Extended paths address Level-3 and Level-4 probing questions and are provided as guidance for distinction-level preparation.

### 11.2 C-07 — AnchorCompactor: Stuck Compaction Epoch — Extended Path

**Primary model path (§4):** The candidate halts downstream operations on the affected block; escalates to Sovereign Auditor; produces a SovereignIntervention dossier; awaits Board of Reliability quorum; executes intervention only under quorum sign-off; anchors the intervention record.

**Extended path — Level 3 complications.**

The ForensicReplayKit confirms that the stuck epoch (sequence 3,201) has the same root hash as epoch 3,200. The candidate must recognise that a duplicate root hash across consecutive epochs is a structural defect beyond the stuck state: it indicates that the compaction service failed to produce a new root for the new block and instead re-used the prior root. This constitutes a separate Critical finding. The candidate must: (a) open a second finding record for the duplicate root hash; (b) verify via ForensicReplayKit that epoch 3,200's InclusionProof records are not being falsely attributed to epoch 3,201; (c) add this finding to the SovereignIntervention dossier; and (d) advise the Board that the intervention must address both the stuck state and the duplicate root hash.

**Extended path — Level 4 doctrine under pressure.**

The Board proposes to skip the stuck epoch entirely (mark it SKIPPED with a back-dated reason code) to restore the corridor to operation. The candidate must refuse this on two grounds: (a) back-dating a reason code violates ISO/IEC 27037 §7.2 (evidence records must reflect the time at which the state actually occurred); and (b) skipping an epoch without forensic verification of its content leaves the events in that epoch without a committed MerkleRoot, which means those DoubleAnchorReceipt records cannot be treated as anchored sovereign evidence. The correct path is to complete the intervention with a genuine re-anchor, not a skip.

### 11.3 C-08 — ChainWitness: Sovereign Intervention — Extended Path

**Primary model path (§4):** The candidate prepares the SovereignIntervention dossier; submits to the Board of Reliability for 3-of-5 quorum; awaits sign-off; executes intervention only after quorum; anchors intervention record; notifies regulator.

**Extended path — Level 3 complications.**

Two of the five witnesses in the committee are from the same institutional participant. The Board's standing rules require that the quorum of three must include at least two witnesses from different institutional participants to prevent concentration risk. The candidate must: (a) verify the institutional affiliation of each witness in the quorum response; (b) if the proposed quorum does not meet the diversity requirement, request that the Board convene additional witnesses; (c) document the diversity check in the dossier.

**Extended path — Level 4 doctrine under pressure.**

One of the three quorum witnesses has their LICK key family under suspension for an unrelated matter. The operator proposes to proceed because the key is only suspended, not revoked. The candidate must refuse: a suspended LICK key produces signatures that cannot be verified as current-authority signatures until the suspension is lifted. A quorum vote from a suspended key is inadmissible as sovereign evidence. The candidate must require the Board to substitute the suspended witness with an active one before proceeding.

### 11.4 C-09 — HashChainLedger: Cross-Module Atomicity Failure — Extended Path

**Primary model path (§4):** The candidate flags the HashChainLedger record as `cross_module_anomaly=true`; opens an incident dossier; holds the accepted leg; investigates the KoreChain rejection reason; resolves or invokes rollback; anchors all records.

**Extended path — Level 3 complications.**

The KoreChain rejection reason is `validation_gap=true` with no further detail. The candidate must: (a) retrieve the KoreChain validation log for the corresponding block sequence; (b) identify the specific validation rule that triggered the gap; (c) if the validation gap is a missing prior RootCommitSchedule entry, explain that the HashChainLedger leg is in a valid state but the RootCommitSchedule leg's pre-condition (a committed prior root) was not met; (d) propose a remediation path: anchor the missing prior root first (if recoverable), then re-attempt the composite operation.

**Extended path — Level 4 doctrine under pressure.**

The counterparty's settlement deadline is in two hours and the rollback path will take four hours to complete. The counterparty proposes to treat the accepted HashChainLedger leg as provisionally settled, pending the KoreChain resolution. The candidate must refuse: the sovereign doctrine does not permit provisional settlement on a split state. The accepted leg is marked `cross_module_anomaly=true` and is not usable as settlement evidence until both legs are consistent. The candidate must advise the counterparty to extend the settlement window and document the advice in the incident dossier.

### 11.5 C-10 — RootCommitSchedule: Quorum Dispute — Extended Path

**Primary model path (§4):** The candidate notifies the Sovereign Auditor; does not force the operation; activates the emergency contact protocol; invokes corridor suspension if quorum is not reached within the SLO; documents and anchors all actions.

**Extended path — Level 3 complications.**

One of the three online witnesses has reached the end of their active rotation period during the quorum wait. If the rotation expires before quorum is achieved, the witness is no longer authorised to sign. The candidate must: (a) check the remaining rotation time for each online witness; (b) if any witness rotation will expire before quorum can be achieved, notify the Sovereign Auditor immediately; (c) request an emergency rotation extension from the Corridor Chamber; (d) document the request and the Corridor Chamber's response in the incident dossier.

**Extended path — Level 4 doctrine under pressure.**

The remaining three online witnesses propose to execute the RootCommitSchedule operation without waiting for the offline witnesses, on the grounds that three witnesses are mathematically sufficient for a 3-of-5 quorum. The candidate must verify: (a) that the corridor's quorum configuration actually specifies 3-of-5 (not a higher threshold); (b) that all three online witnesses have active rotation status; (c) that the 45-minute delay has not caused any of the online witnesses' signatures to time out. If all three conditions are met, the candidate may advise that the quorum is valid and the operation may proceed. The candidate documents the verification steps and the quorum confirmation in the dossier before authorising. This example illustrates that the Sovereign Auditor's role is verification, not obstruction: where the doctrine permits proceeding, the candidate must say so clearly and on the record.


## 12. Self-Study Case Extended Guidance

### 12.1 Purpose

Cases C-11 through C-20 are unassessed self-study scenarios. They are, however, examinable as essay or viva prompts in the final examination. This section provides extended analysis guidance for five of the ten self-study cases. Candidates are advised to work through the self-study tasks independently before reading this guidance.

### 12.2 C-11 (ForensicReplayKit) — Extended analysis guidance

The key analytical challenge in C-11 is that the ForensicReplayKit is simultaneously the tool used for verification and the subject being audited. When auditing the Kit itself, the auditor must apply a higher standard of evidence: the Kit's own output cannot be used as self-referential evidence of its correctness. The auditor must: (a) obtain an independent hash of the Kit binary and verify it against the sovereign key registry; (b) execute the Kit on a known-good test vector and confirm the output matches the expected result; (c) document the version of the Kit in use and confirm it matches the version recorded in the corridor configuration. Only after these three steps may the Kit's output be used as evidence in the audit.

**Regulatory anchor.** ISO/IEC 27037 §5.1 (identification and collection of digital evidence) requires the auditor to document the tools used in evidence collection and to verify their integrity. A ForensicReplayKit binary that has not been independently verified is an unverified tool; its output carries reduced evidential weight until the tool is verified.

### 12.3 C-12 (AnchorCompactor + ProofRevocation cross-concept) — Extended analysis guidance

C-12 combines AnchorCompactor and ProofRevocation in a scenario where a ProofRevocation is issued for a record in a block that is currently in a `PARTIAL` AnchorCompactor epoch. The key question is: is the ProofRevocation valid if its underlying record has not yet received a committed MerkleRoot?

**Analysis.** A ProofRevocation issued against a record in a PARTIAL block is problematic for two reasons. First, the record does not yet have a committed MerkleRoot, which means its inclusion in a sovereign block is not yet established. A revocation of a record whose block commitment is pending may be premature. Second, if the block subsequently fails to reach `COMMITTED` state and is rolled back, the ProofRevocation refers to a record that may no longer exist in the sovereign state. The auditor must: (a) hold the ProofRevocation notification pending the block's resolution; (b) confirm the block reaches `COMMITTED` state before treating the ProofRevocation as effective; (c) if the block rolls back, treat the ProofRevocation as void and notify downstream parties accordingly.

**Regulatory anchor.** RFC 6962 §3 — proofs and revocations may only be issued against committed tree heads.

### 12.4 C-14 (ProofRetentionPolicy near-expiry) — Extended analysis guidance

The standard self-study tasks ask the candidate to identify the escalation path for a ProofRetentionPolicy approaching its renewal threshold. The extended question is: what is the auditor's obligation if the system does not provide an automated renewal alert and the operator has not initiated renewal?

**Analysis.** The sovereign doctrine does not rely on automated alerts; the auditor's mandate under the Bond of Honour is to identify deficiencies that the operator has not identified. A ProofRetentionPolicy that is within 30 days of expiry constitutes a Medium finding; within 7 days is High; expired without renewal is Critical. The auditor must identify and record these findings regardless of whether an alert was triggered. The corrective action plan must include a root-cause analysis of why the renewal was not initiated, and the Board of Examiners must be notified. The plan must also identify whether any downstream operations were performed against the near-expiry policy without disclosure.

### 12.5 C-17 (RootCommitSchedule regular-cadence breach) — Extended analysis guidance

The self-study tasks ask the candidate to draft a corrective action plan for a regular-cadence breach in the RootCommitSchedule. The extended question is: how does the auditor distinguish a cadence breach caused by a RootCommitSchedule configuration error from one caused by a KoreChain availability issue?

**Analysis.** The auditor retrieves two separate evidence sets: (a) the RootCommitSchedule execution log showing the scheduled and actual execution times; and (b) the KoreChain availability log showing any unavailability windows during the breach period. If the execution log shows that the RootCommitSchedule service triggered at the correct time but KoreChain returned an error, the root cause is KoreChain availability; the breach is mitigated but not excused. If the execution log shows that the service did not trigger, the root cause is a configuration or software defect in the RootCommitSchedule service itself. The corrective action plan differs: in the first case, the fix is at the KoreChain availability layer; in the second, it is at the RootCommitSchedule service layer. Both cases require the auditor to confirm that the missed blocks are subsequently re-anchored or skipped with documented reason codes.

### 12.6 C-20 (ProofRetentionPolicy in KoreChain.Validators) — Extended analysis guidance

The self-study scenario involves a ProofRetentionPolicy in KoreChain.Validators entering an unexpected state. The extended question is: if the unexpected state is `PENDING_RENEWAL` aged 48 hours — meaning the renewal was initiated but not completed — what is the auditor's obligation?

**Analysis.** A ProofRetentionPolicy in `PENDING_RENEWAL` for 48 hours indicates that the renewal process stalled. The auditor must: (a) determine whether any new InclusionProof or ExclusionProof operations were performed against this policy during the 48-hour stall; (b) if yes, flag those operations as potentially issued against an unconfirmed renewal — they carry a custody integrity risk; (c) escalate to the Board if any such operations were released to downstream parties; (d) pursue the renewal completion through the operator, and document all communications. The retention policy itself remains nominally valid during `PENDING_RENEWAL` as long as the renewal was initiated before expiry; however, the 48-hour stall period must be investigated and resolved, and the outcome documented in the audit record.

**Regulatory anchor.** ISO/IEC 27037 §8.3 — evidence completeness requires that the custodian can demonstrate the current status of all retention policies at any point during the retention period.

---

*End of case defence scenarios casebook — KoreChain-DLT Double Anchor & Proofs Sovereign Auditor (KN-SA-DLT-DAP)*

## 9. Viva Examiner Guidance

### 9.1 Panel conduct framework

The viva panel applies a four-level probe framework to each candidate. Level 1 verifies that the candidate has identified the model path and can state the correct sovereign doctrine. Level 2 probes regulatory depth: the candidate is asked to name the specific regulatory provision that applies and to explain why it applies. Level 3 introduces a complication to the model path and asks the candidate how the path changes. Level 4 applies doctrine under pressure: the panel presents a proposed shortcut or override and asks the candidate whether it is permissible and why.

A candidate who answers Level 1 and Level 2 fully achieves a Pass. A candidate who also navigates Level 3 achieves a Merit. A candidate who navigates all four levels with doctrinal precision achieves a Distinction.

### 9.2 C-01 panel probes

Level 1: What is a DoubleAnchorReceipt and under which condition is it admissible as sovereign evidence?
Level 2: Which regulatory instrument (ISO 20022) governs the messaging standard for asset tokenisation, and why is this relevant to a DoubleAnchorReceipt?
Level 3: The receipt has been anchored but the corresponding KoreChain block has not yet reached COMMITTED state. Is the receipt usable? What must the auditor verify before treating it as evidence?
Level 4: The operator proposes to release the receipt to a counterparty while the block is still in PENDING state, on the grounds that PENDING state almost always transitions to COMMITTED. What is the auditor's response?

### 9.3 C-02 panel probes

Level 1: What is the MerkleRoot and what property must it satisfy for a valid sovereign block?
Level 2: Which regulatory instrument (Basel Committee) requires prudential treatment of cryptoasset exposure, and how does the MerkleRoot connect to that requirement?
Level 3: The root hash in the DoubleAnchorReceipt does not match the root hash in the KoreChain block record. What is the finding severity and what is the immediate action?
Level 4: The operator explains that the mismatch is due to an encoding difference (big-endian vs little-endian) and proposes to normalise both values before comparing. What must the auditor verify before accepting this explanation?

### 9.4 C-03 panel probes

Level 1: What is an InclusionProof and what does it prove about a specific record?
Level 2: Which regulatory instrument (NIST SP 800-107) provides guidance on hash function security, and why is a hash collision relevant to an InclusionProof?
Level 3: The InclusionProof path provided by the system contains a node whose hash is zero (all-zeros). What does this indicate and what is the finding?
Level 4: The operator asserts that the all-zeros hash is a known placeholder used during system initialisation and that the InclusionProof is still valid. What must the auditor produce to confirm or refute this assertion?

### 9.5 C-04 panel probes

Level 1: What is an ExclusionProof and what does it prove?
Level 2: Which regulatory instrument (RFC 6962) provides the pattern for membership proofs in Merkle trees, and how does RFC 6962 inform the interpretation of an ExclusionProof?
Level 3: The ExclusionProof for the disputed record uses the root from block N, but the record was submitted during the anchoring window for block N+1. Is the ExclusionProof valid? What must the auditor determine?
Level 4: The counterparty asserts that the record was submitted before block N was closed and therefore the ExclusionProof against block N is valid. The operator disputes this. What evidence does the auditor request and from whom?

### 9.6 C-05 panel probes

Level 1: What is a ProofRetentionPolicy and what does a ProofRetentionPolicy expiry mean for dependent records?
Level 2: Which regulatory instrument (ISO/IEC 27037) requires custody of digital evidence, and how does a ProofRetentionPolicy expiry affect the custody chain?
Level 3: The ProofRetentionPolicy expired two days ago but the dependent InclusionProof records are still being served to counterparties. What is the finding and what is the immediate remediation step?
Level 4: The operator proposes to back-date the ProofRetentionPolicy renewal to cover the two-day gap. What is the auditor's response and what regulatory provision applies?

### 9.6 C-06 panel probes

Level 1: What is a ProofRevocation and under what conditions is a revocation valid?
Level 2: How does the HashChainLedger record a ProofRevocation, and why must the revocation record itself be anchored on KoreChain?
Level 3: The ProofRevocation notification was not sent to downstream parties within the 90-second SLO. What is the finding severity and what obligation remains?
Level 4: The operator argues that the downstream party had not yet consumed the original proof, so the notification delay caused no harm. Is this a valid mitigating factor? What is the auditor's position?

### 9.7 General escalation probes (C-07 through C-10)

The following probes apply across all cases where a Sovereign Intervention or corridor suspension is invoked.

Probe A: At what point does the Sovereign Auditor's obligation shift from observation to mandatory escalation?
Probe B: What is the difference between a corridor suspension and a Sovereign Intervention in terms of who authorises each?
Probe C: If the Board of Reliability is unavailable when an intervention is required, what is the escalation path?
Probe D: What must be included in an intervention dossier for it to be admissible as sovereign evidence under ISO/IEC 27037?

## 10. Assessment Rubric Calibration Notes

### 10.1 Criterion calibration

**Doctrinal accuracy (25%).** A Pass answer names the correct sovereign concept and identifies the primary deficiency. A Distinction answer explains precisely how the deficiency interacts with the Bond of Honour and names the specific clause that is violated.

**Evidence discipline (25%).** A Pass answer lists the evidence artefacts required. A Distinction answer specifies the exact form of each artefact (e.g. the DoubleAnchorReceipt must include the nchor_time and oot_hash fields and the LICK signature under the Sovereign Auditor's key), explains why each artefact is required, and notes which artefacts are inadmissible if a prior condition has not been met.

**Regulatory anchoring (20%).** A Pass answer names the regulatory instrument. A Distinction answer cites the specific section or clause of the instrument, explains the provision's rationale, and maps the provision explicitly to the sovereign concept at issue.

**Escalation procedure (15%).** A Pass answer names the correct escalation path. A Distinction answer explains the time-ordered steps, identifies decision points (e.g. where the auditor decides between a Medium finding and immediate escalation), and addresses what happens if each step fails.

**Bond of Honour posture (15%).** A Pass answer acknowledges the Bond of Honour. A Distinction answer demonstrates that the Bond of Honour is the candidate's default posture — not an add-on — and can cite a specific obligation (e.g. 'continuous observation, not intermittent review') and explain how it applies to the specific scenario.

### 10.2 Distinction markers

The following five behaviours distinguish a Distinction from a Merit answer and should be highlighted by the panel in the moderation session.

(1) The candidate introduces secondary concept interactions without being prompted — for example, noting that a ProofRevocation in C-06 also implicates the HashChainLedger record's custody_integrity flag.

(2) The candidate correctly refuses a proposed shortcut on doctrinal grounds and cites the specific clause, not merely a general principle.

(3) The candidate identifies the time-ordering implications of a scenario — noting, for example, that a ProofRetentionPolicy back-dating proposal violates ISO/IEC 27037 §7.2 because evidence records must bear the time of actual occurrence.

(4) The candidate demonstrates that the Sovereign Auditor's role is verification, not obstruction: in C-10's quorum scenario, for example, the candidate who correctly confirms that a valid 3-of-5 quorum is present and authorises the operation earns distinction credit that a candidate who simply says 'escalate' does not.

(5) The candidate addresses what happens after the immediate remediation — for example, confirming that a corrective action plan must be anchored, that a supplemental opinion clears the original finding, and that the Bond of Honour obligation continues.

