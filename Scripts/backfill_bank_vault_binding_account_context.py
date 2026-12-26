#!/usr/bin/env python3
"""Backfill railsync.bank_vault_binding.account_context from the vault's bank pairing.

The binding records which ledger a vault is merged into but leaves account_context
empty, so a reader of the binding alone cannot name the account it covers. The value
is DERIVED from public."BankAccountPairings" -- never supplied by the caller -- so this
can only restate an account the bank already issued, never mint one.

Dry-run by default. Writing requires --apply and the confirmation phrase.

  python Scripts/backfill_bank_vault_binding_account_context.py
  python Scripts/backfill_bank_vault_binding_account_context.py --apply \
      --confirm "BACKFILL BINDING ACCOUNT CONTEXT"
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import uuid
from typing import Any, Dict, List

CONFIRMATION = "BACKFILL BINDING ACCOUNT CONTEXT"
DATABASE = "korenet_fabric"

# bank_id on the binding -> the SWIFT code its pairing must carry.
EXPECTED_SWIFT = {"FNB": "FIRNZAJJ"}

CANDIDATES = """
SELECT b.binding_id,
       b.bank_id,
       b.vault_id,
       b.account_context,
       b.currency,
       b.environment,
       b.revoked_at,
       p."Id"            AS pairing_id,
       p."AccountNumber" AS account_number,
       p."SwiftCode"     AS swift_code,
       p."IsActive"      AS pairing_active
FROM railsync.bank_vault_binding b
LEFT JOIN dbo."BankAccountPairings" p ON p."VaultId" = b.vault_id
WHERE b.revoked_at IS NULL
ORDER BY b.granted_at
"""

UPDATE = """
UPDATE railsync.bank_vault_binding
SET account_context = %(account)s
WHERE binding_id = %(binding)s
  AND account_context IS NULL
  AND revoked_at IS NULL
"""


def connection_string(database: str) -> str:
    """Read the connection string from the cluster secret. The value is never printed."""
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
            "jsonpath={.data.SQL_CONNECTION_STRING}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{database}\\2", conn, count=1)


def classify(row: Dict[str, Any]) -> tuple[str, str]:
    """Decide what to do with one binding, and why."""
    if row["account_number"] is None:
        return "SKIP", "no BankAccountPairings row for this vault"
    if not row["pairing_active"]:
        return "SKIP", f"pairing {row['pairing_id']} is not active"
    expected = EXPECTED_SWIFT.get(row["bank_id"])
    if expected and row["swift_code"] != expected:
        return (
            "SKIP",
            f"pairing SWIFT {row['swift_code']!r} != expected {expected!r} for {row['bank_id']}",
        )
    if row["account_context"] == row["account_number"]:
        return "ALREADY", "account_context already matches the pairing"
    if row["account_context"] is not None:
        return "CONFLICT", (
            f"account_context {row['account_context']!r} disagrees with pairing "
            f"{row['account_number']!r}; refusing to overwrite"
        )
    return "BACKFILL", f"derive from {row['pairing_id']}"


def load(cur) -> List[Dict[str, Any]]:
    cur.execute(CANDIDATES)
    cols = [d.name for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="write the derived values")
    parser.add_argument(
        "--confirm", default="", help=f"must be {CONFIRMATION!r} with --apply"
    )
    args = parser.parse_args()

    correlation_id = str(uuid.uuid4())
    if args.apply and args.confirm != CONFIRMATION:
        print(
            json.dumps(
                {
                    "status": "REFUSED",
                    "correlationId": correlation_id,
                    "reason": f"--apply requires --confirm {CONFIRMATION!r}",
                }
            )
        )
        return 2

    try:
        import psycopg
    except ImportError:
        print(
            json.dumps(
                {
                    "status": "FAILED",
                    "correlationId": correlation_id,
                    "error": "psycopg is required for the database write path",
                }
            )
        )
        return 2

    with psycopg.connect(connection_string(DATABASE)) as conn:
        with conn.cursor() as cur:
            rows = load(cur)
            plan = [(row, *classify(row)) for row in rows]

            for row, action, reason in plan:
                print(
                    json.dumps(
                        {
                            "correlationId": correlation_id,
                            "bindingId": str(row["binding_id"]),
                            "bankId": row["bank_id"],
                            "vaultId": row["vault_id"],
                            "action": action,
                            "accountContextBefore": row["account_context"],
                            "accountContextDerived": (
                                row["account_number"] if action == "BACKFILL" else None
                            ),
                            "reason": reason,
                        }
                    )
                )

            if any(action == "CONFLICT" for _, action, _ in plan):
                print(
                    json.dumps(
                        {
                            "status": "REFUSED",
                            "correlationId": correlation_id,
                            "reason": "a binding disagrees with its pairing",
                        }
                    )
                )
                conn.rollback()
                return 3

            targets = [row for row, action, _ in plan if action == "BACKFILL"]
            if not args.apply:
                print(
                    json.dumps(
                        {
                            "status": "DRY_RUN",
                            "correlationId": correlation_id,
                            "wouldUpdate": len(targets),
                        }
                    )
                )
                conn.rollback()
                return 0

            updated = 0
            for row in targets:
                cur.execute(
                    UPDATE,
                    {"account": row["account_number"], "binding": row["binding_id"]},
                )
                if cur.rowcount != 1:
                    conn.rollback()
                    print(
                        json.dumps(
                            {
                                "status": "FAILED",
                                "correlationId": correlation_id,
                                "reason": f"binding {row['binding_id']} changed under us",
                            }
                        )
                    )
                    return 4
                updated += cur.rowcount

            # Re-read inside the same transaction so the committed state is the verified state.
            for row, action, _ in [(r, a, x) for r, a, x in plan if a == "BACKFILL"]:
                cur.execute(
                    "SELECT account_context FROM railsync.bank_vault_binding WHERE binding_id = ?",
                    (row["binding_id"],),
                )
                if cur.fetchone()[0] != row["account_number"]:
                    conn.rollback()
                    print(
                        json.dumps(
                            {
                                "status": "FAILED",
                                "correlationId": correlation_id,
                                "reason": "post-write verification failed",
                            }
                        )
                    )
                    return 5

            conn.commit()
            print(
                json.dumps(
                    {
                        "status": "APPLIED",
                        "correlationId": correlation_id,
                        "updated": updated,
                    }
                )
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
