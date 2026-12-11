"""Build the Sage VIP employee import template from the CRM roster.

Fills everything held today; leaves ID number, date of birth and SARS tax reference
blank for collection. Sage rejects rows without those, so they are the gating fields.
"""

import csv
import os
import re
import subprocess
from decimal import ROUND_HALF_UP, Decimal

import psycopg2

OUT = os.path.join("artifacts", "sage_import")

UNIVERSAL_BRANCH = {
    "first national bank": "250655",
    "fnb bank": "250655",
    "fnb": "250655",
    "capitec bank": "470010",
    "capitec": "470010",
    "standard bank": "051001",
    "nedbank": "198765",
    "absa bank": "632005",
    "absa": "632005",
    "investec": "580105",
    "discovery bank": "679000",
}
BRANCH_BY_HINT = {
    "FIRN": "250655",
    "FNBP": "250655",
    "FNBO": "250655",
    "FRIN": "250655",
    "DISC": "679000",
    "IVES": "580105",
    "BARC": "632005",
    "NEDS": "198765",
    "ABSA": "632005",
    "CABL": "470010",
}

HEADERS = [
    "EmployeeCode",
    "Surname",
    "FirstNames",
    "Initials",
    "IDNumber",
    "DateOfBirth",
    "TaxReferenceNumber",
    "AppointmentDate",
    "JobTitle",
    "Department",
    "PayFrequency",
    "BasicSalary",
    "Currency",
    "BankName",
    "BranchCode",
    "AccountNumber",
    "AccountType",
    "AccountHolderName",
    "EmailAddress",
    "UIFApplicable",
    "SDLApplicable",
    "TaxStatus",
]


def money(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def split_name(full: str):
    parts = (full or "").split()
    if len(parts) == 1:
        return parts[0], "", parts[0][:1].upper()
    surname = parts[-1]
    first = " ".join(parts[:-1])
    initials = "".join(p[0].upper() for p in parts[:-1])
    return surname, first, initials


def branch_for(bank: str, existing: str) -> str:
    if existing and existing.strip():
        return existing.strip()
    b = (bank or "").strip().lower()
    if b in UNIVERSAL_BRANCH:
        return UNIVERSAL_BRANCH[b]
    for hint, code in BRANCH_BY_HINT.items():
        if hint in (bank or "").upper():
            return code
    return ""


def main() -> None:
    cs = subprocess.run(
        [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            "koreconfigsa",
            "--name",
            "FabricDb-ConnectionString",
            "--query",
            "value",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
        shell=True,
    ).stdout
    pw = re.search(r"Password=([^;]+)", cs).group(1)
    pg_user = re.search(r"Username=([^;]+)", cs)

    conn = psycopg2.connect(
        host="korenetprog.postgres.database.azure.com",
        dbname="korenet_crm",
        user=(pg_user.group(1) if pg_user else os.environ["KORENET_PG_USER"]),
        password=pw,
        sslmode="require",
        connect_timeout=30,
    )
    cur = conn.cursor()
    cur.execute(
        """SELECT employee_id, full_name, position, department, salary_usd, currency,
                  email, start_date, bank_name, branch_code, account_number
           FROM public.crm_payroll_employees
           WHERE status = 'ACTIVE' ORDER BY full_name"""
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    # Same person enrolled twice: keep the higher-paid record, as in the EFT build.
    seen = {}
    for r in rows:
        key = (r[10], re.sub(r"[^a-z]", "", (r[1] or "").lower()))
        if key not in seen or money(r[4]) > money(seen[key][4]):
            seen[key] = r
    records = sorted(seen.values(), key=lambda r: (r[1] or ""))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "SAGE_employee_import.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(HEADERS)
        for emp, name, pos, dept, salary, ccy, email, start, bank, br, acct in records:
            surname, first, initials = split_name(name)
            w.writerow(
                [
                    emp,
                    surname,
                    first,
                    initials,
                    "",  # IDNumber - COLLECT
                    "",  # DateOfBirth - COLLECT
                    "",  # TaxReferenceNumber - COLLECT
                    start.strftime("%Y-%m-%d") if start else "",
                    pos or "",
                    dept or "",
                    "Monthly",
                    money(salary),
                    ccy or "ZAR",
                    bank or "",
                    branch_for(bank, br),
                    acct or "",
                    "",
                    name or "",
                    email or "",
                    "Y",
                    "Y",
                    "Standard",
                ]
            )

    gaps = os.path.join(OUT, "SAGE_gating_fields_required.csv")
    with open(gaps, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "EmployeeCode",
                "FullName",
                "Email",
                "IDNumber",
                "DateOfBirth",
                "TaxReferenceNumber",
            ]
        )
        for emp, name, _p, _d, _s, _c, email, *_rest in records:
            w.writerow([emp, name, email or "", "", "", ""])

    print(f"sage import rows : {len(records)}  -> {path}")
    print(f"collection sheet : {len(records)}  -> {gaps}")
    print()
    print("BLOCKING FIELDS - Sage will reject rows without these:")
    print(f"  IDNumber            0 of {len(records)} populated")
    print(f"  DateOfBirth         0 of {len(records)} populated")
    print(f"  TaxReferenceNumber  0 of {len(records)} populated")


if __name__ == "__main__":
    main()
