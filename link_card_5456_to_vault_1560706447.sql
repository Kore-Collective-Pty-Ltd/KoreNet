
UPDATE "Vaults"
SET 
    "IssuedCards" = ARRAY['Visa Card (****5456) - KORE COLLECTIVE (PTY)LTD'],
    "LastModified" = NOW(),
    "AuditTrail" = "AuditTrail" || E'\n' || 'Linked card 5456 (4016000013075456) to vault - ' || NOW()::TEXT
WHERE "Id" = '1560706447';

SELECT '========================================' as separator;
SELECT '=== VAULT 1560706447 - CARD LINKAGE ===' as status;
SELECT '========================================' as separator;

SELECT 
    "Id",
    "Balance",
    "Currency",
    "VaultName",
    "IssuedCards",
    "PairedWallets",
    "LastModified"
FROM "Vaults"
WHERE "Id" = '1560706447';

SELECT '========================================' as separator;
SELECT '=== BANK ACCOUNT PAIRINGS ===' as status;
SELECT '========================================' as separator;

SELECT 
    "Id",
    "VaultId",
    "AccountNumber",
    "BankName",
    "KoreId"
FROM "BankAccountPairings"
WHERE "VaultId" = '1560706447'
ORDER BY "AccountNumber";

SELECT '========================================' as separator;
SELECT '✅ CARD 5456 LINKED TO VAULT 1560706447' as status;
SELECT '   Card can now authorize transactions from vault balance' as info;
SELECT '========================================' as separator;
