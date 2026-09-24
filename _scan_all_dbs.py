import asyncio, asyncpg, os

# Use raw DSN from env var, just swap the database part
_BASE = os.getenv(
    "KORENET_PG_CONNECTION_STRING",
    "postgresql://bryanadmin:S%21exy%21%40%2312345@korenetprog.postgres.database.azure.com:5432/postgres"
)
# Strip trailing /dbname and replace
_DSNS_BASE = _BASE.rsplit("/", 1)[0]  # up to and including @host:port
DSN = _DSNS_BASE + "/{db}?sslmode=require"

async def scan_db(db):
    results = []
    try:
        conn = await asyncio.wait_for(asyncpg.connect(DSN.format(db=db)), timeout=8)
        tables = await conn.fetch(
            "SELECT schemaname, tablename FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema') ORDER BY schemaname, tablename"
        )
        for row in tables:
            schema, tbl = row['schemaname'], row['tablename']
            try:
                cnt = await asyncio.wait_for(conn.fetchval(f'SELECT COUNT(*) FROM "{schema}"."{tbl}"'), timeout=5)
                if cnt and cnt > 0:
                    results.append(f"  {schema}.{tbl}: {cnt}")
            except:
                pass
        await conn.close()
    except Exception as e:
        results.append(f"  ERROR: {e}")
    return db, results

async def main():
    master = await asyncpg.connect(DSN.format(db='postgres'))
    dbs = [r['datname'] for r in await master.fetch(
        "SELECT datname FROM pg_database WHERE datistemplate=false AND datname NOT IN ('azure_maintenance','azure_sys') ORDER BY datname"
    )]
    await master.close()

    tasks = [scan_db(db) for db in dbs]
    all_results = await asyncio.gather(*tasks)

    for db, rows in sorted(all_results):
        if rows:
            print(f"\n=== {db} ===")
            for r in rows:
                print(r)

asyncio.run(main())
