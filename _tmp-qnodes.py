import pyodbc, sys, json
cs = open('/tmp/cs.txt').read().strip()
# ADO.NET -> ODBC string
cs = cs.replace('Authentication=Active Directory Default','Authentication=ActiveDirectoryMsi')
cs = cs.replace('Encrypt=True','Encrypt=yes').replace('TrustServerCertificate=False','TrustServerCertificate=no')
conn = pyodbc.connect('DRIVER={ODBC Driver 18 for SQL Server};'+cs, timeout=30)
cur = conn.cursor()
cur.execute("""SELECT bank_swift, node_id, node_side, enabled, production_enabled,
 endpoint_host, credential_reference, certificate_reference, namespace, cluster
FROM railsync.bank_agent_node
WHERE bank_swift IN ('SBICSZMX','SBICUGKX','BARCUGKX','CITIUGKA','DFCUUGKA','UGBAUGKA','EQBLUGKA','BAGHGHAC','CBKEKENX','CBNINGLA','CBETETAA','IBKLINBB','RBISINBB','BBLBBDDH','SBPPPKKA')
ORDER BY bank_swift, node_id""")
rows = cur.fetchall()
for r in rows:
    print(json.dumps({"bic":r[0],"node":r[1],"side":r[2],"enabled":r[3],"prod":r[4],"ep":r[5],"cred":r[6],"cert":r[7],"ns":r[8],"cluster":r[9]}))
print("TOTAL", len(rows))
