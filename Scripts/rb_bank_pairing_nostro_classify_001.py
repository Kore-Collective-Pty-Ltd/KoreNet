#!/usr/bin/env python3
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
import sys
from datetime import datetime, timezone

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

RUNBOOK_ID = "RB-BANK-PAIRING-NOSTRO-CLASSIFY-001"
REQUESTED_ACTION = "CLASSIFY_UNTYPED_NOSTRO_BANK_PAIRINGS"
TARGET_TYPE = "NOSTRO_ACCOUNT"


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def parse_connection_string(raw: str) -> dict[str, str]:
    values = {}
    for item in raw.split(";"):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key.strip().lower().replace(" ", "")] = value.strip()
    result = {
        "host": values.get("host") or values.get("server"),
        "port": values.get("port", "5432"),
        "dbname": values.get("database"),
        "user": values.get("username") or values.get("userid") or values.get("user"),
        "password": values.get("password"),
        "sslmode": "require",
    }
    parsed = {key: value for key, value in result.items() if value}
    if not all(parsed.get(key) for key in ("host", "dbname", "user")):
        fail("Npgsql connection string is missing host, database, or user")
    return parsed


def connect_postgres(raw: str):
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return _sql_connect(raw)
    return _sql_connect(**parse_connection_string(raw))


UNTYPED_NOSTRO = (
    'NULLIF(TRIM(COALESCE("CollateralAccountType", \'\')), \'\') IS NULL '
    'AND "IsNostroAccount"'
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

    raw_connection = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not raw_connection:
        fail("KORENET_SQL_CONNECTION_STRING is not configured")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")

    with connect_postgres(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(
                'LOCK TABLE dbo."BankAccountPairings" IN SHARE ROW EXCLUSIVE MODE'
            )
            cursor.execute(
                f'SELECT count(*) FROM public."BankAccountPairings" WHERE {UNTYPED_NOSTRO}'
            )
            actual = cursor.fetchone()[0]
            if actual != expected_count:
                fail(
                    f"expectedRowCount {expected_count} does not match the "
                    f"{actual} rows currently eligible; re-measure before approving"
                )

            cursor.execute(
                'SELECT count(*) FROM dbo."BankAccountPairings" '
                "WHERE NULLIF(TRIM(COALESCE(\"CollateralAccountType\", '')), '') IS NOT NULL"
            )
            typed_before = cursor.fetchone()[0]

            if parameters.get("execute") is not True:
                cursor.execute(
                    f'SELECT count(*) FROM public."BankAccountPairings" '
                    f"WHERE NULLIF(TRIM(COALESCE(\"CollateralAccountType\", '')), '') IS NULL"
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
                f'UPDATE public."BankAccountPairings" '
                f'SET "CollateralAccountType" = %s, "LastModified" = %s '
                f"WHERE {UNTYPED_NOSTRO}",
                (TARGET_TYPE, now),
            )
            updated = cursor.rowcount
            if updated != expected_count:
                fail(f"update affected {updated} rows, expected {expected_count}")

            cursor.execute(
                f'SELECT count(*) FROM public."BankAccountPairings" WHERE {UNTYPED_NOSTRO}'
            )
            if cursor.fetchone()[0] != 0:
                fail("eligible rows remain untyped after the update")

            # A pairing that already carried a type must not have been rewritten.
            cursor.execute(
                'SELECT count(*) FROM dbo."BankAccountPairings" '
                "WHERE NULLIF(TRIM(COALESCE(\"CollateralAccountType\", '')), '') IS NOT NULL"
            )
            typed_after = cursor.fetchone()[0]
            if typed_after != typed_before + expected_count:
                fail("typed-row count moved by more than the eligible set")

            cursor.execute(
                'SELECT count(*) FROM dbo."BankAccountPairings" '
                'WHERE "CollateralAccountType" = ? AND NOT "IsNostroAccount"',
                (TARGET_TYPE,),
            )
            if cursor.fetchone()[0] != 0:
                fail("a non-nostro pairing carries the nostro type; aborting")

            cursor.execute(
                'SELECT count(*) FROM dbo."BankAccountPairings" '
                "WHERE NULLIF(TRIM(COALESCE(\"CollateralAccountType\", '')), '') IS NULL"
            )
            remaining = cursor.fetchone()[0]
        connection.commit()

    print(
        json.dumps(
            {
                "status": "COMPLETED",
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
