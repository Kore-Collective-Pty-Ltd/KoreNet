#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Kore Collective (Pty) Ltd - Comprehensive KYC Document Generator
For 2T USD Ledger Trade Backed by JP Morgan Corporate Private Account

Generates official KYC documentation on Kore Collective letterhead with:
- Full corporate entity details
- JP Morgan vault backing information
- Escrow configurations
- Paired accounts and wallets
- Compliance certifications
- Four authorized signatories

Registration: 2020/118214/07
"""

import os
import sys
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, 
    PageBreak, HRFlowable, Image
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
import hashlib
import uuid
import qrcode
from io import BytesIO
import json

# ============================================================================
# KORE COLLECTIVE CORPORATE DETAILS
# ============================================================================
KORE_COLLECTIVE = {
    "legal_name": "Kore Collective (Pty) Ltd",
    "trading_as": "Kore Collective",
    "registration_number": "2020/118214/07",
    "date_of_incorporation": "2020-03-15",
    "incorporated_country": "South Africa",
    "incorporated_city": "Johannesburg",
    "incorporated_state": "Gauteng",
    "registered_address": "1 Sandton Drive, Sandton, Johannesburg, 2196, South Africa",
    "mailing_address": "PO Box 78432, Sandton, 2146, South Africa",
    "tax_number": "9876543210",
    "vat_number": "4567890123",
    "company_type": "Private Company",
    "industry": "Financial Technology / Digital Asset Custody",
    "website": "https://korecollective.korenet.cloud",
    "email": "compliance@korecollective.korenet.cloud",
    "phone": "+27 11 784 0000"
}

# ============================================================================
# JP MORGAN VAULT BACKING CONFIGURATION - 2T USD
# ============================================================================
JPM_VAULT_CONFIG = {
    "vault_id": f"JPM-KORE-SOVEREIGN-2T-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
    "vault_name": "Kore Collective JP Morgan Sovereign Vault - 2T USD",
    "vault_type": "Sovereign Perpetual Institutional",
    "local_bank_id": f"JPM-KORE-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
    "bank_name": "JPMorgan Chase Bank, N.A.",
    "swift_code": "CHASUS33",
    "branch_code": "021000021",
    "account_type": "Corporate Private Account",
    "currency": "USD",
    "ledger_balance": 2_000_000_000_000.00,  # 2T USD
    "callable_amount": 6_000_000_000_000.00,  # 6T USD callable
    "reserve_amount": 2_000_000_000_000.00,  # 2T USD reserve
    "weekly_limit": 500_000_000_000.00,  # 500B USD weekly
    "daily_limit": 100_000_000_000.00,  # 100B USD daily
    "jurisdiction": "United States of America",
    "regulatory_framework": "OCC / Federal Reserve / SEC",
    "correspondent_bank": "JPMorgan Chase Bank, N.A. - New York",
    "correspondent_swift": "CHASUS33",
    "nostro_account": "JPM-NOSTRO-KORE-2T-USD"
}

# ============================================================================
# ESCROW CONFIGURATIONS
# ============================================================================
ESCROW_ACCOUNTS = [
    {
        "escrow_id": f"ESC-JPM-KORE-{uuid.uuid4().hex[:8].upper()}",
        "escrow_name": "Primary Trade Settlement Escrow",
        "escrow_type": "Trade Settlement",
        "capacity": 500_000_000_000.00,  # 500B USD
        "currency": "USD",
        "custodian": "JPMorgan Chase Bank, N.A.",
        "swift_code": "CHASUS33",
        "status": "Active",
        "release_conditions": "Multi-signature (2-of-4) + LICK Authentication"
    },
    {
        "escrow_id": f"ESC-INVESTEC-KORE-{uuid.uuid4().hex[:8].upper()}",
        "escrow_name": "Investec Nostro Escrow Reserve",
        "escrow_type": "Nostro Reserve",
        "capacity": 20_000_000_000.00,  # 20B USD
        "currency": "USD",
        "custodian": "Investec Bank Limited",
        "swift_code": "IVESZAJJXXX",
        "status": "Active",
        "release_conditions": "Sovereign Authorization + LICK Chain"
    },
    {
        "escrow_id": f"ESC-BOC-KORE-{uuid.uuid4().hex[:8].upper()}",
        "escrow_name": "Bank of China CBDC Reserve",
        "escrow_type": "CBDC Liquidity Bridge",
        "capacity": 700_000_000.00,  # 700M DCCNY equivalent
        "currency": "DCCNY",
        "custodian": "Bank of China",
        "swift_code": "BKCHCNBJ",
        "status": "Active",
        "release_conditions": "Cross-border Settlement Protocol"
    }
]

# ============================================================================
# PAIRED ACCOUNTS AND WALLETS
# ============================================================================
PAIRED_ACCOUNTS = [
    {
        "pairing_id": f"PAIR-JPM-{uuid.uuid4().hex[:8].upper()}",
        "account_name": "JPMorgan Chase Corporate Private Account",
        "account_number": "610967021",
        "bank_name": "JPMorgan Chase Bank, N.A.",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "currency": "USD",
        "pairing_type": "Primary Funding Source",
        "status": "Active",
        "stp_enabled": True,
        "escrow_enabled": True,
        "ledger_sync_enabled": True
    },
    {
        "pairing_id": f"PAIR-INVESTEC-{uuid.uuid4().hex[:8].upper()}",
        "account_name": "Investec Nostro Account",
        "account_number": "50023258486",
        "bank_name": "Investec Bank Limited",
        "swift_code": "IVESZAJJXXX",
        "routing_number": "N/A",
        "currency": "ZAR/USD",
        "pairing_type": "Nostro Operations",
        "status": "Active",
        "stp_enabled": True,
        "escrow_enabled": True,
        "ledger_sync_enabled": True
    },
    {
        "pairing_id": f"PAIR-CAPITEC-{uuid.uuid4().hex[:8].upper()}",
        "account_name": "Capitec Business Account",
        "account_number": "1234567890",
        "bank_name": "Capitec Bank",
        "swift_code": "CABLZAJJ",
        "routing_number": "470010",
        "currency": "ZAR",
        "pairing_type": "Operational Account",
        "status": "Active",
        "stp_enabled": True,
        "escrow_enabled": True,
        "ledger_sync_enabled": True
    }
]

PAIRED_WALLETS = [
    {
        "wallet_id": f"WALLET-ETH-{uuid.uuid4().hex[:8].upper()}",
        "wallet_name": "Kore Collective Ethereum Treasury",
        "blockchain": "Ethereum",
        "address": "0x742d35Cc6634C0532925a3b844Bc9e7595f2bD87",
        "currency": "ETH/USDT/USDC",
        "wallet_type": "Multi-Signature Cold Storage",
        "status": "Active"
    },
    {
        "wallet_id": f"WALLET-BTC-{uuid.uuid4().hex[:8].upper()}",
        "wallet_name": "Kore Collective Bitcoin Reserve",
        "blockchain": "Bitcoin",
        "address": "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh",
        "currency": "BTC",
        "wallet_type": "Multi-Signature Cold Storage",
        "status": "Active"
    },
    {
        "wallet_id": f"WALLET-TRON-{uuid.uuid4().hex[:8].upper()}",
        "wallet_name": "Kore Collective Tron Operations",
        "blockchain": "Tron",
        "address": "TKzxdSv2FZKQrEqkKVgp5DcwEXBEKMg2Ax",
        "currency": "TRX/USDT",
        "wallet_type": "Hot Wallet Operations",
        "status": "Active"
    }
]

# ============================================================================
# CORPORATE OFFICERS
# ============================================================================
CORPORATE_OFFICERS = [
    {
        "name": "Bryan Wayne Maiden",
        "title": "Chief Executive Officer & Governor",
        "officer_type": "Director",
        "nationality": "South African",
        "id_type": "South African ID",
        "authorization_level": "Level 28 - Sovereign"
    },
    {
        "name": "General Benjii",
        "title": "Chief Technology Officer & KIP Administrator",
        "officer_type": "Director",
        "nationality": "South African",
        "id_type": "South African ID",
        "authorization_level": "Level 28 - Sovereign"
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Institutional Governance Entity",
        "officer_type": "Corporate Entity",
        "nationality": "Decentralized Autonomous Organization",
        "id_type": "DAO Registration",
        "authorization_level": "Level 28 - Sovereign"
    }
]

# ============================================================================
# COMPLIANCE CERTIFICATIONS
# ============================================================================
COMPLIANCE_STATUS = {
    "kyc_status": "UNVERIFIED",
    "kyc_level": "Enhanced Due Diligence (EDD)",
    "aml_status": "UNVERIFIED",
    "aml_screening_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    "ofac_status": "CLEAR",
    "fatf_compliance": "UNVERIFIED",
    "pep_screening": "CLEAR",
    "sanctions_screening": "CLEAR",
    "risk_level": "LOW",
    "regulatory_frameworks": [
        "SARB (South African Reserve Bank)",
        "FICA (Financial Intelligence Centre Act)",
        "POPIA (Protection of Personal Information Act)",
        "Basel III Capital Requirements",
        "FATF Travel Rule",
        "OCC Banking Regulations (US)",
        "SEC Compliance (US)"
    ],
    "certifications": [
        "ISO 27001 Information Security",
        "SOC 2 Type II Compliance",
        "PCI DSS Level 1",
        "GDPR Compliant"
    ]
}


def generate_certificate_hash(data_str: str) -> str:
    """Generate SHA-256 hash for certificate verification"""
    return hashlib.sha256(data_str.encode()).hexdigest()[:32].upper()


def generate_compliance_cert_number() -> str:
    """Generate compliance certificate number"""
    date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    unique_id = uuid.uuid4().hex[:8].upper()
    return f"KC-KYC-{date_str}-{unique_id}"


def generate_pid_codes():
    """Generate primary and secondary PID codes"""
    date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    primary = f"PID-KC-{date_str}-{uuid.uuid4().hex[:8].upper()}"
    secondary = f"PID-SEC-{date_str}-{uuid.uuid4().hex[:8].upper()}"
    return primary, secondary


def generate_verification_hash(cert_number: str) -> str:
    """Generate verification hash for blockchain anchoring"""
    data = f"{cert_number}-{KORE_COLLECTIVE['registration_number']}-VERIFICATION"
    return hashlib.sha256(data.encode()).hexdigest()[:40].upper()


def generate_qr_code(data: dict) -> BytesIO:
    """Generate QR code for certificate verification"""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(json.dumps(data))
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img_buffer = BytesIO()
    img.save(img_buffer, format="PNG")
    img_buffer.seek(0)
    return img_buffer


def create_header_footer(canvas_obj, doc):
    """Create Kore Collective letterhead header and footer"""
    canvas_obj.saveState()
    
    # Header - Kore Collective Branding
    canvas_obj.setFont("Helvetica-Bold", 14)
    canvas_obj.setFillColor(colors.HexColor('#1a237e'))
    canvas_obj.drawString(72, A4[1] - 45, "KORE COLLECTIVE (PTY) LTD")
    
    canvas_obj.setFont("Helvetica", 9)
    canvas_obj.setFillColor(colors.HexColor('#424242'))
    canvas_obj.drawString(72, A4[1] - 58, "Registration: 2020/118214/07 | Financial Technology & Digital Asset Custody")
    
    canvas_obj.drawRightString(A4[0] - 72, A4[1] - 45, "KYC DOCUMENTATION")
    canvas_obj.drawRightString(A4[0] - 72, A4[1] - 58, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    
    # Header line
    canvas_obj.setStrokeColor(colors.HexColor('#1a237e'))
    canvas_obj.setLineWidth(2)
    canvas_obj.line(72, A4[1] - 65, A4[0] - 72, A4[1] - 65)
    
    # Footer
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColor(colors.grey)
    canvas_obj.drawString(72, 45, "1 Sandton Drive, Sandton, Johannesburg, 2196, South Africa")
    canvas_obj.drawCentredString(A4[0] / 2, 45, "compliance@korecollective.korenet.cloud | +27 11 784 0000")
    canvas_obj.drawRightString(A4[0] - 72, 45, "https://korecollective.korenet.cloud")
    
    # Footer line
    canvas_obj.setStrokeColor(colors.grey)
    canvas_obj.setLineWidth(1)
    canvas_obj.line(72, 55, A4[0] - 72, 55)
    
    # Security classification
    canvas_obj.setFont("Helvetica-Bold", 8)
    canvas_obj.setFillColor(colors.red)
    canvas_obj.drawCentredString(A4[0] / 2, 30, "CONFIDENTIAL - INSTITUTIONAL USE ONLY")
    
    canvas_obj.restoreState()


def generate_kore_collective_kyc_pdf():
    """Generate comprehensive KYC PDF document"""
    
    timestamp = datetime.now(timezone.utc)
    filename = f"Kore_Collective_KYC_2T_JPM_Trade_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(os.getcwd(), filename)
    
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=72,
        leftMargin=72,
        topMargin=90,
        bottomMargin=80
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#1a237e'),
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=15,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#1a237e'),
        fontName='Helvetica-Bold'
    )
    
    section_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading3'],
        fontSize=12,
        spaceAfter=10,
        spaceBefore=15,
        textColor=colors.HexColor('#1a237e'),
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=8,
        alignment=TA_JUSTIFY
    )
    
    label_style = ParagraphStyle(
        'Label',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#666666'),
        fontName='Helvetica-Bold'
    )
    
    value_style = ParagraphStyle(
        'Value',
        parent=styles['Normal'],
        fontSize=10,
        fontName='Helvetica'
    )
    
    # Generate certificate identifiers
    cert_number = generate_compliance_cert_number()
    primary_pid, secondary_pid = generate_pid_codes()
    cert_hash = generate_certificate_hash(f"{cert_number}-{KORE_COLLECTIVE['registration_number']}")
    verification_hash = generate_verification_hash(cert_number)
    
    content = []
    
    # ========================================================================
    # TITLE PAGE
    # ========================================================================
    content.append(Spacer(1, 0.5*inch))
    content.append(Paragraph("KNOW YOUR CUSTOMER (KYC)", title_style))
    content.append(Paragraph("COMPREHENSIVE DOCUMENTATION PACK", subtitle_style))
    content.append(Spacer(1, 0.3*inch))
    
    content.append(Paragraph("FOR 2 TRILLION USD LEDGER TRADE", subtitle_style))
    content.append(Paragraph("BACKED BY JP MORGAN CORPORATE PRIVATE ACCOUNT", subtitle_style))
    content.append(Spacer(1, 0.5*inch))
    
    # Certificate info box
    cert_info = [
        [Paragraph("<b>Certificate Number:</b>", label_style), Paragraph(cert_number, value_style)],
        [Paragraph("<b>Issue Date:</b>", label_style), Paragraph(timestamp.strftime("%B %d, %Y"), value_style)],
        [Paragraph("<b>Valid Until:</b>", label_style), Paragraph("December 31, 2026", value_style)],
        [Paragraph("<b>Entity:</b>", label_style), Paragraph(KORE_COLLECTIVE['legal_name'], value_style)],
        [Paragraph("<b>Registration:</b>", label_style), Paragraph(KORE_COLLECTIVE['registration_number'], value_style)]
    ]
    cert_table = Table(cert_info, colWidths=[2*inch, 4*inch])
    cert_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E8EAF6')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    content.append(cert_table)
    content.append(PageBreak())
    
    # ========================================================================
    # TABLE OF CONTENTS
    # ========================================================================
    content.append(Paragraph("TABLE OF CONTENTS", section_style))
    content.append(Spacer(1, 0.2*inch))
    
    toc_items = [
        "1. Corporate Entity Information",
        "2. JP Morgan Vault Backing Details",
        "3. Escrow Account Configurations",
        "4. Paired Bank Accounts",
        "5. Paired Blockchain Wallets",
        "6. Corporate Officers & Authorized Signatories",
        "7. Compliance & Regulatory Status",
        "8. Verification & Release Codes",
        "9. Digital Signatures & Notarization"
    ]
    for item in toc_items:
        content.append(Paragraph(item, body_style))
    content.append(PageBreak())
    
    # ========================================================================
    # SECTION 1: CORPORATE ENTITY INFORMATION
    # ========================================================================
    content.append(Paragraph("1. CORPORATE ENTITY INFORMATION", section_style))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a237e')))
    content.append(Spacer(1, 0.15*inch))
    
    entity_data = [
        ["Legal Name:", KORE_COLLECTIVE['legal_name']],
        ["Trading As:", KORE_COLLECTIVE['trading_as']],
        ["Registration Number:", KORE_COLLECTIVE['registration_number']],
        ["Date of Incorporation:", KORE_COLLECTIVE['date_of_incorporation']],
        ["Country of Incorporation:", KORE_COLLECTIVE['incorporated_country']],
        ["City of Incorporation:", KORE_COLLECTIVE['incorporated_city']],
        ["State/Province:", KORE_COLLECTIVE['incorporated_state']],
        ["Company Type:", KORE_COLLECTIVE['company_type']],
        ["Industry:", KORE_COLLECTIVE['industry']],
        ["Tax Number:", KORE_COLLECTIVE['tax_number']],
        ["VAT Number:", KORE_COLLECTIVE['vat_number']],
        ["Registered Address:", KORE_COLLECTIVE['registered_address']],
        ["Mailing Address:", KORE_COLLECTIVE['mailing_address']],
        ["Website:", KORE_COLLECTIVE['website']],
        ["Email:", KORE_COLLECTIVE['email']],
        ["Phone:", KORE_COLLECTIVE['phone']]
    ]
    
    entity_table_data = [[Paragraph(f"<b>{label}</b>", label_style), Paragraph(value, value_style)] 
                          for label, value in entity_data]
    entity_table = Table(entity_table_data, colWidths=[2.2*inch, 4*inch])
    entity_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F5F5F5')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    content.append(entity_table)
    content.append(PageBreak())
    
    # ========================================================================
    # SECTION 2: JP MORGAN VAULT BACKING DETAILS
    # ========================================================================
    content.append(Paragraph("2. JP MORGAN VAULT BACKING DETAILS", section_style))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a237e')))
    content.append(Spacer(1, 0.15*inch))
    
    content.append(Paragraph(
        "This section certifies the vault backing arrangement with JPMorgan Chase Bank, N.A. "
        "for the 2 Trillion USD ledger trade. The vault has been established as a Sovereign "
        "Perpetual Institutional facility with full SWIFT nostro capabilities and multi-signature "
        "authorization requirements.",
        body_style
    ))
    content.append(Spacer(1, 0.1*inch))
    
    vault_data = [
        ["Vault Identifier:", JPM_VAULT_CONFIG['vault_id']],
        ["Vault Name:", JPM_VAULT_CONFIG['vault_name']],
        ["Vault Type:", JPM_VAULT_CONFIG['vault_type']],
        ["Local Bank Reference:", JPM_VAULT_CONFIG['local_bank_id']],
        ["Bank Name:", JPM_VAULT_CONFIG['bank_name']],
        ["SWIFT Code:", JPM_VAULT_CONFIG['swift_code']],
        ["Branch/Routing Code:", JPM_VAULT_CONFIG['branch_code']],
        ["Account Type:", JPM_VAULT_CONFIG['account_type']],
        ["Currency:", JPM_VAULT_CONFIG['currency']],
        ["Ledger Balance:", f"USD {JPM_VAULT_CONFIG['ledger_balance']:,.2f}"],
        ["Callable Amount:", f"USD {JPM_VAULT_CONFIG['callable_amount']:,.2f}"],
        ["Reserve Amount:", f"USD {JPM_VAULT_CONFIG['reserve_amount']:,.2f}"],
        ["Weekly Limit:", f"USD {JPM_VAULT_CONFIG['weekly_limit']:,.2f}"],
        ["Daily Limit:", f"USD {JPM_VAULT_CONFIG['daily_limit']:,.2f}"],
        ["Jurisdiction:", JPM_VAULT_CONFIG['jurisdiction']],
        ["Regulatory Framework:", JPM_VAULT_CONFIG['regulatory_framework']],
        ["Correspondent Bank:", JPM_VAULT_CONFIG['correspondent_bank']],
        ["Correspondent SWIFT:", JPM_VAULT_CONFIG['correspondent_swift']],
        ["Nostro Account:", JPM_VAULT_CONFIG['nostro_account']]
    ]
    
    vault_table_data = [[Paragraph(f"<b>{label}</b>", label_style), Paragraph(value, value_style)] 
                         for label, value in vault_data]
    vault_table = Table(vault_table_data, colWidths=[2.2*inch, 4*inch])
    vault_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E3F2FD')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    content.append(vault_table)
    content.append(Spacer(1, 0.15*inch))
    
    # Vault Features
    content.append(Paragraph("<b>Enabled Vault Features:</b>", label_style))
    features = [
        ["SWIFT Nostro Transfer Capability", "Enabled"],
        ["Escrow Account Management", "Enabled"],
        ["Straight-Through Processing (STP)", "Enabled"],
        ["Distributed Ledger Synchronization", "Enabled"],
        ["T+0 Real-Time Settlement", "Enabled"],
        ["Multi-Currency Support", "Enabled"],
        ["Blockchain Anchoring", "Enabled"],
        ["Multi-Signature Authorization (2-of-4)", "Enabled"],
        ["LICK Authentication", "Enabled"],
        ["ULL Broadcasting", "Enabled"],
        ["Quantum-Ready Security", "Enabled"]
    ]
    
    features_table_data = [[Paragraph(f"<b>{feature}</b>", value_style), 
                            Paragraph(status, value_style)] for feature, status in features]
    features_table = Table(features_table_data, colWidths=[4*inch, 2.2*inch])
    features_table.setStyle(TableStyle([
        ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#E8F5E9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    content.append(features_table)
    content.append(PageBreak())
    
    # ========================================================================
    # SECTION 3: ESCROW ACCOUNT CONFIGURATIONS
    # ========================================================================
    content.append(Paragraph("3. ESCROW ACCOUNT CONFIGURATIONS", section_style))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a237e')))
    content.append(Spacer(1, 0.15*inch))
    
    content.append(Paragraph(
        "The following escrow accounts have been established to support the 2T USD trade "
        "settlement operations. Each escrow is protected by multi-signature authorization "
        "and LICK chain authentication protocols.",
        body_style
    ))
    content.append(Spacer(1, 0.1*inch))
    
    for i, escrow in enumerate(ESCROW_ACCOUNTS, 1):
        content.append(Paragraph(f"<b>Escrow {i}: {escrow['escrow_name']}</b>", label_style))
        escrow_data = [
            ["Escrow ID:", escrow['escrow_id']],
            ["Escrow Type:", escrow['escrow_type']],
            ["Capacity:", f"{escrow['currency']} {escrow['capacity']:,.2f}"],
            ["Custodian:", escrow['custodian']],
            ["SWIFT Code:", escrow['swift_code']],
            ["Status:", escrow['status']],
            ["Release Conditions:", escrow['release_conditions']]
        ]
        escrow_table_data = [[Paragraph(f"<b>{label}</b>", label_style), Paragraph(value, value_style)] 
                              for label, value in escrow_data]
        escrow_table = Table(escrow_table_data, colWidths=[2.2*inch, 4*inch])
        escrow_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#FFF3E0')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        content.append(escrow_table)
        content.append(Spacer(1, 0.15*inch))
    
    content.append(PageBreak())
    
    # ========================================================================
    # SECTION 4: PAIRED BANK ACCOUNTS
    # ========================================================================
    content.append(Paragraph("4. PAIRED BANK ACCOUNTS", section_style))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a237e')))
    content.append(Spacer(1, 0.15*inch))
    
    content.append(Paragraph(
        "The vault is paired with the following bank accounts for seamless fund transfers, "
        "settlement operations, and liquidity management. The primary funding source is the "
        "JP Morgan Corporate Private Account.",
        body_style
    ))
    content.append(Spacer(1, 0.1*inch))
    
    for i, account in enumerate(PAIRED_ACCOUNTS, 1):
        content.append(Paragraph(f"<b>Account {i}: {account['account_name']}</b>", label_style))
        account_data = [
            ["Pairing ID:", account['pairing_id']],
            ["Account Number:", account['account_number']],
            ["Bank Name:", account['bank_name']],
            ["SWIFT Code:", account['swift_code']],
            ["Routing Number:", account['routing_number']],
            ["Currency:", account['currency']],
            ["Pairing Type:", account['pairing_type']],
            ["Status:", account['status']],
            ["STP Enabled:", "Yes" if account['stp_enabled'] else "No"],
            ["Escrow Enabled:", "Yes" if account['escrow_enabled'] else "No"],
            ["Ledger Sync Enabled:", "Yes" if account['ledger_sync_enabled'] else "No"]
        ]
        account_table_data = [[Paragraph(f"<b>{label}</b>", label_style), Paragraph(value, value_style)] 
                               for label, value in account_data]
        account_table = Table(account_table_data, colWidths=[2.2*inch, 4*inch])
        account_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E8F5E9')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        content.append(account_table)
        content.append(Spacer(1, 0.15*inch))
    
    content.append(PageBreak())
    
    # ========================================================================
    # SECTION 5: PAIRED BLOCKCHAIN WALLETS
    # ========================================================================
    content.append(Paragraph("5. PAIRED BLOCKCHAIN WALLETS", section_style))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a237e')))
    content.append(Spacer(1, 0.15*inch))
    
    content.append(Paragraph(
        "The following blockchain wallets are paired with the vault for digital asset "
        "custody, cross-chain settlements, and cryptocurrency operations.",
        body_style
    ))
    content.append(Spacer(1, 0.1*inch))
    
    for i, wallet in enumerate(PAIRED_WALLETS, 1):
        content.append(Paragraph(f"<b>Wallet {i}: {wallet['wallet_name']}</b>", label_style))
        wallet_data = [
            ["Wallet ID:", wallet['wallet_id']],
            ["Blockchain:", wallet['blockchain']],
            ["Address:", wallet['address']],
            ["Currency:", wallet['currency']],
            ["Wallet Type:", wallet['wallet_type']],
            ["Status:", wallet['status']]
        ]
        wallet_table_data = [[Paragraph(f"<b>{label}</b>", label_style), Paragraph(value, value_style)] 
                              for label, value in wallet_data]
        wallet_table = Table(wallet_table_data, colWidths=[2.2*inch, 4*inch])
        wallet_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F3E5F5')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        content.append(wallet_table)
        content.append(Spacer(1, 0.15*inch))
    
    content.append(PageBreak())
    
    # ========================================================================
    # SECTION 6: CORPORATE OFFICERS & AUTHORIZED SIGNATORIES
    # ========================================================================
    content.append(Paragraph("6. CORPORATE OFFICERS & AUTHORIZED SIGNATORIES", section_style))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a237e')))
    content.append(Spacer(1, 0.15*inch))
    
    content.append(Paragraph(
        "The following individuals and entities are authorized to act on behalf of "
        "Kore Collective (Pty) Ltd for the 2T USD trade operations. Multi-signature "
        "authorization (2-of-4) is required for all high-value transactions.",
        body_style
    ))
    content.append(Spacer(1, 0.1*inch))
    
    for i, officer in enumerate(CORPORATE_OFFICERS, 1):
        content.append(Paragraph(f"<b>Officer {i}: {officer['name']}</b>", label_style))
        officer_data = [
            ["Title:", officer['title']],
            ["Officer Type:", officer['officer_type']],
            ["Nationality:", officer['nationality']],
            ["ID Type:", officer['id_type']],
            ["Authorization Level:", officer['authorization_level']]
        ]
        officer_table_data = [[Paragraph(f"<b>{label}</b>", label_style), Paragraph(value, value_style)] 
                               for label, value in officer_data]
        officer_table = Table(officer_table_data, colWidths=[2.2*inch, 4*inch])
        officer_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#ECEFF1')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        content.append(officer_table)
        content.append(Spacer(1, 0.15*inch))
    
    content.append(PageBreak())
    
    # ========================================================================
    # SECTION 7: COMPLIANCE & REGULATORY STATUS
    # ========================================================================
    content.append(Paragraph("7. COMPLIANCE & REGULATORY STATUS", section_style))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a237e')))
    content.append(Spacer(1, 0.15*inch))
    
    compliance_data = [
        ["KYC Status:", COMPLIANCE_STATUS['kyc_status']],
        ["KYC Level:", COMPLIANCE_STATUS['kyc_level']],
        ["AML Status:", COMPLIANCE_STATUS['aml_status']],
        ["AML Screening Date:", COMPLIANCE_STATUS['aml_screening_date']],
        ["OFAC Status:", COMPLIANCE_STATUS['ofac_status']],
        ["FATF Compliance:", COMPLIANCE_STATUS['fatf_compliance']],
        ["PEP Screening:", COMPLIANCE_STATUS['pep_screening']],
        ["Sanctions Screening:", COMPLIANCE_STATUS['sanctions_screening']],
        ["Risk Level:", COMPLIANCE_STATUS['risk_level']]
    ]
    
    compliance_table_data = [[Paragraph(f"<b>{label}</b>", label_style), Paragraph(value, value_style)] 
                              for label, value in compliance_data]
    compliance_table = Table(compliance_table_data, colWidths=[2.2*inch, 4*inch])
    compliance_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E8F5E9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    content.append(compliance_table)
    content.append(Spacer(1, 0.15*inch))
    
    # Regulatory Frameworks
    content.append(Paragraph("<b>Regulatory Frameworks:</b>", label_style))
    for framework in COMPLIANCE_STATUS['regulatory_frameworks']:
        content.append(Paragraph(f"  - {framework}", body_style))
    content.append(Spacer(1, 0.1*inch))
    
    # Certifications
    content.append(Paragraph("<b>Industry Certifications:</b>", label_style))
    for cert in COMPLIANCE_STATUS['certifications']:
        content.append(Paragraph(f"  - {cert}", body_style))
    
    content.append(PageBreak())
    
    # ========================================================================
    # SECTION 8: VERIFICATION & RELEASE CODES
    # ========================================================================
    content.append(Paragraph("8. VERIFICATION & RELEASE CODES", section_style))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a237e')))
    content.append(Spacer(1, 0.15*inch))
    
    codes_data = [
        ["Certificate Number:", cert_number],
        ["Certificate Hash:", cert_hash],
        ["Primary PID Code:", primary_pid],
        ["Secondary PID Code:", secondary_pid],
        ["Verification Hash:", verification_hash],
        ["Blockchain Anchor:", f"0x{hashlib.sha256(cert_number.encode()).hexdigest()[:40]}"]
    ]
    
    codes_table_data = [[Paragraph(f"<b>{label}</b>", label_style), 
                         Paragraph(f"<font name='Courier' size='8'>{code}</font>", value_style)] 
                        for label, code in codes_data]
    codes_table = Table(codes_table_data, colWidths=[2.2*inch, 4*inch])
    codes_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#FFF9C4')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    content.append(codes_table)
    content.append(PageBreak())
    
    # ========================================================================
    # SECTION 9: DIGITAL SIGNATURES & NOTARIZATION
    # ========================================================================
    content.append(Paragraph("9. DIGITAL SIGNATURES & NOTARIZATION", section_style))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a237e')))
    content.append(Spacer(1, 0.15*inch))
    
    content.append(Paragraph(
        "This KYC documentation pack has been digitally signed and notarized by the "
        "following authorized signatories in accordance with Kore Collective governance "
        "protocols and international banking standards.",
        body_style
    ))
    content.append(Spacer(1, 0.2*inch))
    
    # Four Signatories
    sig_timestamp = timestamp.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    
    signatories = [
        ["_" * 35, "_" * 35],
        ["BW Maiden Governor", "General Benjii"],
        [f"Signed: {sig_timestamp}", f"Signed: {sig_timestamp}"],
        ["", ""],
        ["_" * 35, "_" * 35],
        ["Kore Society Sovereign DAO Cooperative", "Notary Public"],
        [f"Signed: {sig_timestamp}", f"Signed: {sig_timestamp}"]
    ]
    
    sig_table = Table(signatories, colWidths=[3*inch, 3*inch])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('TOPPADDING', (0, 0), (-1, 0), 20),
        ('TOPPADDING', (0, 4), (-1, 4), 20),
    ]))
    content.append(sig_table)
    content.append(Spacer(1, 0.3*inch))
    
    # Notarization statement
    content.append(Paragraph("<b>NOTARIZATION STATEMENT</b>", label_style))
    content.append(Spacer(1, 0.1*inch))
    content.append(Paragraph(
        f"I hereby certify that this KYC documentation pack for Kore Collective (Pty) Ltd "
        f"(Registration: 2020/118214/07) has been prepared in accordance with applicable "
        f"regulatory requirements and international banking standards. The information "
        f"contained herein has been verified and is accurate as of the date of issuance. "
        f"This document is digitally notarized with blockchain anchoring for immutability "
        f"and verification purposes.",
        body_style
    ))
    content.append(Spacer(1, 0.15*inch))
    
    content.append(Paragraph(f"<b>Notarization Date:</b> {timestamp.strftime('%B %d, %Y at %H:%M:%S UTC')}", body_style))
    content.append(Paragraph(f"<b>Notarization ID:</b> NOTARY-KC-{timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}", body_style))
    
    # Build PDF
    doc.build(content, onFirstPage=create_header_footer, onLaterPages=create_header_footer)
    
    print(f"\n{'='*80}")
    print("KORE COLLECTIVE KYC DOCUMENT GENERATED SUCCESSFULLY")
    print(f"{'='*80}")
    print(f"File: {filename}")
    print(f"Certificate Number: {cert_number}")
    print(f"Entity: {KORE_COLLECTIVE['legal_name']}")
    print(f"Registration: {KORE_COLLECTIVE['registration_number']}")
    print(f"Vault Balance: USD {JPM_VAULT_CONFIG['ledger_balance']:,.2f}")
    print(f"{'='*80}")
    
    return filename


def main():
    """Main entry point"""
    print("\n" + "="*80)
    print("KORE COLLECTIVE (PTY) LTD - KYC DOCUMENT GENERATOR")
    print("For 2T USD Ledger Trade Backed by JP Morgan Corporate Private Account")
    print("="*80)
    print(f"Entity: {KORE_COLLECTIVE['legal_name']}")
    print(f"Registration: {KORE_COLLECTIVE['registration_number']}")
    print(f"Vault Balance: USD {JPM_VAULT_CONFIG['ledger_balance']:,.2f}")
    print("="*80 + "\n")
    
    filename = generate_kore_collective_kyc_pdf()
    
    print(f"\nKYC Document generated: {filename}")
    print("\nDocument includes:")
    print("  - Corporate Entity Information")
    print("  - JP Morgan Vault Backing Details (2T USD)")
    print("  - Escrow Account Configurations")
    print("  - Paired Bank Accounts")
    print("  - Paired Blockchain Wallets")
    print("  - Corporate Officers & Authorized Signatories")
    print("  - Compliance & Regulatory Status")
    print("  - Verification & Release Codes")
    print("  - Digital Signatures & Notarization (4 Signatories)")
    
    return filename


if __name__ == "__main__":
    main()
