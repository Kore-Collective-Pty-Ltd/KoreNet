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

# Fix NULL AuthorizedSigners in Vaults (causes Npgsql InvalidCastException on VaultRecord)
cur.execute('UPDATE "Vaults" SET "AuthorizedSigners" = ARRAY[]::text[] WHERE "AuthorizedSigners" IS NULL')
print(f"Fixed NULL AuthorizedSigners: {cur.rowcount} vaults updated")

# Also fix NULL PairedWallets and IssuedCards for defensive measure
cur.execute('UPDATE "Vaults" SET "PairedWallets" = ARRAY[]::text[] WHERE "PairedWallets" IS NULL')
print(f"Fixed NULL PairedWallets: {cur.rowcount} vaults updated")

cur.execute('UPDATE "Vaults" SET "IssuedCards" = ARRAY[]::text[] WHERE "IssuedCards" IS NULL')
print(f"Fixed NULL IssuedCards: {cur.rowcount} vaults updated")

conn.commit()
conn.close()
print("Done.")
