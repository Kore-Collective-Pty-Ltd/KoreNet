-- Insert Tyme card into production database with correct schema
-- Card: 484795XXXXXX5078, Vault: 550e8400-e29b-41d4-a716-446655440000

-- Insert card record with correct column names
INSERT INTO "CardRecords" (
    card_id,
    card_number,
    card_holder_name,
    card_status,
    issuer,
    card_type,
    expiry_date,
    daily_limit,
    monthly_limit,
    available_balance,
    currency,
    features,
    metadata,
    created_at,
    updated_at
) VALUES (
    'cc521f3a-77a3-434c-80c7-13174fa91b2d'::uuid,
    '484795XXXXXX5078',
    'Bryan Maiden',
    'Active',
    'TymeBank',
    'TymeBank Debit',
    '2028-08-31'::date,
    NULL,
    NULL,
    5000000.00,
    'ZAR',
    '{"threeDSecureEnabled":true,"contactlessEnabled":true,"onlineTransactionsEnabled":true,"internationalTransactionsEnabled":true,"atmWithdrawalsEnabled":true,"ledgerSyncEnabled":true,"balanceSyncEnabled":true}'::jsonb,
    '{"provider":"TymeBank","bankAccount":"53000838161","threeDSecurePhone":"+27738555959","cardNumberHash":"WYgDgGfzAQFh9SI57Xx1zBzna1tY8vKBZhx6kErcV/c=","pairedAt":"2025-10-29T01:56:00Z","pairedBy":"database-direct","expiryDate":"[REDACTED]","cvv":"***"}'::jsonb,
    NOW(),
    NOW()
) ON CONFLICT (card_number) DO UPDATE SET
    card_holder_name = 'Bryan Maiden',
    card_status = 'Active',
    issuer = 'TymeBank',
    card_type = 'TymeBank Debit',
    available_balance = 5000000.00,
    metadata = '{"provider":"TymeBank","bankAccount":"53000838161","threeDSecurePhone":"+27738555959","cardNumberHash":"WYgDgGfzAQFh9SI57Xx1zBzna1tY8vKBZhx6kErcV/c=","pairedAt":"2025-10-29T01:56:00Z","pairedBy":"database-direct","expiryDate":"[REDACTED]","cvv":"***"}'::jsonb,
    updated_at = NOW();

-- Insert card-vault pairing with correct column names
INSERT INTO "CardVaultPairings" (
    pairing_id,
    card_id,
    vault_id,
    vault_account_number,
    pairing_status,
    is_primary_funding_source,
    auto_topup_enabled,
    auto_topup_threshold,
    auto_topup_amount,
    funding_priority,
    created_at,
    updated_at
) VALUES (
    gen_random_uuid(),
    'cc521f3a-77a3-434c-80c7-13174fa91b2d'::uuid,
    '550e8400-e29b-41d4-a716-446655440000',
    '53000838161',
    'Active',
    true,
    true,
    100000.00,
    500000.00,
    1,
    NOW(),
    NOW()
) ON CONFLICT (pairing_id) DO NOTHING;

-- Verify insertion
SELECT 
    card_id, card_number, card_holder_name, issuer, card_type, 
    available_balance, currency, card_status
FROM "CardRecords" 
WHERE card_number = '484795XXXXXX5078';

SELECT 
    pairing_id, card_id, vault_id, vault_account_number, 
    pairing_status, is_primary_funding_source
FROM "CardVaultPairings" 
WHERE card_id = 'cc521f3a-77a3-434c-80c7-13174fa91b2d'::uuid;
