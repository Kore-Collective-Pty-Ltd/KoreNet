"""Quick audit: all fabric tables with rows > 0."""
import asyncio, asyncpg

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', ssl='require')

async def main():
    fabric = await asyncpg.connect(database='korenet_fabric', **PG)
    
    tables = await fabric.fetch("""
        SELECT schemaname, tablename FROM pg_tables 
        WHERE schemaname NOT IN ('pg_catalog','information_schema')
        ORDER BY schemaname, tablename
    """)
    
    print(f"Total tables: {len(tables)}")
    print("\n=== FABRIC TABLES WITH DATA ===")
    for t in tables:
        try:
            n = await fabric.fetchval(f'SELECT COUNT(*) FROM "{t["schemaname"]}"."{t["tablename"]}"')
            if n > 0:
                print(f"  {t['schemaname']}.{t['tablename']}: {n}")
        except Exception as e:
            pass
    
    await fabric.close()
    print("\nDone.")

asyncio.run(main())
