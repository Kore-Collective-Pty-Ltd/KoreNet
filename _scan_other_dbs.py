
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]

OTHER_DBS = [
    'korenet_ledger', 'korenet_sovereign', 'korenet_persistence',
    'korenet_mlg_anomaly', 'korenet_sentinel_inbound', 'korenet_oracle',
    'korenet_mesh', 'korenet_bridge', 'korenet_kma',
    'korenet', 'korenet_payments', 'korenet_fabric',
]

async def scan_one(db):
    dsn = BASE + f'/{db}?sslmode=require'
    results = []
    try:
        conn = await asyncio.wait_for(asyncpg.connect(dsn), timeout=8)
        tables = await conn.fetch(
            "SELECT schemaname, tablename FROM pg_tables "
            "WHERE schemaname NOT IN ('pg_catalog','information_schema') "
            "ORDER BY schemaname, tablename"
        )
        for row in tables:
            s, t = row['schemaname'], row['tablename']
            try:
                n = await asyncio.wait_for(conn.fetchval(f'SELECT COUNT(*) FROM "{s}"."{t}"'), timeout=5)
                if n and n > 0:
                    results.append((n, s, t))
            except:
                pass
        await conn.close()
    except Exception as e:
        results.append((0, 'ERROR', str(e)))
    return db, results

async def main():
    tasks = [scan_one(db) for db in OTHER_DBS]
    all_results = await asyncio.gather(*tasks)
    for db, rows in all_results:
        if rows:
            print(f'\n=== {db} ===')
            for n, s, t in rows:
                if s == 'ERROR':
                    print(f'  ERROR: {t}')
                else:
                    print(f'  {n:6d}  {s}.{t}')

asyncio.run(main())
