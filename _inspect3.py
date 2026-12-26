import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL homes of the former default-database `public` tables
# (db/azure-sql/010_consolidated.sql).
TABLES = [
    ("fabric", "TreasuryRecipients"),
    ("fabric", "TreasuryTransfers"),
    ("fabric", "entities"),
    ("ledger", "ledger_entries"),
    ("fabric", "linked_bank_accounts"),
    ("fabric", "card_transactions"),
]


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def main():
    c = connect(timeout=30)
    try:
        for schema, tbl in TABLES:
            print(f"\n=== {tbl} ===")
            try:
                rows = c.fetch(
                    "SELECT TOP (15) COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_NAME=? AND TABLE_SCHEMA=? ORDER BY ORDINAL_POSITION",
                    tbl,
                    schema,
                )
                for r in rows:
                    print(r["column_name"], r["data_type"])
                cnt = c.fetchval(f"SELECT COUNT_BIG(*) FROM {_q(schema)}.{_q(tbl)}")
                print("count:", cnt)
            except Exception as e:
                print("ERR:", e)
    finally:
        c.close()


main()
