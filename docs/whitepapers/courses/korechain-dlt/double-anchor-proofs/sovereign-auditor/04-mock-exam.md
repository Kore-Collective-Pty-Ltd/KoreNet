# KoreChain-DLT — Double Anchor & Proofs — Sovereign Auditor (KN-SA-DLT-DAP) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Sovereign Auditor credential (`KN-SA-DLT-DAP`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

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

- Pass: 150 of 200 (75%).
- Distinction: 180 of 200 (90%).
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

*Model answer (3 marks).* `ExclusionProof` satisfies the pillar: *'Proof retention, rotation, and revocation.'*.  It does this by proof that a claimed leaf is not in a committed root.  The pillar is tested in Section D.


### A.05 — Describe the evidence artefact produced by a successful `ProofRetentionPolicy` operation.

*Model answer (3 marks).* A successful `ProofRetentionPolicy` operation produces a signed record with: (1) `proofretentionpolicy_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.06 — Define `ProofRevocation` and explain its role in `PostgreSQL (Fabric.Data)`.

*Model answer (3 marks).* `ProofRevocation`: Documented revocation of a previously published proof.  Within `PostgreSQL (Fabric.Data)` it satisfies the pillar *'Audit-chain integrity under institutional review.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.07 — What sovereign action results from a `AnchorCompactor` failure in `KoreChain`?

*Model answer (3 marks).* A `AnchorCompactor` failure in `KoreChain` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.08 — Which regulatory anchor governs `ChainWitness` operations?

*Model answer (3 marks).* `ChainWitness` operations are governed by NIST SP 800-107 (hash function security recommendations).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.09 — What doctrinal pillar does `HashChainLedger` satisfy?

*Model answer (3 marks).* `HashChainLedger` satisfies the pillar: *'Merkle root construction and witness retention.'*.  It does this by sHA-256 forward-chained audit log.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `RootCommitSchedule` operation.

*Model answer (3 marks).* A successful `RootCommitSchedule` operation produces a signed record with: (1) `rootcommitschedule_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — Define `DisputeResolutionPack` and explain its role in `KoreChain.Validators`.

*Model answer (3 marks).* `DisputeResolutionPack`: Evidence bundle for cryptographic dispute resolution.  Within `KoreChain.Validators` it satisfies the pillar *'Proof retention, rotation, and revocation.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.12 — What sovereign action results from a `ProofPortal` failure in `PostgreSQL (Fabric.Data)`?

*Model answer (3 marks).* A `ProofPortal` failure in `PostgreSQL (Fabric.Data)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.13 — Which regulatory anchor governs `AuditBundleEnvelope` operations?

*Model answer (3 marks).* `AuditBundleEnvelope` operations are governed by NIST SP 800-107 (hash function security recommendations).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.14 — What doctrinal pillar does `ForensicReplayKit` satisfy?

*Model answer (3 marks).* `ForensicReplayKit` satisfies the pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny'*.  It does this by tool reproducing a proof from raw ledger data.  The pillar is tested in Section D.


### A.15 — Describe the evidence artefact produced by a successful `WitnessLedger` operation.

*Model answer (3 marks).* A successful `WitnessLedger` operation produces a signed record with: (1) `witnessledger_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.16 — Define `DoubleAnchorReceipt` and explain its role in `KoreChain`.

*Model answer (3 marks).* `DoubleAnchorReceipt`: Pair (DB write, chain anchor) emitted atomically.  Within `KoreChain` it satisfies the pillar *'Merkle root construction and witness retention.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.17 — What sovereign action results from a `MerkleRoot` failure in `KoreChain.Validators`?

*Model answer (3 marks).* A `MerkleRoot` failure in `KoreChain.Validators` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.18 — Which regulatory anchor governs `InclusionProof` operations?

*Model answer (3 marks).* `InclusionProof` operations are governed by NIST SP 800-107 (hash function security recommendations).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.19 — What doctrinal pillar does `ExclusionProof` satisfy?

*Model answer (3 marks).* `ExclusionProof` satisfies the pillar: *'Cross-ledger reconciliation with cryptographic witness.'*.  It does this by proof that a claimed leaf is not in a committed root.  The pillar is tested in Section D.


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
  "corridor_ref": "corridor:production:double-anchor-proofs-sa",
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
  "corridor_ref": "corridor:production:double-anchor-proofs-sa",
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
  "corridor_ref": "corridor:production:double-anchor-proofs-sa",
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

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 150 of 200. Distinction threshold: 180 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
