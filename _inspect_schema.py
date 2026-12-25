import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).
_COLS_SQL = (
    "SELECT COLUMN_NAME AS column_name FROM INFORMATION_SCHEMA.COLUMNS "
    "WHERE TABLE_SCHEMA = 'crm' AND TABLE_NAME = ? ORDER BY ORDINAL_POSITION"
)


def run():
    conn = connect()
    try:
        # Check available columns on instruments and vaults tables
        cols_i = conn.fetch(_COLS_SQL, "crm_instruments")
        cols_v = conn.fetch(_COLS_SQL, "crm_vaults")
        print("crm_instruments cols:", [r["column_name"] for r in cols_i])
        print("crm_vaults cols:", [r["column_name"] for r in cols_v])

        # Also check banking accounts/treasuries tables
        for tbl in [
            "crm_banking_accounts",
            "crm_treasury_accounts",
            "banking_accounts",
        ]:
            try:
                cols = conn.fetch(_COLS_SQL, tbl)
                if cols:
                    print(f"\n{tbl} cols:", [r["column_name"] for r in cols])
            except Exception as e:
                print(f"{tbl}: {e}")
    finally:
        conn.close()


run()
