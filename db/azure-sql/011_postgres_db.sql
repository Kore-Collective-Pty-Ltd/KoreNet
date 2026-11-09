-- postgres-db schema surface generated 2026-10-08T20:25:35.651151+00:00
-- source schemas preserved verbatim; public -> postgres

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_audit') EXEC('CREATE SCHEMA [genesis_audit]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_core') EXEC('CREATE SCHEMA [genesis_core]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_finalization') EXEC('CREATE SCHEMA [genesis_finalization]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_ledger') EXEC('CREATE SCHEMA [genesis_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_remediation') EXEC('CREATE SCHEMA [genesis_remediation]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_reports') EXEC('CREATE SCHEMA [genesis_reports]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='genesis_topology') EXEC('CREATE SCHEMA [genesis_topology]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='globalpipelines') EXEC('CREATE SCHEMA [globalpipelines]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='postgres') EXEC('CREATE SCHEMA [postgres]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='verification_audit') EXEC('CREATE SCHEMA [verification_audit]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='verification_checks') EXEC('CREATE SCHEMA [verification_checks]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='verification_core') EXEC('CREATE SCHEMA [verification_core]');
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='verification_reports') EXEC('CREATE SCHEMA [verification_reports]');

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

IF OBJECT_ID(N'genesis_ledger.vault_balance_entries', 'U') IS NULL
CREATE TABLE [genesis_ledger].[vault_balance_entries] (
    [id] uniqueidentifier NOT NULL,
    [vault_id] uniqueidentifier NOT NULL,
    [vault_name] nvarchar(max) NOT NULL,
    [vault_type] nvarchar(max) NOT NULL,
    [account_id] uniqueidentifier NULL,
    [account_class] nvarchar(max) NULL,
    [currency] nvarchar(max) NOT NULL,
    [entry_type] nvarchar(max) NOT NULL,
    [transaction_type] nvarchar(max) NOT NULL,
    [amount] decimal(28,8) NOT NULL,
    [running_balance] decimal(28,8) NOT NULL,
    [reference] nvarchar(max) NOT NULL,
    [description] nvarchar(max) NOT NULL,
    [counterparty] nvarchar(max) NULL,
    [authorized_by] nvarchar(max) NOT NULL,
    [authorization_ref] nvarchar(max) NOT NULL,
    [detail_json] nvarchar(max) NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_vault_balance_entries] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'genesis_ledger.vault_balances', 'U') IS NULL
CREATE TABLE [genesis_ledger].[vault_balances] (
    [id] uniqueidentifier NOT NULL,
    [vault_id] uniqueidentifier NOT NULL,
    [vault_name] nvarchar(max) NOT NULL,
    [vault_type] nvarchar(max) NOT NULL,
    [currency] nvarchar(max) NOT NULL,
    [balance] decimal(28,8) NOT NULL,
    [last_entry_id] uniqueidentifier NULL,
    [last_updated_at] datetime2(6) NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    CONSTRAINT [PK_vault_balances] PRIMARY KEY ([id])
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

IF OBJECT_ID(N'postgres.Treaties', 'U') IS NULL
CREATE TABLE [postgres].[Treaties] (
    [TreatyId] uniqueidentifier NOT NULL,
    [TreatyName] nvarchar(256) NOT NULL,
    [ParticipantASovereignId] nvarchar(128) NOT NULL,
    [ParticipantAJurisdiction] nvarchar(16) NOT NULL,
    [ParticipantAConstitutionHash] nvarchar(512) NOT NULL,
    [ParticipantBSovereignId] nvarchar(128) NOT NULL,
    [ParticipantBJurisdiction] nvarchar(16) NOT NULL,
    [ParticipantBConstitutionHash] nvarchar(512) NOT NULL,
    [PermittedScopes] nvarchar(512) NOT NULL,
    [RatifiedAt] datetime2(6) NOT NULL,
    [ExpiresAt] datetime2(6) NULL,
    [WithdrawalNoticeDays] int NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [WithdrawalNoticedAt] datetime2(6) NULL,
    [WithdrawalReason] nvarchar(1024) NULL,
    CONSTRAINT [PK_Treaties] PRIMARY KEY ([TreatyId])
);

IF OBJECT_ID(N'postgres.bic_directory', 'U') IS NULL
CREATE TABLE [postgres].[bic_directory] (
    [Id] bigint NOT NULL,
    [InstitutionId] nvarchar(20) NOT NULL,
    [InstitutionName] nvarchar(256) NOT NULL,
    [SwiftBic] nvarchar(11) NOT NULL,
    [Country] nvarchar(10) NOT NULL,
    [Region] nvarchar(5) NOT NULL,
    [PrimaryCurrency] nvarchar(10) NOT NULL,
    [PrimaryConnector] nvarchar(100) NOT NULL,
    [Corridors] nvarchar(max) NULL,
    [Branches] nvarchar(max) NULL,
    [ConnectorTypes] nvarchar(max) NULL,
    [AuthorizedRoles] nvarchar(max) NULL,
    [ProfileStatus] nvarchar(50) NULL,
    [RegisteredTo] nvarchar(256) NULL,
    [RegistrationNumber] nvarchar(50) NULL,
    [KycStatus] nvarchar(50) NULL,
    [KycLevel] nvarchar(50) NULL,
    [AmlStatus] nvarchar(50) NULL,
    [SanctionsScreening] nvarchar(50) NULL,
    [PepScreening] nvarchar(50) NULL,
    [RiskRating] nvarchar(20) NULL,
    [PrincipalSignatoryName] nvarchar(256) NULL,
    [PrincipalSignatoryRole] nvarchar(256) NULL,
    [PrincipalSignatoryPhone] nvarchar(50) NULL,
    [PrincipalSignatoryEmail] nvarchar(256) NULL,
    [IsSoleSignatory] bit NULL,
    [NormalAccountNumber] nvarchar(100) NULL,
    [PersonalAccountNumber] nvarchar(100) NULL,
    [CardNumber] nvarchar(30) NULL,
    [CardType] nvarchar(30) NULL,
    [CardStatus] nvarchar(20) NULL,
    [OnlineAccessStatus] nvarchar(20) NULL,
    [OnlineAccessUsername] nvarchar(256) NULL,
    [ComplianceLevel] nvarchar(100) NULL,
    [ComplianceFrameworks] nvarchar(max) NULL,
    [SanctionsLists] nvarchar(max) NULL,
    [BlockedCountries] nvarchar(max) NULL,
    [RiskClassification] nvarchar(30) NULL,
    [EarlyEscalationEnabled] bit NULL,
    [SlaPostingMaxHours] int NULL,
    [WeeklyLimit] decimal(38,18) NULL,
    [DailyLimit] decimal(38,18) NULL,
    [SingleTransactionLimit] decimal(38,18) NULL,
    [MultiSigThreshold] int NULL,
    [FxSettlementAccount] nvarchar(100) NULL,
    [FxBaseCurrency] nvarchar(10) NULL,
    [FxSupportedCurrencies] nvarchar(max) NULL,
    [SettlementWindow] nvarchar(30) NULL,
    [CutoffTime] nvarchar(10) NULL,
    [Timezone] nvarchar(50) NULL,
    [UniversalSettlementEnabled] bit NULL,
    [InfinityCorridorActive] bit NULL,
    [OmegaCorridorActive] bit NULL,
    [Omega777Active] bit NULL,
    [CrossBorderCorridorActive] bit NULL,
    [DomesticCorridorActive] bit NULL,
    [FxCorridorActive] bit NULL,
    [ActiveCorridorIds] nvarchar(max) NULL,
    [TreasuryDebitSource] nvarchar(100) NULL,
    [TreasuryFallbackSource] nvarchar(100) NULL,
    [OverdraftLimit] decimal(38,18) NULL,
    [VaultType] nvarchar(30) NULL,
    [CardIssuanceEnabled] bit NULL,
    [CardNetwork] nvarchar(50) NULL,
    [CardTier] nvarchar(50) NULL,
    [MobileAccessEnabled] bit NULL,
    [ApiAccessEnabled] bit NULL,
    [OpenBankingEnabled] bit NULL,
    [Regulators] nvarchar(max) NULL,
    [RegulatoryRoutingMatrix] nvarchar(max) NULL,
    [IsoStandards] nvarchar(max) NULL,
    [AmlComplianceFramework] nvarchar(50) NULL,
    [AmlRequirements] nvarchar(max) NULL,
    [EnhancedDueDiligence] bit NULL,
    [TransactionMonitoringActive] bit NULL,
    [SuspiciousActivityReportingActive] bit NULL,
    [SwiftGpiEnabled] bit NULL,
    [UetrSearchable] bit NULL,
    [UetrClaimable] bit NULL,
    [GpiTrackerEnabled] bit NULL,
    [UetrFormat] nvarchar(50) NULL,
    [OmegaIdentityActive] bit NULL,
    [SovereignIdentityId] nvarchar(256) NULL,
    [OmegaMandateActive] bit NULL,
    [MandateVersion] nvarchar(100) NULL,
    [MandateAuthority] nvarchar(256) NULL,
    [OmegaTrustActive] bit NULL,
    [TrustChainId] nvarchar(100) NULL,
    [GovernanceLayerActive] bit NULL,
    [ActiveRails] nvarchar(max) NULL,
    [PermanentRailSyncEnabled] bit NULL,
    [SupportsSWIFT] bit NULL,
    [SupportsRTGS] bit NULL,
    [SupportsSAMOS] bit NULL,
    [SupportsSASWITCH] bit NULL,
    [SupportsEFT] bit NULL,
    [SupportsSEPA] bit NULL,
    [SupportsCHAPS] bit NULL,
    [SupportsFEDWIRE] bit NULL,
    [SupportsACH] bit NULL,
    [SupportsTARGET2] bit NULL,
    [SupportsFPS] bit NULL,
    [SupportsPASA] bit NULL,
    [SupportsPIX] bit NULL,
    [SupportsUPI] bit NULL,
    [SupportsFEDNOW] bit NULL,
    [SupportsCHIPS] bit NULL,
    [SupportsBACS] bit NULL,
    [SupportsCASS] bit NULL,
    [SupportsRIX] bit NULL,
    [SupportsBANKGIROT] bit NULL,
    [SupportsKRONOS2] bit NULL,
    [SupportsSUMCLEARING] bit NULL,
    [SupportsPOPS] bit NULL,
    [SupportsIPCC] bit NULL,
    [SupportsSICOI] bit NULL,
    [SupportsHERMES] bit NULL,
    [SupportsSORBNET2] bit NULL,
    [SupportsELIXIR] bit NULL,
    [SupportsBLIK] bit NULL,
    [SupportsCERTIS] bit NULL,
    [SupportsVIBER] bit NULL,
    [Toggles] nvarchar(max) NULL,
    [TogglesConfigured] int NULL,
    [AutomationOverrideEnabled] bit NULL,
    [NarrativeSuppressionEnabled] bit NULL,
    [ClearingValidationEnabled] bit NULL,
    [RailValidationEnabled] bit NULL,
    [LedgerValidationEnabled] bit NULL,
    [ReconciliationValidationEnabled] bit NULL,
    [PasaRailCrossingRequired] bit NULL,
    [Iso20022Enabled] bit NULL,
    [SwiftMtEnabled] bit NULL,
    [EventBusEnabled] bit NULL,
    [UllBroadcastEnabled] bit NULL,
    [Mt199NotificationsEnabled] bit NULL,
    [MessagingProtocols] nvarchar(max) NULL,
    [AfraRegistered] bit NULL,
    [AcbRegistered] bit NULL,
    [CentralBankRegistered] bit NULL,
    [UnitedAfricanKingdomRegistered] bit NULL,
    [KoreNationRegistered] bit NULL,
    [KoreNowActive] bit NULL,
    [LifeActive] bit NULL,
    [ClearingHouseRegistered] bit NULL,
    [WorldBankRegistered] bit NULL,
    [ImfRegistered] bit NULL,
    [BisRegistered] bit NULL,
    [UnRegistered] bit NULL,
    [VaticanRegistered] bit NULL,
    [NatoRegistered] bit NULL,
    [AfraAidActive] bit NULL,
    [EuroclearRegistered] bit NULL,
    [ClearstreamRegistered] bit NULL,
    [BinanceRegistered] bit NULL,
    [EuroclearParticipantId] nvarchar(100) NULL,
    [ClearstreamParticipantId] nvarchar(100) NULL,
    [RegulatoryBodiesRegistered] nvarchar(max) NULL,
    [IsoRegistrations] nvarchar(max) NULL,
    [KoreNationSovereigntyRegistered] bit NULL,
    [SovereigntyJurisdiction] nvarchar(256) NULL,
    [KoreMeshActive] bit NULL,
    [GlobalMeshMassActive] bit NULL,
    [KoreSatelliteNetworkActive] bit NULL,
    [GlobalInfinityMeshActive] bit NULL,
    [SaharaActive] bit NULL,
    [SaharaSandsActive] bit NULL,
    [RrrActive] bit NULL,
    [AfriCommodityNexusActive] bit NULL,
    [SatoshiActive] bit NULL,
    [TelecommunicationsNetworkActive] bit NULL,
    [ActiveClusters] nvarchar(max) NULL,
    [AllRegionalClustersActive] bit NULL,
    [SovereignCloudActive] bit NULL,
    [LaVinciActive] bit NULL,
    [CodexActive] bit NULL,
    [BryanPersonaActive] bit NULL,
    [LaraPersonaActive] bit NULL,
    [AllAgentsActive] bit NULL,
    [AllOpsActive] bit NULL,
    [GbccAutonomousControl] bit NULL,
    [FullyActivated] bit NULL,
    [FullyIntegrated] bit NULL,
    [TopologyHydrated] bit NULL,
    [DeploymentComplete] bit NULL,
    [PreGenesisComplete] bit NULL,
    [GenesisComplete] bit NULL,
    [PostGenesisComplete] bit NULL,
    [RemediationComplete] bit NULL,
    [SweepComplete] bit NULL,
    [CreatedAt] datetime2(6) NULL,
    [UpdatedAt] datetime2(6) NULL,
    [GlobalEndStateAchieved] bit NULL,
    [NotificationsSent] bit NULL,
    [ActivatedAt] datetime2(6) NULL,
    [DeployedAt] datetime2(6) NULL,
    [HydratedAt] datetime2(6) NULL,
    [PreGenesisCompletedAt] datetime2(6) NULL,
    [GenesisCompletedAt] datetime2(6) NULL,
    [PostGenesisCompletedAt] datetime2(6) NULL,
    [RemediationCompletedAt] datetime2(6) NULL,
    [SweepCompletedAt] datetime2(6) NULL,
    [GlobalEndStateAt] datetime2(6) NULL,
    CONSTRAINT [PK_bic_directory] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'postgres.entity_credential_maps', 'U') IS NULL
CREATE TABLE [postgres].[entity_credential_maps] (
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

IF OBJECT_ID(N'postgres.reconciliation_reports', 'U') IS NULL
CREATE TABLE [postgres].[reconciliation_reports] (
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

IF OBJECT_ID(N'verification_audit.verification_audit_entries', 'U') IS NULL
CREATE TABLE [verification_audit].[verification_audit_entries] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [section] nvarchar(100) NULL,
    [action] nvarchar(200) NOT NULL,
    [entity_type] nvarchar(200) NULL,
    [entity_id] uniqueidentifier NULL,
    [entity_reference] nvarchar(500) NULL,
    [is_successful] bit NOT NULL,
    [detail_json] nvarchar(max) NULL,
    [correlation_id] nvarchar(200) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(200) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(200) NULL,
    CONSTRAINT [PK_verification_audit_entries] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'verification_checks.verification_check_entries', 'U') IS NULL
CREATE TABLE [verification_checks].[verification_check_entries] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [section] nvarchar(100) NOT NULL,
    [check_name] nvarchar(200) NOT NULL,
    [check_description] nvarchar(1000) NULL,
    [result] nvarchar(50) NOT NULL,
    [severity] nvarchar(50) NULL,
    [expected_value] nvarchar(1000) NULL,
    [actual_value] nvarchar(1000) NULL,
    [finding_message] nvarchar(2000) NULL,
    [detail_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(200) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(200) NULL,
    CONSTRAINT [PK_verification_check_entries] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'verification_core.verification_runs', 'U') IS NULL
CREATE TABLE [verification_core].[verification_runs] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [run_label] nvarchar(500) NULL,
    [status] nvarchar(50) NOT NULL,
    [total_sections] int NOT NULL,
    [passed_sections] int NOT NULL,
    [failed_sections] int NOT NULL,
    [warning_sections] int NOT NULL,
    [started_at] datetime2(6) NULL,
    [completed_at] datetime2(6) NULL,
    [final_state] nvarchar(50) NULL,
    [summary_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(200) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(200) NULL,
    CONSTRAINT [PK_verification_runs] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'verification_core.verification_section_results', 'U') IS NULL
CREATE TABLE [verification_core].[verification_section_results] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [section] nvarchar(100) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [checks_passed] int NOT NULL,
    [checks_failed] int NOT NULL,
    [checks_warning] int NOT NULL,
    [total_checks] int NOT NULL,
    [started_at] datetime2(6) NULL,
    [completed_at] datetime2(6) NULL,
    [detail_json] nvarchar(max) NULL,
    [findings_json] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(200) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(200) NULL,
    CONSTRAINT [PK_verification_section_results] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'verification_reports.verification_reports', 'U') IS NULL
CREATE TABLE [verification_reports].[verification_reports] (
    [id] uniqueidentifier NOT NULL,
    [tenant_id] uniqueidentifier NOT NULL,
    [run_id] uniqueidentifier NOT NULL,
    [report_type] nvarchar(200) NOT NULL,
    [title] nvarchar(500) NULL,
    [verification_state] nvarchar(50) NULL,
    [generated_at] datetime2(6) NULL,
    [content_json] nvarchar(max) NULL,
    [content_csv] nvarchar(max) NULL,
    [created_at] datetime2(6) NOT NULL,
    [created_by] nvarchar(200) NULL,
    [updated_at] datetime2(6) NULL,
    [updated_by] nvarchar(200) NULL,
    CONSTRAINT [PK_verification_reports] PRIMARY KEY ([id])
);
