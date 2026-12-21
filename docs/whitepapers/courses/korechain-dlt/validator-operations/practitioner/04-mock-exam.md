# KoreChain-DLT — Validator Operations — Practitioner (KN-P-DLT-VO) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Practitioner credential (`KN-P-DLT-VO`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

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

- Pass: 130 of 200 (65%).
- Distinction: 164 of 200 (82%).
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

*Model answer (3 marks).* `ValidatorUptimeSLO` satisfies the pillar: *'BFT quorum maths and threshold-signature operation'*.  It does this by 99.95 % block-signing availability SLO per epoch.  The pillar is tested in Section D.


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
  "corridor_ref": "corridor:production:validator-operations-p",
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
  "corridor_ref": "corridor:production:validator-operations-p",
  "persona_ref": "persona:kn:prod:validator-operations:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Validator observability — DriftScore, QuestLedger.'*. (2) `state_code=2` is not a valid canonical state; valid states are 0 (REJECTED), 1 (ACCEPTED), 3 (CANCELLED), 5 (STUCK). This record must be flagged as corrupted and escalated to a Sovereign Auditor for remediation.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `SlashingLedger` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `AttestationGossip` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "attestationg_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:validator-operations-p",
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

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 130 of 200. Distinction threshold: 164 of 200.


## 8. Paper 1 — Feedback and Closing Statement

Candidates receive written feedback on Paper 1 within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

---

# Paper 2 — Validator Operations Practitioner

## 9. Paper 2 — Instructions

Paper 2 covers advanced scenario analysis, artefact construction, and doctrinal synthesis. It carries the same 200-mark weight as Paper 1. The same thresholds apply (pass=65%, distinction=82%, Section B gate=35/70). Time: 3 hours 30 minutes.

Paper 2 is sat under the same Bond of Honour conditions as Paper 1. Any infraction is treated as a live examination infraction.

### 9.1 Mark allocation

| Section | Weight | Marks |
|---|---:|---:|
| P2-A — Applied short-answer | 30% | 60 |
| P2-B — Advanced scenario | 35% | 70 |
| P2-C — Artefact construction | 15% | 30 |
| P2-D — Doctrinal synthesis essay | 20% | 40 |
| **Total** | **100%** | **200** |

### 9.2 Time guidance

- P2-A: 55 minutes.
- P2-B: 75 minutes.
- P2-C: 35 minutes.
- P2-D: 30 minutes (plan) + 25 minutes (write) = 55 minutes.

---

## 10. Section P2-A — Applied Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Each model answer is more demanding than Paper 1; candidates must apply concepts to scenarios rather than define them in isolation.

### P2-A.01 — With N=7 validators active in epoch 42, what is the minimum BFTQuorum threshold, and what happens to a block if only 4 validators sign it?

*Model answer (3 marks).* The threshold is ⌈2×7/3⌉+1 = 6. A block signed by only 4 validators does not meet the ⌈2N/3⌉+1 threshold and cannot be finalised. `KoreChain` does not issue a `FinalityCertificate` for it. If three consecutive blocks are not finalised, the corridor enters a liveness-failure state and the Sovereign Auditor is notified immediately.

### P2-A.02 — A validator misses the epoch 88 boundary attestation. When is `EpochRetroAttestation` required, and what is the maximum window for submission?

*Model answer (3 marks).* `EpochRetroAttestation` is required when a validator misses the boundary-block attestation at the start of a new epoch. The retroactive attestation must be submitted within 12 hours of the epoch boundary. An `EpochRetroAttestation` submitted after 12 hours is rejected with `state_code=0` (REJECTED) and the validator's `DriftScore` is penalised. Failure to submit at all within the window triggers a `SlashingLedger` review.

### P2-A.03 — A production validator records 98.9% uptime across epoch 55. Has it breached `ValidatorUptimeSLO`? What is the regulatory consequence?

*Model answer (3 marks).* The `ValidatorUptimeSLO` floor for production corridors is 99.5%. At 98.9%, the validator is 0.6% below the SLO floor. A `DriftScore` alert is generated. Under SOC 2 Type II, the operator must document the SLO breach in the `ValidatorDossier` operational note for epoch 55 and open a remediation record. Continued breach across three consecutive epochs triggers `CASE_ELEVATED` in Sentinel.

### P2-A.04 — A validator operator changes the legal entity behind their `ValidatorDossier` without updating the record. Which regulatory anchor is breached and what is the corrective action?

*Model answer (3 marks).* The MAS Notice PSN02 requirement for accurate legal-entity records is breached. The corrective action is: (1) update the `ValidatorDossier` legal-entity record immediately; (2) obtain a new LICK signature on the updated record; (3) anchor the updated record on KoreChain within 90 seconds; (4) notify the Academy Registrar; (5) open a Sentinel note recording the gap period.

### P2-A.05 — `DoubleSignGuard` confirms a double-sign event for validator V-012 at block 99000. What `state_code` does the resulting `SlashingLedger` entry receive?

*Model answer (3 marks).* The `SlashingLedger` entry receives `state_code=1` (ACCEPTED) once `DoubleSignGuard` confirms the double-sign. The record is written by `KoreChain.Validators` automatically; the operator does not assign the state_code manually. The entry must be anchored within 90 seconds. The `sovereign_auditor_ref` field remains `null` until the Sovereign Auditor closes the investigation.

### P2-A.06 — A `CheckpointManifest` is absent for epoch 60. What doctrinal pillar does this violate, and what immediate action is required?

*Model answer (3 marks).* The absent `CheckpointManifest` violates the pillar *'Disaster recovery with deterministic replay.'* A `ConsensusReplay` cannot be reliably executed without a confirmed checkpoint. Immediate action: (1) halt DR activation pending review; (2) verify whether the checkpoint record was written but not anchored; (3) if the record is genuinely absent, open `CASE_ELEVATED` in Sentinel; (4) notify the Sovereign Auditor. No `ConsensusReplay` is attempted until the checkpoint gap is resolved.

### P2-A.07 — What pre-authorisation is required before `ConsensusReplay` is activated in a production corridor?

*Model answer (3 marks).* A `SovereignIntervention` clearance record must be written on KoreChain by a credentialled Sovereign Auditor before `ConsensusReplay` is activated. The clearance record must specify the replay start block, the checkpoint anchor, and the reason for activation. Any `ConsensusReplay` activated without a co-located `SovereignIntervention` record is a sovereign evidence infraction.

### P2-A.08 — Which concept governs the issuance of a `FinalityCertificate`, and which regulatory anchor binds it?

*Model answer (3 marks).* `FinalityCertificate` issuance is governed by `BFTQuorum` — the certificate is issued only after the ⌈2N/3⌉+1 threshold signature is confirmed. The regulatory anchor is IOSCO Principles for the oversight of ETN/ETP markets. A certificate issued before threshold confirmation is a sovereign evidence fabrication and is escalated to the Sovereign Auditor without delay.

### P2-A.09 — A validator is slashed under `BondSlashSchedule` for a double-sign. What happens to the validator's ACTIVE state?

*Model answer (3 marks).* The validator transitions from ACTIVE to SUSPENDED in `KoreChain.Validators`. The suspension is recorded on the `SlashingLedger` with `state_code=1`. The validator cannot attest blocks or participate in BFTQuorum while SUSPENDED. Restoration requires a `SovereignIntervention` clearance from the Sovereign Auditor and a new epoch key ceremony.

### P2-A.10 — Explain the safety-liveness tension in `SafetyLivenessPair` and describe how KoreChain resolves it.

*Model answer (3 marks).* Safety means no two conflicting blocks are ever finalised; liveness means the chain continues to produce blocks. The tension arises when the BFTQuorum threshold is not met — the chain preserves safety by halting block finalisation (no certificate issued) at the cost of liveness. KoreChain resolves this by requiring ⌈2N/3⌉+1 agreement for finality and by detecting validator attrition via `ValidatorUptimeSLO`, allowing corrective action before the threshold is permanently breached.

### P2-A.11 — A genesis pipeline activation is stuck at stage 3 (KEY_COMMITTED awaiting QUORUM_INCLUDED). What `state_code` does the stuck record carry, and what intervention resolves it?

*Model answer (3 marks).* The stuck record carries `state_code=5` (STUCK). Automation has failed to add the validator to the BFTQuorum manifest. Resolution requires `SovereignIntervention`: a credentialled Sovereign Auditor reviews the quorum manifest, authorises the manual inclusion, and the state transitions to QUORUM_INCLUDED (`state_code=1`). The intervention record is co-located with the activation record for seven years.

### P2-A.12 — A genesis pipeline activation is rejected at stage 1 (identity verification fails). What `state_code` is written and is the rejection terminal?

*Model answer (3 marks).* A stage-1 identity rejection writes `state_code=0` (REJECTED). The rejection is terminal for that activation record — the operator must submit a new `ValidatorDossier` with a corrected legal-entity record. A rejected activation record is retained for seven years under MAS Notice PSN02. A second rejection for the same legal entity within 12 months triggers a `CASE_ELEVATED` review.

### P2-A.13 — `AttestationGossip` propagation fails across four consecutive epochs. What pillar is at risk, and what is the evidence trail required?

*Model answer (3 marks).* The pillar *'BFT quorum maths and threshold-signature operation'* is at risk because validators that cannot gossip their attestations cannot contribute to `BFTQuorum`. The evidence trail required: (1) KoreMesh propagation failure logs for epochs N through N+3; (2) `ValidatorUptimeSLO` records for each affected validator; (3) `AttestationGossip` count per epoch; (4) `BFTQuorum` threshold status per epoch. All records are retained under SOC 2 Type II.

### P2-A.14 — A write operation to `KoreChain.Validators` takes 120 seconds to produce an `anchor_tx_id`. What is the SLO breach consequence?

*Model answer (3 marks).* The evidence SLO for write operations is 90 seconds. A 120-second anchor is a 30-second breach. If `anchor_pending=true` persists beyond the 90-second SLO, an automatic escalation to `CASE_ELEVATED` is triggered in Sentinel. The operator must investigate the anchor queue immediately and resolve the delay. The breach is recorded in the operational note for the relevant epoch.

### P2-A.15 — A `SlashingLedger` entry is ten years old. May it be deleted?

*Model answer (3 marks).* The minimum retention period for a `SlashingLedger` entry is 3650 days (10 years). A ten-year-old entry is at exactly the minimum retention threshold. It may be deleted only if: (1) no extension trigger is active (no criminal referral, no open Board escalation, no ongoing investigation); (2) a deletion authorisation record is produced and signed by a Sovereign Auditor; (3) the deletion record is itself retained for a further 2555 days. If any extension trigger is active, the entry must not be deleted.

### P2-A.16 — What is the LICK floor for validator evidence, and what does `INTEGRITY-FAILURE:BELOW_FLOOR` mean for a `ValidatorDossier` record?

*Model answer (3 marks).* The LICK floor is HMAC-SHA256. A `ValidatorDossier` record signed below HMAC-SHA256 (for example, signed with a deprecated checksum algorithm) receives `INTEGRITY-FAILURE:BELOW_FLOOR`. The record is rejected by the gateway and must be re-submitted with a signature at or above HMAC-SHA256. The gateway does not accept records below the floor regardless of the content's accuracy.

### P2-A.17 — Describe KoreMesh's specific role in `BFTQuorum` operation.

*Model answer (3 marks).* KoreMesh is the validator transport layer that carries `AttestationGossip` messages between validator nodes. For each block, validators sign their attestations locally (using HSM epoch keys from `ValidatorKeyHierarchy`) and gossip them across the mesh. `BFTQuorum` aggregates these individual signatures into the threshold signature only after ⌈2N/3⌉+1 attestations have been received via KoreMesh. A mesh partition that isolates more than N/3 validators will prevent `BFTQuorum` from reaching threshold.

### P2-A.18 — `anchor_pending=true` persists for 200 seconds on a `BFTQuorum` block-signature record. What escalation is triggered automatically?

*Model answer (3 marks).* Anchor delays beyond 90 seconds (the write-SLO) trigger automatic escalation to `CASE_ELEVATED` in Sentinel. At 200 seconds, the escalation is already in effect. The operator must acknowledge the Sentinel alert, investigate the anchor queue, and post an operational note. If the anchor delay exceeds 300 seconds (the batch-compaction SLO), the incident is escalated to the on-call Sovereign Auditor for potential corridor suspension.

### P2-A.19 — A genesis pipeline activation has `state_code=5` (STUCK) for 72 hours. What sovereign action is required?

*Model answer (3 marks).* A STUCK activation for 72 hours without resolution must be escalated to `CASE_ELEVATED` in Sentinel. The corridor's Sovereign Auditor is notified. No further automation retries are attempted. The Sovereign Auditor issues a `SovereignIntervention` record that specifies the authorised recovery path. The 72-hour gap, the STUCK record, the intervention record, and the resolution record are all co-located and retained for seven years.

### P2-A.20 — A practitioner-tier operator detects that a `FinalityCertificate` was issued for a block whose BFTQuorum record shows only 3 of 7 validators signed it (threshold=6). What does the Bond of Honour require?

*Model answer (3 marks).* The Bond of Honour requires: (1) immediate suspension of any further issuance from the same block pipeline; (2) preservation of the `FinalityCertificate`, the `BFTQuorum` record, and the issuance pipeline logs as evidence; (3) notification of the on-call Sovereign Auditor within 30 minutes; (4) opening of a sovereign incident record in Sentinel; (5) no remediation or deletion of any record pending the Sovereign Auditor's clearance. The practitioner must not attempt to correct the record themselves — the Bond forbids unilateral remediation of a sovereign evidence breach.

---

## 11. Section P2-B — Advanced Scenario Questions (70 marks)

Three advanced scenarios; each carries more examinable sub-structure than Paper 1 equivalents. The candidate must demonstrate sovereign analytical depth, not pattern-matched definitions.

### P2-B.01 — Epoch Rotation Failure (24 marks)

**Scenario.** At epoch 200 boundary (block height 800000), the automated key ceremony for epoch 201 fails. The HSM returns an attestation error. The `EpochRotation` record for epoch 200 is written with `state_code=5` (STUCK) and `anchor_tx_id=null`. The validator V-009 begins signing epoch 201 blocks with the expired epoch 200 key. At block 800005, `DoubleSignGuard` does not flag this because the expired key is still in the valid-key cache.

**P2-B.01.1 (8 marks).** Identify the root failure mode. Which pillars are breached and why? Name the evidence records that will be missing.

*Model answer.* Root failure: HSM attestation pipeline did not gate the epoch key release on a successful ceremony. Pillars breached: *'Epoch rotation and key hygiene'* (expired key active in epoch 201); *'Genesis pipeline — stage-gated validator activation'* (the STUCK rotation record is equivalent to a stage-gate failure). Missing evidence: `ValidatorKeyHierarchy` epoch-201 key-commitment record; `EpochRotation` epoch-200 record with `anchor_tx_id`. The `DoubleSignGuard` cache invalidation failure is an independent engineering defect that compounds the root failure.

**P2-B.01.2 (8 marks).** What immediate containment actions must the practitioner take? In what order?

*Model answer.* (1) Immediately revoke V-009's epoch-200 operational key via HSM emergency revocation. (2) Remove V-009 from the BFTQuorum active set to prevent further signing. (3) Open `CASE_ELEVATED` in Sentinel. (4) Notify the on-call Sovereign Auditor within 30 minutes. (5) Preserve all `DoubleSignGuard` logs, the STUCK rotation record, and the HSM attestation error log. (6) Do not attempt to back-fill the epoch-201 key commitment record until the Sovereign Auditor issues a `SovereignIntervention` clearance. The order matters: containment before notification, notification before remediation.

**P2-B.01.3 (8 marks).** Which regulatory anchors apply? Construct the evidence bundle the Sovereign Auditor requires to close the investigation.

*Model answer.* Anchors: MAS Notice PSN02 (key hygiene); BIS PFMI (BFTQuorum integrity); ISO/IEC 27035 (incident management). Evidence bundle: (1) HSM attestation error log with timestamp; (2) STUCK `EpochRotation` record; (3) blocks 800000–800005 signed with the expired epoch-200 key; (4) `DoubleSignGuard` cache state at the time of the failure; (5) HSM emergency revocation record; (6) Sentinel `CASE_ELEVATED` dossier; (7) `SovereignIntervention` clearance record (once issued). All records retained for 2555 days minimum; the `SlashingLedger` review record for V-009 retained for 3650 days.


### P2-B.02 — BFTQuorum Below Threshold (24 marks)

**Scenario.** In epoch 177, N=5 validators are registered. Three validators (V-001, V-002, V-003) are active. Two validators (V-004, V-005) are unreachable due to a KoreMesh partition. Block height 708000 receives only 3 attestations. `KoreChain` does not issue a `FinalityCertificate` for block 708000. The partition persists for 40 minutes.

**P2-B.02.1 (8 marks).** With N=5, what is the BFTQuorum threshold? Is it met by 3 attestations? Which pillar is engaged and what is the immediate consequence for the block?

*Model answer.* Threshold = ⌈2×5/3⌉+1 = ⌈3.33⌉+1 = 4+1 = 5. Three attestations do not meet the threshold of 5. Pillar engaged: *'BFT quorum maths and threshold-signature operation'*. Immediate consequence: block 708000 is not finalised; no `FinalityCertificate` is issued; the block is in limbo. The chain halts finality at height 707999 (the last finalised block). This is a safety-over-liveness resolution: the chain halts rather than finalise with insufficient quorum.

**P2-B.02.2 (8 marks).** What evidence must be preserved during the 40-minute partition? What sovereign obligations do the active validators have?

*Model answer.* Evidence to preserve: (1) KoreMesh partition log with start and end timestamps; (2) `AttestationGossip` propagation failure logs for V-004 and V-005; (3) Block 708000 and all subsequent unfinalised blocks up to the end of the partition; (4) `ValidatorUptimeSLO` records for V-004 and V-005; (5) Sentinel incident record. Sovereign obligations of active validators: continue attesting blocks during the partition (the attestations will be aggregated when the partition heals); do not attempt to lower the quorum threshold unilaterally; notify the on-call Sovereign Auditor if the partition exceeds 15 minutes.

**P2-B.02.3 (8 marks).** When the partition heals and V-004/V-005 reconnect, how does the chain resume finality? What evidence is required?

*Model answer.* When the partition heals, V-004 and V-005 reconnect via `AttestationGossip`. They attest the pending blocks. Once block 708000 accumulates 5 attestations (threshold met), `KoreChain` issues the `FinalityCertificate` with a timestamp reflecting the actual finality time. The `BFTQuorum` record is written with the aggregate signature. Required evidence: (1) the `FinalityCertificate` with actual finality timestamp; (2) the `BFTQuorum` record with all 5 signatures; (3) the reconnection log from KoreMesh; (4) `EpochRetroAttestation` records for V-004 and V-005 covering the partition period. All records anchored within 90 seconds.


### P2-B.03 — SlashingLedger Dispute (22 marks)

**Scenario.** V-019 is the subject of a `SlashingLedger` entry for epoch 210, citing a double-sign at block 840000. V-019's operator asserts that the detection was a false positive caused by a clock-skew event in `DoubleSignGuard`. The operator has a KoreMesh gossip log showing that V-019's block 840000 attestation was propagated only once. The `SlashingLedger` entry has `state_code=1` (ACCEPTED) and `anchor_tx_id` populated.

**P2-B.03.1 (7 marks).** What is the operator's sovereign obligation when contesting a `SlashingLedger` entry? What evidence must the operator produce?

*Model answer.* The operator cannot delete or modify the `SlashingLedger` entry — it is anchored sovereign evidence. The operator's obligation is: (1) preserve all exculpatory evidence and submit it to the Sovereign Auditor immediately; (2) open a `CASE_OPEN` petition in Sentinel citing the `SlashingLedger` entry; (3) not attempt any self-remediation. Required exculpatory evidence: the KoreMesh gossip log showing a single propagation; the `DoubleSignGuard` clock-skew log; V-019's HSM attestation log confirming only one signing event for block 840000.

**P2-B.03.2 (8 marks).** The Sovereign Auditor reviews the evidence. What are the two possible outcomes and what sovereign record does each produce?

*Model answer.* Outcome 1 — false positive confirmed: The Sovereign Auditor writes a `SovereignIntervention` record reversing the `SlashingLedger` entry. The entry's `state_code` is updated to `state_code=3` (CANCELLED). The `BondSlashSchedule` forfeiture is reversed. V-019 returns to ACTIVE status. The intervention record is retained for 3650 days alongside the original entry. Outcome 2 — double-sign confirmed: The `SlashingLedger` entry remains at `state_code=1`. V-019 remains SUSPENDED. The exculpatory evidence submitted by the operator is co-located with the entry and retained for 3650 days as part of the investigation record.

**P2-B.03.3 (7 marks).** Which regulatory anchors govern the Sovereign Auditor's decision? What is the minimum retention period for all records in this dispute?

*Model answer.* Governing anchors: ISO/IEC 27035 (incident management — the dispute is a sovereign incident); BIS PFMI (BFTQuorum integrity); MAS Notice PSN02 (validator legal-entity obligations). Minimum retention: all records in a `SlashingLedger` dispute are subject to the 3650-day (10-year) minimum. If the dispute results in a criminal referral, all records carry no expiry. The `SovereignIntervention` record (if issued) is retained for 3650 days. The exculpatory evidence is retained for the same period regardless of outcome.

---

## 12. Section P2-C — Artefact Construction (30 marks)

Three artefacts are presented in a degraded state. The candidate must identify all defects, state the corrective action, and produce a corrected artefact skeleton.

### P2-C.01 — `EpochRotation` record with anchor failure (10 marks)

**Defective artefact:**

```json
{
  "epochrotation_id": "7c3f2a11-0000-4b2c-9a1f-000000000001",
  "corridor_ref": "corridor:production:validator-operations-p",
  "epoch_number": 215,
  "validator_set_hash": null,
  "state_code": 5,
  "anchor_tx_id": null,
  "anchor_pending": true,
  "lick_level": "HMAC_SHA256",
  "recorded_at": "2024-03-01T00:00:00Z"
}
```

**P2-C.01.1 (4 marks).** Identify all defects. Cite the doctrinal basis for each.

*Model answer.* (1) `validator_set_hash` is `null` — the epoch rotation record must capture the hash of the epoch 215 validator set; absent this, the record cannot prove which validators were active. Violates the pillar *'Epoch rotation and key hygiene'*. (2) `state_code=5` (STUCK) — the record is stranded; `SovereignIntervention` is required. (3) `anchor_tx_id=null` with `anchor_pending=true` — the record is not anchored; MAS Notice PSN02 evidence requirements are breached. All three defects must be named.

**P2-C.01.2 (6 marks).** Produce a corrected artefact skeleton showing all fields in their valid post-remediation state.

*Model answer.*
```json
{
  "epochrotation_id": "7c3f2a11-0000-4b2c-9a1f-000000000001",
  "corridor_ref": "corridor:production:validator-operations-p",
  "epoch_number": 215,
  "validator_set_hash": "sha256:<computed_hash_of_epoch_215_validator_set>",
  "state_code": 1,
  "anchor_tx_id": "0x<korechain_anchor_transaction_id>",
  "anchor_pending": false,
  "lick_level": "HMAC_SHA256",
  "recorded_at": "2024-03-01T00:00:00Z",
  "sovereign_intervention_ref": "<intervention_record_id_authorising_remediation>"
}
```
The `sovereign_intervention_ref` field must be populated with the `SovereignIntervention` record authorising the transition from STUCK to ACCEPTED.


### P2-C.02 — `ValidatorKeyHierarchy` record missing HSM attestation (10 marks)

**Defective artefact:**

```json
{
  "validatorkeyhi_id": "aa00bb11-1111-4c3d-b2e1-111111111111",
  "corridor_ref": "corridor:production:validator-operations-p",
  "validator_id": "V-033",
  "epoch": 220,
  "key_type": "EPOCH_KEY",
  "hsm_attestation_ref": null,
  "state_code": 1,
  "anchor_tx_id": "0xdeadbeef00000001",
  "anchor_pending": false,
  "lick_level": "ECDSA_P256",
  "recorded_at": "2024-03-15T08:00:00Z"
}
```

**P2-C.02.1 (4 marks).** Identify all defects. Cite the doctrinal basis for each.

*Model answer.* (1) `hsm_attestation_ref=null` — the epoch key must be generated within HSM; absence of the attestation reference means there is no proof the key was generated in a tamper-evident device. Violates the pillar *'Epoch rotation and key hygiene'* and MAS Notice PSN02 key custody requirements. This is a critical defect regardless of `state_code`. (2) `lick_level=ECDSA_P256` — while ECDSA_P256 is above the HMAC-SHA256 floor, the missing HSM attestation makes the LICK level claim unverifiable. The record must be treated as `INTEGRITY-FAILURE:BELOW_FLOOR` pending attestation recovery.

**P2-C.02.2 (6 marks).** Produce a corrected artefact skeleton showing all fields in their valid post-remediation state.

*Model answer.*
```json
{
  "validatorkeyhi_id": "aa00bb11-1111-4c3d-b2e1-111111111111",
  "corridor_ref": "corridor:production:validator-operations-p",
  "validator_id": "V-033",
  "epoch": 220,
  "key_type": "EPOCH_KEY",
  "hsm_attestation_ref": "<hsm_attestation_document_id_for_v033_epoch220>",
  "state_code": 1,
  "anchor_tx_id": "0xdeadbeef00000001",
  "anchor_pending": false,
  "lick_level": "ECDSA_P256",
  "recorded_at": "2024-03-15T08:00:00Z",
  "sovereign_intervention_ref": "<intervention_record_id_authorising_retroactive_attestation>"
}
```
The HSM attestation document must be retrieved from the HSM audit log and co-located with the corrected record. If the attestation document was never produced (key generated outside HSM), the key must be revoked, a new key ceremony conducted, and a new `ValidatorKeyHierarchy` record written.


### P2-C.03 — `BFTQuorum` record below threshold (10 marks)

**Defective artefact:**

```json
{
  "bftquorum_id": "cc22dd33-2222-4e4f-c3f2-222222222222",
  "corridor_ref": "corridor:production:validator-operations-p",
  "block_height": 880000,
  "epoch": 220,
  "n_validators": 5,
  "signature_count": 3,
  "threshold": 5,
  "finality_certificate_id": "fc-880000-abc",
  "state_code": 1,
  "anchor_tx_id": "0xfeedcafe00000001",
  "anchor_pending": false,
  "recorded_at": "2024-03-20T12:00:00Z"
}
```

**P2-C.03.1 (4 marks).** Identify all defects. Cite the doctrinal basis for each.

*Model answer.* (1) `signature_count=3` is below `threshold=5` — with N=5 validators, ⌈2×5/3⌉+1 = 5. Three signatures do not meet the threshold. Yet `state_code=1` and `finality_certificate_id` is populated — this means a `FinalityCertificate` was issued for a below-threshold block. This is a critical sovereign evidence fabrication. Violates the pillar *'BFT quorum maths and threshold-signature operation'* and the IOSCO Principles governing finality. (2) The `FinalityCertificate` for block 880000 must be treated as invalid and the Sovereign Auditor notified immediately.

**P2-C.03.2 (6 marks).** Produce a corrected artefact skeleton and describe the additional sovereign action required beyond artefact correction.

*Model answer.*
```json
{
  "bftquorum_id": "cc22dd33-2222-4e4f-c3f2-222222222222",
  "corridor_ref": "corridor:production:validator-operations-p",
  "block_height": 880000,
  "epoch": 220,
  "n_validators": 5,
  "signature_count": 3,
  "threshold": 5,
  "finality_certificate_id": null,
  "state_code": 0,
  "anchor_tx_id": "0xfeedcafe00000001",
  "anchor_pending": false,
  "recorded_at": "2024-03-20T12:00:00Z",
  "revocation_note": "FinalityCertificate fc-880000-abc revoked: below-threshold quorum. SovereignIntervention required."
}
```
Additional sovereign action: (1) the original `FinalityCertificate` fc-880000-abc must be revoked via a `SovereignIntervention` record; (2) all downstream records that relied on the false finality of block 880000 must be identified and reviewed; (3) a `CASE_ELEVATED` sentinel record must be opened; (4) the Sovereign Auditor must issue a corridor-wide advisory to all corridor participants.

---

## 13. Section P2-D — Doctrinal Synthesis Essay (40 marks)

### P2-D.01 — Doctrinal synthesis essay (40 marks)

**Essay question.** The `GenesisPipeline` and the `BFTQuorum` together form the first and second sovereign pillars of the Validator Operations track. Explain how a validator that bypasses the genesis pipeline's stage-gate controls would compromise BFTQuorum integrity, describe the evidence trail a Sovereign Auditor would trace to detect such a compromise, and explain how the Bond of Honour obligation of the Practitioner-tier operator constrains their response upon discovering the compromise.

Your essay must:

1. Explain the stage-gate model and identify which stage produces the key that participates in BFTQuorum.
2. Describe how an unverified key (one that bypassed HSM commissioning) degrades the BFTQuorum security assumption.
3. Identify which regulatory anchors are engaged when an unverified key participates in finality.
4. Describe the complete evidence trail: what records are present, what records are absent, and what anomaly the Sovereign Auditor uses to detect the compromise.
5. Explain what the Bond of Honour requires of the practitioner who discovers this situation.

*Word limit.* 1,400 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Stage-gate model and key lineage explained | 8 |
| Security-assumption degradation analysis | 8 |
| Regulatory anchor engagement | 8 |
| Evidence trail reconstruction | 10 |
| Bond of Honour practitioner obligation | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer names specific enum values, traces the exact evidence gap (absent `hsm_attestation_ref` in the `ValidatorKeyHierarchy` record), cites the IOSCO finality principle by name, and explains the practitioner's obligation as a positive duty — not merely a prohibition.

---

## 14. Paper 2 — Feedback and Closing Statement

Paper 2 feedback is delivered in the same session as Paper 1 feedback. The combined mock report identifies which sections drove the aggregate below pass, which sections were distinction-grade, and which concepts require targeted remediation before the live sitting.

Candidates who achieve distinction on both papers are invited to the faculty-led adversarial viva preparation workshop in the week prior to the live examination.

*End of mock examination.*
