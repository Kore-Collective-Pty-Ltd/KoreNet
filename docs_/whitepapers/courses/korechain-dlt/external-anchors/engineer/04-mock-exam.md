# KoreChain-DLT — External Anchors — Engineer (KN-E-DLT-EA) — Mock Examination

## Examination Governance

**Credential:** KN-E-DLT-EA  
**Reference:** KN-CM-DLT-EA-E-001  
**Duration:** 3 hours (180 minutes)  
**Total marks:** 200  
**Pass mark:** 140 (70%)  
**Distinction mark:** 170 (85%)  
**Bond of Honour:** Active throughout. All responses are submitted under Bond.  
**Permitted materials:** None. Closed-book examination.  

### Section summary

| Section | Type | Questions | Marks | Time guidance |
|---|---|---|---|---|
| A | Short answer | 20 questions × 3 marks | 60 | 40 minutes |
| B | Scenario analysis | 3 scenarios × 24 marks | 70 marks (gate: 35/70) | 60 minutes |
| C | Artefact inspection | 3 artefacts × 10 marks | 30 | 25 minutes |
| D | Extended doctrinal essay | 1 essay | 40 | 35 minutes |
| **Total** | | | **200** | **160 minutes active** |

Section B carries a gateway: candidates who score fewer than 35/70 on Section B are awarded a fail regardless of aggregate score.

All answers must be written in sovereign institutional prose (formal present tense, British English, third person where applicable). Answers using slang, abbreviations not defined in the glossary, or casual register will be marked down.

---

## Section A — Short Answer (60 marks)

*Answer all twenty questions. Each correct and complete answer earns 3 marks. Partial credit of 1 mark is available for answers that are directionally correct but incomplete. No mark deduction for incorrect answers.*

---

**A.01.** Name the ten production concepts that define the External Anchors Engineer curriculum and state the anchor module to which each belongs.

**Model answer.**  
`ExternalAnchorPayload` — KoreChain; `ConfirmationDepth` — Bitcoin adapter; `FeeMarketOracle` — Ethereum adapter; `ReorgWindow` — TRON adapter; `BitcoinOpReturn` — KoreChain and Bitcoin adapter; `EthereumAnchorContract` — Ethereum adapter; `TronAnchorTx` — TRON adapter and Ethereum adapter; `AnchorWallet` — all four modules; `EvidenceRecoveryKit` — KoreChain; `AnchorRateLimit` — Bitcoin adapter.

---

**A.02.** State the seven sovereign pillars of the External Anchors track and quote each in full.

**Model answer.**  
1. External chain adapter topology and custody. 2. Anchor transaction lifecycle — submit, confirm, prove. 3. Fee market posture and sovereign budget envelope. 4. Re-org tolerance and confirmation depth discipline. 5. Chain-specific forensics and evidence retrieval. 6. Recovery under external network stress. 7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

---

**A.03.** State the evidence SLO for write operations and for batch compactions, and identify from which event the SLO is measured.

**Model answer.**  
Write SLO: 90 seconds. Batch compaction SLO: 300 seconds. Both are measured from the moment the KoreChain block event is recorded in the event stream.

---

**A.04.** What is `state_code=9` and under what circumstances does the Bitcoin adapter assign it to a record?

**Model answer.**  
`state_code=9` is the DISPUTED state. The Bitcoin adapter assigns it when the `ConfirmationDepth` enforcer detects that the `confirmation_count` for a previously confirmed record has decremented (indicating a re-organisation event on the Bitcoin chain).

---

**A.05.** Identify the LICK signing algorithm at the floor and at the sovereign ceiling.

**Model answer.**  
Floor: HMAC-SHA256. Sovereign ceiling: RSA-4096 (HSM-backed).

---

**A.06.** Explain why the `FeeMarketOracle` must be polled at a frequency no lower than its configured refresh rate, and state what happens if a connector submits an anchor transaction with a stale fee bid.

**Model answer.**  
The `FeeMarketOracle` produces a fee bid that reflects current network conditions. If the bid is stale, the actual network floor may have risen above the bid level, causing the transaction to remain unconfirmed in the mempool indefinitely. This produces an SLO breach on the write path and, if unresolved, an evidence gap in the audit record.

---

**A.07.** Define `ConfirmationDepth` and explain why premature release of anchor evidence before the required depth is reached is a pillar-2 violation.

**Model answer.**  
`ConfirmationDepth` is the sovereign-mandated number of block confirmations required before anchor evidence is released on a given chain. Premature release is a pillar-2 violation (anchor transaction lifecycle) because a re-organisation event can invalidate a block before the confirmation depth is reached, retroactively invalidating the evidence. Evidence released before the confirmation depth is probabilistically unsafe and cannot be relied upon by a sovereign auditor.

---

**A.08.** State the data retention period for all anchor records and name the regulatory anchor that mandates it.

**Model answer.**  
Seven years. The retention obligation is mandated under US FinCEN 31 CFR 1010 (MSB obligations) and is adopted into sovereign doctrine.

---

**A.09.** Describe the three states of a circuit breaker and the transition conditions between them.

**Model answer.**  
CLOSED: requests flow normally. Transitions to OPEN when the failure count reaches the configured threshold within the rolling window. OPEN: all requests are immediately rejected with `CIRCUIT_OPEN`. Transitions to HALF_OPEN after the cooldown interval. HALF_OPEN: one probe request is allowed. Transitions back to CLOSED on probe success; returns to OPEN on probe failure.

---

**A.10.** What is the `AnchorWallet` and what custody model does it use?

**Model answer.**  
`AnchorWallet` is the threshold-custody wallet that holds the signing keys used to sign anchor transactions on all supported external chains. It uses a threshold-signature scheme (2-of-3 multisig for Bitcoin; multi-signature smart contract for Ethereum; TRC-20-compatible multi-sig for TRON) so that no single key-holder can unilaterally sign.

---

**A.11.** Explain the `EvidenceRecoveryKit` and state the minimum steps its runbook must document.

**Model answer.**  
`EvidenceRecoveryKit` is the runbook enabling reconstruction of complete anchor evidence from raw on-chain data without access to the KoreChain service. Its runbook must document: (1) how to locate the anchor transaction using only the block root hash and the chain explorer; (2) how to verify the `ExternalAnchorPayload` schema; (3) how to verify the LICK signature; and (4) how to cross-reference the recovered evidence against the KoreChain audit trail.

---

**A.12.** Identify the regulatory regime that requires anchor evidence to be reconstructable from raw chain data without access to the KoreChain service.

**Model answer.**  
EU MiCAR (Markets in Crypto-Assets Regulation). MiCAR requires that the anchor evidence package be sufficient to reconstruct the sovereign settlement record from raw chain data. Dependence on KoreChain availability for evidence reconstruction is a MiCAR-exposure point.

---

**A.13.** Define `BitcoinOpReturn` and state the maximum byte limit of its data payload.

**Model answer.**  
`BitcoinOpReturn` is the Bitcoin transaction output type using OP_RETURN to commit a non-spendable data payload embedding the KoreChain root. The maximum data payload is 80 bytes.

---

**A.14.** What is the canonical serialisation of the `ExternalAnchorPayload` into `BitcoinOpReturn` data?

**Model answer.**  
32 bytes for the root hash (hex-decoded), followed by 1 byte for the schema version, followed by up to 47 bytes reserved for future corridor metadata. The serialisation must be deterministic: re-serialisation of the same payload must produce the same bytes.

---

**A.15.** What action does the `ExternalChainObserver` perform, and why is it architecturally separate from the anchor connector?

**Model answer.**  
`ExternalChainObserver` is an independent observer service that co-signs confirmation events from external chains, providing a second attestation path. It is architecturally separate from the anchor connector so that a compromise of the connector does not also compromise the confirmation attestation, and so that the observer can catch re-orgs or confirmation reversals that the connector's polling logic might miss.

---

**A.16.** Name the five fields in the canonical anchor record that are classified under the 7-year retention obligation and that no connector may omit.

**Model answer.**  
`persona_ref`, `corridor_ref`, `state_code`, `evidence_ref`, and `recorded_at`. (Accept any five of the eleven listed in the canonical data model, provided all five are named correctly.)

---

**A.17.** What does FATF Recommendation 15 require of the External Anchors corridor, and which anchor record field provides the technical assurance?

**Model answer.**  
FATF Rec 15 (New Technologies) requires that all anchor records be attributable to a natural or legal person identifiable by KoreID. The `persona_ref` field provides the technical assurance by referencing a valid, current KoreID persona in the entitlement registry.

---

**A.18.** Describe the `ForensicLedger` and the class of events it captures.

**Model answer.**  
`ForensicLedger` is an append-only ledger of all external-chain forensic events, including re-orgs, Sentinel cases, rate-limit exhaustion events, SLO breaches, and circuit-breaker state changes. Its append-only nature ensures that no engineer can alter or remove evidence of past anomalies.

---

**A.19.** What is the Bond of Honour obligation of an engineer who discovers a sovereign evidence gap in production?

**Model answer.**  
The engineer must immediately open a Sentinel case of severity `CASE_ELEVATED`, preserve all available diagnostic evidence, initiate the `EvidenceRecoveryKit` procedure for the affected chain, and notify the Lead Engineer. The Bond of Honour requires disclosure: concealing a sovereign evidence gap is a Bond violation subject to Bond Court proceedings.

---

**A.20.** State the MAS PS-N02 obligation relevant to the `ReorgWindow` parameter and describe what an engineer must do when proposing a change to that parameter.

**Model answer.**  
MAS PS-N02 (Singapore) DPT guidelines require that `ReorgWindow` parameters be reviewed against current network conditions for TRON. A proposed change must be recorded in the change-management ledger and re-attested before deployment. The change must also be ratified by the Corridor Chamber if it constitutes a material alteration to the corridor's risk posture.

---

## Section B — Scenario Analysis (70 marks)

*Answer all three scenarios. Each scenario is marked out of 24 marks. A bonus of 2 marks per scenario is available for exceptional sovereign reasoning, bringing the notional maximum to 78 (capped at 70). Candidates must score at least 35/70 to pass this section; a score below 35 is an automatic fail regardless of aggregate.*

---

### B.01 — Fee Oracle Staleness Under Network Surge (24 marks)

**Scenario.** At 14:42 UTC on a production business day, the `FeeMarketOracle` for the Ethereum adapter begins returning `"stale": true` due to the failure of the approved oracle data source. The connector continues to submit anchor transactions using the cached fee bid from 14:30 UTC. By 14:55 UTC, three anchor transactions have been submitted to the Ethereum mempool but none has been included in a block. The SLO breach counter increments and Sentinel opens `CASE_ELEVATED`. The engineer on call receives the alert at 15:00 UTC.

**Sub-questions.**

**(a) (6 marks)** Identify the two sovereign pillars breached by the time the Sentinel case is opened. For each pillar, state the specific operational element that has failed.

**Model answer.** Pillar 3 (Fee market posture and sovereign budget envelope): the connector is using a stale fee bid that falls below the network floor, causing transactions to remain unconfirmed and the sovereign budget (gas paid but not confirmed) to be wasted. Pillar 2 (Anchor transaction lifecycle): the anchor transactions have been submitted but not confirmed, meaning the lifecycle has stalled at the confirmation stage and the SLO is breached.

**(b) (6 marks)** The engineer's first action is to confirm the oracle status. Write the exact command to query the oracle status and state what the engineer should check in the response.

**Model answer.** `curl -s https://external-anchors.kore.net/v1/fee-oracle/ethereum | jq '{base_fee_gwei, stale, stale_for_seconds, source_health, expires_at}'`. The engineer should check: `stale` is `true`; `stale_for_seconds` confirms the duration; `source_health` identifies which oracle source has failed; `expires_at` shows when the last valid bid expired.

**(c) (6 marks)** Describe the fee-bump procedure the engineer must execute to recover the stuck transactions, and identify the regulatory anchor relevant to the use of unapproved oracle sources as a workaround.

**Model answer.** The engineer submits a replacement transaction for each stuck anchor, using a Replace-By-Fee (RBF) strategy with a fee bid sourced from an emergency backup oracle approved in the corridor's onboarding dossier. The replacement transaction carries a fee at least 10% above the current network floor. The UK FCA Cryptoasset Financial Promotions Regime is relevant: it requires that fee bids not be sourced from unapproved sources. The engineer must not use an unapproved oracle, even as an emergency measure, without first obtaining an emergency waiver from the Lead Engineer and recording it in the change-management ledger.

**(d) (6 marks)** Draft the Sentinel case summary that the engineer must submit within 30 minutes of the alert. The summary must include the case reference, the timeline, the two pillars breached, the corrective actions taken, the regulatory anchors cited, and the Bond statement.

**Model answer (summary only — candidate answers will vary):** Case reference: `CASE_ELEVATED/ETH-FEE-ORACLE/<timestamp>`. Timeline: 14:30 oracle cache populated; 14:42 oracle source failed; 14:42–14:55 stale bid used for three submissions; 15:00 on-call engineer alerted. Pillars breached: 2 and 3. Corrective actions: fee-bump of three transactions; oracle source failover initiated; monitoring alert for oracle staleness tightened. Regulatory anchors: UK FCA Cryptoasset Financial Promotions Regime (oracle source approval); EU MiCAR (evidence package completeness). Bond statement: "This summary is submitted under Bond of Honour. I certify that all information herein is accurate and complete."

---

### B.02 — Re-organisation Exceeding the ReorgWindow on TRON (24 marks)

**Scenario.** The `ReorgWindow` monitor detects a re-organisation on the TRON chain at block depth 20, which exceeds the sovereign-configured `reorg_window_depth` of 15. Seven anchor transactions confirmed between blocks 18,441,200 and 18,441,214 are affected. The monitor flags all seven records as `state_code=9` (DISPUTED) and opens a `CASE_ELEVATED`. The Lead Engineer instructs the on-call engineer to execute the `EvidenceRecoveryKit` procedure for TRON and re-anchor all seven records.

**Sub-questions.**

**(a) (6 marks)** Explain why a re-organisation depth of 20 is categorically different from one of depth 10 (within the `ReorgWindow`), from the perspective of sovereign evidence doctrine.

**Model answer.** A re-org of depth 10, within the `ReorgWindow` of 15, is a probabilistically expected event that the sovereign doctrine accepts as tolerable: the `ConfirmationDepth` requirement is set to exceed the expected maximum re-org depth. A re-org of depth 20 exceeds the `ReorgWindow` and means that the confirmation depth that was supposed to guarantee safety has been violated. The evidence records that were released as confirmed are now invalidated retroactively. This is a sovereign evidence gap, not merely a technical anomaly: any party who relied on those seven records as settled evidence holds an unsupported claim.

**(b) (8 marks)** Write the command sequence to query all seven disputed records and re-anchor them, and explain the idempotency mechanism that prevents duplicate anchors if the re-anchor command is re-executed.

**Model answer.** Query: `curl -s "https://external-anchors.kore.net/v1/external-anchors/tron-adapter/evidence?state_code=9&corridor=$CORRIDOR" | jq '[.[] | {tron_adapter_id, tron_txid, tron_block_num}]'`. Re-anchor: for each record, re-submit the original `ExternalAnchorPayload` (retrieved via `GET /v1/external-anchors/korechain/evidence/{id}`) with `force_reanchor: true`. Idempotency: the connector checks the deduplication store keyed on `(korechain_id, "TRON_REANCHOR")`. If the key exists, the re-anchor is skipped. The `force_reanchor` flag increments the attempt counter but does not bypass the deduplication check.

**(c) (4 marks)** Identify the three regulatory anchors relevant to this scenario and state the specific obligation each imposes on the engineer.

**Model answer.** (1) MAS PS-N02 (Singapore): requires that `ReorgWindow` parameters be reviewed against current network conditions; the re-org exceeding the window indicates the parameter may need to be increased. (2) US FinCEN 31 CFR 1010: requires that all seven disputed records retain their 7-year retention metadata even after re-anchoring; the re-anchor must not overwrite the original `recorded_at`. (3) EU MiCAR: requires that the evidence package be reconstructable from raw chain data; the `EvidenceRecoveryKit` must be executed and the result filed as a supplementary artefact.

**(d) (6 marks)** What change to the `ReorgWindow` parameter would the engineer recommend in the post-incident report, and what governance process must the change follow before deployment?

**Model answer.** The engineer recommends increasing `reorg_window_depth` for TRON from 15 to at minimum 25 (based on the observed maximum depth of 20 plus a 25% safety margin). The change must follow the Corridor Chamber ratification process: (1) draft the change proposal with sovereign justification and regulatory anchors; (2) sign the proposal at LICK ceiling (RSA-4096); (3) submit to the Corridor Chamber for ratification; (4) record the ratification in the change-management ledger; (5) execute the parameter update in the sovereign parameter store; (6) verify the updated parameter is reflected in the `ReorgWindow` monitor configuration before the next production anchor cycle.

---

### B.03 — AnchorWallet Key Rotation Under Credential Expiry (22 marks + 2 bonus)

**Scenario.** The monthly `AnchorWallet` quorum health check reveals that key-holder 2's LICK certificate will expire in 18 days. Sovereign doctrine requires key rotation to be initiated when any certificate is within 60 days of expiry. The key rotation was not initiated at the 60-day mark. Sentinel opens `CASE_ELEVATED` citing a Bond of Honour obligation on the lead engineer who missed the 60-day check.

**Sub-questions.**

**(a) (6 marks)** Identify the failure in the lead engineer's ongoing operational obligations and state the Bond of Honour consequence.

**Model answer.** The lead engineer's obligation to review `AnchorWallet` key quorum health monthly and initiate key rotation when any certificate is within 60 days of expiry has been breached. The specific failure is that the 60-day trigger was reached without action. The Bond of Honour consequence is that the Sentinel `CASE_ELEVATED` constitutes a Bond record; if the case is not resolved within the prescribed escalation window, it is referred to Bond Court. The lead engineer's credential record is a primary exhibit in any Bond Court proceeding.

**(b) (8 marks)** Describe the key rotation procedure, including the quorum requirement, the LICK signing requirement, and the post-rotation verification steps.

**Model answer.** Key rotation requires: (1) all quorum participants (minimum 2 of 3) to be present in a supervised environment; (2) the new key-holder 2 certificate to be generated and signed at LICK ceiling (RSA-4096) in an HSM; (3) the new certificate to be registered in the sovereign parameter store with the old certificate's expiry date recorded; (4) the old certificate to be revoked after the rotation window (minimum 48 hours co-validity); (5) the quorum health endpoint to be queried and the result recorded in the Bond ledger; (6) each step to be signed into the Bond ledger by all present quorum participants. Post-rotation verification: query `GET /v1/wallet/quorum-health` and confirm `quorum_state: "HEALTHY"`; query `GET /v1/lick/certificate-status` for key-holder 2 and confirm `status: "VALID"` and `expires_in_days > 365`.

**(c) (4 marks)** What interim operational restriction must the Lead Engineer impose on the corridor while key-holder 2's certificate is within 18 days of expiry?

**Model answer.** The Lead Engineer must impose an elevated-monitoring posture: all anchor submissions must be double-attested by the remaining two key-holders until the rotation is complete. The corridor must be logged as operating under a key-expiry waiver in the change-management ledger. No new corridor onboarding may be approved until the rotation is complete.

**(d) (4 marks)** State the MAS PS-N02 and FATF Rec 15 obligations relevant to the `AnchorWallet` key rotation and explain how the rotation procedure satisfies them.

**Model answer.** MAS PS-N02 requires that changes to key-management parameters (including certificate rotation) be recorded in the change-management ledger and re-attested before taking effect. The rotation procedure satisfies this by recording each step in the Bond ledger and requiring LICK-signed attestation. FATF Rec 15 requires attributability of all anchor actions to an identifiable persona. The rotation procedure satisfies this by requiring all participants to sign into the Bond ledger under their KoreID personas.

**(e) (2 marks bonus)** Explain why the `EvidenceRecoveryKit` runbook for Bitcoin must be updated after a key rotation and within what time limit.

**Model answer.** The `EvidenceRecoveryKit` for Bitcoin documents how to verify the LICK signature on an `ExternalAnchorPayload`. After a key rotation, the new key's public certificate must be added to the runbook and the old key's certificate retained as a historical reference for evidence signed before the rotation. The runbook must be updated within 5 business days of the rotation, per sovereign doctrine.

---

## Section C — Artefact Inspection (30 marks)

*Three artefacts are presented. For each, identify all compliance concerns, cite the relevant data model fields and doctrinal obligations, and state the corrective action. Each artefact is marked out of 10 marks.*

---

### C.01 — Bitcoin Adapter Evidence Record

```json
{
  "bitcoin_adapter_id": "d3b07384-d9a1-4e5b-8c2e-0a1b2c3d4e5f",
  "corridor_ref": "corridor:sandbox:external-anchors-e",
  "persona_ref": null,
  "state_code": 3,
  "evidence_ref": "ev://sandbox/btc/d3b07384",
  "anchor_tx_id": null,
  "anchor_pending": false,
  "recorded_at": "2025-01-15T10:32:00Z",
  "btc_txid": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
  "confirmation_count": 6,
  "confirmation_depth_req": 6,
  "fee_sat_vbyte": 0
}
```

**Concerns.**

**Model answer.** (1) `persona_ref` is null: this violates the FATF Rec 15 requirement for attributability and the canonical data model requirement. Every anchor record must carry a valid `persona_ref` referencing a current KoreID persona. The gateway should have rejected this record at submission. (2) `anchor_tx_id` is null: this violates the canonical data model — `anchor_tx_id` must carry the KoreChain anchor transaction reference. A null `anchor_tx_id` with `state_code=3` (CONFIRMED) is contradictory: confirmation requires a prior KoreChain anchor, which produces an `anchor_tx_id`. (3) `fee_sat_vbyte` is 0: this is not physically possible for a confirmed Bitcoin transaction (the network floor is non-zero). A fee of zero indicates either a data corruption in the evidence record or that the field was not populated from the `FeeMarketOracle`. This must be investigated and corrected. **Corrective actions:** (1) Trace the submission event to the responsible persona and re-attest the record under Bond. (2) Query the KoreChain service for the `anchor_tx_id` corresponding to the `bitcoin_adapter_id` and patch the record. (3) Query the Bitcoin node for the actual fee paid and correct the `fee_sat_vbyte` field. Open a Sentinel case for evidence gap investigation.

---

### C.02 — ExternalAnchorPayload Envelope

```json
{
  "korechain_id": "7e57d004-2b97-0e7a-83c3-c3ba7e09b553",
  "corridor_ref": "corridor:internal:ops",
  "persona_ref": "persona:kn:sandbox:external-anchors:e:candidate-042",
  "state_code": 1,
  "evidence_ref": null,
  "anchor_tx_id": "kc://anchor/7e57d004",
  "anchor_pending": true,
  "recorded_at": "2025-01-15T10:31:00Z",
  "root_hash": "0000000000000000000000000000000000000000000000000000000000000000",
  "schema_version": 1,
  "lick_signature": "hmac-sha256:abcdef1234567890"
}
```

**Concerns.**

**Model answer.** (1) `corridor_ref` is `corridor:internal:ops`, which is not the entitlement scope of the persona (`persona:kn:sandbox:external-anchors:e:candidate-042`). The `corridor_ref` must match the issuing corridor's entitlement scope. A mismatch is a LICK validation failure; the gateway should have refused this envelope. (2) `root_hash` is all zeros: this is not a valid Merkle root. All-zero hashes indicate an uninitialised or default value. An anchor embedding an all-zero root hash is meaningless as evidence. (3) `schema_version` is 1: the current sovereign schema version is 3. A payload at version 1 uses an outdated schema and will be rejected by the proof service. (4) `evidence_ref` is null: per the canonical data model, `evidence_ref` must be populated when `state_code=1` (ACCEPTED) to provide the signed artefact pointer. (5) `anchor_pending` is true with `anchor_tx_id` set: this is inconsistent — if an `anchor_tx_id` exists, the anchor has been submitted and `anchor_pending` should reflect the confirmation status, not remain `true` indefinitely. **Corrective actions:** Reject this envelope; return it to the submitting system with a structured error citing each concern; open a Sentinel case for corridor entitlement mismatch.

---

### C.03 — Ethereum Adapter SLO Monitoring Record

```json
{
  "ethereum_adapter_id": "c0ffee00-1234-5678-9abc-def012345678",
  "corridor_ref": "corridor:sandbox:external-anchors-e",
  "persona_ref": "persona:kn:sandbox:external-anchors:e:candidate-007",
  "state_code": 2,
  "evidence_ref": "ev://sandbox/eth/c0ffee00",
  "anchor_tx_id": "kc://anchor/c0ffee00",
  "anchor_pending": true,
  "recorded_at": "2025-01-15T09:00:00Z",
  "eth_tx_hash": "0xaabbccddeeff00112233445566778899aabbccddeeff00112233445566778899",
  "block_number": null,
  "base_fee_gwei": 25.0,
  "max_fee_gwei": 30.0,
  "max_priority_fee_gwei": 1.5
}
```

**Concerns.**

**Model answer.** (1) `anchor_pending` is true and `state_code=2` (ANCHORED). The `recorded_at` is 09:00 UTC. If this record is being inspected at any time more than 90 seconds after 09:00, this constitutes an SLO breach: the write SLO is 90 seconds from block event to confirmation. The monitoring layer must have generated an SLO breach alert. (2) `block_number` is null: for `state_code=2` (ANCHORED), the `block_number` should be populated when the transaction is confirmed. A null `block_number` with `state_code=2` is internally inconsistent and suggests either a data population failure in the confirmation poller or that the state has been manually set without the confirmation having occurred. (3) `max_fee_gwei` of 30.0 is only 20% above `base_fee_gwei` of 25.0: the EIP-1559 model requires that `max_fee_gwei` be at minimum `base_fee + max_priority_fee`. Here 30.0 = 25.0 + 1.5 + 3.5, which is only a marginal buffer. Under surge conditions this bid may become insufficient. The `FeeMarketOracle` multiplier should produce a buffer of at least 200% of the base fee. **Corrective actions:** Verify whether the transaction has actually been confirmed on-chain; query `eth_getTransactionReceipt` for the `eth_tx_hash`; if confirmed, update `block_number` and set `anchor_pending=false`; if not confirmed, initiate the fee-bump procedure. Review the `FeeMarketOracle` multiplier configuration.

---

## Section D — Extended Doctrinal Essay (40 marks)

*Write an essay of at least 600 words responding to the following question. The essay is marked against the rubric below. The essay must be written under Bond of Honour and must close with a Bond-aware statement.*

---

**D.01.** The External Anchors corridor is described as a sovereign instrument of settlement, not a commercial offering. Explain what this distinction means for engineers who design and deploy external anchor connectors, with particular reference to the `ExternalAnchorPayload`, `ConfirmationDepth`, and `AnchorWallet` components. Your essay must cite at least three regulatory anchors, reference at least three sovereign pillars, and include a discussion of what it means for an engineer to act under Bond of Honour when a production component fails.

### Essay marking rubric

| Criterion | Description | Marks |
|---|---|---|
| **D.01.a — Sovereign instrument distinction** | Clearly articulates why a sovereign instrument differs from a commercial system in terms of evidence obligations, accountability, and regulatory posture | 8 |
| **D.01.b — ExternalAnchorPayload** | Correctly explains the payload's role in the evidence chain and the consequence of mishandling | 6 |
| **D.01.c — ConfirmationDepth** | Correctly explains the pillar-2 obligation and the risk of premature release | 6 |
| **D.01.d — AnchorWallet** | Correctly explains threshold custody and the Bond implications of key loss | 6 |
| **D.01.e — Regulatory anchors** | Minimum three cited, each with a specific and correct obligation stated | 6 |
| **D.01.f — Sovereign pillars** | Minimum three cited, each correctly referenced to the specific component under discussion | 4 |
| **D.01.g — Bond of Honour under failure** | Substantive, sovereign-correct discussion of disclosure obligation and Bond Court risk | 4 |
| **Prose quality** | Sovereign institutional prose: formal, third person, British English, no casual register | 4 marks (−1 per infraction, minimum 0) |
| **Bond closing statement** | Essay closes with a correct and sincere Bond-aware statement | 2 marks (0/2 if absent or insincere) |
| **Minimum length** | 600 words (candidate is penalised 1 mark per 50 words below 600) | (deduction only) |
| **Total** | | **40** |

### Model essay guidance (not for candidate — examiner reference only)

A strong model essay will open by articulating the distinction between sovereign settlement (where evidence must survive Board and regulator scrutiny for seven years without reliance on any single service) and a commercial offering (where evidence obligations are contractual and limited). It will then move through the three named components in turn, citing their data model fields and doctrinal obligations. On `ExternalAnchorPayload`, it will note that the `lick_signature`, `persona_ref`, and `corridor_ref` fields together constitute the chain of custody and that any gap in those fields is an evidentiary weakness. On `ConfirmationDepth`, it will cite the re-organisation risk, pillar 2 and pillar 4, and the chain-specific parameter governance (MAS PS-N02 for TRON). On `AnchorWallet`, it will discuss threshold custody as a mechanism that distributes the Bond obligation across the key-holder quorum and note that key loss forces the corridor into a degraded state that must be disclosed and documented. The regulatory anchors cited will include FATF Rec 15, EU MiCAR, and at minimum one of MAS PS-N02 or UK FCA. The Bond of Honour discussion will note that a production failure is not a commercial embarrassment but a sovereign evidence gap, and that the engineer's obligation under Bond is to disclose immediately, preserve evidence, and co-operate with Bond Court if convened. The essay closes: "This essay is submitted under Bond of Honour. Every statement herein is made in good faith and to the best of the candidate's sovereign knowledge."

---

*End of mock examination paper.*

*All responses are submitted under the Bond of Honour. Fabrication, omission of known material facts, or misrepresentation constitutes a Bond violation and will be referred to Bond Court.*
