"""Entities schema — KoreID-anchored persistence for accounts, internet
banking profiles, vault pairings, and credit lines.

Mirrors the DDL in
``Fabric.Data/Migrations/20260523000001_AddEntitiesSchema.sql`` so the
Python orchestrator and the .NET ``KoreNet.Data.Migrator`` converge on
the same physical schema in the ``korenet_entities`` Azure PostgreSQL
flexible-server database.

Source of truth for the runtime ORM-style ``_InMemoryStore`` fallback:
``korenet_infrastructure/persistence/pg_database.py`` ``_ENTITIES_SCHEMA``.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260523000001_AddEntitiesSchema"
DOWN_REVISION: Optional[str] = "20260523000000_BootstrapMigrationHistory"
DEPENDS_ON: Tuple[str, ...] = (DOWN_REVISION,)
TARGET_DATABASE: str = "entities"
DESCRIPTION: str = (
    "Create the entities schema (entity_profiles, entity_accounts, "
    "internet_banking_profiles, internet_banking_account_bindings, "
    "vault_pairings, credit_lines) on the korenet_entities database."
)


def up() -> List[str]:
    return [
        """
        CREATE TABLE IF NOT EXISTS entity_profiles (
            kore_id            TEXT PRIMARY KEY,
            entity_type        TEXT NOT NULL DEFAULT 'INDIVIDUAL',
            full_name          TEXT NOT NULL,
            organisation_name  TEXT DEFAULT '',
            email              TEXT DEFAULT '',
            country            TEXT DEFAULT '',
            region             TEXT DEFAULT '',
            status             TEXT NOT NULL DEFAULT 'ACTIVE',
            kyc_status         TEXT NOT NULL DEFAULT 'VERIFIED',
            lick_signature     TEXT DEFAULT '',
            created_at         TEXT NOT NULL,
            updated_at         TEXT DEFAULT '',
            data               JSONB
        )
        """.strip(),
        "CREATE INDEX IF NOT EXISTS idx_entity_profiles_country ON entity_profiles (country)",
        "CREATE INDEX IF NOT EXISTS idx_entity_profiles_email ON entity_profiles (email)",
        "CREATE INDEX IF NOT EXISTS idx_entity_profiles_status ON entity_profiles (status)",
        """
        CREATE TABLE IF NOT EXISTS entity_accounts (
            account_id         TEXT PRIMARY KEY,
            kore_id            TEXT NOT NULL,
            bank_bic           TEXT NOT NULL,
            bank_name          TEXT NOT NULL,
            account_number     TEXT NOT NULL,
            account_holder     TEXT NOT NULL,
            account_type       TEXT NOT NULL DEFAULT 'CURRENT',
            currency           TEXT NOT NULL DEFAULT 'USD',
            country            TEXT NOT NULL DEFAULT '',
            branch_code        TEXT DEFAULT '',
            iban               TEXT DEFAULT '',
            routing_number     TEXT DEFAULT '',
            swift_address      TEXT DEFAULT '',
            capacity           TEXT NOT NULL DEFAULT 'INDIVIDUAL',
            company_name       TEXT DEFAULT '',
            rails              JSONB,
            regulators         JSONB,
            tier               TEXT DEFAULT 'TIER_1',
            jurisdiction       TEXT DEFAULT '',
            status             TEXT NOT NULL DEFAULT 'ACTIVE',
            opened_at          TEXT NOT NULL,
            updated_at         TEXT DEFAULT '',
            lick_signature     TEXT DEFAULT '',
            data               JSONB,
            UNIQUE (bank_bic, account_number)
        )
        """.strip(),
        "CREATE INDEX IF NOT EXISTS idx_entity_accounts_kore_id ON entity_accounts (kore_id)",
        "CREATE INDEX IF NOT EXISTS idx_entity_accounts_bank_bic ON entity_accounts (bank_bic)",
        "CREATE INDEX IF NOT EXISTS idx_entity_accounts_country ON entity_accounts (country)",
        "CREATE INDEX IF NOT EXISTS idx_entity_accounts_status ON entity_accounts (status)",
        """
        CREATE TABLE IF NOT EXISTS internet_banking_profiles (
            profile_id         TEXT PRIMARY KEY,
            kore_id            TEXT NOT NULL,
            bank_bic           TEXT NOT NULL,
            bank_name          TEXT NOT NULL,
            profile_type       TEXT NOT NULL DEFAULT 'PERSONAL',
            username           TEXT NOT NULL,
            display_name       TEXT NOT NULL,
            portal_url         TEXT DEFAULT '',
            mfa_enrolled       BOOLEAN DEFAULT TRUE,
            status             TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at         TEXT NOT NULL,
            updated_at         TEXT DEFAULT '',
            lick_signature     TEXT DEFAULT '',
            data               JSONB,
            UNIQUE (bank_bic, username)
        )
        """.strip(),
        "CREATE INDEX IF NOT EXISTS idx_ib_profiles_kore_id ON internet_banking_profiles (kore_id)",
        "CREATE INDEX IF NOT EXISTS idx_ib_profiles_bank_bic ON internet_banking_profiles (bank_bic)",
        "CREATE INDEX IF NOT EXISTS idx_ib_profiles_profile_type ON internet_banking_profiles (profile_type)",
        """
        CREATE TABLE IF NOT EXISTS internet_banking_account_bindings (
            binding_id         TEXT PRIMARY KEY,
            profile_id         TEXT NOT NULL,
            account_id         TEXT NOT NULL,
            kore_id            TEXT NOT NULL,
            role               TEXT NOT NULL DEFAULT 'OWNER',
            bound_at           TEXT NOT NULL,
            lick_signature     TEXT DEFAULT '',
            UNIQUE (profile_id, account_id)
        )
        """.strip(),
        "CREATE INDEX IF NOT EXISTS idx_ib_bindings_profile_id ON internet_banking_account_bindings (profile_id)",
        "CREATE INDEX IF NOT EXISTS idx_ib_bindings_account_id ON internet_banking_account_bindings (account_id)",
        "CREATE INDEX IF NOT EXISTS idx_ib_bindings_kore_id ON internet_banking_account_bindings (kore_id)",
        """
        CREATE TABLE IF NOT EXISTS vault_pairings (
            pairing_id           TEXT PRIMARY KEY,
            vault_id             TEXT NOT NULL,
            account_id           TEXT NOT NULL,
            kore_id              TEXT NOT NULL,
            bank_bic             TEXT NOT NULL,
            pairing_type         TEXT NOT NULL DEFAULT 'NOSTRO',
            status               TEXT NOT NULL DEFAULT 'ACTIVE',
            multi_sig_threshold  INTEGER NOT NULL DEFAULT 1,
            authorised_signers   JSONB,
            paired_at            TEXT NOT NULL,
            lick_signature       TEXT DEFAULT '',
            data                 JSONB,
            UNIQUE (vault_id, account_id)
        )
        """.strip(),
        "CREATE INDEX IF NOT EXISTS idx_vault_pairings_vault_id ON vault_pairings (vault_id)",
        "CREATE INDEX IF NOT EXISTS idx_vault_pairings_account_id ON vault_pairings (account_id)",
        "CREATE INDEX IF NOT EXISTS idx_vault_pairings_kore_id ON vault_pairings (kore_id)",
        """
        CREATE TABLE IF NOT EXISTS credit_lines (
            credit_line_id            TEXT PRIMARY KEY,
            account_id                TEXT NOT NULL,
            kore_id                   TEXT NOT NULL,
            bank_bic                  TEXT NOT NULL,
            counterparty_kore_id      TEXT DEFAULT '',
            counterparty_account_id   TEXT DEFAULT '',
            direction                 TEXT NOT NULL DEFAULT 'OUTBOUND',
            limit_amount              DOUBLE PRECISION NOT NULL,
            currency                  TEXT NOT NULL DEFAULT 'USD',
            utilisation               DOUBLE PRECISION NOT NULL DEFAULT 0.0,
            status                    TEXT NOT NULL DEFAULT 'ACTIVE',
            activated_at              TEXT NOT NULL,
            expires_at                TEXT DEFAULT '',
            lick_signature            TEXT DEFAULT '',
            data                      JSONB
        )
        """.strip(),
        "CREATE INDEX IF NOT EXISTS idx_credit_lines_account_id ON credit_lines (account_id)",
        "CREATE INDEX IF NOT EXISTS idx_credit_lines_kore_id ON credit_lines (kore_id)",
        "CREATE INDEX IF NOT EXISTS idx_credit_lines_counterparty_kore_id ON credit_lines (counterparty_kore_id)",
        "CREATE INDEX IF NOT EXISTS idx_credit_lines_status ON credit_lines (status)",
    ]


def down() -> List[str]:
    return [
        "DROP TABLE IF EXISTS credit_lines CASCADE",
        "DROP TABLE IF EXISTS vault_pairings CASCADE",
        "DROP TABLE IF EXISTS internet_banking_account_bindings CASCADE",
        "DROP TABLE IF EXISTS internet_banking_profiles CASCADE",
        "DROP TABLE IF EXISTS entity_accounts CASCADE",
        "DROP TABLE IF EXISTS entity_profiles CASCADE",
    ]
