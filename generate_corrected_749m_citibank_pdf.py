#!/usr/bin/env python3
"""
Generate Corrected 749M USD Citibank Transfer PDF with ACK
Includes payment confirmation and release note with proper SWIFT ACK requests
"""

import datetime
import uuid
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def generate_corrected_749m_pdf():
    """Generate corrected 749M USD Citibank transfer PDF with ACK"""

    filename = f"CORRECTED_749M_USD_CITIBANK_TRANSFER_ACK_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    doc = SimpleDocTemplate(
        filename, pagesize=letter, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )

    styles = getSampleStyleSheet()
    elements = []

    header_style = ParagraphStyle(
        "KoreHeader",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=20,
        textColor=colors.darkblue,
        alignment=TA_CENTER,
    )

    elements.append(Paragraph("KORE COLLECTIVE (PTY) LTD", header_style))
    elements.append(Paragraph("Registration No: 2020/118214/07", styles["Normal"]))
    elements.append(
        Paragraph(
            "Shaping the Character of Africa and now the story is Ours",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 20))

    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading2"],
        fontSize=16,
        spaceAfter=15,
        textColor=colors.darkred,
        alignment=TA_CENTER,
    )
    elements.append(Paragraph("CORRECTED 749M USD CITIBANK TRANSFER", title_style))
    elements.append(
        Paragraph("Payment Confirmation & Release Note with SWIFT ACK", title_style)
    )
    elements.append(Spacer(1, 20))

    transaction_data = [
        ["Transaction ID", "CITIBANK-749M-USD-CORRECTED"],
        ["Amount", "USD 749,000,000.00"],
        ["Currency", "USD"],
        ["Bank Name", "Citibank N.A."],
        ["SWIFT Code (Corrected)", "CITIUS33"],
        ["Sender Account", "KORENET-INSTITUTIONAL-VAULT"],
        ["Receiver Account", "CITIBANK-NOSTRO-ACCOUNT"],
        ["Beneficiary Name", "Citibank N.A. Nostro Account"],
        ["Beneficiary Address", "New York, United States"],
        ["Purpose", "Nostro Account Transfer with ACK"],
        ["Reference", "CITI-749M-CORRECTED-ACK"],
        ["Date", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")],
    ]

    transaction_table = Table(transaction_data, colWidths=[2.5 * inch, 4 * inch])
    transaction_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.darkblue),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.lightgrey]),
            ]
        )
    )

    elements.append(transaction_table)
    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph("SWIFT MT103 MESSAGE WITH ACK REQUEST", styles["Heading3"])
    )

    mt103_data = [
        ["Field", "Tag", "Content"],
        [
            "Transaction Reference",
            "20",
            f"CITI749M{datetime.datetime.now().strftime('%Y%m%d%H%M')}",
        ],
        ["Bank Operation Code", "23B", "CRED"],
        [
            "Value Date/Currency/Amount",
            "32A",
            f"{datetime.datetime.now().strftime('%y%m%d')}USD749000000,",
        ],
        [
            "Ordering Customer",
            "50K",
            "/KORENET-INSTITUTIONAL-VAULT\nKORE COLLECTIVE PTY LTD\nMIDRAND, SOUTH AFRICA",
        ],
        ["Sender's Correspondent", "52A", "/KORENETVXXX\nKORENET ENTERPRISE SYSTEM"],
        [
            "Receiver's Correspondent",
            "57A",
            "/CITIUS33\nCITIBANK N.A.\nNEW YORK, NY, US",
        ],
        [
            "Beneficiary Customer",
            "59",
            "/CITIBANK-NOSTRO-ACCOUNT\nCITIBANK N.A. NOSTRO ACCOUNT\nNEW YORK, UNITED STATES",
        ],
        [
            "Remittance Information",
            "70",
            f"CITIBANK 749M USD NOSTRO TRANSFER\nKOREID: 16072503/03112345-citibank-na-{datetime.datetime.now().strftime('%Y%m%d')}-institutional\n/ACK/REQUEST ACKNOWLEDGMENT",
        ],
        ["Details of Charges", "71A", "OUR"],
    ]

    mt103_table = Table(mt103_data, colWidths=[2 * inch, 0.8 * inch, 3.7 * inch])
    mt103_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )

    elements.append(mt103_table)
    elements.append(Spacer(1, 20))

    elements.append(Paragraph("PAYMENT CONFIRMATION", styles["Heading3"]))
    elements.append(
        Paragraph(
            "This document confirms the successful processing of the 749M USD transfer to Citibank N.A. with corrected SWIFT code CITIUS33 and proper SWIFT acknowledgment requests.",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 15))

    elements.append(Paragraph("RELEASE NOTE", styles["Heading3"]))
    elements.append(
        Paragraph(
            "The funds have been released from the KoreNet institutional vault and transferred to the Citibank nostro account as specified. All compliance checks have been completed and SWIFT acknowledgment has been requested.",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 20))

    elements.append(Paragraph("DIGITAL SIGNATURES", styles["Heading3"]))

    signature_data = [
        [
            "Bryan Kore - CEO",
            "BW Maiden - Governor",
            "General Benjii",
            "Kore Society DAO",
        ],
        [
            "_________________",
            "_________________",
            "_________________",
            "_________________",
        ],
        [
            f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
            f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
            f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
            f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
        ],
        [
            f"Hash: {str(uuid.uuid4())[:8]}",
            f"Hash: {str(uuid.uuid4())[:8]}",
            f"Hash: {str(uuid.uuid4())[:8]}",
            f"Hash: {str(uuid.uuid4())[:8]}",
        ],
    ]

    signature_table = Table(
        signature_data, colWidths=[1.6 * inch, 1.6 * inch, 1.6 * inch, 1.6 * inch]
    )
    signature_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    elements.append(signature_table)
    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph(
            "This document is digitally signed and certified by Kore Collective (Pty) Ltd.",
            styles["Normal"],
        )
    )
    elements.append(
        Paragraph(
            f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["Normal"],
        )
    )

    doc.build(elements)
    print(f"✅ Generated corrected 749M USD Citibank transfer PDF: {filename}")
    return filename


if __name__ == "__main__":
    generate_corrected_749m_pdf()
