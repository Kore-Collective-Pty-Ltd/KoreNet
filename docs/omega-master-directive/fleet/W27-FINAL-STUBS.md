# W27 — Final Stub Frontier

**Date:** 2026-11-26 · **Scope:** the last two controllers retaining genuine 501s · **Build:** `dotnet build KoreNet.API/KoreNet.API.csproj` → **0 errors** (pre-existing MSB3277 package-version warnings only).

## 1. AtomicSwapController — real durable persistence added

`IBlockchainAtomicSwapService` had only `ExecuteSwapAsync`; swaps were executed on-chain but never persisted, so `GetSwap`/`ListActive` honestly had nothing to query.

### New durable store (W26 PayLocksX pattern)

- `Fabric.Data/Entities/AtomicSwapEntities.cs` — `AtomicSwapRecordEntity` (`[Table("AtomicSwapRecords")]`): SwapId PK, GiveAsset/GiveAmount/ReceiveAsset, FromAddress, Network, CorrelationId, Status (`EXECUTING`/`COMPLETED`/`FAILED`), TransactionHash (real rail hash only), Error, DetailsJson, CreatedAtUtc/CompletedAtUtc.
- `Fabric.Data/Data/FabricDbContext.AtomicSwap.cs` — `DbSet<AtomicSwapRecordEntity> AtomicSwapRecords`.
- `Fabric.Data/Data/Configuration/AtomicSwapConfigurations.cs` — key, `decimal(38,18)` precision, indexes on `(Status, CreatedAtUtc)` and `CorrelationId`. Auto-applied via `ApplyConfigurationsFromAssembly`.
- `Fabric.Data/Migrations/SqlServer/20261126000003_AddAtomicSwapStore.sql` + Postgres twin `Fabric.Data/Migrations/20261126000003_AddAtomicSwapStore.sql`. **The deploy pipeline must apply the SQL — EF migrations are not auto-applied in this repo** (same caveat as W26).

### Service changes — `KoreNet.API/Services/BlockchainAtomicSwapService.cs`

- Interface gains `GetSwapAsync(swapId)` and `ListActiveAsync(limit)`.
- `ExecuteSwapAsync` now writes an `EXECUTING` row **before** the Omega777 risk gate / on-chain call and updates it to `COMPLETED`/`FAILED` with the real transaction hash afterwards. If the store is unreachable the swap **fails closed** — no untracked money movement. If the final save fails after execution, the row stays `EXECUTING` and is logged `LogCritical` (honest stuck state, surfaced by `active`).
- `ListActive` = rows still `EXECUTING` (genuinely in-flight or stuck), oldest first, limit clamped 1–200. There is no synthetic "pending" state.
- `AtomicSwapExecutionResult` gains `CreatedAtUtc`/`CompletedAtUtc`.

### Controller — `KoreNet.API/Controllers/AtomicSwapController.cs`

- `GET {swapId}` → real lookup; `404` when unrecorded, `200` with status/hash/timestamps otherwise.
- `GET active` → real `EXECUTING` listing with `definition: "EXECUTING"` disclosed in the payload.
- `accept`/`claim`/`refund` left as honest `409 Conflict` — no HTLC provider exists in-repo.

## 2. QuantumHandshakeSovereignController — wired to real providers

### `initiate` — real MPC-mesh handshake

A real in-repo provider exists: `GlobalAccountUnifiedViewOrchestrator.ExecuteQuantumHandshakeAsync` (`Common.Fabric/Services/GlobalAccountUnifiedViewOrchestrator.cs:441`) — 10-node global mesh, 7-of-10 ACK threshold, LICK-signed ACKs, audit-trailed, EventHub publish. Already registered scoped in `Program.cs:593` and already serving `api/v1/quantum/handshake` (`QuantumHandshakeController`).

- `initiate` now injects the concrete orchestrator and runs the same fail-gated handshake: `502 QUANTUM_THRESHOLD_NOT_MET` when quorum is not reached (no session claimed), `502 LIVE_HANDSHAKE_FAILED` on exception, `200` with handshakeId/acks/nodeResults/LICK signature on quorum. Response honestly reports `protocol: "MPC-MESH-THRESHOLD"` and `keyMaterialReturned: false` — this is the platform's quantum-resistant MPC handshake, **not** QKD; no key material is fabricated or returned.

### `gfo/execute` — registered governed path

`ProductionEndpointResolver.ResolveAsync("gfo/execute", …)` (`KoreNet.API/Services/ProductionEndpointResolver.cs:67`) dispatches to `IFleetSovereignStackOrchestrationService.OrchestrateAsync` (`Program.cs:1594`, `FailClosed = true`). The endpoint now calls `ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct)` — identical to `AtomicSwapController.GfoExecute`.

### `status`

Now reports `OPERATIONAL` with the two provider names; the `keyExchangeProviderConfigured`/`governedExecutionProviderConfigured` booleans were replaced by explicit provider identifiers.

## Residual notes

- `FabricDbContextModelSnapshot` was **not** regenerated (no `dotnet ef` in this environment); consistent with W26 — SQL files are the deploy mechanism. A future `dotnet ef migrations add` will pick up `AtomicSwapRecords`.
- `initiate` intentionally has **no** sovereign-override soft-pass (unlike `QuantumHandshakeController`); threshold failures stay fail-closed.
- No git commit made.
