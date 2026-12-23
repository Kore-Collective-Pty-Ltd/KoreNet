-- 20261213_rowversion_repair.sql
-- Repairs three ops-schema columns that should be SQL Server rowversion
-- (auto-generated concurrency token) but were deployed as nullable
-- varbinary(max). Verified live 2026-12-13: no indexes, no foreign keys,
-- no default constraints and no sql_modules reference RowVersion on these
-- tables; row counts are 4 / 6 / 1 respectively.
--
-- Semantics: rowversion cannot accept INSERTed values, so the stored
-- varbinary tokens are dropped and regenerated on next row update. EF
-- entities use IsRowVersion() and never write the column. Idempotent:
-- each batch no-ops once the column is already rowversion.
-- -------------------------------------------------------------------------

IF EXISTS (
    SELECT 1 FROM sys.columns c
    JOIN sys.tables t ON c.object_id = t.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    JOIN sys.types ty ON c.user_type_id = ty.user_type_id
    WHERE s.name = 'ops' AND t.name = 'bank_profile'
      AND c.name = 'RowVersion' AND ty.name <> 'timestamp')
BEGIN
    ALTER TABLE [ops].[bank_profile] DROP COLUMN [RowVersion];
    ALTER TABLE [ops].[bank_profile] ADD [RowVersion] rowversion NULL;
END;
GO

IF EXISTS (
    SELECT 1 FROM sys.columns c
    JOIN sys.tables t ON c.object_id = t.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    JOIN sys.types ty ON c.user_type_id = ty.user_type_id
    WHERE s.name = 'ops' AND t.name = 'sentinel_rule'
      AND c.name = 'RowVersion' AND ty.name <> 'timestamp')
BEGIN
    ALTER TABLE [ops].[sentinel_rule] DROP COLUMN [RowVersion];
    ALTER TABLE [ops].[sentinel_rule] ADD [RowVersion] rowversion NULL;
END;
GO

IF EXISTS (
    SELECT 1 FROM sys.columns c
    JOIN sys.tables t ON c.object_id = t.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    JOIN sys.types ty ON c.user_type_id = ty.user_type_id
    WHERE s.name = 'ops' AND t.name = 'txn_state'
      AND c.name = 'RowVersion' AND ty.name <> 'timestamp')
BEGIN
    ALTER TABLE [ops].[txn_state] DROP COLUMN [RowVersion];
    ALTER TABLE [ops].[txn_state] ADD [RowVersion] rowversion NULL;
END;
GO
