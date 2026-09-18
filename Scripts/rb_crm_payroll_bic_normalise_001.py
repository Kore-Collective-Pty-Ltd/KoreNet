#!/usr/bin/env python3
"""RB-CRM-PAYROLL-BIC-NORMALISE-001.

Normalises crm_payroll_employees.swift_bic to canonical 8-character BICs.

Two defect classes are in scope and nothing else:
  * a literal XXX primary-office suffix, which is semantically identical to the
    8-character form but leaves the estate inconsistent;
  * malformed values that would be rejected by SWIFT outright.

A real branch code is never stripped, so TDOMCATTTOR is left alone. Any value
the normaliser cannot explain is reported and the run fails closed rather than
guessing at a bank identifier.
"""

import json
import os
import re
import sys
from datetime import datetime, timezone

import psycopg2

RUNBOOK_ID = "RB-CRM-PAYROLL-BIC-NORMALISE-001"
REQUESTED_ACTION = "NORMALISE_CRM_PAYROLL_SWIFT_BIC"

BIC_RE = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")
BASE_RE = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}$")

# Malformed values observed in the estate, mapped to the canonical institution
# BIC. Truncated XX tails and the missing FIRNZAJJ character only.
EXPLICIT_REPAIRS = {
    "FIRNZJJ": "FIRNZAJJ",
    "CHASUS33XX": "CHASUS33",
    "PNCCUS33XX": "PNCCUS33",
    "TRWIUS35XX": "TRWIUS35",
    "TRWIGB2LXX": "TRWIGB2L",
}


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "runbookId": RUNBOOK_ID, "error": message}),
          file=sys.stderr)
    raise SystemExit(2)


def normalise_bic(raw):
    """Return (canonical_bic, reason) or (None, reason) when unresolvable."""
    if raw is None:
        return None, "null"
    collapsed = re.sub(r"\s+", "", str(raw)).upper()
    if not collapsed:
        return None, "empty"

    if collapsed in EXPLICIT_REPAIRS:
        return EXPLICIT_REPAIRS[collapsed], "explicit-repair"

    if BASE_RE.match(collapsed):
        reason = "already-canonical" if collapsed == str(raw) else "whitespace-only"
        return collapsed, reason

    if BIC_RE.match(collapsed):
        if collapsed.endswith("XXX"):
            return collapsed[:8], "strip-primary-office-suffix"
        return collapsed, "branch-code-preserved"

    return None, "unresolvable"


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
    parsed = {key: value for key, value in result.items() if value}
    if not all(parsed.get(key) for key in ("host", "dbname", "user")):
        fail("Npgsql connection string is missing host, database, or user")
    return parsed


def connect_postgres(raw):
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return psycopg2.connect(raw)
    return psycopg2.connect(**parse_connection_string(raw))


def build_plan(rows):
    """rows: (employee_id, full_name, swift_bic). Returns (changes, unresolved)."""
    changes, unresolved = [], []
    for employee_id, full_name, bic in rows:
        canonical, reason = normalise_bic(bic)
        if canonical is None:
            if reason in ("null", "empty"):
                continue
            unresolved.append({"employeeId": employee_id, "fullName": full_name,
                               "currentBic": bic, "reason": reason})
            continue
        if canonical != bic:
            changes.append({"employeeId": employee_id, "fullName": full_name,
                            "from": bic, "to": canonical, "reason": reason})
    return changes, unresolved


def main():
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected.items()):
        fail("executionIntentObject mismatch")

    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("KORENET_PG_CONNECTION_STRING is not configured")

    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    now = datetime.now(timezone.utc)

    with connect_postgres(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT employee_id, full_name, swift_bic FROM public.crm_payroll_employees"
                " WHERE swift_bic IS NOT NULL AND swift_bic <> '' ORDER BY employee_id"
            )
            rows = cursor.fetchall()
            changes, unresolved = build_plan(rows)

            if unresolved:
                fail(f"{len(unresolved)} BIC values could not be resolved: "
                     f"{json.dumps(unresolved[:10])}")

            if parameters.get("execute") is not True:
                connection.rollback()
                print(json.dumps({
                    "status": "DRY_RUN", "runbookId": RUNBOOK_ID,
                    "correlationId": correlation_id, "inspected": len(rows),
                    "plannedChanges": len(changes), "changes": changes,
                }, default=str))
                return

            for change in changes:
                cursor.execute(
                    "UPDATE public.crm_payroll_employees"
                    " SET swift_bic = %s, updated_at = %s"
                    " WHERE employee_id = %s AND swift_bic = %s",
                    (change["to"], now, change["employeeId"], change["from"]),
                )
                if cursor.rowcount != 1:
                    connection.rollback()
                    fail(f"{change['employeeId']} changed under us; no rows written")

            cursor.execute(
                "SELECT COUNT(*) FROM public.crm_payroll_employees"
                " WHERE swift_bic IS NOT NULL AND swift_bic <> ''"
                " AND swift_bic !~ '^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}$'"
                " AND swift_bic !~ '^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}[A-Z0-9]{3}$'"
            )
            still_invalid = cursor.fetchone()[0]
            if still_invalid:
                connection.rollback()
                fail(f"{still_invalid} rows still fail BIC validation after repair")

            connection.commit()

    print(json.dumps({
        "eventType": "crm.payroll.bic.normalised",
        "timestampUtc": now.isoformat(),
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "status": "COMPLETED",
        "inspected": len(rows),
        "changed": len(changes),
        "changes": changes,
    }, default=str))


if __name__ == "__main__":
    main()
