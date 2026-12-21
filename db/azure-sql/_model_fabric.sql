-- ============================================================================
-- SUPERSEDED (2026-12-14, PR resync): this file is a historical model artifact.
-- It lags the current EF entity model (missing newer entities) and described
-- the pre-remediation PascalCase ops era. It is retained for provenance only.
--
-- Authoritative schema sources going forward:
--   1. Fabric.Data/Migrations/FabricDbContextModelSnapshot.cs  (EF model truth)
--   2. db/azure-sql/ numbered migration files                  (applied DDL)
-- Do NOT use this file as a comparison authority for drift audits — doing so
-- previously produced false missing-table/column claims.
-- ============================================================================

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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[asset_risk_scores] (
    [score_id] nvarchar(64) NOT NULL,
    [asset_id] nvarchar(64) NOT NULL,
    [overall_score] decimal(5,2) NOT NULL,
    [risk_tier] nvarchar(32) NOT NULL,
    [volatility_score] decimal(5,2) NOT NULL,
    [liquidity_depth_score] decimal(5,2) NOT NULL,
    [settlement_reliability_score] decimal(5,2) NOT NULL,
    [redemption_pressure_score] decimal(5,2) NOT NULL,
    [anomaly_signal_score] decimal(5,2) NOT NULL,
    [jurisdiction_risk_score] decimal(5,2) NOT NULL,
    [compliance_flag_score] decimal(5,2) NOT NULL,
    [issuer_health_score] decimal(5,2) NOT NULL,
    [scoring_inputs] nvarchar(max) NOT NULL,
    [factor_weights] nvarchar(max) NOT NULL,
    [triggered_controls] nvarchar(max) NOT NULL,
    [triggered_action] nvarchar(max) NOT NULL,
    [score_change] decimal(5,2) NOT NULL,
    [previous_tier] nvarchar(64) NOT NULL,
    [previous_score] decimal(5,2) NOT NULL,
    [evaluated_by] nvarchar(256) NOT NULL,
    [evidence_hash] nvarchar(max) NOT NULL,
    [evaluated_at] datetime2 NOT NULL,
    [computed_at] datetime2 NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_asset_risk_scores] PRIMARY KEY ([score_id])
);
GO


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
GO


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
GO


CREATE TABLE [fabric].[audit_events] (
    [id] uniqueidentifier NOT NULL,
    [event_type] nvarchar(100) NOT NULL,
    [entity_id] nvarchar(100) NOT NULL,
    [entity_type] nvarchar(100) NULL,
    [action] nvarchar(100) NULL,
    [user_id] nvarchar(100) NULL,
    [details_json] nvarchar(max) NULL,
    [timestamp] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_audit_events] PRIMARY KEY ([id])
);
GO


CREATE TABLE [fabric].[audit_ledger_reanchor] (
    [id] uniqueidentifier NOT NULL,
    [reanchor_job_id] nvarchar(100) NOT NULL,
    [operation_type] nvarchar(50) NOT NULL,
    [source_table] nvarchar(100) NOT NULL,
    [source_record_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(34) NULL,
    [vault_id] nvarchar(100) NULL,
    [ledger_account_id] nvarchar(100) NULL,
    [beneficiary_id] nvarchar(100) NULL,
    [uetr] nvarchar(36) NULL,
    [mt103_reference] nvarchar(100) NULL,
    [iso20022_msg_id] nvarchar(100) NULL,
    [amount] decimal(18,2) NULL,
    [currency] nvarchar(3) NULL,
    [anomaly_type] nvarchar(100) NOT NULL,
    [anomaly_description] nvarchar(1000) NULL,
    [repair_action] nvarchar(100) NOT NULL,
    [repair_details] nvarchar(max) NULL,
    [sql_executed] nvarchar(max) NULL,
    [affected_rows] int NOT NULL,
    [previous_kore_id] nvarchar(34) NULL,
    [new_kore_id] nvarchar(34) NULL,
    [previous_vault_id] nvarchar(100) NULL,
    [new_vault_id] nvarchar(100) NULL,
    [previous_beneficiary_id] nvarchar(100) NULL,
    [new_beneficiary_id] nvarchar(100) NULL,
    [operator_id] nvarchar(100) NOT NULL,
    [operator_name] nvarchar(255) NULL,
    [is_idempotent] bit NOT NULL,
    [idempotency_key] nvarchar(100) NULL,
    [was_already_repaired] bit NOT NULL,
    [success] bit NOT NULL,
    [error_message] nvarchar(1000) NULL,
    [kore_chain_anchor_hash] nvarchar(66) NULL,
    [ull_broadcast_id] nvarchar(100) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [completed_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_audit_ledger_reanchor] PRIMARY KEY ([id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [ops].[bank_profile] (
    [Id] uniqueidentifier NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [BankName] nvarchar(200) NOT NULL,
    [SwiftBic] nvarchar(11) NULL,
    [CountryCode] nvarchar(3) NULL,
    [FeedType] nvarchar(50) NOT NULL,
    [FeedSource] nvarchar(50) NULL,
    [FeedEndpoint] nvarchar(500) NULL,
    [FeedCredentialsKeyVaultRef] nvarchar(200) NULL,
    [FeedPollingIntervalMinutes] int NOT NULL,
    [FeedTimezone] nvarchar(50) NULL,
    [SlaProviderAckMinutes] int NOT NULL,
    [SlaBankCreditMinutes] int NOT NULL,
    [SlaStatementMinutes] int NOT NULL,
    [SlaResolutionMinutes] int NOT NULL,
    [CorrelationOrderJson] nvarchar(max) NULL,
    [ParsingRegexJson] nvarchar(max) NULL,
    [EscalationMatrixJson] nvarchar(max) NULL,
    [CircuitBreakerEnabled] bit NOT NULL,
    [CircuitBreakerFailureThreshold] int NOT NULL,
    [CircuitBreakerRecoveryTimeoutSeconds] int NOT NULL,
    [CircuitBreakerState] nvarchar(20) NULL,
    [CircuitBreakerLastFailureAt] datetime2 NULL,
    [CircuitBreakerFailureCount] int NOT NULL,
    [MaxTransactionAmount] decimal(18,4) NULL,
    [DailyLimit] decimal(18,4) NULL,
    [SupportedCurrenciesJson] nvarchar(max) NULL,
    [NotificationChannelsJson] nvarchar(max) NULL,
    [ContactEmail] nvarchar(200) NULL,
    [ContactPhone] nvarchar(50) NULL,
    [OperationsHoursJson] nvarchar(max) NULL,
    [HolidayCalendarJson] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [DeactivatedAt] datetime2 NULL,
    [DeactivatedReason] nvarchar(500) NULL,
    [MetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedAt] datetime2 NULL,
    [UpdatedBy] nvarchar(100) NULL,
    [RowVersion] rowversion NULL,
    CONSTRAINT [PK_bank_profile] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[beneficiaries] (
    [id] uniqueidentifier NOT NULL,
    [beneficiary_id] nvarchar(100) NOT NULL,
    [beneficiary_name] nvarchar(255) NOT NULL,
    [beneficiary_type] nvarchar(50) NULL,
    [account_number] nvarchar(50) NULL,
    [account_name] nvarchar(255) NULL,
    [iban] nvarchar(34) NULL,
    [bank_name] nvarchar(255) NULL,
    [bank_code] nvarchar(20) NULL,
    [swift_code] nvarchar(11) NULL,
    [routing_number] nvarchar(20) NULL,
    [branch_code] nvarchar(20) NULL,
    [country_code] nvarchar(2) NULL,
    [address] nvarchar(500) NULL,
    [city] nvarchar(100) NULL,
    [postal_code] nvarchar(20) NULL,
    [kore_id] nvarchar(34) NULL,
    [vault_id] nvarchar(100) NULL,
    [kyc_status] nvarchar(50) NULL,
    [aml_status] nvarchar(50) NULL,
    [sanctions_status] nvarchar(50) NULL,
    [is_verified] bit NOT NULL,
    [verified_at] datetime2 NULL,
    [verified_by] nvarchar(100) NULL,
    [is_active] bit NOT NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_beneficiaries] PRIMARY KEY ([id])
);
GO


CREATE TABLE [fabric].[BlackscreenAttestations] (
    [AttestationId] nvarchar(100) NOT NULL,
    [KoreId] nvarchar(200) NOT NULL,
    [Uetr] nvarchar(50) NOT NULL,
    [Trn] nvarchar(100) NOT NULL,
    [SourceModule] nvarchar(100) NOT NULL,
    [Environment] nvarchar(20) NOT NULL,
    [CanonicalHash] nvarchar(200) NOT NULL,
    [ArtifactHash] nvarchar(200) NOT NULL,
    [Signature] nvarchar(1000) NOT NULL,
    [SignatureKeyId] nvarchar(100) NOT NULL,
    [GeneratedAt] datetime2 NOT NULL,
    [RegisteredAt] datetime2 NOT NULL,
    [KipAnchorId] nvarchar(100) NULL,
    [UllAnchorId] nvarchar(100) NULL,
    [KesfContractId] nvarchar(100) NULL,
    [EscrowContractId] nvarchar(100) NULL,
    [OrchestratorWorkflowId] nvarchar(100) NULL,
    [AccountContextJson] nvarchar(max) NULL,
    [LayoutVersion] nvarchar(20) NOT NULL,
    [TrustProfile] nvarchar(50) NOT NULL,
    CONSTRAINT [PK_BlackscreenAttestations] PRIMARY KEY ([AttestationId])
);
GO


CREATE TABLE [fabric].[bond_records] (
    [id] uniqueidentifier NOT NULL,
    [bond_id] nvarchar(100) NOT NULL,
    [bond_type] nvarchar(100) NOT NULL,
    [face_value] decimal(18,2) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [beneficiary] nvarchar(255) NOT NULL,
    [counterparty] nvarchar(255) NOT NULL,
    [guarantor] nvarchar(255) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [issue_date] datetime2 NOT NULL,
    [maturity_date] datetime2 NOT NULL,
    [is_active] bit NOT NULL,
    [vault_id] nvarchar(100) NULL,
    [lloyds_policy_id] nvarchar(100) NULL,
    [lloyds_coverage_amount] decimal(18,2) NULL,
    [lloyds_max_value] decimal(18,2) NULL,
    [lloyds_claims_contact] nvarchar(255) NULL,
    [lloyds_claims_email] nvarchar(255) NULL,
    [lloyds_claims_phone] nvarchar(50) NULL,
    [binance_trading_symbol] nvarchar(50) NULL,
    [binance_trading_pair] nvarchar(50) NULL,
    [binance_current_price] decimal(18,8) NULL,
    [binance_volume_24h] decimal(18,2) NULL,
    [certificate_hash] nvarchar(255) NULL,
    [notarised_by] nvarchar(255) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_bond_records] PRIMARY KEY ([id])
);
GO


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
GO


CREATE TABLE [railsync].[canonical_payment] (
    [id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [direction] nvarchar(20) NOT NULL,
    [corridor] nvarchar(20) NOT NULL,
    [expected_gross_amount] decimal(20,4) NOT NULL,
    [expected_net_amount] decimal(20,4) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [payer_identifier] nvarchar(255) NULL,
    [payer_name] nvarchar(255) NULL,
    [payer_bic] nvarchar(11) NULL,
    [payee_identifier] nvarchar(255) NULL,
    [payee_name] nvarchar(255) NULL,
    [payee_bic] nvarchar(11) NULL,
    [sending_account] nvarchar(100) NULL,
    [receiving_account] nvarchar(100) NULL,
    [source_vault_id] nvarchar(100) NULL,
    [target_vault_id] nvarchar(100) NULL,
    [created_at] datetime2 NOT NULL,
    [value_date_expected] datetime2 NULL,
    [value_date_actual] datetime2 NULL,
    [classification] nvarchar(50) NOT NULL,
    [booking_instruction_id] nvarchar(100) NULL,
    [risk_flags_json] nvarchar(max) NULL,
    [finality_state] nvarchar(50) NOT NULL,
    [economic_finality] bit NOT NULL,
    [economic_finality_at] datetime2 NULL,
    [uetr] nvarchar(36) NULL,
    [trn] nvarchar(50) NULL,
    [rail] nvarchar(30) NOT NULL,
    [rail_reference] nvarchar(100) NULL,
    [rail_sync_state] nvarchar(50) NOT NULL,
    [rail_sync_state_entered_at] datetime2 NOT NULL,
    [previous_rail_sync_state] nvarchar(50) NULL,
    [nostro_account_ref] nvarchar(100) NULL,
    [gl_account_ref] nvarchar(100) NULL,
    [subledger_account_ref] nvarchar(100) NULL,
    [fee_model] nvarchar(10) NULL,
    [total_fees] decimal(18,4) NULL,
    [remittance_info] nvarchar(500) NULL,
    [correlation_id] uniqueidentifier NULL,
    [metadata_json] nvarchar(max) NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_canonical_payment] PRIMARY KEY ([id])
);
GO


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
GO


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
GO


CREATE TABLE [fabric].[CardRecords] (
    [Id] nvarchar(450) NOT NULL,
    [CardNumberHash] nvarchar(450) NOT NULL,
    [LastFourDigits] nvarchar(max) NOT NULL,
    [CardBrand] nvarchar(max) NOT NULL,
    [CardType] nvarchar(max) NOT NULL,
    [VaultId] nvarchar(450) NOT NULL,
    [CardholderName] nvarchar(max) NOT NULL,
    [CardholderEmail] nvarchar(max) NOT NULL,
    [CardholderPhone] nvarchar(max) NOT NULL,
    [HolderKoreId] nvarchar(max) NOT NULL,
    [Status] nvarchar(max) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsVirtual] bit NOT NULL,
    [IsPrimaryFunding] bit NOT NULL,
    [Balance] float NOT NULL,
    [AvailableBalance] float NOT NULL,
    [PendingBalance] float NOT NULL,
    [ExpiryMonth] int NULL,
    [ExpiryYear] int NULL,
    [AutoTopupEnabled] bit NOT NULL,
    [AutoTopupThreshold] float NOT NULL,
    [AutoTopupAmount] float NOT NULL,
    [DailyLimit] decimal(18,2) NULL,
    [WeeklyLimit] float NULL,
    [MonthlyLimit] decimal(18,2) NULL,
    [PerTransactionLimit] float NULL,
    [AtmDailyLimit] float NULL,
    [ThreeDSecureEnabled] bit NOT NULL,
    [ContactlessEnabled] bit NOT NULL,
    [OnlineTransactionsEnabled] bit NOT NULL,
    [InternationalTransactionsEnabled] bit NOT NULL,
    [AtmWithdrawalsEnabled] bit NOT NULL,
    [LedgerSyncEnabled] bit NOT NULL,
    [BalanceSyncEnabled] bit NOT NULL,
    [ThreeDSecureEnrollmentId] nvarchar(max) NOT NULL,
    [FundingSourceRegistrationId] nvarchar(max) NOT NULL,
    [ActivatedAt] datetime2 NULL,
    [BlockedAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [AuditTrail] nvarchar(max) NOT NULL,
    [MerchantRestrictions] nvarchar(max) NOT NULL,
    [NotificationPreferences] nvarchar(max) NOT NULL,
    [LastTransactionDate] datetime2 NULL,
    CONSTRAINT [PK_CardRecords] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[CardTransactions] (
    [Id] nvarchar(34) NOT NULL,
    [CardId] nvarchar(450) NOT NULL,
    [VaultId] nvarchar(450) NOT NULL,
    [TransactionType] nvarchar(max) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [SettlementType] nvarchar(max) NOT NULL,
    [SettlementId] nvarchar(450) NOT NULL,
    [SettlementStatus] nvarchar(max) NOT NULL,
    [BlockchainAnchorHash] nvarchar(max) NOT NULL,
    [Reference] nvarchar(max) NOT NULL,
    [TransactionStatus] nvarchar(450) NOT NULL,
    [AmlCheckPassed] bit NULL,
    [SanctionsCheckPassed] bit NULL,
    [KycVerificationPassed] bit NULL,
    [CreatedAt] datetime2 NOT NULL,
    [SettledAt] datetime2 NULL,
    [AuditTrail] nvarchar(max) NOT NULL,
    [MerchantName] nvarchar(max) NOT NULL,
    [MerchantCategory] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_CardTransactions] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[CardVaultPairings] (
    [Id] uniqueidentifier NOT NULL,
    [CardId] nvarchar(450) NOT NULL,
    [VaultId] nvarchar(450) NOT NULL,
    [PairingType] nvarchar(max) NOT NULL,
    [IsPrimaryFunding] bit NOT NULL,
    [Status] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    [DissolvedAt] datetime2 NULL,
    [DissolutionReason] nvarchar(max) NOT NULL,
    [AuditTrail] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_CardVaultPairings] PRIMARY KEY ([Id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[credit_lines] (
    [id] nvarchar(50) NOT NULL,
    [account_id] nvarchar(100) NOT NULL,
    [account_type] nvarchar(50) NOT NULL,
    [limit_amount] decimal(28,8) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [used_amount] decimal(28,8) NOT NULL,
    [available_amount] decimal(28,8) NOT NULL,
    [interest_rate] decimal(10,4) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [approved_at] datetime2 NOT NULL,
    [expires_at] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [operation_kore_id] nvarchar(100) NULL,
    [sovereign_certificate_id] nvarchar(100) NULL,
    [ull_broadcast_id] nvarchar(100) NULL,
    [funding_source_vault_id] nvarchar(100) NULL,
    [bank_name] nvarchar(200) NULL,
    [bank_swift_code] nvarchar(20) NULL,
    [account_number] nvarchar(100) NULL,
    [relationship_manager_name] nvarchar(200) NULL,
    [relationship_manager_email] nvarchar(200) NULL,
    [bank_officer_name] nvarchar(200) NULL,
    [bank_officer_email] nvarchar(200) NULL,
    [is_active] bit NOT NULL,
    [is_spendable] bit NOT NULL,
    [is_callable] bit NOT NULL,
    [is_monetisable] bit NOT NULL,
    [is_tradable] bit NOT NULL,
    CONSTRAINT [PK_credit_lines] PRIMARY KEY ([id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[crypto_wallets] (
    [id] uniqueidentifier NOT NULL,
    [wallet_id] nvarchar(100) NOT NULL,
    [user_id] nvarchar(100) NOT NULL,
    [wallet_name] nvarchar(255) NOT NULL,
    [wallet_type] nvarchar(50) NOT NULL,
    [chain_id] nvarchar(50) NOT NULL,
    [address] nvarchar(255) NOT NULL,
    [supported_networks] nvarchar(max) NULL,
    [status] nvarchar(50) NOT NULL,
    [is_active] bit NOT NULL,
    [vault_id] nvarchar(100) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_crypto_wallets] PRIMARY KEY ([id])
);
GO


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
GO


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
GO


CREATE TABLE [fabric].[entities] (
    [EntityId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EntityName] nvarchar(256) NOT NULL,
    [EntityClass] nvarchar(64) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [Tier] nvarchar(32) NOT NULL,
    [PrimaryDomain] nvarchar(256) NOT NULL,
    [AdminDomain] nvarchar(256) NOT NULL,
    [ApiCredentials] nvarchar(max) NOT NULL,
    [SigningKeys] nvarchar(max) NOT NULL,
    [AllowedScopes] nvarchar(max) NOT NULL,
    [RateLimits] nvarchar(max) NOT NULL,
    [IpAllowlist] nvarchar(max) NOT NULL,
    [PermissionTemplate] nvarchar(max) NOT NULL,
    [Contacts] nvarchar(max) NOT NULL,
    [EnabledModules] nvarchar(max) NOT NULL,
    [IntegrationConfig] nvarchar(max) NOT NULL,
    [CompliancePosture] nvarchar(max) NOT NULL,
    [SlaRules] nvarchar(max) NOT NULL,
    [RoutingLogic] nvarchar(max) NOT NULL,
    [AutomationTriggers] nvarchar(max) NOT NULL,
    [MonitoringThresholds] nvarchar(max) NOT NULL,
    [ApprovalRequirements] nvarchar(max) NOT NULL,
    [RiskModel] nvarchar(max) NOT NULL,
    [MaturityScore] decimal(5,2) NOT NULL,
    [RiskScore] decimal(5,2) NOT NULL,
    [DirectoryListed] bit NOT NULL,
    [ConfigVersion] int NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [ActivatedAt] datetime2 NULL,
    [SuspendedAt] datetime2 NULL,
    [DeactivatedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_entities] PRIMARY KEY ([EntityId])
);
GO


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
GO


CREATE TABLE [fabric].[entity_audit_trail] (
    [Id] bigint NOT NULL IDENTITY,
    [EntityId] nvarchar(64) NOT NULL,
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
    CONSTRAINT [PK_entity_audit_trail] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[entity_credential_maps] (
    [id] uniqueidentifier NOT NULL,
    [entity_id] nvarchar(128) NOT NULL,
    [entity_name] nvarchar(256) NOT NULL,
    [swift_bic] nvarchar(11) NULL,
    [ap_number] nvarchar(16) NULL,
    [has_treasury_license] bit NOT NULL,
    [has_blockchain_license] bit NOT NULL,
    [has_clearing_license] bit NOT NULL,
    [has_sovereignty_registration] bit NOT NULL,
    [has_cib_code] bit NOT NULL,
    [has_isin_agency] bit NOT NULL,
    [has_euroclear_membership] bit NOT NULL,
    [has_clearstream_membership] bit NOT NULL,
    [has_card_processor] bit NOT NULL,
    [card_bin_count] int NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    CONSTRAINT [PK_entity_credential_maps] PRIMARY KEY ([id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[fabric_institution_topologies] (
    [id] uniqueidentifier NOT NULL,
    [institution_key] nvarchar(64) NOT NULL,
    [display_name] nvarchar(200) NOT NULL,
    [bic] nvarchar(11) NULL,
    [evidence_source] nvarchar(1000) NOT NULL,
    [identity_status] nvarchar(40) NOT NULL,
    [topology_registration_status] nvarchar(40) NOT NULL,
    [external_trust_status] nvarchar(40) NOT NULL,
    [credential_status] nvarchar(40) NOT NULL,
    [fabric_ledger_status] nvarchar(40) NOT NULL,
    [readiness_blocker] nvarchar(1000) NULL,
    [transaction_execution_enabled] bit NOT NULL,
    [execution_mode] nvarchar(20) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_fabric_institution_topologies] PRIMARY KEY ([id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[FundingSourceConfigs] (
    [Id] nvarchar(450) NOT NULL,
    [PairingId] nvarchar(max) NOT NULL,
    [VaultId] nvarchar(max) NOT NULL,
    [CardId] nvarchar(max) NOT NULL,
    [IsPrimary] bit NOT NULL,
    [AutoTopUpEnabled] bit NOT NULL,
    [AutoTopUpThreshold] float NULL,
    [AutoTopUpAmount] float NULL,
    [NoLimitTopUp] bit NOT NULL,
    [DailyTopUpLimit] float NULL,
    [MonthlyTopUpLimit] float NULL,
    [FundingPriority] int NOT NULL,
    [FundingMode] nvarchar(max) NOT NULL,
    [SettlementType] nvarchar(max) NOT NULL,
    [Status] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [LastModified] datetime2 NOT NULL,
    [AuditTrail] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_FundingSourceConfigs] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[GatewayOverrides] (
    [Rail] nvarchar(50) NOT NULL,
    [Url] nvarchar(500) NOT NULL,
    [Method] nvarchar(100) NOT NULL,
    [SetAt] datetime2 NOT NULL,
    CONSTRAINT [PK_GatewayOverrides] PRIMARY KEY ([Rail])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[kore_id_anchors] (
    [id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(34) NOT NULL,
    [vault_id] nvarchar(100) NULL,
    [ledger_account_id] nvarchar(100) NULL,
    [beneficiary_id] nvarchar(100) NULL,
    [uetr] nvarchar(36) NULL,
    [mt103_reference] nvarchar(100) NULL,
    [iso20022_msg_id] nvarchar(100) NULL,
    [pacs008_msg_id] nvarchar(100) NULL,
    [payment_id] nvarchar(100) NULL,
    [settlement_reference] nvarchar(100) NULL,
    [anchor_type] nvarchar(50) NOT NULL,
    [anchor_status] nvarchar(50) NOT NULL,
    [amount] decimal(18,2) NULL,
    [currency] nvarchar(3) NULL,
    [source_system] nvarchar(100) NULL,
    [source_transaction_id] nvarchar(100) NULL,
    [is_reanchored] bit NOT NULL,
    [reanchor_job_id] nvarchar(100) NULL,
    [reanchored_at] datetime2 NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_kore_id_anchors] PRIMARY KEY ([id])
);
GO


CREATE TABLE [fabric].[KoreCurrencies] (
    [Code] nvarchar(3) NOT NULL,
    [Hex] nvarchar(3) NOT NULL,
    CONSTRAINT [PK_KoreCurrencies] PRIMARY KEY ([Code])
);
GO


CREATE TABLE [fabric].[KoreGuidRegistry] (
    [DisplayId] nvarchar(34) NOT NULL,
    [FullGuid] uniqueidentifier NOT NULL,
    [Metadata] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_KoreGuidRegistry] PRIMARY KEY ([DisplayId])
);
GO


CREATE TABLE [fabric].[KoreIdTypes] (
    [Code] nvarchar(2) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_KoreIdTypes] PRIMARY KEY ([Code])
);
GO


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
GO


CREATE TABLE [fabric].[KoreNationGenesisIdempotencyCache] (
    [CacheKey] nvarchar(500) NOT NULL,
    [ResultJson] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    CONSTRAINT [PK_KoreNationGenesisIdempotencyCache] PRIMARY KEY ([CacheKey])
);
GO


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
GO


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
GO


CREATE TABLE [fabric].[KoreNetConnectivityIdempotencyCache] (
    [Id] nvarchar(500) NOT NULL,
    [ServiceName] nvarchar(100) NOT NULL,
    [CacheKey] nvarchar(300) NOT NULL,
    [CachedValue] nvarchar(200) NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    CONSTRAINT [PK_KoreNetConnectivityIdempotencyCache] PRIMARY KEY ([Id])
);
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[KoreNetworkCurrents] (
    [Code] nvarchar(8) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_KoreNetworkCurrents] PRIMARY KEY ([Code])
);
GO


CREATE TABLE [fabric].[KoreNetworks] (
    [Code] nvarchar(5) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_KoreNetworks] PRIMARY KEY ([Code])
);
GO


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
GO


CREATE TABLE [fabric].[KoreTreasuries] (
    [Code] nvarchar(1) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_KoreTreasuries] PRIMARY KEY ([Code])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[LedgerFrozenKoreIds] (
    [KoreId] nvarchar(50) NOT NULL,
    [FrozenAt] datetimeoffset NOT NULL,
    [Reason] nvarchar(500) NOT NULL,
    CONSTRAINT [PK_LedgerFrozenKoreIds] PRIMARY KEY ([KoreId])
);
GO


CREATE TABLE [card_issuance].[limits_profiles] (
    [id] bigint NOT NULL IDENTITY,
    [profile_name] nvarchar(100) NOT NULL,
    [profile_description] nvarchar(1000) NULL,
    [program_code] nvarchar(100) NOT NULL,
    [daily_limit] decimal(18,2) NOT NULL,
    [per_transaction_limit] decimal(18,2) NOT NULL,
    [weekly_limit] decimal(18,2) NULL,
    [monthly_limit] decimal(18,2) NULL,
    [annual_limit] decimal(18,2) NULL,
    [currency] nvarchar(3) NOT NULL,
    [atm_allowed] bit NOT NULL,
    [atm_daily_limit] decimal(18,2) NULL,
    [atm_per_transaction_limit] decimal(18,2) NULL,
    [atm_weekly_limit] decimal(18,2) NULL,
    [online_allowed] bit NOT NULL,
    [online_daily_limit] decimal(18,2) NULL,
    [contactless_allowed] bit NOT NULL,
    [contactless_per_transaction_limit] decimal(18,2) NULL,
    [contactless_daily_limit] decimal(18,2) NULL,
    [international_allowed] bit NOT NULL,
    [international_daily_limit] decimal(18,2) NULL,
    [mcc_allowlist_json] nvarchar(max) NULL,
    [mcc_blocklist_json] nvarchar(max) NULL,
    [merchant_allowlist_json] nvarchar(max) NULL,
    [merchant_blocklist_json] nvarchar(max) NULL,
    [geo_rules_json] nvarchar(max) NULL,
    [velocity_rules_json] nvarchar(max) NULL,
    [time_based_rules_json] nvarchar(max) NULL,
    [risk_rules_json] nvarchar(max) NULL,
    [is_default] bit NOT NULL,
    [is_active] bit NOT NULL,
    [effective_from] datetime2 NULL,
    [effective_until] datetime2 NULL,
    [created_by] nvarchar(100) NULL,
    [approved_by] nvarchar(100) NULL,
    [approved_at] datetime2 NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_limits_profiles] PRIMARY KEY ([id])
);
GO


CREATE TABLE [fabric].[linked_bank_accounts] (
    [id] nvarchar(100) NOT NULL,
    [vault_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [role] nvarchar(50) NOT NULL,
    [account_name] nvarchar(255) NOT NULL,
    [bank_name] nvarchar(255) NOT NULL,
    [swift_code] nvarchar(11) NOT NULL,
    [account_number] nvarchar(50) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [jurisdiction] nvarchar(100) NOT NULL,
    [available_balance] decimal(18,2) NOT NULL,
    [pending_balance] decimal(18,2) NOT NULL,
    [is_reconciled] bit NOT NULL,
    [linked_at] datetime2 NOT NULL,
    [linked_by] nvarchar(255) NOT NULL,
    CONSTRAINT [PK_linked_bank_accounts] PRIMARY KEY ([id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[nostro_accounts] (
    [nostro_account_id] nvarchar(450) NOT NULL,
    [vault_id] nvarchar(450) NOT NULL,
    [bank_name] nvarchar(max) NOT NULL,
    [swift_code] nvarchar(450) NOT NULL,
    [account_number] nvarchar(max) NOT NULL,
    [currency] nvarchar(450) NOT NULL,
    [jurisdiction] nvarchar(max) NULL,
    [current_balance] float NOT NULL,
    [minimum_balance] float NOT NULL,
    [maximum_balance] float NOT NULL,
    [intermediary_bank] nvarchar(max) NULL,
    [intermediary_swift] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [is_active] bit NOT NULL,
    [is_reconciled] bit NOT NULL,
    [enable_auto_reconciliation] bit NOT NULL,
    [enable_real_time_settlement] bit NOT NULL,
    [authorized_signers] nvarchar(max) NULL,
    [pending_transactions] int NOT NULL,
    [pending_amount] float NOT NULL,
    [last_reconciliation_date] datetime2 NULL,
    [last_transaction_date] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [created_by] nvarchar(max) NULL,
    [kore_id] nvarchar(max) NULL,
    [account_role] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_nostro_accounts] PRIMARY KEY ([nostro_account_id])
);
GO


CREATE TABLE [fabric].[nostro_payment_authorizations] (
    [authorization_id] nvarchar(450) NOT NULL,
    [vault_id] nvarchar(450) NOT NULL,
    [nostro_account_id] nvarchar(450) NOT NULL,
    [payment_type] nvarchar(max) NOT NULL,
    [daily_limit] float NOT NULL,
    [transaction_limit] float NOT NULL,
    [allowed_currencies] nvarchar(max) NULL,
    [allowed_rails] nvarchar(max) NULL,
    [require_multi_signature] bit NOT NULL,
    [multi_signature_threshold] int NOT NULL,
    [authorized_signers] nvarchar(max) NULL,
    [enable_auto_approval] bit NOT NULL,
    [enable_compliance_checks] bit NOT NULL,
    [status] nvarchar(max) NULL,
    [is_active] bit NOT NULL,
    [activated_at] datetime2 NOT NULL,
    [expires_at] datetime2 NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_nostro_payment_authorizations] PRIMARY KEY ([authorization_id])
);
GO


CREATE TABLE [fabric].[nostro_transactions] (
    [transaction_id] nvarchar(450) NOT NULL,
    [payment_id] nvarchar(450) NOT NULL,
    [uetr] nvarchar(450) NOT NULL,
    [source_vault_id] nvarchar(450) NOT NULL,
    [target_nostro_account_id] nvarchar(450) NOT NULL,
    [amount] float NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [payment_reference] nvarchar(max) NOT NULL,
    [payment_purpose] nvarchar(max) NOT NULL,
    [status] nvarchar(450) NOT NULL,
    [swift_mt103] nvarchar(max) NOT NULL,
    [pacs008_message] nvarchar(max) NOT NULL,
    [comprehensive_pdf_path] nvarchar(max) NOT NULL,
    [executed_at] datetime2 NOT NULL,
    [settlement_date] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [signers] nvarchar(max) NOT NULL,
    [enable_t0_settlement] bit NOT NULL,
    CONSTRAINT [PK_nostro_transactions] PRIMARY KEY ([transaction_id])
);
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[onboarding_cases] (
    [case_id] nvarchar(64) NOT NULL,
    [entity_type] int NOT NULL,
    [target_platforms] nvarchar(max) NOT NULL,
    [state] int NOT NULL,
    [risk_score] decimal(5,2) NOT NULL,
    [risk_tier] int NOT NULL,
    [submitted_payload_ref] nvarchar(512) NOT NULL,
    [negotiated_capabilities_ref] nvarchar(512) NOT NULL,
    [capability_contract_ref] nvarchar(512) NOT NULL,
    [entity_name] nvarchar(256) NOT NULL,
    [entity_class] nvarchar(64) NOT NULL,
    [jurisdiction_country] nvarchar(128) NOT NULL,
    [registration_number] nvarchar(128) NOT NULL,
    [domain_name] nvarchar(256) NOT NULL,
    [website] nvarchar(256) NOT NULL,
    [contact_email] nvarchar(256) NOT NULL,
    [payload_json] nvarchar(max) NOT NULL,
    [metadata_json] nvarchar(max) NOT NULL,
    [owner] nvarchar(256) NOT NULL,
    [reviewers] nvarchar(max) NOT NULL,
    [idempotency_key] nvarchar(128) NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    [payload_signature] nvarchar(512) NOT NULL,
    [source_ip] nvarchar(64) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    [submitted_at] datetime2 NULL,
    [reviewed_at] datetime2 NULL,
    [approved_at] datetime2 NULL,
    [provisioned_at] datetime2 NULL,
    [activated_at] datetime2 NULL,
    [rolled_back_at] datetime2 NULL,
    CONSTRAINT [PK_onboarding_cases] PRIMARY KEY ([case_id])
);
GO


CREATE TABLE [fabric].[onboarding_state_events] (
    [id] bigint NOT NULL IDENTITY,
    [case_id] nvarchar(64) NOT NULL,
    [from_state] int NOT NULL,
    [to_state] int NOT NULL,
    [reason] nvarchar(1024) NOT NULL,
    [actor] nvarchar(256) NOT NULL,
    [actor_signature] nvarchar(512) NOT NULL,
    [audit_hash] nvarchar(64) NOT NULL,
    [ip_address] nvarchar(64) NOT NULL,
    [metadata_json] nvarchar(max) NOT NULL,
    [transitioned_at] datetime2 NOT NULL,
    CONSTRAINT [PK_onboarding_state_events] PRIMARY KEY ([id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [settlement].[payment] (
    [id] uniqueidentifier NOT NULL,
    [kore_id] uniqueidentifier NOT NULL,
    [rail] nvarchar(20) NOT NULL,
    [amount] decimal(20,2) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [current_state] nvarchar(50) NOT NULL,
    [visibility_state] nvarchar(30) NOT NULL,
    [is_frozen] bit NOT NULL,
    [frozen_at] datetime2 NULL,
    [freeze_reason] nvarchar(500) NULL,
    [instruction_id] nvarchar(100) NULL,
    [end_to_end_id] nvarchar(100) NULL,
    [uetr] uniqueidentifier NULL,
    [fedwire_ref] nvarchar(50) NULL,
    [sender_institution] nvarchar(255) NULL,
    [receiver_institution] nvarchar(255) NULL,
    [sender_account_ref] nvarchar(255) NULL,
    [receiver_account_ref] nvarchar(255) NULL,
    [source_vault_id] nvarchar(100) NULL,
    [target_vault_id] nvarchar(100) NULL,
    [beneficiary_name] nvarchar(255) NULL,
    [beneficiary_account] nvarchar(100) NULL,
    [description] nvarchar(500) NULL,
    [metadata_json] nvarchar(max) NULL,
    [correlation_id] uniqueidentifier NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_payment] PRIMARY KEY ([id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[regulatory_restrictions] (
    [restriction_id] uniqueidentifier NOT NULL,
    [entity_id] nvarchar(100) NULL,
    [restriction_type] nvarchar(100) NOT NULL,
    [reason] nvarchar(1000) NULL,
    [created_at] datetime2 NOT NULL,
    [regulatory_reference] nvarchar(200) NULL,
    [sanctions_program] nvarchar(200) NULL,
    [fedwire_ref] nvarchar(100) NULL,
    [sla_deadline] datetime2 NULL,
    [source] nvarchar(50) NOT NULL,
    [is_active] bit NOT NULL,
    [updated_at] datetime2 NULL,
    [deactivated_at] datetime2 NULL,
    [deactivated_by] nvarchar(100) NULL,
    [entity_name] nvarchar(200) NULL,
    [reporting_entity_name] nvarchar(200) NULL,
    [target_entity_name] nvarchar(200) NULL,
    [reference_entity_name] nvarchar(200) NULL,
    [reported_by] nvarchar(200) NULL,
    CONSTRAINT [PK_regulatory_restrictions] PRIMARY KEY ([restriction_id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[SatoshiIdempotencyCache] (
    [CacheKey] nvarchar(500) NOT NULL,
    [ResultJson] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    CONSTRAINT [PK_SatoshiIdempotencyCache] PRIMARY KEY ([CacheKey])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [ops].[sentinel_rule] (
    [Id] uniqueidentifier NOT NULL,
    [RuleCode] nvarchar(100) NOT NULL,
    [RuleName] nvarchar(200) NOT NULL,
    [Description] nvarchar(2000) NULL,
    [RuleCategory] nvarchar(50) NOT NULL,
    [RuleType] nvarchar(50) NOT NULL,
    [TriggerEventTypesJson] nvarchar(max) NOT NULL,
    [ConditionExpression] nvarchar(max) NOT NULL,
    [ConditionParametersJson] nvarchar(max) NULL,
    [ActionType] nvarchar(50) NOT NULL,
    [ActionParametersJson] nvarchar(max) NULL,
    [TargetState] nvarchar(50) NULL,
    [Priority] int NOT NULL,
    [Severity] nvarchar(20) NULL,
    [BankCodesJson] nvarchar(max) NULL,
    [ProviderIdsJson] nvarchar(max) NULL,
    [MinAmount] decimal(18,4) NULL,
    [MaxAmount] decimal(18,4) NULL,
    [CurrenciesJson] nvarchar(max) NULL,
    [CooldownSeconds] int NULL,
    [MaxExecutionsPerHour] int NULL,
    [DedupeWindowSeconds] int NULL,
    [RequiresApproval] bit NOT NULL,
    [ApprovalRolesJson] nvarchar(max) NULL,
    [NotificationChannelsJson] nvarchar(max) NULL,
    [NotificationTemplate] nvarchar(500) NULL,
    [IsEnabled] bit NOT NULL,
    [EnabledAt] datetime2 NULL,
    [DisabledAt] datetime2 NULL,
    [DisabledReason] nvarchar(500) NULL,
    [EffectiveFrom] datetime2 NULL,
    [EffectiveUntil] datetime2 NULL,
    [ExecutionCount] bigint NOT NULL,
    [LastExecutedAt] datetime2 NULL,
    [LastExecutionResult] nvarchar(50) NULL,
    [MetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedAt] datetime2 NULL,
    [UpdatedBy] nvarchar(100) NULL,
    [RowVersion] rowversion NULL,
    CONSTRAINT [PK_sentinel_rule] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[Sequences] (
    [Type] nvarchar(450) NOT NULL,
    [MonthYear] nvarchar(450) NOT NULL,
    [CurrentId] int NOT NULL,
    CONSTRAINT [PK_Sequences] PRIMARY KEY ([Type], [MonthYear])
);
GO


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
GO


CREATE TABLE [settlement_authority].[settlement_authority_bank_acks] (
    [Id] bigint NOT NULL IDENTITY,
    [AckId] nvarchar(36) NOT NULL,
    [EventId] nvarchar(36) NOT NULL,
    [KoreId] nvarchar(34) NOT NULL,
    [UETR] nvarchar(36) NULL,
    [AckType] nvarchar(50) NOT NULL,
    [BankName] nvarchar(100) NOT NULL,
    [BankSwift] nvarchar(20) NULL,
    [AckStatus] nvarchar(50) NOT NULL,
    [AckReference] nvarchar(100) NULL,
    [AckCode] nvarchar(50) NULL,
    [AckMessage] nvarchar(500) NULL,
    [Rail] nvarchar(50) NOT NULL,
    [MessageType] nvarchar(50) NOT NULL,
    [Amount] decimal(38,2) NULL,
    [Currency] nvarchar(3) NULL,
    [AckReceivedAt] datetime2 NOT NULL,
    [IsPositiveAck] bit NOT NULL,
    [IsSettlementFinal] bit NOT NULL,
    [TriggersDeterministicPosting] bit NOT NULL,
    [RawAckPayload] nvarchar(max) NULL,
    [ParsedAckData] nvarchar(max) NULL,
    [AckHash] nvarchar(128) NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_bank_acks] PRIMARY KEY ([Id])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[settlement_transactions] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] nvarchar(100) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [gl_posted] bit NOT NULL,
    [amount] decimal(18,2) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [customer_id] nvarchar(100) NULL,
    [customer_name] nvarchar(255) NULL,
    [bank_name] nvarchar(255) NULL,
    [bank_swift] nvarchar(11) NULL,
    [vault_id] nvarchar(100) NULL,
    [settlement_reference] nvarchar(100) NULL,
    [uetr] nvarchar(36) NULL,
    [account_number] nvarchar(50) NULL,
    [branch_code] nvarchar(20) NULL,
    [gl_account] nvarchar(50) NULL,
    [description] nvarchar(500) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [settled_at] datetime2 NULL,
    [posted_at] datetime2 NULL,
    [reconciled_at] datetime2 NULL,
    [last_error] nvarchar(1000) NULL,
    [retry_count] int NOT NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_settlement_transactions] PRIMARY KEY ([id])
);
GO


CREATE TABLE [fabric].[SettlementProvenTimes] (
    [KoreId] nvarchar(200) NOT NULL,
    [ProvenAt] datetime2 NOT NULL,
    CONSTRAINT [PK_SettlementProvenTimes] PRIMARY KEY ([KoreId])
);
GO


CREATE TABLE [fabric].[ShadowLedgerEntries] (
    [EntryId] nvarchar(50) NOT NULL,
    [KoreId] nvarchar(50) NOT NULL,
    [VaultId] nvarchar(100) NOT NULL,
    [EntryType] nvarchar(100) NOT NULL,
    [Amount] numeric(28,8) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [Direction] nvarchar(20) NOT NULL,
    [CreatedAt] datetimeoffset NOT NULL,
    [PreviousEntryHash] nvarchar(128) NULL,
    [EntryHash] nvarchar(128) NOT NULL,
    [BalanceAfter] numeric(28,8) NOT NULL,
    CONSTRAINT [PK_ShadowLedgerEntries] PRIMARY KEY ([EntryId])
);
GO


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
GO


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
GO


CREATE TABLE [fabric].[StagedTransactions] (
    [Id] uniqueidentifier NOT NULL,
    [VaultId] nvarchar(128) NOT NULL,
    [Type] nvarchar(32) NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(16) NOT NULL,
    [State] int NOT NULL,
    [PreparedAt] datetimeoffset NOT NULL,
    [ExpiresAt] datetimeoffset NULL,
    [PreparedBy] nvarchar(128) NULL,
    [ApprovalsJson] nvarchar(max) NULL,
    [MetadataJson] nvarchar(max) NULL,
    [RowVersion] rowversion NULL,
    CONSTRAINT [PK_StagedTransactions] PRIMARY KEY ([Id])
);
GO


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
GO


CREATE TABLE [teams].[teams_case] (
    [id] uniqueidentifier NOT NULL,
    [kore_id] uniqueidentifier NOT NULL,
    [uetr] uniqueidentifier NULL,
    [trn] nvarchar(64) NULL,
    [bank] nvarchar(64) NOT NULL,
    [severity] int NOT NULL,
    [state] int NOT NULL,
    [current_milestone] nvarchar(32) NULL,
    [teams_team_id] nvarchar(128) NOT NULL,
    [teams_channel_id] nvarchar(128) NOT NULL,
    [teams_message_id] nvarchar(128) NULL,
    [teams_web_url] nvarchar(1024) NULL,
    [amount] decimal(18,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [human_summary] nvarchar(2000) NULL,
    [next_action] nvarchar(500) NULL,
    [pack_url] nvarchar(1024) NULL,
    [case_url] nvarchar(1024) NULL,
    [correlation_id] uniqueidentifier NULL,
    [event_type] nvarchar(64) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [resolved_at] datetime2 NULL,
    [resolved_by] nvarchar(256) NULL,
    [resolution_proof] nvarchar(1024) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_teams_case] PRIMARY KEY ([id])
);
GO


CREATE TABLE [fabric].[tenant_credentials] (
    [CredentialId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [CredentialType] nvarchar(64) NOT NULL,
    [AdminEmail] nvarchar(256) NOT NULL,
    [AdminName] nvarchar(256) NOT NULL,
    [JwtConfig] nvarchar(max) NOT NULL,
    [MtlsCertificateInfo] nvarchar(max) NOT NULL,
    [LickSignatureConfig] nvarchar(max) NOT NULL,
    [MfaEnabled] bit NOT NULL,
    [DeviceTrustEnabled] bit NOT NULL,
    [IpAllowlist] nvarchar(max) NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'active',
    [IssuedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    [RevokedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_tenant_credentials] PRIMARY KEY ([CredentialId])
);
GO


CREATE TABLE [fabric].[tenant_provisions] (
    [TenantId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [InstitutionName] nvarchar(256) NOT NULL,
    [BankSlug] nvarchar(128) NOT NULL,
    [PrimaryDomain] nvarchar(256) NOT NULL,
    [AdminDomain] nvarchar(256) NOT NULL,
    [Status] nvarchar(32) NOT NULL DEFAULT N'pending',
    [DirectoryListing] nvarchar(max) NOT NULL,
    [OnboardingPortals] nvarchar(max) NOT NULL,
    [DnsRecords] nvarchar(max) NOT NULL,
    [TlsCertificates] nvarchar(max) NOT NULL,
    [IngressConfig] nvarchar(max) NOT NULL,
    [ProvisionedBy] nvarchar(64) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [ActivatedAt] datetime2 NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_tenant_provisions] PRIMARY KEY ([TenantId])
);
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[TreasuryRecipients] (
    [RecipientId] nvarchar(50) NOT NULL,
    [RecipientCode] nvarchar(50) NOT NULL,
    [RecipientType] nvarchar(100) NOT NULL,
    [Name] nvarchar(200) NOT NULL,
    [ExternalReference] nvarchar(200) NOT NULL,
    [Provider] nvarchar(100) NULL,
    [AccountIdentifier] nvarchar(200) NULL,
    [Notes] nvarchar(1000) NULL,
    [KycStatus] nvarchar(50) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [Metadata] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    [CreatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_TreasuryRecipients] PRIMARY KEY ([RecipientId])
);
GO


CREATE TABLE [fabric].[TreasuryReservations] (
    [ReservationId] nvarchar(50) NOT NULL,
    [VaultId] nvarchar(50) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Status] nvarchar(20) NOT NULL,
    [IdempotencyKey] nvarchar(300) NOT NULL,
    [RequestHash] nvarchar(128) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NOT NULL,
    [CommittedAt] datetime2 NULL,
    [ReleasedAt] datetime2 NULL,
    [CorrelationId] nvarchar(100) NULL,
    [Metadata] nvarchar(max) NULL,
    [Purpose] nvarchar(200) NOT NULL,
    [Reference] nvarchar(100) NULL,
    [InitiatedBy] nvarchar(100) NULL,
    [ReservedAt] datetime2 NULL,
    [CompletedAt] datetime2 NULL,
    CONSTRAINT [PK_TreasuryReservations] PRIMARY KEY ([ReservationId])
);
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[TreasuryTransfers] (
    [TransferId] nvarchar(50) NOT NULL,
    [FromVaultId] nvarchar(50) NOT NULL,
    [ToRecipientCode] nvarchar(50) NOT NULL,
    [ReservationId] nvarchar(50) NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [TransferType] nvarchar(50) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [Provider] nvarchar(100) NULL,
    [Method] nvarchar(100) NULL,
    [DestinationDetails] nvarchar(max) NULL,
    [Metadata] nvarchar(max) NULL,
    [ProviderReference] nvarchar(200) NULL,
    [Uetr] nvarchar(36) NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [LastError] nvarchar(max) NULL,
    [WebhookUrl] nvarchar(200) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [FailedAt] datetime2 NULL,
    [InitiatedBy] nvarchar(100) NULL,
    [AttemptCount] int NOT NULL,
    [ProcessingLeaseUntil] datetime2 NULL,
    [MovementStatus] nvarchar(20) NULL,
    CONSTRAINT [PK_TreasuryTransfers] PRIMARY KEY ([TransferId])
);
GO


CREATE TABLE [fabric].[TreasuryWhitelistedWallets] (
    [Id] uniqueidentifier NOT NULL,
    [Address] nvarchar(42) NOT NULL,
    [Network] nvarchar(20) NOT NULL,
    [Label] nvarchar(200) NOT NULL,
    [AddedByKoreId] nvarchar(100) NOT NULL,
    [AddedAt] datetime2 NOT NULL,
    [IsActive] bit NOT NULL,
    [DeactivatedAt] datetime2 NULL,
    [DeactivatedByKoreId] nvarchar(100) NULL,
    [Notes] nvarchar(500) NULL,
    [SanctionsScreened] bit NOT NULL,
    [LastSanctionsCheckAt] datetime2 NULL,
    CONSTRAINT [PK_TreasuryWhitelistedWallets] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [ops].[txn_state] (
    [Id] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(50) NOT NULL,
    [CorrelationId] nvarchar(100) NOT NULL,
    [CurrentState] nvarchar(50) NOT NULL,
    [PreviousState] nvarchar(50) NULL,
    [StateEnteredAt] datetime2 NOT NULL,
    [StateExitedAt] datetime2 NULL,
    [TransactionId] nvarchar(100) NULL,
    [ProviderId] nvarchar(50) NULL,
    [ProviderReference] nvarchar(255) NULL,
    [BankCode] nvarchar(20) NULL,
    [BankReference] nvarchar(255) NULL,
    [Uetr] nvarchar(50) NULL,
    [Trn] nvarchar(50) NULL,
    [Amount] decimal(18,4) NULL,
    [Currency] nvarchar(10) NULL,
    [BeneficiaryId] nvarchar(100) NULL,
    [BeneficiaryName] nvarchar(255) NULL,
    [SourceVaultId] nvarchar(50) NULL,
    [EscalationLevel] int NOT NULL,
    [SlaDeadlineProviderAck] datetime2 NULL,
    [SlaDeadlineBankCredit] datetime2 NULL,
    [SlaDeadlineStatement] datetime2 NULL,
    [SlaDeadlineResolution] datetime2 NULL,
    [SlaBreached] bit NOT NULL,
    [SlaBreachType] nvarchar(50) NULL,
    [SlaBreachedAt] datetime2 NULL,
    [FreezeId] nvarchar(100) NULL,
    [KillSwitchId] uniqueidentifier NULL,
    [CaseId] nvarchar(100) NULL,
    [MismatchId] uniqueidentifier NULL,
    [EvidencePackId] uniqueidentifier NULL,
    [LastEventId] uniqueidentifier NULL,
    [LastEventType] nvarchar(100) NULL,
    [LastEventAt] datetime2 NULL,
    [TransitionCount] int NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedAt] datetime2 NULL,
    [UpdatedBy] nvarchar(100) NULL,
    [RowVersion] rowversion NULL,
    CONSTRAINT [PK_txn_state] PRIMARY KEY ([Id])
);
GO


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
GO


CREATE TABLE [fabric].[ULLSnapshots] (
    [Id] uniqueidentifier NOT NULL,
    [VaultId] nvarchar(100) NULL,
    [UllValue] decimal(38,18) NOT NULL,
    [Aggregated] decimal(38,18) NOT NULL,
    [SnapshotAt] datetime2 NOT NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_ULLSnapshots] PRIMARY KEY ([Id])
);
GO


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
GO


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
GO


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
GO


CREATE TABLE [fabric].[Values] (
    [Id] int NOT NULL IDENTITY,
    [Key] nvarchar(max) NOT NULL,
    [Value] nvarchar(max) NOT NULL,
    [Owner] nvarchar(max) NOT NULL,
    [Updated] datetime2 NOT NULL,
    CONSTRAINT [PK_Values] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[vault_forced_credits] (
    [id] uniqueidentifier NOT NULL,
    [vault_id] nvarchar(100) NOT NULL,
    [correlation_id] nvarchar(100) NOT NULL,
    [uetr] nvarchar(36) NULL,
    [amount] decimal(18,2) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [beneficiary_name] nvarchar(255) NULL,
    [beneficiary_account_number] nvarchar(50) NULL,
    [beneficiary_iban] nvarchar(34) NULL,
    [target_bank_name] nvarchar(255) NULL,
    [target_bank_swift] nvarchar(11) NULL,
    [target_bank_branch] nvarchar(100) NULL,
    [settlement_reference] nvarchar(100) NULL,
    [usi_id] nvarchar(100) NULL,
    [status] nvarchar(50) NOT NULL,
    [classification] nvarchar(50) NULL,
    [sovereign_lick_signature] nvarchar(256) NULL,
    [standard_lick_signature] nvarchar(256) NULL,
    [universal_lick_signature] nvarchar(256) NULL,
    [bank_common_account_status] nvarchar(50) NULL,
    [bank_suspense_status] nvarchar(50) NULL,
    [customer_ledger_status] nvarchar(50) NULL,
    [visibility_status] nvarchar(50) NULL,
    [is_spendable] bit NOT NULL,
    [last_error] nvarchar(1000) NULL,
    [retry_count] int NOT NULL,
    [metadata] nvarchar(max) NULL,
    [initiator_kore_id] nvarchar(100) NULL,
    [priority] nvarchar(20) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [settled_at] datetime2 NULL,
    [posted_at] datetime2 NULL,
    [visible_at] datetime2 NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_vault_forced_credits] PRIMARY KEY ([id])
);
GO


CREATE TABLE [fabric].[VaultBalances] (
    [VaultId] nvarchar(50) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [AvailableBalance] decimal(18,2) NOT NULL,
    [ReservedBalance] decimal(18,2) NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_VaultBalances] PRIMARY KEY ([VaultId]),
    CONSTRAINT [CK_VaultBalances_NonNegative] CHECK ("AvailableBalance" >= 0 AND "ReservedBalance" >= 0)
);
GO


CREATE TABLE [fabric].[Vaults] (
    [Id] nvarchar(450) NOT NULL,
    [OwnerId] nvarchar(max) NOT NULL,
    [Balance] float NOT NULL,
    [EncryptedOwnerId] nvarchar(max) NOT NULL,
    [VaultType] int NOT NULL,
    [OrganizationType] int NOT NULL,
    [IsPayLockXVault] bit NOT NULL,
    [MultiSigThreshold] int NOT NULL,
    [AuthorizedSigners] nvarchar(max) NOT NULL DEFAULT ('[]'),
    [WeeklyLimit] float NOT NULL,
    [DailyLimit] float NOT NULL,
    [PerTxLimit] float NOT NULL,
    [CallableInsuranceBondId] nvarchar(max) NOT NULL,
    [Jurisdiction] int NULL,
    [RegulatoryComplianceLevel] nvarchar(max) NOT NULL,
    [EnableInfinityFeatures] bit NOT NULL,
    [EnableDrawdownManagement] bit NOT NULL,
    [EnableImmediateSettlement] bit NOT NULL,
    [Custodian] nvarchar(max) NOT NULL,
    [SecondaryCustodians] nvarchar(max) NOT NULL DEFAULT ('[]'),
    [JointOwners] nvarchar(max) NOT NULL DEFAULT ('[]'),
    [OwnershipTier] int NOT NULL,
    [OwnershipEvidenceRef] nvarchar(max) NOT NULL,
    [IntegrationTags] nvarchar(max) NOT NULL DEFAULT ('[]'),
    [CreatedAt] datetime2 NOT NULL,
    [LastModified] datetime2 NOT NULL,
    [AuditTrail] nvarchar(max) NULL,
    [IsLocked] bit NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [VaultName] nvarchar(max) NOT NULL,
    [PairedWallets] nvarchar(max) NOT NULL DEFAULT ('[]'),
    [IssuedCards] nvarchar(max) NOT NULL DEFAULT ('[]'),
    CONSTRAINT [PK_Vaults] PRIMARY KEY ([Id]),
    CONSTRAINT [CK_Vault_Amount_Ceiling] CHECK (WeeklyLimit <= 10000000 AND DailyLimit <= 2000000),
    CONSTRAINT [CK_Vault_Limits_Positive] CHECK (WeeklyLimit > 0 AND DailyLimit > 0 AND PerTxLimit > 0)
);
GO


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
GO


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
    CONSTRAINT [FK_convergence_obligations_acknowledgement_events_ack_event_id] FOREIGN KEY ([ack_event_id]) REFERENCES [invariants].[acknowledgement_events] ([id])
);
GO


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
    CONSTRAINT [FK_approval_step_approval_request_approval_request_id] FOREIGN KEY ([approval_request_id]) REFERENCES [ops].[approval_request] ([id])
);
GO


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
    CONSTRAINT [FK_bank_application_audit_events_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_bank_application_documents_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_bank_application_state_transitions_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_bank_onboarding_cross_integration_events_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_bank_onboarding_lick_signatures_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_bank_onboarding_orchestration_steps_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_bank_onboarding_uv_checks_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_bank_onboarding_validation_gates_bank_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[bank_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_bank_feed_cursor_bank_profile_bank_profile_id] FOREIGN KEY ([bank_profile_id]) REFERENCES [ops].[bank_profile] ([Id]) ON DELETE NO ACTION
);
GO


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
    CONSTRAINT [FK_evidence_bundle_canonical_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [railsync].[canonical_payment] ([id])
);
GO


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
    CONSTRAINT [FK_reconciliation_break_canonical_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [railsync].[canonical_payment] ([id])
);
GO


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
    CONSTRAINT [FK_cis_biometrics_cis_records_registration_number] FOREIGN KEY ([registration_number]) REFERENCES [fabric].[cis_records] ([registration_number])
);
GO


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
    CONSTRAINT [FK_cis_documents_cis_records_registration_number] FOREIGN KEY ([registration_number]) REFERENCES [fabric].[cis_records] ([registration_number])
);
GO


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
    CONSTRAINT [FK_cis_officers_cis_records_registration_number] FOREIGN KEY ([registration_number]) REFERENCES [fabric].[cis_records] ([registration_number])
);
GO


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
    CONSTRAINT [FK_entity_compliance_mappings_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId])
);
GO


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
    CONSTRAINT [FK_entity_config_versions_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId])
);
GO


CREATE TABLE [fabric].[entity_credentials] (
    [CredentialId] nvarchar(64) NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [CredentialType] nvarchar(64) NOT NULL,
    [CredentialValue] nvarchar(512) NOT NULL,
    [Metadata] nvarchar(max) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [IssuedAt] datetime2 NOT NULL,
    [ExpiresAt] datetime2 NULL,
    [RevokedAt] datetime2 NULL,
    [LastUsedAt] datetime2 NULL,
    [LastRotatedAt] datetime2 NULL,
    [UsageCount] int NOT NULL,
    [AuditHash] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_entity_credentials] PRIMARY KEY ([CredentialId]),
    CONSTRAINT [FK_entity_credentials_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId])
);
GO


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
    CONSTRAINT [FK_entity_governance_policies_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId])
);
GO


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
    CONSTRAINT [FK_entity_integrations_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId])
);
GO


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
    CONSTRAINT [FK_entity_risk_assessments_entities_EntityId] FOREIGN KEY ([EntityId]) REFERENCES [fabric].[entities] ([EntityId])
);
GO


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
    CONSTRAINT [FK_entity_application_audit_events_entity_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[entity_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_entity_application_documents_entity_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[entity_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_entity_application_state_transitions_entity_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[entity_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_entity_verification_results_entity_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[entity_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_artifact_link_canonical_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [railsync].[canonical_payment] ([id]),
    CONSTRAINT [FK_artifact_link_external_event_external_event_id] FOREIGN KEY ([external_event_id]) REFERENCES [railsync].[external_event] ([id])
);
GO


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
    CONSTRAINT [FK_invariant_violations_foundational_invariants_invariant_id] FOREIGN KEY ([invariant_id]) REFERENCES [invariants].[foundational_invariants] ([id])
);
GO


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
    CONSTRAINT [FK_shadow_ledger_mapping_ledger_truth_event_ledger_truth_event_id] FOREIGN KEY ([ledger_truth_event_id]) REFERENCES [treasury].[ledger_truth_event] ([id])
);
GO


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
GO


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
    CONSTRAINT [FK_partner_application_audit_events_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_partner_application_documents_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_partner_application_state_transitions_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_partner_cross_integration_events_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_partner_lick_signatures_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_partner_orchestration_steps_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_partner_uv_checks_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_partner_validation_gates_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_partner_verification_results_partner_applications_ApplicationId] FOREIGN KEY ([ApplicationId]) REFERENCES [fabric].[partner_applications] ([ApplicationId])
);
GO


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
    CONSTRAINT [FK_partner_compliance_mappings_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId])
);
GO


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
    CONSTRAINT [FK_partner_credentials_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId])
);
GO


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
    CONSTRAINT [FK_partner_integrations_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId])
);
GO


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
    CONSTRAINT [FK_partner_maturity_scores_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId])
);
GO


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
    CONSTRAINT [FK_partner_risk_assessments_partners_PartnerId] FOREIGN KEY ([PartnerId]) REFERENCES [fabric].[partners] ([PartnerId])
);
GO


CREATE TABLE [settlement].[bank_ack] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] uniqueidentifier NOT NULL,
    [bank_role] nvarchar(30) NOT NULL,
    [bank_name] nvarchar(255) NOT NULL,
    [swift] nvarchar(11) NULL,
    [ack_status] nvarchar(30) NOT NULL,
    [ack_ref] nvarchar(100) NULL,
    [ack_at] datetime2 NOT NULL,
    [raw_payload_hash] nvarchar(64) NULL,
    [message_type] nvarchar(50) NULL,
    [reason_code] nvarchar(50) NULL,
    [reason_description] nvarchar(500) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [created_by] nvarchar(100) NULL,
    CONSTRAINT [PK_bank_ack] PRIMARY KEY ([id]),
    CONSTRAINT [FK_bank_ack_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id])
);
GO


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
    CONSTRAINT [FK_payment_state_transition_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id])
);
GO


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
    CONSTRAINT [FK_post_settlement_trigger_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id])
);
GO


CREATE TABLE [settlement].[posting_visibility] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] uniqueidentifier NOT NULL,
    [is_customer_visible] bit NOT NULL,
    [available_balance_indicated] bit NOT NULL,
    [last_checked_at] datetime2 NOT NULL,
    [hold_code] nvarchar(50) NULL,
    [hold_reason] nvarchar(500) NULL,
    [hold_release_date] datetime2 NULL,
    [ops_ticket] nvarchar(100) NULL,
    [notes] nvarchar(1000) NULL,
    [source] nvarchar(50) NULL,
    [statement_ref] nvarchar(100) NULL,
    [statement_date] datetime2 NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NULL,
    [updated_by] nvarchar(100) NULL,
    CONSTRAINT [PK_posting_visibility] PRIMARY KEY ([id]),
    CONSTRAINT [FK_posting_visibility_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id])
);
GO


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
    CONSTRAINT [FK_settlement_confirmation_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id])
);
GO


CREATE TABLE [teams].[teams_approval] (
    [id] uniqueidentifier NOT NULL,
    [case_id] uniqueidentifier NOT NULL,
    [action_name] nvarchar(64) NOT NULL,
    [action_hash] nvarchar(128) NOT NULL,
    [required_groups] nvarchar(1024) NOT NULL,
    [status] int NOT NULL,
    [requested_by_aad_id] nvarchar(128) NULL,
    [requested_by_display_name] nvarchar(256) NULL,
    [correlation_id] uniqueidentifier NULL,
    [context_json] nvarchar(max) NULL,
    [created_at] datetime2 NOT NULL,
    [expires_at] datetime2 NULL,
    [completed_at] datetime2 NULL,
    [final_status_reason] nvarchar(1024) NULL,
    [row_version] rowversion NULL,
    CONSTRAINT [PK_teams_approval] PRIMARY KEY ([id]),
    CONSTRAINT [FK_teams_approval_teams_case_case_id] FOREIGN KEY ([case_id]) REFERENCES [teams].[teams_case] ([id])
);
GO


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
    CONSTRAINT [FK_teams_audit_log_teams_case_case_id] FOREIGN KEY ([case_id]) REFERENCES [teams].[teams_case] ([id])
);
GO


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
    CONSTRAINT [FK_teams_escalation_pack_teams_case_case_id] FOREIGN KEY ([case_id]) REFERENCES [teams].[teams_case] ([id])
);
GO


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
GO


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
    CONSTRAINT [FK_treasury_crypto_approval_records_treasury_crypto_payment_intents_TreasuryCryptoPaymentIntentId] FOREIGN KEY ([TreasuryCryptoPaymentIntentId]) REFERENCES [treasury_crypto].[treasury_crypto_payment_intents] ([Id])
);
GO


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
    CONSTRAINT [FK_treasury_crypto_fedwire_details_treasury_crypto_payment_intents_TreasuryCryptoPaymentIntentId] FOREIGN KEY ([TreasuryCryptoPaymentIntentId]) REFERENCES [treasury_crypto].[treasury_crypto_payment_intents] ([Id])
);
GO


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
    CONSTRAINT [FK_treasury_crypto_liquidity_credits_treasury_crypto_payment_intents_TreasuryCryptoPaymentIntentId] FOREIGN KEY ([TreasuryCryptoPaymentIntentId]) REFERENCES [treasury_crypto].[treasury_crypto_payment_intents] ([Id])
);
GO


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
    CONSTRAINT [FK_treasury_crypto_state_transitions_treasury_crypto_payment_intents_TreasuryCryptoPaymentIntentId] FOREIGN KEY ([TreasuryCryptoPaymentIntentId]) REFERENCES [treasury_crypto].[treasury_crypto_payment_intents] ([Id])
);
GO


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
    CONSTRAINT [FK_TreasuryApprovalRecords_TreasuryPaymentIntents_TreasuryPaymentIntentId] FOREIGN KEY ([TreasuryPaymentIntentId]) REFERENCES [fabric].[TreasuryPaymentIntents] ([Id])
);
GO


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
    CONSTRAINT [FK_TreasuryFedwireDetails_TreasuryPaymentIntents_TreasuryPaymentIntentId] FOREIGN KEY ([TreasuryPaymentIntentId]) REFERENCES [fabric].[TreasuryPaymentIntents] ([Id])
);
GO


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
    CONSTRAINT [FK_TreasuryLiquidityCredits_TreasuryPaymentIntents_TreasuryPaymentIntentId] FOREIGN KEY ([TreasuryPaymentIntentId]) REFERENCES [fabric].[TreasuryPaymentIntents] ([Id])
);
GO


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
    CONSTRAINT [FK_escalation_record_txn_state_txn_state_id] FOREIGN KEY ([txn_state_id]) REFERENCES [ops].[txn_state] ([Id])
);
GO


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
    CONSTRAINT [FK_sentinel_rule_execution_sentinel_rule_rule_id] FOREIGN KEY ([rule_id]) REFERENCES [ops].[sentinel_rule] ([Id]) ON DELETE NO ACTION,
    CONSTRAINT [FK_sentinel_rule_execution_txn_state_txn_state_id] FOREIGN KEY ([txn_state_id]) REFERENCES [ops].[txn_state] ([Id])
);
GO


CREATE TABLE [ops].[txn_state_history] (
    [Id] uniqueidentifier NOT NULL,
    [TxnStateId] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(50) NOT NULL,
    [CorrelationId] nvarchar(100) NOT NULL,
    [FromState] nvarchar(50) NOT NULL,
    [ToState] nvarchar(50) NOT NULL,
    [TriggerEventType] nvarchar(100) NOT NULL,
    [TriggerEventId] nvarchar(100) NOT NULL,
    [TransitionAt] datetime2 NOT NULL,
    [TransitionDurationMs] bigint NULL,
    [IsValidTransition] bit NOT NULL,
    [RejectionReason] nvarchar(500) NULL,
    [SlaStatusAtTransition] nvarchar(50) NULL,
    [EscalationLevelAtTransition] int NOT NULL,
    [TriggeredBySystem] nvarchar(100) NULL,
    [TriggeredByComponent] nvarchar(100) NULL,
    [TriggeredByUser] nvarchar(100) NULL,
    [RuleId] uniqueidentifier NULL,
    [RuleName] nvarchar(255) NULL,
    [SnapshotJson] nvarchar(max) NULL,
    [MetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_txn_state_history] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_txn_state_history_txn_state_TxnStateId] FOREIGN KEY ([TxnStateId]) REFERENCES [ops].[txn_state] ([Id])
);
GO


CREATE TABLE [fabric].[BankAccountPairings] (
    [Id] nvarchar(34) NOT NULL,
    [VaultId] nvarchar(34) NOT NULL,
    [BankName] nvarchar(max) NOT NULL,
    [SwiftCode] nvarchar(max) NOT NULL,
    [RoutingNumber] nvarchar(max) NOT NULL,
    [IBAN] nvarchar(max) NOT NULL,
    [AccountNumber] nvarchar(max) NOT NULL,
    [AuthorizedSigners] nvarchar(max) NOT NULL,
    [Jurisdiction] nvarchar(50) NOT NULL,
    [IsActive] bit NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [LastModified] datetime2 NOT NULL,
    [IsGlobalCollateralAccount] bit NOT NULL,
    [IsNostroAccount] bit NOT NULL,
    [IsInfinityAccount] bit NOT NULL,
    [IsClientFacing] bit NOT NULL,
    [CollateralAccountType] nvarchar(max) NOT NULL,
    [NostroAccountReference] nvarchar(max) NOT NULL,
    [EscrowEnabled] bit NOT NULL,
    [LedgerSyncEnabled] bit NOT NULL,
    [STPEnabled] bit NOT NULL,
    [MoneyCreationEnabled] bit NOT NULL,
    [GoldCertificatesEnabled] bit NOT NULL,
    CONSTRAINT [PK_BankAccountPairings] PRIMARY KEY ([Id]),
    CONSTRAINT [CK_Banking_Features_Valid] CHECK (EscrowEnabled IN (0,1) AND LedgerSyncEnabled IN (0,1) AND STPEnabled IN (0,1)),
    CONSTRAINT [FK_BankAccountPairings_Vaults_VaultId] FOREIGN KEY ([VaultId]) REFERENCES [fabric].[Vaults] ([Id])
);
GO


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
GO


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
    CONSTRAINT [FK_approval_audit_hash_approval_request_approval_request_id] FOREIGN KEY ([approval_request_id]) REFERENCES [ops].[approval_request] ([id]),
    CONSTRAINT [FK_approval_audit_hash_approval_step_approval_step_id] FOREIGN KEY ([approval_step_id]) REFERENCES [ops].[approval_step] ([id])
);
GO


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
    CONSTRAINT [FK_reversal_canonical_payment_original_payment_id] FOREIGN KEY ([original_payment_id]) REFERENCES [railsync].[canonical_payment] ([id]),
    CONSTRAINT [FK_reversal_reconciliation_break_break_id] FOREIGN KEY ([break_id]) REFERENCES [railsync].[reconciliation_break] ([id])
);
GO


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
GO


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
    CONSTRAINT [FK_post_settlement_escalation_payment_payment_id] FOREIGN KEY ([payment_id]) REFERENCES [settlement].[payment] ([id]),
    CONSTRAINT [FK_post_settlement_escalation_post_settlement_trigger_trigger_id] FOREIGN KEY ([trigger_id]) REFERENCES [settlement].[post_settlement_trigger] ([id])
);
GO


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
    CONSTRAINT [FK_teams_approval_decision_teams_approval_approval_id] FOREIGN KEY ([approval_id]) REFERENCES [teams].[teams_approval] ([id])
);
GO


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
    CONSTRAINT [FK_treasury_crypto_market_orders_treasury_crypto_liquidity_credits_TreasuryCryptoLiquidityCreditId] FOREIGN KEY ([TreasuryCryptoLiquidityCreditId]) REFERENCES [treasury_crypto].[treasury_crypto_liquidity_credits] ([Id])
);
GO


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
    CONSTRAINT [FK_TreasuryMarketOrders_TreasuryLiquidityCredits_LiquidityCreditId] FOREIGN KEY ([LiquidityCreditId]) REFERENCES [fabric].[TreasuryLiquidityCredits] ([Id])
);
GO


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
GO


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
    CONSTRAINT [FK_treasury_crypto_withdrawals_treasury_crypto_market_orders_TreasuryCryptoMarketOrderId] FOREIGN KEY ([TreasuryCryptoMarketOrderId]) REFERENCES [treasury_crypto].[treasury_crypto_market_orders] ([Id])
);
GO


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
    CONSTRAINT [FK_TreasuryCryptoPurchaseWithdrawals_TreasuryMarketOrders_MarketOrderId] FOREIGN KEY ([MarketOrderId]) REFERENCES [fabric].[TreasuryMarketOrders] ([Id])
);
GO


CREATE TABLE [card_issuance].[card_issuance_audit_events] (
    [id] bigint NOT NULL IDENTITY,
    [event_id] nvarchar(100) NOT NULL,
    [event_type] nvarchar(100) NOT NULL,
    [subject_type] nvarchar(50) NOT NULL,
    [subject_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NULL,
    [causation_id] uniqueidentifier NULL,
    [payload_json] nvarchar(max) NOT NULL,
    [previous_state_json] nvarchar(max) NULL,
    [new_state_json] nvarchar(max) NULL,
    [actor_id] nvarchar(100) NULL,
    [actor_type] nvarchar(50) NULL,
    [actor_ip_address] nvarchar(50) NULL,
    [actor_user_agent] nvarchar(500) NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [lick_signature_timestamp] datetime2 NULL,
    [lick_variant] nvarchar(100) NULL,
    [sentinel_trace_id] nvarchar(100) NULL,
    [krpt_route] nvarchar(200) NULL,
    [idempotency_key] nvarchar(100) NULL,
    [program_code] nvarchar(100) NULL,
    [vault_id] nvarchar(100) NULL,
    [issued_card_id] bigint NULL,
    [risk_score] int NULL,
    [risk_factors_json] nvarchar(max) NULL,
    [compliance_flags_json] nvarchar(max) NULL,
    [blockchain_anchor_hash] nvarchar(128) NULL,
    [blockchain_anchor_timestamp] datetime2 NULL,
    [blockchain_network] nvarchar(50) NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_card_issuance_audit_events] PRIMARY KEY ([id])
);
GO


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
GO


CREATE TABLE [card_issuance].[issued_cards] (
    [id] bigint NOT NULL IDENTITY,
    [external_card_id] uniqueidentifier NOT NULL,
    [program_code] nvarchar(100) NOT NULL,
    [processor_card_ref] nvarchar(200) NULL,
    [masked_pan] nvarchar(19) NOT NULL,
    [expiry_mmyy] nvarchar(4) NOT NULL,
    [scheme] nvarchar(50) NOT NULL,
    [product_tier] nvarchar(50) NOT NULL,
    [card_type] nvarchar(50) NOT NULL,
    [lifecycle_status] nvarchar(50) NOT NULL,
    [activation_status] nvarchar(50) NOT NULL,
    [cvv_status] nvarchar(50) NOT NULL,
    [pin_status] nvarchar(50) NOT NULL,
    [mirror_group_id] uniqueidentifier NULL,
    [cardholder_name_encrypted] nvarchar(max) NULL,
    [cardholder_kore_id] nvarchar(100) NULL,
    [billing_address_encrypted] nvarchar(max) NULL,
    [shipping_address_encrypted] nvarchar(max) NULL,
    [card_stock_item_id] bigint NULL,
    [limits_profile_id] bigint NULL,
    [replacement_for_card_id] bigint NULL,
    [replacement_reason] nvarchar(500) NULL,
    [last_transaction_at] datetime2 NULL,
    [last_authorization_at] datetime2 NULL,
    [fraud_block_at] datetime2 NULL,
    [fraud_block_reason] nvarchar(500) NULL,
    [closure_reason] nvarchar(500) NULL,
    [closure_requested_by] nvarchar(100) NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [created_at] datetime2 NOT NULL,
    [activated_at] datetime2 NULL,
    [suspended_at] datetime2 NULL,
    [closed_at] datetime2 NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_issued_cards] PRIMARY KEY ([id]),
    CONSTRAINT [FK_issued_cards_card_stock_items_card_stock_item_id] FOREIGN KEY ([card_stock_item_id]) REFERENCES [card_issuance].[card_stock_items] ([id]),
    CONSTRAINT [FK_issued_cards_issued_cards_replacement_for_card_id] FOREIGN KEY ([replacement_for_card_id]) REFERENCES [card_issuance].[issued_cards] ([id]),
    CONSTRAINT [FK_issued_cards_limits_profiles_limits_profile_id] FOREIGN KEY ([limits_profile_id]) REFERENCES [card_issuance].[limits_profiles] ([id])
);
GO


CREATE TABLE [card_issuance].[vault_instrument_bindings] (
    [id] bigint NOT NULL IDENTITY,
    [vault_id] nvarchar(100) NOT NULL,
    [instrument_type] nvarchar(50) NOT NULL,
    [issued_card_id] bigint NOT NULL,
    [binding_state] nvarchar(50) NOT NULL,
    [spending_state] nvarchar(50) NOT NULL,
    [limits_profile_id] bigint NULL,
    [liquidity_direction] nvarchar(50) NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [lick_signature_timestamp] datetime2 NULL,
    [lick_variant] nvarchar(100) NULL,
    [authorized_by] nvarchar(200) NULL,
    [authorization_notes] nvarchar(max) NULL,
    [dampening_window_ends_at] datetime2 NULL,
    [freeze_reason] nvarchar(500) NULL,
    [freeze_initiated_by] nvarchar(100) NULL,
    [frozen_at] datetime2 NULL,
    [unbound_at] datetime2 NULL,
    [unbind_reason] nvarchar(500) NULL,
    [sentinel_alert_id] nvarchar(100) NULL,
    [risk_score] int NULL,
    [last_risk_assessment_at] datetime2 NULL,
    [auto_topup_enabled] bit NOT NULL,
    [auto_topup_threshold] decimal(18,2) NULL,
    [auto_topup_amount] decimal(18,2) NULL,
    [auto_topup_currency] nvarchar(3) NULL,
    [created_at] datetime2 NOT NULL,
    [activated_at] datetime2 NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_vault_instrument_bindings] PRIMARY KEY ([id]),
    CONSTRAINT [FK_vault_instrument_bindings_issued_cards_issued_card_id] FOREIGN KEY ([issued_card_id]) REFERENCES [card_issuance].[issued_cards] ([id]) ON DELETE NO ACTION,
    CONSTRAINT [FK_vault_instrument_bindings_limits_profiles_limits_profile_id] FOREIGN KEY ([limits_profile_id]) REFERENCES [card_issuance].[limits_profiles] ([id])
);
GO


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
GO


CREATE UNIQUE INDEX [IX_acknowledgement_events_ack_id] ON [invariants].[acknowledgement_events] ([ack_id]);
GO


CREATE INDEX [IX_acknowledgement_events_ack_type] ON [invariants].[acknowledgement_events] ([ack_type]);
GO


CREATE INDEX [IX_acknowledgement_events_acknowledged_at] ON [invariants].[acknowledgement_events] ([acknowledged_at]);
GO


CREATE INDEX [IX_acknowledgement_events_is_posted] ON [invariants].[acknowledgement_events] ([is_posted]);
GO


CREATE INDEX [IX_acknowledgement_events_kore_id] ON [invariants].[acknowledgement_events] ([kore_id]);
GO


CREATE INDEX [IX_acknowledgement_events_uetr] ON [invariants].[acknowledgement_events] ([uetr]);
GO


CREATE INDEX [IX_approval_audit_hash_action_timestamp] ON [ops].[approval_audit_hash] ([action_timestamp]);
GO


CREATE INDEX [IX_approval_audit_hash_approval_request_id] ON [ops].[approval_audit_hash] ([approval_request_id]);
GO


CREATE UNIQUE INDEX [IX_approval_audit_hash_approval_request_id_sequence_number] ON [ops].[approval_audit_hash] ([approval_request_id], [sequence_number]);
GO


CREATE INDEX [IX_approval_audit_hash_approval_step_id] ON [ops].[approval_audit_hash] ([approval_step_id]);
GO


CREATE INDEX [IX_approval_audit_hash_blockchain_anchor_tx] ON [ops].[approval_audit_hash] ([blockchain_anchor_tx]);
GO


CREATE INDEX [IX_approval_audit_hash_chain_hash] ON [ops].[approval_audit_hash] ([chain_hash]);
GO


CREATE UNIQUE INDEX [IX_approval_request_approval_request_id] ON [ops].[approval_request] ([approval_request_id]);
GO


CREATE INDEX [IX_approval_request_approval_type] ON [ops].[approval_request] ([approval_type]);
GO


CREATE INDEX [IX_approval_request_approval_type_status] ON [ops].[approval_request] ([approval_type], [status]);
GO


CREATE INDEX [IX_approval_request_case_id] ON [ops].[approval_request] ([case_id]);
GO


CREATE INDEX [IX_approval_request_correlation_id] ON [ops].[approval_request] ([correlation_id]);
GO


CREATE INDEX [IX_approval_request_expires_at] ON [ops].[approval_request] ([expires_at]);
GO


CREATE INDEX [IX_approval_request_freeze_id] ON [ops].[approval_request] ([freeze_id]);
GO


CREATE INDEX [IX_approval_request_kore_id] ON [ops].[approval_request] ([kore_id]);
GO


CREATE INDEX [IX_approval_request_priority] ON [ops].[approval_request] ([priority]);
GO


CREATE INDEX [IX_approval_request_requested_at] ON [ops].[approval_request] ([requested_at]);
GO


CREATE INDEX [IX_approval_request_requested_by_user_id] ON [ops].[approval_request] ([requested_by_user_id]);
GO


CREATE INDEX [IX_approval_request_status] ON [ops].[approval_request] ([status]);
GO


CREATE INDEX [IX_approval_request_status_expires_at] ON [ops].[approval_request] ([status], [expires_at]);
GO


CREATE INDEX [IX_approval_request_transaction_id] ON [ops].[approval_request] ([transaction_id]);
GO


CREATE INDEX [IX_approval_step_approval_request_id] ON [ops].[approval_step] ([approval_request_id]);
GO


CREATE UNIQUE INDEX [IX_approval_step_approval_request_id_step_number] ON [ops].[approval_step] ([approval_request_id], [step_number]);
GO


CREATE INDEX [IX_approval_step_approver_user_id] ON [ops].[approval_step] ([approver_user_id]);
GO


CREATE INDEX [IX_approval_step_processed_at] ON [ops].[approval_step] ([processed_at]);
GO


CREATE INDEX [IX_approval_step_required_role] ON [ops].[approval_step] ([required_role]);
GO


CREATE INDEX [IX_approval_step_required_role_status] ON [ops].[approval_step] ([required_role], [status]);
GO


CREATE INDEX [IX_approval_step_status] ON [ops].[approval_step] ([status]);
GO


CREATE INDEX [IX_artifact_link_confidence_score] ON [railsync].[artifact_link] ([confidence_score]);
GO


CREATE INDEX [IX_artifact_link_created_at] ON [railsync].[artifact_link] ([created_at]);
GO


CREATE INDEX [IX_artifact_link_external_event_id] ON [railsync].[artifact_link] ([external_event_id]);
GO


CREATE INDEX [IX_artifact_link_match_strength] ON [railsync].[artifact_link] ([match_strength]);
GO


CREATE INDEX [IX_artifact_link_payment_id] ON [railsync].[artifact_link] ([payment_id]);
GO


CREATE UNIQUE INDEX [IX_artifact_link_payment_id_external_event_id] ON [railsync].[artifact_link] ([payment_id], [external_event_id]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_anomaly_type] ON [fabric].[audit_ledger_reanchor] ([anomaly_type]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_beneficiary_id] ON [fabric].[audit_ledger_reanchor] ([beneficiary_id]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_created_at] ON [fabric].[audit_ledger_reanchor] ([created_at]);
GO


CREATE UNIQUE INDEX [IX_audit_ledger_reanchor_idempotency_key] ON [fabric].[audit_ledger_reanchor] ([idempotency_key]) WHERE [idempotency_key] IS NOT NULL;
GO


CREATE INDEX [IX_audit_ledger_reanchor_kore_id] ON [fabric].[audit_ledger_reanchor] ([kore_id]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_operation_type_created_at] ON [fabric].[audit_ledger_reanchor] ([operation_type], [created_at]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_reanchor_job_id] ON [fabric].[audit_ledger_reanchor] ([reanchor_job_id]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_source_record_id] ON [fabric].[audit_ledger_reanchor] ([source_record_id]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_source_table] ON [fabric].[audit_ledger_reanchor] ([source_table]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_source_table_source_record_id] ON [fabric].[audit_ledger_reanchor] ([source_table], [source_record_id]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_success] ON [fabric].[audit_ledger_reanchor] ([success]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_uetr] ON [fabric].[audit_ledger_reanchor] ([uetr]);
GO


CREATE INDEX [IX_audit_ledger_reanchor_vault_id] ON [fabric].[audit_ledger_reanchor] ([vault_id]);
GO


CREATE INDEX [IX_audit_sentinel_operators_action_type] ON [fabric].[audit_sentinel_operators] ([action_type]);
GO


CREATE UNIQUE INDEX [IX_audit_sentinel_operators_audit_id] ON [fabric].[audit_sentinel_operators] ([audit_id]);
GO


CREATE INDEX [IX_audit_sentinel_operators_created_at] ON [fabric].[audit_sentinel_operators] ([created_at]);
GO


CREATE INDEX [IX_audit_sentinel_operators_is_dry_run] ON [fabric].[audit_sentinel_operators] ([is_dry_run]);
GO


CREATE INDEX [IX_audit_sentinel_operators_operator_id] ON [fabric].[audit_sentinel_operators] ([operator_id]);
GO


CREATE INDEX [IX_audit_sentinel_operators_operator_id_action_type] ON [fabric].[audit_sentinel_operators] ([operator_id], [action_type]);
GO


CREATE INDEX [IX_audit_sentinel_operators_operator_name] ON [fabric].[audit_sentinel_operators] ([operator_name]);
GO


CREATE INDEX [IX_audit_sentinel_operators_performed_by] ON [fabric].[audit_sentinel_operators] ([performed_by]);
GO


CREATE INDEX [IX_audit_sentinel_operators_prune_job_id] ON [fabric].[audit_sentinel_operators] ([prune_job_id]);
GO


CREATE INDEX [IX_audit_sentinel_operators_prune_job_id_created_at] ON [fabric].[audit_sentinel_operators] ([prune_job_id], [created_at]);
GO


CREATE INDEX [IX_audit_sentinel_operators_success] ON [fabric].[audit_sentinel_operators] ([success]);
GO


CREATE INDEX [IX_audit_visibility_repairs_bank_code] ON [fabric].[audit_visibility_repairs] ([bank_code]);
GO


CREATE INDEX [IX_audit_visibility_repairs_created_at] ON [fabric].[audit_visibility_repairs] ([created_at]);
GO


CREATE UNIQUE INDEX [IX_audit_visibility_repairs_idempotency_key] ON [fabric].[audit_visibility_repairs] ([idempotency_key]) WHERE [idempotency_key] IS NOT NULL;
GO


CREATE INDEX [IX_audit_visibility_repairs_kore_id] ON [fabric].[audit_visibility_repairs] ([kore_id]);
GO


CREATE INDEX [IX_audit_visibility_repairs_operation_type_created_at] ON [fabric].[audit_visibility_repairs] ([operation_type], [created_at]);
GO


CREATE INDEX [IX_audit_visibility_repairs_repair_job_id] ON [fabric].[audit_visibility_repairs] ([repair_job_id]);
GO


CREATE INDEX [IX_audit_visibility_repairs_target_entity_id] ON [fabric].[audit_visibility_repairs] ([target_entity_id]);
GO


CREATE INDEX [IX_audit_visibility_repairs_target_entity_type_target_entity_id] ON [fabric].[audit_visibility_repairs] ([target_entity_type], [target_entity_id]);
GO


CREATE INDEX [IX_audit_visibility_repairs_uetr] ON [fabric].[audit_visibility_repairs] ([uetr]);
GO


CREATE INDEX [IX_audit_visibility_repairs_vault_id] ON [fabric].[audit_visibility_repairs] ([vault_id]);
GO


CREATE INDEX [IX_axiomatic_state_machines_current_state] ON [invariants].[axiomatic_state_machines] ([current_state]);
GO


CREATE INDEX [IX_axiomatic_state_machines_is_converged] ON [invariants].[axiomatic_state_machines] ([is_converged]);
GO


CREATE UNIQUE INDEX [IX_axiomatic_state_machines_machine_code] ON [invariants].[axiomatic_state_machines] ([machine_code]);
GO


CREATE INDEX [IX_bank_ack_ack_at] ON [settlement].[bank_ack] ([ack_at]);
GO


CREATE INDEX [IX_bank_ack_ack_ref] ON [settlement].[bank_ack] ([ack_ref]);
GO


CREATE INDEX [IX_bank_ack_ack_status] ON [settlement].[bank_ack] ([ack_status]);
GO


CREATE INDEX [IX_bank_ack_payment_id_ack_status] ON [settlement].[bank_ack] ([payment_id], [ack_status]);
GO


CREATE INDEX [IX_bank_ack_payment_id_bank_role] ON [settlement].[bank_ack] ([payment_id], [bank_role]);
GO


CREATE INDEX [IX_bank_application_audit_events_ApplicationId] ON [fabric].[bank_application_audit_events] ([ApplicationId]);
GO


CREATE INDEX [IX_bank_application_audit_events_EventType] ON [fabric].[bank_application_audit_events] ([EventType]);
GO


CREATE INDEX [IX_bank_application_documents_ApplicationId] ON [fabric].[bank_application_documents] ([ApplicationId]);
GO


CREATE INDEX [IX_bank_application_state_transitions_ApplicationId] ON [fabric].[bank_application_state_transitions] ([ApplicationId]);
GO


CREATE UNIQUE INDEX [IX_bank_applications_IdempotencyKey] ON [fabric].[bank_applications] ([IdempotencyKey]);
GO


CREATE INDEX [IX_bank_applications_JurisdictionCountry] ON [fabric].[bank_applications] ([JurisdictionCountry]);
GO


CREATE INDEX [IX_bank_applications_Status] ON [fabric].[bank_applications] ([Status]);
GO


CREATE INDEX [IX_bank_applications_SubmittedByEmail] ON [fabric].[bank_applications] ([SubmittedByEmail]);
GO


CREATE INDEX [IX_bank_feed_cursor_account_number] ON [ops].[bank_feed_cursor] ([account_number]);
GO


CREATE INDEX [IX_bank_feed_cursor_bank_code] ON [ops].[bank_feed_cursor] ([bank_code]);
GO


CREATE UNIQUE INDEX [IX_bank_feed_cursor_bank_code_account_number] ON [ops].[bank_feed_cursor] ([bank_code], [account_number]);
GO


CREATE INDEX [IX_bank_feed_cursor_bank_profile_id] ON [ops].[bank_feed_cursor] ([bank_profile_id]);
GO


CREATE INDEX [IX_bank_feed_cursor_bank_profile_id_account_number] ON [ops].[bank_feed_cursor] ([bank_profile_id], [account_number]);
GO


CREATE INDEX [IX_bank_feed_cursor_is_paused] ON [ops].[bank_feed_cursor] ([is_paused]);
GO


CREATE INDEX [IX_bank_feed_cursor_last_poll_at] ON [ops].[bank_feed_cursor] ([last_poll_at]);
GO


CREATE INDEX [IX_bank_onboarding_cross_integration_events_ApplicationId] ON [fabric].[bank_onboarding_cross_integration_events] ([ApplicationId]);
GO


CREATE INDEX [IX_bank_onboarding_lick_signatures_ApplicationId] ON [fabric].[bank_onboarding_lick_signatures] ([ApplicationId]);
GO


CREATE INDEX [IX_bank_onboarding_orchestration_steps_ApplicationId] ON [fabric].[bank_onboarding_orchestration_steps] ([ApplicationId]);
GO


CREATE INDEX [IX_bank_onboarding_uv_checks_ApplicationId] ON [fabric].[bank_onboarding_uv_checks] ([ApplicationId]);
GO


CREATE INDEX [IX_bank_onboarding_validation_gates_ApplicationId] ON [fabric].[bank_onboarding_validation_gates] ([ApplicationId]);
GO


CREATE UNIQUE INDEX [IX_bank_profile_BankCode] ON [ops].[bank_profile] ([BankCode]);
GO


CREATE INDEX [IX_bank_profile_BankCode_IsActive] ON [ops].[bank_profile] ([BankCode], [IsActive]);
GO


CREATE INDEX [IX_bank_profile_FeedType] ON [ops].[bank_profile] ([FeedType]);
GO


CREATE INDEX [IX_bank_profile_IsActive] ON [ops].[bank_profile] ([IsActive]);
GO


CREATE INDEX [IX_bank_profile_SwiftBic] ON [ops].[bank_profile] ([SwiftBic]);
GO


CREATE INDEX [IX_BankAccountPairings_VaultId] ON [fabric].[BankAccountPairings] ([VaultId]);
GO


CREATE INDEX [IX_beneficiaries_account_number] ON [fabric].[beneficiaries] ([account_number]);
GO


CREATE INDEX [IX_beneficiaries_aml_status] ON [fabric].[beneficiaries] ([aml_status]);
GO


CREATE UNIQUE INDEX [IX_beneficiaries_beneficiary_id] ON [fabric].[beneficiaries] ([beneficiary_id]);
GO


CREATE INDEX [IX_beneficiaries_beneficiary_name] ON [fabric].[beneficiaries] ([beneficiary_name]);
GO


CREATE INDEX [IX_beneficiaries_country_code] ON [fabric].[beneficiaries] ([country_code]);
GO


CREATE INDEX [IX_beneficiaries_created_at] ON [fabric].[beneficiaries] ([created_at]);
GO


CREATE INDEX [IX_beneficiaries_iban] ON [fabric].[beneficiaries] ([iban]);
GO


CREATE INDEX [IX_beneficiaries_is_active] ON [fabric].[beneficiaries] ([is_active]);
GO


CREATE INDEX [IX_beneficiaries_kore_id] ON [fabric].[beneficiaries] ([kore_id]);
GO


CREATE INDEX [IX_beneficiaries_kyc_status] ON [fabric].[beneficiaries] ([kyc_status]);
GO


CREATE INDEX [IX_beneficiaries_swift_code] ON [fabric].[beneficiaries] ([swift_code]);
GO


CREATE INDEX [IX_beneficiaries_vault_id] ON [fabric].[beneficiaries] ([vault_id]);
GO


CREATE INDEX [IX_BlackscreenAttestations_KoreId] ON [fabric].[BlackscreenAttestations] ([KoreId]);
GO


CREATE INDEX [IX_BlackscreenAttestations_RegisteredAt] ON [fabric].[BlackscreenAttestations] ([RegisteredAt]);
GO


CREATE INDEX [IX_BlackscreenAttestations_Uetr] ON [fabric].[BlackscreenAttestations] ([Uetr]);
GO


CREATE INDEX [IX_bond_records_beneficiary] ON [fabric].[bond_records] ([beneficiary]);
GO


CREATE INDEX [IX_bond_records_beneficiary_status] ON [fabric].[bond_records] ([beneficiary], [status]);
GO


CREATE UNIQUE INDEX [IX_bond_records_bond_id] ON [fabric].[bond_records] ([bond_id]);
GO


CREATE INDEX [IX_bond_records_bond_type] ON [fabric].[bond_records] ([bond_type]);
GO


CREATE INDEX [IX_bond_records_counterparty] ON [fabric].[bond_records] ([counterparty]);
GO


CREATE INDEX [IX_bond_records_is_active] ON [fabric].[bond_records] ([is_active]);
GO


CREATE INDEX [IX_bond_records_maturity_date] ON [fabric].[bond_records] ([maturity_date]);
GO


CREATE INDEX [IX_bond_records_status] ON [fabric].[bond_records] ([status]);
GO


CREATE INDEX [IX_bond_records_status_is_active] ON [fabric].[bond_records] ([status], [is_active]);
GO


CREATE INDEX [IX_bond_records_vault_id] ON [fabric].[bond_records] ([vault_id]);
GO


CREATE INDEX [IX_canonical_payment_classification] ON [railsync].[canonical_payment] ([classification]);
GO


CREATE INDEX [IX_canonical_payment_corridor] ON [railsync].[canonical_payment] ([corridor]);
GO


CREATE INDEX [IX_canonical_payment_created_at] ON [railsync].[canonical_payment] ([created_at]);
GO


CREATE INDEX [IX_canonical_payment_direction] ON [railsync].[canonical_payment] ([direction]);
GO


CREATE INDEX [IX_canonical_payment_economic_finality] ON [railsync].[canonical_payment] ([economic_finality]);
GO


CREATE INDEX [IX_canonical_payment_finality_state] ON [railsync].[canonical_payment] ([finality_state]);
GO


CREATE UNIQUE INDEX [IX_canonical_payment_kore_id] ON [railsync].[canonical_payment] ([kore_id]);
GO


CREATE INDEX [IX_canonical_payment_rail_sync_state] ON [railsync].[canonical_payment] ([rail_sync_state]);
GO


CREATE INDEX [IX_canonical_payment_uetr] ON [railsync].[canonical_payment] ([uetr]);
GO


CREATE INDEX [IX_canonical_payment_value_date_expected] ON [railsync].[canonical_payment] ([value_date_expected]);
GO


CREATE INDEX [IX_card_issuance_audit_events_actor_id] ON [card_issuance].[card_issuance_audit_events] ([actor_id]);
GO


CREATE INDEX [IX_card_issuance_audit_events_correlation_id] ON [card_issuance].[card_issuance_audit_events] ([correlation_id]);
GO


CREATE INDEX [IX_card_issuance_audit_events_created_at] ON [card_issuance].[card_issuance_audit_events] ([created_at]);
GO


CREATE UNIQUE INDEX [IX_card_issuance_audit_events_event_id] ON [card_issuance].[card_issuance_audit_events] ([event_id]);
GO


CREATE INDEX [IX_card_issuance_audit_events_event_type] ON [card_issuance].[card_issuance_audit_events] ([event_type]);
GO


CREATE INDEX [IX_card_issuance_audit_events_event_type_created_at] ON [card_issuance].[card_issuance_audit_events] ([event_type], [created_at]);
GO


CREATE INDEX [IX_card_issuance_audit_events_idempotency_key] ON [card_issuance].[card_issuance_audit_events] ([idempotency_key]);
GO


CREATE INDEX [IX_card_issuance_audit_events_issued_card_id] ON [card_issuance].[card_issuance_audit_events] ([issued_card_id]);
GO


CREATE INDEX [IX_card_issuance_audit_events_issued_card_id_event_type] ON [card_issuance].[card_issuance_audit_events] ([issued_card_id], [event_type]);
GO


CREATE INDEX [IX_card_issuance_audit_events_program_code] ON [card_issuance].[card_issuance_audit_events] ([program_code]);
GO


CREATE INDEX [IX_card_issuance_audit_events_program_code_event_type] ON [card_issuance].[card_issuance_audit_events] ([program_code], [event_type]);
GO


CREATE INDEX [IX_card_issuance_audit_events_subject_id] ON [card_issuance].[card_issuance_audit_events] ([subject_id]);
GO


CREATE INDEX [IX_card_issuance_audit_events_subject_type] ON [card_issuance].[card_issuance_audit_events] ([subject_type]);
GO


CREATE INDEX [IX_card_issuance_audit_events_subject_type_subject_id] ON [card_issuance].[card_issuance_audit_events] ([subject_type], [subject_id]);
GO


CREATE INDEX [IX_card_issuance_audit_events_subject_type_subject_id_created_at] ON [card_issuance].[card_issuance_audit_events] ([subject_type], [subject_id], [created_at]);
GO


CREATE INDEX [IX_card_issuance_audit_events_vault_id] ON [card_issuance].[card_issuance_audit_events] ([vault_id]);
GO


CREATE INDEX [IX_card_issuance_audit_events_vault_id_event_type] ON [card_issuance].[card_issuance_audit_events] ([vault_id], [event_type]);
GO


CREATE UNIQUE INDEX [IX_card_stock_batches_batch_ref] ON [card_issuance].[card_stock_batches] ([batch_ref]);
GO


CREATE INDEX [IX_card_stock_batches_created_at] ON [card_issuance].[card_stock_batches] ([created_at]);
GO


CREATE INDEX [IX_card_stock_batches_product_tier] ON [card_issuance].[card_stock_batches] ([product_tier]);
GO


CREATE INDEX [IX_card_stock_batches_program_code] ON [card_issuance].[card_stock_batches] ([program_code]);
GO


CREATE INDEX [IX_card_stock_batches_program_code_status] ON [card_issuance].[card_stock_batches] ([program_code], [status]);
GO


CREATE INDEX [IX_card_stock_batches_scheme] ON [card_issuance].[card_stock_batches] ([scheme]);
GO


CREATE INDEX [IX_card_stock_batches_scheme_product_tier_status] ON [card_issuance].[card_stock_batches] ([scheme], [product_tier], [status]);
GO


CREATE INDEX [IX_card_stock_batches_status] ON [card_issuance].[card_stock_batches] ([status]);
GO


CREATE INDEX [IX_card_stock_batches_supplier] ON [card_issuance].[card_stock_batches] ([supplier]);
GO


CREATE INDEX [IX_card_stock_items_batch_id] ON [card_issuance].[card_stock_items] ([batch_id]);
GO


CREATE INDEX [IX_card_stock_items_batch_id_status] ON [card_issuance].[card_stock_items] ([batch_id], [status]);
GO


CREATE INDEX [IX_card_stock_items_chip_uid] ON [card_issuance].[card_stock_items] ([chip_uid]);
GO


CREATE INDEX [IX_card_stock_items_created_at] ON [card_issuance].[card_stock_items] ([created_at]);
GO


CREATE INDEX [IX_card_stock_items_issued_card_id] ON [card_issuance].[card_stock_items] ([issued_card_id]);
GO


CREATE INDEX [IX_card_stock_items_physical_serial_ref] ON [card_issuance].[card_stock_items] ([physical_serial_ref]);
GO


CREATE INDEX [IX_card_stock_items_reserved_for_tenant_id] ON [card_issuance].[card_stock_items] ([reserved_for_tenant_id]);
GO


CREATE INDEX [IX_card_stock_items_status] ON [card_issuance].[card_stock_items] ([status]);
GO


CREATE INDEX [IX_card_stock_items_status_reserved_for_tenant_id] ON [card_issuance].[card_stock_items] ([status], [reserved_for_tenant_id]);
GO


CREATE UNIQUE INDEX [IX_CardRecords_CardNumberHash] ON [fabric].[CardRecords] ([CardNumberHash]);
GO


CREATE INDEX [IX_CardRecords_VaultId] ON [fabric].[CardRecords] ([VaultId]);
GO


CREATE INDEX [IX_CardTransactions_CardId] ON [fabric].[CardTransactions] ([CardId]);
GO


CREATE INDEX [IX_CardTransactions_CreatedAt] ON [fabric].[CardTransactions] ([CreatedAt]);
GO


CREATE INDEX [IX_CardTransactions_SettlementId] ON [fabric].[CardTransactions] ([SettlementId]);
GO


CREATE INDEX [IX_CardTransactions_TransactionStatus] ON [fabric].[CardTransactions] ([TransactionStatus]);
GO


CREATE INDEX [IX_CardTransactions_VaultId] ON [fabric].[CardTransactions] ([VaultId]);
GO


CREATE INDEX [IX_CardVaultPairings_CardId] ON [fabric].[CardVaultPairings] ([CardId]);
GO


CREATE INDEX [IX_CardVaultPairings_CardId_VaultId] ON [fabric].[CardVaultPairings] ([CardId], [VaultId]);
GO


CREATE INDEX [IX_CardVaultPairings_VaultId] ON [fabric].[CardVaultPairings] ([VaultId]);
GO


CREATE INDEX [IX_cis_biometrics_registration_number] ON [fabric].[cis_biometrics] ([registration_number]);
GO


CREATE INDEX [IX_cis_documents_registration_number] ON [fabric].[cis_documents] ([registration_number]);
GO


CREATE INDEX [IX_cis_officers_registration_number] ON [fabric].[cis_officers] ([registration_number]);
GO


CREATE INDEX [IX_config_map_entries_Status] ON [fabric].[config_map_entries] ([Status]);
GO


CREATE INDEX [IX_config_map_entries_TenantId] ON [fabric].[config_map_entries] ([TenantId]);
GO


CREATE INDEX [IX_config_map_entries_TenantId_ConfigType_ConfigKey] ON [fabric].[config_map_entries] ([TenantId], [ConfigType], [ConfigKey]);
GO


CREATE INDEX [IX_convergence_obligations_ack_event_id] ON [invariants].[convergence_obligations] ([ack_event_id]);
GO


CREATE UNIQUE INDEX [IX_convergence_obligations_obligation_id] ON [invariants].[convergence_obligations] ([obligation_id]);
GO


CREATE INDEX [IX_convergence_obligations_sla_deadline] ON [invariants].[convergence_obligations] ([sla_deadline]);
GO


CREATE INDEX [IX_convergence_obligations_status] ON [invariants].[convergence_obligations] ([status]);
GO


CREATE UNIQUE INDEX [IX_crypto_balances_wallet_id_symbol] ON [fabric].[crypto_balances] ([wallet_id], [symbol]);
GO


CREATE INDEX [IX_crypto_deposit_addresses_address] ON [fabric].[crypto_deposit_addresses] ([address]);
GO


CREATE INDEX [IX_crypto_deposit_addresses_wallet_id] ON [fabric].[crypto_deposit_addresses] ([wallet_id]);
GO


CREATE INDEX [IX_crypto_deposit_addresses_wallet_id_network] ON [fabric].[crypto_deposit_addresses] ([wallet_id], [network]);
GO


CREATE UNIQUE INDEX [IX_crypto_exchange_quotes_quote_id] ON [fabric].[crypto_exchange_quotes] ([quote_id]);
GO


CREATE INDEX [IX_crypto_exchange_quotes_status] ON [fabric].[crypto_exchange_quotes] ([status]);
GO


CREATE UNIQUE INDEX [IX_crypto_staking_records_staking_id] ON [fabric].[crypto_staking_records] ([staking_id]);
GO


CREATE INDEX [IX_crypto_staking_records_status] ON [fabric].[crypto_staking_records] ([status]);
GO


CREATE INDEX [IX_crypto_staking_records_wallet_id] ON [fabric].[crypto_staking_records] ([wallet_id]);
GO


CREATE INDEX [IX_crypto_transactions_created_at] ON [fabric].[crypto_transactions] ([created_at]);
GO


CREATE INDEX [IX_crypto_transactions_status] ON [fabric].[crypto_transactions] ([status]);
GO


CREATE UNIQUE INDEX [IX_crypto_transactions_transaction_id] ON [fabric].[crypto_transactions] ([transaction_id]);
GO


CREATE INDEX [IX_crypto_transactions_tx_hash] ON [fabric].[crypto_transactions] ([tx_hash]);
GO


CREATE INDEX [IX_crypto_transactions_wallet_id] ON [fabric].[crypto_transactions] ([wallet_id]);
GO


CREATE INDEX [IX_crypto_wallets_status] ON [fabric].[crypto_wallets] ([status]);
GO


CREATE INDEX [IX_crypto_wallets_user_id] ON [fabric].[crypto_wallets] ([user_id]);
GO


CREATE INDEX [IX_crypto_wallets_vault_id] ON [fabric].[crypto_wallets] ([vault_id]);
GO


CREATE UNIQUE INDEX [IX_crypto_wallets_wallet_id] ON [fabric].[crypto_wallets] ([wallet_id]);
GO


CREATE INDEX [IX_entity_application_audit_events_ApplicationId] ON [fabric].[entity_application_audit_events] ([ApplicationId]);
GO


CREATE INDEX [IX_entity_application_documents_ApplicationId] ON [fabric].[entity_application_documents] ([ApplicationId]);
GO


CREATE INDEX [IX_entity_application_state_transitions_ApplicationId] ON [fabric].[entity_application_state_transitions] ([ApplicationId]);
GO


CREATE INDEX [IX_entity_compliance_mappings_EntityId] ON [fabric].[entity_compliance_mappings] ([EntityId]);
GO


CREATE INDEX [IX_entity_config_versions_EntityId] ON [fabric].[entity_config_versions] ([EntityId]);
GO


CREATE INDEX [IX_entity_credentials_EntityId] ON [fabric].[entity_credentials] ([EntityId]);
GO


CREATE INDEX [IX_entity_governance_policies_EntityId] ON [fabric].[entity_governance_policies] ([EntityId]);
GO


CREATE INDEX [IX_entity_integrations_EntityId] ON [fabric].[entity_integrations] ([EntityId]);
GO


CREATE INDEX [IX_entity_risk_assessments_EntityId] ON [fabric].[entity_risk_assessments] ([EntityId]);
GO


CREATE INDEX [IX_entity_verification_results_ApplicationId] ON [fabric].[entity_verification_results] ([ApplicationId]);
GO


CREATE INDEX [IX_escalation_event_action] ON [dashboard].[escalation_event] ([action]);
GO


CREATE INDEX [IX_escalation_event_action_outcome] ON [dashboard].[escalation_event] ([action], [outcome]);
GO


CREATE INDEX [IX_escalation_event_created_at] ON [dashboard].[escalation_event] ([created_at]);
GO


CREATE UNIQUE INDEX [IX_escalation_event_event_id] ON [dashboard].[escalation_event] ([event_id]);
GO


CREATE INDEX [IX_escalation_event_kore_id] ON [dashboard].[escalation_event] ([kore_id]);
GO


CREATE INDEX [IX_escalation_event_kore_id_timestamp] ON [dashboard].[escalation_event] ([kore_id], [timestamp]);
GO


CREATE INDEX [IX_escalation_event_outcome] ON [dashboard].[escalation_event] ([outcome]);
GO


CREATE INDEX [IX_escalation_event_tier] ON [dashboard].[escalation_event] ([tier]);
GO


CREATE INDEX [IX_escalation_event_tier_timestamp] ON [dashboard].[escalation_event] ([tier], [timestamp]);
GO


CREATE INDEX [IX_escalation_event_timestamp] ON [dashboard].[escalation_event] ([timestamp]);
GO


CREATE INDEX [IX_escalation_record_bank_code] ON [ops].[escalation_record] ([bank_code]);
GO


CREATE INDEX [IX_escalation_record_case_id] ON [ops].[escalation_record] ([case_id]);
GO


CREATE INDEX [IX_escalation_record_correlation_id] ON [ops].[escalation_record] ([correlation_id]);
GO


CREATE INDEX [IX_escalation_record_escalated_at] ON [ops].[escalation_record] ([escalated_at]);
GO


CREATE INDEX [IX_escalation_record_escalation_category] ON [ops].[escalation_record] ([escalation_category]);
GO


CREATE UNIQUE INDEX [IX_escalation_record_escalation_id] ON [ops].[escalation_record] ([escalation_id]);
GO


CREATE INDEX [IX_escalation_record_escalation_type] ON [ops].[escalation_record] ([escalation_type]);
GO


CREATE INDEX [IX_escalation_record_escalation_type_escalated_at] ON [ops].[escalation_record] ([escalation_type], [escalated_at]);
GO


CREATE INDEX [IX_escalation_record_kore_id] ON [ops].[escalation_record] ([kore_id]);
GO


CREATE INDEX [IX_escalation_record_new_level] ON [ops].[escalation_record] ([new_level]);
GO


CREATE INDEX [IX_escalation_record_new_level_resolved] ON [ops].[escalation_record] ([new_level], [resolved]);
GO


CREATE INDEX [IX_escalation_record_provider_id] ON [ops].[escalation_record] ([provider_id]);
GO


CREATE INDEX [IX_escalation_record_resolved] ON [ops].[escalation_record] ([resolved]);
GO


CREATE INDEX [IX_escalation_record_resolved_escalated_at] ON [ops].[escalation_record] ([resolved], [escalated_at]);
GO


CREATE INDEX [IX_escalation_record_sla_breached] ON [ops].[escalation_record] ([sla_breached]);
GO


CREATE INDEX [IX_escalation_record_txn_state_id] ON [ops].[escalation_record] ([txn_state_id]);
GO


CREATE UNIQUE INDEX [IX_event_dedupe_dedupe_hash] ON [ops].[event_dedupe] ([dedupe_hash]);
GO


CREATE INDEX [IX_event_dedupe_event_id] ON [ops].[event_dedupe] ([event_id]);
GO


CREATE INDEX [IX_event_dedupe_event_type_kore_id_correlation_id] ON [ops].[event_dedupe] ([event_type], [kore_id], [correlation_id]);
GO


CREATE INDEX [IX_event_dedupe_expires_at] ON [ops].[event_dedupe] ([expires_at]);
GO


CREATE INDEX [IX_event_dedupe_first_seen_at] ON [ops].[event_dedupe] ([first_seen_at]);
GO


CREATE UNIQUE INDEX [IX_event_dedupe_idempotency_key] ON [ops].[event_dedupe] ([idempotency_key]) WHERE [idempotency_key] IS NOT NULL;
GO


CREATE INDEX [IX_event_inbox_correlation_id] ON [ops].[event_inbox] ([correlation_id]);
GO


CREATE INDEX [IX_event_inbox_dead_lettered] ON [ops].[event_inbox] ([dead_lettered]);
GO


CREATE UNIQUE INDEX [IX_event_inbox_event_id] ON [ops].[event_inbox] ([event_id]);
GO


CREATE INDEX [IX_event_inbox_event_type] ON [ops].[event_inbox] ([event_type]);
GO


CREATE INDEX [IX_event_inbox_event_type_kore_id] ON [ops].[event_inbox] ([event_type], [kore_id]);
GO


CREATE INDEX [IX_event_inbox_idempotency_key] ON [ops].[event_inbox] ([idempotency_key]);
GO


CREATE INDEX [IX_event_inbox_kore_id] ON [ops].[event_inbox] ([kore_id]);
GO


CREATE INDEX [IX_event_inbox_kore_id_received_at] ON [ops].[event_inbox] ([kore_id], [received_at]);
GO


CREATE INDEX [IX_event_inbox_next_retry_at] ON [ops].[event_inbox] ([next_retry_at]);
GO


CREATE INDEX [IX_event_inbox_processed_at] ON [ops].[event_inbox] ([processed_at]);
GO


CREATE INDEX [IX_event_inbox_received_at] ON [ops].[event_inbox] ([received_at]);
GO


CREATE INDEX [IX_event_inbox_status] ON [ops].[event_inbox] ([status]);
GO


CREATE INDEX [IX_event_inbox_status_next_retry_at] ON [ops].[event_inbox] ([status], [next_retry_at]);
GO


CREATE INDEX [IX_evidence_bundle_bundle_type] ON [railsync].[evidence_bundle] ([bundle_type]);
GO


CREATE INDEX [IX_evidence_bundle_created_at] ON [railsync].[evidence_bundle] ([created_at]);
GO


CREATE INDEX [IX_evidence_bundle_exported_for_audit] ON [railsync].[evidence_bundle] ([exported_for_audit]);
GO


CREATE INDEX [IX_evidence_bundle_exported_for_regulator] ON [railsync].[evidence_bundle] ([exported_for_regulator]);
GO


CREATE INDEX [IX_evidence_bundle_payment_id] ON [railsync].[evidence_bundle] ([payment_id]);
GO


CREATE INDEX [IX_evidence_pack_blockchain_anchor_tx] ON [ops].[evidence_pack] ([blockchain_anchor_tx]);
GO


CREATE INDEX [IX_evidence_pack_case_id] ON [ops].[evidence_pack] ([case_id]);
GO


CREATE INDEX [IX_evidence_pack_correlation_id] ON [ops].[evidence_pack] ([correlation_id]);
GO


CREATE INDEX [IX_evidence_pack_created_at] ON [ops].[evidence_pack] ([created_at]);
GO


CREATE UNIQUE INDEX [IX_evidence_pack_evidence_pack_id] ON [ops].[evidence_pack] ([evidence_pack_id]);
GO


CREATE INDEX [IX_evidence_pack_expires_at] ON [ops].[evidence_pack] ([expires_at]);
GO


CREATE INDEX [IX_evidence_pack_freeze_id] ON [ops].[evidence_pack] ([freeze_id]);
GO


CREATE INDEX [IX_evidence_pack_kore_id] ON [ops].[evidence_pack] ([kore_id]);
GO


CREATE INDEX [IX_evidence_pack_legal_hold] ON [ops].[evidence_pack] ([legal_hold]);
GO


CREATE INDEX [IX_evidence_pack_mismatch_id] ON [ops].[evidence_pack] ([mismatch_id]);
GO


CREATE INDEX [IX_evidence_pack_pack_hash] ON [ops].[evidence_pack] ([pack_hash]);
GO


CREATE INDEX [IX_evidence_pack_pack_type] ON [ops].[evidence_pack] ([pack_type]);
GO


CREATE INDEX [IX_evidence_pack_pack_type_created_at] ON [ops].[evidence_pack] ([pack_type], [created_at]);
GO


CREATE INDEX [IX_evidence_pack_transaction_id] ON [ops].[evidence_pack] ([transaction_id]);
GO


CREATE INDEX [IX_external_event_event_time_raw] ON [railsync].[external_event] ([event_time_raw]);
GO


CREATE INDEX [IX_external_event_event_type] ON [railsync].[external_event] ([event_type]);
GO


CREATE UNIQUE INDEX [IX_external_event_idempotency_key] ON [railsync].[external_event] ([idempotency_key]);
GO


CREATE INDEX [IX_external_event_processed] ON [railsync].[external_event] ([processed]);
GO


CREATE INDEX [IX_external_event_received_at] ON [railsync].[external_event] ([received_at]);
GO


CREATE INDEX [IX_external_event_source] ON [railsync].[external_event] ([source]);
GO


CREATE INDEX [IX_external_event_source_event_type] ON [railsync].[external_event] ([source], [event_type]);
GO


CREATE INDEX [IX_external_event_source_received_at] ON [railsync].[external_event] ([source], [received_at]);
GO


CREATE INDEX [IX_fabric_crypto_relay_withdrawals_created_at] ON [fabric].[fabric_crypto_relay_withdrawals] ([created_at]);
GO


CREATE UNIQUE INDEX [IX_fabric_crypto_relay_withdrawals_idempotency_key] ON [fabric].[fabric_crypto_relay_withdrawals] ([idempotency_key]);
GO


CREATE INDEX [IX_fabric_crypto_relay_withdrawals_tx_hash] ON [fabric].[fabric_crypto_relay_withdrawals] ([tx_hash]);
GO


CREATE INDEX [IX_fabric_institution_topologies_external_trust_status_fabric_ledger_status] ON [fabric].[fabric_institution_topologies] ([external_trust_status], [fabric_ledger_status]);
GO


CREATE UNIQUE INDEX [IX_fabric_institution_topologies_institution_key] ON [fabric].[fabric_institution_topologies] ([institution_key]);
GO


CREATE UNIQUE INDEX [IX_fabric_ledger_audit_entries_audit_id] ON [fabric].[fabric_ledger_audit_entries] ([audit_id]);
GO


CREATE UNIQUE INDEX [IX_fabric_ledger_audit_entries_idempotency_key] ON [fabric].[fabric_ledger_audit_entries] ([idempotency_key]);
GO


CREATE INDEX [IX_fabric_ledger_audit_entries_resource_type_resource_id_created_at] ON [fabric].[fabric_ledger_audit_entries] ([resource_type], [resource_id], [created_at]);
GO


CREATE INDEX [IX_fabric_ledger_entries_account_id_created_at] ON [fabric].[fabric_ledger_entries] ([account_id], [created_at]);
GO


CREATE UNIQUE INDEX [IX_fabric_ledger_entries_entry_id] ON [fabric].[fabric_ledger_entries] ([entry_id]);
GO


CREATE UNIQUE INDEX [IX_fabric_ledger_entries_idempotency_key] ON [fabric].[fabric_ledger_entries] ([idempotency_key]);
GO


CREATE UNIQUE INDEX [IX_fabric_ledger_reconciliations_idempotency_key] ON [fabric].[fabric_ledger_reconciliations] ([idempotency_key]);
GO


CREATE UNIQUE INDEX [IX_fabric_ledger_reconciliations_reconciliation_id] ON [fabric].[fabric_ledger_reconciliations] ([reconciliation_id]);
GO


CREATE INDEX [IX_fabric_ledger_reconciliations_status_started_at] ON [fabric].[fabric_ledger_reconciliations] ([status], [started_at]);
GO


CREATE UNIQUE INDEX [IX_fabric_ledger_transactions_idempotency_key] ON [fabric].[fabric_ledger_transactions] ([idempotency_key]);
GO


CREATE UNIQUE INDEX [IX_fabric_ledger_transactions_log_id] ON [fabric].[fabric_ledger_transactions] ([log_id]);
GO


CREATE INDEX [IX_fabric_ledger_transactions_transaction_id_created_at] ON [fabric].[fabric_ledger_transactions] ([transaction_id], [created_at]);
GO


CREATE INDEX [IX_forensic_regulator_pack_bank_swift] ON [treasury].[forensic_regulator_pack] ([bank_swift]);
GO


CREATE INDEX [IX_forensic_regulator_pack_generated_at] ON [treasury].[forensic_regulator_pack] ([generated_at]);
GO


CREATE INDEX [IX_forensic_regulator_pack_kore_id] ON [treasury].[forensic_regulator_pack] ([kore_id]);
GO


CREATE INDEX [IX_forensic_regulator_pack_ledger_truth_event_id] ON [treasury].[forensic_regulator_pack] ([ledger_truth_event_id]);
GO


CREATE INDEX [IX_forensic_regulator_pack_pack_status] ON [treasury].[forensic_regulator_pack] ([pack_status]);
GO


CREATE INDEX [IX_forensic_regulator_pack_pack_type] ON [treasury].[forensic_regulator_pack] ([pack_type]);
GO


CREATE INDEX [IX_forensic_regulator_pack_sentinel_action_id] ON [treasury].[forensic_regulator_pack] ([sentinel_action_id]);
GO


CREATE INDEX [IX_forensic_regulator_pack_shadow_ledger_mapping_id] ON [treasury].[forensic_regulator_pack] ([shadow_ledger_mapping_id]);
GO


CREATE INDEX [IX_forensic_regulator_pack_target_regulator] ON [treasury].[forensic_regulator_pack] ([target_regulator]);
GO


CREATE INDEX [IX_foundational_invariants_category] ON [invariants].[foundational_invariants] ([category]);
GO


CREATE INDEX [IX_foundational_invariants_enforcement_level] ON [invariants].[foundational_invariants] ([enforcement_level]);
GO


CREATE UNIQUE INDEX [IX_foundational_invariants_invariant_code] ON [invariants].[foundational_invariants] ([invariant_code]);
GO


CREATE INDEX [IX_foundational_invariants_is_active] ON [invariants].[foundational_invariants] ([is_active]);
GO


CREATE INDEX [IX_idempotency_key_event_type] ON [railsync].[idempotency_key] ([event_type]);
GO


CREATE INDEX [IX_idempotency_key_first_seen_at] ON [railsync].[idempotency_key] ([first_seen_at]);
GO


CREATE UNIQUE INDEX [IX_idempotency_key_idempotency_key] ON [railsync].[idempotency_key] ([idempotency_key]);
GO


CREATE INDEX [IX_idempotency_key_source] ON [railsync].[idempotency_key] ([source]);
GO


CREATE INDEX [IX_idempotency_key_source_event_type] ON [railsync].[idempotency_key] ([source], [event_type]);
GO


CREATE INDEX [IX_invariant_violations_invariant_id] ON [invariants].[invariant_violations] ([invariant_id]);
GO


CREATE INDEX [IX_invariant_violations_is_resolved] ON [invariants].[invariant_violations] ([is_resolved]);
GO


CREATE INDEX [IX_invariant_violations_severity] ON [invariants].[invariant_violations] ([severity]);
GO


CREATE INDEX [IX_invariant_violations_violated_at] ON [invariants].[invariant_violations] ([violated_at]);
GO


CREATE INDEX [IX_issued_cards_activated_at] ON [card_issuance].[issued_cards] ([activated_at]);
GO


CREATE INDEX [IX_issued_cards_activation_status] ON [card_issuance].[issued_cards] ([activation_status]);
GO


CREATE INDEX [IX_issued_cards_card_stock_item_id] ON [card_issuance].[issued_cards] ([card_stock_item_id]);
GO


CREATE INDEX [IX_issued_cards_card_type] ON [card_issuance].[issued_cards] ([card_type]);
GO


CREATE INDEX [IX_issued_cards_cardholder_kore_id] ON [card_issuance].[issued_cards] ([cardholder_kore_id]);
GO


CREATE INDEX [IX_issued_cards_cardholder_kore_id_lifecycle_status] ON [card_issuance].[issued_cards] ([cardholder_kore_id], [lifecycle_status]);
GO


CREATE INDEX [IX_issued_cards_created_at] ON [card_issuance].[issued_cards] ([created_at]);
GO


CREATE UNIQUE INDEX [IX_issued_cards_external_card_id] ON [card_issuance].[issued_cards] ([external_card_id]);
GO


CREATE INDEX [IX_issued_cards_lifecycle_status] ON [card_issuance].[issued_cards] ([lifecycle_status]);
GO


CREATE INDEX [IX_issued_cards_lifecycle_status_activation_status] ON [card_issuance].[issued_cards] ([lifecycle_status], [activation_status]);
GO


CREATE INDEX [IX_issued_cards_limits_profile_id] ON [card_issuance].[issued_cards] ([limits_profile_id]);
GO


CREATE INDEX [IX_issued_cards_masked_pan] ON [card_issuance].[issued_cards] ([masked_pan]);
GO


CREATE INDEX [IX_issued_cards_mirror_group_id] ON [card_issuance].[issued_cards] ([mirror_group_id]);
GO


CREATE INDEX [IX_issued_cards_processor_card_ref] ON [card_issuance].[issued_cards] ([processor_card_ref]);
GO


CREATE INDEX [IX_issued_cards_product_tier] ON [card_issuance].[issued_cards] ([product_tier]);
GO


CREATE INDEX [IX_issued_cards_program_code] ON [card_issuance].[issued_cards] ([program_code]);
GO


CREATE INDEX [IX_issued_cards_program_code_lifecycle_status] ON [card_issuance].[issued_cards] ([program_code], [lifecycle_status]);
GO


CREATE INDEX [IX_issued_cards_replacement_for_card_id] ON [card_issuance].[issued_cards] ([replacement_for_card_id]);
GO


CREATE INDEX [IX_issued_cards_scheme] ON [card_issuance].[issued_cards] ([scheme]);
GO


CREATE INDEX [IX_issued_cards_scheme_product_tier_lifecycle_status] ON [card_issuance].[issued_cards] ([scheme], [product_tier], [lifecycle_status]);
GO


CREATE INDEX [IX_kore_id_anchors_anchor_status] ON [fabric].[kore_id_anchors] ([anchor_status]);
GO


CREATE INDEX [IX_kore_id_anchors_beneficiary_id] ON [fabric].[kore_id_anchors] ([beneficiary_id]);
GO


CREATE INDEX [IX_kore_id_anchors_created_at] ON [fabric].[kore_id_anchors] ([created_at]);
GO


CREATE INDEX [IX_kore_id_anchors_iso20022_msg_id] ON [fabric].[kore_id_anchors] ([iso20022_msg_id]);
GO


CREATE INDEX [IX_kore_id_anchors_kore_id] ON [fabric].[kore_id_anchors] ([kore_id]);
GO


CREATE INDEX [IX_kore_id_anchors_kore_id_vault_id] ON [fabric].[kore_id_anchors] ([kore_id], [vault_id]);
GO


CREATE INDEX [IX_kore_id_anchors_ledger_account_id] ON [fabric].[kore_id_anchors] ([ledger_account_id]);
GO


CREATE INDEX [IX_kore_id_anchors_mt103_reference] ON [fabric].[kore_id_anchors] ([mt103_reference]);
GO


CREATE INDEX [IX_kore_id_anchors_payment_id] ON [fabric].[kore_id_anchors] ([payment_id]);
GO


CREATE INDEX [IX_kore_id_anchors_uetr] ON [fabric].[kore_id_anchors] ([uetr]);
GO


CREATE INDEX [IX_kore_id_anchors_uetr_kore_id] ON [fabric].[kore_id_anchors] ([uetr], [kore_id]);
GO


CREATE INDEX [IX_kore_id_anchors_vault_id] ON [fabric].[kore_id_anchors] ([vault_id]);
GO


CREATE INDEX [IX_krpt_archive_archive_category] ON [fabric].[krpt_archive] ([archive_category]);
GO


CREATE UNIQUE INDEX [IX_krpt_archive_archive_id] ON [fabric].[krpt_archive] ([archive_id]);
GO


CREATE INDEX [IX_krpt_archive_archived_at] ON [fabric].[krpt_archive] ([archived_at]);
GO


CREATE INDEX [IX_krpt_archive_cleanup_job_id] ON [fabric].[krpt_archive] ([cleanup_job_id]);
GO


CREATE INDEX [IX_krpt_archive_environment_id] ON [fabric].[krpt_archive] ([environment_id]);
GO


CREATE INDEX [IX_krpt_archive_event_id] ON [fabric].[krpt_archive] ([event_id]);
GO


CREATE INDEX [IX_krpt_archive_original_id] ON [fabric].[krpt_archive] ([original_id]);
GO


CREATE INDEX [IX_krpt_archive_original_record_id] ON [fabric].[krpt_archive] ([original_record_id]);
GO


CREATE INDEX [IX_krpt_archive_queue_item_id] ON [fabric].[krpt_archive] ([queue_item_id]);
GO


CREATE INDEX [IX_krpt_archive_record_type] ON [fabric].[krpt_archive] ([record_type]);
GO


CREATE INDEX [IX_krpt_archive_record_type_archived_at] ON [fabric].[krpt_archive] ([record_type], [archived_at]);
GO


CREATE INDEX [IX_krpt_archive_sentinel_operator_id] ON [fabric].[krpt_archive] ([sentinel_operator_id]);
GO


CREATE INDEX [IX_krpt_archive_trigger_id] ON [fabric].[krpt_archive] ([trigger_id]);
GO


CREATE INDEX [IX_krpt_archive_vault_id] ON [fabric].[krpt_archive] ([vault_id]);
GO


CREATE INDEX [IX_krpt_events_created_at] ON [fabric].[krpt_events] ([created_at]);
GO


CREATE INDEX [IX_krpt_events_environment_id] ON [fabric].[krpt_events] ([environment_id]);
GO


CREATE UNIQUE INDEX [IX_krpt_events_event_id] ON [fabric].[krpt_events] ([event_id]);
GO


CREATE INDEX [IX_krpt_events_event_type] ON [fabric].[krpt_events] ([event_type]);
GO


CREATE INDEX [IX_krpt_events_incident_id] ON [fabric].[krpt_events] ([incident_id]);
GO


CREATE INDEX [IX_krpt_events_is_archived] ON [fabric].[krpt_events] ([is_archived]);
GO


CREATE INDEX [IX_krpt_events_is_archived_raised_at_utc] ON [fabric].[krpt_events] ([is_archived], [raised_at_utc]);
GO


CREATE INDEX [IX_krpt_events_raised_at_utc] ON [fabric].[krpt_events] ([raised_at_utc]);
GO


CREATE INDEX [IX_krpt_events_sentinel_operator_id] ON [fabric].[krpt_events] ([sentinel_operator_id]);
GO


CREATE INDEX [IX_krpt_events_status] ON [fabric].[krpt_events] ([status]);
GO


CREATE INDEX [IX_krpt_events_trigger_id] ON [fabric].[krpt_events] ([trigger_id]);
GO


CREATE INDEX [IX_krpt_events_trigger_id_status] ON [fabric].[krpt_events] ([trigger_id], [status]);
GO


CREATE INDEX [IX_krpt_events_vault_id] ON [fabric].[krpt_events] ([vault_id]);
GO


CREATE INDEX [IX_krpt_queue_action_type] ON [fabric].[krpt_queue] ([action_type]);
GO


CREATE INDEX [IX_krpt_queue_created_at] ON [fabric].[krpt_queue] ([created_at]);
GO


CREATE INDEX [IX_krpt_queue_environment_id] ON [fabric].[krpt_queue] ([environment_id]);
GO


CREATE INDEX [IX_krpt_queue_event_id] ON [fabric].[krpt_queue] ([event_id]);
GO


CREATE INDEX [IX_krpt_queue_is_archived] ON [fabric].[krpt_queue] ([is_archived]);
GO


CREATE INDEX [IX_krpt_queue_is_archived_status] ON [fabric].[krpt_queue] ([is_archived], [status]);
GO


CREATE INDEX [IX_krpt_queue_priority] ON [fabric].[krpt_queue] ([priority]);
GO


CREATE UNIQUE INDEX [IX_krpt_queue_queue_item_id] ON [fabric].[krpt_queue] ([queue_item_id]);
GO


CREATE INDEX [IX_krpt_queue_scheduled_at] ON [fabric].[krpt_queue] ([scheduled_at]);
GO


CREATE INDEX [IX_krpt_queue_sentinel_operator_id] ON [fabric].[krpt_queue] ([sentinel_operator_id]);
GO


CREATE INDEX [IX_krpt_queue_status] ON [fabric].[krpt_queue] ([status]);
GO


CREATE INDEX [IX_krpt_queue_status_priority_scheduled_at] ON [fabric].[krpt_queue] ([status], [priority], [scheduled_at]);
GO


CREATE INDEX [IX_krpt_queue_trigger_id] ON [fabric].[krpt_queue] ([trigger_id]);
GO


CREATE INDEX [IX_krpt_queue_vault_id] ON [fabric].[krpt_queue] ([vault_id]);
GO


CREATE INDEX [IX_krpt_triggers_created_at] ON [fabric].[krpt_triggers] ([created_at]);
GO


CREATE INDEX [IX_krpt_triggers_environment_id] ON [fabric].[krpt_triggers] ([environment_id]);
GO


CREATE INDEX [IX_krpt_triggers_incident_id] ON [fabric].[krpt_triggers] ([incident_id]);
GO


CREATE INDEX [IX_krpt_triggers_is_active] ON [fabric].[krpt_triggers] ([is_active]);
GO


CREATE INDEX [IX_krpt_triggers_is_active_is_archived] ON [fabric].[krpt_triggers] ([is_active], [is_archived]);
GO


CREATE INDEX [IX_krpt_triggers_is_archived] ON [fabric].[krpt_triggers] ([is_archived]);
GO


CREATE INDEX [IX_krpt_triggers_name] ON [fabric].[krpt_triggers] ([name]);
GO


CREATE INDEX [IX_krpt_triggers_sentinel_operator_id] ON [fabric].[krpt_triggers] ([sentinel_operator_id]);
GO


CREATE UNIQUE INDEX [IX_krpt_triggers_trigger_id] ON [fabric].[krpt_triggers] ([trigger_id]);
GO


CREATE INDEX [IX_krpt_triggers_trigger_type] ON [fabric].[krpt_triggers] ([trigger_type]);
GO


CREATE INDEX [IX_krpt_triggers_vault_id] ON [fabric].[krpt_triggers] ([vault_id]);
GO


CREATE INDEX [IX_krpt_triggers_vault_id_is_active] ON [fabric].[krpt_triggers] ([vault_id], [is_active]);
GO


CREATE INDEX [IX_ledger_truth_event_bank_swift_ack_status] ON [treasury].[ledger_truth_event] ([bank_swift], [ack_status]);
GO


CREATE INDEX [IX_ledger_truth_event_kore_id] ON [treasury].[ledger_truth_event] ([kore_id]);
GO


CREATE INDEX [IX_ledger_truth_event_liability_clock_start] ON [treasury].[ledger_truth_event] ([liability_clock_start]);
GO


CREATE INDEX [IX_ledger_truth_event_message_type_received_at] ON [treasury].[ledger_truth_event] ([message_type], [received_at]);
GO


CREATE INDEX [IX_ledger_truth_event_posting_status] ON [treasury].[ledger_truth_event] ([posting_status]);
GO


CREATE INDEX [IX_ledger_truth_event_settlement_reference] ON [treasury].[ledger_truth_event] ([settlement_reference]);
GO


CREATE INDEX [IX_ledger_truth_event_uetr] ON [treasury].[ledger_truth_event] ([uetr]);
GO


CREATE INDEX [IX_limits_profiles_created_at] ON [card_issuance].[limits_profiles] ([created_at]);
GO


CREATE INDEX [IX_limits_profiles_currency] ON [card_issuance].[limits_profiles] ([currency]);
GO


CREATE INDEX [IX_limits_profiles_is_active] ON [card_issuance].[limits_profiles] ([is_active]);
GO


CREATE INDEX [IX_limits_profiles_is_default] ON [card_issuance].[limits_profiles] ([is_default]);
GO


CREATE INDEX [IX_limits_profiles_profile_name] ON [card_issuance].[limits_profiles] ([profile_name]);
GO


CREATE INDEX [IX_limits_profiles_program_code] ON [card_issuance].[limits_profiles] ([program_code]);
GO


CREATE INDEX [IX_limits_profiles_program_code_is_active] ON [card_issuance].[limits_profiles] ([program_code], [is_active]);
GO


CREATE INDEX [IX_limits_profiles_program_code_is_default] ON [card_issuance].[limits_profiles] ([program_code], [is_default]);
GO


CREATE INDEX [IX_MigrationNotifications_MigrationId] ON [fabric].[MigrationNotifications] ([MigrationId]);
GO


CREATE INDEX [IX_MigrationNotifications_Status_CreatedAt] ON [fabric].[MigrationNotifications] ([Status], [CreatedAt]);
GO


CREATE INDEX [IX_module_registrations_ModuleType] ON [fabric].[module_registrations] ([ModuleType]);
GO


CREATE INDEX [IX_module_registrations_Status] ON [fabric].[module_registrations] ([Status]);
GO


CREATE INDEX [IX_module_registrations_TenantId] ON [fabric].[module_registrations] ([TenantId]);
GO


CREATE INDEX [IX_nostro_accounts_swift_code] ON [fabric].[nostro_accounts] ([swift_code]);
GO


CREATE INDEX [IX_nostro_accounts_vault_id] ON [fabric].[nostro_accounts] ([vault_id]);
GO


CREATE INDEX [IX_nostro_accounts_vault_id_currency] ON [fabric].[nostro_accounts] ([vault_id], [currency]);
GO


CREATE INDEX [IX_nostro_payment_authorizations_nostro_account_id] ON [fabric].[nostro_payment_authorizations] ([nostro_account_id]);
GO


CREATE INDEX [IX_nostro_payment_authorizations_vault_id] ON [fabric].[nostro_payment_authorizations] ([vault_id]);
GO


CREATE INDEX [IX_nostro_payment_authorizations_vault_id_is_active] ON [fabric].[nostro_payment_authorizations] ([vault_id], [is_active]);
GO


CREATE INDEX [IX_nostro_transactions_payment_id] ON [fabric].[nostro_transactions] ([payment_id]);
GO


CREATE INDEX [IX_nostro_transactions_source_vault_id] ON [fabric].[nostro_transactions] ([source_vault_id]);
GO


CREATE INDEX [IX_nostro_transactions_status] ON [fabric].[nostro_transactions] ([status]);
GO


CREATE INDEX [IX_nostro_transactions_target_nostro_account_id] ON [fabric].[nostro_transactions] ([target_nostro_account_id]);
GO


CREATE INDEX [IX_nostro_transactions_uetr] ON [fabric].[nostro_transactions] ([uetr]);
GO


CREATE INDEX [IX_notification_outbox_approval_request_id] ON [ops].[notification_outbox] ([approval_request_id]);
GO


CREATE INDEX [IX_notification_outbox_case_id] ON [ops].[notification_outbox] ([case_id]);
GO


CREATE INDEX [IX_notification_outbox_channel] ON [ops].[notification_outbox] ([channel]);
GO


CREATE INDEX [IX_notification_outbox_channel_status] ON [ops].[notification_outbox] ([channel], [status]);
GO


CREATE INDEX [IX_notification_outbox_correlation_id] ON [ops].[notification_outbox] ([correlation_id]);
GO


CREATE INDEX [IX_notification_outbox_kore_id] ON [ops].[notification_outbox] ([kore_id]);
GO


CREATE INDEX [IX_notification_outbox_next_retry_at] ON [ops].[notification_outbox] ([next_retry_at]);
GO


CREATE UNIQUE INDEX [IX_notification_outbox_notification_id] ON [ops].[notification_outbox] ([notification_id]);
GO


CREATE INDEX [IX_notification_outbox_notification_type] ON [ops].[notification_outbox] ([notification_type]);
GO


CREATE INDEX [IX_notification_outbox_priority] ON [ops].[notification_outbox] ([priority]);
GO


CREATE INDEX [IX_notification_outbox_scheduled_at] ON [ops].[notification_outbox] ([scheduled_at]);
GO


CREATE INDEX [IX_notification_outbox_sent_at] ON [ops].[notification_outbox] ([sent_at]);
GO


CREATE INDEX [IX_notification_outbox_status] ON [ops].[notification_outbox] ([status]);
GO


CREATE INDEX [IX_notification_outbox_status_next_retry_at] ON [ops].[notification_outbox] ([status], [next_retry_at]);
GO


CREATE INDEX [IX_notification_outbox_status_scheduled_at] ON [ops].[notification_outbox] ([status], [scheduled_at]);
GO


CREATE INDEX [IX_partner_application_audit_events_ApplicationId] ON [fabric].[partner_application_audit_events] ([ApplicationId]);
GO


CREATE INDEX [IX_partner_application_documents_ApplicationId] ON [fabric].[partner_application_documents] ([ApplicationId]);
GO


CREATE INDEX [IX_partner_application_state_transitions_ApplicationId] ON [fabric].[partner_application_state_transitions] ([ApplicationId]);
GO


CREATE INDEX [IX_partner_compliance_mappings_PartnerId] ON [fabric].[partner_compliance_mappings] ([PartnerId]);
GO


CREATE INDEX [IX_partner_credentials_PartnerId] ON [fabric].[partner_credentials] ([PartnerId]);
GO


CREATE INDEX [IX_partner_cross_integration_events_ApplicationId] ON [fabric].[partner_cross_integration_events] ([ApplicationId]);
GO


CREATE INDEX [IX_partner_integrations_PartnerId] ON [fabric].[partner_integrations] ([PartnerId]);
GO


CREATE INDEX [IX_partner_lick_signatures_ApplicationId] ON [fabric].[partner_lick_signatures] ([ApplicationId]);
GO


CREATE INDEX [IX_partner_maturity_scores_PartnerId] ON [fabric].[partner_maturity_scores] ([PartnerId]);
GO


CREATE INDEX [IX_partner_orchestration_steps_ApplicationId] ON [fabric].[partner_orchestration_steps] ([ApplicationId]);
GO


CREATE INDEX [IX_partner_risk_assessments_PartnerId] ON [fabric].[partner_risk_assessments] ([PartnerId]);
GO


CREATE INDEX [IX_partner_uv_checks_ApplicationId] ON [fabric].[partner_uv_checks] ([ApplicationId]);
GO


CREATE INDEX [IX_partner_validation_gates_ApplicationId] ON [fabric].[partner_validation_gates] ([ApplicationId]);
GO


CREATE INDEX [IX_partner_verification_results_ApplicationId] ON [fabric].[partner_verification_results] ([ApplicationId]);
GO


CREATE INDEX [IX_payment_correlation_id] ON [settlement].[payment] ([correlation_id]);
GO


CREATE INDEX [IX_payment_created_at] ON [settlement].[payment] ([created_at]);
GO


CREATE INDEX [IX_payment_current_state] ON [settlement].[payment] ([current_state]);
GO


CREATE INDEX [IX_payment_current_state_is_frozen] ON [settlement].[payment] ([current_state], [is_frozen]);
GO


CREATE INDEX [IX_payment_fedwire_ref] ON [settlement].[payment] ([fedwire_ref]);
GO


CREATE INDEX [IX_payment_is_frozen] ON [settlement].[payment] ([is_frozen]);
GO


CREATE UNIQUE INDEX [IX_payment_kore_id] ON [settlement].[payment] ([kore_id]);
GO


CREATE INDEX [IX_payment_rail_current_state] ON [settlement].[payment] ([rail], [current_state]);
GO


CREATE INDEX [IX_payment_uetr] ON [settlement].[payment] ([uetr]);
GO


CREATE INDEX [IX_payment_state_transition_at] ON [settlement].[payment_state_transition] ([at]);
GO


CREATE INDEX [IX_payment_state_transition_correlation_id] ON [settlement].[payment_state_transition] ([correlation_id]);
GO


CREATE INDEX [IX_payment_state_transition_from_state_to_state] ON [settlement].[payment_state_transition] ([from_state], [to_state]);
GO


CREATE INDEX [IX_payment_state_transition_payment_id] ON [settlement].[payment_state_transition] ([payment_id]);
GO


CREATE INDEX [IX_payment_state_transition_payment_id_at] ON [settlement].[payment_state_transition] ([payment_id], [at]);
GO


CREATE INDEX [IX_payment_state_transition_to_state] ON [settlement].[payment_state_transition] ([to_state]);
GO


CREATE INDEX [IX_payment_status_view_current_state] ON [settlement].[payment_status_view] ([current_state]);
GO


CREATE INDEX [IX_payment_status_view_current_state_is_frozen] ON [settlement].[payment_status_view] ([current_state], [is_frozen]);
GO


CREATE INDEX [IX_payment_status_view_escalation_level] ON [settlement].[payment_status_view] ([escalation_level]);
GO


CREATE INDEX [IX_payment_status_view_is_frozen] ON [settlement].[payment_status_view] ([is_frozen]);
GO


CREATE UNIQUE INDEX [IX_payment_status_view_kore_id] ON [settlement].[payment_status_view] ([kore_id]);
GO


CREATE INDEX [IX_payment_status_view_last_evidence_at] ON [settlement].[payment_status_view] ([last_evidence_at]);
GO


CREATE INDEX [IX_payment_status_view_sla_breached_sla_deadline] ON [settlement].[payment_status_view] ([sla_breached], [sla_deadline]);
GO


CREATE INDEX [IX_payment_status_view_sla_deadline] ON [settlement].[payment_status_view] ([sla_deadline]);
GO


CREATE INDEX [IX_payment_status_view_uetr] ON [settlement].[payment_status_view] ([uetr]);
GO


CREATE INDEX [IX_payment_status_view_visibility_state] ON [settlement].[payment_status_view] ([visibility_state]);
GO


CREATE INDEX [IX_platform_audit_trail_EntityType_EntityId] ON [fabric].[platform_audit_trail] ([EntityType], [EntityId]);
GO


CREATE INDEX [IX_platform_audit_trail_EventType] ON [fabric].[platform_audit_trail] ([EventType]);
GO


CREATE INDEX [IX_platform_audit_trail_OccurredAt] ON [fabric].[platform_audit_trail] ([OccurredAt]);
GO


CREATE INDEX [IX_platform_audit_trail_TenantId] ON [fabric].[platform_audit_trail] ([TenantId]);
GO


CREATE INDEX [IX_post_settlement_escalation_created_at] ON [settlement].[post_settlement_escalation] ([created_at]);
GO


CREATE INDEX [IX_post_settlement_escalation_level] ON [settlement].[post_settlement_escalation] ([level]);
GO


CREATE INDEX [IX_post_settlement_escalation_level_status] ON [settlement].[post_settlement_escalation] ([level], [status]);
GO


CREATE INDEX [IX_post_settlement_escalation_payment_id] ON [settlement].[post_settlement_escalation] ([payment_id]);
GO


CREATE INDEX [IX_post_settlement_escalation_payment_id_status] ON [settlement].[post_settlement_escalation] ([payment_id], [status]);
GO


CREATE INDEX [IX_post_settlement_escalation_status] ON [settlement].[post_settlement_escalation] ([status]);
GO


CREATE INDEX [IX_post_settlement_escalation_trigger_id] ON [settlement].[post_settlement_escalation] ([trigger_id]);
GO


CREATE INDEX [IX_post_settlement_trigger_armed_at] ON [settlement].[post_settlement_trigger] ([armed_at]);
GO


CREATE INDEX [IX_post_settlement_trigger_fired_at] ON [settlement].[post_settlement_trigger] ([fired_at]);
GO


CREATE INDEX [IX_post_settlement_trigger_payment_id] ON [settlement].[post_settlement_trigger] ([payment_id]);
GO


CREATE INDEX [IX_post_settlement_trigger_payment_id_status] ON [settlement].[post_settlement_trigger] ([payment_id], [status]);
GO


CREATE INDEX [IX_post_settlement_trigger_sla_deadline] ON [settlement].[post_settlement_trigger] ([sla_deadline]);
GO


CREATE INDEX [IX_post_settlement_trigger_status] ON [settlement].[post_settlement_trigger] ([status]);
GO


CREATE INDEX [IX_post_settlement_trigger_status_trigger_type] ON [settlement].[post_settlement_trigger] ([status], [trigger_type]);
GO


CREATE INDEX [IX_post_settlement_trigger_trigger_type] ON [settlement].[post_settlement_trigger] ([trigger_type]);
GO


CREATE INDEX [IX_posting_visibility_is_customer_visible] ON [settlement].[posting_visibility] ([is_customer_visible]);
GO


CREATE INDEX [IX_posting_visibility_last_checked_at] ON [settlement].[posting_visibility] ([last_checked_at]);
GO


CREATE INDEX [IX_posting_visibility_payment_id] ON [settlement].[posting_visibility] ([payment_id]);
GO


CREATE INDEX [IX_posting_visibility_payment_id_is_customer_visible] ON [settlement].[posting_visibility] ([payment_id], [is_customer_visible]);
GO


CREATE INDEX [IX_ProductionUsers_AssociatedVaultId] ON [fabric].[ProductionUsers] ([AssociatedVaultId]);
GO


CREATE INDEX [IX_ProductionUsers_SandboxUserId] ON [fabric].[ProductionUsers] ([SandboxUserId]);
GO


CREATE UNIQUE INDEX [IX_ProductionUsers_Username] ON [fabric].[ProductionUsers] ([Username]);
GO


CREATE INDEX [IX_rail_maturity_scores_RailId] ON [fabric].[rail_maturity_scores] ([RailId]);
GO


CREATE INDEX [IX_rail_maturity_scores_TenantId] ON [fabric].[rail_maturity_scores] ([TenantId]);
GO


CREATE INDEX [IX_rail_maturity_scores_TenantId_RailId_ScoredAt] ON [fabric].[rail_maturity_scores] ([TenantId], [RailId], [ScoredAt]);
GO


CREATE INDEX [IX_rail_provisions_RailType] ON [fabric].[rail_provisions] ([RailType]);
GO


CREATE INDEX [IX_rail_provisions_Status] ON [fabric].[rail_provisions] ([Status]);
GO


CREATE INDEX [IX_rail_provisions_TenantId] ON [fabric].[rail_provisions] ([TenantId]);
GO


CREATE INDEX [IX_reconciliation_break_age_bucket] ON [railsync].[reconciliation_break] ([age_bucket]);
GO


CREATE INDEX [IX_reconciliation_break_break_type] ON [railsync].[reconciliation_break] ([break_type]);
GO


CREATE INDEX [IX_reconciliation_break_opened_at] ON [railsync].[reconciliation_break] ([opened_at]);
GO


CREATE INDEX [IX_reconciliation_break_owner_queue] ON [railsync].[reconciliation_break] ([owner_queue]);
GO


CREATE INDEX [IX_reconciliation_break_owner_queue_status] ON [railsync].[reconciliation_break] ([owner_queue], [status]);
GO


CREATE INDEX [IX_reconciliation_break_payment_id] ON [railsync].[reconciliation_break] ([payment_id]);
GO


CREATE INDEX [IX_reconciliation_break_severity] ON [railsync].[reconciliation_break] ([severity]);
GO


CREATE INDEX [IX_reconciliation_break_sla_deadline] ON [railsync].[reconciliation_break] ([sla_deadline]);
GO


CREATE INDEX [IX_reconciliation_break_status] ON [railsync].[reconciliation_break] ([status]);
GO


CREATE INDEX [IX_reconciliation_break_status_severity] ON [railsync].[reconciliation_break] ([status], [severity]);
GO


CREATE INDEX [IX_reconciliation_break_status_sla_deadline] ON [railsync].[reconciliation_break] ([status], [sla_deadline]);
GO


CREATE INDEX [IX_report_artifacts_SubscriptionId] ON [fabric].[report_artifacts] ([SubscriptionId]);
GO


CREATE INDEX [IX_report_artifacts_TenantId] ON [fabric].[report_artifacts] ([TenantId]);
GO


CREATE INDEX [IX_report_subscriptions_ReportType] ON [fabric].[report_subscriptions] ([ReportType]);
GO


CREATE INDEX [IX_report_subscriptions_Status] ON [fabric].[report_subscriptions] ([Status]);
GO


CREATE INDEX [IX_report_subscriptions_TenantId] ON [fabric].[report_subscriptions] ([TenantId]);
GO


CREATE INDEX [IX_reversal_break_id] ON [railsync].[reversal] ([break_id]);
GO


CREATE INDEX [IX_reversal_created_at] ON [railsync].[reversal] ([created_at]);
GO


CREATE INDEX [IX_reversal_original_payment_id] ON [railsync].[reversal] ([original_payment_id]);
GO


CREATE INDEX [IX_reversal_recovery_confirmed] ON [railsync].[reversal] ([recovery_confirmed]);
GO


CREATE INDEX [IX_reversal_reversal_type] ON [railsync].[reversal] ([reversal_type]);
GO


CREATE INDEX [IX_reversal_status] ON [railsync].[reversal] ([status]);
GO


CREATE INDEX [IX_sa_reconciliation_runs_created_at] ON [reconciliation].[sa_reconciliation_runs] ([created_at]);
GO


CREATE UNIQUE INDEX [IX_sa_reconciliation_runs_directive_id] ON [reconciliation].[sa_reconciliation_runs] ([directive_id]);
GO


CREATE INDEX [IX_sa_reconciliation_runs_status] ON [reconciliation].[sa_reconciliation_runs] ([status]);
GO


CREATE INDEX [IX_sentinel_chat_conversations_Persona] ON [fabric].[sentinel_chat_conversations] ([Persona]);
GO


CREATE INDEX [IX_sentinel_chat_conversations_Status] ON [fabric].[sentinel_chat_conversations] ([Status]);
GO


CREATE INDEX [IX_sentinel_chat_conversations_TenantId] ON [fabric].[sentinel_chat_conversations] ([TenantId]);
GO


CREATE INDEX [IX_sentinel_chat_messages_ConversationId] ON [fabric].[sentinel_chat_messages] ([ConversationId]);
GO


CREATE INDEX [IX_sentinel_enforcement_action_action_status] ON [treasury].[sentinel_enforcement_action] ([action_status]);
GO


CREATE INDEX [IX_sentinel_enforcement_action_action_type] ON [treasury].[sentinel_enforcement_action] ([action_type]);
GO


CREATE INDEX [IX_sentinel_enforcement_action_bank_swift] ON [treasury].[sentinel_enforcement_action] ([bank_swift]);
GO


CREATE INDEX [IX_sentinel_enforcement_action_enforcement_mode] ON [treasury].[sentinel_enforcement_action] ([enforcement_mode]);
GO


CREATE INDEX [IX_sentinel_enforcement_action_escalation_tier] ON [treasury].[sentinel_enforcement_action] ([escalation_tier]);
GO


CREATE INDEX [IX_sentinel_enforcement_action_kore_id] ON [treasury].[sentinel_enforcement_action] ([kore_id]);
GO


CREATE INDEX [IX_sentinel_enforcement_action_ledger_truth_event_id] ON [treasury].[sentinel_enforcement_action] ([ledger_truth_event_id]);
GO


CREATE INDEX [IX_sentinel_enforcement_action_shadow_ledger_mapping_id] ON [treasury].[sentinel_enforcement_action] ([shadow_ledger_mapping_id]);
GO


CREATE INDEX [IX_sentinel_enforcement_action_triggered_at] ON [treasury].[sentinel_enforcement_action] ([triggered_at]);
GO


CREATE UNIQUE INDEX [IX_sentinel_live_monitor_alerts_alert_id] ON [fabric].[sentinel_live_monitor_alerts] ([alert_id]);
GO


CREATE INDEX [IX_sentinel_live_monitor_alerts_condition] ON [fabric].[sentinel_live_monitor_alerts] ([condition]);
GO


CREATE INDEX [IX_sentinel_live_monitor_alerts_condition_is_active] ON [fabric].[sentinel_live_monitor_alerts] ([condition], [is_active]);
GO


CREATE INDEX [IX_sentinel_live_monitor_alerts_correlation_id] ON [fabric].[sentinel_live_monitor_alerts] ([correlation_id]);
GO


CREATE INDEX [IX_sentinel_live_monitor_alerts_is_active] ON [fabric].[sentinel_live_monitor_alerts] ([is_active]);
GO


CREATE INDEX [IX_sentinel_live_monitor_alerts_raised_at] ON [fabric].[sentinel_live_monitor_alerts] ([raised_at]);
GO


CREATE INDEX [IX_sentinel_live_monitor_alerts_vault_id] ON [fabric].[sentinel_live_monitor_alerts] ([vault_id]);
GO


CREATE UNIQUE INDEX [IX_sentinel_live_monitor_artifacts_artifact_id] ON [fabric].[sentinel_live_monitor_artifacts] ([artifact_id]);
GO


CREATE INDEX [IX_sentinel_live_monitor_artifacts_artifact_type] ON [fabric].[sentinel_live_monitor_artifacts] ([artifact_type]);
GO


CREATE INDEX [IX_sentinel_live_monitor_artifacts_artifact_type_collected_at] ON [fabric].[sentinel_live_monitor_artifacts] ([artifact_type], [collected_at]);
GO


CREATE INDEX [IX_sentinel_live_monitor_artifacts_collected_at] ON [fabric].[sentinel_live_monitor_artifacts] ([collected_at]);
GO


CREATE INDEX [IX_sentinel_live_monitor_artifacts_correlation_id] ON [fabric].[sentinel_live_monitor_artifacts] ([correlation_id]);
GO


CREATE INDEX [IX_sentinel_live_monitor_artifacts_vault_id] ON [fabric].[sentinel_live_monitor_artifacts] ([vault_id]);
GO


CREATE INDEX [IX_sentinel_live_monitor_authority_chain_links_authority] ON [fabric].[sentinel_live_monitor_authority_chain_links] ([authority]);
GO


CREATE INDEX [IX_sentinel_live_monitor_authority_chain_links_chain_id] ON [fabric].[sentinel_live_monitor_authority_chain_links] ([chain_id]);
GO


CREATE UNIQUE INDEX [IX_sentinel_live_monitor_authority_chain_links_chain_id_position] ON [fabric].[sentinel_live_monitor_authority_chain_links] ([chain_id], [position]);
GO


CREATE INDEX [IX_sentinel_live_monitor_authority_chain_links_is_valid] ON [fabric].[sentinel_live_monitor_authority_chain_links] ([is_valid]);
GO


CREATE INDEX [IX_sentinel_live_monitor_downstream_systems_is_active] ON [fabric].[sentinel_live_monitor_downstream_systems] ([is_active]);
GO


CREATE INDEX [IX_sentinel_live_monitor_downstream_systems_status] ON [fabric].[sentinel_live_monitor_downstream_systems] ([status]);
GO


CREATE INDEX [IX_sentinel_live_monitor_downstream_systems_status_is_active] ON [fabric].[sentinel_live_monitor_downstream_systems] ([status], [is_active]);
GO


CREATE UNIQUE INDEX [IX_sentinel_live_monitor_downstream_systems_system_id] ON [fabric].[sentinel_live_monitor_downstream_systems] ([system_id]);
GO


CREATE UNIQUE INDEX [IX_sentinel_live_monitor_recoveries_recovery_id] ON [fabric].[sentinel_live_monitor_recoveries] ([recovery_id]);
GO


CREATE INDEX [IX_sentinel_live_monitor_recoveries_started_at] ON [fabric].[sentinel_live_monitor_recoveries] ([started_at]);
GO


CREATE INDEX [IX_sentinel_live_monitor_recoveries_status] ON [fabric].[sentinel_live_monitor_recoveries] ([status]);
GO


CREATE INDEX [IX_sentinel_live_monitor_recoveries_triggering_alert_id] ON [fabric].[sentinel_live_monitor_recoveries] ([triggering_alert_id]);
GO


CREATE INDEX [IX_sentinel_live_monitor_recoveries_triggering_condition] ON [fabric].[sentinel_live_monitor_recoveries] ([triggering_condition]);
GO


CREATE INDEX [IX_sentinel_live_monitor_recoveries_triggering_condition_status] ON [fabric].[sentinel_live_monitor_recoveries] ([triggering_condition], [status]);
GO


CREATE INDEX [IX_sentinel_live_monitor_states_health_status] ON [fabric].[sentinel_live_monitor_states] ([health_status]);
GO


CREATE INDEX [IX_sentinel_live_monitor_states_monitor_mode] ON [fabric].[sentinel_live_monitor_states] ([monitor_mode]);
GO


CREATE UNIQUE INDEX [IX_sentinel_live_monitor_states_state_id] ON [fabric].[sentinel_live_monitor_states] ([state_id]);
GO


CREATE INDEX [IX_sentinel_live_monitor_states_timestamp] ON [fabric].[sentinel_live_monitor_states] ([timestamp]);
GO


CREATE INDEX [IX_sentinel_operators_app_registration_id] ON [fabric].[sentinel_operators] ([app_registration_id]);
GO


CREATE INDEX [IX_sentinel_operators_azure_principal_id] ON [fabric].[sentinel_operators] ([azure_principal_id]);
GO


CREATE INDEX [IX_sentinel_operators_created_at] ON [fabric].[sentinel_operators] ([created_at]);
GO


CREATE INDEX [IX_sentinel_operators_email] ON [fabric].[sentinel_operators] ([email]);
GO


CREATE INDEX [IX_sentinel_operators_is_active] ON [fabric].[sentinel_operators] ([is_active]);
GO


CREATE INDEX [IX_sentinel_operators_is_active_is_authorized] ON [fabric].[sentinel_operators] ([is_active], [is_authorized]);
GO


CREATE INDEX [IX_sentinel_operators_is_authorized] ON [fabric].[sentinel_operators] ([is_authorized]);
GO


CREATE INDEX [IX_sentinel_operators_is_canonical_allowed] ON [fabric].[sentinel_operators] ([is_canonical_allowed]);
GO


CREATE INDEX [IX_sentinel_operators_kore_identity_id] ON [fabric].[sentinel_operators] ([kore_identity_id]);
GO


CREATE UNIQUE INDEX [IX_sentinel_operators_operator_id] ON [fabric].[sentinel_operators] ([operator_id]);
GO


CREATE INDEX [IX_sentinel_operators_operator_name] ON [fabric].[sentinel_operators] ([operator_name]);
GO


CREATE INDEX [IX_sentinel_operators_operator_type] ON [fabric].[sentinel_operators] ([operator_type]);
GO


CREATE INDEX [IX_sentinel_operators_role] ON [fabric].[sentinel_operators] ([role]);
GO


CREATE INDEX [IX_sentinel_operators_role_is_active] ON [fabric].[sentinel_operators] ([role], [is_active]);
GO


CREATE INDEX [IX_sentinel_operators_service_principal_id] ON [fabric].[sentinel_operators] ([service_principal_id]);
GO


CREATE INDEX [IX_sentinel_rule_EffectiveFrom] ON [ops].[sentinel_rule] ([EffectiveFrom]);
GO


CREATE INDEX [IX_sentinel_rule_EffectiveUntil] ON [ops].[sentinel_rule] ([EffectiveUntil]);
GO


CREATE INDEX [IX_sentinel_rule_IsEnabled] ON [ops].[sentinel_rule] ([IsEnabled]);
GO


CREATE INDEX [IX_sentinel_rule_IsEnabled_Priority] ON [ops].[sentinel_rule] ([IsEnabled], [Priority]);
GO


CREATE INDEX [IX_sentinel_rule_Priority] ON [ops].[sentinel_rule] ([Priority]);
GO


CREATE INDEX [IX_sentinel_rule_RuleCategory] ON [ops].[sentinel_rule] ([RuleCategory]);
GO


CREATE INDEX [IX_sentinel_rule_RuleCategory_IsEnabled] ON [ops].[sentinel_rule] ([RuleCategory], [IsEnabled]);
GO


CREATE UNIQUE INDEX [IX_sentinel_rule_RuleCode] ON [ops].[sentinel_rule] ([RuleCode]);
GO


CREATE INDEX [IX_sentinel_rule_RuleType] ON [ops].[sentinel_rule] ([RuleType]);
GO


CREATE INDEX [IX_sentinel_rule_execution_action_executed] ON [ops].[sentinel_rule_execution] ([action_executed]);
GO


CREATE INDEX [IX_sentinel_rule_execution_condition_met] ON [ops].[sentinel_rule_execution] ([condition_met]);
GO


CREATE INDEX [IX_sentinel_rule_execution_correlation_id] ON [ops].[sentinel_rule_execution] ([correlation_id]);
GO


CREATE INDEX [IX_sentinel_rule_execution_created_case_id] ON [ops].[sentinel_rule_execution] ([created_case_id]);
GO


CREATE INDEX [IX_sentinel_rule_execution_created_freeze_id] ON [ops].[sentinel_rule_execution] ([created_freeze_id]);
GO


CREATE INDEX [IX_sentinel_rule_execution_evaluated_at] ON [ops].[sentinel_rule_execution] ([evaluated_at]);
GO


CREATE INDEX [IX_sentinel_rule_execution_kore_id] ON [ops].[sentinel_rule_execution] ([kore_id]);
GO


CREATE INDEX [IX_sentinel_rule_execution_kore_id_evaluated_at] ON [ops].[sentinel_rule_execution] ([kore_id], [evaluated_at]);
GO


CREATE INDEX [IX_sentinel_rule_execution_rule_code] ON [ops].[sentinel_rule_execution] ([rule_code]);
GO


CREATE INDEX [IX_sentinel_rule_execution_rule_id] ON [ops].[sentinel_rule_execution] ([rule_id]);
GO


CREATE INDEX [IX_sentinel_rule_execution_rule_id_evaluated_at] ON [ops].[sentinel_rule_execution] ([rule_id], [evaluated_at]);
GO


CREATE INDEX [IX_sentinel_rule_execution_trigger_event_id] ON [ops].[sentinel_rule_execution] ([trigger_event_id]);
GO


CREATE INDEX [IX_sentinel_rule_execution_txn_state_id] ON [ops].[sentinel_rule_execution] ([txn_state_id]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_BlockchainAnchoredAt] ON [settlement_authority].[settlement_authority_audit_hashes] ([BlockchainAnchoredAt]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_BlockchainNetwork] ON [settlement_authority].[settlement_authority_audit_hashes] ([BlockchainNetwork]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_BlockchainTxHash] ON [settlement_authority].[settlement_authority_audit_hashes] ([BlockchainTxHash]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_ChainHash] ON [settlement_authority].[settlement_authority_audit_hashes] ([ChainHash]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_ContentHash] ON [settlement_authority].[settlement_authority_audit_hashes] ([ContentHash]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_CreatedAt] ON [settlement_authority].[settlement_authority_audit_hashes] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_EntityId] ON [settlement_authority].[settlement_authority_audit_hashes] ([EntityId]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_EntityType] ON [settlement_authority].[settlement_authority_audit_hashes] ([EntityType]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_EntityType_EntityId] ON [settlement_authority].[settlement_authority_audit_hashes] ([EntityType], [EntityId]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_audit_hashes_HashId] ON [settlement_authority].[settlement_authority_audit_hashes] ([HashId]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_IsBlockchainAnchored] ON [settlement_authority].[settlement_authority_audit_hashes] ([IsBlockchainAnchored]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_IsBlockchainAnchored_BlockchainNetwork] ON [settlement_authority].[settlement_authority_audit_hashes] ([IsBlockchainAnchored], [BlockchainNetwork]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_KoreId] ON [settlement_authority].[settlement_authority_audit_hashes] ([KoreId]);
GO


CREATE INDEX [IX_settlement_authority_audit_hashes_KoreId_EntityType] ON [settlement_authority].[settlement_authority_audit_hashes] ([KoreId], [EntityType]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_bank_acks_AckId] ON [settlement_authority].[settlement_authority_bank_acks] ([AckId]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_AckReceivedAt] ON [settlement_authority].[settlement_authority_bank_acks] ([AckReceivedAt]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_AckStatus] ON [settlement_authority].[settlement_authority_bank_acks] ([AckStatus]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_AckType] ON [settlement_authority].[settlement_authority_bank_acks] ([AckType]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_BankName] ON [settlement_authority].[settlement_authority_bank_acks] ([BankName]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_BankName_AckStatus] ON [settlement_authority].[settlement_authority_bank_acks] ([BankName], [AckStatus]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_CreatedAt] ON [settlement_authority].[settlement_authority_bank_acks] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_EventId] ON [settlement_authority].[settlement_authority_bank_acks] ([EventId]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_EventId_AckType] ON [settlement_authority].[settlement_authority_bank_acks] ([EventId], [AckType]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_IsPositiveAck] ON [settlement_authority].[settlement_authority_bank_acks] ([IsPositiveAck]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_IsPositiveAck_IsSettlementFinal] ON [settlement_authority].[settlement_authority_bank_acks] ([IsPositiveAck], [IsSettlementFinal]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_IsSettlementFinal] ON [settlement_authority].[settlement_authority_bank_acks] ([IsSettlementFinal]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_KoreId] ON [settlement_authority].[settlement_authority_bank_acks] ([KoreId]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_MessageType] ON [settlement_authority].[settlement_authority_bank_acks] ([MessageType]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_Rail] ON [settlement_authority].[settlement_authority_bank_acks] ([Rail]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_TriggersDeterministicPosting] ON [settlement_authority].[settlement_authority_bank_acks] ([TriggersDeterministicPosting]);
GO


CREATE INDEX [IX_settlement_authority_bank_acks_UETR] ON [settlement_authority].[settlement_authority_bank_acks] ([UETR]);
GO


CREATE INDEX [IX_settlement_authority_events_BankAckReceived] ON [settlement_authority].[settlement_authority_events] ([BankAckReceived]);
GO


CREATE INDEX [IX_settlement_authority_events_BankAckReceived_InternallyPosted] ON [settlement_authority].[settlement_authority_events] ([BankAckReceived], [InternallyPosted]);
GO


CREATE INDEX [IX_settlement_authority_events_CreatedAt] ON [settlement_authority].[settlement_authority_events] ([CreatedAt]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_events_EventId] ON [settlement_authority].[settlement_authority_events] ([EventId]);
GO


CREATE INDEX [IX_settlement_authority_events_EventType] ON [settlement_authority].[settlement_authority_events] ([EventType]);
GO


CREATE INDEX [IX_settlement_authority_events_IMAD] ON [settlement_authority].[settlement_authority_events] ([IMAD]);
GO


CREATE INDEX [IX_settlement_authority_events_InternallyPosted] ON [settlement_authority].[settlement_authority_events] ([InternallyPosted]);
GO


CREATE INDEX [IX_settlement_authority_events_KoreId] ON [settlement_authority].[settlement_authority_events] ([KoreId]);
GO


CREATE INDEX [IX_settlement_authority_events_KoreId_EventType] ON [settlement_authority].[settlement_authority_events] ([KoreId], [EventType]);
GO


CREATE INDEX [IX_settlement_authority_events_MessageType] ON [settlement_authority].[settlement_authority_events] ([MessageType]);
GO


CREATE INDEX [IX_settlement_authority_events_OMAD] ON [settlement_authority].[settlement_authority_events] ([OMAD]);
GO


CREATE INDEX [IX_settlement_authority_events_PostingStatus] ON [settlement_authority].[settlement_authority_events] ([PostingStatus]);
GO


CREATE INDEX [IX_settlement_authority_events_Rail] ON [settlement_authority].[settlement_authority_events] ([Rail]);
GO


CREATE INDEX [IX_settlement_authority_events_Rail_MessageType] ON [settlement_authority].[settlement_authority_events] ([Rail], [MessageType]);
GO


CREATE INDEX [IX_settlement_authority_events_SlaStatus] ON [settlement_authority].[settlement_authority_events] ([SlaStatus]);
GO


CREATE INDEX [IX_settlement_authority_events_SourceBank] ON [settlement_authority].[settlement_authority_events] ([SourceBank]);
GO


CREATE INDEX [IX_settlement_authority_events_SourceBank_Status] ON [settlement_authority].[settlement_authority_events] ([SourceBank], [Status]);
GO


CREATE INDEX [IX_settlement_authority_events_Status] ON [settlement_authority].[settlement_authority_events] ([Status]);
GO


CREATE INDEX [IX_settlement_authority_events_TargetBank] ON [settlement_authority].[settlement_authority_events] ([TargetBank]);
GO


CREATE INDEX [IX_settlement_authority_events_TRN] ON [settlement_authority].[settlement_authority_events] ([TRN]);
GO


CREATE INDEX [IX_settlement_authority_events_UETR] ON [settlement_authority].[settlement_authority_events] ([UETR]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_BankName] ON [settlement_authority].[settlement_authority_evidence_packs] ([BankName]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_BankName_PackType] ON [settlement_authority].[settlement_authority_evidence_packs] ([BankName], [PackType]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_CreatedAt] ON [settlement_authority].[settlement_authority_evidence_packs] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_EventId] ON [settlement_authority].[settlement_authority_evidence_packs] ([EventId]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_GeneratedAt] ON [settlement_authority].[settlement_authority_evidence_packs] ([GeneratedAt]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_IsSubmitted] ON [settlement_authority].[settlement_authority_evidence_packs] ([IsSubmitted]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_Jurisdiction] ON [settlement_authority].[settlement_authority_evidence_packs] ([Jurisdiction]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_Jurisdiction_IsSubmitted] ON [settlement_authority].[settlement_authority_evidence_packs] ([Jurisdiction], [IsSubmitted]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_KoreId] ON [settlement_authority].[settlement_authority_evidence_packs] ([KoreId]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_evidence_packs_PackId] ON [settlement_authority].[settlement_authority_evidence_packs] ([PackId]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_PackStatus] ON [settlement_authority].[settlement_authority_evidence_packs] ([PackStatus]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_PackType] ON [settlement_authority].[settlement_authority_evidence_packs] ([PackType]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_SubmittedAt] ON [settlement_authority].[settlement_authority_evidence_packs] ([SubmittedAt]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_TargetRegulator] ON [settlement_authority].[settlement_authority_evidence_packs] ([TargetRegulator]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_TargetRegulator_PackStatus] ON [settlement_authority].[settlement_authority_evidence_packs] ([TargetRegulator], [PackStatus]);
GO


CREATE INDEX [IX_settlement_authority_evidence_packs_UETR] ON [settlement_authority].[settlement_authority_evidence_packs] ([UETR]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_BankCode] ON [settlement_authority].[settlement_authority_force_release_notices] ([BankCode]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_BankCode_NoticeStatus] ON [settlement_authority].[settlement_authority_force_release_notices] ([BankCode], [NoticeStatus]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_BankName] ON [settlement_authority].[settlement_authority_force_release_notices] ([BankName]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_CreatedAt] ON [settlement_authority].[settlement_authority_force_release_notices] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_Deadline] ON [settlement_authority].[settlement_authority_force_release_notices] ([Deadline]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_Deadline_NoticeStatus] ON [settlement_authority].[settlement_authority_force_release_notices] ([Deadline], [NoticeStatus]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_EscalationId] ON [settlement_authority].[settlement_authority_force_release_notices] ([EscalationId]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_EventId] ON [settlement_authority].[settlement_authority_force_release_notices] ([EventId]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_GeneratedAt] ON [settlement_authority].[settlement_authority_force_release_notices] ([GeneratedAt]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_KoreId] ON [settlement_authority].[settlement_authority_force_release_notices] ([KoreId]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_force_release_notices_NoticeId] ON [settlement_authority].[settlement_authority_force_release_notices] ([NoticeId]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_NoticeStatus] ON [settlement_authority].[settlement_authority_force_release_notices] ([NoticeStatus]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_NoticeType] ON [settlement_authority].[settlement_authority_force_release_notices] ([NoticeType]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_NoticeType_NoticeStatus] ON [settlement_authority].[settlement_authority_force_release_notices] ([NoticeType], [NoticeStatus]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_SentAt] ON [settlement_authority].[settlement_authority_force_release_notices] ([SentAt]);
GO


CREATE INDEX [IX_settlement_authority_force_release_notices_UETR] ON [settlement_authority].[settlement_authority_force_release_notices] ([UETR]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_BankName] ON [settlement_authority].[settlement_authority_ledger_exposures] ([BankName]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_BankName_TrapState] ON [settlement_authority].[settlement_authority_ledger_exposures] ([BankName], [TrapState]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_CreatedAt] ON [settlement_authority].[settlement_authority_ledger_exposures] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_EventId] ON [settlement_authority].[settlement_authority_ledger_exposures] ([EventId]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_ledger_exposures_ExposureId] ON [settlement_authority].[settlement_authority_ledger_exposures] ([ExposureId]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_HoldClassification] ON [settlement_authority].[settlement_authority_ledger_exposures] ([HoldClassification]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_InferredLedgerName] ON [settlement_authority].[settlement_authority_ledger_exposures] ([InferredLedgerName]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_IsExposureActive] ON [settlement_authority].[settlement_authority_ledger_exposures] ([IsExposureActive]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_IsExposureActive_TrapState] ON [settlement_authority].[settlement_authority_ledger_exposures] ([IsExposureActive], [TrapState]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_KoreId] ON [settlement_authority].[settlement_authority_ledger_exposures] ([KoreId]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_KoreId_IsExposureActive] ON [settlement_authority].[settlement_authority_ledger_exposures] ([KoreId], [IsExposureActive]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_SlaBreachTimestamp] ON [settlement_authority].[settlement_authority_ledger_exposures] ([SlaBreachTimestamp]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_TrapState] ON [settlement_authority].[settlement_authority_ledger_exposures] ([TrapState]);
GO


CREATE INDEX [IX_settlement_authority_ledger_exposures_UETR] ON [settlement_authority].[settlement_authority_ledger_exposures] ([UETR]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_AssertedAt] ON [settlement_authority].[settlement_authority_posting_assertions] ([AssertedAt]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_posting_assertions_AssertionId] ON [settlement_authority].[settlement_authority_posting_assertions] ([AssertionId]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_AssertionStatus] ON [settlement_authority].[settlement_authority_posting_assertions] ([AssertionStatus]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_AssertionType] ON [settlement_authority].[settlement_authority_posting_assertions] ([AssertionType]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_BankAckId] ON [settlement_authority].[settlement_authority_posting_assertions] ([BankAckId]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_BeneficiaryLedger] ON [settlement_authority].[settlement_authority_posting_assertions] ([BeneficiaryLedger]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_CreatedAt] ON [settlement_authority].[settlement_authority_posting_assertions] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_EventId] ON [settlement_authority].[settlement_authority_posting_assertions] ([EventId]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_IsWithdrawalReady] ON [settlement_authority].[settlement_authority_posting_assertions] ([IsWithdrawalReady]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_IsWithdrawalReady_AssertionStatus] ON [settlement_authority].[settlement_authority_posting_assertions] ([IsWithdrawalReady], [AssertionStatus]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_KoreId] ON [settlement_authority].[settlement_authority_posting_assertions] ([KoreId]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_KoreId_AssertionStatus] ON [settlement_authority].[settlement_authority_posting_assertions] ([KoreId], [AssertionStatus]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_SlaBreached] ON [settlement_authority].[settlement_authority_posting_assertions] ([SlaBreached]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_SlaBreached_AssertionStatus] ON [settlement_authority].[settlement_authority_posting_assertions] ([SlaBreached], [AssertionStatus]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_TreasuryLedger] ON [settlement_authority].[settlement_authority_posting_assertions] ([TreasuryLedger]);
GO


CREATE INDEX [IX_settlement_authority_posting_assertions_UETR] ON [settlement_authority].[settlement_authority_posting_assertions] ([UETR]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_BankName] ON [settlement_authority].[settlement_authority_regulator_cases] ([BankName]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_BankName_CaseStatus] ON [settlement_authority].[settlement_authority_regulator_cases] ([BankName], [CaseStatus]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_regulator_cases_CaseId] ON [settlement_authority].[settlement_authority_regulator_cases] ([CaseId]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_CaseStatus] ON [settlement_authority].[settlement_authority_regulator_cases] ([CaseStatus]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_CreatedAt] ON [settlement_authority].[settlement_authority_regulator_cases] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_EventId] ON [settlement_authority].[settlement_authority_regulator_cases] ([EventId]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_EvidencePackId] ON [settlement_authority].[settlement_authority_regulator_cases] ([EvidencePackId]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_Jurisdiction] ON [settlement_authority].[settlement_authority_regulator_cases] ([Jurisdiction]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_Jurisdiction_SubmissionMode] ON [settlement_authority].[settlement_authority_regulator_cases] ([Jurisdiction], [SubmissionMode]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_KoreId] ON [settlement_authority].[settlement_authority_regulator_cases] ([KoreId]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_Regulator] ON [settlement_authority].[settlement_authority_regulator_cases] ([Regulator]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_Regulator_CaseStatus] ON [settlement_authority].[settlement_authority_regulator_cases] ([Regulator], [CaseStatus]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_RegulatorCaseNumber] ON [settlement_authority].[settlement_authority_regulator_cases] ([RegulatorCaseNumber]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_ResolutionStatus] ON [settlement_authority].[settlement_authority_regulator_cases] ([ResolutionStatus]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_SubmissionMode] ON [settlement_authority].[settlement_authority_regulator_cases] ([SubmissionMode]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_SubmittedAt] ON [settlement_authority].[settlement_authority_regulator_cases] ([SubmittedAt]);
GO


CREATE INDEX [IX_settlement_authority_regulator_cases_UETR] ON [settlement_authority].[settlement_authority_regulator_cases] ([UETR]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_BankName] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([BankName]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_BankName_EscalationStatus] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([BankName], [EscalationStatus]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_CreatedAt] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_CurrentTier] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([CurrentTier]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_CurrentTier_EscalationStatus] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([CurrentTier], [EscalationStatus]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_sentinel_escalations_EscalationId] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([EscalationId]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_EscalationStartedAt] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([EscalationStartedAt]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_EscalationStatus] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([EscalationStatus]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_EventId] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([EventId]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_HumanGateAcknowledged] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([HumanGateAcknowledged]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_HumanGateRequired] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([HumanGateRequired]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_HumanGateRequired_HumanGateAcknowledged] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([HumanGateRequired], [HumanGateAcknowledged]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_KoreId] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([KoreId]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_TierName] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([TierName]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_TierSlaBreached] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([TierSlaBreached]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_TriggerType] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([TriggerType]);
GO


CREATE INDEX [IX_settlement_authority_sentinel_escalations_UETR] ON [settlement_authority].[settlement_authority_sentinel_escalations] ([UETR]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_AssertionId] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([AssertionId]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_BankCode] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([BankCode]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_BankCode_StepStatus] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([BankCode], [StepStatus]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_BankName] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([BankName]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_CreatedAt] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_EvidencePackId] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([EvidencePackId]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_ExecutedAt] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([ExecutedAt]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_IsAdapted] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([IsAdapted]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_IsBlocked] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([IsBlocked]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_PlanId] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([PlanId]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_PlanId_StepOrder] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([PlanId], [StepOrder]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_PlanId_StepStatus] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([PlanId], [StepStatus]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_ScheduledAt] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([ScheduledAt]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_withdrawal_plan_steps_StepId] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([StepId]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_StepOrder] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([StepOrder]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plan_steps_StepStatus] ON [settlement_authority].[settlement_authority_withdrawal_plan_steps] ([StepStatus]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_CreatedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([CreatedAt]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_ExecutionCompletedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([ExecutionCompletedAt]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_ExecutionStartedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([ExecutionStartedAt]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_KoreId] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([KoreId]);
GO


CREATE UNIQUE INDEX [IX_settlement_authority_withdrawal_plans_PlanId] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlanId]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_PlanName] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlanName]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_PlannedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlannedAt]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_PlanStatus] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlanStatus]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_PlanStatus_PlannedAt] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([PlanStatus], [PlannedAt]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_Strategy] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([Strategy]);
GO


CREATE INDEX [IX_settlement_authority_withdrawal_plans_Strategy_PlanStatus] ON [settlement_authority].[settlement_authority_withdrawal_plans] ([Strategy], [PlanStatus]);
GO


CREATE INDEX [IX_settlement_configurations_RailId] ON [fabric].[settlement_configurations] ([RailId]);
GO


CREATE INDEX [IX_settlement_configurations_TenantId] ON [fabric].[settlement_configurations] ([TenantId]);
GO


CREATE INDEX [IX_settlement_confirmation_clearing_ref] ON [settlement].[settlement_confirmation] ([clearing_ref]);
GO


CREATE INDEX [IX_settlement_confirmation_confirmed_at] ON [settlement].[settlement_confirmation] ([confirmed_at]);
GO


CREATE INDEX [IX_settlement_confirmation_payment_id] ON [settlement].[settlement_confirmation] ([payment_id]);
GO


CREATE INDEX [IX_settlement_confirmation_payment_id_status] ON [settlement].[settlement_confirmation] ([payment_id], [status]);
GO


CREATE INDEX [IX_settlement_confirmation_status] ON [settlement].[settlement_confirmation] ([status]);
GO


CREATE INDEX [IX_shadow_ledger_mapping_bank_swift_shadow_ledger_type] ON [treasury].[shadow_ledger_mapping] ([bank_swift], [shadow_ledger_type]);
GO


CREATE INDEX [IX_shadow_ledger_mapping_detected_at] ON [treasury].[shadow_ledger_mapping] ([detected_at]);
GO


CREATE INDEX [IX_shadow_ledger_mapping_impairment_type] ON [treasury].[shadow_ledger_mapping] ([impairment_type]);
GO


CREATE INDEX [IX_shadow_ledger_mapping_ledger_truth_event_id] ON [treasury].[shadow_ledger_mapping] ([ledger_truth_event_id]);
GO


CREATE INDEX [IX_shadow_ledger_mapping_resolution_status] ON [treasury].[shadow_ledger_mapping] ([resolution_status]);
GO


CREATE INDEX [IX_sre_metrics_snapshots_TenantId_ServiceName_RecordedAt] ON [fabric].[sre_metrics_snapshots] ([TenantId], [ServiceName], [RecordedAt]);
GO


CREATE INDEX [IX_sre_slo_definitions_ServiceName] ON [fabric].[sre_slo_definitions] ([ServiceName]);
GO


CREATE INDEX [IX_sre_slo_definitions_Status] ON [fabric].[sre_slo_definitions] ([Status]);
GO


CREATE INDEX [IX_sre_slo_definitions_TenantId] ON [fabric].[sre_slo_definitions] ([TenantId]);
GO


CREATE INDEX [IX_teams_approval_case_status] ON [teams].[teams_approval] ([case_id], [status]);
GO


CREATE INDEX [IX_teams_approval_expires] ON [teams].[teams_approval] ([expires_at]);
GO


CREATE INDEX [IX_teams_approval_status_created] ON [teams].[teams_approval] ([status], [created_at]);
GO


CREATE INDEX [IX_teams_approval_decision_actor] ON [teams].[teams_approval_decision] ([actor_aad_id]);
GO


CREATE INDEX [IX_teams_approval_decision_approval] ON [teams].[teams_approval_decision] ([approval_id]);
GO


CREATE INDEX [IX_teams_approval_decision_group_decision] ON [teams].[teams_approval_decision] ([actor_group], [decision]);
GO


CREATE INDEX [IX_teams_audit_log_action_timestamp] ON [teams].[teams_audit_log] ([action], [timestamp]);
GO


CREATE INDEX [IX_teams_audit_log_actor_timestamp] ON [teams].[teams_audit_log] ([actor_aad_id], [timestamp]);
GO


CREATE INDEX [IX_teams_audit_log_case_timestamp] ON [teams].[teams_audit_log] ([case_id], [timestamp]);
GO


CREATE INDEX [IX_teams_audit_log_correlation] ON [teams].[teams_audit_log] ([correlation_id]);
GO


CREATE INDEX [IX_teams_audit_log_success_timestamp] ON [teams].[teams_audit_log] ([success], [timestamp]);
GO


CREATE INDEX [IX_teams_case_bank_state] ON [teams].[teams_case] ([bank], [state]);
GO


CREATE INDEX [IX_teams_case_channel_message] ON [teams].[teams_case] ([teams_channel_id], [teams_message_id]);
GO


CREATE INDEX [IX_teams_case_kore_id] ON [teams].[teams_case] ([kore_id]);
GO


CREATE INDEX [IX_teams_case_state_created] ON [teams].[teams_case] ([state], [created_at]);
GO


CREATE INDEX [IX_teams_case_trn] ON [teams].[teams_case] ([trn]);
GO


CREATE INDEX [IX_teams_case_uetr] ON [teams].[teams_case] ([uetr]);
GO


CREATE INDEX [IX_teams_escalation_pack_bank_created] ON [teams].[teams_escalation_pack] ([bank], [created_at]);
GO


CREATE INDEX [IX_teams_escalation_pack_case_created] ON [teams].[teams_escalation_pack] ([case_id], [created_at]);
GO


CREATE INDEX [IX_teams_escalation_pack_hash] ON [teams].[teams_escalation_pack] ([hash_sha256]);
GO


CREATE INDEX [IX_tenant_credentials_AdminEmail] ON [fabric].[tenant_credentials] ([AdminEmail]);
GO


CREATE INDEX [IX_tenant_credentials_Status] ON [fabric].[tenant_credentials] ([Status]);
GO


CREATE INDEX [IX_tenant_credentials_TenantId] ON [fabric].[tenant_credentials] ([TenantId]);
GO


CREATE UNIQUE INDEX [IX_tenant_provisions_ApplicationId] ON [fabric].[tenant_provisions] ([ApplicationId]);
GO


CREATE UNIQUE INDEX [IX_tenant_provisions_BankSlug] ON [fabric].[tenant_provisions] ([BankSlug]);
GO


CREATE INDEX [IX_tenant_provisions_Status] ON [fabric].[tenant_provisions] ([Status]);
GO


CREATE INDEX [IX_transaction_case_ack_status] ON [dashboard].[transaction_case] ([ack_status]);
GO


CREATE INDEX [IX_transaction_case_bank] ON [dashboard].[transaction_case] ([bank]);
GO


CREATE INDEX [IX_transaction_case_bank_tier] ON [dashboard].[transaction_case] ([bank], [tier]);
GO


CREATE INDEX [IX_transaction_case_channel] ON [dashboard].[transaction_case] ([channel]);
GO


CREATE INDEX [IX_transaction_case_correlation_id] ON [dashboard].[transaction_case] ([correlation_id]);
GO


CREATE INDEX [IX_transaction_case_created_at] ON [dashboard].[transaction_case] ([created_at]);
GO


CREATE INDEX [IX_transaction_case_currency] ON [dashboard].[transaction_case] ([currency]);
GO


CREATE UNIQUE INDEX [IX_transaction_case_kore_id] ON [dashboard].[transaction_case] ([kore_id]);
GO


CREATE INDEX [IX_transaction_case_last_contact_at] ON [dashboard].[transaction_case] ([last_contact_at]);
GO


CREATE INDEX [IX_transaction_case_last_response_classification] ON [dashboard].[transaction_case] ([last_response_classification]);
GO


CREATE INDEX [IX_transaction_case_materiality] ON [dashboard].[transaction_case] ([materiality]);
GO


CREATE INDEX [IX_transaction_case_materiality_ack_status] ON [dashboard].[transaction_case] ([materiality], [ack_status]);
GO


CREATE INDEX [IX_transaction_case_owner] ON [dashboard].[transaction_case] ([owner]);
GO


CREATE INDEX [IX_transaction_case_posted_at] ON [dashboard].[transaction_case] ([posted_at]);
GO


CREATE INDEX [IX_transaction_case_sla_deadline_at] ON [dashboard].[transaction_case] ([sla_deadline_at]);
GO


CREATE INDEX [IX_transaction_case_sla_deadline_at_tier] ON [dashboard].[transaction_case] ([sla_deadline_at], [tier]);
GO


CREATE INDEX [IX_transaction_case_tier] ON [dashboard].[transaction_case] ([tier]);
GO


CREATE INDEX [IX_transaction_case_tier_ack_status] ON [dashboard].[transaction_case] ([tier], [ack_status]);
GO


CREATE INDEX [IX_transaction_case_tier_entered_at] ON [dashboard].[transaction_case] ([tier_entered_at]);
GO


CREATE INDEX [IX_transaction_case_tier_materiality] ON [dashboard].[transaction_case] ([tier], [materiality]);
GO


CREATE INDEX [IX_transaction_case_uetr] ON [dashboard].[transaction_case] ([uetr]);
GO


CREATE INDEX [IX_transaction_case_value_date] ON [dashboard].[transaction_case] ([value_date]);
GO


CREATE INDEX [IX_treasury_crypto_approval_records_ApproverKoreId] ON [treasury_crypto].[treasury_crypto_approval_records] ([ApproverKoreId]);
GO


CREATE INDEX [IX_treasury_crypto_approval_records_TreasuryCryptoPaymentIntentId] ON [treasury_crypto].[treasury_crypto_approval_records] ([TreasuryCryptoPaymentIntentId]);
GO


CREATE UNIQUE INDEX [IX_treasury_crypto_approval_records_TreasuryCryptoPaymentIntentId_ApproverKoreId] ON [treasury_crypto].[treasury_crypto_approval_records] ([TreasuryCryptoPaymentIntentId], [ApproverKoreId]);
GO


CREATE INDEX [IX_treasury_crypto_audit_trail_CorrelationId] ON [treasury_crypto].[treasury_crypto_audit_trail] ([CorrelationId]);
GO


CREATE INDEX [IX_treasury_crypto_audit_trail_CreatedAt] ON [treasury_crypto].[treasury_crypto_audit_trail] ([CreatedAt]);
GO


CREATE INDEX [IX_treasury_crypto_audit_trail_EntityType] ON [treasury_crypto].[treasury_crypto_audit_trail] ([EntityType]);
GO


CREATE INDEX [IX_treasury_crypto_audit_trail_EventType] ON [treasury_crypto].[treasury_crypto_audit_trail] ([EventType]);
GO


CREATE INDEX [IX_treasury_crypto_fedwire_details_FedwireId] ON [treasury_crypto].[treasury_crypto_fedwire_details] ([FedwireId]);
GO


CREATE INDEX [IX_treasury_crypto_fedwire_details_IMAD] ON [treasury_crypto].[treasury_crypto_fedwire_details] ([IMAD]);
GO


CREATE INDEX [IX_treasury_crypto_fedwire_details_Status] ON [treasury_crypto].[treasury_crypto_fedwire_details] ([Status]);
GO


CREATE UNIQUE INDEX [IX_treasury_crypto_fedwire_details_TreasuryCryptoPaymentIntentId] ON [treasury_crypto].[treasury_crypto_fedwire_details] ([TreasuryCryptoPaymentIntentId]);
GO


CREATE INDEX [IX_treasury_crypto_liquidity_credits_CreditId] ON [treasury_crypto].[treasury_crypto_liquidity_credits] ([CreditId]);
GO


CREATE INDEX [IX_treasury_crypto_liquidity_credits_Status] ON [treasury_crypto].[treasury_crypto_liquidity_credits] ([Status]);
GO


CREATE UNIQUE INDEX [IX_treasury_crypto_liquidity_credits_TreasuryCryptoPaymentIntentId] ON [treasury_crypto].[treasury_crypto_liquidity_credits] ([TreasuryCryptoPaymentIntentId]);
GO


CREATE INDEX [IX_treasury_crypto_market_orders_ExternalOrderId] ON [treasury_crypto].[treasury_crypto_market_orders] ([ExternalOrderId]);
GO


CREATE INDEX [IX_treasury_crypto_market_orders_OrderId] ON [treasury_crypto].[treasury_crypto_market_orders] ([OrderId]);
GO


CREATE INDEX [IX_treasury_crypto_market_orders_Status] ON [treasury_crypto].[treasury_crypto_market_orders] ([Status]);
GO


CREATE UNIQUE INDEX [IX_treasury_crypto_market_orders_TreasuryCryptoLiquidityCreditId] ON [treasury_crypto].[treasury_crypto_market_orders] ([TreasuryCryptoLiquidityCreditId]);
GO


CREATE UNIQUE INDEX [IX_treasury_crypto_payment_intents_CorrelationId] ON [treasury_crypto].[treasury_crypto_payment_intents] ([CorrelationId]);
GO


CREATE INDEX [IX_treasury_crypto_payment_intents_CreatedAt] ON [treasury_crypto].[treasury_crypto_payment_intents] ([CreatedAt]);
GO


CREATE UNIQUE INDEX [IX_treasury_crypto_payment_intents_IdempotencyKey] ON [treasury_crypto].[treasury_crypto_payment_intents] ([IdempotencyKey]);
GO


CREATE INDEX [IX_treasury_crypto_payment_intents_KoreId] ON [treasury_crypto].[treasury_crypto_payment_intents] ([KoreId]);
GO


CREATE INDEX [IX_treasury_crypto_payment_intents_Status] ON [treasury_crypto].[treasury_crypto_payment_intents] ([Status]);
GO


CREATE INDEX [IX_treasury_crypto_state_transitions_TransitionedAt] ON [treasury_crypto].[treasury_crypto_state_transitions] ([TransitionedAt]);
GO


CREATE INDEX [IX_treasury_crypto_state_transitions_TreasuryCryptoPaymentIntentId] ON [treasury_crypto].[treasury_crypto_state_transitions] ([TreasuryCryptoPaymentIntentId]);
GO


CREATE INDEX [IX_treasury_crypto_withdrawals_ExternalWithdrawalId] ON [treasury_crypto].[treasury_crypto_withdrawals] ([ExternalWithdrawalId]);
GO


CREATE INDEX [IX_treasury_crypto_withdrawals_Status] ON [treasury_crypto].[treasury_crypto_withdrawals] ([Status]);
GO


CREATE UNIQUE INDEX [IX_treasury_crypto_withdrawals_TreasuryCryptoMarketOrderId] ON [treasury_crypto].[treasury_crypto_withdrawals] ([TreasuryCryptoMarketOrderId]);
GO


CREATE INDEX [IX_treasury_crypto_withdrawals_TxId] ON [treasury_crypto].[treasury_crypto_withdrawals] ([TxId]);
GO


CREATE INDEX [IX_treasury_crypto_withdrawals_WithdrawalId] ON [treasury_crypto].[treasury_crypto_withdrawals] ([WithdrawalId]);
GO


CREATE INDEX [IX_treasury_ops_contacts_contact_type] ON [fabric].[treasury_ops_contacts] ([contact_type]);
GO


CREATE INDEX [IX_treasury_ops_contacts_country] ON [fabric].[treasury_ops_contacts] ([country]);
GO


CREATE INDEX [IX_treasury_ops_contacts_country_institution_name] ON [fabric].[treasury_ops_contacts] ([country], [institution_name]);
GO


CREATE INDEX [IX_treasury_ops_contacts_country_status] ON [fabric].[treasury_ops_contacts] ([country], [status]);
GO


CREATE INDEX [IX_treasury_ops_contacts_institution_name] ON [fabric].[treasury_ops_contacts] ([institution_name]);
GO


CREATE INDEX [IX_treasury_ops_contacts_ops_risk_flag] ON [fabric].[treasury_ops_contacts] ([ops_risk_flag]);
GO


CREATE INDEX [IX_treasury_ops_contacts_status] ON [fabric].[treasury_ops_contacts] ([status]);
GO


CREATE INDEX [IX_treasury_ops_contacts_swift_code] ON [fabric].[treasury_ops_contacts] ([swift_code]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_contact_id] ON [fabric].[treasury_ops_outreach_logs] ([contact_id]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_contact_id_created_at] ON [fabric].[treasury_ops_outreach_logs] ([contact_id], [created_at]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_country] ON [fabric].[treasury_ops_outreach_logs] ([country]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_country_status] ON [fabric].[treasury_ops_outreach_logs] ([country], [status]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_institution_name] ON [fabric].[treasury_ops_outreach_logs] ([institution_name]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_priority_level] ON [fabric].[treasury_ops_outreach_logs] ([priority_level]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_request_type] ON [fabric].[treasury_ops_outreach_logs] ([request_type]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_request_type_status] ON [fabric].[treasury_ops_outreach_logs] ([request_type], [status]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_response_deadline] ON [fabric].[treasury_ops_outreach_logs] ([response_deadline]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_sla_breached] ON [fabric].[treasury_ops_outreach_logs] ([sla_breached]);
GO


CREATE INDEX [IX_treasury_ops_outreach_logs_status] ON [fabric].[treasury_ops_outreach_logs] ([status]);
GO


CREATE INDEX [IX_treasury_override_posting_asserted_at] ON [treasury].[treasury_override_posting] ([asserted_at]);
GO


CREATE INDEX [IX_treasury_override_posting_assertion_status] ON [treasury].[treasury_override_posting] ([assertion_status]);
GO


CREATE INDEX [IX_treasury_override_posting_bank_swift] ON [treasury].[treasury_override_posting] ([bank_swift]);
GO


CREATE INDEX [IX_treasury_override_posting_kore_id] ON [treasury].[treasury_override_posting] ([kore_id]);
GO


CREATE INDEX [IX_treasury_override_posting_ledger_truth_event_id] ON [treasury].[treasury_override_posting] ([ledger_truth_event_id]);
GO


CREATE INDEX [IX_treasury_override_posting_vault_id] ON [treasury].[treasury_override_posting] ([vault_id]);
GO


CREATE INDEX [IX_TreasuryApprovalRecords_TreasuryPaymentIntentId] ON [fabric].[TreasuryApprovalRecords] ([TreasuryPaymentIntentId]);
GO


CREATE INDEX [IX_TreasuryCryptoPurchaseWithdrawals_MarketOrderId] ON [fabric].[TreasuryCryptoPurchaseWithdrawals] ([MarketOrderId]);
GO


CREATE INDEX [IX_TreasuryFedwireDetails_TreasuryPaymentIntentId] ON [fabric].[TreasuryFedwireDetails] ([TreasuryPaymentIntentId]);
GO


CREATE INDEX [IX_TreasuryLiquidityCredits_TreasuryPaymentIntentId] ON [fabric].[TreasuryLiquidityCredits] ([TreasuryPaymentIntentId]);
GO


CREATE INDEX [IX_TreasuryMarketOrders_LiquidityCreditId] ON [fabric].[TreasuryMarketOrders] ([LiquidityCreditId]);
GO


CREATE UNIQUE INDEX [IX_TreasuryReservations_IdempotencyKey] ON [fabric].[TreasuryReservations] ([IdempotencyKey]);
GO


CREATE INDEX [IX_TreasuryReservations_VaultId_CreatedAt] ON [fabric].[TreasuryReservations] ([VaultId], [CreatedAt]);
GO


CREATE INDEX [IX_TreasuryReservations_VaultId_Status_ExpiresAt] ON [fabric].[TreasuryReservations] ([VaultId], [Status], [ExpiresAt]);
GO


CREATE INDEX [IX_txn_state_BankCode] ON [ops].[txn_state] ([BankCode]);
GO


CREATE INDEX [IX_txn_state_BankCode_CurrentState] ON [ops].[txn_state] ([BankCode], [CurrentState]);
GO


CREATE INDEX [IX_txn_state_BeneficiaryId] ON [ops].[txn_state] ([BeneficiaryId]);
GO


CREATE INDEX [IX_txn_state_CaseId] ON [ops].[txn_state] ([CaseId]);
GO


CREATE INDEX [IX_txn_state_CorrelationId] ON [ops].[txn_state] ([CorrelationId]);
GO


CREATE INDEX [IX_txn_state_CreatedAt] ON [ops].[txn_state] ([CreatedAt]);
GO


CREATE INDEX [IX_txn_state_CurrentState] ON [ops].[txn_state] ([CurrentState]);
GO


CREATE INDEX [IX_txn_state_CurrentState_SlaBreached] ON [ops].[txn_state] ([CurrentState], [SlaBreached]);
GO


CREATE INDEX [IX_txn_state_FreezeId] ON [ops].[txn_state] ([FreezeId]);
GO


CREATE UNIQUE INDEX [IX_txn_state_KoreId] ON [ops].[txn_state] ([KoreId]);
GO


CREATE INDEX [IX_txn_state_ProviderId] ON [ops].[txn_state] ([ProviderId]);
GO


CREATE INDEX [IX_txn_state_ProviderId_CurrentState] ON [ops].[txn_state] ([ProviderId], [CurrentState]);
GO


CREATE INDEX [IX_txn_state_SlaBreached] ON [ops].[txn_state] ([SlaBreached]);
GO


CREATE INDEX [IX_txn_state_SourceVaultId] ON [ops].[txn_state] ([SourceVaultId]);
GO


CREATE INDEX [IX_txn_state_TransactionId] ON [ops].[txn_state] ([TransactionId]);
GO


CREATE INDEX [IX_txn_state_Uetr] ON [ops].[txn_state] ([Uetr]);
GO


CREATE INDEX [IX_txn_state_history_CorrelationId] ON [ops].[txn_state_history] ([CorrelationId]);
GO


CREATE INDEX [IX_txn_state_history_FromState] ON [ops].[txn_state_history] ([FromState]);
GO


CREATE INDEX [IX_txn_state_history_IsValidTransition] ON [ops].[txn_state_history] ([IsValidTransition]);
GO


CREATE INDEX [IX_txn_state_history_KoreId] ON [ops].[txn_state_history] ([KoreId]);
GO


CREATE INDEX [IX_txn_state_history_KoreId_TransitionAt] ON [ops].[txn_state_history] ([KoreId], [TransitionAt]);
GO


CREATE INDEX [IX_txn_state_history_RuleId] ON [ops].[txn_state_history] ([RuleId]);
GO


CREATE INDEX [IX_txn_state_history_ToState] ON [ops].[txn_state_history] ([ToState]);
GO


CREATE INDEX [IX_txn_state_history_TransitionAt] ON [ops].[txn_state_history] ([TransitionAt]);
GO


CREATE INDEX [IX_txn_state_history_TriggerEventType] ON [ops].[txn_state_history] ([TriggerEventType]);
GO


CREATE INDEX [IX_txn_state_history_TxnStateId] ON [ops].[txn_state_history] ([TxnStateId]);
GO


CREATE INDEX [IX_txn_state_history_TxnStateId_TransitionAt] ON [ops].[txn_state_history] ([TxnStateId], [TransitionAt]);
GO


CREATE INDEX [IX_UccFilings_FilingNumber] ON [fabric].[UccFilings] ([FilingNumber]);
GO


CREATE INDEX [IX_UccFilings_Status] ON [fabric].[UccFilings] ([Status]);
GO


CREATE INDEX [IX_UccFilings_VaultId] ON [fabric].[UccFilings] ([VaultId]);
GO


CREATE INDEX [IX_UccFilings_VaultId_Status] ON [fabric].[UccFilings] ([VaultId], [Status]);
GO


CREATE INDEX [IX_UccFilings_VerificationStatus] ON [fabric].[UccFilings] ([VerificationStatus]);
GO


CREATE INDEX [IX_ULLComplianceBroadcasts_AMLStatus] ON [fabric].[ULLComplianceBroadcasts] ([AMLStatus]);
GO


CREATE UNIQUE INDEX [IX_ULLComplianceBroadcasts_BroadcastId] ON [fabric].[ULLComplianceBroadcasts] ([BroadcastId]);
GO


CREATE INDEX [IX_ULLComplianceBroadcasts_EntityId] ON [fabric].[ULLComplianceBroadcasts] ([EntityId]);
GO


CREATE INDEX [IX_ULLComplianceBroadcasts_EntityId_Timestamp] ON [fabric].[ULLComplianceBroadcasts] ([EntityId], [Timestamp]);
GO


CREATE INDEX [IX_ULLComplianceBroadcasts_KYCStatus] ON [fabric].[ULLComplianceBroadcasts] ([KYCStatus]);
GO


CREATE INDEX [IX_ULLComplianceBroadcasts_OFACScreeningStatus] ON [fabric].[ULLComplianceBroadcasts] ([OFACScreeningStatus]);
GO


CREATE INDEX [IX_ULLComplianceBroadcasts_Timestamp] ON [fabric].[ULLComplianceBroadcasts] ([Timestamp]);
GO


CREATE INDEX [IX_UserMigrationHistory_MigrationId] ON [fabric].[UserMigrationHistory] ([MigrationId]);
GO


CREATE INDEX [IX_UserMigrationHistory_SandboxUserId_ProductionUserId] ON [fabric].[UserMigrationHistory] ([SandboxUserId], [ProductionUserId]);
GO


CREATE INDEX [IX_vault_forced_credits_classification] ON [fabric].[vault_forced_credits] ([classification]);
GO


CREATE UNIQUE INDEX [IX_vault_forced_credits_correlation_id] ON [fabric].[vault_forced_credits] ([correlation_id]);
GO


CREATE INDEX [IX_vault_forced_credits_created_at] ON [fabric].[vault_forced_credits] ([created_at]);
GO


CREATE INDEX [IX_vault_forced_credits_created_at_status] ON [fabric].[vault_forced_credits] ([created_at], [status]);
GO


CREATE INDEX [IX_vault_forced_credits_currency] ON [fabric].[vault_forced_credits] ([currency]);
GO


CREATE INDEX [IX_vault_forced_credits_status] ON [fabric].[vault_forced_credits] ([status]);
GO


CREATE INDEX [IX_vault_forced_credits_target_bank_name] ON [fabric].[vault_forced_credits] ([target_bank_name]);
GO


CREATE INDEX [IX_vault_forced_credits_uetr] ON [fabric].[vault_forced_credits] ([uetr]);
GO


CREATE INDEX [IX_vault_forced_credits_vault_id] ON [fabric].[vault_forced_credits] ([vault_id]);
GO


CREATE INDEX [IX_vault_forced_credits_vault_id_status] ON [fabric].[vault_forced_credits] ([vault_id], [status]);
GO


CREATE INDEX [IX_vault_instrument_bindings_activated_at] ON [card_issuance].[vault_instrument_bindings] ([activated_at]);
GO


CREATE INDEX [IX_vault_instrument_bindings_binding_state] ON [card_issuance].[vault_instrument_bindings] ([binding_state]);
GO


CREATE INDEX [IX_vault_instrument_bindings_binding_state_spending_state] ON [card_issuance].[vault_instrument_bindings] ([binding_state], [spending_state]);
GO


CREATE INDEX [IX_vault_instrument_bindings_created_at] ON [card_issuance].[vault_instrument_bindings] ([created_at]);
GO


CREATE INDEX [IX_vault_instrument_bindings_instrument_type] ON [card_issuance].[vault_instrument_bindings] ([instrument_type]);
GO


CREATE INDEX [IX_vault_instrument_bindings_issued_card_id] ON [card_issuance].[vault_instrument_bindings] ([issued_card_id]);
GO


CREATE INDEX [IX_vault_instrument_bindings_issued_card_id_binding_state] ON [card_issuance].[vault_instrument_bindings] ([issued_card_id], [binding_state]);
GO


CREATE INDEX [IX_vault_instrument_bindings_kore_id] ON [card_issuance].[vault_instrument_bindings] ([kore_id]);
GO


CREATE INDEX [IX_vault_instrument_bindings_limits_profile_id] ON [card_issuance].[vault_instrument_bindings] ([limits_profile_id]);
GO


CREATE INDEX [IX_vault_instrument_bindings_spending_state] ON [card_issuance].[vault_instrument_bindings] ([spending_state]);
GO


CREATE INDEX [IX_vault_instrument_bindings_vault_id] ON [card_issuance].[vault_instrument_bindings] ([vault_id]);
GO


CREATE INDEX [IX_vault_instrument_bindings_vault_id_binding_state] ON [card_issuance].[vault_instrument_bindings] ([vault_id], [binding_state]);
GO


CREATE UNIQUE INDEX [IX_vault_instrument_bindings_vault_id_issued_card_id] ON [card_issuance].[vault_instrument_bindings] ([vault_id], [issued_card_id]);
GO


CREATE INDEX [IX_virtual_card_mirrors_created_at] ON [card_issuance].[virtual_card_mirrors] ([created_at]);
GO


CREATE INDEX [IX_virtual_card_mirrors_issued_card_id] ON [card_issuance].[virtual_card_mirrors] ([issued_card_id]);
GO


CREATE INDEX [IX_virtual_card_mirrors_issued_card_id_token_status] ON [card_issuance].[virtual_card_mirrors] ([issued_card_id], [token_status]);
GO


CREATE INDEX [IX_virtual_card_mirrors_mirror_group_id] ON [card_issuance].[virtual_card_mirrors] ([mirror_group_id]);
GO


CREATE INDEX [IX_virtual_card_mirrors_mirror_group_id_mirror_state] ON [card_issuance].[virtual_card_mirrors] ([mirror_group_id], [mirror_state]);
GO


CREATE INDEX [IX_virtual_card_mirrors_mirror_state] ON [card_issuance].[virtual_card_mirrors] ([mirror_state]);
GO


CREATE INDEX [IX_virtual_card_mirrors_token_status] ON [card_issuance].[virtual_card_mirrors] ([token_status]);
GO


CREATE INDEX [IX_virtual_card_mirrors_virtual_token_ref] ON [card_issuance].[virtual_card_mirrors] ([virtual_token_ref]);
GO


CREATE INDEX [IX_virtual_card_mirrors_wallet_provider] ON [card_issuance].[virtual_card_mirrors] ([wallet_provider]);
GO


CREATE INDEX [IX_virtual_card_mirrors_wallet_provider_wallet_provisioning_state] ON [card_issuance].[virtual_card_mirrors] ([wallet_provider], [wallet_provisioning_state]);
GO


CREATE INDEX [IX_virtual_card_mirrors_wallet_provisioning_state] ON [card_issuance].[virtual_card_mirrors] ([wallet_provisioning_state]);
GO


ALTER TABLE [card_issuance].[card_issuance_audit_events] ADD CONSTRAINT [FK_card_issuance_audit_events_issued_cards_issued_card_id] FOREIGN KEY ([issued_card_id]) REFERENCES [card_issuance].[issued_cards] ([id]) ON DELETE NO ACTION;
GO


ALTER TABLE [card_issuance].[card_stock_items] ADD CONSTRAINT [FK_card_stock_items_issued_cards_issued_card_id] FOREIGN KEY ([issued_card_id]) REFERENCES [card_issuance].[issued_cards] ([id]);
GO
