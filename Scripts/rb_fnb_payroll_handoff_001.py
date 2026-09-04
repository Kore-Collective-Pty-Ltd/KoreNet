#!/usr/bin/env python3
"""RB-FNB-PAYROLL-HANDOFF-001.

Builds the FNB payroll submission pack from CRM and validates it before handoff.

Based on Scripts/build_payroll_final.py: same duplicate-collapsing rule (a
duplicate is one account_number plus one normalised name, so genuinely shared
accounts stay as separate payment lines) and the same universal branch-code
mapping.

This runbook produces and validates a file. It does not submit it and it moves
no money; submission to FNB and the payment itself remain separately gated.
"""

import csv
import json
import os
import re
import sys
from collections import OrderedDict
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

import psycopg2

RUNBOOK_ID = "RB-FNB-PAYROLL-HANDOFF-001"
REQUESTED_ACTION = "BUILD_FNB_PAYROLL_HANDOFF_PACK"
OUT_DIR = os.path.join("artifacts", "fnb_payroll_handoff")

BIC_RE = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")

UNIVERSAL_BRANCH = {
    "first national bank": "250655", "fnb bank": "250655", "fnb": "250655",
    "capitec bank": "470010", "capitec": "470010", "standard bank": "051001",
    "nedbank": "198765", "absa bank": "632005", "absa": "632005",
    "investec": "580105", "discovery bank": "679000", "african bank": "430000",
    "tymebank": "678910", "bidvest bank": "462005",
}
BRANCH_BY_HINT = {
    "FIRN": "250655", "FNBP": "250655", "FNBO": "250655", "FRIN": "250655",
    "DISC": "679000", "IVES": "580105", "BARC": "632005", "NEDS": "198765",
    "ABSA": "632005", "CABL": "470010",
}


def fail(message, **extra):
    payload = {"status": "FAILED", "runbookId": RUNBOOK_ID, "error": message}
    payload.update(extra)
    print(json.dumps(payload, default=str), file=sys.stderr)
    raise SystemExit(2)


def money(value):
    return Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def norm_name(name):
    return re.sub(r"[^a-z]", "", (name or "").lower())


def branch_for(bank, bic, existing):
    """Resolve an SA branch code, preferring what CRM already holds."""
    if existing and str(existing).strip():
        return str(existing).strip()
    key = (bank or "").strip().lower()
    if key in UNIVERSAL_BRANCH:
        return UNIVERSAL_BRANCH[key]
    return BRANCH_BY_HINT.get((bic or "")[:4].upper(), "")


def collapse_duplicates(rows):
    """Drop same-account same-name re-enrolments; keep shared accounts."""
    seen, kept, removed = OrderedDict(), [], []
    for row in rows:
        key = (str(row["accountNumber"]).strip(), norm_name(row["fullName"]))
        if key in seen:
            removed.append(row)
            continue
        seen[key] = True
        kept.append(row)
    return kept, removed


def classify(rows):
    """Split into FNB-destined, other-domestic and international."""
    fnb, domestic, international = [], [], []
    for row in rows:
        bic = (row["swiftBic"] or "").upper()
        if (row["currency"] or "ZAR").upper() != "ZAR":
            international.append(row)
        elif bic.startswith(("FIRN", "FNBP", "FNBO")):
            fnb.append(row)
        else:
            domestic.append(row)
    return fnb, domestic, international


def validate(rows, expected_headcount):
    """Return blocking problems. Empty list means the pack is submittable."""
    problems = []

    if expected_headcount is not None and len(rows) != expected_headcount:
        problems.append({
            "check": "headcount",
            "detail": f"CRM returned {len(rows)} active employees, "
                      f"expected {expected_headcount}",
        })

    for row in rows:
        eid = row["employeeId"]
        bic = (row["swiftBic"] or "").strip()
        if not bic:
            problems.append({"check": "missing-bic", "employeeId": eid})
        elif not BIC_RE.match(bic.upper()):
            problems.append({"check": "invalid-bic", "employeeId": eid, "value": bic})
        if not str(row["accountNumber"] or "").strip():
            problems.append({"check": "missing-account", "employeeId": eid})
        if money(row["amount"]) <= 0:
            problems.append({"check": "non-positive-amount", "employeeId": eid})
        if (row["currency"] or "ZAR").upper() == "ZAR" and not row["branchCode"]:
            problems.append({"check": "missing-branch-code", "employeeId": eid})
    return problems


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


def load_rows(cursor):
    cursor.execute(
        "SELECT employee_id, full_name, account_number, branch_code, bank_name,"
        " swift_bic, currency, salary_usd"
        " FROM public.crm_payroll_employees WHERE status = 'ACTIVE'"
        " ORDER BY employee_id"
    )
    rows = []
    for eid, name, acct, branch, bank, bic, ccy, amount in cursor.fetchall():
        rows.append({
            "employeeId": eid, "fullName": name, "accountNumber": acct,
            "bankName": bank, "swiftBic": bic, "currency": ccy or "ZAR",
            "amount": money(amount),
            "branchCode": branch_for(bank, bic, branch),
        })
    return rows


def write_pack(fnb_rows, domestic, international, removed):
    os.makedirs(OUT_DIR, exist_ok=True)
    header = ["EmployeeId", "FullName", "AccountNumber", "BranchCode",
              "BankName", "SwiftBic", "Currency", "Amount"]

    def dump(name, rows):
        path = os.path.join(OUT_DIR, name)
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(header)
            for r in rows:
                writer.writerow([r["employeeId"], r["fullName"], r["accountNumber"],
                                 r["branchCode"], r["bankName"], r["swiftBic"],
                                 r["currency"], r["amount"]])
        return path

    return {
        "fnbDomesticEft": dump("FNB_HANDOFF_ZAR_domestic_eft.csv", fnb_rows),
        "otherDomesticEft": dump("FNB_HANDOFF_ZAR_other_domestic.csv", domestic),
        "internationalSwift": dump("FNB_HANDOFF_international_swift.csv", international),
        "removedDuplicates": dump("FNB_HANDOFF_removed_duplicates.csv", removed),
    }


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

    expected_headcount = parameters.get("expectedHeadcount")
    if expected_headcount is not None and not isinstance(expected_headcount, int):
        fail("expectedHeadcount must be an integer when supplied")

    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("KORENET_PG_CONNECTION_STRING is not configured")

    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    now = datetime.now(timezone.utc)

    with connect_postgres(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            rows = load_rows(cursor)
        connection.rollback()

    kept, removed = collapse_duplicates(rows)
    problems = validate(kept, expected_headcount)

    fnb_rows, domestic, international = classify(kept)
    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "activeEmployees": len(rows),
        "afterDuplicateCollapse": len(kept),
        "duplicatesRemoved": len(removed),
        "fnbDomestic": len(fnb_rows),
        "otherDomestic": len(domestic),
        "international": len(international),
        "totalZar": str(sum((r["amount"] for r in kept
                             if r["currency"].upper() == "ZAR"), Decimal("0"))),
        "blockingProblems": len(problems),
    }

    if problems:
        fail("payroll pack failed validation; nothing was written",
             problems=problems[:25], summary=summary)

    if parameters.get("execute") is not True:
        print(json.dumps({"status": "DRY_RUN", **summary}, default=str))
        return

    artifacts = write_pack(fnb_rows, domestic, international, removed)
    print(json.dumps({
        "eventType": "payroll.fnb.handoff.built",
        "timestampUtc": now.isoformat(),
        "causationId": correlation_id,
        "status": "COMPLETED",
        "artifacts": artifacts,
        **summary,
    }, default=str))


if __name__ == "__main__":
    main()
