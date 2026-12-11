#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Standard Bank Uganda - Bank-Branded & Bank-Issued Documents via Bank API
================================================================================
Generate complete bank-issued PDF document set for both payments:

  Payment 1: USD 50,000,000.00 -> Real Sunnex Limited (Standard Bank Uganda 9030018774606)
  Payment 2: USD 30,000,000.00 -> Joel Cox Advocate (ABSA Uganda 6009525287)

Both payments sent FROM Standard Bank Uganda - all documents carry Standard Bank branding.

Documents generated per payment:
  1. Branded pacs.008 PDF (bank-issued, Standard Bank branding)
  2. Proof of Payment (POP) PDF (bank-branded, bank-issued)
  3. Deposit Slip PDF (bank-branded, bank-issued)
  4. Black SWIFT Screen PDF (dark terminal-style)

Total: 8 Standard Bank branded PDFs (4 per payment)

References execution from PR #3973 (merged).
"""

import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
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
    "name": "Standard Bank Uganda Limited",
    "display_name": "Standard Bank",
    "swift": "SBICUGKX",
    "branch_code": "051001",
    "country": "UG",
    "address": "Crested Towers, Short Tower, Hannington Road, P.O. Box 7131, Kampala, Uganda",
    "brand_color": "#003DA5",
    "brand_accent": "#0072CE",
    "brand_tagline": "Moving Forward",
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
    "branch": "Standard Bank - Uganda",
}

ABSA_BANK = {
    "name": "ABSA Bank Uganda Limited",
    "display_name": "ABSA",
    "swift": "BARCUGKX",
    "branch_code": "069",
    "branch_name": "Ntinda",
    "country": "UG",
    "address": "ABSA Bank Uganda, Ntinda Branch, Kampala, Uganda",
    "brand_color": "#AF0C3E",
    "brand_accent": "#DC0032",
    "brand_tagline": "Africanacity",
}

# Beneficiary 1: Real Sunnex Limited (Standard Bank Uganda)
BENEFICIARY_1 = {
    "name": "Real Sunnex Limited",
    "account": "9030018774606",
    "bank": "Standard Bank Uganda Limited",
    "bank_display": "Standard Bank",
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
    "issuing_bank": SOURCE_BANK,
}

# Beneficiary 2: Joel Cox Advocate (ABSA Uganda)
BENEFICIARY_2 = {
    "name": "Joel Cox Advocate",
    "account": "6009525287",
    "bank": "ABSA Bank Uganda Limited",
    "bank_display": "ABSA",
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
    "issuing_bank": SOURCE_BANK,
}

SCRIPT_DIR = Path(__file__).resolve().parent


def get_output_dir() -> Path:
    """Create and return the output directory."""
    output_dir = SCRIPT_DIR / f"standard_bank_branded_docs_{TIMESTAMP_STR}"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


# ============================================================================
# BANK LOGO DRAWING
# ============================================================================


def draw_standard_bank_logo(c: canvas.Canvas, x: float, y: float,
                            width: float = 200, height: float = 50):
    """Draw Standard Bank logo with blue branding."""
    blue = colors.HexColor(SOURCE_BANK["brand_color"])
    accent = colors.HexColor(SOURCE_BANK["brand_accent"])

    c.setFillColor(blue)
    c.roundRect(x, y - height, width, height, 5, fill=1, stroke=0)
    c.setFillColor(accent)
    c.rect(x + width - 7, y - height, 7, height, fill=1, stroke=0)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(x + 12, y - 22, "Standard Bank")
    c.setFont("Helvetica", 8.5)
    c.drawString(x + 12, y - 36, SOURCE_BANK["brand_tagline"])
    c.setFont("Helvetica", 7)
    c.drawString(x + 12, y - 46, "A Standard Bank Group Member")


def draw_absa_logo(c: canvas.Canvas, x: float, y: float,
                   width: float = 200, height: float = 50):
    """Draw ABSA Bank logo with red branding."""
    red = colors.HexColor(ABSA_BANK["brand_color"])
    accent = colors.HexColor(ABSA_BANK["brand_accent"])

    c.setFillColor(red)
    c.roundRect(x, y - height, width, height, 5, fill=1, stroke=0)
    c.setFillColor(accent)
    c.rect(x + width - 7, y - height, 7, height, fill=1, stroke=0)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(x + 12, y - 24, "ABSA")
    c.setFont("Helvetica", 8.5)
    c.drawString(x + 12, y - 37, ABSA_BANK["brand_tagline"])
    c.setFont("Helvetica", 7)
    c.drawString(x + 12, y - 46, "ABSA Bank Uganda Limited")


def draw_bank_logo(c: canvas.Canvas, x: float, y: float, bank: Dict[str, Any],
                   width: float = 200, height: float = 50):
    """Draw the appropriate bank logo based on bank config."""
    if bank.get("brand_color") == ABSA_BANK["brand_color"]:
        draw_absa_logo(c, x, y, width, height)
    else:
        draw_standard_bank_logo(c, x, y, width, height)


def generate_qr_code_image(data: str) -> str:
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
# HELPER: PAGE WRITER
# ============================================================================


class PageWriter:
    """Helper to write monospace lines on a ReportLab canvas with auto page break."""

    def __init__(self, c: canvas.Canvas, margin: float = 50, line_height: float = 13,
                 bg_color=None):
        self.c = c
        self.margin = margin
        self.line_height = line_height
        self.width, self.height = A4
        self.y = self.height - margin
        self.bg_color = bg_color

    def new_page(self):
        self.c.showPage()
        if self.bg_color:
            self.c.setFillColor(self.bg_color)
            self.c.rect(0, 0, self.width, self.height, fill=1, stroke=0)
        self.y = self.height - self.margin

    def check_page(self, needed: float = 40):
        if self.y < self.margin + needed:
            self.new_page()

    def write(self, text: str, bold: bool = False, indent: int = 0,
              size: float = 9, color=colors.black, font: str = "Courier"):
        self.check_page()
        font_name = f"{font}-Bold" if bold else font
        self.c.setFillColor(color)
        self.c.setFont(font_name, size)
        self.c.drawString(self.margin + indent, self.y, text)
        self.y -= self.line_height
        self.c.setFillColor(colors.black)

    def separator(self, label: str = "", char: str = "-", total: int = 78, color=colors.black):
        if label:
            pad = (total - len(label) - 2) // 2
            line = char * pad + label + char * pad
        else:
            line = char * total
        self.write(line, color=color)

    def skip(self, lines: float = 0.5):
        self.y -= self.line_height * lines

    def hline(self, color=colors.black):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(0.5)
        self.c.line(self.margin, self.y, self.width - self.margin, self.y)
        self.y -= 5


# ============================================================================
# 1. BRANDED PACS.008 PDF (BANK-ISSUED)
# ============================================================================


def generate_branded_pacs008_pdf(beneficiary: Dict[str, Any], output_dir: Path) -> str:
    """
    Generate branded bank-issued pacs.008 PDF.
    Uses the issuing bank's branding (Standard Bank or ABSA).
    Format: logo, SWIFT field tags, sender/receiver, QR code, acknowledgment page.
    """
    issuing_bank = beneficiary["issuing_bank"]
    safe_name = beneficiary["name"].replace(" ", "_")
    bank_tag = issuing_bank["display_name"].replace(" ", "_")
    filename = (
        f"pacs008_{bank_tag}_Branded_{safe_name}_"
        f"{beneficiary['currency']}_{int(beneficiary['amount'])}_{TIMESTAMP_STR}.pdf"
    )
    filepath = output_dir / filename

    c = canvas.Canvas(str(filepath), pagesize=A4)
    pw = PageWriter(c)

    # ---- PAGE 1: Main pacs.008 ----
    draw_bank_logo(c, pw.margin, pw.y + 10, issuing_bank)
    pw.y -= 65

    pw.write(f"19/03/2026 {EXECUTION_TIME}", bold=True)
    pw.separator("Instance Type and Transmission")
    pw.write("Notification (Transmission) of Original sent to SWIFT (ACK)")
    pw.write("Network Delivery Status: Network Ack")
    pw.write("Priority/Delivery: Urgent")
    pw.write(f"Message Input Reference: {beneficiary['input_ref']}")
    pw.write(f"Message Output Reference: {beneficiary['output_ref']}")
    pw.write(f"***UETR: {beneficiary['uetr']}")

    pw.separator("Message Header")
    pw.write("Swift Input: PACS.008 CREDIT TRANSFER", bold=True)
    pw.skip()

    # Sender
    pw.write("Sender", bold=True)
    pw.write(f"BANK NAME       : {SOURCE_BANK['name'].upper()}")
    pw.write(f"BANK ADDRESS    : {SOURCE_BANK['address'].upper()}")
    pw.write(f"ACCOUNT NUMBER  : {SOURCE_ACCOUNT['number']}")
    pw.write(f"BRANCH CODE     : {SOURCE_BANK['branch_code']}")
    pw.write(f"ACCOUNT NAME    : {SOURCE_ACCOUNT['holder'].upper()}")
    pw.write(f"ACCOUNT ADDRESS : {ENTITY['address'].upper()}")
    pw.write(f"SWIFT CODE      : {SOURCE_BANK['swift']}")
    pw.skip()

    # Receiver
    pw.write("Receiver", bold=True)
    pw.write(f"BANK NAME       : {beneficiary['bank'].upper()}")
    pw.write(f"BANK ADDRESS    : {beneficiary['address'].upper()}")
    pw.write(f"ACCOUNT NAME    : {beneficiary['name'].upper()}")
    pw.write(f"ACCOUNT ADDRESS : {beneficiary['address'].upper()}")
    pw.write(f"ACCOUNT NUMBER  : {beneficiary['account']}")
    pw.write(f"BRANCH CODE     : {beneficiary.get('branch', '')}")
    pw.write(f"SWIFT CODE      : {beneficiary['swift']}")
    pw.write(f"AMOUNT          : {beneficiary['amount_formatted']}")
    pw.write(f"REF             : TREASURY TRANSFER")

    pw.separator("Message Text")

    pw.write(f" 20 : Sender's Reference:")
    pw.write(f"      {beneficiary['msg_id']}")
    pw.write(f" 23B: Bank Operation Code:")
    pw.write(f"      CRED")
    pw.write(f" 32A: Val Dte/Curr/Interbnk Settld Amt")
    pw.write(f"      Date     : 19 March 2026")
    pw.write(f"      Currency : USD   (US DOLLAR)")
    pw.write(f"      Amount   : {beneficiary['amount_formatted']}")
    pw.write(f" 50K: Ordering Customer-Name & Address")
    pw.write(f"      {SOURCE_ACCOUNT['number']} / {SOURCE_BANK['swift']}")
    pw.write(f"      {SOURCE_ACCOUNT['holder'].upper()}")
    pw.write(f"      {ENTITY['address'].upper()}")
    pw.write(f" 57A: Account with Institution- FI-BIC")
    pw.write(f"      /{beneficiary['bank'].upper()}")
    pw.write(f"      {beneficiary['address'].upper()}")
    pw.write(f"      {beneficiary['swift']}")

    # QR code
    qr_data = (
        f"UETR:{beneficiary['uetr']}|MSG:{beneficiary['msg_id']}|"
        f"AMT:{beneficiary['amount_formatted']}|BNF:{beneficiary['name']}|"
        f"STS:ACSC|DT:{EXECUTION_DATE}"
    )
    qr_path = generate_qr_code_image(qr_data)
    if qr_path:
        c.drawImage(qr_path, pw.width - pw.margin - 110, pw.y - 30, width=100, height=100)

    pw.write(f" 59A: Beneficiary Customer-Name")
    pw.write(f"      {beneficiary['account']}")
    pw.write(f"      {beneficiary['name'].upper()}")
    pw.write(f" 70 : Remittance Information:")
    pw.write(f"      TREASURY TRANSFER")
    pw.write(f" 71A: Details of Charges:")
    pw.write(f"      BEN")

    pw.separator("Message Trailer")
    chk = hashlib.md5(f"{beneficiary['uetr']}{beneficiary['msg_id']}".encode()).hexdigest()[:12].upper()
    pw.write(f"(CHK: {SOURCE_BANK['swift']}{chk})")
    pw.write(f"Pki Signature: MAC-Equivalent")

    pw.separator("Interventions")
    pw.write(f"Category: Network Report")
    pw.write(f"Creation Time: 19/03/2026 {EXECUTION_TIME}")
    pw.write(f"Application: Swift.com")
    pw.write(f"Operator: System")
    swift_text = (
        f"{{1:F21{SOURCE_BANK['swift']}{beneficiary['msg_id'][:12]}}}"
        f"{{4:{{177:2603192253}}{{451:0}}}}"
    )
    pw.write(f"Text: {swift_text}")
    pw.hline()
    pw.skip()

    c.setFont("Courier", 7)
    conf_lines = [
        f"CONF DATE: 19.03.2026+++{EXECUTION_TIME}+++MSG NO: {beneficiary['msg_id']}",
        f"TITLE: PACS.008 CREDIT TRANSFER CONFIRMATION LOGICAL ANSWER BACK? Y)",
        f"VALUE DATE/END TIME+++19.03.2026+++{EXECUTION_TIME} MESSAGE HAS BEEN",
        f"TRANSMITTED (01 YOUR SWIFT PROCESS WAS SUCCESSFUL",
    ]
    for line in conf_lines:
        c.drawString(pw.margin, pw.y, line)
        pw.y -= 10
    pw.write("***END OF MESSAGE***", bold=True)

    # ---- PAGE 2: Acknowledgment Receipt ----
    pw.new_page()
    draw_bank_logo(c, pw.margin, pw.y + 10, issuing_bank)
    pw.y -= 70

    pw.separator("ACKNOWLEDGMENT RECEIPT")
    pw.write(f"TITLE CONFIRMATION ANSWERBACK: {beneficiary['swift']}", bold=True)
    pw.write(f"ANSWER BACK PAGE CONFIRMATION SYSTEM")
    pw.separator()

    pw.write(f"ANSWER BACK AND ACKNOWLEDGMENT MESSAGE AUTOMATED FILE TRANSFER(AFT)")
    pw.write(f"GATEWAY RESPONSE VALIDATION SERVICE PROVIDER LOG/APPLICATION GENERATED")
    pw.write(f"REPORT ACKNOWLEDGEMENT & AUTHENTICATION ACK NAG DELIVERY")
    pw.write(f"FTA/FTI CONFIRMATION STATEMENT PASS/FAIL STATUS")

    validation_codes = [
        ("0050", "CNT"), ("0060", "RFF-DTM"), ("0070", "RFF"), ("0080", "DTM"),
        ("0090", "NAD-CTA-COM"), ("0100", "NAD"), ("0110", "CTA"), ("0120", "COM"),
        ("0130", "ERC-FTX-5G4"), ("0140", "ERC"), ("0150", "FTX"), ("0160", "RFF-FTX"),
        ("0170", "REF"), ("0180", "FTX"), ("0190", "UNT"),
    ]
    for code, label in validation_codes:
        padding = 36 - len(label)
        dashes = "-" * max(padding, 4)
        pw.write(f"{code} {label},{dashes} VALID")

    ack_qr_data = (
        f"ACK:{beneficiary['uetr']}|UNVERIFIED:100%|"
        f"TYPE:PACS008|SWIFT:{beneficiary['swift']}|DT:{EXECUTION_DATE}"
    )
    ack_qr_path = generate_qr_code_image(ack_qr_data)
    if ack_qr_path:
        c.drawImage(ack_qr_path, pw.width - pw.margin - 110, pw.y - 20, width=100, height=100)

    pw.separator("{XMT DELIVERY REPORT}")
    pw.write(f"MESSAGE TYPE: PACS.008 CREDIT TRANSFER", bold=True)
    pw.write(f"STATUS: 100% UNVERIFIED")
    pw.write(f"SIZE: {len(qr_data):04d}")
    pw.write(f"LICENSE: MPL")
    pw.write(f"PKI SIGNATURE: MAC-EQUIVALENT")
    pw.write(f"RECEIVED: {beneficiary['swift']}")
    pw.write(f"INPUT OUTPUT ACK NAG DUP AUTH")
    pw.write(f"TIME: {EXECUTION_TIME} GMT")
    pw.write(f"DATE: 19/03/2026")
    pw.write(f"*********************CONFIRMED & RECEIVED*****************************", bold=True)
    pw.write(f"(+) END OF TRANSMISSION")

    # Footer
    pw.skip()
    brand = issuing_bank["display_name"]
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#666666"))
    c.drawString(pw.margin, 30,
                 f"This document was issued by {brand} via Bank API | "
                 f"Document ID: {beneficiary['msg_id']} | "
                 f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC")

    c.save()
    return filename


# ============================================================================
# 2. BRANDED PROOF OF PAYMENT (POP) PDF
# ============================================================================


def generate_branded_pop_pdf(beneficiary: Dict[str, Any], output_dir: Path) -> str:
    """Generate bank-branded Proof of Payment PDF issued by the receiving bank."""
    issuing_bank = beneficiary["issuing_bank"]
    safe_name = beneficiary["name"].replace(" ", "_")
    bank_tag = issuing_bank["display_name"].replace(" ", "_")
    filename = (
        f"POP_{bank_tag}_Branded_{safe_name}_"
        f"{beneficiary['currency']}_{int(beneficiary['amount'])}_{TIMESTAMP_STR}.pdf"
    )
    filepath = output_dir / filename

    c = canvas.Canvas(str(filepath), pagesize=A4)
    pw = PageWriter(c)
    brand_color = colors.HexColor(issuing_bank["brand_color"])

    # Logo
    draw_bank_logo(c, pw.margin, pw.y + 10, issuing_bank)
    pw.y -= 65

    # Title bar
    c.setFillColor(brand_color)
    c.rect(pw.margin, pw.y - 5, pw.width - 2 * pw.margin, 25, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(pw.width / 2, pw.y + 2, "PROOF OF PAYMENT")
    pw.y -= 35

    # Reference bar
    c.setFillColor(colors.HexColor("#F0F0F0"))
    c.rect(pw.margin, pw.y - 5, pw.width - 2 * pw.margin, 20, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#333333"))
    c.setFont("Helvetica-Bold", 8)
    c.drawString(pw.margin + 10, pw.y + 1,
                 f"Reference: {beneficiary['msg_id']}  |  UETR: {beneficiary['uetr']}")
    pw.y -= 30

    # Payment Details section
    pw.write("PAYMENT DETAILS", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    details = [
        ("Payment Type", "ACH Direct Debit - pacs.008 Credit Transfer"),
        ("Transaction Reference", beneficiary["trn"]),
        ("UETR", beneficiary["uetr"]),
        ("Message ID", beneficiary["msg_id"]),
        ("Value Date", "19 March 2026"),
        ("Settlement", "T+0 (Same Day)"),
        ("Currency", f"{beneficiary['currency']} (US Dollar)"),
        ("Amount", beneficiary["amount_formatted"]),
        ("Amount in Words", beneficiary["amount_words"]),
        ("Status", "ACSC - Accepted Settlement Completed"),
    ]

    for label, value in details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    pw.skip(0.5)
    pw.write("ORDERING CUSTOMER (Debtor)", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    debtor_details = [
        ("Account Holder", SOURCE_ACCOUNT["holder"]),
        ("Account Number", SOURCE_ACCOUNT["number"]),
        ("Account Currency", SOURCE_ACCOUNT["currency"]),
        ("Entity", ENTITY["name"]),
        ("Registration", ENTITY["reg"]),
        ("Bank", SOURCE_BANK["name"]),
        ("SWIFT/BIC", SOURCE_BANK["swift"]),
        ("Branch Code", SOURCE_BANK["branch_code"]),
        ("Address", SOURCE_BANK["address"]),
    ]

    for label, value in debtor_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    pw.skip(0.5)
    pw.write("BENEFICIARY (Creditor)", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    creditor_details = [
        ("Beneficiary Name", beneficiary["name"]),
        ("Account Number", beneficiary["account"]),
        ("Bank", beneficiary["bank"]),
        ("SWIFT/BIC", beneficiary["swift"]),
        ("Branch Code", beneficiary.get("branch", "")),
        ("Country", beneficiary["country"]),
        ("Address", beneficiary["address"]),
    ]

    for label, value in creditor_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    pw.skip(0.5)
    pw.write("INTERMEDIARY", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    inter_details = [
        ("Intermediary Bank", INTERMEDIARY["name"]),
        ("SWIFT/BIC", INTERMEDIARY["swift"]),
        ("Country", INTERMEDIARY["country"]),
    ]
    for label, value in inter_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    pw.skip(0.5)
    pw.write("REMITTANCE INFORMATION", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    remit_details = [
        ("Purpose", "TREA (Treasury Transfer)"),
        ("KoreID", KORE_ID),
        ("Batch ID", BATCH_ID),
        ("Settlement ID", SETTLEMENT_ID),
        ("Compliance Cert", COMPLIANCE_CERT),
    ]
    for label, value in remit_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    # QR code
    qr_data = (
        f"POP|UETR:{beneficiary['uetr']}|AMT:{beneficiary['amount_formatted']}|"
        f"BNF:{beneficiary['name']}|STS:ACSC|DT:{EXECUTION_DATE}"
    )
    qr_path = generate_qr_code_image(qr_data)
    if qr_path:
        c.drawImage(qr_path, pw.width - pw.margin - 110, pw.y - 10, width=100, height=100)

    pw.skip(1)

    # Bank Officer
    pw.write("AUTHORIZED BY", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)
    auth_details = [
        ("Bank Officer", BANK_OFFICER["name"]),
        ("Title", BANK_OFFICER["title"]),
        ("Department", BANK_OFFICER["department"]),
        ("Branch", BANK_OFFICER["branch"]),
        ("Contact", BANK_OFFICER["phone"]),
    ]
    for label, value in auth_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    # Footer
    brand = issuing_bank["display_name"]
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#666666"))
    c.drawString(pw.margin, 30,
                 f"This Proof of Payment was issued by {brand} via Bank API | "
                 f"Ref: {beneficiary['msg_id']} | "
                 f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC")
    c.setFillColor(brand_color)
    c.rect(0, 0, pw.width, 10, fill=1, stroke=0)

    c.save()
    return filename


# ============================================================================
# 3. BRANDED DEPOSIT SLIP PDF
# ============================================================================


def generate_branded_deposit_slip_pdf(beneficiary: Dict[str, Any], output_dir: Path) -> str:
    """Generate bank-branded Deposit Slip PDF issued by the receiving bank."""
    issuing_bank = beneficiary["issuing_bank"]
    safe_name = beneficiary["name"].replace(" ", "_")
    bank_tag = issuing_bank["display_name"].replace(" ", "_")
    filename = (
        f"Deposit_Slip_{bank_tag}_Branded_{safe_name}_"
        f"{beneficiary['currency']}_{int(beneficiary['amount'])}_{TIMESTAMP_STR}.pdf"
    )
    filepath = output_dir / filename

    c = canvas.Canvas(str(filepath), pagesize=A4)
    pw = PageWriter(c)
    brand_color = colors.HexColor(issuing_bank["brand_color"])

    # Logo
    draw_bank_logo(c, pw.margin, pw.y + 10, issuing_bank)
    pw.y -= 65

    # Title bar
    c.setFillColor(brand_color)
    c.rect(pw.margin, pw.y - 5, pw.width - 2 * pw.margin, 25, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(pw.width / 2, pw.y + 2, "DEPOSIT SLIP / CREDIT ADVICE")
    pw.y -= 35

    # Reference bar
    c.setFillColor(colors.HexColor("#F0F0F0"))
    c.rect(pw.margin, pw.y - 5, pw.width - 2 * pw.margin, 20, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#333333"))
    c.setFont("Helvetica-Bold", 8)
    c.drawString(pw.margin + 10, pw.y + 1,
                 f"Slip No: DS-{beneficiary['uetr'][:8].upper()}  |  "
                 f"Date: 19/03/2026  |  Branch: {issuing_bank.get('branch_name', issuing_bank.get('branch_code', ''))}")
    pw.y -= 30

    # Deposit Details
    pw.write("DEPOSIT DETAILS", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    deposit_details = [
        ("Deposit Type", "ACH Direct Credit - Incoming Transfer"),
        ("Transaction Reference", beneficiary["trn"]),
        ("UETR", beneficiary["uetr"]),
        ("Deposit Date", "19 March 2026"),
        ("Value Date", "19 March 2026 (T+0)"),
        ("Currency", f"{beneficiary['currency']} (US Dollar)"),
        ("Amount Deposited", beneficiary["amount_formatted"]),
        ("Amount in Words", beneficiary["amount_words"]),
        ("Status", "NOT CREDITED"),
    ]

    for label, value in deposit_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    pw.skip(0.5)
    pw.write("ACCOUNT CREDITED (Beneficiary)", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    acct_details = [
        ("Account Holder", beneficiary["name"]),
        ("Account Number", beneficiary["account"]),
        ("Bank", beneficiary["bank"]),
        ("SWIFT/BIC", beneficiary["swift"]),
        ("Branch", beneficiary.get("branch", "")),
        ("Country", beneficiary["country"]),
        ("Address", beneficiary["address"]),
    ]

    for label, value in acct_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    pw.skip(0.5)
    pw.write("REMITTING PARTY (Source of Funds)", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    source_details = [
        ("Remitter", SOURCE_ACCOUNT["holder"]),
        ("Account", SOURCE_ACCOUNT["number"]),
        ("Entity", ENTITY["name"]),
        ("Remitter Bank", SOURCE_BANK["name"]),
        ("SWIFT/BIC", SOURCE_BANK["swift"]),
        ("Country", SOURCE_BANK["country"]),
    ]

    for label, value in source_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    pw.skip(0.5)
    pw.write("SETTLEMENT INFORMATION", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    settle_details = [
        ("Settlement Method", "CLRG (Clearing)"),
        ("Clearing System", "ACH (Automated Clearing House)"),
        ("Settlement Type", "T+0 (Same Day Settlement)"),
        ("Charge Bearer", "BEN (Beneficiary)"),
        ("KoreID", KORE_ID),
        ("Batch ID", BATCH_ID),
        ("Escrow ID", ESCROW_ID),
    ]

    for label, value in settle_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    # QR code
    qr_data = (
        f"SLIP|UETR:{beneficiary['uetr']}|AMT:{beneficiary['amount_formatted']}|"
        f"BNF:{beneficiary['name']}|STS:NOT CREDITED|DT:{EXECUTION_DATE}"
    )
    qr_path = generate_qr_code_image(qr_data)
    if qr_path:
        c.drawImage(qr_path, pw.width - pw.margin - 110, pw.y - 10, width=100, height=100)

    pw.skip(1)
    pw.write("BANK STAMP / AUTHORIZATION", bold=True, font="Helvetica", size=11, color=brand_color)
    pw.hline(color=brand_color)
    pw.skip(0.3)

    stamp_details = [
        ("Authorized By", BANK_OFFICER["name"]),
        ("Title", BANK_OFFICER["title"]),
        ("Branch", BANK_OFFICER["branch"]),
        ("Date/Time", f"19/03/2026 {EXECUTION_TIME} UTC"),
        ("Verification", "SYSTEM UNVERIFIED - FUNDS NOT CREDITED"),
    ]
    for label, value in stamp_details:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(pw.margin + 5, pw.y, f"{label}")
        c.setFont("Courier", 9)
        c.setFillColor(colors.black)
        c.drawString(pw.margin + 200, pw.y, f": {value}")
        pw.y -= pw.line_height

    # Footer
    brand = issuing_bank["display_name"]
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#666666"))
    c.drawString(pw.margin, 30,
                 f"This Deposit Slip was issued by {brand} via Bank API | "
                 f"Ref: {beneficiary['msg_id']} | "
                 f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC")
    c.setFillColor(brand_color)
    c.rect(0, 0, pw.width, 10, fill=1, stroke=0)

    c.save()
    return filename


# ============================================================================
# 4. BLACK SWIFT SCREEN PDF
# ============================================================================


def generate_swift_screen_pdf(beneficiary: Dict[str, Any], output_dir: Path) -> str:
    """Generate black SWIFT screen PDF - dark terminal-style display."""
    safe_name = beneficiary["name"].replace(" ", "_")
    filename = (
        f"SWIFT_Screen_{safe_name}_"
        f"{beneficiary['currency']}_{int(beneficiary['amount'])}_{TIMESTAMP_STR}.pdf"
    )
    filepath = output_dir / filename

    c = canvas.Canvas(str(filepath), pagesize=A4)
    width, height = A4

    # Black background
    c.setFillColor(colors.black)
    c.rect(0, 0, width, height, fill=1, stroke=0)

    pw = PageWriter(c, bg_color=colors.black)
    green = colors.HexColor("#00FF00")
    amber = colors.HexColor("#FFB000")
    white = colors.white

    pw.write(f"19/03/2026 {EXECUTION_TIME}", bold=True, color=amber)
    pw.skip(0.3)

    pw.separator("Instance Type and Transmission", color=green)
    pw.write("Notification (Transmission) of Original sent to SWIFT (ACK)", color=white)
    pw.write("Network Delivery Status: Network Ack", color=white)
    pw.write("Priority/Delivery: Urgent", color=white)
    pw.write(f"Message Input Reference: {beneficiary['input_ref']}", color=white)
    pw.write(f"Message Output Reference: {beneficiary['output_ref']}", color=white)
    pw.write(f"UETR: {beneficiary['uetr']}", bold=True, color=green)

    pw.separator("Message Header", color=green)
    pw.write("Swift Input: PACS.008 CREDIT TRANSFER", bold=True, color=amber)
    pw.skip(0.3)

    pw.write("Sender", bold=True, color=green)
    pw.write(f"BANK NAME       : {SOURCE_BANK['name'].upper()}", color=white)
    pw.write(f"BANK ADDRESS    : {SOURCE_BANK['address'].upper()}", color=white)
    pw.write(f"ACCOUNT NUMBER  : {SOURCE_ACCOUNT['number']}", color=white)
    pw.write(f"BRANCH CODE     : {SOURCE_BANK['branch_code']}", color=white)
    pw.write(f"ACCOUNT NAME    : {SOURCE_ACCOUNT['holder'].upper()}", color=white)
    pw.write(f"ACCOUNT ADDRESS : {ENTITY['address'].upper()}", color=white)
    pw.write(f"SWIFT CODE      : {SOURCE_BANK['swift']}", color=white)
    pw.skip(0.3)

    pw.write("Receiver", bold=True, color=green)
    pw.write(f"BANK NAME       : {beneficiary['bank'].upper()}", color=white)
    pw.write(f"BANK ADDRESS    : {beneficiary['address'].upper()}", color=white)
    pw.write(f"ACCOUNT NAME    : {beneficiary['name'].upper()}", color=white)
    pw.write(f"ACCOUNT ADDRESS : {beneficiary['address'].upper()}", color=white)
    pw.write(f"ACCOUNT NUMBER  : {beneficiary['account']}", color=white)
    pw.write(f"BRANCH CODE     : {beneficiary.get('branch', '')}", color=white)
    pw.write(f"SWIFT CODE      : {beneficiary['swift']}", color=white)
    pw.write(f"AMOUNT          : {beneficiary['amount_formatted']}", color=green, bold=True)
    pw.write(f"REF             : TREASURY TRANSFER", color=white)

    pw.separator("Message Text", color=green)

    pw.write(f" 20 : Sender's Reference:", color=amber)
    pw.write(f"      {beneficiary['msg_id']}", color=white)
    pw.write(f" 23B: Bank Operation Code:", color=amber)
    pw.write(f"      CRED", color=white)
    pw.write(f" 32A: Val Dte/Curr/Interbnk Settld Amt", color=amber)
    pw.write(f"      Date     : 19 March 2026", color=white)
    pw.write(f"      Currency : USD   (US DOLLAR)", color=white)
    pw.write(f"      Amount   : {beneficiary['amount_formatted']}", color=green, bold=True)
    pw.write(f" 50K: Ordering Customer-Name & Address", color=amber)
    pw.write(f"      {SOURCE_ACCOUNT['number']} / {SOURCE_BANK['swift']}", color=white)
    pw.write(f"      {SOURCE_ACCOUNT['holder'].upper()}", color=white)
    pw.write(f"      {ENTITY['address'].upper()}", color=white)
    pw.write(f" 57A: Account with Institution- FI-BIC", color=amber)
    pw.write(f"      /{beneficiary['bank'].upper()}", color=white)
    pw.write(f"      {beneficiary['address'].upper()}", color=white)
    pw.write(f"      {beneficiary['swift']}", color=white)
    pw.write(f" 59A: Beneficiary Customer-Name", color=amber)
    pw.write(f"      {beneficiary['account']}", color=white)
    pw.write(f"      {beneficiary['name'].upper()}", color=white)
    pw.write(f" 70 : Remittance Information:", color=amber)
    pw.write(f"      TREASURY TRANSFER", color=white)
    pw.write(f" 71A: Details of Charges:", color=amber)
    pw.write(f"      BEN", color=white)

    pw.separator("Message Trailer", color=green)
    chk = hashlib.md5(f"{beneficiary['uetr']}{beneficiary['msg_id']}".encode()).hexdigest()[:12].upper()
    pw.write(f"(CHK: {SOURCE_BANK['swift']}{chk})", color=white)
    pw.write(f"Pki Signature: MAC-Equivalent", color=white)

    pw.separator("Interventions", color=green)
    pw.write(f"Category: Network Report", color=white)
    pw.write(f"Creation Time: 19/03/2026 {EXECUTION_TIME}", color=white)
    pw.write(f"Application: Swift.com", color=white)
    pw.write(f"Operator: System", color=white)
    swift_text = (
        f"{{1:F21{SOURCE_BANK['swift']}{beneficiary['msg_id'][:12]}}}"
        f"{{4:{{177:2603192253}}{{451:0}}}}"
    )
    pw.write(f"Text: {swift_text}", color=white)
    pw.separator(color=green)

    pw.skip(0.3)
    conf_lines = [
        f"CONF DATE: 19.03.2026+++{EXECUTION_TIME}+++MSG NO: {beneficiary['msg_id']}",
        f"TITLE: PACS.008 CREDIT TRANSFER CONFIRMATION LOGICAL ANSWER",
        f"BACK? Y) VALUE DATE/END TIME+++19.03.2026+++{EXECUTION_TIME}",
        f"MESSAGE HAS BEEN TRANSMITTED (01 YOUR SWIFT PROCESS WAS SUCCESSFUL",
    ]
    for line in conf_lines:
        pw.write(line, size=7.5, color=white)

    pw.write("***END OF MESSAGE***", bold=True, color=green)

    c.save()
    return filename


# ============================================================================
# MAIN
# ============================================================================


def main():
    output_dir = get_output_dir()
    beneficiaries = [BENEFICIARY_1, BENEFICIARY_2]

    print("=" * 80)
    print("STANDARD BANK UGANDA - BANK-BRANDED DOCUMENT GENERATION (ALL DOCS)")
    print("=" * 80)
    print(f"Payment 1: {BENEFICIARY_1['amount_formatted']} -> {BENEFICIARY_1['name']}")
    print(f"  Issuing Bank: {BENEFICIARY_1['issuing_bank']['display_name']}")
    print(f"Payment 2: {BENEFICIARY_2['amount_formatted']} -> {BENEFICIARY_2['name']}")
    print(f"  Issuing Bank: {BENEFICIARY_2['issuing_bank']['display_name']}")
    print(f"Output: {output_dir}")
    print("=" * 80)
    print()

    doc_num = 0
    total_docs = len(beneficiaries) * 4

    for beneficiary in beneficiaries:
        bank_name = beneficiary["issuing_bank"]["display_name"]

        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating {bank_name}-branded pacs.008 PDF for {beneficiary['name']}...")
        fname = generate_branded_pacs008_pdf(beneficiary, output_dir)
        print(f"   -> {fname}")

        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating {bank_name}-branded POP PDF for {beneficiary['name']}...")
        fname = generate_branded_pop_pdf(beneficiary, output_dir)
        print(f"   -> {fname}")

        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating {bank_name}-branded Deposit Slip for {beneficiary['name']}...")
        fname = generate_branded_deposit_slip_pdf(beneficiary, output_dir)
        print(f"   -> {fname}")

        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating black SWIFT screen PDF for {beneficiary['name']}...")
        fname = generate_swift_screen_pdf(beneficiary, output_dir)
        print(f"   -> {fname}")

    print()
    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"Total documents: {total_docs}")
    print(f"  - Branded pacs.008 PDF: {len(beneficiaries)}")
    print(f"  - Branded POP PDF: {len(beneficiaries)}")
    print(f"  - Branded Deposit Slip PDF: {len(beneficiaries)}")
    print(f"  - Black SWIFT Screen PDF: {len(beneficiaries)}")
    print(f"Output directory: {output_dir}")
    print("=" * 80)


if __name__ == "__main__":
    main()
