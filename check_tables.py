import sys
from pathlib import Path

# Azure SQL port. The PG original looked only in schema `public`; on Azure SQL
# these tables are schema-qualified (e.g. fabric.bic_directory,
# fabric.vault_balances — db/azure-sql/010_consolidated.sql), so every schema is
# searched and the owning schema(s) reported. Read-only.
sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

TABLES = [
    "bic_directory",
    "vault_balances",
    "liquidity_pools",
    "reserve_pools",
    "vault_reserve_backing",
]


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
    print("Found:", [f"{r[0]}.{r[1]}" for r in rows])
    print("Missing:", missing)
    cur.close()
    if own_conn:
        conn.close()


if __name__ == "__main__":
    main()
