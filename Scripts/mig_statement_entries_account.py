"""One-off migration: denormalise `account` onto settlement.inward_statement_entries.

Statement entries inherit their account from the parent statement row; the
nostro matcher needs account-keyed lookups without a join. Adds the column,
indexes it, backfills from the parent, reports row counts.

Runs inside the executor pod (has KORENET_SQL_CONNECTION_STRING + pyodbc):

  kubectl --context akskoreneet -n korenet-copilot exec -i \
      deploy/mcp-runbook-executor -- python3 - < Scripts/mig_statement_entries_account.py

Idempotent (OBJECT_ID guards / account IS NULL). Exit 0 = applied/verified.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
from _sql_env import connect

DDL = [
    "IF COL_LENGTH(N'settlement.inward_statement_entries', N'account') IS NULL "
    "ALTER TABLE settlement.inward_statement_entries ADD account nvarchar(140) NULL",
    "IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'inward_statement_entries_account_idx' "
    "AND object_id = OBJECT_ID(N'settlement.inward_statement_entries')) "
    "CREATE INDEX inward_statement_entries_account_idx "
    "ON settlement.inward_statement_entries (account)",
]

BACKFILL = (
    "UPDATE e SET account = s.account "
    "FROM settlement.inward_statement_entries e "
    "JOIN settlement.inward_statements s ON e.statement_id = s.id "
    "WHERE e.account IS NULL"
)

VERIFY = (
    "SELECT count(*) AS total, count(account) AS with_account "
    "FROM settlement.inward_statement_entries"
)


def main():
    conn = connect(autocommit=True, timeout=15)
    cur = conn.cursor()
    for sql in DDL:
        cur.execute(sql)
        print("ddl ok:", sql.split("\n")[0][:80])
    cur.execute(BACKFILL)
    print("backfilled rows:", cur.rowcount)
    cur.execute(VERIFY)
    total, with_acct = cur.fetchone()
    print(f"entries total={total} with_account={with_acct}")
    cur.close()
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
