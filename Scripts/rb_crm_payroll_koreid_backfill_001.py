#!/usr/bin/env python3
"""Backfill crm_payroll_employees.kore_id from already-issued KoreIDs.

Payroll carries no link to the 294 issued identities, so KoreBank activation has
to resolve identity out of band. This copies the KoreID that was already issued
for an employee's exact email onto their payroll row.

It never mints an identity. Issuance is a separate governed act, and an employee
with no ACTIVE allocation record keeps an empty kore_id and is reported. Matching
is by email only: names are not unique in the roster, and a near-match would
attach one employee's sovereign identity to another employee's salary record.
"""
import csv
import hashlib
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

RUNBOOK_ID = "RB-CRM-PAYROLL-KOREID-BACKFILL-001"
REQUESTED_ACTION = "BACKFILL_CRM_PAYROLL_KOREID"
TABLE = "public.crm_payroll_employees"
EMPTY_KORE_ID = "NULLIF(TRIM(COALESCE(kore_id, '')), '') IS NULL"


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


def load_mapping(path: str, expected_sha256: str) -> dict[str, str]:
    """Read the allocation export, binding it to the reviewed SHA-256."""
    try:
        payload = open(path, "rb").read()
    except OSError as error:
        fail(f"KoreID allocation export unreadable: {type(error).__name__}")
    actual = hashlib.sha256(payload).hexdigest()
    if actual != expected_sha256:
        fail("KoreID allocation export does not match the approved mappingSha256")

    mapping: dict[str, str] = {}
    reader = csv.DictReader(payload.decode("utf-8-sig").splitlines())
    for row in reader:
        email = (row.get("email") or "").strip().lower()
        kore_id = (row.get("kore_id") or "").strip()
        status = (row.get("status") or "").strip().upper()
        if not email or not kore_id or status != "ACTIVE":
            continue
        if email in mapping and mapping[email] != kore_id:
            fail(f"allocation export maps one email to two KoreIDs: {email}")
        mapping[email] = kore_id
    if not mapping:
        fail("allocation export contains no ACTIVE KoreID rows")
    return mapping


def main() -> None:
    if os.environ.get("RUNBOOK_DISABLE_CRM_PAYROLL_KOREID_BACKFILL") == "true":
        fail("runbook is disabled by RUNBOOK_DISABLE_CRM_PAYROLL_KOREID_BACKFILL")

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

    expected_sha256 = parameters.get("mappingSha256")
    if not isinstance(expected_sha256, str) or len(expected_sha256) != 64:
        fail("mappingSha256 must be a 64-character SHA-256 hex digest")

    mapping_path = os.environ.get("KOREID_ALLOCATION_PATH", "").strip()
    if not mapping_path:
        fail("KOREID_ALLOCATION_PATH is not configured")

    raw_connection = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not raw_connection:
        fail("KORENET_SQL_CONNECTION_STRING is not configured")

    mapping = load_mapping(mapping_path, expected_sha256)
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    with connect_postgres(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(f"LOCK TABLE {TABLE} IN SHARE ROW EXCLUSIVE MODE")

            # Only rows whose address maps to an issued identity and appears once.
            cursor.execute(
                f"""
                SELECT lower(btrim(email)) AS email, count(*) AS rows
                FROM {TABLE}
                WHERE email IS NOT NULL AND {EMPTY_KORE_ID}
                GROUP BY 1
                """
            )
            counts = {email: rows for email, rows in cursor.fetchall()}

            eligible = {
                email: kore_id
                for email, kore_id in mapping.items()
                if counts.get(email) == 1
            }
            ambiguous = sorted(
                email for email in mapping if counts.get(email, 0) > 1
            )
            if ambiguous:
                fail(
                    f"{len(ambiguous)} mapped email(s) appear on more than one "
                    "payroll row; resolve the duplicates before backfilling"
                )

            if len(eligible) != expected_count:
                fail(
                    f"expectedRowCount {expected_count} does not match the "
                    f"{len(eligible)} rows currently eligible; re-measure before approving"
                )

            cursor.execute(f"SELECT count(*) FROM {TABLE} WHERE NOT ({EMPTY_KORE_ID})")
            populated_before = cursor.fetchone()[0]

            if parameters.get("execute") is not True:
                connection.rollback()
                print(
                    json.dumps(
                        {
                            "status": "DRY_RUN",
                            "runbookId": RUNBOOK_ID,
                            "eligibleRows": len(eligible),
                            "populatedBefore": populated_before,
                            "unmappedRemaining": len(counts) - len(eligible),
                            "mintsIdentity": False,
                        },
                        separators=(",", ":"),
                    )
                )
                return

            updated = 0
            for email, kore_id in sorted(eligible.items()):
                cursor.execute(
                    f"""
                    UPDATE {TABLE}
                    SET kore_id = %s, updated_at = %s
                    WHERE lower(btrim(email)) = %s AND {EMPTY_KORE_ID}
                    """,
                    (kore_id, now, email),
                )
                updated += cursor.rowcount

            if updated != expected_count:
                fail(f"update affected {updated} rows, expected {expected_count}")

            cursor.execute(f"SELECT count(*) FROM {TABLE} WHERE NOT ({EMPTY_KORE_ID})")
            populated_after = cursor.fetchone()[0]
            if populated_after != populated_before + expected_count:
                fail("populated-row count moved by more than the eligible set")

            # Every written value must be the mapped identity for that address.
            cursor.execute(
                f"""
                SELECT lower(btrim(email)), kore_id
                FROM {TABLE}
                WHERE updated_at = %s AND NOT ({EMPTY_KORE_ID})
                """,
                (now,),
            )
            for email, kore_id in cursor.fetchall():
                if eligible.get(email) != kore_id:
                    fail(f"row for {email} does not carry its mapped KoreID")

            connection.commit()

    print(
        json.dumps(
            {
                "status": "SUCCESS",
                "runbookId": RUNBOOK_ID,
                "rowsBackfilled": updated,
                "populatedAfter": populated_after,
                "mintsIdentity": False,
                "correlationId": os.environ.get("KORENET_CORRELATION_ID", ""),
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
