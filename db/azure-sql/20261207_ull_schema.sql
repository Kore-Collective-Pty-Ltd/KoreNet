-- 20261207_ull_schema.sql - ULL (Universal Liquidity Ledger) schema authority
-- for KoreNetProd, schema fabric.
--
-- Origin: faithful SQL Server port of the PostgreSQL-era deploy_ull_schema.sql
-- (v7.7.7, 2025-10-02). That file was never committed to git - it existed only
-- as an uncommitted local artifact that leaked into locally-built migration
-- images - and was PostgreSQL DDL (uuid-ossp/JSONB/TIMESTAMPTZ) that could never
-- execute on SQL Server. The migration runner no longer executes it (#8995).
--
-- Type mapping: UUID -> UNIQUEIDENTIFIER/NEWID(), TIMESTAMPTZ/NOW() ->
-- DATETIMEOFFSET/SYSDATETIMEOFFSET(), JSONB -> NVARCHAR(MAX) with ISJSON guards,
-- [timestamp] bracketed (reserved keyword in T-SQL).
--
-- Placement: schema fabric, alongside the existing ULL platform objects
-- (fabric.ULLSnapshots, fabric.UllBroadcasts, fabric.ULLComplianceBroadcasts).
--
-- Status: ALREADY APPLIED to KoreNetProd on 2026-12-07 - all five tables live
-- with indexes/constraints, creation and re-run both verified zero-error, so the
-- script is idempotent and safe to re-apply. This file is the durable authority
-- for environment rehydration and KoreNetStage. Apply with apply_sql.py.

IF OBJECT_ID(N'fabric.ull_ledger_entries', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.ull_ledger_entries (
        entry_id      UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_ull_ledger_entries PRIMARY KEY DEFAULT NEWID(),
        kore_id       NVARCHAR(34)  NOT NULL,
        account_id    UNIQUEIDENTIFIER NOT NULL,
        asset_type    NVARCHAR(20)  NULL,
        currency      NVARCHAR(3)   NULL,
        amount        DECIMAL(28,8) NOT NULL,
        balance_after DECIMAL(28,8) NOT NULL,
        entry_type    NVARCHAR(20)  NOT NULL,
        [timestamp]   DATETIMEOFFSET NULL CONSTRAINT DF_ull_ledger_entries_ts DEFAULT SYSDATETIMEOFFSET(),
        metadata      NVARCHAR(MAX) NULL,
        created_at    DATETIMEOFFSET NULL CONSTRAINT DF_ull_ledger_entries_ca DEFAULT SYSDATETIMEOFFSET(),
        CONSTRAINT chk_ull_entry_type CHECK (entry_type IN ('credit','debit','transfer','fee','settlement')),
        CONSTRAINT chk_ull_ledger_metadata_json CHECK (metadata IS NULL OR ISJSON(metadata) = 1)
    );
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_ledger_kore_id' AND object_id = OBJECT_ID(N'fabric.ull_ledger_entries'))
    CREATE INDEX idx_ull_ledger_kore_id ON fabric.ull_ledger_entries(kore_id);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_ledger_account_id' AND object_id = OBJECT_ID(N'fabric.ull_ledger_entries'))
    CREATE INDEX idx_ull_ledger_account_id ON fabric.ull_ledger_entries(account_id);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_ledger_timestamp' AND object_id = OBJECT_ID(N'fabric.ull_ledger_entries'))
    CREATE INDEX idx_ull_ledger_timestamp ON fabric.ull_ledger_entries([timestamp] DESC);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_ledger_currency' AND object_id = OBJECT_ID(N'fabric.ull_ledger_entries'))
    CREATE INDEX idx_ull_ledger_currency ON fabric.ull_ledger_entries(currency);
GO

IF OBJECT_ID(N'fabric.ull_liquidity_pools', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.ull_liquidity_pools (
        pool_id              UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_ull_liquidity_pools PRIMARY KEY DEFAULT NEWID(),
        pool_name            NVARCHAR(100) NOT NULL CONSTRAINT UQ_ull_pool_name UNIQUE,
        asset_class          NVARCHAR(20)  NOT NULL,
        region               NVARCHAR(20)  NULL,
        total_liquidity      DECIMAL(28,8) NULL CONSTRAINT DF_ull_pool_total DEFAULT 0,
        available_liquidity  DECIMAL(28,8) NULL CONSTRAINT DF_ull_pool_avail DEFAULT 0,
        reserved_liquidity   DECIMAL(28,8) NULL CONSTRAINT DF_ull_pool_resv  DEFAULT 0,
        utilization_rate     DECIMAL(5,2)  NULL CONSTRAINT DF_ull_pool_util  DEFAULT 0,
        yield_rate           DECIMAL(8,4)  NULL CONSTRAINT DF_ull_pool_yield DEFAULT 0,
        risk_score           DECIMAL(5,2)  NULL CONSTRAINT DF_ull_pool_risk  DEFAULT 0,
        status               NVARCHAR(20)  NULL CONSTRAINT DF_ull_pool_status DEFAULT 'active',
        created_at           DATETIMEOFFSET NULL CONSTRAINT DF_ull_pool_ca DEFAULT SYSDATETIMEOFFSET(),
        updated_at           DATETIMEOFFSET NULL CONSTRAINT DF_ull_pool_ua DEFAULT SYSDATETIMEOFFSET(),
        CONSTRAINT chk_ull_pool_status CHECK (status IN ('active','suspended','closed'))
    );
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_pools_region' AND object_id = OBJECT_ID(N'fabric.ull_liquidity_pools'))
    CREATE INDEX idx_ull_pools_region ON fabric.ull_liquidity_pools(region);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_pools_asset_class' AND object_id = OBJECT_ID(N'fabric.ull_liquidity_pools'))
    CREATE INDEX idx_ull_pools_asset_class ON fabric.ull_liquidity_pools(asset_class);
GO

IF OBJECT_ID(N'fabric.ull_smart_card_accounts', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.ull_smart_card_accounts (
        card_id      UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_ull_smart_card_accounts PRIMARY KEY DEFAULT NEWID(),
        pan_token    NVARCHAR(255) NOT NULL CONSTRAINT UQ_ull_pan_token UNIQUE,
        pool_id      UNIQUEIDENTIFIER NULL CONSTRAINT FK_ull_cards_pool REFERENCES fabric.ull_liquidity_pools(pool_id),
        account_id   UNIQUEIDENTIFIER NOT NULL,
        balance      DECIMAL(18,2) NULL CONSTRAINT DF_ull_card_balance DEFAULT 0,
        currency     NVARCHAR(3)   NOT NULL,
        card_type    NVARCHAR(20)  NOT NULL,
        card_network NVARCHAR(20)  NULL,
        bin_number   NVARCHAR(8)   NULL,
        status       NVARCHAR(20)  NULL CONSTRAINT DF_ull_card_status DEFAULT 'active',
        issued_at    DATETIMEOFFSET NULL CONSTRAINT DF_ull_card_issued DEFAULT SYSDATETIMEOFFSET(),
        expires_at   DATETIMEOFFSET NULL,
        metadata     NVARCHAR(MAX) NULL,
        CONSTRAINT chk_ull_card_type CHECK (card_type IN ('virtual_prepaid','virtual_credit','physical_secure_card','corporate_card','merchant_settlement_card')),
        CONSTRAINT chk_ull_card_status CHECK (status IN ('active','suspended','expired','cancelled')),
        CONSTRAINT chk_ull_card_metadata_json CHECK (metadata IS NULL OR ISJSON(metadata) = 1)
    );
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_cards_pan_token' AND object_id = OBJECT_ID(N'fabric.ull_smart_card_accounts'))
    CREATE INDEX idx_ull_cards_pan_token ON fabric.ull_smart_card_accounts(pan_token);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_cards_pool_id' AND object_id = OBJECT_ID(N'fabric.ull_smart_card_accounts'))
    CREATE INDEX idx_ull_cards_pool_id ON fabric.ull_smart_card_accounts(pool_id);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_cards_account_id' AND object_id = OBJECT_ID(N'fabric.ull_smart_card_accounts'))
    CREATE INDEX idx_ull_cards_account_id ON fabric.ull_smart_card_accounts(account_id);
GO

IF OBJECT_ID(N'fabric.ull_fx_positions', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.ull_fx_positions (
        position_id       UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_ull_fx_positions PRIMARY KEY DEFAULT NEWID(),
        account_id        UNIQUEIDENTIFIER NOT NULL,
        base_currency     NVARCHAR(3)   NOT NULL,
        quote_currency    NVARCHAR(3)   NOT NULL,
        position_size     DECIMAL(28,8) NOT NULL,
        entry_rate        DECIMAL(18,8) NOT NULL,
        current_rate      DECIMAL(18,8) NULL,
        unrealized_pnl    DECIMAL(28,8) NULL CONSTRAINT DF_ull_fx_upnl DEFAULT 0,
        realized_pnl      DECIMAL(28,8) NULL CONSTRAINT DF_ull_fx_rpnl DEFAULT 0,
        hedge_contract_id UNIQUEIDENTIFIER NULL,
        position_type     NVARCHAR(20)  NOT NULL,
        opened_at         DATETIMEOFFSET NULL CONSTRAINT DF_ull_fx_opened DEFAULT SYSDATETIMEOFFSET(),
        closed_at         DATETIMEOFFSET NULL,
        status            NVARCHAR(20)  NULL CONSTRAINT DF_ull_fx_status DEFAULT 'open',
        CONSTRAINT chk_ull_position_type CHECK (position_type IN ('long','short','hedged')),
        CONSTRAINT chk_ull_position_status CHECK (status IN ('open','closed','expired'))
    );
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_fx_account_id' AND object_id = OBJECT_ID(N'fabric.ull_fx_positions'))
    CREATE INDEX idx_ull_fx_account_id ON fabric.ull_fx_positions(account_id);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_fx_currency_pair' AND object_id = OBJECT_ID(N'fabric.ull_fx_positions'))
    CREATE INDEX idx_ull_fx_currency_pair ON fabric.ull_fx_positions(base_currency, quote_currency);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_fx_status' AND object_id = OBJECT_ID(N'fabric.ull_fx_positions'))
    CREATE INDEX idx_ull_fx_status ON fabric.ull_fx_positions(status);
GO

IF OBJECT_ID(N'fabric.ull_yield_analytics', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.ull_yield_analytics (
        analytics_id         UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_ull_yield_analytics PRIMARY KEY DEFAULT NEWID(),
        pool_id              UNIQUEIDENTIFIER NULL CONSTRAINT FK_ull_analytics_pool REFERENCES fabric.ull_liquidity_pools(pool_id),
        period_start         DATETIMEOFFSET NOT NULL,
        period_end           DATETIMEOFFSET NOT NULL,
        transaction_count    INT           NULL CONSTRAINT DF_ull_ya_txcount DEFAULT 0,
        transaction_volume   DECIMAL(28,8) NULL CONSTRAINT DF_ull_ya_txvol DEFAULT 0,
        avg_transaction_size DECIMAL(28,8) NULL CONSTRAINT DF_ull_ya_avgtx DEFAULT 0,
        velocity_score       DECIMAL(8,4)  NULL CONSTRAINT DF_ull_ya_vel DEFAULT 0,
        yield_generated      DECIMAL(28,8) NULL CONSTRAINT DF_ull_ya_yieldgen DEFAULT 0,
        yield_rate           DECIMAL(8,4)  NULL CONSTRAINT DF_ull_ya_yieldrate DEFAULT 0,
        utilization_rate     DECIMAL(5,2)  NULL CONSTRAINT DF_ull_ya_util DEFAULT 0,
        efficiency_score     DECIMAL(5,2)  NULL CONSTRAINT DF_ull_ya_eff DEFAULT 0,
        created_at           DATETIMEOFFSET NULL CONSTRAINT DF_ull_ya_ca DEFAULT SYSDATETIMEOFFSET()
    );
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_analytics_pool_id' AND object_id = OBJECT_ID(N'fabric.ull_yield_analytics'))
    CREATE INDEX idx_ull_analytics_pool_id ON fabric.ull_yield_analytics(pool_id);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ull_analytics_period' AND object_id = OBJECT_ID(N'fabric.ull_yield_analytics'))
    CREATE INDEX idx_ull_analytics_period ON fabric.ull_yield_analytics(period_start, period_end);
GO
