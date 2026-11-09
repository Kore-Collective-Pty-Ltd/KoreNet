-- remaining-dbs schema surface generated 2026-10-09T13:05:09.319312+00:00
-- public -> db-derived schema; named schemas verbatim; all business tables incl. empty

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='accounts') EXEC('CREATE SCHEMA [accounts]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='accounts_orchestrator') EXEC('CREATE SCHEMA [accounts_orchestrator]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='api') EXEC('CREATE SCHEMA [api]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='approvals') EXEC('CREATE SCHEMA [approvals]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='bankserv') EXEC('CREATE SCHEMA [bankserv]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='card_orchestrator') EXEC('CREATE SCHEMA [card_orchestrator]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='cards') EXEC('CREATE SCHEMA [cards]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='cases') EXEC('CREATE SCHEMA [cases]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='channel') EXEC('CREATE SCHEMA [channel]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='clearing') EXEC('CREATE SCHEMA [clearing]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='compliance') EXEC('CREATE SCHEMA [compliance]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='credit_recon') EXEC('CREATE SCHEMA [credit_recon]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='credit_reconciliation') EXEC('CREATE SCHEMA [credit_reconciliation]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='eternal_dragon') EXEC('CREATE SCHEMA [eternal_dragon]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='finality') EXEC('CREATE SCHEMA [finality]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='fx') EXEC('CREATE SCHEMA [fx]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='glcontrol') EXEC('CREATE SCHEMA [glcontrol]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='ledger') EXEC('CREATE SCHEMA [ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='ledger_finality') EXEC('CREATE SCHEMA [ledger_finality]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='mlg_anomaly') EXEC('CREATE SCHEMA [mlg_anomaly]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='monitoring') EXEC('CREATE SCHEMA [monitoring]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='omegafinal') EXEC('CREATE SCHEMA [omegafinal]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='sentinel') EXEC('CREATE SCHEMA [sentinel]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='sentinel_escalation') EXEC('CREATE SCHEMA [sentinel_escalation]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='sentinel_inbound') EXEC('CREATE SCHEMA [sentinel_inbound]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='sentinel_internal') EXEC('CREATE SCHEMA [sentinel_internal]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='sentinel_worker') EXEC('CREATE SCHEMA [sentinel_worker]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='sovereign') EXEC('CREATE SCHEMA [sovereign]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='swift') EXEC('CREATE SCHEMA [swift]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='treasury') EXEC('CREATE SCHEMA [treasury]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='visibility') EXEC('CREATE SCHEMA [visibility]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='watchdog') EXEC('CREATE SCHEMA [watchdog]');

IF OBJECT_ID(N'accounts_orchestrator.bank_case_locks', 'U') IS NULL
CREATE TABLE [accounts_orchestrator].[bank_case_locks] (
    [bank_case_id] nvarchar(36) NOT NULL,
    [worker_id] nvarchar(255) NOT NULL,
    [expires_at] datetime2(6) NOT NULL,
    [acquired_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_bank_case_locks] PRIMARY KEY ([bank_case_id])
);

IF OBJECT_ID(N'accounts_orchestrator.bank_cases', 'U') IS NULL
CREATE TABLE [accounts_orchestrator].[bank_cases] (
    [id] nvarchar(36) NOT NULL,
    [bank_name] nvarchar(255) NOT NULL,
    [bic] nvarchar(11) NOT NULL,
    [connector_name] nvarchar(255) NOT NULL,
    [state] nvarchar(100) NOT NULL,
    [current_phase] nvarchar(100) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [error_message] nvarchar(max) NULL,
    [hold_reason] nvarchar(max) NULL,
    [human_ack_received] bit NOT NULL,
    [human_ack_by] nvarchar(255) NULL,
    [human_ack_at] datetime2(6) NULL,
    [idempotency_key] nvarchar(255) NULL,
    [lick_signature] nvarchar(max) NULL,
    [payload_json] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_bank_cases] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'api.BankConsents', 'U') IS NULL
CREATE TABLE [api].[BankConsents] (
    [Id] uniqueidentifier NOT NULL,
    [UserId] nvarchar(256) NOT NULL,
    [ConsentId] nvarchar(256) NOT NULL,
    [Provider] nvarchar(100) NOT NULL,
    [BankName] nvarchar(256) NULL,
    [Scope] nvarchar(1000) NULL,
    [Status] nvarchar(50) NOT NULL,
    [AuthorizationUrl] nvarchar(2000) NULL,
    [RedirectState] nvarchar(256) NULL,
    [RedirectNonce] nvarchar(256) NULL,
    [AccessToken] nvarchar(2000) NULL,
    [RefreshToken] nvarchar(2000) NULL,
    [TokenExpiry] datetime2(6) NULL,
    [ExpiresAt] datetime2(6) NULL,
    [AdditionalData] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_BankConsents] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'api.EscrowSettlements', 'U') IS NULL
CREATE TABLE [api].[EscrowSettlements] (
    [EscrowId] nvarchar(450) NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [BeneficiaryAccountName] nvarchar(max) NOT NULL,
    [BeneficiaryAccountNumber] nvarchar(max) NOT NULL,
    [BeneficiaryBankName] nvarchar(max) NOT NULL,
    [BeneficiaryRoutingNumber] nvarchar(max) NOT NULL,
    [EscrowContractHash] nvarchar(max) NOT NULL,
    [TreasuryHoldId] nvarchar(max) NOT NULL,
    [Uetr] nvarchar(max) NOT NULL,
    [BankInstructionReference] nvarchar(max) NOT NULL,
    [ClientPortalRef] nvarchar(max) NOT NULL,
    [FinalStatus] nvarchar(max) NOT NULL,
    [ErrorMessage] nvarchar(max) NOT NULL,
    [InitiatedAt] datetime2(6) NOT NULL,
    [CompletedAt] datetime2(6) NULL,
    [VaultDebitSucceeded] bit NOT NULL,
    [SwiftDispatchSucceeded] bit NOT NULL,
    [BankCreditConfirmed] bit NOT NULL,
    [TreasurySignerName] nvarchar(max) NOT NULL,
    [TreasurySignature] nvarchar(max) NOT NULL,
    [TreasurySignedAt] datetime2(6) NULL,
    [LegalSignerName] nvarchar(max) NOT NULL,
    [LegalSignature] nvarchar(max) NOT NULL,
    [LegalSignedAt] datetime2(6) NULL,
    [ComprehensivePdfPath] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_EscrowSettlements] PRIMARY KEY ([EscrowId])
);

IF OBJECT_ID(N'api.LinkedBankAccounts', 'U') IS NULL
CREATE TABLE [api].[LinkedBankAccounts] (
    [Id] uniqueidentifier NOT NULL,
    [ConsentId] uniqueidentifier NOT NULL,
    [ProviderAccountId] nvarchar(256) NOT NULL,
    [Provider] nvarchar(100) NOT NULL,
    [Name] nvarchar(256) NULL,
    [AccountNumber] nvarchar(100) NULL,
    [SortCode] nvarchar(100) NULL,
    [Iban] nvarchar(100) NULL,
    [Currency] nvarchar(10) NULL,
    [AccountType] nvarchar(50) NULL,
    [AvailableBalance] decimal(38,18) NULL,
    [BookedBalance] decimal(38,18) NULL,
    [LastRefreshedAt] datetime2(6) NULL,
    [SnapshotData] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_LinkedBankAccounts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'api.TransactionErrorLogs', 'U') IS NULL
CREATE TABLE [api].[TransactionErrorLogs] (
    [Id] int NOT NULL,
    [Context] nvarchar(50) NOT NULL,
    [EntityId] nvarchar(200) NOT NULL,
    [Operation] nvarchar(100) NOT NULL,
    [StatusCode] int NULL,
    [ErrorCode] nvarchar(100) NULL,
    [ErrorMessage] nvarchar(2000) NULL,
    [PayloadHash] nvarchar(64) NULL,
    [CorrelationId] nvarchar(100) NULL,
    [UserEmail] nvarchar(200) NULL,
    [Timestamp] datetime2(6) NOT NULL,
    [AdditionalData] nvarchar(500) NULL,
    CONSTRAINT [PK_TransactionErrorLogs] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'approvals.approval_steps', 'U') IS NULL
CREATE TABLE [approvals].[approval_steps] (
    [id] uniqueidentifier NOT NULL,
    [approval_id] uniqueidentifier NOT NULL,
    [action] int NOT NULL,
    [actor] nvarchar(256) NOT NULL,
    [reason] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_approval_steps] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'approvals.approvals', 'U') IS NULL
CREATE TABLE [approvals].[approvals] (
    [id] uniqueidentifier NOT NULL,
    [subject_type] int NOT NULL,
    [subject_id] uniqueidentifier NOT NULL,
    [policy_key] nvarchar(256) NOT NULL,
    [status] int NOT NULL,
    [requested_by] nvarchar(256) NOT NULL,
    [approved_by] nvarchar(256) NULL,
    [expires_at] datetime2(6) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(max) NULL,
    CONSTRAINT [PK_approvals] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'approvals.approvals_audit', 'U') IS NULL
CREATE TABLE [approvals].[approvals_audit] (
    [id] uniqueidentifier NOT NULL,
    [approval_id] uniqueidentifier NOT NULL,
    [action] nvarchar(256) NOT NULL,
    [details] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(128) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_approvals_audit] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'bankserv.bankserv_batches', 'U') IS NULL
CREATE TABLE [bankserv].[bankserv_batches] (
    [id] uniqueidentifier NOT NULL,
    [file_id] uniqueidentifier NOT NULL,
    [cycle] nvarchar(64) NOT NULL,
    [submitted_at] datetime2(6) NOT NULL,
    [accepted_at] datetime2(6) NULL,
    [totals_json] nvarchar(max) NOT NULL,
    [item_count] int NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(max) NULL,
    CONSTRAINT [PK_bankserv_batches] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'bankserv.bankserv_files', 'U') IS NULL
CREATE TABLE [bankserv].[bankserv_files] (
    [id] uniqueidentifier NOT NULL,
    [received_at] datetime2(6) NOT NULL,
    [checksum] nvarchar(128) NOT NULL,
    [file_type] int NOT NULL,
    [processed_status] int NOT NULL,
    [file_name] nvarchar(512) NOT NULL,
    [file_size_bytes] bigint NOT NULL,
    [evidence_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(max) NULL,
    CONSTRAINT [PK_bankserv_files] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'bankserv.bankserv_items', 'U') IS NULL
CREATE TABLE [bankserv].[bankserv_items] (
    [id] uniqueidentifier NOT NULL,
    [batch_id] uniqueidentifier NOT NULL,
    [txn_match_key] nvarchar(256) NOT NULL,
    [external_reference] nvarchar(256) NULL,
    [amount] decimal(19,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [status] int NOT NULL,
    [payload_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(max) NULL,
    CONSTRAINT [PK_bankserv_items] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'bankserv.bankserv_returns', 'U') IS NULL
CREATE TABLE [bankserv].[bankserv_returns] (
    [id] uniqueidentifier NOT NULL,
    [item_id] uniqueidentifier NULL,
    [transaction_id] uniqueidentifier NULL,
    [reason_code] nvarchar(16) NOT NULL,
    [reason_text] nvarchar(512) NOT NULL,
    [reason_category] int NOT NULL,
    [returned_at] datetime2(6) NOT NULL,
    [payload_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_bankserv_returns] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'bankserv.bankserv_settlement_confirmations', 'U') IS NULL
CREATE TABLE [bankserv].[bankserv_settlement_confirmations] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [settlement_timestamp] datetime2(6) NOT NULL,
    [payload_json] nvarchar(max) NOT NULL,
    [settlement_reference] nvarchar(256) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_bankserv_settlement_confirmations] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'card_orchestrator.card_transactions', 'U') IS NULL
CREATE TABLE [card_orchestrator].[card_transactions] (
    [id] nvarchar(450) NOT NULL,
    [card_id] nvarchar(100) NOT NULL,
    [timestamp] datetime2(6) NOT NULL,
    [transaction_type] nvarchar(50) NOT NULL,
    [amount] decimal(38,18) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [merchant_name] nvarchar(200) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [auth_code] nvarchar(50) NULL,
    [decline_reason] nvarchar(500) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_card_transactions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'card_orchestrator.cards', 'U') IS NULL
CREATE TABLE [card_orchestrator].[cards] (
    [id] nvarchar(450) NOT NULL,
    [user_id] nvarchar(100) NOT NULL,
    [masked_pan] nvarchar(50) NOT NULL,
    [card_type] nvarchar(50) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [issued_at] datetime2(6) NOT NULL,
    [expires_at] datetime2(6) NOT NULL,
    [daily_limit] decimal(38,18) NOT NULL,
    [monthly_limit] decimal(38,18) NOT NULL,
    [transaction_limit] decimal(38,18) NOT NULL,
    [max_transactions_per_day] int NOT NULL,
    [online_enabled] bit NOT NULL,
    [international_enabled] bit NOT NULL,
    [contactless_enabled] bit NOT NULL,
    [metadata] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_cards] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'cases.case_events', 'U') IS NULL
CREATE TABLE [cases].[case_events] (
    [id] uniqueidentifier NOT NULL,
    [case_id] uniqueidentifier NOT NULL,
    [event_type] int NOT NULL,
    [payload_json] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(128) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_case_events] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'cases.cases', 'U') IS NULL
CREATE TABLE [cases].[cases] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NULL,
    [case_type] int NOT NULL,
    [severity] int NOT NULL,
    [status] int NOT NULL,
    [owner] nvarchar(256) NOT NULL,
    [sla_due_at] datetime2(6) NULL,
    [evidence_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(max) NULL,
    CONSTRAINT [PK_cases] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'cases.evidence_exports', 'U') IS NULL
CREATE TABLE [cases].[evidence_exports] (
    [id] uniqueidentifier NOT NULL,
    [case_id] uniqueidentifier NOT NULL,
    [storage_uri] nvarchar(2048) NOT NULL,
    [checksum] nvarchar(128) NOT NULL,
    [file_size_bytes] bigint NOT NULL,
    [content_type] nvarchar(128) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_evidence_exports] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'channel.sa_balance_snapshots', 'U') IS NULL
CREATE TABLE [channel].[sa_balance_snapshots] (
    [id] uniqueidentifier NOT NULL,
    [account_hash] nvarchar(256) NOT NULL,
    [observed_balance] decimal(19,4) NOT NULL,
    [observed_at] datetime2(6) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_sa_balance_snapshots] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'channel.sa_channel_sync_log', 'U') IS NULL
CREATE TABLE [channel].[sa_channel_sync_log] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [channel] int NOT NULL,
    [sync_state] int NOT NULL,
    [evidence_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_sa_channel_sync_log] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'clearing.sa_clearing_reconciliation_log', 'U') IS NULL
CREATE TABLE [clearing].[sa_clearing_reconciliation_log] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [recon_state] int NOT NULL,
    [notes] nvarchar(max) NOT NULL,
    [evidence_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_sa_clearing_reconciliation_log] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'clearing.sa_mismatch_cases', 'U') IS NULL
CREATE TABLE [clearing].[sa_mismatch_cases] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [mismatch_type] int NOT NULL,
    [severity] int NOT NULL,
    [evidence_json] nvarchar(max) NOT NULL,
    [resolution_notes] nvarchar(max) NULL,
    [is_resolved] bit NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(max) NULL,
    CONSTRAINT [PK_sa_mismatch_cases] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'compliance.sa_compliance_basis', 'U') IS NULL
CREATE TABLE [compliance].[sa_compliance_basis] (
    [id] uniqueidentifier NOT NULL,
    [flag_id] uniqueidentifier NOT NULL,
    [lawful_basis] nvarchar(512) NOT NULL,
    [owner] nvarchar(256) NOT NULL,
    [sla_minutes] int NOT NULL,
    [evidence_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_sa_compliance_basis] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'compliance.sa_compliance_flags', 'U') IS NULL
CREATE TABLE [compliance].[sa_compliance_flags] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [account_hash] nvarchar(256) NOT NULL,
    [flag_type] int NOT NULL,
    [source] int NOT NULL,
    [status] int NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(max) NULL,
    CONSTRAINT [PK_sa_compliance_flags] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'credit_reconciliation.blockchain_transactions', 'U') IS NULL
CREATE TABLE [credit_reconciliation].[blockchain_transactions] (
    [id] uniqueidentifier NOT NULL,
    [tx_hash] nvarchar(max) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [from_address] nvarchar(max) NOT NULL,
    [to_address] nvarchar(max) NOT NULL,
    [amount] decimal(28,8) NOT NULL,
    [confirmations] int NOT NULL,
    [is_credited] bit NOT NULL,
    [detected_at] datetime2(6) NOT NULL,
    [credited_at] datetime2(6) NULL,
    [vault_id] nvarchar(max) NULL,
    [user_id] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [error_message] nvarchar(max) NULL,
    [block_number] bigint NOT NULL,
    [block_timestamp] datetime2(6) NOT NULL,
    [contract_address] nvarchar(max) NULL,
    [retry_count] int NOT NULL,
    [last_retry_at] datetime2(6) NULL,
    CONSTRAINT [PK_blockchain_transactions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'credit_reconciliation.credit_audit', 'U') IS NULL
CREATE TABLE [credit_reconciliation].[credit_audit] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [action] nvarchar(max) NOT NULL,
    [status] nvarchar(max) NOT NULL,
    [details] nvarchar(max) NULL,
    [timestamp] datetime2(6) NOT NULL,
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

IF OBJECT_ID(N'credit_reconciliation.reconciliation_reports', 'U') IS NULL
CREATE TABLE [credit_reconciliation].[reconciliation_reports] (
    [id] uniqueidentifier NOT NULL,
    [report_date] datetime2(6) NOT NULL,
    [report_type] nvarchar(max) NOT NULL,
    [total_transactions_scanned] int NOT NULL,
    [uncredited_transactions_found] int NOT NULL,
    [successful_credits] int NOT NULL,
    [failed_credits] int NOT NULL,
    [total_amount_processed] decimal(28,8) NOT NULL,
    [report_data] nvarchar(max) NULL,
    [sent_to_email] bit NOT NULL,
    [sent_to_dashboard] bit NOT NULL,
    [sent_at] datetime2(6) NULL,
    [status] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_reconciliation_reports] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'credit_reconciliation.vault_balances', 'U') IS NULL
CREATE TABLE [credit_reconciliation].[vault_balances] (
    [id] uniqueidentifier NOT NULL,
    [vault_id] nvarchar(max) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [balance] decimal(28,8) NOT NULL,
    [pending_credits] decimal(28,8) NOT NULL,
    [pending_debits] decimal(28,8) NOT NULL,
    [last_updated] datetime2(6) NOT NULL,
    [is_locked] bit NOT NULL,
    [lock_reason] nvarchar(max) NULL,
    [version] int NOT NULL,
    CONSTRAINT [PK_vault_balances] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'finality.booking_instruction', 'U') IS NULL
CREATE TABLE [finality].[booking_instruction] (
    [id] uniqueidentifier NOT NULL,
    [payment_finality_id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [posting_gl_account] nvarchar(50) NOT NULL,
    [subledger_target] nvarchar(100) NOT NULL,
    [asset_classification] nvarchar(30) NOT NULL,
    [legal_ownership_class] nvarchar(50) NOT NULL,
    [compliance_state] nvarchar(30) NOT NULL,
    [booking_class] nvarchar(30) NOT NULL,
    [requires_human_review] bit NOT NULL,
    [human_review_completed] bit NOT NULL,
    [reviewed_by] nvarchar(100) NULL,
    [reviewed_at] datetime2(6) NULL,
    [review_notes] nvarchar(1000) NULL,
    [human_review_reason] nvarchar(500) NULL,
    [amount] decimal(38,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [value_date] datetime2(6) NULL,
    [status] nvarchar(30) NOT NULL,
    [validated] bit NOT NULL,
    [validated_at] datetime2(6) NULL,
    [validation_errors] nvarchar(max) NULL,
    [approved] bit NOT NULL,
    [approved_by] nvarchar(100) NULL,
    [approved_at] datetime2(6) NULL,
    [rejection_reason] nvarchar(500) NULL,
    [executed] bit NOT NULL,
    [executed_at] datetime2(6) NULL,
    [gl_posting_ref] nvarchar(100) NULL,
    [subledger_posting_ref] nvarchar(100) NULL,
    [source] nvarchar(50) NULL,
    [source_reference] nvarchar(100) NULL,
    [originator_name] nvarchar(255) NULL,
    [originator_account] nvarchar(100) NULL,
    [beneficiary_name] nvarchar(255) NULL,
    [beneficiary_account] nvarchar(100) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_booking_instruction] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'finality.payment_finality', 'U') IS NULL
CREATE TABLE [finality].[payment_finality] (
    [id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [uetr] uniqueidentifier NULL,
    [trn] nvarchar(50) NULL,
    [current_state] nvarchar(50) NOT NULL,
    [previous_state] nvarchar(50) NULL,
    [state_entered_at] datetime2(6) NOT NULL,
    [rail] nvarchar(20) NOT NULL,
    [amount] decimal(38,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [value_date] datetime2(6) NULL,
    [booking_class] nvarchar(30) NOT NULL,
    [posting_gl_account] nvarchar(50) NULL,
    [subledger_target] nvarchar(100) NULL,
    [asset_classification] nvarchar(30) NULL,
    [legal_ownership_class] nvarchar(50) NULL,
    [compliance_state] nvarchar(30) NOT NULL,
    [interbank_settled] bit NOT NULL,
    [interbank_settled_at] datetime2(6) NULL,
    [interbank_settlement_ref] nvarchar(100) NULL,
    [processor_reference] nvarchar(100) NULL,
    [instruction_accepted_at] datetime2(6) NULL,
    [nostro_confirmed] bit NOT NULL,
    [nostro_confirmed_at] datetime2(6) NULL,
    [nostro_account_ref] nvarchar(100) NULL,
    [nostro_statement_ref] nvarchar(100) NULL,
    [settlement_reference] nvarchar(100) NULL,
    [settlement_system] nvarchar(50) NULL,
    [settlement_artifact_type] nvarchar(50) NULL,
    [settlement_artifact_hash] nvarchar(128) NULL,
    [treasury_booked] bit NOT NULL,
    [treasury_booked_at] datetime2(6) NULL,
    [treasury_booking_ref] nvarchar(100) NULL,
    [gl_posted] bit NOT NULL,
    [gl_posted_at] datetime2(6) NULL,
    [gl_posting_ref] nvarchar(100) NULL,
    [subledger_posted] bit NOT NULL,
    [subledger_posted_at] datetime2(6) NULL,
    [subledger_posting_ref] nvarchar(100) NULL,
    [reconciled] bit NOT NULL,
    [reconciled_at] datetime2(6) NULL,
    [reconciliation_ref] nvarchar(100) NULL,
    [nostro_gl_balanced] bit NOT NULL,
    [gl_subledger_balanced] bit NOT NULL,
    [economically_final] bit NOT NULL,
    [economically_final_at] datetime2(6) NULL,
    [client_can_withdraw] bit NOT NULL,
    [client_can_pledge] bit NOT NULL,
    [funds_visible_in_portal] bit NOT NULL,
    [funds_not_reversible] bit NOT NULL,
    [legal_ownership_established] bit NOT NULL,
    [legal_ownership_at] datetime2(6) NULL,
    [legal_ownership_ref] nvarchar(100) NULL,
    [legal_ownership_established_at] datetime2(6) NULL,
    [customer_status_frozen] bit NOT NULL,
    [sla_interbank_deadline] datetime2(6) NULL,
    [interbank_sla_deadline] datetime2(6) NULL,
    [sla_gl_posting_deadline] datetime2(6) NULL,
    [gl_posting_sla_deadline] datetime2(6) NULL,
    [sla_subledger_deadline] datetime2(6) NULL,
    [subledger_sla_deadline] datetime2(6) NULL,
    [sla_reconciliation_deadline] datetime2(6) NULL,
    [reconciliation_sla_deadline] datetime2(6) NULL,
    [sla_breached] bit NOT NULL,
    [sla_breach_type] nvarchar(50) NULL,
    [sla_breached_at] datetime2(6) NULL,
    [escalation_level] int NOT NULL,
    [escalated_at] datetime2(6) NULL,
    [source_vault_id] nvarchar(100) NULL,
    [target_vault_id] nvarchar(100) NULL,
    [sender_institution] nvarchar(11) NULL,
    [receiver_institution] nvarchar(11) NULL,
    [beneficiary_name] nvarchar(255) NULL,
    [beneficiary_account] nvarchar(100) NULL,
    [customer_id] nvarchar(100) NULL,
    [settlement_artifact_data] varbinary(max) NULL,
    [imad] nvarchar(50) NULL,
    [omad] nvarchar(50) NULL,
    [chips_ref] nvarchar(50) NULL,
    [legal_basis] nvarchar(100) NULL,
    [is_visible_in_portal] bit NULL,
    [portal_visibility_updated_at] datetime2(6) NULL,
    [transition_count] int NOT NULL,
    [evidence_pack_id] uniqueidentifier NULL,
    [booking_instruction_id] uniqueidentifier NULL,
    [reconciliation_record_id] uniqueidentifier NULL,
    [audit_hash] nvarchar(128) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_payment_finality] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'finality.payment_finality_transition', 'U') IS NULL
CREATE TABLE [finality].[payment_finality_transition] (
    [id] uniqueidentifier NOT NULL,
    [payment_finality_id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [from_state] nvarchar(50) NOT NULL,
    [to_state] nvarchar(50) NOT NULL,
    [trigger] nvarchar(100) NOT NULL,
    [transitioned_at] datetime2(6) NOT NULL,
    [actor] nvarchar(255) NOT NULL,
    [actor_type] nvarchar(30) NOT NULL,
    [settlement_artifact_ref] nvarchar(255) NULL,
    [settlement_artifact_type] nvarchar(50) NULL,
    [gl_posting_ref] nvarchar(100) NULL,
    [subledger_posting_ref] nvarchar(100) NULL,
    [reconciliation_ref] nvarchar(100) NULL,
    [evidence_refs] nvarchar(max) NULL,
    [evidence_hash] nvarchar(64) NULL,
    [validated] bit NOT NULL,
    [validated_at] datetime2(6) NULL,
    [validation_result] nvarchar(20) NULL,
    [validation_errors] nvarchar(max) NULL,
    [lick_signature_id] uniqueidentifier NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [lick_signature_at] datetime2(6) NULL,
    [reason] nvarchar(500) NULL,
    [transition_reason] nvarchar(500) NULL,
    [triggered_by] nvarchar(255) NULL,
    [evidence_json] nvarchar(max) NULL,
    [audit_hash] nvarchar(128) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_payment_finality_transition] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'finality.reconciliation_record', 'U') IS NULL
CREATE TABLE [finality].[reconciliation_record] (
    [id] uniqueidentifier NOT NULL,
    [payment_finality_id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [reconciliation_type] nvarchar(30) NOT NULL,
    [nostro_account_ref] nvarchar(100) NULL,
    [nostro_balance] decimal(38,4) NULL,
    [nostro_balance_at] datetime2(6) NULL,
    [nostro_statement_ref] nvarchar(100) NULL,
    [gl_account_ref] nvarchar(50) NULL,
    [gl_balance] decimal(38,4) NULL,
    [gl_balance_at] datetime2(6) NULL,
    [gl_posting_ref] nvarchar(100) NULL,
    [subledger_account_ref] nvarchar(100) NULL,
    [subledger_balance] decimal(38,4) NULL,
    [subledger_balance_at] datetime2(6) NULL,
    [subledger_posting_ref] nvarchar(100) NULL,
    [subledger_sum] decimal(38,4) NULL,
    [status] nvarchar(30) NOT NULL,
    [has_mismatch] bit NOT NULL,
    [nostro_gl_mismatch] bit NOT NULL,
    [nostro_gl_difference] decimal(38,4) NULL,
    [gl_subledger_mismatch] bit NOT NULL,
    [gl_subledger_difference] decimal(38,4) NULL,
    [reconciled_at] datetime2(6) NULL,
    [exception_created] bit NOT NULL,
    [exception_id] uniqueidentifier NULL,
    [exception_type] nvarchar(50) NULL,
    [exception_description] nvarchar(500) NULL,
    [exception_aging_start] datetime2(6) NULL,
    [exception_aging_minutes] int NULL,
    [exception_sla_deadline] datetime2(6) NULL,
    [exception_sla_breached] bit NOT NULL,
    [resolved] bit NOT NULL,
    [resolved_at] datetime2(6) NULL,
    [resolution_type] nvarchar(30) NULL,
    [resolution_ref] nvarchar(100) NULL,
    [resolution_notes] nvarchar(1000) NULL,
    [resolved_by] nvarchar(100) NULL,
    [settlement_artifact_ref] nvarchar(255) NULL,
    [settlement_artifact_type] nvarchar(50) NULL,
    [settlement_artifact_hash] nvarchar(64) NULL,
    [settlement_artifact_verified] bit NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [audit_hash] nvarchar(128) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_reconciliation_record] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'finality.sentinel_alert', 'U') IS NULL
CREATE TABLE [finality].[sentinel_alert] (
    [id] uniqueidentifier NOT NULL,
    [payment_finality_id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [sentinel_type] nvarchar(30) NOT NULL,
    [alert_type] nvarchar(50) NOT NULL,
    [severity] nvarchar(20) NOT NULL,
    [title] nvarchar(255) NOT NULL,
    [description] nvarchar(2000) NULL,
    [expected_state] nvarchar(50) NULL,
    [actual_state] nvarchar(50) NULL,
    [sla_deadline] datetime2(6) NULL,
    [sla_breach_minutes] int NULL,
    [status] nvarchar(30) NOT NULL,
    [escalation_level] int NOT NULL,
    [escalation_target] nvarchar(30) NULL,
    [escalated_at] datetime2(6) NULL,
    [escalation_acknowledged] bit NOT NULL,
    [escalation_acknowledged_by] nvarchar(100) NULL,
    [escalation_acknowledged_at] datetime2(6) NULL,
    [downstream_blocked] bit NOT NULL,
    [downstream_blocked_at] datetime2(6) NULL,
    [customer_status_frozen] bit NOT NULL,
    [customer_status_frozen_at] datetime2(6) NULL,
    [ops_incident_generated] bit NOT NULL,
    [ops_incident_id] nvarchar(100) NULL,
    [evidence_pack_generated] bit NOT NULL,
    [evidence_pack_id] uniqueidentifier NULL,
    [resolved] bit NOT NULL,
    [resolved_at] datetime2(6) NULL,
    [resolution_type] nvarchar(30) NULL,
    [resolution_notes] nvarchar(1000) NULL,
    [resolved_by] nvarchar(100) NULL,
    [monitored_artifact] nvarchar(100) NULL,
    [monitored_artifact_type] nvarchar(50) NULL,
    [last_checked_at] datetime2(6) NULL,
    [check_count] int NOT NULL,
    [next_check_at] datetime2(6) NULL,
    [metadata_json] nvarchar(max) NULL,
    [audit_hash] nvarchar(128) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_sentinel_alert] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'glcontrol.sa_gl_balance_runs', 'U') IS NULL
CREATE TABLE [glcontrol].[sa_gl_balance_runs] (
    [id] uniqueidentifier NOT NULL,
    [totals_json] nvarchar(max) NOT NULL,
    [exceptions_json] nvarchar(max) NOT NULL,
    [outcome] int NOT NULL,
    [exception_count] int NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_sa_gl_balance_runs] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'glcontrol.sa_gl_suspense', 'U') IS NULL
CREATE TABLE [glcontrol].[sa_gl_suspense] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [suspense_state] int NOT NULL,
    [gl_refs] nvarchar(1024) NOT NULL,
    [evidence_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(max) NULL,
    CONSTRAINT [PK_sa_gl_suspense] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'ledger.AgeingBucket', 'U') IS NULL
CREATE TABLE [ledger].[AgeingBucket] (
    [FacilityAgeingLiquidityFacilityId] uniqueidentifier NOT NULL,
    [Id] int NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    [BucketName] nvarchar(max) NOT NULL,
    [MinDays] int NOT NULL,
    [MaxDays] int NOT NULL,
    [FromDays] int NOT NULL,
    [ToDays] int NOT NULL,
    [Amount] decimal(28,8) NOT NULL,
    [Count] int NOT NULL,
    CONSTRAINT [PK_AgeingBucket] PRIMARY KEY ([FacilityAgeingLiquidityFacilityId], [Id])
);

IF OBJECT_ID(N'ledger.AlertEvidence', 'U') IS NULL
CREATE TABLE [ledger].[AlertEvidence] (
    [Id] uniqueidentifier NOT NULL,
    [AlertId] uniqueidentifier NOT NULL,
    [EvidenceType] nvarchar(max) NOT NULL,
    [EvidenceDescription] nvarchar(max) NOT NULL,
    [EvidenceData] nvarchar(max) NULL,
    [EvidenceHash] nvarchar(max) NULL,
    [FilePath] nvarchar(max) NULL,
    [FileHash] nvarchar(max) NULL,
    [CollectedAtUtc] datetime2(6) NOT NULL,
    [CollectedBy] nvarchar(max) NOT NULL,
    [IsPreserved] bit NOT NULL,
    [PreservedAtUtc] datetime2(6) NULL,
    [SentinelAlertId] uniqueidentifier NULL,
    CONSTRAINT [PK_AlertEvidence] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.AuditBlocks', 'U') IS NULL
CREATE TABLE [ledger].[AuditBlocks] (
    [Id] uniqueidentifier NOT NULL,
    [ChainId] uniqueidentifier NOT NULL,
    [BlockNumber] bigint NOT NULL,
    [BlockHash] nvarchar(max) NOT NULL,
    [PreviousBlockHash] nvarchar(max) NOT NULL,
    [MerkleRoot] nvarchar(max) NOT NULL,
    [TimestampUtc] datetime2(6) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [EntryCount] int NOT NULL,
    [BlockSizeBytes] bigint NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NULL,
    [Nonce] bigint NOT NULL,
    [IsVerified] bit NOT NULL,
    [LastVerifiedAtUtc] datetime2(6) NULL,
    [VerificationResult] nvarchar(max) NULL,
    CONSTRAINT [PK_AuditBlocks] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.AuditEntries', 'U') IS NULL
CREATE TABLE [ledger].[AuditEntries] (
    [Id] uniqueidentifier NOT NULL,
    [BlockId] uniqueidentifier NOT NULL,
    [Sequence] int NOT NULL,
    [EntryHash] nvarchar(max) NOT NULL,
    [PreviousEntryHash] nvarchar(max) NULL,
    [EventType] int NOT NULL,
    [EntityType] nvarchar(max) NOT NULL,
    [EntityId] uniqueidentifier NULL,
    [KoreId] nvarchar(max) NULL,
    [ActorId] nvarchar(max) NOT NULL,
    [ActorName] nvarchar(max) NOT NULL,
    [ActorRole] int NOT NULL,
    [Action] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [OldValue] nvarchar(max) NULL,
    [NewValue] nvarchar(max) NULL,
    [TimestampUtc] datetime2(6) NOT NULL,
    [IpAddress] nvarchar(max) NULL,
    [UserAgent] nvarchar(max) NULL,
    [SessionId] nvarchar(max) NULL,
    [CorrelationId] nvarchar(max) NULL,
    [Metadata] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NULL,
    CONSTRAINT [PK_AuditEntries] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.AuditHashChains', 'U') IS NULL
CREATE TABLE [ledger].[AuditHashChains] (
    [Id] uniqueidentifier NOT NULL,
    [ChainId] nvarchar(max) NOT NULL,
    [ChainName] nvarchar(max) NOT NULL,
    [Layer] int NOT NULL,
    [GenesisHash] nvarchar(max) NOT NULL,
    [HeadHash] nvarchar(max) NOT NULL,
    [MerkleRoot] nvarchar(max) NOT NULL,
    [BlockCount] bigint NOT NULL,
    [LastBlockNumber] bigint NOT NULL,
    [IsActive] bit NOT NULL,
    [IsSealed] bit NOT NULL,
    [SealedAtUtc] datetime2(6) NULL,
    [SealedBy] nvarchar(max) NULL,
    [SealSignature] nvarchar(max) NULL,
    [SealReason] nvarchar(max) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [LastBlockAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [HashAlgorithm] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_AuditHashChains] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.AuditRecord', 'U') IS NULL
CREATE TABLE [ledger].[AuditRecord] (
    [Id] uniqueidentifier NOT NULL,
    [EntryId] uniqueidentifier NOT NULL,
    [EventType] int NOT NULL,
    [TimestampUtc] datetime2(6) NOT NULL,
    [ActorId] nvarchar(max) NOT NULL,
    [ActorName] nvarchar(max) NOT NULL,
    [ActorRole] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [OldValue] nvarchar(max) NULL,
    [NewValue] nvarchar(max) NULL,
    [RecordHash] nvarchar(max) NOT NULL,
    [PreviousRecordHash] nvarchar(max) NULL,
    [IpAddress] nvarchar(max) NULL,
    [UserAgent] nvarchar(max) NULL,
    [LedgerEntryId] uniqueidentifier NULL,
    CONSTRAINT [PK_AuditRecord] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.AuthorizedSignatories', 'U') IS NULL
CREATE TABLE [ledger].[AuthorizedSignatories] (
    [Id] uniqueidentifier NOT NULL,
    [InstitutionId] uniqueidentifier NOT NULL,
    [UserId] nvarchar(max) NOT NULL,
    [UserName] nvarchar(max) NOT NULL,
    [Email] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Role] int NOT NULL,
    [SigningAuthority] nvarchar(max) NOT NULL,
    [SigningLimit] decimal(28,8) NULL,
    [SigningLimitCurrency] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [IsSuspended] bit NOT NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [SuspendedAtUtc] datetime2(6) NULL,
    [SuspendedBy] nvarchar(max) NULL,
    [EffectiveFrom] datetime2(6) NOT NULL,
    [EffectiveTo] datetime2(6) NULL,
    [PublicKeyFingerprint] nvarchar(max) NULL,
    [LickPublicKey] nvarchar(max) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [ModifiedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_AuthorizedSignatories] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.CapitalImpact', 'U') IS NULL
CREATE TABLE [ledger].[CapitalImpact] (
    [Id] uniqueidentifier NOT NULL,
    [EntryId] uniqueidentifier NOT NULL,
    [RwaAmount] decimal(38,18) NOT NULL,
    [RiskWeight] decimal(38,18) NOT NULL,
    [ImpactClass] int NOT NULL,
    [LiquidityUsage] decimal(38,18) NOT NULL,
    [LcrImpact] decimal(38,18) NOT NULL,
    [NsfrImpact] decimal(38,18) NOT NULL,
    [ExposureAmount] decimal(38,18) NOT NULL,
    [ExposureAtDefault] decimal(38,18) NOT NULL,
    [ProbabilityOfDefault] decimal(38,18) NOT NULL,
    [LossGivenDefault] decimal(38,18) NOT NULL,
    [ExpectedLoss] decimal(38,18) NOT NULL,
    [UnexpectedLoss] decimal(38,18) NOT NULL,
    [AssessedAtUtc] datetime2(6) NOT NULL,
    [AssessedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_CapitalImpact] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.ChainCheckpoints', 'U') IS NULL
CREATE TABLE [ledger].[ChainCheckpoints] (
    [Id] uniqueidentifier NOT NULL,
    [ChainId] uniqueidentifier NOT NULL,
    [BlockNumber] bigint NOT NULL,
    [BlockHash] nvarchar(max) NOT NULL,
    [MerkleRoot] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [CheckpointAtUtc] datetime2(6) NOT NULL,
    [CheckpointedBy] nvarchar(max) NOT NULL,
    [ExternalAnchor] nvarchar(max) NULL,
    [ExternalAnchorType] nvarchar(max) NULL,
    [ExternalAnchorTxHash] nvarchar(max) NULL,
    [IsVerified] bit NOT NULL,
    [VerifiedAtUtc] datetime2(6) NULL,
    [VerifiedBy] nvarchar(max) NULL,
    [AuditHashChainId] uniqueidentifier NULL,
    CONSTRAINT [PK_ChainCheckpoints] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.CounterpartyExposures', 'U') IS NULL
CREATE TABLE [ledger].[CounterpartyExposures] (
    [Id] uniqueidentifier NOT NULL,
    [FacilityId] uniqueidentifier NOT NULL,
    [CounterpartyId] nvarchar(max) NOT NULL,
    [CounterpartyName] nvarchar(max) NOT NULL,
    [CounterpartyType] nvarchar(max) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [CurrentExposure] decimal(28,8) NOT NULL,
    [PotentialExposure] decimal(28,8) NOT NULL,
    [ExposureLimit] decimal(28,8) NOT NULL,
    [UtilizationPercentage] decimal(18,4) NOT NULL,
    [LastUpdatedUtc] datetime2(6) NOT NULL,
    [RiskRating] nvarchar(max) NULL,
    [ConnectedCounterpartyIds] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_CounterpartyExposures] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.EntryApproval', 'U') IS NULL
CREATE TABLE [ledger].[EntryApproval] (
    [Id] uniqueidentifier NOT NULL,
    [EntryId] uniqueidentifier NOT NULL,
    [ApproverId] nvarchar(max) NOT NULL,
    [ApproverName] nvarchar(max) NOT NULL,
    [ApproverRole] int NOT NULL,
    [ApprovedAtUtc] datetime2(6) NOT NULL,
    [Comments] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [IsApproved] bit NOT NULL,
    [RejectionReason] nvarchar(max) NULL,
    [LedgerEntryId] uniqueidentifier NULL,
    CONSTRAINT [PK_EntryApproval] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.FacilityDrawdowns', 'U') IS NULL
CREATE TABLE [ledger].[FacilityDrawdowns] (
    [Id] uniqueidentifier NOT NULL,
    [FacilityId] uniqueidentifier NOT NULL,
    [DrawdownReference] nvarchar(max) NOT NULL,
    [BorrowerId] nvarchar(max) NOT NULL,
    [BorrowerName] nvarchar(max) NOT NULL,
    [CounterpartyId] nvarchar(max) NOT NULL,
    [CounterpartyName] nvarchar(max) NOT NULL,
    [Amount] decimal(28,8) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [DrawdownDate] datetime2(6) NOT NULL,
    [RepaymentDate] datetime2(6) NOT NULL,
    [ExpectedRepaymentDate] datetime2(6) NULL,
    [ActualRepaymentDate] datetime2(6) NULL,
    [LastRepaymentDate] datetime2(6) NULL,
    [TenorDays] int NOT NULL,
    [InterestRate] decimal(18,8) NOT NULL,
    [AccruedInterest] decimal(28,8) NOT NULL,
    [RepaidAmount] decimal(28,8) NOT NULL,
    [OutstandingAmount] decimal(28,8) NOT NULL,
    [Status] int NOT NULL,
    [IsRepaid] bit NOT NULL,
    [RepaidAtUtc] datetime2(6) NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [DrawnBy] nvarchar(max) NULL,
    [LinkedEntryId] uniqueidentifier NULL,
    [LickSignature] nvarchar(max) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    [MaturityDate] datetime2(6) NULL,
    CONSTRAINT [PK_FacilityDrawdowns] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.InstitutionalIdentities', 'U') IS NULL
CREATE TABLE [ledger].[InstitutionalIdentities] (
    [Id] uniqueidentifier NOT NULL,
    [InstitutionCode] nvarchar(max) NOT NULL,
    [InstitutionName] nvarchar(max) NOT NULL,
    [InstitutionType] nvarchar(max) NOT NULL,
    [Lei] nvarchar(max) NULL,
    [BicCode] nvarchar(max) NULL,
    [Jurisdiction] nvarchar(max) NOT NULL,
    [RegulatoryStatus] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [IsSuspended] bit NOT NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [SuspendedAtUtc] datetime2(6) NULL,
    [SuspendedBy] nvarchar(max) NULL,
    [Country] nvarchar(max) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [ModifiedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_InstitutionalIdentities] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.LedgerEntries', 'U') IS NULL
CREATE TABLE [ledger].[LedgerEntries] (
    [Id] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(max) NOT NULL,
    [ParentEntryId] uniqueidentifier NULL,
    [CorrelationId] nvarchar(max) NOT NULL,
    [Uetr] nvarchar(max) NULL,
    [Layer] int NOT NULL,
    [LegalStatus] int NOT NULL,
    [PromotionState] int NOT NULL,
    [RecognitionState] int NOT NULL,
    [EntryType] nvarchar(max) NOT NULL,
    [Amount] decimal(28,8) NOT NULL,
    [OriginalAmount] decimal(28,8) NULL,
    [ExchangeRate] decimal(18,8) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [SourceAccountId] nvarchar(max) NOT NULL,
    [TargetAccountId] nvarchar(max) NOT NULL,
    [ValueDate] datetime2(6) NOT NULL,
    [BookingDate] datetime2(6) NOT NULL,
    [Narrative] nvarchar(max) NOT NULL,
    [ExternalReference] nvarchar(max) NULL,
    [InternalReference] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    [RecognizedAtUtc] datetime2(6) NULL,
    [PromotedAtUtc] datetime2(6) NULL,
    [SettledAtUtc] datetime2(6) NULL,
    [ImmutableAtUtc] datetime2(6) NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [ModifiedBy] nvarchar(max) NOT NULL,
    [EntryHash] nvarchar(max) NOT NULL,
    [PreviousEntryHash] nvarchar(max) NULL,
    [MerkleRoot] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NULL,
    [SequenceNumber] bigint NOT NULL,
    [Version] int NOT NULL,
    [Metadata] nvarchar(max) NULL,
    [SourceVaultId] nvarchar(max) NULL,
    [DestinationVaultId] nvarchar(max) NULL,
    [IsDeleted] bit NOT NULL,
    [DeletedAtUtc] datetime2(6) NULL,
    [DeletedBy] nvarchar(max) NULL,
    [DeletionReason] nvarchar(max) NULL,
    [CapitalImpactId] uniqueidentifier NULL,
    CONSTRAINT [PK_LedgerEntries] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.LiquidityDeposits', 'U') IS NULL
CREATE TABLE [ledger].[LiquidityDeposits] (
    [Id] uniqueidentifier NOT NULL,
    [FacilityId] uniqueidentifier NOT NULL,
    [DepositReference] nvarchar(max) NOT NULL,
    [DepositorId] nvarchar(max) NOT NULL,
    [DepositorName] nvarchar(max) NOT NULL,
    [SourceAccountId] nvarchar(max) NOT NULL,
    [SourceAccountName] nvarchar(max) NOT NULL,
    [ExternalReference] nvarchar(max) NULL,
    [Amount] decimal(28,8) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [DepositDate] datetime2(6) NOT NULL,
    [ValueDate] datetime2(6) NULL,
    [MaturityDate] datetime2(6) NOT NULL,
    [RecognitionState] int NOT NULL,
    [RecognizedAtUtc] datetime2(6) NULL,
    [RecognizedBy] nvarchar(max) NULL,
    [InterestRate] decimal(18,8) NOT NULL,
    [AccruedInterest] decimal(28,8) NOT NULL,
    [IsRollover] bit NOT NULL,
    [IsActive] bit NOT NULL,
    [PreviousDepositId] uniqueidentifier NULL,
    [LickSignature] nvarchar(max) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_LiquidityDeposits] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.LiquidityFacilities', 'U') IS NULL
CREATE TABLE [ledger].[LiquidityFacilities] (
    [Id] uniqueidentifier NOT NULL,
    [FacilityCode] nvarchar(max) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    [FacilityType] int NOT NULL,
    [PrincipalInstitutionId] nvarchar(max) NOT NULL,
    [PrincipalInstitutionName] nvarchar(max) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [TotalLimit] decimal(28,8) NOT NULL,
    [UtilizedAmount] decimal(28,8) NOT NULL,
    [SingleCounterpartyLimit] decimal(28,8) NOT NULL,
    [ConnectedCounterpartyLimit] decimal(28,8) NOT NULL,
    [DailyDrawdownLimit] decimal(28,8) NOT NULL,
    [CurrentDailyDrawdown] decimal(28,8) NOT NULL,
    [Pricing_BaseRate] nvarchar(max) NOT NULL,
    [Pricing_BaseRateValue] decimal(18,8) NOT NULL,
    [Pricing_SpreadBps] decimal(18,4) NOT NULL,
    [Pricing_CommitmentFeeBps] decimal(18,4) NOT NULL,
    [Pricing_UtilizationFeeBps] decimal(18,4) NOT NULL,
    [Pricing_UtilizationFeeThreshold] decimal(18,4) NOT NULL,
    [Pricing_ArrangementFee] decimal(28,8) NOT NULL,
    [Pricing_AnnualFacilityFee] decimal(28,8) NOT NULL,
    [Pricing_DayCountConvention] nvarchar(max) NOT NULL,
    [Pricing_InterestFrequency] nvarchar(max) NOT NULL,
    [Ageing_MaxTenorDays] int NOT NULL,
    [Ageing_GracePeriodDays] int NOT NULL,
    [Ageing_OverduePenaltyBps] decimal(18,4) NOT NULL,
    [IsActive] bit NOT NULL,
    [IsFrozen] bit NOT NULL,
    [FreezeReason] nvarchar(max) NULL,
    [FrozenAtUtc] datetime2(6) NULL,
    [FrozenBy] nvarchar(max) NULL,
    [EffectiveDate] datetime2(6) NOT NULL,
    [ExpiryDate] datetime2(6) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [ModifiedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_LiquidityFacilities] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.PromotionHistory', 'U') IS NULL
CREATE TABLE [ledger].[PromotionHistory] (
    [Id] uniqueidentifier NOT NULL,
    [EntryId] uniqueidentifier NOT NULL,
    [PreviousState] int NOT NULL,
    [NewState] int NOT NULL,
    [FromState] int NOT NULL,
    [ToState] int NOT NULL,
    [TimestampUtc] datetime2(6) NOT NULL,
    [ActorId] nvarchar(max) NOT NULL,
    [ActorName] nvarchar(max) NOT NULL,
    [PerformedBy] nvarchar(max) NOT NULL,
    [Reason] nvarchar(max) NULL,
    [Comments] nvarchar(max) NULL,
    [TransitionHash] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NULL,
    [LedgerEntryId] uniqueidentifier NULL,
    CONSTRAINT [PK_PromotionHistory] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.RoleAssignments', 'U') IS NULL
CREATE TABLE [ledger].[RoleAssignments] (
    [Id] uniqueidentifier NOT NULL,
    [InstitutionId] uniqueidentifier NOT NULL,
    [UserId] nvarchar(max) NOT NULL,
    [UserName] nvarchar(max) NOT NULL,
    [Role] int NOT NULL,
    [Permissions] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [EffectiveFrom] datetime2(6) NOT NULL,
    [EffectiveTo] datetime2(6) NULL,
    [AssignedBy] nvarchar(max) NULL,
    [AssignedAtUtc] datetime2(6) NULL,
    [RevokedBy] nvarchar(max) NULL,
    [RevokedAtUtc] datetime2(6) NULL,
    [RevocationReason] nvarchar(max) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_RoleAssignments] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.SentinelAlerts', 'U') IS NULL
CREATE TABLE [ledger].[SentinelAlerts] (
    [Id] uniqueidentifier NOT NULL,
    [AlertReference] nvarchar(max) NOT NULL,
    [AlertType] int NOT NULL,
    [Severity] int NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Amount] decimal(28,8) NULL,
    [AffectedKoreIds] nvarchar(max) NOT NULL,
    [Tags] nvarchar(max) NOT NULL,
    [RelatedEntryId] uniqueidentifier NULL,
    [RelatedKoreId] nvarchar(max) NULL,
    [RelatedFacilityId] uniqueidentifier NULL,
    [RelatedInstitutionId] uniqueidentifier NULL,
    [ActorId] nvarchar(max) NULL,
    [ActorName] nvarchar(max) NULL,
    [ActorIpAddress] nvarchar(max) NULL,
    [Status] int NOT NULL,
    [IsAcknowledged] bit NOT NULL,
    [AcknowledgedBy] nvarchar(max) NULL,
    [AcknowledgedAtUtc] datetime2(6) NULL,
    [IsResolved] bit NOT NULL,
    [ResolvedBy] nvarchar(max) NULL,
    [ResolvedAtUtc] datetime2(6) NULL,
    [ResolutionNotes] nvarchar(max) NULL,
    [IsFalsePositive] bit NOT NULL,
    [FalsePositiveReason] nvarchar(max) NULL,
    [FalsePositiveMarkedBy] nvarchar(max) NULL,
    [FalsePositiveMarkedAtUtc] datetime2(6) NULL,
    [AssignedTo] nvarchar(max) NULL,
    [AssignedBy] nvarchar(max) NULL,
    [AssignedAtUtc] datetime2(6) NULL,
    [EscalationTier] int NOT NULL,
    [EscalatedBy] nvarchar(max) NULL,
    [EscalatedAtUtc] datetime2(6) NULL,
    [EscalationReason] nvarchar(max) NULL,
    [Resolution] nvarchar(max) NULL,
    [ClosedBy] nvarchar(max) NULL,
    [ClosedAtUtc] datetime2(6) NULL,
    [CloseReason] nvarchar(max) NULL,
    [DetectionRule] nvarchar(max) NOT NULL,
    [DetectionRuleVersion] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [UpdatedAtUtc] datetime2(6) NOT NULL,
    [AlertHash] nvarchar(max) NOT NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_SentinelAlerts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.SentinelDetectionRules', 'U') IS NULL
CREATE TABLE [ledger].[SentinelDetectionRules] (
    [Id] uniqueidentifier NOT NULL,
    [RuleId] nvarchar(max) NOT NULL,
    [RuleName] nvarchar(max) NOT NULL,
    [RuleDescription] nvarchar(max) NOT NULL,
    [RuleVersion] nvarchar(max) NOT NULL,
    [AlertType] int NOT NULL,
    [DefaultSeverity] int NOT NULL,
    [DetectionLogic] nvarchar(max) NOT NULL,
    [QueryLanguage] nvarchar(max) NULL,
    [Query] nvarchar(max) NULL,
    [ThresholdCount] int NOT NULL,
    [ThresholdWindowMinutes] int NOT NULL,
    [IsEnabled] bit NOT NULL,
    [RequiresApproval] bit NOT NULL,
    [AutomatedActions] nvarchar(max) NOT NULL,
    [NotificationChannels] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [ModifiedBy] nvarchar(max) NOT NULL,
    [EnabledBy] nvarchar(max) NULL,
    [EnabledAtUtc] datetime2(6) NULL,
    [DisabledBy] nvarchar(max) NULL,
    [DisabledAtUtc] datetime2(6) NULL,
    [DisabledReason] nvarchar(max) NULL,
    CONSTRAINT [PK_SentinelDetectionRules] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.SignatureRecords', 'U') IS NULL
CREATE TABLE [ledger].[SignatureRecords] (
    [Id] uniqueidentifier NOT NULL,
    [SessionId] uniqueidentifier NOT NULL,
    [SignatoryId] uniqueidentifier NOT NULL,
    [SignatoryUserId] nvarchar(max) NOT NULL,
    [SignatoryName] nvarchar(max) NOT NULL,
    [SignatoryRole] int NOT NULL,
    [SignedAtUtc] datetime2(6) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [SignatureHash] nvarchar(max) NOT NULL,
    [Comments] nvarchar(max) NULL,
    [IpAddress] nvarchar(max) NULL,
    [DeviceFingerprint] nvarchar(max) NULL,
    [IsValid] bit NOT NULL,
    [ValidationError] nvarchar(max) NULL,
    CONSTRAINT [PK_SignatureRecords] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.SigningMandates', 'U') IS NULL
CREATE TABLE [ledger].[SigningMandates] (
    [Id] uniqueidentifier NOT NULL,
    [InstitutionId] uniqueidentifier NOT NULL,
    [MandateCode] nvarchar(max) NOT NULL,
    [MandateName] nvarchar(max) NOT NULL,
    [OperationType] nvarchar(max) NOT NULL,
    [ThresholdType] int NOT NULL,
    [RequiredSignatures] int NOT NULL,
    [TotalSignatories] int NOT NULL,
    [AmountThreshold] decimal(28,8) NULL,
    [AmountThresholdCurrency] nvarchar(max) NULL,
    [RequiredRoles] nvarchar(max) NOT NULL,
    [RequiresDualControl] bit NOT NULL,
    [RequiresSegregationOfDuties] bit NOT NULL,
    [TimeoutMinutes] int NULL,
    [IsActive] bit NOT NULL,
    [EffectiveFrom] datetime2(6) NOT NULL,
    [EffectiveTo] datetime2(6) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [ModifiedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_SigningMandates] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.SigningSessions', 'U') IS NULL
CREATE TABLE [ledger].[SigningSessions] (
    [Id] uniqueidentifier NOT NULL,
    [MandateId] uniqueidentifier NOT NULL,
    [EntryId] uniqueidentifier NOT NULL,
    [InstitutionId] uniqueidentifier NOT NULL,
    [SessionReference] nvarchar(max) NOT NULL,
    [Status] int NOT NULL,
    [RequiredSignatures] int NOT NULL,
    [CollectedSignatures] int NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [InitiatedAtUtc] datetime2(6) NOT NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [ExpiresAtUtc] datetime2(6) NULL,
    [InitiatedBy] nvarchar(max) NOT NULL,
    [RejectionReason] nvarchar(max) NULL,
    CONSTRAINT [PK_SigningSessions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.SoarActions', 'U') IS NULL
CREATE TABLE [ledger].[SoarActions] (
    [Id] uniqueidentifier NOT NULL,
    [AlertId] uniqueidentifier NOT NULL,
    [ActionType] int NOT NULL,
    [ActionName] nvarchar(max) NOT NULL,
    [ActionDescription] nvarchar(max) NOT NULL,
    [Status] int NOT NULL,
    [InitiatedAtUtc] datetime2(6) NOT NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [InitiatedBy] nvarchar(max) NOT NULL,
    [CompletedBy] nvarchar(max) NULL,
    [ActionResult] nvarchar(max) NULL,
    [ErrorMessage] nvarchar(max) NULL,
    [RetryCount] int NOT NULL,
    [MaxRetries] int NOT NULL,
    [PlaybookId] nvarchar(max) NULL,
    [PlaybookVersion] nvarchar(max) NULL,
    [InputParameters] nvarchar(max) NULL,
    [OutputParameters] nvarchar(max) NULL,
    [SentinelAlertId] uniqueidentifier NULL,
    CONSTRAINT [PK_SoarActions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.SovereignRepositoryEntries', 'U') IS NULL
CREATE TABLE [ledger].[SovereignRepositoryEntries] (
    [Id] uniqueidentifier NOT NULL,
    [RepositoryId] nvarchar(max) NOT NULL,
    [EntryReference] nvarchar(max) NOT NULL,
    [EntryType] nvarchar(max) NOT NULL,
    [SourceChainId] uniqueidentifier NULL,
    [SourceBlockNumber] bigint NULL,
    [SourceBlockHash] nvarchar(max) NOT NULL,
    [ContentHash] nvarchar(max) NOT NULL,
    [ContentSummary] nvarchar(max) NULL,
    [PublishedAtUtc] datetime2(6) NOT NULL,
    [PublishedBy] nvarchar(max) NOT NULL,
    [IsPublic] bit NOT NULL,
    [AccessRestrictions] nvarchar(max) NULL,
    [ExternalUrl] nvarchar(max) NULL,
    [IpfsHash] nvarchar(max) NULL,
    [BlockchainAnchor] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NULL,
    [Tags] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_SovereignRepositoryEntries] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger.StressTestResult', 'U') IS NULL
CREATE TABLE [ledger].[StressTestResult] (
    [Id] uniqueidentifier NOT NULL,
    [ScenarioType] int NOT NULL,
    [ScenarioName] nvarchar(max) NOT NULL,
    [StressedRwa] decimal(38,18) NOT NULL,
    [StressedExposure] decimal(38,18) NOT NULL,
    [StressedLoss] decimal(38,18) NOT NULL,
    [CapitalShortfall] decimal(38,18) NOT NULL,
    [LiquidityShortfall] decimal(38,18) NOT NULL,
    [PassesThreshold] bit NOT NULL,
    [Notes] nvarchar(max) NULL,
    [CalculatedAtUtc] datetime2(6) NOT NULL,
    [CapitalImpactId] uniqueidentifier NULL,
    CONSTRAINT [PK_StressTestResult] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.auto_action_logs', 'U') IS NULL
CREATE TABLE [ledger_finality].[auto_action_logs] (
    [Id] uniqueidentifier NOT NULL,
    [TransactionId] uniqueidentifier NOT NULL,
    [ActionType] int NOT NULL,
    [ActionCode] nvarchar(50) NOT NULL,
    [Description] nvarchar(2000) NOT NULL,
    [TriggerType] nvarchar(100) NOT NULL,
    [TriggerEventId] uniqueidentifier NULL,
    [InitiatedAt] datetime2(6) NOT NULL,
    [CompletedAt] datetime2(6) NULL,
    [IsSuccessful] bit NOT NULL,
    [FailureReason] nvarchar(2000) NULL,
    [TargetEntity] nvarchar(200) NULL,
    [TargetContactEmail] nvarchar(200) NULL,
    [ActionPayloadJson] nvarchar(max) NULL,
    [ActionResultJson] nvarchar(max) NULL,
    [HumanNotified] bit NOT NULL,
    [HumanNotifiedAt] datetime2(6) NULL,
    [NotifiedOperator] nvarchar(200) NULL,
    [IsIrreversible] bit NOT NULL,
    [LickSignature] nvarchar(500) NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_auto_action_logs] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.hard_sla_clock_entries', 'U') IS NULL
CREATE TABLE [ledger_finality].[hard_sla_clock_entries] (
    [Id] uniqueidentifier NOT NULL,
    [TransactionId] uniqueidentifier NOT NULL,
    [SlaTier] nvarchar(20) NOT NULL,
    [ActionType] int NOT NULL,
    [Deadline] datetime2(6) NOT NULL,
    [HoursFromSettlement] int NOT NULL,
    [DeadlineReached] bit NOT NULL,
    [DeadlineReachedAt] datetime2(6) NULL,
    [ActionExecuted] bit NOT NULL,
    [ActionExecutedAt] datetime2(6) NULL,
    [ActionResult] nvarchar(2000) NULL,
    [IsActive] bit NOT NULL,
    [SlaMet] bit NOT NULL,
    [SlaMetAt] datetime2(6) NULL,
    [TargetEntity] nvarchar(200) NULL,
    [TargetContactEmail] nvarchar(200) NULL,
    [NoticeContent] nvarchar(max) NULL,
    [NoticeSentAt] datetime2(6) NULL,
    [RegulatorBundleId] uniqueidentifier NULL,
    [TreasuryInstructionId] nvarchar(100) NULL,
    [LickSignature] nvarchar(500) NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_hard_sla_clock_entries] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.narrative_locks', 'U') IS NULL
CREATE TABLE [ledger_finality].[narrative_locks] (
    [Id] uniqueidentifier NOT NULL,
    [TransactionId] uniqueidentifier NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [SequenceNumber] int NOT NULL,
    [NarrativeText] nvarchar(max) NOT NULL,
    [NarrativeHash] nvarchar(128) NOT NULL,
    [Status] int NOT NULL,
    [IsFirstNarrative] bit NOT NULL,
    [PriorNarrativeHash] nvarchar(128) NULL,
    [DeltaExplanation] nvarchar(2000) NULL,
    [DriftDetected] bit NOT NULL,
    [DriftScore] int NULL,
    [CredibilityBreachTriggered] bit NOT NULL,
    [CredibilityBreachAt] datetime2(6) NULL,
    [NarrativeSource] nvarchar(50) NOT NULL,
    [NarrativeProvider] nvarchar(200) NULL,
    [ReceivedAt] datetime2(6) NOT NULL,
    [LickSignature] nvarchar(500) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_narrative_locks] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.pattern_exposure_reports', 'U') IS NULL
CREATE TABLE [ledger_finality].[pattern_exposure_reports] (
    [Id] uniqueidentifier NOT NULL,
    [ReportReference] nvarchar(100) NOT NULL,
    [Title] nvarchar(500) NOT NULL,
    [PeriodStart] datetime2(6) NOT NULL,
    [PeriodEnd] datetime2(6) NOT NULL,
    [TargetBankCode] nvarchar(20) NULL,
    [TargetBankName] nvarchar(200) NULL,
    [TargetCorridor] nvarchar(20) NULL,
    [PatternCount] int NOT NULL,
    [TotalTransactionsAnalyzed] int NOT NULL,
    [TotalViolationsDetected] int NOT NULL,
    [OverallRiskScore] int NOT NULL,
    [ExecutiveSummary] nvarchar(max) NOT NULL,
    [PatternDetailsJson] nvarchar(max) NULL,
    [StatisticalAnalysisJson] nvarchar(max) NULL,
    [RecommendationsJson] nvarchar(max) NULL,
    [GeneratedAt] datetime2(6) NOT NULL,
    [PdfBase64] nvarchar(max) NULL,
    [PdfHash] nvarchar(128) NULL,
    [IsSubmittedToRegulator] bit NOT NULL,
    [SubmittedAt] datetime2(6) NULL,
    [RegulatorAckReference] nvarchar(100) NULL,
    [LickSignature] nvarchar(500) NULL,
    [ReportHash] nvarchar(128) NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_pattern_exposure_reports] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.pattern_trackers', 'U') IS NULL
CREATE TABLE [ledger_finality].[pattern_trackers] (
    [Id] uniqueidentifier NOT NULL,
    [PatternType] int NOT NULL,
    [PatternCode] nvarchar(100) NOT NULL,
    [Description] nvarchar(2000) NOT NULL,
    [BankCode] nvarchar(20) NULL,
    [BankName] nvarchar(200) NULL,
    [Corridor] nvarchar(20) NULL,
    [AccountType] nvarchar(50) NULL,
    [Currency] nvarchar(10) NULL,
    [AmountThresholdMinorUnits] bigint NULL,
    [TimeOfDayStart] nvarchar(64) NULL,
    [TimeOfDayEnd] nvarchar(64) NULL,
    [OccurrenceCount] int NOT NULL,
    [FirstOccurrenceAt] datetime2(6) NOT NULL,
    [LastOccurrenceAt] datetime2(6) NOT NULL,
    [AverageDelayMinutes] float NULL,
    [MaxDelayMinutes] float NULL,
    [MinDelayMinutes] float NULL,
    [ConfidenceScore] int NOT NULL,
    [IsExposed] bit NOT NULL,
    [ExposedAt] datetime2(6) NULL,
    [RegulatorBundleId] uniqueidentifier NULL,
    [RiskWeight] int NOT NULL,
    [HasElevatedRisk] bit NOT NULL,
    [RiskElevatedAt] datetime2(6) NULL,
    [ContributingTransactionIdsJson] nvarchar(max) NULL,
    [AnalysisDataJson] nvarchar(max) NULL,
    [LickSignature] nvarchar(500) NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [IsActive] bit NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_pattern_trackers] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.posting_attestations', 'U') IS NULL
CREATE TABLE [ledger_finality].[posting_attestations] (
    [Id] uniqueidentifier NOT NULL,
    [TransactionId] uniqueidentifier NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [BankName] nvarchar(200) NOT NULL,
    [Statement] nvarchar(2000) NULL,
    [Status] int NOT NULL,
    [IssuerType] nvarchar(20) NOT NULL,
    [IssuerId] nvarchar(100) NULL,
    [IssuerName] nvarchar(200) NULL,
    [BankSignature] nvarchar(500) NULL,
    [RequestedAt] datetime2(6) NOT NULL,
    [RespondedAt] datetime2(6) NULL,
    [SlaDeadline] datetime2(6) NOT NULL,
    [WithinSla] bit NOT NULL,
    [ReminderCount] int NOT NULL,
    [LastReminderAt] datetime2(6) NULL,
    [HasTriggeredEscalation] bit NOT NULL,
    [EscalationTriggeredAt] datetime2(6) NULL,
    [LickSignature] nvarchar(500) NULL,
    [RecordHash] nvarchar(128) NULL,
    [RawResponseJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_posting_attestations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.regulator_bundles', 'U') IS NULL
CREATE TABLE [ledger_finality].[regulator_bundles] (
    [Id] uniqueidentifier NOT NULL,
    [TransactionId] uniqueidentifier NOT NULL,
    [Status] int NOT NULL,
    [RegulatorCode] nvarchar(20) NOT NULL,
    [RegulatorName] nvarchar(200) NOT NULL,
    [TargetBankCode] nvarchar(20) NOT NULL,
    [TargetBankName] nvarchar(200) NOT NULL,
    [BundleReference] nvarchar(100) NOT NULL,
    [LegalFraming] nvarchar(max) NOT NULL,
    [TransactionTimelineJson] nvarchar(max) NULL,
    [SettlementProofJson] nvarchar(max) NULL,
    [BankAcknowledgementsJson] nvarchar(max) NULL,
    [MissingLedgerStepJson] nvarchar(max) NULL,
    [PostingAttestationHistoryJson] nvarchar(max) NULL,
    [SpendabilityTestResultsJson] nvarchar(max) NULL,
    [NarrativeLockHistoryJson] nvarchar(max) NULL,
    [PatternCorrelationJson] nvarchar(max) NULL,
    [CanonicalJson] nvarchar(max) NULL,
    [SignedPdfBase64] nvarchar(max) NULL,
    [PdfHash] nvarchar(128) NULL,
    [CompilationStartedAt] datetime2(6) NOT NULL,
    [CompilationCompletedAt] datetime2(6) NULL,
    [SubmittedAt] datetime2(6) NULL,
    [SubmissionReference] nvarchar(100) NULL,
    [AcknowledgedAt] datetime2(6) NULL,
    [AcknowledgementReference] nvarchar(100) NULL,
    [AutoSubmissionHookUrl] nvarchar(500) NULL,
    [AutoSubmissionAttempted] bit NOT NULL,
    [AutoSubmissionResult] nvarchar(2000) NULL,
    [LickSignature] nvarchar(500) NULL,
    [BundleHash] nvarchar(128) NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_regulator_bundles] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.replay_settlement_records', 'U') IS NULL
CREATE TABLE [ledger_finality].[replay_settlement_records] (
    [Id] uniqueidentifier NOT NULL,
    [TransactionId] uniqueidentifier NOT NULL,
    [Mode] int NOT NULL,
    [ReplayReference] nvarchar(100) NOT NULL,
    [SettlementProof] nvarchar(200) NOT NULL,
    [SettlementProofType] nvarchar(50) NOT NULL,
    [InitiatedAt] datetime2(6) NOT NULL,
    [CompletedAt] datetime2(6) NULL,
    [IsSuccessful] bit NOT NULL,
    [FailureReason] nvarchar(2000) NULL,
    [SuspenseLedgerReconciled] bit NOT NULL,
    [SuspenseLedgerDetailsJson] nvarchar(max) NULL,
    [NostroReconciled] bit NOT NULL,
    [NostroDetailsJson] nvarchar(max) NULL,
    [ClearingAccountsReconciled] bit NOT NULL,
    [ClearingAccountsDetailsJson] nvarchar(max) NULL,
    [EvidenceCollectedJson] nvarchar(max) NULL,
    [DiscrepanciesJson] nvarchar(max) NULL,
    [ReportGenerated] bit NOT NULL,
    [ReportPdfBase64] nvarchar(max) NULL,
    [ReportHash] nvarchar(128) NULL,
    [InitiatedBy] nvarchar(200) NOT NULL,
    [LickSignature] nvarchar(500) NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_replay_settlement_records] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.spendability_tests', 'U') IS NULL
CREATE TABLE [ledger_finality].[spendability_tests] (
    [Id] uniqueidentifier NOT NULL,
    [TransactionId] uniqueidentifier NOT NULL,
    [TestType] int NOT NULL,
    [Result] int NOT NULL,
    [TestAmountMinorUnits] bigint NULL,
    [TestCurrency] nvarchar(10) NULL,
    [InitiatedAt] datetime2(6) NOT NULL,
    [CompletedAt] datetime2(6) NULL,
    [TimeoutDeadline] datetime2(6) NOT NULL,
    [TestReferenceId] nvarchar(100) NULL,
    [FailureReason] nvarchar(2000) NULL,
    [FailureCode] nvarchar(50) NULL,
    [HasTriggeredViolation] bit NOT NULL,
    [ViolationTriggeredAt] datetime2(6) NULL,
    [RawResponseJson] nvarchar(max) NULL,
    [LickSignature] nvarchar(500) NULL,
    [RecordHash] nvarchar(128) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_spendability_tests] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.state_transitions', 'U') IS NULL
CREATE TABLE [ledger_finality].[state_transitions] (
    [Id] uniqueidentifier NOT NULL,
    [TransactionId] uniqueidentifier NOT NULL,
    [FromState] int NOT NULL,
    [ToState] int NOT NULL,
    [TransitionedAt] datetime2(6) NOT NULL,
    [EvidenceType] nvarchar(50) NULL,
    [TriggerEvidence] nvarchar(2000) NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [TransactionReference] nvarchar(100) NULL,
    [LickSignature] nvarchar(500) NOT NULL,
    [TransitionHash] nvarchar(128) NOT NULL,
    [PreviousTransitionHash] nvarchar(128) NULL,
    [NextTransitionSlaDeadline] datetime2(6) NULL,
    [WithinSla] bit NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    CONSTRAINT [PK_state_transitions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.transactions', 'U') IS NULL
CREATE TABLE [ledger_finality].[transactions] (
    [Id] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [Uetr] nvarchar(50) NULL,
    [Imad] nvarchar(50) NULL,
    [Omad] nvarchar(50) NULL,
    [CurrentState] int NOT NULL,
    [PreviousState] int NULL,
    [StateVersion] int NOT NULL,
    [AmountMinorUnits] bigint NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [SenderBankCode] nvarchar(20) NOT NULL,
    [ReceiverBankCode] nvarchar(20) NOT NULL,
    [Corridor] nvarchar(20) NOT NULL,
    [AccountType] nvarchar(50) NOT NULL,
    [RailType] nvarchar(50) NOT NULL,
    [InitiatedAt] datetime2(6) NOT NULL,
    [AcknowledgedAt] datetime2(6) NULL,
    [SettledAt] datetime2(6) NULL,
    [PostedAt] datetime2(6) NULL,
    [AvailableAt] datetime2(6) NULL,
    [SpendableAt] datetime2(6) NULL,
    [IsInViolation] bit NOT NULL,
    [ViolationType] int NULL,
    [ViolationDetectedAt] datetime2(6) NULL,
    [IsFrozen] bit NOT NULL,
    [FreezeReason] nvarchar(500) NULL,
    [EscalationTier] int NOT NULL,
    [LickSignature] nvarchar(500) NULL,
    [LickSignedAt] datetime2(6) NULL,
    [StateChainHash] nvarchar(128) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_transactions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ledger_finality.violation_events', 'U') IS NULL
CREATE TABLE [ledger_finality].[violation_events] (
    [Id] uniqueidentifier NOT NULL,
    [TransactionId] uniqueidentifier NOT NULL,
    [ViolationType] int NOT NULL,
    [ViolationCode] nvarchar(50) NOT NULL,
    [Description] nvarchar(2000) NOT NULL,
    [Severity] int NOT NULL,
    [ExpectedState] int NULL,
    [ActualState] int NULL,
    [BreachedSla] nvarchar(50) NULL,
    [SlaDeadline] datetime2(6) NULL,
    [SlaOverage] nvarchar(64) NULL,
    [ResponsibleBankCode] nvarchar(20) NULL,
    [DetectedAt] datetime2(6) NOT NULL,
    [IsAcknowledged] bit NOT NULL,
    [AcknowledgedBy] nvarchar(200) NULL,
    [AcknowledgedAt] datetime2(6) NULL,
    [HasTriggeredAutoEscalation] bit NOT NULL,
    [AutoEscalationTriggeredAt] datetime2(6) NULL,
    [EscalationTierAtViolation] int NOT NULL,
    [HasRegulatorBundle] bit NOT NULL,
    [RegulatorBundleId] uniqueidentifier NULL,
    [EvidenceJson] nvarchar(max) NULL,
    [LickSignature] nvarchar(500) NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [IsResolved] bit NOT NULL,
    [ResolutionDescription] nvarchar(2000) NULL,
    [ResolvedAt] datetime2(6) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_violation_events] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_accounts', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_accounts] (
    [Id] bigint NOT NULL,
    [AccountId] nvarchar(64) NOT NULL,
    [BankName] nvarchar(100) NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [EntityName] nvarchar(200) NOT NULL,
    [AccountToken] nvarchar(64) NOT NULL,
    [AccountType] nvarchar(20) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [Status] nvarchar(20) NOT NULL,
    [SwiftCode] nvarchar(11) NULL,
    [RoutingNumber] nvarchar(50) NULL,
    [IBAN] nvarchar(34) NULL,
    [AccountHolderName] nvarchar(200) NULL,
    [AttorneyName] nvarchar(200) NULL,
    [IsIOLTA] bit NOT NULL,
    [IsTrustAccount] bit NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    CONSTRAINT [PK_mlg_accounts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_case_timeline_events', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_case_timeline_events] (
    [Id] bigint NOT NULL,
    [EventId] nvarchar(64) NOT NULL,
    [CaseId] bigint NOT NULL,
    [EventOrder] int NOT NULL,
    [EventTimeUtc] datetime2(6) NOT NULL,
    [EventType] nvarchar(50) NOT NULL,
    [Source] nvarchar(50) NOT NULL,
    [Description] nvarchar(500) NULL,
    [SourceHash] nvarchar(64) NULL,
    [EventDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_mlg_case_timeline_events] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_cases', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_cases] (
    [Id] bigint NOT NULL,
    [CaseId] nvarchar(64) NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [BankName] nvarchar(100) NOT NULL,
    [AccountToken] nvarchar(64) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [ScenarioType] nvarchar(20) NOT NULL,
    [Severity] int NOT NULL,
    [Status] nvarchar(30) NOT NULL,
    [TransactionId] bigint NULL,
    [UETR] nvarchar(36) NULL,
    [IMAD] nvarchar(22) NULL,
    [OMAD] nvarchar(22) NULL,
    [ACHTraceNumber] nvarchar(15) NULL,
    [MT103Reference] nvarchar(16) NULL,
    [ExplanationSummary] nvarchar(1000) NULL,
    [KeyIdentifiersJson] nvarchar(max) NULL,
    [MatchedConditionsJson] nvarchar(max) NULL,
    [UnmatchedConditionsJson] nvarchar(max) NULL,
    [TimelineJson] nvarchar(max) NULL,
    [CustodyEvidenceJson] nvarchar(max) NULL,
    [RejectionEvidenceJson] nvarchar(max) NULL,
    [MissingNoticeEvidenceJson] nvarchar(max) NULL,
    [BankAskJson] nvarchar(max) NULL,
    [DetectedAt] datetime2(6) NOT NULL,
    [ResolvedAt] datetime2(6) NULL,
    [ResolutionNotes] nvarchar(500) NULL,
    [CaseFolderPath] nvarchar(500) NULL,
    [CaseSummaryPdfPath] nvarchar(500) NULL,
    [EvidenceBundlePath] nvarchar(500) NULL,
    [LICKManifestSignaturesJson] nvarchar(max) NULL,
    [UVVerificationReportJson] nvarchar(max) NULL,
    [OmnivisionChainId] nvarchar(64) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_mlg_cases] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_correlations', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_correlations] (
    [Id] bigint NOT NULL,
    [CorrelationId] nvarchar(64) NOT NULL,
    [SourceTransactionId] bigint NOT NULL,
    [TargetTransactionId] bigint NOT NULL,
    [CorrelationType] nvarchar(30) NOT NULL,
    [ConfidenceScore] decimal(5,4) NOT NULL,
    [MatchExplanation] nvarchar(500) NULL,
    [MatchDetailsJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_mlg_correlations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_credits', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_credits] (
    [Id] bigint NOT NULL,
    [CreditId] nvarchar(64) NOT NULL,
    [TransactionId] bigint NOT NULL,
    [CreditTimeUtc] datetime2(6) NOT NULL,
    [CreditType] nvarchar(30) NOT NULL,
    [Source] nvarchar(50) NOT NULL,
    [RawPayloadHash] nvarchar(64) NOT NULL,
    [RawPayloadLocation] nvarchar(500) NULL,
    [CreditAmount] decimal(18,2) NULL,
    [Currency] nvarchar(3) NULL,
    [IsProvisional] bit NOT NULL,
    [IsSuspense] bit NOT NULL,
    [IsPosted] bit NOT NULL,
    [IsGpiReceived] bit NOT NULL,
    [CreditDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_mlg_credits] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_detection_runs', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_detection_runs] (
    [Id] bigint NOT NULL,
    [RunId] nvarchar(64) NOT NULL,
    [DetectorType] nvarchar(20) NOT NULL,
    [BankCodeFilter] nvarchar(20) NULL,
    [WindowStart] datetime2(6) NOT NULL,
    [WindowEnd] datetime2(6) NOT NULL,
    [Status] nvarchar(20) NOT NULL,
    [TransactionsAnalyzed] int NOT NULL,
    [CasesDetected] int NOT NULL,
    [TotalCasesDetected] int NOT NULL,
    [IOLTALimboCases] int NOT NULL,
    [SilentCreditRejectCases] int NOT NULL,
    [Severity5Count] int NOT NULL,
    [Severity4Count] int NOT NULL,
    [Severity3Count] int NOT NULL,
    [StartedAt] datetime2(6) NOT NULL,
    [CompletedAt] datetime2(6) NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [RunConfigJson] nvarchar(max) NULL,
    [RunSummaryJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_mlg_detection_runs] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_evidence_artifacts', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_evidence_artifacts] (
    [Id] bigint NOT NULL,
    [ArtifactId] nvarchar(64) NOT NULL,
    [CaseId] bigint NOT NULL,
    [ArtifactType] nvarchar(50) NOT NULL,
    [Hash] nvarchar(64) NOT NULL,
    [StoragePointer] nvarchar(500) NOT NULL,
    [LICKSignaturesJson] nvarchar(max) NULL,
    [UVVerificationsJson] nvarchar(max) NULL,
    [OmnivisionTraceId] nvarchar(64) NULL,
    [BlockchainAnchorHash] nvarchar(64) NULL,
    [BlockchainAnchorTxId] nvarchar(200) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    CONSTRAINT [PK_mlg_evidence_artifacts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_ingestion_jobs', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_ingestion_jobs] (
    [Id] bigint NOT NULL,
    [JobId] nvarchar(64) NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [SourceType] nvarchar(30) NOT NULL,
    [SourcePath] nvarchar(500) NOT NULL,
    [Status] nvarchar(20) NOT NULL,
    [RecordsProcessed] int NOT NULL,
    [RecordsFailed] int NOT NULL,
    [RecordsSkipped] int NOT NULL,
    [StartedAt] datetime2(6) NOT NULL,
    [CompletedAt] datetime2(6) NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [JobMetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_mlg_ingestion_jobs] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_notifications', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_notifications] (
    [Id] bigint NOT NULL,
    [NotificationId] nvarchar(64) NOT NULL,
    [TransactionId] bigint NULL,
    [AccountId] bigint NULL,
    [Channel] nvarchar(30) NOT NULL,
    [NotifyTimeUtc] datetime2(6) NOT NULL,
    [NotifyType] nvarchar(30) NOT NULL,
    [EvidencePointer] nvarchar(500) NULL,
    [MessageId] nvarchar(100) NULL,
    [Subject] nvarchar(200) NULL,
    [Sender] nvarchar(100) NULL,
    [Recipient] nvarchar(100) NULL,
    [IsVerified] bit NOT NULL,
    [NotificationDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_mlg_notifications] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_rejections', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_rejections] (
    [Id] bigint NOT NULL,
    [RejectionId] nvarchar(64) NOT NULL,
    [TransactionId] bigint NOT NULL,
    [RejectTimeUtc] datetime2(6) NOT NULL,
    [RejectCode] nvarchar(10) NULL,
    [RejectReason] nvarchar(500) NULL,
    [Source] nvarchar(50) NOT NULL,
    [RawPayloadHash] nvarchar(64) NOT NULL,
    [RawPayloadLocation] nvarchar(500) NULL,
    [RejectionType] nvarchar(30) NULL,
    [RejectionDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_mlg_rejections] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_status_events', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_status_events] (
    [Id] bigint NOT NULL,
    [EventId] nvarchar(64) NOT NULL,
    [TransactionId] bigint NOT NULL,
    [Source] nvarchar(50) NOT NULL,
    [EventType] nvarchar(50) NOT NULL,
    [EventTimeUtc] datetime2(6) NOT NULL,
    [RawPayloadHash] nvarchar(64) NOT NULL,
    [RawPayloadLocation] nvarchar(500) NULL,
    [GpiStatus] nvarchar(100) NULL,
    [BankInternalStatus] nvarchar(100) NULL,
    [EventDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_mlg_status_events] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg_anomaly.mlg_transactions', 'U') IS NULL
CREATE TABLE [mlg_anomaly].[mlg_transactions] (
    [Id] bigint NOT NULL,
    [TransactionId] nvarchar(64) NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [AccountId] bigint NOT NULL,
    [Direction] nvarchar(10) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [ValueDate] datetime2(6) NULL,
    [BookingDate] datetime2(6) NULL,
    [Narrative] nvarchar(500) NULL,
    [CounterpartyName] nvarchar(200) NULL,
    [CounterpartyAccount] nvarchar(64) NULL,
    [CounterpartySwift] nvarchar(11) NULL,
    [ReferenceIdsJson] nvarchar(max) NULL,
    [UETR] nvarchar(36) NULL,
    [IMAD] nvarchar(22) NULL,
    [OMAD] nvarchar(22) NULL,
    [ACHTraceNumber] nvarchar(15) NULL,
    [SEPAEndToEndId] nvarchar(35) NULL,
    [InternalTxnId] nvarchar(64) NULL,
    [MT103Reference] nvarchar(16) NULL,
    [PACS008MsgId] nvarchar(35) NULL,
    [TransactionStatus] nvarchar(50) NULL,
    [IsSettlementRelated] bit NOT NULL,
    [IsTenderRelated] bit NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    CONSTRAINT [PK_mlg_transactions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sentinel.escalation_task', 'U') IS NULL
CREATE TABLE [sentinel].[escalation_task] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [task_type] int NOT NULL,
    [status] int NOT NULL,
    [severity] int NOT NULL,
    [escalation_tier] int NOT NULL,
    [description] nvarchar(2000) NOT NULL,
    [due_by_utc] datetime2(6) NULL,
    [assigned_to] nvarchar(255) NULL,
    [target_entity] nvarchar(255) NULL,
    [target_contact_email] nvarchar(255) NULL,
    [trigger_evidence_id] uniqueidentifier NULL,
    [trigger_expected_evidence_id] uniqueidentifier NULL,
    [incident_pack_id] uniqueidentifier NULL,
    [started_at] datetime2(6) NULL,
    [completed_at] datetime2(6) NULL,
    [completion_notes] nvarchar(2000) NULL,
    [failure_reason] nvarchar(1000) NULL,
    [retry_count] int NOT NULL,
    [max_retries] int NOT NULL,
    [requires_approval] bit NOT NULL,
    [approved_by] nvarchar(255) NULL,
    [approved_at] datetime2(6) NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_escalation_task] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel.expected_evidence', 'U') IS NULL
CREATE TABLE [sentinel].[expected_evidence] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [evidence_type] int NOT NULL,
    [status] int NOT NULL,
    [due_by_utc] datetime2(6) NOT NULL,
    [sla_minutes] int NOT NULL,
    [rail_type] int NOT NULL,
    [sla_profile] nvarchar(100) NOT NULL,
    [observed_evidence_id] uniqueidentifier NULL,
    [observed_at] datetime2(6) NULL,
    [status_updated_at] datetime2(6) NULL,
    [timeout_breach_recorded] bit NOT NULL,
    [timeout_breach_evidence_id] uniqueidentifier NULL,
    [timeout_breach_at] datetime2(6) NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_expected_evidence] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel.external_observation', 'U') IS NULL
CREATE TABLE [sentinel].[external_observation] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [evidence_type] int NOT NULL,
    [source] int NOT NULL,
    [observed_at] datetime2(6) NOT NULL,
    [received_at] datetime2(6) NOT NULL,
    [payload_hash] nvarchar(64) NOT NULL,
    [raw_payload] varbinary(max) NULL,
    [content_type] nvarchar(100) NULL,
    [payload_size_bytes] bigint NOT NULL,
    [external_reference] nvarchar(255) NULL,
    [is_parsed] bit NOT NULL,
    [parsed_data_json] nvarchar(max) NULL,
    [parse_error] nvarchar(1000) NULL,
    [qualifies_for_transition] bit NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [source_ip] nvarchar(45) NULL,
    [user_agent] nvarchar(500) NULL,
    [is_system_generated] bit NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_external_observation] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel.incident_pack', 'U') IS NULL
CREATE TABLE [sentinel].[incident_pack] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [pack_type] nvarchar(50) NOT NULL,
    [escalation_tier] int NOT NULL,
    [generated_at] datetime2(6) NOT NULL,
    [pack_hash] nvarchar(64) NOT NULL,
    [json_content] nvarchar(max) NOT NULL,
    [pdf_content] varbinary(max) NULL,
    [pdf_size_bytes] bigint NULL,
    [pdf_blob_path] nvarchar(500) NULL,
    [transaction_summary] nvarchar(4000) NOT NULL,
    [state_timeline_json] nvarchar(max) NOT NULL,
    [evidence_table_json] nvarchar(max) NOT NULL,
    [missing_evidence_json] nvarchar(max) NOT NULL,
    [factual_ask] nvarchar(2000) NOT NULL,
    [target_entity] nvarchar(255) NULL,
    [target_contact_email] nvarchar(255) NULL,
    [is_sent] bit NOT NULL,
    [sent_at] datetime2(6) NULL,
    [sent_by] nvarchar(255) NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_incident_pack] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel.sentinel_event', 'U') IS NULL
CREATE TABLE [sentinel].[sentinel_event] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NULL,
    [event_type] int NOT NULL,
    [severity] int NOT NULL,
    [occurred_at] datetime2(6) NOT NULL,
    [description] nvarchar(2000) NOT NULL,
    [actor] nvarchar(255) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [evidence_id] uniqueidentifier NULL,
    [state_transition_id] uniqueidentifier NULL,
    [escalation_task_id] uniqueidentifier NULL,
    [kore_id] nvarchar(100) NULL,
    [previous_state] int NULL,
    [new_state] int NULL,
    [escalation_tier] int NULL,
    [event_hash] nvarchar(64) NOT NULL,
    [event_data_json] nvarchar(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_event] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel.sentinel_transaction', 'U') IS NULL
CREATE TABLE [sentinel].[sentinel_transaction] (
    [id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [amount] decimal(20,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [rail_type] int NOT NULL,
    [direction] int NOT NULL,
    [external_primary_reference] nvarchar(255) NULL,
    [uetr] uniqueidentifier NULL,
    [bank_reference] nvarchar(100) NULL,
    [provider_reference] nvarchar(100) NULL,
    [current_state] int NOT NULL,
    [state_version] int NOT NULL,
    [source_vault_id] nvarchar(100) NULL,
    [target_vault_id] nvarchar(100) NULL,
    [sender_institution] nvarchar(255) NULL,
    [sender_bic] nvarchar(11) NULL,
    [receiver_institution] nvarchar(255) NULL,
    [receiver_bic] nvarchar(11) NULL,
    [beneficiary_name] nvarchar(255) NULL,
    [beneficiary_account] nvarchar(100) NULL,
    [originator_name] nvarchar(255) NULL,
    [originator_account] nvarchar(100) NULL,
    [counterparty] nvarchar(255) NULL,
    [value_date] datetime2(6) NULL,
    [remittance_info] nvarchar(1000) NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [escalation_tier] int NOT NULL,
    [is_frozen] bit NOT NULL,
    [freeze_reason] nvarchar(500) NULL,
    [frozen_at] datetime2(6) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_sentinel_transaction] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel.transaction_state_transition', 'U') IS NULL
CREATE TABLE [sentinel].[transaction_state_transition] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [from_state] int NOT NULL,
    [to_state] int NOT NULL,
    [state_version] int NOT NULL,
    [evidence_id] uniqueidentifier NULL,
    [timeout_evidence_id] uniqueidentifier NULL,
    [trigger] nvarchar(100) NOT NULL,
    [actor] nvarchar(255) NOT NULL,
    [transitioned_at] datetime2(6) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [reason] nvarchar(1000) NULL,
    [record_hash] nvarchar(64) NOT NULL,
    [previous_record_hash] nvarchar(64) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_transaction_state_transition] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_internal.divergence_record', 'U') IS NULL
CREATE TABLE [sentinel_internal].[divergence_record] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [intended_state] int NOT NULL,
    [observed_state] int NOT NULL,
    [detected_at] datetime2(6) NOT NULL,
    [duration_seconds] bigint NULL,
    [resolved_at] datetime2(6) NULL,
    [is_active] bit NOT NULL,
    [rail_type] int NOT NULL,
    [counterparty] nvarchar(255) NULL,
    [amount_band] nvarchar(50) NULL,
    [amount] decimal(20,4) NULL,
    [currency] nvarchar(3) NULL,
    [root_cause] nvarchar(1000) NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_divergence_record] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_internal.pattern_tracker', 'U') IS NULL
CREATE TABLE [sentinel_internal].[pattern_tracker] (
    [id] uniqueidentifier NOT NULL,
    [rail_type] int NOT NULL,
    [counterparty] nvarchar(255) NOT NULL,
    [amount_band] nvarchar(50) NOT NULL,
    [pattern_type] nvarchar(100) NOT NULL,
    [occurrence_count] bigint NOT NULL,
    [occurrences_24h] int NOT NULL,
    [occurrences_7d] int NOT NULL,
    [occurrences_30d] int NOT NULL,
    [avg_delay_seconds] float NULL,
    [max_delay_seconds] bigint NULL,
    [min_delay_seconds] bigint NULL,
    [stddev_delay_seconds] float NULL,
    [delay_frequency] float NULL,
    [first_occurrence_at] datetime2(6) NOT NULL,
    [last_occurrence_at] datetime2(6) NOT NULL,
    [is_flagged] bit NOT NULL,
    [flag_reason] nvarchar(500) NULL,
    [flagged_at] datetime2(6) NULL,
    [flag_threshold] float NULL,
    [sample_transaction_ids_json] nvarchar(max) NULL,
    [trend_direction] int NOT NULL,
    [trend_percentage_7d] float NULL,
    [statistics_json] nvarchar(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_pattern_tracker] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_bank_ledger_inferences', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_bank_ledger_inferences] (
    [id] bigint NOT NULL,
    [inference_id] nvarchar(100) NOT NULL,
    [incident_id] bigint NOT NULL,
    [ledger_type] nvarchar(100) NOT NULL,
    [confidence_score] float NOT NULL,
    [basis] nvarchar(500) NULL,
    [evidence_json] nvarchar(max) NULL,
    [inferred_at_utc] datetime2(6) NOT NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_bank_ledger_inferences] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_inbound_escalations', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_inbound_escalations] (
    [id] bigint NOT NULL,
    [escalation_id] nvarchar(100) NOT NULL,
    [incident_id] bigint NOT NULL,
    [level] int NOT NULL,
    [trigger_reason] nvarchar(100) NOT NULL,
    [routing_target] nvarchar(255) NULL,
    [routing_target_name] nvarchar(255) NULL,
    [routing_target_email] nvarchar(255) NULL,
    [notification_channels_json] nvarchar(max) NULL,
    [message_subject] nvarchar(500) NULL,
    [message_body] nvarchar(max) NULL,
    [status] nvarchar(50) NOT NULL,
    [sent_at_utc] datetime2(6) NULL,
    [acknowledged_at_utc] datetime2(6) NULL,
    [acknowledged_by] nvarchar(255) NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    [updated_at_utc] datetime2(6) NULL,
    CONSTRAINT [PK_sentinel_inbound_escalations] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_inbound_evidence', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_inbound_evidence] (
    [id] bigint NOT NULL,
    [evidence_id] nvarchar(100) NOT NULL,
    [incident_id] bigint NOT NULL,
    [evidence_type] nvarchar(50) NOT NULL,
    [description] nvarchar(500) NULL,
    [collected_by] nvarchar(255) NULL,
    [content_json] nvarchar(max) NOT NULL,
    [content_hash] nvarchar(64) NOT NULL,
    [previous_hash] nvarchar(64) NULL,
    [chain_position] int NOT NULL,
    [blob_uri] nvarchar(500) NULL,
    [lick_signature] nvarchar(512) NULL,
    [is_immutable] bit NOT NULL,
    [collected_at_utc] datetime2(6) NOT NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_inbound_evidence] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_inbound_incidents', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_inbound_incidents] (
    [id] bigint NOT NULL,
    [incident_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(34) NOT NULL,
    [uetr] nvarchar(36) NULL,
    [trn] nvarchar(50) NULL,
    [source] nvarchar(50) NOT NULL,
    [amount] decimal(18,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [beneficiary_name] nvarchar(255) NULL,
    [beneficiary_account] nvarchar(50) NULL,
    [beneficiary_iban] nvarchar(34) NULL,
    [beneficiary_bank] nvarchar(255) NULL,
    [beneficiary_bic] nvarchar(11) NULL,
    [bank_brand] nvarchar(50) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [settlement_confirmed] bit NOT NULL,
    [settlement_confirmed_at_utc] datetime2(6) NULL,
    [ledger_posted] bit NOT NULL,
    [ledger_posted_at_utc] datetime2(6) NULL,
    [reject_returned] bit NOT NULL,
    [reject_returned_at_utc] datetime2(6) NULL,
    [freeze_notice_served] bit NOT NULL,
    [freeze_notice_served_at_utc] datetime2(6) NULL,
    [ops_confirmed_received] bit NOT NULL,
    [is_treasury_or_large_value] bit NOT NULL,
    [is_same_bank_treasury] bit NOT NULL,
    [sla_category] nvarchar(50) NULL,
    [is_armed] bit NOT NULL,
    [armed_at_utc] datetime2(6) NULL,
    [sla_due_at_utc] datetime2(6) NULL,
    [sla_minutes] int NULL,
    [is_violation] bit NOT NULL,
    [violation_detected_at_utc] datetime2(6) NULL,
    [escalation_level] int NOT NULL,
    [l1_escalated_at_utc] datetime2(6) NULL,
    [l2_escalated_at_utc] datetime2(6) NULL,
    [regulator_pack_ready] bit NOT NULL,
    [regulator_pack_ready_at_utc] datetime2(6) NULL,
    [inferred_ledger_location] nvarchar(100) NULL,
    [ledger_inference_confidence] float NULL,
    [narrative_change_count] int NOT NULL,
    [contradiction_count] int NOT NULL,
    [raw_payload_json] nvarchar(max) NULL,
    [evidence_chain_head_hash] nvarchar(64) NULL,
    [resolution_type] nvarchar(50) NULL,
    [resolved_at_utc] datetime2(6) NULL,
    [resolution_notes] nvarchar(2000) NULL,
    [occurred_at_utc] datetime2(6) NOT NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    [updated_at_utc] datetime2(6) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_sentinel_inbound_incidents] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_inbound_narratives', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_inbound_narratives] (
    [id] bigint NOT NULL,
    [narrative_id] nvarchar(100) NOT NULL,
    [incident_id] bigint NOT NULL,
    [kore_id] nvarchar(34) NOT NULL,
    [source] nvarchar(50) NOT NULL,
    [actor_name] nvarchar(255) NULL,
    [actor_role] nvarchar(100) NULL,
    [bank_brand] nvarchar(50) NOT NULL,
    [channel] nvarchar(50) NOT NULL,
    [text] nvarchar(max) NOT NULL,
    [normalized_text] nvarchar(max) NOT NULL,
    [text_hash] nvarchar(64) NOT NULL,
    [captured_at_utc] datetime2(6) NOT NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_inbound_narratives] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_inbound_signals', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_inbound_signals] (
    [id] bigint NOT NULL,
    [event_id] nvarchar(100) NOT NULL,
    [source] nvarchar(50) NOT NULL,
    [kore_id] nvarchar(34) NOT NULL,
    [uetr] nvarchar(36) NULL,
    [trn] nvarchar(50) NULL,
    [amount] decimal(18,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [beneficiary_json] nvarchar(max) NULL,
    [signals_json] nvarchar(max) NULL,
    [classification_hints_json] nvarchar(max) NULL,
    [raw_payload] nvarchar(max) NULL,
    [processed] bit NOT NULL,
    [incident_id] bigint NULL,
    [occurred_at_utc] datetime2(6) NOT NULL,
    [received_at_utc] datetime2(6) NOT NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_inbound_signals] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_inbound_transitions', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_inbound_transitions] (
    [id] bigint NOT NULL,
    [incident_id] bigint NOT NULL,
    [from_status] nvarchar(50) NOT NULL,
    [to_status] nvarchar(50) NOT NULL,
    [trigger] nvarchar(100) NULL,
    [triggered_by] nvarchar(255) NULL,
    [notes] nvarchar(2000) NULL,
    [data_hash] nvarchar(64) NULL,
    [transitioned_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_inbound_transitions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_live_fire_actions', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_live_fire_actions] (
    [id] bigint NOT NULL,
    [action_id] nvarchar(100) NOT NULL,
    [incident_id] nvarchar(100) NOT NULL,
    [escalation_level] int NOT NULL,
    [action_type] nvarchar(100) NOT NULL,
    [was_enforced] bit NOT NULL,
    [mode] nvarchar(50) NOT NULL,
    [details] nvarchar(max) NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_live_fire_actions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_live_fire_states', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_live_fire_states] (
    [id] bigint NOT NULL,
    [state_json] nvarchar(max) NOT NULL,
    [updated_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_live_fire_states] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_narrative_changes', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_narrative_changes] (
    [id] bigint NOT NULL,
    [change_id] nvarchar(100) NOT NULL,
    [incident_id] bigint NOT NULL,
    [previous_narrative_id] bigint NOT NULL,
    [current_narrative_id] bigint NOT NULL,
    [change_type] nvarchar(50) NOT NULL,
    [confidence_score] float NOT NULL,
    [lexical_diff] nvarchar(max) NULL,
    [detected_patterns_json] nvarchar(max) NULL,
    [triggered_escalation] bit NOT NULL,
    [detected_at_utc] datetime2(6) NOT NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_narrative_changes] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_regulator_briefings', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_regulator_briefings] (
    [id] bigint NOT NULL,
    [briefing_id] nvarchar(100) NOT NULL,
    [incident_id] bigint NOT NULL,
    [bank_brand] nvarchar(50) NOT NULL,
    [regulator_name] nvarchar(255) NOT NULL,
    [regulator_frameworks] nvarchar(500) NULL,
    [frameworks] nvarchar(500) NULL,
    [briefing_json] nvarchar(max) NOT NULL,
    [briefing_json_blob_uri] nvarchar(500) NULL,
    [briefing_json_hash] nvarchar(64) NOT NULL,
    [pdf_blob_uri] nvarchar(500) NULL,
    [pdf_hash] nvarchar(64) NULL,
    [evidence_chain_head_hash] nvarchar(64) NULL,
    [status] nvarchar(50) NOT NULL,
    [generated_at_utc] datetime2(6) NOT NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_regulator_briefings] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_shadow_mode_detections', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_shadow_mode_detections] (
    [id] bigint NOT NULL,
    [detection_id] nvarchar(100) NOT NULL,
    [criterion_type] nvarchar(100) NOT NULL,
    [incident_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(34) NOT NULL,
    [details_json] nvarchar(max) NULL,
    [detected_at_utc] datetime2(6) NOT NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_shadow_mode_detections] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_shadow_mode_states', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_shadow_mode_states] (
    [id] bigint NOT NULL,
    [config_json] nvarchar(max) NOT NULL,
    [updated_at_utc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sentinel_shadow_mode_states] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_inbound.sentinel_submissions', 'U') IS NULL
CREATE TABLE [sentinel_inbound].[sentinel_submissions] (
    [id] bigint NOT NULL,
    [submission_id] nvarchar(100) NOT NULL,
    [incident_id] bigint NOT NULL,
    [bank_brand] nvarchar(50) NOT NULL,
    [mode] nvarchar(50) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [prepared_at_utc] datetime2(6) NOT NULL,
    [submitted_at_utc] datetime2(6) NULL,
    [human_ack_at_utc] datetime2(6) NULL,
    [human_ack_by] nvarchar(255) NULL,
    [requires_human_ack] bit NOT NULL,
    [email_to] nvarchar(500) NULL,
    [email_cc] nvarchar(500) NULL,
    [kit_blob_uri] nvarchar(500) NULL,
    [kit_sha256] nvarchar(64) NOT NULL,
    [draft_email_blob_uri] nvarchar(500) NULL,
    [draft_email_sha256] nvarchar(64) NULL,
    [regulator_email_to] nvarchar(500) NULL,
    [regulator_email_cc] nvarchar(500) NULL,
    [internal_ops_email_to] nvarchar(500) NULL,
    [internal_compliance_email_to] nvarchar(500) NULL,
    [sent_message_id] nvarchar(255) NULL,
    [webhook_response_json] nvarchar(max) NULL,
    [ticket_id] nvarchar(100) NULL,
    [last_error] nvarchar(2000) NULL,
    [created_at_utc] datetime2(6) NOT NULL,
    [updated_at_utc] datetime2(6) NULL,
    CONSTRAINT [PK_sentinel_submissions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_worker.escalation_event_log', 'U') IS NULL
CREATE TABLE [sentinel_worker].[escalation_event_log] (
    [id] bigint NOT NULL,
    [kore_id] uniqueidentifier NOT NULL,
    [level] int NOT NULL,
    [channel] nvarchar(30) NOT NULL,
    [payload] nvarchar(max) NULL,
    [sent_at] datetime2(6) NOT NULL,
    [result] nvarchar(20) NOT NULL,
    [error] nvarchar(2000) NULL,
    [reference_id] nvarchar(200) NULL,
    [duration_ms] int NULL,
    CONSTRAINT [PK_escalation_event_log] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sentinel_worker.payment_visibility_state', 'U') IS NULL
CREATE TABLE [sentinel_worker].[payment_visibility_state] (
    [id] bigint NOT NULL,
    [kore_id] uniqueidentifier NOT NULL,
    [transfer_id] nvarchar(100) NULL,
    [rail] nvarchar(20) NOT NULL,
    [bank] nvarchar(50) NOT NULL,
    [beneficiary_name] nvarchar(200) NULL,
    [beneficiary_account] nvarchar(50) NULL,
    [amount] decimal(18,2) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [value_date] date NOT NULL,
    [settlement_status] nvarchar(30) NOT NULL,
    [visibility_status] nvarchar(20) NOT NULL,
    [evidence_refs] nvarchar(max) NULL,
    [last_event_at] datetime2(6) NOT NULL,
    [first_settled_at] datetime2(6) NULL,
    [first_credit_confirmed_at] datetime2(6) NULL,
    [visibility_confirmed_at] datetime2(6) NULL,
    [escalation_level] int NOT NULL,
    [next_escalation_at] datetime2(6) NULL,
    [confirmed_by] nvarchar(100) NULL,
    [confirmation_channel] nvarchar(50) NULL,
    [confirmation_note] nvarchar(1000) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_payment_visibility_state] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'sovereign.accreditation_reviews', 'U') IS NULL
CREATE TABLE [sovereign].[accreditation_reviews] (
    [Id] uniqueidentifier NOT NULL,
    [AccreditationId] uniqueidentifier NOT NULL,
    [ReviewType] nvarchar(max) NOT NULL,
    [ReviewDateUtc] datetime2(6) NOT NULL,
    [ReviewerId] nvarchar(max) NOT NULL,
    [ReviewerName] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Recommendation] nvarchar(max) NOT NULL,
    [RecommendedStatus] int NOT NULL,
    [ReviewHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_accreditation_reviews] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.affected_creditors', 'U') IS NULL
CREATE TABLE [sovereign].[affected_creditors] (
    [Id] uniqueidentifier NOT NULL,
    [ResolutionActionId] uniqueidentifier NOT NULL,
    [CreditorId] nvarchar(max) NOT NULL,
    [CreditorName] nvarchar(max) NOT NULL,
    [CreditorType] nvarchar(max) NOT NULL,
    [ClaimAmount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [WaterfallPosition] int NOT NULL,
    [RecoveryAmount] decimal(38,18) NULL,
    [HaircutPercentage] decimal(38,18) NULL,
    [PayoutDateUtc] datetime2(6) NULL,
    CONSTRAINT [PK_affected_creditors] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.agreement_signatures', 'U') IS NULL
CREATE TABLE [sovereign].[agreement_signatures] (
    [Id] uniqueidentifier NOT NULL,
    [AgreementId] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [SignatoryId] nvarchar(max) NOT NULL,
    [SignatoryName] nvarchar(max) NOT NULL,
    [SignatoryTitle] nvarchar(max) NOT NULL,
    [SignedAtUtc] datetime2(6) NOT NULL,
    [SignatureHash] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_agreement_signatures] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.arbitration_courts', 'U') IS NULL
CREATE TABLE [sovereign].[arbitration_courts] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [ChiefArbitratorId] nvarchar(max) NOT NULL,
    [ChiefArbitratorName] nvarchar(max) NOT NULL,
    [ArbitrationRules] nvarchar(max) NOT NULL,
    [ArbitrationRulesHash] nvarchar(max) NOT NULL,
    [ArbitrationRulesVersion] int NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_arbitration_courts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.arbitration_rulings', 'U') IS NULL
CREATE TABLE [sovereign].[arbitration_rulings] (
    [Id] uniqueidentifier NOT NULL,
    [ArbitrationCourtId] uniqueidentifier NOT NULL,
    [DisputeId] uniqueidentifier NOT NULL,
    [RulingNumber] nvarchar(64) NOT NULL,
    [RulingType] nvarchar(max) NOT NULL,
    [IsFinal] bit NOT NULL,
    [IsBinding] bit NOT NULL,
    [Summary] nvarchar(max) NOT NULL,
    [FactualFindings] nvarchar(max) NOT NULL,
    [LegalAnalysis] nvarchar(max) NOT NULL,
    [Decision] nvarchar(max) NOT NULL,
    [Reasoning] nvarchar(max) NOT NULL,
    [DispositionForClaimant] nvarchar(max) NOT NULL,
    [DispositionForRespondent] nvarchar(max) NOT NULL,
    [AwardedAmount] decimal(38,18) NULL,
    [AwardedCurrency] nvarchar(max) NULL,
    [CostsAllocation] nvarchar(max) NULL,
    [IssuedAtUtc] datetime2(6) NOT NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [AppealDeadlineUtc] datetime2(6) NULL,
    [ArbitratorIds] nvarchar(max) NOT NULL,
    [PresidingArbitratorId] uniqueidentifier NOT NULL,
    [IsAppealed] bit NOT NULL,
    [AppealDisputeId] uniqueidentifier NULL,
    [RulingHash] nvarchar(128) NOT NULL,
    [ArbitratorSignatures] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_arbitration_rulings] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.arbitrators', 'U') IS NULL
CREATE TABLE [sovereign].[arbitrators] (
    [Id] uniqueidentifier NOT NULL,
    [ArbitrationCourtId] uniqueidentifier NOT NULL,
    [ArbitratorNumber] nvarchar(64) NOT NULL,
    [PersonId] nvarchar(max) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Qualifications] nvarchar(max) NOT NULL,
    [Specializations] nvarchar(max) NOT NULL,
    [Languages] nvarchar(max) NOT NULL,
    [YearsExperience] int NOT NULL,
    [Biography] nvarchar(max) NOT NULL,
    [AppointedAtUtc] datetime2(6) NOT NULL,
    [TermEndUtc] datetime2(6) NULL,
    [IsActive] bit NOT NULL,
    [IsChiefArbitrator] bit NOT NULL,
    [DisputesAssigned] nvarchar(max) NOT NULL,
    [ArbitratorHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_arbitrators] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.asset_valuations', 'U') IS NULL
CREATE TABLE [sovereign].[asset_valuations] (
    [Id] uniqueidentifier NOT NULL,
    [AssetId] uniqueidentifier NOT NULL,
    [UnitValue] decimal(38,18) NOT NULL,
    [TotalValue] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ValuationSource] nvarchar(max) NOT NULL,
    [ValuationMethod] nvarchar(max) NOT NULL,
    [ValuationDateUtc] datetime2(6) NOT NULL,
    [ValuedBy] nvarchar(max) NOT NULL,
    [ValuationHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_asset_valuations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.audit_authorities', 'U') IS NULL
CREATE TABLE [sovereign].[audit_authorities] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [ChiefAuditorId] nvarchar(max) NOT NULL,
    [ChiefAuditorName] nvarchar(max) NOT NULL,
    [HasUnrestrictedAccess] bit NOT NULL,
    [CannotBeOverridden] bit NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_audit_authorities] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.audit_engagements', 'U') IS NULL
CREATE TABLE [sovereign].[audit_engagements] (
    [Id] uniqueidentifier NOT NULL,
    [AuditAuthorityId] uniqueidentifier NOT NULL,
    [EngagementNumber] nvarchar(64) NOT NULL,
    [AuditType] int NOT NULL,
    [EngagementTitle] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AuditeeId] nvarchar(max) NOT NULL,
    [AuditeeName] nvarchar(max) NOT NULL,
    [AuditeeType] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Objectives] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [PlanningStartUtc] datetime2(6) NOT NULL,
    [FieldworkStartUtc] datetime2(6) NOT NULL,
    [FieldworkEndUtc] datetime2(6) NOT NULL,
    [ReportingDeadlineUtc] datetime2(6) NOT NULL,
    [LeadAuditorId] nvarchar(max) NOT NULL,
    [LeadAuditorName] nvarchar(max) NOT NULL,
    [ReportId] uniqueidentifier NULL,
    [IsCompleted] bit NOT NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [EngagementHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_audit_engagements] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.audit_evidences', 'U') IS NULL
CREATE TABLE [sovereign].[audit_evidences] (
    [Id] uniqueidentifier NOT NULL,
    [EngagementId] uniqueidentifier NOT NULL,
    [EvidenceNumber] nvarchar(64) NOT NULL,
    [EvidenceType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Source] nvarchar(max) NOT NULL,
    [DocumentReference] nvarchar(max) NULL,
    [DocumentHash] nvarchar(max) NULL,
    [StorageLocation] nvarchar(max) NULL,
    [CollectedAtUtc] datetime2(6) NOT NULL,
    [CollectedBy] nvarchar(max) NOT NULL,
    [IsCourtAdmissible] bit NOT NULL,
    [ChainOfCustody] nvarchar(max) NOT NULL,
    [EvidenceHash] nvarchar(128) NOT NULL,
    [PreviousEvidenceHash] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ForensicInvestigationId] uniqueidentifier NULL,
    CONSTRAINT [PK_audit_evidences] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.audit_findings', 'U') IS NULL
CREATE TABLE [sovereign].[audit_findings] (
    [Id] uniqueidentifier NOT NULL,
    [EngagementId] uniqueidentifier NOT NULL,
    [FindingNumber] nvarchar(64) NOT NULL,
    [Category] nvarchar(max) NOT NULL,
    [Severity] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Condition] nvarchar(max) NOT NULL,
    [Criteria] nvarchar(max) NOT NULL,
    [Cause] nvarchar(max) NOT NULL,
    [Effect] nvarchar(max) NOT NULL,
    [Recommendation] nvarchar(max) NOT NULL,
    [ManagementResponse] nvarchar(max) NULL,
    [ManagementResponseDateUtc] datetime2(6) NULL,
    [EvidenceIds] nvarchar(max) NOT NULL,
    [IsRemediated] bit NOT NULL,
    [RemediatedAtUtc] datetime2(6) NULL,
    [RemediationEvidence] nvarchar(max) NULL,
    [FindingHash] nvarchar(128) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_audit_findings] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.audit_reports', 'U') IS NULL
CREATE TABLE [sovereign].[audit_reports] (
    [Id] uniqueidentifier NOT NULL,
    [AuditAuthorityId] uniqueidentifier NOT NULL,
    [EngagementId] uniqueidentifier NOT NULL,
    [ReportNumber] nvarchar(64) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Classification] int NOT NULL,
    [ExecutiveSummary] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Conclusions] nvarchar(max) NOT NULL,
    [Recommendations] nvarchar(max) NOT NULL,
    [Opinion] nvarchar(max) NOT NULL,
    [OpinionType] nvarchar(max) NOT NULL,
    [ReportDateUtc] datetime2(6) NOT NULL,
    [PeriodStartUtc] datetime2(6) NOT NULL,
    [PeriodEndUtc] datetime2(6) NOT NULL,
    [SignedById] nvarchar(max) NOT NULL,
    [SignedByName] nvarchar(max) NOT NULL,
    [SignedAtUtc] datetime2(6) NOT NULL,
    [IsPublished] bit NOT NULL,
    [PublishedAtUtc] datetime2(6) NULL,
    [PublicRepositoryReference] nvarchar(max) NULL,
    [ReportHash] nvarchar(128) NOT NULL,
    [SignatureHash] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_audit_reports] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.audit_team_members', 'U') IS NULL
CREATE TABLE [sovereign].[audit_team_members] (
    [Id] uniqueidentifier NOT NULL,
    [EngagementId] uniqueidentifier NOT NULL,
    [AuditorId] nvarchar(max) NOT NULL,
    [AuditorName] nvarchar(max) NOT NULL,
    [Role] nvarchar(max) NOT NULL,
    [Qualifications] nvarchar(max) NOT NULL,
    [AssignedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_audit_team_members] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.auditor_accreditations', 'U') IS NULL
CREATE TABLE [sovereign].[auditor_accreditations] (
    [Id] uniqueidentifier NOT NULL,
    [StandardsAuthorityId] uniqueidentifier NOT NULL,
    [AccreditationNumber] nvarchar(64) NOT NULL,
    [AuditorId] nvarchar(max) NOT NULL,
    [AuditorName] nvarchar(max) NOT NULL,
    [AuditorType] nvarchar(max) NOT NULL,
    [Organization] nvarchar(max) NOT NULL,
    [AccreditedForStandards] nvarchar(max) NOT NULL,
    [Qualifications] nvarchar(max) NOT NULL,
    [Competencies] nvarchar(max) NOT NULL,
    [ApplicationDateUtc] datetime2(6) NOT NULL,
    [AccreditedDateUtc] datetime2(6) NULL,
    [ExpiryDateUtc] datetime2(6) NULL,
    [Status] int NOT NULL,
    [SuspendedAtUtc] datetime2(6) NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [RevokedAtUtc] datetime2(6) NULL,
    [RevocationReason] nvarchar(max) NULL,
    [AccreditationHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_auditor_accreditations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.beneficial_ownerships', 'U') IS NULL
CREATE TABLE [sovereign].[beneficial_ownerships] (
    [Id] uniqueidentifier NOT NULL,
    [CustodialTrustId] uniqueidentifier NOT NULL,
    [TitleRegistrationId] uniqueidentifier NULL,
    [OwnershipNumber] nvarchar(64) NOT NULL,
    [AssetId] nvarchar(max) NOT NULL,
    [AssetDescription] nvarchar(max) NOT NULL,
    [LegalOwnerId] nvarchar(max) NOT NULL,
    [LegalOwnerName] nvarchar(max) NOT NULL,
    [BeneficialOwnerId] nvarchar(max) NOT NULL,
    [BeneficialOwnerName] nvarchar(max) NOT NULL,
    [BeneficialOwnerType] nvarchar(max) NOT NULL,
    [BeneficialOwnerJurisdiction] nvarchar(max) NOT NULL,
    [OwnershipPercentage] decimal(38,18) NOT NULL,
    [OwnershipBasis] nvarchar(max) NOT NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [TerminationDateUtc] datetime2(6) NULL,
    [IsUltimate] bit NOT NULL,
    [ParentOwnershipId] uniqueidentifier NULL,
    [KycReference] nvarchar(max) NULL,
    [KycVerifiedAtUtc] datetime2(6) NULL,
    [IsActive] bit NOT NULL,
    [OwnershipHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_beneficial_ownerships] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.budget_line_items', 'U') IS NULL
CREATE TABLE [sovereign].[budget_line_items] (
    [Id] uniqueidentifier NOT NULL,
    [BudgetId] uniqueidentifier NOT NULL,
    [LineItemCode] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AllocatedAmount] decimal(38,18) NOT NULL,
    [SpentAmount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ResponsibleParty] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_budget_line_items] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.budget_transfers', 'U') IS NULL
CREATE TABLE [sovereign].[budget_transfers] (
    [Id] uniqueidentifier NOT NULL,
    [SourceBudgetId] uniqueidentifier NOT NULL,
    [DestinationBudgetId] uniqueidentifier NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Justification] nvarchar(max) NOT NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [ApprovedAtUtc] datetime2(6) NOT NULL,
    [ExecutedAtUtc] datetime2(6) NOT NULL,
    [TransferHash] nvarchar(128) NOT NULL,
    CONSTRAINT [PK_budget_transfers] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.budgets', 'U') IS NULL
CREATE TABLE [sovereign].[budgets] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryId] uniqueidentifier NOT NULL,
    [BudgetCode] nvarchar(64) NOT NULL,
    [BudgetName] nvarchar(max) NOT NULL,
    [Category] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AllocatedAmount] decimal(38,18) NOT NULL,
    [SpentAmount] decimal(38,18) NOT NULL,
    [CommittedAmount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [FiscalYearStart] datetime2(6) NOT NULL,
    [FiscalYearEnd] datetime2(6) NOT NULL,
    [ApprovedByProposalId] uniqueidentifier NULL,
    [ApprovedAtUtc] datetime2(6) NOT NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [IsFrozen] bit NOT NULL,
    [FreezeReason] nvarchar(max) NULL,
    [BudgetHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_budgets] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.capital_rules', 'U') IS NULL
CREATE TABLE [sovereign].[capital_rules] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [RuleCode] nvarchar(64) NOT NULL,
    [RuleName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ApplicableTo] nvarchar(max) NOT NULL,
    [MinimumRatio] decimal(38,18) NOT NULL,
    [RatioType] nvarchar(max) NOT NULL,
    [BaselReference] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [SupersededDateUtc] datetime2(6) NULL,
    [RuleHash] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_capital_rules] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.central_banks', 'U') IS NULL
CREATE TABLE [sovereign].[central_banks] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [BaseCurrency] nvarchar(max) NOT NULL,
    [SupportedCurrencies] nvarchar(max) NOT NULL,
    [BaseInterestRate] decimal(38,18) NOT NULL,
    [ReserveRequirement] decimal(38,18) NOT NULL,
    [CapitalAdequacyMinimum] decimal(38,18) NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2(6) NOT NULL,
    [GovernorId] nvarchar(max) NOT NULL,
    [GovernorName] nvarchar(max) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_central_banks] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.certification_audits', 'U') IS NULL
CREATE TABLE [sovereign].[certification_audits] (
    [Id] uniqueidentifier NOT NULL,
    [CertificationId] uniqueidentifier NOT NULL,
    [AuditType] nvarchar(max) NOT NULL,
    [AuditDateUtc] datetime2(6) NOT NULL,
    [AuditorId] nvarchar(max) NOT NULL,
    [AuditorName] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Conclusion] nvarchar(max) NOT NULL,
    [CertificationMaintained] bit NOT NULL,
    [AuditHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_certification_audits] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.certification_conditions', 'U') IS NULL
CREATE TABLE [sovereign].[certification_conditions] (
    [Id] uniqueidentifier NOT NULL,
    [CertificationId] uniqueidentifier NOT NULL,
    [ConditionCode] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [DeadlineUtc] datetime2(6) NULL,
    [IsMet] bit NOT NULL,
    [MetAtUtc] datetime2(6) NULL,
    [Evidence] nvarchar(max) NULL,
    CONSTRAINT [PK_certification_conditions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.certifications', 'U') IS NULL
CREATE TABLE [sovereign].[certifications] (
    [Id] uniqueidentifier NOT NULL,
    [StandardsAuthorityId] uniqueidentifier NOT NULL,
    [StandardId] uniqueidentifier NOT NULL,
    [CertificationNumber] nvarchar(64) NOT NULL,
    [Status] int NOT NULL,
    [CertifiedEntityId] nvarchar(max) NOT NULL,
    [CertifiedEntityName] nvarchar(max) NOT NULL,
    [CertifiedEntityType] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [ApplicationDateUtc] datetime2(6) NOT NULL,
    [AssessmentDateUtc] datetime2(6) NULL,
    [CertificationDateUtc] datetime2(6) NULL,
    [ExpiryDateUtc] datetime2(6) NULL,
    [AssessmentId] uniqueidentifier NULL,
    [AssessorId] nvarchar(max) NOT NULL,
    [AssessorName] nvarchar(max) NOT NULL,
    [SuspendedAtUtc] datetime2(6) NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [RevokedAtUtc] datetime2(6) NULL,
    [RevocationReason] nvarchar(max) NULL,
    [CertificationHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_certifications] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.chamber_members', 'U') IS NULL
CREATE TABLE [sovereign].[chamber_members] (
    [Id] uniqueidentifier NOT NULL,
    [ChamberId] uniqueidentifier NOT NULL,
    [EntityId] nvarchar(128) NOT NULL,
    [EntityName] nvarchar(256) NOT NULL,
    [EntityType] nvarchar(max) NOT NULL,
    [VotingWeight] int NOT NULL,
    [HasVetoRight] bit NOT NULL,
    [IsFoundingMember] bit NOT NULL,
    [JoinedAtUtc] datetime2(6) NOT NULL,
    [SuspendedAtUtc] datetime2(6) NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [RepresentativeId] nvarchar(max) NOT NULL,
    [RepresentativeName] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_chamber_members] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.chamber_votes', 'U') IS NULL
CREATE TABLE [sovereign].[chamber_votes] (
    [Id] uniqueidentifier NOT NULL,
    [ProposalId] uniqueidentifier NOT NULL,
    [ChamberId] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [IsInFavor] bit NOT NULL,
    [IsAbstention] bit NOT NULL,
    [VotingWeight] int NOT NULL,
    [Comments] nvarchar(max) NULL,
    [VotedAtUtc] datetime2(6) NOT NULL,
    [VoteHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(512) NOT NULL,
    [IsVerified] bit NOT NULL,
    [VerifiedAtUtc] datetime2(6) NULL,
    CONSTRAINT [PK_chamber_votes] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.chambers', 'U') IS NULL
CREATE TABLE [sovereign].[chambers] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [Type] int NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [TotalSeats] int NOT NULL,
    [QuorumThreshold] int NOT NULL,
    [SuperMajorityThreshold] decimal(38,18) NOT NULL,
    [IsActive] bit NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_chambers] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.claim_documents', 'U') IS NULL
CREATE TABLE [sovereign].[claim_documents] (
    [Id] uniqueidentifier NOT NULL,
    [ClaimId] uniqueidentifier NOT NULL,
    [DocumentType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [StorageReference] nvarchar(max) NOT NULL,
    [DocumentHash] nvarchar(max) NOT NULL,
    [UploadedAtUtc] datetime2(6) NOT NULL,
    [UploadedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_claim_documents] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.claim_payments', 'U') IS NULL
CREATE TABLE [sovereign].[claim_payments] (
    [Id] uniqueidentifier NOT NULL,
    [ClaimId] uniqueidentifier NOT NULL,
    [PaymentNumber] nvarchar(max) NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [PaymentMethod] nvarchar(max) NOT NULL,
    [PaymentReference] nvarchar(max) NOT NULL,
    [PaidAtUtc] datetime2(6) NOT NULL,
    [PaidBy] nvarchar(max) NOT NULL,
    [FundedFromTier] int NULL,
    [PaymentHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_claim_payments] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.commonwealth_reserves', 'U') IS NULL
CREATE TABLE [sovereign].[commonwealth_reserves] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [TotalReserveValue] decimal(38,18) NOT NULL,
    [ValuationCurrency] nvarchar(max) NOT NULL,
    [LastValuationUtc] datetime2(6) NOT NULL,
    [MinimumReserveRatio] decimal(38,18) NOT NULL,
    [CurrentReserveRatio] decimal(38,18) NOT NULL,
    [LiquidityBackstopLimit] decimal(38,18) NOT NULL,
    [IsActive] bit NOT NULL,
    [CustodianId] nvarchar(max) NOT NULL,
    [CustodianName] nvarchar(max) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_commonwealth_reserves] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.conformity_assessments', 'U') IS NULL
CREATE TABLE [sovereign].[conformity_assessments] (
    [Id] uniqueidentifier NOT NULL,
    [StandardsAuthorityId] uniqueidentifier NOT NULL,
    [StandardId] uniqueidentifier NOT NULL,
    [CertificationId] uniqueidentifier NULL,
    [AssessmentNumber] nvarchar(64) NOT NULL,
    [AssessedEntityId] nvarchar(max) NOT NULL,
    [AssessedEntityName] nvarchar(max) NOT NULL,
    [AssessorId] nvarchar(max) NOT NULL,
    [AssessorName] nvarchar(max) NOT NULL,
    [AssessorAccreditationId] uniqueidentifier NULL,
    [AssessmentDateUtc] datetime2(6) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [OverallConclusion] nvarchar(max) NOT NULL,
    [IsConformant] bit NOT NULL,
    [NonConformities] nvarchar(max) NOT NULL,
    [Observations] nvarchar(max) NOT NULL,
    [AssessmentHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_conformity_assessments] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.constitutional_events', 'U') IS NULL
CREATE TABLE [sovereign].[constitutional_events] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [EventNumber] nvarchar(64) NOT NULL,
    [EventType] int NOT NULL,
    [ViolatedInvariant] int NULL,
    [Description] nvarchar(max) NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [EvidenceHash] nvarchar(max) NOT NULL,
    [DetectedBy] nvarchar(max) NOT NULL,
    [DetectedAtUtc] datetime2(6) NOT NULL,
    [Resolution] nvarchar(max) NULL,
    [ResolvedAtUtc] datetime2(6) NULL,
    [ResolvedBy] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [RequiresEmergencyAction] bit NOT NULL,
    [EventHash] nvarchar(128) NOT NULL,
    [PreviousEventHash] nvarchar(max) NULL,
    CONSTRAINT [PK_constitutional_events] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.correspondent_relationships', 'U') IS NULL
CREATE TABLE [sovereign].[correspondent_relationships] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [RelationshipCode] nvarchar(64) NOT NULL,
    [PrincipalMemberId] uniqueidentifier NOT NULL,
    [CorrespondentMemberId] uniqueidentifier NOT NULL,
    [RelationshipType] nvarchar(max) NOT NULL,
    [ServicesProvided] nvarchar(max) NOT NULL,
    [CurrenciesSupported] nvarchar(max) NOT NULL,
    [NostroAccountNumber] nvarchar(max) NULL,
    [VostroAccountNumber] nvarchar(max) NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [TerminatedAtUtc] datetime2(6) NULL,
    [IsActive] bit NOT NULL,
    [RelationshipHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_correspondent_relationships] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.coverage_conditions', 'U') IS NULL
CREATE TABLE [sovereign].[coverage_conditions] (
    [Id] uniqueidentifier NOT NULL,
    [CoverageId] uniqueidentifier NOT NULL,
    [ConditionCode] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Requirement] nvarchar(max) NOT NULL,
    [IsMandatory] bit NOT NULL,
    CONSTRAINT [PK_coverage_conditions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.custodial_trusts', 'U') IS NULL
CREATE TABLE [sovereign].[custodial_trusts] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [TrusteeId] nvarchar(max) NOT NULL,
    [TrusteeName] nvarchar(max) NOT NULL,
    [TrustDeed] nvarchar(max) NOT NULL,
    [TrustDeedHash] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_custodial_trusts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.default_waterfalls', 'U') IS NULL
CREATE TABLE [sovereign].[default_waterfalls] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [WaterfallCode] nvarchar(64) NOT NULL,
    [WaterfallName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ApplicableTo] nvarchar(max) NOT NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [SupersededDateUtc] datetime2(6) NULL,
    [IsActive] bit NOT NULL,
    [WaterfallHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_default_waterfalls] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.dispute_documents', 'U') IS NULL
CREATE TABLE [sovereign].[dispute_documents] (
    [Id] uniqueidentifier NOT NULL,
    [DisputeId] uniqueidentifier NOT NULL,
    [DocumentNumber] nvarchar(max) NOT NULL,
    [DocumentType] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [SubmittedById] nvarchar(max) NOT NULL,
    [SubmittedByName] nvarchar(max) NOT NULL,
    [SubmittedAtUtc] datetime2(6) NOT NULL,
    [StorageReference] nvarchar(max) NOT NULL,
    [DocumentHash] nvarchar(max) NOT NULL,
    [IsConfidential] bit NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_dispute_documents] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.dispute_hearings', 'U') IS NULL
CREATE TABLE [sovereign].[dispute_hearings] (
    [Id] uniqueidentifier NOT NULL,
    [DisputeId] uniqueidentifier NOT NULL,
    [HearingNumber] nvarchar(max) NOT NULL,
    [HearingType] nvarchar(max) NOT NULL,
    [ScheduledAtUtc] datetime2(6) NOT NULL,
    [DurationMinutes] int NOT NULL,
    [Location] nvarchar(max) NOT NULL,
    [IsVirtual] bit NOT NULL,
    [VirtualMeetingLink] nvarchar(max) NULL,
    [ArbitratorIds] nvarchar(max) NOT NULL,
    [AttendeeIds] nvarchar(max) NOT NULL,
    [IsCompleted] bit NOT NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [TranscriptReference] nvarchar(max) NULL,
    [TranscriptHash] nvarchar(max) NULL,
    [HearingHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_dispute_hearings] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.dispute_submissions', 'U') IS NULL
CREATE TABLE [sovereign].[dispute_submissions] (
    [Id] uniqueidentifier NOT NULL,
    [DisputeId] uniqueidentifier NOT NULL,
    [SubmissionNumber] nvarchar(max) NOT NULL,
    [SubmissionType] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Content] nvarchar(max) NOT NULL,
    [SubmittedById] nvarchar(max) NOT NULL,
    [SubmittedByName] nvarchar(max) NOT NULL,
    [SubmittedByParty] nvarchar(max) NOT NULL,
    [SubmittedAtUtc] datetime2(6) NOT NULL,
    [AttachedDocumentIds] nvarchar(max) NOT NULL,
    [SubmissionHash] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_dispute_submissions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.disputes', 'U') IS NULL
CREATE TABLE [sovereign].[disputes] (
    [Id] uniqueidentifier NOT NULL,
    [ArbitrationCourtId] uniqueidentifier NOT NULL,
    [CaseNumber] nvarchar(64) NOT NULL,
    [Type] int NOT NULL,
    [Status] int NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ClaimSummary] nvarchar(max) NOT NULL,
    [ClaimantId] nvarchar(max) NOT NULL,
    [ClaimantName] nvarchar(max) NOT NULL,
    [ClaimantType] nvarchar(max) NOT NULL,
    [ClaimantCounselId] nvarchar(max) NULL,
    [ClaimantCounselName] nvarchar(max) NULL,
    [RespondentId] nvarchar(max) NOT NULL,
    [RespondentName] nvarchar(max) NOT NULL,
    [RespondentType] nvarchar(max) NOT NULL,
    [RespondentCounselId] nvarchar(max) NULL,
    [RespondentCounselName] nvarchar(max) NULL,
    [ClaimedAmount] decimal(38,18) NULL,
    [ClaimedCurrency] nvarchar(max) NULL,
    [FiledAtUtc] datetime2(6) NOT NULL,
    [AcknowledgedAtUtc] datetime2(6) NULL,
    [ResponseDeadlineUtc] datetime2(6) NULL,
    [ResponseReceivedAtUtc] datetime2(6) NULL,
    [AssignedArbitratorIds] nvarchar(max) NOT NULL,
    [PresidingArbitratorId] uniqueidentifier NULL,
    [RulingId] uniqueidentifier NULL,
    [SettledAtUtc] datetime2(6) NULL,
    [SettlementTerms] nvarchar(max) NULL,
    [DismissedAtUtc] datetime2(6) NULL,
    [DismissalReason] nvarchar(max) NULL,
    [DisputeHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_disputes] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.emergency_frameworks', 'U') IS NULL
CREATE TABLE [sovereign].[emergency_frameworks] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [FrameworkName] nvarchar(256) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [TriggerConditions] nvarchar(max) NOT NULL,
    [AuthorizedActions] nvarchar(max) NOT NULL,
    [RequiredApprovers] nvarchar(max) NOT NULL,
    [MaxDurationDays] int NOT NULL,
    [RequiresChamberRatification] bit NOT NULL,
    [RatificationDeadlineDays] int NOT NULL,
    [IsActive] bit NOT NULL,
    [ActivatedAtUtc] datetime2(6) NULL,
    [ActivatedBy] nvarchar(max) NULL,
    [ActivationReason] nvarchar(max) NULL,
    [DeactivatedAtUtc] datetime2(6) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_emergency_frameworks] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.enforcement_actions', 'U') IS NULL
CREATE TABLE [sovereign].[enforcement_actions] (
    [Id] uniqueidentifier NOT NULL,
    [RulingId] uniqueidentifier NOT NULL,
    [ActionNumber] nvarchar(64) NOT NULL,
    [ActionType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [TargetEntityId] nvarchar(max) NOT NULL,
    [TargetEntityName] nvarchar(max) NOT NULL,
    [InitiatedAtUtc] datetime2(6) NOT NULL,
    [InitiatedBy] nvarchar(max) NOT NULL,
    [ExecutionMethod] nvarchar(max) NULL,
    [ExecutionJurisdiction] nvarchar(max) NULL,
    [IsExecuted] bit NOT NULL,
    [ExecutedAtUtc] datetime2(6) NULL,
    [ExecutionResult] nvarchar(max) NULL,
    [ActionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_enforcement_actions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.forensic_access_requests', 'U') IS NULL
CREATE TABLE [sovereign].[forensic_access_requests] (
    [Id] uniqueidentifier NOT NULL,
    [InvestigationId] uniqueidentifier NOT NULL,
    [RequestNumber] nvarchar(64) NOT NULL,
    [TargetSystem] nvarchar(max) NOT NULL,
    [TargetEntity] nvarchar(max) NOT NULL,
    [DataRequested] nvarchar(max) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [RequestedAtUtc] datetime2(6) NOT NULL,
    [RequestedBy] nvarchar(max) NOT NULL,
    [IsGranted] bit NOT NULL,
    [GrantedAtUtc] datetime2(6) NULL,
    [AccessedAtUtc] datetime2(6) NULL,
    [DataReceivedHash] nvarchar(max) NULL,
    [RequestHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_forensic_access_requests] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.forensic_investigations', 'U') IS NULL
CREATE TABLE [sovereign].[forensic_investigations] (
    [Id] uniqueidentifier NOT NULL,
    [AuditAuthorityId] uniqueidentifier NOT NULL,
    [InvestigationNumber] nvarchar(64) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Allegations] nvarchar(max) NOT NULL,
    [SubjectId] nvarchar(max) NOT NULL,
    [SubjectName] nvarchar(max) NOT NULL,
    [SubjectType] nvarchar(max) NOT NULL,
    [InitiatedAtUtc] datetime2(6) NOT NULL,
    [InitiatedBy] nvarchar(max) NOT NULL,
    [InitiationReason] nvarchar(max) NOT NULL,
    [LeadInvestigatorId] nvarchar(max) NOT NULL,
    [LeadInvestigatorName] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NULL,
    [Conclusions] nvarchar(max) NULL,
    [Recommendations] nvarchar(max) NULL,
    [IsCompleted] bit NOT NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [ReferredToLaw] bit NOT NULL,
    [LawEnforcementReference] nvarchar(max) NULL,
    [ReferredAtUtc] datetime2(6) NULL,
    [InvestigationHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_forensic_investigations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.governance_audits', 'U') IS NULL
CREATE TABLE [sovereign].[governance_audits] (
    [Id] uniqueidentifier NOT NULL,
    [AuditAuthorityId] uniqueidentifier NOT NULL,
    [AuditNumber] nvarchar(64) NOT NULL,
    [InstitutionId] nvarchar(max) NOT NULL,
    [InstitutionName] nvarchar(max) NOT NULL,
    [InstitutionType] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Objectives] nvarchar(max) NOT NULL,
    [AuditPeriodStart] datetime2(6) NOT NULL,
    [AuditPeriodEnd] datetime2(6) NOT NULL,
    [OverallAssessment] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Recommendations] nvarchar(max) NOT NULL,
    [IsCompleted] bit NOT NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [ReportId] uniqueidentifier NULL,
    [AuditHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_governance_audits] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.governance_controls', 'U') IS NULL
CREATE TABLE [sovereign].[governance_controls] (
    [Id] uniqueidentifier NOT NULL,
    [GovernanceAuditId] uniqueidentifier NOT NULL,
    [ControlId] nvarchar(max) NOT NULL,
    [ControlName] nvarchar(max) NOT NULL,
    [ControlCategory] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ExpectedBehavior] nvarchar(max) NOT NULL,
    [ActualBehavior] nvarchar(max) NOT NULL,
    [Assessment] nvarchar(max) NOT NULL,
    [IsEffective] bit NOT NULL,
    [Deficiency] nvarchar(max) NULL,
    [ControlHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_governance_controls] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.governance_proposals', 'U') IS NULL
CREATE TABLE [sovereign].[governance_proposals] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [ProposalNumber] nvarchar(64) NOT NULL,
    [Title] nvarchar(512) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [FullText] nvarchar(max) NOT NULL,
    [ProposalHash] nvarchar(128) NOT NULL,
    [ActionType] int NOT NULL,
    [Status] int NOT NULL,
    [SponsorId] uniqueidentifier NOT NULL,
    [SponsorName] nvarchar(max) NOT NULL,
    [CoSponsorIds] nvarchar(max) NOT NULL,
    [RequiresKingdomApproval] bit NOT NULL,
    [RequiresCountryApproval] bit NOT NULL,
    [RequiresSuperMajority] bit NOT NULL,
    [RequiresUnanimity] bit NOT NULL,
    [SubmittedAtUtc] datetime2(6) NOT NULL,
    [DeliberationStartUtc] datetime2(6) NULL,
    [VotingStartUtc] datetime2(6) NULL,
    [VotingEndUtc] datetime2(6) NULL,
    [EnactedAtUtc] datetime2(6) NULL,
    [ExpiresAtUtc] datetime2(6) NULL,
    [VetoedBy] nvarchar(max) NULL,
    [VetoReason] nvarchar(max) NULL,
    [VetoedAtUtc] datetime2(6) NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_governance_proposals] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.guarantee_events', 'U') IS NULL
CREATE TABLE [sovereign].[guarantee_events] (
    [Id] uniqueidentifier NOT NULL,
    [GuaranteeId] uniqueidentifier NOT NULL,
    [EventType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Amount] decimal(38,18) NULL,
    [EventDateUtc] datetime2(6) NOT NULL,
    [RecordedBy] nvarchar(max) NOT NULL,
    [EventHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_guarantee_events] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.insurance_claims', 'U') IS NULL
CREATE TABLE [sovereign].[insurance_claims] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [CoverageId] uniqueidentifier NOT NULL,
    [ClaimNumber] nvarchar(64) NOT NULL,
    [ClaimantId] nvarchar(max) NOT NULL,
    [ClaimantName] nvarchar(max) NOT NULL,
    [ClaimantType] nvarchar(max) NOT NULL,
    [CoverageType] int NOT NULL,
    [EventDescription] nvarchar(max) NOT NULL,
    [EventDateUtc] datetime2(6) NOT NULL,
    [ClaimedAmount] decimal(38,18) NOT NULL,
    [ApprovedAmount] decimal(38,18) NULL,
    [PaidAmount] decimal(38,18) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ClaimStatus] nvarchar(max) NOT NULL,
    [FiledAtUtc] datetime2(6) NOT NULL,
    [AcknowledgedAtUtc] datetime2(6) NULL,
    [AssessedAtUtc] datetime2(6) NULL,
    [ApprovedAtUtc] datetime2(6) NULL,
    [PaidAtUtc] datetime2(6) NULL,
    [RejectedAtUtc] datetime2(6) NULL,
    [AssessorId] nvarchar(max) NULL,
    [AssessorName] nvarchar(max) NULL,
    [AssessmentNotes] nvarchar(max) NULL,
    [RejectionReason] nvarchar(max) NULL,
    [WaterfallId] uniqueidentifier NULL,
    [ClaimHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_insurance_claims] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.insurance_contributions', 'U') IS NULL
CREATE TABLE [sovereign].[insurance_contributions] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [ContributionNumber] nvarchar(64) NOT NULL,
    [ContributorId] nvarchar(max) NOT NULL,
    [ContributorName] nvarchar(max) NOT NULL,
    [ContributorType] nvarchar(max) NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ContributionType] nvarchar(max) NOT NULL,
    [ContributionPeriod] nvarchar(max) NOT NULL,
    [RiskBasedPremium] decimal(38,18) NULL,
    [FlatPremium] decimal(38,18) NULL,
    [RiskCategory] nvarchar(max) NULL,
    [DueDateUtc] datetime2(6) NOT NULL,
    [PaidAtUtc] datetime2(6) NULL,
    [IsPaid] bit NOT NULL,
    [PaymentReference] nvarchar(max) NULL,
    [ContributionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_insurance_contributions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.insurance_coverages', 'U') IS NULL
CREATE TABLE [sovereign].[insurance_coverages] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [CoverageCode] nvarchar(64) NOT NULL,
    [CoverageName] nvarchar(max) NOT NULL,
    [Type] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [MaximumCoveragePerEntity] decimal(38,18) NOT NULL,
    [MaximumCoveragePerEvent] decimal(38,18) NOT NULL,
    [AggregateLimit] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Deductible] decimal(38,18) NULL,
    [CoInsurancePercentage] decimal(38,18) NULL,
    [EligibleEntities] nvarchar(max) NOT NULL,
    [ExcludedEvents] nvarchar(max) NOT NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [ExpiryDateUtc] datetime2(6) NULL,
    [IsActive] bit NOT NULL,
    [CoverageHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_insurance_coverages] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.license_conditions', 'U') IS NULL
CREATE TABLE [sovereign].[license_conditions] (
    [Id] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NOT NULL,
    [ConditionCode] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ComplianceRequirement] nvarchar(max) NOT NULL,
    [DeadlineUtc] datetime2(6) NULL,
    [IsMet] bit NOT NULL,
    [MetAtUtc] datetime2(6) NULL,
    [Evidence] nvarchar(max) NULL,
    CONSTRAINT [PK_license_conditions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.license_reviews', 'U') IS NULL
CREATE TABLE [sovereign].[license_reviews] (
    [Id] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NOT NULL,
    [ReviewType] nvarchar(max) NOT NULL,
    [ReviewDateUtc] datetime2(6) NOT NULL,
    [ReviewerId] nvarchar(max) NOT NULL,
    [ReviewerName] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Recommendations] nvarchar(max) NOT NULL,
    [RecommendedStatus] int NOT NULL,
    [ReviewHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_license_reviews] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.licenses', 'U') IS NULL
CREATE TABLE [sovereign].[licenses] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [LicenseNumber] nvarchar(64) NOT NULL,
    [Type] int NOT NULL,
    [Status] int NOT NULL,
    [LicenseeId] nvarchar(max) NOT NULL,
    [LicenseeName] nvarchar(max) NOT NULL,
    [LicenseeLegalEntityId] nvarchar(max) NOT NULL,
    [LicenseeJurisdiction] nvarchar(max) NOT NULL,
    [AuthorizedActivities] nvarchar(max) NOT NULL,
    [Restrictions] nvarchar(max) NOT NULL,
    [MinimumCapital] decimal(38,18) NULL,
    [MaximumExposure] decimal(38,18) NULL,
    [ApplicationDateUtc] datetime2(6) NOT NULL,
    [GrantedDateUtc] datetime2(6) NULL,
    [EffectiveDateUtc] datetime2(6) NULL,
    [ExpiryDateUtc] datetime2(6) NULL,
    [SuspendedDateUtc] datetime2(6) NULL,
    [RevokedDateUtc] datetime2(6) NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [RevocationReason] nvarchar(max) NULL,
    [LicenseHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_licenses] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.liquidity_backstop_drawdowns', 'U') IS NULL
CREATE TABLE [sovereign].[liquidity_backstop_drawdowns] (
    [Id] uniqueidentifier NOT NULL,
    [ReserveId] uniqueidentifier NOT NULL,
    [DrawdownNumber] nvarchar(64) NOT NULL,
    [RequestorId] nvarchar(max) NOT NULL,
    [RequestorName] nvarchar(max) NOT NULL,
    [RequestedAmount] decimal(38,18) NOT NULL,
    [ApprovedAmount] decimal(38,18) NOT NULL,
    [DisbursedAmount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [Justification] nvarchar(max) NOT NULL,
    [RequestedAtUtc] datetime2(6) NOT NULL,
    [ApprovedAtUtc] datetime2(6) NULL,
    [DisbursedAtUtc] datetime2(6) NULL,
    [RepaidAtUtc] datetime2(6) NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [RejectionReason] nvarchar(max) NULL,
    [RepaidAmount] decimal(38,18) NULL,
    [InterestPaid] decimal(38,18) NULL,
    [IsEmergency] bit NOT NULL,
    [RequiresDaoApproval] bit NOT NULL,
    [DaoProposalId] uniqueidentifier NULL,
    [DrawdownHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_liquidity_backstop_drawdowns] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.lolr_drawdowns', 'U') IS NULL
CREATE TABLE [sovereign].[lolr_drawdowns] (
    [Id] uniqueidentifier NOT NULL,
    [FacilityId] uniqueidentifier NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [DrawdownDateUtc] datetime2(6) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [DrawdownHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_lolr_drawdowns] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.lolr_facilities', 'U') IS NULL
CREATE TABLE [sovereign].[lolr_facilities] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NOT NULL,
    [FacilityNumber] nvarchar(64) NOT NULL,
    [BorrowerId] nvarchar(max) NOT NULL,
    [BorrowerName] nvarchar(max) NOT NULL,
    [FacilityAmount] decimal(38,18) NOT NULL,
    [DrawnAmount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [InterestRate] decimal(38,18) NOT NULL,
    [PenaltyRate] decimal(38,18) NOT NULL,
    [CollateralDescription] nvarchar(max) NOT NULL,
    [CollateralValue] decimal(38,18) NOT NULL,
    [HaircutPercentage] decimal(38,18) NOT NULL,
    [GrantedAtUtc] datetime2(6) NOT NULL,
    [MaturityDateUtc] datetime2(6) NOT NULL,
    [RepaidAtUtc] datetime2(6) NULL,
    [IsEmergency] bit NOT NULL,
    [Justification] nvarchar(max) NOT NULL,
    [FacilityHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_lolr_facilities] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.lolr_repayments', 'U') IS NULL
CREATE TABLE [sovereign].[lolr_repayments] (
    [Id] uniqueidentifier NOT NULL,
    [FacilityId] uniqueidentifier NOT NULL,
    [PrincipalAmount] decimal(38,18) NOT NULL,
    [InterestAmount] decimal(38,18) NOT NULL,
    [PenaltyAmount] decimal(38,18) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [RepaymentDateUtc] datetime2(6) NOT NULL,
    [RepaymentHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_lolr_repayments] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.member_accounts', 'U') IS NULL
CREATE TABLE [sovereign].[member_accounts] (
    [Id] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [AccountType] nvarchar(max) NOT NULL,
    [AccountNumber] nvarchar(max) NOT NULL,
    [AccountName] nvarchar(max) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Iban] nvarchar(max) NULL,
    [SwiftCode] nvarchar(max) NULL,
    [BranchCode] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_member_accounts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.member_contacts', 'U') IS NULL
CREATE TABLE [sovereign].[member_contacts] (
    [Id] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [ContactType] nvarchar(max) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Email] nvarchar(max) NOT NULL,
    [Phone] nvarchar(max) NULL,
    [IsPrimary] bit NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_member_contacts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.monetary_policy_decisions', 'U') IS NULL
CREATE TABLE [sovereign].[monetary_policy_decisions] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [DecisionNumber] nvarchar(64) NOT NULL,
    [PolicyType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Rationale] nvarchar(max) NOT NULL,
    [PreviousRate] decimal(38,18) NULL,
    [NewRate] decimal(38,18) NULL,
    [RateType] nvarchar(max) NULL,
    [DecisionDateUtc] datetime2(6) NOT NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [VotingMembers] nvarchar(max) NOT NULL,
    [VotesInFavor] int NOT NULL,
    [VotesAgainst] int NOT NULL,
    [Abstentions] int NOT NULL,
    [DecisionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_monetary_policy_decisions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.network_agreements', 'U') IS NULL
CREATE TABLE [sovereign].[network_agreements] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [AgreementNumber] nvarchar(64) NOT NULL,
    [AgreementType] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [PartyMemberIds] nvarchar(max) NOT NULL,
    [Terms] nvarchar(max) NOT NULL,
    [TermsHash] nvarchar(max) NOT NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [ExpiryDateUtc] datetime2(6) NULL,
    [IsActive] bit NOT NULL,
    [TerminatedAtUtc] datetime2(6) NULL,
    [TerminationReason] nvarchar(max) NULL,
    [AgreementHash] nvarchar(128) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_network_agreements] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.network_members', 'U') IS NULL
CREATE TABLE [sovereign].[network_members] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [MemberCode] nvarchar(64) NOT NULL,
    [MemberType] int NOT NULL,
    [InstitutionId] nvarchar(max) NOT NULL,
    [InstitutionName] nvarchar(max) NOT NULL,
    [InstitutionType] nvarchar(max) NOT NULL,
    [SwiftCode] nvarchar(max) NOT NULL,
    [Bic] nvarchar(max) NULL,
    [Jurisdiction] nvarchar(max) NOT NULL,
    [LicenseId] uniqueidentifier NULL,
    [LicenseNumber] nvarchar(max) NOT NULL,
    [TotalAssets] decimal(38,18) NULL,
    [TotalDeposits] decimal(38,18) NULL,
    [AssetCurrency] nvarchar(max) NULL,
    [ServicesProvided] nvarchar(max) NOT NULL,
    [CurrenciesSupported] nvarchar(max) NOT NULL,
    [JoinedAtUtc] datetime2(6) NOT NULL,
    [SuspendedAtUtc] datetime2(6) NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [TerminatedAtUtc] datetime2(6) NULL,
    [TerminationReason] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [MemberHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_network_members] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.network_services', 'U') IS NULL
CREATE TABLE [sovereign].[network_services] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [ServiceCode] nvarchar(64) NOT NULL,
    [ServiceName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ServiceType] nvarchar(max) NOT NULL,
    [SupportedCurrencies] nvarchar(max) NOT NULL,
    [SupportedCountries] nvarchar(max) NOT NULL,
    [MinimumAmount] decimal(38,18) NULL,
    [MaximumAmount] decimal(38,18) NULL,
    [AmountCurrency] nvarchar(max) NULL,
    [FeeStructure] nvarchar(max) NULL,
    [FlatFee] decimal(38,18) NULL,
    [PercentageFee] decimal(38,18) NULL,
    [ProcessingTime] nvarchar(max) NULL,
    [CutoffTime] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [ServiceHash] nvarchar(128) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_network_services] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.network_settlements', 'U') IS NULL
CREATE TABLE [sovereign].[network_settlements] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [SettlementNumber] nvarchar(64) NOT NULL,
    [SettlementType] nvarchar(max) NOT NULL,
    [SettlementCycle] nvarchar(max) NOT NULL,
    [SettlementDateUtc] datetime2(6) NOT NULL,
    [CutoffDateUtc] datetime2(6) NOT NULL,
    [TotalGrossValue] decimal(38,18) NOT NULL,
    [TotalNetValue] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [SettlementStatus] nvarchar(max) NOT NULL,
    [InitiatedAtUtc] datetime2(6) NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [FailedAtUtc] datetime2(6) NULL,
    [FailureReason] nvarchar(max) NULL,
    [SettlementHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_network_settlements] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.oversight_appointments', 'U') IS NULL
CREATE TABLE [sovereign].[oversight_appointments] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [ProposalId] uniqueidentifier NOT NULL,
    [Position] nvarchar(256) NOT NULL,
    [Authority] nvarchar(max) NOT NULL,
    [AppointeeId] nvarchar(max) NOT NULL,
    [AppointeeName] nvarchar(max) NOT NULL,
    [AppointedAtUtc] datetime2(6) NOT NULL,
    [TermStartUtc] datetime2(6) NOT NULL,
    [TermEndUtc] datetime2(6) NOT NULL,
    [IsActive] bit NOT NULL,
    [RemovedAtUtc] datetime2(6) NULL,
    [RemovalReason] nvarchar(max) NULL,
    [AppointmentHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_oversight_appointments] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.payout_automation_rules', 'U') IS NULL
CREATE TABLE [sovereign].[payout_automation_rules] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [RuleCode] nvarchar(64) NOT NULL,
    [RuleName] nvarchar(max) NOT NULL,
    [CoverageType] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AutoApprovalThreshold] decimal(38,18) NULL,
    [Currency] nvarchar(max) NULL,
    [MaxProcessingDays] int NULL,
    [RequiresDualApproval] bit NOT NULL,
    [TriggerConditions] nvarchar(max) NOT NULL,
    [PayoutCalculation] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [RuleHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_payout_automation_rules] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.peoples_bank_networks', 'U') IS NULL
CREATE TABLE [sovereign].[peoples_bank_networks] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [NetworkCharter] nvarchar(max) NOT NULL,
    [NetworkCharterHash] nvarchar(max) NOT NULL,
    [CharterVersion] int NOT NULL,
    [TotalNetworkAssets] decimal(38,18) NOT NULL,
    [TotalNetworkDeposits] decimal(38,18) NOT NULL,
    [BaseCurrency] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [NetworkDirectorId] nvarchar(max) NOT NULL,
    [NetworkDirectorName] nvarchar(max) NOT NULL,
    [EstablishedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_peoples_bank_networks] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.proof_of_reserves', 'U') IS NULL
CREATE TABLE [sovereign].[proof_of_reserves] (
    [Id] uniqueidentifier NOT NULL,
    [ReserveId] uniqueidentifier NOT NULL,
    [AttestationNumber] nvarchar(64) NOT NULL,
    [Status] int NOT NULL,
    [TotalAssetsValue] decimal(38,18) NOT NULL,
    [TotalLiabilitiesValue] decimal(38,18) NOT NULL,
    [NetReserveValue] decimal(38,18) NOT NULL,
    [ValuationCurrency] nvarchar(max) NOT NULL,
    [AttestationDateUtc] datetime2(6) NOT NULL,
    [CutoffDateUtc] datetime2(6) NOT NULL,
    [AuditorId] nvarchar(max) NOT NULL,
    [AuditorName] nvarchar(max) NOT NULL,
    [AuditorLicense] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Discrepancies] nvarchar(max) NULL,
    [MerkleRoot] nvarchar(128) NOT NULL,
    [AttestationHash] nvarchar(128) NOT NULL,
    [AuditorSignature] nvarchar(max) NOT NULL,
    [IsPublished] bit NOT NULL,
    [PublishedAtUtc] datetime2(6) NULL,
    [PublicRepositoryReference] nvarchar(max) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_proof_of_reserves] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.proof_of_reserves_asset_lines', 'U') IS NULL
CREATE TABLE [sovereign].[proof_of_reserves_asset_lines] (
    [Id] uniqueidentifier NOT NULL,
    [ProofOfReservesId] uniqueidentifier NOT NULL,
    [AssetId] uniqueidentifier NOT NULL,
    [AssetCode] nvarchar(max) NOT NULL,
    [AssetType] int NOT NULL,
    [ReportedValue] decimal(38,18) NOT NULL,
    [VerifiedValue] decimal(38,18) NOT NULL,
    [Discrepancy] decimal(38,18) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsVerified] bit NOT NULL,
    [VerificationNotes] nvarchar(max) NULL,
    [LineHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_proof_of_reserves_asset_lines] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.proposal_amendments', 'U') IS NULL
CREATE TABLE [sovereign].[proposal_amendments] (
    [Id] uniqueidentifier NOT NULL,
    [ProposalId] uniqueidentifier NOT NULL,
    [AmendmentNumber] nvarchar(64) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AmendmentText] nvarchar(max) NOT NULL,
    [SponsorId] uniqueidentifier NOT NULL,
    [Status] int NOT NULL,
    [SubmittedAtUtc] datetime2(6) NOT NULL,
    [ApprovedAtUtc] datetime2(6) NULL,
    [AmendmentHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_proposal_amendments] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.rebalancing_trades', 'U') IS NULL
CREATE TABLE [sovereign].[rebalancing_trades] (
    [Id] uniqueidentifier NOT NULL,
    [RebalancingId] uniqueidentifier NOT NULL,
    [TradeType] nvarchar(max) NOT NULL,
    [SellAssetId] uniqueidentifier NULL,
    [BuyAssetId] uniqueidentifier NULL,
    [SellQuantity] decimal(38,18) NOT NULL,
    [BuyQuantity] decimal(38,18) NOT NULL,
    [ExecutionPrice] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ExecutedAtUtc] datetime2(6) NOT NULL,
    [TradeHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_rebalancing_trades] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.rehypothecation_controls', 'U') IS NULL
CREATE TABLE [sovereign].[rehypothecation_controls] (
    [Id] uniqueidentifier NOT NULL,
    [CustodialTrustId] uniqueidentifier NOT NULL,
    [TitleRegistrationId] uniqueidentifier NULL,
    [ControlNumber] nvarchar(64) NOT NULL,
    [AssetId] nvarchar(max) NOT NULL,
    [AssetDescription] nvarchar(max) NOT NULL,
    [OwnerId] nvarchar(max) NOT NULL,
    [OwnerName] nvarchar(max) NOT NULL,
    [Status] int NOT NULL,
    [RehypothecationAllowed] bit NOT NULL,
    [RehypothecationLimit] decimal(38,18) NULL,
    [RehypothecationCurrency] nvarchar(max) NULL,
    [CurrentRehypothecatedAmount] decimal(38,18) NULL,
    [ConsentReference] nvarchar(max) NULL,
    [ConsentDateUtc] datetime2(6) NULL,
    [ConsentedBy] nvarchar(max) NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [ExpiryDateUtc] datetime2(6) NULL,
    [IsActive] bit NOT NULL,
    [ControlHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_rehypothecation_controls] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.rehypothecation_events', 'U') IS NULL
CREATE TABLE [sovereign].[rehypothecation_events] (
    [Id] uniqueidentifier NOT NULL,
    [RehypothecationControlId] uniqueidentifier NOT NULL,
    [EventType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Amount] decimal(38,18) NULL,
    [Currency] nvarchar(max) NULL,
    [CounterpartyId] nvarchar(max) NULL,
    [CounterpartyName] nvarchar(max) NULL,
    [EventDateUtc] datetime2(6) NOT NULL,
    [RecordedBy] nvarchar(max) NOT NULL,
    [EventHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_rehypothecation_events] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.requirement_assessments', 'U') IS NULL
CREATE TABLE [sovereign].[requirement_assessments] (
    [Id] uniqueidentifier NOT NULL,
    [ConformityAssessmentId] uniqueidentifier NOT NULL,
    [RequirementId] uniqueidentifier NOT NULL,
    [RequirementCode] nvarchar(max) NOT NULL,
    [IsConformant] bit NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [NonConformityDetails] nvarchar(max) NULL,
    [CorrectiveAction] nvarchar(max) NULL,
    [AssessmentHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_requirement_assessments] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.reserve_allocations', 'U') IS NULL
CREATE TABLE [sovereign].[reserve_allocations] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryId] uniqueidentifier NOT NULL,
    [AllocationCode] nvarchar(64) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AllocatedAmount] decimal(38,18) NOT NULL,
    [UtilizedAmount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [DestinationEntityId] nvarchar(max) NOT NULL,
    [DestinationEntityName] nvarchar(max) NOT NULL,
    [AllocatedAtUtc] datetime2(6) NOT NULL,
    [ExpiresAtUtc] datetime2(6) NULL,
    [ApprovedByProposalId] uniqueidentifier NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [IsRevoked] bit NOT NULL,
    [RevocationReason] nvarchar(max) NULL,
    [AllocationHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_reserve_allocations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.reserve_assets', 'U') IS NULL
CREATE TABLE [sovereign].[reserve_assets] (
    [Id] uniqueidentifier NOT NULL,
    [ReserveId] uniqueidentifier NOT NULL,
    [AssetCode] nvarchar(64) NOT NULL,
    [AssetName] nvarchar(max) NOT NULL,
    [AssetType] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Quantity] decimal(38,18) NOT NULL,
    [Unit] nvarchar(max) NOT NULL,
    [UnitValue] decimal(38,18) NOT NULL,
    [TotalValue] decimal(38,18) NOT NULL,
    [ValuationCurrency] nvarchar(max) NOT NULL,
    [Isin] nvarchar(max) NULL,
    [Cusip] nvarchar(max) NULL,
    [BlockchainAddress] nvarchar(max) NULL,
    [BlockchainNetwork] nvarchar(max) NULL,
    [CustodianId] nvarchar(max) NOT NULL,
    [CustodianName] nvarchar(max) NOT NULL,
    [CustodianAccountReference] nvarchar(max) NOT NULL,
    [Location] nvarchar(max) NOT NULL,
    [Jurisdiction] nvarchar(max) NOT NULL,
    [AcquiredAtUtc] datetime2(6) NOT NULL,
    [AcquisitionCost] decimal(38,18) NOT NULL,
    [AcquisitionCurrency] nvarchar(max) NOT NULL,
    [LastValuationUtc] datetime2(6) NOT NULL,
    [ValuationSource] nvarchar(max) NOT NULL,
    [IsEncumbered] bit NOT NULL,
    [EncumbranceDetails] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [DisposedAtUtc] datetime2(6) NULL,
    [DisposalReason] nvarchar(max) NULL,
    [AssetHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_reserve_assets] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.reserve_rebalancings', 'U') IS NULL
CREATE TABLE [sovereign].[reserve_rebalancings] (
    [Id] uniqueidentifier NOT NULL,
    [ReserveId] uniqueidentifier NOT NULL,
    [RebalancingNumber] nvarchar(64) NOT NULL,
    [Reason] nvarchar(max) NOT NULL,
    [Strategy] nvarchar(max) NOT NULL,
    [PlannedDateUtc] datetime2(6) NOT NULL,
    [ExecutedAtUtc] datetime2(6) NULL,
    [TotalValueBefore] decimal(38,18) NOT NULL,
    [TotalValueAfter] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [ExecutedBy] nvarchar(max) NOT NULL,
    [RebalancingHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_reserve_rebalancings] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.resolution_actions', 'U') IS NULL
CREATE TABLE [sovereign].[resolution_actions] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NOT NULL,
    [ActionNumber] nvarchar(64) NOT NULL,
    [ActionType] int NOT NULL,
    [TargetEntityId] nvarchar(max) NOT NULL,
    [TargetEntityName] nvarchar(max) NOT NULL,
    [TriggerEvent] nvarchar(max) NOT NULL,
    [Justification] nvarchar(max) NOT NULL,
    [ResolutionPlan] nvarchar(max) NOT NULL,
    [EstimatedLoss] decimal(38,18) NULL,
    [RecoveryEstimate] decimal(38,18) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [InitiatedAtUtc] datetime2(6) NOT NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [ResolutionAuthorityId] nvarchar(max) NOT NULL,
    [ResolutionAuthorityName] nvarchar(max) NOT NULL,
    [ActionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_resolution_actions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.resolution_milestones', 'U') IS NULL
CREATE TABLE [sovereign].[resolution_milestones] (
    [Id] uniqueidentifier NOT NULL,
    [ResolutionActionId] uniqueidentifier NOT NULL,
    [MilestoneName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [PlannedDateUtc] datetime2(6) NOT NULL,
    [ActualDateUtc] datetime2(6) NULL,
    [IsCompleted] bit NOT NULL,
    [CompletionEvidence] nvarchar(max) NULL,
    CONSTRAINT [PK_resolution_milestones] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.ruling_orders', 'U') IS NULL
CREATE TABLE [sovereign].[ruling_orders] (
    [Id] uniqueidentifier NOT NULL,
    [RulingId] uniqueidentifier NOT NULL,
    [OrderNumber] int NOT NULL,
    [OrderType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ObligorId] nvarchar(max) NOT NULL,
    [ObligorName] nvarchar(max) NOT NULL,
    [ComplianceDeadlineUtc] datetime2(6) NULL,
    [IsComplied] bit NOT NULL,
    [CompliedAtUtc] datetime2(6) NULL,
    [ComplianceEvidence] nvarchar(max) NULL,
    [OrderHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_ruling_orders] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.settlement_instructions', 'U') IS NULL
CREATE TABLE [sovereign].[settlement_instructions] (
    [Id] uniqueidentifier NOT NULL,
    [SettlementId] uniqueidentifier NOT NULL,
    [InstructionNumber] nvarchar(max) NOT NULL,
    [PayerMemberId] uniqueidentifier NOT NULL,
    [PayeeMemberId] uniqueidentifier NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [PaymentMethod] nvarchar(max) NOT NULL,
    [PaymentReference] nvarchar(max) NULL,
    [InstructionStatus] nvarchar(max) NOT NULL,
    [ExecutedAtUtc] datetime2(6) NULL,
    [InstructionHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_settlement_instructions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.settlement_positions', 'U') IS NULL
CREATE TABLE [sovereign].[settlement_positions] (
    [Id] uniqueidentifier NOT NULL,
    [SettlementId] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [MemberCode] nvarchar(max) NOT NULL,
    [GrossPayable] decimal(38,18) NOT NULL,
    [GrossReceivable] decimal(38,18) NOT NULL,
    [NetPosition] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsSettled] bit NOT NULL,
    [SettledAtUtc] datetime2(6) NULL,
    [PositionHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_settlement_positions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.sovereign_daos', 'U') IS NULL
CREATE TABLE [sovereign].[sovereign_daos] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [ConstitutionHash] nvarchar(128) NOT NULL,
    [ConstitutionVersion] int NOT NULL,
    [FoundedAtUtc] datetime2(6) NOT NULL,
    [IsActive] bit NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    [ModifiedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_sovereign_daos] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.sovereign_guarantees', 'U') IS NULL
CREATE TABLE [sovereign].[sovereign_guarantees] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryId] uniqueidentifier NOT NULL,
    [GuaranteeNumber] nvarchar(64) NOT NULL,
    [Type] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [BeneficiaryId] nvarchar(max) NOT NULL,
    [BeneficiaryName] nvarchar(max) NOT NULL,
    [ObligorId] nvarchar(max) NOT NULL,
    [ObligorName] nvarchar(max) NOT NULL,
    [GuaranteeAmount] decimal(38,18) NOT NULL,
    [MaximumLiability] decimal(38,18) NULL,
    [CoveragePercentage] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [UnderlyingObligation] nvarchar(max) NOT NULL,
    [UnderlyingObligationReference] nvarchar(max) NULL,
    [IssuedAtUtc] datetime2(6) NOT NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [ExpiryDateUtc] datetime2(6) NOT NULL,
    [IsActive] bit NOT NULL,
    [IsCalled] bit NOT NULL,
    [CalledAtUtc] datetime2(6) NULL,
    [CalledAmount] decimal(38,18) NULL,
    [PaidAmount] decimal(38,18) NULL,
    [PaidAtUtc] datetime2(6) NULL,
    [ApprovedByProposalId] uniqueidentifier NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [GuaranteeHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sovereign_guarantees] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.sovereign_treasuries', 'U') IS NULL
CREATE TABLE [sovereign].[sovereign_treasuries] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [TotalBudget] decimal(38,18) NOT NULL,
    [AllocatedBudget] decimal(38,18) NOT NULL,
    [AvailableBudget] decimal(38,18) NOT NULL,
    [BaseCurrency] nvarchar(max) NOT NULL,
    [TreasuryCeiling] decimal(38,18) NOT NULL,
    [CurrentDebt] decimal(38,18) NOT NULL,
    [DebtCeiling] decimal(38,18) NOT NULL,
    [IsActive] bit NOT NULL,
    [TreasurerSecretaryId] nvarchar(max) NOT NULL,
    [TreasurerSecretaryName] nvarchar(max) NOT NULL,
    [FiscalYearStart] datetime2(6) NOT NULL,
    [FiscalYearEnd] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_sovereign_treasuries] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.standard_requirements', 'U') IS NULL
CREATE TABLE [sovereign].[standard_requirements] (
    [Id] uniqueidentifier NOT NULL,
    [StandardId] uniqueidentifier NOT NULL,
    [RequirementCode] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Criteria] nvarchar(max) NOT NULL,
    [EvidenceRequired] nvarchar(max) NOT NULL,
    [IsMandatory] bit NOT NULL,
    [SortOrder] int NOT NULL,
    [RequirementHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_standard_requirements] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.standards', 'U') IS NULL
CREATE TABLE [sovereign].[standards] (
    [Id] uniqueidentifier NOT NULL,
    [StandardsAuthorityId] uniqueidentifier NOT NULL,
    [StandardCode] nvarchar(64) NOT NULL,
    [StandardName] nvarchar(max) NOT NULL,
    [Type] int NOT NULL,
    [Version] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Objectives] nvarchar(max) NOT NULL,
    [FullText] nvarchar(max) NOT NULL,
    [TextHash] nvarchar(max) NOT NULL,
    [ExternalReference] nvarchar(max) NULL,
    [IsoReference] nvarchar(max) NULL,
    [BaselReference] nvarchar(max) NULL,
    [PublishedAtUtc] datetime2(6) NOT NULL,
    [EffectiveDateUtc] datetime2(6) NOT NULL,
    [SupersededDateUtc] datetime2(6) NULL,
    [SupersededById] uniqueidentifier NULL,
    [IsMandatory] bit NOT NULL,
    [ApplicableTo] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [StandardHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_standards] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.standards_authorities', 'U') IS NULL
CREATE TABLE [sovereign].[standards_authorities] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [DirectorId] nvarchar(max) NOT NULL,
    [DirectorName] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_standards_authorities] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.supervisory_actions', 'U') IS NULL
CREATE TABLE [sovereign].[supervisory_actions] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NULL,
    [ActionNumber] nvarchar(64) NOT NULL,
    [ActionType] int NOT NULL,
    [TargetEntityId] nvarchar(max) NOT NULL,
    [TargetEntityName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [RequiredActions] nvarchar(max) NOT NULL,
    [InitiatedAtUtc] datetime2(6) NOT NULL,
    [DeadlineUtc] datetime2(6) NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [SupervisorId] nvarchar(max) NOT NULL,
    [SupervisorName] nvarchar(max) NOT NULL,
    [IsCompliant] bit NOT NULL,
    [ComplianceEvidence] nvarchar(max) NULL,
    [ActionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_supervisory_actions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.supervisory_findings', 'U') IS NULL
CREATE TABLE [sovereign].[supervisory_findings] (
    [Id] uniqueidentifier NOT NULL,
    [SupervisoryActionId] uniqueidentifier NOT NULL,
    [FindingCode] nvarchar(max) NOT NULL,
    [Category] nvarchar(max) NOT NULL,
    [Severity] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [RequiredRemediation] nvarchar(max) NOT NULL,
    [RemediationDeadlineUtc] datetime2(6) NULL,
    [IsRemediated] bit NOT NULL,
    [RemediatedAtUtc] datetime2(6) NULL,
    CONSTRAINT [PK_supervisory_findings] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.systemic_insurance_funds', 'U') IS NULL
CREATE TABLE [sovereign].[systemic_insurance_funds] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [TotalFundValue] decimal(38,18) NOT NULL,
    [AvailableFundValue] decimal(38,18) NOT NULL,
    [CommittedFundValue] decimal(38,18) NOT NULL,
    [PaidOutValue] decimal(38,18) NOT NULL,
    [BaseCurrency] nvarchar(max) NOT NULL,
    [TargetFundRatio] decimal(38,18) NOT NULL,
    [CurrentFundRatio] decimal(38,18) NOT NULL,
    [MinimumFundRatio] decimal(38,18) NOT NULL,
    [IsActive] bit NOT NULL,
    [DirectorId] nvarchar(max) NOT NULL,
    [DirectorName] nvarchar(max) NOT NULL,
    [EstablishedAtUtc] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_systemic_insurance_funds] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.title_encumbrances', 'U') IS NULL
CREATE TABLE [sovereign].[title_encumbrances] (
    [Id] uniqueidentifier NOT NULL,
    [TitleRegistrationId] uniqueidentifier NOT NULL,
    [EncumbranceType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [EncumbranceHolderId] nvarchar(max) NOT NULL,
    [EncumbranceHolderName] nvarchar(max) NOT NULL,
    [SecuredAmount] decimal(38,18) NULL,
    [Currency] nvarchar(max) NULL,
    [RegisteredAtUtc] datetime2(6) NOT NULL,
    [ReleasedAtUtc] datetime2(6) NULL,
    [IsActive] bit NOT NULL,
    [EncumbranceHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_title_encumbrances] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.title_registrations', 'U') IS NULL
CREATE TABLE [sovereign].[title_registrations] (
    [Id] uniqueidentifier NOT NULL,
    [CustodialTrustId] uniqueidentifier NOT NULL,
    [TitleNumber] nvarchar(64) NOT NULL,
    [TitleType] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AssetId] nvarchar(max) NOT NULL,
    [AssetDescription] nvarchar(max) NOT NULL,
    [AssetType] nvarchar(max) NOT NULL,
    [AssetValue] decimal(38,18) NULL,
    [ValuationCurrency] nvarchar(max) NULL,
    [ValuationDateUtc] datetime2(6) NULL,
    [LegalOwnerId] nvarchar(max) NOT NULL,
    [LegalOwnerName] nvarchar(max) NOT NULL,
    [LegalOwnerJurisdiction] nvarchar(max) NOT NULL,
    [PreviousOwnerId] nvarchar(max) NULL,
    [PreviousOwnerName] nvarchar(max) NULL,
    [RegistrationDateUtc] datetime2(6) NOT NULL,
    [TransferDateUtc] datetime2(6) NULL,
    [IsEncumbered] bit NOT NULL,
    [IsActive] bit NOT NULL,
    [CancelledAtUtc] datetime2(6) NULL,
    [CancellationReason] nvarchar(max) NULL,
    [TitleHash] nvarchar(128) NOT NULL,
    [PreviousTitleHash] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_title_registrations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.title_transfers', 'U') IS NULL
CREATE TABLE [sovereign].[title_transfers] (
    [Id] uniqueidentifier NOT NULL,
    [TitleRegistrationId] uniqueidentifier NOT NULL,
    [TransferNumber] nvarchar(64) NOT NULL,
    [TransferorId] nvarchar(max) NOT NULL,
    [TransferorName] nvarchar(max) NOT NULL,
    [TransfereeId] nvarchar(max) NOT NULL,
    [TransfereeName] nvarchar(max) NOT NULL,
    [TransferReason] nvarchar(max) NOT NULL,
    [Consideration] decimal(38,18) NULL,
    [Currency] nvarchar(max) NULL,
    [TransferDateUtc] datetime2(6) NOT NULL,
    [AuthorizedBy] nvarchar(max) NOT NULL,
    [TransferHash] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_title_transfers] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.treasury_transactions', 'U') IS NULL
CREATE TABLE [sovereign].[treasury_transactions] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryId] uniqueidentifier NOT NULL,
    [BudgetId] uniqueidentifier NULL,
    [TransactionReference] nvarchar(64) NOT NULL,
    [TransactionType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [CounterpartyId] nvarchar(max) NOT NULL,
    [CounterpartyName] nvarchar(max) NOT NULL,
    [TransactionDateUtc] datetime2(6) NOT NULL,
    [ValueDateUtc] datetime2(6) NOT NULL,
    [AuthorizedBy] nvarchar(max) NOT NULL,
    [ExecutedBy] nvarchar(max) NOT NULL,
    [TransactionHash] nvarchar(128) NOT NULL,
    [PreviousTransactionHash] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_treasury_transactions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.vault_attestation_lines', 'U') IS NULL
CREATE TABLE [sovereign].[vault_attestation_lines] (
    [Id] uniqueidentifier NOT NULL,
    [VaultAttestationId] uniqueidentifier NOT NULL,
    [AssetId] nvarchar(max) NOT NULL,
    [AssetType] nvarchar(max) NOT NULL,
    [AssetDescription] nvarchar(max) NOT NULL,
    [Quantity] decimal(38,18) NOT NULL,
    [Unit] nvarchar(max) NOT NULL,
    [UnitValue] decimal(38,18) NOT NULL,
    [TotalValue] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsVerified] bit NOT NULL,
    [VerificationMethod] nvarchar(max) NULL,
    [LineHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_vault_attestation_lines] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.vault_attestations', 'U') IS NULL
CREATE TABLE [sovereign].[vault_attestations] (
    [Id] uniqueidentifier NOT NULL,
    [CustodialTrustId] uniqueidentifier NOT NULL,
    [AttestationNumber] nvarchar(64) NOT NULL,
    [VaultId] nvarchar(max) NOT NULL,
    [VaultName] nvarchar(max) NOT NULL,
    [VaultType] nvarchar(max) NOT NULL,
    [CustodianId] nvarchar(max) NOT NULL,
    [CustodianName] nvarchar(max) NOT NULL,
    [TotalAssetsValue] decimal(38,18) NOT NULL,
    [ValuationCurrency] nvarchar(max) NOT NULL,
    [AttestationDateUtc] datetime2(6) NOT NULL,
    [CutoffDateUtc] datetime2(6) NOT NULL,
    [AttestorId] nvarchar(max) NOT NULL,
    [AttestorName] nvarchar(max) NOT NULL,
    [AttestorRole] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [HasDiscrepancies] bit NOT NULL,
    [DiscrepancyDetails] nvarchar(max) NULL,
    [MerkleRoot] nvarchar(128) NOT NULL,
    [AttestationHash] nvarchar(128) NOT NULL,
    [AttestorSignature] nvarchar(max) NOT NULL,
    [IsPublished] bit NOT NULL,
    [PublishedAtUtc] datetime2(6) NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_vault_attestations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.waterfall_executions', 'U') IS NULL
CREATE TABLE [sovereign].[waterfall_executions] (
    [Id] uniqueidentifier NOT NULL,
    [WaterfallId] uniqueidentifier NOT NULL,
    [ClaimId] uniqueidentifier NULL,
    [ResolutionActionId] uniqueidentifier NULL,
    [ExecutionNumber] nvarchar(64) NOT NULL,
    [TriggerEvent] nvarchar(max) NOT NULL,
    [TriggerEntityId] nvarchar(max) NOT NULL,
    [TriggerEntityName] nvarchar(max) NOT NULL,
    [TotalLoss] decimal(38,18) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [TotalAbsorbed] decimal(38,18) NOT NULL,
    [Shortfall] decimal(38,18) NULL,
    [InitiatedAtUtc] datetime2(6) NOT NULL,
    [CompletedAtUtc] datetime2(6) NULL,
    [InitiatedBy] nvarchar(max) NOT NULL,
    [ExecutionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2(6) NOT NULL,
    [ModifiedAtUtc] datetime2(6) NOT NULL,
    CONSTRAINT [PK_waterfall_executions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.waterfall_tier_configs', 'U') IS NULL
CREATE TABLE [sovereign].[waterfall_tier_configs] (
    [Id] uniqueidentifier NOT NULL,
    [WaterfallId] uniqueidentifier NOT NULL,
    [Tier] int NOT NULL,
    [TierOrder] int NOT NULL,
    [TierName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [MaximumAbsorption] decimal(38,18) NULL,
    [AbsorptionPercentage] decimal(38,18) NULL,
    [Currency] nvarchar(max) NULL,
    [FundingSource] nvarchar(max) NOT NULL,
    [FundingSourceId] nvarchar(max) NULL,
    [RequiresApproval] bit NOT NULL,
    [ApprovalAuthority] nvarchar(max) NULL,
    [TierHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_waterfall_tier_configs] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.waterfall_tier_executions', 'U') IS NULL
CREATE TABLE [sovereign].[waterfall_tier_executions] (
    [Id] uniqueidentifier NOT NULL,
    [WaterfallExecutionId] uniqueidentifier NOT NULL,
    [Tier] int NOT NULL,
    [TierOrder] int NOT NULL,
    [LossToAbsorb] decimal(38,18) NOT NULL,
    [AbsorbedAmount] decimal(38,18) NOT NULL,
    [RemainingLoss] decimal(38,18) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsApproved] bit NOT NULL,
    [ApprovedBy] nvarchar(max) NULL,
    [ApprovedAtUtc] datetime2(6) NULL,
    [ExecutedAtUtc] datetime2(6) NOT NULL,
    [TierExecutionHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_waterfall_tier_executions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'treasury.sa_liquidity_state', 'U') IS NULL
CREATE TABLE [treasury].[sa_liquidity_state] (
    [id] uniqueidentifier NOT NULL,
    [bank] nvarchar(128) NOT NULL,
    [rail] int NOT NULL,
    [available] decimal(19,4) NOT NULL,
    [reserved] decimal(19,4) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    [updated_by] nvarchar(max) NULL,
    CONSTRAINT [PK_sa_liquidity_state] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'treasury.sa_prefunding_events', 'U') IS NULL
CREATE TABLE [treasury].[sa_prefunding_events] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [status] int NOT NULL,
    [evidence_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_sa_prefunding_events] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'visibility.sa_visibility_transition_errors', 'U') IS NULL
CREATE TABLE [visibility].[sa_visibility_transition_errors] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [error_code] int NOT NULL,
    [evidence_json] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_sa_visibility_transition_errors] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'watchdog.health_check_history', 'U') IS NULL
CREATE TABLE [watchdog].[health_check_history] (
    [id] bigint NOT NULL,
    [service_id] nvarchar(100) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [response_time] bigint NOT NULL,
    [message] nvarchar(1000) NOT NULL,
    [checked_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_health_check_history] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'watchdog.service_metrics', 'U') IS NULL
CREATE TABLE [watchdog].[service_metrics] (
    [id] bigint NOT NULL,
    [service_id] nvarchar(100) NOT NULL,
    [service_name] nvarchar(200) NOT NULL,
    [total_checks] bigint NOT NULL,
    [successful_checks] bigint NOT NULL,
    [failed_checks] bigint NOT NULL,
    [average_response_time] float NOT NULL,
    [last_response_time] bigint NOT NULL,
    [last_status] nvarchar(50) NOT NULL,
    [priority] nvarchar(50) NOT NULL,
    [endpoint] nvarchar(500) NOT NULL,
    [last_checked] datetime2(6) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_service_metrics] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'watchdog.system_health_snapshots', 'U') IS NULL
CREATE TABLE [watchdog].[system_health_snapshots] (
    [id] bigint NOT NULL,
    [overall_health] nvarchar(50) NOT NULL,
    [total_services] int NOT NULL,
    [healthy_services] int NOT NULL,
    [degraded_services] int NOT NULL,
    [unhealthy_services] int NOT NULL,
    [snapshot_data] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_system_health_snapshots] PRIMARY KEY ([id])
);
