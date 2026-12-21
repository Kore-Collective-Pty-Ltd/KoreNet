# DEPLOY-SQL-ATOMICSWAP — Wave-26 Gap Fix: AtomicSwapStore

**Date:** 2026-11-27 (UTC)
**Target:** `KoreNetProd` on `korenet-sql-san-prod.database.windows.net`
**Scope:** DDL only — one table + two indexes. No DML, no DROP, no ALTER of existing objects.
**Authority:** Owner-instructed deploy. Same connection path as `DEPLOY-SQL.md` (pyodbc `SQL_COPT_SS_ACCESS_TOKEN` via `az account get-access-token`, no credentials in repo or output).

## Background

`Fabric.Data/Migrations/SqlServer/20261126000003_AddAtomicSwapStore.sql` was part of the
wave-26 batch (alongside `20261126000001_AddPayLocksXStore.sql` and
`20261126000002_AddOnOffRampQuoteStore.sql`) but was **not applied** in the wave-26 migration
deploy. `dbo.AtomicSwapRecords` did not exist in prod, which would break
`AtomicSwapController` / `BlockchainAtomicSwapService` (`IBlockchainAtomicSwapService`) —
the durable store backing `GetSwap` / `ListActive`.

## Migration file review

- Idempotency guards confirmed: `IF OBJECT_ID(N'dbo.AtomicSwapRecords', N'U') IS NULL` wraps
  the `CREATE TABLE`; both indexes are wrapped in `IF NOT EXISTS (SELECT 1 FROM sys.indexes ...)`.
- sha256 of file: `fa668d6acad34f0fce7797d0ac9e826ae383814f542e583965887d4a513c3cb8`
- 3 statements: CREATE TABLE, CREATE INDEX IX_AtomicSwapRecords_StatusCreatedAtUtc,
  CREATE INDEX IX_AtomicSwapRecords_CorrelationId.

## Application

All 3 statements applied cleanly, zero errors. Evidence JSON:
`deployments/sovereign_evidence/module-ddl-sqlserver-atomicswap-20261127163438.json`
(follows the wave-26 `module-ddl-sqlserver-wave26-*.json` convention: per-file sha256,
per-statement labels, verified tables/columns/indexes).

## Post-deploy verification (queried against prod sys catalog)

| Check | Result |
|---|---|
| `dbo.AtomicSwapRecords` in sys.tables | present |
| Row count | 0 |
| Columns | 13/13 match migration (SwapId nvarchar PK, GiveAsset, GiveAmount decimal(38,18), ReceiveAsset, FromAddress, Network, CorrelationId, Status, TransactionHash, Error, DetailsJson, CreatedAtUtc datetimeoffset, CompletedAtUtc) |
| Indexes | `PK_AtomicSwapRecords`, `IX_AtomicSwapRecords_StatusCreatedAtUtc`, `IX_AtomicSwapRecords_CorrelationId` all present |

## Sweep: other unapplied SqlServer migrations?

Every `*.sql` in `Fabric.Data/Migrations/SqlServer/` was diffed against `sys.tables` in prod
(163 dbo tables). Result:

- **All other migrations fully applied.** `AtomicSwapRecords` was the only missing object.
- `20260918000002_ShadowLedgerAmountNumeric.sql` (an ALTER-type migration, not table creation)
  verified already applied: `fabric.ShadowLedgerEntries.Amount` and `.BalanceAfter` are both
  `decimal(28,8)` in prod. No action needed.
- Nothing else outstanding; no out-of-scope migrations were applied or required.

## Notes

- The repo helper `Scripts/_apply_module_ddl_sqlserver.py` applies the whole directory; because
  the shadow-ledger ALTER migration is not statement-split-safe under its naive splitter, the
  single-file application was done directly mirroring the established pattern instead. The
  migration's own IF guards make the operation idempotent — re-running either path is safe.
- `AtomicSwapController` / `BlockchainAtomicSwapService` dependencies are now satisfied in prod.
