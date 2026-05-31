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

# Add entry_type as a generated stored column derived from the 'debit' boolean
# DEBIT when debit=true, CREDIT when debit=false — matches what the code expects
print("Adding entry_type generated column to public.ledger_entries...")
try:
    cur.execute("""
        ALTER TABLE public.ledger_entries 
        ADD COLUMN entry_type text 
        GENERATED ALWAYS AS (CASE WHEN debit THEN 'DEBIT' ELSE 'CREDIT' END) STORED
    """)
    print("  SUCCESS: entry_type column added")
except Exception as e:
    print(f"  ERROR: {e}")

# Verify
cur.execute("""
    SELECT column_name, data_type, generation_expression
    FROM information_schema.columns 
    WHERE table_schema='public' AND table_name='ledger_entries'
    ORDER BY ordinal_position
""")
rows = cur.fetchall()
print("\nVerified columns in public.ledger_entries:")
for r in rows:
    gen = f" [GENERATED: {r[2]}]" if r[2] else ""
    print(f"  {r[0]:35s} {r[1]}{gen}")

conn.close()
