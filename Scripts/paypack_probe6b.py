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
q(cur,"100B bank leg","SELECT CAST(instruction_id AS varchar(60)), uetr, amount, currency, status, creditor_name, creditor_bic, clearing_rail, CAST(created_at AS varchar(30)) FROM payments.payment_instructions WHERE instruction_id='BANK-LEG-2D-IBUTHO-20260503095836'")
q(cur,"TT ibutho/1B","SELECT CAST(TransferId AS varchar(60)), Uetr, Amount, Currency, Status, ToRecipientCode, Method FROM fabric.TreasuryTransfers WHERE ToRecipientCode LIKE '%butho%' OR ToRecipientCode LIKE '%BUTHO%' OR Amount IN (1000000000,100900000000)")
q(cur,"tx ibutho 1B","SELECT CAST(id AS varchar(60)), uetr, amount, currency, status, payment_id, settlement_reference FROM fabric.transactions WHERE (payment_id LIKE '%BUTHO%' OR settlement_reference LIKE '%BUTHO%' OR kore_id LIKE '%butho%') AND amount NOT IN (500000000000)")
conn.close()
