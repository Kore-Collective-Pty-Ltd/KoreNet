# W26 — Parallel Batch Execution (Wave-26 Agent C)

## Scope

W25-A flagged `Parallel10ExecutionController` and `Parallel30ExecutionController`
returning 501 `NOT_IMPLEMENTED` on all batch endpoints — no Parallel backend
existed in-repo. This wave implements the full batch execution engine in-API.

## Endpoint inventory

### `Parallel10ExecutionController` — `POST /api/parallel10/*` (MaxParallelism = 10)

| Endpoint | Status | Implementation |
|---|---|---|
| `treasury-link-batch` | **IMPLEMENTED** | `LinkedBankAccountEntity` via `ILinkedBankAccountStore` (FabricDbContext), vault existence + KoreId resolution (explicit `KoreId` or vault `OwnerId`), idempotent re-link, `AuditEvents` row per item |
| `vault-pair-batch` | **IMPLEMENTED** | `BankAccountPairing` via `IBankAccountPairingRepository`, vault existence check, `BankAccepted=false` (internal provisioning is not bank acceptance), `AuditEvents` row |
| `transfer-batch` | **IMPLEMENTED** | Real `TreasuryTransfer` rows via `ITreasuryTransferService.CreateBankTransferAsync` (idempotency-keyed, `PENDING`/`DISPATCHING` queue for the movement orchestrator). Source vault resolved from `SourceVaultId` or `LinkedBankAccounts` by account number; recipient resolved from `RecipientCode` or `TreasuryRecipients` (ExternalReference / AccountIdentifier, active only). Unresolvable items fail honestly |
| `visibility-sync-batch` | **IMPLEMENTED** | Target verified against `Vaults`/`LinkedBankAccounts`; UV modes validated against `UniversalVisibilityService.SupportedModes`; `BroadcastOperationAsync("PARALLEL_VISIBILITY_SYNC")` + `AuditEvents` row. There is no per-account UV push API — sync is broadcast + durable audit |
| `orchestrate-batch` | **IMPLEMENTED** | Per workflow: LINK → PAIR → TRANSFER → SYNC phases in one DI scope; per-phase pass/fail recorded in `Phases[]`, stops at first failed phase with `Status=FAILED` and phase-level error |
| `deployment/batch` | **EXTERNAL-BLOCKED (honest)** | No Kubernetes/cluster client exists in-repo. Implemented config-driven client: `Parallel:Deployment:ApiBaseUrl` (+ `ApiKey`, env `PARALLEL_DEPLOYMENT_API_BASE`/`_API_KEY`) → `POST {base}/v1/deployments`. When unconfigured every item fails with `DEPLOYMENT_BACKEND_NOT_CONFIGURED`-style error and a `PARALLEL_DEPLOYMENT_BLOCKED` audit row is written — no fabricated DEPLOYED results |
| `health`, `readiness`, `metrics`, `lick/authenticate`, `uv/visibility`, `gfo/execute`, `cross-integration/sync`, `orchestrator/execute` | unchanged | Already real (`LiveHealthResponses`, LICK/UV services, `ProductionEndpointHelper`) |

### `Parallel30ExecutionController` — `POST /api/parallel/*` (MaxParallelism = 30)

Same five batch endpoints as parallel10 (no deployment endpoint) — all wired to
the same `IParallelBatchExecutionService`.

`Parallel40ExecutionController` (`/api/parallel40`) was already implemented
(in-memory sovereign orchestrator path) — untouched.

## Architecture

- New `KoreNet.API/Services/ParallelBatchExecutionService.cs`
  (`IParallelBatchExecutionService`): generic semaphore-bounded runner
  (`MaxItemsPerBatch = 500` hard cap, parallelism clamped to the surface
  ceiling). **One DI scope per item** → one `FabricDbContext` per item, so
  parallel EF work never shares a context.
- All writes go through existing production services/repositories — no canned
  data, no fabricated success statuses. Transfers report the real
  `TreasuryTransfer.Status` (`PENDING`) — they are queued for the movement
  orchestrator, not marked dispatched.
- Audit: `AuditEventEntity` rows via `SovereignPersistenceHelper.AddAuditEvent`
  per item plus one `PARALLEL_<OP>_BATCH` summary event per batch.
- DI: `AddScoped<IParallelBatchExecutionService, ParallelBatchExecutionService>`
  in `Program.cs` (next to `ITreasuryTransferService`).

## Wire-contract additions (backward compatible, all optional)

- `TreasuryLinkItem*`: `VaultId`, `KoreId`, `Role`, `Jurisdiction`
- `VaultPairItem*`: `Jurisdiction`
- `TransferBatchItem*`: `SourceVaultId`, `RecipientCode`
- `OrchestrationWorkflowItem*`: `KoreId`, `SwiftCode`, `BranchCode`,
  `Jurisdiction`, `UvModes`

Items missing resolvable references (vault, KoreId, recipient) fail per-item
with explicit errors rather than writing orphaned rows.

## Honest-failure notes

- **transfer-batch / orchestration TRANSFER phase**: requires the destination
  to be a registered active `TreasuryRecipient` (by code, external reference,
  or account identifier). New beneficiaries must be onboarded first — the batch
  does not auto-create recipients.
- **visibility-sync**: "sync" = target verification + mode validation +
  visibility-fabric broadcast + durable audit. There is no synchronous
  per-account UV pull endpoint; `VISIBILITY_API_ENDPOINT`-backed reads remain
  the single-shot path.
- **deployment/batch**: external-blocked until a deployment API base URL is
  configured; per-item failure + audit, never synthetic success.

## Build status

`dotnet build` could not be executed — the `dotnet` CLI is denied for this
background agent. Code was self-reviewed against existing signatures
(`ITreasuryTransferService`, `ILinkedBankAccountStore`,
`IBankAccountPairingRepository`, `ITreasuryRecipientService`,
`IUniversalVisibilityService`, `FabricDbContext` DbSets, `SovereignPersistenceHelper`).
**Parent agent: run `dotnet build KoreNet.API/KoreNet.API.csproj` and fix any
residual compile errors.**
