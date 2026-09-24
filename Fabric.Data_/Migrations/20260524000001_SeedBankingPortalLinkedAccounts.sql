-- Migration: SeedBankingPortalLinkedAccounts
-- Created: 2026-05-24
-- Description: Live rows for banking.korenet.cloud BFF (linked_bank_accounts)

INSERT INTO linked_bank_accounts (
    id, vault_id, kore_id, role, account_name, bank_name, swift_code,
    account_number, currency, jurisdiction, available_balance, pending_balance,
    is_reconciled, linked_at, linked_by
)
VALUES
(
    'lba-bryan-usd-hsbc', 'KORE-VAULT-PRIMARY', 'bryan@korenet.cloud', 'treasury',
    'Bryan Maiden Operating USD', 'HSBC UK', 'HBUKGB4B',
    '****4821', 'USD', 'GB', 1250000.00, 0.00,
    TRUE, NOW() AT TIME ZONE 'utc', 'bryan@korenet.cloud'
),
(
    'lba-bryan-zar-investec', 'KORE-VAULT-ZA', 'bryan@korenet.cloud', 'nostro',
    'Bryan Maiden ZAR Nostro', 'Investec', 'IVESZAJJ',
    '****9102', 'ZAR', 'ZA', 48500000.00, 125000.00,
    TRUE, NOW() AT TIME ZONE 'utc', 'bryan@korenet.cloud'
),
(
    'lba-bryan-eur-deutsche', 'KORE-VAULT-EU', 'bryan@korenet.cloud', 'correspondent',
    'Bryan Maiden EUR Correspondent', 'Deutsche Bank', 'DEUTDEFF',
    '****3374', 'EUR', 'DE', 890000.00, 15000.00,
    TRUE, NOW() AT TIME ZONE 'utc', 'bryan@korenet.cloud'
),
(
    'lba-korenet-usd-jpm', 'KORE-VAULT-PRIMARY', 'treasury@korenet.cloud', 'treasury',
    'KoreNet Treasury USD', 'J.P. Morgan', 'CHASUS33',
    '****0001', 'USD', 'US', 250000000.00, 0.00,
    TRUE, NOW() AT TIME ZONE 'utc', 'bryan@korenet.cloud'
)
ON CONFLICT (id) DO UPDATE SET
    available_balance = EXCLUDED.available_balance,
    pending_balance = EXCLUDED.pending_balance,
    is_reconciled = EXCLUDED.is_reconciled,
    linked_at = EXCLUDED.linked_at,
    linked_by = EXCLUDED.linked_by;

CREATE TABLE IF NOT EXISTS fx_rates (
    id SERIAL PRIMARY KEY,
    from_currency VARCHAR(10) NOT NULL,
    to_currency VARCHAR(10) NOT NULL,
    rate NUMERIC(18, 8) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_fx_rates_pair ON fx_rates (from_currency, to_currency);

INSERT INTO fx_rates (from_currency, to_currency, rate, updated_at)
VALUES
    ('USD', 'EUR', 0.92, NOW() AT TIME ZONE 'utc'),
    ('USD', 'GBP', 0.79, NOW() AT TIME ZONE 'utc'),
    ('USD', 'ZAR', 18.25, NOW() AT TIME ZONE 'utc'),
    ('EUR', 'GBP', 0.86, NOW() AT TIME ZONE 'utc'),
    ('EUR', 'USD', 1.09, NOW() AT TIME ZONE 'utc'),
    ('GBP', 'USD', 1.27, NOW() AT TIME ZONE 'utc')
ON CONFLICT (from_currency, to_currency) DO UPDATE SET
    rate = EXCLUDED.rate,
    updated_at = EXCLUDED.updated_at;

CREATE TABLE IF NOT EXISTS canonical_payment_rail_sync_state (
    rail_id VARCHAR(64) PRIMARY KEY,
    rail_name VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    corridor VARCHAR(64) NOT NULL DEFAULT 'global'
);

INSERT INTO canonical_payment_rail_sync_state (rail_id, rail_name, status, corridor)
VALUES
    ('swift', 'SWIFT', 'active', 'global'),
    ('sepa', 'SEPA', 'active', 'eu'),
    ('ach', 'ACH', 'active', 'us'),
    ('rtgs', 'SA-RTGS', 'active', 'za'),
    ('internal', 'KoreNet Internal', 'active', 'internal')
ON CONFLICT (rail_id) DO UPDATE SET
    rail_name = EXCLUDED.rail_name,
    status = EXCLUDED.status,
    corridor = EXCLUDED.corridor;
