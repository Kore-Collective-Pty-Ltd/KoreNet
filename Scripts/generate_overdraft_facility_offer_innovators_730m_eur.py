#!/usr/bin/env python3
"""Generate an Overdraft Facility OFFER pack (PDF).

This is a CONDITIONAL COMMERCIAL OFFER from Kore Collective (Pty) Ltd (the
Offeror/Lender) to Innovators & Trail Blazers Holdings (the Borrower). It is an
offer that the Borrower must accept in writing; it takes effect only on
acceptance and satisfaction of the conditions precedent.

IMPORTANT: This document is an OFFER only. It is NOT a confirmation of
available funds, NOT a deposit or proof of deposit, NOT a drawdown, and NOT a
statement that the facility is live. It creates no obligation until accepted
and the conditions precedent are met. Financial terms that are not yet
confirmed are shown as bracketed placeholders [TO BE CONFIRMED] rather than
invented.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#0B1F3A")
NAVY_LIGHT = colors.HexColor("#16335C")
GOLD = colors.HexColor("#C6A15B")
GOLD_LIGHT = colors.HexColor("#E4D2A6")
INK = colors.HexColor("#1A1A1A")
SLATE = colors.HexColor("#4A5568")
PAPER = colors.HexColor("#FBFAF6")
LINE = colors.HexColor("#D8D2C2")

# ---- Known facts ----------------------------------------------------------
OFFEROR = "Kore Collective (Pty) Ltd"
OFFEROR_REG = "Reg 2020/118214/07"
OFFEROR_ADDR = "70 Kruger St, President Park AH, Midrand, 1685, South Africa"
OFFEROR_EMAIL = "bryan@korecollective.co.za"
CEO_NAME = "Bryan Wayne Maiden"
CEO_TITLE = "Chief Executive Officer"
NCRCP = "NCRCP5973"
BORROWER = "Innovators & Trail Blazers Holdings"
ACCOUNT_NO = "020739273"
BANK = "Standard Bank"
BRANCH = "011842"
SWIFT = "SBZAZAJJ"
CURRENCY = "EUR"
AMOUNT_NUM = "730,000,000.00"
AMOUNT_WORDS = "Seven Hundred and Thirty Million euro"
CONTACT = "operations@korenet.cloud"

TODAY_DT = datetime.now(timezone.utc)
TODAY = TODAY_DT.strftime("%d %B %Y")
EXPIRY = (TODAY_DT + timedelta(days=30)).strftime("%d %B %Y")
YEAR = TODAY_DT.strftime("%Y")
REF = f"KC-OFR-OD-{TODAY_DT.strftime('%Y%m%d')}-INOTRAH"

TBC = "[TO BE CONFIRMED]"


def _styles():
    base = getSampleStyleSheet()
    s = {}
    s["brand"] = ParagraphStyle("brand", parent=base["Normal"], fontName="Helvetica-Bold",
                                fontSize=26, textColor=GOLD, alignment=TA_CENTER, leading=30)
    s["csub"] = ParagraphStyle("csub", parent=base["Normal"], fontName="Helvetica", fontSize=11,
                               textColor=colors.white, alignment=TA_CENTER, leading=16)
    s["ctitle"] = ParagraphStyle("ctitle", parent=base["Normal"], fontName="Helvetica-Bold",
                                 fontSize=20, textColor=colors.white, alignment=TA_CENTER, leading=25)
    s["cgold"] = ParagraphStyle("cgold", parent=base["Normal"], fontName="Helvetica-Bold",
                                fontSize=15, textColor=GOLD_LIGHT, alignment=TA_CENTER, leading=19)
    s["h1"] = ParagraphStyle("h1", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=13,
                             textColor=NAVY, leading=17, spaceBefore=12, spaceAfter=5)
    s["body"] = ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica", fontSize=10,
                               textColor=INK, leading=15, alignment=TA_JUSTIFY, spaceAfter=6)
    s["bullet"] = ParagraphStyle("bullet", parent=s["body"], leftIndent=14, spaceAfter=3)
    s["cell"] = ParagraphStyle("cell", parent=base["Normal"], fontName="Helvetica", fontSize=9.5,
                               textColor=INK, leading=13)
    s["cellh"] = ParagraphStyle("cellh", parent=base["Normal"], fontName="Helvetica-Bold",
                                fontSize=9.5, textColor=colors.white, leading=13)
    s["small"] = ParagraphStyle("small", parent=base["Normal"], fontName="Helvetica", fontSize=8,
                                textColor=SLATE, leading=11, alignment=TA_JUSTIFY)
    s["notice"] = ParagraphStyle("notice", parent=base["Normal"], fontName="Helvetica-Bold",
                                 fontSize=9, textColor=NAVY, leading=13, alignment=TA_JUSTIFY)
    s["sig"] = ParagraphStyle("sig", parent=base["Normal"], fontName="Helvetica", fontSize=9.5,
                              textColor=INK, leading=18)
    return s


ST = _styles()


def _cover_bg(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(NAVY)
    canvas.rect(0, 0, w, h, fill=1, stroke=0)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 6 * mm, w, 6 * mm, fill=1, stroke=0)
    canvas.rect(0, 0, w, 6 * mm, fill=1, stroke=0)
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(0.7)
    canvas.rect(16 * mm, 16 * mm, w - 32 * mm, h - 32 * mm, stroke=1, fill=0)
    canvas.restoreState()


def _body_bg(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 16 * mm, w, 16 * mm, fill=1, stroke=0)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 16.8 * mm, w, 0.8 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 10)
    canvas.drawString(18 * mm, h - 11 * mm, "Kore Collective (Pty) Ltd  \u2022  Overdraft Facility Offer")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GOLD_LIGHT)
    canvas.drawRightString(w - 18 * mm, h - 11 * mm, f"Ref {REF}")
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 14 * mm, w - 18 * mm, 14 * mm)
    canvas.setFillColor(SLATE)
    canvas.setFont("Helvetica", 7.3)
    canvas.drawString(18 * mm, 9.5 * mm,
                      "OFFER \u2014 subject to acceptance & conditions precedent. Not a confirmation of "
                      "funds, deposit, or drawdown.")
    canvas.drawRightString(w - 18 * mm, 9.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _terms_table(rows):
    data = [[Paragraph(k, ST["cellh"]), Paragraph(v, ST["cell"])] for k, v in rows]
    t = Table(data, colWidths=[52 * mm, 115 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), NAVY_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("ROWBACKGROUNDS", (1, 0), (1, -1), [PAPER, colors.white]),
    ]))
    return t


def build(out_dir: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"Overdraft_Facility_Offer_{BORROWER.split()[0]}_730M_EUR_{TODAY_DT.strftime('%Y%m%d')}.pdf")
    doc = BaseDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                          topMargin=22 * mm, bottomMargin=18 * mm,
                          title="Overdraft Facility Offer", author=OFFEROR,
                          subject=f"Conditional overdraft facility offer to {BORROWER}")
    fc = Frame(0, 0, *A4, id="c", leftPadding=30 * mm, rightPadding=30 * mm,
               topPadding=42 * mm, bottomPadding=42 * mm)
    fb = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="b")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[fc], onPage=_cover_bg),
        PageTemplate(id="body", frames=[fb], onPage=_body_bg),
    ])

    story = []
    # Cover
    story += [
        Spacer(1, 4 * mm),
        Paragraph("KoreNation", ST["brand"]),
        Paragraph(OFFEROR, ST["csub"]),
        Paragraph(f"Registered Credit Provider \u2022 {NCRCP}", ST["csub"]),
        Spacer(1, 22 * mm),
        Paragraph("OVERDRAFT FACILITY OFFER", ST["ctitle"]),
        Spacer(1, 4 * mm),
        Paragraph("Conditional offer \u2014 subject to written acceptance", ST["csub"]),
        Spacer(1, 16 * mm),
        Paragraph("Offered to", ST["csub"]),
        Spacer(1, 2 * mm),
        Paragraph(BORROWER, ST["cgold"]),
        Spacer(1, 6 * mm),
        Paragraph(f"{CURRENCY} {AMOUNT_NUM}", ST["cgold"]),
        Spacer(1, 26 * mm),
        Paragraph(f"Reference: {REF}", ST["csub"]),
        Paragraph(f"Date of offer: {TODAY}", ST["csub"]),
        Paragraph(f"Offer valid until: {EXPIRY}", ST["csub"]),
        Spacer(1, 3 * mm),
        Paragraph("CONFIDENTIAL", ST["csub"]),
    ]
    story.append(PageBreak())
    story[-1] = PageBreak()
    # switch template
    from reportlab.platypus import NextPageTemplate
    story.insert(len(story) - 1, NextPageTemplate("body"))

    # Letter
    story.append(Paragraph("Letter of offer", ST["h1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    story.append(Paragraph(f"Date: {TODAY}", ST["body"]))
    story.append(Paragraph(f"To: The Directors, {BORROWER} (the \u201cBorrower\u201d)", ST["body"]))
    story.append(Paragraph(f"From: {OFFEROR} ({OFFEROR_REG}), a registered credit provider ({NCRCP}) "
                           f"(the \u201cOfferor\u201d)", ST["body"]))
    story.append(Paragraph(f"Registered address: {OFFEROR_ADDR}", ST["body"]))
    story.append(Paragraph(f"Reference: {REF}", ST["body"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Dear Sirs / Mesdames,", ST["body"]))
    story.append(Paragraph(
        f"<b>Offer of an overdraft facility of up to {CURRENCY} {AMOUNT_NUM} "
        f"({AMOUNT_WORDS})</b>", ST["body"]))
    story.append(Paragraph(
        f"We are pleased to <b>offer</b> to the Borrower an overdraft facility (the \u201cFacility\u201d) on "
        f"the principal terms set out in the Schedule below. This letter is an <b>offer only</b>. The "
        f"Facility is <b>not in force</b> and no amount is available for drawing unless and until (i) the "
        f"Borrower accepts this offer in writing by signing and returning the Acceptance below, and (ii) all "
        f"the Conditions Precedent have been satisfied to the Offeror's reasonable satisfaction.",
        ST["body"]))
    story.append(Paragraph(
        f"The Facility, if accepted and activated, would be made available in connection with the Borrower's "
        f"designated account no. {ACCOUNT_NO} at {BANK} (branch {BRANCH}, SWIFT {SWIFT}). The operation of "
        f"any overdraft on that account remains subject to {BANK}'s own mandate, terms and consent; nothing "
        f"in this letter binds {BANK} or confirms that funds are, or will be, on deposit.",
        ST["body"]))
    story.append(Paragraph(
        f"<b>Source of funding.</b> On the Borrower's acceptance and satisfaction of the Conditions "
        f"Precedent, the Offeror intends to fund the Facility from a ring-fenced (cordoned) allocation within "
        f"the Offeror's own liquidity pool maintained at {BANK}. That allocation would be set aside by the "
        f"Offeror to support drawings under the Facility. This is a funding arrangement of the Offeror; it "
        f"does not place any amount into the Borrower's account, and it is subject to {BANK}'s arrangements "
        f"and confirmation. It is not, and must not be represented as, funds already credited to or held for "
        f"the Borrower.",
        ST["body"]))

    # Schedule of terms
    story.append(Paragraph("Schedule 1 \u2014 Principal terms", ST["h1"]))
    story.append(_terms_table([
        ("Offeror / Lender", f"{OFFEROR} ({OFFEROR_REG})"),
        ("Credit provider registration", f"Registered credit provider with the National Credit Regulator, "
                                         f"{NCRCP} (Category: Credit Provider) \u2014 see Annexes A and B"),
        ("Borrower", BORROWER),
        ("Facility type", "Overdraft facility (uncommitted / on-demand unless otherwise agreed)"),
        ("Facility limit", f"{CURRENCY} {AMOUNT_NUM} ({AMOUNT_WORDS})"),
        ("Currency", CURRENCY),
        ("Designated account", f"{ACCOUNT_NO} \u2014 {BANK}, branch {BRANCH}, SWIFT {SWIFT}"),
        ("Source of funding", f"Ring-fenced (cordoned) allocation within the Offeror's liquidity pool "
                             f"maintained at {BANK}, set aside on activation (subject to {BANK} "
                             f"confirmation) {TBC}"),
        ("Purpose", f"General corporate / working-capital purposes {TBC}"),
        ("Availability period", f"{TBC} (proposed 12 months from activation, renewable on review)"),
        ("Interest on drawn balances", f"{TBC} per annum, calculated on daily debit balances"),
        ("Commitment / facility fee", TBC),
        ("Security / support", f"{TBC} (e.g. guarantee, cession, or clean, as agreed)"),
        ("Repayment", "On demand; debit balances to be cleared per the agreed terms"),
        ("Governing law", f"Laws of the Republic of South Africa {TBC}"),
        ("Offer validity", f"This offer lapses if not accepted by {EXPIRY}"),
    ]))
    story.append(Paragraph(
        f"Items marked {TBC} must be confirmed by the Offeror and agreed with the Borrower before the "
        f"Facility can be activated. They are shown as placeholders and are not yet binding.", ST["small"]))

    # Conditions precedent
    story.append(Paragraph("Schedule 2 \u2014 Conditions precedent", ST["h1"]))
    for b in [
        "The Borrower's signed written acceptance of this offer (the Acceptance below).",
        "Satisfactory completion of the Offeror's KYC, AML/CFT and sanctions due diligence on the Borrower "
        "and its beneficial owners.",
        "A certified board resolution of the Borrower authorising the Facility and the signatory.",
        f"Confirmation of the account mandate for account {ACCOUNT_NO} at {BANK}, and any consent required "
        f"from {BANK} for an overdraft to operate on that account.",
        "Execution of the definitive facility agreement and any agreed security documents.",
        "No material adverse change in the Borrower's circumstances between the date of this offer and "
        "activation.",
    ]:
        story.append(Paragraph(f"\u2022&nbsp;&nbsp;{b}", ST["bullet"]))

    # Annexes
    story.append(Paragraph("Annexes", ST["h1"]))
    story.append(Paragraph(
        f"The following are attached to and form part of this pack, evidencing the Offeror's standing as a "
        f"registered credit provider:", ST["body"]))
    for b in [
        f"<b>Annex A</b> \u2014 NCR Registration Certificate ({NCRCP}), issued by the National Credit "
        f"Regulator (Republic of South Africa).",
        f"<b>Annex B</b> \u2014 Authorisation to Use NCR Licence {NCRCP}, signed by the {CEO_TITLE} of "
        f"{OFFEROR}.",
        f"<b>Annex C</b> \u2014 Regulatory Compliance Pack ({OFFEROR}), covering corporate and governance "
        f"documents, FICA identification and verification, and NCR registration documentation.",
    ]:
        story.append(Paragraph(f"\u2022&nbsp;&nbsp;{b}", ST["bullet"]))

    # Important notices
    story.append(Paragraph("Important notices", ST["h1"]))
    story.append(Paragraph(
        "This letter is an offer to provide a facility and nothing more. It is <b>not</b> a confirmation "
        "that any funds are available, on deposit, or credited; it is <b>not</b> a deposit, proof of "
        "funds, bank guarantee, or drawdown; and it does <b>not</b> represent that the Facility is live. "
        "It must not be presented to any third party as evidence of available funds or of a completed "
        "credit. It creates no legal obligation on the Offeror until the offer is accepted and the "
        "Conditions Precedent are satisfied, and even then only on the terms of the definitive facility "
        "agreement.", ST["notice"]))

    # Acceptance
    story.append(Paragraph("Acceptance by the Borrower", ST["h1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    story.append(Paragraph(
        f"We, {BORROWER}, having read and understood this letter of offer and its Schedules, <b>accept</b> "
        f"the offer of the Facility on the terms set out above, subject to the Conditions Precedent and the "
        f"definitive facility agreement.", ST["body"]))
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("Signed for and on behalf of the Borrower:", ST["sig"]))
    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph("Signature: ______________________________________", ST["sig"]))
    story.append(Paragraph("Name: __________________________________________", ST["sig"]))
    story.append(Paragraph("Position: _______________________________________", ST["sig"]))
    story.append(Paragraph("Date: ___________________________________________", ST["sig"]))
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("Signed for and on behalf of the Offeror, " + OFFEROR + ":", ST["sig"]))
    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph("Signature: ______________________________________", ST["sig"]))
    story.append(Paragraph(f"Name: {CEO_NAME}", ST["sig"]))
    story.append(Paragraph(f"Position: {CEO_TITLE}", ST["sig"]))
    story.append(Paragraph("Date: ___________________________________________", ST["sig"]))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(
        f"Please return the signed Acceptance to {OFFEROR} at {OFFEROR_EMAIL}. This document is a draft "
        f"offer for review; financial terms marked {TBC} must be confirmed before issue.", ST["small"]))

    doc.build(story)
    return path


def merge_pack(offer_pdf: str, annexes: list[str], out_dir: str) -> str:
    """Merge the offer with the NCR annex PDFs into a single combined pack."""
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for src in [offer_pdf, *annexes]:
        if not os.path.exists(src):
            print(f"  ! annex missing, skipped: {src}")
            continue
        for page in PdfReader(src).pages:
            writer.add_page(page)
    combined = os.path.join(
        out_dir,
        f"Overdraft_Facility_Offer_PACK_{BORROWER.split()[0]}_730M_EUR_{TODAY_DT.strftime('%Y%m%d')}.pdf",
    )
    with open(combined, "wb") as fh:
        writer.write(fh)
    return combined


if __name__ == "__main__":
    import sys

    out = "docs/facilities/innovators_overdraft_730m_eur"
    offer = build(out)
    print(f"Offer: {offer} ({os.path.getsize(offer):,} bytes)")

    # Annexes: the genuine NCR certificate + signed authorisation letter (paths
    # may be passed on the command line; defaults point at the uploaded files).
    default_annexes = [
        r"C:\Users\BryanMaiden\Downloads\NCR Certificate 2 (1).pdf",
        r"C:\Users\BryanMaiden\Downloads\Kore_Collective_NCR_Letter_Signed.pdf",
        r"C:\Users\BryanMaiden\Downloads\Kore_Collective_Regulatory_Pack_Signed.pdf",
    ]
    annexes = sys.argv[1:] if len(sys.argv) > 1 else default_annexes
    combined = merge_pack(offer, annexes, out)
    print(f"Combined pack: {combined} ({os.path.getsize(combined):,} bytes)")
