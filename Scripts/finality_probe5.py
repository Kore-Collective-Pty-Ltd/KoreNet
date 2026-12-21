#!/usr/bin/env python3
"""READ-ONLY probe: correct-column resync survey.

  * finality.payment_finality — real schema columns
  * fabric.settlement_transactions — schema + named hunts
  * payment_instructions — named/UETR hunts (Inohtrah, Emirates, Ibutho)
"""
from __future__ import annotations

import base64
import struct
import subprocess
import sys

NS = "default"
SECRET = "korenet-sql-connection"
KEY = "KORENET_SQL_CONNECTION_STRING"


def conn_string() -> str:
    b64 = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", NS, "get", "secret",
         SECRET, "-o", f"jsonpath={{.data.{KEY}}}"],
        capture_output=True, text=True, check=True).stdout
    raw = base64.b64decode(b64).decode()
    out = []
    for seg in raw.split(";"):
        if not seg.strip():
            continue
        k = seg.split("=", 1)[0].strip().lower()
        if k == "authentication":
            continue
        if k == "encrypt":
            seg = "Encrypt=yes"
        if k == "trustservercertificate":
            seg = "TrustServerCertificate=no"
        out.append(seg)
    return ("DRIVER={ODBC Driver 17 for SQL Server};"
            + ";".join(out).replace("Server=tcp:", "Server="))


def connect():
    import pyodbc
    from azure.identity import DefaultAzureCredential
    tok = DefaultAzureCredential().get_token(
        "https://database.windows.net/.default").token
    attrs = {1256: struct.pack("=i", len(tok) * 2) + tok.encode("utf-16-le")}
    return pyodbc.connect(conn_string(), attrs_before=attrs, timeout=15)


def q(cur, label, sql, params=()):
    print(f"\n===== {label} =====")
    try:
        rows = cur.execute(sql, params).fetchall()
        cols = [d[0] for d in cur.description]
        print(" | ".join(cols))
        for r in rows:
            print(" | ".join("" if v is None else str(v) for v in r))
        print(f"({len(rows)} rows)")
    except Exception as e:
        print(f"ERROR: {e}")


def main() -> int:
    conn = connect()
    cur = conn.cursor()

    q(cur, "payment_finality — all rows (real cols)",
      "SELECT kore_id, CONVERT(varchar(40), uetr) uetr, trn, current_state, amount, currency, "
      "rail, interbank_settled, nostro_confirmed, treasury_booked, gl_posted, "
      "subledger_posted, reconciled, economically_final, created_at "
      "FROM finality.payment_finality ORDER BY created_at DESC")

    q(cur, "settlement_transactions — schema",
      "SELECT c.name, t.name FROM sys.columns c JOIN sys.types t ON c.user_type_id=t.user_type_id "
      "JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id "
      "WHERE tb.name='settlement_transactions' ORDER BY c.column_id")

    q(cur, "payment_instructions — schema",
      "SELECT s.name sch, c.name col, t.name typ FROM sys.columns c JOIN sys.types t ON c.user_type_id=t.user_type_id "
      "JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id "
      "WHERE tb.name LIKE 'payment%instruction%' OR tb.name LIKE 'payment_instruction%' ORDER BY s.name, c.column_id")

    q(cur, "TreasuryTransfers — Emirates / Inohtrah / Ibutho hunt",
      "SELECT TransferId, ToRecipientCode, Amount, Currency, Status, Provider, Uetr, CreatedAt "
      "FROM fabric.TreasuryTransfers "
      "WHERE ToRecipientCode LIKE '%emir%' OR ToRecipientCode LIKE '%inot%' "
      "   OR ToRecipientCode LIKE '%ibutho%' OR ToRecipientCode LIKE '%khadija%' "
      "   OR Uetr IN ('b00e2331-7e98-5204-9198-1c6808059116','ffe7feac-7838-501e-a3f2-d17836f47fca',"
      "   'eccd948d-389e-4f08-81d2-25e80e960eb6','ca60e0f2-cc0a-4924-a0a3-2467fe08b735')")

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
