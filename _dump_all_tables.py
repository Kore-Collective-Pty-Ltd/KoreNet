import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: the former per-database PostgreSQL estate (korenet_fabric, korenet,
# korenet_payments, postgres) is consolidated into ONE database with one schema
# per source domain (db/azure-sql/010/011/012). A single pass over every user
# schema replaces the old per-database loop. Blockscout is the sanctioned
# PostgreSQL exception and is not part of Azure SQL, so it is not scanned here.


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def main():
    try:
        conn = connect()
    except Exception as e:
        print(f"ERROR connect: {e}")
        return
    try:
        db = conn.fetchval("SELECT DB_NAME()")
        schemas = conn.fetch(
            "SELECT SCHEMA_NAME AS schema_name FROM INFORMATION_SCHEMA.SCHEMATA "
            "WHERE SCHEMA_NAME NOT IN ('sys','INFORMATION_SCHEMA','guest') "
            "AND SCHEMA_NAME NOT LIKE 'db[_]%' ORDER BY 1"
        )
        for s in schemas:
            sc = s["schema_name"]
            tables = conn.fetch(
                "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
                "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE' ORDER BY 1",
                sc,
            )
            for t in tables:
                try:
                    cnt = conn.fetchval(
                        f'SELECT COUNT_BIG(*) FROM {_q(sc)}.{_q(t["table_name"])}'
                    )
                    if cnt and cnt > 0:
                        print(f"{db}\t{sc}\t{t['table_name']}\t{cnt}")
                except Exception:
                    pass
    except Exception as e:
        print(f"ERROR {e}")
    finally:
        conn.close()


main()
