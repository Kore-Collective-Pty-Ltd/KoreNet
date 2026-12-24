# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncpg, asyncio, os
async def f():
    crm_dsn = os.environ['KORENET_CRM_PG_CONNECTION_STRING']
    cc = await asyncpg.connect(crm_dsn)

    for tbl in ('crm_beneficiaries', 'crm_instruments', 'crm_payments'):
        rows = await cc.fetch("""
            SELECT column_name, data_type, column_default, is_nullable
            FROM information_schema.columns
            WHERE table_name=$1 AND table_schema='public'
            ORDER BY ordinal_position
        """, tbl)
        print(f"\n=== {tbl} ===")
        for r in rows:
            print(f"  {r['column_name']:35s} {r['data_type']:25s} nullable={r['is_nullable']} default={r['column_default'] or '(none)'}")
    await cc.close()
asyncio.run(f())
