-- Migration: SeedDeutscheVaultDataPlane
-- correlationId: SOV-SEED-DEUTSCHE-VAULT-20260521
-- Ensures Deutsche treasury/USDT vaults exist for fabric-data GetAggregatedVaultBalance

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
    'KORE-USDT-VAULT-20B-DEUTSCHE', 'deutsche-bank-treasury', 20000000000.0, '',
    1, 0, FALSE, 2, '{}', 10000000000.0, 2000000000.0, 800000000.0,
    '', 'TIER_A', TRUE, TRUE, TRUE, 'Deutsche Bank AG / KoreNet Custody',
    ARRAY['KORE-PAIR-KRAKEN-DEUTSCHE-001','KRAKEN-WALLET-VAULT-PAIRING-001','DEUTSCHE_BANK','RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001','SOV-SEED-DEUTSCHE-VAULT-20260521']::text[], NOW(), NOW(),
    FALSE, 'USDT', 'Deutsche Bank Treasury Vault (USDT 20B)',
    ARRAY['KRAKEN-INST-WALLET','0x365a49ce18f1aea1e883c8b50695589211055787']::text[],
    '{}'
),
(
    'DEUTSCHE-TREASURY-VAULT-40B', 'deutsche-bank-treasury', 40000000000.0, '',
    1, 0, FALSE, 2, '{}', 20000000000.0, 4000000000.0, 1600000000.0,
    '', 'TIER_A', TRUE, TRUE, TRUE, 'Deutsche Bank AG / KoreNet Custody',
    ARRAY['DEUTSCHE-40B-EUR-POOL','liquidity_pool','SOV-SEED-DEUTSCHE-VAULT-20260521']::text[], NOW(), NOW(),
    FALSE, 'EUR', 'Deutsche Bank 40B EUR Treasury Vault', '{}', '{}'
),
(
    'deutsche-bank-institutional-vault', 'deutsche-bank-institutional', 40000000000.0, '',
    2, 0, FALSE, 2, '{}', 20000000000.0, 4000000000.0, 1600000000.0,
    '', 'TIER_A', TRUE, TRUE, TRUE, 'Deutsche Bank AG / KoreNet Custody',
    ARRAY['INSTITUTIONAL_RESERVE','DEUTDEFF','SOV-SEED-DEUTSCHE-VAULT-20260521']::text[], NOW(), NOW(),
    FALSE, 'EUR', 'Deutsche Bank Institutional Vault', '{}', '{}'
),
(
    'KORE-USDT-DB-B82B8226', 'deutsche-bank-kore-usdt', 166000000000.0, '',
    1, 0, FALSE, 2, '{}', 83000000000.0, 16600000000.0, 6640000000.0,
    '', 'TIER_A', TRUE, TRUE, TRUE, 'Deutsche Bank AG / KoreNet Custody',
    ARRAY['Kore_USDT','DEUTSCHE_BANK','SOV-SEED-DEUTSCHE-VAULT-20260521']::text[], NOW(), NOW(),
    FALSE, 'USDT', 'Deutsche Bank Kore_USDT Vault', '{}', '{}'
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
    'KORE-USDT-VAULT-20B-DEUTSCHE',
    'DEUTSCHE-TREASURY-VAULT-40B',
    'deutsche-bank-institutional-vault',
    'KORE-USDT-DB-B82B8226'
)
ON CONFLICT ("VaultId") DO UPDATE SET
    "AvailableBalance" = EXCLUDED."AvailableBalance",
    "Currency" = EXCLUDED."Currency",
    "UpdatedAt" = EXCLUDED."UpdatedAt";

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260521000002_SeedDeutscheVaultDataPlane', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
