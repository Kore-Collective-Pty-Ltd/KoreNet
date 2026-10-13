#!/usr/bin/env python3
"""Seed Citibank PACS.008 sync gate rows (uses canonical sync_ledger_schema)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    CITIBANK_PACS008_SERVICE,
    SYNC_LEDGER_FULL_DDL,
    SYNC_LEDGER_UPGRADE,
    TRANSACTIONS_UETR_SEARCH_ALTER,
    pyodbc_connect,
    seed_service_sync_gates_sql,
    seed_service_uetr_sql,
)


def _pg_database() -> str:
    return os.environ.get("KORENET_DB_PERSISTENCE", "").strip() or None  # type: ignore[return-value]


def seed_sync(
    service_name: str = CITIBANK_PACS008_SERVICE,
    *,
    uetr: str | None = None,
    correlation_id: str | None = None,
) -> dict:
    conn_str = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not conn_str:
        raise RuntimeError("KORENET_SQL_CONNECTION_STRING is required")

    db = _pg_database()
    conn = pyodbc_connect(conn_str, database=db)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SYNC_LEDGER_FULL_DDL)
    cur.execute(SYNC_LEDGER_UPGRADE)
    cur.execute(TRANSACTIONS_UETR_SEARCH_ALTER)

    if uetr:
        statements = seed_service_uetr_sql(
            service_name,
            uetr,
            correlation_id=correlation_id,
        )
    else:
        statements = seed_service_sync_gates_sql(service_name)

    for sql, args in statements:
        cur.execute(sql, args)

    cur.execute(
        """SELECT COUNT(*) FILTER (WHERE sync_status = 'SYNCED'),
                  COUNT(*) FILTER (WHERE sync_status = 'PENDING'),
                  COUNT(*) FILTER (WHERE sync_status = 'FAILED')
           FROM uetr_sync_ledger WHERE service_name = ?""",
        (service_name,),
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    synced, pending, failed = (row or (0, 0, 0))
    return {
        "serviceName": service_name,
        "database": db or "(from connection string)",
        "seeded": True,
        "uetr": uetr,
        "correlationId": correlation_id,
        "uetrLedger": {"synced": synced, "pending": pending, "failed": failed},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Citibank PACS.008 sync gates")
    parser.add_argument("--uetr", help="Payment UETR to mark SYNCED in uetr_sync_ledger")
    parser.add_argument("--correlation-id", default=os.environ.get("CORRELATION_ID", ""))
    args = parser.parse_args()
    result = seed_sync(
        uetr=(args.uetr or "").strip() or None,
        correlation_id=(args.correlation_id or "").strip() or None,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
