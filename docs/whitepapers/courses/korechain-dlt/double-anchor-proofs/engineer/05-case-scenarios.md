# KoreChain-DLT — Double Anchor & Proofs — Engineer (KN-E-DLT-DAP) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT Double Anchor & Proofs Engineer credential (`KN-E-DLT-DAP`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `DoubleAnchorReceipt`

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `KoreChain.Validators` | **Concept.** `MerkleRoot`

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `InclusionProof`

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `ExclusionProof`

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `KoreChain.Validators` | **Concept.** `ProofRetentionPolicy`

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `ProofRevocation`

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `AnchorCompactor`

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `KoreChain.Validators` | **Concept.** `ChainWitness`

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `HashChainLedger`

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

**Track.** Double Anchor & Proofs | **Level.** Engineer | **Module.** `KoreChain` | **Concept.** `RootCommitSchedule`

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


### C-14 — Self-Study: `ForensicReplayKit` in `KoreChain.Validators`

**Scenario brief.** A `ForensicReplayKit` operation in `KoreChain` enters an unexpected state.  The regulatory anchor is *RFC 6962 (Certificate Transparency, Merkle tree patterns)*.  The applicable pillar is *'Audit-chain integrity under institutional review.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `WitnessLedger` in `PostgreSQL (Fabric.Data)`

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



## 6. Additional Engineer Case Scenarios

### Case 6.1 — The Orphaned Anchor

**Situation.** An engineer observes that a KoreChain anchor transaction for a `DoubleAnchorReceipt` record has been confirmed on-chain, but the corresponding PostgreSQL row has `anchor_pending=true` and no `anchor_tx_id` populated. Investigation reveals a network partition between the anchor submission service and the database during confirmation receipt processing.

**Candidate tasks.**
1. Classify this state (STUCK, FROZEN, or another).
2. Describe the exact SQL and API steps to reconcile the discrepancy.
3. Identify the regulatory anchor breached by the discrepancy's existence beyond SLO.
4. State the Honour obligation of the engineer who discovered the discrepancy.
5. Draft the Sentinel case narrative for this incident.

**Model resolution.** The record is STUCK (state_code=5). The engineer queries the KoreChain anchor log to retrieve the confirmed `anchor_tx_id`, then issues a `PATCH /v1/double-anchor-proofs/korechain/anchor/{record_id}` with the confirmed transaction ID and operator persona. The record transitions to ANCHORED. ISO/IEC 27037 is breached if the discrepancy persists beyond the anchor SLO. The Honour obligation is immediate disclosure to the Sovereign Auditor and documentation of the network partition event. The Sentinel case must reference both the network event and the reconciliation action.

---

### Case 6.2 — Rate-Limited Proof Portal During Live Dispute

**Situation.** A corporate counterparty has raised a formal dispute claiming that a tokenised bond transfer was not reflected in the KoreChain anchor set for the settlement date. The engineer is assembling a `DisputeResolutionPack` but the `ProofPortal` is returning HTTP 429 (rate-limited) on repeated `InclusionProof` requests. The dispute deadline is 6 hours away.

**Candidate tasks.**
1. What immediate escalation is required?
2. Can the engineer use a cached copy of the inclusion proof?
3. What must be documented if the deadline is missed due to the rate limit?
4. What long-term architectural recommendation should the engineer raise?

**Model resolution.** Immediate escalation: the engineer contacts the Track Architect to request a rate-limit waiver and the Operations team to increase `ProofPortal` throughput. A cached copy of the inclusion proof may be used if: (1) it is within 24 hours of its original generation, (2) it is LICK-signed and the signature is verifiable, and (3) the Sovereign Auditor countersigns its use in the dispute pack. If the deadline is missed, the engineer documents: the rate-limit events (timestamps, request IDs), the waiver request and response, and the counterparty notification of the extended timeline. Architectural recommendation: a dedicated high-throughput proof generation lane for active disputes, with a separate rate-limit profile from standard portal traffic.

---

### Case 6.3 — MerkleRoot Mismatch at Board Inspection

**Situation.** During a Board inspection, a board member requests the `MerkleRoot` for settlement batch `batch:2025-10-01:T0001`. The engineer retrieves the value from `KoreChain.Validators`. The board member produces an independently retained copy of the root from the external anchor ledger. The two values differ by three bits.

**Candidate tasks.**
1. What is the doctrinal classification of this discrepancy?
2. What actions must the engineer take in the first 30 minutes?
3. Who has authority to declare the discrepancy resolved?
4. What regulatory standards are potentially implicated?

**Model resolution.** A root mismatch is a structural integrity failure — the highest severity category short of a sovereign breach. In the first 30 minutes: (1) suspend all new root commits for the affected corridor, (2) open a `CASE_ELEVATED` with the mismatch details, (3) notify the Sovereign Auditor and Board Chair, (4) begin a full leaf re-computation from the original `PostgreSQL (Fabric.Data)` records. Only the Board of Examiners, after review by the Sovereign Auditor, has authority to declare the discrepancy resolved. Regulatory standards implicated: RFC 6962 (Merkle tree integrity), ISO/IEC 27037 (digital evidence handling), ISO 20022 (asset tokenisation messaging integrity).

---

### Case 6.4 — Proof Revocation Cascade

**Situation.** A Sovereign Auditor determines that `InclusionProof` record `proof:2025-09-15:0042` was generated from a leaf set that contained a corrupt record. The corrupt record was itself an input to three subsequent `MerkleRoot` commits. All three roots have been anchored and distributed to counterparties.

**Candidate tasks.**
1. How many `ProofRevocation` records must be issued?
2. What is the timeline for consumer notification?
3. How does the `HashChainLedger` record the revocation?
4. What is the engineer's Honour obligation with respect to the counterparties?

**Model resolution.** At minimum four revocation records: one for the original corrupt `InclusionProof`, and one for each of the three downstream roots that incorporated the corrupt leaf. In practice, every `InclusionProof` and `ExclusionProof` issued against those three roots must also be revoked. Consumer notification timeline: 4 hours from the revocation being anchored on KoreChain. The `HashChainLedger` records each revocation as a new entry: `SHA-256(prev_entry_hash || revocation_record_hash || timestamp)`. The engineer's Honour obligation: proactive, transparent notification of counterparties; no suppression of the scope of the revocation; personal accountability for ensuring that no counterparty relies on the revoked proofs beyond the notification deadline.

---

### Case 6.5 — Concurrent Anchor Queue Exhaustion

**Situation.** A burst of settlement operations has resulted in 4,200 records in `anchor_pending=true` state. The anchor queue is processing at 40 records per minute. The current anchor SLO is 90 seconds (1.5 minutes). At the current processing rate, the oldest records will have been pending for over 100 minutes before they are anchored.

**Candidate tasks.**
1. Calculate the SLO breach point (number of records already in breach if SLO is 90 seconds).
2. What immediate actions should the engineer take?
3. What does the Honour framework require with respect to the Board?
4. Draft a brief incident narrative.

**Model resolution.** All 4,200 records are already in breach if more than 60 records per 90-second window are pending: at 40/min the queue clears at ~105 minutes, meaning records queued more than 1.5 minutes ago are already in breach. Immediate actions: (1) trigger the emergency anchor flush via `POST /v1/double-anchor-proofs/korechain/anchor/flush` with operator reference, (2) open `CASE_ELEVATED` for the queue exhaustion event, (3) request horizontal scaling from the Operations team for the anchor submission service, (4) notify the Sovereign Auditor. Honour framework: the engineer must notify the Board within 24 hours that the SLO was breached, state the cause, state the remediation, and confirm no evidence records have been permanently lost. Incident narrative: "At [timestamp], the anchor queue depth reached 4,200 records due to a settlement burst. Emergency flush was initiated at [timestamp+T]. All records anchored by [timestamp+T+N]. Root cause: insufficient anchor submission service scaling for peak settlement loads. Remediation: horizontal scaling applied; capacity review scheduled."

## 7. Assessment Rubric

| Criterion | Weight |
|---|---:|
| Doctrinal accuracy | 25% |
| Evidence discipline | 25% |
| Regulatory anchoring | 20% |
| Escalation procedure | 15% |
| Bond of Honour posture | 15% |

Viva sessions are 20–30 minutes per candidate.  Two panel members minimum.  Written notes are prohibited during the viva; the candidate speaks from sovereign understanding.

### 7.1 Distinction signals

A candidate achieves distinction in the case defence by:

1. Citing specific regulatory anchor provisions (not just the standard name) when identifying breaches.
2. Producing a self-consistent timeline of actions with realistic durations.
3. Naming specific API endpoints and HTTP response codes in remediation steps.
4. Articulating the Honour obligation in the candidate's own words — not reciting the compact verbatim.
5. Identifying upstream or downstream effects that the scenario description does not explicitly mention.

### 7.2 Common fail signals

| Fail Signal | Correct Approach |
|---|---|
| Treating `anchor_pending=true` as a recoverable warning | It is an SLO breach requiring active escalation |
| Proposing to skip `ChainWitness` co-signing to meet a deadline | SLO pressure does not suspend Honour obligations |
| Failing to open a Sentinel case | Every integrity event requires a Sentinel case |
| Stating "the system will resolve itself" | Sovereign evidence never self-resolves; it requires operator attestation |
| Confusing the engineer's role with the auditor's role | Engineers escalate; auditors adjudicate |


## 9. Supplementary Case Scenarios

### Case 9.1 — Stale External Anchor Reference

**Situation.** At 09:00 UTC, the `RootCommitSchedule` ran successfully and committed a root to KoreChain with `anchor_tx_id=kc-tx-7a9d1`. The external anchor submission to the sovereign external ledger was initiated but the external ledger returned HTTP 503 (service unavailable) after a 120-second wait. The `ExternalAnchorSubmitter` service marked the external anchor as `PENDING_RETRY` and queued a retry for 09:15 UTC.

At 09:15 UTC, the retry also failed. The External Anchors operator observes that the external ledger has been unavailable for 30 minutes. The `DisputeResolutionPack` for a pending counterparty dispute references the root committed at 09:00 UTC.

**Candidate tasks.**
1. Identify the sovereign status of the root committed at 09:00 UTC.
2. Describe the impact on the `DisputeResolutionPack` that references this root.
3. State the Sentinel case that must be opened and its severity.
4. Identify the applicable regulatory anchors and their requirements for this situation.
5. Write a Bond of Honour statement for the external anchor failure.

**Model resolution.**

The root committed at 09:00 UTC is internally anchored on KoreChain (verified by `anchor_tx_id=kc-tx-7a9d1`) but is not externally confirmed. Its sovereign status is **internally sovereign, externally pending**. It is not yet fully sovereign for the purposes of a `DisputeResolutionPack`.

The `DisputeResolutionPack` that references this root must be flagged as **provisional**. The pack may be submitted to the Honour Tribunal as provisional evidence, but the pack notes must state that external confirmation is pending. The Honour Tribunal may accept provisional packs at its discretion; the operator must not represent the pack as fully sovereign.

A `CASE_ELEVATED` must be opened in Sentinel: trigger event `EXTERNAL_ANCHOR_FAILURE`; affected root: `kc-tx-7a9d1`; corridor: `corridor:prod:double-anchor-proofs`. The 60-minute escalation obligation applies from the time the first retry failed.

Regulatory anchors: RFC 6962 (Certificate Transparency — the external anchor confirms the root's publication proof); NIST SP 800-107 (hash commitment persistence); ISO/IEC 27037 (evidence integrity for dispute resolution).

*Bond of Honour statement.* I, [operator persona ref], attest that the external anchor for root `kc-tx-7a9d1` failed at 09:15 UTC and that the root is currently externally unconfirmed. I accept personal responsibility for opening the Sentinel case, flagging the provisional `DisputeResolutionPack`, and pursuing external anchor confirmation before the next compaction cycle. I will not represent the pack as fully sovereign until external confirmation is received and recorded.

---

### Case 9.2 — ChainWitness Quorum Gap

**Situation.** The `RootCommitSchedule` ran at 10:00 UTC and committed root `kc-root-b81f2`. The `ChainWitness` co-signing process requires a quorum of 7 validator nodes. At 10:55 UTC, only 5 of 7 expected co-signatures have been received. The `KoreChain.Validators` subsystem logs show that two validator nodes (`vn-prod-11`, `vn-prod-14`) are offline.

The corridor's SLO for `ChainWitness` completion is 60 minutes from root commit. The SLO deadline is 11:00 UTC. At 10:58 UTC, the `ProofPortal` begins returning inclusion proofs for records in this batch.

**Candidate tasks.**
1. State whether inclusion proofs issued at 10:58 UTC are sovereign.
2. Identify the SLO breach and the responsible subsystem.
3. Describe the remediation steps the Engineer must execute.
4. State the Sentinel escalation path for the two offline validator nodes.

**Model resolution.**

Inclusion proofs issued at 10:58 UTC reference a root with an incomplete `ChainWitness` quorum. They are **not fully sovereign**: the root is internally committed but not yet co-signed by the required quorum. The `ProofPortal` should be instructed to append a co-signing pending notice to all proofs issued against this root until the quorum is complete.

The `ChainWitness` SLO is 60 minutes from root commit (deadline: 11:00 UTC). The SLO is breached at 11:00 UTC if quorum is not achieved. The responsible subsystem is `KoreChain.Validators`. The Engineer's responsibility is to escalate to the Validator Operations corridor, not to attempt to restart validator nodes.

Remediation steps:
1. At 10:58 UTC — confirm with `ProofPortal` that it is appending co-signing pending notices to proofs for root `kc-root-b81f2`.
2. At 10:59 UTC — open `CASE_ELEVATED` in Sentinel: trigger `CHAINWITNESS_QUORUM_GAP`; affected root: `kc-root-b81f2`; offline nodes: `vn-prod-11`, `vn-prod-14`.
3. Escalate to the Validator Operations corridor with the offline node references.
4. At 11:01 UTC (SLO breach confirmed) — escalate Sentinel case to `CASE_ESCALATED` if quorum not yet achieved.

The offline validator nodes are the Validator Operations corridor's responsibility. The DAP Engineer does not manage node operations; their role is to escalate promptly and ensure the Sentinel record is accurate.

---

### Case 9.3 — Batch Size Anomaly

**Situation.** The `AnchorCompactor` batch at 13:00 UTC processed 2,100 records. The configured maximum leaf count for the Merkle tree is 2,048. The compactor log shows: `WARNING: leaf_count=2100 exceeds max_leaves=2048; batch truncated at 2048; 52 records left pending`.

The 52 pending records have `anchor_pending=true` and will be included in the next batch at 13:15 UTC. However, a compliance officer is reviewing the 13:00 UTC batch and asks for a `DisputeResolutionPack` for a specific record with `korechain_id=kc-id-z901`. After checking the batch manifest, the Engineer determines that `kc-id-z901` is one of the 52 pending records.

**Candidate tasks.**
1. Explain why the `DisputeResolutionPack` for `kc-id-z901` cannot be assembled at 13:00 UTC.
2. Describe the communication the Engineer must provide to the compliance officer.
3. State the expected time at which the pack can be assembled.
4. Identify any Honour obligations that arise from this situation.

**Model resolution.**

The `DisputeResolutionPack` for `kc-id-z901` cannot be assembled at 13:00 UTC because `kc-id-z901` has not yet been included in an anchored batch. It is not present in any `MerkleRoot` that has been committed to KoreChain. Without a committed root and a corresponding `InclusionProof`, the pack cannot be assembled.

The Engineer must communicate to the compliance officer: (1) `kc-id-z901` was not included in the 13:00 UTC batch due to the batch size limit; (2) it will be included in the 13:15 UTC batch, with anchor confirmation approximately 90 seconds after compaction (by 13:16:30 UTC); (3) the `DisputeResolutionPack` will be available no earlier than 13:17 UTC.

The pack can be assembled at approximately 13:17 UTC, subject to the `ChainWitness` co-signing SLO (60 minutes). If the compliance officer requires the pack before co-signing is complete, the pack will be provisional.

Honour obligations: the Engineer must not inform the compliance officer that the pack is available at 13:00 UTC. Providing inaccurate evidence status to a compliance officer is a Severe Honour breach. The correct communication is transparent acknowledgement of the pending status and the expected timeline.


## 11. Case Scenario Quick Reference

| Case | Trigger | Key Concept | Regulatory Anchor |
|---|---|---|---|
| 1.1 | `anchor_pending=true` SLO breach | Anchor queue management | ISO 20022 |
| 1.2 | `MerkleRoot` mismatch | Root integrity verification | RFC 6962 |
| 2.1 | `ProofRevocation` cascade | Revocation propagation | MiCAR Art. 70 |
| 2.2 | Concurrent anchor queue exhaustion | Batch truncation at `max_leaves` | FATF Rec 16 |
| 3.1 | `HashChainLedger` broken link | Integrity chain repair | NIST SP 800-107 |
| 3.2 | External anchor failure | External confirmation SLO | RFC 6962 |
| 6.1 | Orphaned anchor | Root without source records | ISO 20022 |
| 6.2 | Rate-limited proof during dispute | `ProofPortal` rate limit waiver | FATF Rec 16 |
| 6.3 | `MerkleRoot` mismatch at board | Board-level inspection failure | RFC 6962 |
| 6.4 | `ProofRevocation` cascade | Multi-batch revocation | MiCAR Art. 70 |
| 6.5 | Anchor queue exhaustion | `max_leaves` truncation | ISO 20022 |
| 9.1 | Stale external anchor | Provisional `DisputeResolutionPack` | RFC 6962 |
| 9.2 | `ChainWitness` quorum gap | Validator quorum deficit | NIST SP 800-107 |
| 9.3 | Batch size anomaly | `max_leaves` truncation, compliance | ISO 20022 |

**Honour quick reference for case defence.**

| Situation | Honour classification |
|---|---|
| Delay in opening Sentinel case | Minor (first occurrence); Moderate (repeat) |
| Providing false evidence status to compliance officer | Severe |
| Skipping `ChainWitness` to meet deadline | Moderate |
| Misrepresenting provisional pack as fully sovereign | Severe |
| Failing to escalate SLO breach | Minor (first occurrence) |


## 12. Sentinel Case Reference

The following table lists all Sentinel case triggers that appear in this casebook.

| Trigger | Case Level | Escalation SLO | Corridor |
|---|---|---|---|
| `ANCHOR_QUEUE_EXHAUSTION` | CASE_ELEVATED | 60 minutes | double-anchor-proofs |
| `ANCHOR_SLO_BREACH` | CASE_OPEN | 30 minutes | double-anchor-proofs |
| `MERKLE_ROOT_MISMATCH` | CASE_ELEVATED | 60 minutes | double-anchor-proofs |
| `PROOF_REVOCATION_TRIGGERED` | CASE_OPEN | 30 minutes | double-anchor-proofs |
| `HASH_CHAIN_BROKEN` | CASE_ELEVATED | 60 minutes | double-anchor-proofs |
| `EXTERNAL_ANCHOR_FAILURE` | CASE_ELEVATED | 60 minutes | double-anchor-proofs |
| `CHAINWITNESS_QUORUM_GAP` | CASE_ELEVATED | 60 minutes | double-anchor-proofs |
| `BATCH_SIZE_ANOMALY` | CASE_OPEN | 30 minutes | double-anchor-proofs |
| `ORPHANED_ANCHOR` | CASE_ELEVATED | 60 minutes | double-anchor-proofs |
| `PROOF_PORTAL_RATE_LIMIT` | CASE_OPEN | 30 minutes | double-anchor-proofs |

**Sentinel case lifecycle.**

| Stage | Description |
|---|---|
| OPEN | Case created; trigger and affected records identified |
| ELEVATED | SLO breach confirmed; escalation path activated |
| ESCALATED | Corridor-level escalation to Validator Operations or External Anchors |
| RESOLVED | Root cause identified; corrective action taken; Bond of Honour submitted |
| CLOSED | Resolution verified by Lead Faculty or Honour Tribunal |


## 10. Closing Statement

The case scenarios in this casebook are not thought experiments — they are production-faithful representations of the situations Double Anchor & Proofs operators encounter. The candidate who defends them well is the candidate who has internalised the sovereign doctrine of the track, not merely studied for an examination.

The Engineer tier requires more than familiarity with the concepts. It requires the ability to act correctly under time pressure, in adversarial conditions, and in front of a Board that expects precision. These scenarios are designed to test precisely that capability. A candidate who passes the case defence has demonstrated that the Double Anchor & Proofs corridor is safe in their hands.

## 13. Case Defence Preparation Notes

**Before the case defence session**, candidates should review:

| Topic | Relevant casebook cases |
|---|---|
| `anchor_pending=true` handling | Cases 1.1, 2.2, 3.2, 6.5, 9.3 |
| `MerkleRoot` integrity | Cases 1.2, 3.1, 6.3 |
| `ProofRevocation` | Cases 2.1, 6.4 |
| Sentinel case procedures | All cases |
| Bond of Honour writing | All cases |
| Regulatory anchor citation | All cases |
| `DisputeResolutionPack` assembly | Cases 1.2, 6.3, 9.1 |
| Cross-corridor escalation | Cases 9.1, 9.2 |
| Honour Compact obligations | All cases |

**Case defence time allocation.**

| Phase | Duration |
|---|---|
| Case reading | 5 minutes |
| Initial response | 10 minutes |
| Board questions | 15 minutes |
| Bond of Honour statement | 5 minutes |
| **Total per case** | **35 minutes** |

Candidates who complete their initial response in under 8 minutes are considered to have given an insufficient response unless the Board waives this on grounds of exceptional precision.

**After the case defence session**, candidates should:

| Step | Action |
|---|---|
| 1 | Review any case the Board marked as borderline |
| 2 | Log the experience as 1 hour of CPD |
| 3 | Submit the Bond of Honour statement to the Kore Academy CPD register within 5 business days |
| 4 | Request feedback from the Board within 10 business days |

**Casebook version note.**

This casebook reflects the Double Anchor & Proofs corridor doctrine as of the date of publication. Candidates sitting examinations more than 12 months after the issue date should verify that no material doctrine updates have been issued. Doctrine updates are published in the Kore Academy Bulletin and are effective from the date of issue. Cases are updated at each major examination cohort revision.

**Regulatory anchors applicable across all cases.**

| Anchor | Cases |
|---|---|
| ISO 20022 | All cases involving settlement evidence |
| FATF Rec 16 | All cases involving transfer records with originator or beneficiary data |
| MiCAR Art. 70 | All cases where crypto-asset transfer records are anchored |
| RFC 6962 | All cases involving external anchor publication |
| ISO/IEC 27037 | All cases where evidence integrity is contested |

The Kore Academy Registrar maintains a register of all doctrine amendments. Candidates may request a copy of all amendments issued in the 24 months prior to their examination date by submitting a written request to the Registrar at least 10 business days before the examination session. The Registrar will provide the amendment register at no charge.

Doctrinal ambiguities that arise during the examination session itself are resolved by the Board Chair. The Board Chair's ruling on doctrinal interpretation is final for the purposes of that examination cohort. Candidates may note their disagreement in the examination script; this does not affect the mark awarded. Where a candidate's interpretation is found to be doctrinally supportable, the Board may record it as a notation on the candidate's record for the attention of the Kore Academy Curriculum Committee.

Candidates should note that doctrine amendments issued after this casebook's publication date take precedence. The Kore Academy publishes doctrine amendments in the Bulletin at least 60 days before they are examined. Candidates who enrolled before an amendment was published are assessed on the pre-amendment doctrine unless they elect otherwise in writing to the Board.

*End of case defence scenarios.*

---

*Kore Academy DAP Engineer Case Defence Casebook � approved by the Board of Examiners.*
