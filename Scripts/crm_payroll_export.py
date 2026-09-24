"""Build bank-review candidate and hold CSVs from the live CRM roster.

GET-only: no payroll execution, KoreID creation, CRM mutation, or bank submission.
Authentication must be supplied through CRM_API_KEY/KORENET_SERVICE_SECRET.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import uuid
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable

import requests

UNIVERSAL_BRANCH = {
    "fnb": "250655", "first national bank": "250655",
    "capitec": "470010", "capitec bank": "470010",
    "standard bank": "051001", "nedbank": "198765",
    "absa": "632005", "absa bank": "632005",
    "investec": "580105", "investec bank": "580105",
    "african bank": "430000", "bank (abng)": "430000",
    "bank (barc)": "632005", "bank (disc)": "679000",
    "bank (firn)": "250655", "bank (fnbo)": "250655",
    "bank (fnbp)": "250655", "bank (frin)": "250655",
    "bank (ives)": "580105",
    "bidvest bank alliance": "683000", "bidvest bank": "462005",
}
EXCLUDED_NAMES = {"danielsukuru"}
BIC_OVERRIDES = {"EMP-810945": "TRWIGB2LXXX"}
DOMESTIC_HEADER = ("BeneficiaryName", "AccountNumber", "BranchCode", "BankName", "Amount", "Currency", "Reference", "EmployeeId")
INTERNATIONAL_HEADER = ("BeneficiaryName", "AccountNumber", "IBAN", "SWIFT_BIC", "BankName", "Amount", "Currency", "Reference", "EmployeeId")


def normalized_name(value: str) -> str:
    return re.sub(r"[^a-z]", "", (value or "").lower())


def auth_headers() -> dict[str, str]:
    secret = (os.getenv("CRM_API_KEY") or os.getenv("KORENET_SERVICE_SECRET") or "").strip()
    if not secret:
        raise RuntimeError("Set CRM_API_KEY or KORENET_SERVICE_SECRET")
    return {"X-KoreNet-Service-Key": secret, "X-API-Key": secret}


def fetch_active_roster(base_url: str, session: requests.Session | None = None) -> list[dict[str, Any]]:
    client = session or requests.Session()
    rows: list[dict[str, Any]] = []
    page, total = 1, None
    while total is None or len(rows) < total:
        response = client.get(
            f"{base_url.rstrip('/')}/api/v1/payroll/roster/export",
            params={"status": "ACTIVE", "limit": 500, "page": page},
            headers={**auth_headers(), "X-Correlation-Id": str(uuid.uuid4())},
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        total = int(payload["total"])
        batch = payload.get("employees")
        if not isinstance(batch, list):
            raise RuntimeError("CRM employees payload is invalid")
        rows.extend(batch)
        if not batch:
            break
        page += 1
    if len(rows) != total:
        raise RuntimeError(f"CRM pagination mismatch: expected {total}, received {len(rows)}")
    return rows


def branch_for(employee: dict[str, Any]) -> str:
    existing = str(employee.get("branch_code") or "").strip()
    if re.fullmatch(r"\d{6}", existing):
        return existing
    return UNIVERSAL_BRANCH.get(str(employee.get("bank_name") or "").strip().lower(), "")


def bic_for(employee: dict[str, Any]) -> str:
    employee_id = str(employee.get("employee_id") or "").strip()
    return BIC_OVERRIDES.get(
        employee_id,
        str(employee.get("swift_bic") or "").replace(" ", "").upper(),
    )


def hold_reasons(employee: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    name = str(employee.get("full_name") or "").strip()
    currency = str(employee.get("currency") or "").strip().upper()
    account = str(employee.get("account_number") or "").strip()
    try:
        amount = Decimal(str(employee.get("salary_usd") or 0))
    except InvalidOperation:
        amount = Decimal(0)
    if normalized_name(name) in EXCLUDED_NAMES: reasons.append("OPERATOR_EXCLUDED")
    if not str(employee.get("employee_id") or "").strip(): reasons.append("EMPLOYEE_ID_MISSING")
    if not name: reasons.append("BENEFICIARY_NAME_MISSING")
    if amount <= 0: reasons.append("AMOUNT_NOT_POSITIVE")
    if not re.fullmatch(r"[A-Z]{3}", currency): reasons.append("CURRENCY_INVALID")
    if not account: reasons.append("ACCOUNT_MISSING")
    if not str(employee.get("bank_name") or "").strip(): reasons.append("BANK_NAME_MISSING")
    if currency == "ZAR" and not re.fullmatch(r"\d{6}", branch_for(employee)):
        reasons.append("BRANCH_CODE_NOT_6_DIGITS")
    if currency != "ZAR":
        bic = bic_for(employee)
        if not re.fullmatch(r"[A-Z0-9]{8}([A-Z0-9]{3})?", bic): reasons.append("BIC_NOT_8_OR_11_ALNUM")
    return sorted(set(reasons))


def export_roster(employees: Iterable[dict[str, Any]], output: Path, expected_active: int, expected_payable: int) -> dict[str, Any]:
    roster = list(employees)
    if len(roster) != expected_active:
        raise ValueError(f"CRM active roster mismatch: expected {expected_active}, found {len(roster)}")
    ids = [str(row.get("employee_id") or "").strip() for row in roster]
    duplicates = [key for key, count in Counter(ids).items() if key and count > 1]
    if duplicates: raise ValueError("CRM roster contains duplicate employee IDs")
    excluded = sum(normalized_name(str(row.get("full_name") or "")) in EXCLUDED_NAMES for row in roster)
    if len(roster) - excluded != expected_payable:
        raise ValueError(f"Payable roster mismatch: expected {expected_payable}, found {len(roster) - excluded}")

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for employee in roster: grouped[str(employee.get("currency") or "UNKNOWN").upper()].append(employee)
    output.mkdir(parents=True, exist_ok=True)
    candidates = held = 0
    for currency, employees_for_currency in sorted(grouped.items()):
        local = currency == "ZAR"
        header = DOMESTIC_HEADER if local else INTERNATIONAL_HEADER
        good, bad = [], []
        for employee in employees_for_currency:
            amount = Decimal(str(employee.get("salary_usd") or 0)).quantize(Decimal("0.01"))
            row = {
                "BeneficiaryName": str(employee.get("full_name") or "").strip(),
                "AccountNumber": str(employee.get("account_number") or "").strip(),
                "BankName": str(employee.get("bank_name") or "").strip(),
                "Amount": f"{amount:.2f}", "Currency": currency,
                "Reference": f"SALARY {employee.get('employee_id', '')}"[:20],
                "EmployeeId": str(employee.get("employee_id") or "").strip(),
            }
            if local: row["BranchCode"] = branch_for(employee)
            else:
                row["IBAN"] = str(employee.get("iban") or "").replace(" ", "")
                row["SWIFT_BIC"] = bic_for(employee)
            reasons = hold_reasons(employee)
            (bad if reasons else good).append({**row, "HoldReason": ";".join(reasons)})
        _write(output / f"CANDIDATE_{currency}.csv", header, good)
        _write(output / f"HELD_{currency}.csv", (*header, "HoldReason"), bad)
        candidates += len(good); held += len(bad)
    if candidates + held != expected_active: raise RuntimeError("Export reconciliation failed")
    missing_koreid = sum(
        not str(row.get("kore_id") or "").strip() for row in roster
    )
    return {
        "active": expected_active,
        "payable": expected_payable,
        "excluded": excluded,
        "candidates": candidates,
        "held": held,
        "identityWarnings": {"missingKoreId": missing_koreid},
    }


def _write(path: Path, fields: Iterable[str], rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(fields), extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crm-url", default="https://crm.korenet.cloud")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-active", type=int, required=True)
    parser.add_argument("--expected-payable", type=int, required=True)
    parser.add_argument(
        "--roster-json",
        type=Path,
        help="Authenticated CRM roster response previously downloaded to a temporary file.",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    destination = args.output_dir.resolve()
    if destination == root or root in destination.parents: raise ValueError("output must be outside repository")
    if args.roster_json:
        payload = json.loads(args.roster_json.read_text(encoding="utf-8"))
        roster = payload.get("employees")
        if not isinstance(roster, list) or int(payload.get("total", -1)) != len(roster):
            raise ValueError("roster JSON does not contain a complete CRM employee page")
    else:
        roster = fetch_active_roster(args.crm_url)
    print(json.dumps(export_roster(roster, destination, args.expected_active, args.expected_payable), indent=2))
    return 0


if __name__ == "__main__": raise SystemExit(main())