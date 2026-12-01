-- 005_drift_repair.sql — residual type repairs after 004
-- The estate port flattened timestamptz -> datetime2; EF maps DateTimeOffset and
-- SqlClient throws reading a datetime2 into DateTimeOffset. Widening to
-- datetimeoffset preserves existing values (interpreted as UTC).
IF EXISTS (SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA='fabric' AND TABLE_NAME='StagedTransactions'
      AND COLUMN_NAME='PreparedAt' AND DATA_TYPE='datetime2')
    ALTER TABLE [fabric].[StagedTransactions] ALTER COLUMN [PreparedAt] datetimeoffset NOT NULL;
GO
IF EXISTS (SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA='fabric' AND TABLE_NAME='StagedTransactions'
      AND COLUMN_NAME='ExpiresAt' AND DATA_TYPE='datetime2')
    ALTER TABLE [fabric].[StagedTransactions] ALTER COLUMN [ExpiresAt] datetimeoffset NULL;
GO
IF EXISTS (SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA='fabric' AND TABLE_NAME='ShadowLedgerEntries'
      AND COLUMN_NAME='CreatedAt' AND DATA_TYPE='datetime2')
    ALTER TABLE [fabric].[ShadowLedgerEntries] ALTER COLUMN [CreatedAt] datetimeoffset NOT NULL;
GO
