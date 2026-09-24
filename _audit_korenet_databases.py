"""Read-only inventory of every KoreNet PostgreSQL database.

Runs inside a pod that has KORENET_PG_CONNECTION_STRING. Prints JSON lines only;
credentials and data values are never emitted.
"""

from __future__ import annotations

import json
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
                )
                row["tableCount"] = cur.fetchone()[0]

                cur.execute(
                    "SELECT count(*) FROM information_schema.columns "
                    "WHERE table_schema='public'"
                )
                row["columnCount"] = cur.fetchone()[0]

                cur.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_type='BASE TABLE' "
                    "AND table_name ILIKE '%migration%' ORDER BY table_name"
                )
                migration_tables = [r[0] for r in cur.fetchall()]
                row["migrationTables"] = migration_tables
                migration_counts: dict[str, int | str] = {}
                for table in migration_tables:
                    try:
                        cur.execute(
                            'SELECT count(*) FROM "{}"'.format(table.replace('"', '""'))
                        )
                        migration_counts[table] = cur.fetchone()[0]
                    except Exception as exc:  # read-only diagnostics
                        conn.rollback()
                        migration_counts[table] = "ERR:" + type(exc).__name__
                row["migrationRows"] = migration_counts

                cur.execute(
                    "SELECT table_name FROM information_schema.columns "
                    "WHERE table_schema='public' AND column_name='settlement_status' "
                    "ORDER BY table_name"
                )
                row["settlementStatusTables"] = [r[0] for r in cur.fetchall()]

                cur.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_name IN "
                    "('transactions','ledger_records','audit_trail','metadata') "
                    "ORDER BY table_name"
                )
                row["coreTables"] = [r[0] for r in cur.fetchall()]
    except Exception as exc:  # report database-level errors without DSN values
        row["error"] = type(exc).__name__ + ": " + str(exc).splitlines()[0][:160]
    print(json.dumps(row, sort_keys=True))
