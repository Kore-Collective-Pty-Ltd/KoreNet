
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import os as _os, psycopg2

_cs = _os.environ.get("POSTGRES_CONNECTION_STRING")
_p = {k: v for part in _cs.split(";") if "=" in part for k, v in [part.split("=", 1)]}
if not _p.get("Password", _p.get("password")):
    raise RuntimeError("Set POSTGRES_CONNECTION_STRING before running this script.")
conn = psycopg2.connect(
    host=_p.get("Host", _p.get("host")),
    user=_p.get("Username", _p.get("username")),
    password=_p.get("Password", _p.get("password")),
    dbname=_p.get("Database", _p.get("database")),
    port=int(_p.get("Port", _p.get("port", 5432))),
    sslmode='require'
)
cur = conn.cursor()

cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='ledger' ORDER BY table_name")
rows = cur.fetchall()
print('Ledger schema tables:', [r[0] for r in rows])

cur.execute('SELECT "MigrationId" FROM ledger."__EFMigrationsHistory" ORDER BY 1')
migs = cur.fetchall()
print('Migrations baselined:', [m[0] for m in migs])

conn.close()
print('Done.')
