"""Bootstrap migration — ensures the EF migration history table exists.

Targets the consolidated Azure SQL database (``KoreNetProd``): the logical
``fabric`` database is now the ``fabric`` schema, so the history table lives
at ``fabric.__ef_migrations_history``. Matches the shape created by
``KoreNet.Data.Migrator`` so applying migrations from either runner produces
consistent state.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260523000000_BootstrapMigrationHistory"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "fabric"
TARGET_SCHEMA: str = "fabric"
DESCRIPTION: str = (
    "Bootstrap the __ef_migrations_history table so subsequent migrations "
    "can record themselves and re-runs no-op."
)

SCHEMA = TARGET_SCHEMA


def up() -> List[str]:
    return [
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{SCHEMA}')
            EXEC(N'CREATE SCHEMA {SCHEMA}')
        """.strip(),
        f"""
        IF OBJECT_ID(N'{SCHEMA}.__ef_migrations_history', 'U') IS NULL
        CREATE TABLE {SCHEMA}.__ef_migrations_history (
            migration_id    NVARCHAR(150) NOT NULL PRIMARY KEY,
            product_version NVARCHAR(32)  NOT NULL,
            applied_at      DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET()
        )
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_ef_migrations_history_applied_at'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.__ef_migrations_history'))
        CREATE INDEX idx_ef_migrations_history_applied_at
            ON {SCHEMA}.__ef_migrations_history (applied_at)
        """.strip(),
    ]


def down() -> List[str]:
    # Intentional no-op: we never drop the history table.
    return []
