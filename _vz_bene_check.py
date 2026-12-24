
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

db = os.environ.get('KORENET_CRM_PG_CONNECTION_STRING', '')

async def run():
    conn = await asyncpg.connect(db)

    # Who are the VZ vault beneficiaries?
    for bid in ['26d758f5-7990-4006-8cbb-419460e400d7',
                'd266a974-be18-4778-828d-a21820b79dc2',
                '23e6541d-079a-42db-8d05-0183c75f2676']:
        rows = await conn.fetch(
            "SELECT id, beneficiary_id, name, bank_name, bic, account_number, beneficiary_type, currency, country "
            "FROM crm_beneficiaries WHERE id = $1",
            bid
        )
        for r in rows:
            print(f"UUID:{r['id']}  BID:{r['beneficiary_id']}  Name:{r['name']}  Bank:{r['bank_name']}  BIC:{r['bic']}  AcctNum:{r['account_number']}  Type:{r['beneficiary_type']}  CCY:{r['currency']}  Country:{r['country']}")

    await conn.close()

asyncio.run(run())
