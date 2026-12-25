import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: `beneficiaries` exists only as [fabric].[beneficiaries]
# (db/azure-sql/010_consolidated.sql).


def main():
    c = connect()
    try:
        rows = c.fetch(
            "SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_NAME = 'beneficiaries' AND TABLE_SCHEMA = 'fabric' "
            "ORDER BY ORDINAL_POSITION"
        )
        print("=== beneficiaries columns ===")
        for r in rows:
            print(r["column_name"], r["data_type"])
        rows2 = c.fetch("SELECT COUNT_BIG(*) AS count FROM [fabric].[beneficiaries]")
        print("count:", rows2[0][0])
        rows3 = c.fetch("SELECT TOP (2) * FROM [fabric].[beneficiaries]")
        for r in rows3:
            print(dict(r))
    finally:
        c.close()


main()
