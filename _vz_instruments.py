
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)

    print("=" * 130)
    print("VZ / ZULU — crm_instruments")
    print("=" * 130)
    rows = await conn.fetch(
        "SELECT instrument_id, name, instrument_type, currency, face_value, status, "
        "       issuer, beneficiary_id, notes, corporate_entity "
        "FROM crm_instruments "
        "WHERE LOWER(instrument_id) LIKE '%vz%' OR LOWER(name) LIKE '%vz%' "
        "   OR LOWER(instrument_id) LIKE '%zulu%' OR LOWER(name) LIKE '%zulu%' "
        "ORDER BY name"
    )
    for r in rows:
        print(f"ID:             {r['instrument_id']}")
        print(f"Name:           {r['name']}")
        print(f"Type:           {r['instrument_type']}")
        print(f"Currency:       {r['currency']}")
        print(f"Face Value:     {r['face_value']}")
        print(f"Status:         {r['status']}")
        print(f"Issuer:         {r['issuer']}")
        print(f"Beneficiary:    {r['beneficiary_id']}")
        print(f"Corp Entity:    {r['corporate_entity']}")
        print(f"Notes:          {r['notes']}")
        print("-" * 100)
    print(f"\nTotal: {len(rows)}")

    await conn.close()

asyncio.run(run())
