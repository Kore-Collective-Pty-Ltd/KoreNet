# KoreChain-DLT — Double Anchor & Proofs — Sovereign Auditor (KN-SA-DLT-DAP) — Mock Examination

## 1. Abstract

This is the closed-book mock examination for the KoreChain-DLT Double Anchor & Proofs Sovereign Auditor credential (`KN-SA-DLT-DAP`). The examination is sat under invigilated conditions. The Bond of Honour is recited by all candidates at the opening of the sitting. All answers must be written in the candidate's own words; evidence discipline and sovereign precision are assessed throughout.

The examination comprises four sections. Total available marks: 200. Pass mark: 150 (75%). Distinction: 180 (90%).

---

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

---

## 3. Examination Instructions

**Duration.** Three hours. No extensions.

**Section A — Short Answer (60 marks).** Twenty questions, three marks each. Answers must be precise; sovereign vocabulary is required. Partial credit is awarded where stated.

**Section B — Scenario Analysis (70 marks).** Three scenarios, each with structured sub-questions. Candidates must identify sovereign evidence issues, classify findings, produce audit statements, and apply regulatory anchors. Mark allocations are stated per sub-question.

**Section C — Artefact Inspection (30 marks).** Three artefact records are presented. Candidates must inspect, assess compliance, and produce audit findings. Ten marks per artefact.

**Section D — Essay (40 marks).** One essay of 600–900 words. Candidates must demonstrate doctrinal command of the Double Anchor & Proofs track and its sovereign regulatory framework.

**Open materials.** None. This is a closed-book examination.

**Bond of Honour.** All answers are produced under Bond. Fabrication, plagiarism, or impersonation constitutes a Bond infraction and will be referred to the Board of Examiners without exception.

---

## 4. Section A — Short Answer Questions (60 marks)

*Three marks per question. Answer in complete sentences using sovereign vocabulary.*

**A.01.** What term identifies the atomic pair consisting of a database write and a blockchain anchor transaction emitted together as a single sovereign evidence record? State the module in which this construct resides.

**A.02.** A `MerkleRoot` record in `KoreChain.Validators` shows `anchor_tx_id=null` after 72 hours from batch close. State the name of the SLO that has been violated and identify the regulatory anchor under which this violation is assessed.

**A.03.** Define `InclusionProof` and name the module in the Double Anchor & Proofs track in which it is stored.

**A.04.** An `ExclusionProof` arrives at `KoreChain` before the `InclusionProof` for the same root has been committed. State which doctrinal pillar is violated and cite the regulatory standard that governs Merkle-tree sequence integrity.

**A.05.** State the minimum retention period mandated by `ProofRetentionPolicy` for all sovereign proof records. Identify the regulatory anchor from which this period is derived.

**A.06.** Define `ProofRevocation` and give the `state_code` integer and canonical name that identifies a revoked record.

**A.07.** Explain the function of `AnchorCompactor` in the Double Anchor & Proofs track. State the default compaction interval.

**A.08.** A `ChainWitness` record in `KoreChain.Validators` enters `state_code=5` (STUCK). What minimum quorum is required to authorise a Sovereign Intervention on this record?

**A.09.** State the difference between `InclusionProof` and `ExclusionProof` in one sentence each. These are distinct sovereign constructs; the answer must not conflate them.

**A.10.** Under which regulatory standard does the Bond of Honour obligation to maintain digital evidence integrity most directly fall? Cite the standard by its full designation.

**A.11.** A `HashChainLedger` operation in `PostgreSQL (Fabric.Data)` completes successfully; the corresponding `RootCommitSchedule` operation in `KoreChain` is rejected with `reason=validation_gap`. Name the failure mode and state the immediate sovereign audit response.

**A.12.** State the two cryptographic algorithms used by the LICK protocol to produce sovereign evidence integrity values. Give the algorithm name and key or output length for each.

**A.13.** A Sovereign Auditor discovers that an `AnchorCompactor` batch manifest lists 1,400 events but the corresponding `MerkleRoot` block in `KoreChain.Validators` contains only 1,399 leaf entries. Classify this finding and state why it is categorised at that severity.

**A.14.** State the Bond of Honour position governing the Sovereign Auditor's choice of opinion type when evidence is materially incomplete but insufficient to conclude systemic fraud.

**A.15.** Define `RootCommitSchedule` and identify its module.

**A.16.** An operator performs a `ProofRevocation` and updates `state_code=3` in `PostgreSQL (Fabric.Data)` but does not anchor the event on KoreChain (`anchor_tx_id=null`). State the sovereign evidence consequence and name the doctrinal pillar violated.

**A.17.** Identify the regulatory standard that specifically governs Merkle tree log integrity and certificate transparency patterns on which `InclusionProof` architecture is based.

**A.18.** A `ForensicReplayKit` replay of a completed audit block produces a reconstructed root hash that differs from the `ChainWitness` attested root by two bytes. State the finding classification and explain why a two-byte hash difference cannot be dismissed as insignificant.

**A.19.** Define `ChainWitness` and explain its role in sovereign evidence finality. State what status a `MerkleRoot` block has before `ChainWitness` attestation is received.

**A.20.** Under `ProofRetentionPolicy`, which event triggers the start of the 2,555-day retention clock for an `InclusionProof` record? Explain why the clock does not begin at the time of the database write.

---

## 5. Section B — Scenario Analysis (70 marks)

### B.01 — Eight Un-Anchored Merkle Roots (30 marks)

**Scenario.** During a quarterly systematic audit of `KoreChain.Validators` on corridor `double-anchor-proofs`, the Sovereign Auditor's evidence retrieval API returns 8 `MerkleRoot` records with `anchor_tx_id=null`. The records span a window of 4 to 12 calendar days prior to the audit date. The operator states that the `AnchorCompactor` service suffered a configuration fault on a specific date and was restored three days ago; no re-anchoring has yet been performed. The compaction SLO requires all batch root commits to be anchored on KoreChain within 15 minutes of batch close.

**Sub-questions.**

**(i) (8 marks).** Identify the SLO violation. For the oldest record (12 calendar days un-anchored), calculate the SLO overage in hours and minutes. State the regulatory anchor under which this SLO operates and cite the specific obligation it imposes on cryptoasset evidence.

**(ii) (12 marks).** Produce the formal audit finding for this scenario. The finding must include all of the following elements: finding title; severity classification from the Audit-Finding Severity Matrix; evidence basis naming the module, table, and field; the doctrinal pillar violated; the applicable regulatory anchor; and a four-step corrective action plan.

**(iii) (10 marks).** The operator proposes to re-anchor all 8 records using their original creation timestamps and to represent them to the Board of Examiners in a compliance submission as if they had been anchored within the SLO, with a brief footnote acknowledging the compaction fault. Assess this proposal from a Bond of Honour perspective. State precisely what the Sovereign Auditor must do in response.

---

### B.02 — Revocation Without Anchor (20 marks)

**Scenario.** A Sovereign Auditor inspecting the `ProofRevocation` workflow on corridor `double-anchor-proofs` finds a record in `PostgreSQL (Fabric.Data)` with `state_code=3` (CANCELLED) and a populated `revocation_reason` field. The record's `anchor_tx_id` is null: the revocation event was never anchored on KoreChain. `KoreChain.Validators` shows no corresponding state transition for the revoked proof. The operator asserts the revocation is effective because the local database record has been updated.

**Sub-questions.**

**(i) (8 marks).** Classify this finding using the Audit-Finding Severity Matrix. Justify the classification with specific reference to the sovereign evidence doctrine and the applicable doctrinal pillar.

**(ii) (12 marks).** Write the opening two paragraphs of a qualified opinion for this audit engagement. The opinion must identify the regulatory anchor, state the finding in precise terms, and set out what reliance may and may not be placed on the record in its current sovereign state.

---

### B.03 — ForensicReplayKit Hash Discrepancy (20 marks)

**Scenario.** A Sovereign Auditor runs a `ForensicReplayKit` replay on block `epoch=441` of corridor `double-anchor-proofs`. The replay produces a reconstructed root hash of `0xAF3C...9900`. The `ChainWitness` record for `epoch=441` in `KoreChain.Validators` shows an attested root of `0xAF3C...9911`. The final two bytes differ. The replay was executed against current `PostgreSQL (Fabric.Data)` records.

**Sub-questions.**

**(i) (10 marks).** Explain what the hash discrepancy indicates. Identify two plausible causes and, for each cause, state the specific evidence required to distinguish it from the other.

**(ii) (10 marks).** Write the complete audit finding entry for this discrepancy, including: finding title; severity; evidence basis naming specific records and field values; doctrinal pillar; regulatory anchor; and a minimum six-step escalation procedure.

---

## 6. Section C — Artefact Inspection (30 marks)

*Ten marks per artefact. Inspect the record and answer all sub-questions.*

### C.01 — `DoubleAnchorReceipt` Inspection (10 marks)

**Artefact.**

```json
{
  "receipt_id": "DAR-2024-11-15-00441",
  "corridor": "double-anchor-proofs",
  "event_type": "settlement",
  "db_write_ts": "2024-11-15T09:41:02.000Z",
  "chain_anchor_ts": "2024-11-15T09:41:47.000Z",
  "anchor_tx_id": "0x7c3f...a921",
  "state_code": 1,
  "lick_mac": "HMAC-SHA256:9f2c...b314",
  "created_by": "operator:alice@korenet.cloud",
  "anchor_delta_seconds": 45,
  "witness_ids": []
}
```

**(i) (3 marks).** Identify the two fields that a Sovereign Auditor must verify first to confirm this receipt is sovereign-complete, and state the verification criterion for each field.

**(ii) (4 marks).** The `witness_ids` array is empty. What is the sovereign evidence implication of absent witness attestation? State whether this receipt may be submitted as Board-grade evidence in its current state.

**(iii) (3 marks).** The `anchor_delta_seconds` value is 45 seconds. Is this within the KoreChain intra-operation SLO? State what the finding would be if this value were 1,800 seconds.

---

### C.02 — `ProofRetentionPolicy` Inspection (10 marks)

**Artefact.** *Audit date: 15 March 2024.*

```json
{
  "policy_id": "PRP-2024-01-01",
  "corridor": "double-anchor-proofs",
  "retention_days": 2555,
  "rotation_interval_days": 730,
  "revocation_grace_period_hours": 72,
  "last_attested": "2021-11-01T00:00:00Z",
  "next_attestation_due": "2023-11-01T00:00:00Z",
  "state_code": 1,
  "regulatory_anchor": "ISO/IEC 27037"
}
```

**(i) (4 marks).** Calculate whether the re-attestation schedule is current as at the audit date. State the number of days overdue, if applicable, and identify the sovereign consequence of operating under an overdue re-attestation.

**(ii) (3 marks).** Explain the sovereign significance of the `revocation_grace_period_hours` field. State what happens to a `ProofRevocation` initiated within this window versus one initiated after the window has closed.

**(iii) (3 marks).** The `state_code` is 1 (ACCEPTED). Is `state_code=1` alone sufficient evidence that this policy is operationally valid? Justify the answer with reference to the re-attestation finding above.

---

### C.03 — `AnchorCompactor` Log Inspection (10 marks)

**Artefact.** *Audit observation time: 11:30 on the same day as batch close.*

```json
{
  "compaction_id": "AC-2024-11-15-0900",
  "epoch": 440,
  "batch_start_ts": "2024-11-15T09:00:00Z",
  "batch_close_ts": "2024-11-15T09:15:00Z",
  "event_count": 1247,
  "merkle_root": "0x88a2...c411",
  "anchor_tx_id": null,
  "anchor_attempted_ts": null,
  "state_code": 0,
  "failure_reason": "validation_gap"
}
```

**(i) (4 marks).** Explain what `state_code=0` (REJECTED) combined with `failure_reason=validation_gap` indicates for this compaction run. Name the module responsible for the validation and state what a `validation_gap` typically implies in terms of the batch payload.

**(ii) (3 marks).** From batch close at 09:15 to audit observation at 11:30, this batch has been un-anchored for 2 hours 15 minutes (135 minutes). Calculate the SLO overage and state the finding severity.

**(iii) (3 marks).** Write the single-line audit finding that the Sovereign Auditor must enter in the formal audit dossier for this compaction record.

---

## 7. Section D — Essay (40 marks)

*Write a structured essay of 600–900 words. Answers shorter than 600 words will be penalised at the rate of 2 marks per 50 words below the minimum. Answers exceeding 900 words will not attract additional marks.*

**Essay question.** ISO/IEC 27037 establishes principles for the identification, collection, acquisition, and preservation of digital evidence. Examine the extent to which the Double Anchor & Proofs track's sovereign evidence architecture satisfies the requirements of ISO/IEC 27037 across the full evidence lifecycle, from event creation to seven-year retention. In your examination, refer specifically to `DoubleAnchorReceipt`, `MerkleRoot`, `ProofRetentionPolicy`, `ProofRevocation`, and `ForensicReplayKit`. Identify any gap between the current architecture and ISO/IEC 27037 requirements and propose the audit procedure that would detect such a gap in production.

---

## 8. Model Answers

*Model answers are provided for marking calibration. Faculty must not deviate from these without Lead Faculty authorisation. Partial credit guidance is noted where applicable.*

---

### Section A — Model Answers

**A.01.** `DoubleAnchorReceipt` — the atomic pair (DB write, chain anchor) emitted as a single sovereign evidence record by the `KoreChain` module. Full marks: name the concept, name the module. Partial (2): concept only.

**A.02.** The 15-minute KoreChain compaction anchoring SLO has been violated by approximately 71 hours 45 minutes. The regulatory anchor is the Basel Committee cryptoasset prudential treatment standard, which requires all cryptoasset evidence to be committed to a tamper-evident ledger within the stated SLO.

**A.03.** `InclusionProof` is the Merkle path that proves a specific leaf is a member of a committed root. It is stored in `PostgreSQL (Fabric.Data)`.

**A.04.** The sovereign state machine sequence rule is violated: `InclusionProof` must precede any `ExclusionProof` derived from the same root. The applicable regulatory standard is RFC 6962 (Certificate Transparency, Merkle tree patterns).

**A.05.** The minimum retention period is 2,555 days (seven years), mandated by `ProofRetentionPolicy` in `KoreChain.Validators`. The regulatory anchor is ISO/IEC 27037 (digital evidence handling).

**A.06.** `ProofRevocation` is the CANCELLED-state record that terminates a proof's sovereign lifecycle. The identifying `state_code` is 3 (CANCELLED).

**A.07.** `AnchorCompactor` batches pending sovereign events and commits them to KoreChain by producing a new `MerkleRoot` for each batch. The default compaction interval is 15 minutes.

**A.08.** A Board of Reliability quorum of 3-of-5 witnesses, countersigned by the Sovereign Auditor.

**A.09.** `InclusionProof` is the Merkle path that proves a specific leaf is a member of a committed root. `ExclusionProof` is the proof that a claimed leaf is absent from — not included in — a committed root.

**A.10.** ISO/IEC 27037 (digital evidence handling) — which establishes requirements for the identification, collection, acquisition, and preservation of digital evidence.

**A.11.** This is a cross-module atomicity failure (split state). The immediate sovereign audit response is to flag the `HashChainLedger` record as `cross_module_anomaly=true`, freeze all downstream evidence release from the accepted leg, and open a Sentinel incident with both records.

**A.12.** HMAC-SHA256 (256-bit output) for the message authentication code; RSA-4096 (4,096-bit key) for the envelope signature.

**A.13.** A leaf-count discrepancy — classified as Critical. A missing leaf means a production event was omitted from the anchor batch, potentially invalidating the integrity of the entire `MerkleRoot` block and all downstream `InclusionProof` and `ExclusionProof` derivations from it.

**A.14.** The Bond of Honour requires the Sovereign Auditor to issue a qualified opinion where material evidence gaps exist. Issuing a clean opinion on incomplete evidence is a Bond infraction; issuing an adverse opinion without sufficient evidence of systemic fraud overstates the finding. The qualified opinion is the correct instrument.

**A.15.** `RootCommitSchedule` is the governance calendar that defines the intervals at which `AnchorCompactor` must commit a new `MerkleRoot` to `KoreChain`. The default interval is 15 minutes. It resides in `KoreChain`.

**A.16.** The revocation is sovereign-incomplete. A `state_code=3` record in `PostgreSQL (Fabric.Data)` without a corresponding `anchor_tx_id` is inadmissible as sovereign evidence of revocation. The doctrinal pillar violated is: Atomic double-anchor — DB write and chain anchor as one receipt.

**A.17.** RFC 6962 (Certificate Transparency, Merkle tree patterns).

**A.18.** Critical — hash chain integrity violation. A two-byte hash difference cannot be dismissed because SHA-256 is collision-resistant at production scale; a difference in output almost certainly reflects a difference in input, indicating either post-anchoring record modification or compaction log truncation. Both possibilities require immediate investigation.

**A.19.** `ChainWitness` is the sovereign attestation record produced when the witness committee co-signs a `MerkleRoot` commitment, establishing the block as evidentially final. Before `ChainWitness` attestation is received, the `MerkleRoot` block is pending-final and must not be submitted as sovereign evidence in Board or regulatory proceedings.

**A.20.** The 2,555-day retention clock begins at the anchoring event — when `anchor_tx_id` is populated with a confirmed KoreChain transaction ID. The clock does not begin at DB write because a pre-anchor record is not sovereign-complete; retaining an inadmissible record does not satisfy the regulatory retention requirement under ISO/IEC 27037.

---

### Section B — Model Answers

#### B.01 — Model Answer

**(i)** The compaction anchoring SLO of 15 minutes has been violated. For the oldest record, un-anchored for 12 calendar days: (12 × 24 × 60) − 15 = 17,265 minutes overage (287 hours 45 minutes). The regulatory anchor is the Basel Committee cryptoasset prudential treatment standard. The specific obligation is that all cryptoasset evidence records must be anchored to a tamper-evident distributed ledger within the stated SLO; un-anchored records are not admissible as prudential evidence and expose the institution to a prudential capital treatment deficiency.

**(ii)**
- **Finding title.** `MerkleRoot` anchor gap — 8 records un-anchored beyond compaction SLO.
- **Severity.** Critical. Eight production `MerkleRoot` records in `KoreChain.Validators` (`merkle_root` table, field `anchor_tx_id`) have `anchor_tx_id=null`. The gap spans 4–12 calendar days, with maximum SLO overage of 17,265 minutes. Un-anchored `MerkleRoot` records are inadmissible as sovereign evidence and expose the institution to regulatory non-compliance.
- **Evidence basis.** `KoreChain.Validators`, table `merkle_root`, 8 records, `anchor_tx_id IS NULL`, `created_at` range [audit date minus 12 days, audit date minus 4 days].
- **Doctrinal pillar violated.** Merkle root construction and witness retention.
- **Regulatory anchor.** Basel Committee — cryptoasset prudential treatment.
- **Corrective action.** (1) Re-anchor all 8 records immediately via `AnchorCompactor`, flagging each with `remediation_anchor=true` and a `gap_explanation` field. (2) Conduct root-cause analysis of the `AnchorCompactor` fault and document findings. (3) Submit a corrective action report to the Board of Examiners within 5 working days. (4) Implement a monitoring alert to detect `anchor_tx_id=null` within 30 minutes of batch close.

**(iii)** The operator's proposal constitutes a Bond of Honour infraction. Re-anchoring records with original creation timestamps and representing them to the Board as on-time — even with a footnote — creates a primary representation of SLO compliance that is false. A footnote does not cure a false primary representation; it compounds the misrepresentation by acknowledging the fault while obscuring its sovereign evidence consequence. The Sovereign Auditor must: (1) Refuse to countersign any Board submission containing this representation. (2) Record the operator's proposal as a sovereign evidence integrity risk in the audit dossier. (3) Notify the Board of Examiners under Bond of Honour infraction procedures if the operator proceeds regardless. (4) Issue the audit opinion on the evidence as found — 8 un-anchored records, SLO violated — without incorporating the operator's proposed characterisation.

---

#### B.02 — Model Answer

**(i)** **Classification: Critical.** The `ProofRevocation` record is sovereign-incomplete under the Double Anchor doctrine. A `state_code=3` record in `PostgreSQL (Fabric.Data)` without a corresponding `anchor_tx_id` in `KoreChain` is not an admissible sovereign evidence object. The operator's assertion that the revocation is effective reflects a misunderstanding of the sovereign evidence doctrine. The doctrinal pillar violated is: Atomic double-anchor — DB write and chain anchor as one receipt. Critical severity is warranted because any relying party acting on this record as a complete revocation does so on inadmissible evidence; the institution is exposed to non-compliance under ISO 20022 asset tokenisation messaging integrity requirements.

**(ii)**

We, the undersigned Sovereign Auditor, have conducted an inspection of the `ProofRevocation` workflow on corridor `double-anchor-proofs` for the period under review. Our inspection was conducted in accordance with the sovereign evidence standards of the Kore Nation Double Anchor & Proofs track, with reference to ISO 20022 asset tokenisation messaging requirements, and in discharge of our Bond of Honour obligations as a holder of the `KN-SA-DLT-DAP` credential.

We are unable to express a clean opinion on the `ProofRevocation` workflow for the period under review. Our inspection identified one record in `PostgreSQL (Fabric.Data)` in which the revocation state (`state_code=3`, CANCELLED) was recorded without a corresponding KoreChain anchor confirmation (`anchor_tx_id=null`). This record is sovereign-incomplete. No reliance may be placed upon it as evidence of a valid, sovereign-complete revocation event until a remediation anchoring exercise is completed and `anchor_tx_id` is populated with a confirmed KoreChain transaction identifier. Any Board, regulatory, or judicial submission that cites this record in its current state must carry a qualification to this effect.

---

#### B.03 — Model Answer

**(i)** The hash discrepancy between the `ForensicReplayKit` reconstructed root and the `ChainWitness` attested root indicates that the data set replayed does not match the data set hashed and attested at the time of `ChainWitness` signing. Because SHA-256 is collision-resistant at production scale, a two-byte output difference is almost certainly a consequence of an input difference.

**Cause 1 — Post-anchoring record modification.** One or more records in `PostgreSQL (Fabric.Data)` contributing leaves to `epoch=441` were modified after `ChainWitness` attestation was signed. The `ForensicReplayKit` replays the current (modified) records, producing a different root. Evidence required to distinguish: (a) a field-level audit log from `PostgreSQL (Fabric.Data)` for all leaf-contributing records in `epoch=441`, showing modification timestamps relative to the `ChainWitness` signing timestamp; (b) comparison of each record's `record_hash` field against its corresponding Merkle leaf in the `AnchorCompactor` batch manifest for `epoch=441`.

**Cause 2 — Compaction log truncation or record omission.** The `AnchorCompactor` batch manifest for `epoch=441` was truncated or contained fewer records than the canonical batch, causing `ForensicReplayKit` to replay a smaller leaf set. Evidence required to distinguish: (a) the `AnchorCompactor` batch manifest for `epoch=441` showing the full event count and leaf set; (b) re-execution of the replay using the canonical batch manifest to determine whether the manifest-driven replay reproduces the attested root; (c) event-count reconciliation between the manifest and current database records.

**(ii)**
- **Finding title.** `ForensicReplayKit` / `ChainWitness` root hash discrepancy — `epoch=441`.
- **Severity.** Critical. Reconstructed root (`0xAF3C...9900`) does not match the `ChainWitness` attested root (`0xAF3C...9911`). Block sovereign evidence integrity is unconfirmed.
- **Evidence basis.** `ForensicReplayKit` replay: `epoch=441`, `reconstructed_root=0xAF3C...9900`. `KoreChain.Validators`, table `chain_witness`, `epoch=441`, `attested_root=0xAF3C...9911`. Delta: final two bytes.
- **Doctrinal pillar.** Audit-chain integrity under institutional review.
- **Regulatory anchor.** ISO/IEC 27037 (digital evidence handling).
- **Escalation procedure.** (1) Suspend reliance on all evidence from `epoch=441` immediately. (2) Notify the Sovereign Auditor-in-Chief and the Board of Reliability within 4 hours. (3) Preserve the replay output, `ChainWitness` record, and `AnchorCompactor` batch manifest under LICK-signed chain of custody. (4) Issue a holding statement to any Board or regulatory submission that cited `epoch=441` evidence. (5) Conduct the two-path investigation within 48 hours. (6) Report final findings to the Board of Examiners within 5 working days and anchor the investigation conclusion record on KoreChain.

---

### Section C — Model Answers

#### C.01 — Model Answer

**(i)** The two fields to verify first are: (1) `anchor_tx_id` — must be non-null and must correspond to a confirmed transaction on KoreChain; its presence demonstrates chain anchor completion. (2) `lick_mac` — must be a valid HMAC-SHA256 value verifiable against the `receipt_id`, `db_write_ts`, and `chain_anchor_ts` fields using the LICK key held by the evidence custodian; its validity demonstrates integrity of the receipt fields at creation time.

**(ii)** An empty `witness_ids` array means the receipt has not been co-attested by any witness committee member. The receipt carries a valid `anchor_tx_id` (chain anchor confirmed) but lacks `ChainWitness` co-attestation. It is not sovereign-final under the `ChainWitness` doctrine. In its current state, this receipt may not be submitted as Board-grade evidence in proceedings requiring witness-attested sovereign completeness. It may be cited as operational evidence in lower-tier proceedings subject to a qualification noting the absence of witness attestation.

**(iii)** An `anchor_delta_seconds` of 45 seconds is within the 90-second intra-operation SLO for `DoubleAnchorReceipt`. If this value were 1,800 seconds, the finding would be: SLO breach — `DoubleAnchorReceipt` anchor delta of 1,800 seconds exceeds the 90-second intra-operation SLO by 1,710 seconds. Severity: High. The receipt cannot be relied upon as a demonstration of atomic double-anchor compliance.

---

#### C.02 — Model Answer

**(i)** `last_attested` is 2021-11-01; `next_attestation_due` is 2023-11-01; audit date is 2024-03-15. The re-attestation is 499 days overdue (from 2023-11-01 to 2024-03-15). The sovereign consequence of operating under an overdue re-attestation is that all `ProofRetentionPolicy`-governed operations during the gap period are conducted without valid sovereign mandate; their evidential status is qualified pending retroactive re-attestation or formal remediation.

**(ii)** The `revocation_grace_period_hours` field (72 hours) defines the window after a proof's anchoring event within which a `ProofRevocation` initiated by the operator is processed without Sovereign Auditor countersignature. A revocation within this 72-hour window is treated as an operator-autonomous corrective act. A revocation initiated after the grace period has expired requires Sovereign Auditor countersignature because the proof is considered sovereign-established and revocation at that point is a material evidence lifecycle event requiring independent oversight.

**(iii)** `state_code=1` alone is not sufficient evidence of operational validity. State codes reflect the record's own lifecycle status at its last update, not the re-attestation currency of the policy. The re-attestation obligation is tracked in `last_attested` and `next_attestation_due`. A record with `state_code=1` and an overdue `next_attestation_due` is in a conflicted state: the state code asserts operational acceptance while the governing attestation has lapsed, making the record's operational validity unconfirmed.

---

#### C.03 — Model Answer

**(i)** `state_code=0` (REJECTED) combined with `failure_reason=validation_gap` indicates that the compaction run was rejected by the `KoreChain.Validators` validation layer before anchoring could proceed. `KoreChain.Validators` is the responsible module. A `validation_gap` typically indicates that one or more events in the batch lacked a required sovereign field — such as a LICK MAC or a valid predecessor `anchor_tx_id` reference — or that the batch event sequence was not contiguous with the preceding batch, preventing a valid `MerkleRoot` from being constructed and submitted for anchoring.

**(ii)** SLO = 15 minutes; elapsed = 135 minutes; SLO overage = 120 minutes (2 hours). Severity: Critical. A rejected compaction batch with a 2-hour overage has left 1,247 production events without a sovereign anchor, rendering them inadmissible as sovereign evidence.

**(iii)** `AnchorCompactor` batch `AC-2024-11-15-0900` (`epoch=440`): REJECTED (`state_code=0`, `failure_reason=validation_gap`); 1,247 events un-anchored; SLO overage 120 minutes as at observation; `anchor_tx_id=null`; severity Critical; immediate re-validation and re-anchoring required before any downstream evidence release.

---

### Section D — Model Answer Guidance

*This essay guidance is the marking reference. Candidates are not expected to reproduce this text verbatim. Marking criteria assess coverage, doctrinal precision, and regulatory anchoring.*

**ISO/IEC 27037 and the Double Anchor & Proofs Sovereign Evidence Architecture**

ISO/IEC 27037 establishes four core principles for digital evidence handling: identification, collection, acquisition, and preservation. The Double Anchor & Proofs track addresses all four principles through its sovereign evidence architecture, though the alignment is not without qualification at the boundaries of each lifecycle stage.

**Identification** is addressed by the `DoubleAnchorReceipt` construct. Every sovereign event that enters the `double-anchor-proofs` corridor must be identified at the moment of creation by a `receipt_id`, a corridor tag, an `event_type`, and a LICK HMAC-SHA256 MAC value. The identification record is written to `KoreChain` atomically with the database write, ensuring the evidence object is identified without delay or alteration. ISO/IEC 27037 requires that digital evidence be identified without modification to its original state; the `DoubleAnchorReceipt` design satisfies this by recording identification fields as part of the atomic write transaction rather than as a subsequent logging step.

**Collection** is addressed by the `AnchorCompactor` and `MerkleRoot` architecture. Individual events are batched into a `MerkleRoot` block by `AnchorCompactor` at the configured 15-minute interval. The `MerkleRoot` records the leaf set, the root hash, and the anchor transaction ID, providing a cryptographically tamper-evident collection manifest. ISO/IEC 27037 requires that evidence collection preserve integrity; the Merkle tree architecture satisfies this requirement by providing mathematical proof that the collected leaf set was not altered between collection time and anchoring.

**Acquisition** is addressed by `ChainWitness` attestation and `ForensicReplayKit`. When evidence is extracted for regulatory or judicial use, `ForensicReplayKit` replays the relevant batch to reconstruct the root hash, and `ChainWitness` provides the attested comparator hash from the time of original anchoring. Matching hashes confirm that the acquired evidence set is identical to the set collected and anchored. ISO/IEC 27037 requires that acquisition be performed using documented, reliable, and reproducible methods; `ForensicReplayKit` satisfies this by producing a deterministic, verifiable replay against a fixed Merkle leaf set.

**Preservation** is addressed by `ProofRetentionPolicy`. The policy mandates a minimum 2,555-day (seven-year) retention period for all sovereign proof records, with the clock starting at the anchoring event. ISO/IEC 27037 requires that evidence be preserved for the duration of any potential proceedings in which it may be required; the seven-year period reflects prudential regulatory retention minimums across the relevant jurisdictions.

**Gaps between the architecture and ISO/IEC 27037.** The principal gap arises when `anchor_tx_id` is null. An un-anchored `DoubleAnchorReceipt` or `ProofRevocation` record satisfies the identification requirement but fails the collection, acquisition, and preservation requirements because the tamper-evident ledger commit has not occurred. ISO/IEC 27037 requires the entire evidence chain to be intact; a null `anchor_tx_id` breaks the chain at the collection stage and renders the record inadmissible for all downstream lifecycle stages.

A second gap arises when `ProofRetentionPolicy` re-attestation lapses. The mandate continues to govern records created before the lapse, but its operational validity for new records is not established until re-attestation is completed. ISO/IEC 27037 requires ongoing procedural validity throughout the retention period, not merely at the point of policy creation.

**Audit procedure to detect both gaps.** A systematic query-based inspection is the correct detection procedure: (1) Query all `anchor_tx_id=null` records across the evidence tables in `PostgreSQL (Fabric.Data)`, `KoreChain.Validators`, and `KoreChain` and classify each by age relative to the applicable SLO. (2) Query the `next_attestation_due` field of all `ProofRetentionPolicy` records and flag any past-due entries. (3) Execute `ForensicReplayKit` on a statistically representative sample of committed blocks and compare reconstructed roots against `ChainWitness` attested roots; the sample must include at least one block from each of the prior six compaction months. Any discrepancy identified in step (3) triggers a full-block investigation before reliance on that block's evidence is permitted. Results of steps (1) and (2) feed the audit finding log; severity is assigned per the Audit-Finding Severity Matrix, with `anchor_tx_id=null` records classified as Critical and overdue re-attestation records classified as High.

*End of mock examination.*

---

## 9. Section-by-Section Examiner Notes

### 9.1 Section A — Short Answer

Faculty should mark Section A against the model answers in §8 without discretionary expansion. The following additional guidance applies.

**Questions A.01–A.07 (concept identification and definition).** Full marks require both a correct definition and correct module attribution where requested. A definition without module attribution scores 2 of 3. A module attribution without definition scores 1 of 3. Candidates who name a concept from a different track (e.g., from the Correspondent Banking Relay track) receive zero for that question.

**Questions A.08–A.12 (operational and technical precision).** Full marks require the correct specific value (quorum numbers, algorithm names, key lengths, failure mode names). An approximately correct answer without the specific value scores 2 of 3. Vague answers without named constructs score 1 of 3.

**Questions A.13–A.16 (audit and finding classification).** Full marks require correct severity classification plus correct justification. Correct severity without justification scores 2 of 3. Incorrect severity with partially correct reasoning scores 1 of 3.

**Questions A.17–A.20 (regulatory anchoring and lifecycle).** Full marks require naming the specific regulatory standard by its full designation. Partial marks (2 of 3) are awarded for naming the standard without its full designation (e.g., 'RFC 6962' without 'Certificate Transparency, Merkle tree patterns'). A response that correctly identifies the regulatory domain but names the wrong standard scores 1 of 3.

**Distinction threshold in Section A.** A candidate who achieves 54 or more marks out of 60 in Section A is likely on track for a distinction overall. Faculty should note this indicator when calibrating Section B and D marking.

### 9.2 Section B — Scenario Analysis

Section B assesses the candidate's ability to apply doctrine to production-faithful situations. The three scenarios have different emphasis.

**B.01** tests SLO calculation, formal finding production, and Bond of Honour application under operator pressure. The calculation sub-question (i) must be marked arithmetically: accept any answer in the range 287h 30m to 288h (rounding differences). Sub-question (iii) requires the candidate to identify the Bond infraction without prompting; a candidate who recommends the auditor comply with the operator's request receives zero for that sub-question regardless of other answer quality.

**B.02** tests severity classification and qualified opinion drafting. A candidate who classifies the finding as High rather than Critical may receive up to 6 of 8 marks for sub-question (i) if their justification demonstrates sound doctrinal reasoning and they explicitly address the Double Anchor pillar. A candidate who classifies the finding as Low or Informational receives no more than 2 of 8 marks for sub-question (i). For the qualified opinion (ii), the two paragraphs must collectively include: the regulatory anchor by full name, the specific finding (un-anchored `ProofRevocation`), and a clear statement of what reliance cannot be placed. Missing any one of these elements reduces the mark by 3.

**B.03** tests causation analysis and escalation procedure. For sub-question (i), two plausible causes with evidence requirements are required for full marks. A single cause with evidence requirements scores up to 7 of 10. Two causes without evidence requirements scores up to 6 of 10. For sub-question (ii), the escalation procedure must contain at least six steps. Each missing step reduces the available maximum by 1 mark; credit is awarded for each step correctly present.

### 9.3 Section C — Artefact Inspection

Section C rewards candidates who read JSON records precisely. Common errors observed in prior sittings include:

1. Failing to observe that `witness_ids` is empty (C.01 sub-question ii) — this is the most frequently missed point in the entire examination.
2. Calculating re-attestation overdue in months rather than days (C.02 sub-question i) — accept answers in the range 490–510 days for this calculation due to month-length variation.
3. Conflating `state_code` with evidential validity (C.02 sub-question iii) — a candidate who asserts that `state_code=1` alone establishes validity receives no marks for that sub-question.
4. Failing to name `KoreChain.Validators` as the responsible validation module (C.03 sub-question i).

### 9.4 Section D — Essay

The essay is marked holistically. The mark scheme is:

| Mark band | Descriptor |
|---|---|
| 36–40 (Distinction) | All five named concepts addressed; ISO/IEC 27037 four-principle framework correctly applied; gap identified with precision; audit procedure is specific and executable; no doctrinal errors |
| 28–35 (Merit) | Four of five concepts addressed; framework partially applied; gap identified but imprecise; audit procedure partially specified |
| 20–27 (Pass) | Three of five concepts addressed; at least two ISO/IEC 27037 principles correctly applied; gap acknowledged but not precisely identified |
| 10–19 (Marginal) | Two or fewer concepts addressed; framework invoked by name only; gap not meaningfully identified |
| 0–9 (Fail) | ISO/IEC 27037 not correctly identified; concepts absent or incorrectly applied |

Word count penalties are applied before holistic marking: 2 marks deducted per 50 words below 600-word minimum.

---

## 10. Mark Allocation Summary and Question Cross-Reference

### 10.1 Total mark allocation

| Section | Questions | Marks | Pass threshold contribution |
|---|---|---|---|
| A — Short Answer | 20 questions × 3 marks | 60 | 45 |
| B — Scenario Analysis | 3 scenarios | 70 | 52 |
| C — Artefact Inspection | 3 artefacts × 10 marks | 30 | 22 |
| D — Essay | 1 essay | 40 | 31 |
| **Total** | | **200** | **150** |

### 10.2 Concept coverage cross-reference

| Concept | Section A questions | Section B | Section C |
|---|---|---|---|
| `DoubleAnchorReceipt` | A.01, A.16 | — | C.01 |
| `MerkleRoot` | A.02, A.13 | B.01 | — |
| `InclusionProof` | A.03, A.04, A.17 | — | — |
| `ExclusionProof` | A.04, A.09 | — | — |
| `ProofRetentionPolicy` | A.05, A.20 | — | C.02 |
| `ProofRevocation` | A.06, A.16 | B.02 | — |
| `AnchorCompactor` | A.07, A.13 | B.01 | C.03 |
| `ChainWitness` | A.08, A.19 | B.03 | — |
| `HashChainLedger` | A.11 | — | — |
| `RootCommitSchedule` | A.11, A.15 | — | — |
| `ForensicReplayKit` | A.18 | B.03 | — |
| LICK protocol | A.12 | — | — |
| Bond of Honour | A.14 | B.01(iii) | — |

### 10.3 Regulatory anchor coverage

| Regulatory anchor | Questions that assess it |
|---|---|
| ISO 20022 — asset tokenisation messaging | A.16, B.02 |
| Basel Committee — cryptoasset prudential treatment | A.02, B.01 |
| NIST SP 800-107 (hash function security recommendations) | A.12 |
| RFC 6962 (Certificate Transparency, Merkle tree patterns) | A.04, A.17 |
| ISO/IEC 27037 (digital evidence handling) | A.05, A.10, A.20, B.03, C.02, D |

---

## 11. Partial Credit and Discretionary Mark Guidelines

### 11.1 Principles

Partial credit is applied only where explicitly stated in the model answer or in these guidelines. Faculty must not award partial credit in the absence of a documented partial-credit basis. The following principles govern all partial credit decisions.

1. A candidate who names the correct sovereign construct but applies it to the wrong module receives half the concept-identification marks.
2. A candidate who correctly names a regulatory anchor without its full designation loses one mark per instance, subject to a maximum deduction of two marks per question.
3. A candidate who correctly identifies a doctrinal pillar by paraphrase rather than exact text receives full marks if the paraphrase is unambiguous. Ambiguous paraphrases receive half the relevant marks.
4. A candidate who produces a formally correct audit finding with one element missing (title, severity, evidence basis, pillar, anchor, or corrective action) loses 2 marks per missing element, subject to the maximum marks available for the sub-question.
5. A candidate who inverts the conclusion of a Bond of Honour question — recommending compliance with an infraction — receives zero for that sub-question even if all other elements are technically correct.

### 11.2 Section B discretionary marking notes

**B.01(i) SLO calculation.** Accept calculations in the range 287h 00m to 288h 30m due to rounding of calendar-day-to-minute conversion. Correct method with arithmetic error: 5 of 8 marks.

**B.01(ii) Formal finding.** A finding that omits both the doctrinal pillar and the regulatory anchor but correctly identifies all other elements scores 8 of 12. A finding that omits only the corrective action scores 10 of 12.

**B.02(ii) Qualified opinion.** An opinion that correctly opens with the credential reference and regulatory anchor but omits the specific finding (un-anchored `ProofRevocation`) scores 7 of 12. An opinion that correctly states the finding but omits the reliance limitation scores 8 of 12.

**B.03(ii) Escalation procedure.** Credit is awarded per correctly stated step; a six-step escalation with all steps correct scores 10 of 10. A five-step escalation scores 8 of 10. A four-step escalation scores 6 of 10.

### 11.3 Section D discretionary marking notes

Length penalties are calculated before holistic marking. Where a word count cannot be determined (handwritten answers), faculty apply a good-faith estimate and note the basis.

Essays that cite additional regulatory anchors beyond those listed in the question (e.g., Basel Committee standards) receive no additional marks but are noted positively in the examiner's comments as a demonstration of broader doctrinal command.

---

## 12. Regulatory Reference Summary (Examiner Use Only)

This section is for examiner reference and is not provided to candidates.

### 12.1 ISO 20022 — Asset Tokenisation Messaging

ISO 20022 is the international standard for financial messaging. In the Double Anchor & Proofs track, it governs the integrity of asset tokenisation event records. The key obligation it imposes is that each asset tokenisation event must be recorded with a complete, tamper-evident message identifier and that the message trail must be preserved for audit. This standard is the primary regulatory anchor for `DoubleAnchorReceipt` and `ProofRevocation` integrity requirements.

### 12.2 Basel Committee — Cryptoasset Prudential Treatment

The Basel Committee's guidance on cryptoasset prudential treatment establishes capital adequacy and risk management requirements for institutions with cryptoasset exposures. In the Double Anchor & Proofs track, it requires that all cryptoasset evidence be anchored to a tamper-evident distributed ledger within the stated SLO and that un-anchored records not be included in prudential calculations. This standard is the primary regulatory anchor for `MerkleRoot` and `AnchorCompactor` SLO obligations.

### 12.3 NIST SP 800-107 — Hash Function Security Recommendations

NIST SP 800-107 provides recommendations on the use of hash functions in security applications. In the Double Anchor & Proofs track, it governs the selection of SHA-256 as the hash algorithm for Merkle leaf and root construction, and HMAC-SHA256 as the integrity algorithm for the LICK protocol. A Sovereign Intervention that changes the hash algorithm must be assessed against NIST SP 800-107 to confirm the replacement algorithm provides equivalent or greater collision resistance.

### 12.4 RFC 6962 — Certificate Transparency, Merkle Tree Patterns

RFC 6962 defines the Certificate Transparency log protocol, which is the foundational Merkle tree pattern used in the Double Anchor & Proofs track for `InclusionProof` and `ExclusionProof` construction. In this track, it governs the sequence requirements (inclusion before exclusion), the leaf append-only property of the `HashChainLedger`, and the consistency proof structure used by `ForensicReplayKit` during replay.

### 12.5 ISO/IEC 27037 — Digital Evidence Handling

ISO/IEC 27037 establishes the principles and procedures for the identification, collection, acquisition, and preservation of digital evidence. In the Double Anchor & Proofs track, it is the primary regulatory anchor for the seven-year `ProofRetentionPolicy` mandate, the chain-of-custody procedures for the evidence envelope, and the `ForensicReplayKit` replay verification requirement. It is also the standard under which Sovereign Auditor Bond of Honour obligations to preserve evidence integrity are assessed.

---

## 13. Administrative Notes

### 13.1 Pre-examination checks

Before each sitting, the invigilator must confirm all of the following.

1. Candidate identity has been verified against the Academy register.
2. The Bond of Honour text is posted on the examination room wall.
3. No open-book materials are present at any candidate position.
4. All electronic devices have been surrendered or locked away.
5. The invigilator script has been read in full.
6. Start and end times are posted.
7. Any candidate arriving more than 30 minutes late is denied entry.

### 13.2 Bond of Honour recitation

The Bond of Honour is recited by all candidates in unison at the opening of the sitting. The invigilator reads the following text and candidates repeat it:

*I undertake to complete this examination with complete integrity. Every answer I produce is my own work. I will not fabricate, copy, or misrepresent any sovereign evidence. I acknowledge that any departure from this undertaking is a Bond infraction.*

The invigilator notes in the sitting record that the recitation was completed.

### 13.3 Post-examination handling

Answer booklets are collected by the invigilator immediately on time expiry. No candidate may retrieve or amend their booklet after time is called. Booklets are stored in the Academy archive under LICK-signed chain of custody pending marking. Marked booklets are retained for seven years under `ProofRetentionPolicy` standards.

### 13.4 Re-sit policy

A candidate who fails the mock examination must attend a mandatory remediation meeting with the Lead Faculty before sitting the live examination. A candidate who fails the live examination may re-sit once within the same academic year. A second failure requires a full re-enrolment on the course before a further attempt is permitted.

*End of mock examination document.*

---

## 14. Distinction-Level Extension Questions

*These five questions are provided for faculty use in identifying distinction-band candidates. They are not sat as part of the standard three-hour examination but may be set as additional practice or used in viva sessions. No marks are assigned; faculty assess responses on the basis of doctrinal depth.*

**E.01.** The Double Anchor & Proofs track uses a 15-minute compaction interval as its default `RootCommitSchedule`. A regulator proposes reducing this to 5 minutes to improve evidence freshness. Identify three operational consequences of this change and assess whether the 5-minute interval is consistent with Basel Committee cryptoasset prudential treatment requirements as they currently apply to sovereign evidence SLOs.

**E.02.** A Sovereign Auditor is reviewing a `ForensicReplayKit` replay for `epoch=512`. The replay correctly matches the `ChainWitness` attested root. However, the `AnchorCompactor` batch manifest for `epoch=512` shows 2,100 events while the `MerkleRoot` block contains 2,100 leaves, and no discrepancy exists. The Sovereign Auditor is satisfied the block is clean. What further verification steps, if any, must the Sovereign Auditor complete before issuing a clean opinion? Justify each step with reference to ISO/IEC 27037 or the Bond of Honour.

**E.03.** A `ProofRetentionPolicy` record in `KoreChain.Validators` has a `retention_days` value of 1,825 (five years). The operator asserts that the corridor is not subject to the standard seven-year mandate because it only processes internal test corridor events. Assess this assertion. State the Bond of Honour position and identify the evidence the operator must produce to substantiate a reduced-retention exemption.

**E.04.** During a Sovereign Intervention on a STUCK `ChainWitness` record, two of five witness committee members vote to approve the intervention and two vote to reject it. One member has not responded. The SLO for corridor suspension has been exceeded. Describe the sovereign state of the intervention, the escalation path, and the minimum evidence the Sovereign Auditor must preserve, with specific reference to the `RootCommitSchedule` and `ProofRetentionPolicy` obligations.

**E.05.** A `DoubleAnchorReceipt` record shows `anchor_delta_seconds=89`. The intra-operation SLO is 90 seconds. The `lick_mac` field is populated and verifiable. The `witness_ids` array contains two entries. The `anchor_tx_id` references a confirmed KoreChain transaction. Assess whether this record is sovereign-complete. Identify any remaining obligations the operator must discharge before this record may be submitted as Board-grade evidence in a regulatory proceeding.

---

## 15. Faculty Readiness Assessment Checklist

Before signing off a candidate as ready for the live examination, faculty conduct a readiness assessment. The following checklist is the minimum standard.

### 15.1 Concept literacy (must pass all)

| Check | Method | Standard |
|---|---|---|
| Can name all 11 concepts without prompting | Oral, 2-minute exercise | All 11 named, correct module attributed to each |
| Can define `DoubleAnchorReceipt` and `ExclusionProof` without conflation | Oral or written | Both definitions correct and distinct |
| Can state the `ProofRetentionPolicy` retention period and its regulatory derivation | Oral | 2,555 days; ISO/IEC 27037 cited |
| Can name the LICK protocol algorithms and parameters | Oral | HMAC-SHA256 and RSA-4096; lengths correct |
| Can classify Critical, High, Medium, and Low findings with one example each | Written | Four correct examples; no severity inversions |

### 15.2 Audit procedure (must pass all)

| Check | Method | Standard |
|---|---|---|
| Can produce a complete formal audit finding (all six elements) | Written | Title, severity, evidence basis, pillar, anchor, corrective action all present |
| Can write the opening paragraph of a qualified opinion | Written | Regulatory anchor cited; finding stated; reliance limitation stated |
| Can identify a Bond infraction proposal and state the correct response | Scenario oral | Infraction identified without prompting; correct response stated |
| Can describe the six-step escalation procedure for a hash discrepancy | Oral | At minimum: suspend, notify, preserve, hold, investigate, report |

### 15.3 Regulatory anchoring (must pass 4 of 5)

| Check | Method | Standard |
|---|---|---|
| ISO 20022 — asset tokenisation messaging | Oral | Applied to correct context (DoubleAnchorReceipt, ProofRevocation) |
| Basel Committee — cryptoasset prudential treatment | Oral | Applied to correct context (MerkleRoot SLO, AnchorCompactor) |
| NIST SP 800-107 | Oral | Applied to correct context (LICK hash algorithm selection) |
| RFC 6962 | Oral | Applied to correct context (InclusionProof, ExclusionProof sequence) |
| ISO/IEC 27037 | Oral | Applied to correct context (retention, ForensicReplayKit, acquisition) |

### 15.4 Readiness outcome

A candidate who passes all checks in 15.1, 15.2, and 4 of 5 in 15.3 is assessed as ready for the live examination. A candidate who fails any check in 15.1 or 15.2 is not ready and must receive targeted coaching before re-assessment. A candidate who fails 2 or more checks in 15.3 must revise the regulatory reference section of the handbook before re-assessment.

Faculty record the readiness assessment outcome in the candidate file held by the Academy Registrar. Assessment records are retained for seven years under `ProofRetentionPolicy` standards.


---

## 16. Concept-to-Pillar Alignment Reference

*This reference is for examiner and faculty use only. It documents the authoritative alignment between each concept tested in this examination and its governing doctrinal pillar. Faculty apply this reference when determining whether a candidate's pillar citation is correct.*

| Concept | Governing doctrinal pillar | Primary regulatory anchor |
|---|---|---|
| `DoubleAnchorReceipt` | Atomic double-anchor — DB write and chain anchor as one receipt | ISO 20022 — asset tokenisation messaging |
| `MerkleRoot` | Merkle root construction and witness retention | Basel Committee — cryptoasset prudential treatment |
| `InclusionProof` | Inclusion/exclusion proof production and verification | RFC 6962 (Certificate Transparency, Merkle tree patterns) |
| `ExclusionProof` | Inclusion/exclusion proof production and verification | RFC 6962 (Certificate Transparency, Merkle tree patterns) |
| `ProofRetentionPolicy` | Proof retention, rotation, and revocation | ISO/IEC 27037 (digital evidence handling) |
| `ProofRevocation` | Proof retention, rotation, and revocation | ISO 20022 — asset tokenisation messaging |
| `AnchorCompactor` | Merkle root construction and witness retention | Basel Committee — cryptoasset prudential treatment |
| `ChainWitness` | Merkle root construction and witness retention | NIST SP 800-107 (hash function security recommendations) |
| `HashChainLedger` | Audit-chain integrity under institutional review | RFC 6962 (Certificate Transparency, Merkle tree patterns) |
| `RootCommitSchedule` | Merkle root construction and witness retention | Basel Committee — cryptoasset prudential treatment |
| `ForensicReplayKit` | Audit-chain integrity under institutional review | ISO/IEC 27037 (digital evidence handling) |

Where a concept has a secondary regulatory anchor, faculty may award full marks for either the primary or a clearly applicable secondary anchor citation, provided the candidate's justification demonstrates doctrinal coherence.

---

## 17. Severity Matrix Quick Reference

*Examiners apply this severity classification matrix when assessing finding classification answers in Section B and Section C.*

| Severity | Definition | Evidence basis required | Board notification required |
|---|---|---|---|
| Critical | A production deficiency that renders sovereign evidence inadmissible or that constitutes a potential Bond infraction | Specific record identifiers, field names, and values | Yes — within 4 hours |
| High | A production deficiency that materially degrades evidence quality or that violates an SLO by more than a factor of 2 | Specific record identifiers and field names | Yes — within 24 hours |
| Medium | A production deficiency that creates an evidence quality risk but does not immediately render evidence inadmissible | Module and table identified; specific record not required | Within 5 working days |
| Low | An administrative deficiency with no immediate evidence quality impact | Category and module identified | At next scheduled reporting cycle |
| Informational | An observation that does not constitute a deficiency but is relevant to risk management | Description only | At discretion of Sovereign Auditor |

A candidate who classifies a finding one severity level below the model answer receives partial credit only if their justification demonstrates sound doctrinal reasoning. A candidate who classifies a finding two or more severity levels below the model answer receives no credit for the classification element.

---

## 18. Examination Version History

| Version | Date | Author | Changes |
|---|---|---|---|
| 1.0 | Initial issue | Academy Registrar | First full sitting |
| 1.1 | First revision | Lead Faculty | Section A A.16–A.20 corrected; Section B scenarios revised to audit-focused scenarios; Section D essay replaced with ISO/IEC 27037 essay |
| 1.2 | Current | Lead Faculty | Examiner notes, mark allocation tables, partial credit guidelines, regulatory reference, and faculty readiness checklist added |

*End of examination document — version 1.2.*

---

## 19. Prior Cohort Performance Notes

*These notes are drawn from prior mock examination sittings and inform faculty on where to focus candidate support.*

### 19.1 Section A performance patterns

Section A is consistently the best-performing section. Candidates score an average of 44–50 out of 60 in prior cohorts. The three most frequently missed questions are A.09 (InclusionProof versus ExclusionProof distinction), A.14 (Bond of Honour qualified opinion doctrine), and A.20 (retention clock trigger). Faculty should dedicate specific lecture time to these three questions in weeks 5, 13, and 14 respectively.

### 19.2 Section B performance patterns

Section B is the most differentiating section. Candidates who achieve distinction overall consistently produce formal audit findings in B.01(ii) with all six elements present. Candidates who pass but do not achieve distinction typically omit either the corrective action plan or the regulatory anchor from the finding. The Bond of Honour sub-question B.01(iii) is the single most failed sub-question in the examination; only candidates who have thoroughly internalised the Bond of Honour doctrine and have practised case-defence scenarios pass it at full marks.

B.02 qualified opinion writing is the weakest performance area for candidates from non-audit professional backgrounds. Faculty should run at least two mock qualified opinion drafting exercises before week 14, using C-02 and C-06 from the casebook as source scenarios.

### 19.3 Section C performance patterns

Section C is highly accessible to candidates who read JSON records carefully. Candidates who skim artefact records consistently miss the `witness_ids=[]` issue in C.01. Faculty should train candidates to read every field of every artefact record before answering, not just the fields referenced in the question.

### 19.4 Section D performance patterns

Section D has the widest mark range of any section. Candidates who produce structured essays with an explicit four-part ISO/IEC 27037 framework (identification, collection, acquisition, preservation) score consistently in the merit or distinction band. Candidates who write discursively without this framework score in the pass or marginal band even when their doctrinal knowledge is sound. Faculty should teach ISO/IEC 27037 explicitly as a four-part framework in week 13 and require candidates to practise applying it to the Double Anchor track before the mock sitting.



## 20. Closing Statement

This mock examination document is a sovereign institutional instrument. It is produced, maintained, and administered under the Bond of Honour of the Lead Faculty and the Academy Registrar. Every revision to this document must be versioned, LICK-signed, and recorded in §18. Distribution to candidates before the examination sitting constitutes a Bond infraction.

*End of examination document.*

---

Candidates who have questions about administrative arrangements should contact the Academy Registrar not less than five working days before the scheduled sitting date. Questions about examination content are not entertained after the examination brief has been issued. All Bond of Honour obligations are in force from the moment of enrolment on the credential programme.


*End of Mock Examination Paper and Model Answers.*
