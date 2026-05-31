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

# Fix NULL AuditTrail in Vaults table
cur.execute('UPDATE "Vaults" SET "AuditTrail" = \'\' WHERE "AuditTrail" IS NULL')
print(f"Vaults.AuditTrail rows fixed: {cur.rowcount}")

# Also fix any other tables that have AuditTrail as non-nullable string
# (CardRecord, CardTransaction, CardVaultPairing, FundingSourceConfig)
for table in ["CardRecord", "CardTransaction", "CardVaultPairing", "FundingSourceConfig"]:
    try:
        cur.execute(f'UPDATE "{table}" SET "AuditTrail" = \'\' WHERE "AuditTrail" IS NULL')
        print(f"{table}.AuditTrail rows fixed: {cur.rowcount}")
    except Exception as e:
        print(f"{table}: {e}")
        conn.rollback()
        conn.autocommit = False

conn.commit()
cur.close()
conn.close()
print("Done.")
