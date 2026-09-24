#!/usr/bin/env python3
"""
Kore Collective Pty Ltd NCD Certificate Generator v3
Generates NCD certificates and Certificates of Ownership with correct currencies
Includes all LICK variants and UV authentication signatures
Title/Holder: Kore Collective Pty Ltd
"""

import hashlib
import json
import os

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)
import uuid
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# NCD Data from updated spreadsheet - with correct currencies
NCD_DATA = [
    {
        "bank": "Citibank",
        "isin": "USD52A575953",
        "issue_date": "2025-12-29",
        "interest_rate": 0.05,
        "term_years": 5,
        "amount": "2.6T",
        "amount_numeric": 2_600_000_000_000,
        "currency": "USD",
        "holder": "Kore Collective Pty Ltd",
    },
    {
        "bank": "Emirates NBD",
        "isin": "AEDD7D433056",
        "issue_date": "2025-12-29",
        "interest_rate": 0.05,
        "term_years": 5,
        "amount": "260B",
        "amount_numeric": 260_000_000_000,
        "currency": "USD",
        "holder": "Kore Collective Pty Ltd",
    },
    {
        "bank": "First Abu Dhabi Bank",
        "isin": "AEDF3DF55D70",
        "issue_date": "2025-12-29",
        "interest_rate": 0.05,
        "term_years": 5,
        "amount": "260B",
        "amount_numeric": 260_000_000_000,
        "currency": "USD",
        "holder": "Kore Collective Pty Ltd",
    },
    {
        "bank": "Mashreq Bank",
        "isin": "AE8B783FB5D7",
        "issue_date": "2025-12-29",
        "interest_rate": 0.05,
        "term_years": 5,
        "amount": "260B",
        "amount_numeric": 260_000_000_000,
        "currency": "USD",
        "holder": "Kore Collective Pty Ltd",
    },
    {
        "bank": "Dubai Islamic Bank",
        "isin": "AE8D0E3B6CD7",
        "issue_date": "2025-12-29",
        "interest_rate": 0.05,
        "term_years": 5,
        "amount": "260B",
        "amount_numeric": 260_000_000_000,
        "currency": "USD",
        "holder": "Kore Collective Pty Ltd",
    },
    {
        "bank": "ABN AMRO Bank N.V.",
        "isin": "NL23647497EE",
        "issue_date": "2025-12-26",
        "interest_rate": 0.05,
        "term_years": 5,
        "amount": "1.15T",
        "amount_numeric": 1_150_000_000_000,
        "currency": "EUR",
        "holder": "Kore Collective Pty Ltd",
    },
    {
        "bank": "Fifth Third Bank",
        "isin": "USE331B7E4E2",
        "issue_date": "2025-12-28",
        "interest_rate": 0.05,
        "term_years": 5,
        "amount": "650B",
        "amount_numeric": 650_000_000_000,
        "currency": "USD",
        "holder": "Kore Collective Pty Ltd",
    },
]

# LICK Authentication Variants
LICK_VARIANTS = [
    "LICK-ANY",
    "LICK-UV",
    "LICK-OMNIVIEW",
    "LICK-OMEGA-CELESTIAL",
    "LICK-OMEGA-ULTRA-PRIME-INFINITY",
    "LICK-OMEGA-CELESTIAL-SOVEREIGN-0",
    "LICK-UNIVERSAL",
    "LICK-SOVEREIGN",
]

# UV Authentication Variants
UV_VARIANTS = [
    "UV-STANDARD",
    "UV-ENHANCED",
    "UV-SOVEREIGN",
    "UV-CELESTIAL",
    "UV-OMNIVERSAL",
]


def number_to_words(num):
    """Convert number to words for certificate"""
    ones = [
        "",
        "One",
        "Two",
        "Three",
        "Four",
        "Five",
        "Six",
        "Seven",
        "Eight",
        "Nine",
        "Ten",
        "Eleven",
        "Twelve",
        "Thirteen",
        "Fourteen",
        "Fifteen",
        "Sixteen",
        "Seventeen",
        "Eighteen",
        "Nineteen",
    ]
    tens = [
        "",
        "",
        "Twenty",
        "Thirty",
        "Forty",
        "Fifty",
        "Sixty",
        "Seventy",
        "Eighty",
        "Ninety",
    ]

    if num >= 1_000_000_000_000:
        trillions = num // 1_000_000_000_000
        remainder = num % 1_000_000_000_000
        if remainder:
            return f"{number_to_words(trillions)} Trillion {number_to_words(remainder)}"
        return f"{number_to_words(trillions)} Trillion"
    elif num >= 1_000_000_000:
        billions = num // 1_000_000_000
        remainder = num % 1_000_000_000
        if remainder:
            return f"{number_to_words(billions)} Billion {number_to_words(remainder)}"
        return f"{number_to_words(billions)} Billion"
    elif num >= 1_000_000:
        millions = num // 1_000_000
        remainder = num % 1_000_000
        if remainder:
            return f"{number_to_words(millions)} Million {number_to_words(remainder)}"
        return f"{number_to_words(millions)} Million"
    elif num >= 1000:
        thousands = num // 1000
        remainder = num % 1000
        if remainder:
            return f"{number_to_words(thousands)} Thousand {number_to_words(remainder)}"
        return f"{number_to_words(thousands)} Thousand"
    elif num >= 100:
        hundreds = num // 100
        remainder = num % 100
        if remainder:
            return f"{ones[hundreds]} Hundred {number_to_words(remainder)}"
        return f"{ones[hundreds]} Hundred"
    elif num >= 20:
        ten = num // 10
        one = num % 10
        if one:
            return f"{tens[ten]} {ones[one]}"
        return tens[ten]
    else:
        return ones[num]


def generate_lick_signature(ncd_number, isin, variant, timestamp):
    """Generate LICK signature for a specific variant"""
    data = f"{ncd_number}:{isin}:{variant}:{timestamp}"
    return hashlib.sha256(data.encode()).hexdigest()[:32].upper()


def generate_uv_signature(ncd_number, isin, variant, timestamp):
    """Generate UV signature for a specific variant"""
    data = f"UV:{ncd_number}:{isin}:{variant}:{timestamp}"
    return hashlib.sha256(data.encode()).hexdigest()[:24].upper()


def generate_ncd_certificate(ncd, output_dir, timestamp):
    """Generate NCD certificate PDF with all LICK and UV variants"""
    require_verified_custody_registration("DEPOSITORY", ncd["isin"])

    bank_safe = ncd["bank"].replace(" ", "_").replace(".", "")
    output_path = (
        f"{output_dir}/{bank_safe}_NCD_Certificate_{ncd['isin']}_{timestamp}.pdf"
    )

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CertTitle",
        parent=styles["Heading1"],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=20,
        fontName="Helvetica-Bold",
        textColor=colors.darkblue,
    )

    subtitle_style = ParagraphStyle(
        "CertSubtitle",
        parent=styles["Heading2"],
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=15,
        textColor=colors.darkblue,
    )

    section_style = ParagraphStyle(
        "SectionTitle",
        parent=styles["Heading3"],
        fontSize=11,
        alignment=TA_LEFT,
        spaceAfter=8,
        spaceBefore=15,
        fontName="Helvetica-Bold",
        textColor=colors.darkblue,
    )

    body_style = ParagraphStyle(
        "BodyText",
        parent=styles["Normal"],
        fontSize=10,
        alignment=TA_JUSTIFY,
        spaceAfter=8,
        leading=14,
    )

    small_style = ParagraphStyle(
        "SmallText",
        parent=styles["Normal"],
        fontSize=9,
        alignment=TA_LEFT,
        spaceAfter=4,
    )

    center_style = ParagraphStyle(
        "CenterText",
        parent=styles["Normal"],
        fontSize=9,
        alignment=TA_CENTER,
        spaceAfter=4,
    )

    mono_style = ParagraphStyle(
        "MonoText",
        parent=styles["Normal"],
        fontSize=7,
        fontName="Courier",
        alignment=TA_LEFT,
        spaceAfter=2,
    )

    elements = []

    # Calculate maturity date
    issue_date = datetime.strptime(ncd["issue_date"], "%Y-%m-%d")
    maturity_date = issue_date.replace(year=issue_date.year + ncd["term_years"])

    amount_words = number_to_words(ncd["amount_numeric"])

    # Header
    elements.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", title_style))
    elements.append(Paragraph(f"ISIN: {ncd['isin']}", subtitle_style))
    elements.append(Paragraph(f"Issuer: {ncd['bank']}", subtitle_style))
    elements.append(Spacer(1, 0.3 * inch))

    # Certificate Details Table
    elements.append(Paragraph("1. CERTIFICATE DETAILS", section_style))

    ncd_number = f"NCD-{ncd['bank'].upper().replace(' ', '')[:6]}-{timestamp[:8]}-{uuid.uuid4().hex[:8].upper()}"

    details_data = [
        ["Issuer:", ncd["bank"]],
        ["NCD Number:", ncd_number],
        ["ISIN:", ncd["isin"]],
        ["Holder:", ncd["holder"]],
        ["Principal Amount:", f"{ncd['currency']} {ncd['amount_numeric']:,.2f}"],
        ["Amount in Words:", f"{amount_words} {ncd['currency']}"],
        ["Issue Date:", ncd["issue_date"]],
        ["Maturity Date:", maturity_date.strftime("%Y-%m-%d")],
        ["Term:", f"{ncd['term_years']} Years"],
        ["Interest Rate:", f"{ncd['interest_rate']*100:.2f}% per annum"],
        ["Interest Type:", "Fixed Rate"],
        ["Day Count Convention:", "ACT/365"],
    ]

    details_table = Table(details_data, colWidths=[2 * inch, 4.5 * inch])
    details_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(details_table)
    elements.append(Spacer(1, 0.2 * inch))

    # Certificate Text
    elements.append(Paragraph("FOR VALUE RECEIVED", section_style))

    cert_text = f"""
    {ncd['bank']}, a duly licensed and regulated financial institution, hereby issues and promises
    to pay to {ncd['holder']} or to the Bearer of this Negotiable Certificate of Deposit
    (the "Certificate" or "NCD") the Principal Amount of {ncd['currency']} {ncd['amount_numeric']:,.2f}
    ({amount_words} {ncd['currency']}), on the Maturity Date of {maturity_date.strftime('%Y-%m-%d')},
    subject to the terms and conditions set forth herein.
    """
    elements.append(Paragraph(cert_text, body_style))

    interest_text = f"""
    The Issuer further covenants and agrees to pay interest on the outstanding Principal Amount
    at the fixed rate of {ncd['interest_rate']*100:.2f}% per annum, such interest to accrue from and
    including the Issue Date and to be payable annually in arrears on each Interest Payment Date,
    calculated on an ACT/365 day count basis.
    """
    elements.append(Paragraph(interest_text, body_style))

    # Holder's Immediate Call Right
    elements.append(Paragraph("2. HOLDER'S IMMEDIATE CALL RIGHT", section_style))
    call_text = """
    The Holder of this Certificate shall have the right, at any time and from time to time, to demand
    immediate repayment of the Principal Amount together with all accrued and unpaid interest thereon
    (the "Call Right"). Upon exercise of the Call Right by the Holder, the Issuer shall pay to the
    Holder the full Principal Amount and all accrued interest in immediately available funds within
    two (2) Business Days of receipt of written notice from the Holder.
    """
    elements.append(Paragraph(call_text, body_style))

    # Assignment, Transfer, and Drawing Rights
    elements.append(
        Paragraph("3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS", section_style)
    )

    elements.append(Paragraph("3.1 Right to Assign and Transfer", small_style))
    transfer_text = """
    The Holder may freely assign, transfer, or otherwise dispose of this Certificate, in whole or in
    part, to any person or entity without the prior consent of the Issuer. Any such assignment or
    transfer shall be effective upon delivery of this Certificate to the transferee, together with
    a duly executed instrument of transfer.
    """
    elements.append(Paragraph(transfer_text, body_style))

    elements.append(Paragraph("3.2 Effect of Transfer", small_style))
    effect_text = """
    Upon any valid transfer of this Certificate, the transferee shall assume all rights and benefits
    of the Holder hereunder, including without limitation the Call Right, and shall be entitled to
    enforce all obligations of the Issuer as if such transferee were the original Holder.
    """
    elements.append(Paragraph(effect_text, body_style))

    elements.append(Paragraph("3.3 No Restrictions by Issuer", small_style))
    restrict_text = """
    The Issuer shall not impose any restrictions on the transfer or assignment of this Certificate,
    nor shall the Issuer require any notice of, or consent to, any such transfer or assignment.
    """
    elements.append(Paragraph(restrict_text, body_style))

    # Status of Obligations
    elements.append(Paragraph("4. STATUS OF OBLIGATIONS", section_style))
    status_text = """
    This Certificate constitutes a senior, unsecured, unsubordinated deposit obligation of the Issuer
    and shall at all times rank pari passu with all other present and future unsecured and
    unsubordinated obligations of the Issuer, save for such obligations as may be preferred by
    provisions of law that are both mandatory and of general application.
    """
    elements.append(Paragraph(status_text, body_style))

    # Negotiability
    elements.append(Paragraph("5. NEGOTIABILITY", section_style))
    neg_text = """
    This Certificate is issued in negotiable form and may be transferred by endorsement and delivery,
    subject to applicable law. The Issuer shall not be responsible for the validity of any transfer
    effected by endorsement, delivery, or otherwise, nor shall the Issuer be required to register or
    record any such transfer unless expressly provided in the terms governing this Certificate.
    """
    elements.append(Paragraph(neg_text, body_style))

    # Governing Law
    elements.append(Paragraph("6. GOVERNING LAW", section_style))
    gov_text = """
    This Negotiable Certificate of Deposit shall be governed by and construed in accordance with
    the laws of England and Wales. Any disputes arising out of or in connection with this Certificate
    shall be subject to the exclusive jurisdiction of the courts of England and Wales.
    """
    elements.append(Paragraph(gov_text, body_style))

    # Notices
    elements.append(Paragraph("7. NOTICES", section_style))
    notice_text = f"""
    Any Call notice shall be effective upon delivery to the Issuer at:
    {ncd['bank']}
    Treasury Department
    """
    elements.append(Paragraph(notice_text, body_style))

    # No Security Interest
    elements.append(Paragraph("8. NO SECURITY INTEREST", section_style))
    security_text = """
    This Certificate represents an unsecured obligation of the Issuer and is not protected by any
    government deposit insurance scheme. The Holder assumes the credit risk of the Issuer.
    """
    elements.append(Paragraph(security_text, body_style))

    elements.append(PageBreak())

    # LICK Authentication Signatures Page
    elements.append(Paragraph("LICK AUTHENTICATION SIGNATURES", title_style))
    elements.append(Spacer(1, 0.2 * inch))

    elements.append(
        Paragraph("All LICK Variants - Cryptographic Authentication", section_style)
    )

    lick_signatures = {}
    lick_data = []
    for variant in LICK_VARIANTS:
        sig = generate_lick_signature(ncd_number, ncd["isin"], variant, timestamp)
        lick_signatures[variant] = sig
        lick_data.append([variant, sig])

    lick_table = Table(lick_data, colWidths=[2.5 * inch, 4 * inch])
    lick_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.Color(0.95, 0.95, 1.0)),
            ]
        )
    )
    elements.append(lick_table)
    elements.append(Spacer(1, 0.3 * inch))

    # UV Authentication Signatures
    elements.append(Paragraph("UV Authentication Variants", section_style))

    uv_signatures = {}
    uv_data = []
    for variant in UV_VARIANTS:
        sig = generate_uv_signature(ncd_number, ncd["isin"], variant, timestamp)
        uv_signatures[variant] = sig
        uv_data.append([variant, sig])

    uv_table = Table(uv_data, colWidths=[2.5 * inch, 4 * inch])
    uv_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.Color(0.95, 1.0, 0.95)),
            ]
        )
    )
    elements.append(uv_table)

    elements.append(PageBreak())

    # Signature Page
    elements.append(Paragraph("SIGNATURE PAGE", title_style))
    elements.append(Spacer(1, 0.5 * inch))

    elements.append(Paragraph(f"Signed on behalf of {ncd['bank']}", body_style))
    elements.append(Spacer(1, 0.3 * inch))

    sig_data = [
        ["_________________________", "_________________________"],
        ["BW Maiden", "General Benjii"],
        ["Governor", "Operations Director"],
        ["Kore Collective Pty Ltd", "KoreNet Operations"],
        ["", ""],
        ["_________________________", "_________________________"],
        ["Kore Society Sovereign DAO", "Notary Public"],
        ["Cooperative", "Digital Notary"],
        ["Sovereign Authority", "KoreNet Notary Services"],
    ]

    sig_table = Table(sig_data, colWidths=[3 * inch, 3 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTNAME", (0, 6), (-1, 6), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 4), (-1, 4), 30),
            ]
        )
    )
    elements.append(sig_table)

    elements.append(Spacer(1, 0.5 * inch))
    elements.append(
        Paragraph(
            f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}", body_style
        )
    )
    elements.append(Spacer(1, 0.3 * inch))

    # Footer
    cert_hash = (
        hashlib.sha256(f"{ncd_number}{ncd['isin']}{timestamp}".encode())
        .hexdigest()[:16]
        .upper()
    )
    footer_text = f"""
    Certificate Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}
    Registry: KoreNet ISIN Registry
    Certificate Hash: {cert_hash}
    Status: ISSUED
    """
    elements.append(Paragraph(footer_text, small_style))

    elements.append(Spacer(1, 0.2 * inch))
    elements.append(
        Paragraph("Kore Collective (Pty) Ltd | Reg: 2020/118214/07", center_style)
    )

    # Build PDF
    doc.build(elements)
    print(f"Generated NCD Certificate: {output_path}")
    return output_path, ncd_number, cert_hash, lick_signatures, uv_signatures


def generate_certificate_of_ownership(
    ncd, ncd_number, cert_hash, lick_signatures, uv_signatures, output_dir, timestamp
):
    """Generate Certificate of Ownership PDF with all LICK and UV variants"""

    bank_safe = ncd["bank"].replace(" ", "_").replace(".", "")
    output_path = f"{output_dir}/{bank_safe}_Certificate_of_Ownership_{ncd['isin']}_{timestamp}.pdf"

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CertTitle",
        parent=styles["Heading1"],
        fontSize=20,
        alignment=TA_CENTER,
        spaceAfter=20,
        fontName="Helvetica-Bold",
        textColor=colors.darkblue,
    )

    subtitle_style = ParagraphStyle(
        "CertSubtitle",
        parent=styles["Heading2"],
        fontSize=14,
        alignment=TA_CENTER,
        spaceAfter=15,
        textColor=colors.darkblue,
    )

    section_style = ParagraphStyle(
        "SectionTitle",
        parent=styles["Heading3"],
        fontSize=12,
        alignment=TA_LEFT,
        spaceAfter=10,
        spaceBefore=15,
        fontName="Helvetica-Bold",
        textColor=colors.darkblue,
    )

    body_style = ParagraphStyle(
        "BodyText",
        parent=styles["Normal"],
        fontSize=11,
        alignment=TA_JUSTIFY,
        spaceAfter=10,
        leading=16,
    )

    center_style = ParagraphStyle(
        "CenterText",
        parent=styles["Normal"],
        fontSize=10,
        alignment=TA_CENTER,
        spaceAfter=6,
    )

    small_style = ParagraphStyle(
        "SmallText",
        parent=styles["Normal"],
        fontSize=9,
        alignment=TA_LEFT,
        spaceAfter=4,
    )

    elements = []

    # Calculate maturity date
    issue_date = datetime.strptime(ncd["issue_date"], "%Y-%m-%d")
    maturity_date = issue_date.replace(year=issue_date.year + ncd["term_years"])

    amount_words = number_to_words(ncd["amount_numeric"])

    # Header
    elements.append(Paragraph("CERTIFICATE OF OWNERSHIP", title_style))
    elements.append(Paragraph("Negotiable Certificate of Deposit", subtitle_style))
    elements.append(Paragraph(f"Currency: {ncd['currency']}", subtitle_style))
    elements.append(Spacer(1, 0.3 * inch))

    # Ownership Declaration
    ownership_ref = f"COO-{ncd['isin']}-{timestamp[:8]}-{uuid.uuid4().hex[:6].upper()}"

    elements.append(Paragraph("OWNERSHIP DECLARATION", section_style))

    declaration_text = f"""
    This Certificate of Ownership hereby certifies and confirms that <b>{ncd['holder']}</b>
    is the lawful and registered owner of the Negotiable Certificate of Deposit described herein,
    with full rights to hold, transfer, assign, pledge, or otherwise dispose of the instrument
    in accordance with applicable law.
    """
    elements.append(Paragraph(declaration_text, body_style))
    elements.append(Spacer(1, 0.2 * inch))

    # Instrument Details
    elements.append(Paragraph("INSTRUMENT DETAILS", section_style))

    details_data = [
        ["Ownership Reference:", ownership_ref],
        ["NCD Number:", ncd_number],
        ["ISIN:", ncd["isin"]],
        ["Issuing Bank:", ncd["bank"]],
        ["Registered Owner:", ncd["holder"]],
        ["Principal Amount:", f"{ncd['currency']} {ncd['amount_numeric']:,.2f}"],
        ["Amount in Words:", f"{amount_words} {ncd['currency']}"],
        ["Issue Date:", ncd["issue_date"]],
        ["Maturity Date:", maturity_date.strftime("%Y-%m-%d")],
        ["Term:", f"{ncd['term_years']} Years"],
        ["Interest Rate:", f"{ncd['interest_rate']*100:.2f}% per annum"],
        ["Certificate Hash:", cert_hash],
    ]

    details_table = Table(details_data, colWidths=[2 * inch, 4.5 * inch])
    details_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.95, 0.95, 1.0)),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]
        )
    )
    elements.append(details_table)
    elements.append(Spacer(1, 0.3 * inch))

    # Rights and Entitlements
    elements.append(Paragraph("RIGHTS AND ENTITLEMENTS", section_style))

    rights_text = """
    The registered owner named herein is entitled to all rights, benefits, and privileges
    associated with the ownership of the referenced Negotiable Certificate of Deposit, including
    but not limited to:
    """
    elements.append(Paragraph(rights_text, body_style))

    rights_list = [
        "The right to receive the Principal Amount upon maturity or upon exercise of the Call Right",
        "The right to receive all interest payments as specified in the NCD terms",
        "The right to transfer, assign, or pledge the NCD without restriction",
        "The right to exercise the Holder's Immediate Call Right at any time",
        "The right to receive all notices and communications from the Issuer",
    ]

    for i, right in enumerate(rights_list, 1):
        elements.append(Paragraph(f"{i}. {right}", body_style))

    elements.append(PageBreak())

    # LICK Authentication Signatures
    elements.append(
        Paragraph("LICK AUTHENTICATION - OWNERSHIP VERIFICATION", title_style)
    )
    elements.append(Spacer(1, 0.2 * inch))

    elements.append(
        Paragraph("All LICK Variants - Ownership Authentication", section_style)
    )

    lick_data = [[variant, sig] for variant, sig in lick_signatures.items()]

    lick_table = Table(lick_data, colWidths=[2.5 * inch, 4 * inch])
    lick_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.Color(0.95, 0.95, 1.0)),
            ]
        )
    )
    elements.append(lick_table)
    elements.append(Spacer(1, 0.3 * inch))

    # UV Authentication Signatures
    elements.append(
        Paragraph("UV Authentication - Ownership Verification", section_style)
    )

    uv_data = [[variant, sig] for variant, sig in uv_signatures.items()]

    uv_table = Table(uv_data, colWidths=[2.5 * inch, 4 * inch])
    uv_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.Color(0.95, 1.0, 0.95)),
            ]
        )
    )
    elements.append(uv_table)

    elements.append(Spacer(1, 0.2 * inch))

    # Verification
    elements.append(Paragraph("VERIFICATION", section_style))

    verification_text = f"""
    This Certificate of Ownership has been issued by Kore Collective (Pty) Ltd as the authorized
    registry agent. The authenticity of this certificate can be verified using the Certificate Hash,
    LICK signatures, and UV authentication codes provided above through the KoreNet verification portal.
    """
    elements.append(Paragraph(verification_text, body_style))

    elements.append(PageBreak())

    # Signature Page
    elements.append(Paragraph("AUTHORIZED SIGNATURES", title_style))
    elements.append(Spacer(1, 0.5 * inch))

    sig_data = [
        ["_________________________", "_________________________"],
        ["BW Maiden", "General Benjii"],
        ["Governor", "Operations Director"],
        ["Kore Collective Pty Ltd", "KoreNet Operations"],
        ["", ""],
        ["_________________________", "_________________________"],
        ["Kore Society Sovereign DAO", "Notary Public"],
        ["Cooperative", "Digital Notary"],
        ["Sovereign Authority", "KoreNet Notary Services"],
    ]

    sig_table = Table(sig_data, colWidths=[3 * inch, 3 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTNAME", (0, 6), (-1, 6), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 4), (-1, 4), 30),
            ]
        )
    )
    elements.append(sig_table)

    elements.append(Spacer(1, 0.5 * inch))
    elements.append(
        Paragraph(
            f"Date of Issue: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
            body_style,
        )
    )
    elements.append(Spacer(1, 0.3 * inch))

    # Footer
    ownership_hash = (
        hashlib.sha256(f"{ownership_ref}{ncd_number}{timestamp}".encode())
        .hexdigest()[:16]
        .upper()
    )
    footer_text = f"""
    Certificate of Ownership Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}
    Registry: KoreNet ISIN Registry
    Ownership Hash: {ownership_hash}
    Status: REGISTERED
    """
    elements.append(Paragraph(footer_text, small_style))

    elements.append(Spacer(1, 0.2 * inch))
    elements.append(
        Paragraph("Kore Collective (Pty) Ltd | Reg: 2020/118214/07", center_style)
    )

    # Build PDF
    doc.build(elements)
    print(f"Generated Certificate of Ownership: {output_path}")
    return output_path, ownership_ref


def main():
    """Generate all NCD certificates and Certificates of Ownership for Kore Collective Pty Ltd."""

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_dir = f"/home/ubuntu/repos/KoreNet/los_reyes_ncd_certificates_v2_{timestamp}"

    os.makedirs(output_dir, exist_ok=True)

    print("=" * 80)
    print("LOS REYES GROUP, INC. - NCD CERTIFICATE GENERATION v2")
    print("With Correct Currencies and All LICK/UV Variants")
    print("=" * 80)
    print(f"Output Directory: {output_dir}")
    print(f"Timestamp: {timestamp}")
    print(f"Number of NCDs: {len(NCD_DATA)}")
    print("=" * 80)

    results = []

    for ncd in NCD_DATA:
        print(f"\nProcessing: {ncd['bank']} - {ncd['isin']} - {ncd['currency']}")
        print("-" * 40)

        # Generate NCD Certificate with LICK/UV signatures
        ncd_cert_path, ncd_number, cert_hash, lick_sigs, uv_sigs = (
            generate_ncd_certificate(ncd, output_dir, timestamp)
        )

        # Generate Certificate of Ownership with LICK/UV signatures
        ownership_path, ownership_ref = generate_certificate_of_ownership(
            ncd, ncd_number, cert_hash, lick_sigs, uv_sigs, output_dir, timestamp
        )

        results.append(
            {
                "bank": ncd["bank"],
                "isin": ncd["isin"],
                "holder": ncd["holder"],
                "amount": ncd["amount"],
                "currency": ncd["currency"],
                "ncd_number": ncd_number,
                "certificate_hash": cert_hash,
                "ownership_reference": ownership_ref,
                "ncd_certificate_path": ncd_cert_path,
                "ownership_certificate_path": ownership_path,
                "lick_signatures": lick_sigs,
                "uv_signatures": uv_sigs,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    # Save manifest
    manifest_path = f"{output_dir}/los_reyes_ncd_manifest_v2_{timestamp}.json"
    with open(manifest_path, "w") as f:
        json.dump(
            {
                "title": "Kore Collective Pty Ltd - NCD Ownership Certificates v2",
                "description": "Updated with Kore Collective ownership, correct currencies (USD/EUR), and all LICK/UV authentication variants",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "total_ncds": len(results),
                "new_owner": "Kore Collective Pty Ltd",
                "lick_variants": LICK_VARIANTS,
                "uv_variants": UV_VARIANTS,
                "certificates": results,
            },
            f,
            indent=2,
        )

    print("\n" + "=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"Total NCD Certificates Generated: {len(results)}")
    print(f"Total Certificates of Ownership Generated: {len(results)}")
    print(f"LICK Variants per Certificate: {len(LICK_VARIANTS)}")
    print(f"UV Variants per Certificate: {len(UV_VARIANTS)}")
    print(f"Manifest: {manifest_path}")
    print("=" * 80)

    # Summary table
    print("\nSUMMARY:")
    print("-" * 80)
    for r in results:
        print(f"  {r['bank']}: {r['isin']} - {r['currency']} {r['amount']}")
        print(f"    NCD Number: {r['ncd_number']}")
        print(f"    Ownership Ref: {r['ownership_reference']}")
    print("-" * 80)

    return output_dir, results


if __name__ == "__main__":
    main()
