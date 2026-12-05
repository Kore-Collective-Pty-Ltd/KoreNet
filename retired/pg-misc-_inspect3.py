import asyncio
import os

import asyncpg

DSN = os.environ.get("KORENET_PG_CONNECTION_STRING", "")


async def main():
    p = await asyncpg.create_pool(
        dsn=DSN, ssl="require", min_size=1, max_size=2, command_timeout=30
    )
    async with p.acquire() as c:
        for tbl in [
            "TreasuryRecipients",
            "TreasuryTransfers",
            "entities",
            "ledger_entries",
            "linked_bank_accounts",
            "card_transactions",
        ]:
            print(f"\n=== {tbl} ===")
            try:
                rows = await c.fetch(
                    "SELECT column_name, data_type FROM information_schema.columns "
                    "WHERE table_name=$1 AND table_schema='public' ORDER BY ordinal_position LIMIT 15",
                    tbl,
                )
                for r in rows:
                    print(r["column_name"], r["data_type"])
                cnt = await c.fetchval(f'SELECT COUNT(*) FROM "{tbl}"')
                print("count:", cnt)
            except Exception as e:
                print("ERR:", e)
    await p.close()


asyncio.run(main())
