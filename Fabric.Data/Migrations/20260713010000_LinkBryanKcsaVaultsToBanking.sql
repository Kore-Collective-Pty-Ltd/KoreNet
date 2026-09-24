-- Migration: LinkBryanKcsaVaultsToBanking
-- Created: 2026-07-13
-- Description: Link the KCSA sovereign vaults to bryan@korenet.cloud for
--              banking.korenet.cloud (linked_bank_accounts BFF).
--
-- Scope: ADDITIVE banking-BFF linkage only. This migration does NOT reassign
--        vault ownership (Vaults.OwnerId is left untouched) and does NOT assert
--        balances — available/pending are 0.00 and is_reconciled = FALSE so the
--        vault service reconciles the real figures downstream. Idempotent via
--        ON CONFLICT (id).
--
-- Canonical KCSA vaults linked:
--   550e8400-e29b-41d4-a716-446655440000 — KCSA Sovereign Treasury Vault
--   kcsa_vault                            — KCSA Institutional Vault

INSERT INTO linked_bank_accounts (
    id, vault_id, kore_id, role, account_name, bank_name, swift_code,
    account_number, currency, jurisdiction, available_balance, pending_balance,
    is_reconciled, linked_at, linked_by
)
VALUES
(
    'lba-bryan-kcsa-treasury',
    '550e8400-e29b-41d4-a716-446655440000',
    'bryan@korenet.cloud',
    'kcsa_vault',
    'KCSA Sovereign Treasury Vault',
    'KCSA',
    'KORECSA',
    '****5440000',
    'ZAR',
    'ZA',
    0.00,
    0.00,
    FALSE,
    NOW() AT TIME ZONE 'utc',
    'bryan@korenet.cloud'
),
(
    'lba-bryan-kcsa-institutional',
    'kcsa_vault',
    'bryan@korenet.cloud',
    'kcsa_vault',
    'KCSA Institutional Vault',
    'KCSA',
    'KORECSA',
    'kcsa_vault',
    'EUR',
    'GLOBAL',
    0.00,
    0.00,
    FALSE,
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
    is_reconciled = EXCLUDED.is_reconciled,
    linked_at = EXCLUDED.linked_at,
    linked_by = EXCLUDED.linked_by;

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260713010000_LinkBryanKcsaVaultsToBanking', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
