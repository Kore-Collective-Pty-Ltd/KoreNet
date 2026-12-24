
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
"""Check schema of Vault tables and other historical instrument sources"""
import asyncio, asyncpg, os

async def main():
    base = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]
    dsn = base + '/korenet_fabric?sslmode=require'
    conn = await asyncpg.connect(dsn)

    print("=== public.\"Vaults\" COLUMNS ===")
    rows = await conn.fetch("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema='public' AND table_name='Vaults'
        ORDER BY ordinal_position
    """)
    for r in rows:
        print(f"  {r['column_name']:40s} {r['data_type']:30s} nullable={r['is_nullable']}")

    print()
    print("=== public.vaults COLUMNS ===")
    rows = await conn.fetch("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema='public' AND table_name='vaults'
        ORDER BY ordinal_position
    """)
    for r in rows:
        print(f"  {r['column_name']:40s} {r['data_type']:30s} nullable={r['is_nullable']}")

    print()
    print("=== Vaults CURRENCY BREAKDOWN ===")
    rows = await conn.fetch('SELECT "Currency", COUNT(*) FROM public."Vaults" GROUP BY "Currency" ORDER BY COUNT(*) DESC LIMIT 20')
    for r in rows:
        print(f"  {r['Currency']}: {r['count']}")

    print()
    print("=== Vaults CUSTODIAN BREAKDOWN ===")
    rows = await conn.fetch('SELECT "Custodian", COUNT(*) FROM public."Vaults" GROUP BY "Custodian" ORDER BY COUNT(*) DESC LIMIT 20')
    for r in rows:
        print(f"  {r['Custodian']}: {r['count']}")

    print()
    print("=== Vaults BALANCE TOTAL ===")
    row = await conn.fetchrow('SELECT SUM("Balance"), MIN("Balance"), MAX("Balance") FROM public."Vaults"')
    print(f"  sum={row[0]:.2f}  min={row[1]}  max={row[2]}")

    print()
    print("=== snake vaults CUSTODIAN/OWNER ===")
    rows = await conn.fetch("SELECT custodian, COUNT(*), SUM(balance) FROM public.vaults GROUP BY custodian ORDER BY COUNT(*) DESC")
    for r in rows:
        print(f"  {r['custodian']}: cnt={r['count']} sum={r[2]:.2f}")

    print()
    print("=== public.proof_of_reserves COLUMNS ===")
    rows = await conn.fetch("""
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_schema='public' AND table_name='proof_of_reserves'
        ORDER BY ordinal_position
    """)
    for r in rows: print(f"  {r['column_name']:40s} {r['data_type']}")
    n = await conn.fetchval("SELECT COUNT(*) FROM public.proof_of_reserves")
    print(f"  rows: {n}")

    print()
    print("=== public.reserve_assets COLUMNS ===")
    rows = await conn.fetch("""
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_schema='public' AND table_name='reserve_assets'
        ORDER BY ordinal_position
    """)
    for r in rows: print(f"  {r['column_name']:40s} {r['data_type']}")
    n = await conn.fetchval("SELECT COUNT(*) FROM public.reserve_assets")
    print(f"  rows: {n}")

    print()
    print("=== public.sovereign_guarantees COLUMNS + COUNT ===")
    rows = await conn.fetch("""
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_schema='public' AND table_name='sovereign_guarantees'
        ORDER BY ordinal_position
    """)
    for r in rows: print(f"  {r['column_name']:40s} {r['data_type']}")
    n = await conn.fetchval("SELECT COUNT(*) FROM public.sovereign_guarantees")
    print(f"  rows: {n}")

    print()
    print("=== public.liquidity_pools + COUNT ===")
    rows = await conn.fetch("""
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_schema='public' AND table_name='liquidity_pools'
        ORDER BY ordinal_position
    """)
    for r in rows: print(f"  {r['column_name']:40s} {r['data_type']}")
    n = await conn.fetchval("SELECT COUNT(*) FROM public.liquidity_pools")
    print(f"  rows: {n}")

    print()
    print("=== public.lolr_facilities + COUNT ===")
    rows = await conn.fetch("""
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_schema='public' AND table_name='lolr_facilities'
        ORDER BY ordinal_position
    """)
    for r in rows: print(f"  {r['column_name']:40s} {r['data_type']}")
    n = await conn.fetchval("SELECT COUNT(*) FROM public.lolr_facilities")
    print(f"  rows: {n}")

    print()
    print("=== public.FacilityDrawdowns + COUNT ===")
    n = await conn.fetchval('SELECT COUNT(*) FROM public."FacilityDrawdowns"')
    print(f"  rows: {n}")

    print()
    print("=== public.title_registrations + COUNT ===")
    rows = await conn.fetch("""
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_schema='public' AND table_name='title_registrations'
        ORDER BY ordinal_position
    """)
    for r in rows: print(f"  {r['column_name']:40s} {r['data_type']}")
    n = await conn.fetchval("SELECT COUNT(*) FROM public.title_registrations")
    print(f"  rows: {n}")

    print()
    print("=== public.asset_tokenisation_records COLUMNS + COUNT ===")
    rows = await conn.fetch("""
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_schema='public' AND table_name='asset_tokenisation_records'
        ORDER BY ordinal_position
    """)
    for r in rows: print(f"  {r['column_name']:40s} {r['data_type']}")
    n = await conn.fetchval("SELECT COUNT(*) FROM public.asset_tokenisation_records")
    print(f"  rows: {n}")

    await conn.close()

asyncio.run(main())
