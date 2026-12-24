
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)
    rows = await conn.fetch(
        "SELECT instrument_id, name, instrument_type, notes FROM crm_instruments "
        "WHERE instrument_type IN ('NCD','CORPORATE_NCD','SOVEREIGN_NCD','ENTERPRISE_SOVEREIGN_NCD','BOND') "
        "ORDER BY instrument_type, name"
    )
    print(f"{'TYPE':<28} {'ID':<36} NAME")
    print("-" * 110)
    for r in rows:
        print(f"{r['instrument_type']:<28} {str(r['instrument_id'])[:34]:<36} {r['name'][:60]}")
    print(f"\nNCD/Bond total: {len(rows)}")
    await conn.close()

asyncio.run(run())
