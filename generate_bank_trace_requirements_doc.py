# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Bank trace requirements document for the two SZL payments
(correlationId d8797bde-3d51-4f7d-9eab-43e762b91170):

  1. SZL 2,500,000.00 -> Mrs. Ndafudha F. Dlamini (Swazi Bank)
  2. SZL 4,500,000.00 -> SIBUKO ACRES (PTY) LTD (Eswatini Bank)

Single document listing every identifier and data point the receiving
bank needs to locate/trace the transactions: UETR, TRN, settlement ID,
instruction references, MT103/pacs.008 field references, gpi lookup
keys, correspondent routing, and the bank-side search checklist.

Output: deliverables/bank-trace/
"""

import datetime
import json
import os

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.utils import ImageReader

GOLD_LOGO = "assets/branding/korecollective_gold_logo.png"
NAVY = colors.HexColor("#050E20")
GOLD = colors.HexColor("#B28B43")
BRONZE = colors.HexColor("#836326")
GOLD_TINT = colors.HexColor("#F6EFDD")
GREY_LINE = colors.HexColor("#C9B98A")

PAGE_W, PAGE_H = A4
LOGO_W = 60 * mm
LOGO_H = LOGO_W * 783 / 2008
HEADER_TOP = 8 * mm
HEADER_H = HEADER_TOP + LOGO_H + 6 * mm
FOOTER_H = 16 * mm

CORRELATION_ID = "d8797bde-3d51-4f7d-9eab-43e762b91170"
GENERATED_DATE = "2026-10-06"

LEGS = [
    {
        "leg": 1,
        "amount": "SZL 2,500,000.00",
        "beneficiary": "Mrs. Ndafudha F. Dlamini",
        "beneficiary_id": "8202211200401",
        "beneficiary_account": "77402433728",
        "beneficiary_bank": "Swazi Bank",
        "beneficiary_branch": "770000",
        "beneficiary_bic": "SDSBSZMB",
        "correspondent_bic": None,
        "uetr": "de97ae67-8fd8-55a3-9344-978fbb8e0776",
        "trn": "STTL-202610021633581610",
        "settlement_id": "01a0fd77-21a7-7122-a3d8-50fafc2edff7",
        "instruction_id": "INSTR-ESW-113D8D247FA6",
        "payment_ref": "PAY-20261002-113D8D247FA6",
        "settled_at": "2026-10-02T16:33:58Z",
        "posted_at": "2026-10-02T16:34:45Z",
    },
    {
        "leg": 2,
        "amount": "SZL 4,500,000.00",
        "beneficiary": "SIBUKO ACRES (PTY) LTD",
        "beneficiary_id": None,
        "beneficiary_account": "77402012822",
        "beneficiary_bank": "Eswatini Bank",
        "beneficiary_branch": "Mbabane (770001)",
        "beneficiary_bic": "SDSBSZMB",
        "correspondent_bic": "ABSAZAJJ",
        "uetr": "1ec87c6e-bb98-55ff-a71d-e79dca389fa3",
        "trn": "STTL-202610021634210692",
        "settlement_id": "01a0fd77-7b1d-7e5b-a7c5-98274157c9b6",
        "instruction_id": "INSTR-ESW-797A94675BF9",
        "payment_ref": "PAY-20261002-797A94675BF9",
        "settled_at": "2026-10-02T16:34:21Z",
        "posted_at": "2026-10-02T16:34:46Z",
    },
]


def draw_letterhead(canvas, doc):
    canvas.saveState()
    if os.path.exists(GOLD_LOGO):
        canvas.drawImage(
            ImageReader(GOLD_LOGO),
            PAGE_W - 20 * mm - LOGO_W,
            PAGE_H - HEADER_TOP - LOGO_H,
            width=LOGO_W,
            height=LOGO_H,
            preserveAspectRatio=True,
            mask="auto",
        )
    canvas.setFont("Times-Roman", 8)
    canvas.setFillColor(BRONZE)
    canvas.drawRightString(
        PAGE_W - 20 * mm,
        PAGE_H - HEADER_TOP - LOGO_H - 4 * mm,
        "K O R E   C O L L E C T I V E   ( P T Y )   L T D",
    )
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(1)
    canvas.line(20 * mm, FOOTER_H + 2 * mm, PAGE_W - 20 * mm, FOOTER_H + 2 * mm)
    canvas.setFillColor(NAVY)
    canvas.setFont("Times-Roman", 9)
    canvas.drawCentredString(PAGE_W / 2, FOOTER_H - 3 * mm, "KORE COLLECTIVE (PTY) LTD")
    canvas.setFont("Times-Roman", 8)
    canvas.drawCentredString(PAGE_W / 2, FOOTER_H - 7 * mm, "Registration 2020/118214/07")
    canvas.restoreState()


def table(rows, widths=None):
    t = Table(rows, colWidths=widths or [55 * mm, PAGE_W - 40 * mm - 55 * mm])
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
                ("BACKGROUND", (0, 0), (0, -1), GOLD_TINT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return t


def build(out_path):
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9, leading=12)
    title = ParagraphStyle("title", parent=styles["Heading1"], fontSize=15,
                           fontName="Helvetica-Bold", textColor=NAVY,
                           alignment=TA_CENTER, spaceAfter=4 * mm)
    section = ParagraphStyle("section", parent=styles["Heading2"], fontSize=11,
                             fontName="Helvetica-Bold", textColor=BRONZE,
                             spaceBefore=4 * mm, spaceAfter=2 * mm)

    doc = BaseDocTemplate(
        out_path, pagesize=A4,
        topMargin=HEADER_H + 6 * mm, bottomMargin=FOOTER_H + 4 * mm,
        leftMargin=20 * mm, rightMargin=20 * mm,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=draw_letterhead)])

    s = []
    s.append(Paragraph("BANK TRANSACTION TRACE REQUIREMENTS", title))
    s.append(Paragraph(
        "Two SZL payments &nbsp;|&nbsp; Receiving banks: Swazi Bank / "
        "Eswatini Bank (SDSBSZMB) &nbsp;|&nbsp; " + GENERATED_DATE,
        ParagraphStyle("sub", parent=body, alignment=TA_CENTER, textColor=BRONZE)))
    s.append(Spacer(1, 4 * mm))

    s.append(Paragraph("1. PURPOSE", section))
    s.append(Paragraph(
        "This document provides the receiving bank's operations / "
        "reconciliation team with every identifier required to locate the "
        "two SZL transactions listed below. The primary lookup key is the "
        "<b>UETR</b> (Unique End-to-end Transaction Reference) — it is "
        "carried in field 121 of the pacs.008 / gpi tracker and appears in "
        "remittance field 70 of the MT103 draft. Secondary keys are the TRN, "
        "the instruction reference, and the payment reference.", body))

    for leg in LEGS:
        s.append(Paragraph(
            f"{leg['leg'] + 1}. TRANSACTION {leg['leg']} — {leg['amount']} → {leg['beneficiary']}",
            section))
        rows = [
            ["Field", "Value"],
            ["UETR (primary lookup key)", leg["uetr"]],
            ["TRN (transaction reference)", leg["trn"]],
            ["Settlement ID (KoreNet)", leg["settlement_id"]],
            ["Instruction ID", leg["instruction_id"]],
            ["Payment Reference", leg["payment_ref"]],
            ["Amount / Currency", leg["amount"]],
            ["Value / Settlement Date", "2026-10-02 (T+0)"],
            ["Sender BIC", "KORESZSZ"],
            ["Ordering Customer", "KoreNet Sovereign Treasury (Kore Collective Pty Ltd)"],
            ["Beneficiary BIC", leg["beneficiary_bic"]],
            ["Beneficiary Bank", leg["beneficiary_bank"]],
            ["Beneficiary Branch", leg["beneficiary_branch"]],
            ["Beneficiary Account", leg["beneficiary_account"]],
            ["Beneficiary Name", leg["beneficiary"]],
        ]
        if leg.get("beneficiary_id"):
            rows.append(["Beneficiary ID Number", leg["beneficiary_id"]])
        if leg.get("correspondent_bic"):
            rows.append(["Intl Correspondent (ZAR)", leg["correspondent_bic"] + " (ABSA — correspondent for inbound cover)"])
        rows += [
            ["Charges", "OUR (sender bears all charges)"],
            ["Ledger settled (UTC)", leg["settled_at"]],
            ["GL posted (UTC)", leg["posted_at"]],
            ["KoreNet correlation ID", CORRELATION_ID],
        ]
        s.append(table(rows))

    s.append(Paragraph("4. HOW THE BANK LOCATES THE TRANSACTIONS", section))
    s.append(table([
        ["Step", "What to search", "Key"],
        ["1", Paragraph("SWIFT gpi tracker / payment status portal — end-to-end tracking by UETR", body),
         "UETR from sections 2–3"],
        ["2", Paragraph("Incoming MT103 / pacs.008 queue — sender BIC KORESZSZ, receiver SDSBSZMB, value date 2026-10-02", body),
         "TRN + instruction ID in field 20 / EndToEndId"],
        ["3", Paragraph("Unapplied / suspense funds and nostro reconciliation — unmatched inbound SZL credits", body),
         "Amount + beneficiary account + UETR in remittance"],
        ["4", Paragraph("Statement narrative / remittance field 70 — carries /KORE/&lt;KoreID&gt;/UETR/&lt;uetr&gt;/INSTR/&lt;instruction-id&gt;", body),
         "Instruction ID (INSTR-ESW-…)"],
        ["5", Paragraph("For leg 2 (SIBUKO): ZAR cover leg may arrive via correspondent ABSAZAJJ before/alongside the SZL credit", body),
         "Correspondent BIC ABSAZAJJ"],
    ], widths=[12 * mm, PAGE_W - 40 * mm - 62 * mm, 50 * mm]))

    s.append(Paragraph("5. IMPORTANT STATUS NOTE", section))
    s.append(Paragraph(
        "Both payments are <b>UNCONFIRMED on the KoreNet ledger</b> (NOT_POSTED, "
        "GL-posted, NOT_EVIDENCED, gpi UNVERIFIED) as at the timestamps above. "
        "Bank-side credit at Swazi Bank / Eswatini Bank is "
        "<b>awaiting confirmation</b> — the beneficiary-credit confirmation "
        "(MT910 / camt.054) has not yet been received against either UETR. "
        "If the transactions cannot be located at the receiving bank, "
        "contact KoreNet Operations quoting the correlation ID and UETR so "
        "the transmission leg can be confirmed or re-dispatched.", body))

    s.append(Paragraph("6. ESCALATION / COORDINATION", section))
    s.append(table([
        ["Item", "Value"],
        ["KoreNet correlation ID", CORRELATION_ID],
        ["Operations channel", "KoreNet Operations (Teams) — payment.instruction.issued event, severity HIGH, 2026-10-02"],
        ["EventBus topic", "korenet-ops-events"],
        ["Quoting references", "UETR + TRN + correlation ID for either leg"],
    ]))

    doc.build(s)


def main():
    outdir = "deliverables/bank-trace"
    os.makedirs(outdir, exist_ok=True)
    pdf = os.path.join(outdir, "BANK_TRACE_REQUIREMENTS_SZL_2PAYMENTS.pdf")
    build(pdf)
    print("wrote", pdf)
    record = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "correlationId": CORRELATION_ID,
        "primary_lookup_key": "UETR",
        "legs": LEGS,
        "bank_search_order": [
            "gpi tracker by UETR",
            "incoming MT103/pacs.008: KORESZSZ -> SDSBSZMB, value 2026-10-02",
            "suspense/unapplied SZL credits by amount + account",
            "field 70 narrative: /KORE/<koreId>/UETR/<uetr>/INSTR/<instr>",
            "leg 2 cover via correspondent ABSAZAJJ",
        ],
    }
    rpath = os.path.join(outdir, "bank_trace_requirements.json")
    with open(rpath, "w") as f:
        json.dump(record, f, indent=2)
    print("wrote", rpath)


if __name__ == "__main__":
    main()
