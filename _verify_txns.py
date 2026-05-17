import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
cur = conn.cursor()
cur.execute("SELECT COUNT(*) FROM public.transactions")
print("public.transactions:", cur.fetchone()[0])
cur.execute('SELECT COUNT(*) FROM ledger_finality.transactions')
print("ledger_finality.transactions:", cur.fetchone()[0])
conn.close()
