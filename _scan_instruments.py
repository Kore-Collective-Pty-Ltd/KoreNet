
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]

KEYWORDS = [
    'bond', 'cert', 'token', 'credit', 'card', 'instrument',
    'warrant', 'note', 'facility', 'fund', 'asset', 'security',
    'collateral', 'escrow', 'sovereign', 'treasury', 'ledger',
    'isin', 'cusip', 'policy', 'contract', 'guarantee', 'letter',
    'debenture', 'equity', 'share', 'gold', 'commodity', 'ncd',
    'deposit', 'bill', 'tranche', 'loan', 'line', 'limit', 'lien',
    'swap', 'option', 'future', 'derivative', 'spv', 'trust',
]

DBS = ['korenet_fabric', 'korenet', 'korenet_payments', 'postgres']

async def scan(conn, db):
    schemas = await conn.fetch(
        "SELECT schema_name FROM information_schema.schemata "
        "WHERE schema_name NOT IN ('pg_catalog','information_schema','pg_toast') "
        "ORDER BY schema_name"
    )
    results = []
    for s in schemas:
        sc = s['schema_name']
        tables = await conn.fetch(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema=$1 AND table_type='BASE TABLE'", sc
        )
        for t in tables:
            tname = t['table_name'].lower()
            if any(k in tname for k in KEYWORDS):
                try:
                    cnt = await conn.fetchval(f'SELECT COUNT(*) FROM "{sc}"."{t["table_name"]}"')
                    if cnt and cnt > 0:
                        results.append((db, sc, t['table_name'], cnt))
                except:
                    pass
    return results

async def main():
    all_results = []
    for db in DBS:
        try:
            conn = await asyncpg.connect(BASE + f'/{db}?sslmode=require')
            r = await scan(conn, db)
            all_results.extend(r)
            await conn.close()
        except Exception as e:
            print(f"ERROR {db}: {e}")

    all_results.sort(key=lambda x: x[3], reverse=True)
    print(f"\n{'DB':<22} {'Schema':<22} {'Table':<50} {'Rows':>8}")
    print("-" * 108)
    for db, sc, tbl, cnt in all_results:
        print(f"{db:<22} {sc:<22} {tbl:<50} {cnt:>8,}")

asyncio.run(main())
