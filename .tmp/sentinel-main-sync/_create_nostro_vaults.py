"""
Create all nostro/vostro vault records in the Vaults table.
These are KoreNet's correspondent banking vaults - one per bank relationship.
Vaults must exist before nostro accounts can be assigned to them.
"""
import sys
import uuid
from datetime import datetime, timezone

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

all_accounts = (
    list(SA_NOSTRO_ACCOUNTS.values()) +
    list(SA_VOSTRO_ACCOUNTS.values()) +
    list(INTERNATIONAL_NOSTRO_ACCOUNTS.values())
)

# Deduplicate by vault_id (some banks have multiple account types on same vault)
seen = {}
for acc in all_accounts:
    vid = acc['vault_id']
    if vid not in seen:
        seen[vid] = acc

# Check which ones already exist
placeholders = ','.join(['%s'] * len(seen))
cur.execute(
    f'SELECT "Id" FROM "Vaults" WHERE "Id" IN ({placeholders})',
    list(seen.keys())
)
existing = set(r[0] for r in cur.fetchall())
to_create = {vid: acc for vid, acc in seen.items() if vid not in existing}

print(f"Vaults already in DB:  {len(existing)}")
print(f"Vaults to create:      {len(to_create)}")

now = datetime.now(timezone.utc)

insert_sql = """
INSERT INTO "Vaults" (
    "Id", "Balance", "Currency", "VaultName", "VaultType",
    "IsPayLockXVault", "MultiSigThreshold",
    "WeeklyLimit", "DailyLimit", "PerTxLimit",
    "OwnerId", "Custodian",
    "IsLocked", "OrganizationType",
    "EnableInfinityFeatures", "EnableDrawdownManagement", "EnableImmediateSettlement",
    "CreatedAt", "LastModified",
    "PairedWallets", "IssuedCards", "IntegrationTags"
) VALUES (
    %s, %s, %s, %s, 0,
    false, 1,
    %s, %s, %s,
    'korenet-sovereign', 'korenet-treasury',
    false, 2,
    false, false, true,
    %s, %s,
    '{}', '{}', '{}'
)
ON CONFLICT ("Id") DO NOTHING
"""

created = 0
for vault_id, acc in sorted(to_create.items()):
    balance = acc.get('balance', 0.0)
    currency = acc.get('currency', 'USD')
    bank_name = acc.get('bank_name', vault_id)
    # Institutional vault limits — set high for correspondent banking
    weekly_limit  = max(balance * 3, 500_000_000_000.0)
    daily_limit   = max(balance * 1, 100_000_000_000.0)
    per_tx_limit  = max(balance * 0.1, 10_000_000_000.0)

    cur.execute(insert_sql, (
        vault_id, balance, currency, bank_name,
        weekly_limit, daily_limit, per_tx_limit,
        now, now
    ))
    print(f"  CREATED: {vault_id} | {currency} | {bank_name}")
    created += 1

conn.commit()
print(f"\nDone — {created} vaults created.")
cur.close()
conn.close()
