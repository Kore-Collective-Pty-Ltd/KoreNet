#!/usr/bin/env python3
"""
ACE Global team - consolidated salary letter.

Builds ONE Kore Collective (Pty) Ltd gold-letterhead PDF:
  Page 1..n : cover letter to ACE Global B.V. confirming all 12 team members'
              salary payments (4 legs each, March 2025 - August 2026) are loaded
              for release this evening, with a team payment schedule.
  Addendum  : each member's existing pre-advice + payslip (ACE_pack PDFs).

Data source: deployments/sovereign_evidence/emergency_payroll/RB-PAYROLL-ACE-BACKPAY-20260929
"""

import datetime
import glob
import json
import os
from datetime import timezone

from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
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
    Image,
)
from reportlab.lib.enums import TA_CENTER, TA_RIGHT

GOLD_LOGO = "assets/branding/korecollective_gold_logo.png"
STAMP_IMG = "gold_assets_Payslip_Template_canonical/image1.jpeg"

ACE_ROOT = "deployments/sovereign_evidence/emergency_payroll/RB-PAYROLL-ACE-BACKPAY-20260929"
ACE_INDEX = os.path.join(ACE_ROOT, "ace_global_payslips", "ace_index.json")
ACE_PREADVICE_DIR = os.path.join(ACE_ROOT, "ACE_pack", "preadvice")
ACE_PAYSLIP_DIR = os.path.join(ACE_ROOT, "ACE_pack", "payslips")

GOLD = colors.HexColor("#B28B43")
BRONZE = colors.HexColor("#836326")
NAVY = colors.HexColor("#050E20")
GOLD_TINT = colors.HexColor("#F6EFDD")
GREY_LINE = colors.HexColor("#C9B98A")

PAGE_W, PAGE_H = A4
LOGO_W = 83 * mm
LOGO_H = LOGO_W * 783 / 2008
HEADER_TOP = 8 * mm
HEADER_H = HEADER_TOP + LOGO_H + 6 * mm
FOOTER_H = 18 * mm

ACE_ENTITY = {
    "name": "ACE Global B.V.",
    "address1": "World Trade Center, Prinses Beatrixlaan 582",
    "address2": "2595 BM The Hague, The Netherlands",
}


def money(v, ccy):
    return f"{ccy} {v:,.2f}"


def draw_letterhead(canvas, doc):
    canvas.saveState()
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
    canvas.setFont("Times-Roman", 9)
    canvas.drawCentredString(
        PAGE_W / 2, FOOTER_H - 11 * mm, "+27 73 855 5959   |   bryan@korecollective.co.za"
    )
    canvas.restoreState()


def build_letter_pdf(members, tmp_path):
    today = "2 October 2026"
    doc = BaseDocTemplate(
        tmp_path,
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

    story = []
    story.append(Paragraph(today, date_style))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(ACE_ENTITY["name"], body))
    story.append(Paragraph(ACE_ENTITY["address1"], body))
    story.append(Paragraph(ACE_ENTITY["address2"], body))
    story.append(Paragraph("Attention: ACE Global Team", body))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("CONFIRMATION OF SALARY PAYMENTS - ACE GLOBAL TEAM", title))

    story.append(Paragraph("Dear ACE Global Team,", body))
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "This letter confirms that the salary payments for the "
            "<b>ACE Global team</b> listed below have been <b>loaded and scheduled "
            "for release this evening</b>. Each team member's payment covers the "
            "outstanding remuneration periods March 2025 to August 2026, settled "
            "in four payment legs, and is instructed on a T+0 basis to the "
            "member's nominated bank account.",
            body,
        )
    )
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "A formal payment <b>pre-advice</b> and itemised <b>payslip</b> for "
            "each team member is attached to this letter as "
            "<b>Addendum A</b>.",
            body,
        )
    )

    story.append(Paragraph("TEAM PAYMENT SCHEDULE", section))
    cell = ParagraphStyle("cell", parent=body, fontSize=8.5, leading=10.5)
    cell_r = ParagraphStyle("cellR", parent=cell, alignment=TA_RIGHT)
    cell_h = ParagraphStyle("cellH", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)
    rows = [
        [
            Paragraph("#", cell_h),
            Paragraph("Team member", cell_h),
            Paragraph("Employee ID", cell_h),
            Paragraph("Bank / BIC", cell_h),
            Paragraph("Ccy", cell_h),
            Paragraph("Total payable", cell_h),
        ]
    ]
    eur_total = gbp_total = 0.0
    for i, m in enumerate(members, 1):
        rows.append(
            [
                Paragraph(str(i), cell),
                Paragraph(m["name"], cell),
                Paragraph(m["employeeId"], cell),
                Paragraph(f"{m['bank']} / {m['bic']}", cell),
                Paragraph(m["currency"], cell),
                Paragraph(money(m["total"], m["currency"]), cell_r),
            ]
        )
        if m["currency"] == "EUR":
            eur_total += m["total"]
        else:
            gbp_total += m["total"]
    bold_cell = ParagraphStyle("cellB", parent=cell, fontName="Helvetica-Bold")
    rows.append(["", Paragraph("TOTAL", bold_cell), "", "", "", Paragraph(money(eur_total, "EUR"), cell_r)])
    rows.append(["", "", "", "", "", Paragraph(money(gbp_total, "GBP"), cell_r)])

    tbl = Table(
        rows,
        colWidths=[8 * mm, 52 * mm, 22 * mm, 52 * mm, 12 * mm, doc.width - 146 * mm],
        repeatRows=1,
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("FONTNAME", (0, -2), (-1, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, -2), (-1, -1), GOLD_TINT),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -3), [colors.white, colors.HexColor("#FBF7EC")]),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 2 * mm))

    story.append(Paragraph("SETTLEMENT DETAILS", section))
    kv = Table(
        [
            [Paragraph("<b>Value date</b>", body), Paragraph("2 October 2026 (this evening)", body)],
            [Paragraph("<b>Legs per member</b>", body), Paragraph("4 - Mar 2025-Apr 2026, May-Jun 2026, Jul 2026, Aug 2026", body)],
            [Paragraph("<b>Runbook</b>", body), Paragraph("RB-PAYROLL-ACE-BACKPAY-20260929", body)],
            [Paragraph("<b>Status</b>", body), Paragraph("LOADED - SCHEDULED FOR THIS EVENING", body)],
            [Paragraph("<b>Company registration</b>", body), Paragraph("2020/118214/07 | KORE-SOV-KC-2020-118214-07", body)],
        ],
        colWidths=[55 * mm, doc.width - 55 * mm],
    )
    kv.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
                ("BACKGROUND", (0, 0), (0, -1), GOLD_TINT),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(kv)
    story.append(Spacer(1, 2 * mm))

    story.append(
        Paragraph(
            "Should any member's payment not reflect by tomorrow morning, please "
            "contact KoreNet payroll operations quoting the member's employee ID.",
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

    doc.build(story)
    return tmp_path


def find_member_pdf(directory, employee_id):
    hits = glob.glob(os.path.join(directory, f"*{_emp(employee_id)}*.pdf"))
    return hits[0] if hits else None


def _emp(employee_id):
    return employee_id


def build():
    members = json.load(open(ACE_INDEX, encoding="utf-8"))

    stamp = datetime.datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = f"Kore_Collective_ACE_Global_Team_Salary_Letter_{stamp}.pdf"
    tmp_letter = f"_ace_letter_{stamp}.pdf"

    build_letter_pdf(members, tmp_letter)

    writer = PdfWriter()
    writer.append(tmp_letter)
    missing = []
    for m in members:
        pa = find_member_pdf(ACE_PREADVICE_DIR, m["employeeId"])
        ps = find_member_pdf(ACE_PAYSLIP_DIR, m["employeeId"])
        for f, kind in [(pa, "preadvice"), (ps, "payslip")]:
            if f:
                writer.append(f)
            else:
                missing.append((m["name"], kind))
    with open(out, "wb") as fh:
        writer.write(fh)

    os.remove(tmp_letter)
    total_pages = len(PdfReader(out).pages)
    print(f"Generated: {out} ({total_pages} pages)")
    if missing:
        print("MISSING:", missing)


if __name__ == "__main__":
    build()
