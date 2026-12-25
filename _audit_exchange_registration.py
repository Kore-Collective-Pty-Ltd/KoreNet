"""
Full audit: are all instruments correctly registered on the exchange
and properly flagged in crm_instruments?
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).
# PG `COUNT(*) FILTER (WHERE p)` -> `SUM(CASE WHEN p THEN 1 ELSE 0 END)`;
# booleans are BIT (= 1); array_agg -> STRING_AGG.


def main():
    conn = connect()

    print("=== INSTRUMENT REGISTRATION AUDIT ===\n")

    # 1. Overall counts by type
    rows = conn.fetch(
        """
        SELECT instrument_type, COUNT(*) AS n,
               SUM(CASE WHEN isin IS NOT NULL AND isin != '' THEN 1 ELSE 0 END) AS has_isin,
               SUM(CASE WHEN cusip IS NOT NULL AND cusip != '' THEN 1 ELSE 0 END) AS has_cusip,
               SUM(CASE WHEN cins IS NOT NULL AND cins != '' THEN 1 ELSE 0 END) AS has_cins,
               SUM(CASE WHEN okx_trading_symbol IS NOT NULL THEN 1 ELSE 0 END) AS on_okx,
               SUM(CASE WHEN euroclear_isin IS NOT NULL THEN 1 ELSE 0 END) AS on_euroclear,
               SUM(CASE WHEN clearstream_isin IS NOT NULL THEN 1 ELSE 0 END) AS on_clearstream,
               SUM(CASE WHEN bloomberg_ticker IS NOT NULL THEN 1 ELSE 0 END) AS on_bloomberg,
               SUM(CASE WHEN smart_contract_address IS NOT NULL THEN 1 ELSE 0 END) AS has_contract,
               SUM(CASE WHEN is_tokenised = 1 THEN 1 ELSE 0 END) AS is_tokenised,
               SUM(CASE WHEN beneficiary_id IS NOT NULL THEN 1 ELSE 0 END) AS linked
        FROM [crm].[crm_instruments]
        GROUP BY instrument_type
        ORDER BY n DESC
    """
    )
    print(
        f"{'TYPE':<30} {'COUNT':>6} {'ISIN':>5} {'CUSIP':>6} {'CINS':>5} {'OKX':>4} {'EUR':>4} {'CLR':>4} {'BBG':>5} {'SC':>4} {'TOK':>4} {'LNKD':>5}"
    )
    print("-" * 100)
    for r in rows:
        print(
            f"{r['instrument_type']:<30} {r['n']:>6} {r['has_isin']:>5} {r['has_cusip']:>6} {r['has_cins']:>5} {r['on_okx']:>4} {r['on_euroclear']:>4} {r['on_clearstream']:>4} {r['on_bloomberg']:>5} {r['has_contract']:>4} {r['is_tokenised']:>4} {r['linked']:>5}"
        )

    # 2. Bonds specifically — full exchange check
    print("\n\n=== BOND EXCHANGE REGISTRATIONS (35 expected) ===\n")
    bonds = conn.fetch(
        """
        SELECT instrument_id, instrument_type, isin, cusip, cins,
               okx_trading_symbol, euroclear_isin, clearstream_isin,
               bloomberg_ticker, bloomberg_id, smart_contract_address,
               is_tokenised, status
        FROM [crm].[crm_instruments]
        WHERE isin IS NOT NULL AND isin != ''
        ORDER BY instrument_type, instrument_id
    """
    )
    print(
        f"{'INSTRUMENT_ID':<45} {'TYPE':<25} {'ISIN':<15} {'CUSIP':<12} {'OKX':<10} {'EUR':<5} {'CLR':<5} {'BBG':<5} {'SC':<5} {'TOK'}"
    )
    print("-" * 140)
    for b in bonds:
        print(
            f"{b['instrument_id']:<45} {(b['instrument_type'] or ''):<25} {(b['isin'] or ''):<15} {(b['cusip'] or ''):<12} "
            f"{(b['okx_trading_symbol'] or ''):<10} "
            f"{'Y' if b['euroclear_isin'] else 'N':<5} "
            f"{'Y' if b['clearstream_isin'] else 'N':<5} "
            f"{'Y' if b['bloomberg_ticker'] else 'N':<5} "
            f"{'Y' if b['smart_contract_address'] else 'N':<5} "
            f"{'Y' if b['is_tokenised'] else 'N'}"
        )

    # 3. Vault instrument type breakdown
    print("\n\n=== VAULT INSTRUMENT BREAKDOWN ===\n")
    vrows = conn.fetch(
        """
        SELECT TOP (30) instrument_type, currency, COUNT(*) AS n,
               SUM(CASE WHEN status='ACTIVE' THEN 1 ELSE 0 END) AS active,
               SUM(CASE WHEN status='LOCKED' THEN 1 ELSE 0 END) AS locked,
               SUM(CASE WHEN beneficiary_id IS NOT NULL THEN 1 ELSE 0 END) AS linked,
               SUM(face_value) AS total_value
        FROM [crm].[crm_instruments]
        WHERE instrument_id LIKE 'VAULT-%'
        GROUP BY instrument_type, currency
        ORDER BY n DESC
    """
    )
    print(
        f"{'TYPE':<25} {'CCY':<6} {'COUNT':>6} {'ACTIVE':>7} {'LOCKED':>7} {'LINKED':>7} {'TOTAL VALUE':>20}"
    )
    print("-" * 85)
    for r in vrows:
        tv = f"{r['total_value']:,.2f}" if r["total_value"] else "0.00"
        print(
            f"{r['instrument_type']:<25} {r['currency']:<6} {r['n']:>6} {r['active']:>7} {r['locked']:>7} {r['linked']:>7} {tv:>20}"
        )

    # 4b. Status breakdown — catch any non-standard statuses
    print("\n\n=== STATUS BREAKDOWN ===\n")
    sstatus = conn.fetch(
        """
        SELECT COALESCE(i.status, 'NULL') AS status, COUNT(*) AS n,
               (SELECT STRING_AGG(CAST(x.instrument_type AS NVARCHAR(MAX)), '|')
                       WITHIN GROUP (ORDER BY x.instrument_type)
                FROM (SELECT DISTINCT i2.instrument_type FROM [crm].[crm_instruments] i2
                      WHERE (i2.status = i.status OR (i2.status IS NULL AND i.status IS NULL))
                        AND i2.instrument_type IS NOT NULL) x) AS types
        FROM [crm].[crm_instruments] i
        GROUP BY i.status
        ORDER BY n DESC
    """
    )
    print(f"{'STATUS':<20} {'COUNT':>6}  TYPES")
    print("-" * 80)
    for r in sstatus:
        types = r["types"].split("|") if r["types"] else []
        types_str = ", ".join(types[:5])
        if len(types) > 5:
            types_str += f"  +{len(types)-5} more"
        print(f"{r['status']:<20} {r['n']:>6}  {types_str}")

    # 4. Grand summary
    print("\n\n=== GRAND SUMMARY ===\n")
    s = conn.fetchrow(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN beneficiary_id IS NOT NULL THEN 1 ELSE 0 END) AS linked,
            SUM(CASE WHEN isin IS NOT NULL AND isin != '' THEN 1 ELSE 0 END) AS has_isin,
            SUM(CASE WHEN cusip IS NOT NULL AND cusip != '' THEN 1 ELSE 0 END) AS has_cusip,
            SUM(CASE WHEN cins IS NOT NULL AND cins != '' THEN 1 ELSE 0 END) AS has_cins,
            SUM(CASE WHEN okx_trading_symbol IS NOT NULL THEN 1 ELSE 0 END) AS on_okx,
            SUM(CASE WHEN euroclear_isin IS NOT NULL THEN 1 ELSE 0 END) AS on_euroclear,
            SUM(CASE WHEN clearstream_isin IS NOT NULL THEN 1 ELSE 0 END) AS on_clearstream,
            SUM(CASE WHEN bloomberg_ticker IS NOT NULL THEN 1 ELSE 0 END) AS on_bloomberg,
            SUM(CASE WHEN smart_contract_address IS NOT NULL THEN 1 ELSE 0 END) AS has_contract,
            SUM(CASE WHEN is_tokenised = 1 THEN 1 ELSE 0 END) AS is_tokenised,
            SUM(CASE WHEN is_globally_searchable = 1 THEN 1 ELSE 0 END) AS globally_searchable,
            SUM(CASE WHEN status = 'ACTIVE' THEN 1 ELSE 0 END) AS active,
            SUM(CASE WHEN status = 'LOCKED' THEN 1 ELSE 0 END) AS locked,
            SUM(CASE WHEN status = 'MATURED' THEN 1 ELSE 0 END) AS matured
        FROM [crm].[crm_instruments]
    """
    )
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

    conn.close()


main()
