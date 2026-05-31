import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
conn.autocommit = True
cur = conn.cursor()

statements = [
    "ALTER TABLE public.ledger_entries ADD COLUMN debit_amount numeric GENERATED ALWAYS AS (CASE WHEN debit THEN amount ELSE 0 END) STORED",
    "ALTER TABLE public.ledger_entries ADD COLUMN credit_amount numeric GENERATED ALWAYS AS (CASE WHEN NOT debit THEN amount ELSE 0 END) STORED",
    "ALTER TABLE public.ledger_entries ADD COLUMN settlement_status text GENERATED ALWAYS AS (status) STORED",
]

for sql in statements:
    try:
        cur.execute(sql)
        col = sql.split('ADD COLUMN')[1].split()[0]
        print(f"OK: Added {col}")
    except Exception as e:
        print(f"SKIP: {e}")

conn.close()
