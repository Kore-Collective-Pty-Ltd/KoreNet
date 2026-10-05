# DEPRECATED — staged, not removed

**Work order:** WO-2026-1004 (PD-1 owner decision: MSSQL-only target;
PD-7: EF migrations authoritative for EF-modeled DDL).

The PostgreSQL EF migration lineage in this directory (and in
`Fabric.Data/Migrations/EF/PostgreSql/`) is superseded by the SQL Server
baseline `Fabric.Data/Migrations/20261005092932_SqlServerBaseline.cs`
(345 `CreateTable` ops, applied green on managed Azure SQL in the WS-10
rehearsal). These files are compile-excluded and inert.

**PRESERVED for data lineage:** inventory found exactly FOUR pg lineage
files contain data operations (the "~40" estimate was loose). Their T-SQL
ports now live in `db/azure-sql/041_fabricdata_dataops_port.sql` — applied
and verified idempotent on managed Azure SQL (44 reference rows + guarded
backfills). This directory is retained until the owner orders removal; the
data-operations dependency is closed.

**Removal is owner-gated.** Marker only — nothing is deleted here.
