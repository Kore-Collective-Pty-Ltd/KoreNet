import psycopg2

conn = psycopg2.connect(
    host="korenetprog.postgres.database.azure.com",
    port=5432,
    dbname="korenet_fabric",
    user="bryanadmin",
    password="S!exy!@#12345",
    sslmode="require"
)
cur = conn.cursor()

# TreasuryReservations columns
cur.execute("""
    SELECT column_name, data_type, character_maximum_length, is_nullable, column_default
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'TreasuryReservations'
    ORDER BY ordinal_position
""")
print("=== TreasuryReservations columns ===")
for r in cur.fetchall():
    print(f"  {r[0]:<30} {r[1]:<30} maxlen={r[2]}  nullable={r[3]}")

# Check indexes on TreasuryReservations
cur.execute("""
    SELECT indexname, indexdef
    FROM pg_indexes
    WHERE tablename = 'TreasuryReservations'
    ORDER BY indexname
""")
print("\n=== TreasuryReservations indexes ===")
for r in cur.fetchall():
    print(f"  {r[0]}")
    print(f"    {r[1]}")

cur.close()
conn.close()
