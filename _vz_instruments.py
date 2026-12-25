import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def run():
    conn = connect()
    try:
        print("=" * 130)
        print("VZ / ZULU — crm_instruments")
        print("=" * 130)
        rows = conn.fetch(
            "SELECT instrument_id, name, instrument_type, currency, face_value, status, "
            "       issuer, beneficiary_id, notes, corporate_entity "
            "FROM [crm].[crm_instruments] "
            "WHERE LOWER(instrument_id) LIKE '%vz%' OR LOWER(name) LIKE '%vz%' "
            "   OR LOWER(instrument_id) LIKE '%zulu%' OR LOWER(name) LIKE '%zulu%' "
            "ORDER BY name"
        )
        for r in rows:
            print(f"ID:             {r['instrument_id']}")
            print(f"Name:           {r['name']}")
            print(f"Type:           {r['instrument_type']}")
            print(f"Currency:       {r['currency']}")
            print(f"Face Value:     {r['face_value']}")
            print(f"Status:         {r['status']}")
            print(f"Issuer:         {r['issuer']}")
            print(f"Beneficiary:    {r['beneficiary_id']}")
            print(f"Corp Entity:    {r['corporate_entity']}")
            print(f"Notes:          {r['notes']}")
            print("-" * 100)
        print(f"\nTotal: {len(rows)}")
    finally:
        conn.close()


run()
