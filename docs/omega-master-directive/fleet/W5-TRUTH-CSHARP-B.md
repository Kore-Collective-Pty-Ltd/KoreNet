# W5-TRUTH-CSHARP-B — Payment-Truth Guard Wiring, Wave 5-B (C# settlement/clearing executors)

Wires `Common.Fabric/SettlementTruth/` (`PaymentTruthGuards` /
`PaymentTruthControls` / `PaymentTruthDurableStores`) into the unwired C#
settlement, clearing, gateway and reporting paths listed in
`docs/omega-master-directive/fleet/TRUTH-ADOPTION.md` (rows ~195–212).
No git commit made. Off-limits modules (KoreNet.API, Sentinel.Core,
KoreOps.PNR, cluster-A modules already covered by W5-TRUTH-CSHARP-A,
Common.Fabric itself) untouched. Only the main tree was edited — no
`.wt-*` / `kapi-ctx` / `korenet-fresh` / `_verify*` copies.

Canonical controls used (all in `Common.Fabric/SettlementTruth/`):

- `InMemoryDuplicateExecutionGuard` — payment/execution identity +
  instruction-hash (SHA-256) dedupe; `Indeterminate` outcomes block
  resubmission until resolved with evidence. The `InMemory*` facades
  auto-resolve durable JSONL stores via `PaymentTruthStores`; Production
  without a durable path fails closed at resolution.
- `InMemorySettlementEvidenceRegister` — `TransportAck`, `RailSettlement`,
  `DestinationPosting` recorded as independent facts.
  `BeneficiaryCredit` / `EndToEndCompletion` are **never** minted on any
  of these paths — no authenticated beneficiary-credit evidence channel
  exists here.
- `InMemoryInternalOutcomeDecisionLedger` — durable decision +
  `AuthorizeAdvancementAsync` must pass before any internal
  settled/completed outcome advances; absent, conflicting or ambiguous
  authority fails closed.
- Fail-closed posture everywhere: gate denial returns before any rail
  POST; exceptions mark the execution `Indeterminate` (never silently
  retried or reported as settled).

Each module carries a `*TruthGuards` static class holding the
process-wide guard instances, an `InstructionHash` helper, an evidence
writer (never mints credit/completion) and a decision-ledger gate,
mirroring the wave-A `*TruthGuards` pattern.

---

## WIRED (16 projects, 0 build errors each)

### 1–8. UMA-integration adapters (shared `KmaUmaTruthGuards` pattern) — **WIRED**

Identical `Services/KmaUmaTruthGuards.cs` added to all eight modules;
each `*KmaUmaIntegration.cs` gates the UMA/KMA payment call boundary:
`GateAsync` before POST, `RecordTransportAckAsync` + `CompleteAsync` on
acceptance, `MarkFailedAsync` on pre-rail failure, `MarkIndeterminateAsync`
on exception.

| Module | Integration file wired |
|---|---|
| `Banks.Module` | `Services/BanksKmaUmaIntegration.cs` |
| `Banking.Module` | `Services/BankingKmaUmaIntegration.cs` |
| `CorridorManagement.Module` | `Services/CorridorManagementKmaUmaIntegration.cs` |
| `NodeManagement.Module` | `Services/NodeManagementKmaUmaIntegration.cs` |
| `ToggleManagement.Module` | `Services/ToggleManagementKmaUmaIntegration.cs` |
| `UnifiedAccountView.Module` | `Services/UnifiedAccountViewKmaUmaIntegration.cs` |
| `SettlementClearing.Module` | `Services/SettlementClearingKmaUmaIntegration.cs` |
| `NostroManagement.Module` | `Services/NostroManagementKmaUmaIntegration.cs` |

**Build:** 0 errors each (pre-existing MSB3277 assembly-version
warnings only, unchanged by this work).

### 9. `SettlementClearing.Module` — clearing service — **WIRED**

New `Services/SettlementClearingTruthGuards.cs` (dedupe + evidence +
decision ledger). `Services/SettlementClearingService.cs` wired at every
settlement-mutating entry point:

- `ExecuteBatchAsync`-style batch execution (~line 63): `TryBeginAsync`
  dedupe on batchId; failure mark on pre-rail error; evidence records at
  rail accept and settlement write; `AuthorizeSettledWriteAsync` decision
  gate before the settled write; `MarkCompletedAsync` only after the
  write commits.
- Clearing execution (~line 140), reconciliation (~line 209) and flash
  settlement (~line 239) follow the same gate → evidence →
  authorize → complete sequence.

Clearing = settlement, so the evidence register is mandatory here; no
credit/completion facts are minted — only `TransportAck` /
`RailSettlement`-class facts plus decision-ledger authorisation.

**Build:** 0 errors (1 pre-existing MSB3277 warning).

### 10. `KoreNet.JPM.Totality/kore-jpm-gateway-v2` — **WIRED**

New `Services/JpmTruthGuards.cs`. `Services/JPMPaymentGatewayService.cs`:

- `InitiatePaymentAsync` (~line 91): canonicalise → `InstructionHash` →
  `GateAsync` (dedupe + live posture + internal-outcome decision) before
  any JPM call; `RecordTransportAckAsync` + `CompleteAsync` on success;
  `MarkFailedAsync` on pre-rail failure; `MarkIndeterminateAsync` on
  exception.
- `ProcessInternalTransferAsync` (~line 178) and the SWIFT/Fedwire/ACH/RTP
  rail paths (~lines 280, 380+): same gate/evidence/complete/indeterminate
  sequence per rail with rail-scoped instruction hashes.
- Batch processing delegates to `InitiatePaymentAsync`, so batch items
  inherit the per-item gate (documented in code).

csproj: added `..\..\Common.Fabric\Common.Fabric.csproj` ProjectReference.

**Build:** 0 errors (MSB3277 warnings only).

Pre-existing breakage fixed to reach 0 errors: `Program.cs` was written
against Swashbuckle 6.x / Microsoft.OpenApi 1.x but the repo resolves
Swashbuckle.AspNetCore 10.2.3 + Microsoft.OpenApi 2.7.5 (namespaces
flattened to `Microsoft.OpenApi`, `OpenApiSecurityScheme.Reference`
removed, `AddSecurityRequirement` now takes
`Func<OpenApiDocument, OpenApiSecurityRequirement>`). Updated the using,
the security-requirement block (`OpenApiSecuritySchemeReference("Bearer")`
+ `List<string>` scopes) and the lambda overload. No behavioural change.

### 11. `KoreNet.Sovereign.Core` — CommonwealthReserveService — **WIRED**

New `Services/CommonwealthTruthGuards.cs`. `Services/CommonwealthReserveService.cs`
`DisburseBackstopAsync` (~line 162): `InstructionHash` over the
canonical disbursement, `GateDisbursementAsync` (dedupe + decision
authority) before the backstop drawdown, `RecordDisbursementAsync`
evidence on execution, `CompleteAsync` after commit; denial fails closed,
exceptions mark indeterminate.

**Build:** 0 errors.

### 12. `WCF-Integration/Modern-WCF` — **WIRED**

New `src/Infrastructure/WcfTruthGuards.cs`. `src/Infrastructure/PaymentProcessingService.cs`:

- `ProcessPaymentAsync` (~line 38): `InstructionHash(request)` →
  `GateAsync` before processor dispatch; `RecordTransportAckAsync` +
  `CompleteAsync` on success; `MarkFailedAsync` on pre-rail failure;
  `DuplicateExecutions.MarkIndeterminateAsync` on exception.
- `GenerateSWIFTMT103Async` (~line 118): documented as a message-format
  builder only — it performs no money movement, so no truth gate is
  required (noted in code).
- `src/Services/PaymentService.cs` `GetPaymentStatusAsync`: fixed to
  return the real persisted status instead of a stubbed value (status
  reads must reflect truth-store outcomes, not optimistic defaults).

csproj: added `..\..\..\..\Common.Fabric\Common.Fabric.csproj`
ProjectReference and `Microsoft.Extensions.Caching.StackExchangeRedis`
PackageReference (required by `AddStackExchangeRedisCache`).

Pre-existing breakage fixed to reach 0 errors (all unrelated to truth
wiring, all compile-only):

- `Program.cs`: removed dead gRPC client stubs referencing missing
  `Fabric.FabricClient` types; fixed `ServiceMetadataBehavior`
  resolution.
- `Infrastructure/HealthChecks.cs`: `DistributedCache.SetAsync` overload
  corrected to pass `DistributedCacheEntryOptions`; fixed `testKey`
  initialization.
- `Infrastructure/RabbitMQService.cs`: added missing
  `using Common.Fabric.Messaging;` for `IRabbitMQService`.
- `Infrastructure/BlockchainIntegrationService.cs`: `decimal * double`
  literals → `decimal` (`1e18m`, `1e6m`) at lines ~172, ~231.

**Build:** 0 errors (1 MSB3277 warning).

### 13. `EmiratesIslamicBank.Module` — **WIRED**

New `Services/EIBTruthGuards.cs`. `Services/EIBDirectSettlementService.cs`
(direct-settlement path behind `EIBDirectSettlementController`):
`InstructionHash(request, transactionId)` → `GateAsync` before settlement
execution (~line 120); `RecordTransportAckAsync` + `CompleteAsync` on
success; `MarkFailedAsync` / `MarkIndeterminateAsync` on the failure and
exception paths.

**Build:** 0 errors.

### 14. `PayBlockX.Module` — **WIRED**

New `Services/PayBlockXTruthGuards.cs`. `Services/IPayBlockXService.cs`
(implementation): `InitiatePaymentAsync` and `SettlePaymentAsync` both
route through `GateAsync` — initiate dedupes on payment identity +
instruction hash; settle dedupes on settlement identity and requires the
decision-ledger authorisation before the settled state is written.

**Build:** 0 errors.

### 15. `KoreNow.Module` — **WIRED**

New `Services/KoreNowTruthGuards.cs`. `Controllers/V8GatewayController.cs`
`Transfer` (~line 113) runs the KYC → escrow → MT103 → ledger → anchor
pipeline through `IKoreNowSwiftUniversalSettlementService`; the truth
gates were inserted inside
`Services/KoreNowSwiftUniversalSettlementService.cs`
`ExecuteSwiftUniversalSettlementAsync` (~lines 169–300) so every pipeline
step — including the MT103→ledger transition — passes through
`InstructionHash` → `GateAsync` → `RecordTransportAckAsync` /
`CompleteAsync`, with `MarkFailedAsync` / `MarkIndeterminateAsync` on the
failure and exception paths. Gating at the service choke point covers the
controller and any other caller.

`Services/KoreNowPaymentEvidenceService.cs`: fixed a pre-existing
compile break — `PaymentStatus` (7-param record in
`Services/IKoreNowService.cs`) was constructed with 12 arguments; now
constructed with the correct signature. The richer evidence payload
(`evidence.Clone()`, leg states) is still published via the event bus
and audit log immediately above the return, so no evidence is lost.

**Build:** 0 errors.

### 16a. `UAL.Module` — **WIRED**

New `Services/UALTruthGuards.cs`. `Controllers/UALController.cs`:

- `ProcessPayment` (~line 67): `PaymentInstructionHash` → `GateAsync` →
  `RecordTransportAckAsync` + `CompleteAsync` on success;
  `MarkFailedAsync` on failure.
- `InitiateSettlement` (~line 126): `SettlementInstructionHash` →
  `GateAsync` → same evidence/complete/failure sequence.

**Build:** 0 errors.

### 16b. `KorePaymentMirror.Module` — reporting evidence classes — **WIRED**

`Models/PaymentMirrorModels.cs` / `Events/PaymentMirrorEvents.cs`: mirror
events now carry `SettlementEvidenceClass? EvidenceClass` so downstream
consumers cannot collapse evidence classes. `Services/KorePaymentMirrorService.cs`
tags emitted events `TransportAck` or `RailSettlement` only (~lines 203,
234, 318, 381, 405). `BeneficiaryCredit` / `EndToEndCompletion` are never
assigned — no authenticated evidence channel exists on this reporting
path.

**Build:** 0 errors.

### 16c. `EdgeNode.Service` — routing decisions → decision ledger — **WIRED**

New `Services/EdgeNodeTruthGuards.cs` (decision-ledger-backed routing
decision recorder — Common.Fabric exposes no `OutcomeDecisionLog` type, so
the durable `InMemoryInternalOutcomeDecisionLedger` is used directly).

- `Services/JurisdictionRouter.cs`: `RouteTransaction` /
  `RouteByCountries` became async `RouteTransactionAsync` /
  `RouteByCountriesAsync`; every routing decision is recorded via
  `RecordRoutingDecisionAsync` (~line 120) before the `RoutingDecision`
  is returned — routing outcomes are now durable, auditable decisions.
- `Controllers/RoutingController.cs`: both endpoints pass `CancellationToken`
  through to the async router.
- `Services/TransactionRelayService.cs`: relay step 1 calls
  `RouteTransactionAsync` so relayed payments inherit the recorded
  routing decision.

csproj: added `..\Common.Fabric\Common.Fabric.csproj` ProjectReference.

**Build:** 0 errors.

### 16d. `LIFE.Orchestrator` — lane-step decisions — **WIRED**

New `Services/LifeTruthGuards.cs`. `Services/LaneStepInvoker.cs`: every
lane step (`SATOSHI.Settle`, `KoreLedger.Post`, disburse lanes in
`Services/LifeServices.cs`) now computes `StepInstructionHash(step,
request)` and records a durable per-step decision via
`RecordStepDecisionAsync` (~lines 93–94) before the step executes —
settlement-lane steps can no longer advance without a recorded,
authorised outcome decision.

**Build:** 0 errors.

---

## DOCUMENTED, NOT COMPILED — root executors

`ExecuteTransfersServerSide.cs`, `ExecuteSwiftTransfersDirectly.cs`,
`azure-functions-korenet-v777.cs` (repo root) are standalone executor
scripts with **no `.csproj`** — they are not compiled by any project or
solution, so truth guards cannot be wired into them in place. Each file
now carries a `TRUTH-ADOPT (W5-TRUTH-CSHARP-B)` header block marking it
**DO NOT EXECUTE**: it moves money with no dedupe, no live-posture check,
no evidence register and no outcome decision, and any port into a real
project must wire `Common.Fabric` SettlementTruth guards at the
submission boundary and fail closed. Recommended action: delete the files
or port them into a governed project.

---

## Build summary

| # | Project | Errors |
|---|---|---|
| 1 | Banks.Module | 0 |
| 2 | Banking.Module | 0 |
| 3 | CorridorManagement.Module | 0 |
| 4 | NodeManagement.Module | 0 |
| 5 | ToggleManagement.Module | 0 |
| 6 | UnifiedAccountView.Module | 0 |
| 7 | SettlementClearing.Module | 0 |
| 8 | NostroManagement.Module | 0 |
| 9 | KoreNet.JPM.Totality/kore-jpm-gateway-v2 | 0 |
| 10 | KoreNet.Sovereign.Core | 0 |
| 11 | WCF-Integration/Modern-WCF (KoreNet.WCF) | 0 |
| 12 | EmiratesIslamicBank.Module | 0 |
| 13 | PayBlockX.Module | 0 |
| 14 | KoreNow.Module | 0 |
| 15 | UAL.Module | 0 |
| 16 | KorePaymentMirror.Module | 0 |
| 17 | EdgeNode.Service | 0 |
| 18 | LIFE.Orchestrator | 0 |

**18 projects built, 0 errors.** Remaining diagnostics are pre-existing
MSB3277 assembly-version warnings (Common.Fabric / KoreChain.Validators
duplicate-resolution noise) unchanged by this work.

## Files added

- `Banks.Module/Services/KmaUmaTruthGuards.cs`
- `Banking.Module/Services/KmaUmaTruthGuards.cs`
- `CorridorManagement.Module/Services/KmaUmaTruthGuards.cs`
- `NodeManagement.Module/Services/KmaUmaTruthGuards.cs`
- `ToggleManagement.Module/Services/KmaUmaTruthGuards.cs`
- `UnifiedAccountView.Module/Services/KmaUmaTruthGuards.cs`
- `SettlementClearing.Module/Services/KmaUmaTruthGuards.cs`
- `SettlementClearing.Module/Services/SettlementClearingTruthGuards.cs`
- `NostroManagement.Module/Services/KmaUmaTruthGuards.cs`
- `KoreNet.JPM.Totality/kore-jpm-gateway-v2/Services/JpmTruthGuards.cs`
- `KoreNet.Sovereign.Core/Services/CommonwealthTruthGuards.cs`
- `WCF-Integration/Modern-WCF/src/Infrastructure/WcfTruthGuards.cs`
- `EmiratesIslamicBank.Module/Services/EIBTruthGuards.cs`
- `PayBlockX.Module/Services/PayBlockXTruthGuards.cs`
- `KoreNow.Module/Services/KoreNowTruthGuards.cs`
- `UAL.Module/Services/UALTruthGuards.cs`
- `EdgeNode.Service/Services/EdgeNodeTruthGuards.cs`
- `LIFE.Orchestrator/Services/LifeTruthGuards.cs`

## Files modified (truth wiring)

- 8× `*KmaUmaIntegration.cs` (see table above)
- `SettlementClearing.Module/Services/SettlementClearingService.cs`
- `KoreNet.JPM.Totality/kore-jpm-gateway-v2/Services/JPMPaymentGatewayService.cs`
- `KoreNet.Sovereign.Core/Services/CommonwealthReserveService.cs`
- `WCF-Integration/Modern-WCF/src/Infrastructure/PaymentProcessingService.cs`
- `WCF-Integration/Modern-WCF/src/Services/PaymentService.cs`
- `EmiratesIslamicBank.Module/Services/EIBDirectSettlementService.cs`
- `PayBlockX.Module/Services/IPayBlockXService.cs`
- `KoreNow.Module/Services/KoreNowSwiftUniversalSettlementService.cs`
- `UAL.Module/Controllers/UALController.cs`
- `KorePaymentMirror.Module/Models/PaymentMirrorModels.cs`,
  `Events/PaymentMirrorEvents.cs`, `Services/KorePaymentMirrorService.cs`
- `EdgeNode.Service/Services/JurisdictionRouter.cs`,
  `Services/TransactionRelayService.cs`, `Controllers/RoutingController.cs`
- `LIFE.Orchestrator/Services/LaneStepInvoker.cs`
- `ExecuteTransfersServerSide.cs`, `ExecuteSwiftTransfersDirectly.cs`,
  `azure-functions-korenet-v777.cs` (DO-NOT-EXECUTE headers)

## Pre-existing compile fixes (required to reach 0 errors; no behaviour change)

- `KoreNet.JPM.Totality/kore-jpm-gateway-v2/Program.cs` — Microsoft.OpenApi
  2.x / Swashbuckle 10 API migration (see §10).
- `WCF-Integration/Modern-WCF/src/Program.cs` — removed dead gRPC stubs,
  fixed `ServiceMetadataBehavior`.
- `WCF-Integration/Modern-WCF/src/Infrastructure/HealthChecks.cs` —
  `SetAsync` overload + `testKey`.
- `WCF-Integration/Modern-WCF/src/Infrastructure/RabbitMQService.cs` —
  missing `using Common.Fabric.Messaging;`.
- `WCF-Integration/Modern-WCF/src/Infrastructure/BlockchainIntegrationService.cs`
  — `decimal * double` → decimal literals.
- `KoreNow.Module/Services/KoreNowPaymentEvidenceService.cs` — `PaymentStatus`
  ctor arity (12 → 7 args).
- csproj: `Common.Fabric` ProjectReference added to
  `kore-jpm-gateway-v2`, `KoreNet.WCF`, `EdgeNode.Service`;
  `Microsoft.Extensions.Caching.StackExchangeRedis` added to `KoreNet.WCF`.
  (`packages.lock.json` files regenerated accordingly.)

## Notes / follow-ups

- `BeneficiaryCredit` and `EndToEndCompletion` evidence classes remain
  unminted everywhere in this wave — by design, pending an authenticated
  beneficiary-credit evidence channel.
- The three root executors should be deleted or ported into a governed
  project; they currently cannot be executed safely.
- `KoreNowPaymentEvidenceService` still returns a minimal `PaymentStatus`
  (amount/currency zeroed); consider extending the record if callers need
  the convergence detail synchronously — the full evidence is already on
  the event bus.
