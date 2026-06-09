import asyncio, asyncpg, json

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    rows = await conn.fetch("""
        SELECT instrument_id, name, instrument_type, currency, isin, cusip, cins,
               euroclear_isin, clearstream_isin, bloomberg_ticker, bloomberg_id,
               okx_trading_symbol, okx_trading_pair, smart_contract_address,
               is_tokenised, is_globally_searchable, sovereign_certified, face_value,
               maturity_date, status
        FROM crm_instruments ORDER BY name LIMIT 50
    """)
    print(f"Total instruments: {len(rows)}")
    for r in rows:
        print(json.dumps(dict(r), default=str))
    total = await conn.fetchval("SELECT COUNT(*) FROM crm_instruments")
    print(f"\nTotal in table: {total}")
    await conn.close()

asyncio.run(main())
