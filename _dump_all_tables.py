
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]
DBS = ['korenet_fabric', 'korenet', 'korenet_payments', 'postgres', 'blockscout']

async def main():
    for db in DBS:
        try:
            conn = await asyncpg.connect(BASE + f'/{db}?sslmode=require')
            schemas = await conn.fetch(
                "SELECT schema_name FROM information_schema.schemata "
                "WHERE schema_name NOT IN ('pg_catalog','information_schema','pg_toast') ORDER BY 1"
            )
            for s in schemas:
                sc = s['schema_name']
                tables = await conn.fetch(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema=$1 AND table_type='BASE TABLE' ORDER BY 1", sc
                )
                for t in tables:
                    try:
                        cnt = await conn.fetchval(f'SELECT COUNT(*) FROM "{sc}"."{t["table_name"]}"')
                        if cnt and cnt > 0:
                            print(f"{db}\t{sc}\t{t['table_name']}\t{cnt}")
                    except:
                        pass
            await conn.close()
        except Exception as e:
            print(f"ERROR {db}: {e}")

asyncio.run(main())
