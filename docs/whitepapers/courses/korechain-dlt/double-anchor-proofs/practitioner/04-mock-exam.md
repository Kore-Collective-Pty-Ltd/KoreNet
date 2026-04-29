---
document_ref: KN-CM-DLT-DAP-P-004
credential: KN-P-DLT-DAP
track: KoreChain-DLT / Double Anchor & Proofs
tier: Practitioner
type: Mock Examination
total_marks: 200
pass_mark: 140
time_allowed: 3 hours
---

# KoreChain-DLT — Double Anchor & Proofs Practitioner
# Mock Examination

## Instructions to Candidates

This paper constitutes the mock written examination for credential `KN-P-DLT-DAP`. It contains four sections. Candidates must answer all questions in all sections.

Total marks: 200. Pass mark: 140 (70%). Time allowed: 3 hours.

Closed book. No reference materials are permitted. Candidates are expected to recall the six sovereign pillars, the fifteen named concepts, the five regulatory anchors, all state codes, all SLO values, and the complete failure-mode-to-procedure matrix without reference to any document.

Answer in the spaces provided. For Section A, identify your answer clearly. For Sections B, C, and D, answer in continuous prose unless a table format is specified.

---

## Section A — Knowledge Check (40 marks)

*Twenty questions, 2 marks each. Identify the single most correct answer. No partial credit.*

**A-01.** A `DoubleAnchorReceipt` is best described as:

(a) A Merkle root over all events in a compaction window.
(b) A pair consisting of a database write and a chain anchor, produced atomically.
(c) A signed bundle delivered to regulators every four hours.
(d) A non-membership certificate confirming a payload is absent from a root.

**Model answer.** (b). A `DoubleAnchorReceipt` is the atomic pair (DB write, chain anchor). Option (a) is a `MerkleRoot`; (c) is an `AuditBundleEnvelope`; (d) is an `ExclusionProof`.


**A-02.** What is the single-record write SLO for `anchor_tx_id` to be populated after submission?

(a) 30 seconds.
(b) 60 seconds.
(c) 90 seconds.
(d) 300 seconds.

**Model answer.** (c). The SLO is 90 seconds.


**A-03.** Which state code indicates that a record has been accepted by the validator and is awaiting chain anchor confirmation?

(a) 0.
(b) 1.
(c) 3.
(d) 5.

**Model answer.** (b). State code 1 (ACCEPTED) indicates the submission was accepted and `anchor_pending=true`.


**A-04.** What is the minimum `ChainWitness` quorum required for a `MerkleRoot` to be sovereign evidence?

(a) 2-of-5.
(b) 3-of-5.
(c) 4-of-5.
(d) 5-of-5.

**Model answer.** (b). The minimum quorum is 3-of-5.


**A-05.** The practitioner has submitted an anchor request and received `state_code=0`. What is the correct next action?

(a) Poll for `anchor_tx_id`.
(b) Review the rejection reason code, correct the payload, and re-submit.
(c) Open `CASE_ELEVATED` immediately.
(d) Wait 90 seconds and re-check.

**Model answer.** (b). State code 0 (REJECTED) means the submission was rejected. The correct action is to review the rejection reason, correct the payload, and re-submit.


**A-06.** A practitioner wishes to cancel a previously anchored proof. Which of the following is the correct procedure?

(a) Set `deleted=true` on the record in `PostgreSQL (Fabric.Data)`.
(b) Submit a `ProofRevocation` via `POST /v1/proof-revocation` and confirm `state_code=3`.
(c) Open `CASE_ELEVATED` and await Sovereign Auditor cancellation.
(d) Delete the record from the `HashChainLedger`.

**Model answer.** (b). Only a `ProofRevocation` with `state_code=3` and an anchored `anchor_tx_id` constitutes valid sovereign revocation.


**A-07.** The `AnchorCompactor` batch compaction SLO is:

(a) 90 seconds.
(b) 300 seconds.
(c) 600 seconds.
(d) 3600 seconds.

**Model answer.** (b). The batch compaction SLO is 300 seconds.


**A-08.** Which regulatory anchor governs the construction of Merkle trees, including the domain-separation prefixes for leaf and internal nodes?

(a) ISO 20022.
(b) Basel Committee.
(c) RFC 6962.
(d) ISO/IEC 27037.

**Model answer.** (c). RFC 6962 defines the Merkle tree construction including the `0x00` and `0x01` node prefixes.


**A-09.** How often must a `ProofRetentionPolicy` be re-attested?

(a) Annually.
(b) Every 18 months.
(c) Every 24 months.
(d) Every 36 months.

**Model answer.** (c). The re-attestation cycle is every 24 months.


**A-10.** A practitioner observes `compaction_lag_seconds = 950`. According to the handbook, what is the correct response?

(a) Log and monitor at 15-minute intervals.
(b) Open a corridor health incident and escalate.
(c) Trigger `CASE_ELEVATED` immediately and suspend non-critical anchoring activity.
(d) Wait for the lag to resolve naturally.

**Model answer.** (c). A lag of 950 seconds exceeds the 900-second threshold (three times the SLO). The correct response is to trigger `CASE_ELEVATED` and suspend non-critical anchoring.


**A-11.** Which subsystem is the primary location of the `HashChainLedger`?

(a) `KoreChain`.
(b) `KoreChain.Validators`.
(c) `PostgreSQL (Fabric.Data)`.
(d) `ProofPortal`.

**Model answer.** (c). The `HashChainLedger` is persisted in `PostgreSQL (Fabric.Data)`.


**A-12.** The LICK cryptographic ceiling algorithm is:

(a) HMAC-SHA256.
(b) Ed25519.
(c) RSA-2048.
(d) RSA-4096 HSM.

**Model answer.** (d). The LICK ceiling is RSA-4096 HSM (FIPS 140-2 Level 3 minimum).


**A-13.** Which of the following six items is NOT required in a `DisputeResolutionPack`?

(a) `DoubleAnchorReceipt`.
(b) `MerkleRoot`.
(c) `RootCommitSchedule`.
(d) `WitnessLedger`.

**Model answer.** (c). A `DisputeResolutionPack` requires: `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, `HashChainLedger` segment, `AuditBundleEnvelope`, and `WitnessLedger`. `RootCommitSchedule` is a scheduling document, not an evidence artefact.


**A-14.** The `ProofPortal` access rule states that all proof retrievals must pass through `ProofPortal`. What is the primary reason for this requirement?

(a) `ProofPortal` is faster than direct database queries.
(b) `ProofPortal` creates an audit log entry for each retrieval under the requesting persona handle.
(c) `ProofPortal` automatically verifies LICK signatures.
(d) `ProofPortal` compresses proof bundles before delivery.

**Model answer.** (b). The primary reason is that `ProofPortal` maintains the audit trail. Bypassing it breaks the retrieval chain-of-custody.


**A-15.** How long must proof artefacts be retained for Bond Court matters?

(a) 2555 days.
(b) 7 years from the date of last access.
(c) 10 years.
(d) Indefinitely.

**Model answer.** (d). Bond Court matters require indefinite retention.


**A-16.** Which state code indicates a record or root is stuck awaiting quorum or confirmation?

(a) 0.
(b) 1.
(c) 3.
(d) 5.

**Model answer.** (d). State code 5 (STUCK) indicates the record is awaiting resolution.


**A-17.** The independence requirement for `ChainWitness` observers prohibits which of the following?

(a) A witness co-signing more than one root per day.
(b) The anchor submitter appearing in the `WitnessLedger` as a co-signer.
(c) Witnesses operating across more than one corridor.
(d) Witnesses holding credentials below the Practitioner level.

**Model answer.** (b). The independence requirement prohibits the anchor submitter from co-signing as a `ChainWitness`. Self-attestation is a direct sovereignty breach.


**A-18.** After three consecutive `AnchorCompactor` failures:

(a) Sentinel auto-raises `CASE_ELEVATED` and all pending records enter `anchor_failed` state.
(b) The corridor is automatically suspended by the system.
(c) The practitioner may attempt a fourth recovery run.
(d) Witnesses are automatically re-requested.

**Model answer.** (a). After three consecutive failures, Sentinel auto-raises `CASE_ELEVATED` and all pending records enter `anchor_failed` state. The practitioner submits a root-cause report within 24 hours.


**A-19.** Which regulatory anchor governs chain-of-custody requirements for digital evidence, including the `HashChainLedger` back-link chain?

(a) ISO 20022.
(b) NIST SP 800-107.
(c) RFC 6962.
(d) ISO/IEC 27037.

**Model answer.** (d). ISO/IEC 27037 governs the identification, collection, acquisition, and preservation of digital evidence, including chain-of-custody.


**A-20.** `ForensicReplayKit` is invoked by:

(a) Any credentialled practitioner at any time.
(b) The Shift Supervisor after an SLO breach.
(c) The Sovereign Auditor; practitioner invocation requires SA co-authorisation.
(d) The `AnchorCompactor` automatically after each compaction run.

**Model answer.** (c). `ForensicReplayKit` invocation is authorised by the Sovereign Auditor. Practitioners do not invoke it unilaterally.

---

## Section B — Applied Scenarios (70 marks)

*Three scenarios, marks as shown. Answer in continuous prose unless a table is specified.*

### Scenario B-01 (24 marks)

**Context.** You are the on-shift practitioner for corridor `KN-COR-SETTLE-001`. At 14:32 UTC, Sentinel raises an alert: `ANCHOR_SLO_BREACH — record_id: rec-928a — anchor_pending=true — elapsed: 105s`. You have not previously seen this record in the shift.

**Question 1 (8 marks).** What is the first action you take, and what information do you record in the corridor operational log?

**Model answer.** The first action is to record the breach in the corridor operational log: breach type (`ANCHOR_SLO_BREACH`), timestamp (14:32 UTC), affected record (`rec-928a`), elapsed time (105 seconds), and persona handle. The SLO is 90 seconds; the breach occurred 15 seconds ago. The log entry confirms the practitioner detected and acknowledged the breach.

**Question 2 (8 marks).** What is the correct recovery action, and what constraint governs it?

**Model answer.** The correct recovery action is to re-submit the anchor request for `rec-928a` using the original `idempotency_key`. The constraint is that the same `idempotency_key` must be used to prevent creation of a duplicate record. This is the first occurrence; the practitioner may proceed unilaterally. If the re-submission also fails to populate `anchor_tx_id` within 90 seconds, `CASE_ELEVATED` must be opened.

**Question 3 (8 marks).** State the regulatory anchor that governs this artefact and specify the minimum retention period.

**Model answer.** ISO 20022 governs `DoubleAnchorReceipt` records in settlement corridors. The minimum retention period is 2555 days (seven years). If the corridor carries Bond Court matters, retention is indefinite.


### Scenario B-02 (24 marks)

**Context.** A counterparty legal team has filed a dispute claiming that a settlement of ZAR 2,500,000 on 12 March 2025 did not occur. The Sovereign Auditor instructs you to assemble a `DisputeResolutionPack`.

**Question 1 (6 marks).** List the six artefact types required in a `DisputeResolutionPack`.

**Model answer.** (1) `DoubleAnchorReceipt`; (2) `MerkleRoot`; (3) `InclusionProof`; (4) `HashChainLedger` segment (minimum five entries either side of the disputed event); (5) `AuditBundleEnvelope` covering the period; (6) `WitnessLedger` co-signatures for the relevant `MerkleRoot`.

**Question 2 (10 marks).** Describe, step by step, how you retrieve the `InclusionProof` for the disputed record.

**Model answer.** (1) Retrieve the `record_id` for the disputed settlement from `PostgreSQL (Fabric.Data)`. (2) Confirm `state_code=1` and `anchor_tx_id` is populated. (3) Retrieve the `leaf_id` from the `HashChainLedger` entry for the record. (4) Identify the `root_id` for the `MerkleRoot` that covers the 12 March 2025 commit window. (5) Invoke `ForensicReplayKit`: `POST /v1/forensic-replay/inclusion-proof?leaf_id={leaf_id}&root_id={root_id}`. (6) Confirm `verified=true`, `proof_path` non-empty, and `root_hash` matches the anchored `MerkleRoot`. (7) Record the proof reference in the corridor operational log. (8) Submit the proof to `ProofPortal` for logging.

**Question 3 (8 marks).** The counterparty's legal team requests the proof bundle by email from you directly. Explain what you do and why.

**Model answer.** The proof bundle must be delivered via `ProofPortal`, not directly by email. Delivering the bundle directly bypasses the `ProofPortal` audit trail, which records who retrieved which artefact and when. That audit trail is part of the ISO/IEC 27037 chain-of-custody. The practitioner must instead provide the `ProofPortal` retrieval reference and instruct the counterparty's legal team (or their authorised agent with a Sovereign Auditor-level entitlement) to retrieve the bundle through `ProofPortal`. If the counterparty does not have direct access, the Sovereign Auditor must authorise the retrieval on their behalf, and that authorisation must be recorded.


### Scenario B-03 (22 marks)

**Context.** During your shift, you observe that `next_commit_due_at` for corridor `KN-COR-BOND-007` was 45 minutes ago and no `MerkleRoot` has been committed since. There are 38 unanchored records in the `HashChainLedger`.

**Question 1 (6 marks).** What is the state of the 38 unanchored records, and what must you not do with them?

**Model answer.** The 38 records are pending in the `HashChainLedger` but do not yet have a committed `MerkleRoot`. They are not sovereign evidence. The practitioner must not release them downstream — to counterparties, regulators, or internal systems as sovereign evidence — until the `MerkleRoot` is committed and the `anchor_tx_id` is populated. Releasing unanchored records as sovereign evidence is a sovereign evidence integrity breach.

**Question 2 (8 marks).** What are the steps to force a root commit, and who must authorise it?

**Model answer.** A forced root commit requires Sovereign Auditor co-authorisation. The practitioner cannot force a root commit unilaterally. The steps are: (1) Contact the Sovereign Auditor and provide the breach details (corridor, elapsed time, unanchored record count). (2) The Sovereign Auditor provides a co-signature token. (3) Submit: `POST /v1/root-commit/force` with the SA co-signature header. (4) Confirm the response produces a new `root_hash` and `anchor_tx_id`. (5) Confirm `ChainWitness` quorum is reached for the new root within the 60-minute SLO. (6) Log the forced commit, the SA co-authorisation reference, and the new `root_id` in the corridor operational log. (7) Submit a root-cause report within 24 hours.

**Question 3 (8 marks).** This corridor carries Bond Court matters. What additional retention obligation applies to the records in this window, and which regulatory anchor governs it?

**Model answer.** Records in corridors carrying Bond Court matters must be retained indefinitely. This overrides the standard 2555-day (seven-year) floor. The obligation is governed by the `ProofRetentionPolicy` with `bond_court_override=true`, which is a specific configuration of the `ProofRetentionPolicy` artefact governed by ISO/IEC 27037 (chain-of-custody for legal proceedings) and the Kore Nation Bond Court retention directive.

---

## Section C — Artefact Inspection (30 marks)

*Three artefact inspections, 10 marks each. For each, identify what is correct, what is wrong, and what the practitioner must do.*

### Artefact C-01 (10 marks)

The following API response was received after submitting a `ProofRevocation`:

```json
{
  "record_id": "rev-44bc",
  "original_proof_ref": "rec-928a",
  "state_code": 1,
  "revocation_reason": "DATA_CORRECTION",
  "revoked_by": "persona:kn:prod:corridor-kn-cor-settle-001:p:op-0012",
  "anchor_pending": true,
  "anchor_tx_id": null
}
```

**Question.** Identify what is correct, what is wrong, and what the practitioner must do.

**Model answer.** What is correct: `original_proof_ref` is populated, linking the revocation to the original record; `revocation_reason` is one of the permitted values; `revoked_by` is a valid persona handle. What is wrong: `state_code=1` (ACCEPTED). A `ProofRevocation` must carry `state_code=3` (CANCELLED) to constitute valid sovereign revocation. A `state_code=1` indicates the record is not yet in the cancelled state. Additionally, `anchor_tx_id=null` means the revocation has not yet been anchored; this is acceptable only while `anchor_pending=true`. What the practitioner must do: poll `GET /v1/proof-revocation/{rev-44bc}` until `anchor_pending=false` and `anchor_tx_id` is populated, and confirm that `state_code` has updated to `3`. If `state_code` does not update to `3` within the 90-second SLO, the revocation has not taken effect and the practitioner must investigate.


### Artefact C-02 (10 marks)

The following `WitnessLedger` response was received:

```json
{
  "root_id": "root-7f3c",
  "witness_count": 2,
  "entries": [
    {
      "witness_persona_handle": "persona:kn:prod:witness-service:w:obs-001",
      "signed_at": "2025-03-12T11:45:00Z"
    },
    {
      "witness_persona_handle": "persona:kn:prod:corridor-kn-cor-bond-007:p:op-0031",
      "signed_at": "2025-03-12T11:47:00Z"
    }
  ]
}
```

The anchor for `root-7f3c` was submitted by `persona:kn:prod:corridor-kn-cor-bond-007:p:op-0031`.

**Question.** Identify what is correct, what is wrong, and what the practitioner must do.

**Model answer.** What is correct: both entries carry unique persona handles and `signed_at` timestamps. What is wrong: (1) `witness_count=2` — the minimum quorum is 3; this root does not have sufficient witnesses. (2) `persona:kn:prod:corridor-kn-cor-bond-007:p:op-0031` is listed as both a `ChainWitness` co-signer and (per the scenario) the anchor submitter. This is a direct independence violation: the anchor submitter may not also be a co-signer. What the practitioner must do: (1) Open `CASE_ELEVATED` immediately — both for the quorum failure (only 2 witnesses) and for the self-attestation breach (the submitter co-signed). (2) Do not derive `InclusionProof` or `ExclusionProof` records from `root-7f3c`. (3) Do not include `root-7f3c` in any `DisputeResolutionPack` or `AuditBundleEnvelope` as sovereign evidence. (4) Await Sovereign Auditor directive on remediation.


### Artefact C-03 (10 marks)

A colleague presents the following log entry as evidence that a proof was properly cancelled:

```
2025-05-20T08:15:00Z | KN-COR-SETTLE-001 | PROOF_CANCEL | rec-2219 | deleted=true set by op-0018
```

**Question.** Identify what is correct, what is wrong, and what the practitioner must do.

**Model answer.** What is correct: the log entry has a timestamp and corridor reference. What is wrong: `deleted=true` is not a valid proof cancellation mechanism. ISO/IEC 27037 requires that any cancellation of a sovereign evidence artefact be effected through a `ProofRevocation` record with `state_code=3`, anchored via the standard anchor path, with the `anchor_tx_id` populated. Setting `deleted=true` on a database record does not create a sovereign revocation record, does not satisfy the chain-of-custody requirement, and is not admissible as cancellation evidence in Bond Court. What the practitioner must do: (1) Determine whether `rec-2219` has been physically deleted from the database or merely flagged. (2) If flagged only: immediately issue a proper `ProofRevocation` via `POST /v1/proof-revocation` with appropriate `revocation_reason`. (3) If physically deleted: this is an unrecoverable evidence gap; open `CASE_ELEVATED` and notify the Sovereign Auditor immediately. (4) Investigate the colleague's action as a potential Bond of Honour infraction; report to the Sovereign Auditor.

---

## Section D — Extended Essay (60 marks)

*One essay question. Answer in continuous prose. Target: 600–900 words. Quality and precision of doctrinal citation weighted over length.*

### Essay D-01 (60 marks)

**Question.** A newly appointed Board Director has asked for a plain-language explanation of how the Kore Nation's double-anchor and proofs system ensures that settlement records cannot be retrospectively altered, and how this assurance would survive a formal regulatory audit. Your response should explain the six sovereign pillars, the role of each of the three anchor subsystems, the significance of the `MerkleRoot` and `ChainWitness` quorum, and the evidentiary standard applied to proof artefacts. You may cite regulatory anchors where relevant.

**Model answer guidance.** A high-quality answer covers the following elements:

1. **Atomic double-anchor.** Every settlement event produces a `DoubleAnchorReceipt`: the database record and its chain anchor are produced together or neither exists. This eliminates the possibility of a record existing in the database without a corresponding chain anchor. The `KoreChain` subsystem owns this guarantee. (ISO 20022 governs the messaging standard for these records.)

2. **Merkle root construction and witness retention.** Once sufficient events accumulate, the `AnchorCompactor` in `KoreChain.Validators` batches them into a `MerkleRoot` — a single cryptographic commitment to all events in the window. The root is constructed per RFC 6962, using domain-separated leaf and internal node hashes. This means that altering any event after the root is committed changes the root hash, making the alteration immediately detectable.

3. **ChainWitness quorum.** After the root is committed, a minimum of 3-of-5 independent `ChainWitness` observers co-sign it. No single entity may control the attestation process. The `WitnessLedger` records every co-signature permanently. This independence requirement satisfies the Basel Committee's standard for independent verification of cryptoasset records.

4. **Inclusion and exclusion proofs.** For any event, the `ForensicReplayKit` can regenerate a Merkle path (per RFC 6962) proving that the event is included in a committed root. This `InclusionProof` can be verified by any party with the root hash, without needing access to the full dataset. Conversely, an `ExclusionProof` can prove that a claimed event is not in the root. Both proofs are sovereign evidence.

5. **Proof retention and the `HashChainLedger`.** Events are entered in the `HashChainLedger` in order, with each entry carrying the SHA-256 hash of its predecessor (NIST SP 800-107 compliance). This back-link chain means that retrospective alteration of any entry invalidates all subsequent entries. The chain is retained for a minimum of 7 years (2555 days) per the `ProofRetentionPolicy`.

6. **Regulatory audit survival.** A formal regulatory audit would proceed via `ForensicReplayKit` (under Sovereign Auditor authorisation) replaying the entire chain from first principles. A `chain_integrity=true` result with `gaps_detected=0` and `proof_regeneration_rate=100%` demonstrates that the chain has not been altered since it was committed. The `AuditBundleEnvelope` provides the regulator with a LICK-signed, witness-co-signed delivery bundle meeting the ISO 20022 periodic reporting obligation and the ISO/IEC 27037 chain-of-custody standard.

**Mark distribution:** Six sovereign pillars correctly stated (12 marks); three subsystem roles correctly described (15 marks); `MerkleRoot` construction and RFC 6962 citation (10 marks); `ChainWitness` independence and Basel Committee citation (10 marks); `HashChainLedger` and NIST SP 800-107 citation (7 marks); regulatory audit survival and `ForensicReplayKit` (6 marks). Total: 60 marks.

---

## Document Control

| Field | Value |
|-------|-------|
| Document reference | KN-CM-DLT-DAP-P-004 |
| Credential | KN-P-DLT-DAP |
| Track | KoreChain-DLT / Double Anchor & Proofs |
| Tier | Practitioner |
| Total marks | 200 |
| Pass mark | 140 (70%) |
| Time allowed | 3 hours |
| Distribution | Enrolled candidates and credentialled faculty |
| Classification | Sovereign Institutional — Restricted |

*Issued under Bond of Honour.*
