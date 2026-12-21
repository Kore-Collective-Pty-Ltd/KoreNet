"""
Payment instruction packs for two SZL beneficiary payments instructed
2026-10-02:

  1. SZL 2,500,000.00 -> Mrs. Ndafudha F. Dlamini (Swazi Bank)
  2. SZL 4,500,000.00 -> SIBUKO ACRES (PTY) LTD (Eswatini Bank,
     per account confirmation letter dated 2026-10-01)

Generates one instruction PDF per leg + combined JSON manifest.
Instruction references are deterministic (uuid5) so re-runs are idempotent.
These packs are INSTRUCTIONS for a human operator / bank to action — they
are not settlement evidence.

Output: deliverables/szl-payment-instructions/
"""

import datetime
import hashlib
import json
import os
import uuid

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

PAGE_W, PAGE_H = A4
LOGO_W = 60 * mm
LOGO_H = LOGO_W * 783 / 2008
HEADER_TOP = 8 * mm
HEADER_H = HEADER_TOP + LOGO_H + 6 * mm
FOOTER_H = 16 * mm

VALUE_DATE = "2026-10-02"
VALUE_DATE_SWIFT = "261002"
ORDERING_CUSTOMER = "KoreNet Sovereign Treasury"


def _ref(kind, leg):
    seed = f"{leg['beneficiary_account']}|{leg['amount']}|{leg['currency']}|{VALUE_DATE}"
    h = hashlib.sha256(seed.encode()).hexdigest()[:12].upper()
    return f"{kind}-{h}"


def _uetr(leg):
    seed = f"uetr|{leg['beneficiary_account']}|{leg['amount']}|{VALUE_DATE}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, seed))


LEGS = [
    {
        "amount": "2,500,000.00",
        "currency": "SZL",
        "beneficiary": "Mrs. Ndafudha F. Dlamini",
        "beneficiary_account": "77402433728",
        "beneficiary_bank": "Swazi Bank",
        "beneficiary_branch": "770000",
        "beneficiary_id": "8202211200401",
        "beneficiary_swift": "SDSBSZMB",  # Swazi Bank rebranded to Eswatini Bank
        "beneficiary_address": "Eswatini",
        "kore_id": "DLAMINI-NF",
        "source_vault": "KORE-TREASURY-SZL",
        "evidence_note": "Beneficiary details per owner instruction; no bank "
                         "confirmation letter on file for this account.",
    },
    {
        "amount": "4,500,000.00",
        "currency": "SZL",
        "beneficiary": "SIBUKO ACRES (PTY) LTD",
        "beneficiary_account": "77402012822",
        "beneficiary_bank": "Eswatini Bank",
        "beneficiary_branch": "Mbabane (770001)",
        "beneficiary_swift": "SDSBSZMB",
        "correspondent_swift": "ABSAZAJJ",  # ZAR international correspondent
        "beneficiary_address": "P O Box 336, Mbabane, Eswatini",
        "kore_id": "SIBUKO-ACRES",
        "source_vault": "KORE-TREASURY-SZL",
        "evidence_note": "Verified against Eswatini Bank account confirmation "
                         "letter dated 2026-10-01, signed L. Mnisi, Branch Manager.",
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


def mt103_draft(leg, refs):
    amt = leg["amount"].replace(",", "")
    lines = [
        "{1:F01KORENETVXXX0000000000}{2:I103" + leg["beneficiary_swift"] + "XXXN}{3:{108:" + refs["instruction_id"] + "}}{4:",
        f":20:{refs['payment_ref']}",
        ":23B:CRED",
        f":32A:{VALUE_DATE_SWIFT}{leg['currency']}{amt}",
        ":50K:/KORE-TREASURY-PRIMARY",
        ORDERING_CUSTOMER,
        f":57A:{leg['beneficiary_swift']}",
        f":59:/{leg['beneficiary_account']}",
        leg["beneficiary"],
        f":70:/KORE/{leg['kore_id']}",
        f"/UETR/{refs['uetr']}",
        f"/INSTR/{refs['instruction_id']}",
        ":71A:OUR",
        "-}",
    ]
    return "\n".join(lines)


def build(leg, refs, out_path):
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
    s.append(Paragraph("PAYMENT INSTRUCTION PACK", title))
    s.append(Paragraph(
        f"<b>{leg['currency']} {leg['amount']}</b> &rarr; {leg['beneficiary']} "
        f"&nbsp;|&nbsp; KoreNet Payment Instruction &nbsp;|&nbsp; Value date {VALUE_DATE}",
        ParagraphStyle("sub", parent=body, alignment=TA_CENTER, textColor=BRONZE)))
    s.append(Spacer(1, 3 * mm))
    s.append(Paragraph(
        '<font color="#836326"><b>STATUS: INSTRUCTION ISSUED — AWAITING OPERATOR/BANK EXECUTION</b></font>',
        ParagraphStyle("st", parent=body, alignment=TA_CENTER)))
    s.append(Spacer(1, 4 * mm))

    s.append(Paragraph("1. PAYMENT DETAILS", section))
    s.append(table([
        ["Field", "Value"],
        ["Amount", f"{leg['currency']} {leg['amount']}"],
        ["Ordering Customer", ORDERING_CUSTOMER],
        ["Source Vault", leg["source_vault"]],
        ["Value Date", VALUE_DATE],
        ["Settlement Type", "Bank ledger credit"],
        ["Charges", "OUR"],
    ]))

    s.append(Paragraph("2. BENEFICIARY DETAILS", section))
    ben_rows = [
        ["Field", "Value"],
        ["Beneficiary", leg["beneficiary"]],
        ["Account", leg["beneficiary_account"]],
        ["Bank", leg["beneficiary_bank"]],
        ["Branch", leg["beneficiary_branch"]],
        ["SWIFT / BIC", leg["beneficiary_swift"]],
        ["Address", leg["beneficiary_address"]],
    ]
    if leg.get("beneficiary_id"):
        ben_rows.append(["ID Number", leg["beneficiary_id"]])
    if leg.get("correspondent_swift"):
        ben_rows.append(["Intl Correspondent (ZAR)", leg["correspondent_swift"]])
    ben_rows.append(["Verification", Paragraph(leg["evidence_note"], body)])
    s.append(table(ben_rows))

    s.append(Paragraph("3. INSTRUCTION REFERENCES", section))
    s.append(table([
        ["Reference", "Value"],
        ["Instruction ID", refs["instruction_id"]],
        ["Payment Reference", refs["payment_ref"]],
        ["UETR", refs["uetr"]],
        ["KoreID", leg["kore_id"]],
        ["Issued", refs["issued_at"]],
    ]))

    s.append(PageBreak())
    s.append(Paragraph("4. GENERATED MT103 DRAFT", section))
    s.append(Preformatted(mt103_draft(leg, refs), mono))
    s.append(Spacer(1, 3 * mm))
    s.append(Paragraph(
        "Note: this MT103 payload is a KoreNet-generated draft instruction "
        "artifact. Delivery is executed by the receiving bank ledger credit "
        "on operator action; external SWIFT transmission is not performed "
        "by this pack.",
        body))

    s.append(Paragraph("5. AUDIT TRAIL", section))
    s.append(table([
        ["Step", "Result"],
        ["Instruction issued", f"{refs['instruction_id']} created"],
        ["Pack generated", f"{out_path}"],
        ["Operator action", "PENDING — human executes bank delivery"],
        ["Settlement evidence", "PENDING — generated after bank credit confirmation"],
    ]))

    doc.build(s)


def main():
    outdir = "deliverables/szl-payment-instructions"
    os.makedirs(outdir, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    manifest = {"generated_at": stamp, "status": "INSTRUCTIONS_ISSUED", "legs": []}
    for leg in LEGS:
        refs = {
            "instruction_id": _ref("INSTR-ESW", leg),
            "payment_ref": _ref("PAY-20261002", leg),
            "uetr": _uetr(leg),
            "issued_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        pdf = os.path.join(
            outdir,
            f"PAYMENT_INSTRUCTION_{leg['currency']}_{leg['amount'].replace(',', '').split('.')[0]}_{refs['instruction_id']}.pdf",
        )
        build(leg, refs, pdf)
        leg_manifest = dict(leg)
        leg_manifest.update(refs)
        leg_manifest["pdf"] = pdf
        manifest["legs"].append(leg_manifest)
        print("wrote", pdf)
    mpath = os.path.join(outdir, f"instruction_manifest_{stamp}.json")
    with open(mpath, "w") as f:
        json.dump(manifest, f, indent=2)
    print("wrote", mpath)


if __name__ == "__main__":
    main()
