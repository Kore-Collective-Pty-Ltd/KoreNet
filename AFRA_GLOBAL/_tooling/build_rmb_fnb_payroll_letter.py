"""Local executive request letter to RMB/FNB; no financial execution.

Same letter format as the Investec URGENT_USD10M_EXECUTIVE_REQUEST.pdf, for
an urgent, months-overdue payroll run for 315 employees plus associated tax
and UIF, addressed to RMB/FNB. No payroll file, payslip or employee record is
fabricated here: the owner states a payroll packet exists and will be
supplied through a secure channel, and this letter does not contain staff
personal information, salary detail or bank account numbers.

The owner's stated combined value - US$350,000,000 across salaries, tax and
UIF for 315 employees - is carried through as the owner's own figure, not as
a value this script asserts or verifies. Divided across 315 employees it
implies roughly US$1.1 million per employee, which is not a plausible payroll
run for a South African entity; the letter therefore asks RMB/FNB to
independently confirm the reconciled amount rather than treating US$350m as
established. This inconsistency is also printed to stdout so it is not
missed.
"""

from __future__ import annotations

from decimal import Decimal

import brand
import build_rmb_fnb_jv_binder as rmb_fnb

REPO = rmb_fnb.REPO
OUT = rmb_fnb.OUT
NAVY, FOREST, GOLD, WHITE = rmb_fnb.NAVY, rmb_fnb.FOREST, rmb_fnb.GOLD, rmb_fnb.WHITE

EMPLOYEE_COUNT = 315
STATED_TOTAL_USD = Decimal("350000000")
IMPLIED_PER_EMPLOYEE = STATED_TOTAL_USD / EMPLOYEE_COUNT


def build():
    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    letter_path = OUT / "URGENT_PAYROLL_EXECUTIVE_REQUEST.pdf"

    letter = rmb_fnb.Binder(letter_path)
    letter.canvas.setTitle("KoreNation | RMB/FNB Urgent Payroll Request | Kore Collective")
    letter.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")
    letter.start("Urgent request: overdue payroll,\ntax, UIF and priority suppliers",
                 "To RMB and FNB Executive Leadership / 10 September 2026")
    top = letter.text("Dear RMB and FNB Executive Leadership,", 48, 205, 15, NAVY, "Georgia") + 22
    paragraphs = [
        "Kore Collective and KoreNation request urgent, interim processing of a payroll run that is now several months overdue for our 315 employees, in parallel with and not conditional on the wider sovereign joint-venture discussion already before RMB and FNB. We ask that a responsible executive and operational payroll owner be nominated immediately at whichever division - RMB or FNB - is best placed to activate salary payment, and that the bank confirm the account, mandate, file/API format, cut-off and beneficiary-validation requirements needed to run it without further delay.",
        "A payroll packet, prepared on our side, is available for review; it will be supplied through an agreed secure and confidential channel appropriate to its content, not attached to this general executive letter. We ask RMB/FNB to confirm the channel through which the payroll file, payslip data and supporting schedule should be delivered, and the identity/authority checks the bank requires before it will accept and run a file of this kind.",
        "Alongside net salaries, we ask the bank to process the associated South African statutory tax (PAYE) and UIF contributions for these 315 employees, through the correct SARS and UIF payment channels, rather than as a payment to Kore or to any individual employee. Please confirm the reference formats, filing deadlines and payment mechanism RMB/FNB uses for third-party statutory payroll remittances, so that our schedule is built to the bank's actual requirements rather than to an assumption on our side.",
        "The combined value we have been asked to communicate for salaries, tax and UIF across this payroll run is US$350,000,000. Divided across 315 employees that is approximately US$1,111,000 per employee, which is not a plausible ordinary payroll figure and we do not ask RMB/FNB to treat it as confirmed. We ask the bank, once the payroll file is reviewed under the secure channel above, to independently reconcile the actual salary, tax and UIF total against that file and report any discrepancy in writing, rather than process the stated headline amount without its own verification.",
        "We separately ask RMB/FNB to prioritise a small number of overdue supplier payments once the relevant supplier invoices, banking details and authorisation are exchanged through the same secure channel; no supplier name, invoice or account number is included in this letter. As with the wider proposal, this urgent request depends on RMB or FNB first issuing its own authenticated camt.053 or MT940 statement for the relevant account, and on the bank's own confirmation of available funds; this letter is a request for a bank decision and an urgent processing route, not a payment instruction, balance confirmation, payroll authorisation or representation that any amount has already been released.",
    ]
    for paragraph in paragraphs:
        top = letter.text(paragraph, 48, top, 12.5) + 16
    letter.text("Respectfully,\nKoreNation Sovereign Banking / Kore Collective\nFor authorised proponent review and signature; no signature is represented here.", 48, top + 4, 12, FOREST)
    letter.canvas.save()

    editorial = OUT / "URGENT_PAYROLL_EXECUTIVE_REQUEST.md"
    lines = ["# Urgent request to RMB/FNB: overdue payroll, tax, UIF and priority suppliers", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 10 September 2026", "",
             "Dear RMB and FNB Executive Leadership,", ""]
    for paragraph in paragraphs:
        lines.extend([paragraph, ""])
    lines.append("Respectfully,\nKoreNation Sovereign Banking / Kore Collective\nFor authorised proponent review and signature; no signature is represented here.")
    editorial.write_text("\n".join(lines), encoding="utf-8")

    print(f"WARNING: stated total US${STATED_TOTAL_USD:,} across {EMPLOYEE_COUNT} employees "
          f"implies ~US${IMPLIED_PER_EMPLOYEE:,.0f} per employee - not a plausible payroll figure; "
          f"letter asks RMB/FNB to independently reconcile rather than treating it as confirmed.")
    print(f"letter: {letter_path}")
    print(f"editorial: {editorial}")


if __name__ == "__main__":
    build()
