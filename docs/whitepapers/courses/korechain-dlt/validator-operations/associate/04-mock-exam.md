# KoreChain-DLT — Validator Operations — Associate (KN-A-DLT-VO) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Associate credential (`KN-A-DLT-VO`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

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

- Pass: 120 of 200 (60%).
- Distinction: 160 of 200 (80%).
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

*Model answer.* The applicable anchors are: *BIS Principles for Financial Market Infrastructures* and *MAS Notice PSN02 (PT & DPT operators)*. Under *BIS Principles for Financial Market Infrastructures*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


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
  "corridor_ref": "corridor:production:validator-operations-a",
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
  "corridor_ref": "corridor:production:validator-operations-a",
  "persona_ref": "persona:kn:prod:validator-operations:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Validator observability — DriftScore, QuestLedger.'*. (2) `state_code=2` is not a valid canonical state ordinal; valid states are 0 (REJECTED), 1 (ACCEPTED), 3 (CANCELLED), and 5 (STUCK). This record must be flagged as corrupted and escalated to the Sovereign Auditor. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `SlashingLedger` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `AttestationGossip` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "attestationg_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:validator-operations-a",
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

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 120 of 200. Distinction threshold: 160 of 200.


## 8. Paper 1 — Feedback and Closing Statement

Candidates receive written feedback on Paper 1 within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

---

# Paper 2 — Validator Operations Associate

## 9. Paper 2 — Instructions

Paper 2 tests the same seven sovereign pillars as Paper 1 through recognition-based questions and guided scenario observation. Bloom ceiling: Remember and Understand. The same 200-mark structure applies. Pass threshold: 120 of 200. Distinction threshold: 160 of 200. Time: 3 hours.

### 9.1 Mark allocation

| Section | Weight | Marks |
|---|---:|---:|
| P2-A — Recognition short-answer | 30% | 60 |
| P2-B — Guided scenario | 35% | 70 |
| P2-C — Artefact observation | 15% | 30 |
| P2-D — Descriptive essay | 20% | 40 |
| **Total** | **100%** | **200** |

---

## 10. Section P2-A — Recognition Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers require recognition of the correct concept, name, or state — not extended analysis.

### P2-A.01 — Name the formula for BFTQuorum threshold. What is the minimum number of validators needed to sign a block when N=7?

*Model answer (3 marks).* The formula is ⌈2N/3⌉+1. When N=7, the threshold is ⌈14/3⌉+1 = ⌈4.67⌉+1 = 5+1 = 6. Six validators must sign a block for it to be finalised.

### P2-A.02 — What is `EpochRetroAttestation` used for?

*Model answer (3 marks).* `EpochRetroAttestation` is used when a validator misses the epoch boundary attestation. It allows the validator to submit a retroactive attestation after the boundary. It must be submitted within 12 hours; late submissions are rejected.

### P2-A.03 — What is the `ValidatorUptimeSLO` floor for production corridors?

*Model answer (3 marks).* The `ValidatorUptimeSLO` floor for production corridors is 99.5%. A validator below this floor receives a `DriftScore` alert. Continued breach triggers `CASE_ELEVATED` in Sentinel.

### P2-A.04 — Name one field that must be updated in `ValidatorDossier` when a validator changes its legal entity.

*Model answer (3 marks).* The `legal_entity_ref` field must be updated. The MAS Notice PSN02 requires accurate legal-entity records. The updated record must be re-signed and re-anchored within 90 seconds.

### P2-A.05 — When `DoubleSignGuard` confirms a double-sign, what `state_code` does the resulting `SlashingLedger` entry receive?

*Model answer (3 marks).* The `SlashingLedger` entry receives `state_code=1` (ACCEPTED). It is written automatically by `KoreChain.Validators`.

### P2-A.06 — Which sovereign pillar does `CheckpointManifest` satisfy?

*Model answer (3 marks).* `CheckpointManifest` satisfies the pillar *'Disaster recovery with deterministic replay.'* It provides the committed checkpoint block required to restart replay operations.

### P2-A.07 — What must be written on KoreChain before `ConsensusReplay` is activated?

*Model answer (3 marks).* A `SovereignIntervention` clearance record must be written by a credentialled Sovereign Auditor before `ConsensusReplay` is activated.

### P2-A.08 — Which concept determines whether a `FinalityCertificate` is issued?

*Model answer (3 marks).* `BFTQuorum` determines whether a `FinalityCertificate` is issued. The certificate is issued only after the ⌈2N/3⌉+1 threshold signature is confirmed.

### P2-A.09 — What happens to a validator's status in `KoreChain.Validators` after a confirmed double-sign slash?

*Model answer (3 marks).* The validator transitions from ACTIVE to SUSPENDED. The validator cannot attest blocks or participate in BFTQuorum while SUSPENDED.

### P2-A.10 — What does 'safety' mean in `SafetyLivenessPair`?

*Model answer (3 marks).* Safety means no two conflicting blocks are ever finalised. In KoreChain, safety is preserved by requiring BFTQuorum threshold agreement before issuing a `FinalityCertificate`.

### P2-A.11 — A genesis pipeline activation has `state_code=5`. What does this mean?

*Model answer (3 marks).* `state_code=5` means STUCK. The activation pipeline has stalled and automation cannot complete it. A `SovereignIntervention` record is required to resolve the STUCK state.

### P2-A.12 — A genesis pipeline activation receives `state_code=0`. What does this mean?

*Model answer (3 marks).* `state_code=0` means REJECTED. The activation record was refused — the validator must submit a corrected `ValidatorDossier` and re-apply.

### P2-A.13 — Name the two `INTEGRITY-FAILURE` sub-classifications for a `ValidatorDossier` record.

*Model answer (3 marks).* The two sub-classifications are `INTEGRITY-FAILURE:BELOW_FLOOR` (signature is below the HMAC-SHA256 minimum) and `INTEGRITY-FAILURE:CHAIN_BREAK` (hash chain continuity is broken).

### P2-A.14 — What is the evidence write-SLO for `KoreChain.Validators`?

*Model answer (3 marks).* The evidence write-SLO is 90 seconds. An `anchor_tx_id` must be populated within 90 seconds of a record being written.

### P2-A.15 — How many days must a `SlashingLedger` entry be retained at minimum?

*Model answer (3 marks).* A `SlashingLedger` entry must be retained for a minimum of 3650 days (10 years).

### P2-A.16 — What is the LICK floor for validator evidence signing?

*Model answer (3 marks).* The LICK floor is HMAC-SHA256. Records signed below this level are classified `INTEGRITY-FAILURE:BELOW_FLOOR` and rejected.

### P2-A.17 — What does KoreMesh transport in support of `BFTQuorum`?

*Model answer (3 marks).* KoreMesh transports `AttestationGossip` messages between validator nodes. These carry the individual validator attestations that are aggregated into the BFTQuorum threshold signature.

### P2-A.18 — What Sentinel escalation is automatically triggered when `anchor_pending=true` persists beyond the evidence SLO?

*Model answer (3 marks).* An automatic escalation to `CASE_ELEVATED` is triggered in Sentinel when `anchor_pending=true` persists beyond 90 seconds.

### P2-A.19 — What does `state_code=3` mean in the canonical validator-operations state enum?

*Model answer (3 marks).* `state_code=3` means CANCELLED. The record was accepted but subsequently cancelled by a sovereign action (such as a `SovereignIntervention` reversing a `SlashingLedger` entry).

### P2-A.20 — Name two Bond of Honour obligations that apply when an associate-tier candidate discovers a `FinalityCertificate` for a below-threshold block.

*Model answer (3 marks).* (1) Preserve all evidence immediately — do not delete or modify any record. (2) Notify the on-call Sovereign Auditor within 30 minutes.

---

## 11. Section P2-B — Guided Scenario Questions (70 marks)

Three guided scenarios. Sub-questions direct the candidate; no open-ended analysis is expected. Answers at recognition and simple understanding level.

### P2-B.01 — Epoch Key Missing from HSM (24 marks)

**Scenario.** At epoch 201 boundary, the `ValidatorKeyHierarchy` record for V-009 is written with `hsm_attestation_ref=null`. The epoch 201 key was generated on a software wallet, not in an HSM.

**P2-B.01.1 (8 marks).** Which two sovereign pillars are breached by an epoch key generated outside the HSM? Name each pillar.

*Model answer.* (1) *'Epoch rotation and key hygiene'* — the key was not generated in a tamper-evident HSM, violating key custody requirements. (2) *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny'* — the `ValidatorKeyHierarchy` record cannot be verified as HSM-generated without an attestation reference.

**P2-B.01.2 (8 marks).** Which regulatory anchor requires that epoch keys be generated in HSM? Name the anchor.

*Model answer.* MAS Notice PSN02 (Payment Technology & Digital Payment Tokens operators) requires tamper-evident key generation for validators in regulated corridors.

**P2-B.01.3 (8 marks).** Name three evidence records that must be preserved when this defect is discovered.

*Model answer.* (1) The `ValidatorKeyHierarchy` record for V-009 epoch 201 (with `hsm_attestation_ref=null`). (2) The software wallet key-generation log. (3) The Sentinel incident record opened to track the defect. All three must be retained for at least 2555 days.


### P2-B.02 — BFTQuorum Partition (24 marks)

**Scenario.** In epoch 177, N=5 validators are registered. Two validators are unreachable due to a KoreMesh partition. Block 708000 receives 3 attestations only.

**P2-B.02.1 (8 marks).** With N=5, what is the BFTQuorum threshold? How many attestations were received? Is the block finalised?

*Model answer.* Threshold = ⌈2×5/3⌉+1 = 5. Three attestations were received. The block is NOT finalised because 3 < 5. No `FinalityCertificate` is issued.

**P2-B.02.2 (8 marks).** Which pillar governs this situation? What does KoreChain do to preserve safety?

*Model answer.* The pillar *'BFT quorum maths and threshold-signature operation'* governs this situation. KoreChain halts finality at the last finalised block height, preserving safety by refusing to issue a certificate below threshold.

**P2-B.02.3 (8 marks).** Name two records that must be written during the partition period.

*Model answer.* (1) The KoreMesh partition log (recording which validators are unreachable and from when). (2) The Sentinel incident record for the partition event. Both must be anchored within the evidence SLO.


### P2-B.03 — SlashingLedger Entry Review (22 marks)

**Scenario.** V-019 receives a `SlashingLedger` entry at epoch 210 for a double-sign. V-019's operator disputes it. The entry has `state_code=1` (ACCEPTED).

**P2-B.03.1 (7 marks).** May the operator delete or modify the `SlashingLedger` entry to correct what they believe is a false positive?

*Model answer.* No. The `SlashingLedger` entry is anchored sovereign evidence. It cannot be deleted or modified by the operator. The operator must submit exculpatory evidence to the Sovereign Auditor through the Sentinel petition process.

**P2-B.03.2 (8 marks).** What `state_code` does the entry receive if the Sovereign Auditor determines it was a false positive?

*Model answer.* The entry receives `state_code=3` (CANCELLED). A `SovereignIntervention` record is co-located with it, and the original `state_code=1` record remains in evidence permanently.

**P2-B.03.3 (7 marks).** Name the minimum retention period for a `SlashingLedger` entry — even one that is subsequently cancelled.

*Model answer.* The minimum retention period is 3650 days (10 years). A cancelled entry is not deleted; it remains in the sovereign evidence archive for the full retention period.

---

## 12. Section P2-C — Artefact Observation (30 marks)

Three artefacts are shown with defects pre-identified by labels. The candidate must name the doctrinal reason each defect is a compliance concern and state what single corrective field change would begin remediation.

### P2-C.01 — `EpochRotation` record (10 marks)

**Artefact (synthetic):**

```json
{
  "epochrotation_id": "7c3f2a11-0000-4b2c-9a1f-000000000001",
  "epoch_number": 215,
  "validator_set_hash": null,
  "state_code": 5,
  "anchor_tx_id": null,
  "anchor_pending": true
}
```

**Defect labels:** (A) `validator_set_hash=null`; (B) `state_code=5`; (C) `anchor_tx_id=null`.

**P2-C.01.1 (4 marks).** For defect (A), name the pillar that requires `validator_set_hash` to be populated.

*Model answer.* The pillar *'Epoch rotation and key hygiene'* requires that the hash of the validator set be recorded on the epoch rotation record to prove which validators were active.

**P2-C.01.2 (6 marks).** For defects (B) and (C), name the single sovereign actor who must take action to begin remediation and name the record they must produce.

*Model answer.* The Sovereign Auditor must take action. They must produce a `SovereignIntervention` record authorising the transition from STUCK (`state_code=5`) to ACCEPTED (`state_code=1`) and directing the anchor queue retry.


### P2-C.02 — `ValidatorKeyHierarchy` record missing HSM attestation (10 marks)

**Artefact (synthetic):**

```json
{
  "validatorkeyhi_id": "aa00bb11-1111-4c3d-b2e1-111111111111",
  "validator_id": "V-033",
  "epoch": 220,
  "key_type": "EPOCH_KEY",
  "hsm_attestation_ref": null,
  "state_code": 1,
  "anchor_tx_id": "0xdeadbeef00000001"
}
```

**Defect label:** (A) `hsm_attestation_ref=null`.

**P2-C.02.1 (4 marks).** Name the regulatory anchor that requires an HSM attestation reference on this record.

*Model answer.* MAS Notice PSN02 requires tamper-evident key generation; the `hsm_attestation_ref` field is the evidence that satisfies this requirement.

**P2-C.02.2 (6 marks).** The `state_code=1` and `anchor_tx_id` are both populated — does this mean the defect is acceptable? Explain.

*Model answer.* No. The defect is not acceptable. The `state_code=1` and `anchor_tx_id` mean the record is anchored, but anchoring a record that lacks HSM attestation anchors the defect into sovereign evidence. The record must be treated as `INTEGRITY-FAILURE:BELOW_FLOOR` and the Sovereign Auditor must review whether the underlying key was actually generated in HSM.


### P2-C.03 — `BFTQuorum` record with invalid finality certificate (10 marks)

**Artefact (synthetic):**

```json
{
  "bftquorum_id": "cc22dd33-2222-4e4f-c3f2-222222222222",
  "n_validators": 5,
  "signature_count": 3,
  "threshold": 5,
  "finality_certificate_id": "fc-880000-abc",
  "state_code": 1
}
```

**Defect label:** (A) `signature_count=3` with `threshold=5` and `finality_certificate_id` populated.

**P2-C.03.1 (4 marks).** Name the pillar that is violated when a `FinalityCertificate` is issued with `signature_count < threshold`.

*Model answer.* The pillar *'BFT quorum maths and threshold-signature operation'* is violated. A certificate may only be issued when `signature_count >= threshold`.

**P2-C.03.2 (6 marks).** Who must be notified immediately, and what is the first action they take?

*Model answer.* The Sovereign Auditor must be notified immediately. Their first action is to open a `CASE_ELEVATED` in Sentinel citing the invalid `FinalityCertificate` fc-880000-abc and to issue a hold on any downstream operations that relied on the false finality of the block.

---

## 13. Section P2-D — Descriptive Essay (40 marks)

### P2-D.01 — Descriptive essay (40 marks)

**Essay question.** Describe the seven sovereign pillars of the Validator Operations track. For each pillar, name one KoreChain subsystem that satisfies it and one piece of evidence that the subsystem produces. Explain why the evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Your essay must:

1. State each of the seven pillars in order.
2. For each pillar, name one subsystem (for example, `GenesisPipeline`, `BFTQuorum`, `SlashingLedger`).
3. For each subsystem, name one evidence record it produces (for example, a `ValidatorKeyHierarchy` record, a `FinalityCertificate`).
4. Explain what "sovereign scrutiny" means and why evidence must be anchored on KoreChain.
5. Name two regulatory anchors that govern the validator-operations track and describe what they require.

*Word limit.* 900 words (written examination).

**Mark scheme.**

| Component | Marks |
|---|---:|
| Seven pillars stated in order | 7 |
| Subsystem named for each pillar | 7 |
| Evidence record named for each subsystem | 7 |
| Sovereign scrutiny explained | 10 |
| Two regulatory anchors named and described | 9 |
| **Total** | **40** |

*Distinction signal.* A distinction answer uses correct subsystem names without errors, names real enum values (for example, `state_code=1`, HMAC_SHA256), and explains sovereign scrutiny with a concrete example.

---

## 14. Paper 2 — Feedback and Closing Statement

Paper 2 feedback is delivered in the same session as Paper 1 feedback. The combined mock report identifies which sections drove the aggregate below pass, which sections were distinction-grade, and which concepts require targeted remediation before the live sitting.

*End of mock examination.*
