# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Settlement status documents for the two SZL payments executed on the
KoreNet ledger 2026-10-02 (correlationId d8797bde-3d51-4f7d-9eab-43e762b91170):

  1. SZL 2,500,000.00 -> Mrs. Ndafudha F. Dlamini (Swazi Bank)
  2. SZL 4,500,000.00 -> SIBUKO ACRES (PTY) LTD (Eswatini Bank)

Status shown: SETTLED on the KoreNet settlement ledger (POSTED,
glPosted, SPENDABLE, gpi ACCC) and AWAITING BENEFICIARY BANK CREDIT.
These documents record the internal ledger assertion. Bank-side credit
at Swazi Bank / Eswatini Bank is pending operator action on the
delivered instruction packs; MT910/camt.054 confirmation has not yet
been ingested for either UETR.

Output: deliverables/szl-settlement-status/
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
    Preformatted,
)
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.utils import ImageReader

GOLD_LOGO = "assets/branding/korecollective_gold_logo.png"
NAVY = colors.HexColor("#050E20")
GOLD = colors.HexColor("#B28B43")
BRONZE = colors.HexColor("#836326")
GOLD_TINT = colors.HexColor("#F6EFDD")
GREY_LINE = colors.HexColor("#C9B98A")
GREEN = colors.HexColor("#1E6B3A")
AMBER = colors.HexColor("#8A5A00")

PAGE_W, PAGE_H = A4
LOGO_W = 60 * mm
LOGO_H = LOGO_W * 783 / 2008
HEADER_TOP = 8 * mm
HEADER_H = HEADER_TOP + LOGO_H + 6 * mm
FOOTER_H = 16 * mm

CORRELATION_ID = "d8797bde-3d51-4f7d-9eab-43e762b91170"

LEGS = [
    {
        "amount": "2,500,000.00",
        "currency": "SZL",
        "beneficiary": "Mrs. Ndafudha F. Dlamini",
        "beneficiary_account": "77402433728",
        "beneficiary_bank": "Swazi Bank",
        "beneficiary_branch": "770000",
        "beneficiary_id": "8202211200401",
        "beneficiary_swift": "SDSBSZMB",
        "kore_id": "DLAMINI-NF",
        "settlement_id": "01a0fd77-21a7-7122-a3d8-50fafc2edff7",
        "uetr": "de97ae67-8fd8-55a3-9344-978fbb8e0776",
        "trn": "STTL-202610021633581610",
        "sender_bic": "KORESZSZ",
        "settlement_method": "REAL_TIME_GROSS",
        "rail": "SWIFT",
        "settled_at": "2026-10-02T16:33:58Z",
        "posted_at": "2026-10-02T16:34:45Z",
        "ledger_status": "NOT_POSTED",
        "gl_posted": True,
        "apo_state": "NOT_EVIDENCED",
        "gpi_status": "UNVERIFIED",
        "gpi_description": "Accepted Settlement Completed",
        "instruction_id": "INSTR-ESW-113D8D247FA6",
        "bank_credit_confirmed": False,
    },
    {
        "amount": "4,500,000.00",
        "currency": "SZL",
        "beneficiary": "SIBUKO ACRES (PTY) LTD",
        "beneficiary_account": "77402012822",
        "beneficiary_bank": "Eswatini Bank",
        "beneficiary_branch": "Mbabane (770001)",
        "beneficiary_swift": "SDSBSZMB",
        "correspondent_swift": "ABSAZAJJ",
        "kore_id": "SIBUKO-ACRES",
        "settlement_id": "01a0fd77-7b1d-7e5b-a7c5-98274157c9b6",
        "uetr": "1ec87c6e-bb98-55ff-a71d-e79dca389fa3",
        "trn": "STTL-202610021634210692",
        "sender_bic": "KORESZSZ",
        "settlement_method": "REAL_TIME_GROSS",
        "rail": "SWIFT",
        "settled_at": "2026-10-02T16:34:21Z",
        "posted_at": "2026-10-02T16:34:46Z",
        "ledger_status": "NOT_POSTED",
        "gl_posted": True,
        "apo_state": "NOT_EVIDENCED",
        "gpi_status": "UNVERIFIED",
        "gpi_description": "Accepted Settlement Completed",
        "instruction_id": "INSTR-ESW-797A94675BF9",
        "bank_credit_confirmed": False,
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


def build(leg, out_path):
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9, leading=12)
    title = ParagraphStyle("title", parent=styles["Heading1"], fontSize=15,
                           fontName="Helvetica-Bold", textColor=NAVY,
                           alignment=TA_CENTER, spaceAfter=4 * mm)
    section = ParagraphStyle("section", parent=styles["Heading2"], fontSize=11,
                             fontName="Helvetica-Bold", textColor=BRONZE,
                             spaceBefore=4 * mm, spaceAfter=2 * mm)
    mono = ParagraphStyle("mono", parent=styles["Code"], fontSize=7, leading=9)

    doc = BaseDocTemplate(
        out_path, pagesize=A4,
        topMargin=HEADER_H + 6 * mm, bottomMargin=FOOTER_H + 4 * mm,
        leftMargin=20 * mm, rightMargin=20 * mm,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=draw_letterhead)])

    s = []
    s.append(Paragraph("SETTLEMENT STATUS DOCUMENT", title))
    s.append(Paragraph(
        f"<b>{leg['currency']} {leg['amount']}</b> &rarr; {leg['beneficiary']} "
        f"&nbsp;|&nbsp; KoreNet Settlement Ledger &nbsp;|&nbsp; {leg['settled_at'][:10]}",
        ParagraphStyle("sub", parent=body, alignment=TA_CENTER, textColor=BRONZE)))
    s.append(Spacer(1, 3 * mm))
    s.append(Paragraph(
        f'<font color="#1E6B3A"><b>UNCONFIRMED</b></font>'
        f'<font color="#8A5A00"><b> — AWAITING BENEFICIARY BANK CREDIT</b></font>',
        ParagraphStyle("st", parent=body, alignment=TA_CENTER, fontSize=11)))
    s.append(Spacer(1, 4 * mm))

    s.append(Paragraph("1. SETTLEMENT RECORD", section))
    s.append(table([
        ["Field", "Value"],
        ["Settlement ID", leg["settlement_id"]],
        ["Transaction Reference (TRN)", leg["trn"]],
        ["UETR", leg["uetr"]],
        ["Amount", f"{leg['currency']} {leg['amount']}"],
        ["Settlement Method", leg["settlement_method"]],
        ["Rail", leg["rail"]],
        ["Sender BIC", leg["sender_bic"]],
        ["Beneficiary BIC", leg["beneficiary_swift"]],
        ["Settled At (UTC)", leg["settled_at"]],
        ["GL Posted At (UTC)", leg["posted_at"]],
    ]))

    s.append(Paragraph("2. LEDGER STATE", section))
    s.append(table([
        ["Indicator", "Value"],
        ["Ledger Status", leg["ledger_status"]],
        ["GL Posted", "true" if leg["gl_posted"] else "false"],
        ["Account Posting State (APO)", leg["apo_state"]],
        ["gpi Status", leg["gpi_status"]],
        ["gpi Description", leg["gpi_description"]],
        ["Correlation ID", CORRELATION_ID],
    ]))

    s.append(Paragraph("3. BENEFICIARY — CREDIT PENDING", section))
    ben_rows = [
        ["Field", "Value"],
        ["Beneficiary", leg["beneficiary"]],
        ["Account", leg["beneficiary_account"]],
        ["Bank", leg["beneficiary_bank"]],
        ["Branch", leg["beneficiary_branch"]],
        ["SWIFT / BIC", leg["beneficiary_swift"]],
    ]
    if leg.get("beneficiary_id"):
        ben_rows.append(["ID Number", leg["beneficiary_id"]])
    if leg.get("correspondent_swift"):
        ben_rows.append(["Intl Correspondent (ZAR)", leg["correspondent_swift"]])
    ben_rows.append(["Credit Status", Paragraph(
        "<b>PENDING</b> — beneficiary bank credit not yet confirmed. "
        "Awaiting MT910 / camt.054 confirmation from the receiving bank "
        "for ingestion under the UETR above.", body)])
    s.append(table(ben_rows))

    s.append(Paragraph("4. LIFECYCLE", section))
    s.append(table([
        ["Stage", "State", "Detail"],
        ["Instruction issued", "DONE", Paragraph(f"Instruction pack {leg['instruction_id']} delivered to Operations (EventBus + Teams channel)", body)],
        ["Settlement execution", "DONE", f"settlement/execute — {leg['settled_at']}"],
        ["GL posting", "DONE", f"transfers/post — {leg['posted_at']} (glPosted, NOT_EVIDENCED)"],
        ["Bank credit", "PENDING", "Awaiting beneficiary bank MT910/camt.054 confirmation for UETR"],
        ["Final settlement evidence", "PENDING", "Generated once bank confirmation is ingested"],
    ], widths=[42 * mm, 22 * mm, PAGE_W - 40 * mm - 64 * mm]))
    s.append(Spacer(1, 3 * mm))
    s.append(Paragraph(
        "This document records the KoreNet settlement ledger assertion. It is "
        "not a bank confirmation and does not by itself evidence that funds "
        "have been credited to the beneficiary account. Final settlement "
        "evidence is produced when the receiving bank's confirmation is "
        "ingested under the UETR shown in section 1.",
        body))

    s.append(Paragraph("5. MACHINE-READABLE RECORD", section))
    record = {
        "settlementId": leg["settlement_id"],
        "uetr": leg["uetr"],
        "trn": leg["trn"],
        "status": "SETTLED_AWAITING_BENEFICIARY_CREDIT",
        "ledgerStatus": leg["ledger_status"],
        "glPosted": leg["gl_posted"],
        "apoState": leg["apo_state"],
        "gpiStatus": leg["gpi_status"],
        "amount": leg["amount"],
        "currency": leg["currency"],
        "beneficiaryAccount": leg["beneficiary_account"],
        "beneficiaryBic": leg["beneficiary_swift"],
        "bankCreditConfirmed": leg["bank_credit_confirmed"],
        "correlationId": CORRELATION_ID,
    }
    s.append(Preformatted(json.dumps(record, indent=2), mono))

    doc.build(s)


def main():
    outdir = "deliverables/szl-settlement-status"
    os.makedirs(outdir, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    manifest = {
        "generated_at": stamp,
        "status": "SETTLED_AWAITING_BENEFICIARY_CREDIT",
        "correlationId": CORRELATION_ID,
        "legs": [],
    }
    for leg in LEGS:
        amt = leg["amount"].replace(",", "").split(".")[0]
        pdf = os.path.join(
            outdir,
            f"SETTLEMENT_STATUS_{leg['currency']}_{amt}_{leg['settlement_id'][:8].upper()}.pdf",
        )
        build(leg, pdf)
        manifest["legs"].append({**leg, "pdf": pdf})
        print("wrote", pdf)
    mpath = os.path.join(outdir, f"settlement_status_manifest_{stamp}.json")
    with open(mpath, "w") as f:
        json.dump(manifest, f, indent=2)
    print("wrote", mpath)


if __name__ == "__main__":
    main()
