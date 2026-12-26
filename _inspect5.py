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


def list_tables(conn, db):
    try:
        rows = conn.fetch(
            "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE' ORDER BY TABLE_NAME",
            _pg_db_schema(db),
        )
        tables = [r["table_name"] for r in rows]
        print(f"\n=== {db} ({len(tables)} tables) ===")
        for t in tables[:20]:
            print(f"  {t}")
    except Exception as e:
        print(f"{db} ERR: {str(e)[:80]}")


def main():
    dbs = [
        "korenet_payments",
        "korenet_treasury",
        "korenet_onboarding",
        "korenet_accounts",
        "korenet",
        "korenet_ledger",
        "korenet_cards",
    ]
    conn = connect(timeout=10)
    try:
        for db in dbs:
            list_tables(conn, db)
    finally:
        conn.close()


main()
