# KoreChain-DLT — Double Anchor & Proofs — Associate (KN-A-DLT-DAP) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT Double Anchor & Proofs Associate credential (`KN-A-DLT-DAP`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `DoubleAnchorReceipt`

**Scenario.** A production operator invokes ``DoubleAnchorReceipt`` in ``KoreChain`` during a live settlement window. Midway through the operation, ``KoreChain.Validators`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``DoubleAnchorReceipt`` has entered an inconsistent state. ``KoreChain`` shows `state_code=2` but ``KoreChain.Validators`` shows the corridor as `state_code=0`. Sentinel is escalating to `CASE_ELEVATED`.

**Regulatory context.** ISO 20022 — asset tokenisation messaging. Doctrinal pillar: *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.

**Model defence path.** (1) Halt the operation and preserve current state. (2) Open an incident dossier citing both ``DoubleAnchorReceipt`` and ``MerkleRoot``. (3) Escalate to Sovereign Auditor with a timeline. (4) Do not release any downstream evidence until contradicting states are reconciled by quorum. (5) Produce a KoreChain-anchored resolution record.

**Evidentiary Recording.** Records required: (1) the `DoubleAnchorReceipt` record capturing both the `state_code=2` DB state and the contradicting validator state; (2) the Sentinel `CASE_ELEVATED` dossier with full timeline; (3) the incident resolution narrative countersigned by the Sovereign Auditor; (4) the KoreChain-anchored resolution record. *Required anchor state:* the resolution record must have `anchor_tx_id` populated before the case is closed — a resolution with `anchor_tx_id=null` is not sovereign evidence. *Retention:* all four artefacts retained for seven years; if the matter enters Bond Court, retention extends indefinitely until the matter closes.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain.Validators` | **Concept.** `MerkleRoot`

**Scenario.** An audit inspection reveals that 12 ``MerkleRoot`` records in ``KoreChain.Validators`` have `anchor_tx_id=null`. They were written but never anchored to KoreChain.

**Candidate brief.** You are the operator responsible. The audit team requests an explanation and a corrective action plan within 24 hours.

**Regulatory context.** Basel Committee — cryptoasset prudential treatment. Doctrinal pillar: *'Merkle root construction and witness retention.'*.

**Model defence path.** (1) Identify the anchor failure window from the compaction logs. (2) Re-queue all 12 records for anchoring via the compaction service. (3) Escalate records older than 48 hours to Sovereign Auditor. (4) Write a corrective action plan: root cause, timeline, and controls. (5) Submit the plan to the Board of Examiners via the Academy Registrar.

**Evidentiary Recording.** Records required: (1) all 12 `MerkleRoot` records in their current state with `anchor_tx_id=null` confirmed and timestamped; (2) the re-anchor attempt log from the compaction service, including queue timestamps and retry counts; (3) the corrective action plan narrative; (4) final anchor confirmation for each successfully re-anchored record. *Required anchor state:* each of the 12 records must ultimately achieve `anchor_tx_id` populated and `anchor_pending=false`; records that cannot be re-anchored are disclosed with an `anchor_failed` annotation signed by the Sovereign Auditor. *Retention:* the gap records, re-anchor log, corrective action plan, and Board submission are all retained for seven years.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `InclusionProof`

**Scenario.** A new corridor is being onboarded for the Double Anchor & Proofs track. The ``InclusionProof`` configuration in ``PostgreSQL (Fabric.Data)`` has not yet been ratified by the Corridor Chamber.

**Candidate brief.** You are the operator preparing the corridor onboarding. The ``InclusionProof`` configuration is staged but not ratified. A counterparty is requesting a test operation.

**Regulatory context.** NIST SP 800-107 (hash function security recommendations). Doctrinal pillar: *'Inclusion/exclusion proof production and verification.'*.

**Model defence path.** (1) Refuse the test operation until the ``InclusionProof`` configuration is ratified. (2) Escalate the ratification request to the Corridor Chamber with a complete dossier. (3) The dossier must include: ``ExclusionProof`` configuration review, regulatory anchor mapping (NIST SP 800-107 (hash function security recommendations)), and a dry-run report from the sandbox environment. (4) Do not allow production-equivalent operations on an un-ratified corridor.

**Evidentiary Recording.** Records required: (1) the staged (unratified) `InclusionProof` configuration as a draft record — it must never be written to the sovereign chain as a proof record before ratification; (2) the full ratification request dossier submitted to the Corridor Chamber; (3) the Corridor Chamber's ratification decision (approval or rejection); (4) the first production `InclusionProof` record written after ratification with `anchor_tx_id` populated. *Required anchor state:* no `InclusionProof` record may carry `anchor_tx_id` before ratification is confirmed; the first production record must achieve `anchor_tx_id` within the 90-second SLO. *Retention:* the ratification dossier, the Chamber decision, and all production proof records are retained for seven years.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `ExclusionProof`

**Scenario.** A ``ProofRetentionPolicy`` event is received from ``KoreChain.Validators`` that was not preceded by the expected ``ExclusionProof`` event from ``KoreChain``. The sequence is out of order.

**Candidate brief.** You are on watch when the out-of-sequence event arrives. ``KoreChain.Validators`` has accepted the ``ProofRetentionPolicy`` event. ``KoreChain`` has no corresponding ``ExclusionProof`` record.

**Regulatory context.** RFC 6962 (Certificate Transparency, Merkle tree patterns). Doctrinal pillar: *'Proof retention, rotation, and revocation.'*.

**Model defence path.** (1) Flag the ``ProofRetentionPolicy`` record as `sequence_anomaly=true`. (2) Open a Sentinel case with the anomaly evidence. (3) Investigate ``KoreChain`` logs for the missing ``ExclusionProof`` event. (4) If found, reconcile and close the case with a resolution record. (5) If not found, escalate to Sovereign Auditor; preserve both records.

**Evidentiary Recording.** Records required: (1) the anomalous `ProofRetentionPolicy` record with `sequence_anomaly=true` permanently flagged; (2) the Sentinel case dossier recording the anomaly timestamp and the reference to the missing `ExclusionProof`; (3) either the recovered `ExclusionProof` record (if found in logs) or a Sovereign Auditor–signed declaration of non-existence; (4) the case resolution record. *Required anchor state:* the resolution record must have `anchor_tx_id` populated; the `sequence_anomaly=true` flag is never removed from the `ProofRetentionPolicy` record even after resolution. *Retention:* the anomaly record, Sentinel dossier, and resolution record are retained for seven years.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain.Validators` | **Concept.** `ProofRetentionPolicy`

**Scenario.** A Sovereign Auditor inspection reveals that the ``ProofRetentionPolicy`` rubric in ``KoreChain.Validators`` has not been re-attested for 26 months — two months past the 24-month renewal window.

**Candidate brief.** You are the operator responsible for the overdue re-attestation. The Sovereign Auditor has flagged the gap and is requesting immediate corrective action.

**Regulatory context.** ISO/IEC 27037 (digital evidence handling). Doctrinal pillar: *'Cross-ledger reconciliation with cryptographic witness.'*.

**Model defence path.** (1) Acknowledge the gap in writing to the Sovereign Auditor. (2) Initiate the full 24-month re-attestation process for ``ProofRetentionPolicy``. (3) Compile evidence of all operations on ``KoreChain.Validators`` during the gap period. (4) Submit a gap analysis report to the Board of Examiners. (5) Do not certify new ``ProofRetentionPolicy`` operations until re-attestation is signed off.

**Evidentiary Recording.** Records required: (1) the overdue `ProofRetentionPolicy` record with its original attestation date and the 26-month gap duration annotated; (2) the gap analysis report covering every operation on `KoreChain.Validators` during the gap period; (3) the completed re-attestation record signed by the Sovereign Auditor; (4) the Board of Examiners submission and their acceptance confirmation. *Required anchor state:* the re-attestation record must be anchored on KoreChain with `anchor_tx_id` populated before any new `ProofRetentionPolicy` operations are certified. *Retention:* the original policy record, gap analysis, and re-attestation record are retained for seven years.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `ProofRevocation`

**Scenario.** A ``ProofRevocation`` evidence chain in ``PostgreSQL (Fabric.Data)`` is found to have a hash mismatch at position 7 of an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.

**Candidate brief.** You are the evidence custodian. The hash mismatch was detected during nightly reconciliation. The affected records are from three days ago.

**Regulatory context.** ISO 20022 — asset tokenisation messaging. Doctrinal pillar: *'Audit-chain integrity under institutional review.'*.

**Model defence path.** (1) Isolate the affected records immediately; flag as `evidence_suspect=true`. (2) Open a Sentinel `CASE_ELEVATED` with the hash mismatch evidence. (3) Retrieve the canonical record from the KoreChain anchor via the proof service. (4) Replace the corrupted local record with the chain-recovered version after Sovereign Auditor sign-off. (5) Document the chain of custody for the replacement and anchor the corrective record.

**Evidentiary Recording.** Records required: (1) the corrupted local record at position 7 flagged with `evidence_suspect=true` — it must not be deleted; (2) the canonical record retrieved from the KoreChain anchor (this is the sovereign ground truth); (3) the chain-of-custody record for the replacement, signed by the Sovereign Auditor; (4) the corrective replacement record anchored on KoreChain. *Required anchor state:* the corrective replacement record must have `anchor_tx_id` populated before the `evidence_suspect` flag can be cleared; the corrective record's anchor references the original `anchor_tx_id` of the canonical version. *Retention:* all four artefacts plus the `CASE_ELEVATED` dossier are retained for seven years.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `AnchorCompactor`

**Scenario.** A regulator requests a full audit trail of all ``AnchorCompactor`` operations on corridor `double-anchor-proofs` for the past 18 months. The request window is 72 hours.

**Candidate brief.** You are the compliance officer responsible for responding to the regulator. The ``KoreChain`` audit trail has 14,200 records covering the period.

**Regulatory context.** Basel Committee — cryptoasset prudential treatment. Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Model defence path.** (1) Confirm scope with the regulator: which ``AnchorCompactor`` operation types and which personas. (2) Extract the canonical audit trail from ``KoreChain`` using the evidence retrieval API. (3) Verify each record has a valid `anchor_tx_id` before including it in the response. (4) Package the response as a signed bundle with a custodian attestation. (5) Deliver within 72 hours; retain a copy for seven years.

**Evidentiary Recording.** Records required: (1) the scoped subset of 14,200 `AnchorCompactor` records matching the regulator's corridor and persona filter; (2) the evidence extraction log showing the API call, timestamp, and record count; (3) the signed custodian attestation confirming the bundle is complete and unaltered; (4) the delivery confirmation from the regulator. *Required anchor state:* every record in the bundle must have `anchor_tx_id` populated and `anchor_pending=false`; any records with `anchor_pending=true` are disclosed in a separate cover note with their gap status rather than silently omitted. *Retention:* the delivered bundle, extraction log, attestation, and delivery confirmation are retained for seven years.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain.Validators` | **Concept.** `ChainWitness`

**Scenario.** A ``ChainWitness`` operation in ``KoreChain.Validators`` has entered `state_code=5` (STUCK) due to a counterparty timeout. The operation cannot be automatically resolved.

**Candidate brief.** You are the operator. The stuck operation is blocking corridor settlement. A Sovereign Intervention request has been raised.

**Regulatory context.** NIST SP 800-107 (hash function security recommendations). Doctrinal pillar: *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.

**Model defence path.** (1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty correspondence, and evidence of the original operation. (2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). (3) Await quorum sign-off; do not act unilaterally. (4) Execute the intervention only after quorum and witness committee sign-off. (5) Anchor the intervention record on KoreChain; notify the regulator under NIST SP 800-107 (hash function security recommendations).

**Evidentiary Recording.** Records required: (1) the stuck `ChainWitness` record with `state_code=5` preserved permanently as evidence of the original failure; (2) the full Sovereign Intervention dossier including counterparty correspondence, timeline, and the original operation evidence; (3) the Board of Reliability quorum sign-off record (minimum 3-of-5 witness signatures captured); (4) the intervention execution record anchored on KoreChain. *Required anchor state:* the intervention record must have `anchor_tx_id` populated before the corridor may resume; the original stuck record's `state_code=5` is never overwritten. *Retention:* the stuck record, dossier, quorum sign-off, and intervention record are retained for seven years.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `HashChainLedger`

**Scenario.** A cross-module operation requires ``HashChainLedger`` in ``PostgreSQL (Fabric.Data)`` and ``RootCommitSchedule`` in ``KoreChain`` to complete atomically. ``PostgreSQL (Fabric.Data)`` succeeds; ``KoreChain`` rejects with `reason=validation_gap`.

**Candidate brief.** You are the operator. The composite operation is now in a split state: one leg accepted, one leg rejected.

**Regulatory context.** RFC 6962 (Certificate Transparency, Merkle tree patterns). Doctrinal pillar: *'Merkle root construction and witness retention.'*.

**Model defence path.** (1) Flag the ``HashChainLedger`` record as `cross_module_anomaly=true`. (2) Open an incident dossier citing both records. (3) Do not release any downstream evidence from the accepted leg. (4) Investigate ``KoreChain`` rejection reason and resolve the validation gap. (5) If the gap cannot be resolved within the SLO, invoke the rollback path and anchor both the attempt record and the rollback record on KoreChain.

**Evidentiary Recording.** Records required: (1) the `HashChainLedger` accepted record flagged with `cross_module_anomaly=true` — it must not be released as evidence while the split state persists; (2) the `RootCommitSchedule` rejected record with `reason=validation_gap` captured; (3) if resolved: the corrected `RootCommitSchedule` record anchored on KoreChain; if rolled back: both the attempt record and the rollback record each with `anchor_tx_id` populated; (4) the incident dossier. *Required anchor state:* all resolution or rollback artefacts must have `anchor_tx_id` populated before any downstream evidence is released; no artefact with `anchor_tx_id=null` may reference the split-state transaction. *Retention:* all four artefacts plus the incident dossier are retained for seven years.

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

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `RootCommitSchedule`

**Scenario.** The Double Anchor & Proofs track's witness committee cannot reach quorum: two of five witnesses are offline. A ``RootCommitSchedule`` operation awaiting witness attestation has been pending for 45 minutes.

**Candidate brief.** You are the senior operator on duty. The ``RootCommitSchedule`` operation cannot complete without witness committee attestation. The corridor SLO is 60 minutes.

**Regulatory context.** ISO/IEC 27037 (digital evidence handling). Doctrinal pillar: *'Inclusion/exclusion proof production and verification.'*.

**Model defence path.** (1) Notify the Sovereign Auditor of the quorum gap immediately. (2) Do not force the operation through without attestation. (3) Contact the offline witnesses through the emergency contact protocol. (4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. (5) Document the quorum gap, the notifications, and the suspension in the incident dossier; anchor on KoreChain; notify the regulator under ISO/IEC 27037 (digital evidence handling).

**Evidentiary Recording.** Records required: (1) the pending `RootCommitSchedule` record with its quorum gap timeline and 45-minute wait duration documented; (2) the witness contact log showing notifications to offline witnesses with timestamps and delivery confirmations; (3) the corridor suspension record (if invoked) — this is a sovereign record that must itself be anchored; (4) the KoreChain anchor of the suspension record and the regulator notification transmitted under ISO/IEC 27037. *Required anchor state:* the suspension record must have `anchor_tx_id` populated before the regulator is notified; the pending operation's `anchor_tx_id=null` state is preserved as evidence of the quorum gap and must not be altered. *Retention:* all artefacts including the witness contact log are retained for seven years; the regulator notification record is retained separately.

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

Self-study cases are not graded but prepare candidates for the breadth of situations encountered in production. Each case presents a concrete scenario with a failure mode, a model study path, and key study points. Discuss unresolved questions with faculty before the viva.

---

### C-11 — Self-Study: `DisputeResolutionPack` — Cross-Corridor Root Discrepancy

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain.Validators` | **Concept.** `DisputeResolutionPack`

**Scenario.** During a cross-corridor audit reconciliation, the `DisputeResolutionPack` for entity `KN-ENT-2024-1147` references a `MerkleRoot` record (`root_hash=0x8A3F...`) from `KoreChain.Validators` that is present on corridor `KN-CORRIDOR-PROD-003` but does not exist on corridor `KN-CORRIDOR-PROD-008`. The counterparty for corridor 008 denies the root was ever committed on their corridor. The Sovereign Auditor opens `CASE_ELEVATED`.

**Regulatory context.** ISO 20022 — asset tokenisation messaging. Doctrinal pillar: *'Proof retention, rotation, and revocation.'*

**Failure mode.** The `DisputeResolutionPack` was assembled using a partial audit scope — it pulled the `MerkleRoot` from one corridor's validator set without confirming the root was replicated across all corridors in the dispute bundle. The `DisputeResolutionPack` references evidence that cannot be independently verified by all parties.

**Model study path.** (1) Confirm whether the disputed `MerkleRoot` has a `ChainWitness` co-signature from both corridors' validator sets; the absence of a co-sig from corridor 008 is itself a sovereign evidence gap. (2) Run `ForensicReplayKit` on corridor 003 to confirm the root is authentic and not a construction artefact. (3) Request that the counterparty for corridor 008 produce their own compaction logs for the period covering `root_hash=0x8A3F...`; compare hash outputs. (4) If the roots genuinely diverge, open a `SovereignIntervention` — the dispute cannot be settled on contradictory roots. (5) Produce a corrective `DisputeResolutionPack` once the root discrepancy is explained or corrected; both parties must countersign.

**Key study points.**
- How `ChainWitness` co-signatures link `MerkleRoot` records across corridors.
- The difference between an anchor gap (root exists but `anchor_tx_id=null`) and a root gap (root not present at all).
- Under ISO 20022, what obligations apply when a cross-corridor dispute involves irreconcilable roots.

---

### C-12 — Self-Study: `ProofPortal` — State Mismatch During Basel Audit

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `ProofPortal`

**Scenario.** A `ProofPortal` submission for a new financial instrument listing shows `state_code=1` (ACCEPTED) in `PostgreSQL (Fabric.Data)` but the corresponding `KoreChain` anchor event shows `state_code=0` (REJECTED) with `reason=proof_type_mismatch`. The instrument listing is live on the counterparty portal. The discrepancy is discovered during a routine Basel Committee compliance audit.

**Regulatory context.** Basel Committee — cryptoasset prudential treatment. Doctrinal pillar: *'Cross-ledger reconciliation with cryptographic witness.'*

**Failure mode.** The `ProofPortal` wrote ACCEPTED to the database but the anchor step (which should confirm the proof is valid and anchored) was rejected by KoreChain due to a proof type mismatch. The two halves of the double-anchor are in contradictory states — this is a direct violation of the atomic double-anchor pillar.

**Model study path.** (1) Immediately flag the instrument listing as `evidence_suspect=true` and notify the counterparty portal to pause reliance on the listing; the ACCEPTED state is not sovereign-confirmed. (2) Retrieve the anchor rejection reason (`proof_type_mismatch`) and confirm which proof type was submitted vs. what KoreChain requires for this corridor. (3) If a wrong proof type was submitted, produce the correct proof, re-submit, and obtain a valid anchor; replace the ACCEPTED record with a corrected record. (4) If the proof was correct and the anchor rejection was a system error, invoke the anchor re-submission process. (5) Both the original contradictory records and the corrected records must be retained for seven years; the Basel Committee audit must receive a full incident disclosure.

**Key study points.**
- Why the database ACCEPTED state is not sovereign evidence without a corresponding KoreChain anchor.
- The `state_code` enum for `ProofPortal` in `PostgreSQL (Fabric.Data)` and how it differs from the KoreChain anchor state.
- Under the Basel Committee prudential treatment framework, what disclosure obligations arise when a compliance artefact is discovered to have a contradictory state.

---

### C-13 — Self-Study: `AuditBundleEnvelope` — Deprecated Hash Function in Bundle

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `AuditBundleEnvelope`

**Scenario.** A monthly regulatory filing requires an `AuditBundleEnvelope` for 2024-02-01 to 2024-02-29. The bundle is submitted on 2024-03-05. Three days after submission, a NIST compliance review flags that 8 leaf records within the bundle's Merkle tree were hashed using MD5 — a deprecated function from a legacy integration decommissioned in January. The 8 records were written in the first 3 days of February during the transition period.

**Regulatory context.** NIST SP 800-107 (hash function security recommendations). Doctrinal pillar: *'Audit-chain integrity under institutional review.'*

**Failure mode.** The legacy integration wrote records using MD5 before decommissioning. The `AuditBundleEnvelope` assembled and submitted without verifying that all leaf hash functions within the Merkle tree are NIST-approved. The submitted bundle contains cryptographically weak evidence.

**Model study path.** (1) Identify the 8 affected records by hash algorithm marker in the `HashChainLedger` entries. (2) Notify the regulatory filing recipient immediately — the submitted bundle contains non-NIST-compliant hash functions; the 8 records may not be admissible under NIST SP 800-107. (3) Determine whether the 8 records can be re-hashed and re-anchored: if the original data is retained, hash the records with SHA-256, produce new `DoubleAnchorReceipt` records, anchor them, and assemble a corrected supplemental bundle. (4) If re-anchoring is not possible (original data lost), produce a written disclosure to the regulator citing the specific records, their hash algorithm, and the fact that they cannot be upgraded. (5) Implement a pre-submission hash-function audit check to prevent recurrence.

**Key study points.**
- Which hash functions are NIST SP 800-107 approved and which are deprecated (MD5, SHA-1 are deprecated; SHA-256, SHA-384, SHA-512 are approved).
- The difference between re-hashing a record (which changes its hash) and re-anchoring an existing hash (which only adds a chain anchor).
- What NIST SP 800-107 requires when an evidence bundle contains mixed hash algorithms.

---

### C-14 — Self-Study: `ForensicReplayKit` — Leaf Hash Mismatch

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain.Validators` | **Concept.** `ForensicReplayKit`

**Scenario.** A Sovereign Auditor requests a live `ForensicReplayKit` demonstration for 5 `InclusionProof` records from corridor `KN-CORRIDOR-PROD-011` for 2024-Q3. The kit returns `REPLAY_VERIFIED` for 4 of the 5 records. For the fifth, it returns `REPLAY_FAILED: raw_leaf_hash_mismatch` — the stored raw leaf hash in `HashChainLedger` does not match the leaf hash embedded in the `InclusionProof`.

**Regulatory context.** RFC 6962 (Certificate Transparency, Merkle tree patterns). Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*

**Failure mode.** One of the `InclusionProof` records contains a leaf hash that was not constructed from the raw record stored in `HashChainLedger`. This may indicate: (a) a data-at-rest bit-flip; (b) a hash constructed from different raw data; (c) deliberate tampering. All three possibilities must be investigated before the record can be admitted or dismissed.

**Model study path.** (1) Extract the raw leaf record from `HashChainLedger` and independently re-hash it using SHA-256; compare the result to both the `ForensicReplayKit` reported hash and the hash embedded in the `InclusionProof`. If the independent SHA-256 matches neither, the raw record itself is suspect. (2) Retrieve the `DoubleAnchorReceipt` for the raw leaf record and verify its `anchor_tx_id` points to a valid on-chain anchor; confirm the anchored state matches the current record state. (3) If bit-flip: produce a corrected record from the on-chain anchor (the anchor is the ground truth); issue a `ProofRevocation` for the false `InclusionProof` and a new correct `InclusionProof`. (4) If different raw data or tampering: open a `CASE_ELEVATED`, engage the Sovereign Auditor, and begin a full forensic investigation under RFC 6962. (5) The Board of Examiners must receive the replay failure artefact, the investigation outcome, and the corrective action before the fifth record can be treated as sovereign evidence.

**Key study points.**
- The role of `HashChainLedger` as the source-of-truth for raw leaf records.
- How `ForensicReplayKit` re-constructs a Merkle path and what `raw_leaf_hash_mismatch` specifically means (the stored hash in the DB does not produce the leaf hash claimed in the proof).
- Under RFC 6962, what obligations apply when an audit log entry cannot be independently reproduced.

---

### C-15 — Self-Study: `WitnessLedger` — Atomic Swap Partial Anchor Hold

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `WitnessLedger`

**Scenario.** During a 6-corridor atomic swap settlement, `WitnessLedger` records are written for all 6 corridors simultaneously. Five of the 6 corridors anchor within the 90-second SLO. The sixth (`KN-CORRIDOR-PROD-019`) writes `state_code=1` but `anchor_pending` remains `true` at the 92-second mark. Because the atomic swap requires all 6 to settle atomically, the counterparty holds the settlement pending full anchor confirmation.

**Regulatory context.** ISO/IEC 27037 (digital evidence handling). Doctrinal pillar: *'Atomic double-anchor — DB write and chain anchor as one receipt.'*

**Failure mode.** A single anchor SLO breach on one corridor breaks the atomicity of the cross-corridor settlement. The five confirmed anchors cannot constitute a complete sovereign settlement record without the sixth.

**Model study path.** (1) Immediately confirm the SLO breach on `KN-CORRIDOR-PROD-019` and open `CASE_OPEN`; the compaction service should auto-requeue. (2) Do not inform the counterparty that settlement is complete — the settlement has five of six legs anchored and the sixth is a sovereign evidence gap. (3) Monitor the requeue: if the anchor succeeds within 10 minutes, the atomic swap can close with a documented SLO-breach disclosure to the counterparty; the corrected anchor artefact must reference the SLO breach. (4) If three requeue failures occur, open `CASE_ELEVATED` and engage the Sovereign Auditor; the atomic swap cannot close until the Sovereign Auditor either authorises closure with a SovereignIntervention artefact or initiates reversal of all six legs. (5) Produce a full incident record covering the breach, the requeue history, and the resolution.

**Key study points.**
- Why atomic swap settlement cannot close with partial anchor confirmation under ISO/IEC 27037.
- The distinction between a `CASE_OPEN` (SLO breach, requeuing) and `CASE_ELEVATED` (three requeue failures).
- What a `SovereignIntervention` authorises and what evidence it produces.

---

### C-16 — Self-Study: `DoubleAnchorReceipt` — Duplicate Leaf in Two Merkle Roots

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `DoubleAnchorReceipt`

**Scenario.** A `DoubleAnchorReceipt` for entity `KN-ENT-2024-0612` is written at 16:00:00 UTC but `anchor_pending` persists past the 90-second SLO. The operator manually re-submits the anchor at 16:01:40 UTC, and `anchor_tx_id` is populated by 16:01:44 UTC. The following morning a compaction audit reveals the record was included as a leaf in two consecutive `MerkleRoot` batch windows — once in the batch that closed before the manual re-submission, and once in the batch that included the manual re-submission.

**Regulatory context.** ISO 20022 — asset tokenisation messaging. Doctrinal pillar: *'Merkle root construction and witness retention.'*

**Failure mode.** A duplicate leaf in two committed Merkle roots is a double-counting error: the same event appears to have occurred twice in the sovereign audit trail. This is not a falsification but it is a structural integrity defect — a regulator cannot distinguish a genuine duplicate event from a data corruption.

**Model study path.** (1) Retrieve both `MerkleRoot` records and confirm the same `doubleanchor_id` appears as a leaf in both. (2) Identify the cause: did the compaction job pick up the record in the first batch before the anchor failed, then again after the manual re-submission? If so, this is a compaction window overlap bug. (3) Determine which `MerkleRoot` is canonical: the one that was anchored after the successful manual re-submission is likely the correct record; the earlier root that contains the pre-failure version of the leaf may be stale. (4) Issue a `ProofRevocation` against the stale leaf in the first `MerkleRoot` if the root's integrity can be preserved without the leaf; if not, the entire first root may need to be superseded. (5) Open `CASE_ELEVATED`, engage the Sovereign Auditor, and submit an ISO 20022 incident disclosure to the regulatory body.

**Key study points.**
- How batch compaction windows are bounded and why a record can appear in two windows if it spans a compaction boundary.
- The concept of a "canonical" `MerkleRoot` when two roots both contain the same leaf.
- Under ISO 20022, what the disclosure obligation is when a double-counted record is discovered after regulatory submission.

---

### C-17 — Self-Study: `MerkleRoot` — Stored Hash Bit-Flip Before Basel Audit

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain.Validators` | **Concept.** `MerkleRoot`

**Scenario.** A quarterly Basel Committee stress test requires re-anchoring of all `MerkleRoot` records from 2023-Q4 to a new KoreChain instance. During the exercise, 3 `MerkleRoot` records are found where the stored root hash in `KoreChain.Validators` does not match the independently computed Merkle root from the retained leaf records. The discrepancy is 3 bits — consistent with a storage-layer bit-flip rather than deliberate tampering. The Basel audit is next week.

**Regulatory context.** Basel Committee — cryptoasset prudential treatment. Doctrinal pillar: *'Inclusion/exclusion proof production and verification.'*

**Failure mode.** A bit-flip in stored root hashes means any `InclusionProof` or `ExclusionProof` generated from these roots may be verifiably false — the proofs were constructed from the original (pre-flip) hash, but the stored root now has different bit values. A verifier replaying the proof against the stored root will get a mismatch.

**Model study path.** (1) Recover the pre-flip root hash from the KoreChain anchor transaction (`anchor_tx_id`): the on-chain anchor is the ground truth for what the root hash was at commit time. (2) If the on-chain anchor matches the independently computed root (from leaf records), the bit-flip is in the `KoreChain.Validators` database record only — the anchor is correct and the database record must be corrected to match. (3) Produce a corrective `MerkleRoot` record for each of the 3 affected records, referencing the original anchor transaction, with a corrective action narrative signed by the Sovereign Auditor. (4) All `InclusionProof` and `ExclusionProof` records referencing the 3 affected roots must be reviewed: if they were constructed from the on-chain (correct) root, they remain valid; if from the database (bit-flipped) root, they must be reviewed case by case. (5) Produce a written disclosure to the Basel Committee audit team before the audit date.

**Key study points.**
- Why the KoreChain anchor transaction is the canonical source of truth for a committed `MerkleRoot` hash, not the database record.
- How to trace whether existing `InclusionProof`/`ExclusionProof` records were constructed against the correct root.
- Under the Basel Committee framework, what constitutes a reportable data integrity incident vs. a non-material technical event.

---

### C-18 — Self-Study: `InclusionProof` — Deleted-Flag Records Under Retention Policy

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `PostgreSQL (Fabric.Data)` | **Concept.** `InclusionProof`

**Scenario.** A NIST compliance review discovers that 23 `InclusionProof` records from 6.5 years ago on corridor `KN-CORRIDOR-PROD-022` have been marked `deleted=true`. They were not physically deleted — the records are present — but an administrative cleanup policy active at the time (since superseded) permitted `deleted=true` flagging. The 23 records' `anchor_pending` flags are inconsistent: 18 show `anchor_pending=false` (anchored), 5 show `anchor_pending=true` (never anchored). All 23 are within the 7-year retention window.

**Regulatory context.** NIST SP 800-107 (hash function security recommendations). Doctrinal pillar: *'Proof retention, rotation, and revocation.'*

**Failure mode.** The `deleted=true` flag creates an ambiguous evidence state: a regulator or verifier relying on these records may be unable to determine whether the records are active proof records, revoked records, or administrative artifacts. The 5 unanchored records with `deleted=true` are sovereign evidence gaps that have never been anchored.

**Model study path.** (1) Confirm that `deleted=true` flags in this context are not sovereign revocations — a `ProofRevocation` record is the correct mechanism for revocation; `deleted=true` is an administrative flag and should not appear on sovereign proof records. (2) For the 18 anchored records: clear the `deleted=true` flag and produce a corrective annotation record explaining the flag history; retain both with their existing `anchor_tx_id` values intact. (3) For the 5 unanchored records: first resolve the anchor gap (attempt retrospective anchoring), then clear the flag; if retrospective anchoring is not possible, these 5 records are both administratively flagged and unanchored — disclose to the NIST compliance reviewer. (4) Review and update the `ProofRetentionPolicy` for corridor 022 to explicitly prohibit `deleted=true` flags on sovereign proof records. (5) Retain all 23 records plus corrective action documentation for the remainder of the 7-year window.

**Key study points.**
- The difference between a `deleted=true` administrative flag and a `ProofRevocation` sovereign record.
- Why all sovereign proof records within the retention window must be flagged as active or explicitly revoked — there is no "soft delete" in sovereign doctrine.
- Under NIST SP 800-107, what constitutes tampered evidence vs. an administrative processing error.

---

### C-19 — Self-Study: `ExclusionProof` — Contradiction with Counterparty InclusionProof

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain` | **Concept.** `ExclusionProof`

**Scenario.** An `ExclusionProof` for entity `KN-ENT-2024-2203` is submitted to `KoreChain` and anchored with `state_code=1`, proving the entity is NOT in the Merkle root committed at `2024-03-10T08:00:00Z`. Six weeks later, a counterparty produces an `InclusionProof` for the same entity against the same root, also showing `state_code=1` and anchored. Both proofs reference the same root hash. Both are anchored on KoreChain. Both show ACCEPTED. The regulator demands resolution under RFC 6962.

**Regulatory context.** RFC 6962 (Certificate Transparency, Merkle tree patterns). Doctrinal pillar: *'Cross-ledger reconciliation with cryptographic witness.'*

**Failure mode.** A committed Merkle root cannot simultaneously have a leaf both present and absent — this is a mathematical impossibility. One of the two proofs is false. The root, or the proof construction, is corrupted. This scenario is a Level 1 sovereign integrity failure — it calls into question the integrity of the KoreChain anchor itself.

**Model study path.** (1) Retrieve the committed Merkle root for `2024-03-10T08:00:00Z` from the KoreChain anchor via its `anchor_tx_id`. (2) Re-compute the root from the retained `HashChainLedger` leaf records using `ForensicReplayKit`. (3) Test both proofs against the re-computed root: the proof that fails the re-computation is false. (4) Determine why the false proof was anchored as ACCEPTED — this implies either a gateway validation failure or a deliberately forged proof submission. (5) Issue a `ProofRevocation` for the false proof, anchored on KoreChain with Sovereign Auditor co-signature. Notify the regulator under RFC 6962 that one proof was invalidated and provide the `ForensicReplayKit` output and the `ProofRevocation` artefact as the resolution evidence.

**Key study points.**
- RFC 6962's requirement that an audit log be consistent — no record can be both included and excluded from a committed root.
- How `ForensicReplayKit` differentiates a valid Merkle path from a fabricated Merkle path.
- The escalation chain when a KoreChain-anchored proof is discovered to be false after anchoring.

---

### C-20 — Self-Study: `ProofRetentionPolicy` — Cold Storage Migration Breaks Compliance SLA

**Track.** Double Anchor & Proofs | **Level.** Associate | **Module.** `KoreChain.Validators` | **Concept.** `ProofRetentionPolicy`

**Scenario.** The `ProofRetentionPolicy` for corridor `KN-CORRIDOR-PROD-031` specifies 7-year hot retention of all proof records. During a storage infrastructure migration, a retention evaluation job incorrectly classifies 1,847 records older than 5 years as eligible for cold storage archival (the threshold should be post-7-year). The records are moved to cold storage with 24–72 hour retrieval SLAs. An ISO/IEC 27037 compliance audit three months later requires immediate access to 400 of these records within 4 hours.

**Regulatory context.** ISO/IEC 27037 (digital evidence handling). Doctrinal pillar: *'Audit-chain integrity under institutional review.'*

**Failure mode.** The migration job used the wrong retention threshold. The `ProofRetentionPolicy` in `KoreChain.Validators` correctly specifies 7-year hot retention, but the storage migration job did not read the policy — it used a hardcoded 5-year age threshold. The sovereign policy and the storage action are decoupled, creating a compliance SLA breach.

**Model study path.** (1) Immediately acknowledge to the ISO/IEC 27037 auditor that the 400 requested records are in cold storage and cannot be delivered within 4 hours; begin the cold storage retrieval process and provide the earliest expected delivery time. (2) Open `CASE_ELEVATED` on the migration job that caused the incorrect classification; the Sovereign Auditor must review the migration job's logic and its interaction with the `ProofRetentionPolicy`. (3) Initiate emergency recall of all 1,847 records to hot storage; this may require a storage capacity procurement event. (4) Correct the migration job to read the `ProofRetentionPolicy` record from `KoreChain.Validators` dynamically rather than using hardcoded thresholds. (5) Produce a written disclosure to the auditor citing the specific records, the cause of the SLA breach, and the corrective action. Retain all evidence for seven years.

**Key study points.**
- Under ISO/IEC 27037, what "immediate access" means in an audit context and what the obligations are when immediate access cannot be provided.
- How the `ProofRetentionPolicy` in `KoreChain.Validators` should be enforced by dependent storage systems — it is a sovereign policy, not a configuration hint.
- The escalation and disclosure obligations when a storage migration creates a retroactive compliance breach.

---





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
