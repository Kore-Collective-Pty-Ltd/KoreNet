import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def run():
    conn = connect()
    try:
        rows = conn.fetch(
            "SELECT id, instrument_id, name, instrument_type, currency, face_value, status, beneficiary_id "
            "FROM [crm].[crm_instruments] "
            "WHERE LOWER(name) LIKE '%wells%' OR LOWER(instrument_id) LIKE '%wells%' "
            "   OR LOWER(name) LIKE '%wf-%' OR LOWER(instrument_id) LIKE '%wf-%' "
            "   OR LOWER(name) LIKE '%-wf-%' OR LOWER(instrument_id) LIKE '%-wf-%' "
            "   OR LOWER(name) LIKE '%wfbi%' "
            "ORDER BY instrument_type, instrument_id"
        )
        print(
            f"{'UUID':<40}  {'INSTRUMENT ID':<35}  {'TYPE':<20}  CCY      FACE VALUE           BENEF"
        )
        print("-" * 180)
        for r in rows:
            print(
                f"{str(r['id']):<40}  {r['instrument_id']:<35}  {r['instrument_type']:<20}  {r['currency']:<8} {str(r['face_value']):<20} {r['beneficiary_id']}"
            )
        print(f"\nTotal: {len(rows)}")
    finally:
        conn.close()


run()
