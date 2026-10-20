
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os
async def main():
    conn = await asyncpg.connect(os.environ["KORENET_CRM_PG_CONNECTION_STRING"])
    cols = await conn.fetch("""SELECT column_name FROM information_schema.columns WHERE table_name='crm_banking_accounts' ORDER BY ordinal_position""")
    print("crm_banking_accounts columns:", [r["column_name"] for r in cols])
    sample = await conn.fetch("SELECT * FROM crm_banking_accounts LIMIT 5")
    for r in sample: print(dict(r))
    by_type = await conn.fetch("SELECT account_type, COUNT(*) FROM crm_banking_accounts GROUP BY account_type ORDER BY account_type")
    print("BY TYPE:")
    for r in by_type: print(" ", r["account_type"], "->", r["count"])
    await conn.close()
asyncio.run(main())
