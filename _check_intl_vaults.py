import sys, psycopg2
sys.path.insert(0, '.')
from nostro_settlement_routing import (
    SA_NOSTRO_ACCOUNTS, SA_VOSTRO_ACCOUNTS, INTERNATIONAL_VOSTRO_ACCOUNTS,
    INTERNATIONAL_NOSTRO_ACCOUNTS, CORRESPONDENT_ACCOUNTS
)

NOSTRO_ACCOUNTS = {**SA_NOSTRO_ACCOUNTS, **SA_VOSTRO_ACCOUNTS,
                   **INTERNATIONAL_VOSTRO_ACCOUNTS, **INTERNATIONAL_NOSTRO_ACCOUNTS,
                   **CORRESPONDENT_ACCOUNTS}

# Show international vault IDs from deploy script
intl = [(k, v) for k, v in NOSTRO_ACCOUNTS.items() if v.get('currency') != 'ZAR']
print(f'International accounts: {len(intl)}')
print('\nFirst 10 vault IDs from deploy script:')
for k, v in intl[:10]:
    print(f'  {k}: vault={v.get("vault_id")} cur={v.get("currency")}')

# Check which ones exist in DB
conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com', port=5432,
    dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require'
)
cur = conn.cursor()
vault_ids = [v.get('vault_id') for _, v in intl[:20] if v.get('vault_id')]
placeholders = ','.join(['%s'] * len(vault_ids))
cur.execute(f'SELECT "Id" FROM "Vaults" WHERE "Id" = ANY(%s)', (vault_ids,))
existing = {r[0] for r in cur.fetchall()}
print(f'\nVaults that exist in DB ({len(existing)}/{len(vault_ids)} checked):')
for vid in vault_ids:
    exists = 'OK' if vid in existing else 'MISSING'
    print(f'  {exists} {vid}')
conn.close()
