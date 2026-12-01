#!/usr/bin/env python3
"""Apply db/migrations/20260525_sync_ledger_gates.sql to the sync-ledger DB.

W21-MICRO truthNote: PostgreSQL is retired. psycopg2_connect /
normalize_pg_* names are back-compat aliases in
korenet_infrastructure.persistence.sync_ledger_schema resolving to the
pyodbc/Azure-SQL path (KORENET_SQL_CONNECTION_STRING or the SQL secrets).
Placeholders are ODBC `?`, not psycopg2 `%s`.","""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    CITIBANK_PACS008_SERVICE,
    SYNC_LEDGER_DDL,
    SYNC_LEDGER_FULL_DDL,
    SYNC_LEDGER_UPGRADE,
    SYNC_LEDGER_MIGRATION_ID,
    TRANSACTIONS_UETR_SEARCH_ALTER,
    normalize_pg_dsn,
    seed_service_sync_gates_sql,
)

MIGRATION_SQL = REPO_ROOT / "db" / "migrations" / "20260525_sync_ledger_gates.sql"
VAULT = os.environ.get("KORENET_KEYVAULT_NAME", "koreconfigsa")


def _load_pg_connection_string() -> str:
    # Fleet standard is KORENET_SQL_CONNECTION_STRING (Azure SQL); the PG name
    # is kept as a fallback for legacy environments only.
    for env_name in ("KORENET_SQL_CONNECTION_STRING", "KORENET_PG_CONNECTION_STRING"):
        existing = os.environ.get(env_name, "").strip()
        if existing:
            return existing
    for name in (
        "sql-connection-string",
        "KORENET-SQL-CONNECTION-STRING",
        "ADO-SQL-CONNECTION-STRING",
        "pg-connection-string",
        "KORENET-PG-CONNECTION-STRING",
        "ADO-PG-CONNECTION-STRING",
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
        "Set KORENET_PG_CONNECTION_STRING or ensure az keyvault access to koreconfigsa"
    )


def apply(use_file: bool = False, seed_citibank: bool = True) -> dict:
    # psycopg2_connect is the schema module's pyodbc/Azure-SQL alias (PG retired).
    conn_str = _load_pg_connection_string()
    os.environ["KORENET_SQL_CONNECTION_STRING"] = conn_str
    os.environ["KORENET_PG_CONNECTION_STRING"] = conn_str  # legacy alias
    from korenet_infrastructure.persistence.sync_ledger_schema import psycopg2_connect

    db = os.environ.get("KORENET_DB_PERSISTENCE") or None
    conn = psycopg2_connect(conn_str, database=db)

    conn.autocommit = False
    cur = conn.cursor()
    try:
        if use_file and MIGRATION_SQL.is_file():
            # LEGACY PG-DIALECT FILE: db/migrations/20260525_sync_ledger_gates.sql
            # is PostgreSQL (BIGSERIAL/TIMESTAMPTZ/ON CONFLICT) and will NOT run
            # on the Azure SQL backend. Kept for PG-era forensics only; the
            # default path applies the T-SQL DDL from sync_ledger_schema.
            raise RuntimeError(
                f"{MIGRATION_SQL} is PostgreSQL-dialect; PostgreSQL is retired. "
                "Run with use_file=False to apply the T-SQL sync_ledger_schema DDL."
            )
        else:
            cur.execute(SYNC_LEDGER_FULL_DDL)
            cur.execute(SYNC_LEDGER_UPGRADE)
            cur.execute(TRANSACTIONS_UETR_SEARCH_ALTER)
            cur.execute(
                """IF NOT EXISTS (SELECT 1 FROM persistence_schema_migrations WHERE migration_id = ?)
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
        "source": str(MIGRATION_SQL) if use_file else "sync_ledger_schema.py",
        "seededService": CITIBANK_PACS008_SERVICE if seed_citibank else None,
    }


def main() -> int:
    result = apply()
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
