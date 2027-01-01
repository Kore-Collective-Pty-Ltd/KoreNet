#!/usr/bin/env python3
"""Backfill crm_payroll_employees.kore_id from already-issued KoreIDs.

Copy an already-issued KoreID to the active payroll row that uniquely matches
the employee's email address.

It never mints an identity. Issuance is a separate governed act, and an employee
with no ACTIVE allocation record keeps an empty kore_id and is reported. The
approved mapping must also agree with the active registry claim for the
immutable employee ID. Never infer identity from a name or address alone.
"""
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter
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
# The locked snapshot preserves the raw address. Allocation matching and
# collision detection use one Unicode-aware normalization function; the guarded
# write uses the original address and row key, not the normalized match key.
RAW_EMAIL_KEY = "email COLLATE Latin1_General_100_BIN2"

# Azure SQL (PostgreSQL is retired). The catalogue is pinned so a connection
# string naming any other database cannot silently redirect the write.
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
DATABASE = "KoreNetProd"

# LOCK TABLE ... IN SHARE ROW EXCLUSIVE MODE equivalent: an exclusive table lock
# held to the end of the transaction blocks every concurrent writer (and every
# other runbook taking this lock). Row-versioned readers are not blocked.
LOCK_STATEMENT = f"SELECT COUNT_BIG(*) FROM {TABLE} WITH (TABLOCKX, HOLDLOCK)"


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


def normalize_email(email: str | None) -> str:
    """Use the same normalization for allocation and all payroll rows."""
    return (email or "").strip().lower()


def load_mapping(path: str, expected_sha256: str) -> dict[str, str]:
    """Read the allocation export, binding it to the reviewed SHA-256."""
    try:
        with open(path, "rb") as source:
            payload = source.read()
    except OSError as error:
        fail(f"KoreID allocation export unreadable: {type(error).__name__}")
    actual = hashlib.sha256(payload).hexdigest()
    if actual != expected_sha256:
        fail("KoreID allocation export does not match the approved mappingSha256")

    mapping: dict[str, str] = {}
    reader = csv.DictReader(payload.decode("utf-8-sig").splitlines())
    if sorted(reader.fieldnames or []) != ["email", "kore_id", "status"]:
        fail("allocation export must contain exactly email, kore_id and status")
    issued = set()
    for row in reader:
        if None in row or None in row.values():
            fail("invalid allocation CSV row")
        email = normalize_email(row.get("email"))
        kore_id = (row.get("kore_id") or "").strip()
        status = (row.get("status") or "").strip().upper()
        if status != "ACTIVE":
            continue
        if not email or not kore_id:
            fail("incomplete ACTIVE allocation")
        if email in mapping or kore_id.casefold() in issued:
            fail("duplicate ACTIVE email or KoreID in allocation export")
        issued.add(kore_id.casefold())
        mapping[email] = kore_id
    if not mapping:
        fail("allocation export contains no ACTIVE KoreID rows")
    return mapping


def roster_snapshot(cursor):
    """Keep the minimum comparison fields inside the locked transaction."""
    cursor.execute(
        f"""SELECT id, email, status, kore_id,
                   CASE WHEN status = N'ACTIVE' THEN 1 ELSE 0 END AS is_active
            FROM {TABLE}"""
    )
    rows = {}
    for key, email, status, identity, is_active in cursor.fetchall():
        if key is None or key in rows:
            fail("payroll row key is missing or duplicated")
        rows[key] = (email, status, identity, bool(is_active))
    return rows


def select_matches(before, mapping):
    # Include inactive and populated rows in collision checks, never in writes.
    counts = Counter(
        normalize_email(email) for email, _, _, _ in before.values() if email
    )
    linked = {
        identity.strip().casefold()
        for _, _, identity, _ in before.values()
        if identity and identity.strip()
    }
    eligible = {}
    missing = 0
    for key, (email, _, identity, is_active) in before.items():
        if not is_active or (identity and identity.strip()):
            continue
        missing += 1
        normalized = normalize_email(email)
        if normalized not in mapping:
            continue
        if counts[normalized] != 1:
            fail("mapped address is shared across payroll rows")
        if mapping[normalized].casefold() in linked:
            fail("mapped identity is already assigned to another payroll row")
        eligible[key] = mapping[normalized]
    return eligible, missing - len(eligible)


# The existing mapping supplies the proposed link. Independently require one
# human registry record with the exact employee ID and address. Count history
# before filtering by status so replaced or revoked records require review.
REGISTRY_CHECK = """
WITH claims AS (
    SELECT JSON_VALUE(payload, '$.claims.employeeId') COLLATE Latin1_General_100_BIN2 AS emp,
           LOWER(TRIM(JSON_VALUE(payload, '$.claims.email'))) COLLATE Latin1_General_100_BIN2 AS mail,
           JSON_VALUE(payload, '$.identity_id') COLLATE Latin1_General_100_BIN2 AS kid,
           JSON_VALUE(payload, '$.status') AS claim_status
    FROM crm.scaffold_service_records WITH (HOLDLOCK)
    WHERE service_name = N'koreid_identities' AND tenant_id = ?
      AND JSON_VALUE(payload, '$.identity_class') = N'HUMAN_USER'
), checked AS (
    SELECT *, COUNT(*) OVER (PARTITION BY emp) AS assignments,
           COUNT(*) OVER (PARTITION BY kid) AS holders,
           SUM(CASE WHEN claim_status = N'ACTIVE' THEN 1 ELSE 0 END)
               OVER (PARTITION BY mail) AS active_addresses
    FROM claims
), roster AS (
    SELECT id, employee_id, email, COUNT(*) OVER (PARTITION BY employee_id) AS copies
    FROM crm.crm_payroll_employees
)
SELECT r.id, c.kid
FROM checked c JOIN roster r
  ON c.emp = r.employee_id COLLATE Latin1_General_100_BIN2
 AND c.mail = LOWER(TRIM(r.email)) COLLATE Latin1_General_100_BIN2
WHERE c.claim_status = N'ACTIVE' AND c.assignments = 1 AND c.holders = 1
  AND c.active_addresses = 1 AND r.copies = 1 AND LEN(c.emp) > 0 AND LEN(c.kid) > 0
"""


def verify_claims(cursor, tenant, eligible):
    cursor.execute(REGISTRY_CHECK, (tenant,))
    confirmed = {}
    for key, identity in cursor.fetchall():
        if key in eligible:
            if key in confirmed:
                fail("ambiguous workforce assignment")
            confirmed[key] = identity
    if confirmed != eligible:
        fail("allocation does not match unique active workforce claims")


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
    if type(expected_count) is not int or expected_count < 1:
        fail("expectedRowCount must be a positive integer")

    expected_sha256 = parameters.get("mappingSha256")
    if not isinstance(expected_sha256, str) or not re.fullmatch(
        r"[0-9a-f]{64}", expected_sha256
    ):
        fail("mappingSha256 must be a 64-character SHA-256 hex digest")

    mapping_path = os.environ.get("KOREID_ALLOCATION_PATH", "").strip()
    if not mapping_path:
        fail("KOREID_ALLOCATION_PATH is not configured")

    tenant = parameters.get("registryTenantId")
    if not isinstance(tenant, str) or not tenant.strip() or tenant != tenant.strip():
        fail("registryTenantId must identify the approved registry tenant")

    raw_connection = resolve_connection_string()

    mapping = load_mapping(mapping_path, expected_sha256)
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # closing() releases the connection; the inner ``with connection`` commits on
    # a clean exit and rolls back on any exception, including fail()'s SystemExit.
    with closing(connect_sql(raw_connection)) as connection, connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(LOCK_STATEMENT)
            cursor.fetchone()

            before = roster_snapshot(cursor)
            eligible, unmapped = select_matches(before, mapping)

            if len(eligible) != expected_count:
                fail(
                    f"expectedRowCount {expected_count} does not match the "
                    f"{len(eligible)} rows currently eligible; re-measure before approving"
                )

            verify_claims(cursor, tenant, eligible)
            populated_before = sum(
                bool(value and value.strip()) for _, _, value, _ in before.values()
            )

            if parameters.get("execute") is not True:
                connection.rollback()
                print(
                    json.dumps(
                        {
                            "status": "DRY_RUN",
                            "runbookId": RUNBOOK_ID,
                            "eligibleRows": len(eligible),
                            "populatedBefore": populated_before,
                            "unmappedRemaining": unmapped,
                            "mintsIdentity": False,
                        },
                        separators=(",", ":"),
                    )
                )
                return

            updated = 0
            expected = before.copy()
            for key, kore_id in eligible.items():
                email, status, _, is_active = before[key]
                cursor.execute(
                    f"""
                    UPDATE {TABLE}
                    SET kore_id = ?, updated_at = ?
                    WHERE id = ? AND {RAW_EMAIL_KEY} = ? AND status = N'ACTIVE'
                      AND {EMPTY_KORE_ID}
                    """,
                    (kore_id, now, key, email),
                )
                if cursor.rowcount != 1:
                    fail("expected exactly one affected payroll row")
                updated += 1
                expected[key] = (email, status, kore_id, is_active)

            # A timestamp filter can miss rows if SQL rounds the write time.
            # Compare every assignment, including rows outside the eligible set.
            after = roster_snapshot(cursor)
            if after != expected:
                fail("payroll identity readback differs from the approved mapping")
            populated_after = populated_before + updated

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
