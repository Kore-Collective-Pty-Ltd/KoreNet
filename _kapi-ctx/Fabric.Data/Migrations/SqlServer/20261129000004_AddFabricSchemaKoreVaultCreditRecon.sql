-- Migration: AddFabricSchemaKoreVaultCreditRecon
-- Created: 2026-11-29
-- Description: KoreVault Credit Reconciliation consolidated schema (korevault.*) -
--   generated from the EF Core SQL Server model (dotnet ef dbcontext script)
--   so column types, nullability, precision, defaults, keys and indexes match the
--   runtime mapping exactly (CreditRecon* entities, FabricDbContext.CreditReconciliation.cs / CreditReconConfigurations.cs.)
--   Every statement is additive and idempotent: IF OBJECT_ID / IF NOT EXISTS
--   guards make re-application a no-op, and pre-existing tables left behind by the
--   module-private migrations are never touched. Splitter-safe for
--   Scripts/_apply_module_ddl_sqlserver.py: no interior line ends with a semicolon.

IF SCHEMA_ID(N'korevault') IS NULL
EXEC(N'CREATE SCHEMA [korevault]');


IF OBJECT_ID(N'korevault.blockchain_transactions', N'U') IS NULL
CREATE TABLE [korevault].[blockchain_transactions] (
    [id] uniqueidentifier NOT NULL,
    [tx_hash] nvarchar(450) NOT NULL,
    [currency] nvarchar(450) NOT NULL,
    [from_address] nvarchar(max) NOT NULL,
    [to_address] nvarchar(450) NOT NULL,
    [amount] decimal(28,8) NOT NULL,
    [confirmations] int NOT NULL,
    [is_credited] bit NOT NULL,
    [detected_at] datetime2 NOT NULL,
    [credited_at] datetime2 NULL,
    [vault_id] nvarchar(450) NULL,
    [user_id] nvarchar(max) NULL,
    [status] nvarchar(450) NOT NULL,
    [error_message] nvarchar(max) NULL,
    [block_number] bigint NOT NULL,
    [block_timestamp] datetime2 NOT NULL,
    [contract_address] nvarchar(max) NULL,
    [retry_count] int NOT NULL,
    [last_retry_at] datetime2 NULL,
    CONSTRAINT [PK_blockchain_transactions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'korevault.credit_audit', N'U') IS NULL
CREATE TABLE [korevault].[credit_audit] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [action] nvarchar(450) NOT NULL,
    [status] nvarchar(450) NOT NULL,
    [details] nvarchar(max) NULL,
    [timestamp] datetime2 NOT NULL,
    [user_id] nvarchar(max) NULL,
    [vault_id] nvarchar(max) NULL,
    [amount] decimal(28,8) NULL,
    [currency] nvarchar(max) NULL,
    [error_message] nvarchar(max) NULL,
    [processing_time_ms] int NOT NULL,
    [notification_channel] nvarchar(max) NULL,
    [notification_sent] bit NOT NULL,
    CONSTRAINT [PK_credit_audit] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'korevault.reconciliation_reports', N'U') IS NULL
CREATE TABLE [korevault].[reconciliation_reports] (
    [id] uniqueidentifier NOT NULL,
    [report_date] datetime2 NOT NULL,
    [report_type] nvarchar(450) NOT NULL,
    [total_transactions_scanned] int NOT NULL,
    [uncredited_transactions_found] int NOT NULL,
    [successful_credits] int NOT NULL,
    [failed_credits] int NOT NULL,
    [total_amount_processed] decimal(28,8) NOT NULL,
    [report_data] nvarchar(max) NULL,
    [sent_to_email] bit NOT NULL,
    [sent_to_dashboard] bit NOT NULL,
    [sent_at] datetime2 NULL,
    [status] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_reconciliation_reports] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'korevault.vault_balances', N'U') IS NULL
CREATE TABLE [korevault].[vault_balances] (
    [id] uniqueidentifier NOT NULL,
    [vault_id] nvarchar(450) NOT NULL,
    [currency] nvarchar(450) NOT NULL,
    [balance] decimal(28,8) NOT NULL,
    [pending_credits] decimal(28,8) NOT NULL,
    [pending_debits] decimal(28,8) NOT NULL,
    [last_updated] datetime2 NOT NULL,
    [is_locked] bit NOT NULL,
    [lock_reason] nvarchar(max) NULL,
    [version] int NOT NULL,
    CONSTRAINT [PK_vault_balances] PRIMARY KEY ([id])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_blockchain_transactions_currency_is_credited' AND object_id = OBJECT_ID(N'korevault.blockchain_transactions'))
CREATE INDEX [IX_blockchain_transactions_currency_is_credited] ON [korevault].[blockchain_transactions] ([currency], [is_credited]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_blockchain_transactions_status' AND object_id = OBJECT_ID(N'korevault.blockchain_transactions'))
CREATE INDEX [IX_blockchain_transactions_status] ON [korevault].[blockchain_transactions] ([status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_blockchain_transactions_to_address' AND object_id = OBJECT_ID(N'korevault.blockchain_transactions'))
CREATE INDEX [IX_blockchain_transactions_to_address] ON [korevault].[blockchain_transactions] ([to_address]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_blockchain_transactions_tx_hash' AND object_id = OBJECT_ID(N'korevault.blockchain_transactions'))
CREATE UNIQUE INDEX [IX_blockchain_transactions_tx_hash] ON [korevault].[blockchain_transactions] ([tx_hash]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_blockchain_transactions_vault_id' AND object_id = OBJECT_ID(N'korevault.blockchain_transactions'))
CREATE INDEX [IX_blockchain_transactions_vault_id] ON [korevault].[blockchain_transactions] ([vault_id]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credit_audit_status_action' AND object_id = OBJECT_ID(N'korevault.credit_audit'))
CREATE INDEX [IX_credit_audit_status_action] ON [korevault].[credit_audit] ([status], [action]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credit_audit_timestamp' AND object_id = OBJECT_ID(N'korevault.credit_audit'))
CREATE INDEX [IX_credit_audit_timestamp] ON [korevault].[credit_audit] ([timestamp]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credit_audit_transaction_id' AND object_id = OBJECT_ID(N'korevault.credit_audit'))
CREATE INDEX [IX_credit_audit_transaction_id] ON [korevault].[credit_audit] ([transaction_id]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_reports_report_date' AND object_id = OBJECT_ID(N'korevault.reconciliation_reports'))
CREATE INDEX [IX_reconciliation_reports_report_date] ON [korevault].[reconciliation_reports] ([report_date]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_reports_report_type' AND object_id = OBJECT_ID(N'korevault.reconciliation_reports'))
CREATE INDEX [IX_reconciliation_reports_report_type] ON [korevault].[reconciliation_reports] ([report_type]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_balances_vault_id_currency' AND object_id = OBJECT_ID(N'korevault.vault_balances'))
CREATE UNIQUE INDEX [IX_vault_balances_vault_id_currency] ON [korevault].[vault_balances] ([vault_id], [currency]);
