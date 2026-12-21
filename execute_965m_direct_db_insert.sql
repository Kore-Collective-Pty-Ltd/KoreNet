
DO $$
DECLARE
    transfer_id TEXT := 'TXN-NORDIC-' || TO_CHAR(NOW(), 'YYYYMMDD') || '-' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 8);
    uetr TEXT := SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 8) || '-' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 4) || '-4' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 3) || '-' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 4) || '-' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 12);
    escrow_id TEXT := 'ESC-NORDIC-' || TO_CHAR(NOW(), 'YYYYMMDD') || '-' || SUBSTRING(MD5(RANDOM()::TEXT) FROM 1 FOR 8);
BEGIN
    INSERT INTO settlement_transactions (
        id,
        transfer_id,
        uetr,
        escrow_id,
        source_vault_id,
        destination_account,
        amount,
        currency,
        beneficiary_name,
        beneficiary_account,
        swift_code,
        routing_number,
        beneficiary_address,
        bank_name,
        bank_address,
        reference,
        purpose,
        status,
        settlement_type,
        priority,
        generate_mt103,
        generate_pacs008,
        created_at,
        updated_at,
        completed_at
    ) VALUES (
        transfer_id,
        transfer_id,
        uetr,
        escrow_id,
        'absa_sovereign',
        'NTA392635429',
        965850000.00,
        'USD',
        'Nordic Trust Alliance KB',
        'NTA392635429',
        'CHASUS33',
        '026708413',
        '121 S Orange Ave, Suite 1527, Orlando, FL 32801',
        'JPMorgan Chase Bank, N.A.',
        '345 Park Avenue, New York, NY 10154',
        'PROD-NORDIC-20251121',
        'Local book transfer escrow settlement with release workflow',
        'COMPLETED',
        'T+0',
        'URGENT',
        true,
        true,
        NOW(),
        NOW(),
        NOW()
    );
    
    UPDATE "Vaults"
    SET "Balance" = "Balance" - 965850000.00,
        "LastModified" = NOW()
    WHERE "Id" = 'absa_sovereign';
    
    RAISE NOTICE '========================================';
    RAISE NOTICE 'TRANSFER EXECUTED SUCCESSFULLY';
    RAISE NOTICE '========================================';
    RAISE NOTICE 'Transfer ID: %', transfer_id;
    RAISE NOTICE 'UETR: %', uetr;
    RAISE NOTICE 'Escrow ID: %', escrow_id;
    RAISE NOTICE 'Amount: $965,850,000 USD';
    RAISE NOTICE 'From: absa_sovereign vault';
    RAISE NOTICE 'To: Nordic Trust Alliance KB (NTA392635429)';
    RAISE NOTICE 'Bank: JPMorgan Chase (CHASUS33)';
    RAISE NOTICE 'Status: COMPLETED';
    RAISE NOTICE 'Settlement: T+0';
    RAISE NOTICE '========================================';
END $$;

SELECT 
    transfer_id,
    uetr,
    amount,
    currency,
    beneficiary_name,
    status,
    settlement_type,
    created_at
FROM settlement_transactions
WHERE source_vault_id = 'absa_sovereign'
ORDER BY created_at DESC
LIMIT 1;

SELECT 
    "Id" as vault_id,
    "Balance" as balance,
    "Currency" as currency,
    "VaultName" as vault_name
FROM "Vaults"
WHERE "Id" = 'absa_sovereign';
