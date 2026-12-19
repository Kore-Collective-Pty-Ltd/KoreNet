<<<<<<< origin/main
-- dc16: dbo synonyms for fabric-only tables so unqualified EF/raw-SQL names resolve to fabric.* authority
IF OBJECT_ID(N'dbo.TreasuryTransfers', N'U') IS NULL
-- (table created per migrations-sql/fabric-data-update.sql + EF AddMovementOrchestratorFields)
SELECT 1
GO
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='__ef_migrations_history' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.__ef_migrations_history','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[__ef_migrations_history] FOR fabric.[__ef_migrations_history]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='AfricanRailCrossingStates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.AfricanRailCrossingStates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[AfricanRailCrossingStates] FOR fabric.[AfricanRailCrossingStates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='anna_registration_queue' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.anna_registration_queue','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[anna_registration_queue] FOR fabric.[anna_registration_queue]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='approval_steps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.approval_steps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[approval_steps] FOR fabric.[approval_steps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='approvals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.approvals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[approvals] FOR fabric.[approvals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='approvals_audit' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.approvals_audit','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[approvals_audit] FOR fabric.[approvals_audit]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_applications] FOR fabric.[asset_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_audit_log' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_audit_log','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_audit_log] FOR fabric.[asset_audit_log]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_capability_contracts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_capability_contracts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_capability_contracts] FOR fabric.[asset_capability_contracts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_dissolution_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_dissolution_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_dissolution_records] FOR fabric.[asset_dissolution_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_integrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_integrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_integrations] FOR fabric.[asset_integrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_liquidity_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_liquidity_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_liquidity_events] FOR fabric.[asset_liquidity_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_liquidity_profiles' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_liquidity_profiles','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_liquidity_profiles] FOR fabric.[asset_liquidity_profiles]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_monetisation_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_monetisation_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_monetisation_records] FOR fabric.[asset_monetisation_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_monitoring_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_monitoring_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_monitoring_events] FOR fabric.[asset_monitoring_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_network_tokens' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_network_tokens','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_network_tokens] FOR fabric.[asset_network_tokens]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_reporting_subscriptions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_reporting_subscriptions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_reporting_subscriptions] FOR fabric.[asset_reporting_subscriptions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_risk_scores' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_risk_scores','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_risk_scores] FOR fabric.[asset_risk_scores]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_tokenisation_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_tokenisation_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_tokenisation_records] FOR fabric.[asset_tokenisation_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='assets' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.assets','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[assets] FOR fabric.[assets]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_events] FOR fabric.[audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_ledger_reanchor' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_ledger_reanchor','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_ledger_reanchor] FOR fabric.[audit_ledger_reanchor]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_sentinel_operators' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_sentinel_operators','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_sentinel_operators] FOR fabric.[audit_sentinel_operators]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_trail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_trail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_trail] FOR fabric.[audit_trail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_visibility_repairs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_visibility_repairs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_visibility_repairs] FOR fabric.[audit_visibility_repairs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_application_audit_events] FOR fabric.[bank_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_application_documents] FOR fabric.[bank_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_application_state_transitions] FOR fabric.[bank_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_applications] FOR fabric.[bank_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_deployments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_deployments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_deployments] FOR fabric.[bank_deployments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_cross_integration_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_cross_integration_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_cross_integration_events] FOR fabric.[bank_onboarding_cross_integration_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_lick_signatures' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_lick_signatures','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_lick_signatures] FOR fabric.[bank_onboarding_lick_signatures]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_monitoring_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_monitoring_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_monitoring_events] FOR fabric.[bank_onboarding_monitoring_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_orchestration_steps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_orchestration_steps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_orchestration_steps] FOR fabric.[bank_onboarding_orchestration_steps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_uv_checks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_uv_checks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_uv_checks] FOR fabric.[bank_onboarding_uv_checks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_validation_gates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_validation_gates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_validation_gates] FOR fabric.[bank_onboarding_validation_gates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='BankAccountPairings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.BankAccountPairings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[BankAccountPairings] FOR fabric.[BankAccountPairings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='BankConsents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.BankConsents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[BankConsents] FOR fabric.[BankConsents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bankserv_settlement_confirmations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bankserv_settlement_confirmations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bankserv_settlement_confirmations] FOR fabric.[bankserv_settlement_confirmations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='beneficiaries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.beneficiaries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[beneficiaries] FOR fabric.[beneficiaries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bic_directory' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bic_directory','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bic_directory] FOR fabric.[bic_directory]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='BlackscreenAttestations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.BlackscreenAttestations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[BlackscreenAttestations] FOR fabric.[BlackscreenAttestations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bond_issuances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bond_issuances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bond_issuances] FOR fabric.[bond_issuances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bond_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bond_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bond_records] FOR fabric.[bond_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='BridgeCreditApprovals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.BridgeCreditApprovals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[BridgeCreditApprovals] FOR fabric.[BridgeCreditApprovals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='canonical_payment_rail_sync_state' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.canonical_payment_rail_sync_state','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[canonical_payment_rail_sync_state] FOR fabric.[canonical_payment_rail_sync_state]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='card_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.card_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[card_events] FOR fabric.[card_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='card_network_bins' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.card_network_bins','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[card_network_bins] FOR fabric.[card_network_bins]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='card_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.card_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[card_transactions] FOR fabric.[card_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardIssuerRegistrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardIssuerRegistrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardIssuerRegistrations] FOR fabric.[CardIssuerRegistrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardNetworkRegistrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardNetworkRegistrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardNetworkRegistrations] FOR fabric.[CardNetworkRegistrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardRecords' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardRecords','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardRecords] FOR fabric.[CardRecords]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardTransactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardTransactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardTransactions] FOR fabric.[CardTransactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardVaultPairings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardVaultPairings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardVaultPairings] FOR fabric.[CardVaultPairings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='cis_biometrics' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.cis_biometrics','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[cis_biometrics] FOR fabric.[cis_biometrics]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='cis_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.cis_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[cis_documents] FOR fabric.[cis_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='cis_officers' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.cis_officers','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[cis_officers] FOR fabric.[cis_officers]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='cis_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.cis_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[cis_records] FOR fabric.[cis_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='claim_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.claim_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[claim_documents] FOR fabric.[claim_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='compliance_policies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.compliance_policies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[compliance_policies] FOR fabric.[compliance_policies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='config_map_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.config_map_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[config_map_entries] FOR fabric.[config_map_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='country_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.country_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[country_application_audit_events] FOR fabric.[country_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='country_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.country_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[country_application_documents] FOR fabric.[country_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='country_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.country_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[country_application_state_transitions] FOR fabric.[country_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='country_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.country_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[country_applications] FOR fabric.[country_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credential_lifecycle_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credential_lifecycle_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credential_lifecycle_entries] FOR fabric.[credential_lifecycle_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credential_registry' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credential_registry','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credential_registry] FOR fabric.[credential_registry]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credit_audit' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credit_audit','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credit_audit] FOR fabric.[credit_audit]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credit_line_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credit_line_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credit_line_transactions] FOR fabric.[credit_line_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credit_lines' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credit_lines','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credit_lines] FOR fabric.[credit_lines]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CreditLineGovernanceRules' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CreditLineGovernanceRules','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CreditLineGovernanceRules] FOR fabric.[CreditLineGovernanceRules]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_balances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_balances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_balances] FOR fabric.[crypto_balances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_deposit_addresses' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_deposit_addresses','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_deposit_addresses] FOR fabric.[crypto_deposit_addresses]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_exchange_quotes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_exchange_quotes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_exchange_quotes] FOR fabric.[crypto_exchange_quotes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_staking_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_staking_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_staking_records] FOR fabric.[crypto_staking_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_transactions] FOR fabric.[crypto_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_wallets' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_wallets','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_wallets] FOR fabric.[crypto_wallets]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='DeadManSwitchCheckIns' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.DeadManSwitchCheckIns','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[DeadManSwitchCheckIns] FOR fabric.[DeadManSwitchCheckIns]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='DeadManSwitchConfigs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.DeadManSwitchConfigs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[DeadManSwitchConfigs] FOR fabric.[DeadManSwitchConfigs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entities' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entities','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entities] FOR fabric.[entities]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_application_audit_events] FOR fabric.[entity_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_application_documents] FOR fabric.[entity_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_application_state_transitions] FOR fabric.[entity_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_applications] FOR fabric.[entity_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_audit_trail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_audit_trail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_audit_trail] FOR fabric.[entity_audit_trail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_compliance_mappings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_compliance_mappings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_compliance_mappings] FOR fabric.[entity_compliance_mappings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_config_versions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_config_versions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_config_versions] FOR fabric.[entity_config_versions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_credential_maps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_credential_maps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_credential_maps] FOR fabric.[entity_credential_maps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_credentials' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_credentials','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_credentials] FOR fabric.[entity_credentials]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_governance_policies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_governance_policies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_governance_policies] FOR fabric.[entity_governance_policies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_integrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_integrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_integrations] FOR fabric.[entity_integrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_metrics_snapshots' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_metrics_snapshots','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_metrics_snapshots] FOR fabric.[entity_metrics_snapshots]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_risk_assessments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_risk_assessments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_risk_assessments] FOR fabric.[entity_risk_assessments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_security_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_security_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_security_events] FOR fabric.[entity_security_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_verification_results' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_verification_results','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_verification_results] FOR fabric.[entity_verification_results]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='EscrowSettlements' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.EscrowSettlements','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[EscrowSettlements] FOR fabric.[EscrowSettlements]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='event_store' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.event_store','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[event_store] FOR fabric.[event_store]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_crypto_relay_withdrawals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_crypto_relay_withdrawals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_crypto_relay_withdrawals] FOR fabric.[fabric_crypto_relay_withdrawals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_institution_topologies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_institution_topologies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_institution_topologies] FOR fabric.[fabric_institution_topologies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_ledger_audit_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_ledger_audit_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_ledger_audit_entries] FOR fabric.[fabric_ledger_audit_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_ledger_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_ledger_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_ledger_entries] FOR fabric.[fabric_ledger_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_ledger_reconciliations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_ledger_reconciliations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_ledger_reconciliations] FOR fabric.[fabric_ledger_reconciliations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_ledger_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_ledger_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_ledger_transactions] FOR fabric.[fabric_ledger_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='FundingSourceConfigs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.FundingSourceConfigs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[FundingSourceConfigs] FOR fabric.[FundingSourceConfigs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='FundingSourceRegistrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.FundingSourceRegistrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[FundingSourceRegistrations] FOR fabric.[FundingSourceRegistrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fx_rates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fx_rates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fx_rates] FOR fabric.[fx_rates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='GatewayOverrides' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.GatewayOverrides','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[GatewayOverrides] FOR fabric.[GatewayOverrides]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='genesis_audit_logs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.genesis_audit_logs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[genesis_audit_logs] FOR fabric.[genesis_audit_logs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='global_deployment_runs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.global_deployment_runs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[global_deployment_runs] FOR fabric.[global_deployment_runs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='governance_actions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.governance_actions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[governance_actions] FOR fabric.[governance_actions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='governance_audit_logs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.governance_audit_logs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[governance_audit_logs] FOR fabric.[governance_audit_logs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='governance_audit_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.governance_audit_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[governance_audit_records] FOR fabric.[governance_audit_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Identities' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Identities','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Identities] FOR fabric.[Identities]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='instrument_registry' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.instrument_registry','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[instrument_registry] FOR fabric.[instrument_registry]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='insurance_claims' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.insurance_claims','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[insurance_claims] FOR fabric.[insurance_claims]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='insurance_coverages' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.insurance_coverages','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[insurance_coverages] FOR fabric.[insurance_coverages]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='IssuerProcessorRegistrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.IssuerProcessorRegistrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[IssuerProcessorRegistrations] FOR fabric.[IssuerProcessorRegistrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kingdom_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kingdom_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kingdom_application_audit_events] FOR fabric.[kingdom_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kingdom_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kingdom_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kingdom_application_documents] FOR fabric.[kingdom_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kingdom_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kingdom_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kingdom_application_state_transitions] FOR fabric.[kingdom_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kingdom_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kingdom_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kingdom_applications] FOR fabric.[kingdom_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_asset_full' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_asset_full','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_asset_full] FOR fabric.[kore_asset_full]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_bic_koreid' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_bic_koreid','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_bic_koreid] FOR fabric.[kore_bic_koreid]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_currency' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_currency','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_currency] FOR fabric.[kore_currency]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_id_anchors' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_id_anchors','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_id_anchors] FOR fabric.[kore_id_anchors]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_id_type' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_id_type','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_id_type] FOR fabric.[kore_id_type]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_message_type' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_message_type','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_message_type] FOR fabric.[kore_message_type]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_network' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_network','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_network] FOR fabric.[kore_network]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_network_current' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_network_current','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_network_current] FOR fabric.[kore_network_current]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_network_full' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_network_full','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_network_full] FOR fabric.[kore_network_full]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_operation_type' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_operation_type','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_operation_type] FOR fabric.[kore_operation_type]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_treasury' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_treasury','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_treasury] FOR fabric.[kore_treasury]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_treasury_full' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_treasury_full','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_treasury_full] FOR fabric.[kore_treasury_full]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreCurrencies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreCurrencies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreCurrencies] FOR fabric.[KoreCurrencies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreGuidRegistry' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreGuidRegistry','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreGuidRegistry] FOR fabric.[KoreGuidRegistry]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreIdTypes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreIdTypes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreIdTypes] FOR fabric.[KoreIdTypes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNationGenesisContexts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNationGenesisContexts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNationGenesisContexts] FOR fabric.[KoreNationGenesisContexts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNationGenesisIdempotencyCache' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNationGenesisIdempotencyCache','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNationGenesisIdempotencyCache] FOR fabric.[KoreNationGenesisIdempotencyCache]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNationGenesisParticipants' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNationGenesisParticipants','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNationGenesisParticipants] FOR fabric.[KoreNationGenesisParticipants]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNationGenesisTransitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNationGenesisTransitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNationGenesisTransitions] FOR fabric.[KoreNationGenesisTransitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='korenet_fabric_Transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.korenet_fabric_Transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[korenet_fabric_Transactions] FOR fabric.[korenet_fabric_Transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='korenet_fabric_vaults' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.korenet_fabric_vaults','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[korenet_fabric_vaults] FOR fabric.[korenet_fabric_vaults]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetConnectivityIdempotencyCache' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetConnectivityIdempotencyCache','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetConnectivityIdempotencyCache] FOR fabric.[KoreNetConnectivityIdempotencyCache]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetCorridors' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetCorridors','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetCorridors] FOR fabric.[KoreNetCorridors]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetNodes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetNodes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetNodes] FOR fabric.[KoreNetNodes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetSessions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetSessions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetSessions] FOR fabric.[KoreNetSessions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetworkCurrents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetworkCurrents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetworkCurrents] FOR fabric.[KoreNetworkCurrents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetworks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetworks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetworks] FOR fabric.[KoreNetworks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreSequences' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreSequences','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreSequences] FOR fabric.[KoreSequences]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreTreasuries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreTreasuries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreTreasuries] FOR fabric.[KoreTreasuries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='krpt_archive' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.krpt_archive','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[krpt_archive] FOR fabric.[krpt_archive]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='krpt_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.krpt_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[krpt_events] FOR fabric.[krpt_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='krpt_queue' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.krpt_queue','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[krpt_queue] FOR fabric.[krpt_queue]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='krpt_triggers' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.krpt_triggers','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[krpt_triggers] FOR fabric.[krpt_triggers]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ledger_sync_status' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ledger_sync_status','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ledger_sync_status] FOR fabric.[ledger_sync_status]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='LedgerFrozenKoreIds' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.LedgerFrozenKoreIds','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[LedgerFrozenKoreIds] FOR fabric.[LedgerFrozenKoreIds]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='linked_bank_accounts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.linked_bank_accounts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[linked_bank_accounts] FOR fabric.[linked_bank_accounts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='LinkedBankAccounts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.LinkedBankAccounts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[LinkedBankAccounts] FOR fabric.[LinkedBankAccounts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='MastercardNetworkRouting' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.MastercardNetworkRouting','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[MastercardNetworkRouting] FOR fabric.[MastercardNetworkRouting]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='member_accounts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.member_accounts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[member_accounts] FOR fabric.[member_accounts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='metadata' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.metadata','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[metadata] FOR fabric.[metadata]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='MigrationNotifications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.MigrationNotifications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[MigrationNotifications] FOR fabric.[MigrationNotifications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='mirror_nostro_sync' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.mirror_nostro_sync','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[mirror_nostro_sync] FOR fabric.[mirror_nostro_sync]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='module_registrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.module_registrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[module_registrations] FOR fabric.[module_registrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_compliance_evidence' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_compliance_evidence','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_compliance_evidence] FOR fabric.[nation_compliance_evidence]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_cross_integration_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_cross_integration_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_cross_integration_events] FOR fabric.[nation_onboarding_cross_integration_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_lick_signatures' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_lick_signatures','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_lick_signatures] FOR fabric.[nation_onboarding_lick_signatures]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_monitoring_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_monitoring_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_monitoring_events] FOR fabric.[nation_onboarding_monitoring_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_orchestration_steps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_orchestration_steps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_orchestration_steps] FOR fabric.[nation_onboarding_orchestration_steps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_uv_checks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_uv_checks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_uv_checks] FOR fabric.[nation_onboarding_uv_checks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_validation_gates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_validation_gates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_validation_gates] FOR fabric.[nation_onboarding_validation_gates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_report_subscriptions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_report_subscriptions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_report_subscriptions] FOR fabric.[nation_report_subscriptions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_sovereign_audit_log' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_sovereign_audit_log','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_sovereign_audit_log] FOR fabric.[nation_sovereign_audit_log]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_tenant_credentials' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_tenant_credentials','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_tenant_credentials] FOR fabric.[nation_tenant_credentials]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_tenant_modules' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_tenant_modules','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_tenant_modules] FOR fabric.[nation_tenant_modules]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_tenant_roles' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_tenant_roles','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_tenant_roles] FOR fabric.[nation_tenant_roles]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_tenants' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_tenants','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_tenants] FOR fabric.[nation_tenants]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ncd_issuances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ncd_issuances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ncd_issuances] FOR fabric.[ncd_issuances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='network_members' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.network_members','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[network_members] FOR fabric.[network_members]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_accounts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_accounts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_accounts] FOR fabric.[nostro_accounts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_audit_logs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_audit_logs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_audit_logs] FOR fabric.[nostro_audit_logs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_ledger' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_ledger','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_ledger] FOR fabric.[nostro_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_payment_authorizations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_payment_authorizations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_payment_authorizations] FOR fabric.[nostro_payment_authorizations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_transactions] FOR fabric.[nostro_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_approvals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_approvals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_approvals] FOR fabric.[onboarding_approvals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_artifacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_artifacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_artifacts] FOR fabric.[onboarding_artifacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_cases' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_cases','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_cases] FOR fabric.[onboarding_cases]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_state_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_state_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_state_events] FOR fabric.[onboarding_state_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_tasks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_tasks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_tasks] FOR fabric.[onboarding_tasks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='OpenBankingPayments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.OpenBankingPayments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[OpenBankingPayments] FOR fabric.[OpenBankingPayments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='optimization_recommendations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.optimization_recommendations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[optimization_recommendations] FOR fabric.[optimization_recommendations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='orchestration_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.orchestration_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[orchestration_events] FOR fabric.[orchestration_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_application_audit_events] FOR fabric.[partner_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_application_documents] FOR fabric.[partner_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_application_state_transitions] FOR fabric.[partner_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_applications] FOR fabric.[partner_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_audit_trail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_audit_trail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_audit_trail] FOR fabric.[partner_audit_trail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_compliance_mappings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_compliance_mappings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_compliance_mappings] FOR fabric.[partner_compliance_mappings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_credentials' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_credentials','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_credentials] FOR fabric.[partner_credentials]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_cross_integration_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_cross_integration_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_cross_integration_events] FOR fabric.[partner_cross_integration_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_integrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_integrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_integrations] FOR fabric.[partner_integrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_lick_signatures' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_lick_signatures','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_lick_signatures] FOR fabric.[partner_lick_signatures]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_maturity_scores' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_maturity_scores','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_maturity_scores] FOR fabric.[partner_maturity_scores]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_metrics_snapshots' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_metrics_snapshots','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_metrics_snapshots] FOR fabric.[partner_metrics_snapshots]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_monitoring_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_monitoring_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_monitoring_events] FOR fabric.[partner_monitoring_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_orchestration_steps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_orchestration_steps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_orchestration_steps] FOR fabric.[partner_orchestration_steps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_risk_assessments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_risk_assessments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_risk_assessments] FOR fabric.[partner_risk_assessments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_sync_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_sync_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_sync_events] FOR fabric.[partner_sync_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_uv_checks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_uv_checks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_uv_checks] FOR fabric.[partner_uv_checks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_validation_gates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_validation_gates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_validation_gates] FOR fabric.[partner_validation_gates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_verification_results' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_verification_results','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_verification_results] FOR fabric.[partner_verification_results]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partners' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partners','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partners] FOR fabric.[partners]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='PasaBridgeSubmissionStates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.PasaBridgeSubmissionStates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[PasaBridgeSubmissionStates] FOR fabric.[PasaBridgeSubmissionStates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='PasaRailCrossingStates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.PasaRailCrossingStates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[PasaRailCrossingStates] FOR fabric.[PasaRailCrossingStates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='PasaRailSyncStates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.PasaRailSyncStates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[PasaRailSyncStates] FOR fabric.[PasaRailSyncStates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='peoples_bank_networks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.peoples_bank_networks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[peoples_bank_networks] FOR fabric.[peoples_bank_networks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='persistence_schema_migrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.persistence_schema_migrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[persistence_schema_migrations] FOR fabric.[persistence_schema_migrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='platform_audit_trail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.platform_audit_trail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[platform_audit_trail] FOR fabric.[platform_audit_trail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='playbook_audit_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.playbook_audit_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[playbook_audit_entries] FOR fabric.[playbook_audit_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='playbook_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.playbook_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[playbook_documents] FOR fabric.[playbook_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ProductionUsers' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ProductionUsers','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ProductionUsers] FOR fabric.[ProductionUsers]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='rail_maturity_scores' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.rail_maturity_scores','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[rail_maturity_scores] FOR fabric.[rail_maturity_scores]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='rail_provisions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.rail_provisions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[rail_provisions] FOR fabric.[rail_provisions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='rail_sync_ledger' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.rail_sync_ledger','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[rail_sync_ledger] FOR fabric.[rail_sync_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='reconciliation_reports' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.reconciliation_reports','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[reconciliation_reports] FOR fabric.[reconciliation_reports]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='regulatory_restrictions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.regulatory_restrictions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[regulatory_restrictions] FOR fabric.[regulatory_restrictions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='reliability_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.reliability_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[reliability_events] FOR fabric.[reliability_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='report_artifacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.report_artifacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[report_artifacts] FOR fabric.[report_artifacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='report_subscriptions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.report_subscriptions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[report_subscriptions] FOR fabric.[report_subscriptions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='retro_ops_idempotency' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.retro_ops_idempotency','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[retro_ops_idempotency] FOR fabric.[retro_ops_idempotency]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='risk_assessments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.risk_assessments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[risk_assessments] FOR fabric.[risk_assessments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sa_channel_sync_log' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sa_channel_sync_log','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sa_channel_sync_log] FOR fabric.[sa_channel_sync_log]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='SatoshiIdempotencyCache' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.SatoshiIdempotencyCache','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[SatoshiIdempotencyCache] FOR fabric.[SatoshiIdempotencyCache]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='SatoshiSettlementEvents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.SatoshiSettlementEvents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[SatoshiSettlementEvents] FOR fabric.[SatoshiSettlementEvents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='SatoshiSettlementTransactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.SatoshiSettlementTransactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[SatoshiSettlementTransactions] FOR fabric.[SatoshiSettlementTransactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='security_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.security_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[security_events] FOR fabric.[security_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_anomalies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_anomalies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_anomalies] FOR fabric.[sentinel_anomalies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_balance_states' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_balance_states','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_balance_states] FOR fabric.[sentinel_balance_states]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_chat_conversations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_chat_conversations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_chat_conversations] FOR fabric.[sentinel_chat_conversations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_chat_messages' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_chat_messages','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_chat_messages] FOR fabric.[sentinel_chat_messages]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_alerts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_alerts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_alerts] FOR fabric.[sentinel_live_monitor_alerts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_artifacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_artifacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_artifacts] FOR fabric.[sentinel_live_monitor_artifacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_authority_chain_links' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_authority_chain_links','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_authority_chain_links] FOR fabric.[sentinel_live_monitor_authority_chain_links]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_downstream_systems' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_downstream_systems','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_downstream_systems] FOR fabric.[sentinel_live_monitor_downstream_systems]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_recoveries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_recoveries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_recoveries] FOR fabric.[sentinel_live_monitor_recoveries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_states' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_states','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_states] FOR fabric.[sentinel_live_monitor_states]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_lock_states' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_lock_states','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_lock_states] FOR fabric.[sentinel_lock_states]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_operators' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_operators','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_operators] FOR fabric.[sentinel_operators]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_pending_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_pending_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_pending_transactions] FOR fabric.[sentinel_pending_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_transaction_states' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_transaction_states','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_transaction_states] FOR fabric.[sentinel_transaction_states]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Sequences' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Sequences','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Sequences] FOR fabric.[Sequences]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='settlement_configurations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.settlement_configurations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[settlement_configurations] FOR fabric.[settlement_configurations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='settlement_positions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.settlement_positions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[settlement_positions] FOR fabric.[settlement_positions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='settlement_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.settlement_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[settlement_transactions] FOR fabric.[settlement_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='SettlementProvenTimes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.SettlementProvenTimes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[SettlementProvenTimes] FOR fabric.[SettlementProvenTimes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ShadowLedgerEntries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ShadowLedgerEntries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ShadowLedgerEntries] FOR fabric.[ShadowLedgerEntries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sovereign_override_registry' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sovereign_override_registry','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sovereign_override_registry] FOR fabric.[sovereign_override_registry]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sovereign_vaults' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sovereign_vaults','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sovereign_vaults] FOR fabric.[sovereign_vaults]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sre_metrics_snapshots' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sre_metrics_snapshots','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sre_metrics_snapshots] FOR fabric.[sre_metrics_snapshots]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sre_slo_definitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sre_slo_definitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sre_slo_definitions] FOR fabric.[sre_slo_definitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='StagedTransactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.StagedTransactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[StagedTransactions] FOR fabric.[StagedTransactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='swift_bic_configurations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.swift_bic_configurations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[swift_bic_configurations] FOR fabric.[swift_bic_configurations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='systemic_insurance_funds' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.systemic_insurance_funds','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[systemic_insurance_funds] FOR fabric.[systemic_insurance_funds]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='tbill_issuances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.tbill_issuances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[tbill_issuances] FOR fabric.[tbill_issuances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='tenant_credentials' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.tenant_credentials','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[tenant_credentials] FOR fabric.[tenant_credentials]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='tenant_provisions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.tenant_provisions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[tenant_provisions] FOR fabric.[tenant_provisions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='threat_defense_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.threat_defense_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[threat_defense_events] FOR fabric.[threat_defense_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ThreeDSecureEnrollments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ThreeDSecureEnrollments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ThreeDSecureEnrollments] FOR fabric.[ThreeDSecureEnrollments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='transaction_legs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.transaction_legs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[transaction_legs] FOR fabric.[transaction_legs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TransactionErrorLogs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TransactionErrorLogs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TransactionErrorLogs] FOR fabric.[TransactionErrorLogs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Transactions] FOR fabric.[Transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='treasury_ops_contacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.treasury_ops_contacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[treasury_ops_contacts] FOR fabric.[treasury_ops_contacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='treasury_ops_outreach_logs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.treasury_ops_outreach_logs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[treasury_ops_outreach_logs] FOR fabric.[treasury_ops_outreach_logs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='treasury_vault_beneficiaries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.treasury_vault_beneficiaries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[treasury_vault_beneficiaries] FOR fabric.[treasury_vault_beneficiaries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='treasury_vault_entitlements' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.treasury_vault_entitlements','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[treasury_vault_entitlements] FOR fabric.[treasury_vault_entitlements]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryApprovalRecords' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryApprovalRecords','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryApprovalRecords] FOR fabric.[TreasuryApprovalRecords]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryBypassRequests' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryBypassRequests','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryBypassRequests] FOR fabric.[TreasuryBypassRequests]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryBypassResults' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryBypassResults','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryBypassResults] FOR fabric.[TreasuryBypassResults]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryCryptoPurchaseAuditTrail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryCryptoPurchaseAuditTrail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryCryptoPurchaseAuditTrail] FOR fabric.[TreasuryCryptoPurchaseAuditTrail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryCryptoPurchaseWithdrawals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryCryptoPurchaseWithdrawals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryCryptoPurchaseWithdrawals] FOR fabric.[TreasuryCryptoPurchaseWithdrawals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryFedwireDetails' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryFedwireDetails','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryFedwireDetails] FOR fabric.[TreasuryFedwireDetails]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryLiquidityCredits' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryLiquidityCredits','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryLiquidityCredits] FOR fabric.[TreasuryLiquidityCredits]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryMarketOrders' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryMarketOrders','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryMarketOrders] FOR fabric.[TreasuryMarketOrders]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryPaymentIntents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryPaymentIntents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryPaymentIntents] FOR fabric.[TreasuryPaymentIntents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryPidCodes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryPidCodes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryPidCodes] FOR fabric.[TreasuryPidCodes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryRecipients' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryRecipients','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryRecipients] FOR fabric.[TreasuryRecipients]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryReservations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryReservations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryReservations] FOR fabric.[TreasuryReservations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryTransferAuditArtifacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryTransferAuditArtifacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryTransferAuditArtifacts] FOR fabric.[TreasuryTransferAuditArtifacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryTransferEvents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryTransferEvents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryTransferEvents] FOR fabric.[TreasuryTransferEvents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryTransferInstructions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryTransferInstructions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryTransferInstructions] FOR fabric.[TreasuryTransferInstructions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryWhitelistedWallets' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryWhitelistedWallets','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryWhitelistedWallets] FOR fabric.[TreasuryWhitelistedWallets]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='UccFilings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.UccFilings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[UccFilings] FOR fabric.[UccFilings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='uetr_sync_ledger' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.uetr_sync_ledger','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[uetr_sync_ledger] FOR fabric.[uetr_sync_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='UllBroadcasts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.UllBroadcasts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[UllBroadcasts] FOR fabric.[UllBroadcasts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ULLComplianceBroadcasts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ULLComplianceBroadcasts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ULLComplianceBroadcasts] FOR fabric.[ULLComplianceBroadcasts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ULLSnapshots' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ULLSnapshots','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ULLSnapshots] FOR fabric.[ULLSnapshots]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='UnifiedAuditEntries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.UnifiedAuditEntries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[UnifiedAuditEntries] FOR fabric.[UnifiedAuditEntries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='UserMigrationHistory' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.UserMigrationHistory','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[UserMigrationHistory] FOR fabric.[UserMigrationHistory]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='uv_sync_ledger' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.uv_sync_ledger','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[uv_sync_ledger] FOR fabric.[uv_sync_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='validation_gate_results' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.validation_gate_results','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[validation_gate_results] FOR fabric.[validation_gate_results]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Values' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Values','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Values] FOR fabric.[Values]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='vault_balances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.vault_balances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[vault_balances] FOR fabric.[vault_balances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='vault_forced_credits' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.vault_forced_credits','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[vault_forced_credits] FOR fabric.[vault_forced_credits]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='VaultBalances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.VaultBalances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[VaultBalances] FOR fabric.[VaultBalances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Vaults' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Vaults','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Vaults] FOR fabric.[Vaults]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='vectormesh_embeddings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.vectormesh_embeddings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[vectormesh_embeddings] FOR fabric.[vectormesh_embeddings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='zero_trust_policies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.zero_trust_policies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[zero_trust_policies] FOR fabric.[zero_trust_policies]');
=======
-- dc16: dbo synonyms for fabric-only tables so unqualified EF/raw-SQL names resolve to fabric.* authority
IF OBJECT_ID(N'dbo.TreasuryTransfers', N'U') IS NULL
-- (table created per migrations-sql/fabric-data-update.sql + EF AddMovementOrchestratorFields)
SELECT 1
GO
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='__ef_migrations_history' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.__ef_migrations_history','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[__ef_migrations_history] FOR fabric.[__ef_migrations_history]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='AfricanRailCrossingStates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.AfricanRailCrossingStates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[AfricanRailCrossingStates] FOR fabric.[AfricanRailCrossingStates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='anna_registration_queue' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.anna_registration_queue','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[anna_registration_queue] FOR fabric.[anna_registration_queue]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='approval_steps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.approval_steps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[approval_steps] FOR fabric.[approval_steps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='approvals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.approvals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[approvals] FOR fabric.[approvals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='approvals_audit' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.approvals_audit','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[approvals_audit] FOR fabric.[approvals_audit]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_applications] FOR fabric.[asset_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_audit_log' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_audit_log','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_audit_log] FOR fabric.[asset_audit_log]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_capability_contracts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_capability_contracts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_capability_contracts] FOR fabric.[asset_capability_contracts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_dissolution_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_dissolution_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_dissolution_records] FOR fabric.[asset_dissolution_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_integrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_integrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_integrations] FOR fabric.[asset_integrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_liquidity_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_liquidity_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_liquidity_events] FOR fabric.[asset_liquidity_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_liquidity_profiles' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_liquidity_profiles','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_liquidity_profiles] FOR fabric.[asset_liquidity_profiles]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_monetisation_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_monetisation_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_monetisation_records] FOR fabric.[asset_monetisation_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_monitoring_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_monitoring_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_monitoring_events] FOR fabric.[asset_monitoring_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_network_tokens' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_network_tokens','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_network_tokens] FOR fabric.[asset_network_tokens]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_reporting_subscriptions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_reporting_subscriptions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_reporting_subscriptions] FOR fabric.[asset_reporting_subscriptions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_risk_scores' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_risk_scores','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_risk_scores] FOR fabric.[asset_risk_scores]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='asset_tokenisation_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.asset_tokenisation_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[asset_tokenisation_records] FOR fabric.[asset_tokenisation_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='assets' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.assets','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[assets] FOR fabric.[assets]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_events] FOR fabric.[audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_ledger_reanchor' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_ledger_reanchor','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_ledger_reanchor] FOR fabric.[audit_ledger_reanchor]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_sentinel_operators' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_sentinel_operators','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_sentinel_operators] FOR fabric.[audit_sentinel_operators]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_trail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_trail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_trail] FOR fabric.[audit_trail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='audit_visibility_repairs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.audit_visibility_repairs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[audit_visibility_repairs] FOR fabric.[audit_visibility_repairs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_application_audit_events] FOR fabric.[bank_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_application_documents] FOR fabric.[bank_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_application_state_transitions] FOR fabric.[bank_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_applications] FOR fabric.[bank_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_deployments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_deployments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_deployments] FOR fabric.[bank_deployments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_cross_integration_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_cross_integration_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_cross_integration_events] FOR fabric.[bank_onboarding_cross_integration_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_lick_signatures' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_lick_signatures','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_lick_signatures] FOR fabric.[bank_onboarding_lick_signatures]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_monitoring_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_monitoring_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_monitoring_events] FOR fabric.[bank_onboarding_monitoring_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_orchestration_steps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_orchestration_steps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_orchestration_steps] FOR fabric.[bank_onboarding_orchestration_steps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_uv_checks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_uv_checks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_uv_checks] FOR fabric.[bank_onboarding_uv_checks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bank_onboarding_validation_gates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bank_onboarding_validation_gates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bank_onboarding_validation_gates] FOR fabric.[bank_onboarding_validation_gates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='BankAccountPairings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.BankAccountPairings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[BankAccountPairings] FOR fabric.[BankAccountPairings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='BankConsents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.BankConsents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[BankConsents] FOR fabric.[BankConsents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bankserv_settlement_confirmations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bankserv_settlement_confirmations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bankserv_settlement_confirmations] FOR fabric.[bankserv_settlement_confirmations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='beneficiaries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.beneficiaries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[beneficiaries] FOR fabric.[beneficiaries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bic_directory' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bic_directory','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bic_directory] FOR fabric.[bic_directory]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='BlackscreenAttestations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.BlackscreenAttestations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[BlackscreenAttestations] FOR fabric.[BlackscreenAttestations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bond_issuances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bond_issuances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bond_issuances] FOR fabric.[bond_issuances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='bond_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.bond_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[bond_records] FOR fabric.[bond_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='BridgeCreditApprovals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.BridgeCreditApprovals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[BridgeCreditApprovals] FOR fabric.[BridgeCreditApprovals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='canonical_payment_rail_sync_state' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.canonical_payment_rail_sync_state','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[canonical_payment_rail_sync_state] FOR fabric.[canonical_payment_rail_sync_state]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='card_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.card_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[card_events] FOR fabric.[card_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='card_network_bins' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.card_network_bins','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[card_network_bins] FOR fabric.[card_network_bins]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='card_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.card_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[card_transactions] FOR fabric.[card_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardIssuerRegistrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardIssuerRegistrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardIssuerRegistrations] FOR fabric.[CardIssuerRegistrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardNetworkRegistrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardNetworkRegistrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardNetworkRegistrations] FOR fabric.[CardNetworkRegistrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardRecords' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardRecords','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardRecords] FOR fabric.[CardRecords]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardTransactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardTransactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardTransactions] FOR fabric.[CardTransactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CardVaultPairings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CardVaultPairings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CardVaultPairings] FOR fabric.[CardVaultPairings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='cis_biometrics' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.cis_biometrics','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[cis_biometrics] FOR fabric.[cis_biometrics]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='cis_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.cis_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[cis_documents] FOR fabric.[cis_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='cis_officers' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.cis_officers','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[cis_officers] FOR fabric.[cis_officers]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='cis_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.cis_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[cis_records] FOR fabric.[cis_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='claim_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.claim_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[claim_documents] FOR fabric.[claim_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='compliance_policies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.compliance_policies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[compliance_policies] FOR fabric.[compliance_policies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='config_map_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.config_map_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[config_map_entries] FOR fabric.[config_map_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='country_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.country_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[country_application_audit_events] FOR fabric.[country_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='country_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.country_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[country_application_documents] FOR fabric.[country_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='country_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.country_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[country_application_state_transitions] FOR fabric.[country_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='country_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.country_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[country_applications] FOR fabric.[country_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credential_lifecycle_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credential_lifecycle_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credential_lifecycle_entries] FOR fabric.[credential_lifecycle_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credential_registry' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credential_registry','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credential_registry] FOR fabric.[credential_registry]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credit_audit' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credit_audit','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credit_audit] FOR fabric.[credit_audit]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credit_line_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credit_line_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credit_line_transactions] FOR fabric.[credit_line_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='credit_lines' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.credit_lines','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[credit_lines] FOR fabric.[credit_lines]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='CreditLineGovernanceRules' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.CreditLineGovernanceRules','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[CreditLineGovernanceRules] FOR fabric.[CreditLineGovernanceRules]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_balances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_balances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_balances] FOR fabric.[crypto_balances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_deposit_addresses' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_deposit_addresses','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_deposit_addresses] FOR fabric.[crypto_deposit_addresses]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_exchange_quotes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_exchange_quotes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_exchange_quotes] FOR fabric.[crypto_exchange_quotes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_staking_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_staking_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_staking_records] FOR fabric.[crypto_staking_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_transactions] FOR fabric.[crypto_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='crypto_wallets' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.crypto_wallets','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[crypto_wallets] FOR fabric.[crypto_wallets]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='DeadManSwitchCheckIns' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.DeadManSwitchCheckIns','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[DeadManSwitchCheckIns] FOR fabric.[DeadManSwitchCheckIns]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='DeadManSwitchConfigs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.DeadManSwitchConfigs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[DeadManSwitchConfigs] FOR fabric.[DeadManSwitchConfigs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entities' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entities','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entities] FOR fabric.[entities]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_application_audit_events] FOR fabric.[entity_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_application_documents] FOR fabric.[entity_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_application_state_transitions] FOR fabric.[entity_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_applications] FOR fabric.[entity_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_audit_trail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_audit_trail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_audit_trail] FOR fabric.[entity_audit_trail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_compliance_mappings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_compliance_mappings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_compliance_mappings] FOR fabric.[entity_compliance_mappings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_config_versions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_config_versions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_config_versions] FOR fabric.[entity_config_versions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_credential_maps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_credential_maps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_credential_maps] FOR fabric.[entity_credential_maps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_credentials' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_credentials','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_credentials] FOR fabric.[entity_credentials]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_governance_policies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_governance_policies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_governance_policies] FOR fabric.[entity_governance_policies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_integrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_integrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_integrations] FOR fabric.[entity_integrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_metrics_snapshots' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_metrics_snapshots','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_metrics_snapshots] FOR fabric.[entity_metrics_snapshots]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_risk_assessments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_risk_assessments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_risk_assessments] FOR fabric.[entity_risk_assessments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_security_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_security_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_security_events] FOR fabric.[entity_security_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='entity_verification_results' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.entity_verification_results','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[entity_verification_results] FOR fabric.[entity_verification_results]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='EscrowSettlements' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.EscrowSettlements','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[EscrowSettlements] FOR fabric.[EscrowSettlements]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='event_store' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.event_store','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[event_store] FOR fabric.[event_store]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_crypto_relay_withdrawals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_crypto_relay_withdrawals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_crypto_relay_withdrawals] FOR fabric.[fabric_crypto_relay_withdrawals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_institution_topologies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_institution_topologies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_institution_topologies] FOR fabric.[fabric_institution_topologies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_ledger_audit_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_ledger_audit_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_ledger_audit_entries] FOR fabric.[fabric_ledger_audit_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_ledger_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_ledger_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_ledger_entries] FOR fabric.[fabric_ledger_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_ledger_reconciliations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_ledger_reconciliations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_ledger_reconciliations] FOR fabric.[fabric_ledger_reconciliations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fabric_ledger_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fabric_ledger_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fabric_ledger_transactions] FOR fabric.[fabric_ledger_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='FundingSourceConfigs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.FundingSourceConfigs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[FundingSourceConfigs] FOR fabric.[FundingSourceConfigs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='FundingSourceRegistrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.FundingSourceRegistrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[FundingSourceRegistrations] FOR fabric.[FundingSourceRegistrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='fx_rates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.fx_rates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[fx_rates] FOR fabric.[fx_rates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='GatewayOverrides' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.GatewayOverrides','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[GatewayOverrides] FOR fabric.[GatewayOverrides]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='genesis_audit_logs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.genesis_audit_logs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[genesis_audit_logs] FOR fabric.[genesis_audit_logs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='global_deployment_runs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.global_deployment_runs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[global_deployment_runs] FOR fabric.[global_deployment_runs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='governance_actions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.governance_actions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[governance_actions] FOR fabric.[governance_actions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='governance_audit_logs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.governance_audit_logs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[governance_audit_logs] FOR fabric.[governance_audit_logs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='governance_audit_records' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.governance_audit_records','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[governance_audit_records] FOR fabric.[governance_audit_records]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Identities' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Identities','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Identities] FOR fabric.[Identities]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='instrument_registry' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.instrument_registry','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[instrument_registry] FOR fabric.[instrument_registry]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='insurance_claims' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.insurance_claims','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[insurance_claims] FOR fabric.[insurance_claims]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='insurance_coverages' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.insurance_coverages','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[insurance_coverages] FOR fabric.[insurance_coverages]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='IssuerProcessorRegistrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.IssuerProcessorRegistrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[IssuerProcessorRegistrations] FOR fabric.[IssuerProcessorRegistrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kingdom_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kingdom_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kingdom_application_audit_events] FOR fabric.[kingdom_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kingdom_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kingdom_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kingdom_application_documents] FOR fabric.[kingdom_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kingdom_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kingdom_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kingdom_application_state_transitions] FOR fabric.[kingdom_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kingdom_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kingdom_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kingdom_applications] FOR fabric.[kingdom_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_asset_full' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_asset_full','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_asset_full] FOR fabric.[kore_asset_full]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_bic_koreid' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_bic_koreid','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_bic_koreid] FOR fabric.[kore_bic_koreid]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_currency' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_currency','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_currency] FOR fabric.[kore_currency]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_id_anchors' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_id_anchors','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_id_anchors] FOR fabric.[kore_id_anchors]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_id_type' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_id_type','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_id_type] FOR fabric.[kore_id_type]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_message_type' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_message_type','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_message_type] FOR fabric.[kore_message_type]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_network' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_network','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_network] FOR fabric.[kore_network]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_network_current' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_network_current','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_network_current] FOR fabric.[kore_network_current]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_network_full' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_network_full','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_network_full] FOR fabric.[kore_network_full]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_operation_type' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_operation_type','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_operation_type] FOR fabric.[kore_operation_type]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_treasury' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_treasury','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_treasury] FOR fabric.[kore_treasury]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='kore_treasury_full' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.kore_treasury_full','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[kore_treasury_full] FOR fabric.[kore_treasury_full]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreCurrencies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreCurrencies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreCurrencies] FOR fabric.[KoreCurrencies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreGuidRegistry' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreGuidRegistry','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreGuidRegistry] FOR fabric.[KoreGuidRegistry]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreIdTypes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreIdTypes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreIdTypes] FOR fabric.[KoreIdTypes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNationGenesisContexts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNationGenesisContexts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNationGenesisContexts] FOR fabric.[KoreNationGenesisContexts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNationGenesisIdempotencyCache' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNationGenesisIdempotencyCache','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNationGenesisIdempotencyCache] FOR fabric.[KoreNationGenesisIdempotencyCache]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNationGenesisParticipants' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNationGenesisParticipants','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNationGenesisParticipants] FOR fabric.[KoreNationGenesisParticipants]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNationGenesisTransitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNationGenesisTransitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNationGenesisTransitions] FOR fabric.[KoreNationGenesisTransitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='korenet_fabric_Transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.korenet_fabric_Transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[korenet_fabric_Transactions] FOR fabric.[korenet_fabric_Transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='korenet_fabric_vaults' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.korenet_fabric_vaults','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[korenet_fabric_vaults] FOR fabric.[korenet_fabric_vaults]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetConnectivityIdempotencyCache' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetConnectivityIdempotencyCache','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetConnectivityIdempotencyCache] FOR fabric.[KoreNetConnectivityIdempotencyCache]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetCorridors' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetCorridors','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetCorridors] FOR fabric.[KoreNetCorridors]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetNodes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetNodes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetNodes] FOR fabric.[KoreNetNodes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetSessions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetSessions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetSessions] FOR fabric.[KoreNetSessions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetworkCurrents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetworkCurrents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetworkCurrents] FOR fabric.[KoreNetworkCurrents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreNetworks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreNetworks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreNetworks] FOR fabric.[KoreNetworks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreSequences' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreSequences','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreSequences] FOR fabric.[KoreSequences]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='KoreTreasuries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.KoreTreasuries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[KoreTreasuries] FOR fabric.[KoreTreasuries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='krpt_archive' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.krpt_archive','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[krpt_archive] FOR fabric.[krpt_archive]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='krpt_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.krpt_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[krpt_events] FOR fabric.[krpt_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='krpt_queue' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.krpt_queue','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[krpt_queue] FOR fabric.[krpt_queue]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='krpt_triggers' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.krpt_triggers','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[krpt_triggers] FOR fabric.[krpt_triggers]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ledger_sync_status' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ledger_sync_status','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ledger_sync_status] FOR fabric.[ledger_sync_status]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='LedgerFrozenKoreIds' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.LedgerFrozenKoreIds','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[LedgerFrozenKoreIds] FOR fabric.[LedgerFrozenKoreIds]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='linked_bank_accounts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.linked_bank_accounts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[linked_bank_accounts] FOR fabric.[linked_bank_accounts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='LinkedBankAccounts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.LinkedBankAccounts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[LinkedBankAccounts] FOR fabric.[LinkedBankAccounts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='MastercardNetworkRouting' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.MastercardNetworkRouting','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[MastercardNetworkRouting] FOR fabric.[MastercardNetworkRouting]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='member_accounts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.member_accounts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[member_accounts] FOR fabric.[member_accounts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='metadata' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.metadata','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[metadata] FOR fabric.[metadata]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='MigrationNotifications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.MigrationNotifications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[MigrationNotifications] FOR fabric.[MigrationNotifications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='mirror_nostro_sync' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.mirror_nostro_sync','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[mirror_nostro_sync] FOR fabric.[mirror_nostro_sync]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='module_registrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.module_registrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[module_registrations] FOR fabric.[module_registrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_compliance_evidence' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_compliance_evidence','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_compliance_evidence] FOR fabric.[nation_compliance_evidence]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_cross_integration_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_cross_integration_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_cross_integration_events] FOR fabric.[nation_onboarding_cross_integration_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_lick_signatures' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_lick_signatures','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_lick_signatures] FOR fabric.[nation_onboarding_lick_signatures]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_monitoring_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_monitoring_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_monitoring_events] FOR fabric.[nation_onboarding_monitoring_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_orchestration_steps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_orchestration_steps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_orchestration_steps] FOR fabric.[nation_onboarding_orchestration_steps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_uv_checks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_uv_checks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_uv_checks] FOR fabric.[nation_onboarding_uv_checks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_onboarding_validation_gates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_onboarding_validation_gates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_onboarding_validation_gates] FOR fabric.[nation_onboarding_validation_gates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_report_subscriptions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_report_subscriptions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_report_subscriptions] FOR fabric.[nation_report_subscriptions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_sovereign_audit_log' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_sovereign_audit_log','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_sovereign_audit_log] FOR fabric.[nation_sovereign_audit_log]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_tenant_credentials' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_tenant_credentials','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_tenant_credentials] FOR fabric.[nation_tenant_credentials]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_tenant_modules' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_tenant_modules','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_tenant_modules] FOR fabric.[nation_tenant_modules]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_tenant_roles' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_tenant_roles','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_tenant_roles] FOR fabric.[nation_tenant_roles]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nation_tenants' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nation_tenants','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nation_tenants] FOR fabric.[nation_tenants]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ncd_issuances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ncd_issuances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ncd_issuances] FOR fabric.[ncd_issuances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='network_members' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.network_members','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[network_members] FOR fabric.[network_members]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_accounts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_accounts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_accounts] FOR fabric.[nostro_accounts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_audit_logs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_audit_logs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_audit_logs] FOR fabric.[nostro_audit_logs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_ledger' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_ledger','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_ledger] FOR fabric.[nostro_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_payment_authorizations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_payment_authorizations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_payment_authorizations] FOR fabric.[nostro_payment_authorizations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='nostro_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.nostro_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[nostro_transactions] FOR fabric.[nostro_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_approvals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_approvals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_approvals] FOR fabric.[onboarding_approvals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_artifacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_artifacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_artifacts] FOR fabric.[onboarding_artifacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_cases' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_cases','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_cases] FOR fabric.[onboarding_cases]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_state_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_state_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_state_events] FOR fabric.[onboarding_state_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='onboarding_tasks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.onboarding_tasks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[onboarding_tasks] FOR fabric.[onboarding_tasks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='OpenBankingPayments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.OpenBankingPayments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[OpenBankingPayments] FOR fabric.[OpenBankingPayments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='optimization_recommendations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.optimization_recommendations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[optimization_recommendations] FOR fabric.[optimization_recommendations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='orchestration_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.orchestration_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[orchestration_events] FOR fabric.[orchestration_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_application_audit_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_application_audit_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_application_audit_events] FOR fabric.[partner_application_audit_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_application_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_application_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_application_documents] FOR fabric.[partner_application_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_application_state_transitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_application_state_transitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_application_state_transitions] FOR fabric.[partner_application_state_transitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_applications' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_applications','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_applications] FOR fabric.[partner_applications]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_audit_trail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_audit_trail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_audit_trail] FOR fabric.[partner_audit_trail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_compliance_mappings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_compliance_mappings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_compliance_mappings] FOR fabric.[partner_compliance_mappings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_credentials' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_credentials','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_credentials] FOR fabric.[partner_credentials]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_cross_integration_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_cross_integration_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_cross_integration_events] FOR fabric.[partner_cross_integration_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_integrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_integrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_integrations] FOR fabric.[partner_integrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_lick_signatures' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_lick_signatures','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_lick_signatures] FOR fabric.[partner_lick_signatures]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_maturity_scores' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_maturity_scores','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_maturity_scores] FOR fabric.[partner_maturity_scores]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_metrics_snapshots' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_metrics_snapshots','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_metrics_snapshots] FOR fabric.[partner_metrics_snapshots]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_monitoring_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_monitoring_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_monitoring_events] FOR fabric.[partner_monitoring_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_orchestration_steps' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_orchestration_steps','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_orchestration_steps] FOR fabric.[partner_orchestration_steps]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_risk_assessments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_risk_assessments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_risk_assessments] FOR fabric.[partner_risk_assessments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_sync_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_sync_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_sync_events] FOR fabric.[partner_sync_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_uv_checks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_uv_checks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_uv_checks] FOR fabric.[partner_uv_checks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_validation_gates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_validation_gates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_validation_gates] FOR fabric.[partner_validation_gates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partner_verification_results' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partner_verification_results','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partner_verification_results] FOR fabric.[partner_verification_results]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='partners' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.partners','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[partners] FOR fabric.[partners]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='PasaBridgeSubmissionStates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.PasaBridgeSubmissionStates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[PasaBridgeSubmissionStates] FOR fabric.[PasaBridgeSubmissionStates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='PasaRailCrossingStates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.PasaRailCrossingStates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[PasaRailCrossingStates] FOR fabric.[PasaRailCrossingStates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='PasaRailSyncStates' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.PasaRailSyncStates','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[PasaRailSyncStates] FOR fabric.[PasaRailSyncStates]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='peoples_bank_networks' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.peoples_bank_networks','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[peoples_bank_networks] FOR fabric.[peoples_bank_networks]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='persistence_schema_migrations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.persistence_schema_migrations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[persistence_schema_migrations] FOR fabric.[persistence_schema_migrations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='platform_audit_trail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.platform_audit_trail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[platform_audit_trail] FOR fabric.[platform_audit_trail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='playbook_audit_entries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.playbook_audit_entries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[playbook_audit_entries] FOR fabric.[playbook_audit_entries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='playbook_documents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.playbook_documents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[playbook_documents] FOR fabric.[playbook_documents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ProductionUsers' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ProductionUsers','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ProductionUsers] FOR fabric.[ProductionUsers]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='rail_maturity_scores' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.rail_maturity_scores','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[rail_maturity_scores] FOR fabric.[rail_maturity_scores]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='rail_provisions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.rail_provisions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[rail_provisions] FOR fabric.[rail_provisions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='rail_sync_ledger' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.rail_sync_ledger','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[rail_sync_ledger] FOR fabric.[rail_sync_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='reconciliation_reports' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.reconciliation_reports','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[reconciliation_reports] FOR fabric.[reconciliation_reports]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='regulatory_restrictions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.regulatory_restrictions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[regulatory_restrictions] FOR fabric.[regulatory_restrictions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='reliability_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.reliability_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[reliability_events] FOR fabric.[reliability_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='report_artifacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.report_artifacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[report_artifacts] FOR fabric.[report_artifacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='report_subscriptions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.report_subscriptions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[report_subscriptions] FOR fabric.[report_subscriptions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='retro_ops_idempotency' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.retro_ops_idempotency','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[retro_ops_idempotency] FOR fabric.[retro_ops_idempotency]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='risk_assessments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.risk_assessments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[risk_assessments] FOR fabric.[risk_assessments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sa_channel_sync_log' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sa_channel_sync_log','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sa_channel_sync_log] FOR fabric.[sa_channel_sync_log]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='SatoshiIdempotencyCache' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.SatoshiIdempotencyCache','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[SatoshiIdempotencyCache] FOR fabric.[SatoshiIdempotencyCache]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='SatoshiSettlementEvents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.SatoshiSettlementEvents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[SatoshiSettlementEvents] FOR fabric.[SatoshiSettlementEvents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='SatoshiSettlementTransactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.SatoshiSettlementTransactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[SatoshiSettlementTransactions] FOR fabric.[SatoshiSettlementTransactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='security_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.security_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[security_events] FOR fabric.[security_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_anomalies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_anomalies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_anomalies] FOR fabric.[sentinel_anomalies]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_balance_states' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_balance_states','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_balance_states] FOR fabric.[sentinel_balance_states]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_chat_conversations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_chat_conversations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_chat_conversations] FOR fabric.[sentinel_chat_conversations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_chat_messages' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_chat_messages','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_chat_messages] FOR fabric.[sentinel_chat_messages]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_alerts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_alerts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_alerts] FOR fabric.[sentinel_live_monitor_alerts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_artifacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_artifacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_artifacts] FOR fabric.[sentinel_live_monitor_artifacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_authority_chain_links' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_authority_chain_links','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_authority_chain_links] FOR fabric.[sentinel_live_monitor_authority_chain_links]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_downstream_systems' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_downstream_systems','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_downstream_systems] FOR fabric.[sentinel_live_monitor_downstream_systems]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_recoveries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_recoveries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_recoveries] FOR fabric.[sentinel_live_monitor_recoveries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_live_monitor_states' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_live_monitor_states','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_live_monitor_states] FOR fabric.[sentinel_live_monitor_states]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_lock_states' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_lock_states','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_lock_states] FOR fabric.[sentinel_lock_states]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_operators' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_operators','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_operators] FOR fabric.[sentinel_operators]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_pending_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_pending_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_pending_transactions] FOR fabric.[sentinel_pending_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sentinel_transaction_states' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sentinel_transaction_states','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sentinel_transaction_states] FOR fabric.[sentinel_transaction_states]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Sequences' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Sequences','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Sequences] FOR fabric.[Sequences]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='settlement_configurations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.settlement_configurations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[settlement_configurations] FOR fabric.[settlement_configurations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='settlement_positions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.settlement_positions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[settlement_positions] FOR fabric.[settlement_positions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='settlement_transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.settlement_transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[settlement_transactions] FOR fabric.[settlement_transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='SettlementProvenTimes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.SettlementProvenTimes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[SettlementProvenTimes] FOR fabric.[SettlementProvenTimes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ShadowLedgerEntries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ShadowLedgerEntries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ShadowLedgerEntries] FOR fabric.[ShadowLedgerEntries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sovereign_override_registry' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sovereign_override_registry','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sovereign_override_registry] FOR fabric.[sovereign_override_registry]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sovereign_vaults' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sovereign_vaults','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sovereign_vaults] FOR fabric.[sovereign_vaults]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sre_metrics_snapshots' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sre_metrics_snapshots','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sre_metrics_snapshots] FOR fabric.[sre_metrics_snapshots]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='sre_slo_definitions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.sre_slo_definitions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[sre_slo_definitions] FOR fabric.[sre_slo_definitions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='StagedTransactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.StagedTransactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[StagedTransactions] FOR fabric.[StagedTransactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='swift_bic_configurations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.swift_bic_configurations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[swift_bic_configurations] FOR fabric.[swift_bic_configurations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='systemic_insurance_funds' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.systemic_insurance_funds','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[systemic_insurance_funds] FOR fabric.[systemic_insurance_funds]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='tbill_issuances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.tbill_issuances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[tbill_issuances] FOR fabric.[tbill_issuances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='tenant_credentials' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.tenant_credentials','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[tenant_credentials] FOR fabric.[tenant_credentials]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='tenant_provisions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.tenant_provisions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[tenant_provisions] FOR fabric.[tenant_provisions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='threat_defense_events' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.threat_defense_events','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[threat_defense_events] FOR fabric.[threat_defense_events]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ThreeDSecureEnrollments' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ThreeDSecureEnrollments','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ThreeDSecureEnrollments] FOR fabric.[ThreeDSecureEnrollments]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='transaction_legs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.transaction_legs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[transaction_legs] FOR fabric.[transaction_legs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TransactionErrorLogs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TransactionErrorLogs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TransactionErrorLogs] FOR fabric.[TransactionErrorLogs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Transactions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Transactions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Transactions] FOR fabric.[Transactions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='treasury_ops_contacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.treasury_ops_contacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[treasury_ops_contacts] FOR fabric.[treasury_ops_contacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='treasury_ops_outreach_logs' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.treasury_ops_outreach_logs','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[treasury_ops_outreach_logs] FOR fabric.[treasury_ops_outreach_logs]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='treasury_vault_beneficiaries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.treasury_vault_beneficiaries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[treasury_vault_beneficiaries] FOR fabric.[treasury_vault_beneficiaries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='treasury_vault_entitlements' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.treasury_vault_entitlements','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[treasury_vault_entitlements] FOR fabric.[treasury_vault_entitlements]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryApprovalRecords' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryApprovalRecords','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryApprovalRecords] FOR fabric.[TreasuryApprovalRecords]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryBypassRequests' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryBypassRequests','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryBypassRequests] FOR fabric.[TreasuryBypassRequests]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryBypassResults' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryBypassResults','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryBypassResults] FOR fabric.[TreasuryBypassResults]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryCryptoPurchaseAuditTrail' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryCryptoPurchaseAuditTrail','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryCryptoPurchaseAuditTrail] FOR fabric.[TreasuryCryptoPurchaseAuditTrail]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryCryptoPurchaseWithdrawals' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryCryptoPurchaseWithdrawals','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryCryptoPurchaseWithdrawals] FOR fabric.[TreasuryCryptoPurchaseWithdrawals]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryFedwireDetails' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryFedwireDetails','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryFedwireDetails] FOR fabric.[TreasuryFedwireDetails]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryLiquidityCredits' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryLiquidityCredits','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryLiquidityCredits] FOR fabric.[TreasuryLiquidityCredits]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryMarketOrders' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryMarketOrders','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryMarketOrders] FOR fabric.[TreasuryMarketOrders]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryPaymentIntents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryPaymentIntents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryPaymentIntents] FOR fabric.[TreasuryPaymentIntents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryPidCodes' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryPidCodes','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryPidCodes] FOR fabric.[TreasuryPidCodes]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryRecipients' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryRecipients','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryRecipients] FOR fabric.[TreasuryRecipients]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryReservations' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryReservations','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryReservations] FOR fabric.[TreasuryReservations]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryTransferAuditArtifacts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryTransferAuditArtifacts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryTransferAuditArtifacts] FOR fabric.[TreasuryTransferAuditArtifacts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryTransferEvents' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryTransferEvents','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryTransferEvents] FOR fabric.[TreasuryTransferEvents]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryTransferInstructions' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryTransferInstructions','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryTransferInstructions] FOR fabric.[TreasuryTransferInstructions]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='TreasuryWhitelistedWallets' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.TreasuryWhitelistedWallets','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[TreasuryWhitelistedWallets] FOR fabric.[TreasuryWhitelistedWallets]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='UccFilings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.UccFilings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[UccFilings] FOR fabric.[UccFilings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='uetr_sync_ledger' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.uetr_sync_ledger','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[uetr_sync_ledger] FOR fabric.[uetr_sync_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='UllBroadcasts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.UllBroadcasts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[UllBroadcasts] FOR fabric.[UllBroadcasts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ULLComplianceBroadcasts' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ULLComplianceBroadcasts','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ULLComplianceBroadcasts] FOR fabric.[ULLComplianceBroadcasts]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='ULLSnapshots' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.ULLSnapshots','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[ULLSnapshots] FOR fabric.[ULLSnapshots]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='UnifiedAuditEntries' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.UnifiedAuditEntries','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[UnifiedAuditEntries] FOR fabric.[UnifiedAuditEntries]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='UserMigrationHistory' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.UserMigrationHistory','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[UserMigrationHistory] FOR fabric.[UserMigrationHistory]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='uv_sync_ledger' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.uv_sync_ledger','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[uv_sync_ledger] FOR fabric.[uv_sync_ledger]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='validation_gate_results' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.validation_gate_results','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[validation_gate_results] FOR fabric.[validation_gate_results]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Values' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Values','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Values] FOR fabric.[Values]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='vault_balances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.vault_balances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[vault_balances] FOR fabric.[vault_balances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='vault_forced_credits' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.vault_forced_credits','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[vault_forced_credits] FOR fabric.[vault_forced_credits]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='VaultBalances' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.VaultBalances','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[VaultBalances] FOR fabric.[VaultBalances]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='Vaults' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.Vaults','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[Vaults] FOR fabric.[Vaults]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='vectormesh_embeddings' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.vectormesh_embeddings','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[vectormesh_embeddings] FOR fabric.[vectormesh_embeddings]');
IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='zero_trust_policies' AND schema_id=SCHEMA_ID('dbo')) AND OBJECT_ID('fabric.zero_trust_policies','U') IS NOT NULL
    EXEC('CREATE SYNONYM dbo.[zero_trust_policies] FOR fabric.[zero_trust_policies]');
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
GO