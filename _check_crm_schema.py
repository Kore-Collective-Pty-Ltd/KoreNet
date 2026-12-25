import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "Scripts"))
from _sql_env import connect  # noqa: E402


def f():
    # Azure SQL (crm schema); KORENET_CRM_SQL_CONNECTION_STRING else KORENET_SQL_CONNECTION_STRING.
    cc = connect(
        os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING") or None, timeout=30
    )
    try:
        for tbl in ("crm_beneficiaries", "crm_instruments", "crm_payments"):
            rows = cc.fetch(
                """
                SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type,
                       COLUMN_DEFAULT AS column_default, IS_NULLABLE AS is_nullable
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_NAME=$1 AND TABLE_SCHEMA='crm'
                ORDER BY ORDINAL_POSITION
            """,
                tbl,
            )
            print(f"\n=== {tbl} ===")
            for r in rows:
                print(
                    f"  {r['column_name']:35s} {r['data_type']:25s} nullable={r['is_nullable']} default={r['column_default'] or '(none)'}"
                )
    finally:
        cc.close()


f()
