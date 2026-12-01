# W4-TRUTH-CSharp2 — Payment-Truth Guard Wiring, Wave 4 (C# modules)

Continuation of `W3-TRUTH-CSharp.md`: wires `Common.Fabric/SettlementTruth/`
(`PaymentTruthGuards` / `PaymentTruthControls`) into the remaining
PARTIAL/UNWIRED C# modules that perform payment, settlement or ledger
writes. No git commit made. `KoreNet.API` untouched (its
`ConnectorInstitutionalCatalog.ExecutePostingAsync` is the terminal write
for `CoreBanking.Connectors.Module` — flagged, out of scope).

Canonical controls used (all in `Common.Fabric/SettlementTruth/`):

- `InMemoryDuplicateExecutionGuard` — payment-identity + instruction-hash
  dedupe; ambiguous outcomes marked `Indeterminate` block resubmission.
- `InMemorySettlementEvidenceRegister` — `TransportAck`, `RailSettlement`,
  `DestinationPosting`; `BeneficiaryCredit` minted **only** where an
  authenticated, authoritative beneficiary-credit channel exists (RTN
  bank-anchored credit advice). `EndToEndCompletion` is never minted.
- `InMemoryInternalOutcomeDecisionLedger` — durable decision +
  `AuthorizeAdvancementAsync` must pass before any internal
  settled/finalised/release outcome advances; absent, conflicting or
  ambiguous authority fails closed.
- `PaymentTruthControls.EvaluateCompletionClaim` / `HashBeneficiaryIdentity`
  — completion-claim fail-closed and destination fingerprinting.

All guard instances are the shipped **in-memory** implementations held as
process-wide statics inside each module (same caveat as W3: production
needs durable-backed implementations of the same interfaces).

---

## WIRED (8 modules)

### 1. `KoreNet.TransactionGate` — settlement release gate — **WIRED**

`KoreNet.TransactionGate.csproj` gained
`<ProjectReference Include="..\Common.Fabric\Common.Fabric.csproj" />`.
New `TransactionGateTruthGuards.cs` (decision ledger only).

- **Point wired:** `SettlementReleaseGate.cs` `EvaluateAsync` (~line 184) —
  an `Allow` verdict is an internal release outcome advancing toward
  irreversible execution (bank dispatch, blockchain broadcast, vault
  release, treasury transfer, connector send). It now requires a durable
  `InternalOutcomeDecision` (scope `SettlementRelease`, next action
  `RELEASE_SETTLEMENT`) via `DecideAsync` + `AuthorizeAdvancementAsync`.
  Denial downgrades the verdict to `Reject` with
  `ReasonCode = TRUTH_GUARD_{code}` **before** the audit record persists —
  the release can never proceed on a bare layer pass.
- **Not wired (documented):** evidence register (the gate observes
  governance verdicts, mints no facts), dedupe (authorisation ≠ execution;
  dedupe belongs at the rail submitter), destination invariant (no
  authenticated baseline in the transaction context), atomicity (single-leg
  gate decision).

**Build:** 0 errors, 0 warnings.

### 2. `KoreNet.Ledger.Core` — `PromotionEngine` — **WIRED**

Already referenced `Common.Fabric` (transitively via Fabric.Data entities;
`KoreNet.Ledger.Core.Domain` entities now live in
`Fabric.Data/Data/Models/LedgerCoreEntities.cs`). New
`Services/LedgerTruthGuards.cs`.

- **Point wired:** `Services/PromotionEngine.cs` `PromoteAsync` (~line 99)
  — promotion to `SETTLED` or `IMMUTABLE` requires
  `AuthorizePromotionAsync` (scope `LedgerPromotion:{state}`, action
  `PROMOTE_{state}`); denial returns `Success=false,
  ErrorCode=TRUTH_GUARD_DENIED`, entry not mutated.
- **Evidence gate:** `ValidatePromotedToSettled` →
  `ValidatePromotedToSettledAsync` (~line 743) adds a blocking reason when
  `EvidenceRegister.ProjectAsync(paymentId)` shows no `RailSettlement` or
  `DestinationPosting` fact — an internal ledger state can never claim
  "settled" on transport acks or bare assertions; the entry stays PROMOTED.
- Payment identity = `KoreId` → `Uetr` → entry id fallback.
- **Not wired (documented):** dedupe (state machine is idempotent),
  destination invariant (no authenticated baseline), atomicity (linear
  state machine).

**Behaviour note:** with no settlement-evidence producer wired into this
process yet, PROMOTED→SETTLED fails closed until an upstream rail module
records `RailSettlement`/`DestinationPosting` facts into the register —
this is the intended fail-closed posture, not a regression.

**Build:** 0 errors, 0 warnings.

### 3. `PaymentFinality.Module` — parallel processor + RTN projection — **WIRED**

Already referenced `Common.Fabric`. New `Services/FinalityTruthGuards.cs`.

- **`ParallelFinalityProcessorService.cs`** (~line 358): recording
  `ECONOMICALLY_FINAL` is the completion claim for the payment — requires
  durable decision authorising `RECORD_ECONOMICALLY_FINAL`; denial leaves
  the payment `RECONCILED` and returns a blocked result.
- **`RtnFinalityProjectionService.cs`** (bank-anchored RTN finality
  projection, ~lines 222–430):
  - `CREDIT_EVIDENCE` input → `SettlementEvidenceClass.BeneficiaryCredit`
    recorded **authenticated + authoritative** (it arrives anchored from
    the bank node — the one legitimate beneficiary-credit channel on this
    path). A rejected fact fails the walk closed before any state advance.
  - Every walk step records `TransportAck` (delivery mechanics) and, for
    posting/credit evidence, `RailSettlement` — never collapsed into
    "settled".
  - `ECONOMICALLY_FINAL` advance gated by
    `AuthorizeEconomicFinalityAsync` (scope RTN econ-finality); denial
    holds the entity at its current state with `BlockReason`.
- Earlier wiring in `PaymentFinalityService.cs` (AcceptForPurpose on
  economic finality ~line 346; fail-closed `EvaluateCompletionClaim` in
  `ExecuteBookingInstructionAsync` ~line 534) confirmed present from a
  prior wave — unchanged.

**Build:** 0 errors, 0 warnings.

### 4. `GBCC.TransactionFlow` — L4/L5 settlement promotion — **WIRED**

`Azure.Identity` bumped 1.14.1 → 1.14.2 (MSB3277). New
`Services/GbccTruthGuards.cs`.

- **`L4ReconciliationService.cs`** (~line 98): a Fabric-Data bank
  confirmation (`BankConfirmedAt`/`BankReference`) now records a
  `RailSettlement` evidence fact (issuer `FABRIC-DATA:{receiverBank}`) —
  L5 promotion requires it. Never promoted to beneficiary credit.
- **`L5LedgerAuthorityService.cs`** (~line 225): settlement-ledger
  promotion (`_settlementLedger[...] = settlementEntry`) is gated by all
  three controls: (a) `InMemoryDuplicateExecutionGuard` on
  `PaymentExecutionIdentity(paymentId, instructionHash)` — hash binds
  sender/receiver accounts, amount, currency, UETR; (b)
  `HasSettlementEvidenceAsync` — RailSettlement/DestinationPosting fact
  required, an internal recognition entry or caller-asserted reference
  never satisfies it; (c) `AuthorizeSettlementPromotionAsync` durable
  decision. Any failure → `PromotionDecision.HOLD`,
  `TRUTH_GUARD_*` error codes, **no settlement entry written**;
  `MarkCompleted(EntryHash)` on success.
- L6 audit / L7 sovereign layers untouched (audit/observability, not
  payment writes).

**Build:** 0 errors, 0 warnings.

### 5. `Validation.Module` — beneficiary identity fingerprint — **WIRED (minimal)**

`Azure.Identity` bumped 1.14.1 → 1.14.2. `ValidationService.cs` (~line 55)
emits `beneficiaryIdentityHash =
PaymentTruthControls.HashBeneficiaryIdentity(name, account, swift, currency)`
in validation details so downstream hops can pin and re-verify the
authenticated destination via `VerifyBeneficiaryIdentity`. Validation is
syntax/rule checking only — it mints no evidence and makes no completion
claims; no other truth control applies at this layer.

**Build:** 0 errors, 0 warnings.

### 6. `KoreSettlement.Module` — real-time settlement + multi-channel clearing — **WIRED**

`Azure.Identity` bumped 1.14.1 → 1.14.2. New
`Services/SettlementTruthGuards.cs` (shared by both services).

- **`RealTimeSettlementService.ProcessSettlementAsync`** (~line 79): the
  Fedwire/SWIFT/SEPA/blockchain/default rail dispatch. Dedupe on
  `PaymentExecutionIdentity(TransactionKoreId, instructionHash)` — hash
  binds rail, amount, source/destination accounts, reference; a mutated
  destination is a different instruction. Definitive refusals
  (`InvalidOperationException`) → `MarkFailed` (retryable); transport /
  timeout ambiguity → `MarkIndeterminate` (blocks resubmission).
  `RailReference` populated per rail (tx hash, IMAD/OMAD, SWIFT ref, SEPA
  end-to-end id). Rail acceptance → `TransportAck`; gateway-reported
  `Settled` → `RailSettlement`. Reporting `SETTLED` requires
  `AuthorizeSettledClaimAsync` (scope `RealTimeSettlement.SettledClaim`,
  action `REPORT_SETTLED_STATUS`); denial downgrades the response to
  `Processing` — never a bare SETTLED.
- **`MultiChannelClearingService`** (same module, same guards):
  - `ExecuteCbdcTransferAsync` (~line 331): dedupe payment id derived from
    the instruction itself (`KS-CBDC-{hash[..16]}`) because `bridgeKoreId`
    is generated fresh per call; gateway-confirmed transfer → `RailSettlement`
    (currency derived from CBDC type); ambiguous gateway failure →
    `MarkIndeterminate`.
  - `ProcessClearingTransactionAsync` (~line 457): dedupe on
    `PaymentExecutionIdentity(transactionKoreId, channel-hash)`; rail
    `CLEARED` → `RailSettlement` (issuer `CLEARING-HOUSE`); denied/failed
    → `BLOCKED`/`FAILED` result, `MarkFailed`; ambiguous → `MarkIndeterminate`.
- `KoreSettlementService.cs` canned-success fail-close and
  `KoreSettlementGrpcService` / `PostPaymentReportGrpcService` thin
  adapters were already handled in prior waves (adapters delegate to the
  wired `IRealTimeSettlementService`).

**Build:** 0 errors, 0 warnings.

### 7. `Escrow.Module` — `EscrowService.ReleaseEscrowAsync` — **WIRED**

`Azure.Identity` bumped 1.14.1 → 1.14.2. New `Services/EscrowTruthGuards.cs`.

- **`ReleaseEscrowAsync`** (~line 100): terminal-state guard
  (`RELEASED`/`REFUNDED`/`CANCELLED` can never release again), dedupe on
  `PaymentExecutionIdentity(EscrowId, instructionHash)` binding payee,
  funded amount, currency; durable decision authorising `MARK_RELEASED`
  required **before** the irreversible `IFabricClient.CreditAccountAsync`
  — denial moves no money. Confirmed Fabric credit → `DestinationPosting`
  fact (internal ledger posting, never beneficiary credit);
  `MarkCompleted(txHash ?? settlementId)` after status=RELEASED persists.
- **`ProcessRequestAsync`** (~line 46): previously returned
  `ServiceResult(true, "Processed successfully")` for ANY operation — a
  canned success. Now fails closed via `EvaluateCompletionClaim` (no
  execution channel or decision record exists); audit
  `Escrow.Operation.Blocked`.

**Build:** 0 errors, 0 warnings.

### 8. `SovereignEscrow.Module` — KoreChain release/settle/refund — **WIRED**

`Azure.Identity` bumped 1.14.1 → 1.14.2 (Common.Fabric was already
referenced). New `Services/SovereignEscrowTruthGuards.cs`.

- **`ReleaseEscrowAsync`** (~line 307): dedupe (escrow + destination +
  signers), durable decision `MARK_RELEASED` before KoreChain
  `/escrow/release`; chain `transaction_hash` → `TransportAck`; ambiguous
  chain exception → `MarkIndeterminate`; `MarkCompleted` after Fabric
  state=Released persists.
- **`SettleEscrowAsync`** (~line 424): dedupe (escrow + rail + source +
  destination), durable decision `MARK_SETTLED` before KoreChain
  `/escrow/settle`; chain `transaction_hash` → `RailSettlement` (the
  KoreChain settlement rail executed it); `MarkCompleted` after state
  persists.
- **`RefundEscrowAsync`** (~line 535): dedupe (escrow + reason), durable
  decision `MARK_REFUNDED` before KoreChain `/escrow/refund`; chain
  evidence → `TransportAck`; same indeterminate/completed lifecycle.
- `BeneficiaryCredit`/`EndToEndCompletion` never minted — no authenticated
  beneficiary-credit channel exists on the KoreChain escrow path.
- `CancelEscrowAsync`/`FreezeEscrowAsync`/`RaiseDisputeAsync`/
  `ResolveDisputeAsync` are state/dispute bookkeeping, not money movement —
  left unwired (documented).

**Build:** 0 errors, 0 warnings.

---

## NOT WIRED — verdicts (surveyed, no payment-write path)

| Module | Verdict |
|---|---|
| `GBCC.Module` | N/A — `GBCCUetrSearchService` is read-only UETR observability search; no payment/settlement/ledger writes. |
| `PaymentConfirmationFabric.Module` | N/A — dedicated payment-**evidence** ingest plane (`/payments/evidence` → `IPaymentEvidenceStore`, durable SQL or explicit in-memory dev fallback, own `RailFinalityEvaluator`). It *is* a truth/evidence service, not a settlement executor; layering in-memory truth guards over its durable store would be redundant. |
| `EscrowWebhook.Module` | N/A — interface-only stub (`IEscrowWebhookService` + generated manifest); no executable payment path to wire. |
| `CoreBanking.Connectors.Module` | FLAGGED — `ProxyPostAsync` → `TryInstitutionalPostingExecuteAsync` → `IConnectorInstitutionalCatalog.ExecutePostingAsync` is a ledger-write path, but the only implementation lives in `KoreNet.API/Services/ConnectorInstitutionalCatalog.cs` (**out of scope**) and payment identity is not parseable at the raw proxy layer (same posture as W3's `MessagingRailObApiGatewayService` note). |
| `Validation.Module` | WIRED minimal — see §5 (fingerprint emission only; pure validation otherwise). |

## Residual — still UNWIRED per TRUTH-ADOPTION.md (not in this wave's scope)

The C# "payment executors / rail writers" UNWIRED table lists ~35 further
module groups not covered here (KorePay, Treasury, Rails, UMA, UBI, JPM,
KoreBridge, KoreSwiftNet, KoreS2SIBAN, KoreISO20022, RailSync,
KoreOrchestrator, LIFE.Orchestrator, KoreNet.JPM.Totality,
KoreNet.Sovereign.Core, WCF-Integration, EmiratesIslamicBank, PayBlockX,
KoreNow, UAL, SettlementClearing, NostroManagement, KmaUma integration
adapters ×7, KorePaymentMirror, KoreNetMobileApp, EdgeNode.Service, root
transfer scripts). These remain for subsequent waves — each needs its own
payment-identity/instruction-hash survey before wiring.

## Cross-cutting notes

- **Durability:** all wired guards are in-memory process-wide statics
  (identical fail-closed semantics within a process; restart clears
  dedupe/decision/evidence state). Production must back
  `IDuplicateExecutionGuard`, `ISettlementEvidenceRegister`,
  `IInternalOutcomeDecisionLedger` with durable stores — interfaces
  already exist.
- **Beneficiary credit:** minted only in `RtnFinalityProjectionService`
  for bank-anchored `CREDIT_EVIDENCE` (authenticated + authoritative).
  Every other path records at most `TransportAck`/`RailSettlement`/
  `DestinationPosting` — internal posting is never promoted to beneficiary
  credit.
- **`IAtomicityGuard` / `BeneficiaryDestinationInvariant`:** not wired
  anywhere this wave — no target runs a multi-leg atomic operation or
  holds an authenticated instruction-of-record baseline; instruction
  hashes bind destination fields into dedupe identity instead.
- **csproj changes:** `Azure.Identity` 1.14.1 → 1.14.2 in
  GBCC.TransactionFlow, Validation.Module, Escrow.Module,
  KoreSettlement.Module, SovereignEscrow.Module (MSB3277 vs
  Common.Fabric's 1.14.2). `KoreNet.TransactionGate` gained the
  Common.Fabric ProjectReference; all other wired modules already
  referenced it.

## Verification

| Project | Command | Result |
|---|---|---|
| KoreNet.TransactionGate | `dotnet build` | 0 errors, 0 warnings |
| KoreNet.Ledger.Core | `dotnet build` | 0 errors, 0 warnings |
| PaymentFinality.Module | `dotnet build` | 0 errors, 0 warnings |
| GBCC.TransactionFlow | `dotnet build` | 0 errors, 0 warnings |
| Validation.Module | `dotnet build` | 0 errors, 0 warnings |
| KoreSettlement.Module | `dotnet build` | 0 errors, 0 warnings |
| Escrow.Module | `dotnet build` | 0 errors, 0 warnings |
| SovereignEscrow.Module | `dotnet build` | 0 errors, 0 warnings |
