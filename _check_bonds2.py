import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public.bond_records -> [fabric].[bond_records].


def main():
    conn = connect()
    try:
        # Get all columns
        cols = conn.fetch(
            "SELECT COLUMN_NAME AS column_name FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA='fabric' AND TABLE_NAME='bond_records' ORDER BY ORDINAL_POSITION"
        )
        print("COLS:", [c["column_name"] for c in cols])
        rows = conn.fetch("SELECT * FROM [fabric].[bond_records] ORDER BY created_at")
        for r in rows:
            print(dict(r))
    finally:
        conn.close()


main()
