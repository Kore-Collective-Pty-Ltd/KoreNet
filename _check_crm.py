import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "Scripts"))
from _sql_env import connect  # noqa: E402


def main():
    # Azure SQL (crm schema); KORENET_CRM_SQL_CONNECTION_STRING else KORENET_SQL_CONNECTION_STRING.
    c = connect(os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING") or None, timeout=30)
    try:
        # cols
        cols = c.fetch(
            "SELECT COLUMN_NAME AS column_name FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='crm' AND TABLE_NAME='crm_beneficiaries' ORDER BY ORDINAL_POSITION"
        )
        print("COLS:", [r["column_name"] for r in cols])
        # blackstone (case-insensitive match via LOWER(...) LIKE)
        rows = c.fetch(
            "SELECT TOP (5) * FROM crm.crm_beneficiaries WHERE LOWER(name) LIKE '%black%'"
        )
        print("BLACK:", [dict(r) for r in rows])
        n = c.fetchval("SELECT COUNT(*) FROM crm.crm_beneficiaries")
        ni = c.fetchval("SELECT COUNT(*) FROM crm.crm_instruments")
        print(f"Total bens={n} instruments={ni}")
    finally:
        c.close()


main()
