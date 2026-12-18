-- Migration: AddKmaDurableStore
-- Created: 2026-11-01
-- Description: Durable store for KMA.Module. Replaces the process-local
--   static collections in MoneyVisibilityService (user balances, linked
--   accounts, activity feed, holding vaults, pull aggregates) and the
--   ConcurrentDictionary registry in KMAAddressRegistryService. Previously
--   all of this state was lost on pod restart and inconsistent across
--   replicas; balance mutations are now atomic at the row level.
-- Required by: EfMoneyVisibilityStore (IMoneyVisibilityStore)

CREATE TABLE IF NOT EXISTS "KmaAddresses" (
    "Address" character varying(320) NOT NULL,
    "Username" character varying(64) NOT NULL,
    "Domain" character varying(128) NOT NULL DEFAULT 'kma.korenet.cloud',
    "KoreId" character varying(64) NOT NULL,
    "DisplayName" character varying(500) NOT NULL DEFAULT '',
    "PreferredCurrency" character varying(3) NOT NULL DEFAULT 'USD',
    "SupportedCurrenciesJson" text NOT NULL DEFAULT '[]',
    "SupportedCryptosJson" text NOT NULL DEFAULT '[]',
    "VaultId" character varying(64) NOT NULL DEFAULT '',
    "InfinityAccountId" character varying(64) NOT NULL DEFAULT '',
    "TreasuryId" character varying(64) NOT NULL DEFAULT '',
    "IsVerified" boolean NOT NULL DEFAULT FALSE,
    "IsActive" boolean NOT NULL DEFAULT TRUE,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "LastActivityAtUtc" timestamp with time zone,
    "MetadataJson" text NOT NULL DEFAULT '{}',
    CONSTRAINT "PK_KmaAddresses" PRIMARY KEY ("Address")
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_KmaAddresses_Username"
    ON "KmaAddresses" ("Username");
CREATE INDEX IF NOT EXISTS "IX_KmaAddresses_KoreId"
    ON "KmaAddresses" ("KoreId");

CREATE TABLE IF NOT EXISTS "KmaUserBalances" (
    "KoreId" character varying(64) NOT NULL,
    "Currency" character varying(8) NOT NULL,
    "Amount" numeric(38,18) NOT NULL DEFAULT 0,
    "UpdatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_KmaUserBalances" PRIMARY KEY ("KoreId", "Currency")
);

CREATE TABLE IF NOT EXISTS "KmaLinkedAccounts" (
    "AccountId" character varying(64) NOT NULL,
    "KoreId" character varying(64) NOT NULL,
    "AccountType" character varying(32) NOT NULL,
    "AccountName" character varying(256) NOT NULL,
    "Provider" character varying(256) NOT NULL DEFAULT '',
    "Currency" character varying(8) NOT NULL DEFAULT '',
    "Balance" numeric(38,18) NOT NULL DEFAULT 0,
    "Status" character varying(32) NOT NULL DEFAULT 'Active',
    "LinkedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_KmaLinkedAccounts" PRIMARY KEY ("AccountId")
);

CREATE INDEX IF NOT EXISTS "IX_KmaLinkedAccounts_KoreId"
    ON "KmaLinkedAccounts" ("KoreId");

-- Idempotent EnsureUserInitialized: one wallet + vault pair per user,
-- enforced even when two replicas race the initialisation.
CREATE UNIQUE INDEX IF NOT EXISTS "UX_KmaLinkedAccounts_KoreId_InitTypes"
    ON "KmaLinkedAccounts" ("KoreId", "AccountType")
    WHERE "AccountType" IN ('koresafe_wallet', 'koresafe_vault');

CREATE TABLE IF NOT EXISTS "KmaRecentActivities" (
    "ActivityId" character varying(64) NOT NULL,
    "KoreId" character varying(64) NOT NULL,
    "Type" character varying(64) NOT NULL,
    "Description" character varying(2000) NOT NULL,
    "Amount" numeric(38,18) NOT NULL DEFAULT 0,
    "Currency" character varying(8) NOT NULL DEFAULT '',
    "Status" character varying(32) NOT NULL DEFAULT '',
    "TimestampUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_KmaRecentActivities" PRIMARY KEY ("ActivityId")
);

CREATE INDEX IF NOT EXISTS "IX_KmaRecentActivities_KoreId_TimestampUtc"
    ON "KmaRecentActivities" ("KoreId", "TimestampUtc" DESC);

CREATE TABLE IF NOT EXISTS "KmaHoldingVaults" (
    "HoldingVaultId" character varying(64) NOT NULL,
    "KmaAddress" character varying(320) NOT NULL DEFAULT '',
    "KoreId" character varying(64) NOT NULL,
    "Balance" numeric(38,18) NOT NULL,
    "Currency" character varying(8) NOT NULL,
    "SourceType" character varying(32) NOT NULL DEFAULT '',
    "SourceId" character varying(64) NOT NULL DEFAULT '',
    "Status" character varying(32) NOT NULL DEFAULT 'active',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "ExpiresAtUtc" timestamp with time zone,
    "ReleasedAtUtc" timestamp with time zone,
    CONSTRAINT "PK_KmaHoldingVaults" PRIMARY KEY ("HoldingVaultId")
);

CREATE INDEX IF NOT EXISTS "IX_KmaHoldingVaults_KoreId_Status"
    ON "KmaHoldingVaults" ("KoreId", "Status");

CREATE TABLE IF NOT EXISTS "KmaPullAggregates" (
    "SourceType" character varying(16) NOT NULL,
    "SourceId" character varying(64) NOT NULL,
    "Currency" character varying(8) NOT NULL,
    "TotalPulled" numeric(38,18) NOT NULL DEFAULT 0,
    "LastPullAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_KmaPullAggregates" PRIMARY KEY ("SourceType", "SourceId", "Currency")
);
