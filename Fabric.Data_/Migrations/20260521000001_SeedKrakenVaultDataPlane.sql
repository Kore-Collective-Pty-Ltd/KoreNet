-- Migration: SeedKrakenVaultDataPlane
-- correlationId: SOV-HEAL-VAULT-DATA-20260521
-- Ensures Kraken treasury/crypto/exchange vaults exist for fabric-data GetAggregatedVaultBalance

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
VALUES
(
    'KRAKEN-TREASURY-VAULT-20B', 'kraken-treasury', 20000000000.0, '',
    1, 0, FALSE, 2, '{}', 10000000000.0, 2000000000.0, 800000000.0,
    '', 'TIER_A', TRUE, TRUE, TRUE, 'Kraken / KoreNet Custody',
    ARRAY['KRAKEN-20B-USD-POOL','liquidity_pool','SOV-HEAL-VAULT-DATA-20260521']::text[], NOW(), NOW(),
    FALSE, 'USD', 'Kraken 20B USD Treasury Vault', '{}', '{}'
),
(
    'KRAKEN-CRYPTO-SOVEREIGN-VAULT', 'kraken-crypto-sovereign', 20000000000.0, '',
    1, 0, FALSE, 2, '{}', 10000000000.0, 2000000000.0, 800000000.0,
    '', 'TIER_A', TRUE, TRUE, TRUE, 'Kraken / KoreNet Custody',
    ARRAY['KYC_GRANT_PACK','SOV-HEAL-VAULT-DATA-20260521']::text[], NOW(), NOW(),
    FALSE, 'USD', 'Kraken Crypto Sovereign Vault', '{}', '{}'
),
(
    'VAULT-EXCH-20260202014758-9942DF5B', 'kraken-exchange', 500000000.0, '',
    1, 0, FALSE, 2, '{}', 250000000.0, 50000000.0, 20000000.0,
    '', 'TIER_A', TRUE, TRUE, TRUE, 'Kraken / KoreNet Custody',
    ARRAY['KRAKEN-WALLET-VAULT-PAIRING-001','SOV-HEAL-VAULT-DATA-20260521']::text[], NOW(), NOW(),
    FALSE, 'USD', 'Kraken Exchange Vault',
    ARRAY['KRAKEN-INST-WALLET','0x26411491ddec84ae663decafe922200129055480','0x365a49ce18f1aea1e883c8b50695589211055787']::text[],
    '{}'
)
ON CONFLICT ("Id") DO UPDATE SET
    "VaultName" = EXCLUDED."VaultName",
    "Balance" = EXCLUDED."Balance",
    "Currency" = EXCLUDED."Currency",
    "OwnerId" = EXCLUDED."OwnerId",
    "PairedWallets" = EXCLUDED."PairedWallets",
    "IntegrationTags" = EXCLUDED."IntegrationTags",
    "LastModified" = NOW();

INSERT INTO "VaultBalances" ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
SELECT "Id", "Currency", GREATEST(CAST("Balance" AS numeric(18,2)), 0), 0, NOW()
FROM "Vaults"
WHERE "Id" IN (
    'KRAKEN-TREASURY-VAULT-20B',
    'KRAKEN-CRYPTO-SOVEREIGN-VAULT',
    'VAULT-EXCH-20260202014758-9942DF5B'
)
ON CONFLICT ("VaultId") DO UPDATE SET
    "AvailableBalance" = EXCLUDED."AvailableBalance",
    "Currency" = EXCLUDED."Currency",
    "UpdatedAt" = EXCLUDED."UpdatedAt";

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260521000001_SeedKrakenVaultDataPlane', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
