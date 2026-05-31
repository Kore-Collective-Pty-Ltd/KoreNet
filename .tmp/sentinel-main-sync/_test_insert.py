import psycopg2, uuid
c = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
c.autocommit = True
cur = c.cursor()
test_id = str(uuid.uuid4())
print(f"Inserting test row id={test_id}")
cur.execute("""
    INSERT INTO public.transactions
        (id, payment_id, status, current_state, currency, amount, created_at, updated_at)
    VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
""", (test_id, 'TEST-001', 'SETTLED', 'SETTLED', 'USD', 100.00))
print("Insert done")
cur.execute("SELECT COUNT(*) FROM public.transactions")
print("Count:", cur.fetchone()[0])
cur.execute("DELETE FROM public.transactions WHERE id=%s", (test_id,))
print("Cleanup done")
c.close()
