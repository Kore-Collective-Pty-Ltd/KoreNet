
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os
BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]
async def main():
    conn = await asyncpg.connect(BASE + '/korenet_fabric?sslmode=require')
    rows = await conn.fetch('SELECT bond_id, bond_type, vault_id, currency, face_value, status, isin, binance_trading_symbol, certificate_hash FROM public.bond_records ORDER BY created_at')
    for r in rows:
        print(dict(r))
    await conn.close()
asyncio.run(main())
