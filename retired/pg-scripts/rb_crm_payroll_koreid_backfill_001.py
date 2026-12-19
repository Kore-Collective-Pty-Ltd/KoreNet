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
<<<<<<< origin/main
import sys
from datetime import datetime, timezone

import psycopg2

RUNBOOK_ID = "RB-CRM-PAYROLL-KOREID-BACKFILL-001"
REQUESTED_ACTION = "BACKFILL_CRM_PAYROLL_KOREID"
TABLE = "public.crm_payroll_employees"
EMPTY_KORE_ID = "NULLIF(TRIM(COALESCE(kore_id, '')), '') IS NULL"
=======
import re
import sys
from contextlib import closing
from datetime import datetime, timezone

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string as _sql_connstr_opt  # noqa: E402

RUNBOOK_ID = "RB-CRM-PAYROLL-KOREID-BACKFILL-001"
REQUESTED_ACTION = "BACKFILL_CRM_PAYROLL_KOREID"
# Azure SQL: the CRM payroll roster lives in the crm schema of KoreNetProd.
TABLE = "crm.crm_payroll_employees"
EMPTY_KORE_ID = "NULLIF(TRIM(COALESCE(kore_id, N'')), N'') IS NULL"
# PostgreSQL text comparison is case-sensitive; the Azure SQL default collation
# is not (and folds some distinct characters together). The address key is
# compared under a binary collation so matching stays exactly as strict.
EMAIL_KEY = "LOWER(TRIM(email)) COLLATE Latin1_General_100_BIN2"

# Azure SQL (PostgreSQL is retired). The catalogue is pinned so a connection
# string naming any other database cannot silently redirect the write.
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
DATABASE = "KoreNetProd"

# LOCK TABLE ... IN SHARE ROW EXCLUSIVE MODE equivalent: an exclusive table lock
# held to the end of the transaction blocks every concurrent writer (and every
# other runbook taking this lock). Row-versioned readers are not blocked.
LOCK_STATEMENT = f"SELECT COUNT_BIG(*) FROM {TABLE} WITH (TABLOCKX, HOLDLOCK)"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


<<<<<<< origin/main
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
=======
def resolve_connection_string() -> str:
    """Resolve the Azure SQL connection string, fail closed. Never printed."""
    raw = _sql_connstr_opt(SQL_ENV_VAR)
    if not raw:
        fail(f"{SQL_ENV_VAR} is not configured")
    if re.match(r"(?i)^\s*postgres(ql)?://", raw):
        fail("connection string is not an Azure SQL connection string; PostgreSQL is retired")
    return raw


def connect_sql(raw: str):
    """Open a transactional (autocommit off) Azure SQL connection."""
    return _sql_connect(raw, autocommit=False, timeout=30, database=DATABASE)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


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

<<<<<<< origin/main
    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("KORENET_PG_CONNECTION_STRING is not configured")
=======
    raw_connection = resolve_connection_string()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    mapping = load_mapping(mapping_path, expected_sha256)
    now = datetime.now(timezone.utc).replace(tzinfo=None)

<<<<<<< origin/main
    with connect_postgres(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(f"LOCK TABLE {TABLE} IN SHARE ROW EXCLUSIVE MODE")
=======
    # closing() releases the connection; the inner ``with connection`` commits on
    # a clean exit and rolls back on any exception, including fail()'s SystemExit.
    with closing(connect_sql(raw_connection)) as connection, connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(LOCK_STATEMENT)
            cursor.fetchone()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

            # Only rows whose address maps to an issued identity and appears once.
            cursor.execute(
                f"""
<<<<<<< origin/main
                SELECT lower(btrim(email)) AS email, count(*) AS rows
                FROM {TABLE}
                WHERE email IS NOT NULL AND {EMPTY_KORE_ID}
                GROUP BY 1
=======
                SELECT {EMAIL_KEY} AS email, COUNT(*) AS [rows]
                FROM {TABLE}
                WHERE email IS NOT NULL AND {EMPTY_KORE_ID}
                GROUP BY {EMAIL_KEY}
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                """
            )
            counts = {email: rows for email, rows in cursor.fetchall()}

            eligible = {
                email: kore_id
                for email, kore_id in mapping.items()
                if counts.get(email) == 1
            }
            ambiguous = sorted(email for email in mapping if counts.get(email, 0) > 1)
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

<<<<<<< origin/main
            cursor.execute(f"SELECT count(*) FROM {TABLE} WHERE NOT ({EMPTY_KORE_ID})")
=======
            cursor.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE NOT ({EMPTY_KORE_ID})")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
                    SET kore_id = %s, updated_at = %s
                    WHERE lower(btrim(email)) = %s AND {EMPTY_KORE_ID}
=======
                    SET kore_id = ?, updated_at = ?
                    WHERE {EMAIL_KEY} = ? AND {EMPTY_KORE_ID}
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                    """,
                    (kore_id, now, email),
                )
                updated += cursor.rowcount

            if updated != expected_count:
                fail(f"update affected {updated} rows, expected {expected_count}")

<<<<<<< origin/main
            cursor.execute(f"SELECT count(*) FROM {TABLE} WHERE NOT ({EMPTY_KORE_ID})")
=======
            cursor.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE NOT ({EMPTY_KORE_ID})")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            populated_after = cursor.fetchone()[0]
            if populated_after != populated_before + expected_count:
                fail("populated-row count moved by more than the eligible set")

            # Every written value must be the mapped identity for that address.
            cursor.execute(
                f"""
<<<<<<< origin/main
                SELECT lower(btrim(email)), kore_id
                FROM {TABLE}
                WHERE updated_at = %s AND NOT ({EMPTY_KORE_ID})
=======
                SELECT {EMAIL_KEY}, kore_id
                FROM {TABLE}
                WHERE updated_at = ? AND NOT ({EMPTY_KORE_ID})
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
