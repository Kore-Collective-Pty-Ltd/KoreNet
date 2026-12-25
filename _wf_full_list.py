import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def run():
    conn = connect()
    try:
        print("=" * 160)
        print("WELLS FARGO — ALL INSTRUMENTS (crm_instruments)")
        print("=" * 160)
        instr = conn.fetch(
            "SELECT id, instrument_id, name, instrument_type, currency, face_value, status, isin, beneficiary_id "
            "FROM [crm].[crm_instruments] "
            "WHERE LOWER(name) LIKE '%wells%' OR LOWER(instrument_id) LIKE '%wells%' "
            "   OR LOWER(name) LIKE '%wf-%' OR LOWER(instrument_id) LIKE '%wf-%' "
            "   OR LOWER(name) LIKE '%-wf-%' OR LOWER(instrument_id) LIKE '%-wf-%' "
            "   OR LOWER(name) LIKE '%wfbi%' OR LOWER(instrument_id) LIKE '%wfbi%' "
            "   OR LOWER(issuer) LIKE '%wells%' "
            "ORDER BY instrument_type, instrument_id"
        )
        print(
            f"{'UUID':<38}  {'INSTRUMENT ID':<48}  {'TYPE':<25}  CCY   {'FACE VALUE':>22}  ISIN             STATUS"
        )
        print("-" * 200)
        for r in instr:
            print(
                f"{str(r['id']):<38}  {r['instrument_id']:<48}  {r['instrument_type']:<25}  {r['currency']:<5} {str(r['face_value']):>22}  {str(r['isin'] or ''):16}  {r['status']}"
            )
        print(f"\nTotal instruments: {len(instr)}")

        print()
        print("=" * 160)
        print("WELLS FARGO — ALL BANKING ACCOUNTS (crm_banking_accounts)")
        print("=" * 160)
        accts = conn.fetch(
            "SELECT id, account_number, iban, bank_name, account_type, currency, balance, "
            "       swift_bic, beneficiary_id, purpose, status "
            "FROM [crm].[crm_banking_accounts] "
            "WHERE LOWER(bank_name) LIKE '%wells%' OR LOWER(swift_bic) LIKE '%wfbi%' "
            "ORDER BY account_type, account_number"
        )
        print(
            f"{'UUID':<38}  {'ACCOUNT NUMBER':<25}  {'BANK':<30}  {'TYPE':<20}  CCY   {'BALANCE':>22}  SWIFT      STATUS"
        )
        print("-" * 200)
        for a in accts:
            print(
                f"{str(a['id']):<38}  {str(a['account_number']):<25}  {str(a['bank_name']):<30}  {str(a['account_type']):<20}  {a['currency']:<5} {str(a['balance']):>22}  {str(a['swift_bic']):<10}  {a['status']}"
            )
            print(
                f"    Purpose: {a['purpose']}  |  BeneficiaryID: {a['beneficiary_id']}"
            )
        print(f"\nTotal accounts: {len(accts)}")
    finally:
        conn.close()


run()
