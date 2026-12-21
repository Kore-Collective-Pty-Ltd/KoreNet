"""Overdraft facilities schema — persistent overdraft system-of-record.

Targets the ``crm`` logical database (same PostgreSQL DB as the KoreNet CRM,
``crm_*`` tables) so overdraft facilities can reference real CRM beneficiaries /
accounts / bank entities. Idempotent DDL (CREATE TABLE IF NOT EXISTS) aligned
exactly with ``services/overdraft-dashboard/overdraft_data.py`` (the runtime
bootstrap), so orchestrated migration and runtime safety-net converge.

The foreign keys to ``crm_beneficiaries`` / ``crm_accounts`` /
``crm_bank_entities`` are added CONDITIONALLY (only when those CRM tables
exist) via a DO block, keeping the migration robust if the CRM schema is not
present in a given environment.

Record/reporting layer only — no payment execution.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260726000000_OverdraftFacilities"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "crm"
DESCRIPTION: str = (
    "Overdraft system-of-record: overdraft_facilities/drawdowns/releases/"
    "extensions/courtesy_deposits/audit_log with conditional FKs to the CRM "
    "beneficiaries/accounts/bank_entities tables."
)

_TABLES = """
CREATE TABLE IF NOT EXISTS overdraft_facilities (
    id UUID PRIMARY KEY,
    facility_ref TEXT UNIQUE NOT NULL,
    beneficiary_id UUID,
    account_id UUID,
    bank_entity_id UUID,
    client_name TEXT NOT NULL,
    bank_name TEXT,
    currency TEXT NOT NULL DEFAULT 'ZAR',
    limit_amount NUMERIC(20,2) NOT NULL DEFAULT 0,
    drawn_amount NUMERIC(20,2) NOT NULL DEFAULT 0,
    interest_rate NUMERIC(9,4),
    risk_rating TEXT,
    provision_amount NUMERIC(20,2) NOT NULL DEFAULT 0,
    lick_variant TEXT,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    opened_date DATE,
    expiry_date DATE,
    tenant_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_drawdowns (
    id UUID PRIMARY KEY,
    drawdown_ref TEXT UNIQUE NOT NULL,
    facility_id UUID NOT NULL REFERENCES overdraft_facilities(id) ON DELETE CASCADE,
    amount NUMERIC(20,2) NOT NULL,
    currency TEXT NOT NULL DEFAULT 'ZAR',
    purpose TEXT,
    status TEXT NOT NULL DEFAULT 'REQUESTED',
    governor_status TEXT,
    requested_by TEXT,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_releases (
    id UUID PRIMARY KEY,
    release_ref TEXT UNIQUE NOT NULL,
    facility_id UUID REFERENCES overdraft_facilities(id) ON DELETE CASCADE,
    drawdown_id UUID REFERENCES overdraft_drawdowns(id) ON DELETE NO ACTION,
    amount NUMERIC(20,2) NOT NULL,
    auth_level TEXT,
    lick_signature TEXT,
    status TEXT NOT NULL DEFAULT 'PENDING',
    released_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_extensions (
    id UUID PRIMARY KEY,
    extension_ref TEXT UNIQUE NOT NULL,
    facility_id UUID NOT NULL REFERENCES overdraft_facilities(id) ON DELETE CASCADE,
    old_expiry DATE,
    new_expiry DATE,
    old_limit NUMERIC(20,2),
    new_limit NUMERIC(20,2),
    reason TEXT,
    status TEXT NOT NULL DEFAULT 'REQUESTED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_courtesy_deposits (
    id UUID PRIMARY KEY,
    deposit_ref TEXT UNIQUE NOT NULL,
    facility_id UUID REFERENCES overdraft_facilities(id) ON DELETE CASCADE,
    amount NUMERIC(20,2) NOT NULL,
    currency TEXT NOT NULL DEFAULT 'ZAR',
    purpose TEXT,
    status TEXT NOT NULL DEFAULT 'APPLIED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_audit_log (
    id UUID PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_ref TEXT,
    action TEXT NOT NULL,
    actor TEXT,
    detail JSONB,
    correlation_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_od_drawdowns_facility ON overdraft_drawdowns(facility_id);
CREATE INDEX IF NOT EXISTS ix_od_releases_facility ON overdraft_releases(facility_id);
CREATE INDEX IF NOT EXISTS ix_od_extensions_facility ON overdraft_extensions(facility_id);
CREATE INDEX IF NOT EXISTS ix_od_audit_created ON overdraft_audit_log(created_at DESC);
"""

_CRM_FK = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='crm_beneficiaries') THEN
        IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints
                       WHERE constraint_name='fk_odf_crm_beneficiary') THEN
            ALTER TABLE overdraft_facilities
                ADD CONSTRAINT fk_odf_crm_beneficiary
                FOREIGN KEY (beneficiary_id) REFERENCES crm_beneficiaries(id) ON DELETE SET NULL;
        END IF;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='crm_accounts') THEN
        IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints
                       WHERE constraint_name='fk_odf_crm_account') THEN
            ALTER TABLE overdraft_facilities
                ADD CONSTRAINT fk_odf_crm_account
                FOREIGN KEY (account_id) REFERENCES crm_accounts(id) ON DELETE SET NULL;
        END IF;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='crm_bank_entities') THEN
        IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints
                       WHERE constraint_name='fk_odf_crm_bank_entity') THEN
            ALTER TABLE overdraft_facilities
                ADD CONSTRAINT fk_odf_crm_bank_entity
                FOREIGN KEY (bank_entity_id) REFERENCES crm_bank_entities(id) ON DELETE SET NULL;
        END IF;
    END IF;
END $$;
"""


def _split_sql_block(block: str) -> List[str]:
    """Split a block into individual statements (dollar-quoted DO blocks kept whole)."""
    statements: List[str] = []
    depth = 0
    buf: List[str] = []
    for token in block.split(";"):
        buf.append(token)
        joined = ";".join(buf)
        # keep DO $$ ... $$ blocks intact (even count of $$ => balanced)
        if joined.count("$$") % 2 == 0:
            cleaned = joined.strip()
            if cleaned:
                statements.append(cleaned + ";")
            buf = []
    tail = ";".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def up() -> List[str]:
    statements = _split_sql_block(_TABLES)
    statements.append(_CRM_FK.strip())
    return statements


def down() -> List[str]:
    return [
        "DROP TABLE IF EXISTS overdraft_audit_log CASCADE",
        "DROP TABLE IF EXISTS overdraft_courtesy_deposits CASCADE",
        "DROP TABLE IF EXISTS overdraft_extensions CASCADE",
        "DROP TABLE IF EXISTS overdraft_releases CASCADE",
        "DROP TABLE IF EXISTS overdraft_drawdowns CASCADE",
        "DROP TABLE IF EXISTS overdraft_facilities CASCADE",
    ]
