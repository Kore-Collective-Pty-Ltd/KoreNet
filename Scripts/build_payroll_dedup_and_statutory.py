"""Deduplicate the ZAR payroll EFT file and build the SARS/UIF/SDL statutory schedule.

Read-only against CRM output; writes CSVs for manual upload at the bank.
Statutory basis: UIF 1% employee + 1% employer capped at R177.12 each (R17,712 ceiling);
SDL 1% of gross. PAYE is NOT computed - it needs SARS tax tables plus each employee's
tax number and rebate/age status, which are not in the CRM.
"""
import csv
import os
from collections import OrderedDict
from decimal import ROUND_HALF_UP, Decimal

SRC = os.path.join("artifacts", "payroll_eft_upload", "payroll_ZAR_domestic_eft.csv")
OUT = os.path.join("artifacts", "payroll_eft_upload")

# Derived from the bracketed BIC hint in placeholder bank names.
BRANCH_BY_HINT = {
    "FIRN": "250655", "FNBP": "250655", "FNBO": "250655", "FRIN": "250655",
    "DISC": "679000", "IVES": "580105", "BARC": "632005", "NEDS": "198765",
    "ABSA": "632005", "CABL": "470010",
}

UIF_CEILING = Decimal("17712.00")
UIF_RATE = Decimal("0.01")
SDL_RATE = Decimal("0.01")


def money(v) -> Decimal:
    return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def fill_branch(bank: str, existing: str) -> str:
    if existing and existing.strip():
        return existing.strip()
    for hint, code in BRANCH_BY_HINT.items():
        if hint in (bank or "").upper():
            return code
    return ""


def main() -> None:
    rows = list(csv.DictReader(open(SRC, encoding="utf-8")))

    # Same account enrolled twice in CRM: keep the higher amount, never sum.
    best = OrderedDict()
    conflicts = []
    for r in rows:
        acct = r["AccountNumber"]
        if acct in best:
            prev = best[acct]
            if prev["BeneficiaryName"].strip().lower() != r["BeneficiaryName"].strip().lower():
                conflicts.append((prev, r))
            if money(r["Amount"]) > money(prev["Amount"]):
                best[acct] = r
        else:
            best[acct] = r

    deduped = list(best.values())
    for r in deduped:
        r["BranchCode"] = fill_branch(r["BankName"], r["BranchCode"])

    clean = [r for r in deduped if r["BranchCode"]]
    held = [r for r in deduped if not r["BranchCode"]]

    def write(path, recs, fields):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(recs)

    eft_fields = ["BeneficiaryName", "AccountNumber", "BranchCode", "BankName",
                  "Amount", "Currency", "Reference", "EmployeeId"]
    write(os.path.join(OUT, "READY_payroll_ZAR_dedup.csv"), clean, eft_fields)
    write(os.path.join(OUT, "HELD_missing_branch_code.csv"), held, eft_fields)

    if conflicts:
        with open(os.path.join(OUT, "REVIEW_name_conflicts.csv"), "w", newline="",
                  encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["AccountNumber", "Name_A", "Amount_A", "EmpId_A",
                        "Name_B", "Amount_B", "EmpId_B"])
            for a, b in conflicts:
                w.writerow([a["AccountNumber"], a["BeneficiaryName"], a["Amount"],
                            a["EmployeeId"], b["BeneficiaryName"], b["Amount"],
                            b["EmployeeId"]])

    # Statutory schedule over the deduplicated population.
    stat_path = os.path.join(OUT, "STATUTORY_sars_uif_sdl.csv")
    tot_gross = tot_uif_e = tot_uif_r = tot_sdl = Decimal(0)
    with open(stat_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["EmployeeId", "BeneficiaryName", "Gross", "UIF_Employee",
                    "UIF_Employer", "SDL_Employer", "PAYE"])
        for r in deduped:
            gross = money(r["Amount"])
            base = min(gross, UIF_CEILING)
            uif = money(base * UIF_RATE)
            sdl = money(gross * SDL_RATE)
            tot_gross += gross
            tot_uif_e += uif
            tot_uif_r += uif
            tot_sdl += sdl
            w.writerow([r["EmployeeId"], r["BeneficiaryName"], gross, uif, uif, sdl,
                        "REQUIRES_SARS_TAX_TABLE"])
        w.writerow([])
        w.writerow(["TOTALS", "", tot_gross, tot_uif_e, tot_uif_r, tot_sdl, ""])

    uif_total = tot_uif_e + tot_uif_r
    print(f"input rows                 : {len(rows)}")
    print(f"after dedup                : {len(deduped)}   (removed {len(rows) - len(deduped)})")
    print(f"READY to upload            : {len(clean)}")
    print(f"HELD (no branch code)      : {len(held)}")
    print(f"name conflicts for review  : {len(conflicts)}")
    print()
    print(f"gross (dedup)              : R {tot_gross:,.2f}")
    print(f"UIF total (1% ee + 1% er)  : R {uif_total:,.2f}")
    print(f"SDL (1% employer)          : R {tot_sdl:,.2f}")
    print(f"statutory payable to SARS  : R {uif_total + tot_sdl:,.2f}  (excl. PAYE)")


if __name__ == "__main__":
    main()
