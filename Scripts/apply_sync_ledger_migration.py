#!/usr/bin/env python3
"""Apply the sync-ledger gate DDL to the consolidated KoreNetProd Azure SQL DB.

PostgreSQL is retired. The canonical T-SQL now lives in
``korenet_infrastructure.persistence.sync_ledger_schema``
(``SYNC_LEDGER_FULL_DDL`` / ``SYNC_LEDGER_UPGRADE`` /
``TRANSACTIONS_UETR_SEARCH_ALTER``) — the historical
``db/migrations/20260525_sync_ledger_gates.sql`` file is PostgreSQL DDL and is
only executed when its contents are actually T-SQL.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    CITIBANK_PACS008_SERVICE,
    SYNC_LEDGER_FULL_DDL,
    SYNC_LEDGER_UPGRADE,
    SYNC_LEDGER_MIGRATION_ID,
    TRANSACTIONS_UETR_SEARCH_ALTER,
    pyodbc_connect,
    resolve_sql_connection_string,
    seed_service_sync_gates_sql,
    sync_ledger_database_name,
)

MIGRATION_SQL = REPO_ROOT / "db" / "migrations" / "20260525_sync_ledger_gates.sql"
VAULT = os.environ.get("KORENET_KEYVAULT_NAME", "koreconfigsa")

# PostgreSQL-only markers — if the legacy .sql file still carries these it
# must not be executed against Azure SQL; fall back to the inline T-SQL.
_PG_MARKERS = re.compile(
    r"(?i)(CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS|CREATE\s+INDEX\s+IF\s+NOT\s+EXISTS|"
    r"BIGSERIAL|SERIAL\b|ON\s+CONFLICT|::|\bDO\s+\$\$|to_jsonb|TIMESTAMPTZ|\bNOW\(\))"
)


def _file_is_tsql(text: str) -> bool:
    """True when the legacy migration file no longer carries PostgreSQL DDL."""
    return bool(text.strip()) and not _PG_MARKERS.search(text)


def _load_sql_connection_string() -> str:
    existing = resolve_sql_connection_string().strip()
    if existing:
        return existing
    for name in (
        "sql-connection-string",
        "KORENET-SQL-CONNECTION-STRING",
        "ADO-SQL-CONNECTION-STRING",
    ):
        proc = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                VAULT,
                "--name",
                name,
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=45,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    raise RuntimeError(
        "Set KORENET_SQL_CONNECTION_STRING (or SQL_CONNECTION_STRING / "
        "ConnectionStrings__*) or ensure az keyvault access to koreconfigsa"
    )


def apply(use_file: bool = True, seed_citibank: bool = True) -> dict:
    conn_str = _load_sql_connection_string()

    db = sync_ledger_database_name()
    conn = pyodbc_connect(conn_str, database=db)

    conn.autocommit = False
    cur = conn.cursor()
    source = "sync_ledger_schema.py"
    try:
        file_sql = ""
        if use_file and MIGRATION_SQL.is_file():
            file_sql = MIGRATION_SQL.read_text(encoding="utf-8")
        if file_sql and _file_is_tsql(file_sql):
            source = str(MIGRATION_SQL)
            cur.execute(file_sql)
            if seed_citibank:
                for sql, args in seed_service_sync_gates_sql(CITIBANK_PACS008_SERVICE):
                    cur.execute(sql, args)
        else:
            # Canonical path (and fallback when the .sql file is still
            # PostgreSQL): the canonical T-SQL constants.
            if file_sql:
                source = "sync_ledger_schema.py (legacy .sql file is PostgreSQL; skipped)"
            cur.execute(SYNC_LEDGER_FULL_DDL)
            cur.execute(SYNC_LEDGER_UPGRADE)
            cur.execute(TRANSACTIONS_UETR_SEARCH_ALTER)
            cur.execute(
                """IF NOT EXISTS (SELECT 1 FROM persistence_schema_migrations
                                  WHERE migration_id = ?)
                   INSERT INTO persistence_schema_migrations (migration_id, description)
                   VALUES (?, ?)""",
                (
                    SYNC_LEDGER_MIGRATION_ID,
                    SYNC_LEDGER_MIGRATION_ID,
                    "Applied via apply_sync_ledger_migration.py",
                ),
            )
            if seed_citibank:
                for sql, args in seed_service_sync_gates_sql(CITIBANK_PACS008_SERVICE):
                    cur.execute(sql, args)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    return {
        "migrationId": SYNC_LEDGER_MIGRATION_ID,
        "applied": True,
        "source": source,
        "database": db,
        "seededService": CITIBANK_PACS008_SERVICE if seed_citibank else None,
    }


def main() -> int:
    result = apply()
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
