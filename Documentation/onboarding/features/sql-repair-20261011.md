# SQL Server repair evidence

## Completed local repairs

The canonical integration name is **OmegaPrime** (`omegaprime`). No new identity,
agent grant, bank approval or infrastructure authority was introduced.

The shared `KoreNet.Common/Persistence/KoreDb.cs` application factories now use
Microsoft SQL Server exclusively. They no longer create Npgsql connections or
data sources, bind EF to PostgreSQL, or fall back to PostgreSQL connection
variables. Explicit `postgres`, `postgresql` and `npgsql` provider selections fail
with a migration instruction rather than silently opening a legacy database.
SQL Server aliases remain `sqlserver`, `mssql` and `azuresql`.

Legacy method parameter names and Npgsql parameter/option types remain only for
source compatibility with existing callers. This does not remove all Npgsql
package references across the repository. Provider-specific query text and
schemas still need verified conversion before a caller can be deployed on SQL.

`KoreNet.API/Data/IDbConnectionSource.cs` no longer creates PostgreSQL connections.
Its legacy `NpgsqlConnectionSource` class delegates to the existing SQL source;
its name remains source-compatible, and its `IsSqlServer` value is true. SQL
connection strings are parsed before use. PostgreSQL strings are not repurposed
as SQL connection strings. Config-driven resolution never uses the legacy fallback.

The four previously reported onboarding test failures are repaired:

- Startup settings discovery resolves from the test source location instead of
  relying on build-artifact directory ancestry.
- Three bank-profile tests use disposable SQL Server LocalDB fixtures instead of
  invoking a SQL-only autonomy latch through EF InMemory.
- Each relational fixture creates only its uniquely named local test database,
  provisions the existing latch table with an explicitly test-only ARMED row,
  and removes that database afterward. The production latch is not edited,
  bypassed, disabled or armed by these tests.

These test changes address the owner's explicit request to repair the failures.
Production BankProfile, shared gate and onboarding host behavior are unchanged.

## Validation

On 2026-10-11:

| Suite | Passed | Failed | Skipped |
| --- | --- | --- | --- |
| Shared SQL persistence, including linked API source tests | 60 | 0 | 0 |
| Full Universal Onboarding suite, LocalDB enabled | 419 | 0 | 0 |
| Focused startup/BankProfile repair run | 30 | 0 | 0 |

Builds used isolated artifacts under `C:/Temp/korenet-sql-repair` and
`C:/Temp/korenet-sql-test-repair`. Structured evidence:

- `C:/Temp/korenet-sql-repair/results/BryanMaiden_BRYANDEV_2026-10-11_21_02_47_net10.0.trx`
- `C:/Temp/korenet-sql-test-repair/results/BryanMaiden_BRYANDEV_2026-10-11_21_02_52_net10.0.trx`

The API source is compiled directly into the narrow SQL persistence test project.
That validates the changed connection owner, not the entire KoreNet API solution
or every transitive dependency. Inspected changed C# files have no editor errors.

## Remaining PostgreSQL scope

`Scripts/Get-PostgresMigrationCandidates.ps1` produces structured, source-location
records without printing source lines, connection strings or credentials. It
scans workspace C#, Python, project and requirements files, excluding generated
outputs, archives and migration histories. All matches are `REVIEW_REQUIRED`.

The validation scan returned 427 direct-connection candidate records and 197
driver-dependency candidate records across 495 distinct files. These are lexical
candidates, not verified deployments or 495 distinct databases. Comments, tests,
inactive components and approved read-only migration tools can match. The converted
shared/API factory files have no direct-connection matches in this scan.

Examples requiring separate ownership review include `services/korepay/store.py`,
`services/koretreasury/store.py`, `services/tenant-platform/store.py`,
`services/korerecon/store.py` and `services/ncd-portal/app.py`.
The scanned event stores do not share one interchangeable implementation: replay,
concurrency and failure handling differ. Do not mechanically replace psycopg with
pyodbc or PostgreSQL SQL text with T-SQL without behavior tests.

Run the scanner from the repository root:

```powershell
& ./Scripts/Get-PostgresMigrationCandidates.ps1
```

The existing migration assessment and source-schema mapping remain the migration
owners' starting points. Their earlier descriptions of explicit PostgreSQL
rollback selection through `KoreDb` are superseded by this SQL-only factory repair.
Standalone approved read-only migration-source tooling must remain separately
governed; it is not an application runtime fallback.

## Deployment and data cutover

**Repository-wide PostgreSQL conversion is not complete. Nothing was deployed.**

This change deliberately fails closed when a still-legacy caller requests a
PostgreSQL provider. Do not roll the shared library across the estate until each
consumer's configuration, SQL dialect, EF mapping, schema and data parity are
validated. Otherwise a legacy-configured service can fail startup rather than
continue using PostgreSQL. That is an explicit compatibility break, not a claim
of automatic migration.

Completing the broader request requires verified SQL destination ownership and
schema mapping per remaining service, idempotent migrations, source/destination
key and value parity, encrypted approved configuration, immutable candidate
images, rollback evidence and the existing confirmed deployment/data-migration
runbook. The agent cannot infer bank data parity, fabricate approvals or issue its
own runbook confirmation. No production SQL schema, data, credentials, RBAC or
autonomy latch was changed during this repair.