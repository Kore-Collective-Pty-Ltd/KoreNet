import asyncio, asyncpg
async def m():
    c = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    cols = await c.fetch("SELECT column_name, data_type FROM information_schema.columns WHERE table_name='crm_card_fund_settlements' ORDER BY ordinal_position")
    for col in cols:
        print(f"{col['column_name']}: {col['data_type']}")
    await c.close()
asyncio.run(m())
