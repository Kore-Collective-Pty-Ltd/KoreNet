
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)

    # Find Bryan Maiden beneficiary
    print("=" * 120)
    print("BRYAN MAIDEN — crm_beneficiaries")
    print("=" * 120)
    benes = await conn.fetch(
        "SELECT id, name, entity_type, country, status, notes "
        "FROM crm_beneficiaries "
        "WHERE LOWER(name) LIKE '%bryan%' OR LOWER(name) LIKE '%maiden%' "
        "ORDER BY name"
    )
    for b in benes:
        print(f"  ID: {b['id']}  Name: {b['name']}  Type: {b['entity_type']}  Country: {b['country']}  Status: {b['status']}")
    print(f"Total: {len(benes)}\n")

    # Find Bryan Maiden WF banking accounts
    print("=" * 120)
    print("BRYAN MAIDEN — Wells Fargo banking accounts")
    print("=" * 120)
    bene_ids = [str(b['id']) for b in benes]
    if bene_ids:
        placeholders = ','.join(f"${i+1}" for i in range(len(bene_ids)))
        accts = await conn.fetch(
            f"SELECT id, account_number, iban, bank_name, account_type, currency, balance, swift_bic, status, beneficiary_id, purpose "
            f"FROM crm_banking_accounts "
            f"WHERE beneficiary_id::text IN ({placeholders}) "
            f"ORDER BY account_type, bank_name",
            *bene_ids
        )
        for a in accts:
            print(f"  ID:       {a['id']}")
            print(f"  AcctNum:  {a['account_number']}")
            print(f"  Bank:     {a['bank_name']}")
            print(f"  Type:     {a['account_type']}")
            print(f"  Purpose:  {a['purpose']}")
            print(f"  CCY:      {a['currency']}  Balance: {a['balance']}  SWIFT: {a['swift_bic']}  Status: {a['status']}")
            print("-" * 80)
        print(f"Total accounts: {len(accts)}\n")

    # Check crm_instruments for any paired_vault_id or account linkage on VZ vaults
    print("=" * 120)
    print("VZ VAULT COLUMNS — full schema check")
    print("=" * 120)
    cols = await conn.fetch(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_name = 'crm_instruments' ORDER BY ordinal_position"
    )
    print("crm_instruments columns:", [c['column_name'] for c in cols])

    print()
    acols = await conn.fetch(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_name = 'crm_banking_accounts' ORDER BY ordinal_position"
    )
    print("crm_banking_accounts columns:", [c['column_name'] for c in acols])

    await conn.close()

asyncio.run(run())
