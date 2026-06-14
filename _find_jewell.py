import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    rows = await conn.fetch("SELECT instrument_id, name, currency, face_value FROM crm_instruments WHERE name ILIKE '%african%jewell%' OR name ILIKE '%african%jewel%' OR name ILIKE '%jewell%' ORDER BY name")
    print(f"Found {len(rows)} matching 'african jewell':")
    for r in rows:
        print(f"  {r['instrument_id'][:25]} | {r['name'][:60]} | {r['currency']} | {r['face_value']}")
    if not rows:
        # Try broader search
        rows2 = await conn.fetch("SELECT instrument_id, name, currency, face_value FROM crm_instruments WHERE name ILIKE '%african%' AND face_value >= 1000000000 ORDER BY face_value DESC LIMIT 10")
        print(f"\nBroader 'african' search ({len(rows2)}):")
        for r in rows2:
            print(f"  {r['instrument_id'][:25]} | {r['name'][:60]} | {r['currency']} | {r['face_value']}")
    await conn.close()

asyncio.run(main())
