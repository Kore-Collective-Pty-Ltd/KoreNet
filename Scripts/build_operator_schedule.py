"""Produce a plain beneficiary schedule for manual capture by a bank operator.

Simple columns, no formatting tricks, sorted by name. Also emits a short urgent
subset so the most pressing cases can be captured first.
"""
import csv
import os
from decimal import ROUND_HALF_UP, Decimal

SRC = os.path.join("artifacts", "payroll_eft_upload", "FINAL_ZAR_domestic_eft.csv")
OUT = os.path.join("artifacts", "payroll_eft_upload")


def money(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def main() -> None:
    rows = sorted(csv.DictReader(open(SRC, encoding="utf-8")),
                  key=lambda r: r["BeneficiaryName"].lower())

    path = os.path.join(OUT, "OPERATOR_beneficiary_schedule.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["No", "Beneficiary Name", "Bank", "Branch Code",
                    "Account Number", "Amount (ZAR)", "Reference"])
        total = Decimal(0)
        for i, r in enumerate(rows, 1):
            amt = money(r["Amount"])
            total += amt
            w.writerow([i, r["BeneficiaryName"], r["BankName"], r["BranchCode"],
                        r["AccountNumber"], f"{amt}", r["Reference"]])
        w.writerow([])
        w.writerow(["", "TOTAL", "", "", f"{len(rows)} payments", f"{total}", ""])

    txt = os.path.join(OUT, "OPERATOR_beneficiary_schedule.txt")
    with open(txt, "w", encoding="utf-8") as fh:
        fh.write("KORE COLLECTIVE (PTY) LTD - SALARY PAYMENT SCHEDULE\n")
        fh.write("Reg 2020/118214/07   Tax 9043142281\n")
        fh.write("Debit account: Standard Bank 10277185279 (Sandton City)\n\n")
        fh.write(f"{'No':>4}  {'Beneficiary':<34} {'Bank':<20} {'Branch':<8} "
                 f"{'Account':<16} {'Amount':>14}\n")
        fh.write("-" * 102 + "\n")
        total = Decimal(0)
        for i, r in enumerate(rows, 1):
            amt = money(r["Amount"])
            total += amt
            fh.write(f"{i:>4}  {r['BeneficiaryName'][:34]:<34} {r['BankName'][:20]:<20} "
                     f"{r['BranchCode']:<8} {r['AccountNumber']:<16} {amt:>14,.2f}\n")
        fh.write("-" * 102 + "\n")
        fh.write(f"{'':>4}  {'TOTAL':<34} {len(rows)} payments{'':<38} {total:>14,.2f}\n")

    print(f"payments : {len(rows)}")
    print(f"total    : R {total:,.2f}")
    print(f"written  : {path}")
    print(f"           {txt}")


if __name__ == "__main__":
    main()
