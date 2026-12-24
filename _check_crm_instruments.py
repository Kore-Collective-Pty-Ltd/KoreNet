# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio
import asyncpg
import os

async def run():
    dsn = os.environ["KORENET_CRM_PG_CONNECTION_STRING"]
    p = await asyncpg.create_pool(dsn=dsn, min_size=1, max_size=2, ssl="require")
    async with p.acquire() as c:
        rows = await c.fetch(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name='crm_instruments' ORDER BY ordinal_position"
        )
        print("=== crm_instruments columns ===")
        for r in rows:
            print(r["column_name"], "|", r["data_type"])
        rows2 = await c.fetch(
            "SELECT constraint_name, constraint_type FROM information_schema.table_constraints "
            "WHERE table_name='crm_instruments'"
        )
        for r in rows2:
            print("CONSTRAINT:", r["constraint_name"], r["constraint_type"])
    await p.close()

asyncio.run(run())
