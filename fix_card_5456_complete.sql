
INSERT INTO "Vaults" (
    "Id", "Balance", "EncryptedOwnerId", "VaultType", "IsPayLockXVault",
    "MultiSigThreshold", "AuthorizedSigners", "WeeklyLimit", "DailyLimit",
    "PerTxLimit", "CallableInsuranceBondId", "RegulatoryComplianceLevel",
    "CreatedAt", "LastModified", "AuditTrail", "IsLocked", "Currency",
    "VaultName", "PairedWallets", "IssuedCards", "KoreId"
)
VALUES (
    '1560706447',
    0,
    'bryan@korenet.cloud',
    0,
    false,
    1,
    'BW Maiden,General Benjii',
    100000000.00,
    20000000.00,
    5000000.00,
    '',
    'SARB',
    NOW(),
    NOW(),
    'Created for Capitec card 5456 pairing',
    false,
    'ZAR',
    'Capitec Vault 1560706447',
    '',
    '',
    'VAULT1560706447'
)
ON CONFLICT ("Id") DO NOTHING;

INSERT INTO "BankAccountPairings" 
("Id", "VaultId", "BankName", "AccountNumber", "AuthorizedSigners", 
 "CreatedAt", "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled", 
 "KoreId", "VaultKoreId")
VALUES (
    'PAIR' || EXTRACT(EPOCH FROM NOW())::BIGINT || '001',
    '1560706447',
    'Capitec Bank Limited',
    '1053597150',
    ARRAY['BW Maiden', 'General Benjii'],
    NOW(),
    true,
    true,
    true,
    'KORE' || EXTRACT(EPOCH FROM NOW())::BIGINT || '001',
    'VAULT1560706447'
)
ON CONFLICT ("Id") DO NOTHING;

INSERT INTO "BankAccountPairings" 
("Id", "VaultId", "BankName", "AccountNumber", "AuthorizedSigners", 
 "CreatedAt", "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled", 
 "KoreId", "VaultKoreId")
VALUES (
    'PAIR' || EXTRACT(EPOCH FROM NOW())::BIGINT || '002',
    '1560706447',
    'Capitec Bank Limited',
    '1560706447',
    ARRAY['BW Maiden', 'General Benjii'],
    NOW(),
    true,
    true,
    true,
    'KORE' || EXTRACT(EPOCH FROM NOW())::BIGINT || '002',
    'VAULT1560706447'
)
ON CONFLICT ("Id") DO NOTHING;

SELECT 'VAULT CREATED:' as status, "Id", "KoreId", "VaultType", "VaultName", "Currency"
FROM "Vaults" 
WHERE "Id" = '1560706447';

SELECT 'PAIRINGS CREATED:' as status, "Id", "VaultId", "AccountNumber", "KoreId"
FROM "BankAccountPairings"
WHERE "VaultId" = '1560706447'
ORDER BY "AccountNumber";
