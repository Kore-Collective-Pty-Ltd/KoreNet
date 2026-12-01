-- Migration: AddFabricSchemaKoreCardOrchestrator
-- Created: 2026-11-29
-- Description: KoreCard Orchestrator consolidated schema (korecard.*) -
--   generated from the EF Core SQL Server model (dotnet ef dbcontext script)
--   so column types, nullability, precision, defaults, keys and indexes match the
--   runtime mapping exactly (KoreCard* entities, FabricDbContext.KoreCardOrchestrator.cs / KoreCardOrchestratorConfigurations.cs.)
--   Every statement is additive and idempotent: IF OBJECT_ID / IF NOT EXISTS
--   guards make re-application a no-op, and pre-existing tables left behind by the
--   module-private migrations are never touched. Splitter-safe for
--   Scripts/_apply_module_ddl_sqlserver.py: no interior line ends with a semicolon.

IF SCHEMA_ID(N'korecard') IS NULL
EXEC(N'CREATE SCHEMA [korecard]');


IF OBJECT_ID(N'korecard.cards', N'U') IS NULL
CREATE TABLE [korecard].[cards] (
    [id] nvarchar(450) NOT NULL,
    [user_id] nvarchar(100) NOT NULL,
    [masked_pan] nvarchar(50) NOT NULL,
    [card_type] nvarchar(50) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [issued_at] datetime2 NOT NULL,
    [expires_at] datetime2 NOT NULL,
    [daily_limit] decimal(18,2) NOT NULL,
    [monthly_limit] decimal(18,2) NOT NULL,
    [transaction_limit] decimal(18,2) NOT NULL,
    [max_transactions_per_day] int NOT NULL,
    [online_enabled] bit NOT NULL,
    [international_enabled] bit NOT NULL,
    [contactless_enabled] bit NOT NULL,
    [metadata] nvarchar(max) NOT NULL DEFAULT N'{}',
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_cards] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'korecard.card_transactions', N'U') IS NULL
CREATE TABLE [korecard].[card_transactions] (
    [id] nvarchar(450) NOT NULL,
    [card_id] nvarchar(450) NOT NULL,
    [timestamp] datetime2 NOT NULL,
    [transaction_type] nvarchar(50) NOT NULL,
    [amount] decimal(18,2) NOT NULL,
    [currency] nvarchar(10) NOT NULL,
    [merchant_name] nvarchar(200) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [auth_code] nvarchar(50) NULL,
    [decline_reason] nvarchar(500) NULL,
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_card_transactions] PRIMARY KEY ([id]),
    CONSTRAINT [FK_card_transactions_cards_card_id] FOREIGN KEY ([card_id]) REFERENCES [korecard].[cards] ([id])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_card_transactions_card_id' AND object_id = OBJECT_ID(N'korecard.card_transactions'))
CREATE INDEX [ix_card_transactions_card_id] ON [korecard].[card_transactions] ([card_id]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_card_transactions_card_timestamp' AND object_id = OBJECT_ID(N'korecard.card_transactions'))
CREATE INDEX [ix_card_transactions_card_timestamp] ON [korecard].[card_transactions] ([card_id], [timestamp]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_card_transactions_status' AND object_id = OBJECT_ID(N'korecard.card_transactions'))
CREATE INDEX [ix_card_transactions_status] ON [korecard].[card_transactions] ([status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_card_transactions_timestamp' AND object_id = OBJECT_ID(N'korecard.card_transactions'))
CREATE INDEX [ix_card_transactions_timestamp] ON [korecard].[card_transactions] ([timestamp]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cards_card_type' AND object_id = OBJECT_ID(N'korecard.cards'))
CREATE INDEX [ix_cards_card_type] ON [korecard].[cards] ([card_type]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cards_status' AND object_id = OBJECT_ID(N'korecard.cards'))
CREATE INDEX [ix_cards_status] ON [korecard].[cards] ([status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cards_user_id' AND object_id = OBJECT_ID(N'korecard.cards'))
CREATE INDEX [ix_cards_user_id] ON [korecard].[cards] ([user_id]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cards_user_status' AND object_id = OBJECT_ID(N'korecard.cards'))
CREATE INDEX [ix_cards_user_status] ON [korecard].[cards] ([user_id], [status]);
