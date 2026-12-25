import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402


def main():
    c = connect()
    try:
        rows = c.fetch(
            "SELECT TOP (200) TABLE_SCHEMA AS table_schema, TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_SCHEMA NOT IN ('sys','INFORMATION_SCHEMA') "
            "ORDER BY TABLE_SCHEMA, TABLE_NAME"
        )
        for r in rows:
            print(r["table_schema"], r["table_name"])
    finally:
        c.close()


main()
