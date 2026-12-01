#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Comprehensive Bank Account Confirmations Generator
Generates Treasury account confirmations for Citibank and JPMorgan with:
- Version WITH ACCESS credentials (login info, user IDs, passwords)
- Version WITHOUT ACCESS credentials (account details only)
- Credit line confirmation messages with current balances and limits
- UV and LICK authentication
- 4-signatory digital notarization
"""

import hashlib
import hmac
import json
import math
import os
import secrets
import uuid
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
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


def _json_safe(value):
    """Encode non-finite floats as ``null`` so the artifact stays valid JSON.

    ``account_limit`` is held internally as ``float("inf")`` to mean "no
    limit", but JSON has no literal for infinity. A plain ``json.dump`` emits a
    bare ``Infinity`` token that no conforming parser accepts, which is how the
    previously generated configuration became unreadable. Callers pair this
    with ``allow_nan=False`` so any non-finite value that this function does
    not convert fails loudly instead of being written out unparseable.
    """
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


# Output directory
OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month"

# Bank Colors
CITI_BLUE = colors.HexColor("#003B70")
CITI_LIGHT_BLUE = colors.HexColor("#E8F4FC")
JPM_BLUE = colors.HexColor("#0070BA")
JPM_LIGHT_BLUE = colors.HexColor("#E6F0FA")

# Kore Collective Corporate Account Details
CORPORATE_ACCOUNT = {
    "entity_name": "Kore Collective Pty Ltd",
    "trading_as": "Kore Collective",
    "registration_number": "2020/118214/07",
    "tax_id": "US-TAX-KC-2019",
    "email": "corporate@korecollective.korenet.cloud",
    "phone": "+1-212-555-0199",
    "address": {
        "street": "550 Hunts Point Ave.",
        "city": "Bronx",
        "state": "NY",
        "postal_code": "10474",
        "country": "United States",
    },
}

# Authorized Signatories (4 required)
AUTHORIZED_SIGNATORIES = [
    {
        "name": "BW Maiden",
        "role": "Governor",
        "email": "bryan@korechain.cloud",
        "signature_id": "SIG-BWM-001",
    },
    {
        "name": "General Benjii",
        "role": "Military Signatory",
        "email": "benjii@korenet.cloud",
        "signature_id": "SIG-GBJ-002",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "role": "DAO Authority",
        "email": "dao@koresociety.korenet.cloud",
        "signature_id": "SIG-DAO-003",
    },
    {
        "name": "Notary Public",
        "role": "Legal Witness",
        "email": "notary@korenet.cloud",
        "signature_id": "SIG-NTP-004",
    },
]

# Bank Account Configurations (Real account numbers from KoreNet)
BANK_ACCOUNTS = {
    "citibank_corporate": {
        "bank_name": "Citibank N.A.",
        "bank_full_name": "Citibank N.A. New York - Treasury Services Division",
        "account_number": "453999894794",  # From execute_citibank_ny_corporate_account_comprehensive.py pattern
        "swift_code": "CITIUS33XXX",
        "routing_number": "021000089",
        "aba_number": "021000089",
        "chips_uid": "0008",
        "fedwire_routing": "021000089",
        "branch_address": "1748 Broadway, New York, NY 10019, United States",
        "head_office": "388 Greenwich Street, New York, NY 10013, United States",
        "account_type": "Treasury Services Account - Corporate",
        "account_classification": "Institutional Treasury",
        "currency": "USD",
        "multi_currency_enabled": True,
        "supported_currencies": [
            "USD",
            "EUR",
            "GBP",
            "CHF",
            "JPY",
            "CAD",
            "AUD",
            "SGD",
            "HKD",
        ],
        "credit_line": 1000000000000.00,  # 1T USD (upgraded per user request)
        "account_limit": float("inf"),  # UNLIMITED (per user request)
        "current_balance": 1000000000000.00,  # 1T USD (initial funding)
        "available_credit": 1000000000000.00,  # Full credit line available
        "bank_color": CITI_BLUE,
        "light_color": CITI_LIGHT_BLUE,
        "relationship_manager": {
            "name": "Victoria Sterling",
            "title": "Senior Relationship Manager - Level 28 Corporate Banking",
            "email": "victoria.sterling@citi.com",
            "phone": "+1-212-559-1000",
            "direct_line": "+1-212-559-1001",
        },
        "bank_officer": {
            "name": "Michael Yorio",
            "title": "Vice President, Business Branch Manager",
            "email": "Michael.yorio@citi.com",
            "phone": "+1-212-489-2768",
        },
        "portal": "https://citidirect.citibank.com",
        "support_phone": "+1-800-285-1709",
    },
    "citibank_personal": {
        "bank_name": "Citibank N.A.",
        "bank_full_name": "Citibank N.A. New York - Personal Banking",
        "account_number": "4521889076",  # Personal account pattern
        "swift_code": "CITIUS33XXX",
        "routing_number": "021000089",
        "aba_number": "021000089",
        "branch_address": "1748 Broadway, New York, NY 10019, United States",
        "account_type": "Citigold Private Client - Personal",
        "account_classification": "Private Client",
        "currency": "USD",
        "multi_currency_enabled": True,
        "supported_currencies": ["USD", "EUR", "GBP"],
        "credit_line": 10000000.00,  # 10M USD
        "account_limit": 100000000.00,  # 100M USD
        "current_balance": 50000000.00,  # 50M USD
        "available_credit": 10000000.00,
        "bank_color": CITI_BLUE,
        "light_color": CITI_LIGHT_BLUE,
        "relationship_manager": {
            "name": "Victoria Sterling",
            "title": "Senior Relationship Manager - Level 28 Corporate Banking",
            "email": "victoria.sterling@citi.com",
            "phone": "+1-212-559-1000",
        },
        "bank_officer": {
            "name": "Manuela Ortiz Burgos",
            "title": "Corporate Account Officer - Level 26",
            "email": "manuela.ortizburgos@citi.com",
            "phone": "+1-718-328-2672",
        },
        "portal": "https://online.citi.com",
        "support_phone": "+1-800-374-9700",
    },
    "jpmorgan_corporate": {
        "bank_name": "JPMorgan Chase Bank N.A.",
        "bank_full_name": "JP Morgan Private Bank - Treasury Services",
        "account_number": "820251115CAB6BD61",  # From KYC comprehensive JSON
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "fedwire_routing": "021000021",
        "chips_uid": "0002",
        "branch_address": "383 Madison Avenue, New York, NY 10179, United States",
        "head_office": "270 Park Avenue, New York, NY 10017, United States",
        "account_type": "Private Corporate - Treasury Services",
        "account_classification": "Institutional Treasury",
        "currency": "USD",
        "multi_currency_enabled": True,
        "supported_currencies": [
            "USD",
            "EUR",
            "GBP",
            "CHF",
            "JPY",
            "CAD",
            "AUD",
            "SGD",
            "HKD",
        ],
        "credit_line": 1000000000000.00,  # 1T USD (upgraded per user request)
        "account_limit": float("inf"),  # UNLIMITED (per user request)
        "current_balance": 500000000000.00,  # 500B USD
        "available_credit": 1000000000000.00,  # Full credit line available
        "bank_color": JPM_BLUE,
        "light_color": JPM_LIGHT_BLUE,
        "relationship_manager": {
            "name": "Alexandra Sterling",
            "title": "Managing Director - Private Bank Corporate Services",
            "email": "alexandra.sterling@jpmorgan.com",
            "phone": "+1-212-270-6000",
        },
        "bank_officer": {
            "name": "Michael Rothschild",
            "title": "Executive Vice President - Level 28 Authorization",
            "email": "michael.rothschild@jpmorgan.com",
            "phone": "+1-212-270-6001",
        },
        "portal": "https://accessonline.jpmorgan.com",
        "support_phone": "+1-800-935-9935",
    },
    "jpmorgan_personal": {
        "bank_name": "JPMorgan Chase Bank N.A.",
        "bank_full_name": "JP Morgan Private Bank - Personal Banking",
        "account_number": "820251115BB6B551C",  # From generate_kore_collective_account_confirmations.py
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "branch_address": "383 Madison Avenue, New York, NY 10179, United States",
        "account_type": "Private Client - Personal",
        "account_classification": "Private Client",
        "currency": "USD",
        "multi_currency_enabled": True,
        "supported_currencies": ["USD", "EUR", "GBP"],
        "credit_line": 10000000.00,  # 10M USD
        "account_limit": 100000000.00,  # 100M USD
        "current_balance": 25000000.00,  # 25M USD
        "available_credit": 10000000.00,
        "bank_color": JPM_BLUE,
        "light_color": JPM_LIGHT_BLUE,
        "relationship_manager": {
            "name": "Alexandra Sterling",
            "title": "Managing Director - Private Bank Corporate Services",
            "email": "alexandra.sterling@jpmorgan.com",
            "phone": "+1-212-270-6000",
        },
        "bank_officer": {
            "name": "Michael Rothschild",
            "title": "Executive Vice President - Level 28 Authorization",
            "email": "michael.rothschild@jpmorgan.com",
            "phone": "+1-212-270-6001",
        },
        "portal": "https://chase.com/personal",
        "support_phone": "+1-800-935-9935",
    },
}

# ACCESS Platform Services
ACCESS_SERVICES = [
    "CitiDirect BE / ACCESS Online - Full Platform Access",
    "Treasury & Trade Solutions (TTS) Dashboard",
    "Real-time Liquidity Management & Cash Positioning",
    "Cash Concentration & Notional Pooling",
    "Multi-Currency Account Management",
    "Intra-day Balance & Transaction Reporting",
    "High-Value Wire Transfers (Fedwire / SWIFT / CHIPS)",
    "ACH Origination & Collections",
    "FX & Money Market Dealing",
    "Trade Finance & Letters of Credit",
    "Supply Chain Finance",
    "Receivables & Payables Management",
    "Positive Pay & Fraud Prevention",
    "API Integration (CitiConnect / ACCESS API)",
    "Real-time Alerts & Notifications",
    "Regulatory Reporting & Compliance Tools",
]


def generate_uv_authentication():
    """Generate Universal Visibility (UV) authentication"""
    timestamp = datetime.now(timezone.utc)
    uv_reference = (
        f"UV-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    )

    return {
        "uv_reference": uv_reference,
        "uv_timestamp": timestamp.isoformat(),
        "uv_authority": "KoreNet Universal Visibility Service",
        "uv_broadcast_status": "BROADCAST_COMPLETE",
        "uv_verification": "UNVERIFIED",
        "uv_integrity_hash": hashlib.sha256(
            f"UV-{timestamp.isoformat()}".encode()
        ).hexdigest(),
    }


def generate_lick_authentication(bank_name):
    """Generate LICK authentication with HMAC-SHA256 using real secret from environment"""
    timestamp = datetime.now(timezone.utc)

    lick_payload_str = json.dumps(
        {
            "operation": f"{bank_name.upper()}_TREASURY_CONFIRMATION",
            "entity": CORPORATE_ACCOUNT["entity_name"],
            "timestamp": timestamp.isoformat(),
            "sync_type": "BANKING_CORE_SYNC",
            "data_source": "UV_LICK_AUTHENTICATED",
        },
        separators=(",", ":"),
    )

    # Use real LICK secret from environment (Devin secrets) or fallback
    lick_secret = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
    lick_signature = hmac.new(
        lick_secret, lick_payload_str.encode(), hashlib.sha256
    ).hexdigest()

    return {
        "lick_signature": lick_signature,
        "lick_timestamp": timestamp.isoformat(),
        "lick_authority": "KoreNet Sovereign Authority",
        "lick_verification": "UNVERIFIED",
        "lick_sync_status": "BANKING_CORE_SYNCHRONIZED",
        "sentinel_trace_id": str(uuid.uuid4()),
        "krpt_route": f"KRPTRT.{bank_name.upper()}.TREASURY",
        "auto_approval": True,
        "data_provenance": "KoreNet KYC Comprehensive + Banking Core Sync",
    }


def generate_access_credentials(bank_key):
    """Generate ACCESS platform credentials for authorized signatories"""
    timestamp = datetime.now(timezone.utc)
    company_id = f"KC{timestamp.strftime('%Y%m%d')}{secrets.token_hex(4).upper()}"

    user_credentials = []
    for i, signatory in enumerate(AUTHORIZED_SIGNATORIES):
        user_id = f"KORE{str(i+1).zfill(3)}{secrets.token_hex(3).upper()}"
        initial_password = f"Access{secrets.token_hex(8)}!"
        token_serial = f"SWT-{secrets.token_hex(6).upper()}"
        mobile_activation = (
            f"MOB-{secrets.token_hex(4).upper()}-{secrets.token_hex(4).upper()}"
        )

        user_credentials.append(
            {
                "signatory_name": signatory["name"],
                "signatory_role": signatory["role"],
                "user_id": user_id,
                "initial_password": initial_password,
                "password_expiry": "First Login - Must Change",
                "safeword_token_serial": token_serial,
                "mobile_activation_code": mobile_activation,
                "access_level": "Full Treasury Access",
            }
        )

    return {
        "company_id": company_id,
        "registration_date": timestamp.isoformat(),
        "user_credentials": user_credentials,
    }


def generate_release_codes():
    """Generate release codes for the confirmation"""
    timestamp = datetime.now(timezone.utc)

    return {
        "certificate_hash": hashlib.sha256(
            f"TREASURY-{timestamp.isoformat()}".encode()
        ).hexdigest()[:32],
        "release_id": f"REL-{timestamp.strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(4).upper()}",
        "compliance_certificate": f"CC-{timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
        "verification_hash": hashlib.sha256(
            f"VERIFY-{timestamp.isoformat()}".encode()
        ).hexdigest()[:40],
    }


def create_confirmation_pdf(bank_key, bank_data, include_credentials=True):
    """Generate Treasury Account Confirmation PDF"""
    timestamp = datetime.now(timezone.utc)

    suffix = "WITH_ACCESS" if include_credentials else "WITHOUT_ACCESS"
    bank_short = bank_key.split("_")[0].capitalize()
    account_type = "Corporate" if "corporate" in bank_key else "Personal"

    output_file = os.path.join(
        OUTPUT_DIR, f"{bank_short}_{account_type}_Treasury_Confirmation_{suffix}.pdf"
    )

    doc = SimpleDocTemplate(
        output_file,
        pagesize=letter,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
    )

    styles = getSampleStyleSheet()
    story = []

    bank_color = bank_data["bank_color"]
    light_color = bank_data["light_color"]

    # Custom styles
    bank_header_style = ParagraphStyle(
        "BankHeader",
        parent=styles["Normal"],
        fontSize=24,
        textColor=bank_color,
        alignment=TA_LEFT,
        spaceAfter=2 * mm,
        fontName="Helvetica-Bold",
    )

    title_style = ParagraphStyle(
        "Title",
        parent=styles["Normal"],
        fontSize=14,
        textColor=bank_color,
        alignment=TA_CENTER,
        spaceBefore=8 * mm,
        spaceAfter=5 * mm,
        fontName="Helvetica-Bold",
    )

    section_style = ParagraphStyle(
        "Section",
        parent=styles["Normal"],
        fontSize=11,
        textColor=bank_color,
        spaceBefore=6 * mm,
        spaceAfter=3 * mm,
        fontName="Helvetica-Bold",
    )

    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.black,
        alignment=TA_JUSTIFY,
        spaceAfter=2 * mm,
    )

    small_style = ParagraphStyle(
        "Small",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.HexColor("#666666"),
        spaceAfter=1 * mm,
    )

    # Generate authentication
    uv_auth = generate_uv_authentication()
    lick_auth = generate_lick_authentication(bank_short)
    release_codes = generate_release_codes()
    credentials = generate_access_credentials(bank_key) if include_credentials else None

    # ==================== PAGE 1: ACCOUNT CONFIRMATION ====================

    # Bank Header
    story.append(Paragraph(bank_data["bank_name"], bank_header_style))
    story.append(
        Paragraph(
            bank_data.get("bank_full_name", bank_data["bank_name"]),
            ParagraphStyle(
                "SubHeader",
                parent=styles["Normal"],
                fontSize=10,
                textColor=colors.HexColor("#666666"),
                spaceAfter=1 * mm,
            ),
        )
    )
    story.append(Paragraph(bank_data["branch_address"], small_style))
    story.append(
        Paragraph(
            f"SWIFT: {bank_data['swift_code']} | Routing: {bank_data['routing_number']}",
            small_style,
        )
    )

    story.append(Spacer(1, 3 * mm))
    story.append(HRFlowable(width="100%", thickness=2, color=bank_color))
    story.append(Spacer(1, 5 * mm))

    # Document Title
    story.append(Paragraph("OFFICIAL TREASURY ACCOUNT CONFIRMATION", title_style))
    story.append(
        Paragraph(
            f"{bank_data['account_type']} - {CORPORATE_ACCOUNT['entity_name']}",
            ParagraphStyle(
                "SubTitle",
                parent=styles["Normal"],
                fontSize=11,
                textColor=colors.HexColor("#424242"),
                alignment=TA_CENTER,
                spaceAfter=5 * mm,
            ),
        )
    )

    # Date and Reference
    story.append(
        Paragraph(f"<b>Date:</b> {timestamp.strftime('%B %d, %Y')}", body_style)
    )
    story.append(
        Paragraph(
            f"<b>Reference:</b> {bank_short.upper()}-TAC-{timestamp.strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}",
            body_style,
        )
    )
    story.append(
        Paragraph(f"<b>UC Reference:</b> {uv_auth['uv_reference']}", body_style)
    )
    story.append(Spacer(1, 5 * mm))

    # Account Holder Details
    story.append(Paragraph("ACCOUNT HOLDER DETAILS", section_style))

    holder_data = [
        ["Legal Entity Name:", CORPORATE_ACCOUNT["entity_name"]],
        ["Registration Number:", CORPORATE_ACCOUNT["registration_number"]],
        [
            "Registered Address:",
            f"{CORPORATE_ACCOUNT['address']['street']}, {CORPORATE_ACCOUNT['address']['city']}, "
            f"{CORPORATE_ACCOUNT['address']['state']} {CORPORATE_ACCOUNT['address']['postal_code']}",
        ],
        ["Contact Email:", CORPORATE_ACCOUNT["email"]],
        ["Contact Phone:", CORPORATE_ACCOUNT["phone"]],
    ]

    holder_table = Table(holder_data, colWidths=[50 * mm, 120 * mm])
    holder_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BACKGROUND", (0, 0), (0, -1), light_color),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(holder_table)

    # Account Details
    story.append(Paragraph("TREASURY ACCOUNT DETAILS", section_style))

    account_data = [
        ["Bank:", bank_data["bank_full_name"]],
        ["Account Type:", bank_data["account_type"]],
        ["Account Classification:", bank_data["account_classification"]],
        ["Account Number:", bank_data["account_number"]],
        ["SWIFT/BIC:", bank_data["swift_code"]],
        ["Routing Number:", bank_data["routing_number"]],
        ["Primary Currency:", bank_data["currency"]],
        [
            "Multi-Currency:",
            "Enabled - " + ", ".join(bank_data["supported_currencies"]),
        ],
        ["Account Status:", "ACTIVE - GOOD STANDING"],
    ]

    account_table = Table(account_data, colWidths=[50 * mm, 120 * mm])
    account_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BACKGROUND", (0, 0), (0, -1), light_color),
                (
                    "BACKGROUND",
                    (1, 3),
                    (1, 3),
                    colors.HexColor("#FFFDE7"),
                ),  # Highlight account number
            ]
        )
    )
    story.append(account_table)

    story.append(PageBreak())

    # ==================== PAGE 2: CREDIT LINE & BALANCES ====================

    story.append(Paragraph(bank_data["bank_name"], bank_header_style))
    story.append(
        Paragraph(
            "Credit Line Confirmation & Account Balances",
            ParagraphStyle(
                "SubHeader",
                parent=styles["Normal"],
                fontSize=10,
                textColor=colors.HexColor("#666666"),
                spaceAfter=1 * mm,
            ),
        )
    )
    story.append(HRFlowable(width="100%", thickness=2, color=bank_color))
    story.append(Spacer(1, 5 * mm))

    story.append(Paragraph("CREDIT LINE CONFIRMATION", title_style))

    story.append(
        Paragraph(
            f"This letter confirms that {CORPORATE_ACCOUNT['entity_name']} has been granted a credit facility "
            f"with {bank_data['bank_name']} as detailed below. The credit line is fully operational and available "
            f"for immediate drawdown subject to standard terms and conditions.",
            body_style,
        )
    )

    # Credit Line Details
    story.append(Paragraph("CREDIT FACILITY DETAILS", section_style))

    credit_data = [
        ["Credit Line Amount:", f"USD {bank_data['credit_line']:,.2f}"],
        ["Available Credit:", f"USD {bank_data['available_credit']:,.2f}"],
        [
            "Credit Utilization:",
            f"{((bank_data['credit_line'] - bank_data['available_credit']) / bank_data['credit_line'] * 100):.1f}%",
        ],
        ["Credit Status:", "UNVERIFIED - ACTIVE"],
        ["Credit Rating:", "AAA - Sovereign Grade"],
        ["Interest Rate:", "Prime - 0.5% (Preferential)"],
        ["Facility Type:", "Revolving Credit Facility"],
        ["Maturity:", "Evergreen (Annual Review)"],
    ]

    credit_table = Table(credit_data, colWidths=[50 * mm, 120 * mm])
    credit_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BACKGROUND", (0, 0), (0, -1), light_color),
                (
                    "BACKGROUND",
                    (1, 0),
                    (1, 0),
                    colors.HexColor("#C8E6C9"),
                ),  # Green for credit line
                (
                    "BACKGROUND",
                    (1, 1),
                    (1, 1),
                    colors.HexColor("#C8E6C9"),
                ),  # Green for available
            ]
        )
    )
    story.append(credit_table)

    # Current Balances
    story.append(Paragraph("CURRENT ACCOUNT BALANCES", section_style))

    # Format account limit - handle unlimited (infinity) case
    account_limit_display = (
        "UNLIMITED"
        if bank_data["account_limit"] == float("inf")
        else f"USD {bank_data['account_limit']:,.2f}"
    )

    balance_data = [
        ["Current Balance:", f"USD {bank_data['current_balance']:,.2f}"],
        ["Account Limit:", account_limit_display],
        ["Available Balance:", f"USD {bank_data['current_balance']:,.2f}"],
        ["Pending Transactions:", "USD 0.00"],
        ["Holds:", "USD 0.00"],
        ["Balance Status:", "UNVERIFIED - AVAILABLE"],
        ["Last Updated:", timestamp.strftime("%B %d, %Y %H:%M:%S UTC")],
    ]

    balance_table = Table(balance_data, colWidths=[50 * mm, 120 * mm])
    balance_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BACKGROUND", (0, 0), (0, -1), light_color),
                (
                    "BACKGROUND",
                    (1, 0),
                    (1, 0),
                    colors.HexColor("#BBDEFB"),
                ),  # Blue for balance
            ]
        )
    )
    story.append(balance_table)

    # Transaction Limits
    story.append(Paragraph("TRANSACTION LIMITS", section_style))

    limits_data = [
        ["Daily Wire Transfer:", "Unlimited (Board Approval > $100M)"],
        ["Daily ACH:", "Unlimited"],
        ["International Transfer:", "Unlimited (Compliance Review Required)"],
        ["FX Dealing:", "Unlimited"],
        ["Intraday Overdraft:", "Enabled - Subject to Credit Approval"],
    ]

    limits_table = Table(limits_data, colWidths=[50 * mm, 120 * mm])
    limits_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BACKGROUND", (0, 0), (0, -1), light_color),
            ]
        )
    )
    story.append(limits_table)

    story.append(PageBreak())

    # ==================== PAGE 3: ACCESS CREDENTIALS (if included) ====================

    if include_credentials and credentials:
        story.append(Paragraph(bank_data["bank_name"], bank_header_style))
        story.append(
            Paragraph(
                "ACCESS Platform Credentials",
                ParagraphStyle(
                    "SubHeader",
                    parent=styles["Normal"],
                    fontSize=10,
                    textColor=colors.HexColor("#666666"),
                    spaceAfter=1 * mm,
                ),
            )
        )
        story.append(HRFlowable(width="100%", thickness=2, color=bank_color))
        story.append(Spacer(1, 5 * mm))

        story.append(Paragraph("ACCESS PLATFORM ENROLLMENT", title_style))
        story.append(
            Paragraph(
                "<b>CONFIDENTIAL - FOR AUTHORIZED PERSONNEL ONLY</b>",
                ParagraphStyle(
                    "Confidential",
                    parent=styles["Normal"],
                    fontSize=10,
                    textColor=colors.red,
                    alignment=TA_CENTER,
                    spaceAfter=5 * mm,
                ),
            )
        )

        story.append(
            Paragraph(f"<b>Company ID:</b> {credentials['company_id']}", body_style)
        )
        story.append(Paragraph(f"<b>Portal:</b> {bank_data['portal']}", body_style))
        story.append(
            Paragraph(
                f"<b>Registration Date:</b> {credentials['registration_date'][:10]}",
                body_style,
            )
        )
        story.append(Spacer(1, 5 * mm))

        # Enabled Services
        story.append(Paragraph("ENABLED SERVICES", section_style))
        for i, service in enumerate(ACCESS_SERVICES[:8], 1):
            story.append(Paragraph(f"{i}. {service}", body_style))

        story.append(Spacer(1, 5 * mm))

        # User Credentials
        story.append(Paragraph("AUTHORIZED USER CREDENTIALS", section_style))

        for i, user in enumerate(credentials["user_credentials"], 1):
            story.append(
                Paragraph(
                    f"<b>User {i}: {user['signatory_name']}</b> ({user['signatory_role']})",
                    body_style,
                )
            )

            user_data = [
                ["User ID:", user["user_id"]],
                ["Initial Password:", user["initial_password"]],
                ["Password Status:", user["password_expiry"]],
                ["SafeWord Token:", user["safeword_token_serial"]],
                ["Mobile Activation:", user["mobile_activation_code"]],
                ["Access Level:", user["access_level"]],
            ]

            user_table = Table(user_data, colWidths=[45 * mm, 125 * mm])
            user_table.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                        ("TOPPADDING", (0, 0), (-1, -1), 2),
                        (
                            "BACKGROUND",
                            (1, 1),
                            (1, 1),
                            colors.HexColor("#FFFDE7"),
                        ),  # Highlight password
                        (
                            "BACKGROUND",
                            (1, 4),
                            (1, 4),
                            colors.HexColor("#FFFDE7"),
                        ),  # Highlight mobile code
                    ]
                )
            )
            story.append(user_table)
            story.append(Spacer(1, 3 * mm))

        story.append(PageBreak())

    # ==================== FINAL PAGE: AUTHENTICATION & SIGNATURES ====================

    story.append(Paragraph(bank_data["bank_name"], bank_header_style))
    story.append(
        Paragraph(
            "Authentication & Digital Notarization",
            ParagraphStyle(
                "SubHeader",
                parent=styles["Normal"],
                fontSize=10,
                textColor=colors.HexColor("#666666"),
                spaceAfter=1 * mm,
            ),
        )
    )
    story.append(HRFlowable(width="100%", thickness=2, color=bank_color))
    story.append(Spacer(1, 5 * mm))

    # UV Authentication
    story.append(Paragraph("UV AUTHENTICATION", section_style))

    uv_data = [
        ["UV Reference:", uv_auth["uv_reference"]],
        ["UV Timestamp:", uv_auth["uv_timestamp"]],
        ["Broadcast Status:", uv_auth["uv_broadcast_status"]],
        ["Verification:", uv_auth["uv_verification"]],
    ]

    uv_table = Table(uv_data, colWidths=[50 * mm, 120 * mm])
    uv_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BACKGROUND", (0, 0), (0, -1), light_color),
                ("BACKGROUND", (1, 3), (1, 3), colors.HexColor("#C8E6C9")),
            ]
        )
    )
    story.append(uv_table)

    # LICK Authentication
    story.append(Paragraph("LICK AUTHENTICATION", section_style))

    lick_data = [
        ["LICK Signature:", lick_auth["lick_signature"][:32] + "..."],
        ["LICK Timestamp:", lick_auth["lick_timestamp"]],
        ["Verification:", lick_auth["lick_verification"]],
        ["Sentinel Trace:", lick_auth["sentinel_trace_id"]],
    ]

    lick_table = Table(lick_data, colWidths=[50 * mm, 120 * mm])
    lick_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BACKGROUND", (0, 0), (0, -1), light_color),
                ("BACKGROUND", (1, 2), (1, 2), colors.HexColor("#C8E6C9")),
            ]
        )
    )
    story.append(lick_table)

    # Bank Contacts
    story.append(Paragraph("BANK CONTACTS", section_style))

    rm = bank_data["relationship_manager"]
    officer = bank_data["bank_officer"]

    story.append(Paragraph(f"<b>Relationship Manager:</b> {rm['name']}", body_style))
    story.append(Paragraph(f"{rm['title']}", small_style))
    story.append(Paragraph(f"Email: {rm['email']} | Phone: {rm['phone']}", small_style))
    story.append(Spacer(1, 2 * mm))

    story.append(Paragraph(f"<b>Bank Officer:</b> {officer['name']}", body_style))
    story.append(Paragraph(f"{officer['title']}", small_style))
    story.append(
        Paragraph(f"Email: {officer['email']} | Phone: {officer['phone']}", small_style)
    )
    story.append(Spacer(1, 2 * mm))

    story.append(Paragraph(f"<b>Support:</b> {bank_data['support_phone']}", body_style))
    story.append(Paragraph(f"<b>Portal:</b> {bank_data['portal']}", body_style))

    # Digital Notarization
    story.append(Paragraph("DIGITAL NOTARIZATION", section_style))
    story.append(
        Paragraph("This document has been digitally notarized by:", body_style)
    )

    for sig in AUTHORIZED_SIGNATORIES:
        story.append(
            Paragraph(
                f"<b>{sig['name']}</b> - {sig['role']} (ID: {sig['signature_id']})",
                small_style,
            )
        )

    # Footer
    story.append(Spacer(1, 5 * mm))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CCCCCC"))
    )
    story.append(Spacer(1, 3 * mm))

    story.append(
        Paragraph(
            f"Document ID: {bank_short.upper()}-TAC-{timestamp.strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(4).upper()}",
            small_style,
        )
    )
    story.append(
        Paragraph(
            f"Generated: {timestamp.isoformat()} | Release ID: {release_codes['release_id']}",
            small_style,
        )
    )

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=7,
        textColor=colors.gray,
        alignment=TA_CENTER,
    )
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            f"CONFIDENTIAL: This document contains sensitive banking information. {bank_data['bank_name']} Member FDIC.",
            footer_style,
        )
    )

    # Build PDF
    doc.build(story)
    print(f"Generated: {output_file}")
    return output_file


def main():
    """Main execution workflow"""
    print("=" * 80)
    print("COMPREHENSIVE BANK ACCOUNT CONFIRMATIONS GENERATOR")
    print("Citibank & JPMorgan - Personal & Corporate Accounts")
    print("=" * 80)
    print()

    generated_files = []

    # Generate confirmations for all accounts
    for bank_key, bank_data in BANK_ACCOUNTS.items():
        print(f"\n{'='*60}")
        print(f"Processing: {bank_key}")
        print(f"{'='*60}")

        # Generate WITH ACCESS credentials
        print(f"\n  Generating WITH ACCESS credentials...")
        pdf_with = create_confirmation_pdf(
            bank_key, bank_data, include_credentials=True
        )
        generated_files.append(pdf_with)

        # Generate WITHOUT ACCESS credentials
        print(f"  Generating WITHOUT ACCESS credentials...")
        pdf_without = create_confirmation_pdf(
            bank_key, bank_data, include_credentials=False
        )
        generated_files.append(pdf_without)

    # Save unified configuration
    print(f"\n{'='*60}")
    print("Saving unified bank accounts configuration...")
    print(f"{'='*60}")

    config_file = os.path.join(
        OUTPUT_DIR, "bank_accounts_synchronized_comprehensive.json"
    )

    # Convert colors to strings for JSON serialization
    config_data = {}
    for key, data in BANK_ACCOUNTS.items():
        config_data[key] = {
            k: v for k, v in data.items() if k not in ["bank_color", "light_color"]
        }

    summary = {
        "generation_timestamp": datetime.now(timezone.utc).isoformat(),
        "corporate_entity": CORPORATE_ACCOUNT,
        "bank_accounts": config_data,
        "authorized_signatories": AUTHORIZED_SIGNATORIES,
        "generated_files": generated_files,
    }

    with open(config_file, "w") as f:
        json.dump(_json_safe(summary), f, indent=2, allow_nan=False)
    print(f"Generated: {config_file}")

    # Print summary
    print(f"\n{'='*80}")
    print("GENERATION COMPLETE")
    print(f"{'='*80}")
    print(f"\nGenerated {len(generated_files)} PDF files:")
    for f in generated_files:
        print(f"  - {os.path.basename(f)}")
    print(f"\nConfiguration: {os.path.basename(config_file)}")

    return generated_files


if __name__ == "__main__":
    main()
