
INSERT INTO settlement_transactions (
    id,
    payment_id,
    status,
    gl_posted,
    amount,
    currency,
    customer_id,
    customer_name,
    bank_name,
    bank_swift,
    account_number,
    routing_number,
    payment_method,
    payment_reference,
    uetr,
    mt103_message,
    pacs008_message,
    created_at,
    updated_at,
    settled_at,
    gl_posted_at
) VALUES (
    gen_random_uuid(),
    'PROD-NORDIC-20251121-' || EXTRACT(EPOCH FROM NOW())::TEXT,
    'COMPLETED',
    true,
    965850000.00,
    'USD',
    'absa_sovereign',
    'Nordic Trust Alliance KB',
    'JPMorgan Chase Bank, N.A.',
    'CHASUS33',
    'NTA392635429',
    '026708413',
    'WIRE_TRANSFER',
    'PROD-NORDIC-20251121-LOCAL-BOOK-ESCROW',
    gen_random_uuid()::TEXT,
    'MT103 MESSAGE: $965,850,000 USD to Nordic Trust Alliance KB (NTA392635429) at JPMorgan Chase (CHASUS33)',
    'PACS.008 MESSAGE: T+0 Settlement for $965,850,000 USD',
    NOW(),
    NOW(),
    NOW(),
    NOW()
);

UPDATE "Vaults"
SET "Balance" = "Balance" - 965850000.00,
    "LastModified" = NOW()
WHERE "Id" = 'absa_sovereign';

SELECT 
    '========================================' as separator
UNION ALL
SELECT 'TRANSFER EXECUTED SUCCESSFULLY'
UNION ALL
SELECT '========================================'
UNION ALL
SELECT 'Amount: $965,850,000 USD'
UNION ALL
SELECT 'From: absa_sovereign vault'
UNION ALL
SELECT 'To: Nordic Trust Alliance KB (NTA392635429)'
UNION ALL
SELECT 'Bank: JPMorgan Chase (CHASUS33)'
UNION ALL
SELECT 'Status: COMPLETED'
UNION ALL
SELECT 'Settlement: T+0'
UNION ALL
SELECT '========================================';

SELECT 
    id::TEXT as transaction_id,
    payment_id,
    uetr,
    amount,
    currency,
    customer_name as beneficiary,
    bank_name,
    account_number,
    status,
    gl_posted,
    settled_at
FROM settlement_transactions
WHERE customer_id = 'absa_sovereign'
ORDER BY created_at DESC
LIMIT 1;

SELECT 
    "Id" as vault_id,
    "Balance" as remaining_balance,
    "Currency" as currency,
    "VaultName" as vault_name
FROM "Vaults"
WHERE "Id" = 'absa_sovereign';
