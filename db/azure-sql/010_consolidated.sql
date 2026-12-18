-- consolidated schema surface generated 2026-10-03T18:30:51.064486+00:00
-- one target schema per source domain; columns verbatim

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='arming') EXEC('CREATE SCHEMA [arming]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='auth') EXEC('CREATE SCHEMA [auth]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='brain_genesis_block') EXEC('CREATE SCHEMA [brain_genesis_block]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='brain_knowledge_graph') EXEC('CREATE SCHEMA [brain_knowledge_graph]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='brain_memory_fabric') EXEC('CREATE SCHEMA [brain_memory_fabric]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='brain_presence_mesh') EXEC('CREATE SCHEMA [brain_presence_mesh]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='card_issuance') EXEC('CREATE SCHEMA [card_issuance]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='crm') EXEC('CREATE SCHEMA [crm]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='entities') EXEC('CREATE SCHEMA [entities]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='escrow') EXEC('CREATE SCHEMA [escrow]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='executor_persistence') EXEC('CREATE SCHEMA [executor_persistence]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='fabric') EXEC('CREATE SCHEMA [fabric]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='fabric_migration') EXEC('CREATE SCHEMA [fabric_migration]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='finality') EXEC('CREATE SCHEMA [finality]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_audit') EXEC('CREATE SCHEMA [genesis_audit]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_core') EXEC('CREATE SCHEMA [genesis_core]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_finalization') EXEC('CREATE SCHEMA [genesis_finalization]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_ledger') EXEC('CREATE SCHEMA [genesis_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_remediation') EXEC('CREATE SCHEMA [genesis_remediation]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_reports') EXEC('CREATE SCHEMA [genesis_reports]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_topology') EXEC('CREATE SCHEMA [genesis_topology]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='globalpipelines') EXEC('CREATE SCHEMA [globalpipelines]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='gssc') EXEC('CREATE SCHEMA [gssc]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='kore_control') EXEC('CREATE SCHEMA [kore_control]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='korenet') EXEC('CREATE SCHEMA [korenet]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='koreops') EXEC('CREATE SCHEMA [koreops]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='ledger') EXEC('CREATE SCHEMA [ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='ledger_finality') EXEC('CREATE SCHEMA [ledger_finality]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='mlg_anomaly_hunt') EXEC('CREATE SCHEMA [mlg_anomaly_hunt]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='onboarding') EXEC('CREATE SCHEMA [onboarding]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='ops') EXEC('CREATE SCHEMA [ops]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='payments') EXEC('CREATE SCHEMA [payments]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='payments_sa') EXEC('CREATE SCHEMA [payments_sa]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='persistence') EXEC('CREATE SCHEMA [persistence]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='railsync') EXEC('CREATE SCHEMA [railsync]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='reconcile') EXEC('CREATE SCHEMA [reconcile]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='settlement') EXEC('CREATE SCHEMA [settlement]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='settlement_authority') EXEC('CREATE SCHEMA [settlement_authority]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='teams') EXEC('CREATE SCHEMA [teams]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='topology') EXEC('CREATE SCHEMA [topology]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='verification_core') EXEC('CREATE SCHEMA [verification_core]');

IF OBJECT_ID(N'korenet.__ef_migrations_history', 'U') IS NULL
CREATE TABLE [korenet].[__ef_migrations_history] (
    [migration_id] nvarchar(150) NOT NULL,
    [product_version] nvarchar(64) NOT NULL,
    [applied_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK___ef_migrations_history] PRIMARY KEY ([migration_id])
);

IF OBJECT_ID(N'korenet.vaults', 'U') IS NULL
CREATE TABLE [korenet].[vaults] (
    [id] nvarchar(100) NOT NULL,
    [owner_id] nvarchar(255) NOT NULL,
    [balance] float NOT NULL,
    [encrypted_owner_id] nvarchar(max) NULL,
    [vault_type] int NOT NULL,
    [organization_type] int NOT NULL,
    [is_pay_lockx_vault] bit NOT NULL,
    [multi_sig_threshold] int NOT NULL,
    [authorized_signers] nvarchar(max) NULL,
    [weekly_limit] float NOT NULL,
    [daily_limit] float NOT NULL,
    [per_tx_limit] float NOT NULL,
    [callable_insurance_bond_id] nvarchar(255) NULL,
    [jurisdiction] int NULL,
    [regulatory_compliance_level] nvarchar(100) NULL,
    [enable_infinity_features] bit NOT NULL,
    [enable_drawdown_management] bit NOT NULL,
    [enable_immediate_settlement] bit NOT NULL,
    [custodian] nvarchar(255) NULL,
    [integration_tags] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [last_modified] datetime2(6) NOT NULL,
    [audit_trail] nvarchar(max) NULL,
    [is_locked] bit NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [vault_name] nvarchar(255) NULL,
    [paired_wallets] nvarchar(max) NULL,
    [issued_cards] nvarchar(max) NULL,
    CONSTRAINT [PK_vaults] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'arming.arming_history', 'U') IS NULL
CREATE TABLE [arming].[arming_history] (
    [history_id] nvarchar(450) NOT NULL,
    [component] nvarchar(max) NOT NULL,
    [action] nvarchar(max) NOT NULL,
    [previous_state] nvarchar(max) NULL,
    [new_state] nvarchar(max) NOT NULL,
    [mode] nvarchar(max) NULL,
    [payload_sha256] nvarchar(max) NULL,
    [envelope] nvarchar(max) NOT NULL,
    [envelope_sha256] nvarchar(max) NOT NULL,
    [envelope_signature] nvarchar(max) NOT NULL,
    [signature_algo] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_arming_history] PRIMARY KEY ([history_id])
);

IF OBJECT_ID(N'arming.arming_state', 'U') IS NULL
CREATE TABLE [arming].[arming_state] (
    [component] nvarchar(450) NOT NULL,
    [state] nvarchar(max) NOT NULL,
    [mode] nvarchar(max) NULL,
    [armed_at] datetime2(6) NULL,
    [last_payload_sha256] nvarchar(max) NULL,
    [history_id] nvarchar(max) NULL,
    [metadata] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_arming_state] PRIMARY KEY ([component])
);

IF OBJECT_ID(N'auth.auth_events', 'U') IS NULL
CREATE TABLE [auth].[auth_events] (
    [event_id] nvarchar(450) NOT NULL,
    [event_type] nvarchar(max) NULL,
    [user_id] nvarchar(max) NULL,
    [username] nvarchar(max) NULL,
    [timestamp] nvarchar(max) NOT NULL,
    [data] nvarchar(max) NULL,
    CONSTRAINT [PK_auth_events] PRIMARY KEY ([event_id])
);

IF OBJECT_ID(N'auth.auth_tokens', 'U') IS NULL
CREATE TABLE [auth].[auth_tokens] (
    [token_id] nvarchar(450) NOT NULL,
    [user_id] nvarchar(max) NOT NULL,
    [token_type] nvarchar(max) NULL,
    [issued_at] nvarchar(max) NOT NULL,
    [expires_at] nvarchar(max) NULL,
    [revoked] bit NULL,
    CONSTRAINT [PK_auth_tokens] PRIMARY KEY ([token_id])
);

IF OBJECT_ID(N'auth.auth_users', 'U') IS NULL
CREATE TABLE [auth].[auth_users] (
    [user_id] nvarchar(450) NOT NULL,
    [username] nvarchar(max) NULL,
    [role] nvarchar(max) NULL,
    [is_active] bit NULL,
    [created_at] nvarchar(max) NOT NULL,
    [data] nvarchar(max) NULL,
    CONSTRAINT [PK_auth_users] PRIMARY KEY ([user_id])
);

IF OBJECT_ID(N'brain_genesis_block.anchors', 'U') IS NULL
CREATE TABLE [brain_genesis_block].[anchors] (
    [anchor_id] uniqueidentifier NOT NULL,
    [block_height] bigint NOT NULL,
    [anchor_type] nvarchar(max) NOT NULL,
    [subject_ref] nvarchar(max) NOT NULL,
    [payload_hash] nvarchar(max) NOT NULL,
    [prev_hash] nvarchar(max) NOT NULL,
    [content_hash] nvarchar(max) NOT NULL,
    [agent_id] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(max) NOT NULL,
    [causation_id] nvarchar(max) NULL,
    [metadata] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_anchors] PRIMARY KEY ([anchor_id])
);

IF OBJECT_ID(N'brain_knowledge_graph.edges', 'U') IS NULL
CREATE TABLE [brain_knowledge_graph].[edges] (
    [edge_id] uniqueidentifier NOT NULL,
    [from_node] uniqueidentifier NOT NULL,
    [to_node] uniqueidentifier NOT NULL,
    [rel_type] nvarchar(max) NOT NULL,
    [weight] float NOT NULL,
    [properties] nvarchar(max) NOT NULL,
    [agent_id] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_edges] PRIMARY KEY ([edge_id])
);

IF OBJECT_ID(N'brain_knowledge_graph.nodes', 'U') IS NULL
CREATE TABLE [brain_knowledge_graph].[nodes] (
    [node_id] uniqueidentifier NOT NULL,
    [kind] nvarchar(max) NOT NULL,
    [label] nvarchar(max) NOT NULL,
    [properties] nvarchar(max) NOT NULL,
    [status] nvarchar(max) NOT NULL,
    [agent_id] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_nodes] PRIMARY KEY ([node_id])
);

IF OBJECT_ID(N'brain_memory_fabric.memories', 'U') IS NULL
CREATE TABLE [brain_memory_fabric].[memories] (
    [id] uniqueidentifier NOT NULL,
    [agent_id] nvarchar(max) NOT NULL,
    [memory_type] nvarchar(max) NOT NULL,
    [content] nvarchar(max) NOT NULL,
    [embedding] nvarchar(max) NULL,
    [confidence] float NOT NULL,
    [access_count] bigint NOT NULL,
    [reinforcement_count] bigint NOT NULL,
    [tags] nvarchar(max) NOT NULL,
    [metadata] nvarchar(max) NOT NULL,
    [parent_id] uniqueidentifier NULL,
    [source_correlation_id] nvarchar(max) NULL,
    [causation_id] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [superseded_by] uniqueidentifier NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [last_accessed_at] datetime2(6) NULL,
    CONSTRAINT [PK_memories] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'brain_memory_fabric.memory_audit', 'U') IS NULL
CREATE TABLE [brain_memory_fabric].[memory_audit] (
    [audit_id] bigint NOT NULL,
    [memory_id] uniqueidentifier NULL,
    [event_type] nvarchar(max) NOT NULL,
    [agent_id] nvarchar(max) NULL,
    [correlation_id] nvarchar(max) NOT NULL,
    [causation_id] nvarchar(max) NULL,
    [detail] nvarchar(max) NOT NULL,
    [event_time] datetime2(6) NOT NULL,
    CONSTRAINT [PK_memory_audit] PRIMARY KEY ([audit_id])
);

IF OBJECT_ID(N'brain_presence_mesh.events', 'U') IS NULL
CREATE TABLE [brain_presence_mesh].[events] (
    [event_id] bigint NOT NULL,
    [agent_id] nvarchar(max) NULL,
    [event_type] nvarchar(max) NOT NULL,
    [detail] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_events] PRIMARY KEY ([event_id])
);

IF OBJECT_ID(N'brain_presence_mesh.presence', 'U') IS NULL
CREATE TABLE [brain_presence_mesh].[presence] (
    [agent_id] nvarchar(450) NOT NULL,
    [state] nvarchar(max) NOT NULL,
    [activity] nvarchar(max) NOT NULL,
    [attention_target] nvarchar(max) NULL,
    [consciousness] nvarchar(max) NOT NULL,
    [context] nvarchar(max) NOT NULL,
    [mission] nvarchar(max) NULL,
    [last_beat_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_presence] PRIMARY KEY ([agent_id])
);

IF OBJECT_ID(N'crm.__ef_migrations_history', 'U') IS NULL
CREATE TABLE [crm].[__ef_migrations_history] (
    [migration_id] nvarchar(150) NOT NULL,
    [product_version] nvarchar(64) NOT NULL,
    [applied_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK___ef_migrations_history] PRIMARY KEY ([migration_id])
);

IF OBJECT_ID(N'crm.crm_accounts', 'U') IS NULL
CREATE TABLE [crm].[crm_accounts] (
    [id] uniqueidentifier NOT NULL,
    [beneficiary_id] uniqueidentifier NULL,
    [account_number] nvarchar(max) NOT NULL,
    [account_type] nvarchar(max) NULL,
    [currency] nvarchar(max) NULL,
    [bank_entity_id] uniqueidentifier NULL,
    [iban] nvarchar(max) NULL,
    [bic] nvarchar(max) NULL,
    [routing_number] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [is_primary] bit NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_accounts] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_audit_trail', 'U') IS NULL
CREATE TABLE [crm].[crm_audit_trail] (
    [audit_id] nvarchar(450) NOT NULL,
    [entity_type] nvarchar(max) NOT NULL,
    [entity_id] nvarchar(max) NOT NULL,
    [action] nvarchar(max) NOT NULL,
    [actor] nvarchar(max) NULL,
    [tenant_id] nvarchar(max) NULL,
    [lick_signature] nvarchar(max) NULL,
    [timestamp] nvarchar(max) NOT NULL,
    [data] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_audit_trail] PRIMARY KEY ([audit_id])
);

IF OBJECT_ID(N'crm.crm_bank_entities', 'U') IS NULL
CREATE TABLE [crm].[crm_bank_entities] (
    [id] uniqueidentifier NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [short_name] nvarchar(max) NULL,
    [swift_bic] nvarchar(max) NULL,
    [country] nvarchar(max) NULL,
    [region] nvarchar(max) NULL,
    [tier] nvarchar(max) NULL,
    [license_number] nvarchar(max) NULL,
    [regulatory_body] nvarchar(max) NULL,
    [correspondent_of] nvarchar(max) NULL,
    [entity_type] nvarchar(max) NULL,
    [rails] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [contact_email] nvarchar(max) NULL,
    [contact_phone] nvarchar(max) NULL,
    [website] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_bank_entities] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_banking_accounts', 'U') IS NULL
CREATE TABLE [crm].[crm_banking_accounts] (
    [id] uniqueidentifier NOT NULL,
    [account_number] nvarchar(max) NOT NULL,
    [iban] nvarchar(max) NULL,
    [bank_id] uniqueidentifier NULL,
    [bank_name] nvarchar(max) NULL,
    [account_type] nvarchar(max) NULL,
    [currency] nvarchar(max) NULL,
    [balance] decimal(24,8) NULL,
    [swift_bic] nvarchar(max) NULL,
    [beneficiary_id] nvarchar(max) NULL,
    [purpose] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_banking_accounts] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_beneficiaries', 'U') IS NULL
CREATE TABLE [crm].[crm_beneficiaries] (
    [id] uniqueidentifier NOT NULL,
    [beneficiary_id] nvarchar(max) NOT NULL,
    [contact_id] uniqueidentifier NULL,
    [name] nvarchar(max) NOT NULL,
    [account_number] nvarchar(max) NULL,
    [bic] nvarchar(max) NULL,
    [swift_code] nvarchar(max) NULL,
    [bank_name] nvarchar(max) NULL,
    [routing_number] nvarchar(max) NULL,
    [branch_code] nvarchar(max) NULL,
    [beneficiary_type] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [country] nvarchar(max) NULL,
    [currency] nvarchar(max) NULL,
    [email] nvarchar(max) NULL,
    [phone] nvarchar(max) NULL,
    [reference] nvarchar(max) NULL,
    [tenant_id] nvarchar(max) NULL,
    [screening_status] nvarchar(max) NULL,
    [payment_count] int NULL,
    [total_paid_zar] decimal(20,2) NULL,
    [last_payment_at] datetime2(6) NULL,
    [legal_name] nvarchar(max) NULL,
    [trading_name] nvarchar(max) NULL,
    [registration_number] nvarchar(max) NULL,
    [vat_number] nvarchar(max) NULL,
    [lei_code] nvarchar(max) NULL,
    [company_type] nvarchar(max) NULL,
    [incorporation_country] nvarchar(max) NULL,
    [incorporation_date] date NULL,
    [registered_address] nvarchar(max) NULL,
    [registered_city] nvarchar(max) NULL,
    [registered_postcode] nvarchar(max) NULL,
    [registered_country] nvarchar(max) NULL,
    [first_name] nvarchar(max) NULL,
    [last_name] nvarchar(max) NULL,
    [id_number] nvarchar(max) NULL,
    [id_type] nvarchar(max) NULL,
    [date_of_birth] date NULL,
    [nationality] nvarchar(max) NULL,
    [secondary_email] nvarchar(max) NULL,
    [secondary_phone] nvarchar(max) NULL,
    [website] nvarchar(max) NULL,
    [contact_person] nvarchar(max) NULL,
    [contact_person_email] nvarchar(max) NULL,
    [contact_person_phone] nvarchar(max) NULL,
    [contact_person_role] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    [beneficial_holder] nvarchar(max) NULL,
    [beneficiary_account_name] nvarchar(max) NULL,
    [sort_code] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_beneficiaries] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_benefit_schemes', 'U') IS NULL
CREATE TABLE [crm].[crm_benefit_schemes] (
    [id] uniqueidentifier NOT NULL,
    [scheme_code] nvarchar(max) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [category] nvarchar(max) NOT NULL,
    [description] nvarchar(max) NULL,
    [value_type] nvarchar(max) NOT NULL,
    [value_usd] decimal(12,2) NULL,
    [pct_salary] decimal(5,2) NULL,
    [token_amount] decimal(16,4) NULL,
    [eligibility] nvarchar(max) NULL,
    [taxable] bit NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_benefit_schemes] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_card_fund_settlements', 'U') IS NULL
CREATE TABLE [crm].[crm_card_fund_settlements] (
    [id] uniqueidentifier NOT NULL,
    [uetr] nvarchar(max) NOT NULL,
    [settlement_ref] nvarchar(max) NOT NULL,
    [card_id] uniqueidentifier NULL,
    [source_vault_id] uniqueidentifier NULL,
    [source_vault_ref] nvarchar(max) NULL,
    [amount] decimal(24,8) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [pasa_rail_crossed] bit NULL,
    [pasa_crossing_timestamp] datetime2(6) NULL,
    [node_desk_status] nvarchar(max) NULL,
    [apo_state] nvarchar(max) NULL,
    [apo_spendable_at] datetime2(6) NULL,
    [sovereign_lick_signature] nvarchar(max) NULL,
    [korechain_anchor] nvarchar(max) NULL,
    [correlation_id] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_card_fund_settlements] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_card_loads', 'U') IS NULL
CREATE TABLE [crm].[crm_card_loads] (
    [id] uniqueidentifier NOT NULL,
    [load_ref] nvarchar(max) NOT NULL,
    [employee_id] nvarchar(max) NOT NULL,
    [card_scheme] nvarchar(max) NOT NULL,
    [amount_usd] decimal(18,2) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [load_type] nvarchar(max) NOT NULL,
    [status] nvarchar(max) NOT NULL,
    [loaded_by] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [loaded_at] datetime2(6) NULL,
    [card_number] nvarchar(max) NULL,
    [rail_type] nvarchar(max) NULL,
    [card_expiry_mmyy] nvarchar(max) NULL,
    [card_form] nvarchar(max) NULL,
    [parent_load_ref] nvarchar(max) NULL,
    [delivery_address] nvarchar(max) NULL,
    [delivery_city] nvarchar(max) NULL,
    [delivery_postcode] nvarchar(max) NULL,
    [delivery_country] nvarchar(max) NULL,
    [address_source] nvarchar(max) NULL,
    [address_synced_at] datetime2(6) NULL,
    [activated_at] datetime2(6) NULL,
    [activated_by] nvarchar(max) NULL,
    [sovereign_stack_ref] nvarchar(max) NULL,
    [sovereign_lick_signature] nvarchar(max) NULL,
    [cardholder_name] nvarchar(max) NULL,
    [issuer] nvarchar(max) NULL,
    [card_token] nvarchar(max) NULL,
    [card_last4] nvarchar(4) NULL,
    [card_cvv] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_card_loads] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_card_loads_archive_20260919', 'U') IS NULL
CREATE TABLE [crm].[crm_card_loads_archive_20260919] (
    [id] uniqueidentifier NULL,
    [load_ref] nvarchar(max) NULL,
    [employee_id] nvarchar(max) NULL,
    [card_scheme] nvarchar(max) NULL,
    [amount_usd] decimal(18,2) NULL,
    [currency] nvarchar(max) NULL,
    [load_type] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [loaded_by] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [loaded_at] datetime2(6) NULL,
    [card_number_masked] nvarchar(max) NULL,
    [rail_type] nvarchar(max) NULL,
    [card_expiry_mmyy] nvarchar(max) NULL,
    [card_form] nvarchar(max) NULL,
    [parent_load_ref] nvarchar(max) NULL,
    [delivery_address] nvarchar(max) NULL,
    [delivery_city] nvarchar(max) NULL,
    [delivery_postcode] nvarchar(max) NULL,
    [delivery_country] nvarchar(max) NULL,
    [address_source] nvarchar(max) NULL,
    [address_synced_at] datetime2(6) NULL,
    [activated_at] datetime2(6) NULL,
    [activated_by] nvarchar(max) NULL,
    [sovereign_stack_ref] nvarchar(max) NULL,
    [sovereign_lick_signature] nvarchar(max) NULL,
    [archived_at] datetime2(6) NULL,
    [_migration_key] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_crm_card_loads_archive_20260919_mig] PRIMARY KEY ([_migration_key])
);

IF OBJECT_ID(N'crm.crm_cards', 'U') IS NULL
CREATE TABLE [crm].[crm_cards] (
    [id] uniqueidentifier NOT NULL,
    [card_type] nvarchar(max) NULL,
    [network] nvarchar(max) NULL,
    [last_four] nvarchar(max) NULL,
    [holder_name] nvarchar(max) NULL,
    [beneficiary_id] nvarchar(max) NULL,
    [account_id] uniqueidentifier NULL,
    [currency] nvarchar(max) NULL,
    [credit_limit] decimal(24,8) NULL,
    [available_balance] decimal(24,8) NULL,
    [expiry_month] int NULL,
    [expiry_year] int NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    [billing_address] nvarchar(max) NULL,
    [billing_city] nvarchar(max) NULL,
    [billing_postcode] nvarchar(max) NULL,
    [billing_country] nvarchar(max) NULL,
    [address_source] nvarchar(max) NULL,
    [address_synced_at] datetime2(6) NULL,
    [activated_at] datetime2(6) NULL,
    [activated_by] nvarchar(max) NULL,
    [sovereign_stack_ref] nvarchar(max) NULL,
    [sovereign_lick_signature] nvarchar(max) NULL,
    [card_number] nvarchar(max) NULL,
    [card_cvv] nvarchar(max) NULL,
    [card_expiry_mmyy] nvarchar(max) NULL,
    [card_bin] nvarchar(max) NULL,
    [card_issued_at] datetime2(6) NULL,
    [employee_id] nvarchar(max) NULL,
    [payroll_load_ref] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_cards] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_case_events', 'U') IS NULL
CREATE TABLE [crm].[crm_case_events] (
    [id] uniqueidentifier NOT NULL,
    [case_id] uniqueidentifier NOT NULL,
    [event_type] nvarchar(max) NOT NULL,
    [body] nvarchar(max) NULL,
    [meta] nvarchar(max) NULL,
    [actor] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_case_events] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_cases', 'U') IS NULL
CREATE TABLE [crm].[crm_cases] (
    [id] uniqueidentifier NOT NULL,
    [reference] nvarchar(max) NOT NULL,
    [kind] nvarchar(max) NOT NULL,
    [desk] nvarchar(max) NOT NULL,
    [subject] nvarchar(max) NOT NULL,
    [description] nvarchar(max) NULL,
    [category] nvarchar(max) NULL,
    [priority] nvarchar(max) NOT NULL,
    [severity] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [contact_id] uniqueidentifier NULL,
    [requester_email] nvarchar(max) NULL,
    [requester_name] nvarchar(max) NULL,
    [assignee_email] nvarchar(max) NULL,
    [desk_email] nvarchar(max) NULL,
    [correlation_id] nvarchar(max) NULL,
    [source] nvarchar(max) NULL,
    [tags] nvarchar(max) NULL,
    [sla_due_at] datetime2(6) NULL,
    [resolved_at] datetime2(6) NULL,
    [closed_at] datetime2(6) NULL,
    [created_by] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_cases] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_contacts', 'U') IS NULL
CREATE TABLE [crm].[crm_contacts] (
    [id] uniqueidentifier NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [email] nvarchar(max) NULL,
    [phone] nvarchar(max) NULL,
    [company] nvarchar(max) NULL,
    [contact_type] nvarchar(max) NULL,
    [m365_user_id] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    [tenant_id] nvarchar(max) NULL,
    [full_name] nvarchar(max) NOT NULL,
    [organization_name] nvarchar(max) NULL,
    [mobile] nvarchar(max) NULL,
    [country] nvarchar(max) NULL,
    [primary_bic] nvarchar(max) NULL,
    [primary_account] nvarchar(max) NULL,
    [primary_bank_name] nvarchar(max) NULL,
    [primary_currency] nvarchar(max) NULL,
    [kyc_status] nvarchar(max) NULL,
    [risk_rating] nvarchar(max) NULL,
    [sanctions_status] nvarchar(max) NULL,
    [pep_status] nvarchar(max) NULL,
    [segment] nvarchar(max) NULL,
    [tier] nvarchar(max) NULL,
    [assigned_to] nvarchar(max) NULL,
    [total_payments] int NULL,
    [total_payment_value_zar] real NULL,
    [total_settlements] int NULL,
    [created_by] nvarchar(max) NULL,
    [lick_signature] nvarchar(max) NULL,
    [data] nvarchar(max) NULL,
    [manager_contact_id] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_contacts] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_corridor_links', 'U') IS NULL
CREATE TABLE [crm].[crm_corridor_links] (
    [id] uniqueidentifier NOT NULL,
    [corridor_id] nvarchar(max) NOT NULL,
    [source_region] nvarchar(max) NOT NULL,
    [dest_region] nvarchar(max) NOT NULL,
    [source_bank_id] uniqueidentifier NULL,
    [dest_bank_id] uniqueidentifier NULL,
    [correspondent_chain] nvarchar(max) NULL,
    [corridor_status] nvarchar(max) NULL,
    [currency_pairs] nvarchar(max) NULL,
    [settlement_type] nvarchar(max) NULL,
    [cut_off_time] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_corridor_links] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_crypto_transactions', 'U') IS NULL
CREATE TABLE [crm].[crm_crypto_transactions] (
    [id] uniqueidentifier NOT NULL,
    [tx_hash] nvarchar(max) NULL,
    [tx_type] nvarchar(max) NOT NULL,
    [wallet_address] nvarchar(max) NULL,
    [asset] nvarchar(max) NOT NULL,
    [currency] nvarchar(max) NULL,
    [amount] decimal(30,12) NOT NULL,
    [network] nvarchar(max) NULL,
    [counterparty_address] nvarchar(max) NULL,
    [gas_fee] decimal(30,12) NULL,
    [block_number] bigint NULL,
    [beneficiary_id] nvarchar(max) NULL,
    [vault_id] uniqueidentifier NULL,
    [payment_ref] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [confirmed_at] datetime2(6) NULL,
    [created_at] datetime2(6) NULL,
    [from_address] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_crypto_transactions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_emergency_payroll_cases', 'U') IS NULL
CREATE TABLE [crm].[crm_emergency_payroll_cases] (
    [case_id] nvarchar(450) NOT NULL,
    [ticket_id] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(max) NULL,
    [payload] nvarchar(max) NOT NULL,
    [execution_status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_emergency_payroll_cases] PRIMARY KEY ([case_id])
);

IF OBJECT_ID(N'crm.crm_employee_benefits', 'U') IS NULL
CREATE TABLE [crm].[crm_employee_benefits] (
    [id] uniqueidentifier NOT NULL,
    [employee_id] nvarchar(max) NOT NULL,
    [scheme_code] nvarchar(max) NOT NULL,
    [override_value] decimal(12,2) NULL,
    [enrolled_at] datetime2(6) NULL,
    [status] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_employee_benefits] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_enterprise_sovereign_ncd', 'U') IS NULL
CREATE TABLE [crm].[crm_enterprise_sovereign_ncd] (
    [id] uniqueidentifier NOT NULL,
    [instrument_id] nvarchar(max) NOT NULL,
    [instrument_type] nvarchar(max) NULL,
    [name] nvarchar(max) NOT NULL,
    [isin] nvarchar(max) NULL,
    [omega777_id] nvarchar(max) NULL,
    [issuer] nvarchar(max) NULL,
    [issuer_lei] nvarchar(max) NULL,
    [currency] nvarchar(max) NULL,
    [face_value] decimal(24,8) NULL,
    [coupon_rate] decimal(10,6) NULL,
    [maturity_date] date NULL,
    [issue_date] date NULL,
    [lick_class] nvarchar(max) NULL,
    [enterprise_grade] nvarchar(max) NULL,
    [enterprise_modifiers] nvarchar(max) NULL,
    [enterprise_ncd_pack_version] nvarchar(max) NULL,
    [sovereign_certified] bit NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_enterprise_sovereign_ncd] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_essl_records', 'U') IS NULL
CREATE TABLE [crm].[crm_essl_records] (
    [id] uniqueidentifier NOT NULL,
    [essl_ref] nvarchar(max) NOT NULL,
    [instrument_id] uniqueidentifier NULL,
    [beneficiary_id] uniqueidentifier NOT NULL,
    [corridor_id] uniqueidentifier NULL,
    [lifecycle_stage] nvarchar(max) NULL,
    [settlement_type] nvarchar(max) NULL,
    [trade_date] date NULL,
    [settlement_date] date NULL,
    [amount] decimal(20,2) NULL,
    [currency] nvarchar(max) NULL,
    [counterparty_bic] nvarchar(max) NULL,
    [csd_reference] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_essl_records] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_institution_branches', 'U') IS NULL
CREATE TABLE [crm].[crm_institution_branches] (
    [id] uniqueidentifier NOT NULL,
    [institution_id] uniqueidentifier NULL,
    [branch_name] nvarchar(max) NOT NULL,
    [branch_code] nvarchar(max) NULL,
    [bic] nvarchar(max) NULL,
    [country] nvarchar(max) NULL,
    [address] nvarchar(max) NULL,
    [contact_email] nvarchar(max) NULL,
    [contact_phone] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_institution_branches] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_institutions', 'U') IS NULL
CREATE TABLE [crm].[crm_institutions] (
    [id] uniqueidentifier NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [institution_type] nvarchar(max) NULL,
    [country] nvarchar(max) NULL,
    [region] nvarchar(max) NULL,
    [website] nvarchar(max) NULL,
    [contact_email] nvarchar(max) NULL,
    [bic] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_institutions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_instruments', 'U') IS NULL
CREATE TABLE [crm].[crm_instruments] (
    [id] uniqueidentifier NOT NULL,
    [instrument_id] nvarchar(max) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [instrument_type] nvarchar(max) NOT NULL,
    [issuer_entity_id] uniqueidentifier NULL,
    [beneficiary_id] uniqueidentifier NULL,
    [currency] nvarchar(max) NULL,
    [face_value] decimal(20,2) NULL,
    [maturity_date] date NULL,
    [isin] nvarchar(max) NULL,
    [cusip] nvarchar(max) NULL,
    [cins] nvarchar(max) NULL,
    [okx_trading_symbol] nvarchar(max) NULL,
    [okx_trading_pair] nvarchar(max) NULL,
    [euroclear_isin] nvarchar(max) NULL,
    [clearstream_isin] nvarchar(max) NULL,
    [bloomberg_ticker] nvarchar(max) NULL,
    [bloomberg_id] nvarchar(max) NULL,
    [smart_contract_address] nvarchar(max) NULL,
    [smart_contract_network] nvarchar(max) NULL,
    [is_tokenised] bit NULL,
    [is_globally_searchable] bit NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    [coupon_rate] decimal(10,6) NULL,
    [issuer] nvarchar(max) NULL,
    [sovereign_certified] bit NULL,
    [omega777_id] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [lick_class] nvarchar(max) NULL,
    [lick_variant] nvarchar(max) NULL,
    [uv_variant] nvarchar(max) NULL,
    [enterprise_grade] nvarchar(max) NULL,
    [enterprise_modifiers] nvarchar(max) NULL,
    [lick_enabled] bit NULL,
    [uv_enabled] bit NULL,
    [lick_authentication_ref] nvarchar(max) NULL,
    [uv_authentication_ref] nvarchar(max) NULL,
    [corporate_entity] nvarchar(max) NULL,
    [corporate_lei] nvarchar(max) NULL,
    [corporate_jurisdiction] nvarchar(max) NULL,
    [corporate_registration_number] nvarchar(max) NULL,
    [enterprise_korenet_integration] bit NULL,
    [enterprise_lick_full_stack] bit NULL,
    [enterprise_uv_full_stack] bit NULL,
    [enterprise_orchestration_ref] nvarchar(max) NULL,
    [enterprise_settlement_protocol] nvarchar(max) NULL,
    [enterprise_clearing_protocol] nvarchar(max) NULL,
    [enterprise_registry_sync] bit NULL,
    [enterprise_ncd_pack_version] nvarchar(max) NULL,
    [is_archived] bit NULL,
    [owner_id] uniqueidentifier NULL,
    CONSTRAINT [PK_crm_instruments] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_liquidity_positions', 'U') IS NULL
CREATE TABLE [crm].[crm_liquidity_positions] (
    [id] uniqueidentifier NOT NULL,
    [position_ref] nvarchar(max) NOT NULL,
    [bank_entity_id] uniqueidentifier NULL,
    [corridor_id] uniqueidentifier NULL,
    [beneficiary_id] uniqueidentifier NULL,
    [currency] nvarchar(max) NOT NULL,
    [nostro_balance] decimal(20,2) NULL,
    [vostro_balance] decimal(20,2) NULL,
    [available_credit] decimal(20,2) NULL,
    [intraday_limit] decimal(20,2) NULL,
    [utilization_pct] decimal(5,2) NULL,
    [position_type] nvarchar(max) NULL,
    [as_at] datetime2(6) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_liquidity_positions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_m365_sync_log', 'U') IS NULL
CREATE TABLE [crm].[crm_m365_sync_log] (
    [id] uniqueidentifier NOT NULL,
    [sync_type] nvarchar(max) NOT NULL,
    [status] nvarchar(max) NULL,
    [records_synced] int NULL,
    [error_msg] nvarchar(max) NULL,
    [started_at] datetime2(6) NULL,
    [finished_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_m365_sync_log] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_m365_users', 'U') IS NULL
CREATE TABLE [crm].[crm_m365_users] (
    [id] uniqueidentifier NOT NULL,
    [m365_user_id] nvarchar(max) NOT NULL,
    [display_name] nvarchar(max) NULL,
    [email] nvarchar(max) NULL,
    [job_title] nvarchar(max) NULL,
    [department] nvarchar(max) NULL,
    [office_location] nvarchar(max) NULL,
    [account_enabled] bit NULL,
    [contact_id] uniqueidentifier NULL,
    [synced_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_m365_users] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_nostro_accounts', 'U') IS NULL
CREATE TABLE [crm].[crm_nostro_accounts] (
    [id] uniqueidentifier NOT NULL,
    [nostro_ref] nvarchar(max) NOT NULL,
    [account_number] nvarchar(max) NOT NULL,
    [bank_name] nvarchar(max) NOT NULL,
    [swift_bic] nvarchar(max) NULL,
    [currency] nvarchar(max) NOT NULL,
    [balance] decimal(24,8) NULL,
    [credit_line] decimal(24,8) NULL,
    [account_type] nvarchar(max) NULL,
    [correspondent_bank] nvarchar(max) NULL,
    [beneficiary_id] nvarchar(max) NULL,
    [bank_entity_id] uniqueidentifier NULL,
    [relationship_manager] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_nostro_accounts] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_notes', 'U') IS NULL
CREATE TABLE [crm].[crm_notes] (
    [id] uniqueidentifier NOT NULL,
    [contact_id] uniqueidentifier NULL,
    [title] nvarchar(max) NULL,
    [body] nvarchar(max) NULL,
    [author] nvarchar(max) NULL,
    [pinned] bit NULL,
    [created_at] datetime2(6) NULL,
    [tenant_id] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_notes] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_overdrafts', 'U') IS NULL
CREATE TABLE [crm].[crm_overdrafts] (
    [id] uniqueidentifier NOT NULL,
    [overdraft_ref] nvarchar(max) NULL,
    [beneficiary_id] nvarchar(max) NULL,
    [beneficiary_name] nvarchar(max) NULL,
    [account_id] uniqueidentifier NULL,
    [account_number] nvarchar(max) NULL,
    [currency] nvarchar(max) NULL,
    [approved_limit] decimal(24,8) NULL,
    [utilized_amount] decimal(24,8) NULL,
    [interest_rate] decimal(8,4) NULL,
    [review_date] date NULL,
    [expiry_date] date NULL,
    [notes] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_overdrafts] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_payments', 'U') IS NULL
CREATE TABLE [crm].[crm_payments] (
    [id] uniqueidentifier NOT NULL,
    [payment_ref] nvarchar(max) NOT NULL,
    [beneficiary_id] uniqueidentifier NOT NULL,
    [instrument_id] uniqueidentifier NULL,
    [corridor_id] uniqueidentifier NULL,
    [amount] decimal(20,2) NOT NULL,
    [currency] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [payment_type] nvarchar(max) NULL,
    [value_date] date NULL,
    [settlement_date] date NULL,
    [narrative] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    [uetr] nvarchar(max) NULL,
    [message_type] nvarchar(max) NULL,
    [wrap_mt103] bit NULL,
    [payroll_run_ref] nvarchar(max) NULL,
    [payroll_employee_id] uniqueidentifier NULL,
    [purpose_code] nvarchar(max) NULL,
    [payslip_template] nvarchar(max) NULL,
    [from_account] nvarchar(max) NULL,
    [to_account] nvarchar(max) NULL,
    [sovereign_registration_number] nvarchar(max) NULL,
    [destination_kore_id] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_payments] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_payroll_employees', 'U') IS NULL
CREATE TABLE [crm].[crm_payroll_employees] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [DF_crm_payroll_employees_id] DEFAULT (NEWID()),
    [employee_id] nvarchar(max) NOT NULL,
    [full_name] nvarchar(max) NOT NULL,
    [position] nvarchar(max) NOT NULL,
    [department] nvarchar(max) NULL,
    [salary_usd] decimal(12,2) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [email] nvarchar(max) NULL,
    [username] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [start_date] date NULL,
    [notes] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    [account_number] nvarchar(max) NULL,
    [bank_name] nvarchar(max) NULL,
    [branch_code] nvarchar(max) NULL,
    [swift_bic] nvarchar(max) NULL,
    [iban] nvarchar(max) NULL,
    [beneficiary_id] uniqueidentifier NULL,
    [welcome_sent_at] datetime2(6) NULL,
    [m365_object_id] nvarchar(max) NULL,
    [recovery_email] nvarchar(max) NULL,
    [physical_address] nvarchar(max) NULL,
    [payslip_generated_at] datetime2(6) NULL,
    [payslip_artifact_dir] nvarchar(max) NULL,
    [beneficial_holder] nvarchar(max) NULL,
    [kyc_status] nvarchar(max) NULL,
    [sanctions_status] nvarchar(max) NULL,
    [pep_status] nvarchar(max) NULL,
    [risk_rating] nvarchar(max) NULL,
    [risk_score] decimal(5,2) NULL,
    [screened_at] datetime2(6) NULL,
    [screened_by] nvarchar(max) NULL,
    [kore_id] nvarchar(max) NULL,
    [title] nvarchar(max) NULL,
    [first_names] nvarchar(max) NULL,
    [other_names] nvarchar(max) NULL,
    [surname] nvarchar(max) NULL,
    [date_of_birth] date NULL,
    [national_id_number] nvarchar(max) NULL,
    [postal_address] nvarchar(max) NULL,
    [postal_code] nvarchar(max) NULL,
    [home_tel] nvarchar(max) NULL,
    [cell_phone] nvarchar(max) NULL,
    [income_tax_ref_no] nvarchar(max) NULL,
    [revenue_office] nvarchar(max) NULL,
    [uif_card_received] bit NULL,
    [uif_card_no] nvarchar(max) NULL,
    [education_level] nvarchar(max) NULL,
    [dependents_count] int NULL,
    [marital_status] nvarchar(max) NULL,
    [spouse_name] nvarchar(max) NULL,
    [spouse_cell] nvarchar(max) NULL,
    [spouse_employer] nvarchar(max) NULL,
    [spouse_tel] nvarchar(max) NULL,
    [next_of_kin_name] nvarchar(max) NULL,
    [next_of_kin_tel] nvarchar(max) NULL,
    [next_of_kin_relationship] nvarchar(max) NULL,
    [site] nvarchar(max) NULL,
    [contract_type] nvarchar(max) NULL,
    [date_engaged] date NULL,
    [account_type] nvarchar(max) NULL,
    [branch_name] nvarchar(max) NULL,
    [employee_code] nvarchar(max) NULL,
    [kyc_case_id] nvarchar(max) NULL,
    [kyc_verified_at] datetime2(6) NULL,
    [koreone_card_id] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_payroll_employees] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_payroll_mt199_log', 'U') IS NULL
CREATE TABLE [crm].[crm_payroll_mt199_log] (
    [id] uniqueidentifier NOT NULL,
    [run_ref] nvarchar(max) NOT NULL,
    [employee_id] nvarchar(max) NOT NULL,
    [mt199_ref] nvarchar(max) NOT NULL,
    [sender_bic] nvarchar(max) NOT NULL,
    [receiver_bic] nvarchar(max) NULL,
    [amount] decimal(14,2) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [value_date] date NOT NULL,
    [narrative] nvarchar(max) NULL,
    [raw_mt199] nvarchar(max) NULL,
    [api_status] nvarchar(max) NULL,
    [api_response] nvarchar(max) NULL,
    [sovereign_compensated] bit NOT NULL,
    [stubs_emitted] bit NOT NULL,
    [created_at] datetime2(6) NULL,
    [purpose_code] nvarchar(max) NULL,
    CONSTRAINT [PK_crm_payroll_mt199_log] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_payroll_runs', 'U') IS NULL
CREATE TABLE [crm].[crm_payroll_runs] (
    [id] uniqueidentifier NOT NULL,
    [run_ref] nvarchar(max) NOT NULL,
    [period_label] nvarchar(max) NOT NULL,
    [value_date] date NOT NULL,
    [total_employees] int NULL,
    [total_paid_usd] decimal(14,2) NULL,
    [skipped] int NULL,
    [status] nvarchar(max) NOT NULL,
    [run_by] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_payroll_runs] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_payroll_settings', 'U') IS NULL
CREATE TABLE [crm].[crm_payroll_settings] (
    [id] uniqueidentifier NOT NULL,
    [config_key] nvarchar(max) NOT NULL,
    [config_value] nvarchar(max) NOT NULL,
    [locked] bit NOT NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_payroll_settings] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_pipeline_deals', 'U') IS NULL
CREATE TABLE [crm].[crm_pipeline_deals] (
    [id] uniqueidentifier NOT NULL,
    [deal_ref] nvarchar(max) NOT NULL,
    [title] nvarchar(max) NOT NULL,
    [contact_id] uniqueidentifier NULL,
    [beneficiary_id] uniqueidentifier NULL,
    [stage_id] uniqueidentifier NOT NULL,
    [value] decimal(20,2) NULL,
    [currency] nvarchar(max) NULL,
    [probability] int NULL,
    [expected_close] date NULL,
    [owner_m365_id] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_pipeline_deals] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_pipeline_stages', 'U') IS NULL
CREATE TABLE [crm].[crm_pipeline_stages] (
    [id] uniqueidentifier NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [position] int NOT NULL,
    [stage_type] nvarchar(max) NULL,
    [pipeline_name] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_pipeline_stages] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_pnr_go_live_state', 'U') IS NULL
CREATE TABLE [crm].[crm_pnr_go_live_state] (
    [id] uniqueidentifier NOT NULL,
    [state] nvarchar(max) NULL,
    [kill_switch_armed] bit NULL,
    [armed_by] nvarchar(max) NULL,
    [armed_at] datetime2(6) NULL,
    [notes] nvarchar(max) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_pnr_go_live_state] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_rails', 'U') IS NULL
CREATE TABLE [crm].[crm_rails] (
    [id] uniqueidentifier NOT NULL,
    [rail_id] nvarchar(max) NULL,
    [name] nvarchar(max) NOT NULL,
    [rail_type] nvarchar(max) NOT NULL,
    [region] nvarchar(max) NULL,
    [settlement_type] nvarchar(max) NULL,
    [supported_currencies] nvarchar(max) NULL,
    [cut_off_time] nvarchar(max) NULL,
    [max_transaction_amount] decimal(24,8) NULL,
    [fee_basis_points] int NULL,
    [is_enabled] bit NULL,
    [is_live] bit NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_rails] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_revenue_records', 'U') IS NULL
CREATE TABLE [crm].[crm_revenue_records] (
    [id] uniqueidentifier NOT NULL,
    [revenue_ref] nvarchar(max) NOT NULL,
    [deal_id] uniqueidentifier NULL,
    [contact_id] uniqueidentifier NULL,
    [beneficiary_id] uniqueidentifier NULL,
    [amount] decimal(20,2) NOT NULL,
    [currency] nvarchar(max) NULL,
    [revenue_type] nvarchar(max) NULL,
    [period_start] date NULL,
    [period_end] date NULL,
    [recognition_date] date NULL,
    [status] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_revenue_records] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_schema_migrations', 'U') IS NULL
CREATE TABLE [crm].[crm_schema_migrations] (
    [id] bigint NOT NULL,
    [batch] nvarchar(max) NOT NULL,
    [stmt_index] int NOT NULL,
    [fingerprint] nvarchar(max) NOT NULL,
    [status] nvarchar(max) NOT NULL,
    [error_msg] nvarchar(max) NULL,
    [applied_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_schema_migrations] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_tags', 'U') IS NULL
CREATE TABLE [crm].[crm_tags] (
    [id] uniqueidentifier NOT NULL,
    [tag_name] nvarchar(max) NOT NULL,
    [tag_color] nvarchar(max) NULL,
    [description] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_tags] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_toggles', 'U') IS NULL
CREATE TABLE [crm].[crm_toggles] (
    [id] uniqueidentifier NOT NULL,
    [toggle_key] nvarchar(max) NOT NULL,
    [name] nvarchar(max) NULL,
    [description] nvarchar(max) NULL,
    [group] nvarchar(max) NULL,
    [affected_services] nvarchar(max) NULL,
    [is_on] bit NULL,
    [changed_by] nvarchar(max) NULL,
    [changed_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_toggles] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_topology_edges', 'U') IS NULL
CREATE TABLE [crm].[crm_topology_edges] (
    [id] uniqueidentifier NOT NULL,
    [edge_id] nvarchar(max) NOT NULL,
    [source_node_id] nvarchar(max) NOT NULL,
    [target_node_id] nvarchar(max) NOT NULL,
    [edge_type] nvarchar(max) NULL,
    [currency_pairs] nvarchar(max) NULL,
    [latency_ms] int NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_topology_edges] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_topology_nodes', 'U') IS NULL
CREATE TABLE [crm].[crm_topology_nodes] (
    [id] uniqueidentifier NOT NULL,
    [node_id] nvarchar(max) NOT NULL,
    [node_type] nvarchar(max) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [region] nvarchar(max) NULL,
    [country] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_topology_nodes] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_treasuries', 'U') IS NULL
CREATE TABLE [crm].[crm_treasuries] (
    [id] uniqueidentifier NOT NULL,
    [treasury_id] nvarchar(max) NULL,
    [name] nvarchar(max) NOT NULL,
    [bank_id] uniqueidentifier NULL,
    [bank_name] nvarchar(max) NULL,
    [treasury_type] nvarchar(max) NULL,
    [currency] nvarchar(max) NULL,
    [total_value] decimal(24,8) NULL,
    [available_balance] decimal(24,8) NULL,
    [counterparty_bic] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_treasuries] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_vaults', 'U') IS NULL
CREATE TABLE [crm].[crm_vaults] (
    [id] uniqueidentifier NOT NULL,
    [vault_id] nvarchar(max) NULL,
    [name] nvarchar(max) NOT NULL,
    [vault_type] nvarchar(max) NULL,
    [currency] nvarchar(max) NOT NULL,
    [balance] decimal(24,8) NULL,
    [instrument_id] uniqueidentifier NULL,
    [instrument_name] nvarchar(max) NULL,
    [beneficiary_id] nvarchar(max) NULL,
    [paired_vault_id] uniqueidentifier NULL,
    [is_tokenised] bit NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_vaults] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_vostro_accounts', 'U') IS NULL
CREATE TABLE [crm].[crm_vostro_accounts] (
    [id] uniqueidentifier NOT NULL,
    [vostro_ref] nvarchar(max) NOT NULL,
    [account_number] nvarchar(max) NOT NULL,
    [bank_name] nvarchar(max) NOT NULL,
    [swift_bic] nvarchar(max) NULL,
    [currency] nvarchar(max) NOT NULL,
    [balance] decimal(24,8) NULL,
    [credit_line] decimal(24,8) NULL,
    [account_type] nvarchar(max) NULL,
    [correspondent_bank] nvarchar(max) NULL,
    [beneficiary_id] nvarchar(max) NULL,
    [bank_entity_id] uniqueidentifier NULL,
    [relationship_manager] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [notes] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_vostro_accounts] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.crm_wallets', 'U') IS NULL
CREATE TABLE [crm].[crm_wallets] (
    [id] uniqueidentifier NOT NULL,
    [wallet_address] nvarchar(max) NULL,
    [wallet_type] nvarchar(max) NULL,
    [network] nvarchar(max) NULL,
    [currency] nvarchar(max) NULL,
    [balance] decimal(30,12) NULL,
    [beneficiary_id] nvarchar(max) NULL,
    [label] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_crm_wallets] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.metadata', 'U') IS NULL
CREATE TABLE [crm].[metadata] (
    [key] nvarchar(450) NOT NULL,
    [value] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_metadata] PRIMARY KEY ([key])
);

IF OBJECT_ID(N'crm.ncd_audit_log', 'U') IS NULL
CREATE TABLE [crm].[ncd_audit_log] (
    [id] bigint NOT NULL,
    [recorded_at] datetime2(6) NOT NULL,
    [event] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_ncd_audit_log] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'crm.ncd_instrument_registry', 'U') IS NULL
CREATE TABLE [crm].[ncd_instrument_registry] (
    [ncd_id] nvarchar(450) NOT NULL,
    [instrument] nvarchar(max) NOT NULL,
    [isin] nvarchar(max) NULL,
    [cusip] nvarchar(max) NULL,
    [cins] nvarchar(max) NULL,
    [uetr] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [sovereign_certified] bit NOT NULL,
    [position] int NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_ncd_instrument_registry] PRIMARY KEY ([ncd_id])
);

IF OBJECT_ID(N'crm.ncd_instrument_revisions', 'U') IS NULL
CREATE TABLE [crm].[ncd_instrument_revisions] (
    [revision_id] nvarchar(450) NOT NULL,
    [ncd_id] nvarchar(max) NOT NULL,
    [instrument] nvarchar(max) NOT NULL,
    [operation] nvarchar(max) NOT NULL,
    [actor] nvarchar(max) NOT NULL,
    [recorded_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_ncd_instrument_revisions] PRIMARY KEY ([revision_id])
);

IF OBJECT_ID(N'crm.persistence_schema_migrations', 'U') IS NULL
CREATE TABLE [crm].[persistence_schema_migrations] (
    [migration_id] nvarchar(450) NOT NULL,
    [applied_at] datetime2(6) NOT NULL,
    [description] nvarchar(max) NULL,
    CONSTRAINT [PK_persistence_schema_migrations] PRIMARY KEY ([migration_id])
);

IF OBJECT_ID(N'crm.scaffold_service_audit', 'U') IS NULL
CREATE TABLE [crm].[scaffold_service_audit] (
    [audit_id] nvarchar(450) NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [item_id] nvarchar(max) NOT NULL,
    [action] nvarchar(max) NOT NULL,
    [payload] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_scaffold_service_audit] PRIMARY KEY ([audit_id])
);

IF OBJECT_ID(N'crm.scaffold_service_records', 'U') IS NULL
CREATE TABLE [crm].[scaffold_service_records] (
    [service_name] nvarchar(450) NOT NULL,
    [item_id] nvarchar(450) NOT NULL,
    [payload] nvarchar(max) NOT NULL,
    [tenant_id] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_scaffold_service_records] PRIMARY KEY ([service_name], [item_id])
);

IF OBJECT_ID(N'entities.__ef_migrations_history', 'U') IS NULL
CREATE TABLE [entities].[__ef_migrations_history] (
    [migration_id] nvarchar(150) NOT NULL,
    [product_version] nvarchar(64) NOT NULL,
    [applied_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK___ef_migrations_history] PRIMARY KEY ([migration_id])
);

IF OBJECT_ID(N'card_issuance.card_issuance_audit_events', 'U') IS NULL
CREATE TABLE [card_issuance].[card_issuance_audit_events] (
    [id] bigint NOT NULL,
    [event_id] nvarchar(100) NOT NULL,
    [event_type] nvarchar(100) NOT NULL,
    [subject_type] nvarchar(50) NOT NULL,
    [subject_id] nvarchar(100) NOT NULL,
    [correlation_id] uniqueidentifier NULL,
    [actor_id] nvarchar(100) NULL,
    [actor_type] nvarchar(50) NULL,
    [program_code] nvarchar(100) NULL,
    [vault_id] nvarchar(100) NULL,
    [issued_card_id] bigint NULL,
    [payload_json] nvarchar(max) NULL,
    [previous_state_json] nvarchar(max) NULL,
    [new_state_json] nvarchar(max) NULL,
    [risk_factors_json] nvarchar(max) NULL,
    [compliance_flags_json] nvarchar(max) NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [idempotency_key] nvarchar(100) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_card_issuance_audit_events] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'card_issuance.issued_cards', 'U') IS NULL
CREATE TABLE [card_issuance].[issued_cards] (
    [id] bigint NOT NULL,
    [external_card_id] uniqueidentifier NOT NULL,
    [program_code] nvarchar(100) NOT NULL,
    [processor_card_ref] nvarchar(200) NULL,
    [masked_pan] nvarchar(19) NULL,
    [expiry_mmyy] nvarchar(4) NULL,
    [scheme] nvarchar(50) NOT NULL,
    [product_tier] nvarchar(50) NOT NULL,
    [card_type] nvarchar(50) NOT NULL,
    [lifecycle_status] nvarchar(50) NOT NULL,
    [activation_status] nvarchar(50) NOT NULL,
    [cvv_status] nvarchar(50) NOT NULL,
    [pin_status] nvarchar(50) NOT NULL,
    [mirror_group_id] uniqueidentifier NULL,
    [cardholder_kore_id] nvarchar(100) NULL,
    [cardholder_name] nvarchar(200) NULL,
    [card_stock_item_id] bigint NULL,
    [limits_profile_id] bigint NULL,
    [replacement_for_card_id] bigint NULL,
    [replacement_reason] nvarchar(500) NULL,
    [activated_at] datetime2(6) NULL,
    [suspended_at] datetime2(6) NULL,
    [suspension_reason] nvarchar(500) NULL,
    [closed_at] datetime2(6) NULL,
    [closure_reason] nvarchar(500) NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_issued_cards] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'card_issuance.limits_profiles', 'U') IS NULL
CREATE TABLE [card_issuance].[limits_profiles] (
    [id] bigint NOT NULL,
    [profile_name] nvarchar(100) NOT NULL,
    [program_code] nvarchar(100) NOT NULL,
    [is_default] bit NOT NULL,
    [is_active] bit NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [daily_limit] decimal(18,2) NOT NULL,
    [per_transaction_limit] decimal(18,2) NOT NULL,
    [weekly_limit] decimal(18,2) NULL,
    [monthly_limit] decimal(18,2) NULL,
    [annual_limit] decimal(18,2) NULL,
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
    [lick_signature_hash] nvarchar(128) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_limits_profiles] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'card_issuance.vault_instrument_bindings', 'U') IS NULL
CREATE TABLE [card_issuance].[vault_instrument_bindings] (
    [id] bigint NOT NULL,
    [vault_id] nvarchar(100) NOT NULL,
    [instrument_type] nvarchar(50) NOT NULL,
    [issued_card_id] bigint NOT NULL,
    [binding_state] nvarchar(50) NOT NULL,
    [spending_state] nvarchar(50) NOT NULL,
    [limits_profile_id] bigint NULL,
    [liquidity_direction] nvarchar(50) NOT NULL,
    [kore_id] nvarchar(100) NULL,
    [auto_topup_enabled] bit NOT NULL,
    [auto_topup_threshold] decimal(18,2) NULL,
    [auto_topup_amount] decimal(18,2) NULL,
    [auto_topup_source_vault_id] nvarchar(100) NULL,
    [proposed_at] datetime2(6) NULL,
    [pending_activation_at] datetime2(6) NULL,
    [activated_at] datetime2(6) NULL,
    [frozen_at] datetime2(6) NULL,
    [freeze_reason] nvarchar(500) NULL,
    [unbound_at] datetime2(6) NULL,
    [unbind_reason] nvarchar(500) NULL,
    [lick_signature_hash] nvarchar(128) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_vault_instrument_bindings] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'executor_persistence.artifacts', 'U') IS NULL
CREATE TABLE [executor_persistence].[artifacts] (
    [tenant_id] uniqueidentifier NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [name] nvarchar(450) NOT NULL,
    [content_sha256] nvarchar(max) NOT NULL,
    [content] varbinary(max) NOT NULL,
    [recorded_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_artifacts] PRIMARY KEY ([tenant_id], [correlation_id], [name])
);

IF OBJECT_ID(N'executor_persistence.migrations', 'U') IS NULL
CREATE TABLE [executor_persistence].[migrations] (
    [migration_id] nvarchar(450) NOT NULL,
    [sha256] nvarchar(max) NOT NULL,
    [applied_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_migrations] PRIMARY KEY ([migration_id])
);

IF OBJECT_ID(N'executor_persistence.operation_claims', 'U') IS NULL
CREATE TABLE [executor_persistence].[operation_claims] (
    [tenant_id] uniqueidentifier NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [runbook_id] nvarchar(450) NOT NULL,
    [reference_sha256] nvarchar(450) NOT NULL,
    [idempotency_id] uniqueidentifier NOT NULL,
    [payload_sha256] nvarchar(max) NOT NULL,
    [binding_sha256] nvarchar(max) NOT NULL,
    [recorded_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_operation_claims] PRIMARY KEY ([tenant_id], [runbook_id], [reference_sha256])
);

IF OBJECT_ID(N'executor_persistence.runs', 'U') IS NULL
CREATE TABLE [executor_persistence].[runs] (
    [tenant_id] uniqueidentifier NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [runbook_id] nvarchar(max) NOT NULL,
    [idempotency_key_sha256] nvarchar(max) NOT NULL,
    [parameters_sha256] nvarchar(max) NOT NULL,
    [authority_id] nvarchar(max) NOT NULL,
    [acceptance_receipt] nvarchar(max) NOT NULL,
    [phase] nvarchar(max) NOT NULL,
    [result] nvarchar(max) NULL,
    [result_sha256] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [recorded_at] datetime2(6) NULL,
    CONSTRAINT [PK_runs] PRIMARY KEY ([tenant_id], [correlation_id])
);

IF OBJECT_ID(N'executor_persistence.schema_version', 'U') IS NULL
CREATE TABLE [executor_persistence].[schema_version] (
    [singleton] bit NOT NULL,
    [version] int NOT NULL,
    CONSTRAINT [PK_schema_version] PRIMARY KEY ([singleton])
);

IF OBJECT_ID(N'fabric_migration.receipts', 'U') IS NULL
CREATE TABLE [fabric_migration].[receipts] (
    [migration_id] nvarchar(450) NOT NULL,
    [parameters_sha256] nchar(64) NOT NULL,
    [receipt] nvarchar(max) NOT NULL,
    [recorded_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_receipts] PRIMARY KEY ([migration_id])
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

IF OBJECT_ID(N'genesis_audit.genesis_audit_entries', 'U') IS NULL
CREATE TABLE [genesis_audit].[genesis_audit_entries] (
    [id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [section] nvarchar(64) NOT NULL,
    [action] nvarchar(256) NOT NULL,
    [entity_type] nvarchar(256) NOT NULL,
    [entity_id] uniqueidentifier NULL,
    [entity_reference] nvarchar(512) NULL,
    [is_successful] bit NOT NULL,
    [detail_json] nvarchar(max) NULL,
    [correlation_id] nvarchar(128) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    CONSTRAINT [PK_genesis_audit_entries] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_core.genesis_runs', 'U') IS NULL
CREATE TABLE [genesis_core].[genesis_runs] (
    [id] uniqueidentifier NOT NULL,
    [run_label] nvarchar(512) NOT NULL,
    [status] nvarchar(64) NOT NULL,
    [total_sections] int NOT NULL,
    [completed_sections] int NOT NULL,
    [failed_sections] int NOT NULL,
    [started_at] datetime2(6) NOT NULL,
    [completed_at] datetime2(6) NULL,
    [summary_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_genesis_runs] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_core.genesis_section_results', 'U') IS NULL
CREATE TABLE [genesis_core].[genesis_section_results] (
    [id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [section] nvarchar(64) NOT NULL,
    [status] nvarchar(32) NOT NULL,
    [entities_created] int NOT NULL,
    [entities_updated] int NOT NULL,
    [error_count] int NOT NULL,
    [started_at] datetime2(6) NOT NULL,
    [completed_at] datetime2(6) NULL,
    [detail_json] nvarchar(max) NULL,
    [error_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_genesis_section_results] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_finalization.account_records', 'U') IS NULL
CREATE TABLE [genesis_finalization].[account_records] (
    [id] uniqueidentifier NOT NULL,
    [institution_id] uniqueidentifier NOT NULL,
    [account_class] nvarchar(64) NOT NULL,
    [currency] nvarchar(16) NOT NULL,
    [account_label] nvarchar(256) NOT NULL,
    [account_number] nvarchar(128) NULL,
    [is_account_number_registered] bit NOT NULL,
    [signatory_id] uniqueidentifier NULL,
    [treasury_profile_id] uniqueidentifier NULL,
    [vault_id] uniqueidentifier NULL,
    [corridor_id] uniqueidentifier NULL,
    [is_active] bit NOT NULL,
    [restrictions_json] nvarchar(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_account_records] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_finalization.corridor_records', 'U') IS NULL
CREATE TABLE [genesis_finalization].[corridor_records] (
    [id] uniqueidentifier NOT NULL,
    [institution_id] uniqueidentifier NOT NULL,
    [correspondent] nvarchar(64) NOT NULL,
    [corridor_name] nvarchar(256) NOT NULL,
    [is_active] bit NOT NULL,
    [is_bidirectional] bit NOT NULL,
    [supported_rails_json] nvarchar(max) NULL,
    [currency_routes_json] nvarchar(max) NULL,
    [settlement_rules_json] nvarchar(max) NULL,
    [compliance_profile_json] nvarchar(max) NULL,
    [operating_windows_json] nvarchar(max) NULL,
    [account_mappings_json] nvarchar(max) NULL,
    [toggle_exists] bit NOT NULL,
    [activation_prerequisites_met] bit NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_corridor_records] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_finalization.institution_records', 'U') IS NULL
CREATE TABLE [genesis_finalization].[institution_records] (
    [id] uniqueidentifier NOT NULL,
    [institution_name] nvarchar(256) NOT NULL,
    [country] nvarchar(128) NOT NULL,
    [type] nvarchar(64) NOT NULL,
    [registered_in_governance] bit NOT NULL,
    [registered_in_treasury] bit NOT NULL,
    [registered_in_vault] bit NOT NULL,
    [registered_in_router] bit NOT NULL,
    [registered_in_ledger] bit NOT NULL,
    [registered_in_compliance] bit NOT NULL,
    [registered_in_pulse] bit NOT NULL,
    [is_active] bit NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_institution_records] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_finalization.liquidity_routes', 'U') IS NULL
CREATE TABLE [genesis_finalization].[liquidity_routes] (
    [id] uniqueidentifier NOT NULL,
    [institution_id] uniqueidentifier NOT NULL,
    [direction] nvarchar(64) NOT NULL,
    [route_name] nvarchar(256) NOT NULL,
    [is_active] bit NOT NULL,
    [liquidity_bands_json] nvarchar(max) NULL,
    [reserve_protection_json] nvarchar(max) NULL,
    [exposure_caps_json] nvarchar(max) NULL,
    [currency_preferences_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_liquidity_routes] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_finalization.signatory_records', 'U') IS NULL
CREATE TABLE [genesis_finalization].[signatory_records] (
    [id] uniqueidentifier NOT NULL,
    [institution_id] uniqueidentifier NOT NULL,
    [full_name] nvarchar(256) NOT NULL,
    [role] nvarchar(256) NOT NULL,
    [is_sole_signatory] bit NOT NULL,
    [is_active] bit NOT NULL,
    [expires_at] datetime2(6) NULL,
    [mandate_document_ref] nvarchar(256) NULL,
    [specimen_signature_ref] nvarchar(256) NULL,
    [authority_scopes_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_signatory_records] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_finalization.toggle_records', 'U') IS NULL
CREATE TABLE [genesis_finalization].[toggle_records] (
    [id] uniqueidentifier NOT NULL,
    [institution_id] uniqueidentifier NOT NULL,
    [toggle_name] nvarchar(256) NOT NULL,
    [toggle_type] nvarchar(64) NOT NULL,
    [is_enabled] bit NOT NULL,
    [dependency_graph_json] nvarchar(max) NULL,
    [approval_path_json] nvarchar(max) NULL,
    [environment_scope] nvarchar(64) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_toggle_records] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_finalization.treasury_profiles', 'U') IS NULL
CREATE TABLE [genesis_finalization].[treasury_profiles] (
    [id] uniqueidentifier NOT NULL,
    [institution_id] uniqueidentifier NOT NULL,
    [treasury_name] nvarchar(256) NOT NULL,
    [is_root] bit NOT NULL,
    [parent_treasury_id] uniqueidentifier NULL,
    [desk] nvarchar(64) NULL,
    [is_active] bit NOT NULL,
    [rules_json] nvarchar(max) NULL,
    [account_mappings_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_treasury_profiles] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_finalization.vault_hydration_events', 'U') IS NULL
CREATE TABLE [genesis_finalization].[vault_hydration_events] (
    [id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [vault_id] uniqueidentifier NOT NULL,
    [vault_type] nvarchar(64) NOT NULL,
    [event_type] nvarchar(256) NOT NULL,
    [is_successful] bit NOT NULL,
    [detail_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_vault_hydration_events] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_finalization.vault_records', 'U') IS NULL
CREATE TABLE [genesis_finalization].[vault_records] (
    [id] uniqueidentifier NOT NULL,
    [institution_id] uniqueidentifier NOT NULL,
    [vault_type] nvarchar(64) NOT NULL,
    [vault_name] nvarchar(256) NOT NULL,
    [is_active] bit NOT NULL,
    [treasury_binding_id] uniqueidentifier NULL,
    [signatory_policy_id] uniqueidentifier NULL,
    [currency_buckets_json] nvarchar(max) NULL,
    [account_pairing_json] nvarchar(max) NULL,
    [routing_rules_json] nvarchar(max) NULL,
    [liquidity_thresholds_json] nvarchar(max) NULL,
    [reserve_buffers_json] nvarchar(max) NULL,
    [capabilities_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_vault_records] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_ledger.ledger_merge_jobs', 'U') IS NULL
CREATE TABLE [genesis_ledger].[ledger_merge_jobs] (
    [id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [ledger_type] nvarchar(64) NOT NULL,
    [status] nvarchar(64) NOT NULL,
    [duplicates_detected] int NOT NULL,
    [duplicates_resolved] int NOT NULL,
    [hierarchies_merged] int NOT NULL,
    [balances_reconciled] int NOT NULL,
    [started_at] datetime2(6) NOT NULL,
    [completed_at] datetime2(6) NULL,
    [merge_strategy_json] nvarchar(max) NULL,
    [result_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_ledger_merge_jobs] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_ledger.ledger_sync_events', 'U') IS NULL
CREATE TABLE [genesis_ledger].[ledger_sync_events] (
    [id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [ledger_type] nvarchar(64) NOT NULL,
    [status] nvarchar(64) NOT NULL,
    [checksum_value] nvarchar(128) NULL,
    [cross_node_parity_confirmed] bit NOT NULL,
    [started_at] datetime2(6) NOT NULL,
    [completed_at] datetime2(6) NULL,
    [detail_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_ledger_sync_events] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_remediation.payment_remediation_tasks', 'U') IS NULL
CREATE TABLE [genesis_remediation].[payment_remediation_tasks] (
    [id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [anomaly_type] nvarchar(64) NOT NULL,
    [status] nvarchar(64) NOT NULL,
    [description] nvarchar(2048) NOT NULL,
    [affected_entity_ref] nvarchar(256) NULL,
    [recommended_action] nvarchar(1024) NULL,
    [resolved_at] datetime2(6) NULL,
    [resolution_notes] nvarchar(2048) NULL,
    [detail_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_payment_remediation_tasks] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_reports.genesis_reports', 'U') IS NULL
CREATE TABLE [genesis_reports].[genesis_reports] (
    [id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [report_type] nvarchar(128) NOT NULL,
    [title] nvarchar(512) NOT NULL,
    [readiness_state] nvarchar(64) NOT NULL,
    [generated_at] datetime2(6) NOT NULL,
    [content_json] nvarchar(max) NOT NULL,
    [content_csv] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_genesis_reports] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_topology.topology_graph_entries', 'U') IS NULL
CREATE TABLE [genesis_topology].[topology_graph_entries] (
    [id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [graph_type] nvarchar(64) NOT NULL,
    [node_name] nvarchar(256) NOT NULL,
    [node_type] nvarchar(128) NOT NULL,
    [node_entity_id] uniqueidentifier NULL,
    [parent_node_name] nvarchar(256) NULL,
    [parent_entity_id] uniqueidentifier NULL,
    [is_registered] bit NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_topology_graph_entries] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'globalpipelines.cycle_state', 'U') IS NULL
CREATE TABLE [globalpipelines].[cycle_state] (
    [correlation_id] uniqueidentifier NOT NULL,
    [causation_id] uniqueidentifier NOT NULL,
    [cycle_number] bigint NOT NULL,
    [status_json] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_cycle_state] PRIMARY KEY ([correlation_id])
);

IF OBJECT_ID(N'kore_control.autonomy_latch', 'U') IS NULL
CREATE TABLE [kore_control].[autonomy_latch] (
    [id] smallint NOT NULL,
    [state] nvarchar(max) NOT NULL,
    [changed_at_utc] datetime2(6) NOT NULL,
    [changed_by] nvarchar(max) NOT NULL,
    [reason] nvarchar(max) NULL,
    CONSTRAINT [PK_autonomy_latch] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'kore_control.settlement_supersession', 'U') IS NULL
CREATE TABLE [kore_control].[settlement_supersession] (
    [duplicate_id] uniqueidentifier NOT NULL,
    [authoritative_id] uniqueidentifier NOT NULL,
    [uetr] nvarchar(max) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [amount] decimal(38,18) NOT NULL,
    [reason] nvarchar(max) NOT NULL,
    [recorded_at_utc] datetime2(6) NOT NULL,
    [recorded_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_settlement_supersession] PRIMARY KEY ([duplicate_id])
);

IF OBJECT_ID(N'ledger.account_balances', 'U') IS NULL
CREATE TABLE [ledger].[account_balances] (
    [id] uniqueidentifier NOT NULL,
    [account_id] nvarchar(100) NOT NULL,
    [balance_date] date NOT NULL,
    [opening_balance_cents] bigint NOT NULL,
    [closing_balance_cents] bigint NOT NULL,
    [total_credits_cents] bigint NOT NULL,
    [total_debits_cents] bigint NOT NULL,
    [transaction_count] int NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_account_balances] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'ledger.genesis_anchors', 'U') IS NULL
CREATE TABLE [ledger].[genesis_anchors] (
    [id] uniqueidentifier NOT NULL,
    [anchor_id] nvarchar(100) NOT NULL,
    [anchor_type] nvarchar(50) NOT NULL,
    [anchor_hash] nvarchar(128) NOT NULL,
    [previous_anchor_hash] nvarchar(128) NULL,
    [genesis_timestamp] datetime2(6) NOT NULL,
    [genesis_block] bigint NOT NULL,
    [genesis_sequence] bigint NOT NULL,
    [signature_algorithm] nvarchar(50) NOT NULL,
    [signature] nvarchar(512) NOT NULL,
    [signer_identity] nvarchar(255) NOT NULL,
    [signer_public_key_hash] nvarchar(128) NOT NULL,
    [payload_type] nvarchar(100) NOT NULL,
    [payload_hash] nvarchar(128) NOT NULL,
    [payload_json] nvarchar(max) NULL,
    [vault_id] nvarchar(34) NULL,
    [kore_id] nvarchar(100) NULL,
    [transaction_id] nvarchar(100) NULL,
    [blockchain_network] nvarchar(50) NULL,
    [blockchain_tx_hash] nvarchar(128) NULL,
    [blockchain_block_number] bigint NULL,
    [blockchain_confirmations] int NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_genesis_anchors] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'ledger.ledger_entries', 'U') IS NULL
CREATE TABLE [ledger].[ledger_entries] (
    [id] uniqueidentifier NOT NULL,
    [entry_id] nvarchar(100) NOT NULL,
    [account_id] nvarchar(100) NOT NULL,
    [entry_type] nvarchar(50) NOT NULL,
    [amount_cents] bigint NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [balance_after_cents] bigint NOT NULL,
    [description] nvarchar(500) NULL,
    [reference_id] nvarchar(100) NULL,
    [transaction_id] nvarchar(100) NULL,
    [vault_id] nvarchar(64) NULL,
    [kore_id] nvarchar(100) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_ledger_entries] PRIMARY KEY ([id])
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
    [settlement_status] nvarchar(30) NULL,
    CONSTRAINT [PK_transactions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ops.bank_profile', 'U') IS NULL
CREATE TABLE [ops].[bank_profile] (
    [Id] uniqueidentifier NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [BankName] nvarchar(200) NOT NULL,
    [SwiftBic] nvarchar(11) NULL,
    [CountryCode] nvarchar(3) NOT NULL,
    [FeedType] nvarchar(50) NOT NULL,
    [FeedSource] nvarchar(50) NOT NULL,
    [FeedEndpoint] nvarchar(500) NULL,
    [FeedCredentialsKeyVaultRef] nvarchar(200) NULL,
    [FeedPollingIntervalMinutes] int NOT NULL,
    [FeedTimezone] nvarchar(50) NOT NULL,
    [IsActive] bit NOT NULL,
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
    [CircuitBreakerState] nvarchar(20) NOT NULL,
    [CircuitBreakerFailureCount] int NOT NULL,
    [CircuitBreakerLastFailureAt] datetime2(6) NULL,
    [MaxTransactionAmount] decimal(18,4) NULL,
    [DailyLimit] decimal(18,4) NULL,
    [SupportedCurrenciesJson] nvarchar(max) NULL,
    [NotificationChannelsJson] nvarchar(max) NULL,
    [ContactEmail] nvarchar(200) NULL,
    [ContactPhone] nvarchar(50) NULL,
    [OperationsHoursJson] nvarchar(max) NULL,
    [HolidayCalendarJson] nvarchar(max) NULL,
    [MetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedAt] datetime2(6) NULL,
    [UpdatedBy] nvarchar(100) NULL,
    [RowVersion] varbinary(max) NULL,
    CONSTRAINT [PK_bank_profile] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ops.sentinel_rule', 'U') IS NULL
CREATE TABLE [ops].[sentinel_rule] (
    [Id] uniqueidentifier NOT NULL,
    [RuleCode] nvarchar(100) NOT NULL,
    [RuleName] nvarchar(200) NOT NULL,
    [Description] nvarchar(max) NULL,
    [RuleCategory] nvarchar(50) NOT NULL,
    [RuleType] nvarchar(50) NOT NULL,
    [TriggerEventTypesJson] nvarchar(max) NULL,
    [ConditionExpression] nvarchar(max) NULL,
    [ConditionParametersJson] nvarchar(max) NULL,
    [ActionType] nvarchar(50) NOT NULL,
    [ActionParametersJson] nvarchar(max) NULL,
    [BankCodesJson] nvarchar(max) NULL,
    [ProviderIdsJson] nvarchar(max) NULL,
    [CurrenciesJson] nvarchar(max) NULL,
    [MinAmount] decimal(18,4) NULL,
    [MaxAmount] decimal(18,4) NULL,
    [RequiresApproval] bit NOT NULL,
    [ApprovalRolesJson] nvarchar(max) NULL,
    [NotificationChannelsJson] nvarchar(max) NULL,
    [IsEnabled] bit NOT NULL,
    [Priority] int NOT NULL,
    [EffectiveFrom] datetime2(6) NULL,
    [EffectiveUntil] datetime2(6) NULL,
    [MetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    [UpdatedAt] datetime2(6) NULL,
    [UpdatedBy] nvarchar(100) NULL,
    [RowVersion] varbinary(max) NULL,
    CONSTRAINT [PK_sentinel_rule] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ops.txn_state', 'U') IS NULL
CREATE TABLE [ops].[txn_state] (
    [Id] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(50) NOT NULL,
    [CorrelationId] nvarchar(100) NULL,
    [CurrentState] nvarchar(50) NOT NULL,
    [PreviousState] nvarchar(50) NULL,
    [TransactionId] nvarchar(100) NULL,
    [ProviderId] nvarchar(50) NULL,
    [BankCode] nvarchar(20) NULL,
    [Uetr] nvarchar(50) NULL,
    [BeneficiaryId] nvarchar(100) NULL,
    [SourceVaultId] nvarchar(50) NULL,
    [TargetVaultId] nvarchar(50) NULL,
    [Amount] decimal(18,4) NULL,
    [Currency] nvarchar(10) NULL,
    [CaseId] nvarchar(100) NULL,
    [FreezeId] nvarchar(100) NULL,
    [SlaBreached] bit NOT NULL,
    [SlaDeadlineUtc] datetime2(6) NULL,
    [EscalationLevel] int NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    [RowVersion] varbinary(max) NULL,
    CONSTRAINT [PK_txn_state] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'ops.txn_state_history', 'U') IS NULL
CREATE TABLE [ops].[txn_state_history] (
    [Id] uniqueidentifier NOT NULL,
    [TxnStateId] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(50) NOT NULL,
    [CorrelationId] nvarchar(100) NULL,
    [FromState] nvarchar(50) NOT NULL,
    [ToState] nvarchar(50) NOT NULL,
    [TriggerEventType] nvarchar(100) NULL,
    [TriggerEventId] nvarchar(100) NULL,
    [TransitionAt] datetime2(6) NOT NULL,
    [IsValidTransition] bit NOT NULL,
    [RejectionReason] nvarchar(max) NULL,
    [RuleId] uniqueidentifier NULL,
    [ActorId] nvarchar(100) NULL,
    [ActorType] nvarchar(50) NULL,
    [SnapshotJson] nvarchar(max) NULL,
    [MetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_txn_state_history] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'payments_sa.clearing_confirmations', 'U') IS NULL
CREATE TABLE [payments_sa].[clearing_confirmations] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [clearing_rail] nvarchar(32) NOT NULL,
    [confirmation_reference] nvarchar(256) NOT NULL,
    [bankserv_action_code] nvarchar(16) NULL,
    [swift_ack_nak] nvarchar(16) NULL,
    [confirmation_timestamp] datetime2(6) NOT NULL,
    [payload] nvarchar(max) NOT NULL,
    [response_code] nvarchar(16) NULL,
    [response_message] nvarchar(512) NULL,
    [is_successful] bit NOT NULL,
    [settlement_cycle_id] nvarchar(64) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_clearing_confirmations] PRIMARY KEY ([id])
);

-- WO-2026-1004 DDL AUTHORITY (owner decision 2026-10-05): payments_sa
-- tables modeled by PaymentsSADbContext via KoreNet.Persistence.SqlServer —
-- idempotency_keys and outbox_messages below — are EF-migration-authoritative.
-- These existence-guarded CREATEs remain as first-deploy backstop only; keep
-- names/columns/indexes in sync with
-- src/KoreNet.Persistence.SqlServer/Configuration/{IdempotencyRecord,OutboxMessage}Configuration.cs.
-- executor_persistence.* has no EF entity (raw-SQL consumers only) — this
-- script remains its sole DDL authority.
IF OBJECT_ID(N'payments_sa.idempotency_keys', 'U') IS NULL
CREATE TABLE [payments_sa].[idempotency_keys] (
    [id] uniqueidentifier NOT NULL,
    [message_id] nvarchar(256) NOT NULL,
    [business_key] nvarchar(512) NULL,
    [consumer_name] nvarchar(256) NOT NULL,
    [processed_at] datetime2(6) NOT NULL,
    [expires_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_idempotency_keys] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'payments_sa.outbox_messages', 'U') IS NULL
CREATE TABLE [payments_sa].[outbox_messages] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [event_type] nvarchar(256) NOT NULL,
    [topic] nvarchar(256) NOT NULL,
    [payload] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(128) NULL,
    [kore_id] nvarchar(128) NULL,
    [idempotency_key] nvarchar(256) NULL,
    [created_at] datetime2(6) NOT NULL,
    [dispatched_at] datetime2(6) NULL,
    [failed_at] datetime2(6) NULL,
    [status] nvarchar(32) NOT NULL,
    [retry_count] int NULL,
    [error_message] nvarchar(2048) NULL,
    CONSTRAINT [PK_outbox_messages] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'payments_sa.transactions', 'U') IS NULL
CREATE TABLE [payments_sa].[transactions] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [kore_id] nvarchar(64) NOT NULL,
    [uetr] nvarchar(64) NULL,
    [external_reference] nvarchar(256) NULL,
    [transaction_type] nvarchar(32) NOT NULL,
    [status] nvarchar(32) NOT NULL,
    [visibility_state] nvarchar(32) NOT NULL,
    [hold_state] nvarchar(32) NOT NULL,
    [amount] decimal(19,4) NOT NULL,
    [currency] nvarchar(3) NOT NULL,
    [settlement_amount] decimal(19,4) NULL,
    [settlement_currency] nvarchar(3) NULL,
    [debtor_account_number] nvarchar(64) NULL,
    [debtor_branch_code] nvarchar(16) NULL,
    [debtor_bank_name] nvarchar(128) NULL,
    [debtor_account_holder] nvarchar(256) NULL,
    [creditor_account_number] nvarchar(64) NULL,
    [creditor_branch_code] nvarchar(16) NULL,
    [creditor_bank_name] nvarchar(128) NULL,
    [creditor_account_holder] nvarchar(256) NULL,
    [creditor_swift_bic] nvarchar(11) NULL,
    [clearing_rail] nvarchar(32) NOT NULL,
    [remittance_information] nvarchar(1024) NULL,
    [instruction_id] nvarchar(64) NULL,
    [end_to_end_id] nvarchar(64) NULL,
    [value_date] datetime2(6) NULL,
    [settlement_date] datetime2(6) NULL,
    [clearing_timestamp] datetime2(6) NULL,
    [settlement_reference] nvarchar(256) NULL,
    [bankserv_transaction_code] nvarchar(32) NULL,
    [escalation_tier] int NULL,
    [escalation_reason] nvarchar(1024) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    [uip] nvarchar(64) NULL,
    [settlement_status] nvarchar(30) NULL,
    CONSTRAINT [PK_transactions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'payments_sa.visibility_state_log', 'U') IS NULL
CREATE TABLE [payments_sa].[visibility_state_log] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [previous_state] nvarchar(32) NOT NULL,
    [new_state] nvarchar(32) NOT NULL,
    [reason] nvarchar(1024) NULL,
    [actor] nvarchar(256) NULL,
    [correlation_id] nvarchar(128) NULL,
    [trigger_source] nvarchar(256) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    CONSTRAINT [PK_visibility_state_log] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.BankAccountPairings', 'U') IS NULL
CREATE TABLE [fabric].[BankAccountPairings] (
    [Id] nvarchar(34) NOT NULL,
    [VaultId] nvarchar(34) NOT NULL,
    [BankName] nvarchar(255) NOT NULL,
    [SwiftCode] nvarchar(50) NULL,
    [RoutingNumber] nvarchar(50) NULL,
    [IBAN] nvarchar(50) NULL,
    [AccountNumber] nvarchar(50) NULL,
    [AuthorizedSigners] nvarchar(max) NULL,
    [Jurisdiction] nvarchar(50) NULL,
    [IsActive] bit NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [LastModified] datetime2(6) NOT NULL,
    [IsGlobalCollateralAccount] bit NULL,
    [IsNostroAccount] bit NULL,
    [IsInfinityAccount] bit NULL,
    [CollateralAccountType] nvarchar(100) NULL,
    [NostroAccountReference] nvarchar(100) NULL,
    [EscrowEnabled] bit NULL,
    [LedgerSyncEnabled] bit NULL,
    [STPEnabled] bit NULL,
    [MoneyCreationEnabled] bit NULL,
    [GoldCertificatesEnabled] bit NULL,
    [IsClientFacing] bit NOT NULL,
    CONSTRAINT [PK_BankAccountPairings] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.BankConsents', 'U') IS NULL
CREATE TABLE [fabric].[BankConsents] (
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

IF OBJECT_ID(N'fabric.BlackscreenAttestations', 'U') IS NULL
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
    [GeneratedAt] datetime2(6) NOT NULL,
    [RegisteredAt] datetime2(6) NOT NULL,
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

IF OBJECT_ID(N'fabric.CardIssuerRegistrations', 'U') IS NULL
CREATE TABLE [fabric].[CardIssuerRegistrations] (
    [Id] nvarchar(255) NOT NULL,
    [CardId] nvarchar(255) NOT NULL,
    [IssuerName] nvarchar(100) NOT NULL,
    [Network] nvarchar(50) NOT NULL,
    [RegistrationStatus] nvarchar(50) NOT NULL,
    [LickSignature] nvarchar(255) NULL,
    [VaultId] nvarchar(255) NULL,
    [RegisteredAt] datetime2(6) NOT NULL,
    [AuditTrail] nvarchar(max) NULL,
    CONSTRAINT [PK_CardIssuerRegistrations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.CardNetworkRegistrations', 'U') IS NULL
CREATE TABLE [fabric].[CardNetworkRegistrations] (
    [Id] nvarchar(255) NOT NULL,
    [CardId] nvarchar(255) NOT NULL,
    [Network] nvarchar(50) NOT NULL,
    [RegistrationStatus] nvarchar(50) NOT NULL,
    [NetworkRegistrationId] nvarchar(255) NULL,
    [Pan] nvarchar(255) NULL,
    [ExpiryDate] nvarchar(10) NULL,
    [SecurityLevel] nvarchar(100) NULL,
    [ProcessingSteps] nvarchar(max) NULL,
    [LickSignature] nvarchar(255) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NULL,
    [AuditTrail] nvarchar(max) NULL,
    CONSTRAINT [PK_CardNetworkRegistrations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.CardRecords', 'U') IS NULL
CREATE TABLE [fabric].[CardRecords] (
    [Id] nvarchar(34) NOT NULL,
    [CardNumberHash] nvarchar(255) NULL,
    [VaultId] nvarchar(34) NULL,
    [CardType] nvarchar(50) NULL,
    [CardBrand] nvarchar(50) NULL,
    [LastFourDigits] nvarchar(4) NULL,
    [ExpiryMonth] int NULL,
    [ExpiryYear] int NULL,
    [CardholderName] nvarchar(255) NULL,
    [Status] nvarchar(50) NULL,
    [DailyLimit] decimal(18,2) NULL,
    [MonthlyLimit] decimal(18,2) NULL,
    [Currency] nvarchar(10) NULL,
    [IsVirtual] bit NULL,
    [CreatedAt] datetime2(6) NULL,
    [UpdatedAt] datetime2(6) NULL,
    [ActivatedAt] datetime2(6) NULL,
    [BlockedAt] datetime2(6) NULL,
    [CardholderEmail] nvarchar(255) NULL,
    [CardholderPhone] nvarchar(50) NULL,
    [ThreeDSecureEnabled] bit NULL,
    [ThreeDSecureEnrollmentId] nvarchar(255) NULL,
    [FundingSourceRegistrationId] nvarchar(255) NULL,
    CONSTRAINT [PK_CardRecords] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.CardTransactions', 'U') IS NULL
CREATE TABLE [fabric].[CardTransactions] (
    [Id] nvarchar(34) NOT NULL,
    [CardId] nvarchar(34) NOT NULL,
    [VaultId] nvarchar(34) NULL,
    [TransactionType] nvarchar(20) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [SettlementType] nvarchar(20) NULL,
    [SettlementId] nvarchar(34) NULL,
    [SettlementStatus] nvarchar(20) NULL,
    [Reference] nvarchar(255) NULL,
    [TransactionStatus] nvarchar(20) NOT NULL,
    [AmlCheckPassed] bit NULL,
    [SanctionsCheckPassed] bit NULL,
    [KycVerificationPassed] bit NULL,
    [BlockchainAnchorHash] nvarchar(255) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [SettledAt] datetime2(6) NULL,
    [AuditTrail] nvarchar(max) NULL,
    CONSTRAINT [PK_CardTransactions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.CardVaultPairings', 'U') IS NULL
CREATE TABLE [fabric].[CardVaultPairings] (
    [Id] uniqueidentifier NOT NULL,
    [CardId] nvarchar(34) NOT NULL,
    [VaultId] nvarchar(34) NOT NULL,
    [PairingType] nvarchar(50) NULL,
    [Status] nvarchar(50) NULL,
    [CreatedAt] datetime2(6) NULL,
    [UpdatedAt] datetime2(6) NULL,
    CONSTRAINT [PK_CardVaultPairings] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'escrow.EscrowSettlements', 'U') IS NULL
CREATE TABLE [escrow].[EscrowSettlements] (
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
    [ErrorMessage] nvarchar(max) NULL,
    [InitiatedAt] datetime2(6) NOT NULL,
    [CompletedAt] datetime2(6) NULL,
    [VaultDebitSucceeded] bit NOT NULL,
    [SwiftDispatchSucceeded] bit NOT NULL,
    [BankCreditConfirmed] bit NOT NULL,
    [TreasurySignerName] nvarchar(max) NULL,
    [TreasurySignature] nvarchar(max) NULL,
    [TreasurySignedAt] datetime2(6) NULL,
    [LegalSignerName] nvarchar(max) NULL,
    [LegalSignature] nvarchar(max) NULL,
    [LegalSignedAt] datetime2(6) NULL,
    [ComprehensivePdfPath] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_EscrowSettlements] PRIMARY KEY ([EscrowId])
);

IF OBJECT_ID(N'fabric.FundingSourceConfigs', 'U') IS NULL
CREATE TABLE [fabric].[FundingSourceConfigs] (
    [Id] nvarchar(64) NOT NULL,
    [PairingId] nvarchar(64) NOT NULL,
    [VaultId] nvarchar(64) NOT NULL,
    [CardId] nvarchar(64) NOT NULL,
    [IsPrimary] bit NOT NULL,
    [AutoTopUpEnabled] bit NOT NULL,
    [AutoTopUpThreshold] float NULL,
    [AutoTopUpAmount] float NULL,
    [NoLimitTopUp] bit NOT NULL,
    [DailyTopUpLimit] float NULL,
    [MonthlyTopUpLimit] float NULL,
    [FundingPriority] int NOT NULL,
    [FundingMode] nvarchar(64) NOT NULL,
    [SettlementType] nvarchar(64) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [LastModified] datetime2(6) NOT NULL,
    [AuditTrail] nvarchar(max) NULL,
    CONSTRAINT [PK_FundingSourceConfigs] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.FundingSourceRegistrations', 'U') IS NULL
CREATE TABLE [fabric].[FundingSourceRegistrations] (
    [Id] nvarchar(255) NOT NULL,
    [CardId] nvarchar(255) NOT NULL,
    [VaultId] nvarchar(255) NOT NULL,
    [FundingSourceType] nvarchar(50) NOT NULL,
    [OwnerName] nvarchar(255) NOT NULL,
    [OwnerEmail] nvarchar(255) NOT NULL,
    [OwnerPhone] nvarchar(50) NOT NULL,
    [Network] nvarchar(50) NOT NULL,
    [Issuer] nvarchar(100) NOT NULL,
    [RegistrationStatus] nvarchar(50) NOT NULL,
    [ThreeDSecureEnrollmentId] nvarchar(255) NULL,
    [AutoApproved] bit NULL,
    [LickSignature] nvarchar(255) NULL,
    [RegisteredAt] datetime2(6) NOT NULL,
    [AuditTrail] nvarchar(max) NULL,
    CONSTRAINT [PK_FundingSourceRegistrations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.IssuerProcessorRegistrations', 'U') IS NULL
CREATE TABLE [fabric].[IssuerProcessorRegistrations] (
    [Id] nvarchar(255) NOT NULL,
    [CardId] nvarchar(255) NOT NULL,
    [Pan] nvarchar(255) NOT NULL,
    [PanHash] nvarchar(255) NOT NULL,
    [IssuerName] nvarchar(100) NOT NULL,
    [ProcessorName] nvarchar(100) NOT NULL,
    [Network] nvarchar(50) NOT NULL,
    [ProductTier] nvarchar(50) NOT NULL,
    [ProgramCode] nvarchar(100) NOT NULL,
    [RegistrationStatus] nvarchar(50) NOT NULL,
    [NetworkRegistrationId] nvarchar(255) NULL,
    [AuthorizationCallbackUrl] nvarchar(500) NULL,
    [ThreeDSecureEnabled] bit NULL,
    [ContactlessEnabled] bit NULL,
    [OnlineEnabled] bit NULL,
    [InternationalEnabled] bit NULL,
    [AtmEnabled] bit NULL,
    [AutoApproved] bit NULL,
    [LickSignature] nvarchar(255) NULL,
    [VaultId] nvarchar(255) NULL,
    [CardholderName] nvarchar(255) NULL,
    [ExpiryMonth] int NULL,
    [ExpiryYear] int NULL,
    [RegisteredAt] datetime2(6) NOT NULL,
    [AuditTrail] nvarchar(max) NULL,
    CONSTRAINT [PK_IssuerProcessorRegistrations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.KoreGuidRegistry', 'U') IS NULL
CREATE TABLE [fabric].[KoreGuidRegistry] (
    [DisplayId] nvarchar(34) NOT NULL,
    [FullGuid] uniqueidentifier NOT NULL,
    [EntityType] nvarchar(50) NULL,
    [CreatedAt] datetime2(6) NULL,
    CONSTRAINT [PK_KoreGuidRegistry] PRIMARY KEY ([DisplayId])
);

IF OBJECT_ID(N'fabric.LinkedBankAccounts', 'U') IS NULL
CREATE TABLE [fabric].[LinkedBankAccounts] (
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

IF OBJECT_ID(N'fabric.MastercardNetworkRouting', 'U') IS NULL
CREATE TABLE [fabric].[MastercardNetworkRouting] (
    [Id] nvarchar(255) NOT NULL,
    [CardId] nvarchar(255) NOT NULL,
    [Bin] nvarchar(10) NOT NULL,
    [IssuerProcessorId] nvarchar(255) NOT NULL,
    [AuthorizationEndpoint] nvarchar(500) NOT NULL,
    [SettlementEndpoint] nvarchar(500) NULL,
    [DisputeEndpoint] nvarchar(500) NULL,
    [RoutingStatus] nvarchar(50) NOT NULL,
    [RoutingPriority] int NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NULL,
    CONSTRAINT [PK_MastercardNetworkRouting] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.ShadowLedgerEntries', 'U') IS NULL
CREATE TABLE [fabric].[ShadowLedgerEntries] (
    [EntryId] nvarchar(50) NOT NULL,
    [KoreId] nvarchar(50) NOT NULL,
    [VaultId] nvarchar(100) NOT NULL,
    [EntryType] nvarchar(100) NOT NULL,
    [Amount] decimal(28,8) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [Direction] nvarchar(20) NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [PreviousEntryHash] nvarchar(128) NULL,
    [EntryHash] nvarchar(128) NOT NULL,
    [BalanceAfter] decimal(28,8) NOT NULL,
    CONSTRAINT [PK_ShadowLedgerEntries] PRIMARY KEY ([EntryId])
);

IF OBJECT_ID(N'fabric.StagedTransactions', 'U') IS NULL
CREATE TABLE [fabric].[StagedTransactions] (
    [Id] uniqueidentifier NOT NULL,
    [VaultId] nvarchar(128) NOT NULL,
    [Type] nvarchar(32) NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(16) NOT NULL,
    [State] int NOT NULL,
    [PreparedAt] datetime2(6) NOT NULL,
    [ExpiresAt] datetime2(6) NULL,
    [PreparedBy] nvarchar(128) NULL,
    [ApprovalsJson] nvarchar(max) NULL,
    [MetadataJson] nvarchar(max) NULL,
    [RowVersion] varbinary(max) NULL,
    CONSTRAINT [PK_StagedTransactions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.ThreeDSecureEnrollments', 'U') IS NULL
CREATE TABLE [fabric].[ThreeDSecureEnrollments] (
    [Id] nvarchar(255) NOT NULL,
    [CardId] nvarchar(255) NOT NULL,
    [Pan] nvarchar(255) NOT NULL,
    [CardholderName] nvarchar(255) NOT NULL,
    [CardholderEmail] nvarchar(255) NOT NULL,
    [CardholderPhone] nvarchar(50) NOT NULL,
    [EnrollmentStatus] nvarchar(50) NOT NULL,
    [AcsUrl] nvarchar(500) NULL,
    [DirectoryServerTransactionId] nvarchar(255) NULL,
    [ThreeDSecureVersion] nvarchar(10) NULL,
    [AuthenticationMethod] nvarchar(50) NULL,
    [DeviceChannel] nvarchar(50) NULL,
    [MessageCategory] nvarchar(50) NULL,
    [Network] nvarchar(50) NOT NULL,
    [Issuer] nvarchar(100) NOT NULL,
    [EnrolledAt] datetime2(6) NOT NULL,
    [LastAuthenticatedAt] datetime2(6) NULL,
    [AuditTrail] nvarchar(max) NULL,
    CONSTRAINT [PK_ThreeDSecureEnrollments] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.TreasuryRecipients', 'U') IS NULL
CREATE TABLE [fabric].[TreasuryRecipients] (
    [RecipientId] nvarchar(50) NOT NULL,
    [RecipientCode] nvarchar(50) NOT NULL,
    [RecipientType] nvarchar(100) NOT NULL,
    [Name] nvarchar(200) NOT NULL,
    [ExternalReference] nvarchar(200) NOT NULL,
    [Provider] nvarchar(100) NULL,
    [AccountIdentifier] nvarchar(200) NULL,
    [Notes] nvarchar(1000) NULL,
    [KycStatus] nvarchar(50) NULL,
    [Status] nvarchar(50) NULL,
    [Metadata] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NULL,
    [CreatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_TreasuryRecipients] PRIMARY KEY ([RecipientId])
);

IF OBJECT_ID(N'fabric.TreasuryReservations', 'U') IS NULL
CREATE TABLE [fabric].[TreasuryReservations] (
    [ReservationId] nvarchar(50) NOT NULL,
    [VaultId] nvarchar(50) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [Purpose] nvarchar(200) NULL,
    [Status] nvarchar(20) NULL,
    [ExpiresAt] datetime2(6) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [ReleasedAt] datetime2(6) NULL,
    [IdempotencyKey] nvarchar(300) NOT NULL,
    [RequestHash] nvarchar(128) NOT NULL,
    [CommittedAt] datetime2(6) NULL,
    [CorrelationId] nvarchar(100) NULL,
    [CompletedAt] datetime2(6) NULL,
    [Reference] nvarchar(100) NULL,
    [InitiatedBy] nvarchar(100) NULL,
    [ReservedAt] datetime2(6) NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_TreasuryReservations] PRIMARY KEY ([ReservationId])
);

IF OBJECT_ID(N'fabric.TreasuryTransfers', 'U') IS NULL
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
    [ErrorMessage] nvarchar(1000) NULL,
    [WebhookUrl] nvarchar(200) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [CompletedAt] datetime2(6) NULL,
    [InitiatedBy] nvarchar(100) NULL,
    [Uetr] nvarchar(36) NULL,
    [FailedAt] datetime2(6) NULL,
    [LastError] nvarchar(max) NULL,
    [AttemptCount] int NOT NULL,
    [ProcessingLeaseUntil] datetime2(6) NULL,
    [MovementStatus] nvarchar(20) NULL,
    CONSTRAINT [PK_TreasuryTransfers] PRIMARY KEY ([TransferId])
);

IF OBJECT_ID(N'fabric.TreasuryWhitelistedWallets', 'U') IS NULL
CREATE TABLE [fabric].[TreasuryWhitelistedWallets] (
    [Id] uniqueidentifier NOT NULL,
    [Address] nvarchar(64) NOT NULL,
    [Network] nvarchar(16) NOT NULL,
    [Label] nvarchar(256) NULL,
    [AddedByKoreId] nvarchar(64) NOT NULL,
    [AddedAt] datetime2(6) NOT NULL,
    [IsActive] bit NOT NULL,
    CONSTRAINT [PK_TreasuryWhitelistedWallets] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.ULLSnapshots', 'U') IS NULL
CREATE TABLE [fabric].[ULLSnapshots] (
    [Id] uniqueidentifier NOT NULL,
    [VaultId] nvarchar(100) NULL,
    [UllValue] decimal(38,18) NULL,
    [Aggregated] decimal(38,18) NULL,
    [SnapshotAt] datetime2(6) NULL,
    [Metadata] nvarchar(max) NULL,
    CONSTRAINT [PK_ULLSnapshots] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.UllBroadcasts', 'U') IS NULL
CREATE TABLE [fabric].[UllBroadcasts] (
    [Id] nvarchar(255) NOT NULL,
    [CardId] nvarchar(255) NOT NULL,
    [VaultId] nvarchar(255) NULL,
    [BroadcastType] nvarchar(100) NOT NULL,
    [LoadAmount] decimal(18,2) NULL,
    [Currency] nvarchar(10) NULL,
    [Networks] nvarchar(max) NULL,
    [BroadcastAt] datetime2(6) NOT NULL,
    [Status] nvarchar(50) NOT NULL,
    [AuditTrail] nvarchar(max) NULL,
    CONSTRAINT [PK_UllBroadcasts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.VaultBalances', 'U') IS NULL
CREATE TABLE [fabric].[VaultBalances] (
    [VaultId] nvarchar(50) NOT NULL,
    [Currency] nvarchar(10) NOT NULL,
    [AvailableBalance] decimal(18,2) NOT NULL,
    [ReservedBalance] decimal(18,2) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_VaultBalances] PRIMARY KEY ([VaultId])
);

IF OBJECT_ID(N'fabric.Vaults', 'U') IS NULL
CREATE TABLE [fabric].[Vaults] (
    [Id] nvarchar(450) NOT NULL,
    [Balance] float NOT NULL,
    [EncryptedOwnerId] nvarchar(max) NULL,
    [VaultType] int NOT NULL,
    [IsPayLockXVault] bit NOT NULL,
    [MultiSigThreshold] int NOT NULL,
    [AuthorizedSigners] nvarchar(max) NULL,
    [WeeklyLimit] float NOT NULL,
    [DailyLimit] float NOT NULL,
    [PerTxLimit] float NOT NULL,
    [CallableInsuranceBondId] nvarchar(max) NULL,
    [Jurisdiction] int NULL,
    [RegulatoryComplianceLevel] nvarchar(max) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [LastModified] datetime2(6) NOT NULL,
    [AuditTrail] nvarchar(max) NULL,
    [IsLocked] bit NOT NULL,
    [Currency] nvarchar(max) NULL,
    [VaultName] nvarchar(max) NULL,
    [PairedWallets] nvarchar(max) NULL,
    [IssuedCards] nvarchar(max) NULL,
    [OwnerId] nvarchar(max) NOT NULL,
    [OrganizationType] int NOT NULL,
    [EnableInfinityFeatures] bit NOT NULL,
    [EnableDrawdownManagement] bit NOT NULL,
    [EnableImmediateSettlement] bit NOT NULL,
    [Custodian] nvarchar(max) NOT NULL,
    [IntegrationTags] nvarchar(max) NULL,
    [SecondaryCustodians] nvarchar(max) NOT NULL,
    [JointOwners] nvarchar(max) NOT NULL,
    [OwnershipTier] int NOT NULL,
    [OwnershipEvidenceRef] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_Vaults] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.__ef_migrations_history', 'U') IS NULL
CREATE TABLE [fabric].[__ef_migrations_history] (
    [migration_id] nvarchar(150) NOT NULL,
    [product_version] nvarchar(64) NOT NULL,
    [applied_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK___ef_migrations_history] PRIMARY KEY ([migration_id])
);

IF OBJECT_ID(N'fabric.anna_registration_queue', 'U') IS NULL
CREATE TABLE [fabric].[anna_registration_queue] (
    [id] uniqueidentifier NOT NULL,
    [queue_id] nvarchar(max) NOT NULL,
    [source_table] nvarchar(max) NOT NULL,
    [source_id] nvarchar(max) NOT NULL,
    [isin] nvarchar(max) NOT NULL,
    [country_iso2] nchar(2) NULL,
    [instrument_type] nvarchar(max) NULL,
    [issuer] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [isin_check_valid] bit NULL,
    [submitted_at] datetime2(6) NULL,
    [confirmed_at] datetime2(6) NULL,
    [error_message] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_anna_registration_queue] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.approval_steps', 'U') IS NULL
CREATE TABLE [fabric].[approval_steps] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [approval_id] uniqueidentifier NOT NULL,
    [action] int NOT NULL,
    [actor] nvarchar(256) NULL,
    [reason] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    CONSTRAINT [PK_approval_steps] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.approvals', 'U') IS NULL
CREATE TABLE [fabric].[approvals] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [subject_type] int NOT NULL,
    [subject_id] uniqueidentifier NOT NULL,
    [policy_key] nvarchar(256) NULL,
    [status] int NOT NULL,
    [requested_by] nvarchar(256) NULL,
    [approved_by] nvarchar(256) NULL,
    [expires_at] datetime2(6) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_approvals] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.approvals_audit', 'U') IS NULL
CREATE TABLE [fabric].[approvals_audit] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [approval_id] uniqueidentifier NOT NULL,
    [action] nvarchar(256) NULL,
    [details] nvarchar(max) NULL,
    [correlation_id] nvarchar(128) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    CONSTRAINT [PK_approvals_audit] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.asset_risk_scores', 'U') IS NULL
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
    [scoring_inputs] nvarchar(max) NULL,
    [factor_weights] nvarchar(max) NULL,
    [triggered_controls] nvarchar(max) NULL,
    [triggered_action] nvarchar(max) NULL,
    [score_change] decimal(5,2) NOT NULL,
    [previous_tier] nvarchar(64) NULL,
    [previous_score] decimal(5,2) NOT NULL,
    [evaluated_by] nvarchar(256) NULL,
    [evidence_hash] nvarchar(max) NULL,
    [evaluated_at] datetime2(6) NOT NULL,
    [computed_at] datetime2(6) NOT NULL,
    [audit_hash] nvarchar(64) NULL,
    CONSTRAINT [PK_asset_risk_scores] PRIMARY KEY ([score_id])
);

IF OBJECT_ID(N'fabric.audit_events', 'U') IS NULL
CREATE TABLE [fabric].[audit_events] (
    [id] uniqueidentifier NOT NULL,
    [event_type] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(max) NULL,
    [source] nvarchar(max) NULL,
    [severity] nvarchar(max) NULL,
    [payload] nvarchar(max) NULL,
    [lick_signature] nvarchar(max) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_audit_events] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.audit_ledger_reanchor', 'U') IS NULL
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
    [created_at] datetime2(6) NOT NULL,
    [completed_at] datetime2(6) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_audit_ledger_reanchor] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.audit_trail', 'U') IS NULL
CREATE TABLE [fabric].[audit_trail] (
    [id] nvarchar(450) NOT NULL,
    [action] nvarchar(max) NOT NULL,
    [entity_id] nvarchar(max) NOT NULL,
    [details] nvarchar(max) NULL,
    [module] nvarchar(max) NULL,
    [timestamp] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_audit_trail] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.bankserv_settlement_confirmations', 'U') IS NULL
CREATE TABLE [fabric].[bankserv_settlement_confirmations] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [settlement_timestamp] datetime2(6) NOT NULL,
    [payload_json] nvarchar(max) NULL,
    [settlement_reference] nvarchar(256) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    CONSTRAINT [PK_bankserv_settlement_confirmations] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.beneficiaries', 'U') IS NULL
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
    [verified_at] datetime2(6) NULL,
    [verified_by] nvarchar(100) NULL,
    [is_active] bit NOT NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_beneficiaries] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.bic_directory', 'U') IS NULL
CREATE TABLE [fabric].[bic_directory] (
    [Id] bigint NOT NULL,
    [InstitutionId] nvarchar(20) NOT NULL,
    [InstitutionName] nvarchar(256) NOT NULL,
    [SwiftBic] nvarchar(11) NOT NULL,
    [Country] nvarchar(10) NOT NULL,
    [Region] nvarchar(5) NOT NULL,
    [PrimaryCurrency] nvarchar(10) NOT NULL,
    [PrimaryConnector] nvarchar(100) NOT NULL,
    [Corridors] nvarchar(max) NOT NULL,
    [Branches] nvarchar(max) NOT NULL,
    [ConnectorTypes] nvarchar(max) NOT NULL,
    [AuthorizedRoles] nvarchar(max) NOT NULL,
    [ProfileStatus] nvarchar(50) NOT NULL,
    [RegisteredTo] nvarchar(256) NOT NULL,
    [RegistrationNumber] nvarchar(50) NOT NULL,
    [KycStatus] nvarchar(50) NOT NULL,
    [KycLevel] nvarchar(50) NOT NULL,
    [AmlStatus] nvarchar(50) NOT NULL,
    [SanctionsScreening] nvarchar(50) NOT NULL,
    [PepScreening] nvarchar(50) NOT NULL,
    [RiskRating] nvarchar(20) NOT NULL,
    [PrincipalSignatoryName] nvarchar(256) NOT NULL,
    [PrincipalSignatoryRole] nvarchar(256) NOT NULL,
    [PrincipalSignatoryPhone] nvarchar(50) NOT NULL,
    [PrincipalSignatoryEmail] nvarchar(256) NOT NULL,
    [IsSoleSignatory] bit NOT NULL,
    [NormalAccountNumber] nvarchar(100) NOT NULL,
    [PersonalAccountNumber] nvarchar(100) NOT NULL,
    [CardNumber] nvarchar(30) NOT NULL,
    [CardType] nvarchar(30) NOT NULL,
    [CardStatus] nvarchar(20) NOT NULL,
    [OnlineAccessStatus] nvarchar(20) NOT NULL,
    [OnlineAccessUsername] nvarchar(256) NOT NULL,
    [ComplianceLevel] nvarchar(100) NOT NULL,
    [ComplianceFrameworks] nvarchar(max) NOT NULL,
    [SanctionsLists] nvarchar(max) NOT NULL,
    [BlockedCountries] nvarchar(max) NOT NULL,
    [RiskClassification] nvarchar(30) NOT NULL,
    [EarlyEscalationEnabled] bit NOT NULL,
    [SlaPostingMaxHours] int NOT NULL,
    [WeeklyLimit] decimal(38,18) NOT NULL,
    [DailyLimit] decimal(38,18) NOT NULL,
    [SingleTransactionLimit] decimal(38,18) NOT NULL,
    [MultiSigThreshold] int NOT NULL,
    [FxSettlementAccount] nvarchar(100) NOT NULL,
    [FxBaseCurrency] nvarchar(10) NOT NULL,
    [FxSupportedCurrencies] nvarchar(max) NOT NULL,
    [SettlementWindow] nvarchar(30) NOT NULL,
    [CutoffTime] nvarchar(10) NOT NULL,
    [Timezone] nvarchar(50) NOT NULL,
    [UniversalSettlementEnabled] bit NOT NULL,
    [InfinityCorridorActive] bit NOT NULL,
    [OmegaCorridorActive] bit NOT NULL,
    [Omega777Active] bit NOT NULL,
    [CrossBorderCorridorActive] bit NOT NULL,
    [DomesticCorridorActive] bit NOT NULL,
    [FxCorridorActive] bit NOT NULL,
    [ActiveCorridorIds] nvarchar(max) NOT NULL,
    [TreasuryDebitSource] nvarchar(100) NOT NULL,
    [TreasuryFallbackSource] nvarchar(100) NOT NULL,
    [OverdraftLimit] decimal(38,18) NOT NULL,
    [VaultType] nvarchar(30) NOT NULL,
    [CardIssuanceEnabled] bit NOT NULL,
    [CardNetwork] nvarchar(50) NOT NULL,
    [CardTier] nvarchar(50) NOT NULL,
    [MobileAccessEnabled] bit NOT NULL,
    [ApiAccessEnabled] bit NOT NULL,
    [OpenBankingEnabled] bit NOT NULL,
    [Regulators] nvarchar(max) NOT NULL,
    [RegulatoryRoutingMatrix] nvarchar(max) NOT NULL,
    [IsoStandards] nvarchar(max) NOT NULL,
    [AmlComplianceFramework] nvarchar(50) NOT NULL,
    [AmlRequirements] nvarchar(max) NOT NULL,
    [EnhancedDueDiligence] bit NOT NULL,
    [TransactionMonitoringActive] bit NOT NULL,
    [SuspiciousActivityReportingActive] bit NOT NULL,
    [SwiftGpiEnabled] bit NOT NULL,
    [UetrSearchable] bit NOT NULL,
    [UetrClaimable] bit NOT NULL,
    [GpiTrackerEnabled] bit NOT NULL,
    [UetrFormat] nvarchar(50) NOT NULL,
    [OmegaIdentityActive] bit NOT NULL,
    [SovereignIdentityId] nvarchar(256) NOT NULL,
    [OmegaMandateActive] bit NOT NULL,
    [MandateVersion] nvarchar(100) NOT NULL,
    [MandateAuthority] nvarchar(256) NOT NULL,
    [OmegaTrustActive] bit NOT NULL,
    [TrustChainId] nvarchar(100) NOT NULL,
    [GovernanceLayerActive] bit NOT NULL,
    [ActiveRails] nvarchar(max) NOT NULL,
    [PermanentRailSyncEnabled] bit NOT NULL,
    [SupportsSWIFT] bit NOT NULL,
    [SupportsRTGS] bit NOT NULL,
    [SupportsSAMOS] bit NOT NULL,
    [SupportsSASWITCH] bit NOT NULL,
    [SupportsEFT] bit NOT NULL,
    [SupportsSEPA] bit NOT NULL,
    [SupportsCHAPS] bit NOT NULL,
    [SupportsFEDWIRE] bit NOT NULL,
    [SupportsACH] bit NOT NULL,
    [SupportsTARGET2] bit NOT NULL,
    [SupportsFPS] bit NOT NULL,
    [SupportsPASA] bit NOT NULL,
    [SupportsPIX] bit NOT NULL,
    [SupportsUPI] bit NOT NULL,
    [SupportsFEDNOW] bit NOT NULL,
    [SupportsCHIPS] bit NOT NULL,
    [SupportsBACS] bit NOT NULL,
    [SupportsCASS] bit NOT NULL,
    [SupportsRIX] bit NOT NULL,
    [SupportsBANKGIROT] bit NOT NULL,
    [SupportsKRONOS2] bit NOT NULL,
    [SupportsSUMCLEARING] bit NOT NULL,
    [SupportsPOPS] bit NOT NULL,
    [SupportsIPCC] bit NOT NULL,
    [SupportsSICOI] bit NOT NULL,
    [SupportsHERMES] bit NOT NULL,
    [SupportsSORBNET2] bit NOT NULL,
    [SupportsELIXIR] bit NOT NULL,
    [SupportsBLIK] bit NOT NULL,
    [SupportsCERTIS] bit NOT NULL,
    [SupportsVIBER] bit NOT NULL,
    [Toggles] nvarchar(max) NOT NULL,
    [TogglesConfigured] int NOT NULL,
    [AutomationOverrideEnabled] bit NOT NULL,
    [NarrativeSuppressionEnabled] bit NOT NULL,
    [ClearingValidationEnabled] bit NOT NULL,
    [RailValidationEnabled] bit NOT NULL,
    [LedgerValidationEnabled] bit NOT NULL,
    [ReconciliationValidationEnabled] bit NOT NULL,
    [PasaRailCrossingRequired] bit NOT NULL,
    [Iso20022Enabled] bit NOT NULL,
    [SwiftMtEnabled] bit NOT NULL,
    [EventBusEnabled] bit NOT NULL,
    [UllBroadcastEnabled] bit NOT NULL,
    [Mt199NotificationsEnabled] bit NOT NULL,
    [MessagingProtocols] nvarchar(max) NOT NULL,
    [AfraRegistered] bit NOT NULL,
    [AcbRegistered] bit NOT NULL,
    [CentralBankRegistered] bit NOT NULL,
    [UnitedAfricanKingdomRegistered] bit NOT NULL,
    [KoreNationRegistered] bit NOT NULL,
    [KoreNowActive] bit NOT NULL,
    [LifeActive] bit NOT NULL,
    [ClearingHouseRegistered] bit NOT NULL,
    [WorldBankRegistered] bit NOT NULL,
    [ImfRegistered] bit NOT NULL,
    [BisRegistered] bit NOT NULL,
    [UnRegistered] bit NOT NULL,
    [VaticanRegistered] bit NOT NULL,
    [NatoRegistered] bit NOT NULL,
    [AfraAidActive] bit NOT NULL,
    [EuroclearRegistered] bit NOT NULL,
    [ClearstreamRegistered] bit NOT NULL,
    [BinanceRegistered] bit NOT NULL,
    [EuroclearParticipantId] nvarchar(100) NOT NULL,
    [ClearstreamParticipantId] nvarchar(100) NOT NULL,
    [RegulatoryBodiesRegistered] nvarchar(max) NOT NULL,
    [IsoRegistrations] nvarchar(max) NOT NULL,
    [KoreNationSovereigntyRegistered] bit NOT NULL,
    [SovereigntyJurisdiction] nvarchar(256) NOT NULL,
    [KoreMeshActive] bit NOT NULL,
    [GlobalMeshMassActive] bit NOT NULL,
    [KoreSatelliteNetworkActive] bit NOT NULL,
    [GlobalInfinityMeshActive] bit NOT NULL,
    [SaharaActive] bit NOT NULL,
    [SaharaSandsActive] bit NOT NULL,
    [RrrActive] bit NOT NULL,
    [AfriCommodityNexusActive] bit NOT NULL,
    [SatoshiActive] bit NOT NULL,
    [TelecommunicationsNetworkActive] bit NOT NULL,
    [ActiveClusters] nvarchar(max) NOT NULL,
    [AllRegionalClustersActive] bit NOT NULL,
    [SovereignCloudActive] bit NOT NULL,
    [LaVinciActive] bit NOT NULL,
    [CodexActive] bit NOT NULL,
    [BryanPersonaActive] bit NOT NULL,
    [LaraPersonaActive] bit NOT NULL,
    [AllAgentsActive] bit NOT NULL,
    [AllOpsActive] bit NOT NULL,
    [GbccAutonomousControl] bit NOT NULL,
    [FullyActivated] bit NOT NULL,
    [FullyIntegrated] bit NOT NULL,
    [TopologyHydrated] bit NOT NULL,
    [DeploymentComplete] bit NOT NULL,
    [PreGenesisComplete] bit NOT NULL,
    [GenesisComplete] bit NOT NULL,
    [PostGenesisComplete] bit NOT NULL,
    [RemediationComplete] bit NOT NULL,
    [SweepComplete] bit NOT NULL,
    [GlobalEndStateAchieved] bit NOT NULL,
    [NotificationsSent] bit NOT NULL,
    [ActivatedAt] datetime2(6) NULL,
    [DeployedAt] datetime2(6) NULL,
    [HydratedAt] datetime2(6) NULL,
    [PreGenesisCompletedAt] datetime2(6) NULL,
    [GenesisCompletedAt] datetime2(6) NULL,
    [PostGenesisCompletedAt] datetime2(6) NULL,
    [RemediationCompletedAt] datetime2(6) NULL,
    [SweepCompletedAt] datetime2(6) NULL,
    [GlobalEndStateAt] datetime2(6) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_bic_directory] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.bond_issuances', 'U') IS NULL
CREATE TABLE [fabric].[bond_issuances] (
    [id] uniqueidentifier NOT NULL,
    [bond_id] nvarchar(max) NOT NULL,
    [instrument_name] nvarchar(max) NOT NULL,
    [bond_type] nvarchar(max) NOT NULL,
    [issuer] nvarchar(max) NOT NULL,
    [issuer_country] nvarchar(max) NOT NULL,
    [issuer_country_iso2] nchar(2) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [face_value] decimal(24,2) NOT NULL,
    [coupon_rate_pct] decimal(6,3) NULL,
    [tenor_years] int NULL,
    [issue_date] datetime2(6) NULL,
    [maturity_date] datetime2(6) NULL,
    [isin] nvarchar(max) NULL,
    [cusip] nvarchar(max) NULL,
    [cins] nvarchar(max) NULL,
    [euroclear_isin] nvarchar(max) NULL,
    [clearstream_isin] nvarchar(max) NULL,
    [bloomberg_ticker] nvarchar(max) NULL,
    [bloomberg_id] nvarchar(max) NULL,
    [okx_trading_symbol] nvarchar(max) NULL,
    [okx_trading_pair] nvarchar(max) NULL,
    [smart_contract_address] nvarchar(max) NULL,
    [smart_contract_network] nvarchar(max) NULL,
    [is_tokenised] bit NULL,
    [is_globally_searchable] bit NULL,
    [isin_valid] bit NULL,
    [cusip_valid] bit NULL,
    [cins_valid] bit NULL,
    [isin_validated] bit NULL,
    [anna_registered] bit NULL,
    [anna_pending] bit NULL,
    [validation_errors] nvarchar(max) NULL,
    [lloyds_policy_id] nvarchar(max) NULL,
    [seal_hash] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [crm_instrument_id] nvarchar(max) NULL,
    [source] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [anna_nna_code] nvarchar(max) NULL,
    [isin_org_url] nvarchar(max) NULL,
    [registration_authority] nvarchar(max) NULL,
    [sovereign_certified] bit NULL,
    [globally_searchable] bit NULL,
    [identifiers_locked] bit NULL,
    [certified_at] datetime2(6) NULL,
    [sovereign_cert_id] nvarchar(max) NULL,
    [sovereign_cert_hash] nvarchar(max) NULL,
    [registry_published] bit NULL,
    [include_clearstream] bit NULL,
    [include_euroclear] bit NULL,
    [include_bloomberg] bit NULL,
    [include_binance] bit NULL,
    [register_okx] bit NULL,
    CONSTRAINT [PK_bond_issuances] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.bond_records', 'U') IS NULL
CREATE TABLE [fabric].[bond_records] (
    [id] uniqueidentifier NOT NULL,
    [bond_id] nvarchar(100) NOT NULL,
    [bond_type] nvarchar(100) NOT NULL,
    [face_value] decimal(18,2) NOT NULL,
    [currency] nvarchar(10) NULL,
    [beneficiary] nvarchar(255) NULL,
    [counterparty] nvarchar(255) NULL,
    [guarantor] nvarchar(255) NULL,
    [status] nvarchar(50) NOT NULL,
    [issue_date] datetime2(6) NOT NULL,
    [maturity_date] datetime2(6) NOT NULL,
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
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [row_version] varbinary(max) NULL,
    [isin] nvarchar(max) NULL,
    [cusip] nvarchar(max) NULL,
    [cins] nvarchar(max) NULL,
    [okx_trading_symbol] nvarchar(max) NULL,
    [okx_trading_pair] nvarchar(max) NULL,
    [euroclear_isin] nvarchar(max) NULL,
    [clearstream_isin] nvarchar(max) NULL,
    [bloomberg_ticker] nvarchar(max) NULL,
    [bloomberg_id] nvarchar(max) NULL,
    [smart_contract_address] nvarchar(max) NULL,
    [smart_contract_network] nvarchar(max) NULL,
    [is_tokenised] bit NULL,
    [is_globally_searchable] bit NULL,
    [isin_valid] bit NULL,
    [cusip_valid] bit NULL,
    [cins_valid] bit NULL,
    [isin_validated] bit NULL,
    [validation_errors] nvarchar(max) NULL,
    [validated_at] datetime2(6) NULL,
    [anna_registered] bit NULL,
    [anna_pending] bit NULL,
    [sovereign_certified] bit NULL,
    [globally_searchable] bit NULL,
    [identifiers_locked] bit NULL,
    [certified_at] datetime2(6) NULL,
    [sovereign_cert_id] nvarchar(max) NULL,
    [sovereign_cert_hash] nvarchar(max) NULL,
    CONSTRAINT [PK_bond_records] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.canonical_payment_rail_sync_state', 'U') IS NULL
CREATE TABLE [fabric].[canonical_payment_rail_sync_state] (
    [rail_id] nvarchar(64) NOT NULL,
    [rail_name] nvarchar(128) NOT NULL,
    [status] nvarchar(32) NOT NULL,
    [corridor] nvarchar(64) NOT NULL,
    CONSTRAINT [PK_canonical_payment_rail_sync_state] PRIMARY KEY ([rail_id])
);

IF OBJECT_ID(N'fabric.card_events', 'U') IS NULL
CREATE TABLE [fabric].[card_events] (
    [aggregate_id] nvarchar(450) NOT NULL,
    [version] int NOT NULL,
    [event_id] nvarchar(max) NOT NULL,
    [event_type] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(max) NOT NULL,
    [occurred_at] datetime2(6) NOT NULL,
    [envelope] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_card_events] PRIMARY KEY ([aggregate_id], [version])
);

IF OBJECT_ID(N'fabric.credit_audit', 'U') IS NULL
CREATE TABLE [fabric].[credit_audit] (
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

IF OBJECT_ID(N'fabric.credit_lines', 'U') IS NULL
CREATE TABLE [fabric].[credit_lines] (
    [id] nvarchar(50) NOT NULL,
    [account_id] nvarchar(100) NULL,
    [account_type] nvarchar(50) NULL,
    [limit_amount] decimal(28,8) NOT NULL,
    [currency] nvarchar(10) NULL,
    [used_amount] decimal(28,8) NULL,
    [available_amount] decimal(28,8) NULL,
    [interest_rate] decimal(10,4) NULL,
    [status] nvarchar(50) NULL,
    [approved_at] datetime2(6) NULL,
    [expires_at] datetime2(6) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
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
    [is_active] bit NULL,
    [is_spendable] bit NULL,
    [is_callable] bit NULL,
    [is_monetisable] bit NULL,
    [is_tradable] bit NULL,
    CONSTRAINT [PK_credit_lines] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.crypto_wallets', 'U') IS NULL
CREATE TABLE [fabric].[crypto_wallets] (
    [id] uniqueidentifier NOT NULL,
    [wallet_id] nvarchar(100) NOT NULL,
    [user_id] nvarchar(100) NOT NULL,
    [wallet_name] nvarchar(255) NOT NULL,
    [wallet_type] nvarchar(50) NULL,
    [chain_id] nvarchar(50) NULL,
    [address] nvarchar(255) NULL,
    [supported_networks] nvarchar(max) NULL,
    [status] nvarchar(50) NOT NULL,
    [is_active] bit NOT NULL,
    [vault_id] nvarchar(100) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_crypto_wallets] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.entities', 'U') IS NULL
CREATE TABLE [fabric].[entities] (
    [EntityId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [EntityName] nvarchar(256) NOT NULL,
    [EntityClass] nvarchar(64) NOT NULL,
    [Status] nvarchar(32) NULL,
    [Tier] nvarchar(32) NULL,
    [PrimaryDomain] nvarchar(256) NULL,
    [AdminDomain] nvarchar(256) NULL,
    [ApiCredentials] nvarchar(max) NULL,
    [SigningKeys] nvarchar(max) NULL,
    [AllowedScopes] nvarchar(max) NULL,
    [RateLimits] nvarchar(max) NULL,
    [IpAllowlist] nvarchar(max) NULL,
    [PermissionTemplate] nvarchar(max) NULL,
    [Contacts] nvarchar(max) NULL,
    [EnabledModules] nvarchar(max) NULL,
    [IntegrationConfig] nvarchar(max) NULL,
    [CompliancePosture] nvarchar(max) NULL,
    [SlaRules] nvarchar(max) NULL,
    [RoutingLogic] nvarchar(max) NULL,
    [AutomationTriggers] nvarchar(max) NULL,
    [MonitoringThresholds] nvarchar(max) NULL,
    [ApprovalRequirements] nvarchar(max) NULL,
    [RiskModel] nvarchar(max) NULL,
    [MaturityScore] decimal(5,2) NOT NULL,
    [RiskScore] decimal(5,2) NOT NULL,
    [DirectoryListed] bit NOT NULL,
    [ConfigVersion] int NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    [ActivatedAt] datetime2(6) NULL,
    [SuspendedAt] datetime2(6) NULL,
    [DeactivatedAt] datetime2(6) NULL,
    [AuditHash] nvarchar(64) NULL,
    CONSTRAINT [PK_entities] PRIMARY KEY ([EntityId])
);

IF OBJECT_ID(N'fabric.entity_audit_trail', 'U') IS NULL
CREATE TABLE [fabric].[entity_audit_trail] (
    [Id] bigint NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(128) NOT NULL,
    [Actor] nvarchar(256) NOT NULL,
    [EventData] nvarchar(max) NULL,
    [IpAddress] nvarchar(64) NULL,
    [UserAgent] nvarchar(256) NULL,
    [CorrelationId] nvarchar(64) NULL,
    [AuditHash] nvarchar(64) NULL,
    [IsImmutable] bit NOT NULL,
    [OccurredAt] datetime2(6) NOT NULL,
    [RetentionExpiresAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_entity_audit_trail] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.entity_credential_maps', 'U') IS NULL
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
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_entity_credential_maps] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.entity_credentials', 'U') IS NULL
CREATE TABLE [fabric].[entity_credentials] (
    [CredentialId] nvarchar(64) NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [CredentialType] nvarchar(64) NOT NULL,
    [CredentialValue] nvarchar(512) NULL,
    [Metadata] nvarchar(max) NULL,
    [Status] nvarchar(32) NULL,
    [IssuedAt] datetime2(6) NOT NULL,
    [ExpiresAt] datetime2(6) NULL,
    [RevokedAt] datetime2(6) NULL,
    [LastUsedAt] datetime2(6) NULL,
    [LastRotatedAt] datetime2(6) NULL,
    [UsageCount] int NOT NULL,
    [AuditHash] nvarchar(64) NULL,
    CONSTRAINT [PK_entity_credentials] PRIMARY KEY ([CredentialId])
);

IF OBJECT_ID(N'fabric.fabric_institution_topologies', 'U') IS NULL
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
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_fabric_institution_topologies] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.fx_rates', 'U') IS NULL
CREATE TABLE [fabric].[fx_rates] (
    [id] int NOT NULL,
    [from_currency] nvarchar(10) NOT NULL,
    [to_currency] nvarchar(10) NOT NULL,
    [rate] decimal(18,8) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_fx_rates] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.global_deployment_runs', 'U') IS NULL
CREATE TABLE [fabric].[global_deployment_runs] (
    [Id] bigint NOT NULL,
    [DeploymentId] nvarchar(100) NOT NULL,
    [TotalBanks] int NOT NULL,
    [SuccessfulDeployments] int NOT NULL,
    [FailedDeployments] int NOT NULL,
    [TotalAccounts] int NOT NULL,
    [TotalNostros] int NOT NULL,
    [TotalVostros] int NOT NULL,
    [TotalSubaccounts] int NOT NULL,
    [TotalCorrespondingAccounts] int NOT NULL,
    [TotalVaultsPaired] int NOT NULL,
    [TotalCorridors] int NOT NULL,
    [TotalToggles] int NOT NULL,
    [TotalTreasuries] int NOT NULL,
    [TotalLedgers] int NOT NULL,
    [TotalConnectors] int NOT NULL,
    [TotalCreditLines] int NOT NULL,
    [TotalLiquidityPools] int NOT NULL,
    [TotalUetrRailLinks] int NOT NULL,
    [TotalUvRailLinks] int NOT NULL,
    [TotalLedgerRailLinks] int NOT NULL,
    [TotalBankProfiles] int NOT NULL,
    [TotalCardsIssued] int NOT NULL,
    [TotalOnlineAccessProvisioned] int NOT NULL,
    [TotalKycVerified] int NOT NULL,
    [TotalRailsActivated] int NOT NULL,
    [TotalOverlaysApplied] int NOT NULL,
    [Omega777FullyActive] bit NOT NULL,
    [InfinityFullyActive] bit NOT NULL,
    [OmegaFullyActive] bit NOT NULL,
    [AllInstitutionalRegistrationsComplete] bit NOT NULL,
    [KoreNationSovereigntyGlobal] bit NOT NULL,
    [AfraAidActive] bit NOT NULL,
    [LifeActive] bit NOT NULL,
    [ClearingHouseActive] bit NOT NULL,
    [KoreMeshActive] bit NOT NULL,
    [GlobalInfinityMeshActive] bit NOT NULL,
    [SatoshiActive] bit NOT NULL,
    [TelecommunicationsActive] bit NOT NULL,
    [SovereignCloudActive] bit NOT NULL,
    [AllPersonasActive] bit NOT NULL,
    [AllAgentsActive] bit NOT NULL,
    [GbccAutonomousControl] bit NOT NULL,
    [PreGenesisTriggered] bit NOT NULL,
    [GenesisComplete] bit NOT NULL,
    [PostGenesisComplete] bit NOT NULL,
    [RemediationComplete] bit NOT NULL,
    [SweepComplete] bit NOT NULL,
    [TopologyEndStateAchieved] bit NOT NULL,
    [NotificationsSent] bit NOT NULL,
    [LickSignature] nvarchar(256) NULL,
    [DeployedAt] datetime2(6) NOT NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_global_deployment_runs] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'fabric.governance_actions', 'U') IS NULL
CREATE TABLE [fabric].[governance_actions] (
    [id] uniqueidentifier NOT NULL,
    [action_type] nvarchar(max) NOT NULL,
    [initiated_by] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [seal_mode] nvarchar(max) NULL,
    [lick_signature] nvarchar(max) NULL,
    [metadata] nvarchar(max) NULL,
    [executed_at] datetime2(6) NULL,
    [created_at] datetime2(6) NULL,
    CONSTRAINT [PK_governance_actions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.instrument_registry', 'U') IS NULL
CREATE TABLE [fabric].[instrument_registry] (
    [id] uniqueidentifier NOT NULL,
    [registry_id] nvarchar(max) NOT NULL,
    [instrument_id] nvarchar(max) NULL,
    [instrument_name] nvarchar(max) NOT NULL,
    [instrument_type] nvarchar(max) NOT NULL,
    [issuer] nvarchar(max) NULL,
    [issuer_country_iso2] nchar(2) NULL,
    [currency] nvarchar(max) NULL,
    [face_value] decimal(24,2) NULL,
    [coupon_rate] decimal(6,3) NULL,
    [maturity_date] datetime2(6) NULL,
    [isin] nvarchar(max) NULL,
    [cusip] nvarchar(max) NULL,
    [cins] nvarchar(max) NULL,
    [euroclear_isin] nvarchar(max) NULL,
    [clearstream_isin] nvarchar(max) NULL,
    [bloomberg_ticker] nvarchar(max) NULL,
    [bloomberg_id] nvarchar(max) NULL,
    [okx_trading_symbol] nvarchar(max) NULL,
    [smart_contract_address] nvarchar(max) NULL,
    [smart_contract_network] nvarchar(max) NULL,
    [is_tokenised] bit NULL,
    [is_globally_searchable] bit NULL,
    [sovereign_certified] bit NULL,
    [isin_valid] bit NULL,
    [cusip_valid] bit NULL,
    [cins_valid] bit NULL,
    [isin_validated] bit NULL,
    [anna_registered] bit NULL,
    [anna_pending] bit NULL,
    [validation_errors] nvarchar(max) NULL,
    [seal_hash] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [crm_source_id] nvarchar(max) NULL,
    [source] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [anna_nna_code] nvarchar(max) NULL,
    [isin_org_url] nvarchar(max) NULL,
    [registration_authority] nvarchar(max) NULL,
    [globally_searchable] bit NULL,
    [identifiers_locked] bit NULL,
    [certified_at] datetime2(6) NULL,
    [sovereign_cert_id] nvarchar(max) NULL,
    [sovereign_cert_hash] nvarchar(max) NULL,
    [registry_published] bit NULL,
    [include_clearstream] bit NULL,
    [include_euroclear] bit NULL,
    [include_bloomberg] bit NULL,
    [include_binance] bit NULL,
    [register_okx] bit NULL,
    CONSTRAINT [PK_instrument_registry] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.kore_asset_full', 'U') IS NULL
CREATE TABLE [fabric].[kore_asset_full] (
    [code] nvarchar(450) NOT NULL,
    [symbol] nvarchar(max) NOT NULL,
    [name] nvarchar(max) NULL,
    [currency_hex] nchar(3) NULL,
    [network_current] nchar(8) NULL,
    [contract_address] nvarchar(max) NULL,
    [decimals] int NULL,
    CONSTRAINT [PK_kore_asset_full] PRIMARY KEY ([code])
);

IF OBJECT_ID(N'fabric.kore_bic_koreid', 'U') IS NULL
CREATE TABLE [fabric].[kore_bic_koreid] (
    [bic] nvarchar(450) NOT NULL,
    [bank_name] nvarchar(max) NULL,
    [kore_network_parent] nchar(5) NULL,
    [kore_network_current] nchar(8) NULL,
    [kore_currency] nchar(3) NULL,
    [entity_koreid] nvarchar(max) NULL,
    CONSTRAINT [PK_kore_bic_koreid] PRIMARY KEY ([bic])
);

IF OBJECT_ID(N'fabric.kore_currency', 'U') IS NULL
CREATE TABLE [fabric].[kore_currency] (
    [code] nchar(3) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [iso_code] nvarchar(max) NULL,
    [hex_value] nvarchar(max) NULL,
    CONSTRAINT [PK_kore_currency] PRIMARY KEY ([code])
);

IF OBJECT_ID(N'fabric.kore_id_anchors', 'U') IS NULL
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
    [reanchored_at] datetime2(6) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_kore_id_anchors] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.kore_id_type', 'U') IS NULL
CREATE TABLE [fabric].[kore_id_type] (
    [code] nchar(2) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [description] nvarchar(max) NULL,
    CONSTRAINT [PK_kore_id_type] PRIMARY KEY ([code])
);

IF OBJECT_ID(N'fabric.kore_message_type', 'U') IS NULL
CREATE TABLE [fabric].[kore_message_type] (
    [code] nvarchar(450) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_kore_message_type] PRIMARY KEY ([code])
);

IF OBJECT_ID(N'fabric.kore_network', 'U') IS NULL
CREATE TABLE [fabric].[kore_network] (
    [code] nchar(5) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [description] nvarchar(max) NULL,
    CONSTRAINT [PK_kore_network] PRIMARY KEY ([code])
);

IF OBJECT_ID(N'fabric.kore_network_current', 'U') IS NULL
CREATE TABLE [fabric].[kore_network_current] (
    [code] nchar(8) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [description] nvarchar(max) NULL,
    CONSTRAINT [PK_kore_network_current] PRIMARY KEY ([code])
);

IF OBJECT_ID(N'fabric.kore_network_full', 'U') IS NULL
CREATE TABLE [fabric].[kore_network_full] (
    [current_code] nchar(8) NOT NULL,
    [parent_code] nchar(5) NULL,
    [name] nvarchar(max) NOT NULL,
    [chain_id] nvarchar(max) NULL,
    [family] nvarchar(max) NULL,
    [finality] nvarchar(max) NULL,
    [native_asset] nvarchar(max) NULL,
    CONSTRAINT [PK_kore_network_full] PRIMARY KEY ([current_code])
);

IF OBJECT_ID(N'fabric.kore_operation_type', 'U') IS NULL
CREATE TABLE [fabric].[kore_operation_type] (
    [code] nchar(2) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [description] nvarchar(max) NULL,
    CONSTRAINT [PK_kore_operation_type] PRIMARY KEY ([code])
);

IF OBJECT_ID(N'fabric.kore_treasury', 'U') IS NULL
CREATE TABLE [fabric].[kore_treasury] (
    [code] nchar(1) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [description] nvarchar(max) NULL,
    CONSTRAINT [PK_kore_treasury] PRIMARY KEY ([code])
);

IF OBJECT_ID(N'fabric.kore_treasury_full', 'U') IS NULL
CREATE TABLE [fabric].[kore_treasury_full] (
    [code] nvarchar(450) NOT NULL,
    [name] nvarchar(max) NOT NULL,
    [family_code] nchar(1) NULL,
    [koreid] nvarchar(max) NULL,
    [custodian] nvarchar(max) NULL,
    CONSTRAINT [PK_kore_treasury_full] PRIMARY KEY ([code])
);

IF OBJECT_ID(N'fabric.ledger_sync_status', 'U') IS NULL
CREATE TABLE [fabric].[ledger_sync_status] (
    [id] int NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [drift_score] decimal(10,6) NOT NULL,
    [unreconciled_count] int NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [last_reconciled_at] datetime2(6) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_ledger_sync_status] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.linked_bank_accounts', 'U') IS NULL
CREATE TABLE [fabric].[linked_bank_accounts] (
    [id] nvarchar(100) NOT NULL,
    [vault_id] nvarchar(100) NOT NULL,
    [kore_id] nvarchar(100) NOT NULL,
    [role] nvarchar(50) NOT NULL,
    [account_name] nvarchar(255) NULL,
    [bank_name] nvarchar(255) NULL,
    [swift_code] nvarchar(11) NULL,
    [account_number] nvarchar(50) NULL,
    [currency] nvarchar(10) NULL,
    [jurisdiction] nvarchar(100) NULL,
    [available_balance] decimal(38,18) NOT NULL,
    [pending_balance] decimal(38,18) NOT NULL,
    [is_reconciled] bit NOT NULL,
    [linked_at] datetime2(6) NOT NULL,
    [linked_by] nvarchar(255) NULL,
    CONSTRAINT [PK_linked_bank_accounts] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.member_accounts', 'U') IS NULL
CREATE TABLE [fabric].[member_accounts] (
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

IF OBJECT_ID(N'fabric.metadata', 'U') IS NULL
CREATE TABLE [fabric].[metadata] (
    [key] nvarchar(450) NOT NULL,
    [value] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_metadata] PRIMARY KEY ([key])
);

IF OBJECT_ID(N'fabric.mirror_nostro_sync', 'U') IS NULL
CREATE TABLE [fabric].[mirror_nostro_sync] (
    [id] int NOT NULL,
    [region] nvarchar(10) NOT NULL,
    [processed_at] datetime2(6) NOT NULL,
    [matched_count] int NULL,
    [mismatch_count] int NULL,
    [created_at] datetime2(6) NOT NULL,
    [status] nvarchar(50) NULL,
    CONSTRAINT [PK_mirror_nostro_sync] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.ncd_issuances', 'U') IS NULL
CREATE TABLE [fabric].[ncd_issuances] (
    [id] uniqueidentifier NOT NULL,
    [ncd_id] nvarchar(max) NOT NULL,
    [instrument_name] nvarchar(max) NOT NULL,
    [bank_name] nvarchar(max) NOT NULL,
    [country_name] nvarchar(max) NOT NULL,
    [country_iso2] nchar(2) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [face_value_usd] decimal(20,2) NOT NULL,
    [coupon_rate_pct] decimal(5,3) NOT NULL,
    [tenor_years] int NOT NULL,
    [maturity_date] datetime2(6) NULL,
    [isin] nchar(12) NULL,
    [cusip] nchar(9) NULL,
    [cins] nchar(9) NULL,
    [isin_valid] bit NULL,
    [cusip_valid] bit NULL,
    [cins_valid] bit NULL,
    [isin_validated] bit NULL,
    [validation_errors] nvarchar(max) NULL,
    [clearstream_id] nvarchar(max) NULL,
    [euroclear_id] nvarchar(max) NULL,
    [binance_token_id] nvarchar(max) NULL,
    [insurance_cert_id] nvarchar(max) NULL,
    [seal_hash] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [issued_at] datetime2(6) NOT NULL,
    [validated_at] datetime2(6) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [anna_registered] bit NULL,
    [anna_pending] bit NULL,
    [euroclear_isin] nvarchar(max) NULL,
    [clearstream_isin] nvarchar(max) NULL,
    [bloomberg_ticker] nvarchar(max) NULL,
    [source] nvarchar(max) NULL,
    [anna_nna_code] nvarchar(max) NULL,
    [isin_org_url] nvarchar(max) NULL,
    [registration_authority] nvarchar(max) NULL,
    [sovereign_certified] bit NULL,
    [is_globally_searchable] bit NULL,
    [globally_searchable] bit NULL,
    [identifiers_locked] bit NULL,
    [certified_at] datetime2(6) NULL,
    [sovereign_cert_id] nvarchar(max) NULL,
    [sovereign_cert_hash] nvarchar(max) NULL,
    [registry_published] bit NULL,
    [include_clearstream] bit NULL,
    [include_euroclear] bit NULL,
    [include_bloomberg] bit NULL,
    [include_binance] bit NULL,
    [register_okx] bit NULL,
    CONSTRAINT [PK_ncd_issuances] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.network_members', 'U') IS NULL
CREATE TABLE [fabric].[network_members] (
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

IF OBJECT_ID(N'fabric.nostro_accounts', 'U') IS NULL
CREATE TABLE [fabric].[nostro_accounts] (
    [nostro_account_id] nvarchar(450) NOT NULL,
    [vault_id] nvarchar(max) NOT NULL,
    [bank_name] nvarchar(max) NOT NULL,
    [swift_code] nvarchar(max) NOT NULL,
    [account_number] nvarchar(max) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [jurisdiction] nvarchar(max) NULL,
    [current_balance] float NULL,
    [minimum_balance] float NULL,
    [maximum_balance] float NULL,
    [intermediary_bank] nvarchar(max) NULL,
    [intermediary_swift] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [is_active] bit NULL,
    [is_reconciled] bit NULL,
    [enable_auto_reconciliation] bit NULL,
    [enable_real_time_settlement] bit NULL,
    [authorized_signers] nvarchar(max) NULL,
    [pending_transactions] int NULL,
    [pending_amount] float NULL,
    [last_reconciliation_date] datetime2(6) NULL,
    [last_transaction_date] datetime2(6) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    [created_by] nvarchar(max) NULL,
    [kore_id] nvarchar(max) NULL,
    [account_role] nvarchar(max) NULL,
    CONSTRAINT [PK_nostro_accounts] PRIMARY KEY ([nostro_account_id])
);

IF OBJECT_ID(N'fabric.nostro_ledger', 'U') IS NULL
CREATE TABLE [fabric].[nostro_ledger] (
    [id] int NOT NULL,
    [region] nvarchar(10) NOT NULL,
    [txn_id] nvarchar(100) NOT NULL,
    [amount] decimal(18,2) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [direction] nvarchar(10) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [processed_at] datetime2(6) NULL,
    [nostro_ref] nvarchar(100) NULL,
    [mirror_ref] nvarchar(100) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_nostro_ledger] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.nostro_payment_authorizations', 'U') IS NULL
CREATE TABLE [fabric].[nostro_payment_authorizations] (
    [authorization_id] nvarchar(100) NOT NULL,
    [vault_id] nvarchar(100) NOT NULL,
    [nostro_account_id] nvarchar(100) NOT NULL,
    [payment_type] nvarchar(50) NOT NULL,
    [daily_limit] float NULL,
    [transaction_limit] float NULL,
    [allowed_currencies] nvarchar(max) NULL,
    [allowed_rails] nvarchar(max) NULL,
    [require_multi_signature] bit NULL,
    [multi_signature_threshold] int NULL,
    [authorized_signers] nvarchar(max) NULL,
    [enable_auto_approval] bit NULL,
    [enable_compliance_checks] bit NULL,
    [status] nvarchar(50) NULL,
    [is_active] bit NULL,
    [activated_at] datetime2(6) NULL,
    [expires_at] datetime2(6) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_nostro_payment_authorizations] PRIMARY KEY ([authorization_id])
);

IF OBJECT_ID(N'fabric.nostro_transactions', 'U') IS NULL
CREATE TABLE [fabric].[nostro_transactions] (
    [transaction_id] nvarchar(100) NOT NULL,
    [payment_id] nvarchar(100) NULL,
    [uetr] nvarchar(36) NULL,
    [source_vault_id] nvarchar(100) NULL,
    [target_nostro_account_id] nvarchar(100) NULL,
    [amount] float NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [payment_reference] nvarchar(200) NULL,
    [payment_purpose] nvarchar(max) NULL,
    [status] nvarchar(50) NULL,
    [swift_mt103] nvarchar(max) NULL,
    [pacs008_message] nvarchar(max) NULL,
    [comprehensive_pdf_path] nvarchar(500) NULL,
    [executed_at] datetime2(6) NULL,
    [settlement_date] datetime2(6) NULL,
    [created_at] datetime2(6) NULL,
    [signers] nvarchar(max) NULL,
    [enable_t0_settlement] bit NULL,
    CONSTRAINT [PK_nostro_transactions] PRIMARY KEY ([transaction_id])
);

IF OBJECT_ID(N'fabric.onboarding_cases', 'U') IS NULL
CREATE TABLE [fabric].[onboarding_cases] (
    [case_id] nvarchar(64) NOT NULL,
    [entity_type] int NOT NULL,
    [target_platforms] nvarchar(max) NOT NULL,
    [state] int NOT NULL,
    [risk_score] decimal(5,2) NOT NULL,
    [risk_tier] int NOT NULL,
    [submitted_payload_ref] nvarchar(512) NULL,
    [negotiated_capabilities_ref] nvarchar(512) NULL,
    [capability_contract_ref] nvarchar(512) NULL,
    [entity_name] nvarchar(256) NOT NULL,
    [entity_class] nvarchar(64) NULL,
    [jurisdiction_country] nvarchar(128) NULL,
    [registration_number] nvarchar(128) NULL,
    [domain_name] nvarchar(256) NULL,
    [website] nvarchar(256) NULL,
    [contact_email] nvarchar(256) NULL,
    [payload_json] nvarchar(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [owner] nvarchar(256) NULL,
    [reviewers] nvarchar(max) NULL,
    [idempotency_key] nvarchar(128) NULL,
    [audit_hash] nvarchar(64) NULL,
    [payload_signature] nvarchar(512) NULL,
    [source_ip] nvarchar(64) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [submitted_at] datetime2(6) NULL,
    [reviewed_at] datetime2(6) NULL,
    [approved_at] datetime2(6) NULL,
    [provisioned_at] datetime2(6) NULL,
    [activated_at] datetime2(6) NULL,
    [rolled_back_at] datetime2(6) NULL,
    CONSTRAINT [PK_onboarding_cases] PRIMARY KEY ([case_id])
);

IF OBJECT_ID(N'fabric.onboarding_state_events', 'U') IS NULL
CREATE TABLE [fabric].[onboarding_state_events] (
    [id] bigint NOT NULL,
    [case_id] nvarchar(64) NOT NULL,
    [from_state] int NOT NULL,
    [to_state] int NOT NULL,
    [reason] nvarchar(1024) NOT NULL,
    [actor] nvarchar(256) NOT NULL,
    [actor_signature] nvarchar(512) NULL,
    [audit_hash] nvarchar(64) NULL,
    [ip_address] nvarchar(64) NULL,
    [metadata_json] nvarchar(max) NULL,
    [transitioned_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_onboarding_state_events] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.peoples_bank_networks', 'U') IS NULL
CREATE TABLE [fabric].[peoples_bank_networks] (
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

IF OBJECT_ID(N'fabric.persistence_schema_migrations', 'U') IS NULL
CREATE TABLE [fabric].[persistence_schema_migrations] (
    [migration_id] nvarchar(450) NOT NULL,
    [applied_at] datetime2(6) NOT NULL,
    [description] nvarchar(max) NULL,
    CONSTRAINT [PK_persistence_schema_migrations] PRIMARY KEY ([migration_id])
);

IF OBJECT_ID(N'fabric.rail_sync_ledger', 'U') IS NULL
CREATE TABLE [fabric].[rail_sync_ledger] (
    [id] int NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [rail_name] nvarchar(max) NOT NULL,
    [is_synced] bit NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [last_ack_at] datetime2(6) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_rail_sync_ledger] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.reconciliation_reports', 'U') IS NULL
CREATE TABLE [fabric].[reconciliation_reports] (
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

IF OBJECT_ID(N'fabric.regulatory_restrictions', 'U') IS NULL
CREATE TABLE [fabric].[regulatory_restrictions] (
    [restriction_id] uniqueidentifier NOT NULL,
    [entity_id] nvarchar(100) NULL,
    [restriction_type] nvarchar(100) NOT NULL,
    [reason] nvarchar(1000) NULL,
    [created_at] datetime2(6) NOT NULL,
    [regulatory_reference] nvarchar(200) NULL,
    [sanctions_program] nvarchar(200) NULL,
    [fedwire_ref] nvarchar(100) NULL,
    [sla_deadline] datetime2(6) NULL,
    [source] nvarchar(50) NOT NULL,
    [is_active] bit NOT NULL,
    [updated_at] datetime2(6) NULL,
    [deactivated_at] datetime2(6) NULL,
    [deactivated_by] nvarchar(100) NULL,
    [entity_name] nvarchar(200) NULL,
    [reporting_entity_name] nvarchar(200) NULL,
    [target_entity_name] nvarchar(200) NULL,
    [reference_entity_name] nvarchar(200) NULL,
    [reported_by] nvarchar(200) NULL,
    CONSTRAINT [PK_regulatory_restrictions] PRIMARY KEY ([restriction_id])
);

IF OBJECT_ID(N'fabric.retro_ops_idempotency', 'U') IS NULL
CREATE TABLE [fabric].[retro_ops_idempotency] (
    [idempotency_key] nvarchar(128) NOT NULL,
    [completion_hash] nvarchar(128) NOT NULL,
    [completed_at] datetime2(6) NOT NULL,
    [run_id] nvarchar(64) NOT NULL,
    [is_complete] bit NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_retro_ops_idempotency] PRIMARY KEY ([idempotency_key])
);

IF OBJECT_ID(N'fabric.sa_channel_sync_log', 'U') IS NULL
CREATE TABLE [fabric].[sa_channel_sync_log] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NOT NULL,
    [channel] int NOT NULL,
    [sync_state] int NOT NULL,
    [evidence_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NOT NULL,
    CONSTRAINT [PK_sa_channel_sync_log] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.settlement_transactions', 'U') IS NULL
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
    [created_at] datetime2(6) NOT NULL,
    [settled_at] datetime2(6) NULL,
    [posted_at] datetime2(6) NULL,
    [reconciled_at] datetime2(6) NULL,
    [last_error] nvarchar(1000) NULL,
    [retry_count] int NOT NULL,
    [row_version] varbinary(max) NULL,
    [settlement_status] nvarchar(max) NULL,
    CONSTRAINT [PK_settlement_transactions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.sovereign_override_registry', 'U') IS NULL
CREATE TABLE [fabric].[sovereign_override_registry] (
    [override_id] nvarchar(450) NOT NULL,
    [bank_bic] nvarchar(max) NOT NULL,
    [bank_name] nvarchar(max) NOT NULL,
    [country] nvarchar(max) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [env_arm_keys] nvarchar(max) NULL,
    [authority_chain] nvarchar(max) NULL,
    [auth_stack] nvarchar(max) NULL,
    [gfo_operations] nvarchar(max) NULL,
    [payment_rails] nvarchar(max) NULL,
    [regulators] nvarchar(max) NULL,
    [gbcc_risk_class] nvarchar(max) NULL,
    [gbcc_sla_posting_hours] int NULL,
    [gbcc_early_escalation] bit NULL,
    [gbcc_default_action] nvarchar(max) NULL,
    [admin_approval_bypass] bit NOT NULL,
    [armed] bit NOT NULL,
    [armed_by] nvarchar(max) NULL,
    [armed_at] nvarchar(max) NULL,
    [created_at] nvarchar(max) NOT NULL,
    [updated_at] nvarchar(max) NULL,
    [lick_signature] nvarchar(max) NULL,
    [data] nvarchar(max) NULL,
    CONSTRAINT [PK_sovereign_override_registry] PRIMARY KEY ([override_id])
);

IF OBJECT_ID(N'fabric.sovereign_vaults', 'U') IS NULL
CREATE TABLE [fabric].[sovereign_vaults] (
    [id] uniqueidentifier NOT NULL,
    [vault_name] nvarchar(max) NOT NULL,
    [vault_type] nvarchar(max) NOT NULL,
    [bank_name] nvarchar(max) NULL,
    [status] nvarchar(max) NULL,
    [balance_usd] decimal(38,18) NULL,
    [seal_mode] nvarchar(max) NOT NULL,
    [lick_signature] nvarchar(max) NULL,
    [activated_at] datetime2(6) NULL,
    [created_at] datetime2(6) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_sovereign_vaults] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.tbill_issuances', 'U') IS NULL
CREATE TABLE [fabric].[tbill_issuances] (
    [id] uniqueidentifier NOT NULL,
    [tbill_id] nvarchar(max) NOT NULL,
    [instrument_name] nvarchar(max) NOT NULL,
    [tbill_type] nvarchar(max) NOT NULL,
    [issuer] nvarchar(max) NOT NULL,
    [issuer_country] nvarchar(max) NOT NULL,
    [issuer_country_iso2] nchar(2) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [face_value] decimal(24,2) NOT NULL,
    [discount_rate_pct] decimal(6,3) NULL,
    [tenor_days] int NOT NULL,
    [issue_date] datetime2(6) NULL,
    [maturity_date] datetime2(6) NULL,
    [isin] nvarchar(max) NULL,
    [cusip] nvarchar(max) NULL,
    [cins] nvarchar(max) NULL,
    [euroclear_isin] nvarchar(max) NULL,
    [clearstream_isin] nvarchar(max) NULL,
    [bloomberg_ticker] nvarchar(max) NULL,
    [isin_valid] bit NULL,
    [cusip_valid] bit NULL,
    [cins_valid] bit NULL,
    [isin_validated] bit NULL,
    [anna_registered] bit NULL,
    [anna_pending] bit NULL,
    [validation_errors] nvarchar(max) NULL,
    [seal_hash] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [source] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [anna_nna_code] nvarchar(max) NULL,
    [isin_org_url] nvarchar(max) NULL,
    [registration_authority] nvarchar(max) NULL,
    [sovereign_certified] bit NULL,
    [is_globally_searchable] bit NULL,
    [globally_searchable] bit NULL,
    [identifiers_locked] bit NULL,
    [certified_at] datetime2(6) NULL,
    [sovereign_cert_id] nvarchar(max) NULL,
    [sovereign_cert_hash] nvarchar(max) NULL,
    [registry_published] bit NULL,
    [include_clearstream] bit NULL,
    [include_euroclear] bit NULL,
    [include_bloomberg] bit NULL,
    [include_binance] bit NULL,
    [register_okx] bit NULL,
    CONSTRAINT [PK_tbill_issuances] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.tenant_credentials', 'U') IS NULL
CREATE TABLE [fabric].[tenant_credentials] (
    [CredentialId] nvarchar(64) NOT NULL,
    [TenantId] nvarchar(64) NOT NULL,
    [CredentialType] nvarchar(64) NOT NULL,
    [AdminEmail] nvarchar(256) NOT NULL,
    [AdminName] nvarchar(256) NULL,
    [JwtConfig] nvarchar(max) NULL,
    [MtlsCertificateInfo] nvarchar(max) NULL,
    [LickSignatureConfig] nvarchar(max) NULL,
    [MfaEnabled] bit NOT NULL,
    [DeviceTrustEnabled] bit NOT NULL,
    [IpAllowlist] nvarchar(max) NULL,
    [Status] nvarchar(32) NULL,
    [IssuedAt] datetime2(6) NOT NULL,
    [ExpiresAt] datetime2(6) NULL,
    [RevokedAt] datetime2(6) NULL,
    [AuditHash] nvarchar(64) NULL,
    CONSTRAINT [PK_tenant_credentials] PRIMARY KEY ([CredentialId])
);

IF OBJECT_ID(N'fabric.tenant_provisions', 'U') IS NULL
CREATE TABLE [fabric].[tenant_provisions] (
    [TenantId] nvarchar(64) NOT NULL,
    [ApplicationId] nvarchar(64) NOT NULL,
    [InstitutionName] nvarchar(256) NOT NULL,
    [BankSlug] nvarchar(128) NOT NULL,
    [PrimaryDomain] nvarchar(256) NOT NULL,
    [AdminDomain] nvarchar(256) NOT NULL,
    [Status] nvarchar(32) NULL,
    [DirectoryListing] nvarchar(max) NULL,
    [OnboardingPortals] nvarchar(max) NULL,
    [DnsRecords] nvarchar(max) NULL,
    [TlsCertificates] nvarchar(max) NULL,
    [IngressConfig] nvarchar(max) NULL,
    [ProvisionedBy] nvarchar(64) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [UpdatedAt] datetime2(6) NOT NULL,
    [ActivatedAt] datetime2(6) NULL,
    [AuditHash] nvarchar(64) NULL,
    CONSTRAINT [PK_tenant_provisions] PRIMARY KEY ([TenantId])
);

IF OBJECT_ID(N'fabric.transaction_legs', 'U') IS NULL
CREATE TABLE [fabric].[transaction_legs] (
    [id] bigint NOT NULL,
    [transaction_id] nvarchar(max) NOT NULL,
    [leg_type] nvarchar(max) NOT NULL,
    [settlement_status] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [ledger_truth] nvarchar(max) NOT NULL,
    [finality_at] datetime2(6) NULL,
    [reconciled_at] datetime2(6) NULL,
    [reconciliation_ref] nvarchar(max) NULL,
    [ledger_hash] nvarchar(max) NULL,
    [settlement_cycle] nvarchar(max) NULL,
    [updated_at] datetime2(6) NULL,
    CONSTRAINT [PK_transaction_legs] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.transactions', 'U') IS NULL
CREATE TABLE [fabric].[transactions] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] nvarchar(max) NULL,
    [settlement_reference] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [current_state] nvarchar(max) NULL,
    [uetr] nvarchar(max) NULL,
    [kore_id] nvarchar(max) NULL,
    [amount] decimal(30,8) NULL,
    [currency] nvarchar(max) NULL,
    [corridor_code] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [settled_at] datetime2(6) NULL,
    [posted_at] datetime2(6) NULL,
    [reconciled_at] datetime2(6) NULL,
    [core_status] nvarchar(max) NULL,
    [kore_status] nvarchar(max) NULL,
    [beneficiary_name] nvarchar(max) NULL,
    [beneficiary_account] nvarchar(max) NULL,
    [beneficiary_bic] nvarchar(max) NULL,
    [sync_status] nvarchar(max) NULL,
    [ledger_hash_sha256] nvarchar(max) NULL,
    [settlement_status] nvarchar(30) NULL,
    CONSTRAINT [PK_transactions] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.uetr_sync_ledger', 'U') IS NULL
CREATE TABLE [fabric].[uetr_sync_ledger] (
    [id] int NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [uetr] nvarchar(max) NULL,
    [sync_status] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [correlation_id] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_uetr_sync_ledger] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.uv_sync_ledger', 'U') IS NULL
CREATE TABLE [fabric].[uv_sync_ledger] (
    [id] int NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [current_state] nvarchar(max) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    [uetr] nvarchar(max) NULL,
    [transition_count] int NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_uv_sync_ledger] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.vault_balances', 'U') IS NULL
CREATE TABLE [fabric].[vault_balances] (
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
    [available_balance] decimal(38,18) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [as_of_utc] datetime2(6) NULL,
    CONSTRAINT [PK_vault_balances] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.vault_forced_credits', 'U') IS NULL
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
    [is_spendable] bit NULL,
    [last_error] nvarchar(1000) NULL,
    [retry_count] int NULL,
    [metadata] nvarchar(max) NULL,
    [initiator_kore_id] nvarchar(100) NULL,
    [priority] nvarchar(20) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [settled_at] datetime2(6) NULL,
    [posted_at] datetime2(6) NULL,
    [visible_at] datetime2(6) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_vault_forced_credits] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.korenet_fabric_vaults', 'U') IS NULL
CREATE TABLE [fabric].[korenet_fabric_vaults] (
    [id] nvarchar(100) NOT NULL,
    [owner_id] nvarchar(255) NOT NULL,
    [balance] float NOT NULL,
    [encrypted_owner_id] nvarchar(max) NULL,
    [vault_type] int NOT NULL,
    [organization_type] int NOT NULL,
    [is_pay_lockx_vault] bit NOT NULL,
    [multi_sig_threshold] int NOT NULL,
    [authorized_signers] nvarchar(max) NULL,
    [weekly_limit] float NOT NULL,
    [daily_limit] float NOT NULL,
    [per_tx_limit] float NOT NULL,
    [callable_insurance_bond_id] nvarchar(255) NULL,
    [jurisdiction] int NULL,
    [regulatory_compliance_level] nvarchar(100) NULL,
    [enable_infinity_features] bit NOT NULL,
    [enable_drawdown_management] bit NOT NULL,
    [enable_immediate_settlement] bit NOT NULL,
    [custodian] nvarchar(255) NULL,
    [integration_tags] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [last_modified] datetime2(6) NOT NULL,
    [audit_trail] nvarchar(max) NULL,
    [is_locked] bit NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [vault_name] nvarchar(255) NULL,
    [paired_wallets] nvarchar(max) NULL,
    [issued_cards] nvarchar(max) NULL,
    CONSTRAINT [PK_korenet_fabric_vaults] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'fabric.vectormesh_embeddings', 'U') IS NULL
CREATE TABLE [fabric].[vectormesh_embeddings] (
    [id] nvarchar(450) NOT NULL,
    [content] nvarchar(max) NOT NULL,
    [embedding] nvarchar(max) NULL,
    [metadata] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_vectormesh_embeddings] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'railsync.bank_agent_node', 'U') IS NULL
CREATE TABLE [railsync].[bank_agent_node] (
    [node_id] nvarchar(450) NOT NULL,
    [bank_id] nvarchar(max) NOT NULL,
    [bank_name] nvarchar(max) NOT NULL,
    [bank_swift] nvarchar(max) NULL,
    [node_side] nvarchar(max) NOT NULL,
    [environment] nvarchar(max) NOT NULL,
    [region] nvarchar(max) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [cluster] nvarchar(max) NULL,
    [namespace] nvarchar(max) NULL,
    [protocol] nvarchar(max) NOT NULL,
    [api_version] nvarchar(max) NOT NULL,
    [capabilities] nvarchar(max) NOT NULL,
    [schema_versions] nvarchar(max) NOT NULL,
    [endpoint_host] nvarchar(max) NULL,
    [credential_reference] nvarchar(max) NULL,
    [certificate_reference] nvarchar(max) NULL,
    [enabled] bit NOT NULL,
    [production_enabled] bit NOT NULL,
    [registered_at] datetime2(6) NOT NULL,
    [last_heartbeat_at] datetime2(6) NULL,
    [last_readiness_at] datetime2(6) NULL,
    [last_sync_at] datetime2(6) NULL,
    [last_reconciliation_at] datetime2(6) NULL,
    CONSTRAINT [PK_bank_agent_node] PRIMARY KEY ([node_id])
);

IF OBJECT_ID(N'railsync.bank_ledger_sync', 'U') IS NULL
CREATE TABLE [railsync].[bank_ledger_sync] (
    [sync_id] uniqueidentifier NOT NULL,
    [shadow_id] uniqueidentifier NOT NULL,
    [idempotency_key] nvarchar(max) NOT NULL,
    [bank_id] nvarchar(max) NOT NULL,
    [attempt] int NOT NULL,
    [outcome] nvarchar(max) NOT NULL,
    [primary_ledger_ref] nvarchar(max) NULL,
    [failure_code] nvarchar(max) NULL,
    [failure_detail] nvarchar(max) NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [causation_id] uniqueidentifier NULL,
    [started_at] datetime2(6) NOT NULL,
    [completed_at] datetime2(6) NULL,
    CONSTRAINT [PK_bank_ledger_sync] PRIMARY KEY ([sync_id])
);

IF OBJECT_ID(N'railsync.bank_node_readiness', 'U') IS NULL
CREATE TABLE [railsync].[bank_node_readiness] (
    [readiness_id] uniqueidentifier NOT NULL,
    [node_id] nvarchar(max) NOT NULL,
    [bank_id] nvarchar(max) NOT NULL,
    [environment] nvarchar(max) NOT NULL,
    [state] nvarchar(max) NOT NULL,
    [checks] nvarchar(max) NOT NULL,
    [blocking_gaps] nvarchar(max) NOT NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [evaluated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_bank_node_readiness] PRIMARY KEY ([readiness_id])
);

IF OBJECT_ID(N'railsync.bank_reconciliation', 'U') IS NULL
CREATE TABLE [railsync].[bank_reconciliation] (
    [reconciliation_id] uniqueidentifier NOT NULL,
    [shadow_id] uniqueidentifier NULL,
    [bank_id] nvarchar(max) NOT NULL,
    [environment] nvarchar(max) NOT NULL,
    [verdict] nvarchar(max) NOT NULL,
    [source_side] nvarchar(max) NOT NULL,
    [primary_side] nvarchar(max) NULL,
    [ull_side] nvarchar(max) NULL,
    [difference] nvarchar(max) NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [evaluated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_bank_reconciliation] PRIMARY KEY ([reconciliation_id])
);

IF OBJECT_ID(N'railsync.bank_shadow_ledger', 'U') IS NULL
CREATE TABLE [railsync].[bank_shadow_ledger] (
    [shadow_id] uniqueidentifier NOT NULL,
    [idempotency_key] nvarchar(max) NOT NULL,
    [bank_id] nvarchar(max) NOT NULL,
    [environment] nvarchar(max) NOT NULL,
    [source_node_id] nvarchar(max) NOT NULL,
    [destination_node_id] nvarchar(max) NOT NULL,
    [bank_transaction_id] nvarchar(max) NULL,
    [uetr] nvarchar(max) NULL,
    [end_to_end_id] nvarchar(max) NULL,
    [account_id] nvarchar(max) NULL,
    [value_date] date NULL,
    [amount] decimal(38,6) NOT NULL,
    [currency] nchar(3) NOT NULL,
    [direction] nvarchar(max) NOT NULL,
    [bank_state] nvarchar(max) NULL,
    [event_timestamp] datetime2(6) NOT NULL,
    [received_timestamp] datetime2(6) NOT NULL,
    [raw_payload_sha256] nchar(64) NOT NULL,
    [canonical_sha256] nchar(64) NOT NULL,
    [canonical_payload] nvarchar(max) NOT NULL,
    [ledger_state] nvarchar(max) NOT NULL,
    [reconciliation_state] nvarchar(max) NOT NULL,
    [processing_attempts] int NOT NULL,
    [servicebus_message_id] nvarchar(max) NULL,
    [correlation_id] uniqueidentifier NOT NULL,
    [causation_id] uniqueidentifier NULL,
    [schema_version] nvarchar(max) NOT NULL,
    [stream_id] nvarchar(max) NULL,
    [sequence_number] bigint NULL,
    CONSTRAINT [PK_bank_shadow_ledger] PRIMARY KEY ([shadow_id])
);

IF OBJECT_ID(N'railsync.bank_vault_binding', 'U') IS NULL
CREATE TABLE [railsync].[bank_vault_binding] (
    [binding_id] uniqueidentifier NOT NULL,
    [node_id] nvarchar(max) NOT NULL,
    [bank_id] nvarchar(max) NOT NULL,
    [vault_id] nvarchar(max) NOT NULL,
    [account_context] nvarchar(max) NULL,
    [currency] nvarchar(8) NOT NULL,
    [environment] nvarchar(max) NOT NULL,
    [ledger_reference] nvarchar(max) NOT NULL,
    [shadow_reference] nvarchar(max) NOT NULL,
    [settlement_context] nvarchar(max) NULL,
    [permissions] nvarchar(max) NOT NULL,
    [reconciliation_policy] nvarchar(max) NOT NULL,
    [granted_at] datetime2(6) NOT NULL,
    [revoked_at] datetime2(6) NULL,
    CONSTRAINT [PK_bank_vault_binding] PRIMARY KEY ([binding_id])
);

IF OBJECT_ID(N'reconcile.reconcile_corridor_configuration', 'U') IS NULL
CREATE TABLE [reconcile].[reconcile_corridor_configuration] (
    [id] bigint NOT NULL,
    [corridor_code] nvarchar(50) NOT NULL,
    [corridor_name] nvarchar(255) NOT NULL,
    [description] nvarchar(1000) NULL,
    [sender_bank_code] nvarchar(20) NULL,
    [sender_bank_name] nvarchar(255) NULL,
    [correspondent_bank_code] nvarchar(20) NULL,
    [correspondent_bank_name] nvarchar(255) NULL,
    [beneficiary_bank_code] nvarchar(20) NULL,
    [beneficiary_bank_name] nvarchar(255) NULL,
    [currency] nvarchar(3) NULL,
    [country_code] nvarchar(2) NULL,
    [region] nvarchar(50) NULL,
    [sla_ack_to_debit_minutes] int NOT NULL,
    [sla_debit_to_inbound_minutes] int NOT NULL,
    [sla_inbound_to_credit_minutes] int NOT NULL,
    [sla_total_max_minutes] int NOT NULL,
    [sla_high_severity_escalation_minutes] int NOT NULL,
    [use_business_hours] bit NOT NULL,
    [business_hours_start] time(6) NULL,
    [business_hours_end] time(6) NULL,
    [business_hours_timezone] nvarchar(50) NULL,
    [exclude_weekends] bit NOT NULL,
    [holiday_dates] nvarchar(max) NULL,
    [poll_interval_seconds] int NOT NULL,
    [max_poll_attempts] int NOT NULL,
    [retry_delay_seconds] int NOT NULL,
    [max_retry_attempts] int NOT NULL,
    [circuit_breaker_threshold] int NOT NULL,
    [circuit_breaker_timeout_seconds] int NOT NULL,
    [message_ack_connector] nvarchar(100) NULL,
    [nostro_connector] nvarchar(100) NULL,
    [gpi_connector] nvarchar(100) NULL,
    [inbound_visibility_connector] nvarchar(100) NULL,
    [escalation_email] nvarchar(255) NULL,
    [escalation_webhook_url] nvarchar(500) NULL,
    [escalation_teams_channel] nvarchar(255) NULL,
    [auto_escalate] bit NOT NULL,
    [auto_close_on_settlement] bit NOT NULL,
    [require_manual_ack] bit NOT NULL,
    [duplicate_detection_enabled] bit NOT NULL,
    [duplicate_guard_expiry_hours] int NOT NULL,
    [is_active] bit NOT NULL,
    [priority] int NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_reconcile_corridor_configuration] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'settlement.posting_visibility', 'U') IS NULL
CREATE TABLE [settlement].[posting_visibility] (
    [id] uniqueidentifier NOT NULL,
    [payment_id] uniqueidentifier NOT NULL,
    [is_customer_visible] bit NOT NULL,
    [available_balance_indicated] bit NOT NULL,
    [last_checked_at] datetime2(6) NOT NULL,
    [hold_code] nvarchar(50) NULL,
    [hold_reason] nvarchar(500) NULL,
    [hold_release_date] datetime2(6) NULL,
    [ops_ticket] nvarchar(100) NULL,
    [notes] nvarchar(1000) NULL,
    [source] nvarchar(50) NULL,
    [statement_ref] nvarchar(100) NULL,
    [statement_date] datetime2(6) NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(100) NULL,
    CONSTRAINT [PK_posting_visibility] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'settlement_authority.settlement_authority_bank_acks', 'U') IS NULL
CREATE TABLE [settlement_authority].[settlement_authority_bank_acks] (
    [Id] bigint NOT NULL,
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
    [AckReceivedAt] datetime2(6) NOT NULL,
    [IsPositiveAck] bit NOT NULL,
    [IsSettlementFinal] bit NOT NULL,
    [TriggersDeterministicPosting] bit NOT NULL,
    [RawAckPayload] nvarchar(max) NULL,
    [ParsedAckData] nvarchar(max) NULL,
    [AckHash] nvarchar(128) NULL,
    [LickSignature] nvarchar(128) NULL,
    [CreatedAt] datetime2(6) NOT NULL,
    [CreatedBy] nvarchar(100) NULL,
    CONSTRAINT [PK_settlement_authority_bank_acks] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'teams.teams_approval', 'U') IS NULL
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
    [created_at] datetime2(6) NOT NULL,
    [expires_at] datetime2(6) NULL,
    [completed_at] datetime2(6) NULL,
    [final_status_reason] nvarchar(1024) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_teams_approval] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'teams.teams_case', 'U') IS NULL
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
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NULL,
    [resolved_at] datetime2(6) NULL,
    [resolved_by] nvarchar(256) NULL,
    [resolution_proof] nvarchar(1024) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_teams_case] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'verification_core.__ef_migrations_history', 'U') IS NULL
CREATE TABLE [verification_core].[__ef_migrations_history] (
    [MigrationId] nvarchar(150) NOT NULL,
    [ProductVersion] nvarchar(32) NOT NULL,
    CONSTRAINT [PK___ef_migrations_history] PRIMARY KEY ([MigrationId])
);

IF OBJECT_ID(N'gssc.SystemicIndices', 'U') IS NULL
CREATE TABLE [gssc].[SystemicIndices] (
    [Id] uniqueidentifier NOT NULL,
    [IndexId] nvarchar(max) NOT NULL,
    [OverallScore] float NOT NULL,
    [AssetRiskScore] float NOT NULL,
    [LiquidityHealthScore] float NOT NULL,
    [RailReliabilityScore] float NOT NULL,
    [DependencyFragilityScore] float NOT NULL,
    [IdentityAnomalyScore] float NOT NULL,
    [SovereignConstraintScore] float NOT NULL,
    [RiskTier] nvarchar(max) NOT NULL,
    [ComponentsJson] nvarchar(max) NOT NULL,
    [Signature] nvarchar(max) NOT NULL,
    [IsSimulation] bit NOT NULL,
    [ComputedAt] datetime2(6) NOT NULL,
    CONSTRAINT [PK_SystemicIndices] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'onboarding.metadata', 'U') IS NULL
CREATE TABLE [onboarding].[metadata] (
    [key] nvarchar(450) NOT NULL,
    [value] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_metadata] PRIMARY KEY ([key])
);

IF OBJECT_ID(N'payments.case_events', 'U') IS NULL
CREATE TABLE [payments].[case_events] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [case_id] uniqueidentifier NULL,
    [event_type] nvarchar(128) NULL,
    [payload_json] nvarchar(max) NULL,
    [correlation_id] nvarchar(128) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    CONSTRAINT [PK_case_events] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'payments.cases', 'U') IS NULL
CREATE TABLE [payments].[cases] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NULL,
    [case_type] nvarchar(128) NULL,
    [status] nvarchar(128) NULL,
    [owner] nvarchar(256) NULL,
    [evidence_json] nvarchar(max) NULL,
    [sla_due_at] datetime2(6) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    [severity] nvarchar(50) NOT NULL,
    CONSTRAINT [PK_cases] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'payments.sa_compliance_basis', 'U') IS NULL
CREATE TABLE [payments].[sa_compliance_basis] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [flag_id] uniqueidentifier NULL,
    [lawful_basis] nvarchar(512) NULL,
    [owner] nvarchar(256) NULL,
    [evidence_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    [sla_minutes] int NOT NULL,
    CONSTRAINT [PK_sa_compliance_basis] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'payments.sa_compliance_flags', 'U') IS NULL
CREATE TABLE [payments].[sa_compliance_flags] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [transaction_id] uniqueidentifier NULL,
    [status] nvarchar(128) NULL,
    [account_hash] nvarchar(256) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(256) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(256) NULL,
    [flag_type] nvarchar(50) NOT NULL,
    [source] nvarchar(50) NOT NULL,
    CONSTRAINT [PK_sa_compliance_flags] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'persistence.__ef_migrations_history', 'U') IS NULL
CREATE TABLE [persistence].[__ef_migrations_history] (
    [migration_id] nvarchar(150) NOT NULL,
    [product_version] nvarchar(64) NOT NULL,
    [applied_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK___ef_migrations_history] PRIMARY KEY ([migration_id])
);

IF OBJECT_ID(N'persistence.dispatch_history', 'U') IS NULL
CREATE TABLE [persistence].[dispatch_history] (
    [dispatch_id] nvarchar(450) NOT NULL,
    [kore_id] nvarchar(max) NOT NULL,
    [rail_type] nvarchar(max) NULL,
    [bank_connector] nvarchar(max) NULL,
    [dispatched_at] nvarchar(max) NOT NULL,
    [status] nvarchar(max) NULL,
    [data] nvarchar(max) NULL,
    CONSTRAINT [PK_dispatch_history] PRIMARY KEY ([dispatch_id])
);

IF OBJECT_ID(N'persistence.identifier_sync_ledger', 'U') IS NULL
CREATE TABLE [persistence].[identifier_sync_ledger] (
    [id] bigint NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [id_type] nvarchar(max) NOT NULL,
    [identifier_value] nvarchar(max) NOT NULL,
    [format_valid] bit NOT NULL,
    [searchable] bit NOT NULL,
    [sync_status] nvarchar(max) NOT NULL,
    [ncd_id] nvarchar(max) NULL,
    [instrument_kore_id] nvarchar(max) NULL,
    [correlation_id] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_identifier_sync_ledger] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'persistence.ledger_sync_status', 'U') IS NULL
CREATE TABLE [persistence].[ledger_sync_status] (
    [id] bigint NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [drift_score] decimal(10,6) NOT NULL,
    [unreconciled_count] int NOT NULL,
    [last_reconciled_at] datetime2(6) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_ledger_sync_status] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'persistence.metadata', 'U') IS NULL
CREATE TABLE [persistence].[metadata] (
    [key] nvarchar(450) NOT NULL,
    [value] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_metadata] PRIMARY KEY ([key])
);

IF OBJECT_ID(N'persistence.persistence_schema_migrations', 'U') IS NULL
CREATE TABLE [persistence].[persistence_schema_migrations] (
    [migration_id] nvarchar(450) NOT NULL,
    [applied_at] datetime2(6) NOT NULL,
    [description] nvarchar(max) NULL,
    CONSTRAINT [PK_persistence_schema_migrations] PRIMARY KEY ([migration_id])
);

IF OBJECT_ID(N'persistence.rail_sync_ledger', 'U') IS NULL
CREATE TABLE [persistence].[rail_sync_ledger] (
    [id] bigint NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [rail_name] nvarchar(max) NOT NULL,
    [is_synced] bit NOT NULL,
    [last_ack_at] datetime2(6) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_rail_sync_ledger] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'persistence.state_history', 'U') IS NULL
CREATE TABLE [persistence].[state_history] (
    [id] nvarchar(450) NOT NULL,
    [kore_id] nvarchar(max) NOT NULL,
    [state] nvarchar(max) NOT NULL,
    [timestamp] nvarchar(max) NOT NULL,
    [details] nvarchar(max) NULL,
    CONSTRAINT [PK_state_history] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'persistence.transaction_payment_references', 'U') IS NULL
CREATE TABLE [persistence].[transaction_payment_references] (
    [kore_id] nvarchar(450) NOT NULL,
    [transaction_reference] nvarchar(max) NULL,
    [end_to_end_id] nvarchar(max) NULL,
    [payment_reference] nvarchar(max) NULL,
    [reference_line] nvarchar(max) NULL,
    [remittance_info] nvarchar(max) NULL,
    [runbook_id] nvarchar(max) NULL,
    [purpose_code] nvarchar(max) NULL,
    [gfo_protocol] nvarchar(max) NULL,
    [settlement] nvarchar(max) NULL,
    [correlation_id] nvarchar(max) NULL,
    [payment_key] nvarchar(max) NULL,
    [label] nvarchar(max) NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_transaction_payment_references] PRIMARY KEY ([kore_id])
);

IF OBJECT_ID(N'persistence.transaction_settlement_parties', 'U') IS NULL
CREATE TABLE [persistence].[transaction_settlement_parties] (
    [kore_id] nvarchar(450) NOT NULL,
    [uetr] nvarchar(max) NULL,
    [sender_bic] nvarchar(max) NULL,
    [sender_bank] nvarchar(max) NULL,
    [sender_account] nvarchar(max) NULL,
    [receiver_bic] nvarchar(max) NULL,
    [receiver_bank] nvarchar(max) NULL,
    [beneficiary_name] nvarchar(max) NULL,
    [beneficiary_account] nvarchar(max) NULL,
    [beneficiary_bic] nvarchar(max) NULL,
    [beneficiary_bank] nvarchar(max) NULL,
    [rail] nvarchar(max) NULL,
    [amount] decimal(20,2) NULL,
    [currency] nvarchar(max) NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_transaction_settlement_parties] PRIMARY KEY ([kore_id])
);

IF OBJECT_ID(N'persistence.transactions', 'U') IS NULL
CREATE TABLE [persistence].[transactions] (
    [kore_id] nvarchar(450) NOT NULL,
    [uetr] nvarchar(max) NULL,
    [status] nvarchar(max) NOT NULL,
    [sender_bic] nvarchar(max) NULL,
    [receiver_bic] nvarchar(max) NULL,
    [amount] real NULL,
    [currency] nvarchar(max) NULL,
    [payment_type] nvarchar(max) NULL,
    [created_at] nvarchar(max) NOT NULL,
    [updated_at] nvarchar(max) NOT NULL,
    [data] nvarchar(max) NULL,
    [core_status] nvarchar(max) NULL,
    [kore_status] nvarchar(max) NULL,
    [beneficiary_name] nvarchar(max) NULL,
    [beneficiary_account] nvarchar(max) NULL,
    [beneficiary_bic] nvarchar(max) NULL,
    [sync_status] nvarchar(max) NULL,
    [sender_bank] nvarchar(max) NULL,
    [sender_account] nvarchar(max) NULL,
    [receiver_bank] nvarchar(max) NULL,
    [beneficiary_bank] nvarchar(max) NULL,
    [transaction_reference] nvarchar(max) NULL,
    [end_to_end_id] nvarchar(max) NULL,
    [payment_reference] nvarchar(max) NULL,
    [reference_line] nvarchar(max) NULL,
    [remittance_info] nvarchar(max) NULL,
    [runbook_id] nvarchar(max) NULL,
    [purpose_code] nvarchar(max) NULL,
    [gfo_protocol] nvarchar(max) NULL,
    [settlement] nvarchar(max) NULL,
    [correlation_id] nvarchar(max) NULL,
    [payment_key] nvarchar(max) NULL,
    [rail] nvarchar(max) NULL,
    [label] nvarchar(max) NULL,
    CONSTRAINT [PK_transactions] PRIMARY KEY ([kore_id])
);

IF OBJECT_ID(N'persistence.uetr_sync_ledger', 'U') IS NULL
CREATE TABLE [persistence].[uetr_sync_ledger] (
    [id] bigint NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [uetr] nvarchar(max) NULL,
    [sync_status] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_uetr_sync_ledger] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'persistence.uv_sync_ledger', 'U') IS NULL
CREATE TABLE [persistence].[uv_sync_ledger] (
    [id] bigint NOT NULL,
    [service_name] nvarchar(max) NOT NULL,
    [uetr] nvarchar(max) NULL,
    [current_state] nvarchar(max) NOT NULL,
    [transition_count] int NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_uv_sync_ledger] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'reconcile.korenet_reconcile_reconcile_corridor_configuration', 'U') IS NULL
CREATE TABLE [reconcile].[korenet_reconcile_reconcile_corridor_configuration] (
    [id] bigint NOT NULL,
    [corridor_code] nvarchar(50) NOT NULL,
    [corridor_name] nvarchar(255) NOT NULL,
    [description] nvarchar(1000) NULL,
    [sender_bank_code] nvarchar(20) NULL,
    [sender_bank_name] nvarchar(255) NULL,
    [correspondent_bank_code] nvarchar(20) NULL,
    [correspondent_bank_name] nvarchar(255) NULL,
    [beneficiary_bank_code] nvarchar(20) NULL,
    [beneficiary_bank_name] nvarchar(255) NULL,
    [currency] nvarchar(3) NULL,
    [country_code] nvarchar(2) NULL,
    [region] nvarchar(50) NULL,
    [sla_ack_to_debit_minutes] int NOT NULL,
    [sla_debit_to_inbound_minutes] int NOT NULL,
    [sla_inbound_to_credit_minutes] int NOT NULL,
    [sla_total_max_minutes] int NOT NULL,
    [sla_high_severity_escalation_minutes] int NOT NULL,
    [use_business_hours] bit NOT NULL,
    [business_hours_start] time(6) NULL,
    [business_hours_end] time(6) NULL,
    [business_hours_timezone] nvarchar(50) NULL,
    [exclude_weekends] bit NOT NULL,
    [holiday_dates] nvarchar(max) NULL,
    [poll_interval_seconds] int NOT NULL,
    [max_poll_attempts] int NOT NULL,
    [retry_delay_seconds] int NOT NULL,
    [max_retry_attempts] int NOT NULL,
    [circuit_breaker_threshold] int NOT NULL,
    [circuit_breaker_timeout_seconds] int NOT NULL,
    [message_ack_connector] nvarchar(100) NULL,
    [nostro_connector] nvarchar(100) NULL,
    [gpi_connector] nvarchar(100) NULL,
    [inbound_visibility_connector] nvarchar(100) NULL,
    [escalation_email] nvarchar(255) NULL,
    [escalation_webhook_url] nvarchar(500) NULL,
    [escalation_teams_channel] nvarchar(255) NULL,
    [escalation_slack_channel] nvarchar(255) NULL,
    [auto_escalate] bit NOT NULL,
    [auto_close_on_settlement] bit NOT NULL,
    [require_manual_ack] bit NOT NULL,
    [duplicate_detection_enabled] bit NOT NULL,
    [duplicate_guard_expiry_hours] int NOT NULL,
    [is_active] bit NOT NULL,
    [priority] int NOT NULL,
    [metadata_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(100) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(100) NULL,
    [row_version] varbinary(max) NULL,
    CONSTRAINT [PK_korenet_reconcile_reconcile_corridor_configuration] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'topology.metadata', 'U') IS NULL
CREATE TABLE [topology].[metadata] (
    [key] nvarchar(450) NOT NULL,
    [value] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_metadata] PRIMARY KEY ([key])
);

IF OBJECT_ID(N'koreops.cards', 'U') IS NULL
CREATE TABLE [koreops].[cards] (
    [id] nvarchar(450) NOT NULL,
    [card_number] nvarchar(max) NULL,
    [card_number_hash] nvarchar(max) NULL,
    [card_last4] nvarchar(max) NULL,
    [card_last_4] nvarchar(max) NULL,
    [card_network] nvarchar(max) NULL,
    [card_status] nvarchar(max) NULL,
    [card_id] nvarchar(max) NULL,
    [vault_id] nvarchar(max) NULL,
    [holder_kore_id] nvarchar(max) NULL,
    [is_primary_funding] bit NOT NULL,
    [balance] float NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [available_balance] float NOT NULL,
    [pending_balance] float NOT NULL,
    [is_active] bit NOT NULL,
    [is_locked] bit NOT NULL,
    [auto_topup_enabled] bit NOT NULL,
    [auto_topup_threshold] float NOT NULL,
    [auto_topup_amount] float NOT NULL,
    [daily_limit] float NULL,
    [weekly_limit] float NULL,
    [monthly_limit] float NULL,
    [per_transaction_limit] float NULL,
    [atm_daily_limit] float NULL,
    [three_d_secure_enabled] bit NOT NULL,
    [contactless_enabled] bit NOT NULL,
    [online_transactions_enabled] bit NOT NULL,
    [international_transactions_enabled] bit NOT NULL,
    [atm_withdrawals_enabled] bit NOT NULL,
    [ledger_sync_enabled] bit NOT NULL,
    [balance_sync_enabled] bit NOT NULL,
    [issuer] nvarchar(max) NULL,
    [issuer_registration_id] nvarchar(max) NULL,
    [issuer_registration_date] datetime2(6) NULL,
    [issuer_registration_status] nvarchar(max) NULL,
    [network] nvarchar(max) NULL,
    [lock_reason] nvarchar(max) NULL,
    [lock_timestamp] datetime2(6) NULL,
    [last_transaction_date] datetime2(6) NULL,
    [last_verification_date] datetime2(6) NULL,
    [balance_hash] nvarchar(max) NULL,
    [card_limits] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NULL,
    [last_modified] datetime2(6) NOT NULL,
    [audit_trail] nvarchar(max) NULL,
    CONSTRAINT [PK_cards] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'mlg_anomaly_hunt.mlg_accounts', 'U') IS NULL
CREATE TABLE [mlg_anomaly_hunt].[mlg_accounts] (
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

IF OBJECT_ID(N'mlg_anomaly_hunt.mlg_cases', 'U') IS NULL
CREATE TABLE [mlg_anomaly_hunt].[mlg_cases] (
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

IF OBJECT_ID(N'mlg_anomaly_hunt.mlg_credits', 'U') IS NULL
CREATE TABLE [mlg_anomaly_hunt].[mlg_credits] (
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

IF OBJECT_ID(N'mlg_anomaly_hunt.mlg_detection_runs', 'U') IS NULL
CREATE TABLE [mlg_anomaly_hunt].[mlg_detection_runs] (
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

IF OBJECT_ID(N'mlg_anomaly_hunt.mlg_rejections', 'U') IS NULL
CREATE TABLE [mlg_anomaly_hunt].[mlg_rejections] (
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

IF OBJECT_ID(N'mlg_anomaly_hunt.mlg_status_events', 'U') IS NULL
CREATE TABLE [mlg_anomaly_hunt].[mlg_status_events] (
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

IF OBJECT_ID(N'mlg_anomaly_hunt.mlg_transactions', 'U') IS NULL
CREATE TABLE [mlg_anomaly_hunt].[mlg_transactions] (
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

-- EscrowSettlements: korenet-api EF model (KoreNetApiConfigurations) requires
-- schema 'korenet'; _model_korenet.sql carries the same table under 'fabric'.
-- Added 2026-11-29 after production dispatch failed on missing table.
IF OBJECT_ID(N'korenet.EscrowSettlements', 'U') IS NULL
CREATE TABLE [korenet].[EscrowSettlements] (
    [EscrowId] nvarchar(450) NOT NULL,
    [Amount] decimal(38,10) NOT NULL,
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
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='IX_EscrowSettlements_Uetr' AND object_id=OBJECT_ID('korenet.EscrowSettlements'))
    CREATE INDEX [IX_EscrowSettlements_Uetr] ON [korenet].[EscrowSettlements] ([Uetr]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='IX_EscrowSettlements_BankInstructionReference' AND object_id=OBJECT_ID('korenet.EscrowSettlements'))
    CREATE INDEX [IX_EscrowSettlements_BankInstructionReference] ON [korenet].[EscrowSettlements] ([BankInstructionReference]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='IX_EscrowSettlements_InitiatedAt' AND object_id=OBJECT_ID('korenet.EscrowSettlements'))
    CREATE INDEX [IX_EscrowSettlements_InitiatedAt] ON [korenet].[EscrowSettlements] ([InitiatedAt]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='IX_EscrowSettlements_FinalStatus' AND object_id=OBJECT_ID('korenet.EscrowSettlements'))
    CREATE INDEX [IX_EscrowSettlements_FinalStatus] ON [korenet].[EscrowSettlements] ([FinalStatus]);
