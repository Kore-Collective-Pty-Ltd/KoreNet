-- Migration: AddOnOffRampQuoteStore
-- Created: 2026-11-26
-- Description: Durable store for On/Off-Ramp quotes. Backs
--   OnOffRamp.Module's SqlOnOffRampQuoteStore used by OnOffRampService
--   (IOnOffRampService). Quotes are consume-once: the used flag flips
--   0 -> 1 atomically on redemption and expires_at bounds validity.
-- Required by: OnOffRampService (IOnOffRampService), OnOffRampGrpcService
-- Provider: SQL Server / Azure SQL only (Microsoft.Data.SqlClient).
--   The runtime store also self-creates this table idempotently when no
--   migration has been applied yet.

IF OBJECT_ID(N'dbo.onofframp_quotes', N'U') IS NULL
CREATE TABLE [dbo].[onofframp_quotes] (
    [quote_id] nvarchar(64) NOT NULL,
    [kind] nvarchar(10) NOT NULL,
    [payload] nvarchar(max) NOT NULL,
    [used] bit NOT NULL CONSTRAINT [DF_onofframp_quotes_used] DEFAULT 0,
    [expires_at] datetimeoffset(7) NOT NULL,
    [created_at] datetimeoffset(7) NOT NULL CONSTRAINT [DF_onofframp_quotes_created_at] DEFAULT SYSUTCDATETIME(),
    CONSTRAINT [PK_onofframp_quotes] PRIMARY KEY ([quote_id])
);

-- Supports expiry sweeps / ops queries by kind.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_onofframp_quotes_kind_expires_at' AND object_id = OBJECT_ID(N'dbo.onofframp_quotes'))
CREATE INDEX [IX_onofframp_quotes_kind_expires_at] ON [dbo].[onofframp_quotes] ([kind], [expires_at]);
