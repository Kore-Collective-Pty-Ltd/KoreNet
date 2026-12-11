# W5-TRUTH-CSHARP-A — Payment-Truth Guard Wiring, Wave 5-A (C# payment executors)

Wires `Common.Fabric/SettlementTruth/` (`PaymentTruthGuards` /
`PaymentTruthControls` / `PaymentTruthDurableStores`) into the unwired C#
payment modules listed in `docs/omega-master-directive/fleet/TRUTH-ADOPTION.md`
rows 180–194. No git commit made. Off-limits modules (KoreNet.API,
Sentinel.Core, KoreOps.PNR, RTGSConnector, KoreSettlement, SovereignEscrow,
PaymentFinality, Validation, cluster-B) untouched — already wired.

Canonical controls used (all in `Common.Fabric/SettlementTruth/`):

- `InMemoryDuplicateExecutionGuard` — payment-identity + instruction-hash
  dedupe; `Indeterminate` outcomes block resubmission until resolved with
  evidence. The `InMemory*` facades auto-resolve durable JSONL stores via
  `PaymentTruthStores` (config keys `PaymentTruth:StoreDirectory` etc., env
  vars `KORENET_PAYMENT_TRUTH_STORE_DIR` / `SETTLEMENT_TRUTH_STORE_DIR` /
  `PAYMENT_TRUTH_STORE_DIR`); Production without a durable path fails
  closed at resolution.
- `InMemorySettlementEvidenceRegister` — `TransportAck`, `RailSettlement`,
  `DestinationPosting` recorded as independent facts.
  `BeneficiaryCredit` / `EndToEndCompletion` are **never** minted on any of
  these paths — no authenticated beneficiary-credit evidence channel
  exists here.
- `InMemoryInternalOutcomeDecisionLedger` — durable decision +
  `AuthorizeAdvancementAsync` must pass before any internal
  settled/completed/recovered outcome advances; absent, conflicting or
  ambiguous authority fails closed.
- `InMemoryAtomicityGuard` — per-leg persistence for the UBI distribution
  fan-out.

Each module carries a `*TruthGuards` static class holding the process-wide
guard instances, an `InstructionHash` (SHA-256) helper, a
`RecordEvidenceAsync` fact writer (never mints credit/completion) and an
`Authorize*ClaimAsync` decision-ledger gate, mirroring
`RTGSConnector.Module/Services/RtgsTruthGuards.cs` and
`KoreSettlement.Module/Services/SettlementTruthGuards.cs`.

Azure.Identity bumped `1.14.1 → 1.14.2` in touched modules that referenced
it (KorePay, Treasury, Rails, UMA, UBI, KoreBridge, KoreS2SIBAN,
KoreOrchestrator) to match `Common.Fabric` and silence MSB3277.

---

## WIRED (12 modules)

### 1. `KorePay.Module` — **WIRED**

New `Services/KorePayTruthGuards.cs` (dedupe + evidence + decision ledger).
`Services/KorePayService.cs`: `InitiatePaymentAsync` and
`ProcessPaymentAsync` dedupe on paymentId/UETR + instruction hash
(sender/receiver/amount/currency/reference); TransportAck on gateway
acceptance; terminal status requires a decision record; exceptions mark
`Indeterminate`. `Program.cs` gained `using Common.Fabric.Messaging;`
(`AddKoreIdEnforcement` extension). csproj: Azure.Identity → 1.14.2.

**Build:** 0 errors, 0 warnings.

### 2. `Treasury.Module` — **WIRED**

New `Services/TreasuryTruthGuards.cs`. `Services/TreasuryService.cs`
`TransferToReserveAsync`: dedupe at entry. `Services/TreasuryCryptoService.cs`:
`CreatePaymentIntentAsync` dedupe via idempotency-key path;
`ExecutePaymentIntentAsync` execution gate + Fedwire-state evidence +
decision gate before `COMPLETED`. csproj: Azure.Identity → 1.14.2.

**Build:** 0 errors, 0 warnings.

### 3. `Rails.Module` — **WIRED**

New `Services/RailsTruthGuards.cs` (5706 B). `Services/RailsService.cs`:
all four UETR-canonical rail ops wired — `InitiateRtgsPaymentAsync`,
`InitiatePasaPaymentAsync`, `InitiateSwiftPaymentAsync`,
`InitiateCrossBorderPaymentAsync` (dedupe on canonical UETR + instruction
hash; TransportAck evidence on acceptance), `SettlePaymentAsync` (dedupe +
`AuthorizeSettledClaimAsync` → `PaymentTruthControls.EvaluateCompletionClaim`;
denied claims leave the entity at `SettlementPendingEvidence` and report
`Processing`, never `Settled`; RailSettlement fact only on authorised
settle), `ReversePaymentAsync` (dedupe). csproj: Azure.Identity → 1.14.2.

**Build:** 0 errors, 0 warnings.

### 4. `UMA.Module` — **WIRED**

New `Services/UmaTruthGuards.cs`. `Services/FiatUMAService.cs`
`ExecuteFiatPaymentAsync` (the live payment-execution path —
`UMAService.ExecutePaymentAsync`/`GetPaymentStatusAsync`/
`SubmitTravelRuleDataAsync` are already fail-closed stubs that throw;
`UMAGrpcService` delegates to the service so the boundary covers it):
dedupe on `PaymentRequestId` + instruction hash (sender/receiver UMA,
amount, currency, source vault, reference, flash-settle); TransportAck on
orchestrator acceptance; RailSettlement when the rail reports `completed`;
`AuthorizeTerminalStatusAsync` decision gate before reporting `COMPLETED` —
denial reports `PROCESSING` with no settled timestamp. csproj:
Azure.Identity → 1.14.2.

**Build:** 0 errors, 0 warnings.

### 5. `UBI.Module` — **WIRED**

New `Services/UbiTruthGuards.cs`. `Services/UbiServices.cs`
`UbiDistributionService.ExecuteCycleAsync`: cycle-level dedupe on cycleId +
instruction hash (denied replay returns already-recorded disbursements —
idempotent read-back); `InMemoryAtomicityGuard` registers one atomic
operation per cycle with one irreversible leg per recipient disbursement
(Prepared→Submitted→Acknowledged→Committed on evidence); per-disbursement
`AuthorizeDisbursedStatusAsync` decision gate — denial leaves the
disbursement `PENDING` and the leg Submitted; cycle reports `COMPLETED`
only when every leg is committed, else `PARTIALLY_DISBURSED`/`PENDING`
(partial outcomes exposed, never silently settled). No evidence facts are
minted — no rail submission exists on this path; the decision record is
the disbursement's evidence anchor. `UbiRecipientService` /
`UbiContractService` are enrolment/registration (non-payment) — documented,
not wired. csproj: Azure.Identity → 1.14.2.

**Build:** 0 errors, 0 warnings.

### 6. `JPM.Module` — **WIRED**

New `Services/JpmTruthGuards.cs` (payment identity = `ClientReference` or
debit/credit/amount/currency composite; instruction hash binds debit
account, credit account, credit bank BIC, amount, currency, payment type,
priority, charge bearer, purpose, remittance, value date).
`Services/JpmOrchestrationService.cs`:

- `ProcessPaymentAsync` (~:54): dedupe at entry covering the whole
  orchestration; validation/compliance/ledger failures `MarkFailedAsync`;
  success records TransportAck (`JPM-LEDGER`) + `MarkCompletedAsync`;
  exceptions `MarkIndeterminateAsync`.
- `CreatePaymentInstructionAsync` (~:485, reached directly from
  `JpmController payment/instruction`): same dedupe gate — cannot bypass
  the orchestration path; internal call split into gated public wrapper +
  `CreatePaymentInstructionCoreAsync`.
- Response status stays `ACCEPTED` (non-terminal); no completion claim, so
  no decision-ledger gate on this path — documented in the guards class.

**Build:** 0 errors, 0 warnings.

### 7. `KoreBridge.Module` — **WIRED**

New `Services/KoreBridgeTruthGuards.cs`. `Services/
BitcoinFiatBridgeRelayService.cs`:

- `InitiateBridgeTransferAsync` (~:108): dedupe on BitcoinTxId (or
  direction/amount/account composite) + instruction hash; denied replay
  returns `Success=false`; TransportAck (`KOREBRIDGE-ISO20022`) on ISO
  20022 message acceptance; exceptions mark `Indeterminate`.
- `ProcessTransferReconciliationCoreAsync` (~:410): `BridgeStatus.Completed`
  is a completion claim — `AuthorizeCompletedClaimAsync` decision gate
  before marking Completed; denial leaves the transfer `Validated` and
  audits `BridgeTransferCompletionDenied`; on authorisation records
  `DestinationPosting` (`KOREBRIDGE-UTXO-RECON`).

csproj: Azure.Identity → 1.14.2.

**Build:** 0 errors, 0 warnings.

### 8. `KoreSwiftNet.Module` — **WIRED**

New `Services/SwiftNetTruthGuards.cs`. `Services/SwiftNetGatewayService.cs`:

- `ProcessPaymentAsync` (~:73): dedupe on canonical UETR + instruction hash
  (amount/currency/sender+beneficiary IBAN); TransportAck on message-bus
  publication; exceptions mark `Indeterminate`.
- `ProcessPain001Async` / `ProcessPacs008Async` (~:156/:233): dedupe on
  extracted UETR (or XML-content fingerprint `SWXML-{hash}` when absent) +
  payload hash of the full message; `MarkFailedAsync` on live-outbound
  rejection; TransportAck on bus publication/outbound acceptance;
  exceptions mark `Indeterminate`.

All responses remain non-terminal transport acknowledgements — no
completion claim, so no decision-ledger gate (documented). csproj already
on Azure.Identity 1.14.2.

**Build:** 0 errors, 0 warnings.

### 9. `KoreS2SIBAN.Module` — **WIRED**

New `Services/S2SIBANTruthGuards.cs`. `Services/
S2SIBANOrchestrationService.cs` `ProcessIBANTransferAsync` (~:54): dedupe
on UETR (or sender/beneficiary/amount composite) + instruction hash
(sender IBAN, beneficiary IBAN/name/BIC, amount, currency, reference,
correspondent) before any side effect; validation/compliance/MT103-build/
dispatch failures `MarkFailedAsync`; SWIFT dispatch acceptance records
TransportAck (`S2SIBAN-SWIFT-DISPATCH`); exceptions mark `Indeterminate`.
`MT103BuilderService` is pure message formatting — documented, not wired
(IBAN/BIC correctness enforced upstream by `IIBANValidationService`;
destination fields bound into the dedupe hash — no authenticated
instruction-of-record baseline exists for a vacuous-free destination
evaluation). csproj: Azure.Identity → 1.14.2.

**Build:** 0 errors, 0 warnings.

### 10. `KoreISO20022.Module` — **WIRED**

New `Services/ISO20022TruthGuards.cs`. `Services/
ISO20022OrchestrationService.cs` `OrchestrateISO20022PaymentAsync` (~:34):
dedupe on UETR (or BitcoinTxId composite) + instruction hash (txid, UETR,
amount, currency, accounts, message type, vault, escrow) at orchestration
entry; dual-layer validation failure `MarkFailedAsync`; bridge-relay commit
acceptance records TransportAck (`KOREISO20022-BRIDGE-RELAY`, payload =
proof hash); commit failure `MarkFailedAsync`; exceptions mark
`Indeterminate`. `BridgeRelayService`/`DualLayerValidatorService` are
transport/validation — validator ≠ truth, documented. `Success` mirrors the
relay acknowledgement (non-terminal) — no completion claim.

**Build:** 0 errors, 0 warnings.

### 11. `RailSync.Module` — **WIRED**

New `Services/RailSyncTruthGuards.cs` (dedupe + evidence register +
decision ledger + `ProjectSettlementFactsAsync` FactLedger read).
`RailSync.Module.csproj` gained the `Common.Fabric` project reference
(previously missing).

- `Services/ReversalService.cs`:
  - `ProcessReversalEventAsync` (~:104): PaymentDedupe on external event id
    + instruction hash (source/type/UETR/amount/currency/reference/
    correlation); unmatched-payment break creation and successful reversal
    processing `MarkCompletedAsync`; the swallowing catch marks
    `Indeterminate` (reversal record may have persisted).
  - `CreateReversalAsync` (~:283): independent dedupe on
    payment+type+trigger identity — direct callers cannot bypass the
    event path.
  - `ConfirmRecoveryAsync` (~:360): marking a reversal `RECOVERED` is a
    settlement-state claim — `AuthorizeRecoveredClaimAsync` decision gate;
    denial throws `InvalidOperationException` before any mutation.
- `Services/LedgerSyncService.cs`: `SyncLedgerAsync` now reads the
  FactLedger — `LedgerSyncResult.FactLedger` carries the
  `PaymentOutcomeProjection` for the KoreId (additive property);
  `ProgressLedgerStateAsync` converted to async and `CoreLedgerState.
  SETTLED` progression requires `AuthorizeSettledLedgerStateAsync` —
  denial returns `SETTLED_CLAIM_DENIED` before any state mutates.
- `Services/UetrSyncService.cs`: `SyncUetrAsync` FactLedger read —
  `UetrSyncResult.FactLedger` carries the projection keyed by canonical
  UETR.
- `Services/IdempotencyService.cs`: **retained** — it is the EF-backed
  event-ingest dedupe (idempotency keys, payload hashes, occurrence
  counts) for raw external events, not a payment-execution guard;
  PaymentDedupe semantics now apply at the payment-operation boundaries
  above. Documented, not migrated (migration would lose the EF audit
  trail).
- `LedgerSyncService.SyncLedgerAsync`/`UetrSyncService.SyncUetrAsync`
  themselves are repeat-by-design state syncs — deliberately NOT deduped
  (a permanent dedupe would break legitimate re-sync); they gained
  FactLedger reads instead.

**Build:** 0 errors, 0 warnings.

### 12. `KoreOrchestrator.Module` — **WIRED**

New `Services/KoreOrchestratorTruthGuards.cs` (dedupe + evidence +
decision ledger). csproj: Azure.Identity → 1.14.2.

- `Services/Implementations/NostroReconSettlementOrchestrator.cs`
  `ExecuteBatchSettlementAsync` (~:1141 entry loop): per-payment settlement
  dedupe on paymentId + instruction hash binding amount/currency/source
  account/rail (deliberately excludes batchId/runId so a second run cannot
  re-settle the same payment); denied entries counted separately
  (`duplicateSettlements`) and excluded from the failure tally; before
  `UpdatePaymentStateAsync(..., "SETTLED")` the
  `AuthorizeSettledClaimAsync` decision gate (scope
  `KoreOrchestrator.NostroRecon.Settled`) must pass — denial
  `MarkFailedAsync` and the payment state is not touched; on success
  records `DestinationPosting` (`KOREORCH-SETTLEMENT-BATCH`, payload =
  entry tx hash) + `MarkCompletedAsync`; exceptions mark `Indeterminate`.
  Run-level dedupe intentionally not applied — honour-all runs are
  repeatable batch operations; per-payment dedupe covers the money
  movement.
- `Infrastructure/PasaRailExecutionServiceHost.cs`
  `ExecuteRailCrossingAsync` (~:32): dedupe on KoreId/UETR + instruction
  hash (rail/amount/currency/accounts/banks/beneficiary); gateway
  acceptance records TransportAck (`KOREORCH-PASA-GATEWAY`); HTTP rejection
  `MarkFailedAsync`; transport exception marks `Indeterminate`.
  `HandleRailCallbackAsync` (~:194): rail callbacks are independent
  evidence — `SETTLED` → `RailSettlement`, `COMPLETED`/`NODE_DESK_CROSSED`
  → `DestinationPosting` (`KOREORCH-PASA-CALLBACK`); credit/completion
  never minted.
- `Services/KIPWorkflowService.cs` `ExecuteKIPResyncAsync` (~:56): dedupe
  on `KoreId|Uetr` + instruction hash of the missing-stage set; stage
  rebuilds are workflow mutations — completion `MarkCompletedAsync`
  (anchor hash as evidence ref), exception `MarkIndeterminateAsync`.
- `Services/OmegaMasterControlPlane.cs`: **documented, not wired** — it is
  a decision/evaluation publisher (`OmegaControlPlaneDecision` events with
  `TruthState`), not a payment executor; vacuous wiring would add no
  control.

**Build:** 0 errors; 3 warnings — all `MSB3277` Azure.Identity
1.14.1-vs-1.14.2 unification warnings originating in
`KorePraetor.Module` (a transitive project reference of
KoreOrchestrator.Module, **outside the editable module set** — its
csproj was not touched). KoreOrchestrator.Module's own sources compile
clean under `TreatWarningsAsErrors`.

---

## NOT WIRED — documented, not vacuous

- `BeneficiaryDestinationInvariant`: on every wired path the destination
  (account/IBAN/BIC/beneficiary) arrives inside the payment request
  itself; no separate authenticated instruction-of-record baseline exists
  to compare the actual destination against. Destination fields are bound
  into the dedupe instruction hash instead of a self-referential
  evaluation.
- `UMAService.ExecutePaymentAsync` / `UMAGrpcService` crypto-UMA path:
  already fail-closed stubs (throw `InvalidOperationException`) — no
  payment can execute; the live path is `FiatUMAService` (wired).
- `UbiRecipientService`, `UbiContractService`, `ValidateIbanAsync`,
  `MT103BuilderService`, `TransformPain001ToPacs008Async`,
  `GeneratePacs008*`/`GenerateMT103*`: validation/formatting/registration
  — no payment execution, no settlement claim.
- `KIPWorkflowService` PASA_RAIL_CROSSING rebuild only *verifies* node-desk
  status (does not submit) — covered by the resync-level dedupe.
- `IdempotencyService` (RailSync): retained EF event-ingest dedupe; see §11.

## Build summary

| Project | Result |
|---|---|
| KorePay.Module | 0 errors, 0 warnings |
| Treasury.Module | 0 errors, 0 warnings |
| Rails.Module | 0 errors, 0 warnings |
| UMA.Module | 0 errors, 0 warnings |
| UBI.Module | 0 errors, 0 warnings |
| JPM.Module | 0 errors, 0 warnings |
| KoreBridge.Module | 0 errors, 0 warnings |
| KoreSwiftNet.Module | 0 errors, 0 warnings |
| KoreS2SIBAN.Module | 0 errors, 0 warnings |
| KoreISO20022.Module | 0 errors, 0 warnings |
| RailSync.Module | 0 errors, 0 warnings |
| KoreOrchestrator.Module | 0 errors, 3 warnings (MSB3277 via KorePraetor.Module, out of scope) |

**Totals:** 12 modules wired, 12 guard classes added, 0 build errors.
