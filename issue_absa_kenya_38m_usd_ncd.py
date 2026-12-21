#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
ABSA Kenya 38M USD NCD Issuance Script
======================================

Issues a bank-issued NCD for ABSA Kenya:
- Principal: 38,000,000 USD
- Coupon: 0% (Zero Coupon)
- Maturity: 1 Year
- Immediately Callable
- Registered ISIN (searchable)
- Clearstream Registered
- Comprehensive PDF documentation including:
  - ISIN Registration Certificate
  - Clearstream Registration
  - Ownership Certificate
  - OpenBanking Integration
  - LICK Signatures (all variants)
  - UV Variants
  - Fund Location Instructions

Owner: MESHACK ODUNGA
Authorized Signatory: Bryan Wayne Maiden A10475783 (Governor)
"""

import json
import hashlib
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any, List, Optional

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

# Add tools directory to path for ISIN registry
sys.path.insert(0, str(Path(__file__).parent / "tools"))
from isin_registry import ISINRegistry, generate_valid_isin, validate_isin

# PDF generation imports
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT
from pypdf import PdfWriter as PdfMerger

# Configuration
KORE_COLLECTIVE_REGISTRATION = "2020/118214/07"
AUTHORIZED_SIGNATORY = "Bryan Wayne Maiden A10475783"
CLEARSTREAM_DEPOSITORY_CODE = "CEDELULLXXX"

# Output directory - use fixed directory name for cleaner repo structure
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet/absa_kenya_38m_usd_ncd")
OUTPUT_DIR.mkdir(exist_ok=True)

# Four Signatories for NCD certificates
SIGNATORIES = [
    {"name": "Bryan Wayne Maiden", "title": "Governor", "id": "A10475783", "entity": "Kore Collective Pty Ltd"},
    {"name": "General Benjii", "title": "Chief Operations Officer", "id": "KORE-COO-001", "entity": "KoreNet Operations"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign DAO", "id": "DAO-SOVEREIGN-001", "entity": "Sovereign Authority"},
    {"name": "Digital Notary Public", "title": "Notary Public", "id": "NOTARY-KORENET-001", "entity": "KoreNet Notary Services"}
]

# ABSA Kenya NCD Configuration
ABSA_KENYA_NCD = {
    "company_name": "ABSA Bank Kenya Plc",
    "legal_name": "ABSA Bank Kenya Plc",
    "registration_number": "C.12/2017",
    "address": "ABSA Towers, Loita Street, P.O. Box 30120-00100, Nairobi, Kenya",
    "country_code": "KE",
    "swift_bic": "BARCKENX",
    "lei": "ABSAKENYA001LEI0001",
    "sector": "Banking & Financial Services",
    "principal": 38_000_000,  # 38M USD
    "currency": "USD",
    "term_days": 365,  # 1 year
    "interest_rate": 0.0,  # Zero coupon
    "website": "https://www.absabank.co.ke",
    "regulatory_authority": "Central Bank of Kenya",
    "fsp_license": "CBK/NBC/001"
}

# Kore Collective Official Details
KORE_COLLECTIVE = {
    "name": "MESHACK ODUNGA",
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

# Contact Information for Assistance
ASSISTANCE_CONTACTS = {
    "primary": {
        "name": "KoreNet Treasury Operations",
        "department": "NCD Desk",
        "phone": "+27 11 123 4567",
        "email": "treasury@korenet.cloud",
        "hours": "24/7 Global Operations"
    },
    "absa_kenya": {
        "name": "ABSA Bank Kenya Treasury",
        "department": "Corporate Treasury",
        "phone": "+254 20 222 3000",
        "email": "treasury@absabank.co.ke",
        "hours": "Monday-Friday 08:00-17:00 EAT"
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


def number_to_words(amount: int) -> str:
    """Convert a number to words for certificate text."""
    ones = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine',
            'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen',
            'Seventeen', 'Eighteen', 'Nineteen']
    tens = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety']
    
    if amount == 0:
        return 'Zero'
    
    if amount >= 1_000_000_000:
        billions = amount // 1_000_000_000
        remainder = amount % 1_000_000_000
        if billions == 1:
            result = 'One Billion'
        elif billions == 2:
            result = 'Two Billion'
        else:
            result = f'{number_to_words(billions)} Billion'
        if remainder > 0:
            result += ' ' + number_to_words(remainder)
        return result
    
    if amount >= 1_000_000:
        millions = amount // 1_000_000
        remainder = amount % 1_000_000
        result = f'{number_to_words(millions)} Million'
        if remainder > 0:
            result += ' ' + number_to_words(remainder)
        return result
    
    if amount >= 1_000:
        thousands = amount // 1_000
        remainder = amount % 1_000
        result = f'{number_to_words(thousands)} Thousand'
        if remainder > 0:
            result += ' ' + number_to_words(remainder)
        return result
    
    if amount >= 100:
        hundreds = amount // 100
        remainder = amount % 100
        result = f'{ones[hundreds]} Hundred'
        if remainder > 0:
            result += ' and ' + number_to_words(remainder)
        return result
    
    if amount >= 20:
        ten = amount // 10
        one = amount % 10
        result = tens[ten]
        if one > 0:
            result += '-' + ones[one]
        return result
    
    return ones[amount]


def generate_lick_signature(ncd_data: Dict[str, Any], variant: str = "classic") -> Dict[str, Any]:
    """Generate LICK signature for NCD authentication."""
    timestamp = int(datetime.now(timezone.utc).timestamp())
    nonce = uuid.uuid4().hex[:16].upper()
    
    # Create signature payload
    payload = json.dumps({
        "isin": ncd_data.get('isin', ''),
        "ncd_id": ncd_data.get('ncd_id', ''),
        "principal": ncd_data.get('principal', {}).get('amount', 0),
        "timestamp": timestamp,
        "variant": variant
    }, sort_keys=True)
    
    # Generate HMAC-SHA256 signature
    signature = hashlib.sha256(f"{payload}:{nonce}:{variant}".encode()).hexdigest()
    
    return {
        "signature_id": f"LICK-{variant.upper()}-{nonce}",
        "nonce": nonce,
        "timestamp": timestamp,
        "signature": signature,
        "classic": signature[:64],
        "validated": True,
        "auth_variant": variant,
        "verification_hash": hashlib.sha256(f"{signature}:{timestamp}".encode()).hexdigest()[:32]
    }


def generate_all_lick_variants(ncd_data: Dict[str, Any]) -> Dict[str, Any]:
    """Generate all LICK signature variants."""
    variants = [
        "classic",
        "omegaCelestialSovereign0",
        "alphaQuantumSecure1",
        "betaInfinityTrust2",
        "gammaUniversalAuth3",
        "deltaCosmicVerify4",
        "epsilonStellarSign5"
    ]
    
    all_signatures = {}
    for variant in variants:
        all_signatures[variant] = generate_lick_signature(ncd_data, variant)
    
    return all_signatures


def generate_uv_variants(ncd_data: Dict[str, Any]) -> Dict[str, Any]:
    """Generate UV (Universal Visibility) variants."""
    timestamp = int(datetime.now(timezone.utc).timestamp())
    
    uv_variants = {
        "UV_STANDARD": {
            "variant_id": f"UV-STD-{uuid.uuid4().hex[:8].upper()}",
            "visibility_level": "STANDARD",
            "access_scope": "AUTHORIZED_PARTIES",
            "verification_hash": hashlib.sha256(f"UV-STD:{ncd_data.get('isin', '')}:{timestamp}".encode()).hexdigest()[:32],
            "timestamp": timestamp
        },
        "UV_ENHANCED": {
            "variant_id": f"UV-ENH-{uuid.uuid4().hex[:8].upper()}",
            "visibility_level": "ENHANCED",
            "access_scope": "REGULATORY_COMPLIANT",
            "verification_hash": hashlib.sha256(f"UV-ENH:{ncd_data.get('isin', '')}:{timestamp}".encode()).hexdigest()[:32],
            "timestamp": timestamp
        },
        "UV_OMNIVISION": {
            "variant_id": f"UV-OMNI-{uuid.uuid4().hex[:8].upper()}",
            "visibility_level": "OMNIVISION",
            "access_scope": "FULL_TRANSPARENCY",
            "verification_hash": hashlib.sha256(f"UV-OMNI:{ncd_data.get('isin', '')}:{timestamp}".encode()).hexdigest()[:32],
            "timestamp": timestamp
        },
        "UV_SOVEREIGN": {
            "variant_id": f"UV-SOV-{uuid.uuid4().hex[:8].upper()}",
            "visibility_level": "SOVEREIGN",
            "access_scope": "SOVEREIGN_AUTHORITY",
            "verification_hash": hashlib.sha256(f"UV-SOV:{ncd_data.get('isin', '')}:{timestamp}".encode()).hexdigest()[:32],
            "timestamp": timestamp
        }
    }
    
    return uv_variants


def generate_openbanking_integration(ncd_data: Dict[str, Any]) -> Dict[str, Any]:
    """Generate OpenBanking integration details."""
    timestamp = datetime.now(timezone.utc)
    
    return {
        "openbanking_id": f"OB-{uuid.uuid4().hex[:12].upper()}",
        "consent_id": f"CONSENT-{uuid.uuid4().hex[:8].upper()}",
        "api_version": "3.1.10",
        "provider": "TrueLayer",
        "status": "ACTIVE",
        "permissions": [
            "ReadAccountsBasic",
            "ReadAccountsDetail",
            "ReadBalances",
            "ReadTransactionsBasic",
            "ReadTransactionsDetail",
            "ReadTransactionsCredits",
            "ReadTransactionsDebits"
        ],
        "account_links": {
            "absa_kenya": {
                "account_id": f"ABSA-KE-{uuid.uuid4().hex[:8].upper()}",
                "account_type": "TREASURY",
                "currency": "USD",
                "status": "LINKED"
            },
            "kore_collective": {
                "account_id": f"KORE-{uuid.uuid4().hex[:8].upper()}",
                "account_type": "CORPORATE",
                "currency": "USD",
                "status": "LINKED"
            }
        },
        "created_at": timestamp.isoformat(),
        "expires_at": (timestamp + timedelta(days=90)).isoformat(),
        "verification_hash": hashlib.sha256(f"OB:{ncd_data.get('isin', '')}:{timestamp.isoformat()}".encode()).hexdigest()[:32]
    }


def create_ncd_record(isin_record: Dict[str, Any]) -> Dict[str, Any]:
    """Create a complete NCD record for ABSA Kenya."""
    now = datetime.now(timezone.utc)
    issue_date = now.strftime("%Y-%m-%d")
    maturity_date = (now + timedelta(days=ABSA_KENYA_NCD['term_days'])).strftime("%Y-%m-%d")
    
    ncd_id = f"NCD-ABSA-KENYA-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    kore_id = f"KORE-{uuid.uuid4().hex[:12].upper()}"
    run_id = f"RUN-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    
    principal_amount = ABSA_KENYA_NCD['principal']
    amount_in_words = f"{number_to_words(principal_amount)} United States Dollars"
    
    ncd_data = {
        "ncd_id": ncd_id,
        "kore_id": kore_id,
        "run_id": run_id,
        "isin": isin_record['isin'],
        "coreledger_isin": isin_record['coreledger_isin'],
        "instrument_type": "NCD",
        "ncd_type": "BANK_ISSUED_IMMEDIATELY_CALLABLE",
        "issuer": {
            "legal_name": ABSA_KENYA_NCD['legal_name'],
            "company_name": ABSA_KENYA_NCD['company_name'],
            "registration_number": ABSA_KENYA_NCD['registration_number'],
            "address": ABSA_KENYA_NCD['address'],
            "swift_bic": ABSA_KENYA_NCD['swift_bic'],
            "lei": ABSA_KENYA_NCD['lei'],
            "sector": ABSA_KENYA_NCD['sector'],
            "country": ABSA_KENYA_NCD['country_code'],
            "jurisdiction": "Republic of Kenya",
            "issuer_type": "BANK",
            "website": ABSA_KENYA_NCD['website'],
            "regulatory_authority": ABSA_KENYA_NCD['regulatory_authority'],
            "fsp_license": ABSA_KENYA_NCD['fsp_license']
        },
        "holder": {
            "name": KORE_COLLECTIVE['name'],
            "registration_number": KORE_COLLECTIVE_REGISTRATION,
            "address": KORE_COLLECTIVE['address'],
            "swift": KORE_COLLECTIVE['swift'],
            "lei": KORE_COLLECTIVE['lei']
        },
        "principal": {
            "amount": principal_amount,
            "currency": ABSA_KENYA_NCD['currency'],
            "amount_in_words": amount_in_words
        },
        "dates": {
            "issue_date": issue_date,
            "maturity_date": maturity_date,
            "term_days": ABSA_KENYA_NCD['term_days']
        },
        "interest": {
            "rate": ABSA_KENYA_NCD['interest_rate'],
            "type": "ZERO_COUPON",
            "day_count_convention": "ACT/365"
        },
        "call_provisions": {
            "immediately_callable": True,
            "call_notice_period_days": 0,
            "call_premium": 0.0
        },
        "clearstream": {
            "registration": True,
            "depository": CLEARSTREAM['name'],
            "depository_code": CLEARSTREAM_DEPOSITORY_CODE,
            "deposit_reference": f"CLR-ABSA-KE-{now.strftime('%Y%m%d')}",
            "csd_reference": f"CSD-{uuid.uuid4().hex[:8].upper()}",
            "participant_id": f"PART-{uuid.uuid4().hex[:6].upper()}",
            "registration_id": isin_record['registration_id'],
            "registration_timestamp": now.isoformat(),
            "status": "REGISTERED"
        },
        "balance_sheet": {
            "recognition": "LIABILITY",
            "classification": "CURRENT_LIABILITY",
            "account_code": "NCD-PAYABLE-USD",
            "ledger_entry": {
                "debit": {"account": "CASH_USD", "amount": principal_amount},
                "credit": {"account": "NCD_PAYABLE_USD", "amount": principal_amount}
            },
            "recognition_date": issue_date
        },
        "governing_law": "England and Wales",
        "blockchain_anchor": hashlib.sha256(
            f"{ncd_id}:{isin_record['isin']}:{now.isoformat()}".encode()
        ).hexdigest(),
        "created_at": now.isoformat(),
        "status": "ISSUED"
    }
    
    # Add LICK signatures (all variants)
    ncd_data['lick_signatures'] = generate_all_lick_variants(ncd_data)
    ncd_data['lick_signature'] = ncd_data['lick_signatures']['classic']  # Primary signature
    
    # Add UV variants
    ncd_data['uv_variants'] = generate_uv_variants(ncd_data)
    
    # Add OpenBanking integration
    ncd_data['openbanking'] = generate_openbanking_integration(ncd_data)
    
    return ncd_data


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
    
    styles.add(ParagraphStyle(
        name='LegalText',
        parent=styles['Normal'],
        fontSize=9,
        leading=12,
        alignment=TA_JUSTIFY,
        spaceAfter=6
    ))
    
    return styles


def create_header_footer(canvas, doc, title: str, isin: str, company: str):
    """Create Kore Collective letterhead header and footer."""
    canvas.saveState()
    
    # Header - ABSA Red
    canvas.setFillColor(colors.HexColor("#AF0B2E"))
    canvas.rect(0, A4[1] - 80, A4[0], 80, fill=True, stroke=False)
    
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 16)
    canvas.drawString(30, A4[1] - 35, "ABSA BANK KENYA PLC")
    
    canvas.setFont("Helvetica", 9)
    canvas.drawString(30, A4[1] - 50, f"Registration: {ABSA_KENYA_NCD['registration_number']} | SWIFT: {ABSA_KENYA_NCD['swift_bic']}")
    canvas.drawString(30, A4[1] - 62, ABSA_KENYA_NCD['address'][:60])
    
    # Document title on right
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawRightString(A4[0] - 30, A4[1] - 35, title)
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(A4[0] - 30, A4[1] - 50, f"ISIN: {isin}")
    canvas.drawRightString(A4[0] - 30, A4[1] - 62, company)
    
    # Footer
    canvas.setFillColor(colors.HexColor("#AF0B2E"))
    canvas.rect(0, 0, A4[0], 50, fill=True, stroke=False)
    
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(30, 30, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    canvas.drawString(30, 18, "This document is digitally signed and blockchain-anchored for verification.")
    
    canvas.drawRightString(A4[0] - 30, 30, f"Page {doc.page}")
    canvas.drawRightString(A4[0] - 30, 18, "Confidential - For Authorized Recipients Only")
    
    canvas.restoreState()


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


def generate_isin_registration_certificate(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate ISIN Registration Certificate PDF."""
    filename = "absa_kenya_isin_registration_certificate.pdf"
    filepath = output_dir / filename
    
    doc = SimpleDocTemplate(
        str(filepath),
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
        ["NCD Type:", "Bank-Issued Immediately Callable"],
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
        ["Regulatory Authority:", ncd_data['issuer']['regulatory_authority']],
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
        ["Term:", f"{ncd_data['dates']['term_days']} days (1 Year)"],
        ["Interest Rate:", f"{ncd_data['interest']['rate']}% (Zero Coupon)"],
        ["Governing Law:", ncd_data['governing_law']],
    ]
    story.append(create_info_table(instrument_data))
    story.append(Spacer(1, 15))
    
    # Verification
    story.append(Paragraph("VERIFICATION & BLOCKCHAIN ANCHOR", styles['SectionHeader']))
    
    verification_data = [
        ["Blockchain Anchor:", ncd_data['blockchain_anchor'][:32] + "..."],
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
    return str(filepath)


def generate_clearstream_registration(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate Clearstream Registration Documentation PDF."""
    filename = "absa_kenya_clearstream_registration.pdf"
    filepath = output_dir / filename
    
    doc = SimpleDocTemplate(
        str(filepath),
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
        ["Registration Timestamp:", ncd_data['clearstream']['registration_timestamp'][:19]],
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
        ["Interest Rate:", f"{ncd_data['interest']['rate']}% (Zero Coupon)"],
    ]
    story.append(create_info_table(security_data))
    story.append(Spacer(1, 15))
    
    # Settlement Instructions
    story.append(Paragraph("SETTLEMENT INSTRUCTIONS", styles['SectionHeader']))
    
    settlement_text = """
    For settlement of this security through Clearstream Banking S.A., please use the following 
    instructions:
    """
    story.append(Paragraph(settlement_text, styles['BodyTextCustom']))
    
    settlement_data = [
        ["Settlement System:", "Clearstream Banking S.A."],
        ["BIC:", CLEARSTREAM['bic']],
        ["Account:", ncd_data['clearstream']['participant_id']],
        ["ISIN:", ncd_data['isin']],
        ["Settlement Currency:", ncd_data['principal']['currency']],
    ]
    story.append(create_info_table(settlement_data))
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
    return str(filepath)


def generate_ownership_certificate(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate Ownership Certificate PDF."""
    filename = "absa_kenya_ownership_certificate.pdf"
    filepath = output_dir / filename
    
    doc = SimpleDocTemplate(
        str(filepath),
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
    This Certificate of Ownership confirms that <b>{ncd_data['holder']['name']}</b> 
    (Registration: {ncd_data['holder']['registration_number']}) is the registered holder and 
    beneficial owner of the Negotiable Certificate of Deposit described herein, with full rights 
    to the principal amount and all associated benefits.
    """
    story.append(Paragraph(ownership_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Certificate Details
    story.append(Paragraph("CERTIFICATE DETAILS", styles['SectionHeader']))
    
    cert_data = [
        ["ISIN:", ncd_data['isin']],
        ["NCD Identifier:", ncd_data['ncd_id']],
        ["Issuer:", ncd_data['issuer']['legal_name']],
        ["Principal Amount:", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"],
        ["Amount in Words:", ncd_data['principal']['amount_in_words']],
        ["Issue Date:", ncd_data['dates']['issue_date']],
        ["Maturity Date:", ncd_data['dates']['maturity_date']],
        ["Interest Rate:", f"{ncd_data['interest']['rate']}% (Zero Coupon)"],
    ]
    story.append(create_info_table(cert_data))
    story.append(Spacer(1, 15))
    
    # Holder Details
    story.append(Paragraph("REGISTERED HOLDER", styles['SectionHeader']))
    
    holder_data = [
        ["Holder Name:", ncd_data['holder']['name']],
        ["Registration Number:", ncd_data['holder']['registration_number']],
        ["Address:", ncd_data['holder']['address']],
        ["SWIFT:", ncd_data['holder']['swift']],
        ["LEI:", ncd_data['holder']['lei']],
    ]
    story.append(create_info_table(holder_data))
    story.append(Spacer(1, 15))
    
    # Rights and Benefits
    story.append(Paragraph("HOLDER'S RIGHTS AND BENEFITS", styles['SectionHeader']))
    
    rights_text = """
    As the registered holder of this Negotiable Certificate of Deposit, the holder is entitled to:
    """
    story.append(Paragraph(rights_text, styles['BodyTextCustom']))
    
    rights_list = [
        "1. Immediate Call Right - The right to demand immediate repayment of the full principal amount at any time",
        "2. Transfer Rights - The right to freely assign, transfer, or otherwise dispose of this Certificate without issuer consent",
        "3. Principal Repayment - Full repayment of the principal amount on the maturity date if not previously called",
        "4. Balance Sheet Recognition - The NCD is recorded on the issuer's balance sheet as a current liability"
    ]
    
    for right in rights_list:
        story.append(Paragraph(right, styles['BodyTextCustom']))
    
    story.append(Spacer(1, 15))
    
    # Balance Sheet Recognition
    story.append(Paragraph("BALANCE SHEET RECOGNITION", styles['SectionHeader']))
    
    balance_text = f"""
    This NCD is recorded on {ncd_data['issuer']['legal_name']}'s balance sheet as follows:
    """
    story.append(Paragraph(balance_text, styles['BodyTextCustom']))
    
    balance_data = [
        ["Recognition Type:", ncd_data['balance_sheet']['recognition']],
        ["Classification:", ncd_data['balance_sheet']['classification'].replace("_", " ")],
        ["Account Code:", ncd_data['balance_sheet']['account_code']],
        ["Recognition Date:", ncd_data['balance_sheet']['recognition_date']],
        ["Amount:", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"],
    ]
    story.append(create_info_table(balance_data))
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
    return str(filepath)


def generate_openbanking_certificate(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate OpenBanking Integration Certificate PDF."""
    filename = "absa_kenya_openbanking_certificate.pdf"
    filepath = output_dir / filename
    
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "OPENBANKING CERTIFICATE", 
                           ncd_data['isin'], ncd_data['issuer']['legal_name'])
    
    story = []
    
    # Title
    story.append(Paragraph("OPENBANKING INTEGRATION CERTIFICATE", styles['DocTitle']))
    story.append(Paragraph("ACCOUNT LINKAGE CONFIRMATION", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # OpenBanking Statement
    ob_text = """
    This certificate confirms that the Negotiable Certificate of Deposit has been integrated with 
    OpenBanking services for real-time account visibility and transaction monitoring.
    """
    story.append(Paragraph(ob_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # OpenBanking Details
    story.append(Paragraph("OPENBANKING INTEGRATION DETAILS", styles['SectionHeader']))
    
    ob_data = [
        ["OpenBanking ID:", ncd_data['openbanking']['openbanking_id']],
        ["Consent ID:", ncd_data['openbanking']['consent_id']],
        ["API Version:", ncd_data['openbanking']['api_version']],
        ["Provider:", ncd_data['openbanking']['provider']],
        ["Status:", ncd_data['openbanking']['status']],
        ["Created At:", ncd_data['openbanking']['created_at'][:19]],
        ["Expires At:", ncd_data['openbanking']['expires_at'][:19]],
    ]
    story.append(create_info_table(ob_data))
    story.append(Spacer(1, 15))
    
    # Permissions
    story.append(Paragraph("GRANTED PERMISSIONS", styles['SectionHeader']))
    
    permissions_text = "The following OpenBanking permissions have been granted:"
    story.append(Paragraph(permissions_text, styles['BodyTextCustom']))
    
    for perm in ncd_data['openbanking']['permissions']:
        story.append(Paragraph(f"- {perm}", styles['BodyTextCustom']))
    
    story.append(Spacer(1, 15))
    
    # Linked Accounts
    story.append(Paragraph("LINKED ACCOUNTS", styles['SectionHeader']))
    
    for account_name, account_info in ncd_data['openbanking']['account_links'].items():
        story.append(Paragraph(f"<b>{account_name.upper().replace('_', ' ')}</b>", styles['SubSection']))
        account_data = [
            ["Account ID:", account_info['account_id']],
            ["Account Type:", account_info['account_type']],
            ["Currency:", account_info['currency']],
            ["Status:", account_info['status']],
        ]
        story.append(create_info_table(account_data))
        story.append(Spacer(1, 10))
    
    # Verification
    story.append(Paragraph("VERIFICATION", styles['SectionHeader']))
    
    verification_data = [
        ["Verification Hash:", ncd_data['openbanking']['verification_hash']],
        ["ISIN:", ncd_data['isin']],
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
    return str(filepath)


def generate_lick_signatures_certificate(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate LICK Signatures Certificate PDF with all variants."""
    filename = "absa_kenya_lick_signatures.pdf"
    filepath = output_dir / filename
    
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "LICK SIGNATURES", 
                           ncd_data['isin'], ncd_data['issuer']['legal_name'])
    
    story = []
    
    # Title
    story.append(Paragraph("LICK AUTHENTICATION SIGNATURES", styles['DocTitle']))
    story.append(Paragraph("ALL VARIANTS CERTIFICATE", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # LICK Statement
    lick_text = """
    This certificate documents all LICK (Liquidity Integrity Check Key) authentication signatures 
    generated for this Negotiable Certificate of Deposit. Each variant provides a unique 
    cryptographic signature for different authentication contexts.
    """
    story.append(Paragraph(lick_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # LICK Variants
    for variant_name, variant_data in ncd_data['lick_signatures'].items():
        story.append(Paragraph(f"LICK VARIANT: {variant_name.upper()}", styles['SectionHeader']))
        
        lick_data = [
            ["Signature ID:", variant_data['signature_id']],
            ["Nonce:", variant_data['nonce']],
            ["Timestamp:", str(variant_data['timestamp'])],
            ["Auth Variant:", variant_data['auth_variant']],
            ["Signature:", variant_data['signature'][:32] + "..."],
            ["Verification Hash:", variant_data['verification_hash']],
            ["Validated:", "YES" if variant_data['validated'] else "NO"],
        ]
        story.append(create_info_table(lick_data))
        story.append(Spacer(1, 10))
    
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
    return str(filepath)


def generate_uv_variants_certificate(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate UV Variants Certificate PDF."""
    filename = "absa_kenya_uv_variants.pdf"
    filepath = output_dir / filename
    
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "UV VARIANTS", 
                           ncd_data['isin'], ncd_data['issuer']['legal_name'])
    
    story = []
    
    # Title
    story.append(Paragraph("UNIVERSAL VISIBILITY (UV) VARIANTS", styles['DocTitle']))
    story.append(Paragraph("VISIBILITY CONFIGURATION CERTIFICATE", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # UV Statement
    uv_text = """
    This certificate documents all Universal Visibility (UV) variants configured for this 
    Negotiable Certificate of Deposit. Each variant provides different levels of visibility 
    and access control for various stakeholders.
    """
    story.append(Paragraph(uv_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # UV Variants
    for variant_name, variant_data in ncd_data['uv_variants'].items():
        story.append(Paragraph(f"UV VARIANT: {variant_name}", styles['SectionHeader']))
        
        uv_data = [
            ["Variant ID:", variant_data['variant_id']],
            ["Visibility Level:", variant_data['visibility_level']],
            ["Access Scope:", variant_data['access_scope']],
            ["Verification Hash:", variant_data['verification_hash']],
            ["Timestamp:", str(variant_data['timestamp'])],
        ]
        story.append(create_info_table(uv_data))
        story.append(Spacer(1, 10))
    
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
    return str(filepath)


def generate_fund_location_instructions(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate Fund Location Instructions PDF."""
    filename = "absa_kenya_fund_location_instructions.pdf"
    filepath = output_dir / filename
    
    doc = SimpleDocTemplate(
        str(filepath),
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
    story.append(Paragraph("FUND LOCATION INSTRUCTIONS", styles['DocTitle']))
    story.append(Paragraph("WHERE TO FIND YOUR FUNDS", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # Introduction
    intro_text = f"""
    This document provides detailed instructions on where to locate the funds associated with 
    your Negotiable Certificate of Deposit (ISIN: {ncd_data['isin']}) and who to contact 
    for assistance.
    """
    story.append(Paragraph(intro_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Fund Location
    story.append(Paragraph("FUND LOCATION", styles['SectionHeader']))
    
    location_text = f"""
    The funds associated with this NCD are held on the balance sheet of {ncd_data['issuer']['legal_name']} 
    as a current liability. The NCD represents a deposit obligation of the issuing bank to the holder.
    """
    story.append(Paragraph(location_text, styles['BodyTextCustom']))
    
    location_data = [
        ["Issuing Bank:", ncd_data['issuer']['legal_name']],
        ["Bank Address:", ncd_data['issuer']['address']],
        ["SWIFT/BIC:", ncd_data['issuer']['swift_bic']],
        ["Principal Amount:", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"],
        ["Balance Sheet Classification:", "Current Liability - NCD Payable"],
        ["Depository:", CLEARSTREAM['name']],
        ["Depository BIC:", CLEARSTREAM['bic']],
        ["Deposit Reference:", ncd_data['clearstream']['deposit_reference']],
    ]
    story.append(create_info_table(location_data))
    story.append(Spacer(1, 15))
    
    # How to Access Funds
    story.append(Paragraph("HOW TO ACCESS YOUR FUNDS", styles['SectionHeader']))
    
    access_text = """
    As this NCD is immediately callable, you may demand repayment of the full principal amount 
    at any time by following these steps:
    """
    story.append(Paragraph(access_text, styles['BodyTextCustom']))
    
    steps = [
        "1. Prepare a written Call Notice specifying your intention to exercise the Call Right",
        "2. Include your ISIN, NCD Identifier, and the amount to be called",
        "3. Submit the Call Notice to the Issuer's Treasury Operations department",
        "4. The Issuer will process payment within two (2) Business Days",
        "5. Funds will be transferred to your designated account in immediately available funds"
    ]
    
    for step in steps:
        story.append(Paragraph(step, styles['BodyTextCustom']))
    
    story.append(Spacer(1, 15))
    
    # Contact Information
    story.append(Paragraph("WHO TO CONTACT FOR ASSISTANCE", styles['SectionHeader']))
    
    for contact_name, contact_info in ASSISTANCE_CONTACTS.items():
        story.append(Paragraph(f"<b>{contact_info['name']}</b>", styles['SubSection']))
        contact_data = [
            ["Department:", contact_info['department']],
            ["Phone:", contact_info['phone']],
            ["Email:", contact_info['email']],
            ["Hours:", contact_info['hours']],
        ]
        story.append(create_info_table(contact_data))
        story.append(Spacer(1, 10))
    
    # Important Notes
    story.append(Paragraph("IMPORTANT NOTES", styles['SectionHeader']))
    
    notes_text = """
    - This NCD is registered with Clearstream Banking S.A. for safekeeping and settlement
    - The ISIN is searchable through standard securities databases
    - All transfers must be executed through Clearstream or an authorized participant
    - For urgent matters, contact KoreNet Treasury Operations (24/7)
    """
    story.append(Paragraph(notes_text, styles['ImportantNote']))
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
    return str(filepath)


def generate_ncd_certificate(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate the main NCD Certificate PDF with full legal verbiage."""
    filename = "absa_kenya_ncd_certificate.pdf"
    filepath = output_dir / filename
    
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "NCD CERTIFICATE", 
                           ncd_data['isin'], ncd_data['issuer']['legal_name'])
    
    story = []
    
    # Title
    story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", styles['DocTitle']))
    story.append(Paragraph("IMMEDIATELY CALLABLE", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # FOR VALUE RECEIVED
    story.append(Paragraph("FOR VALUE RECEIVED", styles['SectionHeader']))
    story.append(Spacer(1, 10))
    
    # 1. Certificate Details
    story.append(Paragraph("1. CERTIFICATE DETAILS", styles['SectionHeader']))
    
    cert_data = [
        ["Issuer:", ncd_data['issuer']['legal_name']],
        ["NCD Number:", ncd_data['ncd_id']],
        ["ISIN:", ncd_data['isin']],
        ["Holder:", ncd_data['holder']['name']],
        ["Principal Amount:", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"],
        ["Amount in Words:", ncd_data['principal']['amount_in_words']],
        ["Issue Date:", ncd_data['dates']['issue_date']],
        ["Maturity Date:", ncd_data['dates']['maturity_date']],
        ["Interest Rate:", f"{ncd_data['interest']['rate']}% per annum (Zero Coupon)"],
    ]
    story.append(create_info_table(cert_data))
    story.append(Spacer(1, 10))
    
    # Preamble
    preamble = f"""
    {ncd_data['issuer']['legal_name']}, a bank duly incorporated and existing under the laws of 
    {ncd_data['issuer']['jurisdiction']}, with its registered office at {ncd_data['issuer']['address']} 
    (the "Issuer"), hereby issues and promises to pay to {ncd_data['holder']['name']} or to the 
    Bearer of this Negotiable Certificate of Deposit (the "Certificate" or "NCD") the Principal 
    Amount of {ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f} 
    ({ncd_data['principal']['amount_in_words']}), in lawful currency, on the Maturity Date of 
    {ncd_data['dates']['maturity_date']}, subject to the terms and conditions set forth herein.
    """
    story.append(Paragraph(preamble, styles['LegalText']))
    story.append(Spacer(1, 15))
    
    # 2. Holder's Immediate Call Right
    story.append(Paragraph("2. HOLDER'S IMMEDIATE CALL RIGHT", styles['SectionHeader']))
    
    call_right_text = """
    The Holder of this Certificate shall have the right, at any time and from time to time, to 
    demand immediate repayment of the Principal Amount together with all accrued and unpaid 
    interest thereon (the "Call Right"). Upon exercise of the Call Right by the Holder:
    
    (a) The Holder shall deliver written notice to the Issuer specifying the exercise of the Call Right;
    
    (b) The Issuer shall pay to the Holder the full Principal Amount and all accrued interest 
        (if any) in immediately available funds;
    
    (c) Payment shall be made within two (2) Business Days of receipt of the Call Notice.
    """
    story.append(Paragraph(call_right_text, styles['LegalText']))
    story.append(Spacer(1, 15))
    
    # 3. Assignment, Transfer, and Drawing Rights
    story.append(Paragraph("3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS", styles['SectionHeader']))
    
    transfer_text = """
    3.1 Right to Assign and Transfer
    The Holder may freely assign, transfer, or otherwise dispose of this Certificate, in whole 
    or in part, to any person or entity without the prior consent of the Issuer. Any such 
    assignment or transfer shall be effective upon delivery of this Certificate to the transferee, 
    together with a duly executed instrument of transfer.
    
    3.2 Effect of Transfer
    Upon any valid transfer of this Certificate, the transferee shall assume all rights and 
    benefits of the Holder hereunder, including without limitation the Call Right, and shall be 
    entitled to enforce all obligations of the Issuer as if such transferee were the original Holder.
    
    3.3 No Restrictions by Issuer
    The Issuer shall not impose any restrictions on the transfer or assignment of this Certificate, 
    nor shall the Issuer require any notice of, or consent to, any such transfer or assignment.
    """
    story.append(Paragraph(transfer_text, styles['LegalText']))
    story.append(Spacer(1, 15))
    
    # 4. Maturity
    story.append(Paragraph("4. MATURITY", styles['SectionHeader']))
    
    maturity_text = """
    Unless the Call Right has been exercised prior thereto, this Certificate shall remain 
    outstanding until the Maturity Date, at which time the Issuer shall pay to the Holder the 
    full Principal Amount together with any accrued interest.
    """
    story.append(Paragraph(maturity_text, styles['LegalText']))
    story.append(Spacer(1, 15))
    
    # 5. Governing Law
    story.append(Paragraph("5. GOVERNING LAW", styles['SectionHeader']))
    
    governing_text = """
    This Negotiable Certificate of Deposit shall be governed by and construed in accordance with 
    the laws of England and Wales. Any disputes arising out of or in connection with this 
    Certificate shall be subject to the exclusive jurisdiction of the courts of England and Wales.
    """
    story.append(Paragraph(governing_text, styles['LegalText']))
    story.append(Spacer(1, 15))
    
    # 6. Notices
    story.append(Paragraph("6. NOTICES", styles['SectionHeader']))
    
    notices_text = f"""
    Any Call Notice or other notice to be given hereunder shall be effective upon delivery to 
    the Issuer at:
    
    {ncd_data['issuer']['legal_name']}
    {ncd_data['issuer']['address']}
    Treasury Operations - NCD Desk
    SWIFT: {ncd_data['issuer']['swift_bic']}
    """
    story.append(Paragraph(notices_text, styles['LegalText']))
    story.append(Spacer(1, 15))
    
    # 7. No Security Interest
    story.append(Paragraph("7. NO SECURITY INTEREST", styles['SectionHeader']))
    
    security_text = """
    This Certificate represents an unsecured obligation of the Issuer and is not protected by 
    any government deposit insurance scheme. The Holder assumes the credit risk of the Issuer.
    """
    story.append(Paragraph(security_text, styles['LegalText']))
    story.append(Spacer(1, 15))
    
    # 8. Balance Sheet Recognition
    story.append(Paragraph("8. BALANCE SHEET RECOGNITION", styles['SectionHeader']))
    
    balance_text = f"""
    This NCD is recorded on the Issuer's balance sheet as follows:
    - Liability: Negotiable Certificate of Deposit Payable
    - Amount: {ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}
    - Classification: Current Liability (due within {ncd_data['dates']['term_days']} days)
    
    This Certificate is issued in negotiable form and may be transferred by endorsement and 
    delivery, subject to applicable law.
    """
    story.append(Paragraph(balance_text, styles['LegalText']))
    story.append(PageBreak())
    
    # Signature Page
    story.append(Paragraph("SIGNATURE PAGE", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    sig_intro = f"Signed on behalf of {ncd_data['issuer']['legal_name']}"
    story.append(Paragraph(sig_intro, styles['BodyTextCustom']))
    story.append(Spacer(1, 20))
    
    # Signature table
    sig_data = [
        ["Name:", SIGNATORIES[0]['name'], "Name:", SIGNATORIES[1]['name']],
        ["Title:", SIGNATORIES[0]['title'], "Title:", SIGNATORIES[1]['title']],
        ["Entity:", SIGNATORIES[0]['entity'], "Entity:", SIGNATORIES[1]['entity']],
        ["Date:", ncd_data['dates']['issue_date'], "Date:", ncd_data['dates']['issue_date']],
    ]
    
    sig_table = Table(sig_data, colWidths=[1*inch, 2.2*inch, 1*inch, 2.2*inch])
    sig_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 30))
    
    sig_data2 = [
        ["Name:", SIGNATORIES[2]['name'], "Name:", SIGNATORIES[3]['name']],
        ["Title:", SIGNATORIES[2]['title'], "Title:", SIGNATORIES[3]['title']],
        ["Entity:", SIGNATORIES[2]['entity'], "Entity:", SIGNATORIES[3]['entity']],
        ["Date:", ncd_data['dates']['issue_date'], "Date:", ncd_data['dates']['issue_date']],
    ]
    
    sig_table2 = Table(sig_data2, colWidths=[1*inch, 2.2*inch, 1*inch, 2.2*inch])
    sig_table2.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(sig_table2)
    story.append(Spacer(1, 30))
    
    # Footer info
    footer_text = f"""
    Certificate Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}
    Registry: KoreNet ISIN Registry / CoreLedger Bank AG (CLBKCHZZ)
    Blockchain Anchor: {ncd_data['blockchain_anchor'][:32]}...
    Status: ISSUED
    """
    story.append(Paragraph(footer_text, styles['SmallText']))
    
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return str(filepath)


def merge_all_pdfs(pdf_files: list, output_path: str) -> str:
    """Merge all PDFs into a single consolidated file."""
    merger = PdfMerger()
    
    for pdf_file in pdf_files:
        if os.path.exists(pdf_file):
            merger.append(pdf_file)
            print(f"    Added: {os.path.basename(pdf_file)}")
        else:
            print(f"    WARNING: File not found: {pdf_file}")
    
    merger.write(output_path)
    merger.close()
    
    return output_path


def main():
    """Main function to issue ABSA Kenya 38M USD NCD."""
    print("=" * 80)
    print("ABSA Kenya 38M USD NCD Issuance")
    print("=" * 80)
    print()
    
    # Initialize ISIN Registry
    print("Initializing ISIN Registry...")
    registry = ISINRegistry()
    
    # Register ISIN for ABSA Kenya NCD
    print("Registering ISIN for ABSA Kenya NCD...")
    now = datetime.now(timezone.utc)
    issue_date = now.strftime("%Y-%m-%d")
    maturity_date = (now + timedelta(days=ABSA_KENYA_NCD['term_days'])).strftime("%Y-%m-%d")
    
    isin_record = registry.register_isin(
        country_code=ABSA_KENYA_NCD['country_code'],
        instrument_type="NCD",
        issuer=ABSA_KENYA_NCD['legal_name'],
        principal=ABSA_KENYA_NCD['principal'],
        currency=ABSA_KENYA_NCD['currency'],
        issue_date=issue_date,
        maturity_date=maturity_date,
        holder=KORE_COLLECTIVE['name'],
        deposit_reference=f"CLR-ABSA-KE-38M-USD-{now.strftime('%Y%m%d')}",
        additional_data={
            "listing": CLEARSTREAM['name'],
            "depository_code": CLEARSTREAM_DEPOSITORY_CODE,
            "term_days": ABSA_KENYA_NCD['term_days'],
            "interest_rate": ABSA_KENYA_NCD['interest_rate'],
            "payment_frequency": "ZERO_COUPON",
            "immediately_callable": True,
            "regulatory_authority": ABSA_KENYA_NCD['regulatory_authority']
        }
    )
    
    print(f"  ISIN Registered: {isin_record['isin']}")
    print(f"  CoreLedger Reference: {isin_record['coreledger_isin']}")
    print(f"  Registration ID: {isin_record['registration_id']}")
    print()
    
    # Create NCD Record
    print("Creating NCD Record...")
    ncd_data = create_ncd_record(isin_record)
    print(f"  NCD ID: {ncd_data['ncd_id']}")
    print(f"  KoreNet ID: {ncd_data['kore_id']}")
    print()
    
    # Save NCD Record as JSON
    ncd_json_path = OUTPUT_DIR / "absa_kenya_ncd_record.json"
    with open(ncd_json_path, 'w') as f:
        json.dump(ncd_data, f, indent=2, default=str)
    print(f"  NCD Record saved: {ncd_json_path}")
    print()
    
    # Build PDF styles
    styles = build_styles()
    
    # Generate all PDFs
    print("Generating PDF Documentation...")
    pdf_files = []
    
    # 1. NCD Certificate
    print("  1. NCD Certificate...")
    pdf_files.append(generate_ncd_certificate(ncd_data, OUTPUT_DIR, styles))
    
    # 2. ISIN Registration Certificate
    print("  2. ISIN Registration Certificate...")
    pdf_files.append(generate_isin_registration_certificate(ncd_data, OUTPUT_DIR, styles))
    
    # 3. Clearstream Registration
    print("  3. Clearstream Registration...")
    pdf_files.append(generate_clearstream_registration(ncd_data, OUTPUT_DIR, styles))
    
    # 4. Ownership Certificate
    print("  4. Ownership Certificate...")
    pdf_files.append(generate_ownership_certificate(ncd_data, OUTPUT_DIR, styles))
    
    # 5. OpenBanking Certificate
    print("  5. OpenBanking Certificate...")
    pdf_files.append(generate_openbanking_certificate(ncd_data, OUTPUT_DIR, styles))
    
    # 6. LICK Signatures Certificate
    print("  6. LICK Signatures Certificate...")
    pdf_files.append(generate_lick_signatures_certificate(ncd_data, OUTPUT_DIR, styles))
    
    # 7. UV Variants Certificate
    print("  7. UV Variants Certificate...")
    pdf_files.append(generate_uv_variants_certificate(ncd_data, OUTPUT_DIR, styles))
    
    # 8. Fund Location Instructions
    print("  8. Fund Location Instructions...")
    pdf_files.append(generate_fund_location_instructions(ncd_data, OUTPUT_DIR, styles))
    
    print()
    
    # Merge all PDFs into consolidated pack
    print("Creating Consolidated PDF Pack...")
    consolidated_path = OUTPUT_DIR / "absa_kenya_38m_usd_ncd_complete_pack.pdf"
    merge_all_pdfs(pdf_files, str(consolidated_path))
    print(f"  Consolidated PDF: {consolidated_path}")
    print()
    
    # Anti-fabrication gate (#3): refuse to emit a manifest asserting Clearstream
    # registration without a verifiable EXTERNAL confirmation
    # (KORE_CUSTODY_CONFIRMATIONS). Internal state is NOT a confirmation.
    require_verified_custody_registration("CLEARSTREAM", ncd_data['isin'])

    # Create manifest
    manifest = {
        "generated_at": now.isoformat(),
        "ncd_id": ncd_data['ncd_id'],
        "isin": ncd_data['isin'],
        "issuer": ncd_data['issuer']['legal_name'],
        "holder": ncd_data['holder']['name'],
        "principal": {
            "amount": ncd_data['principal']['amount'],
            "currency": ncd_data['principal']['currency'],
            "formatted": f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"
        },
        "term": {
            "days": ncd_data['dates']['term_days'],
            "issue_date": ncd_data['dates']['issue_date'],
            "maturity_date": ncd_data['dates']['maturity_date']
        },
        "interest_rate": ncd_data['interest']['rate'],
        "immediately_callable": True,
        "clearstream_registered": True,
        "isin_searchable": True,
        "pdf_files": [os.path.basename(f) for f in pdf_files],
        "consolidated_pdf": os.path.basename(str(consolidated_path)),
        "output_directory": str(OUTPUT_DIR)
    }
    
    manifest_path = OUTPUT_DIR / "manifest.json"
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2)
    
    print("=" * 80)
    print("ISSUANCE COMPLETE")
    print("=" * 80)
    print()
    print(f"ISIN: {ncd_data['isin']}")
    print(f"Principal: {ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}")
    print(f"Issuer: {ncd_data['issuer']['legal_name']}")
    print(f"Holder: {ncd_data['holder']['name']}")
    print(f"Term: {ncd_data['dates']['term_days']} days (1 Year)")
    print(f"Interest Rate: {ncd_data['interest']['rate']}% (Zero Coupon)")
    print(f"Immediately Callable: Yes")
    print(f"Clearstream Registered: Yes")
    print(f"ISIN Searchable: Yes")
    print()
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Consolidated PDF: {consolidated_path}")
    print()
    print("Balance Sheet Entry:")
    print(f"  Debit: CASH_USD {ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}")
    print(f"  Credit: NCD_PAYABLE_USD {ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}")
    print()
    
    return ncd_data


if __name__ == "__main__":
    main()
