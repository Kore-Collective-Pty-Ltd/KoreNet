# PaymentsSA SQL Server schema drift evidence

Date: 2026-12-06
Database: `korenet-sql-san-prod.database.windows.net/KoreNetProd`
Context: `PaymentsSADbContext`
Baseline migration: `20261004230932_SqlServerBaseline` (EF product version `10.0.3`)

## Status

All six baseline tables and all baseline secondary indexes exist in the
`payments_sa` schema. The `payments_sa.__EFMigrationsHistory` table exists and,
when inspected on 2026-12-06 before the post-merge validation run, already
contained the baseline row:

- `20261004230932_SqlServerBaseline` / `10.0.3`

That row was therefore **not** evidence of a successful post-merge runner
reconciliation; it was already present before the new image validation. The
runner must not claim ownership of having inserted it.

## Shape comparison against the generated idempotent baseline script

The comparison used the offline `dotnet ef migrations script --idempotent`
output for `PaymentsSADbContext` and read-only `sys.columns`/`sys.indexes`
metadata. Column existence, nullability, and index names were compared. SQL
Server `numeric`/`decimal` synonym differences are not listed as drift.

Genuine shape differences found:

| Table | Difference |
|---|---|
| `payments_sa.clearing_confirmations` | Baseline expects required column `payload_json` (`nvarchar(max)`); live table has required column `payload` (`nvarchar(max)`) instead. This is a column-name mismatch, not merely an additive difference. |
| `payments_sa.outbox_messages` | Baseline expects `retry_count` `int NOT NULL` with default `0`; live column is nullable. |
| `payments_sa.transactions` | Baseline expects `uetr` `nvarchar(64) NOT NULL`; live column is nullable. |
| `payments_sa.transactions` | Baseline expects `escalation_tier` `int NOT NULL` with default `0`; live column is nullable. |
| `payments_sa.transactions` | Live table has additional nullable column `settlement_status` (`nvarchar(30)` stored as `sys.max_length=60`). Extra additive columns do not block EF operation but are not part of the baseline model. |
| `payments_sa.idempotency_keys` | Live table has both `ix_idempotency_keys_message_consumer` and `ux_idempotency_keys_message_consumer`; the baseline has only `ix_idempotency_keys_message_consumer` as a unique index. The extra unique index appears duplicative/legacy and requires ownership review. |

No baseline secondary index was missing. Primary-key name casing/case variants
were ignored because SQL Server object-name comparison is case-insensitive in
this database and EF does not manage primary keys as separate `CREATE INDEX`
operations.

## Operational consequence

Because the baseline history row is present, `dotnet ef database update` treats
the baseline migration as applied and does not inspect or repair these column
shape differences. A successful EF update therefore means only that there are
no pending EF migration operations; it is **not** proof that the live
PaymentsSA table shape exactly matches the baseline model.

The table-existence reconciliation in the migration runner is intentionally an
operational drift repair for replayed `CREATE TABLE` batches. It is not a full
schema-equivalence certification. The differences above must be remediated
through a separately reviewed PaymentsSA schema-owned migration/runbook. Do not
perform silent renames, nullability tightening, index drops, or data backfills
in the bulk migration runner: those operations are non-additive and can affect
live payment paths.

## Required remediation posture

1. Treat `payload` -> `payload_json` alignment, nullability tightening, and
   duplicate-index cleanup as a PaymentsSA-owned schema remediation with a
   reviewed rollout/rollback plan.
2. Keep PaymentsSA in the non-exempt bulk EF set while its EF history is
   accurate enough for subsequent migrations to apply normally.
3. Do not use the runner's reconciliation path as evidence that the column
   shapes above are correct; cite this document instead when assessing schema
   conformance.
