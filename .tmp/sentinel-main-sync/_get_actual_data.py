import asyncio, asyncpg

BASE = "postgresql://bryanadmin:S%21exy%21%40%2312345@korenetprog.postgres.database.azure.com:5432/"

async def main():
    p = await asyncpg.create_pool(dsn=BASE+"korenet", ssl="require", min_size=1, max_size=1, command_timeout=15)
    async with p.acquire() as c:
        # Get all vaults
        rows = await c.fetch('SELECT * FROM vaults')
        print(f"Vaults ({len(rows)}):")
        for r in rows:
            print(dict(r))
        
        # Get cases
        p2 = await asyncpg.create_pool(dsn=BASE+"korenet_payments", ssl="require", min_size=1, max_size=1, command_timeout=15)
        async with p2.acquire() as c2:
            cases = await c2.fetch('SELECT * FROM cases')
            print(f"\nPayment Cases ({len(cases)}):")
            for case in cases:
                print(dict(case))
        await p2.close()
    await p.close()

asyncio.run(main())
