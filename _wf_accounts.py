
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)

    print("=" * 120)
    print("WELLS FARGO BANKING ACCOUNTS — crm_banking_accounts")
    print("=" * 120)
    accts = await conn.fetch(
        "SELECT id, account_number, iban, bank_name, account_type, currency, balance, "
        "       swift_bic, beneficiary_id, purpose, status "
        "FROM crm_banking_accounts "
        "WHERE LOWER(bank_name) LIKE '%wells%' OR LOWER(swift_bic) LIKE '%wfbi%' "
        "ORDER BY account_type, account_number"
    )
    for a in accts:
        print(f"  ID:           {a['id']}")
        print(f"  AcctNum:      {a['account_number']}")
        print(f"  Bank:         {a['bank_name']}  SWIFT: {a['swift_bic']}")
        print(f"  Type:         {a['account_type']}  Purpose: {a['purpose']}")
        print(f"  CCY/Balance:  {a['currency']} {a['balance']}")
        print(f"  BeneficiaryID:{a['beneficiary_id']}")
        print(f"  Status:       {a['status']}")
        print("-" * 80)
    print(f"Total: {len(accts)}\n")

    # Also show current VZ vault beneficiaries
    print("=" * 120)
    print("VZ VAULT CURRENT BENEFICIARIES (crm_instruments)")
    print("=" * 120)
    vaults = await conn.fetch(
        "SELECT instrument_id, name, currency, beneficiary_id "
        "FROM crm_instruments "
        "WHERE instrument_id LIKE 'VAULT-%VZ%' OR instrument_id LIKE 'VAULT-VZ%' "
        "ORDER BY instrument_id"
    )
    for v in vaults:
        print(f"  {v['instrument_id']}  CCY:{v['currency']}  BeneficiaryID:{v['beneficiary_id']}")

    await conn.close()

asyncio.run(run())
