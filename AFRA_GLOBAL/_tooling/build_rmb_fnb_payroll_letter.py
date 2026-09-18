"""Local executive request letter to RMB/FNB; no financial execution.

Same letter format as the Investec URGENT_USD10M_EXECUTIVE_REQUEST.pdf, for
an urgent, months-overdue payroll run for 315 employees plus associated tax
and UIF, addressed to RMB/FNB. No payroll file, payslip or employee record is
fabricated here: the owner states a payroll packet exists and will be
supplied through a secure channel, and this letter does not contain staff
personal information, salary detail or bank account numbers.

The owner has clarified that US$350,000,000 is a proposed credit line, not a
payroll total: its intended uses are (a) covering the overdue payroll/tax/
UIF/supplier bills and (b) funding the cost of independently securing the
ACE-related asset portfolio described in the wider JV proposal (title,
custody, technical verification, insurance, legal work). The letter carries
that figure and its two stated uses through as the owner's own proposal, not
as a value this script asserts, quotes or verifies - facility size, pricing,
security and permitted uses remain for RMB/FNB to confirm.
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


def build():
    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    letter_path = OUT / "URGENT_PAYROLL_EXECUTIVE_REQUEST.pdf"

    letter = rmb_fnb.Binder(letter_path)
    letter.canvas.setTitle("KoreNation | RMB/FNB Urgent Payroll Request | Kore Collective")
    letter.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")
    letter.start("Urgent request: overdue payroll,\ntax, UIF and an ACE-related credit line",
                 "To RMB and FNB Executive Leadership / 10 September 2026")
    top = letter.text("Dear RMB and FNB Executive Leadership,", 48, 205, 15, NAVY, "Georgia") + 22
    page_one = [
        "Kore Collective and KoreNation request urgent, interim processing of a payroll run that is now several months overdue for our 315 employees, in parallel with and not conditional on the wider sovereign joint-venture discussion already before RMB and FNB. We ask that a responsible executive and operational payroll owner be nominated immediately at whichever division - RMB or FNB - is best placed to activate salary payment, and that the bank confirm the account, mandate, file/API format, cut-off and beneficiary-validation requirements needed to run it without further delay.",
        "A payroll packet, prepared on our side, is available for review; it will be supplied through an agreed secure and confidential channel appropriate to its content, not attached to this general executive letter. We ask RMB/FNB to confirm the channel through which the payroll file, payslip data and supporting schedule should be delivered, and the identity/authority checks the bank requires before it will accept and run a file of this kind.",
        "Alongside net salaries, we ask the bank to process the associated South African statutory tax (PAYE) and UIF contributions for these 315 employees, through the correct SARS and UIF payment channels, rather than as a payment to Kore or to any individual employee. Please confirm the reference formats, filing deadlines and payment mechanism RMB/FNB uses for third-party statutory payroll remittances, so that our schedule is built to the bank's actual requirements rather than to an assumption on our side.",
    ]
    for paragraph in page_one:
        top = letter.text(paragraph, 48, top, 12.5) + 16

    letter.start("The proposed US$350 million credit line", "To RMB and FNB Executive Leadership / 10 September 2026, continued")
    top = 177
    page_two = [
        "US$350,000,000 is proposed as a credit line, not a payroll amount, and is not requested as a single cash release. It is intended to cover two separate categories of cost once drawn: first, the overdue payroll, PAYE, UIF and priority supplier bills described on the preceding page; second, the cost of independently securing the ACE-related portfolio described in the wider sovereign JV proposal - title verification, custody, technical and resource reporting, insurance and legal work needed before any of those assets can be admitted at the values claimed for them.",
        "Neither the total facility size nor the split between these two uses is confirmed by RMB/FNB, and we ask the bank to quote its own terms - pricing, tenor, security, conditions precedent and permitted uses - rather than treat US$350,000,000 as an accepted commitment. The immediate payroll, tax and UIF bills on the preceding page should not wait for agreement on this wider facility.",
        "We separately ask RMB/FNB to prioritise a small number of overdue supplier payments once the relevant supplier invoices, banking details and authorisation are exchanged through the same secure channel; no supplier name, invoice or account number is included in this letter. As with the wider proposal, this urgent request depends on RMB or FNB first issuing its own authenticated camt.053 or MT940 statement for the relevant account, and on the bank's own confirmation of available funds or facility terms; this letter is a request for a bank decision and an urgent processing route, not a payment instruction, balance confirmation, credit approval or representation that any amount has already been released.",
    ]
    for paragraph in page_two:
        top = letter.text(paragraph, 48, top, 12.5) + 16
    letter.text("Respectfully,\nKoreNation Sovereign Banking / Kore Collective\nFor authorised proponent review and signature; no signature is represented here.", 48, top + 4, 12, FOREST)
    letter.canvas.save()
    paragraphs = page_one + page_two


    editorial = OUT / "URGENT_PAYROLL_EXECUTIVE_REQUEST.md"
    lines = ["# Urgent request to RMB/FNB: overdue payroll, tax, UIF and an ACE-related credit line", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 10 September 2026", "",
             "Dear RMB and FNB Executive Leadership,", ""]
    for paragraph in paragraphs:
        lines.extend([paragraph, ""])
    lines.append("Respectfully,\nKoreNation Sovereign Banking / Kore Collective\nFor authorised proponent review and signature; no signature is represented here.")
    editorial.write_text("\n".join(lines), encoding="utf-8")

    print(f"NOTE: US${STATED_TOTAL_USD:,} is framed as a proposed credit line covering (a) overdue "
          f"payroll/tax/UIF/supplier bills for {EMPLOYEE_COUNT} employees and (b) ACE asset-securing "
          f"costs - not a per-employee payroll figure. Facility size and terms remain for RMB/FNB "
          f"to confirm; letter asks the bank to quote rather than treat it as accepted.")
    print(f"letter: {letter_path}")
    print(f"editorial: {editorial}")


if __name__ == "__main__":
    build()
