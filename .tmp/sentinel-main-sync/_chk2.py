import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
cur = conn.cursor()
cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='ledger_entries' AND column_name IN ('debit_amount','credit_amount','settlement_status')")
rows = cur.fetchall()
print('ledger_entries new cols:', [r[0] for r in rows])

# Now check settlement_transactions table
cur.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_schema='public' AND table_name='settlement_transactions' ORDER BY ordinal_position")
rows2 = cur.fetchall()
print('settlement_transactions cols:')
for r in rows2: print(f'  {r[0]} ({r[1]})')
conn.close()
