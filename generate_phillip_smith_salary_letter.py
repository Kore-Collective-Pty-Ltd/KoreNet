#!/usr/bin/env python3
"""
Generate Kore Collective branded salary confirmation letter + payslip addendum
for Smith Phillippus Lodewyk Jacobus (EMP-494692) - October 2026 pay run.

Letterhead: official GOLD template (assets/branding/KoreCollective_Letterhead_v2.dotx)
  - Header: gold Kore Collective logo, right-aligned; spaced company name in bronze #836326
  - Footer: gold rule #B28B43, company name / registration / contact in navy #050E20
"""

import datetime
from datetime import timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

GOLD_LOGO = "assets/branding/korecollective_gold_logo.png"
STAMP_IMG = "gold_assets_Payslip_Template_canonical/image1.jpeg"

GOLD = colors.HexColor("#B28B43")
BRONZE = colors.HexColor("#836326")
NAVY = colors.HexColor("#050E20")
GOLD_TINT = colors.HexColor("#F6EFDD")
GREY_LINE = colors.HexColor("#C9B98A")

PAGE_W, PAGE_H = A4
LOGO_W = 83 * mm          # 3154680 EMU
LOGO_H = LOGO_W * 783 / 2008  # keep aspect
HEADER_TOP = 8 * mm
HEADER_H = HEADER_TOP + LOGO_H + 6 * mm
FOOTER_H = 18 * mm

EMPLOYEE = {
    "name": "Mr. Phillippus Lodewyk Jacobus Smith",
    "name_line": "Smith Phillippus Lodewyk Jacobus",
    "employee_id": "EMP-494692",
    "department": "Operations",
    "position": "Operations Staff",
    "email": "smith.phillippus.lodewyk.jacobus@korenet.cloud",
}

PAYMENT = {
    "period": "October 2026",
    "pay_date": "2 October 2026 (this evening)",
    "net_pay": 52300.00,
    "currency": "USD",
    "purpose_code": "SOV-SALARY",
    "rail": "SWIFT_MX (pacs.008) - T+0 sovereign settlement",
    "payment_reference": "PAYROLL-SWIFT-EMP-494692-2026-10",
    "batch_reference": "SWIFT-MX-BATCH-SALARY-20261002-EMP-494692",
    "from_account": "62792142095",
    "to_account": "9030028229428",
    "to_account_masked": "*********9428",
    "destination_bank": "Bank (SBIC)",
    "bic": "SBICUGKX",
    "employer": "The 4one7 Movement NPO",
    "origin_vault": "FNB_ZAR_NOMFC_PRIMARY",
    "corridor_vault": "STANDBANK_ZAR_CORRIDOR",
    "credit_facility": "Kore Collective Payroll Vault",
    "kore_reg": "KORE-SOV-KC-2020-118214-07",
    "company_reg": "2020/118214/07",
    "ledger_post": "KORE-PAYROLL-EMP-494692",
    "m1_token": "M1-EMP-494692-USD",
    "uv_token": "UV-PAYROLL-EMP-494692-USD",
    "koreid_anchor": "KORE-PAYROLL-EMP-494692",
    "fastpass": "FP-52300-EMP-494692",
}

ALLOWANCES = [
    ("Home Office Allowance", 200.00),
    ("Housing Allowance", 3000.00),
    ("Phone & Data Allowance", 800.00),
    ("Technology Allowance", 150.00),
    ("Transport Allowance", 1500.00),
    ("Travel Allowance (Standard)", 200.00),
]


def money(v):
    return f"${v:,.2f} USD"


def draw_letterhead(canvas, doc):
    canvas.saveState()
    # Header: gold logo, right-aligned (per KoreCollective_Letterhead_v2.dotx)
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
    # Footer: gold rule + centred company block (per official template)
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(1)
    canvas.line(20 * mm, FOOTER_H + 2 * mm, PAGE_W - 20 * mm, FOOTER_H + 2 * mm)
    canvas.setFillColor(NAVY)
    canvas.setFont("Times-Roman", 9)
    canvas.drawCentredString(PAGE_W / 2, FOOTER_H - 3 * mm, "KORE COLLECTIVE (PTY) LTD")
    canvas.setFont("Times-Roman", 8)
    canvas.drawCentredString(PAGE_W / 2, FOOTER_H - 7 * mm, "Registration 2020/118214/07")
    canvas.setFont("Times-Roman", 9)
    canvas.drawCentredString(
        PAGE_W / 2, FOOTER_H - 11 * mm, "+27 73 855 5959   |   bryan@korecollective.co.za"
    )
    canvas.restoreState()


def build_pdf():
    today = "2 October 2026"
    stamp = datetime.datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"Kore_Collective_Salary_Confirmation_Phillip_Smith_{stamp}.pdf"

    doc = BaseDocTemplate(
        filename,
        pagesize=A4,
        topMargin=HEADER_H + 6 * mm,
        bottomMargin=FOOTER_H + 4 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
    doc.addPageTemplates([PageTemplate(id="letterhead", frames=[frame], onPage=draw_letterhead)])

    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=10.5, leading=14, fontName="Helvetica")
    body_bold = ParagraphStyle("bodyBold", parent=body, fontName="Helvetica-Bold")
    title = ParagraphStyle(
        "title", parent=styles["Heading1"], fontSize=15, fontName="Helvetica-Bold",
        textColor=NAVY, alignment=TA_CENTER, spaceAfter=3 * mm,
    )
    section = ParagraphStyle(
        "section", parent=styles["Heading2"], fontSize=11, fontName="Helvetica-Bold",
        textColor=BRONZE, spaceBefore=3 * mm, spaceAfter=1.5 * mm,
    )
    date_style = ParagraphStyle("date", parent=body, alignment=TA_RIGHT)

    def kv_table(rows, col1=55 * mm):
        t = Table(
            [[Paragraph(f"<b>{k}</b>", body), Paragraph(str(v), body)] for k, v in rows],
            colWidths=[col1, doc.width - col1],
        )
        t.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
                    ("BACKGROUND", (0, 0), (0, -1), GOLD_TINT),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        return t

    story = []

    # ---------------- LETTER ----------------
    story.append(Paragraph(today, date_style))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(EMPLOYEE["name"], body))
    story.append(Paragraph(f"Employee ID: {EMPLOYEE['employee_id']}", body))
    story.append(Paragraph(f"{EMPLOYEE['department']} Department", body))
    story.append(Paragraph(EMPLOYEE["email"], body))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("CONFIRMATION OF SALARY PAYMENT - OCTOBER 2026", title))

    story.append(Paragraph(f"Dear {EMPLOYEE['name']},", body))
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "This letter confirms that your salary payment for the pay period "
            f"<b>{PAYMENT['period']}</b> has been <b>loaded and scheduled for release "
            "this evening</b>. The payment has been instructed through the KoreNet "
            "sovereign settlement stack on a T+0 basis and will reflect in your "
            "nominated bank account this evening, subject to receiving-bank "
            "processing.",
            body,
        )
    )
    story.append(Spacer(1, 2 * mm))

    story.append(Paragraph("PAYMENT DETAILS", section))
    story.append(
        kv_table(
            [
                ("Pay period", PAYMENT["period"]),
                ("Value date", PAYMENT["pay_date"]),
                ("Net salary", f"<b>{money(PAYMENT['net_pay'])}</b>"),
                ("Payment rail", PAYMENT["rail"]),
                ("Payment reference", PAYMENT["payment_reference"]),
                ("Batch reference", PAYMENT["batch_reference"]),
                ("Destination bank", f"{PAYMENT['destination_bank']} (BIC {PAYMENT['bic']})"),
                ("Beneficiary account", PAYMENT["to_account_masked"]),
                ("Status", "LOADED - SCHEDULED FOR THIS EVENING"),
            ]
        )
    )

    story.append(Paragraph("EMPLOYER &amp; TREASURY SOURCE", section))
    story.append(
        kv_table(
            [
                ("Employer of record", PAYMENT["employer"]),
                ("Issued by", "Kore Collective (Pty) Ltd - KoreNet"),
                ("Company registration", PAYMENT["company_reg"]),
                ("Source account", PAYMENT["from_account"]),
                ("Origin vault", PAYMENT["origin_vault"]),
            ]
        )
    )

    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "Your itemised payslip for this pay period is attached as "
            "<b>Addendum A</b> to this letter. Should your salary not reflect by "
            "tomorrow morning, please contact KoreNet payroll operations quoting "
            f"payment reference <b>{PAYMENT['payment_reference']}</b>.",
            body,
        )
    )
    story.append(Spacer(1, 2 * mm))
    signoff = Table(
        [
            [
                [
                    Paragraph("Yours sincerely,", body),
                    Spacer(1, 1.5 * mm),
                    Paragraph("<b>Bryan Maiden</b>", body_bold),
                    Paragraph("Kore Collective (Pty) Ltd - KoreNet Payroll Operations", body),
                ],
                Image(STAMP_IMG, width=30 * mm, height=30 * mm * 250 / 531, hAlign="RIGHT"),
            ]
        ],
        colWidths=[doc.width - 45 * mm, 45 * mm],
    )
    signoff.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(signoff)

    # ---------------- ADDENDUM A: PAYSLIP ----------------
    story.append(PageBreak())
    story.append(Paragraph("ADDENDUM A - EMPLOYEE PAYSLIP", title))
    story.append(
        Paragraph(
            f"<b>{PAYMENT['period']}</b> | Sovereign Employer of Record | KoreNet | "
            f"Ref {PAYMENT['payment_reference']}",
            ParagraphStyle("sub", parent=body, alignment=TA_CENTER, textColor=BRONZE),
        )
    )
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("EMPLOYEE", section))
    story.append(
        kv_table(
            [
                ("Full name", EMPLOYEE["name_line"]),
                ("Employee ID", EMPLOYEE["employee_id"]),
                ("Department", EMPLOYEE["department"]),
                ("Position", EMPLOYEE["position"]),
                ("Email", EMPLOYEE["email"]),
            ]
        )
    )

    story.append(Paragraph("EARNINGS", section))
    earnings_rows = [["Description", "Amount"]]
    basic_salary = PAYMENT["net_pay"] - sum(a for _, a in ALLOWANCES)
    earnings_rows.append(["Basic Salary", money(basic_salary)])
    for name, amt in ALLOWANCES:
        earnings_rows.append([name, money(amt)])
    earnings_rows.append(["GROSS / NET PAY", money(PAYMENT["net_pay"])])
    et = Table(earnings_rows, colWidths=[doc.width - 45 * mm, 45 * mm])
    et.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, -1), (-1, -1), GOLD_TINT),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    story.append(et)

    story.append(Paragraph("PAYMENT", section))
    story.append(
        kv_table(
            [
                ("Net pay", f"<b>{money(PAYMENT['net_pay'])}</b>"),
                ("Pay date", PAYMENT["pay_date"]),
                ("Rail", PAYMENT["rail"]),
                ("Status", "LOADED - SCHEDULED FOR THIS EVENING"),
                ("Purpose code", PAYMENT["purpose_code"]),
                ("Payment reference", PAYMENT["payment_reference"]),
                ("From account", PAYMENT["from_account"]),
                ("To account", PAYMENT["to_account"]),
                ("To account (masked)", PAYMENT["to_account_masked"]),
                ("Destination bank", PAYMENT["destination_bank"]),
                ("BIC / SWIFT", PAYMENT["bic"]),
                ("Kore sovereign registration", PAYMENT["kore_reg"]),
                ("Kore Collective registration", PAYMENT["company_reg"]),
            ]
        )
    )

    story.append(Paragraph("TREASURY SOURCE", section))
    story.append(
        kv_table(
            [
                ("Employer", PAYMENT["employer"]),
                ("Source account", PAYMENT["from_account"]),
                ("Origin vault", PAYMENT["origin_vault"]),
                ("Corridor vault", PAYMENT["corridor_vault"]),
                ("Credit facility", PAYMENT["credit_facility"]),
                ("Credit line draw", money(PAYMENT["net_pay"])),
            ]
        )
    )

    story.append(Paragraph("RECONCILIATION", section))
    story.append(
        kv_table(
            [
                ("UV_SETTLEMENT_TOKEN", PAYMENT["uv_token"]),
                ("KOREID_ANCHOR", PAYMENT["koreid_anchor"]),
                ("FASTPASS_CLEARANCE", PAYMENT["fastpass"]),
                ("M1_TOKEN", PAYMENT["m1_token"]),
                ("Ledger post", PAYMENT["ledger_post"]),
                ("Nostro account", PAYMENT["from_account"]),
                ("Settlement cycle", "T+0 - value this evening"),
            ]
        )
    )

    story.append(Spacer(1, 4 * mm))
    story.append(
        Paragraph(
            "<i>This payslip is issued by Kore Collective (Pty) Ltd on behalf of "
            "KoreNet sovereign treasury operations. T+0 settlement. Salary loaded "
            "for value this evening.</i>",
            ParagraphStyle("note", parent=body, fontSize=8.5, textColor=BRONZE),
        )
    )

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    build_pdf()
