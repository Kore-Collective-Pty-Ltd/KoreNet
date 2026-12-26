import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL; connection string from KORENET_SQL_CONNECTION_STRING (via _sql_env). Read-only.
conn = connect(timeout=30)
conn.set_session(readonly=True, autocommit=True)
cur = conn.cursor()


def run(title, sql):
    print("=== " + title + " ===")
    try:
        cur.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        if not rows:
            print("  (no rows)")
        for r in rows:
            print("  " + " | ".join(f"{c}={v}" for c, v in zip(cols, r)))
    except Exception as e:
        print("  ERROR: " + str(e).splitlines()[0])
    print()


run(
    "payroll-related tables",
    """
SELECT TABLE_SCHEMA AS table_schema, TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES
WHERE LOWER(TABLE_NAME) LIKE '%payroll%' OR LOWER(TABLE_NAME) LIKE '%salar%' OR LOWER(TABLE_NAME) LIKE '%employee%'
ORDER BY 1,2
""",
)

# Balances are rendered as exact text: fabric.linked_bank_accounts.available_balance is
# DECIMAL(38,18) but fabric.nostro_accounts.current_balance is FLOAT on Azure SQL, and a
# UNION ALL would otherwise coerce both to FLOAT (style 3 = round-trip float text).
run(
    "any account flagged as a payroll / disbursement funding account",
    """
SELECT 'linked' AS src, id, account_name, bank_name, account_number, currency,
       role, CAST(available_balance AS NVARCHAR(64)) AS available_balance,
       CASE is_reconciled WHEN 1 THEN 'true' WHEN 0 THEN 'false' END AS is_reconciled
FROM fabric.linked_bank_accounts
WHERE LOWER(role) LIKE '%payroll%' OR LOWER(account_name) LIKE '%payroll%'
UNION ALL
SELECT 'nostro', nostro_account_id, bank_name, bank_name, account_number, currency,
       account_role, CONVERT(NVARCHAR(64), current_balance, 3),
       CASE is_reconciled WHEN 1 THEN 'true' WHEN 0 THEN 'false' END
FROM fabric.nostro_accounts
WHERE LOWER(account_role) LIKE '%payroll%' OR LOWER(account_number) LIKE '%payroll%'
""",
)

cur.close()
conn.close()
