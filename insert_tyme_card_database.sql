-- Insert Tyme card into production database with proper persistence
-- Card: 4847956084075078, Vault: 550e8400-e29b-41d4-a716-446655440000

-- Insert card record
INSERT INTO cards (
    id, card_number_hash, card_last_4, card_network, vault_id,
    is_primary_funding, balance, currency, available_balance, pending_balance,
    is_active, is_locked, auto_topup_enabled, auto_topup_threshold, auto_topup_amount,
    three_d_secure_enabled, contactless_enabled, online_transactions_enabled,
    international_transactions_enabled, atm_withdrawals_enabled,
    ledger_sync_enabled, balance_sync_enabled, created_at, last_modified
) VALUES (
    'cc521f3a-77a3-434c-80c7-13174fa91b2d',
    'tJZM8Hn8K3vW5xQz7YpL9mN2bV4cX6dF1gH3jK5lM7nP9qR2sT4vW6xY8zA1bC3',
    '5078',
    'TymeBank',
    '550e8400-e29b-41d4-a716-446655440000',
    true,
    5000000.00,
    'ZAR',
    5000000.00,
    0.00,
    true,
    false,
    true,
    100000.00,
    500000.00,
    true,
    true,
    true,
    true,
    true,
    true,
    true,
    NOW(),
    NOW()
) ON CONFLICT (id) DO UPDATE SET
    card_last_4 = '5078',
    card_network = 'TymeBank',
    vault_id = '550e8400-e29b-41d4-a716-446655440000',
    is_primary_funding = true,
    balance = 5000000.00,
    available_balance = 5000000.00,
    is_active = true,
    last_modified = NOW();

-- Insert card-vault pairing
INSERT INTO card_vault_pairings (
    id, card_id, vault_id, is_primary_funding, pairing_status, paired_at
) VALUES (
    gen_random_uuid()::text,
    'cc521f3a-77a3-434c-80c7-13174fa91b2d',
    '550e8400-e29b-41d4-a716-446655440000',
    true,
    'ACTIVE',
    NOW()
) ON CONFLICT (id) DO NOTHING;

-- Verify insertion
SELECT 
    id, card_last_4, card_network, vault_id, balance, currency, is_active
FROM cards 
WHERE id = 'cc521f3a-77a3-434c-80c7-13174fa91b2d';

SELECT 
    id, card_id, vault_id, pairing_status, is_primary_funding
FROM card_vault_pairings 
WHERE card_id = 'cc521f3a-77a3-434c-80c7-13174fa91b2d';
