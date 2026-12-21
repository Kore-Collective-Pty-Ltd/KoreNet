

--

SELECT 
    "Id",
    "VaultId",
    "AccountNumber",
    "BankName",
    "EscrowEnabled",
    "LedgerSyncEnabled",
    "STPEnabled",
    "CreatedAt",
    "KoreId",
    "VaultKoreId"
FROM "BankAccountPairings"
WHERE "VaultId" = '1560706447' AND "AccountNumber" = '1053597150';

SELECT '========================================' as separator;
SELECT '=== AUTO-FUNDING STATUS ===' as status;
SELECT '========================================' as separator;
SELECT 'BankAccountPairing: EXISTS' as config;
SELECT 'Auto-Funding Schema: NOT IMPLEMENTED (requires migration)' as config;
SELECT 'Auto-Funding Webhook: NOT IMPLEMENTED (future work)' as config;
SELECT 'Manual Transfer Required: YES (initial funding)' as config;
SELECT '========================================' as separator;

-- 
--    ALTER TABLE "BankAccountPairings" 
--
--    UPDATE "BankAccountPairings"
--    SET 
--        "IsActive" = true,
--        "LastModified" = NOW()
--    WHERE "VaultId" = '1560706447' AND "AccountNumber" = '1053597150';
--
--
--
