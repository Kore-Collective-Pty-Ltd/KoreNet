import asyncio, asyncpg

async def check():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    tables = await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'crm_%' ORDER BY tablename")
    print(f"=== ALL CRM TABLES ({len(tables)}) ===")
    for t in tables:
        n = await conn.fetchval(f"SELECT COUNT(*) FROM {t['tablename']}")
        print(f"  {t['tablename']}: {n}")
    await conn.close()

asyncio.run(check())
