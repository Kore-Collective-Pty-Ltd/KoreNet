import asyncio, asyncpg
async def m():
    c = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    cols = await c.fetch("SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns WHERE table_name='crm_beneficiaries' ORDER BY ordinal_position")
    for col in cols:
        print(f"  {col['column_name']}: {col['data_type']} nullable={col['is_nullable']} default={col['column_default']}")
    # Show a sample row
    row = await c.fetchrow("SELECT * FROM crm_beneficiaries LIMIT 1")
    print(f"\nSample row keys: {list(row.keys())}")
    print(f"Sample beneficiary_id: {row['beneficiary_id']}")
    print(f"Sample name: {row['name']}")
    await c.close()
asyncio.run(m())
