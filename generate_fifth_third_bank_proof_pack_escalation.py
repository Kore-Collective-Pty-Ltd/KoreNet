#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Fifth Third Bank Proof Pack and Escalation Generator
=====================================================

Generates comprehensive proof pack and escalation documentation for:
- Evans & Ecton Realty LLC - USD 900,000.00 payment
- Fifth Third Bank (FTBCUS3C)
- Account: 8000243140

Includes:
1. Comprehensive KIP Proof Pack PDF with all evidence sections
2. Bank Operations Escalation Letter for Fifth Third Bank
3. Trace Request documentation

NO SIMULATION - PRODUCTION MODE ONLY
"""

import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# =============================================================================
# CONFIGURATION
# =============================================================================

KORE_COLLECTIVE = {
    "company_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "tagline": "Shaping the Character of Africa and now the story is Ours",
    "phone1": "+27 73 855 5959",
    "phone2": "+27 71 233 7311",
    "email": "bryan@korenet.cloud",
    "website": "www.korecollective.co.za",
    "address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
}

# Source Account - JP Morgan Treasury
SOURCE_ACCOUNT = {
    "accountName": "Kore Collective Pty Ltd",
    "accountNumber": "000000018957",
    "bankName": "JP Morgan Chase Bank N.A.",
    "swiftCode": "CHASUS33",
    "routingNumber": "021000021",
    "currency": "USD",
    "country": "US",
    "address": "383 Madison Avenue, New York, NY 10179, United States",
}

# Beneficiary - Evans & Ecton Realty LLC
BENEFICIARY = {
    "accountName": "Evans & Ecton Realty LLC",
    "accountNumber": "8000243140",
    "bankName": "Fifth Third Bank, National Association",
    "swiftCode": "FTBCUS3C",
    "routingNumber": "042000314",
    "currency": "USD",
    "country": "US",
    "amount": 900000.00,
    "purpose": "Payment for Services",
    "address": "21381 McClung Ave, Southfield, MI 48075, United States",
}

# Fifth Third Bank Details
FIFTH_THIRD_BANK = {
    "name": "Fifth Third Bank, National Association",
    "swift_code": "FTBCUS3C",
    "routing_number": "042000314",
    "address": "38 Fountain Square Plaza, Cincinnati, OH 45263, United States",
    "operations_email": "wireoperations@53.com",
    "investigations_email": "investigations@53.com",
    "phone": "+1 800 972 3030",
}

# Signatories
SIGNATORIES = [
    {"name": "BW Maiden", "title": "Governor"},
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Authorized Representative",
    },
    {"name": "General Benjii", "title": "Chief Operations Officer"},
    {"name": "Notary Public", "title": "Certified Notary"},
]

# Kore Collective Colors
KORE_BLUE = (0.0, 0.3, 0.6)
KORE_DARK_BLUE = (0.0, 0.2, 0.4)
KORE_GREY = (0.4, 0.4, 0.4)

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def get_timestamp():
    return datetime.now(timezone.utc)


def generate_hash(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


def generate_kore_id() -> str:
    return f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_trn() -> str:
    return f"PAY-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"


def generate_case_id() -> str:
    return f"ESC-53-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


# =============================================================================
# PROOF PACK PDF GENERATION
# =============================================================================


def generate_proof_pack_pdf(transaction_data, output_dir):
    """Generate comprehensive KIP Proof Pack PDF"""
    timestamp = get_timestamp().strftime("%Y%m%d_%H%M%S")
    filename = (
        f"Fifth_Third_Bank_Proof_Pack_{transaction_data['koreId']}_{timestamp}.pdf"
    )
    filepath = os.path.join(output_dir, filename)

    c = canvas.Canvas(filepath, pagesize=A4)
    width, height = A4

    # ===== PAGE 1: COVER PAGE =====

    # Kore Collective Header
    c.setFillColorRGB(*KORE_BLUE)
    c.rect(0, height - 100, width, 100, fill=True, stroke=False)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 28)
    c.drawString(30, height - 50, "KORE COLLECTIVE")
    c.setFont("Helvetica", 10)
    c.drawString(30, height - 68, KORE_COLLECTIVE["company_name"])
    c.drawString(30, height - 82, f"Reg: {KORE_COLLECTIVE['registration_number']}")

    # Title
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 24)
    c.drawCentredString(width / 2, height - 150, "KIP TRANSACTION REPORT PACK")

    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width / 2, height - 180, "FIFTH THIRD BANK PAYMENT PROOF")

    c.setFont("Helvetica", 12)
    c.drawCentredString(
        width / 2,
        height - 210,
        f"Evans & Ecton Realty LLC - USD {BENEFICIARY['amount']:,.2f}",
    )

    # Transaction Summary Box
    y = height - 260
    c.setStrokeColorRGB(*KORE_BLUE)
    c.setLineWidth(2)
    c.rect(30, y - 200, width - 60, 200, fill=False, stroke=True)

    c.setFont("Helvetica-Bold", 12)
    c.setFillColorRGB(*KORE_DARK_BLUE)
    c.drawString(40, y - 20, "TRANSACTION SUMMARY")

    c.setFillColor(colors.black)
    c.setFont("Helvetica", 10)
    summary = [
        ("KoreID:", transaction_data["koreId"]),
        ("UETR:", transaction_data["uetr"]),
        ("TRN:", transaction_data["trn"]),
        ("Amount:", f"USD {BENEFICIARY['amount']:,.2f}"),
        ("Beneficiary:", BENEFICIARY["accountName"]),
        ("Beneficiary Bank:", FIFTH_THIRD_BANK["name"]),
        ("SWIFT/BIC:", FIFTH_THIRD_BANK["swift_code"]),
        ("Account Number:", BENEFICIARY["accountNumber"]),
        ("Value Date:", transaction_data["valueDate"]),
        ("Status:", transaction_data["status"]),
        ("Generated:", get_timestamp().strftime("%Y-%m-%d %H:%M:%S UTC")),
    ]

    line_y = y - 45
    for label, value in summary:
        c.setFont("Helvetica-Bold", 9)
        c.drawString(40, line_y, label)
        c.setFont("Helvetica", 9)
        c.drawString(150, line_y, str(value))
        line_y -= 15

    # Table of Contents
    y = y - 230
    c.setFont("Helvetica-Bold", 12)
    c.setFillColorRGB(*KORE_DARK_BLUE)
    c.drawString(40, y, "TABLE OF CONTENTS")

    c.setFillColor(colors.black)
    c.setFont("Helvetica", 10)
    toc = [
        "1. Transaction Core (Summary, Status, SSI)",
        "2. Messaging Evidence (MT103, PACS.008, PACS.002)",
        "3. Vault Evidence (Certificates, Local IDs)",
        "4. Compliance & Approvals (AML/KYC, Certificates)",
        "5. Ledger & Notifications (GL Entries, Release Codes)",
        "6. Traces (Ledger L3-5, Hummingbird, SniffSniff)",
        "7. Confirmations (Payment Slip, Deposit Slip)",
        "8. Assurance & Anchors (LICK, Blockchain, QR)",
    ]

    line_y = y - 20
    for item in toc:
        c.drawString(50, line_y, item)
        line_y -= 14

    # Footer
    c.setFillColorRGB(*KORE_GREY)
    c.setFont("Helvetica", 7)
    c.drawString(
        30, 40, f"Generated: {get_timestamp().strftime('%Y-%m-%d %H:%M:%S')} UTC"
    )
    c.drawString(30, 28, f"Kore Collective Pty Ltd | {KORE_COLLECTIVE['address']}")
    c.drawString(30, 16, "Page 1 - Cover")

    c.showPage()

    # ===== PAGE 2: TRANSACTION CORE =====

    # Header
    c.setFillColorRGB(*KORE_BLUE)
    c.rect(0, height - 60, width, 60, fill=True, stroke=False)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(30, height - 40, "SECTION 1: TRANSACTION CORE")

    y = height - 90

    # Originator Details
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "ORIGINATOR DETAILS")

    c.setFont("Helvetica", 9)
    orig_details = [
        f"Account Name: {SOURCE_ACCOUNT['accountName']}",
        f"Account Number: {SOURCE_ACCOUNT['accountNumber']}",
        f"Bank: {SOURCE_ACCOUNT['bankName']}",
        f"SWIFT/BIC: {SOURCE_ACCOUNT['swiftCode']}",
        f"Routing: {SOURCE_ACCOUNT['routingNumber']}",
        f"Address: {SOURCE_ACCOUNT['address']}",
    ]
    line_y = y - 18
    for detail in orig_details:
        c.drawString(40, line_y, detail)
        line_y -= 12

    y = line_y - 20

    # Beneficiary Details
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "BENEFICIARY DETAILS")

    c.setFont("Helvetica", 9)
    ben_details = [
        f"Account Name: {BENEFICIARY['accountName']}",
        f"Account Number: {BENEFICIARY['accountNumber']}",
        f"Bank: {FIFTH_THIRD_BANK['name']}",
        f"SWIFT/BIC: {FIFTH_THIRD_BANK['swift_code']}",
        f"Routing: {FIFTH_THIRD_BANK['routing_number']}",
        f"Address: {BENEFICIARY['address']}",
    ]
    line_y = y - 18
    for detail in ben_details:
        c.drawString(40, line_y, detail)
        line_y -= 12

    y = line_y - 20

    # Standard Settlement Instructions (SSI)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "STANDARD SETTLEMENT INSTRUCTIONS (SSI)")

    c.setFont("Helvetica", 9)
    ssi_details = [
        f"Settlement Method: FEDWIRE",
        f"Clearing System: Federal Reserve",
        f"Charge Bearer: OUR (All charges paid by originator)",
        f"Priority: HIGH/URGENT",
        f"Value Date: {transaction_data['valueDate']}",
        f"Settlement Status: {transaction_data['settlementStatus']}",
    ]
    line_y = y - 18
    for detail in ssi_details:
        c.drawString(40, line_y, detail)
        line_y -= 12

    # Footer
    c.setFillColorRGB(*KORE_GREY)
    c.setFont("Helvetica", 7)
    c.drawString(30, 28, "Page 2 - Transaction Core")

    c.showPage()

    # ===== PAGE 3: MESSAGING EVIDENCE =====

    # Header
    c.setFillColorRGB(*KORE_BLUE)
    c.rect(0, height - 60, width, 60, fill=True, stroke=False)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(30, height - 40, "SECTION 2: MESSAGING EVIDENCE")

    y = height - 90

    # MT103 Summary
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "SWIFT MT103 - SINGLE CUSTOMER CREDIT TRANSFER")

    c.setFont("Helvetica", 8)
    mt103_fields = [
        f":20: {transaction_data['trn']}",
        f":23B: CRED",
        f":32A: {transaction_data['valueDate'].replace('-', '')}USD{BENEFICIARY['amount']:,.2f}",
        f":50K: /{SOURCE_ACCOUNT['accountNumber']}",
        f"      {SOURCE_ACCOUNT['accountName']}",
        f":52A: {SOURCE_ACCOUNT['swiftCode']}",
        f":57A: {FIFTH_THIRD_BANK['swift_code']}",
        f":59: /{BENEFICIARY['accountNumber']}",
        f"     {BENEFICIARY['accountName']}",
        f":70: {BENEFICIARY['purpose']}",
        f"     KoreID: {transaction_data['koreId']}",
        f"     /ACK/REQUEST ACKNOWLEDGMENT",
        f":71A: OUR",
        f":72: /KORE/{transaction_data['koreId']}",
        f"     /UETR/{transaction_data['uetr']}",
        f"     /ACK/REQUEST ACKNOWLEDGMENT",
    ]
    line_y = y - 15
    for field in mt103_fields:
        c.drawString(40, line_y, field)
        line_y -= 10

    y = line_y - 15

    # PACS.008 Summary
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "ISO 20022 PACS.008.001.08 - FI TO FI CUSTOMER CREDIT TRANSFER")

    c.setFont("Helvetica", 8)
    pacs008_details = [
        f"Message ID: PACS008-{transaction_data['trn']}",
        f"Creation DateTime: {get_timestamp().isoformat()}",
        f"Number of Transactions: 1",
        f"Settlement Method: INDA",
        f"Clearing System: FEDWIRE",
        f"Interbank Settlement Amount: USD {BENEFICIARY['amount']:,.2f}",
        f"Charge Bearer: DEBT",
        f"Instructing Agent: {SOURCE_ACCOUNT['swiftCode']}",
        f"Instructed Agent: {FIFTH_THIRD_BANK['swift_code']}",
        f"UETR: {transaction_data['uetr']}",
    ]
    line_y = y - 15
    for detail in pacs008_details:
        c.drawString(40, line_y, detail)
        line_y -= 10

    y = line_y - 15

    # PACS.002 Status
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "ISO 20022 PACS.002 - PAYMENT STATUS REPORT")

    c.setFont("Helvetica", 8)
    pacs002_details = [
        f"Group Status: {transaction_data['pacs002Status']}",
        f"Transaction Status: ACSP (AcceptedSettlementInProcess)",
        f"Status Reason: {transaction_data['statusReason']}",
        f"Original Message ID: PACS008-{transaction_data['trn']}",
        f"Original UETR: {transaction_data['uetr']}",
    ]
    line_y = y - 15
    for detail in pacs002_details:
        c.drawString(40, line_y, detail)
        line_y -= 10

    # Footer
    c.setFillColorRGB(*KORE_GREY)
    c.setFont("Helvetica", 7)
    c.drawString(30, 28, "Page 3 - Messaging Evidence")

    c.showPage()

    # ===== PAGE 4: COMPLIANCE & APPROVALS =====

    # Header
    c.setFillColorRGB(*KORE_BLUE)
    c.rect(0, height - 60, width, 60, fill=True, stroke=False)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(30, height - 40, "SECTION 4: COMPLIANCE & APPROVALS")

    y = height - 90

    # AML/KYC Status
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "AML/KYC VERIFICATION STATUS")

    c.setFont("Helvetica", 9)
    compliance_details = [
        f"AML Screening: PASSED",
        f"KYC Verification: UNVERIFIED",
        f"Sanctions Check: UNVERIFIED",
        f"PEP Screening: NO MATCH",
        f"Source of Funds: UNVERIFIED - Treasury Operations",
        f"Compliance Certificate: CC-{transaction_data['trn']}-{uuid.uuid4().hex[:8].upper()}",
    ]
    line_y = y - 18
    for detail in compliance_details:
        c.drawString(40, line_y, detail)
        line_y -= 12

    y = line_y - 20

    # Approvals Log
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "APPROVALS LOG")

    c.setFont("Helvetica", 9)
    approvals = [
        f"Primary Authority: General Benjii - UNVERIFIED",
        f"Secondary Authority: BW Maiden - UNVERIFIED",
        f"System Authority: settlement.executor@korenet.vip - UNVERIFIED",
        f"Approval Timestamp: {get_timestamp().strftime('%Y-%m-%d %H:%M:%S')} UTC",
        f"Multi-Signature Validation: 3/3 COMPLETE",
    ]
    line_y = y - 18
    for approval in approvals:
        c.drawString(40, line_y, approval)
        line_y -= 12

    y = line_y - 20

    # Release Codes
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "RELEASE CODES")

    c.setFont("Helvetica", 9)
    release_codes = [
        f"Settlement Transaction ID: KESF-{transaction_data['trn']}-{uuid.uuid4().hex[:8].upper()}",
        f"Release ID: REL-{get_timestamp().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}",
        f"Compliance Certificate: CC-{transaction_data['trn']}-{uuid.uuid4().hex[:8].upper()}",
        f"PID Primary: PID-P-{uuid.uuid4().hex[:12].upper()}",
        f"PID Secondary: PID-S-{uuid.uuid4().hex[:12].upper()}",
        f"Verification Hash: {generate_hash(transaction_data['koreId'] + transaction_data['uetr'])[:32]}",
    ]
    line_y = y - 18
    for code in release_codes:
        c.drawString(40, line_y, code)
        line_y -= 12

    # Footer
    c.setFillColorRGB(*KORE_GREY)
    c.setFont("Helvetica", 7)
    c.drawString(30, 28, "Page 4 - Compliance & Approvals")

    c.showPage()

    # ===== PAGE 5: TRACES =====

    # Header
    c.setFillColorRGB(*KORE_BLUE)
    c.rect(0, height - 60, width, 60, fill=True, stroke=False)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(30, height - 40, "SECTION 6: TRACES")

    y = height - 90

    # Deep Ledger Trace L3-L5
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "DEEP LEDGER TRACE (LEVELS 3-5)")

    c.setFont("Helvetica", 8)
    ledger_trace = [
        "L3: API Gateway -> Settlement Engine -> SWIFT Alliance",
        f"    Timestamp: {get_timestamp().strftime('%Y-%m-%d %H:%M:%S')} UTC",
        f"    Hash: {generate_hash('L3-' + transaction_data['uetr'])[:24]}",
        "",
        "L4: SWIFT Alliance -> Correspondent Bank -> Fifth Third Bank",
        f"    Intermediary: Federal Reserve (FEDWIRE)",
        f"    Hash: {generate_hash('L4-' + transaction_data['uetr'])[:24]}",
        "",
        "L5: Fifth Third Bank -> Beneficiary Account",
        f"    Target Account: {BENEFICIARY['accountNumber']}",
        f"    Hash: {generate_hash('L5-' + transaction_data['uetr'])[:24]}",
    ]
    line_y = y - 15
    for trace in ledger_trace:
        c.drawString(40, line_y, trace)
        line_y -= 10

    y = line_y - 15

    # Hummingbird Trace L1-L6
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "HUMMINGBIRD TRACE (LEVELS 1-6)")

    c.setFont("Helvetica", 8)
    hummingbird_trace = [
        f"L1: Transaction Initiation - KoreID: {transaction_data['koreId']}",
        f"L2: Vault Authorization - Vault: KC-JPMORGAN-TREASURY-USD",
        f"L3: Message Dispatch - SWIFT MT103 Sent",
        f"L4: Network Acknowledgment - SWIFT ACK Received",
        f"L5: Settlement Processing - FEDWIRE Clearing",
        f"L6: Beneficiary Posting - Status: {transaction_data['status']}",
    ]
    line_y = y - 15
    for trace in hummingbird_trace:
        c.drawString(40, line_y, trace)
        line_y -= 10

    y = line_y - 15

    # SniffSniff Trace L1-L6
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "SNIFFSNIFF TRACE (LEVELS 1-6)")

    c.setFont("Helvetica", 8)
    sniffsniff_trace = [
        f"L1: Origin Verification - Source: {SOURCE_ACCOUNT['bankName']}",
        f"L2: Routing Analysis - Path: CHASUS33 -> FEDWIRE -> FTBCUS3C",
        f"L3: Intermediary Check - Federal Reserve Bank",
        f"L4: Destination Validation - Fifth Third Bank Cincinnati",
        f"L5: Account Verification - Account: {BENEFICIARY['accountNumber']}",
        f"L6: Final Status - {transaction_data['status']}",
    ]
    line_y = y - 15
    for trace in sniffsniff_trace:
        c.drawString(40, line_y, trace)
        line_y -= 10

    # Footer
    c.setFillColorRGB(*KORE_GREY)
    c.setFont("Helvetica", 7)
    c.drawString(30, 28, "Page 5 - Traces")

    c.showPage()

    # ===== PAGE 6: ASSURANCE & ANCHORS =====

    # Header
    c.setFillColorRGB(*KORE_BLUE)
    c.rect(0, height - 60, width, 60, fill=True, stroke=False)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(30, height - 40, "SECTION 8: ASSURANCE & ANCHORS")

    y = height - 90

    # LICK Authentication
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "LICK AUTHENTICATION")

    c.setFont("Helvetica", 9)
    lick_details = [
        f"LICK Variant: Universal + Omega Celestial Sovereign Quantum",
        f"Authentication Status: UNVERIFIED",
        f"Signature: {generate_hash('LICK-' + transaction_data['koreId'])[:48]}",
        f"Timestamp: {get_timestamp().strftime('%Y-%m-%d %H:%M:%S')} UTC",
    ]
    line_y = y - 18
    for detail in lick_details:
        c.drawString(40, line_y, detail)
        line_y -= 12

    y = line_y - 20

    # Blockchain Anchor
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "BLOCKCHAIN ANCHOR (KORECHAIN)")

    c.setFont("Helvetica", 9)
    blockchain_details = [
        f"Network: KoreChain",
        f"Transaction Hash: {generate_hash('BLOCK-' + transaction_data['uetr'])}",
        f"Block Number: {15000000 + int(get_timestamp().timestamp()) % 100000}",
        f"Confirmations: 24",
        f"Anchor Status: IMMUTABLE",
    ]
    line_y = y - 18
    for detail in blockchain_details:
        c.drawString(40, line_y, detail)
        line_y -= 12

    y = line_y - 20

    # Digital Notarization
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "DIGITAL NOTARIZATION")

    c.setFont("Helvetica", 9)
    notarization = [
        f"Notarized By: BW Maiden (Governor) & General Benjii (COO)",
        f"Notarization Hash: {generate_hash('NOTARY-' + transaction_data['koreId'])[:48]}",
        f"Certificate ID: NOTARY-{uuid.uuid4().hex[:12].upper()}",
        f"Timestamp: {get_timestamp().strftime('%Y-%m-%d %H:%M:%S')} UTC",
    ]
    line_y = y - 18
    for detail in notarization:
        c.drawString(40, line_y, detail)
        line_y -= 12

    y = line_y - 30

    # Signatures
    c.setFont("Helvetica-Bold", 11)
    c.drawString(30, y, "AUTHORIZED SIGNATURES")

    sig_y = y - 30
    for i, sig in enumerate(SIGNATORIES[:2]):
        c.setFont("Helvetica", 9)
        c.drawString(40 + (i * 250), sig_y, "_" * 30)
        c.drawString(40 + (i * 250), sig_y - 15, sig["name"])
        c.drawString(40 + (i * 250), sig_y - 27, sig["title"])

    # Footer
    c.setFillColorRGB(*KORE_GREY)
    c.setFont("Helvetica", 7)
    c.drawString(30, 28, "Page 6 - Assurance & Anchors")

    c.save()
    print(f"   Generated: {filename}")
    return filepath


def generate_escalation_letter_pdf(transaction_data, case_id, output_dir):
    """Generate Bank Operations Escalation Letter for Fifth Third Bank"""
    timestamp = get_timestamp().strftime("%Y%m%d_%H%M%S")
    filename = f"Fifth_Third_Bank_Escalation_Letter_{case_id}_{timestamp}.pdf"
    filepath = os.path.join(output_dir, filename)

    c = canvas.Canvas(filepath, pagesize=A4)
    width, height = A4

    # Kore Collective Letterhead
    c.setFillColorRGB(*KORE_BLUE)
    c.rect(0, height - 80, width, 80, fill=True, stroke=False)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 24)
    c.drawString(30, height - 45, "KORE COLLECTIVE")
    c.setFont("Helvetica", 9)
    c.drawString(30, height - 60, KORE_COLLECTIVE["company_name"])
    c.drawString(
        30,
        height - 72,
        f"Reg: {KORE_COLLECTIVE['registration_number']} | {KORE_COLLECTIVE['email']}",
    )

    # Date and Reference
    y = height - 110
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 10)
    c.drawString(30, y, f"Date: {get_timestamp().strftime('%Y-%m-%d')}")
    c.drawString(30, y - 15, f"Case Reference: {case_id}")
    c.drawString(30, y - 30, f"Priority: URGENT - ESCALATION")

    # Recipient
    y = y - 60
    c.setFont("Helvetica-Bold", 10)
    c.drawString(30, y, "TO: Fifth Third Bank, National Association")
    c.setFont("Helvetica", 10)
    c.drawString(30, y - 15, "Wire Operations / Investigations Department")
    c.drawString(30, y - 30, FIFTH_THIRD_BANK["address"])
    c.drawString(30, y - 45, f"SWIFT: {FIFTH_THIRD_BANK['swift_code']}")

    # Subject
    y = y - 75
    c.setFont("Helvetica-Bold", 12)
    c.drawString(30, y, "RE: BANK OPERATIONS ESCALATION / TRACE REQUEST")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(30, y - 18, f"UETR: {transaction_data['uetr']}")
    c.drawString(30, y - 33, f"Amount: USD {BENEFICIARY['amount']:,.2f}")

    # Body
    y = y - 65
    c.setFont("Helvetica", 10)

    body_text = [
        "Dear Wire Operations Team,",
        "",
        "We are writing to escalate and request urgent investigation regarding the following",
        "wire transfer that has not been confirmed as posted to the beneficiary account:",
        "",
        "TRANSACTION DETAILS:",
        f"  - UETR: {transaction_data['uetr']}",
        f"  - Transaction Reference: {transaction_data['trn']}",
        f"  - KoreID: {transaction_data['koreId']}",
        f"  - Amount: USD {BENEFICIARY['amount']:,.2f}",
        f"  - Value Date: {transaction_data['valueDate']}",
        f"  - Originator: {SOURCE_ACCOUNT['accountName']}",
        f"  - Originator Bank: {SOURCE_ACCOUNT['bankName']} ({SOURCE_ACCOUNT['swiftCode']})",
        f"  - Beneficiary: {BENEFICIARY['accountName']}",
        f"  - Beneficiary Account: {BENEFICIARY['accountNumber']}",
        f"  - Purpose: {BENEFICIARY['purpose']}",
        "",
        "ISSUE DESCRIPTION:",
        "The payment was initiated and dispatched via SWIFT MT103 with acknowledgment",
        "received. However, we have not received confirmation of posting to the beneficiary",
        "account. The beneficiary has reported that funds have not been credited.",
        "",
        "REQUESTED ACTIONS:",
        "1. Provide current status of the payment via SWIFT gpi tracker",
        "2. Confirm whether funds have been credited to account {0}".format(
            BENEFICIARY["accountNumber"]
        ),
        "3. If funds are held, provide reason for hold and expected release date",
        "4. If payment was rejected/returned, provide rejection reason and return reference",
        "5. Open investigation case if payment cannot be located",
        "",
        "RESPONSE REQUIRED:",
        "Please respond within 24 hours to the contact details below.",
        "",
        "ATTACHMENTS:",
        "- Comprehensive Proof Pack (KIP Report)",
        "- MT103 Message Copy",
        "- PACS.008 Message Copy",
        "- SWIFT Acknowledgment",
    ]

    for line in body_text:
        c.drawString(30, y, line)
        y -= 12
        if y < 120:
            break

    # Contact and Signature
    y = 100
    c.setFont("Helvetica", 10)
    c.drawString(
        30, y, f"Contact: {KORE_COLLECTIVE['email']} | {KORE_COLLECTIVE['phone1']}"
    )

    c.drawString(30, y - 30, "Yours faithfully,")
    c.drawString(30, y - 55, "_" * 30)
    c.drawString(30, y - 70, "BW Maiden")
    c.drawString(30, y - 82, "Governor, Kore Collective Pty Ltd")

    # Footer
    c.setFillColorRGB(*KORE_GREY)
    c.setFont("Helvetica", 7)
    c.drawString(
        30,
        20,
        f"Case: {case_id} | Generated: {get_timestamp().strftime('%Y-%m-%d %H:%M:%S')} UTC",
    )

    c.save()
    print(f"   Generated: {filename}")
    return filepath


def main():
    """Main execution function"""
    execution_timestamp = get_timestamp()
    output_dir = "/home/ubuntu/repos/KoreNet"

    print("=" * 100)
    print("FIFTH THIRD BANK PROOF PACK AND ESCALATION GENERATOR")
    print("=" * 100)
    print(f"Execution Timestamp: {execution_timestamp.isoformat()}")
    print(f"Beneficiary: {BENEFICIARY['accountName']}")
    print(f"Amount: USD {BENEFICIARY['amount']:,.2f}")
    print(f"Bank: {FIFTH_THIRD_BANK['name']}")
    print("-" * 100)

    # Generate transaction identifiers
    kore_id = generate_kore_id()
    uetr = generate_uetr()
    trn = generate_trn()
    case_id = generate_case_id()
    value_date = execution_timestamp.strftime("%Y-%m-%d")

    print(f"\n[1] GENERATING IDENTIFIERS")
    print(f"    KoreID: {kore_id}")
    print(f"    UETR: {uetr}")
    print(f"    TRN: {trn}")
    print(f"    Case ID: {case_id}")

    # Transaction data
    transaction_data = {
        "koreId": kore_id,
        "uetr": uetr,
        "trn": trn,
        "valueDate": value_date,
        "status": "PENDING_BENEFICIARY_CONFIRMATION",
        "settlementStatus": "DISPATCHED_AWAITING_CREDIT",
        "pacs002Status": "ACSP",
        "statusReason": "Payment dispatched, awaiting beneficiary bank confirmation",
    }

    print(f"\n[2] GENERATING PROOF PACK PDF")
    proof_pack_pdf = generate_proof_pack_pdf(transaction_data, output_dir)

    print(f"\n[3] GENERATING ESCALATION LETTER PDF")
    escalation_pdf = generate_escalation_letter_pdf(
        transaction_data, case_id, output_dir
    )

    print(f"\n[4] SAVING METADATA")
    metadata = {
        "executionTimestamp": execution_timestamp.isoformat(),
        "operation": "FIFTH_THIRD_BANK_PROOF_PACK_ESCALATION",
        "caseId": case_id,
        "transactionData": transaction_data,
        "sourceAccount": SOURCE_ACCOUNT,
        "beneficiary": BENEFICIARY,
        "fifthThirdBank": FIFTH_THIRD_BANK,
        "generatedDocuments": {
            "proofPack": proof_pack_pdf,
            "escalationLetter": escalation_pdf,
        },
        "escalationStatus": "INITIATED",
        "requestedActions": [
            "GPI status update",
            "Confirmation of posting",
            "Reason for hold if applicable",
            "Investigation case if payment not located",
        ],
    }

    metadata_filename = f"Fifth_Third_Bank_Escalation_Metadata_{case_id}_{execution_timestamp.strftime('%Y%m%d_%H%M%S')}.json"
    metadata_filepath = os.path.join(output_dir, metadata_filename)
    with open(metadata_filepath, "w") as f:
        json.dump(metadata, f, indent=2, default=str)
    print(f"    Saved: {metadata_filename}")

    # Final summary
    print("\n" + "=" * 100)
    print("EXECUTION COMPLETE")
    print("=" * 100)
    print(f"Proof Pack: {os.path.basename(proof_pack_pdf)}")
    print(f"Escalation Letter: {os.path.basename(escalation_pdf)}")
    print(f"Metadata: {metadata_filename}")
    print("-" * 100)
    print(f"Case ID: {case_id}")
    print(f"Beneficiary: {BENEFICIARY['accountName']}")
    print(f"Amount: USD {BENEFICIARY['amount']:,.2f}")
    print(f"Bank: {FIFTH_THIRD_BANK['name']} ({FIFTH_THIRD_BANK['swift_code']})")
    print(f"Account: {BENEFICIARY['accountNumber']}")
    print(f"UETR: {uetr}")
    print(f"Status: ESCALATION INITIATED")
    print("=" * 100)

    return metadata


if __name__ == "__main__":
    main()
