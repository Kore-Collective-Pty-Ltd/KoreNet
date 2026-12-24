
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)

    rows = await conn.fetch(
        "SELECT id, instrument_id, name, instrument_type, currency, face_value, status, beneficiary_id "
        "FROM crm_instruments "
        "WHERE LOWER(name) LIKE '%wells%' OR LOWER(instrument_id) LIKE '%wells%' "
        "   OR LOWER(name) LIKE '%wf-%' OR LOWER(instrument_id) LIKE '%wf-%' "
        "   OR LOWER(name) LIKE '%-wf-%' OR LOWER(instrument_id) LIKE '%-wf-%' "
        "   OR LOWER(name) LIKE '%wfbi%' "
        "ORDER BY instrument_type, instrument_id"
    )
    print(f"{'UUID':<40}  {'INSTRUMENT ID':<35}  {'TYPE':<20}  CCY      FACE VALUE           BENEF")
    print("-" * 180)
    for r in rows:
        print(f"{str(r['id']):<40}  {r['instrument_id']:<35}  {r['instrument_type']:<20}  {r['currency']:<8} {str(r['face_value']):<20} {r['beneficiary_id']}")
    print(f"\nTotal: {len(rows)}")

    await conn.close()

asyncio.run(run())
