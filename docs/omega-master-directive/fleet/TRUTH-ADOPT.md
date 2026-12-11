# TRUTH-ADOPT — Settlement-Truth Wiring Evidence Summary

**Agent:** TRUTH-ADOPT (fleet agent under Benjii Prime)
**Scope:** Wire the settlement-truth contract into every reachable payment/settlement
path so code cannot claim "internally settled / credited / finalised", vault delivery,
or completion without an evidence-backed decision record. Replace canned-success
stubs with truthful fail-closed behaviour (`blocked: <dependency>` where a channel
is not wired).
**Contract source:** `Common.Fabric/SettlementTruth/PaymentTruthControls.cs` (this
agent) + `PaymentTruthGuards.cs` (TRUTH-CORE agent — the two control layers share
`PaymentTruthDecision` / `PaymentTruthDecisionRecord`; see `TRUTH-CORE.md`).

---

## Shared contract applied

Every completion/credit/finality claim requires a `PaymentTruthDecisionRecord`:
`{decision: FailClosed|AcceptForPurpose, scope, ruleId+version, evidenceRef,
decider, nextAuthorisedAction}`. Absent or ambiguous → `FailClosed` on the claim,
`ReconciliationPermitted = true` so reconciliation continues.

`TransportAck`, `RailSettlement`, `DestinationPosting`, `BeneficiaryCredit`,
`InternalVaultDelivery`, `EndToEndCompletion` are recorded as **separate facts** via
`PaymentTruthControls.NewFact` / `BuildOutcome` → `PartialSettlementOutcome`.
`IsComplete` is true only with a `BeneficiaryCredit` fact (or vault delivery where
the instruction explicitly named that vault). `ISettlementExecutionGuard` provides
no-second-execution semantics per payment identity.

---

## Per-module changes

### Common.Fabric / SettlementTruth

| File | Change | Control applied | Canned/stub replaced |
|---|---|---|---|
| `PaymentTruthControls.cs` | **New** | Decision record, `EvaluateCompletionClaim`, `EvaluateVaultCreditPromotion`, `HashBeneficiaryIdentity` + `VerifyBeneficiaryIdentity` (post-auth mutation rejected), `NewFact`/`BuildOutcome` partial outcomes, `ISettlementExecutionGuard`/`InMemorySettlementExecutionGuard` | n/a — new control layer |
| `TreasuryBypassService.cs` | Modified | Bridge execution now requires an evidence-backed decision; internal treasury movement is never reported as beneficiary credit | Executed-status could be set without real transfer evidence → now `blocked: <dependency>` fail-closed |
| `GlobalVaultSyncService.cs` | Modified | HTTP sync success recorded as `InternalVaultDelivery` fact only; never promoted to `BeneficiaryCredit`/finality unless the instruction named the vault (`EvaluateVaultCreditPromotion`) | Successful sync response treated as credit → now truthfully scoped to vault sync |
| `ProofAcceptanceEngineService.cs` | Modified | Accepted proofs record evidence facts and require a decision before any completion claim; proof acceptance ≠ beneficiary credit | Proof acceptance silently advancing settlement state |
| `SettlementTruthModels.cs` | Modified | Supporting model additions for truth records/facts | — |

### Fabric.Data

| File | Change | Control applied |
|---|---|---|
| `Data/Models/ReconciliationRecordEntity.cs` | Added `MISSING_EVIDENCE` exception type | Reconciliation can now truthfully record missing external evidence instead of matching |

### KoreSettlement.Module

| File | Change | Canned/stub replaced |
|---|---|---|
| `Services/KoreSettlementService.cs` | `ProcessAsync` no longer returns generic `"Operation completed successfully"`; routed through truth controls / real dependency | Canned-success stub |
| `Services/KoreSettlementGrpcService.cs` | Removed `IsFinal = FinalityTimeSeconds < 60` formula-based finality and hard-coded `SettlementStatus.Completed`; removed fabricated MT910/payment-initiation fields and client-secret placeholders; missing dependencies return blocked/fail-closed | Fabricated finality + completion + payment data |
| `Services/RealTimeSettlementService.cs` | Ack vs settlement vs credit kept as distinct outcomes | — |
| `Services/MultiChannelClearingService.cs` | Channel ack not promoted to settlement/credit claims | — |

### SettlementClearing.Module

| File | Change | Canned/stub replaced |
|---|---|---|
| `Services/SettlementClearingService.cs` | `ExecuteFlashSettlementAsync` no longer defaults a missing tx hash to a generated `0x…` value; absent chain evidence fails closed | Synthetic transaction-hash success |

### AtomicSettlement.Module

| File | Change | Canned/stub replaced |
|---|---|---|
| `Services/AtomicSettlementService.cs` | Completion/vault paths evaluated through decision records and the execution guard; pre-existing `"Not configured. Fail closed."` behaviour preserved | — (was already partially fail-closed; wired to shared contract) |

### PaymentFinality.Module

| File | Change | Canned/stub replaced |
|---|---|---|
| `Services/PaymentFinalityService.cs` | `ExecuteBookingInstructionAsync` no longer mints `GL-{KoreId}-{ts}`/`SL-{KoreId}-{ts}` posting refs or flips status to `EXECUTED` without posting evidence — returns `blocked: gl-posting-executor` (fail-closed decision record attached); economic-finality transitions require `EvaluateCompletionClaim`; initiation/state transitions idempotent | Fabricated GL/sub-ledger posting references and auto-EXECUTED status |
| `Services/ReconciliationEngineService.cs` | Full-chain, nostro↔GL and GL↔sub-ledger reconciliations record `MISSING_EVIDENCE`/exception when external balance evidence is unavailable | Missing evidence previously marked `MATCHED` |

### KoreIdBankSettlement.Module

| File | Change | Control applied |
|---|---|---|
| `Orchestration/ForceResettleOrchestrator.cs` | New `BuildTruthOutcome` maps each REAL step result to its distinct fact (settlement finality → `RailSettlement`, bank ack → `TransportAck`, PCR `CONFIRMED` → `DestinationPosting`); `EndToEndCompletion` decision is `FailClosed` unless a `BeneficiaryCredit` fact exists | Overall `SUCCESS` no longer silently implies beneficiary credit |
| `Models/ForceBankSettlementResponse.cs` | Added `SettlementTruth` (`PartialSettlementOutcome`) so the API exposes "rail final + credit outstanding" explicitly | — |
| `KoreIdBankSettlement.Module.csproj` | Added missing `Npgsql 10.0.1` PackageReference — **pre-existing compile defect** (`PaymentConfirmationReconciler.cs`, `ForcedSettlementAttemptStore.cs` already used Npgsql; project never built) | — |

The module's existing posture was already strong: PCR surfaces real
`CONFIRMED/PENDING/NOT_FOUND/UNCONFIRMED`, `NO_UETR` when no reference exists,
distributed-cache idempotency, operator-beneficiary account mismatch rejection, and
fail-closed audit persistence. Wiring was kept minimal — the truth outcome makes the
ack-vs-credit separation explicit in the API response.

### KoreLedger

| File | Change | Canned/stub replaced |
|---|---|---|
| `KoreEcoSystem/repos/KoreLedger/src/KoreLedger.Core/Services/LedgerService.cs` | `PostEntryAsync` dedupes on `(transactionId, entryType)` — returns the existing entry on retry instead of minting a new `entryId` + duplicate post (in-memory and Postgres paths) | Double execution of the same payment identity on retry/callback |
| `KoreEcoSystem/repos/KoreLedger/src/KoreLedger.Core/KoreLedger.Core.csproj` | Added missing `Npgsql 10.0.1` PackageReference — **pre-existing compile defect** | — |

`KoreLedger.Module` was audited and left unchanged: it is a SHADOW-mode client that
echo-verifies every returned id/hash (`EnsureMatches`), requires
`executionMode=SHADOW`, refuses `COMPLETED` without `progressPercent=100` +
`completedAt`, and derives ids deterministically from `idempotencyKey` — already
fail-closed and non-fabricating.

---

## Build verification

| Project | Result |
|---|---|
| `Common.Fabric` | Built green by TRUTH-CORE agent; consumed as dependency by all module builds below |
| `KoreSettlement.Module` | **0 errors** (0 warnings) |
| `SettlementClearing.Module` | **0 errors** (1 pre-existing `MSB3277` Azure.Identity conflict) |
| `AtomicSettlement.Module` | **0 errors** (1 pre-existing `MSB3277` Azure.Identity conflict) |
| `PaymentFinality.Module` | **0 errors** (0 warnings) — after fixing CS0161 in `ExecuteBookingInstructionAsync` |
| `KoreIdBankSettlement.Module` | **0 errors** after csproj Npgsql fix (1 pre-existing `MSB3277`) |
| `KoreEcoSystem/repos/KoreLedger/src/KoreLedger.Core` | **0 errors** after csproj Npgsql fix (NU1902/NU1903 Pkcs advisories, pre-existing) |

## Remaining blockers

1. **`ExecuteBookingInstructionAsync` (PaymentFinality)** — truthfully returns
   `blocked: gl-posting-executor`. A real GL/sub-ledger posting channel must be
   wired before booking instructions can legitimately reach `EXECUTED`.
2. **`KoreSettlement.Module/webhook_handler.go`** — `handleSettlementCompleted` /
   `handleSettlementFailed` remain empty stubs (they don't fabricate, but no
   settlement-completion fact is recorded on bank callbacks).
3. **`InMemorySettlementExecutionGuard` / TRUTH-CORE in-memory stores** —
   process-wide only. Cross-instance failover dedupe requires the durable
   backend substitution (Azure-managed Redis per `SettlementTruthProductionGuard`).
4. **External dependencies** — Fabric.Data ledger API, PCR endpoint, SWIFT/Fedwire
   gateways, KoreChain anchors: where absent the code now reports
   `blocked: <dependency>` rather than success; live end-to-end evidence awaits
   those channels.
5. **`TreasuryBypassService`** — bridge execution stays blocked until a real
   transfer-dependency channel supplies the required evidence.
6. Pre-existing warnings left in place: `MSB3277` Azure.Identity 1.14.1/1.14.2
   conflicts across module builds; NU1902/NU1903 `System.Security.Cryptography.Pkcs`
   advisories in `KoreLedger.Core`.

## Untouched per directive

`.github/agents`, `AGENTS.md`, `config/krpt`, PNR preflight logic — unchanged.
`kapi-ctx*/_acr-ctx/archive` duplicates — ignored.
