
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
    "AuditTrail" = COALESCE("AuditTrail", '') || E'\n' || NOW()::TEXT || ' - Internal Transfer: -3000.00 ZAR to Capitec account 1053597150 (Card 5456 funding)'
WHERE "Id" = '1560706447';

INSERT INTO "StagedTransactions" (
    "Id",
    "TransactionData",
    "Status",
    "CreatedAt",
    "ProcessedAt"
)
VALUES (
    gen_random_uuid(),
    jsonb_build_object(
        'transferType', 'VAULT_TO_CAPITEC_ACCOUNT',
        'fromVaultId', '1560706447',
        'toAccountNumber', '1053597150',
        'toBankName', 'Capitec Business',
        'amount', 3000.00,
        'currency', 'ZAR',
        'reference', 'Internal Transfer - Card 5456 Funding - 3000 ZAR',
        'purpose', 'Enable card 5456 transaction authorization',
        'initiatedBy', 'bryan@korenet.cloud',
        'autoApproved', true,
        'signers', ARRAY['General Benjii', 'BW Maiden'],
        'timestamp', NOW()::TEXT,
        'note', 'Database record only - requires manual Capitec transfer or OAuth2 credentials for actual money movement'
    )::text,
    1,
    NOW(),
    NOW()
);

SELECT '========================================' as separator;
SELECT '✅ DATABASE TRANSFER RECORD CREATED' as status;
SELECT '========================================' as separator;

SELECT 
    'Vault 1560706447 New Balance' as info,
    "Balance" as amount,
    "Currency" as currency,
    "LastModified" as last_modified
FROM "Vaults"
WHERE "Id" = '1560706447';

SELECT '========================================' as separator;
SELECT 'Latest Staged Transaction' as info;
SELECT '========================================' as separator;

SELECT 
    "Id" as transaction_id,
    "TransactionData" as transfer_details,
    "Status" as status,
    "CreatedAt" as created_at,
    "ProcessedAt" as processed_at
FROM "StagedTransactions"
ORDER BY "CreatedAt" DESC
LIMIT 1;

SELECT '========================================' as separator;
SELECT '⚠️  IMPORTANT: DATABASE RECORD ONLY' as warning;
SELECT '========================================' as separator;
SELECT 'This created a database record and reduced vault balance by 3000 ZAR.' as note;
SELECT 'Actual money transfer to Capitec account 1053597150 requires:' as note;
SELECT '  1. Capitec OAuth2 credentials (not found in Azure Key Vault)' as note;
SELECT '  OR 2. Manual transfer via Capitec online banking' as note;
SELECT '========================================' as separator;

COMMIT;
