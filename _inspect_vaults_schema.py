import psycopg2

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com',
    port=5432,
    dbname='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)
cur = conn.cursor()

# Get Vaults table schema
cur.execute("""
    SELECT column_name, data_type, is_nullable, column_default
    FROM information_schema.columns
    WHERE table_name = 'Vaults'
    ORDER BY ordinal_position
""")
print("Vaults table schema:")
for row in cur.fetchall():
    print(f"  {row[0]:35s} {row[1]:20s} nullable={row[2]} default={row[3]}")

# Sample an existing vault row
print("\nSample existing vault row:")
cur.execute('SELECT * FROM "Vaults" LIMIT 1')
cols = [d[0] for d in cur.description]
row = cur.fetchone()
if row:
    for c, v in zip(cols, row):
        print(f"  {c}: {repr(v)[:100]}")

cur.close()
conn.close()
