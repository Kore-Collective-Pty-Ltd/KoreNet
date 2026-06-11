import asyncio, asyncpg

async def main():
    fab = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    for tbl in ['vaults', 'crypto_wallets', 'crypto_transactions']:
        cols = await fab.fetch(f"SELECT column_name FROM information_schema.columns WHERE table_name='{tbl}' ORDER BY ordinal_position")
        count = await fab.fetchval(f'SELECT COUNT(*) FROM "{tbl}"')
        print(f"\n{tbl} ({count} rows): {[c['column_name'] for c in cols]}")
        if count > 0:
            row = await fab.fetchrow(f'SELECT * FROM "{tbl}" LIMIT 1')
            print(f"  Sample: { {k: str(v)[:50] for k,v in dict(row).items()} }")
    await fab.close()

asyncio.run(main())
