import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def run():
    conn = connect()
    try:
        print("=" * 120)
        print("WELLS FARGO BANKING ACCOUNTS — crm_banking_accounts")
        print("=" * 120)
        accts = conn.fetch(
            "SELECT id, account_number, iban, bank_name, account_type, currency, balance, "
            "       swift_bic, beneficiary_id, purpose, status "
            "FROM [crm].[crm_banking_accounts] "
            "WHERE LOWER(bank_name) LIKE '%wells%' OR LOWER(swift_bic) LIKE '%wfbi%' "
            "ORDER BY account_type, account_number"
        )
        for a in accts:
            print(f"  ID:           {a['id']}")
            print(f"  AcctNum:      {a['account_number']}")
            print(f"  Bank:         {a['bank_name']}  SWIFT: {a['swift_bic']}")
            print(f"  Type:         {a['account_type']}  Purpose: {a['purpose']}")
            print(f"  CCY/Balance:  {a['currency']} {a['balance']}")
            print(f"  BeneficiaryID:{a['beneficiary_id']}")
            print(f"  Status:       {a['status']}")
            print("-" * 80)
        print(f"Total: {len(accts)}\n")

        # Also show current VZ vault beneficiaries
        print("=" * 120)
        print("VZ VAULT CURRENT BENEFICIARIES (crm_instruments)")
        print("=" * 120)
        vaults = conn.fetch(
            "SELECT instrument_id, name, currency, beneficiary_id "
            "FROM [crm].[crm_instruments] "
            "WHERE instrument_id LIKE 'VAULT-%VZ%' OR instrument_id LIKE 'VAULT-VZ%' "
            "ORDER BY instrument_id"
        )
        for v in vaults:
            print(
                f"  {v['instrument_id']}  CCY:{v['currency']}  BeneficiaryID:{v['beneficiary_id']}"
            )
    finally:
        conn.close()


run()
