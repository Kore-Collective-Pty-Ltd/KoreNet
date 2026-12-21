# W26 — Residual Services Sweep (Wave-26 Agent B-RESUME)

## Scope

Resume-and-verify pass over the four residual-service items left in the working
tree by a prior wave-26 agent that died mid-flight. All work was verified
end-to-end (static review + full `dotnet build KoreNet.API` — **0 errors**)
and completed where gaps were found.

Note on repo state: the wave-26 sweep commit `7aff4d6339` ("stub elimination +
credential scrub") captured the bulk of this work mid-review; the only
uncommitted artifacts from this resume pass are this report and the new
migration SQL below. No commits were made by this agent.

## Task dispositions

### 1. KoreTunnelController 501s + PerpetualSettlementService fabricated proofs — COMPLETE

**Files:** `KoreNet.API/Controllers/KoreTunnelController.cs`,
`KoreTunnel.Module/Services/PerpetualSettlementService.cs`,
`KoreTunnel.Module/Program.cs`, `KoreNet.API/Program.cs`

- All ~20 endpoints that returned `501 NOT_IMPLEMENTED` now dispatch to real
  backing services. Zero `StatusCode(501)` / `NOT_IMPLEMENTED` markers remain.
- `perpetual-settlement` / `quantum-atomic-proof-cascade` →
  `KoreTunnel.Module.IPerpetualSettlementService` (was already real at W25;
  this wave hardened it).
- `swift-to-erc7689`, `usdc-to-fednow`, `visa-to-skrx`, `quantum-atomic-swap`,
  `payment-channel-status` → `KoreNet.API.Services.IPaymentChannelService`
  (fail-closed connector status; no fabricated COMPLETED).
- `web3-vault-network`, `two-phase-commit`, `distributed-ledger-sync`,
  `conflict-resolution` → `KoreVaultDAO.Module.IWeb3FinancialVaultService`.
- `dynamic-liquidity-pool`, `rebalancing`, `stress-test` →
  `LICK.Module.IDynamicLiquidityPoolService`.
- `fatf-x-compliance` → `Common.Fabric.Compliance.IFatfValidationService`;
  `basel-iv-compliance` + `multi-jurisdictional-compliance` →
  `IComplianceGatewayService.RunFullComplianceCheckAsync`;
  `cbdc-bridge-compliance` → `Common.Fabric.CBDC.ICBDCIntegrationService`.
  Compliance services are resolved lazily via `RequestServices`/`IServiceProvider`
  (`ResolveComplianceService<T>`) and return honest `503 UNAVAILABLE` when
  unregistered — never fabricated verdicts.
- `system-status` / `omniversal-manifest` → `IPerpetualSettlementService.GetStatusAsync`
  (new): reports configured zk-prover/layersync endpoints, uptime, contract
  address. Manifest enumerates the real route→backing-service map.

**Fabrication removals in PerpetualSettlementService:**

- Settlement/cascade/proof IDs are now content-addressed SHA-256 derivations of
  the canonical request payload (deterministic, idempotent) instead of
  wall-clock `DateTime` strings.
- ZK proofs: remote prover output is `IsValid=true`; unreachable prover yields
  `LOCAL-COMMIT-*` SHA-512 commitments with `IsValid=false` and status
  `COMMITMENT_ONLY` (was `PROOF_GENERATED` unconditionally).
- Layer sync: remote-confirmed layers report `SYNCED`; local fallbacks report
  `SYNCED_LOCAL`; cascade status `SYNCHRONIZED` only when every layer is remote.
- Settlement commitment is LICK-signed via `IUniversalLickService`
  (`LickSignature`/`LickSignerId` on the response).
- `FinalityTime` is `0.0` when no verified proof exists (was hardcoded `0.2`).

**Fix applied this pass:** `ILogger<KoreTunnelController>` was declared but
never injected — added the constructor parameter and assignment (would have
NRE'd every catch block at runtime).

### 2. StablecoinModuleService hardcoded reads — COMPLETE

**File:** `Stablecoin.Module/Services/StablecoinService.cs`

All previously hardcoded returns now read the configured
`STABLECOIN_API_ENDPOINT` backing store (same endpoint the module already used
for balances/transfers):

- `GetStablecoinInfoAsync`, `ListSupportedStablecoinsAsync`,
  `GetMintBurnHistoryAsync`, `GetSupportedBridgesAsync`, `GetSwapHistoryAsync`,
  `GetReserveInfoAsync`, `CheckComplianceAsync`, `GetPriceAsync`,
  `GetMarketDataAsync`, `EstimateFeeAsync` → real GET/POST against the
  stablecoin API with tolerant JSON parsing helpers.
- `GetSwapQuoteAsync` → real `POST /api/v1/swap/quote`; throws on API error or
  missing `quoteId` (no fabricated `QUOTE-<timestamp>` + `0.9999` rate).
- `GetLatestAttestationAsync` → real attestation-service call when
  `ATTESTATION_SERVICE_ENDPOINT` is configured; returns honest `Pending`
  report when not (previously threw).
- Unconfigured `STABLECOIN_API_ENDPOINT` fails closed with
  `InvalidOperationException` (consistent with the module's existing
  `GetHealthAsync` posture) — no hardcoded token lists, supplies, reserves,
  or histories remain.

### 3. OnOffRamp in-memory quote scope → durable quote store — COMPLETE

**Files:** `OnOffRamp.Module/Services/SqlOnOffRampQuoteStore.cs` (new),
`OnOffRamp.Module/Services/OnOffRampService.cs`, `OnOffRamp.Module/Program.cs`,
`OnOffRamp.Module/appsettings.json`,
`Fabric.Data/Migrations/SqlServer/20261126000002_AddOnOffRampQuoteStore.sql` (new)

- `SqlOnOffRampQuoteStore`: Azure SQL store mirroring
  `Common.Fabric.Persistence.SqlJsonStateStore` conventions — identical
  connection-string resolution order (`FabricSqlDb`/`FabricDb` conn strings,
  then `FABRIC_DB_CONNECTION_STRING`/`AZURE_SQL_CONNECTION_STRING`/
  `ConnectionStrings__FabricDb`). `Microsoft.Data.SqlClient` flows transitively
  via the `Common.Fabric` project reference (confirmed in
  `OnOffRamp.Module/packages.lock.json`).
- Consume-once is atomic: single `UPDATE ... OUTPUT` guarded by
  `used = 0 AND expires_at > SYSUTCDATETIME()` with `UPDLOCK, HOLDLOCK` —
  concurrent redeemers cannot both succeed. `MERGE` upsert on save; honest
  failure-reason decode (`Quote not found` / `already used` / `expired`).
- `OnOffRampService` keeps a dual path: durable SQL when a connection string
  is configured, original in-memory `ConcurrentDictionary` CAS otherwise
  (logs a warning on fallback). On-ramp limit checks (per-tx/daily/monthly)
  are preserved with rollback on consume failure. Internal quote records are
  `internal` (not `private`) so `System.Text.Json` can round-trip payloads.
- DI: `IOnOffRampService` + `IAuditTrail` + `IStructuredLogger` registered in
  `OnOffRamp.Module/Program.cs` (previously unregistered in the module);
  `IConfiguration` is constructor-injected (auto-resolved).
- **Migration added this pass:**
  `Fabric.Data/Migrations/SqlServer/20261126000002_AddOnOffRampQuoteStore.sql`
  (T-SQL, `IF OBJECT_ID ... IS NULL` guard, PK + kind/expires index) following
  the PayLocksX wave-26 paired-migration convention. Only the `SqlServer/`
  variant was created — the store is `Microsoft.Data.SqlClient`-only, so a
  Postgres twin would be dead weight (unlike the EF-based PayLocksX store
  which serves both providers). The store also self-creates the table
  idempotently at runtime as a safety net.

### 4. IGlobalMeshService broadcast capability — COMPLETE

**Files:** `GlobalMesh.Module/Services/IGlobalMeshService.cs`,
`GlobalMesh.Module/Services/GlobalMeshService.cs`,
`KoreNet.API/Controllers/GlobalMeshController.cs`,
`GlobalMesh.Module/appsettings.json`

- `BroadcastResult` record + `IGlobalMeshService.BroadcastAsync(message,
  targetRegions, ct)` added to the interface.
- `GlobalMeshService.BroadcastAsync`: POSTs a LICK-signed payload to
  `{FABRIC_DATA_API_ENDPOINT}/mesh/broadcast` (same transport pattern as every
  other mesh op), parses `broadcastId`/`targetNodes`/`deliveredNodes`/
  `failedNodes` from the fabric response when present; `Success` reflects the
  endpoint's acceptance only — no fabricated delivery counts.
- `GlobalMeshController.GlobalBroadcast` (`POST /api/globalmesh/broadcast`)
  now validates `message`, dispatches to `_meshService.BroadcastAsync`, and
  returns `502 REJECTED` / `503 UNAVAILABLE` on honest failures (was 501).
  `GlobalBroadcastRequest` DTO added (`Message`, `TargetRegions`).
- `IGlobalMeshService` was already registered in `KoreNet.API/Program.cs`
  (line ~2056); `AddHttpClient()` present in `GlobalMesh.Module/Program.cs`.
- appsettings JWT secret scrubbed to `${KORENET_JWT_SECRET}` (credential wave).

## Verification

- `dotnet build KoreNet.API/KoreNet.API.csproj` — **0 errors** (19 pre-existing
  MSB3277 assembly-version warnings, unrelated). Build ran after the ILogger
  fix; all touched module projects compile transitively.
- Brace/paren sanity checked on all touched files (Python count; the only
  deltas were `"${"`/`"#{"` string literals in the quote store).
- Cross-checked every controller-referenced type/member against the backing
  service assemblies: `PaymentChannelResult`, `PaymentChannelStatusResult`,
  `Web3VaultNetworkResult` (+ `MasterVault`/`SyncProtocol`/`PaymentChannels`
  `.Status`), `TwoPhaseCommitResult`, `DistributedLedgerSyncResult`,
  `ConflictResolutionResult`, `LiquidityPoolResult`, `RebalancingResult`,
  `StressTestResult`, `SovereigntyControlRequest/Result`,
  `FullComplianceRequest/Result` (+ `GetAllChecks()`, `BaselIIICompliance`),
  `ThresholdCheckResult`, `LickSignatureResult` (`Signature`, `SignerId`) —
  all present with matching shapes.
- DI verified: `IPaymentChannelService`, `IWeb3FinancialVaultService`,
  `IDynamicLiquidityPoolService`, `IPerpetualSettlementService`,
  `IUniversalLickService` (Lazy), `IFatfValidationService`,
  `IComplianceGatewayService`, `ICBDCIntegrationService`, `IGlobalMeshService`,
  `IOnOffRampService`, `IStablecoinService` all registered in
  `KoreNet.API/Program.cs`; module-local registrations added where missing.

## Remaining gaps / notes for follow-up

- `OnOffRampGrpcService` exists but is not `MapGrpcService`-mapped in
  `OnOffRamp.Module/Program.cs` (only `HealthService` is) — pre-existing
  condition, unchanged by this wave; the new `IOnOffRampService` registration
  is still required and correct.
- `StablecoinModuleService` throws `InvalidOperationException` when
  `STABLECOIN_API_ENDPOINT` is unset — intentional fail-closed posture
  (matches `GetHealthAsync`); callers see honest errors, not fabricated data.
- `BroadcastAsync` depends on the fabric endpoint actually serving
  `/mesh/broadcast`; until then broadcasts return `Success=false` → 502.
- `PerpetualSettlementService` local commitments are deterministic
  (`LOCAL-COMMIT-*`) but are NOT ZK proofs — downstream consumers must key on
  `IsValid`/`Status`, which the controller surfaces honestly.
- Build verified for `KoreNet.API` only; standalone module hosts
  (`KoreTunnel.Module`, `OnOffRamp.Module`, `Stablecoin.Module`,
  `GlobalMesh.Module`) compile transitively via project references but were
  not built as separate entrypoints.
