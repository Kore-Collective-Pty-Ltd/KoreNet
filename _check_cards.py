import asyncio, asyncpg

async def main():
    crm = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    
    # Check current cards
    cards = await crm.fetch("SELECT id, card_type, network, last_four, holder_name, currency, credit_limit, available_balance, status FROM crm_cards ORDER BY holder_name")
    print(f"Current cards: {len(cards)}")
    for c in cards:
        print(f"  {c['holder_name'] or '':30s} {c['card_type']:8s} {c['network']:12s} {c['last_four'] or '':4s} {c['currency']} limit={c['credit_limit']:,.0f} avail={c['available_balance']:,.0f} {c['status']}")
    
    # Check card_loads
    loads = await crm.fetchval("SELECT COUNT(*) FROM crm_card_loads")
    print(f"\nCard loads: {loads}")
    
    # Check korenet_fabric for card data
    fab = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    card_tables = await fab.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename ILIKE '%card%' ORDER BY tablename")
    print(f"\nFabric card tables: {[t['tablename'] for t in card_tables]}")
    for t in card_tables:
        count = await fab.fetchval(f'SELECT COUNT(*) FROM "{t["tablename"]}"')
        if count > 0:
            print(f"  {t['tablename']}: {count} rows")
    
    await crm.close()
    await fab.close()

asyncio.run(main())
