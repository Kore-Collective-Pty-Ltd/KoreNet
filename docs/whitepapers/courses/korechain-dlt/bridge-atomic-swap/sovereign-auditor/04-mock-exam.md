# KoreChain-DLT — Bridge & Atomic Swap — Sovereign Auditor (KN-SA-DLT-BAS) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Sovereign Auditor credential (`KN-SA-DLT-BAS`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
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

### A.01 — Define `HTLC` and explain its role in `KoreBridge`.

*Model answer (3 marks).* `HTLC`: Hashed time-locked contract governing an atomic swap.  Within `KoreBridge` it satisfies the pillar *'HTLC construction and sovereign time-bounds.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.02 — What sovereign action results from a `SwapProposal` failure in `KoreVault`?

*Model answer (3 marks).* A `SwapProposal` failure in `KoreVault` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.03 — Which regulatory anchor governs `BridgeCustodyKey` operations?

*Model answer (3 marks).* `BridgeCustodyKey` operations are governed by MiCAR — CASP requirements for crypto-asset services.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.04 — What doctrinal pillar does `ClaimProofWindow` satisfy?

*Model answer (3 marks).* `ClaimProofWindow` satisfies the pillar: *'Bridge observability — flows, inventory, drift.'*.  It does this by window within which claim proofs must be presented.  The pillar is tested in Section D.


### A.05 — Describe the evidence artefact produced by a successful `ReentrancyGuard` operation.

*Model answer (3 marks).* A successful `ReentrancyGuard` operation produces a signed record with: (1) `reentrancyguard_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.06 — Define `SovereignIntervention` and explain its role in `KoreVault`.

*Model answer (3 marks).* `SovereignIntervention`: Quorum-gated primitive rescuing stuck swaps.  Within `KoreVault` it satisfies the pillar *'Recovery via SovereignIntervention primitive.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.07 — What sovereign action results from a `BridgeInventory` failure in `KoreChain`?

*Model answer (3 marks).* A `BridgeInventory` failure in `KoreChain` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.08 — Which regulatory anchor governs `SwapTelemetry` operations?

*Model answer (3 marks).* `SwapTelemetry` operations are governed by MiCAR — CASP requirements for crypto-asset services.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.09 — What doctrinal pillar does `PartialFillBuffer` satisfy?

*Model answer (3 marks).* `PartialFillBuffer` satisfies the pillar: *'Bridge custody keys under threshold cryptography.'*.  It does this by transient buffer holding partially-filled swaps.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `FeeRouter` operation.

*Model answer (3 marks).* A successful `FeeRouter` operation produces a signed record with: (1) `feerouter_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — Define `BridgeAttestation` and explain its role in `KoreChain`.

*Model answer (3 marks).* `BridgeAttestation`: Periodic cryptographic attestation of bridge state.  Within `KoreChain` it satisfies the pillar *'Bridge observability — flows, inventory, drift.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.12 — What sovereign action results from a `CorridorWhitelist` failure in `KoreNation (corridor plane)`?

*Model answer (3 marks).* A `CorridorWhitelist` failure in `KoreNation (corridor plane)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.13 — Which regulatory anchor governs `SwapRefundPath` operations?

*Model answer (3 marks).* `SwapRefundPath` operations are governed by MiCAR — CASP requirements for crypto-asset services.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.14 — What doctrinal pillar does `WitnessCommittee` satisfy?

*Model answer (3 marks).* `WitnessCommittee` satisfies the pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny'*.  It does this by committee validating bridge swap evidence.  The pillar is tested in Section D.


### A.15 — Describe the evidence artefact produced by a successful `BridgeIncidentDossier` operation.

*Model answer (3 marks).* A successful `BridgeIncidentDossier` operation produces a signed record with: (1) `bridgeincidentdossier_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.16 — Define `HTLC` and explain its role in `KoreNation (corridor plane)`.

*Model answer (3 marks).* `HTLC`: Hashed time-locked contract governing an atomic swap.  Within `KoreNation (corridor plane)` it satisfies the pillar *'Bridge custody keys under threshold cryptography.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.17 — What sovereign action results from a `SwapProposal` failure in `KoreBridge`?

*Model answer (3 marks).* A `SwapProposal` failure in `KoreBridge` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.18 — Which regulatory anchor governs `BridgeCustodyKey` operations?

*Model answer (3 marks).* `BridgeCustodyKey` operations are governed by MiCAR — CASP requirements for crypto-asset services.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.19 — What doctrinal pillar does `ClaimProofWindow` satisfy?

*Model answer (3 marks).* `ClaimProofWindow` satisfies the pillar: *'Defence against re-entrancy and partial-swap exploits.'*.  It does this by window within which claim proofs must be presented.  The pillar is tested in Section D.


### A.20 — Describe the evidence artefact produced by a successful `ReentrancyGuard` operation.

*Model answer (3 marks).* A successful `ReentrancyGuard` operation produces a signed record with: (1) `reentrancyguard_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.



## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone.

### B.01 — Scenario 1 (24 marks)

**Scenario.** A production operator submits a signed `ClaimProofWindow` envelope to `KoreBridge`. The gateway accepts the LICK signature. `KoreBridge` processes the request. Three seconds later, `KoreVault` emits a `ReentrancyGuard` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.01.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'HTLC construction and sovereign time-bounds.'* and the pillar *'Bridge custody keys under threshold cryptography.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `ClaimProofWindow` record with its anchor transaction; (2) the `ReentrancyGuard` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *ISO 20022 asset-tokenisation messaging* and *FATF Rec 16 Travel Rule (VASP-to-VASP)*. Under *ISO 20022 asset-tokenisation messaging*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** A production operator submits a signed `BridgeInventory` envelope to `KoreVault`. The gateway accepts the LICK signature. `KoreVault` processes the request. Three seconds later, `KoreChain` emits a `SwapTelemetry` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.02.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Bridge custody keys under threshold cryptography.'* and the pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `BridgeInventory` record with its anchor transaction; (2) the `SwapTelemetry` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *FATF Rec 16 Travel Rule (VASP-to-VASP)* and *MiCAR — CASP requirements for crypto-asset services*. Under *FATF Rec 16 Travel Rule (VASP-to-VASP)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A production operator submits a signed `FeeRouter` envelope to `KoreChain`. The gateway accepts the LICK signature. `KoreChain` processes the request. Three seconds later, `KoreNation (corridor plane)` emits a `BridgeAttestation` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.03.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'* and the pillar *'Bridge observability — flows, inventory, drift.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.03.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `FeeRouter` record with its anchor transaction; (2) the `BridgeAttestation` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.03.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *MiCAR — CASP requirements for crypto-asset services* and *MAS PS-N02 DPT and DPT-gateway rules*. Under *MiCAR — CASP requirements for crypto-asset services*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.



## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action.

### C.01 — `HTLC` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "htlc_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:bridge-atomic-swap-sa",
  "persona_ref": "persona:kn:prod:bridge-atomic-swap:operator-007",
  "state_code": 1,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0007",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.01.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'HTLC construction and sovereign time-bounds.'*. (2) The `state_code` of 1 requires verification against the canonical enum for `HTLC` in `KoreBridge`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.01.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `HTLC` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.02 — `ReentrancyGuard` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "reentrancygu_id": "550e8400-e29b-41d4-a716-446655440002",
  "corridor_ref": "corridor:production:bridge-atomic-swap-sa",
  "persona_ref": "persona:kn:prod:bridge-atomic-swap:operator-007",
  "state_code": 0,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Bridge custody keys under threshold cryptography.'*. (2) The `state_code` of 0 (REJECTED) is a doctrinal flag: this record has been rejected by Sentinel and must not be treated as accepted evidence. The candidate must state the canonical TransactionState enum (REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5) and the evidence retention obligation for rejected records. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `ReentrancyGuard` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `PartialFillBuffer` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "partialfillb_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:bridge-atomic-swap-sa",
  "persona_ref": "persona:kn:prod:bridge-atomic-swap:operator-007",
  "state_code": 3,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0015",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.03.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Atomic swap lifecycle — propose, fund, claim, refund.'*. (2) The `state_code` of 3 requires verification against the canonical enum for `PartialFillBuffer` in `KoreChain`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.03.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `PartialFillBuffer` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.



## 7. Section D — Doctrinal Essay (40 marks)

### D.01 — Doctrinal essay (40 marks)

**Essay question.** Describe the doctrinal posture of the Kore Nation with respect to the Bridge & Atomic Swap track. Your essay must:

1. State and defend each of the eight sovereign pillars for the track.
2. Explain how `HTLC` and `SwapProposal` interact to produce sovereign evidence.
3. Identify the regulatory anchors that apply and explain the Kore Nation's compliance posture.
4. Describe a failure scenario in `KoreBridge` and explain how the sovereign posture guards against it.
5. Explain what the Bond of Honour requires of a holder of this credential.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Sovereign pillars — stated and defended | 10 |
| `HTLC`/`SwapProposal` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 150 of 200. Distinction threshold: 180 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
