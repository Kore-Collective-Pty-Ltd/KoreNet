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

q(cur,"settlement_transactions — ALL Ibutho",
  "SELECT id, payment_id, uetr, amount, currency, status, settlement_status, customer_name, bank_name, bank_swift, account_number, vault_id, gl_posted, CAST(created_at AS varchar(30)) c, CAST(settled_at AS varchar(30)) s, CAST(posted_at AS varchar(30)) p FROM fabric.settlement_transactions WHERE customer_name LIKE '%butho%' OR payment_id LIKE '%butho%' OR description LIKE '%butho%' OR settlement_reference LIKE '%butho%' ORDER BY amount DESC")

q(cur,"transactions — ALL Ibutho",
  "SELECT id, payment_id, uetr, kore_id, amount, currency, status, current_state, beneficiary_name, beneficiary_bic, settlement_reference, CAST(created_at AS varchar(30)) c FROM fabric.transactions WHERE beneficiary_name LIKE '%butho%' OR payment_id LIKE '%butho%' OR kore_id LIKE '%butho%' OR settlement_reference LIKE '%butho%' ORDER BY amount DESC")

q(cur,"kore_id_anchors — Ibutho",
  "SELECT anchor_type, kore_id, uetr, settlement_reference, amount, currency, source_system, anchor_status, CAST(created_at AS varchar(30)) c FROM fabric.kore_id_anchors WHERE kore_id LIKE '%butho%' OR settlement_reference LIKE '%butho%' OR beneficiary_id LIKE '%butho%'")

q(cur,"uetr_sync_ledger — Ibutho UETRs",
  "SELECT uetr, service_name, sync_status FROM fabric.uetr_sync_ledger WHERE uetr IN (SELECT uetr FROM fabric.settlement_transactions WHERE customer_name LIKE '%butho%' OR payment_id LIKE '%butho%')")

q(cur,"MLG IOLTA / GlobalPI legs in payment_instructions",
  "SELECT instruction_id, idempotency_key, kore_id, uetr, amount, currency, status, creditor_name, creditor_bic, clearing_rail, provider_reference, CAST(created_at AS varchar(30)) c FROM payments.payment_instructions WHERE uetr IN ('c2fa8b4f-614d-554b-9789-5f80ceaedb7b','4cd765ad-4108-5baa-874f-cebc359f31b0','ed111e29-59b0-53c7-9174-17492c82f980','d4119b9c-289c-5576-b130-03aeebb0f6d5','a3ceae4c-2523-550f-9324-0047311b4eea','b00e2331-7e98-5204-9198-1c6808059116','ffe7feac-7838-501e-a3f2-d17836f47fca') OR instruction_id LIKE 'GLOBALPI%' OR creditor_name LIKE '%Media Law%' OR creditor_name LIKE '%Khadija%'")

conn.close()

conn=connect(); cur=conn.cursor()
q(cur,"any rows for acct 420929371 or Ibutho in payment_instructions",
  "SELECT instruction_id, kore_id, uetr, amount, currency, status, creditor_name, creditor_bic, clearing_rail, CAST(created_at AS varchar(30)) c FROM payments.payment_instructions WHERE creditor_name LIKE '%butho%' OR creditor_name LIKE '%Ibutho%' OR creditor_account='420929371'")
q(cur,"settlement_transactions — amount in (100B,1B,100.9B) ZAR-ish",
  "SELECT id, payment_id, uetr, amount, currency, status, customer_name, bank_name, account_number, CAST(created_at AS varchar(30)) c FROM fabric.settlement_transactions WHERE amount IN (100000000000,1000000000,100900000000,100977777777.77,100777777777.77) ORDER BY amount DESC")
q(cur,"transactions — amount in (100B,1B)",
  "SELECT id, payment_id, uetr, kore_id, amount, currency, status, beneficiary_name, settlement_reference, CAST(created_at AS varchar(30)) c FROM fabric.transactions WHERE amount IN (100000000000,1000000000,100900000000) ORDER BY amount DESC")
q(cur,"Ibutho anchors by payment_id prefix OB-/KORE-",
  "SELECT anchor_type, kore_id, uetr, settlement_reference, amount, currency, source_system, anchor_status, CAST(created_at AS varchar(30)) c FROM fabric.kore_id_anchors WHERE uetr IN ('8cd4f3678ff74d70a6dcdd9bdbab3433','22e0fd991c8142acbc2134d169629eeb','88194a02-2737-45f0-b466-daaf62299312','1680a4bc43274b22a369da954a9d7b3e') OR kore_id IN ('KORE-C710-BDCE-677F','KORE-C99E-3FB3-A62F','KORE-E5BF-D09D-3FE6','KORE-C435-6532-5BDA')")
conn.close()
