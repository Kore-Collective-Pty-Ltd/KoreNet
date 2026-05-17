import psycopg2
c = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
c.autocommit = True
cur = c.cursor()

# Check constraints on public.transactions
cur.execute("""
SELECT conname, contype, pg_get_constraintdef(oid) 
FROM pg_constraint 
WHERE conrelid = 'public.transactions'::regclass
""")
print("Constraints on public.transactions:")
for r in cur.fetchall():
    print(f"  {r[0]} ({r[1]}): {r[2]}")

# Check constraints on ledger_finality.transactions
cur.execute("""
SELECT conname, contype, pg_get_constraintdef(oid) 
FROM pg_constraint 
WHERE conrelid = 'ledger_finality.transactions'::regclass
""")
print("\nConstraints on ledger_finality.transactions:")
for r in cur.fetchall():
    print(f"  {r[0]} ({r[1]}): {r[2]}")

# Check triggers
cur.execute("""
SELECT trigger_name, event_manipulation, action_statement
FROM information_schema.triggers
WHERE event_object_schema='public' AND event_object_table='transactions'
""")
print("\nTriggers on public.transactions:")
for r in cur.fetchall():
    print(f"  {r[0]} {r[1]}: {r[2]}")

c.close()
print("OK")
