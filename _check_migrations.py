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

# Check which migrations have been applied
cur.execute('SELECT "MigrationId", "ProductVersion" FROM "__EFMigrationsHistory" ORDER BY "MigrationId"')
print("=== Applied Migrations ===")
for r in cur.fetchall():
    print(f"  {r[0]}  ({r[1]})")

# Check if VaultBalances table exists
cur.execute("""
    SELECT EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public'
        AND table_name = 'VaultBalances'
    )
""")
exists = cur.fetchone()[0]
print(f"\nVaultBalances table exists: {exists}")

# Check if VZ-USD-VAULT is in Vaults
cur.execute('SELECT "Id", "Currency", "Balance", "OwnerId" FROM "Vaults" WHERE "Id" = \'VZ-USD-VAULT\'')
row = cur.fetchone()
print(f"VZ-USD-VAULT in Vaults: {row}")

cur.close()
conn.close()
