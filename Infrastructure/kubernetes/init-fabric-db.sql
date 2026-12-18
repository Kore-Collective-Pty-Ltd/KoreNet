-- Fabric Database Schema Initialization
-- Tables based on FabricDbContext.cs

-- Sequences table
CREATE TABLE IF NOT EXISTS "Sequences" (
    "Type" VARCHAR(255) NOT NULL,
    "MonthYear" VARCHAR(10) NOT NULL,
    "CurrentValue" INT NOT NULL DEFAULT 0,
    PRIMARY KEY ("Type", "MonthYear")
);

-- Vaults table
CREATE TABLE IF NOT EXISTS "Vaults" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "Owner" TEXT,
    "AuthorizedSigners" TEXT,
    "PairedWallets" TEXT,
    "IssuedCards" TEXT,
    "Balance" DECIMAL(18,2) NOT NULL DEFAULT 0,
    "Currency" VARCHAR(10),
    "WeeklyLimit" DECIMAL(18,2) NOT NULL DEFAULT 100000,
    "DailyLimit" DECIMAL(18,2) NOT NULL DEFAULT 20000,
    "PerTxLimit" DECIMAL(18,2) NOT NULL DEFAULT 10000,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK ("WeeklyLimit" > 0 AND "DailyLimit" > 0 AND "PerTxLimit" > 0),
    CHECK ("WeeklyLimit" <= 10000000 AND "DailyLimit" <= 2000000)
);

-- Identities table
CREATE TABLE IF NOT EXISTS "Identities" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "PublicKey" TEXT,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Values table
CREATE TABLE IF NOT EXISTS "Values" (
    "Id" SERIAL PRIMARY KEY,
    "Key" VARCHAR(255) NOT NULL,
    "Value" TEXT,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- BankAccountPairings table
CREATE TABLE IF NOT EXISTS "BankAccountPairings" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "VaultId" VARCHAR(34),
    "BankName" TEXT,
    "AccountNumber" TEXT,
    "AuthorizedSigners" TEXT,
    "EscrowEnabled" BOOLEAN DEFAULT FALSE,
    "LedgerSyncEnabled" BOOLEAN DEFAULT FALSE,
    "STPEnabled" BOOLEAN DEFAULT FALSE,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY ("VaultId") REFERENCES "Vaults"("Id"),
    CHECK ("EscrowEnabled" IN (0,1) AND "LedgerSyncEnabled" IN (0,1) AND "STPEnabled" IN (0,1))
);

-- KoreIdTypes table
CREATE TABLE IF NOT EXISTS "KoreIdTypes" (
    "Id" SERIAL PRIMARY KEY,
    "TypeCode" VARCHAR(10) NOT NULL,
    "Description" TEXT
);

-- KoreTreasuries table
CREATE TABLE IF NOT EXISTS "KoreTreasuries" (
    "Id" SERIAL PRIMARY KEY,
    "Name" VARCHAR(255) NOT NULL,
    "Balance" DECIMAL(18,2) DEFAULT 0
);

-- KoreNetworks table  
CREATE TABLE IF NOT EXISTS "KoreNetworks" (
    "Id" SERIAL PRIMARY KEY,
    "Name" VARCHAR(255) NOT NULL
);

-- KoreNetworkCurrents table
CREATE TABLE IF NOT EXISTS "KoreNetworkCurrents" (
    "Id" SERIAL PRIMARY KEY,
    "NetworkId" INT,
    "CurrentState" TEXT
);

-- KoreCurrencies table
CREATE TABLE IF NOT EXISTS "KoreCurrencies" (
    "Id" SERIAL PRIMARY KEY,
    "Code" VARCHAR(10) NOT NULL,
    "Name" VARCHAR(255)
);

-- ULLSnapshots table
CREATE TABLE IF NOT EXISTS "ULLSnapshots" (
    "Id" SERIAL PRIMARY KEY,
    "Timestamp" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "UllValue" DECIMAL(38,18),
    "Aggregated" DECIMAL(38,18)
);

-- StagedTransactions table
CREATE TABLE IF NOT EXISTS "StagedTransactions" (
    "Id" SERIAL PRIMARY KEY,
    "TransactionData" TEXT,
    "Status" VARCHAR(50),
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- SettlementTransactions table
CREATE TABLE IF NOT EXISTS "SettlementTransactions" (
    "Id" SERIAL PRIMARY KEY,
    "TransactionId" VARCHAR(255),
    "Amount" DECIMAL(18,2),
    "Status" VARCHAR(50),
    "SettledAt" TIMESTAMP
);

-- KoreSequences table
CREATE TABLE IF NOT EXISTS "KoreSequences" (
    "MonthYear" VARCHAR(10) NOT NULL,
    "CurrentType" VARCHAR(50) NOT NULL,
    "Treasury" VARCHAR(255) NOT NULL,
    "Network" VARCHAR(255) NOT NULL,
    "Currency" VARCHAR(10) NOT NULL,
    "Value" INT DEFAULT 0,
    PRIMARY KEY ("MonthYear", "CurrentType", "Treasury", "Network", "Currency")
);

-- KoreGuidRegistry table
CREATE TABLE IF NOT EXISTS "KoreGuidRegistry" (
    "DisplayId" VARCHAR(34) PRIMARY KEY,
    "InternalGuid" UUID NOT NULL,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- TreasuryPidCodes table
CREATE TABLE IF NOT EXISTS "TreasuryPidCodes" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "PidCode" VARCHAR(255),
    "Description" TEXT
);

-- ProductionUsers table
CREATE TABLE IF NOT EXISTS "ProductionUsers" (
    "UserId" VARCHAR(255) PRIMARY KEY,
    "Username" VARCHAR(255) UNIQUE NOT NULL,
    "SandboxUserId" VARCHAR(255),
    "AssociatedVaultId" VARCHAR(34),
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_ProductionUsers_SandboxUserId" ON "ProductionUsers"("SandboxUserId");
CREATE INDEX IF NOT EXISTS "IX_ProductionUsers_AssociatedVaultId" ON "ProductionUsers"("AssociatedVaultId");

-- UserMigrationHistory table
CREATE TABLE IF NOT EXISTS "UserMigrationHistory" (
    "Id" SERIAL PRIMARY KEY,
    "MigrationId" VARCHAR(255),
    "SandboxUserId" VARCHAR(255),
    "ProductionUserId" VARCHAR(255),
    "MigratedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_UserMigrationHistory_MigrationId" ON "UserMigrationHistory"("MigrationId");
CREATE INDEX IF NOT EXISTS "IX_UserMigrationHistory_Users" ON "UserMigrationHistory"("SandboxUserId", "ProductionUserId");

-- MigrationNotifications table
CREATE TABLE IF NOT EXISTS "MigrationNotifications" (
    "Id" SERIAL PRIMARY KEY,
    "MigrationId" VARCHAR(255),
    "Status" VARCHAR(50),
    "Message" TEXT,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_MigrationNotifications_MigrationId" ON "MigrationNotifications"("MigrationId");
CREATE INDEX IF NOT EXISTS "IX_MigrationNotifications_Status" ON "MigrationNotifications"("Status", "CreatedAt");

-- TreasuryRecipients table
CREATE TABLE IF NOT EXISTS "TreasuryRecipients" (
    "Id" SERIAL PRIMARY KEY,
    "Name" VARCHAR(255),
    "AccountInfo" TEXT
);

-- TreasuryReservations table
CREATE TABLE IF NOT EXISTS "TreasuryReservations" (
    "Id" SERIAL PRIMARY KEY,
    "Amount" DECIMAL(18,2),
    "ReservedUntil" TIMESTAMP
);

-- TreasuryTransfers table
CREATE TABLE IF NOT EXISTS "TreasuryTransfers" (
    "Id" SERIAL PRIMARY KEY,
    "FromTreasury" VARCHAR(255),
    "ToRecipient" VARCHAR(255),
    "Amount" DECIMAL(18,2),
    "TransferredAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO korenet;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO korenet;

SELECT 'Database schema initialized successfully' AS status;
