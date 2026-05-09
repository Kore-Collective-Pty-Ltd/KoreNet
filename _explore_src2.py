import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
conn.autocommit = True
cur = conn.cursor()

# Get full schema of settlement_transactions
cur.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_schema='public' AND table_name='settlement_transactions' ORDER BY ordinal_position")
print("settlement_transactions schema:")
for r in cur.fetchall(): print(f"  {r[0]} ({r[1]})")

# Summary stats
cur.execute("SELECT status, currency, COUNT(*), SUM(amount) FROM public.settlement_transactions GROUP BY 1,2 ORDER BY 3 DESC")
print("\nSettlement summary by status/currency:")
for r in cur.fetchall(): print(f"  {r[0]} {r[1]}: {r[2]} records, total {r[3]:,.2f}")

# Date range
cur.execute("SELECT MIN(created_at), MAX(created_at) FROM public.settlement_transactions")
r = cur.fetchone()
print(f"\nDate range: {r[0]} → {r[1]}")

conn.close()
