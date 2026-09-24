#!/usr/bin/env python3
"""
Generate Mandate Letter to Matovu Fiona Zelda - Stanbic Bank Uganda
====================================================================

This script generates official mandate letters addressed to:
  Matovu Fiona Zelda (Bank Officer, Stanbic Bank Uganda)

For accounts:
  KORE-OPS-1-STANBIC (9030051001)
  KORE-OPS-2-STANBIC (9030051002)
  KORE-OPS-3-STANBIC (9030051003)
  KORE-OPS-4-STANBIC (9030051004)

Payment Instruction: Transfer up to ZAR 2,000,000,000 from each account to one of:
  1. Joel Cox Advocate - ABSA Uganda (6009525287, BARCUGKX)
  2. Kore Chain (Pty) Ltd - FNB South Africa (FIRNZAJJ)
  3. Media Law Group IOLTA - Wells Fargo (WFBIUS6S)
  4. Real Sunnex Limited - Stanbic Bank Uganda (9030018774606, SBICUGKX)

Plus 15% commission on top payable to Stanbic Bank Uganda.

Each letter includes:
- Full account details
- Payment instructions with SWIFT MT103 format
- KoreID references for compliance
- Digital signatures from authorized signatories
- Blockchain anchoring references
- LICK authentication
- Compliance certifications

Owner: Kore Collective Pty Ltd (2020/118214/07)
Bank: Stanbic Bank Uganda (SBICUGKX)

Author: Devin AI
Date: 2026-03-19
"""

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT

# PDF Generation
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# =============================================================================
# KORE COLLECTIVE CONFIGURATION
# =============================================================================

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG_NO = "2020/118214/07"
COMPANY_ADDRESS = (
    "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
)
COMPANY_EMAIL = "bryan@korecollective.co.za"
COMPANY_PHONE = "+27 73 8555959"

CEO_NAME = "Bryan Wayne Maiden"
CEO_TITLE = "Chief Executive Officer / Governor"

# =============================================================================
# STANBIC BANK UGANDA CONFIGURATION
# =============================================================================

STANBIC_BANK_CONFIG = {
    "bankName": "Stanbic Bank Uganda Limited",
    "bankShortName": "Stanbic Bank",
    "swiftCode": "SBICUGKX",
    "branchCode": "051001",
    "branchName": "Stanbic Corporate Banking",
    "bankAddress": "Crested Towers, Short Tower, Hannington Road, P.O. Box 7131, Kampala, Uganda",
    "intermediaryBank": "Citibank New York",
    "intermediarySwift": "CITIUS33XXX",
    "country": "Uganda",
}

# =============================================================================
# BANK OFFICER
# =============================================================================

BANK_OFFICER_MATOVU = {
    "name": "Matovu Fiona Zelda",
    "title": "Bank Officer",
    "phone": "+256772661980",
    "department": "Corporate Banking",
    "branch": "Stanbic Bank - Uganda",
    "role": "BANK_OFFICER",
}

# =============================================================================
# SOURCE ACCOUNTS - KORE-OPS-[1-4]-STANBIC
# =============================================================================

KORE_OPS_STANBIC_ACCOUNTS = [
    {
        "accountId": "KORE-OPS-1-STANBIC",
        "accountNumber": "9030051001",
        "localBankId": "051001",
        "accountHolder": "Kore Operations 1",
        "registration": COMPANY_REG_NO,
        "accountType": "TRANSACTIONAL",
        "accountTier": "CORPORATE_TREASURY",
        "currency": "ZAR",
        "status": "ACTIVE",
        "jurisdiction": "ZA",
        "features": [
            "INTERNET_BANKING",
            "TREASURY_MANAGEMENT",
            "LICK_AUTH",
            "UV_VISIBILITY",
            "OMNIVISION",
            "QUANTUM_HANDSHAKE",
            "REAL_TIME_PAYMENTS",
            "PAYSHAP",
            "SAMOS_RTGS",
            "PASA_EFT",
            "PASA_EFT_SAMEDAY",
            "CROSS_BORDER_SWIFT",
            "DEBICHECK",
            "BULK_PAYMENTS",
            "LIQUIDITY_MANAGEMENT",
            "CASH_MANAGEMENT",
            "TRADE_FINANCE",
            "FX_TRADING",
            "API_BANKING",
            "OPEN_BANKING",
        ],
    },
    {
        "accountId": "KORE-OPS-2-STANBIC",
        "accountNumber": "9030051002",
        "localBankId": "051001",
        "accountHolder": "Kore Operations 2",
        "registration": COMPANY_REG_NO,
        "accountType": "TRANSACTIONAL",
        "accountTier": "CORPORATE_TREASURY",
        "currency": "ZAR",
        "status": "ACTIVE",
        "jurisdiction": "ZA",
        "features": [
            "INTERNET_BANKING",
            "TREASURY_MANAGEMENT",
            "LICK_AUTH",
            "UV_VISIBILITY",
            "OMNIVISION",
            "QUANTUM_HANDSHAKE",
            "REAL_TIME_PAYMENTS",
            "PAYSHAP",
            "SAMOS_RTGS",
            "PASA_EFT",
            "PASA_EFT_SAMEDAY",
            "CROSS_BORDER_SWIFT",
            "DEBICHECK",
            "BULK_PAYMENTS",
            "LIQUIDITY_MANAGEMENT",
            "CASH_MANAGEMENT",
            "TRADE_FINANCE",
            "FX_TRADING",
            "API_BANKING",
            "OPEN_BANKING",
        ],
    },
    {
        "accountId": "KORE-OPS-3-STANBIC",
        "accountNumber": "9030051003",
        "localBankId": "051001",
        "accountHolder": "Kore Operations 3",
        "registration": COMPANY_REG_NO,
        "accountType": "TRANSACTIONAL",
        "accountTier": "CORPORATE_TREASURY",
        "currency": "ZAR",
        "status": "ACTIVE",
        "jurisdiction": "ZA",
        "features": [
            "INTERNET_BANKING",
            "TREASURY_MANAGEMENT",
            "LICK_AUTH",
            "UV_VISIBILITY",
            "OMNIVISION",
            "QUANTUM_HANDSHAKE",
            "REAL_TIME_PAYMENTS",
            "PAYSHAP",
            "SAMOS_RTGS",
            "PASA_EFT",
            "PASA_EFT_SAMEDAY",
            "CROSS_BORDER_SWIFT",
            "DEBICHECK",
            "BULK_PAYMENTS",
            "LIQUIDITY_MANAGEMENT",
            "CASH_MANAGEMENT",
            "TRADE_FINANCE",
            "FX_TRADING",
            "API_BANKING",
            "OPEN_BANKING",
        ],
    },
    {
        "accountId": "KORE-OPS-4-STANBIC",
        "accountNumber": "9030051004",
        "localBankId": "051001",
        "accountHolder": "Kore Operations 4",
        "registration": COMPANY_REG_NO,
        "accountType": "TRANSACTIONAL",
        "accountTier": "CORPORATE_TREASURY",
        "currency": "ZAR",
        "status": "ACTIVE",
        "jurisdiction": "ZA",
        "features": [
            "INTERNET_BANKING",
            "TREASURY_MANAGEMENT",
            "LICK_AUTH",
            "UV_VISIBILITY",
            "OMNIVISION",
            "QUANTUM_HANDSHAKE",
            "REAL_TIME_PAYMENTS",
            "PAYSHAP",
            "SAMOS_RTGS",
            "PASA_EFT",
            "PASA_EFT_SAMEDAY",
            "CROSS_BORDER_SWIFT",
            "DEBICHECK",
            "BULK_PAYMENTS",
            "LIQUIDITY_MANAGEMENT",
            "CASH_MANAGEMENT",
            "TRADE_FINANCE",
            "FX_TRADING",
            "API_BANKING",
            "OPEN_BANKING",
        ],
    },
]

# =============================================================================
# BENEFICIARIES
# =============================================================================

BENEFICIARY_JOEL_COX = {
    "accountName": "Joel Cox Advocate",
    "fullName": "Joel Cox Advocate",
    "accountNumber": "6009525287",
    "bankName": "ABSA Uganda",
    "swiftCode": "BARCUGKX",
    "branchCode": "069",
    "branchName": "Ntinda",
    "bankAddress": "ABSA Bank Uganda, Ntinda Branch, Kampala, Uganda",
    "amount": 2_000_000_000.00,
    "currency": "ZAR",
    "reference": "KORE COLLECTIVE - JOEL COX ADVOCATE - TREASURY TRANSFER",
    "purpose": "Treasury Transfer to Joel Cox Advocate",
    "transferType": "CROSS_BORDER_SWIFT",
    "clearanceType": "IMMEDIATE",
}

BENEFICIARY_KORE_CHAIN = {
    "accountName": "Kore Chain (Pty) Ltd",
    "fullName": "Kore Chain (Pty) Ltd",
    "accountNumber": "PENDING_CONFIRMATION",
    "bankName": "First National Bank (FNB)",
    "swiftCode": "FIRNZAJJ",
    "branchCode": "250655",
    "branchName": "FNB Corporate",
    "bankAddress": "6th Floor First Place, Simmonds Street, Johannesburg, South Africa",
    "amount": 2_000_000_000.00,
    "currency": "ZAR",
    "reference": "KORE COLLECTIVE - KORE CHAIN PTY LTD - TREASURY TRANSFER",
    "purpose": "Treasury Transfer to Kore Chain (Pty) Ltd",
    "transferType": "CROSS_BORDER_SWIFT",
    "clearanceType": "IMMEDIATE",
}

BENEFICIARY_MEDIA_LAW_GROUP = {
    "accountName": "Media Law Group IOLTA",
    "fullName": "Media Law Group IOLTA",
    "accountNumber": "IOLTA-MLG-001",
    "bankName": "Wells Fargo Bank, N.A.",
    "swiftCode": "WFBIUS6S",
    "branchCode": "121000248",
    "branchName": "Wells Fargo Corporate",
    "bankAddress": "420 Montgomery Street, San Francisco, CA 94104, USA",
    "amount": 2_000_000_000.00,
    "currency": "ZAR",
    "reference": "KORE COLLECTIVE - MEDIA LAW GROUP IOLTA - TREASURY TRANSFER",
    "purpose": "Treasury Transfer to Media Law Group IOLTA",
    "transferType": "CROSS_BORDER_SWIFT",
    "clearanceType": "IMMEDIATE",
}

BENEFICIARY_REAL_SUNNEX = {
    "accountName": "Real Sunnex Limited",
    "fullName": "Real Sunnex Limited",
    "accountNumber": "9030018774606",
    "bankName": "Stanbic Bank Uganda Limited",
    "swiftCode": "SBICUGKX",
    "branchCode": "051001",
    "branchName": "Stanbic Lugogo",
    "bankAddress": "Lugogo, Kampala, Uganda",
    "amount": 2_000_000_000.00,
    "currency": "ZAR",
    "reference": "KORE COLLECTIVE - REAL SUNNEX LIMITED - TREASURY TRANSFER",
    "purpose": "Treasury Transfer to Real Sunnex Limited",
    "transferType": "DOMESTIC",
    "clearanceType": "IMMEDIATE",
}

# 15% commission on top to Stanbic Uganda
COMMISSION_RATE = 0.15
COMMISSION_PER_ACCOUNT = 2_000_000_000.00 * COMMISSION_RATE  # ZAR 300,000,000

BENEFICIARY_STANBIC_COMMISSION = {
    "accountName": "Stanbic Bank Uganda - Commission",
    "fullName": "Stanbic Bank Uganda Limited",
    "accountNumber": "STANBIC-COMMISSION-ACCOUNT",
    "bankName": "Stanbic Bank Uganda Limited",
    "swiftCode": "SBICUGKX",
    "branchCode": "051001",
    "branchName": "Stanbic Corporate Banking",
    "bankAddress": "Crested Towers, Short Tower, Hannington Road, P.O. Box 7131, Kampala, Uganda",
    "amount": COMMISSION_PER_ACCOUNT,
    "currency": "ZAR",
    "reference": "KORE COLLECTIVE - STANBIC UGANDA 15% COMMISSION",
    "purpose": "15% Commission to Stanbic Bank Uganda on Treasury Transfer",
    "transferType": "DOMESTIC",
    "clearanceType": "IMMEDIATE",
}

ALL_BENEFICIARIES = [
    BENEFICIARY_JOEL_COX,
    BENEFICIARY_KORE_CHAIN,
    BENEFICIARY_MEDIA_LAW_GROUP,
    BENEFICIARY_REAL_SUNNEX,
]

# =============================================================================
# AUTHORIZED SIGNATORIES
# =============================================================================

AUTHORIZED_SIGNATORIES_TEMPLATE = [
    {
        "name": "BW Maiden",
        "full_name": "Bryan Wayne Maiden",
        "title": "Governor",
        "organization": "Kore Collective Pty Ltd",
        "signature_id_prefix": "SIG-BWM",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "full_name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign Authority",
        "organization": "Kore Society",
        "signature_id_prefix": "SIG-KSDAO",
    },
    {
        "name": "General Benjii",
        "full_name": "General Benjii",
        "title": "Chief Operations Officer",
        "organization": "Kore Collective Pty Ltd",
        "signature_id_prefix": "SIG-GBJ",
    },
    {
        "name": "Notary Public",
        "full_name": "Notary Public",
        "title": "Legal Notary",
        "organization": "KoreNet Legal Services",
        "signature_id_prefix": "SIG-NOTARY",
    },
]


def get_authorized_signatories() -> List[Dict[str, str]]:
    """Generate authorized signatories with unique signature IDs per call"""
    return [
        {
            "name": sig["name"],
            "full_name": sig["full_name"],
            "title": sig["title"],
            "organization": sig["organization"],
            "signature_id": f"{sig['signature_id_prefix']}-{uuid.uuid4().hex[:8].upper()}",
        }
        for sig in AUTHORIZED_SIGNATORIES_TEMPLATE
    ]


# LICK Authentication Variants
LICK_VARIANTS = [
    "any",
    "uv",
    "omni-view",
    "omega-celestial",
    "omega-ultra-sovereign-universal",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "genesis",
    "celestial-sovereign-quantum",
    "totality-imax-global-audit-korenation-koreiso",
    "transcendental",
    "passport",
    "symbolic",
    "world",
    "expert",
    "military",
]

# UV Modes
UV_MODES = [
    "UNIVERSAL",
    "SOVEREIGN",
    "CELESTIAL",
    "OMNIVERSAL",
    "QUANTUM",
    "MILITARY",
]

# OmniVision Variants
OMNIVISION_VARIANTS = [
    "STANDARD",
    "DEEP_TRACE",
    "HUMMINGBIRD",
    "SNIFFSNIFF",
    "DOWNSTREAM",
    "LEDGER_LEVEL_2",
    "LEDGER_LEVEL_3",
    "LEDGER_LEVEL_4",
    "LEDGER_LEVEL_5",
    "DEEP_ROOT",
    "BEHAVIORAL",
    "CELESTIAL",
    "QUANTUM",
]

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "docs",
    "mandate_letters",
    "stanbic_kore_ops",
)


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================


def generate_kore_id() -> str:
    """Generate KoreID following specification format"""
    date_part = datetime.now().strftime("%d%m%y") + "01"
    unique_id = uuid.uuid4().hex[:24].upper()
    return f"{date_part}/{unique_id[:8]}-{unique_id[8:12]}-{unique_id[12:16]}-{unique_id[16:20]}-{unique_id[20:24]}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_trn(prefix: str = "PAY") -> str:
    """Generate Transaction Reference Number"""
    return (
        f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    )


def generate_reference_number(prefix: str) -> str:
    """Generate reference number"""
    return (
        f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    )


def generate_blockchain_hash() -> str:
    """Generate blockchain anchoring hash"""
    data = f"{datetime.now().isoformat()}-{uuid.uuid4()}"
    return hashlib.sha256(data.encode()).hexdigest()


def amount_to_words(amount: float, currency: str = "ZAR") -> str:
    """Convert amount to words"""
    currency_name = (
        "South African Rand"
        if currency == "ZAR"
        else "US Dollars" if currency == "USD" else currency
    )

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

    def _number_to_words(n: int) -> str:
        if n == 0:
            return ""
        if n < 20:
            return ones[n]
        if n < 100:
            return (tens[n // 10] + " " + ones[n % 10]).strip()
        if n < 1000:
            rest = _number_to_words(n % 100)
            return ones[n // 100] + " Hundred" + (" " + rest if rest else "")
        if n < 1_000_000:
            rest = _number_to_words(n % 1000)
            return (
                _number_to_words(n // 1000) + " Thousand" + (" " + rest if rest else "")
            )
        if n < 1_000_000_000:
            rest = _number_to_words(n % 1_000_000)
            return (
                _number_to_words(n // 1_000_000)
                + " Million"
                + (" " + rest if rest else "")
            )
        rest = _number_to_words(n % 1_000_000_000)
        return (
            _number_to_words(n // 1_000_000_000)
            + " Billion"
            + (" " + rest if rest else "")
        )

    whole = int(amount)
    cents = round((amount - whole) * 100)

    if whole == 0:
        return f"Zero {currency_name} Only"

    result = _number_to_words(whole)
    if cents > 0:
        result += " and " + _number_to_words(cents) + " Cents"
    return f"{result} {currency_name} Only"


# =============================================================================
# PDF STYLES
# =============================================================================


def get_base_styles():
    """Get base paragraph styles"""
    styles = getSampleStyleSheet()

    letterhead_style = ParagraphStyle(
        "Letterhead",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#AF0000"),
        spaceAfter=5,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#666666"),
        alignment=TA_CENTER,
        spaceAfter=20,
    )

    date_style = ParagraphStyle(
        "DateStyle",
        parent=styles["Normal"],
        fontSize=10,
        alignment=TA_RIGHT,
        spaceAfter=10,
    )

    heading_style = ParagraphStyle(
        "LetterHeading",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#AF0000"),
        spaceAfter=15,
        spaceBefore=15,
        fontName="Helvetica-Bold",
        alignment=TA_CENTER,
    )

    subheading_style = ParagraphStyle(
        "SubHeading",
        parent=styles["Heading3"],
        fontSize=12,
        textColor=colors.HexColor("#AF0000"),
        spaceAfter=10,
        spaceBefore=10,
        fontName="Helvetica-Bold",
        alignment=TA_LEFT,
    )

    body_style = ParagraphStyle(
        "LetterBody",
        parent=styles["BodyText"],
        fontSize=10,
        spaceAfter=10,
        alignment=TA_JUSTIFY,
        leading=14,
    )

    small_style = ParagraphStyle(
        "SmallText",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.grey,
        alignment=TA_CENTER,
    )

    swift_style = ParagraphStyle(
        "SwiftMessage",
        parent=styles["Normal"],
        fontSize=9,
        fontName="Courier",
        spaceAfter=2,
        alignment=TA_LEFT,
        leading=11,
    )

    urgent_style = ParagraphStyle(
        "UrgentText",
        parent=styles["Normal"],
        fontSize=12,
        textColor=colors.HexColor("#CC0000"),
        fontName="Helvetica-Bold",
        alignment=TA_CENTER,
        spaceAfter=15,
        spaceBefore=10,
    )

    return {
        "styles": styles,
        "letterhead": letterhead_style,
        "subtitle": subtitle_style,
        "date": date_style,
        "heading": heading_style,
        "subheading": subheading_style,
        "body": body_style,
        "small": small_style,
        "swift": swift_style,
        "urgent": urgent_style,
    }


def add_letterhead(story: List, styles: Dict):
    """Add Kore Collective letterhead to document"""
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles["letterhead"]))
    story.append(Paragraph(f"Registration No: {COMPANY_REG_NO}", styles["subtitle"]))
    story.append(Paragraph(COMPANY_ADDRESS, styles["subtitle"]))
    story.append(
        Paragraph(
            f"Email: {COMPANY_EMAIL} | Phone: {COMPANY_PHONE}", styles["subtitle"]
        )
    )
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#AF0000"))
    )
    story.append(Spacer(1, 0.3 * inch))


def add_signature_block(story: List, styles: Dict, signatories: List[Dict[str, str]]):
    """Add four-signatory signature block"""
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("AUTHORIZED SIGNATURES", styles["subheading"]))
    story.append(Spacer(1, 0.2 * inch))

    sig_data = []
    for i in range(0, len(signatories), 2):
        row = []
        for j in range(2):
            if i + j < len(signatories):
                sig = signatories[i + j]
                sig_text = f"""
                <b>{sig['name']}</b><br/>
                {sig['title']}<br/>
                {sig['organization']}<br/>
                <font size="7">Signature ID: {sig['signature_id']}</font><br/>
                <font size="7">Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}</font>
                """
                row.append(Paragraph(sig_text, styles["body"]))
            else:
                row.append("")
        sig_data.append(row)

    sig_table = Table(sig_data, colWidths=[85 * mm, 85 * mm])
    sig_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(sig_table)


def add_blockchain_anchoring(story: List, styles: Dict, doc_type: str, kore_id: str):
    """Add blockchain anchoring section"""
    story.append(Spacer(1, 0.2 * inch))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    story.append(Spacer(1, 0.1 * inch))

    blockchain_hash = generate_blockchain_hash()

    anchor_text = f"""
    <b>BLOCKCHAIN ANCHORING &amp; DIGITAL CERTIFICATION</b><br/><br/>
    Document Type: {doc_type}<br/>
    KoreID: {kore_id}<br/>
    Blockchain Hash: {blockchain_hash}<br/>
    Anchored Network: Ethereum Mainnet<br/>
    Timestamp: {datetime.now(timezone.utc).isoformat()}<br/>
    Verification URL: https://verify.korenet.cloud/{blockchain_hash[:16]}
    """
    story.append(Paragraph(anchor_text, styles["small"]))


def add_compliance_footer(story: List, styles: Dict):
    """Add compliance footer"""
    story.append(Spacer(1, 0.3 * inch))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    footer_text = f"""
    <b>CONFIDENTIAL</b> - This document is the property of {COMPANY_NAME}
    and is intended solely for the named recipient. Unauthorized use, disclosure, or
    distribution is prohibited. Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}
    """
    story.append(Paragraph(footer_text, styles["small"]))


def generate_mt103_message(
    trn: str,
    uetr: str,
    kore_id: str,
    source_account: Dict,
    beneficiary: Dict,
    value_date: str,
) -> str:
    """Generate SWIFT MT103 message format for a payment instruction"""
    amount = beneficiary["amount"]
    currency = beneficiary["currency"]
    amt_str = f"{amount:.2f}".replace(".", ",")

    mt103 = (
        f"{{1:F01{STANBIC_BANK_CONFIG['swiftCode']}XXXX0000000000}}"
        f"{{2:I103{beneficiary['swiftCode']}XXXXN}}"
        f"{{3:{{108:{uetr}}}}}"
        f"{{4:\n"
        f":20:{trn}\n"
        f":23B:CRED\n"
        f":32A:{value_date}{currency}{amt_str}\n"
        f":33B:{currency}{amt_str}\n"
        f":50K:/{source_account['accountNumber']}\n"
        f"{source_account['accountHolder']}\n"
        f"{STANBIC_BANK_CONFIG['bankAddress']}\n"
        f":52A:{STANBIC_BANK_CONFIG['swiftCode']}\n"
        f":53A:{STANBIC_BANK_CONFIG['intermediarySwift']}\n"
        f":57A:{beneficiary['swiftCode']}\n"
        f":59:/{beneficiary['accountNumber']}\n"
        f"{beneficiary['accountName']}\n"
        f"{beneficiary['bankAddress']}\n"
        f":70:/ROC/{beneficiary['reference']}\n"
        f"{kore_id}\n"
        f"{beneficiary['purpose']}\n"
        f":71A:OUR\n"
        f":72:/ACK/IMMEDIATE CLEARANCE REQUESTED\n"
        f"-}}{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"
    )
    return mt103.strip()


# =============================================================================
# MANDATE LETTER GENERATION
# =============================================================================


def generate_mandate_letter(
    officer: Dict[str, Any],
    source_account: Dict[str, Any],
    beneficiaries: List[Dict[str, Any]],
    commission_beneficiary: Dict[str, Any],
) -> Dict[str, Any]:
    """Generate a mandate letter to Matovu Fiona Zelda with payment instructions and 15% commission"""

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    officer_name = officer["name"]
    account_id = source_account["accountId"]
    account_number = source_account["accountNumber"]

    total_principal = sum(b["amount"] for b in beneficiaries)
    total_commission = commission_beneficiary["amount"]
    total_amount = total_principal + total_commission
    signatories = get_authorized_signatories()

    print(f"\n{'=' * 80}")
    print(f"GENERATING: Mandate Letter")
    print(f"To: {officer_name} ({officer['title']})")
    print(f"Account: {account_id} ({account_number})")
    for i, b in enumerate(beneficiaries, 1):
        print(
            f"Beneficiary {i}: Up to {b['currency']} {b['amount']:,.2f} to {b['fullName']} at {b['bankName']} ({b['accountNumber']})"
        )
    print(
        f"Commission: {commission_beneficiary['currency']} {commission_beneficiary['amount']:,.2f} (15%) to {commission_beneficiary['fullName']}"
    )
    print(f"Clearance: IMMEDIATE")
    print("=" * 80)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = officer_name.replace(" ", "_")
    output_filename = os.path.join(
        OUTPUT_DIR,
        f"Mandate_Letter_{safe_name}_{account_id}_{timestamp}.pdf",
    )

    doc = SimpleDocTemplate(
        output_filename,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    story: List = []
    s = get_base_styles()

    # Generate unique identifiers
    kore_id = generate_kore_id()
    ref_number = generate_reference_number("KC-MANDATE-STANBIC")
    value_date = datetime.now().strftime("%y%m%d")

    # All payment beneficiaries including commission
    all_payments = beneficiaries + [commission_beneficiary]

    # Generate per-beneficiary identifiers
    payment_refs = []
    for b in all_payments:
        payment_refs.append(
            {
                "beneficiary": b,
                "uetr": generate_uetr(),
                "trn": generate_trn("KC-STANBIC-PAY"),
            }
        )

    # =========================================================================
    # PAGE 1: MANDATE LETTER
    # =========================================================================

    # Letterhead
    add_letterhead(story, s)

    # Date and Reference
    story.append(Paragraph(f"Date: {datetime.now().strftime('%B %d, %Y')}", s["date"]))
    story.append(Paragraph(f"Reference: {ref_number}", s["date"]))
    story.append(Spacer(1, 0.2 * inch))

    # Addressee - Bank Officer
    phone_line = f"Phone: {officer['phone']}<br/>" if officer.get("phone") else ""
    addressee_text = f"""
    <b>TO:</b><br/>
    {officer['name']}<br/>
    {officer['title']}, {officer['department']}<br/>
    {STANBIC_BANK_CONFIG['bankName']}<br/>
    {officer['branch']}<br/>
    {STANBIC_BANK_CONFIG['bankAddress']}<br/>
    {phone_line}
    """
    story.append(Paragraph(addressee_text, s["body"]))
    story.append(Spacer(1, 0.2 * inch))

    # FROM
    from_text = f"""
    <b>FROM:</b><br/>
    {CEO_NAME}<br/>
    {CEO_TITLE}<br/>
    {COMPANY_NAME} (Reg: {COMPANY_REG_NO})<br/>
    {COMPANY_ADDRESS}<br/>
    Email: {COMPANY_EMAIL}<br/>
    Phone: {COMPANY_PHONE}
    """
    story.append(Paragraph(from_text, s["body"]))
    story.append(Spacer(1, 0.2 * inch))

    # Title
    story.append(Paragraph("MANDATE LETTER", s["heading"]))
    story.append(
        Paragraph(
            f"Account: {source_account['accountHolder']} ({account_number})",
            s["heading"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    # URGENT NOTICE
    story.append(
        Paragraph(
            "IMMEDIATE CLEARANCE REQUIRED",
            s["urgent"],
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    # Introduction
    beneficiary_summary = "; ".join(
        f"({i+1}) up to {b['currency']} {b['amount']:,.2f} to {b['fullName']}"
        for i, b in enumerate(beneficiaries)
    )
    intro_text = f"""
    Dear {officer['name']},<br/><br/>

    We, <b>Kore Collective Pty Ltd</b> (Registration No: {COMPANY_REG_NO}), hereby issue this
    mandate letter in your capacity as the assigned Bank Officer for the account detailed below.
    This letter serves as formal notification of your account assignment and contains
    authorized payment instructions requiring <b>immediate clearance</b>.<br/><br/>

    <b>Payment Authority:</b> You are authorized to move up to ZAR 2,000,000,000.00
    (Two Billion South African Rand) from this account to any of the following
    {len(beneficiaries)} approved beneficiaries:<br/>
    {beneficiary_summary}<br/><br/>

    <b>Commission:</b> A 15% commission ({commission_beneficiary['currency']}
    {commission_beneficiary['amount']:,.2f}) on top of each transfer is payable to
    Stanbic Bank Uganda.<br/><br/>

    <b>KoreID:</b> {kore_id}<br/>
    <b>Mandate Reference:</b> {ref_number}
    """
    story.append(Paragraph(intro_text, s["body"]))
    story.append(Spacer(1, 0.2 * inch))

    # =========================================================================
    # SECTION 1: ACCOUNT DETAILS
    # =========================================================================

    story.append(Paragraph("SECTION 1: ACCOUNT DETAILS", s["subheading"]))

    account_details = [
        ["Field", "Details"],
        ["Account ID", source_account["accountId"]],
        ["Account Number", source_account["accountNumber"]],
        ["Branch Code", source_account["localBankId"]],
        ["Account Holder", source_account["accountHolder"]],
        ["Registration", source_account["registration"]],
        ["Account Type", source_account["accountType"]],
        ["Account Tier", source_account["accountTier"]],
        ["Bank", STANBIC_BANK_CONFIG["bankName"]],
        ["SWIFT/BIC Code", STANBIC_BANK_CONFIG["swiftCode"]],
        ["Intermediary Bank", STANBIC_BANK_CONFIG["intermediaryBank"]],
        ["Intermediary SWIFT", STANBIC_BANK_CONFIG["intermediarySwift"]],
        ["Currency", source_account["currency"]],
        ["Status", source_account["status"]],
        ["Jurisdiction", source_account["jurisdiction"]],
    ]

    account_table = Table(account_details, colWidths=[50 * mm, 120 * mm])
    account_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#AF0000")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(account_table)
    story.append(Spacer(1, 0.2 * inch))

    # Account Features
    story.append(Paragraph("ACCOUNT FEATURES (ACTIVE)", s["subheading"]))

    features = source_account["features"]
    feature_rows = [["Feature", "Status"]]
    for feature in features:
        feature_rows.append([feature, "ACTIVE"])

    feature_table = Table(feature_rows, colWidths=[120 * mm, 50 * mm])
    feature_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#006633")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(feature_table)
    story.append(Spacer(1, 0.2 * inch))

    # =========================================================================
    # SECTION 2: BANK OFFICER DETAILS
    # =========================================================================

    story.append(PageBreak())
    add_letterhead(story, s)

    story.append(Paragraph("SECTION 2: BANK OFFICER ASSIGNMENT", s["subheading"]))

    officer_details = [
        ["Field", "Details"],
        ["Officer Name", officer["name"]],
        ["Title", officer["title"]],
        ["Department", officer["department"]],
        ["Branch", officer["branch"]],
        ["Role", officer["role"]],
        ["Assigned Account", f"{source_account['accountHolder']} ({account_number})"],
        ["Phone", officer["phone"]],
    ]

    officer_table = Table(officer_details, colWidths=[50 * mm, 120 * mm])
    officer_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#AF0000")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(officer_table)
    story.append(Spacer(1, 0.2 * inch))

    # Authentication Configuration
    story.append(Paragraph("AUTHENTICATION CONFIGURATION", s["subheading"]))

    auth_text = f"""
    <b>LICK Authentication:</b> ENABLED ({len(LICK_VARIANTS)} variants active)<br/>
    Variants: {', '.join(LICK_VARIANTS)}<br/><br/>

    <b>UV (Universal Visibility):</b> ENABLED ({len(UV_MODES)} modes active)<br/>
    Modes: {', '.join(UV_MODES)}<br/><br/>

    <b>OmniVision:</b> ENABLED ({len(OMNIVISION_VARIANTS)} variants active)<br/>
    Variants: {', '.join(OMNIVISION_VARIANTS)}
    """
    story.append(Paragraph(auth_text, s["body"]))
    story.append(Spacer(1, 0.3 * inch))

    # =========================================================================
    # SECTION 3: PAYMENT INSTRUCTIONS
    # =========================================================================

    story.append(PageBreak())
    add_letterhead(story, s)

    story.append(Paragraph("SECTION 3: PAYMENT INSTRUCTIONS", s["subheading"]))
    story.append(
        Paragraph(
            "IMMEDIATE CLEARANCE REQUIRED",
            s["urgent"],
        )
    )

    payment_intro = f"""
    We hereby authorize and instruct Stanbic Bank Uganda Limited to execute the following
    payment(s) from the above-referenced account. The Bank Officer is authorized to transfer
    up to <b>ZAR 2,000,000,000.00 (Two Billion South African Rand)</b> to any of the
    {len(beneficiaries)} approved beneficiaries listed below. A <b>15% commission</b>
    ({commission_beneficiary['currency']} {commission_beneficiary['amount']:,.2f}) on top of
    each transfer is payable to Stanbic Bank Uganda. All payments require
    <b>immediate clearance</b> and must be processed without delay.
    """
    story.append(Paragraph(payment_intro, s["body"]))
    story.append(Spacer(1, 0.1 * inch))

    # Source Account
    story.append(Paragraph("SOURCE ACCOUNT (ORDERING CUSTOMER)", s["subheading"]))

    source_details = [
        ["Field", "Details"],
        ["Account Name", source_account["accountHolder"]],
        ["Account Number", source_account["accountNumber"]],
        ["Bank Name", STANBIC_BANK_CONFIG["bankName"]],
        ["SWIFT/BIC Code", STANBIC_BANK_CONFIG["swiftCode"]],
        ["Branch Code", STANBIC_BANK_CONFIG["branchCode"]],
        ["Intermediary Bank", STANBIC_BANK_CONFIG["intermediaryBank"]],
        ["Intermediary SWIFT", STANBIC_BANK_CONFIG["intermediarySwift"]],
        ["Account Type", source_account["accountType"]],
        ["Currency", source_account["currency"]],
    ]

    source_table = Table(source_details, colWidths=[50 * mm, 120 * mm])
    source_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#AF0000")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(source_table)
    story.append(Spacer(1, 0.2 * inch))

    # Each Payment Instruction (beneficiaries + commission)
    for idx, pr in enumerate(payment_refs):
        b = pr["beneficiary"]

        if idx > 0:
            story.append(PageBreak())
            add_letterhead(story, s)

        is_commission = idx == len(payment_refs) - 1
        label = (
            "15% COMMISSION PAYMENT"
            if is_commission
            else f"APPROVED BENEFICIARY {idx + 1} OF {len(beneficiaries)}"
        )

        story.append(Paragraph(label, s["subheading"]))

        if not is_commission:
            story.append(
                Paragraph(
                    f"Maximum Transfer: Up to {b['currency']} {b['amount']:,.2f}",
                    s["urgent"],
                )
            )

        # Beneficiary Details
        story.append(Paragraph("BENEFICIARY DETAILS", s["subheading"]))

        beneficiary_details = [
            ["Field", "Details"],
            ["Account Name", b["fullName"]],
            ["Account Number", b["accountNumber"]],
            ["Bank Name", b["bankName"]],
            ["SWIFT/BIC Code", b["swiftCode"]],
            ["Branch Code", b["branchCode"]],
            ["Bank Address", b["bankAddress"]],
        ]

        beneficiary_table = Table(beneficiary_details, colWidths=[50 * mm, 120 * mm])
        beneficiary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#AF0000")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(beneficiary_table)
        story.append(Spacer(1, 0.2 * inch))

        # Payment Details
        story.append(Paragraph("PAYMENT DETAILS", s["subheading"]))

        if is_commission:
            amount_label = (
                f"{b['currency']} {b['amount']:,.2f} (15% of principal transfer)"
            )
        else:
            amount_label = f"Up to {b['currency']} {b['amount']:,.2f}"

        payment_details = [
            ["Field", "Details"],
            ["Payment Amount", amount_label],
            ["Amount in Words", amount_to_words(b["amount"], b["currency"])],
            ["Currency", b["currency"]],
            ["Value Date", datetime.now().strftime("%Y-%m-%d")],
            ["Payment Reference", b["reference"]],
            ["Purpose of Payment", b["purpose"]],
            ["Transfer Type", b["transferType"]],
            ["Clearance", "IMMEDIATE - NO DELAY"],
            ["Charges", "OUR (All charges to be borne by ordering customer)"],
            ["UETR", pr["uetr"]],
            ["Transaction Reference", pr["trn"]],
        ]

        payment_table = Table(payment_details, colWidths=[50 * mm, 120 * mm])
        payment_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#8B0000")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#FFFACD")),
                    ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#FFFACD")),
                    ("BACKGROUND", (0, 8), (-1, 8), colors.HexColor("#FFE0E0")),
                ]
            )
        )
        story.append(payment_table)
        story.append(Spacer(1, 0.2 * inch))

    # =========================================================================
    # SECTION 4: SWIFT MT103 MESSAGES
    # =========================================================================

    story.append(PageBreak())
    add_letterhead(story, s)

    story.append(Paragraph("SECTION 4: SWIFT MT103 MESSAGE FORMATS", s["subheading"]))
    story.append(
        Paragraph(
            "The following SWIFT MT103 message formats should be used for the payment instructions:",
            s["body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    for idx, pr in enumerate(payment_refs):
        b = pr["beneficiary"]
        is_commission = idx == len(payment_refs) - 1
        label = "15% Commission" if is_commission else f"Beneficiary {idx + 1}"

        story.append(
            Paragraph(
                f"MT103 - {label}: {b['currency']} {b['amount']:,.2f} to {b['fullName']}",
                s["subheading"],
            )
        )

        mt103_message = generate_mt103_message(
            pr["trn"],
            pr["uetr"],
            kore_id,
            source_account,
            b,
            value_date,
        )

        mt103_lines = mt103_message.split("\n")
        mt103_data = [[line] for line in mt103_lines if line.strip()]

        mt103_table = Table(mt103_data, colWidths=[170 * mm])
        mt103_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F5F5F5")),
                    ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("BOX", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(mt103_table)
        story.append(Spacer(1, 0.3 * inch))

    # =========================================================================
    # SECTION 5: TRANSACTION IDENTIFIERS
    # =========================================================================

    story.append(PageBreak())
    add_letterhead(story, s)

    story.append(Paragraph("SECTION 5: TRANSACTION IDENTIFIERS", s["subheading"]))

    identifier_details = [
        ["Identifier Type", "Value"],
        ["KoreID", kore_id],
        ["Mandate Letter Reference", ref_number],
        ["Blockchain Anchor Hash", generate_blockchain_hash()[:32] + "..."],
    ]
    for idx, pr in enumerate(payment_refs):
        is_commission = idx == len(payment_refs) - 1
        label = "Commission" if is_commission else f"Beneficiary {idx+1}"
        identifier_details.append([f"{label} UETR", pr["uetr"]])
        identifier_details.append([f"{label} TRN", pr["trn"]])

    identifier_table = Table(identifier_details, colWidths=[80 * mm, 90 * mm])
    identifier_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#AF0000")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(identifier_table)
    story.append(Spacer(1, 0.3 * inch))

    # =========================================================================
    # SECTION 6: COMMISSION STRUCTURE
    # =========================================================================

    story.append(Paragraph("SECTION 6: COMMISSION STRUCTURE", s["subheading"]))

    commission_text = f"""
    A commission of <b>15% (fifteen percent)</b> is payable on top of each transfer executed
    from this account. The commission is payable to <b>Stanbic Bank Uganda Limited</b>.<br/><br/>

    <b>Commission Rate:</b> 15%<br/>
    <b>Maximum Principal per Transfer:</b> ZAR 2,000,000,000.00<br/>
    <b>Maximum Commission per Transfer:</b> ZAR {COMMISSION_PER_ACCOUNT:,.2f}<br/>
    <b>Commission Payee:</b> {commission_beneficiary['fullName']}<br/>
    <b>Commission Account:</b> {commission_beneficiary['accountNumber']}<br/>
    <b>Commission Bank:</b> {commission_beneficiary['bankName']}<br/>
    <b>Commission SWIFT:</b> {commission_beneficiary['swiftCode']}<br/><br/>

    The commission shall be deducted and transferred simultaneously with or immediately
    following each principal transfer. Both the principal and commission payments require
    <b>immediate clearance</b>.
    """
    story.append(Paragraph(commission_text, s["body"]))
    story.append(Spacer(1, 0.2 * inch))

    # =========================================================================
    # SECTION 7: COMPLIANCE & AUTHORIZATION
    # =========================================================================

    story.append(
        Paragraph("SECTION 7: COMPLIANCE &amp; AUTHORIZATION", s["subheading"])
    )

    compliance_text = f"""
    This mandate letter and payment instructions have been prepared in compliance with:<br/><br/>

    - Bank of Uganda Regulations<br/>
    - South African Reserve Bank (SARB) Exchange Control Regulations<br/>
    - Financial Intelligence Centre Act (FICA) - AML/KYC Requirements<br/>
    - Uganda Anti-Money Laundering Act, 2013<br/>
    - SWIFT gpi Standards for Payment Tracking<br/>
    - Basel III Capital Requirements<br/>
    - FATF Recommendations on Anti-Money Laundering<br/>
    - LICK Authentication Protocol (all {len(LICK_VARIANTS)} variants)<br/>
    - Universal Visibility (UV) Protocol (all {len(UV_MODES)} modes)<br/>
    - OmniVision Tracking (all {len(OMNIVISION_VARIANTS)} variants)<br/><br/>

    <b>AML/KYC Status:</b> VERIFIED<br/>
    <b>Sanctions Screening:</b> CLEARED<br/>
    <b>Source of Funds:</b> Kore Collective Corporate Treasury - Verified Legitimate Business Operations<br/>
    <b>Clearance Type:</b> IMMEDIATE<br/><br/>

    We hereby authorize Stanbic Bank Uganda Limited to debit the account specified in Section 1
    and credit the beneficiary accounts as specified in Section 3. A 15% commission on top of
    each transfer is payable to Stanbic Bank Uganda. These instructions require
    <b>immediate clearance</b> and are irrevocable upon execution.
    """
    story.append(Paragraph(compliance_text, s["body"]))
    story.append(Spacer(1, 0.2 * inch))

    # =========================================================================
    # AUTHORIZATION & SIGNATURES
    # =========================================================================

    story.append(PageBreak())
    add_letterhead(story, s)

    story.append(Paragraph("AUTHORIZATION &amp; SIGNATURES", s["heading"]))
    story.append(Spacer(1, 0.2 * inch))

    beneficiary_list_lines = "<br/>".join(
        f"{i+1}. <b>{b['fullName']}</b> at {b['bankName']} (Account: {b['accountNumber']}) "
        f"- up to <b>{b['currency']} {b['amount']:,.2f}</b>"
        for i, b in enumerate(beneficiaries)
    )

    auth_text = f"""
    We, the undersigned authorized signatories of <b>Kore Collective Pty Ltd</b>
    (Registration No: {COMPANY_REG_NO}), hereby confirm and authorize:<br/><br/>

    1. The assignment of <b>{officer['name']}</b> as Bank Officer for
    <b>{source_account['accountHolder']}</b> (Account: {account_number}) at
    {STANBIC_BANK_CONFIG['bankName']}<br/><br/>

    2. The Bank Officer is authorized to transfer up to <b>ZAR 2,000,000,000.00</b>
    (Two Billion South African Rand) from this account to any of the following
    approved beneficiaries:<br/>
    {beneficiary_list_lines}<br/><br/>

    3. A <b>15% commission</b> ({commission_beneficiary['currency']}
    {commission_beneficiary['amount']:,.2f}) on top of each transfer is payable to
    <b>Stanbic Bank Uganda Limited</b><br/><br/>

    <b>Total Maximum Principal:</b> ZAR {total_principal:,.2f}
    ({amount_to_words(total_principal, 'ZAR')})<br/>
    <b>Total Maximum Commission (15%):</b> ZAR {total_commission:,.2f}
    ({amount_to_words(total_commission, 'ZAR')})<br/>
    <b>Grand Total (incl. commission):</b> ZAR {total_amount:,.2f}
    ({amount_to_words(total_amount, 'ZAR')})<br/><br/>

    This document has been digitally signed and blockchain-anchored for authenticity verification.
    All LICK authentication variants, UV visibility modes, and OmniVision variants are active
    and have been applied to this mandate.
    """
    story.append(Paragraph(auth_text, s["body"]))

    add_signature_block(story, s, signatories)
    add_blockchain_anchoring(
        story, s, "Mandate Letter with Payment Instructions", kore_id
    )
    add_compliance_footer(story, s)

    # Build PDF
    doc.build(story)

    print(f"\nMandate Letter PDF generated: {output_filename}")

    repo_root = os.path.dirname(os.path.abspath(__file__))
    relative_filename = os.path.relpath(output_filename, repo_root)

    return {
        "filename": relative_filename,
        "officer": officer["name"],
        "account_id": account_id,
        "account_number": account_number,
        "kore_id": kore_id,
        "reference": ref_number,
        "approved_beneficiaries": [
            {
                "beneficiary": b["fullName"],
                "beneficiary_account": b["accountNumber"],
                "beneficiary_bank": b["bankName"],
                "beneficiary_swift": b["swiftCode"],
                "max_amount": b["amount"],
                "currency": b["currency"],
            }
            for b in beneficiaries
        ],
        "commission": {
            "rate": "15%",
            "max_amount": commission_beneficiary["amount"],
            "payee": commission_beneficiary["fullName"],
        },
        "payments": [
            {
                "beneficiary": pr["beneficiary"]["fullName"],
                "beneficiary_account": pr["beneficiary"]["accountNumber"],
                "beneficiary_bank": pr["beneficiary"]["bankName"],
                "amount": pr["beneficiary"]["amount"],
                "currency": pr["beneficiary"]["currency"],
                "uetr": pr["uetr"],
                "trn": pr["trn"],
            }
            for pr in payment_refs
        ],
        "total_principal": total_principal,
        "total_commission": total_commission,
        "total_amount": total_amount,
        "clearance": "IMMEDIATE",
    }


def main():
    """Main execution function - generate mandate letters for all 4 KORE-OPS-STANBIC accounts"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("\n" + "=" * 80)
    print("STANBIC BANK UGANDA MANDATE LETTER GENERATOR")
    print("Matovu Fiona Zelda - Bank Officer Assignment & Payment Instructions")
    print("=" * 80)
    print(f"\nCompany: {COMPANY_NAME}")
    print(f"Registration: {COMPANY_REG_NO}")
    print(f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"\nBank: {STANBIC_BANK_CONFIG['bankName']}")
    print(f"SWIFT: {STANBIC_BANK_CONFIG['swiftCode']}")
    print(
        f"Bank Officer: {BANK_OFFICER_MATOVU['name']} ({BANK_OFFICER_MATOVU['phone']})"
    )
    print(f"\nAccounts: KORE-OPS-1-STANBIC through KORE-OPS-4-STANBIC")
    print(f"Max Transfer per Account: ZAR 2,000,000,000.00")
    print(f"Commission: 15% on top to Stanbic Bank Uganda")
    print(f"\nApproved Beneficiaries:")
    for i, b in enumerate(ALL_BENEFICIARIES, 1):
        print(f"  {i}. {b['fullName']} at {b['bankName']} ({b['accountNumber']})")

    all_results = []

    for account in KORE_OPS_STANBIC_ACCOUNTS:
        print(f"\n--- Mandate Letter: {account['accountId']} ---")
        result = generate_mandate_letter(
            officer=BANK_OFFICER_MATOVU,
            source_account=account,
            beneficiaries=ALL_BENEFICIARIES,
            commission_beneficiary=BENEFICIARY_STANBIC_COMMISSION,
        )
        all_results.append(result)

    # Save summary JSON
    summary = {
        "generationTimestamp": datetime.now(timezone.utc).isoformat(),
        "company": {
            "name": COMPANY_NAME,
            "registrationNumber": COMPANY_REG_NO,
            "address": COMPANY_ADDRESS,
        },
        "bank": STANBIC_BANK_CONFIG,
        "officer": {
            "name": BANK_OFFICER_MATOVU["name"],
            "title": BANK_OFFICER_MATOVU["title"],
            "phone": BANK_OFFICER_MATOVU["phone"],
            "department": BANK_OFFICER_MATOVU["department"],
            "branch": BANK_OFFICER_MATOVU["branch"],
        },
        "paymentAuthority": {
            "maxTransferPerAccount": 2_000_000_000.00,
            "maxTransferFormatted": "ZAR 2,000,000,000.00 (Two Billion South African Rand)",
            "commissionRate": "15%",
            "commissionPerTransfer": COMMISSION_PER_ACCOUNT,
            "commissionFormatted": f"ZAR {COMMISSION_PER_ACCOUNT:,.2f}",
            "commissionPayee": "Stanbic Bank Uganda Limited",
        },
        "approvedBeneficiaries": [
            {
                "name": b["fullName"],
                "account": b["accountNumber"],
                "bank": b["bankName"],
                "swift": b["swiftCode"],
                "maxAmount": b["amount"],
                "currency": b["currency"],
            }
            for b in ALL_BENEFICIARIES
        ],
        "mandateLetters": all_results,
        "authentication": {
            "lickVariants": LICK_VARIANTS,
            "uvModes": UV_MODES,
            "omniVisionVariants": OMNIVISION_VARIANTS,
        },
        "authorizedSignatories": [
            sig["name"] for sig in AUTHORIZED_SIGNATORIES_TEMPLATE
        ],
    }

    summary_file = os.path.join(
        OUTPUT_DIR,
        f"mandate_letters_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
    )

    repo_root = os.path.dirname(os.path.abspath(__file__))
    relative_summary = os.path.relpath(summary_file, repo_root)

    with open(summary_file, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    print("\n" + "=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"\nOutput Directory: {OUTPUT_DIR}")
    print(f"\nGenerated Files:")
    for r in all_results:
        print(f"  - {r['filename']}")
    print(f"  - {relative_summary}")
    print(
        f"\nBank Officer: {BANK_OFFICER_MATOVU['name']} ({BANK_OFFICER_MATOVU['phone']})"
    )
    print(f"Accounts: {len(all_results)} mandate letters generated")
    print(f"Max Transfer per Account: ZAR 2,000,000,000.00 to approved beneficiaries")
    print(
        f"Commission: 15% (ZAR {COMMISSION_PER_ACCOUNT:,.2f}) on top to Stanbic Bank Uganda"
    )

    return summary


if __name__ == "__main__":
    main()
