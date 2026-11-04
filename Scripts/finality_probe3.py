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

q(cur,"payment_instructions — all",
  "SELECT instruction_id, idempotency_key, kore_id, uetr, amount, currency, status, creditor_name, creditor_bic, clearing_rail, provider_reference, created_at FROM payments.payment_instructions ORDER BY created_at DESC")

q(cur,"settlement_transactions — Emirates/Inohtrah/large",
  "SELECT id, payment_id, uetr, amount, currency, status, settlement_status, customer_name, bank_name, bank_swift, gl_posted, created_at FROM fabric.settlement_transactions WHERE amount>=100000000 OR customer_name LIKE '%mirat%' OR customer_name LIKE '%nohtr%' OR bank_name LIKE '%mirat%' ORDER BY amount DESC")

q(cur,"fabric.transactions — cols",
  "SELECT c.name FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON t.schema_id=s.schema_id WHERE s.name='fabric' AND t.name='transactions' ORDER BY c.column_id")

q(cur,"settlement_transactions — SZL+ZAR legs",
  "SELECT id, payment_id, uetr, amount, currency, status, settlement_status, customer_name, bank_name, gl_posted FROM fabric.settlement_transactions WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3','882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db','eccd948d-389e-4f08-81d2-25e80e960eb6')")

conn.close()
