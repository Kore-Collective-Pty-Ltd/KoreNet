"""Apply the bank-rail Agent.Node migration to korenet_fabric.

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
import re
import subprocess
import sys
from pathlib import Path

import psycopg2

REPO_ROOT = Path(__file__).resolve().parents[1]
MIGRATION = (
    REPO_ROOT / "Fabric.Data" / "Migrations" / "20260914000001_AddBankRailAgentNode.sql"
)
DATABASE = "korenet_fabric"

OBJECTS = (
    "railsync.bank_agent_node",
    "railsync.bank_node_readiness",
    "railsync.bank_shadow_ledger",
    "railsync.bank_ledger_sync",
    "railsync.bank_reconciliation",
    "railsync.bank_vault_binding",
)


def connection_string() -> str:
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
            "korenet-copilot",
            "get",
            "secret",
            "mcp-postgres-db",
            "-o",
            "jsonpath={.data.POSTGRES_CONNECTION_STRING}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{DATABASE}\\2", conn, count=1)


def inventory(cur) -> dict:
    out = {}
    for obj in OBJECTS:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", (obj,))
        out[obj] = bool(cur.fetchone()[0])
    cur.execute(
        "SELECT indexname FROM pg_indexes WHERE schemaname='railsync' "
        "AND indexname='bank_ledger_sync_single_posting_uq'"
    )
    out["index:bank_ledger_sync_single_posting_uq"] = cur.fetchone() is not None
    cur.execute(
        "SELECT tgname FROM pg_trigger WHERE tgname IN "
        "('bank_shadow_ledger_no_delete','bank_shadow_ledger_immutable_observation')"
    )
    out["triggers"] = sorted(r[0] for r in cur.fetchall())
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not (args.apply or args.check):
        parser.error("specify --check or --apply")

    conn_string = connection_string()

    with psycopg2.connect(conn_string) as conn, conn.cursor() as cur:
        before = inventory(cur)
    print("BEFORE:", json.dumps(before, indent=2))

    if args.check:
        return 0

    sql = MIGRATION.read_text(encoding="utf-8")
    with psycopg2.connect(conn_string) as conn, conn.cursor() as cur:
        cur.execute(sql)
        conn.commit()

    with psycopg2.connect(conn_string) as conn, conn.cursor() as cur:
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
