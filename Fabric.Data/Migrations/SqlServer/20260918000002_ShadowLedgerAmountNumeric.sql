-- Ledger amounts must not be binary floating point. (Azure SQL / T-SQL port of
-- the reviewed migration 20260918000002_ShadowLedgerAmountNumeric.)
--
-- fabric.ShadowLedgerEntries.Amount and .BalanceAfter were double precision on
-- the PostgreSQL source. The live writer reached them through an explicit float
-- cast and the live reader summed them as float before casting back to decimal.
-- Both ends therefore rounded money through a type that cannot represent it
-- exactly.
--
-- numeric(28,8) matches the sibling column dbo.LedgerEntries.Amount, so the two
-- ledger tables now agree rather than each picking a precision.
--
-- Conversion is verified lossless against the current contents: every row
-- round-trips through the target type itself,
-- CONVERT(float, CONVERT(numeric(28,8), Amount)) = Amount, for both columns.
-- The check below re-runs that proof inside the same transaction, so the
-- guarantee holds against the data present when this is applied rather than
-- when it was written.
--
-- Structural only: no rows inserted, deleted or revalued, and no balance asserted.
--
-- Batch layout note: the module DDL runner splits migration files into
-- statements on lines ending with ';' and executes each chunk as its own
-- batch. A variable declared in one chunk is therefore out of scope in the
-- next. This migration is deliberately written as ONE self-contained batch:
-- no interior line ends with a semicolon, so the splitter keeps the whole
-- guard-plus-conversion together and the refusal proof cannot be separated
-- from the conversion it protects. THROW aborts the batch, so a failed proof
-- prevents the ALTERs, the extended properties and the history insert.

BEGIN TRANSACTION

DECLARE @imprecise bigint

SELECT @imprecise = COUNT_BIG(*)
FROM fabric.ShadowLedgerEntries
WHERE (Amount IS NOT NULL
       AND CONVERT(float, CONVERT(numeric(28,8), Amount)) <> Amount)
   OR (BalanceAfter IS NOT NULL
       AND CONVERT(float, CONVERT(numeric(28,8), BalanceAfter)) <> BalanceAfter)

IF @imprecise > 0
BEGIN
    THROW 55000, 'Refusing to convert: ledger row(s) hold a value numeric(28,8) cannot represent exactly', 1
END

IF TYPE_NAME((SELECT c.user_type_id FROM sys.columns c
              JOIN sys.tables t ON t.object_id = c.object_id
              JOIN sys.schemas s ON s.schema_id = t.schema_id
              WHERE s.name = N'fabric' AND t.name = N'ShadowLedgerEntries' AND c.name = N'Amount')) <> N'numeric'
    ALTER TABLE fabric.ShadowLedgerEntries ALTER COLUMN Amount numeric(28,8) NOT NULL

IF TYPE_NAME((SELECT c.user_type_id FROM sys.columns c
              JOIN sys.tables t ON t.object_id = c.object_id
              JOIN sys.schemas s ON s.schema_id = t.schema_id
              WHERE s.name = N'fabric' AND t.name = N'ShadowLedgerEntries' AND c.name = N'BalanceAfter')) <> N'numeric'
    ALTER TABLE fabric.ShadowLedgerEntries ALTER COLUMN BalanceAfter numeric(28,8) NOT NULL

IF NOT EXISTS (SELECT 1 FROM sys.extended_properties ep
    JOIN sys.columns c ON c.object_id = ep.major_id AND c.column_id = ep.minor_id
    JOIN sys.tables t ON t.object_id = c.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    WHERE ep.name = N'MS_Description' AND s.name = N'fabric'
      AND t.name = N'ShadowLedgerEntries' AND c.name = N'Amount')
    EXEC sys.sp_addextendedproperty @name = N'MS_Description',
        @value = N'Entry amount. numeric(28,8) to match dbo.LedgerEntries.Amount. Never floating point.',
        @level0type = N'SCHEMA', @level0name = N'fabric',
        @level1type = N'TABLE', @level1name = N'ShadowLedgerEntries',
        @level2type = N'COLUMN', @level2name = N'Amount'

IF NOT EXISTS (SELECT 1 FROM sys.extended_properties ep
    JOIN sys.columns c ON c.object_id = ep.major_id AND c.column_id = ep.minor_id
    JOIN sys.tables t ON t.object_id = c.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    WHERE ep.name = N'MS_Description' AND s.name = N'fabric'
      AND t.name = N'ShadowLedgerEntries' AND c.name = N'BalanceAfter')
    EXEC sys.sp_addextendedproperty @name = N'MS_Description',
        @value = N'Running balance after this entry. numeric(28,8). Never floating point.',
        @level0type = N'SCHEMA', @level0name = N'fabric',
        @level1type = N'TABLE', @level1name = N'ShadowLedgerEntries',
        @level2type = N'COLUMN', @level2name = N'BalanceAfter'

IF NOT EXISTS (SELECT 1 FROM dbo.__EFMigrationsHistory
               WHERE MigrationId = '20260918000002_ShadowLedgerAmountNumeric')
    INSERT INTO dbo.__EFMigrationsHistory (MigrationId, ProductVersion)
    VALUES ('20260918000002_ShadowLedgerAmountNumeric', '10.0.0')

COMMIT TRANSACTION;
