"""Apply a .sql file to Azure SQL over Entra auth.

--validate parses every batch with SET PARSEONLY ON, which compiles the syntax
without executing it, so a malformed script is caught before it touches the
database.
"""
import os
import re
import struct
import subprocess
import sys

import pyodbc

SERVER = os.environ.get("AZURE_SQL_SERVER", "korenet-sql-san-prod.database.windows.net")
DB = os.environ.get("AZURE_SQL_DB", "KoreNetProd")


def connect():
    tok = subprocess.run(
        ["az", "account", "get-access-token", "--resource",
         "https://database.windows.net/", "--query", "accessToken", "-o", "tsv"],
        capture_output=True, shell=True,
    )
    if tok.returncode != 0:
        raise SystemExit(f"token failed: {tok.stderr.decode()[:200]}")
    raw = tok.stdout.decode().strip().encode("utf-16-le")
    blob = struct.pack(f"<I{len(raw)}s", len(raw), raw)
    cs = ("Driver={ODBC Driver 17 for SQL Server};"
          f"Server=tcp:{SERVER},1433;Database={DB};"
          "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;")
    return pyodbc.connect(cs, attrs_before={1256: blob}, autocommit=True)


def batches(text):
    # GO is a client-side batch separator, not T-SQL; split on it alone on a line.
    parts = re.split(r"(?im)^\s*GO\s*$", text)
    return [p.strip() for p in parts if p.strip()]


def main():
    validate = "--validate" in sys.argv
    paths = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not paths:
        raise SystemExit("usage: apply_sql.py <file.sql> [--validate]")

    cn = connect()
    cur = cn.cursor()
    mode = "VALIDATE (PARSEONLY)" if validate else "EXECUTE"
    print(f"=== {mode} against {SERVER}/{DB} ===\n")

    for path in paths:
        # utf-8-sig: `dotnet ef migrations script` emits a BOM that ODBC rejects.
        text = open(path, encoding="utf-8-sig").read()
        bs = batches(text)
        print(f"{path}  ({len(bs)} batch(es))")
        for i, b in enumerate(bs, 1):
            try:
                if validate:
                    cur.execute("SET PARSEONLY ON")
                    cur.execute(b)
                    cur.execute("SET PARSEONLY OFF")
                    print(f"   batch {i}: parsed OK")
                else:
                    cur.execute(b)
                    msgs = []
                    while True:
                        for m in (cur.messages or []):
                            msgs.append(m[1])
                        if not cur.nextset():
                            break
                    for m in msgs:
                        print(f"   {m.strip()[:160]}")
                    print(f"   batch {i}: executed")
            except Exception as e:  # noqa: BLE001
                cur.execute("SET PARSEONLY OFF")
                print(f"   batch {i}: FAILED -> {str(e)[:400]}")
                raise SystemExit(1)
    cn.close()
    print("\ndone")


if __name__ == "__main__":
    main()
