#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Retire the duplicate FNB pairing row for account 62890547123.

Two active BankAccountPairings rows point at the same vault and differ only in
the BankName string. This deactivates the later one. Nothing is deleted and no
balance is read or written.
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

RUNBOOK_ID = "RB-FNB-DUPLICATE-PAIRING-RETIRE-001"
ACCOUNT_NUMBER = "62890547123"
VAULT_ID = "FIRNZAJJ_CORRIDOR"
KEEP_PAIRING_ID = "ID-20260619201421"
RETIRE_PAIRING_ID = "ID-20260619213418"

# Azure SQL (PostgreSQL is retired). The catalogue is pinned so a connection
# string naming any other database cannot silently redirect the write.
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
DATABASE = "KoreNetProd"

# PostgreSQL text comparison is case-sensitive; the Azure SQL default collation
# is not. A binary collation keeps identifier matching exactly as strict.
_BIN = "COLLATE Latin1_General_100_BIN2"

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


def _digits(value) -> str:
    """regexp_replace(COALESCE(v, ''), '\\D', '', 'g') equivalent."""
    return re.sub(r"\D", "", value or "")


def _digits_like(number: str) -> str:
    """LIKE superset of every value whose digits equal ``number``; exact check in Python."""
    return "%" + "%".join(number) + "%"


def _account_rows(cursor) -> list[tuple]:
    """(Id, VaultId, IsActive) for every pairing whose digits equal ACCOUNT_NUMBER, by Id."""
    cursor.execute(
        "SELECT [Id], [VaultId], [IsActive], [AccountNumber] FROM fabric.[BankAccountPairings] "
        "WHERE [AccountNumber] LIKE ?",
        (_digits_like(ACCOUNT_NUMBER),),
    )
    return sorted(
        (row[0], row[1], row[2])
        for row in cursor.fetchall()
        if _digits(row[3]) == ACCOUNT_NUMBER
    )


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

    raw_connection = resolve_connection_string()

    now = datetime.now(timezone.utc)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    # closing() releases the connection; the inner ``with connection`` commits on
    # a clean exit and rolls back on any exception, including fail()'s SystemExit.
    with closing(connect_sql(raw_connection)) as connection, connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(LOCK_STATEMENT)
            cursor.fetchone()
            rows = _account_rows(cursor)
            if len(rows) != 2:
                fail(
                    f"expected exactly 2 pairing rows for the account, found {len(rows)}"
                )
            if {row[0] for row in rows} != {KEEP_PAIRING_ID, RETIRE_PAIRING_ID}:
                fail("pairing ids do not match the pinned duplicate pair")
            # Divergent vaults would mean these are distinct pairings, not duplicates.
            if any(row[1] != VAULT_ID for row in rows):
                fail("rows do not share the pinned vault; they are not duplicates")
            if not all(row[2] for row in rows):
                fail("both rows must be active before one is retired")

            cursor.execute(
                "UPDATE fabric.[BankAccountPairings] SET [IsActive] = 0, [LastModified] = ? "
                f"WHERE [Id] {_BIN} = ?",
                (now.replace(tzinfo=None), RETIRE_PAIRING_ID),
            )
            if cursor.rowcount != 1:
                fail(f"expected to retire exactly 1 row, updated {cursor.rowcount}")

            # One JSON array parameter replaces PostgreSQL's ``= ANY(text[])``.
            cursor.execute(
                "SELECT [Id], [IsActive] FROM fabric.[BankAccountPairings] "
                f"WHERE [Id] {_BIN} IN (SELECT [value] FROM OPENJSON(?)) ORDER BY [Id]",
                (json.dumps([KEEP_PAIRING_ID, RETIRE_PAIRING_ID]),),
            )
            state = {row[0]: row[1] for row in cursor.fetchall()}
            if state.get(KEEP_PAIRING_ID) is not True:
                fail("kept pairing is not active after the update")
            if state.get(RETIRE_PAIRING_ID) is not False:
                fail("duplicate pairing was not retired")

            remaining = sum(1 for row in _account_rows(cursor) if row[2] is True)
            if remaining != 1:
                fail(f"expected exactly 1 active pairing to remain, found {remaining}")
        connection.commit()

    print(
        json.dumps(
            {
                "status": "COMPLETED_LOCAL",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "accountEnding": ACCOUNT_NUMBER[-4:],
                "keptPairingId": KEEP_PAIRING_ID,
                "retiredPairingId": RETIRE_PAIRING_ID,
                "rowsDeleted": 0,
                "activePairingsRemaining": 1,
                "movesMoney": False,
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
