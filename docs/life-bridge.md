# KoreChain <-> Ethereum L.I.F.E. Bridge

The **L.I.F.E. Bridge** is the sovereign KoreChain<->Ethereum value corridor. It
is implemented in the Python canon at `korenet_infrastructure/bridges/life_bridge/`
and exposed at ingress via `korenet_infrastructure/api/life_bridge_router.py`
(`/api/v1/LifeBridge/*`). It wires to the existing KoreNet bridge canon - it
does not introduce a parallel trust root.

## Design invariants

- **Fabric-first lifecycle.** Every lifecycle event is durably committed to the
  append-only audit store (hash-chained, KoreChain-anchored) and published to the
  canonical Fabric channels: `settlement-channel`, `oracle-channel` (added by
  this work), `notification-channel`, `krpt-channel`.
- **Six-layer settlement/escrow pipeline.** Layer 0 Account Validation -> 1
  Settlement Posting -> 2 Ledger Posting -> 3 Merge & Reconcile -> 4 Payment
  Execution -> 5 Product Integration. Each layer must emit `confirmCompletion`
  AND anchor to KoreChain before the next begins.
- **Five-layer L.I.F.E. ledger.** Every value-bearing transfer posts a balanced
  debit+credit pair into Rail, Core, GL, Nostro and Vault Mirror as a single
  all-or-nothing append-only batch with a Merkle root. Reversals are
  *compensating entries*, never mutations.
- **KoreChain anchoring.** Each layer result and the final state are anchored via
  the production `korechain_anchor_client.anchor_payload`.
- **Bridge Oracle proof model.** An internal sovereign M-of-N attestor quorum
  (HMAC-SHA256, distinct keys) signs the canonical settlement value hash.
  Settlement is valid only with quorum agreement, no conflicting attestation,
  destination finality >= corridor minimum, and source<->destination drift
  within threshold.
- **No external trust lift.** External Ethereum interaction is an execution
  surface (via the real `LockMintRelayer` over `EscrowVault`/`LockMintBridge`),
  not the root of trust.
- **Fail-closed.** Any uncertainty - unprovisioned chain, missing finality,
  invalid proof, drift, oracle disagreement, quorum shortfall, governance/PNR
  refusal, reorg, ledger/event commit failure - halts and rejects. The bridge
  never simulates success.

## Execution lanes (policy- and asset-driven)

| Lane | Use | Default? |
|---|---|---|
| `LOCK_AND_MINT` | Vault-backed / wrapped assets (lock source, mint wrapped on dest; burn-and-release on return) | Yes (canonical default) |
| `HTLC_ATOMIC_SWAP` | Corridors/assets that support atomic swap (`Quote -> Lock -> Swap -> Settle -> Release`) | Only when corridor enables atomic swap |
| `VALE_EXCHANGE` | Internal liquidity → ExchangeLiquidity.Module + Kraken → ETH on Ethereum | When `LIFE_BRIDGE_VALE_EXCHANGE=true` and exchange endpoint configured |
| `BURN_AND_MINT` | Sovereign supply-controlled assets with issuer mint/burn authority | **Never automatic** - must be explicitly requested AND `LIFE_BRIDGE_ALLOW_BURN_MINT=true` AND `asset.burn_mint_authority` |

Lane selection lives in `lanes.py` and is never a brittle switch on chain names.
`LOCK_AND_MINT` stays the canonical auto-default even with atomic swap enabled;
`HTLC_ATOMIC_SWAP` is selected only on explicit request. Feature flags
(`LIFE_BRIDGE_ATOMIC_SWAP`, `LIFE_BRIDGE_ALLOW_BURN_MINT`) default on; per-asset
`burn_mint_authority` still gates which assets may burn-and-mint.

### HTLC atomic swap (real, `htlc.py`)

`HtlcAtomicSwapExecutor` drives the KoreChain atomic-swap contract over HTTP
(`/atomicswap/initiate|complete|refund` - the same surface the .NET
`AtomicSettlement.Module` uses) with a locally generated secret + SHA-256
hashlock + timelock. Fail-closed: requires `metadata.participantAddress` +
`metadata.destinationAmount` (a real counterparty + dest amount; the bridge will
not invent a counterparty) and an endpoint (`KORECHAIN_ATOMICSWAP_URL` /
`KORECHAIN_ENDPOINT`). HTLC atomicity is structural (hashlock), so the 1:1 drift
check is skipped; finality + oracle quorum still gate. Without the endpoint the
lane fails closed (`503 CHAIN_UNCONFIGURED`) - never a silent lock-and-mint.

### Federation signers (reuse the KoreBTC set)

The federation signing `mintDigest`/`releaseDigest` is the same secp256k1 set as
the KoreBTC federation. Threshold defaults to `KOREBTC_FEDERATION_THRESHOLD`;
the EVM signer addresses to `addSigner` are derived from
`KOREBTC_FEDERATION_PUBKEYS` (`config.kbtc_federation_addresses()`). Relayer keys
come from `KORE_RELAYER_FEDERATION_KEYS` / `KBTC_FEDERATION_KEYS` (held in the
operators' KoreSafe keystores).

### Escrow, Vale and Fabric pairing

- **Escrow** (`escrow.py`, wraps the canonical `EscrowManager`) is paired with
  the bridge: every transfer opens+locks an escrow at Settlement Posting
  (layer 1), releases it at Product Integration (layer 5), and cancels it (with
  ledger compensation) on any fail-closed condition. Each transition is anchored.
- **Vale** (`vale.py`, wraps `ValeGenericBridge`) is paired as an optional
  settlement/off-ramp provider, sharing the Fabric channel manager. Fail-closed:
  not offered unless `VALE_API_KEY` is configured.
- **Fabric** is wired to both the bridge and escrow: `set_fabric_channel_manager`
  registers the running `FabricChannelManager` (the Fabric DB service does this on
  channel init), and `BridgeEventPublisher` then broadcasts every lifecycle +
  escrow event to the canonical channels (`settlement` / `oracle` / `notification`
  / `krpt`) on top of the durable append-only commit.

### Submitter / deployer

The relayer submitter (needs `RELAYER_ROLE`) is sourced from the current deployer
key (`KORECHAIN_DEPLOYER_KEY` / `DEPLOYER_PRIVATE_KEY` / `KORESAFE_PRIVATE_KEY`)
when `KORE_RELAYER_SUBMITTER_KEY` is unset - the deploy script already grants
`RELAYER_ROLE` to the deployer.

## Both directions

- `KORECHAIN_TO_ETHEREUM`: source `EscrowVault.lockERC20` (KoreChain) ->
  relayer `mintFromLock` (Ethereum `LockMintBridge`).
- `ETHEREUM_TO_KORECHAIN`: user `LockMintBridge.burnForUnlock` (Ethereum) ->
  relayer `releaseFromBurn` (KoreChain `EscrowVault`).

The originating lock/burn tx hash + id are supplied via request `metadata`
(`source_tx_hash`, `lockId`/`burnId`); the bridge verifies them on-chain and
never fabricates a lock.

## Ingress API (`/api/v1/LifeBridge`)

| Method | Route | Auth | Purpose |
|---|---|---|---|
| POST | `/quote` | JWT/LICK | Non-binding lane + finality + fee quote |
| POST | `/transfer` | JWT/LICK | Execute a bridge transfer (PNR-gated, fail-closed) |
| GET | `/transfer/{id}` | JWT/LICK | Reconstruct lifecycle from the durable event store |
| GET | `/health` | public | Config + corridor/asset/oracle posture |

Request body:

```json
{
  "direction": "KORECHAIN_TO_ETHEREUM",
  "asset": "KUSDV2",
  "amount": "100",
  "fromAddress": "0x...",
  "toAddress": "0x...",
  "corridor": "KORECHAIN-ETHEREUM",
  "lane": "LOCK_AND_MINT",
  "metadata": { "source_tx_hash": "0x...", "lockId": 1 }
}
```

## Configuration (environment)

| Var | Meaning |
|---|---|
| `LIFE_BRIDGE_ALLOW_BURN_MINT` | Literal `true` to permit the burn-and-mint lane |
| `LIFE_BRIDGE_ORACLE_SIGNERS` | JSON `{signerId: hmacKey}` internal attestor set |
| `LIFE_BRIDGE_SIGNER_QUORUM` / `LIFE_BRIDGE_SIGNER_SET_SIZE` | M / N |
| `LIFE_BRIDGE_MIN_CONFIRMATIONS` | Destination finality minimum (default 12) |
| `LIFE_BRIDGE_DRIFT_BPS` | Allowed source<->dest drift in bps (default 0 = exact) |
| `LIFE_BRIDGE_MAX_AMOUNT` | Per-transfer corridor cap (0 = unbounded) |
| `LIFE_BRIDGE_ATOMIC_SWAP` | `true` to enable the HTLC lane on the corridor |
| `LIFE_BRIDGE_CONFIG_FILE` | Optional JSON to extend asset/corridor registry |
| `ALCHEMY_API_KEY` | koreconfig Alchemy secret; the Ethereum RPC is derived as `https://eth-mainnet.g.alchemy.com/v2/<key>` (see `Infrastructure/k8s/settlement-service.yaml`). Only the API key is a secret |
| `ETHEREUM_NODE_URL` / `ALCHEMY_ETH_URL` | Optional explicit full Ethereum RPC URL (overrides the Alchemy-derived one) |
| `KORECHAIN_ESCROW_VAULT` / `KORECHAIN_LOCK_MINT_BRIDGE` | Contract addresses (default from `bridge_contracts()`) |
| `PNR_PREFLIGHT_URL` / `PNR_PREFLIGHT_DISABLED` | PNR GO-LIVE gate |
| `KORE_LICK_HMAC_KEY` | LICK response signing |

### Live chain provisioning (Payment Execution layer)

The destination mint/release runs through the real
`korenet_infrastructure/bridges/lockmint_relayer.py`, which requires (fails
closed without them):

```
KORE_RELAYER_SOURCE_RPC, KORE_RELAYER_DEST_RPC,
KORE_RELAYER_VAULT_ADDRESS, KORE_RELAYER_BRIDGE_ADDRESS,
KORE_RELAYER_SUBMITTER_KEY, KORE_RELAYER_FEDERATION_KEYS
```

The Ethereum RPC (`KORE_RELAYER_DEST_RPC`) is sourced automatically from the
koreconfig Alchemy provider when not set explicitly: set `ALCHEMY_API_KEY` and
the bridge derives `https://eth-mainnet.g.alchemy.com/v2/<key>`.

Contracts are deployed via `Scripts/deploy_ethereum_lockmint_bridge.py`
(`EscrowVault` / `LockMintBridge` / `WrappedAsset`). Until RPC, federation keys
and deployed contracts are provisioned, `/transfer` returns HTTP 503
`CHAIN_UNCONFIGURED` (fail-closed).

## .NET surface

The KoreChain-side lock is also available in `KoreNet.API`
(`KoreChainLockRelayerService.LockErc20ForBridgeAsync`) and the
`CrossChainOrchestrationService` evidence/anchoring path. The Python L.I.F.E.
Bridge is the runnable/testable orchestration surface; the two share the same
contracts and relayer model.

## Tests

`tests/bridges/test_life_bridge.py` (23 tests): lane selection matrix, ledger
atomicity + Merkle + compensation, oracle quorum/disagreement/bad-signature/
finality/drift/reorg, request validation, both-direction happy paths (via a
test-only in-process executor), and every fail-closed path.

```bash
export PATH="$HOME/.local/bin:$PATH"
pytest tests/bridges/test_life_bridge.py -v
pytest tests/bridges/test_life_bridge_sovereign_integration.py -v
```

## Sovereign stack cross-integration

LifeBridge is wired into the full sovereign mesh (Omega777, Omega Ultra, GODMODE,
Eternal Dragon Kingdom, Lord Vader, Apex Sovereign, Passport, Symbolic, OneKore,
KoreHQ, KoreChain, KoreOracle, Sentinel, KoreMesh):

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/v1/LifeBridge/sovereign/validate` | GET/POST | PNR + stack + bridge validation |
| `/api/v1/LifeBridge/sovereign/orchestrate` | POST | 5× ENHANCE→VALIDATE→MONITOR→DEPLOY cycle |
| `/api/v1/LifeBridge/sovereign/monitor` | GET | Runtime monitor snapshot |

Orchestrators/registries updated:

- `korenet_infrastructure/bridges/life_bridge/sovereign_stack_integration.py`
- `korenet_infrastructure/sovereign/bridge_orchestrator.py` (`LIFE_BRIDGE`)
- `config/fleet/sovereign-ecosystem-registry.yaml` + `portal-ecosystem-registry.yaml`
- `korenet-omega777/integrations/korebridge_integration.py` (live HTTP when `LIFE_BRIDGE_INTEGRATION_MODE=live`)
- LIFE ladder Finality rung probes `/api/v1/LifeBridge/health`

Set `LIFE_BRIDGE_INTEGRATION_MODE=live` in Omega777 to route transfers to the
production LifeBridge HTTP surface instead of the internal Omega777 path.

Full Omega777 / GODMODE / Eternal activation: `docs/omega777-godmode-eternal-activation.md`
