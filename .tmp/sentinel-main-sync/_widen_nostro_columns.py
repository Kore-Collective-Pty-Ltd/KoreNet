import psycopg2

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com',
    port=5432, dbname='korenet_fabric',
    user='bryanadmin', password='S!exy!@#12345', sslmode='require'
)
cur = conn.cursor()

# Find all varchar columns with length constraints
cur.execute("""
    SELECT column_name, character_maximum_length, data_type
    FROM information_schema.columns
    WHERE table_name = 'nostro_accounts'
    AND character_maximum_length IS NOT NULL
    ORDER BY ordinal_position
""")
rows = cur.fetchall()
print("Columns with length constraints in nostro_accounts:")
for r in rows:
    print(f"  {r[0]:35s} {r[1]:6} ({r[2]})")

# Widen constrained string columns to text to prevent future issues
cols_to_widen = [r[0] for r in rows if r[1] < 256]
if cols_to_widen:
    print(f"\nWidening {len(cols_to_widen)} columns to text:")
    for col in cols_to_widen:
        cur.execute(f'ALTER TABLE nostro_accounts ALTER COLUMN {col} TYPE text')
        print(f"  {col} → text")
    conn.commit()
    print("Done.")
else:
    print("No columns need widening.")

conn.close()
