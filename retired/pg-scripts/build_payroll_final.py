"""Final payroll build: collapse same-name double enrolments, keep genuine shared accounts.

A duplicate is (account_number, normalised name). Different people sharing one account
are preserved as separate payment lines. Read-only against CRM; writes upload CSVs.
"""

import csv
import os
import re
import subprocess
from collections import OrderedDict, defaultdict
from decimal import ROUND_HALF_UP, Decimal

import psycopg2

OUT = os.path.join("artifacts", "payroll_eft_upload")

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
    "african bank": "430000",
    "tymebank": "678910",
    "bidvest bank": "462005",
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

UIF_CEILING = Decimal("17712.00")


def money(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def norm_name(n: str) -> str:
    return re.sub(r"[^a-z]", "", (n or "").lower())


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
        """SELECT employee_id, full_name, account_number, branch_code, bank_name,
                  swift_bic, iban, currency, salary_usd
           FROM public.crm_payroll_employees
           WHERE status = 'ACTIVE'
           ORDER BY currency, full_name"""
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    kept = OrderedDict()
    dropped = []
    for r in rows:
        key = (r[2], norm_name(r[1]))
        if key in kept:
            prev = kept[key]
            loser, winner = (prev, r) if money(r[8]) > money(prev[8]) else (r, prev)
            dropped.append(loser)
            kept[key] = winner
        else:
            kept[key] = r

    by_ccy = defaultdict(list)
    for r in kept.values():
        by_ccy[r[7] or "UNKNOWN"].append(r)

    os.makedirs(OUT, exist_ok=True)
    summary = []
    for ccy, recs in sorted(by_ccy.items()):
        local = ccy == "ZAR"
        ready, held = [], []
        for emp, nm, acct, br, bank, bic, iban, c, amt in recs:
            amount = money(amt)
            ref = f"SALARY {emp}"[:20]
            if local:
                branch = branch_for(bank, br)
                row = [nm, acct, branch, bank, amount, c, ref, emp]
                (ready if branch else held).append(row)
            else:
                ready.append(
                    [nm, acct, iban or "", bic or "", bank, amount, c, ref, emp]
                )

        hdr = (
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
            if local
            else [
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
        fn = f"FINAL_{ccy}_{'domestic_eft' if local else 'international_swift'}.csv"
        with open(os.path.join(OUT, fn), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(hdr)
            w.writerows(ready)
        if held:
            with open(
                os.path.join(OUT, f"HELD_{ccy}_no_branch_code.csv"),
                "w",
                newline="",
                encoding="utf-8",
            ) as fh:
                w = csv.writer(fh)
                w.writerow(hdr)
                w.writerows(held)
        total = sum(r[4] if local else r[5] for r in ready)
        summary.append((ccy, fn, len(ready), total, len(held)))

    with open(
        os.path.join(OUT, "REMOVED_duplicate_enrolments.csv"),
        "w",
        newline="",
        encoding="utf-8",
    ) as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "EmployeeId",
                "FullName",
                "AccountNumber",
                "BankName",
                "Amount",
                "Currency",
            ]
        )
        for r in dropped:
            w.writerow([r[0], r[1], r[2], r[4], money(r[8]), r[7]])

    zar = [r for r in kept.values() if r[7] == "ZAR"]
    tot_gross = sum(money(r[8]) for r in zar)
    uif = sum(money(min(money(r[8]), UIF_CEILING) * Decimal("0.01")) for r in zar)
    sdl = sum(money(money(r[8]) * Decimal("0.01")) for r in zar)
    with open(
        os.path.join(OUT, "FINAL_STATUTORY_sars_uif_sdl.csv"),
        "w",
        newline="",
        encoding="utf-8",
    ) as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "EmployeeId",
                "FullName",
                "Gross",
                "UIF_Employee",
                "UIF_Employer",
                "SDL_Employer",
                "PAYE",
            ]
        )
        for r in zar:
            g = money(r[8])
            u = money(min(g, UIF_CEILING) * Decimal("0.01"))
            w.writerow(
                [
                    r[0],
                    r[1],
                    g,
                    u,
                    u,
                    money(g * Decimal("0.01")),
                    "REQUIRES_SARS_TAX_TABLE",
                ]
            )
        w.writerow([])
        w.writerow(["TOTALS", "", tot_gross, uif, uif, sdl, ""])

    print(f"source rows            : {len(rows)}")
    print(f"same-name duplicates   : {len(dropped)} removed")
    print(f"payable records        : {len(kept)}\n")
    for ccy, fn, n, total, held in summary:
        print(
            f"  {ccy}  n={n:<4} total={total:>16,.2f}  {fn}"
            + (f"   [{held} held - no branch code]" if held else "")
        )
    print(
        f"\nZAR statutory: UIF {uif * 2:,.2f} (ee+er)   SDL {sdl:,.2f}"
        f"   -> SARS {uif * 2 + sdl:,.2f} excl PAYE"
    )


if __name__ == "__main__":
    main()
