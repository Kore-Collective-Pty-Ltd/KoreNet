<<<<<<< origin/main
"""Read-only cross-database inventory for treasury/vault-related records.

Runs inside a pod with KORENET_PG_CONNECTION_STRING. Emits JSON lines containing
metadata, exact row counts, and identity-term match counts only. No secret,
account, balance, or row values are printed.
=======
"""Read-only cross-schema inventory for treasury/vault-related records.

Runs with KORENET_SQL_CONNECTION_STRING (resolved by Scripts/_sql_env.py,
fail-closed when unset). The former per-database PostgreSQL estate is one Azure
SQL database with per-domain schemas (db/azure-sql/010/011/012), so schemas
replace databases. Emits JSON lines containing metadata, exact row counts, and
identity-term match counts only. No secret, account, balance, or row values are
printed.
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
"""

from __future__ import annotations

import json
<<<<<<< origin/main
import os
import re

import psycopg2
from psycopg2 import sql

PATTERN = re.compile(r"vault|treasury|escrow|insurance|card|wallet|pipeline|dragon", re.I)
TERMS = ["guy", "bryan", "kcsa", "dragon", "pipeline"]


def parse_ado(raw: str) -> dict[str, str]:
    mapping = {
        "host": "host", "port": "port", "database": "dbname",
        "initial catalog": "dbname", "username": "user", "user id": "user",
        "userid": "user", "password": "password", "ssl mode": "sslmode",
        "sslmode": "sslmode",
    }
    result: dict[str, str] = {}
    for chunk in raw.split(";"):
        if "=" not in chunk:
            continue
        key, _, value = chunk.partition("=")
        target = mapping.get(key.strip().lower())
        if target:
            result[target] = value.strip().lower() if target == "sslmode" else value.strip()
    return result


base = parse_ado(os.environ.get("KORENET_PG_CONNECTION_STRING", ""))
if not {"host", "user", "password"} <= base.keys():
    raise SystemExit("supported KORENET_PG_CONNECTION_STRING is required")

admin = dict(base)
admin["dbname"] = base.get("dbname", "postgres")
with psycopg2.connect(connect_timeout=10, **admin) as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT datname FROM pg_database WHERE datistemplate=false "
            "AND datname LIKE 'korenet%' ORDER BY datname"
        )
        databases = [r[0] for r in cur.fetchall()]

for dbname in databases:
    params = dict(base)
    params["dbname"] = dbname
    try:
        with psycopg2.connect(connect_timeout=10, **params) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_type='BASE TABLE' "
                    "ORDER BY table_name"
=======
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

PATTERN = re.compile(r"vault|treasury|escrow|insurance|card|wallet|pipeline|dragon", re.I)
TERMS = ["guy", "bryan", "kcsa", "dragon", "pipeline"]
# Azure SQL character types (json/jsonb are stored as NVARCHAR(MAX)).
TEXT_TYPES = {"nvarchar", "varchar", "nchar", "char", "ntext", "text"}


def _q(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


with connect(timeout=10) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT DB_NAME()")
        database = cur.fetchone()[0]
        cur.execute(
            "SELECT name FROM sys.schemas "
            "WHERE name NOT IN ('sys','INFORMATION_SCHEMA','guest') "
            "AND name NOT LIKE 'db[_]%' ORDER BY name"
        )
        schemas = [r[0] for r in cur.fetchall()]

for schema in schemas:
    try:
        with connect(timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE' "
                    "ORDER BY TABLE_NAME",
                    (schema,),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                )
                tables = [r[0] for r in cur.fetchall() if PATTERN.search(r[0])]
                for table in tables:
                    cur.execute(
<<<<<<< origin/main
                        "SELECT column_name, data_type FROM information_schema.columns "
                        "WHERE table_schema='public' AND table_name=%s ORDER BY ordinal_position",
                        (table,),
                    )
                    columns = cur.fetchall()
                    cur.execute(
                        sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
                    )
                    count = cur.fetchone()[0]
                    text_cols = [
                        name for name, dtype in columns
                        if dtype in {"text", "character varying", "character", "json", "jsonb"}
                    ]
                    matches: dict[str, int] = {}
                    if count and text_cols:
                        combined = sql.SQL(" || ' ' || ").join(
                            sql.SQL("COALESCE(CAST({} AS text), '')").format(sql.Identifier(c))
                            for c in text_cols
                        )
                        for term in TERMS:
                            query = sql.SQL("SELECT count(*) FROM {} WHERE ({}) ILIKE %s").format(
                                sql.Identifier(table), combined
                            )
                            cur.execute(query, ("%" + term + "%",))
=======
                        "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
                        "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
                        (schema, table),
                    )
                    columns = [(r[0], r[1]) for r in cur.fetchall()]
                    ref = f"{_q(schema)}.{_q(table)}"
                    cur.execute(f"SELECT COUNT_BIG(*) FROM {ref}")
                    count = cur.fetchone()[0]
                    text_cols = [
                        name for name, dtype in columns
                        if str(dtype).lower() in TEXT_TYPES
                    ]
                    matches: dict[str, int] = {}
                    if count and text_cols:
                        combined = " + N' ' + ".join(
                            f"COALESCE(CAST({_q(c)} AS NVARCHAR(MAX)), N'')"
                            for c in text_cols
                        )
                        for term in TERMS:
                            cur.execute(
                                f"SELECT COUNT_BIG(*) FROM {ref} WHERE LOWER({combined}) LIKE ?",
                                ("%" + term.lower() + "%",),
                            )
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                            matched = cur.fetchone()[0]
                            if matched:
                                matches[term] = matched
                    print(json.dumps({
<<<<<<< origin/main
                        "database": dbname,
=======
                        "database": database,
                        "schema": schema,
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                        "table": table,
                        "rowCount": count,
                        "columns": [name for name, _ in columns],
                        "identityMatches": matches,
                    }, sort_keys=True))
    except Exception as exc:
<<<<<<< origin/main
        print(json.dumps({"database": dbname, "error": type(exc).__name__ + ": " + str(exc).splitlines()[0][:140]}))
=======
        print(json.dumps({"database": database, "schema": schema, "error": type(exc).__name__ + ": " + str(exc).splitlines()[0][:140]}))
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
