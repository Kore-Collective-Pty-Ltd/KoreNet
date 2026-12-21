-- KoreNet Azure SQL — EF Core model parity delta (KoreNet.API SqlServer provider).
--
-- Generated from `dotnet ef dbcontext script` for FabricDbContext +
-- KoreNetDbContext under KORENET_DB_PROVIDER=sqlserver, filtered to objects
-- missing from KoreNetProd and wrapped in existence guards. Tables are the
-- ported equivalents of PostgreSQL public.<name> / per-schema entities.
-- Index statements run under TRY/CATCH so pre-existing tables with differing
-- column sets report drift without aborting the run.
--
-- Idempotent: safe to re-run.

SET NOCOUNT ON;

GO

IF SCHEMA_ID(N'invariants') IS NULL EXEC(N'CREATE SCHEMA [invariants];');
GO

IF SCHEMA_ID(N'fabric') IS NULL EXEC(N'CREATE SCHEMA [fabric];');
GO

IF SCHEMA_ID(N'ops') IS NULL EXEC(N'CREATE SCHEMA [ops];');
GO

IF SCHEMA_ID(N'railsync') IS NULL EXEC(N'CREATE SCHEMA [railsync];');
GO

IF SCHEMA_ID(N'settlement') IS NULL EXEC(N'CREATE SCHEMA [settlement];');
GO

IF SCHEMA_ID(N'card_issuance') IS NULL EXEC(N'CREATE SCHEMA [card_issuance];');
GO

IF SCHEMA_ID(N'dashboard') IS NULL EXEC(N'CREATE SCHEMA [dashboard];');
GO

IF SCHEMA_ID(N'treasury') IS NULL EXEC(N'CREATE SCHEMA [treasury];');
GO

IF SCHEMA_ID(N'reconciliation') IS NULL EXEC(N'CREATE SCHEMA [reconciliation];');
GO

IF SCHEMA_ID(N'settlement_authority') IS NULL EXEC(N'CREATE SCHEMA [settlement_authority];');
GO

IF SCHEMA_ID(N'teams') IS NULL EXEC(N'CREATE SCHEMA [teams];');
GO

IF SCHEMA_ID(N'treasury_crypto') IS NULL EXEC(N'CREATE SCHEMA [treasury_crypto];');
GO

IF OBJECT_ID(N'invariants.acknowledgement_events', N'U') IS NULL
BEGIN
CREATE TABLE [invariants].[acknowledgement_events] (
    [id] uniqueidentifier NOT NULL,
    [ack_id] nvarchar(100) NOT NULL,
    [ack_type] nvarchar(30) NOT NULL,
    [source] nvarchar(100) NOT NULL,
    [kore_id] uniqueidentifier NOT NULL,
    [uetr] uniqueidentifier NULL,
    [amount] decimal(20,2) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [acknowledged_at] datetime2 NOT NULL,
    [is_posted] bit NOT NULL,
    [posted_at] datetime2 NULL,
    [posting_sla_deadline] datetime2 NULL,
    [posting_sla_breached] bit NOT NULL,
    [escalation_triggered] bit NOT NULL,
    [escalation_level] int NULL,
    [raw_payload_json] nvarchar(max) NULL,
    [evidence_hash] nvarchar(128) NOT NULL,
    [vault_id] nvarchar(34) NULL,
    [beneficiary_account_ref] nvarchar(255) NULL,
    [correlation_id] uniqueidentifier NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_acknowledgement_events] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.AfricanRailCrossingStates', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[AfricanRailCrossingStates] (
    [KoreId] nvarchar(200) NOT NULL,
    [CrossingId] nvarchar(100) NOT NULL,
    [Uetr] nvarchar(100) NOT NULL,
    [Rail] int NOT NULL,
    [Amount] decimal(18,4) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [SourceCountry] nvarchar(10) NOT NULL,
    [SourceBank] nvarchar(50) NOT NULL,
    [SourceAccount] nvarchar(100) NOT NULL,
    [BeneficiaryCountry] nvarchar(10) NOT NULL,
    [BeneficiaryBank] nvarchar(50) NOT NULL,
    [BeneficiaryAccount] nvarchar(100) NOT NULL,
    [BeneficiaryName] nvarchar(200) NOT NULL,
    [Status] int NOT NULL,
    [RailReference] nvarchar(200) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    [NodeDeskCrossedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [StateJson] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_AfricanRailCrossingStates] PRIMARY KEY ([KoreId])
);
END
GO

IF OBJECT_ID(N'ops.approval_request', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[approval_request] (
    [id] uniqueidentifier NOT NULL,
    [approval_request_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(100) NULL,
    [correlation_id] uniqueidentifier NULL,
    [transaction_id] nvarchar(100) NULL,
    [case_id] uniqueidentifier NULL,
    [freeze_id] uniqueidentifier NULL,
    [approval_type] nvarchar(50) NOT NULL,
    [approval_reason] nvarchar(2000) NOT NULL,
    [requested_by_user_id] nvarchar(100) NOT NULL,
    [requested_by_user_name] nvarchar(255) NOT NULL,
    [requested_by_role] nvarchar(100) NULL,
    [requested_at] datetime2 NOT NULL,
    [status] nvarchar(20) NOT NULL,
    [current_step] int NOT NULL,
    [total_steps] int NOT NULL,
    [approval_chain_json] nvarchar(max) NOT NULL,
    [expires_at] datetime2 NOT NULL,
    [expired] bit NOT NULL,
    [expired_at] datetime2 NULL,
    [priority] nvarchar(20) NOT NULL,
    [amount] decimal(18,4) NULL,
    [currency] nvarchar(3) NULL,
    [context_hash] nvarchar(128) NOT NULL,
    [context_json] nvarchar(max) NULL,
    [supporting_documents_json] nvarchar(max) NULL,
    [final_approver_user_id] nvarchar(100) NULL,
    [final_approver_user_name] nvarchar(255) NULL,
    [final_approver_role] nvarchar(100) NULL,
    [completed_at] datetime2 NULL,
    [final_approval_hash] nvarchar(128) NULL,
    [rejection_reason] nvarchar(2000) NULL,
    [rejection_category] nvarchar(50) NULL,
    [can_resubmit] bit NOT NULL,
    [resubmit_requirements_json] nvarchar(max) NULL,
    [conditions_json] nvarchar(max) NULL,
    [effective_from] datetime2 NULL,
    [effective_until] datetime2 NULL,
    [comments] nvarchar(2000) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_approval_request] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_applications', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_applications] (
    [application_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [asset_name] nvarchar(256) NOT NULL,
    [symbol] nvarchar(32) NOT NULL,
    [asset_type] nvarchar(64) NOT NULL,
    [asset_class] nvarchar(64) NOT NULL,
    [issuer_entity_id] nvarchar(64) NOT NULL,
    [application_state] nvarchar(64) NOT NULL,
    [jurisdictions] nvarchar(max) NOT NULL,
    [custody_model] nvarchar(64) NOT NULL,
    [issuance_model] nvarchar(64) NOT NULL,
    [redemption_model] nvarchar(64) NOT NULL,
    [supply_policy] nvarchar(max) NOT NULL,
    [transfer_rules] nvarchar(max) NOT NULL,
    [risk_declaration] nvarchar(max) NOT NULL,
    [legal_documentation] nvarchar(max) NOT NULL,
    [reserve_proof] nvarchar(max) NOT NULL,
    [compliance_disclosures] nvarchar(max) NOT NULL,
    [requested_capabilities] nvarchar(max) NOT NULL,
    [target_platforms] nvarchar(max) NOT NULL,
    [submission_data] nvarchar(max) NOT NULL,
    [validation_results] nvarchar(max) NOT NULL,
    [validation_result] nvarchar(max) NOT NULL,
    [review_notes] nvarchar(max) NOT NULL,
    [rejection_reasons] nvarchar(max) NOT NULL,
    [reviewed_by] nvarchar(256) NOT NULL,
    [submitted_by] nvarchar(64) NOT NULL,
    [submitted_at] datetime2 NOT NULL,
    [validated_at] datetime2 NULL,
    [reviewed_at] datetime2 NULL,
    [approved_at] datetime2 NULL,
    [rejected_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_applications] PRIMARY KEY ([application_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_audit_log', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_audit_log] (
    [id] bigint NOT NULL IDENTITY,
    [asset_id] nvarchar(64) NOT NULL,
    [action] nvarchar(128) NOT NULL,
    [actor] nvarchar(256) NOT NULL,
    [actor_role] nvarchar(64) NOT NULL,
    [from_state] nvarchar(64) NOT NULL,
    [to_state] nvarchar(64) NOT NULL,
    [detail] nvarchar(max) NOT NULL,
    [policy_evaluation] nvarchar(max) NOT NULL,
    [ip_address] nvarchar(64) NOT NULL,
    [correlation_id] nvarchar(128) NOT NULL,
    [evidence_hash] nvarchar(max) NOT NULL,
    [is_immutable] bit NOT NULL,
    [retention_expires_at] datetime2 NOT NULL,
    [occurred_at] datetime2 NOT NULL,
    CONSTRAINT [PK_asset_audit_log] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_capability_contracts', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_capability_contracts] (
    [contract_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [settlement_rails] nvarchar(max) NOT NULL,
    [ledger_requirements] nvarchar(max) NOT NULL,
    [reporting_obligations] nvarchar(max) NOT NULL,
    [compliance_controls] nvarchar(max) NOT NULL,
    [monitoring_controls] nvarchar(max) NOT NULL,
    [liquidity_features] nvarchar(max) NOT NULL,
    [monetisation_permissions] nvarchar(max) NOT NULL,
    [transfer_permissions] nvarchar(max) NOT NULL,
    [upgrade_roadmap] nvarchar(max) NOT NULL,
    [risk_report] nvarchar(max) NOT NULL,
    [contract_signature] nvarchar(max) NOT NULL,
    [signed_by] nvarchar(64) NOT NULL,
    [signed_at] datetime2 NULL,
    [is_active] bit NOT NULL,
    [contract_state] nvarchar(32) NOT NULL,
    [contract_version] int NOT NULL,
    [version] int NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_capability_contracts] PRIMARY KEY ([contract_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_dissolution_records', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_dissolution_records] (
    [dissolution_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [dissolution_mode] nvarchar(64) NOT NULL,
    [dissolution_state] nvarchar(64) NOT NULL,
    [threshold_signatures] nvarchar(max) NOT NULL,
    [ledger_entry_hash] nvarchar(max) NOT NULL,
    [supply_at_dissolution] decimal(38,18) NOT NULL,
    [circulating_at_dissolution] decimal(38,18) NOT NULL,
    [frozen_at_dissolution] decimal(38,18) NOT NULL,
    [supply_reconciliation] nvarchar(max) NOT NULL,
    [reconciliation_report] nvarchar(max) NOT NULL,
    [target_asset_id] nvarchar(64) NOT NULL,
    [replacement_asset_id] nvarchar(64) NOT NULL,
    [balance_migration] nvarchar(max) NOT NULL,
    [lick_operations_required] int NOT NULL,
    [lick_operations_completed] int NOT NULL,
    [lick_operation_log] nvarchar(max) NOT NULL,
    [scheduled_at] datetime2 NULL,
    [expiry_date] datetime2 NULL,
    [execution_log] nvarchar(max) NOT NULL,
    [initiated_by] nvarchar(64) NOT NULL,
    [approvals] nvarchar(max) NOT NULL,
    [started_at] datetime2 NOT NULL,
    [initiated_at] datetime2 NOT NULL,
    [completed_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_dissolution_records] PRIMARY KEY ([dissolution_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_integrations', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_integrations] (
    [integration_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [integration_type] nvarchar(128) NOT NULL,
    [target_system] nvarchar(256) NOT NULL,
    [integration_state] nvarchar(64) NOT NULL,
    [status] nvarchar(64) NOT NULL,
    [endpoint] nvarchar(max) NOT NULL,
    [configuration] nvarchar(max) NOT NULL,
    [config] nvarchar(max) NOT NULL,
    [health_check_url] nvarchar(max) NOT NULL,
    [supports_replay] bit NOT NULL,
    [supports_idempotency] bit NOT NULL,
    [supports_tracing] bit NOT NULL,
    [supports_failover] bit NOT NULL,
    [last_sync_at] datetime2 NULL,
    [last_verified_at] datetime2 NULL,
    [provisioned_at] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_integrations] PRIMARY KEY ([integration_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_liquidity_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_liquidity_events] (
    [event_id] bigint NOT NULL IDENTITY,
    [asset_id] nvarchar(64) NOT NULL,
    [profile_id] nvarchar(64) NOT NULL,
    [operation] nvarchar(64) NOT NULL,
    [source_type] nvarchar(64) NOT NULL,
    [amount] decimal(38,18) NOT NULL,
    [currency] nvarchar(16) NOT NULL,
    [previous_balance] decimal(38,18) NOT NULL,
    [new_balance] decimal(38,18) NOT NULL,
    [operation_data] nvarchar(max) NOT NULL,
    [policy_check] nvarchar(max) NOT NULL,
    [initiated_by] nvarchar(64) NOT NULL,
    [approvals] nvarchar(max) NOT NULL,
    [policy_check_result] nvarchar(64) NOT NULL,
    [signature] nvarchar(max) NOT NULL,
    [signature_hash] nvarchar(max) NOT NULL,
    [is_reversible] bit NOT NULL,
    [reversed_at] datetime2 NULL,
    [reversal_reason] nvarchar(64) NOT NULL,
    [occurred_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_liquidity_events] PRIMARY KEY ([event_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_liquidity_profiles', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_liquidity_profiles] (
    [profile_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [liquidity_state] nvarchar(64) NOT NULL,
    [liquidity_sources] nvarchar(max) NOT NULL,
    [active_sources] nvarchar(max) NOT NULL,
    [total_liquidity] decimal(38,18) NOT NULL,
    [available_liquidity] decimal(38,18) NOT NULL,
    [reserved_liquidity] decimal(38,18) NOT NULL,
    [frozen_liquidity] decimal(38,18) NOT NULL,
    [throttled_liquidity] decimal(38,18) NOT NULL,
    [minimum_liquidity_threshold] decimal(38,18) NOT NULL,
    [maximum_liquidity_cap] decimal(38,18) NOT NULL,
    [throttle_policy] nvarchar(max) NOT NULL,
    [throttle_config] nvarchar(max) NOT NULL,
    [rebalance_policy] nvarchar(max) NOT NULL,
    [rebalance_config] nvarchar(max) NOT NULL,
    [pool_allocations] nvarchar(max) NOT NULL,
    [is_throttled] bit NOT NULL,
    [is_frozen] bit NOT NULL,
    [last_rebalance_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_liquidity_profiles] PRIMARY KEY ([profile_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_monetisation_records', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_monetisation_records] (
    [monetisation_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [monetisation_type] nvarchar(64) NOT NULL,
    [monetisation_state] nvarchar(64) NOT NULL,
    [counterparty_id] nvarchar(64) NOT NULL,
    [principal_amount] decimal(38,18) NOT NULL,
    [yield_rate] decimal(10,6) NOT NULL,
    [accrued_yield] decimal(38,18) NOT NULL,
    [duration_days] int NOT NULL,
    [terms] nvarchar(max) NOT NULL,
    [policy_approval] nvarchar(max) NOT NULL,
    [risk_score_at_creation] decimal(5,2) NOT NULL,
    [monitoring_config] nvarchar(max) NOT NULL,
    [is_revocable] bit NOT NULL,
    [revoked_at] datetime2 NULL,
    [revocation_reason] nvarchar(256) NOT NULL,
    [initiated_by] nvarchar(64) NOT NULL,
    [approvals] nvarchar(max) NOT NULL,
    [expires_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [maturity_date] datetime2 NULL,
    [updated_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_monetisation_records] PRIMARY KEY ([monetisation_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_monitoring_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_monitoring_events] (
    [event_id] bigint NOT NULL IDENTITY,
    [asset_id] nvarchar(64) NOT NULL,
    [event_type] nvarchar(128) NOT NULL,
    [severity] nvarchar(32) NOT NULL,
    [description] nvarchar(max) NOT NULL,
    [event_data] nvarchar(max) NOT NULL,
    [metric_values] nvarchar(max) NOT NULL,
    [threshold_breached] nvarchar(max) NOT NULL,
    [thresholds_breached] nvarchar(max) NOT NULL,
    [auto_action_taken] nvarchar(max) NOT NULL,
    [auto_action_executed] bit NOT NULL,
    [auto_actions_taken] nvarchar(max) NOT NULL,
    [escalation_level] nvarchar(32) NOT NULL,
    [requires_escalation] bit NOT NULL,
    [escalated_to] nvarchar(64) NOT NULL,
    [correlation_id] nvarchar(128) NOT NULL,
    [resolved] bit NOT NULL,
    [resolved_at] datetime2 NULL,
    [resolution_detail] nvarchar(256) NOT NULL,
    [detected_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_monitoring_events] PRIMARY KEY ([event_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_network_tokens', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_network_tokens] (
    [network_token_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [token_type] nvarchar(64) NOT NULL,
    [token_state] nvarchar(64) NOT NULL,
    [token_reference] nvarchar(128) NOT NULL,
    [token_requestor_id] nvarchar(64) NOT NULL,
    [token_requestor_name] nvarchar(128) NOT NULL,
    [domain_restrictions] nvarchar(max) NOT NULL,
    [network] nvarchar(64) NOT NULL,
    [network_token_suffix] nvarchar(64) NOT NULL,
    [cryptogram_config] nvarchar(max) NOT NULL,
    [provisioned_by] nvarchar(128) NOT NULL,
    [correlation_id] nvarchar(64) NOT NULL,
    [evidence_hash] nvarchar(max) NOT NULL,
    [last_cryptogram_at] datetime2 NULL,
    [cryptogram_count] int NOT NULL,
    [suspended_at] datetime2 NULL,
    [suspension_reason] nvarchar(256) NOT NULL,
    [resumed_at] datetime2 NULL,
    [deleted_at] datetime2 NULL,
    [deletion_reason] nvarchar(256) NOT NULL,
    [expires_at] datetime2 NULL,
    [provisioned_at] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    [token_tier] nvarchar(32) NOT NULL,
    [sovereign_entity_id] nvarchar(64) NOT NULL,
    [sovereign_jurisdiction] nvarchar(64) NOT NULL,
    [parent_token_id] nvarchar(64) NOT NULL,
    [failover_network] nvarchar(64) NOT NULL,
    [geographic_restrictions] nvarchar(max) NOT NULL,
    [delegation_config] nvarchar(max) NOT NULL,
    [metadata] nvarchar(max) NOT NULL,
    [lifecycle_events] nvarchar(max) NOT NULL,
    [compliance_gates] nvarchar(max) NOT NULL,
    [risk_score] decimal(18,2) NOT NULL,
    [risk_tier] nvarchar(32) NOT NULL,
    [health_score] decimal(18,2) NOT NULL,
    [cryptogram_rate_limit] int NOT NULL,
    [cryptogram_rate_window_minutes] int NOT NULL,
    [version] int NOT NULL,
    [renewed_at] datetime2 NULL,
    [renewal_count] int NOT NULL,
    [emergency_frozen] bit NOT NULL,
    [emergency_frozen_at] datetime2 NULL,
    [emergency_frozen_reason] nvarchar(256) NOT NULL,
    [lick_signature] nvarchar(128) NOT NULL,
    [multi_sig_required] bit NOT NULL,
    [multi_sig_config] nvarchar(max) NOT NULL,
    [multi_sig_approvals] nvarchar(max) NOT NULL,
    [analytics] nvarchar(max) NOT NULL,
    [migration_history] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_asset_network_tokens] PRIMARY KEY ([network_token_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_reporting_subscriptions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_reporting_subscriptions] (
    [subscription_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [subscription_type] nvarchar(64) NOT NULL,
    [report_type] nvarchar(128) NOT NULL,
    [schedule] nvarchar(max) NOT NULL,
    [webhook_url] nvarchar(max) NOT NULL,
    [configuration] nvarchar(max) NOT NULL,
    [is_active] bit NOT NULL,
    [subscribed_by] nvarchar(64) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_reporting_subscriptions] PRIMARY KEY ([subscription_id])
);
END
GO

IF OBJECT_ID(N'fabric.asset_tokenisation_records', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[asset_tokenisation_records] (
    [tokenisation_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [source_asset_type] nvarchar(64) NOT NULL,
    [tokenisation_type] nvarchar(64) NOT NULL,
    [tokenisation_state] nvarchar(64) NOT NULL,
    [amount] decimal(38,18) NOT NULL,
    [legal_authority] nvarchar(max) NOT NULL,
    [legal_authority_proof] nvarchar(max) NOT NULL,
    [custody_proof] nvarchar(max) NOT NULL,
    [reserve_proof] nvarchar(max) NOT NULL,
    [issuance_rules] nvarchar(max) NOT NULL,
    [redemption_rules] nvarchar(max) NOT NULL,
    [underlying_asset_ref] nvarchar(max) NOT NULL,
    [token_contract_address] nvarchar(max) NOT NULL,
    [mint_transaction_hash] nvarchar(max) NOT NULL,
    [tokenised_amount] decimal(38,18) NOT NULL,
    [validation_results] nvarchar(max) NOT NULL,
    [actor] nvarchar(256) NOT NULL,
    [initiated_by] nvarchar(64) NOT NULL,
    [approvals] nvarchar(max) NOT NULL,
    [evidence_hash] nvarchar(max) NOT NULL,
    [tokenised_at] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [completed_at] datetime2 NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_tokenisation_records] PRIMARY KEY ([tokenisation_id])
);
END
GO

IF OBJECT_ID(N'fabric.assets', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[assets] (
    [asset_id] nvarchar(64) NOT NULL,
    [asset_name] nvarchar(256) NOT NULL,
    [symbol] nvarchar(32) NOT NULL,
    [asset_type] nvarchar(64) NOT NULL,
    [asset_class] nvarchar(64) NOT NULL,
    [issuer_entity_id] nvarchar(64) NOT NULL,
    [lifecycle_state] nvarchar(64) NOT NULL,
    [jurisdictions] nvarchar(max) NOT NULL,
    [custody_model] nvarchar(64) NOT NULL,
    [issuance_model] nvarchar(64) NOT NULL,
    [redemption_model] nvarchar(64) NOT NULL,
    [supply_policy] nvarchar(max) NOT NULL,
    [transfer_rules] nvarchar(max) NOT NULL,
    [risk_declaration] nvarchar(max) NOT NULL,
    [legal_documentation] nvarchar(max) NOT NULL,
    [reserve_proof] nvarchar(max) NOT NULL,
    [compliance_disclosures] nvarchar(max) NOT NULL,
    [requested_capabilities] nvarchar(max) NOT NULL,
    [target_platforms] nvarchar(max) NOT NULL,
    [total_supply] decimal(38,18) NOT NULL,
    [circulating_supply] decimal(38,18) NOT NULL,
    [frozen_supply] decimal(38,18) NOT NULL,
    [denomination_currency] nvarchar(16) NOT NULL,
    [is_transferable] bit NOT NULL,
    [is_mintable] bit NOT NULL,
    [is_burnable] bit NOT NULL,
    [is_freezable] bit NOT NULL,
    [capability_contract_id] nvarchar(64) NOT NULL,
    [liquidity_profile_id] nvarchar(64) NOT NULL,
    [current_risk_score] decimal(5,2) NOT NULL,
    [current_risk_tier] nvarchar(32) NOT NULL,
    [metadata] nvarchar(max) NOT NULL,
    [created_by] nvarchar(64) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [activated_at] datetime2 NULL,
    [dissolved_at] datetime2 NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_assets] PRIMARY KEY ([asset_id])
);
END
GO

IF OBJECT_ID(N'fabric.audit_sentinel_operators', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[audit_sentinel_operators] (
    [id] uniqueidentifier NOT NULL,
    [audit_id] nvarchar(100) NOT NULL,
    [prune_job_id] nvarchar(100) NOT NULL,
    [operator_id] nvarchar(100) NOT NULL,
    [operator_name] nvarchar(255) NOT NULL,
    [operator_email] nvarchar(255) NULL,
    [operator_type] nvarchar(50) NULL,
    [operator_role] nvarchar(100) NULL,
    [action_type] nvarchar(50) NOT NULL,
    [previous_state_json] nvarchar(max) NULL,
    [new_state_json] nvarchar(max) NULL,
    [previous_is_active] bit NULL,
    [new_is_active] bit NULL,
    [previous_is_authorized] bit NULL,
    [new_is_authorized] bit NULL,
    [api_key_revoked] bit NOT NULL,
    [access_token_revoked] bit NOT NULL,
    [sentinel_role_disabled] bit NOT NULL,
    [reason] nvarchar(1000) NOT NULL,
    [reason_category] nvarchar(50) NULL,
    [krpt_actions_reviewed] int NOT NULL,
    [krpt_anomalies_found] int NOT NULL,
    [krpt_review_notes] nvarchar(max) NULL,
    [performed_by] nvarchar(100) NOT NULL,
    [performed_by_role] nvarchar(100) NULL,
    [approved_by] nvarchar(100) NULL,
    [approved_at] datetime2 NULL,
    [ceo_approval_required] bit NOT NULL,
    [ceo_approved] bit NULL,
    [ceo_approved_by] nvarchar(100) NULL,
    [ceo_approved_at] datetime2 NULL,
    [success] bit NOT NULL,
    [error_message] nvarchar(2000) NULL,
    [is_dry_run] bit NOT NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [completed_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_audit_sentinel_operators] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.audit_visibility_repairs', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[audit_visibility_repairs] (
    [id] uniqueidentifier NOT NULL,
    [repair_job_id] nvarchar(100) NOT NULL,
    [operation_type] nvarchar(50) NOT NULL,
    [target_entity_type] nvarchar(50) NOT NULL,
    [target_entity_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(34) NULL,
    [uetr] nvarchar(36) NULL,
    [vault_id] nvarchar(100) NULL,
    [beneficiary_id] nvarchar(100) NULL,
    [bank_code] nvarchar(20) NULL,
    [bank_name] nvarchar(255) NULL,
    [previous_state] nvarchar(50) NOT NULL,
    [new_state] nvarchar(50) NOT NULL,
    [previous_visibility_status] nvarchar(50) NULL,
    [new_visibility_status] nvarchar(50) NULL,
    [amount] decimal(18,2) NULL,
    [currency] nvarchar(3) NULL,
    [repair_action] nvarchar(100) NOT NULL,
    [repair_details] nvarchar(max) NULL,
    [sql_executed] nvarchar(max) NULL,
    [affected_rows] int NOT NULL,
    [operator_id] nvarchar(100) NOT NULL,
    [operator_name] nvarchar(255) NULL,
    [operator_role] nvarchar(100) NULL,
    [is_idempotent] bit NOT NULL,
    [idempotency_key] nvarchar(100) NULL,
    [was_already_repaired] bit NOT NULL,
    [success] bit NOT NULL,
    [error_message] nvarchar(1000) NULL,
    [kore_chain_anchor_hash] nvarchar(66) NULL,
    [kore_chain_block_number] nvarchar(20) NULL,
    [ull_broadcast_id] nvarchar(100) NULL,
    [sentinel_trigger_id] nvarchar(100) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [completed_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_audit_visibility_repairs] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'invariants.axiomatic_state_machines', N'U') IS NULL
BEGIN
CREATE TABLE [invariants].[axiomatic_state_machines] (
    [id] uniqueidentifier NOT NULL,
    [machine_code] nvarchar(50) NOT NULL,
    [name] nvarchar(255) NOT NULL,
    [description] nvarchar(2000) NULL,
    [current_state] nvarchar(50) NOT NULL,
    [previous_state] nvarchar(50) NULL,
    [is_converged] bit NOT NULL,
    [converged_at] datetime2 NULL,
    [terminal_state] nvarchar(50) NULL,
    [kore_id] uniqueidentifier NULL,
    [uetr] uniqueidentifier NULL,
    [vault_id] nvarchar(34) NULL,
    [state_definition_json] nvarchar(max) NOT NULL,
    [transition_history_json] nvarchar(max) NULL,
    [context_json] nvarchar(max) NULL,
    [transition_count] int NOT NULL,
    [last_transition_at] datetime2 NULL,
    [sla_deadline] datetime2 NULL,
    [sla_breached] bit NOT NULL,
    [is_locked] bit NOT NULL,
    [locked_at] datetime2 NULL,
    [correlation_id] uniqueidentifier NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_axiomatic_state_machines] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.bank_applications', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_applications] (
    [ApplicationId] nvarchar(64) NOT NULL,
    [InstitutionName] nvarchar(256) NOT NULL,
    [InstitutionType] nvarchar(64) NOT NULL,
    [SwiftBic] nvarchar(16) NOT NULL,
    [LegalEntityIdentifier] nvarchar(32) NOT NULL,
    [RegistrationNumber] nvarchar(64) NOT NULL,
    [JurisdictionCountry] nvarchar(4) NOT NULL,
    [HeadquartersAddress] nvarchar(512) NOT NULL,
    [Website] nvarchar(256) NOT NULL,
    [RailsCapabilities] nvarchar(max) NOT NULL,
    [ContactMatrix] nvarchar(max) NOT NULL,
    [ComplianceStack] nvarchar(max) NOT NULL,
    [IpRanges] nvarchar(max) NOT NULL,
    [RequestedModules] nvarchar(max) NOT NULL,
    [Documents] nvarchar(max) NOT NULL,
    [RiskScore] decimal(5,2) NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'draft',
    [ValidationResult] nvarchar(64) NOT NULL,
    [ValidationDetails] nvarchar(max) NOT NULL,
    [IdempotencyKey] nvarchar(128) NOT NULL,
    [SubmittedByEmail] nvarchar(256) NOT NULL,
    [SubmittedByName] nvarchar(256) NOT NULL,
    [SubmittedByIp] nvarchar(64) NOT NULL,
    [ReviewedBy] nvarchar(256) NOT NULL,
    [ReviewNotes] nvarchar(2048) NOT NULL,
    [TrackingUrl] nvarchar(512) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [SubmittedAt] datetime2 NULL,
    [ReviewedAt] datetime2 NULL,
    [ActivatedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_bank_applications] PRIMARY KEY ([ApplicationId])
);
END
GO

IF OBJECT_ID(N'fabric.bank_onboarding_monitoring_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_onboarding_monitoring_events] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(64) NOT NULL,
    [Severity] nvarchar(32) NOT NULL,
    [Message] nvarchar(512) NOT NULL,
    [MetricsData] nvarchar(max) NOT NULL,
    [Source] nvarchar(128) NOT NULL,
    [AlertSent] bit NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    CONSTRAINT [PK_bank_onboarding_monitoring_events] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.BridgeCreditApprovals', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[BridgeCreditApprovals] (
    [ApprovalId] nvarchar(50) NOT NULL,
    [KoreId] nvarchar(200) NOT NULL,
    [Amount] decimal(18,4) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [TenorHours] int NOT NULL,
    [Tenor] nvarchar(20) NOT NULL,
    [FullySecured] bit NOT NULL,
    [AutoCancelOnPosting] bit NOT NULL,
    [IsActive] bit NOT NULL,
    [ApprovedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NOT NULL,
    [CancelledAt] datetime2 NULL,
    [CancellationReason] nvarchar(500) NULL,
    [LickSignature] nvarchar(500) NOT NULL,
    CONSTRAINT [PK_BridgeCreditApprovals] PRIMARY KEY ([ApprovalId])
);
END
GO

IF OBJECT_ID(N'fabric.card_network_bins', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[card_network_bins] (
    [id] uniqueidentifier NOT NULL,
    [bin_number] nvarchar(8) NOT NULL,
    [network] nvarchar(64) NOT NULL,
    [issuer_ica] nvarchar(64) NULL,
    [issuer_name] nvarchar(256) NOT NULL,
    [card_type] nvarchar(32) NULL,
    [product_category] nvarchar(64) NULL,
    [bin_range_start] nvarchar(19) NULL,
    [bin_range_end] nvarchar(19) NULL,
    [country_code] nvarchar(2) NULL,
    [authorized_services] nvarchar(512) NULL,
    [is_active] bit NOT NULL,
    [created_at] datetime2 NOT NULL,
    [activated_at] datetime2 NULL,
    [expires_at] datetime2 NULL,
    [credential_json] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_card_network_bins] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'card_issuance.card_stock_batches', N'U') IS NULL
BEGIN
CREATE TABLE [card_issuance].[card_stock_batches] (
    [id] bigint NOT NULL IDENTITY,
    [scheme] nvarchar(50) NOT NULL,
    [product_tier] nvarchar(50) NOT NULL,
    [program_code] nvarchar(100) NOT NULL,
    [supplier] nvarchar(200) NOT NULL,
    [batch_ref] nvarchar(100) NOT NULL,
    [quantity] int NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [received_at] datetime2 NOT NULL,
    [qc_passed_at] datetime2 NULL,
    [locked_at] datetime2 NULL,
    [depleted_at] datetime2 NULL,
    [supplier_invoice_ref] nvarchar(100) NULL,
    [supplier_delivery_note] nvarchar(100) NULL,
    [warehouse_location] nvarchar(200) NULL,
    [bin_range] nvarchar(20) NULL,
    [card_design_ref] nvarchar(100) NULL,
    [chip_type] nvarchar(50) NULL,
    [contactless_enabled] bit NOT NULL,
    [dual_interface] bit NOT NULL,
    [notes] nvarchar(max) NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_card_stock_batches] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.cis_records', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[cis_records] (
    [registration_number] nvarchar(50) NOT NULL,
    [corporation_name] nvarchar(200) NOT NULL,
    [date_of_incorporation] datetime2 NOT NULL,
    [incorporated_city] nvarchar(100) NOT NULL,
    [incorporated_state] nvarchar(100) NOT NULL,
    [incorporated_country] nvarchar(100) NOT NULL,
    [registered_address] nvarchar(500) NOT NULL,
    [mailing_address] nvarchar(500) NOT NULL,
    [bank_name] nvarchar(200) NOT NULL,
    [bank_address] nvarchar(200) NOT NULL,
    [swift_code] nvarchar(50) NOT NULL,
    [account_name] nvarchar(200) NOT NULL,
    [local_bank_id] nvarchar(100) NOT NULL,
    [bank_officer] nvarchar(200) NOT NULL,
    [bank_notes] nvarchar(max) NOT NULL,
    [certification_date] datetime2 NOT NULL,
    [certifying_officer] nvarchar(200) NOT NULL,
    [kyc_verified] bit NOT NULL,
    [aml_cleared] bit NOT NULL,
    [risk_level] nvarchar(50) NOT NULL,
    [last_verification_date] datetime2 NULL,
    [verification_officer] nvarchar(200) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_cis_records] PRIMARY KEY ([registration_number])
);
END
GO

IF OBJECT_ID(N'fabric.compliance_policies', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[compliance_policies] (
    [PolicyId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [Framework] nvarchar(64) NOT NULL,
    [ControlId] nvarchar(128) NOT NULL,
    [ControlName] nvarchar(256) NOT NULL,
    [Description] nvarchar(512) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [MappedControls] nvarchar(max) NOT NULL,
    [Assessor] nvarchar(256) NOT NULL,
    [LastAssessedAt] datetime2 NULL,
    [NextAssessmentAt] datetime2 NULL,
    [Version] int NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_compliance_policies] PRIMARY KEY ([PolicyId])
);
END
GO

IF OBJECT_ID(N'fabric.config_map_entries', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[config_map_entries] (
    [EntryId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [ConfigType] nvarchar(64) NOT NULL,
    [ConfigKey] nvarchar(256) NOT NULL,
    [ConfigValue] nvarchar(max) NOT NULL,
    [Version] int NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'active',
    [ModifiedBy] nvarchar(256) NOT NULL,
    [ChangeReason] nvarchar(512) NOT NULL,
    [PreviousValue] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_config_map_entries] PRIMARY KEY ([EntryId])
);
END
GO

IF OBJECT_ID(N'fabric.country_application_audit_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[country_application_audit_events] (
    [id] bigint NOT NULL IDENTITY,
    [application_id] nvarchar(max) NOT NULL,
    [event_type] nvarchar(max) NOT NULL,
    [actor] nvarchar(max) NOT NULL,
    [event_data] nvarchar(max) NOT NULL,
    [ip_address] nvarchar(max) NOT NULL,
    [audit_hash] nvarchar(max) NOT NULL,
    [occurred_at] datetime2 NOT NULL,
    CONSTRAINT [PK_country_application_audit_events] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.country_application_documents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[country_application_documents] (
    [document_id] nvarchar(450) NOT NULL,
    [application_id] nvarchar(max) NOT NULL,
    [file_name] nvarchar(max) NOT NULL,
    [content_type] nvarchar(max) NOT NULL,
    [file_size_bytes] bigint NOT NULL,
    [file_hash] nvarchar(max) NOT NULL,
    [blob_storage_path] nvarchar(max) NOT NULL,
    [scan_status] nvarchar(max) NOT NULL,
    [document_type] nvarchar(max) NOT NULL,
    [is_encrypted] bit NOT NULL,
    [legal_hold] bit NOT NULL,
    [retention_days] int NOT NULL,
    [uploaded_at] datetime2 NOT NULL,
    [expires_at] datetime2 NOT NULL,
    CONSTRAINT [PK_country_application_documents] PRIMARY KEY ([document_id])
);
END
GO

IF OBJECT_ID(N'fabric.country_application_state_transitions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[country_application_state_transitions] (
    [id] bigint NOT NULL IDENTITY,
    [application_id] nvarchar(max) NOT NULL,
    [from_state] nvarchar(max) NOT NULL,
    [to_state] nvarchar(max) NOT NULL,
    [triggered_by] nvarchar(max) NOT NULL,
    [reason] nvarchar(max) NOT NULL,
    [audit_hash] nvarchar(max) NOT NULL,
    [transitioned_at] datetime2 NOT NULL,
    CONSTRAINT [PK_country_application_state_transitions] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.country_applications', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[country_applications] (
    [application_id] nvarchar(450) NOT NULL,
    [legal_name] nvarchar(max) NOT NULL,
    [short_name] nvarchar(max) NOT NULL,
    [jurisdiction] nvarchar(max) NOT NULL,
    [capital] nvarchar(max) NOT NULL,
    [official_gov_domain] nvarchar(max) NOT NULL,
    [official_finance_domain] nvarchar(max) NOT NULL,
    [central_bank_domain] nvarchar(max) NOT NULL,
    [contact_ops_email] nvarchar(max) NOT NULL,
    [contact_treasury_ops_email] nvarchar(max) NOT NULL,
    [contact_escalation_email] nvarchar(max) NOT NULL,
    [contact_management_email] nvarchar(max) NOT NULL,
    [requested_capabilities] nvarchar(max) NOT NULL,
    [ip_ranges] nvarchar(max) NOT NULL,
    [documents_json] nvarchar(max) NOT NULL,
    [certificates_json] nvarchar(max) NOT NULL,
    [ministry_list] nvarchar(max) NOT NULL,
    [constitutional_model] nvarchar(max) NOT NULL,
    [elections_authority] nvarchar(max) NULL,
    [risk_score] int NOT NULL,
    [validation_status] nvarchar(max) NOT NULL,
    [state] nvarchar(max) NOT NULL,
    [tracking_token] nvarchar(max) NOT NULL,
    [submitted_by_email] nvarchar(max) NOT NULL,
    [submitted_by_name] nvarchar(max) NOT NULL,
    [submitted_by_ip] nvarchar(max) NOT NULL,
    [reviewer_id] nvarchar(max) NULL,
    [reviewer_team] nvarchar(max) NULL,
    [review_notes] nvarchar(max) NULL,
    [rejection_reason] nvarchar(max) NULL,
    [idempotency_key] nvarchar(max) NOT NULL,
    [audit_hash] nvarchar(max) NOT NULL,
    [submitted_at] datetime2 NULL,
    [reviewed_at] datetime2 NULL,
    [validated_at] datetime2 NULL,
    [provisioned_at] datetime2 NULL,
    [activated_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_country_applications] PRIMARY KEY ([application_id])
);
END
GO

IF OBJECT_ID(N'fabric.credential_lifecycle_entries', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[credential_lifecycle_entries] (
    [EntryId] nvarchar(64) NOT NULL,
    [CredentialId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [Action] nvarchar(64) NOT NULL,
    [Reason] nvarchar(256) NOT NULL,
    [PreviousStatus] nvarchar(64) NOT NULL,
    [NewStatus] nvarchar(64) NOT NULL,
    [ScheduledAt] datetime2 NULL,
    [ExecutedAt] datetime2 NULL,
    [NextRotationAt] datetime2 NULL,
    [InitiatedBy] nvarchar(256) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_credential_lifecycle_entries] PRIMARY KEY ([EntryId])
);
END
GO

IF OBJECT_ID(N'fabric.credential_registry', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[credential_registry] (
    [id] uniqueidentifier NOT NULL,
    [entity_id] nvarchar(128) NOT NULL,
    [credential_type] nvarchar(64) NOT NULL,
    [credential_json] nvarchar(max) NOT NULL,
    [is_active] bit NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [expires_at] datetime2 NULL,
    [issuing_authority] nvarchar(256) NULL,
    [regulatory_framework] nvarchar(512) NULL,
    [credential_signature] nvarchar(512) NULL,
    CONSTRAINT [PK_credential_registry] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.credit_line_transactions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[credit_line_transactions] (
    [id] uniqueidentifier NOT NULL,
    [credit_line_id] nvarchar(50) NOT NULL,
    [transaction_type] nvarchar(50) NOT NULL,
    [amount] decimal(28,8) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [linked_transfer_id] nvarchar(100) NULL,
    [linked_treasury_transfer_id] uniqueidentifier NULL,
    [description] nvarchar(500) NULL,
    [status] nvarchar(50) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [posted_at] datetime2 NULL,
    [operation_kore_id] nvarchar(100) NULL,
    [uetr] nvarchar(100) NULL,
    [audit_tags] nvarchar(500) NULL,
    CONSTRAINT [PK_credit_line_transactions] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.CreditLineGovernanceRules', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[CreditLineGovernanceRules] (
    [KoreId] nvarchar(200) NOT NULL,
    [RuleId] nvarchar(50) NOT NULL,
    [RequiredSettlementStatus] int NOT NULL,
    [AccelerationWindowHours] int NOT NULL,
    [Action] int NOT NULL,
    [BlockLongTermCredit] bit NOT NULL,
    [AllowBridgeCreditOnly] bit NOT NULL,
    [BridgeCreditTenor] nvarchar(20) NOT NULL,
    [BridgeCreditFullySecured] bit NOT NULL,
    [AutoCancelOnPosting] bit NOT NULL,
    [DebtKillStrategy] nvarchar(100) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [LickSignature] nvarchar(500) NOT NULL,
    CONSTRAINT [PK_CreditLineGovernanceRules] PRIMARY KEY ([KoreId])
);
END
GO

IF OBJECT_ID(N'fabric.crypto_balances', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[crypto_balances] (
    [id] uniqueidentifier NOT NULL,
    [wallet_id] nvarchar(100) NOT NULL,
    [symbol] nvarchar(20) NOT NULL,
    [network] nvarchar(50) NOT NULL,
    [total_balance] decimal(28,18) NOT NULL,
    [available_balance] decimal(28,18) NOT NULL,
    [pending_balance] decimal(28,18) NOT NULL,
    [staked_balance] decimal(28,18) NOT NULL,
    [usd_value] decimal(18,2) NOT NULL,
    [last_updated] datetime2 NOT NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_crypto_balances] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.crypto_deposit_addresses', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[crypto_deposit_addresses] (
    [id] uniqueidentifier NOT NULL,
    [wallet_id] nvarchar(100) NOT NULL,
    [address] nvarchar(255) NOT NULL,
    [network] nvarchar(50) NOT NULL,
    [memo] nvarchar(255) NULL,
    [is_active] bit NOT NULL,
    [created_at] datetime2 NOT NULL,
    [expires_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_crypto_deposit_addresses] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.crypto_exchange_quotes', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[crypto_exchange_quotes] (
    [id] uniqueidentifier NOT NULL,
    [quote_id] nvarchar(100) NOT NULL,
    [from_symbol] nvarchar(20) NOT NULL,
    [to_symbol] nvarchar(20) NOT NULL,
    [from_amount] decimal(28,18) NOT NULL,
    [to_amount] decimal(28,18) NOT NULL,
    [exchange_rate] decimal(28,18) NOT NULL,
    [fee] decimal(28,18) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [expires_at] datetime2 NOT NULL,
    [executed_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_crypto_exchange_quotes] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.crypto_staking_records', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[crypto_staking_records] (
    [id] uniqueidentifier NOT NULL,
    [staking_id] nvarchar(100) NOT NULL,
    [wallet_id] nvarchar(100) NOT NULL,
    [symbol] nvarchar(20) NOT NULL,
    [amount] decimal(28,18) NOT NULL,
    [apy] decimal(10,4) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [staked_at] datetime2 NOT NULL,
    [unlock_at] datetime2 NOT NULL,
    [unstaked_at] datetime2 NULL,
    [rewards_earned] decimal(28,18) NOT NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_crypto_staking_records] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.crypto_transactions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[crypto_transactions] (
    [id] uniqueidentifier NOT NULL,
    [transaction_id] nvarchar(100) NOT NULL,
    [tx_hash] nvarchar(255) NULL,
    [wallet_id] nvarchar(100) NOT NULL,
    [transaction_type] nvarchar(50) NOT NULL,
    [amount] decimal(28,18) NOT NULL,
    [symbol] nvarchar(20) NOT NULL,
    [network] nvarchar(50) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [from_address] nvarchar(255) NULL,
    [to_address] nvarchar(255) NULL,
    [fee] decimal(28,18) NOT NULL,
    [confirmations] int NOT NULL,
    [block_number] bigint NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [confirmed_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_crypto_transactions] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.DeadManSwitchCheckIns', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[DeadManSwitchCheckIns] (
    [Id] uniqueidentifier NOT NULL,
    [CheckInId] nvarchar(100) NOT NULL,
    [UserId] nvarchar(200) NOT NULL,
    [CheckInTime] datetime2 NOT NULL,
    [WindowId] int NOT NULL,
    [SourceIp] nvarchar(100) NOT NULL,
    [UserAgent] nvarchar(500) NOT NULL,
    [CodewordVerified] bit NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    CONSTRAINT [PK_DeadManSwitchCheckIns] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.DeadManSwitchConfigs', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[DeadManSwitchConfigs] (
    [Id] uniqueidentifier NOT NULL,
    [UserId] nvarchar(200) NOT NULL,
    [Enabled] bit NOT NULL,
    [CodewordHash] nvarchar(128) NOT NULL,
    [MissedCheckInThresholdHours] int NOT NULL,
    [WarningThresholdHours] int NOT NULL,
    [CheckInWindowsJson] nvarchar(max) NOT NULL,
    [DestinationsJson] nvarchar(max) NOT NULL,
    [NotificationContactsJson] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(200) NOT NULL,
    CONSTRAINT [PK_DeadManSwitchConfigs] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.entity_applications', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_applications] (
    [ApplicationId] nvarchar(64) NOT NULL,
    [EntityName] nvarchar(256) NOT NULL,
    [EntityClass] nvarchar(64) NOT NULL,
    [RegulatoryStatus] nvarchar(64) NOT NULL,
    [Licenses] nvarchar(max) NOT NULL,
    [ServicesProvided] nvarchar(max) NOT NULL,
    [IntegrationsRequired] nvarchar(max) NOT NULL,
    [IpRanges] nvarchar(max) NOT NULL,
    [Contacts] nvarchar(max) NOT NULL,
    [TechnicalCapabilities] nvarchar(max) NOT NULL,
    [SecurityModel] nvarchar(max) NOT NULL,
    [CompliancePosture] nvarchar(max) NOT NULL,
    [RequestedPermissions] nvarchar(max) NOT NULL,
    [Documents] nvarchar(max) NOT NULL,
    [RiskScore] decimal(5,2) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [ValidationState] nvarchar(64) NOT NULL,
    [ValidationDetails] nvarchar(max) NOT NULL,
    [IdempotencyKey] nvarchar(128) NOT NULL,
    [SubmittedByEmail] nvarchar(256) NOT NULL,
    [SubmittedByName] nvarchar(256) NOT NULL,
    [SubmittedByIp] nvarchar(64) NOT NULL,
    [ReviewedBy] nvarchar(256) NOT NULL,
    [ReviewNotes] nvarchar(1024) NOT NULL,
    [Website] nvarchar(256) NOT NULL,
    [DomainName] nvarchar(128) NOT NULL,
    [HeadquartersAddress] nvarchar(512) NOT NULL,
    [JurisdictionCountry] nvarchar(128) NOT NULL,
    [RegistrationNumber] nvarchar(128) NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [SubmittedAt] datetime2 NULL,
    [ReviewedAt] datetime2 NULL,
    [ActivatedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_entity_applications] PRIMARY KEY ([ApplicationId])
);
END
GO

IF OBJECT_ID(N'fabric.entity_metrics_snapshots', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_metrics_snapshots] (
    [Id] bigint NOT NULL IDENTITY,
    [EntityId] nvarchar(64) NOT NULL,
    [IntegrationId] nvarchar(64) NOT NULL,
    [LatencyMs] decimal(10,2) NOT NULL,
    [ErrorRate] decimal(5,4) NOT NULL,
    [ThroughputRpm] bigint NOT NULL,
    [RetryCount] bigint NOT NULL,
    [HealthStatus] nvarchar(32) NOT NULL,
    [DetailedMetrics] nvarchar(max) NOT NULL,
    [AnomalyDetection] nvarchar(max) NOT NULL,
    [RecordedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_entity_metrics_snapshots] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.entity_security_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_security_events] (
    [Id] bigint NOT NULL IDENTITY,
    [EntityId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(128) NOT NULL,
    [Severity] nvarchar(32) NOT NULL,
    [EventData] nvarchar(max) NOT NULL,
    [SourceIp] nvarchar(64) NOT NULL,
    [UserAgent] nvarchar(256) NOT NULL,
    [ActionTaken] nvarchar(32) NOT NULL,
    [CorrelationId] nvarchar(64) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [IsImmutable] bit NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    [RetentionExpiresAt] datetime2 NOT NULL,
    CONSTRAINT [PK_entity_security_events] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'ops.event_dedupe', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[event_dedupe] (
    [id] uniqueidentifier NOT NULL,
    [event_id] uniqueidentifier NOT NULL,
    [event_type] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [idempotency_key] nvarchar(255) NULL,
    [dedupe_hash] nvarchar(128) NOT NULL,
    [first_seen_at] datetime2 NOT NULL,
    [last_seen_at] datetime2 NULL,
    [occurrence_count] int NOT NULL,
    [processed] bit NOT NULL,
    [processed_at] datetime2 NULL,
    [processing_result] nvarchar(50) NULL,
    [result_state] nvarchar(50) NULL,
    [source_system] nvarchar(100) NULL,
    [source_component] nvarchar(100) NULL,
    [expires_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    CONSTRAINT [PK_event_dedupe] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'ops.event_inbox', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[event_inbox] (
    [id] uniqueidentifier NOT NULL,
    [event_id] uniqueidentifier NOT NULL,
    [event_type] nvarchar(100) NOT NULL,
    [event_version] nvarchar(20) NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [timestamp_utc] datetime2 NOT NULL,
    [source_system] nvarchar(100) NOT NULL,
    [source_component] nvarchar(100) NOT NULL,
    [source_instance] nvarchar(100) NULL,
    [severity] nvarchar(20) NOT NULL,
    [state_hint] nvarchar(50) NULL,
    [payload_json] nvarchar(max) NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [idempotency_key] nvarchar(255) NULL,
    [causation_id] uniqueidentifier NULL,
    [trace_id] nvarchar(100) NULL,
    [span_id] nvarchar(100) NULL,
    [status] nvarchar(20) NOT NULL,
    [processed_at] datetime2 NULL,
    [processing_attempts] int NOT NULL,
    [last_attempt_at] datetime2 NULL,
    [last_error] nvarchar(2000) NULL,
    [next_retry_at] datetime2 NULL,
    [dead_lettered] bit NOT NULL,
    [dead_lettered_at] datetime2 NULL,
    [dead_letter_reason] nvarchar(500) NULL,
    [received_at] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_event_inbox] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'ops.evidence_pack', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[evidence_pack] (
    [id] uniqueidentifier NOT NULL,
    [evidence_pack_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(100) NULL,
    [correlation_id] uniqueidentifier NULL,
    [transaction_id] nvarchar(100) NULL,
    [case_id] uniqueidentifier NULL,
    [freeze_id] uniqueidentifier NULL,
    [mismatch_id] uniqueidentifier NULL,
    [pack_type] nvarchar(50) NOT NULL,
    [pack_description] nvarchar(2000) NULL,
    [blob_container] nvarchar(100) NOT NULL,
    [blob_path] nvarchar(500) NOT NULL,
    [pack_hash] nvarchar(128) NOT NULL,
    [pack_size_bytes] bigint NOT NULL,
    [pack_format] nvarchar(20) NOT NULL,
    [document_count] int NOT NULL,
    [contents_manifest_json] nvarchar(max) NULL,
    [time_range_from] datetime2 NULL,
    [time_range_to] datetime2 NULL,
    [created_by_system] nvarchar(100) NULL,
    [created_by_component] nvarchar(100) NULL,
    [triggered_by_user] nvarchar(100) NULL,
    [triggered_by_rule_id] uniqueidentifier NULL,
    [retention_days] int NOT NULL,
    [expires_at] datetime2 NULL,
    [legal_hold] bit NOT NULL,
    [legal_hold_applied_at] datetime2 NULL,
    [legal_hold_applied_by] nvarchar(100) NULL,
    [legal_hold_reason] nvarchar(500) NULL,
    [required_role] nvarchar(100) NULL,
    [authorized_users_json] nvarchar(max) NULL,
    [access_log_json] nvarchar(max) NULL,
    [blockchain_anchor_tx] nvarchar(128) NULL,
    [blockchain_anchor_at] datetime2 NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_evidence_pack] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'railsync.external_event', N'U') IS NULL
BEGIN
CREATE TABLE [railsync].[external_event] (
    [id] uniqueidentifier NOT NULL,
    [external_event_id] nvarchar(128) NOT NULL,
    [source] nvarchar(50) NOT NULL,
    [event_type] nvarchar(100) NOT NULL,
    [received_at] datetime2 NOT NULL,
    [event_time_raw] datetime2 NULL,
    [raw_payload] nvarchar(max) NOT NULL,
    [normalized_payload] nvarchar(max) NULL,
    [idempotency_key] nvarchar(255) NOT NULL,
    [payload_hash] nvarchar(128) NOT NULL,
    [uetr] uniqueidentifier NULL,
    [transaction_reference] nvarchar(100) NULL,
    [amount] decimal(20,4) NULL,
    [currency] nvarchar(3) NULL,
    [value_date] datetime2 NULL,
    [sender_bic] nvarchar(11) NULL,
    [receiver_bic] nvarchar(11) NULL,
    [account_number] nvarchar(50) NULL,
    [statement_id] nvarchar(100) NULL,
    [statement_line_index] int NULL,
    [processed] bit NOT NULL,
    [processed_at] datetime2 NULL,
    [processing_result] nvarchar(50) NULL,
    [processing_error] nvarchar(2000) NULL,
    [occurrence_count] int NOT NULL,
    [last_seen_at] datetime2 NULL,
    [correlation_id] uniqueidentifier NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_external_event] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.fabric_crypto_relay_withdrawals', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[fabric_crypto_relay_withdrawals] (
    [id] uniqueidentifier NOT NULL,
    [idempotency_key] nvarchar(500) NOT NULL,
    [tx_hash] nvarchar(255) NULL,
    [symbol] nvarchar(20) NOT NULL,
    [amount] decimal(38,18) NOT NULL,
    [destination_address] nvarchar(255) NOT NULL,
    [vault_id] nvarchar(100) NULL,
    [network] nvarchar(50) NULL,
    [status] nvarchar(50) NOT NULL,
    [confirmations] int NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_fabric_crypto_relay_withdrawals] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.fabric_ledger_audit_entries', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[fabric_ledger_audit_entries] (
    [id] uniqueidentifier NOT NULL,
    [audit_id] nvarchar(100) NOT NULL,
    [action] nvarchar(100) NOT NULL,
    [actor_id] nvarchar(200) NOT NULL,
    [resource_type] nvarchar(100) NOT NULL,
    [resource_id] nvarchar(200) NOT NULL,
    [old_value] nvarchar(max) NULL,
    [new_value] nvarchar(max) NULL,
    [ip_address] nvarchar(100) NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    [idempotency_key] nvarchar(200) NOT NULL,
    [payload_hash] nvarchar(64) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [execution_mode] nvarchar(20) NOT NULL,
    [context_json] nvarchar(max) NOT NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_fabric_ledger_audit_entries] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.fabric_ledger_entries', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[fabric_ledger_entries] (
    [id] uniqueidentifier NOT NULL,
    [entry_id] nvarchar(100) NOT NULL,
    [entry_type] nvarchar(100) NOT NULL,
    [account_id] nvarchar(200) NOT NULL,
    [amount] decimal(28,10) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [debit_account] nvarchar(200) NOT NULL,
    [credit_account] nvarchar(200) NOT NULL,
    [reference] nvarchar(200) NOT NULL,
    [description] nvarchar(1000) NULL,
    [ledger_hash] nvarchar(64) NOT NULL,
    [idempotency_key] nvarchar(200) NOT NULL,
    [payload_hash] nvarchar(64) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [execution_mode] nvarchar(20) NOT NULL,
    [metadata_json] nvarchar(max) NOT NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_fabric_ledger_entries] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.fabric_ledger_reconciliations', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[fabric_ledger_reconciliations] (
    [id] uniqueidentifier NOT NULL,
    [reconciliation_id] nvarchar(100) NOT NULL,
    [source_ledger] nvarchar(200) NOT NULL,
    [target_ledger] nvarchar(200) NOT NULL,
    [window_start] datetime2 NOT NULL,
    [window_end] datetime2 NOT NULL,
    [matched_entries] int NOT NULL,
    [unmatched_entries] int NOT NULL,
    [discrepancies_json] nvarchar(max) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [progress_percent] int NOT NULL,
    [idempotency_key] nvarchar(200) NOT NULL,
    [payload_hash] nvarchar(64) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [execution_mode] nvarchar(20) NOT NULL,
    [started_at] datetime2 NOT NULL,
    [completed_at] datetime2 NULL,
    CONSTRAINT [PK_fabric_ledger_reconciliations] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.fabric_ledger_transactions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[fabric_ledger_transactions] (
    [id] uniqueidentifier NOT NULL,
    [log_id] nvarchar(100) NOT NULL,
    [transaction_id] nvarchar(200) NOT NULL,
    [transaction_type] nvarchar(100) NOT NULL,
    [source_account] nvarchar(200) NOT NULL,
    [destination_account] nvarchar(200) NOT NULL,
    [amount] decimal(28,10) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [transaction_hash] nvarchar(64) NOT NULL,
    [idempotency_key] nvarchar(200) NOT NULL,
    [payload_hash] nvarchar(64) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [execution_mode] nvarchar(20) NOT NULL,
    [metadata_json] nvarchar(max) NOT NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_fabric_ledger_transactions] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'invariants.foundational_invariants', N'U') IS NULL
BEGIN
CREATE TABLE [invariants].[foundational_invariants] (
    [id] uniqueidentifier NOT NULL,
    [invariant_code] nvarchar(50) NOT NULL,
    [name] nvarchar(255) NOT NULL,
    [description] nvarchar(2000) NOT NULL,
    [category] nvarchar(50) NOT NULL,
    [enforcement_level] nvarchar(20) NOT NULL,
    [is_active] bit NOT NULL,
    [is_locked] bit NOT NULL,
    [locked_at] datetime2 NULL,
    [locked_by] nvarchar(100) NULL,
    [validation_expression] nvarchar(max) NULL,
    [violation_message] nvarchar(1000) NOT NULL,
    [violation_severity] nvarchar(20) NOT NULL,
    [violation_action] nvarchar(30) NOT NULL,
    [violation_count] bigint NOT NULL,
    [last_violation_at] datetime2 NULL,
    [configuration_json] nvarchar(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [version] int NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_foundational_invariants] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.GatewayOverrides', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[GatewayOverrides] (
    [Rail] nvarchar(50) NOT NULL,
    [Url] nvarchar(500) NOT NULL,
    [Method] nvarchar(100) NOT NULL,
    [SetAt] datetime2 NOT NULL,
    CONSTRAINT [PK_GatewayOverrides] PRIMARY KEY ([Rail])
);
END
GO

IF OBJECT_ID(N'fabric.governance_audit_logs', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[governance_audit_logs] (
    [Id] bigint NOT NULL IDENTITY,
    [TenantId] nvarchar(64) NOT NULL,
    [Category] nvarchar(64) NOT NULL,
    [EventType] nvarchar(128) NOT NULL,
    [Actor] nvarchar(256) NOT NULL,
    [ResourceType] nvarchar(128) NOT NULL,
    [ResourceId] nvarchar(128) NOT NULL,
    [EventData] nvarchar(max) NOT NULL,
    [PreviousState] nvarchar(max) NOT NULL,
    [NewState] nvarchar(max) NOT NULL,
    [IpAddress] nvarchar(64) NOT NULL,
    [UserAgent] nvarchar(256) NOT NULL,
    [Immutable] bit NOT NULL,
    [RetentionDays] int NOT NULL,
    [IntegrityHash] nvarchar(128) NOT NULL,
    [PreviousHash] nvarchar(128) NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    [RetainUntil] datetime2 NOT NULL,
    CONSTRAINT [PK_governance_audit_logs] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'railsync.idempotency_key', N'U') IS NULL
BEGIN
CREATE TABLE [railsync].[idempotency_key] (
    [id] uniqueidentifier NOT NULL,
    [idempotency_key] nvarchar(255) NOT NULL,
    [source] nvarchar(50) NOT NULL,
    [event_type] nvarchar(100) NOT NULL,
    [first_event_id] uniqueidentifier NOT NULL,
    [first_seen_at] datetime2 NOT NULL,
    [last_seen_at] datetime2 NOT NULL,
    [occurrence_count] int NOT NULL,
    [all_event_ids_json] nvarchar(max) NULL,
    [first_payload_hash] nvarchar(128) NOT NULL,
    [processed] bit NOT NULL,
    [processed_at] datetime2 NULL,
    [processing_result] nvarchar(50) NULL,
    [payment_id] uniqueidentifier NULL,
    [key_components_json] nvarchar(max) NULL,
    [correlation_id] uniqueidentifier NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_idempotency_key] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.Identities', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[Identities] (
    [Id] nvarchar(34) NOT NULL,
    [Username] nvarchar(max) NOT NULL,
    [Email] nvarchar(max) NOT NULL,
    [PasswordHash] varbinary(max) NOT NULL,
    [PasswordSalt] varbinary(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [DisplayNumber] int NOT NULL,
    CONSTRAINT [PK_Identities] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.kingdom_application_audit_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[kingdom_application_audit_events] (
    [id] bigint NOT NULL IDENTITY,
    [application_id] nvarchar(max) NOT NULL,
    [event_type] nvarchar(max) NOT NULL,
    [actor] nvarchar(max) NOT NULL,
    [actor_chain] nvarchar(max) NOT NULL,
    [event_data] nvarchar(max) NOT NULL,
    [ip_address] nvarchar(max) NOT NULL,
    [audit_hash] nvarchar(max) NOT NULL,
    [occurred_at] datetime2 NOT NULL,
    CONSTRAINT [PK_kingdom_application_audit_events] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.kingdom_application_documents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[kingdom_application_documents] (
    [document_id] nvarchar(450) NOT NULL,
    [application_id] nvarchar(max) NOT NULL,
    [file_name] nvarchar(max) NOT NULL,
    [content_type] nvarchar(max) NOT NULL,
    [file_size_bytes] bigint NOT NULL,
    [file_hash] nvarchar(max) NOT NULL,
    [blob_storage_path] nvarchar(max) NOT NULL,
    [scan_status] nvarchar(max) NOT NULL,
    [document_type] nvarchar(max) NOT NULL,
    [is_encrypted] bit NOT NULL,
    [legal_hold] bit NOT NULL,
    [retention_days] int NOT NULL,
    [uploaded_at] datetime2 NOT NULL,
    [expires_at] datetime2 NOT NULL,
    CONSTRAINT [PK_kingdom_application_documents] PRIMARY KEY ([document_id])
);
END
GO

IF OBJECT_ID(N'fabric.kingdom_application_state_transitions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[kingdom_application_state_transitions] (
    [id] bigint NOT NULL IDENTITY,
    [application_id] nvarchar(max) NOT NULL,
    [from_state] nvarchar(max) NOT NULL,
    [to_state] nvarchar(max) NOT NULL,
    [triggered_by] nvarchar(max) NOT NULL,
    [approval_chain] nvarchar(max) NOT NULL,
    [reason] nvarchar(max) NOT NULL,
    [audit_hash] nvarchar(max) NOT NULL,
    [transitioned_at] datetime2 NOT NULL,
    CONSTRAINT [PK_kingdom_application_state_transitions] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.kingdom_applications', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[kingdom_applications] (
    [application_id] nvarchar(450) NOT NULL,
    [legal_name] nvarchar(max) NOT NULL,
    [short_name] nvarchar(max) NOT NULL,
    [jurisdiction] nvarchar(max) NOT NULL,
    [capital] nvarchar(max) NOT NULL,
    [official_gov_domain] nvarchar(max) NOT NULL,
    [official_finance_domain] nvarchar(max) NOT NULL,
    [central_bank_domain] nvarchar(max) NOT NULL,
    [contact_ops_email] nvarchar(max) NOT NULL,
    [contact_treasury_ops_email] nvarchar(max) NOT NULL,
    [contact_escalation_email] nvarchar(max) NOT NULL,
    [contact_management_email] nvarchar(max) NOT NULL,
    [requested_capabilities] nvarchar(max) NOT NULL,
    [ip_ranges] nvarchar(max) NOT NULL,
    [documents_json] nvarchar(max) NOT NULL,
    [certificates_json] nvarchar(max) NOT NULL,
    [monarchy_type] nvarchar(max) NOT NULL,
    [royal_offices] nvarchar(max) NOT NULL,
    [royal_signing_authority] nvarchar(max) NOT NULL,
    [royal_treasury_contact] nvarchar(max) NULL,
    [court_ops_contact] nvarchar(max) NULL,
    [royal_audit_contact] nvarchar(max) NULL,
    [dual_control_required] bit NOT NULL,
    [royal_ca_required] bit NOT NULL,
    [risk_score] int NOT NULL,
    [validation_status] nvarchar(max) NOT NULL,
    [state] nvarchar(max) NOT NULL,
    [tracking_token] nvarchar(max) NOT NULL,
    [submitted_by_email] nvarchar(max) NOT NULL,
    [submitted_by_name] nvarchar(max) NOT NULL,
    [submitted_by_ip] nvarchar(max) NOT NULL,
    [reviewer_id] nvarchar(max) NULL,
    [reviewer_team] nvarchar(max) NULL,
    [review_notes] nvarchar(max) NULL,
    [rejection_reason] nvarchar(max) NULL,
    [gov_approval_status] nvarchar(max) NOT NULL,
    [royal_approval_status] nvarchar(max) NOT NULL,
    [gov_approver_id] nvarchar(max) NULL,
    [royal_approver_id] nvarchar(max) NULL,
    [idempotency_key] nvarchar(max) NOT NULL,
    [audit_hash] nvarchar(max) NOT NULL,
    [submitted_at] datetime2 NULL,
    [reviewed_at] datetime2 NULL,
    [validated_at] datetime2 NULL,
    [gov_approved_at] datetime2 NULL,
    [royal_approved_at] datetime2 NULL,
    [provisioned_at] datetime2 NULL,
    [activated_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_kingdom_applications] PRIMARY KEY ([application_id])
);
END
GO

IF OBJECT_ID(N'fabric.KoreCurrencies', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreCurrencies] (
    [Code] nvarchar(3) NOT NULL,
    [Hex] nvarchar(3) NOT NULL,
    CONSTRAINT [PK_KoreCurrencies] PRIMARY KEY ([Code])
);
END
GO

IF OBJECT_ID(N'fabric.KoreIdTypes', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreIdTypes] (
    [Code] nvarchar(2) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_KoreIdTypes] PRIMARY KEY ([Code])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNationGenesisContexts', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNationGenesisContexts] (
    [ContextId] nvarchar(200) NOT NULL,
    [NetworkName] nvarchar(500) NOT NULL,
    [CurrentState] nvarchar(100) NOT NULL,
    [StateBeforeSuspension] nvarchar(100) NULL,
    [GenesisBlockId] nvarchar(500) NULL,
    [GenesisEpochId] nvarchar(200) NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    [LaunchAuthorizedAtUtc] datetimeoffset NULL,
    [SchemaVersion] nvarchar(20) NOT NULL,
    [UpdatedAtUtc] datetimeoffset NOT NULL,
    CONSTRAINT [PK_KoreNationGenesisContexts] PRIMARY KEY ([ContextId])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNationGenesisIdempotencyCache', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNationGenesisIdempotencyCache] (
    [CacheKey] nvarchar(500) NOT NULL,
    [ResultJson] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    CONSTRAINT [PK_KoreNationGenesisIdempotencyCache] PRIMARY KEY ([CacheKey])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNationGenesisParticipants', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNationGenesisParticipants] (
    [Id] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(200) NOT NULL,
    [DisplayName] nvarchar(500) NOT NULL,
    [Role] nvarchar(100) NOT NULL,
    [EnrollmentState] nvarchar(100) NOT NULL,
    [CertificateThumbprint] nvarchar(500) NULL,
    [KoreIdVerificationRef] nvarchar(500) NULL,
    [GenesisContextId] nvarchar(200) NOT NULL,
    [RegisteredAtUtc] datetimeoffset NOT NULL,
    [LastModifiedAtUtc] datetimeoffset NOT NULL,
    [LastStateChangeReason] nvarchar(1000) NULL,
    [LastModifiedByKoreId] nvarchar(200) NULL,
    CONSTRAINT [PK_KoreNationGenesisParticipants] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNationGenesisTransitions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNationGenesisTransitions] (
    [TransitionId] nvarchar(200) NOT NULL,
    [GenesisBlockId] nvarchar(200) NOT NULL,
    [CorrelationId] nvarchar(200) NOT NULL,
    [ContextId] nvarchar(200) NOT NULL,
    [PreviousState] nvarchar(100) NOT NULL,
    [NextState] nvarchar(100) NOT NULL,
    [Reason] nvarchar(200) NOT NULL,
    [Description] nvarchar(2000) NOT NULL,
    [AuthorizedByKoreId] nvarchar(200) NOT NULL,
    [CoSignatoriesJson] nvarchar(max) NOT NULL,
    [TransitionAtUtc] datetimeoffset NOT NULL,
    [LickSignature] nvarchar(2000) NULL,
    [KoreChainTxId] nvarchar(500) NULL,
    [IsAnchored] bit NOT NULL,
    [MetadataJson] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_KoreNationGenesisTransitions] PRIMARY KEY ([TransitionId])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNetConnectivityIdempotencyCache', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNetConnectivityIdempotencyCache] (
    [Id] nvarchar(500) NOT NULL,
    [ServiceName] nvarchar(100) NOT NULL,
    [CacheKey] nvarchar(300) NOT NULL,
    [CachedValue] nvarchar(200) NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    CONSTRAINT [PK_KoreNetConnectivityIdempotencyCache] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNetCorridors', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNetCorridors] (
    [CorridorId] nvarchar(200) NOT NULL,
    [OriginNodeId] nvarchar(200) NOT NULL,
    [DestinationNodeId] nvarchar(200) NOT NULL,
    [CorridorType] nvarchar(200) NOT NULL,
    [GenesisContextId] nvarchar(200) NOT NULL,
    [AuthorizedByKoreId] nvarchar(200) NOT NULL,
    [State] nvarchar(50) NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    [ActiveSinceUtc] datetimeoffset NULL,
    CONSTRAINT [PK_KoreNetCorridors] PRIMARY KEY ([CorridorId])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNetNodes', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNetNodes] (
    [NodeId] nvarchar(200) NOT NULL,
    [KoreId] nvarchar(200) NOT NULL,
    [DisplayName] nvarchar(300) NOT NULL,
    [NodeType] nvarchar(100) NOT NULL,
    [GenesisContextId] nvarchar(200) NOT NULL,
    [State] nvarchar(50) NOT NULL,
    [CertificateThumbprint] nvarchar(500) NULL,
    [Endpoint] nvarchar(500) NULL,
    [RegisteredAtUtc] datetimeoffset NOT NULL,
    [CertifiedAtUtc] datetimeoffset NULL,
    [ActiveSinceUtc] datetimeoffset NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    CONSTRAINT [PK_KoreNetNodes] PRIMARY KEY ([NodeId])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNetSessions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNetSessions] (
    [SessionId] nvarchar(200) NOT NULL,
    [InitiatorNodeId] nvarchar(200) NOT NULL,
    [ResponderNodeId] nvarchar(200) NOT NULL,
    [CorrelationId] nvarchar(200) NOT NULL,
    [State] nvarchar(50) NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    [ActiveSinceUtc] datetimeoffset NULL,
    [TerminatedAtUtc] datetimeoffset NULL,
    [TerminationReason] nvarchar(1000) NULL,
    CONSTRAINT [PK_KoreNetSessions] PRIMARY KEY ([SessionId])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNetworkCurrents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNetworkCurrents] (
    [Code] nvarchar(8) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_KoreNetworkCurrents] PRIMARY KEY ([Code])
);
END
GO

IF OBJECT_ID(N'fabric.KoreNetworks', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreNetworks] (
    [Code] nvarchar(5) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_KoreNetworks] PRIMARY KEY ([Code])
);
END
GO

IF OBJECT_ID(N'fabric.KoreSequences', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreSequences] (
    [MonthYear] nvarchar(4) NOT NULL,
    [CurrentType] nvarchar(2) NOT NULL,
    [Treasury] nvarchar(1) NOT NULL,
    [Network] nvarchar(5) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [ParentSequence] int NOT NULL,
    [CurrentSequence] int NOT NULL,
    CONSTRAINT [PK_KoreSequences] PRIMARY KEY ([MonthYear], [CurrentType], [Treasury], [Network], [Currency])
);
END
GO

IF OBJECT_ID(N'fabric.KoreTreasuries', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[KoreTreasuries] (
    [Code] nvarchar(1) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_KoreTreasuries] PRIMARY KEY ([Code])
);
END
GO

IF OBJECT_ID(N'fabric.krpt_archive', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[krpt_archive] (
    [id] uniqueidentifier NOT NULL,
    [archive_id] nvarchar(100) NOT NULL,
    [original_id] uniqueidentifier NOT NULL,
    [original_record_id] nvarchar(100) NOT NULL,
    [record_type] nvarchar(50) NOT NULL,
    [original_data_json] nvarchar(max) NOT NULL,
    [trigger_id] nvarchar(100) NULL,
    [event_id] nvarchar(100) NULL,
    [queue_item_id] nvarchar(100) NULL,
    [vault_id] nvarchar(34) NULL,
    [environment_id] nvarchar(100) NULL,
    [incident_id] nvarchar(100) NULL,
    [sentinel_operator_id] nvarchar(100) NULL,
    [archive_reason] nvarchar(500) NOT NULL,
    [archive_category] nvarchar(50) NOT NULL,
    [stale_days] int NULL,
    [original_created_at] datetime2 NOT NULL,
    [original_updated_at] datetime2 NULL,
    [archived_at] datetime2 NOT NULL,
    [archived_by] nvarchar(100) NOT NULL,
    [archived_by_role] nvarchar(100) NULL,
    [cleanup_job_id] nvarchar(100) NOT NULL,
    [is_dry_run] bit NOT NULL,
    [metadata] nvarchar(max) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_krpt_archive] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.krpt_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[krpt_events] (
    [id] uniqueidentifier NOT NULL,
    [event_id] nvarchar(100) NOT NULL,
    [trigger_id] nvarchar(100) NOT NULL,
    [event_type] nvarchar(100) NOT NULL,
    [name] nvarchar(255) NOT NULL,
    [severity] nvarchar(20) NOT NULL,
    [source_system] nvarchar(100) NULL,
    [vault_id] nvarchar(34) NULL,
    [environment_id] nvarchar(100) NULL,
    [incident_id] nvarchar(100) NULL,
    [sentinel_operator_id] nvarchar(100) NULL,
    [payload_json] nvarchar(max) NULL,
    [result_json] nvarchar(max) NULL,
    [metadata] nvarchar(max) NULL,
    [status] nvarchar(50) NOT NULL,
    [error_message] nvarchar(2000) NULL,
    [is_archived] bit NOT NULL,
    [archived_at] datetime2 NULL,
    [archived_by] nvarchar(100) NULL,
    [archive_reason] nvarchar(500) NULL,
    [raised_at_utc] datetime2 NOT NULL,
    [ingested_at_utc] datetime2 NOT NULL,
    [processed_at_utc] datetime2 NULL,
    [completed_at_utc] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_krpt_events] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.krpt_queue', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[krpt_queue] (
    [id] uniqueidentifier NOT NULL,
    [queue_item_id] nvarchar(100) NOT NULL,
    [trigger_id] nvarchar(100) NOT NULL,
    [event_id] nvarchar(100) NULL,
    [action_type] nvarchar(100) NOT NULL,
    [priority] int NOT NULL,
    [vault_id] nvarchar(34) NULL,
    [environment_id] nvarchar(100) NULL,
    [incident_id] nvarchar(100) NULL,
    [sentinel_operator_id] nvarchar(100) NULL,
    [payload_json] nvarchar(max) NULL,
    [metadata] nvarchar(max) NULL,
    [status] nvarchar(50) NOT NULL,
    [retry_count] int NOT NULL,
    [max_retries] int NOT NULL,
    [last_error] nvarchar(2000) NULL,
    [is_archived] bit NOT NULL,
    [archived_at] datetime2 NULL,
    [archived_by] nvarchar(100) NULL,
    [archive_reason] nvarchar(500) NULL,
    [scheduled_at] datetime2 NOT NULL,
    [started_at] datetime2 NULL,
    [completed_at] datetime2 NULL,
    [next_retry_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_krpt_queue] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.krpt_triggers', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[krpt_triggers] (
    [id] uniqueidentifier NOT NULL,
    [trigger_id] nvarchar(100) NOT NULL,
    [name] nvarchar(255) NOT NULL,
    [trigger_type] nvarchar(50) NOT NULL,
    [severity] nvarchar(20) NOT NULL,
    [description] nvarchar(1000) NULL,
    [source_system] nvarchar(100) NULL,
    [vault_id] nvarchar(34) NULL,
    [environment_id] nvarchar(100) NULL,
    [incident_id] nvarchar(100) NULL,
    [sentinel_operator_id] nvarchar(100) NULL,
    [condition_expression] nvarchar(max) NULL,
    [action_payload] nvarchar(max) NULL,
    [metadata] nvarchar(max) NULL,
    [is_active] bit NOT NULL,
    [is_archived] bit NOT NULL,
    [archived_at] datetime2 NULL,
    [archived_by] nvarchar(100) NULL,
    [archive_reason] nvarchar(500) NULL,
    [last_fired_at] datetime2 NULL,
    [fire_count] int NOT NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_krpt_triggers] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'treasury.ledger_truth_event', N'U') IS NULL
BEGIN
CREATE TABLE [treasury].[ledger_truth_event] (
    [id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [uetr] uniqueidentifier NULL,
    [message_type] nvarchar(30) NOT NULL,
    [message_reference] nvarchar(100) NULL,
    [bank_swift] nvarchar(11) NOT NULL,
    [bank_name] nvarchar(255) NULL,
    [ack_status] nvarchar(30) NOT NULL,
    [ack_reference] nvarchar(100) NULL,
    [ack_timestamp] datetime2 NULL,
    [settlement_reference] nvarchar(100) NULL,
    [settlement_system] nvarchar(30) NULL,
    [posting_status] nvarchar(30) NOT NULL,
    [posting_timestamp] datetime2 NULL,
    [amount] decimal(38,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [value_date] datetime2 NULL,
    [beneficiary_account] nvarchar(50) NULL,
    [beneficiary_name] nvarchar(255) NULL,
    [beneficiary_bank_swift] nvarchar(11) NULL,
    [originator_account] nvarchar(50) NULL,
    [originator_name] nvarchar(255) NULL,
    [originator_bank_swift] nvarchar(11) NULL,
    [liability_clock_start] datetime2 NULL,
    [sla_deadline] datetime2 NULL,
    [sla_breached] bit NOT NULL,
    [impairment_type] nvarchar(50) NULL,
    [impairment_duration_minutes] int NULL,
    [shadow_ledger_account] nvarchar(100) NULL,
    [shadow_ledger_type] nvarchar(30) NULL,
    [treasury_assertion_status] nvarchar(30) NOT NULL,
    [treasury_assertion_at] datetime2 NULL,
    [treasury_assertion_reference] nvarchar(100) NULL,
    [lick_signature] nvarchar(512) NULL,
    [lick_timestamp] datetime2 NULL,
    [sentinel_mode] nvarchar(20) NOT NULL,
    [sentinel_escalation_level] int NOT NULL,
    [forensic_pack_generated] bit NOT NULL,
    [forensic_pack_reference] nvarchar(100) NULL,
    [raw_message_json] nvarchar(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [received_at] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_ledger_truth_event] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.LedgerFrozenKoreIds', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[LedgerFrozenKoreIds] (
    [KoreId] nvarchar(50) NOT NULL,
    [FrozenAt] datetimeoffset NOT NULL,
    [Reason] nvarchar(500) NOT NULL,
    CONSTRAINT [PK_LedgerFrozenKoreIds] PRIMARY KEY ([KoreId])
);
END
GO

IF OBJECT_ID(N'fabric.MigrationNotifications', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[MigrationNotifications] (
    [Id] int NOT NULL IDENTITY,
    [MigrationId] nvarchar(34) NOT NULL,
    [NotificationType] nvarchar(50) NOT NULL,
    [Recipient] nvarchar(500) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [SentAt] datetime2 NULL,
    [RetryCount] int NOT NULL,
    [ErrorMessage] nvarchar(max) NULL,
    [NotificationContent] nvarchar(max) NULL,
    CONSTRAINT [PK_MigrationNotifications] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.module_registrations', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[module_registrations] (
    [ModuleId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [ModuleName] nvarchar(128) NOT NULL,
    [ModuleType] nvarchar(64) NOT NULL,
    [Version] nvarchar(32) NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'registered',
    [Configuration] nvarchar(max) NOT NULL,
    [Metrics] nvarchar(max) NOT NULL,
    [HealthStatus] nvarchar(max) NOT NULL,
    [Endpoint] nvarchar(256) NOT NULL,
    [RegisteredAt] datetime2 NOT NULL,
    [LastHeartbeatAt] datetime2 NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_module_registrations] PRIMARY KEY ([ModuleId])
);
END
GO

IF OBJECT_ID(N'fabric.nation_compliance_evidence', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_compliance_evidence] (
    [evidence_id] nvarchar(450) NOT NULL,
    [tenant_id] nvarchar(max) NOT NULL,
    [policy_pack] nvarchar(max) NOT NULL,
    [evidence_type] nvarchar(max) NOT NULL,
    [who] nvarchar(max) NOT NULL,
    [what] nvarchar(max) NOT NULL,
    [why] nvarchar(max) NOT NULL,
    [approval_chain] nvarchar(max) NOT NULL,
    [evidence_data] nvarchar(max) NOT NULL,
    [is_compliant] bit NOT NULL,
    [generated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_nation_compliance_evidence] PRIMARY KEY ([evidence_id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_onboarding_cross_integration_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_onboarding_cross_integration_events] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EntityType] nvarchar(32) NOT NULL,
    [TargetService] nvarchar(128) NOT NULL,
    [Operation] nvarchar(64) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [RequestPayload] nvarchar(max) NOT NULL,
    [ResponsePayload] nvarchar(max) NOT NULL,
    [ErrorMessage] nvarchar(512) NOT NULL,
    [RetryCount] int NOT NULL,
    [InitiatedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    CONSTRAINT [PK_nation_onboarding_cross_integration_events] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_onboarding_lick_signatures', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_onboarding_lick_signatures] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EntityType] nvarchar(32) NOT NULL,
    [LickVariant] nvarchar(128) NOT NULL,
    [Signature] nvarchar(512) NOT NULL,
    [SignedData] nvarchar(256) NOT NULL,
    [AuthorizedBy] nvarchar(256) NOT NULL,
    [ApprovalChain] nvarchar(32) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [OperationId] nvarchar(128) NOT NULL,
    [KeyDomain] nvarchar(64) NOT NULL,
    [DualControlRequired] bit NOT NULL,
    [GovernmentApprover] nvarchar(256) NOT NULL,
    [RoyalApprover] nvarchar(256) NOT NULL,
    [GeneratedAt] datetime2 NOT NULL,
    [ValidatedAt] datetime2 NULL,
    [ExpiredAt] datetime2 NULL,
    [RevokedAt] datetime2 NULL,
    CONSTRAINT [PK_nation_onboarding_lick_signatures] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_onboarding_monitoring_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_onboarding_monitoring_events] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EntityType] nvarchar(32) NOT NULL,
    [EventType] nvarchar(64) NOT NULL,
    [Severity] nvarchar(32) NOT NULL,
    [Message] nvarchar(512) NOT NULL,
    [MetricsData] nvarchar(max) NOT NULL,
    [Source] nvarchar(128) NOT NULL,
    [AlertSent] bit NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    CONSTRAINT [PK_nation_onboarding_monitoring_events] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_onboarding_orchestration_steps', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_onboarding_orchestration_steps] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EntityType] nvarchar(32) NOT NULL,
    [WorkflowId] nvarchar(128) NOT NULL,
    [StepName] nvarchar(64) NOT NULL,
    [StepOrder] int NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [ExecutedBy] nvarchar(256) NOT NULL,
    [StepData] nvarchar(max) NOT NULL,
    [ErrorMessage] nvarchar(512) NOT NULL,
    [StartedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_nation_onboarding_orchestration_steps] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_onboarding_uv_checks', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_onboarding_uv_checks] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EntityType] nvarchar(32) NOT NULL,
    [UvVariant] nvarchar(64) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [Details] nvarchar(1024) NOT NULL,
    [RiskContribution] decimal(5,2) NOT NULL,
    [DataSource] nvarchar(256) NOT NULL,
    [CheckedBy] nvarchar(128) NOT NULL,
    [CheckedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    CONSTRAINT [PK_nation_onboarding_uv_checks] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_onboarding_validation_gates', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_onboarding_validation_gates] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EntityType] nvarchar(32) NOT NULL,
    [GateName] nvarchar(64) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [CheckResults] nvarchar(max) NOT NULL,
    [TotalChecks] int NOT NULL,
    [PassedChecks] int NOT NULL,
    [FailedChecks] int NOT NULL,
    [ExecutedBy] nvarchar(256) NOT NULL,
    [ExecutedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_nation_onboarding_validation_gates] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_report_subscriptions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_report_subscriptions] (
    [subscription_id] nvarchar(450) NOT NULL,
    [tenant_id] nvarchar(max) NOT NULL,
    [report_type] nvarchar(max) NOT NULL,
    [delivery_method] nvarchar(max) NOT NULL,
    [schedule_cron] nvarchar(max) NOT NULL,
    [recipients] nvarchar(max) NOT NULL,
    [threshold_config] nvarchar(max) NOT NULL,
    [is_active] bit NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_nation_report_subscriptions] PRIMARY KEY ([subscription_id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_sovereign_audit_log', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_sovereign_audit_log] (
    [id] bigint NOT NULL IDENTITY,
    [tenant_id] nvarchar(max) NOT NULL,
    [entity_type] nvarchar(max) NOT NULL,
    [action] nvarchar(max) NOT NULL,
    [actor] nvarchar(max) NOT NULL,
    [actor_chain] nvarchar(max) NOT NULL,
    [resource] nvarchar(max) NOT NULL,
    [detail] nvarchar(max) NOT NULL,
    [ip_address] nvarchar(max) NOT NULL,
    [device_posture] nvarchar(max) NOT NULL,
    [geo_location] nvarchar(max) NOT NULL,
    [risk_level] nvarchar(max) NOT NULL,
    [policy_check_result] nvarchar(max) NOT NULL,
    [evidence_hash] nvarchar(max) NOT NULL,
    [is_reversible] bit NOT NULL,
    [reversed_at] datetime2 NULL,
    [retention_expires_at] datetime2 NOT NULL,
    [occurred_at] datetime2 NOT NULL,
    CONSTRAINT [PK_nation_sovereign_audit_log] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_tenant_credentials', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_tenant_credentials] (
    [credential_id] nvarchar(450) NOT NULL,
    [tenant_id] nvarchar(max) NOT NULL,
    [credential_type] nvarchar(max) NOT NULL,
    [credential_purpose] nvarchar(max) NOT NULL,
    [trust_root] nvarchar(max) NOT NULL,
    [issued_at] datetime2 NOT NULL,
    [expires_at] datetime2 NOT NULL,
    [revoked_at] datetime2 NULL,
    [is_active] bit NOT NULL,
    [metadata] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_nation_tenant_credentials] PRIMARY KEY ([credential_id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_tenant_modules', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_tenant_modules] (
    [module_id] nvarchar(450) NOT NULL,
    [tenant_id] nvarchar(max) NOT NULL,
    [module_name] nvarchar(max) NOT NULL,
    [module_version] nvarchar(max) NOT NULL,
    [status] nvarchar(max) NOT NULL,
    [kill_switch_active] bit NOT NULL,
    [metrics_endpoint] nvarchar(max) NOT NULL,
    [config_json] nvarchar(max) NOT NULL,
    [enabled_at] datetime2 NULL,
    [disabled_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_nation_tenant_modules] PRIMARY KEY ([module_id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_tenant_roles', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_tenant_roles] (
    [role_id] nvarchar(450) NOT NULL,
    [tenant_id] nvarchar(max) NOT NULL,
    [role_name] nvarchar(max) NOT NULL,
    [role_category] nvarchar(max) NOT NULL,
    [permissions] nvarchar(max) NOT NULL,
    [requires_dual_control] bit NOT NULL,
    [approval_chain] nvarchar(max) NOT NULL,
    [is_active] bit NOT NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_nation_tenant_roles] PRIMARY KEY ([role_id])
);
END
GO

IF OBJECT_ID(N'fabric.nation_tenants', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[nation_tenants] (
    [tenant_id] nvarchar(450) NOT NULL,
    [application_id] nvarchar(max) NOT NULL,
    [entity_type] nvarchar(max) NOT NULL,
    [legal_name] nvarchar(max) NOT NULL,
    [short_name] nvarchar(max) NOT NULL,
    [portal_domain] nvarchar(max) NOT NULL,
    [admin_portal_domain] nvarchar(max) NOT NULL,
    [onboarding_site_url] nvarchar(max) NOT NULL,
    [user_onboarding_site_url] nvarchar(max) NOT NULL,
    [rbac_template] nvarchar(max) NOT NULL,
    [enabled_modules] nvarchar(max) NOT NULL,
    [ip_allowlist] nvarchar(max) NOT NULL,
    [jwt_validity_days] int NOT NULL,
    [mtls_enabled] bit NOT NULL,
    [dual_trust_roots] bit NOT NULL,
    [dual_control_enabled] bit NOT NULL,
    [status] nvarchar(max) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [activated_at] datetime2 NULL,
    [deactivated_at] datetime2 NULL,
    CONSTRAINT [PK_nation_tenants] PRIMARY KEY ([tenant_id])
);
END
GO

IF OBJECT_ID(N'ops.notification_outbox', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[notification_outbox] (
    [id] uniqueidentifier NOT NULL,
    [notification_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(100) NULL,
    [correlation_id] uniqueidentifier NULL,
    [case_id] uniqueidentifier NULL,
    [approval_request_id] uniqueidentifier NULL,
    [rule_execution_id] uniqueidentifier NULL,
    [notification_type] nvarchar(50) NOT NULL,
    [channel] nvarchar(50) NOT NULL,
    [recipient] nvarchar(500) NOT NULL,
    [recipient_name] nvarchar(255) NULL,
    [recipient_role] nvarchar(100) NULL,
    [subject] nvarchar(500) NOT NULL,
    [body] nvarchar(max) NOT NULL,
    [body_format] nvarchar(20) NULL,
    [template_id] nvarchar(100) NULL,
    [template_data_json] nvarchar(max) NULL,
    [priority] nvarchar(20) NOT NULL,
    [status] nvarchar(20) NOT NULL,
    [scheduled_at] datetime2 NULL,
    [sent_at] datetime2 NULL,
    [delivered_at] datetime2 NULL,
    [read_at] datetime2 NULL,
    [failed_at] datetime2 NULL,
    [failure_reason] nvarchar(2000) NULL,
    [retry_count] int NOT NULL,
    [max_retries] int NOT NULL,
    [next_retry_at] datetime2 NULL,
    [external_message_id] nvarchar(255) NULL,
    [external_status] nvarchar(50) NULL,
    [external_response_json] nvarchar(max) NULL,
    [attachments_json] nvarchar(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_notification_outbox] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.onboarding_approvals', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[onboarding_approvals] (
    [id] bigint NOT NULL IDENTITY,
    [case_id] nvarchar(64) NOT NULL,
    [approval_type] nvarchar(64) NOT NULL,
    [approver] nvarchar(256) NOT NULL,
    [approver_role] nvarchar(64) NOT NULL,
    [approval_chain] nvarchar(64) NOT NULL,
    [decision] nvarchar(32) NOT NULL,
    [reason] nvarchar(1024) NOT NULL,
    [conditions] nvarchar(max) NOT NULL,
    [evidence_ref] nvarchar(512) NOT NULL,
    [signature] nvarchar(512) NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    [decided_at] datetime2 NOT NULL,
    CONSTRAINT [PK_onboarding_approvals] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.onboarding_artifacts', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[onboarding_artifacts] (
    [artifact_id] nvarchar(64) NOT NULL,
    [case_id] nvarchar(64) NOT NULL,
    [artifact_type] nvarchar(64) NOT NULL,
    [file_name] nvarchar(256) NOT NULL,
    [content_type] nvarchar(128) NOT NULL,
    [file_size_bytes] bigint NOT NULL,
    [file_hash] nvarchar(128) NOT NULL,
    [blob_storage_path] nvarchar(512) NOT NULL,
    [content_json] nvarchar(max) NOT NULL,
    [is_encrypted] bit NOT NULL,
    [is_signed] bit NOT NULL,
    [signature] nvarchar(512) NOT NULL,
    [retention_days] int NOT NULL,
    [created_at] datetime2 NOT NULL,
    [expires_at] datetime2 NULL,
    CONSTRAINT [PK_onboarding_artifacts] PRIMARY KEY ([artifact_id])
);
END
GO

IF OBJECT_ID(N'fabric.onboarding_tasks', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[onboarding_tasks] (
    [task_id] nvarchar(64) NOT NULL,
    [case_id] nvarchar(64) NOT NULL,
    [step_name] nvarchar(128) NOT NULL,
    [step_order] int NOT NULL,
    [status] nvarchar(32) NOT NULL,
    [retry_count] int NOT NULL,
    [max_retries] int NOT NULL,
    [is_compensatable] bit NOT NULL,
    [compensation_status] nvarchar(32) NOT NULL,
    [input_json] nvarchar(max) NOT NULL,
    [output_json] nvarchar(max) NOT NULL,
    [error_json] nvarchar(max) NOT NULL,
    [depends_on] nvarchar(max) NOT NULL,
    [started_at] datetime2 NULL,
    [completed_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_onboarding_tasks] PRIMARY KEY ([task_id])
);
END
GO

IF OBJECT_ID(N'fabric.optimization_recommendations', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[optimization_recommendations] (
    [RecommendationId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [Category] nvarchar(64) NOT NULL,
    [Title] nvarchar(256) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Impact] nvarchar(32) NOT NULL,
    [Effort] nvarchar(32) NOT NULL,
    [Metrics] nvarchar(max) NOT NULL,
    [CongestionForecast] nvarchar(max) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [Priority] int NOT NULL,
    [DetectedAt] datetime2 NOT NULL,
    [ResolvedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_optimization_recommendations] PRIMARY KEY ([RecommendationId])
);
END
GO

IF OBJECT_ID(N'fabric.orchestration_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[orchestration_events] (
    [EventId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [WorkflowType] nvarchar(64) NOT NULL,
    [WorkflowId] nvarchar(128) NOT NULL,
    [StepName] nvarchar(64) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [Input] nvarchar(max) NOT NULL,
    [Output] nvarchar(max) NOT NULL,
    [ErrorMessage] nvarchar(512) NOT NULL,
    [RetryCount] int NOT NULL,
    [StartedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_orchestration_events] PRIMARY KEY ([EventId])
);
END
GO

IF OBJECT_ID(N'fabric.partner_applications', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_applications] (
    [ApplicationId] nvarchar(64) NOT NULL,
    [OrganizationName] nvarchar(256) NOT NULL,
    [IntegrationType] nvarchar(64) NOT NULL,
    [TargetPlatforms] nvarchar(max) NOT NULL,
    [PlatformCapabilities] nvarchar(max) NOT NULL,
    [PlatformPermissions] nvarchar(max) NOT NULL,
    [PlatformIntegrations] nvarchar(max) NOT NULL,
    [TechnicalCapabilities] nvarchar(max) NOT NULL,
    [ApisOffered] nvarchar(max) NOT NULL,
    [SupportedProtocols] nvarchar(max) NOT NULL,
    [SecurityModel] nvarchar(max) NOT NULL,
    [IpRanges] nvarchar(max) NOT NULL,
    [ContactMatrix] nvarchar(max) NOT NULL,
    [CompliancePosture] nvarchar(max) NOT NULL,
    [RequestedPermissions] nvarchar(max) NOT NULL,
    [Documents] nvarchar(max) NOT NULL,
    [RiskScore] decimal(5,2) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [ValidationState] nvarchar(64) NOT NULL,
    [ValidationDetails] nvarchar(max) NOT NULL,
    [IdempotencyKey] nvarchar(128) NOT NULL,
    [SubmittedByEmail] nvarchar(256) NOT NULL,
    [SubmittedByName] nvarchar(256) NOT NULL,
    [SubmittedByIp] nvarchar(64) NOT NULL,
    [ReviewedBy] nvarchar(256) NOT NULL,
    [ReviewNotes] nvarchar(1024) NOT NULL,
    [Website] nvarchar(256) NOT NULL,
    [DomainName] nvarchar(128) NOT NULL,
    [HeadquartersAddress] nvarchar(512) NOT NULL,
    [JurisdictionCountry] nvarchar(128) NOT NULL,
    [RegistrationNumber] nvarchar(128) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [SubmittedAt] datetime2 NULL,
    [ReviewedAt] datetime2 NULL,
    [ActivatedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_partner_applications] PRIMARY KEY ([ApplicationId])
);
END
GO

IF OBJECT_ID(N'fabric.partner_audit_trail', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_audit_trail] (
    [Id] bigint NOT NULL IDENTITY,
    [PartnerId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(128) NOT NULL,
    [Actor] nvarchar(256) NOT NULL,
    [EventData] nvarchar(max) NOT NULL,
    [IpAddress] nvarchar(64) NOT NULL,
    [UserAgent] nvarchar(256) NOT NULL,
    [CorrelationId] nvarchar(64) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [IsImmutable] bit NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    [RetentionExpiresAt] datetime2 NOT NULL,
    CONSTRAINT [PK_partner_audit_trail] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.partner_metrics_snapshots', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_metrics_snapshots] (
    [Id] bigint NOT NULL IDENTITY,
    [PartnerId] nvarchar(64) NOT NULL,
    [IntegrationId] nvarchar(64) NOT NULL,
    [Platform] nvarchar(32) NOT NULL,
    [ApiLatencyMs] decimal(10,2) NOT NULL,
    [ErrorRate] decimal(5,4) NOT NULL,
    [ThroughputRpm] bigint NOT NULL,
    [RetryCount] bigint NOT NULL,
    [HealthStatus] nvarchar(32) NOT NULL,
    [DetailedMetrics] nvarchar(max) NOT NULL,
    [RecordedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_partner_metrics_snapshots] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.partner_monitoring_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_monitoring_events] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(64) NOT NULL,
    [Severity] nvarchar(32) NOT NULL,
    [Message] nvarchar(512) NOT NULL,
    [MetricsData] nvarchar(max) NOT NULL,
    [Source] nvarchar(128) NOT NULL,
    [Platform] nvarchar(64) NOT NULL,
    [AlertSent] bit NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    CONSTRAINT [PK_partner_monitoring_events] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.partner_sync_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_sync_events] (
    [Id] bigint NOT NULL IDENTITY,
    [IntegrationId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [SyncType] nvarchar(32) NOT NULL,
    [Direction] nvarchar(32) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [RecordsProcessed] bigint NOT NULL,
    [RecordsFailed] bigint NOT NULL,
    [ErrorDetails] nvarchar(max) NOT NULL,
    [DriftReport] nvarchar(max) NOT NULL,
    [StartedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_partner_sync_events] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.partners', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partners] (
    [PartnerId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [OrganizationName] nvarchar(256) NOT NULL,
    [IntegrationType] nvarchar(64) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [Tier] nvarchar(32) NOT NULL,
    [TargetPlatforms] nvarchar(max) NOT NULL,
    [PlatformCapabilities] nvarchar(max) NOT NULL,
    [PlatformPermissions] nvarchar(max) NOT NULL,
    [PlatformIntegrations] nvarchar(max) NOT NULL,
    [PlatformEndpoints] nvarchar(max) NOT NULL,
    [PlatformRateLimits] nvarchar(max) NOT NULL,
    [ApiCredentials] nvarchar(max) NOT NULL,
    [WebhookEndpoints] nvarchar(max) NOT NULL,
    [SigningKeys] nvarchar(max) NOT NULL,
    [AllowedScopes] nvarchar(max) NOT NULL,
    [RateLimits] nvarchar(max) NOT NULL,
    [IpAllowlist] nvarchar(max) NOT NULL,
    [EndpointRestrictions] nvarchar(max) NOT NULL,
    [PermissionTiers] nvarchar(max) NOT NULL,
    [ContactMatrix] nvarchar(max) NOT NULL,
    [EnabledModules] nvarchar(max) NOT NULL,
    [IntegrationConfig] nvarchar(max) NOT NULL,
    [CompliancePosture] nvarchar(max) NOT NULL,
    [MaturityScore] decimal(5,2) NOT NULL,
    [MaturityDetails] nvarchar(max) NOT NULL,
    [RiskScore] decimal(5,2) NOT NULL,
    [RiskScoreKoreNet] decimal(5,2) NOT NULL,
    [RiskScoreKoreNation] decimal(5,2) NOT NULL,
    [RiskDetails] nvarchar(max) NOT NULL,
    [SandboxEnabled] bit NOT NULL,
    [SandboxEndpoint] nvarchar(256) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [ActivatedAt] datetime2 NULL,
    [SuspendedAt] datetime2 NULL,
    [DeactivatedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_partners] PRIMARY KEY ([PartnerId])
);
END
GO

IF OBJECT_ID(N'fabric.PasaBridgeSubmissionStates', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[PasaBridgeSubmissionStates] (
    [SubmissionId] nvarchar(100) NOT NULL,
    [KoreId] nvarchar(200) NOT NULL,
    [Uetr] nvarchar(100) NOT NULL,
    [Rail] nvarchar(20) NOT NULL,
    [Amount] decimal(18,4) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [RailReference] nvarchar(200) NOT NULL,
    [ErrorMessage] nvarchar(1000) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [DurationMs] bigint NOT NULL,
    [StepsJson] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_PasaBridgeSubmissionStates] PRIMARY KEY ([SubmissionId])
);
END
GO

IF OBJECT_ID(N'fabric.PasaRailCrossingStates', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[PasaRailCrossingStates] (
    [KoreId] nvarchar(200) NOT NULL,
    [CrossingId] nvarchar(100) NOT NULL,
    [Uetr] nvarchar(100) NOT NULL,
    [Rail] int NOT NULL,
    [Amount] decimal(18,4) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [SourceBank] nvarchar(50) NOT NULL,
    [SourceAccount] nvarchar(100) NOT NULL,
    [BeneficiaryBank] nvarchar(50) NOT NULL,
    [BeneficiaryAccount] nvarchar(100) NOT NULL,
    [BeneficiaryName] nvarchar(200) NOT NULL,
    [Status] int NOT NULL,
    [RailReference] nvarchar(200) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [NodeDeskCrossedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [StateJson] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_PasaRailCrossingStates] PRIMARY KEY ([KoreId])
);
END
GO

IF OBJECT_ID(N'fabric.PasaRailSyncStates', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[PasaRailSyncStates] (
    [KoreId] nvarchar(200) NOT NULL,
    [SyncId] nvarchar(100) NOT NULL,
    [Uetr] nvarchar(100) NOT NULL,
    [Rail] int NOT NULL,
    [Amount] decimal(18,4) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [SourceBank] nvarchar(50) NOT NULL,
    [BeneficiaryBank] nvarchar(50) NOT NULL,
    [BeneficiaryAccount] nvarchar(100) NOT NULL,
    [BeneficiaryName] nvarchar(200) NOT NULL,
    [Status] int NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [StateJson] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_PasaRailSyncStates] PRIMARY KEY ([KoreId])
);
END
GO

IF OBJECT_ID(N'settlement.payment_status_view', N'U') IS NULL
BEGIN
CREATE TABLE [settlement].[payment_status_view] (
    [payment_id] uniqueidentifier NOT NULL,
    [kore_id] uniqueidentifier NOT NULL,
    [current_state] nvarchar(50) NOT NULL,
    [visibility_state] nvarchar(30) NOT NULL,
    [is_frozen] bit NOT NULL,
    [rail] nvarchar(20) NOT NULL,
    [amount] decimal(20,2) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [beneficiary_name] nvarchar(255) NULL,
    [sender_institution] nvarchar(255) NULL,
    [receiver_institution] nvarchar(255) NULL,
    [uetr] uniqueidentifier NULL,
    [last_evidence_at] datetime2 NULL,
    [last_evidence_type] nvarchar(50) NULL,
    [sla_deadline] datetime2 NULL,
    [sla_breached] bit NOT NULL,
    [escalation_level] int NOT NULL,
    [active_trigger_count] int NOT NULL,
    [open_escalation_count] int NOT NULL,
    [settlement_status] nvarchar(30) NULL,
    [latest_ack_status] nvarchar(30) NULL,
    [customer_visible] bit NOT NULL,
    [funds_available] bit NOT NULL,
    [hold_code] nvarchar(50) NULL,
    [created_at] datetime2 NOT NULL,
    [refreshed_at] datetime2 NOT NULL,
    CONSTRAINT [PK_payment_status_view] PRIMARY KEY ([payment_id])
);
END
GO

IF OBJECT_ID(N'fabric.platform_audit_trail', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[platform_audit_trail] (
    [Id] bigint NOT NULL IDENTITY,
    [TenantId] nvarchar(64) NOT NULL,
    [EntityType] nvarchar(64) NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(128) NOT NULL,
    [Actor] nvarchar(256) NOT NULL,
    [EventData] nvarchar(max) NOT NULL,
    [PreviousState] nvarchar(max) NOT NULL,
    [NewState] nvarchar(max) NOT NULL,
    [IpAddress] nvarchar(64) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    CONSTRAINT [PK_platform_audit_trail] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.playbook_audit_entries', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[playbook_audit_entries] (
    [AuditId] nvarchar(64) NOT NULL,
    [DocumentSlug] nvarchar(128) NOT NULL,
    [Action] nvarchar(32) NOT NULL,
    [ActorId] nvarchar(256) NOT NULL,
    [ActorType] nvarchar(32) NOT NULL,
    [Version] int NOT NULL,
    [ContentHash] nvarchar(128) NOT NULL,
    [Details] nvarchar(max) NOT NULL,
    [Timestamp] datetime2 NOT NULL,
    CONSTRAINT [PK_playbook_audit_entries] PRIMARY KEY ([AuditId])
);
END
GO

IF OBJECT_ID(N'fabric.playbook_documents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[playbook_documents] (
    [DocumentId] nvarchar(64) NOT NULL,
    [Slug] nvarchar(128) NOT NULL,
    [Title] nvarchar(256) NOT NULL,
    [Content] nvarchar(max) NOT NULL,
    [ContentHash] nvarchar(128) NOT NULL,
    [Version] int NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [Category] nvarchar(64) NOT NULL,
    [Tags] nvarchar(max) NOT NULL,
    [ChangeReason] nvarchar(512) NOT NULL,
    [ModifiedBy] nvarchar(256) NOT NULL,
    [LastSyncedAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_playbook_documents] PRIMARY KEY ([DocumentId])
);
END
GO

IF OBJECT_ID(N'fabric.ProductionUsers', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[ProductionUsers] (
    [UserId] nvarchar(34) NOT NULL,
    [Username] nvarchar(200) NOT NULL,
    [EncryptedEmail] nvarchar(500) NOT NULL,
    [EncryptedFullName] nvarchar(500) NOT NULL,
    [UserType] nvarchar(50) NOT NULL,
    [SandboxUserId] nvarchar(34) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [LastLoginAt] datetime2 NULL,
    [IsActive] bit NOT NULL,
    [ComplianceVerified] bit NOT NULL,
    [AssociatedVaultId] nvarchar(34) NULL,
    [Roles] nvarchar(max) NOT NULL,
    [KycAmlCertificateId] nvarchar(1000) NULL,
    [KycAmlValidatedAt] datetime2 NULL,
    [LastComplianceCheckAt] datetime2 NULL,
    [ApiKeyHash] nvarchar(200) NULL,
    [ApiKeyCreatedAt] datetime2 NULL,
    [FailedLoginAttempts] int NOT NULL,
    [AccountLockedUntil] datetime2 NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_ProductionUsers] PRIMARY KEY ([UserId])
);
END
GO

IF OBJECT_ID(N'fabric.rail_maturity_scores', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[rail_maturity_scores] (
    [ScoreId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [RailId] nvarchar(64) NOT NULL,
    [OverallScore] decimal(5,2) NOT NULL,
    [ConnectivityScore] decimal(5,2) NOT NULL,
    [RealTimeCapabilityScore] decimal(5,2) NOT NULL,
    [SecurityScore] decimal(5,2) NOT NULL,
    [SyncReliabilityScore] decimal(5,2) NOT NULL,
    [ObservabilityScore] decimal(5,2) NOT NULL,
    [AutomationScore] decimal(5,2) NOT NULL,
    [ResilienceScore] decimal(5,2) NOT NULL,
    [DimensionDetails] nvarchar(max) NOT NULL,
    [Roadmap] nvarchar(max) NOT NULL,
    [QuickWins] nvarchar(max) NOT NULL,
    [MediumUpgrades] nvarchar(max) NOT NULL,
    [ArchitectureUpgrades] nvarchar(max) NOT NULL,
    [Version] int NOT NULL,
    [ScoredAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_rail_maturity_scores] PRIMARY KEY ([ScoreId])
);
END
GO

IF OBJECT_ID(N'fabric.rail_provisions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[rail_provisions] (
    [RailId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [RailType] nvarchar(64) NOT NULL,
    [RailName] nvarchar(128) NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'provisioning',
    [ConnectionConfig] nvarchar(max) NOT NULL,
    [Capabilities] nvarchar(max) NOT NULL,
    [UipPropagation] bit NOT NULL,
    [UetrPropagation] bit NOT NULL,
    [UniversalLedgerMapping] bit NOT NULL,
    [RealTimeSync] bit NOT NULL,
    [BackfillSync] bit NOT NULL,
    [Reconciliation] bit NOT NULL,
    [DriftDetection] bit NOT NULL,
    [Replay] bit NOT NULL,
    [Idempotency] bit NOT NULL,
    [SyncState] nvarchar(max) NOT NULL,
    [LastSyncStatus] nvarchar(64) NOT NULL,
    [LastSyncAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_rail_provisions] PRIMARY KEY ([RailId])
);
END
GO

IF OBJECT_ID(N'fabric.reliability_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[reliability_events] (
    [EventId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(64) NOT NULL,
    [ServiceName] nvarchar(128) NOT NULL,
    [ReplayData] nvarchar(max) NOT NULL,
    [CorrelationId] nvarchar(128) NOT NULL,
    [IdempotencyKey] nvarchar(128) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [IsReplayed] bit NOT NULL,
    [ReplayCount] int NOT NULL,
    [FailoverTarget] nvarchar(64) NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    [ReplayedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_reliability_events] PRIMARY KEY ([EventId])
);
END
GO

IF OBJECT_ID(N'fabric.report_artifacts', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[report_artifacts] (
    [ArtifactId] nvarchar(64) NOT NULL,
    [SubscriptionId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [ReportName] nvarchar(128) NOT NULL,
    [OutputFormat] nvarchar(32) NOT NULL,
    [StoragePath] nvarchar(512) NOT NULL,
    [FileSizeBytes] bigint NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'generated',
    [GeneratedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_report_artifacts] PRIMARY KEY ([ArtifactId])
);
END
GO

IF OBJECT_ID(N'fabric.report_subscriptions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[report_subscriptions] (
    [SubscriptionId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [ReportName] nvarchar(128) NOT NULL,
    [ReportType] nvarchar(64) NOT NULL,
    [Schedule] nvarchar(64) NOT NULL,
    [Recipients] nvarchar(max) NOT NULL,
    [Filters] nvarchar(max) NOT NULL,
    [Parameters] nvarchar(max) NOT NULL,
    [OutputFormat] nvarchar(32) NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'active',
    [LastGeneratedAt] datetime2 NULL,
    [NextScheduledAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_report_subscriptions] PRIMARY KEY ([SubscriptionId])
);
END
GO

IF OBJECT_ID(N'fabric.risk_assessments', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[risk_assessments] (
    [AssessmentId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [SubjectType] nvarchar(64) NOT NULL,
    [SubjectId] nvarchar(128) NOT NULL,
    [OverallRiskScore] decimal(5,2) NOT NULL,
    [JurisdictionScore] decimal(5,2) NOT NULL,
    [BehaviorScore] decimal(5,2) NOT NULL,
    [AnomalyScore] decimal(5,2) NOT NULL,
    [DocumentScore] decimal(5,2) NOT NULL,
    [IpReputationScore] decimal(5,2) NOT NULL,
    [Decision] nvarchar(32) NOT NULL,
    [Factors] nvarchar(max) NOT NULL,
    [Recommendations] nvarchar(max) NOT NULL,
    [Version] int NOT NULL,
    [AssessedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_risk_assessments] PRIMARY KEY ([AssessmentId])
);
END
GO

IF OBJECT_ID(N'reconciliation.sa_reconciliation_runs', N'U') IS NULL
BEGIN
CREATE TABLE [reconciliation].[sa_reconciliation_runs] (
    [id] uniqueidentifier NOT NULL,
    [directive_id] nvarchar(100) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [correlation_id] nvarchar(100) NULL,
    [requested_by] nvarchar(200) NOT NULL,
    [extraction_id] nvarchar(100) NULL,
    [reconciliation_id] nvarchar(100) NULL,
    [enforcement_id] nvarchar(100) NULL,
    [clarification_id] nvarchar(100) NULL,
    [evidence_pack_id] nvarchar(100) NULL,
    [total_transactions] int NOT NULL,
    [total_reconciled] int NOT NULL,
    [total_enforced] int NOT NULL,
    [total_compliance_held] int NOT NULL,
    [total_spendable] int NOT NULL,
    [all_phases_succeeded] bit NOT NULL,
    [evidence_hash] nvarchar(128) NULL,
    [lick_signature] nvarchar(256) NULL,
    [result_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [completed_at] datetime2 NULL,
    [updated_at] datetime2 NULL,
    CONSTRAINT [PK_sa_reconciliation_runs] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.SatoshiIdempotencyCache', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[SatoshiIdempotencyCache] (
    [CacheKey] nvarchar(500) NOT NULL,
    [ResultJson] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    CONSTRAINT [PK_SatoshiIdempotencyCache] PRIMARY KEY ([CacheKey])
);
END
GO

IF OBJECT_ID(N'fabric.SatoshiSettlementEvents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[SatoshiSettlementEvents] (
    [EventId] nvarchar(200) NOT NULL,
    [TransactionId] nvarchar(200) NOT NULL,
    [CorrelationId] nvarchar(200) NOT NULL,
    [PreviousState] nvarchar(100) NOT NULL,
    [NextState] nvarchar(100) NOT NULL,
    [Reason] nvarchar(200) NOT NULL,
    [Description] nvarchar(2000) NOT NULL,
    [AuthorizedByKoreId] nvarchar(200) NOT NULL,
    [EventAtUtc] datetimeoffset NOT NULL,
    [KoreChainTxId] nvarchar(500) NULL,
    [IsAnchored] bit NOT NULL,
    [MetadataJson] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_SatoshiSettlementEvents] PRIMARY KEY ([EventId])
);
END
GO

IF OBJECT_ID(N'fabric.SatoshiSettlementTransactions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[SatoshiSettlementTransactions] (
    [TransactionId] nvarchar(200) NOT NULL,
    [IdempotencyKey] nvarchar(500) NOT NULL,
    [CorrelationId] nvarchar(200) NOT NULL,
    [Uetr] nvarchar(100) NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [ValueDate] date NOT NULL,
    [InstructingKoreId] nvarchar(200) NOT NULL,
    [DebtorKoreId] nvarchar(200) NOT NULL,
    [CreditorKoreId] nvarchar(200) NOT NULL,
    [IntermediaryKoreIdsJson] nvarchar(2000) NOT NULL,
    [TransactionType] nvarchar(100) NOT NULL,
    [CurrentState] nvarchar(100) NOT NULL,
    [KoreChainSealTxId] nvarchar(500) NULL,
    [LedgerEntryRef] nvarchar(500) NULL,
    [SwiftMxRef] nvarchar(500) NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    [FinalizedAtUtc] datetimeoffset NULL,
    [UpdatedAtUtc] datetimeoffset NOT NULL,
    CONSTRAINT [PK_SatoshiSettlementTransactions] PRIMARY KEY ([TransactionId])
);
END
GO

IF OBJECT_ID(N'fabric.security_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[security_events] (
    [Id] bigint NOT NULL IDENTITY,
    [TenantId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(64) NOT NULL,
    [Severity] nvarchar(32) NOT NULL,
    [ActorId] nvarchar(256) NOT NULL,
    [SourceIp] nvarchar(64) NOT NULL,
    [DeviceFingerprint] nvarchar(128) NOT NULL,
    [GeoLocation] nvarchar(64) NOT NULL,
    [EventData] nvarchar(max) NOT NULL,
    [Resolution] nvarchar(32) NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_security_events] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.sentinel_chat_conversations', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sentinel_chat_conversations] (
    [ConversationId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [UserId] nvarchar(256) NOT NULL,
    [Persona] nvarchar(64) NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'active',
    [AssignedTo] nvarchar(64) NOT NULL,
    [Priority] nvarchar(32) NOT NULL,
    [IsEscalated] bit NOT NULL,
    [EscalatedTo] nvarchar(256) NOT NULL,
    [Subject] nvarchar(512) NOT NULL,
    [Tags] nvarchar(max) NOT NULL,
    [RbacContext] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [ClosedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_sentinel_chat_conversations] PRIMARY KEY ([ConversationId])
);
END
GO

IF OBJECT_ID(N'fabric.sentinel_chat_messages', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sentinel_chat_messages] (
    [Id] bigint NOT NULL IDENTITY,
    [ConversationId] nvarchar(64) NOT NULL,
    [SenderId] nvarchar(256) NOT NULL,
    [SenderType] nvarchar(32) NOT NULL,
    [Content] nvarchar(max) NOT NULL,
    [Attachments] nvarchar(max) NOT NULL,
    [Metadata] nvarchar(max) NOT NULL,
    [SentAt] datetime2 NOT NULL,
    [ReadAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_sentinel_chat_messages] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.sentinel_live_monitor_alerts', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sentinel_live_monitor_alerts] (
    [id] uniqueidentifier NOT NULL,
    [alert_id] nvarchar(100) NOT NULL,
    [condition] nvarchar(100) NOT NULL,
    [severity] nvarchar(50) NOT NULL,
    [description] nvarchar(2000) NOT NULL,
    [correlation_id] nvarchar(100) NULL,
    [vault_id] nvarchar(34) NULL,
    [transaction_id] nvarchar(100) NULL,
    [sentinel_operator_id] nvarchar(100) NULL,
    [affected_systems_json] nvarchar(max) NULL,
    [context_json] nvarchar(max) NULL,
    [recovery_actions_json] nvarchar(max) NULL,
    [raised_at] datetime2 NOT NULL,
    [acknowledged_at] datetime2 NULL,
    [acknowledged_by] nvarchar(100) NULL,
    [resolved_at] datetime2 NULL,
    [resolved_by] nvarchar(100) NULL,
    [is_active] bit NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_sentinel_live_monitor_alerts] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.sentinel_live_monitor_artifacts', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sentinel_live_monitor_artifacts] (
    [id] uniqueidentifier NOT NULL,
    [artifact_id] nvarchar(100) NOT NULL,
    [artifact_type] nvarchar(100) NOT NULL,
    [correlation_id] nvarchar(100) NULL,
    [vault_id] nvarchar(34) NULL,
    [transaction_id] nvarchar(100) NULL,
    [data_json] nvarchar(max) NOT NULL,
    [data_hash] nvarchar(128) NULL,
    [is_immutable] bit NOT NULL,
    [signed_by] nvarchar(100) NULL,
    [signature] varbinary(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [collected_at] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_sentinel_live_monitor_artifacts] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.sentinel_live_monitor_authority_chain_links', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sentinel_live_monitor_authority_chain_links] (
    [id] uniqueidentifier NOT NULL,
    [chain_id] nvarchar(100) NOT NULL,
    [position] int NOT NULL,
    [authority] nvarchar(255) NOT NULL,
    [role] nvarchar(100) NOT NULL,
    [signature] nvarchar(512) NULL,
    [is_valid] bit NOT NULL,
    [authorized_at] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_sentinel_live_monitor_authority_chain_links] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.sentinel_live_monitor_downstream_systems', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sentinel_live_monitor_downstream_systems] (
    [id] uniqueidentifier NOT NULL,
    [system_id] nvarchar(100) NOT NULL,
    [system_name] nvarchar(255) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [last_ack_at] datetime2 NULL,
    [pending_messages] int NOT NULL,
    [failed_messages] int NOT NULL,
    [response_time_ms] float NOT NULL,
    [endpoint_url] nvarchar(500) NULL,
    [health_check_url] nvarchar(500) NULL,
    [is_active] bit NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_sentinel_live_monitor_downstream_systems] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.sentinel_live_monitor_recoveries', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sentinel_live_monitor_recoveries] (
    [id] uniqueidentifier NOT NULL,
    [recovery_id] nvarchar(100) NOT NULL,
    [triggering_condition] nvarchar(100) NOT NULL,
    [triggering_alert_id] uniqueidentifier NULL,
    [status] nvarchar(50) NOT NULL,
    [attempt_number] int NOT NULL,
    [max_attempts] int NOT NULL,
    [vault_id] nvarchar(34) NULL,
    [transaction_id] nvarchar(100) NULL,
    [operation_id] nvarchar(100) NULL,
    [actions_json] nvarchar(max) NULL,
    [context_json] nvarchar(max) NULL,
    [result_json] nvarchar(max) NULL,
    [error_message] nvarchar(2000) NULL,
    [success] bit NOT NULL,
    [started_at] datetime2 NOT NULL,
    [completed_at] datetime2 NULL,
    [duration_ms] bigint NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_sentinel_live_monitor_recoveries] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.sentinel_live_monitor_states', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sentinel_live_monitor_states] (
    [id] uniqueidentifier NOT NULL,
    [state_id] nvarchar(100) NOT NULL,
    [monitor_mode] nvarchar(50) NOT NULL,
    [health_status] nvarchar(50) NOT NULL,
    [system_health_score] float NOT NULL,
    [active_alerts_count] int NOT NULL,
    [total_events_processed] bigint NOT NULL,
    [total_alerts_raised] bigint NOT NULL,
    [total_recoveries_attempted] bigint NOT NULL,
    [total_recoveries_succeeded] bigint NOT NULL,
    [total_recoveries_failed] bigint NOT NULL,
    [average_recovery_time_ms] float NOT NULL,
    [current_queue_depth] int NOT NULL,
    [lick_verify_enabled] bit NOT NULL,
    [krpt_verify_enabled] bit NOT NULL,
    [auto_recover_enabled] bit NOT NULL,
    [monitoring_interval_ms] int NOT NULL,
    [authority_chain_id] nvarchar(100) NULL,
    [authority_chain_last_updated] datetime2 NULL,
    [authority_chain_is_stale] bit NOT NULL,
    [mirror_primary_node_id] nvarchar(100) NULL,
    [mirror_replica_node_id] nvarchar(100) NULL,
    [mirror_drift_ms] bigint NOT NULL,
    [mirror_drift_detected] bit NOT NULL,
    [downstream_pending_acks] int NOT NULL,
    [downstream_healthy_systems] int NOT NULL,
    [downstream_total_systems] int NOT NULL,
    [posting_queue_depth] int NOT NULL,
    [posting_queue_is_stalled] bit NOT NULL,
    [posting_queue_stalled_since] datetime2 NULL,
    [current_recovery_id] uniqueidentifier NULL,
    [current_recovery_condition] nvarchar(100) NULL,
    [state_snapshot_json] nvarchar(max) NULL,
    [metrics_json] nvarchar(max) NULL,
    [configuration_json] nvarchar(max) NULL,
    [timestamp] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_sentinel_live_monitor_states] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.sentinel_operators', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sentinel_operators] (
    [id] uniqueidentifier NOT NULL,
    [operator_id] nvarchar(100) NOT NULL,
    [operator_name] nvarchar(255) NOT NULL,
    [display_name] nvarchar(255) NULL,
    [email] nvarchar(255) NULL,
    [operator_type] nvarchar(50) NOT NULL,
    [role] nvarchar(100) NOT NULL,
    [kore_identity_id] nvarchar(100) NULL,
    [azure_principal_id] nvarchar(100) NULL,
    [app_registration_id] nvarchar(100) NULL,
    [service_principal_id] nvarchar(100) NULL,
    [api_key_hash] nvarchar(128) NULL,
    [api_key_prefix] nvarchar(10) NULL,
    [api_key_expires_at] datetime2 NULL,
    [access_token_hash] nvarchar(128) NULL,
    [access_token_expires_at] datetime2 NULL,
    [is_active] bit NOT NULL,
    [is_authorized] bit NOT NULL,
    [authorized_by] nvarchar(100) NULL,
    [authorized_at] datetime2 NULL,
    [authorization_notes] nvarchar(1000) NULL,
    [is_canonical_allowed] bit NOT NULL,
    [trust_level] nvarchar(50) NULL,
    [permissions_json] nvarchar(max) NULL,
    [metadata] nvarchar(max) NULL,
    [last_activity_at] datetime2 NULL,
    [last_login_at] datetime2 NULL,
    [login_count] int NOT NULL,
    [disabled_at] datetime2 NULL,
    [disabled_by] nvarchar(100) NULL,
    [disable_reason] nvarchar(500) NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_sentinel_operators] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.Sequences', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[Sequences] (
    [Type] nvarchar(450) NOT NULL,
    [MonthYear] nvarchar(450) NOT NULL,
    [CurrentId] int NOT NULL,
    CONSTRAINT [PK_Sequences] PRIMARY KEY ([Type], [MonthYear])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_audit_hashes] (
    [Id] bigint NOT NULL IDENTITY,
    [HashId] nvarchar(36) NOT NULL,
    [EntityType] nvarchar(50) NOT NULL,
    [EntityId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NULL,
    [HashAlgorithm] nvarchar(50) NOT NULL,
    [ContentHash] nvarchar(128) NOT NULL,
    [PreviousHash] nvarchar(128) NULL,
    [ChainHash] nvarchar(128) NULL,
    [IsBlockchainAnchored] bit NOT NULL,
    [BlockchainAnchoredAt] datetime2 NULL,
    [BlockchainNetwork] nvarchar(100) NULL,
    [BlockchainTxHash] nvarchar(100) NULL,
    [BlockNumber] bigint NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_audit_hashes] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_events', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_events] (
    [Id] bigint NOT NULL IDENTITY,
    [EventId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NOT NULL,
    [UETR] nvarchar(36) NULL,
    [TRN] nvarchar(50) NULL,
    [IMAD] nvarchar(50) NULL,
    [OMAD] nvarchar(50) NULL,
    [EventType] nvarchar(50) NOT NULL,
    [MessageType] nvarchar(50) NOT NULL,
    [Rail] nvarchar(50) NOT NULL,
    [SourceBank] nvarchar(100) NOT NULL,
    [SourceBankSwift] nvarchar(20) NULL,
    [TargetBank] nvarchar(100) NOT NULL,
    [TargetBankSwift] nvarchar(20) NULL,
    [Amount] decimal(38,2) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [PostingStatus] nvarchar(50) NOT NULL,
    [BankAckReceived] bit NOT NULL,
    [BankAckReceivedAt] datetime2 NULL,
    [InternallyPosted] bit NOT NULL,
    [InternallyPostedAt] datetime2 NULL,
    [SyntheticMt910Generated] bit NOT NULL,
    [SyntheticMt910GeneratedAt] datetime2 NULL,
    [SyntheticCamtGenerated] bit NOT NULL,
    [SyntheticCamtGeneratedAt] datetime2 NULL,
    [PostingDemandEmitted] bit NOT NULL,
    [PostingDemandEmittedAt] datetime2 NULL,
    [SlaStatus] nvarchar(50) NULL,
    [SlaBreachMinutes] int NULL,
    [OriginalMessageJson] nvarchar(max) NULL,
    [SyntheticMt910Json] nvarchar(max) NULL,
    [SyntheticCamtJson] nvarchar(max) NULL,
    [PostingDemandJson] nvarchar(max) NULL,
    [AuditHash] nvarchar(128) NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_events] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_evidence_packs] (
    [Id] bigint NOT NULL IDENTITY,
    [PackId] nvarchar(36) NOT NULL,
    [EventId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NOT NULL,
    [UETR] nvarchar(36) NULL,
    [PackType] nvarchar(50) NOT NULL,
    [TargetRegulator] nvarchar(50) NOT NULL,
    [Jurisdiction] nvarchar(50) NOT NULL,
    [BankName] nvarchar(100) NOT NULL,
    [BankSwift] nvarchar(20) NULL,
    [Amount] decimal(38,2) NULL,
    [Currency] nvarchar(3) NULL,
    [PackStatus] nvarchar(50) NOT NULL,
    [GeneratedAt] datetime2 NOT NULL,
    [IsSubmitted] bit NOT NULL,
    [SubmittedAt] datetime2 NULL,
    [SubmissionReference] nvarchar(100) NULL,
    [PdfPath] nvarchar(500) NULL,
    [JsonPath] nvarchar(500) NULL,
    [ZipPath] nvarchar(500) NULL,
    [TimelineJson] nvarchar(max) NULL,
    [AckProofsJson] nvarchar(max) NULL,
    [PostingFailuresJson] nvarchar(max) NULL,
    [ExposureMapJson] nvarchar(max) NULL,
    [LegalAssertionsJson] nvarchar(max) NULL,
    [PackHash] nvarchar(128) NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_evidence_packs] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_force_release_notices] (
    [Id] bigint NOT NULL IDENTITY,
    [NoticeId] nvarchar(36) NOT NULL,
    [EventId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NOT NULL,
    [UETR] nvarchar(36) NULL,
    [EscalationId] nvarchar(36) NULL,
    [BankName] nvarchar(100) NOT NULL,
    [BankSwift] nvarchar(20) NULL,
    [BankCode] nvarchar(50) NOT NULL,
    [Amount] decimal(38,2) NULL,
    [Currency] nvarchar(3) NULL,
    [NoticeType] nvarchar(50) NOT NULL,
    [NoticeStatus] nvarchar(50) NOT NULL,
    [GeneratedAt] datetime2 NOT NULL,
    [SentAt] datetime2 NULL,
    [Deadline] datetime2 NOT NULL,
    [AckReferences] nvarchar(500) NULL,
    [SlaBreachDetails] nvarchar(500) NULL,
    [DemandedActions] nvarchar(1000) NULL,
    [EscalationPath] nvarchar(500) NULL,
    [PdfPath] nvarchar(500) NULL,
    [DocxPath] nvarchar(500) NULL,
    [JsonPath] nvarchar(500) NULL,
    [NoticeContentJson] nvarchar(max) NULL,
    [BankContactsJson] nvarchar(max) NULL,
    [NoticeHash] nvarchar(128) NULL,
    [EvidenceHash] nvarchar(128) NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_force_release_notices] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_ledger_exposures] (
    [Id] bigint NOT NULL IDENTITY,
    [ExposureId] nvarchar(36) NOT NULL,
    [EventId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NOT NULL,
    [UETR] nvarchar(36) NULL,
    [BankName] nvarchar(100) NOT NULL,
    [BankSwift] nvarchar(20) NULL,
    [InferredLedgerName] nvarchar(100) NOT NULL,
    [TrapState] nvarchar(50) NOT NULL,
    [HoldClassification] nvarchar(50) NOT NULL,
    [Amount] decimal(38,2) NULL,
    [Currency] nvarchar(3) NULL,
    [SlaBreachTimestamp] datetime2 NULL,
    [SlaBreachMinutes] int NULL,
    [NarrativeContradictionIndex] decimal(5,2) NULL,
    [BankNarrative] nvarchar(1000) NULL,
    [KoreNetNarrative] nvarchar(1000) NULL,
    [ContradictionDetails] nvarchar(1000) NULL,
    [IsExposureActive] bit NOT NULL,
    [ExposureResolvedAt] datetime2 NULL,
    [ResolutionNotes] nvarchar(500) NULL,
    [EvidenceJson] nvarchar(max) NULL,
    [TimelineJson] nvarchar(max) NULL,
    [ExposureHash] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_ledger_exposures] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_posting_assertions] (
    [Id] bigint NOT NULL IDENTITY,
    [AssertionId] nvarchar(36) NOT NULL,
    [EventId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NOT NULL,
    [UETR] nvarchar(36) NULL,
    [AssertionType] nvarchar(50) NOT NULL,
    [AssertionStatus] nvarchar(50) NOT NULL,
    [Amount] decimal(38,2) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [BeneficiaryLedger] nvarchar(100) NOT NULL,
    [TreasuryLedger] nvarchar(100) NOT NULL,
    [AssertedAt] datetime2 NOT NULL,
    [IsWithdrawalReady] bit NOT NULL,
    [WithdrawalReadyAt] datetime2 NULL,
    [BankAckId] nvarchar(36) NULL,
    [BankAckTimestamp] datetime2 NULL,
    [BankPostedCredit] bit NOT NULL,
    [BankPostedCreditAt] datetime2 NULL,
    [SlaThresholdMinutes] int NOT NULL,
    [SlaBreached] bit NOT NULL,
    [SlaBreachedAt] datetime2 NULL,
    [PostingDemandJson] nvarchar(max) NULL,
    [SyntheticMt910Json] nvarchar(max) NULL,
    [TreasuryBookingInstructionJson] nvarchar(max) NULL,
    [AssertionHash] nvarchar(128) NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_posting_assertions] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_regulator_cases] (
    [Id] bigint NOT NULL IDENTITY,
    [CaseId] nvarchar(36) NOT NULL,
    [EventId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NOT NULL,
    [UETR] nvarchar(36) NULL,
    [EvidencePackId] nvarchar(36) NULL,
    [Regulator] nvarchar(50) NOT NULL,
    [Jurisdiction] nvarchar(50) NOT NULL,
    [BankName] nvarchar(100) NOT NULL,
    [BankSwift] nvarchar(20) NULL,
    [Amount] decimal(38,2) NULL,
    [Currency] nvarchar(3) NULL,
    [CaseStatus] nvarchar(50) NOT NULL,
    [SubmissionMode] nvarchar(50) NOT NULL,
    [SubmittedAt] datetime2 NULL,
    [SubmissionReference] nvarchar(100) NULL,
    [RegulatorCaseNumber] nvarchar(100) NULL,
    [RegulatorAcknowledgedAt] datetime2 NULL,
    [RegulatorResponse] nvarchar(500) NULL,
    [RegulatorRespondedAt] datetime2 NULL,
    [ResolutionStatus] nvarchar(50) NULL,
    [ResolvedAt] datetime2 NULL,
    [ResolutionNotes] nvarchar(1000) NULL,
    [SubmissionPayloadJson] nvarchar(max) NULL,
    [ResponsePayloadJson] nvarchar(max) NULL,
    [CaseHash] nvarchar(128) NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_regulator_cases] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_sentinel_escalations] (
    [Id] bigint NOT NULL IDENTITY,
    [EscalationId] nvarchar(36) NOT NULL,
    [EventId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NOT NULL,
    [UETR] nvarchar(36) NULL,
    [BankName] nvarchar(100) NOT NULL,
    [BankSwift] nvarchar(20) NULL,
    [Amount] decimal(38,2) NULL,
    [Currency] nvarchar(3) NULL,
    [CurrentTier] int NOT NULL,
    [TierName] nvarchar(50) NOT NULL,
    [TriggerType] nvarchar(50) NOT NULL,
    [TriggerReason] nvarchar(500) NULL,
    [EscalationStatus] nvarchar(50) NOT NULL,
    [EscalationStartedAt] datetime2 NOT NULL,
    [TierStartedAt] datetime2 NULL,
    [TierSlaMinutes] int NOT NULL,
    [TierSlaDeadline] datetime2 NULL,
    [TierSlaBreached] bit NOT NULL,
    [TierSlaBreachedAt] datetime2 NULL,
    [HumanGateRequired] bit NOT NULL,
    [HumanGateAcknowledged] bit NOT NULL,
    [HumanGateAcknowledgedAt] datetime2 NULL,
    [HumanGateAcknowledgedBy] nvarchar(100) NULL,
    [CurrentActions] nvarchar(500) NULL,
    [NotificationsSent] nvarchar(500) NULL,
    [EscalationResolvedAt] datetime2 NULL,
    [ResolutionType] nvarchar(50) NULL,
    [ResolutionNotes] nvarchar(1000) NULL,
    [TierHistoryJson] nvarchar(max) NULL,
    [EvidenceJson] nvarchar(max) NULL,
    [EscalationHash] nvarchar(128) NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_sentinel_escalations] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_withdrawal_plan_steps] (
    [Id] bigint NOT NULL IDENTITY,
    [StepId] nvarchar(36) NOT NULL,
    [PlanId] nvarchar(36) NOT NULL,
    [StepOrder] int NOT NULL,
    [BankName] nvarchar(100) NOT NULL,
    [BankSwift] nvarchar(20) NULL,
    [BankCode] nvarchar(50) NOT NULL,
    [Amount] decimal(38,2) NOT NULL,
    [Currency] nvarchar(3) NULL,
    [StepStatus] nvarchar(50) NOT NULL,
    [ScheduledAt] datetime2 NULL,
    [ExecutedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [IsBlocked] bit NOT NULL,
    [BlockReason] nvarchar(500) NULL,
    [BlockedAt] datetime2 NULL,
    [IsAdapted] bit NOT NULL,
    [AdaptationReason] nvarchar(500) NULL,
    [AssertionId] nvarchar(36) NULL,
    [EvidencePackId] nvarchar(36) NULL,
    [ExecutionDetailsJson] nvarchar(max) NULL,
    [StepHash] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_settlement_authority_withdrawal_plan_steps] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans', N'U') IS NULL
BEGIN
CREATE TABLE [settlement_authority].[settlement_authority_withdrawal_plans] (
    [Id] bigint NOT NULL IDENTITY,
    [PlanId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NOT NULL,
    [PlanName] nvarchar(50) NOT NULL,
    [Strategy] nvarchar(50) NOT NULL,
    [PlanStatus] nvarchar(50) NOT NULL,
    [TotalAmount] decimal(38,2) NOT NULL,
    [Currency] nvarchar(3) NULL,
    [TotalBanks] int NOT NULL,
    [CompletedBanks] int NOT NULL,
    [FailedBanks] int NOT NULL,
    [BlockedBanks] int NOT NULL,
    [PlannedAt] datetime2 NOT NULL,
    [ExecutionStartedAt] datetime2 NULL,
    [ExecutionCompletedAt] datetime2 NULL,
    [BankTargetsJson] nvarchar(max) NULL,
    [ExecutionSequenceJson] nvarchar(max) NULL,
    [ExecutionLogsJson] nvarchar(max) NULL,
    [AdaptationsJson] nvarchar(max) NULL,
    [AssertionLinksJson] nvarchar(max) NULL,
    [EvidenceLinksJson] nvarchar(max) NULL,
    [PlaybookPath] nvarchar(500) NULL,
    [PlanHash] nvarchar(128) NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_withdrawal_plans] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.settlement_configurations', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[settlement_configurations] (
    [ConfigId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [RailId] nvarchar(64) NOT NULL,
    [SettlementWindows] nvarchar(max) NOT NULL,
    [CutoffTimes] nvarchar(max) NOT NULL,
    [CurrencyMappings] nvarchar(max) NOT NULL,
    [CounterpartyMappings] nvarchar(max) NOT NULL,
    [RoutingLogic] nvarchar(max) NOT NULL,
    [CapabilityFlags] nvarchar(max) NOT NULL,
    [DefaultCurrency] nvarchar(16) NOT NULL,
    [SettlementMode] nvarchar(64) NOT NULL,
    [Version] int NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'active',
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_settlement_configurations] PRIMARY KEY ([ConfigId])
);
END
GO

IF OBJECT_ID(N'fabric.SettlementProvenTimes', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[SettlementProvenTimes] (
    [KoreId] nvarchar(200) NOT NULL,
    [ProvenAt] datetime2 NOT NULL,
    CONSTRAINT [PK_SettlementProvenTimes] PRIMARY KEY ([KoreId])
);
END
GO

IF OBJECT_ID(N'fabric.sre_metrics_snapshots', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sre_metrics_snapshots] (
    [Id] bigint NOT NULL IDENTITY,
    [TenantId] nvarchar(64) NOT NULL,
    [ServiceName] nvarchar(128) NOT NULL,
    [MetricName] nvarchar(64) NOT NULL,
    [Value] decimal(18,6) NOT NULL,
    [Labels] nvarchar(max) NOT NULL,
    [RecordedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_sre_metrics_snapshots] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.sre_slo_definitions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[sre_slo_definitions] (
    [SloId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [ServiceName] nvarchar(128) NOT NULL,
    [MetricName] nvarchar(64) NOT NULL,
    [TargetValue] decimal(10,4) NOT NULL,
    [TargetUnit] nvarchar(16) NOT NULL,
    [CurrentValue] decimal(10,4) NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'healthy',
    [AlertConfig] nvarchar(max) NOT NULL,
    [ErrorBudget] nvarchar(max) NOT NULL,
    [WindowDays] int NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_sre_slo_definitions] PRIMARY KEY ([SloId])
);
END
GO

IF OBJECT_ID(N'fabric.swift_bic_configurations', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[swift_bic_configurations] (
    [id] uniqueidentifier NOT NULL,
    [swift_bic] nvarchar(11) NOT NULL,
    [country_code] nvarchar(2) NOT NULL,
    [institution_code] nvarchar(4) NOT NULL,
    [location_code] nvarchar(2) NOT NULL,
    [branch_code] nvarchar(3) NOT NULL,
    [institution_name] nvarchar(256) NOT NULL,
    [city] nvarchar(128) NULL,
    [address_line1] nvarchar(256) NULL,
    [address_line2] nvarchar(256) NULL,
    [postal_code] nvarchar(32) NULL,
    [is_active] bit NOT NULL,
    [created_at] datetime2 NOT NULL,
    [credential_json] nvarchar(max) NULL,
    CONSTRAINT [PK_swift_bic_configurations] PRIMARY KEY ([id])
);
END
GO

IF OBJECT_ID(N'fabric.threat_defense_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[threat_defense_events] (
    [Id] bigint NOT NULL IDENTITY,
    [TenantId] nvarchar(64) NOT NULL,
    [ThreatType] nvarchar(64) NOT NULL,
    [Severity] nvarchar(32) NOT NULL,
    [SourceIp] nvarchar(64) NOT NULL,
    [RequestPath] nvarchar(256) NOT NULL,
    [PayloadSignature] nvarchar(128) NOT NULL,
    [Nonce] nvarchar(128) NOT NULL,
    [ThreatDetails] nvarchar(max) NOT NULL,
    [Action] nvarchar(32) NOT NULL,
    [CircuitBreakerTripped] bit NOT NULL,
    [DetectedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_threat_defense_events] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'dashboard.transaction_case', N'U') IS NULL
BEGIN
CREATE TABLE [dashboard].[transaction_case] (
    [id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [uetr] uniqueidentifier NULL,
    [bank] nvarchar(100) NOT NULL,
    [channel] nvarchar(50) NOT NULL,
    [amount] decimal(18,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [value_date] datetime2 NOT NULL,
    [posted_at] datetime2 NOT NULL,
    [ledger_hash] nvarchar(128) NOT NULL,
    [ack_status] nvarchar(20) NOT NULL,
    [ack_types_seen] nvarchar(max) NOT NULL,
    [tier] int NOT NULL,
    [tier_entered_at] datetime2 NOT NULL,
    [sla_deadline_at] datetime2 NULL,
    [materiality] nvarchar(10) NOT NULL,
    [risk_flags] nvarchar(max) NOT NULL,
    [next_action] nvarchar(500) NULL,
    [owner] nvarchar(100) NULL,
    [last_contact_at] datetime2 NULL,
    [last_response_classification] nvarchar(30) NULL,
    [evidence_pack_uris] nvarchar(max) NOT NULL,
    [audit_hash_manifest_uri] nvarchar(500) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_transaction_case] PRIMARY KEY ([id]),
    CONSTRAINT [AK_transaction_case_kore_id] UNIQUE ([kore_id])
);
END
GO

IF OBJECT_ID(N'treasury_crypto.treasury_crypto_audit_trail', N'U') IS NULL
BEGIN
CREATE TABLE [treasury_crypto].[treasury_crypto_audit_trail] (
    [Id] bigint NOT NULL IDENTITY,
    [CorrelationId] nvarchar(50) NOT NULL,
    [EventType] nvarchar(100) NOT NULL,
    [EntityType] nvarchar(50) NOT NULL,
    [EntityId] uniqueidentifier NULL,
    [PayloadJson] nvarchar(max) NOT NULL,
    [PayloadHash] nvarchar(128) NOT NULL,
    [PreviousHash] nvarchar(128) NULL,
    [SignedHash] nvarchar(128) NOT NULL,
    [SignedBy] nvarchar(100) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [IpAddress] nvarchar(50) NULL,
    [UserAgent] nvarchar(200) NULL,
    CONSTRAINT [PK_treasury_crypto_audit_trail] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'treasury_crypto.treasury_crypto_payment_intents', N'U') IS NULL
BEGIN
CREATE TABLE [treasury_crypto].[treasury_crypto_payment_intents] (
    [Id] uniqueidentifier NOT NULL,
    [CorrelationId] nvarchar(50) NOT NULL,
    [IdempotencyKey] nvarchar(128) NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [AmountUsd] decimal(38,2) NOT NULL,
    [SourceCurrency] nvarchar(10) NOT NULL,
    [SourceBank] nvarchar(200) NOT NULL,
    [Rail] nvarchar(20) NOT NULL,
    [TargetAsset] nvarchar(20) NOT NULL,
    [OrderType] nvarchar(20) NOT NULL,
    [WithdrawalNetwork] nvarchar(20) NOT NULL,
    [DestinationWallet] nvarchar(100) NOT NULL,
    [RequestedBy] nvarchar(100) NOT NULL,
    [Memo] nvarchar(500) NULL,
    [DeadlineUtc] datetime2 NULL,
    [Status] nvarchar(50) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [ErrorCode] nvarchar(50) NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_treasury_crypto_payment_intents] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.treasury_ops_contacts', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[treasury_ops_contacts] (
    [contact_id] nvarchar(450) NOT NULL,
    [country] nvarchar(100) NOT NULL,
    [country_code] nvarchar(3) NOT NULL,
    [institution_name] nvarchar(500) NOT NULL,
    [institution_type] nvarchar(100) NOT NULL,
    [swift_code] nvarchar(11) NOT NULL,
    [department] nvarchar(200) NOT NULL,
    [contact_name] nvarchar(200) NOT NULL,
    [contact_title] nvarchar(200) NOT NULL,
    [contact_email] nvarchar(500) NOT NULL,
    [contact_phone] nvarchar(100) NOT NULL,
    [secondary_email] nvarchar(500) NOT NULL,
    [secondary_phone] nvarchar(100) NOT NULL,
    [contact_type] nvarchar(50) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [verification_level] nvarchar(50) NOT NULL,
    [ops_risk_flag] bit NOT NULL,
    [ops_risk_reason] nvarchar(1000) NOT NULL,
    [last_verified_at] datetime2 NULL,
    [verified_by] nvarchar(200) NOT NULL,
    [verification_method] nvarchar(100) NOT NULL,
    [verification_reference] nvarchar(500) NOT NULL,
    [sentinel_notified] bit NOT NULL,
    [sentinel_notification_at] datetime2 NULL,
    [notes] nvarchar(max) NOT NULL,
    [metadata] nvarchar(max) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [created_by] nvarchar(200) NOT NULL,
    [updated_by] nvarchar(200) NOT NULL,
    CONSTRAINT [PK_treasury_ops_contacts] PRIMARY KEY ([contact_id])
);
END
GO

IF OBJECT_ID(N'fabric.treasury_ops_outreach_logs', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[treasury_ops_outreach_logs] (
    [outreach_id] nvarchar(450) NOT NULL,
    [contact_id] nvarchar(450) NOT NULL,
    [country] nvarchar(100) NOT NULL,
    [institution_name] nvarchar(500) NOT NULL,
    [request_type] nvarchar(50) NOT NULL,
    [priority_level] nvarchar(20) NOT NULL,
    [requestor_identity] nvarchar(200) NOT NULL,
    [requestor_email] nvarchar(500) NOT NULL,
    [recipient_email] nvarchar(500) NOT NULL,
    [recipient_name] nvarchar(200) NOT NULL,
    [email_subject] nvarchar(500) NOT NULL,
    [email_body] nvarchar(max) NOT NULL,
    [email_sent] bit NOT NULL,
    [email_sent_at] datetime2 NULL,
    [email_message_id] nvarchar(500) NOT NULL,
    [email_delivery_status] nvarchar(50) NOT NULL,
    [response_received] bit NOT NULL,
    [response_received_at] datetime2 NULL,
    [response_content] nvarchar(max) NOT NULL,
    [response_from] nvarchar(500) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [escalation_level] int NOT NULL,
    [escalated_at] datetime2 NULL,
    [escalation_reason] nvarchar(1000) NOT NULL,
    [escalation_contact_id] nvarchar(100) NOT NULL,
    [response_deadline] datetime2 NOT NULL,
    [sla_breached] bit NOT NULL,
    [sla_breach_at] datetime2 NULL,
    [audit_trail] nvarchar(max) NOT NULL,
    [lick_signature] nvarchar(500) NOT NULL,
    [lick_timestamp] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [created_by] nvarchar(200) NOT NULL,
    CONSTRAINT [PK_treasury_ops_outreach_logs] PRIMARY KEY ([outreach_id])
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryBypassRequests', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryBypassRequests] (
    [RequestId] nvarchar(50) NOT NULL,
    [KoreId] nvarchar(200) NOT NULL,
    [BankCode] nvarchar(50) NOT NULL,
    [SourceVaultId] nvarchar(200) NOT NULL,
    [DestinationVaultId] nvarchar(200) NOT NULL,
    [Amount] decimal(18,4) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [Reason] nvarchar(500) NOT NULL,
    [Mode] int NOT NULL,
    [RequestedAt] datetime2 NOT NULL,
    [RequestedBy] nvarchar(200) NOT NULL,
    [LickSignature] nvarchar(500) NOT NULL,
    CONSTRAINT [PK_TreasuryBypassRequests] PRIMARY KEY ([RequestId])
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryBypassResults', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryBypassResults] (
    [ResultId] nvarchar(50) NOT NULL,
    [RequestId] nvarchar(50) NOT NULL,
    [Success] bit NOT NULL,
    [ExecutedMode] int NOT NULL,
    [BridgeTransactionId] nvarchar(100) NOT NULL,
    [AmountCredited] decimal(18,4) NOT NULL,
    [CreditedToVaultId] nvarchar(200) NOT NULL,
    [FormalPostingPending] bit NOT NULL,
    [ExecutedAt] datetime2 NOT NULL,
    [ExecutedBy] nvarchar(200) NOT NULL,
    [LickSignature] nvarchar(500) NOT NULL,
    [ErrorsJson] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_TreasuryBypassResults] PRIMARY KEY ([ResultId])
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryCryptoPurchaseAuditTrail', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryCryptoPurchaseAuditTrail] (
    [Id] bigint NOT NULL IDENTITY,
    [CorrelationId] nvarchar(100) NOT NULL,
    [EventType] nvarchar(100) NOT NULL,
    [PayloadJson] nvarchar(max) NOT NULL,
    [SignedHash] nvarchar(128) NOT NULL,
    [PreviousHash] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [KoreId] nvarchar(100) NULL,
    [IMAD] nvarchar(50) NULL,
    [OMAD] nvarchar(50) NULL,
    [OrderId] nvarchar(100) NULL,
    [WithdrawalId] nvarchar(100) NULL,
    [TxId] nvarchar(66) NULL,
    CONSTRAINT [PK_TreasuryCryptoPurchaseAuditTrail] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryPaymentIntents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryPaymentIntents] (
    [Id] uniqueidentifier NOT NULL,
    [CorrelationId] nvarchar(100) NOT NULL,
    [IdempotencyKey] nvarchar(128) NOT NULL,
    [AmountUsd] decimal(38,2) NOT NULL,
    [SourceBank] nvarchar(200) NOT NULL,
    [Rail] nvarchar(20) NOT NULL,
    [Asset] nvarchar(20) NOT NULL,
    [OrderType] nvarchar(20) NOT NULL,
    [WithdrawalNetwork] nvarchar(20) NOT NULL,
    [DestinationWalletErc20] nvarchar(42) NOT NULL,
    [RequestedByKoreId] nvarchar(100) NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [DeadlineUtc] datetime2 NOT NULL,
    [Memo] nvarchar(500) NULL,
    [Status] int NOT NULL,
    [RequiredApprovers] int NOT NULL,
    [CurrentApprovers] int NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [ErrorCode] nvarchar(50) NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_TreasuryPaymentIntents] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryPidCodes', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryPidCodes] (
    [Id] nvarchar(34) NOT NULL,
    [PidCode] nvarchar(100) NOT NULL,
    [CodeType] nvarchar(50) NOT NULL,
    [Institution] nvarchar(100) NOT NULL,
    [TreasuryOperation] nvarchar(100) NOT NULL,
    [AmountLimit] float NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [IsActive] bit NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [LastModified] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NOT NULL,
    [AuditTrail] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_TreasuryPidCodes] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryTransferAuditArtifacts', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryTransferAuditArtifacts] (
    [Id] uniqueidentifier NOT NULL,
    [ArtifactId] nvarchar(100) NOT NULL,
    [TransferId] nvarchar(50) NOT NULL,
    [ArtifactType] nvarchar(50) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [ContentHash] nvarchar(128) NOT NULL,
    [PreviousHash] nvarchar(128) NOT NULL,
    [ChainHash] nvarchar(128) NOT NULL,
    [Content] nvarchar(max) NOT NULL,
    [SignedBy] nvarchar(100) NOT NULL,
    [Signature] nvarchar(256) NOT NULL,
    CONSTRAINT [PK_TreasuryTransferAuditArtifacts] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryTransferEvents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryTransferEvents] (
    [Id] uniqueidentifier NOT NULL,
    [EventId] nvarchar(50) NOT NULL,
    [TransferId] nvarchar(50) NOT NULL,
    [EventType] nvarchar(100) NOT NULL,
    [Step] nvarchar(20) NOT NULL,
    [Timestamp] datetime2 NOT NULL,
    [Success] bit NOT NULL,
    [Message] nvarchar(1000) NULL,
    [ErrorCode] nvarchar(50) NULL,
    [Details] nvarchar(max) NULL,
    [PayloadHash] nvarchar(128) NULL,
    CONSTRAINT [PK_TreasuryTransferEvents] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryTransferInstructions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryTransferInstructions] (
    [Id] uniqueidentifier NOT NULL,
    [TransferId] nvarchar(50) NOT NULL,
    [CorrelationId] nvarchar(50) NOT NULL,
    [IdempotencyKey] nvarchar(128) NOT NULL,
    [IssuingBankName] nvarchar(200) NOT NULL,
    [IssuingBankCountry] nvarchar(10) NOT NULL,
    [IssuingBankTreasuryAccountRef] nvarchar(100) NOT NULL,
    [IssuingBankBic] nvarchar(20) NULL,
    [DeterminedRail] nvarchar(20) NOT NULL,
    [Amount] decimal(38,2) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [ValueDate] datetime2 NOT NULL,
    [BeneficiaryName] nvarchar(200) NOT NULL,
    [BeneficiaryBankName] nvarchar(200) NOT NULL,
    [BeneficiaryAccountType] nvarchar(50) NOT NULL,
    [BeneficiaryAccountNumberOrIban] nvarchar(100) NOT NULL,
    [BeneficiaryBranchCode] nvarchar(50) NULL,
    [BeneficiaryBranchName] nvarchar(100) NULL,
    [BeneficiaryBankBicSwift] nvarchar(20) NULL,
    [BeneficiaryCountry] nvarchar(10) NULL,
    [BeneficiaryAddress] nvarchar(500) NULL,
    [ReferenceLine] nvarchar(500) NOT NULL,
    [RequireAccountConfirmation] bit NOT NULL,
    [RequireNameMatch] bit NOT NULL,
    [AllowPartial] bit NOT NULL,
    [MaxRetries] int NOT NULL,
    [RequiredApprovers] int NOT NULL,
    [ApproverIds] nvarchar(max) NULL,
    [PurposeOfPayment] nvarchar(200) NOT NULL,
    [InvoiceOrCaseId] nvarchar(100) NULL,
    [KycReference] nvarchar(100) NULL,
    [AmlScreeningRequired] bit NOT NULL,
    [ExecutionProfile] nvarchar(30) NOT NULL,
    [RequestedBy] nvarchar(100) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [UETR] nvarchar(50) NULL,
    [KoreId] nvarchar(100) NULL,
    [BankReference] nvarchar(100) NULL,
    [JournalId] nvarchar(100) NULL,
    [Metadata] nvarchar(max) NULL,
    [CompletedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [ErrorCode] nvarchar(50) NULL,
    CONSTRAINT [PK_TreasuryTransferInstructions] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.ULLComplianceBroadcasts', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[ULLComplianceBroadcasts] (
    [Id] uniqueidentifier NOT NULL,
    [BroadcastId] uniqueidentifier NOT NULL,
    [Timestamp] datetimeoffset NOT NULL,
    [EntityId] nvarchar(450) NOT NULL,
    [EntityName] nvarchar(max) NOT NULL,
    [CISCorporationName] nvarchar(max) NOT NULL,
    [CISRegistrationNumber] nvarchar(max) NOT NULL,
    [CISDateOfIncorporation] datetime2 NOT NULL,
    [CISJurisdiction] nvarchar(max) NOT NULL,
    [CISRegisteredAddress] nvarchar(max) NOT NULL,
    [CISBoardMemberCount] int NOT NULL,
    [CISNonExecutiveDirectorCount] int NOT NULL,
    [CISCertificationStatus] nvarchar(max) NOT NULL,
    [CISCertificationDate] datetime2 NOT NULL,
    [CISCertifyingOfficer] nvarchar(max) NOT NULL,
    [BiometricsEnabled] bit NOT NULL,
    [BiometricVerificationStatus] nvarchar(max) NOT NULL,
    [BiometricLastVerificationDate] datetime2 NOT NULL,
    [BiometricAverageVerificationScore] float NOT NULL,
    [BiometricRecordCount] int NOT NULL,
    [KYCStatus] nvarchar(450) NOT NULL,
    [AMLStatus] nvarchar(450) NOT NULL,
    [RiskLevel] nvarchar(max) NOT NULL,
    [LastKYCVerification] datetime2 NOT NULL,
    [LastAMLScreening] datetime2 NOT NULL,
    [SARBCompliant] bit NOT NULL,
    [FICRegistered] bit NOT NULL,
    [FATFCompliant] bit NOT NULL,
    [ComplianceScore] float NOT NULL,
    [ComplianceFlags] nvarchar(max) NOT NULL,
    [OFACScreeningStatus] nvarchar(450) NOT NULL,
    [OFACCleared] bit NOT NULL,
    [OFACLastScreeningDate] datetime2 NOT NULL,
    [OFACSDNListMatch] bit NOT NULL,
    [OFACConsolidatedListMatch] bit NOT NULL,
    [OFACSanctionsMatch] bit NOT NULL,
    [OFACRiskRating] nvarchar(max) NOT NULL,
    [OFACScreeningResults] nvarchar(max) NOT NULL,
    [SovereigntyStatus] nvarchar(max) NOT NULL,
    [SovereigntyIsCompliant] bit NOT NULL,
    [SovereigntyComplianceScore] float NOT NULL,
    [SovereigntyLastValidationDate] datetime2 NOT NULL,
    [SovereigntyRecognizedJurisdictions] nvarchar(max) NOT NULL,
    [SovereigntyRegulatoryAuthorities] nvarchar(max) NOT NULL,
    [SovereigntyCrossBorderPermissions] nvarchar(max) NOT NULL,
    [SovereigntyInternationalTreaties] nvarchar(max) NOT NULL,
    [SovereigntyEntityClassification] nvarchar(max) NOT NULL,
    [SovereigntyMultiJurisdictionalCompliance] bit NOT NULL,
    [SovereigntyJurisdictionScores] nvarchar(max) NOT NULL,
    [ReservesAttestationStatus] nvarchar(max) NOT NULL,
    [ReservesIsAttested] bit NOT NULL,
    [ReservesLastAuditDate] datetime2 NOT NULL,
    [ReservesAuditorName] nvarchar(max) NOT NULL,
    [ReservesAuditorFirm] nvarchar(max) NOT NULL,
    [ReservesAssetsList] nvarchar(max) NOT NULL,
    [ReservesTotalReservesUSD] decimal(18,2) NOT NULL,
    [ReservesReserveCoverageRatio] float NOT NULL,
    [ReservesCollateralizationLevel] float NOT NULL,
    [ReservesProofType] nvarchar(max) NOT NULL,
    [ReservesBlockchainProofHash] nvarchar(max) NOT NULL,
    [ReservesNextAuditDate] datetime2 NOT NULL,
    [BroadcastStatus] nvarchar(max) NOT NULL,
    [Recipients] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_ULLComplianceBroadcasts] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.UnifiedAuditEntries', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[UnifiedAuditEntries] (
    [AuditId] nvarchar(100) NOT NULL,
    [BitcoinTxId] nvarchar(200) NOT NULL,
    [Uetr] nvarchar(200) NOT NULL,
    [Amount] float NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [Timestamp] datetimeoffset NOT NULL,
    [UnifiedHash] nvarchar(128) NOT NULL,
    [PreviousHash] nvarchar(128) NOT NULL,
    [ChainHash] nvarchar(128) NOT NULL,
    [BitcoinBlockHash] nvarchar(200) NOT NULL,
    [BitcoinConfirmations] int NOT NULL,
    [SwiftReference] nvarchar(200) NOT NULL,
    [SwiftStatus] nvarchar(100) NOT NULL,
    [SenderAccount] nvarchar(200) NOT NULL,
    [ReceiverAccount] nvarchar(200) NOT NULL,
    [BridgeDirection] nvarchar(50) NOT NULL,
    [CreatedAt] datetimeoffset NOT NULL,
    [MetadataJson] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_UnifiedAuditEntries] PRIMARY KEY ([AuditId])
);
END
GO

IF OBJECT_ID(N'fabric.UserMigrationHistory', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[UserMigrationHistory] (
    [Id] int NOT NULL IDENTITY,
    [MigrationId] nvarchar(34) NOT NULL,
    [SandboxUserId] nvarchar(34) NULL,
    [ProductionUserId] nvarchar(34) NULL,
    [Status] nvarchar(50) NOT NULL,
    [Stage] nvarchar(50) NULL,
    [StartedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [KycAmlPassed] bit NOT NULL,
    [OfacScreeningPassed] bit NOT NULL,
    [RetryCount] int NOT NULL,
    [ErrorDetails] nvarchar(max) NULL,
    [ValidationErrors] nvarchar(max) NULL,
    [AssignedRoles] nvarchar(max) NULL,
    [InitiatedBy] nvarchar(200) NULL,
    [AuditTrail] nvarchar(max) NULL,
    CONSTRAINT [PK_UserMigrationHistory] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.validation_gate_results', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[validation_gate_results] (
    [ResultId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [GateName] nvarchar(64) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [MonitoringLive] bit NOT NULL,
    [LogsVerified] bit NOT NULL,
    [SecurityActive] bit NOT NULL,
    [RailsValidated] bit NOT NULL,
    [FailoverTested] bit NOT NULL,
    [ReportingActive] bit NOT NULL,
    [CheckDetails] nvarchar(max) NOT NULL,
    [Blockers] nvarchar(max) NOT NULL,
    [ValidatedBy] nvarchar(256) NOT NULL,
    [ValidatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_validation_gate_results] PRIMARY KEY ([ResultId])
);
END
GO

IF OBJECT_ID(N'fabric.Values', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[Values] (
    [Id] int NOT NULL IDENTITY,
    [Key] nvarchar(max) NOT NULL,
    [Value] nvarchar(max) NOT NULL,
    [Owner] nvarchar(max) NOT NULL,
    [Updated] datetime2 NOT NULL,
    CONSTRAINT [PK_Values] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.zero_trust_policies', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[zero_trust_policies] (
    [PolicyId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [PolicyName] nvarchar(128) NOT NULL,
    [PolicyType] nvarchar(64) NOT NULL,
    [Rules] nvarchar(max) NOT NULL,
    [DeviceFingerprints] nvarchar(max) NOT NULL,
    [GeoVelocityConfig] nvarchar(max) NOT NULL,
    [BehavioralBaseline] nvarchar(max) NOT NULL,
    [PrivilegeAnomalyConfig] nvarchar(max) NOT NULL,
    [ContinuousAuthEnabled] bit NOT NULL,
    [ReauthIntervalMinutes] int NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [Version] int NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_zero_trust_policies] PRIMARY KEY ([PolicyId])
);
END
GO

IF OBJECT_ID(N'invariants.convergence_obligations', N'U') IS NULL
BEGIN
CREATE TABLE [invariants].[convergence_obligations] (
    [id] uniqueidentifier NOT NULL,
    [obligation_id] nvarchar(100) NOT NULL,
    [ack_event_id] uniqueidentifier NOT NULL,
    [status] nvarchar(30) NOT NULL,
    [target_state] nvarchar(50) NOT NULL,
    [current_state] nvarchar(50) NOT NULL,
    [sla_deadline] datetime2 NOT NULL,
    [sla_breached] bit NOT NULL,
    [sla_breached_at] datetime2 NULL,
    [escalation_tier] int NOT NULL,
    [converged_at] datetime2 NULL,
    [retry_count] int NOT NULL,
    [last_retry_at] datetime2 NULL,
    [evidence_pack_id] uniqueidentifier NULL,
    [actions_json] nvarchar(max) NULL,
    [correlation_id] uniqueidentifier NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    CONSTRAINT [PK_convergence_obligations] PRIMARY KEY ([id]),
    CONSTRAINT [FK_convergence_obligations_acknowledgement_events_ack_event_id] FOREIGN KEY ([ack_event_id]) REFERENCES [invariants].[acknowledgement_events] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'ops.approval_step', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[approval_step] (
    [id] uniqueidentifier NOT NULL,
    [approval_request_id] uniqueidentifier NOT NULL,
    [step_number] int NOT NULL,
    [required_role] nvarchar(50) NOT NULL,
    [required_user_id] nvarchar(100) NULL,
    [status] nvarchar(20) NOT NULL,
    [approver_user_id] nvarchar(100) NULL,
    [approver_user_name] nvarchar(255) NULL,
    [approver_role] nvarchar(100) NULL,
    [processed_at] datetime2 NULL,
    [decision] nvarchar(20) NULL,
    [comments] nvarchar(2000) NULL,
    [signature_hash] nvarchar(128) NULL,
    [delegation_from_user_id] nvarchar(100) NULL,
    [delegation_reason] nvarchar(500) NULL,
    [skipped] bit NOT NULL,
    [skip_reason] nvarchar(500) NULL,
    [reminder_sent] bit NOT NULL,
    [reminder_sent_at] datetime2 NULL,
    [reminder_count] int NOT NULL,
    [escalated] bit NOT NULL,
    [escalated_at] datetime2 NULL,
    [escalated_to_user_id] nvarchar(100) NULL,
    [deadline] datetime2 NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    CONSTRAINT [PK_approval_step] PRIMARY KEY ([id]),
    CONSTRAINT [FK_approval_step_approval_request_approval_request_id] FOREIGN KEY ([approval_request_id]) REFERENCES [ops].[approval_request] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.bank_application_audit_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_application_audit_events] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(128) NOT NULL,
    [Actor] nvarchar(256) NOT NULL,
    [EventData] nvarchar(max) NOT NULL,
    [IpAddress] nvarchar(64) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    CONSTRAINT [PK_bank_application_audit_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_bank_application_audit_events_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.bank_application_documents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_application_documents] (
    [DocumentId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [FileName] nvarchar(256) NOT NULL,
    [ContentType] nvarchar(128) NOT NULL,
    [FileSizeBytes] bigint NOT NULL,
    [FileHash] nvarchar(128) NOT NULL,
    [BlobStoragePath] nvarchar(512) NOT NULL,
    [ScanStatus] nvarchar(32) NOT NULL DEFAULT N'pending',
    [ScanResult] nvarchar(512) NOT NULL,
    [DocumentType] nvarchar(64) NOT NULL,
    [IsEncrypted] bit NOT NULL DEFAULT CAST(1 AS bit),
    [UploadedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    CONSTRAINT [PK_bank_application_documents] PRIMARY KEY ([DocumentId]),
    CONSTRAINT [FK_bank_application_documents_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.bank_application_state_transitions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_application_state_transitions] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [FromStatus] nvarchar(32) NOT NULL,
    [ToStatus] nvarchar(32) NOT NULL,
    [TriggeredBy] nvarchar(256) NOT NULL,
    [Reason] nvarchar(1024) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [TransitionedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_bank_application_state_transitions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_bank_application_state_transitions_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.bank_onboarding_cross_integration_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_onboarding_cross_integration_events] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [TargetService] nvarchar(128) NOT NULL,
    [Operation] nvarchar(64) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [RequestPayload] nvarchar(max) NOT NULL,
    [ResponsePayload] nvarchar(max) NOT NULL,
    [ErrorMessage] nvarchar(512) NOT NULL,
    [RetryCount] int NOT NULL,
    [InitiatedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    CONSTRAINT [PK_bank_onboarding_cross_integration_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_bank_onboarding_cross_integration_events_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.bank_onboarding_lick_signatures', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_onboarding_lick_signatures] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [LickVariant] nvarchar(128) NOT NULL,
    [Signature] nvarchar(512) NOT NULL,
    [SignedData] nvarchar(256) NOT NULL,
    [AuthorizedBy] nvarchar(256) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [OperationId] nvarchar(128) NOT NULL,
    [KeyDomain] nvarchar(64) NOT NULL,
    [GeneratedAt] datetime2 NOT NULL,
    [ValidatedAt] datetime2 NULL,
    [ExpiredAt] datetime2 NULL,
    [RevokedAt] datetime2 NULL,
    CONSTRAINT [PK_bank_onboarding_lick_signatures] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_bank_onboarding_lick_signatures_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.bank_onboarding_orchestration_steps', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_onboarding_orchestration_steps] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [WorkflowId] nvarchar(128) NOT NULL,
    [StepName] nvarchar(64) NOT NULL,
    [StepOrder] int NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [ExecutedBy] nvarchar(256) NOT NULL,
    [StepData] nvarchar(max) NOT NULL,
    [ErrorMessage] nvarchar(512) NOT NULL,
    [StartedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_bank_onboarding_orchestration_steps] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_bank_onboarding_orchestration_steps_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.bank_onboarding_uv_checks', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_onboarding_uv_checks] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [UvVariant] nvarchar(64) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [Details] nvarchar(1024) NOT NULL,
    [RiskContribution] decimal(5,2) NOT NULL,
    [DataSource] nvarchar(256) NOT NULL,
    [CheckedBy] nvarchar(128) NOT NULL,
    [CheckedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    CONSTRAINT [PK_bank_onboarding_uv_checks] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_bank_onboarding_uv_checks_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.bank_onboarding_validation_gates', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_onboarding_validation_gates] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [GateName] nvarchar(64) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [CheckResults] nvarchar(max) NOT NULL,
    [TotalChecks] int NOT NULL,
    [PassedChecks] int NOT NULL,
    [FailedChecks] int NOT NULL,
    [ExecutedBy] nvarchar(256) NOT NULL,
    [ExecutedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_bank_onboarding_validation_gates] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_bank_onboarding_validation_gates_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'ops.bank_feed_cursor', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[bank_feed_cursor] (
    [id] uniqueidentifier NOT NULL,
    [bank_profile_id] uniqueidentifier NOT NULL,
    [bank_code] nvarchar(20) NOT NULL,
    [account_number] nvarchar(50) NOT NULL,
    [feed_type] nvarchar(50) NOT NULL,
    [last_statement_date] datetime2 NULL,
    [last_statement_number] nvarchar(50) NULL,
    [last_transaction_date] datetime2 NULL,
    [last_transaction_reference] nvarchar(255) NULL,
    [last_closing_balance] decimal(18,4) NULL,
    [last_closing_balance_date] datetime2 NULL,
    [cursor_position] nvarchar(500) NULL,
    [cursor_metadata_json] nvarchar(max) NULL,
    [last_poll_at] datetime2 NOT NULL,
    [last_poll_status] nvarchar(50) NULL,
    [last_poll_error] nvarchar(2000) NULL,
    [last_successful_poll_at] datetime2 NULL,
    [consecutive_failures] int NOT NULL,
    [total_statements_processed] bigint NOT NULL,
    [total_transactions_processed] bigint NOT NULL,
    [next_poll_at] datetime2 NULL,
    [is_paused] bit NOT NULL,
    [paused_at] datetime2 NULL,
    [paused_reason] nvarchar(500) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_bank_feed_cursor] PRIMARY KEY ([id]),
    CONSTRAINT [FK_bank_feed_cursor_bank_profile_bank_profile_id] FOREIGN KEY ([bank_profile_id]) REFERENCES [ops].[bank_profile] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'railsync.evidence_bundle', N'U') IS NULL
BEGIN
CREATE TABLE [railsync].[evidence_bundle] (
    [id] uniqueidentifier NOT NULL,
    [bundle_id] nvarchar(50) NOT NULL,
    [payment_id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [bundle_type] nvarchar(50) NOT NULL,
    [status] nvarchar(30) NOT NULL,
    [external_events_json] nvarchar(max) NULL,
    [settlement_confirmations_json] nvarchar(max) NULL,
    [statement_lines_json] nvarchar(max) NULL,
    [gl_postings_json] nvarchar(max) NULL,
    [subledger_postings_json] nvarchar(max) NULL,
    [matching_decisions_json] nvarchar(max) NULL,
    [break_history_json] nvarchar(max) NULL,
    [state_transitions_json] nvarchar(max) NULL,
    [reversals_json] nvarchar(max) NULL,
    [compliance_checks_json] nvarchar(max) NULL,
    [risk_assessments_json] nvarchar(max) NULL,
    [timeline_json] nvarchar(max) NULL,
    [summary_json] nvarchar(max) NULL,
    [artifact_count] int NOT NULL,
    [bundle_hash] nvarchar(128) NULL,
    [blockchain_anchor_tx] nvarchar(128) NULL,
    [blockchain_anchor_at] datetime2 NULL,
    [exported_for_audit] bit NOT NULL,
    [exported_for_audit_at] datetime2 NULL,
    [audit_export_ref] nvarchar(100) NULL,
    [exported_for_regulator] bit NOT NULL,
    [exported_for_regulator_at] datetime2 NULL,
    [regulator_export_ref] nvarchar(100) NULL,
    [exported_for_discovery] bit NOT NULL,
    [exported_for_discovery_at] datetime2 NULL,
    [discovery_export_ref] nvarchar(100) NULL,
    [blob_path] nvarchar(500) NULL,
    [blob_size_bytes] bigint NULL,
    [export_format] nvarchar(20) NULL,
    [legal_hold] bit NOT NULL,
    [legal_hold_at] datetime2 NULL,
    [legal_hold_reason] nvarchar(500) NULL,
    [retention_days] int NOT NULL,
    [expires_at] datetime2 NULL,
    [correlation_id] uniqueidentifier NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_evidence_bundle] PRIMARY KEY ([id]),
    CONSTRAINT [FK_evidence_bundle_canonical_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [railsync].[canonical_payment] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'railsync.reconciliation_break', N'U') IS NULL
BEGIN
CREATE TABLE [railsync].[reconciliation_break] (
    [id] uniqueidentifier NOT NULL,
    [break_id] nvarchar(50) NOT NULL,
    [break_type] nvarchar(50) NOT NULL,
    [payment_id] uniqueidentifier NULL,
    [kore_id] nvarchar(100) NULL,
    [severity] nvarchar(10) NOT NULL,
    [status] nvarchar(30) NOT NULL,
    [previous_status] nvarchar(30) NULL,
    [owner_queue] nvarchar(50) NOT NULL,
    [assigned_to] nvarchar(100) NULL,
    [opened_at] datetime2 NOT NULL,
    [sla_deadline] datetime2 NOT NULL,
    [sla_breached] bit NOT NULL,
    [sla_breached_at] datetime2 NULL,
    [age_bucket] nvarchar(20) NOT NULL,
    [title] nvarchar(500) NOT NULL,
    [description] nvarchar(4000) NULL,
    [evidence_bundle_json] nvarchar(max) NULL,
    [expected_amount] decimal(20,4) NULL,
    [actual_amount] decimal(20,4) NULL,
    [amount_variance] decimal(20,4) NULL,
    [currency] nvarchar(3) NULL,
    [nostro_account_ref] nvarchar(100) NULL,
    [gl_account_ref] nvarchar(100) NULL,
    [subledger_account_ref] nvarchar(100) NULL,
    [external_event_ids_json] nvarchar(max) NULL,
    [resolution_notes] nvarchar(4000) NULL,
    [resolution_type] nvarchar(50) NULL,
    [resolution_reference] nvarchar(100) NULL,
    [resolved_at] datetime2 NULL,
    [resolved_by] nvarchar(100) NULL,
    [escalation_count] int NOT NULL,
    [last_escalated_at] datetime2 NULL,
    [escalation_history_json] nvarchar(max) NULL,
    [audit_trail_json] nvarchar(max) NULL,
    [correlation_id] uniqueidentifier NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_reconciliation_break] PRIMARY KEY ([id]),
    CONSTRAINT [FK_reconciliation_break_canonical_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [railsync].[canonical_payment] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.cis_biometrics', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[cis_biometrics] (
    [id] uniqueidentifier NOT NULL,
    [registration_number] nvarchar(50) NOT NULL,
    [passport_number] nvarchar(50) NOT NULL,
    [social_security_number] nvarchar(50) NOT NULL,
    [biometric_type] nvarchar(100) NOT NULL,
    [biometric_data] varbinary(max) NOT NULL,
    [biometric_hash] nvarchar(500) NOT NULL,
    [capture_method] nvarchar(100) NOT NULL,
    [capture_date] datetime2 NOT NULL,
    [captured_by] nvarchar(200) NOT NULL,
    [verified] bit NOT NULL,
    [verification_date] datetime2 NULL,
    [verified_by] nvarchar(200) NOT NULL,
    [verification_score] decimal(18,2) NULL,
    [verification_status] nvarchar(50) NOT NULL,
    [expiry_date] datetime2 NULL,
    [active] bit NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_cis_biometrics] PRIMARY KEY ([id]),
    CONSTRAINT [FK_cis_biometrics_cis_records_registration_number] FOREIGN KEY ([registration_number]) REFERENCES [fabric].[cis_records] ([registration_number]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.cis_documents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[cis_documents] (
    [id] uniqueidentifier NOT NULL,
    [registration_number] nvarchar(50) NOT NULL,
    [document_type] nvarchar(100) NOT NULL,
    [document_path] nvarchar(500) NOT NULL,
    [document_name] nvarchar(200) NOT NULL,
    [document_category] nvarchar(100) NOT NULL,
    [upload_date] datetime2 NOT NULL,
    [uploaded_by] nvarchar(200) NOT NULL,
    [verified] bit NOT NULL,
    [verification_date] datetime2 NULL,
    [verified_by] nvarchar(200) NOT NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_cis_documents] PRIMARY KEY ([id]),
    CONSTRAINT [FK_cis_documents_cis_records_registration_number] FOREIGN KEY ([registration_number]) REFERENCES [fabric].[cis_records] ([registration_number]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.cis_officers', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[cis_officers] (
    [id] uniqueidentifier NOT NULL,
    [registration_number] nvarchar(50) NOT NULL,
    [first_name] nvarchar(100) NOT NULL,
    [middle_name] nvarchar(100) NOT NULL,
    [last_name] nvarchar(100) NOT NULL,
    [title] nvarchar(200) NOT NULL,
    [officer_type] nvarchar(50) NOT NULL,
    [gender] nvarchar(20) NOT NULL,
    [date_of_birth] datetime2 NULL,
    [social_security_number] nvarchar(50) NOT NULL,
    [country_of_citizenship] nvarchar(100) NOT NULL,
    [languages] nvarchar(200) NOT NULL,
    [passport_number] nvarchar(50) NOT NULL,
    [passport_date_of_issue] datetime2 NULL,
    [passport_date_of_expiry] datetime2 NULL,
    [passport_issuing_authority] nvarchar(100) NOT NULL,
    [home_address] nvarchar(500) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_cis_officers] PRIMARY KEY ([id]),
    CONSTRAINT [FK_cis_officers_cis_records_registration_number] FOREIGN KEY ([registration_number]) REFERENCES [fabric].[cis_records] ([registration_number]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.entity_compliance_mappings', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_compliance_mappings] (
    [MappingId] nvarchar(64) NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [Framework] nvarchar(64) NOT NULL,
    [ControlId] nvarchar(128) NOT NULL,
    [ControlDescription] nvarchar(256) NOT NULL,
    [ComplianceStatus] nvarchar(32) NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [GapAnalysis] nvarchar(max) NOT NULL,
    [LastAssessedAt] datetime2 NULL,
    [NextReviewAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_entity_compliance_mappings] PRIMARY KEY ([MappingId]),
    CONSTRAINT [FK_entity_compliance_mappings_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.entity_config_versions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_config_versions] (
    [Id] bigint NOT NULL IDENTITY,
    [EntityId] nvarchar(64) NOT NULL,
    [Version] int NOT NULL,
    [ConfigType] nvarchar(64) NOT NULL,
    [ConfigData] nvarchar(max) NOT NULL,
    [ChangedBy] nvarchar(256) NOT NULL,
    [ChangeReason] nvarchar(1024) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_entity_config_versions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_entity_config_versions_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.entity_governance_policies', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_governance_policies] (
    [PolicyId] nvarchar(64) NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [PolicyType] nvarchar(128) NOT NULL,
    [PolicyName] nvarchar(256) NOT NULL,
    [PolicyRules] nvarchar(max) NOT NULL,
    [EnforcementLevel] nvarchar(32) NOT NULL,
    [IsActive] bit NOT NULL,
    [Version] int NOT NULL,
    [CreatedBy] nvarchar(256) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_entity_governance_policies] PRIMARY KEY ([PolicyId]),
    CONSTRAINT [FK_entity_governance_policies_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.entity_integrations', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_integrations] (
    [IntegrationId] nvarchar(64) NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [IntegrationType] nvarchar(64) NOT NULL,
    [Protocol] nvarchar(64) NOT NULL,
    [Endpoint] nvarchar(256) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [SchemaMapping] nvarchar(max) NOT NULL,
    [TransformationRules] nvarchar(max) NOT NULL,
    [ReconciliationConfig] nvarchar(max) NOT NULL,
    [ReplayConfig] nvarchar(max) NOT NULL,
    [IdempotencyConfig] nvarchar(max) NOT NULL,
    [HealthStatus] nvarchar(max) NOT NULL,
    [Metrics] nvarchar(max) NOT NULL,
    [ConfigVersion] int NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [LastSyncAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_entity_integrations] PRIMARY KEY ([IntegrationId]),
    CONSTRAINT [FK_entity_integrations_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.entity_risk_assessments', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_risk_assessments] (
    [AssessmentId] nvarchar(64) NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [OverallRiskScore] decimal(5,2) NOT NULL,
    [BehaviorScore] decimal(5,2) NOT NULL,
    [UptimeScore] decimal(5,2) NOT NULL,
    [ComplianceScore] decimal(5,2) NOT NULL,
    [AnomalyScore] decimal(5,2) NOT NULL,
    [IncidentScore] decimal(5,2) NOT NULL,
    [RiskFactors] nvarchar(max) NOT NULL,
    [Mitigations] nvarchar(max) NOT NULL,
    [RiskLevel] nvarchar(32) NOT NULL,
    [AssessedAt] datetime2 NOT NULL,
    [NextAssessmentAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_entity_risk_assessments] PRIMARY KEY ([AssessmentId]),
    CONSTRAINT [FK_entity_risk_assessments_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.entity_application_audit_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_application_audit_events] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(128) NOT NULL,
    [Actor] nvarchar(256) NOT NULL,
    [EventData] nvarchar(max) NOT NULL,
    [IpAddress] nvarchar(64) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    CONSTRAINT [PK_entity_application_audit_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_entity_application_audit_events_entity_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[entity_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.entity_application_documents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_application_documents] (
    [DocumentId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [FileName] nvarchar(256) NOT NULL,
    [ContentType] nvarchar(128) NOT NULL,
    [FileSizeBytes] bigint NOT NULL,
    [FileHash] nvarchar(128) NOT NULL,
    [BlobStoragePath] nvarchar(512) NOT NULL,
    [ScanStatus] nvarchar(32) NOT NULL,
    [ScanResult] nvarchar(512) NOT NULL,
    [DocumentType] nvarchar(64) NOT NULL,
    [IsEncrypted] bit NOT NULL,
    [SignedUrl] nvarchar(512) NOT NULL,
    [SignedUrlExpiresAt] datetime2 NULL,
    [UploadedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    [RetentionExpiresAt] datetime2 NULL,
    CONSTRAINT [PK_entity_application_documents] PRIMARY KEY ([DocumentId]),
    CONSTRAINT [FK_entity_application_documents_entity_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[entity_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.entity_application_state_transitions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_application_state_transitions] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [FromStatus] nvarchar(32) NOT NULL,
    [ToStatus] nvarchar(32) NOT NULL,
    [TriggeredBy] nvarchar(256) NOT NULL,
    [Reason] nvarchar(1024) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [TransitionedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_entity_application_state_transitions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_entity_application_state_transitions_entity_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[entity_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.entity_verification_results', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[entity_verification_results] (
    [VerificationId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [CheckType] nvarchar(64) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [Details] nvarchar(max) NOT NULL,
    [ConfidenceScore] decimal(5,2) NOT NULL,
    [Source] nvarchar(256) NOT NULL,
    [ExecutedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_entity_verification_results] PRIMARY KEY ([VerificationId]),
    CONSTRAINT [FK_entity_verification_results_entity_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[entity_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'railsync.artifact_link', N'U') IS NULL
BEGIN
CREATE TABLE [railsync].[artifact_link] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] uniqueidentifier NOT NULL,
    [external_event_id] uniqueidentifier NOT NULL,
    [match_strength] nvarchar(20) NOT NULL,
    [match_reason] nvarchar(2000) NOT NULL,
    [confidence_score] decimal(5,4) NOT NULL,
    [matching_tier] int NOT NULL,
    [matched_fields_json] nvarchar(max) NULL,
    [matched_values_json] nvarchar(max) NULL,
    [is_manual] bit NOT NULL,
    [manual_linked_by] nvarchar(100) NULL,
    [manual_link_reason] nvarchar(1000) NULL,
    [verified] bit NOT NULL,
    [verified_at] datetime2 NULL,
    [verified_by] nvarchar(100) NULL,
    [disputed] bit NOT NULL,
    [dispute_reason] nvarchar(1000) NULL,
    [amount_variance] decimal(20,4) NULL,
    [variance_explanation] nvarchar(500) NULL,
    [variance_within_tolerance] bit NULL,
    [correlation_id] uniqueidentifier NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_artifact_link] PRIMARY KEY ([id]),
    CONSTRAINT [FK_artifact_link_canonical_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [railsync].[canonical_payment] ([id]) ON DELETE NO ACTION,
    CONSTRAINT [FK_artifact_link_external_event_external_event_id] FOREIGN KEY ([external_event_id]) REFERENCES [railsync].[external_event] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'invariants.invariant_violations', N'U') IS NULL
BEGIN
CREATE TABLE [invariants].[invariant_violations] (
    [id] uniqueidentifier NOT NULL,
    [invariant_id] uniqueidentifier NOT NULL,
    [invariant_code] nvarchar(50) NOT NULL,
    [violated_at] datetime2 NOT NULL,
    [severity] nvarchar(20) NOT NULL,
    [context] nvarchar(100) NOT NULL,
    [actor_id] nvarchar(100) NULL,
    [kore_id] uniqueidentifier NULL,
    [vault_id] nvarchar(34) NULL,
    [transaction_id] nvarchar(100) NULL,
    [message] nvarchar(2000) NOT NULL,
    [stack_trace] nvarchar(max) NULL,
    [request_payload_json] nvarchar(max) NULL,
    [action_taken] nvarchar(30) NOT NULL,
    [is_resolved] bit NOT NULL,
    [resolved_at] datetime2 NULL,
    [resolved_by] nvarchar(100) NULL,
    [resolution_notes] nvarchar(2000) NULL,
    [correlation_id] uniqueidentifier NULL,
    [evidence_hash] nvarchar(128) NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_invariant_violations] PRIMARY KEY ([id]),
    CONSTRAINT [FK_invariant_violations_foundational_invariants_invariant_id] FOREIGN KEY ([invariant_id]) REFERENCES [invariants].[foundational_invariants] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'treasury.shadow_ledger_mapping', N'U') IS NULL
BEGIN
CREATE TABLE [treasury].[shadow_ledger_mapping] (
    [id] uniqueidentifier NOT NULL,
    [ledger_truth_event_id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [bank_swift] nvarchar(11) NOT NULL,
    [bank_name] nvarchar(255) NULL,
    [shadow_ledger_type] nvarchar(30) NOT NULL,
    [shadow_account_id] nvarchar(100) NULL,
    [shadow_account_name] nvarchar(255) NULL,
    [original_beneficiary_account] nvarchar(50) NULL,
    [impairment_type] nvarchar(50) NOT NULL,
    [impairment_reason] nvarchar(500) NULL,
    [impairment_code] nvarchar(50) NULL,
    [amount] decimal(38,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [detected_at] datetime2 NOT NULL,
    [liability_clock_start] datetime2 NOT NULL,
    [impairment_duration_minutes] int NOT NULL,
    [resolution_deadline] datetime2 NULL,
    [resolution_status] nvarchar(30) NOT NULL,
    [resolved_at] datetime2 NULL,
    [resolution_reference] nvarchar(100) NULL,
    [resolution_method] nvarchar(50) NULL,
    [escalation_level] int NOT NULL,
    [escalation_tier] nvarchar(30) NOT NULL,
    [last_escalation_at] datetime2 NULL,
    [evidence_pack_reference] nvarchar(100) NULL,
    [forensic_pack_generated] bit NOT NULL,
    [forensic_pack_reference] nvarchar(100) NULL,
    [bank_contact_attempted] bit NOT NULL,
    [bank_contact_at] datetime2 NULL,
    [bank_response_received] bit NOT NULL,
    [bank_response_at] datetime2 NULL,
    [bank_response_summary] nvarchar(1000) NULL,
    [detection_method] nvarchar(50) NULL,
    [detection_confidence] int NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_shadow_ledger_mapping] PRIMARY KEY ([id]),
    CONSTRAINT [FK_shadow_ledger_mapping_ledger_truth_event_ledger_truth_event_id] FOREIGN KEY ([ledger_truth_event_id]) REFERENCES [treasury].[ledger_truth_event] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'treasury.treasury_override_posting', N'U') IS NULL
BEGIN
CREATE TABLE [treasury].[treasury_override_posting] (
    [id] uniqueidentifier NOT NULL,
    [ledger_truth_event_id] uniqueidentifier NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [uetr] uniqueidentifier NULL,
    [vault_id] nvarchar(100) NOT NULL,
    [target_vault_id] nvarchar(100) NULL,
    [bank_swift] nvarchar(11) NOT NULL,
    [bank_name] nvarchar(255) NULL,
    [assertion_type] nvarchar(50) NOT NULL,
    [assertion_status] nvarchar(30) NOT NULL,
    [amount] decimal(38,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [value_date] datetime2 NULL,
    [beneficiary_account] nvarchar(50) NULL,
    [beneficiary_name] nvarchar(255) NULL,
    [beneficiary_bank_swift] nvarchar(11) NULL,
    [initiated_at] datetime2 NOT NULL,
    [asserted_at] datetime2 NULL,
    [released_at] datetime2 NULL,
    [reconciled_at] datetime2 NULL,
    [assertion_reference] nvarchar(100) NULL,
    [internal_mt910_reference] nvarchar(100) NULL,
    [internal_camt_reference] nvarchar(100) NULL,
    [lick_signature] nvarchar(512) NULL,
    [lick_timestamp] datetime2 NULL,
    [lick_variant] nvarchar(50) NULL,
    [lick_signer_id] nvarchar(100) NULL,
    [spend_before_post] bit NOT NULL,
    [lawyer_trust_routing] bit NOT NULL,
    [vault_liquidity_shift] bit NOT NULL,
    [policy_gate] nvarchar(100) NULL,
    [policy_approval_reference] nvarchar(100) NULL,
    [authorized_signers] nvarchar(max) NULL,
    [multisig_threshold] int NOT NULL,
    [multisig_collected] int NOT NULL,
    [bank_posting_status] nvarchar(30) NOT NULL,
    [bank_posting_at] datetime2 NULL,
    [bank_posting_reference] nvarchar(100) NULL,
    [reconciliation_status] nvarchar(30) NOT NULL,
    [reconciliation_mismatch_amount] decimal(38,4) NULL,
    [reconciliation_notes] nvarchar(1000) NULL,
    [evidence_pack_reference] nvarchar(100) NULL,
    [audit_trail_hash] nvarchar(64) NULL,
    [blockchain_anchor_hash] nvarchar(100) NULL,
    [blockchain_anchor_at] datetime2 NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_treasury_override_posting] PRIMARY KEY ([id]),
    CONSTRAINT [FK_treasury_override_posting_ledger_truth_event_ledger_truth_event_id] FOREIGN KEY ([ledger_truth_event_id]) REFERENCES [treasury].[ledger_truth_event] ([id])
);
END
GO

IF OBJECT_ID(N'fabric.partner_application_audit_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_application_audit_events] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(128) NOT NULL,
    [Actor] nvarchar(256) NOT NULL,
    [EventData] nvarchar(max) NOT NULL,
    [IpAddress] nvarchar(64) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [OccurredAt] datetime2 NOT NULL,
    CONSTRAINT [PK_partner_application_audit_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_partner_application_audit_events_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_application_documents', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_application_documents] (
    [DocumentId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [FileName] nvarchar(256) NOT NULL,
    [ContentType] nvarchar(128) NOT NULL,
    [FileSizeBytes] bigint NOT NULL,
    [FileHash] nvarchar(128) NOT NULL,
    [BlobStoragePath] nvarchar(512) NOT NULL,
    [ScanStatus] nvarchar(32) NOT NULL,
    [ScanResult] nvarchar(512) NOT NULL,
    [DocumentType] nvarchar(64) NOT NULL,
    [IsEncrypted] bit NOT NULL,
    [SignedUrl] nvarchar(512) NOT NULL,
    [SignedUrlExpiresAt] datetime2 NULL,
    [UploadedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    [RetentionExpiresAt] datetime2 NULL,
    CONSTRAINT [PK_partner_application_documents] PRIMARY KEY ([DocumentId]),
    CONSTRAINT [FK_partner_application_documents_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_application_state_transitions', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_application_state_transitions] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [FromStatus] nvarchar(32) NOT NULL,
    [ToStatus] nvarchar(32) NOT NULL,
    [TriggeredBy] nvarchar(256) NOT NULL,
    [Reason] nvarchar(1024) NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    [TransitionedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_partner_application_state_transitions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_partner_application_state_transitions_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_cross_integration_events', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_cross_integration_events] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [TargetService] nvarchar(128) NOT NULL,
    [Operation] nvarchar(64) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [RequestPayload] nvarchar(max) NOT NULL,
    [ResponsePayload] nvarchar(max) NOT NULL,
    [ErrorMessage] nvarchar(512) NOT NULL,
    [Platform] nvarchar(64) NOT NULL,
    [RetryCount] int NOT NULL,
    [InitiatedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    CONSTRAINT [PK_partner_cross_integration_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_partner_cross_integration_events_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_lick_signatures', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_lick_signatures] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [LickVariant] nvarchar(128) NOT NULL,
    [Signature] nvarchar(512) NOT NULL,
    [SignedData] nvarchar(256) NOT NULL,
    [AuthorizedBy] nvarchar(256) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [OperationId] nvarchar(128) NOT NULL,
    [KeyDomain] nvarchar(64) NOT NULL,
    [Platform] nvarchar(64) NOT NULL,
    [GeneratedAt] datetime2 NOT NULL,
    [ValidatedAt] datetime2 NULL,
    [ExpiredAt] datetime2 NULL,
    [RevokedAt] datetime2 NULL,
    CONSTRAINT [PK_partner_lick_signatures] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_partner_lick_signatures_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_orchestration_steps', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_orchestration_steps] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [WorkflowId] nvarchar(128) NOT NULL,
    [StepName] nvarchar(64) NOT NULL,
    [StepOrder] int NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [ExecutedBy] nvarchar(256) NOT NULL,
    [StepData] nvarchar(max) NOT NULL,
    [ErrorMessage] nvarchar(512) NOT NULL,
    [Platform] nvarchar(64) NOT NULL,
    [StartedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_partner_orchestration_steps] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_partner_orchestration_steps_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_uv_checks', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_uv_checks] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [UvVariant] nvarchar(64) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [Details] nvarchar(1024) NOT NULL,
    [RiskContribution] decimal(5,2) NOT NULL,
    [DataSource] nvarchar(256) NOT NULL,
    [CheckedBy] nvarchar(128) NOT NULL,
    [Platform] nvarchar(64) NOT NULL,
    [CheckedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    CONSTRAINT [PK_partner_uv_checks] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_partner_uv_checks_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_validation_gates', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_validation_gates] (
    [Id] bigint NOT NULL IDENTITY,
    [ApplicationId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [GateName] nvarchar(64) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [CheckResults] nvarchar(max) NOT NULL,
    [TotalChecks] int NOT NULL,
    [PassedChecks] int NOT NULL,
    [FailedChecks] int NOT NULL,
    [ExecutedBy] nvarchar(256) NOT NULL,
    [Platform] nvarchar(64) NOT NULL,
    [ExecutedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_partner_validation_gates] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_partner_validation_gates_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_verification_results', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_verification_results] (
    [VerificationId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [CheckType] nvarchar(64) NOT NULL,
    [Result] nvarchar(32) NOT NULL,
    [Details] nvarchar(max) NOT NULL,
    [ConfidenceScore] decimal(5,2) NOT NULL,
    [Source] nvarchar(256) NOT NULL,
    [ExecutedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_partner_verification_results] PRIMARY KEY ([VerificationId]),
    CONSTRAINT [FK_partner_verification_results_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_compliance_mappings', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_compliance_mappings] (
    [MappingId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [Framework] nvarchar(64) NOT NULL,
    [ControlId] nvarchar(128) NOT NULL,
    [ControlDescription] nvarchar(256) NOT NULL,
    [ComplianceStatus] nvarchar(32) NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [GapAnalysis] nvarchar(max) NOT NULL,
    [LastAssessedAt] datetime2 NULL,
    [NextReviewAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_partner_compliance_mappings] PRIMARY KEY ([MappingId]),
    CONSTRAINT [FK_partner_compliance_mappings_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_credentials', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_credentials] (
    [CredentialId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [CredentialType] nvarchar(64) NOT NULL,
    [Platform] nvarchar(32) NOT NULL,
    [PlatformScopes] nvarchar(max) NOT NULL,
    [PlatformSigningKeys] nvarchar(max) NOT NULL,
    [CredentialValue] nvarchar(max) NOT NULL,
    [Metadata] nvarchar(max) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [IssuedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    [RevokedAt] datetime2 NULL,
    [LastUsedAt] datetime2 NULL,
    [LastRotatedAt] datetime2 NULL,
    [UsageCount] int NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_partner_credentials] PRIMARY KEY ([CredentialId]),
    CONSTRAINT [FK_partner_credentials_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_integrations', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_integrations] (
    [IntegrationId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [Platform] nvarchar(32) NOT NULL,
    [IntegrationType] nvarchar(64) NOT NULL,
    [Protocol] nvarchar(64) NOT NULL,
    [Endpoint] nvarchar(256) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [SchemaMapping] nvarchar(max) NOT NULL,
    [TransformationRules] nvarchar(max) NOT NULL,
    [ValidationRules] nvarchar(max) NOT NULL,
    [NormalizationConfig] nvarchar(max) NOT NULL,
    [SyncConfig] nvarchar(max) NOT NULL,
    [HealthStatus] nvarchar(max) NOT NULL,
    [Metrics] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [LastSyncAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_partner_integrations] PRIMARY KEY ([IntegrationId]),
    CONSTRAINT [FK_partner_integrations_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_maturity_scores', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_maturity_scores] (
    [ScoreId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [OverallScore] decimal(5,2) NOT NULL,
    [SecurityPostureScore] decimal(5,2) NOT NULL,
    [UptimeScore] decimal(5,2) NOT NULL,
    [LatencyScore] decimal(5,2) NOT NULL,
    [SchemaComplianceScore] decimal(5,2) NOT NULL,
    [ReliabilityScore] decimal(5,2) NOT NULL,
    [AutomationScore] decimal(5,2) NOT NULL,
    [ScoreBreakdown] nvarchar(max) NOT NULL,
    [UpgradeRoadmap] nvarchar(max) NOT NULL,
    [Recommendations] nvarchar(max) NOT NULL,
    [ScoredAt] datetime2 NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_partner_maturity_scores] PRIMARY KEY ([ScoreId]),
    CONSTRAINT [FK_partner_maturity_scores_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.partner_risk_assessments', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[partner_risk_assessments] (
    [AssessmentId] nvarchar(64) NOT NULL,
    [PartnerId] nvarchar(64) NOT NULL,
    [OverallRiskScore] decimal(5,2) NOT NULL,
    [RiskScoreKoreNet] decimal(5,2) NOT NULL,
    [RiskScoreKoreNation] decimal(5,2) NOT NULL,
    [Platform] nvarchar(32) NOT NULL,
    [BehaviorScore] decimal(5,2) NOT NULL,
    [UptimeScore] decimal(5,2) NOT NULL,
    [AnomalyScore] decimal(5,2) NOT NULL,
    [SchemaViolationScore] decimal(5,2) NOT NULL,
    [IncidentScore] decimal(5,2) NOT NULL,
    [RiskFactors] nvarchar(max) NOT NULL,
    [Mitigations] nvarchar(max) NOT NULL,
    [RiskLevel] nvarchar(32) NOT NULL,
    [AssessedAt] datetime2 NOT NULL,
    [NextAssessmentAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_partner_risk_assessments] PRIMARY KEY ([AssessmentId]),
    CONSTRAINT [FK_partner_risk_assessments_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'settlement.payment_state_transition', N'U') IS NULL
BEGIN
CREATE TABLE [settlement].[payment_state_transition] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] uniqueidentifier NOT NULL,
    [from_state] nvarchar(50) NOT NULL,
    [to_state] nvarchar(50) NOT NULL,
    [trigger] nvarchar(100) NOT NULL,
    [actor] nvarchar(255) NOT NULL,
    [at] datetime2 NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [evidence_refs] nvarchar(max) NULL,
    [reason] nvarchar(500) NULL,
    [actor_ip] nvarchar(45) NULL,
    [actor_user_agent] nvarchar(500) NULL,
    [lick_signature_id] uniqueidentifier NULL,
    [metadata_json] nvarchar(max) NULL,
    CONSTRAINT [PK_payment_state_transition] PRIMARY KEY ([id]),
    CONSTRAINT [FK_payment_state_transition_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'settlement.post_settlement_trigger', N'U') IS NULL
BEGIN
CREATE TABLE [settlement].[post_settlement_trigger] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] uniqueidentifier NULL,
    [trigger_type] nvarchar(50) NOT NULL,
    [status] nvarchar(20) NOT NULL,
    [armed_at] datetime2 NOT NULL,
    [fired_at] datetime2 NULL,
    [resolved_at] datetime2 NULL,
    [severity] nvarchar(20) NOT NULL,
    [payload] nvarchar(max) NULL,
    [lick_verified] bit NOT NULL,
    [lick_signature_id] uniqueidentifier NULL,
    [sla_deadline] datetime2 NULL,
    [sla_breached] bit NOT NULL,
    [escalation_level] int NULL,
    [resolution_notes] nvarchar(1000) NULL,
    [resolved_by] nvarchar(100) NULL,
    [correlation_id] uniqueidentifier NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    CONSTRAINT [PK_post_settlement_trigger] PRIMARY KEY ([id]),
    CONSTRAINT [FK_post_settlement_trigger_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'settlement.settlement_confirmation', N'U') IS NULL
BEGIN
CREATE TABLE [settlement].[settlement_confirmation] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] uniqueidentifier NOT NULL,
    [clearing_system] nvarchar(20) NOT NULL,
    [clearing_ref] nvarchar(100) NULL,
    [confirmed_at] datetime2 NOT NULL,
    [status] nvarchar(30) NOT NULL,
    [raw_payload_hash] nvarchar(64) NULL,
    [source] nvarchar(30) NOT NULL,
    [value_date] datetime2 NULL,
    [settlement_amount] decimal(20,2) NULL,
    [settlement_currency] nvarchar(3) NULL,
    [exchange_rate] decimal(18,8) NULL,
    [fees] decimal(18,2) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_confirmation] PRIMARY KEY ([id]),
    CONSTRAINT [FK_settlement_confirmation_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'teams.teams_audit_log', N'U') IS NULL
BEGIN
CREATE TABLE [teams].[teams_audit_log] (
    [id] uniqueidentifier NOT NULL,
    [case_id] uniqueidentifier NULL,
    [actor_aad_id] nvarchar(128) NULL,
    [actor_display_name] nvarchar(256) NULL,
    [actor_role] nvarchar(64) NULL,
    [action] nvarchar(128) NOT NULL,
    [action_category] nvarchar(64) NULL,
    [payload_json] nvarchar(max) NULL,
    [response_json] nvarchar(max) NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [success] bit NOT NULL,
    [error] nvarchar(max) NULL,
    [error_code] nvarchar(64) NULL,
    [duration_ms] int NULL,
    [source_ip] nvarchar(64) NULL,
    [user_agent] nvarchar(512) NULL,
    [teams_channel_id] nvarchar(128) NULL,
    [teams_message_id] nvarchar(128) NULL,
    [timestamp] datetime2 NOT NULL,
    CONSTRAINT [PK_teams_audit_log] PRIMARY KEY ([id]),
    CONSTRAINT [FK_teams_audit_log_teams_case_case_id] FOREIGN KEY ([case_id]) REFERENCES [teams].[teams_case] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'teams.teams_escalation_pack', N'U') IS NULL
BEGIN
CREATE TABLE [teams].[teams_escalation_pack] (
    [id] uniqueidentifier NOT NULL,
    [case_id] uniqueidentifier NOT NULL,
    [kore_id] uniqueidentifier NULL,
    [uetr] uniqueidentifier NULL,
    [trn] nvarchar(64) NULL,
    [bank] nvarchar(64) NOT NULL,
    [storage_uri] nvarchar(2048) NOT NULL,
    [hash_sha256] nvarchar(128) NOT NULL,
    [file_size_bytes] bigint NOT NULL,
    [content_type] nvarchar(64) NOT NULL,
    [file_name] nvarchar(256) NULL,
    [components_json] nvarchar(max) NULL,
    [generated_by_aad_id] nvarchar(128) NULL,
    [generated_by_display_name] nvarchar(256) NULL,
    [correlation_id] uniqueidentifier NULL,
    [download_count] int NOT NULL,
    [last_downloaded_at] datetime2 NULL,
    [expires_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_teams_escalation_pack] PRIMARY KEY ([id]),
    CONSTRAINT [FK_teams_escalation_pack_teams_case_case_id] FOREIGN KEY ([case_id]) REFERENCES [teams].[teams_case] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'dashboard.escalation_event', N'U') IS NULL
BEGIN
CREATE TABLE [dashboard].[escalation_event] (
    [id] uniqueidentifier NOT NULL,
    [event_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [timestamp] datetime2 NOT NULL,
    [tier] int NOT NULL,
    [action] nvarchar(500) NOT NULL,
    [outcome] nvarchar(500) NOT NULL,
    [artifact_uri] nvarchar(500) NULL,
    [hash] nvarchar(128) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    CONSTRAINT [PK_escalation_event] PRIMARY KEY ([id]),
    CONSTRAINT [FK_escalation_event_transaction_case_kore_id] FOREIGN KEY ([kore_id]) REFERENCES [dashboard].[transaction_case] ([kore_id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'treasury_crypto.treasury_crypto_approval_records', N'U') IS NULL
BEGIN
CREATE TABLE [treasury_crypto].[treasury_crypto_approval_records] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryCryptoPaymentIntentId] uniqueidentifier NOT NULL,
    [ApproverKoreId] nvarchar(100) NOT NULL,
    [ApproverName] nvarchar(200) NOT NULL,
    [ApprovalType] nvarchar(50) NOT NULL,
    [Signature] nvarchar(512) NOT NULL,
    [LickVariant] nvarchar(50) NOT NULL,
    [SignatureTimestamp] bigint NOT NULL,
    [ApprovedAt] datetime2 NOT NULL,
    [Comments] nvarchar(500) NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_treasury_crypto_approval_records] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_treasury_crypto_approval_records_treasury_crypto_payment_intents_TreasuryCryptoPaymentIntentId] FOREIGN KEY ([TreasuryCryptoPaymentIntentId]) REFERENCES [treasury_crypto].[treasury_crypto_payment_intents] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'treasury_crypto.treasury_crypto_fedwire_details', N'U') IS NULL
BEGIN
CREATE TABLE [treasury_crypto].[treasury_crypto_fedwire_details] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryCryptoPaymentIntentId] uniqueidentifier NOT NULL,
    [FedwireId] nvarchar(50) NOT NULL,
    [IMAD] nvarchar(50) NOT NULL,
    [OMAD] nvarchar(50) NULL,
    [Sender] nvarchar(200) NOT NULL,
    [SenderBic] nvarchar(20) NOT NULL,
    [SenderRoutingNumber] nvarchar(20) NOT NULL,
    [Amount] decimal(38,2) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [AckAt] datetime2 NULL,
    [SettledAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(500) NULL,
    [RawFedwireMessage] nvarchar(max) NULL,
    [RawAckMessage] nvarchar(max) NULL,
    CONSTRAINT [PK_treasury_crypto_fedwire_details] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_treasury_crypto_fedwire_details_treasury_crypto_payment_intents_TreasuryCryptoPaymentIntentId] FOREIGN KEY ([TreasuryCryptoPaymentIntentId]) REFERENCES [treasury_crypto].[treasury_crypto_payment_intents] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'treasury_crypto.treasury_crypto_liquidity_credits', N'U') IS NULL
BEGIN
CREATE TABLE [treasury_crypto].[treasury_crypto_liquidity_credits] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryCryptoPaymentIntentId] uniqueidentifier NOT NULL,
    [CreditId] nvarchar(50) NOT NULL,
    [AmountUsd] decimal(38,2) NOT NULL,
    [LiquidityPoolId] nvarchar(100) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [CreditedAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(500) NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_treasury_crypto_liquidity_credits] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_treasury_crypto_liquidity_credits_treasury_crypto_payment_intents_TreasuryCryptoPaymentIntentId] FOREIGN KEY ([TreasuryCryptoPaymentIntentId]) REFERENCES [treasury_crypto].[treasury_crypto_payment_intents] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'treasury_crypto.treasury_crypto_state_transitions', N'U') IS NULL
BEGIN
CREATE TABLE [treasury_crypto].[treasury_crypto_state_transitions] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryCryptoPaymentIntentId] uniqueidentifier NOT NULL,
    [FromState] nvarchar(50) NOT NULL,
    [ToState] nvarchar(50) NOT NULL,
    [Trigger] nvarchar(100) NOT NULL,
    [TransitionedAt] datetime2 NOT NULL,
    [TransitionedBy] nvarchar(100) NULL,
    [Reason] nvarchar(500) NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_treasury_crypto_state_transitions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_treasury_crypto_state_transitions_treasury_crypto_payment_intents_TreasuryCryptoPaymentIntentId] FOREIGN KEY ([TreasuryCryptoPaymentIntentId]) REFERENCES [treasury_crypto].[treasury_crypto_payment_intents] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryApprovalRecords', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryApprovalRecords] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryPaymentIntentId] uniqueidentifier NOT NULL,
    [ApproverKoreId] nvarchar(100) NOT NULL,
    [Signature] nvarchar(512) NOT NULL,
    [SignatureType] nvarchar(50) NOT NULL,
    [ApprovedAt] datetime2 NOT NULL,
    [ApprovalComment] nvarchar(500) NULL,
    [IpAddress] nvarchar(50) NULL,
    [UserAgent] nvarchar(200) NULL,
    [PayloadHash] nvarchar(128) NOT NULL,
    CONSTRAINT [PK_TreasuryApprovalRecords] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_TreasuryApprovalRecords_TreasuryPaymentIntents_TreasuryPaymentIntentId] FOREIGN KEY ([TreasuryPaymentIntentId]) REFERENCES [fabric].[TreasuryPaymentIntents] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryFedwireDetails', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryFedwireDetails] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryPaymentIntentId] uniqueidentifier NOT NULL,
    [IMAD] nvarchar(50) NOT NULL,
    [OMAD] nvarchar(50) NULL,
    [Sender] nvarchar(200) NOT NULL,
    [SenderABA] nvarchar(11) NOT NULL,
    [Receiver] nvarchar(200) NULL,
    [ReceiverABA] nvarchar(11) NULL,
    [Status] nvarchar(50) NOT NULL,
    [Amount] decimal(38,2) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [FedReference] nvarchar(100) NULL,
    [AckAt] datetime2 NULL,
    [SettledAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [RawAckPayload] nvarchar(max) NULL,
    CONSTRAINT [PK_TreasuryFedwireDetails] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_TreasuryFedwireDetails_TreasuryPaymentIntents_TreasuryPaymentIntentId] FOREIGN KEY ([TreasuryPaymentIntentId]) REFERENCES [fabric].[TreasuryPaymentIntents] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryLiquidityCredits', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryLiquidityCredits] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryPaymentIntentId] uniqueidentifier NOT NULL,
    [AmountUsd] decimal(38,2) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [LiquidityPoolId] nvarchar(100) NOT NULL,
    [BalanceBefore] decimal(38,2) NULL,
    [BalanceAfter] decimal(38,2) NULL,
    [CreditedAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [LedgerEntryHash] nvarchar(128) NULL,
    [CreditReference] nvarchar(100) NULL,
    CONSTRAINT [PK_TreasuryLiquidityCredits] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_TreasuryLiquidityCredits_TreasuryPaymentIntents_TreasuryPaymentIntentId] FOREIGN KEY ([TreasuryPaymentIntentId]) REFERENCES [fabric].[TreasuryPaymentIntents] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'ops.escalation_record', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[escalation_record] (
    [id] uniqueidentifier NOT NULL,
    [escalation_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(100) NULL,
    [correlation_id] uniqueidentifier NULL,
    [txn_state_id] uniqueidentifier NULL,
    [case_id] uniqueidentifier NULL,
    [escalation_type] nvarchar(50) NOT NULL,
    [escalation_reason] nvarchar(2000) NOT NULL,
    [escalation_category] nvarchar(50) NOT NULL,
    [previous_level] int NOT NULL,
    [new_level] int NOT NULL,
    [escalated_at] datetime2 NOT NULL,
    [escalated_by_system] nvarchar(100) NULL,
    [escalated_by_component] nvarchar(100) NULL,
    [escalated_by_user] nvarchar(100) NULL,
    [escalated_by_rule_id] uniqueidentifier NULL,
    [escalated_by_rule_name] nvarchar(255) NULL,
    [trigger_event_id] uniqueidentifier NULL,
    [trigger_event_type] nvarchar(100) NULL,
    [previous_assignee_user_id] nvarchar(100) NULL,
    [previous_assignee_team] nvarchar(100) NULL,
    [new_assignee_user_id] nvarchar(100) NULL,
    [new_assignee_team] nvarchar(100) NULL,
    [previous_priority] nvarchar(20) NULL,
    [new_priority] nvarchar(20) NULL,
    [previous_sla_deadline] datetime2 NULL,
    [new_sla_deadline] datetime2 NULL,
    [sla_breached] bit NOT NULL,
    [sla_breach_type] nvarchar(50) NULL,
    [sla_breach_duration_ms] bigint NULL,
    [amount] decimal(18,4) NULL,
    [currency] nvarchar(3) NULL,
    [bank_code] nvarchar(20) NULL,
    [provider_id] nvarchar(100) NULL,
    [notifications_sent_json] nvarchar(max) NULL,
    [actions_taken_json] nvarchar(max) NULL,
    [resolved] bit NOT NULL,
    [resolved_at] datetime2 NULL,
    [resolved_by] nvarchar(100) NULL,
    [resolution_summary] nvarchar(2000) NULL,
    [escalation_duration_ms] bigint NULL,
    [context_snapshot_json] nvarchar(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    CONSTRAINT [PK_escalation_record] PRIMARY KEY ([id]),
    CONSTRAINT [FK_escalation_record_txn_state_txn_state_id] FOREIGN KEY ([txn_state_id]) REFERENCES [ops].[txn_state] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'ops.sentinel_rule_execution', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[sentinel_rule_execution] (
    [id] uniqueidentifier NOT NULL,
    [rule_id] uniqueidentifier NOT NULL,
    [rule_code] nvarchar(50) NOT NULL,
    [rule_name] nvarchar(255) NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [txn_state_id] uniqueidentifier NULL,
    [trigger_event_id] uniqueidentifier NOT NULL,
    [trigger_event_type] nvarchar(100) NOT NULL,
    [evaluated_at] datetime2 NOT NULL,
    [condition_met] bit NOT NULL,
    [condition_evaluation_json] nvarchar(max) NULL,
    [action_executed] bit NOT NULL,
    [action_type] nvarchar(50) NULL,
    [action_result] nvarchar(50) NULL,
    [action_output_json] nvarchar(max) NULL,
    [action_error] nvarchar(2000) NULL,
    [action_executed_at] datetime2 NULL,
    [action_duration_ms] bigint NULL,
    [suppressed] bit NOT NULL,
    [suppression_reason] nvarchar(500) NULL,
    [cooldown_active] bit NOT NULL,
    [cooldown_expires_at] datetime2 NULL,
    [dedupe_key] nvarchar(255) NULL,
    [dedupe_hit] bit NOT NULL,
    [created_case_id] uniqueidentifier NULL,
    [created_freeze_id] uniqueidentifier NULL,
    [created_approval_id] uniqueidentifier NULL,
    [created_evidence_pack_id] uniqueidentifier NULL,
    [notifications_sent_json] nvarchar(max) NULL,
    [logic_app_run_id] nvarchar(255) NULL,
    [execution_context_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_sentinel_rule_execution] PRIMARY KEY ([id]),
    CONSTRAINT [FK_sentinel_rule_execution_sentinel_rule_rule_id] FOREIGN KEY ([rule_id]) REFERENCES [ops].[sentinel_rule] ([id]) ON DELETE NO ACTION,
    CONSTRAINT [FK_sentinel_rule_execution_txn_state_txn_state_id] FOREIGN KEY ([txn_state_id]) REFERENCES [ops].[txn_state] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.UccFilings', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[UccFilings] (
    [Id] uniqueidentifier NOT NULL,
    [VaultId] nvarchar(450) NOT NULL,
    [FilingNumber] nvarchar(100) NOT NULL,
    [FilingDate] datetime2 NOT NULL,
    [Jurisdiction] nvarchar(200) NOT NULL,
    [StateCode] nvarchar(10) NOT NULL,
    [DebtorName] nvarchar(500) NOT NULL,
    [DebtorAddress] nvarchar(1000) NOT NULL,
    [SecuredPartyName] nvarchar(500) NOT NULL,
    [SecuredPartyAddress] nvarchar(1000) NOT NULL,
    [AssigneeName] nvarchar(500) NOT NULL,
    [CollateralDescription] nvarchar(max) NOT NULL,
    [CollateralValue] decimal(38,2) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [M1Value] decimal(38,2) NULL,
    [M0Value] decimal(38,2) NULL,
    [M00Value] decimal(38,2) NULL,
    [PdfDocumentHash] nvarchar(64) NOT NULL,
    [PdfDocumentPath] nvarchar(1000) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [ExpiryDate] datetime2 NULL,
    [VerificationUrl] nvarchar(1000) NOT NULL,
    [ContactName] nvarchar(200) NOT NULL,
    [ContactEmail] nvarchar(200) NOT NULL,
    [ContactPhone] nvarchar(50) NOT NULL,
    [Purpose] nvarchar(1000) NOT NULL,
    [FilingType] nvarchar(100) NOT NULL,
    [VerificationStatus] nvarchar(50) NOT NULL,
    [CisNameMatchScore] float NULL,
    [ComplianceNotes] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(200) NOT NULL,
    CONSTRAINT [PK_UccFilings] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_UccFilings_Vaults_VaultId] FOREIGN KEY ([VaultId]) REFERENCES [fabric].[Vaults] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'ops.approval_audit_hash', N'U') IS NULL
BEGIN
CREATE TABLE [ops].[approval_audit_hash] (
    [id] uniqueidentifier NOT NULL,
    [approval_request_id] uniqueidentifier NOT NULL,
    [approval_step_id] uniqueidentifier NULL,
    [sequence_number] int NOT NULL,
    [action_type] nvarchar(50) NOT NULL,
    [action_timestamp] datetime2 NOT NULL,
    [actor_user_id] nvarchar(100) NULL,
    [actor_user_name] nvarchar(255) NULL,
    [actor_role] nvarchar(100) NULL,
    [data_hash] nvarchar(128) NOT NULL,
    [previous_hash] nvarchar(128) NOT NULL,
    [chain_hash] nvarchar(128) NOT NULL,
    [data_snapshot_json] nvarchar(max) NULL,
    [signature] nvarchar(512) NULL,
    [signature_algorithm] nvarchar(50) NULL,
    [certificate_thumbprint] nvarchar(128) NULL,
    [blockchain_anchor_tx] nvarchar(128) NULL,
    [blockchain_anchor_at] datetime2 NULL,
    [verified] bit NOT NULL,
    [verified_at] datetime2 NULL,
    [verification_result] nvarchar(50) NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_approval_audit_hash] PRIMARY KEY ([id]),
    CONSTRAINT [FK_approval_audit_hash_approval_request_approval_request_id] FOREIGN KEY ([approval_request_id]) REFERENCES [ops].[approval_request] ([id]) ON DELETE NO ACTION,
    CONSTRAINT [FK_approval_audit_hash_approval_step_approval_step_id] FOREIGN KEY ([approval_step_id]) REFERENCES [ops].[approval_step] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'railsync.reversal', N'U') IS NULL
BEGIN
CREATE TABLE [railsync].[reversal] (
    [id] uniqueidentifier NOT NULL,
    [reversal_id] nvarchar(50) NOT NULL,
    [original_payment_id] uniqueidentifier NOT NULL,
    [original_kore_id] nvarchar(100) NOT NULL,
    [reversal_type] nvarchar(50) NOT NULL,
    [status] nvarchar(30) NOT NULL,
    [original_amount] decimal(20,4) NOT NULL,
    [recovered_amount] decimal(20,4) NULL,
    [currency] nvarchar(3) NOT NULL,
    [reason] nvarchar(500) NOT NULL,
    [reason_code] nvarchar(20) NULL,
    [recovery_confirmed] bit NOT NULL,
    [recovery_confirmed_at] datetime2 NULL,
    [recovery_evidence_json] nvarchar(max) NULL,
    [trigger_event_id] uniqueidentifier NULL,
    [recovery_event_id] uniqueidentifier NULL,
    [reversal_uetr] uniqueidentifier NULL,
    [reversal_reference] nvarchar(100) NULL,
    [initiating_party] nvarchar(255) NULL,
    [ledger_updated] bit NOT NULL,
    [ledger_updated_at] datetime2 NULL,
    [break_id] uniqueidentifier NULL,
    [correlation_id] uniqueidentifier NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_reversal] PRIMARY KEY ([id]),
    CONSTRAINT [FK_reversal_canonical_payment_original_payment_id] FOREIGN KEY ([original_payment_id]) REFERENCES [railsync].[canonical_payment] ([id]) ON DELETE NO ACTION,
    CONSTRAINT [FK_reversal_reconciliation_break_break_id] FOREIGN KEY ([break_id]) REFERENCES [railsync].[reconciliation_break] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'treasury.sentinel_enforcement_action', N'U') IS NULL
BEGIN
CREATE TABLE [treasury].[sentinel_enforcement_action] (
    [id] uniqueidentifier NOT NULL,
    [ledger_truth_event_id] uniqueidentifier NULL,
    [shadow_ledger_mapping_id] uniqueidentifier NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [uetr] uniqueidentifier NULL,
    [bank_swift] nvarchar(11) NOT NULL,
    [bank_name] nvarchar(255) NULL,
    [enforcement_mode] nvarchar(20) NOT NULL,
    [action_type] nvarchar(50) NOT NULL,
    [action_status] nvarchar(30) NOT NULL,
    [trigger_condition] nvarchar(100) NOT NULL,
    [trigger_description] nvarchar(500) NULL,
    [escalation_tier] nvarchar(30) NOT NULL,
    [escalation_level] int NOT NULL,
    [sla_hours] int NOT NULL,
    [sla_deadline] datetime2 NULL,
    [sla_breached] bit NOT NULL,
    [triggered_at] datetime2 NOT NULL,
    [started_at] datetime2 NULL,
    [completed_at] datetime2 NULL,
    [action_reference] nvarchar(100) NULL,
    [amount] decimal(38,4) NULL,
    [currency] nvarchar(3) NULL,
    [posting_demand_reference] nvarchar(100) NULL,
    [posting_demand_sent_at] datetime2 NULL,
    [posting_demand_acknowledged] bit NOT NULL,
    [posting_demand_ack_at] datetime2 NULL,
    [withdrawal_instruction_reference] nvarchar(100) NULL,
    [withdrawal_instruction_prepared_at] datetime2 NULL,
    [withdrawal_executed] bit NOT NULL,
    [withdrawal_executed_at] datetime2 NULL,
    [treasury_escalation_reference] nvarchar(100) NULL,
    [treasury_escalation_sent_at] datetime2 NULL,
    [regulator_evidence_reference] nvarchar(100) NULL,
    [regulator_evidence_prepared_at] datetime2 NULL,
    [regulator_submission_ready] bit NOT NULL,
    [human_gate_required] bit NOT NULL,
    [human_gate_actor] nvarchar(100) NULL,
    [human_gate_acknowledged] bit NOT NULL,
    [human_gate_ack_at] datetime2 NULL,
    [forensic_pack_reference] nvarchar(100) NULL,
    [forensic_pack_generated_at] datetime2 NULL,
    [bank_contact_method] nvarchar(30) NULL,
    [bank_contact_reference] nvarchar(100) NULL,
    [bank_response_received] bit NOT NULL,
    [bank_response_at] datetime2 NULL,
    [bank_response_classification] nvarchar(50) NULL,
    [bank_response_summary] nvarchar(1000) NULL,
    [next_action_scheduled] datetime2 NULL,
    [next_action_type] nvarchar(50) NULL,
    [auto_escalation_enabled] bit NOT NULL,
    [lick_signature] nvarchar(512) NULL,
    [lick_timestamp] datetime2 NULL,
    [evidence_hash] nvarchar(64) NULL,
    [audit_trail_hash] nvarchar(64) NULL,
    [result_summary] nvarchar(1000) NULL,
    [error_message] nvarchar(1000) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_sentinel_enforcement_action] PRIMARY KEY ([id]),
    CONSTRAINT [FK_sentinel_enforcement_action_ledger_truth_event_ledger_truth_event_id] FOREIGN KEY ([ledger_truth_event_id]) REFERENCES [treasury].[ledger_truth_event] ([id]),
    CONSTRAINT [FK_sentinel_enforcement_action_shadow_ledger_mapping_shadow_ledger_mapping_id] FOREIGN KEY ([shadow_ledger_mapping_id]) REFERENCES [treasury].[shadow_ledger_mapping] ([id])
);
END
GO

IF OBJECT_ID(N'settlement.post_settlement_escalation', N'U') IS NULL
BEGIN
CREATE TABLE [settlement].[post_settlement_escalation] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] uniqueidentifier NOT NULL,
    [level] nvarchar(30) NOT NULL,
    [status] nvarchar(20) NOT NULL,
    [channel] nvarchar(20) NOT NULL,
    [recipient] nvarchar(255) NOT NULL,
    [message_hash] nvarchar(64) NULL,
    [subject] nvarchar(255) NULL,
    [reason] nvarchar(1000) NOT NULL,
    [trigger_id] uniqueidentifier NULL,
    [external_ticket_ref] nvarchar(100) NULL,
    [acked_at] datetime2 NULL,
    [acked_by] nvarchar(100) NULL,
    [closed_at] datetime2 NULL,
    [closed_by] nvarchar(100) NULL,
    [resolution_notes] nvarchar(2000) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    CONSTRAINT [PK_post_settlement_escalation] PRIMARY KEY ([id]),
    CONSTRAINT [FK_post_settlement_escalation_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id]) ON DELETE NO ACTION,
    CONSTRAINT [FK_post_settlement_escalation_post_settlement_trigger_trigger_id] FOREIGN KEY ([trigger_id]) REFERENCES [settlement].[post_settlement_trigger] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'teams.teams_approval_decision', N'U') IS NULL
BEGIN
CREATE TABLE [teams].[teams_approval_decision] (
    [id] uniqueidentifier NOT NULL,
    [approval_id] uniqueidentifier NOT NULL,
    [actor_aad_id] nvarchar(128) NOT NULL,
    [actor_display_name] nvarchar(256) NOT NULL,
    [actor_group] nvarchar(128) NOT NULL,
    [decision] int NOT NULL,
    [reason] nvarchar(1024) NULL,
    [correlation_id] uniqueidentifier NULL,
    [timestamp] datetime2 NOT NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_teams_approval_decision] PRIMARY KEY ([id]),
    CONSTRAINT [FK_teams_approval_decision_teams_approval_approval_id] FOREIGN KEY ([approval_id]) REFERENCES [teams].[teams_approval] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'treasury_crypto.treasury_crypto_market_orders', N'U') IS NULL
BEGIN
CREATE TABLE [treasury_crypto].[treasury_crypto_market_orders] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryCryptoLiquidityCreditId] uniqueidentifier NOT NULL,
    [OrderId] nvarchar(50) NOT NULL,
    [ExternalOrderId] nvarchar(100) NOT NULL,
    [Asset] nvarchar(20) NOT NULL,
    [Side] nvarchar(10) NOT NULL,
    [Type] nvarchar(10) NOT NULL,
    [TradingPair] nvarchar(20) NOT NULL,
    [QuoteAmountUsd] decimal(38,2) NOT NULL,
    [FilledAmount] decimal(38,8) NULL,
    [AvgPrice] decimal(38,8) NULL,
    [Fee] decimal(38,8) NULL,
    [FeeCurrency] nvarchar(20) NULL,
    [Exchange] nvarchar(50) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [FilledAt] datetime2 NULL,
    [ConfirmedAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(500) NULL,
    [RawOrderResponse] nvarchar(max) NULL,
    CONSTRAINT [PK_treasury_crypto_market_orders] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_treasury_crypto_market_orders_treasury_crypto_liquidity_credits_TreasuryCryptoLiquidityCreditId] FOREIGN KEY ([TreasuryCryptoLiquidityCreditId]) REFERENCES [treasury_crypto].[treasury_crypto_liquidity_credits] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryMarketOrders', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryMarketOrders] (
    [Id] uniqueidentifier NOT NULL,
    [LiquidityCreditId] uniqueidentifier NOT NULL,
    [Asset] nvarchar(20) NOT NULL,
    [Side] nvarchar(10) NOT NULL,
    [Type] nvarchar(10) NOT NULL,
    [QuoteAmountUsd] decimal(38,2) NOT NULL,
    [FilledAmount] decimal(38,8) NULL,
    [AvgPrice] decimal(38,8) NULL,
    [ExternalRef] nvarchar(100) NULL,
    [Exchange] nvarchar(50) NULL,
    [Status] int NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [FilledAt] datetime2 NULL,
    [ConfirmedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [RawOrderResponse] nvarchar(max) NULL,
    CONSTRAINT [PK_TreasuryMarketOrders] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_TreasuryMarketOrders_TreasuryLiquidityCredits_LiquidityCreditId] FOREIGN KEY ([LiquidityCreditId]) REFERENCES [fabric].[TreasuryLiquidityCredits] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'treasury.forensic_regulator_pack', N'U') IS NULL
BEGIN
CREATE TABLE [treasury].[forensic_regulator_pack] (
    [id] uniqueidentifier NOT NULL,
    [ledger_truth_event_id] uniqueidentifier NULL,
    [shadow_ledger_mapping_id] uniqueidentifier NULL,
    [sentinel_action_id] uniqueidentifier NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [uetr] uniqueidentifier NULL,
    [bank_swift] nvarchar(11) NOT NULL,
    [bank_name] nvarchar(255) NULL,
    [pack_type] nvarchar(50) NOT NULL,
    [pack_status] nvarchar(30) NOT NULL,
    [pack_reference] nvarchar(100) NOT NULL,
    [pack_version] int NOT NULL,
    [target_regulator] nvarchar(50) NULL,
    [target_jurisdiction] nvarchar(100) NULL,
    [incident_type] nvarchar(50) NOT NULL,
    [incident_severity] nvarchar(20) NOT NULL,
    [incident_start] datetime2 NULL,
    [incident_end] datetime2 NULL,
    [incident_duration_hours] int NULL,
    [amount] decimal(38,4) NULL,
    [currency] nvarchar(3) NULL,
    [executive_summary] nvarchar(max) NULL,
    [transaction_timeline_json] nvarchar(max) NULL,
    [suppression_evidence_json] nvarchar(max) NULL,
    [bank_obligation_json] nvarchar(max) NULL,
    [legal_annex_json] nvarchar(max) NULL,
    [supporting_documents_json] nvarchar(max) NULL,
    [pdf_blob_reference] nvarchar(500) NULL,
    [pdf_size_bytes] bigint NULL,
    [pdf_hash] nvarchar(64) NULL,
    [generated_at] datetime2 NOT NULL,
    [generated_by] nvarchar(100) NULL,
    [reviewed_at] datetime2 NULL,
    [reviewed_by] nvarchar(100) NULL,
    [review_notes] nvarchar(2000) NULL,
    [approved_at] datetime2 NULL,
    [approved_by] nvarchar(100) NULL,
    [approval_notes] nvarchar(2000) NULL,
    [submitted_at] datetime2 NULL,
    [submitted_by] nvarchar(100) NULL,
    [submission_reference] nvarchar(100) NULL,
    [regulator_ack_received] bit NOT NULL,
    [regulator_ack_at] datetime2 NULL,
    [regulator_ack_reference] nvarchar(100) NULL,
    [bank_briefing_sent] bit NOT NULL,
    [bank_briefing_sent_at] datetime2 NULL,
    [bank_briefing_reference] nvarchar(100) NULL,
    [bank_response_received] bit NOT NULL,
    [bank_response_at] datetime2 NULL,
    [bank_response_summary] nvarchar(2000) NULL,
    [lick_signature] nvarchar(512) NULL,
    [lick_timestamp] datetime2 NULL,
    [notarized_by_bw_maiden] bit NOT NULL,
    [notarized_by_general_benjii] bit NOT NULL,
    [notarized_by_kore_society] bit NOT NULL,
    [notarized_by_notary_public] bit NOT NULL,
    [notarization_at] datetime2 NULL,
    [notarization_certificate_reference] nvarchar(100) NULL,
    [blockchain_anchor_hash] nvarchar(100) NULL,
    [blockchain_anchor_at] datetime2 NULL,
    [evidence_hash] nvarchar(64) NULL,
    [audit_trail_hash] nvarchar(64) NULL,
    [retention_years] int NOT NULL,
    [retention_expiry] datetime2 NULL,
    [confidentiality_level] nvarchar(30) NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_forensic_regulator_pack] PRIMARY KEY ([id]),
    CONSTRAINT [FK_forensic_regulator_pack_ledger_truth_event_ledger_truth_event_id] FOREIGN KEY ([ledger_truth_event_id]) REFERENCES [treasury].[ledger_truth_event] ([id]),
    CONSTRAINT [FK_forensic_regulator_pack_sentinel_enforcement_action_sentinel_action_id] FOREIGN KEY ([sentinel_action_id]) REFERENCES [treasury].[sentinel_enforcement_action] ([id]),
    CONSTRAINT [FK_forensic_regulator_pack_shadow_ledger_mapping_shadow_ledger_mapping_id] FOREIGN KEY ([shadow_ledger_mapping_id]) REFERENCES [treasury].[shadow_ledger_mapping] ([id])
);
END
GO

IF OBJECT_ID(N'treasury_crypto.treasury_crypto_withdrawals', N'U') IS NULL
BEGIN
CREATE TABLE [treasury_crypto].[treasury_crypto_withdrawals] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryCryptoMarketOrderId] uniqueidentifier NOT NULL,
    [WithdrawalId] nvarchar(50) NOT NULL,
    [ExternalWithdrawalId] nvarchar(100) NOT NULL,
    [Asset] nvarchar(20) NOT NULL,
    [Network] nvarchar(20) NOT NULL,
    [Amount] decimal(38,8) NOT NULL,
    [Fee] decimal(38,8) NULL,
    [DestinationAddress] nvarchar(100) NOT NULL,
    [TxId] nvarchar(100) NULL,
    [Confirmations] int NULL,
    [Status] nvarchar(50) NOT NULL,
    [TxIdAssignedAt] datetime2 NULL,
    [ConfirmedOnChainAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(500) NULL,
    [RawWithdrawalResponse] nvarchar(max) NULL,
    CONSTRAINT [PK_treasury_crypto_withdrawals] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_treasury_crypto_withdrawals_treasury_crypto_market_orders_TreasuryCryptoMarketOrderId] FOREIGN KEY ([TreasuryCryptoMarketOrderId]) REFERENCES [treasury_crypto].[treasury_crypto_market_orders] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.TreasuryCryptoPurchaseWithdrawals', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TreasuryCryptoPurchaseWithdrawals] (
    [Id] uniqueidentifier NOT NULL,
    [MarketOrderId] uniqueidentifier NOT NULL,
    [Asset] nvarchar(20) NOT NULL,
    [Network] nvarchar(20) NOT NULL,
    [Amount] decimal(38,8) NOT NULL,
    [DestinationAddress] nvarchar(42) NOT NULL,
    [TxId] nvarchar(66) NULL,
    [Status] int NOT NULL,
    [EstimatedGasUsd] decimal(38,8) NULL,
    [ActualGasUsd] decimal(38,8) NULL,
    [GasPriceGwei] decimal(38,8) NULL,
    [GasLimit] int NULL,
    [RequiredConfirmations] int NOT NULL,
    [CurrentConfirmations] int NOT NULL,
    [BlockNumber] bigint NULL,
    [BlockHash] nvarchar(66) NULL,
    [WithdrawalId] nvarchar(100) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [TxIdAssignedAt] datetime2 NULL,
    [ConfirmedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [RawWithdrawalResponse] nvarchar(max) NULL,
    CONSTRAINT [PK_TreasuryCryptoPurchaseWithdrawals] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_TreasuryCryptoPurchaseWithdrawals_TreasuryMarketOrders_MarketOrderId] FOREIGN KEY ([MarketOrderId]) REFERENCES [fabric].[TreasuryMarketOrders] ([Id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'card_issuance.card_stock_items', N'U') IS NULL
BEGIN
CREATE TABLE [card_issuance].[card_stock_items] (
    [id] bigint NOT NULL IDENTITY,
    [batch_id] bigint NOT NULL,
    [physical_serial_ref] nvarchar(100) NULL,
    [chip_uid] nvarchar(100) NULL,
    [status] nvarchar(50) NOT NULL,
    [reserved_for_tenant_id] nvarchar(100) NULL,
    [reserved_at] datetime2 NULL,
    [personalized_at] datetime2 NULL,
    [shipped_at] datetime2 NULL,
    [destroyed_at] datetime2 NULL,
    [issued_card_id] bigint NULL,
    [personalization_job_ref] nvarchar(100) NULL,
    [shipping_tracking_ref] nvarchar(200) NULL,
    [shipping_carrier] nvarchar(100) NULL,
    [shipping_address_encrypted] nvarchar(max) NULL,
    [destruction_reason] nvarchar(500) NULL,
    [destruction_certificate_ref] nvarchar(100) NULL,
    [qc_status] nvarchar(50) NULL,
    [qc_notes] nvarchar(max) NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_card_stock_items] PRIMARY KEY ([id]),
    CONSTRAINT [FK_card_stock_items_card_stock_batches_batch_id] FOREIGN KEY ([batch_id]) REFERENCES [card_issuance].[card_stock_batches] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'card_issuance.virtual_card_mirrors', N'U') IS NULL
BEGIN
CREATE TABLE [card_issuance].[virtual_card_mirrors] (
    [id] bigint NOT NULL IDENTITY,
    [mirror_group_id] uniqueidentifier NOT NULL,
    [issued_card_id] bigint NOT NULL,
    [virtual_token_ref] nvarchar(200) NULL,
    [device_account_number] nvarchar(100) NULL,
    [wallet_provisioning_state] nvarchar(50) NOT NULL,
    [mirror_state] nvarchar(50) NOT NULL,
    [token_status] nvarchar(50) NOT NULL,
    [wallet_provider] nvarchar(100) NULL,
    [wallet_account_id] nvarchar(200) NULL,
    [device_type] nvarchar(50) NULL,
    [device_name] nvarchar(200) NULL,
    [device_id] nvarchar(200) NULL,
    [device_id_encrypted] nvarchar(max) NULL,
    [token_requestor_id] nvarchar(100) NULL,
    [token_reference_id] nvarchar(200) NULL,
    [token_expiry_mmyy] nvarchar(4) NULL,
    [last_four_dpan] nvarchar(4) NULL,
    [provisioned_at] datetime2 NULL,
    [activated_at] datetime2 NULL,
    [suspended_at] datetime2 NULL,
    [deactivated_at] datetime2 NULL,
    [suspension_reason] nvarchar(500) NULL,
    [deactivation_reason] nvarchar(500) NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_virtual_card_mirrors] PRIMARY KEY ([id]),
    CONSTRAINT [FK_virtual_card_mirrors_issued_cards_issued_card_id] FOREIGN KEY ([issued_card_id]) REFERENCES [card_issuance].[issued_cards] ([id]) ON DELETE NO ACTION
);
END
GO

IF OBJECT_ID(N'fabric.bank_deployments', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[bank_deployments] (
    [Id] bigint NOT NULL IDENTITY,
    [InstitutionId] nvarchar(20) NOT NULL,
    [InstitutionName] nvarchar(256) NOT NULL,
    [SwiftBic] nvarchar(11) NOT NULL,
    [Country] nvarchar(10) NOT NULL,
    [Success] bit NOT NULL,
    [AccountsDeployed] int NOT NULL,
    [NostrosDeployed] int NOT NULL,
    [VostrosDeployed] int NOT NULL,
    [SubaccountsDeployed] int NOT NULL,
    [CorrespondingAccountsDeployed] int NOT NULL,
    [VaultsPaired] int NOT NULL,
    [CorridorsDeployed] int NOT NULL,
    [TogglesConfigured] int NOT NULL,
    [TreasuriesDeployed] int NOT NULL,
    [LedgersDeployed] int NOT NULL,
    [ParentBranchStructuresDeployed] int NOT NULL,
    [FxSettlementAccountsDeployed] int NOT NULL,
    [ClearingAccountsDeployed] int NOT NULL,
    [SuspenseAccountsDeployed] int NOT NULL,
    [PostingQueuesDeployed] int NOT NULL,
    [EventBusesDeployed] int NOT NULL,
    [ConnectorsDeployed] int NOT NULL,
    [CreditLinesDeployed] int NOT NULL,
    [LiquidityPoolsDeployed] int NOT NULL,
    [PreSettlementLinksDeployed] int NOT NULL,
    [UetrRailLinksDeployed] int NOT NULL,
    [UvRailLinksDeployed] int NOT NULL,
    [LedgerRailLinksDeployed] int NOT NULL,
    [RailsActivated] int NOT NULL,
    [OverlaysApplied] int NOT NULL,
    [ProfileActivated] bit NOT NULL,
    [KycVerified] bit NOT NULL,
    [NormalAccountOpened] bit NOT NULL,
    [PersonalAccountOpened] bit NOT NULL,
    [CardIssued] bit NOT NULL,
    [OnlineAccessProvisioned] bit NOT NULL,
    [InfinityCorridorActive] bit NOT NULL,
    [OmegaCorridorActive] bit NOT NULL,
    [Omega777Active] bit NOT NULL,
    [AllRailsSynced] bit NOT NULL,
    [AllOverlaysApplied] bit NOT NULL,
    [AllValidationsActive] bit NOT NULL,
    [AllMessagingActive] bit NOT NULL,
    [AllComplianceActive] bit NOT NULL,
    [AfraRegistered] bit NOT NULL,
    [AcbRegistered] bit NOT NULL,
    [CentralBankRegistered] bit NOT NULL,
    [KoreNationSovereigntyRegistered] bit NOT NULL,
    [WorldBankRegistered] bit NOT NULL,
    [ImfRegistered] bit NOT NULL,
    [BisRegistered] bit NOT NULL,
    [UnRegistered] bit NOT NULL,
    [VaticanRegistered] bit NOT NULL,
    [NatoRegistered] bit NOT NULL,
    [AfraAidActive] bit NOT NULL,
    [LifeActive] bit NOT NULL,
    [ClearingHouseRegistered] bit NOT NULL,
    [KoreMeshActive] bit NOT NULL,
    [GlobalInfinityMeshActive] bit NOT NULL,
    [SatoshiActive] bit NOT NULL,
    [TelecommunicationsActive] bit NOT NULL,
    [SovereignCloudActive] bit NOT NULL,
    [AllPersonasActive] bit NOT NULL,
    [AllAgentsActive] bit NOT NULL,
    [GbccAutonomousControl] bit NOT NULL,
    [LickSignature] nvarchar(256) NULL,
    [DeploymentId] nvarchar(100) NULL,
    [DeployedAt] datetime2 NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_bank_deployments] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.EscrowSettlements', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[EscrowSettlements] (
    [EscrowId] nvarchar(450) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [BeneficiaryAccountName] nvarchar(max) NOT NULL,
    [BeneficiaryAccountNumber] nvarchar(max) NOT NULL,
    [BeneficiaryBankName] nvarchar(max) NOT NULL,
    [BeneficiaryRoutingNumber] nvarchar(max) NOT NULL,
    [EscrowContractHash] nvarchar(max) NOT NULL,
    [TreasuryHoldId] nvarchar(max) NOT NULL,
    [Uetr] nvarchar(450) NOT NULL,
    [BankInstructionReference] nvarchar(450) NOT NULL,
    [ClientPortalRef] nvarchar(max) NOT NULL,
    [FinalStatus] nvarchar(450) NOT NULL,
    [ErrorMessage] nvarchar(max) NOT NULL,
    [InitiatedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [VaultDebitSucceeded] bit NOT NULL,
    [SwiftDispatchSucceeded] bit NOT NULL,
    [BankCreditConfirmed] bit NOT NULL,
    [TreasurySignerName] nvarchar(max) NOT NULL,
    [TreasurySignature] nvarchar(max) NOT NULL,
    [TreasurySignedAt] datetime2 NULL,
    [LegalSignerName] nvarchar(max) NOT NULL,
    [LegalSignature] nvarchar(max) NOT NULL,
    [LegalSignedAt] datetime2 NULL,
    [ComprehensivePdfPath] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_EscrowSettlements] PRIMARY KEY ([EscrowId])
);
END
GO

IF OBJECT_ID(N'fabric.OpenBankingPayments', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[OpenBankingPayments] (
    [Id] bigint NOT NULL IDENTITY,
    [PaymentId] nvarchar(128) NOT NULL,
    [Status] nvarchar(64) NOT NULL,
    [SettlementStatus] nvarchar(64) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    CONSTRAINT [PK_OpenBankingPayments] PRIMARY KEY ([Id])
);
END
GO

IF OBJECT_ID(N'fabric.TransactionErrorLogs', N'U') IS NULL
BEGIN
CREATE TABLE [fabric].[TransactionErrorLogs] (
    [Id] int NOT NULL IDENTITY,
    [Context] nvarchar(50) NOT NULL,
    [EntityId] nvarchar(200) NOT NULL,
    [Operation] nvarchar(100) NOT NULL,
    [StatusCode] int NULL,
    [ErrorCode] nvarchar(100) NULL,
    [ErrorMessage] nvarchar(2000) NULL,
    [PayloadHash] nvarchar(64) NULL,
    [CorrelationId] nvarchar(100) NULL,
    [UserEmail] nvarchar(200) NULL,
    [Timestamp] datetime2 NOT NULL,
    [AdditionalData] nvarchar(500) NULL,
    CONSTRAINT [PK_TransactionErrorLogs] PRIMARY KEY ([Id])
);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_acknowledgement_events_ack_id' AND object_id = OBJECT_ID(N'invariants.acknowledgement_events'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_acknowledgement_events_ack_id] ON [invariants].[acknowledgement_events] ([ack_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_acknowledgement_events_ack_id on invariants.acknowledgement_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_acknowledgement_events_ack_type' AND object_id = OBJECT_ID(N'invariants.acknowledgement_events'))
BEGIN TRY
CREATE INDEX [IX_acknowledgement_events_ack_type] ON [invariants].[acknowledgement_events] ([ack_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_acknowledgement_events_ack_type on invariants.acknowledgement_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_acknowledgement_events_acknowledged_at' AND object_id = OBJECT_ID(N'invariants.acknowledgement_events'))
BEGIN TRY
CREATE INDEX [IX_acknowledgement_events_acknowledged_at] ON [invariants].[acknowledgement_events] ([acknowledged_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_acknowledgement_events_acknowledged_at on invariants.acknowledgement_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_acknowledgement_events_is_posted' AND object_id = OBJECT_ID(N'invariants.acknowledgement_events'))
BEGIN TRY
CREATE INDEX [IX_acknowledgement_events_is_posted] ON [invariants].[acknowledgement_events] ([is_posted]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_acknowledgement_events_is_posted on invariants.acknowledgement_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_acknowledgement_events_kore_id' AND object_id = OBJECT_ID(N'invariants.acknowledgement_events'))
BEGIN TRY
CREATE INDEX [IX_acknowledgement_events_kore_id] ON [invariants].[acknowledgement_events] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_acknowledgement_events_kore_id on invariants.acknowledgement_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_acknowledgement_events_uetr' AND object_id = OBJECT_ID(N'invariants.acknowledgement_events'))
BEGIN TRY
CREATE INDEX [IX_acknowledgement_events_uetr] ON [invariants].[acknowledgement_events] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_acknowledgement_events_uetr on invariants.acknowledgement_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_audit_hash_action_timestamp' AND object_id = OBJECT_ID(N'ops.approval_audit_hash'))
BEGIN TRY
CREATE INDEX [IX_approval_audit_hash_action_timestamp] ON [ops].[approval_audit_hash] ([action_timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_audit_hash_action_timestamp on ops.approval_audit_hash: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_audit_hash_approval_request_id' AND object_id = OBJECT_ID(N'ops.approval_audit_hash'))
BEGIN TRY
CREATE INDEX [IX_approval_audit_hash_approval_request_id] ON [ops].[approval_audit_hash] ([approval_request_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_audit_hash_approval_request_id on ops.approval_audit_hash: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_audit_hash_approval_request_id_sequence_number' AND object_id = OBJECT_ID(N'ops.approval_audit_hash'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_approval_audit_hash_approval_request_id_sequence_number] ON [ops].[approval_audit_hash] ([approval_request_id], [sequence_number]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_audit_hash_approval_request_id_sequence_number on ops.approval_audit_hash: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_audit_hash_approval_step_id' AND object_id = OBJECT_ID(N'ops.approval_audit_hash'))
BEGIN TRY
CREATE INDEX [IX_approval_audit_hash_approval_step_id] ON [ops].[approval_audit_hash] ([approval_step_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_audit_hash_approval_step_id on ops.approval_audit_hash: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_audit_hash_blockchain_anchor_tx' AND object_id = OBJECT_ID(N'ops.approval_audit_hash'))
BEGIN TRY
CREATE INDEX [IX_approval_audit_hash_blockchain_anchor_tx] ON [ops].[approval_audit_hash] ([blockchain_anchor_tx]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_audit_hash_blockchain_anchor_tx on ops.approval_audit_hash: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_audit_hash_chain_hash' AND object_id = OBJECT_ID(N'ops.approval_audit_hash'))
BEGIN TRY
CREATE INDEX [IX_approval_audit_hash_chain_hash] ON [ops].[approval_audit_hash] ([chain_hash]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_audit_hash_chain_hash on ops.approval_audit_hash: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_approval_request_id' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_approval_request_approval_request_id] ON [ops].[approval_request] ([approval_request_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_approval_request_id on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_approval_type' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_approval_type] ON [ops].[approval_request] ([approval_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_approval_type on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_approval_type_status' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_approval_type_status] ON [ops].[approval_request] ([approval_type], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_approval_type_status on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_case_id' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_case_id] ON [ops].[approval_request] ([case_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_case_id on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_correlation_id' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_correlation_id] ON [ops].[approval_request] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_correlation_id on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_expires_at' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_expires_at] ON [ops].[approval_request] ([expires_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_expires_at on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_freeze_id' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_freeze_id] ON [ops].[approval_request] ([freeze_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_freeze_id on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_kore_id' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_kore_id] ON [ops].[approval_request] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_kore_id on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_priority' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_priority] ON [ops].[approval_request] ([priority]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_priority on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_requested_at' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_requested_at] ON [ops].[approval_request] ([requested_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_requested_at on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_requested_by_user_id' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_requested_by_user_id] ON [ops].[approval_request] ([requested_by_user_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_requested_by_user_id on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_status' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_status] ON [ops].[approval_request] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_status on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_status_expires_at' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_status_expires_at] ON [ops].[approval_request] ([status], [expires_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_status_expires_at on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_request_transaction_id' AND object_id = OBJECT_ID(N'ops.approval_request'))
BEGIN TRY
CREATE INDEX [IX_approval_request_transaction_id] ON [ops].[approval_request] ([transaction_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_request_transaction_id on ops.approval_request: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_step_approval_request_id' AND object_id = OBJECT_ID(N'ops.approval_step'))
BEGIN TRY
CREATE INDEX [IX_approval_step_approval_request_id] ON [ops].[approval_step] ([approval_request_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_step_approval_request_id on ops.approval_step: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_step_approval_request_id_step_number' AND object_id = OBJECT_ID(N'ops.approval_step'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_approval_step_approval_request_id_step_number] ON [ops].[approval_step] ([approval_request_id], [step_number]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_step_approval_request_id_step_number on ops.approval_step: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_step_approver_user_id' AND object_id = OBJECT_ID(N'ops.approval_step'))
BEGIN TRY
CREATE INDEX [IX_approval_step_approver_user_id] ON [ops].[approval_step] ([approver_user_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_step_approver_user_id on ops.approval_step: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_step_processed_at' AND object_id = OBJECT_ID(N'ops.approval_step'))
BEGIN TRY
CREATE INDEX [IX_approval_step_processed_at] ON [ops].[approval_step] ([processed_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_step_processed_at on ops.approval_step: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_step_required_role' AND object_id = OBJECT_ID(N'ops.approval_step'))
BEGIN TRY
CREATE INDEX [IX_approval_step_required_role] ON [ops].[approval_step] ([required_role]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_step_required_role on ops.approval_step: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_step_required_role_status' AND object_id = OBJECT_ID(N'ops.approval_step'))
BEGIN TRY
CREATE INDEX [IX_approval_step_required_role_status] ON [ops].[approval_step] ([required_role], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_step_required_role_status on ops.approval_step: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_approval_step_status' AND object_id = OBJECT_ID(N'ops.approval_step'))
BEGIN TRY
CREATE INDEX [IX_approval_step_status] ON [ops].[approval_step] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_approval_step_status on ops.approval_step: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_artifact_link_confidence_score' AND object_id = OBJECT_ID(N'railsync.artifact_link'))
BEGIN TRY
CREATE INDEX [IX_artifact_link_confidence_score] ON [railsync].[artifact_link] ([confidence_score]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_artifact_link_confidence_score on railsync.artifact_link: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_artifact_link_created_at' AND object_id = OBJECT_ID(N'railsync.artifact_link'))
BEGIN TRY
CREATE INDEX [IX_artifact_link_created_at] ON [railsync].[artifact_link] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_artifact_link_created_at on railsync.artifact_link: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_artifact_link_external_event_id' AND object_id = OBJECT_ID(N'railsync.artifact_link'))
BEGIN TRY
CREATE INDEX [IX_artifact_link_external_event_id] ON [railsync].[artifact_link] ([external_event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_artifact_link_external_event_id on railsync.artifact_link: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_artifact_link_match_strength' AND object_id = OBJECT_ID(N'railsync.artifact_link'))
BEGIN TRY
CREATE INDEX [IX_artifact_link_match_strength] ON [railsync].[artifact_link] ([match_strength]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_artifact_link_match_strength on railsync.artifact_link: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_artifact_link_payment_id' AND object_id = OBJECT_ID(N'railsync.artifact_link'))
BEGIN TRY
CREATE INDEX [IX_artifact_link_payment_id] ON [railsync].[artifact_link] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_artifact_link_payment_id on railsync.artifact_link: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_artifact_link_payment_id_external_event_id' AND object_id = OBJECT_ID(N'railsync.artifact_link'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_artifact_link_payment_id_external_event_id] ON [railsync].[artifact_link] ([payment_id], [external_event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_artifact_link_payment_id_external_event_id on railsync.artifact_link: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_anomaly_type' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_anomaly_type] ON [fabric].[audit_ledger_reanchor] ([anomaly_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_anomaly_type on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_beneficiary_id' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_beneficiary_id] ON [fabric].[audit_ledger_reanchor] ([beneficiary_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_beneficiary_id on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_created_at' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_created_at] ON [fabric].[audit_ledger_reanchor] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_created_at on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_idempotency_key' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_audit_ledger_reanchor_idempotency_key] ON [fabric].[audit_ledger_reanchor] ([idempotency_key]) WHERE [idempotency_key] IS NOT NULL;
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_idempotency_key on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_kore_id' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_kore_id] ON [fabric].[audit_ledger_reanchor] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_kore_id on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_operation_type_created_at' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_operation_type_created_at] ON [fabric].[audit_ledger_reanchor] ([operation_type], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_operation_type_created_at on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_reanchor_job_id' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_reanchor_job_id] ON [fabric].[audit_ledger_reanchor] ([reanchor_job_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_reanchor_job_id on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_source_record_id' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_source_record_id] ON [fabric].[audit_ledger_reanchor] ([source_record_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_source_record_id on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_source_table' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_source_table] ON [fabric].[audit_ledger_reanchor] ([source_table]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_source_table on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_source_table_source_record_id' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_source_table_source_record_id] ON [fabric].[audit_ledger_reanchor] ([source_table], [source_record_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_source_table_source_record_id on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_success' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_success] ON [fabric].[audit_ledger_reanchor] ([success]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_success on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_uetr' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_uetr] ON [fabric].[audit_ledger_reanchor] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_uetr on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_ledger_reanchor_vault_id' AND object_id = OBJECT_ID(N'fabric.audit_ledger_reanchor'))
BEGIN TRY
CREATE INDEX [IX_audit_ledger_reanchor_vault_id] ON [fabric].[audit_ledger_reanchor] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_ledger_reanchor_vault_id on fabric.audit_ledger_reanchor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_action_type' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_action_type] ON [fabric].[audit_sentinel_operators] ([action_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_action_type on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_audit_id' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_audit_sentinel_operators_audit_id] ON [fabric].[audit_sentinel_operators] ([audit_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_audit_id on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_created_at' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_created_at] ON [fabric].[audit_sentinel_operators] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_created_at on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_is_dry_run' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_is_dry_run] ON [fabric].[audit_sentinel_operators] ([is_dry_run]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_is_dry_run on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_operator_id' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_operator_id] ON [fabric].[audit_sentinel_operators] ([operator_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_operator_id on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_operator_id_action_type' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_operator_id_action_type] ON [fabric].[audit_sentinel_operators] ([operator_id], [action_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_operator_id_action_type on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_operator_name' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_operator_name] ON [fabric].[audit_sentinel_operators] ([operator_name]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_operator_name on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_performed_by' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_performed_by] ON [fabric].[audit_sentinel_operators] ([performed_by]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_performed_by on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_prune_job_id' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_prune_job_id] ON [fabric].[audit_sentinel_operators] ([prune_job_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_prune_job_id on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_prune_job_id_created_at' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_prune_job_id_created_at] ON [fabric].[audit_sentinel_operators] ([prune_job_id], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_prune_job_id_created_at on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_sentinel_operators_success' AND object_id = OBJECT_ID(N'fabric.audit_sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_audit_sentinel_operators_success] ON [fabric].[audit_sentinel_operators] ([success]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_sentinel_operators_success on fabric.audit_sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_bank_code' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE INDEX [IX_audit_visibility_repairs_bank_code] ON [fabric].[audit_visibility_repairs] ([bank_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_bank_code on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_created_at' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE INDEX [IX_audit_visibility_repairs_created_at] ON [fabric].[audit_visibility_repairs] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_created_at on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_idempotency_key' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_audit_visibility_repairs_idempotency_key] ON [fabric].[audit_visibility_repairs] ([idempotency_key]) WHERE [idempotency_key] IS NOT NULL;
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_idempotency_key on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_kore_id' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE INDEX [IX_audit_visibility_repairs_kore_id] ON [fabric].[audit_visibility_repairs] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_kore_id on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_operation_type_created_at' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE INDEX [IX_audit_visibility_repairs_operation_type_created_at] ON [fabric].[audit_visibility_repairs] ([operation_type], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_operation_type_created_at on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_repair_job_id' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE INDEX [IX_audit_visibility_repairs_repair_job_id] ON [fabric].[audit_visibility_repairs] ([repair_job_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_repair_job_id on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_target_entity_id' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE INDEX [IX_audit_visibility_repairs_target_entity_id] ON [fabric].[audit_visibility_repairs] ([target_entity_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_target_entity_id on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_target_entity_type_target_entity_id' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE INDEX [IX_audit_visibility_repairs_target_entity_type_target_entity_id] ON [fabric].[audit_visibility_repairs] ([target_entity_type], [target_entity_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_target_entity_type_target_entity_id on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_uetr' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE INDEX [IX_audit_visibility_repairs_uetr] ON [fabric].[audit_visibility_repairs] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_uetr on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_visibility_repairs_vault_id' AND object_id = OBJECT_ID(N'fabric.audit_visibility_repairs'))
BEGIN TRY
CREATE INDEX [IX_audit_visibility_repairs_vault_id] ON [fabric].[audit_visibility_repairs] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_audit_visibility_repairs_vault_id on fabric.audit_visibility_repairs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_axiomatic_state_machines_current_state' AND object_id = OBJECT_ID(N'invariants.axiomatic_state_machines'))
BEGIN TRY
CREATE INDEX [IX_axiomatic_state_machines_current_state] ON [invariants].[axiomatic_state_machines] ([current_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_axiomatic_state_machines_current_state on invariants.axiomatic_state_machines: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_axiomatic_state_machines_is_converged' AND object_id = OBJECT_ID(N'invariants.axiomatic_state_machines'))
BEGIN TRY
CREATE INDEX [IX_axiomatic_state_machines_is_converged] ON [invariants].[axiomatic_state_machines] ([is_converged]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_axiomatic_state_machines_is_converged on invariants.axiomatic_state_machines: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_axiomatic_state_machines_machine_code' AND object_id = OBJECT_ID(N'invariants.axiomatic_state_machines'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_axiomatic_state_machines_machine_code] ON [invariants].[axiomatic_state_machines] ([machine_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_axiomatic_state_machines_machine_code on invariants.axiomatic_state_machines: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_ack_ack_at' AND object_id = OBJECT_ID(N'settlement.bank_ack'))
BEGIN TRY
CREATE INDEX [IX_bank_ack_ack_at] ON [settlement].[bank_ack] ([ack_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_ack_ack_at on settlement.bank_ack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_ack_ack_ref' AND object_id = OBJECT_ID(N'settlement.bank_ack'))
BEGIN TRY
CREATE INDEX [IX_bank_ack_ack_ref] ON [settlement].[bank_ack] ([ack_ref]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_ack_ack_ref on settlement.bank_ack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_ack_ack_status' AND object_id = OBJECT_ID(N'settlement.bank_ack'))
BEGIN TRY
CREATE INDEX [IX_bank_ack_ack_status] ON [settlement].[bank_ack] ([ack_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_ack_ack_status on settlement.bank_ack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_ack_payment_id_ack_status' AND object_id = OBJECT_ID(N'settlement.bank_ack'))
BEGIN TRY
CREATE INDEX [IX_bank_ack_payment_id_ack_status] ON [settlement].[bank_ack] ([payment_id], [ack_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_ack_payment_id_ack_status on settlement.bank_ack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_ack_payment_id_bank_role' AND object_id = OBJECT_ID(N'settlement.bank_ack'))
BEGIN TRY
CREATE INDEX [IX_bank_ack_payment_id_bank_role] ON [settlement].[bank_ack] ([payment_id], [bank_role]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_ack_payment_id_bank_role on settlement.bank_ack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_application_audit_events_ApplicationId' AND object_id = OBJECT_ID(N'fabric.bank_application_audit_events'))
BEGIN TRY
CREATE INDEX [IX_bank_application_audit_events_ApplicationId] ON [fabric].[bank_application_audit_events] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_application_audit_events_ApplicationId on fabric.bank_application_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_application_audit_events_EventType' AND object_id = OBJECT_ID(N'fabric.bank_application_audit_events'))
BEGIN TRY
CREATE INDEX [IX_bank_application_audit_events_EventType] ON [fabric].[bank_application_audit_events] ([EventType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_application_audit_events_EventType on fabric.bank_application_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_application_documents_ApplicationId' AND object_id = OBJECT_ID(N'fabric.bank_application_documents'))
BEGIN TRY
CREATE INDEX [IX_bank_application_documents_ApplicationId] ON [fabric].[bank_application_documents] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_application_documents_ApplicationId on fabric.bank_application_documents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_application_state_transitions_ApplicationId' AND object_id = OBJECT_ID(N'fabric.bank_application_state_transitions'))
BEGIN TRY
CREATE INDEX [IX_bank_application_state_transitions_ApplicationId] ON [fabric].[bank_application_state_transitions] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_application_state_transitions_ApplicationId on fabric.bank_application_state_transitions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_applications_IdempotencyKey' AND object_id = OBJECT_ID(N'fabric.bank_applications'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_bank_applications_IdempotencyKey] ON [fabric].[bank_applications] ([IdempotencyKey]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_applications_IdempotencyKey on fabric.bank_applications: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_applications_JurisdictionCountry' AND object_id = OBJECT_ID(N'fabric.bank_applications'))
BEGIN TRY
CREATE INDEX [IX_bank_applications_JurisdictionCountry] ON [fabric].[bank_applications] ([JurisdictionCountry]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_applications_JurisdictionCountry on fabric.bank_applications: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_applications_Status' AND object_id = OBJECT_ID(N'fabric.bank_applications'))
BEGIN TRY
CREATE INDEX [IX_bank_applications_Status] ON [fabric].[bank_applications] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_applications_Status on fabric.bank_applications: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_applications_SubmittedByEmail' AND object_id = OBJECT_ID(N'fabric.bank_applications'))
BEGIN TRY
CREATE INDEX [IX_bank_applications_SubmittedByEmail] ON [fabric].[bank_applications] ([SubmittedByEmail]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_applications_SubmittedByEmail on fabric.bank_applications: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_feed_cursor_account_number' AND object_id = OBJECT_ID(N'ops.bank_feed_cursor'))
BEGIN TRY
CREATE INDEX [IX_bank_feed_cursor_account_number] ON [ops].[bank_feed_cursor] ([account_number]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_feed_cursor_account_number on ops.bank_feed_cursor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_feed_cursor_bank_code' AND object_id = OBJECT_ID(N'ops.bank_feed_cursor'))
BEGIN TRY
CREATE INDEX [IX_bank_feed_cursor_bank_code] ON [ops].[bank_feed_cursor] ([bank_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_feed_cursor_bank_code on ops.bank_feed_cursor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_feed_cursor_bank_code_account_number' AND object_id = OBJECT_ID(N'ops.bank_feed_cursor'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_bank_feed_cursor_bank_code_account_number] ON [ops].[bank_feed_cursor] ([bank_code], [account_number]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_feed_cursor_bank_code_account_number on ops.bank_feed_cursor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_feed_cursor_bank_profile_id' AND object_id = OBJECT_ID(N'ops.bank_feed_cursor'))
BEGIN TRY
CREATE INDEX [IX_bank_feed_cursor_bank_profile_id] ON [ops].[bank_feed_cursor] ([bank_profile_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_feed_cursor_bank_profile_id on ops.bank_feed_cursor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_feed_cursor_bank_profile_id_account_number' AND object_id = OBJECT_ID(N'ops.bank_feed_cursor'))
BEGIN TRY
CREATE INDEX [IX_bank_feed_cursor_bank_profile_id_account_number] ON [ops].[bank_feed_cursor] ([bank_profile_id], [account_number]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_feed_cursor_bank_profile_id_account_number on ops.bank_feed_cursor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_feed_cursor_is_paused' AND object_id = OBJECT_ID(N'ops.bank_feed_cursor'))
BEGIN TRY
CREATE INDEX [IX_bank_feed_cursor_is_paused] ON [ops].[bank_feed_cursor] ([is_paused]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_feed_cursor_is_paused on ops.bank_feed_cursor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_feed_cursor_last_poll_at' AND object_id = OBJECT_ID(N'ops.bank_feed_cursor'))
BEGIN TRY
CREATE INDEX [IX_bank_feed_cursor_last_poll_at] ON [ops].[bank_feed_cursor] ([last_poll_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_feed_cursor_last_poll_at on ops.bank_feed_cursor: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_onboarding_cross_integration_events_ApplicationId' AND object_id = OBJECT_ID(N'fabric.bank_onboarding_cross_integration_events'))
BEGIN TRY
CREATE INDEX [IX_bank_onboarding_cross_integration_events_ApplicationId] ON [fabric].[bank_onboarding_cross_integration_events] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_onboarding_cross_integration_events_ApplicationId on fabric.bank_onboarding_cross_integration_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_onboarding_lick_signatures_ApplicationId' AND object_id = OBJECT_ID(N'fabric.bank_onboarding_lick_signatures'))
BEGIN TRY
CREATE INDEX [IX_bank_onboarding_lick_signatures_ApplicationId] ON [fabric].[bank_onboarding_lick_signatures] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_onboarding_lick_signatures_ApplicationId on fabric.bank_onboarding_lick_signatures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_onboarding_orchestration_steps_ApplicationId' AND object_id = OBJECT_ID(N'fabric.bank_onboarding_orchestration_steps'))
BEGIN TRY
CREATE INDEX [IX_bank_onboarding_orchestration_steps_ApplicationId] ON [fabric].[bank_onboarding_orchestration_steps] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_onboarding_orchestration_steps_ApplicationId on fabric.bank_onboarding_orchestration_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_onboarding_uv_checks_ApplicationId' AND object_id = OBJECT_ID(N'fabric.bank_onboarding_uv_checks'))
BEGIN TRY
CREATE INDEX [IX_bank_onboarding_uv_checks_ApplicationId] ON [fabric].[bank_onboarding_uv_checks] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_onboarding_uv_checks_ApplicationId on fabric.bank_onboarding_uv_checks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_onboarding_validation_gates_ApplicationId' AND object_id = OBJECT_ID(N'fabric.bank_onboarding_validation_gates'))
BEGIN TRY
CREATE INDEX [IX_bank_onboarding_validation_gates_ApplicationId] ON [fabric].[bank_onboarding_validation_gates] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_onboarding_validation_gates_ApplicationId on fabric.bank_onboarding_validation_gates: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_profile_bank_code' AND object_id = OBJECT_ID(N'ops.bank_profile'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_bank_profile_bank_code] ON [ops].[bank_profile] ([bank_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_profile_bank_code on ops.bank_profile: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_profile_bank_code_is_active' AND object_id = OBJECT_ID(N'ops.bank_profile'))
BEGIN TRY
CREATE INDEX [IX_bank_profile_bank_code_is_active] ON [ops].[bank_profile] ([bank_code], [is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_profile_bank_code_is_active on ops.bank_profile: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_profile_feed_type' AND object_id = OBJECT_ID(N'ops.bank_profile'))
BEGIN TRY
CREATE INDEX [IX_bank_profile_feed_type] ON [ops].[bank_profile] ([feed_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_profile_feed_type on ops.bank_profile: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_profile_is_active' AND object_id = OBJECT_ID(N'ops.bank_profile'))
BEGIN TRY
CREATE INDEX [IX_bank_profile_is_active] ON [ops].[bank_profile] ([is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_profile_is_active on ops.bank_profile: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_profile_swift_bic' AND object_id = OBJECT_ID(N'ops.bank_profile'))
BEGIN TRY
CREATE INDEX [IX_bank_profile_swift_bic] ON [ops].[bank_profile] ([swift_bic]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_profile_swift_bic on ops.bank_profile: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_BankAccountPairings_VaultId' AND object_id = OBJECT_ID(N'fabric.BankAccountPairings'))
BEGIN TRY
CREATE INDEX [IX_BankAccountPairings_VaultId] ON [fabric].[BankAccountPairings] ([VaultId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_BankAccountPairings_VaultId on fabric.BankAccountPairings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_account_number' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_account_number] ON [fabric].[beneficiaries] ([account_number]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_account_number on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_aml_status' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_aml_status] ON [fabric].[beneficiaries] ([aml_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_aml_status on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_beneficiary_id' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_beneficiaries_beneficiary_id] ON [fabric].[beneficiaries] ([beneficiary_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_beneficiary_id on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_beneficiary_name' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_beneficiary_name] ON [fabric].[beneficiaries] ([beneficiary_name]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_beneficiary_name on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_country_code' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_country_code] ON [fabric].[beneficiaries] ([country_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_country_code on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_created_at' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_created_at] ON [fabric].[beneficiaries] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_created_at on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_iban' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_iban] ON [fabric].[beneficiaries] ([iban]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_iban on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_is_active' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_is_active] ON [fabric].[beneficiaries] ([is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_is_active on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_kore_id' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_kore_id] ON [fabric].[beneficiaries] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_kore_id on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_kyc_status' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_kyc_status] ON [fabric].[beneficiaries] ([kyc_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_kyc_status on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_swift_code' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_swift_code] ON [fabric].[beneficiaries] ([swift_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_swift_code on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficiaries_vault_id' AND object_id = OBJECT_ID(N'fabric.beneficiaries'))
BEGIN TRY
CREATE INDEX [IX_beneficiaries_vault_id] ON [fabric].[beneficiaries] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_beneficiaries_vault_id on fabric.beneficiaries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_BlackscreenAttestations_KoreId' AND object_id = OBJECT_ID(N'fabric.BlackscreenAttestations'))
BEGIN TRY
CREATE INDEX [IX_BlackscreenAttestations_KoreId] ON [fabric].[BlackscreenAttestations] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_BlackscreenAttestations_KoreId on fabric.BlackscreenAttestations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_BlackscreenAttestations_RegisteredAt' AND object_id = OBJECT_ID(N'fabric.BlackscreenAttestations'))
BEGIN TRY
CREATE INDEX [IX_BlackscreenAttestations_RegisteredAt] ON [fabric].[BlackscreenAttestations] ([RegisteredAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_BlackscreenAttestations_RegisteredAt on fabric.BlackscreenAttestations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_BlackscreenAttestations_Uetr' AND object_id = OBJECT_ID(N'fabric.BlackscreenAttestations'))
BEGIN TRY
CREATE INDEX [IX_BlackscreenAttestations_Uetr] ON [fabric].[BlackscreenAttestations] ([Uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_BlackscreenAttestations_Uetr on fabric.BlackscreenAttestations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_beneficiary' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE INDEX [IX_bond_records_beneficiary] ON [fabric].[bond_records] ([beneficiary]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_beneficiary on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_beneficiary_status' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE INDEX [IX_bond_records_beneficiary_status] ON [fabric].[bond_records] ([beneficiary], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_beneficiary_status on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_bond_id' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_bond_records_bond_id] ON [fabric].[bond_records] ([bond_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_bond_id on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_bond_type' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE INDEX [IX_bond_records_bond_type] ON [fabric].[bond_records] ([bond_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_bond_type on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_counterparty' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE INDEX [IX_bond_records_counterparty] ON [fabric].[bond_records] ([counterparty]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_counterparty on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_is_active' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE INDEX [IX_bond_records_is_active] ON [fabric].[bond_records] ([is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_is_active on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_maturity_date' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE INDEX [IX_bond_records_maturity_date] ON [fabric].[bond_records] ([maturity_date]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_maturity_date on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_status' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE INDEX [IX_bond_records_status] ON [fabric].[bond_records] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_status on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_status_is_active' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE INDEX [IX_bond_records_status_is_active] ON [fabric].[bond_records] ([status], [is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_status_is_active on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bond_records_vault_id' AND object_id = OBJECT_ID(N'fabric.bond_records'))
BEGIN TRY
CREATE INDEX [IX_bond_records_vault_id] ON [fabric].[bond_records] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bond_records_vault_id on fabric.bond_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_classification' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE INDEX [IX_canonical_payment_classification] ON [railsync].[canonical_payment] ([classification]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_classification on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_corridor' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE INDEX [IX_canonical_payment_corridor] ON [railsync].[canonical_payment] ([corridor]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_corridor on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_created_at' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE INDEX [IX_canonical_payment_created_at] ON [railsync].[canonical_payment] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_created_at on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_direction' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE INDEX [IX_canonical_payment_direction] ON [railsync].[canonical_payment] ([direction]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_direction on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_economic_finality' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE INDEX [IX_canonical_payment_economic_finality] ON [railsync].[canonical_payment] ([economic_finality]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_economic_finality on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_finality_state' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE INDEX [IX_canonical_payment_finality_state] ON [railsync].[canonical_payment] ([finality_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_finality_state on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_kore_id' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_canonical_payment_kore_id] ON [railsync].[canonical_payment] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_kore_id on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_rail_sync_state' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE INDEX [IX_canonical_payment_rail_sync_state] ON [railsync].[canonical_payment] ([rail_sync_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_rail_sync_state on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_uetr' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE INDEX [IX_canonical_payment_uetr] ON [railsync].[canonical_payment] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_uetr on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_canonical_payment_value_date_expected' AND object_id = OBJECT_ID(N'railsync.canonical_payment'))
BEGIN TRY
CREATE INDEX [IX_canonical_payment_value_date_expected] ON [railsync].[canonical_payment] ([value_date_expected]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_canonical_payment_value_date_expected on railsync.canonical_payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_actor_id' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_actor_id] ON [card_issuance].[card_issuance_audit_events] ([actor_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_actor_id on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_correlation_id' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_correlation_id] ON [card_issuance].[card_issuance_audit_events] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_correlation_id on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_created_at' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_created_at] ON [card_issuance].[card_issuance_audit_events] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_created_at on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_event_id' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_card_issuance_audit_events_event_id] ON [card_issuance].[card_issuance_audit_events] ([event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_event_id on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_event_type' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_event_type] ON [card_issuance].[card_issuance_audit_events] ([event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_event_type on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_event_type_created_at' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_event_type_created_at] ON [card_issuance].[card_issuance_audit_events] ([event_type], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_event_type_created_at on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_idempotency_key' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_idempotency_key] ON [card_issuance].[card_issuance_audit_events] ([idempotency_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_idempotency_key on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_issued_card_id' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_issued_card_id] ON [card_issuance].[card_issuance_audit_events] ([issued_card_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_issued_card_id on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_issued_card_id_event_type' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_issued_card_id_event_type] ON [card_issuance].[card_issuance_audit_events] ([issued_card_id], [event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_issued_card_id_event_type on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_program_code' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_program_code] ON [card_issuance].[card_issuance_audit_events] ([program_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_program_code on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_program_code_event_type' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_program_code_event_type] ON [card_issuance].[card_issuance_audit_events] ([program_code], [event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_program_code_event_type on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_subject_id' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_subject_id] ON [card_issuance].[card_issuance_audit_events] ([subject_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_subject_id on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_subject_type' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_subject_type] ON [card_issuance].[card_issuance_audit_events] ([subject_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_subject_type on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_subject_type_subject_id' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_subject_type_subject_id] ON [card_issuance].[card_issuance_audit_events] ([subject_type], [subject_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_subject_type_subject_id on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_subject_type_subject_id_created_at' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_subject_type_subject_id_created_at] ON [card_issuance].[card_issuance_audit_events] ([subject_type], [subject_id], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_subject_type_subject_id_created_at on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_vault_id' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_vault_id] ON [card_issuance].[card_issuance_audit_events] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_vault_id on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_issuance_audit_events_vault_id_event_type' AND object_id = OBJECT_ID(N'card_issuance.card_issuance_audit_events'))
BEGIN TRY
CREATE INDEX [IX_card_issuance_audit_events_vault_id_event_type] ON [card_issuance].[card_issuance_audit_events] ([vault_id], [event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_issuance_audit_events_vault_id_event_type on card_issuance.card_issuance_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_batches_batch_ref' AND object_id = OBJECT_ID(N'card_issuance.card_stock_batches'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_card_stock_batches_batch_ref] ON [card_issuance].[card_stock_batches] ([batch_ref]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_batches_batch_ref on card_issuance.card_stock_batches: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_batches_created_at' AND object_id = OBJECT_ID(N'card_issuance.card_stock_batches'))
BEGIN TRY
CREATE INDEX [IX_card_stock_batches_created_at] ON [card_issuance].[card_stock_batches] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_batches_created_at on card_issuance.card_stock_batches: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_batches_product_tier' AND object_id = OBJECT_ID(N'card_issuance.card_stock_batches'))
BEGIN TRY
CREATE INDEX [IX_card_stock_batches_product_tier] ON [card_issuance].[card_stock_batches] ([product_tier]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_batches_product_tier on card_issuance.card_stock_batches: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_batches_program_code' AND object_id = OBJECT_ID(N'card_issuance.card_stock_batches'))
BEGIN TRY
CREATE INDEX [IX_card_stock_batches_program_code] ON [card_issuance].[card_stock_batches] ([program_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_batches_program_code on card_issuance.card_stock_batches: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_batches_program_code_status' AND object_id = OBJECT_ID(N'card_issuance.card_stock_batches'))
BEGIN TRY
CREATE INDEX [IX_card_stock_batches_program_code_status] ON [card_issuance].[card_stock_batches] ([program_code], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_batches_program_code_status on card_issuance.card_stock_batches: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_batches_scheme' AND object_id = OBJECT_ID(N'card_issuance.card_stock_batches'))
BEGIN TRY
CREATE INDEX [IX_card_stock_batches_scheme] ON [card_issuance].[card_stock_batches] ([scheme]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_batches_scheme on card_issuance.card_stock_batches: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_batches_scheme_product_tier_status' AND object_id = OBJECT_ID(N'card_issuance.card_stock_batches'))
BEGIN TRY
CREATE INDEX [IX_card_stock_batches_scheme_product_tier_status] ON [card_issuance].[card_stock_batches] ([scheme], [product_tier], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_batches_scheme_product_tier_status on card_issuance.card_stock_batches: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_batches_status' AND object_id = OBJECT_ID(N'card_issuance.card_stock_batches'))
BEGIN TRY
CREATE INDEX [IX_card_stock_batches_status] ON [card_issuance].[card_stock_batches] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_batches_status on card_issuance.card_stock_batches: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_batches_supplier' AND object_id = OBJECT_ID(N'card_issuance.card_stock_batches'))
BEGIN TRY
CREATE INDEX [IX_card_stock_batches_supplier] ON [card_issuance].[card_stock_batches] ([supplier]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_batches_supplier on card_issuance.card_stock_batches: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_items_batch_id' AND object_id = OBJECT_ID(N'card_issuance.card_stock_items'))
BEGIN TRY
CREATE INDEX [IX_card_stock_items_batch_id] ON [card_issuance].[card_stock_items] ([batch_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_items_batch_id on card_issuance.card_stock_items: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_items_batch_id_status' AND object_id = OBJECT_ID(N'card_issuance.card_stock_items'))
BEGIN TRY
CREATE INDEX [IX_card_stock_items_batch_id_status] ON [card_issuance].[card_stock_items] ([batch_id], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_items_batch_id_status on card_issuance.card_stock_items: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_items_chip_uid' AND object_id = OBJECT_ID(N'card_issuance.card_stock_items'))
BEGIN TRY
CREATE INDEX [IX_card_stock_items_chip_uid] ON [card_issuance].[card_stock_items] ([chip_uid]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_items_chip_uid on card_issuance.card_stock_items: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_items_created_at' AND object_id = OBJECT_ID(N'card_issuance.card_stock_items'))
BEGIN TRY
CREATE INDEX [IX_card_stock_items_created_at] ON [card_issuance].[card_stock_items] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_items_created_at on card_issuance.card_stock_items: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_items_issued_card_id' AND object_id = OBJECT_ID(N'card_issuance.card_stock_items'))
BEGIN TRY
CREATE INDEX [IX_card_stock_items_issued_card_id] ON [card_issuance].[card_stock_items] ([issued_card_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_items_issued_card_id on card_issuance.card_stock_items: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_items_physical_serial_ref' AND object_id = OBJECT_ID(N'card_issuance.card_stock_items'))
BEGIN TRY
CREATE INDEX [IX_card_stock_items_physical_serial_ref] ON [card_issuance].[card_stock_items] ([physical_serial_ref]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_items_physical_serial_ref on card_issuance.card_stock_items: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_items_reserved_for_tenant_id' AND object_id = OBJECT_ID(N'card_issuance.card_stock_items'))
BEGIN TRY
CREATE INDEX [IX_card_stock_items_reserved_for_tenant_id] ON [card_issuance].[card_stock_items] ([reserved_for_tenant_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_items_reserved_for_tenant_id on card_issuance.card_stock_items: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_items_status' AND object_id = OBJECT_ID(N'card_issuance.card_stock_items'))
BEGIN TRY
CREATE INDEX [IX_card_stock_items_status] ON [card_issuance].[card_stock_items] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_items_status on card_issuance.card_stock_items: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_card_stock_items_status_reserved_for_tenant_id' AND object_id = OBJECT_ID(N'card_issuance.card_stock_items'))
BEGIN TRY
CREATE INDEX [IX_card_stock_items_status_reserved_for_tenant_id] ON [card_issuance].[card_stock_items] ([status], [reserved_for_tenant_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_card_stock_items_status_reserved_for_tenant_id on card_issuance.card_stock_items: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardRecords_CardNumberHash' AND object_id = OBJECT_ID(N'fabric.CardRecords'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_CardRecords_CardNumberHash] ON [fabric].[CardRecords] ([CardNumberHash]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardRecords_CardNumberHash on fabric.CardRecords: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardRecords_VaultId' AND object_id = OBJECT_ID(N'fabric.CardRecords'))
BEGIN TRY
CREATE INDEX [IX_CardRecords_VaultId] ON [fabric].[CardRecords] ([VaultId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardRecords_VaultId on fabric.CardRecords: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardTransactions_CardId' AND object_id = OBJECT_ID(N'fabric.CardTransactions'))
BEGIN TRY
CREATE INDEX [IX_CardTransactions_CardId] ON [fabric].[CardTransactions] ([CardId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardTransactions_CardId on fabric.CardTransactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardTransactions_CreatedAt' AND object_id = OBJECT_ID(N'fabric.CardTransactions'))
BEGIN TRY
CREATE INDEX [IX_CardTransactions_CreatedAt] ON [fabric].[CardTransactions] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardTransactions_CreatedAt on fabric.CardTransactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardTransactions_SettlementId' AND object_id = OBJECT_ID(N'fabric.CardTransactions'))
BEGIN TRY
CREATE INDEX [IX_CardTransactions_SettlementId] ON [fabric].[CardTransactions] ([SettlementId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardTransactions_SettlementId on fabric.CardTransactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardTransactions_TransactionStatus' AND object_id = OBJECT_ID(N'fabric.CardTransactions'))
BEGIN TRY
CREATE INDEX [IX_CardTransactions_TransactionStatus] ON [fabric].[CardTransactions] ([TransactionStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardTransactions_TransactionStatus on fabric.CardTransactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardTransactions_VaultId' AND object_id = OBJECT_ID(N'fabric.CardTransactions'))
BEGIN TRY
CREATE INDEX [IX_CardTransactions_VaultId] ON [fabric].[CardTransactions] ([VaultId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardTransactions_VaultId on fabric.CardTransactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardVaultPairings_CardId' AND object_id = OBJECT_ID(N'fabric.CardVaultPairings'))
BEGIN TRY
CREATE INDEX [IX_CardVaultPairings_CardId] ON [fabric].[CardVaultPairings] ([CardId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardVaultPairings_CardId on fabric.CardVaultPairings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardVaultPairings_CardId_VaultId' AND object_id = OBJECT_ID(N'fabric.CardVaultPairings'))
BEGIN TRY
CREATE INDEX [IX_CardVaultPairings_CardId_VaultId] ON [fabric].[CardVaultPairings] ([CardId], [VaultId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardVaultPairings_CardId_VaultId on fabric.CardVaultPairings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CardVaultPairings_VaultId' AND object_id = OBJECT_ID(N'fabric.CardVaultPairings'))
BEGIN TRY
CREATE INDEX [IX_CardVaultPairings_VaultId] ON [fabric].[CardVaultPairings] ([VaultId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_CardVaultPairings_VaultId on fabric.CardVaultPairings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cis_biometrics_registration_number' AND object_id = OBJECT_ID(N'fabric.cis_biometrics'))
BEGIN TRY
CREATE INDEX [IX_cis_biometrics_registration_number] ON [fabric].[cis_biometrics] ([registration_number]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_cis_biometrics_registration_number on fabric.cis_biometrics: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cis_documents_registration_number' AND object_id = OBJECT_ID(N'fabric.cis_documents'))
BEGIN TRY
CREATE INDEX [IX_cis_documents_registration_number] ON [fabric].[cis_documents] ([registration_number]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_cis_documents_registration_number on fabric.cis_documents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cis_officers_registration_number' AND object_id = OBJECT_ID(N'fabric.cis_officers'))
BEGIN TRY
CREATE INDEX [IX_cis_officers_registration_number] ON [fabric].[cis_officers] ([registration_number]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_cis_officers_registration_number on fabric.cis_officers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_config_map_entries_Status' AND object_id = OBJECT_ID(N'fabric.config_map_entries'))
BEGIN TRY
CREATE INDEX [IX_config_map_entries_Status] ON [fabric].[config_map_entries] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_config_map_entries_Status on fabric.config_map_entries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_config_map_entries_TenantId' AND object_id = OBJECT_ID(N'fabric.config_map_entries'))
BEGIN TRY
CREATE INDEX [IX_config_map_entries_TenantId] ON [fabric].[config_map_entries] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_config_map_entries_TenantId on fabric.config_map_entries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_config_map_entries_TenantId_ConfigType_ConfigKey' AND object_id = OBJECT_ID(N'fabric.config_map_entries'))
BEGIN TRY
CREATE INDEX [IX_config_map_entries_TenantId_ConfigType_ConfigKey] ON [fabric].[config_map_entries] ([TenantId], [ConfigType], [ConfigKey]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_config_map_entries_TenantId_ConfigType_ConfigKey on fabric.config_map_entries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_convergence_obligations_ack_event_id' AND object_id = OBJECT_ID(N'invariants.convergence_obligations'))
BEGIN TRY
CREATE INDEX [IX_convergence_obligations_ack_event_id] ON [invariants].[convergence_obligations] ([ack_event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_convergence_obligations_ack_event_id on invariants.convergence_obligations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_convergence_obligations_obligation_id' AND object_id = OBJECT_ID(N'invariants.convergence_obligations'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_convergence_obligations_obligation_id] ON [invariants].[convergence_obligations] ([obligation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_convergence_obligations_obligation_id on invariants.convergence_obligations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_convergence_obligations_sla_deadline' AND object_id = OBJECT_ID(N'invariants.convergence_obligations'))
BEGIN TRY
CREATE INDEX [IX_convergence_obligations_sla_deadline] ON [invariants].[convergence_obligations] ([sla_deadline]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_convergence_obligations_sla_deadline on invariants.convergence_obligations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_convergence_obligations_status' AND object_id = OBJECT_ID(N'invariants.convergence_obligations'))
BEGIN TRY
CREATE INDEX [IX_convergence_obligations_status] ON [invariants].[convergence_obligations] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_convergence_obligations_status on invariants.convergence_obligations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_balances_wallet_id_symbol' AND object_id = OBJECT_ID(N'fabric.crypto_balances'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_crypto_balances_wallet_id_symbol] ON [fabric].[crypto_balances] ([wallet_id], [symbol]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_balances_wallet_id_symbol on fabric.crypto_balances: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_deposit_addresses_address' AND object_id = OBJECT_ID(N'fabric.crypto_deposit_addresses'))
BEGIN TRY
CREATE INDEX [IX_crypto_deposit_addresses_address] ON [fabric].[crypto_deposit_addresses] ([address]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_deposit_addresses_address on fabric.crypto_deposit_addresses: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_deposit_addresses_wallet_id' AND object_id = OBJECT_ID(N'fabric.crypto_deposit_addresses'))
BEGIN TRY
CREATE INDEX [IX_crypto_deposit_addresses_wallet_id] ON [fabric].[crypto_deposit_addresses] ([wallet_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_deposit_addresses_wallet_id on fabric.crypto_deposit_addresses: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_deposit_addresses_wallet_id_network' AND object_id = OBJECT_ID(N'fabric.crypto_deposit_addresses'))
BEGIN TRY
CREATE INDEX [IX_crypto_deposit_addresses_wallet_id_network] ON [fabric].[crypto_deposit_addresses] ([wallet_id], [network]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_deposit_addresses_wallet_id_network on fabric.crypto_deposit_addresses: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_exchange_quotes_quote_id' AND object_id = OBJECT_ID(N'fabric.crypto_exchange_quotes'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_crypto_exchange_quotes_quote_id] ON [fabric].[crypto_exchange_quotes] ([quote_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_exchange_quotes_quote_id on fabric.crypto_exchange_quotes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_exchange_quotes_status' AND object_id = OBJECT_ID(N'fabric.crypto_exchange_quotes'))
BEGIN TRY
CREATE INDEX [IX_crypto_exchange_quotes_status] ON [fabric].[crypto_exchange_quotes] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_exchange_quotes_status on fabric.crypto_exchange_quotes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_staking_records_staking_id' AND object_id = OBJECT_ID(N'fabric.crypto_staking_records'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_crypto_staking_records_staking_id] ON [fabric].[crypto_staking_records] ([staking_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_staking_records_staking_id on fabric.crypto_staking_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_staking_records_status' AND object_id = OBJECT_ID(N'fabric.crypto_staking_records'))
BEGIN TRY
CREATE INDEX [IX_crypto_staking_records_status] ON [fabric].[crypto_staking_records] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_staking_records_status on fabric.crypto_staking_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_staking_records_wallet_id' AND object_id = OBJECT_ID(N'fabric.crypto_staking_records'))
BEGIN TRY
CREATE INDEX [IX_crypto_staking_records_wallet_id] ON [fabric].[crypto_staking_records] ([wallet_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_staking_records_wallet_id on fabric.crypto_staking_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_transactions_created_at' AND object_id = OBJECT_ID(N'fabric.crypto_transactions'))
BEGIN TRY
CREATE INDEX [IX_crypto_transactions_created_at] ON [fabric].[crypto_transactions] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_transactions_created_at on fabric.crypto_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_transactions_status' AND object_id = OBJECT_ID(N'fabric.crypto_transactions'))
BEGIN TRY
CREATE INDEX [IX_crypto_transactions_status] ON [fabric].[crypto_transactions] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_transactions_status on fabric.crypto_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_transactions_transaction_id' AND object_id = OBJECT_ID(N'fabric.crypto_transactions'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_crypto_transactions_transaction_id] ON [fabric].[crypto_transactions] ([transaction_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_transactions_transaction_id on fabric.crypto_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_transactions_tx_hash' AND object_id = OBJECT_ID(N'fabric.crypto_transactions'))
BEGIN TRY
CREATE INDEX [IX_crypto_transactions_tx_hash] ON [fabric].[crypto_transactions] ([tx_hash]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_transactions_tx_hash on fabric.crypto_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_transactions_wallet_id' AND object_id = OBJECT_ID(N'fabric.crypto_transactions'))
BEGIN TRY
CREATE INDEX [IX_crypto_transactions_wallet_id] ON [fabric].[crypto_transactions] ([wallet_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_transactions_wallet_id on fabric.crypto_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_wallets_status' AND object_id = OBJECT_ID(N'fabric.crypto_wallets'))
BEGIN TRY
CREATE INDEX [IX_crypto_wallets_status] ON [fabric].[crypto_wallets] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_wallets_status on fabric.crypto_wallets: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_wallets_user_id' AND object_id = OBJECT_ID(N'fabric.crypto_wallets'))
BEGIN TRY
CREATE INDEX [IX_crypto_wallets_user_id] ON [fabric].[crypto_wallets] ([user_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_wallets_user_id on fabric.crypto_wallets: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_wallets_vault_id' AND object_id = OBJECT_ID(N'fabric.crypto_wallets'))
BEGIN TRY
CREATE INDEX [IX_crypto_wallets_vault_id] ON [fabric].[crypto_wallets] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_wallets_vault_id on fabric.crypto_wallets: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_crypto_wallets_wallet_id' AND object_id = OBJECT_ID(N'fabric.crypto_wallets'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_crypto_wallets_wallet_id] ON [fabric].[crypto_wallets] ([wallet_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_crypto_wallets_wallet_id on fabric.crypto_wallets: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_application_audit_events_ApplicationId' AND object_id = OBJECT_ID(N'fabric.entity_application_audit_events'))
BEGIN TRY
CREATE INDEX [IX_entity_application_audit_events_ApplicationId] ON [fabric].[entity_application_audit_events] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_application_audit_events_ApplicationId on fabric.entity_application_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_application_documents_ApplicationId' AND object_id = OBJECT_ID(N'fabric.entity_application_documents'))
BEGIN TRY
CREATE INDEX [IX_entity_application_documents_ApplicationId] ON [fabric].[entity_application_documents] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_application_documents_ApplicationId on fabric.entity_application_documents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_application_state_transitions_ApplicationId' AND object_id = OBJECT_ID(N'fabric.entity_application_state_transitions'))
BEGIN TRY
CREATE INDEX [IX_entity_application_state_transitions_ApplicationId] ON [fabric].[entity_application_state_transitions] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_application_state_transitions_ApplicationId on fabric.entity_application_state_transitions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_compliance_mappings_EntityId' AND object_id = OBJECT_ID(N'fabric.entity_compliance_mappings'))
BEGIN TRY
CREATE INDEX [IX_entity_compliance_mappings_EntityId] ON [fabric].[entity_compliance_mappings] ([EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_compliance_mappings_EntityId on fabric.entity_compliance_mappings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_config_versions_EntityId' AND object_id = OBJECT_ID(N'fabric.entity_config_versions'))
BEGIN TRY
CREATE INDEX [IX_entity_config_versions_EntityId] ON [fabric].[entity_config_versions] ([EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_config_versions_EntityId on fabric.entity_config_versions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_credentials_EntityId' AND object_id = OBJECT_ID(N'fabric.entity_credentials'))
BEGIN TRY
CREATE INDEX [IX_entity_credentials_EntityId] ON [fabric].[entity_credentials] ([EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_credentials_EntityId on fabric.entity_credentials: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_governance_policies_EntityId' AND object_id = OBJECT_ID(N'fabric.entity_governance_policies'))
BEGIN TRY
CREATE INDEX [IX_entity_governance_policies_EntityId] ON [fabric].[entity_governance_policies] ([EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_governance_policies_EntityId on fabric.entity_governance_policies: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_integrations_EntityId' AND object_id = OBJECT_ID(N'fabric.entity_integrations'))
BEGIN TRY
CREATE INDEX [IX_entity_integrations_EntityId] ON [fabric].[entity_integrations] ([EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_integrations_EntityId on fabric.entity_integrations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_risk_assessments_EntityId' AND object_id = OBJECT_ID(N'fabric.entity_risk_assessments'))
BEGIN TRY
CREATE INDEX [IX_entity_risk_assessments_EntityId] ON [fabric].[entity_risk_assessments] ([EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_risk_assessments_EntityId on fabric.entity_risk_assessments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_entity_verification_results_ApplicationId' AND object_id = OBJECT_ID(N'fabric.entity_verification_results'))
BEGIN TRY
CREATE INDEX [IX_entity_verification_results_ApplicationId] ON [fabric].[entity_verification_results] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_entity_verification_results_ApplicationId on fabric.entity_verification_results: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_action' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE INDEX [IX_escalation_event_action] ON [dashboard].[escalation_event] ([action]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_action on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_action_outcome' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE INDEX [IX_escalation_event_action_outcome] ON [dashboard].[escalation_event] ([action], [outcome]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_action_outcome on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_created_at' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE INDEX [IX_escalation_event_created_at] ON [dashboard].[escalation_event] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_created_at on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_event_id' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_escalation_event_event_id] ON [dashboard].[escalation_event] ([event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_event_id on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_kore_id' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE INDEX [IX_escalation_event_kore_id] ON [dashboard].[escalation_event] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_kore_id on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_kore_id_timestamp' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE INDEX [IX_escalation_event_kore_id_timestamp] ON [dashboard].[escalation_event] ([kore_id], [timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_kore_id_timestamp on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_outcome' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE INDEX [IX_escalation_event_outcome] ON [dashboard].[escalation_event] ([outcome]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_outcome on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_tier' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE INDEX [IX_escalation_event_tier] ON [dashboard].[escalation_event] ([tier]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_tier on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_tier_timestamp' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE INDEX [IX_escalation_event_tier_timestamp] ON [dashboard].[escalation_event] ([tier], [timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_tier_timestamp on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_event_timestamp' AND object_id = OBJECT_ID(N'dashboard.escalation_event'))
BEGIN TRY
CREATE INDEX [IX_escalation_event_timestamp] ON [dashboard].[escalation_event] ([timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_event_timestamp on dashboard.escalation_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_bank_code' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_bank_code] ON [ops].[escalation_record] ([bank_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_bank_code on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_case_id' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_case_id] ON [ops].[escalation_record] ([case_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_case_id on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_correlation_id' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_correlation_id] ON [ops].[escalation_record] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_correlation_id on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_escalated_at' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_escalated_at] ON [ops].[escalation_record] ([escalated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_escalated_at on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_escalation_category' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_escalation_category] ON [ops].[escalation_record] ([escalation_category]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_escalation_category on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_escalation_id' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_escalation_record_escalation_id] ON [ops].[escalation_record] ([escalation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_escalation_id on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_escalation_type' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_escalation_type] ON [ops].[escalation_record] ([escalation_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_escalation_type on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_escalation_type_escalated_at' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_escalation_type_escalated_at] ON [ops].[escalation_record] ([escalation_type], [escalated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_escalation_type_escalated_at on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_kore_id' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_kore_id] ON [ops].[escalation_record] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_kore_id on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_new_level' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_new_level] ON [ops].[escalation_record] ([new_level]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_new_level on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_new_level_resolved' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_new_level_resolved] ON [ops].[escalation_record] ([new_level], [resolved]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_new_level_resolved on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_provider_id' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_provider_id] ON [ops].[escalation_record] ([provider_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_provider_id on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_resolved' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_resolved] ON [ops].[escalation_record] ([resolved]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_resolved on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_resolved_escalated_at' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_resolved_escalated_at] ON [ops].[escalation_record] ([resolved], [escalated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_resolved_escalated_at on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_sla_breached' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_sla_breached] ON [ops].[escalation_record] ([sla_breached]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_sla_breached on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_escalation_record_txn_state_id' AND object_id = OBJECT_ID(N'ops.escalation_record'))
BEGIN TRY
CREATE INDEX [IX_escalation_record_txn_state_id] ON [ops].[escalation_record] ([txn_state_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_escalation_record_txn_state_id on ops.escalation_record: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_dedupe_dedupe_hash' AND object_id = OBJECT_ID(N'ops.event_dedupe'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_event_dedupe_dedupe_hash] ON [ops].[event_dedupe] ([dedupe_hash]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_dedupe_dedupe_hash on ops.event_dedupe: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_dedupe_event_id' AND object_id = OBJECT_ID(N'ops.event_dedupe'))
BEGIN TRY
CREATE INDEX [IX_event_dedupe_event_id] ON [ops].[event_dedupe] ([event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_dedupe_event_id on ops.event_dedupe: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_dedupe_event_type_kore_id_correlation_id' AND object_id = OBJECT_ID(N'ops.event_dedupe'))
BEGIN TRY
CREATE INDEX [IX_event_dedupe_event_type_kore_id_correlation_id] ON [ops].[event_dedupe] ([event_type], [kore_id], [correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_dedupe_event_type_kore_id_correlation_id on ops.event_dedupe: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_dedupe_expires_at' AND object_id = OBJECT_ID(N'ops.event_dedupe'))
BEGIN TRY
CREATE INDEX [IX_event_dedupe_expires_at] ON [ops].[event_dedupe] ([expires_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_dedupe_expires_at on ops.event_dedupe: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_dedupe_first_seen_at' AND object_id = OBJECT_ID(N'ops.event_dedupe'))
BEGIN TRY
CREATE INDEX [IX_event_dedupe_first_seen_at] ON [ops].[event_dedupe] ([first_seen_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_dedupe_first_seen_at on ops.event_dedupe: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_dedupe_idempotency_key' AND object_id = OBJECT_ID(N'ops.event_dedupe'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_event_dedupe_idempotency_key] ON [ops].[event_dedupe] ([idempotency_key]) WHERE [idempotency_key] IS NOT NULL;
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_dedupe_idempotency_key on ops.event_dedupe: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_correlation_id' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_correlation_id] ON [ops].[event_inbox] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_correlation_id on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_dead_lettered' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_dead_lettered] ON [ops].[event_inbox] ([dead_lettered]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_dead_lettered on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_event_id' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_event_inbox_event_id] ON [ops].[event_inbox] ([event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_event_id on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_event_type' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_event_type] ON [ops].[event_inbox] ([event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_event_type on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_event_type_kore_id' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_event_type_kore_id] ON [ops].[event_inbox] ([event_type], [kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_event_type_kore_id on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_idempotency_key' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_idempotency_key] ON [ops].[event_inbox] ([idempotency_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_idempotency_key on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_kore_id' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_kore_id] ON [ops].[event_inbox] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_kore_id on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_kore_id_received_at' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_kore_id_received_at] ON [ops].[event_inbox] ([kore_id], [received_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_kore_id_received_at on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_next_retry_at' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_next_retry_at] ON [ops].[event_inbox] ([next_retry_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_next_retry_at on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_processed_at' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_processed_at] ON [ops].[event_inbox] ([processed_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_processed_at on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_received_at' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_received_at] ON [ops].[event_inbox] ([received_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_received_at on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_status' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_status] ON [ops].[event_inbox] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_status on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_event_inbox_status_next_retry_at' AND object_id = OBJECT_ID(N'ops.event_inbox'))
BEGIN TRY
CREATE INDEX [IX_event_inbox_status_next_retry_at] ON [ops].[event_inbox] ([status], [next_retry_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_event_inbox_status_next_retry_at on ops.event_inbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_bundle_bundle_type' AND object_id = OBJECT_ID(N'railsync.evidence_bundle'))
BEGIN TRY
CREATE INDEX [IX_evidence_bundle_bundle_type] ON [railsync].[evidence_bundle] ([bundle_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_bundle_bundle_type on railsync.evidence_bundle: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_bundle_created_at' AND object_id = OBJECT_ID(N'railsync.evidence_bundle'))
BEGIN TRY
CREATE INDEX [IX_evidence_bundle_created_at] ON [railsync].[evidence_bundle] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_bundle_created_at on railsync.evidence_bundle: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_bundle_exported_for_audit' AND object_id = OBJECT_ID(N'railsync.evidence_bundle'))
BEGIN TRY
CREATE INDEX [IX_evidence_bundle_exported_for_audit] ON [railsync].[evidence_bundle] ([exported_for_audit]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_bundle_exported_for_audit on railsync.evidence_bundle: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_bundle_exported_for_regulator' AND object_id = OBJECT_ID(N'railsync.evidence_bundle'))
BEGIN TRY
CREATE INDEX [IX_evidence_bundle_exported_for_regulator] ON [railsync].[evidence_bundle] ([exported_for_regulator]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_bundle_exported_for_regulator on railsync.evidence_bundle: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_bundle_payment_id' AND object_id = OBJECT_ID(N'railsync.evidence_bundle'))
BEGIN TRY
CREATE INDEX [IX_evidence_bundle_payment_id] ON [railsync].[evidence_bundle] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_bundle_payment_id on railsync.evidence_bundle: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_blockchain_anchor_tx' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_blockchain_anchor_tx] ON [ops].[evidence_pack] ([blockchain_anchor_tx]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_blockchain_anchor_tx on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_case_id' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_case_id] ON [ops].[evidence_pack] ([case_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_case_id on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_correlation_id' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_correlation_id] ON [ops].[evidence_pack] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_correlation_id on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_created_at' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_created_at] ON [ops].[evidence_pack] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_created_at on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_evidence_pack_id' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_evidence_pack_evidence_pack_id] ON [ops].[evidence_pack] ([evidence_pack_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_evidence_pack_id on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_expires_at' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_expires_at] ON [ops].[evidence_pack] ([expires_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_expires_at on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_freeze_id' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_freeze_id] ON [ops].[evidence_pack] ([freeze_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_freeze_id on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_kore_id' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_kore_id] ON [ops].[evidence_pack] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_kore_id on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_legal_hold' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_legal_hold] ON [ops].[evidence_pack] ([legal_hold]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_legal_hold on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_mismatch_id' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_mismatch_id] ON [ops].[evidence_pack] ([mismatch_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_mismatch_id on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_pack_hash' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_pack_hash] ON [ops].[evidence_pack] ([pack_hash]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_pack_hash on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_pack_type' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_pack_type] ON [ops].[evidence_pack] ([pack_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_pack_type on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_pack_type_created_at' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_pack_type_created_at] ON [ops].[evidence_pack] ([pack_type], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_pack_type_created_at on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_pack_transaction_id' AND object_id = OBJECT_ID(N'ops.evidence_pack'))
BEGIN TRY
CREATE INDEX [IX_evidence_pack_transaction_id] ON [ops].[evidence_pack] ([transaction_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_evidence_pack_transaction_id on ops.evidence_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_external_event_event_time_raw' AND object_id = OBJECT_ID(N'railsync.external_event'))
BEGIN TRY
CREATE INDEX [IX_external_event_event_time_raw] ON [railsync].[external_event] ([event_time_raw]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_external_event_event_time_raw on railsync.external_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_external_event_event_type' AND object_id = OBJECT_ID(N'railsync.external_event'))
BEGIN TRY
CREATE INDEX [IX_external_event_event_type] ON [railsync].[external_event] ([event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_external_event_event_type on railsync.external_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_external_event_idempotency_key' AND object_id = OBJECT_ID(N'railsync.external_event'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_external_event_idempotency_key] ON [railsync].[external_event] ([idempotency_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_external_event_idempotency_key on railsync.external_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_external_event_processed' AND object_id = OBJECT_ID(N'railsync.external_event'))
BEGIN TRY
CREATE INDEX [IX_external_event_processed] ON [railsync].[external_event] ([processed]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_external_event_processed on railsync.external_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_external_event_received_at' AND object_id = OBJECT_ID(N'railsync.external_event'))
BEGIN TRY
CREATE INDEX [IX_external_event_received_at] ON [railsync].[external_event] ([received_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_external_event_received_at on railsync.external_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_external_event_source' AND object_id = OBJECT_ID(N'railsync.external_event'))
BEGIN TRY
CREATE INDEX [IX_external_event_source] ON [railsync].[external_event] ([source]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_external_event_source on railsync.external_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_external_event_source_event_type' AND object_id = OBJECT_ID(N'railsync.external_event'))
BEGIN TRY
CREATE INDEX [IX_external_event_source_event_type] ON [railsync].[external_event] ([source], [event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_external_event_source_event_type on railsync.external_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_external_event_source_received_at' AND object_id = OBJECT_ID(N'railsync.external_event'))
BEGIN TRY
CREATE INDEX [IX_external_event_source_received_at] ON [railsync].[external_event] ([source], [received_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_external_event_source_received_at on railsync.external_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_crypto_relay_withdrawals_created_at' AND object_id = OBJECT_ID(N'fabric.fabric_crypto_relay_withdrawals'))
BEGIN TRY
CREATE INDEX [IX_fabric_crypto_relay_withdrawals_created_at] ON [fabric].[fabric_crypto_relay_withdrawals] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_crypto_relay_withdrawals_created_at on fabric.fabric_crypto_relay_withdrawals: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_crypto_relay_withdrawals_idempotency_key' AND object_id = OBJECT_ID(N'fabric.fabric_crypto_relay_withdrawals'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_crypto_relay_withdrawals_idempotency_key] ON [fabric].[fabric_crypto_relay_withdrawals] ([idempotency_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_crypto_relay_withdrawals_idempotency_key on fabric.fabric_crypto_relay_withdrawals: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_crypto_relay_withdrawals_tx_hash' AND object_id = OBJECT_ID(N'fabric.fabric_crypto_relay_withdrawals'))
BEGIN TRY
CREATE INDEX [IX_fabric_crypto_relay_withdrawals_tx_hash] ON [fabric].[fabric_crypto_relay_withdrawals] ([tx_hash]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_crypto_relay_withdrawals_tx_hash on fabric.fabric_crypto_relay_withdrawals: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_institution_topologies_external_trust_status_fabric_ledger_status' AND object_id = OBJECT_ID(N'fabric.fabric_institution_topologies'))
BEGIN TRY
CREATE INDEX [IX_fabric_institution_topologies_external_trust_status_fabric_ledger_status] ON [fabric].[fabric_institution_topologies] ([external_trust_status], [fabric_ledger_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_institution_topologies_external_trust_status_fabric_ledger_status on fabric.fabric_institution_topologies: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_institution_topologies_institution_key' AND object_id = OBJECT_ID(N'fabric.fabric_institution_topologies'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_institution_topologies_institution_key] ON [fabric].[fabric_institution_topologies] ([institution_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_institution_topologies_institution_key on fabric.fabric_institution_topologies: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_audit_entries_audit_id' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_audit_entries'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_ledger_audit_entries_audit_id] ON [fabric].[fabric_ledger_audit_entries] ([audit_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_audit_entries_audit_id on fabric.fabric_ledger_audit_entries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_audit_entries_idempotency_key' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_audit_entries'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_ledger_audit_entries_idempotency_key] ON [fabric].[fabric_ledger_audit_entries] ([idempotency_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_audit_entries_idempotency_key on fabric.fabric_ledger_audit_entries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_audit_entries_resource_type_resource_id_created_at' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_audit_entries'))
BEGIN TRY
CREATE INDEX [IX_fabric_ledger_audit_entries_resource_type_resource_id_created_at] ON [fabric].[fabric_ledger_audit_entries] ([resource_type], [resource_id], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_audit_entries_resource_type_resource_id_created_at on fabric.fabric_ledger_audit_entries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_entries_account_id_created_at' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_entries'))
BEGIN TRY
CREATE INDEX [IX_fabric_ledger_entries_account_id_created_at] ON [fabric].[fabric_ledger_entries] ([account_id], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_entries_account_id_created_at on fabric.fabric_ledger_entries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_entries_entry_id' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_entries'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_ledger_entries_entry_id] ON [fabric].[fabric_ledger_entries] ([entry_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_entries_entry_id on fabric.fabric_ledger_entries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_entries_idempotency_key' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_entries'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_ledger_entries_idempotency_key] ON [fabric].[fabric_ledger_entries] ([idempotency_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_entries_idempotency_key on fabric.fabric_ledger_entries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_reconciliations_idempotency_key' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_reconciliations'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_ledger_reconciliations_idempotency_key] ON [fabric].[fabric_ledger_reconciliations] ([idempotency_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_reconciliations_idempotency_key on fabric.fabric_ledger_reconciliations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_reconciliations_reconciliation_id' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_reconciliations'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_ledger_reconciliations_reconciliation_id] ON [fabric].[fabric_ledger_reconciliations] ([reconciliation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_reconciliations_reconciliation_id on fabric.fabric_ledger_reconciliations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_reconciliations_status_started_at' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_reconciliations'))
BEGIN TRY
CREATE INDEX [IX_fabric_ledger_reconciliations_status_started_at] ON [fabric].[fabric_ledger_reconciliations] ([status], [started_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_reconciliations_status_started_at on fabric.fabric_ledger_reconciliations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_transactions_idempotency_key' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_transactions'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_ledger_transactions_idempotency_key] ON [fabric].[fabric_ledger_transactions] ([idempotency_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_transactions_idempotency_key on fabric.fabric_ledger_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_transactions_log_id' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_transactions'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_fabric_ledger_transactions_log_id] ON [fabric].[fabric_ledger_transactions] ([log_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_transactions_log_id on fabric.fabric_ledger_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_fabric_ledger_transactions_transaction_id_created_at' AND object_id = OBJECT_ID(N'fabric.fabric_ledger_transactions'))
BEGIN TRY
CREATE INDEX [IX_fabric_ledger_transactions_transaction_id_created_at] ON [fabric].[fabric_ledger_transactions] ([transaction_id], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_fabric_ledger_transactions_transaction_id_created_at on fabric.fabric_ledger_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_regulator_pack_bank_swift' AND object_id = OBJECT_ID(N'treasury.forensic_regulator_pack'))
BEGIN TRY
CREATE INDEX [IX_forensic_regulator_pack_bank_swift] ON [treasury].[forensic_regulator_pack] ([bank_swift]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_forensic_regulator_pack_bank_swift on treasury.forensic_regulator_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_regulator_pack_generated_at' AND object_id = OBJECT_ID(N'treasury.forensic_regulator_pack'))
BEGIN TRY
CREATE INDEX [IX_forensic_regulator_pack_generated_at] ON [treasury].[forensic_regulator_pack] ([generated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_forensic_regulator_pack_generated_at on treasury.forensic_regulator_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_regulator_pack_kore_id' AND object_id = OBJECT_ID(N'treasury.forensic_regulator_pack'))
BEGIN TRY
CREATE INDEX [IX_forensic_regulator_pack_kore_id] ON [treasury].[forensic_regulator_pack] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_forensic_regulator_pack_kore_id on treasury.forensic_regulator_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_regulator_pack_ledger_truth_event_id' AND object_id = OBJECT_ID(N'treasury.forensic_regulator_pack'))
BEGIN TRY
CREATE INDEX [IX_forensic_regulator_pack_ledger_truth_event_id] ON [treasury].[forensic_regulator_pack] ([ledger_truth_event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_forensic_regulator_pack_ledger_truth_event_id on treasury.forensic_regulator_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_regulator_pack_pack_status' AND object_id = OBJECT_ID(N'treasury.forensic_regulator_pack'))
BEGIN TRY
CREATE INDEX [IX_forensic_regulator_pack_pack_status] ON [treasury].[forensic_regulator_pack] ([pack_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_forensic_regulator_pack_pack_status on treasury.forensic_regulator_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_regulator_pack_pack_type' AND object_id = OBJECT_ID(N'treasury.forensic_regulator_pack'))
BEGIN TRY
CREATE INDEX [IX_forensic_regulator_pack_pack_type] ON [treasury].[forensic_regulator_pack] ([pack_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_forensic_regulator_pack_pack_type on treasury.forensic_regulator_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_regulator_pack_sentinel_action_id' AND object_id = OBJECT_ID(N'treasury.forensic_regulator_pack'))
BEGIN TRY
CREATE INDEX [IX_forensic_regulator_pack_sentinel_action_id] ON [treasury].[forensic_regulator_pack] ([sentinel_action_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_forensic_regulator_pack_sentinel_action_id on treasury.forensic_regulator_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_regulator_pack_shadow_ledger_mapping_id' AND object_id = OBJECT_ID(N'treasury.forensic_regulator_pack'))
BEGIN TRY
CREATE INDEX [IX_forensic_regulator_pack_shadow_ledger_mapping_id] ON [treasury].[forensic_regulator_pack] ([shadow_ledger_mapping_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_forensic_regulator_pack_shadow_ledger_mapping_id on treasury.forensic_regulator_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_regulator_pack_target_regulator' AND object_id = OBJECT_ID(N'treasury.forensic_regulator_pack'))
BEGIN TRY
CREATE INDEX [IX_forensic_regulator_pack_target_regulator] ON [treasury].[forensic_regulator_pack] ([target_regulator]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_forensic_regulator_pack_target_regulator on treasury.forensic_regulator_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_foundational_invariants_category' AND object_id = OBJECT_ID(N'invariants.foundational_invariants'))
BEGIN TRY
CREATE INDEX [IX_foundational_invariants_category] ON [invariants].[foundational_invariants] ([category]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_foundational_invariants_category on invariants.foundational_invariants: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_foundational_invariants_enforcement_level' AND object_id = OBJECT_ID(N'invariants.foundational_invariants'))
BEGIN TRY
CREATE INDEX [IX_foundational_invariants_enforcement_level] ON [invariants].[foundational_invariants] ([enforcement_level]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_foundational_invariants_enforcement_level on invariants.foundational_invariants: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_foundational_invariants_invariant_code' AND object_id = OBJECT_ID(N'invariants.foundational_invariants'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_foundational_invariants_invariant_code] ON [invariants].[foundational_invariants] ([invariant_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_foundational_invariants_invariant_code on invariants.foundational_invariants: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_foundational_invariants_is_active' AND object_id = OBJECT_ID(N'invariants.foundational_invariants'))
BEGIN TRY
CREATE INDEX [IX_foundational_invariants_is_active] ON [invariants].[foundational_invariants] ([is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_foundational_invariants_is_active on invariants.foundational_invariants: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_idempotency_key_event_type' AND object_id = OBJECT_ID(N'railsync.idempotency_key'))
BEGIN TRY
CREATE INDEX [IX_idempotency_key_event_type] ON [railsync].[idempotency_key] ([event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_idempotency_key_event_type on railsync.idempotency_key: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_idempotency_key_first_seen_at' AND object_id = OBJECT_ID(N'railsync.idempotency_key'))
BEGIN TRY
CREATE INDEX [IX_idempotency_key_first_seen_at] ON [railsync].[idempotency_key] ([first_seen_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_idempotency_key_first_seen_at on railsync.idempotency_key: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_idempotency_key_idempotency_key' AND object_id = OBJECT_ID(N'railsync.idempotency_key'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_idempotency_key_idempotency_key] ON [railsync].[idempotency_key] ([idempotency_key]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_idempotency_key_idempotency_key on railsync.idempotency_key: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_idempotency_key_source' AND object_id = OBJECT_ID(N'railsync.idempotency_key'))
BEGIN TRY
CREATE INDEX [IX_idempotency_key_source] ON [railsync].[idempotency_key] ([source]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_idempotency_key_source on railsync.idempotency_key: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_idempotency_key_source_event_type' AND object_id = OBJECT_ID(N'railsync.idempotency_key'))
BEGIN TRY
CREATE INDEX [IX_idempotency_key_source_event_type] ON [railsync].[idempotency_key] ([source], [event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_idempotency_key_source_event_type on railsync.idempotency_key: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_invariant_violations_invariant_id' AND object_id = OBJECT_ID(N'invariants.invariant_violations'))
BEGIN TRY
CREATE INDEX [IX_invariant_violations_invariant_id] ON [invariants].[invariant_violations] ([invariant_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_invariant_violations_invariant_id on invariants.invariant_violations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_invariant_violations_is_resolved' AND object_id = OBJECT_ID(N'invariants.invariant_violations'))
BEGIN TRY
CREATE INDEX [IX_invariant_violations_is_resolved] ON [invariants].[invariant_violations] ([is_resolved]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_invariant_violations_is_resolved on invariants.invariant_violations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_invariant_violations_severity' AND object_id = OBJECT_ID(N'invariants.invariant_violations'))
BEGIN TRY
CREATE INDEX [IX_invariant_violations_severity] ON [invariants].[invariant_violations] ([severity]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_invariant_violations_severity on invariants.invariant_violations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_invariant_violations_violated_at' AND object_id = OBJECT_ID(N'invariants.invariant_violations'))
BEGIN TRY
CREATE INDEX [IX_invariant_violations_violated_at] ON [invariants].[invariant_violations] ([violated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_invariant_violations_violated_at on invariants.invariant_violations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_activated_at' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_activated_at] ON [card_issuance].[issued_cards] ([activated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_activated_at on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_activation_status' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_activation_status] ON [card_issuance].[issued_cards] ([activation_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_activation_status on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_card_stock_item_id' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_card_stock_item_id] ON [card_issuance].[issued_cards] ([card_stock_item_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_card_stock_item_id on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_card_type' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_card_type] ON [card_issuance].[issued_cards] ([card_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_card_type on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_cardholder_kore_id' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_cardholder_kore_id] ON [card_issuance].[issued_cards] ([cardholder_kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_cardholder_kore_id on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_cardholder_kore_id_lifecycle_status' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_cardholder_kore_id_lifecycle_status] ON [card_issuance].[issued_cards] ([cardholder_kore_id], [lifecycle_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_cardholder_kore_id_lifecycle_status on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_created_at' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_created_at] ON [card_issuance].[issued_cards] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_created_at on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_external_card_id' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_issued_cards_external_card_id] ON [card_issuance].[issued_cards] ([external_card_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_external_card_id on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_lifecycle_status' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_lifecycle_status] ON [card_issuance].[issued_cards] ([lifecycle_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_lifecycle_status on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_lifecycle_status_activation_status' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_lifecycle_status_activation_status] ON [card_issuance].[issued_cards] ([lifecycle_status], [activation_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_lifecycle_status_activation_status on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_limits_profile_id' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_limits_profile_id] ON [card_issuance].[issued_cards] ([limits_profile_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_limits_profile_id on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_masked_pan' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_masked_pan] ON [card_issuance].[issued_cards] ([masked_pan]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_masked_pan on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_mirror_group_id' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_mirror_group_id] ON [card_issuance].[issued_cards] ([mirror_group_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_mirror_group_id on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_processor_card_ref' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_processor_card_ref] ON [card_issuance].[issued_cards] ([processor_card_ref]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_processor_card_ref on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_product_tier' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_product_tier] ON [card_issuance].[issued_cards] ([product_tier]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_product_tier on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_program_code' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_program_code] ON [card_issuance].[issued_cards] ([program_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_program_code on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_program_code_lifecycle_status' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_program_code_lifecycle_status] ON [card_issuance].[issued_cards] ([program_code], [lifecycle_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_program_code_lifecycle_status on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_replacement_for_card_id' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_replacement_for_card_id] ON [card_issuance].[issued_cards] ([replacement_for_card_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_replacement_for_card_id on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_scheme' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_scheme] ON [card_issuance].[issued_cards] ([scheme]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_scheme on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_issued_cards_scheme_product_tier_lifecycle_status' AND object_id = OBJECT_ID(N'card_issuance.issued_cards'))
BEGIN TRY
CREATE INDEX [IX_issued_cards_scheme_product_tier_lifecycle_status] ON [card_issuance].[issued_cards] ([scheme], [product_tier], [lifecycle_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_issued_cards_scheme_product_tier_lifecycle_status on card_issuance.issued_cards: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_anchor_status' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_anchor_status] ON [fabric].[kore_id_anchors] ([anchor_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_anchor_status on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_beneficiary_id' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_beneficiary_id] ON [fabric].[kore_id_anchors] ([beneficiary_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_beneficiary_id on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_created_at' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_created_at] ON [fabric].[kore_id_anchors] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_created_at on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_iso20022_msg_id' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_iso20022_msg_id] ON [fabric].[kore_id_anchors] ([iso20022_msg_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_iso20022_msg_id on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_kore_id' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_kore_id] ON [fabric].[kore_id_anchors] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_kore_id on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_kore_id_vault_id' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_kore_id_vault_id] ON [fabric].[kore_id_anchors] ([kore_id], [vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_kore_id_vault_id on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_ledger_account_id' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_ledger_account_id] ON [fabric].[kore_id_anchors] ([ledger_account_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_ledger_account_id on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_mt103_reference' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_mt103_reference] ON [fabric].[kore_id_anchors] ([mt103_reference]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_mt103_reference on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_payment_id' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_payment_id] ON [fabric].[kore_id_anchors] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_payment_id on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_uetr' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_uetr] ON [fabric].[kore_id_anchors] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_uetr on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_uetr_kore_id' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_uetr_kore_id] ON [fabric].[kore_id_anchors] ([uetr], [kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_uetr_kore_id on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_kore_id_anchors_vault_id' AND object_id = OBJECT_ID(N'fabric.kore_id_anchors'))
BEGIN TRY
CREATE INDEX [IX_kore_id_anchors_vault_id] ON [fabric].[kore_id_anchors] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_kore_id_anchors_vault_id on fabric.kore_id_anchors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_archive_category' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_archive_category] ON [fabric].[krpt_archive] ([archive_category]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_archive_category on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_archive_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_krpt_archive_archive_id] ON [fabric].[krpt_archive] ([archive_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_archive_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_archived_at' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_archived_at] ON [fabric].[krpt_archive] ([archived_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_archived_at on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_cleanup_job_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_cleanup_job_id] ON [fabric].[krpt_archive] ([cleanup_job_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_cleanup_job_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_environment_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_environment_id] ON [fabric].[krpt_archive] ([environment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_environment_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_event_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_event_id] ON [fabric].[krpt_archive] ([event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_event_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_original_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_original_id] ON [fabric].[krpt_archive] ([original_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_original_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_original_record_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_original_record_id] ON [fabric].[krpt_archive] ([original_record_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_original_record_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_queue_item_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_queue_item_id] ON [fabric].[krpt_archive] ([queue_item_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_queue_item_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_record_type' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_record_type] ON [fabric].[krpt_archive] ([record_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_record_type on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_record_type_archived_at' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_record_type_archived_at] ON [fabric].[krpt_archive] ([record_type], [archived_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_record_type_archived_at on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_sentinel_operator_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_sentinel_operator_id] ON [fabric].[krpt_archive] ([sentinel_operator_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_sentinel_operator_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_trigger_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_trigger_id] ON [fabric].[krpt_archive] ([trigger_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_trigger_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_archive_vault_id' AND object_id = OBJECT_ID(N'fabric.krpt_archive'))
BEGIN TRY
CREATE INDEX [IX_krpt_archive_vault_id] ON [fabric].[krpt_archive] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_archive_vault_id on fabric.krpt_archive: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_created_at' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_created_at] ON [fabric].[krpt_events] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_created_at on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_environment_id' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_environment_id] ON [fabric].[krpt_events] ([environment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_environment_id on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_event_id' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_krpt_events_event_id] ON [fabric].[krpt_events] ([event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_event_id on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_event_type' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_event_type] ON [fabric].[krpt_events] ([event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_event_type on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_incident_id' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_incident_id] ON [fabric].[krpt_events] ([incident_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_incident_id on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_is_archived' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_is_archived] ON [fabric].[krpt_events] ([is_archived]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_is_archived on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_is_archived_raised_at_utc' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_is_archived_raised_at_utc] ON [fabric].[krpt_events] ([is_archived], [raised_at_utc]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_is_archived_raised_at_utc on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_raised_at_utc' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_raised_at_utc] ON [fabric].[krpt_events] ([raised_at_utc]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_raised_at_utc on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_sentinel_operator_id' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_sentinel_operator_id] ON [fabric].[krpt_events] ([sentinel_operator_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_sentinel_operator_id on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_status' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_status] ON [fabric].[krpt_events] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_status on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_trigger_id' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_trigger_id] ON [fabric].[krpt_events] ([trigger_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_trigger_id on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_trigger_id_status' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_trigger_id_status] ON [fabric].[krpt_events] ([trigger_id], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_trigger_id_status on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_events_vault_id' AND object_id = OBJECT_ID(N'fabric.krpt_events'))
BEGIN TRY
CREATE INDEX [IX_krpt_events_vault_id] ON [fabric].[krpt_events] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_events_vault_id on fabric.krpt_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_action_type' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_action_type] ON [fabric].[krpt_queue] ([action_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_action_type on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_created_at' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_created_at] ON [fabric].[krpt_queue] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_created_at on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_environment_id' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_environment_id] ON [fabric].[krpt_queue] ([environment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_environment_id on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_event_id' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_event_id] ON [fabric].[krpt_queue] ([event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_event_id on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_is_archived' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_is_archived] ON [fabric].[krpt_queue] ([is_archived]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_is_archived on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_is_archived_status' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_is_archived_status] ON [fabric].[krpt_queue] ([is_archived], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_is_archived_status on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_priority' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_priority] ON [fabric].[krpt_queue] ([priority]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_priority on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_queue_item_id' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_krpt_queue_queue_item_id] ON [fabric].[krpt_queue] ([queue_item_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_queue_item_id on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_scheduled_at' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_scheduled_at] ON [fabric].[krpt_queue] ([scheduled_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_scheduled_at on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_sentinel_operator_id' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_sentinel_operator_id] ON [fabric].[krpt_queue] ([sentinel_operator_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_sentinel_operator_id on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_status' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_status] ON [fabric].[krpt_queue] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_status on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_status_priority_scheduled_at' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_status_priority_scheduled_at] ON [fabric].[krpt_queue] ([status], [priority], [scheduled_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_status_priority_scheduled_at on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_trigger_id' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_trigger_id] ON [fabric].[krpt_queue] ([trigger_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_trigger_id on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_queue_vault_id' AND object_id = OBJECT_ID(N'fabric.krpt_queue'))
BEGIN TRY
CREATE INDEX [IX_krpt_queue_vault_id] ON [fabric].[krpt_queue] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_queue_vault_id on fabric.krpt_queue: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_created_at' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_created_at] ON [fabric].[krpt_triggers] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_created_at on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_environment_id' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_environment_id] ON [fabric].[krpt_triggers] ([environment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_environment_id on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_incident_id' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_incident_id] ON [fabric].[krpt_triggers] ([incident_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_incident_id on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_is_active' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_is_active] ON [fabric].[krpt_triggers] ([is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_is_active on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_is_active_is_archived' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_is_active_is_archived] ON [fabric].[krpt_triggers] ([is_active], [is_archived]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_is_active_is_archived on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_is_archived' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_is_archived] ON [fabric].[krpt_triggers] ([is_archived]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_is_archived on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_name' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_name] ON [fabric].[krpt_triggers] ([name]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_name on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_sentinel_operator_id' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_sentinel_operator_id] ON [fabric].[krpt_triggers] ([sentinel_operator_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_sentinel_operator_id on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_trigger_id' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_krpt_triggers_trigger_id] ON [fabric].[krpt_triggers] ([trigger_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_trigger_id on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_trigger_type' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_trigger_type] ON [fabric].[krpt_triggers] ([trigger_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_trigger_type on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_vault_id' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_vault_id] ON [fabric].[krpt_triggers] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_vault_id on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_krpt_triggers_vault_id_is_active' AND object_id = OBJECT_ID(N'fabric.krpt_triggers'))
BEGIN TRY
CREATE INDEX [IX_krpt_triggers_vault_id_is_active] ON [fabric].[krpt_triggers] ([vault_id], [is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_krpt_triggers_vault_id_is_active on fabric.krpt_triggers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ledger_truth_event_bank_swift_ack_status' AND object_id = OBJECT_ID(N'treasury.ledger_truth_event'))
BEGIN TRY
CREATE INDEX [IX_ledger_truth_event_bank_swift_ack_status] ON [treasury].[ledger_truth_event] ([bank_swift], [ack_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ledger_truth_event_bank_swift_ack_status on treasury.ledger_truth_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ledger_truth_event_kore_id' AND object_id = OBJECT_ID(N'treasury.ledger_truth_event'))
BEGIN TRY
CREATE INDEX [IX_ledger_truth_event_kore_id] ON [treasury].[ledger_truth_event] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ledger_truth_event_kore_id on treasury.ledger_truth_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ledger_truth_event_liability_clock_start' AND object_id = OBJECT_ID(N'treasury.ledger_truth_event'))
BEGIN TRY
CREATE INDEX [IX_ledger_truth_event_liability_clock_start] ON [treasury].[ledger_truth_event] ([liability_clock_start]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ledger_truth_event_liability_clock_start on treasury.ledger_truth_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ledger_truth_event_message_type_received_at' AND object_id = OBJECT_ID(N'treasury.ledger_truth_event'))
BEGIN TRY
CREATE INDEX [IX_ledger_truth_event_message_type_received_at] ON [treasury].[ledger_truth_event] ([message_type], [received_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ledger_truth_event_message_type_received_at on treasury.ledger_truth_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ledger_truth_event_posting_status' AND object_id = OBJECT_ID(N'treasury.ledger_truth_event'))
BEGIN TRY
CREATE INDEX [IX_ledger_truth_event_posting_status] ON [treasury].[ledger_truth_event] ([posting_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ledger_truth_event_posting_status on treasury.ledger_truth_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ledger_truth_event_settlement_reference' AND object_id = OBJECT_ID(N'treasury.ledger_truth_event'))
BEGIN TRY
CREATE INDEX [IX_ledger_truth_event_settlement_reference] ON [treasury].[ledger_truth_event] ([settlement_reference]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ledger_truth_event_settlement_reference on treasury.ledger_truth_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ledger_truth_event_uetr' AND object_id = OBJECT_ID(N'treasury.ledger_truth_event'))
BEGIN TRY
CREATE INDEX [IX_ledger_truth_event_uetr] ON [treasury].[ledger_truth_event] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ledger_truth_event_uetr on treasury.ledger_truth_event: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_limits_profiles_created_at' AND object_id = OBJECT_ID(N'card_issuance.limits_profiles'))
BEGIN TRY
CREATE INDEX [IX_limits_profiles_created_at] ON [card_issuance].[limits_profiles] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_limits_profiles_created_at on card_issuance.limits_profiles: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_limits_profiles_currency' AND object_id = OBJECT_ID(N'card_issuance.limits_profiles'))
BEGIN TRY
CREATE INDEX [IX_limits_profiles_currency] ON [card_issuance].[limits_profiles] ([currency]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_limits_profiles_currency on card_issuance.limits_profiles: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_limits_profiles_is_active' AND object_id = OBJECT_ID(N'card_issuance.limits_profiles'))
BEGIN TRY
CREATE INDEX [IX_limits_profiles_is_active] ON [card_issuance].[limits_profiles] ([is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_limits_profiles_is_active on card_issuance.limits_profiles: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_limits_profiles_is_default' AND object_id = OBJECT_ID(N'card_issuance.limits_profiles'))
BEGIN TRY
CREATE INDEX [IX_limits_profiles_is_default] ON [card_issuance].[limits_profiles] ([is_default]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_limits_profiles_is_default on card_issuance.limits_profiles: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_limits_profiles_profile_name' AND object_id = OBJECT_ID(N'card_issuance.limits_profiles'))
BEGIN TRY
CREATE INDEX [IX_limits_profiles_profile_name] ON [card_issuance].[limits_profiles] ([profile_name]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_limits_profiles_profile_name on card_issuance.limits_profiles: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_limits_profiles_program_code' AND object_id = OBJECT_ID(N'card_issuance.limits_profiles'))
BEGIN TRY
CREATE INDEX [IX_limits_profiles_program_code] ON [card_issuance].[limits_profiles] ([program_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_limits_profiles_program_code on card_issuance.limits_profiles: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_limits_profiles_program_code_is_active' AND object_id = OBJECT_ID(N'card_issuance.limits_profiles'))
BEGIN TRY
CREATE INDEX [IX_limits_profiles_program_code_is_active] ON [card_issuance].[limits_profiles] ([program_code], [is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_limits_profiles_program_code_is_active on card_issuance.limits_profiles: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_limits_profiles_program_code_is_default' AND object_id = OBJECT_ID(N'card_issuance.limits_profiles'))
BEGIN TRY
CREATE INDEX [IX_limits_profiles_program_code_is_default] ON [card_issuance].[limits_profiles] ([program_code], [is_default]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_limits_profiles_program_code_is_default on card_issuance.limits_profiles: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_MigrationNotifications_MigrationId' AND object_id = OBJECT_ID(N'fabric.MigrationNotifications'))
BEGIN TRY
CREATE INDEX [IX_MigrationNotifications_MigrationId] ON [fabric].[MigrationNotifications] ([MigrationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_MigrationNotifications_MigrationId on fabric.MigrationNotifications: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_MigrationNotifications_Status_CreatedAt' AND object_id = OBJECT_ID(N'fabric.MigrationNotifications'))
BEGIN TRY
CREATE INDEX [IX_MigrationNotifications_Status_CreatedAt] ON [fabric].[MigrationNotifications] ([Status], [CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_MigrationNotifications_Status_CreatedAt on fabric.MigrationNotifications: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_module_registrations_ModuleType' AND object_id = OBJECT_ID(N'fabric.module_registrations'))
BEGIN TRY
CREATE INDEX [IX_module_registrations_ModuleType] ON [fabric].[module_registrations] ([ModuleType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_module_registrations_ModuleType on fabric.module_registrations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_module_registrations_Status' AND object_id = OBJECT_ID(N'fabric.module_registrations'))
BEGIN TRY
CREATE INDEX [IX_module_registrations_Status] ON [fabric].[module_registrations] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_module_registrations_Status on fabric.module_registrations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_module_registrations_TenantId' AND object_id = OBJECT_ID(N'fabric.module_registrations'))
BEGIN TRY
CREATE INDEX [IX_module_registrations_TenantId] ON [fabric].[module_registrations] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_module_registrations_TenantId on fabric.module_registrations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_accounts_swift_code' AND object_id = OBJECT_ID(N'fabric.nostro_accounts'))
BEGIN TRY
CREATE INDEX [IX_nostro_accounts_swift_code] ON [fabric].[nostro_accounts] ([swift_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_accounts_swift_code on fabric.nostro_accounts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_accounts_vault_id' AND object_id = OBJECT_ID(N'fabric.nostro_accounts'))
BEGIN TRY
CREATE INDEX [IX_nostro_accounts_vault_id] ON [fabric].[nostro_accounts] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_accounts_vault_id on fabric.nostro_accounts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_accounts_vault_id_currency' AND object_id = OBJECT_ID(N'fabric.nostro_accounts'))
BEGIN TRY
CREATE INDEX [IX_nostro_accounts_vault_id_currency] ON [fabric].[nostro_accounts] ([vault_id], [currency]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_accounts_vault_id_currency on fabric.nostro_accounts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_payment_authorizations_nostro_account_id' AND object_id = OBJECT_ID(N'fabric.nostro_payment_authorizations'))
BEGIN TRY
CREATE INDEX [IX_nostro_payment_authorizations_nostro_account_id] ON [fabric].[nostro_payment_authorizations] ([nostro_account_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_payment_authorizations_nostro_account_id on fabric.nostro_payment_authorizations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_payment_authorizations_vault_id' AND object_id = OBJECT_ID(N'fabric.nostro_payment_authorizations'))
BEGIN TRY
CREATE INDEX [IX_nostro_payment_authorizations_vault_id] ON [fabric].[nostro_payment_authorizations] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_payment_authorizations_vault_id on fabric.nostro_payment_authorizations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_payment_authorizations_vault_id_is_active' AND object_id = OBJECT_ID(N'fabric.nostro_payment_authorizations'))
BEGIN TRY
CREATE INDEX [IX_nostro_payment_authorizations_vault_id_is_active] ON [fabric].[nostro_payment_authorizations] ([vault_id], [is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_payment_authorizations_vault_id_is_active on fabric.nostro_payment_authorizations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_transactions_payment_id' AND object_id = OBJECT_ID(N'fabric.nostro_transactions'))
BEGIN TRY
CREATE INDEX [IX_nostro_transactions_payment_id] ON [fabric].[nostro_transactions] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_transactions_payment_id on fabric.nostro_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_transactions_source_vault_id' AND object_id = OBJECT_ID(N'fabric.nostro_transactions'))
BEGIN TRY
CREATE INDEX [IX_nostro_transactions_source_vault_id] ON [fabric].[nostro_transactions] ([source_vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_transactions_source_vault_id on fabric.nostro_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_transactions_status' AND object_id = OBJECT_ID(N'fabric.nostro_transactions'))
BEGIN TRY
CREATE INDEX [IX_nostro_transactions_status] ON [fabric].[nostro_transactions] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_transactions_status on fabric.nostro_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_transactions_target_nostro_account_id' AND object_id = OBJECT_ID(N'fabric.nostro_transactions'))
BEGIN TRY
CREATE INDEX [IX_nostro_transactions_target_nostro_account_id] ON [fabric].[nostro_transactions] ([target_nostro_account_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_transactions_target_nostro_account_id on fabric.nostro_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_nostro_transactions_uetr' AND object_id = OBJECT_ID(N'fabric.nostro_transactions'))
BEGIN TRY
CREATE INDEX [IX_nostro_transactions_uetr] ON [fabric].[nostro_transactions] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_nostro_transactions_uetr on fabric.nostro_transactions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_approval_request_id' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_approval_request_id] ON [ops].[notification_outbox] ([approval_request_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_approval_request_id on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_case_id' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_case_id] ON [ops].[notification_outbox] ([case_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_case_id on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_channel' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_channel] ON [ops].[notification_outbox] ([channel]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_channel on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_channel_status' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_channel_status] ON [ops].[notification_outbox] ([channel], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_channel_status on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_correlation_id' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_correlation_id] ON [ops].[notification_outbox] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_correlation_id on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_kore_id' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_kore_id] ON [ops].[notification_outbox] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_kore_id on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_next_retry_at' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_next_retry_at] ON [ops].[notification_outbox] ([next_retry_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_next_retry_at on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_notification_id' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_notification_outbox_notification_id] ON [ops].[notification_outbox] ([notification_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_notification_id on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_notification_type' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_notification_type] ON [ops].[notification_outbox] ([notification_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_notification_type on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_priority' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_priority] ON [ops].[notification_outbox] ([priority]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_priority on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_scheduled_at' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_scheduled_at] ON [ops].[notification_outbox] ([scheduled_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_scheduled_at on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_sent_at' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_sent_at] ON [ops].[notification_outbox] ([sent_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_sent_at on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_status' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_status] ON [ops].[notification_outbox] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_status on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_status_next_retry_at' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_status_next_retry_at] ON [ops].[notification_outbox] ([status], [next_retry_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_status_next_retry_at on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notification_outbox_status_scheduled_at' AND object_id = OBJECT_ID(N'ops.notification_outbox'))
BEGIN TRY
CREATE INDEX [IX_notification_outbox_status_scheduled_at] ON [ops].[notification_outbox] ([status], [scheduled_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_notification_outbox_status_scheduled_at on ops.notification_outbox: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_application_audit_events_ApplicationId' AND object_id = OBJECT_ID(N'fabric.partner_application_audit_events'))
BEGIN TRY
CREATE INDEX [IX_partner_application_audit_events_ApplicationId] ON [fabric].[partner_application_audit_events] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_application_audit_events_ApplicationId on fabric.partner_application_audit_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_application_documents_ApplicationId' AND object_id = OBJECT_ID(N'fabric.partner_application_documents'))
BEGIN TRY
CREATE INDEX [IX_partner_application_documents_ApplicationId] ON [fabric].[partner_application_documents] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_application_documents_ApplicationId on fabric.partner_application_documents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_application_state_transitions_ApplicationId' AND object_id = OBJECT_ID(N'fabric.partner_application_state_transitions'))
BEGIN TRY
CREATE INDEX [IX_partner_application_state_transitions_ApplicationId] ON [fabric].[partner_application_state_transitions] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_application_state_transitions_ApplicationId on fabric.partner_application_state_transitions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_compliance_mappings_PartnerId' AND object_id = OBJECT_ID(N'fabric.partner_compliance_mappings'))
BEGIN TRY
CREATE INDEX [IX_partner_compliance_mappings_PartnerId] ON [fabric].[partner_compliance_mappings] ([PartnerId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_compliance_mappings_PartnerId on fabric.partner_compliance_mappings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_credentials_PartnerId' AND object_id = OBJECT_ID(N'fabric.partner_credentials'))
BEGIN TRY
CREATE INDEX [IX_partner_credentials_PartnerId] ON [fabric].[partner_credentials] ([PartnerId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_credentials_PartnerId on fabric.partner_credentials: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_cross_integration_events_ApplicationId' AND object_id = OBJECT_ID(N'fabric.partner_cross_integration_events'))
BEGIN TRY
CREATE INDEX [IX_partner_cross_integration_events_ApplicationId] ON [fabric].[partner_cross_integration_events] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_cross_integration_events_ApplicationId on fabric.partner_cross_integration_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_integrations_PartnerId' AND object_id = OBJECT_ID(N'fabric.partner_integrations'))
BEGIN TRY
CREATE INDEX [IX_partner_integrations_PartnerId] ON [fabric].[partner_integrations] ([PartnerId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_integrations_PartnerId on fabric.partner_integrations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_lick_signatures_ApplicationId' AND object_id = OBJECT_ID(N'fabric.partner_lick_signatures'))
BEGIN TRY
CREATE INDEX [IX_partner_lick_signatures_ApplicationId] ON [fabric].[partner_lick_signatures] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_lick_signatures_ApplicationId on fabric.partner_lick_signatures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_maturity_scores_PartnerId' AND object_id = OBJECT_ID(N'fabric.partner_maturity_scores'))
BEGIN TRY
CREATE INDEX [IX_partner_maturity_scores_PartnerId] ON [fabric].[partner_maturity_scores] ([PartnerId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_maturity_scores_PartnerId on fabric.partner_maturity_scores: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_orchestration_steps_ApplicationId' AND object_id = OBJECT_ID(N'fabric.partner_orchestration_steps'))
BEGIN TRY
CREATE INDEX [IX_partner_orchestration_steps_ApplicationId] ON [fabric].[partner_orchestration_steps] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_orchestration_steps_ApplicationId on fabric.partner_orchestration_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_risk_assessments_PartnerId' AND object_id = OBJECT_ID(N'fabric.partner_risk_assessments'))
BEGIN TRY
CREATE INDEX [IX_partner_risk_assessments_PartnerId] ON [fabric].[partner_risk_assessments] ([PartnerId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_risk_assessments_PartnerId on fabric.partner_risk_assessments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_uv_checks_ApplicationId' AND object_id = OBJECT_ID(N'fabric.partner_uv_checks'))
BEGIN TRY
CREATE INDEX [IX_partner_uv_checks_ApplicationId] ON [fabric].[partner_uv_checks] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_uv_checks_ApplicationId on fabric.partner_uv_checks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_validation_gates_ApplicationId' AND object_id = OBJECT_ID(N'fabric.partner_validation_gates'))
BEGIN TRY
CREATE INDEX [IX_partner_validation_gates_ApplicationId] ON [fabric].[partner_validation_gates] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_validation_gates_ApplicationId on fabric.partner_validation_gates: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_partner_verification_results_ApplicationId' AND object_id = OBJECT_ID(N'fabric.partner_verification_results'))
BEGIN TRY
CREATE INDEX [IX_partner_verification_results_ApplicationId] ON [fabric].[partner_verification_results] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_partner_verification_results_ApplicationId on fabric.partner_verification_results: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_correlation_id' AND object_id = OBJECT_ID(N'settlement.payment'))
BEGIN TRY
CREATE INDEX [IX_payment_correlation_id] ON [settlement].[payment] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_correlation_id on settlement.payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_created_at' AND object_id = OBJECT_ID(N'settlement.payment'))
BEGIN TRY
CREATE INDEX [IX_payment_created_at] ON [settlement].[payment] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_created_at on settlement.payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_current_state' AND object_id = OBJECT_ID(N'settlement.payment'))
BEGIN TRY
CREATE INDEX [IX_payment_current_state] ON [settlement].[payment] ([current_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_current_state on settlement.payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_current_state_is_frozen' AND object_id = OBJECT_ID(N'settlement.payment'))
BEGIN TRY
CREATE INDEX [IX_payment_current_state_is_frozen] ON [settlement].[payment] ([current_state], [is_frozen]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_current_state_is_frozen on settlement.payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_fedwire_ref' AND object_id = OBJECT_ID(N'settlement.payment'))
BEGIN TRY
CREATE INDEX [IX_payment_fedwire_ref] ON [settlement].[payment] ([fedwire_ref]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_fedwire_ref on settlement.payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_is_frozen' AND object_id = OBJECT_ID(N'settlement.payment'))
BEGIN TRY
CREATE INDEX [IX_payment_is_frozen] ON [settlement].[payment] ([is_frozen]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_is_frozen on settlement.payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_kore_id' AND object_id = OBJECT_ID(N'settlement.payment'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_payment_kore_id] ON [settlement].[payment] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_kore_id on settlement.payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_rail_current_state' AND object_id = OBJECT_ID(N'settlement.payment'))
BEGIN TRY
CREATE INDEX [IX_payment_rail_current_state] ON [settlement].[payment] ([rail], [current_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_rail_current_state on settlement.payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_uetr' AND object_id = OBJECT_ID(N'settlement.payment'))
BEGIN TRY
CREATE INDEX [IX_payment_uetr] ON [settlement].[payment] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_uetr on settlement.payment: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_state_transition_at' AND object_id = OBJECT_ID(N'settlement.payment_state_transition'))
BEGIN TRY
CREATE INDEX [IX_payment_state_transition_at] ON [settlement].[payment_state_transition] ([at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_state_transition_at on settlement.payment_state_transition: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_state_transition_correlation_id' AND object_id = OBJECT_ID(N'settlement.payment_state_transition'))
BEGIN TRY
CREATE INDEX [IX_payment_state_transition_correlation_id] ON [settlement].[payment_state_transition] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_state_transition_correlation_id on settlement.payment_state_transition: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_state_transition_from_state_to_state' AND object_id = OBJECT_ID(N'settlement.payment_state_transition'))
BEGIN TRY
CREATE INDEX [IX_payment_state_transition_from_state_to_state] ON [settlement].[payment_state_transition] ([from_state], [to_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_state_transition_from_state_to_state on settlement.payment_state_transition: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_state_transition_payment_id' AND object_id = OBJECT_ID(N'settlement.payment_state_transition'))
BEGIN TRY
CREATE INDEX [IX_payment_state_transition_payment_id] ON [settlement].[payment_state_transition] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_state_transition_payment_id on settlement.payment_state_transition: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_state_transition_payment_id_at' AND object_id = OBJECT_ID(N'settlement.payment_state_transition'))
BEGIN TRY
CREATE INDEX [IX_payment_state_transition_payment_id_at] ON [settlement].[payment_state_transition] ([payment_id], [at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_state_transition_payment_id_at on settlement.payment_state_transition: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_state_transition_to_state' AND object_id = OBJECT_ID(N'settlement.payment_state_transition'))
BEGIN TRY
CREATE INDEX [IX_payment_state_transition_to_state] ON [settlement].[payment_state_transition] ([to_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_state_transition_to_state on settlement.payment_state_transition: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_current_state' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE INDEX [IX_payment_status_view_current_state] ON [settlement].[payment_status_view] ([current_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_current_state on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_current_state_is_frozen' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE INDEX [IX_payment_status_view_current_state_is_frozen] ON [settlement].[payment_status_view] ([current_state], [is_frozen]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_current_state_is_frozen on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_escalation_level' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE INDEX [IX_payment_status_view_escalation_level] ON [settlement].[payment_status_view] ([escalation_level]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_escalation_level on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_is_frozen' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE INDEX [IX_payment_status_view_is_frozen] ON [settlement].[payment_status_view] ([is_frozen]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_is_frozen on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_kore_id' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_payment_status_view_kore_id] ON [settlement].[payment_status_view] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_kore_id on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_last_evidence_at' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE INDEX [IX_payment_status_view_last_evidence_at] ON [settlement].[payment_status_view] ([last_evidence_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_last_evidence_at on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_sla_breached_sla_deadline' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE INDEX [IX_payment_status_view_sla_breached_sla_deadline] ON [settlement].[payment_status_view] ([sla_breached], [sla_deadline]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_sla_breached_sla_deadline on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_sla_deadline' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE INDEX [IX_payment_status_view_sla_deadline] ON [settlement].[payment_status_view] ([sla_deadline]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_sla_deadline on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_uetr' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE INDEX [IX_payment_status_view_uetr] ON [settlement].[payment_status_view] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_uetr on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payment_status_view_visibility_state' AND object_id = OBJECT_ID(N'settlement.payment_status_view'))
BEGIN TRY
CREATE INDEX [IX_payment_status_view_visibility_state] ON [settlement].[payment_status_view] ([visibility_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_payment_status_view_visibility_state on settlement.payment_status_view: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_platform_audit_trail_EntityType_EntityId' AND object_id = OBJECT_ID(N'fabric.platform_audit_trail'))
BEGIN TRY
CREATE INDEX [IX_platform_audit_trail_EntityType_EntityId] ON [fabric].[platform_audit_trail] ([EntityType], [EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_platform_audit_trail_EntityType_EntityId on fabric.platform_audit_trail: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_platform_audit_trail_EventType' AND object_id = OBJECT_ID(N'fabric.platform_audit_trail'))
BEGIN TRY
CREATE INDEX [IX_platform_audit_trail_EventType] ON [fabric].[platform_audit_trail] ([EventType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_platform_audit_trail_EventType on fabric.platform_audit_trail: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_platform_audit_trail_OccurredAt' AND object_id = OBJECT_ID(N'fabric.platform_audit_trail'))
BEGIN TRY
CREATE INDEX [IX_platform_audit_trail_OccurredAt] ON [fabric].[platform_audit_trail] ([OccurredAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_platform_audit_trail_OccurredAt on fabric.platform_audit_trail: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_platform_audit_trail_TenantId' AND object_id = OBJECT_ID(N'fabric.platform_audit_trail'))
BEGIN TRY
CREATE INDEX [IX_platform_audit_trail_TenantId] ON [fabric].[platform_audit_trail] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_platform_audit_trail_TenantId on fabric.platform_audit_trail: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_escalation_created_at' AND object_id = OBJECT_ID(N'settlement.post_settlement_escalation'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_escalation_created_at] ON [settlement].[post_settlement_escalation] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_escalation_created_at on settlement.post_settlement_escalation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_escalation_level' AND object_id = OBJECT_ID(N'settlement.post_settlement_escalation'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_escalation_level] ON [settlement].[post_settlement_escalation] ([level]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_escalation_level on settlement.post_settlement_escalation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_escalation_level_status' AND object_id = OBJECT_ID(N'settlement.post_settlement_escalation'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_escalation_level_status] ON [settlement].[post_settlement_escalation] ([level], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_escalation_level_status on settlement.post_settlement_escalation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_escalation_payment_id' AND object_id = OBJECT_ID(N'settlement.post_settlement_escalation'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_escalation_payment_id] ON [settlement].[post_settlement_escalation] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_escalation_payment_id on settlement.post_settlement_escalation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_escalation_payment_id_status' AND object_id = OBJECT_ID(N'settlement.post_settlement_escalation'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_escalation_payment_id_status] ON [settlement].[post_settlement_escalation] ([payment_id], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_escalation_payment_id_status on settlement.post_settlement_escalation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_escalation_status' AND object_id = OBJECT_ID(N'settlement.post_settlement_escalation'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_escalation_status] ON [settlement].[post_settlement_escalation] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_escalation_status on settlement.post_settlement_escalation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_escalation_trigger_id' AND object_id = OBJECT_ID(N'settlement.post_settlement_escalation'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_escalation_trigger_id] ON [settlement].[post_settlement_escalation] ([trigger_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_escalation_trigger_id on settlement.post_settlement_escalation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_trigger_armed_at' AND object_id = OBJECT_ID(N'settlement.post_settlement_trigger'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_trigger_armed_at] ON [settlement].[post_settlement_trigger] ([armed_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_trigger_armed_at on settlement.post_settlement_trigger: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_trigger_fired_at' AND object_id = OBJECT_ID(N'settlement.post_settlement_trigger'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_trigger_fired_at] ON [settlement].[post_settlement_trigger] ([fired_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_trigger_fired_at on settlement.post_settlement_trigger: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_trigger_payment_id' AND object_id = OBJECT_ID(N'settlement.post_settlement_trigger'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_trigger_payment_id] ON [settlement].[post_settlement_trigger] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_trigger_payment_id on settlement.post_settlement_trigger: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_trigger_payment_id_status' AND object_id = OBJECT_ID(N'settlement.post_settlement_trigger'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_trigger_payment_id_status] ON [settlement].[post_settlement_trigger] ([payment_id], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_trigger_payment_id_status on settlement.post_settlement_trigger: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_trigger_sla_deadline' AND object_id = OBJECT_ID(N'settlement.post_settlement_trigger'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_trigger_sla_deadline] ON [settlement].[post_settlement_trigger] ([sla_deadline]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_trigger_sla_deadline on settlement.post_settlement_trigger: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_trigger_status' AND object_id = OBJECT_ID(N'settlement.post_settlement_trigger'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_trigger_status] ON [settlement].[post_settlement_trigger] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_trigger_status on settlement.post_settlement_trigger: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_trigger_status_trigger_type' AND object_id = OBJECT_ID(N'settlement.post_settlement_trigger'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_trigger_status_trigger_type] ON [settlement].[post_settlement_trigger] ([status], [trigger_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_trigger_status_trigger_type on settlement.post_settlement_trigger: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_post_settlement_trigger_trigger_type' AND object_id = OBJECT_ID(N'settlement.post_settlement_trigger'))
BEGIN TRY
CREATE INDEX [IX_post_settlement_trigger_trigger_type] ON [settlement].[post_settlement_trigger] ([trigger_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_post_settlement_trigger_trigger_type on settlement.post_settlement_trigger: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_posting_visibility_is_customer_visible' AND object_id = OBJECT_ID(N'settlement.posting_visibility'))
BEGIN TRY
CREATE INDEX [IX_posting_visibility_is_customer_visible] ON [settlement].[posting_visibility] ([is_customer_visible]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_posting_visibility_is_customer_visible on settlement.posting_visibility: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_posting_visibility_last_checked_at' AND object_id = OBJECT_ID(N'settlement.posting_visibility'))
BEGIN TRY
CREATE INDEX [IX_posting_visibility_last_checked_at] ON [settlement].[posting_visibility] ([last_checked_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_posting_visibility_last_checked_at on settlement.posting_visibility: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_posting_visibility_payment_id' AND object_id = OBJECT_ID(N'settlement.posting_visibility'))
BEGIN TRY
CREATE INDEX [IX_posting_visibility_payment_id] ON [settlement].[posting_visibility] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_posting_visibility_payment_id on settlement.posting_visibility: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_posting_visibility_payment_id_is_customer_visible' AND object_id = OBJECT_ID(N'settlement.posting_visibility'))
BEGIN TRY
CREATE INDEX [IX_posting_visibility_payment_id_is_customer_visible] ON [settlement].[posting_visibility] ([payment_id], [is_customer_visible]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_posting_visibility_payment_id_is_customer_visible on settlement.posting_visibility: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ProductionUsers_AssociatedVaultId' AND object_id = OBJECT_ID(N'fabric.ProductionUsers'))
BEGIN TRY
CREATE INDEX [IX_ProductionUsers_AssociatedVaultId] ON [fabric].[ProductionUsers] ([AssociatedVaultId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ProductionUsers_AssociatedVaultId on fabric.ProductionUsers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ProductionUsers_SandboxUserId' AND object_id = OBJECT_ID(N'fabric.ProductionUsers'))
BEGIN TRY
CREATE INDEX [IX_ProductionUsers_SandboxUserId] ON [fabric].[ProductionUsers] ([SandboxUserId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ProductionUsers_SandboxUserId on fabric.ProductionUsers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ProductionUsers_Username' AND object_id = OBJECT_ID(N'fabric.ProductionUsers'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_ProductionUsers_Username] ON [fabric].[ProductionUsers] ([Username]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ProductionUsers_Username on fabric.ProductionUsers: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rail_maturity_scores_RailId' AND object_id = OBJECT_ID(N'fabric.rail_maturity_scores'))
BEGIN TRY
CREATE INDEX [IX_rail_maturity_scores_RailId] ON [fabric].[rail_maturity_scores] ([RailId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_rail_maturity_scores_RailId on fabric.rail_maturity_scores: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rail_maturity_scores_TenantId' AND object_id = OBJECT_ID(N'fabric.rail_maturity_scores'))
BEGIN TRY
CREATE INDEX [IX_rail_maturity_scores_TenantId] ON [fabric].[rail_maturity_scores] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_rail_maturity_scores_TenantId on fabric.rail_maturity_scores: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rail_maturity_scores_TenantId_RailId_ScoredAt' AND object_id = OBJECT_ID(N'fabric.rail_maturity_scores'))
BEGIN TRY
CREATE INDEX [IX_rail_maturity_scores_TenantId_RailId_ScoredAt] ON [fabric].[rail_maturity_scores] ([TenantId], [RailId], [ScoredAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_rail_maturity_scores_TenantId_RailId_ScoredAt on fabric.rail_maturity_scores: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rail_provisions_RailType' AND object_id = OBJECT_ID(N'fabric.rail_provisions'))
BEGIN TRY
CREATE INDEX [IX_rail_provisions_RailType] ON [fabric].[rail_provisions] ([RailType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_rail_provisions_RailType on fabric.rail_provisions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rail_provisions_Status' AND object_id = OBJECT_ID(N'fabric.rail_provisions'))
BEGIN TRY
CREATE INDEX [IX_rail_provisions_Status] ON [fabric].[rail_provisions] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_rail_provisions_Status on fabric.rail_provisions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rail_provisions_TenantId' AND object_id = OBJECT_ID(N'fabric.rail_provisions'))
BEGIN TRY
CREATE INDEX [IX_rail_provisions_TenantId] ON [fabric].[rail_provisions] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_rail_provisions_TenantId on fabric.rail_provisions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_age_bucket' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_age_bucket] ON [railsync].[reconciliation_break] ([age_bucket]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_age_bucket on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_break_type' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_break_type] ON [railsync].[reconciliation_break] ([break_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_break_type on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_opened_at' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_opened_at] ON [railsync].[reconciliation_break] ([opened_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_opened_at on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_owner_queue' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_owner_queue] ON [railsync].[reconciliation_break] ([owner_queue]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_owner_queue on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_owner_queue_status' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_owner_queue_status] ON [railsync].[reconciliation_break] ([owner_queue], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_owner_queue_status on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_payment_id' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_payment_id] ON [railsync].[reconciliation_break] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_payment_id on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_severity' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_severity] ON [railsync].[reconciliation_break] ([severity]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_severity on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_sla_deadline' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_sla_deadline] ON [railsync].[reconciliation_break] ([sla_deadline]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_sla_deadline on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_status' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_status] ON [railsync].[reconciliation_break] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_status on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_status_severity' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_status_severity] ON [railsync].[reconciliation_break] ([status], [severity]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_status_severity on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reconciliation_break_status_sla_deadline' AND object_id = OBJECT_ID(N'railsync.reconciliation_break'))
BEGIN TRY
CREATE INDEX [IX_reconciliation_break_status_sla_deadline] ON [railsync].[reconciliation_break] ([status], [sla_deadline]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reconciliation_break_status_sla_deadline on railsync.reconciliation_break: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_report_artifacts_SubscriptionId' AND object_id = OBJECT_ID(N'fabric.report_artifacts'))
BEGIN TRY
CREATE INDEX [IX_report_artifacts_SubscriptionId] ON [fabric].[report_artifacts] ([SubscriptionId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_report_artifacts_SubscriptionId on fabric.report_artifacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_report_artifacts_TenantId' AND object_id = OBJECT_ID(N'fabric.report_artifacts'))
BEGIN TRY
CREATE INDEX [IX_report_artifacts_TenantId] ON [fabric].[report_artifacts] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_report_artifacts_TenantId on fabric.report_artifacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_report_subscriptions_ReportType' AND object_id = OBJECT_ID(N'fabric.report_subscriptions'))
BEGIN TRY
CREATE INDEX [IX_report_subscriptions_ReportType] ON [fabric].[report_subscriptions] ([ReportType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_report_subscriptions_ReportType on fabric.report_subscriptions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_report_subscriptions_Status' AND object_id = OBJECT_ID(N'fabric.report_subscriptions'))
BEGIN TRY
CREATE INDEX [IX_report_subscriptions_Status] ON [fabric].[report_subscriptions] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_report_subscriptions_Status on fabric.report_subscriptions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_report_subscriptions_TenantId' AND object_id = OBJECT_ID(N'fabric.report_subscriptions'))
BEGIN TRY
CREATE INDEX [IX_report_subscriptions_TenantId] ON [fabric].[report_subscriptions] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_report_subscriptions_TenantId on fabric.report_subscriptions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reversal_break_id' AND object_id = OBJECT_ID(N'railsync.reversal'))
BEGIN TRY
CREATE INDEX [IX_reversal_break_id] ON [railsync].[reversal] ([break_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reversal_break_id on railsync.reversal: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reversal_created_at' AND object_id = OBJECT_ID(N'railsync.reversal'))
BEGIN TRY
CREATE INDEX [IX_reversal_created_at] ON [railsync].[reversal] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reversal_created_at on railsync.reversal: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reversal_original_payment_id' AND object_id = OBJECT_ID(N'railsync.reversal'))
BEGIN TRY
CREATE INDEX [IX_reversal_original_payment_id] ON [railsync].[reversal] ([original_payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reversal_original_payment_id on railsync.reversal: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reversal_recovery_confirmed' AND object_id = OBJECT_ID(N'railsync.reversal'))
BEGIN TRY
CREATE INDEX [IX_reversal_recovery_confirmed] ON [railsync].[reversal] ([recovery_confirmed]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reversal_recovery_confirmed on railsync.reversal: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reversal_reversal_type' AND object_id = OBJECT_ID(N'railsync.reversal'))
BEGIN TRY
CREATE INDEX [IX_reversal_reversal_type] ON [railsync].[reversal] ([reversal_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reversal_reversal_type on railsync.reversal: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reversal_status' AND object_id = OBJECT_ID(N'railsync.reversal'))
BEGIN TRY
CREATE INDEX [IX_reversal_status] ON [railsync].[reversal] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_reversal_status on railsync.reversal: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sa_reconciliation_runs_created_at' AND object_id = OBJECT_ID(N'reconciliation.sa_reconciliation_runs'))
BEGIN TRY
CREATE INDEX [IX_sa_reconciliation_runs_created_at] ON [reconciliation].[sa_reconciliation_runs] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sa_reconciliation_runs_created_at on reconciliation.sa_reconciliation_runs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sa_reconciliation_runs_directive_id' AND object_id = OBJECT_ID(N'reconciliation.sa_reconciliation_runs'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_sa_reconciliation_runs_directive_id] ON [reconciliation].[sa_reconciliation_runs] ([directive_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sa_reconciliation_runs_directive_id on reconciliation.sa_reconciliation_runs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sa_reconciliation_runs_status' AND object_id = OBJECT_ID(N'reconciliation.sa_reconciliation_runs'))
BEGIN TRY
CREATE INDEX [IX_sa_reconciliation_runs_status] ON [reconciliation].[sa_reconciliation_runs] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sa_reconciliation_runs_status on reconciliation.sa_reconciliation_runs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_chat_conversations_Persona' AND object_id = OBJECT_ID(N'fabric.sentinel_chat_conversations'))
BEGIN TRY
CREATE INDEX [IX_sentinel_chat_conversations_Persona] ON [fabric].[sentinel_chat_conversations] ([Persona]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_chat_conversations_Persona on fabric.sentinel_chat_conversations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_chat_conversations_Status' AND object_id = OBJECT_ID(N'fabric.sentinel_chat_conversations'))
BEGIN TRY
CREATE INDEX [IX_sentinel_chat_conversations_Status] ON [fabric].[sentinel_chat_conversations] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_chat_conversations_Status on fabric.sentinel_chat_conversations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_chat_conversations_TenantId' AND object_id = OBJECT_ID(N'fabric.sentinel_chat_conversations'))
BEGIN TRY
CREATE INDEX [IX_sentinel_chat_conversations_TenantId] ON [fabric].[sentinel_chat_conversations] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_chat_conversations_TenantId on fabric.sentinel_chat_conversations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_chat_messages_ConversationId' AND object_id = OBJECT_ID(N'fabric.sentinel_chat_messages'))
BEGIN TRY
CREATE INDEX [IX_sentinel_chat_messages_ConversationId] ON [fabric].[sentinel_chat_messages] ([ConversationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_chat_messages_ConversationId on fabric.sentinel_chat_messages: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_enforcement_action_action_status' AND object_id = OBJECT_ID(N'treasury.sentinel_enforcement_action'))
BEGIN TRY
CREATE INDEX [IX_sentinel_enforcement_action_action_status] ON [treasury].[sentinel_enforcement_action] ([action_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_enforcement_action_action_status on treasury.sentinel_enforcement_action: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_enforcement_action_action_type' AND object_id = OBJECT_ID(N'treasury.sentinel_enforcement_action'))
BEGIN TRY
CREATE INDEX [IX_sentinel_enforcement_action_action_type] ON [treasury].[sentinel_enforcement_action] ([action_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_enforcement_action_action_type on treasury.sentinel_enforcement_action: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_enforcement_action_bank_swift' AND object_id = OBJECT_ID(N'treasury.sentinel_enforcement_action'))
BEGIN TRY
CREATE INDEX [IX_sentinel_enforcement_action_bank_swift] ON [treasury].[sentinel_enforcement_action] ([bank_swift]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_enforcement_action_bank_swift on treasury.sentinel_enforcement_action: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_enforcement_action_enforcement_mode' AND object_id = OBJECT_ID(N'treasury.sentinel_enforcement_action'))
BEGIN TRY
CREATE INDEX [IX_sentinel_enforcement_action_enforcement_mode] ON [treasury].[sentinel_enforcement_action] ([enforcement_mode]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_enforcement_action_enforcement_mode on treasury.sentinel_enforcement_action: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_enforcement_action_escalation_tier' AND object_id = OBJECT_ID(N'treasury.sentinel_enforcement_action'))
BEGIN TRY
CREATE INDEX [IX_sentinel_enforcement_action_escalation_tier] ON [treasury].[sentinel_enforcement_action] ([escalation_tier]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_enforcement_action_escalation_tier on treasury.sentinel_enforcement_action: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_enforcement_action_kore_id' AND object_id = OBJECT_ID(N'treasury.sentinel_enforcement_action'))
BEGIN TRY
CREATE INDEX [IX_sentinel_enforcement_action_kore_id] ON [treasury].[sentinel_enforcement_action] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_enforcement_action_kore_id on treasury.sentinel_enforcement_action: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_enforcement_action_ledger_truth_event_id' AND object_id = OBJECT_ID(N'treasury.sentinel_enforcement_action'))
BEGIN TRY
CREATE INDEX [IX_sentinel_enforcement_action_ledger_truth_event_id] ON [treasury].[sentinel_enforcement_action] ([ledger_truth_event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_enforcement_action_ledger_truth_event_id on treasury.sentinel_enforcement_action: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_enforcement_action_shadow_ledger_mapping_id' AND object_id = OBJECT_ID(N'treasury.sentinel_enforcement_action'))
BEGIN TRY
CREATE INDEX [IX_sentinel_enforcement_action_shadow_ledger_mapping_id] ON [treasury].[sentinel_enforcement_action] ([shadow_ledger_mapping_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_enforcement_action_shadow_ledger_mapping_id on treasury.sentinel_enforcement_action: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_enforcement_action_triggered_at' AND object_id = OBJECT_ID(N'treasury.sentinel_enforcement_action'))
BEGIN TRY
CREATE INDEX [IX_sentinel_enforcement_action_triggered_at] ON [treasury].[sentinel_enforcement_action] ([triggered_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_enforcement_action_triggered_at on treasury.sentinel_enforcement_action: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_alerts_alert_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_alerts'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_sentinel_live_monitor_alerts_alert_id] ON [fabric].[sentinel_live_monitor_alerts] ([alert_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_alerts_alert_id on fabric.sentinel_live_monitor_alerts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_alerts_condition' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_alerts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_alerts_condition] ON [fabric].[sentinel_live_monitor_alerts] ([condition]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_alerts_condition on fabric.sentinel_live_monitor_alerts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_alerts_condition_is_active' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_alerts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_alerts_condition_is_active] ON [fabric].[sentinel_live_monitor_alerts] ([condition], [is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_alerts_condition_is_active on fabric.sentinel_live_monitor_alerts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_alerts_correlation_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_alerts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_alerts_correlation_id] ON [fabric].[sentinel_live_monitor_alerts] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_alerts_correlation_id on fabric.sentinel_live_monitor_alerts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_alerts_is_active' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_alerts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_alerts_is_active] ON [fabric].[sentinel_live_monitor_alerts] ([is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_alerts_is_active on fabric.sentinel_live_monitor_alerts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_alerts_raised_at' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_alerts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_alerts_raised_at] ON [fabric].[sentinel_live_monitor_alerts] ([raised_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_alerts_raised_at on fabric.sentinel_live_monitor_alerts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_alerts_vault_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_alerts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_alerts_vault_id] ON [fabric].[sentinel_live_monitor_alerts] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_alerts_vault_id on fabric.sentinel_live_monitor_alerts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_artifacts_artifact_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_artifacts'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_sentinel_live_monitor_artifacts_artifact_id] ON [fabric].[sentinel_live_monitor_artifacts] ([artifact_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_artifacts_artifact_id on fabric.sentinel_live_monitor_artifacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_artifacts_artifact_type' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_artifacts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_artifacts_artifact_type] ON [fabric].[sentinel_live_monitor_artifacts] ([artifact_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_artifacts_artifact_type on fabric.sentinel_live_monitor_artifacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_artifacts_artifact_type_collected_at' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_artifacts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_artifacts_artifact_type_collected_at] ON [fabric].[sentinel_live_monitor_artifacts] ([artifact_type], [collected_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_artifacts_artifact_type_collected_at on fabric.sentinel_live_monitor_artifacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_artifacts_collected_at' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_artifacts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_artifacts_collected_at] ON [fabric].[sentinel_live_monitor_artifacts] ([collected_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_artifacts_collected_at on fabric.sentinel_live_monitor_artifacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_artifacts_correlation_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_artifacts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_artifacts_correlation_id] ON [fabric].[sentinel_live_monitor_artifacts] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_artifacts_correlation_id on fabric.sentinel_live_monitor_artifacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_artifacts_vault_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_artifacts'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_artifacts_vault_id] ON [fabric].[sentinel_live_monitor_artifacts] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_artifacts_vault_id on fabric.sentinel_live_monitor_artifacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_authority_chain_links_authority' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_authority_chain_links'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_authority_chain_links_authority] ON [fabric].[sentinel_live_monitor_authority_chain_links] ([authority]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_authority_chain_links_authority on fabric.sentinel_live_monitor_authority_chain_links: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_authority_chain_links_chain_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_authority_chain_links'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_authority_chain_links_chain_id] ON [fabric].[sentinel_live_monitor_authority_chain_links] ([chain_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_authority_chain_links_chain_id on fabric.sentinel_live_monitor_authority_chain_links: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_authority_chain_links_chain_id_position' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_authority_chain_links'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_sentinel_live_monitor_authority_chain_links_chain_id_position] ON [fabric].[sentinel_live_monitor_authority_chain_links] ([chain_id], [position]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_authority_chain_links_chain_id_position on fabric.sentinel_live_monitor_authority_chain_links: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_authority_chain_links_is_valid' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_authority_chain_links'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_authority_chain_links_is_valid] ON [fabric].[sentinel_live_monitor_authority_chain_links] ([is_valid]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_authority_chain_links_is_valid on fabric.sentinel_live_monitor_authority_chain_links: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_downstream_systems_is_active' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_downstream_systems'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_downstream_systems_is_active] ON [fabric].[sentinel_live_monitor_downstream_systems] ([is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_downstream_systems_is_active on fabric.sentinel_live_monitor_downstream_systems: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_downstream_systems_status' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_downstream_systems'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_downstream_systems_status] ON [fabric].[sentinel_live_monitor_downstream_systems] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_downstream_systems_status on fabric.sentinel_live_monitor_downstream_systems: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_downstream_systems_status_is_active' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_downstream_systems'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_downstream_systems_status_is_active] ON [fabric].[sentinel_live_monitor_downstream_systems] ([status], [is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_downstream_systems_status_is_active on fabric.sentinel_live_monitor_downstream_systems: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_downstream_systems_system_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_downstream_systems'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_sentinel_live_monitor_downstream_systems_system_id] ON [fabric].[sentinel_live_monitor_downstream_systems] ([system_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_downstream_systems_system_id on fabric.sentinel_live_monitor_downstream_systems: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_recoveries_recovery_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_recoveries'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_sentinel_live_monitor_recoveries_recovery_id] ON [fabric].[sentinel_live_monitor_recoveries] ([recovery_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_recoveries_recovery_id on fabric.sentinel_live_monitor_recoveries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_recoveries_started_at' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_recoveries'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_recoveries_started_at] ON [fabric].[sentinel_live_monitor_recoveries] ([started_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_recoveries_started_at on fabric.sentinel_live_monitor_recoveries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_recoveries_status' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_recoveries'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_recoveries_status] ON [fabric].[sentinel_live_monitor_recoveries] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_recoveries_status on fabric.sentinel_live_monitor_recoveries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_recoveries_triggering_alert_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_recoveries'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_recoveries_triggering_alert_id] ON [fabric].[sentinel_live_monitor_recoveries] ([triggering_alert_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_recoveries_triggering_alert_id on fabric.sentinel_live_monitor_recoveries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_recoveries_triggering_condition' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_recoveries'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_recoveries_triggering_condition] ON [fabric].[sentinel_live_monitor_recoveries] ([triggering_condition]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_recoveries_triggering_condition on fabric.sentinel_live_monitor_recoveries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_recoveries_triggering_condition_status' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_recoveries'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_recoveries_triggering_condition_status] ON [fabric].[sentinel_live_monitor_recoveries] ([triggering_condition], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_recoveries_triggering_condition_status on fabric.sentinel_live_monitor_recoveries: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_states_health_status' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_states'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_states_health_status] ON [fabric].[sentinel_live_monitor_states] ([health_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_states_health_status on fabric.sentinel_live_monitor_states: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_states_monitor_mode' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_states'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_states_monitor_mode] ON [fabric].[sentinel_live_monitor_states] ([monitor_mode]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_states_monitor_mode on fabric.sentinel_live_monitor_states: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_states_state_id' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_states'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_sentinel_live_monitor_states_state_id] ON [fabric].[sentinel_live_monitor_states] ([state_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_states_state_id on fabric.sentinel_live_monitor_states: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_live_monitor_states_timestamp' AND object_id = OBJECT_ID(N'fabric.sentinel_live_monitor_states'))
BEGIN TRY
CREATE INDEX [IX_sentinel_live_monitor_states_timestamp] ON [fabric].[sentinel_live_monitor_states] ([timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_live_monitor_states_timestamp on fabric.sentinel_live_monitor_states: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_app_registration_id' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_app_registration_id] ON [fabric].[sentinel_operators] ([app_registration_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_app_registration_id on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_azure_principal_id' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_azure_principal_id] ON [fabric].[sentinel_operators] ([azure_principal_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_azure_principal_id on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_created_at' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_created_at] ON [fabric].[sentinel_operators] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_created_at on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_email' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_email] ON [fabric].[sentinel_operators] ([email]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_email on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_is_active' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_is_active] ON [fabric].[sentinel_operators] ([is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_is_active on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_is_active_is_authorized' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_is_active_is_authorized] ON [fabric].[sentinel_operators] ([is_active], [is_authorized]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_is_active_is_authorized on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_is_authorized' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_is_authorized] ON [fabric].[sentinel_operators] ([is_authorized]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_is_authorized on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_is_canonical_allowed' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_is_canonical_allowed] ON [fabric].[sentinel_operators] ([is_canonical_allowed]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_is_canonical_allowed on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_kore_identity_id' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_kore_identity_id] ON [fabric].[sentinel_operators] ([kore_identity_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_kore_identity_id on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_operator_id' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_sentinel_operators_operator_id] ON [fabric].[sentinel_operators] ([operator_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_operator_id on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_operator_name' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_operator_name] ON [fabric].[sentinel_operators] ([operator_name]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_operator_name on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_operator_type' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_operator_type] ON [fabric].[sentinel_operators] ([operator_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_operator_type on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_role' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_role] ON [fabric].[sentinel_operators] ([role]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_role on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_role_is_active' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_role_is_active] ON [fabric].[sentinel_operators] ([role], [is_active]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_role_is_active on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_operators_service_principal_id' AND object_id = OBJECT_ID(N'fabric.sentinel_operators'))
BEGIN TRY
CREATE INDEX [IX_sentinel_operators_service_principal_id] ON [fabric].[sentinel_operators] ([service_principal_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_operators_service_principal_id on fabric.sentinel_operators: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_effective_from' AND object_id = OBJECT_ID(N'ops.sentinel_rule'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_effective_from] ON [ops].[sentinel_rule] ([effective_from]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_effective_from on ops.sentinel_rule: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_effective_until' AND object_id = OBJECT_ID(N'ops.sentinel_rule'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_effective_until] ON [ops].[sentinel_rule] ([effective_until]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_effective_until on ops.sentinel_rule: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_is_enabled' AND object_id = OBJECT_ID(N'ops.sentinel_rule'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_is_enabled] ON [ops].[sentinel_rule] ([is_enabled]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_is_enabled on ops.sentinel_rule: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_is_enabled_priority' AND object_id = OBJECT_ID(N'ops.sentinel_rule'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_is_enabled_priority] ON [ops].[sentinel_rule] ([is_enabled], [priority]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_is_enabled_priority on ops.sentinel_rule: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_priority' AND object_id = OBJECT_ID(N'ops.sentinel_rule'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_priority] ON [ops].[sentinel_rule] ([priority]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_priority on ops.sentinel_rule: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_rule_category' AND object_id = OBJECT_ID(N'ops.sentinel_rule'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_rule_category] ON [ops].[sentinel_rule] ([rule_category]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_rule_category on ops.sentinel_rule: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_rule_category_is_enabled' AND object_id = OBJECT_ID(N'ops.sentinel_rule'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_rule_category_is_enabled] ON [ops].[sentinel_rule] ([rule_category], [is_enabled]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_rule_category_is_enabled on ops.sentinel_rule: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_rule_code' AND object_id = OBJECT_ID(N'ops.sentinel_rule'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_sentinel_rule_rule_code] ON [ops].[sentinel_rule] ([rule_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_rule_code on ops.sentinel_rule: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_rule_type' AND object_id = OBJECT_ID(N'ops.sentinel_rule'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_rule_type] ON [ops].[sentinel_rule] ([rule_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_rule_type on ops.sentinel_rule: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_action_executed' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_action_executed] ON [ops].[sentinel_rule_execution] ([action_executed]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_action_executed on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_condition_met' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_condition_met] ON [ops].[sentinel_rule_execution] ([condition_met]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_condition_met on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_correlation_id' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_correlation_id] ON [ops].[sentinel_rule_execution] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_correlation_id on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_created_case_id' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_created_case_id] ON [ops].[sentinel_rule_execution] ([created_case_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_created_case_id on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_created_freeze_id' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_created_freeze_id] ON [ops].[sentinel_rule_execution] ([created_freeze_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_created_freeze_id on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_evaluated_at' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_evaluated_at] ON [ops].[sentinel_rule_execution] ([evaluated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_evaluated_at on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_kore_id' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_kore_id] ON [ops].[sentinel_rule_execution] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_kore_id on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_kore_id_evaluated_at' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_kore_id_evaluated_at] ON [ops].[sentinel_rule_execution] ([kore_id], [evaluated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_kore_id_evaluated_at on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_rule_code' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_rule_code] ON [ops].[sentinel_rule_execution] ([rule_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_rule_code on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_rule_id' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_rule_id] ON [ops].[sentinel_rule_execution] ([rule_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_rule_id on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_rule_id_evaluated_at' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_rule_id_evaluated_at] ON [ops].[sentinel_rule_execution] ([rule_id], [evaluated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_rule_id_evaluated_at on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_trigger_event_id' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_trigger_event_id] ON [ops].[sentinel_rule_execution] ([trigger_event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_trigger_event_id on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sentinel_rule_execution_txn_state_id' AND object_id = OBJECT_ID(N'ops.sentinel_rule_execution'))
BEGIN TRY
CREATE INDEX [IX_sentinel_rule_execution_txn_state_id] ON [ops].[sentinel_rule_execution] ([txn_state_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sentinel_rule_execution_txn_state_id on ops.sentinel_rule_execution: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_BlockchainAnchoredAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_BlockchainAnchoredAt] ON [settlement_authority].[settlement_authority_audit_hashes] ([BlockchainAnchoredAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_BlockchainAnchoredAt on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_BlockchainNetwork' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_BlockchainNetwork] ON [settlement_authority].[settlement_authority_audit_hashes] ([BlockchainNetwork]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_BlockchainNetwork on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_BlockchainTxHash' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_BlockchainTxHash] ON [settlement_authority].[settlement_authority_audit_hashes] ([BlockchainTxHash]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_BlockchainTxHash on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_ChainHash' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_ChainHash] ON [settlement_authority].[settlement_authority_audit_hashes] ([ChainHash]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_ChainHash on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_ContentHash' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_ContentHash] ON [settlement_authority].[settlement_authority_audit_hashes] ([ContentHash]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_ContentHash on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_CreatedAt] ON [settlement_authority].[settlement_authority_audit_hashes] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_CreatedAt on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_EntityId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_EntityId] ON [settlement_authority].[settlement_authority_audit_hashes] ([EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_EntityId on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_EntityType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_EntityType] ON [settlement_authority].[settlement_authority_audit_hashes] ([EntityType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_EntityType on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_EntityType_EntityId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_EntityType_EntityId] ON [settlement_authority].[settlement_authority_audit_hashes] ([EntityType], [EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_EntityType_EntityId on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_HashId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_audit_hashes_HashId] ON [settlement_authority].[settlement_authority_audit_hashes] ([HashId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_HashId on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_IsBlockchainAnchored' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_IsBlockchainAnchored] ON [settlement_authority].[settlement_authority_audit_hashes] ([IsBlockchainAnchored]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_IsBlockchainAnchored on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_IsBlockchainAnchored_BlockchainNetwork' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_IsBlockchainAnchored_BlockchainNetwork] ON [settlement_authority].[settlement_authority_audit_hashes] ([IsBlockchainAnchored], [BlockchainNetwork]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_IsBlockchainAnchored_BlockchainNetwork on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_KoreId] ON [settlement_authority].[settlement_authority_audit_hashes] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_KoreId on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_audit_hashes_KoreId_EntityType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_audit_hashes'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_audit_hashes_KoreId_EntityType] ON [settlement_authority].[settlement_authority_audit_hashes] ([KoreId], [EntityType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_audit_hashes_KoreId_EntityType on settlement_authority.settlement_authority_audit_hashes: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_AckId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_bank_acks_AckId] ON [settlement_authority].[settlement_authority_bank_acks] ([AckId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_AckId on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_AckReceivedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_AckReceivedAt] ON [settlement_authority].[settlement_authority_bank_acks] ([AckReceivedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_AckReceivedAt on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_AckStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_AckStatus] ON [settlement_authority].[settlement_authority_bank_acks] ([AckStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_AckStatus on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_AckType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_AckType] ON [settlement_authority].[settlement_authority_bank_acks] ([AckType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_AckType on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_BankName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_BankName] ON [settlement_authority].[settlement_authority_bank_acks] ([BankName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_BankName on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_BankName_AckStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_BankName_AckStatus] ON [settlement_authority].[settlement_authority_bank_acks] ([BankName], [AckStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_BankName_AckStatus on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_CreatedAt] ON [settlement_authority].[settlement_authority_bank_acks] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_CreatedAt on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_EventId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_EventId] ON [settlement_authority].[settlement_authority_bank_acks] ([EventId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_EventId on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_EventId_AckType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_EventId_AckType] ON [settlement_authority].[settlement_authority_bank_acks] ([EventId], [AckType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_EventId_AckType on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_IsPositiveAck' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_IsPositiveAck] ON [settlement_authority].[settlement_authority_bank_acks] ([IsPositiveAck]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_IsPositiveAck on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_IsPositiveAck_IsSettlementFinal' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_IsPositiveAck_IsSettlementFinal] ON [settlement_authority].[settlement_authority_bank_acks] ([IsPositiveAck], [IsSettlementFinal]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_IsPositiveAck_IsSettlementFinal on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_IsSettlementFinal' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_IsSettlementFinal] ON [settlement_authority].[settlement_authority_bank_acks] ([IsSettlementFinal]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_IsSettlementFinal on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_KoreId] ON [settlement_authority].[settlement_authority_bank_acks] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_KoreId on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_MessageType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_MessageType] ON [settlement_authority].[settlement_authority_bank_acks] ([MessageType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_MessageType on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_Rail' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_Rail] ON [settlement_authority].[settlement_authority_bank_acks] ([Rail]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_Rail on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_TriggersDeterministicPosting' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_TriggersDeterministicPosting] ON [settlement_authority].[settlement_authority_bank_acks] ([TriggersDeterministicPosting]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_TriggersDeterministicPosting on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_bank_acks_UETR' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_bank_acks_UETR] ON [settlement_authority].[settlement_authority_bank_acks] ([UETR]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_bank_acks_UETR on settlement_authority.settlement_authority_bank_acks: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_BankAckReceived' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_BankAckReceived] ON [settlement_authority].[settlement_authority_events] ([BankAckReceived]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_BankAckReceived on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_BankAckReceived_InternallyPosted' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_BankAckReceived_InternallyPosted] ON [settlement_authority].[settlement_authority_events] ([BankAckReceived], [InternallyPosted]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_BankAckReceived_InternallyPosted on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_CreatedAt] ON [settlement_authority].[settlement_authority_events] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_CreatedAt on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_EventId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_events_EventId] ON [settlement_authority].[settlement_authority_events] ([EventId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_EventId on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_EventType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_EventType] ON [settlement_authority].[settlement_authority_events] ([EventType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_EventType on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_IMAD' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_IMAD] ON [settlement_authority].[settlement_authority_events] ([IMAD]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_IMAD on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_InternallyPosted' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_InternallyPosted] ON [settlement_authority].[settlement_authority_events] ([InternallyPosted]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_InternallyPosted on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_KoreId] ON [settlement_authority].[settlement_authority_events] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_KoreId on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_KoreId_EventType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_KoreId_EventType] ON [settlement_authority].[settlement_authority_events] ([KoreId], [EventType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_KoreId_EventType on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_MessageType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_MessageType] ON [settlement_authority].[settlement_authority_events] ([MessageType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_MessageType on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_OMAD' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_OMAD] ON [settlement_authority].[settlement_authority_events] ([OMAD]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_OMAD on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_PostingStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_PostingStatus] ON [settlement_authority].[settlement_authority_events] ([PostingStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_PostingStatus on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_Rail' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_Rail] ON [settlement_authority].[settlement_authority_events] ([Rail]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_Rail on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_Rail_MessageType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_Rail_MessageType] ON [settlement_authority].[settlement_authority_events] ([Rail], [MessageType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_Rail_MessageType on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_SlaStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_SlaStatus] ON [settlement_authority].[settlement_authority_events] ([SlaStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_SlaStatus on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_SourceBank' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_SourceBank] ON [settlement_authority].[settlement_authority_events] ([SourceBank]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_SourceBank on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_SourceBank_Status' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_SourceBank_Status] ON [settlement_authority].[settlement_authority_events] ([SourceBank], [Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_SourceBank_Status on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_Status' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_Status] ON [settlement_authority].[settlement_authority_events] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_Status on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_TargetBank' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_TargetBank] ON [settlement_authority].[settlement_authority_events] ([TargetBank]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_TargetBank on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_TRN' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_TRN] ON [settlement_authority].[settlement_authority_events] ([TRN]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_TRN on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_events_UETR' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_events'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_events_UETR] ON [settlement_authority].[settlement_authority_events] ([UETR]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_events_UETR on settlement_authority.settlement_authority_events: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_BankName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_BankName] ON [settlement_authority].[settlement_authority_evidence_packs] ([BankName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_BankName on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_BankName_PackType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_BankName_PackType] ON [settlement_authority].[settlement_authority_evidence_packs] ([BankName], [PackType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_BankName_PackType on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_CreatedAt] ON [settlement_authority].[settlement_authority_evidence_packs] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_CreatedAt on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_EventId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_EventId] ON [settlement_authority].[settlement_authority_evidence_packs] ([EventId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_EventId on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_GeneratedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_GeneratedAt] ON [settlement_authority].[settlement_authority_evidence_packs] ([GeneratedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_GeneratedAt on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_IsSubmitted' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_IsSubmitted] ON [settlement_authority].[settlement_authority_evidence_packs] ([IsSubmitted]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_IsSubmitted on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_Jurisdiction' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_Jurisdiction] ON [settlement_authority].[settlement_authority_evidence_packs] ([Jurisdiction]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_Jurisdiction on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_Jurisdiction_IsSubmitted' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_Jurisdiction_IsSubmitted] ON [settlement_authority].[settlement_authority_evidence_packs] ([Jurisdiction], [IsSubmitted]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_Jurisdiction_IsSubmitted on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_KoreId] ON [settlement_authority].[settlement_authority_evidence_packs] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_KoreId on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_PackId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_evidence_packs_PackId] ON [settlement_authority].[settlement_authority_evidence_packs] ([PackId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_PackId on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_PackStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_PackStatus] ON [settlement_authority].[settlement_authority_evidence_packs] ([PackStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_PackStatus on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_PackType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_PackType] ON [settlement_authority].[settlement_authority_evidence_packs] ([PackType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_PackType on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_SubmittedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_SubmittedAt] ON [settlement_authority].[settlement_authority_evidence_packs] ([SubmittedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_SubmittedAt on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_TargetRegulator' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_TargetRegulator] ON [settlement_authority].[settlement_authority_evidence_packs] ([TargetRegulator]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_TargetRegulator on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_TargetRegulator_PackStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_TargetRegulator_PackStatus] ON [settlement_authority].[settlement_authority_evidence_packs] ([TargetRegulator], [PackStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_TargetRegulator_PackStatus on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_evidence_packs_UETR' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_evidence_packs'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_evidence_packs_UETR] ON [settlement_authority].[settlement_authority_evidence_packs] ([UETR]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_evidence_packs_UETR on settlement_authority.settlement_authority_evidence_packs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_BankCode' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_BankCode] ON [settlement_authority].[settlement_authority_force_release_notices] ([BankCode]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_BankCode on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_BankCode_NoticeStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_BankCode_NoticeStatus] ON [settlement_authority].[settlement_authority_force_release_notices] ([BankCode], [NoticeStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_BankCode_NoticeStatus on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_BankName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_BankName] ON [settlement_authority].[settlement_authority_force_release_notices] ([BankName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_BankName on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_CreatedAt] ON [settlement_authority].[settlement_authority_force_release_notices] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_CreatedAt on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_Deadline' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_Deadline] ON [settlement_authority].[settlement_authority_force_release_notices] ([Deadline]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_Deadline on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_Deadline_NoticeStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_Deadline_NoticeStatus] ON [settlement_authority].[settlement_authority_force_release_notices] ([Deadline], [NoticeStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_Deadline_NoticeStatus on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_EscalationId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_EscalationId] ON [settlement_authority].[settlement_authority_force_release_notices] ([EscalationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_EscalationId on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_EventId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_EventId] ON [settlement_authority].[settlement_authority_force_release_notices] ([EventId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_EventId on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_GeneratedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_GeneratedAt] ON [settlement_authority].[settlement_authority_force_release_notices] ([GeneratedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_GeneratedAt on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_KoreId] ON [settlement_authority].[settlement_authority_force_release_notices] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_KoreId on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_NoticeId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_force_release_notices_NoticeId] ON [settlement_authority].[settlement_authority_force_release_notices] ([NoticeId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_NoticeId on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_NoticeStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_NoticeStatus] ON [settlement_authority].[settlement_authority_force_release_notices] ([NoticeStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_NoticeStatus on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_NoticeType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_NoticeType] ON [settlement_authority].[settlement_authority_force_release_notices] ([NoticeType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_NoticeType on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_NoticeType_NoticeStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_NoticeType_NoticeStatus] ON [settlement_authority].[settlement_authority_force_release_notices] ([NoticeType], [NoticeStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_NoticeType_NoticeStatus on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_SentAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_SentAt] ON [settlement_authority].[settlement_authority_force_release_notices] ([SentAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_SentAt on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_force_release_notices_UETR' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_force_release_notices'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_force_release_notices_UETR] ON [settlement_authority].[settlement_authority_force_release_notices] ([UETR]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_force_release_notices_UETR on settlement_authority.settlement_authority_force_release_notices: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_BankName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_BankName] ON [settlement_authority].[settlement_authority_ledger_exposures] ([BankName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_BankName on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_BankName_TrapState' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_BankName_TrapState] ON [settlement_authority].[settlement_authority_ledger_exposures] ([BankName], [TrapState]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_BankName_TrapState on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_CreatedAt] ON [settlement_authority].[settlement_authority_ledger_exposures] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_CreatedAt on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_EventId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_EventId] ON [settlement_authority].[settlement_authority_ledger_exposures] ([EventId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_EventId on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_ExposureId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_ledger_exposures_ExposureId] ON [settlement_authority].[settlement_authority_ledger_exposures] ([ExposureId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_ExposureId on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_HoldClassification' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_HoldClassification] ON [settlement_authority].[settlement_authority_ledger_exposures] ([HoldClassification]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_HoldClassification on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_InferredLedgerName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_InferredLedgerName] ON [settlement_authority].[settlement_authority_ledger_exposures] ([InferredLedgerName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_InferredLedgerName on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_IsExposureActive' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_IsExposureActive] ON [settlement_authority].[settlement_authority_ledger_exposures] ([IsExposureActive]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_IsExposureActive on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_IsExposureActive_TrapState' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_IsExposureActive_TrapState] ON [settlement_authority].[settlement_authority_ledger_exposures] ([IsExposureActive], [TrapState]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_IsExposureActive_TrapState on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_KoreId] ON [settlement_authority].[settlement_authority_ledger_exposures] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_KoreId on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_KoreId_IsExposureActive' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_KoreId_IsExposureActive] ON [settlement_authority].[settlement_authority_ledger_exposures] ([KoreId], [IsExposureActive]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_KoreId_IsExposureActive on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_SlaBreachTimestamp' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_SlaBreachTimestamp] ON [settlement_authority].[settlement_authority_ledger_exposures] ([SlaBreachTimestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_SlaBreachTimestamp on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_TrapState' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_TrapState] ON [settlement_authority].[settlement_authority_ledger_exposures] ([TrapState]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_TrapState on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_ledger_exposures_UETR' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_ledger_exposures'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_ledger_exposures_UETR] ON [settlement_authority].[settlement_authority_ledger_exposures] ([UETR]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_ledger_exposures_UETR on settlement_authority.settlement_authority_ledger_exposures: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_AssertedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_AssertedAt] ON [settlement_authority].[settlement_authority_posting_assertions] ([AssertedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_AssertedAt on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_AssertionId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_posting_assertions_AssertionId] ON [settlement_authority].[settlement_authority_posting_assertions] ([AssertionId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_AssertionId on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_AssertionStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_AssertionStatus] ON [settlement_authority].[settlement_authority_posting_assertions] ([AssertionStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_AssertionStatus on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_AssertionType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_AssertionType] ON [settlement_authority].[settlement_authority_posting_assertions] ([AssertionType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_AssertionType on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_BankAckId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_BankAckId] ON [settlement_authority].[settlement_authority_posting_assertions] ([BankAckId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_BankAckId on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_BeneficiaryLedger' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_BeneficiaryLedger] ON [settlement_authority].[settlement_authority_posting_assertions] ([BeneficiaryLedger]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_BeneficiaryLedger on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_CreatedAt] ON [settlement_authority].[settlement_authority_posting_assertions] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_CreatedAt on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_EventId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_EventId] ON [settlement_authority].[settlement_authority_posting_assertions] ([EventId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_EventId on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_IsWithdrawalReady' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_IsWithdrawalReady] ON [settlement_authority].[settlement_authority_posting_assertions] ([IsWithdrawalReady]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_IsWithdrawalReady on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_IsWithdrawalReady_AssertionStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_IsWithdrawalReady_AssertionStatus] ON [settlement_authority].[settlement_authority_posting_assertions] ([IsWithdrawalReady], [AssertionStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_IsWithdrawalReady_AssertionStatus on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_KoreId] ON [settlement_authority].[settlement_authority_posting_assertions] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_KoreId on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_KoreId_AssertionStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_KoreId_AssertionStatus] ON [settlement_authority].[settlement_authority_posting_assertions] ([KoreId], [AssertionStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_KoreId_AssertionStatus on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_SlaBreached' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_SlaBreached] ON [settlement_authority].[settlement_authority_posting_assertions] ([SlaBreached]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_SlaBreached on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_SlaBreached_AssertionStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_SlaBreached_AssertionStatus] ON [settlement_authority].[settlement_authority_posting_assertions] ([SlaBreached], [AssertionStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_SlaBreached_AssertionStatus on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_TreasuryLedger' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_TreasuryLedger] ON [settlement_authority].[settlement_authority_posting_assertions] ([TreasuryLedger]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_TreasuryLedger on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_posting_assertions_UETR' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_posting_assertions'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_posting_assertions_UETR] ON [settlement_authority].[settlement_authority_posting_assertions] ([UETR]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_posting_assertions_UETR on settlement_authority.settlement_authority_posting_assertions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_BankName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_BankName] ON [settlement_authority].[settlement_authority_regulator_cases] ([BankName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_BankName on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_BankName_CaseStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_BankName_CaseStatus] ON [settlement_authority].[settlement_authority_regulator_cases] ([BankName], [CaseStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_BankName_CaseStatus on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_CaseId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_regulator_cases_CaseId] ON [settlement_authority].[settlement_authority_regulator_cases] ([CaseId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_CaseId on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_CaseStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_CaseStatus] ON [settlement_authority].[settlement_authority_regulator_cases] ([CaseStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_CaseStatus on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_CreatedAt] ON [settlement_authority].[settlement_authority_regulator_cases] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_CreatedAt on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_EventId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_EventId] ON [settlement_authority].[settlement_authority_regulator_cases] ([EventId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_EventId on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_EvidencePackId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_EvidencePackId] ON [settlement_authority].[settlement_authority_regulator_cases] ([EvidencePackId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_EvidencePackId on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_Jurisdiction' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_Jurisdiction] ON [settlement_authority].[settlement_authority_regulator_cases] ([Jurisdiction]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_Jurisdiction on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_Jurisdiction_SubmissionMode' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_Jurisdiction_SubmissionMode] ON [settlement_authority].[settlement_authority_regulator_cases] ([Jurisdiction], [SubmissionMode]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_Jurisdiction_SubmissionMode on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_KoreId] ON [settlement_authority].[settlement_authority_regulator_cases] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_KoreId on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_Regulator' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_Regulator] ON [settlement_authority].[settlement_authority_regulator_cases] ([Regulator]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_Regulator on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_Regulator_CaseStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_Regulator_CaseStatus] ON [settlement_authority].[settlement_authority_regulator_cases] ([Regulator], [CaseStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_Regulator_CaseStatus on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_RegulatorCaseNumber' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_RegulatorCaseNumber] ON [settlement_authority].[settlement_authority_regulator_cases] ([RegulatorCaseNumber]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_RegulatorCaseNumber on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_ResolutionStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_ResolutionStatus] ON [settlement_authority].[settlement_authority_regulator_cases] ([ResolutionStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_ResolutionStatus on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_SubmissionMode' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_SubmissionMode] ON [settlement_authority].[settlement_authority_regulator_cases] ([SubmissionMode]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_SubmissionMode on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_SubmittedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_SubmittedAt] ON [settlement_authority].[settlement_authority_regulator_cases] ([SubmittedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_SubmittedAt on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_regulator_cases_UETR' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_regulator_cases'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_regulator_cases_UETR] ON [settlement_authority].[settlement_authority_regulator_cases] ([UETR]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_regulator_cases_UETR on settlement_authority.settlement_authority_regulator_cases: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_BankName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_BankName] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([BankName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_BankName on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_BankName_EscalationStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_BankName_EscalationStatus] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([BankName], [EscalationStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_BankName_EscalationStatus on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_CreatedAt] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_CreatedAt on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_CurrentTier' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_CurrentTier] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([CurrentTier]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_CurrentTier on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_CurrentTier_EscalationStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_CurrentTier_EscalationStatus] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([CurrentTier], [EscalationStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_CurrentTier_EscalationStatus on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_EscalationId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_sentinel_escalations_EscalationId] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([EscalationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_EscalationId on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_EscalationStartedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_EscalationStartedAt] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([EscalationStartedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_EscalationStartedAt on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_EscalationStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_EscalationStatus] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([EscalationStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_EscalationStatus on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_EventId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_EventId] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([EventId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_EventId on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_HumanGateAcknowledged' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_HumanGateAcknowledged] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([HumanGateAcknowledged]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_HumanGateAcknowledged on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_HumanGateRequired' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_HumanGateRequired] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([HumanGateRequired]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_HumanGateRequired on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_HumanGateRequired_HumanGateAcknowledged' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_HumanGateRequired_HumanGateAcknowledged] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([HumanGateRequired], [HumanGateAcknowledged]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_HumanGateRequired_HumanGateAcknowledged on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_KoreId] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_KoreId on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_TierName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_TierName] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([TierName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_TierName on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_TierSlaBreached' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_TierSlaBreached] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([TierSlaBreached]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_TierSlaBreached on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_TriggerType' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_TriggerType] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([TriggerType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_TriggerType on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_sentinel_escalations_UETR' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_sentinel_escalations'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_sentinel_escalations_UETR] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([UETR]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_sentinel_escalations_UETR on settlement_authority.settlement_authority_sentinel_escalations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_AssertionId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_AssertionId] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([AssertionId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_AssertionId on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_BankCode' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_BankCode] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([BankCode]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_BankCode on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_BankCode_StepStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_BankCode_StepStatus] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([BankCode], [StepStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_BankCode_StepStatus on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_BankName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_BankName] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([BankName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_BankName on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_CreatedAt] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_CreatedAt on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_EvidencePackId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_EvidencePackId] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([EvidencePackId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_EvidencePackId on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_ExecutedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_ExecutedAt] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([ExecutedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_ExecutedAt on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_IsAdapted' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_IsAdapted] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([IsAdapted]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_IsAdapted on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_IsBlocked' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_IsBlocked] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([IsBlocked]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_IsBlocked on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_PlanId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_PlanId] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([PlanId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_PlanId on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_PlanId_StepOrder' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_PlanId_StepOrder] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([PlanId], [StepOrder]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_PlanId_StepOrder on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_PlanId_StepStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_PlanId_StepStatus] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([PlanId], [StepStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_PlanId_StepStatus on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_ScheduledAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_ScheduledAt] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([ScheduledAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_ScheduledAt on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_StepId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_withdrawal_plan_steps_StepId] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([StepId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_StepId on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_StepOrder' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_StepOrder] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([StepOrder]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_StepOrder on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plan_steps_StepStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plan_steps'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_StepStatus] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([StepStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plan_steps_StepStatus on settlement_authority.settlement_authority_withdrawal_plan_steps: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_CreatedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_CreatedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_CreatedAt on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_ExecutionCompletedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_ExecutionCompletedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([ExecutionCompletedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_ExecutionCompletedAt on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_ExecutionStartedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_ExecutionStartedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([ExecutionStartedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_ExecutionStartedAt on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_KoreId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_KoreId] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_KoreId on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_PlanId' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_settlement_authority_withdrawal_plans_PlanId] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlanId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_PlanId on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_PlanName' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_PlanName] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlanName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_PlanName on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_PlannedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_PlannedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlannedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_PlannedAt on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_PlanStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_PlanStatus] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlanStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_PlanStatus on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_PlanStatus_PlannedAt' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_PlanStatus_PlannedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlanStatus], [PlannedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_PlanStatus_PlannedAt on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_Strategy' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_Strategy] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([Strategy]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_Strategy on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_authority_withdrawal_plans_Strategy_PlanStatus' AND object_id = OBJECT_ID(N'settlement_authority.settlement_authority_withdrawal_plans'))
BEGIN TRY
CREATE INDEX [IX_settlement_authority_withdrawal_plans_Strategy_PlanStatus] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([Strategy], [PlanStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_authority_withdrawal_plans_Strategy_PlanStatus on settlement_authority.settlement_authority_withdrawal_plans: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_configurations_RailId' AND object_id = OBJECT_ID(N'fabric.settlement_configurations'))
BEGIN TRY
CREATE INDEX [IX_settlement_configurations_RailId] ON [fabric].[settlement_configurations] ([RailId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_configurations_RailId on fabric.settlement_configurations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_configurations_TenantId' AND object_id = OBJECT_ID(N'fabric.settlement_configurations'))
BEGIN TRY
CREATE INDEX [IX_settlement_configurations_TenantId] ON [fabric].[settlement_configurations] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_configurations_TenantId on fabric.settlement_configurations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_confirmation_clearing_ref' AND object_id = OBJECT_ID(N'settlement.settlement_confirmation'))
BEGIN TRY
CREATE INDEX [IX_settlement_confirmation_clearing_ref] ON [settlement].[settlement_confirmation] ([clearing_ref]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_confirmation_clearing_ref on settlement.settlement_confirmation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_confirmation_confirmed_at' AND object_id = OBJECT_ID(N'settlement.settlement_confirmation'))
BEGIN TRY
CREATE INDEX [IX_settlement_confirmation_confirmed_at] ON [settlement].[settlement_confirmation] ([confirmed_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_confirmation_confirmed_at on settlement.settlement_confirmation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_confirmation_payment_id' AND object_id = OBJECT_ID(N'settlement.settlement_confirmation'))
BEGIN TRY
CREATE INDEX [IX_settlement_confirmation_payment_id] ON [settlement].[settlement_confirmation] ([payment_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_confirmation_payment_id on settlement.settlement_confirmation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_confirmation_payment_id_status' AND object_id = OBJECT_ID(N'settlement.settlement_confirmation'))
BEGIN TRY
CREATE INDEX [IX_settlement_confirmation_payment_id_status] ON [settlement].[settlement_confirmation] ([payment_id], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_confirmation_payment_id_status on settlement.settlement_confirmation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_confirmation_status' AND object_id = OBJECT_ID(N'settlement.settlement_confirmation'))
BEGIN TRY
CREATE INDEX [IX_settlement_confirmation_status] ON [settlement].[settlement_confirmation] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_settlement_confirmation_status on settlement.settlement_confirmation: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_shadow_ledger_mapping_bank_swift_shadow_ledger_type' AND object_id = OBJECT_ID(N'treasury.shadow_ledger_mapping'))
BEGIN TRY
CREATE INDEX [IX_shadow_ledger_mapping_bank_swift_shadow_ledger_type] ON [treasury].[shadow_ledger_mapping] ([bank_swift], [shadow_ledger_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_shadow_ledger_mapping_bank_swift_shadow_ledger_type on treasury.shadow_ledger_mapping: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_shadow_ledger_mapping_detected_at' AND object_id = OBJECT_ID(N'treasury.shadow_ledger_mapping'))
BEGIN TRY
CREATE INDEX [IX_shadow_ledger_mapping_detected_at] ON [treasury].[shadow_ledger_mapping] ([detected_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_shadow_ledger_mapping_detected_at on treasury.shadow_ledger_mapping: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_shadow_ledger_mapping_impairment_type' AND object_id = OBJECT_ID(N'treasury.shadow_ledger_mapping'))
BEGIN TRY
CREATE INDEX [IX_shadow_ledger_mapping_impairment_type] ON [treasury].[shadow_ledger_mapping] ([impairment_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_shadow_ledger_mapping_impairment_type on treasury.shadow_ledger_mapping: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_shadow_ledger_mapping_ledger_truth_event_id' AND object_id = OBJECT_ID(N'treasury.shadow_ledger_mapping'))
BEGIN TRY
CREATE INDEX [IX_shadow_ledger_mapping_ledger_truth_event_id] ON [treasury].[shadow_ledger_mapping] ([ledger_truth_event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_shadow_ledger_mapping_ledger_truth_event_id on treasury.shadow_ledger_mapping: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_shadow_ledger_mapping_resolution_status' AND object_id = OBJECT_ID(N'treasury.shadow_ledger_mapping'))
BEGIN TRY
CREATE INDEX [IX_shadow_ledger_mapping_resolution_status] ON [treasury].[shadow_ledger_mapping] ([resolution_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_shadow_ledger_mapping_resolution_status on treasury.shadow_ledger_mapping: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sre_metrics_snapshots_TenantId_ServiceName_RecordedAt' AND object_id = OBJECT_ID(N'fabric.sre_metrics_snapshots'))
BEGIN TRY
CREATE INDEX [IX_sre_metrics_snapshots_TenantId_ServiceName_RecordedAt] ON [fabric].[sre_metrics_snapshots] ([TenantId], [ServiceName], [RecordedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sre_metrics_snapshots_TenantId_ServiceName_RecordedAt on fabric.sre_metrics_snapshots: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sre_slo_definitions_ServiceName' AND object_id = OBJECT_ID(N'fabric.sre_slo_definitions'))
BEGIN TRY
CREATE INDEX [IX_sre_slo_definitions_ServiceName] ON [fabric].[sre_slo_definitions] ([ServiceName]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sre_slo_definitions_ServiceName on fabric.sre_slo_definitions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sre_slo_definitions_Status' AND object_id = OBJECT_ID(N'fabric.sre_slo_definitions'))
BEGIN TRY
CREATE INDEX [IX_sre_slo_definitions_Status] ON [fabric].[sre_slo_definitions] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sre_slo_definitions_Status on fabric.sre_slo_definitions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sre_slo_definitions_TenantId' AND object_id = OBJECT_ID(N'fabric.sre_slo_definitions'))
BEGIN TRY
CREATE INDEX [IX_sre_slo_definitions_TenantId] ON [fabric].[sre_slo_definitions] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_sre_slo_definitions_TenantId on fabric.sre_slo_definitions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_case_status' AND object_id = OBJECT_ID(N'teams.teams_approval'))
BEGIN TRY
CREATE INDEX [IX_teams_approval_case_status] ON [teams].[teams_approval] ([case_id], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_approval_case_status on teams.teams_approval: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_expires' AND object_id = OBJECT_ID(N'teams.teams_approval'))
BEGIN TRY
CREATE INDEX [IX_teams_approval_expires] ON [teams].[teams_approval] ([expires_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_approval_expires on teams.teams_approval: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_status_created' AND object_id = OBJECT_ID(N'teams.teams_approval'))
BEGIN TRY
CREATE INDEX [IX_teams_approval_status_created] ON [teams].[teams_approval] ([status], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_approval_status_created on teams.teams_approval: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_decision_actor' AND object_id = OBJECT_ID(N'teams.teams_approval_decision'))
BEGIN TRY
CREATE INDEX [IX_teams_approval_decision_actor] ON [teams].[teams_approval_decision] ([actor_aad_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_approval_decision_actor on teams.teams_approval_decision: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_decision_approval' AND object_id = OBJECT_ID(N'teams.teams_approval_decision'))
BEGIN TRY
CREATE INDEX [IX_teams_approval_decision_approval] ON [teams].[teams_approval_decision] ([approval_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_approval_decision_approval on teams.teams_approval_decision: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_decision_group_decision' AND object_id = OBJECT_ID(N'teams.teams_approval_decision'))
BEGIN TRY
CREATE INDEX [IX_teams_approval_decision_group_decision] ON [teams].[teams_approval_decision] ([actor_group], [decision]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_approval_decision_group_decision on teams.teams_approval_decision: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_action_timestamp' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
BEGIN TRY
CREATE INDEX [IX_teams_audit_log_action_timestamp] ON [teams].[teams_audit_log] ([action], [timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_audit_log_action_timestamp on teams.teams_audit_log: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_actor_timestamp' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
BEGIN TRY
CREATE INDEX [IX_teams_audit_log_actor_timestamp] ON [teams].[teams_audit_log] ([actor_aad_id], [timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_audit_log_actor_timestamp on teams.teams_audit_log: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_case_timestamp' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
BEGIN TRY
CREATE INDEX [IX_teams_audit_log_case_timestamp] ON [teams].[teams_audit_log] ([case_id], [timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_audit_log_case_timestamp on teams.teams_audit_log: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_correlation' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
BEGIN TRY
CREATE INDEX [IX_teams_audit_log_correlation] ON [teams].[teams_audit_log] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_audit_log_correlation on teams.teams_audit_log: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_success_timestamp' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
BEGIN TRY
CREATE INDEX [IX_teams_audit_log_success_timestamp] ON [teams].[teams_audit_log] ([success], [timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_audit_log_success_timestamp on teams.teams_audit_log: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_bank_state' AND object_id = OBJECT_ID(N'teams.teams_case'))
BEGIN TRY
CREATE INDEX [IX_teams_case_bank_state] ON [teams].[teams_case] ([bank], [state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_case_bank_state on teams.teams_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_channel_message' AND object_id = OBJECT_ID(N'teams.teams_case'))
BEGIN TRY
CREATE INDEX [IX_teams_case_channel_message] ON [teams].[teams_case] ([teams_channel_id], [teams_message_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_case_channel_message on teams.teams_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_kore_id' AND object_id = OBJECT_ID(N'teams.teams_case'))
BEGIN TRY
CREATE INDEX [IX_teams_case_kore_id] ON [teams].[teams_case] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_case_kore_id on teams.teams_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_state_created' AND object_id = OBJECT_ID(N'teams.teams_case'))
BEGIN TRY
CREATE INDEX [IX_teams_case_state_created] ON [teams].[teams_case] ([state], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_case_state_created on teams.teams_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_trn' AND object_id = OBJECT_ID(N'teams.teams_case'))
BEGIN TRY
CREATE INDEX [IX_teams_case_trn] ON [teams].[teams_case] ([trn]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_case_trn on teams.teams_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_uetr' AND object_id = OBJECT_ID(N'teams.teams_case'))
BEGIN TRY
CREATE INDEX [IX_teams_case_uetr] ON [teams].[teams_case] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_case_uetr on teams.teams_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_escalation_pack_bank_created' AND object_id = OBJECT_ID(N'teams.teams_escalation_pack'))
BEGIN TRY
CREATE INDEX [IX_teams_escalation_pack_bank_created] ON [teams].[teams_escalation_pack] ([bank], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_escalation_pack_bank_created on teams.teams_escalation_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_escalation_pack_case_created' AND object_id = OBJECT_ID(N'teams.teams_escalation_pack'))
BEGIN TRY
CREATE INDEX [IX_teams_escalation_pack_case_created] ON [teams].[teams_escalation_pack] ([case_id], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_escalation_pack_case_created on teams.teams_escalation_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_escalation_pack_hash' AND object_id = OBJECT_ID(N'teams.teams_escalation_pack'))
BEGIN TRY
CREATE INDEX [IX_teams_escalation_pack_hash] ON [teams].[teams_escalation_pack] ([hash_sha256]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_teams_escalation_pack_hash on teams.teams_escalation_pack: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_tenant_credentials_AdminEmail' AND object_id = OBJECT_ID(N'fabric.tenant_credentials'))
BEGIN TRY
CREATE INDEX [IX_tenant_credentials_AdminEmail] ON [fabric].[tenant_credentials] ([AdminEmail]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_tenant_credentials_AdminEmail on fabric.tenant_credentials: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_tenant_credentials_Status' AND object_id = OBJECT_ID(N'fabric.tenant_credentials'))
BEGIN TRY
CREATE INDEX [IX_tenant_credentials_Status] ON [fabric].[tenant_credentials] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_tenant_credentials_Status on fabric.tenant_credentials: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_tenant_credentials_TenantId' AND object_id = OBJECT_ID(N'fabric.tenant_credentials'))
BEGIN TRY
CREATE INDEX [IX_tenant_credentials_TenantId] ON [fabric].[tenant_credentials] ([TenantId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_tenant_credentials_TenantId on fabric.tenant_credentials: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_tenant_provisions_ApplicationId' AND object_id = OBJECT_ID(N'fabric.tenant_provisions'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_tenant_provisions_ApplicationId] ON [fabric].[tenant_provisions] ([ApplicationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_tenant_provisions_ApplicationId on fabric.tenant_provisions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_tenant_provisions_BankSlug' AND object_id = OBJECT_ID(N'fabric.tenant_provisions'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_tenant_provisions_BankSlug] ON [fabric].[tenant_provisions] ([BankSlug]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_tenant_provisions_BankSlug on fabric.tenant_provisions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_tenant_provisions_Status' AND object_id = OBJECT_ID(N'fabric.tenant_provisions'))
BEGIN TRY
CREATE INDEX [IX_tenant_provisions_Status] ON [fabric].[tenant_provisions] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_tenant_provisions_Status on fabric.tenant_provisions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_ack_status' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_ack_status] ON [dashboard].[transaction_case] ([ack_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_ack_status on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_bank' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_bank] ON [dashboard].[transaction_case] ([bank]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_bank on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_bank_tier' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_bank_tier] ON [dashboard].[transaction_case] ([bank], [tier]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_bank_tier on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_channel' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_channel] ON [dashboard].[transaction_case] ([channel]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_channel on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_correlation_id' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_correlation_id] ON [dashboard].[transaction_case] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_correlation_id on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_created_at' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_created_at] ON [dashboard].[transaction_case] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_created_at on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_currency' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_currency] ON [dashboard].[transaction_case] ([currency]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_currency on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_kore_id' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_transaction_case_kore_id] ON [dashboard].[transaction_case] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_kore_id on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_last_contact_at' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_last_contact_at] ON [dashboard].[transaction_case] ([last_contact_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_last_contact_at on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_last_response_classification' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_last_response_classification] ON [dashboard].[transaction_case] ([last_response_classification]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_last_response_classification on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_materiality' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_materiality] ON [dashboard].[transaction_case] ([materiality]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_materiality on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_materiality_ack_status' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_materiality_ack_status] ON [dashboard].[transaction_case] ([materiality], [ack_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_materiality_ack_status on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_owner' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_owner] ON [dashboard].[transaction_case] ([owner]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_owner on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_posted_at' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_posted_at] ON [dashboard].[transaction_case] ([posted_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_posted_at on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_sla_deadline_at' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_sla_deadline_at] ON [dashboard].[transaction_case] ([sla_deadline_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_sla_deadline_at on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_sla_deadline_at_tier' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_sla_deadline_at_tier] ON [dashboard].[transaction_case] ([sla_deadline_at], [tier]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_sla_deadline_at_tier on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_tier' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_tier] ON [dashboard].[transaction_case] ([tier]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_tier on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_tier_ack_status' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_tier_ack_status] ON [dashboard].[transaction_case] ([tier], [ack_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_tier_ack_status on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_tier_entered_at' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_tier_entered_at] ON [dashboard].[transaction_case] ([tier_entered_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_tier_entered_at on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_tier_materiality' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_tier_materiality] ON [dashboard].[transaction_case] ([tier], [materiality]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_tier_materiality on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_uetr' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_uetr] ON [dashboard].[transaction_case] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_uetr on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transaction_case_value_date' AND object_id = OBJECT_ID(N'dashboard.transaction_case'))
BEGIN TRY
CREATE INDEX [IX_transaction_case_value_date] ON [dashboard].[transaction_case] ([value_date]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_transaction_case_value_date on dashboard.transaction_case: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_approval_records_ApproverKoreId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_approval_records'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_approval_records_ApproverKoreId] ON [treasury_crypto].[treasury_crypto_approval_records] ([ApproverKoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_approval_records_ApproverKoreId on treasury_crypto.treasury_crypto_approval_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_approval_records_TreasuryCryptoPaymentIntentId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_approval_records'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_approval_records_TreasuryCryptoPaymentIntentId] ON [treasury_crypto].[treasury_crypto_approval_records] ([TreasuryCryptoPaymentIntentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_approval_records_TreasuryCryptoPaymentIntentId on treasury_crypto.treasury_crypto_approval_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_approval_records_TreasuryCryptoPaymentIntentId_ApproverKoreId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_approval_records'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_treasury_crypto_approval_records_TreasuryCryptoPaymentIntentId_ApproverKoreId] ON [treasury_crypto].[treasury_crypto_approval_records] ([TreasuryCryptoPaymentIntentId], [ApproverKoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_approval_records_TreasuryCryptoPaymentIntentId_ApproverKoreId on treasury_crypto.treasury_crypto_approval_records: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_audit_trail_CorrelationId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_audit_trail'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_audit_trail_CorrelationId] ON [treasury_crypto].[treasury_crypto_audit_trail] ([CorrelationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_audit_trail_CorrelationId on treasury_crypto.treasury_crypto_audit_trail: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_audit_trail_CreatedAt' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_audit_trail'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_audit_trail_CreatedAt] ON [treasury_crypto].[treasury_crypto_audit_trail] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_audit_trail_CreatedAt on treasury_crypto.treasury_crypto_audit_trail: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_audit_trail_EntityType' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_audit_trail'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_audit_trail_EntityType] ON [treasury_crypto].[treasury_crypto_audit_trail] ([EntityType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_audit_trail_EntityType on treasury_crypto.treasury_crypto_audit_trail: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_audit_trail_EventType' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_audit_trail'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_audit_trail_EventType] ON [treasury_crypto].[treasury_crypto_audit_trail] ([EventType]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_audit_trail_EventType on treasury_crypto.treasury_crypto_audit_trail: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_fedwire_details_FedwireId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_fedwire_details'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_fedwire_details_FedwireId] ON [treasury_crypto].[treasury_crypto_fedwire_details] ([FedwireId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_fedwire_details_FedwireId on treasury_crypto.treasury_crypto_fedwire_details: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_fedwire_details_IMAD' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_fedwire_details'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_fedwire_details_IMAD] ON [treasury_crypto].[treasury_crypto_fedwire_details] ([IMAD]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_fedwire_details_IMAD on treasury_crypto.treasury_crypto_fedwire_details: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_fedwire_details_Status' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_fedwire_details'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_fedwire_details_Status] ON [treasury_crypto].[treasury_crypto_fedwire_details] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_fedwire_details_Status on treasury_crypto.treasury_crypto_fedwire_details: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_fedwire_details_TreasuryCryptoPaymentIntentId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_fedwire_details'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_treasury_crypto_fedwire_details_TreasuryCryptoPaymentIntentId] ON [treasury_crypto].[treasury_crypto_fedwire_details] ([TreasuryCryptoPaymentIntentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_fedwire_details_TreasuryCryptoPaymentIntentId on treasury_crypto.treasury_crypto_fedwire_details: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_liquidity_credits_CreditId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_liquidity_credits'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_liquidity_credits_CreditId] ON [treasury_crypto].[treasury_crypto_liquidity_credits] ([CreditId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_liquidity_credits_CreditId on treasury_crypto.treasury_crypto_liquidity_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_liquidity_credits_Status' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_liquidity_credits'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_liquidity_credits_Status] ON [treasury_crypto].[treasury_crypto_liquidity_credits] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_liquidity_credits_Status on treasury_crypto.treasury_crypto_liquidity_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_liquidity_credits_TreasuryCryptoPaymentIntentId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_liquidity_credits'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_treasury_crypto_liquidity_credits_TreasuryCryptoPaymentIntentId] ON [treasury_crypto].[treasury_crypto_liquidity_credits] ([TreasuryCryptoPaymentIntentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_liquidity_credits_TreasuryCryptoPaymentIntentId on treasury_crypto.treasury_crypto_liquidity_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_market_orders_ExternalOrderId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_market_orders'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_market_orders_ExternalOrderId] ON [treasury_crypto].[treasury_crypto_market_orders] ([ExternalOrderId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_market_orders_ExternalOrderId on treasury_crypto.treasury_crypto_market_orders: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_market_orders_OrderId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_market_orders'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_market_orders_OrderId] ON [treasury_crypto].[treasury_crypto_market_orders] ([OrderId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_market_orders_OrderId on treasury_crypto.treasury_crypto_market_orders: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_market_orders_Status' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_market_orders'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_market_orders_Status] ON [treasury_crypto].[treasury_crypto_market_orders] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_market_orders_Status on treasury_crypto.treasury_crypto_market_orders: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_market_orders_TreasuryCryptoLiquidityCreditId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_market_orders'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_treasury_crypto_market_orders_TreasuryCryptoLiquidityCreditId] ON [treasury_crypto].[treasury_crypto_market_orders] ([TreasuryCryptoLiquidityCreditId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_market_orders_TreasuryCryptoLiquidityCreditId on treasury_crypto.treasury_crypto_market_orders: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_payment_intents_CorrelationId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_payment_intents'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_treasury_crypto_payment_intents_CorrelationId] ON [treasury_crypto].[treasury_crypto_payment_intents] ([CorrelationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_payment_intents_CorrelationId on treasury_crypto.treasury_crypto_payment_intents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_payment_intents_CreatedAt' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_payment_intents'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_payment_intents_CreatedAt] ON [treasury_crypto].[treasury_crypto_payment_intents] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_payment_intents_CreatedAt on treasury_crypto.treasury_crypto_payment_intents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_payment_intents_IdempotencyKey' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_payment_intents'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_treasury_crypto_payment_intents_IdempotencyKey] ON [treasury_crypto].[treasury_crypto_payment_intents] ([IdempotencyKey]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_payment_intents_IdempotencyKey on treasury_crypto.treasury_crypto_payment_intents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_payment_intents_KoreId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_payment_intents'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_payment_intents_KoreId] ON [treasury_crypto].[treasury_crypto_payment_intents] ([KoreId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_payment_intents_KoreId on treasury_crypto.treasury_crypto_payment_intents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_payment_intents_Status' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_payment_intents'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_payment_intents_Status] ON [treasury_crypto].[treasury_crypto_payment_intents] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_payment_intents_Status on treasury_crypto.treasury_crypto_payment_intents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_state_transitions_TransitionedAt' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_state_transitions'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_state_transitions_TransitionedAt] ON [treasury_crypto].[treasury_crypto_state_transitions] ([TransitionedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_state_transitions_TransitionedAt on treasury_crypto.treasury_crypto_state_transitions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_state_transitions_TreasuryCryptoPaymentIntentId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_state_transitions'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_state_transitions_TreasuryCryptoPaymentIntentId] ON [treasury_crypto].[treasury_crypto_state_transitions] ([TreasuryCryptoPaymentIntentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_state_transitions_TreasuryCryptoPaymentIntentId on treasury_crypto.treasury_crypto_state_transitions: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_withdrawals_ExternalWithdrawalId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_withdrawals'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_withdrawals_ExternalWithdrawalId] ON [treasury_crypto].[treasury_crypto_withdrawals] ([ExternalWithdrawalId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_withdrawals_ExternalWithdrawalId on treasury_crypto.treasury_crypto_withdrawals: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_withdrawals_Status' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_withdrawals'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_withdrawals_Status] ON [treasury_crypto].[treasury_crypto_withdrawals] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_withdrawals_Status on treasury_crypto.treasury_crypto_withdrawals: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_withdrawals_TreasuryCryptoMarketOrderId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_withdrawals'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_treasury_crypto_withdrawals_TreasuryCryptoMarketOrderId] ON [treasury_crypto].[treasury_crypto_withdrawals] ([TreasuryCryptoMarketOrderId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_withdrawals_TreasuryCryptoMarketOrderId on treasury_crypto.treasury_crypto_withdrawals: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_withdrawals_TxId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_withdrawals'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_withdrawals_TxId] ON [treasury_crypto].[treasury_crypto_withdrawals] ([TxId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_withdrawals_TxId on treasury_crypto.treasury_crypto_withdrawals: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_crypto_withdrawals_WithdrawalId' AND object_id = OBJECT_ID(N'treasury_crypto.treasury_crypto_withdrawals'))
BEGIN TRY
CREATE INDEX [IX_treasury_crypto_withdrawals_WithdrawalId] ON [treasury_crypto].[treasury_crypto_withdrawals] ([WithdrawalId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_crypto_withdrawals_WithdrawalId on treasury_crypto.treasury_crypto_withdrawals: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_contacts_contact_type' AND object_id = OBJECT_ID(N'fabric.treasury_ops_contacts'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_contacts_contact_type] ON [fabric].[treasury_ops_contacts] ([contact_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_contacts_contact_type on fabric.treasury_ops_contacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_contacts_country' AND object_id = OBJECT_ID(N'fabric.treasury_ops_contacts'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_contacts_country] ON [fabric].[treasury_ops_contacts] ([country]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_contacts_country on fabric.treasury_ops_contacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_contacts_country_institution_name' AND object_id = OBJECT_ID(N'fabric.treasury_ops_contacts'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_contacts_country_institution_name] ON [fabric].[treasury_ops_contacts] ([country], [institution_name]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_contacts_country_institution_name on fabric.treasury_ops_contacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_contacts_country_status' AND object_id = OBJECT_ID(N'fabric.treasury_ops_contacts'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_contacts_country_status] ON [fabric].[treasury_ops_contacts] ([country], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_contacts_country_status on fabric.treasury_ops_contacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_contacts_institution_name' AND object_id = OBJECT_ID(N'fabric.treasury_ops_contacts'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_contacts_institution_name] ON [fabric].[treasury_ops_contacts] ([institution_name]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_contacts_institution_name on fabric.treasury_ops_contacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_contacts_ops_risk_flag' AND object_id = OBJECT_ID(N'fabric.treasury_ops_contacts'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_contacts_ops_risk_flag] ON [fabric].[treasury_ops_contacts] ([ops_risk_flag]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_contacts_ops_risk_flag on fabric.treasury_ops_contacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_contacts_status' AND object_id = OBJECT_ID(N'fabric.treasury_ops_contacts'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_contacts_status] ON [fabric].[treasury_ops_contacts] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_contacts_status on fabric.treasury_ops_contacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_contacts_swift_code' AND object_id = OBJECT_ID(N'fabric.treasury_ops_contacts'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_contacts_swift_code] ON [fabric].[treasury_ops_contacts] ([swift_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_contacts_swift_code on fabric.treasury_ops_contacts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_contact_id' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_contact_id] ON [fabric].[treasury_ops_outreach_logs] ([contact_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_contact_id on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_contact_id_created_at' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_contact_id_created_at] ON [fabric].[treasury_ops_outreach_logs] ([contact_id], [created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_contact_id_created_at on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_country' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_country] ON [fabric].[treasury_ops_outreach_logs] ([country]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_country on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_country_status' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_country_status] ON [fabric].[treasury_ops_outreach_logs] ([country], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_country_status on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_institution_name' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_institution_name] ON [fabric].[treasury_ops_outreach_logs] ([institution_name]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_institution_name on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_priority_level' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_priority_level] ON [fabric].[treasury_ops_outreach_logs] ([priority_level]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_priority_level on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_request_type' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_request_type] ON [fabric].[treasury_ops_outreach_logs] ([request_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_request_type on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_request_type_status' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_request_type_status] ON [fabric].[treasury_ops_outreach_logs] ([request_type], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_request_type_status on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_response_deadline' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_response_deadline] ON [fabric].[treasury_ops_outreach_logs] ([response_deadline]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_response_deadline on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_sla_breached' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_sla_breached] ON [fabric].[treasury_ops_outreach_logs] ([sla_breached]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_sla_breached on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_ops_outreach_logs_status' AND object_id = OBJECT_ID(N'fabric.treasury_ops_outreach_logs'))
BEGIN TRY
CREATE INDEX [IX_treasury_ops_outreach_logs_status] ON [fabric].[treasury_ops_outreach_logs] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_ops_outreach_logs_status on fabric.treasury_ops_outreach_logs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_override_posting_asserted_at' AND object_id = OBJECT_ID(N'treasury.treasury_override_posting'))
BEGIN TRY
CREATE INDEX [IX_treasury_override_posting_asserted_at] ON [treasury].[treasury_override_posting] ([asserted_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_override_posting_asserted_at on treasury.treasury_override_posting: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_override_posting_assertion_status' AND object_id = OBJECT_ID(N'treasury.treasury_override_posting'))
BEGIN TRY
CREATE INDEX [IX_treasury_override_posting_assertion_status] ON [treasury].[treasury_override_posting] ([assertion_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_override_posting_assertion_status on treasury.treasury_override_posting: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_override_posting_bank_swift' AND object_id = OBJECT_ID(N'treasury.treasury_override_posting'))
BEGIN TRY
CREATE INDEX [IX_treasury_override_posting_bank_swift] ON [treasury].[treasury_override_posting] ([bank_swift]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_override_posting_bank_swift on treasury.treasury_override_posting: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_override_posting_kore_id' AND object_id = OBJECT_ID(N'treasury.treasury_override_posting'))
BEGIN TRY
CREATE INDEX [IX_treasury_override_posting_kore_id] ON [treasury].[treasury_override_posting] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_override_posting_kore_id on treasury.treasury_override_posting: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_override_posting_ledger_truth_event_id' AND object_id = OBJECT_ID(N'treasury.treasury_override_posting'))
BEGIN TRY
CREATE INDEX [IX_treasury_override_posting_ledger_truth_event_id] ON [treasury].[treasury_override_posting] ([ledger_truth_event_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_override_posting_ledger_truth_event_id on treasury.treasury_override_posting: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_override_posting_vault_id' AND object_id = OBJECT_ID(N'treasury.treasury_override_posting'))
BEGIN TRY
CREATE INDEX [IX_treasury_override_posting_vault_id] ON [treasury].[treasury_override_posting] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_treasury_override_posting_vault_id on treasury.treasury_override_posting: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryApprovalRecords_TreasuryPaymentIntentId' AND object_id = OBJECT_ID(N'fabric.TreasuryApprovalRecords'))
BEGIN TRY
CREATE INDEX [IX_TreasuryApprovalRecords_TreasuryPaymentIntentId] ON [fabric].[TreasuryApprovalRecords] ([TreasuryPaymentIntentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TreasuryApprovalRecords_TreasuryPaymentIntentId on fabric.TreasuryApprovalRecords: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryCryptoPurchaseWithdrawals_MarketOrderId' AND object_id = OBJECT_ID(N'fabric.TreasuryCryptoPurchaseWithdrawals'))
BEGIN TRY
CREATE INDEX [IX_TreasuryCryptoPurchaseWithdrawals_MarketOrderId] ON [fabric].[TreasuryCryptoPurchaseWithdrawals] ([MarketOrderId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TreasuryCryptoPurchaseWithdrawals_MarketOrderId on fabric.TreasuryCryptoPurchaseWithdrawals: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryFedwireDetails_TreasuryPaymentIntentId' AND object_id = OBJECT_ID(N'fabric.TreasuryFedwireDetails'))
BEGIN TRY
CREATE INDEX [IX_TreasuryFedwireDetails_TreasuryPaymentIntentId] ON [fabric].[TreasuryFedwireDetails] ([TreasuryPaymentIntentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TreasuryFedwireDetails_TreasuryPaymentIntentId on fabric.TreasuryFedwireDetails: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryLiquidityCredits_TreasuryPaymentIntentId' AND object_id = OBJECT_ID(N'fabric.TreasuryLiquidityCredits'))
BEGIN TRY
CREATE INDEX [IX_TreasuryLiquidityCredits_TreasuryPaymentIntentId] ON [fabric].[TreasuryLiquidityCredits] ([TreasuryPaymentIntentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TreasuryLiquidityCredits_TreasuryPaymentIntentId on fabric.TreasuryLiquidityCredits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryMarketOrders_LiquidityCreditId' AND object_id = OBJECT_ID(N'fabric.TreasuryMarketOrders'))
BEGIN TRY
CREATE INDEX [IX_TreasuryMarketOrders_LiquidityCreditId] ON [fabric].[TreasuryMarketOrders] ([LiquidityCreditId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TreasuryMarketOrders_LiquidityCreditId on fabric.TreasuryMarketOrders: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryReservations_IdempotencyKey' AND object_id = OBJECT_ID(N'fabric.TreasuryReservations'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_TreasuryReservations_IdempotencyKey] ON [fabric].[TreasuryReservations] ([IdempotencyKey]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TreasuryReservations_IdempotencyKey on fabric.TreasuryReservations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryReservations_VaultId_CreatedAt' AND object_id = OBJECT_ID(N'fabric.TreasuryReservations'))
BEGIN TRY
CREATE INDEX [IX_TreasuryReservations_VaultId_CreatedAt] ON [fabric].[TreasuryReservations] ([VaultId], [CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TreasuryReservations_VaultId_CreatedAt on fabric.TreasuryReservations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryReservations_VaultId_Status_ExpiresAt' AND object_id = OBJECT_ID(N'fabric.TreasuryReservations'))
BEGIN TRY
CREATE INDEX [IX_TreasuryReservations_VaultId_Status_ExpiresAt] ON [fabric].[TreasuryReservations] ([VaultId], [Status], [ExpiresAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TreasuryReservations_VaultId_Status_ExpiresAt on fabric.TreasuryReservations: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_bank_code' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_bank_code] ON [ops].[txn_state] ([bank_code]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_bank_code on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_bank_code_current_state' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_bank_code_current_state] ON [ops].[txn_state] ([bank_code], [current_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_bank_code_current_state on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_beneficiary_id' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_beneficiary_id] ON [ops].[txn_state] ([beneficiary_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_beneficiary_id on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_case_id' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_case_id] ON [ops].[txn_state] ([case_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_case_id on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_correlation_id' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_correlation_id] ON [ops].[txn_state] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_correlation_id on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_created_at' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_created_at] ON [ops].[txn_state] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_created_at on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_current_state' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_current_state] ON [ops].[txn_state] ([current_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_current_state on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_current_state_sla_breached' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_current_state_sla_breached] ON [ops].[txn_state] ([current_state], [sla_breached]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_current_state_sla_breached on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_freeze_id' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_freeze_id] ON [ops].[txn_state] ([freeze_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_freeze_id on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_kore_id' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_txn_state_kore_id] ON [ops].[txn_state] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_kore_id on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_provider_id' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_provider_id] ON [ops].[txn_state] ([provider_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_provider_id on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_provider_id_current_state' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_provider_id_current_state] ON [ops].[txn_state] ([provider_id], [current_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_provider_id_current_state on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_sla_breached' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_sla_breached] ON [ops].[txn_state] ([sla_breached]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_sla_breached on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_source_vault_id' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_source_vault_id] ON [ops].[txn_state] ([source_vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_source_vault_id on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_transaction_id' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_transaction_id] ON [ops].[txn_state] ([transaction_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_transaction_id on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_uetr' AND object_id = OBJECT_ID(N'ops.txn_state'))
BEGIN TRY
CREATE INDEX [IX_txn_state_uetr] ON [ops].[txn_state] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_uetr on ops.txn_state: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_correlation_id' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_correlation_id] ON [ops].[txn_state_history] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_correlation_id on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_from_state' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_from_state] ON [ops].[txn_state_history] ([from_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_from_state on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_is_valid_transition' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_is_valid_transition] ON [ops].[txn_state_history] ([is_valid_transition]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_is_valid_transition on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_kore_id' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_kore_id] ON [ops].[txn_state_history] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_kore_id on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_kore_id_transition_at' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_kore_id_transition_at] ON [ops].[txn_state_history] ([kore_id], [transition_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_kore_id_transition_at on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_rule_id' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_rule_id] ON [ops].[txn_state_history] ([rule_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_rule_id on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_to_state' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_to_state] ON [ops].[txn_state_history] ([to_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_to_state on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_transition_at' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_transition_at] ON [ops].[txn_state_history] ([transition_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_transition_at on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_trigger_event_type' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_trigger_event_type] ON [ops].[txn_state_history] ([trigger_event_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_trigger_event_type on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_txn_state_id' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_txn_state_id] ON [ops].[txn_state_history] ([txn_state_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_txn_state_id on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_txn_state_history_txn_state_id_transition_at' AND object_id = OBJECT_ID(N'ops.txn_state_history'))
BEGIN TRY
CREATE INDEX [IX_txn_state_history_txn_state_id_transition_at] ON [ops].[txn_state_history] ([txn_state_id], [transition_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_txn_state_history_txn_state_id_transition_at on ops.txn_state_history: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_UccFilings_FilingNumber' AND object_id = OBJECT_ID(N'fabric.UccFilings'))
BEGIN TRY
CREATE INDEX [IX_UccFilings_FilingNumber] ON [fabric].[UccFilings] ([FilingNumber]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_UccFilings_FilingNumber on fabric.UccFilings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_UccFilings_Status' AND object_id = OBJECT_ID(N'fabric.UccFilings'))
BEGIN TRY
CREATE INDEX [IX_UccFilings_Status] ON [fabric].[UccFilings] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_UccFilings_Status on fabric.UccFilings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_UccFilings_VaultId' AND object_id = OBJECT_ID(N'fabric.UccFilings'))
BEGIN TRY
CREATE INDEX [IX_UccFilings_VaultId] ON [fabric].[UccFilings] ([VaultId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_UccFilings_VaultId on fabric.UccFilings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_UccFilings_VaultId_Status' AND object_id = OBJECT_ID(N'fabric.UccFilings'))
BEGIN TRY
CREATE INDEX [IX_UccFilings_VaultId_Status] ON [fabric].[UccFilings] ([VaultId], [Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_UccFilings_VaultId_Status on fabric.UccFilings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_UccFilings_VerificationStatus' AND object_id = OBJECT_ID(N'fabric.UccFilings'))
BEGIN TRY
CREATE INDEX [IX_UccFilings_VerificationStatus] ON [fabric].[UccFilings] ([VerificationStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_UccFilings_VerificationStatus on fabric.UccFilings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ULLComplianceBroadcasts_AMLStatus' AND object_id = OBJECT_ID(N'fabric.ULLComplianceBroadcasts'))
BEGIN TRY
CREATE INDEX [IX_ULLComplianceBroadcasts_AMLStatus] ON [fabric].[ULLComplianceBroadcasts] ([AMLStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ULLComplianceBroadcasts_AMLStatus on fabric.ULLComplianceBroadcasts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ULLComplianceBroadcasts_BroadcastId' AND object_id = OBJECT_ID(N'fabric.ULLComplianceBroadcasts'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_ULLComplianceBroadcasts_BroadcastId] ON [fabric].[ULLComplianceBroadcasts] ([BroadcastId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ULLComplianceBroadcasts_BroadcastId on fabric.ULLComplianceBroadcasts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ULLComplianceBroadcasts_EntityId' AND object_id = OBJECT_ID(N'fabric.ULLComplianceBroadcasts'))
BEGIN TRY
CREATE INDEX [IX_ULLComplianceBroadcasts_EntityId] ON [fabric].[ULLComplianceBroadcasts] ([EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ULLComplianceBroadcasts_EntityId on fabric.ULLComplianceBroadcasts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ULLComplianceBroadcasts_EntityId_Timestamp' AND object_id = OBJECT_ID(N'fabric.ULLComplianceBroadcasts'))
BEGIN TRY
CREATE INDEX [IX_ULLComplianceBroadcasts_EntityId_Timestamp] ON [fabric].[ULLComplianceBroadcasts] ([EntityId], [Timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ULLComplianceBroadcasts_EntityId_Timestamp on fabric.ULLComplianceBroadcasts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ULLComplianceBroadcasts_KYCStatus' AND object_id = OBJECT_ID(N'fabric.ULLComplianceBroadcasts'))
BEGIN TRY
CREATE INDEX [IX_ULLComplianceBroadcasts_KYCStatus] ON [fabric].[ULLComplianceBroadcasts] ([KYCStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ULLComplianceBroadcasts_KYCStatus on fabric.ULLComplianceBroadcasts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ULLComplianceBroadcasts_OFACScreeningStatus' AND object_id = OBJECT_ID(N'fabric.ULLComplianceBroadcasts'))
BEGIN TRY
CREATE INDEX [IX_ULLComplianceBroadcasts_OFACScreeningStatus] ON [fabric].[ULLComplianceBroadcasts] ([OFACScreeningStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ULLComplianceBroadcasts_OFACScreeningStatus on fabric.ULLComplianceBroadcasts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ULLComplianceBroadcasts_Timestamp' AND object_id = OBJECT_ID(N'fabric.ULLComplianceBroadcasts'))
BEGIN TRY
CREATE INDEX [IX_ULLComplianceBroadcasts_Timestamp] ON [fabric].[ULLComplianceBroadcasts] ([Timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_ULLComplianceBroadcasts_Timestamp on fabric.ULLComplianceBroadcasts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_UserMigrationHistory_MigrationId' AND object_id = OBJECT_ID(N'fabric.UserMigrationHistory'))
BEGIN TRY
CREATE INDEX [IX_UserMigrationHistory_MigrationId] ON [fabric].[UserMigrationHistory] ([MigrationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_UserMigrationHistory_MigrationId on fabric.UserMigrationHistory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_UserMigrationHistory_SandboxUserId_ProductionUserId' AND object_id = OBJECT_ID(N'fabric.UserMigrationHistory'))
BEGIN TRY
CREATE INDEX [IX_UserMigrationHistory_SandboxUserId_ProductionUserId] ON [fabric].[UserMigrationHistory] ([SandboxUserId], [ProductionUserId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_UserMigrationHistory_SandboxUserId_ProductionUserId on fabric.UserMigrationHistory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_classification' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE INDEX [IX_vault_forced_credits_classification] ON [fabric].[vault_forced_credits] ([classification]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_classification on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_correlation_id' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_vault_forced_credits_correlation_id] ON [fabric].[vault_forced_credits] ([correlation_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_correlation_id on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_created_at' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE INDEX [IX_vault_forced_credits_created_at] ON [fabric].[vault_forced_credits] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_created_at on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_created_at_status' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE INDEX [IX_vault_forced_credits_created_at_status] ON [fabric].[vault_forced_credits] ([created_at], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_created_at_status on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_currency' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE INDEX [IX_vault_forced_credits_currency] ON [fabric].[vault_forced_credits] ([currency]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_currency on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_status' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE INDEX [IX_vault_forced_credits_status] ON [fabric].[vault_forced_credits] ([status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_status on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_target_bank_name' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE INDEX [IX_vault_forced_credits_target_bank_name] ON [fabric].[vault_forced_credits] ([target_bank_name]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_target_bank_name on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_uetr' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE INDEX [IX_vault_forced_credits_uetr] ON [fabric].[vault_forced_credits] ([uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_uetr on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_vault_id' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE INDEX [IX_vault_forced_credits_vault_id] ON [fabric].[vault_forced_credits] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_vault_id on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_forced_credits_vault_id_status' AND object_id = OBJECT_ID(N'fabric.vault_forced_credits'))
BEGIN TRY
CREATE INDEX [IX_vault_forced_credits_vault_id_status] ON [fabric].[vault_forced_credits] ([vault_id], [status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_forced_credits_vault_id_status on fabric.vault_forced_credits: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_activated_at' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_activated_at] ON [card_issuance].[vault_instrument_bindings] ([activated_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_activated_at on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_binding_state' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_binding_state] ON [card_issuance].[vault_instrument_bindings] ([binding_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_binding_state on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_binding_state_spending_state' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_binding_state_spending_state] ON [card_issuance].[vault_instrument_bindings] ([binding_state], [spending_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_binding_state_spending_state on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_created_at' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_created_at] ON [card_issuance].[vault_instrument_bindings] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_created_at on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_instrument_type' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_instrument_type] ON [card_issuance].[vault_instrument_bindings] ([instrument_type]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_instrument_type on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_issued_card_id' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_issued_card_id] ON [card_issuance].[vault_instrument_bindings] ([issued_card_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_issued_card_id on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_issued_card_id_binding_state' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_issued_card_id_binding_state] ON [card_issuance].[vault_instrument_bindings] ([issued_card_id], [binding_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_issued_card_id_binding_state on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_kore_id' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_kore_id] ON [card_issuance].[vault_instrument_bindings] ([kore_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_kore_id on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_limits_profile_id' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_limits_profile_id] ON [card_issuance].[vault_instrument_bindings] ([limits_profile_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_limits_profile_id on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_spending_state' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_spending_state] ON [card_issuance].[vault_instrument_bindings] ([spending_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_spending_state on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_vault_id' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_vault_id] ON [card_issuance].[vault_instrument_bindings] ([vault_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_vault_id on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_vault_id_binding_state' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE INDEX [IX_vault_instrument_bindings_vault_id_binding_state] ON [card_issuance].[vault_instrument_bindings] ([vault_id], [binding_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_vault_id_binding_state on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_instrument_bindings_vault_id_issued_card_id' AND object_id = OBJECT_ID(N'card_issuance.vault_instrument_bindings'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_vault_instrument_bindings_vault_id_issued_card_id] ON [card_issuance].[vault_instrument_bindings] ([vault_id], [issued_card_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_vault_instrument_bindings_vault_id_issued_card_id on card_issuance.vault_instrument_bindings: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_created_at' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_created_at] ON [card_issuance].[virtual_card_mirrors] ([created_at]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_created_at on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_issued_card_id' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_issued_card_id] ON [card_issuance].[virtual_card_mirrors] ([issued_card_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_issued_card_id on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_issued_card_id_token_status' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_issued_card_id_token_status] ON [card_issuance].[virtual_card_mirrors] ([issued_card_id], [token_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_issued_card_id_token_status on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_mirror_group_id' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_mirror_group_id] ON [card_issuance].[virtual_card_mirrors] ([mirror_group_id]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_mirror_group_id on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_mirror_group_id_mirror_state' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_mirror_group_id_mirror_state] ON [card_issuance].[virtual_card_mirrors] ([mirror_group_id], [mirror_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_mirror_group_id_mirror_state on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_mirror_state' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_mirror_state] ON [card_issuance].[virtual_card_mirrors] ([mirror_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_mirror_state on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_token_status' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_token_status] ON [card_issuance].[virtual_card_mirrors] ([token_status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_token_status on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_virtual_token_ref' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_virtual_token_ref] ON [card_issuance].[virtual_card_mirrors] ([virtual_token_ref]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_virtual_token_ref on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_wallet_provider' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_wallet_provider] ON [card_issuance].[virtual_card_mirrors] ([wallet_provider]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_wallet_provider on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_wallet_provider_wallet_provisioning_state' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_wallet_provider_wallet_provisioning_state] ON [card_issuance].[virtual_card_mirrors] ([wallet_provider], [wallet_provisioning_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_wallet_provider_wallet_provisioning_state on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_virtual_card_mirrors_wallet_provisioning_state' AND object_id = OBJECT_ID(N'card_issuance.virtual_card_mirrors'))
BEGIN TRY
CREATE INDEX [IX_virtual_card_mirrors_wallet_provisioning_state] ON [card_issuance].[virtual_card_mirrors] ([wallet_provisioning_state]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_virtual_card_mirrors_wallet_provisioning_state on card_issuance.virtual_card_mirrors: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_deployments_Country' AND object_id = OBJECT_ID(N'fabric.bank_deployments'))
BEGIN TRY
CREATE INDEX [IX_bank_deployments_Country] ON [fabric].[bank_deployments] ([Country]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_deployments_Country on fabric.bank_deployments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_deployments_DeployedAt' AND object_id = OBJECT_ID(N'fabric.bank_deployments'))
BEGIN TRY
CREATE INDEX [IX_bank_deployments_DeployedAt] ON [fabric].[bank_deployments] ([DeployedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_deployments_DeployedAt on fabric.bank_deployments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_deployments_DeploymentId' AND object_id = OBJECT_ID(N'fabric.bank_deployments'))
BEGIN TRY
CREATE INDEX [IX_bank_deployments_DeploymentId] ON [fabric].[bank_deployments] ([DeploymentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_deployments_DeploymentId on fabric.bank_deployments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_deployments_InstitutionId' AND object_id = OBJECT_ID(N'fabric.bank_deployments'))
BEGIN TRY
CREATE INDEX [IX_bank_deployments_InstitutionId] ON [fabric].[bank_deployments] ([InstitutionId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_deployments_InstitutionId on fabric.bank_deployments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bank_deployments_SwiftBic' AND object_id = OBJECT_ID(N'fabric.bank_deployments'))
BEGIN TRY
CREATE INDEX [IX_bank_deployments_SwiftBic] ON [fabric].[bank_deployments] ([SwiftBic]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bank_deployments_SwiftBic on fabric.bank_deployments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_BankConsents_ConsentId' AND object_id = OBJECT_ID(N'fabric.BankConsents'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_BankConsents_ConsentId] ON [fabric].[BankConsents] ([ConsentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_BankConsents_ConsentId on fabric.BankConsents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_BankConsents_Provider_Status' AND object_id = OBJECT_ID(N'fabric.BankConsents'))
BEGIN TRY
CREATE INDEX [IX_BankConsents_Provider_Status] ON [fabric].[BankConsents] ([Provider], [Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_BankConsents_Provider_Status on fabric.BankConsents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_BankConsents_RedirectState' AND object_id = OBJECT_ID(N'fabric.BankConsents'))
BEGIN TRY
CREATE INDEX [IX_BankConsents_RedirectState] ON [fabric].[BankConsents] ([RedirectState]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_BankConsents_RedirectState on fabric.BankConsents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_BankConsents_Status' AND object_id = OBJECT_ID(N'fabric.BankConsents'))
BEGIN TRY
CREATE INDEX [IX_BankConsents_Status] ON [fabric].[BankConsents] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_BankConsents_Status on fabric.BankConsents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_BankConsents_UserId' AND object_id = OBJECT_ID(N'fabric.BankConsents'))
BEGIN TRY
CREATE INDEX [IX_BankConsents_UserId] ON [fabric].[BankConsents] ([UserId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_BankConsents_UserId on fabric.BankConsents: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bic_directory_Country' AND object_id = OBJECT_ID(N'fabric.bic_directory'))
BEGIN TRY
CREATE INDEX [IX_bic_directory_Country] ON [fabric].[bic_directory] ([Country]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bic_directory_Country on fabric.bic_directory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bic_directory_Country_Region' AND object_id = OBJECT_ID(N'fabric.bic_directory'))
BEGIN TRY
CREATE INDEX [IX_bic_directory_Country_Region] ON [fabric].[bic_directory] ([Country], [Region]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bic_directory_Country_Region on fabric.bic_directory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bic_directory_DeploymentComplete' AND object_id = OBJECT_ID(N'fabric.bic_directory'))
BEGIN TRY
CREATE INDEX [IX_bic_directory_DeploymentComplete] ON [fabric].[bic_directory] ([DeploymentComplete]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bic_directory_DeploymentComplete on fabric.bic_directory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bic_directory_FullyActivated' AND object_id = OBJECT_ID(N'fabric.bic_directory'))
BEGIN TRY
CREATE INDEX [IX_bic_directory_FullyActivated] ON [fabric].[bic_directory] ([FullyActivated]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bic_directory_FullyActivated on fabric.bic_directory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bic_directory_InstitutionId' AND object_id = OBJECT_ID(N'fabric.bic_directory'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_bic_directory_InstitutionId] ON [fabric].[bic_directory] ([InstitutionId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bic_directory_InstitutionId on fabric.bic_directory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bic_directory_PrimaryCurrency' AND object_id = OBJECT_ID(N'fabric.bic_directory'))
BEGIN TRY
CREATE INDEX [IX_bic_directory_PrimaryCurrency] ON [fabric].[bic_directory] ([PrimaryCurrency]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bic_directory_PrimaryCurrency on fabric.bic_directory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bic_directory_Region' AND object_id = OBJECT_ID(N'fabric.bic_directory'))
BEGIN TRY
CREATE INDEX [IX_bic_directory_Region] ON [fabric].[bic_directory] ([Region]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bic_directory_Region on fabric.bic_directory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bic_directory_SwiftBic' AND object_id = OBJECT_ID(N'fabric.bic_directory'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_bic_directory_SwiftBic] ON [fabric].[bic_directory] ([SwiftBic]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_bic_directory_SwiftBic on fabric.bic_directory: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_EscrowSettlements_BankInstructionReference' AND object_id = OBJECT_ID(N'fabric.EscrowSettlements'))
BEGIN TRY
CREATE INDEX [IX_EscrowSettlements_BankInstructionReference] ON [fabric].[EscrowSettlements] ([BankInstructionReference]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_EscrowSettlements_BankInstructionReference on fabric.EscrowSettlements: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_EscrowSettlements_FinalStatus' AND object_id = OBJECT_ID(N'fabric.EscrowSettlements'))
BEGIN TRY
CREATE INDEX [IX_EscrowSettlements_FinalStatus] ON [fabric].[EscrowSettlements] ([FinalStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_EscrowSettlements_FinalStatus on fabric.EscrowSettlements: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_EscrowSettlements_InitiatedAt' AND object_id = OBJECT_ID(N'fabric.EscrowSettlements'))
BEGIN TRY
CREATE INDEX [IX_EscrowSettlements_InitiatedAt] ON [fabric].[EscrowSettlements] ([InitiatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_EscrowSettlements_InitiatedAt on fabric.EscrowSettlements: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_EscrowSettlements_Uetr' AND object_id = OBJECT_ID(N'fabric.EscrowSettlements'))
BEGIN TRY
CREATE INDEX [IX_EscrowSettlements_Uetr] ON [fabric].[EscrowSettlements] ([Uetr]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_EscrowSettlements_Uetr on fabric.EscrowSettlements: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_global_deployment_runs_DeployedAt' AND object_id = OBJECT_ID(N'fabric.global_deployment_runs'))
BEGIN TRY
CREATE INDEX [IX_global_deployment_runs_DeployedAt] ON [fabric].[global_deployment_runs] ([DeployedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_global_deployment_runs_DeployedAt on fabric.global_deployment_runs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_global_deployment_runs_DeploymentId' AND object_id = OBJECT_ID(N'fabric.global_deployment_runs'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_global_deployment_runs_DeploymentId] ON [fabric].[global_deployment_runs] ([DeploymentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_global_deployment_runs_DeploymentId on fabric.global_deployment_runs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_LinkedBankAccounts_ConsentId' AND object_id = OBJECT_ID(N'fabric.LinkedBankAccounts'))
BEGIN TRY
CREATE INDEX [IX_LinkedBankAccounts_ConsentId] ON [fabric].[LinkedBankAccounts] ([ConsentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_LinkedBankAccounts_ConsentId on fabric.LinkedBankAccounts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_LinkedBankAccounts_ProviderAccountId_Provider' AND object_id = OBJECT_ID(N'fabric.LinkedBankAccounts'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_LinkedBankAccounts_ProviderAccountId_Provider] ON [fabric].[LinkedBankAccounts] ([ProviderAccountId], [Provider]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_LinkedBankAccounts_ProviderAccountId_Provider on fabric.LinkedBankAccounts: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_OpenBankingPayments_CreatedAt' AND object_id = OBJECT_ID(N'fabric.OpenBankingPayments'))
BEGIN TRY
CREATE INDEX [IX_OpenBankingPayments_CreatedAt] ON [fabric].[OpenBankingPayments] ([CreatedAt]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_OpenBankingPayments_CreatedAt on fabric.OpenBankingPayments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_OpenBankingPayments_PaymentId' AND object_id = OBJECT_ID(N'fabric.OpenBankingPayments'))
BEGIN TRY
CREATE UNIQUE INDEX [IX_OpenBankingPayments_PaymentId] ON [fabric].[OpenBankingPayments] ([PaymentId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_OpenBankingPayments_PaymentId on fabric.OpenBankingPayments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_OpenBankingPayments_SettlementStatus' AND object_id = OBJECT_ID(N'fabric.OpenBankingPayments'))
BEGIN TRY
CREATE INDEX [IX_OpenBankingPayments_SettlementStatus] ON [fabric].[OpenBankingPayments] ([SettlementStatus]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_OpenBankingPayments_SettlementStatus on fabric.OpenBankingPayments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_OpenBankingPayments_Status' AND object_id = OBJECT_ID(N'fabric.OpenBankingPayments'))
BEGIN TRY
CREATE INDEX [IX_OpenBankingPayments_Status] ON [fabric].[OpenBankingPayments] ([Status]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_OpenBankingPayments_Status on fabric.OpenBankingPayments: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TransactionErrorLogs_Context_EntityId' AND object_id = OBJECT_ID(N'fabric.TransactionErrorLogs'))
BEGIN TRY
CREATE INDEX [IX_TransactionErrorLogs_Context_EntityId] ON [fabric].[TransactionErrorLogs] ([Context], [EntityId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TransactionErrorLogs_Context_EntityId on fabric.TransactionErrorLogs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TransactionErrorLogs_CorrelationId' AND object_id = OBJECT_ID(N'fabric.TransactionErrorLogs'))
BEGIN TRY
CREATE INDEX [IX_TransactionErrorLogs_CorrelationId] ON [fabric].[TransactionErrorLogs] ([CorrelationId]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TransactionErrorLogs_CorrelationId on fabric.TransactionErrorLogs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TransactionErrorLogs_Timestamp' AND object_id = OBJECT_ID(N'fabric.TransactionErrorLogs'))
BEGIN TRY
CREATE INDEX [IX_TransactionErrorLogs_Timestamp] ON [fabric].[TransactionErrorLogs] ([Timestamp]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TransactionErrorLogs_Timestamp on fabric.TransactionErrorLogs: ' + ERROR_MESSAGE();
END CATCH
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TransactionErrorLogs_UserEmail' AND object_id = OBJECT_ID(N'fabric.TransactionErrorLogs'))
BEGIN TRY
CREATE INDEX [IX_TransactionErrorLogs_UserEmail] ON [fabric].[TransactionErrorLogs] ([UserEmail]);
END TRY
BEGIN CATCH
    PRINT 'skip index IX_TransactionErrorLogs_UserEmail on fabric.TransactionErrorLogs: ' + ERROR_MESSAGE();
END CATCH
GO
