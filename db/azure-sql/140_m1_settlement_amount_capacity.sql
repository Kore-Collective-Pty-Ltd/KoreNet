-- 140_m1_settlement_amount_capacity.sql
-- Widen settlement amount capacity for M1-scale values (>= 99e15) and add an
-- exact-amount companion column for ledger entries whose cent value overflows
-- the legacy bigint amount_cents column.
--
-- Applied to KoreNetProd on korenet-sql-san-prod (2026-11-07) as bryan@
-- (Azure AD admin). Verified: amount decimal(38,2), amount_cents bigint NULL,
-- amount_decimal decimal(38,10) NULL.

IF EXISTS (
    SELECT 1 FROM sys.columns c
    JOIN sys.types t ON c.user_type_id = t.user_type_id
    WHERE c.object_id = OBJECT_ID('fabric.settlement_transactions')
      AND c.name = 'amount' AND t.name = 'decimal' AND c.precision < 38
)
BEGIN
    ALTER TABLE fabric.settlement_transactions
        ALTER COLUMN amount decimal(38,2) NOT NULL;
END
GO

IF EXISTS (
    SELECT 1 FROM sys.columns c
    WHERE c.object_id = OBJECT_ID('ledger.ledger_entries')
      AND c.name = 'amount_cents' AND c.is_nullable = 0
)
BEGIN
    ALTER TABLE ledger.ledger_entries
        ALTER COLUMN amount_cents bigint NULL;
END
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.columns
    WHERE object_id = OBJECT_ID('ledger.ledger_entries')
      AND name = 'amount_decimal'
)
BEGIN
    ALTER TABLE ledger.ledger_entries
        ADD amount_decimal decimal(38,10) NULL;
END
GO
