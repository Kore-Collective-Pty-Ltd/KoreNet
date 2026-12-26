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
    print("Ledger schema tables:", [r[0] for r in rows])

    if any(r[0] == "__EFMigrationsHistory" for r in rows):
        cur.execute(
            "SELECT [MigrationId] FROM [ledger].[__EFMigrationsHistory] ORDER BY 1"
        )
        migs = cur.fetchall()
        print("Migrations baselined:", [m[0] for m in migs])
    else:
        print("Migrations baselined: (no ledger.__EFMigrationsHistory table)")

    cur.close()
    if own_conn:
        conn.close()
    print("Done.")


if __name__ == "__main__":
    main()
