import sys, psycopg2, re
sys.path.insert(0, '.')
from nostro_settlement_routing import (
    SA_NOSTRO_ACCOUNTS, SA_VOSTRO_ACCOUNTS, INTERNATIONAL_VOSTRO_ACCOUNTS,
    INTERNATIONAL_NOSTRO_ACCOUNTS, CORRESPONDENT_ACCOUNTS,
    TREASURY_SUBACCOUNTS, OPERATIONAL_ACCOUNTS, SETTLEMENT_ACCOUNTS
)

ALL = {
    **SA_NOSTRO_ACCOUNTS, **SA_VOSTRO_ACCOUNTS,
    **INTERNATIONAL_VOSTRO_ACCOUNTS, **INTERNATIONAL_NOSTRO_ACCOUNTS,
    **CORRESPONDENT_ACCOUNTS, **TREASURY_SUBACCOUNTS,
    **OPERATIONAL_ACCOUNTS, **SETTLEMENT_ACCOUNTS
}

# Collect unique vault IDs from routing file
vault_ids_in_file = sorted(set(v.get('vault_id','') for v in ALL.values() if v.get('vault_id')))
print(f'Total accounts: {len(ALL)}')
print(f'Unique vault IDs in routing file: {len(vault_ids_in_file)}')
print('\nAll vault IDs from routing file:')
for vid in vault_ids_in_file:
    print(f'  {vid}')

# Connect DB and check existence
conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com', port=5432,
    dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require'
)
cur = conn.cursor()
cur.execute('SELECT "Id" FROM "Vaults" ORDER BY "Id"')
db_vaults = {r[0] for r in cur.fetchall()}
print(f'\nDB has {len(db_vaults)} total vaults')

missing = [vid for vid in vault_ids_in_file if vid not in db_vaults]
present = [vid for vid in vault_ids_in_file if vid in db_vaults]
print(f'\nPresent in DB ({len(present)}): {present}')
print(f'\nMissing from DB ({len(missing)}):')
for m in missing:
    print(f'  {m}')

conn.close()
