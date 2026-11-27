# W3-TRUTH-CSharp — Payment-Truth Guard Wiring (C# modules)

Wave-3 remediation of `docs/omega-master-directive/fleet/TRUTH-ADOPTION.md`:
`Common.Fabric/SettlementTruth/PaymentTruthGuards.cs` had **zero production
consumers**. This wave wires the guards at the narrowest correct point on the
highest-risk unwired C# payment paths. No git commit made. `KoreNet.API`,
`InternationalRailsController` and `appsettings.json` untouched.

Canonical controls used (all in `Common.Fabric/SettlementTruth/`):

- `PaymentTruthControls` — `EvaluateCompletionClaim`, `FailClosed`,
  `HashBeneficiaryIdentity`, `VerifyBeneficiaryIdentity`, `NewFact`, `BuildOutcome`.
- `PaymentTruthGuards` — `BeneficiaryDestinationInvariant`,
  `ISettlementEvidenceRegister`/`InMemorySettlementEvidenceRegister`,
  `IInternalOutcomeDecisionLedger`/`InMemoryInternalOutcomeDecisionLedger`,
  `IAtomicityGuard`, `IDuplicateExecutionGuard`/`InMemoryDuplicateExecutionGuard`.

All guard instances wired here are the shipped **in-memory** implementations
(process-wide statics inside each module). They carry the identical fail-closed
contracts; production deployments must substitute durable-backed implementations
of the same interfaces — noted per path below.

---

## 1. `Sentinel.Core` — vault→bank withdrawals — **WIRED**

**Dependency gap closed:** `Sentinel.Core.csproj` had no `Common.Fabric`
reference (only `Fabric.Data`). Added
`<ProjectReference Include="../Common.Fabric/Common.Fabric.csproj" />` and bumped
`Azure.Identity` 1.14.1 → 1.14.2 to resolve the MSB3277 conflict Common.Fabric
introduces. No cycle: `Common.Fabric → {KoreNet.Common, Fabric.Data}`; nothing
references `Sentinel.Core`.

**Point wired:** `Services/VaultBankWithdrawalService.cs`
`SubmitToBankRailAsync` (~line 44) — the single funnel for all four payout paths
(`ExecuteForcedWithdrawal`, `ExecutePhilippineTransfer`,
`ExecuteSouthAfricanTransfer`, `ExecuteABNAMROTransfer`, and therefore
`ExecuteSovereignBondDrawdowns`).

- **Dedupe:** `InMemoryDuplicateExecutionGuard.TryBeginAsync` on
  `PaymentExecutionIdentity(IdempotencyKey, instructionHash)` where the hash
  binds vault, beneficiary account/name, amount, currency, reference, bank and
  branch — a mutated beneficiary destination is a *different* instruction, never
  a retry of the authenticated one. Deny → `InvalidOperationException`
  (fail closed, no double submit). `MarkFailed` on rail refusal,
  `MarkIndeterminate` on ambiguous exception (blocks resubmission until
  evidence-resolved), `MarkCompleted(bankReference)` on acceptance.
- **Evidence:** bank acceptance recorded as `SettlementEvidenceClass.TransportAck`
  only. `BeneficiaryCredit`/`EndToEndCompletion` are never minted — no
  authenticated beneficiary-credit channel exists on this path.
- **Internal outcome decision:** `InMemoryInternalOutcomeDecisionLedger`
  `DecideAsync` + `AuthorizeAdvancementAsync` (scope `VaultBankWithdrawal`,
  next action `RETURN_WITHDRAWAL_REFERENCE`) must pass before the bank
  reference is returned to the caller — durable decision precedes workflow
  advancement; absent/conflicting authority fails closed.
- **Destination preservation:** beneficiary account flows unmodified from the
  signed request into `BankPaymentInstruction`; the instruction hash binds it
  into the dedupe identity.

**Note:** `Sentinel/Core/` contains a second, divergent `Sentinel.Core.csproj`
(orphan — not in `Sentinel.sln`/`KoreNet.Solution.sln`, different service code).
Left untouched; flagged for owner decision.

**Build:** `dotnet build Sentinel.Core/Sentinel.Core.csproj` — 0 errors, 0 warnings.

---

## 2. `KoreOps.PNR.Module` — emergency payroll ExecutePaymentsAsync — **WIRED**

Already referenced `Common.Fabric` — no csproj change.

**Point wired:**
`Services/PnrEmergencyPayrollPaymentRailExecutor.cs` (EFT + pacs.008 sends) and
`Services/PnrEmergencyPayrollOrchestrator.cs` (`ExecutePaymentsAsync`,
`VerifyAsync`). Shared process-wide guards held in new `internal static
PnrSettlementTruthGuards` (same file as executor) — public signatures unchanged.

- **Dedupe (idempotency on payment identity):** per payment line,
  `paymentId = EPR-{ticketId}-{beneficiaryId}`, instruction hash binds rail,
  ticket, beneficiary, amount, currency and full destination
  (account/holder/BIC/branch/bank/SSI). `TryBeginAsync` before any HTTP send;
  deny → `RailLineResult` failure with `TRUTH_GUARD_{code}` → line `Rejected`,
  never sent. `MarkFailed` on rail refusal, `MarkIndeterminate` on exception or
  unparseable response (ambiguous outcome blocks resubmission),
  `MarkCompleted(railRef)` on acceptance. Dry-run path bypasses guards entirely
  (no real execution, no PRODUCTION facts).
- **Evidence:** successful EFT/pacs.008 submission recorded as
  `TransportAck` with `PaymentIdentity(paymentId, amount, currency, uetr?)`.
  Beneficiary credit is never recorded — the payroll path has no
  authenticated beneficiary-credit evidence channel.
- **Internal outcome decision:** before the batch may advance to
  `Phase=Executed`, `DecideAsync`/`AuthorizeAdvancementAsync` (scope
  `EmergencyPayrollExecution`, authority `The Operator Ops`, next action
  `MARK_EXECUTED`) must pass or the call halts fail-closed.
- **Completion claim fail-closed:** `VerifyAsync` now projects the evidence
  register per sent payment; any payment without a `BeneficiaryCredit` fact
  (i.e. always, today — only transport acks exist) produces a
  `PaymentTruthControls.EvaluateCompletionClaim` **FailClosed** decision, an
  audit record (`EmergencyPayrollVerification.Blocked`), and a Halt — the
  outstanding leg is reported per beneficiary. Internal rail posting is never
  promoted to beneficiary credit. **Behaviour change (intended):** verification
  cannot pass until an authenticated beneficiary-credit evidence channel exists.

**Build:** `dotnet build KoreOps.PNR.Module/KoreOps.PNR.Module.csproj -t:Rebuild` — 0 errors, 0 warnings.

---

## 3. `RTGSConnector.Module` — real rail egress (SARB SAMOS + PASA) — **WIRED**

**Dependency gap closed:** project had **zero** project references. Added
`<ProjectReference Include="../Common.Fabric/Common.Fabric.csproj" />` and
bumped `Azure.Identity` 1.14.1 → 1.14.2 (MSB3277).

**Pre-existing build break fixed:** `Services/SqlRtgsLedger.cs` re-declared
`IRtgsLedger` (duplicate of `PostgresRtgsLedger.cs`) and needed
`KoreNet.Common.Persistence` — the project could not compile as committed once
any dependency supplied that namespace. `Program.cs` binds only
`PostgresRtgsLedger`; `SqlRtgsLedger.cs` is now `<Compile Remove>`d (kept on
disk for reference, unregistered either way).

**Points wired:** `Services/SarbRtgsClient.cs SubmitAsync` and
`Services/PasaSettlementClient.cs SettleAsync`, via new
`Services/RtgsTruthGuards.cs` (internal static holder — same contracts).

- **Dedupe:** `PaymentExecutionIdentity(UETR, instructionHash)`; hash binds
  debtor/creditor BIC, **creditor account**, amount, currency, branch, node
  desk/purpose — beneficiary-destination mutation = different instruction.
  Deny → `FAILED` response with `TRUTH-GUARD-{code}` (no submit).
  `MarkIndeterminate` on transport failure and invalid pacs.002 (outcome
  UNKNOWN — resubmission blocked until evidence-resolved), `MarkFailed` on
  RJCT/credential rejection, `MarkCompleted(samosRef/pasaRef)` on acceptance.
- **Evidence:** pacs.002 acceptance → `TransportAck`; SARB `ACSC` and PASA
  node-desk crossing → `RailSettlement`. `SPENDABLE`/`AVAILABLE` are internal
  APO states — **not** beneficiary credit; no credit fact is ever recorded.
- **Internal outcome decision:** `AuthorizeApoPromotionAsync` requires a durable
  `InternalOutcomeDecision` (scope `ApoPromotion:{AVAILABLE|SPENDABLE}`, next
  action `PROMOTE_{state}`) before `_ledger.UpdateStateAsync` promotes past
  `DEPENDABLE`. Denial → ledger stays `DEPENDABLE`, error event published
  (`sarb.rtgs.promotion.denied` / `pasa.promotion.denied`), response reports the
  denial — fail closed.

**Build:** `dotnet build RTGSConnector.Module/RTGSConnector.Module.csproj` — 0 errors, 0 warnings.

---

## 4. `MessagingRail.Adapters.Module` — rail adapters — **WIRED (evidence class)**

Already referenced `Common.Fabric` — no csproj change.

**Point wired:** `Abstractions/IMessagingRailAdapter.cs`
`MessagingRailAdapterBase` — the single funnel inherited by all 10 adapters
(ACH, CHAPS, CardSettlement, FIX, Fedwire, FpML, PASA, PayShap, RTGS, SEPA).
Shared register in new `internal static MessagingRailTruthGuards`.

- `IngestMessageAsync`: successful ingestion records `TransportAck`
  (paymentId = UETR else messageId).
- `DetectSettlementConfirmationAsync`: `IsSettled` records `RailSettlement`
  only — rail-reported settlement is never promoted to beneficiary credit;
  the credit leg stays outstanding (dual-fact partial outcome).
- No public signature changes; no ctor changes (all 10 adapter constructors
  untouched). Dedupe/destination guards are N/A on this inbound observation
  path — it executes no payments.

**Build:** `dotnet build MessagingRail.Adapters.Module/MessagingRail.Adapters.Module.csproj -t:Rebuild` — 0 errors, 0 warnings.

---

## Cross-cutting notes / residual gaps

- **Durability:** all wired guards are the in-memory implementations shipped in
  `PaymentTruthGuards.cs`. They are process-wide statics — correct fail-closed
  semantics within a process, but a restart clears dedupe/decision/evidence
  state. Production needs durable-backed `ISettlementEvidenceRegister`,
  `IInternalOutcomeDecisionLedger`, `IDuplicateExecutionGuard` (the interfaces
  already exist for exactly this substitution).
- **Beneficiary-credit evidence:** no wired path can supply authenticated,
  authoritative beneficiary-credit evidence today. By design nothing promotes
  internal posting/rail finality to beneficiary credit; `VerifyAsync` (payroll)
  and any completion claim fail closed until such a channel exists.
- **`Sentinel/Core/`** orphan project (see §1) and **`SqlRtgsLedger.cs`**
  (see §3) flagged for owner decision.
- **`IAtomicityGuard` / `BeneficiaryDestinationInvariant`:** not wired — no
  target path runs a multi-leg atomic operation or has a stored authenticated
  destination baseline to compare against; wiring them without a real
  instruction-of-record would be theatre. Payroll/RTGS instruction hashes bind
  destination fields into dedupe identity instead.
- **`MessagingRailObApiGatewayService.ProxyPostAsync`** (raw rail egress
  proxy): payment identity is not parseable at that layer; evidence recording
  is covered at the adapter layer. Flagged, not wired.

## Verification

| Project | Command | Result |
|---|---|---|
| Sentinel.Core | `dotnet build` | 0 errors, 0 warnings |
| KoreOps.PNR.Module | `dotnet build -t:Rebuild` | 0 errors, 0 warnings |
| RTGSConnector.Module | `dotnet build` | 0 errors, 0 warnings |
| MessagingRail.Adapters.Module | `dotnet build -t:Rebuild` | 0 errors, 0 warnings |
