"""Read-only cross-schema inventory for treasury/vault-related records.

Runs with KORENET_SQL_CONNECTION_STRING (resolved by Scripts/_sql_env.py,
fail-closed when unset). The former per-database PostgreSQL estate is one Azure
SQL database with per-domain schemas (db/azure-sql/010/011/012), so schemas
replace databases. Emits JSON lines containing metadata, exact row counts, and
identity-term match counts only. No secret, account, balance, or row values are
printed.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

PATTERN = re.compile(
    r"vault|treasury|escrow|insurance|card|wallet|pipeline|dragon", re.I
)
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
                )
                tables = [r[0] for r in cur.fetchall() if PATTERN.search(r[0])]
                for table in tables:
                    cur.execute(
                        "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
                        "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
                        (schema, table),
                    )
                    columns = [(r[0], r[1]) for r in cur.fetchall()]
                    ref = f"{_q(schema)}.{_q(table)}"
                    cur.execute(f"SELECT COUNT_BIG(*) FROM {ref}")
                    count = cur.fetchone()[0]
                    text_cols = [
                        name
                        for name, dtype in columns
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
                            matched = cur.fetchone()[0]
                            if matched:
                                matches[term] = matched
                    print(
                        json.dumps(
                            {
                                "database": database,
                                "schema": schema,
                                "table": table,
                                "rowCount": count,
                                "columns": [name for name, _ in columns],
                                "identityMatches": matches,
                            },
                            sort_keys=True,
                        )
                    )
    except Exception as exc:
        print(
            json.dumps(
                {
                    "database": database,
                    "schema": schema,
                    "error": type(exc).__name__ + ": " + str(exc).splitlines()[0][:140],
                }
            )
        )
