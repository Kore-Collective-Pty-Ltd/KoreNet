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


def check(conn, db, tbl):
    schema = _pg_db_schema(db)
    try:
        cnt = conn.fetchval(f"SELECT COUNT_BIG(*) FROM {_q(schema)}.{_q(tbl)}")
        print(f"{db}.{tbl} count: {cnt}")
    except Exception as e:
        print(f"{db}.{tbl} ERR: {str(e)[:100]}")


def main():
    checks = [
        ("korenet_payments", "payments"),
        ("korenet_treasury", "TreasuryTransfers"),
        ("korenet_treasury", "TreasuryRecipients"),
        ("korenet_onboarding", "applicants"),
        ("korenet_accounts", "accounts"),
        ("korenet", "customers"),
        ("korenet_ledger", "entries"),
        ("korenet_cards", "cards"),
        ("korenet_cards", "card_transactions"),
        ("korenet_crm", "crm_beneficiaries"),
    ]
    conn = connect(timeout=10)
    try:
        for db, tbl in checks:
            check(conn, db, tbl)
    finally:
        conn.close()


main()
