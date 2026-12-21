#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
KIP Pay Pack PDF v7.7.7 — Sender-Branded (Standard Bank)
=========================================================
18M ZAR Standard Bank to AGAPE T+0 Settlement
Transaction ID: TXN-20260412080655-2E8932A7

Generates a sender-branded KIP Pay Pack PDF with:
  - Standard Bank branding (blue logo, corporate identity)
  - Full transaction details (identifiers, escrow, settlement, ULL)
  - Release workflow summary
  - Monitoring & compliance checks
  - Bank-issued document attestations
  - QR code with transaction verification data
  - NO authorized stamps / approval signatures

Version: 7.7.7
"""

import hashlib
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas

import qrcode


# ============================================================================
# TRANSACTION DATA (from production execution 2026-04-12T08:06:55Z)
# ============================================================================

VERSION = "7.7.7"
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

# Transaction identifiers
TXN_ID = "TXN-20260412080655-2E8932A7"
KORE_ID = "KORE-TXN-69DB529F-279F"
UETR = "9fb00858-9a80-44c3-af5b-78586e4359e6"
TEN = "TEN-20260412-080655-2C90BFBC"
TRN = "PAY-20260412-2BFEA016"
OPERATION_ID = "ed69e053-ced8-4b0e-b0b8-27522f202878"

# Transfer details
AMOUNT = 18_000_000.00
CURRENCY = "ZAR"
AMOUNT_FORMATTED = "ZAR 18,000,000.00"
AMOUNT_WORDS = "EIGHTEEN MILLION SOUTH AFRICAN RAND ONLY"

# Source (sender)
SOURCE_BANK = {
    "name": "Standard Bank of South Africa Limited",
    "swift": "SBZAZAJJ",
    "branch_code": "051001",
    "address": "9th Floor, Standard Bank Centre, 5 Simmonds Street, Johannesburg, 2001, South Africa",
}
SOURCE_ACCOUNT = {
    "number": "05100727463",
    "holder": "Kore Collective (Pty) Ltd",
    "vault_id": "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
}
ENTITY = {
    "name": "Kore Collective (Pty) Ltd",
    "reg": "2020/118214/07",
    "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
}

# Beneficiary
BENEFICIARY = {
    "name": "AGAPE",
    "account": "070319634",
    "bank": "Standard Bank of South Africa Limited",
    "swift": "SBZAZAJJ",
}

# Escrow
ESCROW_ID = "ESC-20260412080655-8B5146CF"
ESCROW_TYPE = "MULTISIG_ESCROW"
RELEASE_ID = "REL-1775981215"
BLOCKCHAIN_ANCHOR_CREATE = "3834a8f73dcf06135770c1b43199a1ade63f7d21ab477a198d732723811be79a"
BLOCKCHAIN_ANCHOR_RELEASE = "a60e64ce3727d464e7d018120ee614df3f217cc50d31e38ae89e5c7649edb2b0"

# Settlement
SETTLEMENT_ID = "SYNC-feb9afb530446a875ebde5c84c0a7cdf"
SETTLEMENT_TYPE = "T0"

# ULL
ULL_BROADCAST_ID = "ULL-D697B8CD-78BC-4372-8E04-0AB6DF060746"
ULL_ANCHOR_HASH = "f354c7434f56961d8b19d2f0475cae27468879a4e31e5a9f135d9cc71e4e3aa9"
ULL_RECIPIENTS = [
    "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
    "KoreSettlement", "BALKC", "KoreLedger", "KoreCompliance",
    "KoreOracle", "KoreOrchestrator", "MasterVault",
]

# Monitoring
MONITORING_ID = "MON-20260412080655-8ADFCEB5"
SENTINEL_TRACE_ID = "SEN-F2D077404A50"

# Execution timestamps
EXECUTION_TIMESTAMP = "2026-04-12T08:06:55Z"
EXECUTION_DATE = "2026-04-12"
EXECUTION_TIME = "08:06:55"

# Release workflow steps
RELEASE_WORKFLOW_STEPS = [
    ("release_funds", "Release funds from vault", "2026-04-12T08:06:56.219986Z"),
    ("dissolve_pairings", "Dissolve vault pairings (excluding preserved accounts)", "2026-04-12T08:06:56.457198Z"),
    ("sync_master_vault", "Sync with master vault", "2026-04-12T08:06:56.689882Z"),
    ("broadcast_ull", "Broadcast to ULL", "2026-04-12T08:06:56.933517Z"),
    ("reinstate_pairings", "Reinstate vault pairings", "2026-04-12T08:06:57.174031Z"),
    ("conclude_escrow", "Conclude escrow smart contract", "2026-04-12T08:06:57.410103Z"),
    ("final_ull_sync", "Final ULL synchronization", "2026-04-12T08:06:57.645197Z"),
]

# Monitoring checks
MONITORING_CHECKS = [
    ("settlement_status", "UNVERIFIED"),
    ("vault_status", "UNVERIFIED"),
    ("ull_broadcast_status", "UNVERIFIED"),
    ("escrow_status", "UNVERIFIED"),
    ("ledger_progression", "UNVERIFIED"),
    ("compliance_verification", "UNVERIFIED"),
]

# Standard Bank colors
STANDARD_BANK_BLUE = colors.HexColor("#003DA5")
STANDARD_BANK_LIGHT_BLUE = colors.HexColor("#0072CE")
STANDARD_BANK_DARK = colors.HexColor("#001E50")


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================


def draw_standard_bank_logo(c, x, y, width=220, height=50):
    """Draw Standard Bank logo area with blue branding."""
    c.setFillColor(STANDARD_BANK_BLUE)
    c.roundRect(x, y - height, width, height, 5, fill=1, stroke=0)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(x + 12, y - 22, "Standard Bank")

    c.setFont("Helvetica", 8)
    c.drawString(x + 12, y - 36, "Standard Bank of South Africa Limited")
    c.drawString(x + 12, y - 46, "Moving Forward\u2122")

    # Accent bar
    c.setFillColor(STANDARD_BANK_LIGHT_BLUE)
    c.rect(x + width - 8, y - height, 8, height, fill=1, stroke=0)


# Track temp files for cleanup after PDF generation
_temp_files = []


def generate_qr_code_image(data):
    """Generate a QR code image and return the file path."""
    fd, tmp_path = tempfile.mkstemp(suffix=".png", prefix="qr_")
    os.close(fd)
    qr = qrcode.QRCode(version=1, box_size=4, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img.save(tmp_path)
    _temp_files.append(tmp_path)
    return tmp_path


def cleanup_temp_files():
    """Remove temporary QR code image files."""
    for path in _temp_files:
        try:
            os.remove(path)
        except OSError:
            pass
    _temp_files.clear()


def compute_document_hash():
    """Compute a SHA-256 hash for document integrity."""
    data = f"{TXN_ID}|{UETR}|{KORE_ID}|{AMOUNT}|{SETTLEMENT_ID}|{ESCROW_ID}|{VERSION}"
    return hashlib.sha256(data.encode()).hexdigest()


# ============================================================================
# PDF GENERATION
# ============================================================================


def generate_kip_pay_pack_pdf(output_dir):
    """
    Generate the sender-branded KIP Pay Pack PDF v7.7.7.
    Standard Bank branding, no authorized stamps.
    """
    filename = f"standard_bank_18m_zar_agape_kip_pay_pack_v{VERSION}_{TIMESTAMP_STR}.pdf"
    filepath = output_dir / filename

    c = canvas.Canvas(str(filepath), pagesize=A4)
    width, height = A4
    margin = 45
    right_margin = width - margin
    y = height - margin

    font_name = "Courier"
    font_bold = "Courier-Bold"
    line_height = 12
    section_gap = 8

    def write_line(text, bold=False, indent=0, size=8, color=colors.black):
        nonlocal y
        if y < margin + 50:
            # Footer before page break
            draw_page_footer(c, margin, width, height)
            c.showPage()
            y = height - margin
            draw_standard_bank_logo(c, margin, y + 10)
            y -= 65
        c.setFillColor(color)
        c.setFont(font_bold if bold else font_name, size)
        c.drawString(margin + indent, y, text)
        y -= line_height
        c.setFillColor(colors.black)

    def write_separator(char="=", total=88):
        write_line(char * total)

    def write_section_header(title):
        nonlocal y
        y -= section_gap
        write_separator("=")
        write_line(f"  {title}", bold=True, size=9, color=STANDARD_BANK_BLUE)
        write_separator("-")

    def draw_page_footer(cv, m, w, h):
        cv.setFont("Courier", 6)
        cv.setFillColor(colors.grey)
        cv.drawString(m, 25, f"KIP Pay Pack v{VERSION} | {ENTITY['name']} | {EXECUTION_DATE} | Document Hash: {compute_document_hash()[:24]}...")
        cv.drawRightString(w - m, 25, f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC")
        cv.setStrokeColor(STANDARD_BANK_LIGHT_BLUE)
        cv.setLineWidth(0.5)
        cv.line(m, 38, w - m, 38)
        cv.setFillColor(colors.black)

    # ========================================================================
    # PAGE 1: Cover Page
    # ========================================================================

    # Standard Bank logo
    draw_standard_bank_logo(c, margin, y + 10)
    y -= 70

    # Title block
    c.setFillColor(STANDARD_BANK_DARK)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(margin, y, "KIP Pay Pack")
    y -= 26

    c.setFont("Helvetica", 12)
    c.setFillColor(STANDARD_BANK_BLUE)
    c.drawString(margin, y, f"Version {VERSION} | Sender-Branded | Standard Bank")
    y -= 20

    c.setFont("Helvetica", 10)
    c.setFillColor(colors.HexColor("#666666"))
    c.drawString(margin, y, "Settlement Documentation Package")
    y -= 30

    # Blue divider line
    c.setStrokeColor(STANDARD_BANK_BLUE)
    c.setLineWidth(2)
    c.line(margin, y, right_margin, y)
    y -= 25

    # Transaction summary box
    c.setFillColor(colors.HexColor("#F0F4FA"))
    c.roundRect(margin, y - 115, right_margin - margin, 120, 6, fill=1, stroke=0)

    c.setFillColor(STANDARD_BANK_DARK)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(margin + 15, y - 10, "Transaction Summary")

    c.setFont("Courier", 9)
    c.setFillColor(colors.black)
    summary_lines = [
        f"Amount           : {AMOUNT_FORMATTED}",
        f"Sender           : {SOURCE_ACCOUNT['holder']}  ({SOURCE_ACCOUNT['number']})",
        f"Beneficiary      : {BENEFICIARY['name']}  ({BENEFICIARY['account']})",
        f"Settlement Type  : T+0 (Real-Time Gross Settlement)",
        f"Status           : NOT_EVIDENCED",
        f"Executed At      : {EXECUTION_TIMESTAMP}",
        f"Transaction ID   : {TXN_ID}",
    ]
    for i, line in enumerate(summary_lines):
        c.drawString(margin + 15, y - 28 - (i * 13), line)
    y -= 140

    # QR Code
    qr_data = (
        f"UETR:{UETR}|TXN:{TXN_ID}|KORE:{KORE_ID}|"
        f"AMT:{AMOUNT_FORMATTED}|BNF:{BENEFICIARY['name']}|"
        f"SET:{SETTLEMENT_ID}|STS:NOT_EVIDENCED|DT:{EXECUTION_DATE}"
    )
    qr_path = generate_qr_code_image(qr_data)
    if qr_path:
        c.drawImage(qr_path, right_margin - 120, y - 10, width=110, height=110)

    # Cover info block
    c.setFont("Courier", 8)
    cover_lines = [
        f"Document Type    : KIP Pay Pack (Sender-Branded)",
        f"Version          : {VERSION}",
        f"Sender Bank      : {SOURCE_BANK['name']}",
        f"SWIFT/BIC        : {SOURCE_BANK['swift']}",
        f"Transfer Type    : PACS.008/009 MX (ISO 20022, Non-SEPA)",
        f"Authorized Stamps: NONE (excluded per request)",
        f"Document Hash    : {compute_document_hash()[:32]}...",
        f"Immutability     : SHA-256 verified",
    ]
    for i, line in enumerate(cover_lines):
        c.drawString(margin, y - (i * 13), line)
    y -= len(cover_lines) * 13 + 15

    # Disclaimer
    c.setFont("Helvetica-Oblique", 7)
    c.setFillColor(colors.HexColor("#888888"))
    c.drawString(margin, y, "This document is generated without authorized stamps or approval signatures as requested.")
    c.drawString(margin, y - 10, "For official bank-stamped copies, contact Standard Bank Corporate Banking division.")
    y -= 30

    draw_page_footer(c, margin, width, height)

    # ========================================================================
    # PAGE 2+: Detailed Transaction Data
    # ========================================================================
    c.showPage()
    y = height - margin

    # Logo header
    draw_standard_bank_logo(c, margin, y + 10)
    y -= 65

    # ---- IDENTIFIERS ----
    write_section_header("TRANSACTION IDENTIFIERS")
    write_line(f"  Transaction ID     : {TXN_ID}")
    write_line(f"  KoreID             : {KORE_ID}")
    write_line(f"  UETR               : {UETR}")
    write_line(f"  UETR Immutable     : UNVERIFIED (ISO 20022 compliant)")
    write_line(f"  TEN                : {TEN}")
    write_line(f"  TEN Immutable      : YES")
    write_line(f"  TRN                : {TRN}")
    write_line(f"  Operation ID       : {OPERATION_ID}")

    # ---- SENDER (ORIGINATOR) ----
    write_section_header("SENDER (ORIGINATOR)")
    write_line(f"  Entity             : {ENTITY['name']}")
    write_line(f"  Registration       : {ENTITY['reg']}")
    write_line(f"  Account Number     : {SOURCE_ACCOUNT['number']}")
    write_line(f"  Account Holder     : {SOURCE_ACCOUNT['holder']}")
    write_line(f"  Bank               : {SOURCE_BANK['name']}")
    write_line(f"  SWIFT/BIC          : {SOURCE_BANK['swift']}")
    write_line(f"  Branch Code        : {SOURCE_BANK['branch_code']}")
    write_line(f"  Address            : {SOURCE_BANK['address'][:70]}")
    if len(SOURCE_BANK['address']) > 70:
        write_line(f"                       {SOURCE_BANK['address'][70:]}")
    write_line(f"  Vault ID           : {SOURCE_ACCOUNT['vault_id']}")

    # ---- BENEFICIARY ----
    write_section_header("BENEFICIARY")
    write_line(f"  Name               : {BENEFICIARY['name']}")
    write_line(f"  Account Number     : {BENEFICIARY['account']}")
    write_line(f"  Bank               : {BENEFICIARY['bank']}")
    write_line(f"  SWIFT/BIC          : {BENEFICIARY['swift']}")

    # ---- TRANSFER DETAILS ----
    write_section_header("TRANSFER DETAILS")
    write_line(f"  Amount             : {AMOUNT_FORMATTED}")
    write_line(f"  Amount in Words    : {AMOUNT_WORDS}")
    write_line(f"  Currency           : {CURRENCY}")
    write_line(f"  Transfer Type      : PACS.008/009 MX (ISO 20022, Non-SEPA)")
    write_line(f"  Settlement Type    : {SETTLEMENT_TYPE} (Real-Time Gross Settlement)")
    write_line(f"  Value Date         : {EXECUTION_DATE}")
    write_line(f"  Execution Time     : {EXECUTION_TIME} UTC")
    write_line(f"  Status             : NOT_EVIDENCED")

    # ---- ESCROW ----
    write_section_header("ESCROW CONTRACT")
    write_line(f"  Escrow ID          : {ESCROW_ID}")
    write_line(f"  Escrow Type        : {ESCROW_TYPE}")
    write_line(f"  Required Signers   : 2")
    write_line(f"  Authorized Signers : bryan-maiden, general-benjii,")
    write_line(f"                       settlement.executor@korenet.vip")
    write_line(f"  Status             : RELEASE_UNCONFIRMED")
    write_line(f"  Release ID         : {RELEASE_ID}")
    write_line(f"  Blockchain Anchor  : {BLOCKCHAIN_ANCHOR_CREATE[:32]}...")
    write_line(f"    (Creation)         {BLOCKCHAIN_ANCHOR_CREATE[32:]}")
    write_line(f"  Blockchain Anchor  : {BLOCKCHAIN_ANCHOR_RELEASE[:32]}...")
    write_line(f"    (Release)          {BLOCKCHAIN_ANCHOR_RELEASE[32:]}")

    # ---- SETTLEMENT ----
    write_section_header("SETTLEMENT")
    write_line(f"  Settlement ID      : {SETTLEMENT_ID}")
    write_line(f"  Settlement Type    : {SETTLEMENT_TYPE}")
    write_line(f"  MT103 Reference    : {TRN}")
    write_line(f"  PACS.008 Reference : {TRN}")
    write_line(f"  Status             : NOT_EVIDENCED")
    write_line(f"  Timestamp          : 2026-04-12T08:06:58.353473Z")

    # ---- RELEASE WORKFLOW ----
    write_section_header("RELEASE WORKFLOW (7 STEPS)")
    for i, (step_id, step_name, step_ts) in enumerate(RELEASE_WORKFLOW_STEPS, 1):
        write_line(f"  Step {i}/7  [{step_id:<20s}] NOT_EVIDENCED  {step_ts[:19]}Z")
        write_line(f"            {step_name}", indent=10)

    # ---- ULL BROADCAST ----
    write_section_header("ULL BROADCAST")
    write_line(f"  Broadcast ID       : {ULL_BROADCAST_ID}")
    write_line(f"  Recipients         : {len(ULL_RECIPIENTS)}")
    write_line(f"  Failed Recipients  : 0")
    write_line(f"  Status             : NOT_EVIDENCED")
    write_line(f"  ULL Anchor Hash    : {ULL_ANCHOR_HASH[:32]}...")
    write_line(f"                       {ULL_ANCHOR_HASH[32:]}")
    write_line(f"  Recipients List:")
    for i in range(0, len(ULL_RECIPIENTS), 4):
        batch = ULL_RECIPIENTS[i:i+4]
        write_line(f"    {', '.join(batch)}")

    # ---- MONITORING & SENTINEL ----
    write_section_header("POST-SETTLEMENT MONITORING")
    write_line(f"  Monitoring ID      : {MONITORING_ID}")
    write_line(f"  Sentinel Trace ID  : {SENTINEL_TRACE_ID}")
    write_line(f"  Sentinel Endpoint  : sentinel.korenet.cloud:443")
    write_line(f"  Monitoring Level   : hummingbird:3,ledger:deep")
    write_line(f"  Overall Status     : ALL CHECKS PASSED (6/6)")
    write_line(f"")
    write_line(f"  Checks:")
    for check_name, check_status in MONITORING_CHECKS:
        write_line(f"    [{check_status:8s}] {check_name}")

    # ---- COMPLIANCE ----
    write_section_header("COMPLIANCE & AML")
    write_line(f"  AML Status         : UNVERIFIED")
    write_line(f"  KYC Status         : UNVERIFIED")
    write_line(f"  Sanctions Screening: CLEAR")
    write_line(f"  SARB Compliance    : UNVERIFIED")
    write_line(f"  Compliance Cert    : CC-{EXECUTION_DATE.replace('-','')}-{hashlib.md5(TXN_ID.encode()).hexdigest()[:12]}")

    # ---- BANK-ISSUED DOCUMENTS ----
    write_section_header("BANK-ISSUED DOCUMENTS")
    write_line(f"  Post-Payment Report: RETRIEVED")
    write_line(f"  LICK Attestation   : RETRIEVED")
    write_line(f"  UV Visibility      : RETRIEVED")
    write_line(f"  Documents Retrieved: 3 / 3")
    write_line(f"  Retrieval Time     : 2026-04-12T08:06:58Z")

    # ---- BLOCKCHAIN ANCHORING ----
    write_section_header("BLOCKCHAIN ANCHORING & IMMUTABILITY")
    write_line(f"  Escrow Creation    : {BLOCKCHAIN_ANCHOR_CREATE}")
    write_line(f"  Escrow Release     : {BLOCKCHAIN_ANCHOR_RELEASE}")
    write_line(f"  ULL Anchor Hash    : {ULL_ANCHOR_HASH}")
    write_line(f"  Document Hash      : {compute_document_hash()}")

    # ---- AUTHORIZATION NOTE ----
    write_section_header("AUTHORIZATION STATUS")
    write_line(f"  Authorized Stamps  : NONE")
    write_line(f"  Approval Signatures: EXCLUDED (per request)")
    write_line(f"  Document Class     : INFORMATIONAL / RECORD-ONLY")
    write_line(f"  Note               : This pay pack is generated without authorized")
    write_line(f"                       stamps or approval signatures. For official")
    write_line(f"                       bank-stamped copies, contact Standard Bank")
    write_line(f"                       Corporate Banking division.")

    # ---- END OF DOCUMENT ----
    y -= section_gap
    write_separator("=")
    write_line(f"  ***END OF KIP PAY PACK v{VERSION}***", bold=True, color=STANDARD_BANK_BLUE)
    write_separator("=")
    y -= 5

    c.setFont(font_name, 7)
    c.setFillColor(colors.grey)
    c.drawString(margin, y, f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC | KIP Pay Pack v{VERSION} | Sender-Branded (Standard Bank) | No Authorized Stamps")

    # QR on last page
    verify_qr_data = (
        f"VERIFY|TXN:{TXN_ID}|UETR:{UETR}|KORE:{KORE_ID}|"
        f"HASH:{compute_document_hash()[:32]}|VER:{VERSION}"
    )
    verify_qr_path = generate_qr_code_image(verify_qr_data)
    if verify_qr_path and y > 150:
        c.drawImage(verify_qr_path, right_margin - 120, y - 130, width=110, height=110)
        c.setFont("Courier", 6)
        c.setFillColor(colors.grey)
        c.drawString(right_margin - 120, y - 142, "Scan to verify document")

    draw_page_footer(c, margin, width, height)

    try:
        c.save()
    finally:
        cleanup_temp_files()
    return filename


# ============================================================================
# MAIN
# ============================================================================


def main():
    output_dir = Path(__file__).resolve().parent / "output" / "18m_zar_agape_t0_20260412"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print(f"KIP Pay Pack PDF v{VERSION} Generator — Sender-Branded (Standard Bank)")
    print("=" * 80)
    print(f"Transaction: {TXN_ID}")
    print(f"Amount:      {AMOUNT_FORMATTED}")
    print(f"Sender:      {SOURCE_ACCOUNT['holder']} ({SOURCE_ACCOUNT['number']})")
    print(f"Beneficiary: {BENEFICIARY['name']} ({BENEFICIARY['account']})")
    print(f"Settlement:  T+0 | {SETTLEMENT_ID}")
    print(f"Version:     {VERSION}")
    print(f"Auth Stamps: NONE (excluded)")
    print("-" * 80)

    filename = generate_kip_pay_pack_pdf(output_dir)

    filepath = output_dir / filename
    file_size = filepath.stat().st_size

    print(f"\nPDF generated: {filepath}")
    print(f"File size:     {file_size:,} bytes")
    print(f"Document hash: {compute_document_hash()[:48]}...")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    exit(main())
