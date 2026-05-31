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

# Check current state
cur.execute('SELECT COUNT(*) FROM nostro_accounts WHERE authorized_signers IS NULL')
null_count = cur.fetchone()[0]
print(f"nostro_accounts rows with NULL authorized_signers: {null_count}")

cur.execute('SELECT COUNT(*) FROM nostro_accounts')
total = cur.fetchone()[0]
print(f"Total nostro_accounts rows: {total}")

# Show any rows with NULLs in any array column
cur.execute("""
    SELECT vault_id, authorized_signers, status, jurisdiction, created_by, kore_id
    FROM nostro_accounts
    WHERE authorized_signers IS NULL
    LIMIT 10
""")
rows = cur.fetchall()
if rows:
    print("Rows with NULL authorized_signers:")
    for r in rows:
        print(f"  vault_id={r[0]} authorized_signers={r[1]}")

# Fix: set NULL authorized_signers to empty array
if null_count > 0:
    cur.execute("UPDATE nostro_accounts SET authorized_signers = ARRAY[]::text[] WHERE authorized_signers IS NULL")
    print(f"Fixed {cur.rowcount} rows in nostro_accounts")
    conn.commit()

# Also check string columns that need to be non-null for NostroAccountEntity
cur.execute("""
    SELECT column_name, data_type, is_nullable
    FROM information_schema.columns
    WHERE table_name = 'nostro_accounts'
    ORDER BY ordinal_position
""")
cols = cur.fetchall()
print("\nnastro_accounts schema:")
for c in cols:
    print(f"  {c[0]:40s} {c[1]:20s} nullable={c[2]}")

conn.close()
print("\nDone.")
