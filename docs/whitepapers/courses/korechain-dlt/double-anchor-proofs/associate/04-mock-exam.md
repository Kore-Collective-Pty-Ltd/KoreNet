# KoreChain-DLT — Double Anchor & Proofs — Associate (KN-A-DLT-DAP) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Associate credential (`KN-A-DLT-DAP`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Cross-ledger reconciliation with cryptographic witness.
6. Audit-chain integrity under institutional review.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Examination Instructions

### 3.1 Sitting rules

- Closed-book.  No electronic devices except the Academy-issued workstation in review mode.
- Individual sitting under invigilator supervision.
- Candidate identifies themselves with KoreID persona certificate.
- Handwritten or typed answers on Academy-issued materials only.
- The sitting is under Bond of Honour; any infraction is escalated immediately.

### 3.2 Mark allocation

| Section | Weight | Marks |
|---|---:|---:|
| A — Short-answer | 30% | 60 |
| B — Scenario | 35% | 70 |
| C — Artefact inspection | 15% | 30 |
| D — Doctrinal essay | 20% | 40 |
| **Total** | **100%** | **200** |

### 3.3 Thresholds

- Pass: 120 of 200 (60%).
- Distinction: 160 of 200 (80%).
- Section B gate: 35 of 70 (50%) minimum regardless of aggregate.

### 3.4 Time guidance

- Section A: 50 minutes.
- Section B: 70 minutes.
- Section C: 30 minutes.
- Section D: 30 minutes.

## 4. Section A — Short-Answer Questions (60 marks)

Twenty questions; marks vary per question (marked). Answers are 2–6 sentences; model answers cite subsystems, enums, or regulatory anchors. Total: 60 marks.

### A.01 — Define `DoubleAnchorReceipt` and name the mandatory field that must be populated within the sovereign SLO. *(3 marks)*

*Model answer.* `DoubleAnchorReceipt` is the atomic pair — a database write record plus a KoreChain anchor reference — emitted by `KoreChain` for every sovereign event in the Double Anchor & Proofs track. The mandatory field that must be populated within the sovereign SLO is `anchor_tx_id`. This field must be populated within 90 seconds of the write operation (300 seconds for batch compactions). A record with `anchor_tx_id=null` and `anchor_pending=true` beyond the SLO is a sovereign evidence gap requiring automatic `CASE_ELEVATED` escalation.


### A.02 — An operator submits an `ExclusionProof` envelope and receives HTTP 403 with body `reason=corridor_not_whitelisted`. What Sentinel state is created and what record is written? *(2 marks)*

*Model answer.* Sentinel opens a `CASE_OPEN` on the operator persona at the moment of rejection. The attempt is logged with `state_code=0` (REJECTED) in the `KoreChain` event log. No proof record is written — the fail-closed posture means the operation is refused outright, not deferred. The operator must resolve the corridor entitlement gap before re-attempting.


### A.03 — What is the sovereign evidence SLO for a `MerkleRoot` write operation in `KoreChain.Validators`? What happens after three failed re-anchor attempts? *(3 marks)*

*Model answer.* The sovereign evidence SLO for a `MerkleRoot` write operation is 90 seconds from the record being written. If `anchor_tx_id` remains null after 90 seconds, the compaction service automatically re-queues the anchor submission. After three failed re-submissions the record enters `anchor_failed` state, Sentinel opens `CASE_ELEVATED` on the responsible persona, and a Sovereign Auditor is engaged to determine whether a `SovereignIntervention` is required.


### A.04 — Explain the difference between `InclusionProof` and `ExclusionProof`. Give the doctrinal consequence of producing the wrong type. *(3 marks)*

*Model answer.* `InclusionProof` is a Merkle path that proves a specific leaf IS a member of a committed root (presence). `ExclusionProof` proves that a claimed leaf is NOT in a committed root (absence). Producing the wrong proof type creates an evidence contradiction — an inclusion proof where exclusion was required (or vice versa) voids the downstream sovereign record. Sentinel opens `CASE_ELEVATED` and the Sovereign Auditor must review; the operation cannot be treated as settled until the correct proof type is produced and anchored.


### A.05 — Describe the five canonical fields in a `DoubleAnchorReceipt` record and state the retention period. *(3 marks)*

*Model answer.* The five canonical fields are: (1) `doubleanchor_id` — UUIDv4 primary key; (2) `corridor_ref` — corridor or routing reference; (3) `state_code` — canonical state ordinal (0=REJECTED, 1=ACCEPTED); (4) `anchor_tx_id` — KoreChain anchor transaction reference, null if SLO pending; (5) `recorded_at` — timestamptz of capture. All five fields are retained for seven years under sovereign doctrine regardless of the record's final state.


### A.06 — Under NIST SP 800-107, what evidence must accompany a `RootCommitSchedule` operation in `KoreChain`? *(3 marks)*

*Model answer.* Under NIST SP 800-107 (hash function security recommendations), a `RootCommitSchedule` operation must be accompanied by: (1) a signed `MerkleRoot` record with a populated `anchor_tx_id`; (2) a `ChainWitness` co-signature confirming the external anchor; (3) a `recorded_at` timestamp within the corridor commit window; (4) the full commit-period audit log covering all events in the root. All evidence is retained for seven years under sovereign doctrine. A root committed without an independent witness co-signature is not compliant with NIST SP 800-107 requirements.


### A.07 — A `ProofRevocation` record in `PostgreSQL (Fabric.Data)` shows `state_code=3` (CANCELLED). What four conditions must the operator verify before treating this record as sovereign-closed? *(3 marks)*

*Model answer.* The operator must verify: (1) `anchor_tx_id` is populated and points to a valid KoreChain anchor (not null, not a placeholder); (2) the original proof record exists in the audit trail and has been superseded by the revocation; (3) the cancellation was countersigned by a Sovereign Auditor or an authorised delegate; (4) `anchor_pending=false` on the CANCELLED record. A CANCELLED record with `anchor_tx_id=null` is not sovereign-closed — it remains an evidence gap until anchored and reviewed.


### A.08 — Name two distinct reasons a `ChainWitness` operation in `KoreChain.Validators` might receive `state_code=0` (REJECTED). *(2 marks)*

*Model answer.* (1) `corridor_not_whitelisted` — the persona attempting the witness co-signature does not hold the required corridor entitlement; the gateway rejects the call without processing. (2) `witness_quorum_not_met` — the required number of independent observers (minimum 3-of-5 for the Double Anchor & Proofs track) have not co-signed the external anchor confirmation within the time window, so the witness operation cannot reach a valid quorum state.


### A.09 — Explain why `AnchorCompactor` uses a 300-second SLO while direct write operations use 90 seconds. *(3 marks)*

*Model answer.* `AnchorCompactor` performs batch compaction — it aggregates multiple anchor artefacts from a collection window into a single deterministic Merkle root and audit bundle before anchoring. The 300-second SLO reflects the aggregation window needed to collect a complete block of events. Direct writes are single-record operations and must be anchored faster (90 seconds) to keep the live evidence trail current. Both SLOs are absolute sovereign obligations: a compaction that breaches 300 seconds triggers `CASE_ELEVATED` just as a direct-write breach would.


### A.10 — Define `ForensicReplayKit` and explain what doctrinal obligation it satisfies for a Board of Examiners inspection. *(3 marks)*

*Model answer.* `ForensicReplayKit` is the toolset in `KoreChain.Validators` that reproduces a sovereign proof from raw ledger data — it re-executes the original Merkle construction and witness verification steps independently of the live system's outputs. It satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'* In a Board inspection the operator demonstrates that the proof chain can be independently reproduced from archived data, confirming that the evidence is not dependent on the current software state and could survive challenge or system failure.

*Model answer.* A successful `RootCommitSchedule` operation produces a signed record with: (1) `rootcommitschedule_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — An `AuditBundleEnvelope` has `anchor_pending=true` and is retained in the audit trail. Is this record acceptable as sovereign evidence in a regulatory review? Explain. *(3 marks)*

*Model answer.* No. `anchor_pending=true` means the bundle has not been anchored on KoreChain within the SLO. Under the pillar *'Audit-chain integrity under institutional review.'*, an unanchored audit bundle is a sovereign evidence gap. A regulator or Board of Examiners may reject any evidence record where `anchor_tx_id=null`. The operator must re-anchor the bundle, obtain a populated `anchor_tx_id`, and confirm `anchor_pending=false` before the record can be admitted as sovereign evidence.


### A.12 — Under ISO/IEC 27037 (digital evidence handling), name the three steps an operator must take *before* extracting `KoreChain.Validators` records in response to a legal discovery request. *(3 marks)*

*Model answer.* (1) Confirm the scope of the request in writing with the requesting party, citing the specific corridors, persona handles, and time window. (2) Obtain a sovereign authorisation — signed by the Registrar or Sovereign Auditor — to access the specified records. (3) Hash and timestamp the extracted dataset before transmission to establish a chain-of-custody under ISO/IEC 27037. Extraction without authorisation or without establishing the chain-of-custody is a Bond of Honour infraction.


### A.13 — A `DisputeResolutionPack` in `KoreChain.Validators` references a `MerkleRoot` record that no longer exists in the audit trail. Identify the sovereign concern and the immediate first action. *(3 marks)*

*Model answer.* The sovereign concern is a broken evidence chain: the dispute resolution bundle references proof that cannot be independently verified against the ledger, making the bundle inadmissible as sovereign evidence. The immediate first action is to flag the `DisputeResolutionPack` as `evidence_suspect=true` and open `CASE_ELEVATED`. The operator then attempts to recover the missing `MerkleRoot` from the KoreChain anchor via the forensic retrieval path. The bundle must not be used in any adjudication until the referenced root is restored and verified.


### A.14 — What doctrinal pillar does `ProofRevocation` satisfy? Name the module in which it resides. *(2 marks)*

*Model answer.* `ProofRevocation` satisfies the pillar *'Audit-chain integrity under institutional review.'* It resides in `PostgreSQL (Fabric.Data)`. At the Associate tier the candidate must be able to name the module, the pillar, and explain what the absence of a revocation record means in practice — specifically that a proof that should be revoked remains live in the audit trail, creating a false evidence state.


### A.15 — Describe the relationship between `InclusionProof` in `PostgreSQL (Fabric.Data)` and `MerkleRoot` in `KoreChain.Validators`. Why must one always precede the other? *(3 marks)*

*Model answer.* `MerkleRoot` commits a block of sovereign events into a cryptographic root and anchors that root on KoreChain. `InclusionProof` then proves that a specific leaf (event record) is a member of that committed root. The ordering is mandatory: a Merkle root must be produced and anchored first; an inclusion proof can only be generated against an already-committed and anchored root. An `InclusionProof` referencing an unanchored or non-existent `MerkleRoot` is cryptographically invalid and cannot satisfy a sovereign audit — the proof has no anchor to be verified against.


### A.16 — Define the term *sovereign evidence gap* in the context of the Double Anchor & Proofs track and give one concrete example. *(3 marks)*

*Model answer.* A sovereign evidence gap is any state where an operation has been accepted (state written with `state_code=1`) but cannot be independently verified on KoreChain because `anchor_tx_id=null`. The record exists in the database but the chain half of the atomic pair is absent. Concrete example: a `DoubleAnchorReceipt` record written at 14:00:00 UTC with `anchor_pending=true` still showing null at 14:01:31 UTC (90-second SLO breached) — the DB leg is present but the chain anchor leg is missing, creating a gap that no regulator or Board can independently verify.


### A.17 — An operator at the Associate tier receives a `CASE_OPEN` alert for a failed `WitnessLedger` operation. After how many re-submission failures must the case escalate to a Sovereign Auditor? What state does the record enter? *(2 marks)*

*Model answer.* After three failed re-submissions the case must escalate. The record enters `anchor_failed` state automatically, and `CASE_ELEVATED` is opened on the responsible persona. A Sovereign Auditor reviews and determines whether a `SovereignIntervention` is required to resolve the stuck record.


### A.18 — Which three API endpoints does the `KoreChain` module expose for evidence-related operations? State the HTTP method for each. *(3 marks)*

*Model answer.* (1) `GET /v1/double-anchor-proofs/korechain/evidence/{id}` — retrieve a specific evidence record by its identifier; (2) `POST /v1/double-anchor-proofs/korechain/attest` — submit a signed attestation for an evidence record; (3) `POST /v1/double-anchor-proofs/korechain/anchor` — re-submit an anchor request for a record where `anchor_pending=true`. All three endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope.


### A.19 — A `ProofPortal` response shows `state_code=2` and `anchor_tx_id` populated. List four conditions the operator must verify before accepting this record as complete sovereign evidence. *(3 marks)*

*Model answer.* (1) Confirm `state_code=2` maps to ACCEPTED in the canonical enum for `ProofPortal` in `PostgreSQL (Fabric.Data)` — state ordinals must be checked against the subsystem enum, not assumed. (2) Confirm `anchor_tx_id` is a valid KoreChain transaction reference, not a test-environment placeholder or a null-disguised string. (3) Confirm `anchor_pending=false` — a record with both `anchor_tx_id` set and `anchor_pending=true` is in an inconsistent transitional state. (4) Confirm `recorded_at` is within the expected evidence window for the corridor and operation type. Only if all four conditions are met is the record complete sovereign evidence.


### A.20 — Explain what `AnchorCompactor` does when it detects a record with `anchor_pending=true` during nightly compaction. Trace the steps through to either successful resolution or `CASE_ELEVATED`. *(3 marks)*

*Model answer.* During nightly compaction `AnchorCompactor` scans for records with `anchor_pending=true` that have exceeded the SLO. For each such record: (1) it re-submits the anchor payload to the KoreChain anchor queue; (2) if the anchor succeeds, `anchor_tx_id` is populated, `anchor_pending` is cleared, and the compaction event is appended to the audit log; (3) if the anchor fails, the failure counter increments; (4) after three failures, the record enters `anchor_failed` state and Sentinel automatically opens `CASE_ELEVATED` on the persona associated with the original write operation; (5) a Sovereign Auditor reviews the `CASE_ELEVATED` and decides whether to invoke `SovereignIntervention` or cancel the record under a documented sovereign waiver.



## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone.

### B.01 — Scenario 1 (24 marks)

**Scenario.** A production operator submits a signed `ExclusionProof` envelope to `KoreChain`. The gateway accepts the LICK signature. `KoreChain` processes the request. Three seconds later, `KoreChain.Validators` emits a `ProofRetentionPolicy` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.01.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* and the pillar *'Merkle root construction and witness retention.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `ExclusionProof` record with its anchor transaction; (2) the `ProofRetentionPolicy` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *ISO 20022 — asset tokenisation messaging* and *Basel Committee — cryptoasset prudential treatment*. Under *ISO 20022 — asset tokenisation messaging*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** A production operator submits a signed `AnchorCompactor` envelope to `KoreChain.Validators`. The gateway accepts the LICK signature. `KoreChain.Validators` processes the request. Three seconds later, `PostgreSQL (Fabric.Data)` emits a `ChainWitness` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.02.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Merkle root construction and witness retention.'* and the pillar *'Inclusion/exclusion proof production and verification.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `AnchorCompactor` record with its anchor transaction; (2) the `ChainWitness` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *Basel Committee — cryptoasset prudential treatment* and *NIST SP 800-107 (hash function security recommendations)*. Under *Basel Committee — cryptoasset prudential treatment*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A production operator submits a signed `RootCommitSchedule` envelope to `PostgreSQL (Fabric.Data)`. The gateway accepts the LICK signature. `PostgreSQL (Fabric.Data)` processes the request. Three seconds later, `KoreChain` emits a `DisputeResolutionPack` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.03.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Inclusion/exclusion proof production and verification.'* and the pillar *'Proof retention, rotation, and revocation.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.03.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `RootCommitSchedule` record with its anchor transaction; (2) the `DisputeResolutionPack` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.03.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *NIST SP 800-107 (hash function security recommendations)* and *RFC 6962 (Certificate Transparency, Merkle tree patterns)*. Under *NIST SP 800-107 (hash function security recommendations)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.



## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action.

### C.01 — `DoubleAnchorReceipt` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "doubleanchor_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:double-anchor-proofs-a",
  "persona_ref": "persona:kn:prod:double-anchor-proofs:operator-007",
  "state_code": 1,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0007",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.01.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*. (2) The `state_code` of 1 requires verification against the canonical enum for `DoubleAnchorReceipt` in `KoreChain`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.01.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `DoubleAnchorReceipt` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.02 — `ProofRetentionPolicy` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "proofretenti_id": "550e8400-e29b-41d4-a716-446655440002",
  "corridor_ref": "corridor:production:double-anchor-proofs-a",
  "persona_ref": "persona:kn:prod:double-anchor-proofs:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Merkle root construction and witness retention.'*. (2) The `state_code` of 2 requires verification against the canonical enum for `ProofRetentionPolicy` in `KoreChain.Validators`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `ProofRetentionPolicy` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `HashChainLedger` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "hashchainled_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:double-anchor-proofs-a",
  "persona_ref": "persona:kn:prod:double-anchor-proofs:operator-007",
  "state_code": 3,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0015",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.03.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Inclusion/exclusion proof production and verification.'*. (2) The `state_code` of 3 requires verification against the canonical enum for `HashChainLedger` in `PostgreSQL (Fabric.Data)`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.03.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `HashChainLedger` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.



## 7. Section D — Doctrinal Essay (40 marks)

### D.01 — Doctrinal essay (40 marks)

**Essay question.** Describe the doctrinal posture of the Kore Nation with respect to the Double Anchor & Proofs track. Your essay must:

1. State and defend each of the eight sovereign pillars for the track.
2. Explain how `DoubleAnchorReceipt` and `MerkleRoot` interact to produce sovereign evidence.
3. Identify the regulatory anchors that apply and explain the Kore Nation's compliance posture.
4. Describe a failure scenario in `KoreChain` and explain how the sovereign posture guards against it.
5. Explain what the Bond of Honour requires of a holder of this credential.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Sovereign pillars — stated and defended | 10 |
| `DoubleAnchorReceipt`/`MerkleRoot` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 120 of 200. Distinction threshold: 160 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
