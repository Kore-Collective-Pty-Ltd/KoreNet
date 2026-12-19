<<<<<<< origin/main
import asyncio, asyncpg, os

# W26 credential scrub: no hardcoded DSN/password. Fail closed when unset.
BASE = os.environ.get("KORENET_PG_BASE_URL")
if not BASE:
    raise RuntimeError(
        "KORENET_PG_BASE_URL env var is required (postgres base DSN ending in '/') — "
        "no hardcoded DSN fallback permitted (W26)."
    )

async def list_tables(db):
    try:
        p = await asyncpg.create_pool(dsn=BASE+db, ssl="require", min_size=1, max_size=1, command_timeout=10)
        async with p.acquire() as c:
            rows = await c.fetch(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY table_name"
            )
            tables = [r["table_name"] for r in rows]
            print(f"\n=== {db} ({len(tables)} tables) ===")
            for t in tables[:20]:
                print(f"  {t}")
        await p.close()
    except Exception as e:
        print(f"{db} ERR: {str(e)[:80]}")

async def main():
    dbs = ["korenet_payments", "korenet_treasury", "korenet_onboarding", 
           "korenet_accounts", "korenet", "korenet_ledger", "korenet_cards"]
    for db in dbs:
        await list_tables(db)

asyncio.run(main())
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Connection comes from KORENET_SQL_CONNECTION_STRING (fail-closed in
# _sql_env.connect when unset) -- no hardcoded DSN/password.


def _pg_db_schema(db):
    """Former PostgreSQL database -> Azure SQL schema holding its `public`
    tables (db/azure-sql/010-012: korenet_<x> -> <x>; korenet, postgres verbatim)."""
    return db[len("korenet_"):] if db.startswith("korenet_") else db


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
    dbs = ["korenet_payments", "korenet_treasury", "korenet_onboarding",
           "korenet_accounts", "korenet", "korenet_ledger", "korenet_cards"]
    conn = connect(timeout=10)
    try:
        for db in dbs:
            list_tables(conn, db)
    finally:
        conn.close()

main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
