-- CRM main contract -> KoreNetProd crm schema: ADDITIVE alignment (prepared, not applied).
-- Evidence: read-only sys.* metadata of korenet-sql-san-prod/KoreNetProd captured 2026-10-12,
-- sha256 55bab8f17c581fd0d2fbeec95888a4db1491263e1d828e4589cceb10b3adf933. Review: services/crm-portal/CRM_SQL_MAPPING_REVIEW.md (decisions D2-D4).
-- Adds only missing NULLable columns; no data, defaults, type changes, drops or version stamp.
-- crm_pnr_go_live_state is excluded: production uses a different key/shape (decision D4).
-- Apply only through the approved CRM migration runbook with PNR preflight; never at app startup.
SET XACT_ABORT ON;

BEGIN TRANSACTION;

IF COL_LENGTH(N'crm.crm_card_fund_settlements', N'apo_visible_at') IS NULL ALTER TABLE crm.[crm_card_fund_settlements] ADD [apo_visible_at] DATETIMEOFFSET(6) NULL;
IF COL_LENGTH(N'crm.crm_card_fund_settlements', N'apo_dependable_at') IS NULL ALTER TABLE crm.[crm_card_fund_settlements] ADD [apo_dependable_at] DATETIMEOFFSET(6) NULL;
IF COL_LENGTH(N'crm.crm_card_fund_settlements', N'apo_available_at') IS NULL ALTER TABLE crm.[crm_card_fund_settlements] ADD [apo_available_at] DATETIMEOFFSET(6) NULL;
IF COL_LENGTH(N'crm.crm_card_fund_settlements', N'sovereign_stack_ref') IS NULL ALTER TABLE crm.[crm_card_fund_settlements] ADD [sovereign_stack_ref] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_card_fund_settlements', N'actor') IS NULL ALTER TABLE crm.[crm_card_fund_settlements] ADD [actor] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'cusip') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [cusip] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'cins') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [cins] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'kore_id') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [kore_id] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'issuer_bic') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [issuer_bic] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'holder') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [holder] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'holder_lei') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [holder_lei] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'beneficiary_id') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [beneficiary_id] UNIQUEIDENTIFIER NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'corporate_entity') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [corporate_entity] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'corporate_lei') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [corporate_lei] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'corporate_jurisdiction') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [corporate_jurisdiction] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'corporate_registration_number') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [corporate_registration_number] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_standard') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_standard] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_uv') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_uv] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_omni_view') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_omni_view] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_omega_celestial') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_omega_celestial] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_omega_ultra_prime') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_omega_ultra_prime] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_sovereign') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_sovereign] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_liquidity') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_liquidity] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_settlement') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_settlement] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_authentication_ref') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_authentication_ref] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'lick_hmac_key_ref') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [lick_hmac_key_ref] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'uv_standard') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [uv_standard] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'uv_omni_view') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [uv_omni_view] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'uv_quantum_global') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [uv_quantum_global] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'uv_omega_celestial') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [uv_omega_celestial] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'uv_sovereign') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [uv_sovereign] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'uv_authentication_ref') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [uv_authentication_ref] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'uv_seal_class') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [uv_seal_class] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'enterprise_korenet_integration') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [enterprise_korenet_integration] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'enterprise_lick_full_stack') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [enterprise_lick_full_stack] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'enterprise_uv_full_stack') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [enterprise_uv_full_stack] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'enterprise_orchestration_ref') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [enterprise_orchestration_ref] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'enterprise_settlement_protocol') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [enterprise_settlement_protocol] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'enterprise_clearing_protocol') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [enterprise_clearing_protocol] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'enterprise_registry_sync') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [enterprise_registry_sync] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'euroclear_isin') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [euroclear_isin] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'clearstream_isin') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [clearstream_isin] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'bloomberg_ticker') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [bloomberg_ticker] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'bloomberg_id') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [bloomberg_id] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'binance_account_id') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [binance_account_id] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'okx_trading_symbol') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [okx_trading_symbol] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'smart_contract_address') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [smart_contract_address] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'smart_contract_network') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [smart_contract_network] NVARCHAR(MAX) NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'is_tokenised') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [is_tokenised] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'is_globally_searchable') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [is_globally_searchable] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_long_form') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_long_form] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_ownership_cert') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_ownership_cert] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_pacs008') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_pacs008] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_mt103') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_mt103] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_mt950') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_mt950] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_balance_sheet') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_balance_sheet] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_black_screen') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_black_screen] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_isin') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_isin] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_clearstream') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_clearstream] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_euroclear') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_euroclear] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_binance') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_binance] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_tokenisation') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_tokenisation] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_pof') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_pof] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_ledger_recon') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_ledger_recon] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_nostro_recon') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_nostro_recon] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'ncd_pack_location_of_funds') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [ncd_pack_location_of_funds] BIT NULL;
IF COL_LENGTH(N'crm.crm_enterprise_sovereign_ncd', N'notes') IS NULL ALTER TABLE crm.[crm_enterprise_sovereign_ncd] ADD [notes] NVARCHAR(MAX) NULL;

IF OBJECT_ID(N'crm.crm_sql_schema_versions', N'U') IS NULL CREATE TABLE crm.crm_sql_schema_versions (version nvarchar(128) NOT NULL PRIMARY KEY, applied_at datetimeoffset(6) NOT NULL DEFAULT SYSUTCDATETIME());

COMMIT TRANSACTION;
