-- dc17: governance-domain tables never materialized by consolidation (empty in PG
-- sources or spec-skipped). Created empty under fabric.* so governance providers
-- degrade to real empty-set reads instead of error 208. Idempotent.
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
IF OBJECT_ID(N'fabric.treasury_policy_limits', N'U') IS NULL
CREATE TABLE fabric.treasury_policy_limits (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    operation_type nvarchar(100) NOT NULL,
    currency nvarchar(10) NOT NULL,
    max_amount numeric(20,4) NULL,
    is_active bit NOT NULL CONSTRAINT DF_tpl_active DEFAULT 1,
    effective_from datetimeoffset NOT NULL CONSTRAINT DF_tpl_effective DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.strategic_capital_allocations', N'U') IS NULL
CREATE TABLE fabric.strategic_capital_allocations (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    operation_type nvarchar(100) NOT NULL,
    currency nvarchar(10) NOT NULL,
    allocated_amount numeric(20,4) NOT NULL,
    is_active bit NOT NULL CONSTRAINT DF_sca_active DEFAULT 1
);
GO
IF OBJECT_ID(N'fabric.settlement_attempts', N'U') IS NULL
CREATE TABLE fabric.settlement_attempts (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    transaction_id nvarchar(200) NOT NULL,
    uetr nvarchar(36) NULL,
    attempted_at datetimeoffset NOT NULL CONSTRAINT DF_sa_attempted DEFAULT SYSDATETIMEOFFSET()
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='IX_settlement_attempts_tx' AND object_id=OBJECT_ID('fabric.settlement_attempts'))
CREATE INDEX IX_settlement_attempts_tx ON fabric.settlement_attempts(transaction_id);
GO
IF OBJECT_ID(N'fabric.execution_log', N'U') IS NULL
CREATE TABLE fabric.execution_log (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    transaction_id nvarchar(200) NOT NULL,
    idempotency_key nvarchar(200) NOT NULL,
    status nvarchar(50) NOT NULL CONSTRAINT DF_execution_log_status DEFAULT 'PENDING',
    executed_at datetimeoffset NOT NULL CONSTRAINT DF_execution_log_executed DEFAULT SYSDATETIMEOFFSET()
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='UQ_execution_log_idem' AND object_id=OBJECT_ID('fabric.execution_log'))
CREATE UNIQUE INDEX UQ_execution_log_idem ON fabric.execution_log(transaction_id, idempotency_key);
GO
IF OBJECT_ID(N'fabric.corridors', N'U') IS NULL
CREATE TABLE fabric.corridors (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    corridor_code nvarchar(50) NOT NULL,
    currency nvarchar(10) NOT NULL,
    status nvarchar(20) NOT NULL CONSTRAINT DF_corridors_status DEFAULT 'ACTIVE',
    is_protected bit NOT NULL CONSTRAINT DF_corridors_protected DEFAULT 0,
    max_transaction_amount numeric(20,4) NULL,
    updated_at datetimeoffset NOT NULL CONSTRAINT DF_corridors_updated DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.prohibited_corridors', N'U') IS NULL
CREATE TABLE fabric.prohibited_corridors (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    corridor_code nvarchar(50) NOT NULL,
    is_active bit NOT NULL CONSTRAINT DF_prohibited_corridors_active DEFAULT 1,
    created_at datetimeoffset NOT NULL CONSTRAINT DF_prohibited_corridors_created DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.sanctions_list', N'U') IS NULL
CREATE TABLE fabric.sanctions_list (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    counterparty_id nvarchar(200) NULL,
    bic_code nvarchar(11) NULL,
    country_code nvarchar(2) NULL,
    is_active bit NOT NULL CONSTRAINT DF_sanctions_active DEFAULT 1,
    created_at datetimeoffset NOT NULL CONSTRAINT DF_sanctions_created DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.aml_risk_scores', N'U') IS NULL
CREATE TABLE fabric.aml_risk_scores (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    counterparty_id nvarchar(200) NULL,
    kore_id nvarchar(100) NULL,
    risk_score numeric(10,4) NULL,
    assessed_at datetimeoffset NOT NULL CONSTRAINT DF_aml_assessed DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.watchlist_entries', N'U') IS NULL
CREATE TABLE fabric.watchlist_entries (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    counterparty_id nvarchar(200) NULL,
    counterparty_name nvarchar(500) NULL,
    is_active bit NOT NULL CONSTRAINT DF_watchlist_active DEFAULT 1,
    created_at datetimeoffset NOT NULL CONSTRAINT DF_watchlist_created DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.active_exposures', N'U') IS NULL
CREATE TABLE fabric.active_exposures (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    counterparty_id nvarchar(200) NOT NULL,
    currency nvarchar(10) NOT NULL,
    amount numeric(28,8) NOT NULL CONSTRAINT DF_active_exposures_amount DEFAULT 0,
    updated_at datetimeoffset NOT NULL CONSTRAINT DF_active_exposures_updated DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.counterparty_limits', N'U') IS NULL
CREATE TABLE fabric.counterparty_limits (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    counterparty_id nvarchar(200) NOT NULL,
    currency nvarchar(10) NOT NULL,
    max_exposure numeric(28,8) NULL,
    is_active bit NOT NULL CONSTRAINT DF_counterparty_limits_active DEFAULT 1
);
GO
IF OBJECT_ID(N'fabric.systemic_limits', N'U') IS NULL
CREATE TABLE fabric.systemic_limits (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    currency nvarchar(10) NOT NULL,
    max_systemic_exposure numeric(28,8) NULL,
    is_active bit NOT NULL CONSTRAINT DF_systemic_limits_active DEFAULT 1
);
GO
IF OBJECT_ID(N'fabric.risk_weighted_assets', N'U') IS NULL
CREATE TABLE fabric.risk_weighted_assets (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    currency nvarchar(10) NOT NULL,
    risk_weighted_amount numeric(28,8) NOT NULL CONSTRAINT DF_rwa_amount DEFAULT 0,
    updated_at datetimeoffset NOT NULL CONSTRAINT DF_rwa_updated DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.projected_outflows', N'U') IS NULL
CREATE TABLE fabric.projected_outflows (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    currency nvarchar(10) NOT NULL,
    amount numeric(28,8) NOT NULL CONSTRAINT DF_projected_outflows_amount DEFAULT 0,
    horizon_days int NOT NULL CONSTRAINT DF_projected_outflows_horizon DEFAULT 30
);
GO
IF OBJECT_ID(N'fabric.outstanding_obligations', N'U') IS NULL
CREATE TABLE fabric.outstanding_obligations (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    currency nvarchar(10) NOT NULL,
    amount numeric(28,8) NOT NULL CONSTRAINT DF_oo_amount DEFAULT 0
);
GO
IF OBJECT_ID(N'fabric.collateral_vaults', N'U') IS NULL
CREATE TABLE fabric.collateral_vaults (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    vault_id nvarchar(100) NOT NULL,
    currency nvarchar(10) NOT NULL,
    collateral_value numeric(28,8) NOT NULL CONSTRAINT DF_collateral_value DEFAULT 0,
    updated_at datetimeoffset NOT NULL CONSTRAINT DF_collateral_updated DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.settlement_methods', N'U') IS NULL
CREATE TABLE fabric.settlement_methods (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    method_code nvarchar(50) NOT NULL,
    base_risk_score numeric(10,4) NULL,
    is_active bit NOT NULL CONSTRAINT DF_settlement_methods_active DEFAULT 1
);
GO
IF OBJECT_ID(N'fabric.corridor_settlement_methods', N'U') IS NULL
CREATE TABLE fabric.corridor_settlement_methods (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    settlement_method nvarchar(50) NOT NULL,
    corridor_code nvarchar(50) NOT NULL,
    is_active bit NOT NULL CONSTRAINT DF_csm_active DEFAULT 1
);
GO
IF OBJECT_ID(N'fabric.audit_entries', N'U') IS NULL
CREATE TABLE fabric.audit_entries (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    transaction_id nvarchar(200) NULL,
    entry_type nvarchar(100) NULL,
    created_at datetimeoffset NOT NULL CONSTRAINT DF_audit_entries_created DEFAULT SYSDATETIMEOFFSET()
);
GO
IF OBJECT_ID(N'fabric.settlement_summary', N'U') IS NULL
CREATE TABLE fabric.settlement_summary (
    id bigint IDENTITY(1,1) PRIMARY KEY,
    settlement_id nvarchar(200) NULL,
    execution_id nvarchar(200) NULL,
    total_debits numeric(28,8) NOT NULL CONSTRAINT DF_ss_debits DEFAULT 0,
    total_credits numeric(28,8) NOT NULL CONSTRAINT DF_ss_credits DEFAULT 0,
    updated_at datetimeoffset NOT NULL CONSTRAINT DF_ss_updated DEFAULT SYSDATETIMEOFFSET()
);
GO
-- dc17 record: datetimeoffset -> datetime2 for ledger_finality.* columns.
-- EF entities map DateTime (datetime2); the dc14 table create used datetimeoffset
-- (timestamptz translation) causing InvalidCastException on read. 55 columns altered.
-- See dc17-governance-tables.sql for the fabric.* governance table creates.

-- dc17 compatibility synonyms: governance providers intentionally use
-- unqualified dbo-facing names while fabric.* remains the authoritative store.
IF OBJECT_ID(N'fabric.liquidity_pools', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.liquidity_pools', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='liquidity_pools' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[liquidity_pools] FOR fabric.[liquidity_pools]');
IF OBJECT_ID(N'fabric.reserve_pools', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.reserve_pools', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='reserve_pools' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[reserve_pools] FOR fabric.[reserve_pools]');
IF OBJECT_ID(N'fabric.vault_reserve_backing', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.vault_reserve_backing', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='vault_reserve_backing' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[vault_reserve_backing] FOR fabric.[vault_reserve_backing]');
IF OBJECT_ID(N'fabric.treasury_policy_limits', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.treasury_policy_limits', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='treasury_policy_limits' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[treasury_policy_limits] FOR fabric.[treasury_policy_limits]');
IF OBJECT_ID(N'fabric.strategic_capital_allocations', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.strategic_capital_allocations', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='strategic_capital_allocations' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[strategic_capital_allocations] FOR fabric.[strategic_capital_allocations]');
IF OBJECT_ID(N'fabric.settlement_attempts', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.settlement_attempts', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='settlement_attempts' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[settlement_attempts] FOR fabric.[settlement_attempts]');
IF OBJECT_ID(N'fabric.execution_log', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.execution_log', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='execution_log' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[execution_log] FOR fabric.[execution_log]');
IF OBJECT_ID(N'fabric.corridors', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.corridors', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='corridors' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[corridors] FOR fabric.[corridors]');
IF OBJECT_ID(N'fabric.prohibited_corridors', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.prohibited_corridors', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='prohibited_corridors' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[prohibited_corridors] FOR fabric.[prohibited_corridors]');
IF OBJECT_ID(N'fabric.sanctions_list', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.sanctions_list', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sanctions_list' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[sanctions_list] FOR fabric.[sanctions_list]');
IF OBJECT_ID(N'fabric.aml_risk_scores', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.aml_risk_scores', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='aml_risk_scores' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[aml_risk_scores] FOR fabric.[aml_risk_scores]');
IF OBJECT_ID(N'fabric.watchlist_entries', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.watchlist_entries', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='watchlist_entries' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[watchlist_entries] FOR fabric.[watchlist_entries]');
IF OBJECT_ID(N'fabric.active_exposures', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.active_exposures', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='active_exposures' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[active_exposures] FOR fabric.[active_exposures]');
IF OBJECT_ID(N'fabric.counterparty_limits', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.counterparty_limits', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='counterparty_limits' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[counterparty_limits] FOR fabric.[counterparty_limits]');
IF OBJECT_ID(N'fabric.systemic_limits', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.systemic_limits', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='systemic_limits' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[systemic_limits] FOR fabric.[systemic_limits]');
IF OBJECT_ID(N'fabric.risk_weighted_assets', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.risk_weighted_assets', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='risk_weighted_assets' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[risk_weighted_assets] FOR fabric.[risk_weighted_assets]');
IF OBJECT_ID(N'fabric.projected_outflows', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.projected_outflows', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='projected_outflows' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[projected_outflows] FOR fabric.[projected_outflows]');
IF OBJECT_ID(N'fabric.outstanding_obligations', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.outstanding_obligations', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='outstanding_obligations' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[outstanding_obligations] FOR fabric.[outstanding_obligations]');
IF OBJECT_ID(N'fabric.collateral_vaults', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.collateral_vaults', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='collateral_vaults' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[collateral_vaults] FOR fabric.[collateral_vaults]');
IF OBJECT_ID(N'fabric.settlement_methods', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.settlement_methods', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='settlement_methods' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[settlement_methods] FOR fabric.[settlement_methods]');
IF OBJECT_ID(N'fabric.corridor_settlement_methods', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.corridor_settlement_methods', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='corridor_settlement_methods' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[corridor_settlement_methods] FOR fabric.[corridor_settlement_methods]');
IF OBJECT_ID(N'fabric.audit_entries', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.audit_entries', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_entries' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[audit_entries] FOR fabric.[audit_entries]');
IF OBJECT_ID(N'fabric.settlement_summary', N'U') IS NOT NULL AND OBJECT_ID(N'dbo.settlement_summary', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='settlement_summary' AND schema_id=SCHEMA_ID('dbo'))
    EXEC(N'CREATE SYNONYM dbo.[settlement_summary] FOR fabric.[settlement_summary]');
GO
