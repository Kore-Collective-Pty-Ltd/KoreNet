-- Migration: LinkBryanKmaUmaToBanking
-- Created: 2026-07-13
-- Description: Link Bryan Maiden's Kore Managed Account (KMA) and Universal Money
--              Address (UMA) to bryan@korenet.cloud for banking.korenet.cloud
--              (linked_bank_accounts BFF). The institutional wallet is already
--              linked by 20260608200000_LinkBryanVaultsWalletsToBanking; this
--              migration only adds the two missing KMA + UMA account rows.
--
-- Idempotent: ON CONFLICT (id) refreshes the row. Both accounts are pinned to
-- the same sovereign vault (KORE-VLT-INFINITY-F41C8DB1) that already anchors
-- Bryan's KoreSafe wallet, payment mirrors, and institutional wallet.

INSERT INTO linked_bank_accounts (
    id, vault_id, kore_id, role, account_name, bank_name, swift_code,
    account_number, currency, jurisdiction, available_balance, pending_balance,
    is_reconciled, linked_at, linked_by
)
VALUES
(
    'lba-bryan-kma',
    'KORE-VLT-INFINITY-F41C8DB1',
    'bryan@korenet.cloud',
    'kma',
    'Bryan Maiden Kore Managed Account',
    'KMA',
    'KOREKMA',
    '$bryan.maiden@kma.korenet.cloud',
    'USD',
    'GLOBAL',
    0.00,
    0.00,
    TRUE,
    NOW() AT TIME ZONE 'utc',
    'bryan@korenet.cloud'
),
(
    'lba-bryan-uma',
    'KORE-VLT-INFINITY-F41C8DB1',
    'bryan@korenet.cloud',
    'uma',
    'Bryan Maiden Universal Money Address',
    'UMA',
    'KOREUMA',
    '$bryan.maiden@uma.korenet.cloud',
    'USD',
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
VALUES ('20260713000000_LinkBryanKmaUmaToBanking', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
