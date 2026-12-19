<<<<<<< origin/main
"""Read-only inventory of every KoreNet PostgreSQL database.

Runs inside a pod that has KORENET_PG_CONNECTION_STRING. Prints JSON lines only;
credentials and data values are never emitted.
=======
"""Read-only inventory of every KoreNet Azure SQL schema.

The former per-database PostgreSQL estate is consolidated into ONE Azure SQL
database with one schema per source domain (db/azure-sql/010/011/012), so this
inventory walks schemas instead of databases. Connection comes from
KORENET_SQL_CONNECTION_STRING via Scripts/_sql_env.py (fail-closed when unset).
Prints JSON lines only; credentials and data values are never emitted.
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
"""

from __future__ import annotations

import json
<<<<<<< origin/main
import os

import psycopg2


def parse_ado(raw: str) -> dict[str, str]:
    mapping = {
        "host": "host",
        "port": "port",
        "database": "dbname",
        "initial catalog": "dbname",
        "username": "user",
        "user id": "user",
        "userid": "user",
        "password": "password",
        "ssl mode": "sslmode",
        "sslmode": "sslmode",
    }
    result: dict[str, str] = {}
    for chunk in raw.split(";"):
        if "=" not in chunk:
            continue
        key, _, value = chunk.partition("=")
        target = mapping.get(key.strip().lower())
        if not target:
            continue
        value = value.strip()
        if target == "sslmode":
            value = value.lower()
        result[target] = value
    return result


raw = os.environ.get("KORENET_PG_CONNECTION_STRING", "")
if not raw:
    raise SystemExit("KORENET_PG_CONNECTION_STRING is not configured")
base = parse_ado(raw)
if not {"host", "user", "password"} <= base.keys():
    raise SystemExit("KORENET_PG_CONNECTION_STRING is not a supported ADO.NET DSN")

admin = dict(base)
admin["dbname"] = base.get("dbname", "postgres")
with psycopg2.connect(connect_timeout=10, **admin) as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT datname FROM pg_database "
            "WHERE datistemplate = false AND datname LIKE 'korenet%' ORDER BY datname"
        )
        databases = [row[0] for row in cur.fetchall()]

for dbname in databases:
    row: dict[str, object] = {"database": dbname}
    params = dict(base)
    params["dbname"] = dbname
    try:
        with psycopg2.connect(connect_timeout=10, **params) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*) FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_type='BASE TABLE'"
=======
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
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                )
                row["tableCount"] = cur.fetchone()[0]

                cur.execute(
<<<<<<< origin/main
                    "SELECT count(*) FROM information_schema.columns "
                    "WHERE table_schema='public'"
=======
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA=?",
                    (schema,),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                )
                row["columnCount"] = cur.fetchone()[0]

                cur.execute(
<<<<<<< origin/main
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_type='BASE TABLE' "
                    "AND table_name ILIKE '%migration%' ORDER BY table_name"
=======
                    "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE' "
                    "AND LOWER(TABLE_NAME) LIKE '%migration%' ORDER BY TABLE_NAME",
                    (schema,),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                )
                migration_tables = [r[0] for r in cur.fetchall()]
                row["migrationTables"] = migration_tables
                migration_counts: dict[str, int | str] = {}
                for table in migration_tables:
                    try:
                        cur.execute(
<<<<<<< origin/main
                            'SELECT count(*) FROM "{}"'.format(table.replace('"', '""'))
=======
                            "SELECT COUNT(*) FROM {}.{}".format(_q(schema), _q(table))
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                        )
                        migration_counts[table] = cur.fetchone()[0]
                    except Exception as exc:  # read-only diagnostics
                        conn.rollback()
                        migration_counts[table] = "ERR:" + type(exc).__name__
                row["migrationRows"] = migration_counts

                cur.execute(
<<<<<<< origin/main
                    "SELECT table_name FROM information_schema.columns "
                    "WHERE table_schema='public' AND column_name='settlement_status' "
                    "ORDER BY table_name"
=======
                    "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA=? AND COLUMN_NAME='settlement_status' "
                    "ORDER BY TABLE_NAME",
                    (schema,),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                )
                row["settlementStatusTables"] = [r[0] for r in cur.fetchall()]

                cur.execute(
<<<<<<< origin/main
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_name IN "
                    "('transactions','ledger_records','audit_trail','metadata') "
                    "ORDER BY table_name"
                )
                row["coreTables"] = [r[0] for r in cur.fetchall()]
    except Exception as exc:  # report database-level errors without DSN values
=======
                    "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_SCHEMA=? AND TABLE_NAME IN "
                    "('transactions','ledger_records','audit_trail','metadata') "
                    "ORDER BY TABLE_NAME",
                    (schema,),
                )
                row["coreTables"] = [r[0] for r in cur.fetchall()]
    except Exception as exc:  # report schema-level errors without DSN values
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        row["error"] = type(exc).__name__ + ": " + str(exc).splitlines()[0][:160]
    print(json.dumps(row, sort_keys=True))
