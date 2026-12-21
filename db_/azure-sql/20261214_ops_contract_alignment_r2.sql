-- 20261213_ops_snakecase_alignment_r2.sql
-- Round 2: rename sentinel_rule.Description -> rule_description and convert
-- the five remaining nvarchar columns that back Guid entity properties.
-- trigger_event_id stays nvarchar (live data + proto contract are string;
-- the entity property is corrected source-side instead).
IF COL_LENGTH('ops.sentinel_rule','Description') IS NOT NULL
   AND COL_LENGTH('ops.sentinel_rule','rule_description') IS NULL
    EXEC sp_rename 'ops.sentinel_rule.Description','rule_description','COLUMN';
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON s.schema_id=t.schema_id JOIN sys.types ty ON c.user_type_id=ty.user_type_id WHERE s.name='ops' AND t.name='txn_state' AND c.name='correlation_id' AND ty.name <> 'uniqueidentifier')
   AND NOT EXISTS (SELECT 1 FROM [ops].[txn_state] WHERE [correlation_id] IS NOT NULL AND TRY_CONVERT(uniqueidentifier,[correlation_id]) IS NULL)
BEGIN
    IF EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('ops.txn_state') AND name='IX_txn_state_correlation_id')
        DROP INDEX [IX_txn_state_correlation_id] ON [ops].[txn_state];
    ALTER TABLE [ops].[txn_state] ALTER COLUMN [correlation_id] uniqueidentifier NOT NULL;
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('ops.txn_state') AND name='IX_txn_state_correlation_id')
        CREATE INDEX [IX_txn_state_correlation_id] ON [ops].[txn_state]([correlation_id]);
END;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON s.schema_id=t.schema_id JOIN sys.types ty ON c.user_type_id=ty.user_type_id WHERE s.name='ops' AND t.name='txn_state' AND c.name='freeze_id' AND ty.name <> 'uniqueidentifier')
   AND NOT EXISTS (SELECT 1 FROM [ops].[txn_state] WHERE [freeze_id] IS NOT NULL AND TRY_CONVERT(uniqueidentifier,[freeze_id]) IS NULL)
    ALTER TABLE [ops].[txn_state] ALTER COLUMN [freeze_id] uniqueidentifier NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON s.schema_id=t.schema_id JOIN sys.types ty ON c.user_type_id=ty.user_type_id WHERE s.name='ops' AND t.name='txn_state' AND c.name='case_id' AND ty.name <> 'uniqueidentifier')
   AND NOT EXISTS (SELECT 1 FROM [ops].[txn_state] WHERE [case_id] IS NOT NULL AND TRY_CONVERT(uniqueidentifier,[case_id]) IS NULL)
    ALTER TABLE [ops].[txn_state] ALTER COLUMN [case_id] uniqueidentifier NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON s.schema_id=t.schema_id JOIN sys.types ty ON c.user_type_id=ty.user_type_id WHERE s.name='ops' AND t.name='txn_state_history' AND c.name='correlation_id' AND ty.name <> 'uniqueidentifier')
   AND NOT EXISTS (SELECT 1 FROM [ops].[txn_state_history] WHERE [correlation_id] IS NOT NULL AND TRY_CONVERT(uniqueidentifier,[correlation_id]) IS NULL)
    ALTER TABLE [ops].[txn_state_history] ALTER COLUMN [correlation_id] uniqueidentifier NOT NULL;
GO
