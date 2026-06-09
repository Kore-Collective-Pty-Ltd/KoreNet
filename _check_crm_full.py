import asyncio, asyncpg

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')

async def main():
    conn = await asyncpg.connect(**PG)
    # List all tables
    tables = await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
    print("=== ALL CRM TABLES ===")
    for t in tables:
        n = await conn.fetchval(f"SELECT COUNT(*) FROM {t['tablename']}")
        print(f"  {t['tablename']}: {n}")
    await conn.close()

asyncio.run(main())
