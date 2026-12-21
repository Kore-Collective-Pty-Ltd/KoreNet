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


## 8. Feedback and Closing Statement — Paper 1

Candidates receive written feedback on Paper 1 within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass Paper 1 are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before attempting Paper 2.

---

# Practice Paper 2

**KN-SA-DLT-BAS — Bridge & Atomic Swap — Sovereign Auditor**
**Practice Paper 2 (Differentiated)**

**Time allowed.** 3 hours 30 minutes.
**Total marks.** 200.
**Closed book.** No notes, handbooks, or reference materials permitted.

This paper tests the same credential at a different scenario depth from Paper 1. Candidates who have studied the worked exemplar in handbook §14 and completed the sovereign auditor lab exercises (L-11 through L-15) will be prepared for the scenarios in Paper 2.

---

## P2 — Section A: Short-Answer Questions (60 marks — 3 marks each)

**Instructions.** Answer all 20 questions. Each answer must be stated precisely; partial credit is awarded for partially correct answers where the mark scheme permits.

---

**P2-A.01 — KoreBridge, SwapState (3 marks)**

A `SwapProposal` is recorded in Fabric.Data with `state_code=5`. State the canonical name for this state and the Sovereign Auditor's immediate obligation upon discovering it during an audit cycle.

*Model answer.* `state_code=5` is `STUCK`. The Sovereign Auditor's immediate obligation is to open a PROCESS-BREACH finding record, note the length of time the record has been in `STUCK` state, and determine whether the `STUCK` state prevents the corridor from reaching a settled position. If the corridor is blocked, the finding escalates from SEV-3 to SEV-2 and Board notification is required within 10 days.

---

**P2-A.02 — KoreChain, anchor write SLO (3 marks)**

State the write SLO for KoreChain and explain what finding category applies if a HTLC anchor write exceeds that SLO by 45 minutes.

*Model answer.* The write SLO is 90 seconds. An anchor write that exceeds 90 seconds is flagged as an ANCHOR-GAP. A gap of 45 minutes (2,700 seconds) is 30 times the SLO. The default finding category is ANCHOR-GAP at SEV-2. The override condition (ANCHOR-GAP → SEV-1 if gap exceeds 60 minutes) does not apply at 45 minutes; the finding remains SEV-2.

---

**P2-A.03 — KoreVault, BridgeCustodyKey (3 marks)**

A BridgeCustodyKey operation of type `HTLC_FUND_RELEASE` is presented with four of five signers active and one signer with `ACTIVE` status who signed eight minutes after the operation was anchored. State whether this record is compliant and give the reason.

*Model answer.* The record is non-compliant. A signer's signature must predate the anchor timestamp to be sovereign-valid. A signature recorded eight minutes after anchoring cannot have contributed to the quorum proof that authorised the anchor. The effective compliant quorum is three (not four). Three of five active signers is exactly at the threshold — the 3-of-5 requirement is met — but the late signature must be noted as an anomaly in the finding record.

---

**P2-A.04 — KoreBridge, PartialFillBuffer (3 marks)**

Explain the sovereign purpose of the `PartialFillBuffer` mechanism in KoreBridge and state the mandatory action if a `PartialFillBuffer` record carries `anchor_pending=true` for longer than 15 minutes.

*Model answer.* The `PartialFillBuffer` holds swap partial-fill records in a transient state until the corridor reconciliation confirms the full amount has been assembled. Its sovereign purpose is to prevent a partial fill from being accepted as a complete settlement. If `anchor_pending=true` persists beyond 15 minutes, the operator must re-submit the record to the anchor queue. Three anchor failures must trigger `CASE_ELEVATED` in Sentinel.

---

**P2-A.05 — KoreVault, SovereignIntervention (3 marks)**

State two conditions that must be simultaneously true before a `SovereignIntervention` is considered sovereign-valid in an audit context.

*Model answer.* (a) The intervention must carry a BridgeCustodyKey quorum proof of at least 3-of-5 active signers. (b) The intervention record must carry an anchored `anchor_tx_id` within the 15-minute cadence. Any SovereignIntervention record that fails either condition is a CUSTODY-BREACH finding at SEV-1.

---

**P2-A.06 — FATF Recommendation 16 (3 marks)**

A SwapProposal record carries the following: originator name populated; originator VASP identifier populated; beneficiary name populated; beneficiary account number null. State whether this record satisfies the FATF Recommendation 16 Travel Rule obligation and give the finding classification if not.

*Model answer.* The record does not satisfy the Travel Rule obligation. FATF Recommendation 16 requires beneficiary account number (or equivalent unique identifier) in addition to beneficiary name for qualifying VASP-to-VASP transfers. The missing beneficiary account number is a REGULATORY-GAP finding at SEV-2 (no regulator inquiry assumed open).

---

**P2-A.07 — KoreChain, LICK chain (3 marks)**

Explain the difference between a below-floor signing anomaly and a chain-break anomaly in a LICK chain verification. State the INTEGRITY-FAILURE sub-classification for each.

*Model answer.* A below-floor signing anomaly is where a record is signed with an algorithm below the HMAC-SHA256 floor (e.g., MD5 or CRC32); the signature chain itself is intact but the signing strength is insufficient. A chain-break anomaly is where the hash of the previous record stored in the current record does not match the independently computed hash of the previous record; the chain continuity is broken. Both are classified as INTEGRITY-FAILURE at SEV-1 but with distinct sub-classifications: `INTEGRITY-FAILURE:BELOW_FLOOR` and `INTEGRITY-FAILURE:CHAIN_BREAK` respectively, because their remediation paths differ.

---

**P2-A.08 — Fabric.Data, FeeRouter (3 marks)**

A FeeRouter reconciliation line in Fabric.Data shows a `corridor_fee_distributed` of 420.00 but the KoreChain-anchored FeeRouter record for the same swap shows 412.00. State the finding category and whether the override condition applies if the corridor volume for the period is 41,000.

*Model answer.* The discrepancy is 8.00 on a corridor volume of 41,000 — approximately 0.0195%, well under the 1% FINANCIAL-DRIFT override threshold. The finding category is FINANCIAL-DRIFT at its default severity (SEV-3). The override to SEV-2 does not apply. Remediation: correct the Fabric.Data line and re-anchor; Board notification is not required.

---

**P2-A.09 — Audit opinion formation (3 marks)**

A findings register contains one SEV-1 finding that has been fully remediated and confirmed before the opinion is formed, plus two SEV-2 findings that remain open. State the correct opinion class and justify the choice.

*Model answer.* The opinion class is **qualified**. The remediated SEV-1 finding is no longer material at the time of opinion formation (remediation confirmed and documented). The two open SEV-2 findings are material but do not reach the adverse threshold. A qualified opinion reflects material findings present without reaching the adverse threshold.

---

**P2-A.10 — Bond of Honour (3 marks)**

A Board member contacts the Sovereign Auditor directly during the audit cycle and requests that a SEV-2 finding for `WITNESS-BREACH-PARTIAL` be downgraded to a notation rather than a formal finding, because the Board member believes the missing signature was an administrative oversight. State the Sovereign Auditor's correct response and cite the Bond obligation that governs it.

*Model answer.* The Sovereign Auditor must decline the request and maintain the WITNESS-BREACH-PARTIAL finding at SEV-2. The Bond of Honour requires the Sovereign Auditor to exercise independent judgement free from institutional pressure. A Board member's request to reclassify a finding is a direct challenge to auditor independence. The Sovereign Auditor must document the contact and the request in the working papers, note the contact in the Board Audit Report, and include the finding unchanged.

---

**P2-A.11 — MiCAR, incident reporting (3 marks)**

A corridor incident is identified at 09:00 on a Wednesday. The MiCAR notification window requires reporting to the competent authority within 24 hours. State at what time the notification deadline falls and what finding category applies if the notification is made at 10:30 the following Thursday.

*Model answer.* The notification deadline falls at 09:00 on the following Thursday. A notification made at 10:30 Thursday is 90 minutes late. This is a REGULATORY-GAP finding at SEV-2 (no regulator formal inquiry assumed open; override to SEV-1 does not apply until a formal inquiry is opened).

---

**P2-A.12 — KoreBridge, ReentrancyGuard (3 marks)**

Explain what the `ReentrancyGuard` prevents in the context of an HTLC and what a Sovereign Auditor would look for in the HTLC register to verify that the guard was effective for a given swap.

*Model answer.* The `ReentrancyGuard` prevents a re-entrant claim on an HTLC — that is, it blocks a second claim call while the first claim is still executing, which would otherwise allow an attacker to drain the corridor by calling claim multiple times before the state is updated. To verify effectiveness, the Sovereign Auditor checks the HTLC register for duplicate `preimage_ref` values against different `htlc_id` records within the same swap. A duplicate `preimage_ref` in two HTLC records for the same swap is evidence that the guard failed.

---

**P2-A.13 — KoreVault, ProofRevocation (3 marks)**

State three of the five legitimacy criteria that a ProofRevocation record must satisfy to be considered sovereign-valid.

*Model answer.* Any three of: (a) accompanied by a Board resolution signed by at least two Board members; (b) the revocation itself must be KoreChain-anchored within the 15-minute cadence; (c) the revocation must specify the exact record being revoked by its unique anchor reference; (d) the revocation must carry a Sovereign Auditor counter-signature; (e) the revocation must be notified to the regulatory authority within 48 hours if the revoked proof was subject to regulatory reporting obligations.

---

**P2-A.14 — KoreChain, WitnessCommittee quorum (3 marks)**

A WitnessCommittee roster has six members but the corridor charter sets the quorum threshold at 3. An endorsement record carries signatures from three members. Is the endorsement sovereign-valid? State the precise condition under which the threshold would be treated as not met even with three signatures.

*Model answer.* Three signatures against a threshold of three is sovereign-valid on quorum count alone. However, the endorsement would fail sovereign validity if any signer in the three is not on the active committee roster for the period — a suspended, revoked, or expired member's signature is not sovereign-valid, reducing the effective quorum. The Sovereign Auditor must cross-reference each signer identity against the active roster, not merely count signatures.

---

**P2-A.15 — Fabric.Data, ProofRetentionPolicy (3 marks)**

State the minimum retention period required by `ProofRetentionPolicy` and the finding category and severity that applies when a record is identified as destroyed before that minimum period has elapsed.

*Model answer.* Minimum retention period: 2,555 days (seven years). A record destroyed before the minimum period has elapsed is a RETENTION-BREACH at SEV-1 (override applies unconditionally — the override condition is destruction before minimum; there is no lower default severity for this combination).

---

**P2-A.16 — KoreBridge, ClaimProofWindow (3 marks)**

An HTLC record shows `claim_window_close` at `2024-11-10T16:00:00Z` and `recorded_at` at `2024-11-10T17:33:00Z`. State what the Sovereign Auditor's finding is.

*Model answer.* The record was recorded 93 minutes after the claim window closed. A record created after `claim_window_close` cannot represent a valid claim — the preimage was presented outside the sovereign claim window. The finding is PROCESS-BREACH at SEV-2 (the swap outcome may have been fraudulently settled outside the HTLC time constraint). If the FeeRouter shows settlement amounts distributed for this swap, the finding escalates to FINANCIAL-DRIFT as a secondary finding.

---

**P2-A.17 — Regulatory anchors, UK JMLSG (3 marks)**

Explain the obligation that the UK JMLSG guidance creates in the context of the CorridorWhitelist and state what evidence in the BridgeAuditBundle satisfies that obligation.

*Model answer.* UK JMLSG guidance requires that all parties added to the CorridorWhitelist undergo AML/KYC onboarding screening consistent with the Joint Money Laundering Steering Group guidance for electronic money or VASP activity. The evidence in the BridgeAuditBundle is the onboarding screening records for each corridor addition during the period, cross-referenced against the CorridorWhitelist change log. A corridor addition without a corresponding screening record is a REGULATORY-GAP finding at SEV-2.

---

**P2-A.18 — KoreBridge, SwapState — REFUNDED state (3 marks)**

Explain the sovereign significance of a swap reaching `REFUNDED (3)` in the SwapState machine and state what the Sovereign Auditor verifies in the HTLC register for a refunded swap.

*Model answer.* `REFUNDED (3)` means the HTLC expired without a valid claim (the preimage was not presented within `claim_window_close`). The sovereign significance is that no settlement occurred — funds must have been returned to the originator. The Sovereign Auditor verifies: (a) the HTLC register carries no `preimage_ref` (or carries one that was rejected, not claimed); (b) the SwapState log shows the sequence `PENDING (0)` → `TIMELOCKED (1)` → `REFUNDED (3)` without a `COMPLETED (2)` state in between; (c) the refund anchor is present on KoreChain; (d) no FeeRouter distribution is recorded for this swap (settlement did not occur).

---

**P2-A.19 — KoreVault, APO states (3 marks)**

State the four APO states in order and explain at which state a corridor operator may present an output for corridor settlement.

*Model answer.* In order: VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE. An output may be presented for corridor settlement only when it reaches the SPENDABLE state. An output that is only AVAILABLE has been confirmed but not yet reached finality depth; presenting it for settlement before SPENDABLE is a PROCESS-BREACH finding.

---

**P2-A.20 — Opinion escalation (3 marks)**

A Sovereign Auditor has issued a qualified opinion in Q3. In Q4, the same two SEV-1 findings from Q3 remain unresolved — the Board did not submit a remediation plan. State the appropriate opinion class for Q4 and whether Bond Court convening becomes mandatory.

*Model answer.* Q4 opinion class: **adverse**. The Board's failure to submit the required remediation plan within 30 days means the Q3 qualified opinion's conditions have not been met. Unresolved SEV-1 findings carrying over to a second audit period without remediation or Board response constitute material misstatement. Bond Court convening is mandatory when an adverse opinion is issued.

---

## P2 — Section B: Scenario Analysis (70 marks)

---

### P2-B.01 — The Overnight Anchor Failure (25 marks)

**Scenario.** Between 23:14 and 05:47 UTC on the night of 14–15 October, KoreChain experienced a node partition that prevented anchor writes. During this window, KoreBridge processed 14 HTLC records. All 14 carry `anchor_pending=true` and `anchor_tx_id=null`. The partition was resolved at 05:47 UTC; the infrastructure team reports that all 14 records were successfully anchored in a batch write at 05:52 UTC. The BridgeAuditBundle contains both the original records (with `anchor_pending=true`) and the supplementary anchor receipts for the batch write.

**(a) (8 marks)** Classify all findings arising from this scenario. For each finding, state the category, severity, override condition (if applicable), and final severity.

**(b) (8 marks)** Explain whether the batch anchor write satisfies the audit requirement for each of the 14 records or whether additional remediation is needed. Cite the relevant handbook sections.

**(c) (9 marks)** Draft the executive summary section of the Board report for this finding set. Include the opinion class, required Board action, and Bond Court position.

*Model answer (a).* Fourteen ANCHOR-GAP findings. The gap for all 14 records spans from `recorded_at` (various times between 23:14 and 05:47) to the batch anchor write at 05:52. The minimum gap is approximately 5 minutes (record near 05:47); the maximum is approximately 6 hours 38 minutes (record near 23:14). The ANCHOR-GAP override condition (SEV-2 → SEV-1 if gap exceeds 60 minutes) applies to the majority of records: all records with `recorded_at` earlier than 04:47 have gaps exceeding 60 minutes. Records with `recorded_at` between 04:47 and 05:47 are below the 60-minute override threshold and remain SEV-2.

*Model answer (b).* The batch anchor write partially satisfies the audit requirement. For records where the gap remains below 60 minutes (recorded between 04:47 and 05:47), the batch write and supplementary receipts are sufficient to close the ANCHOR-GAP at SEV-2 with the remediation narrative. For records where the gap exceeds 60 minutes (recorded before 04:47), the ANCHOR-GAP findings at SEV-1 require: (i) a written infrastructure incident narrative from the operations team; (ii) Board notification within 48 hours of identification; (iii) the supplementary anchor receipts retained alongside the original records for seven years.

*Model answer (c).* Executive summary must contain: (i) audit period and modules in scope; (ii) finding count — 14 ANCHOR-GAP findings, the majority at SEV-1 due to the 60-minute override; (iii) regulatory anchor summary — ISO 20022 and FATF Rec 16 not affected by the anchor gap; the anchor gap affects only KoreChain evidence integrity, not the regulatory message content; (iv) opinion class — qualified (material SEV-1 findings present; corridor operational throughout; no settlement funds unaccounted); (v) Board action required — infrastructure incident narrative within 10 days; remediation plan confirming high-availability measures within 30 days; (vi) Bond Court — not convened; 48-hour escalation window remains open for any of the 14 SEV-1 records if remediation plan is not received.

---

### P2-B.02 — The Suspended Custodian (25 marks)

**Scenario.** On 22 November, the Academy Compliance Officer suspended `signer:prod:bas:003` from the BridgeCustodyKey signing panel, effective immediately, following an internal investigation. Between 22 November and 28 November, three BridgeCustodyKey operations were executed. All three carry `signer:prod:bas:003` as one of the five signers, with `status: ACTIVE` at the time of signing. The suspension order was not reflected in the signer status registry until 29 November — a seven-day registry lag.

**(a) (10 marks)** Classify the findings arising from the three operations conducted between 22 and 28 November. Apply the 3-of-5 threshold rule and the signer status requirement precisely.

**(b) (8 marks)** Explain the Sovereign Auditor's cross-module obligations arising from these findings. Which other modules must be inspected and why?

**(c) (7 marks)** State the Bond of Honour obligation triggered by this scenario and explain what the Sovereign Auditor must include in the Board report beyond the finding records.

*Model answer (a).* The suspension was effective from 22 November. The registry lag does not alter the sovereign effective date of the suspension; the KoreNet Compliance Officer's order is the sovereign authority, not the registry update. Accordingly, `signer:prod:bas:003`'s signatures on all three operations between 22 and 28 November are not sovereign-valid. For each of the three operations, the effective compliant quorum must be assessed with `signer:prod:bas:003` excluded. If the remaining active signers in each operation total at least three, the quorum threshold is still met, and the finding is GOVERNANCE-BREACH-MINOR (an anomaly requiring notation) rather than CUSTODY-BREACH. If any operation's remaining active signers are fewer than three with `signer:prod:bas:003` excluded, that operation is a CUSTODY-BREACH at SEV-1.

*Model answer (b).* Cross-module obligations: (i) KoreChain — verify that each of the three operations carries an anchor record; a CUSTODY-BREACH with an absent anchor compounds to dual-SEV-1 with Bond Court escalation required; (ii) KoreVault — inspect the key management log to confirm whether `signer:prod:bas:003` held any additional custody authorisations between 22 and 28 November beyond the three identified operations; (iii) Fabric.Data — verify that no fee distributions were computed using these three operations as settlement authority records, which would generate a secondary FINANCIAL-DRIFT finding.

*Model answer (c).* The Bond of Honour requires the Sovereign Auditor to report the registry lag as an institutional process failure, not merely an individual non-compliance. The Board report must include: (i) the finding records for each affected operation; (ii) a separate notation on the seven-day registry lag as a systemic control gap; (iii) a recommendation that the signer suspension process be redesigned so that compliance officer orders take effect in the signing registry within four business hours, not seven days; (iv) documentation of any contact from the Board or Compliance Officer requesting that the registry lag be treated as a mitigating factor, if any such contact was made.

---

### P2-B.03 — The Incomplete Self-Declared Deficiency Register (20 marks)

**Scenario.** The BridgeAuditBundle for Q2 includes a self-declared deficiency register listing three deficiencies. The Sovereign Auditor's independent completeness review identifies five deficiencies in total — the self-declared register missed two. The missed deficiencies are: (a) a missing FeeRouter reconciliation for the first two weeks of April; (b) a WitnessCommittee endorsement log that is present but carries no anchor record for two of the fourteen endorsements.

**(a) (10 marks)** Classify each of the two undeclared deficiencies. State the finding category, severity, and the override conditions checked.

**(b) (10 marks)** Explain the significance of the self-declared deficiency register failing to capture two deficiencies. What is the Sovereign Auditor's finding regarding the register itself, and what does it mean for the completeness of the BridgeAuditBundle?

*Model answer (a).* Missing FeeRouter reconciliation for two weeks: this is an EVIDENCE-INCOMPLETE finding at SEV-2 (the KoreChain anchor records for the period exist; Fabric.Data rows are absent). If the KoreChain anchors cannot be used to reconstruct the Fabric.Data rows within the remediation window, the finding escalates to EVIDENCE-GAP-CRITICAL at SEV-1. Override condition check: FINANCIAL-DRIFT override does not apply because the reconciliation is absent, not discrepant — the volume comparison cannot be made. Missing WitnessCommittee anchor for two endorsements: this is a WITNESS-BREACH-PARTIAL finding at SEV-2 for each of the two endorsements (signatures are present; anchor is absent). Override check: WITNESS-BREACH-CRITICAL (SEV-1) applies only if quorum is zero; here quorum is met by the signatures, so the override does not apply.

*Model answer (b).* The self-declared deficiency register is a mandatory section of the BridgeAuditBundle. A register that declares zero deficiencies in an area where deficiencies exist is a false attestation. This does not, by itself, constitute fraud — the inaccuracy may be administrative — but it is a GOVERNANCE-BREACH finding against the bundle custodian. The finding is at SEV-2 (no evidence of deliberate concealment; no additional harm identified). The incompleteness of the self-declared register means the BridgeAuditBundle cannot be certified as complete on the basis of the custodian's declaration; the Sovereign Auditor's independent review is the only sovereign certification. The Board report must note that the custodian's self-declaration process requires review and strengthening.

---

## P2 — Section C: Artefact Inspection (30 marks)

---

### P2-C.01 — The FeeRouter Reconciliation Record (10 marks)

**Artefact.**

```json
{
  "fee_router_id": "fr:prod:20241115:0041",
  "corridor_ref": "corridor:production:bridge-atomic-swap-prod",
  "swap_ref": "swap:prod:20241115:0041",
  "corridor_fee_declared": 88.00,
  "corridor_fee_distributed": 88.00,
  "korechain_anchored_fee": 81.50,
  "reconciliation_delta": 6.50,
  "reconciliation_status": "DISCREPANT",
  "anchor_tx_id": "anchor:korechain:blk:2024-11-15T14:22:00Z:0x0e44",
  "anchor_pending": false,
  "recorded_at": "2024-11-15T14:20:11.003Z",
  "state_code": 1
}
```

**Questions.** (a) (4 marks) Identify the finding or findings arising from this artefact. State category, severity, and override condition check. (b) (3 marks) Explain the discrepancy between `corridor_fee_distributed` and `korechain_anchored_fee`. (c) (3 marks) State whether the anchor record is acceptable.

*Model answer (a).* FINANCIAL-DRIFT at SEV-3 (default). The reconciliation delta of 6.50 against a declared fee of 88.00 is approximately 7.4% of the fee amount. However, the override condition for FINANCIAL-DRIFT requires the delta to exceed 1% of corridor volume for the period, not 1% of the individual fee. The Sovereign Auditor must obtain corridor volume for the period. If 6.50 exceeds 1% of corridor volume, the finding overrides to SEV-2. If corridor volume is, say, 250,000, then 1% is 2,500 — 6.50 is well under the override threshold, so the finding remains SEV-3.

*Model answer (b).* `corridor_fee_distributed` is the fee recorded in Fabric.Data as having been distributed to the FeeRouter beneficiaries. `korechain_anchored_fee` is the fee amount in the KoreChain anchor record. A discrepancy of 6.50 indicates that either Fabric.Data was updated after the anchor write (without re-anchoring) or the anchor write captured an incorrect amount. The KoreChain record is the authoritative figure; Fabric.Data must be corrected to 81.50 and re-anchored.

*Model answer (c).* The anchor record is acceptable on its face: `anchor_tx_id` is populated, `anchor_pending=false`, `state_code=1` (ACCEPTED), and the anchor timestamp is 1 minute 49 seconds after `recorded_at`, within the 90-second SLO. However, the anchored fee (81.50) differs from the distributed fee (88.00), which means the anchor captured the correct fee at the time of anchor write but Fabric.Data was subsequently updated without a corresponding re-anchor. The anchor is not itself deficient; the Fabric.Data row is.

---

### P2-C.02 — The WitnessCommittee Endorsement with Out-of-Roster Signer (10 marks)

**Artefact.**

```json
{
  "endorsement_id": "we:prod:20241218:0031",
  "package_ref": "bridge_audit_quarterly:prod:20241218:0003",
  "committee_members": [
    {"id": "witness:prod:bas:001", "signed_at": "2024-12-18T08:14:00Z", "lick_level": "ECDSA_P256"},
    {"id": "witness:prod:bas:003", "signed_at": "2024-12-18T08:17:22Z", "lick_level": "RSA_2048"},
    {"id": "witness:prod:bas:007", "signed_at": "2024-12-18T08:19:45Z", "lick_level": "HMAC_SHA256"}
  ],
  "quorum_threshold": 3,
  "active_roster": ["witness:prod:bas:001", "witness:prod:bas:002", "witness:prod:bas:003",
                    "witness:prod:bas:004", "witness:prod:bas:005"],
  "anchor_tx_id": "anchor:korechain:blk:2024-12-18T08:25:10Z:0x2b1f",
  "anchor_pending": false
}
```

**Questions.** (a) (4 marks) Identify all findings arising from this artefact. (b) (3 marks) Explain the LICK level issue, if any. (c) (3 marks) State whether the endorsement is sovereign-valid.

*Model answer (a).* Two findings. First: `witness:prod:bas:007` is not on the `active_roster`; this is an out-of-roster signer anomaly. The effective sovereign-valid quorum excludes `witness:prod:bas:007`, leaving two compliant signatures (`witness:prod:bas:001` and `witness:prod:bas:003`). Two signatures against a threshold of three is WITNESS-BREACH-PARTIAL at SEV-2. Second: The out-of-roster signer anomaly is a separate GOVERNANCE-BREACH finding (an unregistered person participated in a sovereign endorsement process) at SEV-2.

*Model answer (b).* `witness:prod:bas:007` signed with `HMAC_SHA256`, which is the LICK floor — the minimum permitted signing level. The floor is acceptable; there is no below-floor violation here. `witness:prod:bas:001` uses `ECDSA_P256` (above floor); `witness:prod:bas:003` uses `RSA_2048` (above floor). No LICK-level finding arises from the compliant signers. The only LICK observation is that if the third compliant signer signs this endorsement in remediation, they must sign at or above `HMAC_SHA256`.

*Model answer (c).* The endorsement is not sovereign-valid. With `witness:prod:bas:007` excluded (out-of-roster), only two sovereign-valid signatures are present against a threshold of three. The endorsement must be re-executed to obtain the missing third signature from an active-roster member before the `bridge_audit_quarterly:prod:20241218:0003` package is accepted as part of the sovereign record.

---

### P2-C.03 — The Disputed ProofRevocation (10 marks)

**Artefact.**

```json
{
  "revocation_id": "pr:prod:20241130:0004",
  "revoked_anchor_ref": "anchor:korechain:blk:2024-11-20T09:45:22Z:0x0a9f",
  "revocation_reason": "CONTESTED_CLAIM",
  "board_resolution_ref": "board-res:prod:20241129:0007",
  "board_signers": [
    {"id": "board:prod:kn:001", "signed_at": "2024-11-29T14:10:00Z"},
    {"id": "board:prod:kn:003", "signed_at": "2024-11-29T14:14:33Z"}
  ],
  "sovereign_auditor_countersignature": null,
  "regulatory_notification_timestamp": "2024-12-04T09:00:00Z",
  "anchor_tx_id": "anchor:korechain:blk:2024-11-30T10:00:11Z:0x1c22",
  "anchor_pending": false
}
```

**Questions.** (a) (4 marks) Identify all compliance failures in this ProofRevocation record. (b) (3 marks) State the regulatory notification timing against the 48-hour requirement and classify the finding. (c) (3 marks) State whether the revocation is sovereign-valid.

*Model answer (a).* Two compliance failures. First: `sovereign_auditor_countersignature` is `null`. ProofRevocation legitimacy requires a Sovereign Auditor counter-signature; its absence means one of the five legitimacy criteria is not met. This is a PROCESS-BREACH finding at SEV-2. Second: the board resolution carries only two Board member signatures. The legitimacy criterion requires at least two Board member signatures — two of two signers satisfies this criterion exactly. No finding arises from the Board signer count.

*Model answer (b).* The revoked anchor was created on `2024-11-20T09:45:22Z`. The ProofRevocation was anchored on `2024-11-30T10:00:11Z` (10 days later). The 48-hour regulatory notification requirement runs from the date of the revocation anchor (`2024-11-30T10:00:11Z`). Notification deadline: `2024-12-02T10:00:11Z`. The regulatory notification was made at `2024-12-04T09:00:00Z` — approximately 47 hours late. This is a REGULATORY-GAP finding at SEV-2 (no formal inquiry assumed open).

*Model answer (c).* The revocation is not currently sovereign-valid. The missing Sovereign Auditor counter-signature is a mandatory legitimacy criterion; its absence means the revocation cannot be entered into the sovereign record. The anchor is present and the Board resolution is present with sufficient Board signers. The sole defect is the absent counter-signature. The Sovereign Auditor who discovers this must: (a) provide the counter-signature if satisfied the revocation is substantively correct; or (b) open a finding record and decline to counter-sign until any substantive concerns are resolved.

---

## P2 — Section D: Doctrinal Essay (40 marks)

### P2-D.01 — Doctrinal essay (40 marks)

**Essay question.** The Bridge & Atomic Swap corridor creates sovereign evidence obligations that span four modules: KoreBridge, KoreVault, KoreChain, and Fabric.Data. Your essay must:

1. Explain how the cross-module chain of custody is established and how a break in that chain changes the Sovereign Auditor's obligations.
2. Describe the opinion-formation process, with specific reference to two scenarios where the same underlying facts would produce different opinion classes depending on a single variable.
3. Explain the role of the WitnessCommittee in the sovereign architecture and what happens when a WitnessCommittee endorsement falls below quorum in a period that also contains a CUSTODY-BREACH.
4. State the Bond of Honour obligations that specifically arise in the context of an audit where Board members attempt to influence the Sovereign Auditor's findings.
5. Describe the regulatory anchor that presents the most complex compliance obligation for this track and explain why.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Cross-module chain of custody and break implications | 10 |
| Opinion-formation process with two scenarios | 10 |
| WitnessCommittee role and compounding finding analysis | 8 |
| Bond of Honour — Board influence scenario | 6 |
| Regulatory anchor complexity analysis | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer for Component 2 names the exact variable (e.g., a remediated vs. unresolved SEV-1 finding; a regulator inquiry opened vs. not opened) and traces precisely how the opinion class changes as that variable changes. A pass answer describes the process accurately; a distinction answer demonstrates that the candidate can operate the process in real time with specific evidence inputs.

---

## P2 — Section E: Feedback and Closing Statement

Candidates receive written feedback on Paper 2 within five working days of submission. Faculty compare performance across Paper 1 and Paper 2 to identify persistent gaps. Candidates who pass both papers are recommended for the live sitting. A candidate who fails one paper but passes the other is directed to targeted remediation; both papers must reach pass standard before the live sitting is approved.

*End of mock examination — Paper 2.*

---

## Paper 3 — Integrated Scenario Analysis (Distinction Pathway)

Paper 3 is optional and is available only to candidates who have passed both Paper 1 and Paper 2 and who wish to be considered for a distinction-class result. It consists of a single integrated scenario requiring the candidate to: (1) form an audit opinion; (2) draft the Bond Court escalation notice using the canonical template; (3) populate the remediation tracking table for all findings; and (4) defend any ProofRevocation counter-signature decision. The scenario is released 48 hours before the live sitting and the candidate's written response is submitted before the viva. The viva panel then interrogates the submitted Paper 3 response for 20 to 30 minutes. Paper 3 is marked on the standard: sovereign-correct reasoning from evidence to opinion, precise use of severity categories and override conditions, and Bond-compliant escalation and correspondence. A Paper 3 submission that reaches the distinction standard is annotated on the credential record as KN-SA-DLT-BAS(D).

*End of mock examination set.*

---

*Candidates are reminded that all three papers assess sovereign reasoning, not only correct answers. Where a question asks for justification, justification must be given in sovereign institutional language, citing the specific finding category, severity, override conditions assessed, and escalation path. Answers that state a finding classification without reasoning are awarded no marks for the reasoning component, regardless of whether the classification is correct.*
