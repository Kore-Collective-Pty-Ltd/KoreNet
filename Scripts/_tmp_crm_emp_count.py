import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _sql_env import connect, try_sql_connection_string  # noqa: E402


def main():
    # Azure SQL (crm schema). Connection string from KORENET_CRM_SQL_CONNECTION_STRING,
    # else the shared _sql_env resolution (KORENET_SQL_CONNECTION_STRING ...).
    url = (
        os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING", "").strip()
        or try_sql_connection_string()
    )
    if not url:
        # List candidate variable NAMES only - never values (they may hold credentials).
        for k in sorted(os.environ):
            if any(x in k for x in ("DB", "SQL", "CRM")):
                print(k)
        return
    conn = connect(url, timeout=30)
    try:
        n = conn.fetchval("SELECT COUNT(*) FROM crm.crm_payroll_employees")
        active = conn.fetchval(
            "SELECT COUNT(*) FROM crm.crm_payroll_employees WHERE status='ACTIVE'"
        )
        sample = conn.fetch(
            "SELECT TOP (5) employee_id, full_name, status FROM crm.crm_payroll_employees ORDER BY employee_id"
        )
        print("employee_count", n)
        print("active_count", active)
        for r in sample:
            print("sample", r["employee_id"], r["full_name"], r["status"])
    finally:
        conn.close()


main()
