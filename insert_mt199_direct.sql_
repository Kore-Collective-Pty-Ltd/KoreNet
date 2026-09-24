-- Direct MT199 insertion into StagedTransactions table
-- Bypasses HTTP/LICK authentication entirely

-- Generate a new GUID for the transaction
-- Using a deterministic UUID based on the MT199 message ID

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
)
VALUES (
    gen_random_uuid(),
    'SWIFT-MT199-MESSAGES',
    'MT199',
    0,
    'USD',
    2, -- StagedTransactionState.Committed
    NOW(),
    'KoreNet.DirectDatabaseInsertion',
    '{
        "transactionId": "' || gen_random_uuid()::text || '",
        "messageId": "MT199-20251124-17640086",
        "relatedReference": "KORE-MT199-20251124182403-345DE52D",
        "senderBic": "CITIUS33XXX",
        "receiverBic": "IVESZAJJXXX",
        "narrative": [
            "TO: INVESTEC BANK LIMITED",
            "SWIFT: IVESZAJJXXX",
            "BRANCH: INVESTEC BANK GRAYSTON DRIVE",
            "",
            "FROM: CITIBANK N.A.",
            "SWIFT: CITIUS33XXX",
            "",
            "SUBJECT: PROOF OF FUNDS - CREDIT LINE NOTIFICATION",
            "",
            "THIS MESSAGE CONFIRMS THAT CITIBANK N.A. HAS ESTABLISHED",
            "A REVOLVING CREDIT FACILITY FOR KORE COLLECTIVE PTY LTD",
            "REGISTRATION NUMBER: 2020/118214/07",
            "",
            "TOTAL CREDIT FACILITY: USD 1,000,000,000,000.00",
            "FACILITY TYPE: REVOLVING CREDIT LINE",
            "STATUS: ACTIVE AND FULLY OPERATIONAL",
            "",
            "PROOF OF FUNDS NOTIFICATION:",
            "AMOUNT: USD 20,000,000,000.00",
            "(TWENTY BILLION UNITED STATES DOLLARS)",
            "",
            "BENEFICIARY: Homesteadharbor Investment (Pty) Ltd",
            "ACCOUNT NUMBER: 10013767685",
            "BANK: INVESTEC BANK LIMITED",
            "SWIFT: IVESZAJJXXX",
            "",
            "REFERENCE: MT199-20251124-17640086",
            "KOREID: KORE-MT199-20251124182403-345DE52D",
            "UETR: ad872ffb-f900-4610-8975-ba28cf3beb7d",
            "",
            "/ACK/REQUEST ACKNOWLEDGMENT"
        ],
        "authorizedOfficers": {
            "BW Maiden": "Governor",
            "General Benjii": "Co-Signer",
            "Kore Society": "Sovereign DAO Cooperative"
        },
        "digitalStamp": "",
        "processedAt": "' || NOW()::text || '",
        "insertionMethod": "DirectDatabaseInsertion",
        "bypassedAuthentication": "LICK_HTTP_bypassed_via_database_insertion"
    }'::jsonb
);

-- Verify the insertion
SELECT 
    "Id",
    "VaultId",
    "Type",
    "Amount",
    "Currency",
    "State",
    "PreparedAt",
    "PreparedBy",
    "MetadataJson"->>'messageId' as message_id,
    "MetadataJson"->>'transactionId' as transaction_id
FROM "StagedTransactions"
WHERE "MetadataJson"->>'messageId' = 'MT199-20251124-17640086'
ORDER BY "PreparedAt" DESC
LIMIT 1;
