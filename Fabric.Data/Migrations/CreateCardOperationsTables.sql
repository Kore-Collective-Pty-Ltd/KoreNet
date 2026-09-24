
CREATE TABLE IF NOT EXISTS "CardRecords" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "CardNumberHash" VARCHAR(255) NOT NULL UNIQUE,
    "LastFourDigits" VARCHAR(4) NOT NULL,
    "CardNetwork" VARCHAR(50) NOT NULL,
    "VaultId" VARCHAR(34),
    "IsPrimaryFunding" BOOLEAN NOT NULL DEFAULT FALSE,
    "Balance" DECIMAL(18,2) NOT NULL DEFAULT 0,
    "Currency" VARCHAR(3) NOT NULL DEFAULT 'ZAR',
    "AvailableBalance" DECIMAL(18,2) NOT NULL DEFAULT 0,
    "PendingBalance" DECIMAL(18,2) NOT NULL DEFAULT 0,
    "IsActive" BOOLEAN NOT NULL DEFAULT TRUE,
    "IsLocked" BOOLEAN NOT NULL DEFAULT FALSE,
    "AutoTopupEnabled" BOOLEAN NOT NULL DEFAULT FALSE,
    "AutoTopupThreshold" DECIMAL(18,2),
    "AutoTopupAmount" DECIMAL(18,2),
    "DailyLimit" DECIMAL(18,2),
    "WeeklyLimit" DECIMAL(18,2),
    "MonthlyLimit" DECIMAL(18,2),
    "PerTransactionLimit" DECIMAL(18,2),
    "AtmDailyLimit" DECIMAL(18,2),
    "ThreeDSecureEnabled" BOOLEAN NOT NULL DEFAULT TRUE,
    "ContactlessEnabled" BOOLEAN NOT NULL DEFAULT TRUE,
    "OnlineTransactionsEnabled" BOOLEAN NOT NULL DEFAULT TRUE,
    "InternationalTransactionsEnabled" BOOLEAN NOT NULL DEFAULT FALSE,
    "AtmWithdrawalsEnabled" BOOLEAN NOT NULL DEFAULT TRUE,
    "LedgerSyncEnabled" BOOLEAN NOT NULL DEFAULT TRUE,
    "BalanceSyncEnabled" BOOLEAN NOT NULL DEFAULT TRUE,
    "CreatedAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "LastModified" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "AuditTrail" TEXT
);

CREATE INDEX IF NOT EXISTS "IX_CardRecords_CardNumberHash" ON "CardRecords" ("CardNumberHash");
CREATE INDEX IF NOT EXISTS "IX_CardRecords_LastFourDigits" ON "CardRecords" ("LastFourDigits");
CREATE INDEX IF NOT EXISTS "IX_CardRecords_VaultId" ON "CardRecords" ("VaultId");

CREATE TABLE IF NOT EXISTS "CardVaultPairings" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "CardId" VARCHAR(34) NOT NULL,
    "VaultId" VARCHAR(34) NOT NULL,
    "IsPrimaryFunding" BOOLEAN NOT NULL DEFAULT FALSE,
    "PairingStatus" VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    "PairedAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "UnpairedAt" TIMESTAMP,
    "AuditTrail" TEXT
);

CREATE INDEX IF NOT EXISTS "IX_CardVaultPairings_CardId" ON "CardVaultPairings" ("CardId");
CREATE INDEX IF NOT EXISTS "IX_CardVaultPairings_VaultId" ON "CardVaultPairings" ("VaultId");
CREATE INDEX IF NOT EXISTS "IX_CardVaultPairings_CardId_VaultId" ON "CardVaultPairings" ("CardId", "VaultId");

CREATE TABLE IF NOT EXISTS "CardTransactions" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "CardId" VARCHAR(34) NOT NULL,
    "VaultId" VARCHAR(34),
    "TransactionType" VARCHAR(20) NOT NULL,
    "Amount" DECIMAL(18,2) NOT NULL,
    "Currency" VARCHAR(3) NOT NULL DEFAULT 'ZAR',
    "SettlementType" VARCHAR(20),
    "SettlementId" VARCHAR(34),
    "SettlementStatus" VARCHAR(20) DEFAULT 'PENDING',
    "Reference" VARCHAR(255),
    "TransactionStatus" VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    "AmlCheckPassed" BOOLEAN DEFAULT FALSE,
    "SanctionsCheckPassed" BOOLEAN DEFAULT FALSE,
    "KycVerificationPassed" BOOLEAN DEFAULT FALSE,
    "BlockchainAnchorHash" VARCHAR(255),
    "CreatedAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "SettledAt" TIMESTAMP,
    "AuditTrail" TEXT
);

CREATE INDEX IF NOT EXISTS "IX_CardTransactions_CardId" ON "CardTransactions" ("CardId");
CREATE INDEX IF NOT EXISTS "IX_CardTransactions_VaultId" ON "CardTransactions" ("VaultId");
CREATE INDEX IF NOT EXISTS "IX_CardTransactions_SettlementId" ON "CardTransactions" ("SettlementId");
CREATE INDEX IF NOT EXISTS "IX_CardTransactions_TransactionStatus" ON "CardTransactions" ("TransactionStatus");
CREATE INDEX IF NOT EXISTS "IX_CardTransactions_CreatedAt" ON "CardTransactions" ("CreatedAt");
