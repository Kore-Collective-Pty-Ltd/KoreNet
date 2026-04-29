# KoreChain-DLT — External Anchors — Engineer (KN-E-DLT-EA) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT External Anchors Engineer credential (`KN-E-DLT-EA`, reference `KN-CM-DLT-EA-E-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Engineer tier, covering both conceptual mastery and the implementation skills required to deploy, monitor, and maintain external anchor connectors in a production-equivalent environment.

The handbook covers the anchor modules — KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), TRON adapter — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every implementation example references a production surface; every claim is traceable to a sovereign standard or to the production codebase. The handbook is the examiner's marking reference and the candidate's study text throughout the ten-week programme.

The Engineer tier requires more than conceptual literacy. It requires that candidates understand how to implement external anchor connector components, apply adapter patterns across heterogeneous external chains, deploy registry services, integrate monitoring, handle replay-safe event consumption from external anchor events, implement circuit-breaker patterns for external chain connectivity, execute integration tests with mock external chains, maintain deployment pipelines for anchor connectors, and reason about the performance implications of external anchor latency within sovereign SLO constraints.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

---

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Engineers working on this corridor carry these pillars not as guiding principles but as binding operational obligations. Every connector component, every deployment pipeline, every monitoring integration, and every test fixture must be justifiable against at least one of the seven pillars. A component that serves no pillar has no sovereign warrant and must not be deployed.

---

## 3. Doctrinal Context

### 3.1 Why the handbook is authored from the production codebase

The Kore Nation operates the External Anchors corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that engineers understand, doctrinally, what they are implementing when they build components on this corridor: not merely which methods they call, but what sovereign obligations those components discharge.

This handbook is therefore authored from the production codebase, not from a synthetic abstraction of it. The concepts named here — `ExternalAnchorPayload`, `ConfirmationDepth`, `FeeMarketOracle`, `ReorgWindow`, `BitcoinOpReturn`, `EthereumAnchorContract`, `TronAnchorTx`, `AnchorWallet`, `EvidenceRecoveryKit`, `AnchorRateLimit` — are the names used in the production registry. The API surfaces are the surfaces documented in the production gateway specification. The data models are the canonical data models that the Board of Examiners and sovereign auditors use when inspecting evidence.

No deviation from the handbook's doctrine is acceptable in examination or in production. An engineer who builds a connector component that contradicts the data model defined in this handbook has introduced a sovereign evidence gap, regardless of whether that component compiles, passes unit tests, or satisfies a business requirement.

### 3.2 The External Anchors track and its engineering responsibilities

The External Anchors track: *Anchor KoreChain roots to Bitcoin, Ethereum, TRON, and recover evidence.*

Its anchor modules are KoreChain, Bitcoin adapter (Nethereum/NBitcoin variants), Ethereum adapter (Nethereum), TRON adapter. At the Engineer tier, the candidate is expected to understand each module not merely as a conceptual surface but as a deployable component with specific connector patterns, adapter interfaces, deployment topology requirements, and failure modes.

The track's engineering responsibilities are as follows.

The candidate designs and implements external anchor connectors that embed `ExternalAnchorPayload` records onto external chains within the sovereign evidence SLO. The SLO for write operations is 90 seconds from the moment the KoreChain state transition is recorded; the SLO for batch compactions is 300 seconds. Breach of either SLO must be surfaced to the monitoring layer and escalated via Sentinel.

The candidate implements the `FeeMarketOracle` integration to ensure that anchor transactions submitted to Ethereum maintain a current, dynamically computed fee bid. A stale fee bid causes transaction delay or failure; fee bid freshness is therefore a direct precondition of the evidence SLO.

The candidate implements `ConfirmationDepth` enforcement, ensuring that anchor transactions on Bitcoin are not considered confirmed — and evidence is not released — until the sovereign-mandated confirmation depth is reached. Premature confirmation acceptance is a pillar-2 violation.

The candidate implements `ReorgWindow` monitoring, ensuring that re-organisation events on TRON within the sovereign tolerance window are detected and the affected anchor evidence is flagged for re-verification.

The candidate deploys and maintains the `AnchorWallet` threshold-custody service, which manages the cryptographic key material used to sign anchor transactions on all three external chains. `AnchorWallet` custody is subject to LICK signing at floor HMAC-SHA256 and sovereign ceiling RSA-4096.

The candidate implements circuit-breaker patterns for external chain connectivity, ensuring that a degraded or unreachable external chain causes the corridor to fail-safe rather than fail-open, producing a documented degraded-state record rather than an unverifiable evidence gap.

### 3.3 Failure modes guarded against at the Engineer tier

The engineer tier is organised in part defensively, around the failure modes that have historically caused sovereign evidence gaps in the External Anchors corridor. Each failure mode has a named component or pattern that engineers are required to implement correctly.

**ExternalAnchorPayload mishandling.** An anchor connector that embeds an incorrectly structured `ExternalAnchorPayload` produces evidence that the KoreChain proof service cannot verify. The field `root_hash` must be the canonical Merkle root of the KoreChain block at the time of anchoring; `corridor_ref` must match the issuing corridor's entitlement scope; `anchor_schema_version` must be the version currently registered in the production schema registry. Any deviation produces a non-verifiable artefact.

**ConfirmationDepth premature release.** A connector that polls for transaction confirmation and releases evidence before the sovereign confirmation depth is reached produces evidence that a re-organisation event can invalidate retroactively. The `ConfirmationDepth` parameter is chain-specific: for Bitcoin it is set by the sovereign parameter store; for Ethereum it is enforced by the `EthereumAnchorContract` finalisation horizon; for TRON it is enforced by the `ReorgWindow` parameter.

**FeeMarketOracle staleness.** A connector that uses a cached fee bid older than the oracle refresh interval submits transactions at a fee level that may fall below the network floor, causing transactions to remain unconfirmed indefinitely. The `FeeMarketOracle` must be polled at a frequency no lower than the oracle-configured refresh rate; the resulting bid must be applied to the outgoing transaction within the oracle's validity window.

**Replay-unsafe event handling.** An anchor connector that does not implement idempotency on incoming KoreChain events will duplicate anchor transactions on re-delivery. Duplicate anchor transactions on Bitcoin waste sovereign budget (via the `AnchorRateLimit` mechanism); on Ethereum they cause duplicate root commitments to the `EthereumAnchorContract`; on TRON they produce duplicate `TronAnchorTx` records. Every event handler must carry a deduplication key derived from the KoreChain block root.

**AnchorWallet custody failure.** Loss of the `AnchorWallet` signing key causes the anchor connector to be unable to submit transactions on the affected chain. The threshold-custody model requires that no single key-holder can unilaterally sign; a quorum of key-holders must be available for the connector to operate. The engineer is responsible for ensuring that the key-rotation and quorum-reconstitution procedures are documented and tested.

**Circuit-breaker misconfiguration.** A connector with a misconfigured circuit breaker may open too quickly (causing unnecessary evidence SLO breaches) or not open at all (causing runaway retry storms that deplete `AnchorRateLimit` budget). The circuit-breaker thresholds must be calibrated against the chain-specific block time and the sovereign SLO.

### 3.4 Regulatory posture and engineering obligations

The track is anchored to the following sovereign standards, all of which impose engineering obligations.

**FATF Rec 15 (New Technologies).** Engineers must ensure that all anchor records are attributable to a natural or legal person identifiable by KoreID. The `persona_ref` field in every anchor record must reference a valid, current KoreID persona. The anchor connector must reject any operation whose LICK signature does not resolve to a current KoreID persona in the entitlement registry.

**EU MiCAR (Markets in Crypto-Assets Regulation).** Engineers must ensure that the anchor evidence package — the tuple of (`ExternalAnchorPayload`, on-chain transaction reference, `ConfirmationDepth` record, and `EvidenceRecoveryKit` instructions) — is sufficient to reconstruct the sovereign settlement record from raw chain data without reference to the KoreChain service. Dependence on KoreChain availability for evidence reconstruction is a MiCAR-exposure point.

**UK FCA Cryptoasset Financial Promotions Regime.** Engineers must ensure that the `FeeMarketOracle` does not accept fee bids from sources not approved in the corridor's onboarding dossier. Unapproved oracle sources are a governance risk that the FCA regime classifies as a material operational weakness.

**MAS PS-N02 (Singapore) DPT guidelines.** Engineers must ensure that `ReorgWindow` parameters are reviewed against the current network conditions for TRON and that any change to those parameters is recorded in the change-management ledger and re-attested before deployment.

**US FinCEN 31 CFR 1010 (MSB obligations).** Engineers must ensure that the seven-year retention obligation is enforced at the storage layer, not merely at the application layer. A connector that writes anchor records without enforcing retention metadata is not compliant with sovereign doctrine.

### 3.5 Bond of Honour obligations for engineers

The Bond of Honour is continuous and absolute. It covers every action taken by an engineer on the External Anchors corridor, including design decisions made offline, code changes made in development, configuration changes made in staging, and deployments made in production. An engineer who knowingly introduces a sovereign evidence gap — whether by implementing a connector incorrectly, disabling a monitoring alert, or deploying a change without completing the pre-deployment checklist — has incurred a Bond of Honour obligation.

Bond Court adjudication is available to any party injured by an engineer's action on this corridor. The engineer's credential record is a primary exhibit in any Bond Court proceeding. The holder of `KN-E-DLT-EA` is individually accountable for the sovereign posture of any production component they have deployed or modified.

---

## 4. Module Deep-Dives

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is the sovereign control surface within the External Anchors track responsible for chain-specific payload embedding a KoreChain root. Its charter is to make `ExternalAnchorPayload` and related corridor evidence attributable, reviewable, and governable within the posture:

> "External chain adapter topology and custody."

Every production action on `KoreChain` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **ExternalAnchorPayload service surface.** Chain-specific payload embedding a KoreChain root.
- **ConfirmationDepth service surface.** Sovereign confirmation depth per external chain.
- **FeeMarketOracle service surface.** Oracle producing dynamic fee bids per chain.
- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance.
- **BitcoinOpReturn service surface.** OP_RETURN commitment embedding the KoreChain root.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance.
- **EvidenceRecoveryKit service surface.** Runbook for reconstructing anchor evidence from raw chain data.
- **AnchorRateLimit service surface.** Sovereign-budget rate limit on anchor transactions.

#### 4.1.3 Canonical data model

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
| `root_hash` | varchar(128) | Canonical Merkle root of the anchored block | 7 years |
| `schema_version` | smallint | Payload schema version in the registry | 7 years |
| `lick_signature` | varchar(512) | LICK signature of the payload envelope | 7 years |

State code canonical values:

| state_code | Name | Meaning |
|---|---|---|
| 0 | REJECTED | Gateway refused the envelope |
| 1 | ACCEPTED | Envelope accepted; processing underway |
| 2 | ANCHORED | Anchor transaction confirmed on KoreChain |
| 3 | CONFIRMED | External chain confirmation depth met |
| 4 | COMPACTED | Evidence compacted into batch anchor |
| 9 | DISPUTED | Sentinel has opened a CASE_ELEVATED |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/external-anchors/korechain/status`
- `GET /v1/external-anchors/korechain/evidence/{id}`
- `POST /v1/external-anchors/korechain/review`
- `POST /v1/external-anchors/korechain/attest`
- `POST /v1/external-anchors/korechain/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 Engineering implementation: ExternalAnchorPayload connector pattern

The KoreChain anchor connector is responsible for subscribing to the KoreChain block event stream, constructing an `ExternalAnchorPayload` for each block root, and submitting the payload to the appropriate external chain adapter. The connector must be implemented as an idempotent event consumer: re-delivery of a block event must not produce a duplicate anchor transaction.

The canonical connector pattern is as follows.

```csharp
// Connector interface for an external anchor adapter
public interface IExternalAnchorConnector
{
    Task<AnchorSubmissionResult> SubmitAnchorAsync(
        ExternalAnchorPayload payload,
        CancellationToken cancellationToken);

    Task<AnchorConfirmationResult> PollConfirmationAsync(
        string externalTxId,
        CancellationToken cancellationToken);
}
```

The `ExternalAnchorPayload` type carries the following fields, matching the canonical data model.

```csharp
public record ExternalAnchorPayload(
    string KorechainId,
    string CorridorRef,
    string PersonaRef,
    string RootHash,
    int SchemaVersion,
    string LickSignature,
    DateTimeOffset RecordedAt);
```

The connector event handler must implement deduplication using the `KorechainId` as the idempotency key.

```csharp
public async Task HandleBlockEventAsync(
    KoreChainBlockEvent blockEvent,
    CancellationToken ct)
{
    // Idempotency check: skip if this block root has already been anchored
    if (await _deduplicationStore.ExistsAsync(blockEvent.BlockRoot, ct))
        return;

    var payload = BuildPayload(blockEvent);
    var result  = await _connector.SubmitAnchorAsync(payload, ct);

    await _deduplicationStore.RecordAsync(blockEvent.BlockRoot, result.ExternalTxId, ct);
    await _evidenceStore.WriteAsync(payload, result, ct);
}
```

#### 4.1.6 BitcoinOpReturn in engineering context

`BitcoinOpReturn` represents: *OP_RETURN commitment embedding the KoreChain root.*

At the Engineer tier, the candidate implements the Bitcoin adapter so that the `OP_RETURN` output carries the canonical `ExternalAnchorPayload` serialised as a 32-byte hash prefix followed by the schema version byte. The serialisation must be deterministic: re-serialisation of the same payload must produce the same bytes. The `BitcoinOpReturn` implementation must use the NBitcoin library and must not exceed the 80-byte OP_RETURN data limit.

```csharp
public byte[] SerialiseOpReturnData(ExternalAnchorPayload payload)
{
    // 32 bytes: root hash (hex-decoded)
    // 1 byte:  schema version
    // Up to 47 bytes: reserved for future corridor metadata
    var rootBytes    = Convert.FromHexString(payload.RootHash);
    var schemaBytes  = new[] { (byte)payload.SchemaVersion };
    return rootBytes.Concat(schemaBytes).ToArray();
}
```

#### 4.1.7 EvidenceRecoveryKit engineering responsibilities

`EvidenceRecoveryKit` represents: *Runbook for reconstructing anchor evidence from raw chain data.*

Engineers are responsible for maintaining the `EvidenceRecoveryKit` runbook for each external chain. The runbook must document, step by step, how a sovereign auditor can reconstruct the complete anchor evidence package from raw on-chain data without access to the KoreChain service. At minimum, the runbook must cover: how to locate the anchor transaction using only the block root hash and the chain explorer; how to verify the `ExternalAnchorPayload` schema; how to verify the LICK signature; and how to cross-reference the recovered evidence against the KoreChain audit trail.

---

### 4.2 Bitcoin adapter (Nethereum/NBitcoin variants)

#### 4.2.1 Purpose and charter

`Bitcoin adapter (Nethereum/NBitcoin variants)` is the sovereign control surface within the External Anchors track responsible for sovereign confirmation depth per external chain. Its charter is to make `ConfirmationDepth` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Anchor transaction lifecycle — submit, confirm, prove."

Every production action on `Bitcoin adapter (Nethereum/NBitcoin variants)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO. The adapter communicates with the Bitcoin network via NBitcoin and must tolerate network latency, mempool congestion, and block re-organisations within the `ReorgWindow` parameter.

#### 4.2.2 Subsystems and named components

- **ConfirmationDepth service surface.** Sovereign confirmation depth per external chain.
- **FeeMarketOracle service surface.** Oracle producing dynamic fee bids per chain.
- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance.
- **BitcoinOpReturn service surface.** OP_RETURN commitment embedding the KoreChain root.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance.
- **AnchorWallet service surface.** Threshold-custody wallet funding external anchors.
- **AnchorRateLimit service surface.** Sovereign-budget rate limit on anchor transactions.

#### 4.2.3 Canonical data model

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
| `btc_txid` | varchar(64) | Bitcoin transaction identifier | 7 years |
| `confirmation_count` | smallint | Current confirmation count | 7 years |
| `confirmation_depth_req` | smallint | Required confirmation depth | 7 years |
| `fee_sat_vbyte` | decimal(18,8) | Fee rate at submission in sat/vByte | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/external-anchors/bitcoin-adapter/status`
- `GET /v1/external-anchors/bitcoin-adapter/evidence/{id}`
- `POST /v1/external-anchors/bitcoin-adapter/review`
- `POST /v1/external-anchors/bitcoin-adapter/attest`
- `POST /v1/external-anchors/bitcoin-adapter/anchor`

#### 4.2.5 Engineering implementation: ConfirmationDepth enforcer

The `ConfirmationDepth` enforcer is a polling service that subscribes to Bitcoin block events and updates the confirmation count for each pending anchor transaction. It must not release the confirmation signal until `confirmation_count >= confirmation_depth_req`.

```csharp
public async Task<ConfirmationStatus> PollConfirmationAsync(
    string btcTxId,
    int requiredDepth,
    CancellationToken ct)
{
    var tx = await _bitcoinRpc.GetTransactionAsync(btcTxId, ct);
    if (tx is null)
        return ConfirmationStatus.NotFound;

    if (tx.Confirmations < requiredDepth)
        return ConfirmationStatus.Pending(tx.Confirmations, requiredDepth);

    return ConfirmationStatus.Confirmed(tx.Confirmations, tx.BlockHash);
}
```

The service must record each poll result in the adapter's audit table with a timestamp. If `confirmation_count` decrements (re-org event), the service must flag the record as `state_code=9` (DISPUTED) and open a Sentinel case.

#### 4.2.6 Engineering implementation: FeeMarketOracle integration

The `FeeMarketOracle` integration polls an approved fee estimation source at the oracle-configured refresh interval (not less than every 60 seconds for Bitcoin) and stores the result in an in-memory cache with an expiry equal to the refresh interval. The connector must not submit a transaction using a fee bid that has expired from the cache.

```csharp
public async Task<decimal> GetCurrentFeeRateAsync(CancellationToken ct)
{
    if (_cache.TryGetValue(CacheKey, out CachedFeeRate cached)
        && cached.ExpiresAt > DateTimeOffset.UtcNow)
    {
        return cached.SatPerVByte;
    }

    var fresh = await _oracleClient.QueryFeeEstimateAsync(ct);
    _cache.Set(CacheKey, new CachedFeeRate(fresh, DateTimeOffset.UtcNow.Add(_refreshInterval)));
    return fresh;
}
```

#### 4.2.7 AnchorRateLimit enforcement

`AnchorRateLimit` represents: *Sovereign-budget rate limit on anchor transactions.*

The Bitcoin adapter must enforce the `AnchorRateLimit` by maintaining a rolling window counter. Submission attempts that exceed the configured limit return a `429 Rate Limited` response and the attempt is logged with `state_code=0` (REJECTED). The rate limit is sovereign-budget protective: it prevents fee-storm attacks and runaway retry loops.

```csharp
public bool TryAcquireAnchorBudget(string corridorRef)
{
    var key = $"anchor_rate:{corridorRef}";
    return _rateLimiter.TryAcquire(key, _windowDuration, _maxPerWindow);
}
```

---

### 4.3 Ethereum adapter (Nethereum)

#### 4.3.1 Purpose and charter

`Ethereum adapter (Nethereum)` is the sovereign control surface within the External Anchors track responsible for oracle producing dynamic fee bids per chain. Its charter is to make `FeeMarketOracle` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Fee market posture and sovereign budget envelope."

The adapter communicates with the Ethereum network via Nethereum and must handle EIP-1559 fee markets, `EthereumAnchorContract` interactions, and the `TronAnchorTx` governance surface.

#### 4.3.2 Subsystems and named components

- **FeeMarketOracle service surface.** Oracle producing dynamic fee bids per chain.
- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance.
- **EthereumAnchorContract service surface.** Smart contract holding committed roots with governance.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance.
- **AnchorWallet service surface.** Threshold-custody wallet funding external anchors.
- **EvidenceRecoveryKit service surface.** Runbook for reconstructing anchor evidence from raw chain data.
- **ExternalChainObserver service surface.** Independent external observer co-signing confirmations.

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
| `eth_tx_hash` | varchar(66) | Ethereum transaction hash (0x-prefixed) | 7 years |
| `block_number` | bigint | Block number of confirmation | 7 years |
| `base_fee_gwei` | decimal(18,9) | EIP-1559 base fee at submission | 7 years |
| `max_fee_gwei` | decimal(18,9) | EIP-1559 max fee per gas bid | 7 years |
| `max_priority_fee_gwei` | decimal(18,9) | EIP-1559 max priority fee | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/external-anchors/ethereum-adapter/status`
- `GET /v1/external-anchors/ethereum-adapter/evidence/{id}`
- `POST /v1/external-anchors/ethereum-adapter/review`
- `POST /v1/external-anchors/ethereum-adapter/attest`
- `POST /v1/external-anchors/ethereum-adapter/anchor`

#### 4.3.5 Engineering implementation: EthereumAnchorContract connector

`EthereumAnchorContract` represents: *Smart contract holding committed roots with governance.*

The Ethereum adapter interacts with the `EthereumAnchorContract` via Nethereum. The contract's `commitRoot(bytes32 root, bytes32 corridorRef)` function records the KoreChain root on-chain. Engineers must implement the contract interaction so that: (a) the LICK-signed payload is verified before submission; (b) the transaction is submitted with EIP-1559 fee parameters sourced from the `FeeMarketOracle`; (c) the transaction receipt is verified for inclusion; and (d) the `confirmation_count` reaches the sovereign `ConfirmationDepth` before the evidence is released.

```csharp
public async Task<EthAnchorResult> CommitRootAsync(
    ExternalAnchorPayload payload,
    FeeMarketBid feeBid,
    CancellationToken ct)
{
    var rootBytes      = Convert.FromHexString(payload.RootHash);
    var corridorBytes  = Encoding.UTF8.GetBytes(payload.CorridorRef).PadRight(32);
    var tx             = await _contract.GetFunction("commitRoot")
        .SendTransactionAsync(
            _walletAddress,
            new HexBigInteger(feeBid.GasLimit),
            null,
            new HexBigInteger(0),
            rootBytes,
            corridorBytes);
    return new EthAnchorResult(tx, feeBid);
}
```

#### 4.3.6 EIP-1559 FeeMarketOracle implementation

The `FeeMarketOracle` for Ethereum must query the current base fee from the latest block header and apply a sovereign-configured multiplier to derive the `maxFeePerGas`. The `maxPriorityFeePerGas` is sourced from the oracle's priority-fee history and floored at the sovereign minimum.

```csharp
public async Task<FeeMarketBid> QueryFeeEstimateAsync(CancellationToken ct)
{
    var latestBlock  = await _web3.Eth.Blocks.GetBlockWithTransactionsByNumber
        .SendRequestAsync(BlockParameter.CreateLatest());
    var baseFee      = latestBlock.BaseFeePerGas.Value;
    var priorityFee  = await _web3.Eth.FeeHistory
        .SendRequestAsync(5, BlockParameter.CreateLatest(), new[] { 50.0 });

    var maxFee       = baseFee * _baseFeeMultiplier + priorityFee.Reward[^1][0];
    return new FeeMarketBid(maxFee, priorityFee.Reward[^1][0], _defaultGasLimit);
}
```

#### 4.3.7 TronAnchorTx governance surface

`TronAnchorTx` represents: *TRON transaction carrying anchor payload with governance.*

Within the Ethereum adapter, `TronAnchorTx` is the governance surface that tracks cross-chain anchor events originating from the TRON adapter. Engineers must implement an `ExternalChainObserver` subscription that receives TRON anchor confirmation events and correlates them with the Ethereum adapter's evidence records. The observer must enforce idempotency: a TRON confirmation event received more than once for the same `TronAnchorTx` must not produce duplicate correlation records.

---

### 4.4 TRON adapter

#### 4.4.1 Purpose and charter

`TRON adapter` is the sovereign control surface within the External Anchors track responsible for maximum allowed depth for reorganisation tolerance. Its charter is to make `ReorgWindow` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Re-org tolerance and confirmation depth discipline."

The adapter communicates with the TRON network and must handle the unique block-time characteristics of TRON (approximately 3 seconds per block), the TRON resource model (Energy and Bandwidth), and the governance requirements of `TronAnchorTx`.

#### 4.4.2 Subsystems and named components

- **ReorgWindow service surface.** Maximum allowed depth for reorganisation tolerance.
- **TronAnchorTx service surface.** TRON transaction carrying anchor payload with governance.
- **AnchorWallet service surface.** Threshold-custody wallet funding external anchors.
- **EvidenceRecoveryKit service surface.** Runbook for reconstructing anchor evidence from raw chain data.
- **ForensicLedger service surface.** Ledger of all external-chain forensic events.
- **ChainSelectionMatrix service surface.** Matrix governing which chain receives each anchor.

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
| `tron_txid` | varchar(64) | TRON transaction identifier | 7 years |
| `tron_block_num` | bigint | TRON block number of inclusion | 7 years |
| `reorg_window_depth` | smallint | Configured reorg window at submission | 7 years |
| `energy_consumed` | bigint | TRON Energy consumed by the transaction | 7 years |

#### 4.4.4 Sovereign API surfaces

- `GET /v1/external-anchors/tron-adapter/status`
- `GET /v1/external-anchors/tron-adapter/evidence/{id}`
- `POST /v1/external-anchors/tron-adapter/review`
- `POST /v1/external-anchors/tron-adapter/attest`
- `POST /v1/external-anchors/tron-adapter/anchor`

#### 4.4.5 Engineering implementation: ReorgWindow monitor

The `ReorgWindow` monitor subscribes to TRON block events and detects chain reorganisations. When the monitor detects that a previously confirmed block has been orphaned (its block number is now occupied by a different block hash), it flags all `TronAnchorTx` records confirmed in that block as `state_code=9` (DISPUTED) and opens a Sentinel `CASE_ELEVATED`.

```csharp
public async Task CheckForReorgAsync(
    long blockNumber,
    string expectedBlockHash,
    CancellationToken ct)
{
    var block = await _tronClient.GetBlockByNumberAsync(blockNumber, ct);
    if (block.BlockHash != expectedBlockHash)
    {
        await _sentinelService.OpenCaseAsync(
            $"tron-reorg:{blockNumber}",
            $"Block {blockNumber} hash mismatch: expected {expectedBlockHash}, got {block.BlockHash}",
            CaseSeverity.Elevated,
            ct);
        await _evidenceStore.FlagReorgedBlockAsync(blockNumber, ct);
    }
}
```

#### 4.4.6 AnchorWallet threshold-custody implementation

`AnchorWallet` represents: *Threshold-custody wallet funding external anchors.*

The `AnchorWallet` implementation must use a threshold-signature scheme consistent with the LICK floor (HMAC-SHA256) and sovereign ceiling (RSA-4096). In practice, the wallet uses a 2-of-3 multisig scheme for Bitcoin and a multi-signature smart contract for Ethereum, while TRON anchor transactions use a TRC-20-compatible multi-sig. Engineers are responsible for the key-rotation procedure, which must be executed in a supervised environment with all quorum participants present and each step signed into the Bond ledger.

---

## 5. Implementation Patterns

### 5.1 External anchor connector design principles

The external anchor connector is the component that translates KoreChain block root events into on-chain anchor transactions. Its design must satisfy the following invariants.

**Idempotency.** Every event processed by the connector must carry a deduplication key derived from the KoreChain block root. Re-delivery of an event (due to message broker retry, crash recovery, or infrastructure restart) must not produce a duplicate anchor transaction on the external chain.

**Fail-safe.** When the connector cannot submit a transaction (due to external chain unavailability, fee budget exhaustion, or wallet key unavailability), it must record a `state_code=0` (REJECTED) entry in the adapter's audit table and surface the failure to the monitoring layer. It must not silently discard the event.

**Observability.** Every significant state transition in the connector must emit a structured log event carrying `korechain_id`, `corridor_ref`, `persona_ref`, `state_code`, and `recorded_at`. The monitoring layer uses these events to compute SLO compliance.

**SLO-awareness.** The connector must measure the elapsed time between the KoreChain block event timestamp and the external chain confirmation timestamp. If the elapsed time exceeds 90 seconds (write SLO) or 300 seconds (batch compaction SLO), the connector must surface an SLO breach event to the monitoring layer.

### 5.2 Adapter pattern for heterogeneous external chains

The three external chains (Bitcoin, Ethereum, TRON) have different transaction models, fee mechanisms, confirmation semantics, and evidence structures. The adapter pattern abstracts these differences behind a common interface whilst preserving chain-specific behaviour.

The core adapter interface is:

```csharp
public interface IChainAdapter
{
    string ChainId { get; }

    Task<AdapterSubmitResult> SubmitAsync(
        ExternalAnchorPayload payload,
        CancellationToken ct);

    Task<AdapterConfirmResult> ConfirmAsync(
        string externalTxRef,
        CancellationToken ct);

    Task<AdapterRecoveryPackage> RecoverEvidenceAsync(
        string externalTxRef,
        CancellationToken ct);
}
```

Three concrete adapter implementations exist: `BitcoinChainAdapter`, `EthereumChainAdapter`, and `TronChainAdapter`. Each implements `SubmitAsync`, `ConfirmAsync`, and `RecoverEvidenceAsync` using chain-specific libraries (NBitcoin for Bitcoin, Nethereum for Ethereum, and the TRON HTTP API client for TRON). The adapter factory selects the appropriate implementation based on `ChainId`, which is derived from the corridor's `ChainSelectionMatrix`.

The `ChainSelectionMatrix` is consulted at the start of each anchor cycle to determine which external chain or chains should receive the anchor for the current block root. The matrix is a governance artefact: changes to it require Corridor Chamber ratification before deployment.

### 5.3 Registry service deployment

The External Anchors registry service maintains the catalogue of all anchor connector instances, their current health state, their configuration versions, and their deployment history. Engineers are responsible for deploying the registry service as a sovereign-controlled microservice with the following properties.

The registry service must be deployed with a minimum of two replicas to satisfy the sovereign availability requirement. Its configuration must be sourced from the sovereign parameter store; hardcoded configuration values are not acceptable in a production deployment. Its health endpoint (`/v1/health`) must return HTTP 200 within 5 seconds under load, and must return HTTP 503 with a structured diagnostic body when any critical dependency (the KoreChain event stream, the wallet service, or the monitoring backend) is unavailable.

```bash
# Deployment command for the registry service
kubectl apply -f infra/external-anchors/registry-service.yaml
kubectl rollout status deployment/ea-registry --timeout=120s
kubectl get service ea-registry -o jsonpath='{.status.loadBalancer.ingress[0].ip}'
```

After deployment, the engineer must verify that the registry is correctly enrolled in the sovereign parameter store by calling the status endpoint and confirming that the `parameter_store_version` field matches the currently deployed configuration version.

### 5.4 Monitoring integration

The External Anchors monitoring integration connects the connector's structured log events to the observability platform at `obs.sandbox.external-anchors.kore.net` (sandbox) and the equivalent production endpoint. Engineers must ensure the following metrics are emitted.

| Metric name | Type | Description |
|---|---|---|
| `ea.anchor.submitted` | Counter | Anchor transactions submitted per chain |
| `ea.anchor.confirmed` | Counter | Anchor transactions confirmed per chain |
| `ea.anchor.rejected` | Counter | Anchor transactions rejected or failed |
| `ea.anchor.slo_breach` | Counter | Anchor cycles exceeding the write SLO |
| `ea.confirmation.latency_ms` | Histogram | Time from submission to external confirmation |
| `ea.fee_oracle.staleness_s` | Gauge | Age of the current cached fee bid in seconds |
| `ea.circuit_breaker.state` | Gauge | Circuit breaker state: 0=CLOSED, 1=OPEN, 2=HALF_OPEN |
| `ea.reorg.detected` | Counter | Reorg events detected per chain |

Alerting rules must be defined for SLO breach (`ea.anchor.slo_breach > 0` in any 15-minute window) and circuit breaker open (`ea.circuit_breaker.state == 1` for more than 60 seconds). Both alerts must route to the on-call engineer via the sovereign incident management channel.

### 5.5 Replay-safe event handling

External anchor events — notifications that an external chain has confirmed, re-orged, or rejected an anchor transaction — must be consumed in a replay-safe manner. The event consumer must maintain a processed-event log keyed on `(chain_id, external_tx_ref, event_type)`. An event that has already been processed must be acknowledged without re-processing.

```csharp
public async Task HandleExternalConfirmationEventAsync(
    ExternalAnchorConfirmationEvent evt,
    CancellationToken ct)
{
    var dedupeKey = $"{evt.ChainId}:{evt.ExternalTxRef}:CONFIRMED";
    if (await _processedLog.ExistsAsync(dedupeKey, ct))
    {
        _logger.LogInformation("Skipping duplicate confirmation {Key}", dedupeKey);
        return;
    }

    await UpdateAnchorStateAsync(evt, StateCode.Confirmed, ct);
    await _processedLog.RecordAsync(dedupeKey, ct);
}
```

The processed-event log must be durable (stored in the sovereign evidence store, not in memory) so that replay-safe behaviour is preserved across connector restarts.

### 5.6 Circuit-breaker patterns for external chain connectivity

The circuit-breaker pattern protects the connector from runaway retry storms when an external chain is degraded or unreachable. The breaker is implemented using a standard three-state model:

| State | Behaviour | Transition |
|---|---|---|
| CLOSED | Requests flow normally | Opens when failure threshold is reached |
| OPEN | Requests are immediately rejected with `CIRCUIT_OPEN` | Half-opens after cooldown interval |
| HALF_OPEN | One probe request is allowed | Closes on success; re-opens on failure |

The failure threshold and cooldown interval must be calibrated for each chain based on the chain's typical block time and the sovereign SLO. For Bitcoin (10-minute block time), the cooldown interval should be at least 10 minutes. For Ethereum (12-second block time), the cooldown interval should be at least 60 seconds. For TRON (3-second block time), the cooldown interval should be at least 30 seconds.

```csharp
public async Task<AdapterSubmitResult> SubmitWithBreakerAsync(
    ExternalAnchorPayload payload,
    CancellationToken ct)
{
    if (_breaker.State == CircuitBreakerState.Open)
    {
        _metrics.IncrementCircuitOpen(ChainId);
        return AdapterSubmitResult.CircuitOpen();
    }

    try
    {
        var result = await SubmitInternalAsync(payload, ct);
        _breaker.RecordSuccess();
        return result;
    }
    catch (ChainConnectivityException ex)
    {
        _breaker.RecordFailure();
        _logger.LogError(ex, "Chain connectivity failure on {ChainId}", ChainId);
        return AdapterSubmitResult.Failed(ex.Message);
    }
}
```

### 5.7 Integration testing with mock external chains

Integration tests for external anchor connectors must use mock external chains that simulate the full lifecycle: transaction submission, mempool propagation, block inclusion, confirmation depth accumulation, and re-organisation events. The mock chain must be deterministic (same inputs produce same outputs) and controllable (the test harness can inject re-orgs, fee spikes, and connectivity failures on demand).

The canonical mock chain interface is:

```csharp
public interface IMockChain
{
    string ChainId { get; }
    Task<string> SubmitTransactionAsync(byte[] data, decimal fee);
    Task MineBlockAsync(int confirmations = 1);
    Task InjectReorgAsync(int depth, string newBlockHash);
    Task SimulateConnectivityFailureAsync(TimeSpan duration);
    Task<MockTransaction> GetTransactionAsync(string txId);
}
```

Test scenarios must cover: happy-path anchor submission and confirmation; SLO breach on slow confirmation; re-org within the `ReorgWindow`; re-org exceeding the `ReorgWindow`; circuit-breaker open on connectivity failure; circuit-breaker recovery after cooldown; and fee-oracle staleness injection.

### 5.8 Deployment pipelines for anchor connectors

The deployment pipeline for anchor connector components must implement the following gates before a deployment reaches production.

**Build gate.** The connector project must build without warnings at the sovereign warning level. All warnings are treated as errors in the CI pipeline.

**Unit test gate.** All unit tests must pass. Coverage must be at or above the sovereign floor of 80% for connector components.

**Integration test gate.** All integration tests against mock external chains must pass. No integration test may be skipped without a documented waiver signed by the Lead Faculty or Lead Engineer.

**Pre-deployment checklist.** The engineer must complete the production pre-deployment checklist, which includes: confirming the sovereign parameter store version; confirming the `AnchorWallet` key quorum is healthy; confirming the circuit-breaker thresholds have been reviewed against current chain conditions; and confirming the monitoring alerts are active.

**Rollout strategy.** Connector deployments must use a rolling deployment strategy with a canary phase. During the canary phase, the new connector version processes 5% of anchor events. The canary phase is held for at minimum one hour and at minimum 50 anchor events before promotion. If any SLO breach or circuit-breaker open event occurs during the canary phase, the deployment is automatically rolled back.

```bash
# Canary deployment via kubectl
kubectl set image deployment/ea-bitcoin-connector \
    connector=registry.kore.net/ea-bitcoin-connector:v2.3.1

kubectl annotate deployment/ea-bitcoin-connector \
    deployment.kubernetes.io/canary="true" \
    deployment.kubernetes.io/canary-weight="5"

kubectl rollout status deployment/ea-bitcoin-connector --timeout=300s
```

### 5.9 Performance considerations for external anchor latency

External anchor latency — the elapsed time between a KoreChain block event and the corresponding external chain confirmation — is a direct determinant of SLO compliance. Engineers must understand and manage the following latency contributors.

**Event propagation latency.** The time for a KoreChain block event to propagate from the KoreChain service to the connector's event consumer. Engineers must ensure that the event consumer's subscription is direct (not fan-out via a non-priority queue) and that the connector is co-located with the KoreChain gateway in the sovereign network topology.

**Fee oracle query latency.** The time for the connector to obtain a current fee bid from the `FeeMarketOracle`. This latency is eliminated during steady-state by the cache; it reappears at cache expiry. Engineers must ensure that cache expiry refreshes are pre-emptive (triggered before expiry, not at expiry) to avoid a latency spike at each refresh cycle.

**External chain mempool acceptance latency.** The time for the submitted transaction to be accepted into the external chain's mempool. This latency is primarily a function of the fee bid: a higher fee bid results in faster acceptance. Engineers must ensure that the `FeeMarketOracle` produces competitive bids, not just valid bids.

**Confirmation accumulation latency.** The time for the required number of confirmations to accumulate. This latency is a direct function of the chain's block time and the `ConfirmationDepth` parameter. For Bitcoin (10-minute block time and a sovereign `ConfirmationDepth` of 6), the minimum confirmation latency is approximately 60 minutes. This is well within the 7-year retention window but must be accounted for in any SLO calculation that refers to the confirmation step rather than the submission step.

**Network latency and retry latency.** The time lost to network round trips, RPC call overhead, and retry back-off. Engineers must use connection pools, keep-alive connections, and exponential back-off with jitter to minimise this component.

The aggregate anchor latency budget is 90 seconds for write operations. For chains with long block times (Bitcoin), the SLO is measured to submission (the anchor transaction entering the mempool), not to full confirmation. For Ethereum and TRON, the SLO is measured to the first confirmation. Engineers must configure the monitoring layer with the correct SLO measurement point for each chain.

---

## 6. Compliance Obligations for Engineers

### 6.1 Pre-deployment obligations

Before deploying any change to an anchor connector, the engineer must:

1. Confirm that the change has been reviewed by a second engineer with the `KN-E-DLT-EA` or higher credential.
2. Confirm that the change does not alter the canonical data model fields without a corresponding schema migration registered in the sovereign schema registry.
3. Confirm that all integration tests against mock external chains pass without exception.
4. Confirm that the monitoring alerts for SLO breach and circuit-breaker open are active and routing to the correct on-call channel.
5. Record the deployment in the change-management ledger with the timestamp, the version number, the deployment window, and the signature of the reviewing engineer.

### 6.2 Post-deployment obligations

Within 15 minutes of deployment, the engineer must verify the following:

1. The connector's health endpoint returns HTTP 200.
2. The monitoring dashboard shows no SLO breach events.
3. The circuit breaker is in CLOSED state for all chains.
4. The `FeeMarketOracle` cache is populated and not stale.
5. At least one successful anchor cycle has completed since deployment.

If any of the above checks fail, the engineer must initiate rollback and open a Sentinel case with the diagnostic evidence.

### 6.3 Ongoing operational obligations

Engineers holding `KN-E-DLT-EA` carry the following ongoing obligations.

1. Review the anchor connector's SLO compliance report weekly and report any trend towards breach to the Lead Engineer.
2. Review the `AnchorWallet` key quorum health monthly and initiate key rotation if any key-holder's certificate is within 60 days of expiry.
3. Review the `ConfirmationDepth` parameters against current network conditions quarterly and escalate any proposed change through the Corridor Chamber.
4. Maintain the `EvidenceRecoveryKit` runbook for each supported external chain, updating it within 5 business days of any change to the anchor transaction format or the chain's consensus mechanism.
5. Complete the annual abbreviated re-attestation and the full 24-month renewal on schedule. Any engineer whose credential is expired must not act as the primary reviewer for deployments.

---

## 7. Engineer Role Obligations Table

| Obligation | Frequency | Evidence Required | Escalation on Failure |
|---|---|---|---|
| Deployment review by credentialed peer | Per deployment | Signed review record in change-management ledger | Block deployment; Sentinel `CASE_OPEN` |
| Post-deployment health verification | Within 15 min of deploy | Health check log in evidence store | Initiate rollback; Sentinel `CASE_ELEVATED` |
| SLO compliance review | Weekly | Compliance report from monitoring layer | Escalate to Lead Engineer |
| AnchorWallet key quorum health check | Monthly | Key health attestation signed by custodian | Key rotation initiation; Sentinel `CASE_OPEN` |
| ConfirmationDepth parameter review | Quarterly | Parameter review record signed by two engineers | Escalate to Corridor Chamber |
| EvidenceRecoveryKit maintenance | Within 5 days of change | Updated runbook version in registry | Sentinel `CASE_OPEN`; deployment freeze |
| Annual abbreviated re-attestation | Annually | Re-attestation certificate from Board | Credential suspension until renewed |
| Full 24-month credential renewal | Every 24 months | Renewed credential certificate | Credential expiry; deployment rights suspended |
| Bond of Honour re-affirmation | At each new delivery cohort | Signed Bond affirmation in Bond ledger | Bond Court escalation |
| Regulatory anchor review | Annually | Mapping document signed by Lead Engineer | Compliance gap report to Board |

---

## 8. Failure-Mode-to-Implementation-Fix Matrix

| Failure Mode | Observed Symptom | Root Cause | Implementation Fix |
|---|---|---|---|
| Duplicate anchor transactions on Bitcoin | Multiple `BitcoinOpReturn` records for the same `RootHash` | Connector missing idempotency check on event re-delivery | Implement deduplication key derived from `KorechainId`; check before submission |
| FeeMarketOracle staleness causing stuck transactions | `btc_txid` in mempool for > 90 minutes without confirmation | Fee bid below current network floor | Decrease oracle cache TTL; implement pre-emptive refresh; add fee-bump procedure |
| ConfirmationDepth premature release | Evidence released with `confirmation_count < confirmation_depth_req` | Polling logic uses `>=` on stale snapshot | Re-query confirmation count immediately before releasing evidence; use latest block height |
| Re-org not detected on TRON | `TronAnchorTx` record marked `CONFIRMED` for orphaned block | ReorgWindow monitor not subscribing to fork events | Subscribe to TRON full-node `blockHeader` WebSocket; cross-check block hash on each poll |
| AnchorWallet signing key unavailable | Connector returns `502 Bad Gateway` on anchor submission | Key custodian service not reachable | Implement retry with exponential back-off; alert on-call engineer; open Sentinel case after threshold |
| Circuit breaker opens too aggressively | Frequent `CIRCUIT_OPEN` events on healthy chain | Failure threshold too low relative to block time | Calibrate threshold against chain block time; use a rolling 5-minute window, not per-request |
| EvidenceRecoveryKit outdated after contract upgrade | Auditor cannot reconstruct evidence using runbook | Runbook not updated after `EthereumAnchorContract` upgrade | Update runbook within 5 business days of any contract change; gate deployment on runbook version |
| Monitoring alert routing failure | SLO breach not paged to on-call | Alert rule misconfigured or routing misconfigured | Validate alert routing in staging before each production deployment; test with a synthetic SLO breach |
| AnchorRateLimit exhausted prematurely | `429 Rate Limited` on legitimate anchor submissions | Retry storm from unhandled transient failures | Add exponential back-off and jitter to retry logic; add `AnchorRateLimit` headroom gauge to monitoring |
| anchor_tx_id null after SLO expiry | Records in evidence store with `anchor_pending=true` beyond SLO window | Compaction service failing silently | Add compaction-service heartbeat monitor; alert if any record has `anchor_pending=true` for > 120 seconds |
| Schema version mismatch in ExternalAnchorPayload | Proof service rejects anchor evidence | Connector deployed with old schema version | Gate deployments on schema version check; register schema migrations before connector deployment |
| LICK signature verification failure at gateway | HTTP 401 on anchor submission | Key family handle expired or rotated without connector update | Subscribe to LICK key rotation events; update connector configuration within rotation window |
| Ethereum contract gas estimation failure | `eth_estimateGas` returns error | Contract ABI mismatch after upgrade | Use explicit gas limit from sovereign parameter store during transition; validate ABI version before deployment |
| Integration test passes but production fails | Tests pass in mock; production rejects | Mock chain does not simulate fee floor correctly | Update mock chain to source fee floor from the same sovereign parameter store as production |
| Evidence gap during connector restart | Records with `anchor_pending=true` not re-queued after restart | In-memory event queue not drained before shutdown | Implement graceful shutdown with queue drain; persist in-flight events to durable store before shutdown |

---

## 9. Examination Readiness Checklist

### 9.1 Section A readiness

The candidate can, for each of the ten named concepts (`ExternalAnchorPayload`, `ConfirmationDepth`, `FeeMarketOracle`, `ReorgWindow`, `BitcoinOpReturn`, `EthereumAnchorContract`, `TronAnchorTx`, `AnchorWallet`, `EvidenceRecoveryKit`, `AnchorRateLimit`):

- State the concept name without prompting.
- Identify the anchor module(s) in which it appears.
- State the doctrinal pillar it satisfies.
- Describe the evidence artefact produced by a successful operation.
- Describe the sovereign action resulting from a failure.
- Name the regulatory anchor that governs it.

### 9.2 Section B readiness

The candidate can analyse a scenario in which two concepts from different modules are in apparent conflict, identify the doctrinal conflict, name the two sovereign pillars in tension, and describe the resolution procedure from the sovereign runbook without reference to notes.

### 9.3 Section C readiness

The candidate can inspect a JSON artefact, identify compliance concerns by reference to the canonical data model, and draft a corrective action plan citing doctrinal and regulatory anchors. The candidate knows that `anchor_tx_id=null` with `anchor_pending=true` beyond the SLO window is a sovereign evidence gap, not merely a technical anomaly.

### 9.4 Section D readiness

The candidate can write a sustained doctrinal essay under Bond, citing evidence SLOs, retention periods, regulatory anchors, and sovereign pillar references. The essay closes with a Bond-aware statement.

---

## 10. Glossary

| Term | Definition |
|---|---|
| `ExternalAnchorPayload` | Chain-specific payload embedding a KoreChain root in an external chain transaction. |
| `ConfirmationDepth` | Sovereign-mandated number of block confirmations required before anchor evidence is released on a given chain. |
| `FeeMarketOracle` | Service producing dynamically computed fee bids for anchor transactions on each external chain. |
| `ReorgWindow` | Maximum block depth at which a chain reorganisation is tolerated without invalidating anchor evidence. |
| `BitcoinOpReturn` | Bitcoin OP_RETURN output carrying the serialised `ExternalAnchorPayload`. |
| `EthereumAnchorContract` | Ethereum smart contract holding committed KoreChain roots with sovereign governance. |
| `TronAnchorTx` | TRON transaction carrying the `ExternalAnchorPayload` with governance metadata. |
| `AnchorWallet` | Threshold-custody wallet holding signing keys for anchor transactions on all supported external chains. |
| `EvidenceRecoveryKit` | Runbook enabling reconstruction of anchor evidence from raw chain data without KoreChain access. |
| `AnchorRateLimit` | Sovereign-budget rate limit protecting against fee-storm attacks and runaway anchor submission. |
| `ExternalChainObserver` | Independent observer service that co-signs anchor confirmations from external chains. |
| `ForensicLedger` | Append-only ledger of all external-chain forensic events for sovereign audit purposes. |
| `ChainSelectionMatrix` | Governance artefact specifying which external chain or chains receive the anchor for each corridor. |
| `SovereignBudgetBook` | Treasury book tracking anchor transaction costs across all external chains. |
| `LICK` | Layered Identity and Custody Key — the sovereign signing and verification infrastructure. Floor: HMAC-SHA256. Ceiling: RSA-4096 (HSM-backed). |
| `Bond of Honour` | Continuous and absolute sovereign obligation governing every action on the Kore Nation corridor. |
| `Sentinel` | Automated case management service that opens and escalates cases on observed violations. |
| `CASE_OPEN` | Sentinel case status: violation detected, assigned to responsible persona. |
| `CASE_ELEVATED` | Sentinel case status: violation unresolved beyond threshold; Sovereign Auditor notified. |
| `KoreID` | Sovereign identity system; every production persona has a KoreID certificate. |
| `state_code` | Canonical integer encoding the processing state of a record. 0=REJECTED, 1=ACCEPTED, 2=ANCHORED, 3=CONFIRMED, 4=COMPACTED, 9=DISPUTED. |
| `anchor_pending` | Boolean field: `true` if the anchor SLO has not yet been met for the record. |
| Evidence SLO | Write: 90 seconds. Batch compaction: 300 seconds. Both measured from KoreChain block event timestamp. |
| Retention period | 7 years under sovereign doctrine for all anchor records and their associated evidence artefacts. |
