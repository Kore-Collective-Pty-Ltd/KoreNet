import asyncio, asyncpg

async def cols():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    for tbl in ['crm_beneficiaries', 'crm_accounts', 'crm_payments', 'crm_bank_entities']:
        r = await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name=$1 ORDER BY ordinal_position", tbl)
        print(f"{tbl}: {', '.join([x['column_name'] for x in r])}")
    # Sample beneficiary
    b = await conn.fetchrow("SELECT * FROM crm_beneficiaries LIMIT 1")
    if b:
        print(f"\nSample beneficiary keys: {list(dict(b).keys())}")
    await conn.close()

asyncio.run(cols())
