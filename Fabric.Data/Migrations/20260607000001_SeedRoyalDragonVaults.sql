-- Migration: SeedRoyalDragonVaults
-- Created: 2026-06-07
-- Description: Provisions 13 Royal Dragon Vaults for Eternal Dragon Kingdom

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
SELECT v.id, 'eternal-dragon-kingdom', 0, '',
    1, 0, FALSE,
    2, '{bryan-maiden,eternal-dragon-kingdom}',
    0, 0, 0,
    '', 'TIER_A',
    TRUE, TRUE, TRUE, 'Eternal Dragon Kingdom / KoreNet Custody',
    ARRAY['ROYAL-DRAGON-VAULT', 'eternal-dragon-kingdom', 'ROYAL-DRAGON-PROVISION-20260607'],
    NOW(), NOW(),
    FALSE, v.currency, v.name,
    '{}', '{}'
FROM (VALUES
    ('ROYAL-DRAGON-VAULT-I',   'USD',  'Royal Dragon Vault I - Liquidity'),
    ('ROYAL-DRAGON-VAULT-II',  'USD',  'Royal Dragon Vault II - Settlement'),
    ('ROYAL-DRAGON-VAULT-III', 'USD',  'Royal Dragon Vault III - ZNCD'),
    ('ROYAL-DRAGON-VAULT-IV',  'USD',  'Royal Dragon Vault IV - Corporate'),
    ('ROYAL-DRAGON-VAULT-V',   'USD',  'Royal Dragon Vault V - Sovereign Banks'),
    ('ROYAL-DRAGON-VAULT-VI',  'USD',  'Royal Dragon Vault VI - Bonds'),
    ('ROYAL-DRAGON-VAULT-VII', 'BTC',  'Royal Dragon Vault VII - Bunker BTC'),
    ('ROYAL-DRAGON-VAULT-VIII','ETH',  'Royal Dragon Vault VIII - Bunker ETH'),
    ('ROYAL-DRAGON-VAULT-IX',  'USDT', 'Royal Dragon Vault IX - Bunker Stable'),
    ('ROYAL-DRAGON-VAULT-X',   'USD',  'Royal Dragon Vault X - Escrow'),
    ('ROYAL-DRAGON-VAULT-XI',  'USD',  'Royal Dragon Vault XI - Insurance'),
    ('ROYAL-DRAGON-VAULT-XII', 'USD',  'Royal Dragon Vault XII - Proof / Attestation'),
    ('ROYAL-DRAGON-VAULT-XIII','USD',  'Royal Dragon Vault XIII - Contingency')
) AS v(id, currency, name)
ON CONFLICT ("Id") DO NOTHING;

INSERT INTO "VaultBalances" ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
SELECT "Id", "Currency", 0, 0, NOW()
FROM "Vaults"
WHERE "Id" LIKE 'ROYAL-DRAGON-VAULT-%'
ON CONFLICT ("VaultId") DO NOTHING;

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260607000001_SeedRoyalDragonVaults', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
