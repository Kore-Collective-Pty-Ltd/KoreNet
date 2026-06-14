import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    # Search NCD local registry file for the African Jewell bond - it may only exist there
    # Also check for AFRI coin which is the 2B one
    rows = await conn.fetch("""
        SELECT instrument_id, name, currency, face_value, instrument_type 
        FROM crm_instruments 
        WHERE face_value >= 1900000000 AND face_value <= 2100000000
        AND instrument_id != 'ZA-TBILL-002'
        ORDER BY name
    """)
    print(f"All 2B instruments (excluding SA Reserve Bank):")
    for r in rows:
        print(f"  {r['instrument_id'][:25]} | {r['name'][:55]} | {r['currency']} | {r['face_value']} | {r['instrument_type']}")
    
    # Update AFRI Coin to EUR 2B (the African Jewell)
    result = await conn.execute("""
        UPDATE crm_instruments 
        SET currency = 'EUR', 
            name = 'African Jewell Sovereign Bond EUR 2B',
            instrument_type = 'SOVEREIGN_SURETY',
            updated_at = NOW()
        WHERE instrument_id = '140c91dc-22a0-42'
    """)
    print(f"\nUpdated AFRI -> African Jewell EUR: {result}")
    
    # Verify
    row = await conn.fetchrow("SELECT instrument_id, name, currency, face_value, instrument_type FROM crm_instruments WHERE instrument_id = '140c91dc-22a0-42'")
    if row:
        print(f"  NOW: {row['name']} | {row['currency']} | {row['face_value']} | {row['instrument_type']}")
    await conn.close()

asyncio.run(main())
