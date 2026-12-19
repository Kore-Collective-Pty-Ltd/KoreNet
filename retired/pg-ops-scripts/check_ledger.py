<<<<<<< origin/main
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
=======
import sys
from pathlib import Path

# Azure SQL port: KoreNetLedgerDbContext lives in the [ledger] schema with a
# schema-pinned [ledger].[__EFMigrationsHistory] (db/azure-sql/040_seed_ef_history.sql).
# Connection resolved by _sql_env (KORENET_SQL_CONNECTION_STRING), fail-closed.
sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402


def main(conn=None):
    own_conn = conn is None
    if own_conn:
        conn = connect()
    cur = conn.cursor()

    cur.execute(
        "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
        "WHERE TABLE_SCHEMA = 'ledger' AND TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME"
    )
    rows = cur.fetchall()
    print('Ledger schema tables:', [r[0] for r in rows])

    if any(r[0] == '__EFMigrationsHistory' for r in rows):
        cur.execute('SELECT [MigrationId] FROM [ledger].[__EFMigrationsHistory] ORDER BY 1')
        migs = cur.fetchall()
        print('Migrations baselined:', [m[0] for m in migs])
    else:
        print('Migrations baselined: (no ledger.__EFMigrationsHistory table)')

    cur.close()
    if own_conn:
        conn.close()
    print('Done.')


if __name__ == "__main__":
    main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
