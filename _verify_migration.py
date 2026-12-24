"""Quick database count check after migration"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")

import asyncpg, asyncio, os

async def f():
    crm_dsn    = os.environ['KORENET_CRM_PG_CONNECTION_STRING']
    fabric_dsn = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/',1)[0]+'/korenet_fabric?sslmode=require'
    crm    = await asyncpg.connect(crm_dsn)
    fabric = await asyncpg.connect(fabric_dsn)

    n_bonds     = await fabric.fetchval("SELECT COUNT(*) FROM public.bond_records")
    n_isin      = await fabric.fetchval("SELECT COUNT(*) FROM public.bond_records WHERE isin IS NOT NULL")
    n_benf_text = await fabric.fetchval("SELECT COUNT(*) FROM public.bond_records WHERE beneficiary='Blackstone UK Investments Ltd'")

    n_inst   = await crm.fetchval("SELECT COUNT(*) FROM crm_instruments")
    n_isin_c = await crm.fetchval("SELECT COUNT(*) FROM crm_instruments WHERE isin IS NOT NULL")
    n_ben_id = await crm.fetchval("SELECT COUNT(*) FROM crm_instruments WHERE beneficiary_id IS NOT NULL")
    n_bens   = await crm.fetchval("SELECT COUNT(*) FROM crm_beneficiaries")
    n_pays   = await crm.fetchval("SELECT COUNT(*) FROM crm_payments")

    bstone = await crm.fetchrow(
        "SELECT beneficiary_id, name, registration_number, bic, country FROM crm_beneficiaries WHERE beneficiary_id='BEN-BLACKSTONE-UK-001'"
    )

    sample = await crm.fetch(
        "SELECT instrument_id, isin, cusip, cins, smart_contract_address, bloomberg_ticker FROM crm_instruments WHERE isin IS NOT NULL LIMIT 5"
    )

    print("=== MIGRATION RESULTS ===\n")
    print(f"bond_records total          : {n_bonds}")
    print(f"bond_records with ISIN      : {n_isin}")
    print(f"bond_records beneficiary OK : {n_benf_text}")
    print(f"\ncrm_instruments total       : {n_inst}")
    print(f"crm_instruments with ISIN   : {n_isin_c}")
    print(f"crm_instruments linked      : {n_ben_id}")
    print(f"crm_beneficiaries           : {n_bens}")
    print(f"crm_payments                : {n_pays}")
    print(f"\nBlackstone UK beneficiary:")
    if bstone:
        for k,v in dict(bstone).items(): print(f"  {k:30s}: {v}")
    else:
        print("  NOT FOUND")
    print(f"\nSample instruments:")
    for r in sample:
        print(f"  {r['instrument_id'][:40]:40s} ISIN={r['isin']} CUSIP={r['cusip']}")

    await crm.close()
    await fabric.close()

asyncio.run(f())
