import asyncio, asyncpg, os

# W26 credential scrub: no hardcoded DSN/password. Fail closed when unset.
BASE = os.environ.get("KORENET_PG_BASE_URL")
if not BASE:
    raise RuntimeError(
        "KORENET_PG_BASE_URL env var is required (postgres base DSN ending in '/') — "
        "no hardcoded DSN fallback permitted (W26)."
    )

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
