# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import os, asyncio
import asyncpg

async def main():
    url = os.environ.get("DATABASE_URL") or os.environ.get("CRM_DATABASE_URL")
    if not url:
        for k in sorted(os.environ):
            if any(x in k for x in ("PG", "DB", "SQL", "POST", "CRM")):
                v = os.environ[k]
                print(k, "=", (v[:30] + "...") if len(v) > 30 else v)
        return
    conn = await asyncpg.connect(url)
    n = await conn.fetchval("SELECT COUNT(*) FROM crm_payroll_employees")
    active = await conn.fetchval(
        "SELECT COUNT(*) FROM crm_payroll_employees WHERE status='ACTIVE'"
    )
    sample = await conn.fetch(
        "SELECT employee_id, full_name, status FROM crm_payroll_employees ORDER BY employee_id LIMIT 5"
    )
    print("employee_count", n)
    print("active_count", active)
    for r in sample:
        print("sample", r["employee_id"], r["full_name"], r["status"])
    await conn.close()

asyncio.run(main())
