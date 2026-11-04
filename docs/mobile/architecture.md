# KoreNet Mobile — Architecture

## Stack

.NET MAUI (`KoreNetMobileApp.csproj`), currently targeting `net10.0-android`.
iOS project files exist under `Platforms/iOS` but iOS is not yet an enabled
target framework — enabling it requires macOS signing infrastructure and a
second release review.

MVVM via `CommunityToolkit.Mvvm`. Shell navigation via `AppShell.xaml`.

## Layers

```
Views (XAML + code-behind, DI-injected ViewModels)
  ↓
ViewModels (ObservableObject + RelayCommand)
  ↓
Domain services (PaymentService, VaultService, BlockchainService, EscrowService,
                PdfGenerationService, OmniViewService, EcosystemGatewayService)
  ↓
IKoreNetApiService — typed endpoint surface
  ↓
KoreNetApiClient — single HTTP choke point: auth, correlation, idempotency,
                   LICK signing, read-retry, error classification
  ↓
KoreNet API (per-environment base URL)
```

Rules:

- No `HttpClient` use outside `KoreNetApiClient`, `AuthenticationService`
  (auth endpoints only) and `EcosystemGatewayService` (health probes only).
- No domain object reaches a View with a client-invented status. Backend
  lifecycle is authoritative.
- No service reads `Environment.GetEnvironmentVariable` — meaningless on
  device. Configuration is `Configuration/AppEnvironment.cs`, compiled per
  environment.

## Key contracts

| Concern | Implementation |
|---|---|
| Correlation | `X-Correlation-ID` + `x-sentinel-trace` on every request (`KR-MOB-YYYYMMDD-xxxxxxxx`) |
| Idempotency | `Idempotency-Key` on every mutation; per-scope keys persisted in SecureStorage |
| Retry | GETs only, 3 attempts, exponential backoff+jitter; mutations never auto-retried without key |
| Errors | `ApiResult<T>` + classified `KoreNetError` (Indeterminate = "do not resubmit") |
| Signing | LICK HMAC-SHA256 headers; fail-closed when key unprovisioned where required |
| Provenance | `DataProvenance` on balances/statuses; labels never collapse to "confirmed" |
| Status | `PaymentLifecycleStatus` canonical enum; unmapped wire values → `Unknown` |

## What this app deliberately does NOT do

- Hold signing keys, private keys or banking secrets (backend/HSM concern).
- Render "proofs" of payment, settlement or compliance locally.
- Auto-retry financial mutations.
- Present shadow-ledger, agent-reported or simulated state as bank truth.
