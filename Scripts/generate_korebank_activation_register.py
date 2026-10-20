#!/usr/bin/env python3
"""Generate the KoreBank activation register from CRM payroll and issued KoreIDs.

Read-only against CRM payroll: it opens a READ ONLY transaction and writes nothing
back. Every eligibility check is marked PASS only where the source data evidences
it, and the evidence source is recorded per check so an activation can be audited
back to the row it came from.

Checks that the data cannot evidence stay NOT_EVIDENCED. They are not inferred,
defaulted or promoted, so a module whose tier needs them stays closed.

    python Scripts/generate_korebank_activation_register.py \
        --koreid-list koreid-allocation-list.csv \
        --output artifacts/korebank/activation-register.json \
        --approved-by "<operator>"
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "services" / "banking-portal"))

from employee_activation import REQUIRED_ELIGIBILITY_CHECKS  # noqa: E402

PORTAL_EMAIL_DOMAIN = "@korenet.cloud"
NOT_EVIDENCED = "NOT_EVIDENCED"

EMPLOYEE_QUERY = """
    SELECT employee_id, full_name, lower(btrim(email)) AS email, status,
           salary_usd, kyc_status, sanctions_status, pep_status,
           account_number, beneficial_holder, payslip_generated_at
    FROM dbo.crm_payroll_employees
    WHERE email IS NOT NULL AND lower(email) LIKE ?
"""


def connection_string(database: str) -> str:
    """Resolve the Postgres connection string without printing it."""
    explicit = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if explicit:
        source = explicit
    else:
        raw = subprocess.run(
            ["kubectl", "--context", os.getenv("KORENET_KUBE_CONTEXT", "akskoreneet"),
             "-n", "korenet-copilot", "get", "secret", "mcp-postgres-db",
             "-o", "jsonpath={.data.SQL_CONNECTION_STRING}", "--request-timeout=60s"],
            stdout=subprocess.PIPE, check=True,
        ).stdout.decode()
        source = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{database}\\2", source, count=1)


def load_koreids(path: Path) -> dict[str, str]:
    """Map email to an ACTIVE issued KoreID."""
    issued: dict[str, str] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            email = (row.get("email") or "").strip().lower()
            kore_id = (row.get("kore_id") or "").strip()
            status = (row.get("status") or "").strip().upper()
            if email and kore_id and status == "ACTIVE":
                issued[email] = kore_id
    return issued


def evaluate_employee(row: dict, kore_id: str | None) -> tuple[dict, dict]:
    """Return (checks, evidence) derived strictly from the source row."""
    checks: dict[str, str] = {}
    evidence: dict[str, str] = {}

    identity_verified = bool(kore_id) and (row["kyc_status"] or "").upper() == "VERIFIED"
    checks["identityVerification"] = "PASS" if identity_verified else NOT_EVIDENCED
    evidence["identityVerification"] = (
        f"koreid-allocation:{kore_id}; crm_payroll_employees.kyc_status={row['kyc_status']}"
        if identity_verified
        else f"kore_id={'issued' if kore_id else 'absent'}; kyc_status={row['kyc_status']}"
    )

    employed = (row["status"] or "").upper() == "ACTIVE"
    checks["employmentRelationship"] = "PASS" if employed else NOT_EVIDENCED
    evidence["employmentRelationship"] = f"crm_payroll_employees.status={row['status']}"

    enrolled = row["salary_usd"] is not None
    checks["payrollEnrollment"] = "PASS" if enrolled else NOT_EVIDENCED
    evidence["payrollEnrollment"] = (
        f"crm_payroll_employees.employee_id={row['employee_id']}; salary recorded={enrolled}"
    )

    # A recorded account number alone is not verified ownership; the beneficial
    # holder must also be recorded against the employee.
    owns_destination = bool((row["account_number"] or "").strip()) and bool(
        (row["beneficial_holder"] or "").strip()
    )
    checks["destinationOwnership"] = "PASS" if owns_destination else NOT_EVIDENCED
    evidence["destinationOwnership"] = (
        "crm_payroll_employees.account_number + beneficial_holder recorded"
        if owns_destination
        else "beneficial_holder not recorded against the destination account"
    )

    has_records = row["payslip_generated_at"] is not None
    checks["taxAndPayrollRecords"] = "PASS" if has_records else NOT_EVIDENCED
    evidence["taxAndPayrollRecords"] = (
        f"crm_payroll_employees.payslip_generated_at={row['payslip_generated_at']}"
        if has_records
        else "no payslip or tax record recorded for this employee"
    )

    # No payment provider or card scheme is certified for employee use, so this
    # is never evidenced from payroll data.
    checks["providerOnboarding"] = NOT_EVIDENCED
    evidence["providerOnboarding"] = "no certified provider or card scheme for employee use"

    return checks, evidence


def build_register(rows: list[dict], issued: dict[str, str], approved_by: str) -> dict:
    generated_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    employees: dict[str, dict] = {}
    skipped: list[dict] = []

    seen: dict[str, int] = {}
    for row in rows:
        seen[row["email"]] = seen.get(row["email"], 0) + 1
    duplicates = {email for email, count in seen.items() if count > 1}

    for row in rows:
        email = row["email"]
        kore_id = issued.get(email)
        checks, evidence = evaluate_employee(row, kore_id)

        # Two payroll rows for one address cannot establish whose money it is.
        if email in duplicates:
            skipped.append({"email": email, "reason": "DUPLICATE_PAYROLL_IDENTITY"})
            continue
        if not kore_id:
            skipped.append({"email": email, "reason": "NO_ACTIVE_KOREID"})
            continue
        if checks["identityVerification"] != "PASS":
            skipped.append({"email": email, "reason": "IDENTITY_NOT_VERIFIED"})
            continue

        employees[email] = {
            "employeeEmail": email,
            "employeeIdentifier": str(row["employee_id"]),
            "koreId": kore_id,
            "status": "ACTIVATED",
            "checks": checks,
            "checkEvidence": evidence,
            "verificationSource": "crm_payroll_employees + koreid-allocation-list",
            "approvedBy": approved_by,
            "activationReceiptId": f"ACT-{row['employee_id']}",
            "verifiedAtUtc": generated_at,
        }

    return {
        "schemaVersion": "1.0.0",
        "generatedAtUtc": generated_at,
        "source": {
            "payroll": "korenet_crm.public.crm_payroll_employees (read-only)",
            "identity": "koreid-allocation-list.csv (ACTIVE issued KoreIDs)",
        },
        "approvedBy": approved_by,
        "requiredChecks": list(REQUIRED_ELIGIBILITY_CHECKS),
        "notEvidencedMarker": NOT_EVIDENCED,
        "employees": employees,
        "skipped": skipped,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--koreid-list", default="koreid-allocation-list.csv", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--approved-by", required=True)
    parser.add_argument("--database", default="korenet_crm")
    parser.add_argument("--dry-run", action="store_true", help="Summarise without writing.")
    args = parser.parse_args()

    if not args.koreid_list.is_file():
        print(f"KoreID allocation list not found: {args.koreid_list}", file=sys.stderr)
        return 2

    import sys as _sqle_sys, pathlib as _sqle_plib
    for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
        if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
            _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402

    issued = load_koreids(args.koreid_list)
    with _sql_connect(connection_string(args.database), connect_timeout=30) as cx:
        with cx.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute(EMPLOYEE_QUERY, (f"%{PORTAL_EMAIL_DOMAIN}",))
            names = [column.name for column in cur.description]
            rows = [dict(zip(names, record)) for record in cur.fetchall()]

    register = build_register(rows, issued, args.approved_by)
    employees = register["employees"]

    passed = {
        name: sum(1 for entry in employees.values() if entry["checks"][name] == "PASS")
        for name in REQUIRED_ELIGIBILITY_CHECKS
    }
    print(f"payroll employees considered : {len(rows)}")
    print(f"activated into register      : {len(employees)}")
    print(f"skipped                      : {len(register['skipped'])}")
    for name, count in passed.items():
        print(f"  {name:<26} PASS={count}")

    if args.dry_run:
        print("dry run: nothing written")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(register, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"written: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
