# W7-TREASURYCRYPTO — TreasuryCryptoPurchaseOrchestrator terminal-state truth gating

**Wave:** 7 · **Agent:** W7-TREASURYCRYPTO · **Branch:** `fix/omega-portal-img`
**Scope:** `*.cs` only. No gate logic touched. No commits.

---

## 1. The defect

`TreasuryCryptoPurchaseOrchestrator`
(`Common.Fabric/Services/TreasuryCryptoPurchase/TreasuryCryptoPurchaseOrchestrator.cs`)
drove the Citi-NY-USD → USDT ERC20 purchase workflow
(`KoreNet.API/Controllers/TreasuryCryptoPurchaseController.cs` →
`ITreasuryCryptoPurchaseOrchestrator`, registered in
`Common.Fabric/DependencyInjection.cs:884`) with **zero settlement-truth
wiring** — the same residual class wave-5 closed in the controller layer
(`Treasury.Module/Services/TreasuryCryptoService.cs` +
`Treasury.Module/Services/TreasuryTruthGuards.cs`).

Specific false-truth paths found:

1. **Ambiguous outcome reported as COMPLETED.** After the ERC20 withdrawal was
   submitted (txid assigned), `WaitForConfirmationsAsync` timing out or
   returning fewer than the required 12 confirmations only produced a
   `LogWarning`; execution then unconditionally set
   `intent.Status = COMPLETED`, `CompletedAt`, emitted `CryptoPurchase.Completed`
   and returned `Success = true`. A stuck/replaced transaction was reported as
   a completed purchase.
2. **No evidence facts at any stage.** Fedwire ack (OMAD), Fedwire settlement,
   liquidity credit, market fill and on-chain confirmation were all
   connector-self-reported booleans. `SETTLED` / `CREDITED` / `COMPLETED` were
   asserted with nothing recorded in the settlement-evidence register.
3. **No internal-outcome decision.** `COMPLETED` (and `CREDITED`) advanced the
   workflow with no durable `PaymentTruthDecisionRecord` — absent authority
   could not fail closed.
4. **No duplicate-execution guard.** `ExecuteIntentAsync` had no
   payment-identity dedupe; concurrent/replayed executions of the same
   approved intent were not blocked at the guard layer.
5. **No indeterminate marking.** Exceptions and step failures after rail
   submission propagated with no indeterminate record, so resubmission state
   was untracked.

## 2. The fix

### New guard surface — `TreasuryCryptoPurchaseTruthGuards.cs`

New file `Common.Fabric/Services/TreasuryCryptoPurchase/TreasuryCryptoPurchaseTruthGuards.cs`,
internal static, same wrapper style as
`Treasury.Module/Services/TreasuryTruthGuards.cs`. Process-wide guards
resolved through `PaymentTruthStores`:

- `InMemoryDuplicateExecutionGuard DuplicateExecutions`
- `InMemorySettlementEvidenceRegister EvidenceRegister`
- `InMemoryInternalOutcomeDecisionLedger DecisionLedger`

Each facade resolves durable JSONL backing when
`PaymentTruth:StoreDirectory` / `SettlementTruth:DurableStoreDirectory` /
`KORENET_PAYMENT_TRUTH_STORE_DIR` (et al.) is configured; in-memory only
non-Production; **Production without a durable path fails closed at
resolution** (`PaymentTruthDurableStores.cs`). Helpers mirror the wave-5
module: `InstructionHash`, `RecordEvidenceAsync`,
`AuthorizeInternalOutcomeAsync` (decider `Common.Fabric.TreasuryCryptoPurchase`,
`RuleId`/`RuleVersion` from `PaymentTruthControls`).

### Orchestrator wiring (`ExecuteIntentAsync`)

- **Dedupe gate** before Fedwire submission: `PaymentExecutionIdentity`
  = `correlationId` + instruction hash binding amount, destination wallet,
  network, asset, rail, idempotency key. Denied → `Success=false`,
  `DUPLICATE_EXECUTION`, no state change.
- **TransportAck** recorded after Fedwire OMAD; rejection throws →
  indeterminate.
- **RailSettlement** recorded from the Fedwire settlement report; the
  `SETTLED` transition additionally requires the fact to project
  `RailSettled` in the evidence register — connector self-report alone can no
  longer advance the state.
- **CREDITED** now requires a durable internal-outcome decision
  (scope `TreasuryCryptoPurchase.LiquidityCredited`,
  `ProposedInternalOutcome.InternallyCredited`, evidence = ledger entry
  hash). Denied → intent stays `SETTLED`, execution marked indeterminate,
  `TRUTH_DECISION_DENIED`.
- **COMPLETED** requires: (a) `WaitForConfirmationsAsync` success AND
  confirmations ≥ `RequiredConfirmations`; (b) a recorded
  `DestinationPosting` fact (on-chain confirmed delivery to the instructed
  wallet — txid as payload ref); (c) a durable decision
  (scope `TreasuryCryptoPurchase.PaymentCompleted`,
  `InternallyFinalised`, next leg `ADVANCE_TO_COMPLETED`). Denied → stays
  `CREDITED`, indeterminate, `TRUTH_DECISION_DENIED`.
- **Ambiguous → indeterminate, never success:** confirmation timeout /
  under-confirmation returns `Success=false`,
  `CONFIRMATION_INDETERMINATE`, intent remains `CREDITED`, withdrawal stays
  `CONFIRMED_ONCHAIN`, execution marked indeterminate. The withdrawal-failure
  branch and the catch-all also mark indeterminate; `MarkCompletedAsync`
  (evidence = txid) only on the fully evidenced COMPLETED path.

## 3. Evidence classes enforced

| Stage | Evidence class recorded | Gate |
|---|---|---|
| Fedwire ack (OMAD) | `TransportAck` | fact must be accepted |
| Fedwire settlement | `RailSettlement` | `SETTLED` requires projected `RailSettled` |
| On-chain confirmed withdrawal | `DestinationPosting` | `COMPLETED` requires accepted fact |
| Liquidity credit → `CREDITED` | — (internal outcome) | durable `InternallyCredited` decision |
| Workflow → `COMPLETED` | — (internal outcome) | durable `InternallyFinalised` decision |

`BeneficiaryCredit` and `EndToEndCompletion` are **never minted** — the
register would reject them anyway (`Authenticated=false` facts fail
`CREDIT_EVIDENCE_NOT_AUTHENTICATED`), and no authenticated
beneficiary-credit channel exists on this path. Same posture as wave-5.

## 4. Files changed

- `Common.Fabric/Services/TreasuryCryptoPurchase/TreasuryCryptoPurchaseTruthGuards.cs` — **new**
- `Common.Fabric/Services/TreasuryCryptoPurchase/TreasuryCryptoPurchaseOrchestrator.cs` — guard wiring (using + ~200 lines across execute path)
- `Common.Fabric.Tests/Services/TreasuryCryptoPurchaseOrchestratorTruthTests.cs` — **new**, 3 tests

## 5. Build / test receipts

```
dotnet build Common.Fabric/Common.Fabric.csproj -v q
  Build succeeded. 0 Warning(s) 0 Error(s)   (15.07s)

dotnet build Common.Fabric.Tests/Common.Fabric.Tests.csproj -v q
  Build succeeded. 0 Warning(s) 0 Error(s)   (7.01s)

dotnet test Common.Fabric.Tests/Common.Fabric.Tests.csproj --no-build \
  --filter "FullyQualifiedName~TreasuryCryptoPurchaseOrchestratorTruthTests"
  Passed!  Failed: 0, Passed: 3, Skipped: 0, Total: 3  (785 ms)
```

Tests cover: under-confirmed withdrawal → `CONFIRMATION_INDETERMINATE` +
`CREDITED` (not COMPLETED); timed-out confirmation → same; fully confirmed →
`COMPLETED`.

## 6. Notes / residual

- `SETTLED` remains a rail-reported state (Fedwire settlement report) — now
  backed by a recorded `RailSettlement` fact rather than bare connector
  trust. Beneficiary-side finality is intentionally not claimed.
- `Treasury.Module/Services/TreasuryCryptoService.cs` (the parallel in-memory
  intent service) already carries the wave-5 guards; this change brings the
  repository-backed orchestrator to the same posture.
- `ITreasuryCryptoPurchaseRepository` production impl
  (`FabricDataTreasuryCryptoPurchaseRepository`) untouched; truth state lives
  in the payment-truth stores, not the intent repository.
