#!/usr/bin/env python3
"""Read-only MQSGA catalogue inventory, not an independent certification.

The former automated review and conclusion path is intentionally removed:
a database valid flag is not an authenticated independent review receipt.
Only an authorized independent auditor using the governed assurance interface
may record reviews or conclude engagements. This runner never writes audit
records, seeds the catalogue, or reports certification.
"""

import json
import os
import struct
import sys
from datetime import datetime, timezone

SQL_SERVER = os.environ.get(
    "MQSGA_SQL_SERVER", "tcp:korenet-sql-san-prod.database.windows.net,1433"
)
SQL_DATABASE = os.environ.get("MQSGA_SQL_DATABASE", "KoreNetProd")
SQL_CONN_STR = os.environ.get("KORENET_SQL_CONNECTION_STRING", "")
SQL_TOKEN = os.environ.get("SQL_ACCESS_TOKEN", "")
RESULTS_PATH = os.environ.get("MQSGA_RESULTS_PATH", "mqsga-certification-results.json")
LOG_PATH = os.environ.get("MQSGA_LOG_PATH", "mqsga-certification.log")


def connect_sql():
    import pyodbc

    if SQL_CONN_STR and SQL_TOKEN:
        raise RuntimeError("Configure exactly one SQL authentication method")
    if SQL_CONN_STR:
        return pyodbc.connect(SQL_CONN_STR, timeout=30, readonly=True)
    if not SQL_TOKEN:
        raise RuntimeError("No SQL authentication configured")
    token = SQL_TOKEN.encode("utf-16-le")
    drivers = pyodbc.drivers()
    driver = next(
        (
            d
            for d in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server")
            if d in drivers
        ),
        None,
    )
    if not driver:
        raise RuntimeError("Microsoft ODBC SQL Server driver required")
    conn_str = (
        f"Driver={{{driver}}};Server={SQL_SERVER};Database={SQL_DATABASE};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
    )
    return pyodbc.connect(
        conn_str,
        attrs_before={1256: struct.pack(f"<I{len(token)}s", len(token), token)},
        timeout=30,
        readonly=True,
    )


def discover_capabilities(cur):
    cur.execute(
        "SELECT capability_id FROM certification.omega_capabilities "
        "ORDER BY capability_id"
    )
    registered = [row[0] for row in cur.fetchall()]
    requested = {
        item.strip()
        for item in os.environ.get("MQSGA_CAPABILITIES", "").split(",")
        if item.strip()
    }
    if not registered or len(registered) != len(set(registered)):
        raise RuntimeError("Empty or duplicate catalogue inventory")
    if requested - set(registered):
        raise RuntimeError("Requested capability is not registered")
    return [item for item in registered if not requested or item in requested]


def main():
    # Explicit opt-in to diagnostics; no mutation mode is supported.
    if os.environ.get("MQSGA_DRY_RUN", "").lower() not in ("1", "true", "yes"):
        print("BLOCKED: independent MQSGA review is required", file=sys.stderr)
        return 2
    conn = connect_sql()
    try:
        capabilities = discover_capabilities(conn.cursor())
    finally:
        conn.close()
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "READ_ONLY_INVENTORY",
        "certification": "NOT_EVIDENCED",
        "capabilities": len(capabilities),
        "results": [
            {"capability_id": item, "verdict": "NOT_EVIDENCED"} for item in capabilities
        ],
    }
    with open(RESULTS_PATH, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    message = (
        f"Read-only inventory: {len(capabilities)} capabilities; no assurance asserted"
    )
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(message + "\n")
    print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
