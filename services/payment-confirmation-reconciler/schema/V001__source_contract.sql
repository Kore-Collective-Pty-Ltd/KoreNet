SET NOCOUNT ON;

IF (SELECT compatibility_level FROM sys.databases WHERE name = DB_NAME()) < 130
    THROW 51000, 'PCR requires database compatibility level 130 or higher', 1;

IF OBJECT_ID(N'dbo.settlement_transactions', N'U') IS NULL
   OR OBJECT_ID(N'payments_sa.transactions', N'U') IS NULL
    THROW 51001, 'PCR authoritative source tables must be migrated upstream', 1;

IF EXISTS (
    SELECT 1
    FROM (VALUES
        (N'dbo.settlement_transactions', N'uetr'),
        (N'dbo.settlement_transactions', N'payment_id'),
        (N'dbo.settlement_transactions', N'amount'),
        (N'dbo.settlement_transactions', N'currency'),
        (N'dbo.settlement_transactions', N'bank_swift'),
        (N'dbo.settlement_transactions', N'created_at'),
        (N'dbo.settlement_transactions', N'settled_at'),
        (N'dbo.settlement_transactions', N'settlement_reference'),
        (N'dbo.settlement_transactions', N'settlement_status'),
        (N'dbo.settlement_transactions', N'status'),
        (N'payments_sa.transactions', N'uetr'),
        (N'payments_sa.transactions', N'kore_id'),
        (N'payments_sa.transactions', N'amount'),
        (N'payments_sa.transactions', N'currency'),
        (N'payments_sa.transactions', N'creditor_swift_bic'),
        (N'payments_sa.transactions', N'created_at'),
        (N'payments_sa.transactions', N'settlement_reference')
    ) AS required_columns(table_name, column_name)
    WHERE COL_LENGTH(table_name, column_name) IS NULL
)
    THROW 51002, 'PCR authoritative source columns are missing or inaccessible', 1;

IF EXISTS (
    SELECT 1 FROM sys.columns
    WHERE object_id IN (OBJECT_ID(N'dbo.settlement_transactions'), OBJECT_ID(N'payments_sa.transactions'))
      AND name = N'amount'
            AND system_type_id NOT IN (48, 52, 56, 127, 106, 108, 167, 175, 231, 239)
)
        THROW 51003, 'PCR amounts require original exact integer, decimal or text representation', 1;