"""Inspect the fabric schema for all vault/instrument tables and their row counts"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public -> [fabric] (db/azure-sql/010_consolidated.sql).
# korenet_fabric had both "Vaults" and snake_case vaults; Azure SQL identifiers
# are case-insensitive, so only [fabric].[Vaults] exists there and the
# snake_case vault surface is [korenet].[vaults]. sys.* catalog views replace
# pg_tables / pg_total_relation_size.


def main():
    conn = connect()
    try:
        print("=== ALL TABLES IN THE AZURE SQL DATABASE ===")
        rows = conn.fetch(
            """
            SELECT s.name AS schemaname, t.name AS tablename,
                   CAST(CAST(COALESCE(SUM(a.total_pages), 0) * 8 AS BIGINT) AS NVARCHAR(32)) + N' kB' AS size
            FROM sys.tables t
            JOIN sys.schemas s ON s.schema_id = t.schema_id
            LEFT JOIN sys.partitions p ON p.object_id = t.object_id
            LEFT JOIN sys.allocation_units a ON a.container_id = p.partition_id
            GROUP BY s.name, t.name
            ORDER BY s.name, t.name
        """
        )
        for r in rows:
            print(f"  {r['schemaname']}.{r['tablename']:50s}  {r['size']}")

        print()
        print("=== ROW COUNTS FOR VAULT/INSTRUMENT TABLES ===")
        tables_of_interest = [
            ("fabric", "Vaults"),
            ("korenet", "vaults"),
            ("fabric", "bond_records"),
            ("fabric", "NcdRecords"),
            ("fabric", "ncd_records"),
            ("fabric", "TBills"),
            ("fabric", "t_bills"),
            ("fabric", "InstrumentRegistry"),
            ("fabric", "instrument_registry"),
            ("fabric", "VaultInstruments"),
            ("fabric", "vault_instruments"),
            ("fabric", "VaultPositions"),
            ("fabric", "vault_positions"),
            ("fabric", "VaultHistory"),
            ("fabric", "vault_history"),
            ("fabric", "VaultSnapshots"),
            ("fabric", "vault_snapshots"),
            ("fabric", "ULLSnapshots"),
            ("fabric", "VaultAudit"),
            ("fabric", "vault_audit"),
            ("fabric", "InstrumentVaultBindings"),
            ("fabric", "BondPositions"),
            ("fabric", "bond_positions"),
            ("fabric", "SecuritiesRegister"),
            ("fabric", "securities_register"),
            ("card_issuance", "vault_instrument_bindings"),
        ]
        for schema, table in tables_of_interest:
            try:
                n = conn.fetchval(f"SELECT COUNT(*) FROM [{schema}].[{table}]")
                print(f"  {schema}.{table}: {n}")
            except Exception as e:
                pass  # table doesn't exist

        print()
        print("=== bond_records COUNTS BY STATUS/TYPE ===")
        rows = conn.fetch(
            """
            SELECT bond_type, status, is_active, COUNT(*) as cnt
            FROM [fabric].[bond_records]
            GROUP BY bond_type, status, is_active
            ORDER BY cnt DESC
        """
        )
        for r in rows:
            print(
                f"  type={r['bond_type']} status={r['status']} active={r['is_active']} cnt={r['cnt']}"
            )

        print()
        print("=== bond_records DATE RANGE ===")
        row = conn.fetchrow(
            "SELECT MIN(issue_date) AS min_issue, MAX(issue_date) AS max_issue, "
            "MIN(created_at) AS min_created, MAX(created_at) AS max_created FROM [fabric].[bond_records]"
        )
        print(f"  issue_date: {row[0]} → {row[1]}")
        print(f"  created_at: {row[2]} → {row[3]}")

        print()
        print("=== Vaults (PascalCase) SAMPLE ===")
        rows = conn.fetch(
            "SELECT TOP (10) [Id],[VaultName],[Balance],[Currency],[Custodian],[CreatedAt] FROM [fabric].[Vaults] ORDER BY [CreatedAt]"
        )
        for r in rows:
            print(
                f"  {str(r['Id'])[:36]}  {(r['VaultName'] or '')[:40]:40s}  {r['Currency']}  {r['Balance']}  {r['CreatedAt']}"
            )

        print()
        print(f"=== Vaults (PascalCase) TOTAL ===")
        n = conn.fetchval("SELECT COUNT(*) FROM [fabric].[Vaults]")
        print(f"  total: {n}")

        print()
        print(f"=== vaults (snake_case, korenet.vaults) SAMPLE ===")
        rows = conn.fetch(
            "SELECT TOP (10) id, owner_id, balance, currency, custodian, created_at FROM [korenet].[vaults] ORDER BY created_at"
        )
        for r in rows:
            print(
                f"  {str(r['id'])[:36]}  {r['currency']}  {r['balance']}  {r['custodian']}  {r['created_at']}"
            )

        n = conn.fetchval("SELECT COUNT(*) FROM [korenet].[vaults]")
        print(f"  total snake_case vaults: {n}")
    finally:
        conn.close()


main()
