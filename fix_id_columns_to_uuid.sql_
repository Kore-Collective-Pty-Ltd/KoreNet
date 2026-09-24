-- Drop tables with INTEGER Id columns and recreate with UUID
DROP TABLE IF EXISTS "BankAccountPairings" CASCADE;
DROP TABLE IF EXISTS "Identities" CASCADE;
DROP TABLE IF EXISTS "ULLSnapshots" CASCADE;
DROP TABLE IF EXISTS "Vaults" CASCADE;

-- Recreate tables with UUID Id columns
CREATE TABLE "ULLSnapshots" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "Timestamp" TIMESTAMPTZ NOT NULL,
    "ULLValue" NUMERIC(38,18) NOT NULL,
    "AggregatedVolume" NUMERIC(38,18) NOT NULL,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT "CK_ULLSnapshots_ULLValue" CHECK ("ULLValue" >= 0 AND "ULLValue" <= 999999999999999999.999999999999999999),
    CONSTRAINT "CK_ULLSnapshots_AggregatedVolume" CHECK ("AggregatedVolume" >= 0)
);

CREATE INDEX "IX_ULLSnapshots_Timestamp" ON "ULLSnapshots" ("Timestamp");

CREATE TABLE "Vaults" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "VaultKoreId" VARCHAR(50) NOT NULL UNIQUE,
    "VaultName" VARCHAR(200) NOT NULL,
    "Currency" VARCHAR(10) NOT NULL,
    "Amount" NUMERIC(38,18) NOT NULL,
    "IsActive" BOOLEAN NOT NULL DEFAULT TRUE,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "KoreId" VARCHAR(34) NULL,
    CONSTRAINT "CK_Vaults_Amount" CHECK ("Amount" >= 0 AND "Amount" <= 999999999999999999.999999999999999999)
);

CREATE INDEX "IX_Vaults_VaultKoreId" ON "Vaults" ("VaultKoreId");
CREATE INDEX "IX_Vaults_Currency" ON "Vaults" ("Currency");
CREATE INDEX "IX_Vaults_KoreId" ON "Vaults" ("KoreId");

CREATE TABLE "Identities" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "IdentityKoreId" VARCHAR(50) NOT NULL UNIQUE,
    "IdentityType" VARCHAR(50) NOT NULL,
    "EntityName" VARCHAR(200) NOT NULL,
    "CountryCode" VARCHAR(10) NULL,
    "IsActive" BOOLEAN NOT NULL DEFAULT TRUE,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "KoreId" VARCHAR(34) NULL
);

CREATE INDEX "IX_Identities_IdentityKoreId" ON "Identities" ("IdentityKoreId");
CREATE INDEX "IX_Identities_IdentityType" ON "Identities" ("IdentityType");
CREATE INDEX "IX_Identities_KoreId" ON "Identities" ("KoreId");

CREATE TABLE "BankAccountPairings" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "VaultId" UUID NOT NULL REFERENCES "Vaults"("Id") ON DELETE CASCADE,
    "IdentityId" UUID NOT NULL REFERENCES "Identities"("Id") ON DELETE CASCADE,
    "BankName" VARCHAR(200) NOT NULL,
    "AccountNumber" VARCHAR(100) NOT NULL,
    "Swift" VARCHAR(20) NULL,
    "Iban" VARCHAR(50) NULL,
    "RoutingNumber" VARCHAR(50) NULL,
    "IsPrimary" BOOLEAN NOT NULL DEFAULT FALSE,
    "IsActive" BOOLEAN NOT NULL DEFAULT TRUE,
    "BankingFeatureFlags" INTEGER NOT NULL DEFAULT 0,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "KoreId" VARCHAR(34) NULL,
    "VaultKoreId" VARCHAR(34) NULL,
    CONSTRAINT "CK_BankAccountPairings_BankingFeatureFlags" CHECK ("BankingFeatureFlags" >= 0 AND "BankingFeatureFlags" <= 2147483647)
);

CREATE INDEX "IX_BankAccountPairings_VaultId" ON "BankAccountPairings" ("VaultId");
CREATE INDEX "IX_BankAccountPairings_IdentityId" ON "BankAccountPairings" ("IdentityId");
CREATE INDEX "IX_BankAccountPairings_AccountNumber" ON "BankAccountPairings" ("AccountNumber");
CREATE INDEX "IX_BankAccountPairings_KoreId" ON "BankAccountPairings" ("KoreId");
CREATE INDEX "IX_BankAccountPairings_VaultKoreId" ON "BankAccountPairings" ("VaultKoreId");

PRINT 'Schema migration completed: Id columns updated to UUID';
