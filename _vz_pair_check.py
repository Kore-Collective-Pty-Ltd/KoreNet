import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def run():
    conn = connect()
    try:
        # Find Bryan Maiden beneficiary
        print("=" * 120)
        print("BRYAN MAIDEN — crm_beneficiaries")
        print("=" * 120)
        benes = conn.fetch(
            "SELECT id, name, entity_type, country, status, notes "
            "FROM [crm].[crm_beneficiaries] "
            "WHERE LOWER(name) LIKE '%bryan%' OR LOWER(name) LIKE '%maiden%' "
            "ORDER BY name"
        )
        for b in benes:
            print(
                f"  ID: {b['id']}  Name: {b['name']}  Type: {b['entity_type']}  Country: {b['country']}  Status: {b['status']}"
            )
        print(f"Total: {len(benes)}\n")

        # Find Bryan Maiden WF banking accounts
        print("=" * 120)
        print("BRYAN MAIDEN — Wells Fargo banking accounts")
        print("=" * 120)
        bene_ids = [str(b["id"]) for b in benes]
        if bene_ids:
            placeholders = ",".join("?" for _ in bene_ids)
            accts = conn.fetch(
                f"SELECT id, account_number, iban, bank_name, account_type, currency, balance, swift_bic, status, beneficiary_id, purpose "
                f"FROM [crm].[crm_banking_accounts] "
                f"WHERE CAST(beneficiary_id AS NVARCHAR(64)) IN ({placeholders}) "
                f"ORDER BY account_type, bank_name",
                *bene_ids,
            )
            for a in accts:
                print(f"  ID:       {a['id']}")
                print(f"  AcctNum:  {a['account_number']}")
                print(f"  Bank:     {a['bank_name']}")
                print(f"  Type:     {a['account_type']}")
                print(f"  Purpose:  {a['purpose']}")
                print(
                    f"  CCY:      {a['currency']}  Balance: {a['balance']}  SWIFT: {a['swift_bic']}  Status: {a['status']}"
                )
                print("-" * 80)
            print(f"Total accounts: {len(accts)}\n")

        # Check crm_instruments for any paired_vault_id or account linkage on VZ vaults
        print("=" * 120)
        print("VZ VAULT COLUMNS — full schema check")
        print("=" * 120)
        cols = conn.fetch(
            "SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA = 'crm' AND TABLE_NAME = 'crm_instruments' ORDER BY ORDINAL_POSITION"
        )
        print("crm_instruments columns:", [c["column_name"] for c in cols])

        print()
        acols = conn.fetch(
            "SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA = 'crm' AND TABLE_NAME = 'crm_banking_accounts' ORDER BY ORDINAL_POSITION"
        )
        print("crm_banking_accounts columns:", [c["column_name"] for c in acols])
    finally:
        conn.close()


run()
