"""Apply Fabric.Data/Migrations/SqlServer/*.sql to KoreNetProd (idempotent).

Additive only: IF OBJECT_ID/IF NOT EXISTS guards wrap every statement.
No drops, no alters, no data writes. Evidence JSON records per-statement
outcome + sha256 per file.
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
DDL_DIR = Path(REPO) / "Fabric.Data" / "Migrations" / "SqlServer"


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


def split_statements(text):
    # the module SQLs separate statements by ");\n" or ";\n" — split on
    # semicolon at line end, keeping IF guards with their statement
    chunks = []
    cur = []
    for line in text.splitlines():
        cur.append(line)
        if line.rstrip().endswith(";"):
            chunks.append("\n".join(cur))
            cur = []
    if cur:
        chunks.append("\n".join(cur))
    return [c for c in chunks
            if "\n".join(l for l in c.splitlines()
                         if not l.strip().startswith("--")).strip()]


def main():
    files = sorted(DDL_DIR.glob("*.sql"))
    if not files:
        sys.exit("no SqlServer module DDL found")
    conn = connect()
    conn.timeout = 300
    cur = conn.cursor()
    applied, errors, file_shas = [], [], {}
    for f in files:
        text = f.read_text(encoding="utf-8")
        file_shas[f.name] = hashlib.sha256(text.encode()).hexdigest()
        for s in split_statements(text):
            label = " ".join(s.split())[:110]
            try:
                cur.execute(s)
                conn.commit()
                applied.append({"file": f.name, "statement": label})
            except Exception as e:
                conn.rollback()
                errors.append({"file": f.name, "statement": label, "error": str(e)[:300]})
    cur.execute("""SELECT COUNT(*) FROM sys.tables t
                   JOIN sys.schemas s ON s.schema_id = t.schema_id
                   WHERE s.name = 'dbo'""")
    dbo_tables = cur.fetchone()[0]
    ev = {"appliedAt": datetime.now(timezone.utc).isoformat(),
          "ddlDir": "Fabric.Data/Migrations/SqlServer",
          "files": file_shas, "statements": len(applied) + len(errors),
          "applied": len(applied), "errors": errors,
          "dboTableCount": dbo_tables}
    out = Path(REPO) / "deployments" / "sovereign_evidence" / \
        f"module-ddl-sqlserver-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ev, indent=1))
    print(json.dumps({k: v for k, v in ev.items() if k != "errors"}, indent=1))
    if errors:
        print("ERRORS:", json.dumps(errors, indent=1))
    conn.close()
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
