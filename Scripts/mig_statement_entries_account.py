"""One-off migration: denormalise `account` onto settlement.inward_statement_entries.

Statement entries inherit their account from the parent statement row; the
nostro matcher needs account-keyed lookups without a join. Adds the column,
indexes it, backfills from the parent, reports row counts.

Runs inside the executor pod (has KORENET_PG_CONNECTION_STRING + psycopg2):

  kubectl --context akskoreneet -n korenet-copilot exec -i \
      deploy/mcp-runbook-executor -- python3 - < Scripts/mig_statement_entries_account.py

Idempotent (IF NOT EXISTS / account IS NULL). Exit 0 = applied/verified.
"""

import os
import sys

import psycopg2

DDL = [
    "ALTER TABLE settlement.inward_statement_entries "
    "ADD COLUMN IF NOT EXISTS account text",
    "CREATE INDEX IF NOT EXISTS inward_statement_entries_account_idx "
    "ON settlement.inward_statement_entries (account)",
]

BACKFILL = (
    "UPDATE settlement.inward_statement_entries e "
    "SET account = s.account "
    "FROM settlement.inward_statements s "
    "WHERE e.statement_id = s.id AND e.account IS NULL"
)

VERIFY = (
    "SELECT count(*) AS total, count(account) AS with_account "
    "FROM settlement.inward_statement_entries"
)


def main():
    conn = psycopg2.connect(os.environ["KORENET_PG_CONNECTION_STRING"])
    conn.autocommit = True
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
