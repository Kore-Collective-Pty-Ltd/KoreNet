"""Quick database count check after migration"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public -> [fabric]; korenet_crm.public -> [crm]
# (single consolidated database, db/azure-sql/010_consolidated.sql).


def f():
    crm = connect()
    fabric = crm  # same Azure SQL database, different schemas
    try:
        n_bonds = fabric.fetchval("SELECT COUNT(*) FROM [fabric].[bond_records]")
        n_isin = fabric.fetchval(
            "SELECT COUNT(*) FROM [fabric].[bond_records] WHERE isin IS NOT NULL"
        )
        n_benf_text = fabric.fetchval(
            "SELECT COUNT(*) FROM [fabric].[bond_records] WHERE beneficiary='Blackstone UK Investments Ltd'"
        )

        n_inst = crm.fetchval("SELECT COUNT(*) FROM [crm].[crm_instruments]")
        n_isin_c = crm.fetchval(
            "SELECT COUNT(*) FROM [crm].[crm_instruments] WHERE isin IS NOT NULL"
        )
        n_ben_id = crm.fetchval(
            "SELECT COUNT(*) FROM [crm].[crm_instruments] WHERE beneficiary_id IS NOT NULL"
        )
        n_bens = crm.fetchval("SELECT COUNT(*) FROM [crm].[crm_beneficiaries]")
        n_pays = crm.fetchval("SELECT COUNT(*) FROM [crm].[crm_payments]")

        bstone = crm.fetchrow(
            "SELECT beneficiary_id, name, registration_number, bic, country FROM [crm].[crm_beneficiaries] WHERE beneficiary_id='BEN-BLACKSTONE-UK-001'"
        )

        sample = crm.fetch(
            "SELECT TOP (5) instrument_id, isin, cusip, cins, smart_contract_address, bloomberg_ticker FROM [crm].[crm_instruments] WHERE isin IS NOT NULL"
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
            for k, v in dict(bstone).items():
                print(f"  {k:30s}: {v}")
        else:
            print("  NOT FOUND")
        print(f"\nSample instruments:")
        for r in sample:
            print(
                f"  {r['instrument_id'][:40]:40s} ISIN={r['isin']} CUSIP={r['cusip']}"
            )
    finally:
        crm.close()


f()
