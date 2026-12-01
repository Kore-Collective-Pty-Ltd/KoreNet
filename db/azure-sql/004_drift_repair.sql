-- 004_drift_repair.sql — additive schema alignment: EF model <-> live estate
-- Idempotent: every batch guarded. Estate tables keep their columns; EF-declared
-- columns absent from live are ADDED (nullable). Type repairs widen only -- never narrow.

IF COL_LENGTH('fabric.audit_events','entity_id') IS NULL
    ALTER TABLE [fabric].[audit_events] ADD [entity_id] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('fabric.audit_events','entity_type') IS NULL
    ALTER TABLE [fabric].[audit_events] ADD [entity_type] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('fabric.audit_events','action') IS NULL
    ALTER TABLE [fabric].[audit_events] ADD [action] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('fabric.audit_events','user_id') IS NULL
    ALTER TABLE [fabric].[audit_events] ADD [user_id] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('fabric.audit_events','details_json') IS NULL
    ALTER TABLE [fabric].[audit_events] ADD [details_json] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('fabric.audit_events','timestamp') IS NULL
    ALTER TABLE [fabric].[audit_events] ADD [timestamp] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.bank_profile','DeactivatedAt') IS NULL
    ALTER TABLE [ops].[bank_profile] ADD [DeactivatedAt] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.bank_profile','DeactivatedReason') IS NULL
    ALTER TABLE [ops].[bank_profile] ADD [DeactivatedReason] NVARCHAR(500) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','source_vault_id') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [source_vault_id] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','target_vault_id') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [target_vault_id] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','risk_flags_json') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [risk_flags_json] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','economic_finality_at') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [economic_finality_at] DATETIME2 NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','trn') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [trn] NVARCHAR(50) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','rail') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [rail] NVARCHAR(30) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','rail_reference') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [rail_reference] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','rail_sync_state_entered_at') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [rail_sync_state_entered_at] DATETIME2 NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','previous_rail_sync_state') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [previous_rail_sync_state] NVARCHAR(50) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','nostro_account_ref') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [nostro_account_ref] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','gl_account_ref') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [gl_account_ref] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','subledger_account_ref') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [subledger_account_ref] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','fee_model') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [fee_model] NVARCHAR(10) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','remittance_info') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [remittance_info] NVARCHAR(500) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','correlation_id') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [correlation_id] UNIQUEIDENTIFIER NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','updated_by') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [updated_by] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','row_version') IS NULL
    ALTER TABLE [railsync].[canonical_payment] ADD [row_version] ROWVERSION NULL;
GO
IF COL_LENGTH('fabric.CardRecords','HolderKoreId') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [HolderKoreId] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','IsPrimaryFunding') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [IsPrimaryFunding] BIT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','Balance') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [Balance] FLOAT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','AvailableBalance') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [AvailableBalance] FLOAT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','PendingBalance') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [PendingBalance] FLOAT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','AutoTopupEnabled') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [AutoTopupEnabled] BIT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','AutoTopupThreshold') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [AutoTopupThreshold] FLOAT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','AutoTopupAmount') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [AutoTopupAmount] FLOAT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','WeeklyLimit') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [WeeklyLimit] FLOAT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','PerTransactionLimit') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [PerTransactionLimit] FLOAT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','AtmDailyLimit') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [AtmDailyLimit] FLOAT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','ContactlessEnabled') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [ContactlessEnabled] BIT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','OnlineTransactionsEnabled') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [OnlineTransactionsEnabled] BIT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','InternationalTransactionsEnabled') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [InternationalTransactionsEnabled] BIT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','AtmWithdrawalsEnabled') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [AtmWithdrawalsEnabled] BIT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','LedgerSyncEnabled') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [LedgerSyncEnabled] BIT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','BalanceSyncEnabled') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [BalanceSyncEnabled] BIT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','AuditTrail') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [AuditTrail] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','MerchantRestrictions') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [MerchantRestrictions] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','NotificationPreferences') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [NotificationPreferences] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','LastTransactionDate') IS NULL
    ALTER TABLE [fabric].[CardRecords] ADD [LastTransactionDate] DATETIME2 NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','MerchantName') IS NULL
    ALTER TABLE [fabric].[CardTransactions] ADD [MerchantName] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','MerchantCategory') IS NULL
    ALTER TABLE [fabric].[CardTransactions] ADD [MerchantCategory] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('fabric.CardVaultPairings','IsPrimaryFunding') IS NULL
    ALTER TABLE [fabric].[CardVaultPairings] ADD [IsPrimaryFunding] BIT NULL;
GO
IF COL_LENGTH('fabric.CardVaultPairings','DissolvedAt') IS NULL
    ALTER TABLE [fabric].[CardVaultPairings] ADD [DissolvedAt] DATETIME2 NULL;
GO
IF COL_LENGTH('fabric.CardVaultPairings','DissolutionReason') IS NULL
    ALTER TABLE [fabric].[CardVaultPairings] ADD [DissolutionReason] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('fabric.CardVaultPairings','AuditTrail') IS NULL
    ALTER TABLE [fabric].[CardVaultPairings] ADD [AuditTrail] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('fabric.KoreGuidRegistry','Metadata') IS NULL
    ALTER TABLE [fabric].[KoreGuidRegistry] ADD [Metadata] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('card_issuance.limits_profiles','profile_description') IS NULL
    ALTER TABLE [card_issuance].[limits_profiles] ADD [profile_description] NVARCHAR(1000) NULL;
GO
IF COL_LENGTH('card_issuance.limits_profiles','effective_from') IS NULL
    ALTER TABLE [card_issuance].[limits_profiles] ADD [effective_from] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.limits_profiles','effective_until') IS NULL
    ALTER TABLE [card_issuance].[limits_profiles] ADD [effective_until] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.limits_profiles','created_by') IS NULL
    ALTER TABLE [card_issuance].[limits_profiles] ADD [created_by] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('card_issuance.limits_profiles','approved_by') IS NULL
    ALTER TABLE [card_issuance].[limits_profiles] ADD [approved_by] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('card_issuance.limits_profiles','approved_at') IS NULL
    ALTER TABLE [card_issuance].[limits_profiles] ADD [approved_at] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','TargetState') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [TargetState] NVARCHAR(50) NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','Severity') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [Severity] NVARCHAR(20) NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','CooldownSeconds') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [CooldownSeconds] INT NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','MaxExecutionsPerHour') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [MaxExecutionsPerHour] INT NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','DedupeWindowSeconds') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [DedupeWindowSeconds] INT NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','NotificationTemplate') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [NotificationTemplate] NVARCHAR(500) NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','EnabledAt') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [EnabledAt] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','DisabledAt') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [DisabledAt] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','DisabledReason') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [DisabledReason] NVARCHAR(500) NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','ExecutionCount') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [ExecutionCount] BIGINT NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','LastExecutedAt') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [LastExecutedAt] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.sentinel_rule','LastExecutionResult') IS NULL
    ALTER TABLE [ops].[sentinel_rule] ADD [LastExecutionResult] NVARCHAR(50) NULL;
GO
IF COL_LENGTH('fabric.TreasuryWhitelistedWallets','DeactivatedAt') IS NULL
    ALTER TABLE [fabric].[TreasuryWhitelistedWallets] ADD [DeactivatedAt] DATETIME2 NULL;
GO
IF COL_LENGTH('fabric.TreasuryWhitelistedWallets','DeactivatedByKoreId') IS NULL
    ALTER TABLE [fabric].[TreasuryWhitelistedWallets] ADD [DeactivatedByKoreId] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('fabric.TreasuryWhitelistedWallets','Notes') IS NULL
    ALTER TABLE [fabric].[TreasuryWhitelistedWallets] ADD [Notes] NVARCHAR(500) NULL;
GO
IF COL_LENGTH('fabric.TreasuryWhitelistedWallets','SanctionsScreened') IS NULL
    ALTER TABLE [fabric].[TreasuryWhitelistedWallets] ADD [SanctionsScreened] BIT NULL;
GO
IF COL_LENGTH('fabric.TreasuryWhitelistedWallets','LastSanctionsCheckAt') IS NULL
    ALTER TABLE [fabric].[TreasuryWhitelistedWallets] ADD [LastSanctionsCheckAt] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.txn_state','StateEnteredAt') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [StateEnteredAt] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.txn_state','StateExitedAt') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [StateExitedAt] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.txn_state','ProviderReference') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [ProviderReference] NVARCHAR(255) NULL;
GO
IF COL_LENGTH('ops.txn_state','BankReference') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [BankReference] NVARCHAR(255) NULL;
GO
IF COL_LENGTH('ops.txn_state','Trn') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [Trn] NVARCHAR(50) NULL;
GO
IF COL_LENGTH('ops.txn_state','BeneficiaryName') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [BeneficiaryName] NVARCHAR(255) NULL;
GO
IF COL_LENGTH('ops.txn_state','SlaDeadlineProviderAck') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [SlaDeadlineProviderAck] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.txn_state','SlaDeadlineBankCredit') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [SlaDeadlineBankCredit] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.txn_state','SlaDeadlineStatement') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [SlaDeadlineStatement] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.txn_state','SlaDeadlineResolution') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [SlaDeadlineResolution] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.txn_state','SlaBreachType') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [SlaBreachType] NVARCHAR(50) NULL;
GO
IF COL_LENGTH('ops.txn_state','SlaBreachedAt') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [SlaBreachedAt] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.txn_state','KillSwitchId') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [KillSwitchId] UNIQUEIDENTIFIER NULL;
GO
IF COL_LENGTH('ops.txn_state','MismatchId') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [MismatchId] UNIQUEIDENTIFIER NULL;
GO
IF COL_LENGTH('ops.txn_state','EvidencePackId') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [EvidencePackId] UNIQUEIDENTIFIER NULL;
GO
IF COL_LENGTH('ops.txn_state','LastEventId') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [LastEventId] UNIQUEIDENTIFIER NULL;
GO
IF COL_LENGTH('ops.txn_state','LastEventType') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [LastEventType] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('ops.txn_state','LastEventAt') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [LastEventAt] DATETIME2 NULL;
GO
IF COL_LENGTH('ops.txn_state','TransitionCount') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [TransitionCount] INT NULL;
GO
IF COL_LENGTH('ops.txn_state','CreatedBy') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [CreatedBy] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('ops.txn_state','UpdatedBy') IS NULL
    ALTER TABLE [ops].[txn_state] ADD [UpdatedBy] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('ops.txn_state_history','TransitionDurationMs') IS NULL
    ALTER TABLE [ops].[txn_state_history] ADD [TransitionDurationMs] BIGINT NULL;
GO
IF COL_LENGTH('ops.txn_state_history','SlaStatusAtTransition') IS NULL
    ALTER TABLE [ops].[txn_state_history] ADD [SlaStatusAtTransition] NVARCHAR(50) NULL;
GO
IF COL_LENGTH('ops.txn_state_history','EscalationLevelAtTransition') IS NULL
    ALTER TABLE [ops].[txn_state_history] ADD [EscalationLevelAtTransition] INT NULL;
GO
IF COL_LENGTH('ops.txn_state_history','TriggeredBySystem') IS NULL
    ALTER TABLE [ops].[txn_state_history] ADD [TriggeredBySystem] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('ops.txn_state_history','TriggeredByComponent') IS NULL
    ALTER TABLE [ops].[txn_state_history] ADD [TriggeredByComponent] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('ops.txn_state_history','TriggeredByUser') IS NULL
    ALTER TABLE [ops].[txn_state_history] ADD [TriggeredByUser] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('ops.txn_state_history','RuleName') IS NULL
    ALTER TABLE [ops].[txn_state_history] ADD [RuleName] NVARCHAR(255) NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','causation_id') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [causation_id] UNIQUEIDENTIFIER NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','actor_ip_address') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [actor_ip_address] NVARCHAR(50) NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','actor_user_agent') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [actor_user_agent] NVARCHAR(500) NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','lick_signature_timestamp') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [lick_signature_timestamp] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','lick_variant') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [lick_variant] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','sentinel_trace_id') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [sentinel_trace_id] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','krpt_route') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [krpt_route] NVARCHAR(200) NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','risk_score') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [risk_score] INT NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','blockchain_anchor_hash') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [blockchain_anchor_hash] NVARCHAR(128) NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','blockchain_anchor_timestamp') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [blockchain_anchor_timestamp] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','blockchain_network') IS NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD [blockchain_network] NVARCHAR(50) NULL;
GO
IF COL_LENGTH('card_issuance.issued_cards','cardholder_name_encrypted') IS NULL
    ALTER TABLE [card_issuance].[issued_cards] ADD [cardholder_name_encrypted] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('card_issuance.issued_cards','billing_address_encrypted') IS NULL
    ALTER TABLE [card_issuance].[issued_cards] ADD [billing_address_encrypted] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('card_issuance.issued_cards','shipping_address_encrypted') IS NULL
    ALTER TABLE [card_issuance].[issued_cards] ADD [shipping_address_encrypted] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('card_issuance.issued_cards','last_transaction_at') IS NULL
    ALTER TABLE [card_issuance].[issued_cards] ADD [last_transaction_at] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.issued_cards','last_authorization_at') IS NULL
    ALTER TABLE [card_issuance].[issued_cards] ADD [last_authorization_at] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.issued_cards','fraud_block_at') IS NULL
    ALTER TABLE [card_issuance].[issued_cards] ADD [fraud_block_at] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.issued_cards','fraud_block_reason') IS NULL
    ALTER TABLE [card_issuance].[issued_cards] ADD [fraud_block_reason] NVARCHAR(500) NULL;
GO
IF COL_LENGTH('card_issuance.issued_cards','closure_requested_by') IS NULL
    ALTER TABLE [card_issuance].[issued_cards] ADD [closure_requested_by] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','lick_signature_timestamp') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [lick_signature_timestamp] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','lick_variant') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [lick_variant] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','authorized_by') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [authorized_by] NVARCHAR(200) NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','authorization_notes') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [authorization_notes] NVARCHAR(MAX) NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','dampening_window_ends_at') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [dampening_window_ends_at] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','freeze_initiated_by') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [freeze_initiated_by] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','sentinel_alert_id') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [sentinel_alert_id] NVARCHAR(100) NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','risk_score') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [risk_score] INT NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','last_risk_assessment_at') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [last_risk_assessment_at] DATETIME2 NULL;
GO
IF COL_LENGTH('card_issuance.vault_instrument_bindings','auto_topup_currency') IS NULL
    ALTER TABLE [card_issuance].[vault_instrument_bindings] ADD [auto_topup_currency] NVARCHAR(3) NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='audit_ledger_reanchor' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [fabric].[audit_ledger_reanchor] DROP COLUMN [row_version];
    ALTER TABLE [fabric].[audit_ledger_reanchor] ADD [row_version] rowversion;
END
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='beneficiaries' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [fabric].[beneficiaries] DROP COLUMN [row_version];
    ALTER TABLE [fabric].[beneficiaries] ADD [row_version] rowversion;
END
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='bond_records' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [fabric].[bond_records] DROP COLUMN [row_version];
    ALTER TABLE [fabric].[bond_records] ADD [row_version] rowversion;
END
GO
IF COL_LENGTH('railsync.canonical_payment','payer_identifier') IS NOT NULL
    ALTER TABLE [railsync].[canonical_payment] ALTER COLUMN [payer_identifier] nvarchar(255) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','payer_name') IS NOT NULL
    ALTER TABLE [railsync].[canonical_payment] ALTER COLUMN [payer_name] nvarchar(255) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','payee_identifier') IS NOT NULL
    ALTER TABLE [railsync].[canonical_payment] ALTER COLUMN [payee_identifier] nvarchar(255) NULL;
GO
IF COL_LENGTH('railsync.canonical_payment','payee_name') IS NOT NULL
    ALTER TABLE [railsync].[canonical_payment] ALTER COLUMN [payee_name] nvarchar(255) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','Id') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [Id] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.CardRecords','CardNumberHash') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [CardNumberHash] nvarchar(450) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','LastFourDigits') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [LastFourDigits] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','CardBrand') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [CardBrand] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','CardType') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [CardType] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','VaultId') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [VaultId] nvarchar(450) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','CardholderName') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [CardholderName] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','CardholderEmail') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [CardholderEmail] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','CardholderPhone') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [CardholderPhone] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','Status') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [Status] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','Currency') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [Currency] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','ThreeDSecureEnrollmentId') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [ThreeDSecureEnrollmentId] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardRecords','FundingSourceRegistrationId') IS NOT NULL
    ALTER TABLE [fabric].[CardRecords] ALTER COLUMN [FundingSourceRegistrationId] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','CardId') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [CardId] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','VaultId') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [VaultId] nvarchar(450) NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','TransactionType') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [TransactionType] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','Currency') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [Currency] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','SettlementType') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [SettlementType] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','SettlementId') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [SettlementId] nvarchar(450) NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','SettlementStatus') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [SettlementStatus] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','BlockchainAnchorHash') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [BlockchainAnchorHash] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','Reference') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [Reference] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardTransactions','TransactionStatus') IS NOT NULL
    ALTER TABLE [fabric].[CardTransactions] ALTER COLUMN [TransactionStatus] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.CardVaultPairings','CardId') IS NOT NULL
    ALTER TABLE [fabric].[CardVaultPairings] ALTER COLUMN [CardId] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.CardVaultPairings','VaultId') IS NOT NULL
    ALTER TABLE [fabric].[CardVaultPairings] ALTER COLUMN [VaultId] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.CardVaultPairings','PairingType') IS NOT NULL
    ALTER TABLE [fabric].[CardVaultPairings] ALTER COLUMN [PairingType] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.CardVaultPairings','Status') IS NOT NULL
    ALTER TABLE [fabric].[CardVaultPairings] ALTER COLUMN [Status] nvarchar(max) NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='crypto_wallets' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [fabric].[crypto_wallets] DROP COLUMN [row_version];
    ALTER TABLE [fabric].[crypto_wallets] ADD [row_version] rowversion;
END
GO
IF COL_LENGTH('fabric.FundingSourceConfigs','Id') IS NOT NULL
    ALTER TABLE [fabric].[FundingSourceConfigs] ALTER COLUMN [Id] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.FundingSourceConfigs','PairingId') IS NOT NULL
    ALTER TABLE [fabric].[FundingSourceConfigs] ALTER COLUMN [PairingId] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.FundingSourceConfigs','VaultId') IS NOT NULL
    ALTER TABLE [fabric].[FundingSourceConfigs] ALTER COLUMN [VaultId] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.FundingSourceConfigs','CardId') IS NOT NULL
    ALTER TABLE [fabric].[FundingSourceConfigs] ALTER COLUMN [CardId] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.FundingSourceConfigs','FundingMode') IS NOT NULL
    ALTER TABLE [fabric].[FundingSourceConfigs] ALTER COLUMN [FundingMode] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.FundingSourceConfigs','SettlementType') IS NOT NULL
    ALTER TABLE [fabric].[FundingSourceConfigs] ALTER COLUMN [SettlementType] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.FundingSourceConfigs','Status') IS NOT NULL
    ALTER TABLE [fabric].[FundingSourceConfigs] ALTER COLUMN [Status] nvarchar(max) NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='kore_id_anchors' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [fabric].[kore_id_anchors] DROP COLUMN [row_version];
    ALTER TABLE [fabric].[kore_id_anchors] ADD [row_version] rowversion;
END
GO
IF COL_LENGTH('card_issuance.limits_profiles','profile_name') IS NOT NULL
    ALTER TABLE [card_issuance].[limits_profiles] ALTER COLUMN [profile_name] nvarchar(200) NOT NULL;
GO
IF COL_LENGTH('fabric.nostro_payment_authorizations','authorization_id') IS NOT NULL
    ALTER TABLE [fabric].[nostro_payment_authorizations] ALTER COLUMN [authorization_id] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.nostro_payment_authorizations','vault_id') IS NOT NULL
    ALTER TABLE [fabric].[nostro_payment_authorizations] ALTER COLUMN [vault_id] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.nostro_payment_authorizations','nostro_account_id') IS NOT NULL
    ALTER TABLE [fabric].[nostro_payment_authorizations] ALTER COLUMN [nostro_account_id] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.nostro_payment_authorizations','payment_type') IS NOT NULL
    ALTER TABLE [fabric].[nostro_payment_authorizations] ALTER COLUMN [payment_type] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.nostro_payment_authorizations','status') IS NOT NULL
    ALTER TABLE [fabric].[nostro_payment_authorizations] ALTER COLUMN [status] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.nostro_transactions','transaction_id') IS NOT NULL
    ALTER TABLE [fabric].[nostro_transactions] ALTER COLUMN [transaction_id] nvarchar(450) NOT NULL;
GO
IF COL_LENGTH('fabric.nostro_transactions','payment_id') IS NOT NULL
    ALTER TABLE [fabric].[nostro_transactions] ALTER COLUMN [payment_id] nvarchar(450) NULL;
GO
IF COL_LENGTH('fabric.nostro_transactions','uetr') IS NOT NULL
    ALTER TABLE [fabric].[nostro_transactions] ALTER COLUMN [uetr] nvarchar(450) NULL;
GO
IF COL_LENGTH('fabric.nostro_transactions','source_vault_id') IS NOT NULL
    ALTER TABLE [fabric].[nostro_transactions] ALTER COLUMN [source_vault_id] nvarchar(450) NULL;
GO
IF COL_LENGTH('fabric.nostro_transactions','target_nostro_account_id') IS NOT NULL
    ALTER TABLE [fabric].[nostro_transactions] ALTER COLUMN [target_nostro_account_id] nvarchar(450) NULL;
GO
IF COL_LENGTH('fabric.nostro_transactions','currency') IS NOT NULL
    ALTER TABLE [fabric].[nostro_transactions] ALTER COLUMN [currency] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.nostro_transactions','payment_reference') IS NOT NULL
    ALTER TABLE [fabric].[nostro_transactions] ALTER COLUMN [payment_reference] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.nostro_transactions','status') IS NOT NULL
    ALTER TABLE [fabric].[nostro_transactions] ALTER COLUMN [status] nvarchar(450) NULL;
GO
IF COL_LENGTH('fabric.nostro_transactions','comprehensive_pdf_path') IS NOT NULL
    ALTER TABLE [fabric].[nostro_transactions] ALTER COLUMN [comprehensive_pdf_path] nvarchar(max) NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='settlement' AND tb.name='payment' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [settlement].[payment] DROP COLUMN [row_version];
    ALTER TABLE [settlement].[payment] ADD [row_version] rowversion;
END
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='settlement_transactions' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [fabric].[settlement_transactions] DROP COLUMN [row_version];
    ALTER TABLE [fabric].[settlement_transactions] ADD [row_version] rowversion;
END
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='ShadowLedgerEntries' AND c.name='CreatedAt' AND ty.name='datetime2')
    ALTER TABLE [fabric].[ShadowLedgerEntries] ALTER COLUMN [CreatedAt] datetimeoffset NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='StagedTransactions' AND c.name='PreparedAt' AND ty.name='datetime2')
    ALTER TABLE [fabric].[StagedTransactions] ALTER COLUMN [PreparedAt] datetimeoffset NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='StagedTransactions' AND c.name='ExpiresAt' AND ty.name='datetime2')
    ALTER TABLE [fabric].[StagedTransactions] ALTER COLUMN [ExpiresAt] datetimeoffset NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='StagedTransactions' AND c.name='RowVersion' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [fabric].[StagedTransactions] DROP COLUMN [RowVersion];
    ALTER TABLE [fabric].[StagedTransactions] ADD [RowVersion] rowversion;
END
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='teams' AND tb.name='teams_case' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [teams].[teams_case] DROP COLUMN [row_version];
    ALTER TABLE [teams].[teams_case] ADD [row_version] rowversion;
END
GO
IF COL_LENGTH('fabric.TreasuryWhitelistedWallets','Network') IS NOT NULL
    ALTER TABLE [fabric].[TreasuryWhitelistedWallets] ALTER COLUMN [Network] nvarchar(20) NOT NULL;
GO
IF COL_LENGTH('fabric.TreasuryWhitelistedWallets','AddedByKoreId') IS NOT NULL
    ALTER TABLE [fabric].[TreasuryWhitelistedWallets] ALTER COLUMN [AddedByKoreId] nvarchar(100) NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='fabric' AND tb.name='vault_forced_credits' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [fabric].[vault_forced_credits] DROP COLUMN [row_version];
    ALTER TABLE [fabric].[vault_forced_credits] ADD [row_version] rowversion;
END
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types ty ON c.system_type_id=ty.system_type_id JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id WHERE s.name='teams' AND tb.name='teams_approval' AND c.name='row_version' AND ty.name='varbinary')
BEGIN
    ALTER TABLE [teams].[teams_approval] DROP COLUMN [row_version];
    ALTER TABLE [teams].[teams_approval] ADD [row_version] rowversion;
END
GO
IF COL_LENGTH('fabric.BankAccountPairings','BankName') IS NOT NULL
    ALTER TABLE [fabric].[BankAccountPairings] ALTER COLUMN [BankName] nvarchar(max) NOT NULL;
GO
IF COL_LENGTH('fabric.BankAccountPairings','SwiftCode') IS NOT NULL
    ALTER TABLE [fabric].[BankAccountPairings] ALTER COLUMN [SwiftCode] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.BankAccountPairings','RoutingNumber') IS NOT NULL
    ALTER TABLE [fabric].[BankAccountPairings] ALTER COLUMN [RoutingNumber] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.BankAccountPairings','IBAN') IS NOT NULL
    ALTER TABLE [fabric].[BankAccountPairings] ALTER COLUMN [IBAN] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.BankAccountPairings','AccountNumber') IS NOT NULL
    ALTER TABLE [fabric].[BankAccountPairings] ALTER COLUMN [AccountNumber] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.BankAccountPairings','CollateralAccountType') IS NOT NULL
    ALTER TABLE [fabric].[BankAccountPairings] ALTER COLUMN [CollateralAccountType] nvarchar(max) NULL;
GO
IF COL_LENGTH('fabric.BankAccountPairings','NostroAccountReference') IS NOT NULL
    ALTER TABLE [fabric].[BankAccountPairings] ALTER COLUMN [NostroAccountReference] nvarchar(max) NULL;
GO
IF COL_LENGTH('card_issuance.card_issuance_audit_events','subject_type') IS NOT NULL
    ALTER TABLE [card_issuance].[card_issuance_audit_events] ALTER COLUMN [subject_type] nvarchar(100) NOT NULL;
GO
IF COL_LENGTH('card_issuance.issued_cards','masked_pan') IS NOT NULL
    ALTER TABLE [card_issuance].[issued_cards] ALTER COLUMN [masked_pan] nvarchar(20) NULL;
GO
