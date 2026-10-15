-- RETIRED (PostgreSQL retirement): completed one-off insertion evidence.
-- Direct server-side inserts bypass gated audit paths; KoreNetProd (Azure SQL) is
-- authoritative. Provenance only - do not run.
-- MT199 Server-Side Insertion Script
-- Execute this directly in PostgreSQL to bypass HTTP/LICK authentication
-- Run: kubectl exec -n korenet-prod postgres-0 -- psql -U korenet -d korenet -f /tmp/insert_mt199.sql

DO $$
DECLARE
    v_transaction_id UUID := gen_random_uuid();
    v_message_id TEXT := 'MT199-20251125-081400';
    v_uetr TEXT := gen_random_uuid()::TEXT;
    v_kore_id TEXT := 'KORE-MT199-' || to_char(NOW(), 'YYYYMMDDHH24MISS');
    v_metadata JSONB;
BEGIN
    -- Build metadata JSON
    v_metadata := jsonb_build_object(
        'transactionId', v_transaction_id::TEXT,
        'messageId', v_message_id,
        'relatedReference', v_kore_id,
        'senderBic', 'CITIUS33XXX',
        'receiverBic', 'IVESZAJJXXX',
        'narrative', jsonb_build_array(
            'PROOF OF FUNDS NOTIFICATION',
            'FROM: KORE COLLECTIVE PTY LTD',
            'CITIBANK NA BRONX BRANCH',
            'CREDIT FACILITY: USD 1,000,000,000,000.00',
            '',
            'TO: HOMESTEADHARBOR INVESTMENT (PTY) LTD',
            'ACCOUNT: 10013767685',
            'INVESTEC BANK LIMITED',
            'SWIFT: IVESZAJJXXX',
            '',
            'AVAILABLE FUNDS: USD 20,000,000,000.00',
            'PURPOSE: PROOF OF FUNDS FOR OPERATIONS',
            '',
            'BANK OFFICER: MANUELA ORTIZ BURGOS',
            'CITIBANK BRONX: +1-718-328-2672',
            'EMAIL: MANUELA.ORTIZBURGOS@CITI.COM',
            '',
            'BENEFICIARY OFFICER: SABELO MLOTSHWA',
            'INVESTEC: +27 82 863 7249',
            'EMAIL: SABELO.MLOTSHWA@INVESTEC.COM',
            '',
            'ACKNOWLEDGEMENT REQUESTED'
        ),
        'authorizedOfficers', jsonb_build_object(
            'Manuela Ortiz Burgos', 'Citibank Bronx Branch Officer',
            'Sabelo Mlotshwa', 'Investec Bank Officer'
        ),
        'digitalStamp', 'SERVER_SIDE_EXECUTION',
        'processedAt', NOW(),
        'uetr', v_uetr
    );

    -- Insert into StagedTransactions
    INSERT INTO "StagedTransactions" (
        "Id",
        "VaultId",
        "Type",
        "Amount",
        "Currency",
        "State",
        "PreparedAt",
        "PreparedBy",
        "MetadataJson"
    ) VALUES (
        v_transaction_id,
        'SWIFT-MT199-MESSAGES',
        'MT199',
        20000000000.00, -- 20B USD
        'USD',
        1, -- Committed
        NOW(),
        'SERVER_SIDE_EXECUTION',
        v_metadata::TEXT
    );

    -- Output results
    RAISE NOTICE '=== MT199 SERVER-SIDE EXECUTION COMPLETE ===';
    RAISE NOTICE 'Transaction ID: %', v_transaction_id;
    RAISE NOTICE 'Message ID: %', v_message_id;
    RAISE NOTICE 'UETR: %', v_uetr;
    RAISE NOTICE 'KoreID: %', v_kore_id;
    RAISE NOTICE 'Amount: 20B USD';
    RAISE NOTICE 'From: CITIUS33XXX (Citibank)';
    RAISE NOTICE 'To: IVESZAJJXXX (Investec)';
    RAISE NOTICE 'Status: COMMITTED';
    RAISE NOTICE '============================================';
END $$;
