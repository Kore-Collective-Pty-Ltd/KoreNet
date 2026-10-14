
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os, uuid
from datetime import datetime, timezone

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

# Wells Fargo account IDs to pair
WF_ACCOUNT_IDS = [
    '8330a09a-691a-44d6-9617-37c2dcee954d',
    'd3b78e16-49e4-4961-a2b8-8176d0397923',
    '4bbf44e3-f92a-4eac-9e1e-3ff8e753c750',
    '80814ff3-3e80-4290-bc8f-dc12c4d0bb92',
]

# VZ vault instrument IDs to pair (all 6 — canonical + LC aliases)
VZ_VAULT_IDS = [
    'VAULT-VZ-USD-VAULT',
    'VAULT-LC-VZ-USD-VAULT',
    'VAULT-VZ-USDT-VAULT',
    'VAULT-LC-VZ-USDT-VAULT',
    'VAULT-VZ-BTC-VAULT',
    'VAULT-LC-VZ-BTC-VAULT',
]

async def run():
    conn = await asyncpg.connect(db)
    now = datetime.now(timezone.utc)

    # Step 1 — Create Bryan Maiden Wells Fargo Operational Treasury beneficiary
    new_id = uuid.uuid4()
    ben_id = 'BEN-BWM-WF-TREASURY-001'
    await conn.execute(
        """
        INSERT INTO crm_beneficiaries (
            id, beneficiary_id, name, account_number, bic, bank_name,
            beneficiary_type, status, country, currency,
            screening_status, payment_count, total_paid_zar,
            created_at, updated_at
        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)
        ON CONFLICT DO NOTHING
        """,
        new_id, ben_id,
        'Bryan Wayne Maiden — Wells Fargo Operational Treasury',
        'ESC-WF-001-20260418', 'WFBIUS6S', 'Wells Fargo Bank, N.A.',
        'INSTITUTION', 'ACTIVE', 'US', 'USD',
        'CLEAR', 0, 0,
        now, now
    )
    print(f"[OK] Beneficiary created: {new_id}  BID:{ben_id}")

    # Step 2 — Pair WF banking accounts to Bryan Maiden treasury beneficiary
    for acct_id in WF_ACCOUNT_IDS:
        r = await conn.execute(
            "UPDATE crm_banking_accounts SET beneficiary_id = $1, updated_at = $2 WHERE id = $3",
            str(new_id), now, acct_id
        )
        print(f"[OK] WF account {acct_id} → beneficiary_id = {new_id}  ({r})")

    # Step 3 — Pair all VZ vault instruments to Bryan Maiden treasury beneficiary
    for vid in VZ_VAULT_IDS:
        r = await conn.execute(
            "UPDATE crm_instruments SET beneficiary_id = $1, updated_at = $2 WHERE instrument_id = $3",
            str(new_id), now, vid
        )
        print(f"[OK] Vault {vid} → beneficiary_id = {new_id}  ({r})")

    # Step 4 — Verify
    print()
    print("=" * 120)
    print("VERIFICATION — WF banking accounts")
    print("=" * 120)
    accts = await conn.fetch(
        "SELECT id, account_number, bank_name, beneficiary_id, status "
        "FROM crm_banking_accounts WHERE id = ANY($1::uuid[])",
        WF_ACCOUNT_IDS
    )
    for a in accts:
        print(f"  {a['id']}  {a['account_number']}  {a['bank_name']}  benef:{a['beneficiary_id']}  {a['status']}")

    print()
    print("=" * 120)
    print("VERIFICATION — VZ vault instruments")
    print("=" * 120)
    vaults = await conn.fetch(
        "SELECT instrument_id, name, currency, beneficiary_id "
        "FROM crm_instruments WHERE instrument_id = ANY($1::text[])",
        VZ_VAULT_IDS
    )
    for v in vaults:
        print(f"  {v['instrument_id']}  {v['currency']}  benef:{v['beneficiary_id']}")

    await conn.close()
    print()
    print("PAIRING COMPLETE.")

asyncio.run(run())
