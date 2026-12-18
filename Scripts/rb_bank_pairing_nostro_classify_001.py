#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Classify untyped nostro pairings in the consolidated bank ledger.

`CollateralAccountType` is null on 97 of 100 pairings, so the consolidated view
can enumerate accounts but cannot roll them up by position type. This types the
subset that can be derived from evidence already on the row: a pairing whose
`IsNostroAccount` flag is true is a nostro position by definition.

Deliberately narrow. It does not infer a type from `linked_bank_accounts.role`,
because pairings carrying `AccountNumber = 'PENDING-ASSIGNMENT'` normalise to
zero digits and cross-join every zero-digit link row, which manufactures a false
multi-role match. Rows that cannot be derived are left untyped and reported.
"""
import json
import os
import re
import sys
from contextlib import closing
from datetime import datetime, timezone

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string as _sql_connstr_opt  # noqa: E402

RUNBOOK_ID = "RB-BANK-PAIRING-NOSTRO-CLASSIFY-001"
REQUESTED_ACTION = "CLASSIFY_UNTYPED_NOSTRO_BANK_PAIRINGS"
TARGET_TYPE = "NOSTRO_ACCOUNT"

# Azure SQL (PostgreSQL is retired). The catalogue is pinned so a connection
# string naming any other database cannot silently redirect the write.
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
DATABASE = "KoreNetProd"

# LOCK TABLE ... IN SHARE ROW EXCLUSIVE MODE equivalent: an exclusive table lock
# held to the end of the transaction blocks every concurrent writer (and every
# other runbook taking this lock). Row-versioned readers are not blocked.
LOCK_STATEMENT = (
    "SELECT COUNT_BIG(*) FROM fabric.[BankAccountPairings] WITH (TABLOCKX, HOLDLOCK)"
)


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def resolve_connection_string() -> str:
    """Resolve the Azure SQL connection string, fail closed. Never printed."""
    raw = _sql_connstr_opt(SQL_ENV_VAR)
    if not raw:
        fail(f"{SQL_ENV_VAR} is not configured")
    if re.match(r"(?i)^\s*postgres(ql)?://", raw):
        fail(
            "connection string is not an Azure SQL connection string; PostgreSQL is retired"
        )
    return raw


def connect_sql(raw: str):
    """Open a transactional (autocommit off) Azure SQL connection."""
    return _sql_connect(raw, autocommit=False, timeout=30, database=DATABASE)


# A NULL bit is not true, exactly as a NULL boolean was not true in PostgreSQL.
UNTYPED_NOSTRO = (
    "NULLIF(TRIM(COALESCE([CollateralAccountType], N'')), N'') IS NULL "
    "AND [IsNostroAccount] = 1"
)


def main() -> None:
    if os.environ.get("RUNBOOK_DISABLE_BANK_PAIRING_NOSTRO_CLASSIFY") == "true":
        fail("runbook is disabled by RUNBOOK_DISABLE_BANK_PAIRING_NOSTRO_CLASSIFY")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected_intent.items()):
        fail("executionIntentObject mismatch")

    expected_count = parameters.get("expectedRowCount")
    if not isinstance(expected_count, int) or expected_count < 1:
        fail("expectedRowCount must be a positive integer")

    raw_connection = resolve_connection_string()

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")

    # closing() releases the connection; the inner ``with connection`` commits on
    # a clean exit and rolls back on any exception, including fail()'s SystemExit.
    with closing(connect_sql(raw_connection)) as connection, connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(LOCK_STATEMENT)
            cursor.fetchone()
            cursor.execute(
                f"SELECT COUNT(*) FROM fabric.[BankAccountPairings] WHERE {UNTYPED_NOSTRO}"
            )
            actual = cursor.fetchone()[0]
            if actual != expected_count:
                fail(
                    f"expectedRowCount {expected_count} does not match the "
                    f"{actual} rows currently eligible; re-measure before approving"
                )

            cursor.execute(
                "SELECT COUNT(*) FROM fabric.[BankAccountPairings] "
                "WHERE NULLIF(TRIM(COALESCE([CollateralAccountType], N'')), N'') IS NOT NULL"
            )
            typed_before = cursor.fetchone()[0]

            if parameters.get("execute") is not True:
                cursor.execute(
                    f"SELECT COUNT(*) FROM fabric.[BankAccountPairings] "
                    f"WHERE NULLIF(TRIM(COALESCE([CollateralAccountType], N'')), N'') IS NULL"
                )
                untyped_total = cursor.fetchone()[0]
                connection.rollback()
                print(
                    json.dumps(
                        {
                            "status": "DRY_RUN",
                            "runbookId": RUNBOOK_ID,
                            "eligibleRows": actual,
                            "targetType": TARGET_TYPE,
                            "untypedTotalBefore": untyped_total,
                            "remainingUntypedAfter": untyped_total - actual,
                        },
                        separators=(",", ":"),
                    )
                )
                return

            cursor.execute(
                f"UPDATE fabric.[BankAccountPairings] "
                f"SET [CollateralAccountType] = ?, [LastModified] = ? "
                f"WHERE {UNTYPED_NOSTRO}",
                (TARGET_TYPE, now),
            )
            updated = cursor.rowcount
            if updated != expected_count:
                fail(f"update affected {updated} rows, expected {expected_count}")

            cursor.execute(
                f"SELECT COUNT(*) FROM fabric.[BankAccountPairings] WHERE {UNTYPED_NOSTRO}"
            )
            if cursor.fetchone()[0] != 0:
                fail("eligible rows remain untyped after the update")

            # A pairing that already carried a type must not have been rewritten.
            cursor.execute(
                "SELECT COUNT(*) FROM fabric.[BankAccountPairings] "
                "WHERE NULLIF(TRIM(COALESCE([CollateralAccountType], N'')), N'') IS NOT NULL"
            )
            typed_after = cursor.fetchone()[0]
            if typed_after != typed_before + expected_count:
                fail("typed-row count moved by more than the eligible set")

            cursor.execute(
                "SELECT COUNT(*) FROM fabric.[BankAccountPairings] "
                "WHERE [CollateralAccountType] COLLATE Latin1_General_100_BIN2 = ? "
                "AND [IsNostroAccount] = 0",
                (TARGET_TYPE,),
            )
            if cursor.fetchone()[0] != 0:
                fail("a non-nostro pairing carries the nostro type; aborting")

            cursor.execute(
                "SELECT COUNT(*) FROM fabric.[BankAccountPairings] "
                "WHERE NULLIF(TRIM(COALESCE([CollateralAccountType], N'')), N'') IS NULL"
            )
            remaining = cursor.fetchone()[0]
        connection.commit()

    print(
        json.dumps(
            {
                "status": "NOT_EVIDENCED",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "classified": expected_count,
                "targetType": TARGET_TYPE,
                "remainingUntyped": remaining,
                "movesMoney": False,
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
