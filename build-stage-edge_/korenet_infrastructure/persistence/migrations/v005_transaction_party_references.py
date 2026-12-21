"""Add transaction party/reference columns and normalized settlement tables.

Targets ``korenet_persistence``. Idempotent DDL aligned with
``db/migrations/20260617_transaction_party_references.sql``.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from korenet_infrastructure.persistence.sync_ledger_schema import (
    TRANSACTIONS_PARTY_REFERENCE_ALTER,
    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
)

REVISION: str = TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "persistence"
DESCRIPTION: str = (
    "Transaction party/reference columns plus transaction_settlement_parties "
    "and transaction_payment_references tables for connector visibility."
)

_PERSISTENCE_MIGRATIONS_AUDIT = """
CREATE TABLE IF NOT EXISTS persistence_schema_migrations (
    migration_id TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    description TEXT
);
"""


def _split_sql_block(block: str) -> List[str]:
    statements: List[str] = []
    for stmt in block.split(";"):
        cleaned = stmt.strip()
        if cleaned:
            statements.append(cleaned + ";")
    return statements


def up() -> List[str]:
    statements = _split_sql_block(_PERSISTENCE_MIGRATIONS_AUDIT)
    statements.extend(_split_sql_block(TRANSACTIONS_PARTY_REFERENCE_ALTER))
    statements.append(
        f"""
        INSERT INTO persistence_schema_migrations (migration_id, description)
        VALUES (
            '{REVISION}',
            '{DESCRIPTION.replace("'", "''")}'
        )
        ON CONFLICT (migration_id) DO NOTHING
        """.strip()
    )
    return statements


def down() -> List[str]:
    return [
        "DROP TABLE IF EXISTS transaction_payment_references",
        "DROP TABLE IF EXISTS transaction_settlement_parties",
        f"DELETE FROM persistence_schema_migrations WHERE migration_id = '{REVISION}'",
    ]
