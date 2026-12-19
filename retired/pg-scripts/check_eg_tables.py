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
