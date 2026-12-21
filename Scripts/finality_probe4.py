#!/usr/bin/env python3
from __future__ import annotations
import base64, struct, subprocess, sys

def conn_string():
    b64 = subprocess.run(["kubectl","--context","akskoreneet","-n","default","get","secret","korenet-sql-connection","-o","jsonpath={.data.KORENET_SQL_CONNECTION_STRING}"],capture_output=True,text=True,check=True).stdout
    raw = base64.b64decode(b64).decode()
    out=[]
    for seg in raw.split(";"):
        if not seg.strip(): continue
        k=seg.split("=",1)[0].strip().lower()
        if k=="authentication": continue
        if k=="encrypt": seg="Encrypt=yes"
        if k=="trustservercertificate": seg="TrustServerCertificate=no"
        out.append(seg)
    return "DRIVER={ODBC Driver 17 for SQL Server};"+";".join(out).replace("Server=tcp:","Server=")

def connect():
    import pyodbc
    from azure.identity import DefaultAzureCredential
    tok=DefaultAzureCredential().get_token("https://database.windows.net/.default").token
    attrs={1256:struct.pack("=i",len(tok)*2)+tok.encode("utf-16-le")}
    return pyodbc.connect(conn_string(),attrs_before=attrs,timeout=15)

def q(cur,label,sql):
    print(f"\n===== {label} =====")
    try:
        rows=cur.execute(sql).fetchall()
        cols=[d[0] for d in cur.description]
        print(" | ".join(cols))
        for r in rows: print(" | ".join("" if v is None else str(v) for v in r))
        print(f"({len(rows)} rows)")
    except Exception as e: print(f"ERROR: {e}")

conn=connect(); cur=conn.cursor()

q(cur,"fabric.transactions — big/named",
  "SELECT TOP 60 id, payment_id, uetr, kore_id, amount, currency, status, current_state, beneficiary_name, beneficiary_bic, settlement_reference, created_at FROM fabric.transactions WHERE amount>=100000000 OR beneficiary_name LIKE '%nohtr%' OR beneficiary_name LIKE '%mirat%' OR beneficiary_name LIKE '%Emirates%' ORDER BY amount DESC")

q(cur,"payment_instructions — all (cast)",
  "SELECT instruction_id, idempotency_key, kore_id, uetr, amount, currency, status, creditor_name, creditor_bic, clearing_rail, provider_reference, CAST(created_at AS varchar(30)) created_at FROM payments.payment_instructions ORDER BY created_at DESC")

q(cur,"korenow-ish tables",
  "SELECT s.name, t.name FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id WHERE s.name LIKE '%korenow%' OR t.name LIKE '%korenow%' OR t.name LIKE '%deal%' ORDER BY s.name,t.name")

q(cur,"sovereign.treasury_transactions — big",
  "SELECT TOP 40 * FROM sovereign.treasury_transactions ORDER BY 1 DESC")

conn.close()
