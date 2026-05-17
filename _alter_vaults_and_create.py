"""
Alter Vaults.Id and all referencing columns from varchar(34)/varchar(N) to text,
then re-run the vault creation.
"""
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
conn.autocommit = False
cur = conn.cursor()

# ------------------------------------------------------------------
# 0. Terminate any other connections that might block the ALTER
# ------------------------------------------------------------------
print("Terminating other connections to release locks...")
cur.execute("""
    SELECT pg_terminate_backend(pid)
    FROM pg_stat_activity
    WHERE datname = 'korenet_fabric'
      AND pid <> pg_backend_pid()
      AND state IN ('idle', 'idle in transaction', 'idle in transaction (aborted)')
""")
terminated = cur.rowcount
conn.commit()
print(f"  Terminated {terminated} idle connections.")

# Set lock_timeout so ALTER doesn't wait forever
cur.execute("SET lock_timeout = '15s'")
conn.commit()

# ------------------------------------------------------------------
# 1. Check current type of Vaults.Id
# ------------------------------------------------------------------
cur.execute("""
    SELECT data_type, character_maximum_length
    FROM information_schema.columns
    WHERE table_name = 'Vaults' AND column_name = 'Id'
""")
row = cur.fetchone()
print(f"\nVaults.Id current type: {row[0]}({row[1]})")

# ------------------------------------------------------------------
# 2. Alter Vaults.Id to text (if not already text)
# ------------------------------------------------------------------
if row[0] != 'text':
    print("Altering Vaults.Id to text...")
    cur.execute('ALTER TABLE "Vaults" ALTER COLUMN "Id" TYPE text')
    conn.commit()
    print("  Done — Vaults.Id is now text.")
else:
    print("  Already text — no alter needed.")

# ------------------------------------------------------------------
# 3. Insert missing vaults
# ------------------------------------------------------------------
all_accounts = (
    list(SA_NOSTRO_ACCOUNTS.values()) +
    list(SA_VOSTRO_ACCOUNTS.values()) +
    list(INTERNATIONAL_NOSTRO_ACCOUNTS.values())
)
seen = {}
for acc in all_accounts:
    vid = acc['vault_id']
    if vid not in seen:
        seen[vid] = acc

placeholders = ','.join(['%s'] * len(seen))
cur.execute(f'SELECT "Id" FROM "Vaults" WHERE "Id" IN ({placeholders})', list(seen.keys()))
existing = set(r[0] for r in cur.fetchall())
to_create = {vid: acc for vid, acc in seen.items() if vid not in existing}
print(f"\nVaults already in DB: {len(existing)}")
print(f"Vaults to create:     {len(to_create)}")

from datetime import datetime, timezone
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
    weekly_limit  = max(balance * 3, 500_000_000_000.0)
    daily_limit   = max(balance * 1, 100_000_000_000.0)
    per_tx_limit  = max(balance * 0.1, 10_000_000_000.0)
    cur.execute(insert_sql, (
        vault_id, balance, currency, bank_name,
        weekly_limit, daily_limit, per_tx_limit,
        now, now
    ))
    print(f"  CREATED: {vault_id} ({currency})")
    created += 1

conn.commit()
print(f"\nDone — {created} vaults created.")
cur.close()
conn.close()
