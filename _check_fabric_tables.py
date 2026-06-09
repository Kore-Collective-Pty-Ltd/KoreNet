import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com',port=5432,dbname='korenet_fabric',user='bryanadmin',password='S!exy!@#12345',sslmode='require')
cur = conn.cursor()
cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
tables = [r[0] for r in cur.fetchall()]
print("Tables:", len(tables))
for t in tables:
    if any(k in t for k in ['instrument','ncd','bond','bill','vault','ledger','payment']):
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        cnt = cur.fetchone()[0]
        print(f"  {t}: {cnt}")
cur.close(); conn.close()
