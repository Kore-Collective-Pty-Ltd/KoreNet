import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
cur = conn.cursor()
# Find which tables have ledger_id column
cur.execute("SELECT table_schema, table_name FROM information_schema.columns WHERE column_name='ledger_id' ORDER BY table_schema, table_name")
rows = cur.fetchall()
print('Tables with ledger_id:', rows)
print()
# Find settlement_transactions columns that look like settlement_status
cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='settlement_transactions' AND column_name LIKE '%status%'")
rows2 = cur.fetchall()
print('settlement_transactions status cols:', [r[0] for r in rows2])
conn.close()
