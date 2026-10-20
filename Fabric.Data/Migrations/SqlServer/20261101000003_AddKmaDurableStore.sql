-- Migration: AddKmaDurableStore
-- Created: 2026-11-01
-- Description: Durable store for KMA.Module. Replaces the process-local
--   static collections in MoneyVisibilityService (user balances, linked
--   accounts, activity feed, holding vaults, pull aggregates) and the
--   ConcurrentDictionary registry in KMAAddressRegistryService. Previously
--   all of this state was lost on pod restart and inconsistent across
--   replicas; balance mutations are now atomic at the row level.
-- Required by: EfMoneyVisibilityStore (IMoneyVisibilityStore)

IF OBJECT_ID(N'dbo.KmaAddresses', N'U') IS NULL
CREATE TABLE [dbo].[KmaAddresses] (
    [Address] nvarchar(320) NOT NULL,
    [Username] nvarchar(64) NOT NULL,
    [Domain] nvarchar(128) NOT NULL DEFAULT 'kma.korenet.cloud',
    [KoreId] nvarchar(64) NOT NULL,
    [DisplayName] nvarchar(500) NOT NULL DEFAULT '',
    [PreferredCurrency] nvarchar(3) NOT NULL DEFAULT 'USD',
    [SupportedCurrenciesJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [SupportedCryptosJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [VaultId] nvarchar(64) NOT NULL DEFAULT '',
    [InfinityAccountId] nvarchar(64) NOT NULL DEFAULT '',
    [TreasuryId] nvarchar(64) NOT NULL DEFAULT '',
    [IsVerified] bit NOT NULL DEFAULT 0,
    [IsActive] bit NOT NULL DEFAULT 1,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [LastActivityAtUtc] datetimeoffset(7),
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_KmaAddresses] PRIMARY KEY ([Address])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_KmaAddresses_Username' AND object_id = OBJECT_ID(N'dbo.KmaAddresses'))
CREATE UNIQUE INDEX [IX_KmaAddresses_Username] ON [dbo].[KmaAddresses] ([Username]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_KmaAddresses_KoreId' AND object_id = OBJECT_ID(N'dbo.KmaAddresses'))
CREATE INDEX [IX_KmaAddresses_KoreId] ON [dbo].[KmaAddresses] ([KoreId]);

IF OBJECT_ID(N'dbo.KmaUserBalances', N'U') IS NULL
CREATE TABLE [dbo].[KmaUserBalances] (
    [KoreId] nvarchar(64) NOT NULL,
    [Currency] nvarchar(8) NOT NULL,
    [Amount] decimal(38,18) NOT NULL DEFAULT 0,
    [UpdatedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_KmaUserBalances] PRIMARY KEY ([KoreId], [Currency])
);

IF OBJECT_ID(N'dbo.KmaLinkedAccounts', N'U') IS NULL
CREATE TABLE [dbo].[KmaLinkedAccounts] (
    [AccountId] nvarchar(64) NOT NULL,
    [KoreId] nvarchar(64) NOT NULL,
    [AccountType] nvarchar(32) NOT NULL,
    [AccountName] nvarchar(256) NOT NULL,
    [Provider] nvarchar(256) NOT NULL DEFAULT '',
    [Currency] nvarchar(8) NOT NULL DEFAULT '',
    [Balance] decimal(38,18) NOT NULL DEFAULT 0,
    [Status] nvarchar(32) NOT NULL DEFAULT 'Active',
    [LinkedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_KmaLinkedAccounts] PRIMARY KEY ([AccountId])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_KmaLinkedAccounts_KoreId' AND object_id = OBJECT_ID(N'dbo.KmaLinkedAccounts'))
CREATE INDEX [IX_KmaLinkedAccounts_KoreId] ON [dbo].[KmaLinkedAccounts] ([KoreId]);

-- Idempotent EnsureUserInitialized: one wallet + vault pair per user,
-- enforced even when two replicas race the initialisation.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_KmaLinkedAccounts_KoreId_InitTypes' AND object_id = OBJECT_ID(N'dbo.KmaLinkedAccounts'))
CREATE UNIQUE INDEX [UX_KmaLinkedAccounts_KoreId_InitTypes] ON [dbo].[KmaLinkedAccounts] ([KoreId], [AccountType])
    WHERE [AccountType] IN ('koresafe_wallet', 'koresafe_vault');

IF OBJECT_ID(N'dbo.KmaRecentActivities', N'U') IS NULL
CREATE TABLE [dbo].[KmaRecentActivities] (
    [ActivityId] nvarchar(64) NOT NULL,
    [KoreId] nvarchar(64) NOT NULL,
    [Type] nvarchar(64) NOT NULL,
    [Description] nvarchar(2000) NOT NULL,
    [Amount] decimal(38,18) NOT NULL DEFAULT 0,
    [Currency] nvarchar(8) NOT NULL DEFAULT '',
    [Status] nvarchar(32) NOT NULL DEFAULT '',
    [TimestampUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_KmaRecentActivities] PRIMARY KEY ([ActivityId])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_KmaRecentActivities_KoreId_TimestampUtc' AND object_id = OBJECT_ID(N'dbo.KmaRecentActivities'))
CREATE INDEX [IX_KmaRecentActivities_KoreId_TimestampUtc] ON [dbo].[KmaRecentActivities] ([KoreId], [TimestampUtc] DESC);

IF OBJECT_ID(N'dbo.KmaHoldingVaults', N'U') IS NULL
CREATE TABLE [dbo].[KmaHoldingVaults] (
    [HoldingVaultId] nvarchar(64) NOT NULL,
    [KmaAddress] nvarchar(320) NOT NULL DEFAULT '',
    [KoreId] nvarchar(64) NOT NULL,
    [Balance] decimal(38,18) NOT NULL,
    [Currency] nvarchar(8) NOT NULL,
    [SourceType] nvarchar(32) NOT NULL DEFAULT '',
    [SourceId] nvarchar(64) NOT NULL DEFAULT '',
    [Status] nvarchar(32) NOT NULL DEFAULT 'active',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [ExpiresAtUtc] datetimeoffset(7),
    [ReleasedAtUtc] datetimeoffset(7),
    CONSTRAINT [PK_KmaHoldingVaults] PRIMARY KEY ([HoldingVaultId])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_KmaHoldingVaults_KoreId_Status' AND object_id = OBJECT_ID(N'dbo.KmaHoldingVaults'))
CREATE INDEX [IX_KmaHoldingVaults_KoreId_Status] ON [dbo].[KmaHoldingVaults] ([KoreId], [Status]);

IF OBJECT_ID(N'dbo.KmaPullAggregates', N'U') IS NULL
CREATE TABLE [dbo].[KmaPullAggregates] (
    [SourceType] nvarchar(16) NOT NULL,
    [SourceId] nvarchar(64) NOT NULL,
    [Currency] nvarchar(8) NOT NULL,
    [TotalPulled] decimal(38,18) NOT NULL DEFAULT 0,
    [LastPullAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_KmaPullAggregates] PRIMARY KEY ([SourceType], [SourceId], [Currency])
);
