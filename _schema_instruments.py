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
        for r in rows:
            print(f"  {r['column_name']}  {r['data_type']}")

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
                schema,
                table,
            )
            print(f"\n=== korenet_fabric.{schema}.{table} ===")
            for r in rows:
                print(f"  {r['column_name']}  {r['data_type']}")

        # Sample TreasuryTransfers (70 rows)
        rows = c.fetch("SELECT TOP (2) * FROM [fabric].[TreasuryTransfers]")
        print("\n=== SAMPLE TreasuryTransfers ===")
        for r in rows:
            print(dict(r))

        # Sample vaults (lowercase, 130 rows)
        rows = c.fetch("SELECT TOP (2) * FROM [korenet].[vaults]")
        print("\n=== SAMPLE korenet.vaults (lowercase) ===")
        for r in rows:
            print(dict(r))

        # Sample credit_audit (238 rows)
        rows = c.fetch("SELECT TOP (2) * FROM [fabric].[credit_audit]")
        print("\n=== SAMPLE credit_audit ===")
        for r in rows:
            print(dict(r))
    finally:
        c.close()

    # blockscout tokens: sanctioned PostgreSQL exception, outside Azure SQL.
    print("\n=== blockscout.tokens ===")
    print(
        "  skipped: Blockscout is the sanctioned PostgreSQL exception (not in Azure SQL)"
    )


run()
