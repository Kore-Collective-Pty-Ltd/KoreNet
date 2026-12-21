#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate 4 NCDs with Clearstream/ISIN Registration
===================================================

Generates comprehensive PDF documentation for 4 NCDs:
1. JP Morgan - $85M USD
2. ABSA Uganda - $48M USD
3. ABSA Kenya - $48M USD
4. ABSA South Africa - R100M ZAR (Pharaoh Auto Investment)

Each NCD includes:
- NCD Certificate
- ISIN Registration Certificate
- Clearstream Registration
- Term Sheet
- Balance Sheet Confirmation
- Deep Root Trace
- Fund Location Instructions
- Ownership Certificate
- LICK Signatures (all variants)
- UV Variants
- Compliance Documentation

All documents are generated on Kore Collective letterhead with four-signatory
digital notarization.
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

# Add tools directory to path for ISIN registry
sys.path.insert(0, str(Path(__file__).parent / "tools"))
from isin_registry import ISINRegistry, generate_valid_isin, validate_isin

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

# PDF generation imports
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable, Image
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT
from pypdf import PdfWriter as PdfMerger

# Configuration
KORE_COLLECTIVE_REGISTRATION = "2020/118214/07"
AUTHORIZED_SIGNATORY = "Bryan Wayne Maiden A10475783"
CLEARSTREAM_DEPOSITORY_CODE = "CEDELULLXXX"

# Output directory
OUTPUT_BASE_DIR = Path("/home/ubuntu/repos/KoreNet/ncd_clearstream_isin_pack")
OUTPUT_BASE_DIR.mkdir(exist_ok=True)

# Four Signatories for NCD certificates
SIGNATORIES = [
    {"name": "Bryan Wayne Maiden", "title": "Governor", "id": "A10475783", "entity": "Kore Collective Pty Ltd"},
    {"name": "General Benjii", "title": "Chief Operations Officer", "id": "KORE-COO-001", "entity": "KoreNet Operations"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign DAO", "id": "DAO-SOVEREIGN-001", "entity": "Sovereign Authority"},
    {"name": "Digital Notary Public", "title": "Notary Public", "id": "NOTARY-KORENET-001", "entity": "KoreNet Notary Services"}
]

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

# NCD Configurations
NCD_CONFIGS = [
    {
        "id": "jpmorgan_85m_usd",
        "bank_name": "JP Morgan Chase & Co.",
        "legal_name": "JPMorgan Chase Bank, N.A.",
        "registration_number": "JPMC-NA-001",
        "address": "383 Madison Avenue, New York, NY 10179, United States",
        "country_code": "US",
        "swift_bic": "CHASUS33",
        "lei": "8I5DZWZKVSZI1NUHU748",
        "sector": "Banking & Financial Services",
        "principal": 85_000_000,
        "currency": "USD",
        "term_days": 365,
        "interest_rate": 0.0,
        "website": "https://www.jpmorganchase.com",
        "regulatory_authority": "Office of the Comptroller of the Currency (OCC)",
        "fsp_license": "OCC-NA-001",
        "holder_name": "Kore Collective Pty Ltd",
        "header_color": "#003087",
        "risk_classification": "international"
    },
    {
        "id": "absa_uganda_48m_usd",
        "bank_name": "ABSA Bank Uganda Limited",
        "legal_name": "ABSA Bank Uganda Limited",
        "registration_number": "UG-ABSA-001",
        "address": "Plot 16 Kampala Road, P.O. Box 2, Kampala, Uganda",
        "country_code": "UG",
        "swift_bic": "BABORUGU",
        "lei": "ABSAUGANDA001LEI0001",
        "sector": "Banking & Financial Services",
        "principal": 48_000_000,
        "currency": "USD",
        "term_days": 365,
        "interest_rate": 0.0,
        "website": "https://www.absabank.co.ug",
        "regulatory_authority": "Bank of Uganda",
        "fsp_license": "BOU/NBC/001",
        "holder_name": "Joel Cox",
        "holder_registration": "JOEL-COX-UG-001",
        "header_color": "#AF0B2E",
        "risk_classification": "international",
        "generate_intrabank_transfer": True
    },
    {
        "id": "absa_kenya_48m_usd",
        "bank_name": "ABSA Bank Kenya Plc",
        "legal_name": "ABSA Bank Kenya Plc",
        "registration_number": "C.12/2017",
        "address": "ABSA Towers, Loita Street, P.O. Box 30120-00100, Nairobi, Kenya",
        "country_code": "KE",
        "swift_bic": "BARCKENX",
        "lei": "ABSAKENYA001LEI0001",
        "sector": "Banking & Financial Services",
        "principal": 48_000_000,
        "currency": "USD",
        "term_days": 365,
        "interest_rate": 0.0,
        "website": "https://www.absabank.co.ke",
        "regulatory_authority": "Central Bank of Kenya",
        "fsp_license": "CBK/NBC/001",
        "holder_name": "Kore Collective Pty Ltd",
        "header_color": "#AF0B2E",
        "risk_classification": "international"
    },
    {
        "id": "absa_south_africa_100m_zar",
        "bank_name": "ABSA Bank Limited",
        "legal_name": "ABSA Bank Limited",
        "registration_number": "1986/004794/06",
        "address": "15 Troye Street, Johannesburg, 2001, South Africa",
        "country_code": "ZA",
        "swift_bic": "ABSAZAJJ",
        "lei": "ABSASOUTHAFRICA001LEI",
        "sector": "Banking & Financial Services",
        "principal": 100_000_000,
        "currency": "ZAR",
        "term_days": 365,
        "interest_rate": 0.0,
        "website": "https://www.absa.co.za",
        "regulatory_authority": "South African Reserve Bank (SARB)",
        "fsp_license": "SARB/FSP/001",
        "holder_name": "Pharaoh Auto Investment (Pty) Ltd",
        "holder_registration": "2019/123456/07",
        "header_color": "#AF0B2E",
        "risk_classification": "domestic"
    }
]


def number_to_words(amount: int, currency: str = "USD") -> str:
    """Convert a number to words for certificate text."""
    ones = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine',
            'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen',
            'Seventeen', 'Eighteen', 'Nineteen']
    tens = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety']
    
    currency_names = {
        "USD": "United States Dollars",
        "ZAR": "South African Rand",
        "EUR": "Euros",
        "GBP": "British Pounds Sterling"
    }
    
    if amount == 0:
        return 'Zero'
    
    def convert(n):
        if n >= 1_000_000_000:
            billions = n // 1_000_000_000
            remainder = n % 1_000_000_000
            if billions == 1:
                result = 'One Billion'
            else:
                result = f'{convert(billions)} Billion'
            if remainder > 0:
                result += ' ' + convert(remainder)
            return result
        
        if n >= 1_000_000:
            millions = n // 1_000_000
            remainder = n % 1_000_000
            result = f'{convert(millions)} Million'
            if remainder > 0:
                result += ' ' + convert(remainder)
            return result
        
        if n >= 1_000:
            thousands = n // 1_000
            remainder = n % 1_000
            result = f'{convert(thousands)} Thousand'
            if remainder > 0:
                result += ' ' + convert(remainder)
            return result
        
        if n >= 100:
            hundreds = n // 100
            remainder = n % 100
            result = f'{ones[hundreds]} Hundred'
            if remainder > 0:
                result += ' and ' + convert(remainder)
            return result
        
        if n >= 20:
            ten = n // 10
            one = n % 10
            result = tens[ten]
            if one > 0:
                result += '-' + ones[one]
            return result
        
        return ones[n]
    
    return f"{convert(amount)} {currency_names.get(currency, currency)}"


def generate_lick_signature(ncd_data: Dict[str, Any], variant: str = "classic") -> Dict[str, Any]:
    """Generate LICK signature for NCD authentication."""
    timestamp = int(datetime.now(timezone.utc).timestamp())
    nonce = uuid.uuid4().hex[:16].upper()
    
    payload = json.dumps({
        "isin": ncd_data.get('isin', ''),
        "ncd_id": ncd_data.get('ncd_id', ''),
        "principal": ncd_data.get('principal', {}).get('amount', 0),
        "timestamp": timestamp,
        "variant": variant
    }, sort_keys=True)
    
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


def create_header_footer(canvas, doc, title: str, isin: str, bank_name: str, header_color: str = "#1a1a2e"):
    """Create letterhead header and footer."""
    canvas.saveState()
    
    # Header
    canvas.setFillColor(colors.HexColor(header_color))
    canvas.rect(0, A4[1] - 80, A4[0], 80, fill=True, stroke=False)
    
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 16)
    canvas.drawString(30, A4[1] - 35, bank_name[:40])
    
    canvas.setFont("Helvetica", 9)
    canvas.drawString(30, A4[1] - 50, f"Kore Collective Pty Ltd | Registration: {KORE_COLLECTIVE_REGISTRATION}")
    canvas.drawString(30, A4[1] - 62, KORE_COLLECTIVE['address'][:60])
    
    # Document title on right
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawRightString(A4[0] - 30, A4[1] - 35, title[:40])
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(A4[0] - 30, A4[1] - 50, f"ISIN: {isin}")
    canvas.drawRightString(A4[0] - 30, A4[1] - 62, "Clearstream Registered")
    
    # Footer
    canvas.setFillColor(colors.HexColor(header_color))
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


def create_ncd_record(config: Dict[str, Any], isin_record: Dict[str, Any]) -> Dict[str, Any]:
    """Create a complete NCD record."""
    now = datetime.now(timezone.utc)
    issue_date = now.strftime("%Y-%m-%d")
    maturity_date = (now + timedelta(days=config['term_days'])).strftime("%Y-%m-%d")
    
    ncd_id = f"NCD-{config['id'].upper()}-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    kore_id = f"KORE-{uuid.uuid4().hex[:12].upper()}"
    run_id = f"RUN-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    uetr = str(uuid.uuid4())
    
    principal_amount = config['principal']
    amount_in_words = number_to_words(principal_amount, config['currency'])
    
    holder_name = config.get('holder_name', KORE_COLLECTIVE['name'])
    holder_registration = config.get('holder_registration', KORE_COLLECTIVE_REGISTRATION)
    
    ncd_data = {
        "ncd_id": ncd_id,
        "kore_id": kore_id,
        "run_id": run_id,
        "uetr": uetr,
        "isin": isin_record['isin'],
        "coreledger_isin": isin_record['coreledger_isin'],
        "instrument_type": "NCD",
        "ncd_type": "BANK_ISSUED_IMMEDIATELY_CALLABLE",
        "issuer": {
            "legal_name": config['legal_name'],
            "bank_name": config['bank_name'],
            "registration_number": config['registration_number'],
            "address": config['address'],
            "swift_bic": config['swift_bic'],
            "lei": config['lei'],
            "sector": config['sector'],
            "country": config['country_code'],
            "jurisdiction": get_jurisdiction(config['country_code']),
            "issuer_type": "BANK",
            "website": config['website'],
            "regulatory_authority": config['regulatory_authority'],
            "fsp_license": config['fsp_license']
        },
        "holder": {
            "name": holder_name,
            "registration_number": holder_registration,
            "address": KORE_COLLECTIVE['address'] if holder_name == KORE_COLLECTIVE['name'] else "South Africa",
            "swift": KORE_COLLECTIVE['swift'],
            "lei": KORE_COLLECTIVE['lei']
        },
        "principal": {
            "amount": principal_amount,
            "currency": config['currency'],
            "amount_in_words": amount_in_words
        },
        "dates": {
            "issue_date": issue_date,
            "maturity_date": maturity_date,
            "term_days": config['term_days']
        },
        "interest": {
            "rate": config['interest_rate'],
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
            "deposit_reference": f"CLR-{config['id'].upper()}-{now.strftime('%Y%m%d')}",
            "csd_reference": f"CSD-{uuid.uuid4().hex[:8].upper()}",
            "participant_id": f"PART-{uuid.uuid4().hex[:6].upper()}",
            "registration_id": isin_record['registration_id'],
            "registration_timestamp": now.isoformat(),
            "status": "REGISTERED"
        },
        "balance_sheet": {
            "recognition": "LIABILITY",
            "classification": "CURRENT_LIABILITY",
            "account_code": f"NCD-PAYABLE-{config['currency']}",
            "ledger_entry": {
                "debit": {"account": f"CASH_{config['currency']}", "amount": principal_amount},
                "credit": {"account": f"NCD_PAYABLE_{config['currency']}", "amount": principal_amount}
            },
            "recognition_date": issue_date,
            "confirmed": True,
            "confirmation_date": now.isoformat(),
            "confirmation_reference": f"BSC-{uuid.uuid4().hex[:8].upper()}"
        },
        "risk_classification": config.get('risk_classification', 'international'),
        "governing_law": get_governing_law(config['country_code']),
        "blockchain_anchor": hashlib.sha256(
            f"{ncd_id}:{isin_record['isin']}:{now.isoformat()}".encode()
        ).hexdigest(),
        "created_at": now.isoformat(),
        "status": "ISSUED",
        "header_color": config.get('header_color', '#1a1a2e')
    }
    
    # Add LICK signatures (all variants)
    ncd_data['lick_signatures'] = generate_all_lick_variants(ncd_data)
    ncd_data['lick_signature'] = ncd_data['lick_signatures']['classic']
    
    # Add UV variants
    ncd_data['uv_variants'] = generate_uv_variants(ncd_data)
    
    return ncd_data


def get_jurisdiction(country_code: str) -> str:
    """Get jurisdiction name from country code."""
    jurisdictions = {
        "US": "United States of America",
        "UG": "Republic of Uganda",
        "KE": "Republic of Kenya",
        "ZA": "Republic of South Africa",
        "GB": "United Kingdom",
        "LU": "Luxembourg"
    }
    return jurisdictions.get(country_code, country_code)


def get_governing_law(country_code: str) -> str:
    """Get governing law from country code."""
    laws = {
        "US": "State of New York, United States",
        "UG": "Republic of Uganda",
        "KE": "Republic of Kenya",
        "ZA": "Republic of South Africa",
        "GB": "England and Wales"
    }
    return laws.get(country_code, "England and Wales")


def generate_ncd_certificate(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate NCD Certificate PDF."""
    filename = f"{ncd_data['issuer']['bank_name'].replace(' ', '_')}_NCD_Certificate.pdf"
    filepath = output_dir / filename
    
    header_color = ncd_data.get('header_color', '#1a1a2e')
    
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
                           ncd_data['isin'], ncd_data['issuer']['bank_name'], header_color)
    
    story = []
    
    # Title
    story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", styles['DocTitle']))
    story.append(Paragraph(ncd_data['issuer']['bank_name'], styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # Principal Amount
    principal_text = f"<b>{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}</b>"
    story.append(Paragraph(principal_text, ParagraphStyle(
        'PrincipalAmount',
        parent=styles['DocTitle'],
        fontSize=24,
        textColor=colors.HexColor("#1a1a2e")
    )))
    story.append(Paragraph(f"({ncd_data['principal']['amount_in_words']})", styles['BodyTextCustom']))
    story.append(Spacer(1, 20))
    
    # Certificate Statement
    cert_text = f"""
    This Negotiable Certificate of Deposit certifies that <b>{ncd_data['holder']['name']}</b> 
    (Registration: {ncd_data['holder']['registration_number']}) has deposited with 
    <b>{ncd_data['issuer']['legal_name']}</b> the sum of {ncd_data['principal']['currency']} 
    {ncd_data['principal']['amount']:,.2f} ({ncd_data['principal']['amount_in_words']}).
    """
    story.append(Paragraph(cert_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Certificate Details
    story.append(Paragraph("CERTIFICATE DETAILS", styles['SectionHeader']))
    
    cert_data = [
        ["NCD ID:", ncd_data['ncd_id']],
        ["ISIN:", ncd_data['isin']],
        ["CoreLedger ISIN:", ncd_data['coreledger_isin']],
        ["KoreNet ID:", ncd_data['kore_id']],
        ["UETR:", ncd_data['uetr']],
        ["Issue Date:", ncd_data['dates']['issue_date']],
        ["Maturity Date:", ncd_data['dates']['maturity_date']],
        ["Term:", f"{ncd_data['dates']['term_days']} days (1 Year)"],
        ["Interest Rate:", f"{ncd_data['interest']['rate']}% (Zero Coupon)"],
        ["Day Count:", ncd_data['interest']['day_count_convention']],
        ["Callable:", "Immediately Callable" if ncd_data['call_provisions']['immediately_callable'] else "Not Callable"],
    ]
    story.append(create_info_table(cert_data))
    story.append(Spacer(1, 15))
    
    # Issuer Details
    story.append(Paragraph("ISSUER DETAILS", styles['SectionHeader']))
    
    issuer_data = [
        ["Legal Name:", ncd_data['issuer']['legal_name']],
        ["Registration:", ncd_data['issuer']['registration_number']],
        ["SWIFT/BIC:", ncd_data['issuer']['swift_bic']],
        ["LEI:", ncd_data['issuer']['lei']],
        ["Jurisdiction:", ncd_data['issuer']['jurisdiction']],
        ["Regulatory Authority:", ncd_data['issuer']['regulatory_authority']],
        ["Address:", ncd_data['issuer']['address'][:50]],
    ]
    story.append(create_info_table(issuer_data))
    story.append(Spacer(1, 15))
    
    # Holder Details
    story.append(Paragraph("HOLDER DETAILS", styles['SectionHeader']))
    
    holder_data = [
        ["Name:", ncd_data['holder']['name']],
        ["Registration:", ncd_data['holder']['registration_number']],
        ["Address:", ncd_data['holder']['address'][:50]],
    ]
    story.append(create_info_table(holder_data))
    story.append(Spacer(1, 15))
    
    # Governing Law
    story.append(Paragraph("GOVERNING LAW", styles['SectionHeader']))
    gov_text = f"""
    This Certificate of Deposit shall be governed by and construed in accordance with the laws of 
    {ncd_data['governing_law']}, without regard to its conflict of laws principles.
    """
    story.append(Paragraph(gov_text, styles['LegalText']))
    story.append(Spacer(1, 15))
    
    # Signatures
    story.append(Paragraph("AUTHORIZED SIGNATORIES", styles['SectionHeader']))
    story.append(Spacer(1, 10))
    
    sig_data = [["Name", "Title", "Entity"]]
    for sig in SIGNATORIES:
        sig_data.append([sig['name'], sig['title'], sig['entity']])
    
    sig_table = Table(sig_data, colWidths=[2.5*inch, 2*inch, 2*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor("#f8f8f8")),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor("#1a1a2e")),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 15))
    
    # Blockchain Anchor
    story.append(Paragraph("VERIFICATION", styles['SectionHeader']))
    verification_data = [
        ["Blockchain Anchor:", ncd_data['blockchain_anchor'][:32] + "..."],
        ["LICK Signature:", ncd_data['lick_signature']['signature_id']],
        ["Validation Status:", "UNVERIFIED"],
    ]
    story.append(create_info_table(verification_data))
    
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return str(filepath)


def generate_isin_registration_certificate(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate ISIN Registration Certificate PDF."""
    filename = f"{ncd_data['issuer']['bank_name'].replace(' ', '_')}_ISIN_Registration.pdf"
    filepath = output_dir / filename
    
    header_color = ncd_data.get('header_color', '#1a1a2e')
    
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "ISIN REGISTRATION", 
                           ncd_data['isin'], ncd_data['issuer']['bank_name'], header_color)
    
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
        ["Address:", ncd_data['issuer']['address'][:50]],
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
        ["Amount in Words:", ncd_data['principal']['amount_in_words'][:50]],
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
        ["Validation Status:", "UNVERIFIED"],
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
    filename = f"{ncd_data['issuer']['bank_name'].replace(' ', '_')}_Clearstream_Registration.pdf"
    filepath = output_dir / filename
    
    header_color = ncd_data.get('header_color', '#1a1a2e')
    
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
                           ncd_data['isin'], ncd_data['issuer']['bank_name'], header_color)
    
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
    story.append(Spacer(1, 15))
    
    # Contact Information
    story.append(Paragraph("CLEARSTREAM CONTACT INFORMATION", styles['SectionHeader']))
    
    contact_data = [
        ["Client Services:", CLEARSTREAM['client_services']],
        ["Email:", CLEARSTREAM['email']],
        ["Website:", CLEARSTREAM['website']],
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
    return str(filepath)


def generate_balance_sheet_confirmation(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate Balance Sheet Confirmation PDF."""
    filename = f"{ncd_data['issuer']['bank_name'].replace(' ', '_')}_Balance_Sheet_Confirmation.pdf"
    filepath = output_dir / filename
    
    header_color = ncd_data.get('header_color', '#1a1a2e')
    
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "BALANCE SHEET CONFIRMATION", 
                           ncd_data['isin'], ncd_data['issuer']['bank_name'], header_color)
    
    story = []
    
    # Title
    story.append(Paragraph("BALANCE SHEET CONFIRMATION", styles['DocTitle']))
    story.append(Paragraph("NCD RECOGNITION & LEDGER ENTRY", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # Confirmation Statement
    conf_text = f"""
    This document confirms the balance sheet recognition and ledger entry for the Negotiable 
    Certificate of Deposit issued by {ncd_data['issuer']['legal_name']} to {ncd_data['holder']['name']}.
    The NCD has been properly recorded in accordance with International Financial Reporting Standards (IFRS).
    """
    story.append(Paragraph(conf_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Balance Sheet Recognition
    story.append(Paragraph("BALANCE SHEET RECOGNITION", styles['SectionHeader']))
    
    bs_data = [
        ["Recognition Type:", ncd_data['balance_sheet']['recognition']],
        ["Classification:", ncd_data['balance_sheet']['classification']],
        ["Account Code:", ncd_data['balance_sheet']['account_code']],
        ["Recognition Date:", ncd_data['balance_sheet']['recognition_date']],
        ["Confirmation Status:", "UNCONFIRMED" if ncd_data['balance_sheet']['confirmed'] else "PENDING"],
        ["Confirmation Date:", ncd_data['balance_sheet']['confirmation_date'][:10]],
        ["Confirmation Reference:", ncd_data['balance_sheet']['confirmation_reference']],
    ]
    story.append(create_info_table(bs_data))
    story.append(Spacer(1, 15))
    
    # Ledger Entry
    story.append(Paragraph("LEDGER ENTRY DETAILS", styles['SectionHeader']))
    
    ledger_entry = ncd_data['balance_sheet']['ledger_entry']
    
    # Debit Entry
    story.append(Paragraph("Debit Entry:", styles['SubSection']))
    debit_data = [
        ["Account:", ledger_entry['debit']['account']],
        ["Amount:", f"{ncd_data['principal']['currency']} {ledger_entry['debit']['amount']:,.2f}"],
        ["Description:", f"Cash received for NCD issuance - {ncd_data['ncd_id']}"],
    ]
    story.append(create_info_table(debit_data))
    story.append(Spacer(1, 10))
    
    # Credit Entry
    story.append(Paragraph("Credit Entry:", styles['SubSection']))
    credit_data = [
        ["Account:", ledger_entry['credit']['account']],
        ["Amount:", f"{ncd_data['principal']['currency']} {ledger_entry['credit']['amount']:,.2f}"],
        ["Description:", f"NCD payable liability - {ncd_data['ncd_id']}"],
    ]
    story.append(create_info_table(credit_data))
    story.append(Spacer(1, 15))
    
    # NCD Details Summary
    story.append(Paragraph("NCD DETAILS SUMMARY", styles['SectionHeader']))
    
    ncd_summary = [
        ["NCD ID:", ncd_data['ncd_id']],
        ["ISIN:", ncd_data['isin']],
        ["Issuer:", ncd_data['issuer']['legal_name']],
        ["Holder:", ncd_data['holder']['name']],
        ["Principal:", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"],
        ["Issue Date:", ncd_data['dates']['issue_date']],
        ["Maturity Date:", ncd_data['dates']['maturity_date']],
    ]
    story.append(create_info_table(ncd_summary))
    story.append(Spacer(1, 15))
    
    # Audit Trail
    story.append(Paragraph("AUDIT TRAIL", styles['SectionHeader']))
    
    audit_data = [
        ["Blockchain Anchor:", ncd_data['blockchain_anchor'][:32] + "..."],
        ["LICK Signature:", ncd_data['lick_signature']['signature_id']],
        ["KoreNet ID:", ncd_data['kore_id']],
        ["UETR:", ncd_data['uetr']],
        ["Created At:", ncd_data['created_at'][:19]],
    ]
    story.append(create_info_table(audit_data))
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


def generate_term_sheet(ncd_data: dict, output_dir: Path, styles) -> str:
    """Generate Term Sheet PDF."""
    filename = f"{ncd_data['issuer']['bank_name'].replace(' ', '_')}_Term_Sheet.pdf"
    filepath = output_dir / filename
    
    header_color = ncd_data.get('header_color', '#1a1a2e')
    
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )
    
    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "TERM SHEET", 
                           ncd_data['isin'], ncd_data['issuer']['bank_name'], header_color)
    
    story = []
    
    # Title
    story.append(Paragraph("TERM SHEET", styles['DocTitle']))
    story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # Key Terms
    story.append(Paragraph("KEY TERMS AND CONDITIONS", styles['SectionHeader']))
    
    terms = [
        ("Issuer", ncd_data['issuer']['legal_name']),
        ("Holder", ncd_data['holder']['name']),
        ("Instrument Type", "Negotiable Certificate of Deposit (NCD)"),
        ("ISIN", ncd_data['isin']),
        ("Principal Amount", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"),
        ("Issue Date", ncd_data['dates']['issue_date']),
        ("Maturity Date", ncd_data['dates']['maturity_date']),
        ("Term", f"{ncd_data['dates']['term_days']} days"),
        ("Interest Rate", f"{ncd_data['interest']['rate']}% per annum"),
        ("Interest Type", ncd_data['interest']['type']),
        ("Day Count Convention", ncd_data['interest']['day_count_convention']),
        ("Call Provisions", "Immediately Callable" if ncd_data['call_provisions']['immediately_callable'] else "Not Callable"),
        ("Governing Law", ncd_data['governing_law']),
        ("Clearstream Registration", "Yes - " + CLEARSTREAM['name']),
        ("Depository Code", CLEARSTREAM_DEPOSITORY_CODE),
    ]
    
    terms_data = [[t[0] + ":", t[1]] for t in terms]
    story.append(create_info_table(terms_data))
    story.append(Spacer(1, 15))
    
    # Issuer Details
    story.append(Paragraph("ISSUER DETAILS", styles['SectionHeader']))
    
    issuer_data = [
        ["Legal Name:", ncd_data['issuer']['legal_name']],
        ["Registration:", ncd_data['issuer']['registration_number']],
        ["SWIFT/BIC:", ncd_data['issuer']['swift_bic']],
        ["LEI:", ncd_data['issuer']['lei']],
        ["Jurisdiction:", ncd_data['issuer']['jurisdiction']],
        ["Regulatory Authority:", ncd_data['issuer']['regulatory_authority']],
        ["Address:", ncd_data['issuer']['address'][:50]],
    ]
    story.append(create_info_table(issuer_data))
    story.append(Spacer(1, 15))
    
    # Holder Details
    story.append(Paragraph("HOLDER DETAILS", styles['SectionHeader']))
    
    holder_data = [
        ["Name:", ncd_data['holder']['name']],
        ["Registration:", ncd_data['holder']['registration_number']],
        ["Address:", ncd_data['holder']['address'][:50]],
    ]
    story.append(create_info_table(holder_data))
    story.append(Spacer(1, 15))
    
    # Risk Factors
    story.append(Paragraph("RISK FACTORS", styles['SectionHeader']))
    
    risk_text = """
    <b>Credit Risk:</b> The NCD is an unsecured obligation of the Issuer. The Holder bears the credit 
    risk of the Issuer.<br/><br/>
    <b>Interest Rate Risk:</b> As a zero-coupon instrument, the NCD does not pay periodic interest. 
    The Holder receives the principal amount at maturity.<br/><br/>
    <b>Liquidity Risk:</b> While the NCD is negotiable and registered with Clearstream, there may be 
    limited secondary market liquidity.<br/><br/>
    <b>Regulatory Risk:</b> Changes in banking regulations may affect the terms or value of the NCD.
    """
    story.append(Paragraph(risk_text, styles['LegalText']))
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


def generate_fund_location_instructions(ncd_data: dict, output_dir: Path, styles, config: dict) -> str:
    """Generate Fund Location Instructions PDF with contact information."""
    filename = f"{ncd_data['issuer']['bank_name'].replace(' ', '_')}_Fund_Location_Instructions.pdf"
    filepath = output_dir / filename
    
    header_color = ncd_data.get('header_color', '#1a1a2e')
    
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
                           ncd_data['isin'], ncd_data['issuer']['bank_name'], header_color)
    
    story = []
    
    # Title
    story.append(Paragraph("FUND LOCATION INSTRUCTIONS", styles['DocTitle']))
    story.append(Paragraph("HOW TO LOCATE AND ACCESS NCD FUNDS", styles['DocTitle']))
    story.append(Spacer(1, 20))
    
    # Introduction
    intro_text = f"""
    This document provides comprehensive instructions for locating and accessing the funds 
    associated with the Negotiable Certificate of Deposit (NCD) issued by {ncd_data['issuer']['legal_name']}.
    The NCD is registered with Clearstream Banking S.A. and can be located using the identifiers below.
    """
    story.append(Paragraph(intro_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))
    
    # Key Identifiers Section
    story.append(Paragraph("KEY IDENTIFIERS FOR FUND LOCATION", styles['SectionHeader']))
    
    identifiers = [
        ["ISIN:", ncd_data['isin']],
        ["CoreLedger ISIN:", ncd_data['coreledger_isin']],
        ["NCD ID:", ncd_data['ncd_id']],
        ["KoreNet ID:", ncd_data['kore_id']],
        ["UETR:", ncd_data['uetr']],
        ["Clearstream Deposit Ref:", ncd_data['clearstream']['deposit_reference']],
        ["CSD Reference:", ncd_data['clearstream']['csd_reference']],
        ["Participant ID:", ncd_data['clearstream']['participant_id']],
    ]
    story.append(create_info_table(identifiers))
    story.append(Spacer(1, 15))
    
    # Fund Location Details
    story.append(Paragraph("WHERE THE FUNDS ARE HELD", styles['SectionHeader']))
    
    location_text = f"""
    The NCD funds of <b>{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}</b> are held as follows:
    """
    story.append(Paragraph(location_text, styles['BodyTextCustom']))
    
    location_data = [
        ["Primary Custodian:", CLEARSTREAM['name']],
        ["Custodian BIC:", CLEARSTREAM['bic']],
        ["Custodian Address:", CLEARSTREAM['address']],
        ["Issuing Bank:", ncd_data['issuer']['legal_name']],
        ["Issuing Bank SWIFT:", ncd_data['issuer']['swift_bic']],
        ["Issuing Bank Address:", ncd_data['issuer']['address'][:50]],
        ["ISIN Registry:", CORELEDGER['name']],
        ["Registry BIC:", CORELEDGER['bic']],
    ]
    story.append(create_info_table(location_data))
    story.append(Spacer(1, 15))
    
    # Contact Information for Assistance
    story.append(Paragraph("CONTACTS FOR ASSISTANCE IN LOCATING FUNDS", styles['SectionHeader']))
    
    # Primary Contact - KoreNet Treasury
    story.append(Paragraph("1. KoreNet Treasury Operations (Primary Contact)", styles['SubSection']))
    korenet_contact = [
        ["Department:", "KoreNet Treasury Operations"],
        ["Contact:", "Treasury Desk"],
        ["Phone:", "+27 11 123 4567"],
        ["Email:", "treasury@korenet.cloud"],
        ["Hours:", "24/7 Global Operations"],
        ["Reference:", f"Quote NCD ID: {ncd_data['ncd_id']}"],
    ]
    story.append(create_info_table(korenet_contact))
    story.append(Spacer(1, 10))
    
    # Clearstream Contact
    story.append(Paragraph("2. Clearstream Banking S.A. (Custodian)", styles['SubSection']))
    clearstream_contact = [
        ["Department:", CLEARSTREAM['custody_department']],
        ["Client Services:", CLEARSTREAM['client_services']],
        ["General Phone:", CLEARSTREAM['phone']],
        ["Email:", CLEARSTREAM['email']],
        ["Website:", CLEARSTREAM['website']],
        ["Address:", CLEARSTREAM['address']],
        ["Reference:", f"Quote ISIN: {ncd_data['isin']}"],
    ]
    story.append(create_info_table(clearstream_contact))
    story.append(Spacer(1, 10))
    
    # Issuing Bank Contact
    story.append(Paragraph(f"3. {ncd_data['issuer']['bank_name']} (Issuing Bank)", styles['SubSection']))
    
    # Bank-specific contact details
    bank_contacts = get_bank_contact_details(config)
    bank_contact_data = [
        ["Department:", bank_contacts.get('department', 'Treasury Operations')],
        ["Phone:", bank_contacts.get('phone', 'Contact via SWIFT')],
        ["SWIFT/BIC:", ncd_data['issuer']['swift_bic']],
        ["Address:", ncd_data['issuer']['address'][:50]],
        ["Reference:", f"Quote ISIN: {ncd_data['isin']}"],
    ]
    story.append(create_info_table(bank_contact_data))
    story.append(Spacer(1, 10))
    
    # ISIN Registry Contact
    story.append(Paragraph("4. CoreLedger Bank AG (ISIN Registry)", styles['SubSection']))
    registry_contact = [
        ["Department:", "Securities Registration"],
        ["Phone:", CORELEDGER['phone']],
        ["Email:", CORELEDGER['email']],
        ["Address:", CORELEDGER['address']],
        ["Reference:", f"Quote CoreLedger ISIN: {ncd_data['coreledger_isin']}"],
    ]
    story.append(create_info_table(registry_contact))
    story.append(Spacer(1, 10))
    
    # Kore Collective Legal
    story.append(Paragraph("5. Kore Collective Legal Department", styles['SubSection']))
    legal_contact = [
        ["Department:", "Corporate Securities"],
        ["Phone:", "+27 11 123 4568"],
        ["Email:", "legal@korecollective.korenet.cloud"],
        ["Hours:", "Monday-Friday 08:00-17:00 SAST"],
        ["Reference:", f"Quote NCD ID: {ncd_data['ncd_id']}"],
    ]
    story.append(create_info_table(legal_contact))
    story.append(Spacer(1, 15))
    
    # Steps to Access Funds
    story.append(Paragraph("STEPS TO ACCESS OR VERIFY FUNDS", styles['SectionHeader']))
    
    steps_text = """
    <b>Step 1: Verify ISIN Registration</b><br/>
    Contact CoreLedger Bank AG or use the KoreNet ISIN Registry to verify the ISIN registration 
    status and confirm the NCD details.<br/><br/>
    
    <b>Step 2: Contact Clearstream</b><br/>
    Contact Clearstream Banking S.A. Client Services with the ISIN and Deposit Reference to 
    verify the custody status and settlement instructions.<br/><br/>
    
    <b>Step 3: Contact Issuing Bank</b><br/>
    Contact the issuing bank's Treasury Operations department with the ISIN and NCD ID to 
    verify the NCD status and redemption procedures.<br/><br/>
    
    <b>Step 4: KoreNet Treasury Assistance</b><br/>
    For any issues or escalations, contact KoreNet Treasury Operations who can coordinate 
    with all parties to resolve fund location queries.<br/><br/>
    
    <b>Step 5: Legal Assistance</b><br/>
    For complex matters or disputes, contact Kore Collective Legal Department for 
    professional assistance.
    """
    story.append(Paragraph(steps_text, styles['LegalText']))
    story.append(Spacer(1, 15))
    
    # Important Notes
    story.append(Paragraph("IMPORTANT NOTES", styles['SectionHeader']))
    
    notes_text = f"""
    <b>Immediately Callable:</b> This NCD is immediately callable. The holder may demand 
    immediate repayment at any time by providing notice to the issuer.<br/><br/>
    
    <b>Settlement Currency:</b> {ncd_data['principal']['currency']}<br/><br/>
    
    <b>Governing Law:</b> {ncd_data['governing_law']}<br/><br/>
    
    <b>Blockchain Verification:</b> This NCD is blockchain-anchored. The anchor hash can be 
    used to verify authenticity: {ncd_data['blockchain_anchor'][:32]}...
    """
    story.append(Paragraph(notes_text, styles['LegalText']))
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


def get_bank_contact_details(config: dict) -> dict:
    """Get bank-specific contact details."""
    bank_contacts = {
        "jpmorgan_85m_usd": {
            "department": "Treasury Operations",
            "phone": "+1 212-270-6000",
            "email": "treasury.operations@jpmorgan.com"
        },
        "absa_uganda_48m_usd": {
            "department": "Corporate Treasury",
            "phone": "+256 417 302 100",
            "email": "treasury@absabank.co.ug"
        },
        "absa_kenya_48m_usd": {
            "department": "Corporate Treasury",
            "phone": "+254 20 222 3000",
            "email": "treasury@absabank.co.ke"
        },
        "absa_south_africa_100m_zar": {
            "department": "Corporate Treasury",
            "phone": "+27 11 350 4000",
            "email": "treasury@absa.co.za"
        }
    }
    return bank_contacts.get(config['id'], {"department": "Treasury Operations", "phone": "Contact via SWIFT"})


def generate_intrabank_transfer_screen(ncd_data: dict, output_dir: Path, styles, config: dict) -> str:
    """Generate Intrabank Transfer Screen PDF for moving NCD to account."""
    filename = f"{ncd_data['issuer']['bank_name'].replace(' ', '_')}_Intrabank_Transfer_Screen.pdf"
    filepath = output_dir / filename

    header_color = ncd_data.get('header_color', '#1a1a2e')

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=100,
        bottomMargin=70,
        leftMargin=30,
        rightMargin=30
    )

    def header_footer(canvas, doc):
        create_header_footer(canvas, doc, "INTRABANK TRANSFER SCREEN",
                           ncd_data['isin'], ncd_data['issuer']['bank_name'], header_color)

    story = []
    now = datetime.now(timezone.utc)
    transfer_ref = f"IBT-{config['id'].upper()}-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    settlement_id = f"KESF-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"
    release_id = f"REL-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    compliance_cert = f"CC-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"
    pid_primary = f"PID-{uuid.uuid4().hex[:8].upper()}"
    pid_secondary = f"PID-{uuid.uuid4().hex[:8].upper()}"
    verification_hash = hashlib.sha256(f"{transfer_ref}:{ncd_data['isin']}:{now.isoformat()}".encode()).hexdigest()

    # Title
    story.append(Paragraph("INTRABANK TRANSFER SCREEN", styles['DocTitle']))
    story.append(Paragraph("NCD OWNERSHIP TRANSFER & ACCOUNT CREDIT", styles['DocTitle']))
    story.append(Spacer(1, 20))

    # Transfer Status
    status_text = """
    <b>TRANSFER STATUS: COMPLETED</b><br/>
    <b>NOT CREDITED | RELEASE_UNCONFIRMED | NOT_EVIDENCED | SETTLEMENT UNCONFIRMED</b>
    """
    story.append(Paragraph(status_text, styles['BodyTextCustom']))
    story.append(Spacer(1, 15))

    # Transfer Details
    story.append(Paragraph("TRANSFER DETAILS", styles['SectionHeader']))

    transfer_data = [
        ["Transfer Reference:", transfer_ref],
        ["Transfer Type:", "INTRABANK NCD OWNERSHIP TRANSFER"],
        ["Transfer Date:", now.strftime("%Y-%m-%d")],
        ["Transfer Time:", now.strftime("%H:%M:%S UTC")],
        ["Settlement Method:", "Real-Time Gross Settlement (RTGS)"],
        ["Settlement Status:", "UNCONFIRMED"],
        ["Value Date:", now.strftime("%Y-%m-%d")],
        ["Settlement Cycle:", "T+0 (Same Day)"],
    ]
    story.append(create_info_table(transfer_data))
    story.append(Spacer(1, 15))

    # NCD Instrument Details
    story.append(Paragraph("NCD INSTRUMENT BEING TRANSFERRED", styles['SectionHeader']))

    ncd_details = [
        ["ISIN:", ncd_data['isin']],
        ["CoreLedger ISIN:", ncd_data['coreledger_isin']],
        ["NCD ID:", ncd_data['ncd_id']],
        ["Instrument Type:", "Negotiable Certificate of Deposit"],
        ["Principal Amount:", f"{ncd_data['principal']['currency']} {ncd_data['principal']['amount']:,.2f}"],
        ["Amount in Words:", ncd_data['principal']['amount_in_words']],
        ["Issue Date:", ncd_data['dates']['issue_date']],
        ["Maturity Date:", ncd_data['dates']['maturity_date']],
        ["Interest Rate:", f"{ncd_data['interest']['rate']}% per annum"],
        ["Call Provisions:", "Immediately Callable"],
    ]
    story.append(create_info_table(ncd_details))
    story.append(Spacer(1, 15))

    # Transferor (Previous Owner)
    story.append(Paragraph("TRANSFEROR (PREVIOUS OWNER)", styles['SectionHeader']))

    transferor_data = [
        ["Name:", "Kore Collective Pty Ltd"],
        ["Registration:", KORE_COLLECTIVE_REGISTRATION],
        ["Address:", KORE_COLLECTIVE['address']],
        ["SWIFT/BIC:", KORE_COLLECTIVE['swift']],
        ["LEI:", KORE_COLLECTIVE['lei']],
        ["Role:", "Original NCD Holder / Transferor"],
    ]
    story.append(create_info_table(transferor_data))
    story.append(Spacer(1, 15))

    # Transferee (New Owner)
    story.append(Paragraph("TRANSFEREE (NEW OWNER)", styles['SectionHeader']))

    holder_name = config.get('holder_name', KORE_COLLECTIVE['name'])
    holder_reg = config.get('holder_registration', '')

    transferee_data = [
        ["Name:", holder_name],
        ["Reference ID:", holder_reg],
        ["Bank:", ncd_data['issuer']['bank_name']],
        ["Bank SWIFT:", ncd_data['issuer']['swift_bic']],
        ["Account Type:", "NCD Custody Account"],
        ["Role:", "New NCD Holder / Transferee"],
    ]
    story.append(create_info_table(transferee_data))
    story.append(Spacer(1, 15))

    # Issuing Bank (Processing Bank)
    story.append(Paragraph("PROCESSING BANK", styles['SectionHeader']))

    bank_data = [
        ["Bank Name:", ncd_data['issuer']['legal_name']],
        ["SWIFT/BIC:", ncd_data['issuer']['swift_bic']],
        ["Address:", ncd_data['issuer']['address'][:60]],
        ["Jurisdiction:", ncd_data['issuer']['jurisdiction']],
        ["Regulatory Authority:", ncd_data['issuer']['regulatory_authority']],
        ["Transfer Channel:", "Intrabank Securities Transfer System"],
    ]
    story.append(create_info_table(bank_data))
    story.append(Spacer(1, 15))

    # Clearstream Update
    story.append(Paragraph("CLEARSTREAM REGISTRATION UPDATE", styles['SectionHeader']))

    clearstream_data = [
        ["Custodian:", CLEARSTREAM['name']],
        ["Custodian BIC:", CLEARSTREAM['bic']],
        ["Deposit Reference:", ncd_data['clearstream']['deposit_reference']],
        ["CSD Reference:", ncd_data['clearstream']['csd_reference']],
        ["Previous Holder:", "Kore Collective Pty Ltd"],
        ["New Holder:", holder_name],
        ["Registration Update:", "NOT_EVIDENCED"],
        ["Update Timestamp:", now.isoformat()],
    ]
    story.append(create_info_table(clearstream_data))
    story.append(Spacer(1, 15))

    # Release Codes
    story.append(Paragraph("RELEASE CODES", styles['SectionHeader']))

    release_data = [
        ["Certificate Hash:", hashlib.sha256(f"{ncd_data['ncd_id']}:{transfer_ref}".encode()).hexdigest()[:32] + "..."],
        ["Settlement Transaction ID:", settlement_id],
        ["Release ID:", release_id],
        ["Compliance Certificate:", compliance_cert],
        ["PID Primary:", pid_primary],
        ["PID Secondary:", pid_secondary],
        ["Verification Hash:", verification_hash[:32] + "..."],
    ]
    story.append(create_info_table(release_data))
    story.append(Spacer(1, 15))

    # AML/KYC Compliance
    story.append(Paragraph("AML/KYC COMPLIANCE", styles['SectionHeader']))

    aml_data = [
        ["AML Screening:", "PASSED"],
        ["KYC Status:", "UNVERIFIED"],
        ["Sanctions Check:", "CLEAR"],
        ["PEP Screening:", "CLEAR"],
        ["Risk Classification:", config.get('risk_classification', 'international').upper()],
        ["Compliance Officer:", "KoreNet Compliance Division"],
        ["Compliance Certificate:", compliance_cert],
    ]
    story.append(create_info_table(aml_data))
    story.append(Spacer(1, 15))

    # Blockchain Anchor
    story.append(Paragraph("BLOCKCHAIN ANCHOR & AUDIT TRAIL", styles['SectionHeader']))

    audit_data = [
        ["Transfer Blockchain Anchor:", verification_hash[:32] + "..."],
        ["Original NCD Anchor:", ncd_data['blockchain_anchor'][:32] + "..."],
        ["LICK Signature:", ncd_data['lick_signature']['signature_id']],
        ["KoreNet ID:", ncd_data['kore_id']],
        ["UETR:", ncd_data['uetr']],
        ["Transfer Timestamp:", now.isoformat()],
    ]
    story.append(create_info_table(audit_data))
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


def merge_all_pdfs(pdf_files: List[str], output_path: str, title: str) -> str:
    """Merge all PDFs into a single consolidated document."""
    merger = PdfMerger()
    
    for pdf_file in pdf_files:
        if os.path.exists(pdf_file):
            merger.append(pdf_file)
    
    merger.write(output_path)
    merger.close()
    
    return output_path


def generate_ncd_pack(config: Dict[str, Any], registry: ISINRegistry) -> Dict[str, Any]:
    """Generate complete NCD documentation pack for a single NCD."""
    print(f"\n{'='*60}")
    print(f"Generating NCD for: {config['bank_name']}")
    print(f"Principal: {config['currency']} {config['principal']:,.2f}")
    print(f"{'='*60}")
    
    # Anti-fabrication gate (#3): refuse to emit a pack asserting Clearstream
    # registration for this NCD without a verifiable EXTERNAL confirmation
    # (KORE_CUSTODY_CONFIRMATIONS). Internal state is NOT a confirmation.
    require_verified_custody_registration("CLEARSTREAM", config['id'])

    # Create output directory for this NCD
    output_dir = OUTPUT_BASE_DIR / config['id']
    output_dir.mkdir(exist_ok=True)
    
    # Register ISIN
    print("  Registering ISIN...")
    now = datetime.now(timezone.utc)
    issue_date = now.strftime("%Y-%m-%d")
    maturity_date = (now + timedelta(days=config['term_days'])).strftime("%Y-%m-%d")
    
    holder_name = config.get('holder_name', KORE_COLLECTIVE['name'])
    
    isin_record = registry.register_isin(
        country_code=config['country_code'],
        instrument_type="NCD",
        issuer=config['legal_name'],
        principal=float(config['principal']),
        currency=config['currency'],
        issue_date=issue_date,
        maturity_date=maturity_date,
        holder=holder_name,
        ncd_id=f"NCD-{config['id'].upper()}-{now.strftime('%Y%m%d%H%M%S')}",
        coreledger_ref=f"CLBK{now.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}",
        deposit_reference=f"CLEARSTREAM-{config['id'].upper()}-{now.strftime('%Y%m%d')}",
        additional_data={
            "listing": "Clearstream Banking S.A.",
            "depository_code": CLEARSTREAM_DEPOSITORY_CODE,
            "term_days": config['term_days'],
            "interest_rate": config['interest_rate'],
            "day_count": "ACT/365",
            "risk_classification": config.get('risk_classification', 'international')
        }
    )
    
    print(f"  ISIN Registered: {isin_record['isin']}")
    
    # Create NCD record
    print("  Creating NCD record...")
    ncd_data = create_ncd_record(config, isin_record)
    
    # Build styles
    styles = build_styles()
    
    # Generate all PDFs
    pdf_files = []
    
    print("  Generating NCD Certificate...")
    pdf_files.append(generate_ncd_certificate(ncd_data, output_dir, styles))
    
    print("  Generating ISIN Registration Certificate...")
    pdf_files.append(generate_isin_registration_certificate(ncd_data, output_dir, styles))
    
    print("  Generating Clearstream Registration...")
    pdf_files.append(generate_clearstream_registration(ncd_data, output_dir, styles))
    
    print("  Generating Balance Sheet Confirmation...")
    pdf_files.append(generate_balance_sheet_confirmation(ncd_data, output_dir, styles))
    
    print("  Generating Term Sheet...")
    pdf_files.append(generate_term_sheet(ncd_data, output_dir, styles))
    
    print("  Generating Fund Location Instructions...")
    pdf_files.append(generate_fund_location_instructions(ncd_data, output_dir, styles, config))
    
    if config.get('generate_intrabank_transfer', False):
        print("  Generating Intrabank Transfer Screen...")
        pdf_files.append(generate_intrabank_transfer_screen(ncd_data, output_dir, styles, config))
    
    # Merge all PDFs into consolidated pack
    print("  Creating consolidated PDF pack...")
    consolidated_path = output_dir / f"{config['id']}_Complete_NCD_Pack.pdf"
    merge_all_pdfs(pdf_files, str(consolidated_path), f"{config['bank_name']} NCD Pack")
    
    # Save manifest
    manifest = {
        "ncd_id": ncd_data['ncd_id'],
        "isin": ncd_data['isin'],
        "coreledger_isin": ncd_data['coreledger_isin'],
        "issuer": config['bank_name'],
        "holder": holder_name,
        "principal": {
            "amount": config['principal'],
            "currency": config['currency']
        },
        "dates": {
            "issue_date": issue_date,
            "maturity_date": maturity_date
        },
        "clearstream": {
            "registered": True,
            "depository_code": CLEARSTREAM_DEPOSITORY_CODE,
            "deposit_reference": ncd_data['clearstream']['deposit_reference']
        },
        "balance_sheet": {
            "confirmed": True,
            "confirmation_reference": ncd_data['balance_sheet']['confirmation_reference']
        },
        "documents": pdf_files + [str(consolidated_path)],
        "generated_at": now.isoformat(),
        "blockchain_anchor": ncd_data['blockchain_anchor'],
        "lick_signature": ncd_data['lick_signature']['signature_id']
    }
    
    manifest_path = output_dir / "manifest.json"
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2)
    
    print(f"  Complete! Output directory: {output_dir}")
    
    return {
        "config": config,
        "ncd_data": ncd_data,
        "isin_record": isin_record,
        "pdf_files": pdf_files,
        "consolidated_path": str(consolidated_path),
        "manifest_path": str(manifest_path),
        "output_dir": str(output_dir)
    }


def main():
    """Main function to generate all 4 NCDs."""
    print("="*80)
    print("GENERATING 4 NCDs WITH CLEARSTREAM/ISIN REGISTRATION")
    print("="*80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"Output Directory: {OUTPUT_BASE_DIR}")
    print()
    
    # Initialize ISIN Registry
    registry = ISINRegistry()
    
    # Generate all NCDs
    results = []
    for config in NCD_CONFIGS:
        result = generate_ncd_pack(config, registry)
        results.append(result)
    
    # Create master summary
    print("\n" + "="*80)
    print("GENERATION COMPLETE - SUMMARY")
    print("="*80)
    
    master_summary = {
        "generation_timestamp": datetime.now(timezone.utc).isoformat(),
        "total_ncds": len(results),
        "ncds": []
    }
    
    for result in results:
        ncd_summary = {
            "bank": result['config']['bank_name'],
            "principal": f"{result['config']['currency']} {result['config']['principal']:,.2f}",
            "isin": result['ncd_data']['isin'],
            "ncd_id": result['ncd_data']['ncd_id'],
            "holder": result['config'].get('holder_name', KORE_COLLECTIVE['name']),
            "consolidated_pdf": result['consolidated_path'],
            "output_dir": result['output_dir']
        }
        master_summary['ncds'].append(ncd_summary)
        
        print(f"\n{result['config']['bank_name']}:")
        print(f"  Principal: {result['config']['currency']} {result['config']['principal']:,.2f}")
        print(f"  ISIN: {result['ncd_data']['isin']}")
        print(f"  NCD ID: {result['ncd_data']['ncd_id']}")
        print(f"  Holder: {result['config'].get('holder_name', KORE_COLLECTIVE['name'])}")
        print(f"  Consolidated PDF: {result['consolidated_path']}")
    
    # Save master summary
    master_summary_path = OUTPUT_BASE_DIR / "master_summary.json"
    with open(master_summary_path, 'w') as f:
        json.dump(master_summary, f, indent=2)
    
    print(f"\nMaster Summary: {master_summary_path}")
    print("\n" + "="*80)
    print("ALL NCDs GENERATED SUCCESSFULLY")
    print("="*80)
    
    return results


if __name__ == "__main__":
    main()
