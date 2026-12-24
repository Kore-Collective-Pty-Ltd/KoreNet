
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os
async def main():
    c = await asyncpg.connect(os.environ['KORENET_CRM_PG_CONNECTION_STRING'])
    # cols
    cols = await c.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='crm_beneficiaries' ORDER BY ordinal_position")
    print("COLS:", [r['column_name'] for r in cols])
    # blackstone
    rows = await c.fetch("SELECT * FROM crm_beneficiaries WHERE name ILIKE '%black%' LIMIT 5")
    print("BLACK:", [dict(r) for r in rows])
    n = await c.fetchval("SELECT COUNT(*) FROM crm_beneficiaries")
    ni = await c.fetchval("SELECT COUNT(*) FROM crm_instruments")
    print(f"Total bens={n} instruments={ni}")
    await c.close()
asyncio.run(main())
