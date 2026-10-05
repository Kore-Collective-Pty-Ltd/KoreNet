"""Apply db/azure-sql/010_consolidated.sql to KoreNetProd (idempotent).

Additive only: CREATE SCHEMA IF NOT EXISTS / CREATE TABLE IF OBJECT_ID IS NULL.
No drops, no alters, no data writes. Evidence JSON records per-statement
outcome + sha256 of the applied file.
"""
import hashlib
import json
import os
import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pyodbc

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DDL = os.path.join(REPO, "db", "azure-sql", "010_consolidated.sql")


def connect():
    raw = os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
    if raw:
        return pyodbc.connect(raw, autocommit=False)
    tok = subprocess.run(
        ["az", "account", "get-access-token", "--resource",
         "https://database.windows.net/", "--query", "accessToken", "-o", "tsv"],
        capture_output=True, shell=True)
    blob = tok.stdout.decode().strip().encode("utf-16-le")
    packed = struct.pack(f"<I{len(blob)}s", len(blob), blob)
    cs = ("Driver={ODBC Driver 17 for SQL Server};"
          "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
          "Database=KoreNetProd;Encrypt=yes;TrustServerCertificate=no;"
          "Connection Timeout=60;")
    return pyodbc.connect(cs, attrs_before={1256: packed}, autocommit=False)


def main():
    text = Path(DDL).read_text()
    sha = hashlib.sha256(text.encode()).hexdigest()
    chunks = [c.strip() for c in text.split("\n\n")]
    stmts = []
    for c in chunks:
        body = "\n".join(l for l in c.splitlines() if not l.strip().startswith("--"))
        if body.strip():
            stmts.append(body.strip())
    conn = connect()
    conn.timeout = 300
    cur = conn.cursor()
    results, errors = [], []
    for s in stmts:
        label = " ".join(s.split())[:110]
        try:
            cur.execute(s)
            conn.commit()
            results.append(label)
        except Exception as e:
            conn.rollback()
            errors.append({"statement": label, "error": str(e)[:300]})
    # verify object count
    cur.execute("""SELECT s.name, COUNT(*) FROM sys.tables t
                   JOIN sys.schemas s ON s.schema_id=t.schema_id
                   GROUP BY s.name ORDER BY s.name""")
    by_schema = {r[0]: r[1] for r in cur.fetchall()}
    ev = {"appliedAt": datetime.now(timezone.utc).isoformat(),
          "ddlFile": "db/azure-sql/010_consolidated.sql",
          "ddlSha256": sha, "statements": len(stmts), "applied": len(results),
          "errors": errors, "tablesBySchema": by_schema}
    out = Path(REPO) / "deployments" / "sovereign_evidence" / \
        f"consolidated-ddl-{sha[:12]}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ev, indent=1))
    print(json.dumps(ev, indent=1))
    conn.close()
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
