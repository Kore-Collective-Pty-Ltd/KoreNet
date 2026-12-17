"""Read-only Eternal Gateway table/migration check (Azure SQL; PostgreSQL retired).

Connection: argv[1] (ADO/ODBC connection string) or KORENET_SQL_CONNECTION_STRING
(see Scripts/_sql_env.py). No writes are issued.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _sql_env import connect  # noqa: E402

TABLES_SQL = (
    "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
    "WHERE TABLE_SCHEMA = 'dbo' AND TABLE_TYPE = 'BASE TABLE' ORDER BY 1"
)
HISTORY_SQL = "SELECT [MigrationId] FROM [dbo].[__EFMigrationsHistory] ORDER BY 1"


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    c = connect(argv[0] if argv else None)
    try:
        cur = c.cursor()
        cur.execute(TABLES_SQL)
        print("tables:", [r[0] for r in cur.fetchall()])
        try:
            cur.execute(HISTORY_SQL)
            print("migrations:", [r[0] for r in cur.fetchall()])
        except Exception as e:
            print("history:", e)
    finally:
        c.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
