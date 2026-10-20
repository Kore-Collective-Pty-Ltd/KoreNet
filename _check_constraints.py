# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncpg, asyncio, os
async def f():
    fabric_dsn = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/',1)[0]+'/korenet_fabric?sslmode=require'
    crm_dsn = os.environ['KORENET_CRM_PG_CONNECTION_STRING']
    fc = await asyncpg.connect(fabric_dsn)
    cc = await asyncpg.connect(crm_dsn)

    # bond_records: check updated_at, lloyds columns
    rows = await fc.fetch("""
        SELECT column_name, data_type, column_default
        FROM information_schema.columns
        WHERE table_name='bond_records' AND table_schema='public'
        ORDER BY ordinal_position
    """)
    print("=== bond_records columns ===")
    for r in rows: print(f"  {r['column_name']:40s} {r['data_type']:25s} {r['column_default'] or ''}")

    # crm_beneficiaries: check unique constraints
    print("\n=== crm_beneficiaries unique constraints ===")
    urows = await cc.fetch("""
        SELECT tc.constraint_name, kcu.column_name
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu ON tc.constraint_name=kcu.constraint_name
        WHERE tc.table_name='crm_beneficiaries' AND tc.constraint_type IN ('UNIQUE','PRIMARY KEY')
    """)
    for r in urows: print(f"  {r['constraint_name']:40s} {r['column_name']}")

    # crm_instruments: check unique constraints
    print("\n=== crm_instruments unique constraints ===")
    irows = await cc.fetch("""
        SELECT tc.constraint_name, kcu.column_name
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu ON tc.constraint_name=kcu.constraint_name
        WHERE tc.table_name='crm_instruments' AND tc.constraint_type IN ('UNIQUE','PRIMARY KEY')
    """)
    for r in irows: print(f"  {r['constraint_name']:40s} {r['column_name']}")

    await fc.close()
    await cc.close()
asyncio.run(f())
