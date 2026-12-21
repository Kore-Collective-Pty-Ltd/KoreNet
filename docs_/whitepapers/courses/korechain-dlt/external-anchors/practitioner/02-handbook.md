# KoreChain-DLT — External Anchors — Practitioner (KN-P-DLT-EA) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT External Anchors Practitioner credential (`KN-P-DLT-EA`, reference `KN-CM-DLT-EA-P-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Practitioner tier.

The handbook covers the anchor modules — KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), TRON adapter — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's primary study text throughout the ten-week programme.

The Practitioner tier is the working credential for personnel responsible for day-to-day operational management of the External Anchors infrastructure: conducting routine health checks, maintaining the anchor registry, monitoring external chains, executing first-response incident procedures, verifying SLO compliance, and managing corridor entitlements. The handbook equips the candidate to discharge those obligations with sovereign precision.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack for `KN-P-DLT-EA`.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists. No informal language, abbreviation, or decorative content appears in this document.

## 2. Sovereign Pillars

The following seven pillars govern every operational act in the External Anchors track. No act is sovereign unless it can be traced to at least one of these pillars. The Practitioner is expected to recall all seven pillars without reference and to name them precisely.

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the External Anchors corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement and immutable record-keeping. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge, which regulatory frameworks they satisfy, and what evidence they must produce for any future Board, regulator, or sovereign-auditor inspection.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production. Where the handbook states a procedure, that procedure is sovereign; where the handbook names an escalation path, that path is binding; where the handbook names a retention period, that period is the minimum sovereign floor.

### 3.2 The External Anchors track

The External Anchors track carries the mission statement: *Anchor KoreChain roots to Bitcoin, Ethereum, TRON, and recover evidence.* Its anchor modules are KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), and TRON adapter. Its governing concepts include `ExternalAnchorPayload`, `ConfirmationDepth`, `FeeMarketOracle`, `ReorgWindow`, `BitcoinOpReturn`, `EthereumAnchorContract`, `TronAnchorTx`, `AnchorWallet`, `EvidenceRecoveryKit`, `AnchorRateLimit`, `ExternalChainObserver`, `ForensicLedger`, `ChainSelectionMatrix`, `SovereignBudgetBook`, and `CrossChainBridgePosture`.

The regulatory anchors binding this track are: FATF Rec 15 (New Technologies); EU MiCAR (Markets in Crypto-Assets Regulation); UK FCA Cryptoasset Financial Promotions Regime; MAS PS-N02 (Singapore) DPT guidelines; US FinCEN 31 CFR 1010 (MSB obligations). Each anchor imposes obligations on the Kore Nation and, by extension, on every holder of a credential in this track.

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (associate, practitioner, engineer, architect, sovereign-auditor); the Practitioner tier is the second rung in that ladder. The Practitioner is expected to operate without constant supervision, to recognise failure modes before they become incidents, and to execute first-response procedures correctly.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track. The following failure modes are the primary examination and operational concerns of the Practitioner tier:

- **ExternalAnchorPayload mishandling.** Chain-specific payload embedding a KoreChain root is absent, malformed, or delivered to the wrong chain adapter. The consequence is an evidence gap that survives as a Board finding; downstream settlement may be invalidated.
- **ConfirmationDepth mishandling.** Sovereign confirmation depth per external chain is set below the sovereign floor or applied inconsistently across settlement windows. The consequence is evidence accepted as final that may be reversed by a chain re-organisation.
- **FeeMarketOracle mishandling.** Oracle producing dynamic fee bids per chain returns stale data, is bypassed, or exceeds the sovereign budget envelope. The consequence is anchor transactions stuck in the external chain mempool and missed SLO windows.
- **ReorgWindow mishandling.** Maximum allowed depth for reorganisation tolerance is misconfigured, causing the system to accept confirmations that are subsequently rolled back in a re-organisation event.
- **BitcoinOpReturn mishandling.** OP_RETURN commitment embedding the KoreChain root is truncated, mis-encoded, or written to a dust output rather than an OP_RETURN output. The consequence is irrecoverable evidence loss for that anchor cycle.
- **EthereumAnchorContract mishandling.** Smart contract holding committed roots with governance is invoked without a valid governance quorum or with a root that does not match the KoreChain compaction. The consequence is a contested evidence chain that cannot satisfy a regulator inspection.
- **AnchorWallet balance depletion.** Threshold-custody wallet funding external anchors falls below the sovereign reserve floor, causing anchor transactions to fail submission. The consequence is a cascade of SLO breaches across the affected chain.
- **Evidence anchor lag.** Records written to the local store are not anchored on KoreChain within the 90-second write SLO (or 300-second batch compaction SLO). The consequence is unanchored evidence that is inadmissible in Board proceedings until retroactively reconciled.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below and in the Operational Procedures section.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards. The Practitioner must be familiar with all five anchors and must be able to state, without notes, which anchor applies to a given operation and what evidence that anchor requires.

1. **FATF Rec 15 (New Technologies).** Requires the Kore Nation to apply risk-based controls to new technology deployments. In the External Anchors context, FATF Rec 15 governs the operational posture for any anchor operation that touches a regulated asset class or a persona subject to AML/CFT obligations.
2. **EU MiCAR (Markets in Crypto-Assets Regulation).** Requires comprehensive record-keeping, whitepaper compliance, and operational transparency for crypto-asset service providers operating in the European Union. In the External Anchors context, MiCAR governs anchor operations touching EU-regulated asset classes and requires evidence packs sufficient for National Competent Authority inspection.
3. **UK FCA Cryptoasset Financial Promotions Regime.** Requires that any communication, platform, or operational surface touching UK retail or professional investors satisfies FCA approval requirements. In the External Anchors context, this anchor governs `FeeMarketOracle`, `AnchorWallet`, and `EthereumAnchorContract` operations where the underlying asset has UK regulatory reach.
4. **MAS PS-N02 (Singapore) DPT guidelines.** Requires Digital Payment Token service providers in Singapore to maintain robust operational controls, audit trails, and customer due diligence. In the External Anchors context, MAS PS-N02 governs TRON adapter operations and `ReorgWindow` discipline for Singapore-domiciled counterparties.
5. **US FinCEN 31 CFR 1010 (MSB obligations).** Requires Money Services Businesses in the United States to register, file reports, and maintain records. In the External Anchors context, FinCEN governs `BitcoinOpReturn` operations and evidence retention for US-nexus anchor activity.

### 3.5 The Practitioner operational role

The Practitioner is the first-line sovereign operator of the External Anchors corridor. The role is distinguished from the Associate by operational authority: the Practitioner can act on the production corridor, execute health checks, update the anchor registry, respond to SLO breaches, and make escalation decisions without waiting for engineer-level authorisation, within the limits defined by the corridor entitlement matrix.

The Practitioner is distinguished from the Engineer by scope: the Practitioner does not modify adapter configurations, does not change confirmation depth parameters, does not deploy contract updates, and does not ratify new corridors. These acts belong to the Engineer tier and above. The Practitioner's operational authority is bounded by the corridor entitlement handle `entitlement:external-anchors:practitioner` and by the Bond of Honour, which is continuous and absolute.

The Practitioner role carries the following core operational responsibilities:
1. Daily external anchor health checks across all four chain adapters.
2. Anchor registry maintenance: updating registry state, flagging stale entries, escalating orphaned records.
3. Monitoring of the KoreChain anchor cycle (15-minute interval) for lag or failure.
4. SLO monitoring: 90-second write SLO and 300-second batch compaction SLO.
5. External chain monitoring: mempool surveillance, fee market anomaly detection, re-org event alerting.
6. First-response incident procedures: halting operations, opening Sentinel cases, notifying the Sovereign Auditor.
7. Evidence completeness verification: confirming all records in the settlement window have `anchor_tx_id` populated.
8. Corridor entitlement management for external anchors: confirming, reviewing, and escalating entitlement anomalies.

### 3.6 Evidence doctrine and the 15-minute anchor cycle

All evidence in the External Anchors track is sovereign only when it is anchored on KoreChain. KoreChain runs an anchor cycle with a nominal period of 15 minutes. Within each cycle, the compaction service collects all records whose `anchor_pending=true`, computes a Merkle root, signs the root using LICK (HMAC-SHA256/RSA-4096), and submits an anchor transaction to the KoreChain ledger. Upon confirmation, all records in the batch receive their `anchor_tx_id` and `anchor_pending` is set to `false`.

The evidence SLOs are:
- **Write SLO.** 90 seconds from record creation to `anchor_tx_id` populated for individual write operations.
- **Batch compaction SLO.** 300 seconds from batch submission to all records in the batch confirmed.

A record that exceeds the write SLO is flagged `anchor_pending=true` and enters a monitoring state. The Practitioner's obligation is to detect, log, and escalate SLO breaches. No record with `anchor_pending=true` is admissible as final evidence in a Board or regulator proceeding until the anchor resolves or the gap is documented and waived by a Sovereign Auditor.

The retention floor for all evidence in this track is seven years from the date of creation, aligned with the sovereign retention doctrine. All evidence artefacts — including gap records, corrective action narratives, escalation dossiers, and anchor transaction references — are subject to the same floor.

## 4. Module Deep-Dives

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is the sovereign control surface within the External Anchors track responsible for chain-specific payload embedding a KoreChain root. Its charter is to make `ExternalAnchorPayload` and related corridor evidence attributable, reviewable, and governable within the posture: *External chain adapter topology and custody.*

Every production action on `KoreChain` is LICK-signed (HMAC-SHA256/RSA-4096), timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver. The Practitioner monitors `KoreChain` health as a daily obligation and responds to any anchor lag within the Sentinel case escalation framework.

#### 4.1.2 Subsystems and named components

- **ExternalAnchorPayload service surface.** Chain-specific payload embedding a KoreChain root. This is the primary output of the KoreChain module.
- **ConfirmationDepth service surface.** Sovereign confirmation depth per external chain. Configured per chain adapter; read by the Practitioner during daily health checks.
- **FeeMarketOracle service surface.** Oracle producing dynamic fee bids per chain. Queried by the Bitcoin and Ethereum adapters when building anchor transactions.
- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance. Practitioner monitors the re-org alert stream for threshold breaches.
- **BitcoinOpReturn service surface.** OP_RETURN commitment embedding the KoreChain root. Produced by the Bitcoin adapter; verified by KoreChain on confirmation.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance. Deployed on Ethereum mainnet; verified by KoreChain via the proof service.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance. Produced by the TRON adapter; confirmed via the ForensicLedger.
- **ChainSelectionMatrix service surface.** Matrix governing which chain anchors which asset class. Consulted by the Practitioner when validating new corridor onboarding requests.
- **EvidenceRecoveryKit service surface.** Runbook for reconstructing anchor evidence from raw chain data. Invoked by the Practitioner when a record lacks `anchor_tx_id` and the compaction log does not account for it.

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_id` | UUIDv4 PK | Primary identifier for the KoreChain record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle (LICK-attributed) | 7 years |
| `state_code` | smallint | Canonical state ordinal (see state machine table) | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `chain_target` | varchar(32) | Target external chain for this anchor payload | 7 years |
| `payload_hash` | varchar(128) | HMAC-SHA256 hash of the payload body | 7 years |
| `fee_bid_satoshi` | bigint | Fee bid in chain-native units at submission time | 7 years |
| `confirmation_depth_actual` | smallint | Actual confirmation depth observed at SLO | 7 years |

#### 4.1.4 Sovereign API surfaces

The KoreChain module exposes the following REST endpoints to Practitioner-entitlement callers:

```
GET  /v1/external-anchors/korechain/status
GET  /v1/external-anchors/korechain/evidence/{id}
GET  /v1/external-anchors/korechain/registry
GET  /v1/external-anchors/korechain/anchor-lag
POST /v1/external-anchors/korechain/review
POST /v1/external-anchors/korechain/attest
POST /v1/external-anchors/korechain/anchor
POST /v1/external-anchors/korechain/registry/refresh
```

All endpoints require a valid LICK-signed `Authorization` header (HMAC-SHA256/RSA-4096) and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`. Requests with a valid LICK signature but mismatched corridor scope are refused with HTTP 403 and a Sentinel `CASE_ELEVATED`.

The `GET /v1/external-anchors/korechain/anchor-lag` endpoint is the Practitioner's primary daily health indicator. It returns the age in seconds of the oldest unanchored record across all chain adapters. A value exceeding 90 seconds requires immediate investigation; a value exceeding 300 seconds requires Sentinel escalation.

#### 4.1.5 `ConfirmationDepth` in context

`ConfirmationDepth` represents: *Sovereign confirmation depth per external chain.*

Within `KoreChain`, `ConfirmationDepth` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `ConfirmationDepth` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. State the configured depth for each chain adapter (Bitcoin, Ethereum, TRON) from the registry.
4. Defend the evidence provenance without reference to a colleague or external notes.
5. Identify when a confirmation depth breach has occurred and name the escalation path.

The Practitioner does not change confirmation depth parameters; that authority belongs to the Engineer tier. The Practitioner's obligation is to monitor, detect deviation, and escalate.

#### 4.1.6 `FeeMarketOracle` as governance surface

`FeeMarketOracle` represents: *Oracle producing dynamic fee bids per chain.*

At the Practitioner tier the candidate recognises `FeeMarketOracle` when it appears in a viva scenario and can describe its relationship to the broader External Anchors governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar. Practically, the Practitioner monitors the FeeMarketOracle output stream for stale readings (defined as readings older than 5 minutes for Bitcoin and Ethereum, and older than 2 minutes for TRON) and escalates stale readings to the Engineer on-call before the next anchor cycle deadline.


### 4.2 Bitcoin adapter (Nethereum/NBitcoin variants)

#### 4.2.1 Purpose and charter

`Bitcoin adapter (Nethereum/NBitcoin variants)` is the sovereign control surface within the External Anchors track responsible for sovereign confirmation depth per external chain, specifically for the Bitcoin ledger. Its charter is to make `ConfirmationDepth` and related corridor evidence attributable, reviewable, and governable within the posture: *Anchor transaction lifecycle — submit, confirm, prove.*

The adapter uses the NBitcoin library for transaction construction and the Nethereum transport layer for node communication. Every anchor transaction submitted by this adapter is an OP_RETURN transaction — a standard Bitcoin transaction with an OP_RETURN output carrying the KoreChain Merkle root — and a dust output for fee-market signalling. The adapter monitors the Bitcoin mempool for its pending transactions and reports confirmation depth against the sovereign floor.

Every production action on `Bitcoin adapter (Nethereum/NBitcoin variants)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

- **ConfirmationDepth service surface.** Sovereign confirmation depth per external chain. For Bitcoin, the sovereign floor is defined in the ChainSelectionMatrix; the Practitioner monitors daily.
- **BitcoinOpReturn service surface.** OP_RETURN commitment embedding the KoreChain root. The primary output of the Bitcoin adapter.
- **FeeMarketOracle service surface.** Oracle producing dynamic fee bids per chain. Used by the adapter to select the fee rate for each OP_RETURN transaction.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance. Referenced for cross-chain root comparison during audit.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance. Referenced for cross-chain audit purposes.
- **AnchorWallet service surface.** Threshold-custody wallet funding external anchors. Holds the BTC reserve used to fund OP_RETURN transactions.
- **AnchorRateLimit service surface.** Sovereign-budget rate limit on anchor transactions. Enforced by the adapter to prevent overspending the `SovereignBudgetBook` allocation.
- **SovereignBudgetBook service surface.** Sovereign treasury book tracking anchor costs. Updated on every confirmed OP_RETURN transaction.
- **EvidenceRecoveryKit service surface.** Runbook for reconstructing anchor evidence from raw chain data. Invoked when a Bitcoin OP_RETURN transaction must be verified against the raw blockchain.

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `bitcoin_adapte_id` | UUIDv4 PK | Primary identifier for the Bitcoin adapter record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `btc_txid` | varchar(64) | Bitcoin transaction ID of the OP_RETURN transaction | 7 years |
| `btc_block_height` | bigint | Block height at which the transaction was confirmed | 7 years |
| `btc_confirmations` | smallint | Number of Bitcoin confirmations at last check | 7 years |
| `opreturn_payload` | varchar(256) | Hex-encoded OP_RETURN payload (KoreChain root) | 7 years |
| `fee_satoshi` | bigint | Fee paid in satoshi | 7 years |
| `rate_limit_applied` | boolean | True if AnchorRateLimit throttled this submission | 7 years |

#### 4.2.4 Sovereign API surfaces

```
GET  /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/status
GET  /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/{id}
GET  /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/mempool
GET  /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/wallet/balance
POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/review
POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/attest
POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/anchor
POST /v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/recover
```

The `GET .../mempool` endpoint returns the adapter's current pending transaction set and each transaction's mempool age, effective fee rate, and estimated confirmation time. The Practitioner checks this endpoint when a Bitcoin anchor SLO is approaching breach to assess whether fee bumping (RBF) is warranted and escalate accordingly.

The `GET .../wallet/balance` endpoint returns the `AnchorWallet` balance in satoshi for the Bitcoin adapter. The Practitioner monitors this balance against the sovereign reserve floor. When the balance falls below the floor, the Practitioner raises a `CASE_OPEN` with the treasury team and does not submit additional anchor transactions until the balance is restored.

#### 4.2.5 `EthereumAnchorContract` in context

`EthereumAnchorContract` represents: *Smart contract holding committed roots with governance.*

Within `Bitcoin adapter (Nethereum/NBitcoin variants)`, `EthereumAnchorContract` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection by providing a cross-chain reference point. When a Bitcoin OP_RETURN anchor is disputed, the corresponding Ethereum contract commitment serves as an independent corroborating record. At the Practitioner tier, candidates must be able to locate an `EthereumAnchorContract` record in the sovereign audit trail within three minutes of a panel request, explain which doctrinal pillar the record satisfies, and defend the evidence provenance without reference to a colleague.

#### 4.2.6 `AnchorRateLimit` as governance surface

`AnchorRateLimit` represents: *Sovereign-budget rate limit on anchor transactions.*

At the Practitioner tier the candidate recognises `AnchorRateLimit` when it appears in a viva scenario and can describe its relationship to the broader External Anchors governance surface. Practically, the Practitioner monitors the rate limit counter via the status endpoint and escalates to the Engineer on-call if the rate limit is within 20% of the daily ceiling before the end of the UTC day's settlement window.


### 4.3 Ethereum adapter (Nethereum)

#### 4.3.1 Purpose and charter

`Ethereum adapter (Nethereum)` is the sovereign control surface within the External Anchors track responsible for oracle-driven fee bids and Ethereum smart contract commitments. Its charter is to make `FeeMarketOracle` and related corridor evidence attributable, reviewable, and governable within the posture: *Fee market posture and sovereign budget envelope.*

The adapter uses the Nethereum library for all Ethereum interactions: transaction construction, ABI encoding, gas estimation, and receipt collection. Anchor commitments are submitted to the `EthereumAnchorContract` deployed on Ethereum mainnet. The adapter queries the `FeeMarketOracle` to determine the EIP-1559 `maxFeePerGas` and `maxPriorityFeePerGas` values for each submission, subject to the sovereign budget ceiling in the `SovereignBudgetBook`.

Every production action on `Ethereum adapter (Nethereum)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions).

#### 4.3.2 Subsystems and named components

- **FeeMarketOracle service surface.** Oracle producing dynamic fee bids per chain. Queries the Ethereum gas price market and returns EIP-1559 fee parameters.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance. The on-chain target for Ethereum anchor submissions.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance. Cross-referenced from the Ethereum adapter for multi-chain atomicity checks.
- **ExternalChainObserver service surface.** Independent external observer co-signing confirmations. Provides a second attestation on Ethereum anchor confirmations.
- **AnchorWallet service surface.** Threshold-custody wallet funding external anchors. Holds the ETH reserve used to fund anchor contract transactions.
- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance. Applied to Ethereum confirmations given the chain's historical re-organisation depth profile.
- **EvidenceRecoveryKit service surface.** Runbook for reconstructing anchor evidence from raw chain data. Invoked when an Ethereum receipt must be re-derived from the raw blockchain.
- **CrossChainBridgePosture service surface.** Posture document describing bridge relationships with each chain. Consulted when Ethereum anchor evidence must be reconciled with Bitcoin or TRON anchors.

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `ethereum_adapt_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `eth_txhash` | varchar(66) | Ethereum transaction hash | 7 years |
| `eth_block_number` | bigint | Block number at confirmation | 7 years |
| `eth_confirmations` | smallint | Ethereum confirmations at last check | 7 years |
| `contract_address` | varchar(42) | EthereumAnchorContract address | 7 years |
| `max_fee_per_gas_gwei` | numeric(20,9) | EIP-1559 maxFeePerGas at submission | 7 years |
| `max_priority_fee_gwei` | numeric(20,9) | EIP-1559 maxPriorityFeePerGas at submission | 7 years |
| `gas_used` | bigint | Gas consumed by the anchor transaction | 7 years |
| `observer_cosign` | boolean | True if ExternalChainObserver co-signature obtained | 7 years |

#### 4.3.4 Sovereign API surfaces

```
GET  /v1/external-anchors/ethereum_adapter_nethereum/status
GET  /v1/external-anchors/ethereum_adapter_nethereum/evidence/{id}
GET  /v1/external-anchors/ethereum_adapter_nethereum/fee-oracle/current
GET  /v1/external-anchors/ethereum_adapter_nethereum/contract/roots
POST /v1/external-anchors/ethereum_adapter_nethereum/review
POST /v1/external-anchors/ethereum_adapter_nethereum/attest
POST /v1/external-anchors/ethereum_adapter_nethereum/anchor
POST /v1/external-anchors/ethereum_adapter_nethereum/recover
```

The `GET .../fee-oracle/current` endpoint returns the current `FeeMarketOracle` reading for the Ethereum network, including the `baseFeePerGas`, the recommended `maxFeePerGas`, the recommended `maxPriorityFeePerGas`, the oracle reading timestamp, and the oracle staleness indicator. The Practitioner uses this endpoint during daily health checks and during SLO breach response to assess whether an anchor transaction is delayed due to fee market conditions.

The `GET .../contract/roots` endpoint returns the last ten roots committed to the `EthereumAnchorContract` with their block numbers, confirmation depths, and KoreChain anchor references. The Practitioner uses this endpoint to verify that the Ethereum contract state matches the KoreChain compaction records.

#### 4.3.5 `TronAnchorTx` in context

`TronAnchorTx` represents: *TRON transaction carrying anchor payload with governance.*

Within `Ethereum adapter (Nethereum)`, `TronAnchorTx` makes the track's evidence and control surfaces reviewable during multi-chain atomicity inspections. At the Practitioner tier, candidates must be able to locate a `TronAnchorTx` record in the sovereign audit trail within three minutes of a panel request, explain which doctrinal pillar the record satisfies, and defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `ExternalChainObserver` as governance surface

`ExternalChainObserver` represents: *Independent external observer co-signing confirmations.*

At the Practitioner tier the candidate recognises `ExternalChainObserver` when it appears in a viva scenario and can describe its role as an independent attestation layer for Ethereum anchor confirmations. The Practitioner monitors the `observer_cosign` field on Ethereum adapter records and escalates any record where the co-signature is absent after the `ConfirmationDepth` threshold is met.


### 4.4 TRON adapter

#### 4.4.1 Purpose and charter

`TRON adapter` is the sovereign control surface within the External Anchors track responsible for maximum allowed depth for reorganisation tolerance on the TRON network. Its charter is to make `ReorgWindow` and related corridor evidence attributable, reviewable, and governable within the posture: *Re-org tolerance and confirmation depth discipline.*

The TRON network uses a Delegated Proof of Stake consensus model that produces faster blocks than Bitcoin or Ethereum but has historically experienced deeper re-organisations under adversarial conditions. The sovereign `ReorgWindow` configuration for TRON is accordingly more conservative than the network's typical finalisation depth, providing a safety margin for the settlement window.

Every production action on `TRON adapter` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions).

#### 4.4.2 Subsystems and named components

- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance. The primary governance parameter for TRON confirmations.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance. The on-chain output of the TRON adapter.
- **AnchorWallet service surface.** Threshold-custody wallet funding external anchors. Holds the TRX reserve used to fund anchor transactions and energy for smart contract operations.
- **ForensicLedger service surface.** Ledger indexing external anchor transactions per root. Maintained by the TRON adapter and used by the EvidenceRecoveryKit.
- **EvidenceRecoveryKit service surface.** Runbook for reconstructing anchor evidence from raw chain data. Invoked when a TRON anchor transaction must be recovered from the blockchain.
- **AnchorRateLimit service surface.** Sovereign-budget rate limit on anchor transactions. Applied by the TRON adapter to enforce the `SovereignBudgetBook` TRX allocation.
- **BitcoinOpReturn service surface.** OP_RETURN commitment embedding the KoreChain root. Cross-referenced by the TRON adapter for multi-chain atomicity checks.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance. Cross-referenced for tri-chain consistency checks during Board inspection.

#### 4.4.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `tron_adapter_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `tron_txid` | varchar(64) | TRON transaction ID | 7 years |
| `tron_block_number` | bigint | Block number at confirmation | 7 years |
| `tron_confirmations` | smallint | TRON confirmations at last check | 7 years |
| `reorg_window_config` | smallint | Configured ReorgWindow depth at time of submission | 7 years |
| `energy_consumed` | bigint | TRX energy consumed | 7 years |
| `forensic_ledger_ref` | varchar(128) | ForensicLedger entry reference | 7 years |

#### 4.4.4 Sovereign API surfaces

```
GET  /v1/external-anchors/tron_adapter/status
GET  /v1/external-anchors/tron_adapter/evidence/{id}
GET  /v1/external-anchors/tron_adapter/forensic-ledger/{root}
GET  /v1/external-anchors/tron_adapter/wallet/balance
POST /v1/external-anchors/tron_adapter/review
POST /v1/external-anchors/tron_adapter/attest
POST /v1/external-anchors/tron_adapter/anchor
POST /v1/external-anchors/tron_adapter/recover
```

The `GET .../forensic-ledger/{root}` endpoint returns all TRON anchor transactions associated with a given KoreChain Merkle root, ordered by block number. The Practitioner uses this endpoint during evidence completeness verification and when assembling a regulator response package.

The `GET .../wallet/balance` endpoint returns the `AnchorWallet` TRX balance and the staked energy available for contract operations. The Practitioner monitors the TRX balance daily and raises a `CASE_OPEN` with the treasury team if the balance falls below the sovereign reserve floor.

#### 4.4.5 `AnchorWallet` in context

`AnchorWallet` represents: *Threshold-custody wallet funding external anchors.*

Within `TRON adapter`, `AnchorWallet` makes the track's evidence and control surfaces financially governed. The wallet is a threshold-custody instrument: no single key holder can unilaterally sign a transaction; a quorum of key holders (3-of-5 by default) must co-sign. At the Practitioner tier, candidates must be able to locate the `AnchorWallet` balance record in the sovereign audit trail, explain the threshold-custody model, identify the consequences of a below-floor balance, and state the escalation path without consulting external notes.

#### 4.4.6 `EvidenceRecoveryKit` as governance surface

`EvidenceRecoveryKit` represents: *Runbook for reconstructing anchor evidence from raw chain data.*

At the Practitioner tier the candidate recognises `EvidenceRecoveryKit` when it appears in a viva scenario and can describe the circumstances under which it is invoked: specifically, when a record in the local store lacks `anchor_tx_id` and the compaction log does not provide it, requiring the Practitioner to reconstruct the anchor reference from the raw TRON, Bitcoin, or Ethereum blockchain data. The Practitioner must know the high-level steps of the recovery runbook and must know that the recovered evidence requires Sovereign Auditor sign-off before it is admissible in Board proceedings.


## 5. Concept Dictionary

### 5.1 `ExternalAnchorPayload`

**Definition.** Chain-specific payload embedding a KoreChain root.

**Doctrinal anchor.** `ExternalAnchorPayload` satisfies the pillar *'External chain adapter topology and custody.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `ExternalAnchorPayload` is the unit of data that travels from the KoreChain compaction service to each external chain adapter. It contains the Merkle root of the compaction batch, a timestamp, a corridor reference, and a LICK signature. If the payload is malformed, the adapter rejects it; if it is absent, the anchor cycle is skipped for that batch and the affected records remain `anchor_pending=true` until the next compaction cycle.

**Assessment signal.** In a viva, a panel member may present a scenario where `ExternalAnchorPayload` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure (re-submit via the compaction recovery endpoint), and cites the applicable regulatory anchor (FATF Rec 15 (New Technologies)).

**Common misreading.** Candidates sometimes equate `ExternalAnchorPayload` with `ConfirmationDepth` because both appear in `KoreChain`. They are distinct: `ExternalAnchorPayload` is chain-specific payload embedding a KoreChain root, while `ConfirmationDepth` is sovereign confirmation depth per external chain.


### 5.2 `ConfirmationDepth`

**Definition.** Sovereign confirmation depth per external chain.

**Doctrinal anchor.** `ConfirmationDepth` satisfies the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `Bitcoin adapter (Nethereum/NBitcoin variants)`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The confirmation depth is the minimum number of blocks that must follow the anchor transaction's block before the Kore Nation treats the anchor as final. For Bitcoin the sovereign floor is higher than the network norm to guard against mining pool concentrations. For Ethereum the floor accounts for the network's historical re-organisation profile. For TRON the floor is higher still. The Practitioner does not change these parameters; the Practitioner monitors that they are met and escalates when they are not.

**Assessment signal.** In a viva, a panel member may present a scenario where `ConfirmationDepth` is not met within the settlement window. The candidate describes the hold-open procedure: the record remains `anchor_pending=true`; no downstream settlement is released; the Practitioner opens a `CASE_OPEN` if the depth is not met within 30 minutes of the theoretical SLO and escalates to `CASE_ELEVATED` if not met within 90 minutes.

**Common misreading.** Candidates sometimes equate `ConfirmationDepth` with `FeeMarketOracle` because both appear in `Bitcoin adapter (Nethereum/NBitcoin variants)`. They are distinct: `ConfirmationDepth` is sovereign confirmation depth per external chain, while `FeeMarketOracle` is oracle producing dynamic fee bids per chain.


### 5.3 `FeeMarketOracle`

**Definition.** Oracle producing dynamic fee bids per chain.

**Doctrinal anchor.** `FeeMarketOracle` satisfies the pillar *'Fee market posture and sovereign budget envelope.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `Ethereum adapter (Nethereum)`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `FeeMarketOracle` queries multiple data sources (public fee estimators, on-chain gas oracle contracts, historical percentile data) and returns a recommended fee bid for each chain. The bid is bounded by the sovereign budget ceiling in the `SovereignBudgetBook`. When the oracle returns a stale reading, the adapter falls back to a conservative default bid that is likely to confirm but may be more expensive than market. The Practitioner monitors for stale oracle readings as a daily obligation.

**Assessment signal.** In a viva, a panel member may present a scenario where the `FeeMarketOracle` is returning stale data and anchor transactions are queuing in the mempool. The candidate identifies the staleness threshold, describes the escalation path (Engineer on-call), and explains the sovereign fallback behaviour.

**Common misreading.** Candidates sometimes equate `FeeMarketOracle` with `ReorgWindow` because both appear in `Ethereum adapter (Nethereum)`. They are distinct: `FeeMarketOracle` is oracle producing dynamic fee bids per chain, while `ReorgWindow` is maximum allowed depth for reorganisation tolerance.


### 5.4 `ReorgWindow`

**Definition.** Maximum allowed depth for reorganisation tolerance.

**Doctrinal anchor.** `ReorgWindow` satisfies the pillar *'Re-org tolerance and confirmation depth discipline.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `TRON adapter`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `ReorgWindow` defines the maximum chain re-organisation depth that the Kore Nation is prepared to absorb without treating a previously confirmed anchor as invalidated. When a re-organisation event is detected that exceeds the configured window depth, the affected anchor records are rolled back to `anchor_pending=true` and the compaction service re-submits the anchor. The Practitioner receives a re-org alert from the monitoring system and opens a `CASE_ELEVATED` immediately.

**Assessment signal.** In a viva, a panel member may present a scenario where a re-org event has occurred on the TRON network with a depth of N blocks. The candidate determines whether N exceeds the configured `ReorgWindow`, states the consequence if it does (rollback and re-anchor), and names the regulatory anchor that requires timely rollback (MAS PS-N02 (Singapore) DPT guidelines).

**Common misreading.** Candidates sometimes equate `ReorgWindow` with `BitcoinOpReturn` because both appear in `TRON adapter`. They are distinct: `ReorgWindow` is maximum allowed depth for reorganisation tolerance, while `BitcoinOpReturn` is OP_RETURN commitment embedding the KoreChain root.


### 5.5 `BitcoinOpReturn`

**Definition.** OP_RETURN commitment embedding the KoreChain root.

**Doctrinal anchor.** `BitcoinOpReturn` satisfies the pillar *'Chain-specific forensics and evidence retrieval.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `BitcoinOpReturn` is the on-chain commitment for Bitcoin anchors. An OP_RETURN output in a Bitcoin transaction can carry up to 80 bytes of arbitrary data; the Kore Nation uses this to embed the compressed Merkle root of the KoreChain compaction batch. The output is provably unspendable, ensuring the commitment is permanent once confirmed. The Practitioner uses the `EvidenceRecoveryKit` to reconstruct an anchor from the raw Bitcoin blockchain if the local record is missing or corrupted.

**Assessment signal.** In a viva, a panel member may present a scenario where a `BitcoinOpReturn` record has `anchor_tx_id=null` and the compaction log shows the batch was submitted 48 hours ago. The candidate describes the forensic recovery procedure: query the Bitcoin node for the anchor transaction using the known root hash, verify the OP_RETURN payload, and submit the recovery record to the KoreChain anchor service for post-hoc attribution.

**Common misreading.** Candidates sometimes equate `BitcoinOpReturn` with `EthereumAnchorContract` because both produce on-chain commitments. They are structurally different: `BitcoinOpReturn` is a one-way UTXO output in a Bitcoin transaction, while `EthereumAnchorContract` is a stateful smart contract with governance functions.


### 5.6 `EthereumAnchorContract`

**Definition.** Smart contract holding committed roots with governance.

**Doctrinal anchor.** `EthereumAnchorContract` satisfies the pillar *'Recovery under external network stress.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `Bitcoin adapter (Nethereum/NBitcoin variants)`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `EthereumAnchorContract` is a Solidity smart contract deployed on Ethereum mainnet. It exposes a `commitRoot(bytes32 root, bytes calldata signature)` function gated by a multi-signature governance check. Only authorised signatories (Engineer tier and above) can call the function. The contract emits a `RootCommitted` event on every successful call, which the KoreChain proof service monitors and records. The Practitioner queries the contract state via the adapter API; the Practitioner does not directly interact with the Ethereum node.

**Assessment signal.** In a viva, a panel member may present a scenario where the `EthereumAnchorContract` has not been updated in 40 minutes during a period when the KoreChain compaction service is running normally. The candidate identifies the failure: either the Ethereum adapter is failing to submit transactions (fee market issue or wallet balance issue), or the contract governance check is blocking the transaction. The candidate escalates to the Engineer on-call and opens a `CASE_ELEVATED`.

**Common misreading.** Candidates sometimes equate `EthereumAnchorContract` with `TronAnchorTx` because both produce on-chain commitments on non-Bitcoin chains. They are architecturally distinct: the `EthereumAnchorContract` is a stateful contract with governance; `TronAnchorTx` is a transaction with an embedded payload and no equivalent governance layer.


### 5.7 `TronAnchorTx`

**Definition.** TRON transaction carrying anchor payload with governance.

**Doctrinal anchor.** `TronAnchorTx` satisfies the pillar *'External chain adapter topology and custody.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `Ethereum adapter (Nethereum)`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `TronAnchorTx` is a TRON transaction that carries the KoreChain Merkle root as a memo field, subject to the governance rules of the TRON adapter. The governance consists of a rate limit (`AnchorRateLimit`), a re-org window (`ReorgWindow`), and a wallet balance floor (`AnchorWallet`). The Practitioner monitors the TRON anchor transaction stream via the `ForensicLedger` API and validates that each transaction's memo field matches the expected KoreChain root for the corresponding compaction cycle.

**Assessment signal.** In a viva, a panel member may present a scenario where a `TronAnchorTx` record's `tron_confirmations` field has not incremented for 20 minutes after submission. The candidate diagnoses the likely cause (TRON network congestion, insufficient energy, or re-org), states the escalation path, and describes the evidence to preserve during the incident.

**Common misreading.** Candidates sometimes equate `TronAnchorTx` with `AnchorWallet` because both appear in the TRON adapter. They are distinct: `TronAnchorTx` is the transaction carrying the payload, while `AnchorWallet` is the custody instrument that funds the transaction.


### 5.8 `AnchorWallet`

**Definition.** Threshold-custody wallet funding external anchors.

**Doctrinal anchor.** `AnchorWallet` satisfies the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `TRON adapter`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `AnchorWallet` is a multi-signature threshold-custody wallet shared across all external chain adapters. Each chain has a nominated address derived from the wallet master key family. A quorum of key holders (3-of-5) must co-sign any transaction exceeding the daily spending limit. For routine anchor transactions below the daily limit, the automated signing service can co-sign without human intervention, subject to the `AnchorRateLimit`. The Practitioner monitors wallet balances daily and raises treasury alerts when the balance falls below the sovereign reserve floor.

**Assessment signal.** In a viva, a panel member may present a scenario where the TRON `AnchorWallet` balance has fallen below the sovereign reserve floor at 14:00 UTC on a settlement day. The candidate describes the immediate consequence (new anchor transactions are not submitted), the escalation path (treasury alert to the Engineer on-call and Sovereign Auditor notification), and the temporary mitigation (if available, bridge from another chain wallet's reserve under Board of Reliability quorum).

**Common misreading.** Candidates sometimes equate `AnchorWallet` with `EvidenceRecoveryKit` because both appear in `TRON adapter`. They are distinct: `AnchorWallet` is a custody and funding instrument, while `EvidenceRecoveryKit` is an operational runbook for evidence reconstruction.


### 5.9 `EvidenceRecoveryKit`

**Definition.** Runbook for reconstructing anchor evidence from raw chain data.

**Doctrinal anchor.** `EvidenceRecoveryKit` satisfies the pillar *'Fee market posture and sovereign budget envelope.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `EvidenceRecoveryKit` is a documented operational procedure, not a software tool. It specifies the exact steps the Practitioner follows when a local anchor record is missing, corrupted, or disassociated from its on-chain transaction. The procedure includes: querying the raw blockchain node for transactions matching the known payload hash; verifying the payload against the KoreChain compaction record; generating a forensic attestation record with Sovereign Auditor co-signature; and submitting the attestation to the KoreChain anchor service for retroactive attribution. All recovered records are clearly marked as recovered evidence and retained alongside the original gap record.

**Assessment signal.** In a viva, a panel member may present a scenario where 20 TRON anchor records have `anchor_tx_id=null` following a database failure. The candidate outlines the `EvidenceRecoveryKit` procedure step by step, names the regulatory anchor requiring the recovery (MAS PS-N02 (Singapore) DPT guidelines), and states that recovered records require Sovereign Auditor sign-off before they are admissible.

**Common misreading.** Candidates sometimes describe `EvidenceRecoveryKit` as a software recovery tool rather than a documented operational runbook. The distinction matters: the kit is a procedure, not a system; it cannot be invoked automatically; it requires human Practitioner action at each step.


### 5.10 `AnchorRateLimit`

**Definition.** Sovereign-budget rate limit on anchor transactions.

**Doctrinal anchor.** `AnchorRateLimit` satisfies the pillar *'Re-org tolerance and confirmation depth discipline.'* At the Practitioner tier the candidate evaluates the sovereign meaning of this concept, locates it in `Bitcoin adapter (Nethereum/NBitcoin variants)`, and can defend the evidence or operational consequence implied.

**Operational significance.** The `AnchorRateLimit` sets a maximum number of anchor transactions per UTC day per chain adapter, computed from the `SovereignBudgetBook` daily allocation divided by the expected fee cost per anchor. When the limit is reached, no further anchor transactions are submitted until midnight UTC reset, and all pending compaction batches are queued for the next day. The Practitioner monitors the daily counter via the status endpoint and escalates when the counter is within 20% of the ceiling before 16:00 UTC.

**Assessment signal.** In a viva, a panel member may present a scenario where the Bitcoin adapter has consumed 95% of its daily `AnchorRateLimit` by 10:00 UTC. The candidate names the escalation path (Engineer on-call for rate limit review, Sovereign Auditor for budget amendment), describes the evidence to preserve (all queued batch records with `anchor_pending=true`), and cites the applicable regulatory anchor (US FinCEN 31 CFR 1010 (MSB obligations) for Bitcoin anchor budget documentation).


### 5.11 `ExternalChainObserver`

**Definition.** Independent external observer co-signing confirmations.

**Doctrinal anchor.** `ExternalChainObserver` satisfies the pillar *'Chain-specific forensics and evidence retrieval.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `Ethereum adapter (Nethereum)`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `ExternalChainObserver` is a sovereign-controlled node (or set of nodes) that independently monitors the Ethereum chain and co-signs confirmation events. The co-signature is stored in the `observer_cosign` field of the Ethereum adapter record and is a mandatory component of the evidence pack for regulatory inspection. When the co-signature is absent, the record is considered provisionally confirmed but not fully attested. The Practitioner escalates absent co-signatures within the shift as a standard operational obligation.

**Assessment signal.** In a viva, a panel member may present a scenario where the `ExternalChainObserver` node has been offline for 2 hours. The candidate identifies the consequence (all Ethereum anchor records written during that window have `observer_cosign=false`), describes the mitigation (manual attestation procedure via the backup observer), and states that the affected records must be marked for retroactive co-signature before the shift closes.


### 5.12 `ForensicLedger`

**Definition.** Ledger indexing external anchor transactions per root.

**Doctrinal anchor.** `ForensicLedger` satisfies the pillar *'Recovery under external network stress.'* At the Practitioner tier the candidate analyses the sovereign meaning of this concept, locates it in `TRON adapter`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `ForensicLedger` is a local index maintained by the TRON adapter that maps each KoreChain Merkle root to its corresponding TRON anchor transaction(s). It is the first lookup tool the Practitioner uses when responding to an evidence gap in the TRON channel. The ledger is append-only and is itself anchored on KoreChain on every compaction cycle, meaning that the ledger's integrity is self-evidencing.

**Assessment signal.** In a viva, a panel member may present a scenario where the `ForensicLedger` is missing entries for a 6-hour window following a TRON adapter restart. The candidate describes the recovery procedure (re-index from the TRON node's raw transaction history using the `EvidenceRecoveryKit`), states the Sentinel escalation path, and names the regulatory anchor (MAS PS-N02 (Singapore) DPT guidelines).


### 5.13 `ChainSelectionMatrix`

**Definition.** Matrix governing which chain anchors which asset class.

**Doctrinal anchor.** `ChainSelectionMatrix` satisfies the pillar *'External chain adapter topology and custody.'* At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `ChainSelectionMatrix` is a configuration artefact that maps each asset class (or corridor type) to the external chain(s) to which KoreChain roots are anchored. For example, sovereign settlement corridors may anchor to Bitcoin only; retail asset corridors may anchor to both Ethereum and TRON. The matrix is ratified by the Corridor Chamber and implemented by the Engineer tier. The Practitioner consults the matrix during daily health checks to confirm that each active corridor is anchoring to its designated chain(s) and escalates any deviation.


### 5.14 `SovereignBudgetBook`

**Definition.** Sovereign treasury book tracking anchor costs.

**Doctrinal anchor.** `SovereignBudgetBook` satisfies the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'* At the Practitioner tier the candidate analyses the sovereign meaning of this concept, locates it in `Bitcoin adapter (Nethereum/NBitcoin variants)`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `SovereignBudgetBook` is a ledger maintained by the treasury function that records the cost in fiat-equivalent terms of each anchor transaction across all three external chains. It is updated on every confirmed anchor transaction and is used to enforce the `AnchorRateLimit` and to produce the monthly cost report for the Board of Examiners. The Practitioner does not update the book directly; the Practitioner reads it to confirm that daily spend is within the approved budget envelope.


### 5.15 `CrossChainBridgePosture`

**Definition.** Posture document describing bridge relationships with each chain.

**Doctrinal anchor.** `CrossChainBridgePosture` satisfies the pillar *'Fee market posture and sovereign budget envelope.'* At the Practitioner tier the candidate evaluates the sovereign meaning of this concept, locates it in `Ethereum adapter (Nethereum)`, and can describe what goes wrong when it is absent or mis-applied.

**Operational significance.** The `CrossChainBridgePosture` is a living document, ratified by the Corridor Chamber, that describes the Kore Nation's operational relationships with Bitcoin, Ethereum, and TRON infrastructure providers. It includes node provider SLAs, fallback node configurations, bridge contract addresses, and escalation contacts. The Practitioner consults the posture document when an external chain connectivity event occurs and uses it to identify the correct fallback configuration and escalation contact.



## 6. Operational Procedures

### 6.1 Daily External Anchor Health Checks

The Practitioner performs a structured daily health check at the opening of each operational shift. The check covers all four anchor modules and is completed before any other corridor work. The following procedure is mandatory; no element may be skipped. Results are recorded in the shift log with the Practitioner's persona handle and a KoreChain-anchored timestamp.

**Step 1 — KoreChain anchor-lag check.**

```
korecli external-anchors health \
  --module korechain \
  --corridor corridor:production:external-anchors \
  --check anchor-lag \
  --persona $OPERATOR_PERSONA \
  --out ./shift-log/$(date -u +%Y%m%d)-korechain-lag.json
```

Pass criterion: the `anchor_lag_seconds` field is below 90. If the value is between 90 and 300, the Practitioner opens a `CASE_OPEN` and monitors for resolution. If the value exceeds 300, the Practitioner opens a `CASE_ELEVATED` and notifies the Engineer on-call immediately.

**Step 2 — Bitcoin adapter mempool and confirmation check.**

```
korecli external-anchors health \
  --module bitcoin_adapter \
  --corridor corridor:production:external-anchors \
  --check mempool,confirmations \
  --persona $OPERATOR_PERSONA \
  --out ./shift-log/$(date -u +%Y%m%d)-btc-health.json
```

Pass criterion: no pending transactions older than 60 minutes; all confirmed transactions have `btc_confirmations` at or above the sovereign floor. Any pending transaction older than 60 minutes requires investigation: query the `FeeMarketOracle` to determine whether fee market conditions have moved since submission and escalate to the Engineer on-call for RBF consideration.

**Step 3 — Bitcoin adapter wallet balance check.**

```
korecli external-anchors wallet \
  --chain bitcoin \
  --check balance \
  --persona $OPERATOR_PERSONA \
  --out ./shift-log/$(date -u +%Y%m%d)-btc-wallet.json
```

Pass criterion: balance is above the sovereign reserve floor (as defined in the current `SovereignBudgetBook` allocation). A balance below the floor triggers a treasury alert and a `CASE_OPEN`.

**Step 4 — Ethereum adapter fee oracle and contract check.**

```
korecli external-anchors health \
  --module ethereum_adapter \
  --corridor corridor:production:external-anchors \
  --check fee-oracle,contract-roots \
  --persona $OPERATOR_PERSONA \
  --out ./shift-log/$(date -u +%Y%m%d)-eth-health.json
```

Pass criterion: `FeeMarketOracle` reading is less than 5 minutes old; the most recent `EthereumAnchorContract` root timestamp is within the last 20 minutes; all confirmed roots have `observer_cosign=true`. Any deviation requires immediate investigation.

**Step 5 — Ethereum adapter wallet balance check.**

```
korecli external-anchors wallet \
  --chain ethereum \
  --check balance \
  --persona $OPERATOR_PERSONA \
  --out ./shift-log/$(date -u +%Y%m%d)-eth-wallet.json
```

Pass criterion: ETH balance is above the sovereign reserve floor.

**Step 6 — TRON adapter forensic ledger and re-org check.**

```
korecli external-anchors health \
  --module tron_adapter \
  --corridor corridor:production:external-anchors \
  --check forensic-ledger,reorg-events \
  --persona $OPERATOR_PERSONA \
  --out ./shift-log/$(date -u +%Y%m%d)-tron-health.json
```

Pass criterion: `ForensicLedger` has no gaps in the last 6 hours; no re-org events have exceeded the configured `ReorgWindow`; all `TronAnchorTx` records in the last compaction cycle have `anchor_tx_id` populated.

**Step 7 — TRON adapter wallet balance and energy check.**

```
korecli external-anchors wallet \
  --chain tron \
  --check balance,energy \
  --persona $OPERATOR_PERSONA \
  --out ./shift-log/$(date -u +%Y%m%d)-tron-wallet.json
```

Pass criterion: TRX balance is above the sovereign reserve floor; staked energy is above the daily anchor transaction energy requirement.

**Step 8 — Cross-module SLO summary.**

```
korecli external-anchors slo \
  --corridor corridor:production:external-anchors \
  --window 24h \
  --persona $OPERATOR_PERSONA \
  --out ./shift-log/$(date -u +%Y%m%d)-slo-summary.json
```

Pass criterion: SLO compliance rate for write operations is 99.5% or above; SLO compliance rate for batch compactions is 99.0% or above over the prior 24 hours. Any value below threshold is recorded in the shift log and escalated to the Lead Faculty via the Sentinel case system if persistent over two consecutive shifts.

**Step 9 — Sentinel case review.**

```
korecli sentinel cases \
  --corridor corridor:production:external-anchors \
  --state CASE_OPEN,CASE_ELEVATED \
  --persona $OPERATOR_PERSONA
```

Pass criterion: all `CASE_ELEVATED` items have an assigned owner and an estimated resolution time. Any `CASE_ELEVATED` without an owner is escalated immediately to the Engineer on-call. `CASE_OPEN` items opened more than 4 hours ago without resolution are promoted to `CASE_ELEVATED` by the Practitioner.

**Step 10 — Health check sign-off.**

The Practitioner records the health check outcome in the shift log with a LICK-signed attestation and submits the log to the KoreChain anchor queue. The attestation record must have `anchor_tx_id` populated within the 90-second write SLO before the Practitioner considers the daily check complete.


### 6.2 Anchor Registry Maintenance

The anchor registry is the Practitioner's authoritative view of all active corridors, their chain assignments, their current confirmation depths, and their wallet balances. Registry maintenance is performed at the end of each shift and whenever a corridor change notification is received.

**Scheduled maintenance procedure.**

1. Query the registry via `GET /v1/external-anchors/korechain/registry` and record the full response in the shift log.
2. Compare the current `ChainSelectionMatrix` entries against the previous shift's log. Any additions, removals, or modifications require a change control reference; if no reference is present, raise a `CASE_OPEN`.
3. Verify that all active corridors have a confirmed `ConfirmationDepth` entry for each chain they anchor to. Any corridor with a missing or null depth entry requires immediate Engineer escalation; the corridor is held open (no anchor submissions) until the entry is populated.
4. Review all records with `anchor_pending=true` older than 30 minutes. For each such record, check whether the compaction service has re-queued it. If not, manually re-queue via:

```
korecli external-anchors anchor \
  --requeue \
  --record-id <record_id> \
  --persona $OPERATOR_PERSONA \
  --out ./registry-maintenance/$(date -u +%Y%m%d)-requeue-<record_id>.json
```

5. Flag any record with `anchor_pending=true` older than 60 minutes as a `CASE_ELEVATED`. Do not attempt to re-queue records older than 60 minutes without Engineer authorisation; the underlying compaction failure may have a systemic cause.
6. Review the `SovereignBudgetBook` daily spend summary. If spend for any chain has exceeded 80% of the daily budget by 12:00 UTC, raise a `CASE_OPEN` with the treasury team and reduce the `AnchorRateLimit` ceiling by 20% as a precautionary measure (subject to Engineer sign-off).
7. Produce a registry maintenance attestation record and anchor it on KoreChain.

**Ad hoc registry update procedure (corridor onboarding).**

When a new corridor is being onboarded, the Practitioner verifies the following before the corridor is activated for anchor submissions:

1. The `ChainSelectionMatrix` entry for the new corridor is present and ratified (Corridor Chamber sign-off reference present).
2. The `ConfirmationDepth` parameters for each target chain are populated and within sovereign range.
3. The `AnchorWallet` balance for each target chain exceeds the sovereign reserve floor plus the estimated cost of the first 24 hours of anchor activity.
4. The `FeeMarketOracle` is returning fresh readings for each target chain.
5. A sandbox test anchor has been submitted and confirmed on each target chain; the test records have `anchor_tx_id` populated and are retained in the onboarding evidence bundle.

The Practitioner does not approve new corridors; the Practitioner verifies the technical prerequisites and submits a verification attestation to the Corridor Chamber. The Chamber ratification is the sovereign act; the Practitioner's attestation is a prerequisite, not a substitute.


### 6.3 SLO Breach Response

When an SLO breach is detected — either automatically via the monitoring system alert or manually during a health check — the Practitioner follows a time-bounded response procedure. All steps are logged with LICK-signed timestamps and anchored on KoreChain.

**SLO breach classification.**

| Breach type | Threshold | Initial response | Escalation path |
|---|---|---|---|
| Write SLO breach | `anchor_lag_seconds` > 90 | Open `CASE_OPEN`; monitor | If not resolved in 15 min: escalate to Engineer |
| Batch compaction breach | `anchor_lag_seconds` > 300 | Open `CASE_ELEVATED`; notify Engineer immediately | If not resolved in 30 min: notify Sovereign Auditor |
| Bitcoin mempool stall | Pending transaction > 60 min | Investigate fee market; escalate for RBF | Engineer on-call required for RBF action |
| Ethereum contract lag | No root committed in 20 min | Check wallet balance and fee oracle; open `CASE_OPEN` | If not resolved in 30 min: escalate to Engineer |
| TRON re-org event | Re-org depth > ReorgWindow | Open `CASE_ELEVATED` immediately | Notify Sovereign Auditor; do not release downstream evidence |
| Wallet balance below floor | Any chain | Open `CASE_OPEN`; alert treasury | Immediate: no new anchor submissions on affected chain |

**First-response steps for any SLO breach.**

1. Open a Sentinel case with the breach details, including the affected record IDs, the observed breach value, the timestamp, and the Practitioner's persona handle.
2. Preserve the current state of all affected records by taking a snapshot via the evidence API. Do not modify records during triage.
3. Identify the root cause category from the classification table above.
4. Execute the prescribed initial response.
5. If the breach is not resolved within the escalation time window, escalate per the table.
6. Record all actions in the Sentinel case dossier with LICK-signed timestamps.
7. When the breach is resolved, produce a resolution record citing the root cause, the corrective action, and the evidence of resolution. Anchor the resolution record on KoreChain.
8. Retain the full breach dossier (original breach record, all investigation notes, the resolution record, and the KoreChain anchor reference) for seven years.

**Special procedure: TRON re-org breach.**

A TRON re-org event exceeding the `ReorgWindow` is the highest-severity SLO event in the External Anchors track. The procedure deviates from the standard flow in three respects:

1. The Practitioner does not wait for the Engineer on-call confirmation before opening `CASE_ELEVATED`. The case is opened immediately and the Sovereign Auditor is notified without delay.
2. All downstream settlement corridors that depended on the affected TRON anchors are placed on hold. The Practitioner issues hold notices via the corridor management API within 5 minutes of the breach detection.
3. The affected anchor records are marked `reorg_suspect=true` and are excluded from all evidence packs until the re-org depth is confirmed below the `ReorgWindow` threshold or until new anchor transactions replacing the re-orged ones are confirmed at the full sovereign depth.


### 6.4 External Chain Monitoring

The Practitioner maintains continuous awareness of the operational state of the Bitcoin, Ethereum, and TRON networks. External chain monitoring is not a passive function; it is an active discipline requiring the Practitioner to correlate network events with the anchor pipeline state and act on anomalies without waiting for automated alerts.

**Bitcoin network monitoring obligations.**

- Monitor the Bitcoin mempool fee rate at least every 30 minutes. A sudden increase in the base fee rate that pushes the pending anchor transaction's fee below the current market 10th percentile indicates a risk of long confirmation delay.
- Monitor the Bitcoin hashrate for sudden drops that could indicate a pool concentration event increasing re-org risk.
- Monitor for Bitcoin Core software releases that affect the OP_RETURN output standardness rules. Any change in standardness rules must be escalated to the Engineer tier immediately.

**Ethereum network monitoring obligations.**

- Monitor the Ethereum base fee (`baseFeePerGas`) trend for the coming 30 minutes using the `FeeMarketOracle` historical data. A rising base fee that is approaching the current anchor transaction's `maxFeePerGas` cap requires immediate attention.
- Monitor for Ethereum consensus layer incidents, including missed slots, finality delays, and client client diversity events that could affect finality depth.
- Monitor the `EthereumAnchorContract` event log for any unexpected `RootCommitted` events from addresses other than the authorised signing keys.

**TRON network monitoring obligations.**

- Monitor the TRON block production rate. A sustained period of slow block production (below the network's expected ~3-second block time) increases re-org risk and may require the `ReorgWindow` to be temporarily widened by the Engineer tier.
- Monitor the TRON network's `bandwidth` and `energy` consumption rates. When system-wide energy consumption is at its peak, TRON anchor transactions may be delayed or require additional energy allocation.
- Monitor the `ForensicLedger` for any gap in the sequence of indexed anchor transactions. A gap that is not explained by a confirmed re-org or a planned maintenance window is a `CASE_ELEVATED`.


### 6.5 Corridor Entitlement Management for External Anchors

The Practitioner's corridor entitlement management responsibilities in the External Anchors track are bounded by the entitlement handle `entitlement:external-anchors:practitioner`. The Practitioner may perform the following entitlement-related actions:

1. **Verify entitlement state.** Confirm that the calling persona holds `entitlement:external-anchors:practitioner` for a given corridor. This is a read-only action and requires no approval.
2. **Flag an entitlement anomaly.** When a persona appears to be operating on a corridor without the correct entitlement scope, the Practitioner opens a `CASE_ELEVATED` immediately. The Practitioner does not revoke entitlements; the Practitioner flags the anomaly for Engineer and Sovereign Auditor review.
3. **Verify expiry.** Entitlements have expiry dates. The Practitioner checks entitlement expiry for all active corridor operators at the start of the operational month. Any entitlement expiring within 30 days is flagged for renewal with the Academy Registrar.
4. **Record entitlement checks in the shift log.** All entitlement verifications are recorded in the shift log with a LICK-signed timestamp and anchored on KoreChain.

The Practitioner does not issue, modify, or revoke entitlements. Those acts belong to the Sovereign Auditor (revocation) and the Academy Registrar (issuance and renewal), with Engineer-tier co-signature for production corridor entitlements.


## 7. Compliance and Regulatory

### 7.1 Regulatory anchor obligations

The Practitioner is a named holder of a credential in a regulated operating environment. The following obligations apply regardless of whether the Practitioner is in a laboratory, a sandbox, or a production context. Regulatory obligations are not suspended during training or testing.

| Regulatory anchor | Obligation summary | Evidence requirement |
|---|---|---|
| FATF Rec 15 (New Technologies) | Apply risk-based controls to new technology operations; maintain an operational risk log | Signed operational risk log retained for 7 years |
| EU MiCAR | Maintain comprehensive records of all anchor operations for National Competent Authority inspection | Full evidence pack per settlement window, 7 years |
| UK FCA Cryptoasset Financial Promotions Regime | Ensure `FeeMarketOracle`, `AnchorWallet`, and `EthereumAnchorContract` operations comply with approved-person obligations | Attested operation records, 7 years |
| MAS PS-N02 (Singapore) DPT guidelines | Maintain audit trails for TRON anchor operations; implement robust operational controls | `ForensicLedger` entries with chain references, 7 years |
| US FinCEN 31 CFR 1010 (MSB obligations) | Register all Bitcoin anchor operations within scope; file required reports; maintain records | `BitcoinOpReturn` records with TXID, 7 years |

### 7.2 Practitioner obligations under each regulatory anchor

**Under FATF Rec 15 (New Technologies).** The Practitioner maintains an operational risk log in the Sentinel system that records every anomaly detected during the shift, the risk category assigned, and the mitigation applied. The log is reviewed by the Sovereign Auditor at each quarterly review and is submitted to the Board of Examiners on request.

**Under EU MiCAR.** The Practitioner ensures that the evidence pack for each settlement window is complete before the window is closed. Completeness means: every record in the window has `anchor_tx_id` populated; every `ExternalAnchorPayload` has a corresponding on-chain reference; every `EthereumAnchorContract` root commitment is traceable to its KoreChain compaction batch. Incomplete evidence packs are escalated to the Engineer on-call; the window is not closed until completion is confirmed.

**Under UK FCA Cryptoasset Financial Promotions Regime.** The Practitioner ensures that `FeeMarketOracle` readings used in anchor fee bids are fresh (less than 5 minutes old for Ethereum), that `AnchorWallet` threshold-custody procedures are followed for any transaction exceeding the daily signing limit, and that `EthereumAnchorContract` governance records include the full list of co-signatories for each committed root.

**Under MAS PS-N02 (Singapore) DPT guidelines.** The Practitioner ensures that all TRON anchor records include a valid `forensic_ledger_ref` and that the `ForensicLedger` is continuous and unbroken for the settlement window. Any gap in the ledger is a MAS PS-N02 compliance event and requires immediate escalation and documentation.

**Under US FinCEN 31 CFR 1010 (MSB obligations).** The Practitioner ensures that all Bitcoin `AnchorRateLimit` adjustments are documented with the reason, the approving persona, and the time. Any day where the Bitcoin anchor spend exceeds the FinCEN reporting threshold (as defined in the current `SovereignBudgetBook` configuration) is flagged for the compliance team for potential report filing.

### 7.3 Evidence retention obligations

All evidence artefacts in the External Anchors track are subject to the following retention schedule:

| Artefact type | Retention floor | Retention authority |
|---|---|---|
| Anchor operation records (all chains) | 7 years from creation | Sovereign doctrine |
| Shift logs with health check attestations | 7 years from creation | Sovereign doctrine |
| Sentinel case dossiers | 7 years from case closure | Sovereign doctrine |
| `SovereignBudgetBook` daily summaries | 7 years from creation | Sovereign doctrine |
| `ForensicLedger` snapshots | 7 years from creation | Sovereign doctrine |
| Corrective action narratives | 7 years from submission | Sovereign doctrine |
| Bond of Honour breach records | Until the Bond Court matter is closed | Bond Court doctrine |
| Regulatory report submissions | As required by the applicable anchor, minimum 7 years | Regulatory anchor |

The Practitioner does not unilaterally delete evidence artefacts. Any artefact deletion requires Sovereign Auditor sign-off and a documented justification. Deletion of evidence without sign-off is a Bond of Honour breach.


## 8. Practitioner Role Obligations Table

The following table defines the Practitioner's authorised actions, prohibited actions, and mandatory escalations in the External Anchors track.

| Obligation area | Authorised action | Prohibited action | Mandatory escalation trigger |
|---|---|---|---|
| Daily health checks | Execute all 10 health check steps; record results; anchor attestation | Skip any step; modify health check procedures | Any step result outside pass criterion |
| Anchor registry | Read registry; re-queue records < 60 min pending; flag anomalies | Modify `ChainSelectionMatrix`; change `ConfirmationDepth` parameters | Registry anomaly without change control reference |
| SLO monitoring | Open `CASE_OPEN` for write SLO breach; open `CASE_ELEVATED` for compaction breach | Close cases without resolution records; modify SLO thresholds | Compaction breach not resolved in 30 min |
| External chain monitoring | Read mempool, fee oracle, contract events; flag anomalies | Submit transactions directly to external nodes; modify adapter configurations | TRON re-org exceeding `ReorgWindow`; Ethereum contract unauthorised event |
| `AnchorWallet` management | Read balance; raise treasury alert; halt anchor submissions on a below-floor chain | Sign any threshold-custody transaction; modify wallet configurations | Balance below sovereign reserve floor |
| Evidence completeness | Verify evidence pack completeness; flag incomplete records; re-queue pending anchors < 60 min | Release a settlement window with incomplete evidence | Any record with `anchor_tx_id=null` older than 30 min |
| Regulatory compliance | Complete operational risk log; ensure MiCAR evidence packs; verify MAS PS-N02 `ForensicLedger` continuity | File regulatory reports without compliance team co-signature; self-certify regulatory compliance | MAS PS-N02 ledger gap; EU MiCAR evidence pack incomplete at window close |
| Corridor entitlements | Read entitlement state; flag anomalies; check expiry | Issue, modify, or revoke entitlements | Persona operating without valid entitlement |
| Incident response | Open Sentinel cases; preserve state; notify Engineer on-call; notify Sovereign Auditor for `CASE_ELEVATED` | Unilaterally modify stuck records; execute `EvidenceRecoveryKit` without Sovereign Auditor co-signature | Any `CASE_ELEVATED` unresolved at shift close |
| Bond of Honour | Recite Bond at shift opening; refuse Bond-violating instructions; report observed infractions | Fabricate evidence; falsify attestations; impersonate another persona | Any observed Bond infraction, including instructions from senior personnel |


## 9. Failure-Mode-to-Procedure Matrix

The following matrix maps the primary failure modes of the External Anchors track to the Practitioner's immediate response procedure, escalation path, and required evidence artefacts.

| Failure mode | Immediate procedure | Escalation path | Required evidence artefacts |
|---|---|---|---|
| `ExternalAnchorPayload` absent or malformed | Halt affected anchor cycle; open `CASE_ELEVATED`; preserve payload snapshot | Engineer on-call immediately; Sovereign Auditor within 1 hour | Payload snapshot; KoreChain record with `anchor_pending=true`; incident dossier |
| `ConfirmationDepth` not reached within SLO | Open `CASE_OPEN`; monitor at 15-minute intervals; do not release downstream settlement | Engineer on-call if not resolved in 30 min | Confirmation depth check record; mempool/blockchain query result; escalation log |
| `FeeMarketOracle` stale reading | Flag reading as stale; check adapter fallback fee; open `CASE_OPEN` | Engineer on-call within 5 min if stale > 5 min (Ethereum) or > 2 min (TRON) | Oracle reading with timestamp; adapter status snapshot; escalation record |
| `ReorgWindow` exceeded on TRON | Open `CASE_ELEVATED` immediately; notify Sovereign Auditor; hold all dependent corridors | Engineer on-call + Sovereign Auditor immediately | Re-org event record; `ReorgWindow` configuration snapshot; list of affected anchor records; corridor hold notices |
| `BitcoinOpReturn` confirmation delayed > 60 min | Query Bitcoin mempool for transaction age and fee rate; open `CASE_OPEN` | Engineer on-call for RBF consideration; Sovereign Auditor if > 120 min | Mempool query result; `FeeMarketOracle` current reading; transaction record with current fee |
| `EthereumAnchorContract` not updated > 20 min | Check `FeeMarketOracle` reading and ETH wallet balance; open `CASE_OPEN` | Engineer on-call within 15 min | Contract root query result; fee oracle reading; wallet balance snapshot |
| `AnchorWallet` below reserve floor | Halt anchor submissions on affected chain; open `CASE_OPEN`; alert treasury | Treasury team immediately; Engineer on-call for temporary cross-chain mitigation | Wallet balance snapshot; list of queued anchor records halted; treasury alert record |
| `anchor_tx_id=null` record > 30 min old | Re-queue for compaction; open `CASE_OPEN`; monitor | Engineer on-call if re-queue fails; Sovereign Auditor if > 60 min | Record snapshot; re-queue command output; escalation log |
| `anchor_tx_id=null` record > 60 min old | Open `CASE_ELEVATED`; invoke `EvidenceRecoveryKit` with Sovereign Auditor co-signature | Sovereign Auditor immediately | Record snapshot; recovery kit invocation log; chain query results; co-signature record |
| `ForensicLedger` gap detected (TRON) | Open `CASE_ELEVATED`; invoke `EvidenceRecoveryKit` | Sovereign Auditor + Engineer on-call immediately | Gap evidence; `ForensicLedger` snapshot before and after gap; recovery records |
| `ExternalChainObserver` offline (Ethereum) | Flag all Ethereum records in affected window as `observer_cosign=false`; open `CASE_OPEN` | Engineer on-call within 15 min for backup observer activation | Observer status record; list of affected Ethereum anchor records; escalation log |
| `BitcoinOpReturn` payload hash mismatch | Halt affected records; open `CASE_ELEVATED`; do not include in any evidence pack | Sovereign Auditor immediately | Mismatch evidence; canonical payload from KoreChain compaction; chain query result |
| `AnchorRateLimit` at 80% by midday | Open `CASE_OPEN`; alert Engineer on-call for rate limit review | Engineer on-call for rate limit ceiling adjustment approval | Rate limit counter snapshot; daily spend summary; escalation record |
| Persona operating without valid entitlement | Open `CASE_ELEVATED`; do not process any actions from the persona; notify Sovereign Auditor | Sovereign Auditor immediately | Entitlement query result; persona action log; incident dossier |
| Bond of Honour infraction observed | Refuse to comply; open Bond Court referral immediately; report to Lead Faculty | Board of Examiners + Bond Court immediately | Infraction record with LICK-signed timestamp; witness attestations |


## 10. State Machine Reference

The canonical state codes used across all External Anchors adapter records are as follows. The Practitioner must be able to name each state code, its sovereign implication, and the correct operational response.

| `state_code` | Canonical name | Sovereign implication | Practitioner response |
|---|---|---|---|
| 0 | REJECTED | The operation was refused at the gateway or by the adapter; `anchor_tx_id` is null | Open `CASE_OPEN`; investigate rejection reason from gateway response; re-submit if transient |
| 1 | ACCEPTED | The operation was accepted; `anchor_tx_id` should be populated within the write SLO | Monitor for anchor confirmation; open `CASE_OPEN` if `anchor_pending=true` after 90 seconds |
| 2 | PENDING_EXTERNAL | The anchor transaction has been submitted to the external chain but not yet confirmed | Monitor confirmation depth; open `CASE_OPEN` if no progress after 30 minutes |
| 3 | CONFIRMED | The anchor transaction has reached the sovereign `ConfirmationDepth` | Record in shift log; verify `observer_cosign=true` for Ethereum records |
| 4 | REVERTED | The previously confirmed anchor transaction was reversed by a chain re-organisation | Open `CASE_ELEVATED` immediately; notify Sovereign Auditor; hold dependent corridors |
| 5 | STUCK | The operation is in a state that cannot be automatically resolved | Open `CASE_ELEVATED`; prepare Sovereign Intervention dossier; do not act unilaterally |
| 6 | RECOVERING | The `EvidenceRecoveryKit` is in progress for this record | Monitor recovery progress; do not submit new operations on the same record |
| 7 | RECOVERED | The `EvidenceRecoveryKit` has produced a Sovereign Auditor-cosigned recovery record | Verify co-signature; include in evidence pack; retain gap record and recovery record together |
| 8 | ESCALATED | The record has been escalated to the Sovereign Auditor and is pending review | Do not modify; monitor Sentinel case for resolution instruction |

Any state code not in this table is anomalous and requires immediate `CASE_ELEVATED` and Engineer escalation.


## 11. Evidence Discipline

### 11.1 The sovereign evidence standard

Evidence in the External Anchors track is sovereign only when it satisfies all of the following conditions simultaneously:

1. The record exists in the local store with a valid `korechain_id` (or module-specific primary key).
2. The record has `anchor_tx_id` populated with a valid KoreChain anchor transaction reference.
3. The record has `anchor_pending=false`.
4. The record has a valid LICK signature on the original submission body (HMAC-SHA256/RSA-4096).
5. The `recorded_at` timestamp is within the sovereign clock tolerance (NTP-synchronised, drift < 100 ms).
6. For Ethereum records, `observer_cosign=true`.
7. For recovered records, a Sovereign Auditor co-signature is present on the recovery attestation.

A record that satisfies conditions 1 and 4 but fails conditions 2, 3, or 6 is provisionally written but not yet sovereign evidence. It may not be included in a Board, regulator, or audit evidence pack until it satisfies all conditions.

### 11.2 Evidence completeness verification procedure

At the close of each settlement window (as defined in the corridor configuration), the Practitioner performs an evidence completeness verification. The procedure is as follows:

```
korecli external-anchors evidence-check \
  --corridor corridor:production:external-anchors \
  --window <window_id> \
  --persona $OPERATOR_PERSONA \
  --out ./evidence-check/$(date -u +%Y%m%d)-window-<window_id>.json
```

The command returns a completeness report listing all records in the window, their `anchor_tx_id` status, and any records that fail the sovereign evidence standard. The Practitioner reviews the report and takes corrective action for every failing record before the window is closed.

### 11.3 Handling of gap records

A gap record is any record where `anchor_tx_id=null` and the compaction service has not yet resolved it. Gap records are a normal transient state during the compaction cycle; they become a compliance concern when they persist beyond the SLO thresholds.

The Practitioner never deletes gap records. Gap records are retained permanently alongside the corrective action records and serve as evidence of the gap itself. A Board or regulator inspection may specifically request the gap record as proof that the Kore Nation detected and documented the gap rather than silently omitting it.


## 12. References

1. `docs/whitepapers/korechain-certification.md`
2. `docs/whitepapers/build/courses/curriculum.py`
3. FATF Rec 15 (New Technologies)
4. EU MiCAR (Markets in Crypto-Assets Regulation)
5. UK FCA Cryptoasset Financial Promotions Regime
6. MAS PS-N02 (Singapore) DPT guidelines
7. US FinCEN 31 CFR 1010 (MSB obligations)
8. KoreChain doctrine and production operating notes
9. Bitcoin adapter (Nethereum/NBitcoin variants) doctrine and production operating notes
10. Ethereum adapter (Nethereum) doctrine and production operating notes
11. TRON adapter doctrine and production operating notes
12. NBitcoin library documentation (production version)
13. Nethereum library documentation (production version)
14. KoreChain LICK specification (HMAC-SHA256/RSA-4096)
15. Sovereign evidence SLO specification (90s write; 300s compaction)

## 13. Closing Statement

The External Anchors Practitioner handbook establishes the doctrinal, operational, and evidentiary standard for every holder of credential `KN-P-DLT-EA`. The handbook is not a reference guide to be consulted occasionally; it is the candidate's internalised operating doctrine. The holder is expected to recall the seven sovereign pillars, the 15 named concepts, the five regulatory anchors, the nine state codes, the eight sovereign evidence conditions, and the complete failure-mode-to-procedure matrix without reference to this document during examination or production operations.

The Bond of Honour is continuous and absolute. Every anchor transaction, every evidence record, every Sentinel case, and every shift log entry is a sovereign act under Bond. The holder who operates under this credential operates not as an individual but as an agent of the Kore Nation's sovereign commitment to immutable, attributable, and regulatorily defensible settlement records.



## 14. Examination Preparation Guide

### 14.1 Examination format overview

The credential examination for KN-P-DLT-EA comprises four sections totalling 200 marks and a minimum pass threshold of 70% (140 marks). The four sections are:

| Section | Type | Marks | Time guideline |
|---|---|---|---|
| Section A | Short-answer: 20 questions at 3 marks each | 60 marks | 45 minutes |
| Section B | Operational scenarios: 3 scenarios each with 3 sub-questions | 70 marks | 60 minutes |
| Section C | Artefact inspection: 3 artefact exhibits | 30 marks | 25 minutes |
| Section D | Doctrinal essay: 1 extended response question | 40 marks | 30 minutes |

The examination is closed book. No notes, handbooks, or digital aids are permitted. The candidate is expected to recall all concepts, procedures, state codes, regulatory anchors, and the Bond of Honour obligations from internalised knowledge.

### 14.2 Section A common failure modes

The following patterns are the most frequent causes of mark loss in Section A, based on prior examination cohorts.

**Failure mode 1 — Confusing ConfirmationDepth defaults across chains.** The candidate states a single confirmation depth value as if it applied to all chains. The correct doctrine requires the candidate to acknowledge that Bitcoin, Ethereum, and TRON each have different sovereign minimum confirmation depths and that the ConfirmationDepth configuration is chain-specific.

**Failure mode 2 — Omitting the LICK specification.** When asked to describe an attestation or anchor record, the candidate omits the requirement for an HMAC-SHA256/RSA-4096 LICK signature. Every anchor record, shift log entry, and case dossier is LICK-signed. This requirement must appear in the answer.

**Failure mode 3 — Citing an incorrect SLO value.** The two SLO values are 90 seconds for write operations and 300 seconds for batch compaction. The candidate must cite both values accurately and must link each to the correct operation type.

**Failure mode 4 — Omitting the retention period.** The 7-year retention requirement applies to all evidence artefacts. Answers that describe evidence procedures without mentioning the retention obligation receive half-credit at most.

**Failure mode 5 — Describing the EvidenceRecoveryKit as a Practitioner-level tool.** The EvidenceRecoveryKit requires Sovereign Auditor co-signature. The Practitioner invokes the kit with co-signature; the Practitioner cannot invoke it unilaterally.

**Failure mode 6 — Describing ForensicLedger as Ethereum-specific.** The ForensicLedger is a TRON-specific artefact. Answers that attach it to Ethereum or Bitcoin are incorrect.

**Failure mode 7 — Omitting regulatory anchors in compliance questions.** Questions about evidence completeness or operational obligations expect the candidate to cite at least two regulatory anchors by name and articulate the specific obligation each imposes.

### 14.3 Section B marking guidance

Section B scenarios are marked against three sub-questions per scenario, each worth either 8 or 9 marks. The sub-questions follow a consistent structure: (i) diagnosis, (ii) immediate procedure, (iii) evidence artefact or escalation path.

**Diagnosis sub-questions** award marks for correctly identifying the failing subsystem and the applicable state code. The candidate must identify the state code from the nine-code state machine; answers that describe the situation without citing a state code receive no more than half-marks.

**Immediate procedure sub-questions** award marks for accuracy of the step sequence, completeness of the Sentinel case requirement, and correct identification of the escalation trigger. The candidate must name the Sentinel case type (CASE_OPEN or CASE_ELEVATED) and state the time window before escalation escalates.

**Evidence artefact sub-questions** award marks for naming the correct artefacts, citing the sovereign evidence standard conditions that the artefact must satisfy, and confirming the 7-year retention obligation.

### 14.4 Section D essay guidance

The doctrinal essay question requires the candidate to write 400–600 words defending the Kore Nation's approach to external chain anchoring against a stated challenge (regulatory, operational, or adversarial). The essay is marked on four criteria:

| Criterion | Weight | What the examiner looks for |
|---|---|---|
| Doctrinal accuracy | 40% | Correct citation of sovereign pillars, concept names, regulatory anchors |
| Argument structure | 25% | Logical progression from problem to doctrine to defence to conclusion |
| Regulatory grounding | 20% | Minimum two regulatory anchors cited with specific obligation articulation |
| Bond of Honour alignment | 15% | The argument explicitly affirms the Bond of Honour and the candidate's personal obligation under it |

Candidates who write an essay citing the correct concepts but failing to engage with the regulatory dimension receive no more than 60% of the essay marks. Candidates who write a well-structured regulatory essay without citing the Bond of Honour obligation receive no more than 85% of the essay marks.


## 15. Worked Operational Scenario

The following worked scenario illustrates the complete procedure for a TRON re-org SLO breach. This scenario is representative of Section B question types.

### 15.1 Scenario: TRON re-org exceeds ReorgWindow

**Setting.** The Practitioner is on shift at 14:32 UTC. The automated monitoring system raises a TRON re-org alert at 14:33 UTC. The re-org event has depth 3; the current sovereign ReorgWindow for TRON is configured at depth 2. The re-org affects anchor records R-4401 through R-4415 in corridor corridor:production:external-anchors, which underpin settlement window SW-2024-0815.

**Step 1 — Classify the breach.**

The breach is classified CASE_ELEVATED because the re-org depth exceeds the configured ReorgWindow. The state codes for records R-4401 to R-4415 are immediately queried:

`
korecli external-anchors record \
  --corridor corridor:production:external-anchors \
  --records R-4401:R-4415 \
  --field state_code,anchor_tx_id,tron_confirmations \
  --persona 
`

The response shows all 15 records are in state PENDING_EXTERNAL (code 2) with 	ron_confirmations below the sovereign floor. Under re-org conditions, these records are now in the implicit state REVERTED (code 4).

**Step 2 — Open CASE_ELEVATED immediately.**

`
korecli sentinel case \
  --open \
  --type CASE_ELEVATED \
  --corridor corridor:production:external-anchors \
  --records R-4401:R-4415 \
  --description "TRON re-org depth 3 exceeds ReorgWindow 2; 15 records REVERTED; SW-2024-0815 on hold" \
  --persona 
`

The case dossier is created with a LICK-signed timestamp at 14:34 UTC. The Practitioner records the case ID (example: CASE-20240815-0047) in the shift log.

**Step 3 — Notify Sovereign Auditor.**

The Practitioner immediately sends a Sovereign Auditor notification via the Sentinel escalation API (or, if unavailable, via the secondary escalation channel defined in the corridor configuration). The notification includes: case ID, corridor, affected records, re-org depth, ReorgWindow configuration, and the settlement window on hold.

**Step 4 — Issue corridor hold notices.**

`
korecli external-anchors corridor \
  --hold \
  --corridor corridor:production:external-anchors \
  --reason "CASE-20240815-0047: TRON re-org depth 3; records REVERTED; pending Sovereign Auditor review" \
  --persona 
`

The hold is issued at 14:35 UTC. All downstream settlement workflows that would draw on SW-2024-0815 evidence are blocked by the hold until it is explicitly lifted by the Sovereign Auditor or by the Engineer on-call with Sovereign Auditor co-signature.

**Step 5 — Flag records as reorg_suspect.**

`
korecli external-anchors record \
  --flag reorg_suspect=true \
  --records R-4401:R-4415 \
  --case CASE-20240815-0047 \
  --persona 
`

**Step 6 — Preserve evidence snapshot.**

`
korecli external-anchors evidence-snapshot \
  --corridor corridor:production:external-anchors \
  --records R-4401:R-4415 \
  --case CASE-20240815-0047 \
  --persona  \
  --out ./evidence/CASE-20240815-0047-snapshot.json
`

The snapshot captures the complete record state at 14:36 UTC. This snapshot is a required evidence artefact retained for 7 years.

**Step 7 — Await Sovereign Auditor direction.**

The Practitioner does not re-submit anchor transactions, does not invoke the EvidenceRecoveryKit, and does not modify the affected records without Sovereign Auditor direction. All further actions on R-4401 through R-4415 and on SW-2024-0815 are executed only under Sovereign Auditor instruction recorded in CASE-20240815-0047.

**Step 8 — Resolution (when directed).**

If the Sovereign Auditor determines that the re-org has settled and new TRON blocks confirm the anchor transactions at the required depth, the records are updated to state CONFIRMED (code 3) by the Engineer on-call with Sovereign Auditor co-signature. If the re-org is not resolved and the anchor transactions must be resubmitted, the EvidenceRecoveryKit is invoked with co-signature and the gap records are retained permanently alongside the recovery records.

**Step 9 — Resolution anchoring.**

The resolution record is anchored on KoreChain. The hold on corridor:production:external-anchors is lifted. The shift log is updated with the full case timeline. All evidence artefacts from this scenario — original alert, CASE-20240815-0047 dossier, evidence snapshot, Sovereign Auditor direction records, resolution record, and KoreChain anchor reference — are retained for 7 years.

**Key marking points for this scenario type (Section B).**

1. The Practitioner opens CASE_ELEVATED, not CASE_OPEN, because the ReorgWindow was exceeded.
2. The Sovereign Auditor is notified immediately, before the Engineer on-call.
3. The corridor hold is issued within 5 minutes of breach detection.
4. Records are flagged eorg_suspect=true and excluded from evidence packs.
5. The EvidenceRecoveryKit is not invoked unilaterally.
6. All artefacts are retained for 7 years.


## 16. Candidate Reference Cards

The following compact reference cards are for memorisation in examination preparation. They do not constitute authoritative operational doctrine; the full sections of this handbook take precedence in all production contexts.

### 16.1 The seven sovereign pillars — compact form

| Pillar | One-line description |
|---|---|
| 1 | External chain adapter topology and custody |
| 2 | Anchor transaction lifecycle: submit, confirm, prove |
| 3 | Fee market posture and sovereign budget envelope |
| 4 | Re-org tolerance and confirmation depth discipline |
| 5 | Chain-specific forensics and evidence retrieval |
| 6 | Recovery under external network stress |
| 7 | Evidence survives Board, regulator, and sovereign-auditor scrutiny |

### 16.2 The 15 named concepts — compact form

| Concept | One-line description |
|---|---|
| ExternalAnchorPayload | Normalised anchor data structure submitted to adapters |
| ConfirmationDepth | Chain-specific block depth required before a record is sovereign evidence |
| FeeMarketOracle | Real-time fee rate reader; drives maxFeePerGas / priority fee bids |
| ReorgWindow | Maximum tolerated re-org depth; breach = CASE_ELEVATED |
| BitcoinOpReturn | Bitcoin script output carrying LICK-signed hash in OP_RETURN payload |
| EthereumAnchorContract | Ethereum smart contract recording batch root commitments |
| TronAnchorTx | TRON transaction carrying anchor hash in data field |
| AnchorWallet | Threshold-custody wallet for each external chain; balance floor enforced |
| EvidenceRecoveryKit | Sovereign Auditor co-signed gap resolution tool |
| AnchorRateLimit | Per-corridor rate cap; adjusted by Engineer with Practitioner alert authority |
| ExternalChainObserver | Independent co-signing node for Ethereum root commitments |
| ForensicLedger | TRON-specific sequential audit log of all anchor events |
| ChainSelectionMatrix | Corridor-to-chain assignment table ratified by Corridor Chamber |
| SovereignBudgetBook | Daily fee budget allocation per corridor per chain |
| CrossChainBridgePosture | Doctrine governing simultaneous evidence across multiple chains |

### 16.3 The five regulatory anchors — compact form

| Regulatory anchor | Core obligation |
|---|---|
| FATF Rec 15 | Risk-based controls; operational risk log; 7-year retention |
| EU MiCAR | Complete evidence packs per settlement window; NCA-inspectable; 7-year retention |
| UK FCA | Approved-person obligations; FeeMarketOracle; AnchorWallet; EthereumAnchorContract governance |
| MAS PS-N02 | TRON audit trails; ForensicLedger continuity; robust operational controls |
| US FinCEN 31 CFR 1010 | Bitcoin anchor records; AnchorRateLimit documentation; reporting threshold monitoring |

### 16.4 The nine state codes — compact form

| Code | Name | Practitioner action |
|---|---|---|
| 0 | REJECTED | Open CASE_OPEN; investigate; re-submit if transient |
| 1 | ACCEPTED | Monitor for confirmation; CASE_OPEN if still pending after 90s |
| 2 | PENDING_EXTERNAL | Monitor; CASE_OPEN if no progress after 30 min |
| 3 | CONFIRMED | Record in shift log; verify observer_cosign=true for Ethereum |
| 4 | REVERTED | CASE_ELEVATED immediately; notify Sovereign Auditor; hold corridors |
| 5 | STUCK | CASE_ELEVATED; prepare Sovereign Intervention dossier |
| 6 | RECOVERING | Monitor; do not submit new operations on same record |
| 7 | RECOVERED | Verify co-signature; include in evidence pack; retain gap record |
| 8 | ESCALATED | Do not modify; monitor Sentinel case for instruction |

### 16.5 Sovereign evidence conditions — compact form

A record is sovereign evidence only when ALL of the following are true:

1. korechain_id (or module primary key) is populated.
2. nchor_tx_id is populated with a valid KoreChain anchor transaction reference.
3. nchor_pending=false.
4. LICK signature (HMAC-SHA256/RSA-4096) is valid on the original submission body.
5. ecorded_at timestamp is within NTP-synchronised sovereign clock tolerance (drift < 100 ms).
6. observer_cosign=true (Ethereum records only).
7. Sovereign Auditor co-signature present on recovery attestation (recovered records only).

### 16.6 SLO quick reference

| SLO type | Threshold | Breach response |
|---|---|---|
| Write SLO | 90 seconds | CASE_OPEN; escalate to Engineer if not resolved in 15 min |
| Batch compaction SLO | 300 seconds | CASE_ELEVATED; notify Engineer immediately; Sovereign Auditor if not resolved in 30 min |
| Fee oracle freshness (Ethereum) | 5 minutes | Flag stale; check fallback; CASE_OPEN; Engineer in 5 min if stale > 5 min |
| Fee oracle freshness (TRON) | 2 minutes | Flag stale; CASE_OPEN; Engineer immediately |
| Bitcoin mempool age | 60 minutes | CASE_OPEN; Engineer on-call for RBF consideration |
| Ethereum contract lag | 20 minutes | CASE_OPEN; Engineer on-call in 15 min if unresolved |
| TRON re-org | ReorgWindow depth | CASE_ELEVATED; Sovereign Auditor immediately; corridor hold within 5 min |
| Wallet reserve floor | Any chain | CASE_OPEN; treasury alert; halt anchor submissions on affected chain |

### 16.7 KoreChain anchoring interval and retention — quick reference

| Parameter | Value |
|---|---|
| KoreChain anchoring interval | Every 15 minutes |
| Evidence retention period | 7 years from creation |
| LICK specification | HMAC-SHA256/RSA-4096 |
| Bond of Honour character | Continuous and absolute |


## 17. Adapter Technical Reference

### 17.1 Bitcoin OP_RETURN payload format

The BitcoinOpReturn payload is a hex-encoded 80-byte structure. The first 8 bytes are the Kore Nation protocol magic bytes, followed by 32 bytes of the LICK-signed SHA-256 hash of the compaction batch, followed by 8 bytes of the batch epoch timestamp (Unix seconds, big-endian), followed by 16 bytes of the corridor identifier (UTF-8 padded), followed by 16 bytes reserved for future use.

| Field | Offset | Length | Description |
|---|---|---|---|
| Protocol magic | 0 | 8 bytes | Kore Nation OP_RETURN magic identifier |
| Batch hash (LICK) | 8 | 32 bytes | HMAC-SHA256/RSA-4096 signed hash of compaction batch |
| Epoch timestamp | 40 | 8 bytes | Unix seconds, big-endian, of the anchor submission timestamp |
| Corridor ID | 48 | 16 bytes | UTF-8 corridor identifier, zero-padded |
| Reserved | 64 | 16 bytes | Reserved for future protocol extension |

The Practitioner must be able to interpret a BitcoinOpReturn payload and identify the batch hash, timestamp, and corridor reference for forensic verification. When querying a Bitcoin anchor transaction for evidence purposes, the Practitioner extracts the OP_RETURN output via:

`
korecli external-anchors bitcoin decode-opreturn \
  --txid <bitcoin_txid> \
  --corridor corridor:production:external-anchors \
  --persona  \
  --out ./evidence/opreturn-<txid>.json
`

### 17.2 Ethereum anchor contract interface

The EthereumAnchorContract exposes the following ABI surface to the anchor adapter:

| Method | Signature | Description |
|---|---|---|
| commitRoot | commitRoot(bytes32 batchRoot, uint256 epochTimestamp, bytes32 corridorId) | Commits a compaction batch root to the contract |
| getRoot | getRoot(uint256 epochTimestamp) | Returns the committed root for a given epoch |
| verifyRecord | erifyRecord(bytes32 recordHash, uint256 epochTimestamp, bytes32[] calldata proof) | Verifies a single record against its Merkle proof |

The emitted event RootCommitted(bytes32 indexed batchRoot, uint256 indexed epochTimestamp, address indexed signer) is the primary evidence event. The ExternalChainObserver captures and co-signs this event; the observer_cosign=true field on the anchor record confirms this capture.

The Practitioner queries the contract state via:

`
korecli external-anchors ethereum query-contract \
  --corridor corridor:production:external-anchors \
  --epoch <epoch_timestamp> \
  --persona  \
  --out ./evidence/eth-contract-epoch-<epoch_timestamp>.json
`

For evidence retrieval purposes, the Practitioner may also request the Merkle proof for a specific record:

`
korecli external-anchors ethereum get-proof \
  --corridor corridor:production:external-anchors \
  --record-id <record_id> \
  --persona  \
  --out ./evidence/eth-proof-<record_id>.json
`

The proof bundle — comprising the getRoot result, the erifyRecord proof, and the RootCommitted event data — forms the Ethereum evidence artefact for a given record.

### 17.3 TRON anchor transaction format

A TronAnchorTx is a standard TRON TRX transfer transaction with the anchor payload embedded in the transaction's data field. The data field carries a hex-encoded structure:

| Field | Offset | Length | Description |
|---|---|---|---|
| Protocol magic | 0 | 4 bytes | Kore Nation TRON protocol magic |
| Batch hash (LICK) | 4 | 32 bytes | HMAC-SHA256/RSA-4096 signed hash of compaction batch |
| Epoch timestamp | 36 | 8 bytes | Unix seconds, big-endian |
| Corridor ID | 44 | 16 bytes | UTF-8 corridor identifier, zero-padded |
| Reserved | 60 | 4 bytes | Reserved |

The total data field length is 64 bytes. The Practitioner decodes a TronAnchorTx for evidence purposes via:

`
korecli external-anchors tron decode-tx \
  --txid <tron_txid> \
  --corridor corridor:production:external-anchors \
  --persona  \
  --out ./evidence/tron-tx-<txid>.json
`

### 17.4 KoreChain compaction batch structure

The KoreChain compaction batch is the root artefact linking internal KoreChain records to external chain anchors. Every batch has the following fields:

| Field | Type | Description |
|---|---|---|
| atch_id | UUID | Unique batch identifier |
| atch_root | bytes32 | Merkle root of all records in the batch |
| atch_epoch | Unix timestamp | Time of batch compaction |
| corridor_id | string | Corridor identifier |
| ecord_count | integer | Number of records in the batch |
| ecords | array | Array of record IDs included in the batch |
| itcoin_anchor_txid | string or null | Bitcoin TXID if anchored on Bitcoin |
| ethereum_anchor_txid | string or null | Ethereum TXID if anchored on Ethereum |
| 	ron_anchor_txid | string or null | TRON TXID if anchored on TRON |
| korechain_anchor_txid | string | KoreChain anchor transaction reference (always populated) |
| lick_signature | string | HMAC-SHA256/RSA-4096 signature over the batch record |
| nchored_at | ISO 8601 timestamp | Time of KoreChain anchor confirmation |

The Practitioner retrieves a batch by ID for evidence purposes:

`
korecli external-anchors batch \
  --get \
  --batch-id <batch_id> \
  --corridor corridor:production:external-anchors \
  --persona  \
  --out ./evidence/batch-<batch_id>.json
`


## 18. Bond of Honour in the External Anchors Context

The Bond of Honour governs the Practitioner's conduct in all anchoring operations. The following statements constitute the Practitioner's Bond articulation for the External Anchors context. The Practitioner recites these obligations at the opening of each shift and records the recitation in the shift log.

**I hold credential KN-P-DLT-EA and operate under the Bond of Honour of the Kore Nation.**

**I will submit no anchor record that I know or believe to be false, fabricated, or incomplete.**

**I will not modify evidence records to conceal an error or a breach. Where a record is incorrect, I will document the error, open a Sentinel case, and seek Sovereign Auditor direction.**

**I will not invoke the EvidenceRecoveryKit without Sovereign Auditor co-signature, regardless of the urgency of the situation.**

**I will escalate every CASE_ELEVATED to the Sovereign Auditor immediately, including when the cause of the breach implicates a senior colleague or a direct instruction from above.**

**I will retain all evidence artefacts for seven years and will not delete any artefact without Sovereign Auditor sign-off and documented justification.**

**I will report any observed Bond of Honour infraction to the Bond Court without delay, including infractions by personnel holding credentials superior to my own.**

**The Kore Nation's commitment to immutable, attributable, and regulatorily defensible settlement records is sovereign and absolute. My conduct under this credential is a sovereign act. I accept this obligation in full.**

The Bond obligation is not suspended during examinations, laboratory exercises, or sandbox operations. A candidate who fabricates evidence or falsifies an anchor record in a laboratory context has committed a Bond infraction and is subject to Bond Court proceedings regardless of the training context.


## 19. Revision History

| Version | Date | Author | Summary |
|---|---|---|---|
| 1.0 | Initial issue | Academy Registrar | First issue for KN-CM-DLT-EA-P-001 cohort |
| 1.1 | Subsequent revision | Academy Registrar | Expanded operational procedures; added regulatory obligations table; added failure-mode matrix |
| 1.2 | Current | Academy Registrar | Added examination preparation guide; worked scenarios; reference cards; adapter technical reference; Bond of Honour articulation |

This handbook is subject to revision at any time. The holder is responsible for ensuring they are reading the current version. The current version is identified by the ersion field in the syllabus artefact ( 1-syllabus.md). Older versions are archived and may not reflect current sovereign doctrine or regulatory obligations.


## Appendix A: korecli Command Quick Reference

The following command patterns are the canonical forms used throughout this handbook. The Practitioner is expected to recall each command structure from memory in examination conditions.

| Operation | Canonical command pattern |
|---|---|
| Health check (all modules) | korecli external-anchors health --module <module> --corridor <corridor> --check <checks> --persona <persona> --out <file> |
| SLO summary | korecli external-anchors slo --corridor <corridor> --window <window> --persona <persona> --out <file> |
| Wallet balance | korecli external-anchors wallet --chain <chain> --check balance[,energy] --persona <persona> --out <file> |
| Open Sentinel case | korecli sentinel case --open --type CASE_OPEN|CASE_ELEVATED --corridor <corridor> --records <records> --description <description> --persona <persona> |
| View open cases | korecli sentinel cases --corridor <corridor> --state CASE_OPEN,CASE_ELEVATED --persona <persona> |
| Re-queue pending record | korecli external-anchors anchor --requeue --record-id <id> --persona <persona> --out <file> |
| Flag record field | korecli external-anchors record --flag <field>=<value> --records <records> --case <case_id> --persona <persona> |
| Corridor hold | korecli external-anchors corridor --hold --corridor <corridor> --reason <reason> --persona <persona> |
| Evidence snapshot | korecli external-anchors evidence-snapshot --corridor <corridor> --records <records> --case <case_id> --persona <persona> --out <file> |
| Evidence completeness check | korecli external-anchors evidence-check --corridor <corridor> --window <window_id> --persona <persona> --out <file> |
| Batch retrieval | korecli external-anchors batch --get --batch-id <id> --corridor <corridor> --persona <persona> --out <file> |
| Bitcoin OP_RETURN decode | korecli external-anchors bitcoin decode-opreturn --txid <txid> --corridor <corridor> --persona <persona> --out <file> |
| Ethereum contract query | korecli external-anchors ethereum query-contract --corridor <corridor> --epoch <timestamp> --persona <persona> --out <file> |
| Ethereum Merkle proof | korecli external-anchors ethereum get-proof --corridor <corridor> --record-id <id> --persona <persona> --out <file> |
| TRON transaction decode | korecli external-anchors tron decode-tx --txid <txid> --corridor <corridor> --persona <persona> --out <file> |
| Registry query | GET /v1/external-anchors/korechain/registry (read-only; authenticated with LICK persona token) |
| Record query (with fields) | korecli external-anchors record --corridor <corridor> --records <range> --field <fields> --persona <persona> |
| EvidenceRecoveryKit invocation | korecli external-anchors recover --corridor <corridor> --records <records> --case <case_id> --sovereign-auditor-cosig <cosig_token> --persona <persona> |

All command outputs must be written to the designated evidence directory and retained for 7 years. All commands are executed under a LICK-signed persona context and produce LICK-signed output records. The persona $OPERATOR_PERSONA must hold entitlement:external-anchors:practitioner for the target corridor or the command will be refused at the gateway.


## Appendix B: Glossary Supplement

| Term | Definition |
|---|---|
| Bond Court | The Kore Nation's sovereign tribunal for Bond of Honour infractions |
| Corridor Chamber | The sovereign body that ratifies corridor assignments and ChainSelectionMatrix entries |
| LICK | Lock-In Cryptographic Key — the HMAC-SHA256/RSA-4096 signing regime for all KoreChain records |
| NCA | National Competent Authority (EU MiCAR designation) |
| NTP | Network Time Protocol — the time synchronisation standard for sovereign clock alignment |
| RBF | Replace-By-Fee — Bitcoin mempool mechanism for replacing a stuck transaction with a higher-fee version |
| Sentinel | The Kore Nation's operational case management and alerting system |
| Sovereign Auditor | The Kore Nation officer holding audit authority over all sovereign evidence and corridor operations |
| Staked energy | TRON network resource (bandwidth and energy) consumed when executing transactions |
| Academy Registrar | The Kore Nation officer responsible for credential issuance, renewal, and deregistration |
| Corridor | A named context within the KoreChain system that groups related settlement operations |
| Persona | A named operational identity within KoreChain carrying specific entitlements |
| Compaction | The process of batching individual KoreChain records into a Merkle tree and anchoring the root externally |
