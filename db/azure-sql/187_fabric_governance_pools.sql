-- 187_fabric_governance_pools.sql
-- Remediation azure-sql-schema-gaps (gap 5): fabric.liquidity_pools,
-- fabric.reserve_pools and fabric.vault_reserve_backing.
--
-- Live, non-retired readers require these tables:
--   KoreNet.API/Controllers/UllUpstreamFacadeController.cs:112,138
--       SELECT ... FROM fabric.liquidity_pools
--   KoreNet.Governance/Providers/SqlGovernanceProviders.cs:249,294,302,314
--       liquidity_pools / reserve_pools / vault_reserve_backing (unqualified)
-- KoreNet.Governance.csproj is referenced by KoreNet.TransactionGate,
-- KoreNet.BankingLayers, KoreNet.OmegaEngine, KoreNet.Topology and the
-- src/KoreNet.AzureSql.Host and KoreNet.OmegaEngine.Host Dockerfiles.
--
-- PostgreSQL source of record (create_missing_tables.py:21-52):
--   id BIGSERIAL PRIMARY KEY, pool_id/vault_id VARCHAR(100) NOT NULL,
--   currency VARCHAR(10) NOT NULL, balance/backing_amount NUMERIC(28,8)
--   NOT NULL DEFAULT 0, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
--   UNIQUE (pool_id|vault_id, currency).
-- The T-SQL translation below is byte-for-byte the shape already recorded in
-- migrations-sql/dc17-governance-tables.sql:4-33 (same column types, default
-- and unique-constraint names), so applying this file on a database where
-- dc17 ran is a no-op. BIGSERIAL -> bigint IDENTITY(1,1); TIMESTAMPTZ ->
-- datetimeoffset; NOW() -> SYSDATETIMEOFFSET(); NUMERIC(28,8) kept exact.
-- The PG secondary indexes idx_*_pool_currency / idx_vault_reserve_backing_vault
-- (create_missing_tables.py:30,41,52) are on exactly the UNIQUE constraint's
-- key columns, which SQL Server already backs with a unique index; dc17 omits
-- them and so does this file.
--
-- Tables are created empty. No balance, pool or backing row is written.
--
-- NOT APPLIED by the authoring worker. Apply through the normal db/azure-sql
-- path (apply_sql.py) after review.

IF OBJECT_ID(N'fabric.liquidity_pools', N'U') IS NULL
CREATE TABLE fabric.liquidity_pools (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    pool_id nvarchar(100) NOT NULL,
    currency nvarchar(10) NOT NULL,
    balance numeric(28,8) NOT NULL CONSTRAINT DF_liquidity_pools_balance DEFAULT 0,
    updated_at datetimeoffset NOT NULL CONSTRAINT DF_liquidity_pools_updated DEFAULT SYSDATETIMEOFFSET(),
    CONSTRAINT UQ_liquidity_pools_pool_currency UNIQUE (pool_id, currency)
);
GO

IF OBJECT_ID(N'fabric.reserve_pools', N'U') IS NULL
CREATE TABLE fabric.reserve_pools (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    pool_id nvarchar(100) NOT NULL,
    currency nvarchar(10) NOT NULL,
    balance numeric(28,8) NOT NULL CONSTRAINT DF_reserve_pools_balance DEFAULT 0,
    updated_at datetimeoffset NOT NULL CONSTRAINT DF_reserve_pools_updated DEFAULT SYSDATETIMEOFFSET(),
    CONSTRAINT UQ_reserve_pools_pool_currency UNIQUE (pool_id, currency)
);
GO

IF OBJECT_ID(N'fabric.vault_reserve_backing', N'U') IS NULL
CREATE TABLE fabric.vault_reserve_backing (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    vault_id nvarchar(100) NOT NULL,
    currency nvarchar(10) NOT NULL,
    backing_amount numeric(28,8) NOT NULL CONSTRAINT DF_vrb_backing DEFAULT 0,
    updated_at datetimeoffset NOT NULL CONSTRAINT DF_vrb_updated DEFAULT SYSDATETIMEOFFSET(),
    CONSTRAINT UQ_vault_reserve_backing UNIQUE (vault_id, currency)
);
GO
