"""Entities schema — KoreID-anchored persistence for accounts, internet
banking profiles, vault pairings, and credit lines.

Mirrors the DDL in
``Fabric.Data/Migrations/20260523000001_AddEntitiesSchema.sql`` so the
Python orchestrator and the .NET ``KoreNet.Data.Migrator`` converge on
the same physical schema — now the ``entities`` schema inside the
consolidated ``KoreNetProd`` Azure SQL database (PostgreSQL retired;
each former logical database is a schema).

Source of truth for the runtime ORM-style ``_InMemoryStore`` fallback:
``korenet_infrastructure/persistence/sql_database.py`` entities tables.

Note on column widths: Azure SQL index/unique key columns cannot be
``NVARCHAR(MAX)`` and a composite key must fit in 900 bytes, so columns
that participate in PRIMARY KEY / UNIQUE / CREATE INDEX are bounded
NVARCHAR sizes instead of the PostgreSQL-era ``TEXT``.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260523000001_AddEntitiesSchema"
DOWN_REVISION: Optional[str] = "20260523000000_BootstrapMigrationHistory"
DEPENDS_ON: Tuple[str, ...] = (DOWN_REVISION,)
TARGET_DATABASE: str = "entities"
TARGET_SCHEMA: str = "entities"
DESCRIPTION: str = (
    "Create the entities schema (entity_profiles, entity_accounts, "
    "internet_banking_profiles, internet_banking_account_bindings, "
    "vault_pairings, credit_lines) in the entities schema of KoreNetProd."
)

SCHEMA = TARGET_SCHEMA


def up() -> List[str]:
    return [
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{SCHEMA}')
            EXEC(N'CREATE SCHEMA {SCHEMA}')
        """.strip(),
        f"""
        IF OBJECT_ID(N'{SCHEMA}.entity_profiles', 'U') IS NULL
        CREATE TABLE {SCHEMA}.entity_profiles (
            kore_id            NVARCHAR(450) PRIMARY KEY,
            entity_type        NVARCHAR(64) NOT NULL DEFAULT 'INDIVIDUAL',
            full_name          NVARCHAR(512) NOT NULL,
            organisation_name  NVARCHAR(512) DEFAULT '',
            email              NVARCHAR(256) DEFAULT '',
            country            NVARCHAR(128) DEFAULT '',
            region             NVARCHAR(128) DEFAULT '',
            status             NVARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            kyc_status         NVARCHAR(32) NOT NULL DEFAULT 'VERIFIED',
            lick_signature     NVARCHAR(MAX) DEFAULT '',
            created_at         NVARCHAR(64) NOT NULL,
            updated_at         NVARCHAR(64) DEFAULT '',
            data               NVARCHAR(MAX)
        )
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_entity_profiles_country'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.entity_profiles'))
        CREATE INDEX idx_entity_profiles_country ON {SCHEMA}.entity_profiles (country)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_entity_profiles_email'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.entity_profiles'))
        CREATE INDEX idx_entity_profiles_email ON {SCHEMA}.entity_profiles (email)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_entity_profiles_status'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.entity_profiles'))
        CREATE INDEX idx_entity_profiles_status ON {SCHEMA}.entity_profiles (status)
        """.strip(),
        f"""
        IF OBJECT_ID(N'{SCHEMA}.entity_accounts', 'U') IS NULL
        CREATE TABLE {SCHEMA}.entity_accounts (
            account_id         NVARCHAR(450) PRIMARY KEY,
            kore_id            NVARCHAR(450) NOT NULL,
            bank_bic           NVARCHAR(64) NOT NULL,
            bank_name          NVARCHAR(512) NOT NULL,
            account_number     NVARCHAR(200) NOT NULL,
            account_holder     NVARCHAR(512) NOT NULL,
            account_type       NVARCHAR(32) NOT NULL DEFAULT 'CURRENT',
            currency           NVARCHAR(16) NOT NULL DEFAULT 'USD',
            country            NVARCHAR(128) NOT NULL DEFAULT '',
            branch_code        NVARCHAR(64) DEFAULT '',
            iban               NVARCHAR(64) DEFAULT '',
            routing_number     NVARCHAR(64) DEFAULT '',
            swift_address      NVARCHAR(64) DEFAULT '',
            capacity           NVARCHAR(32) NOT NULL DEFAULT 'INDIVIDUAL',
            company_name       NVARCHAR(512) DEFAULT '',
            rails              NVARCHAR(MAX),
            regulators         NVARCHAR(MAX),
            tier               NVARCHAR(32) DEFAULT 'TIER_1',
            jurisdiction       NVARCHAR(128) DEFAULT '',
            status             NVARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            opened_at          NVARCHAR(64) NOT NULL,
            updated_at         NVARCHAR(64) DEFAULT '',
            lick_signature     NVARCHAR(MAX) DEFAULT '',
            data               NVARCHAR(MAX),
            UNIQUE (bank_bic, account_number)
        )
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_entity_accounts_kore_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.entity_accounts'))
        CREATE INDEX idx_entity_accounts_kore_id ON {SCHEMA}.entity_accounts (kore_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_entity_accounts_bank_bic'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.entity_accounts'))
        CREATE INDEX idx_entity_accounts_bank_bic ON {SCHEMA}.entity_accounts (bank_bic)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_entity_accounts_country'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.entity_accounts'))
        CREATE INDEX idx_entity_accounts_country ON {SCHEMA}.entity_accounts (country)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_entity_accounts_status'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.entity_accounts'))
        CREATE INDEX idx_entity_accounts_status ON {SCHEMA}.entity_accounts (status)
        """.strip(),
        f"""
        IF OBJECT_ID(N'{SCHEMA}.internet_banking_profiles', 'U') IS NULL
        CREATE TABLE {SCHEMA}.internet_banking_profiles (
            profile_id         NVARCHAR(450) PRIMARY KEY,
            kore_id            NVARCHAR(450) NOT NULL,
            bank_bic           NVARCHAR(64) NOT NULL,
            bank_name          NVARCHAR(512) NOT NULL,
            profile_type       NVARCHAR(32) NOT NULL DEFAULT 'PERSONAL',
            username           NVARCHAR(256) NOT NULL,
            display_name       NVARCHAR(512) NOT NULL,
            portal_url         NVARCHAR(1024) DEFAULT '',
            mfa_enrolled       BIT DEFAULT 1,
            status             NVARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            created_at         NVARCHAR(64) NOT NULL,
            updated_at         NVARCHAR(64) DEFAULT '',
            lick_signature     NVARCHAR(MAX) DEFAULT '',
            data               NVARCHAR(MAX),
            UNIQUE (bank_bic, username)
        )
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_ib_profiles_kore_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.internet_banking_profiles'))
        CREATE INDEX idx_ib_profiles_kore_id ON {SCHEMA}.internet_banking_profiles (kore_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_ib_profiles_bank_bic'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.internet_banking_profiles'))
        CREATE INDEX idx_ib_profiles_bank_bic ON {SCHEMA}.internet_banking_profiles (bank_bic)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_ib_profiles_profile_type'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.internet_banking_profiles'))
        CREATE INDEX idx_ib_profiles_profile_type ON {SCHEMA}.internet_banking_profiles (profile_type)
        """.strip(),
        f"""
        IF OBJECT_ID(N'{SCHEMA}.internet_banking_account_bindings', 'U') IS NULL
        CREATE TABLE {SCHEMA}.internet_banking_account_bindings (
            binding_id         NVARCHAR(450) PRIMARY KEY,
            profile_id         NVARCHAR(200) NOT NULL,
            account_id         NVARCHAR(200) NOT NULL,
            kore_id            NVARCHAR(450) NOT NULL,
            role               NVARCHAR(32) NOT NULL DEFAULT 'OWNER',
            bound_at           NVARCHAR(64) NOT NULL,
            lick_signature     NVARCHAR(MAX) DEFAULT '',
            UNIQUE (profile_id, account_id)
        )
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_ib_bindings_profile_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.internet_banking_account_bindings'))
        CREATE INDEX idx_ib_bindings_profile_id ON {SCHEMA}.internet_banking_account_bindings (profile_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_ib_bindings_account_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.internet_banking_account_bindings'))
        CREATE INDEX idx_ib_bindings_account_id ON {SCHEMA}.internet_banking_account_bindings (account_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_ib_bindings_kore_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.internet_banking_account_bindings'))
        CREATE INDEX idx_ib_bindings_kore_id ON {SCHEMA}.internet_banking_account_bindings (kore_id)
        """.strip(),
        f"""
        IF OBJECT_ID(N'{SCHEMA}.vault_pairings', 'U') IS NULL
        CREATE TABLE {SCHEMA}.vault_pairings (
            pairing_id           NVARCHAR(450) PRIMARY KEY,
            vault_id             NVARCHAR(200) NOT NULL,
            account_id           NVARCHAR(200) NOT NULL,
            kore_id              NVARCHAR(450) NOT NULL,
            bank_bic             NVARCHAR(64) NOT NULL,
            pairing_type         NVARCHAR(32) NOT NULL DEFAULT 'NOSTRO',
            status               NVARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            multi_sig_threshold  INT NOT NULL DEFAULT 1,
            authorised_signers   NVARCHAR(MAX),
            paired_at            NVARCHAR(64) NOT NULL,
            lick_signature       NVARCHAR(MAX) DEFAULT '',
            data                 NVARCHAR(MAX),
            UNIQUE (vault_id, account_id)
        )
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_vault_pairings_vault_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.vault_pairings'))
        CREATE INDEX idx_vault_pairings_vault_id ON {SCHEMA}.vault_pairings (vault_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_vault_pairings_account_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.vault_pairings'))
        CREATE INDEX idx_vault_pairings_account_id ON {SCHEMA}.vault_pairings (account_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_vault_pairings_kore_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.vault_pairings'))
        CREATE INDEX idx_vault_pairings_kore_id ON {SCHEMA}.vault_pairings (kore_id)
        """.strip(),
        f"""
        IF OBJECT_ID(N'{SCHEMA}.credit_lines', 'U') IS NULL
        CREATE TABLE {SCHEMA}.credit_lines (
            credit_line_id            NVARCHAR(450) PRIMARY KEY,
            account_id                NVARCHAR(450) NOT NULL,
            kore_id                   NVARCHAR(450) NOT NULL,
            bank_bic                  NVARCHAR(64) NOT NULL,
            counterparty_kore_id      NVARCHAR(450) DEFAULT '',
            counterparty_account_id   NVARCHAR(450) DEFAULT '',
            direction                 NVARCHAR(32) NOT NULL DEFAULT 'OUTBOUND',
            limit_amount              FLOAT NOT NULL,
            currency                  NVARCHAR(16) NOT NULL DEFAULT 'USD',
            utilisation               FLOAT NOT NULL DEFAULT 0.0,
            status                    NVARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            activated_at              NVARCHAR(64) NOT NULL,
            expires_at                NVARCHAR(64) DEFAULT '',
            lick_signature            NVARCHAR(MAX) DEFAULT '',
            data                      NVARCHAR(MAX)
        )
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_credit_lines_account_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.credit_lines'))
        CREATE INDEX idx_credit_lines_account_id ON {SCHEMA}.credit_lines (account_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_credit_lines_kore_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.credit_lines'))
        CREATE INDEX idx_credit_lines_kore_id ON {SCHEMA}.credit_lines (kore_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_credit_lines_counterparty_kore_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.credit_lines'))
        CREATE INDEX idx_credit_lines_counterparty_kore_id ON {SCHEMA}.credit_lines (counterparty_kore_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_credit_lines_status'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.credit_lines'))
        CREATE INDEX idx_credit_lines_status ON {SCHEMA}.credit_lines (status)
        """.strip(),
    ]


def down() -> List[str]:
    return [
        f"IF OBJECT_ID(N'{SCHEMA}.credit_lines', 'U') IS NOT NULL DROP TABLE {SCHEMA}.credit_lines",
        f"IF OBJECT_ID(N'{SCHEMA}.vault_pairings', 'U') IS NOT NULL DROP TABLE {SCHEMA}.vault_pairings",
        f"IF OBJECT_ID(N'{SCHEMA}.internet_banking_account_bindings', 'U') IS NOT NULL DROP TABLE {SCHEMA}.internet_banking_account_bindings",
        f"IF OBJECT_ID(N'{SCHEMA}.internet_banking_profiles', 'U') IS NOT NULL DROP TABLE {SCHEMA}.internet_banking_profiles",
        f"IF OBJECT_ID(N'{SCHEMA}.entity_accounts', 'U') IS NOT NULL DROP TABLE {SCHEMA}.entity_accounts",
        f"IF OBJECT_ID(N'{SCHEMA}.entity_profiles', 'U') IS NOT NULL DROP TABLE {SCHEMA}.entity_profiles",
    ]
