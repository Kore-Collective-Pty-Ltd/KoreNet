"""Read-only cross-database inventory for treasury/vault-related records.

Runs inside a pod with KORENET_PG_CONNECTION_STRING. Emits JSON lines containing
metadata, exact row counts, and identity-term match counts only. No secret,
account, balance, or row values are printed.
"""

from __future__ import annotations

import json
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
                )
                tables = [r[0] for r in cur.fetchall() if PATTERN.search(r[0])]
                for table in tables:
                    cur.execute(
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
                            matched = cur.fetchone()[0]
                            if matched:
                                matches[term] = matched
                    print(json.dumps({
                        "database": dbname,
                        "table": table,
                        "rowCount": count,
                        "columns": [name for name, _ in columns],
                        "identityMatches": matches,
                    }, sort_keys=True))
    except Exception as exc:
        print(json.dumps({"database": dbname, "error": type(exc).__name__ + ": " + str(exc).splitlines()[0][:140]}))
