#!/usr/bin/env python3
"""Apply the identifier-sync searchable-identifier DDL to KoreNetProd.

PostgreSQL is retired. The canonical T-SQL now lives in
``korenet_infrastructure.persistence.identifier_schema``
(``IDENTIFIER_SYNC_FULL_DDL``) — the historical
``db/migrations/20260527_identifier_sync_searchable.sql`` file is PostgreSQL
DDL and is only executed when its contents are actually T-SQL.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.identifier_schema import (  # noqa: E402
    IDENTIFIER_SYNC_FULL_DDL,
    IDENTIFIER_SYNC_MIGRATION_ID,
)
from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    pyodbc_connect,
    resolve_sql_connection_string,
    sync_ledger_database_name,
)

MIGRATION_SQL = REPO_ROOT / "db" / "migrations" / "20260527_identifier_sync_searchable.sql"

# PostgreSQL-only markers — if the legacy .sql file still carries these it
# must not be executed against Azure SQL; fall back to the inline T-SQL.
_PG_MARKERS = re.compile(
    r"(?i)(CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS|CREATE\s+INDEX\s+IF\s+NOT\s+EXISTS|"
    r"BIGSERIAL|SERIAL\b|ON\s+CONFLICT|::|\bDO\s+\$\$|to_jsonb|TIMESTAMPTZ|\bNOW\(\))"
)


def apply() -> dict:
    conn_str = resolve_sql_connection_string().strip()
    if not conn_str:
        raise RuntimeError(
            "Set KORENET_SQL_CONNECTION_STRING (or SQL_CONNECTION_STRING / "
            "ConnectionStrings__*)"
        )

    conn = pyodbc_connect(conn_str, database=sync_ledger_database_name())
    conn.autocommit = False
    cur = conn.cursor()
    source = "identifier_schema.py (IDENTIFIER_SYNC_FULL_DDL)"
    try:
        file_sql = ""
        if MIGRATION_SQL.is_file():
            file_sql = MIGRATION_SQL.read_text(encoding="utf-8")
        if file_sql and not _PG_MARKERS.search(file_sql):
            source = str(MIGRATION_SQL)
            cur.execute(file_sql)
        else:
            if file_sql:
                source = (
                    "identifier_schema.py (legacy .sql file is PostgreSQL; skipped)"
                )
            cur.execute(IDENTIFIER_SYNC_FULL_DDL)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    return {
        "migrationId": IDENTIFIER_SYNC_MIGRATION_ID,
        "applied": True,
        "source": source,
        "database": sync_ledger_database_name(),
    }


def main() -> int:
    print(json.dumps(apply(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
