"""Full audit of ALL korenet_fabric data available for CRM import."""
import asyncio
import asyncpg

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', ssl='require')

async def main():
    fabric = await asyncpg.connect(database='korenet_fabric', **PG)
    crm = await asyncpg.connect(database='korenet_crm', **PG)
    
    # All fabric schemas
    schemas = await fabric.fetch("SELECT schema_name FROM information_schema.schemata WHERE schema_name NOT IN ('pg_catalog','information_schema','pg_toast') ORDER BY schema_name")
    print(f"=== FABRIC SCHEMAS: {[s['schema_name'] for s in schemas]} ===\n")
    
    # All tables with row counts
    print("=== FABRIC TABLES WITH DATA ===")
    tables = await fabric.fetch("""
        SELECT schemaname, tablename FROM pg_tables 
        WHERE schemaname NOT IN ('pg_catalog','information_schema')
        ORDER BY schemaname, tablename
    """)
    for t in tables:
        try:
            n = await fabric.fetchval(f"SELECT COUNT(*) FROM \"{t['schemaname']}\".\"{t['tablename']}\"")
            if n > 0:
                print(f"  {t['schemaname']}.{t['tablename']}: {n}")
        except:
            pass
    
    # Also check other databases
    print("\n=== OTHER DATABASES ===")
    for db in ['korenet_payments', 'korenet', 'postgres']:
        try:
            conn = await asyncpg.connect(database=db, **PG)
            tables2 = await conn.fetch("""
                SELECT schemaname, tablename FROM pg_tables 
                WHERE schemaname NOT IN ('pg_catalog','information_schema')
                ORDER BY schemaname, tablename
            """)
            has_data = []
            for t2 in tables2:
                try:
                    n2 = await conn.fetchval(f"SELECT COUNT(*) FROM \"{t2['schemaname']}\".\"{t2['tablename']}\"")
                    if n2 > 0:
                        has_data.append(f"{t2['schemaname']}.{t2['tablename']}: {n2}")
                except:
                    pass
            if has_data:
                print(f"\n  [{db}]")
                for h in has_data:
                    print(f"    {h}")
            await conn.close()
        except Exception as e:
            print(f"  [{db}]: {e}")
    
    # Current CRM state
    print("\n=== CURRENT CRM STATE ===")
    crm_tables = await crm.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'crm_%' ORDER BY tablename")
    for t in crm_tables:
        n = await crm.fetchval(f"SELECT COUNT(*) FROM {t['tablename']}")
        if n > 0:
            print(f"  {t['tablename']}: {n}")
    
    await fabric.close()
    await crm.close()

asyncio.run(main())
