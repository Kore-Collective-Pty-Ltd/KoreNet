#!/usr/bin/env python3
"""Generate an Overdraft Facility PROPOSAL / OFFER pack (PDF) for Microstart.

This is a CONDITIONAL COMMERCIAL PROPOSAL from Kore Collective (Pty) Ltd (the
Offeror / Lender) to Microstart Asia Pacific Company Ltd (the Borrower). It is
a proposal that the Borrower must accept in writing; it takes effect only on
acceptance and satisfaction of the conditions precedent.

IMPORTANT: This document is a PROPOSAL / OFFER only. It is NOT a confirmation
of available funds, NOT a deposit or proof of deposit, NOT a drawdown, and NOT
a statement that the facility is live. It creates no obligation until accepted
and the conditions precedent are met. Financial terms that are not yet
confirmed are shown as bracketed placeholders [TO BE CONFIRMED] rather than
invented. The overdraft reference supplied by the requester is embedded as the
facility reference.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    NextPageTemplate,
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
BORROWER = "Microstart Asia Pacific Company Ltd"
CONTACT = "operations@korenet.cloud"

# Overdraft reference supplied by the requester.
OD_REFERENCE = "OD-87474738-95c8-4750-bc21-b69b1e1059e3"

# ---- Confirmed facility terms (source: korenet_crm.crm_overdrafts) ---------
# Read-only from the CRM portal's own database via the live crm-portal pod.
CURRENCY = "EUR"
AMOUNT_NUM = "100,000,000,000.00"
AMOUNT_WORDS = "One Hundred Billion euro"
RECORDED_INTEREST_RATE = "5.00% per annum"
# Borrower acceptance term reported by the operator on 21 July 2026.
INTEREST_RATE = "10.00% per annum"
REVIEW_DATE = "19 July 2026"
FACILITY_EXPIRY = "19 July 2027"
OD_STATUS = "ACTIVE"
# Designated banking account is not yet set on the record (null) -> TBC.

TODAY_DT = datetime.now(timezone.utc)
TODAY = TODAY_DT.strftime("%d %B %Y")
EXPIRY = (TODAY_DT + timedelta(days=30)).strftime("%d %B %Y")
YEAR = TODAY_DT.strftime("%Y")
REF = f"KC-PROP-OD-{TODAY_DT.strftime('%Y%m%d')}-MICROSTART"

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
    canvas.drawString(18 * mm, h - 11 * mm, "Kore Collective (Pty) Ltd  \u2022  Overdraft Facility Proposal")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GOLD_LIGHT)
    canvas.drawRightString(w - 18 * mm, h - 11 * mm, f"Ref {REF}")
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 14 * mm, w - 18 * mm, 14 * mm)
    canvas.setFillColor(SLATE)
    canvas.setFont("Helvetica", 7.3)
    canvas.drawString(18 * mm, 9.5 * mm,
                      "PROPOSAL \u2014 subject to acceptance & conditions precedent. Not a confirmation of "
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
    path = os.path.join(
        out_dir,
        f"Overdraft_Facility_Proposal_Microstart_{TODAY_DT.strftime('%Y%m%d')}.pdf",
    )
    doc = BaseDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                          topMargin=22 * mm, bottomMargin=18 * mm,
                          title="Overdraft Facility Proposal", author=OFFEROR,
                          subject=f"Conditional overdraft facility proposal to {BORROWER}")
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
        Paragraph("OVERDRAFT FACILITY PROPOSAL", ST["ctitle"]),
        Spacer(1, 4 * mm),
        Paragraph("Conditional proposal \u2014 subject to written acceptance", ST["csub"]),
        Spacer(1, 16 * mm),
        Paragraph("Prepared for", ST["csub"]),
        Spacer(1, 2 * mm),
        Paragraph(BORROWER, ST["cgold"]),
        Spacer(1, 6 * mm),
        Paragraph(f"{CURRENCY} {AMOUNT_NUM}", ST["cgold"]),
        Spacer(1, 26 * mm),
        Paragraph(f"Overdraft reference: {OD_REFERENCE}", ST["csub"]),
        Paragraph(f"Proposal reference: {REF}", ST["csub"]),
        Paragraph(f"Date of proposal: {TODAY}", ST["csub"]),
        Paragraph(f"Proposal valid until: {EXPIRY}", ST["csub"]),
        Spacer(1, 3 * mm),
        Paragraph("CONFIDENTIAL", ST["csub"]),
    ]
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())

    # Letter
    story.append(Paragraph("Letter of proposal", ST["h1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    story.append(Paragraph(f"Date: {TODAY}", ST["body"]))
    story.append(Paragraph(f"To: The Directors, {BORROWER} (the \u201cBorrower\u201d)", ST["body"]))
    story.append(Paragraph(f"From: {OFFEROR} ({OFFEROR_REG}), a registered credit provider ({NCRCP}) "
                           f"(the \u201cOfferor\u201d)", ST["body"]))
    story.append(Paragraph(f"Registered address: {OFFEROR_ADDR}", ST["body"]))
    story.append(Paragraph(f"Overdraft reference: {OD_REFERENCE}", ST["body"]))
    story.append(Paragraph(f"Proposal reference: {REF}", ST["body"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Dear Sirs / Mesdames,", ST["body"]))
    story.append(Paragraph(
        f"<b>Proposal for an overdraft facility of up to {CURRENCY} {AMOUNT_NUM} "
        f"({AMOUNT_WORDS})</b>", ST["body"]))
    story.append(Paragraph(
        f"We are pleased to <b>propose</b> to the Borrower an overdraft facility (the \u201cFacility\u201d) on "
        f"the principal terms set out in the Schedule below. This letter is a <b>proposal only</b>. The "
        f"Facility is <b>not in force</b> and no amount is available for drawing unless and until (i) the "
        f"Borrower accepts this proposal in writing by signing and returning the Acceptance below, and "
        f"(ii) all the Conditions Precedent have been satisfied to the Offeror's reasonable satisfaction.",
        ST["body"]))
    story.append(Paragraph(
        f"The facility limit ({CURRENCY} {AMOUNT_NUM}), currency and indicative pricing "
        f"({INTEREST_RATE}) are recorded against overdraft reference {OD_REFERENCE}. The designated "
        f"banking account has <b>not yet been confirmed</b> and is shown as {TBC}; it must be agreed "
        f"between the parties and confirmed by the Offeror before the Facility can be activated. Nothing in "
        f"this letter binds any bank or confirms that funds are, or will be, on deposit.",
        ST["body"]))
    story.append(Paragraph(
        f"The Borrower has reported acceptance of pricing at <b>{INTEREST_RATE}</b>, replacing the "
        f"previously recorded indicative rate of {RECORDED_INTEREST_RATE}. This reported acceptance must "
        f"be evidenced by the Borrower's executed Acceptance below and does not waive any Condition "
        f"Precedent or activate the Facility.",
        ST["body"]))
    story.append(Paragraph(
        f"<b>Source of funding.</b> On the Borrower's acceptance and satisfaction of the Conditions "
        f"Precedent, the Offeror intends to fund the Facility from a ring-fenced (cordoned) allocation "
        f"within the Offeror's own liquidity pool. That allocation would be set aside by the Offeror to "
        f"support drawings under the Facility. This is a funding arrangement of the Offeror; it does not "
        f"place any amount into any account of the Borrower, and it is subject to the relevant bank's "
        f"arrangements and confirmation. It is not, and must not be represented as, funds already credited "
        f"to or held for the Borrower.",
        ST["body"]))

    # Schedule of terms
    story.append(Paragraph("Schedule 1 \u2014 Principal terms", ST["h1"]))
    story.append(_terms_table([
        ("Offeror / Lender", f"{OFFEROR} ({OFFEROR_REG})"),
        ("Credit provider registration", f"Registered credit provider with the National Credit Regulator, "
                                         f"{NCRCP} (Category: Credit Provider) \u2014 see Annexes A and B"),
        ("Borrower", BORROWER),
        ("Overdraft reference", OD_REFERENCE),
        ("Facility type", "Overdraft facility (uncommitted / on-demand unless otherwise agreed)"),
        ("Facility limit", f"{CURRENCY} {AMOUNT_NUM} ({AMOUNT_WORDS})"),
        ("Currency", CURRENCY),
        ("Designated account", TBC),
        ("Source of funding", f"Ring-fenced (cordoned) allocation within the Offeror's liquidity pool, "
                             f"set aside on activation (subject to bank confirmation) {TBC}"),
        ("Purpose", f"General corporate / working-capital purposes {TBC}"),
        ("Availability period", f"From activation to {FACILITY_EXPIRY} (renewable on review); "
                              f"first review {REVIEW_DATE}"),
        ("Interest on drawn balances", f"{INTEREST_RATE}, calculated on daily debit balances"),
        ("Commitment / facility fee", TBC),
        ("Security / support", f"{TBC} (e.g. guarantee, cession, or clean, as agreed)"),
        ("Repayment", "On demand; debit balances to be cleared per the agreed terms"),
        ("Governing law", f"Laws of the Republic of South Africa {TBC}"),
        ("Proposal validity", f"This proposal lapses if not accepted by {EXPIRY}"),
    ]))
    story.append(Paragraph(
        f"Items marked {TBC} must be confirmed by the Offeror and agreed with the Borrower before the "
        f"Facility can be activated. They are shown as placeholders and are not yet binding.", ST["small"]))

    # Conditions precedent
    story.append(Paragraph("Schedule 2 \u2014 Conditions precedent", ST["h1"]))
    for b in [
        "The Borrower's signed written acceptance of this proposal (the Acceptance below).",
        "Satisfactory completion of the Offeror's KYC, AML/CFT and sanctions due diligence on the Borrower "
        "and its beneficial owners.",
        "A certified board resolution of the Borrower authorising the Facility and the signatory.",
        "Confirmation of the designated banking account and account mandate, and any consent required from "
        "the account bank for an overdraft to operate on that account.",
        "Execution of the definitive facility agreement and any agreed security documents.",
        "No material adverse change in the Borrower's circumstances between the date of this proposal and "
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
        "This letter is a proposal to provide a facility and nothing more. It is <b>not</b> a confirmation "
        "that any funds are available, on deposit, or credited; it is <b>not</b> a deposit, proof of "
        "funds, bank guarantee, or drawdown; and it does <b>not</b> represent that the Facility is live. "
        "It must not be presented to any third party as evidence of available funds or of a completed "
        "credit. It creates no legal obligation on the Offeror until the proposal is accepted and the "
        "Conditions Precedent are satisfied, and even then only on the terms of the definitive facility "
        "agreement.", ST["notice"]))

    # Acceptance
    story.append(Paragraph("Acceptance by the Borrower", ST["h1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    story.append(Paragraph(
        f"We, {BORROWER}, having read and understood this letter of proposal and its Schedules, "
        f"<b>accept</b> the proposal of the Facility on the terms set out above, subject to the Conditions "
        f"Precedent and the definitive facility agreement.", ST["body"]))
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
        f"proposal for review; financial terms marked {TBC} must be confirmed before issue.", ST["small"]))

    doc.build(story)
    return path


if __name__ == "__main__":
    out = "docs/facilities/microstart_asia_pacific_overdraft"
    proposal = build(out)
    print(f"Proposal: {proposal} ({os.path.getsize(proposal):,} bytes)")
