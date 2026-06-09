import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    emps = await conn.fetch("SELECT employee_id, full_name, position, department, salary_usd, currency, email, status FROM crm_payroll_employees ORDER BY full_name")
    print(f"Current employees in payroll: {len(emps)}")
    for e in emps:
        dept = e['department'] or ''
        print(f"  {e['employee_id']:12s} | {e['full_name']:30s} | {e['position']:25s} | {dept:15s} | ${float(e['salary_usd']):>12,.2f} {e['currency']} | {e['email'] or ''} | {e['status']}")
    # Also check M365 users
    m365 = await conn.fetch("SELECT display_name, email FROM crm_m365_users ORDER BY display_name")
    print(f"\nM365 synced users: {len(m365)}")
    for u in m365:
        print(f"  {u['display_name']:30s} {u['email'] or ''}")
    await conn.close()

asyncio.run(main())
