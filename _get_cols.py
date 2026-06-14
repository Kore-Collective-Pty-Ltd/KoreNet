import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com',port=5432,dbname='korenet_fabric',user='bryanadmin',password='S!exy!@#12345',sslmode='require')
cur = conn.cursor()
for tbl in ['settlement_transactions','nostro_ledger','nostro_transactions']:
    cur.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name='{tbl}' ORDER BY ordinal_position")
    cols = [r[0] for r in cur.fetchall()]
    print(f"{tbl}: {cols}")
cur.close(); conn.close()
