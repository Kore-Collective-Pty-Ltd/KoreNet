"""Bootstrap migration — ensures the EF migration history table exists.

Matches the schema created by ``KoreNet.Data.Migrator`` so applying
migrations from either runner produces consistent state.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260523000000_BootstrapMigrationHistory"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "fabric"
DESCRIPTION: str = (
    "Bootstrap the __ef_migrations_history table so subsequent migrations "
    "can record themselves and re-runs no-op."
)


def up() -> List[str]:
    return [
        """
        CREATE TABLE IF NOT EXISTS __ef_migrations_history (
            migration_id    VARCHAR(150) NOT NULL PRIMARY KEY,
            product_version VARCHAR(32)  NOT NULL,
            applied_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
        """.strip(),
        """
        CREATE INDEX IF NOT EXISTS idx_ef_migrations_history_applied_at
            ON __ef_migrations_history (applied_at)
        """.strip(),
    ]


def down() -> List[str]:
    # Intentional no-op: we never drop the history table.
    return []
