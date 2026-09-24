
CREATE TABLE IF NOT EXISTS kore_id_type (
    code CHAR(2) PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS kore_treasury (
    code CHAR(1) PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS kore_network (
    code CHAR(5) PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS kore_network_current (
    code CHAR(8) PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS kore_currency (
    code CHAR(3) PRIMARY KEY,
    name TEXT NOT NULL,
    iso_code TEXT,
    hex_value TEXT
);

CREATE TABLE IF NOT EXISTS kore_sequence (
    mmyy CHAR(4) NOT NULL,
    ct CHAR(2) NOT NULL,
    t CHAR(1) NOT NULL,
    net CHAR(5) NOT NULL,
    ccc CHAR(3) NOT NULL,
    parent_seq INT NOT NULL DEFAULT 1,
    current_seq INT NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (mmyy, ct, t, net, ccc)
);

-- display_id is the assembled display number
-- <S1(8)>/<S2(8)>-<S3(4)>-<S4(4)>-<S5(4)>-<S6(12)> = 45 characters
-- (8 + 1 + 8 + 1 + 4 + 1 + 4 + 1 + 4 + 1 + 12). CHAR(34) truncated it.
CREATE TABLE IF NOT EXISTS kore_guid_registry (
    display_id VARCHAR(45) PRIMARY KEY,
    full_guid UUID NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(full_guid)
);

INSERT INTO kore_id_type (code, name, description) VALUES
('00', 'Standard', 'Standard KoreID type'),
('01', 'Vault', 'Vault KoreID type'),
('02', 'Transaction', 'Transaction KoreID type'),
('03', 'Message', 'Message KoreID type'),
('04', 'Voucher', 'Voucher KoreID type'),
('05', 'Krpt', 'Krpt KoreID type'),
('06', 'Lick', 'Lick KoreID type'),
('07', 'Entity', 'Entity KoreID type'),
('08', 'BiometricIdentity', 'Biometric Identity KoreID type'),
('09', 'SovereignRegistry', 'Sovereign Registry KoreID type'),
('0a', 'QuantumSatellite', 'Quantum Satellite KoreID type'),
('0b', 'OracleData', 'Oracle Data KoreID type'),
('0c', 'CrossChainBridge', 'Cross Chain Bridge KoreID type')
ON CONFLICT (code) DO NOTHING;

INSERT INTO kore_treasury (code, name, description) VALUES
('0', 'Default', 'Default treasury'),
('1', 'Primary', 'Primary treasury'),
('2', 'Secondary', 'Secondary treasury'),
('3', 'Reserve', 'Reserve treasury')
ON CONFLICT (code) DO NOTHING;

INSERT INTO kore_network (code, name, description) VALUES
('40001', 'KoreNet', 'Primary KoreNet network'),
('40002', 'TestNet', 'KoreNet test network'),
('40003', 'DevNet', 'KoreNet development network')
ON CONFLICT (code) DO NOTHING;

INSERT INTO kore_network_current (code, name, description) VALUES
('0a1b03e8', 'MainNet', 'KoreNet main network'),
('0a1b03e9', 'TestNet', 'KoreNet test network'),
('0a1b03ea', 'DevNet', 'KoreNet development network')
ON CONFLICT (code) DO NOTHING;

-- code = ISO-4217 numeric code; hex_value = CCC (that numeric code as 3 hex
-- digits), which is the S3 currency segment produced by currency_iso_to_hex().
INSERT INTO kore_currency (code, name, iso_code, hex_value) VALUES
('978', 'Euro', 'EUR', '3d2'),
('840', 'US Dollar', 'USD', '348'),
('826', 'British Pound', 'GBP', '33a'),
('710', 'South African Rand', 'ZAR', '2c6'),
('784', 'UAE Dirham', 'AED', '310')
ON CONFLICT (code) DO NOTHING;
