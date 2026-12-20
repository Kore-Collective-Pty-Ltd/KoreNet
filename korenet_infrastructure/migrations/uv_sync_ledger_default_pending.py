"""
Migration: uv_sync_ledger.current_state default must not be 'SETTLED'.

Absence of evidence must never read as settlement. The UV ladder default is
'PENDING'; 'SETTLED' is written only by an explicit, evidence-backed transition.

Idempotent — safe to run multiple times. Finds and replaces the existing
default constraint on current_state regardless of its auto-generated name.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone

from korenet_infrastructure.persistence.sync_ledger_schema import (
    resolve_sql_connection_string,
    sql_connect,
)

logger = logging.getLogger(__name__)


async def _run(conn_str: str) -> dict:
    conn = await sql_connect(conn_str)
    applied: list[str] = []
    skipped: list[str] = []
    try:
        exists = await conn.fetchval(
            "SELECT CASE WHEN OBJECT_ID(N'uv_sync_ledger') IS NOT NULL THEN 1 ELSE 0 END"
        )
        if not exists:
            skipped.append(
                "uv_sync_ledger table absent — schema creation owns the default"
            )
        else:
            # Resolve synonyms the same way other migrations do: DDL cannot
            # target a synonym, only the base object.
            base = await conn.fetchval(
                "SELECT base_object_name FROM sys.synonyms s "
                "JOIN sys.schemas sch ON s.schema_id = sch.schema_id "
                "WHERE sch.name + '.' + s.name = 'uv_sync_ledger' "
                "   OR s.name = 'uv_sync_ledger'"
            )
            table = base or "uv_sync_ledger"

            default_name = await conn.fetchval(
                """
                SELECT dc.name
                FROM sys.default_constraints dc
                JOIN sys.columns c
                  ON c.object_id = dc.parent_object_id
                 AND c.column_id = dc.parent_column_id
                WHERE dc.parent_object_id = OBJECT_ID($1)
                  AND c.name = 'current_state'
                """,
                table,
            )
            if default_name is None:
                await conn.execute(
                    f"ALTER TABLE {table} ADD CONSTRAINT "
                    "df_uv_sync_ledger_current_state DEFAULT 'PENDING' "
                    "FOR current_state"
                )
                applied.append(f"ADD DEFAULT 'PENDING' on {table}.current_state")
            else:
                current_default = await conn.fetchval(
                    """
                    SELECT dc.definition
                    FROM sys.default_constraints dc
                    JOIN sys.columns c
                      ON c.object_id = dc.parent_object_id
                     AND c.column_id = dc.parent_column_id
                    WHERE dc.name = $1
                    """,
                    default_name,
                )
                if current_default and "'PENDING'" in current_default:
                    skipped.append("default already 'PENDING'")
                else:
                    await conn.execute(
                        f"ALTER TABLE {table} DROP CONSTRAINT {default_name}"
                    )
                    await conn.execute(
                        f"ALTER TABLE {table} ADD CONSTRAINT {default_name} "
                        "DEFAULT 'PENDING' FOR current_state"
                    )
                    applied.append(
                        f"REPLACE DEFAULT on {table}.current_state "
                        f"({current_default} -> 'PENDING')"
                    )
    finally:
        await conn.close()

    return {
        "applied": applied,
        "skipped": skipped,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "OK",
    }


def run(conn_str: str | None = None) -> dict:
    conn_str = conn_str or resolve_sql_connection_string()
    if not conn_str:
        raise ValueError("no SQL connection string configured")
    return asyncio.run(_run(conn_str))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run(), indent=2))
