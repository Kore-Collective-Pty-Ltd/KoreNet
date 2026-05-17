# KoreChain-DLT — External Anchors — Architect (KN-X-DLT-EA) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT External Anchors Architect credential (`KN-X-DLT-EA`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Architect tier.

The handbook covers the anchor modules — KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), TRON adapter — and the sovereign doctrine that binds them. At the Architect tier, the candidate is expected not merely to operate within these modules but to design, specify, review, and ratify the infrastructure that hosts them. Every concept is anchored to a named subsystem; every architectural claim is referenced to production code or a sovereign standard; every design decision must survive Board, regulator, and sovereign-auditor scrutiny.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists; Architecture Decision Records appear in their canonical sovereign format.

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the External Anchors corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

At the Architect tier, the obligation runs deeper. The Architect does not merely operate sovereign infrastructure; the Architect designs it. A design decision made at this tier persists in production for years, constrains every operator who follows, and is inspected by regulators who have no sympathy for post-hoc rationalisation. The Architect must be able to defend every structural choice against the sovereign doctrine from the moment of ratification.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination, in design review, or in production.

### 3.2 The External Anchors track

The External Anchors track: *Anchor KoreChain roots to Bitcoin, Ethereum, TRON, and recover evidence.*

Its anchor modules are KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), TRON adapter. Its governing concepts include `ExternalAnchorPayload`, `ConfirmationDepth`, `FeeMarketOracle`, `ReorgWindow`, `BitcoinOpReturn`, `EthereumAnchorContract`, `TronAnchorTx`, `AnchorWallet`, `EvidenceRecoveryKit`, `AnchorRateLimit`, `ExternalChainObserver`, `ForensicLedger`, `ChainSelectionMatrix`, `SovereignBudgetBook`, and `CrossChainBridgePosture`. Its regulatory anchors are: FATF Rec 15 (New Technologies); EU MiCAR (Markets in Crypto-Assets Regulation); UK FCA Cryptoasset Financial Promotions Regime; MAS PS-N02 (Singapore) DPT guidelines; US FinCEN 31 CFR 1010 (MSB obligations).

The Bond of Honour operates continuously across all corridor activities. KoreChain anchors every write operation within 15 minutes; the sovereign evidence SLO is 90 seconds for write operations and 300 seconds for batch compactions. LICK signatures use HMAC-SHA256 and RSA-4096. All evidence is retained for a minimum of seven years under sovereign doctrine.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **ExternalAnchorPayload mishandling.** Chain-specific payload embedding a KoreChain root. Incorrect handling produces evidence gaps that survive as Board findings.
- **ConfirmationDepth mishandling.** Sovereign confirmation depth per external chain. Incorrect handling produces evidence gaps that survive as Board findings.
- **FeeMarketOracle mishandling.** Oracle producing dynamic fee bids per chain. Incorrect handling produces evidence gaps that survive as Board findings.
- **ReorgWindow mishandling.** Maximum allowed depth for reorganisation tolerance. Incorrect handling produces evidence gaps that survive as Board findings.
- **BitcoinOpReturn mishandling.** OP_RETURN commitment embedding the KoreChain root. Incorrect handling produces evidence gaps that survive as Board findings.
- **EthereumAnchorContract mishandling.** Smart contract holding committed roots with governance. Incorrect handling produces evidence gaps that survive as Board findings.
- **Connector topology failure.** Incorrectly designed connector topology causes single points of failure in external chain access, breaking the sovereign evidence continuity obligation.
- **Trust hierarchy collapse.** Insufficiently specified trust boundaries between KoreChain and external adapters create verification gaps that regulators identify as systemic control failures.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. FATF Rec 15 (New Technologies)
2. EU MiCAR (Markets in Crypto-Assets Regulation)
3. UK FCA Cryptoasset Financial Promotions Regime
4. MAS PS-N02 (Singapore) DPT guidelines
5. US FinCEN 31 CFR 1010 (MSB obligations)

The Architect tier requires the ability to specify compliance architecture — not merely to recite which standards apply, but to design the infrastructure decisions, data-flow controls, and evidence pathways that satisfy each standard. At this tier, regulatory compliance is an input to design, not a post-deployment annotation.

### 3.5 The Architect's design mandate

The Architect's mandate within the External Anchors track encompasses:

1. **System design of external anchor infrastructure.** Specifying connector topology, registry architecture, and trust boundary placement from first principles.
2. **Architecture Decision Records (ADRs).** Authoring, ratifying, and maintaining ADRs that document every structural choice with its context, alternatives considered, and sovereign rationale.
3. **Cross-chain integration patterns.** Specifying how KoreChain communicates with Bitcoin, Ethereum, and TRON adapters in a manner that preserves sovereignty, atomicity, and evidence integrity.
4. **Sovereignty boundary design.** Defining where the Kore Nation's trust perimeter begins and ends with respect to external chains and their finality guarantees.
5. **Disaster recovery for external anchor loss.** Designing and testing recovery procedures for scenarios in which an external chain becomes temporarily or permanently unavailable.
6. **Capacity planning.** Specifying throughput envelopes, fee budgets, and rate limits that the sovereign treasury can sustain without evidence gaps.
7. **Compliance architecture for cross-chain regulatory requirements.** Mapping each regulatory anchor to the infrastructure features that satisfy it and documenting that mapping in an inspectable form.

## 4. Module Deep-Dives — Architect Perspective

### 4.1 KoreChain — Architect Perspective

#### 4.1.1 Purpose and charter

`KoreChain` is the sovereign control surface within the External Anchors track responsible for producing and anchoring the chain-specific payload that carries a KoreChain root to an external chain. Its charter is to make `ExternalAnchorPayload` and related corridor evidence attributable, reviewable, and governable within the posture: *"External chain adapter topology and custody."*

Every production action on `KoreChain` is LICK-signed (HMAC-SHA256/RSA-4096), timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Architect design decisions for KoreChain

The Architect specifies three classes of decision for the KoreChain module:

**Topology decisions.** The KoreChain anchor service must be deployed in a topology that eliminates single points of failure while preserving the sequential ordering of anchor transactions required by `ExternalAnchorPayload` integrity. The canonical topology uses a primary anchor node with a hot-standby, both subscribing to the same anchor queue. Failover is automatic; the secondary does not produce new anchors concurrently with the primary. The Architect documents this in ADR-002.

**Trust boundary decisions.** KoreChain establishes the sovereign root; all external adapters receive the root via the `ExternalAnchorPayload` structure. The Architect must specify that no external adapter may modify the root payload after it is signed by KoreChain. The trust boundary is: KoreChain signs and emits; external adapters consume and attest; KoreChain validates attestations. Any deviation from this asymmetry is a sovereignty breach.

**Capacity decisions.** The KoreChain anchor service operates at a rate determined by the `AnchorRateLimit` parameter, which the Architect sets in the `SovereignBudgetBook`. The Architect specifies the rate limit as a function of the sovereign treasury's fee budget per chain, the expected `FeeMarketOracle` volatility, and the minimum evidence SLO. Rate limits must be reviewed whenever the fee market on any connected external chain exhibits sustained volatility exceeding 50% week-on-week.

#### 4.1.3 Subsystems and named components

| Component | Role | Architect specification point |
|---|---|---|
| `ExternalAnchorPayload` | Chain-specific payload embedding a KoreChain root | Payload schema version, signing key family, chain discriminator |
| `ConfirmationDepth` | Sovereign confirmation depth per external chain | Minimum depth per chain; re-org window alignment |
| `FeeMarketOracle` | Oracle producing dynamic fee bids per chain | Oracle source, staleness threshold, fallback strategy |
| `ReorgWindow` | Maximum allowed depth for reorganisation tolerance | Window by chain; overlap with `ConfirmationDepth` |
| `BitcoinOpReturn` | OP_RETURN commitment embedding the KoreChain root | Script version, data length constraints, UTXO management |
| `EthereumAnchorContract` | Smart contract holding committed roots with governance | Contract address, upgrade governance, event schema |
| `TronAnchorTx` | TRON transaction carrying anchor payload with governance | Transaction type, energy parameters, TRC20 interaction |

#### 4.1.4 Trust boundary specification

The KoreChain trust boundary is defined as follows:

1. **Inside the boundary.** KoreChain signing keys; KoreChain state machine; the `ExternalAnchorPayload` constructor; the `AnchorRateLimit` enforcer; the `SovereignBudgetBook` ledger.
2. **At the boundary.** The gateway LICK verification surface; the corridor entitlement check; the outbound anchor queue.
3. **Outside the boundary.** Bitcoin mempool; Ethereum mempool; TRON network; external RPC endpoints; block explorers used for forensic retrieval.

The Architect must specify that all components outside the boundary are treated as untrusted inputs. Attestations from external chains are verified against the KoreChain root before being accepted as sovereign evidence. No external chain's finality is accepted without a corresponding `ConfirmationDepth` check against the sovereign-specified minimum depth.

#### 4.1.5 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `payload_version` | smallint | ExternalAnchorPayload schema version | 7 years |
| `chain_discriminator` | varchar(16) | Target external chain identifier | 7 years |

#### 4.1.6 Sovereign API surfaces

- `GET /v1/external-anchors/korechain/status`
- `GET /v1/external-anchors/korechain/evidence/{id}`
- `POST /v1/external-anchors/korechain/review`
- `POST /v1/external-anchors/korechain/attest`
- `POST /v1/external-anchors/korechain/anchor`
- `GET /v1/external-anchors/korechain/trust-boundary/status`
- `POST /v1/external-anchors/korechain/capacity/review`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.7 Disaster recovery design for KoreChain

The KoreChain module's disaster recovery posture addresses three scenarios:

**Scenario DR-K-01: Primary anchor node failure.** The hot-standby activates within 30 seconds. The Architect specifies that the hot-standby must have replicated the last 100 anchor queue entries before it may produce new anchors. Evidence continuity is preserved; the SLO clock continues.

**Scenario DR-K-02: Anchor queue backlog.** When the anchor queue depth exceeds 500 pending entries, the Architect specifies automatic rate limiting via `AnchorRateLimit`, notification to the sovereign treasury, and a compaction review within 4 hours.

**Scenario DR-K-03: KoreChain network partition.** If KoreChain itself becomes unavailable, all write operations are suspended. The Architect specifies that the corridor enters a sovereign hold state; no new `ExternalAnchorPayload` operations are accepted; pending operations are preserved in the evidence queue for up to 72 hours pending restoration.


### 4.2 Bitcoin Adapter (Nethereum/NBitcoin variants) — Architect Perspective

#### 4.2.1 Purpose and charter

`Bitcoin adapter (Nethereum/NBitcoin variants)` is the sovereign control surface within the External Anchors track responsible for translating KoreChain roots into Bitcoin `OP_RETURN` commitments. Its charter is to make `ConfirmationDepth` and related corridor evidence attributable, reviewable, and governable within the posture: *"Anchor transaction lifecycle — submit, confirm, prove."*

The Bitcoin adapter occupies a uniquely constrained design space: Bitcoin's script language is intentionally limited; `OP_RETURN` outputs are non-standard by historical convention; fee markets are volatile; re-org risk is managed through `ConfirmationDepth`. Every architectural choice the Architect makes for this adapter must account for these constraints.

#### 4.2.2 Architect design decisions for Bitcoin adapter

**Connector topology.** The Bitcoin adapter connects to the Bitcoin network via one or more sovereign-controlled full nodes. The Architect specifies that the adapter must not rely on third-party RPC endpoints as its primary connectivity surface — these are permissible as a fallback only. The primary path is: Kore-operated Bitcoin full node → adapter → `BitcoinOpReturn` constructor → UTXO manager → broadcast. The fallback path is: trusted third-party node (countersigned in the `CrossChainBridgePosture` document) → adapter.

**`ConfirmationDepth` specification.** The Architect specifies the sovereign confirmation depth for Bitcoin as a function of the asset class being anchored. The `ChainSelectionMatrix` governs which asset classes may be anchored to Bitcoin and at what minimum depth. The canonical minimum for settlement-class anchors is six confirmations; for forensic-only anchors, three confirmations are permissible under a documented waiver.

**UTXO management and `AnchorWallet` custody.** The `AnchorWallet` for Bitcoin is a threshold-custody wallet. The Architect specifies the signing quorum (minimum 3-of-5 for production wallets), the key storage topology (hardware security modules in geographically separated locations), and the UTXO consolidation strategy that prevents the wallet from becoming unable to fund anchor transactions during high-fee periods.

**`FeeMarketOracle` integration.** The Bitcoin adapter queries the `FeeMarketOracle` before constructing each anchor transaction. The Architect specifies the fee tier (sat/vByte) the oracle must target: the sovereign treasury sets a maximum bid per transaction; the oracle must not exceed this without a treasury override. When the fee market exceeds the maximum bid for more than 30 minutes, the Architect specifies that the adapter enters a fee-hold state and queues transactions for submission when the market normalises.

#### 4.2.3 Trust boundary specification

The Bitcoin adapter trust boundary distinguishes:

1. **Sovereign components.** The adapter process itself; the LICK verification layer; the `AnchorWallet` signing quorum; the `ConfirmationDepth` checker; the `ForensicLedger` indexer.
2. **Semi-trusted components.** Kore-operated Bitcoin full nodes — trusted for connectivity but validated against the `ReorgWindow` discipline; the `FeeMarketOracle` — trusted for fee data but capped by the sovereign budget envelope.
3. **Untrusted components.** Third-party block explorers; external mempool APIs; counterparty RPC endpoints. Data from these sources is used only for forensic retrieval via the `EvidenceRecoveryKit`, never as the basis for sovereign state transitions.

#### 4.2.4 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `bitcoin_adapter_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `btc_txid` | varchar(64) | Bitcoin transaction ID of OP_RETURN commitment | 7 years |
| `confirmation_count` | smallint | Confirmed blocks at last check | 7 years |
| `fee_sat_vbyte` | numeric(12,2) | Fee paid in sat/vByte | 7 years |

#### 4.2.5 Sovereign API surfaces

- `GET /v1/external-anchors/bitcoin-adapter/status`
- `GET /v1/external-anchors/bitcoin-adapter/evidence/{id}`
- `POST /v1/external-anchors/bitcoin-adapter/review`
- `POST /v1/external-anchors/bitcoin-adapter/attest`
- `POST /v1/external-anchors/bitcoin-adapter/anchor`
- `GET /v1/external-anchors/bitcoin-adapter/confirmation/{btc_txid}`
- `GET /v1/external-anchors/bitcoin-adapter/fee-market/current`

#### 4.2.6 Disaster recovery design for Bitcoin adapter

**Scenario DR-B-01: Bitcoin full node unavailable.** The adapter switches to the secondary full node within 60 seconds. The Architect specifies that no anchor transaction is broadcast until connectivity to at least one sovereign-controlled node is restored. Third-party nodes are used for read-only forensic retrieval only.

**Scenario DR-B-02: `AnchorWallet` signing quorum failure.** If fewer than three signing key-holders are reachable, the adapter suspends anchor transaction construction. The Architect specifies that pending `ExternalAnchorPayload` operations are preserved in the evidence queue; Sentinel opens `CASE_ELEVATED`; the sovereign treasury is notified.

**Scenario DR-B-03: Bitcoin mempool congestion exceeding budget.** When the `FeeMarketOracle` reports fees above the sovereign budget ceiling for more than four hours, the Architect specifies that the adapter invokes the fee-hold protocol and notifies the Corridor Chamber. The Chamber may authorise a temporary budget increase via a countersigned treasury override.


### 4.3 Ethereum Adapter (Nethereum) — Architect Perspective

#### 4.3.1 Purpose and charter

`Ethereum adapter (Nethereum)` is the sovereign control surface within the External Anchors track responsible for committing KoreChain roots to the `EthereumAnchorContract` deployed on the Ethereum mainnet. Its charter is to make `FeeMarketOracle` and related corridor evidence attributable, reviewable, and governable within the posture: *"Fee market posture and sovereign budget envelope."*

Ethereum's EIP-1559 fee mechanism introduces a base fee that changes block by block, creating a more complex budgeting environment than Bitcoin's simpler mempool model. The `FeeMarketOracle` designed for the Ethereum adapter must account for base fee, priority fee, and EIP-4844 blob fee where applicable.

#### 4.3.2 Architect design decisions for Ethereum adapter

**`EthereumAnchorContract` governance architecture.** The Architect specifies the smart contract's governance model. The contract must implement an owner/upgrader role restricted to the sovereign multi-sig controlled by the Kore Nation Board. Contract upgrade proposals require a 48-hour timelock and 3-of-5 quorum from the Sovereign Architecture Board. Events emitted by the contract are the primary evidence source for attestation; the Architect specifies that event schemas are versioned and backward-compatible.

**`FeeMarketOracle` design.** The oracle aggregates fee estimates from at least three sources: a Kore-operated Ethereum execution client, a sovereign-selected mempool API, and the EIP-1559 base fee from the last ten blocks. The Architect specifies the staleness threshold (120 seconds) beyond which the oracle's output is treated as stale and the adapter enters a fee-hold state. The priority fee cap is set by the `SovereignBudgetBook`.

**`ExternalChainObserver` deployment.** The Architect specifies that the Ethereum adapter deploys at least one `ExternalChainObserver` — an independent process that subscribes to Ethereum events and co-signs confirmations independently of the primary adapter path. The observer's signature is required before any `EthereumAnchorContract` attestation is accepted as sovereign evidence. This design eliminates the single-point-of-failure risk in the confirmation path.

**`ReorgWindow` specification.** The Architect specifies a minimum reorg window of 32 blocks for Ethereum mainnet, aligned with the finality checkpoint cadence under proof-of-stake. Operations confirmed before the checkpoint are treated as provisionally confirmed; final confirmation is recorded only after checkpoint finalisation.

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `ethereum_adapter_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `eth_txhash` | varchar(66) | Ethereum transaction hash | 7 years |
| `block_number` | bigint | Block number of inclusion | 7 years |
| `checkpoint_finalised` | boolean | True if included in a finalised checkpoint | 7 years |
| `base_fee_gwei` | numeric(18,9) | EIP-1559 base fee at submission | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/external-anchors/ethereum-adapter/status`
- `GET /v1/external-anchors/ethereum-adapter/evidence/{id}`
- `POST /v1/external-anchors/ethereum-adapter/review`
- `POST /v1/external-anchors/ethereum-adapter/attest`
- `POST /v1/external-anchors/ethereum-adapter/anchor`
- `GET /v1/external-anchors/ethereum-adapter/fee-market/current`
- `GET /v1/external-anchors/ethereum-adapter/contract/status`

#### 4.3.5 Disaster recovery design for Ethereum adapter

**Scenario DR-E-01: `EthereumAnchorContract` upgrade failure.** If a contract upgrade fails mid-execution, the Architect specifies that the timelock is not advanced and the prior contract version remains active. The upgrade dossier is preserved; Sentinel opens `CASE_ELEVATED`; the Sovereign Architecture Board convenes within 24 hours.

**Scenario DR-E-02: Ethereum checkpoint stall.** If the Ethereum network fails to produce a finality checkpoint for more than 6.4 minutes (two epoch slots), the adapter suspends final confirmation updates. Provisional confirmations are retained; the SLO clock is paused under a documented checkpoint-stall waiver.

**Scenario DR-E-03: `FeeMarketOracle` staleness.** When oracle data exceeds the 120-second staleness threshold, the adapter suspends new anchor submissions. Pending submissions are queued; the Architect specifies a maximum queue depth of 50 transactions before the corridor enters sovereign hold state.


### 4.4 TRON Adapter — Architect Perspective

#### 4.4.1 Purpose and charter

`TRON adapter` is the sovereign control surface within the External Anchors track responsible for committing KoreChain roots to the TRON network via `TronAnchorTx`. Its charter is to make `ReorgWindow` and related corridor evidence attributable, reviewable, and governable within the posture: *"Re-org tolerance and confirmation depth discipline."*

TRON's delegated proof-of-stake consensus model produces blocks approximately every three seconds, creating a high-throughput anchoring environment. However, TRON's shorter block time does not eliminate re-org risk; the `ReorgWindow` for TRON is calibrated separately from Bitcoin and Ethereum.

#### 4.4.2 Architect design decisions for TRON adapter

**`TronAnchorTx` construction.** The Architect specifies that TRON anchor transactions embed the KoreChain root in the `data` field of a TRX transfer transaction, using a sovereign-specified encoding scheme documented in the `CrossChainBridgePosture`. The encoding is versioned; the `ExternalAnchorPayload` schema version is the discriminator.

**Energy and bandwidth management.** TRON transactions consume energy and bandwidth resources from the `AnchorWallet`. The Architect specifies the staking strategy: a portion of the wallet's TRX balance is staked for energy and bandwidth to avoid per-transaction burn costs. The `SovereignBudgetBook` records the staked amounts and the weekly energy consumption rate.

**`ReorgWindow` specification.** The Architect specifies a minimum reorg window of 27 blocks for TRON mainnet, aligned with the Super Representative voting cycle. Operations confirmed before 27 blocks are treated as provisional; final confirmation is recorded only after 27 blocks have accumulated.

**`ForensicLedger` design.** The TRON adapter maintains a `ForensicLedger` that indexes every `TronAnchorTx` by the KoreChain root it carries, the block number, and the confirmation count at each checkpoint. The Architect specifies that the `ForensicLedger` is replicated to a sovereign-controlled secondary storage with a maximum replication lag of 60 seconds.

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
| `block_height` | bigint | Block height at inclusion | 7 years |
| `reorg_window_cleared` | boolean | True if confirmation depth exceeds ReorgWindow | 7 years |
| `energy_consumed` | bigint | Energy units consumed | 7 years |

#### 4.4.4 Sovereign API surfaces

- `GET /v1/external-anchors/tron-adapter/status`
- `GET /v1/external-anchors/tron-adapter/evidence/{id}`
- `POST /v1/external-anchors/tron-adapter/review`
- `POST /v1/external-anchors/tron-adapter/attest`
- `POST /v1/external-anchors/tron-adapter/anchor`
- `GET /v1/external-anchors/tron-adapter/forensic-ledger/query`
- `GET /v1/external-anchors/tron-adapter/energy/status`

#### 4.4.5 Disaster recovery design for TRON adapter

**Scenario DR-T-01: TRON Super Representative outage.** If more than one-third of Super Representatives are offline and block production stalls, the adapter suspends anchor submissions. The Architect specifies that queued transactions are preserved and resubmitted automatically when block production resumes, with the `ReorgWindow` clock restarted.

**Scenario DR-T-02: `AnchorWallet` energy depletion.** If the staked energy balance falls below the threshold required for 24 hours of operation, the adapter emits a treasury alert. The Architect specifies that the treasury has 8 hours to respond before the adapter enters sovereign hold state.

**Scenario DR-T-03: `ForensicLedger` replication failure.** If the `ForensicLedger` replication lag exceeds 300 seconds, Sentinel opens a `CASE_ELEVATED`. The Architect specifies that no new TRON anchor attestations are accepted as final until replication is restored and the ledger is verified consistent.


## 5. Architecture Patterns

### 5.1 External Anchor Topology Variants

The Architect selects from three canonical topology variants, documented as recognised patterns in the sovereign architecture registry.

#### 5.1.1 Pattern T-1: Single-adapter, single-chain

A single external adapter connects KoreChain to a single external chain. This pattern is suitable for pilot corridors or low-volume asset classes. The Architect must document the absence of redundancy in the ADR and specify the compensating controls: a documented SLO degradation allowance, an extended `ReorgWindow`, and a monthly `EvidenceRecoveryKit` drill.

| Characteristic | Value |
|---|---|
| Adapters | 1 per chain |
| Redundancy | None at adapter layer |
| Fee routing | Single oracle path |
| DR capability | Manual failover only |
| Suitable for | Pilot; forensic-only anchors |

#### 5.1.2 Pattern T-2: Dual-adapter, active-passive

Two adapter instances are deployed per external chain: one active, one passive hot-standby. Failover is automatic and takes fewer than 30 seconds. This pattern is the sovereign default for production corridors. The `AnchorWallet` is shared between both instances via threshold custody; both instances see the same outbound anchor queue.

| Characteristic | Value |
|---|---|
| Adapters | 2 per chain (1 active, 1 passive) |
| Redundancy | Hot-standby at adapter layer |
| Fee routing | Shared `FeeMarketOracle` |
| DR capability | Automatic failover, 30-second RTO |
| Suitable for | Production settlement corridors |

#### 5.1.3 Pattern T-3: Multi-chain, federated registry

Multiple external chains are served by a federated adapter registry. Each adapter registers its capabilities, fee posture, and `ConfirmationDepth` policy in the `ChainSelectionMatrix`. The `ExternalAnchorPayload` constructor queries the registry to determine which chain to target for each asset class. This pattern is required for corridors that must satisfy multi-chain diversity requirements under FATF Rec 15 or EU MiCAR.

| Characteristic | Value |
|---|---|
| Adapters | 2+ per chain; centralised registry |
| Redundancy | Chain-level and adapter-level |
| Fee routing | Per-chain oracle with sovereign budget envelope |
| DR capability | Chain substitution on permanent unavailability |
| Suitable for | Multi-jurisdiction sovereign corridors |

### 5.2 Trust Hierarchy Design

The sovereign trust hierarchy for the External Anchors track is layered as follows:

**Layer 1 — Sovereign Root (KoreChain).** KoreChain is the ultimate arbiter of sovereign evidence. No external chain's finality overrides a KoreChain anchor. The KoreChain signing keys are the sovereign root of trust; they are stored in hardware security modules under the custody of the Board of Reliability.

**Layer 2 — Adapter Layer (Bitcoin, Ethereum, TRON adapters).** Each adapter inherits trust from KoreChain via the `ExternalAnchorPayload` it receives. Adapters are trusted to attest that they have submitted a payload to an external chain; they are not trusted to determine the meaning of that payload. The trust boundary is enforced by requiring each adapter to return an `anchor_tx_id` that can be independently verified against the external chain.

**Layer 3 — External Chain Layer.** Bitcoin, Ethereum, and TRON are treated as untrusted settlement substrates. Their finality guarantees are accepted only within the parameters specified by `ConfirmationDepth` and `ReorgWindow`. An external chain's longer-than-expected re-org does not invalidate the sovereign evidence; it triggers the `EvidenceRecoveryKit` procedure.

**Layer 4 — Observer Layer (`ExternalChainObserver`).** Independent observers co-sign confirmations from external chains. Their signatures provide additional attestation that the Architect can use to satisfy FATF Rec 15's independent verification requirement.

### 5.3 Cross-Chain Integration Patterns

#### 5.3.1 Sequential anchoring

KoreChain root is submitted to each external chain in sequence: Bitcoin first, then Ethereum, then TRON. Evidence is not considered complete until all three chains have confirmed. This pattern maximises evidence strength at the cost of latency.

#### 5.3.2 Parallel anchoring

KoreChain root is submitted to all external chains simultaneously. Evidence is considered complete when the chain with the fastest `ConfirmationDepth` responds. This pattern minimises latency but requires the Architect to specify which chain's confirmation is the sovereign reference for each asset class in the `ChainSelectionMatrix`.

#### 5.3.3 Selective anchoring governed by ChainSelectionMatrix

The `ChainSelectionMatrix` determines which chain or chains anchor each operation. The Architect defines the matrix entries; each entry specifies: asset class, primary chain, fallback chains, minimum confirmation depth, and the regulatory anchors driving the selection. This pattern is mandatory for multi-jurisdiction corridors.

### 5.4 Disaster Recovery Scenarios

#### 5.4.1 DR Scenario 1: External chain temporarily unavailable

**Trigger.** A connected external chain ceases producing blocks for more than 15 minutes.

**Architect's prescribed response.**

1. The adapter enters sovereign hold state; no new anchor submissions are attempted.
2. Pending operations are queued in the evidence queue with a maximum depth of 200 entries.
3. The `SovereignBudgetBook` notes the suspension window; fee accrual is paused.
4. The corridor SLO is suspended under a documented network-outage waiver.
5. When block production resumes, queued operations are resubmitted in order; the `ReorgWindow` clock restarts.

#### 5.4.2 DR Scenario 2: Attestation gap

**Trigger.** KoreChain detects that an `ExternalAnchorPayload` operation was submitted to an external chain but no confirmation was returned within twice the expected confirmation window.

**Architect's prescribed response.**

1. The adapter queries the external chain directly for the transaction status.
2. If the transaction is found, confirmation depth is checked against `ConfirmationDepth`; if met, evidence is accepted and recorded.
3. If the transaction is not found (dropped from mempool), the `ExternalAnchorPayload` is resubmitted with a fee bump.
4. If resubmission fails three times, Sentinel opens `CASE_ELEVATED` and the `EvidenceRecoveryKit` procedure is invoked.

#### 5.4.3 DR Scenario 3: Connector failure (adapter process crash)

**Trigger.** An adapter process terminates unexpectedly, with in-flight anchor operations at unknown state.

**Architect's prescribed response.**

1. The hot-standby adapter (Pattern T-2 or T-3) activates within 30 seconds.
2. The standby scans the evidence queue for operations with `anchor_pending=true` and no `anchor_tx_id`.
3. Each such operation is re-evaluated: if the transaction was already submitted before the crash, the standby queries the external chain to recover the `anchor_tx_id`; if not submitted, the standby resubmits.
4. The full recovery event is recorded in the `ForensicLedger` and anchored on KoreChain.
5. A post-incident review is conducted within 48 hours; findings are documented in the architectural incident register.

#### 5.4.4 DR Scenario 4: External chain permanently unavailable

**Trigger.** An external chain ceases operation or loses sovereign acceptability (e.g., regulatory prohibition).

**Architect's prescribed response.**

1. The Architect initiates a `ChainSelectionMatrix` review to identify a substitute chain for each affected asset class.
2. All pending `ExternalAnchorPayload` operations are marked `chain_deprecated=true`.
3. Historical evidence already anchored on the deprecated chain is preserved; `EvidenceRecoveryKit` procedures are updated to reflect the recovery path for deprecated-chain evidence.
4. The ADR documenting the original chain selection is superseded by a new ADR documenting the transition.
5. All affected regulatory anchors are notified via the compliance architecture report.


## 6. Architecture Decision Records

Architecture Decision Records (ADRs) are the sovereign instrument by which the Architect documents structural choices. Each ADR is LICK-signed, anchored on KoreChain, and retained for the life of the credential plus seven years. The following three ADRs serve as canonical examples for the External Anchors Architect credential.

### 6.1 ADR-001: External Anchor Trust Model

**ADR identifier.** ADR-EA-001

**Status.** Accepted

**Date.** Current academic year

**Deciders.** Sovereign Architecture Board; Bond of Honour attested

**Context.** The External Anchors track requires a trust model that governs how KoreChain interacts with Bitcoin, Ethereum, and TRON. Without a formally specified trust model, individual adapter implementations risk introducing inconsistent trust assumptions, creating evidence gaps that survive Board inspection.

**Decision.** The trust model is asymmetric and hierarchical. KoreChain is the sovereign root; external chains are untrusted settlement substrates; adapters are trusted only to attest submission and return an `anchor_tx_id`. External chain finality is accepted only within the parameters specified by `ConfirmationDepth` and `ReorgWindow`. No external chain's state machine may override a KoreChain anchor.

**Alternatives considered.**

1. *Symmetric trust model.* Each chain's finality is accepted on its own terms without a KoreChain root override. Rejected: this would allow an external chain's re-org to invalidate sovereign evidence, which is doctrinally unacceptable.
2. *No trust model (ad hoc per adapter).* Each adapter implements its own trust assumptions. Rejected: this produces inconsistent evidence quality across chains and fails Board inspection.

**Consequences.**

- All adapters must implement `ConfirmationDepth` validation before reporting final confirmation.
- The `EvidenceRecoveryKit` must be able to reconstruct sovereign evidence from KoreChain alone, without relying on external chain RPC endpoints.
- The `ExternalChainObserver` is a required component, not an optional enhancement.

**Compliance mapping.** FATF Rec 15 (independent verification); EU MiCAR (audit trail integrity); US FinCEN 31 CFR 1010 (evidence preservation).

---

### 6.2 ADR-002: Connector Deployment Topology

**ADR identifier.** ADR-EA-002

**Status.** Accepted

**Date.** Current academic year

**Deciders.** Sovereign Architecture Board; Bond of Honour attested

**Context.** Each external adapter may be deployed in one of three topologies (T-1 through T-3, as specified in Section 5.1). A production corridor requires explicit selection and documentation of the topology, including the rationale and the DR consequences of the choice.

**Decision.** Production corridors use Pattern T-2 (dual-adapter, active-passive) as the sovereign default. Corridors serving multi-jurisdiction regulatory requirements additionally implement Pattern T-3 federated registry for chain diversity. Pattern T-1 is permissible only for pilot corridors with documented SLO degradation allowances.

**Alternatives considered.**

1. *Pattern T-1 for all corridors.* Minimum infrastructure cost. Rejected: single-point-of-failure topology is incompatible with the 90-second SLO and the evidence continuity obligation.
2. *Pattern T-3 for all corridors.* Maximum redundancy. Rejected: operational complexity exceeds the risk profile for single-jurisdiction corridors; the federated registry adds governance overhead that is only justified at scale.

**Consequences.**

- All production corridor deployments require a hot-standby adapter with 30-second automatic failover.
- The deployment specification document must include the failover test procedure and the last verified failover result.
- The `ChainSelectionMatrix` is a required artefact for any corridor deploying Pattern T-3.

**Compliance mapping.** UK FCA Cryptoasset Financial Promotions Regime (operational resilience); MAS PS-N02 (business continuity); EU MiCAR (operational risk controls).

---

### 6.3 ADR-003: Registry Architecture for ExternalAnchorPayload

**ADR identifier.** ADR-EA-003

**Status.** Accepted

**Date.** Current academic year

**Deciders.** Sovereign Architecture Board; Bond of Honour attested

**Context.** The `ExternalAnchorPayload` schema must be versioned and registered in a sovereign registry so that forensic retrieval tools can decode historical payloads without knowledge of the version in effect at the time of anchoring. Without a versioned registry, payloads produced under a superseded schema may become undecodable, creating evidence gaps.

**Decision.** All `ExternalAnchorPayload` schema versions are registered in the sovereign schema registry. Each version entry records: version number, schema definition, effective date, supersession date (if applicable), and a KoreChain anchor of the registration event. The `chain_discriminator` field in the data model carries the schema version at the time of payload construction. The `EvidenceRecoveryKit` must be updated within 24 hours of any schema version supersession to ensure backward-compatible decoding.

**Alternatives considered.**

1. *Implicit versioning via payload structure.* The decoder infers the version from payload contents. Rejected: ambiguous payloads under this scheme produce inconsistent forensic outputs; Board inspection would be unreliable.
2. *Single schema, no versioning.* The payload schema never changes. Rejected: the External Anchors track must evolve with external chain protocol changes; a permanently frozen schema would eventually produce invalid transactions.

**Consequences.**

- The schema registry is a sovereign infrastructure component; its availability is subject to the same SLO as KoreChain itself.
- Every `EvidenceRecoveryKit` must include the full schema version history from the registry.
- Schema upgrades require an ADR supersession and a Board ratification.

**Compliance mapping.** FATF Rec 15 (evidence legibility over time); EU MiCAR (record keeping); MAS PS-N02 (audit trail standards).


## 7. Compliance Architecture

### 7.1 FATF Rec 15 (New Technologies) — Architecture obligations

The Architect must design infrastructure satisfying the following FATF Rec 15 obligations:

1. **Independent verification pathway.** The `ExternalChainObserver` provides an independent confirmation path that satisfies FATF's requirement for multiple evidence sources. The Architect must ensure the observer is operationally independent of the primary adapter (separate process, separate network path, separate signing key).
2. **Evidence legibility.** The `ForensicLedger` must be structured so that a FATF-qualified auditor can reconstruct the anchor history for any asset class without sovereign operator assistance.
3. **Risk-based monitoring.** The `AnchorRateLimit` and `SovereignBudgetBook` together constitute the risk-based monitoring system. The Architect documents the risk thresholds and the escalation path in the compliance architecture report.

### 7.2 EU MiCAR (Markets in Crypto-Assets Regulation) — Architecture obligations

1. **Audit trail completeness.** Every `ExternalAnchorPayload` operation must produce a record with `anchor_tx_id` populated. Records with `anchor_pending=true` beyond the SLO trigger automatic escalation; the Architect designs the escalation path into the infrastructure.
2. **Operational resilience.** The dual-adapter topology (Pattern T-2) is the architectural instrument satisfying MiCAR's operational resilience requirement. The Architect documents the failover test schedule (minimum quarterly) in the compliance architecture report.
3. **Third-party oversight.** The `ExternalChainObserver` satisfies MiCAR's third-party oversight provision when configured with an operationally independent key and reporting path.

### 7.3 UK FCA Cryptoasset Financial Promotions Regime — Architecture obligations

1. **Evidence production on demand.** The evidence retrieval API endpoints must be accessible to authorised regulators within the response window (72 hours as specified in the regulatory escalation procedure). The Architect designs the API access control to permit regulator-designated read-only principals.
2. **Record integrity.** The LICK signature (HMAC-SHA256/RSA-4096) on every evidence record is the architectural mechanism satisfying FCA record integrity requirements.

### 7.4 MAS PS-N02 (Singapore) DPT Guidelines — Architecture obligations

1. **Business continuity.** Pattern T-2 topology and the DR procedures in Section 5.4 together constitute the business continuity architecture. The Architect documents the Recovery Time Objective (30 seconds for adapter failover) and the Recovery Point Objective (zero lost anchors, as guaranteed by the evidence queue).
2. **Key management.** The `AnchorWallet` threshold custody and the LICK key family management together constitute the key management architecture. The Architect documents key rotation schedules (annual for RSA-4096 signing keys) and the procedure for emergency key revocation.

### 7.5 US FinCEN 31 CFR 1010 (MSB obligations) — Architecture obligations

1. **Transaction record retention.** The data model retention period of seven years satisfies FinCEN's five-year minimum with a two-year buffer. The Architect specifies that retention is applied to all fields, not only to the top-level record.
2. **Suspicious activity reporting infrastructure.** The Sentinel case system serves as the SAR preparation infrastructure. When a `CASE_ELEVATED` involves a pattern consistent with suspicious activity, the Architect must ensure that the case dossier is in a form that satisfies FinCEN SAR filing requirements.


## 8. Architect Role Obligations

The following table specifies the Architect's mandatory obligations under the External Anchors Architect credential. Each obligation is anchored to a sovereign pillar and a regulatory anchor.

| Obligation | Sovereign Pillar | Regulatory Anchor | Artefact Required |
|---|---|---|---|
| Specify and document the trust hierarchy for each adapter | External chain adapter topology and custody | FATF Rec 15 | Signed trust boundary specification |
| Author and ratify all ADRs for topology, registry, and trust model | All pillars | All anchors | Ratified ADRs on KoreChain |
| Design and document the DR procedure for each DR scenario | Recovery under external network stress | MAS PS-N02; UK FCA | Signed DR runbook |
| Specify `ConfirmationDepth` and `ReorgWindow` values per chain | Re-org tolerance and confirmation depth discipline | FATF Rec 15; EU MiCAR | Signed chain configuration document |
| Design the `ForensicLedger` schema and replication topology | Chain-specific forensics and evidence retrieval | FATF Rec 15; US FinCEN | Signed forensic architecture document |
| Produce the compliance architecture report | All pillars | All anchors | Signed compliance architecture report |
| Review connector integration design before production deployment | Anchor transaction lifecycle — submit, confirm, prove | EU MiCAR; MAS PS-N02 | Signed integration review record |
| Specify `SovereignBudgetBook` parameters and review schedule | Fee market posture and sovereign budget envelope | US FinCEN; EU MiCAR | Signed budget specification |
| Conduct capacity planning review annually or on material change | Fee market posture and sovereign budget envelope | All anchors | Signed capacity review |
| Maintain the `ChainSelectionMatrix` and review on corridor change | External chain adapter topology and custody | FATF Rec 15; EU MiCAR | Ratified matrix on KoreChain |
| Produce `EvidenceRecoveryKit` and update on schema change | Chain-specific forensics and evidence retrieval | All anchors | Signed recovery kit on KoreChain |


## 9. Failure-Mode-to-Design-Remedy Matrix

The following matrix maps each doctrinal failure mode to the specific architectural design remedy that prevents or mitigates it. The Architect uses this matrix as a design checklist.

| Failure Mode | Root Cause | Design Remedy | Governing Concept |
|---|---|---|---|
| `ExternalAnchorPayload` schema corruption | Schema not versioned; decoder cannot parse historical record | Schema registry with backward-compatible versioning (ADR-003) | `ExternalAnchorPayload`; schema registry |
| Confirmation never returned | External chain dropped transaction; no resubmit logic | Fee-bump resubmission with three-attempt limit; `EvidenceRecoveryKit` on failure | `ConfirmationDepth`; `EvidenceRecoveryKit` |
| `FeeMarketOracle` staleness causes over-bidding | Oracle source unreliable; no staleness check | Multi-source oracle with 120-second staleness threshold; fallback to last-valid value plus 10% | `FeeMarketOracle`; `SovereignBudgetBook` |
| Re-org invalidates confirmed evidence | `ReorgWindow` too short for chain's observed re-org depth | Per-chain `ReorgWindow` specification in `ChainSelectionMatrix`; checkpoint finalisation tracking | `ReorgWindow`; `ChainSelectionMatrix` |
| `BitcoinOpReturn` undecodable | OP_RETURN script version mismatch; UTXO dust | Script version in `ExternalAnchorPayload`; UTXO minimum enforced in `AnchorWallet` | `BitcoinOpReturn`; `AnchorWallet` |
| `EthereumAnchorContract` event not emitted | Revert due to gas limit; contract at wrong address | Gas estimation with 20% buffer; contract address in sovereign registry; event schema in ADR | `EthereumAnchorContract`; ADR-003 |
| `TronAnchorTx` energy exhaustion | Staking balance insufficient; peak demand | Energy buffer threshold; treasury alert at 24-hour remaining reserve | `TronAnchorTx`; `AnchorWallet` |
| `AnchorWallet` signing quorum failure | Key-holder unreachable; hardware security module offline | Geographic distribution of HSMs; emergency contact protocol; quorum reduction procedure | `AnchorWallet`; ADR-002 |
| Evidence gap during adapter failover | In-flight transactions at unknown state when adapter crashes | Hot-standby scans evidence queue; recovers `anchor_tx_id` from external chain; forensic ledger entry | `EvidenceRecoveryKit`; `ForensicLedger` |
| `ForensicLedger` replication lag | Secondary storage unreachable; network partition | Replication monitoring with 300-second threshold; Sentinel alert; hold on new final confirmations | `ForensicLedger`; `ExternalChainObserver` |
| `AnchorRateLimit` exceeded | Volume spike beyond sovereign budget envelope | Rate limit enforced in adapter; excess operations queued; treasury notified | `AnchorRateLimit`; `SovereignBudgetBook` |
| `ChainSelectionMatrix` stale | Corridor change without matrix update | Matrix update required before corridor change is ratified; ADR supersession required | `ChainSelectionMatrix`; ADR-002 |
| `CrossChainBridgePosture` undocumented | Third-party bridge used without posture review | Every third-party bridge requires a `CrossChainBridgePosture` document ratified by the Sovereign Architecture Board | `CrossChainBridgePosture`; ADR-001 |


## 10. Concept Dictionary

### 10.1 `ExternalAnchorPayload`

**Definition.** Chain-specific payload embedding a KoreChain root.

**Doctrinal anchor.** `ExternalAnchorPayload` satisfies the pillar *'External chain adapter topology and custody.'*. At the Architect tier the candidate evaluates the sovereign meaning of this concept, designs the infrastructure that constructs and validates it, and can defend every design decision in a Board examination.

**Architect obligation.** The Architect specifies the payload schema, the schema version registry, and the chain discriminator scheme. Every design choice must be documented in ADR-003.

**Common misreading.** `ExternalAnchorPayload` is sometimes treated as a simple byte array. It is a versioned, signed, chain-discriminated structure; its schema version determines how it is decoded by the `EvidenceRecoveryKit`.

### 10.2 `ConfirmationDepth`

**Definition.** Sovereign confirmation depth per external chain.

**Doctrinal anchor.** `ConfirmationDepth` satisfies the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'*. At the Architect tier the candidate specifies the confirmation depth for each chain in the `ChainSelectionMatrix` and justifies the values against the observed re-org depth history for each chain.

**Architect obligation.** The Architect documents the per-chain confirmation depth values, the evidence basis for each value, and the review cadence in the compliance architecture report.

**Common misreading.** Candidates sometimes treat confirmation depth as a fixed constant. It is chain-specific and must be reviewed when chain protocol parameters change.

### 10.3 `FeeMarketOracle`

**Definition.** Oracle producing dynamic fee bids per chain.

**Doctrinal anchor.** `FeeMarketOracle` satisfies the pillar *'Fee market posture and sovereign budget envelope.'*. At the Architect tier the candidate designs the oracle's source aggregation, staleness detection, and fallback strategy.

**Architect obligation.** The Architect specifies the oracle design in the capacity planning review and ensures that the maximum fee bid is capped by the `SovereignBudgetBook`.

### 10.4 `ReorgWindow`

**Definition.** Maximum allowed depth for reorganisation tolerance.

**Doctrinal anchor.** `ReorgWindow` satisfies the pillar *'Re-org tolerance and confirmation depth discipline.'*. At the Architect tier the candidate designs the re-org detection mechanism, specifies the window per chain, and designs the response procedure when a re-org occurs within the window.

**Architect obligation.** The `ReorgWindow` values are recorded in the `ChainSelectionMatrix` and must be consistent with `ConfirmationDepth` values. A re-org deeper than `ReorgWindow` triggers the `EvidenceRecoveryKit` procedure.

### 10.5 `BitcoinOpReturn`

**Definition.** OP_RETURN commitment embedding the KoreChain root.

**Doctrinal anchor.** `BitcoinOpReturn` satisfies the pillar *'Chain-specific forensics and evidence retrieval.'*. At the Architect tier the candidate specifies the OP_RETURN script construction, the data encoding scheme, and the UTXO management strategy.

**Architect obligation.** The Architect documents the OP_RETURN encoding scheme in the `CrossChainBridgePosture` for Bitcoin and ensures that the `EvidenceRecoveryKit` can decode historical OP_RETURN payloads under all schema versions.

### 10.6 `EthereumAnchorContract`

**Definition.** Smart contract holding committed roots with governance.

**Doctrinal anchor.** `EthereumAnchorContract` satisfies the pillar *'Recovery under external network stress.'*. At the Architect tier the candidate specifies the contract governance model, the upgrade procedure, and the event schema.

**Architect obligation.** The contract address, ABI, and governance parameters are recorded in ADR-001. Any proposed upgrade requires a new ADR entry and Board ratification.

### 10.7 `TronAnchorTx`

**Definition.** TRON transaction carrying anchor payload with governance.

**Doctrinal anchor.** `TronAnchorTx` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*. At the Architect tier the candidate specifies the transaction type, data encoding, and energy management strategy.

**Architect obligation.** The `TronAnchorTx` construction parameters are documented in the `CrossChainBridgePosture` for TRON and reviewed annually against TRON protocol changes.

### 10.8 `AnchorWallet`

**Definition.** Threshold-custody wallet funding external anchors.

**Doctrinal anchor.** `AnchorWallet` satisfies the pillar *'External chain adapter topology and custody.'*. At the Architect tier the candidate specifies the signing quorum, the HSM placement, the UTXO (Bitcoin) and energy/bandwidth (TRON) management strategy.

**Architect obligation.** The `AnchorWallet` specification is documented in the trust boundary document (ADR-001) and reviewed on any change to the custody quorum or HSM topology.

### 10.9 `EvidenceRecoveryKit`

**Definition.** Runbook for reconstructing anchor evidence from raw chain data.

**Doctrinal anchor.** `EvidenceRecoveryKit` satisfies the pillar *'Fee market posture and sovereign budget envelope.'*. At the Architect tier the candidate designs the recovery kit: it must be able to reconstruct sovereign evidence from KoreChain alone, from an external chain alone (when the KoreChain record is corrupt), or from both in combination.

**Architect obligation.** The `EvidenceRecoveryKit` is a live document. The Architect updates it within 24 hours of any schema version supersession or chain configuration change. Quarterly drills must be recorded in the compliance architecture report.

### 10.10 `AnchorRateLimit`

**Definition.** Sovereign-budget rate limit on anchor transactions.

**Doctrinal anchor.** `AnchorRateLimit` satisfies the pillar *'Re-org tolerance and confirmation depth discipline.'*. At the Architect tier the candidate specifies the rate limit as a function of the sovereign treasury's fee budget and the expected throughput of the corridor.

**Architect obligation.** The rate limit values are recorded in the `SovereignBudgetBook` and reviewed quarterly. Temporary overrides require countersignature from the sovereign treasury.

### 10.11 `ExternalChainObserver`

**Definition.** Independent external observer co-signing confirmations.

**Doctrinal anchor.** `ExternalChainObserver` satisfies the pillar *'Chain-specific forensics and evidence retrieval.'*. At the Architect tier the candidate designs the observer's operational independence: separate process, separate network path, separate signing key, separate reporting chain.

**Architect obligation.** The observer specification is documented in the trust boundary document. The Architect ensures that the observer's co-signature is required — not optional — for final confirmation of any settlement-class anchor.

### 10.12 `ForensicLedger`

**Definition.** Ledger indexing external anchor transactions per root.

**Doctrinal anchor.** `ForensicLedger` satisfies the pillar *'Chain-specific forensics and evidence retrieval.'*. At the Architect tier the candidate specifies the ledger schema, the replication topology, and the query interface required by the `EvidenceRecoveryKit`.

### 10.13 `ChainSelectionMatrix`

**Definition.** Matrix governing which chain anchors which asset class.

**Doctrinal anchor.** `ChainSelectionMatrix` satisfies the pillar *'External chain adapter topology and custody.'*. At the Architect tier the candidate authors and maintains the matrix as a ratified document on KoreChain.

### 10.14 `SovereignBudgetBook`

**Definition.** Sovereign treasury book tracking anchor costs.

**Doctrinal anchor.** `SovereignBudgetBook` satisfies the pillar *'Anchor transaction lifecycle — submit, confirm, prove.'*. At the Architect tier the candidate specifies the budget envelope per chain, the review cadence, and the escalation path when costs exceed threshold.

### 10.15 `CrossChainBridgePosture`

**Definition.** Posture document describing bridge relationships with each external chain.

**Doctrinal anchor.** `CrossChainBridgePosture` satisfies the pillar *'Fee market posture and sovereign budget envelope.'*. At the Architect tier the candidate authors a posture document for each external chain, covering the trust model, the encoding scheme, the governance contacts, and the regulatory mapping.


## 11. Regulatory Framework — Architect Application

### 11.1 FATF Rec 15 (New Technologies)

The Kore Nation is obligated under FATF Rec 15 to maintain sovereign evidence of every operation. The Architect's compliance obligation is to design infrastructure that makes this evidence independently verifiable and available on demand. The `ExternalChainObserver` is the primary architectural instrument satisfying FATF's independent verification requirement. The `ForensicLedger` satisfies the audit trail requirement. The `EvidenceRecoveryKit` satisfies the post-incident reconstruction requirement.

### 11.2 EU MiCAR (Markets in Crypto-Assets Regulation)

The Architect's MiCAR obligation is to design infrastructure that satisfies MiCAR's operational resilience, audit trail completeness, and third-party oversight requirements. Pattern T-2 topology satisfies operational resilience. The data model with seven-year retention satisfies audit trail completeness. The `ExternalChainObserver` satisfies third-party oversight.

### 11.3 UK FCA Cryptoasset Financial Promotions Regime

The Architect's FCA obligation is to design infrastructure with regulator-accessible evidence retrieval and LICK-signed record integrity. The evidence retrieval API endpoints must be accessible to authorised regulators within 72 hours. The LICK signature (HMAC-SHA256/RSA-4096) is the record integrity mechanism.

### 11.4 MAS PS-N02 (Singapore) DPT Guidelines

The Architect's MAS obligation is to design business continuity architecture and key management architecture that satisfy MAS PS-N02. The DR procedures in Section 5.4 constitute the business continuity architecture. The `AnchorWallet` threshold custody and the LICK key family rotation policy constitute the key management architecture.

### 11.5 US FinCEN 31 CFR 1010 (MSB Obligations)

The Architect's FinCEN obligation is to design a seven-year retention architecture and a suspicious activity monitoring infrastructure. The data model retention policy and the `SovereignBudgetBook` anomaly detection together satisfy these obligations.


## 12. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 25% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 40% | Architecture exercises, ADR production, design reviews |
| Viva / case defence | 35% | Oral defence of design decisions against sovereign doctrine |

- Pass threshold: **72%** aggregate.
- Distinction threshold: **88%** aggregate.
- All mandatory evidence artefacts must be submitted before marking is finalised.
- Appeals: Academy Registrar within 10 working days of result issue.

### 12.1 Mandatory evidence artefacts

1. A ratified ADR on the trust model for the External Anchors track.
2. A signed trust boundary specification for at least one module.
3. A capacity planning review with `SovereignBudgetBook` parameters.
4. A compliance architecture report mapping each regulatory anchor to design features.
5. An `EvidenceRecoveryKit` for at least one external chain.
6. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 12.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history demonstrating active architectural work on the External Anchors corridor; at least one new or revised ADR; evidence that the `ChainSelectionMatrix` and `SovereignBudgetBook` have been reviewed within the past 12 months; no unresolved Honour breach.


## 13. Closing Statement

The External Anchors Architect credential establishes the sovereign floor for correct design of the track's real infrastructure, regulatory anchors, and evidence surfaces. The holder is examined on attributable architectural understanding — not on decorative familiarity with concepts — and is expected to preserve that standard in every design decision for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, the ability to design, specify, review, and defend the infrastructure of `ExternalAnchorPayload`, `ConfirmationDepth`, `FeeMarketOracle`, and the full track architecture as described in this handbook. The design decisions the Architect makes are sovereign instruments; their quality is the credential.

*End of handbook.*
