import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    
    # Check current state
    wallets = await conn.fetchval("SELECT COUNT(*) FROM crm_wallets")
    vaults = await conn.fetchval("SELECT COUNT(*) FROM crm_vaults")
    crypto = await conn.fetchval("SELECT COUNT(*) FROM crm_crypto_transactions")
    print(f"Current: {wallets} wallets, {vaults} vaults, {crypto} crypto txs")
    
    # Import crypto vaults from korenet_fabric
    conn2 = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    
    # Check what vault tables exist in fabric
    tables = await conn2.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename ILIKE '%vault%' ORDER BY tablename")
    print(f"\nFabric vault tables: {[t['tablename'] for t in tables]}")
    
    # Check wallet tables
    wtables = await conn2.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename ILIKE '%wallet%' ORDER BY tablename")
    print(f"Fabric wallet tables: {[t['tablename'] for t in wtables]}")
    
    # Check crypto tables
    ctables = await conn2.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' AND (tablename ILIKE '%crypto%' OR tablename ILIKE '%token%' OR tablename ILIKE '%blockchain%') ORDER BY tablename")
    print(f"Fabric crypto tables: {[t['tablename'] for t in ctables]}")
    
    # Get vault data from fabric
    for t in tables:
        tn = t['tablename']
        count = await conn2.fetchval(f"SELECT COUNT(*) FROM {tn}")
        if count > 0:
            cols = await conn2.fetch(f"SELECT column_name FROM information_schema.columns WHERE table_name='{tn}' ORDER BY ordinal_position")
            col_names = [c['column_name'] for c in cols[:8]]
            print(f"  {tn}: {count} rows, cols: {col_names}")
    
    for t in wtables:
        tn = t['tablename']
        count = await conn2.fetchval(f"SELECT COUNT(*) FROM {tn}")
        if count > 0:
            cols = await conn2.fetch(f"SELECT column_name FROM information_schema.columns WHERE table_name='{tn}' ORDER BY ordinal_position")
            col_names = [c['column_name'] for c in cols[:8]]
            print(f"  {tn}: {count} rows, cols: {col_names}")
    
    for t in ctables:
        tn = t['tablename']
        count = await conn2.fetchval(f"SELECT COUNT(*) FROM {tn}")
        if count > 0:
            cols = await conn2.fetch(f"SELECT column_name FROM information_schema.columns WHERE table_name='{tn}' ORDER BY ordinal_position")
            col_names = [c['column_name'] for c in cols[:8]]
            print(f"  {tn}: {count} rows, cols: {col_names}")
    
    await conn.close()
    await conn2.close()

asyncio.run(main())
