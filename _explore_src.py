import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
conn.autocommit = True
cur = conn.cursor()

# Sample settlement_transactions
cur.execute("SELECT id, payment_id, status, settlement_status, amount, currency, customer_name, bank_name, uetr, created_at FROM public.settlement_transactions ORDER BY created_at DESC LIMIT 5")
rows = cur.fetchall()
print("settlement_transactions (latest 5):")
cols = [d[0] for d in cur.description]
for r in rows:
    for c,v in zip(cols, r): print(f"  {c}: {v}")
    print()

# Check CRM-related tables
cur.execute("SELECT schemaname, relname FROM pg_stat_user_tables WHERE relname ILIKE '%crm%' OR relname ILIKE '%customer%' OR relname ILIKE '%client%' ORDER BY 1,2")
print("CRM/Customer tables:")
for r in cur.fetchall(): print(f"  {r[0]}.{r[1]}")

conn.close()
