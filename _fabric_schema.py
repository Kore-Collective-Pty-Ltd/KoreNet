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
                schema, table,
            )
            print(f"=== {schema}.{table} ===")
            for r in rows:
                print(f"  {r['column_name']}  {r['data_type']}")
            if not rows:
                print("  (no columns found)")

        # Sample a few rows from each key table
        for schema, table, col in [
            ("public", "Vaults", "*"),
            ("payments_sa", "transactions", "*"),
        ]:
            rows = await c.fetch(
                f'SELECT * FROM "{schema}"."{table}" LIMIT 2'
            )
            print(f"\n=== SAMPLE {schema}.{table} ===")
            for r in rows:
                print(dict(r))

    await pool.close()


asyncio.run(run())
