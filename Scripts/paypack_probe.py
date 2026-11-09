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

q(cur,"777-family amounts — TreasuryTransfers",
  "SELECT TransferId, FromVaultId, ToRecipientCode, Amount, Currency, Status, Provider, Method, Uetr, DestinationDetails, CAST(CreatedAt AS varchar(30)) c FROM fabric.TreasuryTransfers WHERE Amount IN (777777.77, 7777777.77, 477777777.77, 4777777777.77) OR Amount >= 200000000000 ORDER BY Amount")

q(cur,"777-family amounts — payment_instructions",
  "SELECT instruction_id, idempotency_key, kore_id, uetr, amount, currency, status, creditor_name, creditor_bic, clearing_rail, CAST(created_at AS varchar(30)) c FROM payments.payment_instructions WHERE amount IN (777777.77, 7777777.77, 477777777.77, 4777777777.77) OR amount >= 200000000000 ORDER BY amount DESC")

q(cur,"777-family amounts — settlement_transactions",
  "SELECT id, payment_id, uetr, amount, currency, status, settlement_status, customer_name, bank_name, bank_swift, account_number, vault_id, CAST(created_at AS varchar(30)) c FROM fabric.settlement_transactions WHERE amount IN (777777.77, 7777777.77, 477777777.77, 4777777777.77) OR amount >= 200000000000 ORDER BY amount DESC")

q(cur,"777-family amounts — fabric.transactions",
  "SELECT TOP 60 id, payment_id, uetr, kore_id, amount, currency, status, current_state, beneficiary_name, beneficiary_bic, settlement_reference, CAST(created_at AS varchar(30)) c FROM fabric.transactions WHERE amount IN (777777.77, 7777777.77, 477777777.77, 4777777777.77) OR amount >= 200000000000 ORDER BY amount DESC")

q(cur,"name hunt — aspa / standard",
  "SELECT 'settlement_transactions' src, id, payment_id, uetr, amount, currency, customer_name, bank_name, status FROM fabric.settlement_transactions WHERE customer_name LIKE '%aspa%' OR bank_name LIKE '%aspa%' OR customer_name LIKE '%standard%' OR payment_id LIKE '%aspa%' UNION ALL SELECT 'transactions', CAST(id AS varchar(40)), payment_id, uetr, amount, currency, beneficiary_name, beneficiary_bic, status FROM fabric.transactions WHERE beneficiary_name LIKE '%aspa%' OR payment_id LIKE '%aspa%' OR kore_id LIKE '%aspa%'")

conn.close()
