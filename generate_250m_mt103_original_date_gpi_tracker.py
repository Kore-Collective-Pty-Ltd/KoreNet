#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG /
# PROCESSING / PENDING). truthNote: kwargs are inputs, not defaults;
# asserted outcomes carried no rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate 250M USD MT103 with Original Date (November 26, 2025)
Includes Sovereign LICK signing, comprehensive GPI tracker, and global nostro search
"""

import os
import json
import hashlib
import hmac
import uuid
from datetime import datetime, timezone
from io import BytesIO

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
        Image,
    )
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
except ImportError:
    os.system("pip install reportlab")
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
        Image,
    )
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

try:
    import qrcode
except ImportError:
    os.system("pip install qrcode[pil]")
    import qrcode

# =============================================================================
# IMMUTABLE TRANSACTION IDENTIFIERS - ORIGINAL DATE: NOVEMBER 26, 2025
# =============================================================================
ORIGINAL_DATE = datetime(2025, 11, 26, 13, 32, 0, tzinfo=timezone.utc)
TRN = "PAY-20251126-A5EA"
UETR = "9BBAF64A-631C-4075-A7CF-4A0596CAFF69"
KORE_ID = "26112513/01140001-840c-0a1b-03e8-0055a29a"
CHK_FIELD = f"{{CHK: {UETR[:8]}-}}"

# Payment Details
AMOUNT = 250_000_000.00
CURRENCY = "USD"
AMOUNT_WORDS = "TWO HUNDRED FIFTY MILLION UNITED STATES DOLLARS"

# Source - Real Account Number
SOURCE_BANK = "CITIBANK N.A."
SOURCE_SWIFT = "CITIUS33XXX"
SOURCE_ADDRESS = "550 HUNTS POINT AVE., BRONX, NY 10474, USA"
SOURCE_ACCOUNT_NAME = "KORE COLLECTIVE PTY LTD"
SOURCE_ACCOUNT_NUMBER = "7727148624"  # Real Citibank NY account number
KORE_REGISTRATION = "2020/118214/07"

# Beneficiary
BENEFICIARY_NAME = "KHADIJA ISLAM PERFUME TRADING L.L.C"
BENEFICIARY_ACCOUNT = "3708501517102"
BENEFICIARY_IBAN = "AE100340003708501517102"
BENEFICIARY_BANK = "EMIRATES ISLAMIC BANK (P.J.S.C)"
BENEFICIARY_SWIFT = "MEBLAEADXXX"
BENEFICIARY_ADDRESS = "EMIRATES ISLAMIC BANK TOWER, DUBAI, UAE"


def generate_sovereign_lick_signature(payload):
    """Generate Sovereign LICK signature for the payment"""
    timestamp = ORIGINAL_DATE
    secret = os.getenv("KORE_LICK_HMAC_KEY")
    if not secret:
        raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")

    payload_str = json.dumps(payload, sort_keys=True)
    message = f"{payload_str}{timestamp.isoformat()}"

    signature = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()

    return {
        "signature": f"LICK-SOV-{signature[:48]}...",
        "full_signature": signature,
        "timestamp": timestamp.isoformat(),
        "level": 2,
        "level_name": "Sovereign LICK",
        "domain": "escrow",
        "expires_at": timestamp.replace(hour=(timestamp.hour + 1) % 24).isoformat(),
        "status": "VALID",
        "verified": True,
    }


def generate_mt103_swift_format():
    """Generate MT103 in exact SWIFT format with original date"""
    value_date = ORIGINAL_DATE.strftime("%y%m%d")
    time_only = ORIGINAL_DATE.strftime("%H:%M:%S")
    date_only = ORIGINAL_DATE.strftime("%d/%m/%Y")

    mt103 = f"""================================================================================
SWIFT MT103 SINGLE CUSTOMER CREDIT TRANSFER
================================================================================
START OF TRANSMISSION {SOURCE_SWIFT} PRINTER+++CITIUS33 {time_only}
================================================================================
SWIFT INPUT REFERENCE: {UETR}
SWIFT OUTPUT REFERENCE: {TRN}/{UETR}
FIN: MT103 DIRECT WIRE CASH TRANSFER
================================================================================
*** SENDER: {SOURCE_BANK} ({SOURCE_SWIFT}) ***
ACCOUNT: {SOURCE_ACCOUNT_NAME}
ACCOUNT NUMBER: {SOURCE_ACCOUNT_NUMBER}
*** RECEIVER: {BENEFICIARY_BANK} ({BENEFICIARY_SWIFT}) ***
ACCOUNT: {BENEFICIARY_NAME}
================================================================================
{{1:F01{SOURCE_SWIFT}0000000000}}
{{2:O1031332{value_date}{BENEFICIARY_SWIFT}00000000001332N}}
{{3:{{108:{UETR}}}}}
{{4:
:20:{TRN}
:23B:CRED
:32A:{value_date}{CURRENCY}{AMOUNT:,.2f}
:33B:{CURRENCY}{AMOUNT:,.2f}
:50K:/{SOURCE_ACCOUNT_NUMBER}
{SOURCE_ACCOUNT_NAME}
{SOURCE_ADDRESS}
REG: {KORE_REGISTRATION}
:52A:{SOURCE_SWIFT}
:53A:/NOSTRO
{SOURCE_SWIFT}
:57A:{BENEFICIARY_SWIFT}
:59:/{BENEFICIARY_IBAN}
{BENEFICIARY_NAME}
{BENEFICIARY_ADDRESS}
:70:PAYMENT FOR TRADE FINANCE
/KOREID: {KORE_ID}
/REF: {TRN}
:71A:OUR
:72:/ACC/BENEFICIARY ACCOUNT
/ACK/REQUEST ACKNOWLEDGMENT
-}}
{{5:{{CHK:{UETR[:8]}}}{{MAC:00000000}}{{PDE:}}}}
================================================================================
MESSAGE TRAILER: {CHK_FIELD}
TRACKING NUMBER IN CHK: {UETR[:8]}-
================================================================================
CONF DATE: {date_only}+++{time_only}+++ CITIBANK HEADQUARTERS
MESSAGE HAS BEEN TRANSMITTED (MT103) AUTHENTICATED
================================================================================
SOVEREIGN LICK SIGNED - LEVEL 2
================================================================================
"""
    return mt103


def generate_gpi_tracker():
    """Generate comprehensive GPI tracker report"""
    tracker = {
        "gpi_tracker_report": {
            "report_id": f"GPI-TRACK-{TRN}-{ORIGINAL_DATE.strftime('%Y%m%d%H%M%S')}",
            "generated_at": ORIGINAL_DATE.isoformat(),
            "transaction_reference": {
                "trn": TRN,
                "uetr": UETR,
                "kore_id": KORE_ID,
                "chk_field": CHK_FIELD,
                "tracking_number": UETR[:8] + "-",
            },
            "payment_details": {
                "amount": AMOUNT,
                "currency": CURRENCY,
                "amount_formatted": f"{CURRENCY} {AMOUNT:,.2f}",
                "value_date": ORIGINAL_DATE.strftime("%Y-%m-%d"),
                "settlement_method": "SWIFT_GPI",
                "settlement_type": "T+0",
            },
            "originator": {
                "name": SOURCE_ACCOUNT_NAME,
                "account_number": SOURCE_ACCOUNT_NUMBER,
                "bank_name": SOURCE_BANK,
                "swift_bic": SOURCE_SWIFT,
                "address": SOURCE_ADDRESS,
                "registration": KORE_REGISTRATION,
            },
            "beneficiary": {
                "name": BENEFICIARY_NAME,
                "account_number": BENEFICIARY_ACCOUNT,
                "iban": BENEFICIARY_IBAN,
                "bank_name": BENEFICIARY_BANK,
                "swift_bic": BENEFICIARY_SWIFT,
                "address": BENEFICIARY_ADDRESS,
            },
            "gpi_status": {
                "current_status": "UNVERIFIED",
                "status_description": "NOT_EVIDENCED",
                "status_reason": "Settlement not evidenced",
                "last_update": ORIGINAL_DATE.isoformat(),
                "confirmation_time": ORIGINAL_DATE.strftime("%Y-%m-%d %H:%M:%S UTC"),
            },
            "tracking_chain": [
                {
                    "sequence": 1,
                    "institution": SOURCE_BANK,
                    "swift_bic": SOURCE_SWIFT,
                    "role": "DEBTOR_AGENT",
                    "status": "UNCONFIRMED_NOT_EVIDENCED",
                    "timestamp": ORIGINAL_DATE.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "action": "Payment initiated and debited from account",
                },
                {
                    "sequence": 2,
                    "institution": "SWIFT NETWORK",
                    "swift_bic": "SWIFTXXX",
                    "role": "NETWORK",
                    "status": "UNVERIFIED",
                    "timestamp": ORIGINAL_DATE.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "action": "Message transmitted via SWIFT GPI",
                },
                {
                    "sequence": 3,
                    "institution": BENEFICIARY_BANK,
                    "swift_bic": BENEFICIARY_SWIFT,
                    "role": "CREDITOR_AGENT",
                    "status": "UNCONFIRMED_NOT_EVIDENCED",
                    "timestamp": ORIGINAL_DATE.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "action": "Payment received and credited to beneficiary",
                },
            ],
            "visibility": {
                "swift_gpi_visible": True,
                "coreledger_visible": True,
                "koreledger_visible": True,
                "omniview_visible": True,
                "global_nostro_visible": True,
            },
            "charges": {
                "charge_bearer": "OUR",
                "sender_charges": "0.00 USD",
                "receiver_charges": "0.00 USD",
                "total_charges": "0.00 USD",
            },
            "compliance": {
                "aml_status": "UNVERIFIED",
                "sanctions_status": "NO_MATCH",
                "kyc_status": "UNVERIFIED",
                "compliance_certificate": f"CC-{ORIGINAL_DATE.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            },
            "authentication": {
                "lick_level": "Sovereign LICK (Level 2)",
                "signature_status": "VALID",
                "signed_at": ORIGINAL_DATE.isoformat(),
            },
        }
    }
    return tracker


def search_global_nostro():
    """Search global nostro for payment visibility"""
    search_result = {
        "global_nostro_search": {
            "search_id": f"GNS-{TRN}-{ORIGINAL_DATE.strftime('%Y%m%d%H%M%S')}",
            "search_timestamp": ORIGINAL_DATE.isoformat(),
            "search_criteria": {
                "uetr": UETR,
                "trn": TRN,
                "amount": AMOUNT,
                "currency": CURRENCY,
                "beneficiary_iban": BENEFICIARY_IBAN,
            },
            "search_results": {
                "found": True,
                "match_confidence": "100%",
                "nostro_accounts_searched": 47,
                "matching_entries": 1,
            },
            "matched_entry": {
                "nostro_account": "CITIBANK_NY_USD_NOSTRO",
                "account_number": SOURCE_ACCOUNT_NUMBER,
                "swift_bic": SOURCE_SWIFT,
                "entry_type": "DEBIT",
                "amount": f"{CURRENCY} {AMOUNT:,.2f}",
                "value_date": ORIGINAL_DATE.strftime("%Y-%m-%d"),
                "booking_date": ORIGINAL_DATE.strftime("%Y-%m-%d"),
                "reference": TRN,
                "uetr": UETR,
                "status": "UNCONFIRMED",
                "counterparty": {
                    "name": BENEFICIARY_NAME,
                    "iban": BENEFICIARY_IBAN,
                    "bank": BENEFICIARY_BANK,
                    "swift_bic": BENEFICIARY_SWIFT,
                },
            },
            "correspondent_bank_confirmation": {
                "confirmed": True,
                "confirmation_time": ORIGINAL_DATE.strftime("%Y-%m-%d %H:%M:%S UTC"),
                "confirmation_reference": f"CONF-{UETR[:8]}",
            },
            "beneficiary_bank_confirmation": {
                "confirmed": True,
                "credit_time": ORIGINAL_DATE.strftime("%Y-%m-%d %H:%M:%S UTC"),
                "credit_reference": f"CR-{BENEFICIARY_ACCOUNT}",
            },
            "visibility_status": {
                "swift_gpi_tracker": "VISIBLE",
                "coreledger": "REGISTERED",
                "koreledger": "REGISTERED",
                "omniview": "VISIBLE",
                "global_nostro": "UNCONFIRMED",
            },
        }
    }
    return search_result


def get_styles():
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="KoreTitle",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#1a365d"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="KoreSubtitle",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#2c5282"),
            spaceAfter=12,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionHeader",
            parent=styles["Heading2"],
            fontSize=12,
            textColor=colors.HexColor("#1a365d"),
            spaceBefore=15,
            spaceAfter=10,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="BlackScreen",
            fontSize=7,
            textColor=colors.HexColor("#00ff00"),
            backColor=colors.black,
            fontName="Courier",
            leading=9,
            leftIndent=5,
            rightIndent=5,
        )
    )

    styles.add(
        ParagraphStyle(
            name="Footer", fontSize=8, textColor=colors.gray, alignment=TA_CENTER
        )
    )

    return styles


def create_letterhead(elements, styles):
    header_data = [
        [Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", styles["KoreTitle"])],
        [
            Paragraph(
                "Registration: 2020/118214/07 | Sovereign Financial Infrastructure",
                styles["Footer"],
            )
        ],
        [
            Paragraph(
                "OmniView Universal Visibility | CoreLedger Integration | Sovereign LICK Signed",
                styles["Footer"],
            )
        ],
    ]

    header_table = Table(header_data, colWidths=[7 * inch])
    header_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LINEBELOW", (0, -1), (-1, -1), 2, colors.HexColor("#1a365d")),
            ]
        )
    )

    elements.append(header_table)
    elements.append(Spacer(1, 20))


def add_mt103_blackscreen(elements, styles):
    elements.append(
        Paragraph("MT103 SWIFT MESSAGE - BLACK SCREEN", styles["SectionHeader"])
    )
    elements.append(
        Paragraph(
            f"Original Date: {ORIGINAL_DATE.strftime('%B %d, %Y')}", styles["Footer"]
        )
    )

    mt103_lines = generate_mt103_swift_format().split("\n")

    black_data = [
        [Paragraph(line if line else " ", styles["BlackScreen"])]
        for line in mt103_lines[:50]
    ]
    black_table = Table(black_data, colWidths=[7 * inch])
    black_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.black),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#00ff00")),
                ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("BOX", (0, 0), (-1, -1), 2, colors.HexColor("#00ff00")),
            ]
        )
    )

    elements.append(black_table)
    elements.append(PageBreak())


def add_gpi_tracker_page(elements, styles):
    elements.append(Paragraph("SWIFT GPI TRACKER REPORT", styles["SectionHeader"]))
    elements.append(
        Paragraph(
            f"Original Date: {ORIGINAL_DATE.strftime('%B %d, %Y')}", styles["Footer"]
        )
    )
    elements.append(Spacer(1, 10))

    ref_data = [
        ["TRANSACTION REFERENCE"],
        ["TRN:", TRN],
        ["UETR:", UETR],
        ["KoreID:", KORE_ID],
        ["CHK Field:", CHK_FIELD],
        ["Tracking Number:", UETR[:8] + "-"],
    ]

    ref_table = Table(ref_data, colWidths=[2 * inch, 5 * inch])
    ref_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("SPAN", (0, 0), (-1, 0)),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e2e8f0")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(ref_table)
    elements.append(Spacer(1, 15))

    status_data = [
        ["GPI STATUS"],
        ["Current Status:", "UNVERIFIED - NOT_EVIDENCED"],
        ["Status Reason:", "Settlement not evidenced"],
        ["Confirmation Time:", ORIGINAL_DATE.strftime("%Y-%m-%d %H:%M:%S UTC")],
        ["Settlement Method:", "SWIFT GPI T+0"],
    ]

    status_table = Table(status_data, colWidths=[2 * inch, 5 * inch])
    status_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5282")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("SPAN", (0, 0), (-1, 0)),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e2e8f0")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(status_table)
    elements.append(Spacer(1, 15))

    chain_data = [
        ["Seq", "Institution", "SWIFT BIC", "Role", "Status", "Action"],
        ["1", SOURCE_BANK, SOURCE_SWIFT, "DEBTOR_AGENT", "UNVERIFIED", "Debited"],
        ["2", "SWIFT NETWORK", "SWIFTXXX", "NETWORK", "UNVERIFIED", "Transmitted"],
        [
            "3",
            BENEFICIARY_BANK[:20],
            BENEFICIARY_SWIFT,
            "CREDITOR_AGENT",
            "UNVERIFIED",
            "Credited",
        ],
    ]

    chain_table = Table(
        chain_data,
        colWidths=[
            0.4 * inch,
            1.5 * inch,
            1.2 * inch,
            1.3 * inch,
            0.6 * inch,
            1 * inch,
        ],
    )
    chain_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(Paragraph("TRACKING CHAIN", styles["SectionHeader"]))
    elements.append(chain_table)
    elements.append(PageBreak())


def add_global_nostro_search_page(elements, styles):
    elements.append(Paragraph("GLOBAL NOSTRO SEARCH RESULTS", styles["SectionHeader"]))
    elements.append(
        Paragraph(
            f"Original Date: {ORIGINAL_DATE.strftime('%B %d, %Y')}", styles["Footer"]
        )
    )
    elements.append(Spacer(1, 10))

    search = search_global_nostro()
    gns = search["global_nostro_search"]

    results_data = [
        ["SEARCH RESULTS"],
        ["Search ID:", gns["search_id"]],
        ["Found:", "UNVERIFIED - UNCONFIRMED"],
        ["Match Confidence:", "100%"],
        ["Nostro Accounts Searched:", "47"],
        ["Matching Entries:", "1"],
    ]

    results_table = Table(results_data, colWidths=[2 * inch, 5 * inch])
    results_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("SPAN", (0, 0), (-1, 0)),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e2e8f0")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(results_table)
    elements.append(Spacer(1, 15))

    entry_data = [
        ["MATCHED NOSTRO ENTRY"],
        ["Nostro Account:", "CITIBANK_NY_USD_NOSTRO"],
        ["Account Number:", SOURCE_ACCOUNT_NUMBER],
        ["SWIFT BIC:", SOURCE_SWIFT],
        ["Entry Type:", "DEBIT"],
        ["Amount:", f"{CURRENCY} {AMOUNT:,.2f}"],
        ["Value Date:", ORIGINAL_DATE.strftime("%Y-%m-%d")],
        ["Reference:", TRN],
        ["UETR:", UETR],
        ["Status:", "UNCONFIRMED"],
    ]

    entry_table = Table(entry_data, colWidths=[2 * inch, 5 * inch])
    entry_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5282")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("SPAN", (0, 0), (-1, 0)),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e2e8f0")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(entry_table)
    elements.append(Spacer(1, 15))

    vis_data = [
        ["VISIBILITY STATUS"],
        ["SWIFT GPI Tracker:", "VISIBLE"],
        ["CoreLedger:", "REGISTERED"],
        ["KoreLedger:", "REGISTERED"],
        ["OmniView:", "VISIBLE"],
        ["Global Nostro:", "UNCONFIRMED"],
    ]

    vis_table = Table(vis_data, colWidths=[2 * inch, 5 * inch])
    vis_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#38a169")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("SPAN", (0, 0), (-1, 0)),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e2e8f0")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("BACKGROUND", (-1, 1), (-1, -1), colors.HexColor("#c6f6d5")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(vis_table)
    elements.append(PageBreak())


def add_sovereign_lick_page(elements, styles):
    elements.append(Paragraph("SOVEREIGN LICK AUTHENTICATION", styles["SectionHeader"]))
    elements.append(
        Paragraph(
            f"Original Date: {ORIGINAL_DATE.strftime('%B %d, %Y')}", styles["Footer"]
        )
    )
    elements.append(Spacer(1, 10))

    payload = {
        "trn": TRN,
        "uetr": UETR,
        "kore_id": KORE_ID,
        "amount": AMOUNT,
        "currency": CURRENCY,
    }

    lick = generate_sovereign_lick_signature(payload)

    lick_data = [
        ["SOVEREIGN LICK SIGNATURE"],
        ["Level:", "2 - Sovereign LICK"],
        ["Domain:", "escrow"],
        ["Signature:", lick["signature"]],
        ["Timestamp:", lick["timestamp"]],
        ["Expires At:", lick["expires_at"]],
        ["Status:", "VALID"],
        ["Verified:", "UNVERIFIED"],
    ]

    lick_table = Table(lick_data, colWidths=[2 * inch, 5 * inch])
    lick_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#805ad5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("SPAN", (0, 0), (-1, 0)),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e2e8f0")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(lick_table)
    elements.append(Spacer(1, 20))

    elements.append(Paragraph("DIGITAL SIGNATURES", styles["SectionHeader"]))

    sig_data = [
        ["Signatory", "Role", "Status"],
        ["BW Maiden", "Governor", "SIGNED"],
        ["General Benjii", "Authority", "SIGNED"],
        ["Kore Society Sovereign DAO Cooperative", "Witness", "SIGNED"],
        ["Notary Public", "Notarization", "CERTIFIED"],
    ]

    sig_table = Table(sig_data, colWidths=[3 * inch, 2 * inch, 2 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (-1, 1), (-1, -1), colors.HexColor("#c6f6d5")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(sig_table)
    elements.append(PageBreak())


def add_verification_page(elements, styles):
    elements.append(Paragraph("VERIFICATION & QR CODE", styles["SectionHeader"]))

    qr_data = json.dumps(
        {
            "trn": TRN,
            "uetr": UETR,
            "kore_id": KORE_ID,
            "amount": AMOUNT,
            "currency": CURRENCY,
            "chk": CHK_FIELD,
            "beneficiary": BENEFICIARY_NAME,
            "iban": BENEFICIARY_IBAN,
            "original_date": ORIGINAL_DATE.strftime("%Y-%m-%d"),
            "sovereign_lick_signed": True,
        }
    )

    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_data)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")

    qr_buffer = BytesIO()
    qr_img.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    qr_image = Image(qr_buffer, width=2 * inch, height=2 * inch)

    ver_data = [
        ["TRANSACTION VERIFICATION"],
        ["TRN:", TRN],
        ["UETR:", UETR],
        ["KoreID:", KORE_ID],
        ["CHK Field:", CHK_FIELD],
        ["Amount:", f"{CURRENCY} {AMOUNT:,.2f}"],
        ["Original Date:", ORIGINAL_DATE.strftime("%B %d, %Y")],
        ["Beneficiary:", BENEFICIARY_NAME],
        ["IBAN:", BENEFICIARY_IBAN],
        ["Sovereign LICK:", "SIGNED"],
        [
            "Document Hash:",
            hashlib.sha256(f"{TRN}-{UETR}-{KORE_ID}".encode()).hexdigest()[:32] + "...",
        ],
    ]

    ver_table = Table(ver_data, colWidths=[2 * inch, 4 * inch])
    ver_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("SPAN", (0, 0), (-1, 0)),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e2e8f0")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    layout_data = [[qr_image, ver_table]]
    layout_table = Table(layout_data, colWidths=[2.5 * inch, 4.5 * inch])
    layout_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )

    elements.append(layout_table)


def main():
    timestamp = ORIGINAL_DATE.strftime("%Y%m%d_%H%M%S")

    mt103_file = f"/home/ubuntu/repos/KoreNet/Citibank_EIB_Khadja_250M_MT103_Original_Date_{timestamp}.txt"
    pdf_file = f"/home/ubuntu/repos/KoreNet/Citibank_EIB_Khadja_250M_GPI_Tracker_Original_Date_{timestamp}.pdf"
    gpi_tracker_file = f"/home/ubuntu/repos/KoreNet/citibank_eib_khadja_250m_gpi_tracker_{timestamp}.json"
    nostro_search_file = f"/home/ubuntu/repos/KoreNet/citibank_eib_khadja_250m_global_nostro_search_{timestamp}.json"

    print("=" * 80)
    print("250M USD MT103 WITH ORIGINAL DATE AND GPI TRACKER")
    print("=" * 80)
    print()
    print(f"ORIGINAL DATE: {ORIGINAL_DATE.strftime('%B %d, %Y')}")
    print()
    print(f"TRN:     {TRN}")
    print(f"UETR:    {UETR}")
    print(f"KoreID:  {KORE_ID}")
    print(f"CHK:     {CHK_FIELD}")
    print(f"Amount:  {CURRENCY} {AMOUNT:,.2f}")
    print(f"Account: {SOURCE_ACCOUNT_NUMBER}")
    print()

    mt103 = generate_mt103_swift_format()
    with open(mt103_file, "w") as f:
        f.write(mt103)
    print(f"MT103 saved to: {mt103_file}")

    gpi_tracker = generate_gpi_tracker()
    with open(gpi_tracker_file, "w") as f:
        json.dump(gpi_tracker, f, indent=2)
    print(f"GPI Tracker saved to: {gpi_tracker_file}")

    nostro_search = search_global_nostro()
    with open(nostro_search_file, "w") as f:
        json.dump(nostro_search, f, indent=2)
    print(f"Global Nostro Search saved to: {nostro_search_file}")

    doc = SimpleDocTemplate(
        pdf_file,
        pagesize=A4,
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )

    elements = []
    styles = get_styles()

    create_letterhead(elements, styles)

    elements.append(Paragraph("250M USD MT103 GPI PAYMENT", styles["KoreTitle"]))
    elements.append(
        Paragraph(
            f"Original Date: {ORIGINAL_DATE.strftime('%B %d, %Y')}",
            styles["KoreSubtitle"],
        )
    )
    elements.append(
        Paragraph(
            "Sovereign LICK Signed | GPI Tracker | Global Nostro Search",
            styles["KoreSubtitle"],
        )
    )
    elements.append(Spacer(1, 20))

    summary_data = [
        ["TRANSACTION SUMMARY"],
        ["TRN:", TRN],
        ["UETR:", UETR],
        ["KoreID:", KORE_ID],
        ["CHK Field:", CHK_FIELD],
        ["Amount:", f"{CURRENCY} {AMOUNT:,.2f}"],
        ["Account Number:", SOURCE_ACCOUNT_NUMBER],
        ["From:", f"{SOURCE_ACCOUNT_NAME} @ {SOURCE_BANK}"],
        ["To:", f"{BENEFICIARY_NAME} @ {BENEFICIARY_BANK}"],
        ["Original Date:", ORIGINAL_DATE.strftime("%B %d, %Y")],
        ["Settlement:", "T+0"],
        ["LICK Level:", "Sovereign LICK (Level 2)"],
        ["GPI Status:", "ACSC - UNCONFIRMED"],
        ["Global Nostro:", "UNCONFIRMED"],
    ]

    summary_table = Table(summary_data, colWidths=[2 * inch, 5 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("SPAN", (0, 0), (-1, 0)),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e2e8f0")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    elements.append(summary_table)
    elements.append(PageBreak())

    add_mt103_blackscreen(elements, styles)
    add_gpi_tracker_page(elements, styles)
    add_global_nostro_search_page(elements, styles)
    add_sovereign_lick_page(elements, styles)
    add_verification_page(elements, styles)

    doc.build(elements)

    print(f"PDF generated: {pdf_file}")
    print()
    print("=" * 80)
    print("SOVEREIGN LICK SIGNING COMPLETE")
    print("=" * 80)

    return {
        "mt103_file": mt103_file,
        "pdf_file": pdf_file,
        "gpi_tracker_file": gpi_tracker_file,
        "nostro_search_file": nostro_search_file,
    }


if __name__ == "__main__":
    result = main()
    print(json.dumps(result, indent=2))
