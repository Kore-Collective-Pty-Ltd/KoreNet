# KoreChain-DLT — Validator Operations — Architect (KN-X-DLT-VO) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Architect credential (`KN-X-DLT-VO`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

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

- Pass: 144 of 200 (72%).
- Distinction: 176 of 200 (88%).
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

*Model answer.* The conflict is between the pillar *'Genesis pipeline — stage-gated validator activation.'* and the pillar *'BFT quorum maths and threshold-signature operation.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `EpochRotation` record with its anchor transaction; (2) the `SlashingLedger` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *BIS Principles for Financial Market Infrastructures* and *MAS Notice PSN02 (PT & DPT operators)*. Under *BIS Principles for Financial Market Infrastructures*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** A production operator submits a signed `SafetyLivenessPair` envelope to `KoreChain.Validators`. The gateway accepts the LICK signature. `KoreChain.Validators` processes the request. Three seconds later, `KoreChain` emits a `ValidatorDossier` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.02.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Genesis pipeline — stage-gated validator activation.'* (satisfied by `SafetyLivenessPair` in `KoreChain.Validators`) and the pillar *'BFT quorum maths and threshold-signature operation.'* (raised by `ValidatorDossier` in `KoreChain`). The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `SafetyLivenessPair` record with its anchor transaction; (2) the `ValidatorDossier` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *BIS Principles for Financial Market Infrastructures* (for `SafetyLivenessPair` in `KoreChain.Validators`) and *MAS Notice PSN02 (PT & DPT operators)* (for `ValidatorDossier` in `KoreChain`). Under both standards, all operational records are retained for the minimum period specified (at least seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A production operator submits a signed `ConsensusReplay` envelope to `KoreChain.Validators`. The gateway accepts the LICK signature. `KoreChain.Validators` processes the request. Three seconds later, `KoreChain` emits a `CheckpointManifest` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.03.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Slashing conditions and forfeiture ledger.'* (satisfied by `ConsensusReplay` in `KoreChain.Validators`) and the pillar *'Validator observability — DriftScore, QuestLedger.'* (raised by `CheckpointManifest` in `KoreChain`). The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.03.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `ConsensusReplay` record with its anchor transaction; (2) the `CheckpointManifest` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.03.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *SOC 2 Type II* (for `ConsensusReplay` in `KoreChain.Validators`) and *IOSCO Principles for the oversight of ETN/ETP markets* (for `CheckpointManifest` in `KoreChain`). Under both standards, all operational records are retained for the minimum period specified (at least seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.



## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action.

### C.01 — `GenesisPipeline` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "genesispipel_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:validator-operations-x",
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
  "corridor_ref": "corridor:production:validator-operations-x",
  "persona_ref": "persona:kn:prod:validator-operations:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Validator observability — DriftScore, QuestLedger.'*. (2) `state_code` of 2 is not a valid canonical enum value; the valid values are 0 (REJECTED), 1 (ACCEPTED), 3 (CANCELLED), 5 (STUCK). This record must be investigated and corrected — no state_code=2 exists for `SlashingLedger` in `KoreChain`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `SlashingLedger` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `AttestationGossip` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "attestationg_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:validator-operations-x",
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

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 144 of 200. Distinction threshold: 176 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
