import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Connection comes from KORENET_SQL_CONNECTION_STRING (fail-closed in
# _sql_env.connect when unset) -- no hardcoded DSN/password.
#
# Azure SQL: every former PostgreSQL database (postgres, korenet, korenet_*,
# koreops, ledger_finality, mlg_anomaly_hunt, ...) is consolidated into ONE
# database with per-domain schemas (db/azure-sql/010/011/012), so a single scan
# of every user schema replaces the per-database loop. Blockscout is the
# sanctioned PostgreSQL exception and is not part of Azure SQL.


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def scan_db():
    results = []
    try:
        c = connect(timeout=8)
        try:
            db = c.fetchval("SELECT DB_NAME()")
            tables = c.fetch(
                "SELECT TABLE_SCHEMA AS table_schema, TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
                "WHERE TABLE_TYPE='BASE TABLE' AND TABLE_SCHEMA NOT IN ('INFORMATION_SCHEMA','sys') "
                "ORDER BY TABLE_SCHEMA, TABLE_NAME"
            )
            for row in tables:
                schema = row["table_schema"]
                tbl = row["table_name"]
                try:
                    cnt = c.fetchval(f"SELECT COUNT_BIG(*) FROM {_q(schema)}.{_q(tbl)}")
                    if cnt and cnt > 0:
                        results.append((db, schema, tbl, cnt))
                except Exception:
                    pass
        finally:
            c.close()
    except Exception as e:
        pass
    return results


def main():
    all_data = []
    schemas = set()
    for r in scan_db():
        print(f"[DATA] {r[0]}.{r[1]}.{r[2]}: {r[3]} rows")
        all_data.append(r)
        schemas.add(r[1])
    if not all_data:
        print("No non-empty tables found across all schemas.")
    else:
        print(
            f"\nTotal: {len(all_data)} non-empty tables across {len(schemas)} schemas"
        )


main()
