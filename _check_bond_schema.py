# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncpg, asyncio, os
async def f():
    dsn = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/',1)[0]+'/korenet_fabric?sslmode=require'
    c = await asyncpg.connect(dsn)
    rows = await c.fetch("""
        SELECT column_name, data_type, column_default, is_nullable
        FROM information_schema.columns
        WHERE table_name='bond_records' AND table_schema='public'
        ORDER BY ordinal_position LIMIT 8
    """)
    for r in rows:
        print(r['column_name'], '|', r['data_type'], '|', r['column_default'], '|', r['is_nullable'])
    await c.close()
asyncio.run(f())
