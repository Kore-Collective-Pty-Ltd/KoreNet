#!/usr/bin/env python3
"""Generate the KoreBank pre-spend KYC decision register from CRM screening data
and, when supplied, certified KYC provider evidence.

Read-only against CRM payroll: it opens a READ ONLY transaction and writes
nothing back. The output feeds the banking-portal fail-closed pre-spend KYC
gate (services/banking-portal/employee_kyc.py) via the ``korebank-kyc-register``
secret mounted at ``KOREBANK_KYC_REGISTER``.

Handoff KOREBANK-EMPLOYEE-ONLINE-BANKING-20260919-001 requires APPROVED only
where a KYC decision record evidences one accepted government-issued identity
document verified PASS and a verified home or primary residential address, with
a complete decision receipt. CRM workforce screening (kyc_status, sanctions,
PEP, risk) is NOT that evidence — it is recorded as screening context only. A
record whose provider evidence is absent or incomplete stays PENDING and the
gate denies spending. Nothing is inferred, defaulted or promoted.

Provider evidence is supplied with ``--provider-evidence`` as JSON::

    {"employees": {"employee@korenet.cloud": {
        "state": "APPROVED",
        "identityDocuments": [{"type": "passport", "verificationResult": "PASS"}],
        "residentialAddresses": [{"type": "home_or_primary_residential_address",
                                  "verificationResult": "PASS"}],
        "kycVerificationId": "...", "verificationProvider": "...",
        "verificationReceipt": "...", "verifiedAtUtc": "2026-09-25T00:00:00Z",
        "correlationId": "..."}}}

Only fields the provider evidence carries are copied through — never raw
identity documents or document images.

    python Scripts/generate_korebank_kyc_register.py \
        --output artifacts/korebank/kyc-register.json \
        [--provider-evidence provider-decisions.json] \
        --approved-by "<operator>"
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "services" / "banking-portal"))

from employee_kyc import (  # noqa: E402
    ACCEPTED_IDENTITY_DOCUMENTS,
    KYC_STATES,
    RESIDENTIAL_ADDRESS_TYPES,
    evaluate_kyc,
)

PORTAL_EMAIL_DOMAIN = "@korenet.cloud"
PENDING = "PENDING"

EMPLOYEE_QUERY = """
    SELECT employee_id, full_name, lower(btrim(email)) AS email, status,
           kyc_status, sanctions_status, pep_status, risk_rating,
           screened_at, screened_by,
           (physical_address IS NOT NULL AND btrim(physical_address) <> '') AS has_residential_address,
           kore_id
    FROM public.crm_payroll_employees
    WHERE email IS NOT NULL AND lower(email) LIKE %s
"""


def connection_string(database: str) -> str:
    """Resolve the Postgres connection string without printing it."""
    explicit = (
        os.getenv("KORENET_CRM_PG_CONNECTION_STRING", "").strip()
        or os.getenv("CRM_DATABASE_URL", "").strip()
        or os.getenv("KORENET_PG_CONNECTION_STRING", "").strip()
    )
    if explicit:
        source = explicit
    else:
        raw = subprocess.run(
            [
                "kubectl",
                "--context",
                os.getenv("KORENET_KUBE_CONTEXT", "akskoreneet"),
                "-n",
                "korenet-copilot",
                "get",
                "secret",
                "mcp-postgres-db",
                "-o",
                "jsonpath={.data.POSTGRES_CONNECTION_STRING}",
                "--request-timeout=60s",
            ],
            stdout=subprocess.PIPE,
            check=True,
        ).stdout.decode()
        source = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{database}\\2", source, count=1)


def fetch_employees(database: str) -> list[dict]:
    import psycopg2  # deferred: script is importable without the driver

    conn = psycopg2.connect(connection_string(database))
    try:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute(EMPLOYEE_QUERY, (f"%{PORTAL_EMAIL_DOMAIN}",))
            cols = [d.name for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def load_provider_evidence(path: Path) -> dict[str, dict]:
    """Load operator-supplied provider decision evidence, keyed by email."""
    document = json.loads(path.read_text(encoding="utf-8"))
    entries = document.get("employees") if isinstance(document, dict) else None
    if not isinstance(entries, dict):
        raise SystemExit(
            "provider evidence must be a JSON object with an 'employees' map"
        )
    out: dict[str, dict] = {}
    for key, value in entries.items():
        if isinstance(key, str) and isinstance(value, dict):
            out[key.strip().lower()] = value
    return out


def _screening_checks(row: dict) -> list[dict]:
    """CRM-evidenced screening as additional required checks.

    These are real, evidenced results from crm-batch-screening — but they are
    provider-style additional checks, not the handoff minimum. A NOT_CHECKED
    or non-CLEAR result blocks spending through the gate's additionalChecks
    path; the handoff minimum (document + residential address) is evaluated
    separately from provider evidence only.
    """
    checks = [
        {
            "name": "sanctions_screening",
            "required": True,
            "result": (
                "PASS" if row.get("sanctions_status") == "CLEAR" else "NOT_CHECKED"
            ),
        },
        {
            "name": "pep_screening",
            "required": True,
            "result": "PASS" if row.get("pep_status") == "CLEAR" else "NOT_CHECKED",
        },
        {
            "name": "workforce_screening",
            "required": True,
            "result": "PASS" if row.get("kyc_status") == "VERIFIED" else "NOT_CHECKED",
        },
    ]
    return checks


def build_record(row: dict, provider: dict | None, run_id: str) -> dict:
    """Build one employee's gate decision record — evidence-faithful, no promotion."""
    email = row["email"].strip().lower()
    record: dict = {
        "employeeEmail": email,
        "employeeIdentifier": row.get("employee_id") or email,
        "correlationId": str(uuid.uuid4()),
        "crmScreening": {
            "kycStatus": row.get("kyc_status"),
            "sanctionsStatus": row.get("sanctions_status"),
            "pepStatus": row.get("pep_status"),
            "riskRating": row.get("risk_rating"),
            "screenedAt": (
                row["screened_at"].isoformat() if row.get("screened_at") else None
            ),
            "screenedBy": row.get("screened_by"),
            "residentialAddressOnFile": bool(row.get("has_residential_address")),
            "note": "Workforce screening context only; not a KYC provider decision.",
        },
        "additionalChecks": _screening_checks(row),
        "state": PENDING,
        "registerRunId": run_id,
    }
    if row.get("kore_id"):
        record["koreId"] = row["kore_id"]
    if provider is not None:
        _merge_provider_evidence(record, provider)
    return record


def _merge_provider_evidence(record: dict, evidence: dict) -> None:
    """Copy certified provider decision fields into the register record.

    Only handoff-shaped fields pass through; unrecognised keys are ignored so a
    provider payload can never smuggle document images or unrelated PII into
    the gate's decision record.
    """
    state = evidence.get("state")
    if isinstance(state, str) and state in KYC_STATES:
        record["state"] = state
    for field in (
        "kycVerificationId",
        "verificationProvider",
        "verificationReceipt",
        "verifiedAtUtc",
    ):
        value = evidence.get(field)
        if isinstance(value, str) and value.strip():
            record[field] = value.strip()
    for field in ("identityDocuments", "residentialAddresses"):
        items = evidence.get(field)
        if isinstance(items, list):
            cleaned = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                entry = {}
                if isinstance(item.get("type"), str):
                    entry["type"] = item["type"].strip()
                if isinstance(item.get("verificationResult"), str):
                    entry["verificationResult"] = item["verificationResult"].strip()
                if isinstance(item.get("verifiedAtUtc"), str):
                    entry["verifiedAtUtc"] = item["verifiedAtUtc"].strip()
                if entry:
                    cleaned.append(entry)
            if cleaned:
                record[field] = cleaned
    checks = evidence.get("additionalChecks")
    if isinstance(checks, list):
        for item in checks:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                record["additionalChecks"].append(
                    {
                        "name": item["name"].strip(),
                        "required": bool(item.get("required", True)),
                        "result": str(item.get("result", "NOT_CHECKED")),
                    }
                )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database", default="korenet_crm")
    parser.add_argument("--output", required=True)
    parser.add_argument("--provider-evidence", default="")
    parser.add_argument(
        "--approved-by",
        required=True,
        help="Operator generating the register (audited).",
    )
    args = parser.parse_args()

    provider = (
        load_provider_evidence(Path(args.provider_evidence))
        if args.provider_evidence
        else {}
    )
    run_id = str(uuid.uuid4())
    rows = fetch_employees(args.database)

    employees: dict[str, dict] = {}
    summary = {"total": 0, "APPROVED": 0, "PENDING": 0, "other": 0}
    for row in rows:
        email = row["email"].strip().lower()
        record = build_record(row, provider.get(email), run_id)
        # Self-check: evaluate the record through the actual gate so the
        # register's reported state is what the gate will decide, not a guess.
        decision = evaluate_kyc(record, employee_email=email)
        record["gateEvaluation"] = {
            "spendingAllowed": decision["spendingAllowed"],
            "reasonCode": decision["reasonCode"],
            "blockers": decision["blockers"],
        }
        employees[email] = record
        summary["total"] += 1
        if decision["spendingAllowed"]:
            summary["APPROVED"] += 1
        elif record["state"] == PENDING:
            summary["PENDING"] += 1
        else:
            summary["other"] += 1

    document = {
        "version": "1.0.0",
        "registerType": "korebank-pre-spend-kyc",
        "handoffId": "KOREBANK-EMPLOYEE-ONLINE-BANKING-20260919-001",
        "generatedAtUtc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "generatedBy": args.approved_by,
        "registerRunId": run_id,
        "source": {
            "crmTable": "public.crm_payroll_employees",
            "access": "READ ONLY",
            "providerEvidence": bool(provider),
        },
        "privacy": "Verification outcomes and receipt references only; no identity documents.",
        "summary": summary,
        "employees": employees,
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"output": str(out), **summary}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
