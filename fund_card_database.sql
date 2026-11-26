
-- W23-NONPY truthNote: this script unconditionally credits "Cards"."Balance" /
-- "AvailableBalance" by 5,000,000 ZAR and inserts a card transaction. That is
-- a money-state mutation requiring explicit owner authorisation before any
-- re-run. The inserted transaction's SettlementStatus is PENDING (was
-- 'SETTLED') because no settlement evidence is produced by this script.

UPDATE "Cards"
SET 
    "PrimaryFundingSourceId" = '550e8400-e29b-41d4-a716-446655440000',
    "SpendingLimit" = NULL,
    "DailyLimit" = NULL,
    "MonthlyLimit" = NULL,
    "AutoTopupEnabled" = true,
    "AutoTopupThreshold" = 100000.00,
    "AutoTopupAmount" = 500000.00,
    "LastModified" = NOW()
WHERE "Id" = '44e679c7-30d4-4352-a8d0-cf8a0754f43b';

UPDATE "Cards"
SET 
    "Balance" = COALESCE("Balance", 0) + 5000000.00,
    "AvailableBalance" = COALESCE("AvailableBalance", 0) + 5000000.00,
    "Currency" = 'ZAR',
    "LastModified" = NOW()
WHERE "Id" = '44e679c7-30d4-4352-a8d0-cf8a0754f43b';

INSERT INTO "CardTransactions" (
    "Id",
    "CardId",
    "VaultId",
    "TransactionType",
    "Amount",
    "Currency",
    "Status",
    "SettlementType",
    "SettlementStatus",
    "CreatedAt",
    "CompletedAt"
) VALUES (
    gen_random_uuid(),
    '44e679c7-30d4-4352-a8d0-cf8a0754f43b',
    '550e8400-e29b-41d4-a716-446655440000',
    'LOAD',
    5000000.00,
    'ZAR',
    'COMPLETED',
    'T0_IMMEDIATE',
    'PENDING',
    NOW(),
    NOW()
);

SELECT 
    "Id",
    "VaultId",
    "PrimaryFundingSourceId",
    "Balance",
    "AvailableBalance",
    "Currency",
    "SpendingLimit",
    "DailyLimit",
    "MonthlyLimit",
    "AutoTopupEnabled",
    "AutoTopupThreshold",
    "AutoTopupAmount",
    "IsActive",
    "LastModified"
FROM "Cards"
WHERE "Id" = '44e679c7-30d4-4352-a8d0-cf8a0754f43b';
