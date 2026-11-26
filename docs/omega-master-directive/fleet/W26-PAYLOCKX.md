# Wave-26 Agent A — PayLocksX `IPayLocksXService` full implementation

Date: 2026-11-26 · Scope: `PayLocksX.Module`, `Fabric.Data`, `KoreNet.API` PayLockXController.
Owner directive: "no stubs or missing implement in full". No commits made.

## What was missing

`IPayLocksXService` (20 members) existed in `PayLocksX.Module/Services/IPayLocksXService.cs`
with **no implementation class**. `KoreNet.API/Controllers/PayLockXController.cs` returned
honest 501s on 5 endpoints and a fabricated empty list on `GET locks`.

## Implemented

### `PayLocksX.Module/Services/PayLocksXService.cs` (NEW, ~970 lines)

All 20 interface members implemented against `FabricDbContext`:

- **Locks**: `CreatePaymentLockAsync` (owner-verified LICK signature, expiry must be
  future, approver set persisted as JSON), `UpdateLockConditionsAsync` (owner-signed,
  blocked while disputed), `ExtendLockTimelockAsync` (owner-signed, real `DateTime.UtcNow`
  check — an elapsed lock is transitioned to `Expired` and extension refused),
  `GetLockAsync`, `GetActiveLocksByOwnerAsync` (Active + not-yet-expired),
  `GetExpiredLocksAsync` (sweeps `Active && ExpiresAtUtc <= now` → `Expired` with audit
  rows — real timelock enforcement, not a read-only report).
- **Release / refund**: `ReleasePaymentLockAsync` — blocks on expiry (auto-expires),
  open dispute, missing `ProofOfCondition` when `ReleaseCondition` set; beneficiary LICK
  signature required for single-party locks; named-approver sets require verified-signature
  quorum (`ApproverSignatures` entries in `approverAddress:signature` form, each verified
  via LICK against its own signer; unauthorized approvers rejected). `RefundExpiredLockAsync`
  — owner-signed, only after `ExpiresAtUtc` elapsed. `ForceReleaseLockAsync` — authority
  signer `PayLocksX-Authority`, reason mandatory.
- **Multi-sig**: `SubmitApprovalSignatureAsync` (approver must be in the named set when
  configured; signature verified over `paylockx.lock.approve|{lockId}|{approver}`;
  idempotent per (lock, approver) via composite PK), `GetApprovalStatusAsync`,
  `GetRequiredApproversAsync`, `IsQuorumReachedAsync`.
- **Disputes**: `RaiseDisputeAsync` (disputant-signed, one open dispute per lock),
  `ResolveDisputeAsync` (arbiter signer `PayLocksX-Arbiter`; outcomes map to real state:
  `ReleaseToBeneficiary`→Released, `RefundToOwner`→Refunded, `SplitPartial`→lock stays
  Active with resolution recorded — no split math is fabricated, `EscalateToArbitration`→
  dispute Escalated), `GetDisputeAsync`.
- **PayBlockX coordination**: `LinkToPayBlockXEscrowAsync` (Active locks only; the
  interface carries no fresh signature, so authorization is derived from re-verifying the
  stored creation signature over the canonical create payload — provenance check, fail
  closed; the link moves no funds), `SettleWithPayBlockXAsync` (fresh owner LICK signature
  over `paylockx.escrow.settle|{lockId}|{escrowId}`, linked-escrow match enforced, quorum
  enforced for named-approver sets, status → `Settled`).
- **Analytics**: `GetLockSummaryAsync` (counts across all locks in window; volumes summed
  for the dominant currency only — `Currency` field reports which; documented, not
  silently mixed), `GetLockAuditTrailAsync` (append-only `PayLockXAuditEvents`).

### Signature verification (fail-closed, real)

Every mutating call goes through `IUniversalLickService.ValidateLickSignatureAsync`
(HMAC-SHA256 with RS256 dual-verify fallback; keys from env / Azure Key Vault via
`ILickKeyService`). Signer id = acting address; authority/arbiter use fixed signer ids.
Canonical pipe-delimited payloads per operation are documented in the class XML doc.
Missing/invalid signature → rejection; validation exceptions → rejection (never pass).

`TxHash` is never fabricated — left null until a real rail reports one.

### Entities added (`Fabric.Data`)

- `Entities/PayLocksXEntities.cs`: `PayLockXLockEntity`, `PayLockXApprovalEntity`
  (composite key LockId+ApproverAddress), `PayLockXDisputeEntity`, `PayLockXAuditEventEntity`.
- `Data/FabricDbContext.PayLocksX.cs`: 4 DbSets on the shared partial `FabricDbContext`.
- `Data/Configuration/PayLocksXConfigurations.cs`: table/key/index/precision mappings
  (picked up by existing `ApplyConfigurationsFromAssembly`).
- `Migrations/20261126000001_AddPayLocksXStore.sql` + `Migrations/SqlServer/…sql`:
  hand-written DDL matching the Quest wave-25 pattern (Postgres + T-SQL variants).
  **The migration SQL must be applied to the FabricDb by the deploy pipeline** — EF
  migrations are not auto-applied in this repo.

### DI registration

- `PayLocksX.Module/Program.cs`: `AddFabricData` (only when a FabricDb connection string
  resolves — same guard pattern as KoreNet.API:418) + `AddScoped<IPayLocksXService,
  PayLocksXService>`; added `AddKoreNetServiceBusOnly` so `IEventPublisher` resolves in
  the standalone module host (previously only KoreNet.API registered it).
- `KoreNet.API/Program.cs` (~line 2061): `AddScoped<IPayLocksXService, PayLocksXService>`
  next to the other wave-25 module registrations. `FabricDbContext` already registered
  via `AddFabricData` (line ~667); `IEventPublisher` via `AddKoreNetServiceBusOnly`
  (line 1551).
- `KoreNet.API/KoreNet.API.csproj`: added `ProjectReference` to `PayLocksX.Module`.

### Controller wiring (`KoreNet.API/Controllers/PayLockXController.cs`)

All six stubbed endpoints now call the real service; request DTOs extended with the
fields the service contract requires (`ownerAddress`, `beneficiaryAddress`, `chain`,
`expiresAt`/`expiresInHours`, `lickSignature`, `requiredApprovers`, `releaseCondition`,
`escrowId`, `approverSignatures`, `proofOfCondition`):

- `POST /api/paylockx/lock` → `CreatePaymentLockAsync`
- `POST /api/paylockx/lock/{id}/release` → `ReleasePaymentLockAsync` (now accepts body)
- `POST /api/paylockx/lock/{id}/extend` → `ExtendLockTimelockAsync`
- `GET  /api/paylockx/lock/{id}` → `GetLockAsync` (404 when absent)
- `GET  /api/paylockx/locks?owner=` → `GetActiveLocksByOwnerAsync` (owner now required;
  the previous fabricated empty list is gone)
- `POST /api/paylockx/escrow` → `CreatePaymentLockAsync` + optional
  `LinkToPayBlockXEscrowAsync` when `escrowId` supplied

Error mapping: `NOT_FOUND`→404, `INVALID_REQUEST`/`SIGNATURE_REQUIRED`→400,
`SIGNATURE_INVALID`/`APPROVER_NOT_AUTHORIZED`→403, state/quorum/dispute/expiry conflicts→409,
other→500. No 501s remain on this controller.

## Build result

**NOT VERIFIED — `dotnet` CLI is denied in this background session** (every `dotnet`
invocation, including `dotnet --version`, was auto-denied). The parent agent must run:

```
dotnet build PayLocksX.Module/PayLocksX.Module.csproj
dotnet build KoreNet.API/KoreNet.API.csproj
```

Static review performed instead: namespaces/usings verified against sibling modules
(Quest EF-store pattern), DI graph traced (`FabricDbContext`←`AddFabricData`,
`IEventPublisher`←`AddKoreNetServiceBusOnly`, `IUniversalLickService`/`IAuditTrail`/
`IStructuredLogger`←`AddCommonFabric`), record positional-ctor argument order checked
against `IPayLocksXService.cs`, brace balance of the rewritten controller verified.

## Genuinely external / follow-ups

- **DB migration apply**: `20261126000001_AddPayLocksXStore.sql` must be run against
  FabricDb (Postgres and/or SqlServer variant) before lock endpoints work — same
  deploy-pipeline step as the Quest attestation migration.
- **LICK signer keys**: authority (`PayLocksX-Authority`) and arbiter
  (`PayLocksX-Arbiter`) operations resolve keys via `LICK-KEY-{signer}` →
  `KORE-LICK-HMAC-KEY` fallback in `LickKeyService`; if only per-signer Key Vault
  secrets exist, those two signer ids need vault entries or the shared key.
- **`LinkToPayBlockXEscrowAsync` contract limitation**: the interface passes no
  signature, so the link authorizes via creation-signature provenance re-verification.
  Hex-format LICK signatures have a ±30s validity window, so a link attempted long
after creation with a hex signature will fail closed — the settle path always requires
  a fresh signature regardless. Worth a contract revision (add `lickSignature` param)
  in a future wave.
- **`SplitPartial` dispute outcome** deliberately does not move funds — the contract
  carries no split instructions; resolution is recorded and the lock stays Active.
- **No chain/rail settlement**: release/settle change lock state only; `TxHash`
  remains null until a real rail reports one. Actual fund movement is out of scope
  for this module (money-path gate applies).
- `kapi-ctx2/PayLocksX.Module` is a stale build-context copy — intentionally untouched.
