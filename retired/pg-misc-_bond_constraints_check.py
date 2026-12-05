import asyncio
import os

import asyncpg

BASE = os.environ["KORENET_PG_CONNECTION_STRING"].rsplit("/", 1)[0]


async def main():
    c = await asyncpg.connect(BASE + "/korenet_fabric?sslmode=require")
    rows = await c.fetch(
        """
        SELECT conname, contype, pg_get_constraintdef(oid) def
        FROM pg_constraint
        WHERE conrelid = 'public.bond_records'::regclass
        ORDER BY contype, conname
    """
    )
    for r in rows:
        print(r["contype"], r["conname"], r["def"][:80])
    await c.close()


asyncio.run(main())
