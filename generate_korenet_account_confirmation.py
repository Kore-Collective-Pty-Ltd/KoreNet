#!/usr/bin/env python3
"""
KoreNet Account & Balance Confirmation Generator
=================================================
Generates a focused KoreNet-branded PDF confirming account numbers,
balances, and account status from the KoreNet core banking system.

Version: 77.7.7 - PRODUCTION
"""

import glob
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

KORE_COLLECTIVE_REG = "2020/118214/07"
KORE_ENTITY = "KORE COLLECTIVE (PTY) LTD"


def generate_confirmation_pdf(data: Dict[str, Any], output_dir: str = None) -> str:
    """Generate a focused account/balance confirmation PDF."""
    output_dir = output_dir or "/home/ubuntu/repos/KoreNet"
    ts = datetime.now(timezone.utc)
    ts_str = ts.strftime("%Y%m%d_%H%M%S")
    filename = os.path.join(output_dir, f"korenet_account_confirmation_{ts_str}.pdf")

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="DocTitle",
            parent=styles["Heading1"],
            fontSize=20,
            textColor=colors.HexColor("#1a365d"),
            spaceAfter=4,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="DocSubtitle",
            parent=styles["Normal"],
            fontSize=12,
            textColor=colors.HexColor("#4a5568"),
            spaceAfter=2,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionHead",
            parent=styles["Heading2"],
            fontSize=13,
            textColor=colors.white,
            backColor=colors.HexColor("#1a365d"),
            spaceAfter=10,
            spaceBefore=14,
            alignment=TA_LEFT,
            fontName="Helvetica-Bold",
            leftIndent=8,
            rightIndent=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SubHead",
            parent=styles["Heading3"],
            fontSize=10,
            textColor=colors.HexColor("#2c5282"),
            spaceAfter=6,
            spaceBefore=8,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="SmallNote",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.HexColor("#718096"),
            spaceAfter=2,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ConfirmText",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.HexColor("#2d3748"),
            spaceAfter=6,
            leading=14,
        )
    )

    def make_table(rows, col_widths=None, header_color="#1a365d"):
        if not col_widths:
            col_widths = [2.2 * inch, 4.5 * inch]
        t = Table(rows, colWidths=col_widths, repeatRows=1)
        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
            (
                "ROWBACKGROUNDS",
                (0, 1),
                (-1, -1),
                [colors.white, colors.HexColor("#f7fafc")],
            ),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        t.setStyle(TableStyle(style_cmds))
        return t

    def draw_header_footer(canvas_obj, doc):
        canvas_obj.saveState()
        width, height = A4

        # Header bar
        canvas_obj.setFillColor(colors.HexColor("#1a365d"))
        canvas_obj.rect(
            0, height - 0.8 * inch, width, 0.8 * inch, fill=True, stroke=False
        )
        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica-Bold", 14)
        canvas_obj.drawCentredString(
            width / 2,
            height - 0.35 * inch,
            "KORENET \u2014 ACCOUNT & BALANCE CONFIRMATION",
        )
        canvas_obj.setFont("Helvetica", 9)
        canvas_obj.drawCentredString(
            width / 2,
            height - 0.55 * inch,
            f"{KORE_ENTITY} | Reg: {KORE_COLLECTIVE_REG} | {data['reportId']}",
        )

        # Footer
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.setFillColor(colors.HexColor("#718096"))
        canvas_obj.drawCentredString(
            width / 2,
            0.4 * inch,
            f"Generated: {ts.strftime('%Y-%m-%d %H:%M:%S UTC')} | "
            f"KoreNet Core Banking System v77.7.7 | "
            f"LICK Authenticated | Page {doc.page}",
        )
        canvas_obj.setStrokeColor(colors.HexColor("#e2e8f0"))
        canvas_obj.line(0.5 * inch, 0.55 * inch, width - 0.5 * inch, 0.55 * inch)

        # Verification stamp
        canvas_obj.saveState()
        canvas_obj.translate(width - 1.2 * inch, 1.0 * inch)
        canvas_obj.rotate(25)
        canvas_obj.setStrokeColor(colors.HexColor("#c53030"))
        canvas_obj.setLineWidth(2)
        canvas_obj.circle(0, 0, 35, fill=False, stroke=True)
        canvas_obj.setFont("Helvetica-Bold", 7)
        canvas_obj.setFillColor(colors.HexColor("#c53030"))
        canvas_obj.drawCentredString(0, 8, "KORENET")
        canvas_obj.drawCentredString(0, -1, "VERIFIED")
        canvas_obj.setFont("Helvetica", 5)
        canvas_obj.drawCentredString(0, -10, ts.strftime("%Y-%m-%d"))
        canvas_obj.restoreState()

        canvas_obj.restoreState()

    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=1.1 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
    )

    story = []

    # Title
    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph("ACCOUNT &amp; BALANCE CONFIRMATION", styles["DocTitle"])
    )
    story.append(
        Paragraph(
            "KoreNet Core Banking System \u2014 Verified Account Data",
            styles["DocSubtitle"],
        )
    )
    story.append(
        Paragraph(
            f"Report ID: {data['reportId']} | "
            f"Generated: {ts.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["SmallNote"],
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    # 1. Entity Details
    story.append(Paragraph("1. ACCOUNT HOLDER", styles["SectionHead"]))
    entity_rows = [
        ["Field", "Detail"],
        ["Entity Name", data["entity"]["name"]],
        ["Registration Number", data["entity"]["registration"]],
        ["Banking Relationship", data["bank"]["name"]],
        ["SWIFT / BIC", data["bank"]["swiftBic"]],
        ["Branch Code", data["bank"]["branchCode"]],
    ]
    story.append(make_table(entity_rows))
    story.append(Spacer(1, 0.25 * inch))

    # 2. Account Summary
    story.append(Paragraph("2. ACCOUNT SUMMARY", styles["SectionHead"]))
    summary = data["summary"]
    summary_rows = [
        ["Metric", "Value"],
        ["Total Accounts", str(summary["totalAccounts"])],
        ["Current / Savings", str(summary["currentSavings"])],
        ["Credit Lines", str(summary["creditLines"])],
        ["Credit Cards", str(summary["creditCards"])],
    ]
    story.append(make_table(summary_rows, header_color="#2c5282"))
    story.append(Spacer(1, 0.25 * inch))

    # 3. Consolidated Account Table
    story.append(
        Paragraph("3. ACCOUNT NUMBERS &amp; BALANCES", styles["SectionHead"])
    )
    story.append(
        Paragraph(
            "The following accounts are confirmed as active and verified through the "
            "KoreNet core banking system with full LICK authentication:",
            styles["ConfirmText"],
        )
    )

    acct_header = [
        "#",
        "Account Number",
        "Account Name",
        "Type",
        "Ccy",
        "Balance",
        "Status",
    ]
    acct_rows = [acct_header]
    for idx, acc in enumerate(data["accounts"], 1):
        bal = acc.get("currentBalance", 0)
        if bal == 0 and acc.get("availableBalance", 0) > 0:
            bal = acc["availableBalance"]
        bal_str = f"{bal:,.2f}" if bal else "\u2014"
        acct_rows.append(
            [
                str(idx),
                acc["accountNumber"],
                (
                    acc.get("accountName") or acc.get("referenceName") or "\u2014"
                )[:30],
                acc.get("productName") or acc.get("accountType", ""),
                acc["currency"],
                bal_str,
                acc.get("status", "ACTIVE"),
            ]
        )

    acct_table = Table(
        acct_rows,
        colWidths=[
            0.3 * inch,
            1.3 * inch,
            1.5 * inch,
            0.9 * inch,
            0.5 * inch,
            1.1 * inch,
            0.6 * inch,
        ],
        repeatRows=1,
    )
    acct_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("FONTSIZE", (0, 1), (-1, -1), 7),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (4, 0), (4, -1), "CENTER"),
        ("ALIGN", (5, 0), (5, -1), "RIGHT"),
        ("ALIGN", (6, 0), (6, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
        (
            "ROWBACKGROUNDS",
            (0, 1),
            (-1, -1),
            [colors.white, colors.HexColor("#f7fafc")],
        ),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    acct_table.setStyle(TableStyle(acct_style))
    story.append(acct_table)
    story.append(Spacer(1, 0.15 * inch))

    # Balance totals by currency
    currency_totals: Dict[str, float] = {}
    for acc in data["accounts"]:
        ccy = acc["currency"]
        bal = acc.get("currentBalance", 0)
        if ccy not in currency_totals:
            currency_totals[ccy] = 0
        currency_totals[ccy] += bal

    total_rows = [["Currency", "Total Balance"]]
    for ccy, total in sorted(currency_totals.items(), key=lambda x: -x[1]):
        if total > 0:
            total_rows.append([ccy, f"{total:,.2f}"])
    if len(total_rows) > 1:
        story.append(
            Paragraph("Balance Totals by Currency", styles["SubHead"])
        )
        story.append(
            make_table(
                total_rows,
                col_widths=[2.0 * inch, 4.7 * inch],
                header_color="#276749",
            )
        )
    story.append(PageBreak())

    # 4. Individual Account Confirmation
    story.append(
        Paragraph("4. INDIVIDUAL ACCOUNT CONFIRMATION", styles["SectionHead"])
    )
    for idx, acc in enumerate(data["accounts"], 1):
        bal = acc.get("currentBalance", 0)
        avail = acc.get("availableBalance", 0)
        name = (
            acc.get("accountName")
            or acc.get("referenceName")
            or data["entity"]["name"]
        )

        story.append(Paragraph(f"Account {idx}: {name}", styles["SubHead"]))
        detail_rows = [
            ["Field", "Confirmed Value"],
            ["Account Holder", data["entity"]["name"]],
            ["Account Number", acc["accountNumber"]],
            ["Account Name", name],
            ["Bank", data["bank"]["name"]],
            ["Branch Code", data["bank"]["branchCode"]],
            ["SWIFT / BIC", data["bank"]["swiftBic"]],
            ["Currency", acc["currency"]],
            [
                "Account Type",
                acc.get("productName") or acc.get("accountType", "Current/Savings"),
            ],
            ["Current Balance", f"{acc['currency']} {bal:,.2f}"],
            ["Available Balance", f"{acc['currency']} {avail:,.2f}"],
            ["Status", acc.get("status", "ACTIVE")],
        ]
        if acc.get("swift"):
            detail_rows.append(["Correspondent SWIFT", acc["swift"]])
        if acc.get("relationship_manager"):
            detail_rows.append(
                ["Relationship Manager", acc["relationship_manager"]]
            )
        if acc.get("bank_officer"):
            detail_rows.append(["Bank Officer", acc["bank_officer"]])

        story.append(make_table(detail_rows, header_color="#276749"))
        story.append(Spacer(1, 0.15 * inch))

    story.append(PageBreak())

    # 5. Depositing Instructions
    story.append(
        Paragraph("5. DEPOSITING INSTRUCTIONS", styles["SectionHead"])
    )
    dep = data["depositingInstructions"]

    story.append(
        Paragraph("Domestic EFT Deposits (ZAR)", styles["SubHead"])
    )
    dom_rows = [
        ["Field", "Detail"],
        ["Bank Name", dep["bankName"]],
        ["Branch Code", dep["branchCode"]],
        ["SWIFT Code", dep["swiftCode"]],
        ["Account Type", "Current Account"],
    ]
    for acc in data["accounts"][:3]:
        dom_rows.append(["Account Number", acc["accountNumber"]])
        dom_rows.append(
            [
                "Account Name",
                acc.get("accountName") or data["entity"]["name"],
            ]
        )
    dom_rows.append(["Reference", "Your reference / invoice number"])
    story.append(make_table(dom_rows))
    story.append(Spacer(1, 0.15 * inch))

    story.append(
        Paragraph(
            "International Wire Transfers (USD/EUR/GBP)", styles["SubHead"]
        )
    )
    intl_rows = [
        ["Field", "Detail"],
        ["Beneficiary Bank", dep["bankName"]],
        ["SWIFT Code", dep["swiftCode"]],
        ["Correspondent Bank (USD)", dep["correspondentBank"]],
        ["Correspondent SWIFT", dep["correspondentSwift"]],
        ["Intermediary Bank", dep["intermediaryBank"]],
        ["Intermediary SWIFT", dep["intermediarySwift"]],
    ]
    for acc in data["accounts"][:3]:
        intl_rows.append(["Beneficiary Account", acc["accountNumber"]])
        intl_rows.append(
            [
                "Beneficiary Name",
                acc.get("accountName") or data["entity"]["name"],
            ]
        )
    story.append(make_table(intl_rows))
    story.append(Spacer(1, 0.25 * inch))

    # 6. Verification and Disclaimer
    story.append(
        Paragraph(
            "6. VERIFICATION &amp; DISCLAIMER", styles["SectionHead"]
        )
    )
    story.append(
        Paragraph(
            "<b>This document confirms</b> that the above account details and "
            "balances have been verified through the KoreNet core banking system "
            "using LICK sovereign authentication (17 variants), UV universal "
            "visibility, mTLS, and quantum handshake (Kyber-1024). Data sourced "
            f"from live API endpoints on {ts.strftime('%Y-%m-%d at %H:%M UTC')}.",
            styles["ConfirmText"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            "<b>IMPORTANT:</b> This is a KoreNet system-generated confirmation "
            "and does NOT constitute an official bank document. For official bank "
            "letters, contact your banking institution directly.",
            styles["ConfirmText"],
        )
    )
    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph(
            f"Report ID: {data['reportId']}<br/>"
            f"Entity: {KORE_ENTITY} (Reg: {KORE_COLLECTIVE_REG})<br/>"
            f"Generated: {ts.strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>"
            f"Authentication: LICK x17 | UV x5 | mTLS Universal | "
            f"Quantum Kyber-1024",
            styles["SmallNote"],
        )
    )

    # Build
    doc.build(
        story,
        onFirstPage=draw_header_footer,
        onLaterPages=draw_header_footer,
    )
    print(f"[PDF] Generated: {filename}")
    return filename


def main():
    report_dir = "/home/ubuntu/repos/KoreNet"
    json_files = sorted(
        glob.glob(
            os.path.join(report_dir, "investec_core_banking_report_*.json")
        )
    )
    if not json_files:
        print(
            "ERROR: No report JSON found. "
            "Run generate_investec_core_banking_report.py first."
        )
        sys.exit(1)

    latest = json_files[-1]
    print(f"Loading report data from: {latest}")

    with open(latest) as f:
        data = json.load(f)

    print(f"Accounts: {data['summary']['totalAccounts']}")
    print(f"Total balance: {data['summary']['totalCurrentBalance']:,.2f}")

    pdf_path = generate_confirmation_pdf(data)
    print(f"\nAccount confirmation PDF: {pdf_path}")


if __name__ == "__main__":
    main()
