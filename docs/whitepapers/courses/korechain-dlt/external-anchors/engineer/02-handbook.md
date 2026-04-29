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

---

## 11. ExternalChainObserver: Architecture and Engineering Obligations

### 11.1 Sovereign purpose and warrant

`ExternalChainObserver` represents: *Independent external observer co-signing confirmations.*

The `ExternalChainObserver` is an independent microservice that provides a second, architecturally separated attestation pathway for external chain confirmation events. Its sovereign warrant derives from pillar 5 (chain-specific forensics) and pillar 7 (evidence must survive Board, regulator, and sovereign-auditor scrutiny): a single connector cannot provide sufficient attestation for sovereign evidence purposes because a compromised or misconfigured connector might falsely attest confirmations.

The observer must be deployed so that it cannot be co-compromised with the anchor connector. It uses its own LICK certificate, its own external chain node connection, and its own database schema. Its output — a co-signature record in the `ForensicLedger` — is the second witness required before `state_code` may advance from 2 (ANCHORED) to 3 (CONFIRMED).

### 11.2 Observer interface and deployment pattern

The canonical observer interface is as follows.

```csharp
public interface IExternalChainObserver
{
    string ChainId { get; }
    string ObserverPersonaRef { get; }

    Task<ObserverCoSignResult> ObserveAndCoSignAsync(
        string externalTxRef,
        int requiredConfirmations,
        CancellationToken ct);

    Task<ObserverHealthStatus> GetHealthAsync(CancellationToken ct);
}
```

The `ObserveAndCoSignAsync` method queries the external chain independently to verify that the transaction identified by `externalTxRef` has reached `requiredConfirmations`. On verification, it writes a co-signature record to the `ForensicLedger` and returns an `ObserverCoSignResult` carrying the co-signed confirmation, the observer's LICK signature, and the block height at which the confirmation was verified.

The observer must be deployed with:

- A LICK certificate distinct from the connector's certificate and enrolled separately in the LICK certificate registry.
- An independent node connection to the external chain, not sharing the connector's node connection pool.
- A dedicated database schema isolated from the connector's schema, with the same 7-year retention policy applied to all co-signature records.
- A health endpoint (`/v1/observer/health`) returning HTTP 200 within 5 seconds under normal load.

Deployment commands for the observer microservice are as follows.

```bash
kubectl apply -f infra/external-anchors/observer-deployment.yaml
kubectl apply -f infra/external-anchors/observer-service.yaml
kubectl rollout status deployment/ea-observer --timeout=120s
kubectl get pods -l app=ea-observer -o wide
```

After deployment, the engineer must verify observer enrolment by calling the health endpoint and confirming that the `lick_certificate_expiry` field is beyond the current date and that `node_connectivity` reports `"HEALTHY"`.

### 11.3 Co-signature flow and ForensicLedger integration

The co-signature flow operates as follows.

1. The anchor connector advances a record to `state_code=2` (ANCHORED) after submitting the external transaction and receiving mempool acceptance.
2. The observer's event subscription receives the `ANCHORED` event from the connector's event stream.
3. The observer queries the external chain node independently to verify confirmation depth.
4. When `confirmation_count >= required_confirmation_depth`, the observer writes a co-signature event to the `ForensicLedger`.
5. The connector's `ConfirmationDepth` enforcer checks for the observer co-signature before advancing the record to `state_code=3` (CONFIRMED).
6. If the observer co-signature is not present within the SLO window (90 seconds for write operations), the connector opens a `CASE_ELEVATED`.

The `ForensicLedger` co-signature record carries the following fields.

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `forensic_event_id` | UUIDv4 | Primary key | 7 years |
| `event_type` | varchar(32) | `OBSERVER_COSIGNED` | 7 years |
| `chain_id` | varchar(32) | External chain identifier | 7 years |
| `external_tx_ref` | varchar(128) | Transaction reference on the external chain | 7 years |
| `confirmation_count` | smallint | Confirmation count at time of co-signature | 7 years |
| `observer_persona_ref` | varchar(128) | Observer's KoreID persona | 7 years |
| `observer_lick_sig` | varchar(512) | Observer's LICK signature over the co-sign record | 7 years |
| `cosigned_at` | timestamptz | Timestamp of co-signature | 7 years |

### 11.4 Observer failure modes and engineering mitigations

| Failure mode | Observable symptom | Engineering mitigation |
|---|---|---|
| Observer LICK certificate expired | Co-signatures rejected by `ForensicLedger` | Rotate observer certificate before expiry; alert at 60-day threshold |
| Observer node connection severed | Observer cannot verify confirmations | Deploy observer with primary and fallback node endpoints; circuit-breaker on both |
| Observer co-signature delayed beyond SLO | Records held at `state_code=2` beyond 90 seconds | Observer deployment must include an SLO-monitoring probe; `CASE_ELEVATED` after 90 seconds |
| Observer forking from connector's view | Different `confirmation_count` values reported | Cross-check using a third-party block explorer; open `CASE_ELEVATED` on any discrepancy |
| Observer database schema migration failure | Co-signature events not persisted | Gate schema migrations on observer health checks; do not deploy schema changes without verified migration script |
| Duplicate co-signature attempt | Observer writes second co-sign for same `external_tx_ref` | Observer deduplication store keyed on `(chain_id, external_tx_ref, COSIGNED)` prevents duplicates |

---

## 12. ForensicLedger: Operational Reference for Engineers

### 12.1 Ledger structure and event taxonomy

`ForensicLedger` represents: *Ledger indexing external anchor transactions per root.*

The `ForensicLedger` is an append-only ledger — no record may be modified or deleted once written. Its sovereign warrant derives from pillar 5 (chain-specific forensics and evidence retrieval) and the seven-year retention obligation under US FinCEN 31 CFR 1010. Engineers must not deploy any schema change that would permit modification or deletion of existing `ForensicLedger` entries. Any proposal to add a soft-delete or update mechanism to the ledger is a sovereign evidence integrity violation and must be escalated as `CASE_ELEVATED`.

The canonical event types recorded in the `ForensicLedger` are as follows.

| Event type code | Event name | Trigger condition |
|---|---|---|
| `ANCHOR_SUBMITTED` | Anchor transaction submitted | Connector dispatches transaction to external chain |
| `ANCHOR_CONFIRMED` | Anchor confirmed on-chain | Confirmation depth reached by connector poll |
| `OBSERVER_COSIGNED` | Observer co-signature recorded | Observer independently verifies confirmation depth |
| `REORG_DETECTED` | Chain reorganisation detected | Block hash mismatch at previously confirmed height |
| `REORG_EXCEEDED` | Reorg depth exceeds `ReorgWindow` | Reorg depth greater than `reorg_window_depth` |
| `STATE_DISPUTED` | Record set to `state_code=9` | Reorg exceeds window; evidence retroactively invalidated |
| `SLO_BREACH` | SLO exceeded | Elapsed time from KoreChain block event exceeds 90s or 300s |
| `CIRCUIT_OPEN` | Circuit breaker opened | Failure threshold reached in rolling window |
| `CIRCUIT_HALF_OPEN` | Circuit breaker probing | Cooldown interval elapsed; probe request sent |
| `CIRCUIT_CLOSED` | Circuit breaker recovered | Probe request succeeded |
| `RATE_LIMIT_EXHAUSTED` | `AnchorRateLimit` depleted | Rolling window counter reaches maximum |
| `KEY_ROTATION` | `AnchorWallet` key rotation | Key rotation procedure initiated or completed |
| `FORENSIC_DRILL` | `EvidenceRecoveryKit` drill | Quarterly forensic drill executed; result recorded |

### 12.2 Querying the ForensicLedger for sovereign audits

The `ForensicLedger` exposes a query API at `/v1/external-anchors/forensic-ledger`. The following query patterns cover the most frequent sovereign audit scenarios.

Query all events for a given KoreChain identifier:

```bash
curl -s \
  -H "Authorization: LICK $LICK_TOKEN" \
  -H "X-Kore-Corridor: corridor:prod:external-anchors" \
  "https://external-anchors.kore.net/v1/external-anchors/forensic-ledger\
?korechain_id=$KORECHAIN_ID" \
  | jq '.events[] | {event_type, chain_id, external_tx_ref, event_timestamp}'
```

Query all `REORG_EXCEEDED` events within a time window:

```bash
curl -s \
  -H "Authorization: LICK $LICK_TOKEN" \
  "https://external-anchors.kore.net/v1/external-anchors/forensic-ledger\
?event_type=REORG_EXCEEDED&from=2025-01-01T00:00:00Z&to=2025-03-31T23:59:59Z" \
  | jq '[.events[] | {forensic_event_id, chain_id, external_tx_ref, event_timestamp}]'
```

Query the complete audit trail for an artefact under review:

```bash
curl -s \
  -H "Authorization: LICK $LICK_TOKEN" \
  "https://external-anchors.kore.net/v1/external-anchors/forensic-ledger/trail/$KORECHAIN_ID" \
  | jq '{korechain_id, event_count: (.events | length), \
          events: [.events[] | {event_type, chain_id, state_at_event, event_timestamp}]}'
```

Engineers must know the response codes returned by the `ForensicLedger` API. An HTTP 403 indicates that the caller's LICK certificate does not have read access to the specified corridor's ledger entries. An HTTP 404 indicates that no events have been recorded for the queried `korechain_id`. An HTTP 429 indicates that the caller has exceeded the ledger query rate limit, which is enforced to prevent audit-query storms from degrading the connector's write performance.

### 12.3 ForensicLedger archival and retention enforcement

The `ForensicLedger` must be stored in a storage tier that enforces immutability and retention at the infrastructure level. Application-layer retention flags are supplementary: they must not be the primary enforcement mechanism. Engineers deploying the `ForensicLedger` service must satisfy the following requirements.

1. Configure the backing store with object-lock or WORM (Write Once Read Many) semantics for a minimum retention period of 2,557 days (seven years plus one day for leap-year safety).
2. Verify that no service account holds delete or modify permissions on the `ForensicLedger` storage resource.
3. Maintain a geographically separated backup of the `ForensicLedger` in a separate availability zone or storage account.
4. Include `ForensicLedger` backup verification in the quarterly forensic drill procedure.
5. Record the immutability policy configuration in the evidence store with a 7-year retention tag, so that the policy itself is auditable.

Example archival configuration using Azure Blob Storage with an immutability policy:

```bash
az storage container immutability-policy create \
  --account-name $STORAGE_ACCOUNT \
  --container-name forensic-ledger \
  --period 2557 \
  --resource-group $RESOURCE_GROUP

az storage container immutability-policy lock \
  --account-name $STORAGE_ACCOUNT \
  --container-name forensic-ledger \
  --resource-group $RESOURCE_GROUP
```

After locking, the policy cannot be reduced in duration. This is the intended behaviour: once locked, the retention policy is sovereign-enforced at the storage layer.

---

## 13. ChainSelectionMatrix and SovereignBudgetBook

### 13.1 ChainSelectionMatrix: structure and governance

`ChainSelectionMatrix` represents: *Matrix governing which chain anchors which asset class.*

The `ChainSelectionMatrix` is the governance artefact that determines which external chain — Bitcoin, Ethereum, TRON, or a combination — receives the anchor for a given corridor and asset class. It is not a runtime configuration value editable by an engineer; it is a ratified governance document, changes to which require Corridor Chamber approval before deployment.

The canonical `ChainSelectionMatrix` schema is as follows.

| Column | Type | Description | Retention |
|---|---|---|---|
| `matrix_entry_id` | UUIDv4 | Primary key | 7 years |
| `corridor_ref` | varchar(64) | Corridor identifier | 7 years |
| `asset_class` | varchar(32) | Asset class governed by this row | 7 years |
| `primary_chain` | varchar(16) | Primary external chain (`BTC`, `ETH`, `TRX`) | 7 years |
| `secondary_chain` | varchar(16) | Secondary chain for dual-anchor corridors | 7 years |
| `confirmation_depth` | smallint | Required confirmation depth | 7 years |
| `reorg_window_depth` | smallint | Maximum tolerated reorg depth | 7 years |
| `anchor_rate_limit` | smallint | Maximum anchor submissions per 15-minute window | 7 years |
| `ratified_at` | timestamptz | Timestamp of Corridor Chamber ratification | 7 years |
| `ratified_by` | varchar(128) | KoreID of ratifying Corridor Chamber member | 7 years |
| `effective_from` | date | Date from which the entry is effective in production | 7 years |

### 13.2 ChainSelectionMatrix ratification and deployment procedure

A proposed change to the `ChainSelectionMatrix` must follow the Corridor Chamber ratification process. No engineer may apply a change to the matrix without completed ratification.

1. The engineer drafts the proposed change with a sovereign justification referencing the applicable pillar, the regulatory anchor, and the technical evidence supporting the change (for example, observed re-org statistics for a `ReorgWindow` increase).
2. The proposed change document is signed at LICK ceiling (RSA-4096) and submitted to the Corridor Chamber via the sovereign change-management system.
3. The Corridor Chamber reviews the proposal at its next scheduled sitting. Changes to `ConfirmationDepth` or `ReorgWindow` require a minimum of 3 members' approval; changes to `primary_chain` require unanimous approval.
4. The ratified entry is written to the sovereign parameter store by the Lead Engineer only after the ratification record is confirmed.
5. The `ChainSelectionMatrix` service reloads its configuration from the parameter store on the next cycle.
6. The deployment is verified by querying the `ChainSelectionMatrix` API and confirming the new entry is active.

```bash
curl -s \
  -H "Authorization: LICK $LICK_TOKEN" \
  "https://external-anchors.kore.net/v1/chain-selection-matrix\
?corridor_ref=$CORRIDOR" \
  | jq '{primary_chain, secondary_chain, confirmation_depth, \
          reorg_window_depth, ratified_at, effective_from}'
```

### 13.3 SovereignBudgetBook: structure and quarterly reconciliation

`SovereignBudgetBook` represents: *Sovereign treasury book tracking anchor costs.*

The `SovereignBudgetBook` is the treasury record for all anchor transaction costs. It tracks fee expenditure per chain, per corridor, and per calendar quarter. Engineers are responsible for the technical accuracy of the data that feeds the `SovereignBudgetBook` and for the quarterly reconciliation procedure.

The canonical `SovereignBudgetBook` schema is as follows.

| Column | Type | Description | Retention |
|---|---|---|---|
| `budget_entry_id` | UUIDv4 | Primary key | 7 years |
| `corridor_ref` | varchar(64) | Corridor incurring the cost | 7 years |
| `chain_id` | varchar(16) | External chain (`BTC`, `ETH`, `TRX`) | 7 years |
| `quarter` | varchar(7) | Calendar quarter (e.g., `2025-Q2`) | 7 years |
| `approved_budget_usd` | decimal(18,8) | Approved fee budget for the quarter in USD | 7 years |
| `spent_to_date_usd` | decimal(18,8) | Cumulative fee spend to date in USD | 7 years |
| `alert_threshold_pct` | smallint | Alert threshold as a percentage of approved budget | 7 years |
| `overspend_approved` | boolean | True if a ratified overspend approval exists | 7 years |
| `last_reconciled_at` | timestamptz | Timestamp of last reconciliation | 7 years |
| `reconciled_by` | varchar(128) | KoreID of the reconciling engineer | 7 years |

The quarterly reconciliation procedure requires the following steps.

1. At the start of each quarter, the engineer queries the `SovereignBudgetBook` API to confirm the approved budget for that quarter and each chain.
2. The engineer configures the monitoring layer to alert at the `alert_threshold_pct` (default: 75%) of the approved budget.
3. During the quarter, any overspend projection is reported to the Corridor Chamber within 5 business days of detection.
4. At quarter-end, the engineer reconciles `spent_to_date_usd` against `approved_budget_usd` and files a reconciliation record with a LICK-signed attestation.
5. Any overspend must be reported to the Corridor Chamber and formally approved before the next quarter's operations begin.

### 13.4 SovereignBudgetBook alert configuration

The monitoring alert for `AnchorRateLimit` headroom must be integrated with the `SovereignBudgetBook` reporting layer. The following alert rules must be configured and verified in the monitoring platform before each production deployment.

| Alert name | Trigger condition | Severity | Required action |
|---|---|---|---|
| `budget_threshold_warning` | `spent_to_date / approved_budget >= 0.75` | WARNING | Notify Lead Engineer; review fee-oracle multiplier |
| `budget_threshold_critical` | `spent_to_date / approved_budget >= 0.90` | CRITICAL | Notify Lead Engineer and Corridor Chamber; suspend non-essential anchor cycles |
| `rate_limit_75pct` | `current_window_count / max_per_window >= 0.75` | WARNING | Notify on-call engineer; review for retry storms |
| `rate_limit_exhausted` | `current_window_count >= max_per_window` | CRITICAL | Pause new submissions; open `CASE_OPEN`; queue remaining records |
| `budget_book_overdue` | `last_reconciled_at < (now() - interval '1 quarter')` | CRITICAL | Notify Lead Engineer; initiate reconciliation within 2 business days |

---

## 14. CrossChainBridgePosture and Regulatory Integration Reference

### 14.1 CrossChainBridgePosture: purpose and document structure

`CrossChainBridgePosture` represents: *Posture doc describing bridge relationships with each chain.*

The `CrossChainBridgePosture` document is a sovereign governance artefact that describes the operational relationship between the Kore Nation's External Anchors corridor and each supported external chain. It is not a runtime configuration; it is a ratified position document reviewed annually by the Corridor Chamber and after any material change to a supported chain's protocol or the corridor's operational parameters.

The posture document must cover the following topics for each supported external chain (Bitcoin, Ethereum, TRON).

1. The chain's governance model and its relevance to the sovereign evidence posture.
2. The sovereign `ConfirmationDepth` rationale: why the configured depth is appropriate for the chain's block time and historical fork record.
3. The fee market model and how the `FeeMarketOracle` is configured to produce competitive, current fee bids.
4. The `ReorgWindow` rationale and the chain's historically observed maximum reorganisation depth.
5. Any regulatory requirements specific to the chain's jurisdiction or asset classification (for example, Ethereum's classification under EU MiCAR and the implications for evidence reconstructability).
6. The `AnchorWallet` custody model for the chain and the rationale for the threshold signature scheme in use.
7. The `EvidenceRecoveryKit` approach for the chain and the chain-specific tooling required for evidence reconstruction.

### 14.2 Review cadence and Corridor Chamber obligations

The `CrossChainBridgePosture` must be reviewed annually and after any of the following trigger events occur.

- A change to the `ChainSelectionMatrix` for the affected chain.
- A chain governance change (hard fork, protocol upgrade, or consensus mechanism change).
- A change to the `ConfirmationDepth` or `ReorgWindow` parameters for the affected chain.
- A regulatory change in a jurisdiction relevant to the chain's governance.
- A `REORG_EXCEEDED` event on the affected chain that indicates the `ReorgWindow` may need updating.
- A failure of the `EvidenceRecoveryKit` forensic drill for the affected chain.

The review must be signed by the Lead Engineer and countersigned by the Corridor Chamber liaison. The signed posture document must be filed in the Evidence Store with a 7-year retention tag and a version number that increments with each update.

### 14.3 Regulatory integration requirements by chain

Each `CrossChainBridgePosture` entry must include a mapping of the chain's technical characteristics to the applicable regulatory anchors, as shown in the following table.

| Regulatory anchor | Obligation imposed | Bitcoin consideration | Ethereum consideration | TRON consideration |
|---|---|---|---|---|
| FATF Rec 15 | All anchor actions attributable to KoreID persona | Bitcoin's pseudonymous model requires that `AnchorWallet` transactions be traceable via `ForensicLedger` | ERC-20 wallet attribution via `EthereumAnchorContract` governance | TRC-20 account must be registered as a KoreID-attributed wallet |
| EU MiCAR | Evidence reconstructable from raw chain data without KoreChain access | Bitcoin block explorer plus `BitcoinOpReturn` decoding | `EthereumAnchorContract` ABI must be published in the `EvidenceRecoveryKit` | TRON block explorer plus TRON HTTP API client |
| UK FCA | Fee bids from approved oracle sources only | Bitcoin fee estimation from approved mempool oracle | EIP-1559 fee oracle on approved endpoint | TRON Energy/Bandwidth oracle on approved endpoint |
| MAS PS-N02 | `ReorgWindow` reviewed against current conditions | Less frequent review (Bitcoin stable) | Less frequent review (Ethereum stable) | More frequent review required; TRON's fast block time increases fork risk |
| US FinCEN 31 CFR 1010 | 7-year retention at storage layer | WORM policy on Bitcoin `ForensicLedger` entries | WORM policy on Ethereum `ForensicLedger` entries | WORM policy on TRON `ForensicLedger` entries |

---

## 15. Advanced Integration Test Reference

### 15.1 Mock chain scenario catalogue

Engineers are required to maintain and execute the following integration test scenarios as part of the anchor connector test suite. Each scenario must be executable in isolation and must produce deterministic results when run against a fully configured mock chain harness.

| Scenario ID | Name | Chain | Injected condition | Expected outcome |
|---|---|---|---|---|
| `MIT-BTC-01` | Happy-path Bitcoin anchor | Bitcoin | None | `state_code=3`; `confirmation_count=6`; `ForensicLedger` CONFIRMED |
| `MIT-BTC-02` | Bitcoin write SLO breach | Bitcoin | Block time extended to 15 minutes | `SLO_BREACH` in `ForensicLedger`; `CASE_OPEN` opened |
| `MIT-BTC-03` | Bitcoin re-org within window | Bitcoin | Re-org at depth 4 (within `ReorgWindow`) | Records re-confirmed; no `CASE_ELEVATED`; `REORG_DETECTED` in ledger |
| `MIT-BTC-04` | Bitcoin re-org exceeds window | Bitcoin | Re-org at depth 8 (exceeds `ReorgWindow`) | `state_code=9`; `REORG_EXCEEDED` in ledger; `CASE_ELEVATED` |
| `MIT-BTC-05` | `AnchorRateLimit` exhaustion | Bitcoin | 101 submissions in one 15-minute window | 101st rejected with 429; `RATE_LIMIT_EXHAUSTED` in ledger |
| `MIT-ETH-01` | Happy-path Ethereum anchor | Ethereum | None | `state_code=3`; `confirmation_count=12`; observer co-signed |
| `MIT-ETH-02` | `FeeMarketOracle` staleness | Ethereum | Oracle source offline for 90 seconds | SLO breach; stale bid used; `SLO_BREACH` in ledger |
| `MIT-ETH-03` | `EthereumAnchorContract` rejection | Ethereum | Contract rejects duplicate `root_hash` | Connector receives revert; `CASE_OPEN`; no duplicate committed |
| `MIT-ETH-04` | Circuit-breaker open on node failure | Ethereum | 5 consecutive HTTP 503 from node | `CIRCUIT_OPEN`; submissions rejected; `CIRCUIT_OPEN` in ledger |
| `MIT-ETH-05` | Circuit-breaker recovery | Ethereum | Node recovers after 60-second cooldown | `CIRCUIT_HALF_OPEN` then `CIRCUIT_CLOSED`; submissions resume |
| `MIT-TRX-01` | Happy-path TRON anchor | TRON | None | `state_code=3`; `confirmation_count=18`; `energy_consumed` populated |
| `MIT-TRX-02` | TRON re-org exceeds `ReorgWindow` | TRON | Re-org at depth 22 (exceeds `reorg_window_depth=18`) | 7 records `state_code=9`; `REORG_EXCEEDED`; `CASE_ELEVATED` |
| `MIT-TRX-03` | `AnchorWallet` quorum failure | All chains | Key-holder 1 HSM returns 503 | Submissions halt; `CASE_ELEVATED`; quorum health `DEGRADED` |
| `MIT-XC-01` | Observer co-signature delay | All chains | Observer response delayed 130 seconds | Record held at `state_code=2`; SLO breach on co-sign path |
| `MIT-XC-02` | Cross-chain dual-anchor | BTC and ETH | Both chains anchored for same root | `ForensicLedger` shows two CONFIRMED entries; both `state_code=3` |
| `MIT-DEDUP-01` | Event re-delivery idempotency | All chains | Same block event delivered twice | Only one anchor transaction submitted; deduplication store consulted |

### 15.2 Integration test command reference

All integration tests must be executed against the sandbox corridor using the designated test persona.

```bash
# Run the full integration test suite
dotnet test src/ExternalAnchors.IntegrationTests/ \
  --environment=sandbox \
  --filter="Category=IntegrationTest" \
  --logger "trx;LogFileName=test-results-$(date +%Y%m%d).trx" \
  -- \
  TestSettings:CorridorRef="corridor:sandbox:external-anchors-e" \
  TestSettings:PersonaRef="persona:kn:sandbox:external-anchors:e:test-runner"

# Run a specific mock chain scenario by ID
dotnet test src/ExternalAnchors.IntegrationTests/ \
  --filter="DisplayName~MIT-ETH-02"

# Collect coverage and verify sovereign floor
dotnet test src/ExternalAnchors.IntegrationTests/ \
  --collect "XPlat Code Coverage" \
  --results-directory ./coverage

# Generate coverage report
reportgenerator -reports:./coverage/**/*.xml \
  -targetdir:./coverage/report \
  -reporttypes:HtmlSummary
```

### 15.3 Coverage requirements for production certification

Before any anchor connector component may be certified for production deployment, the following coverage thresholds must be satisfied. Coverage below the minimum for any component blocks deployment and must be remediated with a LICK-signed attestation filed in the change-management ledger.

| Component | Minimum line coverage | Measured by |
|---|---|---|
| `IExternalAnchorConnector` implementations | 90% | Unit tests |
| `FeeMarketOracle` client | 85% | Unit and integration tests |
| `ConfirmationDepth` enforcer | 90% | Unit tests |
| `ReorgWindow` monitor | 90% | Integration tests with mock chain |
| `AnchorWallet` client | 85% | Unit tests with mock HSM |
| `IExternalChainObserver` implementations | 85% | Integration tests |
| `ForensicLedger` writer | 95% | Unit tests (append-only semantics are critical) |
| Circuit-breaker implementation | 90% | Unit tests |
| Event deduplication store | 95% | Unit tests (idempotency is a sovereign requirement) |

---

## 16. Quick-Reference Assessment Tables

### 16.1 Named concept rapid-reference

| Concept | Home module | Primary sovereign pillar | Key data field | Engineering failure mode |
|---|---|---|---|---|
| `ExternalAnchorPayload` | KoreChain | 1 | `root_hash`, `persona_ref` | Incorrectly structured payload creates non-verifiable evidence |
| `ConfirmationDepth` | Bitcoin adapter | 2 | `confirmation_depth_req` | Premature release creates re-org-invalidatable evidence |
| `FeeMarketOracle` | Ethereum adapter | 3 | `base_fee_gwei`, `stale` | Staleness causes transactions to remain unconfirmed |
| `ReorgWindow` | TRON adapter | 4 | `reorg_window_depth` | Exceeded window retroactively invalidates confirmed records |
| `BitcoinOpReturn` | KoreChain + Bitcoin | 5 | (OP_RETURN payload bytes) | Exceeding 80-byte limit is a protocol violation |
| `EthereumAnchorContract` | Ethereum adapter | 6 | `eth_tx_hash` | ABI mismatch after upgrade breaks commitment function calls |
| `TronAnchorTx` | TRON adapter | 1 | `tron_txid`, `energy_consumed` | Duplicate `TronAnchorTx` records break forensic uniqueness |
| `AnchorWallet` | All adapters | 2 | (quorum state) | Below-quorum state halts all anchor submissions on affected chain |
| `EvidenceRecoveryKit` | KoreChain | 5, 7 | (runbook version) | Stale runbook fails sovereign forensic drill |
| `AnchorRateLimit` | Bitcoin adapter | 3, 4 | `current_window_count` | Exhaustion before anchor cycle causes SLO breach |
| `ExternalChainObserver` | All adapters | 5, 7 | `observer_lick_sig` | Missing co-signature blocks state advancement to CONFIRMED |
| `ForensicLedger` | All adapters | 5 | `event_type` | Missing entries create sovereign audit gaps |
| `ChainSelectionMatrix` | KoreChain | 1 | `primary_chain` | Unratified change deployed is a governance violation |
| `SovereignBudgetBook` | Bitcoin adapter | 3 | `spent_to_date_usd` | Unreconciled overspend is a pillar-3 obligation breach |
| `CrossChainBridgePosture` | Ethereum adapter | 3 | (posture version) | Stale posture misrepresents sovereign obligations to auditors |

### 16.2 Regulatory anchor obligations by component

| Regulatory anchor | Component most directly governed | Specific engineering obligation |
|---|---|---|
| FATF Rec 15 | `ExternalAnchorPayload`.`persona_ref` | Every record must reference a current KoreID persona; gateway must reject submissions with null or invalid `persona_ref` |
| EU MiCAR | `EvidenceRecoveryKit` | Evidence package must be reconstructable without KoreChain service access; `EvidenceRecoveryKit` runbook must be current |
| UK FCA | `FeeMarketOracle` | Fee bids must be sourced only from oracle endpoints approved in the corridor's onboarding dossier |
| MAS PS-N02 | `ReorgWindow` | `reorg_window_depth` parameters for TRON must be reviewed against current network conditions before any change |
| US FinCEN 31 CFR 1010 | `ForensicLedger` retention | 7-year retention enforced at the storage layer using WORM or object-lock; application-layer flag is supplementary only |

### 16.3 SLO breach diagnosis decision tree

When an SLO breach alert fires, the engineer follows the sequence below to diagnose and resolve the breach within the escalation window.

1. Query the monitoring dashboard. Identify which records carry `anchor_pending=true` beyond the SLO window. Determine which chain and which connector instance is affected.
2. Check the circuit-breaker state for the affected chain. If `CIRCUIT_OPEN`, diagnose the connectivity failure and reset only after the underlying issue is confirmed resolved.
3. Check the `FeeMarketOracle` cache status. If `stale: true`, initiate the oracle failover procedure and submit fee-bump replacement transactions for any stuck submissions.
4. Check the `AnchorWallet` quorum state. If `quorum_state != "HEALTHY"`, activate the quorum recovery procedure and notify the Lead Engineer.
5. Check the `AnchorRateLimit` counter. If the window is exhausted, queue the remaining records and wait for the next 15-minute window reset.
6. Confirm that a `SLO_BREACH` event has been written to the `ForensicLedger` for each affected record. If any events are missing, this is itself a secondary evidence gap requiring a `CASE_OPEN`.
7. Open the appropriate Sentinel case. Open `CASE_OPEN` for a single isolated breach; open `CASE_ELEVATED` if more than five records are affected or if the breach cascade extends beyond two consecutive anchor cycles.
8. File the post-incident report within 24 hours of resolution, including: root cause, regulatory anchors implicated, corrective actions applied, and the Bond attestation.

---

## 17. Engineer Bond of Honour — Production Obligation Summary

### 17.1 Continuous obligations under Bond

The Bond of Honour is continuous and absolute. The holder of `KN-E-DLT-EA` carries the following sovereign obligations at all times, not only during examination or deployment windows.

Every design decision made by the engineer on the External Anchors corridor — whether in a design document, a code review, a configuration change, or an informal recommendation — is made under Bond. If a design decision later contributes to a sovereign evidence gap, the engineer who made it is accountable under Bond regardless of whether the decision was reviewed or approved by others.

Every deployment executed by the engineer is executed under Bond. The pre-deployment checklist (section 6.1) is not bureaucratic overhead; it is the engineer's sovereign-evidence guarantee that the deployment satisfies its doctrinal obligations. A deployment made without completing the checklist is a Bond violation, whether or not it causes a subsequent failure.

Every incident response is conducted under Bond. An engineer who receives a Sentinel alert and does not follow the sovereign escalation procedure — including timely Sentinel case creation, evidence preservation, and Lead Engineer notification — has incurred a Bond obligation regardless of whether the incident resolves without further harm.

### 17.2 Bond and the Evidence Chain

The engineer's Bond obligation is not merely an administrative requirement; it is the mechanism by which the sovereign evidence chain maintains its integrity. Every anchor record in the `ForensicLedger`, every `ExternalAnchorPayload` filed with an external chain, and every `EvidenceRecoveryKit` runbook entry represents the engineer's sovereign-attested claim that the evidence is accurate, complete, and reconstructable.

A gap in that chain — whether caused by a deduplication failure, a stale runbook, a misconfigured circuit breaker, or an unreconciled `SovereignBudgetBook` — is not merely a technical defect. It is a breach of the engineer's attested claim. Bond Court proceedings can arise from any party (including the sovereign auditor, a counterparty to a settlement, or the Corridor Chamber) who suffers loss or prejudice from relying on evidence that the engineer's Bond-attested components failed to produce or maintain correctly.

### 17.3 Bond remediation obligations

When an engineer discovers a potential Bond violation — whether their own or another party's — the following obligations apply immediately.

1. The engineer must not conceal the discovery. Concealment of a known evidence gap is a separate and additional Bond violation.
2. The engineer must open a Sentinel case of appropriate severity within the time limits defined in the sovereign escalation matrix.
3. The engineer must preserve all available diagnostic evidence before any remediation action alters the state of the affected components.
4. The engineer must notify the Lead Engineer and cooperate fully with any Bond Court or Sovereign Audit proceeding that results from the incident.
5. The engineer must complete and file the post-incident report within 24 hours of the incident's resolution, signed under Bond.

The sovereign record of an engineer's Bond obligation history — including cases opened, cases resolved, and cases referred to Bond Court — is maintained in the Faculty Bond Ledger and forms part of the engineer's credential renewal dossier at the 24-month renewal point.
