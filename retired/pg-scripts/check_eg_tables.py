<<<<<<< origin/main
import base64
import os
import subprocess
import sys

out = subprocess.check_output(
    [
        "kubectl",
        "get",
        "secret",
        "eternal-gateway-secrets",
        "-n",
        "kore-gateway",
        "-o",
        "jsonpath={.data.db-connection-string}",
    ]
)
cs = base64.b64decode(out).decode()
import psycopg2

c = psycopg2.connect(cs)
cur = c.cursor()
cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
print("tables:", [r[0] for r in cur.fetchall()])
cur.execute(
    'SELECT "MigrationId" FROM "__EFMigrationsHistory" ORDER BY 1' if True else ""
)
try:
    cur.execute('SELECT "MigrationId" FROM "__EFMigrationsHistory" ORDER BY 1')
    print("migrations:", [r[0] for r in cur.fetchall()])
except Exception as e:
    print("history:", e)
c.close()
=======
<<<<<<<< origin/main:Scripts/check_eg_tables.py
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
========
import base64
import os
import subprocess
import sys

out = subprocess.check_output(
    [
        "kubectl",
        "get",
        "secret",
        "eternal-gateway-secrets",
        "-n",
        "kore-gateway",
        "-o",
        "jsonpath={.data.db-connection-string}",
    ]
)
cs = base64.b64decode(out).decode()
import psycopg2

c = psycopg2.connect(cs)
cur = c.cursor()
cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
print("tables:", [r[0] for r in cur.fetchall()])
cur.execute(
    'SELECT "MigrationId" FROM "__EFMigrationsHistory" ORDER BY 1' if True else ""
)
try:
    cur.execute('SELECT "MigrationId" FROM "__EFMigrationsHistory" ORDER BY 1')
    print("migrations:", [r[0] for r in cur.fetchall()])
except Exception as e:
    print("history:", e)
c.close()
>>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f:retired/pg-scripts/check_eg_tables.py
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
