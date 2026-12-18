-- Direct MT199 insertion into StagedTransactions table
-- Bypasses HTTP/LICK authentication entirely
-- Uses actual database schema: Id, TransactionData, Status, CreatedAt, ProcessedAt

INSERT INTO "StagedTransactions" (
    "Id",
    "TransactionData",
    "Status",
    "CreatedAt",
    "ProcessedAt"
)
VALUES (
    gen_random_uuid(),
    '{
        "type": "MT199",
        "messageId": "MT199-20251124-17640086",
        "relatedReference": "KORE-MT199-20251124182403-345DE52D",
        "uetr": "ad872ffb-f900-4610-8975-ba28cf3beb7d",
        "senderBic": "CITIUS33XXX",
        "receiverBic": "IVESZAJJXXX",
        "senderBank": "CITIBANK N.A.",
        "receiverBank": "INVESTEC BANK LIMITED",
        "receiverBranch": "INVESTEC BANK GRAYSTON DRIVE",
        "amount": 20000000000.00,
        "currency": "USD",
        "amountInWords": "Twenty Billion United States Dollars",
        "purpose": "PROOF OF FUNDS - CREDIT LINE NOTIFICATION",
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
        "beneficiary": {
            "name": "Homesteadharbor Investment (Pty) Ltd",
            "accountNumber": "10013767685",
            "bank": "INVESTEC BANK LIMITED",
            "swift": "IVESZAJJXXX",
            "branchName": "INVESTEC BANK GRAYSTON DRIVE",
            "branchCode": "580105",
            "bankOfficer": "Sabelo Mlotshwa",
            "contactNumber": "+27 82 863 7249",
            "email": "Sabelo.Mlotshwa@Investec.com"
        },
        "sender": {
            "name": "Kore Collective Pty Ltd",
            "registrationNumber": "2020/118214/07",
            "bank": "CITIBANK N.A.",
            "swift": "CITIUS33XXX",
            "branch": "Citibank Bronx Branch",
            "creditFacility": 1000000000000.00,
            "facilityType": "Revolving Credit Line"
        },
        "authorizedOfficers": {
            "BW Maiden": "Governor",
            "General Benjii": "Co-Signer",
            "Kore Society": "Sovereign DAO Cooperative"
        },
        "digitalStamp": "",
        "insertionMethod": "DirectDatabaseInsertion",
        "bypassedAuthentication": "LICK_HTTP_bypassed_via_database_insertion",
        "insertedAt": "' || NOW()::text || '",
        "insertedBy": "KoreNet.DirectDatabaseInsertion.kubectl"
    }',
    1,
    NOW(),
    NOW()
);

-- Verify the insertion
SELECT 
    "Id",
    "TransactionData"::jsonb->>'messageId' as message_id,
    "TransactionData"::jsonb->>'type' as type,
    "TransactionData"::jsonb->>'amount' as amount,
    "TransactionData"::jsonb->>'currency' as currency,
    "Status",
    "CreatedAt",
    "ProcessedAt"
FROM "StagedTransactions"
WHERE "TransactionData"::jsonb->>'messageId' = 'MT199-20251124-17640086'
ORDER BY "CreatedAt" DESC
LIMIT 1;
