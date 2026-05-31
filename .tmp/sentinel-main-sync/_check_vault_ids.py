import sys
sys.path.insert(0, '.')
import psycopg2
from nostro_settlement_routing import SA_NOSTRO_ACCOUNTS, SA_VOSTRO_ACCOUNTS, INTERNATIONAL_NOSTRO_ACCOUNTS

conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com',
    port=5432,
    dbname='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)
cur = conn.cursor()

all_accs = (
    list(SA_NOSTRO_ACCOUNTS.values()) +
    list(SA_VOSTRO_ACCOUNTS.values()) +
    list(INTERNATIONAL_NOSTRO_ACCOUNTS.values())
)
vault_ids = list(set(a['vault_id'] for a in all_accs))
print(f"Unique vault IDs in routing table: {len(vault_ids)}")

placeholders = ','.join(['%s'] * len(vault_ids))
cur.execute(
    f'SELECT "Id" FROM "Vaults" WHERE "Id" IN ({placeholders})',
    vault_ids
)
found = set(r[0] for r in cur.fetchall())
missing = [v for v in vault_ids if v not in found]

print(f"Found in DB: {len(found)}")
print(f"Missing: {len(missing)}")
for v in sorted(missing):
    print(f"  MISSING: {v}")

cur.close()
conn.close()
