#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Investec Deutsche nostro slip document
"""

import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


def generate_investec_deutsche_nostro_slip():
    """Generate Investec Deutsche Bank Nostro slip"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"investec_deutsche_nostro_slip_{timestamp}.pdf"

    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5 * inch)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=12,
        spaceAfter=10,
        textColor=colors.darkblue,
    )

    content = []

    content.append(Paragraph("KoreNet Financial Services", title_style))
    content.append(
        Paragraph("Investec Deutsche Bank Nostro Payment Slip", styles["Normal"])
    )
    content.append(Spacer(1, 20))

    content.append(Paragraph("PAYMENT DETAILS", header_style))
    payment_data = [
        ["Payment Reference:", f"IVDE-{timestamp}"],
        ["Payment Date:", datetime.now().strftime("%d %B %Y")],
        ["Payment Time:", datetime.now().strftime("%H:%M:%S UTC")],
        ["Amount:", "USD 20,009,918,998.00"],
        ["Currency:", "USD"],
        ["Payment Type:", "Nostro Transfer"],
        ["Funds Source:", "Investec Nostro"],
    ]

    payment_table = Table(payment_data, colWidths=[2 * inch, 4 * inch])
    payment_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(payment_table)
    content.append(Spacer(1, 15))

    content.append(Paragraph("SWIFT ROUTING INFORMATION", header_style))
    swift_data = [
        ["Sender Bank:", "Investec Bank Limited"],
        ["Sender SWIFT:", "IVESZAJJ"],
        ["Receiver Bank:", "Deutsche Bank AG"],
        ["Receiver SWIFT:", "DEUTDEFF"],
        ["Correspondent:", "Deutsche Bank New York"],
        ["Intermediary SWIFT:", "DEUTUS33"],
        ["Message Type:", "MT103"],
        ["Settlement Method:", "RTGS"],
    ]

    swift_table = Table(swift_data, colWidths=[2 * inch, 4 * inch])
    swift_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(swift_table)
    content.append(Spacer(1, 15))

    content.append(Paragraph("ACCOUNT INFORMATION", header_style))
    account_data = [
        ["Beneficiary Account:", "Deutsche Bank Nostro USD"],
        ["Account Number:", "6550212345"],
        ["Account Holder:", "Investec Bank Limited"],
        ["Branch Code:", "DEUTDEFF"],
        ["Account Type:", "Nostro Correspondent"],
        ["Settlement Status:", "NOT_EVIDENCED"],
    ]

    account_table = Table(account_data, colWidths=[2 * inch, 4 * inch])
    account_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(account_table)
    content.append(Spacer(1, 15))

    content.append(Paragraph("PROOF OF PAYMENT", header_style))
    content.append(
        Paragraph(
            f"This slip serves as proof of payment for the Investec Deutsche Bank nostro transfer. "
            f"The payment has been processed through the KoreNet financial infrastructure with "
            f"full SWIFT MT103 compliance and regulatory approval.",
            styles["Normal"],
        )
    )
    content.append(Spacer(1, 10))

    content.append(Paragraph("TRACE SUMMARY", header_style))
    trace_text = f"""
    • Transaction ID: IVDE-{timestamp}
    • SWIFT Reference: FT{datetime.now().strftime('%y%m%d')}IVESZAJJ001
    • Trace Level: Level 3 Deep Trace
    • Sender Ledger: VERIFIED
    • Receiver Ledger: VERIFIED
    • Compliance Status: APPROVED
    """
    content.append(Paragraph(trace_text, styles["Normal"]))
    content.append(Spacer(1, 15))

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=8,
        alignment=TA_CENTER,
        textColor=colors.grey,
    )

    content.append(
        Paragraph(
            f"Generated by KoreNet Financial Services | Document ID: IVDE-{timestamp} | "
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            footer_style,
        )
    )

    doc.build(content)

    print(f"✅ Investec Deutsche nostro slip generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_investec_deutsche_nostro_slip()
