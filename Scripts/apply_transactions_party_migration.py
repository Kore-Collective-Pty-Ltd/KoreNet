#!/usr/bin/env python3
"""Apply the transaction party/reference DDL to the consolidated KoreNetProd DB.

PostgreSQL is retired. The canonical T-SQL now lives in
``korenet_infrastructure.persistence.sync_ledger_schema``
(``TRANSACTIONS_PARTY_REFERENCE_ALTER``) — the historical
``db/migrations/20260617_transaction_party_references.sql`` file is
PostgreSQL DDL and is only executed when its contents are actually T-SQL.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    TRANSACTIONS_PARTY_REFERENCE_ALTER,
    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
    pyodbc_connect,
    resolve_sql_connection_string,
    sync_ledger_database_name,
)

MIGRATION_SQL = REPO_ROOT / "db" / "migrations" / "20260617_transaction_party_references.sql"
VAULT = os.environ.get("KORENET_KEYVAULT_NAME", "koreconfigsa")
_SQL_SECRET_KEYS = (
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "AZURE_SQL_CONNECTION_STRING",
    "ConnectionStrings__KoreNetDb",
)

# PostgreSQL-only markers — if the legacy .sql file still carries these it
# must not be executed against Azure SQL; fall back to the inline T-SQL.
_PG_MARKERS = re.compile(
    r"(?i)(CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS|CREATE\s+INDEX\s+IF\s+NOT\s+EXISTS|"
    r"BIGSERIAL|SERIAL\b|ON\s+CONFLICT|::|\bDO\s+\$\$|to_jsonb|TIMESTAMPTZ|\bNOW\(\)|"
    r"ADD\s+COLUMN\s+IF\s+NOT\s+EXISTS)"
)


def _load_sql_connection_string() -> str:
    existing = resolve_sql_connection_string().strip()
    if existing:
        return existing
    try:
        ns = os.environ.get("KORENET_SECRET_NAMESPACE", "default")
        for key in _SQL_SECRET_KEYS:
            out = subprocess.check_output(
                [
                    "kubectl",
                    "get",
                    "secret",
                    "korenet-sql-connection",
                    "-n",
                    ns,
                    "-o",
                    f"jsonpath={{.data.{key}}}",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
            )
            if out:
                return base64.b64decode(out).decode("utf-8").strip()
    except Exception:
        pass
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
        "ConnectionStrings__*) or ensure kubectl/az keyvault access"
    )


def apply(*, use_file: bool = True, backfill: bool = False) -> dict:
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
        if file_sql and not _PG_MARKERS.search(file_sql):
            source = str(MIGRATION_SQL)
            cur.execute(file_sql)
        else:
            if file_sql:
                source = "sync_ledger_schema.py (legacy .sql file is PostgreSQL; skipped)"
            cur.execute(TRANSACTIONS_PARTY_REFERENCE_ALTER)
            cur.execute(
                """IF NOT EXISTS (SELECT 1 FROM persistence_schema_migrations
                                  WHERE migration_id = ?)
                   INSERT INTO persistence_schema_migrations (migration_id, description)
                   VALUES (?, ?)""",
                (
                    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
                    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
                    "Applied via apply_transactions_party_migration.py",
                ),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    result = {
        "migrationId": TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
        "applied": True,
        "source": source,
        "database": db,
    }
    if backfill:
        from backfill_gfo36_transaction_parties import backfill as run_backfill

        result["backfill"] = run_backfill(dry_run=False)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply transaction party/reference migration")
    parser.add_argument("--backfill", action="store_true", help="Backfill GFO-36 rows after migrate")
    parser.add_argument("--inline-ddl", action="store_true", help="Use Python DDL instead of SQL file")
    args = parser.parse_args()
    result = apply(use_file=not args.inline_ddl, backfill=args.backfill)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
