import asyncio, asyncpg
url = open('crm_conn.tmp').read().strip().replace('?sslmode=require','')
async def go():
    conn = await asyncpg.connect(url, ssl='require')
    rows = await conn.fetch("""SELECT employee_id, full_name, email, kyc_status, sanctions_status, pep_status
        FROM crm_payroll_employees
        WHERE full_name ILIKE '%zaheer%' OR full_name ILIKE '%buddy%' OR full_name ILIKE '%guy%'
           OR first_names ILIKE '%buddy%' OR surname ILIKE '%buddy%'
        ORDER BY full_name""")
    for r in rows: print(dict(r))
asyncio.run(go())
