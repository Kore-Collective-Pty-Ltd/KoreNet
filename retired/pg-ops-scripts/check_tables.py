<<<<<<< origin/main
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
=======
import sys
from pathlib import Path

# Azure SQL port. The PG original looked only in schema `public`; on Azure SQL
# these tables are schema-qualified (e.g. fabric.bic_directory,
# fabric.vault_balances — db/azure-sql/010_consolidated.sql), so every schema is
# searched and the owning schema(s) reported. Read-only.
sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

TABLES = ['bic_directory', 'vault_balances', 'liquidity_pools', 'reserve_pools', 'vault_reserve_backing']


def main(conn=None):
    own_conn = conn is None
    if own_conn:
        conn = connect()
    cur = conn.cursor()
    placeholders = ", ".join("?" for _ in TABLES)
    cur.execute(
        f"""
        SELECT TABLE_SCHEMA, TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        AND TABLE_NAME IN ({placeholders})
        ORDER BY TABLE_NAME, TABLE_SCHEMA
        """,
        tuple(TABLES),
    )
    rows = cur.fetchall()
    found = sorted({r[1] for r in rows})
    missing = [t for t in TABLES if t not in found]
    print('Found:', [f"{r[0]}.{r[1]}" for r in rows])
    print('Missing:', missing)
    cur.close()
    if own_conn:
        conn.close()


if __name__ == "__main__":
    main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
