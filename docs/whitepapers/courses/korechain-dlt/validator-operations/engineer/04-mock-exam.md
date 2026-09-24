# KoreChain-DLT — Validator Operations — Engineer (KN-E-DLT-VO) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Engineer credential (`KN-E-DLT-VO`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

1. Genesis pipeline — stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability — DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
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

### A.01 — Define `GenesisPipeline` and explain its role in `KoreChain.Validators`.

*Model answer (3 marks).* `GenesisPipeline`: Validator activation pipeline with cryptographic stage gates.  Within `KoreChain.Validators` it satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.02 — What sovereign action results from a `ValidatorKeyHierarchy` failure in `KoreChain`?

*Model answer (3 marks).* A `ValidatorKeyHierarchy` failure in `KoreChain` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.03 — Which regulatory anchor governs `BFTQuorum` operations?

*Model answer (3 marks).* `BFTQuorum` operations are governed by ISO/IEC 27035 (Incident management).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.04 — What doctrinal pillar does `EpochRotation` satisfy?

*Model answer (3 marks).* `EpochRotation` satisfies the pillar: *'Slashing conditions and forfeiture ledger.'*.  It does this by periodic epoch boundary with validator set commitment.  The pillar is tested in Section D.


### A.05 — Describe the evidence artefact produced by a successful `SlashingLedger` operation.

*Model answer (3 marks).* A successful `SlashingLedger` operation produces a signed record with: (1) `slashingledger_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.06 — Define `DoubleSignGuard` and explain its role in `KoreMesh (validator transport)`.

*Model answer (3 marks).* `DoubleSignGuard`: Detector preventing double-signing across forks.  Within `KoreMesh (validator transport)` it satisfies the pillar *'Disaster recovery with deterministic replay.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.07 — What sovereign action results from a `SafetyLivenessPair` failure in `KoreChain.Validators`?

*Model answer (3 marks).* A `SafetyLivenessPair` failure in `KoreChain.Validators` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.08 — Which regulatory anchor governs `ValidatorDossier` operations?

*Model answer (3 marks).* `ValidatorDossier` operations are governed by MAS Notice PSN02 (PT & DPT operators).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.09 — What doctrinal pillar does `AttestationGossip` satisfy?

*Model answer (3 marks).* `AttestationGossip` satisfies the pillar: *'Epoch rotation and key hygiene.'*.  It does this by peer gossip channel carrying attestations across mesh.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `ConsensusReplay` operation.

*Model answer (3 marks).* A successful `ConsensusReplay` operation produces a signed record with: (1) `consensusreplay_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — Define `CheckpointManifest` and explain its role in `KoreChain`.

*Model answer (3 marks).* `CheckpointManifest`: Committed checkpoint block enforced every N epochs.  Within `KoreChain` it satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.12 — What sovereign action results from a `BondSlashSchedule` failure in `KoreMesh (validator transport)`?

*Model answer (3 marks).* A `BondSlashSchedule` failure in `KoreMesh (validator transport)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.13 — Which regulatory anchor governs `FinalityCertificate` operations?

*Model answer (3 marks).* `FinalityCertificate` operations are governed by BIS Principles for Financial Market Infrastructures.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.14 — What doctrinal pillar does `ValidatorUptimeSLO` satisfy?

*Model answer (3 marks).* `ValidatorUptimeSLO` satisfies the pillar: *'BFT quorum maths and threshold-signature operation.'*.  It does this by 99.95 % block-signing availability SLO per epoch.  The pillar is tested in Section D.


### A.15 — Describe the evidence artefact produced by a successful `EpochRetroAttestation` operation.

*Model answer (3 marks).* A successful `EpochRetroAttestation` operation produces a signed record with: (1) `epochretroattestation_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.16 — Define `GenesisPipeline` and explain its role in `KoreChain.Validators`.

*Model answer (3 marks).* `GenesisPipeline`: Validator activation pipeline with cryptographic stage gates.  Within `KoreChain.Validators` it satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.17 — What sovereign action results from a `ValidatorKeyHierarchy` failure in `KoreChain`?

*Model answer (3 marks).* A `ValidatorKeyHierarchy` failure in `KoreChain` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.18 — Which regulatory anchor governs `BFTQuorum` operations?

*Model answer (3 marks).* `BFTQuorum` operations are governed by ISO/IEC 27035 (Incident management).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.19 — What doctrinal pillar does `EpochRotation` satisfy?

*Model answer (3 marks).* `EpochRotation` satisfies the pillar: *'Slashing conditions and forfeiture ledger.'*.  It does this by periodic epoch boundary with validator set commitment.  The pillar is tested in Section D.


### A.20 — Describe the evidence artefact produced by a successful `SlashingLedger` operation.

*Model answer (3 marks).* A successful `SlashingLedger` operation produces a signed record with: (1) `slashingledger_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.



## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone.

### B.01 — Scenario 1 (24 marks)

**Scenario.** A production operator submits a signed `EpochRotation` envelope to `KoreChain.Validators`. The gateway accepts the LICK signature. `KoreChain.Validators` processes the request. Three seconds later, `KoreChain` emits a `SlashingLedger` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.01.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Slashing conditions and forfeiture ledger.'* and the pillar *'Validator observability — DriftScore, QuestLedger.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `EpochRotation` record with its anchor transaction; (2) the `SlashingLedger` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *SOC 2 Type II* and *IOSCO Principles for the oversight of ETN/ETP markets*. Under *SOC 2 Type II*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** A production operator submits a signed `SafetyLivenessPair` envelope to `KoreChain.Validators`. The gateway accepts the LICK signature. `KoreChain.Validators` processes the request. Three seconds later, `KoreChain` emits a `ValidatorDossier` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.02.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Genesis pipeline — stage-gated validator activation.'* and the pillar *'BFT quorum maths and threshold-signature operation.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `SafetyLivenessPair` record with its anchor transaction; (2) the `ValidatorDossier` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *BIS Principles for Financial Market Infrastructures* and *MAS Notice PSN02 (PT & DPT operators)*. Under *BIS Principles for Financial Market Infrastructures*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A production operator submits a signed `ConsensusReplay` envelope to `KoreChain.Validators`. The gateway accepts the LICK signature. `KoreChain.Validators` processes the request. Three seconds later, `KoreChain` emits a `CheckpointManifest` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.03.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Slashing conditions and forfeiture ledger.'* and the pillar *'Validator observability — DriftScore, QuestLedger.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.03.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `ConsensusReplay` record with its anchor transaction; (2) the `CheckpointManifest` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.03.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *SOC 2 Type II* and *IOSCO Principles for the oversight of ETN/ETP markets*. Under *SOC 2 Type II*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.



## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action.

### C.01 — `GenesisPipeline` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "genesispipel_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:validator-operations-e",
  "persona_ref": "persona:kn:prod:validator-operations:operator-007",
  "state_code": 1,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0007",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.01.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Genesis pipeline — stage-gated validator activation.'*. (2) The `state_code` of 1 requires verification against the canonical enum for `GenesisPipeline` in `KoreChain.Validators`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.01.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `GenesisPipeline` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.02 — `SlashingLedger` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "slashingledg_id": "550e8400-e29b-41d4-a716-446655440002",
  "corridor_ref": "corridor:production:validator-operations-e",
  "persona_ref": "persona:kn:prod:validator-operations:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Validator observability — DriftScore, QuestLedger.'*. (2) The `state_code` of 2 is not a valid canonical state code; the canonical states are 0=REJECTED, 1=ACCEPTED, 3=CANCELLED, 5=STUCK. Candidates must identify this as a doctrinal error for `SlashingLedger` in `KoreChain`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `SlashingLedger` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `AttestationGossip` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "attestationg_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:validator-operations-e",
  "persona_ref": "persona:kn:prod:validator-operations:operator-007",
  "state_code": 3,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0015",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.03.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Epoch rotation and key hygiene.'*. (2) The `state_code` of 3 requires verification against the canonical enum for `AttestationGossip` in `KoreMesh (validator transport)`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.03.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `AttestationGossip` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.



## 7. Section D — Doctrinal Essay (40 marks)

### D.01 — Doctrinal essay (40 marks)

**Essay question.** Describe the doctrinal posture of the Kore Nation with respect to the Validator Operations track. Your essay must:

1. State and defend each of the seven sovereign pillars for the track.
2. Explain how `GenesisPipeline` and `ValidatorKeyHierarchy` interact to produce sovereign evidence.
3. Identify the regulatory anchors that apply and explain the Kore Nation's compliance posture.
4. Describe a failure scenario in `KoreChain.Validators` and explain how the sovereign posture guards against it.
5. Explain what the Bond of Honour requires of a holder of this credential.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Sovereign pillars — stated and defended | 10 |
| `GenesisPipeline`/`ValidatorKeyHierarchy` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 140 of 200. Distinction threshold: 170 of 200.


## 8. Paper 1 — Feedback and Closing Statement

Candidates receive written feedback on Paper 1 within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

---

# Paper 2 — Validator Operations Engineer

## 9. Paper 2 — Instructions

Paper 2 tests engineering application, state-machine analysis, and systems-level diagnosis. Bloom ceiling: Apply and Analyse. The same 200-mark structure applies. Pass threshold: 140 of 200. Distinction threshold: 170 of 200. Time: 3 hours 30 minutes.

### 9.1 Mark allocation

| Section | Weight | Marks |
|---|---:|---:|
| P2-A — Engineering short-answer | 30% | 60 |
| P2-B — Systems scenario | 35% | 70 |
| P2-C — Artefact engineering | 15% | 30 |
| P2-D — Analytical essay | 20% | 40 |
| **Total** | **100%** | **200** |

---

## 10. Section P2-A — Engineering Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers require engineering-level precision: state machine transitions, threshold proofs, command fragments, or failure-mode analysis.

### P2-A.01 — A corridor runs N=9 validators. Three validators fail simultaneously. Does `BFTQuorum` still reach threshold? Show the calculation.

*Model answer (3 marks).* Threshold = ⌈2×9/3⌉+1 = ⌈6⌉+1 = 7. With 3 failures, 6 validators remain. 6 < 7. BFTQuorum does NOT reach threshold. Finality halts. This is a safety-over-liveness resolution: the chain halts rather than finalise with 6 of 9 signatures.

### P2-A.02 — Describe the state-machine transitions for a successful `EpochRotation` record, from initial write to final anchor.

*Model answer (3 marks).* Initial write: `state_code=5` (STUCK, pending epoch ceremony). HSM key-commitment success: transitions to KEY_COMMITTED. BFTQuorum manifest updated: transitions to QUORUM_INCLUDED. Anchor queue accepts: `anchor_tx_id` populated, `anchor_pending` set to `false`, `state_code=1` (ACCEPTED). All transitions must complete within the epoch boundary window.

### P2-A.03 — The `ValidatorUptimeSLO` is 99.5%. Across an epoch of 32,000 blocks, how many blocks may a validator miss without breaching the SLO?

*Model answer (3 marks).* Maximum allowable misses = 32,000 × (1 − 0.995) = 32,000 × 0.005 = 160 blocks. A validator may miss at most 160 blocks in a 32,000-block epoch without breaching the 99.5% SLO floor.

### P2-A.04 — An engineer is writing a `ValidatorDossier` record. The legal entity has changed. List the exact sequence of engineering steps required.

*Model answer (3 marks).* (1) Update `legal_entity_ref` field in the dossier payload. (2) Re-generate LICK signature at ECDSA_P256 or higher (not HMAC-SHA256 for legal-entity records). (3) Submit to gateway — gateway validates LICK level. (4) Confirm `state_code=1` in response. (5) Confirm `anchor_tx_id` is populated within 90 seconds. (6) Verify `anchor_pending=false` in the record state. MAS Notice PSN02 requires this sequence to be fully auditable.

### P2-A.05 — `DoubleSignGuard` emits a detection event for V-012. Which field on the `SlashingLedger` record changes first, and what triggers the BondSlashSchedule calculation?

*Model answer (3 marks).* The `state_code` is set to `1` (ACCEPTED) by `KoreChain.Validators` automatically upon `DoubleSignGuard` confirmation. The `BondSlashSchedule` calculation is triggered by the transition to `state_code=1`. The calculation runs against the validator's posted bond quantum in the current corridor bond register.

### P2-A.06 — A `CheckpointManifest` at epoch 60 has a broken hash chain. What is the `INTEGRITY-FAILURE` sub-classification and what engineering action is required?

*Model answer (3 marks).* The sub-classification is `INTEGRITY-FAILURE:CHAIN_BREAK`. Engineering action: (1) halt any `ConsensusReplay` attempt immediately; (2) trace the hash chain back to the last valid checkpoint (epoch 59 or earlier); (3) open `CASE_ELEVATED` in Sentinel; (4) the Sovereign Auditor issues a `SovereignIntervention` clearance specifying the valid replay start point before any DR is attempted.

### P2-A.07 — Describe the fields that must be present in a `SovereignIntervention` clearance before `ConsensusReplay` is activated.

*Model answer (3 marks).* Required fields: `intervention_id` (UUIDv4); `corridor_ref`; `replay_start_block`; `checkpoint_anchor_ref` (pointing to the last valid `CheckpointManifest`); `activation_reason` (free text); `sovereign_auditor_ref` (credentialled auditor identity); `recorded_at` timestamp; `lick_level` (minimum ECDSA_P256 for an intervention record). The `anchor_tx_id` must be populated within 90 seconds of the record being written.

### P2-A.08 — Describe the engineering failure mode if a `FinalityCertificate` is issued before BFTQuorum threshold is confirmed, in terms of downstream record integrity.

*Model answer (3 marks).* Downstream records that reference the premature `FinalityCertificate` — including settlement confirmations, `APO` state transitions, and corridor balance updates — are built on invalid finality. If the certificate is later revoked, all downstream records referencing it are suspect and must be re-reviewed under `ForensicReplayKit`. The `REPLAY_VERIFIED` / `REPLAY_FAILED: raw_leaf_hash_mismatch` result governs whether each downstream record is valid.

### P2-A.09 — A validator's SUSPENDED state must be cleared. List the engineering preconditions in order.

*Model answer (3 marks).* (1) The `SlashingLedger` investigation is closed by the Sovereign Auditor. (2) A `SovereignIntervention` clearance record is written authorising restoration. (3) A fresh epoch key ceremony is conducted in HSM — producing a new `ValidatorKeyHierarchy` record with `hsm_attestation_ref` populated. (4) The new key is submitted to the genesis pipeline for epoch inclusion. (5) The validator transitions to ACTIVE only after the `GenesisPipeline` stage-gate completes successfully.

### P2-A.10 — Explain the engineering relationship between `SafetyLivenessPair` and the ⌈2N/3⌉+1 formula.

*Model answer (3 marks).* The ⌈2N/3⌉+1 formula is the mathematical expression of the safety property. If ≥⌈2N/3⌉+1 validators agree, no conflicting block can also have ≥⌈2N/3⌉+1 agreement (because the two honest sets would overlap, contradicting the fault model). The liveness property (the chain continues to produce blocks) is sacrificed when fewer than ⌈2N/3⌉+1 validators are active — the chain halts rather than compromise safety.

### P2-A.11 — A genesis pipeline automation run transitions a record from KEY_COMMITTED to QUORUM_INCLUDED but the anchor write takes 150 seconds. What monitoring alert fires?

*Model answer (3 marks).* The anchor write SLO is 90 seconds. At 150 seconds, `anchor_pending=true` beyond SLO triggers automatic escalation to `CASE_ELEVATED` in Sentinel. The engineering team must investigate the anchor queue. If the delay extends to 300 seconds (batch-compaction SLO), the on-call Sovereign Auditor is notified for potential corridor suspension.

### P2-A.12 — A genesis pipeline stage-1 rejection writes `state_code=0`. Is the operator permitted to re-use the same activation record by updating it and re-submitting?

*Model answer (3 marks).* No. A rejected record with `state_code=0` is terminal. The operator must submit an entirely new activation record with a corrected `ValidatorDossier`. The rejected record is retained for 2555 days under MAS Notice PSN02. Two rejections within 12 months for the same legal entity trigger `CASE_ELEVATED` automatically.

### P2-A.13 — An `AttestationGossip` propagation audit reveals that V-008 missed 4 consecutive epochs. Which KoreMesh engineering metric must the engineer review first?

*Model answer (3 marks).* The first metric is the per-epoch `AttestationGossip` receive count for V-008 — this reveals whether attestations were sent but not received (partition) or not sent at all (validator failure). If attestations were sent (seen in the V-008 send log) but not received by peers (absent from peer receive logs), the failure is in KoreMesh routing, not the validator itself.

### P2-A.14 — An anchor write completes in 88 seconds. Is the evidence SLO met?

*Model answer (3 marks).* Yes. The write SLO is 90 seconds. At 88 seconds, `anchor_tx_id` is populated and `anchor_pending` is set to `false` within the SLO window. No Sentinel alert fires.

### P2-A.15 — An engineer discovers a `SlashingLedger` entry that is 11 years old. May it be deleted without a Sovereign Auditor sign-off?

*Model answer (3 marks).* No. Although the entry is past the minimum 3650-day retention threshold, the engineer may not delete it unilaterally. A Sovereign Auditor must sign off a deletion authorisation record. The engineer must verify that no extension trigger is active (criminal referral, open Board escalation, ongoing investigation) before requesting the authorisation.

### P2-A.16 — A `ValidatorKeyHierarchy` record has `lick_level=HMAC_SHA256`. Is this the floor or above the floor? What is the sovereign ceiling for key records?

*Model answer (3 marks).* HMAC_SHA256 is the floor — it is the minimum acceptable LICK level. For `ValidatorKeyHierarchy` records carrying epoch keys, the sovereign ceiling is RSA-4096 HSM. The ceiling is recommended but not mandatory; the floor is mandatory.

### P2-A.17 — Describe the engineering flow when KoreMesh isolates more than N/3 validators.

*Model answer (3 marks).* When more than N/3 validators are isolated, the BFTQuorum threshold cannot be reached by the remaining validators. `AttestationGossip` messages from the isolated set are not received by the active set. `FinalityCertificate` issuance halts. The engineering flow: (1) KoreMesh partition is detected via gossip receive-count monitoring; (2) Sentinel `CASE_OPEN` is created; (3) the on-call engineer investigates routing; (4) if the partition exceeds 15 minutes, the Sovereign Auditor is notified.

### P2-A.18 — `anchor_pending=true` is detected 300 seconds after a `BFTQuorum` block-signature record was written. What two escalation actions are now in effect?

*Model answer (3 marks).* (1) `CASE_ELEVATED` in Sentinel was triggered at 90 seconds (write-SLO breach). (2) On-call Sovereign Auditor notification at 300 seconds (batch-compaction SLO breach). Both actions are automatic. The engineer must acknowledge both and post an operational note documenting the anchor queue investigation steps.

### P2-A.19 — A genesis pipeline activation has been STUCK for 72 hours. All retries have failed. What is the exact engineering constraint on the engineer's next action?

*Model answer (3 marks).* The engineer may not attempt further automation retries or manual state overrides without a `SovereignIntervention` clearance from the Sovereign Auditor. The constraint is: no unilateral state transition on a STUCK sovereign record. The engineer raises `CASE_ELEVATED` (if not already raised), escalates to the Sovereign Auditor, and waits for the intervention record before any remediation action.

### P2-A.20 — An engineer discovers that a `FinalityCertificate` was issued for a block with `signature_count=4` when N=7 (threshold=6). The certificate is anchored. What does the Bond of Honour require?

*Model answer (3 marks).* Bond of Honour obligations: (1) immediately halt any further operations relying on the false finality; (2) preserve the `FinalityCertificate`, `BFTQuorum` record, and all issuance pipeline logs; (3) notify the on-call Sovereign Auditor within 30 minutes; (4) open `CASE_ELEVATED` in Sentinel; (5) do not attempt to revoke or correct any record — correction requires `SovereignIntervention`. The engineer is forbidden from unilateral remediation; the Bond requires full disclosure before any recovery action.

---

## 11. Section P2-B — Systems Scenario Questions (70 marks)

Three systems scenarios at Apply and Analyse level. The candidate must reason from engineering evidence to diagnosis and construct the correct sovereign response.

### P2-B.01 — Epoch Key Ceremony Automation Failure (24 marks)

**Scenario.** At epoch 200 boundary, the HSM ceremony automation fails for three of five validators (V-003, V-007, V-009). The `EpochRotation` record for epoch 200 is written with `state_code=5`. V-003 begins signing epoch 201 blocks with its expired epoch-200 key. `DoubleSignGuard` does not flag it because the expired key remains in the valid-key cache (a known cache-invalidation bug). At block 800010, V-007 begins signing with its epoch-200 key. At this point two validators are producing attestations with expired keys.

**P2-B.01.1 (8 marks).** Apply the BFTQuorum formula for N=5. What is the threshold? How many validators are now producing potentially tainted attestations? Does this affect the threshold, and if so, how?

*Model answer.* Threshold = ⌈2×5/3⌉+1 = 5. Two of the five validators (V-003, V-007) are signing with expired keys. The threshold is still 5 — the formula does not change. However, 2 of the 5 attestations in any threshold-signature set may be produced with expired keys. The engineering concern is not the count but the key provenance: the BFTQuorum threshold-signature that includes expired-key attestations is cryptographically valid but sovereign-evidence-invalid. All `FinalityCertificates` issued with tainted attestations must be reviewed.

**P2-B.01.2 (8 marks).** Describe the engineering containment actions and their precise order. Name the record produced at each step.

*Model answer.* (1) HSM emergency revocation of epoch-200 keys for V-003 and V-007 — produces HSM revocation records. (2) Remove V-003 and V-007 from the BFTQuorum active set — the set drops to N=3 (only V-001, V-002, V-005 with valid epoch-201 keys); BFTQuorum threshold is now 3 (⌈2×3/3⌉+1 = 3); finality continues with 3 validators while remediation proceeds. (3) Open `CASE_ELEVATED` in Sentinel — produces Sentinel incident record. (4) Notify on-call Sovereign Auditor within 30 minutes — Sovereign Auditor opens investigation. (5) Preserve all `DoubleSignGuard` cache logs and epoch-200 key ceremony logs. (6) No new epoch key ceremony for V-003/V-007 until Sovereign Auditor issues `SovereignIntervention` clearance.

**P2-B.01.3 (8 marks).** Using `ForensicReplayKit`, describe how the engineer determines which `FinalityCertificates` are tainted. What result codes indicate a valid versus tainted block?

*Model answer.* `ForensicReplayKit` is run against the block range 800000–800010 (the tainted window). For each block, `ForensicReplayKit` replays the `BFTQuorum` attestation aggregation using the canonical epoch-201 key registry. Blocks where the ⌈2N/3⌉+1 threshold is met using only valid epoch-201 keys return `REPLAY_VERIFIED`. Blocks where the threshold is only met by including the expired epoch-200 key attestations return `REPLAY_FAILED: raw_leaf_hash_mismatch` (the leaf hash of the expired-key attestation does not match the epoch-201 key tree). All blocks returning `REPLAY_FAILED` have their `FinalityCertificates` flagged for Sovereign Auditor review.


### P2-B.02 — Validator Set Integrity Under BFTQuorum Partition (24 marks)

**Scenario.** In epoch 211, N=7. A KoreMesh routing failure partitions the validator set into two groups: group A (V-001, V-002, V-003 — 3 validators) and group B (V-004, V-005, V-006, V-007 — 4 validators). Group B issues attestations for blocks 844000–844100. Group A does not receive these attestations. Group B's aggregate attestation count per block is 4. The BFTQuorum threshold for N=7 is 6.

**P2-B.02.1 (8 marks).** Does group B meet the BFTQuorum threshold independently? Prove it. What happens to the `FinalityCertificate` for block 844000?

*Model answer.* Threshold for N=7 = ⌈2×7/3⌉+1 = ⌈4.67⌉+1 = 5+1 = 6. Group B has 4 validators. 4 < 6. Group B does NOT meet threshold independently. The `FinalityCertificate` for block 844000 is NOT issued. The chain halts finality at block 843999.

**P2-B.02.2 (8 marks).** The partition heals after 55 minutes. Describe the engineering sequence for re-establishing finality. Which records are written and in what order?

*Model answer.* (1) KoreMesh reconnection log is written — records partition duration (55 minutes) and affected validators. (2) V-001, V-002, V-003 begin receiving `AttestationGossip` from V-004 through V-007 for blocks 844000 onward. (3) V-001 through V-003 add their own attestations for each pending block. (4) For block 844000, once 6 attestations are aggregated (threshold met), `KoreChain` issues the `FinalityCertificate` — this is written with `actual_finality_timestamp` (not the block timestamp). (5) `EpochRetroAttestation` records are written for V-001, V-002, V-003 covering the 55-minute gap period. (6) `ValidatorUptimeSLO` records for all 7 validators are updated to reflect the partition-induced SLO impact.

**P2-B.02.3 (8 marks).** Which regulatory anchors require the partition incident to be documented? Name the records that satisfy each anchor's requirement.

*Model answer.* (1) BIS PFMI — requires documentation of BFTQuorum integrity incidents; satisfied by the Sentinel `CASE_ELEVATED` dossier and the partition log. (2) ISO/IEC 27035 — requires incident management documentation; satisfied by the Sentinel incident record, the KoreMesh reconnection log, and the on-call Sovereign Auditor notification record. (3) SOC 2 Type II — requires operational continuity evidence; satisfied by the `ValidatorUptimeSLO` records and the `EpochRetroAttestation` records for the gap period. All records retained for 2555 days minimum.


### P2-B.03 — GenesisPipeline Security Bypass Analysis (22 marks)

**Scenario.** An internal audit reveals that V-077 was added to the BFTQuorum active set at epoch 195 without completing the genesis pipeline stage-3 (HSM commissioning). The `ValidatorKeyHierarchy` record for V-077 epoch 195 has `hsm_attestation_ref=null`. V-077 has been participating in BFTQuorum for 5 epochs (epochs 195–199). The corridor runs N=7.

**P2-B.03.1 (7 marks).** Analyse the security assumption degradation. How does one validator with an unverified key affect the BFTQuorum security model?

*Model answer.* The BFTQuorum security model assumes that all validators in the active set have undergone tamper-evident key generation. V-077's key was generated outside HSM; it may have been exported in plaintext. An adversary with access to V-077's private key could produce attestations that the BFTQuorum aggregation cannot distinguish from legitimate attestations. With N=7 and threshold=6, a single compromised validator reduces the true fault tolerance: the model assumes at most ⌊(N-1)/3⌋ = 2 Byzantine faults; V-077 is an unaudited participant that may represent a Byzantine fault the model has already "consumed" without knowing it.

**P2-B.03.2 (8 marks).** Name every record that must be produced to close the audit finding. Assign a retention period to each.

*Model answer.* (1) Audit finding record — 2555 days. (2) `ValidatorKeyHierarchy` record for V-077 epoch 195 (existing, with `hsm_attestation_ref=null`) — retained with an annotation: cannot be deleted, is evidence of the defect. 2555 days. (3) HSM commissioning log for epoch 195 key ceremony — shows whether an HSM was involved; 2555 days. (4) `SovereignIntervention` clearance record revoking V-077's epoch-195 key — 2555 days. (5) New `ValidatorKeyHierarchy` records for epochs 195–199 if retroactive re-signing is ordered; 2555 days each. (6) Sentinel `CASE_ELEVATED` dossier — 2555 days. (7) `ForensicReplayKit` run results for epochs 195–199 — 2555 days. If criminal referral is raised, all records carry no expiry.

**P2-B.03.3 (7 marks).** Should V-077 be immediately removed from the epoch 200 active set pending investigation? Justify using the sovereign pillar framework.

*Model answer.* Yes. The pillar *'Genesis pipeline — stage-gated validator activation'* exists precisely to prevent unverified validators from participating in BFTQuorum. V-077 bypassed the stage gate. Continued participation contaminates each epoch-200 `FinalityCertificate` with an unverified attestation. The pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny'* requires that any `FinalityCertificate` be producible with a full provenance audit — impossible while V-077 participates. The engineer must request `SovereignIntervention` to remove V-077 from the epoch-200 active set immediately, before any epoch-200 block is finalised.

---

## 12. Section P2-C — Artefact Engineering (30 marks)

Three defective artefacts. The candidate must identify all engineering defects, produce a corrected artefact, and specify the exact command or API call required to effect the correction.

### P2-C.01 — `EpochRotation` record with state-machine violation (10 marks)

**Defective artefact:**

```json
{
  "epochrotation_id": "7c3f2a11-0000-4b2c-9a1f-000000000001",
  "epoch_number": 215,
  "validator_set_hash": null,
  "epoch_key_commitment_hash": "sha256:abc123",
  "state_code": 5,
  "anchor_tx_id": null,
  "anchor_pending": true,
  "lick_level": "HMAC_SHA256",
  "recorded_at": "2024-03-01T00:00:00Z"
}
```

**P2-C.01.1 (4 marks).** List all engineering defects and identify the state-machine violation.

*Model answer.* (1) `validator_set_hash=null` — the epoch 215 validator set hash is absent; without it the record cannot prove which validators were committed to the epoch. (2) `state_code=5` (STUCK) — the record is stranded in a non-terminal state; this is the state-machine violation: STUCK must be resolved via `SovereignIntervention` before the record can transition to ACCEPTED. (3) `anchor_tx_id=null` with `anchor_pending=true` — the write-SLO is breached; `CASE_ELEVATED` should already be open.

**P2-C.01.2 (6 marks).** Produce the corrected artefact and specify the Sentinel command that the on-call engineer runs to acknowledge the write-SLO breach.

*Model answer.*
```json
{
  "epochrotation_id": "7c3f2a11-0000-4b2c-9a1f-000000000001",
  "epoch_number": 215,
  "validator_set_hash": "sha256:<epoch_215_validator_set_hash>",
  "epoch_key_commitment_hash": "sha256:abc123",
  "state_code": 1,
  "anchor_tx_id": "0x<korechain_anchor_tx>",
  "anchor_pending": false,
  "lick_level": "HMAC_SHA256",
  "recorded_at": "2024-03-01T00:00:00Z",
  "sovereign_intervention_ref": "<intervention_id>"
}
```
```bash
kore-sentinel case acknowledge \
  --case-id CASE-ELEVATED-<id> \
  --note "Epoch 215 rotation STUCK: anchor queue retry initiated, SovereignIntervention requested"
```


### P2-C.02 — `ValidatorKeyHierarchy` record with missing HSM attestation (10 marks)

**Defective artefact:**

```json
{
  "validatorkeyhi_id": "aa00bb11-1111-4c3d-b2e1-111111111111",
  "validator_id": "V-033",
  "epoch": 220,
  "key_type": "EPOCH_KEY",
  "hsm_attestation_ref": null,
  "public_key_pem": "-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9...",
  "state_code": 1,
  "anchor_tx_id": "0xdeadbeef00000001",
  "anchor_pending": false,
  "lick_level": "ECDSA_P256"
}
```

**P2-C.02.1 (4 marks).** Identify the engineering defect. Explain why `state_code=1` and a populated `anchor_tx_id` do not remediate the defect.

*Model answer.* The defect is `hsm_attestation_ref=null`. The ECDSA_P256 key was generated with no HSM attestation document. `state_code=1` and `anchor_tx_id` confirm the record is anchored — but what is anchored is a record asserting an unverified key. Anchoring the defect does not remediate it; it embeds it into sovereign evidence. The record must be treated as `INTEGRITY-FAILURE:BELOW_FLOOR` because the LICK-level claim (ECDSA_P256) cannot be verified without the HSM attestation.

**P2-C.02.2 (6 marks).* Produce the corrected artefact. Specify the HSM command fragment that generates the attestation document.

*Model answer.*
```json
{
  "validatorkeyhi_id": "aa00bb11-1111-4c3d-b2e1-111111111111",
  "validator_id": "V-033",
  "epoch": 220,
  "key_type": "EPOCH_KEY",
  "hsm_attestation_ref": "hsm-attest://v-033/epoch-220/ecdsa-p256",
  "public_key_pem": "-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9...",
  "state_code": 1,
  "anchor_tx_id": "0xdeadbeef00000001",
  "anchor_pending": false,
  "lick_level": "ECDSA_P256",
  "sovereign_intervention_ref": "<intervention_id_for_retroactive_attestation>"
}
```
```bash
# Generate HSM attestation for V-033 epoch 220 key
kore-hsm attest-key \
  --validator-id V-033 \
  --epoch 220 \
  --key-type EPOCH_KEY \
  --output hsm-attest://v-033/epoch-220/ecdsa-p256
```
If the key was not generated in HSM, the attestation command will fail. In that case the key must be revoked, a new key ceremony conducted in HSM, and a new `ValidatorKeyHierarchy` record written.


### P2-C.03 — `BFTQuorum` record with false-finality injection (10 marks)

**Defective artefact:**

```json
{
  "bftquorum_id": "cc22dd33-2222-4e4f-c3f2-222222222222",
  "block_height": 880000,
  "epoch": 220,
  "n_validators": 7,
  "signature_count": 4,
  "threshold": 6,
  "finality_certificate_id": "fc-880000-abc",
  "state_code": 1,
  "anchor_tx_id": "0xfeedcafe00000001"
}
```

**P2-C.03.1 (4 marks).** Prove mathematically that the finality certificate was issued incorrectly. State the exact sovereign evidence infraction classification.

*Model answer.* With N=7, threshold = ⌈2×7/3⌉+1 = ⌈4.67⌉+1 = 5+1 = 6. `signature_count=4 < 6`. The threshold is not met. The `FinalityCertificate` fc-880000-abc was issued for a sub-threshold block. The sovereign evidence infraction is: issuance of a `FinalityCertificate` without BFTQuorum threshold confirmation — a critical finality fabrication under IOSCO Principles.

**P2-C.03.2 (6 marks).* Produce the corrected artefact (state the record as it should be after `SovereignIntervention` revocation) and specify the `ForensicReplayKit` command to verify downstream impact.

*Model answer.*
```json
{
  "bftquorum_id": "cc22dd33-2222-4e4f-c3f2-222222222222",
  "block_height": 880000,
  "epoch": 220,
  "n_validators": 7,
  "signature_count": 4,
  "threshold": 6,
  "finality_certificate_id": null,
  "state_code": 0,
  "anchor_tx_id": "0xfeedcafe00000001",
  "revocation_note": "FinalityCertificate fc-880000-abc revoked under SovereignIntervention <id>: sub-threshold quorum (4 of 6 required).",
  "sovereign_intervention_ref": "<intervention_id>"
}
```
```bash
# Run ForensicReplayKit for downstream impact assessment
kore-frk replay \
  --start-block 880000 \
  --end-block 880100 \
  --finality-ref fc-880000-abc \
  --output-format json \
  | grep -E 'REPLAY_VERIFIED|REPLAY_FAILED'
```
Blocks returning `REPLAY_FAILED: raw_leaf_hash_mismatch` are those whose Merkle leaf hash does not match the canonical post-revocation tree; these are tainted and require Sovereign Auditor review.

---

## 13. Section P2-D — Analytical Essay (40 marks)

### P2-D.01 — Analytical essay (40 marks)

**Essay question.** Analyse the engineering failure modes that arise when the genesis pipeline's stage-gate controls are bypassed, and demonstrate how `ForensicReplayKit` can be used to determine the scope of BFTQuorum contamination. Your analysis must:

1. Describe the stage-gate model and identify the exact stage at which HSM commissioning is verified.
2. Analyse the security degradation: if one validator in a set of N bypasses HSM commissioning, how does this affect the Byzantine fault tolerance bound?
3. Describe the exact `ForensicReplayKit` result codes and explain what `REPLAY_FAILED: raw_leaf_hash_mismatch` means for a `FinalityCertificate`.
4. Name the regulatory anchors that are triggered and explain what evidence package each requires.
5. Explain the engineer's obligation under the Bond of Honour when they discover this defect in production.

*Word limit.* 1,600 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Stage-gate model and HSM commissioning stage identified | 8 |
| Byzantine fault tolerance degradation analysis | 8 |
| `ForensicReplayKit` result codes explained | 8 |
| Regulatory anchor evidence packages described | 10 |
| Bond of Honour obligation explained | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer provides a numerical example (specific N, specific fault tolerance bound), names exact result codes, cites IOSCO Principles by name, and frames the Bond of Honour obligation as a positive engineering duty — not merely a set of prohibitions.

---

## 14. Paper 2 — Feedback and Closing Statement

Paper 2 feedback is delivered in the same session as Paper 1 feedback. The combined mock report identifies which engineering failure modes the candidate did not diagnose correctly, which state-machine transitions were misidentified, and which regulatory anchors were not cited. Candidates who achieve distinction on both papers are invited to the engineering viva preparation workshop.
---

## 15. Examination Administration Notes

### 15.1 Permitted reference materials

The Engineer examination is a closed-book examination. No printed or electronic reference materials are permitted in the examination room. Candidates may not access the KoreChain documentation portal, the validator dossier, or any personal notes during the examination. The only materials provided are the examination paper, blank answer booklets, and a formula sheet listing the BFTQuorum formula, the APO state identifiers, and the TransactionState FROZEN code. The formula sheet is issued by the invigilator and collected at the close of the examination.

### 15.2 Time allocation guidance

Total examination time for Paper 1 is 240 minutes. The recommended time allocation is: Section A Short-Answer Questions, 60 minutes; Section B Scenario Questions, 70 minutes; Section C Artefact Inspection, 40 minutes; Section D Doctrinal Essay, 70 minutes. Total examination time for Paper 2 is 240 minutes with the same section-proportional allocation. Candidates who complete a section ahead of schedule should use remaining time for review rather than moving ahead.

### 15.3 Marking and moderation

Each paper is marked independently by two examiners. Where the two marks differ by more than five percentage points on any section, a third examiner moderates. The moderated mark is final. The Board of Examiners reviews all papers that result in a fail grade before the result is communicated to the candidate.

### 15.4 Special circumstances

Candidates who require accommodations due to disability or other certified circumstances must submit a Special Circumstances application to the Board of Examiners at least 14 days before the examination date. Approved accommodations are recorded in the candidate dossier and communicated to the invigilator. No accommodation may alter the substantive assessment criteria; only delivery adjustments — such as additional time or alternative answer format — are permissible. The existence of an accommodation is not disclosed to the marking examiners.

### 15.5 Result communication timeline

Mock examination results are communicated to candidates within 14 days of the sitting date. Results for the formal Engineer credential examination are communicated within 21 days. Appeals against examination results must be submitted in writing to the Board of Examiners within 14 days of result communication. The Board of Examiners issues its appeal decision within 30 days. A candidate whose appeal is upheld receives a revised result within five working days of the Board decision.

### 15.6 Record retention

All examination scripts, viva recordings, and laboratory submission records are retained for a minimum of 2555 days from the date of the sitting. Records are archived on KoreMesh and anchored on KoreChain. Candidates may request access to their own examination records by written application to the Board of Examiners. The Board responds within 30 days of a valid access request.

*End of mock examination.*
