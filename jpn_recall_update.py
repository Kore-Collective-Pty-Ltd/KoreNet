import os, json, pymssql
cs = os.environ["KORENET_MSSQL_SP_CONNECTION_STRING"]
parts = dict(p.split("=",1) for p in cs.split(";") if "=" in p)
conn = pymssql.connect(server=parts["Server"], user=parts["User Id"], password=parts["Password"], database=parts.get("Database","KoreNetProd"))
cur = conn.cursor(as_dict=True)
recalls = {
 "INTL-SMBC-D622C3D96FB14269": {"mt199RecallId":"MT199-RECALL-MF-20261219-001","transactionId":"TX-202612191529026998","superseded":["INTL-ABNA-B0234E19F0D245BB","INTL-ABNA-DF47734FF3E74FCD"],"receiverBic":"ABNANL2AXXX","status":"COMMITTED"},
 "INTL-SMBC-C9B36F0876F1423E": {"mt199RecallId":"MT199-RECALL-KT-20261219-001","transactionId":"TX-202612191529033198","superseded":["INTL-ABNA-0933DFDD46634571","INTL-ABNA-0BEDDCB8F97E4E38"],"receiverBic":"ABNANL2AXXX","status":"COMMITTED"},
}
for pid, rec in recalls.items():
    cur.execute("SELECT metadata FROM fabric.settlement_transactions WHERE payment_id=%s", (pid,))
    row = cur.fetchone()
    if not row:
        print("MISSING", pid); continue
    md = row["metadata"]
    if isinstance(md, str): md = json.loads(md)
    md["mt199Recall"] = rec
    cur.execute("UPDATE fabric.settlement_transactions SET metadata=%s WHERE payment_id=%s", (json.dumps(md), pid))
    print("UPDATED", pid)
conn.commit()
for pid in recalls:
    cur.execute("SELECT payment_id, status, metadata FROM fabric.settlement_transactions WHERE payment_id=%s", (pid,))
    r = cur.fetchone(); md = r["metadata"]
    if isinstance(md, str): md = json.loads(md)
    print(pid, r["status"], "recall:", md.get("mt199Recall",{}).get("mt199RecallId"))
conn.close()
