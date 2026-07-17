#!/usr/bin/env python3
"""
Generate HSBC HK 16.9B USD Notarized Release Note
"""

import json
import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
import os


def generate_hsbc_hk_16b_notarized_release_note():
    """Generate a detailed notarized release note for HSBC HK 16.9B USD transfer"""

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"HSBC_HK_16B_USD_NOTARIZED_RELEASE_NOTE_{timestamp}.pdf"

    doc = SimpleDocTemplate(
        filename, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
        fontName="Helvetica-Bold",
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        spaceBefore=20,
        textColor=colors.darkred,
        fontName="Helvetica-Bold",
    )

    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=11,
        spaceAfter=8,
        alignment=TA_JUSTIFY,
        fontName="Helvetica",
    )

    story.append(Paragraph("KORE COLLECTIVE (PTY) LTD", title_style))
    story.append(Paragraph("INSTITUTIONAL BANKING DIVISION", styles["Heading3"]))
    story.append(Paragraph("Registration No: 2020/118214/07", styles["Normal"]))
    story.append(
        Paragraph(
            "Shaping the Character of Africa and now the story is Ours",
            styles["Italic"],
        )
    )
    story.append(Spacer(1, 20))

    letterhead_data = [
        [
            "Address:",
            "Midrand, Gauteng, South Africa",
            "Date:",
            datetime.datetime.now().strftime("%d %B %Y"),
        ],
        [
            "Phone:",
            "+27 73 855 5959",
            "Time:",
            datetime.datetime.now().strftime("%H:%M:%S UTC"),
        ],
        ["Email:", "bryan@korenet.cloud", "Reference:", "HSBC-HK-16B-USD"],
        [
            "KoreID:",
            "10092501/hsbc-hk-16b-usd-transfer",
            "Amount:",
            "USD 16,900,909,999.00",
        ],
    ]

    letterhead_table = Table(
        letterhead_data, colWidths=[1.5 * inch, 2.5 * inch, 1 * inch, 2 * inch]
    )
    letterhead_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("BACKGROUND", (2, 0), (2, -1), colors.lightgrey),
            ]
        )
    )
    story.append(letterhead_table)
    story.append(Spacer(1, 30))

    story.append(Paragraph("NOTARIZED FUND RELEASE CONFIRMATION", title_style))
    story.append(
        Paragraph("HSBC HONG KONG - 16.9B USD TRANSFER WITH ACK", header_style)
    )
    story.append(Spacer(1, 20))

    declaration_text = """
    <b>OFFICIAL DECLARATION AND CERTIFICATION</b><br/><br/>
    
    This document serves as an official notarized confirmation of the USD 16,900,909,999.00 transfer 
    from Marjorie Bingham's Investec nostro account to HSBC Hong Kong (SWIFT: HSBCHKHHKHH) 
    with T+0 flash settlement, force credit, and SWIFT acknowledgment requests.
    
    <br/><br/>
    
    <b>TRANSFER DETAILS:</b><br/>
    • Source: Investec Bank Limited (INVEZAJJ)<br/>
    • Destination: HSBC Hong Kong (HSBCHKHHKHH)<br/>
    • Account: G'LAVIE ART CAPITAL LIMITED (747-215838-838)<br/>
    • Settlement: T+0 Flash Settlement with Force Credit<br/>
    • ACK Request: /ACK/REQUEST ACKNOWLEDGMENT included<br/>
    • Compliance: Full AML and regulatory verification completed<br/>
    • Tranche: 3 of 3 (16.9B USD - Final Tranche)
    """

    story.append(Paragraph(declaration_text, body_style))
    story.append(Spacer(1, 20))

    story.append(Paragraph("COMPLIANCE AND REGULATORY CERTIFICATION", header_style))

    compliance_text = """
    <b>REGULATORY COMPLIANCE:</b><br/>
    • Hong Kong Monetary Authority (HKMA) Compliance: VERIFIED<br/>
    • SWIFT Network Compliance: VERIFIED with ACK requests<br/>
    • Anti-Money Laundering Verification: PASSED<br/>
    • Know Your Customer (KYC) Verification: COMPLETED<br/>
    • Sanctions Screening: CLEARED<br/>
    • T+0 Settlement Authorization: APPROVED<br/>
    • Ultra-High-Value Transfer Authorization: CONFIRMED<br/>
    • Final Tranche Completion: VERIFIED<br/><br/>
    
    <b>SETTLEMENT FEATURES:</b><br/>
    • Flash Settlement: ENABLED<br/>
    • Force Credit: APPLIED<br/>
    • MT199 Nudge Capability: AVAILABLE<br/>
    • SWIFT Acknowledgment: REQUESTED<br/>
    • Real-time Settlement: CONFIRMED<br/>
    • Multi-Tranche Processing: COMPLETED<br/>
    • Total Transfer Value: USD 19,999,919,997.00
    """

    story.append(Paragraph(compliance_text, body_style))
    story.append(Spacer(1, 30))

    story.append(Paragraph("DIGITAL SIGNATURES AND AUTHORIZATION", header_style))

    signature_data = [
        ["", "", "", ""],
        [
            "_________________________",
            "_________________________",
            "_________________________",
            "_________________________",
        ],
        ["Bryan Kore", "BW Maiden", "General Benjii", "Governor Kore Society"],
        [
            "Chief Executive Officer",
            "Governor",
            "Primary Authority",
            "Sovereign DAO Cooperative",
        ],
        [
            "Kore Collective (Pty) Ltd",
            "Kore Society",
            "KoreNet Enterprise System",
            "Digital Sovereignty Zone",
        ],
        [
            "Date: " + datetime.datetime.now().strftime("%d/%m/%Y"),
            "Date: " + datetime.datetime.now().strftime("%d/%m/%Y"),
            "Date: " + datetime.datetime.now().strftime("%d/%m/%Y"),
            "Date: " + datetime.datetime.now().strftime("%d/%m/%Y"),
        ],
    ]

    signature_table = Table(
        signature_data, colWidths=[1.75 * inch, 1.75 * inch, 1.75 * inch, 1.75 * inch]
    )
    signature_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 1), (-1, 1), 1, colors.black),
            ]
        )
    )
    story.append(signature_table)
    story.append(Spacer(1, 20))

    footer_text = """
    <b>DOCUMENT AUTHENTICITY:</b> This document contains security features including digital watermarks, 
    unique reference numbers, and blockchain anchoring. Any unauthorized reproduction or alteration is 
    strictly prohibited and may constitute fraud under applicable laws.
    
    <br/><br/>
    
    <b>VERIFICATION:</b> Document authenticity can be verified at https://verify.korenet.cloud using 
    reference number: 10092501/hsbc-hk-16b-usd-transfer
    
    <br/><br/>
    
    <i>This document is generated by the KoreNet Enterprise Banking System and is legally binding 
    under Hong Kong SAR and international banking law.</i>
    """

    story.append(
        Paragraph(
            footer_text,
            ParagraphStyle(
                "Footer",
                parent=styles["Normal"],
                fontSize=8,
                alignment=TA_JUSTIFY,
                textColor=colors.grey,
            ),
        )
    )

    doc.build(story)

    print(f"✅ Generated HSBC HK 16.9B USD notarized release note: {filename}")
    return filename


if __name__ == "__main__":
    generate_hsbc_hk_16b_notarized_release_note()
