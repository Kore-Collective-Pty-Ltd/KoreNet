import asyncio, asyncpg

BASE = "postgresql://bryanadmin:S%21exy%21%40%2312345@korenetprog.postgres.database.azure.com:5432/"

async def list_and_count(db):
    try:
        p = await asyncpg.create_pool(dsn=BASE+db, ssl="require", min_size=1, max_size=1, command_timeout=15)
        async with p.acquire() as c:
            rows = await c.fetch(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY table_name"
            )
            tables = [r["table_name"] for r in rows]
            print(f"\n=== {db} ({len(tables)} tables) ===")
            for t in tables:
                try:
                    cnt = await c.fetchval(f'SELECT COUNT(*) FROM "{t}"')
                    if cnt and cnt > 0:
                        row = await c.fetchrow(f'SELECT * FROM "{t}" LIMIT 1')
                        print(f"  [DATA] {t}: {cnt} rows. Cols: {list(row.keys())[:6]}")
                except Exception:
                    pass
        await p.close()
    except Exception as e:
        print(f"{db} ERR: {str(e)[:80]}")

async def main():
    for db in ["korenet_sovereign", "korenet_fabric", "korenet_compliance", "korenet_visibility", "koreops"]:
        await list_and_count(db)

asyncio.run(main())
