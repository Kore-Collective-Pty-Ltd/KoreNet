
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)

    for t in ['crm_beneficiaries', 'crm_banking_accounts', 'crm_instruments']:
        cols = await conn.fetch(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = $1 ORDER BY ordinal_position",
            t
        )
        print(t + ':', [c['column_name'] for c in cols])

    print()
    print("BRYAN MAIDEN beneficiaries:")
    rows = await conn.fetch("SELECT * FROM crm_beneficiaries WHERE LOWER(name) LIKE '%bryan%' OR LOWER(name) LIKE '%maiden%'")
    for r in rows:
        print(dict(r))

    await conn.close()

asyncio.run(run())
