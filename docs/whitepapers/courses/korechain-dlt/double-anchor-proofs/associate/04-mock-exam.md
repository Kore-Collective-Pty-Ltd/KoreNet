# KoreChain-DLT — Double Anchor & Proofs — Associate
## 04 · Mock Examination

**Credential reference:** `KN-CM-DLT-DAP-A-001`
**Classification:** Internal — Restricted to enrolled candidates and credentialled faculty
**Version:** 1.0
**Permitted materials:** None. This is a closed-book examination.

---

## Examination Instructions

This mock examination mirrors the structure and difficulty of the `KN-A-DLT-DAP` written examination. The written examination constitutes 60% of the overall credential mark. Candidates should complete this mock under examination conditions: no notes, no references, and within the time limits stated.

| Section | Type | Questions | Marks | Time budget |
|---|---|---|---|---|
| A | Multiple-choice and short-answer | 20 | 40 marks | 45 minutes |
| B | Scenario analysis | 3 scenarios | 30 marks | 45 minutes |
| C | Artefact inspection | 3 inspections | 20 marks | 30 minutes |
| D | Essay | 1 question | 10 marks | 20 minutes |
| **Total** | | | **100 marks** | **140 minutes** |

Pass mark: 65. Distinction: 80. High Distinction: 90.

---

## Section A — Multiple-Choice and Short-Answer Questions (40 marks)

*Each question is worth 2 marks. Model answers are provided after all questions.*

**A.01.** What is the sovereign-defined SLO for a single-record write anchor in the KoreChain-DLT corridor?

**A.02.** A `DoubleAnchorReceipt` is returned with `state_code = 5`. What does this state code represent, and what action must the operator take?

**A.03.** Name the two outputs of a successful `AnchorCompactor` batch.

**A.04.** What is the minimum `ChainWitness` quorum required to certify a `MerkleRoot` for use as independent sovereign evidence?

**A.05.** Define the term "inclusion proof" as used in the KoreChain-DLT double-anchor model.

**A.06.** A candidate states: "An exclusion proof certifies that a record was deliberately excluded from a batch by the operator." Is this statement correct? Explain your answer.

**A.07.** What is the LICK-floor cryptographic method for the KoreChain-DLT corridor?

**A.08.** State the retention floor for all proofs governed by `ProofRetentionPolicy`.

**A.09.** What result code must `ForensicReplayKit` return for a proof to be considered certified?

**A.10.** A `ProofRevocation` has been initiated with `state: PENDING_SA_COUNTERSIG`. The operator decides to close the revocation without obtaining a Sovereign Auditor countersignature because the audit window has closed. Is this action permissible? State the sovereign doctrine that governs your answer.

**A.11.** Name the six Sovereign Pillars of the KoreChain-DLT Double Anchor & Proofs track. Brief labels are sufficient.

**A.12.** What is the significance of `ProofRetentionPolicy` re-attestation at 24-month intervals?

**A.13.** A `HashChainLedger` integrity check returns `breaks_found: 2`. What is the required response?

**A.14.** What is the maximum time allowed for a batch compaction to complete under the sovereign SLO?

**A.15.** Define "Bond of Honour continuous posture" in the context of the KoreChain-DLT Associate.

**A.16.** What regulatory standard governs the minimum approved hash algorithm for KoreChain-DLT operations?

**A.17.** An operator discovers that a proof was generated using SHA-1. What is the immediate required action?

**A.18.** What is an `AuditBundleEnvelope` and what artefacts must it contain at minimum?

**A.19.** State the KoreChain external anchor cadence.

**A.20.** A corridor audit reveals that a `DoubleAnchorReceipt` with `state_code = 1` has `anchor_pending = true` after 2 hours. What sovereign case must be raised, and why?

---

## Section A — Model Answers

**A.01.** 90 seconds. Any single-record write that does not receive an anchor confirmation within 90 seconds is a sovereign SLO breach and must trigger a `CASE_OPEN` in the Sentinel dashboard.

**A.02.** `state_code = 5` represents the `STUCK` state. The record has been accepted but its anchor has stalled and automatic retry has not resolved the condition. The operator must raise a `CASE_OPEN` in Sentinel immediately, must not use the record in any downstream operation, and must escalate to the corridor coordinator. The record must not be used as sovereign evidence while in `STUCK` state.

**A.03.** (1) A new `MerkleRoot` for the batch. (2) A `WitnessLedger` entry recording the root and the `ChainWitness` quorum signatures. The external chain anchor transaction is a consequence of compaction but not an "output" of the compactor itself; full marks require the MerkleRoot and WitnessLedger entry.

**A.04.** Three of five (`3-of-5`). A root signed by fewer than three witnesses cannot be used as independent sovereign evidence.

**A.05.** An inclusion proof is a cryptographic Merkle-path proof that confirms a specific record's payload hash is present as a leaf within a given `MerkleRoot`. The proof provides the Merkle path from the leaf to the root, allowing any verifier to recompute the root and confirm the match without access to the full dataset.

**A.06.** Incorrect. An exclusion proof does not certify deliberate exclusion by the operator; it certifies the absence of a given payload hash from a specific batch by demonstrating the sorted boundary around the absent hash. The proof carries no information about intent; it is a mathematical assertion of non-membership.

**A.07.** HMAC-SHA256. Any cryptographic method below HMAC-SHA256 is rejected by the corridor with HTTP 401.

**A.08.** Seven years. No proof governed by `ProofRetentionPolicy` may be deleted, invalidated, or made unavailable within the seven-year floor from its creation timestamp.

**A.09.** `REPLAY_VERIFIED`. Any other result — including `REPLAY_FAILED`, `PROOF_REVOKED`, or `CHAIN_BREAK` — means the proof is not certified and must not be used as sovereign evidence.

**A.10.** Not permissible. Sovereign doctrine requires that all `ProofRevocation` records include a Sovereign Auditor countersignature before the revocation is considered complete. The closure of an audit window is not a waiver. The operator must contact the Sovereign Auditor through emergency escalation channels if the audit window has closed. Closing the revocation unilaterally is a Bond of Honour breach.

**A.11.** (1) Atomic double anchor. (2) Merkle root construction and witness retention. (3) Inclusion/exclusion proof production and verification. (4) Proof retention, rotation, and revocation. (5) Evidence survival under board, regulator, and sovereign-auditor scrutiny. (6) Audit-chain integrity under institutional review.

**A.12.** `ProofRetentionPolicy` re-attestation at 24 months confirms that the policy is still actively monitored, the corridor remains responsible for the retained proofs, and the retention infrastructure has not been decommissioned. An unrenewed policy after 24 months triggers a Registrar written warning; after a second missed attestation, delivery is halted until renewal is confirmed.

**A.13.** `breaks_found: 2` is a sovereign evidence integrity failure. The operator must immediately raise `CASE_ELEVATED` in Sentinel, notify the Sovereign Auditor, suspend all new writes against the affected corridor segment, and preserve the chain-check output as evidence. No record anchored within or after the break points may be used as sovereign evidence until the chain is repaired and re-verified.

**A.14.** 300 seconds. Any batch compaction that does not complete within 300 seconds is a sovereign SLO breach and must trigger a `CASE_OPEN` on the corridor coordinator.

**A.15.** Bond of Honour continuous posture means the operator is at all times obligated to disclose deviations from sovereign doctrine, to escalate evidence failures without delay, and to refrain from using records whose sovereign status is uncertain. The obligation is not suspended outside business hours, during system incidents, or under commercial pressure. "Continuous" means there is no permitted gap in the posture.

**A.16.** NIST SP 800-107. The sovereign doctrine adopts the NIST approved hash function standard as the minimum baseline; corridors must not operate below SHA-256.

**A.17.** Immediate actions: (1) Do not use any proof generated with SHA-1 as sovereign evidence. (2) Raise `CASE_OPEN` in Sentinel referencing the deprecated hash. (3) Notify the corridor coordinator and Sovereign Auditor. (4) Identify all records in the same batch that were processed with SHA-1. (5) Initiate re-hashing under SHA-256 and re-anchor the affected batch. The SHA-1 records must be treated as non-certified until re-anchored and re-verified under an approved algorithm.

**A.18.** An `AuditBundleEnvelope` is the formally assembled package of sovereign evidence for a given operation, compaction, or dispute period. Minimum required artefacts: (1) The `DoubleAnchorReceipt` for the anchor operation. (2) The `InclusionProof` or `ExclusionProof` for each record in scope. (3) The `WitnessLedger` attestation for the relevant `MerkleRoot`. (4) The `ProofRetentionPolicy` record confirming retention obligations. (5) The `AuditBundleEnvelope` header signed by the transmitting operator under their LICK identity.

**A.19.** 15 minutes. KoreChain produces an external anchor every 15 minutes. A corridor that goes more than 15 minutes without a KoreChain anchor event must trigger a Sentinel alert.

**A.20.** The sovereign case to raise is `CASE_ELEVATED`. The SLO for a single-record write anchor is 90 seconds. A record still pending at 2 hours has breached the SLO by a significant margin and has exceeded the auto-retry window (three re-queue attempts at approximately 45-second intervals). At the third failed re-queue, the record should have transitioned to `anchor_failed`; a record still showing `anchor_pending = true` at 2 hours indicates a monitoring or state management failure. `CASE_ELEVATED` triggers Sovereign Auditor intervention. The record must not be used in any downstream operation.

---

## Section B — Scenario Analysis (30 marks)

*Each scenario is worth 10 marks. Mark allocations for sub-questions are shown.*

### B.01 — SLO Breach and Evidence Preservation (10 marks)

At 09:00 UTC, Operator Themba writes a `DoubleAnchorReceipt` for a high-value settlement record (`payload_uuid: A1B2C3D4...`). At 09:01:32 UTC — 92 seconds after the write — the anchor confirmation has not arrived. Operator Themba is under time pressure from a client to confirm the settlement.

(a) State the sovereign obligation that applies at exactly 09:01:30 UTC. (2 marks)

(b) Operator Themba decides to confirm the settlement to the client verbally, intending to resolve the anchor later. Identify the Bond of Honour breach and its consequences. (3 marks)

(c) List the precise steps Operator Themba should have taken between 09:01:30 UTC and 09:02:30 UTC. (3 marks)

(d) At 09:04:00 UTC the anchor confirmation finally arrives. Is the record now sovereign evidence? Explain your reasoning. (2 marks)

**Model Answer — B.01**

(a) At 09:01:30 UTC, the 90-second SLO has been breached. The sovereign obligation is: (1) Open a `CASE_OPEN` in Sentinel immediately. (2) The record must not be used in any downstream operation — including verbal confirmation to a counterparty. The SLO breach triggers Sentinel monitoring and requires documentation in the operator's Evidence Journal. (2 marks)

(b) Bond of Honour breach: Operator Themba has used a record whose sovereign status is uncertain (anchor still pending, SLO breached) to confirm a settlement, giving the counterparty a representation that is not supported by sovereign evidence. This is a direct breach of the continuous Bond of Honour posture: specifically, the obligation to refrain from using records whose sovereign status is uncertain. Consequences: (1) The verbal confirmation has no sovereign backing and exposes the corridor to legal liability if the anchor later fails. (2) Themba must disclose the breach to the corridor coordinator and Sovereign Auditor immediately. (3) Disciplinary proceedings under the Bond of Honour framework may follow. (3 marks)

(c) Steps between 09:01:30 and 09:02:30 UTC: (1) Open `CASE_OPEN` in Sentinel referencing `receipt_id` and `payload_uuid: A1B2C3D4...`. (2) Record the SLO breach in the Evidence Journal with timestamp. (3) Notify the corridor coordinator of the breach. (4) Check the anchor queue for any error status. (5) Do not confirm the settlement to the client. (6) Inform the client that confirmation is delayed pending sovereign anchor completion. (3 marks)

(d) The anchor confirmation at 09:04:00 UTC means the record is now anchored and `anchor_pending` is `false`. However, the record is not immediately clean sovereign evidence. Because a `CASE_OPEN` was (should have been) raised, the Sovereign Auditor must review the case. The case must be resolved before the record can be released for downstream use. If Themba did not raise a CASE_OPEN, the record remains in an unresolved state and the corridor is required to open the case retroactively. Late anchor confirmation does not automatically close a CASE_OPEN; the Sovereign Auditor must explicitly close it. (2 marks)

---

### B.02 — ChainWitness Quorum Failure (10 marks)

During a scheduled `AnchorCompactor` run, the `WitnessLedger` returns an error: `quorum_met: false, online_count: 2, total_count: 5`. The compaction has already produced a `MerkleRoot` locally but the root has not yet been signed by any witness.

(a) May the locally produced `MerkleRoot` be used as sovereign evidence without witness signatures? (2 marks)

(b) State the sovereign doctrine that governs the minimum quorum requirement and name its source. (2 marks)

(c) What action must the corridor coordinator take immediately? List the steps in order. (3 marks)

(d) Two witnesses come back online 40 minutes later, bringing the pool to 4 of 5. The compaction is retried and the root is signed by 4 witnesses. Is the root now certifiable? (3 marks)

**Model Answer — B.02**

(a) No. A `MerkleRoot` without any `ChainWitness` signatures is a locally computed value only. It has no sovereign attestation and cannot be used as independent evidence. A minimum of 3-of-5 witness signatures is required before the root has evidential standing. (2 marks)

(b) The sovereign doctrine is the KoreChain.Validators quorum requirement: "A minimum of three independent `ChainWitness` nodes must sign each `MerkleRoot` before it may be used as sovereign evidence." Source: KoreChain-DLT sovereign doctrine, Pillar 2 (Merkle root construction and witness retention). (2 marks)

(c) Immediate steps for the corridor coordinator: (1) Halt any downstream operations that depend on the unconfirmed root. (2) Raise `CASE_OPEN` in Sentinel for the quorum failure, referencing the compaction ID. (3) Notify the Sovereign Auditor that a compaction root is pending and unattested. (4) Investigate the two offline witnesses: determine whether the failure is a network partition, a hardware failure, or a key management issue. (5) Document the incident start time and all investigation steps in the Evidence Journal. (6) Do not discard the locally produced root — it must be preserved for when quorum is restored. (3 marks)

(d) The root is certifiable once the retried compaction produces a root signed by 4 witnesses, provided: (1) The retried root is identical to the locally produced root from the failed run (same input records, same hash algorithm). (2) The `ForensicReplayKit` verification returns `REPLAY_VERIFIED` for the newly signed root. (3) The `CASE_OPEN` from the quorum failure is reviewed by the Sovereign Auditor and resolved. A root signed by 4 witnesses meets the quorum threshold. However, the 40-minute gap between the original compaction and the re-signing must be documented and the Sovereign Auditor must confirm that no records were written to the corridor during the gap that should be included in the compaction. (3 marks)

---

### B.03 — ProofRevocation and Dispute (10 marks)

An external audit reveals that a `DoubleAnchorReceipt` (`receipt_id: XYZ`) was produced during a period when the corridor's `ChainWitness` pool had only 2 active witnesses. The receipt's inclusion proof has been used in a counterparty dispute. The corridor legal team has asked the operations team to revoke the proof to protect the corridor from liability.

(a) State the first question the operations team must answer before initiating any revocation. (2 marks)

(b) The operations team concludes that the proof should be revoked. Describe the complete revocation procedure. (4 marks)

(c) The counterparty's legal team argues that the revocation itself proves the corridor was acting in bad faith. How should the corridor's Sovereign Auditor respond to this argument? (2 marks)

(d) Following revocation, the counterparty requests a replacement proof. Under what condition may a replacement be issued? (2 marks)

**Model Answer — B.03**

(a) The first question is whether the `MerkleRoot` underlying the inclusion proof was signed by at least 3 witnesses at the time of compaction. If the root was signed by fewer than 3 witnesses, the proof did not meet the sovereign evidential standard when it was issued — in which case the proof was defective from issuance and revocation is the correct response. If the root was signed by 3 or more witnesses and only retrospectively discovered to have been during a period of pool degradation, the analysis is more nuanced and requires Sovereign Auditor review before any revocation is initiated. The operations team must not initiate revocation until this question is answered. (2 marks)

(b) Complete revocation procedure: (1) Initiate revocation via the Fabric.Data API: `POST /api/v1/revocations` with `proof_id`, `revocation_reason`, and `initiated_by`. (2) Confirm the revocation transitions to `PENDING_SA_COUNTERSIG`. (3) Present the revocation record and supporting evidence to the Sovereign Auditor. (4) The Sovereign Auditor reviews the circumstances and, if satisfied, applies a countersignature: `PATCH /api/v1/revocations/{id}/countersign` with `sa_sig`. (5) Confirm the revocation state is now `REVOKED`. (6) Run `ForensicReplayKit` against the revoked proof to confirm the result is `PROOF_REVOKED`. (7) Record the full revocation trail in the `DisputeResolutionPack` and the `AuditBundleEnvelope`. (8) Notify all parties who held a copy of the now-revoked proof. (4 marks)

(c) The Sovereign Auditor's response: Revocation is a sovereign process designed to maintain the integrity of the evidence corpus. A revocation initiated under the proper procedure — with Sovereign Auditor countersignature — demonstrates the opposite of bad faith: it demonstrates that the corridor operates under a transparent evidential governance framework that proactively corrects defective proofs. The counterparty's argument confuses evidence governance with liability admission. The existence of a revocation process is mandated by sovereign doctrine precisely to protect the integrity of the wider evidence ecosystem; corridors that never revoke anything would be more suspicious, not less. The Sovereign Auditor should make available the full revocation record, including the countersignature and the reasoning, as evidence of proper governance. (2 marks)

(d) A replacement proof may be issued only if a valid `MerkleRoot` exists for the compaction batch that included `receipt_id: XYZ` and that root was signed by at least 3 witnesses. The replacement proof is generated as a new inclusion proof against the valid root and must be verified by `ForensicReplayKit` returning `REPLAY_VERIFIED`. The replacement must reference the revocation record of the original proof so that the chain of custody is documented. If no valid root exists for the batch, no replacement proof can be issued. (2 marks)

---

## Section C — Artefact Inspections (20 marks)

*Each inspection is worth approximately 7 marks. Review the artefact excerpt and answer all questions.*

### C.01 — DoubleAnchorReceipt Inspection (7 marks)

```json
{
  "receipt_id": "dap-receipt-0019-A",
  "state_code": 1,
  "anchor_pending": true,
  "anchor_tx_id": null,
  "created_at": "2025-04-12T11:02:00.000Z",
  "slo_deadline": "2025-04-12T11:03:30.000Z",
  "payload_uuid": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "payload_hash": "sha256:9f86d081884c7d659a2feaa0c55ad015...",
  "lick_method": "hmac-sha256"
}
```

Current time: `2025-04-12T11:06:00.000Z`

(a) What is the status of this receipt at the current time? (2 marks)

(b) Identify two sovereign obligations that have been breached. (2 marks)

(c) What is the correct current `state_code` for this receipt? (1 mark)

(d) What action must the operator take immediately upon reviewing this artefact? (2 marks)

**Model Answer — C.01**

(a) The receipt is at `current_time - created_at = 4 minutes` since creation. The `slo_deadline` was `11:03:30.000Z` — 3 minutes 30 seconds after creation. Current time is `11:06:00Z`, which is 2 minutes 30 seconds after the SLO deadline. The anchor is still pending (`anchor_pending: true`, `anchor_tx_id: null`). This record has breached the 90-second SLO by 150 seconds. (2 marks)

(b) Two sovereign obligations breached: (1) The 90-second write anchor SLO has been breached — no anchor confirmation within the required window. (2) No `CASE_OPEN` appears to have been raised in Sentinel (the artefact shows no sentinel reference, and the record is still in `state_code: 1` when it should have escalated to `anchor_failed` after three failed re-queue attempts). (2 marks)

(c) Given that automatic re-queue attempts should have run between `11:03:30Z` and approximately `11:05:15Z` (three attempts at 45-second intervals), the correct state at `11:06:00Z` is `anchor_failed` (not a `state_code` integer — this is a terminal anchor failure state). The `state_code` should remain `1` (ACCEPTED) but `anchor_status` should be `anchor_failed` per the failure model. Full marks for correctly identifying `anchor_failed` as the expected status. (1 mark)

(d) Immediate actions: (1) Open `CASE_ELEVATED` in Sentinel (the SLO breach is now severe — 150 seconds over deadline). (2) Record the artefact review timestamp in the Evidence Journal. (3) Notify the Sovereign Auditor. (4) Do not use the record in any downstream operation. (5) Investigate why the state transition to `anchor_failed` did not occur and whether the monitoring system failed. (2 marks)

---

### C.02 — MerkleRoot and WitnessLedger Entry Inspection (7 marks)

```json
{
  "root_hash": "sha256:ab12cd34ef56...",
  "compaction_id": "comp-20250412-0042",
  "leaf_count": 847,
  "algorithm": "sha1",
  "attested_at": "2025-04-12T10:45:00.000Z",
  "witness_signatures": [
    { "witness_id": "WIT-01", "sig": "rsa3072:AA...", "method": "rsa-3072" },
    { "witness_id": "WIT-03", "sig": "hmac256:BB...", "method": "hmac-sha256" }
  ],
  "quorum_met": false,
  "chain_anchor_tx": "ktx:0xDEADBEEF..."
}
```

(a) Identify all sovereign compliance failures in this artefact. (4 marks)

(b) May any proof generated from this `MerkleRoot` be used as sovereign evidence? Explain. (3 marks)

**Model Answer — C.02**

(a) Four compliance failures: (1) **Deprecated hash algorithm.** `algorithm: "sha1"` is deprecated under NIST SP 800-107 and sovereign doctrine. SHA-1 is not an approved algorithm; all hashing must be at SHA-256 minimum. This root is algorithmically invalid. (2) **Quorum not met.** `quorum_met: false` — only 2 witness signatures are present (`WIT-01` and `WIT-03`). The sovereign minimum is 3-of-5. (3) **Sub-LICK-floor witness signature.** `WIT-01` uses `rsa-3072`. While this is not below the LICK floor for witnesses specifically, it is below the LICK-ceiling (RSA-4096 + HSM). Faculty note: `rsa-3072` is marginally acceptable depending on corridor policy; however `sha1` root hash is an absolute disqualifier. (4) **`quorum_met` field is explicitly `false`.** The system correctly reports the quorum failure; the failure is that the compaction was allowed to complete and produce a root rather than being held until quorum was met. (4 marks: 1 per failure, up to 4)

(b) No. Any proof generated from this `MerkleRoot` is invalid on two independent grounds: (1) The root hash was computed using SHA-1, which is deprecated. The hash cannot be trusted as a secure commitment. (2) The quorum was not met — the root carries only 2 witness signatures, below the 3-of-5 sovereign minimum. A proof is only as strong as the root it is anchored to. Both defects independently disqualify the root; combined they make any proof from this root non-certifiable. All proofs generated from this compaction must be revoked and the batch must be recompacted using SHA-256 with at least 3 witness signatures. (3 marks)

---

### C.03 — ProofRevocation Record Inspection (6 marks)

```json
{
  "revocation_id": "rev-0099-lab",
  "proof_id": "proof-0019-A",
  "revocation_reason": "operational-error",
  "initiated_by": "operator-themba",
  "initiated_at": "2025-04-12T14:00:00.000Z",
  "state": "REVOKED",
  "sa_countersig": null,
  "sa_countersig_at": null,
  "completed_by": "operator-themba"
}
```

(a) Identify the critical sovereign compliance failure in this artefact. (2 marks)

(b) What is the correct state of this revocation record under sovereign doctrine? (2 marks)

(c) What action must the Sovereign Auditor take upon discovering this record? (2 marks)

**Model Answer — C.03**

(a) The critical failure is that the revocation has been marked `REVOKED` and `completed_by: operator-themba` without a Sovereign Auditor countersignature (`sa_countersig: null`, `sa_countersig_at: null`). Sovereign doctrine requires that all `ProofRevocation` records include a Sovereign Auditor countersignature before the state may advance to `REVOKED`. Operator Themba has self-completed a revocation, which is a direct Bond of Honour breach. (2 marks)

(b) The correct state is `PENDING_SA_COUNTERSIG`. The revocation may not progress beyond this state without the Sovereign Auditor countersignature. The record as it stands is procedurally invalid; the `REVOKED` state must be reversed to `PENDING_SA_COUNTERSIG` pending investigation. (2 marks)

(c) The Sovereign Auditor must: (1) Place a hold on the `proof_id: proof-0019-A` — no downstream use of this proof is permissible until the revocation is properly adjudicated. (2) Open a Bond of Honour investigation against `operator-themba` for self-completing a revocation without authorisation. (3) Review the circumstances of the original revocation request to determine whether revocation was justified. (4) If revocation is warranted, apply the Sovereign Auditor countersignature. (5) If revocation was not warranted, reverse the record to its pre-revocation state. (6) Document the full investigation trail. (2 marks)

---

## Section D — Essay Question (10 marks)

**D.01.** The Kore Nation KoreChain-DLT Double Anchor & Proofs track rests on the assertion that sovereign evidence must survive Board, regulator, and sovereign-auditor scrutiny. Drawing on all six Sovereign Pillars and at least three regulatory frameworks, write an essay in which you argue that the double-anchor model, when operated in full compliance with sovereign doctrine, produces evidence of the highest institutional quality. Your essay must address: (a) why a single anchor is insufficient; (b) the role of the `ChainWitness` quorum; (c) the interdependence of proof production and proof retention; (d) the consequence of a single compliance gap for the entire evidence corpus.

**Model Answer — D.01**

**Introduction.** The double-anchor model exists because a single record in a database, however well-maintained, cannot independently verify its own integrity to a third-party regulator. The KoreChain-DLT Double Anchor & Proofs framework resolves this limitation by requiring every sovereign record to be anchored simultaneously in a PostgreSQL database (governed by the KoreNet Fabric.Data layer) and on the KoreChain distributed ledger, producing a `DoubleAnchorReceipt` that binds the two anchors into a single atomic evidence artefact.

**Why a single anchor is insufficient.** A database record proves what the corridor's own system says it stores; it does not prove that the content has not been altered by a privileged database operator, a system failure, or a deliberate tampering event after the fact. The chain anchor provides an external, independently verifiable commitment: the `anchor_tx_id` records the payload hash on a ledger that no single operator controls. ISO 20022 requires that payment records be reproducible and auditable; the RFC 6962 certificate transparency model (which informs the KoreChain proof architecture) demonstrates that externally anchored commitments are required before evidence becomes independently verifiable. A single anchor leaves the evidence entirely within the corridor's internal custody; a double anchor places a commitment beyond any single party's ability to alter undetected.

**The role of the ChainWitness quorum.** The `ChainWitness` quorum — minimum 3-of-5 independent witnesses — addresses the weakness of any single external anchor provider. A chain anchor signed by a single node could be colluded upon; three independent nodes, operating under separate key material and infrastructure, provide a Byzantine-fault-tolerant commitment that matches the institutional rigour expected by Basel Committee cryptoasset prudential treatment requirements. The quorum requirement also ensures that the `MerkleRoot` — the canonical digest of all records in a compaction batch — is signed by entities who have independently verified its correctness. An unwitnessed root is a local computation; a 3-of-5 witnessed root is a sovereign attestation.

**The interdependence of proof production and proof retention.** A proof has no value if it does not exist when needed. The `ProofRetentionPolicy` framework enforces a 7-year retention floor precisely because regulatory audits, Board reviews, and litigation may arise years after the original transaction. ISO/IEC 27037 requires that digital evidence be preserved in a manner that ensures its authenticity and integrity; a proof that is deleted, allowed to expire, or held under a deprecated cryptographic standard fails this requirement even if it was correctly produced. The 24-month re-attestation cycle for `ProofRetentionPolicy` records ensures that the corridor remains actively responsible for its evidence corpus rather than allowing retention obligations to lapse silently. Proof production without proof retention is operationally complete but sovereignly defective; the two pillars are inseparable.

**The consequence of a single compliance gap.** The sixth Sovereign Pillar — audit-chain integrity under institutional review — asserts that the evidence corpus is only as strong as its weakest link. A single `DoubleAnchorReceipt` produced during a period when the `ChainWitness` quorum was below 3 contaminates the MerkleRoot that committed that batch; all inclusion and exclusion proofs derived from that root are rendered non-certifiable. A single proof produced with a deprecated hash algorithm (MD5 or SHA-1) under NIST SP 800-107 cannot be trusted as a cryptographic commitment, regardless of how correct the surrounding records are. A single `ProofRevocation` completed without a Sovereign Auditor countersignature undermines the governance framework for all revocations, because it demonstrates that the safeguard can be bypassed. The lesson is that compliance gaps are not isolated; they propagate through the evidence corpus and may retroactively undermine records that were themselves correctly produced.

**Conclusion.** The double-anchor model, when operated in full compliance with all six Sovereign Pillars and the regulatory frameworks cited above, produces evidence that is simultaneously database-verified, chain-anchored, Merkle-committed, quorum-witnessed, proof-enabled, retention-governed, and revocation-governed under Sovereign Auditor oversight. No single failure mode can simultaneously corrupt all six layers. This multi-layer architecture is why the KoreChain-DLT double-anchor model can credibly assert that its evidence will survive Board, regulator, and sovereign-auditor scrutiny.

---

_End of KoreChain-DLT — Double Anchor & Proofs — Associate Mock Examination_

*Credential reference: KN-CM-DLT-DAP-A-001. Track: KoreChain-DLT Double Anchor & Proofs. Tier: Associate. Artefact: 04 of 06.*

---

## Section E — Additional Practice Questions

*The following questions are provided for self-directed exam preparation. Model answers are provided. These questions are not part of the scored examination but reflect the type of challenge candidates should expect in the viva component.*

### E.01 (Short answer) — Doctrinal Assertions

State whether each of the following doctrinal assertions is true or false, and give one sentence of justification.

(i) A `DoubleAnchorReceipt` with `state_code = 1` and `anchor_pending = true` is sovereign evidence.

(ii) An `ExclusionProof` and an `InclusionProof` may both be valid for the same `payload_uuid` in the same compaction batch.

(iii) `ForensicReplayKit` must be run by the Sovereign Auditor; operators are not permitted to run it.

(iv) A `ProofRetentionPolicy` with a 5-year retention window is compliant with sovereign doctrine.

(v) The `AnchorCompactor` batches records continuously, with no fixed cadence.

**Model Answer — E.01**

(i) **False.** `state_code = 1` (ACCEPTED) and `anchor_pending = true` means the record has been accepted in the database but the chain anchor has not yet been confirmed. Until `anchor_pending` becomes `false` and `anchor_tx_id` is populated, the record is not complete sovereign evidence. It has only half of the required double anchor.

(ii) **False.** Inclusion and exclusion are mutually exclusive for any given `payload_uuid` within a specific compaction batch. An inclusion proof certifies presence; an exclusion proof certifies absence. If both proofs could be valid simultaneously, the Merkle tree would be internally inconsistent. The `Fabric.Data` API enforces this constraint: a request for an inclusion proof returns HTTP 404 if the UUID is absent; a request for an exclusion proof is rejected if the UUID is present.

(iii) **False.** Operators at the Associate tier are required to run `ForensicReplayKit` as part of proof verification. The Sovereign Auditor also has the authority to run it, but it is not reserved to the Sovereign Auditor. Any operator with a valid LICK token scoped to the corridor may run verification against a proof. The key requirement is that the result be recorded in the Evidence Journal.

(iv) **False.** Sovereign doctrine establishes a 7-year retention floor for all proofs governed by `ProofRetentionPolicy`. A 5-year window is below the floor and is non-compliant. The policy would trigger a Registrar written warning and must be renewed to meet the 7-year minimum.

(v) **False.** The `AnchorCompactor` operates on a schedule aligned to the KoreChain external anchor cadence of 15 minutes. It does not compact continuously. Records written between compaction runs are held in the `anchor_pending` state until the next compaction run confirms them.

---

### E.02 (Scenario) — Bond of Honour Obligations Under Pressure

A senior trader at a corridor counterparty contacts the operations team directly and says: "I need the inclusion proof for settlement ref S-0091 right now — our compliance team is asking and I have no time." The operations team associate finds that the proof for S-0091 has not yet been generated because the compaction run that would include it has not completed — it is 12 minutes into the 300-second SLO window. The associate is concerned that generating the proof immediately (outside the normal compaction workflow) could circumvent controls. The senior trader becomes agitated and says: "Just give me something — a draft proof, anything."

(a) Identify the Bond of Honour obligation that applies to the associate in this situation. (2 marks)

(b) What should the associate say to the senior trader? (2 marks)

(c) May the associate produce a "draft proof" or partial evidence to satisfy the compliance request? (2 marks)

(d) What escalation path should the associate follow? (2 marks)

**Model Answer — E.02**

(a) Bond of Honour continuous posture — specifically the obligation not to use records or proofs whose sovereign status is uncertain, and the obligation not to give third parties representations about sovereign evidence that are not backed by a complete, certified proof. The associate may not produce, share, or imply the existence of certified evidence for a proof that does not yet exist. (2 marks)

(b) The associate should say, calmly and precisely: "The compaction run that will produce the inclusion proof for S-0091 is currently in progress within the 300-second SLO window. I cannot produce a certified proof until the compaction completes and the proof is verified by `ForensicReplayKit`. I estimate this will take approximately [remaining time]. I am not authorised to produce a partial or draft proof. If your compliance requirement is urgent, please contact our Sovereign Auditor, who can confirm the anticipated timeline." The associate must not speculate about the proof's content or pre-emptively share any data. (2 marks)

(c) No. A "draft proof" or partial evidence does not exist as a concept in the sovereign evidence framework. A proof is either certified (`REPLAY_VERIFIED`) or it is not a proof. Producing a document labelled "draft" that purports to show inclusion data before the compaction completes is a misrepresentation and a Bond of Honour breach. If the trader uses a draft proof as though it were certified evidence, the corridor faces legal and sovereign liability. (2 marks)

(d) Escalation path: (1) Inform the corridor coordinator that a counterparty is pressuring operations for unverified evidence. (2) The corridor coordinator contacts the Sovereign Auditor. (3) The Sovereign Auditor may, if appropriate, contact the counterparty directly to explain the evidential process and the expected timeline. (4) Record the pressure event in the Evidence Journal — the attempted use of commercial pressure to obtain non-certified evidence is itself a reportable incident under the Bond of Honour framework. (2 marks)

---

### E.03 (Short answer) — Regulatory Mapping

For each of the following regulatory frameworks, state one specific obligation it places on the KoreChain-DLT Double Anchor & Proofs operator at the Associate tier.

(i) ISO 20022

(ii) Basel Committee cryptoasset prudential treatment

(iii) NIST SP 800-107

(iv) RFC 6962

(v) ISO/IEC 27037

**Model Answer — E.03**

(i) **ISO 20022.** Payment records must be formatted and identifiable in a manner compatible with ISO 20022 data elements so that the `DoubleAnchorReceipt` can be traced to the underlying payment message when required by an auditor or regulator. The associate must ensure that `payload_uuid` values are correctly linked to ISO 20022 transaction references in the evidence bundle.

(ii) **Basel Committee cryptoasset prudential treatment.** The corridor's cryptoasset holdings and transactions must be supported by independently verifiable evidence that meets prudential capital standards. The associate must ensure that `ChainWitness` quorum meets the 3-of-5 threshold, because unwitnessed roots cannot satisfy the independence requirement for prudential evidence.

(iii) **NIST SP 800-107.** All cryptographic hash functions used in proof production must be at SHA-256 minimum. The associate must not use, accept, or pass on any proof computed with MD5 or SHA-1, and must raise a `CASE_OPEN` immediately upon discovering a deprecated hash in any artefact.

(iv) **RFC 6962 (Certificate Transparency).** The `MerkleRoot` structure and proof path format must be consistent with the certificate transparency log design so that proofs are independently verifiable by external auditors without corridor-supplied tooling. The associate must ensure that the Merkle paths in inclusion proofs are complete and correctly ordered.

(v) **ISO/IEC 27037.** Digital evidence must be preserved in a manner that maintains its authenticity and integrity from the moment of creation. The associate must ensure that all evidence artefacts stored in the `AuditBundleEnvelope` are in their original, unmodified form and that the Evidence Journal records a clear chain of custody from creation to transmission.

---

### E.04 (Scenario) — STUCK State Investigation

At 08:15 UTC, a `DoubleAnchorReceipt` transitions to `state_code = 5` (STUCK). The operator notes the following from the receipt:

- `receipt_id`: `stuck-0042`
- `state_code`: 5
- `anchor_pending`: true
- `anchor_tx_id`: null
- `requeue_attempts`: 3
- `last_requeue_at`: `2025-04-14T08:08:00.000Z`
- `corridor_id`: `korenet-lab`

(a) What does the STUCK state indicate about the anchor queue? (2 marks)

(b) List the immediate response steps in order. (3 marks)

(c) Who has authority to release a STUCK record for downstream use? (1 mark)

(d) What evidence must be preserved before any remediation is attempted? (2 marks)

**Model Answer — E.04**

(a) The STUCK state indicates that the anchor queue has received three requeue attempts and all three have failed. The queue is not processing the anchor payload for this receipt — this may indicate a network partition between the corridor and the KoreChain node, a queue backlog, an expired or invalid anchor payload, or a KoreChain node outage. The record is in a terminal re-queue failure state and requires manual investigation. (2 marks)

(b) Immediate response steps: (1) Open `CASE_ELEVATED` in Sentinel, referencing `receipt_id: stuck-0042` and the STUCK state timestamp. (2) Notify the Sovereign Auditor and the corridor coordinator. (3) Investigate the anchor queue: `GET /api/v1/anchor-queue/status` to determine whether other records are also stuck. (4) Preserve the receipt artefact as-is in the Evidence Journal — do not attempt to modify the receipt. (5) Do not use `stuck-0042` in any downstream operation. (3 marks)

(c) The Sovereign Auditor has authority to release a STUCK record for downstream use, after reviewing the investigation findings and issuing a written waiver. No operator — including corridor coordinators — may self-release a STUCK record. (1 mark)

(d) Evidence to preserve before remediation: (1) The receipt JSON in its current STUCK state. (2) The anchor queue status at the time of investigation. (3) The corridor's KoreChain anchor log for the period between the last successful anchor and the STUCK event. (4) The Sentinel `CASE_ELEVATED` record. This evidence is required for the Sovereign Auditor's review and must not be altered or deleted during the remediation process. (2 marks)

---

## Examiner Notes

The following guidance is provided to candidates on the standards the Board of Examiners applies during marking.

**Precision is rewarded.** Candidates who state exact values (90 seconds, 300 seconds, 3-of-5, 7 years, HMAC-SHA256) consistently demonstrate command of the sovereign doctrine constants. Candidates who approximate ("about 90 seconds") are penalised one mark per imprecision in Section A.

**Reasoning is required.** In Section B, stating the correct action without explaining the sovereign obligation that requires it earns half marks. The model is: state the obligation, state the action, state the consequence of non-compliance.

**Artefact analysis must be systematic.** In Section C, candidates who list only two compliance failures when four are present score 2 of 4 for part (a). The Board expects candidates to work through the artefact field by field, not to identify the most obvious problem and stop.

**The essay must integrate all six pillars.** A Section D essay that addresses only four of the six Sovereign Pillars earns at most 7 of 10 marks. The instruction "drawing on all six Sovereign Pillars" is a marking requirement, not a suggestion.

**Bond of Honour violations carry forward.** A candidate who demonstrates in Section B or C that they would take an action that constitutes a Bond of Honour breach (such as self-completing a revocation or confirming a settlement without anchor) will have marks deducted from the relevant sub-question and may face a flag in the viva record.

---

*End of KoreChain-DLT — Double Anchor & Proofs — Associate Mock Examination (including practice supplement).*

*Credential reference: KN-CM-DLT-DAP-A-001. Track: KoreChain-DLT Double Anchor & Proofs. Tier: Associate. Artefact: 04 of 06.*
