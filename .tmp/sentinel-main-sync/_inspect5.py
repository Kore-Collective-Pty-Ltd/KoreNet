import asyncio, asyncpg

BASE = "postgresql://bryanadmin:S%21exy%21%40%2312345@korenetprog.postgres.database.azure.com:5432/"

async def list_tables(db):
    try:
        p = await asyncpg.create_pool(dsn=BASE+db, ssl="require", min_size=1, max_size=1, command_timeout=10)
        async with p.acquire() as c:
            rows = await c.fetch(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY table_name"
            )
            tables = [r["table_name"] for r in rows]
            print(f"\n=== {db} ({len(tables)} tables) ===")
            for t in tables[:20]:
                print(f"  {t}")
        await p.close()
    except Exception as e:
        print(f"{db} ERR: {str(e)[:80]}")

async def main():
    dbs = ["korenet_payments", "korenet_treasury", "korenet_onboarding", 
           "korenet_accounts", "korenet", "korenet_ledger", "korenet_cards"]
    for db in dbs:
        await list_tables(db)

asyncio.run(main())
