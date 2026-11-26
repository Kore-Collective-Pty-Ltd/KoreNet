"""Promote credit_lines.limit_amount / utilisation from REAL to FLOAT.

The original ``_ENTITIES_SCHEMA`` inline DDL in
``korenet_infrastructure/persistence/pg_database.py`` used PostgreSQL's
``REAL`` (4-byte float, ~7 digits precision) for the
``credit_lines.limit_amount`` and ``credit_lines.utilisation`` columns.
The schema lives in the ``entities`` schema of the consolidated
``KoreNetProd`` Azure SQL database; ``v002_add_entities_schema`` already
emits ``FLOAT`` for these columns, but any environment bootstrapped from
the earlier inline schema may still have ``real``/single-precision columns
and is at risk of silent precision loss on credit-line amounts above
~10 million units.

This migration is idempotent: it inspects ``sys.columns``/``sys.types``
and only emits ``ALTER TABLE`` when the existing column type is ``real``.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260524000000_FixCreditLinesPrecision"
DOWN_REVISION: Optional[str] = "20260523000001_AddEntitiesSchema"
DEPENDS_ON: Tuple[str, ...] = (
    "20260523000000_BootstrapMigrationHistory",
    "20260523000001_AddEntitiesSchema",
)
TARGET_DATABASE: str = "entities"
TARGET_SCHEMA: str = "entities"
DESCRIPTION: str = (
    "Promote credit_lines.limit_amount and credit_lines.utilisation from "
    "REAL to FLOAT so existing environments bootstrapped from "
    "the inline schema gain 8-byte precision (no-op if already promoted)."
)

SCHEMA = TARGET_SCHEMA


def up() -> List[str]:
    return [
        f"""
        IF EXISTS (
            SELECT 1
            FROM sys.columns c
            JOIN sys.types ty ON c.user_type_id = ty.user_type_id
            WHERE c.object_id = OBJECT_ID(N'{SCHEMA}.credit_lines')
              AND c.name = 'limit_amount'
              AND ty.name = 'real'
        )
            ALTER TABLE {SCHEMA}.credit_lines
                ALTER COLUMN limit_amount FLOAT
        """.strip(),
        f"""
        IF EXISTS (
            SELECT 1
            FROM sys.columns c
            JOIN sys.types ty ON c.user_type_id = ty.user_type_id
            WHERE c.object_id = OBJECT_ID(N'{SCHEMA}.credit_lines')
              AND c.name = 'utilisation'
              AND ty.name = 'real'
        )
            ALTER TABLE {SCHEMA}.credit_lines
                ALTER COLUMN utilisation FLOAT
        """.strip(),
    ]


def down() -> List[str]:
    # Intentional asymmetry: we do NOT downgrade FLOAT back to
    # REAL because that would reintroduce the precision-loss bug. ``down()``
    # is therefore a no-op (the schema state from before this migration is
    # functionally equivalent for any data that fits inside REAL precision).
    return []
