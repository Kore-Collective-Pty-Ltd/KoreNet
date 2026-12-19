<<<<<<< origin/main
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
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL schema mapping (db/azure-sql/010_consolidated.sql):
#   korenet_crm.public    -> crm
#   korenet_fabric.public -> fabric; named schemas (treasury_crypto) verbatim
# korenet_fabric had both "Vaults" and snake_case vaults; Azure SQL identifiers
# are case-insensitive, so only [fabric].[Vaults] exists there and the
# snake_case vault surface is [korenet].[vaults].
# blockscout is the sanctioned PostgreSQL exception and is not in Azure SQL.


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def run():
    c = connect(timeout=20)
    try:
        # CRM instruments table
        rows = c.fetch(
            "SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA='crm' AND TABLE_NAME='crm_instruments' ORDER BY ORDINAL_POSITION"
        )
        print("=== korenet_crm.crm_instruments ===")
        for r in rows: print(f"  {r['column_name']}  {r['data_type']}")

        # korenet_fabric tables
        for schema, table in [
            ("fabric", "TreasuryTransfers"),
            ("korenet", "vaults"),
            ("fabric", "vault_forced_credits"),
            ("fabric", "bond_records"),
            ("fabric", "crypto_transactions"),
            ("fabric", "crypto_wallets"),
            ("fabric", "crypto_balances"),
            ("treasury_crypto", "treasury_crypto_payment_intents"),
            ("fabric", "credit_audit"),
            ("fabric", "LedgerEntries"),
        ]:
            rows = c.fetch(
                "SELECT TOP (25) COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                schema, table,
            )
            print(f"\n=== korenet_fabric.{schema}.{table} ===")
            for r in rows:
                print(f"  {r['column_name']}  {r['data_type']}")

        # Sample TreasuryTransfers (70 rows)
<<<<<<< origin/main
        rows = await c.fetch('SELECT * FROM public."TreasuryTransfers" LIMIT 2')
=======
        rows = c.fetch('SELECT TOP (2) * FROM [fabric].[TreasuryTransfers]')
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        print("\n=== SAMPLE TreasuryTransfers ===")
        for r in rows: print(dict(r))

        # Sample vaults (lowercase, 130 rows)
<<<<<<< origin/main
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
=======
        rows = c.fetch("SELECT TOP (2) * FROM [korenet].[vaults]")
        print("\n=== SAMPLE korenet.vaults (lowercase) ===")
        for r in rows: print(dict(r))

        # Sample credit_audit (238 rows)
        rows = c.fetch("SELECT TOP (2) * FROM [fabric].[credit_audit]")
        print("\n=== SAMPLE credit_audit ===")
        for r in rows: print(dict(r))
    finally:
        c.close()

    # blockscout tokens: sanctioned PostgreSQL exception, outside Azure SQL.
    print("\n=== blockscout.tokens ===")
    print("  skipped: Blockscout is the sanctioned PostgreSQL exception (not in Azure SQL)")


run()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
