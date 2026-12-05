import asyncio
import os

import asyncpg


async def main():
    dsn = os.environ.get("KORENET_PG_CONNECTION_STRING")
    pool = await asyncpg.create_pool(dsn=dsn, min_size=1, max_size=1, ssl="require")
    async with pool.acquire() as c:
        rows = await c.fetch(
            "SELECT table_schema, table_name FROM information_schema.tables "
            "WHERE table_schema NOT IN ('pg_catalog','information_schema') "
            "ORDER BY table_schema, table_name LIMIT 200"
        )
        for r in rows:
            print(r["table_schema"], r["table_name"])
    await pool.close()


asyncio.run(main())
