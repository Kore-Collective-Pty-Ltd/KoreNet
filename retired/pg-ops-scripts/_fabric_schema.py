<<<<<<< origin/main
import asyncio, asyncpg, os

DSN = os.environ["KORENET_PG_CONNECTION_STRING"]
base = DSN.rsplit("/", 1)[0]
if base.endswith("/postgres"):
    base = base[: -len("/postgres")]
fabric_dsn = base + "/korenet_fabric"


async def run():
    pool = await asyncpg.create_pool(
        dsn=fabric_dsn, min_size=1, max_size=2, command_timeout=30, ssl="require"
    )
    async with pool.acquire() as c:
        for schema, table in [
            ("public", "Vaults"),
            ("payments_sa", "transactions"),
            ("public", "settlement_transactions"),
            ("public", "nostro_transactions"),
            ("korenet_payments", "cases"),
            ("korenet", "vaults"),
        ]:
            rows = await c.fetch(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema=$1 AND table_name=$2 ORDER BY ordinal_position LIMIT 30",
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL schema mapping (db/azure-sql/010_consolidated.sql):
#   korenet_fabric.public            -> fabric
#   korenet_fabric.payments_sa       -> payments_sa (named schema, verbatim)
#   korenet_payments (public)        -> payments
#   korenet (public)                 -> korenet


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def run():
    c = connect(timeout=30)
    try:
        for schema, table in [
            ("fabric", "Vaults"),
            ("payments_sa", "transactions"),
            ("fabric", "settlement_transactions"),
            ("fabric", "nostro_transactions"),
            ("payments", "cases"),
            ("korenet", "vaults"),
        ]:
            rows = c.fetch(
                "SELECT TOP (30) COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                schema, table,
            )
            print(f"=== {schema}.{table} ===")
            for r in rows:
                print(f"  {r['column_name']}  {r['data_type']}")
            if not rows:
                print("  (no columns found)")

        # Sample a few rows from each key table
        for schema, table, col in [
<<<<<<< origin/main
            ("public", "Vaults", "*"),
            ("payments_sa", "transactions", "*"),
        ]:
            rows = await c.fetch(
                f'SELECT * FROM "{schema}"."{table}" LIMIT 2'
=======
            ("fabric", "Vaults", "*"),
            ("payments_sa", "transactions", "*"),
        ]:
            rows = c.fetch(
                f'SELECT TOP (2) * FROM {_q(schema)}.{_q(table)}'
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            )
            print(f"\n=== SAMPLE {schema}.{table} ===")
            for r in rows:
                print(dict(r))
<<<<<<< origin/main

    await pool.close()


asyncio.run(run())
=======
    finally:
        c.close()


run()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
