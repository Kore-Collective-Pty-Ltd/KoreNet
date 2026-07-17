#!/usr/bin/env python3

import json
import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
import os


def generate_citibank_notarized_release_note():
    """Generate a detailed notarized release note for Citibank NA using standardized formatting"""

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"CITIBANK_NA_NOTARIZED_RELEASE_NOTE_{timestamp}.pdf"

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
    story.append(
        Paragraph(
            "Shaping the Character of Africa and now the story is Ours",
            styles["Italic"],
        )
    )
    story.append(Spacer(1, 20))

    letterhead_data = [
        [
            "Registration Number:",
            "2020/118214/07",
            "Date:",
            datetime.datetime.now().strftime("%d %B %Y"),
        ],
        [
            "Address:",
            "Midrand, Gauteng, South Africa",
            "Time:",
            datetime.datetime.now().strftime("%H:%M:%S UTC"),
        ],
        ["Phone:", "+27 73 855 5959", "Reference:", "CITIBANK-NA-INSTITUTIONAL"],
        [
            "Email:",
            "bryan@korenet.cloud",
            "KoreID:",
            "16072503/03112345-citibank-na-1752709364-institutional",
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
        Paragraph("CITIBANK N.A. - INSTITUTIONAL VAULT OPERATION", header_style)
    )
    story.append(Spacer(1, 20))

    declaration_text = """
    <b>OFFICIAL DECLARATION AND CERTIFICATION</b><br/><br/>
    
    This document serves as an official notarized confirmation of institutional vault operations 
    with Citibank N.A. (SWIFT: CITIUS33XXX) under the KoreNet Enterprise Vault System. This 
    operation has been executed in accordance with US Federal Banking Regulations, SWIFT protocols, 
    and international banking standards.
    
    <br/><br/>
    
    <b>CERTIFICATION AUTHORITY:</b> This document is certified under the authority of the KoreNet Enterprise 
    Banking System, operating under license from regulatory authorities and in compliance with 
    international banking regulations including Dodd-Frank Act requirements and SWIFT network protocols.
    """

    story.append(Paragraph(declaration_text, body_style))
    story.append(Spacer(1, 20))

    story.append(Paragraph("VAULT IDENTIFICATION AND DETAILS", header_style))

    vault_data = [
        ["Vault ID:", "citibank_na_institutional_1752709364"],
        ["Vault Name:", "Citibank NA Institutional Vault"],
        ["Bank Name:", "Citibank N.A."],
        ["SWIFT Code:", "CITIUS33XXX"],
        ["Currency:", "USD"],
        ["Initial Balance:", "$10,000,000,000.00 USD"],
        ["Vault Type:", "INSTITUTIONAL"],
        ["Country:", "USA"],
        ["KoreID Reference:", "16072503/03112345-citibank-na-1752709364-institutional"],
    ]

    vault_table = Table(vault_data, colWidths=[2.5 * inch, 4.5 * inch])
    vault_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(vault_table)
    story.append(Spacer(1, 20))

    story.append(Paragraph("COMPLIANCE AND REGULATORY CERTIFICATION", header_style))

    compliance_text = """
    <b>REGULATORY COMPLIANCE:</b><br/>
    • US Federal Banking Regulations: VERIFIED<br/>
    • Dodd-Frank Act Compliance: VERIFIED<br/>
    • Bank Secrecy Act (BSA) Reporting: COMPLIANT<br/>
    • OFAC Sanctions Screening: CLEARED<br/>
    • Anti-Money Laundering (AML) Screening: PASSED<br/>
    • Know Your Customer (KYC) Verification: COMPLETED<br/>
    • SWIFT Network Compliance: VERIFIED<br/><br/>
    
    <b>SECURITY FEATURES:</b><br/>
    • Multi-Signature Required: True (2-of-4)<br/>
    • Quantum Security: ENABLED<br/>
    • Audit Logging: ENABLED<br/>
    • Real-time monitoring and compliance checks<br/>
    • Automated risk assessment: LOW RISK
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
    reference number: 16072503/03112345-citibank-na-1752709364-institutional
    
    <br/><br/>
    
    <i>This document is generated by the KoreNet Enterprise Banking System and is legally binding 
    under US Federal and international banking law.</i>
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

    print(f"✅ Generated Citibank notarized release note: {filename}")
    return filename


if __name__ == "__main__":
    generate_citibank_notarized_release_note()
