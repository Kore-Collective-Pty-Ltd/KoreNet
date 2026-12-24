# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import psycopg2

import os as _os
_cs = _os.environ.get("POSTGRES_CONNECTION_STRING")
_p = {k: v for part in _cs.split(";") if "=" in part for k, v in [part.split("=", 1)]}
if not _p.get("Password", _p.get("password")):
    raise RuntimeError("Set POSTGRES_CONNECTION_STRING before running this script.")
conn = psycopg2.connect(
    host=_p.get("Host", _p.get("host")),
    port=int(_p.get("Port", _p.get("port", 5432))),
    dbname=_p.get("Database", _p.get("database")),
    user=_p.get("Username", _p.get("username")),
    password=_p.get("Password", _p.get("password")),
    sslmode='require'
)
cur = conn.cursor()
cur.execute("""
    SELECT table_name 
    FROM information_schema.tables 
    WHERE table_schema='public' 
    AND table_name IN ('bic_directory','vault_balances','liquidity_pools','reserve_pools','vault_reserve_backing') 
    ORDER BY table_name
""")
rows = cur.fetchall()
found = [r[0] for r in rows]
missing = [t for t in ['bic_directory','vault_balances','liquidity_pools','reserve_pools','vault_reserve_backing'] if t not in found]
print('Found:', found)
print('Missing:', missing)
conn.close()
