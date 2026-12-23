import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public.bond_records -> [fabric].[bond_records].


def f():
    c = connect()
    try:
        rows = c.fetch(
            """
            SELECT TOP (8) COLUMN_NAME AS column_name, DATA_TYPE AS data_type,
                   COLUMN_DEFAULT AS column_default, IS_NULLABLE AS is_nullable
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME='bond_records' AND TABLE_SCHEMA='fabric'
            ORDER BY ORDINAL_POSITION
        """
        )
        for r in rows:
            print(
                r["column_name"],
                "|",
                r["data_type"],
                "|",
                r["column_default"],
                "|",
                r["is_nullable"],
            )
    finally:
        c.close()


f()
