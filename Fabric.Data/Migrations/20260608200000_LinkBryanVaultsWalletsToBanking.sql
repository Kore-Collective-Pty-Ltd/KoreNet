-- Link Bryan Maiden personal vault, KoreSafe wallet, payment mirrors, and institutional wallet
-- to bryan@korenet.cloud for banking.korenet.cloud (linked_bank_accounts BFF).

-- Bind sovereign vault ownership to Bryan's KoreNet identity.
UPDATE "Vaults"
SET "OwnerId" = 'bryan@korenet.cloud',
    "LastModified" = NOW()
WHERE "Id" IN (
    'KORE-VLT-INFINITY-F41C8DB1',
    'KORE-VLT-014A80F7-0E87'
)
  AND COALESCE("OwnerId", '') = '';

-- KoreSafe + payment mirror + institutional crypto wallet records (idempotent).
INSERT INTO crypto_wallets (
    id, wallet_id, user_id, wallet_name, wallet_type, chain_id, address,
    supported_networks, status, is_active, vault_id, metadata, created_at, updated_at
)
VALUES
(
    'a1b2c3d4-e5f6-4789-a012-000000000001',
    'KORESAFE-WALLET-BRYAN-MAIDEN',
    'bryan@korenet.cloud',
    'Bryan Maiden KoreSafe Wallet',
    'koresafe_wallet',
    '7777',
    'koresafe://bryan-maiden-primary-wallet',
    'KORECHAIN,ETH,TRON,BTC',
    'active',
    TRUE,
    'KORE-VLT-INFINITY-F41C8DB1',
    '{"linkSource":"banking-portal","pairedVault":"KORE-VLT-INFINITY-F41C8DB1"}',
    NOW() AT TIME ZONE 'utc',
    NOW() AT TIME ZONE 'utc'
),
(
    'a1b2c3d4-e5f6-4789-a012-000000000002',
    'KPM-WALLET-BRYAN-MAIDEN',
    'bryan@korenet.cloud',
    'Bryan Maiden KorePaymentMirror Wallet',
    'payment_mirror',
    '7777',
    'kpm://bryan-maiden-korestable-mirror',
    'KORECHAIN',
    'active',
    TRUE,
    'KORE-VLT-INFINITY-F41C8DB1',
    '{"linkSource":"banking-portal","rail":"KoreStable","pairedVault":"KORE-VLT-INFINITY-F41C8DB1"}',
    NOW() AT TIME ZONE 'utc',
    NOW() AT TIME ZONE 'utc'
),
(
    'a1b2c3d4-e5f6-4789-a012-000000000003',
    'INST-WALLET-BRYAN-MAIDEN',
    'bryan@korenet.cloud',
    'Bryan Maiden Institutional Wallet',
    'institutional_wallet',
    '1',
    '0x742d35cc6634c0532925a3b844bc9e7595f5be21',
    'ERC20,ETH',
    'active',
    TRUE,
    'KORE-VLT-INFINITY-F41C8DB1',
    '{"linkSource":"TreasuryWhitelistedWallets","label":"Production Treasury Withdrawal Wallet"}',
    NOW() AT TIME ZONE 'utc',
    NOW() AT TIME ZONE 'utc'
)
ON CONFLICT (wallet_id) DO UPDATE SET
    user_id = EXCLUDED.user_id,
    wallet_name = EXCLUDED.wallet_name,
    wallet_type = EXCLUDED.wallet_type,
    address = EXCLUDED.address,
    vault_id = EXCLUDED.vault_id,
    metadata = EXCLUDED.metadata,
    is_active = EXCLUDED.is_active,
    updated_at = EXCLUDED.updated_at;

INSERT INTO linked_bank_accounts (
    id, vault_id, kore_id, role, account_name, bank_name, swift_code,
    account_number, currency, jurisdiction, available_balance, pending_balance,
    is_reconciled, linked_at, linked_by
)
VALUES
(
    'lba-bryan-personal-vault',
    'KORE-VLT-INFINITY-F41C8DB1',
    'bryan@korenet.cloud',
    'personal_vault',
    'Bryan Maiden Personal Vault',
    'KoreVault',
    'KOREVLT',
    '****F41C',
    'ZAR',
    'ZA',
    509000000.00,
    0.00,
    TRUE,
    NOW() AT TIME ZONE 'utc',
    'bryan@korenet.cloud'
),
(
    'lba-bryan-koresafe-wallet',
    'KORE-VLT-INFINITY-F41C8DB1',
    'bryan@korenet.cloud',
    'koresafe_wallet',
    'Bryan Maiden KoreSafe Wallet',
    'KoreSafe',
    'KORESAFE',
    'koresafe://bryan-maiden-primary-wallet',
    'USD',
    'GLOBAL',
    0.00,
    0.00,
    TRUE,
    NOW() AT TIME ZONE 'utc',
    'bryan@korenet.cloud'
),
(
    'lba-bryan-payment-mirror',
    'KORE-VLT-INFINITY-F41C8DB1',
    'bryan@korenet.cloud',
    'payment_mirror',
    'Bryan Maiden KorePaymentMirror',
    'KorePaymentMirror',
    'KOREPM',
    'kpm://bryan-maiden-korestable-mirror',
    'USD',
    'GLOBAL',
    0.00,
    0.00,
    TRUE,
    NOW() AT TIME ZONE 'utc',
    'bryan@korenet.cloud'
),
(
    'lba-bryan-payroll-mirror',
    'KORE-VLT-INFINITY-F41C8DB1',
    'bryan@korenet.cloud',
    'payment_mirror',
    'KoreSafe Payroll Mirror Wallet',
    'KoreSafe',
    'KORESAFE',
    'koresafe://payroll-mirror-bryan-maiden',
    'ZAR',
    'ZA',
    0.00,
    0.00,
    TRUE,
    NOW() AT TIME ZONE 'utc',
    'bryan@korenet.cloud'
),
(
    'lba-bryan-institutional-wallet',
    'KORE-VLT-INFINITY-F41C8DB1',
    'bryan@korenet.cloud',
    'institutional_wallet',
    'Bryan Maiden Institutional Wallet',
    'KoreNet Treasury',
    'KORENET',
    '0x742d35cc6634c0532925a3b844bc9e7595f5be21',
    'USDT',
    'GLOBAL',
    0.00,
    0.00,
    TRUE,
    NOW() AT TIME ZONE 'utc',
    'bryan@korenet.cloud'
)
ON CONFLICT (id) DO UPDATE SET
    vault_id = EXCLUDED.vault_id,
    kore_id = EXCLUDED.kore_id,
    role = EXCLUDED.role,
    account_name = EXCLUDED.account_name,
    bank_name = EXCLUDED.bank_name,
    swift_code = EXCLUDED.swift_code,
    account_number = EXCLUDED.account_number,
    currency = EXCLUDED.currency,
    jurisdiction = EXCLUDED.jurisdiction,
    available_balance = EXCLUDED.available_balance,
    pending_balance = EXCLUDED.pending_balance,
    is_reconciled = EXCLUDED.is_reconciled,
    linked_at = EXCLUDED.linked_at,
    linked_by = EXCLUDED.linked_by;

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260608200000_LinkBryanVaultsWalletsToBanking', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
