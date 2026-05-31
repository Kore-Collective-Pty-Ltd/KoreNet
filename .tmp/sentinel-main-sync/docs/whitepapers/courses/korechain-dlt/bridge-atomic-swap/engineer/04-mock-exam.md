# KoreChain-DLT — Bridge & Atomic Swap — Engineer (KN-E-DLT-BAS) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Engineer credential (`KN-E-DLT-BAS`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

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
  "corridor_ref": "corridor:production:bridge-atomic-swap-e",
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
  "corridor_ref": "corridor:production:bridge-atomic-swap-e",
  "persona_ref": "persona:kn:prod:bridge-atomic-swap:operator-007",
  "state_code": 0,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Bridge custody keys under threshold cryptography.'*. (2) The `state_code` of 0 (REJECTED) is a doctrinal flag: this record has been rejected by Sentinel and must not be treated as accepted evidence. The candidate must state the canonical TransactionState enum (REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5) and the evidence retention obligation for rejected records.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `ReentrancyGuard` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `PartialFillBuffer` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "partialfillb_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:bridge-atomic-swap-e",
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

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 140 of 200. Distinction threshold: 170 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*


---

## 9. Extended Examiner's Notes

### 9.1 Section A marking discipline

Section A carries 60 marks distributed equally across 20 questions at 3 marks each. The examiner awards marks on the following basis:

- **3 marks:** The candidate names the correct named primitive, correctly identifies the subsystem, and accurately states the doctrinal pillar or regulatory anchor without error.
- **2 marks:** The candidate names the correct named primitive and identifies the subsystem but misstates or omits the doctrinal pillar or regulatory anchor.
- **1 mark:** The candidate partially identifies the primitive or concept but makes a material error in the subsystem or anchor.
- **0 marks:** The answer is incorrect, missing, or cites a primitive that does not exist in the KoreChain-DLT Bridge & Atomic Swap doctrine.

Common failures in Section A:

1. Candidates confuse `HTLC` (a protocol primitive in `KoreBridge`) with the database record `korebridge_htlc`. These are not the same thing; conflating them is a doctrinal error.
2. Candidates cite FATF Rec 16 for `BridgeCustodyKey` questions. The correct anchor is MiCAR. FATF Rec 16 governs Travel Rule obligations on the `SwapProposal` envelope.
3. Candidates state SHA-512 as the HTLC hash algorithm. The sovereign constant is SHA-256.
4. Candidates omit the `anchor_tx_id` from evidence artefact descriptions. The `anchor_tx_id` is the sine qua non of sovereign evidence; omitting it is a 1-mark deduction per question.

### 9.2 Section B marking discipline

Section B carries 70 marks across three scenarios at approximately 24 marks each. Sub-questions are marked 8 marks each. The examiner awards marks on the following basis for 8-mark sub-questions:

- **8 marks:** Full identification of both pillars in tension, correct escalation path, correct evidence list (all 5 required artefacts), correct regulatory anchor identification and retention period.
- **6â€“7 marks:** One minor omission or imprecision â€” e.g., one evidence artefact missing, retention period stated as "five years" rather than seven.
- **4â€“5 marks:** Significant partial answer â€” correct identification of one pillar but not the second; or correct evidence list but wrong regulatory anchor.
- **2â€“3 marks:** Demonstrates awareness of the scenario but makes material errors across multiple dimensions.
- **0â€“1 mark:** Essentially incorrect or only superficially addresses the question.

Common failures in Section B:

1. Candidates identify only one pillar in tension rather than two. Both must be named for full marks.
2. Candidates list fewer than five evidence artefacts. The canonical list for all B-type questions is: (1) the original operation record with anchor; (2) the contradicting event record; (3) the Sentinel case dossier; (4) the signed incident resolution narrative; (5) the KoreChain anchor of the resolution.
3. Candidates fail to state that downstream evidence must not be released until the conflict is resolved. This is a fundamental doctrinal requirement.
4. Candidates confuse MAS PS-N02 and MiCAR as interchangeable. They govern different jurisdictions: MiCAR governs the EU; MAS PS-N02 governs Singapore.

### 9.3 Section C marking discipline

Section C carries 30 marks across three artefact inspections at 10 marks each (4 for identification, 6 for corrective action). The examiner awards marks on the following basis:

**For C.x.1 (4 marks):**
- **4 marks:** Two distinct compliance concerns correctly identified; each concern's doctrinal basis correctly cited.
- **2â€“3 marks:** One concern correctly identified with correct basis; second concern missing, incorrect, or unsupported.
- **0â€“1 mark:** No compliance concern correctly identified with adequate doctrinal support.

**For C.x.2 (6 marks):**
- **6 marks:** All five corrective action steps present; artefact retention obligation stated; timeline for escalation correct.
- **4â€“5 marks:** Four of five steps present, or minor timeline error (e.g., "within 48 hours" rather than 24 for narrative submission).
- **2â€“3 marks:** Three of five steps, or significant gaps in corrective action.
- **0â€“1 mark:** Corrective action is superficial or incorrect.

Common failures in Section C:

1. Candidates treat `anchor_tx_id: null` and `anchor_pending: true` as a single concern. They are the same concern; two distinct concerns must be identified for full marks.
2. Candidates state "submit to audit" as a corrective action without specificity. The five-step canonical answer is required.
3. Candidates omit the seven-year retention requirement for the gap record alongside the corrected record.

### 9.4 Section D marking discipline

Section D carries 40 marks for the doctrinal essay. The mark scheme allocates:

| Component | Max marks | Distinction signal |
|---|---|---|
| Sovereign pillars â€” stated and defended | 10 | Candidate provides a worked example for each pillar |
| `HTLC`/`SwapProposal` interaction | 8 | Candidate traces the interaction through all four SwapState values |
| Regulatory anchors applied correctly | 8 | Candidate explains jurisdiction-specific differences (e.g., MiCAR vs MAS PS-N02) |
| Failure scenario analysis | 8 | Candidate names the defending discipline, the named subsystem, and the regulatory anchor for the failure mode |
| Bond of Honour requirements | 6 | Candidate articulates the Bond as non-suspendable and continuous |
| **Total** | **40** | |

Pass threshold: 24 of 40. Distinction threshold: 34 of 40.

Common failures in Section D:

1. Candidates describe the Bond of Honour as a code of ethics. It is a sovereign instrument; the distinction is doctrinal.
2. Candidates state that the ReentrancyGuard is a database constraint alone. The three-layer guard (application + database + chain) must be named for full marks.
3. Candidates describe the HTLC interaction with `SwapProposal` without citing the HTLC hash algorithm (SHA-256) or the 3-of-5 BridgeCustodyKey requirement.

---

## 10. Practice Questions â€” Section E

The following additional practice questions are provided for self-study. They are not part of the mock examination; they supplement the marked sections for candidates who wish to drill further.

### E.01 (3 marks)

**Question.** A `PartialFillBuffer` record in `KoreBridge` has `state_code=3` (CANCELLED) and `anchor_pending=true`. What sovereign obligation applies?

*Model answer.* A cancelled record with an outstanding anchor obligation must still be anchored. The sovereign evidence doctrine requires that every terminal-state record â€” including cancelled records â€” is anchored on KoreChain within the 90-second write SLO. The `anchor_tx_id` for the cancelled record is the evidence of its terminal state. A cancelled record without an `anchor_tx_id` is an unanchored evidence gap; it must be escalated.

### E.02 (3 marks)

**Question.** What is the doctrinal difference between a `ClaimProofWindow` and an `htlc_timelock_expiry`?

*Model answer.* `ClaimProofWindow` is a corridor-plane governance parameter specifying the window within which a claim proof must be presented to the corridor. It is governed by `KoreNation (corridor plane)` and is configured per-corridor. `htlc_timelock_expiry` is a cryptographic binding set at HTLC construction time in `KoreBridge`. Both parameters govern the timing of claim proof presentation, but they are owned by different subsystems and may be calibrated independently within the constraint that the `ClaimProofWindow` must be strictly less than the `htlc_timelock_expiry`.

### E.03 (3 marks)

**Question.** Why must a `SovereignIntervention` not be invoked before `htlc_timelock_expiry` has passed?

*Model answer.* `SovereignIntervention` is a last-resort primitive; its invocation creates a sovereign override of the HTLC protocol. If invoked before timelock expiry, the counterparty may still legitimately present a claim proof, producing a conflicting state: the SovereignIntervention has already forced a refund on the sovereign side while the counterparty claims on the other side. The correct posture is to wait for the HTLC timelock to expire, confirming that no legitimate claim is outstanding, before invoking the intervention.

### E.04 (8 marks)

**Scenario question.** A `SwapRefundPath` watcher process fails due to a host infrastructure outage. Forty-two swaps are in `TIMELOCKED` state with `htlc_timelock_expiry` values between 15 and 90 minutes in the future. Describe the sovereign response.

*Model answer.* The sovereign response proceeds in the following order:

1. The infrastructure failure must be detected and escalated immediately. The absence of `SwapTelemetry` emissions from the watcher beyond 180 seconds triggers a Sentinel `CASE_OPEN`.
2. The operations team restores the watcher process to operation. Every action taken during the outage is logged.
3. Upon restoration, the watcher must scan for all swaps in `TIMELOCKED` state and process any whose `htlc_timelock_expiry` has passed or is imminent.
4. For swaps whose timelock expiry has already passed and the refund path has not executed, a `BridgeIncidentDossier` is opened. These swaps are in an irrecoverable state from the HTLC perspective; their refund execution is governed by the corridor's manual rescue procedure (requiring `SovereignIntervention`).
5. The Board of Examiners requires: (a) the watcher restart log; (b) a list of all affected swaps with their timelock values; (c) the `BridgeIncidentDossier` for each swap that missed the refund window; (d) the KoreChain anchor of each resolution.

### E.05 (8 marks)

**Scenario question.** A production operator discovers that the `BridgeCustodyKey` active signatory count has fallen to 2 of 5 because two keyholders resigned within a week. Describe the immediate sovereign obligations.

*Model answer.* The sovereign obligations are:

1. **Immediate suspension.** The `BridgeCustodyKey` threshold policy requires 3-of-5 active signatories. A count of 2 falls below threshold. The affected `BridgeCustodyKey` must be suspended from production operations immediately.
2. **Escalation.** The operator escalates to the Corridor Chamber with a written explanation within 4 hours.
3. **Interim custody.** The Corridor Chamber convenes an emergency session to designate two interim signatories from the `WitnessCommittee` roster. Interim signatories must be credentialed at Practitioner level or above.
4. **Key provisioning ceremony.** A custody provisioning ceremony is conducted to issue key shares to the two interim signatories. The ceremony is conducted under the KoreVault ceremony protocol with full witness notation.
5. **Evidence.** The operator must produce: the resignation log, the suspension record, the escalation dossier, the Corridor Chamber resolution, and the ceremony attestation record. All records are anchored on KoreChain.
6. **Regulatory notification.** Because MiCAR mandates segregation and custody threshold integrity, the Corridor Chamber must notify the relevant competent authority if the threshold breach persisted for more than 24 hours.

### E.06 (3 marks)

**Question.** What is the LICK floor for the Bridge & Atomic Swap track, and what is the sovereign ceiling?

*Model answer.* The LICK floor is HMAC-SHA256. Any operation that cannot produce a signature of at least HMAC-SHA256 strength is rejected at the gateway. The sovereign ceiling is RSA-4096 with HSM backing. Operations that require the highest security classification (custody signing, BridgeCustodyKey provisioning, SovereignIntervention) must use RSA-4096 with HSM. The range between floor and ceiling is graduated; the corridor configuration specifies the required tier per operation class.

### E.07 (3 marks)

**Question.** What is the consequence of a missing `BridgeAuditBundle` when a `PartialFillBuffer` entry is voided?

*Model answer.* A voided `PartialFillBuffer` entry without an accompanying `BridgeAuditBundle` is an evidence gap. The sovereign evidence doctrine requires a `BridgeAuditBundle` for every void event, capturing: the original fill record, the void timestamp, the reason for void, and the `anchor_tx_id`. Without the bundle, the void event cannot be audited by the Board or a regulator. The gap is a Bond of Honour matter and must be reported by the operator who owns the `PartialFillBuffer` within 4 hours of detecting the absence.

---

## 11. Consolidated Mark Scheme Summary

| Section | Total marks | Pass marks | Distinction marks |
|---|---|---|---|
| A â€” Short Answer (20 Ã— 3) | 60 | 36 | 51 |
| B â€” Scenario Questions (3 Ã— 24) | 72 | 43 | 61 |
| C â€” Artefact Inspection (3 Ã— 10) | 30 | 18 | 25 |
| D â€” Doctrinal Essay | 40 | 24 | 34 |
| **Total** | **200** | **120 (60%)** | **170 (85%)** |

Note: The original Section B allocation in the examination instructions states 70 marks; the sub-question breakdown yields 72 marks (three scenarios Ã— three sub-questions Ã— 8 marks). The 2-mark difference is absorbed into the overall scaling. Examiners use the percentage score, not the raw mark, as the pass/distinction threshold.

*End of mock examination â€” including extended sections.*



---

## 12. Scenario Q&A Deep-Dives

The following deep-dives provide extended worked answers for the examination scenarios, written to distinction standard. Candidates should study these not as answers to memorise but as models of doctrinal prose.

### Deep-dive D1: Why sovereign pillars are not independent

Candidates who treat the seven sovereign pillars as independent checklist items consistently underperform. The examiners mark for *integration* â€” the ability to demonstrate how one pillar's failure creates obligations across the others.

Consider the scenario in B.01: a `ClaimProofWindow` operation is accepted by `KoreBridge`, and moments later `KoreVault` emits a contradicting `ReentrancyGuard` event. A shallow answer names two pillars and states "escalate to Sovereign Auditor." A distinction answer does the following:

1. Names the exact two pillars in tension: *'HTLC construction and sovereign time-bounds'* (pillar 1) is the basis for the accepted `ClaimProofWindow`; *'Bridge custody keys under threshold cryptography'* (pillar 2) is the basis for the `ReentrancyGuard` event from `KoreVault`.
2. Explains *why* they are in tension: the claim was accepted at the bridge layer, but the custody subsystem has detected a re-entrant state. The two systems now hold divergent views of the swap state.
3. Explains the resolution priority: under the sovereign posture, the custody subsystem (`KoreVault`) takes precedence over the bridge gateway acceptance when a re-entrancy event is raised. The bridge acceptance does not bind the custody layer.
4. Traces the evidence obligation: every record â€” the accepted `ClaimProofWindow`, the `ReentrancyGuard` event, the Sentinel case, the resolution narrative, the KoreChain anchor â€” forms a coherent dossier that must be complete and unbroken for seven years.
5. Names the regulatory anchors: ISO 20022 governs the messaging format of both the original request and the resolution; FATF Rec 16 governs the Travel Rule data block that accompanied the original `SwapProposal`.

This five-step structure is what the examiners reward at distinction.

### Deep-dive D2: The evidence artefact is not the operation

One of the most common conceptual errors at the Engineer examination is conflating the operation with its evidence artefact. The operation (e.g., claiming a swap) and the evidence artefact (the `korebridge_htlc` record with `anchor_tx_id` populated) are distinct things. The evidence artefact is the sovereign proof that the operation occurred. Without the artefact, the operation did not happen in the sovereign sense â€” regardless of what the counterparty system records.

This distinction has practical implications in B-type questions:

- A candidate who states "the operator must claim the swap" has described an *operation*.
- A candidate who states "the operator must produce the `korebridge_htlc` record with `state_code` COMPLETED, `anchor_tx_id` populated, and the record anchored on KoreChain within 90 seconds" has described the *evidence artefact*.

The examiner marks for the artefact description, not the operation description.

### Deep-dive D3: Regulatory anchors are jurisdiction-specific

Candidates who cite all five regulatory anchors for every question demonstrate that they have not understood the jurisdiction structure. The examiners deduct marks for irrelevant anchor citations in Section B because citing an anchor implies knowing when it applies.

The jurisdiction map for the Bridge & Atomic Swap track is:

| Regulatory anchor | Jurisdiction | Primary applicability |
|---|---|---|
| ISO 20022 | Global | Message format for all swap envelopes and confirmations |
| FATF Rec 16 | Global (VASP-to-VASP) | Travel Rule data block on above-threshold swaps |
| MiCAR | European Union | Custody arrangements (`BridgeCustodyKey`); CASP requirements |
| MAS PS-N02 | Singapore | DPT gateway admission; corridor whitelist requirements |
| UK JMLSG | United Kingdom | KYC/AML for corridor counterparties |

When a scenario involves a custody key breach, the examiner expects MiCAR. When a scenario involves a Singapore corridor, the examiner expects MAS PS-N02 plus MiCAR if custody is involved. When a scenario involves KYC on a corridor counterparty, the examiner expects UK JMLSG if the counterparty is UK-registered.

---

## 13. Section A Extended Model Answers

The following extended model answers apply to ten of the twenty Section A questions. They are provided at distinction standard to illustrate the level of doctrinal precision required.

**A.01 (extended).** `HTLC` (Hashed Time-Locked Contract) is the protocol primitive governing atomic swaps in `KoreBridge`. It encodes a SHA-256 preimage commitment and a corridor-calibrated timelock. The `HTLC` satisfies pillar 1 (*'HTLC construction and sovereign time-bounds'*) by ensuring that a swap either completes via claim proof presentation within the `ClaimProofWindow` or reverts to the `REFUNDED` state via the `SwapRefundPath` when the `htlc_timelock_expiry` passes. Without a correctly constructed `HTLC`, the corridor has no atomic guarantee: one leg may settle while the other does not, creating an irrecoverable inventory imbalance.

**A.03 (extended).** `BridgeCustodyKey` operations are primarily governed by MiCAR (Regulation (EU) 2023/1114 on Markets in Crypto-Assets), specifically the CASP requirements for custody of crypto-assets. MiCAR requires that custody arrangements meet threshold standards and that client assets are segregated from sovereign inventory. The Kore Nation satisfies the MiCAR custody threshold requirement through the 3-of-5 threshold signing policy on the `BridgeCustodyKey`. Secondary regulatory anchors include FATF Rec 16 where the custody operation accompanies a cross-border swap above threshold.

**A.06 (extended).** `SovereignIntervention` is a quorum-gated primitive in `KoreVault` that permits the Corridor Chamber, acting through the `WitnessCommittee`, to rescue a swap that is permanently stuck â€” typically because the counterparty has failed, the watcher process missed the refund window, or the `BridgeCustodyKey` fell below threshold during the swap lifecycle. The intervention requires 3-of-5 `WitnessCommittee` co-signatures and produces a KoreChain anchor record that documents the intervention, the grounds, the signatories, and the resolution. `SovereignIntervention` is a last resort; premature invocation â€” before the `htlc_timelock_expiry` has passed â€” is a doctrinal breach.

**A.08 (extended).** `SwapTelemetry` operations are governed principally by MiCAR (CASP observability requirements) and secondarily by FATF Rec 16 in so far as telemetry supports the detection of suspicious VASP-to-VASP transfer patterns. Telemetry emissions occur every 60 seconds from the corridor plane. An absence of telemetry beyond 180 seconds triggers a Sentinel `CASE_OPEN`; the inventory state derived from telemetry is no longer certifiable as current. Engineers who own the telemetry pipeline are personally responsible for its availability within the 180-second alert threshold.

**A.14 (extended).** `WitnessCommittee` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny'* by providing independent co-signatures on `SovereignIntervention` invocations, custody key provisioning ceremonies, and evidence disputes. The committee's 3-of-5 quorum requirement ensures no single party can unilaterally alter a swap state through the intervention mechanism. Its records are retained on KoreChain as part of the `BridgeAuditBundle` for each operation it witnesses.

---

*End of extended mock examination. This document is a sovereign instrument and forms part of credential pack `KN-CM-DLT-BAS-E-001`.*



---

## 14. Additional Section B Scenarios (Practice)

The following additional scenarios are provided for practice. They are not part of the marked mock examination.

### PB.01 â€” Practice Scenario: ReentrancyGuard deployment failure

**Scenario.** A production engineer is reviewing a post-deployment smoke test report for a new version of `KoreBridge`. The smoke test log shows that a claim attempt succeeded twice for the same swap: once via the primary connector and once via a failover connector that received a duplicate event. The swap is now in `COMPLETED` state in the primary connector and the secondary connector has an outstanding claim anchored in `TIMELOCKED` state.

**PB.01.1 (8 marks).** Identify the failure mode, the defending discipline that should have prevented it, and the immediate sovereign obligation.

*Model answer.* The failure mode is a re-entrancy bypass: the `ReentrancyGuard` was not enforced consistently across both the primary and failover connector paths. This violates pillar 5 (*'Defence against re-entrancy and partial-swap exploits'*). The defending discipline is the three-layer guard (application layer, database conditional UPDATE, and KoreChain anchor rejection of duplicate terminal transitions). The immediate sovereign obligations are: (1) suspend the failover connector; (2) open a `BridgeIncidentDossier`; (3) escalate to the Sovereign Auditor; (4) do not release any downstream evidence from either connector until the conflict is resolved. The preliminary dossier must be submitted within 4 hours.

**PB.01.2 (8 marks).** What CI/CD gate should have caught this before production deployment?

*Model answer.* The CI/CD pipeline for `KoreBridge` must include a `ReentrancyGuard` negative test: a test that submits two simultaneous claim calls for the same swap via different connectors and asserts that exactly one succeeds and the other is rejected with `REENTRANCY_DETECTED`. This test must be run against the failover connector configuration, not only the primary connector. A pipeline that passes this test on the primary connector path but not on the failover path has an incomplete test suite; such a suite is not eligible for production promotion.

**PB.01.3 (8 marks).** Which regulatory anchor requires that the engineer disclose this incident to the competent authority?

*Model answer.* MiCAR (Regulation (EU) 2023/1114) requires CASPs to report operational incidents that could affect the integrity of the crypto-asset service. A re-entrancy bypass that resulted in duplicate settlement evidence on a production corridor is such an incident. The report must be submitted to the relevant national competent authority within the period specified by MiCAR (typically within 24 hours of detection for major incidents). Additionally, FATF Rec 16 requires that Travel Rule records associated with the affected swaps are reviewed and re-submitted if the original records are in doubt.

### PB.02 â€” Practice Scenario: BridgeCustodyKey rotation during active swap

**Scenario.** A `BridgeCustodyKey` rotation ceremony is scheduled. At the time the ceremony begins, 7 swaps are in `TIMELOCKED` state on the corridor bound to that key. The ceremony lead proposes proceeding with the rotation and re-signing the in-flight swap records after rotation.

**PB.02.1 (8 marks).** Evaluate the ceremony lead's proposal against sovereign doctrine.

*Model answer.* The ceremony lead's proposal is not consistent with sovereign doctrine. Rotating the `BridgeCustodyKey` while swaps are in `TIMELOCKED` state creates a custody continuity gap: the swaps were authorised under the pre-rotation key, and their claim or refund paths are bound to the preimage commitments made under that key. Re-signing in-flight records after rotation is not a supported operation and would invalidate the chain of custody for those records. The correct sovereign posture is: (1) allow the in-flight swaps to reach a terminal state (`COMPLETED` or `REFUNDED`) before beginning the rotation ceremony; (2) if the ceremony timeline cannot wait, suspend the corridor from accepting new swaps and let existing swaps settle first; (3) never re-sign records after key rotation.

**PB.02.2 (8 marks).** What evidence must the ceremony produce for the Board of Examiners?

*Model answer.* The custody provisioning ceremony evidence bundle must include: (1) the ceremony initiation record with the roster of five designated signatories; (2) each signatory's HSM attestation proving their key share was generated in the HSM and never leaves it; (3) the ceremony transcript signed by all five signatories; (4) the KoreChain anchor of the new `BridgeCustodyKey` manifest; (5) the prior key's decommission record with anchor; (6) confirmation that zero swaps were in `TIMELOCKED` state at ceremony commencement. All records are retained for seven years under sovereign doctrine.

---

## 15. Examination Prose Standard

The examination is conducted in sovereign institutional prose. The Board of Examiners marks against the following prose standards in addition to the doctrinal content:

1. **Third-person.** Answers are written in third-person ('the operator escalates', not 'I would escalate').
2. **Formal present tense.** Events that represent standing obligations are stated in present tense ('the corridor operator *produces* the evidence bundle', not 'will produce' or 'should produce').
3. **Named primitives.** Named primitives always appear in `code font` with their correct case as documented in the sovereign doctrine. `BridgeCustodyKey` is not `Bridge Custody Key` or `bridge_custody_key`.
4. **Regulatory anchors.** Regulatory anchors are cited by their full name on first use. ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG. Abbreviations after first use are acceptable.
5. **No speculation.** Answers do not speculate about what "might" happen. Sovereign doctrine states what *does* happen; answers follow the same declarative style.

Answers that fail on prose standards receive a deduction of up to 10% from their section mark on the first failure, and a further 5% per subsequent failure. The Board publishes prose feedback on every examination.

---

*End of mock examination. All sections complete. This is a sovereign examination instrument forming part of credential pack `KN-CM-DLT-BAS-E-001`. Unauthorised reproduction is prohibited.*

---

## 16. Examination Administration Notes

### 16.1 Timing

The live examination is three hours. The recommended allocation is:

| Section | Recommended time | Total marks |
|---|---|---|
| Section A | 45 minutes | 60 |
| Section B | 60 minutes | 72 |
| Section C | 30 minutes | 30 |
| Section D | 45 minutes | 40 |
| Review | 20 minutes | — |

Candidates who exceed the Section A allocation sacrifice Section D preparation time. The Board of Examiners consistently observes that Section D is where distinction is won or lost; candidates who rush to Section D with insufficient time produce shallow essays.

### 16.2 Permitted materials

No reference materials are permitted in the examination room. The examination is a closed-book assessment. The following items are expressly prohibited:

- Printed or digital copies of the handbook.
- Annotated copies of the syllabus.
- Personal notes of any kind.
- Electronic devices with wireless capability.

Candidates who are found to have prohibited materials are removed from the examination. The incident is recorded in the Bond ledger. The Board of Examiners determines whether the incident constitutes a Bond of Honour breach.

### 16.3 Answer format

Section A: Write answers in the answer book using numbered headings (A.01, A.02, etc.). Answers should be 3–6 sentences. Answers that exceed 8 sentences without added doctrinal value are penalised for lack of precision.

Section B: Write answers using the sub-question numbering (B.01.1, B.01.2, etc.). Use structured prose; do not use bullet lists in Section B. The examiner marks for coherent sovereign analysis.

Section C: Write answers using the sub-question numbering (C.01.1, C.01.2, etc.). The corrective action in C.x.2 must be written as a numbered sequence of five steps.

Section D: Write the essay in continuous prose using the heading structure specified in the question. No bullet lists; no subheadings beyond those specified. The essay should demonstrate integration of concepts, not enumeration.

### 16.4 Viva component

The viva (20% of the total credential mark) follows the written examination within ten working days. The viva panel consists of two Board of Examiners members. The viva draws on any area of the credential curriculum; it is not limited to the written examination questions. Candidates who pass the written examination but fail the viva do not receive the credential; they may re-sit the viva once within six months.

---

*End of examination document. Total questions: Section A (20), Section B (3 scenarios, 9 sub-questions), Section C (3 inspections, 6 sub-questions), Section D (1 essay). Total marks: 200. Credential: KN-E-DLT-BAS. Pack reference: KN-CM-DLT-BAS-E-001.*

---

## 17. Re-sit Policy

Candidates who do not achieve the pass threshold on the written examination (120 of 200 marks, or 60%) may re-sit once within a 12-month window. The re-sit examines the full curriculum; there is no targeted re-sit for specific sections.

Candidates who do not pass the re-sit must complete a supervised remedial programme (minimum 8 hours of additional lab time and one supervised handbook review session) before applying for a second re-sit. A second re-sit requires Board of Examiners approval.

### 17.1 Re-sit preparation

The Board of Examiners provides each candidate with a written feedback report within five working days of the original examination. The feedback report identifies:

1. The sections where marks were lost and the nature of each loss (doctrinal error, evidence omission, regulatory anchor confusion, prose standard failure).
2. The sovereign pillars where understanding was insufficient.
3. Recommended handbook sections and lab exercises for re-study.
4. The minimum score in each section required to achieve an overall pass, given the candidate's profile.

### 17.2 Re-sit candidacy record

The Academy Registrar maintains a candidacy record for every examination sitting and re-sit.  The record includes: the candidate's anonymised identifier, the sitting date, the section scores, the overall score, and the formal outcome.  The candidacy record is retained for seven years under sovereign doctrine and may be referenced in Bond Court proceedings where the examination record is material to the matter.

Candidates who believe their examination was marked in error may submit a formal marking review request within ten working days of receiving their feedback report.  The request must identify the specific section, the question number, and the candidate's contention with specific reference to the model answer in `04-mock-exam.md`.  The Lead Faculty and External Examiner review the request jointly.  Their determination is final within the first-instance Academy process; candidates who wish to pursue the matter further must do so through the Bond Court.

A candidate's candidacy record — including all re-sit outcomes and any marking review determinations — forms part of their sovereign credential portfolio.  The portfolio is made available to the Board of Examiners, the Academy Registrar, and the Sovereign Auditor on request.  It is not shared with third parties without the candidate's written consent, except in Bond Court proceedings where the record is a sovereign instrument and disclosure is required by the Bond of Honour.

### 17.3 Candidacy record format

Each candidacy record entry contains the following fields, all required:

| Field | Description |
|---|---|
| `candidate_id` | Anonymised UUIDv4 identifier for the candidate |
| `sitting_date` | ISO 8601 date of the examination sitting |
| `section_a_score` | Raw marks awarded for Section A (0–60) |
| `section_b_score` | Raw marks awarded for Section B (0–72) |
| `section_c_score` | Raw marks awarded for Section C (0–30) |
| `section_d_score` | Raw marks awarded for Section D (0–40) |
| `total_score` | Aggregate raw score (0–200) |
| `percentage_score` | `total_score / 200 × 100`, rounded to one decimal place |
| `outcome` | `PASS`, `DISTINCTION`, or `FAIL` |
| `feedback_issued_date` | Date on which written feedback was issued to the candidate |
| `sitting_type` | `FIRST`, `RESIT_1`, or `RESIT_2` |

The candidacy record is sealed by the Lead Faculty within two working days of marking completion.  Sealed records may not be altered; corrections require a formal amendment process countersigned by the External Examiner.

*End of examination document — full version including re-sit policy.  Credential: KN-E-DLT-BAS.  Pack reference: KN-CM-DLT-BAS-E-001.*

Candidates who use the feedback report systematically and complete the recommended lab exercises before the re-sit consistently improve their scores.

### 17.2 Distinction on re-sit

A candidate who achieves distinction on a re-sit receives the full credential at distinction level. The re-sit result replaces the original result. The Board of Examiners does not record the original result on the credential certificate.

### 17.3 Bond of Honour and re-sit

A re-sit is not a Bond of Honour matter. The Bond of Honour is about conduct, not performance. A candidate who fails the examination honestly and re-sits honestly is not in breach. A candidate who submits fraudulent evidence in the laboratory or plagiarises a Section D essay is in breach, regardless of their marks.

---

## 18. Credential Issuance

On passing the written examination and the viva, the Board of Examiners issues the KN-E-DLT-BAS credential. The credential is:

1. Recorded on the KoreChain credential ledger with the holder's KoreID persona reference.
2. Issued as a signed credential certificate in PDF format.
3. Subject to the annual re-attestation cycle described in Section 11 of this document.

The credential is not transferable. It is associated with the holder's KoreID persona and cannot be assigned to another persona. A credential holder who changes their KoreID persona must apply to the Board of Examiners for a credential re-issuance.

*Credential pack KN-CM-DLT-BAS-E-001 — mock examination — end of all sections.*
