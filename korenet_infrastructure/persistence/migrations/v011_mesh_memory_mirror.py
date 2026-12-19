"""Typed memory-mesh mirror table for the analytics estate.

Targets the consolidated ``KoreNetProd`` Azure SQL database under the
``fabric`` schema. Before this migration the only fabric evidence of a
mirrored memory was the ``fabric.audit_events`` ``mesh.mirror`` row, whose
``details_json`` is bounded at nvarchar(255) — enough for a correlation id,
plane counts and a payload hash, but analytically near-useless: neither the
koreId, kind, per-plane statuses nor any content-derived fields were
queryable, and raw text could never fit at all.

Design decisions that matter:

- **Typed columns, not JSON stuffing.** Memory mirrors deserve a queryable
  schema: memory id, kore id, kind, content hash, lane, per-plane statuses
  and correlation id are first-class columns.
- **Classification-gated full text.** ``text_full`` is NULL unless the memory
  was explicitly classified for analytics export (the fan-out lane records
  which lane was used). Hash evidence (``text_sha256``) is ALWAYS present,
  so a hash-only row still proves content integrity without copying text
  into the analytics perimeter.
- **Idempotent structural uniqueness** on ``memory_id``: replaying a fan-out
  cannot double-post a mirror row.
- The audit chain is untouched: ``fabric.audit_events`` keeps its hash-only
  pointer row exactly as before; this table is the analytics copy, not the
  audit evidence.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20261219000001_mesh_memory_mirror"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "fabric"
TARGET_SCHEMA: str = "fabric"
DESCRIPTION: str = (
    "Typed memory-mesh mirror table with classification-gated full-text lane; "
    "hash evidence always present, analytics-queryable plane sync statuses."
)

SCHEMA = TARGET_SCHEMA

_SCHEMA = """
IF OBJECT_ID(N'{schema}.mesh_memory_mirror', 'U') IS NULL
CREATE TABLE {schema}.mesh_memory_mirror (
    mirror_pk           BIGINT IDENTITY(1,1) PRIMARY KEY,
    memory_id           NVARCHAR(100) NOT NULL,
    kore_id             NVARCHAR(128) NOT NULL,
    kind                NVARCHAR(32)  NOT NULL,
    instance_id         NVARCHAR(128),
    text_sha256         CHAR(64)      NOT NULL,
    text_full           NVARCHAR(MAX) NULL,
    sensitivity         NVARCHAR(64),
    fabric_lane         NVARCHAR(16)  NOT NULL,
    planes_synced       INT           NOT NULL DEFAULT 0,
    planes_total        INT           NOT NULL DEFAULT 0,
    plane_statuses_json NVARCHAR(MAX),
    correlation_id      NVARCHAR(64),
    mirrored_at         DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET(),
    CONSTRAINT mesh_memory_mirror_memory_unique UNIQUE (memory_id),
    CONSTRAINT mesh_memory_mirror_lane_check
        CHECK (fabric_lane IN (N'hash-only', N'full-text')),
    CONSTRAINT mesh_memory_mirror_fulltext_needs_text
        CHECK (fabric_lane <> N'full-text' OR text_full IS NOT NULL)
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_mesh_memory_mirror_kore'
               AND object_id = OBJECT_ID(N'{schema}.mesh_memory_mirror'))
    CREATE INDEX ix_mesh_memory_mirror_kore
        ON {schema}.mesh_memory_mirror (kore_id, mirrored_at DESC);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_mesh_memory_mirror_lane'
               AND object_id = OBJECT_ID(N'{schema}.mesh_memory_mirror'))
    CREATE INDEX ix_mesh_memory_mirror_lane
        ON {schema}.mesh_memory_mirror (fabric_lane, mirrored_at DESC);
"""


def _split_sql_block(block: str) -> List[str]:
    statements: List[str] = []
    for stmt in block.split(";"):
        cleaned = stmt.strip()
        if cleaned:
            statements.append(cleaned + ";")
    return statements


def up() -> List[str]:
    schema = SCHEMA
    statements = _split_sql_block(_SCHEMA.format(schema=schema))
    # Self-contained tracking: the revision ledger is created when absent so
    # this migration applies cleanly on a database where the python-orchestrated
    # series has never run (the live estate tracks EF migrations elsewhere).
    statements.append(
        f"""
        IF OBJECT_ID(N'{schema}.fabric_schema_migrations', 'U') IS NULL
        CREATE TABLE {schema}.fabric_schema_migrations (
            migration_id NVARCHAR(150) NOT NULL PRIMARY KEY,
            applied_at   DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET(),
            description  NVARCHAR(MAX)
        )
        """.strip()
    )
    statements.append(
        f"""
        IF NOT EXISTS (SELECT 1 FROM {schema}.fabric_schema_migrations
                       WHERE migration_id = '{REVISION}')
        INSERT INTO {schema}.fabric_schema_migrations (migration_id, description)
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
        f"IF OBJECT_ID(N'{schema}.mesh_memory_mirror', 'U') IS NOT NULL DROP TABLE {schema}.mesh_memory_mirror",
        f"DELETE FROM {schema}.fabric_schema_migrations WHERE migration_id = '{REVISION}'",
    ]
