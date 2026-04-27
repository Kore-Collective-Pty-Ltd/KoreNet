# KoreChain-DLT — External Anchors — Associate (KN-A-DLT-EA) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Associate credential (`KN-A-DLT-EA`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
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

### A.01 — Define `ExternalAnchorPayload` and explain its role in `KoreChain`.

*Model answer (3 marks).* `ExternalAnchorPayload`: Chain-specific payload embedding a KoreChain root.  Within `KoreChain` it satisfies the pillar *'External chain adapter topology and custody.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.02 — What sovereign action results from a `ConfirmationDepth` failure in `Bitcoin adapter (Nethereum/NBitcoin variants)`?

*Model answer (3 marks).* A `ConfirmationDepth` failure in `Bitcoin adapter (Nethereum/NBitcoin variants)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.03 — Which regulatory anchor governs `FeeMarketOracle` operations?

*Model answer (3 marks).* `FeeMarketOracle` operations are governed by UK FCA Cryptoasset Financial Promotions Regime.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.04 — What doctrinal pillar does `ReorgWindow` satisfy?

*Model answer (3 marks).* `ReorgWindow` satisfies the pillar: *'Re-org tolerance and confirmation depth discipline.'*.  It does this by maximum allowed depth for reorganisation tolerance.  The pillar is tested in Section D.


### A.05 — Describe the evidence artefact produced by a successful `BitcoinOpReturn` operation.

*Model answer (3 marks).* A successful `BitcoinOpReturn` operation produces a signed record with: (1) `bitcoinopreturn_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.06 — Define `EthereumAnchorContract` and explain its role in `Bitcoin adapter (Nethereum/NBitcoin variants)`.

*Model answer (3 marks).* `EthereumAnchorContract`: Smart contract holding committed roots with governance.  Within `Bitcoin adapter (Nethereum/NBitcoin variants)` it satisfies the pillar *'Recovery under external network stress.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.07 — What sovereign action results from a `TronAnchorTx` failure in `Ethereum adapter (Nethereum)`?

*Model answer (3 marks).* A `TronAnchorTx` failure in `Ethereum adapter (Nethereum)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.08 — Which regulatory anchor governs `AnchorWallet` operations?

*Model answer (3 marks).* `AnchorWallet` operations are governed by UK FCA Cryptoasset Financial Promotions Regime.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.09 — What doctrinal pillar does `EvidenceRecoveryKit` satisfy?

*Model answer (3 marks).* `EvidenceRecoveryKit` satisfies the pillar: *'Anchor transaction lifecycle — submit, confirm, prove.'*.  It does this by runbook for reconstructing anchor evidence from raw chain data.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `AnchorRateLimit` operation.

*Model answer (3 marks).* A successful `AnchorRateLimit` operation produces a signed record with: (1) `anchorratelimit_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — Define `ExternalChainObserver` and explain its role in `Ethereum adapter (Nethereum)`.

*Model answer (3 marks).* `ExternalChainObserver`: Independent external observer co-signing confirmations.  Within `Ethereum adapter (Nethereum)` it satisfies the pillar *'Chain-specific forensics and evidence retrieval.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.12 — What sovereign action results from a `ForensicLedger` failure in `TRON adapter`?

*Model answer (3 marks).* A `ForensicLedger` failure in `TRON adapter` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.13 — Which regulatory anchor governs `ChainSelectionMatrix` operations?

*Model answer (3 marks).* `ChainSelectionMatrix` operations are governed by UK FCA Cryptoasset Financial Promotions Regime.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.14 — What doctrinal pillar does `SovereignBudgetBook` satisfy?

*Model answer (3 marks).* `SovereignBudgetBook` satisfies the pillar: *'Anchor transaction lifecycle \u2014 submit, confirm, prove.'*.  It does this by sovereign treasury book tracking anchor costs.  The pillar is tested in Section D.


### A.15 — Describe the evidence artefact produced by a successful `CrossChainBridgePosture` operation.

*Model answer (3 marks).* A successful `CrossChainBridgePosture` operation produces a signed record with: (1) `crosschainbridgeposture_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.16 — Define `ExternalAnchorPayload` and explain its role in `KoreChain`.

*Model answer (3 marks).* `ExternalAnchorPayload`: Chain-specific payload embedding a KoreChain root.  Within `KoreChain` it satisfies the pillar *'External chain adapter topology and custody.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.17 — What sovereign action results from a `ConfirmationDepth` failure in `Bitcoin adapter (Nethereum/NBitcoin variants)`?

*Model answer (3 marks).* A `ConfirmationDepth` failure in `Bitcoin adapter (Nethereum/NBitcoin variants)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.18 — Which regulatory anchor governs `FeeMarketOracle` operations?

*Model answer (3 marks).* `FeeMarketOracle` operations are governed by UK FCA Cryptoasset Financial Promotions Regime.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.19 — What doctrinal pillar does `ReorgWindow` satisfy?

*Model answer (3 marks).* `ReorgWindow` satisfies the pillar: *'Re-org tolerance and confirmation depth discipline.'*.  It does this by maximum allowed depth for reorganisation tolerance.  The pillar is tested in Section D.


### A.20 — Describe the evidence artefact produced by a successful `BitcoinOpReturn` operation.

*Model answer (3 marks).* A successful `BitcoinOpReturn` operation produces a signed record with: (1) `bitcoinopreturn_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.



## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone.

### B.01 — Scenario 1 (24 marks)

**Scenario.** A production operator submits a signed `ReorgWindow` envelope to `KoreChain`. The gateway accepts the LICK signature. `KoreChain` processes the request. Three seconds later, `Bitcoin adapter (Nethereum/NBitcoin variants)` emits a `BitcoinOpReturn` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.01.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Re-org tolerance and confirmation depth discipline.'* and the pillar *'Chain-specific forensics and evidence retrieval.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `ReorgWindow` record with its anchor transaction; (2) the `BitcoinOpReturn` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *FATF Rec 15 (New Technologies)* and *EU MiCAR (Markets in Crypto-Assets Regulation)*. Under *FATF Rec 15 (New Technologies)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** A production operator submits a signed `TronAnchorTx` envelope to `Bitcoin adapter (Nethereum/NBitcoin variants)`. The gateway accepts the LICK signature. `Bitcoin adapter (Nethereum/NBitcoin variants)` processes the request. Three seconds later, `Ethereum adapter (Nethereum)` emits a `AnchorWallet` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.02.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'External chain adapter topology and custody.'* and the pillar *'Anchor transaction lifecycle \u2014 submit, confirm, prove.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `TronAnchorTx` record with its anchor transaction; (2) the `AnchorWallet` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *EU MiCAR (Markets in Crypto-Assets Regulation)* and *UK FCA Cryptoasset Financial Promotions Regime*. Under *EU MiCAR (Markets in Crypto-Assets Regulation)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A production operator submits a signed `AnchorRateLimit` envelope to `Ethereum adapter (Nethereum)`. The gateway accepts the LICK signature. `Ethereum adapter (Nethereum)` processes the request. Three seconds later, `TRON adapter` emits a `ExternalChainObserver` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.03.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Re-org tolerance and confirmation depth discipline.'* and the pillar *'Chain-specific forensics and evidence retrieval.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.03.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `AnchorRateLimit` record with its anchor transaction; (2) the `ExternalChainObserver` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.03.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *UK FCA Cryptoasset Financial Promotions Regime* and *MAS PS-N02 (Singapore) DPT guidelines*. Under *UK FCA Cryptoasset Financial Promotions Regime*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.



## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action.

### C.01 — `ExternalAnchorPayload` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "externalanch_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:external-anchors-a",
  "persona_ref": "persona:kn:prod:external-anchors:operator-007",
  "state_code": 1,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0007",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.01.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'External chain adapter topology and custody.'*. (2) The `state_code` of 1 requires verification against the canonical enum for `ExternalAnchorPayload` in `KoreChain`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.01.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `ExternalAnchorPayload` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.02 — `BitcoinOpReturn` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "bitcoinopret_id": "550e8400-e29b-41d4-a716-446655440002",
  "corridor_ref": "corridor:production:external-anchors-a",
  "persona_ref": "persona:kn:prod:external-anchors:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'*. (2) The `state_code` of 2 requires verification against the canonical enum for `BitcoinOpReturn` in `Bitcoin adapter (Nethereum/NBitcoin variants)`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `BitcoinOpReturn` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `EvidenceRecoveryKit` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "evidencereco_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:external-anchors-a",
  "persona_ref": "persona:kn:prod:external-anchors:operator-007",
  "state_code": 3,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0015",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.03.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Fee market posture and sovereign budget envelope.'*. (2) The `state_code` of 3 requires verification against the canonical enum for `EvidenceRecoveryKit` in `Ethereum adapter (Nethereum)`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.03.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `EvidenceRecoveryKit` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.



## 7. Section D — Doctrinal Essay (40 marks)

### D.01 — Doctrinal essay (40 marks)

**Essay question.** Describe the doctrinal posture of the Kore Nation with respect to the External Anchors track. Your essay must:

1. State and defend each of the eight sovereign pillars for the track.
2. Explain how `ExternalAnchorPayload` and `ConfirmationDepth` interact to produce sovereign evidence.
3. Identify the regulatory anchors that apply and explain the Kore Nation's compliance posture.
4. Describe a failure scenario in `KoreChain` and explain how the sovereign posture guards against it.
5. Explain what the Bond of Honour requires of a holder of this credential.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Sovereign pillars — stated and defended | 10 |
| `ExternalAnchorPayload`/`ConfirmationDepth` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 120 of 200. Distinction threshold: 160 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
