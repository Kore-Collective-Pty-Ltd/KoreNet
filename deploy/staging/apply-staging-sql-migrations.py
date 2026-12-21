#!/usr/bin/env python3
"""Apply idempotent SQL migrations to the staging Azure SQL database.

Reads the staging connection string from the staging cluster secret; never prints
credentials. Intended for migrations that are safe to re-run (object-existence
guarded). Usage:
  python deploy/staging/apply-staging-sql-migrations.py migrations-sql/dc17-governance-tables.sql ...
"""

import base64
import json
import re
import subprocess
import sys

import pyodbc

CTX = "akskoreneetstage"
NS = "default"
SECRET = "korenet-sql-secret"
KEY = "KORENET_SQL_CONNECTION_STRING"


def batched(text):
    return [part.strip() for part in re.split(r"(?im)^\s*GO\s*$", text) if part.strip()]


def ado_to_odbc(ado):
    server = re.search(r"Server=tcp:([^,;]+)", ado, re.I)
    database = re.search(r"Initial Catalog=([^;]+)", ado, re.I)
    user = re.search(r"User ID=([^;]+)", ado, re.I)
    password = re.search(r"Password=([^;]+)", ado, re.I)
    if not all([server, database, user, password]):
        raise SystemExit("staging SQL secret is not a SQL authentication ADO connection string")
    drivers = {d.lower(): d for d in pyodbc.drivers()}
    driver = drivers.get("odbc driver 18 for sql server") or drivers.get("odbc driver 17 for sql server")
    if not driver:
        raise SystemExit("neither ODBC Driver 18 nor ODBC Driver 17 for SQL Server is installed")
    return (
        f"Driver={{{driver}}};Server=tcp:{server.group(1)},1433;Database={database.group(1)};"
        f"Uid={user.group(1)};Pwd={password.group(1)};Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
    )


def main():
    paths = sys.argv[1:] or [
        "db/azure-sql/150_unified_settlement.sql",
        "Fabric.Data/Migrations/20260914_TeamsApprovalDurability.mssql.sql",
        "Fabric.Data/Migrations/20261031_AddM365UniversalApprovalSchema.mssql.sql",
        "Fabric.Data/Migrations/20261122_TeamsApprovalOutboxPendingIndexes.mssql.sql",
        "migrations-sql/dc17-governance-tables.sql",
        "migrations-sql/dc16-dbo-fabric-synonyms.sql",
        "migrations-sql/dc18-sentinel-ledger-finality-synonyms.sql",
    ]
    p = subprocess.run(
        ["kubectl", "--context", CTX, "get", "secret", SECRET, "-n", NS, "-o", "json"],
        capture_output=True, text=True,
    )
    if p.returncode != 0:
        raise SystemExit(f"unable to read {SECRET}: {p.stderr[-300:]}")
    data = json.loads(p.stdout).get("data") or {}
    if KEY not in data:
        raise SystemExit(f"{SECRET}/{KEY} missing")
    ado = base64.b64decode(data[KEY]).decode()
    conn = pyodbc.connect(ado_to_odbc(ado), timeout=30, autocommit=True)
    cur = conn.cursor()
    for path in paths:
        parts = batched(open(path, encoding="utf-8-sig").read())
        print(f"{path}: {len(parts)} batch(es)")
        for i, batch in enumerate(parts, 1):
            try:
                cur.execute(batch)
            except Exception as exc:
                raise SystemExit(f"{path} batch {i} failed: {str(exc)[:500]}")
        print(f"{path}: applied")
    conn.close()


if __name__ == "__main__":
    main()
