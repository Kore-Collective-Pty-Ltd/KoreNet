# KoreChain-DLT — External Anchors — Associate (KN-A-DLT-EA) — Mock Examination

## Administrative Frame

**Credential.** KN-A-DLT-EA (reference KN-CM-DLT-EA-A-001).
**Total marks.** 200.
**Pass threshold.** 120 marks (60%).
**Distinction threshold.** 160 marks (80%).
**Section B gate.** 35 of 70 marks minimum; failure to achieve the gate fails the entire examination regardless of other section scores.
**Duration.** Four hours and thirty minutes.
**Bond of Honour.** In force throughout. All submissions are LICK-signed and timestamped. Evidence of fabrication, impersonation, or rubric manipulation terminates the examination and opens a Sentinel `CASE_ELEVATED`.
**Reference materials.** The sovereign doctrine constants table (provided on the examination front sheet) and the concept catalogue (one side, headings only) are the only permitted reference materials. No other documents, devices, or external sources are permitted.
**Submission.** All written answers are submitted as LICK-signed markdown documents to the designated submission endpoint before the close of the examination window. Evidence bundles for Section C are submitted to `/home/candidate/evidence/mock-exam/` before submission.

---

## Section A — Concept Identification and Doctrinal Mapping (60 marks)

*Instructions.* Answer all twenty questions. Each question is worth 3 marks. Marks are allocated as follows: 1 mark for the correct definition or identification; 1 mark for the correct module or subsystem; 1 mark for the correct doctrinal pillar. Full 3 marks are awarded only when all three elements are correct and expressed in sovereign institutional prose.*

*Time allocation: 45 minutes.*

---

**A-01.** Define `ExternalAnchorPayload`. Name the primary module responsible for its production. State the sovereign pillar that governs it.

**Model answer.** `ExternalAnchorPayload` is the chain-specific payload embedding a KoreChain root. The primary module responsible for its production is `KoreChain`. It is governed by Pillar 1 — External chain adapter topology and custody.

---

**A-02.** Define `ConfirmationDepth`. State the sovereign confirmation depth for each of the three external chains. Name the primary module.

**Model answer.** `ConfirmationDepth` is the sovereign confirmation depth per external chain. Sovereign depths: Bitcoin = 6 blocks; Ethereum = 12 blocks; TRON = 19 blocks. The primary module is `Bitcoin adapter (Nethereum/NBitcoin variants)`. Governed by Pillar 2 — Anchor transaction lifecycle.

---

**A-03.** Define `FeeMarketOracle`. State the sovereign multiplier applied to the Ethereum base fee and the minimum priority fee. Name the primary module.

**Model answer.** `FeeMarketOracle` is the oracle producing dynamic fee bids per chain. The sovereign multiplier applied to the Ethereum base fee is 1.25x. The minimum priority fee is 2 gwei. The primary module is `Ethereum adapter (Nethereum)`. Governed by Pillar 3 — Fee market posture and sovereign budget envelope.

---

**A-04.** Define `ReorgWindow`. State the sovereign re-org window for TRON in blocks and in approximate seconds. Name the primary module.

**Model answer.** `ReorgWindow` is the maximum allowed depth for reorganisation tolerance. The sovereign TRON re-org window is 19 blocks, which at a 3-second block time is approximately 57 seconds. The primary module is `TRON adapter`. Governed by Pillar 4 — Re-org tolerance and confirmation depth discipline.

---

**A-05.** Define `BitcoinOpReturn`. State the Bitcoin protocol limit for OP_RETURN data. Explain the consequence of exceeding this limit.

**Model answer.** `BitcoinOpReturn` is the OP_RETURN commitment embedding the KoreChain root in a Bitcoin transaction. The Bitcoin protocol limit for OP_RETURN data is 80 bytes. Exceeding this limit causes the transaction to be rejected at the Bitcoin adapter with `reason=payload_oversized`; the record is retained with `state_code=0` (REJECTED) and may not be used as evidence.

---

**A-06.** Define `EthereumAnchorContract`. Name the function called on the contract to commit a root. State the governance threshold for contract upgrades.

**Model answer.** `EthereumAnchorContract` is the smart contract holding committed roots with governance. The function called to commit a root is `commitRoot(bytes32 root, bytes32 corridorRef, uint256 timestamp)`. The governance threshold for contract upgrades is 3-of-5 Corridor Chamber multisig. Governed by Pillar 6 — Recovery under external network stress.

---

**A-07.** Define `TronAnchorTx`. Identify the field within the TRON transaction where the anchor payload is placed. Name the primary module.

**Model answer.** `TronAnchorTx` is the TRON transaction carrying the anchor payload with governance. The anchor payload is placed in the TRON transaction memo field, hex-encoded. The primary module is `Ethereum adapter (Nethereum)`. Governed by Pillar 1 — External chain adapter topology and custody.

---

**A-08.** Define `AnchorWallet`. State the signing threshold. Name the primary module. Name the failure event when the threshold is not met.

**Model answer.** `AnchorWallet` is the threshold-custody wallet funding external anchors. The signing threshold is 3-of-5. The primary module is `TRON adapter`. The failure event when the threshold is not met is `SIGNING_QUORUM_FAILURE`, which opens a Sentinel `CASE_ELEVATED`. Governed by Pillar 2 — Anchor transaction lifecycle.

---

**A-09.** Define `EvidenceRecoveryKit`. State the four steps of the kit. State the Associate tier's obligation when kit invocation is required.

**Model answer.** `EvidenceRecoveryKit` is the runbook for reconstructing anchor evidence from raw chain data. The four steps are: (1) query the `ForensicLedger` for the `external_tx_hash` of the target record; (2) retrieve the raw transaction from an external chain full node using chain-specific CLI commands; (3) verify the HMAC-SHA256 of the extracted payload against the KoreChain record; (4) produce an attested reconstruction record signed by a Practitioner and counter-signed by a Sovereign Auditor. The Associate tier obligation is to escalate to a Practitioner supervisor; Associates do not invoke the kit themselves. Governed by Pillar 2 — Anchor transaction lifecycle.

---

**A-10.** Define `AnchorRateLimit`. State the default rate and the maximum burst under waiver. Name the exception event produced on breach.

**Model answer.** `AnchorRateLimit` is the sovereign-budget rate limit on anchor transactions. The default rate is one anchor per 15-minute sovereign cadence. The maximum burst under a documented Corridor Chamber waiver is three per hour. The exception event produced on breach is `RATE_LIMIT_EXCEPTION`. Governed by Pillar 3 — Re-org tolerance (noting: this concept is assigned to Pillar 3 in the concept catalogue under fee market posture).

---

**A-11.** Define `ExternalChainObserver`. State the independence requirement. State when the observer's co-signature is mandatory.

**Model answer.** `ExternalChainObserver` is the independent external observer co-signing confirmations. The independence requirement is that the observer operates a full node not operated by the Kore Nation. The observer's co-signature is mandatory for a record to transition to `state_code=4` (FINALIZED); no record may be used as final sovereign evidence without it. Governed by Pillar 5 — Chain-specific forensics and evidence retrieval.

---

**A-12.** Define `ForensicLedger`. State the primary lookup key. Name the primary module.

**Model answer.** `ForensicLedger` is the ledger indexing external anchor transactions per root. The primary lookup key is the KoreChain root hash; the ledger returns the `external_tx_hash` on each chain where the root was anchored. The primary module is `TRON adapter`. Governed by Pillar 6 — Recovery under external network stress.

---

**A-13.** Define `ChainSelectionMatrix`. State the three chain roles it defines per asset class. State the gateway rejection reason for an un-ratified chain.

**Model answer.** `ChainSelectionMatrix` is the matrix governing which chain anchors which asset class. The three chain roles it defines per asset class are: primary chain, secondary chain, and fallback chain. The gateway rejection reason for an un-ratified or incorrectly specified chain is `reason=chain_selection_violation` with `state_code=0` (REJECTED). Governed by Pillar 1 — External chain adapter topology and custody.

---

**A-14.** Define `SovereignBudgetBook`. State the consequence of a budget overrun. Name the primary module.

**Model answer.** `SovereignBudgetBook` is the sovereign treasury book tracking anchor costs. The consequence of a budget overrun is: anchor submissions are suspended until Corridor Chamber authorisation for additional budget is received; the overrun is a Board-reportable event. The primary module is `Bitcoin adapter (Nethereum/NBitcoin variants)`. Governed by Pillar 2 — Anchor transaction lifecycle.

---

**A-15.** Define `CrossChainBridgePosture`. State the two conditions that trigger bridge routing. State the governance requirement.

**Model answer.** `CrossChainBridgePosture` is the posture document describing bridge relationships between the Ethereum adapter and each other chain. The two conditions that trigger bridge routing are: (1) a fee ceiling breach on the primary chain; (2) the primary chain being operationally unavailable. The governance requirement is Corridor Chamber ratification before any bridge routing configuration is changed. Governed by Pillar 3 — Fee market posture and sovereign budget envelope.

---

**A-16.** State the five regulatory frameworks that govern the External Anchors corridor. For each, give the full name and the principal corridor obligation it imposes.

**Model answer.** (1) FATF Recommendation 15 — New Technologies: requires records be created, retained, and producible. (2) EU Regulation 2023/1114, MiCAR — Markets in Crypto-Assets Regulation: requires audit trail completeness and regulator-accessible evidence packages. (3) UK FCA Cryptoasset Financial Promotions Regime: requires evidence quality standards for regulatory inspection. (4) MAS PS-N02 — Singapore DPT guidelines: requires prompt anomaly escalation and audit-trail integrity. (5) US FinCEN 31 CFR 1010 — MSB obligations: requires complete, signed, producible evidence records and record-keeping programme.

---

**A-17.** State the seven sovereign pillars of the External Anchors track verbatim.

**Model answer.** (1) External chain adapter topology and custody. (2) Anchor transaction lifecycle — submit, confirm, prove. (3) Fee market posture and sovereign budget envelope. (4) Re-org tolerance and confirmation depth discipline. (5) Chain-specific forensics and evidence retrieval. (6) Recovery under external network stress. (7) Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

---

**A-18.** State the sovereign evidence SLO for a write operation. State the batch compaction SLO. State the consequence of an unresolved SLO miss.

**Model answer.** The sovereign evidence SLO for a write operation is 90 seconds. The batch compaction SLO is 300 seconds. An unresolved SLO miss is a Board-reportable event. Any miss exceeding five minutes that remains unresolved and undocumented constitutes a Bond of Honour infraction.

---

**A-19.** State the LICK signing standard: the algorithm for the message body and the algorithm for the envelope signature. State the retention period for moderation bundles.

**Model answer.** The LICK message body is signed using HMAC-SHA256. The envelope signature uses RSA-4096 (LICK key family). The retention period for moderation bundles is seven years. The retention period for working submissions is 24 months. Bond Court matters are retained until the relevant process is closed.

---

**A-20.** Name the four modules of the External Anchors track. For each module, state the primary sovereign pillar it addresses and the primary key field of its canonical data model.

**Model answer.** (1) `KoreChain` — Pillar 1 — Topology and custody — `korechain_id`. (2) `Bitcoin adapter (Nethereum/NBitcoin variants)` — Pillar 2 — Lifecycle — `bitcoin_adapte_id`. (3) `Ethereum adapter (Nethereum)` — Pillar 3 — Fee market posture — `ethereum_adapt_id`. (4) `TRON adapter` — Pillar 4 — Re-org tolerance — `tron_adapter_id`.

---

## Section B — Scenario Analysis and Doctrinal Application (70 marks — gate: 35 marks)

*Instructions.* Answer all three scenarios. Marks are allocated per criterion as stated. The Section B gate of 35 marks out of 70 must be achieved independently of other sections; failure to achieve the gate fails the entire examination. Answers must be in sovereign institutional prose. All failure modes must be named precisely. All evidence obligations must be stated.*

*Time allocation: 90 minutes.*

---

### Scenario B-01 — The Fee Ceiling Spike (25 marks)

**Situation.** At 14:37 UTC on a Tuesday, the Ethereum network experiences a significant base fee spike. The `FeeMarketOracle` records `base_fee_gwei=187`. The sovereign fee ceiling is 200 gwei. At 14:42 UTC, `base_fee_gwei=205`. The `Ethereum adapter` emits `FEE_CEILING_BREACH=true`. Three anchor transactions are currently at `state_code=2` (PENDING) awaiting Ethereum submission, all three associated with US-connected counterparty operations under `corridor_ref=KN-PROD-USD-SETTLE-01`.

**Candidate brief.** You are the Associate on watch at 14:42 UTC. Describe, in the correct sovereign order, every action you take from observation to resolution. Your answer must address: (a) the immediate action on observing `FEE_CEILING_BREACH`; (b) the regulatory implications for the three pending records; (c) the fallback routing procedure; (d) the evidence obligations for each pending record; and (e) the waiver procedure if the Corridor Chamber approves an emergency fee ceiling increase.

**Mark scheme.**

| Criterion | Marks |
|---|---|
| Immediate action: preserve state; do not submit with over-ceiling fee; log breach timestamp | 4 |
| Regulatory implication for pending records: US FinCEN 31 CFR 1010 and MiCAR audit trail obligations; records not yet evidence | 4 |
| Fallback routing: consult `CrossChainBridgePosture`; confirm TRON as fallback; verify TRON adapter operational | 4 |
| Fallback submission: route to TRON adapter; record `chain_type=tron_fallback`; confirm at TRON depth 19 | 4 |
| Evidence obligations: each pending record updated with TRON `external_tx_hash` once confirmed; compaction lag waiver filed | 4 |
| Emergency ceiling waiver procedure: Corridor Chamber request with documented justification; waiver LICK-signed and anchored; new ceiling applied only after anchor | 5 |

Total: 25 marks.

---

### Scenario B-02 — The TRON Re-Org Event (25 marks)

**Situation.** At 09:15 UTC, the `TRON adapter` observes that a block at height 65,200,000 — which contained a TRON anchor transaction for `corridor_ref=KN-PROD-MiCAR-EQUITY-01` — has been orphaned by a chain reorganisation. The anchor transaction was previously at `state_code=3` (CONFIRMED, depth=19). The re-organisation depth was 20 blocks, which exceeds the sovereign `ReorgWindow` of 19 blocks. The `external_tx_hash` for this anchor is `L09-TRON-REORG-TX`.

**Candidate brief.** Describe, in the correct sovereign order, every action you take from observation to resolution. Your answer must address: (a) what `state_code` the record should be assigned and why; (b) the evidence consequence for `corridor_ref=KN-PROD-MiCAR-EQUITY-01`; (c) the regulatory implications under EU MiCAR; (d) the sovereign re-anchoring procedure; and (e) the relationship between the `ReorgWindow` configuration and this event.

**Mark scheme.**

| Criterion | Marks |
|---|---|
| State code: record transitions back to `state_code=2` (PENDING) or `state_code=0` (REJECTED); explain that CONFIRMED status is invalidated by re-org beyond window | 5 |
| Evidence consequence: record is not usable as sovereign evidence; evidence gap in `corridor_ref=KN-PROD-MiCAR-EQUITY-01` | 4 |
| EU MiCAR: audit trail completeness obligation; evidence gap must be resolved before period close; Compliance Officer escalation required | 4 |
| Re-anchoring procedure: submit new anchor transaction on TRON (or fallback); await confirmation at depth 19; update record with new `external_tx_hash`; LICK-sign and anchor; file evidence gap notification | 7 |
| ReorgWindow relationship: re-org depth of 20 exceeds sovereign window of 19; this is a window breach event; Corridor Chamber must review and may increase the TRON window; change requires Corridor Chamber ratification | 5 |

Total: 25 marks.

---

### Scenario B-03 — The Underfunded Wallet and MAS Compliance (20 marks)

**Situation.** At 11:00 UTC, the `AnchorWallet` for the Bitcoin adapter has a balance of 0.00002 BTC. The `FeeMarketOracle` estimates the current anchor transaction fee at 0.00015 BTC. Three Bitcoin anchor transactions are pending for `corridor_ref=KN-PROD-SG-TITLE-02` — a Singapore-connected corridor governed by MAS PS-N02.

**Candidate brief.** Describe, in the correct sovereign order, every action you take. Your answer must address: (a) the wallet condition detected; (b) the sovereign consequence for the three pending records; (c) the MAS PS-N02 obligations triggered; (d) the wallet top-up procedure; and (e) what evidence the Associate must produce before the end of the operational day.

**Mark scheme.**

| Criterion | Marks |
|---|---|
| Wallet condition: `AnchorWallet` underfunded; fee required (0.00015) exceeds balance (0.00002); transactions cannot be submitted | 3 |
| Consequence for pending records: three records remain at `state_code=2` (PENDING); `anchor_pending=true`; not usable as evidence | 3 |
| MAS PS-N02 obligations: prompt anomaly escalation required; audit trail integrity obligation; escalate to Compliance Officer before end of operational day | 4 |
| Top-up procedure: request emergency top-up from `SovereignBudgetBook` allocation; Corridor Chamber approval required; top-up funded and confirmed before re-submission | 5 |
| Evidence required by day close: three wallet shortage records with timestamps; MAS PS-N02 anomaly escalation record; top-up request and approval record; all LICK-signed and anchored | 5 |

Total: 20 marks.

---

## Section C — Artefact Inspection (30 marks)

*Instructions.* Three artefact excerpts are provided. For each artefact, answer the inspection questions. Each artefact is worth 10 marks. Answers must be concise and precise; incomplete identification of a discrepancy or governance gap does not attract partial marks.*

*Time allocation: 45 minutes.*

---

### Artefact C-01 — KoreChain Evidence Record (10 marks)

The following is an extract from a KoreChain evidence record submitted for sovereign audit.

```json
{
  "korechain_id": "3f7c9a21-4b8e-4d2a-9e1f-0c3d5b6a7e89",
  "corridor_ref": "KN-PROD-EUR-SETTLE-07",
  "persona_ref": "operator@korenet.internal",
  "state_code": 3,
  "evidence_ref": "arf:KN-2024-11-15-0047",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-11-15T14:23:07Z",
  "chain_type": "bitcoin",
  "external_tx_hash": "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2",
  "confirmation_depth_achieved": 6,
  "fee_paid_native": 18750,
  "reorg_window_applied": 2,
  "lick_signature": "RSA4096:3082010a028201...(truncated)",
  "hmac_body": "sha256:c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5"
}
```

**Inspection questions.**

1. This record has `state_code=3` (CONFIRMED) but `anchor_tx_id=null` and `anchor_pending=true`. Identify the discrepancy, name the sovereign principle it breaches, and state whether this record is usable as evidence. (4 marks)

2. The `reorg_window_applied` value is `2`. The sovereign default for Bitcoin is `6` (aligned with `ConfirmationDepth`). Identify the governance issue and state what action is required. (3 marks)

3. The `anchor_tx_id` is null but `external_tx_hash` is populated. Explain the difference between `anchor_tx_id` and `external_tx_hash` and state which field governs the sovereign evidence SLO. (3 marks)

**Model answers.**

1. The discrepancy is that `state_code=3` (CONFIRMED) is inconsistent with `anchor_pending=true` and `anchor_tx_id=null`. A record at CONFIRMED state must have an `anchor_tx_id` populated; `anchor_pending=true` indicates the KoreChain anchoring of the record itself has not completed. This breaches Pillar 2 (anchor transaction lifecycle) and Pillar 7 (evidence must survive scrutiny). The record is **not** usable as evidence until `anchor_tx_id` is populated.

2. `reorg_window_applied=2` is below the sovereign default of 6 for Bitcoin. This is a governance violation; the re-org window may not be reduced below the sovereign default without Corridor Chamber ratification. Required action: escalate to a Practitioner supervisor immediately; do not use the record as final evidence; investigate whether a Corridor Chamber waiver exists for this corridor; if no waiver exists, the configuration breach is a Board finding.

3. `external_tx_hash` is the hash of the Bitcoin transaction carrying the `ExternalAnchorPayload` on the external chain. `anchor_tx_id` is the KoreChain anchor transaction reference that proves the record itself has been anchored on KoreChain. The sovereign evidence SLO (90 seconds for write; 300 seconds for compaction) governs when `anchor_tx_id` must be populated. `external_tx_hash` governs the external chain confirmation; `anchor_tx_id` governs the sovereign evidence chain.

---

### Artefact C-02 — Ethereum Adapter Submission Log (10 marks)

The following is a sequence of API calls extracted from a production session log.

```
T+0:00  POST /v1/external-anchors/ethereum_adapter_nethereum/anchor
        body: chain_type=ethereum, root_hash=0xabcd...1234, fee_hint=manual, max_fee_gwei=38.0, priority_fee_gwei=1.5
        response: { "ethereum_adapt_id": "...", "state_code": 2, "max_fee_gwei": 38.0, "priority_fee_gwei": 1.5 }

T+0:15  GET /v1/external-anchors/ethereum_adapter_nethereum/evidence/{id}
        response: { "state_code": 2, "confirmation_depth": 0 }

T+2:30  GET /v1/external-anchors/ethereum_adapter_nethereum/evidence/{id}
        response: { "state_code": 2, "confirmation_depth": 0 }

T+5:00  GET /v1/external-anchors/ethereum_adapter_nethereum/evidence/{id}
        response: { "state_code": 5, "confirmation_depth": 0, "reason": "stuck_mempool" }
```

**Inspection questions.**

1. Identify why the transaction likely entered `state_code=5` (STUCK). Reference the specific `FeeMarketOracle` constants that govern this submission. (4 marks)

2. At `T+0:00`, the submission used `fee_hint=manual` with `max_fee_gwei=38.0`. State the governance violation this represents. (3 marks)

3. At `T+5:00`, the record is STUCK. Describe the Associate-tier action. Name the Sentinel escalation. (3 marks)

**Model answers.**

1. The transaction likely entered STUCK because `max_fee_gwei=38.0` and `priority_fee_gwei=1.5` are below the market rate at submission time. The `FeeMarketOracle` sovereign constants are: multiplier of 1.25x applied to `base_fee`, minimum `priority_fee_gwei=2`. If the network `base_fee` was, for example, 35 gwei, the oracle would recommend `max_fee = 35 * 1.25 + 2 = 45.75 gwei`. The submitted `max_fee=38` is below the oracle recommendation, and `priority_fee=1.5` is below the 2 gwei minimum. The transaction was not attractive to miners/validators and remained in the mempool unconfirmed.

2. The governance violation is using `fee_hint=manual` without oracle consultation. The sovereign posture of the Ethereum adapter requires that every anchor transaction fee is set by `FeeMarketOracle` consultation. Use of `fee_hint=manual` bypasses the oracle and is permissible only under a documented Corridor Chamber waiver. No waiver is evidenced in this log. This constitutes a fee market posture breach under Pillar 3.

3. The Associate-tier action: (a) preserve the STUCK record — do not attempt to resubmit without Practitioner authorisation; (b) log the STUCK state with timestamp and reason; (c) open Sentinel `CASE_OPEN` for the STUCK transaction; (d) escalate to the Practitioner supervisor with the full submission log, the oracle value at T+0:00 (to be retrieved from the oracle history endpoint), and the STUCK record details; (e) do not use the record as evidence until resolved.

---

### Artefact C-03 — TRON Adapter Forensic Query Response (10 marks)

The following JSON excerpt is the response to a `ForensicLedger` cross-chain search for root hash `0x9f8e7d6c5b4a39281716...` (truncated).

```json
{
  "root_hash": "0x9f8e7d6c5b4a3928171615141312111009...",
  "ledger_entries": [
    {
      "chain_type": "bitcoin",
      "external_tx_hash": "b1c2d3e4f5...",
      "confirmation_depth": 6,
      "state_code": 4,
      "recorded_at": "2024-11-20T08:00:00Z"
    },
    {
      "chain_type": "tron",
      "external_tx_hash": "c2d3e4f5a6...",
      "confirmation_depth": 19,
      "state_code": 3,
      "recorded_at": "2024-11-20T08:02:34Z"
    }
  ],
  "missing_chains": ["ethereum"]
}
```

**Inspection questions.**

1. The TRON entry has `state_code=3` (CONFIRMED) but not `state_code=4` (FINALIZED). Identify what is missing from the TRON record that prevents it from reaching FINALIZED. (3 marks)

2. The response includes `"missing_chains": ["ethereum"]`. Explain the potential evidence consequence and the regulatory implication under EU MiCAR if the asset class governed by this root requires Ethereum as its primary chain per the `ChainSelectionMatrix`. (4 marks)

3. For a regulator requesting evidence of this root anchor, state which entries from the `ForensicLedger` are acceptable as sovereign evidence at this moment and explain the criteria. (3 marks)

**Model answers.**

1. For the TRON record to reach `state_code=4` (FINALIZED), the `ExternalChainObserver` must provide a co-signature (`observer_signature` populated). The record at `state_code=3` is awaiting the observer's independent verification and co-signature. No record may reach FINALIZED without the observer's co-signature.

2. If the `ChainSelectionMatrix` designates Ethereum as the primary chain for the asset class governed by this root, the absence of an Ethereum anchor entry is a chain selection violation. The root has been anchored on Bitcoin and TRON but not on the designated primary chain. Under EU MiCAR, this constitutes an audit trail completeness gap: the sovereign evidence chain does not include the required primary-chain anchor. The Compliance Officer must be notified; the missing anchor must be remediated by submitting an Ethereum anchor for this root (subject to Corridor Chamber approval if outside the normal cadence); the gap is a Board-reportable event.

3. At this moment: the Bitcoin entry at `state_code=4` (FINALIZED) is acceptable as sovereign evidence — it has achieved the required confirmation depth and has passed the re-org window. The TRON entry at `state_code=3` (CONFIRMED) is acceptable as **provisional** sovereign evidence but not final sovereign evidence; it has not reached FINALIZED because the observer co-signature is absent. The Ethereum entry is missing entirely and cannot be used. For a regulator, the Bitcoin FINALIZED entry is the strongest available evidence artefact for this root; the TRON entry is flagged as provisional pending observer co-signature.

---

## Section D — Extended Essay (40 marks)

*Instructions.* Answer the one essay question. The essay must be written in sovereign institutional prose — third-person, formal present tense, British English. Minimum length: 1,200 words. Maximum length: 2,000 words. The essay is marked against the rubric stated below.*

*Time allocation: 60 minutes.*

---

### Essay D-01 — The Seventh Pillar and the Evidence Chain

**Question.** The seventh sovereign pillar of the External Anchors track states: *Evidence must survive Board, regulator, and sovereign-auditor scrutiny.* Drawing on all four modules of the External Anchors track and at least four of the fifteen governing concepts, compose an essay that: (a) explains what it means for evidence to "survive" such scrutiny; (b) describes the technical and doctrinal mechanisms by which the corridor produces survivable evidence; (c) identifies the specific failure modes that most directly threaten evidence survival; and (d) explains the role of the Associate operator in maintaining the sovereignty of the evidence chain.

**Essay mark rubric.**

| Criterion | Marks |
|---|---|
| **Doctrinal framing.** The essay correctly frames "evidence survival" in sovereign institutional terms: evidence must be machine-verifiable, LICK-signed, anchored on KoreChain, and retainable for seven years. Mentions all three scrutiny contexts (Board, regulator, sovereign auditor) with distinct characteristics. | 8 |
| **Technical mechanisms.** The essay describes at least four of the following mechanisms: HMAC-SHA256 body signing; RSA-4096 envelope signature; KoreChain anchor SLO; `ConfirmationDepth` threshold; `ExternalChainObserver` co-signature; `ForensicLedger` indexing; `EvidenceRecoveryKit` invocation; seven-year retention. Each described mechanism is accurate and tied to a named module. | 10 |
| **Governing concepts.** At least four of the fifteen governing concepts are used correctly, in doctrinal language, each tied to its module and pillar. | 8 |
| **Failure mode analysis.** At least three failure modes that directly threaten evidence survival are named and their evidence consequences described. The essay connects each failure mode to the defending discipline and the regulatory consequence. | 8 |
| **Associate role.** The essay clearly and accurately describes the Associate's specific obligations: LICK-signing, SLO monitoring, escalation triggers, evidence bundle production, Bond of Honour recitation, and the limits of Associate authority (no independent ratification, no independent kit invocation). | 6 |

Total: 40 marks.

---

**Notes for examiners.** Section D essays that fail to name the governing concepts verbatim, that use informal language, or that attribute technical mechanisms to incorrect modules do not achieve more than 50% of available marks regardless of length. Essays that correctly apply sovereign doctrine, use all fifteen concepts in context, and demonstrate integration across all four modules may achieve full marks without reaching the maximum word count.

The distinction threshold for Section D is 32 marks (80%). A candidate who achieves 32 marks on the essay and achieves the Section B gate demonstrates Pillar 7 comprehension at distinction level.

---

## Marking Instructions for Faculty

The following instructions govern examination administration and marking for this mock assessment.

1. All answer scripts are collected as LICK-signed markdown submissions before the end of the examination window. No late submissions are accepted; a missing submission is recorded as a non-attempt on the relevant section.

2. Section A is marked by the lead examiner using the model answers as the exclusive reference. Partial marks are not awarded for Section A — each question is 3 marks or 0 marks, allocated as 1+1+1 per element. An answer that correctly names the concept and module but cites the wrong pillar receives 2 marks. An answer that names the concept but incorrectly names the module receives 1 mark.

3. Section B is marked by two examiners independently. Divergences of more than 3 marks per scenario are escalated for moderation by the Lead Faculty. The mark scheme per scenario criterion is the sole reference; examiners do not award marks for content not on the mark scheme.

4. Section C is marked using the model answers as the exclusive reference. Each artefact inspection is marked criterion by criterion; partial marks within a criterion are awarded where a candidate identifies part of the issue but not the complete consequence or governance implication.

5. Section D essays are marked against the rubric using a holistic-within-band approach per criterion. Examiners first assign a band (0–2, 3–4, 5–6 etc. depending on criterion total) and then a precise mark within the band. Both examiners read every essay independently; divergences of more than 4 marks on the total essay are escalated for moderation.

6. The Section B gate of 35 marks is calculated from the Section B raw total before any moderation. A candidate who scores below 35 on Section B fails the entire examination; this outcome is reported to the Board of Examiners for the credential decision and cannot be appealed at the faculty level.

7. All mark sheets, model answers, and anonymised candidate scripts are retained for seven years as moderation artefacts. Mark sheets are LICK-signed by both examiners and countersigned by the Lead Faculty before submission to the Board of Examiners.
