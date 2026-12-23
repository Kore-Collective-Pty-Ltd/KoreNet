"""Overdraft facilities schema — persistent overdraft system-of-record.

Targets the ``crm`` schema of the consolidated ``KoreNetProd`` Azure SQL
database (the former ``crm`` logical database holding the ``crm_*`` tables)
so overdraft facilities can reference real CRM beneficiaries / accounts /
bank entities. Idempotent T-SQL aligned exactly with
``services/overdraft-dashboard/overdraft_data.py`` (the runtime bootstrap),
so orchestrated migration and runtime safety-net converge.

The foreign keys to ``crm_beneficiaries`` / ``crm_accounts`` /
``crm_bank_entities`` are added CONDITIONALLY (only when those CRM tables
exist) via guarded ``IF OBJECT_ID(...)`` statements, keeping the migration
robust if the CRM schema is not present in a given environment.

``up()``/``down()`` accept an optional ``schema`` argument so sibling
migrations (v007/v008) can stamp the same DDL into their own schema.

Record/reporting layer only — no payment execution.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260726000000_OverdraftFacilities"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "crm"
TARGET_SCHEMA: str = "crm"
DESCRIPTION: str = (
    "Overdraft system-of-record: overdraft_facilities/drawdowns/releases/"
    "extensions/courtesy_deposits/audit_log with conditional FKs to the CRM "
    "beneficiaries/accounts/bank_entities tables."
)

SCHEMA = TARGET_SCHEMA

# ``{schema}`` is the owning schema for the overdraft tables (this module's
# TARGET_SCHEMA, or the caller's when reused by v007/v008). The *referenced*
# CRM tables always live in the ``crm`` schema on the consolidated database.
_TABLES = """
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{schema}')
    EXEC(N'CREATE SCHEMA {schema}');
IF OBJECT_ID(N'{schema}.overdraft_facilities', 'U') IS NULL
CREATE TABLE {schema}.overdraft_facilities (
    id UNIQUEIDENTIFIER PRIMARY KEY,
    facility_ref NVARCHAR(128) UNIQUE NOT NULL,
    beneficiary_id UNIQUEIDENTIFIER,
    account_id UNIQUEIDENTIFIER,
    bank_entity_id UNIQUEIDENTIFIER,
    client_name NVARCHAR(512) NOT NULL,
    bank_name NVARCHAR(512),
    currency NVARCHAR(16) NOT NULL DEFAULT 'ZAR',
    limit_amount NUMERIC(20,2) NOT NULL DEFAULT 0,
    drawn_amount NUMERIC(20,2) NOT NULL DEFAULT 0,
    interest_rate NUMERIC(9,4),
    risk_rating NVARCHAR(64),
    provision_amount NUMERIC(20,2) NOT NULL DEFAULT 0,
    lick_variant NVARCHAR(64),
    status NVARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    opened_date DATE,
    expiry_date DATE,
    tenant_id NVARCHAR(128),
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{schema}.overdraft_drawdowns', 'U') IS NULL
CREATE TABLE {schema}.overdraft_drawdowns (
    id UNIQUEIDENTIFIER PRIMARY KEY,
    drawdown_ref NVARCHAR(128) UNIQUE NOT NULL,
    facility_id UNIQUEIDENTIFIER NOT NULL REFERENCES {schema}.overdraft_facilities(id) ON DELETE CASCADE,
    amount NUMERIC(20,2) NOT NULL,
    currency NVARCHAR(16) NOT NULL DEFAULT 'ZAR',
    purpose NVARCHAR(MAX),
    status NVARCHAR(32) NOT NULL DEFAULT 'REQUESTED',
    governor_status NVARCHAR(64),
    requested_by NVARCHAR(256),
    requested_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{schema}.overdraft_releases', 'U') IS NULL
CREATE TABLE {schema}.overdraft_releases (
    id UNIQUEIDENTIFIER PRIMARY KEY,
    release_ref NVARCHAR(128) UNIQUE NOT NULL,
    facility_id UNIQUEIDENTIFIER REFERENCES {schema}.overdraft_facilities(id) ON DELETE CASCADE,
    drawdown_id UNIQUEIDENTIFIER REFERENCES {schema}.overdraft_drawdowns(id) ON DELETE NO ACTION,
    amount NUMERIC(20,2) NOT NULL,
    auth_level NVARCHAR(64),
    lick_signature NVARCHAR(MAX),
    status NVARCHAR(32) NOT NULL DEFAULT 'PENDING',
    released_at DATETIME2,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{schema}.overdraft_extensions', 'U') IS NULL
CREATE TABLE {schema}.overdraft_extensions (
    id UNIQUEIDENTIFIER PRIMARY KEY,
    extension_ref NVARCHAR(128) UNIQUE NOT NULL,
    facility_id UNIQUEIDENTIFIER NOT NULL REFERENCES {schema}.overdraft_facilities(id) ON DELETE CASCADE,
    old_expiry DATE,
    new_expiry DATE,
    old_limit NUMERIC(20,2),
    new_limit NUMERIC(20,2),
    reason NVARCHAR(MAX),
    status NVARCHAR(32) NOT NULL DEFAULT 'REQUESTED',
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{schema}.overdraft_courtesy_deposits', 'U') IS NULL
CREATE TABLE {schema}.overdraft_courtesy_deposits (
    id UNIQUEIDENTIFIER PRIMARY KEY,
    deposit_ref NVARCHAR(128) UNIQUE NOT NULL,
    facility_id UNIQUEIDENTIFIER REFERENCES {schema}.overdraft_facilities(id) ON DELETE CASCADE,
    amount NUMERIC(20,2) NOT NULL,
    currency NVARCHAR(16) NOT NULL DEFAULT 'ZAR',
    purpose NVARCHAR(MAX),
    status NVARCHAR(32) NOT NULL DEFAULT 'APPLIED',
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{schema}.overdraft_audit_log', 'U') IS NULL
CREATE TABLE {schema}.overdraft_audit_log (
    id UNIQUEIDENTIFIER PRIMARY KEY,
    entity_type NVARCHAR(64) NOT NULL,
    entity_ref NVARCHAR(128),
    action NVARCHAR(64) NOT NULL,
    actor NVARCHAR(256),
    detail NVARCHAR(MAX),
    correlation_id NVARCHAR(256),
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_od_drawdowns_facility' AND object_id = OBJECT_ID(N'{schema}.overdraft_drawdowns'))
    CREATE INDEX ix_od_drawdowns_facility ON {schema}.overdraft_drawdowns(facility_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_od_releases_facility' AND object_id = OBJECT_ID(N'{schema}.overdraft_releases'))
    CREATE INDEX ix_od_releases_facility ON {schema}.overdraft_releases(facility_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_od_extensions_facility' AND object_id = OBJECT_ID(N'{schema}.overdraft_extensions'))
    CREATE INDEX ix_od_extensions_facility ON {schema}.overdraft_extensions(facility_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_od_audit_created' AND object_id = OBJECT_ID(N'{schema}.overdraft_audit_log'))
    CREATE INDEX ix_od_audit_created ON {schema}.overdraft_audit_log(created_at DESC);
"""

# Conditional foreign keys to the CRM tables — added only when those tables
# exist in the ``crm`` schema, keeping overdraft fully CRM-compatible without
# hard-failing when the CRM schema is absent. Ported from the former
# PostgreSQL anonymous-block guards.
_CRM_FK = """
IF OBJECT_ID(N'crm.crm_beneficiaries', 'U') IS NOT NULL
   AND OBJECT_ID(N'{schema}.fk_odf_crm_beneficiary', 'F') IS NULL
    ALTER TABLE {schema}.overdraft_facilities
        ADD CONSTRAINT fk_odf_crm_beneficiary
        FOREIGN KEY (beneficiary_id) REFERENCES crm.crm_beneficiaries(id) ON DELETE SET NULL;
IF OBJECT_ID(N'crm.crm_accounts', 'U') IS NOT NULL
   AND OBJECT_ID(N'{schema}.fk_odf_crm_account', 'F') IS NULL
    ALTER TABLE {schema}.overdraft_facilities
        ADD CONSTRAINT fk_odf_crm_account
        FOREIGN KEY (account_id) REFERENCES crm.crm_accounts(id) ON DELETE SET NULL;
IF OBJECT_ID(N'crm.crm_bank_entities', 'U') IS NOT NULL
   AND OBJECT_ID(N'{schema}.fk_odf_crm_bank_entity', 'F') IS NULL
    ALTER TABLE {schema}.overdraft_facilities
        ADD CONSTRAINT fk_odf_crm_bank_entity
        FOREIGN KEY (bank_entity_id) REFERENCES crm.crm_bank_entities(id) ON DELETE SET NULL;
"""


def _split_sql_block(block: str) -> List[str]:
    """Split a block into individual ``;``-terminated T-SQL statements."""
    statements: List[str] = []
    for stmt in block.split(";"):
        cleaned = stmt.strip()
        if cleaned:
            statements.append(cleaned + ";")
    return statements


def up(schema: Optional[str] = None) -> List[str]:
    schema = schema or SCHEMA
    statements = _split_sql_block(_TABLES.format(schema=schema))
    statements.extend(_split_sql_block(_CRM_FK.format(schema=schema)))
    return statements


def down(schema: Optional[str] = None) -> List[str]:
    schema = schema or SCHEMA
    return [
        f"IF OBJECT_ID(N'{schema}.overdraft_audit_log', 'U') IS NOT NULL DROP TABLE {schema}.overdraft_audit_log",
        f"IF OBJECT_ID(N'{schema}.overdraft_courtesy_deposits', 'U') IS NOT NULL DROP TABLE {schema}.overdraft_courtesy_deposits",
        f"IF OBJECT_ID(N'{schema}.overdraft_extensions', 'U') IS NOT NULL DROP TABLE {schema}.overdraft_extensions",
        f"IF OBJECT_ID(N'{schema}.overdraft_releases', 'U') IS NOT NULL DROP TABLE {schema}.overdraft_releases",
        f"IF OBJECT_ID(N'{schema}.overdraft_drawdowns', 'U') IS NOT NULL DROP TABLE {schema}.overdraft_drawdowns",
        f"IF OBJECT_ID(N'{schema}.overdraft_facilities', 'U') IS NOT NULL DROP TABLE {schema}.overdraft_facilities",
    ]
