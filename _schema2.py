import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def run():
    conn = connect()
    try:
        for t in ["crm_beneficiaries", "crm_banking_accounts", "crm_instruments"]:
            cols = conn.fetch(
                "SELECT COLUMN_NAME AS column_name FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = 'crm' AND TABLE_NAME = ? ORDER BY ORDINAL_POSITION",
                t,
            )
            print(t + ":", [c["column_name"] for c in cols])

        print()
        print("BRYAN MAIDEN beneficiaries:")
        rows = conn.fetch(
            "SELECT * FROM [crm].[crm_beneficiaries] WHERE LOWER(name) LIKE '%bryan%' OR LOWER(name) LIKE '%maiden%'"
        )
        for r in rows:
            print(dict(r))
    finally:
        conn.close()


run()
