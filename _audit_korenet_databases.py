"""Read-only inventory of every KoreNet Azure SQL schema.

The former per-database PostgreSQL estate is consolidated into ONE Azure SQL
database with one schema per source domain (db/azure-sql/010/011/012), so this
inventory walks schemas instead of databases. Connection comes from
KORENET_SQL_CONNECTION_STRING via Scripts/_sql_env.py (fail-closed when unset).
Prints JSON lines only; credentials and data values are never emitted.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402


def _q(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


with connect(timeout=10) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT DB_NAME()")
        database = cur.fetchone()[0]
        cur.execute(
            "SELECT name FROM sys.schemas "
            "WHERE name NOT IN ('sys', 'INFORMATION_SCHEMA', 'guest') "
            "AND name NOT LIKE 'db[_]%' ORDER BY name"
        )
        schemas = [row[0] for row in cur.fetchall()]

for schema in schemas:
    row: dict[str, object] = {"database": database, "schema": schema}
    try:
        with connect(timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE'",
                    (schema,),
                )
                row["tableCount"] = cur.fetchone()[0]

                cur.execute(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA=?",
                    (schema,),
                )
                row["columnCount"] = cur.fetchone()[0]

                cur.execute(
                    "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE' "
                    "AND LOWER(TABLE_NAME) LIKE '%migration%' ORDER BY TABLE_NAME",
                    (schema,),
                )
                migration_tables = [r[0] for r in cur.fetchall()]
                row["migrationTables"] = migration_tables
                migration_counts: dict[str, int | str] = {}
                for table in migration_tables:
                    try:
                        cur.execute(
                            "SELECT COUNT(*) FROM {}.{}".format(_q(schema), _q(table))
                        )
                        migration_counts[table] = cur.fetchone()[0]
                    except Exception as exc:  # read-only diagnostics
                        conn.rollback()
                        migration_counts[table] = "ERR:" + type(exc).__name__
                row["migrationRows"] = migration_counts

                cur.execute(
                    "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA=? AND COLUMN_NAME='settlement_status' "
                    "ORDER BY TABLE_NAME",
                    (schema,),
                )
                row["settlementStatusTables"] = [r[0] for r in cur.fetchall()]

                cur.execute(
                    "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_SCHEMA=? AND TABLE_NAME IN "
                    "('transactions','ledger_records','audit_trail','metadata') "
                    "ORDER BY TABLE_NAME",
                    (schema,),
                )
                row["coreTables"] = [r[0] for r in cur.fetchall()]
    except Exception as exc:  # report schema-level errors without DSN values
        row["error"] = type(exc).__name__ + ": " + str(exc).splitlines()[0][:160]
    print(json.dumps(row, sort_keys=True))
