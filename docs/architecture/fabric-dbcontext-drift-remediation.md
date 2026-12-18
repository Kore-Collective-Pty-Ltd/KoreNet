# FabricDbContext production drift — reconciliation program required

Date: 2026-12-05
Status: tracked, deliberately exempted from the bulk migration runner

## Decision

`Fabric.Data/Fabric.Data.csproj` (`FabricDbContext`) and
`PaymentFinality.Module/PaymentFinality.Module.csproj` are registered in the
migration runner's explicit exemption inventory rather than in `EF_PROJECTS`.
This is an operational containment decision, not a correction of the drift and
not a masking migration. `PaymentFinalityDbContext` is only a
backward-compatibility shim over `FabricDbContext`: the module dependency-injection
code states that its persistence model was folded into the shared fabric/finality
store, so it has no independent schema authority and must not double-migrate those
tables.

The exemption exists so the bulk migration runner can report truthfully for the
remaining healthy DbContext fleet while Fabric receives a separately designed,
reviewed, and evidenced reconciliation program. The exemption must remain
visible in coverage output and must not be interpreted as "Fabric is healthy".

## Evidence established on 2026-12-03

A scratch EF Core 10.0.3 scaffold against the production SQL Server database
reproduced `PendingModelChangesWarning` and generated a very large migration,
`20261203142637_FabricModelDriftRemediation`, containing approximately:

- 298 `CreateTable` operations
- 960 `CreateIndex` operations
- 146 `RenameColumn` operations
- 24 `AlterColumn` operations
- 3 `AddColumn` operations
- 1 `DropForeignKey` operation and 1 `AddForeignKey` operation

Production verification then showed:

- `dbo.__EFMigrationsHistory` already contains
  `20261005092932_SqlServerBaseline`, `20261112085320_TransferHolds`, and four
  repo-absent `2026112614xxxx_SnapshotResyncSqlServer` rows.
- `fabric.TransferHolds` exists.
- `fabric.PayLockXLocks` and `fabric.AtomicSwapRecords` do not exist.
- Of the 298 scaffolded create-table operations, 231 target tables already
  exist and 67 are missing.
- All 146 rename source columns still exist; only 10 rename targets already
  exist.
- Sample type drift is real: `ops.txn_state.TriggerEventId`,
  `CorrelationId`, and `Uetr` are `nvarchar` in production while the model
  expects `uniqueidentifier`; lengths and casing also diverge.

This combination of live schema uncertainty and repo-absent migration history
means the difference is real and substantial. It must not be hidden with an
empty migration, a snapshot-only rewrite, or `ConfigureWarnings` suppression.

## Required reconciliation program

Fabric remediation must be planned as its own program with explicit owners and
roll-forward/rollback evidence. At minimum it must:

1. Reconstruct the authoritative migration lineage, including the four
   repo-absent `2026112614xxxx_SnapshotResyncSqlServer` rows already present in
   production history.
2. Produce a complete table/column/type/matrix diff from production, grouped by
   schema and business ownership.
3. Classify every difference as one of: already correct production state,
   intentionally legacy shape, safe additive correction, destructive correction
   requiring data migration, or model error requiring code/snapshot correction.
4. Reconcile the EF model and snapshot to the verified authoritative reality,
   using reviewed explicit migrations only where a database change is genuinely
   required.
5. Preserve production data and avoid payment-path writes. Any data migration
   must have its own approval, backup, verification, and rollback plan.
6. Only after the warning is eliminated honestly, remove `Fabric.Data` and
   `PaymentFinality.Module` from the runner exemption inventory and return the
   authoritative context(s) to `EF_PROJECTS` after confirming whether the shim
   should remain exempt as a non-owning legacy type.

## Operational rule

Until that program completes, the bulk migration runner must not run
`dotnet ef database update` for `FabricDbContext` and must not auto-scaffold a
migration for it. `MIGRATION_AUTO_ADD` remains unsafe for Fabric because the
scaffolded surface is large and includes operations whose correctness cannot be
inferred mechanically.
