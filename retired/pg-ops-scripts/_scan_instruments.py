<<<<<<< origin/main
import asyncio, asyncpg, os

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

KEYWORDS = [
    'bond', 'cert', 'token', 'credit', 'card', 'instrument',
    'warrant', 'note', 'facility', 'fund', 'asset', 'security',
    'collateral', 'escrow', 'sovereign', 'treasury', 'ledger',
    'isin', 'cusip', 'policy', 'contract', 'guarantee', 'letter',
    'debenture', 'equity', 'share', 'gold', 'commodity', 'ncd',
    'deposit', 'bill', 'tranche', 'loan', 'line', 'limit', 'lien',
    'swap', 'option', 'future', 'derivative', 'spv', 'trust',
]

<<<<<<< origin/main
DBS = ['korenet_fabric', 'korenet', 'korenet_payments', 'postgres']

async def scan(conn, db):
    schemas = await conn.fetch(
        "SELECT schema_name FROM information_schema.schemata "
        "WHERE schema_name NOT IN ('pg_catalog','information_schema','pg_toast') "
        "ORDER BY schema_name"
=======
# Azure SQL: the former databases (korenet_fabric, korenet, korenet_payments,
# postgres) are consolidated into ONE database with per-domain schemas
# (db/azure-sql/010/011/012), so one pass over every user schema replaces the
# per-database loop.


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def scan(conn, db):
    schemas = conn.fetch(
        "SELECT SCHEMA_NAME AS schema_name FROM INFORMATION_SCHEMA.SCHEMATA "
        "WHERE SCHEMA_NAME NOT IN ('sys','INFORMATION_SCHEMA','guest') "
        "AND SCHEMA_NAME NOT LIKE 'db[_]%' "
        "ORDER BY SCHEMA_NAME"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    )
    results = []
    for s in schemas:
        sc = s['schema_name']
<<<<<<< origin/main
        tables = await conn.fetch(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema=$1 AND table_type='BASE TABLE'", sc
=======
        tables = conn.fetch(
            "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE'", sc
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        )
        for t in tables:
            tname = t['table_name'].lower()
            if any(k in tname for k in KEYWORDS):
                try:
<<<<<<< origin/main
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
=======
                    cnt = conn.fetchval(f'SELECT COUNT_BIG(*) FROM {_q(sc)}.{_q(t["table_name"])}')
                    if cnt and cnt > 0:
                        results.append((db, sc, t['table_name'], cnt))
                except Exception:
                    pass
    return results

def main():
    all_results = []
    try:
        conn = connect()
        try:
            db = conn.fetchval("SELECT DB_NAME()")
            all_results.extend(scan(conn, db))
        finally:
            conn.close()
    except Exception as e:
        print(f"ERROR: {e}")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    all_results.sort(key=lambda x: x[3], reverse=True)
    print(f"\n{'DB':<22} {'Schema':<22} {'Table':<50} {'Rows':>8}")
    print("-" * 108)
    for db, sc, tbl, cnt in all_results:
        print(f"{db:<22} {sc:<22} {tbl:<50} {cnt:>8,}")

<<<<<<< origin/main
asyncio.run(main())
=======
main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

