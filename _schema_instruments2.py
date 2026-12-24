
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os, json

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]

TARGETS = [
    # Already know these exist — get schemas + samples
    ('korenet_fabric', 'public', 'CardVaultPairings'),
    ('korenet_fabric', 'public', 'FundingSourceConfigs'),
    ('korenet_fabric', 'public', 'CardNetworkRegistrations'),
    ('korenet_fabric', 'public', 'CardIssuerRegistrations'),
    ('korenet_fabric', 'public', 'MastercardNetworkRouting'),
    ('korenet_fabric', 'public', 'FundingSourceRegistrations'),
    ('korenet_fabric', 'public', 'CardTransactions'),
    ('korenet_fabric', 'public', 'TreasuryWhitelistedWallets'),
    ('korenet_fabric', 'card_issuance', 'issued_cards'),
    ('korenet_fabric', 'card_issuance', 'vault_instrument_bindings'),
    ('korenet_fabric', 'card_issuance', 'limits_profiles'),
    ('postgres', 'genesis_finalization', 'treasury_profiles'),
]

# Also do a broad scan of bond/cert/sovereign related tables
BROAD_KEYWORDS = ['bond', 'cert', 'ncd', 'sovereign', 'warrant', 'treasury', 'fund', 'gold', 'commodity', 'token', 'asset', 'security', 'debenture', 'equity', 'share', 'isin']
BROAD_DBS = ['korenet_fabric', 'korenet', 'postgres']

async def main():
    conns = {}
    for db, schema, tbl in TARGETS:
        if db not in conns:
            conns[db] = await asyncpg.connect(BASE + f'/{db}?sslmode=require')
        c = conns[db]
        try:
            cols = await c.fetch(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema=$1 AND table_name=$2 ORDER BY ordinal_position",
                schema, tbl
            )
            cnt = await c.fetchval(f'SELECT COUNT(*) FROM "{schema}"."{tbl}"')
            print(f'\n=== {db}.{schema}.{tbl} ({cnt} rows) ===')
            for col in cols:
                print(f'  {col["column_name"]}  {col["data_type"]}')
            row = await c.fetchrow(f'SELECT * FROM "{schema}"."{tbl}" LIMIT 1')
            if row:
                print(f'  SAMPLE: {dict(row)}')
        except Exception as e:
            print(f'\n=== {db}.{schema}.{tbl} ERROR: {e} ===')

    # Broad scan
    print('\n\n=== BROAD SCAN ===')
    for db in BROAD_DBS:
        if db not in conns:
            try:
                conns[db] = await asyncpg.connect(BASE + f'/{db}?sslmode=require')
            except Exception as e:
                print(f'Cannot connect to {db}: {e}')
                continue
        c = conns[db]
        schemas = await c.fetch(
            "SELECT schema_name FROM information_schema.schemata "
            "WHERE schema_name NOT IN ('pg_catalog','information_schema','pg_toast')"
        )
        for s in schemas:
            sc = s['schema_name']
            tables = await c.fetch(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema=$1 AND table_type='BASE TABLE'", sc
            )
            for t in tables:
                tname = t['table_name'].lower()
                if any(k in tname for k in BROAD_KEYWORDS):
                    try:
                        cnt = await c.fetchval(f'SELECT COUNT(*) FROM "{sc}"."{t["table_name"]}"')
                        if cnt and cnt > 0:
                            cols = await c.fetch(
                                "SELECT column_name FROM information_schema.columns "
                                "WHERE table_schema=$1 AND table_name=$2 ORDER BY ordinal_position LIMIT 8",
                                sc, t['table_name']
                            )
                            col_list = ', '.join(r['column_name'] for r in cols)
                            print(f"  {db}.{sc}.{t['table_name']} ({cnt} rows) — cols: {col_list}")
                    except:
                        pass

    for c in conns.values():
        await c.close()

asyncio.run(main())
