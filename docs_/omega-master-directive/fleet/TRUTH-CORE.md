# TRUTH-CORE — Settlement-Truth Control Library Evidence Summary

**Agent:** TRUTH-CORE (fleet agent under Benjii Prime)
**Scope:** Core settlement-truth controls in `Common.Fabric/SettlementTruth/` + xUnit coverage in `Common.Fabric.Tests/SettlementTruth/`
**Status:** Implemented, compiles, all tests green.

---

## Files

| File | Change |
|---|---|
| `Common.Fabric/SettlementTruth/PaymentTruthControls.cs` | **Extended (pre-existing TRUTH-ADOPT file).** Added `EndToEndCompletion = 5` to `SettlementFactKind`; added `PaymentIdentity`, `Code` and `ReconciliationPermitted` to `PaymentTruthDecisionRecord` (all additive, ordinal/field-compatible). |
| `Common.Fabric/SettlementTruth/PaymentTruthGuards.cs` | **New.** The five TRUTH-CORE controls, reusing `PaymentTruthDecision` / `PaymentTruthDecisionRecord` / `PaymentTruthControls` factories rather than duplicating them. |
| `Common.Fabric.Tests/SettlementTruth/PaymentTruthControlsTests.cs` | **New.** 28 tests covering every control and the required fail-closed paths. |
| `Common.Fabric.Tests/Messaging/*` (6 test files) | **Fixed pre-existing break:** fake `IMessageBus` implementations were missing `SubscribeToTopicAsync<T>` after the interface gained that member — added no-op stubs so the test project compiles. |

## Controls implemented

1. **`BeneficiaryDestinationInvariant`** (`PaymentTruthGuards.cs`) — `PaymentDestinationRequirement` models the mandated destination (beneficiary account or instructed vault) carrying `AuthenticatedInstructionId` / `AuthorisedAmendmentId` + `DestinationNamingAuthority`. `Evaluate(requirement, actual)` classifies outcomes: `IntermediateCredit` (intermediate ledger/omnibus — never final), `BeneficiaryCredited`, `VaultDelivered` (final only when the instruction/amendment named the vault), `DestinationViolation` (uninstructed vault or wrong destination). Evidence ids travel on every `DestinationEvaluation`.

2. **`SettlementEvidenceClass` + `SettlementEvidenceFact`** — `TransportAck`, `RailSettlement`, `DestinationPosting`, `BeneficiaryCredit`, `EndToEndCompletion` recorded as independent facts via `ISettlementEvidenceRegister` / `InMemorySettlementEvidenceRegister`. `BeneficiaryCredit` (and `EndToEndCompletion`) require authenticated + authoritative evidence matching payment identity + amount + currency; `EndToEndCompletion` additionally requires a prior `BeneficiaryCredit` fact. `ProjectAsync` exposes `PartialOutcome` when rail/destination is final but beneficiary credit is outstanding — the dual-fact case is never collapsed to "settled".

3. **`IInternalOutcomeDecisionLedger` / `InMemoryInternalOutcomeDecisionLedger`** — durable `PaymentTruthDecisionRecord` required before any "internally settled/credited/finalised" or vault outcome advances a workflow. `DecideAsync` auto-fails-closed on: absent authority (`AUTHORITY_ABSENT`), ambiguous authority (`AUTHORITY_AMBIGUOUS`), conflicting prior decision for the same scope (`AUTHORITY_CONFLICTING`), incomplete rule fields (`AUTHORITY_INCOMPLETE`), unnamed next leg (`NEXT_LEG_UNNAMED`), and any attempt to mint beneficiary credit (`INTERNAL_DECISION_CANNOT_MINT_BENEFICIARY_CREDIT`). `AuthorizeAdvancementAsync` enforces that acceptance unlocks **only** the named `NextAuthorisedAction` within the recorded scope; `ReconciliationPermitted` is always true — safe reconciliation continues.

4. **`IAtomicityGuard` / `InMemoryAtomicityGuard`** — `AtomicOperationPlan` + per-leg `AtomicLegRecord` (each irreversible external leg persisted individually). `Committed`/`Finalised`/`Reversed` states require an evidence ref (`LEG_EVIDENCE_REQUIRED`). `EvaluateAsync` exposes `Pending` / `Committed` / `PartiallyCommitted` / `Indeterminate` / `Failed` with `RequiresRecoveryCoordination` (stranded irreversible legs or indeterminate state) and `FinalityClaimable` only when every leg is finalised on evidence. No rollback/reversal/finality claim is possible without evidence.

5. **`IDuplicateExecutionGuard` / `InMemoryDuplicateExecutionGuard`** — dedupes on `PaymentExecutionIdentity` = paymentId + instructionHash. Second execution is denied across retries, concurrent agents, delayed callbacks and failover (`DUPLICATE_IN_FLIGHT`, `DUPLICATE_COMPLETED`). `MarkIndeterminateAsync` models the ambiguous-timeout case: re-submission is blocked (`INDETERMINATE_RESUBMISSION_BLOCKED`) until `ResolveIndeterminateAsync` resolves it **with evidence** — `ConfirmedExecuted` keeps the block permanently; `ConfirmedNotExecuted` abandons the attempt and permits a fresh execution id. A changed instruction hash is a new execution, not a retry.

## Verification

- `dotnet build Common.Fabric -m:1` — **succeeded**, 0 warnings, 0 errors.
- `dotnet build Common.Fabric.Tests -m:1` — **succeeded** (1 pre-existing `Azure.Identity` version-conflict warning in `Rails.Module`, unrelated).
- `dotnet test Common.Fabric.Tests --filter "FullyQualifiedName~PaymentTruthControlsTests"` — **28/28 passed** (254 ms).

Test coverage maps to the required scenarios: internal credit → fail-closed; instructed vault → `VaultDelivered`; uninstructed vault → violation; dual-fact partial outcome; decision-ledger scope enforcement (named-next-leg only, no beneficiary-credit minting, absent/ambiguous/conflicting authority); duplicate prevention; ambiguous timeout → no double submit; plus atomicity evidence-gating and idempotent decision replay.

## Notes / issues encountered

- `PaymentTruthControls.cs` already existed (TRUTH-ADOPT wiring consumed by `TreasuryBypassService`); the controls were implemented in `PaymentTruthGuards.cs` extending that API rather than duplicating `PaymentTruthDecision`/`PaymentTruthDecisionRecord`/`ISettlementExecutionGuard`.
- `Common.Fabric.Tests` had a pre-existing compile break (6 fakes missing `IMessageBus.SubscribeToTopicAsync<T>`) — fixed with stub implementations.
- Initial parallel `dotnet build` hit `MSB4166` node crashes on this machine; `-m:1 -p:BuildInParallel=false` builds reliably.
- All stores ship as in-memory implementations behind interfaces (`ISettlementEvidenceRegister`, `IInternalOutcomeDecisionLedger`, `IAtomicityGuard`, `IDuplicateExecutionGuard`); production must substitute durable backends per `SettlementTruthProductionGuard` (Azure-managed Redis in production).
