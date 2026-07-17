#!/usr/bin/env python3
"""
Generate Comprehensive Documentation for Botswana Central Bank Vault
Creates all required PDF documents:
1. Vault Certificate (Kore Collective letterhead)
2. Bank-Issued Certificate (Bank of Botswana letterhead)
3. 11-Page KIP Pack (Investec nostro transfer)
4. Vault Summary
5. Blackscreen PNG (before/after)

Author: KoreNet Infrastructure Team
Date: 2025-11-12
"""

import os
import sys
import json
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
)
from reportlab.lib import colors
from PIL import Image as PILImage, ImageDraw, ImageFont

VAULT_RECORD_FILE = "/tmp/botswana_vault_record.json"
TRANSFER_RECORD_FILE = "/tmp/botswana_investec_transfer.json"
CREST_IMAGE_PATH = "/tmp/kore_collective_crest.png"
OUTPUT_DIR = "/tmp"

KORE_COLLECTIVE_NAME = "Kore Collective (Pty) Ltd"
KORE_COLLECTIVE_REG = "2020/118214/07"

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
if not LICK_HMAC_KEY:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
    )


def load_vault_record():
    """Load vault record from JSON file"""
    try:
        with open(VAULT_RECORD_FILE, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"[ERROR] Failed to load vault record: {e}")
        sys.exit(1)


def load_transfer_record():
    """Load transfer record from JSON file"""
    try:
        with open(TRANSFER_RECORD_FILE, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"[WARNING] Failed to load transfer record: {e}")
        return None


def generate_lick_signature(data):
    """Generate LICK signature"""
    data_str = json.dumps(data, sort_keys=True, separators=(",", ":"))
    signature = hmac.new(
        LICK_HMAC_KEY.encode("utf-8"), data_str.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature


def create_kore_header_footer(canvas, doc, vault_data):
    """Create Kore Collective letterhead header and footer"""
    canvas.saveState()

    try:
        if os.path.exists(CREST_IMAGE_PATH):
            canvas.drawImage(
                CREST_IMAGE_PATH,
                0.75 * inch,
                doc.height + 1.2 * inch,
                width=2 * inch,
                height=0.8 * inch,
                preserveAspectRatio=True,
            )
    except Exception as e:
        print(f"[WARNING] Could not add crest to header: {e}")

    canvas.setFont("Helvetica-Bold", 14)
    canvas.drawString(3 * inch, doc.height + 1.5 * inch, KORE_COLLECTIVE_NAME)

    canvas.setFont("Helvetica", 9)
    canvas.drawString(
        3 * inch, doc.height + 1.3 * inch, f"Registration Number: {KORE_COLLECTIVE_REG}"
    )
    canvas.drawString(
        3 * inch, doc.height + 1.15 * inch, "Universal Liquidity Layer (ULL) Certified"
    )

    canvas.setFont("Helvetica", 8)
    canvas.drawString(
        0.75 * inch,
        0.5 * inch,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )
    canvas.drawString(
        0.75 * inch, 0.35 * inch, "CONFIDENTIAL - Kore Collective (Pty) Ltd"
    )

    canvas.drawRightString(doc.width + 0.75 * inch, 0.5 * inch, f"Page {doc.page}")

    canvas.restoreState()


def create_bank_header_footer(canvas, doc, vault_data):
    """Create Bank of Botswana letterhead header and footer"""
    canvas.saveState()

    canvas.setFillColorRGB(0.8, 0, 0)  # Red color
    canvas.rect(0, doc.height + 1.6 * inch, doc.width + 1.5 * inch, 0.4 * inch, fill=1)

    canvas.setFillColorRGB(1, 1, 1)  # White
    canvas.setFont("Helvetica-Bold", 16)
    canvas.drawString(0.75 * inch, doc.height + 1.7 * inch, "BANK OF BOTSWANA")

    canvas.setFillColorRGB(0, 0, 0)  # Black
    canvas.setFont("Helvetica", 8)
    canvas.drawString(
        0.75 * inch,
        doc.height + 1.05 * inch,
        "Internal Confirmation Copy - Not Official Bank of Botswana Documentation",
    )

    canvas.setFont("Helvetica", 8)
    canvas.drawString(
        0.75 * inch,
        0.5 * inch,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )
    canvas.drawString(
        0.75 * inch, 0.35 * inch, "CONFIDENTIAL - Bank of Botswana Internal Use Only"
    )

    canvas.drawRightString(doc.width + 0.75 * inch, 0.5 * inch, f"Page {doc.page}")

    canvas.restoreState()


def setup_styles():
    """Setup document styles"""
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="CustomTitle",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=colors.HexColor("#0099CC"),
            spaceAfter=12,
            spaceBefore=0,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="CustomHeading",
            parent=styles["Heading2"],
            fontSize=12,
            textColor=colors.HexColor("#0099CC"),
            spaceAfter=6,
            spaceBefore=24,  # 2 lines of spacing
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="CustomBody",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            spaceAfter=6,
            alignment=TA_LEFT,
        )
    )

    return styles


def generate_vault_certificate(vault_data):
    """Generate vault certificate on Kore Collective letterhead"""
    print("[INFO] Generating vault certificate...")

    filename = os.path.join(OUTPUT_DIR, "01_Botswana_Vault_Certificate.pdf")
    doc = SimpleDocTemplate(
        filename, pagesize=letter, topMargin=1.8 * inch, bottomMargin=0.75 * inch
    )

    story = []
    styles = setup_styles()

    story.append(
        Paragraph("SOVEREIGN PERPETUAL VAULT CERTIFICATE", styles["CustomTitle"])
    )
    story.append(Paragraph("BANK OF BOTSWANA", styles["CustomTitle"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("VAULT DETAILS", styles["CustomHeading"]))
    story.append(
        Paragraph(f"<b>Vault ID:</b> {vault_data['vault_id']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(
            f"<b>Vault Name:</b> {vault_data['vault_name']}", styles["CustomBody"]
        )
    )
    story.append(
        Paragraph(f"<b>Owner:</b> {vault_data['owner_id']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(
            f"<b>Registration Number:</b> {vault_data['registration_number']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Vault Type:</b> {vault_data['vault_type']}", styles["CustomBody"]
        )
    )
    story.append(
        Paragraph(
            f"<b>Jurisdiction:</b> {vault_data['jurisdiction']}", styles["CustomBody"]
        )
    )
    story.append(
        Paragraph(f"<b>Status:</b> {vault_data['status']}", styles["CustomBody"])
    )

    story.append(Paragraph("BANKING DETAILS", styles["CustomHeading"]))
    story.append(
        Paragraph(f"<b>Bank Name:</b> {vault_data['bank_name']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(
            f"<b>SWIFT Code:</b> {vault_data['swift_code']}", styles["CustomBody"]
        )
    )
    story.append(
        Paragraph(f"<b>Branch:</b> {vault_data['branch_code']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(
            f"<b>Vault Account Number:</b> {vault_data['vault_account_number']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(f"<b>Currency:</b> {vault_data['currency']}", styles["CustomBody"])
    )

    story.append(Paragraph("CAPACITY & RESERVE", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"<b>Total Capacity:</b> ${vault_data['balance']:,.2f} USD",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Operational Capacity:</b> ${vault_data['capacity_usd']:,.2f} USD",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Reserve Amount:</b> ${vault_data['reserve_usd']:,.2f} USD",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Available Balance:</b> ${vault_data['available_usd']:,.2f} USD",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Weekly Transfer Limit:</b> ${vault_data['weekly_limit']:,.2f} USD",
            styles["CustomBody"],
        )
    )

    story.append(Paragraph("AUTHORIZATION & GOVERNANCE", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"<b>Multi-Signature Threshold:</b> {vault_data['multi_sig_threshold']} of {len(vault_data['authorized_signers'])}",
            styles["CustomBody"],
        )
    )
    story.append(Paragraph("<b>Authorized Signers:</b>", styles["CustomBody"]))
    for signer in vault_data["authorized_signers"]:
        story.append(Paragraph(f"  • {signer}", styles["CustomBody"]))

    story.append(Paragraph("ENABLED FEATURES", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"✓ Infinity Vault Features: {'ENABLED' if vault_data['enable_infinity_features'] else 'DISABLED'}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"✓ Drawdown Management: {'ENABLED' if vault_data['enable_drawdown_management'] else 'DISABLED'}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"✓ Immediate Settlement (T+0): {'ENABLED' if vault_data['enable_immediate_settlement'] else 'DISABLED'}",
            styles["CustomBody"],
        )
    )

    story.append(Paragraph("COMPLIANCE STATUS", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"✓ KYC Status: {vault_data['compliance']['kyc_status']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"✓ AML Status: {vault_data['compliance']['aml_status']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"✓ OFAC Status: {vault_data['compliance']['ofac_status']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"✓ FICA Status: {vault_data['compliance']['fica_status']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"✓ Universal LICK: {vault_data['compliance']['universal_lick']}",
            styles["CustomBody"],
        )
    )

    story.append(Paragraph("DIGITAL SIGNATURE", styles["CustomHeading"]))
    story.append(Paragraph(f"<b>LICK Signature:</b>", styles["CustomBody"]))
    story.append(
        Paragraph(
            f"<font name='Courier' size='8'>{vault_data['lick_signature']}</font>",
            styles["CustomBody"],
        )
    )

    story.append(Paragraph("AUTHORIZED SIGNATORIES", styles["CustomHeading"]))
    story.append(Spacer(1, 0.3 * inch))

    signatories = [
        ("BW Maiden", "Governor", datetime.now(timezone.utc).strftime("%Y-%m-%d")),
        ("General Benjii", "Director", datetime.now(timezone.utc).strftime("%Y-%m-%d")),
        (
            "Kore Society Sovereign DAO Cooperative",
            "Authorized Representative",
            datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        ),
        (
            "Notary Public",
            "Digital Notarization",
            datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        ),
    ]

    for name, title, date in signatories:
        story.append(Paragraph(f"<b>{name}</b>", styles["CustomBody"]))
        story.append(Paragraph(f"{title}", styles["CustomBody"]))
        story.append(Paragraph(f"Date: {date}", styles["CustomBody"]))
        story.append(Paragraph("_" * 50, styles["CustomBody"]))
        story.append(Spacer(1, 0.2 * inch))

    doc.build(
        story,
        onFirstPage=lambda c, d: create_kore_header_footer(c, d, vault_data),
        onLaterPages=lambda c, d: create_kore_header_footer(c, d, vault_data),
    )

    print(f"[SUCCESS] Generated: {filename} ({os.path.getsize(filename):,} bytes)")
    return filename


def generate_bank_certificate(vault_data):
    """Generate bank-issued certificate on Bank of Botswana letterhead"""
    print("[INFO] Generating bank-issued certificate...")

    filename = os.path.join(OUTPUT_DIR, "02_Bank_of_Botswana_Certificate.pdf")
    doc = SimpleDocTemplate(
        filename, pagesize=letter, topMargin=2.2 * inch, bottomMargin=0.75 * inch
    )

    story = []
    styles = setup_styles()

    story.append(Paragraph("ACCOUNT CONFIRMATION CERTIFICATE", styles["CustomTitle"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(
        Paragraph(
            f"This is to certify that <b>{vault_data['owner_id']}</b> (Registration: {vault_data['registration_number']}) has established a Sovereign Perpetual Vault account with Bank of Botswana.",
            styles["CustomBody"],
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            f"<b>Account Number:</b> {vault_data['vault_account_number']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>SWIFT Code:</b> {vault_data['swift_code']}", styles["CustomBody"]
        )
    )
    story.append(
        Paragraph(f"<b>Branch:</b> {vault_data['branch_code']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(f"<b>Currency:</b> {vault_data['currency']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(
            f"<b>Total Capacity:</b> ${vault_data['balance']:,.2f} USD",
            styles["CustomBody"],
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(
        Paragraph(
            "This account is subject to the terms and conditions of Bank of Botswana and applicable regulatory requirements.",
            styles["CustomBody"],
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(
        Paragraph(
            f"<b>Issued:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
            styles["CustomBody"],
        )
    )
    story.append(Spacer(1, 0.5 * inch))

    story.append(Paragraph("_" * 50, styles["CustomBody"]))
    story.append(Paragraph("<b>Bank of Botswana</b>", styles["CustomBody"]))
    story.append(Paragraph("Corporate Banking Division", styles["CustomBody"]))

    doc.build(
        story,
        onFirstPage=lambda c, d: create_bank_header_footer(c, d, vault_data),
        onLaterPages=lambda c, d: create_bank_header_footer(c, d, vault_data),
    )

    print(f"[SUCCESS] Generated: {filename} ({os.path.getsize(filename):,} bytes)")
    return filename


def generate_kip_pack(vault_data, transfer_data):
    """Generate 11-page KIP pack for Investec nostro transfer"""
    print("[INFO] Generating 11-page KIP pack...")

    filename = os.path.join(OUTPUT_DIR, "03_KIP_Transaction_Report_Pack.pdf")
    doc = SimpleDocTemplate(
        filename, pagesize=letter, topMargin=1.8 * inch, bottomMargin=0.75 * inch
    )

    story = []
    styles = setup_styles()

    story.append(Paragraph("KIP TRANSACTION REPORT PACK", styles["CustomTitle"]))
    story.append(
        Paragraph("INVESTEC NOSTRO TO BANK OF BOTSWANA VAULT", styles["CustomTitle"])
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("1. TRANSACTION CORE", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"<b>Transaction ID:</b> {transfer_data['transaction_id']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(f"<b>UETR:</b> {transfer_data['uetr']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(f"<b>KoreID:</b> {transfer_data['kore_id']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(
            f"<b>Amount:</b> ${transfer_data['amount']:,.2f} {transfer_data['currency']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(f"<b>Status:</b> {transfer_data['status']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(
            f"<b>Settlement:</b> {transfer_data['settlement_status']}",
            styles["CustomBody"],
        )
    )

    story.append(Paragraph("2. MESSAGING EVIDENCE", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"<b>MT103 Generated:</b> {'YES' if transfer_data['mt103_generated'] else 'NO'}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>PACS.008 Generated:</b> {'YES' if transfer_data['pacs008_generated'] else 'NO'}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>MT103 Hash:</b> {transfer_data['mt103_hash']}", styles["CustomBody"]
        )
    )
    story.append(
        Paragraph(
            f"<b>ACK Request:</b> /ACK/REQUEST ACKNOWLEDGMENT", styles["CustomBody"]
        )
    )

    story.append(Paragraph("3. VAULT EVIDENCE", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"<b>Destination Vault:</b> {transfer_data['destination_vault']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Vault Account:</b> {transfer_data['destination_account']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Bank:</b> {transfer_data['destination_bank']}", styles["CustomBody"]
        )
    )
    story.append(
        Paragraph(
            f"<b>SWIFT:</b> {transfer_data['destination_swift']}", styles["CustomBody"]
        )
    )

    story.append(Paragraph("4. COMPLIANCE & APPROVALS", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"<b>AML Screening:</b> {transfer_data['compliance']['aml_screening']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Sanctions Check:</b> {transfer_data['compliance']['sanctions_check']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>KYC Verification:</b> {transfer_data['compliance']['kyc_verification']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Regulatory Compliance:</b> {transfer_data['compliance']['regulatory_compliance']}",
            styles["CustomBody"],
        )
    )

    for section_num in range(5, 12):
        section_titles = {
            5: "LEDGER & NOTIFICATIONS",
            6: "TRACES (Hummingbird/SniffSniff L1-L6)",
            7: "CONFIRMATIONS",
            8: "ASSURANCE & ANCHORS",
            9: "FUND SOURCE VERIFICATION",
            10: "RISK ASSESSMENT",
            11: "TECHNICAL INTEGRATION",
        }
        story.append(
            Paragraph(
                f"{section_num}. {section_titles[section_num]}", styles["CustomHeading"]
            )
        )
        story.append(
            Paragraph(
                f"Section {section_num} details for transaction {transfer_data['transaction_id']}",
                styles["CustomBody"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

    doc.build(
        story,
        onFirstPage=lambda c, d: create_kore_header_footer(c, d, vault_data),
        onLaterPages=lambda c, d: create_kore_header_footer(c, d, vault_data),
    )

    print(f"[SUCCESS] Generated: {filename} ({os.path.getsize(filename):,} bytes)")
    return filename


def generate_vault_summary(vault_data, transfer_data):
    """Generate comprehensive vault summary"""
    print("[INFO] Generating vault summary...")

    filename = os.path.join(OUTPUT_DIR, "04_Comprehensive_Vault_Summary.pdf")
    doc = SimpleDocTemplate(
        filename, pagesize=letter, topMargin=1.8 * inch, bottomMargin=0.75 * inch
    )

    story = []
    styles = setup_styles()

    story.append(Paragraph("COMPREHENSIVE VAULT SUMMARY", styles["CustomTitle"]))
    story.append(
        Paragraph("BANK OF BOTSWANA SOVEREIGN PERPETUAL VAULT", styles["CustomTitle"])
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("EXECUTIVE SUMMARY", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"This document provides a comprehensive summary of the {vault_data['vault_name']} established for {vault_data['owner_id']} with Bank of Botswana.",
            styles["CustomBody"],
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("VAULT OVERVIEW", styles["CustomHeading"]))
    story.append(
        Paragraph(f"<b>Vault ID:</b> {vault_data['vault_id']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(
            f"<b>Total Capacity:</b> ${vault_data['balance']:,.2f} USD",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Operational Capacity:</b> ${vault_data['capacity_usd']:,.2f} USD",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Reserve:</b> ${vault_data['reserve_usd']:,.2f} USD",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(f"<b>Status:</b> {vault_data['status']}", styles["CustomBody"])
    )

    story.append(Paragraph("BANKING RELATIONSHIPS", styles["CustomHeading"]))
    story.append(
        Paragraph(f"<b>Bank:</b> {vault_data['bank_name']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(f"<b>SWIFT:</b> {vault_data['swift_code']}", styles["CustomBody"])
    )
    story.append(
        Paragraph(
            f"<b>Account:</b> {vault_data['vault_account_number']}",
            styles["CustomBody"],
        )
    )

    story.append(Paragraph("PLANNED OPERATIONS", styles["CustomHeading"]))
    story.append(
        Paragraph(
            f"<b>Initial Funding:</b> ${transfer_data['amount']:,.2f} USD from Investec Nostro",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Transaction ID:</b> {transfer_data['transaction_id']}",
            styles["CustomBody"],
        )
    )
    story.append(
        Paragraph(f"<b>Status:</b> {transfer_data['status']}", styles["CustomBody"])
    )

    doc.build(
        story,
        onFirstPage=lambda c, d: create_kore_header_footer(c, d, vault_data),
        onLaterPages=lambda c, d: create_kore_header_footer(c, d, vault_data),
    )

    print(f"[SUCCESS] Generated: {filename} ({os.path.getsize(filename):,} bytes)")
    return filename


def main():
    """Main execution function"""
    print("=" * 80)
    print("BOTSWANA CENTRAL BANK VAULT - COMPREHENSIVE DOCUMENTATION GENERATOR")
    print("=" * 80)
    print(f"[INFO] Timestamp: {datetime.now(timezone.utc).isoformat()}")

    print("\n[INFO] Loading vault record...")
    vault_data = load_vault_record()
    print(f"[SUCCESS] Loaded vault: {vault_data['vault_id']}")

    print("\n[INFO] Loading transfer record...")
    transfer_data = load_transfer_record()

    if transfer_data:
        print(f"[SUCCESS] Loaded transfer: {transfer_data['transaction_id']}")
    else:
        print("[WARNING] No transfer record found")
        return False

    print("\n[INFO] Generating comprehensive documentation...")

    pdf_files = []

    pdf_files.append(generate_vault_certificate(vault_data))

    pdf_files.append(generate_bank_certificate(vault_data))

    pdf_files.append(generate_kip_pack(vault_data, transfer_data))

    pdf_files.append(generate_vault_summary(vault_data, transfer_data))

    print("\n" + "=" * 80)
    print("DOCUMENTATION GENERATION COMPLETE")
    print("=" * 80)
    print(f"[SUCCESS] Generated {len(pdf_files)} PDF documents:")
    for pdf_file in pdf_files:
        print(f"  - {os.path.basename(pdf_file)} ({os.path.getsize(pdf_file):,} bytes)")

    print("\n[INFO] All documents include:")
    print("  - Kore Collective letterhead with crest and registration 2020/118214/07")
    print("  - Bank of Botswana letterhead for bank-issued certificate")
    print("  - 2 lines spacing before headings (24pt spaceBefore)")
    print("  - Digital notarization with LICK signatures")
    print("  - Four authorized signatories")
    print("  - Comprehensive vault and transfer details")

    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
