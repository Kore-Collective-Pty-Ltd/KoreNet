"""
Full audit: are all instruments correctly registered on the exchange
and properly flagged in crm_instruments?
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")

import asyncio, os
import asyncpg

async def main():
    dsn = os.environ["KORENET_CRM_PG_CONNECTION_STRING"]
    conn = await asyncpg.connect(dsn)

    print("=== INSTRUMENT REGISTRATION AUDIT ===\n")

    # 1. Overall counts by type
    rows = await conn.fetch("""
        SELECT instrument_type, COUNT(*) AS n,
               COUNT(*) FILTER (WHERE isin IS NOT NULL AND isin != '') AS has_isin,
               COUNT(*) FILTER (WHERE cusip IS NOT NULL AND cusip != '') AS has_cusip,
               COUNT(*) FILTER (WHERE cins IS NOT NULL AND cins != '') AS has_cins,
               COUNT(*) FILTER (WHERE okx_trading_symbol IS NOT NULL) AS on_okx,
               COUNT(*) FILTER (WHERE euroclear_isin IS NOT NULL) AS on_euroclear,
               COUNT(*) FILTER (WHERE clearstream_isin IS NOT NULL) AS on_clearstream,
               COUNT(*) FILTER (WHERE bloomberg_ticker IS NOT NULL) AS on_bloomberg,
               COUNT(*) FILTER (WHERE smart_contract_address IS NOT NULL) AS has_contract,
               COUNT(*) FILTER (WHERE is_tokenised = TRUE) AS is_tokenised,
               COUNT(*) FILTER (WHERE beneficiary_id IS NOT NULL) AS linked
        FROM crm_instruments
        GROUP BY instrument_type
        ORDER BY n DESC
    """)
    print(f"{'TYPE':<30} {'COUNT':>6} {'ISIN':>5} {'CUSIP':>6} {'CINS':>5} {'OKX':>4} {'EUR':>4} {'CLR':>4} {'BBG':>5} {'SC':>4} {'TOK':>4} {'LNKD':>5}")
    print("-" * 100)
    for r in rows:
        print(f"{r['instrument_type']:<30} {r['n']:>6} {r['has_isin']:>5} {r['has_cusip']:>6} {r['has_cins']:>5} {r['on_okx']:>4} {r['on_euroclear']:>4} {r['on_clearstream']:>4} {r['on_bloomberg']:>5} {r['has_contract']:>4} {r['is_tokenised']:>4} {r['linked']:>5}")

    # 2. Bonds specifically — full exchange check
    print("\n\n=== BOND EXCHANGE REGISTRATIONS (35 expected) ===\n")
    bonds = await conn.fetch("""
        SELECT instrument_id, instrument_type, isin, cusip, cins,
               okx_trading_symbol, euroclear_isin, clearstream_isin,
               bloomberg_ticker, bloomberg_id, smart_contract_address,
               is_tokenised, status
        FROM crm_instruments
        WHERE isin IS NOT NULL AND isin != ''
        ORDER BY instrument_type, instrument_id
    """)
    print(f"{'INSTRUMENT_ID':<45} {'TYPE':<25} {'ISIN':<15} {'CUSIP':<12} {'OKX':<10} {'EUR':<5} {'CLR':<5} {'BBG':<5} {'SC':<5} {'TOK'}")
    print("-" * 140)
    for b in bonds:
        print(f"{b['instrument_id']:<45} {(b['instrument_type'] or ''):<25} {(b['isin'] or ''):<15} {(b['cusip'] or ''):<12} "
              f"{(b['okx_trading_symbol'] or ''):<10} "
              f"{'Y' if b['euroclear_isin'] else 'N':<5} "
              f"{'Y' if b['clearstream_isin'] else 'N':<5} "
              f"{'Y' if b['bloomberg_ticker'] else 'N':<5} "
              f"{'Y' if b['smart_contract_address'] else 'N':<5} "
              f"{'Y' if b['is_tokenised'] else 'N'}")

    # 3. Vault instrument type breakdown
    print("\n\n=== VAULT INSTRUMENT BREAKDOWN ===\n")
    vrows = await conn.fetch("""
        SELECT instrument_type, currency, COUNT(*) AS n,
               COUNT(*) FILTER (WHERE status='ACTIVE') AS active,
               COUNT(*) FILTER (WHERE status='LOCKED') AS locked,
               COUNT(*) FILTER (WHERE beneficiary_id IS NOT NULL) AS linked,
               ROUND(SUM(face_value)::NUMERIC, 2) AS total_value
        FROM crm_instruments
        WHERE instrument_id LIKE 'VAULT-%'
        GROUP BY instrument_type, currency
        ORDER BY n DESC
        LIMIT 30
    """)
    print(f"{'TYPE':<25} {'CCY':<6} {'COUNT':>6} {'ACTIVE':>7} {'LOCKED':>7} {'LINKED':>7} {'TOTAL VALUE':>20}")
    print("-" * 85)
    for r in vrows:
        tv = f"{r['total_value']:,.2f}" if r['total_value'] else "0.00"
        print(f"{r['instrument_type']:<25} {r['currency']:<6} {r['n']:>6} {r['active']:>7} {r['locked']:>7} {r['linked']:>7} {tv:>20}")

    # 4b. Status breakdown — catch any non-standard statuses
    print("\n\n=== STATUS BREAKDOWN ===\n")
    sstatus = await conn.fetch("""
        SELECT COALESCE(status, 'NULL') AS status, COUNT(*) AS n,
               array_agg(DISTINCT instrument_type ORDER BY instrument_type) AS types
        FROM crm_instruments
        GROUP BY status
        ORDER BY n DESC
    """)
    print(f"{'STATUS':<20} {'COUNT':>6}  TYPES")
    print("-" * 80)
    for r in sstatus:
        types_str = ", ".join(r['types'][:5])
        if len(r['types']) > 5:
            types_str += f"  +{len(r['types'])-5} more"
        print(f"{r['status']:<20} {r['n']:>6}  {types_str}")

    # 4. Grand summary
    print("\n\n=== GRAND SUMMARY ===\n")
    s = await conn.fetchrow("""
        SELECT
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE beneficiary_id IS NOT NULL) AS linked,
            COUNT(*) FILTER (WHERE isin IS NOT NULL AND isin != '') AS has_isin,
            COUNT(*) FILTER (WHERE cusip IS NOT NULL AND cusip != '') AS has_cusip,
            COUNT(*) FILTER (WHERE cins IS NOT NULL AND cins != '') AS has_cins,
            COUNT(*) FILTER (WHERE okx_trading_symbol IS NOT NULL) AS on_okx,
            COUNT(*) FILTER (WHERE euroclear_isin IS NOT NULL) AS on_euroclear,
            COUNT(*) FILTER (WHERE clearstream_isin IS NOT NULL) AS on_clearstream,
            COUNT(*) FILTER (WHERE bloomberg_ticker IS NOT NULL) AS on_bloomberg,
            COUNT(*) FILTER (WHERE smart_contract_address IS NOT NULL) AS has_contract,
            COUNT(*) FILTER (WHERE is_tokenised = TRUE) AS is_tokenised,
            COUNT(*) FILTER (WHERE is_globally_searchable = TRUE) AS globally_searchable,
            COUNT(*) FILTER (WHERE status = 'ACTIVE') AS active,
            COUNT(*) FILTER (WHERE status = 'LOCKED') AS locked,
            COUNT(*) FILTER (WHERE status = 'MATURED') AS matured
        FROM crm_instruments
    """)
    print(f"Total instruments         : {s['total']}")
    print(f"Linked to beneficiary     : {s['linked']}")
    print(f"With ISIN                 : {s['has_isin']}")
    print(f"With CUSIP                : {s['has_cusip']}")
    print(f"With CINS                 : {s['has_cins']}")
    print(f"Listed on OKX             : {s['on_okx']}")
    print(f"Registered on Euroclear   : {s['on_euroclear']}")
    print(f"Registered on Clearstream : {s['on_clearstream']}")
    print(f"On Bloomberg              : {s['on_bloomberg']}")
    print(f"Has smart contract        : {s['has_contract']}")
    print(f"Tokenised                 : {s['is_tokenised']}")
    print(f"Globally searchable       : {s['globally_searchable']}")
    print(f"Status ACTIVE             : {s['active']}")
    print(f"Status LOCKED             : {s['locked']}")
    print(f"Status MATURED            : {s['matured']}")

    await conn.close()

asyncio.run(main())
