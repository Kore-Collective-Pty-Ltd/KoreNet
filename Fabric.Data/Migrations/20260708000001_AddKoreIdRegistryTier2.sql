-- =====================================================================
-- 20260708000001_AddKoreIdRegistryTier2
-- Applies the KoreID two-tier registry: extends the Tier-1 display-number
-- seed and creates the Tier-2 secondary/extended tables + BIC mapping.
-- Idempotent (ON CONFLICT / IF NOT EXISTS) — safe to re-run.
-- Mirrors config/koreid/koreid_registry_tables.sql (canonical reference).
-- Depends on: create_koreid_lookup_tables.sql (base Tier-1 tables + seed).
-- Codes are append-only and never fabricated (currencies = ISO-4217->hex).
-- =====================================================================

-- Guard: ensure the base Tier-1 tables exist before extending them.
CREATE TABLE IF NOT EXISTS kore_id_type (code CHAR(2) PRIMARY KEY, name TEXT NOT NULL, description TEXT);
CREATE TABLE IF NOT EXISTS kore_treasury (code CHAR(1) PRIMARY KEY, name TEXT NOT NULL, description TEXT);
CREATE TABLE IF NOT EXISTS kore_network (code CHAR(5) PRIMARY KEY, name TEXT NOT NULL, description TEXT);
CREATE TABLE IF NOT EXISTS kore_network_current (code CHAR(8) PRIMARY KEY, name TEXT NOT NULL, description TEXT);
CREATE TABLE IF NOT EXISTS kore_currency (code CHAR(3) PRIMARY KEY, name TEXT NOT NULL, iso_code TEXT, hex_value TEXT);

-- ---- TIER 1 seed extensions -----------------------------------------
INSERT INTO kore_treasury (code, name, description) VALUES
('4', 'Vector Zulu', 'Vector Zulu partner treasury family'),
('5', 'KoreNet Sovereign', 'KoreNet sovereign treasury family')
ON CONFLICT (code) DO NOTHING;

INSERT INTO kore_network (code, name, description) VALUES
('40010', 'Ethereum', 'Ethereum mainnet (origin/parent marker)'),
('40011', 'Tron', 'Tron mainnet (origin/parent marker)'),
('40012', 'Amitis', 'Amitis chain (origin/parent marker)'),
('40013', 'SWIFT', 'SWIFT fiat rail (fiat-origin marker)'),
('40014', 'Bitcoin', 'Bitcoin mainnet (origin/parent marker)')
ON CONFLICT (code) DO NOTHING;

INSERT INTO kore_network_current (code, name, description) VALUES
('00000001', 'Ethereum Mainnet', 'EVM chain id 1'),
('2b6653dc', 'Tron Mainnet',     'Tron chain id 728126428'),
('00000038', 'BNB Smart Chain',  'EVM chain id 56'),
('00000089', 'Polygon PoS',      'EVM chain id 137'),
('0a1b0401', 'Amitis',           'KoreNet-assigned (no EVM chain id)'),
('0a1b0402', 'SWIFT Rail',       'KoreNet-assigned (fiat rail, not a chain)'),
('0a1b0403', 'Bitcoin Mainnet',  'KoreNet-assigned (UTXO chain, no EVM chain id)')
ON CONFLICT (code) DO NOTHING;

INSERT INTO kore_currency (code, name, iso_code, hex_value) VALUES
('756', 'Swiss Franc',      'CHF',  '2f4'),
('392', 'Japanese Yen',     'JPY',  '188'),
('702', 'Singapore Dollar', 'SGD',  '2be'),
('901', 'Bitcoin',          'BTC',  '385'),
('902', 'Tether USD',       'USDT', '386'),
('903', 'USD Coin',         'USDC', '387')
ON CONFLICT (code) DO NOTHING;

-- ---- TIER 2 schema + seed -------------------------------------------
CREATE TABLE IF NOT EXISTS kore_operation_type (code CHAR(2) PRIMARY KEY, name TEXT NOT NULL, description TEXT);
INSERT INTO kore_operation_type (code, name, description) VALUES
('20', 'DEPOSIT', 'Inbound funding of a KoreNet position'),
('21', 'WITHDRAWAL', 'Outbound removal from a KoreNet position'),
('22', 'PAYMENT', 'Bank-to-bank / counterparty transfer'),
('23', 'MINT', 'Mirror-token mint against an inbound payment'),
('24', 'SETTLE', 'Settlement of a mirrored/cleared position'),
('25', 'REDEEM', 'Redemption of a mirror token for value'),
('26', 'BURN_SELL', 'Burn-on-sell of a mirror token'),
('27', 'CLOSE', 'Close-out of a position/lifecycle'),
('28', 'ANCHOR_CONFIRM', 'Confirmation anchor back to KoreChain')
ON CONFLICT (code) DO NOTHING;

CREATE TABLE IF NOT EXISTS kore_message_type (code TEXT PRIMARY KEY, name TEXT NOT NULL);
INSERT INTO kore_message_type (code, name) VALUES
('pacs.008', 'FI to FI Customer Credit Transfer'),
('pacs.009', 'Financial Institution Credit Transfer'),
('pacs.002', 'FI to FI Payment Status Report'),
('camt.053', 'Bank to Customer Statement'),
('camt.054', 'Bank to Customer Debit/Credit Notification'),
('MT103', 'Single Customer Credit Transfer'),
('MT202', 'General Financial Institution Transfer'),
('MT202COV', 'Cover Payment'),
('MT910', 'Confirmation of Credit'),
('MT950', 'Statement Message')
ON CONFLICT (code) DO NOTHING;

CREATE TABLE IF NOT EXISTS kore_network_full (
    current_code CHAR(8) PRIMARY KEY, parent_code CHAR(5), name TEXT NOT NULL,
    chain_id TEXT, family TEXT, finality TEXT, native_asset TEXT);
INSERT INTO kore_network_full (current_code, parent_code, name, chain_id, family, finality, native_asset) VALUES
('0a1b03e8', '40001', 'KoreChain Mainnet', 'korechain-1', 'KORECHAIN', 'instant', 'KUSD'),
('00000001', '40010', 'Ethereum Mainnet', '1', 'EVM', 'probabilistic', 'ETH'),
('2b6653dc', '40011', 'Tron Mainnet', '728126428', 'EVM', 'probabilistic', 'TRX'),
('00000038', '40010', 'BNB Smart Chain', '56', 'EVM', 'probabilistic', 'BNB'),
('00000089', '40010', 'Polygon PoS', '137', 'EVM', 'probabilistic', 'MATIC'),
('0a1b0401', '40012', 'Amitis', NULL, 'KORECHAIN', 'instant', 'AMT'),
('0a1b0402', '40013', 'SWIFT Rail', NULL, 'FIAT_RAIL', 'settlement', 'FIAT'),
('0a1b0403', '40014', 'Bitcoin Mainnet', 'bitcoin', 'UTXO', 'probabilistic', 'BTC')
ON CONFLICT (current_code) DO NOTHING;

CREATE TABLE IF NOT EXISTS kore_asset_full (
    code TEXT PRIMARY KEY, symbol TEXT NOT NULL, name TEXT, currency_hex CHAR(3),
    network_current CHAR(8), contract_address TEXT, decimals INT);
INSERT INTO kore_asset_full (code, symbol, name, currency_hex, network_current, contract_address, decimals) VALUES
('USDT-ETH', 'USDT', 'Tether USD (Ethereum)', '386', '00000001', '0xdAC17F958D2ee523a2206206994597C13D831ec7', 6),
('USDC-ETH', 'USDC', 'USD Coin (Ethereum)', '387', '00000001', '0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48', 6),
('BTC-BTC', 'BTC', 'Bitcoin', '385', '0a1b0403', NULL, 8)
ON CONFLICT (code) DO NOTHING;

CREATE TABLE IF NOT EXISTS kore_treasury_full (
    code TEXT PRIMARY KEY, name TEXT NOT NULL, family_code CHAR(1), koreid TEXT, custodian TEXT);
INSERT INTO kore_treasury_full (code, name, family_code, koreid, custodian) VALUES
('VZ-PRIMARY', 'Vector Zulu Primary Treasury', '4', NULL, 'Vector Zulu'),
('KORENET-SOV', 'KoreNet Sovereign Treasury', '5', NULL, 'Kore Collective (Pty) Ltd'),
('CSRB-RESERVE', 'Commonwealth Sovereign Reserve Bank', '3', NULL, 'Kore Collective (Pty) Ltd'),
('UAK-TREASURY', 'United African Kingdom Treasury', '5', NULL, 'United African Kingdom'),
('DRAGON-ROYAL', 'Royal Dragon Vault Cluster', '3', NULL, 'Eternal Dragon Kingdom')
ON CONFLICT (code) DO NOTHING;

CREATE TABLE IF NOT EXISTS kore_id_extended (
    full_guid UUID PRIMARY KEY, display_id VARCHAR(45), current_operation CHAR(2),
    message_type TEXT, entity_koreid TEXT, counterparty_koreid TEXT, treasury_full_code TEXT,
    asset_code TEXT, sanctions_ref TEXT, metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS kore_bic_koreid (
    bic TEXT PRIMARY KEY, bank_name TEXT, kore_network_parent CHAR(5),
    kore_network_current CHAR(8), kore_currency CHAR(3), entity_koreid TEXT);
INSERT INTO kore_bic_koreid (bic, bank_name, kore_network_parent, kore_network_current, kore_currency, entity_koreid) VALUES
('SBZAZAJJ', 'Standard Bank of South Africa', '40013', '0a1b0402', '2c6', NULL),
('CSRBKORE', 'Commonwealth Sovereign Reserve Bank', '40001', '0a1b03e8', '348', NULL)
ON CONFLICT (bic) DO NOTHING;
