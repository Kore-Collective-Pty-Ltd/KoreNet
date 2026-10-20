"""Add transaction party/reference columns and normalized settlement tables.

Targets the ``persistence`` schema of the consolidated ``KoreNetProd`` Azure
SQL database (the former ``korenet_persistence`` logical database).
Idempotent T-SQL aligned with
``db/migrations/20260617_transaction_party_references.sql``.

The column/table DDL itself is reused verbatim from
``korenet_infrastructure.persistence.sync_ledger_schema`` (single source of
truth, already canonical T-SQL) and schema-qualified to ``persistence`` at
call time by ``_schema_qualify_block``.
"""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from korenet_infrastructure.persistence.sync_ledger_schema import (
    TRANSACTIONS_PARTY_REFERENCE_ALTER,
    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
)

REVISION: str = TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "persistence"
TARGET_SCHEMA: str = "persistence"
DESCRIPTION: str = (
    "Transaction party/reference columns plus transaction_settlement_parties "
    "and transaction_payment_references tables for connector visibility."
)

SCHEMA = TARGET_SCHEMA

# Object names inside TRANSACTIONS_PARTY_REFERENCE_ALTER that must be
# schema-qualified. Longest first so prefix overlaps are handled once.
_SHARED_BLOCK_OBJECTS = (
    "transaction_settlement_parties",
    "transaction_payment_references",
    "transactions",
)

_SCHEMA_ENSURE = f"""
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{{schema}}')
    EXEC(N'CREATE SCHEMA {{schema}}')
"""

_PERSISTENCE_MIGRATIONS_AUDIT = """
IF OBJECT_ID(N'{schema}.persistence_schema_migrations', 'U') IS NULL
CREATE TABLE {schema}.persistence_schema_migrations (
    migration_id NVARCHAR(450) PRIMARY KEY,
    applied_at DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET(),
    description NVARCHAR(MAX)
);
"""


def _schema_qualify_block(block: str, schema: str) -> str:
    """Schema-qualify the shared DDL block's object names with ``<schema>.``.

    ``TRANSACTIONS_PARTY_REFERENCE_ALTER`` is canonical T-SQL but emitted
    unqualified (it also runs standalone via apply_* scripts against the
    connection default schema). Inside the migrations registry every object
    must live under this module's ``TARGET_SCHEMA``, so the three table names
    are rewritten — including inside ``OBJECT_ID(N'...')`` /
    ``COL_LENGTH('...')`` / ``sys.indexes`` lookups, which accept
    ``schema.table`` strings verbatim. The lookbehind keeps an already
    qualified ``schema.name`` idempotent under a second pass.
    """
    out = block
    for name in _SHARED_BLOCK_OBJECTS:
        out = re.sub(rf"(?<![\w.]){name}\b", f"{schema}.{name}", out)
    return out


def _split_sql_block(block: str) -> List[str]:
    statements: List[str] = []
    for stmt in block.split(";"):
        cleaned = stmt.strip()
        if cleaned:
            statements.append(cleaned + ";")
    return statements


def up() -> List[str]:
    schema = SCHEMA
    statements = [_SCHEMA_ENSURE.format(schema=schema).strip()]
    statements.extend(
        _split_sql_block(_PERSISTENCE_MIGRATIONS_AUDIT.format(schema=schema))
    )
    statements.extend(
        _split_sql_block(
            _schema_qualify_block(TRANSACTIONS_PARTY_REFERENCE_ALTER, schema)
        )
    )
    statements.append(
        f"""
        IF NOT EXISTS (SELECT 1 FROM {schema}.persistence_schema_migrations
                       WHERE migration_id = '{REVISION}')
        INSERT INTO {schema}.persistence_schema_migrations (migration_id, description)
        VALUES (
            '{REVISION}',
            '{DESCRIPTION.replace("'", "''")}'
        )
        """.strip()
    )
    return statements


def down() -> List[str]:
    schema = SCHEMA
    return [
        f"IF OBJECT_ID(N'{schema}.transaction_payment_references', 'U') IS NOT NULL DROP TABLE {schema}.transaction_payment_references",
        f"IF OBJECT_ID(N'{schema}.transaction_settlement_parties', 'U') IS NOT NULL DROP TABLE {schema}.transaction_settlement_parties",
        f"DELETE FROM {schema}.persistence_schema_migrations WHERE migration_id = '{REVISION}'",
    ]
