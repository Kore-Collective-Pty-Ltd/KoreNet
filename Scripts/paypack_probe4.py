#!/usr/bin/env python3
import base64, struct, subprocess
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
    return pyodbc.connect(conn_string(),attrs_before={1256:struct.pack("=i",len(tok)*2)+tok.encode("utf-16-le")},timeout=15)
def q(cur,label,sql):
    print(f"\n===== {label} =====")
    try:
        rows=cur.execute(sql).fetchall()
        print(" | ".join(d[0] for d in cur.description))
        for r in rows: print(" | ".join("" if v is None else str(v) for v in r))
        print(f"({len(rows)} rows)")
    except Exception as e: print(f"ERROR: {e}")
conn=connect(); cur=conn.cursor()
q(cur,"777777.77 across tables","SELECT 'pi' src, instruction_id, uetr, amount, currency, status, creditor_name FROM payments.payment_instructions WHERE amount=777777.77 UNION ALL SELECT 'st', id, uetr, amount, currency, status, customer_name FROM fabric.settlement_transactions WHERE amount=777777.77 UNION ALL SELECT 'tx', id, uetr, amount, currency, status, beneficiary_name FROM fabric.transactions WHERE amount=777777.77 UNION ALL SELECT 'tt', CAST(TransferId AS varchar(40)), Uetr, Amount, Currency, Status, ToRecipientCode FROM fabric.TreasuryTransfers WHERE Amount=777777.77")
q(cur,"LINK-FNB-KORE efa7b375 detail","SELECT CAST(TransferId AS varchar(40)), Uetr, Amount, Currency, Status, ToRecipientCode, FromVaultId, Method, Provider, DestinationDetails FROM fabric.TreasuryTransfers WHERE Uetr='efa7b375-6df1-4940-a131-68883872fb75' OR TransferId='efa7b375-6df1-4940-a131-68883872fb75'")
q(cur,"7.77M ZAR legs settled_at/posted","SELECT CAST(TransferId AS varchar(40)), Amount, Currency, Status, Method, ToRecipientCode, CAST(CompletedAt AS varchar(30)) FROM fabric.TreasuryTransfers WHERE Amount=7777777.77 ORDER BY TransferId")
conn.close()
