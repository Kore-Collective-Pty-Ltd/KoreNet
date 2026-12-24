
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)

    print("=" * 120)
    print("VZ / ZULU VAULTS (crm_vaults)")
    print("=" * 120)
    vaults = await conn.fetch(
        "SELECT vault_id, name, vault_type, currency, balance, status, beneficiary_id, instrument_id "
        "FROM crm_vaults "
        "WHERE LOWER(name) LIKE '%vz%' OR LOWER(vault_id) LIKE '%vz%' "
        "   OR LOWER(name) LIKE '%zulu%' OR LOWER(vault_id) LIKE '%zulu%' "
        "ORDER BY name"
    )
    print(f"{'VAULT_ID':<42} {'NAME':<55} {'CCY':<6} {'BALANCE':>20} STATUS")
    print("-" * 140)
    for r in vaults:
        print(f"{r['vault_id']:<42} {r['name']:<55} {r['currency']:<6} {float(r['balance'] or 0):>20,.2f} {r['status']}")
    print(f"\nTotal vaults: {len(vaults)}")

    print()
    print("=" * 120)
    print("VZ / ZULU BANKING ACCOUNTS (crm_banking_accounts)")
    print("=" * 120)
    accounts = await conn.fetch(
        "SELECT id, account_number, iban, bank_name, account_type, currency, balance, swift_bic, status, beneficiary_id, purpose "
        "FROM crm_banking_accounts "
        "WHERE LOWER(bank_name) LIKE '%vz%' OR LOWER(account_number) LIKE '%vz%' "
        "   OR LOWER(bank_name) LIKE '%zulu%' OR LOWER(account_number) LIKE '%zulu%' "
        "   OR LOWER(purpose) LIKE '%vz%' OR LOWER(purpose) LIKE '%zulu%' "
        "ORDER BY account_type, account_number"
    )
    print(f"{'ACCOUNT_ID':<38} {'ACCOUNT_NUMBER':<30} {'BANK_NAME':<35} {'TYPE':<20} {'CCY':<6} {'BALANCE':>20} SWIFT/BIC")
    print("-" * 180)
    for r in accounts:
        print(f"{str(r['id']):<38} {(r['account_number'] or ''):<30} {r['bank_name']:<35} {r['account_type']:<20} {r['currency']:<6} {float(r['balance'] or 0):>20,.2f} {r['swift_bic'] or ''}")
    if not accounts:
        print("  (no results)")
    print(f"\nTotal accounts: {len(accounts)}")

    await conn.close()

asyncio.run(run())
