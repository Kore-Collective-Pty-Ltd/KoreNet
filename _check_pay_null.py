import asyncio, asyncpg
async def m():
    c = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    cols = await c.fetch("SELECT column_name, is_nullable FROM information_schema.columns WHERE table_name='crm_payments' AND column_name='beneficiary_id'")
    for col in cols:
        print(f"beneficiary_id nullable={col['is_nullable']}")
    await c.close()
asyncio.run(m())
