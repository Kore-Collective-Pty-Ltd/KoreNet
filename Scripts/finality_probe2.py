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

def q(cur,label,sql,params=()):
    print(f"\n===== {label} =====")
    try:
        rows=cur.execute(sql,params).fetchall()
        cols=[d[0] for d in cur.description]
        print(" | ".join(cols))
        for r in rows: print(" | ".join("" if v is None else str(v) for v in r))
        print(f"({len(rows)} rows)")
    except Exception as e: print(f"ERROR: {e}")

conn=connect(); cur=conn.cursor()

q(cur,"settlement_transactions cols",
  "SELECT c.name FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON t.schema_id=s.schema_id WHERE s.name='fabric' AND t.name='settlement_transactions' ORDER BY c.column_id")

q(cur,"payment_instructions cols",
  "SELECT c.name FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON t.schema_id=s.schema_id WHERE s.name='payments' AND t.name='payment_instructions' ORDER BY c.column_id")

q(cur,"payment_finality rows",
  "SELECT kore_id, uetr, trn, current_state, amount, currency, beneficiary_name, beneficiary_account, sender_institution, receiver_institution, interbank_settled, reconciled, economically_final, created_at FROM finality.payment_finality ORDER BY created_at DESC")

q(cur,"TreasuryTransfers — EMIRATES/INOTRAH/large",
  "SELECT TransferId, FromVaultId, ToRecipientCode, Amount, Currency, Status, Provider, Method, Uetr, CreatedAt, MovementStatus FROM fabric.TreasuryTransfers WHERE Amount>=100000000 OR ToRecipientCode LIKE '%EMIR%' OR ToRecipientCode LIKE '%INOT%' OR DestinationDetails LIKE '%EMIR%' ORDER BY Amount DESC")

q(cur,"payment_finality_transition — recent",
  "SELECT TOP 20 * FROM finality.payment_finality_transition ORDER BY created_at DESC")
conn.close()
