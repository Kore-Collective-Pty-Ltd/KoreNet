import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
conn.autocommit = True
cur = conn.cursor()

statements = [
    ("settlement_transactions.settlement_status", "ALTER TABLE public.settlement_transactions ADD COLUMN settlement_status character varying GENERATED ALWAYS AS (status) STORED"),
    ("ledger_entries.ledger_id", "ALTER TABLE public.ledger_entries ADD COLUMN ledger_id text GENERATED ALWAYS AS (settlement_id) STORED"),
]

for label, sql in statements:
    try:
        cur.execute(sql)
        print(f"OK: {label}")
    except Exception as e:
        print(f"SKIP {label}: {e}")

conn.close()
