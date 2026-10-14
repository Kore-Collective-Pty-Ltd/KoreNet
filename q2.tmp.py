import asyncio, asyncpg
url = open('crm_conn.tmp').read().strip().replace('?sslmode=require','')
async def go():
    conn = await asyncpg.connect(url, ssl='require')
    for pat in ['%bud%','%bozeman%']:
        rows = await conn.fetch("""SELECT employee_id, full_name, first_names, other_names, surname, email
            FROM crm_payroll_employees WHERE full_name ILIKE $1 OR email ILIKE $1
            OR surname ILIKE $1 OR other_names ILIKE $1 ORDER BY full_name""", pat)
        for r in rows: print(dict(r))
        print('---')
asyncio.run(go())
