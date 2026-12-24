
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
"""Inspect korenet_fabric for all vault/instrument tables and their row counts"""
import asyncio, asyncpg, os

async def main():
    base = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]
    dsn = base + '/korenet_fabric?sslmode=require'

    conn = await asyncpg.connect(dsn)

    print("=== ALL TABLES IN korenet_fabric ===")
    rows = await conn.fetch("""
        SELECT schemaname, tablename,
               pg_size_pretty(pg_total_relation_size(quote_ident(schemaname)||'.'||quote_ident(tablename))) AS size
        FROM pg_tables
        WHERE schemaname NOT IN ('pg_catalog','information_schema')
        ORDER BY schemaname, tablename
    """)
    for r in rows:
        print(f"  {r['schemaname']}.{r['tablename']:50s}  {r['size']}")

    print()
    print("=== ROW COUNTS FOR VAULT/INSTRUMENT TABLES ===")
    tables_of_interest = [
        ('public', '"Vaults"'),
        ('public', 'vaults'),
        ('public', 'bond_records'),
        ('public', '"NcdRecords"'),
        ('public', 'ncd_records'),
        ('public', '"TBills"'),
        ('public', 't_bills'),
        ('public', '"InstrumentRegistry"'),
        ('public', 'instrument_registry'),
        ('public', '"VaultInstruments"'),
        ('public', 'vault_instruments'),
        ('public', '"VaultPositions"'),
        ('public', 'vault_positions'),
        ('public', '"VaultHistory"'),
        ('public', 'vault_history'),
        ('public', '"VaultSnapshots"'),
        ('public', 'vault_snapshots'),
        ('public', '"ULLSnapshots"'),
        ('public', '"VaultAudit"'),
        ('public', 'vault_audit'),
        ('public', '"InstrumentVaultBindings"'),
        ('public', '"BondPositions"'),
        ('public', 'bond_positions'),
        ('public', '"SecuritiesRegister"'),
        ('public', 'securities_register'),
        ('card_issuance', 'vault_instrument_bindings'),
    ]
    for schema, table in tables_of_interest:
        try:
            n = await conn.fetchval(f'SELECT COUNT(*) FROM {schema}.{table}')
            print(f"  {schema}.{table}: {n}")
        except Exception as e:
            pass  # table doesn't exist

    print()
    print("=== bond_records COUNTS BY STATUS/TYPE ===")
    rows = await conn.fetch("""
        SELECT bond_type, status, is_active, COUNT(*) as cnt
        FROM public.bond_records
        GROUP BY bond_type, status, is_active
        ORDER BY cnt DESC
    """)
    for r in rows:
        print(f"  type={r['bond_type']} status={r['status']} active={r['is_active']} cnt={r['cnt']}")

    print()
    print("=== bond_records DATE RANGE ===")
    row = await conn.fetchrow("SELECT MIN(issue_date), MAX(issue_date), MIN(created_at), MAX(created_at) FROM public.bond_records")
    print(f"  issue_date: {row[0]} → {row[1]}")
    print(f"  created_at: {row[2]} → {row[3]}")

    print()
    print("=== Vaults (PascalCase) SAMPLE ===")
    rows = await conn.fetch('SELECT "Id","VaultName","Balance","Currency","Custodian","CreatedAt" FROM public."Vaults" ORDER BY "CreatedAt" LIMIT 10')
    for r in rows:
        print(f"  {str(r['Id'])[:36]}  {(r['VaultName'] or '')[:40]:40s}  {r['Currency']}  {r['Balance']}  {r['CreatedAt']}")

    print()
    print(f"=== Vaults (PascalCase) TOTAL ===")
    n = await conn.fetchval('SELECT COUNT(*) FROM public."Vaults"')
    print(f"  total: {n}")

    print()
    print(f"=== vaults (snake_case) SAMPLE ===")
    rows = await conn.fetch("SELECT id, owner_id, balance, currency, custodian, created_at FROM public.vaults ORDER BY created_at LIMIT 10")
    for r in rows:
        print(f"  {str(r['id'])[:36]}  {r['currency']}  {r['balance']}  {r['custodian']}  {r['created_at']}")

    n = await conn.fetchval('SELECT COUNT(*) FROM public.vaults')
    print(f"  total snake_case vaults: {n}")

    await conn.close()

asyncio.run(main())
