import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "Scripts"))
from _sql_env import connect  # noqa: E402


def run():
    # Azure SQL (crm schema); KORENET_CRM_SQL_CONNECTION_STRING else KORENET_SQL_CONNECTION_STRING.
    c = connect(os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING") or None, timeout=30)
    try:
        rows = c.fetch(
            "SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA='crm' AND TABLE_NAME='crm_instruments' ORDER BY ORDINAL_POSITION"
        )
        print("=== crm_instruments columns ===")
        for r in rows:
            print(r["column_name"], "|", r["data_type"])
        rows2 = c.fetch(
            "SELECT CONSTRAINT_NAME AS constraint_name, CONSTRAINT_TYPE AS constraint_type "
            "FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS "
            "WHERE TABLE_SCHEMA='crm' AND TABLE_NAME='crm_instruments'"
        )
        for r in rows2:
            print("CONSTRAINT:", r["constraint_name"], r["constraint_type"])
    finally:
        c.close()


run()
