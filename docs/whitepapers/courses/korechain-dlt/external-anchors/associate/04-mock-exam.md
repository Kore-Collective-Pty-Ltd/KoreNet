# KoreChain-DLT â€” External Anchors â€” Associate (KN-A-DLT-EA) â€” Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Associate credential (`KN-A-DLT-EA`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week of the programme; the mark contributes to formative feedback only and does not count toward the credential result.

All model answers reflect the sovereign constants in force at the date of issue. Candidates are assessed against current doctrine; no inference from prior cohort materials is acceptable.

## 2. Sovereign Pillars

The following seven pillars govern all questions in this examination. Section D requires the candidate to state and defend each pillar in full.

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle â€” submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Examination Instructions

### 3.1 Sitting rules

- Closed-book. No electronic devices except the Academy-issued workstation in review mode.
- Individual sitting under invigilator supervision.
- Candidate identifies themselves with KoreID persona certificate.
- Handwritten or typed answers on Academy-issued materials only.
- The sitting is under Bond of Honour; any infraction is escalated immediately to the Board of Examiners.
- Time calls are given at 60-minute and 30-minute intervals.
- Candidates must remain seated until the invigilator confirms dismissal.

### 3.2 Mark allocation

| Section | Weight | Marks |
|---|---:|---:|
| A â€” Short-answer | 30% | 60 |
| B â€” Scenario | 35% | 70 |
| C â€” Artefact inspection | 15% | 30 |
| D â€” Doctrinal essay | 20% | 40 |
| **Total** | **100%** | **200** |

### 3.3 Thresholds

- Pass: 120 of 200 (60%).
- Distinction: 160 of 200 (80%).
- Section B gate: 35 of 70 (50%) minimum regardless of aggregate score.
- A candidate who fails the Section B gate cannot receive a Pass even if the aggregate reaches 120.

### 3.4 Time guidance

| Section | Recommended time |
|---|---:|
| A â€” Short-answer | 50 minutes |
| B â€” Scenario | 70 minutes |
| C â€” Artefact inspection | 30 minutes |
| D â€” Doctrinal essay | 30 minutes |
| Review | 10 minutes |
| **Total** | **3 hours** |

### 3.5 Citation standard

Model answers cite sovereign constants by name. Candidates must use canonical enum names and sovereign constant values. The fee oracle formula is `1.25 x base_fee + 2 gwei priority` with a ceiling of 200 gwei. Confirmation depths are: Bitcoin 6, Ethereum 12, TRON 19. The KoreChain cycle is 15 minutes. The write SLO is 90 seconds; the batch SLO is 300 seconds.

## 4. Section A â€” Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers are 3-6 sentences. Model answers cite subsystems, enums, or regulatory anchors. Partial credit is awarded in increments of 1 mark per question at the examiner's discretion.

---

### A.01 â€” Define `ExternalAnchorPayload` and state its sovereign custody duty.

**Model answer (3 marks).** `ExternalAnchorPayload` is the chain-specific payload embedding a KoreChain cycle root into an external blockchain transaction. Its sovereign custody duty is to ensure the root is immutably recorded on the external chain before the internal record advances to `state_code=3` (CONFIRMED). A missing or null `anchor_tx_id` at the SLO boundary (90 seconds write, 300 seconds batch) constitutes a sovereign evidence gap requiring immediate escalation. The record is retained for seven years under sovereign doctrine.

---

### A.02 â€” What is the sovereign action sequence when a Bitcoin anchor fails to reach confirmation depth 6 within the `ReorgWindow`?

**Model answer (3 marks).** When a Bitcoin anchor fails to reach confirmation depth 6 within the `ReorgWindow`, the adapter transitions the record to `state_code=5` (STUCK). The gateway emits a `CASE_OPEN` on the operator persona via Sentinel. The operator must halt downstream processing, open an incident dossier, and attempt re-confirmation within 15 minutes. If depth 6 is not reached after three re-attempts, the matter escalates to `CASE_ELEVATED` and a Sovereign Auditor is engaged. All re-attempt records are retained alongside the original STUCK record for seven years.

---

### A.03 â€” Name the two regulatory anchors most directly governing `FeeMarketOracle` operations and state what each requires.

**Model answer (3 marks).** The two primary regulatory anchors are: (1) FATF Recommendation 15 (New Technologies) â€” requires that all fee-related operational decisions are auditable and that fee computation records are retained; (2) EU MiCAR (Markets in Crypto-Assets Regulation) â€” requires transparent fee disclosure and cost documentation for crypto-asset operations. The `FeeMarketOracle` must log each fee computation event with its `base_fee`, the multiplier (1.25x), the priority tip (2 gwei), and the result, retaining these for seven years.

---

### A.04 â€” State the confirmation depth constants for Bitcoin, Ethereum, and TRON and explain why each differs.

**Model answer (3 marks).** The confirmation depths are: Bitcoin = 6, Ethereum = 12, TRON = 19. Bitcoin requires 6 because the 10-minute block time and longest-chain rule make 6 blocks sufficient to render a reorg economically prohibitive. Ethereum requires 12 because the shorter slot time (approximately 12 seconds under Proof-of-Stake) requires more slots for equivalent finality assurance. TRON requires 19 because its delegated Proof-of-Stake consensus model has a higher theoretical reorg surface per slot. All depths are sovereign constants and may not be reduced by operator discretion.

---

### A.05 â€” Describe the complete evidence artefact produced by a successful `BitcoinOpReturn` anchor operation.

**Model answer (3 marks).** A successful `BitcoinOpReturn` produces a signed record containing: (1) `bitcoinopreturn_id` (UUIDv4), (2) `corridor_ref` identifying the sovereign corridor, (3) `persona_ref` identifying the operator, (4) `state_code=4` (FINALIZED) after confirmation depth 6 is satisfied, (5) `anchor_tx_id` â€” the on-chain Bitcoin transaction identifier, (6) `op_return_data` â€” the hex-encoded KoreChain cycle root, (7) `confirmation_depth=6`, (8) `recorded_at` and `finalized_at` timestamps. The artefact is retained for seven years and is available for forensic retrieval via the `EvidenceRecoveryKit`.

---

### A.06 â€” Explain how `EthereumAnchorContract` enforces the 3-of-5 `AnchorWallet` multisig requirement.

**Model answer (3 marks).** The `EthereumAnchorContract` is a smart contract deployed to Ethereum that accepts anchor root submissions only when accompanied by valid signatures from at least 3 of the 5 `AnchorWallet` keyholders. The contract verifies ECDSA signatures on-chain before emitting the `RootAnchored` event. A submission with fewer than 3 valid signatures is rejected at the contract level â€” not at the adapter level â€” ensuring the multisig requirement is enforced by immutable code rather than administrator policy. The contract address and deployment transaction are part of the sovereign constants record.

---

### A.07 â€” What `state_code` sequence does a `TronAnchorTx` traverse from submission to sovereign finality, and what triggers each transition?

**Model answer (3 marks).** A `TronAnchorTx` traverses: `PENDING=1` (upon gateway acceptance and LICK signature verification), `ACCEPTED=2` (upon adapter queue acknowledgement), `CONFIRMED=3` (upon the first on-chain TRON confirmation), `FINALIZED=4` (upon reaching confirmation depth 19). A failure at any stage produces `REJECTED=0` or `STUCK=5`. `FROZEN=12` is applied if the persona is under active Sentinel sanction. Each transition is logged with a timestamp and anchor reference, retained for seven years.

---

### A.08 â€” Which regulatory anchor governs `AnchorWallet` key custody and what does it require operationally?

**Model answer (3 marks).** `AnchorWallet` key custody is governed by FATF Recommendation 15 (New Technologies), which requires that multi-signature wallet governance is documented, key rotation is auditable, and key compromise procedures are rehearsed and recorded. Operationally, the 3-of-5 custody arrangement must have a documented key-holder register, a rotation schedule, and a revocation procedure, all retained for seven years. Any change to the key-holder set must be witnessed by a Sovereign Auditor and anchored on KoreChain as a governance event.

---

### A.09 â€” Describe the `EvidenceRecoveryKit` and the two conditions under which it must be activated.

**Model answer (3 marks).** The `EvidenceRecoveryKit` is a sovereign runbook and software toolset for reconstructing anchor evidence from raw external chain data when the primary evidence store is unavailable or suspected corrupt. It must be activated under two conditions: (1) when the `ForensicLedger` reports a gap in the anchor record that cannot be resolved within the primary SLO; (2) when a Sovereign Auditor or regulator issues a formal evidence demand and the standard retrieval path returns incomplete records. Activation is itself an evidence event, logged in the `ForensicLedger` and retained for seven years.

---

### A.10 â€” State the `AnchorRateLimit` sovereign purpose and explain what happens when the limit is breached.

**Model answer (3 marks).** The `AnchorRateLimit` defines the maximum number of anchor submissions accepted per corridor per KoreChain cycle (15 minutes). When the rate limit is breached, the gateway returns `state_code=0` (REJECTED) with reason code `RATE_LIMIT_EXCEEDED` and does not forward the submission to the adapter. The operator is notified via Sentinel event. Repeated breaches within a 24-hour window trigger a `CASE_OPEN` on the operator persona. The rate limit exists to prevent fee exhaustion attacks against the sovereign budget envelope defined in the `SovereignBudgetBook`.

---

### A.11 â€” Define `ExternalChainObserver` and explain its co-signing duty in the confirmation process.

**Model answer (3 marks).** The `ExternalChainObserver` is an independent sovereign node that monitors external chain state independently of the primary adapter. Its co-signing duty is to confirm that the anchor transaction has reached the required confirmation depth before the internal record advances to `CONFIRMED=3`. The observer's signature is recorded in the `ForensicLedger` alongside the adapter's confirmation signature. A discrepancy between the adapter's reported depth and the observer's reported depth triggers an automatic `CASE_OPEN` and halts the confirmation state transition until resolved by a Sovereign Auditor.

---

### A.12 â€” What sovereign duty does the `ForensicLedger` carry, and what entries must it contain for a complete Bitcoin anchor lifecycle?

**Model answer (3 marks).** The `ForensicLedger` is the immutable operational diary of all anchor events within a sovereign corridor. For a complete Bitcoin anchor lifecycle it must contain: (1) the submission event with `state_code=1` and LICK signature; (2) the adapter acceptance event with `state_code=2`; (3) the first confirmation event with block height; (4) each subsequent confirmation event up to depth 6; (5) the finality event with `state_code=4`, `finalized_at`, and the `ExternalChainObserver` co-signature; (6) the KoreChain cycle anchor confirming the ledger entry. Any missing entry constitutes a forensic gap requiring written remediation to the Board of Examiners.

---

### A.13 â€” What criteria does the `ChainSelectionMatrix` use to select among Bitcoin, Ethereum, and TRON for a given anchor operation?

**Model answer (3 marks).** The `ChainSelectionMatrix` applies the following criteria in precedence order: (1) Regulatory jurisdiction â€” if the corridor is subject to a specific jurisdiction's chain preference, that preference governs; (2) Fee ceiling compliance â€” the expected fee must be below the 200 gwei sovereign ceiling or its Bitcoin/TRON equivalent; (3) Confirmation depth SLO â€” the selected chain must deliver confirmation to the required depth within the batch SLO of 300 seconds; (4) Observer availability â€” at least one `ExternalChainObserver` must be active for the selected chain. The matrix result is logged in the `ForensicLedger` with selection rationale retained for seven years.

---

### A.14 â€” What does the `SovereignBudgetBook` record, and how does it interact with the `FeeMarketOracle`?

**Model answer (3 marks).** The `SovereignBudgetBook` is the sovereign treasury record tracking all anchor costs incurred against each corridor's budget envelope. It records: (1) the corridor identifier, (2) the chain selected, (3) the `FeeMarketOracle` quote at submission time (base_fee x 1.25 + 2 gwei), (4) the actual fee paid on-chain, (5) the variance, (6) cumulative spend against the corridor budget. The `FeeMarketOracle` must query the `SovereignBudgetBook` before committing a fee quote to ensure the proposed spend does not breach the corridor ceiling. If the ceiling would be breached, the operation is suspended and escalated to the Sovereign Treasurer.

---

### A.15 â€” Describe the `CrossChainBridgePosture` and explain when it triggers a suspension of cross-chain operations.

**Model answer (3 marks).** The `CrossChainBridgePosture` is the sovereign risk stance governing the use of cross-chain bridges when a direct anchor path is unavailable. It triggers a suspension under three conditions: (1) the bridge's smart contract has not been audited within the sovereign audit cycle; (2) the bridge's liquidity reserve falls below the sovereign minimum; (3) the bridge is under active regulatory investigation in any jurisdiction covered by the five regulatory anchors. A suspension is logged in the `ForensicLedger`, reported to the Board, and maintained until cleared by a Sovereign Auditor. Bridge use is never the default path and requires explicit Board authorisation.

---

### A.16 â€” Under what conditions does an `ExternalChainObserver` reject a co-signature, and what is the immediate sovereign consequence?

**Model answer (3 marks).** An `ExternalChainObserver` rejects a co-signature when: (1) its independently observed confirmation depth is less than the required sovereign constant (6 for Bitcoin, 12 for Ethereum, 19 for TRON); (2) the transaction hash reported by the adapter does not match the hash retrieved from the observer's own chain node; or (3) the observer's chain node is out of sync and cannot provide a verified state. The immediate sovereign consequence is that the `ForensicLedger` records the rejection with the observer's dissent signature, the internal record is held at `CONFIRMED=3` without advancing to `FINALIZED=4`, and a `CASE_OPEN` is raised on the adapter operator persona until the discrepancy is resolved.

---

### A.17 â€” A `ForensicLedger` audit reveals a 47-minute gap between `state_code=2` (ACCEPTED) and `state_code=3` (CONFIRMED) for an Ethereum anchor. What does sovereign doctrine require?

**Model answer (3 marks).** A 47-minute gap exceeds the batch SLO of 300 seconds (5 minutes) by a factor of approximately nine. Sovereign doctrine requires: (1) immediate escalation to `CASE_ELEVATED` and engagement of a Sovereign Auditor; (2) a forensic reconstruction using the `EvidenceRecoveryKit` to determine whether the anchor transaction was submitted to Ethereum and, if so, its on-chain status; (3) a written explanation to the Board of Examiners within 24 hours; (4) if the transaction is found on-chain at depth 12, a gap-fill entry in the `ForensicLedger` with a corrective action narrative; (5) if no on-chain evidence is found, the anchor is treated as failed and must be resubmitted. All records are retained for seven years.

---

### A.18 â€” The `ChainSelectionMatrix` evaluates all three chains for a corridor anchor. Bitcoin's fee exceeds the ceiling, Ethereum's observer is offline, and TRON cannot meet the confirmation depth SLO. What does sovereign doctrine prescribe?

**Model answer (3 marks).** When no chain satisfies all criteria simultaneously, sovereign doctrine prescribes a hold-and-escalate posture: (1) the anchor submission is placed in `PENDING=1` without progressing; (2) the `SovereignBudgetBook` and the Board of Examiners are notified immediately; (3) the operator may not substitute a bridge path without explicit Board authorisation; (4) the hold is documented in the `ForensicLedger` with a rationale entry; (5) if the hold persists beyond 300 seconds, it escalates to `STUCK=5` and a `CASE_ELEVATED` is opened. The sovereign posture prioritises evidence integrity over operational throughput; no anchor may proceed on a degraded path without sovereign authorisation.

---

### A.19 â€” Describe the `SovereignBudgetBook` escalation procedure when a corridor's cumulative anchor spend reaches 80% of its budget envelope.

**Model answer (3 marks).** When cumulative anchor spend reaches 80%, the `SovereignBudgetBook` emits a warning event to the Sovereign Treasurer and the corridor's designated operator. At 90%, it emits a critical event and the `FeeMarketOracle` begins applying a conservative multiplier (1.0x base_fee) to reduce discretionary spend. At 100%, the corridor is suspended automatically â€” no further anchor submissions are accepted until the Sovereign Treasurer authorises a budget replenishment, which is itself an evidence event logged in the `ForensicLedger`. All threshold events, Treasurer decisions, and replenishment records are retained for seven years.

---

### A.20 â€” Explain the `CrossChainBridgePosture` duty when a corridor's primary Bitcoin anchor path is unavailable for more than 24 hours.

**Model answer (3 marks).** When the primary Bitcoin anchor path is unavailable for more than 24 hours, the `CrossChainBridgePosture` doctrine applies as follows: (1) the operator must submit a formal unavailability report to the Board within the first 4 hours; (2) the Board may, at its sole discretion, authorise a time-limited bridge path to an Ethereum or TRON anchor as a substitute; (3) the authorisation is recorded as a governance event on KoreChain; (4) each bridge-path anchor carries additional `ForensicLedger` entries documenting the authorisation reference; (5) upon restoration of the Bitcoin path, the Board reviews all bridge-path anchors for equivalence and signs off each individually before they are treated as fully sovereign.

---

## 5. Section B â€” Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone. Each answer must cite sovereign constants, regulatory anchors, and doctrinal pillars.

---

### B.01 â€” Bitcoin Re-org and Evidence Conflict (24 marks)

**Scenario.** At 09:14:32 UTC a production operator submits a signed `ExternalAnchorPayload` for a Bitcoin OP_RETURN anchor. The LICK gateway accepts the submission (HMAC-SHA256 verified, RSA-4096 signature valid). The Bitcoin adapter records `state_code=2` (ACCEPTED). At 09:14:38 UTC the `BitcoinOpReturn` transaction is broadcast. At 09:20:11 UTC the transaction reaches confirmation depth 3. At 09:28:44 UTC the adapter reports depth 5 and writes a `ForensicLedger` entry. At 09:29:01 UTC the `ExternalChainObserver` reports a reorg that replaces the block at depth 5, resetting the transaction to depth 4. The `ForensicLedger` already contains the depth-5 entry.

#### B.01.1 (8 marks) â€” Identify the sovereign conflict and state the immediate operator duty.

**Model answer.** The sovereign conflict is between the adapter's `ForensicLedger` entry (depth 5, written at 09:28:44) and the `ExternalChainObserver` dissent (depth 4, reported at 09:29:01). The `ForensicLedger` contains a state no longer consistent with external chain reality. Pillar 4 (Re-org tolerance and confirmation depth discipline) and Pillar 5 (Chain-specific forensics and evidence retrieval) are in tension. The immediate operator duty is: (1) halt any downstream processing that relied on the depth-5 entry; (2) record the observer dissent in the `ForensicLedger` as a corrective entry with timestamp; (3) revert the internal record to `CONFIRMED=3` with depth=4; (4) not advance to `FINALIZED=4` until depth 6 is independently confirmed by both adapter and observer with matching transaction hashes.

#### B.01.2 (8 marks) â€” What evidence artefacts must the operator produce for the Board within 24 hours?

**Model answer.** The operator must produce: (1) the original `ExternalAnchorPayload` record with LICK signature and `state_code=2` timestamp; (2) the `BitcoinOpReturn` broadcast record with transaction hash and broadcast timestamp; (3) the `ForensicLedger` entries from depth-1 through depth-5 including the erroneous depth-5 entry; (4) the `ExternalChainObserver` dissent record with the reorg block header and the observer's dissent signature; (5) the corrective `ForensicLedger` entry reverting to depth=4; (6) the subsequent depth-5 and depth-6 entries, once confirmed, with observer co-signatures on both; (7) the incident narrative signed by the operator and a Sovereign Auditor. All artefacts are retained for seven years.

#### B.01.3 (8 marks) â€” Which three regulatory anchors apply and what does each require?

**Model answer.** The three applicable regulatory anchors are: (1) FATF Recommendation 15 (New Technologies) â€” requires that the re-org event and its resolution are documented with a complete audit trail, demonstrating that the virtual asset service provider maintained operational integrity throughout; (2) EU MiCAR (Markets in Crypto-Assets Regulation) â€” requires that operational resilience events are reported in the manner specified by the regulation, including evidence that the corrective action was proportionate and timely; (3) UK FCA Cryptoasset Financial Promotions Regime â€” requires that any representation of anchor status is accurate and that records corrected after a re-org are flagged as such with both the original and corrected versions retained. Retention period for all artefacts is seven years; matters entering Bond Court adjudication are retained indefinitely.

---

### B.02 â€” Ethereum Fee Ceiling Breach (24 marks)

**Scenario.** At 14:45:00 UTC a batch anchor job for corridor `corridor:production:ea-003` submits 12 `EthereumAnchorContract` transactions. The `FeeMarketOracle` quotes 190 gwei for each. At 14:45:03 UTC the Ethereum base fee spikes due to a competing MEV event. The `FeeMarketOracle` recalculates: `base_fee x 1.25 + 2 gwei` now yields 218 gwei for transaction 7. The `SovereignBudgetBook` shows the corridor at 88% of its budget envelope. The adapter has submitted transactions 1-6 and is about to submit transaction 7.

#### B.02.1 (8 marks) â€” State the sovereign posture and the adapter's required action when the 218 gwei quote is generated.

**Model answer.** The sovereign fee ceiling is 200 gwei. A quote of 218 gwei breaches the ceiling, so the adapter must not submit transaction 7. The required action is: (1) suspend the batch job and transition transactions 7-12 to `PENDING=1`; (2) log the fee-ceiling breach event in the `ForensicLedger` with the `FeeMarketOracle` computation record (base_fee value, multiplier, priority tip, and result); (3) notify the `SovereignBudgetBook` of the suspension; (4) alert the Sovereign Treasurer and the corridor operator via Sentinel; (5) await explicit Sovereign Treasurer authorisation before resuming. Transactions 1-6 that were already submitted at a valid fee are unaffected and continue through their confirmation lifecycle. The suspension itself is an evidence event retained for seven years.

#### B.02.2 (8 marks) â€” The Sovereign Treasurer authorises a one-time fee ceiling waiver to 240 gwei for transactions 7-12. What governance record must exist?

**Model answer.** The governance record must contain: (1) the Treasurer's authorisation statement referencing the corridor identifier, the transaction range (7-12), the approved ceiling (240 gwei), and the time window for which the waiver is valid; (2) the Treasurer's KoreID persona certificate signature over the authorisation; (3) a KoreChain cycle anchor of the authorisation record, immutably timestamping the waiver on KoreChain; (4) a `ForensicLedger` entry linking each of transactions 7-12 to the waiver reference; (5) a `SovereignBudgetBook` entry recording the waiver and the resulting exceedance of the standard 200 gwei ceiling. This governance record must exist before transaction 7 is submitted; it is the artefact the Board of Examiners and any regulator would inspect.

#### B.02.3 (8 marks) â€” Which regulatory anchor specifically governs fee transparency and what must the operator disclose?

**Model answer.** EU MiCAR (Markets in Crypto-Assets Regulation) specifically governs fee transparency for crypto-asset operations. Under MiCAR, the operator must disclose: (1) the fee computation methodology â€” the `FeeMarketOracle` formula (1.25 x base_fee + 2 gwei priority, ceiling 200 gwei standard); (2) any waiver granted and its full authorisation chain; (3) the actual fees paid versus the quoted fees with variance explained; (4) the impact on the corridor's sovereign budget envelope. Additionally, FATF Recommendation 15 requires that the fee waiver decision-making trail is fully auditable and independently verifiable. All disclosure records are retained for seven years and form part of the sovereign compliance package for the corridor.

---

### B.03 â€” TRON Observer Discrepancy Under Network Stress (22 marks)

**Scenario.** A `TronAnchorTx` for corridor `corridor:production:ea-007` is broadcast at 11:00:00 UTC. At 11:01:30 UTC the TRON adapter reports `state_code=3` (CONFIRMED) at depth 10. The `ExternalChainObserver` for TRON reports the transaction at depth 8. The discrepancy is 2 depths. The sovereign confirmation requirement for TRON is depth 19. The `ForensicLedger` contains the adapter's depth-10 entry. The `AnchorRateLimit` for the corridor permits 4 anchors per 15-minute cycle; this is anchor 4 of 4 for the current cycle.

#### B.03.1 (8 marks) â€” Diagnose the discrepancy and state the sovereign resolution path.

**Model answer.** A 2-depth discrepancy at TRON (adapter depth 10 versus observer depth 8) is not immediately critical â€” both are below the required depth of 19 â€” but it indicates that the adapter and the observer are not synchronised to the same chain state. The sovereign resolution path is: (1) the `ForensicLedger` records both reported depths with respective node identifiers and timestamps; (2) the internal state is held at `CONFIRMED=3` using the lower depth (8) as the conservative figure; (3) a reconciliation query is sent to both nodes to determine which is behind; (4) the lagging node is flagged for resync; (5) progression to `FINALIZED=4` requires both adapter and observer to independently confirm depth 19 with matching transaction hashes. If the discrepancy is not resolved within 300 seconds, a `CASE_OPEN` is raised on the adapter operator persona.

#### B.03.2 (8 marks) â€” This is anchor 4 of 4 for the current cycle. The next KoreChain cycle opens in 6 minutes. What are the rate-limit implications?

**Model answer.** The corridor has consumed its full `AnchorRateLimit` allocation (4 of 4) for the current 15-minute KoreChain cycle. No further anchor submissions are permitted until the next cycle opens. The implications are: (1) if the TRON discrepancy is not resolved before the cycle boundary, the resolution evidence â€” the depth-19 co-signatures â€” will be recorded in the next cycle's `ForensicLedger` block; this is permissible provided the resolution entry cross-references the originating submission timestamp; (2) any operator attempt to submit a fifth anchor in the current cycle receives `state_code=0` (REJECTED, reason `RATE_LIMIT_EXCEEDED`); (3) the `SovereignBudgetBook` records the cycle's anchor count for audit; (4) the cross-cycle resolution must document that the originating submission and the finality event belong to the same operational sequence, maintaining audit continuity across the cycle boundary.

#### B.03.3 (6 marks) â€” State the regulatory anchor governing observer independence and explain its requirement.

**Model answer.** FATF Recommendation 15 (New Technologies) governs observer independence. It requires that the confirmation process for virtual asset transactions is not solely dependent on the transacting party's own systems. The `ExternalChainObserver` satisfies this requirement by providing independent node verification. The FATF requirement mandates that the independence of the observer is documented: the observer must be operated by a separate sovereign entity (not the adapter operator), its node configuration must be auditable, and its co-signatures must be cryptographically verifiable against a published key. The observer's operational record, including all discrepancies and their resolution, is retained for seven years as evidence of ongoing FATF compliance.

---

## 6. Section C â€” Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action statement. Artefacts are synthetic and provided for examination purposes only.

---

### C.01 â€” `ExternalAnchorPayload` artefact inspection (10 marks)

**Artefact extract.**

```json
{
  "externalanch_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:external-anchors-a",
  "persona_ref": "persona:kn:prod:external-anchors:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0007",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "lick_signature": "hmac-sha256:d4e5f6a7b8c9...",
  "recorded_at": "2024-01-15T14:22:05.123Z",
  "slo_deadline": "2024-01-15T14:23:35.123Z"
}
```

**Observation context.** The artefact was retrieved from the `ForensicLedger` at `2024-01-15T14:26:00.000Z`.

**C.01.1 (4 marks).** Identify two compliance concerns. Cite the doctrinal basis for each.

**Model answer.** (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` at 14:26:00, which is 3 minutes and 55 seconds after `recorded_at` (14:22:05) â€” this exceeds the 90-second write SLO by approximately 145 seconds and the `slo_deadline` (14:23:35) has passed. This violates Pillar 2 (Anchor transaction lifecycle â€” submit, confirm, prove) and constitutes a sovereign evidence gap. (2) `state_code=2` (ACCEPTED) has been held for nearly 4 minutes without progressing â€” indicating the anchor transaction has either not been broadcast or has not received its first confirmation; either outcome requires immediate investigation and the `ExternalChainObserver` should have flagged this within the SLO window.

**C.01.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

**Model answer.** The corrective action is: (1) immediately query the chain adapter (per the corridor's `ChainSelectionMatrix` selection) to determine whether the anchor transaction was broadcast; (2) if not broadcast, resubmit within 15 minutes and log the gap with a `CASE_OPEN` on the operator persona; (3) if broadcast but unconfirmed, retrieve the transaction hash from the chain node, populate `anchor_tx_id` in the record, and log a gap entry in the `ForensicLedger`; (4) submit a written corrective action narrative to the Board within 24 hours, signed by the operator and a Sovereign Auditor; (5) the gap record, the corrective entry, and the narrative are all retained for seven years alongside the original artefact; (6) if the gap exceeds 15 minutes without resolution, escalate to `CASE_ELEVATED`.

---

### C.02 â€” `TronAnchorTx` artefact inspection (10 marks)

**Artefact extract.**

```json
{
  "tronanchortx_id": "7a3b8c2d-1e4f-5a6b-9c0d-8e7f6a5b4c3d",
  "corridor_ref": "corridor:production:ea-007",
  "persona_ref": "persona:kn:prod:ea:operator-019",
  "state_code": 4,
  "chain": "TRON",
  "anchor_tx_id": "0x9f8e7d6c5b4a3928...",
  "confirmation_depth": 14,
  "required_depth": 19,
  "observer_cosigned": false,
  "lick_signature": "rsa-4096:e1f2g3h4i5j6...",
  "recorded_at": "2024-03-22T08:11:00.000Z",
  "finalized_at": "2024-03-22T08:11:45.000Z"
}
```

**C.02.1 (4 marks).** Identify two compliance concerns. Cite the doctrinal basis for each.

**Model answer.** (1) `state_code=4` (FINALIZED) with `confirmation_depth=14` when `required_depth=19` â€” the record has been marked FINALIZED before reaching the sovereign confirmation depth for TRON. This directly violates Pillar 4 (Re-org tolerance and confirmation depth discipline); a record may not advance to FINALIZED until the sovereign constant (19 for TRON) is satisfied. (2) `observer_cosigned=false` â€” the `ExternalChainObserver` has not co-signed this confirmation. Sovereign doctrine requires the observer's independent co-signature before `FINALIZED=4` is set. A finality record without the observer co-signature is inadmissible as evidence before the Board of Examiners and fails the scrutiny test of Pillar 7.

**C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

**Model answer.** The corrective action is: (1) immediately revert `state_code` to `CONFIRMED=3` â€” a FINALIZED record that does not satisfy sovereign depth and observer requirements must be corrected; (2) log the premature finality entry as an error record in the `ForensicLedger` with the timestamp of detection; (3) instruct the `ExternalChainObserver` to confirm the current depth for the transaction; (4) once both adapter and observer independently confirm depth 19 with matching transaction hashes, issue a corrected `FINALIZED=4` entry with the observer co-signature; (5) submit a written explanation to the Board within 24 hours identifying why the finality trigger fired at depth 14; (6) audit the adapter's finality logic to identify whether this is a systemic defect; (7) retain all records â€” original error, corrective entries, and the explanation â€” for seven years.

---

### C.03 â€” `SovereignBudgetBook` corridor entry inspection (10 marks)

**Artefact extract.**

```json
{
  "budget_entry_id": "c4d5e6f7-a8b9-0c1d-2e3f-4a5b6c7d8e9f",
  "corridor_ref": "corridor:production:ea-012",
  "cycle_ref": "korechain:cycle:2024-04-10T09:00:00Z",
  "anchor_count": 7,
  "rate_limit": 4,
  "total_fee_gwei": 1820,
  "ceiling_gwei_per_anchor": 200,
  "budget_envelope_gwei": 1000,
  "cumulative_spend_gwei": 2650,
  "budget_utilisation_pct": 265,
  "recorded_at": "2024-04-10T09:14:00.000Z"
}
```

**C.03.1 (4 marks).** Identify two compliance concerns. Cite the doctrinal basis for each.

**Model answer.** (1) `anchor_count=7` against `rate_limit=4` â€” the corridor has submitted 7 anchors in a single 15-minute KoreChain cycle when the rate limit is 4. Each of the 3 excess submissions should have been rejected with `state_code=0` (REJECTED, reason `RATE_LIMIT_EXCEEDED`). If processed, the `AnchorRateLimit` sovereign control has failed, violating Pillar 3 (Fee market posture and sovereign budget envelope). (2) `budget_utilisation_pct=265` â€” cumulative spend is 265% of the budget envelope. The `SovereignBudgetBook` should have suspended operations at 100% utilisation and required Sovereign Treasurer authorisation. Processing anchors to 265% without documented authorisation constitutes a material governance breach affecting Pillars 3 and 7.

**C.03.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

**Model answer.** The corrective action is: (1) immediately suspend all further anchor submissions for corridor `corridor:production:ea-012` pending a full audit; (2) retrieve the `ForensicLedger` entries for all 7 anchors in the cycle to determine whether the 3 excess anchors were processed or whether rejection records exist; (3) if processed without rejection, open a `CASE_ELEVATED` on the adapter operator and on the `AnchorRateLimit` subsystem owner; (4) determine whether a Sovereign Treasurer authorisation exists for the budget overrun â€” if it does, verify it is properly anchored on KoreChain; (5) if no authorisation exists, report the budget overrun to the Board and to the applicable regulatory authority under MAS PS-N02 or EU MiCAR depending on jurisdiction; (6) implement a corrective configuration patch for the `AnchorRateLimit` enforcement logic; (7) retain all records for seven years with the corrective action narrative.

---

## 7. Section D â€” Doctrinal Essay (40 marks)

### D.01 â€” The Sovereign Posture of External Anchors (40 marks)

**Essay question.** Compose a structured analytical essay addressing all five of the following components:

1. State and defend each of the seven sovereign pillars for the External Anchors track, explaining why each is necessary rather than merely desirable.
2. Explain how `ExternalAnchorPayload` and `ConfirmationDepth` interact to produce evidence that survives sovereign-auditor scrutiny, citing the specific constants in force.
3. Identify the five regulatory anchors and explain the Kore Nation's compliance posture for each in the context of Bitcoin, Ethereum, and TRON operations.
4. Describe a plausible failure scenario involving two or more of the fifteen governing concepts and analyse how the sovereign posture detects, contains, and documents the failure.
5. Explain what the Bond of Honour requires of a holder of the `KN-A-DLT-EA` credential and how that requirement manifests in day-to-day anchor operations.

**Word limit.** 1,200 words (written examination) or equivalent depth in structured-answer format. Candidates in structured-answer format must address all five components with a minimum of two substantive paragraphs per component.

**Mark scheme.**

| Component | Maximum marks | Pass standard | Distinction standard |
|---|---:|---|---|
| Seven pillars â€” stated and defended with necessity argument | 10 | States all 7; brief defence each | States all 7; argues necessity with operational examples |
| `ExternalAnchorPayload` / `ConfirmationDepth` interaction â€” sovereign constants cited | 8 | Explains interaction; cites at least 2 constants | Cites all relevant constants; links to forensic evidence chain |
| Regulatory anchors â€” all five applied to Bitcoin, Ethereum, TRON | 8 | Names 4 of 5; applies 3 to chains | Names all 5; applies each to at least one chain with specific requirement |
| Failure scenario â€” two or more governing concepts; detect, contain, document | 8 | Plausible scenario; two concepts; describes detection | Complex scenario; 3+ concepts; full detect, contain, document cycle |
| Bond of Honour â€” credential holder duty in daily operations | 6 | States duty; links to evidence | Links to specific operational moments; explains why bond duty is not optional |
| **Total** | **40** | **24** | **32** |

**Distinction signal.** A distinction essay makes a self-consistent argument about why the sovereign posture is necessary â€” not merely good practice â€” cites production-faithful values (depths 6/12/19, fee formula, SLOs 90s/300s), and treats the Bond of Honour as a substantive legal instrument rather than a procedural formality.

**Pass signal.** A pass essay states correct facts, identifies regulatory anchors by name, and demonstrates that the candidate can apply doctrine to a failure scenario rather than merely describing it.

---

## 8. Marking Guidance for Examiners

This section is for examiner use only and is not distributed to candidates.

### 8.1 Section A calibration

Each question carries 3 marks. Award as follows:

| Marks | Criteria |
|---:|---|
| 3 | Accurate; names the correct subsystem or constant; explains the sovereign consequence; no material errors |
| 2 | Substantially correct; omits one key fact (e.g., does not name the SLO, or cites the wrong regulatory anchor) |
| 1 | Identifies the relevant concept; vague, incorrect values, or confuses two concepts |
| 0 | Incorrect, blank, or demonstrates fundamental misunderstanding |

### 8.2 Section B calibration

Each 8-mark sub-question awards in 2-mark increments:

| Marks | Criteria |
|---:|---|
| 8 | All required elements present, correctly ordered, sovereign constants cited |
| 6 | Three of four required elements; one constant missing or minor error |
| 4 | Two of four elements; or correct elements but materially wrong on sovereign constants |
| 2 | One element only; or identifies the scenario type but cannot analyse it |
| 0 | Off-topic or blank |

For B.03.3 (6 marks), apply the same standard pro-rated to 3 elements at 2 marks each.

### 8.3 Section C calibration

Each C.x.1 (4 marks): Award 2 marks per correctly identified concern with doctrinal citation. Award 1 mark if the concern is identified but the citation is absent or wrong.

Each C.x.2 (6 marks): Award marks for up to 6 distinct corrective action steps. Each step that is correct, actionable, and cites sovereign doctrine earns 1 mark.

### 8.4 Section D calibration

Use the five-component mark scheme in section 7. For borderline cases, apply the pass and distinction signal descriptors. Do not award half-marks in Section D; use whole marks only. The Section D examiner must hold Faculty Principal rank or above.

### 8.5 Section B gate

Before computing the aggregate total, verify that the candidate's Section B aggregate is 35 or above. If it is below 35, the candidate does not pass regardless of the aggregate total. Mark the script accordingly and note the gate failure in the feedback document.

---

## 9. Candidate Feedback Framework

Candidates receive written feedback within five working days of the mock sitting. Feedback addresses four dimensions:

1. **Conceptual accuracy** â€” whether the candidate's factual statements about sovereign constants, enums, and regulatory anchors are correct.
2. **Evidence discipline** â€” whether the candidate demonstrates that evidence must be specific, retained, and linked to the anchor lifecycle at each stage.
3. **Regulatory anchoring** â€” whether the candidate correctly identifies which regulatory anchor applies in each scenario and what it specifically requires.
4. **Examination prose standard** â€” whether the candidate writes with the clarity and precision expected of a sovereign institutional examination; whether answers are structured and claims are supported.

Candidates who pass the mock with distinction are considered on track for distinction in the live sitting and receive a commendation note. Candidates who pass but do not reach distinction receive targeted guidance on the dimension where marks were lost. Candidates who do not pass are directed to specific sections of the 02-handbook for remediation and must complete an additional supervised lab exercise before the live sitting.

---

## 10. Bond of Honour Acknowledgement

By sitting this mock examination, the candidate acknowledges that all answers are their own work, produced under invigilated conditions, without reference to prohibited materials, and under Bond of Honour. Any infraction discovered after the fact is treated as a live Bond of Honour breach and is escalated to the Board of Examiners for adjudication, which may result in credential revocation.

*Signed by the candidate at the commencement of the sitting on the Academy-issued attendance sheet.*

---

## 11. Appendix A â€” Sovereign Constants Quick Reference

The following constants are in force at the date of this examination. These values are not distributed to candidates during the sitting; they are reproduced here for examiner calibration and post-sitting feedback.

| Constant | Value |
|---|---|
| KoreChain cycle | 15 minutes |
| LICK algorithm | HMAC-SHA256 / RSA-4096 |
| Write SLO | 90 seconds |
| Batch SLO | 300 seconds |
| Retention period | 7 years |
| Bitcoin confirmation depth | 6 |
| Ethereum confirmation depth | 12 |
| TRON confirmation depth | 19 |
| AnchorWallet custody | 3-of-5 multisig |
| FeeMarketOracle formula | 1.25 x base_fee + 2 gwei priority |
| Fee ceiling | 200 gwei |
| TransactionState REJECTED | 0 |
| TransactionState PENDING | 1 |
| TransactionState ACCEPTED | 2 |
| TransactionState CONFIRMED | 3 |
| TransactionState FINALIZED | 4 |
| TransactionState STUCK | 5 |
| TransactionState FROZEN | 12 |
| Bitcoin APO VISIBLE | 100 |
| Bitcoin APO DEPENDABLE | 200 |
| Bitcoin APO AVAILABLE | 300 |
| Bitcoin APO SPENDABLE | 400 |

---

## 12. Appendix B â€” Regulatory Anchor Summary

| Anchor | Jurisdiction | Key requirement in External Anchors context |
|---|---|---|
| FATF Recommendation 15 (New Technologies) | Global | Audit trail for all anchor operations; observer independence; key custody documentation |
| EU MiCAR (Markets in Crypto-Assets Regulation) | European Union | Fee transparency; operational resilience reporting; disclosure of fee waivers |
| UK FCA Cryptoasset Financial Promotions Regime | United Kingdom | Accuracy of status representations; dual retention of original and corrected records |
| MAS PS-N02 (Singapore) DPT guidelines | Singapore | Budget overrun reporting; governance of treasury operations |
| US FinCEN 31 CFR Part 1010 | United States | AML record-keeping; complete anchor lifecycle documentation for reportable transactions |

---

## 13. Appendix C â€” Fifteen Governing Concepts Reference

| Concept | Definition |
|---|---|
| ExternalAnchorPayload | Chain-specific payload embedding a KoreChain cycle root |
| ConfirmationDepth | Sovereign-specified minimum block confirmations per chain |
| FeeMarketOracle | Sovereign oracle computing chain fee with ceiling enforcement |
| ReorgWindow | Maximum tolerance for external chain reorganisation |
| BitcoinOpReturn | OP_RETURN-based Bitcoin anchor mechanism |
| EthereumAnchorContract | Smart contract holding committed roots with governance |
| TronAnchorTx | TRON network anchor transaction |
| AnchorWallet | 3-of-5 multisig sovereign custody wallet |
| EvidenceRecoveryKit | Runbook for reconstructing anchor evidence from raw chain data |
| AnchorRateLimit | Maximum anchor submissions per corridor per KoreChain cycle |
| ExternalChainObserver | Independent sovereign node co-signing confirmations |
| ForensicLedger | Immutable operational diary of all anchor events |
| ChainSelectionMatrix | Criteria-based selector among Bitcoin, Ethereum, and TRON |
| SovereignBudgetBook | Treasury record tracking anchor costs against corridor envelopes |
| CrossChainBridgePosture | Risk stance governing bridge use when direct anchor paths are unavailable |

---

## 14. Appendix D â€” TransactionState Reference

The following state machine governs all anchor transaction records across all three external chains.

| state_code | Name | Description | Next valid states |
|---:|---|---|---|
| 0 | REJECTED | Gateway rejected submission | Terminal |
| 1 | PENDING | Accepted by gateway; awaiting adapter | 2, 0, 5 |
| 2 | ACCEPTED | Adapter has queued the transaction | 3, 0, 5 |
| 3 | CONFIRMED | First on-chain confirmation received | 4, 5 |
| 4 | FINALIZED | Required confirmation depth reached; observer co-signed | Terminal |
| 5 | STUCK | Confirmation timeout; escalation required | 3, 0 |
| 12 | FROZEN | Persona under active Sentinel sanction | 0 |

Examiners should award no credit to a candidate who states that FINALIZED is reachable from REJECTED, or that FROZEN is a normal operational state rather than a sanctions state.

---

*End of mock examination and marking guidance.*

*Document reference: KN-CM-DLT-EA-A-001 / 04-mock-exam.md*
*Credential: KN-A-DLT-EA â€” External Anchors â€” Associate*
*Issued under Bond of Honour. Reproduction without authorisation is a Bond of Honour breach.*

---

## 15. Appendix E -- Section A Worked Examples (Examiner Calibration)

This appendix provides calibration examples for Section A marking. Examiners use these to ensure consistent application of the 3/2/1/0 scale across the examination cohort.

### E.1 â€” Calibration example for A.02 (ConfirmationDepth failure)

**Candidate response (3 marks awarded).** When a Bitcoin anchor fails to reach depth 6 within the ReorgWindow, the system transitions the record to STUCK (state_code=5). A Sentinel CASE_OPEN is opened on the operator persona. The operator halts downstream work, attempts re-confirmation, and if depth 6 is not reached after three attempts escalates to CASE_ELEVATED with Sovereign Auditor engagement. All re-attempt records are retained for seven years.

**Examiner note.** Full marks: correct state code, correct sentinel action, correct escalation path, retention cited. All four elements present.

**Candidate response (2 marks awarded).** When Bitcoin confirmation fails, the record becomes stuck and Sentinel opens a case. The operator must try to re-confirm and escalate if it does not work.

**Examiner note.** Two marks: correct concept, Sentinel action named, but state_code not cited, escalation threshold not specified (three attempts), retention not mentioned.

**Candidate response (1 mark awarded).** If Bitcoin does not confirm in time, the operator gets an alert and tries again.

**Examiner note.** One mark: identifies the concept; no enum, no Sentinel detail, no retention, no escalation path.

### E.2 â€” Calibration example for A.16 (ExternalChainObserver rejection)

**Candidate response (3 marks awarded).** The ExternalChainObserver rejects a co-signature when its independently observed depth is below the sovereign constant (6 Bitcoin, 12 Ethereum, 19 TRON), when the transaction hash does not match, or when its node is out of sync. The immediate consequence is a ForensicLedger rejection entry, the record is held at CONFIRMED=3 without advancing to FINALIZED=4, and a CASE_OPEN is raised on the adapter operator persona.

**Examiner note.** Full marks: all three rejection conditions named, correct state behaviour (held at CONFIRMED not FINALIZED), correct Sentinel action, ForensicLedger entry cited.

**Candidate response (2 marks awarded).** The observer rejects when the depth is not enough. The record stays at CONFIRMED and a case is opened.

**Examiner note.** Two marks: correct outcome (held at CONFIRMED), Sentinel action referenced, but only one rejection condition named (depth), no hash mismatch or sync condition, no ForensicLedger entry cited.

**Candidate response (1 mark awarded).** The observer says no if the transaction is not confirmed enough.

**Examiner note.** One mark: identifies the concept; no specifics on depth constants, no sovereign consequence described.

### E.3 â€” Common full-mark patterns for Section A

The following patterns, when present, reliably indicate a 3-mark answer:

1. State code cited by number and name (e.g., `CONFIRMED=3`, not just "confirmed").
2. SLO cited by value (90 seconds write, 300 seconds batch), not merely "within time".
3. Regulatory anchor cited by full name, not just "regulation" or "FATF".
4. Seven-year retention mentioned at least once per answer where evidence is discussed.
5. Sentinel action named (CASE_OPEN or CASE_ELEVATED), not merely "an alert is sent".

Examiners who are uncertain about a borderline 2/3 mark should ask: does the candidate demonstrate that they would know what to do in a production incident, or merely that they have read the concept name?

---

## 16. Appendix F -- Common Misconceptions and Anti-Patterns

This appendix lists misconceptions that recur across cohorts. Examiners should not penalise candidates for absence of these patterns, but should award reduced marks where these errors are present.

### F.1 â€” Confirmation depth misconceptions

**Misconception.** "The confirmation depth for all chains is the same and can be set by the operator."

**Correction.** Confirmation depths are sovereign constants: Bitcoin 6, Ethereum 12, TRON 19. They are not configurable by operator discretion. An operator who claims to have reduced a confirmation depth without sovereign authorisation has committed a sovereign doctrine violation.

**Misconception.** "FINALIZED can be set as soon as the transaction appears on-chain."

**Correction.** FINALIZED (state_code=4) requires both the sovereign confirmation depth AND the ExternalChainObserver co-signature. A record advanced to FINALIZED without both requirements is inadmissible before the Board of Examiners.

### F.2 â€” Fee oracle misconceptions

**Misconception.** "The fee oracle sets the fee to whatever the market charges."

**Correction.** The FeeMarketOracle applies a sovereign formula: 1.25 x base_fee + 2 gwei priority, with a hard ceiling of 200 gwei. Any fee quote above 200 gwei triggers a suspension and requires Sovereign Treasurer authorisation. The oracle does not pass through the raw market fee.

**Misconception.** "The fee ceiling can be waived by the operator."

**Correction.** Only the Sovereign Treasurer may authorise a fee ceiling waiver. The waiver must be recorded as a governance event, anchored on KoreChain, and each transaction executed under the waiver must reference the waiver in the ForensicLedger. An operator-level waiver is a sovereign doctrine violation.

### F.3 -- Evidence and retention misconceptions

**Misconception.** "Corrected records replace the original records."

**Correction.** Corrected records are additive. The original record, the error entry, the corrective entry, and the corrective action narrative are all retained for seven years. The Board of Examiners requires the full history, not just the final state.

**Misconception.** "The seven-year retention period starts from when the record is corrected."

**Correction.** The seven-year retention period starts from the date of the original event, not from the date of correction. A corrected record created in year 3 is retained until year 10 from the original event.

### F.4 -- AnchorRateLimit misconceptions

**Misconception.** "The rate limit resets when the operator submits a new corridor."

**Correction.** The AnchorRateLimit is per-corridor per KoreChain cycle (15 minutes). Each corridor has its own limit. The limit resets at the KoreChain cycle boundary, not on the operator's schedule. A corridor that has exhausted its limit must wait for the next cycle; there is no manual reset.

### F.5 -- Bond of Honour misconceptions

**Misconception.** "The Bond of Honour is only relevant during examinations."

**Correction.** The Bond of Honour is a continuous obligation. A holder of the KN-A-DLT-EA credential is under Bond of Honour at all times while exercising credential-scope authority. Any sovereign evidence gap, unexplained delay, or unauthorised modification of an anchor record is a potential Bond of Honour matter, not merely an operational incident.

---

## 17. Appendix G -- Examination Preparation Self-Assessment

Candidates preparing for the live sitting may use the following self-assessment checklist. Each item maps to a pillar or section of this mock examination.

### G.1 -- Conceptual readiness

| Item | Confident | Needs review |
|---|---|---|
| Can state all 7 sovereign pillars from memory | | |
| Can state all 15 governing concept names and definitions | | |
| Can state confirmation depths for Bitcoin, Ethereum, TRON | | |
| Can state the FeeMarketOracle formula and fee ceiling | | |
| Can state the write SLO and batch SLO values | | |
| Can state all 5 regulatory anchors by full name | | |
| Can state the TransactionState enum values and names | | |
| Can state the AnchorWallet custody model (3-of-5) | | |
| Can state the KoreChain cycle interval | | |
| Can state the retention period | | |

### G.2 -- Applied readiness

| Item | Confident | Needs review |
|---|---|---|
| Can identify a sovereign evidence gap from an artefact | | |
| Can identify a premature FINALIZED record | | |
| Can identify an AnchorRateLimit breach | | |
| Can identify a fee ceiling breach and state the correct action | | |
| Can describe the ExternalChainObserver co-signing process | | |
| Can describe the ForensicLedger gap-fill procedure | | |
| Can describe the EvidenceRecoveryKit activation conditions | | |
| Can apply a regulatory anchor to a specific scenario | | |
| Can draft a corrective action statement under Bond of Honour | | |
| Can describe the Section B gate threshold and its consequence | | |

### G.3 -- Examination technique readiness

| Item | Confident | Needs review |
|---|---|---|
| Can write a 3-6 sentence answer that cites an enum by number and name | | |
| Can structure a scenario answer with doctrinal conflict identification | | |
| Can list evidence artefacts in numbered form | | |
| Can write 1,200 words on a doctrinal topic with five required components | | |
| Can manage time across four sections in three hours | | |

---

## 18. Appendix H -- Section B and C Rubric Cross-Reference

This cross-reference maps each Section B sub-question and Section C question to the doctrinal pillars and sovereign constants it primarily tests.

| Question | Primary pillar | Secondary pillar | Key constants |
|---|---|---|---|
| B.01.1 | Pillar 4 (Re-org tolerance) | Pillar 5 (Forensics) | Bitcoin depth 6, STUCK=5 |
| B.01.2 | Pillar 7 (Evidence scrutiny) | Pillar 2 (Lifecycle) | 7-year retention |
| B.01.3 | Pillar 7 (Evidence scrutiny) | Pillar 5 (Forensics) | FATF Rec 15, EU MiCAR, UK FCA |
| B.02.1 | Pillar 3 (Fee posture) | Pillar 7 (Evidence scrutiny) | 200 gwei ceiling, PENDING=1 |
| B.02.2 | Pillar 3 (Fee posture) | Pillar 7 (Evidence scrutiny) | KoreChain anchor, ForensicLedger |
| B.02.3 | Pillar 3 (Fee posture) | Pillar 5 (Forensics) | EU MiCAR, FATF Rec 15 |
| B.03.1 | Pillar 4 (Re-org tolerance) | Pillar 5 (Forensics) | TRON depth 19, CONFIRMED=3 |
| B.03.2 | Pillar 3 (Fee posture) | Pillar 2 (Lifecycle) | AnchorRateLimit, 15-min cycle |
| B.03.3 | Pillar 5 (Forensics) | Pillar 7 (Evidence scrutiny) | FATF Rec 15, observer independence |
| C.01.1 | Pillar 2 (Lifecycle) | Pillar 7 (Evidence scrutiny) | 90s SLO, null anchor_tx_id |
| C.01.2 | Pillar 2 (Lifecycle) | Pillar 7 (Evidence scrutiny) | CASE_ELEVATED, 7-year retention |
| C.02.1 | Pillar 4 (Re-org tolerance) | Pillar 7 (Evidence scrutiny) | TRON depth 19, observer_cosigned |
| C.02.2 | Pillar 4 (Re-org tolerance) | Pillar 2 (Lifecycle) | CONFIRMED=3, FINALIZED=4 |
| C.03.1 | Pillar 3 (Fee posture) | Pillar 7 (Evidence scrutiny) | AnchorRateLimit, 100% suspension |
| C.03.2 | Pillar 3 (Fee posture) | Pillar 7 (Evidence scrutiny) | CASE_ELEVATED, MAS PS-N02 |

---

## 19. Corrigenda and Document Information

### 19.1 Document information

| Field | Value |
|---|---|
| Document reference | KN-CM-DLT-EA-A-001 / 04-mock-exam.md |
| Credential | KN-A-DLT-EA -- External Anchors -- Associate |
| Version | 1.0 |
| Status | Active |
| Issuing authority | KoreNet Academy Board of Examiners |
| Sovereign constants version | See Appendix A |
| Retention | 7 years from date of first sitting |

### 19.2 Corrigenda

No corrigenda are recorded against this version. Corrections to sovereign constants are issued by the Board of Examiners and take effect from the date of issue. Candidates are notified by their Faculty Principal of any correction that affects a scheduled sitting.

### 19.3 Acknowledgement

This examination was produced under Bond of Honour by credentialled Faculty. The model answers reflect doctrine in force at the time of production. Any Faculty member who identifies a doctrinal error must raise it with the Board of Examiners before the sitting date; no correction may be communicated to candidates informally.

*End of document.*
