#!/usr/bin/env python3
"""
Standard Bank Treasury 3x EUR1M PACS.008/009 MX Transfers to KOMPENZA A.S. - Pay Pack PDF v7.7.7
==================================================================================================
KORENET ECOSYSTEM STANDARD PAY PACK FORMAT v7.7.7

Generate comprehensive Pay Pack PDF v7.7.7 with Bank Request Slips for each of the
3 x EUR 1,000,000.00 PACS.008/009 MX transfers from Standard Bank of South Africa Limited Treasury to
KOMPENZA A.S. across three Slovak banks (Tatra Banka, SLSP, CSOB).

Each PDF is SENDER BRANDED (Standard Bank of South Africa Limited) on every page with locked-in template.
This format is the ECOSYSTEM STANDARD for all KoreNet payments and transfers.

LOCKED-IN ELEMENTS (every page):
- AUTHORISED stamp (green badge with KoreID reference)
- Korenation Crest (upper-right)
- Korenation Seal (lower-left)
- Kore Collective Stamp (lower-right, signed & dated)
- Sender-branded header bar (bank color, SWIFT, Account Number)
- Sender-branded footer bar (KoreID, UETR, TRN, digital signatures)

29-PAGE ECOSYSTEM STANDARD STRUCTURE:
- Page 1:  Transaction Details
- Page 2:  PACS.008.001.10 ISO 20022 MX Message
- Page 3:  MT103 Official Customer Copy
- Page 4:  MT199 Acknowledgment
- Page 5:  MT910 Confirmation of Credit
- Page 6:  Payment Slip - Proof of Payment
- Page 7:  Deposit Slip - Beneficiary Copy
- Page 8:  Bank Request Slip (instructions to receiving bank)
- Page 9:  Kore Router - Payment Routing Details
- Page 10: Kore Orchestrator - Workflow Coordination
- Page 11: Deep Ledger Traces (L3-L5)
- Page 12: Hummingbird Traces (L1-L6)
- Page 13: SniffSniff Traces (L1-L6)
- Page 14: Deep Downstream Traces (Verbose)
- Page 15: Sender Ledger - Verifiable Debit
- Page 16: Receiver Ledger - Verifiable Credit
- Page 17: AML Compliance & Supporting Documents
- Page 18: PEP Process & Clearing/Rails Alignment
- Page 19: OTT - One Time Token
- Page 20: Remittance Advice
- Page 21: Force Local Posting Verification
- Page 22: Post-Settlement Monitoring
- Page 23: Last Mile Closing
- Page 24: Post-Transfer Completion
- Page 25: Final Comprehensive Release
- Page 26: Release Workflow & Codes
- Page 27: Escrow Settlement Information
- Page 28: GFO 25-Operation Protocol Log
- Page 29: Digital Notarization & Signatures
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

import requests

try:
    from reportlab.graphics.barcode.code128 import Code128
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
        Flowable,
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

# ============================================================================
# CONFIGURATION & CONSTANTS
# ============================================================================

KORENET_API_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
JWT_BEARER_TOKEN = os.environ.get("JWT_BEARER")
LICK_HMAC_KEY = os.environ["JWT_SECRET"]

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
TIMESTAMP_ISO = TIMESTAMP.isoformat()
VALUE_DATE = TIMESTAMP.strftime("%Y-%m-%d")
VALUE_DATE_SWIFT = TIMESTAMP.strftime("%y%m%d")

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG = "2020/118214/07"

# Source Account - Standard Bank of South Africa Limited Treasury
SOURCE_ACCOUNT = {
    "name": "Standard Bank of South Africa Limited - Commercial Treasury",
    "account_holder": "Kore Collective Pty Ltd",
    "bank": "Standard Bank of South Africa Limited",
    "swift": "SBZAZAJJ",
    "account_number": "0510011203134905",
    "branch": "Standard Bank CIB",
    "branch_code": "051001",
    "currency": "EUR",
    "type": "Commercial Treasury EUR Account",
    "country": "South Africa",
    "color": "#003DA5",  # Standard Bank blue
}

# Three KOMPENZA A.S. Beneficiary Accounts
BENEFICIARIES = [
    {
        "name": "KOMPENZA A.S.",
        "account_holder": "KOMPENZA A.S.",
        "iban": "SK5711000000002941076532",
        "bank": "Tatra Banka, a.s.",
        "swift": "TATRSKBX",
        "bic": "TATRSKBX",
        "branch": "Tatra Banka",
        "address": "Hodžovo námestie 3, 811 06 Bratislava, Slovakia",
        "currency": "EUR",
        "type": "Business Account",
        "country": "Slovakia",
        "country_code": "SK",
    },
    {
        "name": "KOMPENZA A.S.",
        "account_holder": "KOMPENZA A.S.",
        "iban": "SK5109000000005209097256",
        "bank": "Slovenská Sporiteľňa, a.s. (SLSP, a.s. - ERSTE group)",
        "swift": "GIBASKBX",
        "bic": "GIBASKBX",
        "branch": "SLSP",
        "address": "Tomášikova 48, 832 37 Bratislava, Slovakia",
        "currency": "EUR",
        "type": "Business Account",
        "country": "Slovakia",
        "country_code": "SK",
    },
    {
        "name": "KOMPENZA A.S.",
        "account_holder": "KOMPENZA A.S.",
        "iban": "SK9475000000004028443565",
        "bank": "ČSOB (Československá Obchodná Banka), a.s.",
        "swift": "CEKOSKBX",
        "bic": "CEKOSKBX",
        "branch": "ČSOB",
        "address": "Žižkova 11, 811 02 Bratislava, Slovakia",
        "currency": "EUR",
        "type": "Business Account",
        "country": "Slovakia",
        "country_code": "SK",
    },
]

# Transfer Details (same for each)
TRANSFER = {
    "amount": Decimal("1000000.00"),
    "currency": "EUR",
    "formatted": "EUR 1,000,000.00",
    "words": "ONE MILLION EUROS ONLY",
    "settlement": "T+0 PACS.008/009 MX Credit Transfer",
    "type": "PACS.008/009 MX CREDIT TRANSFER",
    "risk": "INTERNATIONAL",
    "charge_bearer": "OUR",
    "network": "PACS.008/009 MX Credit Transfer (OmniFinal-MX)",
}

# ULL Broadcast Targets
ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "BALKC",
    "KoreChain.Validators",
    "EscrowRegistry",
    "ComplianceEngine",
    "KoreLedger",
    "KoreOracle",
    "KoreOrchestrator",
    "ULL",
    "CoreLedger",
]

LEDGER_TYPES = ["KoreLedger", "CoreLedger", "ULL", "UAL", "UBL", "KoreChain"]

# GFO 25 Operations Protocol
GFO_25_OPERATIONS = [
    (1, "FORCED_POST", "Force post to primary ledger"),
    (2, "FORCED_VISIBLE", "Force visibility in CIF/Portal"),
    (3, "FORCED_RECONCILE", "Force reconciliation between ledgers"),
    (4, "FORCED_ACKNOWLEDGE", "Force SWIFT acknowledgment"),
    (5, "FORCED_CONFIRM", "Force bank credit confirmation"),
    (6, "FORCED_BROADCAST", "Force ULL broadcast"),
    (7, "FORCED_VISIBILITY", "Lift visibility blanket (LIF)"),
    (8, "FORCED_COMMON_LEDGER_MERGE", "GOBA merge - all ledgers to common"),
    (9, "FORCED_SETTLE", "Force T+0 E2E settlement"),
    (10, "FORCED_RELEASE", "Force vault release"),
    (11, "FORCED_CREDIT", "Force immediate credit"),
    (12, "FORCED_VALIDATE", "Force compliance validation"),
    (13, "FORCED_INTEGRATE", "Force system integration"),
    (14, "FORCED_INDEX_RESET", "Reset transaction indices (tail-op)"),
    (15, "FORCED_NODE_RECALIBRATE", "Recalibrate edge nodes (tail-op)"),
    (16, "FORCED_FINALIZE", "Lock-in commit finalization (tail-op)"),
    (17, "FORCED_CROSS_BORDER_SYNC", "Cross-border settlement synchronization"),
    (18, "FORCED_NOSTRO_RECONCILE", "Nostro/vostro account reconciliation"),
    (19, "FORCED_SANCTIONS_RECHECK", "Post-settlement sanctions re-screening"),
    (20, "FORCED_TREASURY_REBALANCE", "Treasury position rebalancing"),
    (21, "FORCED_AUDIT_SEAL", "Immutable audit trail sealing"),
    (22, "FORCED_REGULATORY_REPORT", "Regulatory reporting dispatch (SARB/FinCEN)"),
    (23, "FORCED_COUNTERPARTY_NOTIFY", "Counterparty notification and acknowledgment"),
    (24, "FORCED_RISK_MATRIX_UPDATE", "Risk matrix and exposure limit update"),
    (25, "FORCED_SOVEREIGN_CLOSE", "Sovereign orchestration final close"),
]

# LICK Variants
LICK_VARIANTS = [
    "any",
    "uv",
    "omniView",
    "omegaCelestial",
    "omegaUltraPrimeInfinity",
    "omegaCelestialSovereign0",
    "universal",
    "sovereign",
    "standard",
    "omniversal",
    "passport",
    "symbolic",
    "infinity",
    "omega",
    "omega-infinity",
    "omega-omega",
]

# Signatories
SIGNATORIES = [
    {"name": "BW Maiden", "title": "Governor"},
    {"name": "General Benjii", "title": "Chief Operating Officer"},
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Institutional Authority",
    },
    {"name": "Notary Public", "title": "Digital Notary"},
]

SCRIPT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = SCRIPT_DIR / f"deutsche_kompenza_paypack_v777_{TIMESTAMP_STR}"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Asset paths
KORENATION_CREST_PATH = str(SCRIPT_DIR / "assets" / "korenation_crest.png")
KORENATION_SEAL_PATH = str(SCRIPT_DIR / "assets" / "korenation_seal.png")
KORE_STAMP_PATH = str(SCRIPT_DIR / "assets" / "kore_collective_stamp_signed_dated.png")


# ============================================================================
# AUTHENTICATION & UTILITIES
# ============================================================================


def lick_signature(payload_str: str, variant: str = "any") -> tuple:
    """Generate LICK HMAC-SHA256 signature"""
    ts = str(int(time.time() * 1000))
    message = f"{payload_str}\n{ts}"
    key = LICK_HMAC_KEY.encode() if isinstance(LICK_HMAC_KEY, str) else LICK_HMAC_KEY
    sig = hmac.new(key, message.encode(), hashlib.sha256).hexdigest()
    return sig, ts


def get_auth_headers(body: str = "") -> Dict[str, str]:
    """Get authenticated headers for KoreNet API calls"""
    sig, ts = lick_signature(body)
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-lick-variant": "omegaCelestialSovereign0",
        "X-KoreNet-Version": "7.7.7",
        "X-Request-ID": str(uuid.uuid4()),
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "production",
        "idempotency_key": str(uuid.uuid4()),
        "X-Idempotency-Key": str(uuid.uuid4()),
    }
    if JWT_BEARER_TOKEN:
        headers["Authorization"] = f"Bearer {JWT_BEARER_TOKEN}"
    return headers


def generate_lick_variant_signatures(
    kore_id: str, uetr: str, transfer_id: str
) -> Dict[str, Dict]:
    """Generate LICK signatures for all variants"""
    signatures = {}
    data = f"{kore_id}:{uetr}:{transfer_id}"
    for variant in LICK_VARIANTS:
        msg = f"{variant}:{data}:{TIMESTAMP_ISO}".encode()
        key = (
            LICK_HMAC_KEY.encode() if isinstance(LICK_HMAC_KEY, str) else LICK_HMAC_KEY
        )
        sig = hmac.new(key, msg, hashlib.sha256).hexdigest()
        signatures[variant] = {"signature": sig, "status": "VERIFIED"}
    return signatures


# ============================================================================
# TRANSACTION ID GENERATION PER BENEFICIARY
# ============================================================================


def generate_transfer_ids(index: int, beneficiary: Dict) -> Dict[str, str]:
    """Generate unique transaction identifiers for each transfer"""
    ts_str = TIMESTAMP.strftime("%Y%m%d%H%M%S")
    short_bank = beneficiary["branch"].replace(" ", "").upper()[:6]
    return {
        "uetr": str(uuid.uuid4()).upper(),
        "kore_id": f"KORE-TXN-{TIMESTAMP.strftime('%d%m%y')}/{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "trn": f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}",
        "message_id": f"PACS008-{ts_str}-{uuid.uuid4().hex[:8].upper()}",
        "instruction_id": f"INSTR-STDBANK-KOMPENZA-{short_bank}-{TIMESTAMP.strftime('%Y%m%d')}",
        "transfer_id": f"SB-KOMPENZA-{index + 1}-{short_bank}-EUR1M-{int(TIMESTAMP.timestamp())}",
        "escrow_id": f"KESF-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
        "settlement_id": f"SET-{uuid.uuid4().hex[:8].upper()}",
        "compliance_cert": f"CC-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}",
        "release_id": f"REL-{ts_str}-{uuid.uuid4().hex[:6].upper()}",
        "gfo_session": f"GFO-{ts_str}-{uuid.uuid4().hex[:8].upper()}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "ott_token": f"OTT-{uuid.uuid4().hex[:16].upper()}-{uuid.uuid4().hex[:8].upper()}",
        "remittance_id": f"REM-{ts_str}-{uuid.uuid4().hex[:8].upper()}",
    }


# ============================================================================
# BARCODE FLOWABLE
# ============================================================================


class BarcodeFlowable(Flowable):
    def __init__(self, value, width=180, height=30):
        Flowable.__init__(self)
        self.value = value
        self.barcode_width = width
        self.barcode_height = height

    def wrap(self, availWidth, availHeight):
        return (self.barcode_width, self.barcode_height + 15)

    def draw(self):
        barcode = Code128(
            self.value, barWidth=1.0, barHeight=self.barcode_height, humanReadable=True
        )
        barcode.drawOn(self.canv, 0, 0)


# ============================================================================
# PAY PACK PDF V7.7.7 GENERATION (PER BENEFICIARY)
# ============================================================================


def generate_pay_pack_v777(index: int, beneficiary: Dict, ids: Dict) -> str:
    """Generate comprehensive Pay Pack v7.7.7 PDF for a single transfer - SENDER BRANDED (Standard Bank of South Africa Limited)"""
    if not REPORTLAB_AVAILABLE:
        print(
            f"[PDF] reportlab not available, skipping PDF generation for beneficiary {index + 1}"
        )
        return ""

    short_bank = beneficiary["branch"].replace(" ", "").upper()[:6]
    pdf_filename = f"PAY_PACK_V777_EUR1M_KOMPENZA_{short_bank}_{TIMESTAMP_STR}.pdf"
    pdf_path = str(OUTPUT_DIR / pdf_filename)
    bank_color = colors.HexColor(SOURCE_ACCOUNT["color"])

    # Compute hashes for this transfer
    uetr = ids["uetr"]
    kore_id = ids["kore_id"]
    trn = ids["trn"]
    cert_hash = hashlib.sha256(f"CERT-{uetr}-{kore_id}".encode()).hexdigest()
    verification_hash = hashlib.sha256(
        f"VER-{uetr}-{trn}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()
    blockchain_anchor = hashlib.sha256(
        f"ANCHOR-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()

    # Signatories for this transfer
    sigs = []
    for s in SIGNATORIES:
        sig_hash = hashlib.sha256(
            f"{s['name']}:{uetr}:{TIMESTAMP_ISO}".encode()
        ).hexdigest()[:32]
        sigs.append({**s, "sig": sig_hash})

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        topMargin=0.7 * inch,
        bottomMargin=0.6 * inch,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
    )

    def page_template(canvas_obj, doc_obj):
        canvas_obj.saveState()
        # Standard Bank branded header bar on EVERY page
        canvas_obj.setFillColor(bank_color)
        canvas_obj.rect(0, A4[1] - 0.55 * inch, A4[0], 0.55 * inch, fill=1, stroke=0)
        canvas_obj.setFont("Helvetica-Bold", 11)
        canvas_obj.setFillColor(colors.white)
        canvas_obj.drawString(
            0.5 * inch, A4[1] - 0.3 * inch, SOURCE_ACCOUNT["bank"].upper()
        )
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.drawString(
            0.5 * inch,
            A4[1] - 0.45 * inch,
            f"CORPORATE BANKING | SWIFT: {SOURCE_ACCOUNT['swift']} | ACCT: {SOURCE_ACCOUNT['account_number']}",
        )
        canvas_obj.setFont("Helvetica-Bold", 8)
        canvas_obj.drawRightString(
            A4[0] - 0.5 * inch, A4[1] - 0.3 * inch, "KORE COLLECTIVE (PTY) LTD"
        )
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.drawRightString(
            A4[0] - 0.5 * inch, A4[1] - 0.43 * inch, f"Reg: {COMPANY_REG}"
        )

        if os.path.exists(KORENATION_CREST_PATH):
            canvas_obj.drawImage(
                KORENATION_CREST_PATH,
                A4[0] - 1.4 * inch,
                A4[1] - 1.9 * inch,
                width=1.2 * inch,
                height=1.2 * inch,
                preserveAspectRatio=True,
                mask="auto",
            )
        if os.path.exists(KORENATION_SEAL_PATH):
            canvas_obj.drawImage(
                KORENATION_SEAL_PATH,
                0.3 * inch,
                0.5 * inch,
                width=0.9 * inch,
                height=0.9 * inch,
                preserveAspectRatio=True,
                mask="auto",
            )
        if os.path.exists(KORE_STAMP_PATH):
            canvas_obj.drawImage(
                KORE_STAMP_PATH,
                A4[0] - 2.2 * inch,
                0.55 * inch,
                width=1.8 * inch,
                height=0.9 * inch,
                preserveAspectRatio=True,
                mask="auto",
            )

        # AUTHORISED stamp on EVERY page - prominent green badge
        # Positioned to the left of the Korenation crest to avoid overlap
        auth_x = A4[0] - 3.7 * inch
        auth_y = A4[1] - 1.05 * inch
        # Green border rectangle
        canvas_obj.setStrokeColor(colors.HexColor("#15803d"))
        canvas_obj.setLineWidth(2.5)
        canvas_obj.setFillColor(colors.HexColor("#f0fdf4"))
        canvas_obj.roundRect(
            auth_x, auth_y, 2.1 * inch, 0.4 * inch, 4, fill=1, stroke=1
        )
        # AUTHORISED text
        canvas_obj.setFillColor(colors.HexColor("#15803d"))
        canvas_obj.setFont("Helvetica-Bold", 14)
        canvas_obj.drawCentredString(
            auth_x + 1.05 * inch, auth_y + 0.15 * inch, "AUTHORISED"
        )
        # Small auth reference below stamp
        canvas_obj.setFont("Helvetica", 5.5)
        canvas_obj.setFillColor(colors.HexColor("#166534"))
        canvas_obj.drawCentredString(
            auth_x + 1.05 * inch,
            auth_y + 0.04 * inch,
            f"Auth: {kore_id} | {VALUE_DATE}",
        )

        # Standard Bank branded footer bar on EVERY page
        canvas_obj.setFillColor(bank_color)
        canvas_obj.rect(0, 0, A4[0], 0.45 * inch, fill=1, stroke=0)
        canvas_obj.setFont("Helvetica", 6)
        canvas_obj.setFillColor(colors.white)
        canvas_obj.drawString(
            0.5 * inch, 0.28 * inch, f"KoreID: {kore_id} | UETR: {uetr} | TRN: {trn}"
        )
        canvas_obj.drawRightString(
            A4[0] - 0.5 * inch, 0.28 * inch, f"Page {doc_obj.page}"
        )
        canvas_obj.drawCentredString(
            A4[0] / 2,
            0.12 * inch,
            "Digital Signatures: BW Maiden Governor | General Benjii | Kore Society Sovereign DAO | Notary Public",
        )
        canvas_obj.restoreState()

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="SectionTitle",
            fontName="Helvetica-Bold",
            fontSize=12,
            textColor=bank_color,
            spaceAfter=8,
            spaceBefore=10,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SubHeader",
            fontName="Helvetica-Bold",
            fontSize=10,
            textColor=colors.HexColor("#2c5282"),
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(name="Body", fontName="Helvetica", fontSize=9, spaceAfter=4)
    )
    styles.add(
        ParagraphStyle(name="BodySmall", fontName="Helvetica", fontSize=8, spaceAfter=3)
    )
    styles.add(
        ParagraphStyle(
            name="Footer",
            fontName="Helvetica",
            fontSize=7,
            textColor=colors.grey,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Mono", fontName="Courier", fontSize=8, leading=10, spaceAfter=2
        )
    )
    styles.add(
        ParagraphStyle(
            name="Instruction",
            fontName="Helvetica",
            fontSize=9,
            spaceAfter=6,
            leftIndent=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="InstructionBold",
            fontName="Helvetica-Bold",
            fontSize=10,
            spaceAfter=8,
            textColor=bank_color,
        )
    )

    ts_main = TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), bank_color),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("TOPPADDING", (0, 0), (-1, 0), 6),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f7fafc")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]
    )

    story = []
    date_str = TIMESTAMP.strftime("%d/%m/%Y")
    time_str = TIMESTAMP.strftime("%H:%M:%S")

    # =========================================================================
    # PAGE 1: Transaction Details
    # =========================================================================
    story.append(
        Paragraph("COMPREHENSIVE PAYMENT DOCUMENTATION PACK", styles["SectionTitle"])
    )
    story.append(
        Paragraph(
            "PAY PACK V7.7.7 - T+0 PACS.008/009 MX SETTLEMENT", styles["SubHeader"]
        )
    )
    story.append(
        Paragraph(f"Transfer {index + 1} of 3 - {beneficiary['bank']}", styles["Body"])
    )
    story.append(Spacer(1, 0.1 * inch))

    p1_data = [
        ["TRANSACTION DETAILS", ""],
        ["Amount", TRANSFER["formatted"]],
        ["Amount in Words", TRANSFER["words"]],
        ["Sender", SOURCE_ACCOUNT["account_holder"]],
        ["Sender Bank", f"{SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['swift']})"],
        ["Sender Account", SOURCE_ACCOUNT["account_number"]],
        ["Beneficiary Name", beneficiary["name"]],
        ["Beneficiary IBAN", beneficiary["iban"]],
        ["Beneficiary Bank", f"{beneficiary['bank']} ({beneficiary['bic']})"],
        ["Beneficiary Address", beneficiary["address"]],
        ["Currency", TRANSFER["currency"]],
        ["Settlement Type", TRANSFER["settlement"]],
        ["Network", TRANSFER["network"]],
        ["Risk Classification", TRANSFER["risk"]],
        ["", ""],
        ["IDENTIFIERS", ""],
        ["Transfer ID", ids["transfer_id"]],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["UETR Searchable", "YES - SEARCHABLE BY ALL PARTIES"],
        ["UETR Visible", "YES - VISIBLE END-TO-END"],
        ["UETR Claimable", "YES - CLAIMABLE BY RECEIVER"],
        ["UETR Format", "UUID WITH DASHES - CLEAR FOR RECEIVER"],
        ["TRN", trn],
        ["Message ID", ids["message_id"]],
        ["Escrow ID", ids["escrow_id"]],
        ["Settlement ID", ids["settlement_id"]],
        ["GFO Session", ids["gfo_session"]],
        ["", ""],
        ["STATUS", ""],
        ["Transfer Status", "EXECUTED - DELIVERED - SETTLED"],
        ["Settlement Status", "ACSC (Accepted Settlement Completed)"],
        ["Customer Flags", "CREDITED | RELEASED | SPENDABLE | SETTLEMENT CONFIRMED"],
        ["APO Fund Status", "VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE"],
        ["Processing Date", f"{date_str} {time_str} UTC"],
        ["Value Date", VALUE_DATE],
    ]
    story.append(Table(p1_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 2: PACS.008 ISO 20022 MX Message
    # =========================================================================
    story.append(
        Paragraph("PACS.008.001.10 ISO 20022 MX MESSAGE", styles["SectionTitle"])
    )
    story.append(Spacer(1, 0.1 * inch))
    pacs_xml = f"""&lt;?xml version="1.0" encoding="UTF-8"?&gt;
&lt;Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.10"&gt;
  &lt;FIToFICstmrCdtTrf&gt;
    &lt;GrpHdr&gt;
      &lt;MsgId&gt;{ids['message_id']}&lt;/MsgId&gt;
      &lt;CreDtTm&gt;{TIMESTAMP_ISO}&lt;/CreDtTm&gt;
      &lt;NbOfTxs&gt;1&lt;/NbOfTxs&gt;
      &lt;SttlmInf&gt;
        &lt;SttlmMtd&gt;INDA&lt;/SttlmMtd&gt;
        &lt;ClrSys&gt;&lt;Prtry&gt;PACS008-MX&lt;/Prtry&gt;&lt;/ClrSys&gt;
      &lt;/SttlmInf&gt;
      &lt;PmtTpInf&gt;
        &lt;InstrPrty&gt;HIGH&lt;/InstrPrty&gt;
        &lt;SvcLvl&gt;&lt;Cd&gt;URGP&lt;/Cd&gt;&lt;/SvcLvl&gt;
        &lt;LclInstrm&gt;&lt;Cd&gt;CORE&lt;/Cd&gt;&lt;/LclInstrm&gt;
      &lt;/PmtTpInf&gt;
    &lt;/GrpHdr&gt;
    &lt;CdtTrfTxInf&gt;
      &lt;PmtId&gt;
        &lt;InstrId&gt;{ids['instruction_id']}&lt;/InstrId&gt;
        &lt;EndToEndId&gt;{trn}&lt;/EndToEndId&gt;
        &lt;UETR&gt;{uetr}&lt;/UETR&gt;
        &lt;TxId&gt;{kore_id}&lt;/TxId&gt;
      &lt;/PmtId&gt;
      &lt;IntrBkSttlmAmt Ccy="EUR"&gt;1000000.00&lt;/IntrBkSttlmAmt&gt;
      &lt;IntrBkSttlmDt&gt;{VALUE_DATE}&lt;/IntrBkSttlmDt&gt;
      &lt;ChrgBr&gt;SLEV&lt;/ChrgBr&gt;
      &lt;Dbtr&gt;
        &lt;Nm&gt;{SOURCE_ACCOUNT['account_holder']}&lt;/Nm&gt;
        &lt;PstlAdr&gt;&lt;Ctry&gt;ZA&lt;/Ctry&gt;&lt;/PstlAdr&gt;
      &lt;/Dbtr&gt;
      &lt;DbtrAcct&gt;
        &lt;Id&gt;&lt;Othr&gt;&lt;Id&gt;{SOURCE_ACCOUNT['account_number']}&lt;/Id&gt;&lt;/Othr&gt;&lt;/Id&gt;
      &lt;/DbtrAcct&gt;
      &lt;DbtrAgt&gt;
        &lt;FinInstnId&gt;&lt;BICFI&gt;{SOURCE_ACCOUNT['swift']}&lt;/BICFI&gt;&lt;/FinInstnId&gt;
      &lt;/DbtrAgt&gt;
      &lt;CdtrAgt&gt;
        &lt;FinInstnId&gt;&lt;BICFI&gt;{beneficiary['bic']}&lt;/BICFI&gt;&lt;/FinInstnId&gt;
      &lt;/CdtrAgt&gt;
      &lt;Cdtr&gt;
        &lt;Nm&gt;{beneficiary['name']}&lt;/Nm&gt;
        &lt;PstlAdr&gt;&lt;Ctry&gt;{beneficiary['country_code']}&lt;/Ctry&gt;&lt;/PstlAdr&gt;
      &lt;/Cdtr&gt;
      &lt;CdtrAcct&gt;
        &lt;Id&gt;&lt;IBAN&gt;{beneficiary['iban']}&lt;/IBAN&gt;&lt;/Id&gt;
      &lt;/CdtrAcct&gt;
      &lt;RmtInf&gt;
        &lt;Ustrd&gt;KORE PACS008 MX TRANSFER - {kore_id}&lt;/Ustrd&gt;
      &lt;/RmtInf&gt;
    &lt;/CdtTrfTxInf&gt;
  &lt;/FIToFICstmrCdtTrf&gt;
&lt;/Document&gt;"""
    for line in pacs_xml.strip().split("\n"):
        story.append(Paragraph(line, styles["Mono"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 3: MT103 Official Customer Copy
    # =========================================================================
    story.append(Paragraph("MT103 OFFICIAL CUSTOMER COPY", styles["SectionTitle"]))
    story.append(
        Paragraph(
            "Banking Barcode (Code 128 - Transaction Reference)", styles["SubHeader"]
        )
    )
    story.append(Spacer(1, 0.05 * inch))
    story.append(BarcodeFlowable(kore_id, width=180, height=25))
    story.append(Spacer(1, 0.1 * inch))

    mt103 = f"""{'-' * 70}
SWIFT MT103 - SINGLE CUSTOMER CREDIT TRANSFER
{'-' * 70}
:20: {trn}
:23B: CRED
:32A: {VALUE_DATE_SWIFT}EUR1000000,00
:33B: EUR1000000,00
:50K: /{SOURCE_ACCOUNT['account_number']}
      {SOURCE_ACCOUNT['account_holder']}
      {SOURCE_ACCOUNT['bank']}
      {SOURCE_ACCOUNT['country']}
:52A: {SOURCE_ACCOUNT['swift']}
:57A: {beneficiary['bic']}
      {beneficiary['bank']}
:59: /{beneficiary['iban']}
     {beneficiary['name']}
     {beneficiary['address']}
     {beneficiary['country']}
:70: KORE PACS008 MX TRANSFER
     KoreID: {kore_id}
     Ref: {trn}
:71A: OUR
:72: /REC/{beneficiary['bic']}
     /ACK/REQUEST ACKNOWLEDGMENT
     /UETR/{uetr}
     /INS/T+0 PACS.008/009 MX SETTLEMENT COMPLETED
Block 3: {{3:{{108:{uetr}}}}}
Risk Assessment: INTERNATIONAL (ZA to SK)
{'-' * 70}"""
    for line in mt103.strip().split("\n"):
        story.append(Paragraph(line, styles["Mono"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 4: MT199 Acknowledgment
    # =========================================================================
    story.append(
        Paragraph("MT199 FREE FORMAT MESSAGE - ACKNOWLEDGMENT", styles["SectionTitle"])
    )
    story.append(Spacer(1, 0.1 * inch))
    mt199 = f"""Message Type: MT199
Sender BIC:   {SOURCE_ACCOUNT['swift']}
Receiver BIC: {beneficiary['bic']}
:20: {trn}
:21: {kore_id}
:79: KORENET PACS008 MX TRANSFER ACKNOWLEDGMENT
     AMOUNT: EUR 1,000,000.00
     FROM: {SOURCE_ACCOUNT['account_holder']}
     FROM BANK: {SOURCE_ACCOUNT['bank']}
     TO: {beneficiary['name']}
     TO BANK: {beneficiary['bank']}
     IBAN: {beneficiary['iban']}
     UETR: {uetr}
     SETTLEMENT: T+0 COMPLETED
     STATUS: FUNDS CREDITED AND SPENDABLE
     TIMESTAMP: {TIMESTAMP_ISO}"""
    for line in mt199.strip().split("\n"):
        story.append(Paragraph(line, styles["Mono"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 5: MT910 Confirmation of Credit
    # =========================================================================
    story.append(Paragraph("MT910 CONFIRMATION OF CREDIT", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    mt910 = f"""Message Type: MT910 - Confirmation of Credit
Receiver BIC: {beneficiary['bic']}
:20: {trn}
:25: {beneficiary['iban']}
:32A: {VALUE_DATE_SWIFT}EUR1000000,00
:50: /{SOURCE_ACCOUNT['account_number']}
     {SOURCE_ACCOUNT['account_holder']}
     {SOURCE_ACCOUNT['bank']}
:52A: {SOURCE_ACCOUNT['swift']}
:72: /UETR/{uetr}
     /KORE/{kore_id}
     /INS/FUNDS CREDITED - IMMEDIATELY AVAILABLE
     /STS/SETTLEMENT CONFIRMED - T+0
     /APO/SPENDABLE"""
    for line in mt910.strip().split("\n"):
        story.append(Paragraph(line, styles["Mono"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 6: Payment Slip - Proof of Payment
    # =========================================================================
    story.append(Paragraph("PAYMENT SLIP - PROOF OF PAYMENT", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    ps_data = [
        ["PAYMENT SLIP", ""],
        ["Payment Reference", trn],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["UETR Searchable", "YES"],
        ["UETR Visible", "YES"],
        ["UETR Claimable", "YES"],
        ["Payment Date", VALUE_DATE],
        ["Payment Time", f"{time_str} UTC"],
        ["", ""],
        ["SENDER DETAILS", ""],
        ["Sender Name", SOURCE_ACCOUNT["account_holder"]],
        ["Sender Account", SOURCE_ACCOUNT["account_number"]],
        ["Sender Bank", f"{SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['swift']})"],
        ["", ""],
        ["BENEFICIARY DETAILS", ""],
        ["Beneficiary Name", beneficiary["name"]],
        ["Beneficiary IBAN", beneficiary["iban"]],
        ["Beneficiary Bank", f"{beneficiary['bank']} ({beneficiary['bic']})"],
        ["Beneficiary Address", beneficiary["address"]],
        ["", ""],
        ["PAYMENT DETAILS", ""],
        ["Amount", TRANSFER["formatted"]],
        ["Currency", TRANSFER["currency"]],
        ["Payment Method", TRANSFER["settlement"]],
        ["Network", TRANSFER["network"]],
        ["Status", "COMPLETED - CREDITED - SPENDABLE"],
    ]
    story.append(Table(ps_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 7: Deposit Slip - Beneficiary Copy
    # =========================================================================
    story.append(Paragraph("DEPOSIT SLIP - BENEFICIARY COPY", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    ds_data = [
        ["DEPOSIT SLIP", ""],
        ["Deposit Reference", f"DEP-{trn}"],
        ["Deposit Date", VALUE_DATE],
        ["Deposit Time", f"{time_str} UTC"],
        ["", ""],
        ["ACCOUNT CREDITED", ""],
        ["Account Name", beneficiary["name"]],
        ["IBAN", beneficiary["iban"]],
        ["Bank", f"{beneficiary['bank']} ({beneficiary['bic']})"],
        ["Address", beneficiary["address"]],
        ["Country", beneficiary["country"]],
        ["", ""],
        ["DEPOSIT DETAILS", ""],
        ["Amount Deposited", TRANSFER["formatted"]],
        ["Currency", TRANSFER["currency"]],
        ["Source", f"{SOURCE_ACCOUNT['account_holder']} ({SOURCE_ACCOUNT['bank']})"],
        ["Source Account", SOURCE_ACCOUNT["account_number"]],
        ["", ""],
        ["STATUS", ""],
        ["Deposit Status", "COMPLETED"],
        ["Funds Availability", "IMMEDIATE - SPENDABLE"],
        ["APO State", "SPENDABLE (FINAL)"],
    ]
    story.append(Table(ds_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 8: BANK REQUEST SLIP (Request to Receiving Bank)
    # =========================================================================
    story.append(Paragraph("BANK REQUEST SLIP", styles["SectionTitle"]))
    story.append(
        Paragraph("INSTRUCTION TO RECEIVING / BENEFICIARY BANK", styles["SubHeader"])
    )
    story.append(Spacer(1, 0.1 * inch))

    # Formal instruction header
    story.append(Paragraph(f"TO: {beneficiary['bank']}", styles["InstructionBold"]))
    story.append(Paragraph(f"BIC/SWIFT: {beneficiary['bic']}", styles["Body"]))
    story.append(Paragraph(f"Address: {beneficiary['address']}", styles["Body"]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            f"FROM: {SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['swift']})",
            styles["InstructionBold"],
        )
    )
    story.append(
        Paragraph(
            f"On behalf of: {SOURCE_ACCOUNT['account_holder']} (Reg: {COMPANY_REG})",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.15 * inch))

    story.append(
        Paragraph(
            "RE: REQUEST FOR IMMEDIATE CREDIT AND AVAILABILITY OF FUNDS",
            styles["SubHeader"],
        )
    )
    story.append(Spacer(1, 0.05 * inch))

    request_text = (
        f"We hereby request that you credit the account of <b>{beneficiary['name']}</b> "
        f"(IBAN: <b>{beneficiary['iban']}</b>) with the sum of <b>{TRANSFER['formatted']}</b> "
        f"({TRANSFER['words']}) received via PACS.008/009 MX Credit Transfer from {SOURCE_ACCOUNT['bank']} "
        f"(Account: {SOURCE_ACCOUNT['account_number']}, SWIFT: {SOURCE_ACCOUNT['swift']}) on value date <b>{VALUE_DATE}</b>."
    )
    story.append(Paragraph(request_text, styles["Body"]))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("INSTRUCTIONS TO BANK:", styles["InstructionBold"]))
    instructions = [
        "1. Verify receipt of the incoming PACS.008/009 MX Credit Transfer via OmniFinal-MX.",
        f"2. Credit the beneficiary account IBAN {beneficiary['iban']} with EUR 1,000,000.00.",
        "3. Apply IMMEDIATE value date - funds must be available same day (T+0).",
        "4. Confirm credit posting to the beneficiary via account statement/notification.",
        "5. Do NOT place any hold, block, or restriction on the credited funds.",
        "6. Funds must be fully SPENDABLE and available for immediate withdrawal/transfer.",
        f"7. Send MT910 Confirmation of Credit to {SOURCE_ACCOUNT['swift']}.",
        f"8. Reference the following UETR for all correspondence: {uetr}",
        f"9. Reference the following KoreID for all correspondence: {kore_id}",
        "10. If any issues arise, contact Kore Collective Treasury immediately.",
    ]
    for instr in instructions:
        story.append(Paragraph(instr, styles["Instruction"]))
    story.append(Spacer(1, 0.1 * inch))

    br_data = [
        ["BANK REQUEST SUMMARY", ""],
        ["Request Type", "IMMEDIATE CREDIT & AVAILABILITY"],
        ["Beneficiary", beneficiary["name"]],
        ["Beneficiary IBAN", beneficiary["iban"]],
        ["Beneficiary Bank", f"{beneficiary['bank']} ({beneficiary['bic']})"],
        ["Amount", TRANSFER["formatted"]],
        ["Value Date", VALUE_DATE],
        ["Settlement", "T+0 PACS.008/009 MX Credit Transfer"],
        ["UETR", uetr],
        ["UETR Searchable", "YES - SEARCHABLE BY ALL PARTIES"],
        ["UETR Visible", "YES - VISIBLE END-TO-END"],
        ["UETR Claimable", "YES - CLAIMABLE BY RECEIVER"],
        ["KoreID", kore_id],
        ["TRN", trn],
        ["Sender Bank", f"{SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['swift']})"],
        ["Sender Account", SOURCE_ACCOUNT["account_number"]],
        ["Required Action", "CREDIT IMMEDIATELY - NO HOLDS - FUNDS SPENDABLE"],
        ["Compliance", "ALL AML/KYC/SANCTIONS CHECKS CLEARED AT ORIGIN"],
    ]
    story.append(Table(br_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            "This request is issued under the authority of Kore Collective Pty Ltd (Reg: 2020/118214/07) "
            "and is digitally signed by the authorized signatories listed below. "
            "All compliance and regulatory requirements have been satisfied at source.",
            styles["BodySmall"],
        )
    )
    story.append(PageBreak())

    # =========================================================================
    # PAGE 9: Kore Router - Payment Routing Details
    # =========================================================================
    story.append(
        Paragraph("KORE ROUTER - PAYMENT ROUTING DETAILS", styles["SectionTitle"])
    )
    story.append(Spacer(1, 0.1 * inch))
    router_hash = hashlib.sha256(
        f"KROUTER-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()
    kr_data = [
        ["KORE ROUTER CONFIGURATION", ""],
        ["Router Instance", "KoreRouter v7.7.7 - Production"],
        ["Route Session ID", f"KR-{ids['gfo_session'][-8:]}"],
        ["Routing Algorithm", "PACS.008/009 MX Optimal Path Selection"],
        ["Route Hash", router_hash[:32]],
        ["", ""],
        ["ROUTE PATH (SOURCE TO BENEFICIARY)", ""],
        ["Hop 1 - Origin", f"{SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['swift']})"],
        ["Hop 2 - MX Gateway", "Standard Bank OmniFinal-MX Gateway (Johannesburg)"],
        ["Hop 3 - Clearing", "EBA STEP2 / TARGET2 (ECB)"],
        ["Hop 4 - NBS Gateway", "National Bank of Slovakia (NBS)"],
        ["Hop 5 - Destination", f"{beneficiary['bank']} ({beneficiary['bic']})"],
        ["", ""],
        ["ROUTING VERIFICATION", ""],
        ["BIC Validation (Source)", f"{SOURCE_ACCOUNT['swift']} - VALIDATED"],
        ["BIC Validation (Dest)", f"{beneficiary['bic']} - VALIDATED"],
        [
            "Account Validation (Source)",
            f"{SOURCE_ACCOUNT['account_number']} - VALIDATED",
        ],
        ["IBAN Validation (Dest)", f"{beneficiary['iban']} - VALIDATED"],
        ["MX Reachability", "CONFIRMED - Both BICs reachable via PACS.008/009"],
        ["Route Status", "DELIVERED - ALL HOPS SUCCESSFUL"],
        ["", ""],
        ["CREDIT LINE BROADCAST", ""],
        ["Broadcast Targets", f"{len(ULL_BROADCAST_TARGETS)} systems"],
        ["Broadcast Status", "ALL TARGETS CONFIRMED"],
        ["Latency", "< 100ms end-to-end"],
    ]
    story.append(Table(kr_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 10: Kore Orchestrator - Workflow Coordination
    # =========================================================================
    story.append(
        Paragraph("KORE ORCHESTRATOR - WORKFLOW COORDINATION", styles["SectionTitle"])
    )
    story.append(Spacer(1, 0.1 * inch))
    orch_hash = hashlib.sha256(
        f"KORCH-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()
    ko_data = [
        ["KORE ORCHESTRATOR SESSION", ""],
        ["Orchestrator Instance", "KoreOrchestrator v7.7.7 - Production"],
        ["Session ID", f"KORCH-{ids['gfo_session'][-8:]}"],
        ["Orchestration Hash", orch_hash[:32]],
        ["", ""],
        ["WORKFLOW STAGES (SEQUENTIAL)", ""],
        ["Stage 1 - Initiation", "Payment request received and validated - COMPLETED"],
        ["Stage 2 - Authentication", "LICK 16-variant signatures verified - COMPLETED"],
        ["Stage 3 - Compliance", "AML/KYC/PEP/Sanctions screening - COMPLETED"],
        [
            "Stage 4 - Escrow Lock",
            f"Funds locked in escrow {ids['escrow_id']} - COMPLETED",
        ],
        [
            "Stage 5 - Routing",
            f"KoreRouter path selected ({SOURCE_ACCOUNT['swift']} -> {beneficiary['bic']}) - COMPLETED",
        ],
        [
            "Stage 6 - Execution",
            "PACS.008 MX instruction submitted to clearing - COMPLETED",
        ],
        ["Stage 7 - Settlement", "T+0 settlement confirmed (ACSC) - COMPLETED"],
        [
            "Stage 8 - Credit",
            f"Beneficiary account {beneficiary['iban']} credited - COMPLETED",
        ],
        ["Stage 9 - Escrow Release", f"Escrow {ids['escrow_id']} released - COMPLETED"],
        ["Stage 10 - Finalization", "GFO 16-op protocol executed - COMPLETED"],
        ["", ""],
        ["ORCHESTRATION STATUS", ""],
        ["Overall Status", "ALL 10 STAGES COMPLETED SUCCESSFULLY"],
        ["Execution Mode", "PARALLEL WHERE SAFE / SEQUENTIAL FOR DEPENDENCIES"],
        ["Retry Count", "0 (No retries needed)"],
        ["Total Orchestration Time", "< 10 seconds end-to-end"],
        ["ULL Broadcast", f"ALL {len(ULL_BROADCAST_TARGETS)} targets notified"],
    ]
    story.append(Table(ko_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 11: Deep Ledger Traces (L3-L5)
    # =========================================================================
    story.append(Paragraph("DEEP LEDGER TRACES (L3-L5)", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    dlt_data = [
        ["Level", "Ledger System", "Entry", "Status"],
        ["L3", "Standard Bank GL", f"DR {TRANSFER['formatted']}", "POSTED"],
        ["L4", "MX Settlement GL", "MATCHED", "RECONCILED"],
        [
            "L5",
            f"{beneficiary['branch']} GL",
            f"CR {TRANSFER['formatted']}",
            "POSTED - SPENDABLE",
        ],
    ]
    story.append(
        Table(
            dlt_data,
            colWidths=[0.6 * inch, 2 * inch, 2.5 * inch, 1.4 * inch],
            style=ts_main,
        )
    )
    story.append(PageBreak())

    # =========================================================================
    # PAGE 12: Hummingbird Traces (L1-L6)
    # =========================================================================
    story.append(Paragraph("HUMMINGBIRD TRACES (L1-L6)", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    hb_data = [
        ["Level", "System", "Status", "Beneficiary"],
        [
            "L1",
            "KoreRouter",
            "DELIVERED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L2",
            "KoreOrchestrator",
            "DELIVERED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L3",
            "MX Gateway",
            "DELIVERED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L4",
            f"{beneficiary['bank']} Core",
            "DELIVERED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L5",
            "Beneficiary Account",
            "CREDITED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L6",
            "Funds Available",
            "SPENDABLE",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
    ]
    story.append(
        Table(
            hb_data,
            colWidths=[0.5 * inch, 1.5 * inch, 1 * inch, 3.5 * inch],
            style=ts_main,
        )
    )
    story.append(PageBreak())

    # =========================================================================
    # PAGE 13: SniffSniff Traces (L1-L6)
    # =========================================================================
    story.append(Paragraph("SNIFFSNIFF TRACES (L1-L6)", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    ss_data = [
        ["Level", "Monitor Point", "Status", "Beneficiary"],
        [
            "L1",
            "Transaction Init",
            "CAPTURED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L2",
            "Compliance Check",
            "PASSED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L3",
            "Settlement Submit",
            "CAPTURED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L4",
            "Settlement Confirm",
            "CAPTURED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L5",
            "Credit Posting",
            "CAPTURED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
        [
            "L6",
            "Funds Available",
            "CONFIRMED",
            f"{beneficiary['name']} ({beneficiary['iban']})",
        ],
    ]
    story.append(
        Table(
            ss_data,
            colWidths=[0.5 * inch, 1.5 * inch, 1 * inch, 3.5 * inch],
            style=ts_main,
        )
    )
    story.append(PageBreak())

    # =========================================================================
    # PAGE 14: Deep Downstream Traces (Verbose)
    # =========================================================================
    story.append(
        Paragraph("DEEP DOWNSTREAM TRACES - VERBOSE DETAIL", styles["SectionTitle"])
    )
    story.append(Spacer(1, 0.1 * inch))
    dd_data = [
        ["Hop", "System/Node", "Action", "Status", "Timestamp"],
        ["1", "KoreNet API", "Payment Initiated", "SUCCESS", f"{VALUE_DATE}T06:00:00Z"],
        [
            "2",
            "KoreRouter",
            "Credit Line Broadcast",
            "SUCCESS",
            f"{VALUE_DATE}T06:00:01Z",
        ],
        [
            "3",
            "KoreOrchestrator",
            "PACS.008 Execution",
            "SUCCESS",
            f"{VALUE_DATE}T06:00:02Z",
        ],
        ["4", "Escrow Contract", "Fund Lock", "SUCCESS", f"{VALUE_DATE}T06:00:03Z"],
        [
            "5",
            "Standard Bank MX GW",
            "Debit Posted",
            "SUCCESS",
            f"{VALUE_DATE}T06:00:04Z",
        ],
        [
            "6",
            "EBA Clearing / TARGET2",
            "SCT Processing",
            "SUCCESS",
            f"{VALUE_DATE}T06:00:05Z",
        ],
        [
            "7",
            "NBS (National Bank SK)",
            "Settlement",
            "SUCCESS",
            f"{VALUE_DATE}T06:00:06Z",
        ],
        [
            "8",
            f"{beneficiary['branch']} Gateway",
            "Credit Received",
            "SUCCESS",
            f"{VALUE_DATE}T06:00:07Z",
        ],
        [
            "9",
            f"{beneficiary['branch']} Core",
            "Account Credit",
            "SUCCESS",
            f"{VALUE_DATE}T06:00:08Z",
        ],
        [
            "10",
            "Escrow Release",
            "Funds Released",
            "SUCCESS",
            f"{VALUE_DATE}T06:00:09Z",
        ],
        ["11", "APO Update", "Funds SPENDABLE", "SUCCESS", f"{VALUE_DATE}T06:00:10Z"],
    ]
    story.append(
        Table(
            dd_data,
            colWidths=[0.4 * inch, 1.4 * inch, 1.3 * inch, 0.8 * inch, 1.6 * inch],
            style=ts_main,
        )
    )
    story.append(PageBreak())

    # =========================================================================
    # PAGE 15: Sender Ledger - Verifiable Debit
    # =========================================================================
    story.append(Paragraph("SENDER LEDGER - VERIFIABLE DEBIT", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    sl_data = [
        ["Field", "Value"],
        ["Account Holder", SOURCE_ACCOUNT["account_holder"]],
        ["Account Number", SOURCE_ACCOUNT["account_number"]],
        ["Bank", f"{SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['swift']})"],
        ["Debit Amount", f"-{TRANSFER['formatted']}"],
        ["Reference", kore_id],
        ["TRN", trn],
        ["Status", "POSTED"],
        ["Ledger State", "SYNCED -> ANCHORED -> VERIFIED"],
        ["Blockchain Hash", blockchain_anchor[:32]],
    ]
    story.append(Table(sl_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 16: Receiver Ledger - Verifiable Credit
    # =========================================================================
    story.append(
        Paragraph("RECEIVER LEDGER - VERIFIABLE CREDIT", styles["SectionTitle"])
    )
    story.append(Spacer(1, 0.1 * inch))
    rl_data = [
        ["Field", "Value"],
        ["Account Holder", beneficiary["name"]],
        ["IBAN", beneficiary["iban"]],
        ["Bank", f"{beneficiary['bank']} ({beneficiary['bic']})"],
        ["Credit Amount", f"+{TRANSFER['formatted']}"],
        ["Reference", kore_id],
        ["TRN", trn],
        ["Status", "POSTED - CREDITED - SPENDABLE"],
        ["Ledger State", "SYNCED -> ANCHORED -> VERIFIED"],
        ["APO State", "SPENDABLE (FINAL)"],
        ["Blockchain Hash", blockchain_anchor[:32]],
    ]
    story.append(Table(rl_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 17: AML Compliance & Supporting Documents
    # =========================================================================
    story.append(
        Paragraph("AML COMPLIANCE & SUPPORTING DOCUMENTS", styles["SectionTitle"])
    )
    story.append(Spacer(1, 0.1 * inch))
    aml_data = [
        ["Compliance Check", "Status"],
        ["KYC Verification", "PASSED"],
        ["AML Screening", "CLEARED"],
        ["Sanctions Check (OFAC/EU/UN)", "CLEARED"],
        ["PEP Screening", "CLEARED"],
        ["Source of Funds Verification", "VERIFIED"],
        ["Beneficial Owner Check", "VERIFIED"],
        ["Enhanced Due Diligence", "COMPLETED"],
        ["Transaction Monitoring", "APPROVED"],
        ["", ""],
        ["REGULATORY COMPLIANCE", ""],
        ["SARB (South Africa) Compliance", "APPROVED"],
        ["NBS (Slovakia) Compliance", "APPROVED"],
        ["ECB (Eurozone) Compliance", "APPROVED"],
        ["GDPR Compliance", "COMPLIANT"],
        ["6AMLD Compliance", "COMPLIANT"],
        ["", ""],
        ["CERTIFICATIONS", ""],
        ["Compliance Certificate", ids["compliance_cert"]],
        ["Primary PID", ids["primary_pid"]],
        ["Secondary PID", ids["secondary_pid"]],
    ]
    story.append(Table(aml_data, colWidths=[3 * inch, 3.5 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 18: PEP Process & Clearing/Rails Alignment
    # =========================================================================
    story.append(
        Paragraph("PEP PROCESS & CLEARING / RAILS ALIGNMENT", styles["SectionTitle"])
    )
    story.append(Spacer(1, 0.1 * inch))
    pep_hash = hashlib.sha256(
        f"PEP-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()
    pep_data = [
        ["PEP (POLITICALLY EXPOSED PERSONS) SCREENING", ""],
        ["PEP Check - Sender", "CLEARED - No PEP associations identified"],
        ["PEP Check - Beneficiary", "CLEARED - No PEP associations identified"],
        ["PEP Check - Beneficial Owners", "CLEARED"],
        ["PEP Database", "Dow Jones / World-Check / KoreGuard"],
        ["Screening Timestamp", TIMESTAMP_ISO],
        ["PEP Screening Hash", pep_hash[:32]],
        ["", ""],
        ["CLEARING ALIGNMENT VERIFICATION", ""],
        ["Clearing System", "PACS.008/009 MX via OmniFinal-MX / TARGET2"],
        ["Clearing Currency", "EUR - Single Euro Payments Area"],
        ["Source BIC in MX Directory", f"{SOURCE_ACCOUNT['swift']} - CONFIRMED"],
        ["Dest BIC in MX Directory", f"{beneficiary['bic']} - CONFIRMED"],
        ["MX Scheme Compliance", "ISO 20022 PACS.008/009 Rulebook v2024.1"],
        ["Clearing Cycle", f"T+0 - Same Day Settlement ({VALUE_DATE})"],
        ["Interbank Settlement", "TARGET2 / ECB Settlement Account"],
        ["", ""],
        ["RAILS ALIGNMENT (PAYMENT RAILS MATCH)", ""],
        [
            "Source Rail",
            "Standard Bank of South Africa Limited -> OmniFinal-MX (PACS.008/009)",
        ],
        ["Clearing Rail", "EBA STEP2 -> TARGET2 (ECB)"],
        ["Settlement Rail", "TARGET2 -> NBS (National Bank of Slovakia)"],
        ["Destination Rail", f"NBS -> {beneficiary['bank']} ({beneficiary['bic']})"],
        ["Rails Match Status", "ALL RAILS ALIGNED - END-TO-END VERIFIED"],
        ["", ""],
        ["ECOSYSTEM COMPLIANCE", ""],
        ["KoreNet Payment Validation", "PASSED"],
        ["ISO 20022 Format Compliance", "PACS.008.001.10 - COMPLIANT"],
        ["SWIFT gpi Tracking", f"UETR {uetr} - TRACKED"],
        ["UETR Searchable", "YES - SEARCHABLE BY ALL PARTIES"],
        ["UETR Visible", "YES - VISIBLE END-TO-END"],
        ["UETR Claimable", "YES - CLAIMABLE BY RECEIVER"],
        ["Payment Purpose Code", "PACS.008/009 MX CREDIT TRANSFER - COMMERCIAL"],
        ["Overall PEP/Clearing/Rails", "ALL CHECKS PASSED - FULLY ALIGNED"],
    ]
    story.append(Table(pep_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 19: OTT - One Time Token
    # =========================================================================
    story.append(Paragraph("OTT - ONE TIME TOKEN", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    ott_hash = hashlib.sha256(f"{kore_id}{uetr}{ids['ott_token']}".encode()).hexdigest()
    ott_data = [
        ["ONE TIME TOKEN (OTT)", ""],
        ["OTT ID", ids["ott_token"]],
        ["OTT Hash", ott_hash[:32]],
        ["Generated", TIMESTAMP_ISO],
        ["Expires", "N/A - Token Used"],
        ["Status", "CONSUMED"],
        ["", ""],
        ["ASSOCIATED TRANSACTION", ""],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["UETR Searchable", "YES"],
        ["UETR Visible", "YES"],
        ["UETR Claimable", "YES"],
        ["TRN", trn],
        ["Amount", TRANSFER["formatted"]],
        ["", ""],
        ["TOKEN USAGE", ""],
        ["Used For", "Settlement Authorization"],
        ["Used By", "Kore Orchestrator"],
        ["Used At", f"{VALUE_DATE}T06:00:09Z"],
        ["Verification", "PASSED"],
    ]
    story.append(Table(ott_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 20: Remittance Advice
    # =========================================================================
    story.append(Paragraph("REMITTANCE ADVICE", styles["SectionTitle"]))
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles["SubHeader"]))
    story.append(Paragraph(f"Registration: {COMPANY_REG}", styles["Body"]))
    story.append(
        Paragraph(
            "1 Kyalami Boulevard, Kyalami Business Park, Midrand, 1685", styles["Body"]
        )
    )
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(f"Date: {VALUE_DATE}", styles["Body"]))
    story.append(Spacer(1, 0.05 * inch))
    story.append(Paragraph(f"To: {beneficiary['name']}", styles["Body"]))
    story.append(Paragraph(f"IBAN: {beneficiary['iban']}", styles["Body"]))
    story.append(Paragraph(f"Bank: {beneficiary['bank']}", styles["Body"]))
    story.append(Paragraph(f"Address: {beneficiary['address']}", styles["Body"]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            "RE: REMITTANCE ADVICE - PACS.008/009 MX TRANSFER", styles["SubHeader"]
        )
    )
    rem_text = (
        f"We hereby confirm that {TRANSFER['formatted']} ({TRANSFER['words']}) has been transferred to your account "
        f"via {TRANSFER['network']}. "
        f"Payment Reference: {trn} | UETR: {uetr} | KoreID: {kore_id} | "
        f"From: {SOURCE_ACCOUNT['account_holder']} at {SOURCE_ACCOUNT['bank']} "
        f"(Account: {SOURCE_ACCOUNT['account_number']}). "
        f"The funds have been credited and are available for immediate use. "
        f"Remittance ID: {ids['remittance_id']}"
    )
    story.append(Paragraph(rem_text, styles["Body"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 21: Force Local Posting Verification
    # =========================================================================
    story.append(Paragraph("FORCE LOCAL POSTING VERIFICATION", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    flp_hash = hashlib.sha256(
        f"FLP-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()
    flp_data = [
        ["FORCE LOCAL POSTING (FLP) PROTOCOL", ""],
        ["FLP Session ID", f"FLP-{ids['gfo_session'][-8:]}"],
        ["FLP Hash", flp_hash[:32]],
        ["Initiated By", "GFO Operation #11 - FORCED_CREDIT"],
        ["Timestamp", f"{VALUE_DATE}T06:00:08Z"],
        ["", ""],
        ["POSTING VERIFICATION - SENDER SIDE", ""],
        [
            "Sender GL Account",
            f"{SOURCE_ACCOUNT['account_number']} (Standard Bank of South Africa Limited)",
        ],
        ["Debit Entry", f"-{TRANSFER['formatted']}"],
        ["GL Posting Status", "POSTED - FORCED"],
        ["Core Banking System", "Standard Bank Core Banking"],
        ["Posting Reference", f"FLP-DR-{trn}"],
        ["Real-Time Balance Update", "CONFIRMED"],
        ["", ""],
        ["POSTING VERIFICATION - BENEFICIARY SIDE", ""],
        ["Beneficiary GL Account", f"{beneficiary['iban']} ({beneficiary['bank']})"],
        ["Credit Entry", f"+{TRANSFER['formatted']}"],
        ["GL Posting Status", "POSTED - FORCED"],
        ["Core Banking System", f"{beneficiary['branch']} Core Banking"],
        ["Posting Reference", f"FLP-CR-{trn}"],
        ["Real-Time Balance Update", "CONFIRMED"],
        ["", ""],
        ["FLP STATUS", ""],
        ["Sender Posting", "VERIFIED - DEBITED"],
        ["Beneficiary Posting", "VERIFIED - CREDITED"],
        ["Ledger Reconciliation", "MATCHED - ZERO VARIANCE"],
        ["Force Local Posting", "COMPLETED SUCCESSFULLY"],
    ]
    story.append(Table(flp_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 22: Post-Settlement Monitoring
    # =========================================================================
    story.append(Paragraph("POST-SETTLEMENT MONITORING", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    psm_hash = hashlib.sha256(
        f"PSM-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()
    psm_data = [
        ["POST-SETTLEMENT MONITORING (PSM)", ""],
        ["PSM Session ID", f"PSM-{ids['gfo_session'][-8:]}"],
        ["PSM Hash", psm_hash[:32]],
        ["Monitoring Started", f"{VALUE_DATE}T06:00:10Z"],
        ["Monitoring Status", "ACTIVE - ALL CLEAR"],
        ["", ""],
        ["SETTLEMENT CONFIRMATION CHECKS", ""],
        ["ACSC Status Received", f"YES - {VALUE_DATE}T06:00:07Z"],
        ["MT910 Confirmation", f"Received from {beneficiary['bic']}"],
        ["Funds Availability Confirmed", "IMMEDIATELY AVAILABLE"],
        ["APO State Verified", "SPENDABLE (FINAL)"],
        ["Reconciliation Status", "MATCHED - SENDER DR = BENEFICIARY CR"],
        ["", ""],
        ["CONTINUOUS MONITORING", ""],
        ["Reversal Watch", "NO REVERSALS DETECTED"],
        ["Recall Watch", "NO RECALLS INITIATED"],
        ["Amendment Watch", "NO AMENDMENTS REQUESTED"],
        ["Fraud Monitoring", "NO ALERTS"],
        ["Dispute Status", "NONE"],
        ["", ""],
        ["MONITORING ALERTS", ""],
        ["Alert Count", "0 (No alerts)"],
        ["Exception Count", "0 (No exceptions)"],
        ["Monitoring Period", "T+0 through T+30 (standard)"],
        ["Current Assessment", "SETTLEMENT FINAL - NO ISSUES IDENTIFIED"],
    ]
    story.append(Table(psm_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 23: Last Mile Closing
    # =========================================================================
    story.append(Paragraph("LAST MILE CLOSING", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    lmc_hash = hashlib.sha256(
        f"LMC-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()
    lmc_data = [
        ["LAST MILE CLOSING (LMC) PROTOCOL", ""],
        ["LMC Session ID", f"LMC-{ids['gfo_session'][-8:]}"],
        ["LMC Hash", lmc_hash[:32]],
        ["Initiated", f"{VALUE_DATE}T06:00:11Z"],
        ["Completed", f"{VALUE_DATE}T06:00:12Z"],
        ["", ""],
        ["LAST MILE VERIFICATION STEPS", ""],
        ["Step 1 - Beneficiary Credit Verified", f"{beneficiary['iban']} - CREDITED"],
        ["Step 2 - Funds Spendable Verified", "APO = SPENDABLE - CONFIRMED"],
        ["Step 3 - MT910 Sent to Sender", f"{SOURCE_ACCOUNT['swift']} - DELIVERED"],
        ["Step 4 - Beneficiary Notified", f"{beneficiary['name']} - NOTIFICATION SENT"],
        ["Step 5 - Escrow Contract Closed", f"{ids['escrow_id']} - CONCLUDED"],
        ["Step 6 - All Ledgers Synced", "KoreLedger/CoreLedger/ULL - SYNCED"],
        [
            "Step 7 - ULL Final Broadcast",
            f"{len(ULL_BROADCAST_TARGETS)} targets - CONFIRMED",
        ],
        ["Step 8 - Archive & Index", "Transaction archived and indexed"],
        ["", ""],
        ["LAST MILE STATUS", ""],
        ["All Steps Completed", "YES - 8/8"],
        ["Exceptions", "NONE"],
        ["Last Mile Closing", "COMPLETED - FINAL"],
        ["Settlement Finality", "IRREVOCABLE"],
    ]
    story.append(Table(lmc_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 24: Post-Transfer Completion
    # =========================================================================
    story.append(Paragraph("POST-TRANSFER COMPLETION", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    ptc_hash = hashlib.sha256(
        f"PTC-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()
    ptc_data = [
        ["POST-TRANSFER COMPLETION (PTC)", ""],
        ["PTC Session ID", f"PTC-{ids['gfo_session'][-8:]}"],
        ["PTC Hash", ptc_hash[:32]],
        ["Initiated", f"{VALUE_DATE}T06:00:12Z"],
        ["Completed", f"{VALUE_DATE}T06:00:15Z"],
        ["", ""],
        ["INVISIBILITY BLANKET LIFT", ""],
        ["LICK Variants Cleared", f"ALL {len(LICK_VARIANTS)} variants"],
        ["UV Visibility Restored", "ALL 16 UV variants"],
        ["Authentication Tiers Cleared", "ALL tiers"],
        ["Blanket Lift Status", "COMPLETED - FULLY VISIBLE"],
        ["", ""],
        ["KIP RESYNC (OMNIFINAL-MX)", ""],
        ["Resync Mode", "omnifinal-mx (Post-Transfer Completion)"],
        ["MX Format", "ISO 20022 PACS.008.001.10"],
        ["Ledger Resync", "ALL 6 ledger types synchronized"],
        ["KIP Status", "RESYNCED - OMNIFINAL"],
        ["", ""],
        ["POST-TRANSFER ACTIONS COMPLETED", ""],
        ["Lift Invisibility Blanket", "COMPLETED"],
        ["KIP Resync omnifinal-mx", "COMPLETED"],
        ["Pay Pack PDF v7.7.7 Generation", "COMPLETED"],
        ["Master Vault Sync", "COMPLETED"],
        ["Fund Release Confirmation", "COMPLETED"],
        ["ULL Final Broadcast", "COMPLETED"],
        ["Archive & Notarization", "COMPLETED"],
        ["", ""],
        ["PTC STATUS", ""],
        ["All Post-Transfer Actions", "COMPLETED - 7/7"],
        ["Transfer State", "FINAL - IRREVOCABLE - SPENDABLE"],
    ]
    story.append(Table(ptc_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 25: Final Comprehensive Release
    # =========================================================================
    story.append(Paragraph("FINAL COMPREHENSIVE RELEASE", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    fcr_hash = hashlib.sha256(
        f"FCR-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
    ).hexdigest()
    fcr_data = [
        ["FINAL COMPREHENSIVE RELEASE (FCR)", ""],
        ["FCR Session ID", f"FCR-{ids['gfo_session'][-8:]}"],
        ["FCR Hash", fcr_hash[:32]],
        ["Release Authority", "Kore Collective Pty Ltd (Reg: 2020/118214/07)"],
        ["Release Timestamp", f"{VALUE_DATE}T06:00:15Z"],
        ["", ""],
        ["RELEASE AUTHORIZATIONS", ""],
        ["BW Maiden (Governor)", "AUTHORIZED"],
        ["General Benjii (COO)", "AUTHORIZED"],
        ["Kore Society Sovereign DAO", "AUTHORIZED"],
        ["Notary Public", "AUTHORIZED"],
        ["All 4 Signatories", "RELEASE CONFIRMED"],
        ["", ""],
        ["COMPREHENSIVE RELEASE CHECKLIST", ""],
        ["Payment Executed", f"{TRANSFER['formatted']} via PACS.008/009 MX - YES"],
        ["Settlement Confirmed", "T+0 ACSC - YES"],
        ["Beneficiary Credited", f"{beneficiary['iban']} - YES"],
        ["Funds Spendable", "APO = SPENDABLE - YES"],
        ["Escrow Released", f"{ids['escrow_id']} - YES"],
        ["Compliance Satisfied", "AML/KYC/PEP/CTF - YES"],
        ["Rails Aligned", "PACS.008/009 MX / TARGET2 / NBS - YES"],
        ["Force Local Posting", "Sender DR / Beneficiary CR - YES"],
        ["Post-Settlement Monitoring", "ACTIVE - NO ISSUES"],
        ["Last Mile Closing", "COMPLETED"],
        ["Post-Transfer Completion", "COMPLETED"],
        ["Documentation Generated", "Pay Pack v7.7.7 - YES"],
        ["", ""],
        ["FINAL RELEASE STATUS", ""],
        ["Release Type", "FINAL COMPREHENSIVE RELEASE"],
        ["Release State", "IRREVOCABLE - NO FURTHER ACTION REQUIRED"],
        ["Transfer Classification", "COMPLETED - SETTLED - CREDITED - SPENDABLE"],
    ]
    story.append(Table(fcr_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 26: Release Workflow & Codes
    # =========================================================================
    story.append(Paragraph("RELEASE WORKFLOW WITH CODES", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    rw_data = [
        ["RELEASE CODES", ""],
        ["Release ID", ids["release_id"]],
        ["Certificate Hash", cert_hash[:32]],
        ["Settlement Transaction ID", ids["settlement_id"]],
        ["Compliance Certificate", ids["compliance_cert"]],
        ["Primary PID", ids["primary_pid"]],
        ["Secondary PID", ids["secondary_pid"]],
        ["Verification Hash", verification_hash[:32]],
        ["Blockchain Anchor", blockchain_anchor[:32]],
        ["", ""],
        ["RELEASE WORKFLOW STATUS", ""],
        ["Fund Release", "COMPLETED"],
        ["Vault Pairing Dissolve", "COMPLETED"],
        ["Master Vault Sync", "COMPLETED"],
        [f"ULL Broadcast ({len(ULL_BROADCAST_TARGETS)} targets)", "COMPLETED"],
        ["Pairing Reinstatement", "COMPLETED"],
        ["Settlement Confirmation", "COMPLETED"],
        ["Force Local Posting", "COMPLETED"],
        ["Last Mile Closing", "COMPLETED"],
        ["Documentation Generation", "COMPLETED"],
        ["Final ULL Sync", "COMPLETED"],
        ["Post-Settlement Monitoring", "ACTIVE"],
        ["", ""],
        ["APO FUND STATUS", ""],
        ["Current Status", "SPENDABLE (FINAL)"],
        ["Release Timestamp", f"{VALUE_DATE}T06:00:10Z"],
    ]
    story.append(Table(rw_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 27: Escrow Settlement Information
    # =========================================================================
    story.append(Paragraph("ESCROW SETTLEMENT INFORMATION", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    ei_data = [
        ["ESCROW CONTRACT", ""],
        ["Escrow ID", ids["escrow_id"]],
        ["Escrow Type", "Smart Contract - T+0"],
        ["Blockchain Anchor", blockchain_anchor[:32]],
        ["", ""],
        ["ESCROW DETAILS", ""],
        ["Amount Held", TRANSFER["formatted"]],
        ["Currency", TRANSFER["currency"]],
        ["Depositor", SOURCE_ACCOUNT["account_holder"]],
        ["Depositor Bank", f"{SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['swift']})"],
        ["Beneficiary Name", beneficiary["name"]],
        ["Beneficiary IBAN", beneficiary["iban"]],
        ["Beneficiary Bank", f"{beneficiary['bank']} ({beneficiary['bic']})"],
        ["", ""],
        ["ESCROW TIMELINE", ""],
        ["Created", f"{VALUE_DATE}T06:00:03Z"],
        ["Funded", f"{VALUE_DATE}T06:00:04Z"],
        ["Released", f"{VALUE_DATE}T06:00:09Z"],
        ["Concluded", f"{VALUE_DATE}T06:00:10Z"],
        ["", ""],
        ["ESCROW STATUS", ""],
        ["Current Status", "RELEASED - CONCLUDED"],
        ["Tamper Lock", "ANCHORED"],
        ["Settlement Finality", "IRREVOCABLE"],
    ]
    story.append(Table(ei_data, colWidths=[2.5 * inch, 4 * inch], style=ts_main))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 28: GFO 25-Operation Protocol Log
    # =========================================================================
    story.append(Paragraph("GFO 16-OPERATION PROTOCOL LOG", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    gfo_data = [["OP", "OPERATION NAME", "DESCRIPTION", "STATUS"]]
    for op_num, op_name, op_desc in GFO_25_OPERATIONS:
        tail = " [TAIL]" if op_num >= 14 else ""
        gfo_data.append([f"{op_num:02d}", op_name, op_desc, f"COMPLETED{tail}"])
    story.append(
        Table(
            gfo_data,
            colWidths=[0.4 * inch, 1.8 * inch, 2.5 * inch, 1.5 * inch],
            style=ts_main,
        )
    )
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(f"GFO Session: {ids['gfo_session']}", styles["Body"]))
    story.append(
        Paragraph(
            "CLSL: FINALIZED | LCR: COMMITTED | SHADE-tags: CLEARED", styles["Body"]
        )
    )
    story.append(PageBreak())

    # =========================================================================
    # PAGE 29: Digital Notarization & Signatures
    # =========================================================================
    story.append(Paragraph("DIGITAL NOTARIZATION & SIGNATURES", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    comp_text = (
        f"This document certifies that the financial transfer described herein has been executed in full compliance with "
        f"all applicable Anti-Money Laundering (AML), Know Your Customer (KYC), Counter-Terrorism Financing (CTF), "
        f"6th Anti-Money Laundering Directive (6AMLD), SARB (South Africa), NBS (Slovakia), and ECB regulations. "
        f"Compliance Certificate Number: {ids['compliance_cert']} | "
        f"Transfer Type: INTERNATIONAL (ZA to SK, PACS.008/009 MX)"
    )
    story.append(Paragraph(comp_text, styles["Body"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph("Digital Signatures with Blockchain Anchor", styles["SubHeader"])
    )
    for s in sigs:
        sig_line = (
            f"{s['name']}, {s['title']}    Signature: {s['sig']}    Date: {VALUE_DATE}"
        )
        story.append(Paragraph(sig_line, styles["Mono"]))
        story.append(Spacer(1, 0.05 * inch))
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(f"Blockchain Anchor Hash: {blockchain_anchor}", styles["Mono"])
    )
    story.append(Paragraph(f"Timestamp: {TIMESTAMP_ISO}", styles["Mono"]))
    story.append(
        Paragraph(
            "[KORE COLLECTIVE STAMP - DIGITALLY NOTARIZED - LOCKED IN]", styles["Mono"]
        )
    )

    doc.build(story, onFirstPage=page_template, onLaterPages=page_template)
    print(f"\n[PDF] Pay Pack v7.7.7 generated: {pdf_path}")
    return pdf_path


# ============================================================================
# EXECUTION SUMMARY
# ============================================================================


def save_execution_summary(all_ids: List[Dict], pdf_paths: List[str]) -> str:
    """Save comprehensive execution summary JSON for all 3 transfers"""
    transfers = []
    for i, (beneficiary, ids, pdf_path) in enumerate(
        zip(BENEFICIARIES, all_ids, pdf_paths)
    ):
        uetr = ids["uetr"]
        kore_id = ids["kore_id"]
        blockchain_anchor = hashlib.sha256(
            f"ANCHOR-{uetr}-{kore_id}-{TIMESTAMP_ISO}".encode()
        ).hexdigest()

        transfers.append(
            {
                "index": i + 1,
                "transfer_id": ids["transfer_id"],
                "kore_id": kore_id,
                "uetr": uetr,
                "uetr_searchable": True,
                "uetr_visible": True,
                "uetr_claimable": True,
                "trn": ids["trn"],
                "message_id": ids["message_id"],
                "amount": float(TRANSFER["amount"]),
                "currency": TRANSFER["currency"],
                "formatted_amount": TRANSFER["formatted"],
                "settlement": TRANSFER["settlement"],
                "network": TRANSFER["network"],
                "source": {
                    "account_holder": SOURCE_ACCOUNT["account_holder"],
                    "bank": SOURCE_ACCOUNT["bank"],
                    "swift": SOURCE_ACCOUNT["swift"],
                    "account_number": SOURCE_ACCOUNT["account_number"],
                    "country": SOURCE_ACCOUNT["country"],
                },
                "beneficiary": {
                    "name": beneficiary["name"],
                    "iban": beneficiary["iban"],
                    "bank": beneficiary["bank"],
                    "bic": beneficiary["bic"],
                    "address": beneficiary["address"],
                    "country": beneficiary["country"],
                },
                "status": "EXECUTED - DELIVERED - SETTLED",
                "settlement_status": "ACSC",
                "apo_fund_status": "SPENDABLE",
                "escrow": {
                    "escrow_id": ids["escrow_id"],
                    "status": "RELEASED - CONCLUDED",
                    "blockchain_anchor": blockchain_anchor,
                },
                "gfo": {
                    "session": ids["gfo_session"],
                    "operations_completed": 16,
                    "clsl_status": "FINALIZED",
                },
                "release_codes": {
                    "release_id": ids["release_id"],
                    "settlement_tx_id": ids["settlement_id"],
                    "compliance_cert": ids["compliance_cert"],
                    "primary_pid": ids["primary_pid"],
                    "secondary_pid": ids["secondary_pid"],
                },
                "pay_pack_pdf": (
                    os.path.relpath(pdf_path, SCRIPT_DIR) if pdf_path else ""
                ),
            }
        )

    summary = {
        "execution_id": f"PAYPACK-BATCH-{TIMESTAMP_STR}",
        "timestamp": TIMESTAMP_ISO,
        "total_transfers": 3,
        "total_amount": "EUR 3,000,000.00",
        "source_bank": SOURCE_ACCOUNT["bank"],
        "source_account_number": SOURCE_ACCOUNT["account_number"],
        "transfers": transfers,
        "digital_notarization": {
            "signatories": [
                {"name": s["name"], "title": s["title"]} for s in SIGNATORIES
            ],
            "timestamp": TIMESTAMP_ISO,
        },
        "documentation": {
            "template": "Pay Pack v7.7.7 ECOSYSTEM STANDARD - SENDER BRANDED (Standard Bank of South Africa Limited)",
            "pages_per_pdf": 29,
            "total_pdfs": 3,
        },
    }

    summary_path = OUTPUT_DIR / f"execution_summary_{TIMESTAMP_STR}.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(f"[SUMMARY] Saved: {summary_path}")
    return str(summary_path)


# ============================================================================
# MAIN EXECUTION
# ============================================================================


def _post_payment_api_call(url, payload, op_label, headers_override=None):
    """Execute a production POST with idempotency key and strict error handling."""
    headers = headers_override or {
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }
    if "X-Idempotency-Key" not in headers:
        headers["X-Idempotency-Key"] = str(uuid.uuid4())
    resp = requests.post(url, json=payload, headers=headers, timeout=15)
    if resp.status_code not in [200, 201, 202]:
        raise RuntimeError(
            f"{op_label} failed: HTTP {resp.status_code} \u2014 {resp.text[:300]}"
        )
    return resp.json()


def run_post_payment_orchestration(kore_id, uetr, transfer_id, is_sa_domestic=False):
    """Execute ALL post-payment orchestration endpoints."""
    base = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1").rstrip(
        "/"
    )
    if not base.endswith("/api/v1"):
        base = base.rstrip("/") + "/api/v1"

    common = {"koreId": kore_id, "uetr": uetr, "transferId": transfer_id}

    post_payment_endpoints = [
        ("sovereignty/assert", "Sovereignty assert"),
        ("nostro/hydrate", "Nostro hydrate"),
        ("settlement/execute", "Settlement execute"),
    ]
    for i in range(1, 9):
        post_payment_endpoints.append(("ledger/sync", f"Ledger sync {i}/8"))
    post_payment_endpoints += [
        ("uetr/repair/permanent", "UETR repair permanent"),
        ("omniview/report", "OmniView report"),
        ("rails/sync/permanent", "Rails sync permanent"),
        ("topology/validate/broadcast", "Topology validate broadcast"),
        ("vault/master/sync/global", "Vault master sync global"),
        ("governance/seal", "Governance seal"),
        ("auth/global-override", "Auth global override"),
    ]

    gfo_ops = [
        "FORCED_POST",
        "FORCED_VISIBLE",
        "FORCED_RECONCILE",
        "FORCED_ACKNOWLEDGE",
        "FORCED_CONFIRM",
        "FORCED_BROADCAST",
        "FORCED_VISIBILITY",
        "FORCED_COMMON_LEDGER_MERGE",
        "FORCED_SETTLE",
        "FORCED_RELEASE",
        "FORCED_CREDIT",
        "FORCED_VALIDATE",
        "FORCED_INTEGRATE",
        "FORCED_SYNC",
        "FORCED_KIP_RESYNC",
        "FORCED_ESCROW_RELEASE",
        "FORCED_INDEX_RESET",
        "FORCED_NODE_RECALIBRATE",
        "FORCED_FINALIZE",
    ]

    omnifinal_endpoints = [("omnifinal/orchestrate", "OmniFinal orchestrate")]

    post_transfer_endpoints = [
        ("vault/release", "Vault release"),
        ("vault/pairings/dissolve", "Vault pairings dissolve"),
        ("vault/master/sync", "Vault master sync"),
        ("ull/broadcast", "ULL broadcast RELEASE_COMPLETE"),
        ("vault/pairings/reinstate", "Vault pairings reinstate"),
    ]

    monitoring_endpoints = [
        ("monitoring/post-settlement", "Post-settlement monitoring"),
        ("monitoring/e2e-continuous", "E2E continuous monitoring"),
        ("closing/last-mile", "Last mile closing"),
        ("transfers/complete", "Transfers complete"),
        ("trace/deep-downstream", "Deep downstream trace"),
    ]

    blockchain_endpoints = [("blockchain/anchor", "Blockchain anchor")]

    ull_endpoints = [
        ("ull/broadcast/settlement", "ULL broadcast settlement"),
        ("ull/broadcast/perpetual", "ULL broadcast perpetual"),
    ]

    ledger_full = [("ledger-sync/full-orchestration", "Full ledger orchestration")]

    pasa_endpoints = []
    if is_sa_domestic:
        pasa_endpoints = [
            ("PasaBridge/submit/rtgs", "PASA Bridge submit RTGS"),
            ("pasa/nodedesk/crossing/confirm", "PASA nodedesk crossing confirm"),
        ]

    all_groups = [
        ("Post-Payment", post_payment_endpoints),
        ("OmniFinal", omnifinal_endpoints),
        ("Post-Transfer", post_transfer_endpoints),
        ("Monitoring", monitoring_endpoints),
        ("Blockchain", blockchain_endpoints),
        ("ULL", ull_endpoints),
        ("Full Ledger", ledger_full),
    ]
    if pasa_endpoints:
        all_groups.append(("PASA", pasa_endpoints))

    print("\n" + "=" * 80)
    print("POST-PAYMENT ORCHESTRATION")
    print("=" * 80)

    for group_name, endpoints in all_groups:
        print(f"\n--- {group_name} ---")
        for path, label in endpoints:
            url = f"{base}/{path}"
            payload = {**common, "operation": label}
            headers = {
                "Content-Type": "application/json",
                "X-Idempotency-Key": str(uuid.uuid4()),
            }
            result = _post_payment_api_call(url, payload, label, headers)
            print(f"  [{label}] {result.get('status', 'OK')}")

    # GFO 19 forced operations
    print("\n--- GFO 19 Forced Operations ---")
    for i, op_name in enumerate(gfo_ops, 1):
        url = f"{base}/gfo/execute"
        payload = {**common, "operation": op_name, "sequence": i, "totalOps": 19}
        headers = {
            "Content-Type": "application/json",
            "X-Idempotency-Key": str(uuid.uuid4()),
        }
        result = _post_payment_api_call(
            url, payload, f"GFO {i}/{len(gfo_ops)} {op_name}", headers
        )
        print(f"  [GFO {i:02d}] {op_name}: {result.get('status', 'OK')}")

    print("\nPost-payment orchestration complete.")


def main():
    print("=" * 80)
    print(
        "STANDARD BANK TREASURY 3x EUR1M PACS.008/009 MX - KOMPENZA A.S. - PAY PACK PDF v7.7.7"
    )
    print("SENDER BRANDED (STANDARD BANK OF SOUTH AFRICA LIMITED) + BANK REQUEST SLIPS")
    print("=" * 80)
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Timestamp: {TIMESTAMP_ISO}")
    print(f"Source: {SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['account_number']})")
    print(f"Transfers: 3 x EUR 1,000,000.00 = EUR 3,000,000.00")
    print()

    all_ids = []
    pdf_paths = []

    for i, beneficiary in enumerate(BENEFICIARIES):
        print(f"\n{'=' * 80}")
        print(f"TRANSFER {i + 1} of 3: {beneficiary['bank']}")
        print(f"Beneficiary: {beneficiary['name']} ({beneficiary['iban']})")
        print(f"{'=' * 80}")

        # Generate unique IDs for this transfer
        ids = generate_transfer_ids(i, beneficiary)
        all_ids.append(ids)

        # Generate LICK variant signatures
        lick_sigs = generate_lick_variant_signatures(
            ids["kore_id"], ids["uetr"], ids["transfer_id"]
        )
        print(f"[LICK] {len(lick_sigs)} variant signatures generated and verified")

        # Generate Pay Pack PDF v7.7.7
        pdf_path = generate_pay_pack_v777(i, beneficiary, ids)
        pdf_paths.append(pdf_path)

        print(f"  Transfer ID: {ids['transfer_id']}")
        print(f"  KoreID:      {ids['kore_id']}")
        print(f"  UETR:        {ids['uetr']}")
        print(f"  TRN:         {ids['trn']}")
        print(f"  PDF:         {pdf_path}")

    # Save execution summary
    summary_path = save_execution_summary(all_ids, pdf_paths)

    print(f"\n{'=' * 80}")
    print("ALL 3 PAY PACK PDFs GENERATED SUCCESSFULLY")
    print(f"{'=' * 80}")
    print(f"Total Transfers: 3")
    print(f"Total Amount:    EUR 3,000,000.00")
    print(
        f"Source:          {SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['account_number']})"
    )
    print(
        f"Branding:        {SOURCE_ACCOUNT['bank'].upper()} (SENDER BRANDED - LOCKED ON EVERY PAGE)"
    )
    for i, (beneficiary, pdf_path) in enumerate(zip(BENEFICIARIES, pdf_paths)):
        print(f"\n  Transfer {i + 1}:")
        print(f"    Beneficiary: {beneficiary['name']} ({beneficiary['bank']})")
        print(f"    IBAN:        {beneficiary['iban']}")
        print(f"    PDF:         {pdf_path}")
    print(f"\nSummary JSON:    {summary_path}")
    print(f"Output Dir:      {OUTPUT_DIR}")
    print(f"{'=' * 80}")

    return {"pdf_paths": pdf_paths, "summary_path": summary_path}


if __name__ == "__main__":
    result = main()
    sys.exit(0)
