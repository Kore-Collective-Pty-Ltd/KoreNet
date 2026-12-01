# W6-COREBANKING-ID — CoreBanking posting payment-identity binding

**Wave:** 6 · **Agent:** W6-COREBANKING-ID · **Branch:** `fix/omega-portal-img`
**Scope:** `*.cs` only. No Python/YAML/docs touched except this report. No commits.

---

## 1. The gap

`CoreBankingConnectorBase.ExecutePostingAsync`
(`CoreBanking.Connectors.Module/Abstractions/CoreBankingConnectorBase.cs`)
verified the LICK signature/timestamp and then forwarded the posting to
`ExecutePostingCoreAsync`. `PostingExecutionRequest` carried **no payment
identity** — no `paymentId`, no instruction hash, no idempotency key.

Consequences:

- A posting could not be correlated back to the payment instruction that
  authorised it (duplicate-identity hole flagged by the directive).
- Nothing stopped the same posting instruction being submitted twice —
  retries, double-clicks, callbacks and failover could each produce a second
  ledger posting.
- The institutional fallback path
  (`KoreNet.API/Services/ConnectorInstitutionalCatalog.ExecutePostingAsync`,
  reached via `ConnectorObApiGatewayController` →
  `api/v1/gateway/core-banking/{id}/api/v1/postings/execute`, an
  `[AllowAnonymous]` surface) derived `transactionId` from UETR/Reference or
  minted `POST-{Guid.NewGuid():N}` — an un-correlatable GUID that also defeats
  any ledger-side idempotency.

## 2. Identity model (matched to Common.Fabric SettlementTruth)

Reused the existing contracts rather than inventing new ones:

- `PaymentExecutionIdentity(PaymentId, InstructionHash)` —
  `Common.Fabric/SettlementTruth/PaymentTruthGuards.cs:1100`.
- `IDuplicateExecutionGuard` / `InMemoryDuplicateExecutionGuard` — dedupes on
  `paymentId::instructionHash`; blocks `DUPLICATE_COMPLETED`,
  `DUPLICATE_IN_FLIGHT`, `INDETERMINATE_RESUBMISSION_BLOCKED`,
  `EXECUTION_ID_REPLAYED`; permits a fresh `executionId` after
  `Failed`/`Abandoned`. The facade resolves a **durable JSONL store** in
  Production via `PaymentTruthStores.ResolveDuplicateExecutionGuard`
  (`PaymentTruthDurableStores.cs`) — same semantics as
  `services/shared/payment_truth.py` `JsonlDedupeStore` (fsync, lockfile,
  fail-closed).
- `InstructionHash` = SHA-256 hex over a canonical pipe-delimited form of the
  posting payload (account, amount, currency, type, value date, reference,
  counterparty, remittance, booking instruction id, UETR, authoriser).
  Transport concerns (LICK signature/timestamp) are excluded.

## 3. The fix

### 3.1 `PostingExecutionRequest` — new optional identity fields

`CoreBanking.Connectors.Module/Abstractions/ICoreBankingConnector.cs`

Appended three optional positional parameters (source- and JSON-compatible —
existing callers and payloads are unaffected):

- `PaymentId` — upstream payment/instruction id for correlation.
- `InstructionHash` — caller-supplied canonical hash (else computed).
- `ExecutionId` — caller idempotency key for the execution attempt.

### 3.2 New `CoreBankingTruthGuards`

`CoreBanking.Connectors.Module/Services/CoreBankingTruthGuards.cs` (new)

- `DuplicateExecutions` — shared `InMemoryDuplicateExecutionGuard` (durable in
  Production).
- `ResolvePostingIdentity(request)` — paymentId precedence:
  `PaymentId → Uetr → BookingInstructionId → Reference → CBP-<hash24>`
  (deterministic derivation so identity-less human postings are still bound
  and exact retries dedupe). `PaymentIdDerived` flag exposed.
- `TryBindPaymentIdentity` — process-wide `paymentId → instructionHash`
  binding; **conflicting reuse of a payment id with a different instruction
  hash fails closed** (`PAYMENT_IDENTITY_CONFLICT`).

### 3.3 `CoreBankingConnectorBase.ExecutePostingAsync`

After the existing LICK checks (unchanged — signature payload deliberately
NOT extended so existing signers keep working; see §5 notes):

1. Resolve identity → `TryBindPaymentIdentity` → reject
   `PAYMENT_IDENTITY_CONFLICT` on conflict (security-audit logged).
2. `executionId = request.ExecutionId ?? CBEXEC-<guid>` →
   `DuplicateExecutions.TryBeginAsync(PaymentExecutionIdentity(paymentId,
   instructionHash))` → deny returns `REJECTED` with the guard code
   (`DUPLICATE_COMPLETED`, `DUPLICATE_IN_FLIGHT`,
   `INDETERMINATE_RESUBMISSION_BLOCKED`, `EXECUTION_ID_REPLAYED`).
3. Request normalised via `with` so connectors forward resolved
   `PaymentId`/`InstructionHash`/`ExecutionId`.
4. Outcome marking: `Success → MarkCompletedAsync(evidence =
   TransactionId ?? paymentId)`; `!Success → MarkFailedAsync` (retry with a
   fresh executionId permitted); exception/cancellation →
   `MarkIndeterminateAsync` (ambiguous submit — blocks resubmission until
   resolved with evidence; guard bookkeeping can never mask the original
   failure).

### 3.4 All 16 connectors forward the identity

Each `Connectors/*Connector.cs` `ExecutePostingCoreAsync` payload gained:

```csharp
paymentId = request.PaymentId,
instructionHash = request.InstructionHash,
executionId = request.ExecutionId
```

Files: Avaloq, Backbase, Bantotal, FIS, Finacle, Finastra, Fiserv, Flexcube,
Hogan, Mambu, Nucleus, OFSS, SAPBanking, Silverlake, TCSBaNCS, Temenos.

### 3.5 Institutional catalog boundary (KoreNet.API)

`KoreNet.API/Services/ConnectorInstitutionalCatalog.ExecutePostingAsync`:

- Same resolve → bind → `TryBeginAsync` sequence.
- Guard identity is **namespaced** `"{paymentId}#institutional"` so a posting
  that arrived *through* a connector (which already holds the un-namespaced
  identity InFlight) is not falsely denied when it falls back to the catalog;
  direct OB-gateway callers are still deduped among themselves. Residual
  cross-boundary double-submit window documented in §5.
- `transactionId` is now deterministic:
  `Uetr → PaymentId → BookingInstructionId → Reference → CBP-<hash24>`
  (was `… → POST-{Guid.NewGuid():N}`), so the ledger posting correlates to the
  payment identity and identical retries hit the same transaction id.
- `/api/Posting/apply` payload carries `paymentId`, `instructionHash`,
  `executionId`.
- Same outcome marking (completed/failed/indeterminate).

## 4. Call sites / entry points covered

| Entry point | Path | Coverage |
|---|---|---|
| `POST /api/v1/connectors/{id}/posting/execute` | `ConnectorController` → `ICoreBankingConnector.ExecutePostingAsync` → base guard → connector → upstream | identity bound + deduped at base; forwarded upstream |
| `POST /api/v1/gateway/core-banking/{id}/api/v1/postings/execute` (AllowAnonymous) | `ConnectorObApiGatewayController` → `ConnectorObApiGatewayService.ProxyPostAsync` → upstream proxy **or** `IConnectorInstitutionalCatalog.ExecutePostingAsync` | institutional fallback deduped + bound in `ConnectorInstitutionalCatalog`; upstream-proxy branch forwards the enriched JSON unchanged |
| `IConnectorInstitutionalCatalog.ExecutePostingAsync` implementers | `KoreNet.API/Services/ConnectorInstitutionalCatalog.cs` | updated (only implementer) |

`ConnectorObApiGatewayService.TryInstitutionalPostingExecuteAsync` needed no
change — the new record fields deserialize automatically and flow into the
catalog.

## 5. Notes / limitations (for the parent agent)

- **LICK payload unchanged.** `PaymentId`/`InstructionHash`/`ExecutionId` are
  not inside the signed payload, so existing human tooling signatures remain
  valid. Binding is enforced post-verification at the dedupe boundary. A
  follow-up could version the signature payload (`v2`) to bind identity into
  the HMAC — flagged, not done here to avoid gating humans out.
- **Conflict registry is process-local.** `paymentId → instructionHash`
  conflict detection lives in a static `ConcurrentDictionary`; the durable
  dedupe store persists `(paymentId, hash)` pairs but has no read API, so a
  cross-restart conflicting-reuse check is best-effort. Same-process
  conflicting reuse always fails closed.
- **Namespaced catalog guard.** Connector-path and catalog-path dedupe are
  separate keys (`pay::hash` vs `pay#institutional::hash`) to keep the
  nested connector→gateway→catalog fallback working. A payment posted via one
  boundary and re-posted via the other within the process is not deduped
  across boundaries — accepted trade-off; the alternative broke the
  institutional fallback entirely.
- **In-flight/indeterminate blocks are sticky.** Ambiguous outcomes block
  resubmission until resolved with evidence (fail-closed, per guard
  semantics). This is intentional; operationally it means a timed-out post
  needs evidence-based resolution rather than a blind retry.
- **Derived identity for identity-less callers.** When no
  PaymentId/UETR/BookingInstructionId/Reference is supplied, identity derives
  deterministically from the instruction hash — humans can still post freely,
  but an identical re-submission is deduped.

## 6. Build / test receipts

```
$ dotnet build CoreBanking.Connectors.Module/CoreBanking.Connectors.Module.csproj -v q
Build succeeded. 0 Warning(s) 0 Error(s)  (~4s)

$ dotnet build KoreNet.API/KoreNet.API.csproj -v q
Build succeeded.  (pre-existing MSB3277 Azure.Identity version-conflict warnings only)

$ dotnet test KORS.GoLive.Module.Tests --filter CoreBankingPostingIdentityTests
Passed!  Failed: 0, Passed: 6, Skipped: 0, Total: 6
```

New tests (`KORS.GoLive.Module.Tests/CoreBankingPostingIdentityTests.cs`):

- `IdenticalPostingWithoutIdentity_DerivesIdentity_AndSecondPostIsBlocked`
- `SamePaymentId_WithDifferentInstruction_FailsClosed`
- `ResolvedIdentity_IsForwardedToConnectorCore`
- `FailedPosting_AllowsRetryWithSameIdentity`
- `MissingLickSignature_StillRejectedBeforeIdentityChecks`
- `InstructionHash_IsDeterministicAndBindsPayload`

### Pre-existing test-project breakage (NOT mine — flagged for owner)

`KORS.GoLive.Module.Tests` does not compile on this branch independent of my
change:

- `EibWebhookIntegrationTests.cs` uses `EmiratesIslamicBank.Module` types but
  the test csproj has no reference to that project (31 CS0103 errors).
- `CoreBankingConnectorRegistrationTests.cs` has 3 CS1503 errors — a parallel
  wave's uncommitted `IConnectorInstitutionalCatalog` signature change
  (added `connectorId` params) broke its mocks.

To execute my tests I temporarily moved those two files aside, ran the suite
(6/6 pass), and restored them byte-for-byte. No test files were modified.
`packages.lock.json` churn from `dotnet restore` was reverted where it was
solely my build's doing; remaining lock-file diffs belong to parallel waves.

## 7. Files changed

- `CoreBanking.Connectors.Module/Abstractions/ICoreBankingConnector.cs` — 3 new optional identity fields on `PostingExecutionRequest`.
- `CoreBanking.Connectors.Module/Abstractions/CoreBankingConnectorBase.cs` — identity resolve/bind/dedupe/outcome-marking in `ExecutePostingAsync`.
- `CoreBanking.Connectors.Module/Services/CoreBankingTruthGuards.cs` — **new** guard facade.
- `CoreBanking.Connectors.Module/Connectors/{Avaloq,Backbase,Bantotal,FIS,Finacle,Finastra,Fiserv,Flexcube,Hogan,Mambu,Nucleus,OFSS,SAPBanking,Silverlake,TCSBaNCS,Temenos}Connector.cs` — forward `paymentId`/`instructionHash`/`executionId` upstream.
- `KoreNet.API/Services/ConnectorInstitutionalCatalog.cs` — identity bind + namespaced dedupe + deterministic `transactionId` + payload identity fields + outcome marking.
- `KORS.GoLive.Module.Tests/CoreBankingPostingIdentityTests.cs` — **new** tests.
