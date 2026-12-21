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
import sys
from datetime import datetime, timezone

import psycopg2
from korenet_infrastructure.gates.autonomy_latch import require_autonomy

RUNBOOK_ID = "RB-FNB-DUPLICATE-PAIRING-RETIRE-001"
ACCOUNT_NUMBER = "62890547123"
VAULT_ID = "FIRNZAJJ_CORRIDOR"
KEEP_PAIRING_ID = "ID-20260619201421"
RETIRE_PAIRING_ID = "ID-20260619213418"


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
        return psycopg2.connect(raw)
    return psycopg2.connect(**parse_connection_string(raw))


def main() -> None:
    require_autonomy(cursor, 'rb_fnb_duplicate_pairing_retire_001')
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

    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("KORENET_PG_CONNECTION_STRING is not configured")

    now = datetime.now(timezone.utc)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    with connect_postgres(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(
                'LOCK TABLE public."BankAccountPairings" IN SHARE ROW EXCLUSIVE MODE'
            )
            cursor.execute(
                'SELECT "Id", "VaultId", "IsActive" FROM public."BankAccountPairings" '
                "WHERE regexp_replace(COALESCE(\"AccountNumber\", ''), '\\D', '', 'g') = %s "
                'ORDER BY "Id"',
                (ACCOUNT_NUMBER,),
            )
            rows = cursor.fetchall()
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
                'UPDATE public."BankAccountPairings" SET "IsActive" = false, "LastModified" = %s '
                'WHERE "Id" = %s',
                (now.replace(tzinfo=None), RETIRE_PAIRING_ID),
            )
            if cursor.rowcount != 1:
                fail(f"expected to retire exactly 1 row, updated {cursor.rowcount}")

            cursor.execute(
                'SELECT "Id", "IsActive" FROM public."BankAccountPairings" WHERE "Id" = ANY(%s) ORDER BY "Id"',
                ([KEEP_PAIRING_ID, RETIRE_PAIRING_ID],),
            )
            state = dict(cursor.fetchall())
            if state.get(KEEP_PAIRING_ID) is not True:
                fail("kept pairing is not active after the update")
            if state.get(RETIRE_PAIRING_ID) is not False:
                fail("duplicate pairing was not retired")

            cursor.execute(
                'SELECT count(*) FROM public."BankAccountPairings" '
                "WHERE regexp_replace(COALESCE(\"AccountNumber\", ''), '\\D', '', 'g') = %s "
                'AND "IsActive" = true',
                (ACCOUNT_NUMBER,),
            )
            remaining = cursor.fetchone()[0]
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
