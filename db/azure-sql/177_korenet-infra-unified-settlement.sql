-- 177_korenet-infra-unified-settlement.sql
-- pg2sql wave 2 (package p12-korenet-infrastructure-unified-settlement).
--
-- Durable stores for the unified settlement engine wiring
-- (unified_settlement/korenet_wiring.py), ported from PostgreSQL
-- (public.unified_settlement_ledger / public.unified_settlement_state /
-- public.coreledger_bank_dispatches, JSONB payloads) to Azure SQL:
--   * dbo.unified_settlement_ledger  - SqlKoreLedger entries (append-only)
--   * dbo.unified_settlement_state   - SqlSettlementStore engine snapshots
--   * dbo.coreledger_bank_dispatches - CoreLedgerBankConnector dispatch log
--
-- JSONB -> NVARCHAR(MAX) + ISJSON check; TIMESTAMPTZ -> DATETIMEOFFSET(7).
-- Idempotent. Mirrors the DDL korenet_wiring.py applies at connect when the
-- tables are missing. NOT applied by the porting worker - apply through the
-- governed migration path.

IF OBJECT_ID(N'dbo.unified_settlement_ledger', N'U') IS NULL
CREATE TABLE dbo.unified_settlement_ledger (
    entry_id NVARCHAR(450) NOT NULL
        CONSTRAINT PK_unified_settlement_ledger PRIMARY KEY,
    payment_id NVARCHAR(450) NULL,
    payload NVARCHAR(MAX) NULL
        CONSTRAINT CK_unified_settlement_ledger_payload_json
        CHECK (payload IS NULL OR ISJSON(payload) = 1),
    created_at DATETIMEOFFSET(7) NOT NULL
        CONSTRAINT DF_unified_settlement_ledger_created_at
        DEFAULT SYSDATETIMEOFFSET()
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = N'IX_unified_settlement_ledger_payment_id'
                 AND object_id = OBJECT_ID(N'dbo.unified_settlement_ledger'))
CREATE INDEX IX_unified_settlement_ledger_payment_id
    ON dbo.unified_settlement_ledger (payment_id, created_at DESC);
GO

IF OBJECT_ID(N'dbo.unified_settlement_state', N'U') IS NULL
CREATE TABLE dbo.unified_settlement_state (
    payment_id NVARCHAR(450) NOT NULL
        CONSTRAINT PK_unified_settlement_state PRIMARY KEY,
    payload NVARCHAR(MAX) NOT NULL
        CONSTRAINT CK_unified_settlement_state_payload_json
        CHECK (ISJSON(payload) = 1),
    updated_at DATETIMEOFFSET(7) NOT NULL
        CONSTRAINT DF_unified_settlement_state_updated_at
        DEFAULT SYSDATETIMEOFFSET()
);
GO

IF OBJECT_ID(N'dbo.coreledger_bank_dispatches', N'U') IS NULL
CREATE TABLE dbo.coreledger_bank_dispatches (
    dispatch_id NVARCHAR(64) NOT NULL
        CONSTRAINT PK_coreledger_bank_dispatches PRIMARY KEY,
    payment_id NVARCHAR(450) NOT NULL,
    uetr NVARCHAR(128) NULL,
    gateway NVARCHAR(256) NULL,
    status NVARCHAR(64) NOT NULL,
    payload NVARCHAR(MAX) NULL
        CONSTRAINT CK_coreledger_bank_dispatches_payload_json
        CHECK (payload IS NULL OR ISJSON(payload) = 1),
    created_at DATETIMEOFFSET(7) NOT NULL
        CONSTRAINT DF_coreledger_bank_dispatches_created_at
        DEFAULT SYSDATETIMEOFFSET(),
    updated_at DATETIMEOFFSET(7) NOT NULL
        CONSTRAINT DF_coreledger_bank_dispatches_updated_at
        DEFAULT SYSDATETIMEOFFSET()
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = N'coreledger_bank_dispatches_pid'
                 AND object_id = OBJECT_ID(N'dbo.coreledger_bank_dispatches'))
CREATE INDEX coreledger_bank_dispatches_pid
    ON dbo.coreledger_bank_dispatches (payment_id);
GO
