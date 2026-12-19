<<<<<<< origin/main
"""Prove the bank-rail integrity guards actually enforce, in a rolled-back transaction.

Asserting that a trigger exists is not the same as proving it fires. This
exercises each guard against the live schema and then ROLLS BACK, so no row,
sequence value or side effect persists in korenet_fabric.
=======
"""Prove the bank-rail integrity guards actually enforce, in rolled-back transactions.

Asserting that a trigger exists is not the same as proving it fires. This
exercises each guard against the live Azure SQL (KoreNetProd) schema and then
ROLLS BACK, so no row or side effect persists.

PostgreSQL is retired. On SQL Server an error raised inside a trigger aborts
the whole user transaction (XACT_ABORT is implicitly ON in triggers), so a
savepoint cannot survive a trigger probe. Each guard is therefore probed in
its own transaction: seed the guard-test shadow row, run the probe, roll back.
Errors are classified by SQL Server native error number, never by driver
exception class alone, so an unrelated failure (NOT NULL, FK, ...) can never
be mistaken for a guard rejecting the write — it propagates and the run fails.
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

  python Scripts/verify_bank_rail_guards.py
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
<<<<<<< origin/main
import uuid
from datetime import datetime, timezone

import psycopg2

DATABASE = "korenet_fabric"


def connection_string() -> str:
=======
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string  # noqa: E402

DATABASE = "KoreNetProd"

# SQL Server native error numbers.
UNIQUE_VIOLATION = frozenset({2601, 2627})  # unique index / UNIQUE constraint
CONSTRAINT_CONFLICT = 547  # CHECK *and* FOREIGN KEY; disambiguated by message
# THROW numbers of railsync.bank_shadow_ledger_no_delete /
# _immutable_observation (see Scripts/apply_bank_rail_migration.py).
APPEND_ONLY_RAISE = frozenset({51001, 51002})

_NATIVE = re.compile(r"\((\d{3,6})\)\s*(?:\(SQL\w+\)|;|$)")


def connection_string() -> str:
    """Resolve the Azure SQL connection string, fail-closed. Never printed.

    Env first (KORENET_SQL_CONNECTION_STRING et al. via _sql_env), then the
    cluster secret default/korenet-secrets key ``sql-connection-string``.
    """
    env_value = try_sql_connection_string()
    if env_value:
        return env_value
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
<<<<<<< origin/main
            "korenet-copilot",
            "get",
            "secret",
            "mcp-postgres-db",
            "-o",
            "jsonpath={.data.POSTGRES_CONNECTION_STRING}",
=======
            "default",
            "get",
            "secret",
            "korenet-secrets",
            "-o",
            "jsonpath={.data.sql-connection-string}",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
<<<<<<< origin/main
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{DATABASE}\\2", conn, count=1)
=======
    if not raw:
        raise RuntimeError(
            "FAIL-CLOSED: default/korenet-secrets has no sql-connection-string"
        )
    return base64.b64decode(raw).decode()


def _message(exc: BaseException) -> str:
    args = getattr(exc, "args", ())
    if len(args) >= 2 and isinstance(args[1], str):
        return args[1]
    return str(exc)


def native_errors(exc: BaseException) -> set[int]:
    """All SQL Server native error numbers carried by a pyodbc exception."""
    return {int(n) for n in _NATIVE.findall(_message(exc))}


def is_unique_violation(exc: BaseException) -> bool:
    return bool(native_errors(exc) & UNIQUE_VIOLATION)


def is_check_violation(exc: BaseException) -> bool:
    return CONSTRAINT_CONFLICT in native_errors(exc) and (
        "CHECK constraint" in _message(exc)
    )


def is_append_only_raise(exc: BaseException) -> bool:
    return bool(native_errors(exc) & APPEND_ONLY_RAISE)


def first_line(exc: BaseException) -> str:
    """Server message text without the ODBC driver prefix chain."""
    text = _message(exc).splitlines()[0]
    text = re.sub(r"^(?:\[[^\]]*\]\s*)+", "", text)
    return text[:80]
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


INSERT = """
INSERT INTO railsync.bank_shadow_ledger (
    shadow_id, idempotency_key, bank_id, environment, source_node_id,
    destination_node_id, bank_transaction_id, uetr, account_id, value_date,
    amount, currency, direction, event_timestamp, raw_payload_sha256,
    canonical_sha256, canonical_payload, correlation_id, schema_version
<<<<<<< origin/main
) VALUES (%s,%s,'FNB','development','guard-test','guard-test','GUARD-TXN',
    NULL,'GUARD','2026-01-01', 1.000000,'ZAR','CREDIT', now(),
    repeat('a',64), repeat('b',64), '{}'::jsonb, %s, '1.0.0')
=======
) VALUES (?,?,N'FNB',N'development',N'guard-test',N'guard-test',N'GUARD-TXN',
    NULL,N'GUARD','2026-01-01', 1.000000,N'ZAR',N'CREDIT', SYSUTCDATETIME(),
    REPLICATE(N'a',64), REPLICATE(N'b',64), N'{}', ?, N'1.0.0')
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
"""


def main() -> int:
    results = {}
<<<<<<< origin/main
    conn = psycopg2.connect(connection_string())
    conn.autocommit = False
=======
    conn = _sql_connect(connection_string(), autocommit=False, database=DATABASE)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    try:
        cur = conn.cursor()
        shadow_id = str(uuid.uuid4())
        key = f"guard-test-{uuid.uuid4()}"
        correlation = str(uuid.uuid4())

<<<<<<< origin/main
        cur.execute(INSERT, (shadow_id, key, correlation))
        results["insert"] = "accepted"

        # 1. Duplicate idempotency key must be rejected.
        cur.execute("SAVEPOINT s1")
        try:
            cur.execute(INSERT, (str(uuid.uuid4()), key, correlation))
            results["duplicateIdempotencyKey"] = "ACCEPTED - GUARD FAILED"
        except psycopg2.errors.UniqueViolation:
            results["duplicateIdempotencyKey"] = "rejected (unique constraint)"
        cur.execute("ROLLBACK TO SAVEPOINT s1")

        # 2. DELETE must be rejected.
        cur.execute("SAVEPOINT s2")
        try:
            cur.execute(
                "DELETE FROM railsync.bank_shadow_ledger WHERE shadow_id=%s",
                (shadow_id,),
            )
            results["delete"] = "ACCEPTED - GUARD FAILED"
        except psycopg2.errors.RaiseException as exc:
            results["delete"] = f"rejected ({str(exc).splitlines()[0][:80]})"
        cur.execute("ROLLBACK TO SAVEPOINT s2")

        # 3. Rewriting the amount must be rejected.
        cur.execute("SAVEPOINT s3")
        try:
            cur.execute(
                "UPDATE railsync.bank_shadow_ledger SET amount=999999 WHERE shadow_id=%s",
                (shadow_id,),
            )
            results["mutateAmount"] = "ACCEPTED - GUARD FAILED"
        except psycopg2.errors.RaiseException as exc:
            results["mutateAmount"] = f"rejected ({str(exc).splitlines()[0][:80]})"
        cur.execute("ROLLBACK TO SAVEPOINT s3")

        # 4. Advancing the derived projection column must be ALLOWED.
        cur.execute("SAVEPOINT s4")
        try:
            cur.execute(
                "UPDATE railsync.bank_shadow_ledger SET ledger_state='SYNCED' WHERE shadow_id=%s",
=======
        def seed() -> None:
            # Fresh transaction holding only the guard-test shadow row.
            conn.rollback()
            cur.execute(INSERT, (shadow_id, key, correlation))

        seed()
        results["insert"] = "accepted"

        # 1. Duplicate idempotency key must be rejected.
        seed()
        try:
            cur.execute(INSERT, (str(uuid.uuid4()), key, correlation))
            results["duplicateIdempotencyKey"] = "ACCEPTED - GUARD FAILED"
        except Exception as exc:  # noqa: BLE001
            if not is_unique_violation(exc):
                raise
            results["duplicateIdempotencyKey"] = "rejected (unique constraint)"
        conn.rollback()

        # 2. DELETE must be rejected.
        seed()
        try:
            cur.execute(
                "DELETE FROM railsync.bank_shadow_ledger WHERE shadow_id=?",
                (shadow_id,),
            )
            results["delete"] = "ACCEPTED - GUARD FAILED"
        except Exception as exc:  # noqa: BLE001
            if not is_append_only_raise(exc):
                raise
            results["delete"] = f"rejected ({first_line(exc)})"
        conn.rollback()

        # 3. Rewriting the amount must be rejected.
        seed()
        try:
            cur.execute(
                "UPDATE railsync.bank_shadow_ledger SET amount=999999 WHERE shadow_id=?",
                (shadow_id,),
            )
            results["mutateAmount"] = "ACCEPTED - GUARD FAILED"
        except Exception as exc:  # noqa: BLE001
            if not is_append_only_raise(exc):
                raise
            results["mutateAmount"] = f"rejected ({first_line(exc)})"
        conn.rollback()

        # 4. Advancing the derived projection column must be ALLOWED.
        seed()
        try:
            cur.execute(
                "UPDATE railsync.bank_shadow_ledger SET ledger_state=N'SYNCED' "
                "WHERE shadow_id=?",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                (shadow_id,),
            )
            results["advanceLedgerState"] = "allowed (derived projection)"
        except Exception as exc:  # noqa: BLE001
            results["advanceLedgerState"] = f"REJECTED - TOO STRICT: {exc}"
<<<<<<< origin/main
        cur.execute("ROLLBACK TO SAVEPOINT s4")

        # 5. Two successful postings for one bank event must be rejected.
        cur.execute("SAVEPOINT s5")
=======
        conn.rollback()

        # 5. Two successful postings for one bank event must be rejected.
        seed()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        try:
            for attempt in (1, 2):
                cur.execute(
                    "INSERT INTO railsync.bank_ledger_sync (sync_id, shadow_id, "
                    "idempotency_key, bank_id, attempt, outcome, correlation_id) "
<<<<<<< origin/main
                    "VALUES (%s,%s,%s,'FNB',%s,'POSTED',%s)",
                    (str(uuid.uuid4()), shadow_id, key, attempt, correlation),
                )
            results["doublePosting"] = "ACCEPTED - GUARD FAILED"
        except psycopg2.errors.UniqueViolation:
            results["doublePosting"] = "rejected (single-posting unique index)"
        cur.execute("ROLLBACK TO SAVEPOINT s5")

        # 6. An unknown reconciliation verdict must be rejected.
        cur.execute("SAVEPOINT s6")
=======
                    "VALUES (?,?,?,N'FNB',?,N'POSTED',?)",
                    (str(uuid.uuid4()), shadow_id, key, attempt, correlation),
                )
            results["doublePosting"] = "ACCEPTED - GUARD FAILED"
        except Exception as exc:  # noqa: BLE001
            if not is_unique_violation(exc):
                raise
            results["doublePosting"] = "rejected (single-posting unique index)"
        conn.rollback()

        # 6. An unknown reconciliation verdict must be rejected.
        seed()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        try:
            cur.execute(
                "INSERT INTO railsync.bank_reconciliation (reconciliation_id, bank_id, "
                "environment, verdict, source_side, correlation_id) "
<<<<<<< origin/main
                "VALUES (%s,'FNB','development','FORCED_MATCH','{}'::jsonb,%s)",
                (str(uuid.uuid4()), correlation),
            )
            results["forcedVerdict"] = "ACCEPTED - GUARD FAILED"
        except psycopg2.errors.CheckViolation:
            results["forcedVerdict"] = "rejected (verdict check constraint)"
        cur.execute("ROLLBACK TO SAVEPOINT s6")

        # 7. An over-broad vault permission must be rejected.
        cur.execute("SAVEPOINT s7")
=======
                "VALUES (?,N'FNB',N'development',N'FORCED_MATCH',N'{}',?)",
                (str(uuid.uuid4()), correlation),
            )
            results["forcedVerdict"] = "ACCEPTED - GUARD FAILED"
        except Exception as exc:  # noqa: BLE001
            if not is_check_violation(exc):
                raise
            results["forcedVerdict"] = "rejected (verdict check constraint)"
        conn.rollback()

        # 7. An over-broad vault permission must be rejected.
        seed()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        try:
            cur.execute(
                "INSERT INTO railsync.bank_agent_node (node_id, bank_id, bank_name, "
                "node_side, environment, region, tenant_id, protocol, api_version) "
<<<<<<< origin/main
                "VALUES ('guard-node','FNB','x','KORENET','development','r',"
                "'c44685be-fd01-4433-a3b6-c46d3e11b82c','https','v1')"
=======
                "VALUES (N'guard-node',N'FNB',N'x',N'KORENET',N'development',N'r',"
                "'c44685be-fd01-4433-a3b6-c46d3e11b82c',N'https',N'v1')"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            )
            cur.execute(
                "INSERT INTO railsync.bank_vault_binding (binding_id, node_id, bank_id, "
                "vault_id, currency, environment, ledger_reference, shadow_reference, "
<<<<<<< origin/main
                "permissions) VALUES (%s,'guard-node','FNB','V','ZAR','development',"
                "'l','s', ARRAY['READ_LEDGER','ADMIN_EVERYTHING'])",
                (str(uuid.uuid4()),),
            )
            results["overbroadPermission"] = "ACCEPTED - GUARD FAILED"
        except psycopg2.errors.CheckViolation:
            results["overbroadPermission"] = "rejected (permission check constraint)"
        cur.execute("ROLLBACK TO SAVEPOINT s7")
=======
                "permissions) VALUES (?,N'guard-node',N'FNB',N'V',N'ZAR',"
                "N'development',N'l',N's', N'[\"READ_LEDGER\",\"ADMIN_EVERYTHING\"]')",
                (str(uuid.uuid4()),),
            )
            results["overbroadPermission"] = "ACCEPTED - GUARD FAILED"
        except Exception as exc:  # noqa: BLE001
            if not is_check_violation(exc):
                raise
            results["overbroadPermission"] = "rejected (permission check constraint)"
        conn.rollback()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    finally:
        conn.rollback()  # nothing from this run persists
        conn.close()

    print(json.dumps(results, indent=2))
    failed = [k for k, v in results.items() if "GUARD FAILED" in v or "TOO STRICT" in v]
    if failed:
        print(f"\nFAILED GUARDS: {failed}")
        return 1

    # Confirm the rollback really left nothing behind.
<<<<<<< origin/main
    with psycopg2.connect(connection_string()) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM railsync.bank_shadow_ledger")
        shadow_rows = cur.fetchone()[0]
        cur.execute(
            "SELECT count(*) FROM railsync.bank_agent_node WHERE node_id='guard-node'"
=======
    with (
        _sql_connect(connection_string(), autocommit=False, database=DATABASE) as conn,
        conn.cursor() as cur,
    ):
        cur.execute("SELECT COUNT(*) FROM railsync.bank_shadow_ledger")
        shadow_rows = cur.fetchone()[0]
        cur.execute(
            "SELECT COUNT(*) FROM railsync.bank_agent_node WHERE node_id=N'guard-node'"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
