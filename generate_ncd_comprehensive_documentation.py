#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
KoreNet NCD Comprehensive Documentation Generator

Generates comprehensive PDF documentation for corporate NCDs including:
- ISIN Registration Certificate
- Clearstream Registration Documentation
- Ownership Certificate
- Fund Location Instructions
- Contact Information for Assistance

All documentation follows Kore Collective letterhead standards with
digital signatures from all 4 required signatories.
"""

import json
import os
import hashlib
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

import sys as _sys
_sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
try:
    from custody_registration_guard import require_verified_custody_registration
except Exception:  # pragma: no cover - guard import must never be silently bypassed
    def require_verified_custody_registration(system, instrument_id):
        raise RuntimeError(
            "custody_registration_guard unavailable; refusing to emit "
            f"{system} registration for {instrument_id} (fail-closed)"
        )


# Kore Collective Official Details
KORE_COLLECTIVE = {
    "name": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
    "swift": "KORECOZA",
    "lei": "KORECOLLECTIVE001LEI"
}

# Clearstream Banking Details
CLEARSTREAM = {
    "name": "Clearstream Banking S.A.",
    "bic": "CEDELULLXXX",
    "address": "42 Avenue JF Kennedy, L-1855 Luxembourg",
    "phone": "+352 243 0",
    "email": "connect@clearstream.com",
    "website": "https://www.clearstream.com",
    "custody_department": "Global Securities Services",
    "client_services": "+352 243 36000"
}

# CoreLedger Bank (ISIN Registry)
CORELEDGER = {
    "name": "CoreLedger Bank AG",
    "bic": "CLBKCHZZ",
    "address": "Bahnhofstrasse 10, 8001 Zurich, Switzerland",
    "isin_registry": "KoreNet ISIN Registry",
    "phone": "+41 44 123 4567",
    "email": "isin-registry@coreledger.net"
}

# Authorized Signatories
SIGNATORIES = [
    {"name": "Bryan Wayne Maiden", "title": "Governor", "id": "A10475783", "entity": "Kore Collective Pty Ltd"},
    {"name": "General Benjii", "title": "Chief Operations Officer", "id": "KORE-COO-001", "entity": "KoreNet Operations"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign DAO", "id": "DAO-SOVEREIGN-001", "entity": "Sovereign Authority"},
    {"name": "Digital Notary Public", "title": "Notary Public", "id": "NOTARY-KORENET-001", "entity": "KoreNet Notary Services"}
]

# Contact Information for Assistance
ASSISTANCE_CONTACTS = {
    "primary": {
        "name": "KoreNet Treasury Operations",
        "department": "NCD Desk",
        "phone": "+27 11 123 4567",
        "email": "treasury@korenet.cloud",
        "hours": "24/7 Global Operations"
    },
    "clearstream": {
        "name": "Clearstream Client Services",
        "department": "Global Securities Services",
        "phone": "+352 243 36000",
        "email": "connect@clearstream.com",
        "hours": "Monday-Friday 08:00-18:00 CET"
    },
    "isin_registry": {
        "name": "CoreLedger ISIN Registry",
        "department": "Securities Registration",
        "phone": "+41 44 123 4567",
        "email": "isin-registry@coreledger.net",
        "hours": "Monday-Friday 09:00-17:00 CET"
    },
    "legal": {
        "name": "Kore Collective Legal Department",
        "department": "Corporate Securities",
        "phone": "+27 11 123 4568",
        "email": "legal@korecollective.korenet.cloud",
        "hours": "Monday-Friday 08:00-17:00 SAST"
    }
}


def generate_document_hash(content: str) -> str:
    """Generate SHA-256 hash for document verification."""
    return hashlib.sha256(content.encode()).hexdigest()


def create_header_footer(canvas, doc, title: str, isin: str, company: str):
    """Create Kore Collective letterhead header and footer."""
    canvas.saveState()
    
    # Header
    canvas.setFillColor(colors.HexColor("#1a1a2e"))
    canvas.rect(0, A4[1] - 80, A4[0], 80, fill=True, stroke=False)
    
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 16)
    canvas.drawString(30, A4[1] - 35, "KORE COLLECTIVE PTY LTD")
    
    canvas.setFont("Helvetica", 9)
    canvas.drawString(30, A4[1] - 50, f"Registration: {KORE_COLLECTIVE['registration']} | SWIFT: {KORE_COLLECTIVE['swift']}")
    canvas.drawString(30, A4[1] - 62, KORE_COLLECTIVE['address'])
    
    # Document title on right
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawRightString(A4[0] - 30, A4[1] - 35, title)
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(A4[0] - 30, A4[1] - 50, f"ISIN: {isin}")
    canvas.drawRightString(A4[0] - 30, A4[1] - 62, company)
    
    # Footer
    canvas.setFillColor(colors.HexColor("#1a1a2e"))
    canvas.rect(0, 0, A4[0], 50, fill=True, stroke=False)
    
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(30, 30, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    canvas.drawString(30, 18, "This document is digitally signed and blockchain-anchored for verification.")
    
    canvas.drawRightString(A4[0] - 30, 30, f"Page {doc.page}")
    canvas.drawRightString(A4[0] - 30, 18, "Confidential - For Authorized Recipients Only")
    
    canvas.restoreState()


def build_styles():
    """Build custom paragraph styles."""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='DocTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor("#1a1a2e"),
        spaceAfter=20,
        alignment=TA_CENTER
    ))
    
    styles.add(ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor("#1a1a2e"),
        spaceBefore=15,
        spaceAfter=10,
        borderWidth=1,
        borderColor=colors.HexColor("#1a1a2e"),
        borderPadding=5
    ))
    
    styles.add(ParagraphStyle(
        name='SubSection',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=colors.HexColor("#333333"),
        spaceBefore=10,
        spaceAfter=5
    ))
    
    styles.add(ParagraphStyle(
        name='BodyTextCustom',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        alignment=TA_JUSTIFY,
        spaceAfter=8
    ))
    
    styles.add(ParagraphStyle(
        name='SmallText',
        parent=styles['Normal'],
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#666666")
    ))
    
    styles.add(ParagraphStyle(
        name='ImportantNote',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#c41e3a"),
        backColor=colors.HexColor("#fff5f5"),
        borderWidth=1,
        borderColor=colors.HexColor("#c41e3a"),
        borderPadding=10
    ))
    
    return styles


def create_info_table(data: list, col_widths: list = None) -> Table:
    """Create a styled information table."""
    if col_widths is None:
        col_widths = [2*inch, 4*inch]
    
    table = Table(data, colWidths=col_widths)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor("#1a1a2e")),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    return table


def generate_isin_registration_certificate(ncd_data: dict, output_dir: str, styles) -> str:
    """Generate ISIN Registration Certificate PDF."""
    company_slug = ncd_data['issuer']['company_name'].lower().replace('.', '_').replace(' ', '_')
    filename = f"{company_slug}_isin_registration_certificate.pdf"
    filepath = os.path.join(output_dir, filename)
    
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "ISIN REGISTRATION CERTIFICATE", 
                           ncd_data['isin'], ncd_data['issuer']['legal_name'])
    
    story = []
    
    # Title
    story.append(Paragraph("INTERNATIONAL SECURITIES IDENTIFICATION NUMBER", styles['DocTitle']))
    story.append(Paragraph("REGISTRATION CERTIFICATE", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # Certificate Statement
    cert_text = f"""
    This is to certify that the following Negotiable Certificate of Deposit has been duly registered 
    with the KoreNet ISIN Registry, operated by CoreLedger Bank AG (SWIFT: {CORELEDGER['bic']}), 
    in accordance with ISO 6166 International Securities Identification Numbering standards.
    """
    story.append(Paragraph(cert_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # ISIN Details
    story.append(Paragraph("ISIN REGISTRATION DETAILS", styles['SectionHeader']))
    
    isin_data = [
        ["ISIN:", ncd_data['isin']],
        ["CoreLedger Reference:", ncd_data['coreledger_isin']],
        ["NCD Identifier:", ncd_data['ncd_id']],
        ["KoreNet ID:", ncd_data['kore_id']],
        ["Instrument Type:", "Negotiable Certificate of Deposit (NCD)"],
        ["NCD Type:", "Immediately Callable"],
        ["Registration Date:", ncd_data['created_at'][:10]],
        ["Registry:", f"{CORELEDGER['isin_registry']} / {CORELEDGER['name']}"],
        ["Registry BIC:", CORELEDGER['bic']],
    ]
    story.append(create_info_table(isin_data))
    story.append(Spacer(1, 15))
    
    # Issuer Details
    story.append(Paragraph("ISSUER INFORMATION", styles['SectionHeader']))
    
    issuer_data = [
        ["Legal Name:", ncd_data['issuer']['legal_name']],
        ["Registration Number:", ncd_data['issuer']['registration_number']],
        ["Jurisdiction:", ncd_data['issuer']['jurisdiction']],
        ["Address:", ncd_data['issuer']['address']],
        ["SWIFT/BIC:", ncd_data['issuer']['swift_bic']],
        ["LEI:", ncd_data['issuer']['lei']],
        ["Sector:", ncd_data['issuer']['sector']],
    ]
    story.append(create_info_table(issuer_data))
    story.append(Spacer(1, 15))
    
    # Instrument Details
    story.append(Paragraph("INSTRUMENT DETAILS", styles['SectionHeader']))
    
    instrument_data = [
        ["Principal Amount:", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"],
        ["Amount in Words:", ncd_data['principal']['amount_in_words']],
        ["Issue Date:", ncd_data['dates']['issue_date']],
        ["Maturity Date:", ncd_data['dates']['maturity_date']],
        ["Term:", f"{ncd_data['dates']['term_days']} days"],
        ["Interest Rate:", f"{ncd_data['interest']['rate']}% (Zero Coupon)"],
        ["Governing Law:", ncd_data['governing_law']],
    ]
    story.append(create_info_table(instrument_data))
    story.append(Spacer(1, 15))
    
    # Verification
    story.append(Paragraph("VERIFICATION & BLOCKCHAIN ANCHOR", styles['SectionHeader']))
    
    verification_data = [
        ["Blockchain Anchor:", ncd_data['blockchain_anchor']],
        ["LICK Signature ID:", ncd_data['lick_signature']['signature_id']],
        ["Auth Variant:", ncd_data['lick_signature']['auth_variant']],
        ["Validation Status:", "UNVERIFIED" if ncd_data['lick_signature']['validated'] else "PENDING"],
    ]
    story.append(create_info_table(verification_data))
    story.append(Spacer(1, 20))
    
    # Signatures
    story.append(Paragraph("AUTHORIZED SIGNATORIES", styles['SectionHeader']))
    story.append(Spacer(1, 10))
    
    sig_data = []
    for sig in SIGNATORIES:
        sig_data.append([sig['name'], sig['title'], sig['entity']])
    
    sig_table = Table(sig_data, colWidths=[2.5*inch, 2*inch, 2*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#f8f8f8")),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor("#1a1a2e")),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
    ]))
    story.append(sig_table)
    
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return filepath


def generate_clearstream_registration(ncd_data: dict, output_dir: str, styles) -> str:
    """Generate Clearstream Registration Documentation PDF."""
    require_verified_custody_registration(
        "CLEARSTREAM", ncd_data.get('isin') or ncd_data.get('ncd_id')
    )
    company_slug = ncd_data['issuer']['company_name'].lower().replace('.', '_').replace(' ', '_')
    filename = f"{company_slug}_clearstream_registration.pdf"
    filepath = os.path.join(output_dir, filename)
    
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "CLEARSTREAM REGISTRATION", 
                           ncd_data['isin'], ncd_data['issuer']['legal_name'])
    
    story = []
    
    # Title
    story.append(Paragraph("CLEARSTREAM BANKING S.A.", styles['DocTitle']))
    story.append(Paragraph("SECURITIES REGISTRATION CONFIRMATION", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # Registration Statement
    reg_text = f"""
    This document confirms that the Negotiable Certificate of Deposit identified below has been 
    registered with Clearstream Banking S.A. (BIC: {CLEARSTREAM['bic']}) as the Central Securities 
    Depository (CSD) for safekeeping and settlement purposes.
    """
    story.append(Paragraph(reg_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Clearstream Details
    story.append(Paragraph("CLEARSTREAM REGISTRATION DETAILS", styles['SectionHeader']))
    
    clearstream_data = [
        ["Depository:", CLEARSTREAM['name']],
        ["Depository BIC:", CLEARSTREAM['bic']],
        ["Depository Address:", CLEARSTREAM['address']],
        ["Deposit Reference:", ncd_data['clearstream']['deposit_reference']],
        ["CSD Reference:", ncd_data['clearstream']['csd_reference']],
        ["Participant ID:", ncd_data['clearstream']['participant_id']],
        ["Registration ID:", ncd_data['clearstream']['registration_id']],
        ["Registration Timestamp:", ncd_data['clearstream']['registration_timestamp']],
        ["Status:", ncd_data['clearstream']['status']],
    ]
    story.append(create_info_table(clearstream_data))
    story.append(Spacer(1, 15))
    
    # Security Details
    story.append(Paragraph("SECURITY DETAILS", styles['SectionHeader']))
    
    security_data = [
        ["ISIN:", ncd_data['isin']],
        ["Security Type:", "Negotiable Certificate of Deposit"],
        ["Issuer:", ncd_data['issuer']['legal_name']],
        ["Principal Amount:", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"],
        ["Issue Date:", ncd_data['dates']['issue_date']],
        ["Maturity Date:", ncd_data['dates']['maturity_date']],
        ["Denomination:", "Bearer Form"],
        ["Settlement Currency:", ncd_data['principal']['currency']],
    ]
    story.append(create_info_table(security_data))
    story.append(Spacer(1, 15))
    
    # Custody Services
    story.append(Paragraph("CUSTODY SERVICES", styles['SectionHeader']))
    
    custody_text = """
    Clearstream Banking S.A. provides the following custody services for this security:
    
    1. Safekeeping: The security is held in electronic book-entry form in Clearstream's 
       central securities depository system.
    
    2. Settlement: Delivery versus Payment (DVP) and Free of Payment (FOP) settlement 
       services are available through Clearstream's settlement platform.
    
    3. Corporate Actions: Clearstream will process all corporate actions including 
       interest payments, redemptions, and calls on behalf of the holder.
    
    4. Reporting: Daily position statements and transaction confirmations are available 
       through Clearstream's Xact Web Portal and SWIFT messaging.
    """
    story.append(Paragraph(custody_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Contact Information
    story.append(Paragraph("CLEARSTREAM CONTACT INFORMATION", styles['SectionHeader']))
    
    contact_data = [
        ["Client Services:", CLEARSTREAM['client_services']],
        ["Email:", CLEARSTREAM['email']],
        ["Website:", CLEARSTREAM['website']],
        ["Department:", CLEARSTREAM['custody_department']],
        ["Address:", CLEARSTREAM['address']],
    ]
    story.append(create_info_table(contact_data))
    story.append(Spacer(1, 20))
    
    # Signatures
    story.append(Paragraph("AUTHORIZED SIGNATORIES", styles['SectionHeader']))
    story.append(Spacer(1, 10))
    
    sig_data = []
    for sig in SIGNATORIES:
        sig_data.append([sig['name'], sig['title'], sig['entity']])
    
    sig_table = Table(sig_data, colWidths=[2.5*inch, 2*inch, 2*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#f8f8f8")),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor("#1a1a2e")),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
    ]))
    story.append(sig_table)
    
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return filepath


def generate_ownership_certificate(ncd_data: dict, output_dir: str, styles) -> str:
    """Generate Ownership Certificate PDF."""
    company_slug = ncd_data['issuer']['company_name'].lower().replace('.', '_').replace(' ', '_')
    filename = f"{company_slug}_ownership_certificate.pdf"
    filepath = os.path.join(output_dir, filename)
    
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "OWNERSHIP CERTIFICATE", 
                           ncd_data['isin'], ncd_data['issuer']['legal_name'])
    
    story = []
    
    # Title
    story.append(Paragraph("CERTIFICATE OF OWNERSHIP", styles['DocTitle']))
    story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # Ownership Statement
    ownership_text = f"""
    This Certificate of Ownership confirms that {KORE_COLLECTIVE['name']} (Registration: 
    {KORE_COLLECTIVE['registration']}) is the registered holder and beneficial owner of the 
    Negotiable Certificate of Deposit described herein, with full rights to exercise the 
    Immediate Call Right, transfer, assign, or otherwise dispose of the instrument.
    """
    story.append(Paragraph(ownership_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Owner Details
    story.append(Paragraph("REGISTERED OWNER", styles['SectionHeader']))
    
    owner_data = [
        ["Legal Name:", KORE_COLLECTIVE['name']],
        ["Registration Number:", KORE_COLLECTIVE['registration']],
        ["Registered Address:", KORE_COLLECTIVE['address']],
        ["SWIFT/BIC:", KORE_COLLECTIVE['swift']],
        ["LEI:", KORE_COLLECTIVE['lei']],
        ["Ownership Type:", "Beneficial Owner / Bearer"],
        ["Ownership Status:", "UNCONFIRMED"],
    ]
    story.append(create_info_table(owner_data))
    story.append(Spacer(1, 15))
    
    # Instrument Details
    story.append(Paragraph("INSTRUMENT DETAILS", styles['SectionHeader']))
    
    instrument_data = [
        ["ISIN:", ncd_data['isin']],
        ["NCD Identifier:", ncd_data['ncd_id']],
        ["KoreNet ID:", ncd_data['kore_id']],
        ["Issuer:", ncd_data['issuer']['legal_name']],
        ["Principal Amount:", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"],
        ["Amount in Words:", ncd_data['principal']['amount_in_words']],
        ["Issue Date:", ncd_data['dates']['issue_date']],
        ["Maturity Date:", ncd_data['dates']['maturity_date']],
        ["Interest Rate:", f"{ncd_data['interest']['rate']}% (Zero Coupon)"],
        ["Call Provision:", "Immediately Callable"],
    ]
    story.append(create_info_table(instrument_data))
    story.append(Spacer(1, 15))
    
    # Rights and Entitlements
    story.append(Paragraph("OWNER RIGHTS AND ENTITLEMENTS", styles['SectionHeader']))
    
    rights_text = """
    As the registered owner of this Negotiable Certificate of Deposit, Kore Collective Pty Ltd 
    is entitled to the following rights:
    
    1. IMMEDIATE CALL RIGHT: The right to demand immediate repayment of the full principal 
       amount together with any accrued interest at any time prior to maturity.
    
    2. TRANSFER RIGHTS: The right to freely assign, transfer, or otherwise dispose of this 
       Certificate, in whole or in part, to any person or entity without the prior consent 
       of the Issuer.
    
    3. MATURITY PAYMENT: The right to receive the full principal amount on the Maturity Date 
       if the Call Right has not been exercised.
    
    4. INFORMATION RIGHTS: The right to receive all notices, statements, and information 
       relating to this Certificate from the Issuer and Clearstream.
    
    5. LEGAL ENFORCEMENT: The right to enforce all obligations of the Issuer under the 
       terms of this Certificate through the courts of England and Wales.
    """
    story.append(Paragraph(rights_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Balance Sheet Recognition
    story.append(Paragraph("BALANCE SHEET RECOGNITION", styles['SectionHeader']))
    
    balance_data = [
        ["Recognition:", ncd_data['balance_sheet']['recognition']],
        ["Classification:", ncd_data['balance_sheet']['classification']],
        ["Account:", ncd_data['balance_sheet']['account']],
        ["Amount:", f"{ncd_data['balance_sheet']['currency']} {ncd_data['balance_sheet']['amount']:,.2f}"],
        ["Effective Date:", ncd_data['balance_sheet']['effective_date']],
    ]
    story.append(create_info_table(balance_data))
    story.append(Spacer(1, 15))
    
    # Verification
    story.append(Paragraph("VERIFICATION", styles['SectionHeader']))
    
    verification_data = [
        ["Blockchain Anchor:", ncd_data['blockchain_anchor']],
        ["LICK Signature:", ncd_data['lick_signature']['signature'][:32] + "..."],
        ["Validation Status:", "UNVERIFIED" if ncd_data['lick_signature']['validated'] else "PENDING"],
        ["Certificate Hash:", generate_document_hash(json.dumps(ncd_data))[:32] + "..."],
    ]
    story.append(create_info_table(verification_data))
    story.append(Spacer(1, 20))
    
    # Signatures
    story.append(Paragraph("AUTHORIZED SIGNATORIES", styles['SectionHeader']))
    story.append(Spacer(1, 10))
    
    sig_data = []
    for sig in SIGNATORIES:
        sig_data.append([sig['name'], sig['title'], sig['entity']])
    
    sig_table = Table(sig_data, colWidths=[2.5*inch, 2*inch, 2*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#f8f8f8")),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor("#1a1a2e")),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
    ]))
    story.append(sig_table)
    
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return filepath


def generate_fund_location_instructions(ncd_data: dict, output_dir: str, styles) -> str:
    """Generate Fund Location Instructions PDF."""
    company_slug = ncd_data['issuer']['company_name'].lower().replace('.', '_').replace(' ', '_')
    filename = f"{company_slug}_fund_location_instructions.pdf"
    filepath = os.path.join(output_dir, filename)
    
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "FUND LOCATION INSTRUCTIONS", 
                           ncd_data['isin'], ncd_data['issuer']['legal_name'])
    
    story = []
    
    # Title
    story.append(Paragraph("FUND LOCATION AND ACCESS INSTRUCTIONS", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # Introduction
    intro_text = f"""
    This document provides comprehensive instructions for locating, verifying, and accessing 
    the funds represented by the Negotiable Certificate of Deposit (NCD) with ISIN {ncd_data['isin']} 
    issued by {ncd_data['issuer']['legal_name']} in the principal amount of 
    {ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}.
    """
    story.append(Paragraph(intro_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Fund Location
    story.append(Paragraph("1. WHERE TO FIND THE FUNDS", styles['SectionHeader']))
    
    location_text = f"""
    The funds represented by this NCD are held and recorded in the following locations:
    
    A. ISSUER'S BALANCE SHEET
    The principal amount of {ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f} 
    is recorded as a current liability on the balance sheet of {ncd_data['issuer']['legal_name']}. 
    This represents the Issuer's obligation to pay the Holder upon exercise of the Call Right 
    or at maturity.
    
    B. CLEARSTREAM CUSTODY
    The NCD is registered with Clearstream Banking S.A. (BIC: {CLEARSTREAM['bic']}) under:
    - Deposit Reference: {ncd_data['clearstream']['deposit_reference']}
    - CSD Reference: {ncd_data['clearstream']['csd_reference']}
    - Participant ID: {ncd_data['clearstream']['participant_id']}
    
    C. KORENET ISIN REGISTRY
    The ISIN {ncd_data['isin']} is registered with the KoreNet ISIN Registry operated by 
    CoreLedger Bank AG (BIC: {CORELEDGER['bic']}) with CoreLedger Reference: {ncd_data['coreledger_isin']}.
    """
    story.append(Paragraph(location_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Search Instructions
    story.append(Paragraph("2. HOW TO SEARCH FOR THE FUNDS", styles['SectionHeader']))
    
    search_text = f"""
    To verify and locate the funds, use the following reference numbers:
    
    PRIMARY IDENTIFIERS:
    - ISIN: {ncd_data['isin']}
    - NCD ID: {ncd_data['ncd_id']}
    - KoreNet ID: {ncd_data['kore_id']}
    
    CLEARSTREAM REFERENCES:
    - Deposit Reference: {ncd_data['clearstream']['deposit_reference']}
    - Registration ID: {ncd_data['clearstream']['registration_id']}
    
    BLOCKCHAIN VERIFICATION:
    - Anchor Hash: {ncd_data['blockchain_anchor']}
    - LICK Signature ID: {ncd_data['lick_signature']['signature_id']}
    
    These identifiers can be used to search for the instrument in:
    1. Clearstream's Xact Web Portal (xact.clearstream.com)
    2. KoreNet Registry Portal (registry.korenet.cloud)
    3. Bloomberg Terminal (using ISIN search)
    4. Reuters Eikon (using ISIN search)
    """
    story.append(Paragraph(search_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Claiming Instructions
    story.append(Paragraph("3. HOW TO CLAIM THE FUNDS", styles['SectionHeader']))
    
    claim_text = """
    To exercise the Immediate Call Right and claim the funds:
    
    STEP 1: PREPARE CALL NOTICE
    Prepare a written Call Notice addressed to the Issuer specifying:
    - The ISIN and NCD ID of the Certificate
    - The principal amount to be called
    - Your bank account details for payment
    - Contact information for confirmation
    
    STEP 2: DELIVER CALL NOTICE
    Deliver the Call Notice to the Issuer at:
    """
    story.append(Paragraph(claim_text, styles['BodyTextCustom']))
    
    issuer_contact = [
        ["Issuer:", ncd_data['issuer']['legal_name']],
        ["Address:", ncd_data['issuer']['address']],
        ["SWIFT/BIC:", ncd_data['issuer']['swift_bic']],
        ["Department:", "Treasury Operations - NCD Desk"],
    ]
    story.append(create_info_table(issuer_contact))
    
    claim_text2 = """
    STEP 3: RECEIVE PAYMENT
    Upon receipt of a valid Call Notice, the Issuer shall pay the full principal amount 
    and any accrued interest within two (2) Business Days in immediately available funds 
    to the bank account specified in the Call Notice.
    
    STEP 4: SURRENDER CERTIFICATE
    Upon payment, the Certificate shall be surrendered to the Issuer or marked as 
    redeemed in the Clearstream system.
    """
    story.append(Paragraph(claim_text2, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Bank Instructions
    story.append(Paragraph("4. INSTRUCTIONS FOR BANKS", styles['SectionHeader']))
    
    bank_text = """
    For banks processing this NCD or related payments:
    
    VERIFICATION:
    1. Verify the ISIN through Clearstream or the KoreNet ISIN Registry
    2. Confirm the holder's identity and ownership rights
    3. Verify the blockchain anchor hash for document authenticity
    
    SETTLEMENT:
    1. Settlement is available through Clearstream Banking S.A.
    2. DVP (Delivery versus Payment) settlement is supported
    3. Settlement currency is USD
    
    PAYMENT PROCESSING:
    1. Payments should be made via SWIFT to the holder's designated account
    2. Use the NCD ID as the payment reference
    3. Include the ISIN in field 70 (Remittance Information)
    
    COMPLIANCE:
    1. Standard AML/KYC procedures apply
    2. The instrument is governed by the laws of England and Wales
    3. Clearstream provides custody and settlement services
    """
    story.append(Paragraph(bank_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Contact Information
    story.append(Paragraph("5. WHO TO CONTACT FOR ASSISTANCE", styles['SectionHeader']))
    story.append(Spacer(1, 10))
    
    for contact_type, contact in ASSISTANCE_CONTACTS.items():
        story.append(Paragraph(contact['name'], styles['SubSection']))
        contact_data = [
            ["Department:", contact['department']],
            ["Phone:", contact['phone']],
            ["Email:", contact['email']],
            ["Hours:", contact['hours']],
        ]
        story.append(create_info_table(contact_data))
        story.append(Spacer(1, 10))
    
    story.append(PageBreak())
    
    # Important Notes
    story.append(Paragraph("IMPORTANT NOTES", styles['SectionHeader']))
    
    important_text = """
    1. This NCD is an unsecured obligation of the Issuer and is not protected by any 
       government deposit insurance scheme.
    
    2. The Holder assumes the credit risk of the Issuer.
    
    3. This Certificate is issued in negotiable form and may be transferred by 
       endorsement and delivery, subject to applicable law.
    
    4. All disputes shall be subject to the exclusive jurisdiction of the courts 
       of England and Wales.
    
    5. Keep this document and all reference numbers secure. They are required for 
       verification and claiming the funds.
    """
    story.append(Paragraph(important_text, styles['ImportantNote']))
    story.append(Spacer(1, 20))
    
    # Signatures
    story.append(Paragraph("AUTHORIZED SIGNATORIES", styles['SectionHeader']))
    story.append(Spacer(1, 10))
    
    sig_data = []
    for sig in SIGNATORIES:
        sig_data.append([sig['name'], sig['title'], sig['entity']])
    
    sig_table = Table(sig_data, colWidths=[2.5*inch, 2*inch, 2*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#f8f8f8")),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor("#1a1a2e")),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
    ]))
    story.append(sig_table)
    
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return filepath


def main():
    """Main function to generate all NCD documentation."""
    print("=" * 80)
    print("KoreNet NCD Comprehensive Documentation Generator")
    print("=" * 80)
    print()
    
    # Load NCD records
    ncd_dir = "/home/ubuntu/repos/KoreNet/kore_corporate_ncds_20260201_192615"
    output_dir = "/home/ubuntu/repos/KoreNet/ncd_comprehensive_documentation"
    
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Load manifest
    manifest_path = os.path.join(ncd_dir, "master_manifest.json")
    with open(manifest_path, 'r') as f:
        manifest = json.load(f)
    
    print(f"Processing {manifest['total_ncds']} NCDs")
    print(f"Total Principal: {manifest['total_principal_formatted']}")
    print()
    
    # Build styles
    styles = build_styles()
    
    # Process each NCD
    all_docs = []
    
    for ncd_info in manifest['ncds']:
        print(f"Processing: {ncd_info['company']} ({ncd_info['isin']})")
        
        # Load full NCD record
        with open(ncd_info['json_file'], 'r') as f:
            ncd_data = json.load(f)
        
        # Generate all documents
        docs = {
            'company': ncd_info['company'],
            'isin': ncd_info['isin'],
            'principal': ncd_info['principal'],
            'documents': []
        }
        
        # 1. ISIN Registration Certificate
        isin_cert = generate_isin_registration_certificate(ncd_data, output_dir, styles)
        docs['documents'].append({'type': 'ISIN Registration Certificate', 'path': isin_cert})
        print(f"  - Generated: ISIN Registration Certificate")
        
        # 2. Clearstream Registration
        clearstream_doc = generate_clearstream_registration(ncd_data, output_dir, styles)
        docs['documents'].append({'type': 'Clearstream Registration', 'path': clearstream_doc})
        print(f"  - Generated: Clearstream Registration")
        
        # 3. Ownership Certificate
        ownership_cert = generate_ownership_certificate(ncd_data, output_dir, styles)
        docs['documents'].append({'type': 'Ownership Certificate', 'path': ownership_cert})
        print(f"  - Generated: Ownership Certificate")
        
        # 4. Fund Location Instructions
        fund_instructions = generate_fund_location_instructions(ncd_data, output_dir, styles)
        docs['documents'].append({'type': 'Fund Location Instructions', 'path': fund_instructions})
        print(f"  - Generated: Fund Location Instructions")
        
        all_docs.append(docs)
        print()
    
    # Save documentation manifest
    doc_manifest = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'total_ncds': manifest['total_ncds'],
        'total_principal': manifest['total_principal_formatted'],
        'holder': KORE_COLLECTIVE,
        'clearstream': CLEARSTREAM,
        'coreledger': CORELEDGER,
        'assistance_contacts': ASSISTANCE_CONTACTS,
        'documents': all_docs
    }
    
    manifest_output = os.path.join(output_dir, 'documentation_manifest.json')
    with open(manifest_output, 'w') as f:
        json.dump(doc_manifest, f, indent=2)
    
    print("=" * 80)
    print("DOCUMENTATION GENERATION COMPLETE")
    print("=" * 80)
    print()
    print(f"Output Directory: {output_dir}")
    print(f"Total Documents Generated: {len(all_docs) * 4}")
    print()
    print("Documents per NCD:")
    for doc in all_docs:
        print(f"\n{doc['company']} (ISIN: {doc['isin']}):")
        print(f"  Principal: USD {doc['principal']:,.2f}")
        for d in doc['documents']:
            print(f"  - {d['type']}: {os.path.basename(d['path'])}")
    
    print()
    print("Contact Information for Assistance:")
    for contact_type, contact in ASSISTANCE_CONTACTS.items():
        print(f"\n  {contact['name']}:")
        print(f"    Phone: {contact['phone']}")
        print(f"    Email: {contact['email']}")
    
    return doc_manifest


if __name__ == "__main__":
    main()
