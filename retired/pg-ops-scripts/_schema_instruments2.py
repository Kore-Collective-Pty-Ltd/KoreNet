<<<<<<< origin/main
import asyncio, asyncpg, os, json

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]

TARGETS = [
    # Already know these exist — get schemas + samples
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

TARGETS = [
    # Already know these exist — get schemas + samples
    # (former PG db, schema, table) -- resolved to the Azure SQL schema by _sql_schema()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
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
=======
# Azure SQL: the former korenet_fabric / korenet / postgres databases are
# consolidated into one database, so the broad scan covers every user schema.


def _sql_schema(db, schema):
    """Former PG (db, schema) -> Azure SQL schema (db/azure-sql/010-012):
    a database's `public` schema becomes the db-derived schema
    (korenet_<x> -> <x>; korenet, postgres verbatim); named schemas are kept."""
    if schema != 'public':
        return schema
    return db[len('korenet_'):] if db.startswith('korenet_') else db


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def main():
    c = connect()
    try:
        for db, schema, tbl in TARGETS:
            sc = _sql_schema(db, schema)
            try:
                cols = c.fetch(
                    "SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
                    sc, tbl
                )
                cnt = c.fetchval(f'SELECT COUNT_BIG(*) FROM {_q(sc)}.{_q(tbl)}')
                print(f'\n=== {db}.{schema}.{tbl} -> {sc}.{tbl} ({cnt} rows) ===')
                for col in cols:
                    print(f'  {col["column_name"]}  {col["data_type"]}')
                row = c.fetchrow(f'SELECT TOP (1) * FROM {_q(sc)}.{_q(tbl)}')
                if row:
                    print(f'  SAMPLE: {dict(row)}')
            except Exception as e:
                print(f'\n=== {db}.{schema}.{tbl} -> {sc}.{tbl} ERROR: {e} ===')

        # Broad scan
        print('\n\n=== BROAD SCAN ===')
        db = c.fetchval("SELECT DB_NAME()")
        schemas = c.fetch(
            "SELECT SCHEMA_NAME AS schema_name FROM INFORMATION_SCHEMA.SCHEMATA "
            "WHERE SCHEMA_NAME NOT IN ('sys','INFORMATION_SCHEMA','guest') "
            "AND SCHEMA_NAME NOT LIKE 'db[_]%'"
        )
        for s in schemas:
            sc = s['schema_name']
            tables = c.fetch(
                "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
                "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE'", sc
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            )
            for t in tables:
                tname = t['table_name'].lower()
                if any(k in tname for k in BROAD_KEYWORDS):
                    try:
<<<<<<< origin/main
                        cnt = await c.fetchval(f'SELECT COUNT(*) FROM "{sc}"."{t["table_name"]}"')
                        if cnt and cnt > 0:
                            cols = await c.fetch(
                                "SELECT column_name FROM information_schema.columns "
                                "WHERE table_schema=$1 AND table_name=$2 ORDER BY ordinal_position LIMIT 8",
=======
                        cnt = c.fetchval(f'SELECT COUNT_BIG(*) FROM {_q(sc)}.{_q(t["table_name"])}')
                        if cnt and cnt > 0:
                            cols = c.fetch(
                                "SELECT TOP (8) COLUMN_NAME AS column_name FROM INFORMATION_SCHEMA.COLUMNS "
                                "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                                sc, t['table_name']
                            )
                            col_list = ', '.join(r['column_name'] for r in cols)
                            print(f"  {db}.{sc}.{t['table_name']} ({cnt} rows) — cols: {col_list}")
<<<<<<< origin/main
                    except:
                        pass

    for c in conns.values():
        await c.close()

asyncio.run(main())
=======
                    except Exception:
                        pass
    finally:
        c.close()

main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
