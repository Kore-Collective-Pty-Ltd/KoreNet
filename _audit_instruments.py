import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def run():
    conn = connect()
    try:
        rows = conn.fetch(
            "SELECT instrument_id, name, instrument_type FROM [crm].[crm_instruments] ORDER BY instrument_type, created_at DESC"
        )
        print(f"{'TYPE':<28} {'ID':<36} NAME")
        print("-" * 110)
        for r in rows:
            print(
                f"{r['instrument_type']:<28} {str(r['instrument_id'])[:34]:<36} {r['name'][:50]}"
            )
        print(f"\nTotal: {len(rows)}")
    finally:
        conn.close()


run()
