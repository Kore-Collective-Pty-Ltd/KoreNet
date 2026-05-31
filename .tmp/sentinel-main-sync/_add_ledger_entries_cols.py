import psycopg2

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com',
    dbname='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)
conn.autocommit = True
cur = conn.cursor()

print("Adding transaction_id and correlation_id alias columns to public.ledger_entries...")

try:
    cur.execute("""
        ALTER TABLE public.ledger_entries 
        ADD COLUMN transaction_id text GENERATED ALWAYS AS (settlement_id) STORED,
        ADD COLUMN correlation_id text GENERATED ALWAYS AS (execution_id) STORED
    """)
    print("  SUCCESS: transaction_id and correlation_id columns added")
except Exception as e:
    print(f"  ERROR: {e}")

# Verify final schema
cur.execute("""
    SELECT column_name, data_type, generation_expression
    FROM information_schema.columns 
    WHERE table_schema='public' AND table_name='ledger_entries'
    ORDER BY ordinal_position
""")
rows = cur.fetchall()
print("\nFinal columns in public.ledger_entries:")
for r in rows:
    gen = f" [GENERATED]" if r[2] else ""
    print(f"  {r[0]:35s} {r[1]}{gen}")

conn.close()
