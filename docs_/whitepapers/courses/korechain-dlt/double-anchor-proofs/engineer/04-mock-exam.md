# KoreChain-DLT — Double Anchor & Proofs — Engineer (KN-E-DLT-DAP) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Engineer credential (`KN-E-DLT-DAP`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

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

- Pass: 140 of 200 (70%).
- Distinction: 170 of 200 (85%).
- Section B gate: 35 of 70 (50%) minimum regardless of aggregate.

### 3.4 Time guidance

- Section A: 50 minutes.
- Section B: 70 minutes.
- Section C: 30 minutes.
- Section D: 30 minutes.

## 4. Section A — Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers are 3–6 sentences; model answers cite subsystems, enums, or regulatory anchors.

### A.01 — Define `DoubleAnchorReceipt` and explain its role in `KoreChain`.

*Model answer (3 marks).* `DoubleAnchorReceipt`: Pair (DB write, chain anchor) emitted atomically.  Within `KoreChain` it satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.02 — What sovereign action results from a `MerkleRoot` failure in `KoreChain.Validators`?

*Model answer (3 marks).* A `MerkleRoot` failure in `KoreChain.Validators` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.03 — Which regulatory anchor governs `InclusionProof` operations?

*Model answer (3 marks).* `InclusionProof` operations are governed by NIST SP 800-107 (hash function security recommendations).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.04 — What doctrinal pillar does `ExclusionProof` satisfy?

*Model answer (3 marks).* `ExclusionProof` satisfies the pillar: *'Inclusion/exclusion proof production and verification.'*.  It does this by proof that a claimed leaf is not in a committed root.  The pillar is tested in Section D.


### A.05 — Describe the evidence artefact produced by a successful `ProofRetentionPolicy` operation.

*Model answer (3 marks).* A successful `ProofRetentionPolicy` operation produces a signed record with: (1) `proofretentionpolicy_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.06 — Define `ProofRevocation` and explain its role in `PostgreSQL (Fabric.Data)`.

*Model answer (3 marks).* `ProofRevocation`: Documented revocation of a previously published proof.  Within `PostgreSQL (Fabric.Data)` it satisfies the pillar *'Audit-chain integrity under institutional review.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.07 — What sovereign action results from a `AnchorCompactor` failure in `KoreChain`?

*Model answer (3 marks).* A `AnchorCompactor` failure in `KoreChain` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.08 — Which regulatory anchor governs `ChainWitness` operations?

*Model answer (3 marks).* `ChainWitness` operations are governed by NIST SP 800-107 (hash function security recommendations).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.09 — What doctrinal pillar does `HashChainLedger` satisfy?

*Model answer (3 marks).* `HashChainLedger` satisfies the pillar: *'Audit-chain integrity under institutional review.'*.  It does this by SHA-256 forward-chained audit log.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `RootCommitSchedule` operation.

*Model answer (3 marks).* A successful `RootCommitSchedule` operation produces a signed record with: (1) `rootcommitschedule_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — Define `DisputeResolutionPack` and explain its role in `KoreChain.Validators`.

*Model answer (3 marks).* `DisputeResolutionPack`: Evidence bundle for cryptographic dispute resolution.  Within `KoreChain.Validators` it satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.12 — What sovereign action results from a `ProofPortal` failure in `PostgreSQL (Fabric.Data)`?

*Model answer (3 marks).* A `ProofPortal` failure in `PostgreSQL (Fabric.Data)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.13 — Which regulatory anchor governs `AuditBundleEnvelope` operations?

*Model answer (3 marks).* `AuditBundleEnvelope` operations are governed by ISO/IEC 27037 (digital evidence handling).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.14 — What doctrinal pillar does `ForensicReplayKit` satisfy?

*Model answer (3 marks).* `ForensicReplayKit` satisfies the pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny'*.  It does this by tool reproducing a proof from raw ledger data.  The pillar is tested in Section D.


### A.15 — Describe the evidence artefact produced by a successful `WitnessLedger` operation.

*Model answer (3 marks).* A successful `WitnessLedger` operation produces a signed record with: (1) `witnessledger_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.16 — Define `DoubleAnchorReceipt` and explain its role in `KoreChain`.

*Model answer (3 marks).* `DoubleAnchorReceipt`: Pair (DB write, chain anchor) emitted atomically.  Within `KoreChain` it satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.17 — What sovereign action results from a `MerkleRoot` failure in `KoreChain.Validators`?

*Model answer (3 marks).* A `MerkleRoot` failure in `KoreChain.Validators` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.18 — Which regulatory anchor governs `InclusionProof` operations?

*Model answer (3 marks).* `InclusionProof` operations are governed by NIST SP 800-107 (hash function security recommendations).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.19 — What doctrinal pillar does `ExclusionProof` satisfy?

*Model answer (3 marks).* `ExclusionProof` satisfies the pillar: *'Inclusion/exclusion proof production and verification.'*.  It does this by proof that a claimed leaf is not in a committed root.  The pillar is tested in Section D.


### A.20 — Describe the evidence artefact produced by a successful `ProofRetentionPolicy` operation.

*Model answer (3 marks).* A successful `ProofRetentionPolicy` operation produces a signed record with: (1) `proofretentionpolicy_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.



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
  "corridor_ref": "corridor:production:double-anchor-proofs-e",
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
  "corridor_ref": "corridor:production:double-anchor-proofs-e",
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
  "corridor_ref": "corridor:production:double-anchor-proofs-e",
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

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 140 of 200. Distinction threshold: 170 of 200.


## 8. Extended Short-Answer Bank

The following additional questions appear in the Bank of Sovereign Questions and may be drawn for the live sitting. Candidates should prepare answers for all items.

### E.01 — What is the `RootCommitSchedule` and which pillar does it satisfy?

*Model answer (3 marks).* `RootCommitSchedule` is the cadence at which roots are committed and externally anchored. It is owned by `KoreChain` and satisfies the pillar *'Merkle root construction and witness retention.'* The standard cadence is every 15 minutes; deviation requires a documented Architect waiver and Board notification within 4 hours.

### E.02 — Describe the `ChainWitness` role and its Honour obligations.

*Model answer (3 marks).* `ChainWitness` is an independent observer co-signing external anchor confirmations. It is owned by `KoreChain.Validators`. Its Honour obligation is genuine independent review: rubber-stamp co-signing without review is an Honour breach at the Material level, triggering `CASE_ELEVATED` and Board review.

### E.03 — What distinguishes `InclusionProof` from `ExclusionProof`?

*Model answer (3 marks).* `InclusionProof` is a Merkle path that proves a given leaf is a member of the committed root. `ExclusionProof` proves the opposite — that a claimed leaf is not present in the root. Both are produced by the Double Anchor & Proofs corridor but serve different dispute-resolution scenarios. `InclusionProof` is the default; `ExclusionProof` is produced on explicit request during a counterparty dispute.

### E.04 — What is the state of a record with `anchor_pending=true` and what regulatory implication does it have?

*Model answer (3 marks).* A record with `anchor_pending=true` has been written to the database but the KoreChain anchor transaction has not yet been confirmed. It is provisional evidence only. Under ISO/IEC 27037 (digital evidence handling), provisional records do not satisfy the sovereign evidence standard. Records remaining in this state beyond the SLO trigger automatic `CASE_ELEVATED` escalation.

### E.05 — Define `AuditBundleEnvelope` and state its retention requirement.

*Model answer (3 marks).* `AuditBundleEnvelope` is a signed audit bundle with proof metadata and scope, produced by the `AnchorCompactor` during periodic compaction. It is owned by `PostgreSQL (Fabric.Data)`. Its retention requirement is 7 years minimum under ISO/IEC 27037. The envelope contains all anchor receipts, Merkle roots, inclusion proofs, and exclusion proofs for the compacted period.

### E.06 — What triggers a `ProofRevocation` and what must the operator do within 4 hours?

*Model answer (3 marks).* A `ProofRevocation` is triggered by a finding that a previously published proof was invalid, produced from corrupt data, or covers a revoked anchor. Within 4 hours the operator must: (1) publish the revocation record via `PostgreSQL (Fabric.Data)`, (2) anchor the revocation on KoreChain, (3) broadcast the revocation to all downstream consumers via the corridor notification endpoint, and (4) open a Sentinel case documenting the scope and reason of the revocation.

### E.07 — A `DoubleAnchorReceipt` is produced but the PostgreSQL write fails. What is the doctrinal response?

*Model answer (3 marks).* Atomicity failure. The KoreChain anchor must be voided or flagged as orphaned, and the incomplete operation must be set to `state_code=5` (STUCK). A Sovereign Auditor must review the record and confirm whether the anchor can be re-linked to a subsequent corrected DB write or must be cancelled entirely. The failed DB write must never be treated as evidence. The Sentinel case must reference both the failed DB record and the orphaned anchor transaction.

### E.08 — What is `DisputeResolutionPack` and who may assemble one?

*Model answer (3 marks).* `DisputeResolutionPack` is an evidence bundle for cryptographic dispute resolution, owned by `KoreChain.Validators`. It may be assembled by an Engineer or above when a counterparty raises a cryptographic dispute about a committed root or its proofs. The pack contains: the committed `MerkleRoot`, the relevant `InclusionProof` or `ExclusionProof`, the originating `DoubleAnchorReceipt`, the `ChainWitness` co-signatures, and the LICK-signed attestation of the assembling operator.

### E.09 — Explain the sovereign time reference for this corridor.

*Model answer (3 marks).* All timestamps are UTC. No local time zone offset is applied to any record. The `recorded_at` field is populated at the moment the gateway accepts the operation, not at anchor confirmation. Anchor confirmation time is stored separately in `anchor_confirmed_at`. Any record without a UTC-formatted `recorded_at` is rejected at the ingestion boundary.

### E.10 — What is the maximum number of leaves per Merkle tree in this corridor and why?

*Model answer (3 marks).* The maximum is 65,536 leaves per root. This bound ensures that Merkle path depth remains bounded at 16 levels, that proof assembly time stays within the proof-retrieval SLO of 5 seconds for `ExclusionProof`, and that the `AuditBundleEnvelope` for a single root remains within the sovereign evidence size limit. Batches that would exceed 65,536 leaves are split into multiple roots, each committed and anchored independently.

### E.11 — Name three API endpoints on `KoreChain` and state the headers they require.

*Model answer (3 marks).* Three `KoreChain` endpoints: `GET /v1/double-anchor-proofs/korechain/status`, `POST /v1/double-anchor-proofs/korechain/anchor`, `POST /v1/double-anchor-proofs/korechain/attest`. All require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests missing either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

### E.12 — What happens when a `ProofPortal` request is rate-limited during a dispute?

*Model answer (3 marks).* When `ProofPortal` rate-limits a proof request during an active dispute, the operator must: (1) log the rate-limit event with the Sentinel case reference, (2) escalate the dispute timeline with the counterparty documenting the system constraint, (3) request a rate-limit waiver from the Track Architect, and (4) re-submit the proof request under the waiver reference. Rate-limiting does not suspend the operator's proof-production obligation; the obligation persists with an extended SLO agreed by the Board.

### E.13 — What does NIST SP 800-107 require with respect to hash function selection?

*Model answer (3 marks).* NIST SP 800-107 requires that hash functions used in sovereign evidence production must have a security strength of at least 112 bits (equivalent to SHA-256 or stronger). The Double Anchor & Proofs corridor uses SHA-256 throughout: leaf encoding, branch encoding, and `HashChainLedger` link computation all use SHA-256. Any system component proposing to downgrade to MD5 or SHA-1 must be refused at the Architect level; approval is not delegatable to an Engineer.

### E.14 — Describe the `HashChainLedger` and how a broken link is detected.

*Model answer (3 marks).* `HashChainLedger` is a SHA-256 forward-chained audit log owned by `PostgreSQL (Fabric.Data)`. Each entry contains: the previous entry's hash, the current record hash, the `recorded_at` timestamp, and the LICK-signed operator reference. A broken link is detected by the daily compaction check: the compaction job recomputes the expected `prev_hash` for each entry and compares it to the stored value. A mismatch triggers a `CASE_ELEVATED` and halts further writes to the affected log segment until the Sovereign Auditor resolves the discrepancy.

### E.15 — What is the Basel Committee's prudential treatment requirement for cryptoassets in this context?

*Model answer (3 marks).* The Basel Committee's cryptoasset prudential treatment requires that sovereign evidence of every cryptoasset operation be retained and producible on demand to verify that the Kore Nation's capital treatment of its tokenised assets is accurate. For the Double Anchor & Proofs corridor, this means that every `DoubleAnchorReceipt` must be retrievable, anchored, and associable with the relevant asset identifier for at least 7 years. Gaps in the anchor chain that prevent production of this evidence are treated as prudential reporting failures.

### E.16 — What is RFC 6962's relevance to the Merkle tree design?

*Model answer (3 marks).* RFC 6962 (Certificate Transparency) establishes the canonical Merkle tree structure used for sovereign proof systems: leaf hashing using `SHA-256(0x00 || leaf_data)` and branch hashing using `SHA-256(0x01 || left || right)` with sorted input. The Double Anchor & Proofs corridor adopts a compatible pattern: `SHA-256(record_id || corridor_ref || evidence_ref || recorded_at_iso8601)` for leaves and `SHA-256(sort(left_hash, right_hash))` for branches. This alignment means that proofs produced by the corridor can be verified by any RFC 6962-compliant verification library.

### E.17 — A Sentinel `CASE_ELEVATED` has been open for 72 hours without resolution. What does the Honour framework require?

*Model answer (3 marks).* An unresolved `CASE_ELEVATED` after 72 hours triggers an automatic escalation to the Board of Examiners and the responsible corridor's Sovereign Auditor. The Engineer holding the case must: (1) produce a written status report within 24 hours of the 72-hour mark, (2) document all steps taken since the case was opened, and (3) confirm whether the case requires a `SovereignIntervention` recovery path. Failure to produce the report is a Minor Honour breach. Knowingly allowing the case to remain unresolved is a Material breach.

### E.18 — What is the difference between the anchor SLO and the evidence SLO?

*Model answer (3 marks).* The anchor SLO is the time within which a KoreChain anchor transaction must be confirmed after the DB write: 90 seconds for standard operations, 300 seconds for batch compactions. The evidence SLO is the time within which a proof must be retrievable from the `ProofPortal` after it is requested: 2 seconds for `InclusionProof`, 5 seconds for `ExclusionProof`. Both SLOs apply independently; a record may meet the anchor SLO but still fail the evidence SLO if the `ProofPortal` is unavailable.

### E.19 — What is `state_code=12` (FROZEN) and when is it applied?

*Model answer (3 marks).* `state_code=12` (FROZEN) is applied to a record when a Sovereign Auditor places it under review pending resolution of a structural concern. The record is not terminal in the FROZEN state: it can transition to `ANCHORED`, `CANCELLED`, or `REVOKED` depending on the auditor's finding. While FROZEN, no further state transitions may be initiated by an Engineer or below; only a Sovereign Auditor or the Board may alter the state. FROZEN records do not satisfy the sovereign evidence standard for the purposes of dispute resolution or Board inspection.

### E.20 — What must an operator do before closing a `DisputeResolutionPack`?

*Model answer (3 marks).* Before closing a `DisputeResolutionPack`, the operator must confirm: (1) the disputed party has received the pack and acknowledged receipt in writing, (2) all proofs in the pack are anchored and not in `anchor_pending` state, (3) the Sovereign Auditor has countersigned the pack, (4) the closing act is recorded in the Sentinel case with the auditor's reference and the KoreChain anchor for the closing record, and (5) a summary is submitted to the Board registry within 5 working days of closure.

## 9. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

The mock examination is calibrated to the same difficulty curve as the live sitting. Section B (scenario) is the most commonly failed section; candidates who score below 35 of 70 in the mock should invest additional time in the worked exemplars in the handbook before the live sitting.

| Feedback Area | Action if Below Threshold |
|---|---|
| Conceptual gaps (Section A) | Re-read handbook Sections 4–5; re-sit Section A questions |
| Scenario response (Section B) | Complete lab runbook exercises 1–6 again; practise under timed conditions |
| Artefact inspection (Section C) | Review canonical data model tables; practise SQL queries from runbook |
| Doctrinal essay (Section D) | Re-read handbook Sections 2–3 and 11; draft the essay with word-limit discipline |
| Overall below pass | Full handbook re-read; additional viva preparation session with faculty |


## 10. Supplementary Question Bank

The following questions supplement the main mock. Faculty use these questions as alternates in the live sitting or as additional practice material.

### 10.1 Section A supplementary (3 marks each)

**S-A.01** What is the `ExclusionProof` and when must it be issued?

*Model answer.* The `ExclusionProof` is a cryptographic proof that a given evidence reference is absent from the current `MerkleRoot` batch. It must be issued when a third party (such as a regulator or dispute resolution panel) requests confirmation that a specific record is not included in an anchor batch. The owning subsystem is `KoreChain.Validators`. Failing to issue an `ExclusionProof` when required is a Moderate Honour breach.

---

**S-A.02** Name the `RootCommitSchedule` and state its cadence.

*Model answer.* The `RootCommitSchedule` is the KoreChain-managed schedule that triggers Merkle tree compaction and root commitment. The default cadence is every 15 minutes. The cadence is not adjustable per-operator; it is a corridor-level configuration set by the Academy Infrastructure Team. An Engineer may not modify the schedule.

---

**S-A.03** Describe `CASE_OPEN` and the 60-minute obligation it creates.

*Model answer.* `CASE_OPEN` is the initial state of a Sentinel case opened for an integrity or SLO breach in the Double Anchor & Proofs corridor. Once opened, the responsible operator has 60 minutes to either resolve the case (transition to `CASE_CLOSED`) or escalate to `CASE_ELEVATED`. Failure to act within 60 minutes is itself a breach. The case state and operator are recorded in the Sentinel audit log.

---

**S-A.04** What does the `AnchorCompactor` do with `anchor_pending=true` records?

*Model answer.* The `AnchorCompactor` collects all `korechain_fabric` records with `anchor_pending=true` for the corridor, computes a Merkle tree from their leaf hashes, commits the root to KoreChain, and updates the records to `anchor_pending=false` with the `anchor_tx_id` set to the KoreChain transaction identifier. Records that remain at `anchor_pending=true` beyond 90 seconds after the compactor run represent an SLO breach.

---

**S-A.05** Define `state_code=12` (FROZEN) and describe the operator obligation.

*Model answer.* `state_code=12` (FROZEN) indicates that the associated record has been frozen by regulatory instruction, Honour Tribunal order, or automated dispute-lock. No further writes are permitted on the record while FROZEN. The operator obligation is to preserve the record in its current state, open a Sentinel case if not already open, and await instruction from the Sovereign Auditor or Honour Tribunal before any state transition.

---

**S-A.06** What is a `DisputeResolutionPack` and which regulatory anchor governs its content?

*Model answer.* A `DisputeResolutionPack` is a structured artefact assembling the `InclusionProof`, `AuditBundleEnvelope`, Sentinel case history, and operator attestation for a disputed evidence record. It is submitted to the Honour Tribunal or regulator as the sovereign defence of the record. RFC 6962 (Certificate Transparency) governs the proof format for inclusion evidence; FATF Rec 16 governs the travel-rule fields that must appear in the attestation.

---

**S-A.07** What is the LICK authentication floor for `ProofPortal` API calls?

*Model answer.* The LICK (Low-Integrity Cryptographic Key) floor requires all `ProofPortal` API calls to be authenticated with a minimum of HMAC-SHA256 LICK signing. This is the floor; installations operating at the Sovereign ceiling use RSA-4096 HSM signing. A request without a valid LICK signature is rejected with HTTP 401. The corridor does not accept API-key-only authentication.

---

**S-A.08** Name all four APO states and describe when each applies.

*Model answer.* APO (Asset Proof Object) states: VISIBLE — the asset proof is registered and visible to authorised parties but not yet confirmed spendable; DEPENDABLE — the proof has been anchored and is cryptographically confirmed; AVAILABLE — the asset is available for settlement operations; SPENDABLE — the asset has been released for sovereign spending under the full Honour Compact. An asset progresses through these states in order; no state may be skipped.

---

**S-A.09** What is the retention period for `DoubleAnchorReceipt` records?

*Model answer.* `DoubleAnchorReceipt` records must be retained for 7 years. This retention period is governed by MiCAR (EU Markets in Crypto-Assets Regulation) and MAS PS-N02 (Monetary Authority of Singapore Payment Services Notice N02). Deletion before 7 years is a Severe Honour breach and may constitute a regulatory offence in the applicable jurisdictions.

---

**S-A.10** What triggers a `ProofRevocation` and what is its anchor SLO?

*Model answer.* A `ProofRevocation` is triggered when an issued proof is found to be based on corrupt, incomplete, or fraudulently produced evidence. It may also be triggered by an Honour Tribunal order. Once triggered, the revocation must be anchored on KoreChain within 90 seconds (the immediate anchor SLO). All relying systems that hold a copy of the revoked proof must be notified within the Sentinel escalation chain.

---

### 10.2 Section B supplementary scenario

**S-B.01 — Concurrent anchor queue exhaustion**

Two settlement streams submitted 800 records to the corridor simultaneously at 14:29 UTC. The `AnchorCompactor` scheduled for 14:30 UTC processed 500 records and committed a root. The remaining 300 records are at `anchor_pending=true`. At 14:45 UTC (the next scheduled compactor run), the compactor fails due to a database connectivity error and does not run.

*(a)* What is the `state_code` of the 300 outstanding records at 14:46 UTC? (3 marks)

*(b)* Which SLO has been breached and at what timestamp? (4 marks)

*(c)* Describe the Sentinel case that must be opened. Include severity, trigger event, and affected record classification. (5 marks)

*(d)* Identify the applicable regulatory anchors for the SLO breach and the evidence failure. (4 marks)

*(e)* Write a Bond of Honour statement attributing personal responsibility for the recovery. (4 marks)

**Mark scheme — S-B.01**

| Component | Marks |
|---|---|
| state_code = anchor_pending (not compacted, not failed): still `anchor_pending=true` (state_code depends on configuration; pending breach flag applies) | 3 |
| SLO breach: anchor SLO is 90 seconds; breach occurred at 14:31:30 UTC (90 s after 14:30:00) | 4 |
| Sentinel case: CASE_ELEVATED; trigger: `ANCHOR_QUEUE_EXHAUSTION`; records: 300 affected `korechain_id` values | 5 |
| Regulatory anchors: ISO 20022 (settlement evidence SLO); FATF Rec 16 (travel-rule evidence); MiCAR Art. 70 (record integrity) | 4 |
| Bond of Honour: personal, specific, names affected records, states corrective obligation | 4 |


## 11. Viva Question Bank

The following viva questions are drawn from the examination question bank. Faculty select five questions for each candidate's viva, rotating through the bank across a cohort.

| Number | Question | Tier |
|---|---|---|
| V.01 | Name the `DoubleAnchorReceipt` and describe its three most critical fields | Core |
| V.02 | What happens to `anchor_pending=true` records if the `AnchorCompactor` fails? | Core |
| V.03 | Describe the difference between an `InclusionProof` and an `ExclusionProof`. | Core |
| V.04 | What is the `RootCommitSchedule` cadence and why is it fixed? | Core |
| V.05 | Explain how the `HashChainLedger` detects a broken chain link. | Applied |
| V.06 | What is `state_code=12` and what operator actions are permitted on a FROZEN record? | Applied |
| V.07 | Name three regulatory anchors and the specific corridor obligation each creates. | Applied |
| V.08 | When must a `ProofRevocation` be issued? What is the anchor SLO? | Applied |
| V.09 | Describe the `ChainWitness` co-signing process and its quorum requirement. | Applied |
| V.10 | Assemble a `DisputeResolutionPack` from the following artefacts: [artefact list]. | Advanced |
| V.11 | Explain how the `AuditBundleEnvelope` differs from the `DoubleAnchorReceipt`. | Advanced |
| V.12 | A `MerkleRoot` is committed but external anchor fails. What is the sovereign status of inclusion proofs? | Advanced |
| V.13 | What is the LICK authentication floor and the sovereign ceiling for `ProofPortal` calls? | Core |
| V.14 | Describe the APO state machine from VISIBLE to SPENDABLE. | Core |
| V.15 | Write a Bond of Honour statement for an anchor queue exhaustion incident. | Honour |

**Viva mark scheme.** Each viva question is marked on a 4-point scale:

| Mark | Standard |
|---|---|
| 4 | Precise, attributable answer with doctrinal depth; no prompting required |
| 3 | Correct answer with minor imprecision; recovers on prompting |
| 2 | Partial answer; core concept understood but subsystem attribution or implication missing |
| 1 | Minimal answer; significant gaps; requires multiple prompts |
| 0 | No answer or incorrect concept |

Total viva marks (5 questions × 4 marks = 20 marks) are added to the written examination score. A candidate who scores 0 on any viva question related to Honour (V.15) is directed to an Honour supplementary interview regardless of overall examination score.


## 12. Extended Examination Reference

### 12.1 Examination-relevant subsystem table

| Subsystem | Engineer access level | Critical concept |
|---|---|---|
| `korechain_fabric` (PostgreSQL) | Read; escalate on anomaly | `anchor_pending`, `state_code` |
| `KoreChain` (Anchor Ledger) | Read only; monitor | `anchor_tx_id`, `merkle_root` |
| `KoreChain.Validators` | Monitor; escalate | `ChainWitness`, quorum |
| `HashChainLedger` (PostgreSQL) | Read; integrity check | `prev_hash`, `entry_hash` |
| `ProofPortal` (API) | Full read; proof request | `InclusionProof`, `ExclusionProof` |
| `AnchorCompactor` (Service) | Monitor; escalate | Batch run, `anchor_pending` flush |
| `AuditBundleEnvelope` (Store) | Read; submit for compliance | Bundle integrity, retention |
| `Sentinel` (Case System) | Open; escalate; close | Case state, escalation path |

### 12.2 Examination day checklist

| Step | Action |
|---|---|
| 1 | Confirm LICK entitlement is active for examination day |
| 2 | Review handbook Sections 4–5 (subsystems) and Section 14 (evidence SLO) |
| 3 | Review the top-10 examination concepts table (Section 20.2 of handbook) |
| 4 | Prepare Bond of Honour draft: practise personal attribution language |
| 5 | Confirm regulatory anchors: ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG, RFC 6962, NIST SP 800-107, ISO/IEC 27037 |
| 6 | Arrive at examination venue 15 minutes before session start |
| 7 | Do not bring unsanctioned materials; all permitted references are listed in the examination notice |

## 13. SLO and Threshold Reference

The following reference table summarises all examination-relevant SLO and threshold values.

| Parameter | Value | Source |
|---|---|---|
| Anchor SLO | 90 seconds from batch close | `RootCommitSchedule` configuration |
| `RootCommitSchedule` cadence | 15 minutes | KoreChain anchor contract |
| `ChainWitness` co-signing SLO | 60 minutes from root commit | Validator Operations agreement |
| Proof retrieval SLO (standard) | 5 seconds | `ProofPortal` API contract |
| Proof retrieval SLO (critical) | 2 seconds | `ProofPortal` API contract |
| Sentinel CASE_OPEN escalation SLO | 30 minutes from trigger | Honour Compact |
| Sentinel CASE_ELEVATED escalation SLO | 60 minutes from trigger | Honour Compact |
| `ProofRevocation` anchor SLO | 90 seconds (same as anchor SLO) | Revocation contract |
| Merkle tree max leaf count | 2,048 per batch | `AnchorCompactor` configuration |
| `HashChainLedger` entry window | Same as anchor SLO | Chain integrity contract |
| External anchor confirmation window | 30 minutes (retry up to 3×) | External Anchors corridor SLA |
| `AuditBundleEnvelope` retention | 7 years | Regulatory minimum (MiCAR/MAS) |
| Credential renewal (abbreviated re-attestation) | 12 months | Kore Academy |
| Credential renewal (full re-examination) | 24 months | Kore Academy |
| Bond of Honour submission SLO | Before Sentinel case closure | Honour Compact |

## 14. Regulatory Anchor Quick Reference

| Anchor | Full name | Obligation |
|---|---|---|
| ISO 20022 | Universal Financial Industry Message Scheme | Settlement evidence completeness and SLO compliance |
| FATF Rec 16 | Wire Transfer Rules | Travel-rule data anchoring; originator/beneficiary |
| MiCAR Art. 70 | EU Markets in Crypto-Assets Regulation | 5–7 year record retention; proof of transfer |
| MAS PS-N02 | MAS Payment Services Notice N02 | CDD anchor-linking; 5–7 year retention |
| UK JMLSG | Joint Money Laundering Steering Group | Transaction evidence; proof retrieval within 5 days |
| RFC 6962 | Certificate Transparency | External anchor publication proof |
| NIST SP 800-107 | SHA-2 Family of Hash Functions | Hash commitment persistence; integrity verification |
| ISO/IEC 27037 | Digital Evidence — Guidelines | Evidence integrity for dispute resolution |

## 15. Honour Compact Obligations Reference

Candidates are required to understand their Honour Compact obligations for the examination.

| Obligation | Description | Breach classification |
|---|---|---|
| Truthful evidence status reporting | Never represent a provisional pack as fully sovereign | Severe |
| Timely Sentinel case opening | Open `CASE_OPEN` within 30 minutes of trigger | Minor (first) |
| Personal Bond of Honour | Submit before Sentinel case closure; first-person, attributed | Minor if late; Severe if absent |
| SLO escalation | Escalate to `CASE_ELEVATED` when SLO is breached | Minor (first) |
| Role boundary compliance | Do not perform actions outside Engineer authorisation level | Moderate |
| Credential maintenance | Maintain current credential; re-attest on schedule | Moderate |
| CPD compliance | Accumulate minimum 12 CPD hours per credential year | Minor |

**Bond of Honour minimum standards.**

| Requirement | Example language |
|---|---|
| First-person attribution | "I, [name], accept personal responsibility for..." |
| Specific incident reference | Name the `korechain_id` values or batch identifier affected |
| Corrective obligation | State the specific corrective action and its deadline |
| Signature and timestamp | Wet or digital signature; timestamp in UTC |

**Common Bond of Honour failures.**

| Failure | Impact on mark |
|---|---|
| Written in third person | Scores 1 of 4 maximum |
| No specific incident reference | Scores 2 of 4 maximum |
| No corrective obligation stated | Scores 2 of 4 maximum |
| Verbatim Honour Compact recitation | Scores 1 of 4 maximum |
| Missing signature or timestamp | Scores 3 of 4 maximum |

## 16. Examination Anxiety Mitigation

Candidates who have completed examination preparation should note the following guidance from the Board of Examiners.

**Time management.**

| Section | Recommended approach |
|---|---|
| A (short-answer) | Allocate 2 minutes per question; move on if stuck; return at end of Section A |
| B (scenarios) | Spend 5 minutes reading before writing; allocate 27 minutes per scenario |
| C (artefact inspection) | Read each artefact carefully; answer what is asked, not what you know |
| D (essay) | Plan for 5 minutes before writing; 800 words is the maximum, not the target |

**Common mistakes under examination conditions.**

| Mistake | Effect |
|---|---|
| Answering a different question from the one asked | Zero marks for that component |
| Writing correct facts not relevant to the question | Marks awarded only for relevant content |
| Restating the scenario instead of answering | Scores 0 on comprehension components |
| Writing Bond of Honour in the third person | Capped at 1 of 4 marks |

## 17. Examination Integrity and Honour Compact

All candidates sitting this examination are bound by the Honour Compact. The following conduct rules apply specifically to examination sessions.

| Rule | Description |
|---|---|
| No reference materials | The Engineer examination is closed-book unless the Board explicitly states otherwise for a specific session |
| Attribution of work | All answers must be the candidate's own work |
| Timely submission | Answers submitted after the allocated time are marked at the discretion of the Board |
| Honest representation | Candidates must not represent guesses as certainties; uncertainty may be stated explicitly |
| Disclosure of prior exposure | Candidates who have seen examination questions before sitting must disclose this to the Board before the session begins |

Violation of examination conduct rules is treated as a Honour Compact breach and may result in credential suspension or permanent disqualification from the Engineer-tier track.

## 18. Post-Examination Feedback Process

After the examination, candidates receive a feedback report covering each section. The following table describes the feedback categories.

| Category | Description |
|---|---|
| Doctrine accuracy | Whether the stated facts match the DAP corridor doctrine |
| Scenario judgement | Whether the corrective actions stated are appropriate and complete |
| Honour Compact compliance | Whether the Bond of Honour statement meets minimum standards |
| Regulatory citation | Whether the regulatory anchors cited are correct and relevant |
| Completeness | Whether all required artefacts and steps were named |

Candidates who fail may request a detailed feedback session with the Lead Faculty within 14 calendar days of receiving their result.

Candidates who do not appeal within the 10-business-day window waive their right to appeal, except in cases of proven administrative error where the Registrar may grant an extension at their sole discretion.

The appeal panel decision is communicated in writing and is added to the candidate's permanent examination record. The record is available to the candidate on request at any time while the credential remains active.

All appeal outcomes are final and binding. The appeal panel's written decision is issued within 15 business days of receipt of the formal appeal submission.

*End of mock examination.*

*Kore Academy DAP Engineer Mock Examination � approved by the Board of Examiners.*
