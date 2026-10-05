# DEPRECATED — staged, not removed

**Work order:** WO-2026-1004 (PD-1 owner decision: MSSQL-only target;
PD-7: EF migrations authoritative for EF-modeled DDL).

The PostgreSQL EF migration lineage in this directory (and in
`Fabric.Data/Migrations/EF/PostgreSql/`) is superseded by the SQL Server
baseline `Fabric.Data/Migrations/20261005092932_SqlServerBaseline.cs`
(345 `CreateTable` ops, applied green on managed Azure SQL in the WS-10
rehearsal). These files are compile-excluded and inert.

**PRESERVED for data lineage:** this set includes ~40 data seed/backfill
migrations (`SeedVzUsdVault`, `LinkBryanKmaUmaToBanking`, …) whose data
operations are NOT carried by the schema baseline. The port/delegate
decision for those operations is recorded under `carriedIntoCutover` in
`config/registry/persistence-divergence.v1.yaml` and must be resolved
before this directory is deleted.

**Removal is owner-gated.** Marker only — nothing is deleted here.
