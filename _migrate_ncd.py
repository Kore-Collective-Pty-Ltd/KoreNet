import sys
from pathlib import Path

# Azure SQL: [crm].[crm_instruments] (db/azure-sql/010_consolidated.sql).
# Connection: KORENET_CRM_SQL_CONNECTION_STRING when set (CRM-specific, the
# successor of KORENET_CRM_PG_CONNECTION_STRING), else _sql_env's default
# resolution (KORENET_SQL_CONNECTION_STRING ...). Fail-closed when unset.
sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect, sql_connection_string  # noqa: E402


def run(conn=None):
    own_conn = conn is None
    if own_conn:
        conn = connect(
            sql_connection_string("KORENET_CRM_SQL_CONNECTION_STRING"), autocommit=True
        )
    # Reclassify remaining bare NCD records to CORPORATE_NCD
    result = conn.run(
        "UPDATE crm.crm_instruments SET instrument_type = 'CORPORATE_NCD' "
        "WHERE instrument_type = 'NCD'"
    )
    print(f"Updated: {result}")

    # Verify
    rows = conn.fetch(
        "SELECT instrument_type, COUNT(*) AS cnt FROM crm.crm_instruments "
        "WHERE instrument_type IN ('NCD','CORPORATE_NCD','SOVEREIGN_NCD','ENTERPRISE_SOVEREIGN_NCD') "
        "GROUP BY instrument_type ORDER BY instrument_type"
    )
    print("\nPost-migration counts:")
    for r in rows:
        print(f"  {r['instrument_type']:<30} {r['cnt']}")
    if own_conn:
        conn.close()


if __name__ == "__main__":
    run()
