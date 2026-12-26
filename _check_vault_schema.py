# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError(
    "RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)
"""Check schema of Vault tables and other historical instrument sources"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL homes (db/azure-sql/010/012). korenet_fabric had both "Vaults" and
# snake_case vaults; Azure SQL identifiers are case-insensitive, so only
# [fabric].[Vaults] exists there and the snake_case vault surface is
# [korenet].[vaults]. The remaining tables are resolved to the only schema that
# holds them in the Azure SQL model; liquidity_pools is NOT in the Azure SQL
# model and is reported as missing rather than invented.

_COLS = """
    SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA=? AND TABLE_NAME=?
    ORDER BY ORDINAL_POSITION
"""


def _cols_and_count(conn, schema, table):
    rows = conn.fetch(_COLS, schema, table)
    for r in rows:
        print(f"  {r['column_name']:40s} {r['data_type']}")
    if not rows:
        print(f"  ({schema}.{table} not present in the Azure SQL model)")
        return
    n = conn.fetchval(f"SELECT COUNT(*) FROM [{schema}].[{table}]")
    print(f"  rows: {n}")


def main():
    conn = connect()
    try:
        print('=== fabric."Vaults" COLUMNS ===')
        rows = conn.fetch(
            """
            SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type, IS_NULLABLE AS is_nullable
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA='fabric' AND TABLE_NAME='Vaults'
            ORDER BY ORDINAL_POSITION
        """
        )
        for r in rows:
            print(
                f"  {r['column_name']:40s} {r['data_type']:30s} nullable={r['is_nullable']}"
            )

        print()
        print("=== korenet.vaults COLUMNS ===")
        rows = conn.fetch(
            """
            SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type, IS_NULLABLE AS is_nullable
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA='korenet' AND TABLE_NAME='vaults'
            ORDER BY ORDINAL_POSITION
        """
        )
        for r in rows:
            print(
                f"  {r['column_name']:40s} {r['data_type']:30s} nullable={r['is_nullable']}"
            )

        print()
        print("=== Vaults CURRENCY BREAKDOWN ===")
        rows = conn.fetch(
            "SELECT TOP (20) [Currency], COUNT(*) AS count FROM [fabric].[Vaults] GROUP BY [Currency] ORDER BY COUNT(*) DESC"
        )
        for r in rows:
            print(f"  {r['Currency']}: {r['count']}")

        print()
        print("=== Vaults CUSTODIAN BREAKDOWN ===")
        rows = conn.fetch(
            "SELECT TOP (20) [Custodian], COUNT(*) AS count FROM [fabric].[Vaults] GROUP BY [Custodian] ORDER BY COUNT(*) DESC"
        )
        for r in rows:
            print(f"  {r['Custodian']}: {r['count']}")

        print()
        print("=== Vaults BALANCE TOTAL ===")
        row = conn.fetchrow(
            "SELECT SUM([Balance]) AS sum_balance, MIN([Balance]) AS min_balance, MAX([Balance]) AS max_balance FROM [fabric].[Vaults]"
        )
        print(f"  sum={row[0]:.2f}  min={row[1]}  max={row[2]}")

        print()
        print("=== snake vaults CUSTODIAN/OWNER ===")
        rows = conn.fetch(
            "SELECT custodian, COUNT(*) AS count, SUM(balance) AS sum_balance FROM [korenet].[vaults] GROUP BY custodian ORDER BY COUNT(*) DESC"
        )
        for r in rows:
            print(f"  {r['custodian']}: cnt={r['count']} sum={r[2]:.2f}")

        print()
        print("=== sovereign.proof_of_reserves COLUMNS ===")
        _cols_and_count(conn, "sovereign", "proof_of_reserves")

        print()
        print("=== sovereign.reserve_assets COLUMNS ===")
        _cols_and_count(conn, "sovereign", "reserve_assets")

        print()
        print("=== sovereign.sovereign_guarantees COLUMNS + COUNT ===")
        _cols_and_count(conn, "sovereign", "sovereign_guarantees")

        print()
        print("=== fabric.liquidity_pools + COUNT ===")
        _cols_and_count(conn, "fabric", "liquidity_pools")

        print()
        print("=== sovereign.lolr_facilities + COUNT ===")
        _cols_and_count(conn, "sovereign", "lolr_facilities")

        print()
        print("=== ledger.FacilityDrawdowns + COUNT ===")
        n = conn.fetchval("SELECT COUNT(*) FROM [ledger].[FacilityDrawdowns]")
        print(f"  rows: {n}")

        print()
        print("=== sovereign.title_registrations + COUNT ===")
        _cols_and_count(conn, "sovereign", "title_registrations")

        print()
        print("=== fabric.asset_tokenisation_records COLUMNS + COUNT ===")
        _cols_and_count(conn, "fabric", "asset_tokenisation_records")
    finally:
        conn.close()


main()
