
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os, json

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)

    # Check available columns on instruments and vaults tables
    cols_i = await conn.fetch(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name = 'crm_instruments' ORDER BY ordinal_position"
    )
    cols_v = await conn.fetch(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name = 'crm_vaults' ORDER BY ordinal_position"
    )
    print("crm_instruments cols:", [r['column_name'] for r in cols_i])
    print("crm_vaults cols:", [r['column_name'] for r in cols_v])

    # Also check banking accounts/treasuries tables
    for tbl in ['crm_banking_accounts', 'crm_treasury_accounts', 'banking_accounts']:
        try:
            cols = await conn.fetch(
                f"SELECT column_name FROM information_schema.columns "
                f"WHERE table_name = '{tbl}' ORDER BY ordinal_position"
            )
            if cols:
                print(f"\n{tbl} cols:", [r['column_name'] for r in cols])
        except Exception as e:
            print(f"{tbl}: {e}")

    await conn.close()

asyncio.run(run())
