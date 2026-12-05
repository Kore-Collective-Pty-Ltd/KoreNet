import asyncio
import os

import asyncpg


async def main():
    dsn = os.environ.get("KORENET_PG_CONNECTION_STRING")
    pool = await asyncpg.create_pool(dsn=dsn, min_size=1, max_size=1, ssl="require")
    async with pool.acquire() as c:
        rows = await c.fetch(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = 'beneficiaries' AND table_schema = 'public' "
            "ORDER BY ordinal_position"
        )
        print("=== beneficiaries columns ===")
        for r in rows:
            print(r["column_name"], r["data_type"])
        rows2 = await c.fetch("SELECT count(*) FROM beneficiaries")
        print("count:", rows2[0][0])
        rows3 = await c.fetch("SELECT * FROM beneficiaries LIMIT 2")
        for r in rows3:
            print(dict(r))
    await pool.close()


asyncio.run(main())
