"""Prove the bank-rail integrity guards actually enforce, in a rolled-back transaction.

Asserting that a trigger exists is not the same as proving it fires. This
exercises each guard against the live schema and then ROLLS BACK, so no row,
sequence value or side effect persists in korenet_fabric.

  python Scripts/verify_bank_rail_guards.py
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import uuid
from datetime import datetime, timezone

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

DATABASE = "korenet_fabric"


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
            "jsonpath={.data.SQL_CONNECTION_STRING}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{DATABASE}\\2", conn, count=1)


INSERT = """
INSERT INTO railsync.bank_shadow_ledger (
    shadow_id, idempotency_key, bank_id, environment, source_node_id,
    destination_node_id, bank_transaction_id, uetr, account_id, value_date,
    amount, currency, direction, event_timestamp, raw_payload_sha256,
    canonical_sha256, canonical_payload, correlation_id, schema_version
) VALUES (?,?,'FNB','development','guard-test','guard-test','GUARD-TXN',
    NULL,'GUARD','2026-01-01', 1.000000,'ZAR','CREDIT', SYSUTCDATETIME(),
    repeat('a',64), repeat('b',64), '{}', ?, '1.0.0')
"""


def main() -> int:
    results = {}
    conn = _sql_connect(connection_string())
    conn.autocommit = False
    try:
        cur = conn.cursor()
        shadow_id = str(uuid.uuid4())
        key = f"guard-test-{uuid.uuid4()}"
        correlation = str(uuid.uuid4())

        cur.execute(INSERT, (shadow_id, key, correlation))
        results["insert"] = "accepted"

        # 1. Duplicate idempotency key must be rejected.
        cur.execute("SAVEPOINT s1")
        try:
            cur.execute(INSERT, (str(uuid.uuid4()), key, correlation))
            results["duplicateIdempotencyKey"] = "ACCEPTED - GUARD FAILED"
        except _sql_errors.IntegrityError:
            results["duplicateIdempotencyKey"] = "rejected (unique constraint)"
        cur.execute("ROLLBACK TO SAVEPOINT s1")

        # 2. DELETE must be rejected.
        cur.execute("SAVEPOINT s2")
        try:
            cur.execute(
                "DELETE FROM railsync.bank_shadow_ledger WHERE shadow_id=?",
                (shadow_id,),
            )
            results["delete"] = "ACCEPTED - GUARD FAILED"
        except _sql_errors.ProgrammingError as exc:
            results["delete"] = f"rejected ({str(exc).splitlines()[0][:80]})"
        cur.execute("ROLLBACK TO SAVEPOINT s2")

        # 3. Rewriting the amount must be rejected.
        cur.execute("SAVEPOINT s3")
        try:
            cur.execute(
                "UPDATE railsync.bank_shadow_ledger SET amount=999999 WHERE shadow_id=?",
                (shadow_id,),
            )
            results["mutateAmount"] = "ACCEPTED - GUARD FAILED"
        except _sql_errors.ProgrammingError as exc:
            results["mutateAmount"] = f"rejected ({str(exc).splitlines()[0][:80]})"
        cur.execute("ROLLBACK TO SAVEPOINT s3")

        # 4. Advancing the derived projection column must be ALLOWED.
        cur.execute("SAVEPOINT s4")
        try:
            cur.execute(
                "UPDATE railsync.bank_shadow_ledger SET ledger_state='SYNCED' WHERE shadow_id=?",
                (shadow_id,),
            )
            results["advanceLedgerState"] = "allowed (derived projection)"
        except Exception as exc:  # noqa: BLE001
            results["advanceLedgerState"] = f"REJECTED - TOO STRICT: {exc}"
        cur.execute("ROLLBACK TO SAVEPOINT s4")

        # 5. Two successful postings for one bank event must be rejected.
        cur.execute("SAVEPOINT s5")
        try:
            for attempt in (1, 2):
                cur.execute(
                    "INSERT INTO railsync.bank_ledger_sync (sync_id, shadow_id, "
                    "idempotency_key, bank_id, attempt, outcome, correlation_id) "
                    "VALUES (?,?,?,'FNB',?,'POSTED',?)",
                    (str(uuid.uuid4()), shadow_id, key, attempt, correlation),
                )
            results["doublePosting"] = "ACCEPTED - GUARD FAILED"
        except _sql_errors.IntegrityError:
            results["doublePosting"] = "rejected (single-posting unique index)"
        cur.execute("ROLLBACK TO SAVEPOINT s5")

        # 6. An unknown reconciliation verdict must be rejected.
        cur.execute("SAVEPOINT s6")
        try:
            cur.execute(
                "INSERT INTO railsync.bank_reconciliation (reconciliation_id, bank_id, "
                "environment, verdict, source_side, correlation_id) "
                "VALUES (?,'FNB','development','FORCED_MATCH','{}',?)",
                (str(uuid.uuid4()), correlation),
            )
            results["forcedVerdict"] = "ACCEPTED - GUARD FAILED"
        except _sql_errors.IntegrityError:
            results["forcedVerdict"] = "rejected (verdict check constraint)"
        cur.execute("ROLLBACK TO SAVEPOINT s6")

        # 7. An over-broad vault permission must be rejected.
        cur.execute("SAVEPOINT s7")
        try:
            cur.execute(
                "INSERT INTO railsync.bank_agent_node (node_id, bank_id, bank_name, "
                "node_side, environment, region, tenant_id, protocol, api_version) "
                "VALUES ('guard-node','FNB','x','KORENET','development','r',"
                "'c44685be-fd01-4433-a3b6-c46d3e11b82c','https','v1')"
            )
            cur.execute(
                "INSERT INTO railsync.bank_vault_binding (binding_id, node_id, bank_id, "
                "vault_id, currency, environment, ledger_reference, shadow_reference, "
                "permissions) VALUES (?,'guard-node','FNB','V','ZAR','development',"
                "'l','s', ARRAY['READ_LEDGER','ADMIN_EVERYTHING'])",
                (str(uuid.uuid4()),),
            )
            results["overbroadPermission"] = "ACCEPTED - GUARD FAILED"
        except _sql_errors.IntegrityError:
            results["overbroadPermission"] = "rejected (permission check constraint)"
        cur.execute("ROLLBACK TO SAVEPOINT s7")

    finally:
        conn.rollback()  # nothing from this run persists
        conn.close()

    print(json.dumps(results, indent=2))
    failed = [k for k, v in results.items() if "GUARD FAILED" in v or "TOO STRICT" in v]
    if failed:
        print(f"\nFAILED GUARDS: {failed}")
        return 1

    # Confirm the rollback really left nothing behind.
    with _sql_connect(connection_string()) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM railsync.bank_shadow_ledger")
        shadow_rows = cur.fetchone()[0]
        cur.execute(
            "SELECT count(*) FROM railsync.bank_agent_node WHERE node_id='guard-node'"
        )
        leaked = cur.fetchone()[0]
    print(
        f"\nALL GUARDS ENFORCE. shadow_ledger rows after rollback: {shadow_rows}, "
        f"leaked test nodes: {leaked}"
    )
    print(f"verified at {datetime.now(timezone.utc).isoformat()}")
    return 0 if leaked == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
