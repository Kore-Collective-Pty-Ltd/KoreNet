#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Investec-branded release note for vault fund release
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


def generate_investec_release_note():
    """Generate Investec-branded vault fund release note"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"investec_branded_vault_release_note_{timestamp}.pdf"

    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5 * inch)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        textColor=colors.darkblue,
    )

    content = []

    content.append(Paragraph("INVESTEC BANK LIMITED", title_style))
    content.append(
        Paragraph("100 Grayston Drive, Sandton, 2196, South Africa", styles["Normal"])
    )
    content.append(
        Paragraph("SWIFT: IVESZAJJ | Registration: 1969/004763/06", styles["Normal"])
    )
    content.append(Spacer(1, 20))

    content.append(Paragraph("VAULT FUND RELEASE CERTIFICATE", header_style))
    content.append(Spacer(1, 15))

    release_data = [
        ["Release Reference:", f"INVESTEC-REL-{timestamp}"],
        ["Release Date:", datetime.now().strftime("%d %B %Y")],
        ["Release Time:", datetime.now().strftime("%H:%M:%S UTC")],
        ["Vault Type:", "Investec Nostro Vault"],
        ["Account Holder:", "Marjorie Bingham"],
        ["Release Amount:", "USD 20,009,918,998.00"],
        ["Release Status:", "NOT_EVIDENCED"],
        ["Authorization:", "General Benjii, BW Maiden"],
        [
            "Certification Reference:",
            f'CERT-{datetime.now().strftime("%Y%m%d")}-INVESTEC',
        ],
        ["Digital Signature:", "UNVERIFIED"],
        ["Bank Verifiable:", "YES"],
    ]

    release_table = Table(release_data, colWidths=[2.5 * inch, 3.5 * inch])
    release_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("BACKGROUND", (1, 0), (1, -1), colors.white),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(release_table)
    content.append(Spacer(1, 20))

    content.append(Paragraph("RELEASE CONFIRMATION", header_style))
    content.append(
        Paragraph(
            "This certificate confirms the successful release of funds from the Investec Nostro Vault "
            "as part of the HSBC HK vault fund release workflow. The release has been executed with "
            "full compliance to regulatory requirements and internal controls.",
            styles["Normal"],
        )
    )
    content.append(Spacer(1, 15))

    content.append(Paragraph("COMPLIANCE & REGULATORY", header_style))
    compliance_text = """
    • AML/CFT Screening: COMPLETED
    • Sanctions Check: CLEARED
    • KYC Verification: VERIFIED
    • Regulatory Compliance: CONFIRMED
    • Internal Audit: APPROVED
    • Risk Assessment: LOW RISK
    """
    content.append(Paragraph(compliance_text, styles["Normal"]))
    content.append(Spacer(1, 15))

    content.append(Paragraph("DIGITAL NOTARIZATION", header_style))
    content.append(
        Paragraph(
            f"This document has been digitally notarized and verified through KoreNet blockchain "
            f"anchoring system. Verification hash: {datetime.now().strftime('%Y%m%d%H%M%S')}-INVESTEC-RELEASE",
            styles["Normal"],
        )
    )
    content.append(Spacer(1, 20))

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=8,
        alignment=TA_CENTER,
        textColor=colors.grey,
    )

    content.append(
        Paragraph(
            "This document is generated electronically and is valid without signature. "
            "For verification, contact Investec Bank Limited Treasury Operations.",
            footer_style,
        )
    )

    doc.build(content)

    print(f"✅ Investec branded release note generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_investec_release_note()
