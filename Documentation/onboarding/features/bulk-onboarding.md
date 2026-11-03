# Bulk Onboarding (§63)

CSV/batch intake through the same Universal Onboarding Factory — one engine,
no parallel bulk pipeline. Each row resolves its own template and payload;
failures are isolated per row and fail closed into review rather than
partial-committing a batch.

## Spec → code map

| Concern | File |
|---|---|
| Batch + row entities (`onboarding.bulk_batches`, `onboarding.bulk_rows`) | `Entities/` — bulk entities, `IEntityTypeConfiguration` auto-picked |
| Batch parse, row validation, per-row initiation, status roll-up | `Services/BulkOnboardingService.cs` (`IScopedService`) |
| REST surface `api/onboarding/bulk/*` | `Controllers/BulkOnboardingController.cs` |
| MSSQL schema | `sql/022_bulk_onboarding.sql` |
| Tests | `UniversalOnboarding.Module.Tests/BulkOnboardingTests.cs` |

## Flow

1. `POST api/onboarding/bulk` — upload CSV/rows; batch validated, rows
   queued (`PENDING`).
2. Rows initiate standard applications via `OnboardingService.InitiateAsync`
   — identical FSM, approvals, DSM path as single onboarding.
3. Per-row outcome recorded (`INITIATED | FAILED` + error); batch state
   rolls up (`PROCESSED | PROCESSED_WITH_ERRORS`).

## Governance

- Correlation IDs are generated per row — batch correlation links the set.
- Every row initiation emits `OnboardingStarted` via the audit fabric;
  batch completion emits a summary audit event.
- No bypass: bulk rows cannot skip template resolution or approval chains.
