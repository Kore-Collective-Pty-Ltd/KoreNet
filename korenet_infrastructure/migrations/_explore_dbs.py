"""Explore CRM + NCD portal tables in parallel."""
import asyncio, json

PG_CRM  = dict(host="korenetprog.postgres.database.azure.com", port=5432, user="bryanadmin", password="S!exy!@#12345", database="korenet_crm",   ssl="require")
PG_MAIN = dict(host="korenetprog.postgres.database.azure.com", port=5432, user="bryanadmin", password="S!exy!@#12345", database="korenet_fabric", ssl="require")

async def explore(label, kw, patterns):
    import asyncpg
    try:
        conn = await asyncpg.connect(**kw, timeout=15)
        rows = await conn.fetch("""
            SELECT table_schema, table_name
            FROM information_schema.tables
            WHERE table_type = 'BASE TABLE'
              AND table_schema NOT IN ('pg_catalog','information_schema')
            ORDER BY table_schema, table_name
        """)
        tables = [(r["table_schema"], r["table_name"]) for r in rows]
        # Filter by patterns
        matched = [(s,t) for s,t in tables if any(p in t.lower() for p in patterns)]
        # Also get counts for matched tables
        results = {}
        for schema, tbl in matched[:40]:
            try:
                cnt = await conn.fetchval(f'SELECT COUNT(*) FROM "{schema}"."{tbl}"')
                results[f"{schema}.{tbl}"] = cnt
            except Exception as e:
                results[f"{schema}.{tbl}"] = f"ERR:{e}"
        await conn.close()
        return label, tables[:80], results
    except Exception as e:
        return label, [], {"error": str(e)}

async def main():
    tasks = [
        explore("CRM",  PG_CRM,  ["instrument","bond","bill","ncd","isin","cusip","securities","issuance","treasury","certificate","fund","asset","portfolio","holding","position","client","account","entity","institution","bank","corporate","sovereign"]),
        explore("MAIN", PG_MAIN, ["instrument","bond","bill","ncd","isin","cusip","securities","issuance","treasury","certificate","fund","asset","portfolio","holding","position","ncd_issuances"]),
    ]
    for label, all_tables, matched in await asyncio.gather(*tasks):
        print(f"\n=== {label} — all tables ({len(all_tables)}) ===")
        for s,t in all_tables:
            print(f"  {s}.{t}")
        print(f"\n  Matched instrument/financial tables:")
        for k,v in matched.items():
            print(f"    {k}: {v} rows")

asyncio.run(main())
