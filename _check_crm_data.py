import asyncio, asyncpg

async def check():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    
    # Check crm_accounts columns
    cols = await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='crm_accounts' ORDER BY ordinal_position")
    print(f"crm_accounts columns ({len(cols)}): {[c['column_name'] for c in cols[:8]]}")
    
    # Check recent timestamps
    for tbl in ['crm_contacts', 'crm_bank_entities', 'crm_payroll_employees']:
        try:
            last = await conn.fetchval(f"SELECT MAX(created_at) FROM {tbl}")
            cnt = await conn.fetchval(f"SELECT COUNT(*) FROM {tbl}")
            print(f"  {tbl}: {cnt} rows, last={last}")
        except Exception as e:
            print(f"  {tbl}: {e}")
    
    # Check schema_migrations
    try:
        migs = await conn.fetch("SELECT * FROM crm_schema_migrations ORDER BY applied_at DESC LIMIT 5")
        for m in migs:
            print(f"  migration: {dict(m)}")
    except Exception as e:
        print(f"  migrations: {e}")
    
    # The accounts were populated by the CRM app at startup - check if there's a genesis/seed mechanism
    print("\n--- Checking if accounts can be regenerated ---")
    print(f"crm_accounts: {await conn.fetchval('SELECT COUNT(*) FROM crm_accounts')}")
    print(f"crm_payments: {await conn.fetchval('SELECT COUNT(*) FROM crm_payments')}")
    
    await conn.close()

asyncio.run(check())
