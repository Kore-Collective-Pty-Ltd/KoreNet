<<<<<<< origin/main
import os
import psycopg2

# W26 credential scrub: credentials must come from env / Key Vault — fail closed.
_PG_PASSWORD = os.environ.get("KORENET_PG_PASSWORD") or os.environ.get("KORENET_DB_PASSWORD")
if not _PG_PASSWORD:
    raise RuntimeError(
        "KORENET_PG_PASSWORD (or KORENET_DB_PASSWORD) env var is required — "
        "no hardcoded password fallback permitted (W26)."
    )
_PG_USER = os.environ.get("KORENET_PG_USER") or os.environ.get("KORENET_DB_USER")
if not _PG_USER:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )
conn = psycopg2.connect(
    host=os.environ.get("KORENET_PG_HOST", "korenetprog.postgres.database.azure.com"),
    database=os.environ.get("KORENET_PG_DB", "korenet_fabric"),
    user=_PG_USER,
    password=_PG_PASSWORD,
    sslmode="require",
)
cur = conn.cursor()
for tbl in ["uetr_sync_ledger","uv_sync_ledger","rail_sync_ledger","ledger_sync_status"]:
    cur.execute(f"SELECT COUNT(*) FROM {tbl}")
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Credentials come only from KORENET_SQL_CONNECTION_STRING (or the other
# variables resolved by _sql_env) -- fail-closed when unset; no hardcoded
# host/user/password. Azure SQL: korenet_fabric.public -> [fabric].
conn = connect()
cur = conn.cursor()
for tbl in ["uetr_sync_ledger","uv_sync_ledger","rail_sync_ledger","ledger_sync_status"]:
    cur.execute(f"SELECT COUNT(*) FROM [fabric].[{tbl}]")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    print(f"{tbl}: {cur.fetchone()[0]}")
cur.close()
conn.close()
