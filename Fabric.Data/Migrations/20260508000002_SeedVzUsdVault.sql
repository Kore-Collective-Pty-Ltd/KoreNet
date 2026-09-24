-- Migration: SeedVzUsdVault
-- Created: 2026-05-08
-- Description: Ensures VZ-USD-VAULT exists in Vaults + VaultBalances (PrepareReservation hot path)
-- Depends on: 20260507000001_VaultReservationV2

INSERT INTO "Vaults" (
    "Id", "OwnerId", "Balance", "EncryptedOwnerId",
    "VaultType", "OrganizationType", "IsPayLockXVault",
    "MultiSigThreshold", "AuthorizedSigners",
    "WeeklyLimit", "DailyLimit", "PerTxLimit",
    "CallableInsuranceBondId", "RegulatoryComplianceLevel",
    "EnableInfinityFeatures", "EnableDrawdownManagement",
    "EnableImmediateSettlement", "Custodian",
    "IntegrationTags", "CreatedAt", "LastModified",
    "IsLocked", "Currency", "VaultName",
    "PairedWallets", "IssuedCards"
)
VALUES (
    'VZ-USD-VAULT', 'vector-zulu', 50000000000.0, '',
    1, 0, FALSE,
    1, '{}',
    1000000, 200000, 100000,
    '', '',
    FALSE, FALSE,
    FALSE, '',
    '{}', NOW(), NOW(),
    FALSE, 'USD', 'Vector Zulu USD Vault',
    '{}', '{}'
)
ON CONFLICT ("Id") DO NOTHING;

INSERT INTO "VaultBalances" ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
SELECT "Id",
       "Currency",
       GREATEST(CAST("Balance" AS numeric(18,2)), 0),
       0,
       NOW()
FROM "Vaults"
WHERE "Id" = 'VZ-USD-VAULT'
ON CONFLICT ("VaultId") DO NOTHING;

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260508000002_SeedVzUsdVault', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
