import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: fabric and CRM databases are consolidated into one database;
# korenet_fabric.public -> [fabric], korenet_crm.public -> [crm].


def f():
    fc = connect()
    cc = fc  # single Azure SQL database (schemas fabric + crm)
    try:
        # bond_records: check updated_at, lloyds columns
        rows = fc.fetch(
            """
            SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type, COLUMN_DEFAULT AS column_default
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME='bond_records' AND TABLE_SCHEMA='fabric'
            ORDER BY ORDINAL_POSITION
        """
        )
        print("=== bond_records columns ===")
        for r in rows:
            print(
                f"  {r['column_name']:40s} {r['data_type']:25s} {r['column_default'] or ''}"
            )

        # crm_beneficiaries: check unique constraints
        print("\n=== crm_beneficiaries unique constraints ===")
        urows = cc.fetch(
            """
            SELECT tc.CONSTRAINT_NAME AS constraint_name, kcu.COLUMN_NAME AS column_name
            FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
            JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu
              ON tc.CONSTRAINT_NAME=kcu.CONSTRAINT_NAME AND tc.CONSTRAINT_SCHEMA=kcu.CONSTRAINT_SCHEMA
            WHERE tc.TABLE_SCHEMA='crm' AND tc.TABLE_NAME='crm_beneficiaries'
              AND tc.CONSTRAINT_TYPE IN ('UNIQUE','PRIMARY KEY')
        """
        )
        for r in urows:
            print(f"  {r['constraint_name']:40s} {r['column_name']}")

        # crm_instruments: check unique constraints
        print("\n=== crm_instruments unique constraints ===")
        irows = cc.fetch(
            """
            SELECT tc.CONSTRAINT_NAME AS constraint_name, kcu.COLUMN_NAME AS column_name
            FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
            JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu
              ON tc.CONSTRAINT_NAME=kcu.CONSTRAINT_NAME AND tc.CONSTRAINT_SCHEMA=kcu.CONSTRAINT_SCHEMA
            WHERE tc.TABLE_SCHEMA='crm' AND tc.TABLE_NAME='crm_instruments'
              AND tc.CONSTRAINT_TYPE IN ('UNIQUE','PRIMARY KEY')
        """
        )
        for r in irows:
            print(f"  {r['constraint_name']:40s} {r['column_name']}")
    finally:
        fc.close()


f()
