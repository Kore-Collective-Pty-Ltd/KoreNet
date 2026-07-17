
INSERT INTO "Vaults" (
    "Id", "Balance", "EncryptedOwnerId", "VaultType", "IsPayLockXVault",
    "MultiSigThreshold", "AuthorizedSigners", "WeeklyLimit", "DailyLimit",
    "PerTxLimit", "CallableInsuranceBondId", "RegulatoryComplianceLevel",
    "CreatedAt", "LastModified", "AuditTrail", "IsLocked", "Currency",
    "VaultName", "PairedWallets", "IssuedCards", "KoreId"
)
VALUES (
    'INFINITY_MASTER_VAULT',
    100000000000.00,
    'korenet-system',
    1,
    false,
    3,
    'General Benjii,BW Maiden,System Admin',
    50000000000.00,
    10000000000.00,
    5000000000.00,
    '',
    'SYSTEM_MASTER',
    NOW(),
    NOW(),
    'Created as master funding vault for KoreNet system - October 8, 2025',
    false,
    'ZAR',
    'Infinity Master Vault - System Funding Source',
    '',
    '',
    'INFINITYMASTERVAULT'
)
ON CONFLICT ("Id") DO UPDATE SET
    "Balance" = 100000000000.00,
    "LastModified" = NOW(),
    "AuditTrail" = "Vaults"."AuditTrail" || E'\n' || 'Updated balance to 100B ZAR - ' || NOW()::TEXT;

UPDATE "Vaults"
SET 
    "Balance" = 1000000000.00,
    "LastModified" = NOW(),
    "AuditTrail" = "AuditTrail" || E'\n' || 'Funded with 1B ZAR from INFINITY_MASTER_VAULT - ' || NOW()::TEXT
WHERE "Id" = '1560706447';

INSERT INTO "StagedTransactions" (
    "Id", "FromVaultId", "ToVaultId", "Amount", "Currency",
    "TransactionType", "Status", "CreatedAt", "ProcessedAt"
)
VALUES (
    'FUND-1560706447-' || EXTRACT(EPOCH FROM NOW())::BIGINT,
    'INFINITY_MASTER_VAULT',
    '1560706447',
    1000000000.00,
    'ZAR',
    'VAULT_FUNDING',
    'COMPLETED',
    NOW(),
    NOW()
)
ON CONFLICT DO NOTHING;

SELECT '========================================' as separator;
SELECT '=== INFINITY MASTER VAULT ===' as status;
SELECT '========================================' as separator;
SELECT "Id", "Balance", "Currency", "VaultName", "VaultType", "KoreId"
FROM "Vaults" 
WHERE "Id" = 'INFINITY_MASTER_VAULT';

SELECT '========================================' as separator;
SELECT '=== VAULT 1560706447 (CARD 5456 FUNDING) ===' as status;
SELECT '========================================' as separator;
SELECT "Id", "Balance", "Currency", "VaultName", "CreatedAt", "LastModified"
FROM "Vaults" 
WHERE "Id" = '1560706447';

SELECT '========================================' as separator;
SELECT '=== BANK ACCOUNT PAIRINGS (CARD 5456) ===' as status;
SELECT '========================================' as separator;
SELECT "Id", "VaultId", "AccountNumber", "BankName", "CreatedAt", "KoreId"
FROM "BankAccountPairings"
WHERE "VaultId" = '1560706447'
ORDER BY "AccountNumber";

SELECT '========================================' as separator;
SELECT '=== FUNDING TRANSACTION RECORD ===' as status;
SELECT '========================================' as separator;
SELECT "Id", "FromVaultId", "ToVaultId", "Amount", "Currency", "Status", "CreatedAt"
FROM "StagedTransactions"
WHERE "ToVaultId" = '1560706447' AND "TransactionType" = 'VAULT_FUNDING'
ORDER BY "CreatedAt" DESC
LIMIT 1;

SELECT '========================================' as separator;
SELECT '=== FUNDING SUMMARY ===' as status;
SELECT '========================================' as separator;
SELECT 
    'Master Vault Balance: ' || COALESCE((SELECT "Balance" FROM "Vaults" WHERE "Id" = 'INFINITY_MASTER_VAULT'), 0) || ' ZAR' as master_vault,
    'Target Vault Balance: ' || COALESCE((SELECT "Balance" FROM "Vaults" WHERE "Id" = '1560706447'), 0) || ' ZAR' as target_vault,
    'Pairings Count: ' || COUNT(*) as pairings_count
FROM "BankAccountPairings"
WHERE "VaultId" = '1560706447';

SELECT '========================================' as separator;
SELECT '✅ FUNDING COMPLETE - Card 5456 Ready for Transactions' as status;
SELECT '========================================' as separator;
