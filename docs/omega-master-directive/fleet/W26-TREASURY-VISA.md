# W26 — TreasuryBooking + VisaDirectCardFunding (Agent F)

Scope: the two controllers still returning `NOT_IMPLEMENTED`/501 that sibling
wave-26 agents did not own.

## 1. `KoreNet.API/Controllers/TreasuryBookingController.cs`

Endpoints enumerated:

| Endpoint | Before | After |
|---|---|---|
| `POST /api/treasury/booking-post-query` | real dispatch to `ITreasuryBookingPostQueryService` (W25), no persistence | same dispatch **plus** durable persistence of one `fabric_ledger_entries` row per ledger posting (`EntryType=TREASURY_BOOKING_POST`, `Reference=PostId`); response gains `BookingPersisted` flag (false on persistence failure, never masks posting outcome) |
| `POST /api/treasury/vault-to-account-transfer` | 501 NOT_IMPLEMENTED | real dispatch via `ITransferHandler.ProcessVaultToBankTransferAsync` — the same vault→bank pipeline used by `TransferController`/`PaymentExecutionController` (balance check, credit-line fallback, bank dispatch, DLT anchoring, settlement relay). Validation: vaultId/account/positive 2dp amount/ISO currency → 400; handler failure → 502 `DISPATCH_FAILED`; vault not found → 404; infra failure → 503 `UNAVAILABLE`. Returns `Status=DISPATCHED` (never claims COMPLETED; visibility stays UNVERIFIED) |
| `GET /api/treasury/booking/{bookingId}` | 501 NOT_IMPLEMENTED | real lookup over `FabricDbContext.FabricLedgerEntries` (`EntryType=TREASURY_BOOKING_POST`, `Reference=bookingId`); aggregates per-ledger `success` flags from `MetadataJson` → `POSTED`/`PARTIAL`, `PostedLedgers`, `CreatedAt`, `CompletedAt`; 404 when no booking evidence exists |
| `lick/authenticate`, `uv/visibility`, `gfo/execute`, `cross-integration/sync`, `orchestrator/execute`, `health`, `readiness`, `metrics` | already implemented | unchanged |

New constructor deps (all already registered in `Program.cs`):
`FabricDbContext`, `Common.Fabric.Audit.IAuditTrail`,
`KoreNet.API.Handlers.ITransferHandler`, `KoreNet.API.Messaging.IEventPublisher`.

## 2. `KoreNet.API/Controllers/VisaDirectCardFundingController.cs`

Endpoints enumerated:

| Endpoint | Before | After |
|---|---|---|
| `POST /api/orchestrator/initiate` | 501 NOT_IMPLEMENTED (audit-only) | real dispatch to `ICardsOrchestrationService` (registered `Program.cs:1900`): `WorkflowType` containing `fund` → `OrchestrateCardFundingAsync(cardId, vaultId, amount)`; containing `activat` → `OrchestrateCardActivationAsync`; anything else → 400 `UNSUPPORTED_WORKFLOW`. Validates SourceVault/TargetCard/positive amount. Orchestrator failure → 502 `ORCHESTRATION_FAILED`; throw → 503 `UNAVAILABLE`. Success → 202 `INITIATED` with real `transactionId`/`cardId` |
| `POST /api/router/calculate` | returned canned `optimalRoute="visa-direct"`, `estimatedFee=0`, `confidence=100/50` | reports only `IKoreRouterService.ProcessAsync` output: `optimalRoute`/`estimatedFee`/`confidence`/`alternativeRoutes` read from `ServiceResponse.Data` (null when absent), `success`/`status` (`ROUTED`/`ROUTE_UNAVAILABLE`) and `routerError` reflect the real result |
| `POST /api/visa-direct/ull/broadcast` | hardcoded `status="broadcast"` | `status` now mirrors `ULLComplianceBroadcast.BroadcastStatus` (falls back to `REQUESTED`) |
| `POST /api/balkc/ledger/sync` | `success=false` could still return `status="synced"` | `!ledgerResult.Success` → 502 `LEDGER_SYNC_FAILED` with the ledger service `Message` |
| `escrow/lock`, `escrow/release`, `card-gateway/visa-direct/push`, `vault/master-sync` (REQUESTED/PENDING — honest), `lick/authenticate`, `uv/visibility`, `gfo/execute`, `cross-integration/sync`, `orchestrator/execute`, `readiness`, `metrics` | already implemented/real | unchanged |

New constructor dep: `KoreNet.API.Services.ICardsOrchestrationService`
(scoped, already registered). Also fixed a latent C# rule violation —
optional `lickAuthService = null` previously preceded required parameters;
it is now last. `ICardNetworkLickAuthenticationService` remains unregistered
(KoreCardGateway excluded) so it stays optional/nullable.

Added `MaskCard` helper; replaced two unsafe `cardNumber?.Substring(...Length...)`
PAN-masking expressions (latent NRE + nullable warnings).

## Backing services found (no new service needed)

- `Common.Fabric/Services/TreasuryBookingPostQueryService.cs` —
  `ITreasuryBookingPostQueryService` (registered `Common.Fabric/DependencyInjection.cs:415`,
  `KoreNet.API/Program.cs:489`).
- `KoreNet.API/Handlers/TransferHandler.cs` — `ITransferHandler`
  (registered `Program.cs:1963`); `ProcessVaultToBankTransferAsync` is the
  production vault→bank path.
- `KoreNet.API/Services/CardsOrchestrationService.cs` — `ICardsOrchestrationService`
  (registered `Program.cs:1900`); `OrchestrateCardFundingAsync` runs
  cross-module validation → `IVaultToCardFundingService` → broadcast/notify/audit.
- `Fabric.Data` `FabricDbContext.FabricLedgerEntries` — durable booking evidence.

## Build status

`dotnet build KoreNet.API/KoreNet.API.csproj` could NOT be run by this agent —
the `dotnet` command is not pre-approved for background execution and was
auto-denied. **Parent agent must run the build and confirm 0 errors.** Static
review performed: all new types/members verified against their declarations
(`FabricLedgerEntryEntity`, `ServiceResponse`/`ServiceResult` shapes,
`TransferResult`, `CardOperationResult`, DI registrations).

## Notes / honest-limits

- Booking persistence writes `ExecutionMode="SHADOW"` — consistent with every
  existing `FabricLedgerStore` write; it is posting *evidence*, not a live GL
  mutation. Visibility/credit claims remain `UNVERIFIED`.
- `GetBookingStatus` derives `CompletedAt` from the latest ledger-entry
  `CreatedAt` (entries carry no separate completion timestamp).
- `InitiateOrchestration` returns 202 `INITIATED` only when the cards
  orchestration service reports `Success`; degraded-downstream results surface
  as the service's own `Message`.
