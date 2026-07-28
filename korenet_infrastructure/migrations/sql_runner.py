"""Ledger-backed runner for the SQL migrations shipped in ``db/migrations``.

Until now ``_cycle_migrations`` applied a single hardcoded Python migration and the
SQL files under ``db/migrations`` had no runner at all - which is why
``persistence_schema_migrations`` was empty despite thirteen migrations existing.

Listing pending work performs **no DDL**: if the ledger table is absent every
migration simply reads as pending. The table is only created when an apply is
actually authorised, so a shadow rehearsal cannot write to the database.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Iterable

LEDGER_TABLE = "public.persistence_schema_migrations"

_LEDGER_DDL = f"""
CREATE TABLE IF NOT EXISTS {LEDGER_TABLE} (
    migration_id text PRIMARY KEY,
    applied_at   timestamptz NOT NULL DEFAULT now(),
    description  text
)
"""

_APPLIED_SQL = f"SELECT migration_id FROM {LEDGER_TABLE}"
_RECORD_SQL = (
    f"INSERT INTO {LEDGER_TABLE} (migration_id, description) VALUES ($1, $2) "
    "ON CONFLICT (migration_id) DO NOTHING"
)
_LEDGER_EXISTS_SQL = """
SELECT EXISTS (
    SELECT 1 FROM information_schema.tables
    WHERE table_schema = 'public' AND table_name = 'persistence_schema_migrations'
)
"""


def migrations_dir() -> Path:
    """Directory holding the SQL migrations, overridable for tests and images."""
    return Path(os.environ.get("KORENET_MIGRATIONS_DIR", "db/migrations"))


def discover(root: Path | None = None) -> list[Path]:
    """Return the migration files in deterministic (lexical) order."""
    directory = root or migrations_dir()
    if not directory.is_dir():
        return []
    return sorted(directory.glob("*.sql"), key=lambda p: p.name)


def migration_id(path: Path) -> str:
    return path.stem


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


async def applied_ids(conn: Any) -> set[str]:
    """Applied migration ids, or an empty set when the ledger does not exist yet."""
    if not await conn.fetchval(_LEDGER_EXISTS_SQL):
        return set()
    return {r["migration_id"] for r in await conn.fetch(_APPLIED_SQL)}


async def pending(conn: Any, root: Path | None = None) -> list[Path]:
    """Migrations present on disk that the ledger does not record as applied."""
    done = await applied_ids(conn)
    return [p for p in discover(root) if migration_id(p) not in done]


async def apply_pending(conn: Any, root: Path | None = None) -> dict[str, Any]:
    """Apply each pending migration in its own transaction, recording the ledger row.

    Stops at the first failure rather than skipping past it, so a broken migration
    cannot let later ones apply against a schema that never reached the expected state.
    """
    await conn.execute(_LEDGER_DDL)
    applied: list[str] = []
    for path in await pending(conn, root):
        mid = migration_id(path)
        sql = path.read_text(encoding="utf-8")
        try:
            async with conn.transaction():
                await conn.execute(sql)
                await conn.execute(_RECORD_SQL, mid, f"sha256:{fingerprint(path)}")
        except Exception as exc:
            return {
                "status": "ERROR",
                "applied": applied,
                "failed": mid,
                "error": str(exc),
            }
        applied.append(mid)
    return {"status": "OK", "applied": applied, "failed": None, "error": None}


def describe(paths: Iterable[Path]) -> list[str]:
    return [migration_id(p) for p in paths]
