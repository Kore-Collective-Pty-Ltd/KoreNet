# W4 — Durable Payment-Truth Guard Stores (C#)

Remediates the W3-TRUTH-CSharp caveat: the guards wired in wave-3 were
**in-memory only** — dedupe records, evidence registers, decision ledgers,
atomicity state and execution-guard records died on restart. In production
that means lost dedupe → double-execution risk.

## What changed

All changes are inside `Common.Fabric/SettlementTruth/` plus one test file.
No wave-3 module files were touched; no KoreNet.API controllers touched; no
git commit made.

### New files

- `Common.Fabric/SettlementTruth/PaymentTruthDurableStores.cs`
  - `PaymentTruthStores` — static resolver. Configuration keys
    `PaymentTruth:StoreDirectory`, `SettlementTruth:DurableStoreDirectory`,
    `PaymentTruth:DurableStoreDirectory`; env vars
    `KORENET_PAYMENT_TRUTH_STORE_DIR`, `SETTLEMENT_TRUTH_STORE_DIR`,
    `PAYMENT_TRUTH_STORE_DIR`. Store files land under
    `<base>/payment-truth/*.jsonl`.
  - `JsonlAppendStore` — append-only JSONL writer: `FileStream.Flush(true)`
    (fsync) per append, cross-process `<path>.lock` lockfile
    (`FileShare.None`, bounded retry, fail-closed `TimeoutException` on
    timeout), tolerant reload that ignores only a torn trailing line.
    Mirrors `services/shared/payment_truth.py` `JsonlDedupeStore`.
  - Durable decorators implementing the existing interfaces:
    `DurableSettlementEvidenceRegister`, `DurableInternalOutcomeDecisionLedger`,
    `DurableAtomicityGuard`, `DurableDuplicateExecutionGuard`,
    `DurableSettlementExecutionGuard`. Each wraps a memory core, appends
    every accepted mutation inside the lockfile critical section, and replays
    its log on construction.
- `Common.Fabric/SettlementTruth/PaymentTruthServiceCollectionExtensions.cs`
  - `AddPaymentTruthGuards(this IServiceCollection, IConfiguration?)`
    registers all five guard contracts as singletons resolved through
    `PaymentTruthStores`.
- `Common.Fabric.Tests/SettlementTruth/PaymentTruthDurableStoresTests.cs`
  - 10 focused xunit tests: restart-survival for every store, dedupe
    completed/indeterminate blocks surviving restart, resolver posture
    (memory fallback, durable selection, production fail-closed), and the
    env-driven facade path the wave-3 statics actually use.

### Edited files

- `PaymentTruthGuards.cs` — the four `InMemory*` classes were renamed to
  `Memory*` cores (`MemorySettlementEvidenceRegister`,
  `MemoryInternalOutcomeDecisionLedger`, `MemoryAtomicityGuard`,
  `MemoryDuplicateExecutionGuard`) and gained `internal` restore hooks
  (`RestoreFact`, `RestoreDecision`). New public `InMemory*` facades keep the
  original names/signatures and delegate to `PaymentTruthStores.Resolve*`.
- `PaymentTruthControls.cs` — same treatment for
  `InMemorySettlementExecutionGuard` → `MemorySettlementExecutionGuard` +
  facade.

## Resolution semantics (fail-closed)

| Condition | Result |
|---|---|
| Durable path configured (any env) | Durable JSONL store |
| No path + non-Production env | In-memory core (fallback) |
| No path + `ASPNETCORE_ENVIRONMENT`/`DOTNET_ENVIRONMENT`/`KORENET_ENVIRONMENT` = `Production` | `InvalidOperationException` — host fails closed at guard construction/DI resolution |

## Why facades instead of DI-only

Wave-3 consumers do **not** depend on the interfaces — they hold static
fields (`RtgsTruthGuards.DuplicateExecutions`,
`PnrEmergencyPayrollPaymentRailExecutor.*`, `s_duplicateGuard` in
Sentinel.Core, `IMessagingRailAdapter.EvidenceRegister`, plus
KoreSettlement.Module, PaymentFinality.Module, AtomicSettlement.Module and
TreasuryBypassService). Since those files were off-limits, the `InMemory*`
classes themselves now resolve durable backing at construction — every
existing consumer picks up durability with zero code changes, and DI hosts
can additionally use `AddPaymentTruthGuards`.

## Verification

- `dotnet build Common.Fabric` — 0 warnings, 0 errors
- `dotnet build RTGSConnector.Module` — 0 errors
- `dotnet build Sentinel.Core`, `KoreOps.PNR.Module`,
  `MessagingRail.Adapters.Module` — 0 errors each
- `dotnet test Common.Fabric.Tests --filter SettlementTruth` —
  **49/49 passed** (39 pre-existing + 10 new)

## Ops note

Set `KORENET_PAYMENT_TRUTH_STORE_DIR` (or `PaymentTruth:StoreDirectory`) to a
persistent volume **before** deploying to Production, or the guards will
fail closed on startup by design.
