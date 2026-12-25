import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def main():
    conn = connect()
    try:
        cols = conn.fetch(
            """SELECT COLUMN_NAME AS column_name FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='crm' AND TABLE_NAME='crm_banking_accounts' ORDER BY ORDINAL_POSITION"""
        )
        print("crm_banking_accounts columns:", [r["column_name"] for r in cols])
        sample = conn.fetch("SELECT TOP (5) * FROM [crm].[crm_banking_accounts]")
        for r in sample:
            print(dict(r))
        by_type = conn.fetch(
            "SELECT account_type, COUNT(*) AS count FROM [crm].[crm_banking_accounts] GROUP BY account_type ORDER BY account_type"
        )
        print("BY TYPE:")
        for r in by_type:
            print(" ", r["account_type"], "->", r["count"])
    finally:
        conn.close()


main()
