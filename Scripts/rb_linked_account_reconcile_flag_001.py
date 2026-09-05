#!/usr/bin/env python3
"""RB-LINKED-ACCOUNT-RECONCILE-FLAG-001.

Sets is_reconciled on linked_bank_accounts rows that are contradicted by their
own nostro evidence.

A link only qualifies when a nostro record matches it on account number, SWIFT
code and currency, is itself reconciled, and reports the same balance to the
cent. Anything short of that is left alone and reported: an unreconciled link
with no matching evidence is correctly unreconciled, not a defect.

The vault identifiers on the two rows are deliberately NOT compared. A link and
its nostro may sit under different vaults, and forcing them together would be a
topology change, not a reconciliation.

Touches no balance and no settlement value.
"""

import json
import os
import sys
from datetime import datetime, timezone

import psycopg2

RUNBOOK_ID = "RB-LINKED-ACCOUNT-RECONCILE-FLAG-001"
REQUESTED_ACTION = "RECONCILE_LINKED_ACCOUNTS_WITH_NOSTRO_EVIDENCE"

# Match on identity, require the nostro to be reconciled, and require the
# balances to agree exactly. Vault identifiers are not part of the match.
CANDIDATE_SQL = """
SELECT l.id AS link_id,
       l.account_number,
       l.swift_code,
       l.currency,
       l.available_balance,
       n.nostro_account_id,
       n.current_balance,
       n.last_reconciliation_date
FROM public.linked_bank_accounts l
JOIN public.nostro_accounts n
  ON regexp_replace(COALESCE(n.account_number, ''), '\\D', '', 'g')
   = regexp_replace(COALESCE(l.account_number, ''), '\\D', '', 'g')
 AND upper(COALESCE(n.swift_code, '')) = upper(COALESCE(l.swift_code, ''))
 AND upper(COALESCE(n.currency, ''))   = upper(COALESCE(l.currency, ''))
WHERE l.is_reconciled = false
  AND n.is_reconciled = true
  AND l.available_balance = n.current_balance
ORDER BY l.id
"""


def fail(message, **extra):
    payload = {"status": "FAILED", "runbookId": RUNBOOK_ID, "error": message}
    payload.update(extra)
    print(json.dumps(payload, default=str), file=sys.stderr)
    raise SystemExit(2)


def parse_connection_string(raw):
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
    parsed = {k: v for k, v in result.items() if v}
    if not all(parsed.get(k) for k in ("host", "dbname", "user")):
        fail("Npgsql connection string is missing host, database, or user")
    return parsed


def connect_postgres(raw):
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return psycopg2.connect(raw)
    return psycopg2.connect(**parse_connection_string(raw))


def describe(rows):
    return [{
        "linkId": r[0], "accountNumber": r[1], "swiftCode": r[2],
        "currency": r[3], "linkBalance": str(r[4]),
        "nostroAccountId": r[5], "nostroBalance": str(r[6]),
        "nostroReconciledAt": r[7],
    } for r in rows]


def main():
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected_intent.items()):
        fail("executionIntentObject mismatch")

    expected_rows = parameters.get("expectedRowCount")
    if not isinstance(expected_rows, int):
        fail("expectedRowCount is required and must be an integer")

    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("KORENET_PG_CONNECTION_STRING is not configured")

    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    now = datetime.now(timezone.utc)

    with connect_postgres(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(
                "LOCK TABLE public.linked_bank_accounts IN SHARE ROW EXCLUSIVE MODE"
            )
            cursor.execute(CANDIDATE_SQL)
            candidates = cursor.fetchall()

            cursor.execute(
                "SELECT count(*) FROM public.linked_bank_accounts"
                " WHERE is_reconciled = false"
            )
            unreconciled_before = cursor.fetchone()[0]

            # An approval reviewed against N rows must never apply to a different N.
            if len(candidates) != expected_rows:
                connection.rollback()
                fail(f"expectedRowCount {expected_rows} does not match the "
                     f"{len(candidates)} rows currently eligible",
                     candidates=describe(candidates))

            summary = {
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "eligibleRows": len(candidates),
                "unreconciledBefore": unreconciled_before,
                "remainingUnreconciledAfter": unreconciled_before - len(candidates),
                "candidates": describe(candidates),
            }

            if parameters.get("execute") is not True:
                connection.rollback()
                print(json.dumps({"status": "DRY_RUN", **summary}, default=str))
                return

            link_ids = [row[0] for row in candidates]
            cursor.execute(
                "UPDATE public.linked_bank_accounts"
                " SET is_reconciled = true"
                " WHERE id = ANY(%s) AND is_reconciled = false",
                (link_ids,),
            )
            if cursor.rowcount != len(link_ids):
                connection.rollback()
                fail(f"expected to update {len(link_ids)} rows, "
                     f"updated {cursor.rowcount}")

            cursor.execute(
                "SELECT count(*) FROM public.linked_bank_accounts"
                " WHERE id = ANY(%s) AND is_reconciled = false",
                (link_ids,),
            )
            if cursor.fetchone()[0] != 0:
                connection.rollback()
                fail("eligible rows are still unreconciled after the write")

            connection.commit()

    print(json.dumps({
        "eventType": "linked.account.reconciled",
        "timestampUtc": now.isoformat(),
        "causationId": correlation_id,
        "status": "COMPLETED",
        **summary,
    }, default=str))


if __name__ == "__main__":
    main()
