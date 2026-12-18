# KoreNet Mobile — Testing

## Unit tests — `KoreNetMobileApp.Tests`

Plain `net10.0` xUnit project. The MAUI head can't be referenced, so
platform-free source files are compiled in via `<Compile Include>` — keep new
domain/API logic free of `Microsoft.Maui.*` so it stays testable.

Current coverage (60 tests):

- `PaymentStatusCatalog`: wire→canonical mapping; unknown→Unknown; terminal
  flags; internal-credit ≠ externally verified.
- `ProvenanceDisplay`: label honesty incl. KoreNet-hosted-agent-named-after-
  bank never reads as bank-side; simulator never reads as real.
- `ApiRetryPolicy`: mutations never retried without idempotency key; safe-read
  retries; transient status table; capped exponential backoff.
- `IdempotencyKeyProvider`: scope→key stability, distinctness, reset.
- `LickSigner`: deterministic signing, per-key variance, fail-closed stamping.
- `CorrelationIdProvider`, `ApiResult.ClassifyStatus`, Indeterminate wording.

Run: `dotnet test` in `KoreNetMobileApp.Tests`.

## Integration / E2E (outstanding)

No emulator/device E2E exists yet. Required critical journeys before release
(per master spec §48): login, MFA, account overview, beneficiary create,
payment create, payment approve, payment track, receipt view, settlement
status, reconciliation exception, document download, logout/revocation.

## Contract testing (outstanding)

Backend schemas are consumed via System.Text.Json; schema drift currently
surfaces as `Unparseable response` errors — a real consumer-driven contract
suite is outstanding and listed in the readiness report.
