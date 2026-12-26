import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def main():
    c = connect()
    try:
        # columns
        cols = c.fetch(
            """
            SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type,
                   CHARACTER_MAXIMUM_LENGTH AS character_maximum_length, COLUMN_DEFAULT AS column_default
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA='crm' AND TABLE_NAME='crm_beneficiaries' ORDER BY ORDINAL_POSITION
        """
        )
        print("=== crm_beneficiaries columns ===")
        for r in cols:
            print(f"  {r['column_name']:35s} {r['data_type']}")
        # search for blackstone (LOWER(..) LIKE: case-insensitive regardless of collation)
        rows = c.fetch(
            "SELECT TOP (20) beneficiary_id, name, beneficiary_type, bic, country FROM [crm].[crm_beneficiaries] WHERE LOWER(name) LIKE '%black%'"
        )
        print(f"\n=== Blackstone search: {len(rows)} rows ===")
        for r in rows:
            print(dict(r))
        # crm_instruments columns
        icols = c.fetch(
            """
            SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA='crm' AND TABLE_NAME='crm_instruments' ORDER BY ORDINAL_POSITION
        """
        )
        print("\n=== crm_instruments columns ===")
        for r in icols:
            print(f"  {r['column_name']:35s} {r['data_type']}")
    finally:
        c.close()


main()
