"""Build Standard Bank bulk-EFT upload files from the CRM payroll roster.

Read-only against CRM. Produces CSVs for manual upload/authorisation at the bank.
Branch codes absent in CRM are filled from the SA universal branch code table.
"""

import csv
import os
import re
import subprocess
from collections import defaultdict
from decimal import Decimal

import psycopg2

# SA universal branch codes - used where CRM branch_code is blank.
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
    "african bank": "430000",
    "discovery bank": "679000",
    "tymebank": "678910",
    "bidvest bank": "462005",
}

OUT_DIR = os.path.join("artifacts", "payroll_eft_upload")
ZAR_BANKS_LOCAL = set(UNIVERSAL_BRANCH)


def resolve_branch(bank_name: str, existing: str) -> str:
    if existing and existing.strip():
        return existing.strip()
    return UNIVERSAL_BRANCH.get((bank_name or "").strip().lower(), "")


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
        """SELECT employee_id, full_name, account_number, branch_code, bank_name,
                  swift_bic, iban, currency, salary_usd, email, department, status
           FROM public.crm_payroll_employees
           WHERE status = 'ACTIVE'
           ORDER BY currency, full_name"""
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    os.makedirs(OUT_DIR, exist_ok=True)
    by_ccy = defaultdict(list)
    for r in rows:
        by_ccy[r[7] or "UNKNOWN"].append(r)

    written = []
    for ccy, recs in sorted(by_ccy.items()):
        local = ccy == "ZAR"
        name = f"payroll_{ccy}_{'domestic_eft' if local else 'international_swift'}.csv"
        path = os.path.join(OUT_DIR, name)
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if local:
                w.writerow(
                    [
                        "BeneficiaryName",
                        "AccountNumber",
                        "BranchCode",
                        "BankName",
                        "Amount",
                        "Currency",
                        "Reference",
                        "EmployeeId",
                    ]
                )
            else:
                w.writerow(
                    [
                        "BeneficiaryName",
                        "AccountNumber",
                        "IBAN",
                        "SWIFT_BIC",
                        "BankName",
                        "Amount",
                        "Currency",
                        "Reference",
                        "EmployeeId",
                    ]
                )
            total = Decimal(0)
            missing_branch = 0
            for emp, nm, acct, br, bank, bic, iban, c, amt, _e, _d, _s in recs:
                amount = Decimal(str(amt or 0)).quantize(Decimal("0.01"))
                total += amount
                ref = f"SALARY {emp}"[:20]
                if local:
                    branch = resolve_branch(bank, br)
                    if not branch:
                        missing_branch += 1
                    w.writerow([nm, acct, branch, bank, amount, c, ref, emp])
                else:
                    w.writerow(
                        [nm, acct, iban or "", bic or "", bank, amount, c, ref, emp]
                    )
        written.append((ccy, path, len(recs), total, missing_branch if local else 0))

    print(f"output dir: {OUT_DIR}\n")
    for ccy, path, n, total, miss in written:
        print(
            f"  {ccy}  n={n:<5} total={total:>18,.2f}  -> {os.path.basename(path)}"
            + (f"   [{miss} still missing branch code]" if miss else "")
        )


if __name__ == "__main__":
    main()
