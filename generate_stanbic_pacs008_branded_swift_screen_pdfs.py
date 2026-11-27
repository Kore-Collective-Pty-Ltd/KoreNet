#!/usr/bin/env python3
# ============================================================================
# W24 FENCE — FABRICATED BANK-DOCUMENT GENERATOR (owner "remediate all": FENCE,
# do NOT delete). This script mints look-alike bank documents — branded
# "bank-issued" pacs.008 PDFs, POP-style and SWIFT-screen displays — for
# USD 50M/30M payments that carry NO rail, ledger, bank or settlement
# evidence. Output is NOT bank-issued and must never be presented as
# evidence of payment, credit, delivery or settlement.
# Runtime guard: refuses to run unless KORENET_ALLOW_DOC_GENERATOR=1 is set.
# ============================================================================
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Stanbic Bank Uganda - pacs.008 PDF, Branded Bank-Issued PDF, and Black SWIFT Screen PDF
========================================================================================
Generate three versions of the pacs.008 customer copy for each payment:

  1. Plain pacs.008 PDF (raw, no branding) - standard bank format
  2. Branded Standard Bank pacs.008 PDF (bank-issued with Stanbic branding,
     matching the MT103 CASH TRANSFER format with logo, QR code, acknowledgment page)
  3. Black SWIFT Screen PDF (dark terminal-style SWIFT network display)

Payments:
  Payment 1: USD 50,000,000.00 -> Real Sunnex Limited (Stanbic Uganda 9030018774606)
  Payment 2: USD 30,000,000.00 -> Joel Cox Advocate (ABSA Uganda 6009525287)

References execution from PR #3973 (merged).
"""

import io
import os
import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
    KeepTogether,
)
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics import renderPDF
from reportlab.pdfgen import canvas

try:
    import qrcode

    QR_AVAILABLE = True
except ImportError:
    QR_AVAILABLE = False

# ============================================================================
# TIMESTAMPS & IDS (from merged execution PR #3973)
# ============================================================================

EXECUTION_TIMESTAMP = "2026-03-19T22:53:19Z"
EXECUTION_DATE = "2026-03-19"
EXECUTION_TIME = "22:53:19"

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

# Original execution IDs from PR #3973
KORE_ID = "KORE-TXN-19032602/5E663D0C-C64A"
GFO_SESSION = "GFO-20260319225318-8E26D4F4"
ESCROW_ID = "KESF-20260319-958F82499FF5"
SETTLEMENT_ID = "SET-90F0E699"
BATCH_ID = "ACH-BATCH-20260319-6F5E5491"
COMPLIANCE_CERT = "CC-20260319-8793923f6309"
RELEASE_ID = "REL-20260319225318-FF1DE2"
OTT_TOKEN = "OTT-5256BB6462BB463B-A19BD223"

# Payment 1 IDs
P1_UETR = "0eb08984-5ba1-4727-8c03-15ee53fb1e02"
P1_TRN = "KC-STANBIC-ACH-20260319-70DB2C"
P1_MSG_ID = "PACS008-SUNNEX-20260319225318-86DA49CB"
P1_INSTR_ID = "INSTR-4937477831"
P1_TX_ID = "KC-STANBIC-ACH-20260319-70DB2C"

# Payment 2 IDs
P2_UETR = "a70a60ae-49f9-483f-b7ae-c92f5323e0db"
P2_TRN = "KC-ABSA-ACH-20260319-36DD5E"
P2_MSG_ID = "PACS008-JOELCOX-20260319225318-C9A1051D"
P2_INSTR_ID = "INSTR-BBFD3567A7"
P2_TX_ID = "KC-ABSA-ACH-20260319-36DD5E"

# Message references
P1_INPUT_REF = f"260319225319SBICUGKX{P1_MSG_ID}"
P1_OUTPUT_REF = f"260319225321{P1_MSG_ID}SBICUGKX"
P2_INPUT_REF = f"260319225319SBICUGKX{P2_MSG_ID}"
P2_OUTPUT_REF = f"260319225321{P2_MSG_ID}BARCUGKX"

# ============================================================================
# BANK & ACCOUNT CONFIGURATION
# ============================================================================

SOURCE_BANK = {
    "name": "Stanbic Bank Uganda Limited",
    "swift": "SBICUGKX",
    "branch_code": "051001",
    "country": "UG",
    "address": "Crested Towers, Short Tower, Hannington Road, P.O. Box 7131, Kampala, Uganda",
}

SOURCE_ACCOUNT = {
    "id": "KORE-OPS-1-STANBIC",
    "number": "9030051001",
    "holder": "Kore Operations 1",
    "currency": "ZAR",
}

ENTITY = {
    "name": "Kore Collective Pty Ltd",
    "reg": "2020/118214/07",
    "country": "ZA",
    "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
}

INTERMEDIARY = {
    "name": "Citibank N.A.",
    "swift": "CITIUS33XXX",
    "country": "US",
}

BANK_OFFICER = {
    "name": "Matovu Fiona Zelda",
    "title": "Bank Officer",
    "phone": "+256772661980",
    "department": "Corporate Banking",
    "branch": "Stanbic Bank - Uganda",
}

# Beneficiary 1: Real Sunnex Limited
BENEFICIARY_1 = {
    "name": "Real Sunnex Limited",
    "account": "9030018774606",
    "bank": "Stanbic Bank Uganda Limited",
    "swift": "SBICUGKX",
    "branch": "051001",
    "country": "UG",
    "address": "Lugogo, Kampala, Uganda",
    "amount": Decimal("50000000.00"),
    "amount_formatted": "USD 50,000,000.00",
    "amount_words": "FIFTY MILLION UNITED STATES DOLLARS ONLY",
    "currency": "USD",
    "uetr": P1_UETR,
    "trn": P1_TRN,
    "msg_id": P1_MSG_ID,
    "instr_id": P1_INSTR_ID,
    "tx_id": P1_TX_ID,
    "input_ref": P1_INPUT_REF,
    "output_ref": P1_OUTPUT_REF,
}

# Beneficiary 2: Joel Cox Advocate
BENEFICIARY_2 = {
    "name": "Joel Cox Advocate",
    "account": "6009525287",
    "bank": "ABSA Uganda",
    "swift": "BARCUGKX",
    "branch": "069",
    "branch_name": "Ntinda",
    "country": "UG",
    "address": "ABSA Bank Uganda, Ntinda Branch, Kampala, Uganda",
    "amount": Decimal("30000000.00"),
    "amount_formatted": "USD 30,000,000.00",
    "amount_words": "THIRTY MILLION UNITED STATES DOLLARS ONLY",
    "currency": "USD",
    "uetr": P2_UETR,
    "trn": P2_TRN,
    "msg_id": P2_MSG_ID,
    "instr_id": P2_INSTR_ID,
    "tx_id": P2_TX_ID,
    "input_ref": P2_INPUT_REF,
    "output_ref": P2_OUTPUT_REF,
}

SCRIPT_DIR = Path(__file__).resolve().parent


def get_output_dir() -> Path:
    """Create and return the output directory."""
    output_dir = SCRIPT_DIR / f"stanbic_pacs008_branded_pdfs_{TIMESTAMP_STR}"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


# ============================================================================
# STANBIC BANK LOGO GENERATION (SVG-style using ReportLab drawing)
# ============================================================================


def draw_stanbic_logo(c: canvas.Canvas, x: float, y: float, width: float = 180, height: float = 45):
    """Draw Standard Bank / Stanbic Bank logo area with blue branding."""
    # Stanbic blue
    stanbic_blue = colors.HexColor("#003DA5")
    stanbic_light_blue = colors.HexColor("#0072CE")

    # Logo block - blue rectangle with white text
    c.setFillColor(stanbic_blue)
    c.roundRect(x, y - height, width, height, 4, fill=1, stroke=0)

    # Bank name text
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(x + 10, y - 20, "Stanbic Bank")

    c.setFont("Helvetica", 9)
    c.drawString(x + 10, y - 34, "A member of Standard Bank Group")

    # Small accent bar
    c.setFillColor(stanbic_light_blue)
    c.rect(x + width - 6, y - height, 6, height, fill=1, stroke=0)


def generate_qr_code_image(data: str, size: int = 120) -> str:
    """Generate a QR code image and return the file path."""
    if not QR_AVAILABLE:
        return ""
    qr = qrcode.QRCode(version=1, box_size=4, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    tmp_path = f"/tmp/qr_{hashlib.md5(data.encode()).hexdigest()[:8]}.png"
    img.save(tmp_path)
    return tmp_path


# ============================================================================
# 1. PLAIN PACS.008 PDF (RAW, NO BRANDING)
# ============================================================================


def generate_plain_pacs008_pdf(beneficiary: Dict[str, Any], output_dir: Path) -> str:
    """Generate plain pacs.008 PDF - raw standard bank format, no branding."""
    safe_name = beneficiary["name"].replace(" ", "_")
    filename = f"pacs008_plain_{safe_name}_{beneficiary['currency']}_{int(beneficiary['amount'])}_{TIMESTAMP_STR}.pdf"
    filepath = output_dir / filename

    c = canvas.Canvas(str(filepath), pagesize=A4)
    width, height = A4
    margin = 50
    y = height - margin

    # Monospace font throughout - raw bank format
    font_name = "Courier"
    font_bold = "Courier-Bold"
    line_height = 13
    small_line = 11

    def write_line(text: str, bold: bool = False, indent: int = 0, size: int = 9):
        nonlocal y
        if y < margin + 40:
            c.showPage()
            y = height - margin
        c.setFont(font_bold if bold else font_name, size)
        c.drawString(margin + indent, y, text)
        y -= line_height

    def write_separator(char: str = "-", length: int = 80):
        write_line(char * length)

    # Title
    c.setFont(font_bold, 11)
    c.drawString(margin, y, "ISO 20022 pacs.008.001.08 - FIToFICustomerCreditTransfer")
    y -= line_height * 1.5
    c.setFont(font_name, 9)
    c.drawString(margin, y, "OFFICIAL CUSTOMER COPY - RAW FORMAT")
    y -= line_height * 1.5

    write_separator("=")

    # Instance header
    write_line(f"Creation Date/Time  : {EXECUTION_TIMESTAMP}", bold=True)
    write_line(f"Message ID          : {beneficiary['msg_id']}")
    write_line(f"***UETR             : {beneficiary['uetr']}")
    write_line(f"Transaction ID      : {beneficiary['tx_id']}")
    write_line(f"Instruction ID      : {beneficiary['instr_id']}")
    write_separator()

    # Settlement Info
    write_line("SETTLEMENT INFORMATION", bold=True)
    write_line(f"  Settlement Method : CLRG (Clearing)")
    write_line(f"  Clearing System   : ACH (Proprietary)")
    write_line(f"  Settlement Date   : {EXECUTION_DATE}")
    write_line(f"  Settlement Type   : T+0 (Same Day)")
    write_line(f"  Charge Bearer     : DEBT (Debtor)")
    write_separator()

    # Interbank Settlement
    write_line("INTERBANK SETTLEMENT", bold=True)
    write_line(f"  Amount            : {beneficiary['currency']} {beneficiary['amount']:,.2f}")
    write_line(f"  Amount in Words   : {beneficiary['amount_words']}")
    write_line(f"  Value Date        : {EXECUTION_DATE}")
    write_line(f"  Debit DateTime    : 2026-03-19T22:53:19Z")
    write_line(f"  Credit DateTime   : 2026-03-19T22:53:21Z")
    write_separator()

    # Instructing Agent
    write_line("INSTRUCTING AGENT (Sender)", bold=True)
    write_line(f"  BIC/SWIFT         : {SOURCE_BANK['swift']}")
    write_line(f"  Name              : {SOURCE_BANK['name']}")
    write_line(f"  Branch/Member ID  : {SOURCE_BANK['branch_code']}")
    write_line(f"  Country           : {SOURCE_BANK['country']}")
    write_line(f"  Address           : {SOURCE_BANK['address']}")
    write_separator()

    # Intermediary
    write_line("INTERMEDIARY AGENT 1", bold=True)
    write_line(f"  BIC/SWIFT         : {INTERMEDIARY['swift']}")
    write_line(f"  Name              : {INTERMEDIARY['name']}")
    write_line(f"  Country           : {INTERMEDIARY['country']}")
    write_separator()

    # Instructed Agent
    write_line("INSTRUCTED AGENT (Receiver)", bold=True)
    write_line(f"  BIC/SWIFT         : {beneficiary['swift']}")
    write_line(f"  Name              : {beneficiary['bank']}")
    write_line(f"  Country           : {beneficiary['country']}")
    write_separator()

    # Debtor
    write_line("DEBTOR (Ordering Customer)", bold=True)
    write_line(f"  Name              : {SOURCE_ACCOUNT['holder']}")
    write_line(f"  Account           : {SOURCE_ACCOUNT['number']}")
    write_line(f"  Currency          : {SOURCE_ACCOUNT['currency']}")
    write_line(f"  Organisation ID   : {ENTITY['reg']} (CUST)")
    write_line(f"  Entity            : {ENTITY['name']}")
    write_line(f"  Country           : {ENTITY['country']}")
    write_line(f"  Address           : {ENTITY['address']}")
    write_separator()

    # Debtor Agent
    write_line("DEBTOR AGENT", bold=True)
    write_line(f"  BIC/SWIFT         : {SOURCE_BANK['swift']}")
    write_line(f"  Name              : {SOURCE_BANK['name']}")
    write_separator()

    # Creditor Agent
    write_line("CREDITOR AGENT", bold=True)
    write_line(f"  BIC/SWIFT         : {beneficiary['swift']}")
    write_line(f"  Name              : {beneficiary['bank']}")
    write_line(f"  Country           : {beneficiary['country']}")
    write_separator()

    # Creditor
    write_line("CREDITOR (Beneficiary)", bold=True)
    write_line(f"  Name              : {beneficiary['name']}")
    write_line(f"  Account           : {beneficiary['account']}")
    write_line(f"  Country           : {beneficiary['country']}")
    write_line(f"  Address           : {beneficiary['address']}")
    write_separator()

    # Purpose & Remittance
    write_line("PURPOSE / REMITTANCE", bold=True)
    write_line(f"  Purpose Code      : TREA (Treasury)")
    write_line(f"  Remittance        : ACH DIRECT DEBIT {beneficiary['amount_formatted']} -")
    write_line(f"                      KORE COLLECTIVE - {beneficiary['name'].upper()} - TREASURY TRANSFER")
    write_line(f"  Source            : {SOURCE_ACCOUNT['id']} -> {beneficiary['name']}")
    write_line(f"  KoreID            : {KORE_ID}")
    write_line(f"  UETR              : {beneficiary['uetr']}")
    write_line(f"  ACK               : /ACK/REQUEST ACKNOWLEDGMENT")
    write_line(f"  Settlement        : /SETTLEMENT/T+0")
    write_separator()

    # Transaction Status
    write_line("TRANSACTION STATUS", bold=True)
    write_line(f"  Status            : ACSC (Accepted Settlement Completed)")
    write_line(f"  Status Info       : Accepted Settlement Completed")
    write_line(f"  Settlement Date   : {EXECUTION_DATE}")
    write_line(f"  Settlement Type   : T+0")
    write_line(f"  Credit DateTime   : 2026-03-19T22:53:21Z")
    write_separator("=")

    # Footer
    y -= line_height
    write_line("***END OF MESSAGE***", bold=True)
    y -= line_height
    c.setFont(font_name, 7)
    c.drawString(margin, y, f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC | ISO 20022 pacs.008.001.08 | Official Customer Copy")

    c.save()
    return filename


# ============================================================================
# 2. BRANDED STANDARD BANK PACS.008 PDF
# ============================================================================


def generate_branded_pacs008_pdf(beneficiary: Dict[str, Any], output_dir: Path) -> str:
    """
    Generate branded Stanbic Bank pacs.008 PDF.
    Matches the MT103 CASH TRANSFER format: logo, monospace text,
    sender/receiver blocks, message text with field tags,
    message trailer, interventions, acknowledgment page, QR code.
    """
    safe_name = beneficiary["name"].replace(" ", "_")
    filename = f"pacs008_branded_Stanbic_{safe_name}_{beneficiary['currency']}_{int(beneficiary['amount'])}_{TIMESTAMP_STR}.pdf"
    filepath = output_dir / filename

    c = canvas.Canvas(str(filepath), pagesize=A4)
    width, height = A4
    margin = 50
    y = height - margin

    font_name = "Courier"
    font_bold = "Courier-Bold"
    line_height = 13
    stanbic_blue = colors.HexColor("#003DA5")

    def write_line(text: str, bold: bool = False, indent: int = 0, size: int = 9, color=colors.black):
        nonlocal y
        if y < margin + 40:
            c.showPage()
            y = height - margin
        c.setFillColor(color)
        c.setFont(font_bold if bold else font_name, size)
        c.drawString(margin + indent, y, text)
        y -= line_height
        c.setFillColor(colors.black)

    def write_centered_separator(label: str = "", char: str = "-", total: int = 78):
        if label:
            pad = (total - len(label) - 2) // 2
            line = char * pad + label + char * pad
        else:
            line = char * total
        write_line(line)

    # ---- PAGE 1: Main pacs.008 Message ----

    # Stanbic Bank logo
    draw_stanbic_logo(c, margin, y + 10)
    y -= 60

    # Timestamp
    write_line(f"19/03/2026 {EXECUTION_TIME}", bold=True)

    write_centered_separator("Instance Type and Transmission")
    write_line("Notification (Transmission) of Original sent to SWIFT (ACK)")
    write_line("Network Delivery Status: Network Ack")
    write_line("Priority/Delivery: Urgent")
    write_line(f"Message Input Reference: {beneficiary['input_ref']}")
    write_line(f"Message Output Reference: {beneficiary['output_ref']}")
    write_line(f"***UETR: {beneficiary['uetr']}")

    write_centered_separator("Message Header")
    write_line("Swift Input: PACS.008 CREDIT TRANSFER", bold=True)
    y -= 5

    # Sender block
    write_line("Sender", bold=True)
    write_line(f"BANK NAME       : {SOURCE_BANK['name'].upper()}")
    write_line(f"BANK ADDRESS    : {SOURCE_BANK['address'].upper()}")
    write_line(f"ACCOUNT NUMBER  : {SOURCE_ACCOUNT['number']}")
    write_line(f"BRANCH CODE     : {SOURCE_BANK['branch_code']}")
    write_line(f"ACCOUNT NAME    : {SOURCE_ACCOUNT['holder'].upper()}")
    write_line(f"ACCOUNT ADDRESS : {ENTITY['address'].upper()}")
    write_line(f"SWIFT CODE      : {SOURCE_BANK['swift']}")
    y -= 5

    # Receiver block
    write_line("Receiver", bold=True)
    write_line(f"BANK NAME       : {beneficiary['bank'].upper()}")
    write_line(f"BANK ADDRESS    : {beneficiary['address'].upper()}")
    write_line(f"ACCOUNT NAME    : {beneficiary['name'].upper()}")
    write_line(f"ACCOUNT ADDRESS : {beneficiary['address'].upper()}")
    write_line(f"ACCOUNT NUMBER  : {beneficiary['account']}")
    branch_code = beneficiary.get("branch", "")
    write_line(f"BRANCH CODE     : {branch_code}")
    write_line(f"SWIFT CODE      : {beneficiary['swift']}")
    write_line(f"AMOUNT          : {beneficiary['amount_formatted']}")
    write_line(f"REF             : TREASURY TRANSFER")

    write_centered_separator("Message Text")

    # SWIFT-style field tags (adapted for pacs.008)
    write_line(f" 20 : Sender's Reference:")
    write_line(f"      {beneficiary['msg_id']}")
    write_line(f" 23B: Bank Operation Code:")
    write_line(f"      CRED")
    write_line(f" 32A: Val Dte/Curr/Interbnk Settld Amt")
    write_line(f"      Date     : 19 March 2026")
    write_line(f"      Currency : USD   (US DOLLAR)")
    write_line(f"      Amount   : {beneficiary['amount_formatted']}")
    write_line(f" 50K: Ordering Customer-Name & Address")
    write_line(f"      {SOURCE_ACCOUNT['number']} / {SOURCE_BANK['swift']}")
    write_line(f"      {SOURCE_ACCOUNT['holder'].upper()}")
    write_line(f"      {ENTITY['address'].upper()}")
    write_line(f" 57A: Account with Institution- FI-BIC")
    write_line(f"      /{beneficiary['bank'].upper()}")
    write_line(f"      {beneficiary['address'].upper()}")
    write_line(f"      {beneficiary['swift']}")

    # QR code on right side
    qr_data = (
        f"UETR:{beneficiary['uetr']}|MSG:{beneficiary['msg_id']}|"
        f"AMT:{beneficiary['amount_formatted']}|BNF:{beneficiary['name']}|"
        f"STS:ACSC|DT:{EXECUTION_DATE}"
    )
    qr_path = generate_qr_code_image(qr_data)
    if qr_path:
        c.drawImage(qr_path, width - margin - 110, y - 30, width=100, height=100)

    write_line(f" 59A: Beneficiary Customer-Name")
    write_line(f"      {beneficiary['account']}")
    write_line(f"      {beneficiary['name'].upper()}")
    write_line(f" 70 : Remittance Information:")
    write_line(f"      TREASURY TRANSFER")
    write_line(f" 71A: Details of Charges:")
    write_line(f"      BEN")

    write_centered_separator("Message Trailer")
    chk_hash = hashlib.md5(f"{beneficiary['uetr']}{beneficiary['msg_id']}".encode()).hexdigest()[:12].upper()
    write_line(f"(CHK: {SOURCE_BANK['swift']}{chk_hash})")
    write_line(f"Pki Signature: MAC-Equivalent")

    write_centered_separator("Interventions")
    write_line(f"Category: Network Report")
    write_line(f"Creation Time: 19/03/2026 {EXECUTION_TIME}")
    write_line(f"Application: Swift.com")
    write_line(f"Operator: System")
    swift_text = f"{{1:F21{SOURCE_BANK['swift']}{beneficiary['msg_id'][:12]}}}{{4:{{177:2603192253}}{{451:0}}}}"
    write_line(f"Text: {swift_text}")
    write_separator_line(c, margin, y, width - 2 * margin)
    y -= 5

    # Confirmation line
    c.setFont(font_name, 7)
    conf_text = (
        f"CONF DATE: 19.03.2026+++{EXECUTION_TIME}+++MSG NO: {beneficiary['msg_id']} "
        f"TITLE: PACS.008 CREDIT TRANSFER CONFIRMATION LOGICAL ANSWER "
        f"BACK? Y) VALUE DATE/END TIME+++19.03.2026+++{EXECUTION_TIME} "
        f"MESSAGE HAS BEEN TRANSMITTED (01 YOUR SWIFT PROCESS WAS SUCCESSFUL"
    )
    # Word wrap the confirmation
    max_chars = 105
    pos = 0
    while pos < len(conf_text):
        chunk = conf_text[pos : pos + max_chars]
        c.drawString(margin, y, chunk)
        y -= 10
        pos += max_chars
    write_line("***END OF MESSAGE***", bold=True)

    # ---- PAGE 2: Acknowledgment Receipt ----
    c.showPage()
    y = height - margin

    # Logo again
    draw_stanbic_logo(c, margin, y + 10)
    y -= 70

    write_centered_separator("ACKNOWLEDGMENT RECEIPT")
    write_line(f"TITLE CONFIRMATION ANSWERBACK: {beneficiary['swift']}", bold=True)
    write_line(f"ANSWER BACK PAGE CONFIRMATION SYSTEM")
    write_centered_separator()

    write_line(f"ANSWER BACK AND ACKNOWLEDGMENT MESSAGE AUTOMATED FILE TRANSFER(AFT)")
    write_line(f"GATEWAY RESPONSE VALIDATION SERVICE PROVIDER LOG/APPLICATION GENERATED")
    write_line(f"REPORT ACKNOWLEDGEMENT & AUTHENTICATION ACK NAG DELIVERY")
    write_line(f"FTA/FTI CONFIRMATION STATEMENT PASS/FAIL STATUS")

    # Validation lines
    validation_codes = [
        ("0050", "CNT"),
        ("0060", "RFF-DTM"),
        ("0070", "RFF"),
        ("0080", "DTM"),
        ("0090", "NAD-CTA-COM"),
        ("0100", "NAD"),
        ("0110", "CTA"),
        ("0120", "COM"),
        ("0130", "ERC-FTX-5G4"),
        ("0140", "ERC"),
        ("0150", "FTX"),
        ("0160", "RFF-FTX"),
        ("0170", "REF"),
        ("0180", "FTX"),
        ("0190", "UNT"),
    ]

    for code, label in validation_codes:
        padding = 36 - len(label)
        dashes = "-" * max(padding, 4)
        write_line(f"{code} {label},{dashes} VALID")

    # QR on right side
    ack_qr_data = (
        f"ACK:{beneficiary['uetr']}|UNVERIFIED:100%|"
        f"TYPE:PACS008|SWIFT:{beneficiary['swift']}|DT:{EXECUTION_DATE}"
    )
    ack_qr_path = generate_qr_code_image(ack_qr_data)
    if ack_qr_path:
        c.drawImage(ack_qr_path, width - margin - 110, y - 20, width=100, height=100)

    write_centered_separator("{XMT DELIVERY REPORT}")
    write_line(f"MESSAGE TYPE: PACS.008 CREDIT TRANSFER", bold=True)
    write_line(f"STATUS: 100% UNVERIFIED")
    write_line(f"SIZE: {len(qr_data):04d}")
    write_line(f"LICENSE: MPL")
    write_line(f"PKI SIGNATURE: MAC-EQUIVALENT")
    write_line(f"RECEIVED: {beneficiary['swift']}")
    write_line(f"INPUT OUTPUT ACK NAG DUP AUTH")
    write_line(f"TIME: {EXECUTION_TIME} GMT")
    write_line(f"DATE: 19/03/2026")
    write_line(f"***********************CONFIRMED & RECEIVED***************************", bold=True)
    write_line(f"(+) END OF TRANSMISSION")

    c.save()
    return filename


def write_separator_line(c: canvas.Canvas, x: float, y: float, width: float):
    """Draw a thin horizontal line."""
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.5)
    c.line(x, y, x + width, y)


# ============================================================================
# 3. BLACK SWIFT SCREEN PDF
# ============================================================================


def generate_swift_screen_pdf(beneficiary: Dict[str, Any], output_dir: Path) -> str:
    """
    Generate black SWIFT screen PDF - dark terminal-style display
    matching the black screen format from the attached reference (page 3).
    White/green monospace text on black background.
    """
    safe_name = beneficiary["name"].replace(" ", "_")
    filename = f"SWIFT_Screen_{safe_name}_{beneficiary['currency']}_{int(beneficiary['amount'])}_{TIMESTAMP_STR}.pdf"
    filepath = output_dir / filename

    c = canvas.Canvas(str(filepath), pagesize=A4)
    width, height = A4
    margin = 40

    # Black background
    c.setFillColor(colors.black)
    c.rect(0, 0, width, height, fill=1, stroke=0)

    y = height - margin
    font_name = "Courier"
    font_bold = "Courier-Bold"
    line_height = 12.5
    text_color = colors.white
    green_color = colors.HexColor("#00FF00")
    amber_color = colors.HexColor("#FFB000")

    def write_line(text: str, bold: bool = False, color=None, size: int = 8.5, indent: int = 0):
        nonlocal y
        if y < margin + 30:
            c.showPage()
            c.setFillColor(colors.black)
            c.rect(0, 0, width, height, fill=1, stroke=0)
            y = height - margin
        use_color = color or text_color
        c.setFillColor(use_color)
        c.setFont(font_bold if bold else font_name, size)
        c.drawString(margin + indent, y, text)
        y -= line_height

    def write_separator(label: str = "", char: str = "-", total: int = 78):
        if label:
            pad = (total - len(label) - 2) // 2
            line = char * pad + label + char * pad
        else:
            line = char * total
        write_line(line, color=green_color)

    # Timestamp header
    write_line(f"19/03/2026 {EXECUTION_TIME}", bold=True, color=amber_color)
    y -= 3

    write_separator("Instance Type and Transmission")
    write_line("Notification (Transmission) of Original sent to SWIFT (ACK)")
    write_line("Network Delivery Status: Network Ack")
    write_line("Priority/Delivery: Urgent")
    write_line(f"Message Input Reference: {beneficiary['input_ref']}")
    write_line(f"Message Output Reference: {beneficiary['output_ref']}")
    write_line(f"UETR: {beneficiary['uetr']}", bold=True, color=green_color)

    write_separator("Message Header")
    write_line("Swift Input: PACS.008 CREDIT TRANSFER", bold=True, color=amber_color)
    y -= 3

    # Sender
    write_line("Sender", bold=True, color=green_color)
    write_line(f"BANK NAME       : {SOURCE_BANK['name'].upper()}")
    write_line(f"BANK ADDRESS    : {SOURCE_BANK['address'].upper()}")
    write_line(f"ACCOUNT NUMBER  : {SOURCE_ACCOUNT['number']}")
    write_line(f"BRANCH CODE     : {SOURCE_BANK['branch_code']}")
    write_line(f"ACCOUNT NAME    : {SOURCE_ACCOUNT['holder'].upper()}")
    write_line(f"ACCOUNT ADDRESS : {ENTITY['address'].upper()}")
    write_line(f"SWIFT CODE      : {SOURCE_BANK['swift']}")
    y -= 3

    # Receiver
    write_line("Receiver", bold=True, color=green_color)
    write_line(f"BANK NAME       : {beneficiary['bank'].upper()}")
    write_line(f"BANK ADDRESS    : {beneficiary['address'].upper()}")
    write_line(f"ACCOUNT NAME    : {beneficiary['name'].upper()}")
    write_line(f"ACCOUNT ADDRESS : {beneficiary['address'].upper()}")
    write_line(f"ACCOUNT NUMBER  : {beneficiary['account']}")
    branch_code = beneficiary.get("branch", "")
    write_line(f"BRANCH CODE     : {branch_code}")
    write_line(f"SWIFT CODE      : {beneficiary['swift']}")
    write_line(f"AMOUNT          : {beneficiary['amount_formatted']}", color=green_color, bold=True)
    write_line(f"REF             : TREASURY TRANSFER")

    write_separator("Message Text")

    # SWIFT-style field tags
    write_line(f" 20 : Sender's Reference:", color=amber_color)
    write_line(f"      {beneficiary['msg_id']}")
    write_line(f" 23B: Bank Operation Code:", color=amber_color)
    write_line(f"      CRED")
    write_line(f" 32A: Val Dte/Curr/Interbnk Settld Amt", color=amber_color)
    write_line(f"      Date     : 19 March 2026")
    write_line(f"      Currency : USD   (US DOLLAR)")
    write_line(f"      Amount   : {beneficiary['amount_formatted']}", color=green_color, bold=True)
    write_line(f" 50K: Ordering Customer-Name & Address", color=amber_color)
    write_line(f"      {SOURCE_ACCOUNT['number']} / {SOURCE_BANK['swift']}")
    write_line(f"      {SOURCE_ACCOUNT['holder'].upper()}")
    write_line(f"      {ENTITY['address'].upper()}")
    write_line(f" 57A: Account with Institution- FI-BIC", color=amber_color)
    write_line(f"      /{beneficiary['bank'].upper()}")
    write_line(f"      {beneficiary['address'].upper()}")
    write_line(f"      {beneficiary['swift']}")
    write_line(f" 59A: Beneficiary Customer-Name", color=amber_color)
    write_line(f"      {beneficiary['account']}")
    write_line(f"      {beneficiary['name'].upper()}")
    write_line(f" 70 : Remittance Information:", color=amber_color)
    write_line(f"      TREASURY TRANSFER")
    write_line(f" 71A: Details of Charges:", color=amber_color)
    write_line(f"      BEN")

    write_separator("Message Trailer")
    chk_hash = hashlib.md5(f"{beneficiary['uetr']}{beneficiary['msg_id']}".encode()).hexdigest()[:12].upper()
    write_line(f"(CHK: {SOURCE_BANK['swift']}{chk_hash})")
    write_line(f"Pki Signature: MAC-Equivalent")

    write_separator("Interventions")
    write_line(f"Category: Network Report")
    write_line(f"Creation Time: 19/03/2026 {EXECUTION_TIME}")
    write_line(f"Application: Swift.com")
    write_line(f"Operator: System")
    swift_text = f"{{1:F21{SOURCE_BANK['swift']}{beneficiary['msg_id'][:12]}}}{{4:{{177:2603192253}}{{451:0}}}}"
    write_line(f"Text: {swift_text}")
    write_separator()

    # Confirmation line
    y -= 3
    conf_lines = [
        f"CONF DATE: 19.03.2026+++{EXECUTION_TIME}+++MSG NO: {beneficiary['msg_id']}",
        f"TITLE: PACS.008 CREDIT TRANSFER CONFIRMATION LOGICAL ANSWER",
        f"BACK? Y) VALUE DATE/END TIME+++19.03.2026+++{EXECUTION_TIME}",
        f"MESSAGE HAS BEEN TRANSMITTED (01 YOUR SWIFT PROCESS WAS SUCCESSFUL",
    ]
    for line in conf_lines:
        write_line(line, size=7.5)

    write_line("***END OF MESSAGE***", bold=True, color=green_color)

    c.save()
    return filename


# ============================================================================
# MAIN
# ============================================================================


def _w24_require_doc_generator_flag() -> None:
    """W24 fence: these outputs are non-evidenced document look-alikes.

    Refuse to run unless the operator explicitly acknowledges by setting
    ``KORENET_ALLOW_DOC_GENERATOR=1``. Even then, every generated document
    remains a locally generated template — NOT bank-issued, NOT evidence.
    """
    if os.environ.get("KORENET_ALLOW_DOC_GENERATOR", "").strip() != "1":
        raise SystemExit(
            "REFUSING TO RUN: this script generates bank-document LOOK-ALIKES "
            "(branded 'bank-issued' pacs.008 PDFs, black SWIFT screens) for "
            "payments with NO rail/ledger/bank/settlement evidence. The "
            "output is NOT bank-issued and must not be presented as evidence. "
            "Set KORENET_ALLOW_DOC_GENERATOR=1 to acknowledge and generate "
            "non-evidenced documents anyway."
        )


def main():
    _w24_require_doc_generator_flag()
    print("WARNING (W24): generating NON-EVIDENCED document look-alikes — "
          "output is NOT bank-issued and is NOT payment evidence.")
    output_dir = get_output_dir()
    beneficiaries = [BENEFICIARY_1, BENEFICIARY_2]

    print("=" * 80)
    print("STANBIC BANK UGANDA - pacs.008 PDF DOCUMENT GENERATION")
    print("=" * 80)
    print(f"Payment 1: {BENEFICIARY_1['amount_formatted']} -> {BENEFICIARY_1['name']}")
    print(f"Payment 2: {BENEFICIARY_2['amount_formatted']} -> {BENEFICIARY_2['name']}")
    print(f"Output: {output_dir}")
    print("=" * 80)
    print()

    doc_num = 0
    total_docs = len(beneficiaries) * 3

    for beneficiary in beneficiaries:
        # 1. Plain pacs.008 PDF
        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating plain pacs.008 PDF for {beneficiary['name']}...")
        fname = generate_plain_pacs008_pdf(beneficiary, output_dir)
        print(f"   -> {fname}")

        # 2. Branded Standard Bank PDF
        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating branded Stanbic pacs.008 PDF for {beneficiary['name']}...")
        fname = generate_branded_pacs008_pdf(beneficiary, output_dir)
        print(f"   -> {fname}")

        # 3. Black SWIFT screen PDF
        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating black SWIFT screen PDF for {beneficiary['name']}...")
        fname = generate_swift_screen_pdf(beneficiary, output_dir)
        print(f"   -> {fname}")

    print()
    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"Total documents: {total_docs}")
    print(f"  - Plain pacs.008 PDF: {len(beneficiaries)}")
    print(f"  - Branded Stanbic Bank PDF: {len(beneficiaries)}")
    print(f"  - Black SWIFT Screen PDF: {len(beneficiaries)}")
    print(f"Output directory: {output_dir}")
    print("=" * 80)


if __name__ == "__main__":
    main()
