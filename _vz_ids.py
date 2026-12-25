import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def run():
    conn = connect()
    try:
        rows = conn.fetch(
            "SELECT id, instrument_id, name, currency, face_value, status "
            "FROM [crm].[crm_instruments] "
            "WHERE instrument_id LIKE 'VAULT-%VZ%' OR instrument_id LIKE 'VAULT-VZ%' "
            "ORDER BY instrument_id"
        )
        print(
            f"{'ACCOUNT ID (UUID)':<40}  {'INSTRUMENT ID':<25}  {'NAME':<45}  CCY      FACE VALUE"
        )
        print("-" * 145)
        for r in rows:
            print(
                f"{str(r['id']):<40}  {r['instrument_id']:<25}  {r['name']:<45}  {r['currency']:<8} {r['face_value']}"
            )
    finally:
        conn.close()


run()
