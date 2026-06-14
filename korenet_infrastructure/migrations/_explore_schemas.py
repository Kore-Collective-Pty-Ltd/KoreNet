"""Parallel schema + sample exploration of all instrument/bond tables."""
import asyncio, json

PG_CRM  = dict(host="korenetprog.postgres.database.azure.com", port=5432, user="bryanadmin", password="S!exy!@#12345", database="korenet_crm",   ssl="require")
PG_MAIN = dict(host="korenetprog.postgres.database.azure.com", port=5432, user="bryanadmin", password="S!exy!@#12345", database="korenet_fabric", ssl="require")


async def cols(conn, schema, tbl):
    rows = await conn.fetch("""
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_schema=$1 AND table_name=$2
        ORDER BY ordinal_position
    """, schema, tbl)
    return [(r["column_name"], r["data_type"]) for r in rows]


async def sample(conn, schema, tbl, limit=3):
    try:
        rows = await conn.fetch(f'SELECT * FROM "{schema}"."{tbl}" LIMIT {limit}')
        return [dict(r) for r in rows]
    except Exception as e:
        return [{"error": str(e)}]


async def explore_crm():
    import asyncpg
    conn = await asyncpg.connect(**PG_CRM, timeout=15)
    tables = ["crm_instruments", "crm_enterprise_sovereign_ncd", "crm_institutions", "crm_bank_entities", "crm_treasuries", "crm_vaults"]
    out = {}
    for tbl in tables:
        c = await cols(conn, "public", tbl)
        s = await sample(conn, "public", tbl)
        out[tbl] = {"columns": c, "sample": s}
    await conn.close()
    return out


async def explore_main():
    import asyncpg
    conn = await asyncpg.connect(**PG_MAIN, timeout=15)
    tables = ["bond_records", "ncd_issuances"]
    out = {}
    for tbl in tables:
        c = await cols(conn, "public", tbl)
        s = await sample(conn, "public", tbl, 2)
        out[tbl] = {"columns": c, "sample": s}
    await conn.close()
    return out


async def main():
    crm_data, main_data = await asyncio.gather(explore_crm(), explore_main())

    for tbl, info in crm_data.items():
        print(f"\n=== CRM: {tbl} ===")
        print(f"  Columns: {info['columns']}")
        if info['sample']:
            print(f"  Sample[0] keys: {list(info['sample'][0].keys()) if info['sample'] else []}")
            if info['sample'] and 'error' not in info['sample'][0]:
                for k, v in list(info['sample'][0].items())[:8]:
                    print(f"    {k}: {v}")

    for tbl, info in main_data.items():
        print(f"\n=== MAIN: {tbl} ===")
        print(f"  Columns: {info['columns']}")
        if info['sample'] and 'error' not in info['sample'][0]:
            for k, v in list(info['sample'][0].items())[:10]:
                print(f"    {k}: {v}")


asyncio.run(main())
