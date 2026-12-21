-- Insert Tyme card into production database using correct PascalCase table names
-- Card: 484795XXXXXX5078, Vault: 550e8400-e29b-41d4-a716-446655440000

-- Insert card record
INSERT INTO "CardRecords" (
    "Id", "CardNumberHash", "CardLast4", "CardNetwork", "VaultId",
    "IsPrimaryFunding", "Balance", "Currency", "AvailableBalance", "PendingBalance",
    "IsActive", "IsLocked", "AutoTopupEnabled", "AutoTopupThreshold", "AutoTopupAmount",
    "ThreeDSecureEnabled", "ContactlessEnabled", "OnlineTransactionsEnabled",
    "InternationalTransactionsEnabled", "AtmWithdrawalsEnabled",
    "LedgerSyncEnabled", "BalanceSyncEnabled", "CreatedAt", "LastModified",
    "AuditTrail"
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
    NOW(),
    '{"provider":"TymeBank","cardholderName":"Bryan Maiden","expiryDate":"[REDACTED]","bankAccount":"53000838161","threeDSecurePhone":"+27738555959","pairedAt":"2025-10-29T01:56:00Z","pairedBy":"database-direct"}'
) ON CONFLICT ("Id") DO UPDATE SET
    "CardLast4" = '5078',
    "CardNetwork" = 'TymeBank',
    "VaultId" = '550e8400-e29b-41d4-a716-446655440000',
    "IsPrimaryFunding" = true,
    "Balance" = 5000000.00,
    "AvailableBalance" = 5000000.00,
    "IsActive" = true,
    "LastModified" = NOW(),
    "AuditTrail" = '{"provider":"TymeBank","cardholderName":"Bryan Maiden","expiryDate":"[REDACTED]","bankAccount":"53000838161","threeDSecurePhone":"+27738555959","pairedAt":"2025-10-29T01:56:00Z","pairedBy":"database-direct"}';

-- Insert card-vault pairing
INSERT INTO "CardVaultPairings" (
    "Id", "CardId", "VaultId", "IsPrimaryFunding", "PairingStatus", "PairedAt",
    "AuditTrail"
) VALUES (
    gen_random_uuid()::text,
    'cc521f3a-77a3-434c-80c7-13174fa91b2d',
    '550e8400-e29b-41d4-a716-446655440000',
    true,
    'ACTIVE',
    NOW(),
    '{"pairedBy":"database-direct","provider":"TymeBank"}'
) ON CONFLICT ("Id") DO NOTHING;

-- Verify insertion
SELECT 
    "Id", "CardLast4", "CardNetwork", "VaultId", "Balance", "Currency", "IsActive"
FROM "CardRecords" 
WHERE "Id" = 'cc521f3a-77a3-434c-80c7-13174fa91b2d';

SELECT 
    "Id", "CardId", "VaultId", "PairingStatus", "IsPrimaryFunding"
FROM "CardVaultPairings" 
WHERE "CardId" = 'cc521f3a-77a3-434c-80c7-13174fa91b2d';
