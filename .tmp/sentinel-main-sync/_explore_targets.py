import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
conn.autocommit = True
cur = conn.cursor()

for schema, tbl in [("public","transactions"),("public","Transactions"),("ledger_finality","transactions")]:
    cur.execute("SELECT column_name, data_type, is_nullable FROM information_schema.columns WHERE table_schema=%s AND table_name=%s ORDER BY ordinal_position", (schema,tbl))
    rows = cur.fetchall()
    if rows:
        print(f"\n{schema}.{tbl}:")
        for r in rows: print(f"  {r[0]} ({r[1]}) {'NULL' if r[2]=='YES' else 'NOT NULL'}")

conn.close()
