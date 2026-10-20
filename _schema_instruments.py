# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio
import asyncpg
import os

DSN = os.environ["KORENET_PG_CONNECTION_STRING"]
base = DSN.rsplit("/", 1)[0]
if base.endswith("/postgres"):
    base = base[: -len("/postgres")]


async def run():
    # CRM instruments table
    crm = await asyncpg.create_pool(dsn=base + "/korenet_crm", min_size=1, max_size=2, command_timeout=20, ssl="require")
    async with crm.acquire() as c:
        rows = await c.fetch(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name='crm_instruments' ORDER BY ordinal_position"
        )
        print("=== korenet_crm.crm_instruments ===")
        for r in rows: print(f"  {r['column_name']}  {r['data_type']}")
    await crm.close()

    # korenet_fabric tables
    fab = await asyncpg.create_pool(dsn=base + "/korenet_fabric", min_size=1, max_size=2, command_timeout=20, ssl="require")
    async with fab.acquire() as c:
        for schema, table in [
            ("public", "TreasuryTransfers"),
            ("public", "vaults"),
            ("public", "vault_forced_credits"),
            ("public", "bond_records"),
            ("public", "crypto_transactions"),
            ("public", "crypto_wallets"),
            ("public", "crypto_balances"),
            ("treasury_crypto", "treasury_crypto_payment_intents"),
            ("public", "credit_audit"),
            ("public", "LedgerEntries"),
        ]:
            rows = await c.fetch(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema=$1 AND table_name=$2 ORDER BY ordinal_position LIMIT 25",
                schema, table,
            )
            print(f"\n=== korenet_fabric.{schema}.{table} ===")
            for r in rows:
                print(f"  {r['column_name']}  {r['data_type']}")

        # Sample TreasuryTransfers (70 rows)
        rows = await c.fetch('SELECT * FROM public."TreasuryTransfers" LIMIT 2')
        print("\n=== SAMPLE TreasuryTransfers ===")
        for r in rows: print(dict(r))

        # Sample vaults (lowercase, 130 rows)
        rows = await c.fetch("SELECT * FROM public.vaults LIMIT 2")
        print("\n=== SAMPLE public.vaults (lowercase) ===")
        for r in rows: print(dict(r))

        # Sample credit_audit (238 rows)
        rows = await c.fetch("SELECT * FROM public.credit_audit LIMIT 2")
        print("\n=== SAMPLE credit_audit ===")
        for r in rows: print(dict(r))

    await fab.close()

    # blockscout tokens
    bs = await asyncpg.create_pool(dsn=base + "/blockscout", min_size=1, max_size=2, command_timeout=20, ssl="require")
    async with bs.acquire() as c:
        rows = await c.fetch(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name='tokens' ORDER BY ordinal_position LIMIT 20"
        )
        print("\n=== blockscout.tokens ===")
        for r in rows: print(f"  {r['column_name']}  {r['data_type']}")

        rows = await c.fetch("SELECT * FROM tokens LIMIT 5")
        print("\n=== SAMPLE blockscout.tokens ===")
        for r in rows: print(dict(r))
    await bs.close()


asyncio.run(run())
