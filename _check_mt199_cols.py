import asyncio, asyncpg
async def m():
    c = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    for tbl in ['crm_payroll_mt199_log', 'crm_emergency_payroll_cases']:
        cols = await c.fetch(f"SELECT column_name, data_type FROM information_schema.columns WHERE table_name='{tbl}' ORDER BY ordinal_position")
        print(f"\n=== {tbl} ===")
        for col in cols:
            print(f"  {col['column_name']}: {col['data_type']}")
    await c.close()
asyncio.run(m())
