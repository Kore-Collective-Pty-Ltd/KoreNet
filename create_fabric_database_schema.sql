
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS "ULLSnapshots" (
    "Id" UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    "Timestamp" TIMESTAMPTZ NOT NULL,
    "UllValue" DECIMAL(38,18) NOT NULL,
    "Aggregated" DECIMAL(38,18) NOT NULL
);

CREATE TABLE IF NOT EXISTS "Vaults" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "Balance" DECIMAL(18,2) NOT NULL DEFAULT 0,
    "EncryptedOwnerId" TEXT NOT NULL DEFAULT '',
    "VaultType" INTEGER NOT NULL DEFAULT 0,
    "IsPayLockXVault" BOOLEAN NOT NULL DEFAULT FALSE,
    "MultiSigThreshold" INTEGER NOT NULL DEFAULT 1,
    "AuthorizedSigners" text[] NOT NULL DEFAULT '{}',
    "WeeklyLimit" DECIMAL(18,2) NOT NULL DEFAULT 0,
    "DailyLimit" DECIMAL(18,2) NOT NULL DEFAULT 0,
    "PerTxLimit" DECIMAL(18,2) NOT NULL DEFAULT 0,
    "CallableInsuranceBondId" TEXT NOT NULL DEFAULT '',
    "Jurisdiction" INTEGER NULL,
    "RegulatoryComplianceLevel" TEXT NOT NULL DEFAULT '',
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "LastModified" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "AuditTrail" TEXT NOT NULL DEFAULT '',
    "IsLocked" BOOLEAN NOT NULL DEFAULT FALSE,
    "Currency" VARCHAR(10) NOT NULL DEFAULT 'EUR',
    "VaultName" VARCHAR(255) NOT NULL DEFAULT '',
    "PairedWallets" text[] NOT NULL DEFAULT '{}',
    "IssuedCards" text[] NOT NULL DEFAULT '{}',
    "KoreId" VARCHAR(34) NULL,
    CONSTRAINT "CK_Vault_Limits_Positive" CHECK ("WeeklyLimit" > 0 AND "DailyLimit" > 0 AND "PerTxLimit" > 0),
    CONSTRAINT "CK_Vault_Amount_Ceiling" CHECK ("WeeklyLimit" <= 100000000000 AND "DailyLimit" <= 20000000000)
);

CREATE TABLE IF NOT EXISTS "Identities" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "Username" VARCHAR(255) NOT NULL,
    "Email" VARCHAR(255) NOT NULL,
    "PasswordHash" BYTEA,
    "PasswordSalt" BYTEA,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "DisplayNumber" INTEGER NOT NULL DEFAULT 0,
    "KoreId" VARCHAR(34) NULL
);

CREATE TABLE IF NOT EXISTS "Values" (
    "Id" UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    "Key" VARCHAR(255) NOT NULL,
    "Value" TEXT NOT NULL,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS "Sequences" (
    "Type" VARCHAR(50) NOT NULL,
    "MonthYear" VARCHAR(10) NOT NULL,
    "CurrentValue" INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY ("Type", "MonthYear")
);

CREATE TABLE IF NOT EXISTS "BankAccountPairings" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "VaultId" VARCHAR(34) NOT NULL,
    "BankName" VARCHAR(255) NOT NULL,
    "AccountNumber" VARCHAR(255) NOT NULL,
    "AuthorizedSigners" text[] NOT NULL DEFAULT '{}',
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "EscrowEnabled" BOOLEAN NOT NULL DEFAULT FALSE,
    "LedgerSyncEnabled" BOOLEAN NOT NULL DEFAULT FALSE,
    "STPEnabled" BOOLEAN NOT NULL DEFAULT FALSE,
    "KoreId" VARCHAR(34) NULL,
    "VaultKoreId" VARCHAR(34) NULL,
    CONSTRAINT "FK_BankAccountPairings_Vaults" FOREIGN KEY ("VaultId") REFERENCES "Vaults"("Id"),
    CONSTRAINT "CK_Banking_Features_Valid" CHECK ("EscrowEnabled" IN (FALSE, TRUE) AND "LedgerSyncEnabled" IN (FALSE, TRUE) AND "STPEnabled" IN (FALSE, TRUE))
);

CREATE TABLE IF NOT EXISTS "KoreIdTypes" (
    "Id" UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    "TypeName" VARCHAR(255) NOT NULL,
    "Description" TEXT,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS "KoreTreasuries" (
    "Id" UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    "Name" VARCHAR(255) NOT NULL,
    "Balance" DECIMAL(18,2) NOT NULL DEFAULT 0,
    "Currency" VARCHAR(10) NOT NULL DEFAULT 'EUR',
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS "KoreNetworks" (
    "Id" UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    "NetworkName" VARCHAR(255) NOT NULL,
    "NetworkType" VARCHAR(100) NOT NULL,
    "IsActive" BOOLEAN NOT NULL DEFAULT TRUE,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS "KoreNetworkCurrents" (
    "Id" UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    "NetworkId" UUID NOT NULL,
    "CurrentValue" TEXT,
    "LastUpdated" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT "FK_KoreNetworkCurrents_KoreNetworks" FOREIGN KEY ("NetworkId") REFERENCES "KoreNetworks"("Id")
);

CREATE TABLE IF NOT EXISTS "KoreCurrencies" (
    "Id" UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    "CurrencyCode" VARCHAR(10) NOT NULL UNIQUE,
    "CurrencyName" VARCHAR(255) NOT NULL,
    "ExchangeRate" DECIMAL(18,6) NOT NULL DEFAULT 1.0,
    "IsActive" BOOLEAN NOT NULL DEFAULT TRUE,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS "StagedTransactions" (
    "Id" UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    "TransactionData" TEXT NOT NULL,
    "Status" INTEGER NOT NULL DEFAULT 0,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "ProcessedAt" TIMESTAMPTZ NULL
);

CREATE TABLE IF NOT EXISTS "KoreSequences" (
    "MonthYear" VARCHAR(10) NOT NULL,
    "CurrentType" VARCHAR(50) NOT NULL,
    "Treasury" VARCHAR(255) NOT NULL,
    "Network" VARCHAR(255) NOT NULL,
    "Currency" VARCHAR(10) NOT NULL,
    "CurrentValue" INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY ("MonthYear", "CurrentType", "Treasury", "Network", "Currency")
);

CREATE TABLE IF NOT EXISTS "KoreGuidRegistry" (
    "DisplayId" VARCHAR(34) PRIMARY KEY,
    "EntityType" VARCHAR(255) NOT NULL,
    "EntityId" UUID NOT NULL,
    "RegistryKey" VARCHAR(255) NOT NULL,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS "TreasuryPidCodes" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "Code" VARCHAR(50) NOT NULL,
    "Description" TEXT,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS "TreasuryRecipients" (
    "RecipientId" VARCHAR(50) PRIMARY KEY,
    "RecipientCode" VARCHAR(50) NOT NULL,
    "RecipientType" VARCHAR(100) NOT NULL,
    "Name" VARCHAR(200) NOT NULL,
    "ExternalReference" VARCHAR(200) NOT NULL,
    "Provider" VARCHAR(100) NULL,
    "AccountIdentifier" VARCHAR(200) NULL,
    "Notes" VARCHAR(1000) NULL,
    "KycStatus" VARCHAR(50) NOT NULL DEFAULT 'pending',
    "Status" VARCHAR(50) NOT NULL DEFAULT 'active',
    "Metadata" TEXT NULL,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMPTZ NULL,
    "CreatedBy" VARCHAR(100) NULL
);

CREATE TABLE IF NOT EXISTS "TreasuryReservations" (
    "ReservationId" VARCHAR(50) PRIMARY KEY,
    "VaultId" VARCHAR(50) NOT NULL,
    "Amount" DECIMAL(18,2) NOT NULL,
    "Currency" VARCHAR(10) NOT NULL,
    "Status" VARCHAR(50) NOT NULL DEFAULT 'pending',
    "Purpose" VARCHAR(200) NOT NULL,
    "Reference" VARCHAR(100) NULL,
    "Metadata" TEXT NULL,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "ReservedAt" TIMESTAMPTZ NULL,
    "CompletedAt" TIMESTAMPTZ NULL,
    "InitiatedBy" VARCHAR(100) NULL
);

CREATE TABLE IF NOT EXISTS "TreasuryTransfers" (
    "TransferId" VARCHAR(50) PRIMARY KEY,
    "FromVaultId" VARCHAR(50) NOT NULL,
    "ToRecipientCode" VARCHAR(50) NOT NULL,
    "ReservationId" VARCHAR(50) NULL,
    "Amount" DECIMAL(18,2) NOT NULL,
    "Currency" VARCHAR(10) NOT NULL,
    "TransferType" VARCHAR(50) NOT NULL,
    "Status" VARCHAR(50) NOT NULL DEFAULT 'processing',
    "Provider" VARCHAR(100) NULL,
    "Method" VARCHAR(100) NULL,
    "DestinationDetails" TEXT NULL,
    "Metadata" TEXT NULL,
    "ProviderReference" VARCHAR(200) NULL,
    "ErrorMessage" VARCHAR(1000) NULL,
    "WebhookUrl" VARCHAR(200) NULL,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "CompletedAt" TIMESTAMPTZ NULL,
    "InitiatedBy" VARCHAR(100) NULL
);

CREATE INDEX IF NOT EXISTS "IX_Vaults_KoreId" ON "Vaults"("KoreId");
CREATE INDEX IF NOT EXISTS "IX_BankAccountPairings_KoreId" ON "BankAccountPairings"("KoreId");
CREATE INDEX IF NOT EXISTS "IX_BankAccountPairings_VaultKoreId" ON "BankAccountPairings"("VaultKoreId");
CREATE INDEX IF NOT EXISTS "IX_Identities_KoreId" ON "Identities"("KoreId");
CREATE INDEX IF NOT EXISTS "IX_BankAccountPairings_VaultId" ON "BankAccountPairings"("VaultId");
CREATE INDEX IF NOT EXISTS "IX_ULLSnapshots_Timestamp" ON "ULLSnapshots"("Timestamp");
CREATE INDEX IF NOT EXISTS "IX_TreasuryRecipients_RecipientCode" ON "TreasuryRecipients"("RecipientCode");
CREATE INDEX IF NOT EXISTS "IX_TreasuryRecipients_ExternalReference" ON "TreasuryRecipients"("ExternalReference");
CREATE INDEX IF NOT EXISTS "IX_TreasuryReservations_VaultId" ON "TreasuryReservations"("VaultId");
CREATE INDEX IF NOT EXISTS "IX_TreasuryReservations_Status" ON "TreasuryReservations"("Status");
CREATE INDEX IF NOT EXISTS "IX_TreasuryTransfers_ReservationId" ON "TreasuryTransfers"("ReservationId");
CREATE INDEX IF NOT EXISTS "IX_TreasuryTransfers_ToRecipientCode" ON "TreasuryTransfers"("ToRecipientCode");
CREATE INDEX IF NOT EXISTS "IX_TreasuryTransfers_Status" ON "TreasuryTransfers"("Status");

INSERT INTO "KoreCurrencies" ("CurrencyCode", "CurrencyName", "ExchangeRate", "IsActive")
VALUES 
    ('EUR', 'Euro', 1.0, TRUE),
    ('USD', 'US Dollar', 1.08, TRUE),
    ('ZAR', 'South African Rand', 20.15, TRUE),
    ('GBP', 'British Pound', 0.85, TRUE),
    ('USDT', 'Tether USD', 1.0, TRUE),
    ('BTC', 'Bitcoin', 45000.0, TRUE)
ON CONFLICT ("CurrencyCode") DO NOTHING;
