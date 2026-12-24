-- =====================================================================
-- KoreID Registry — canonical lookup tables (Tier 1 display-number segments
-- + Tier 2 secondary/extended record).  Additive & idempotent.
--
-- Single source of truth for interpreting every KoreID segment. Consumed by
-- symbolic/core/koreid_display_service.py (Tier 1) and services resolving the
-- full_guid -> extended record (Tier 2).
--
-- Display number (Tier 1, 45 chars):
--   DDMMYY TT / PPTNNNNN - CCCK - AAAA - BBBB - PPPPTCCCCRRR
--   S1: DDMMYY issue date + CT current id-type(2h)
--   S2: PT parent id-type(2h) + T parent treasury(1h) + PNNNNN parent network(5h)   [ORIGIN chain]
--   S3: CCC currency(3h = ISO-4217 numeric->hex) + CK XOR checksum(1h)
--   S4+S5: current network(8h, split 4/4)                                           [CURRENT chain]
--   S6: parent seq(4h) + T current treasury(1h) + current seq(4h) + nonce(3h)
--
-- Everything that does not fit the fixed display widths lives in Tier 2,
-- keyed by full_guid (see kore_guid_registry: display_id -> full_guid).
-- No value here is fabricated: currencies are ISO-4217 numeric->hex; networks,
-- treasuries and operation codes are platform-registry assignments (ratified
-- 2026-07-08). NEVER reassign an existing code — only append.
-- =====================================================================

-- ---------------------------------------------------------------------
-- TIER 1 — display-number segment lookups (extend the seed; do not alter).
-- ---------------------------------------------------------------------

-- kore_treasury (1-hex FAMILY): coarse routing family only. Specific treasury
-- identity lives in Tier-2 kore_treasury_full. 16 families max (0-f).
INSERT INTO kore_treasury (code, name, description)
SELECT v.code, v.name, v.description
FROM (VALUES
('4', 'Vector Zulu', 'Vector Zulu partner treasury family'),
('5', 'KoreNet Sovereign', 'KoreNet sovereign treasury family')
) AS v(code, name, description)
WHERE NOT EXISTS (SELECT 1 FROM kore_treasury t WHERE t.code = v.code);

-- kore_network (5-hex PARENT / origin network — KoreNet compact enum; 5 hex
-- cannot hold large EVM chain ids, so parent uses this registry enum).
INSERT INTO kore_network (code, name, description)
SELECT v.code, v.name, v.description
FROM (VALUES
('40010', 'Ethereum', 'Ethereum mainnet (origin/parent marker)'),
('40011', 'Tron', 'Tron mainnet (origin/parent marker)'),
('40012', 'Amitis', 'Amitis chain (origin/parent marker)'),
('40013', 'SWIFT', 'SWIFT fiat rail (fiat-origin marker)'),
('40014', 'Bitcoin', 'Bitcoin mainnet (origin/parent marker)')
) AS v(code, name, description)
WHERE NOT EXISTS (SELECT 1 FROM kore_network t WHERE t.code = v.code);
-- NOTE: existing 40001=KoreNet is the KoreChain mainnet origin marker.

-- kore_network_current (8-hex CURRENT network — self-documenting: the REAL
-- chain id where value sits now for EVM chains; KoreNet-assigned 0a1b04xx for
-- non-EVM / fiat rails that have no numeric chain id). Aids bridging: the id
-- literally names the destination chain.
INSERT INTO kore_network_current (code, name, description)
SELECT v.code, v.name, v.description
FROM (VALUES
('00000001', 'Ethereum Mainnet', 'EVM chain id 1'),
('2b6653dc', 'Tron Mainnet',     'Tron chain id 728126428'),
('00000038', 'BNB Smart Chain',  'EVM chain id 56'),
('00000089', 'Polygon PoS',      'EVM chain id 137'),
('0a1b0401', 'Amitis',           'KoreNet-assigned (no EVM chain id)'),
('0a1b0402', 'SWIFT Rail',       'KoreNet-assigned (fiat rail, not a chain)'),
('0a1b0403', 'Bitcoin Mainnet',  'KoreNet-assigned (UTXO chain, no EVM chain id)')
) AS v(code, name, description)
WHERE NOT EXISTS (SELECT 1 FROM kore_network_current t WHERE t.code = v.code);
-- NOTE: existing 0a1b03e8/e9/ea = KoreChain Main/Test/Dev.

-- kore_currency (3-hex = ISO-4217 numeric -> hex, DETERMINISTIC via
-- currency_iso_to_hex()). Crypto has no ISO-4217 code -> private range 900-999.
INSERT INTO kore_currency (code, name, iso_code, hex_value)
SELECT v.code, v.name, v.iso_code, v.hex_value
FROM (VALUES
('756', 'Swiss Franc',        'CHF',  '2f4'),
('392', 'Japanese Yen',       'JPY',  '188'),
('702', 'Singapore Dollar',   'SGD',  '2be'),
('901', 'Bitcoin',            'BTC',  '385'),   -- private range (no ISO-4217)
('902', 'Tether USD',         'USDT', '386'),   -- private range (no ISO-4217)
('903', 'USD Coin',           'USDC', '387')    -- private range (no ISO-4217)
) AS v(code, name, iso_code, hex_value)
WHERE NOT EXISTS (SELECT 1 FROM kore_currency t WHERE t.code = v.code);
-- NOTE: existing seed already holds USD 840->348, GBP 826->33a, EUR 978->3d2,
-- ZAR 710->2c6, AED 784->310 (all ISO-4217 numeric -> hex).

-- ---------------------------------------------------------------------
-- TIER 2 — secondary / extended record (keyed by full_guid). Uncapped:
-- carries what does not fit the compact display number.
-- ---------------------------------------------------------------------

-- Operation taxonomy. 2-hex codes in the reserved operation range 0x20-0x2f
-- (never collides with kore_id_type entity codes 0x00-0x0c). Answers "what
-- code is DEPOSIT/MINT/..." while living outside the entity-type namespace.
IF OBJECT_ID(N'kore_operation_type', 'U') IS NULL
CREATE TABLE kore_operation_type (
    code CHAR(2) PRIMARY KEY,
    name NVARCHAR(200) NOT NULL,
    description NVARCHAR(MAX)
);
INSERT INTO kore_operation_type (code, name, description)
SELECT v.code, v.name, v.description
FROM (VALUES
('20', 'DEPOSIT',        'Inbound funding of a KoreNet position'),
('21', 'WITHDRAWAL',     'Outbound removal from a KoreNet position'),
('22', 'PAYMENT',        'Bank-to-bank / counterparty transfer'),
('23', 'MINT',           'Mirror-token mint against an inbound payment'),
('24', 'SETTLE',         'Settlement of a mirrored/cleared position'),
('25', 'REDEEM',         'Redemption of a mirror token for value'),
('26', 'BURN_SELL',      'Burn-on-sell of a mirror token'),
('27', 'CLOSE',          'Close-out of a position/lifecycle'),
('28', 'ANCHOR_CONFIRM', 'Confirmation anchor back to KoreChain'),
('29', 'GENESIS_ORCHESTRATION', 'Genesis parallel/repeat orchestration run'),
('2a', 'AUDIT',          'Audit / military-grade audit orchestration run'),
('2b', 'HEALTH_CHECK',   'Orchestrator health-check operation'),
('2c', 'CYCLE',          'Repeat/parallel orchestration cycle')
) AS v(code, name, description)
WHERE NOT EXISTS (SELECT 1 FROM kore_operation_type t WHERE t.code = v.code);

-- Financial message taxonomy (ISO 20022 / SWIFT MT).
IF OBJECT_ID(N'kore_message_type', 'U') IS NULL
CREATE TABLE kore_message_type (
    code NVARCHAR(50) PRIMARY KEY,
    name NVARCHAR(200) NOT NULL
);
INSERT INTO kore_message_type (code, name)
SELECT v.code, v.name
FROM (VALUES
('pacs.008', 'FI to FI Customer Credit Transfer'),
('pacs.009', 'Financial Institution Credit Transfer'),
('pacs.002', 'FI to FI Payment Status Report'),
('camt.053', 'Bank to Customer Statement'),
('camt.054', 'Bank to Customer Debit/Credit Notification'),
('MT103',    'Single Customer Credit Transfer'),
('MT202',    'General Financial Institution Transfer'),
('MT202COV', 'Cover Payment'),
('MT910',    'Confirmation of Credit'),
('MT950',    'Statement Message')
) AS v(code, name)
WHERE NOT EXISTS (SELECT 1 FROM kore_message_type t WHERE t.code = v.code);

-- Full chain descriptor (uncapped). Links a display current-network code to
-- its real-world chain metadata.
IF OBJECT_ID(N'kore_network_full', 'U') IS NULL
CREATE TABLE kore_network_full (
    current_code   CHAR(8) PRIMARY KEY,   -- FK -> kore_network_current.code
    parent_code    CHAR(5),               -- FK -> kore_network.code
    name           NVARCHAR(200) NOT NULL,
    chain_id       NVARCHAR(50),          -- real numeric chain id where applicable
    family         NVARCHAR(20),          -- EVM | UTXO | FIAT_RAIL | KORECHAIN
    finality       NVARCHAR(50),
    native_asset   NVARCHAR(20)
);
INSERT INTO kore_network_full (current_code, parent_code, name, chain_id, family, finality, native_asset)
SELECT v.current_code, v.parent_code, v.name, v.chain_id, v.family, v.finality, v.native_asset
FROM (VALUES
('0a1b03e8', '40001', 'KoreChain Mainnet',  'korechain-1', 'KORECHAIN', 'instant',   'KUSD'),
('00000001', '40010', 'Ethereum Mainnet',   '1',           'EVM',       'probabilistic', 'ETH'),
('2b6653dc', '40011', 'Tron Mainnet',       '728126428',   'EVM',       'probabilistic', 'TRX'),
('00000038', '40010', 'BNB Smart Chain',    '56',          'EVM',       'probabilistic', 'BNB'),
('00000089', '40010', 'Polygon PoS',        '137',         'EVM',       'probabilistic', 'MATIC'),
('0a1b0401', '40012', 'Amitis',             NULL,          'KORECHAIN', 'instant',   'AMT'),
('0a1b0402', '40013', 'SWIFT Rail',         NULL,          'FIAT_RAIL', 'settlement','FIAT'),
('0a1b0403', '40014', 'Bitcoin Mainnet',    'bitcoin',     'UTXO',      'probabilistic', 'BTC')
) AS v(current_code, parent_code, name, chain_id, family, finality, native_asset)
WHERE NOT EXISTS (SELECT 1 FROM kore_network_full t WHERE t.current_code = v.current_code);

-- Full asset descriptor (uncapped): token contracts / mint addresses behind a
-- display currency hex.
IF OBJECT_ID(N'kore_asset_full', 'U') IS NULL
CREATE TABLE kore_asset_full (
    code             NVARCHAR(100) PRIMARY KEY,
    symbol           NVARCHAR(20) NOT NULL,
    name             NVARCHAR(200),
    currency_hex     CHAR(3),             -- FK -> kore_currency.hex_value
    network_current  CHAR(8),             -- FK -> kore_network_current.code
    contract_address NVARCHAR(200),       -- token contract / mint addr (NULL for native/fiat)
    decimals         INT
);
INSERT INTO kore_asset_full (code, symbol, name, currency_hex, network_current, contract_address, decimals)
SELECT v.code, v.symbol, v.name, v.currency_hex, v.network_current, v.contract_address, v.decimals
FROM (VALUES
('USDT-ETH', 'USDT', 'Tether USD (Ethereum)', '386', '00000001', '0xdAC17F958D2ee523a2206206994597C13D831ec7', 6),
('USDC-ETH', 'USDC', 'USD Coin (Ethereum)',   '387', '00000001', '0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48', 6),
('BTC-BTC',  'BTC',  'Bitcoin',               '385', '0a1b0403', NULL, 8)
) AS v(code, symbol, name, currency_hex, network_current, contract_address, decimals)
WHERE NOT EXISTS (SELECT 1 FROM kore_asset_full t WHERE t.code = v.code);

-- Full treasury identity (uncapped) mapped to a 1-hex display family.
IF OBJECT_ID(N'kore_treasury_full', 'U') IS NULL
CREATE TABLE kore_treasury_full (
    code          NVARCHAR(100) PRIMARY KEY,
    name          NVARCHAR(200) NOT NULL,
    family_code   CHAR(1),               -- FK -> kore_treasury.code (display family)
    koreid        NVARCHAR(100),         -- the treasury's own entity KoreID
    custodian     NVARCHAR(200)
);
INSERT INTO kore_treasury_full (code, name, family_code, koreid, custodian)
SELECT v.code, v.name, v.family_code, v.koreid, v.custodian
FROM (VALUES
('VZ-PRIMARY',      'Vector Zulu Primary Treasury',       '4', NULL, 'Vector Zulu'),
('KORENET-SOV',     'KoreNet Sovereign Treasury',         '5', NULL, 'Kore Collective (Pty) Ltd'),
('CSRB-RESERVE',    'Commonwealth Sovereign Reserve Bank','3', NULL, 'Kore Collective (Pty) Ltd'),
('UAK-TREASURY',    'United African Kingdom Treasury',    '5', NULL, 'United African Kingdom'),
('DRAGON-ROYAL',    'Royal Dragon Vault Cluster',         '3', NULL, 'Eternal Dragon Kingdom')
) AS v(code, name, family_code, koreid, custodian)
WHERE NOT EXISTS (SELECT 1 FROM kore_treasury_full t WHERE t.code = v.code);

-- Extended (secondary) record keyed by the full GUID. The display number is
-- the small routing/lineage key; this is the uncapped attribute record.
IF OBJECT_ID(N'kore_id_extended', 'U') IS NULL
CREATE TABLE kore_id_extended (
    full_guid          UNIQUEIDENTIFIER PRIMARY KEY,   -- FK -> kore_guid_registry.full_guid
    display_id         VARCHAR(45),                    -- FK -> kore_guid_registry.display_id
    current_operation  CHAR(2),                        -- FK -> kore_operation_type.code
    message_type       NVARCHAR(50),                   -- FK -> kore_message_type.code
    entity_koreid      NVARCHAR(100),
    counterparty_koreid NVARCHAR(100),
    treasury_full_code NVARCHAR(100),                  -- FK -> kore_treasury_full.code
    asset_code         NVARCHAR(100),                  -- FK -> kore_asset_full.code
    sanctions_ref      NVARCHAR(200),
    metadata           NVARCHAR(MAX) DEFAULT '{}' CHECK (ISJSON(metadata) = 1),
    created_at         DATETIME2 DEFAULT sysutcdatetime()
);

-- BIC directory <-> KoreID mapping. Companion reference table (additive) that
-- the bank registries join to, so a correct KoreID can be assembled per
-- counterparty straight from its BIC.
IF OBJECT_ID(N'kore_bic_koreid', 'U') IS NULL
CREATE TABLE kore_bic_koreid (
    bic                  NVARCHAR(11) PRIMARY KEY,
    bank_name            NVARCHAR(200),
    kore_network_parent  CHAR(5),   -- FK -> kore_network.code (their settlement rail/chain origin)
    kore_network_current CHAR(8),   -- FK -> kore_network_current.code
    kore_currency        CHAR(3),   -- FK -> kore_currency.hex_value (primary ccy)
    entity_koreid        NVARCHAR(100) -- the bank's own entity KoreID (Tier-2 identity)
);
-- Example rows (SWIFT-settling banks route via the SWIFT fiat rail):
INSERT INTO kore_bic_koreid (bic, bank_name, kore_network_parent, kore_network_current, kore_currency, entity_koreid)
SELECT v.bic, v.bank_name, v.kore_network_parent, v.kore_network_current, v.kore_currency, v.entity_koreid
FROM (VALUES
('SBZAZAJJ', 'Standard Bank of South Africa', '40013', '0a1b0402', '2c6', NULL),
('CSRBKORE', 'Commonwealth Sovereign Reserve Bank', '40001', '0a1b03e8', '348', NULL)
) AS v(bic, bank_name, kore_network_parent, kore_network_current, kore_currency, entity_koreid)
WHERE NOT EXISTS (SELECT 1 FROM kore_bic_koreid t WHERE t.bic = v.bic);
