"""Promote credit_lines.limit_amount / utilisation from REAL to DOUBLE PRECISION.

The original ``_ENTITIES_SCHEMA`` inline DDL in
``korenet_infrastructure/persistence/pg_database.py`` used PostgreSQL's
``REAL`` (4-byte float, ~7 digits precision) for the
``credit_lines.limit_amount`` and ``credit_lines.utilisation`` columns.
Although ``db/postgres/migrations/20260523000001_AddEntitiesSchema.sql`` and
``korenet_infrastructure/persistence/migrations/v002_add_entities_schema.py``
already use ``DOUBLE PRECISION`` for these columns, any environment that was
bootstrapped from the inline schema (or from an earlier deploy that ran the
inline ``CREATE TABLE IF NOT EXISTS`` path before the migration ran) still
has REAL columns and is at risk of silent precision loss on credit-line
amounts above ~10 million units.

The mirrored DDL for this migration lives in
``db/postgres/migrations/20260524000000_FixCreditLinesPrecision.sql``.
This migration is idempotent: it inspects ``information_schema.columns`` and
only emits ``ALTER TABLE`` when the existing column type is ``real``.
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
DESCRIPTION: str = (
    "Promote credit_lines.limit_amount and credit_lines.utilisation from "
    "REAL to DOUBLE PRECISION so existing environments bootstrapped from "
    "the inline schema gain 8-byte precision (no-op if already promoted)."
)


def up() -> List[str]:
    return [
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_name = 'credit_lines'
                  AND column_name = 'limit_amount'
                  AND data_type = 'real'
            ) THEN
                ALTER TABLE credit_lines
                    ALTER COLUMN limit_amount TYPE DOUBLE PRECISION
                    USING limit_amount::double precision;
            END IF;
        END
        $$;
        """,
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_name = 'credit_lines'
                  AND column_name = 'utilisation'
                  AND data_type = 'real'
            ) THEN
                ALTER TABLE credit_lines
                    ALTER COLUMN utilisation TYPE DOUBLE PRECISION
                    USING utilisation::double precision;
            END IF;
        END
        $$;
        """,
    ]


def down() -> List[str]:
    # Intentional asymmetry: we do NOT downgrade DOUBLE PRECISION back to
    # REAL because that would reintroduce the precision-loss bug.  ``down()``
    # is therefore a no-op (the schema state from before this migration is
    # functionally equivalent for any data that fits inside REAL precision).
    return []
