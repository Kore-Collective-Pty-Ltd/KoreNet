#!/usr/bin/env python3
"""Populate sync gate tables for all KoreNet services (fail-closed seed state).

W21-MICRO truthNote: PostgreSQL is retired. pyodbc_connect /
normalize_pg_* names are back-compat aliases in
korenet_infrastructure.persistence.sync_ledger_schema resolving to the
pyodbc/Azure-SQL path; seeds write UNVERIFIED/NULL (never-measured) state,
not SYNCED. Connection string: KORENET_SQL_CONNECTION_STRING preferred,
KORENET_PG_CONNECTION_STRING legacy fallback.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    CITIBANK_PACS008_SERVICE,
    SYNC_LEDGER_FULL_DDL,
    SYNC_LEDGER_UPGRADE,
    TRANSACTIONS_UETR_SEARCH_ALTER,
    pyodbc_connect,
    seed_service_sync_gates_sql,
)

FLEET_SERVICES = [
    "citibank-pacs008-sovereign-stack",
    "morgan-stanley-pacs008-sovereign-stack",
    "engines_router",
    "KoreOrchestrator",
    "KoreSettlement",
    "KoreVault",
    "KoreRouter",
    "KorePulse",
    "Sentinel",
    "Watchdog",
    "KORS",
    "Treasury",
    "KoreLedger",
    "KoreSwiftNet",
    "LICK",
    "RailSync",
    "ULL",
    "GBCC",
    "KoreChain",
]

VAULT = os.environ.get("KORENET_KEYVAULT_NAME", "koreconfigsa")
AZ = os.environ.get(
    "AZ_CLI",
    r"C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd",
)


def _load_pg() -> str:
    for env_name in ("KORENET_SQL_CONNECTION_STRING", "KORENET_PG_CONNECTION_STRING"):
        existing = os.environ.get(env_name, "").strip()
        if existing:
            return existing
    for name in (
        "sql-connection-string",
        "KORENET-SQL-CONNECTION-STRING",
        "pg-connection-string",
        "KORENET-PG-CONNECTION-STRING",
    ):
        proc = subprocess.run(
            [
                AZ,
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
            timeout=60,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    raise RuntimeError("KORENET_PG_CONNECTION_STRING not available")


def populate(services: list[str] | None = None) -> dict:
    # pyodbc_connect is the schema module's pyodbc/Azure-SQL alias (PG retired).
    services = services or FLEET_SERVICES
    if CITIBANK_PACS008_SERVICE not in services:
        services = [CITIBANK_PACS008_SERVICE, *services]

    from korenet_infrastructure.persistence.sync_ledger_schema import (
        normalize_sql_connection_string,
        sync_ledger_database_name,
    )

    pg = normalize_sql_connection_string(_load_pg())
    os.environ["KORENET_SQL_CONNECTION_STRING"] = pg
    os.environ["KORENET_PG_CONNECTION_STRING"] = pg  # legacy alias
    conn = pyodbc_connect(pg, database=sync_ledger_database_name())
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SYNC_LEDGER_FULL_DDL)
    cur.execute(SYNC_LEDGER_UPGRADE)
    cur.execute(TRANSACTIONS_UETR_SEARCH_ALTER)

    populated: list[str] = []
    for svc in services:
        for sql, args in seed_service_sync_gates_sql(svc):
            cur.execute(sql, args)
        populated.append(svc)

    cur.execute(
        "SELECT service_name, COUNT(*) FROM uetr_sync_ledger GROUP BY service_name ORDER BY service_name"
    )
    counts = {row[0]: row[1] for row in cur.fetchall()}
    cur.close()
    conn.close()
    return {"populatedServices": populated, "uetrRowCounts": counts}


def main() -> int:
    result = populate()
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
