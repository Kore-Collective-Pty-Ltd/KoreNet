import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    # Also search for any 2B bond that might be the one the user edited on the NCD portal
    rows = await conn.fetch("""
        SELECT instrument_id, name, instrument_type, currency, face_value 
        FROM crm_instruments 
        WHERE face_value >= 1900000000 AND face_value <= 2100000000
        ORDER BY name
    """)
    print(f"All 2B instruments:")
    for r in rows:
        print(f"  {r['instrument_id'][:25]:25s} | {r['name'][:55]:55s} | {r['currency']} | {r['face_value']}")
    # Also check the NCD local registry for the sovereign bond
    print("\n--- Also checking for 'sovereign' in name ---")
    sov = await conn.fetch("SELECT instrument_id, name, currency, face_value FROM crm_instruments WHERE name ILIKE '%sovereign%' AND face_value > 1000000000 ORDER BY face_value DESC LIMIT 10")
    for r in sov:
        print(f"  {r['instrument_id'][:25]:25s} | {r['name'][:55]:55s} | {r['currency']} | {r['face_value']}")
    await conn.close()

asyncio.run(main())
