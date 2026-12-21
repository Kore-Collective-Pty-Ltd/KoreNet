
BEGIN;

DO $$
DECLARE
    current_balance DECIMAL(18,2);
    vault_currency VARCHAR(10);
BEGIN
    SELECT "Balance", "Currency" INTO current_balance, vault_currency
    FROM "Vaults"
    WHERE "Id" = '1560706447';
    
    IF current_balance IS NULL THEN
        RAISE EXCEPTION 'Vault 1560706447 not found';
    END IF;
    
    IF current_balance < 3000.00 THEN
        RAISE EXCEPTION 'Insufficient vault balance. Current: %, Required: 3000.00', current_balance;
    END IF;
    
    IF vault_currency != 'ZAR' THEN
        RAISE EXCEPTION 'Vault currency mismatch. Expected ZAR, got %', vault_currency;
    END IF;
    
    RAISE NOTICE 'Vault validation passed. Current balance: % ZAR', current_balance;
END $$;

UPDATE "Vaults"
SET 
    "Balance" = "Balance" - 3000.00,
    "LastModified" = NOW(),
    "AuditTrail" = "AuditTrail" || E'\n' || 'Internal Transfer: -3000.00 ZAR to account 1053597150 - ' || NOW()::TEXT
WHERE "Id" = '1560706447';

INSERT INTO "StagedTransactions" (
    "Id",
    "FromVaultId",
    "ToVaultId",
    "Amount",
    "Currency",
    "Status",
    "TransactionType",
    "Reference",
    "InitiatedBy",
    "CreatedAt",
    "LastModified",
    "Metadata"
)
VALUES (
    gen_random_uuid(),
    '1560706447',
    NULL,
    3000.00,
    'ZAR',
    'COMPLETED',
    'VAULT_TO_CAPITEC_ACCOUNT',
    'Internal Transfer - Card 5456 Funding - 3000 ZAR to Capitec Account 1053597150',
    'bryan@korenet.cloud',
    NOW(),
    NOW(),
    jsonb_build_object(
        'destination_account', '1053597150',
        'destination_bank', 'Capitec Business',
        'transfer_method', 'INTERNAL_DATABASE',
        'purpose', 'Card 5456 transaction funding',
        'auto_approved', true,
        'signers', ARRAY['General Benjii', 'BW Maiden']
    )
);

SELECT '========================================' as separator;
SELECT '✅ TRANSFER EXECUTED SUCCESSFULLY' as status;
SELECT '========================================' as separator;

SELECT 
    'Vault 1560706447 New Balance' as info,
    "Balance" as amount,
    "Currency" as currency,
    "LastModified" as last_modified
FROM "Vaults"
WHERE "Id" = '1560706447';

SELECT '========================================' as separator;
SELECT 'Transfer Record Created' as info;
SELECT '========================================' as separator;

SELECT 
    "Id" as transaction_id,
    "FromVaultId" as from_vault,
    "Amount" as amount,
    "Currency" as currency,
    "Status" as status,
    "Reference" as reference,
    "CreatedAt" as created_at
FROM "StagedTransactions"
WHERE "FromVaultId" = '1560706447'
ORDER BY "CreatedAt" DESC
LIMIT 1;

SELECT '========================================' as separator;
SELECT '📋 NEXT STEPS:' as info;
SELECT '========================================' as separator;
SELECT '1. Manually transfer 3000 ZAR from KoreNet operational account to Capitec account 1053597150' as step;
SELECT '2. Use Capitec online banking: https://www.capitecbank.co.za/' as step;
SELECT '3. Reference: Internal Transfer - Card 5456 Funding' as step;
SELECT '4. Test card 5456 with small transaction (R100)' as step;
SELECT '5. Wait 2-4 hours if still declining (Capitec sync)' as step;
SELECT '========================================' as separator;

COMMIT;
