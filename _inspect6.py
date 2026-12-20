import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Connection comes from KORENET_SQL_CONNECTION_STRING (fail-closed in
# _sql_env.connect when unset) -- no hardcoded DSN/password.


def _pg_db_schema(db):
    """Former PostgreSQL database -> Azure SQL schema holding its `public`
    tables (db/azure-sql/010-012: korenet_<x> -> <x>; korenet, postgres verbatim)."""
    return db[len("korenet_") :] if db.startswith("korenet_") else db


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def count(conn, db, tbl):
    ref = f"{_q(_pg_db_schema(db))}.{_q(tbl)}"
    try:
        cnt = conn.fetchval(f"SELECT COUNT_BIG(*) FROM {ref}")
        if cnt and cnt > 0:
            # Get first row's columns
            row = conn.fetchrow(f"SELECT TOP (1) * FROM {ref}")
            cols = list(row.keys()) if row else []
            print(f"[DATA] {db}.{tbl}: {cnt} rows. Cols: {cols[:8]}")
        else:
            print(f"[EMPTY] {db}.{tbl}: 0 rows")
    except Exception as e:
        print(f"[ERR] {db}.{tbl}: {str(e)[:80]}")


def main():
    checks = [
        ("korenet_payments", "approvals"),
        ("korenet_payments", "cases"),
        ("korenet_payments", "bankserv_items"),
        ("korenet_payments", "bankserv_batches"),
        ("korenet", "vaults"),
        ("korenet", "LinkedBankAccounts"),
        ("korenet_ledger", "LedgerEntries"),
        ("korenet_ledger", "InstitutionalIdentities"),
        ("korenet_ledger", "AuthorizedSignatories"),
        ("korenet_ledger", "RoleAssignments"),
        ("korenet_ledger", "SentinelAlerts"),
        ("postgres", "entities"),
        ("postgres", "TreasuryRecipients"),
        ("postgres", "TreasuryTransfers"),
        ("postgres", "card_transactions"),
        ("postgres", "linked_bank_accounts"),
    ]
    conn = connect(timeout=10)
    try:
        for db, tbl in checks:
            count(conn, db, tbl)
    finally:
        conn.close()


main()
