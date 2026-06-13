import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    # Find card with last_four 0570
    card = await conn.fetchrow("SELECT * FROM crm_cards WHERE last_four = '0570'")
    if card:
        print(f"Card found: {dict(card)}")
    else:
        print("No card with last_four=0570")
    
    # Check fabric CardRecords for the full PAN
    fab = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    cols = await fab.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='CardRecords' ORDER BY ordinal_position")
    print(f"\nCardRecords columns: {[c['column_name'] for c in cols]}")
    records = await fab.fetch('SELECT * FROM "CardRecords"')
    print(f"CardRecords: {len(records)} rows")
    for r in records:
        print(f"  {dict(r)}")
    await conn.close()
    await fab.close()

asyncio.run(main())
