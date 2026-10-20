#!/usr/bin/env python3
"""Retire the duplicate FNB pairing row for account 62890547123.

Two active BankAccountPairings rows point at the same vault and differ only in
the BankName string. This deactivates the later one. Nothing is deleted and no
balance is read or written.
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

RUNBOOK_ID = "RB-FNB-DUPLICATE-PAIRING-RETIRE-001"
ACCOUNT_NUMBER = "62890547123"
VAULT_ID = "FIRNZAJJ_CORRIDOR"
KEEP_PAIRING_ID = "ID-20260619201421"
RETIRE_PAIRING_ID = "ID-20260619213418"


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def connect_db(raw: str):
    if "=" not in raw:
        fail("SQL connection string is not in ADO/ODBC key=value form")
    return _sql_connect(raw)


# T-SQL has no regexp_replace; strip the separators banks commonly embed in
# account numbers so digit-equivalent values still match.
_DIGIT_STRIP = (
    "REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE("
    "COALESCE({col}, ''), ' ', ''), '-', ''), '/', ''), '.', ''), '(', ''), ')', '')"
)


def _digits_only(col: str) -> str:
    return _DIGIT_STRIP.format(col=col)


def main() -> None:
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "RETIRE_DUPLICATE_FNB_BANK_ACCOUNT_PAIRING",
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected.items()):
        fail("executionIntentObject mismatch")
    if parameters.get("execute") is not True:
        print(json.dumps({"status": "DRY_RUN", "runbookId": RUNBOOK_ID}))
        return

    supplied = {
        "accountNumber": ACCOUNT_NUMBER,
        "vaultId": VAULT_ID,
        "keepPairingId": KEEP_PAIRING_ID,
        "retirePairingId": RETIRE_PAIRING_ID,
    }
    for key, expected_value in supplied.items():
        if parameters.get(key) != expected_value:
            fail(f"{key} must equal the fixed approved value")

    raw_connection = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not raw_connection:
        fail("KORENET_SQL_CONNECTION_STRING is not configured")

    now = datetime.now(timezone.utc)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    with connect_db(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute('SELECT TOP (0) * FROM dbo."BankAccountPairings" WITH (TABLOCKX, HOLDLOCK)')
            cursor.execute(
                'SELECT "Id", "VaultId", "IsActive" FROM dbo."BankAccountPairings" '
                'WHERE ' + _digits_only('"AccountNumber"') + ' = ? '
                'ORDER BY "Id"',
                (ACCOUNT_NUMBER,),
            )
            rows = cursor.fetchall()
            if len(rows) != 2:
                fail(f"expected exactly 2 pairing rows for the account, found {len(rows)}")
            if {row[0] for row in rows} != {KEEP_PAIRING_ID, RETIRE_PAIRING_ID}:
                fail("pairing ids do not match the pinned duplicate pair")
            # Divergent vaults would mean these are distinct pairings, not duplicates.
            if any(row[1] != VAULT_ID for row in rows):
                fail("rows do not share the pinned vault; they are not duplicates")
            if not all(row[2] for row in rows):
                fail("both rows must be active before one is retired")

            cursor.execute(
                'UPDATE dbo."BankAccountPairings" SET "IsActive" = 0, "LastModified" = ? '
                'WHERE "Id" = ?',
                (now.replace(tzinfo=None), RETIRE_PAIRING_ID),
            )
            if cursor.rowcount != 1:
                fail(f"expected to retire exactly 1 row, updated {cursor.rowcount}")

            cursor.execute(
                'SELECT "Id", "IsActive" FROM dbo."BankAccountPairings" WHERE "Id" IN (?, ?) ORDER BY "Id"',
                (KEEP_PAIRING_ID, RETIRE_PAIRING_ID),
            )
            state = dict(cursor.fetchall())
            if state.get(KEEP_PAIRING_ID) is not True:
                fail("kept pairing is not active after the update")
            if state.get(RETIRE_PAIRING_ID) is not False:
                fail("duplicate pairing was not retired")

            cursor.execute(
                'SELECT count(*) FROM dbo."BankAccountPairings" '
                'WHERE ' + _digits_only('"AccountNumber"') + ' = ? '
                'AND "IsActive" = 1',
                (ACCOUNT_NUMBER,),
            )
            remaining = cursor.fetchone()[0]
            if remaining != 1:
                fail(f"expected exactly 1 active pairing to remain, found {remaining}")
        connection.commit()

    print(json.dumps({
        "status": "COMPLETED",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "accountEnding": ACCOUNT_NUMBER[-4:],
        "keptPairingId": KEEP_PAIRING_ID,
        "retiredPairingId": RETIRE_PAIRING_ID,
        "rowsDeleted": 0,
        "activePairingsRemaining": 1,
        "movesMoney": False,
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()
