import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).
# Balances are rendered from Decimal (exact) -- never via float.


def run():
    conn = connect()
    try:
        print("=" * 110)
        print("WELLS FARGO VAULTS (crm_vaults)")
        print("=" * 110)
        vaults = conn.fetch(
            "SELECT vault_id, name, vault_type, currency, balance, status, beneficiary_id "
            "FROM [crm].[crm_vaults] "
            "WHERE LOWER(name) LIKE '%wells fargo%' "
            "ORDER BY name"
        )
        print(f"{'VAULT_ID':<40} {'NAME':<55} {'CCY':<6} {'BALANCE':>18} STATUS")
        print("-" * 130)
        for r in vaults:
            print(
                f"{r['vault_id']:<40} {r['name']:<55} {r['currency']:<6} {Decimal(r['balance'] or 0):>18,.2f} {r['status']}"
            )
        print(f"\nTotal vaults: {len(vaults)}")

        print()
        print("=" * 110)
        print("WELLS FARGO BANKING ACCOUNTS (crm_banking_accounts)")
        print("=" * 110)
        accounts = conn.fetch(
            "SELECT id, account_number, iban, bank_name, account_type, currency, balance, swift_bic, status, beneficiary_id "
            "FROM [crm].[crm_banking_accounts] "
            "WHERE LOWER(bank_name) LIKE '%wells fargo%' "
            "ORDER BY account_type, account_number"
        )
        print(
            f"{'ACCOUNT_ID (id)':<38} {'ACCOUNT_NUMBER':<28} {'BANK_NAME':<35} {'TYPE':<18} {'CCY':<6} {'BALANCE':>18} SWIFT/BIC"
        )
        print("-" * 165)
        for r in accounts:
            print(
                f"{str(r['id']):<38} {(r['account_number'] or ''):<28} {r['bank_name']:<35} {r['account_type']:<18} {r['currency']:<6} {Decimal(r['balance'] or 0):>18,.2f} {r['swift_bic'] or ''}"
            )
        print(f"\nTotal accounts: {len(accounts)}")
    finally:
        conn.close()


run()
