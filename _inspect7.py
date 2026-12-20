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


def list_and_count(conn, db):
    schema = _pg_db_schema(db)
    try:
        rows = conn.fetch(
            "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE' ORDER BY TABLE_NAME",
            schema,
        )
        tables = [r["table_name"] for r in rows]
        print(f"\n=== {db} ({len(tables)} tables) ===")
        for t in tables:
            try:
                cnt = conn.fetchval(f"SELECT COUNT_BIG(*) FROM {_q(schema)}.{_q(t)}")
                if cnt and cnt > 0:
                    row = conn.fetchrow(f"SELECT TOP (1) * FROM {_q(schema)}.{_q(t)}")
                    print(f"  [DATA] {t}: {cnt} rows. Cols: {list(row.keys())[:6]}")
            except Exception:
                pass
    except Exception as e:
        print(f"{db} ERR: {str(e)[:80]}")


def main():
    conn = connect(timeout=15)
    try:
        for db in [
            "korenet_sovereign",
            "korenet_fabric",
            "korenet_compliance",
            "korenet_visibility",
            "koreops",
        ]:
            list_and_count(conn, db)
    finally:
        conn.close()


main()
