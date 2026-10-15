#!/usr/bin/env python3
"""Create the KoreNet per-domain schemas that do not exist yet.

KoreNet.Persistence splits its schema across domain schemas inside the
consolidated ``KoreNetProd`` Azure SQL database (see
``korenet_infrastructure/persistence/sql_database.py`` ``_get_schema_for_database``).
Five of them were never created on the server, so every connection for those
domains fails and their tables can never be initialised:

    auth        auth_users, auth_tokens, auth_events, repair_scans, repair_results
    entities    entity_profiles, entity_accounts, internet_banking_profiles,
                internet_banking_account_bindings, vault_pairings
    fx          fx_settlements, fx_rate_cache
    monitoring  monitoring_alerts, monitoring_metrics
    swift       swift_messages, gpi_trackers

Only the schemas are created here. The application initialises its own tables
on first connect via an idempotent ``IF OBJECT_ID(...) IS NULL`` batch, so no
DDL for tables is duplicated in this migration.

CREATE SCHEMA cannot run inside a transaction in SQL Server, hence a Python
migration with autocommit and an explicit ``sys.schemas`` existence check.
Re-running is a no-op.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    pyodbc_connect,
)

# Mirrors the DB_* defaults in korenet_infrastructure/persistence/sql_database.py.
REQUIRED_SCHEMAS = [
    os.environ.get("KORENET_SCHEMA_AUTH", "auth"),
    os.environ.get("KORENET_SCHEMA_ENTITIES", "entities"),
    os.environ.get("KORENET_SCHEMA_FX", "fx"),
    os.environ.get("KORENET_SCHEMA_MONITORING", "monitoring"),
    os.environ.get("KORENET_SCHEMA_SWIFT", "swift"),
]
_SCHEMA_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")


def _validate_schema(schema: str) -> str:
    if not _SCHEMA_IDENTIFIER.fullmatch(schema):
        raise ValueError(f"Invalid Azure SQL schema identifier: {schema!r}")
    return schema


def _admin_conn_string() -> str:
    conn_str = os.environ.get("KORENET_SQL_ADMIN_CONNECTION_STRING") or os.environ.get(
        "KORENET_SQL_CONNECTION_STRING"
    )
    if not conn_str:
        raise SystemExit(
            "KORENET_SQL_ADMIN_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING) "
            "must be set; refusing to guess database credentials."
        )
    return conn_str


def main() -> int:
    conn = pyodbc_connect(_admin_conn_string())
    # CREATE SCHEMA is not transactional in SQL Server.
    conn.autocommit = True
    created, existing = [], []
    try:
        cur = conn.cursor()
        for configured_schema in REQUIRED_SCHEMAS:
            schema = _validate_schema(configured_schema)
            cur.execute(
                "SELECT 1 FROM sys.schemas WHERE name = ?", (schema,)
            )
            if cur.fetchone():
                existing.append(schema)
                continue
            cur.execute(f"CREATE SCHEMA [{schema}]")
            created.append(schema)
    finally:
        conn.close()

    for name in existing:
        print(f"  already present: {name}")
    for name in created:
        print(f"  CREATED        : {name}")
    print(f"  created={len(created)} existing={len(existing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
