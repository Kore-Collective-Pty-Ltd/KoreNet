# KoreChain-DLT — External Anchors — Practitioner (KN-P-DLT-EA) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Practitioner credential (`KN-P-DLT-EA`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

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

*Model answer (3 marks).* `EvidenceRecoveryKit` satisfies the pillar: *'Fee market posture and sovereign budget envelope.'*.  It does this by runbook for reconstructing anchor evidence from raw chain data.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `AnchorRateLimit` operation.

*Model answer (3 marks).* A successful `AnchorRateLimit` operation produces a signed record with: (1) `anchorratelimit_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — Define `ExternalChainObserver` and explain its role in `Ethereum adapter (Nethereum)`.

*Model answer (3 marks).* `ExternalChainObserver`: Independent external observer co-signing confirmations.  Within `Ethereum adapter (Nethereum)` it satisfies the pillar *'Chain-specific forensics and evidence retrieval.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.12 — What sovereign action results from a `ForensicLedger` failure in `TRON adapter`?

*Model answer (3 marks).* A `ForensicLedger` failure in `TRON adapter` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.13 — Which regulatory anchor governs `ChainSelectionMatrix` operations?

*Model answer (3 marks).* `ChainSelectionMatrix` operations are governed by UK FCA Cryptoasset Financial Promotions Regime.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.14 — What doctrinal pillar does `SovereignBudgetBook` satisfy?

*Model answer (3 marks).* `SovereignBudgetBook` satisfies the pillar: *'Anchor transaction lifecycle — submit, confirm, prove.'*.  It does this by sovereign treasury book tracking anchor costs.  The pillar is tested in Section D.


### A.15 — Describe the evidence artefact produced by a successful `CrossChainBridgePosture` operation.

*Model answer (3 marks).* A successful `CrossChainBridgePosture` operation produces a signed record with: (1) `crosschainbridgeposture_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.16 — Define `ExternalAnchorPayload` and explain its role in `KoreChain`.

*Model answer (3 marks).* `ExternalAnchorPayload`: Chain-specific payload embedding a KoreChain root.  Within `KoreChain` it satisfies the pillar *'External chain adapter topology and custody.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.17 — What sovereign action results from a `ConfirmationDepth` failure in `KoreChain`?

*Model answer (3 marks).* A `ConfirmationDepth` failure in `KoreChain` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.18 — Which regulatory anchor governs `FeeMarketOracle` operations?

*Model answer (3 marks).* `FeeMarketOracle` operations are governed by UK FCA Cryptoasset Financial Promotions Regime.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.19 — What doctrinal pillar does `ReorgWindow` satisfy?

*Model answer (3 marks).* `ReorgWindow` satisfies the pillar: *'Chain-specific forensics and evidence retrieval.'*.  It does this by maximum allowed depth for reorganisation tolerance.  The pillar is tested in Section D.


### A.20 — Describe the evidence artefact produced by a successful `BitcoinOpReturn` operation.

*Model answer (3 marks).* A successful `BitcoinOpReturn` operation produces a signed record with: (1) `bitcoinopreturn_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.



## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone.

### B.01 — Scenario 1 (24 marks)

**Scenario.** A production operator submits a signed `ReorgWindow` envelope to `TRON adapter`. The gateway accepts the LICK signature. `TRON adapter` processes the request. Three seconds later, `KoreChain` emits a `BitcoinOpReturn` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.01.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Re-org tolerance and confirmation depth discipline.'* and the pillar *'Chain-specific forensics and evidence retrieval.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `ReorgWindow` record with its anchor transaction; (2) the `BitcoinOpReturn` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *FATF Rec 15 (New Technologies)* and *EU MiCAR (Markets in Crypto-Assets Regulation)*. Under *FATF Rec 15 (New Technologies)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** A production operator submits a signed `TronAnchorTx` envelope to `Ethereum adapter (Nethereum)`. The gateway accepts the LICK signature. `Ethereum adapter (Nethereum)` processes the request. Three seconds later, `TRON adapter` emits a `AnchorWallet` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.02.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'External chain adapter topology and custody.'* and the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `TronAnchorTx` record with its anchor transaction; (2) the `AnchorWallet` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *EU MiCAR (Markets in Crypto-Assets Regulation)* and *UK FCA Cryptoasset Financial Promotions Regime*. Under *EU MiCAR (Markets in Crypto-Assets Regulation)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A production operator submits a signed `AnchorRateLimit` envelope to `Bitcoin adapter (Nethereum/NBitcoin variants)`. The gateway accepts the LICK signature. `Bitcoin adapter (Nethereum/NBitcoin variants)` processes the request. Three seconds later, `Ethereum adapter (Nethereum)` emits a `ExternalChainObserver` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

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
  "corridor_ref": "corridor:production:external-anchors-p",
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
  "corridor_ref": "corridor:production:external-anchors-p",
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
  "corridor_ref": "corridor:production:external-anchors-p",
  "persona_ref": "persona:kn:prod:external-anchors:operator-007",
  "state_code": 3,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0015",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.03.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Fee market posture and sovereign budget envelope.'*. (2) The `state_code` of 3 requires verification against the canonical enum for `EvidenceRecoveryKit` in `KoreChain`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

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

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 130 of 200. Distinction threshold: 164 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*


## 9. Section D — Model Essay

The following model essay is provided as the marking reference for the Board of Examiners. It represents the standard expected of a distinction-level candidate. Pass-level candidates are not expected to achieve this depth in all components; they are expected to demonstrate doctrinal accuracy and regulatory grounding.

---

**Model essay: The doctrinal posture of the Kore Nation with respect to the External Anchors track**

The Kore Nation's External Anchors track rests on seven sovereign pillars, each of which addresses a distinct failure mode in the anchoring of settlement records to external public blockchains. Together, these pillars constitute a posture: not merely a set of operational procedures but a sovereign commitment to the proposition that every settlement record in a KoreChain corridor can be forensically defended before a Board, a national regulator, or a sovereign auditor without exception and without ambiguity.

The first pillar — external chain adapter topology and custody — establishes that the choice of external chain is not an engineering preference but a sovereign decision ratified by the Corridor Chamber through the ChainSelectionMatrix. The matrix records which corridors anchor to which chains and under what confirmation depth parameters. A corridor's anchoring posture is a binding instrument; it cannot be altered unilaterally by an operator, an engineer, or even a Practitioner. The AnchorWallet is the custody instrument for each chain's fee expenditure; it is managed under threshold-custody procedures and its balance is subject to the SovereignBudgetBook daily allocation. The Practitioner's obligation at this layer is to verify that the topology is intact and that the wallet balances are above the sovereign reserve floor at each shift opening.

The second pillar — anchor transaction lifecycle: submit, confirm, prove — is the engine of the track. An ExternalAnchorPayload is submitted to the adapter, which produces a chain-specific transaction (BitcoinOpReturn, TronAnchorTx, or an EthereumAnchorContract root commitment). The transaction is submitted to the external chain's mempool and monitored until it reaches the sovereign ConfirmationDepth. Only at that point does the record carry the nchor_tx_id field and transition out of nchor_pending=true. Before that transition, the record is provisionally written but not yet sovereign evidence; it may not be included in any evidence pack.

The interaction between ExternalAnchorPayload and ConfirmationDepth is precisely this: the payload is the substance of the anchor (the LICK-signed hash of the compaction batch, the corridor reference, the epoch timestamp); the ConfirmationDepth is the threshold of chain-level immutability required before the payload is accepted as sovereign. A payload that has reached ConfirmationDepth is immutable in the sense that reversing it would require outpacing the honest majority of the external chain's mining or validating power across a number of blocks equal to the configured depth. The Kore Nation sets this depth conservatively above the network's observed re-org frequency, providing a margin of safety that satisfies the first-mover audit standard: the record existed in immutable form before the dispute arose.

The third pillar — fee market posture and sovereign budget envelope — addresses the operational risk that anchor transactions may be delayed or rejected by the external chain's fee market. The FeeMarketOracle provides real-time fee rate data for each supported chain; the adapters use this data to calibrate their fee bids. The SovereignBudgetBook allocates a daily spend ceiling for each corridor and each chain. The AnchorRateLimit imposes a per-corridor rate cap on anchor submissions, which protects the daily budget from exhaustion in high-volume periods. The Practitioner's obligation is to monitor the FeeMarketOracle freshness and to alert the treasury and the Engineer on-call when the daily spend approaches 80% of the budget ceiling by midday.

The fourth pillar — re-org tolerance and confirmation depth discipline — addresses the risk that a previously confirmed anchor transaction may be reversed by a chain reorganisation. The ReorgWindow parameter specifies the maximum re-org depth the Kore Nation will tolerate before treating affected records as REVERTED and initiating a recovery procedure. Any re-org event exceeding the ReorgWindow is the highest-severity SLO event in the track; it triggers a CASE_ELEVATED, immediate Sovereign Auditor notification, corridor hold, and, ultimately, invocation of the EvidenceRecoveryKit with Sovereign Auditor co-signature. The discipline here is asymmetric: the Kore Nation accepts the operational cost of conservative confirmation depth and re-org response in order to maintain the evidentiary integrity of the anchor chain.

The fifth pillar — chain-specific forensics and evidence retrieval — recognises that each external chain has a distinct transaction format, indexing model, and forensic interface. Bitcoin anchors are recovered from the blockchain via TXID and OP_RETURN output decoding. Ethereum anchors are recovered from the EthereumAnchorContract event log, with Merkle proof retrieval available for individual records. TRON anchors are recovered via the ForensicLedger, which provides a sequential audit log of all TRON anchor events; the ForensicLedger is the primary TRON forensic instrument and its continuity is a MAS PS-N02 compliance obligation.

The sixth pillar — recovery under external network stress — addresses what happens when the external chain is under stress: high mempool congestion, slow block production, or a re-org event. The Kore Nation's posture is to prefer delayed confirmation over rushed confirmation at insufficient depth. The EvidenceRecoveryKit is the last-resort recovery tool; it requires Sovereign Auditor co-signature to prevent unilateral evidence manipulation. The Practitioner's role under stress is triage and escalation: preserve state, open the correct Sentinel case type, notify the appropriate authority, and document every action with a LICK-signed timestamp.

The seventh pillar — evidence survives Board, regulator, and sovereign-auditor scrutiny — is the ultimate test of the entire posture. The eight sovereign evidence conditions that a record must satisfy are not administrative checkboxes; they are the minimum requirements for an anchor record to withstand adversarial examination. The regulatory anchors that apply — FATF Rec 15, EU MiCAR, UK FCA Cryptoasset Financial Promotions Regime, MAS PS-N02, and US FinCEN 31 CFR 1010 — each impose specific obligations that the Kore Nation's posture is designed to satisfy simultaneously. A record that satisfies all eight sovereign evidence conditions and has been retained for seven years is defensible under all five regulatory anchors.

The regulatory compliance posture is not a separate discipline from the operational posture; it is the same posture described from the regulator's perspective. When the Practitioner runs the daily health check, verifies evidence pack completeness, monitors ForensicLedger continuity, and documents every anomaly in the Sentinel system with LICK-signed timestamps, the Practitioner is simultaneously satisfying FATF Rec 15's risk-based control obligation, EU MiCAR's comprehensive records obligation, UK FCA's approved-person documentation obligation, MAS PS-N02's audit trail obligation, and US FinCEN's record-keeping obligation. The operational and the regulatory are not two different systems; they are one system described at two levels of abstraction.

A canonical failure scenario illustrates the posture's coherence. Suppose a TRON re-org event of depth 3 occurs against a ReorgWindow of 2. The fifteen records in the settlement window are now in state REVERTED (code 4). The Practitioner opens CASE_ELEVATED immediately, notifies the Sovereign Auditor, issues a corridor hold within 5 minutes, flags all fifteen records as eorg_suspect=true, and takes an evidence snapshot. The Practitioner does not re-submit transactions, does not invoke the EvidenceRecoveryKit without co-signature, and does not close the settlement window. The gap records — the original anchor records that were reversed — are retained permanently alongside the recovery records. When the Sovereign Auditor later directs recovery, the EvidenceRecoveryKit produces a co-signed recovery attestation that is itself anchored on KoreChain. The full chain of evidence — alert, case dossier, evidence snapshot, Sovereign Auditor direction, recovery attestation, and KoreChain anchor — is retained for seven years and is fully defensible before any of the five regulatory anchors.

The Bond of Honour governs the holder's conduct in every element of this posture. The Bond is continuous and absolute: it is not suspended during examinations, laboratory sessions, or sandbox operations. The holder may not fabricate evidence, falsify attestations, or delete records without Sovereign Auditor sign-off. The holder must report every observed Bond infraction, including infractions by personnel holding credentials superior to their own. The holder who operates under credential KN-P-DLT-EA does so as an agent of the Kore Nation's sovereign commitment to the integrity of the settlement record. That commitment is not a policy; it is a sovereign obligation, and the holder carries it in full.

---

*End of model essay.*


## 10. Examiner Calibration Notes

### 10.1 Section A calibration

Section A answers are graded against three criteria: correct identification of the concept or procedure (1 mark), accurate doctrinal detail (1 mark), and regulatory or evidentiary grounding (1 mark). Answers that are correct but omit the third criterion receive 2 out of 3. Answers that demonstrate doctrinal knowledge but apply it to the wrong concept receive 1 out of 3.

The following questions have historically high failure rates and require particular attention in marking:

- **Q.04 (BitcoinOpReturn confirmation depth):** Many candidates state a generic '6 confirmations' figure from public Bitcoin documentation. The sovereign answer must acknowledge that the confirmation depth is corridor-specific and retrieved from the ConfirmationDepth configuration, not from a fixed public standard.
- **Q.09 (TRON ForensicLedger):** Candidates sometimes conflate the ForensicLedger with a general audit log and fail to identify it as a TRON-specific instrument. Any answer that implies the ForensicLedger applies to Bitcoin or Ethereum receives 0 for the accuracy criterion.
- **Q.15 (EvidenceRecoveryKit co-signature):** Candidates sometimes state that the Practitioner invokes the kit unilaterally in an emergency. The sovereign answer must state the Sovereign Auditor co-signature requirement; omission of this requirement receives no credit for the accuracy criterion.
- **Q.19 (seven-year retention):** Candidates occasionally state 'five years' (citing a general financial records rule) or 'indefinitely' (overstating the requirement). The sovereign answer is seven years from creation, per sovereign doctrine.

### 10.2 Section B calibration

Section B scenarios are marked holistically across the three sub-questions. Where a candidate's diagnosis in sub-question (i) is incorrect, the subsequent sub-questions may still receive partial credit if the procedure and evidence artefact answers are internally consistent with the (incorrect) diagnosis. The examiner does not cascade the penalty for an incorrect diagnosis through all three sub-questions; each sub-question is marked on its own terms.

Distinction answers in Section B demonstrate: precise state code citation, correct Sentinel case type with time window, correct escalation path with named authority, and evidence artefact naming with sovereign standard citation. Pass answers demonstrate the first two of these four criteria consistently.

### 10.3 Section C calibration

Section C artefact inspection questions are marked primarily on the compliance concern identification (sub-question 1) and the corrective action draft (sub-question 2). Candidates who correctly identify a compliance concern but cite the wrong doctrinal basis receive half-marks for the concern identification. Candidates who draft a corrective action that resolves the stated concern but omits the 7-year retention obligation receive 80% of the corrective action marks.

### 10.4 Section D calibration

The essay is marked by two examiners independently. Where the two scores differ by more than 5 marks (out of 40), a third examiner adjudicates. The mark scheme components are weighted as stated in the examination paper; examiners do not have discretion to reweight components.

A distinction essay must satisfy all of the following: (a) all seven sovereign pillars are stated and defended (not merely listed); (b) the ExternalAnchorPayload / ConfirmationDepth interaction is explained with mechanical precision; (c) at least three regulatory anchors are cited by name with specific obligations; (d) the failure scenario analysis identifies a specific failure mode (not a generic description of 'failure'), names the correct state code, and traces the recovery procedure step by step; (e) the Bond of Honour obligation is expressed in the first person.

*End of examiner calibration notes.*

*End of mock examination document.*


## 11. Section A — Expanded Model Answers

The following expanded model answers are provided for examiner training and candidate self-study. Each answer satisfies the doctrinal depth expected of a distinction candidate. Three-mark answers for the live examination should capture the substance of these answers in condensed form.

**Q.01.** *What is the purpose of the ExternalAnchorPayload?*
The ExternalAnchorPayload is the primary data structure passed to an external chain adapter when initiating an anchor operation. It encodes the LICK-signed hash of the KoreChain compaction batch, the corridor reference, the epoch timestamp, and the target chain identifier. Its purpose is to produce a deterministic, tamper-evident commitment to a specific KoreChain settlement batch on an external public blockchain. Without this payload, the anchor operation has no sovereign substance; the chain transaction is merely a fee expenditure with no evidentiary value. The payload is the doctrinal link between the KoreChain ledger and the external immutability proof. Failure to populate the payload correctly produces a REJECTED (0) anchor state.

**Q.02.** *Define ConfirmationDepth in the context of this track.*
ConfirmationDepth is the minimum number of block confirmations that an external chain anchor transaction must receive before the Kore Nation treats it as sovereign evidence. The depth is chain-specific and corridor-specific; it is retrieved from the ConfirmationDepth configuration parameter rather than from any public standard or default. The depth is set conservatively above the chain's observed re-org frequency to provide a margin against chain reorganisation. Until the transaction reaches this depth, the anchor record remains in nchor_pending=true and may not be included in any evidence pack submitted to a Board, regulator, or sovereign auditor. The interaction between ExternalAnchorPayload and ConfirmationDepth defines when a batch's sovereign evidence lifecycle is complete.

**Q.03.** *What does the Bond of Honour require of a holder under this credential?*
The Bond of Honour is a continuous and absolute obligation binding the holder of credential KN-P-DLT-EA from the moment of issuance. It requires the holder to act at all times as an agent of the Kore Nation's sovereign commitment to the integrity of the settlement record. Specifically, the holder must: not fabricate, falsify, or delete any record without Sovereign Auditor sign-off; report every observed Bond infraction, regardless of the seniority of the person committing the infraction; maintain the seven sovereign evidence conditions for every anchor record under their stewardship; and exercise doctrinal precision in all Sentinel entries and operational logs. The Bond is not suspended during examinations, laboratory sessions, sandbox operations, or any other non-production context. Violation of the Bond is a ground for credential revocation.

**Q.04.** *State the Kore Nation's sovereign confirmation depth policy for Bitcoin anchors.*
The Kore Nation's sovereign confirmation depth policy for Bitcoin anchors is specified in the ConfirmationDepth configuration for each Bitcoin-anchoring corridor and is not a fixed public standard. The configuration records the minimum number of Bitcoin block confirmations required before the anchor is treated as sovereign evidence. The configuration is ratified by the Corridor Chamber and recorded in the ChainSelectionMatrix. An anchor that has not yet reached the configured depth remains in nchor_pending=true. The Practitioner's obligation is to monitor confirmation depth progress via the ExternalChainObserver and to escalate to CASE_ELEVATED if depth is not reached within the ReorgWindow tolerance. Candidates who cite a generic '6 confirmations' figure without acknowledging the corridor-specific configuration do not satisfy the sovereign standard.

**Q.05.** *What is the FeeMarketOracle and what obligation does it impose on the Practitioner?*
The FeeMarketOracle is the real-time fee rate data feed used by the external chain adapters to calibrate their fee bids for anchor transactions. It is a live dependency: if the oracle is stale, the adapters may underbid (causing transaction delay or mempool expiry) or overbid (causing unnecessary sovereign budget expenditure). The Practitioner's obligation is to verify oracle freshness at each shift opening and to alert the Engineer on-call when the oracle feed has not updated within the configured staleness threshold. When the daily budget is at risk of exhaustion, the FeeMarketOracle data is used to determine whether the budget is being consumed by fee volatility (external cause) or by an anchor rate anomaly (internal cause). Fee market anomalies are documented in the Sentinel system with a LICK-signed timestamp.

**Q.06.** *Explain the AnchorRateLimit and its relationship to the SovereignBudgetBook.*
The AnchorRateLimit is a per-corridor rate cap on the number of anchor submissions permitted per unit time. Its primary purpose is to protect the SovereignBudgetBook daily allocation from exhaustion in high-volume settlement periods or under anomalous load. The SovereignBudgetBook records the daily spend ceiling for each corridor and each chain; the AnchorRateLimit is the enforcement mechanism that prevents the ceiling from being breached through uncontrolled anchor submission rates. When the rate limit is triggered, pending anchor submissions are queued rather than dropped; the queue is cleared as budget headroom is restored. The Practitioner monitors the rate limit status as part of the daily health check and escalates if the queue depth exceeds the SLO threshold.

**Q.07.** *What is the ReorgWindow and when is it breached?*
The ReorgWindow is the maximum re-org depth that the Kore Nation will tolerate before treating affected anchor records as REVERTED (state code 4) and initiating a formal recovery procedure. It is set conservatively for each supported external chain and recorded in the corridor configuration. The window is expressed as a number of blocks: a chain re-org that reverses more blocks than the ReorgWindow parameter forces a CASE_ELEVATED response regardless of whether any specific anchor transaction was affected. A window breach is the highest-severity SLO event in the track; it triggers immediate Sovereign Auditor notification, a corridor hold, and invocation of the EvidenceRecoveryKit procedure. The doctrinal basis for this policy is the first-mover audit standard: the Kore Nation must be able to demonstrate that its evidence existed in immutable form before any dispute arose, and a deep re-org undermines that demonstration.

**Q.08.** *What is the AnchorWallet and under what custody model is it managed?*
The AnchorWallet is the custody instrument holding the fee payment keys and balances for each external chain used in a corridor's anchoring topology. It is not a general-purpose wallet; its sole authorised use is the payment of transaction fees for sovereign anchor submissions. The wallet is managed under a threshold-custody procedure specified in the SovereignBudgetBook; no single operator may spend from the wallet above the daily transaction limit without a second-factor approval. The wallet balance is checked as part of the daily health check and must remain above the sovereign reserve floor at all times. A balance below the reserve floor is a P2 incident and must be escalated to treasury operations within one hour. The AnchorWallet state is never shared or logged in plain text; only masked balance summaries are included in operational logs.

**Q.09.** *What is the ForensicLedger and to which chain does it apply?*
The ForensicLedger is the sequential audit log of all anchor events produced by the TRON adapter. It applies exclusively to TRON anchors; the Bitcoin and Ethereum adapters do not produce a ForensicLedger equivalent (Bitcoin uses TXID and OP_RETURN retrieval; Ethereum uses the EthereumAnchorContract event log). The ForensicLedger records each TRON anchor event in submission order, with the anchor hash, the TRON transaction ID, the confirmation depth at the time of record, and the LICK-signed timestamp of each state transition. The ForensicLedger's continuity is a MAS PS-N02 compliance obligation for the Singapore digital payment token regime; any gap in the ledger is a regulatory event requiring documentation and escalation. The Practitioner verifies ForensicLedger continuity as a mandatory daily health check item.

**Q.10.** *Describe the ChainSelectionMatrix and its governance.*
The ChainSelectionMatrix is the sovereign instrument recording which corridors anchor to which external chains, at what ConfirmationDepth, and under what fee market parameters. It is a binding policy document, not a configuration file editable by operators; changes to the matrix require ratification by the Corridor Chamber. The matrix is the doctrinal source of truth for the track's topology; in any forensic or regulatory proceeding, the matrix is the first instrument consulted to determine whether an anchor was expected and at what depth. The Practitioner may not deviate from the matrix without a signed Corridor Chamber instruction. The matrix is retained for seven years alongside all anchor records it governs.

**Q.11.** *What are the nine anchor state codes and their meanings?*
The nine anchor state codes are: 0 REJECTED (failed pre-submission validation); 1 ACCEPTED (validated and queued for submission); 2 PENDING_EXTERNAL (submitted to chain mempool, awaiting confirmation); 3 CONFIRMED (reached sovereign ConfirmationDepth, now sovereign evidence); 4 REVERTED (previously confirmed, reversed by chain re-org); 5 STUCK (submitted but not confirmed within SLO window); 6 RECOVERING (recovery procedure active, Sovereign Auditor engaged); 7 RECOVERED (recovery complete, co-signed attestation produced); 8 ESCALATED (CASE_ELEVATED open, board-level visibility). State 3 is the only state in which an anchor record may be included in a sovereign evidence pack. States 4, 5, and 8 all require immediate escalation; states 6 and 7 require Sovereign Auditor co-signature on all actions.

**Q.12.** *What is the EvidenceRecoveryKit and when may it be invoked?*
The EvidenceRecoveryKit is the last-resort recovery tool for anchor records that have entered state REVERTED (4) or STUCK (5) and cannot be recovered through normal operational procedures. Its invocation is controlled: the Practitioner may not invoke it unilaterally. Invocation requires a CASE_ELEVATED open in the Sentinel system, explicit Sovereign Auditor co-signature, and a written directive from the Sovereign Auditor authorising the recovery action. This control exists to prevent unilateral evidence manipulation by an operator acting under pressure. The kit produces a co-signed recovery attestation that is itself anchored on KoreChain and retained for seven years. The original gap records and the recovery attestation are both retained; gap records are never deleted.

**Q.13.** *What is CrossChainBridgePosture and what risk does it address?*
CrossChainBridgePosture is the Kore Nation's formal position on the use of cross-chain bridge protocols within the external anchors topology. The position is conservative: bridge protocols introduce custodial risk, smart contract risk, and re-org coordination risk that are incompatible with the sovereign evidence standard. The Practitioner's obligation is to refuse any instruction that would route anchor evidence through a bridge protocol that has not been ratified by the Corridor Chamber in the ChainSelectionMatrix. Any unauthorised bridge usage is a Bond of Honour infraction and must be reported immediately. This posture is aligned with the FATF Rec 15 guidance on new technology risk management and the UK FCA's view on cryptoasset infrastructure risk.

**Q.14.** *What is the ExternalChainObserver and what does it monitor?*
The ExternalChainObserver is the background process that monitors the external chains to which the Kore Nation's corridors are anchored. It tracks: block production rate and confirmation depth progression for pending anchor transactions; re-org events (including depth and affected transactions); mempool status for submitted transactions; and FeeMarketOracle feed freshness. The observer surfaces its data to the Practitioner through the health check dashboard and through Sentinel alerts. It does not take autonomous action; its role is detection and alerting. The Practitioner acts on observer output; the observer does not invoke recovery procedures or alter anchor state codes. Any observer alert that indicates a state code transition is required must be actioned by the Practitioner within the SLO window.

**Q.15.** *What authorisation is required before the EvidenceRecoveryKit may be invoked?*
The EvidenceRecoveryKit may not be invoked unilaterally by any Practitioner. The required authorisation is: (1) a CASE_ELEVATED must be open in the Sentinel system, referencing the affected records; (2) the Sovereign Auditor must have reviewed the case and issued a written directive authorising recovery; (3) the Practitioner must execute the kit in the Sovereign Auditor's presence or with real-time co-signature. No step may be taken in isolation. The control exists because the EvidenceRecoveryKit modifies the state of anchor records; without Sovereign Auditor oversight, a dishonest operator could manipulate evidence under the guise of recovery. This requirement is aligned with MAS PS-N02's mandate for audit trail integrity and EU MiCAR's comprehensive records obligation.

**Q.16.** *State the SLO targets for anchor write operations and batch compaction.*
The sovereign SLO targets are: 90 seconds for an anchor write operation (from submission of the ExternalAnchorPayload to acknowledgement by the adapter as ACCEPTED); and 300 seconds for batch compaction (from the close of a settlement window to the emission of the compaction batch to the anchor queue). These targets are sovereign, not aspirational: a breach triggers a Sentinel alert and a documented incident response. Breaches that persist beyond the response window escalate to CASE_ELEVATED. The targets are not independently negotiable by corridors; they are sovereign doctrine and apply uniformly across all corridors anchoring under the KN-P-DLT-EA track.

**Q.17.** *Identify two regulatory obligations that arise from the MAS PS-N02 notice.*
MAS PS-N02 is the Monetary Authority of Singapore's notice on risk management and operational requirements for digital payment token service providers. Under this notice, the Kore Nation has at minimum two obligations in the context of the External Anchors track: (1) it must maintain a complete and tamper-evident audit trail for all digital payment token operations, which in the context of this track means maintaining continuous ForensicLedger integrity for TRON anchors and complete anchor event logs for all chains; (2) it must have documented and tested incident response procedures for disruptions to payment operations, which in the context of this track means the EvidenceRecoveryKit procedure must be documented, tested, and co-signed by the Sovereign Auditor. Failure to satisfy either obligation exposes the Kore Nation to MAS enforcement action.

**Q.18.** *What is the LICK protocol and what does it guarantee?*
LICK (Ledger Integrity Commitment Key-signing) is the Kore Nation's cryptographic signing protocol for operational log entries, evidence artefacts, and anchor submissions. It uses HMAC-SHA256 for message authentication and RSA-4096 for document-level signing. LICK guarantees two properties: (1) authenticity — the signed artefact was produced by the stated holder of the signing key; and (2) integrity — the artefact has not been modified since signing. A LICK-signed timestamp on a log entry constitutes sovereign evidence that the entry existed in its current form at the stated time. All Sentinel entries, all evidence packs, all EvidenceRecoveryKit attestations, and all anchor submissions must carry a valid LICK signature. An entry without a LICK signature is not sovereign evidence and may not be included in a regulatory submission.

**Q.19.** *State the sovereign evidence retention period for anchor records.*
The sovereign evidence retention period for all anchor records, evidence packs, gap records, recovery attestations, and associated documentation is seven years from the date of creation of the record. This period applies uniformly regardless of whether the record is in state 3 (CONFIRMED), state 4 (REVERTED), or any other state. Gap records — records of anchors that failed, were reversed, or could not be recovered — are retained for the same seven-year period alongside the recovery documentation. The seven-year period is the sovereign minimum; specific regulatory anchors (in particular EU MiCAR and MAS PS-N02) may impose longer retention periods for specific record types, in which case the longer period governs.

**Q.20.** *What is the SovereignBudgetBook and who governs it?*
The SovereignBudgetBook is the sovereign instrument recording the daily spend ceiling for each corridor and each external chain within the External Anchors track. It allocates the maximum permissible anchor fee expenditure per 24-hour period and provides the threshold at which the AnchorRateLimit is triggered and the Practitioner must escalate to treasury operations. The book is governed by the Corridor Chamber; the Practitioner has read access and alerting obligations but may not modify the book. Changes to the book require a signed Corridor Chamber instruction and are recorded with LICK-signed timestamps. The book is a sovereign instrument and is retained for seven years alongside all anchor records to which it applies.


## 12. Mock Examination Answer Paper

The following answer paper template is provided for candidate use during mock examination practice. Candidates should complete this paper under timed conditions (3 hours) without reference to any materials not listed as permitted.

---

**KN-P-DLT-EA — External Anchors Practitioner**
**Mock Examination — Candidate Answer Paper**

Candidate name: _______________________________________________

Candidate number: _______________________________________________

Date: _______________________________________________

*Instructions: Complete all sections. Write your answers in the spaces provided. For Section A, each answer should be three to five sentences. For Sections B and C, follow the mark guidance for each sub-question. For Section D, write a structured essay of approximately 1,200 words.*

---

### Section A — Short Answer (60 marks)

*Answer all 20 questions. 3 marks each.*

**Q.01** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.02** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.03** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.04** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.05** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.06** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.07** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.08** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.09** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.10** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.11** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.12** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.13** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.14** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.15** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.16** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.17** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.18** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.19** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

**Q.20** (3 marks)

_______________________________________________
_______________________________________________
_______________________________________________

*Section A total (60 marks):* _______________

---

### Section B — Scenario Questions (60 marks)

*Answer all three scenarios. Follow sub-question marks as indicated.*

**Scenario B.01** (20 marks)

*(i) Diagnosis — 5 marks:*

_______________________________________________
_______________________________________________

*(ii) Immediate procedure — 8 marks:*

_______________________________________________
_______________________________________________
_______________________________________________

*(iii) Evidence artefact — 7 marks:*

_______________________________________________
_______________________________________________
_______________________________________________

---

**Scenario B.02** (20 marks)

*(i) State code identification — 5 marks:*

_______________________________________________
_______________________________________________

*(ii) Escalation path — 8 marks:*

_______________________________________________
_______________________________________________
_______________________________________________

*(iii) Corrective action — 7 marks:*

_______________________________________________
_______________________________________________
_______________________________________________

---

**Scenario B.03** (20 marks)

*(i) Fee market diagnosis — 5 marks:*

_______________________________________________
_______________________________________________

*(ii) Budget posture — 8 marks:*

_______________________________________________
_______________________________________________
_______________________________________________

*(iii) Regulatory obligation — 7 marks:*

_______________________________________________
_______________________________________________
_______________________________________________

*Section B total (60 marks):* _______________

---

### Section C — Artefact Inspection (40 marks)

**C.01** (4 marks — compliance concern):

_______________________________________________
_______________________________________________

**C.01** (6 marks — corrective action):

_______________________________________________
_______________________________________________
_______________________________________________

---

**C.02** (4 marks — compliance concern):

_______________________________________________
_______________________________________________

**C.02** (6 marks — corrective action):

_______________________________________________
_______________________________________________
_______________________________________________

---

**C.03** (4 marks — compliance concern):

_______________________________________________
_______________________________________________

**C.03** (6 marks — corrective action):

_______________________________________________
_______________________________________________
_______________________________________________

*Section C total (40 marks):* _______________

---

### Section D — Doctrinal Essay (40 marks)

*Essay (40 marks — approximately 1,200 words):*

_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________
_______________________________________________

*Section D total (40 marks):* _______________

---

**Total marks:** _______________  / 200

**Pass threshold:** 130 / 200

**Distinction threshold:** 164 / 200

---

*End of answer paper.*

*End of mock examination document.*
