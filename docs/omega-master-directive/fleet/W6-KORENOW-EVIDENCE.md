# W6-KORENOW-EVIDENCE — KoreNow Payment-Evidence Truth Return

**Scope:** `KoreNowPaymentEvidenceService.GetStatusAsync` (flagged in wave-5 for
returning a minimal `PaymentStatus` that could overstate evidence), plus sibling
status surfaces in `KoreNow.Module`. No git commit made. `*.cs` only.

## Root cause

`KoreNow.Module/Services/KoreNowPaymentEvidenceService.cs` fetched the upstream
confirmation-fabric convergence document, validated the 11-leg
`deliveryFinalityVector` (PROVEN/REFUTED/UNOBSERVED/UNAVAILABLE/RESTRICTED,
identity + detail-consistency + deliveryFinal cross-checks), published audit +
event-bus evidence — and then **discarded all of it**, returning

```csharp
new PaymentStatus(paymentId, convergence, 0m, string.Empty,
    DateTime.UtcNow, null, null);
```

i.e. `Status` = the raw upstream `convergenceState` string (e.g. `DELIVERY_FINAL`)
with a fabricated `0m`/empty currency and a `CompletedAt`-less shape that read as
a settled/completed payment. Wave-5 commit `2dda7579d4` had already collapsed an
earlier richer return; commit `502b075baf` ("Owner-directed cleanup") had removed
the evidence fields (`SettlementFinal`, `BankReceived`, `BankAccepted`,
`Evidence`, `CorrelationId`) from the `PaymentStatus` record while
`KoreNow.Module.Tests/PaymentEvidenceTests.cs` still asserted them — the module's
evidence surface was genuinely minimal.

## Changes

### `KoreNow.Module/Services/IKoreNowService.cs`
- Restored the pre-cleanup rich `PaymentStatus` record (nullable
  `Amount`/`Currency`/`InitiatedAt`, optional `SettlementFinal`, `BankReceived`,
  `BankAccepted`, `Evidence` (`JsonElement?`), `CorrelationId`) and added two
  truth fields: `EvidenceClass` (highest `Common.Fabric.SettlementTruth`
  `SettlementEvidenceClass` honestly supported, or `"UNOBSERVED"`) and
  `BeneficiaryCredit` (`"VERIFIED"`/`"UNVERIFIED"`).
- Widened `SettlementStatus` (`Rail`, `InitiatedAt` now nullable) so an
  unevidenced settlement can be reported truthfully.

### `KoreNow.Module/Services/KoreNowPaymentEvidenceService.cs`
- After the existing fail-closed validation, the service now projects the
  module's truth-guard register
  (`KoreNowTruthGuards.EvidenceRegister.ProjectAsync(paymentId, ct)` — the same
  `Common.Fabric.SettlementTruth` evidence register wired in wave-5, durable /
  cross-module journal backed when `PaymentTruth:StoreDirectory` is configured,
  fail-closed in Production without one).
- Returns the full evidence surface: convergence state (raw upstream label,
  unchanged — tests pin it), per-leg `SettlementFinal`/`BankReceived`/
  `BankAccepted`, the raw `Evidence` document, `CorrelationId`, plus:
  - `EvidenceClass`: `EndToEndCompletion` only when the register holds an
    end-to-end fact; `BeneficiaryCredit` only when it holds a verified
    beneficiary-credit fact (authenticated + authoritative + identity/amount/
    currency match enforced at record time); otherwise the highest class the
    PROVEN upstream legs support — `DestinationPosting` (bankGlPosted,
    customerLedgerPosted, visible/available/spendable, destination/source-
    independent reconciliations, endToEndReconciled), `RailSettlement`
    (settlementFinal/bankReceived/bankAccepted/sourceReconciled),
    `TransportAck` (any other PROVEN leg), or `UNOBSERVED`.
  - `BeneficiaryCredit`: `"VERIFIED"` only when `projection.BeneficiaryCredited`;
    always `"UNVERIFIED"` otherwise — reported legs can never mint it.
- A payment with only transport-ack/internal facts therefore surfaces
  `EvidenceClass=TransportAck|RailSettlement|DestinationPosting` and
  `BeneficiaryCredit=UNVERIFIED` — never settled/credited/completed.

### `KoreNow.Module/Services/KoreNowService.cs` (sibling defect, same module)
- `GetPaymentStatusAsync`: was a hardcoded `Status="COMPLETED"` with fabricated
  amount `0m`, `"USD"`, and timestamps. Now returns `Status="UNVERIFIED"`,
  `BeneficiaryCredit="UNVERIFIED"`, null amount/currency/timestamps and a
  `FailureReason` stating no settlement evidence is recorded (the service holds
  no evidence store).
- `GetSettlementStatusAsync`: was hardcoded `Status="COMPLETED"`,
  `Rail="KORE_INSTANT"`, fabricated timestamps. Now returns
  `Status="UNVERIFIED"`, `Rail=null`, null timestamps.

## Callers affected

- `KoreNow.Module/Controllers/PaymentEvidenceController.cs`
  (`GET /api/korenow/payments/{paymentId}/status`): response body gains the
  evidence fields (`settlementFinal`, `bankReceived`, `bankAccepted`,
  `evidence`, `correlationId`, `evidenceClass`, `beneficiaryCredit`) and nullable
  amount/currency/timestamps instead of the collapsed minimal shape. LICK auth
  gate (`LickRequestAuth.RequireAsync`) unchanged — runs before the service.
- `IKoreNowService` consumers: only `KoreNowGrpcService` (calls `GetHealthAsync`
  only) and DI registration in `Program.cs`; no REST controller exposes
  `GetPaymentStatusAsync`/`GetSettlementStatusAsync` today, but the stub no
  longer fabricates COMPLETED for any future caller.
- `KoreNow.Module.Tests` — only referencing project (`*.csproj` search).

## Before vs after (evidence read, `CONVERGENCE_PENDING`, only `settlementFinal` PROVEN)

| Field | Before | After |
|---|---|---|
| `status` | `"CONVERGENCE_PENDING"` | `"CONVERGENCE_PENDING"` (raw upstream label) |
| `amount`/`currency`/`initiatedAt` | `0m` / `""` / `now` (fabricated) | `null` |
| `settlementFinal`/`bankReceived`/`bankAccepted`/`evidence`/`correlationId` | dropped | populated from validated legs + raw doc |
| `evidenceClass` | — | `RailSettlement` |
| `beneficiaryCredit` | — | `UNVERIFIED` |

For a fully-PROVEN `DELIVERY_FINAL` document with no authenticated credit fact:
`evidenceClass=DestinationPosting`, `beneficiaryCredit=UNVERIFIED` — upstream
"final" is reported, never promoted to a credit/completion fact.

## Tests / build receipt

- `dotnet build KoreNow.Module/KoreNow.Module.csproj` → **0 warnings, 0 errors**.
- `dotnet test KoreNow.Module.Tests/KoreNow.Module.Tests.csproj` → **35/35 passed**
  (includes new assertions pinning `EvidenceClass`/`BeneficiaryCredit` on both
  the pending and `DELIVERY_FINAL` fixtures in `PaymentEvidenceTests.cs`).

## Notes / non-goals

- `KoreNowService` remains a demo/stub service elsewhere (`InitiateInstantPaymentAsync`,
  `GetPaymentRequestAsync`, `GetRecurringPaymentAsync`, etc. fabricate IDs and
  records); only the two *status* surfaces that could claim settlement were
  corrected, per the wave scope. A full stub-removal is a separate decision.
- `WiseDirectService.GetTransferStatusAsync` relays the real Wise API status and
  `KoreNowSwiftUniversalSettlementService` was already gated in wave-5 — no
  changes needed there. `KoreNowUetrSearchService`/`KoreNowGenesisOrchestrationService`
  status methods report sync/integration health, not payment settlement.
