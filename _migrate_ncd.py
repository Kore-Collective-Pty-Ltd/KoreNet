
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)
    # Reclassify remaining bare NCD records to CORPORATE_NCD
    result = await conn.execute(
        "UPDATE crm_instruments SET instrument_type = 'CORPORATE_NCD' "
        "WHERE instrument_type = 'NCD'"
    )
    print(f"Updated: {result}")

    # Verify
    rows = await conn.fetch(
        "SELECT instrument_type, COUNT(*) AS cnt FROM crm_instruments "
        "WHERE instrument_type IN ('NCD','CORPORATE_NCD','SOVEREIGN_NCD','ENTERPRISE_SOVEREIGN_NCD') "
        "GROUP BY instrument_type ORDER BY instrument_type"
    )
    print("\nPost-migration counts:")
    for r in rows:
        print(f"  {r['instrument_type']:<30} {r['cnt']}")
    await conn.close()

asyncio.run(run())
