import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    # Count $1 instruments
    count = await conn.fetchval("SELECT COUNT(*) FROM crm_instruments WHERE face_value <= 1 AND face_value > 0")
    print(f"Instruments with face_value <= $1: {count}")
    # Hide them by setting status to HIDDEN
    result = await conn.execute("UPDATE crm_instruments SET status = 'HIDDEN', updated_at = NOW() WHERE face_value <= 1 AND face_value > 0 AND status != 'HIDDEN'")
    print(f"Updated: {result}")
    # Also hide any with face_value = 0 that aren't card/token type
    count0 = await conn.fetchval("SELECT COUNT(*) FROM crm_instruments WHERE face_value = 0 AND instrument_type NOT IN ('THREE_D_SECURE','CRYPTO_TOKEN_ERC-20','DIGITAL_ASSET','BRIDGE_TOKEN')")
    print(f"Zero-value non-token instruments: {count0}")
    result2 = await conn.execute("UPDATE crm_instruments SET status = 'HIDDEN', updated_at = NOW() WHERE face_value = 0 AND instrument_type NOT IN ('THREE_D_SECURE','CRYPTO_TOKEN_ERC-20','DIGITAL_ASSET','BRIDGE_TOKEN') AND status != 'HIDDEN'")
    print(f"Updated zero-value: {result2}")
    # Summary
    active = await conn.fetchval("SELECT COUNT(*) FROM crm_instruments WHERE status = 'ACTIVE'")
    hidden = await conn.fetchval("SELECT COUNT(*) FROM crm_instruments WHERE status = 'HIDDEN'")
    total = await conn.fetchval("SELECT COUNT(*) FROM crm_instruments")
    print(f"\nFinal: {active} ACTIVE, {hidden} HIDDEN, {total} total")
    await conn.close()

asyncio.run(main())
