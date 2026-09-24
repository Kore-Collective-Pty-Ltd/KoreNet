#!/usr/bin/env python3
"""Create the KoreNet per-domain databases that do not exist yet.

KoreNet.Persistence splits its schema across ten databases (see
``korenet_infrastructure/persistence/pg_database.py`` ``_get_schema_for_database``).
Five of them were never created on the server, so every connection for those
domains fails and their tables can never be initialised:

    korenet_auth        auth_users, auth_tokens, auth_events, repair_scans, repair_results
    korenet_entities    entity_profiles, entity_accounts, internet_banking_profiles,
                        internet_banking_account_bindings, vault_pairings
    korenet_fx          fx_settlements, fx_rate_cache
    korenet_monitoring  monitoring_alerts, monitoring_metrics
    korenet_swift       swift_messages, gpi_trackers

Only the databases are created here. The application initialises its own tables
on first connect via an advisory-locked, idempotent ``CREATE TABLE IF NOT EXISTS``
batch, so no DDL for tables is duplicated in this migration.

CREATE DATABASE cannot run inside a transaction and Postgres has no
IF NOT EXISTS form for it, hence a Python migration with autocommit and an
explicit pg_database existence check. Re-running is a no-op.
"""

from __future__ import annotations

import os
import sys

import psycopg2
from psycopg2 import sql
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

# Mirrors the DB_* defaults in korenet_infrastructure/persistence/pg_database.py.
REQUIRED_DATABASES = [
    os.environ.get("KORENET_DB_AUTH", "korenet_auth"),
    os.environ.get("KORENET_DB_ENTITIES", "korenet_entities"),
    os.environ.get("KORENET_DB_FX", "korenet_fx"),
    os.environ.get("KORENET_DB_MONITORING", "korenet_monitoring"),
    os.environ.get("KORENET_DB_SWIFT", "korenet_swift"),
]


def _admin_dsn() -> str:
    dsn = os.environ.get("KORENET_PG_ADMIN_CONNECTION_STRING") or os.environ.get(
        "KORENET_PG_CONNECTION_STRING"
    )
    if not dsn:
        raise SystemExit(
            "KORENET_PG_ADMIN_CONNECTION_STRING (or KORENET_PG_CONNECTION_STRING) "
            "must be set; refusing to guess database credentials."
        )
    return dsn


def main() -> int:
    conn = psycopg2.connect(_admin_dsn())
    # CREATE DATABASE is not transactional.
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    created, existing = [], []
    try:
        with conn.cursor() as cur:
            for dbname in REQUIRED_DATABASES:
                cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,))
                if cur.fetchone():
                    existing.append(dbname)
                    continue
                cur.execute(
                    sql.SQL("CREATE DATABASE {}").format(sql.Identifier(dbname))
                )
                created.append(dbname)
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
