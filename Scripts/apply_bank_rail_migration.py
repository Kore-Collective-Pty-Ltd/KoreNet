"""Apply the bank-rail Agent.Node migration to KoreNetProd (Azure SQL).

Structural and idempotent. Creates no rows, moves no data, touches no existing
table. Prints a before/after object inventory so the change is evidenced rather
than asserted. Never prints the connection string.

  python Scripts/apply_bank_rail_migration.py --check     # inspect only
  python Scripts/apply_bank_rail_migration.py --apply
"""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _sql_env import connect, try_sql_connection_string  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
MIGRATION = (
    REPO_ROOT / "Fabric.Data" / "Migrations" / "20260914000001_AddBankRailAgentNode.sql"
)
DATABASE = "KoreNetProd"

OBJECTS = (
    "railsync.bank_agent_node",
    "railsync.bank_node_readiness",
    "railsync.bank_shadow_ledger",
    "railsync.bank_ledger_sync",
    "railsync.bank_reconciliation",
    "railsync.bank_vault_binding",
)


def connection_string() -> str:
    env = try_sql_connection_string()
    if env:
        return env
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
            "korenet-copilot",
            "get",
            "secret",
            "korenet-sql-connection",
            "-o",
            "jsonpath={.data.KORENET_SQL_CONNECTION_STRING}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return base64.b64decode(raw).decode()


def inventory(cur) -> dict:
    out = {}
    for obj in OBJECTS:
        cur.execute("SELECT CASE WHEN OBJECT_ID(?, 'U') IS NULL THEN 0 ELSE 1 END", (obj,))
        out[obj] = bool(cur.fetchone()[0])
    cur.execute(
        "SELECT ix.name FROM sys.indexes ix "
        "JOIN sys.tables t ON ix.object_id = t.object_id "
        "JOIN sys.schemas s ON t.schema_id = s.schema_id "
        "WHERE s.name='railsync' AND ix.name='bank_ledger_sync_single_posting_uq'"
    )
    out["index:bank_ledger_sync_single_posting_uq"] = cur.fetchone() is not None
    cur.execute(
        "SELECT tr.name FROM sys.triggers tr "
        "JOIN sys.tables t ON tr.parent_id = t.object_id "
        "JOIN sys.schemas s ON t.schema_id = s.schema_id "
        "WHERE s.name='railsync' AND tr.name IN "
        "('bank_shadow_ledger_no_delete','bank_shadow_ledger_immutable_observation','bank_vault_binding_perm_guard')"
    )
    out["triggers"] = sorted(r[0] for r in cur.fetchall())
    return out


def _batches(sql: str):
    for chunk in re_split_go(sql):
        if chunk.strip():
            yield chunk


def re_split_go(sql: str):
    import re

    return re.split(r"(?im)^\s*GO\s*$", sql)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not (args.apply or args.check):
        parser.error("specify --check or --apply")

    conn_string = connection_string()

    with connect(conn_string, database=DATABASE) as conn, conn.cursor() as cur:
        before = inventory(cur)
    print("BEFORE:", json.dumps(before, indent=2))

    if args.check:
        return 0

    sql = MIGRATION.read_text(encoding="utf-8")
    with connect(conn_string, database=DATABASE, autocommit=True) as conn:
        for batch in _batches(sql):
            conn.cursor().execute(batch).close()

    with connect(conn_string, database=DATABASE) as conn, conn.cursor() as cur:
        after = inventory(cur)
    print("AFTER:", json.dumps(after, indent=2))

    missing = [k for k, v in after.items() if isinstance(v, bool) and not v]
    if missing:
        print(f"FAILED: objects still absent: {missing}", file=sys.stderr)
        return 1
    print("OK: bank-rail Agent.Node schema present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
