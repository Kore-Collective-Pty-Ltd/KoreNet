import os, sys, subprocess, base64
out = subprocess.check_output([
    "kubectl", "get", "secret", "eternal-gateway-secrets", "-n", "kore-gateway",
    "-o", "jsonpath={.data.db-connection-string}"
])
cs = base64.b64decode(out).decode()
import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402
c = _sql_connect(cs)
cur = c.cursor()
cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
print("tables:", [r[0] for r in cur.fetchall()])
cur.execute("SELECT \"MigrationId\" FROM \"__EFMigrationsHistory\" ORDER BY 1" if True else "")
try:
    cur.execute('SELECT "MigrationId" FROM "__EFMigrationsHistory" ORDER BY 1')
    print("migrations:", [r[0] for r in cur.fetchall()])
except Exception as e:
    print("history:", e)
c.close()
