import asyncio
import os

import asyncpg

DSN = os.environ.get("KORENET_PG_CONNECTION_STRING", "")


async def main():
    pool = await asyncpg.create_pool(
        dsn=DSN, ssl="require", min_size=1, max_size=2, command_timeout=30
    )
    async with pool.acquire() as conn:
        for tbl in [
            '"TreasuryRecipients"',
            "ledger_entries",
            '"TreasuryTransfers"',
            "entities",
            '"ProductionUsers"',
        ]:
            print(f"\n=== {tbl} ===")
            try:
                rows = await conn.fetch(
                    "SELECT column_name, data_type FROM information_schema.columns "
                    f"WHERE table_name = $1 AND table_schema = 'public' ORDER BY ordinal_position",
                    tbl.strip('"'),
                )
                for r in rows:
                    print(r["column_name"], r["data_type"])
                cnt = await conn.fetchval(f"SELECT COUNT(*) FROM {tbl}")
                print(f"count: {cnt}")
            except Exception as e:
                print(f"ERROR: {e}")
    await pool.close()


asyncio.run(main())
