import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Credentials come only from KORENET_SQL_CONNECTION_STRING (or the other
# variables resolved by _sql_env) -- fail-closed when unset; no hardcoded
# host/user/password. Azure SQL: korenet_fabric.public -> [fabric].
conn = connect()
cur = conn.cursor()
for tbl in [
    "uetr_sync_ledger",
    "uv_sync_ledger",
    "rail_sync_ledger",
    "ledger_sync_status",
]:
    cur.execute(f"SELECT COUNT(*) FROM [fabric].[{tbl}]")
    print(f"{tbl}: {cur.fetchone()[0]}")
cur.close()
conn.close()
