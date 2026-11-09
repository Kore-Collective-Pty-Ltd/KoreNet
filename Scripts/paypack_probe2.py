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

conn=connect(); cur=conn.cursor()

# All tables with a numeric 'amount'-ish column
rows = cur.execute("""
SELECT s.name, t.name, c.name
FROM sys.columns c
JOIN sys.tables t ON c.object_id=t.object_id
JOIN sys.schemas s ON t.schema_id=s.schema_id
JOIN sys.types ty ON c.user_type_id=ty.user_type_id
WHERE ty.name IN ('decimal','numeric','money','float','bigint','int')
AND (c.name LIKE '%amount%' OR c.name IN ('value','principal','notional'))
ORDER BY s.name,t.name
""").fetchall()
targets = {}
for s,t,c in rows:
    targets.setdefault((s,t),[]).append(c)
print(f"{len(targets)} tables with amount columns")

hits = []
for (s,t),cols in targets.items():
    collist = " + ".join(f"CASE WHEN CAST([{c}] AS float) IN (777777.77,477777777.77,4777777777.77,275250000000.0,275777777777.77) OR ABS(CAST([{c}] AS float)) BETWEEN 200000000000 AND 400000000000 THEN 1 ELSE 0 END" for c in cols[:6])
    sql = f"SELECT TOP 5 * FROM [{s}].[{t}] WHERE " + " OR ".join(f"CAST([{c}] AS float) IN (777777.77,477777777.77,4777777777.77,275250000000.0,275777777777.77) OR ABS(CAST([{c}] AS float)) BETWEEN 200000000000 AND 400000000000" for c in cols[:6])
    try:
        r = cur.execute(sql).fetchall()
        if r:
            names = [d[0] for d in cur.description]
            for row in r:
                keep = {n: v for n, v in zip(names, row) if n.lower() in ('id','payment_id','kore_id','uetr','status','currency','customer_name','beneficiary_name','bank_name','creditor_name','settlement_reference','trn','instruction_id','transfer_id') or 'amount' in n.lower()}
                hits.append((f"{s}.{t}", keep))
    except Exception:
        pass

for tbl, rec in hits:
    print(f"\n### {tbl}")
    print(rec)

# aspa hunt across text columns in the main money tables
print("\n===== ASPA hunt =====")
for s,t in [("fabric","settlement_transactions"),("fabric","transactions"),("fabric","TreasuryTransfers"),("payments","payment_instructions"),("fabric","kore_id_anchors"),("sovereign","settlement_instructions"),("sovereign","treasury_transactions"),("payments_sa","transactions"),("persistence","transactions"),("ledger_finality","transactions")]:
    try:
        cols = [r[0] for r in cur.execute("SELECT c.name FROM sys.columns c JOIN sys.tables t2 ON c.object_id=t2.object_id JOIN sys.schemas s2 ON t2.schema_id=s2.schema_id JOIN sys.types ty ON c.user_type_id=ty.user_type_id WHERE s2.name=? AND t2.name=? AND ty.name IN ('nvarchar','varchar')",s,t).fetchall()]
        if not cols: continue
        pred = " OR ".join(f"CAST([{c}] AS nvarchar(max)) LIKE '%aspa%'" for c in cols)
        r = cur.execute(f"SELECT TOP 5 * FROM [{s}].[{t}] WHERE {pred}").fetchall()
        if r:
            names=[d[0] for d in cur.description]
            for row in r:
                print(f"{s}.{t}: " + " | ".join(f"{n}={v}" for n,v in zip(names,row) if n.lower() in ('id','payment_id','kore_id','uetr','amount','currency','status','customer_name','beneficiary_name','bank_name','creditor_name','settlement_reference','instruction_id','transfer_id','destinationdetails','metadata')))
    except Exception as e:
        print(f"{s}.{t}: ERR {e}")

conn.close()
