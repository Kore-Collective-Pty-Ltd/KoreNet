# KoreBridge.Module — Audit & Hardening (PR-7)

**Scope:** line-by-line audit of `KoreBridge.Module/` (3,841 LOC across 10 C# files), identification of fail-open stubs that were masquerading as production code, and replacement with fail-closed behaviour per Kore ecosystem policy (note-eeba124696ba484f8e73031b4494387e: *no stubs, evidence-driven, fail-closed on any validation failure*).

PR-7 **does not** build new Solidity lock/mint contracts or the Python relayer — those land in PR-8. The goal of PR-7 is to ensure PR-8 ships on top of a hardened orchestrator surface, not on top of the previous fabricated-tx-hash stubs.

## Findings

### 1. `KoreBridgeService` — empty endpoint silently routed HTTP traffic

**Before:**
```csharp
_bridgeValidatorEndpoint = Environment.GetEnvironmentVariable("BRIDGE_VALIDATOR_ENDPOINT") ?? "";
```
With an empty base URL, `HttpClient.PostAsync("/api/v1/...")` either threw a cryptic `InvalidOperationException` ("An invalid request URI was provided") or — worse — resolved against the ambient `BaseAddress` of whatever `HttpClient` the factory handed out, potentially hitting an unrelated service.

**After:** backing-field + property split. Accessing `_bridgeValidatorEndpoint` or `_fabricDataEndpoint` when unconfigured throws a clear `InvalidOperationException` naming the env var and explaining the fail-closed contract. No silent requests.

### 2. `CrossChainOrchestrationService.ExecuteBlockchainTransactionAsync` — fabricated tx hash

**Before:** SHA256 of `"{KoreId}-{Source}-{Dest}-{Amount}-{timestamp}"`, returned as a 66-char "0x…" string. Emitted into the audit trail as `transactionHash`, handed to `IBlockchainAnchoringService.AnchorTransactionAsync`, then written to the explorer broadcast URL list. **The hash does not exist on any chain** — it is indistinguishable from a real hash in shape but cannot be located on any explorer.

**After:** caller must pass the real broadcast hash via `request.Metadata["source_tx_hash"]`. Missing metadata → logs `BlockchainTransaction.Rejected` and throws. The real submission path (wallet / relayer / bank-rail bridge) lives in PR-8.

### 3. `ExecuteEscrowAsync` — fabricated contract address

**Before:** `0x` + first 40 hex chars of SHA256(`"ESCROW-{KoreId}-{Src}-{Dst}-{ts}"`). Any downstream "release escrow" call against this address fails on-chain because the contract does not exist.

**After:** real deployed contract address is read from `KoreBridge:EscrowContract:{chain}` configuration; real lock-tx hash from `request.Metadata["escrow_tx_hash"]`. When unconfigured/unsupplied, returns `Success=false` with `Status="NOT_CONFIGURED"` or `"PENDING_CALLER_LOCK"` — callers can decide whether that is fatal, but the orchestrator no longer lies.

### 4. `ExecuteOracleAsync` — hard-coded `ExchangeRate = 1.0`

**Before:** `var exchangeRate = 1.0; // Would fetch from real oracle`. Silently correct for same-currency transfers, silently wrong by orders of magnitude for BTC/USD, ZAR/USD, KBOL/USD, etc.

**After:** requires `KoreBridge:OracleEndpoint`; when missing returns `Success=false, ExchangeRate=0.0, PriceFeedSource="none"` rather than a dangerous default. The real HTTP fetch against the configured oracle endpoint lives in PR-8.

### 5. Validation layers 2–5 — unconditional `return true`

**Before:** `ValidateSemanticAsync`, `ValidateCryptographicAsync`, `ValidateEconomicAsync`, `ValidateConsensusAsync` all consisted of `return true;`. The caller (`ValidateWithMilitaryGradeAsync`) marketed this as "military-grade 5-layer validation".

**After:** each layer now performs a real, minimal check:

| Layer | Check |
|---|---|
| Semantic | Chain must exist in `_validatorEndpoints` registry |
| Cryptographic | Tx hash must be valid hex of correct length (66 for EVM `0x…`, 64 for Tron) |
| Economic | Tx hash + chain must both be non-empty |
| Consensus | Chain must have a configured validator endpoint |

These are **not** a replacement for RPC-backed receipt verification — that lands in PR-8 — but they are real fail-closed checks rather than rubber-stamps.

### 6. `MonitorChainAsync` — fixed fake chain state

**Before:** always returned `BlockHeight=1_000_000, PeerCount=50, SyncStatus="SYNCED", IsHealthy=true` regardless of chain. Indistinguishable from a real probe.

**After:** returns `IsHealthy=false, BlockHeight=0, SyncStatus="NOT_CONFIGURED"` when the chain has no configured validator endpoint, or `SyncStatus="PENDING_PR8_RPC_PROBE"` otherwise. No more fake 1,000,000-block-deep chains.

## Genuinely real — no changes needed

Two services were audited and confirmed production-grade:

- **`BitcoinFiatBridgeRelayService`** (509 LOC) — real `IKoreIdService`, `IIso20022MessageMapper`, `pacs.008` XML generation, concurrent-dictionary transfer state, fire-and-forget reconciliation with `_inFlight` race guard, per-operation scoped services via `IServiceScopeFactory` (captive-dependency anti-pattern correctly avoided).
- **`BlockchainAnchoringService`** (340 LOC) — real `IKoreChainClient.AnchorTamperLockAsync` + `BroadcastAsync`, 30+ explorer URL mappings, real UETR derivation.

## Master orchestrator wiring

Added `run_phase_korebridge_readiness` as **Phase 8/9** (config-only audit, Tier C, no side-effects). Post-genesis verification moves to Phase 9/9.

RECONCILE mode emits `configured`/`missing` env-var status without failing. FULL / EXECUTE_WITH_HUMAN_GATE fail-closed when `BRIDGE_VALIDATOR_ENDPOINT`, `BRIDGE_VALIDATOR_API_KEY`, or `FABRIC_DATA_ENDPOINT` is missing.

## Forward tasks (PR-8)

| Surface | PR-8 deliverable |
|---|---|
| `ExecuteBlockchainTransactionAsync` caller | Python relayer that signs + broadcasts real tx, passes tx hash into `Metadata["source_tx_hash"]` |
| `ExecuteEscrowAsync` config | Real `EscrowVault.sol` deployed on KoreChain + each supported mainnet, addresses written into `KoreBridge:EscrowContract:{chain}` |
| `ExecuteOracleAsync` | HTTP client against real KoreOracle (price feed aggregator), TWAP + outlier rejection |
| Validation layers 3 + 5 | `eth_getTransactionReceipt` + receipt-confirmation-depth checks |
| `MonitorChainAsync` | `eth_syncing` + `eth_blockNumber` + peer-count probes against validator endpoints |

All of the above are preconditions for a trustworthy cross-chain lock/mint flow; PR-7 hardens the orchestrator surface so PR-8 can wire them in without co-existing with the old fabrication paths.
