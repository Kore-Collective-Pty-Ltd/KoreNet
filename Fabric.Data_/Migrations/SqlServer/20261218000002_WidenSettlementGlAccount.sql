-- Migration: WidenSettlementGlAccount (SQL Server)
-- Created: 2026-12-18
-- Description: Allows settlement_transactions.gl_account to carry the full
--   tier-resolved GL account reference emitted by GlAccountResolutionService.
--   Widening is non-destructive and idempotent.

IF EXISTS (
    SELECT 1
    FROM sys.columns c
    JOIN sys.tables t ON t.object_id = c.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    WHERE s.name = N'fabric'
      AND t.name = N'settlement_transactions'
      AND c.name = N'gl_account'
      AND c.max_length < 200)  -- nvarchar(100) stores max_length 200 bytes
ALTER TABLE [fabric].[settlement_transactions]
ALTER COLUMN [gl_account] nvarchar(100) NULL;
