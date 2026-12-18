-- 020_supplementary.sql
-- Tables created post-consolidation for active code paths whose PostgreSQL
-- source tables were empty/dormant at migration time (0 rows => skipped by
-- the consolidated spec). Definitions were taken from the PostgreSQL source
-- DDL and translated to T-SQL. Idempotent: safe to re-apply.
-- Applied to KoreNetProd; this file is the canonical record.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='koreid_control') EXEC('CREATE SCHEMA [koreid_control]');
GO

-- ---------------------------------------------------------------------------
-- koreid_control.forced_settlement_attempts
-- Source: korenet_fabric.koreid_control.forced_settlement_attempts (0 rows)
-- Used by KoreIdBankSettlement.Module ForcedSettlementAttemptStore.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'koreid_control.forced_settlement_attempts', 'U') IS NULL
CREATE TABLE [koreid_control].[forced_settlement_attempts] (
    [attempt_id]              uniqueidentifier NOT NULL DEFAULT (newid()),
    [correlation_id]          nvarchar(64)     NOT NULL,
    [idempotency_key]         nvarchar(128)    NOT NULL,
    [kore_id]                 nvarchar(128)    NOT NULL,
    [requested_by]            nvarchar(256)    NOT NULL,
    [bank_name]               nvarchar(256)    NOT NULL,
    [bank_request_reference]  nvarchar(256)    NOT NULL,
    [settlement_rail]         nvarchar(128)    NOT NULL,
    [operator_notes]          nvarchar(max)    NOT NULL,
    [sovereign_override]      bit              NOT NULL,
    [status]                  nvarchar(32)     NOT NULL,
    [requested_at_utc]        datetimeoffset   NOT NULL,
    [created_at_utc]          datetimeoffset   NOT NULL,
    [completed_at_utc]        datetimeoffset   NULL,
    [result_json]             nvarchar(max)    NULL,
    CONSTRAINT [PK_forced_settlement_attempts] PRIMARY KEY ([attempt_id])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_forced_settlement_attempts_idempotency' AND object_id = OBJECT_ID(N'koreid_control.forced_settlement_attempts'))
CREATE NONCLUSTERED INDEX [ix_forced_settlement_attempts_idempotency]
    ON [koreid_control].[forced_settlement_attempts] ([idempotency_key]);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_forced_settlement_attempts_kore_id_created' AND object_id = OBJECT_ID(N'koreid_control.forced_settlement_attempts'))
CREATE NONCLUSTERED INDEX [ix_forced_settlement_attempts_kore_id_created]
    ON [koreid_control].[forced_settlement_attempts] ([kore_id], [created_at_utc]);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'forced_settlement_attempts_correlation_id_key' AND object_id = OBJECT_ID(N'koreid_control.forced_settlement_attempts'))
CREATE UNIQUE NONCLUSTERED INDEX [forced_settlement_attempts_correlation_id_key]
    ON [koreid_control].[forced_settlement_attempts] ([correlation_id]);
GO

-- ---------------------------------------------------------------------------
-- fabric.card_transactions
-- Source: korenet_fabric.public.card_transactions (0 rows at migration)
-- Used by KoreNet.API EntitiesController (card_transaction entity).
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'fabric.card_transactions', 'U') IS NULL
CREATE TABLE [fabric].[card_transactions] (
    [id]                        nvarchar(34)  NOT NULL,
    [card_id]                   nvarchar(100) NOT NULL,
    [vault_id]                  nvarchar(100) NULL,
    [transaction_type]          nvarchar(50)  NOT NULL,
    [amount]                    float         NOT NULL,
    [currency]                  nvarchar(10)  NOT NULL,
    [settlement_type]           nvarchar(10)  NULL,
    [settlement_id]             nvarchar(100) NULL,
    [settlement_status]         nvarchar(50)  NULL,
    [blockchain_anchor_hash]    nvarchar(100) NULL,
    [reference]                 nvarchar(200) NULL,
    [merchant_name]             nvarchar(255) NULL,
    [merchant_category]         nvarchar(100) NULL,
    [transaction_status]        nvarchar(50)  NULL,
    [aml_check_passed]          bit           NULL,
    [sanctions_check_passed]    bit           NULL,
    [kyc_verification_passed]   bit           NULL,
    [created_at]                datetime2     NOT NULL DEFAULT (sysutcdatetime()),
    [settled_at]                datetime2     NULL,
    [audit_trail]               nvarchar(max) NULL,
    CONSTRAINT [PK_card_transactions] PRIMARY KEY ([id])
);
GO

-- ---------------------------------------------------------------------------
-- fabric.korenet_fabric_Transactions
-- Source: korenet_fabric.public."Transactions" (case-sensitive; collides with
-- public.transactions under SQL Server case-insensitive collation, so it
-- carries the provenance-suffixed name per the vaults convention).
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'fabric.korenet_fabric_Transactions', 'U') IS NULL
CREATE TABLE [fabric].[korenet_fabric_Transactions] (
    [id]          uniqueidentifier NOT NULL,
    [txid]        nvarchar(255)    NOT NULL,
    [fromAccount] nvarchar(255)    NOT NULL,
    [toAddress]   nvarchar(255)    NOT NULL,
    [amount]      decimal(38,10)   NOT NULL,
    [mode]        nvarchar(50)     NOT NULL,
    [priority]    nvarchar(50)     NULL DEFAULT ('medium'),
    [status]      nvarchar(50)     NULL DEFAULT ('pending'),
    [createdAt]   datetimeoffset   NULL,
    [updatedAt]   datetimeoffset   NULL,
    CONSTRAINT [PK_korenet_fabric_Transactions] PRIMARY KEY ([id])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_korenet_fabric_Transactions_txid' AND object_id = OBJECT_ID(N'fabric.korenet_fabric_Transactions'))
CREATE UNIQUE NONCLUSTERED INDEX [UX_korenet_fabric_Transactions_txid]
    ON [fabric].[korenet_fabric_Transactions] ([txid]);
GO

-- ---------------------------------------------------------------------------
-- fabric.nostro_audit_logs
-- Source: korenet_fabric.public.nostro_audit_logs (0 rows at migration)
-- Used by KoreNet.API EntitiesController (nostro_audit_log entity).
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'fabric.nostro_audit_logs', 'U') IS NULL
CREATE TABLE [fabric].[nostro_audit_logs] (
    [id]         int IDENTITY(1,1) NOT NULL,
    [txn_id]     nvarchar(100)     NOT NULL,
    [action]     nvarchar(100)     NOT NULL,
    [actor]      nvarchar(100)     NOT NULL,
    [created_at] datetime2         NOT NULL DEFAULT (sysutcdatetime()),
    [payload]    nvarchar(max)     NULL,
    [region]     nvarchar(10)      NOT NULL,
    CONSTRAINT [PK_nostro_audit_logs] PRIMARY KEY ([id])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_nostro_audit_logs_txn_id' AND object_id = OBJECT_ID(N'fabric.nostro_audit_logs'))
CREATE NONCLUSTERED INDEX [idx_nostro_audit_logs_txn_id]
    ON [fabric].[nostro_audit_logs] ([txn_id]);
GO

-- ---------------------------------------------------------------------------
-- fabric.settlement_positions
-- Source: korenet_fabric.public."SettlementPositions" / settlement_positions
-- (0 rows at migration). Used by KoreNet.API EntitiesController
-- (settlement_position entity).
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'fabric.settlement_positions', 'U') IS NULL
CREATE TABLE [fabric].[settlement_positions] (
    [Id]              uniqueidentifier NOT NULL,
    [SettlementId]    uniqueidentifier NOT NULL,
    [MemberId]        uniqueidentifier NOT NULL,
    [MemberCode]      nvarchar(max)    NOT NULL,
    [GrossPayable]    decimal(38,10)   NOT NULL,
    [GrossReceivable] decimal(38,10)   NOT NULL,
    [NetPosition]     decimal(38,10)   NOT NULL,
    [Currency]        nvarchar(max)    NOT NULL,
    [IsSettled]       bit              NOT NULL,
    [SettledAtUtc]    datetimeoffset   NULL,
    [PositionHash]    nvarchar(max)    NOT NULL,
    CONSTRAINT [PK_settlement_positions] PRIMARY KEY ([Id])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_positions_SettlementId' AND object_id = OBJECT_ID(N'fabric.settlement_positions'))
CREATE NONCLUSTERED INDEX [IX_settlement_positions_SettlementId]
    ON [fabric].[settlement_positions] ([SettlementId]);
GO

-- ---------------------------------------------------------------------------
-- payments_sa.idempotency_keys uniqueness enforcement
-- The PostgreSQL source enforced ON CONFLICT (message_id, consumer_name) via a
-- unique constraint that the consolidated spec did not carry over. Required
-- for PostgresKrptNonceStore replay protection and idempotency semantics.
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_idempotency_keys_message_consumer' AND object_id = OBJECT_ID(N'payments_sa.idempotency_keys'))
CREATE UNIQUE NONCLUSTERED INDEX [UX_idempotency_keys_message_consumer]
    ON [payments_sa].[idempotency_keys] ([message_id], [consumer_name]);
GO
