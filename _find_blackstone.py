
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os
BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]
async def main():
    c = await asyncpg.connect(BASE + '/korenet_fabric?sslmode=require')
    # check if beneficiaries table has blackstone
    tabs = await c.fetch("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='public' AND table_type='BASE TABLE'
        ORDER BY table_name
    """)
    for t in tabs:
        tn = t['table_name']
        try:
            rows = await c.fetch(f"SELECT * FROM {tn} WHERE CAST(ROW({tn}.*) AS TEXT) ILIKE '%blackst%' LIMIT 5")
            if rows:
                print(f"FOUND in {tn}: {[dict(r) for r in rows[:2]]}")
        except: pass
    await c.close()
asyncio.run(main())
