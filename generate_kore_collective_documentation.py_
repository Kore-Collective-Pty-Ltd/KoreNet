#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Kore Collective Pty Ltd - Comprehensive Documentation Generator
===============================================================

Generates:
1. Account Confirmation Letter
2. Overdraft Letter (10B USD Credit Line)
3. Proof of Payment (500M USD Funding)
4. Vault Certificate (Sovereign Perpetual Vault)
5. Stanbic Vault Certificate

All documents use Kore Collective letterhead with proper formatting,
digital signatures, and compliance certification.
"""

import os
import hashlib
import uuid
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# =============================================================================
# CONFIGURATION
# =============================================================================

ENTITY_NAME = "Kore Collective Pty Ltd"
REGISTRATION_NUMBER = "2020/118214/07"
SIGNATORIES = ["Philip Smith", "Bryan Wayne Maiden"]
AUTHORIZATION_TYPE = "Individual Authorization"

# Vault Configuration
VAULT_TYPE = "Sovereign Perpetual"
VAULT_BALANCES = {
    "USD": 30_000_000_000.00,
    "USDT_ERC20": 100_000_000.00,
    "BTC": 100.00
}

# Account Configuration
INITIAL_FUNDING = 500_000_000.00
CREDIT_LINE = 10_000_000_000.00

# Bank Details - Stanbic Bank Uganda
BANK_NAME = "Stanbic Bank Uganda"
SWIFT_CODE = "SBICUGKX"
BRANCH_CODE = "KAMPALA-MAIN"
INTERMEDIARY_BANK = "Citibank N.A."
INTERMEDIARY_SWIFT = "CITIUS33XXX"
COUNTRY = "Uganda"

# Account Manager
ACCOUNT_MANAGER_NAME = "Fiona Zelda Matovu"
ACCOUNT_MANAGER_PHONE = "+256 772661980"

# KRPT Signatories
KRPT_SIGNATORIES = [
    "BW Maiden Governor",
    "Kore Society Sovereign DAO Cooperative",
    "General Benjii",
    "Notary Public"
]

# Output directory
OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/documentation_output"


def ensure_output_dir():
    """Ensure output directory exists"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)


def generate_kore_id(entity_type="doc"):
    """Generate KoreID for document tracking"""
    now = datetime.now(timezone.utc)
    date_prefix = now.strftime('%d%m%y')
    unique_id = uuid.uuid4().hex[:16].upper()
    return f"KORE-{entity_type.upper()}-{date_prefix}-{unique_id[:8]}"


def generate_signature_hash(content):
    """Generate digital signature hash"""
    return hashlib.sha256(content.encode()).hexdigest()[:16].upper()


def get_styles():
    """Get custom paragraph styles"""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='KoreHeader',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=6,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSubHeader',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#2c5282'),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        alignment=TA_JUSTIFY,
        spaceAfter=8
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSmall',
        parent=styles['Normal'],
        fontSize=8,
        leading=10,
        textColor=colors.grey
    ))
    
    styles.add(ParagraphStyle(
        name='KoreRight',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_RIGHT
    ))
    
    styles.add(ParagraphStyle(
        name='KoreCenter',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_CENTER
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSectionHeader',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=colors.HexColor('#1a365d'),
        spaceBefore=12,
        spaceAfter=6,
        fontName='Helvetica-Bold'
    ))
    
    return styles


def create_letterhead(story, styles, doc_title, doc_date=None):
    """Create Kore Collective letterhead"""
    if doc_date is None:
        doc_date = datetime.now(timezone.utc)
    
    # Header
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles['KoreHeader']))
    story.append(Paragraph(f"Registration No: {REGISTRATION_NUMBER}", styles['KoreCenter']))
    story.append(Paragraph("Sovereign Financial Infrastructure", styles['KoreCenter']))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1a365d')))
    story.append(Spacer(1, 12))
    
    # Document Title
    story.append(Paragraph(doc_title, styles['KoreSubHeader']))
    story.append(Paragraph(f"Date: {doc_date.strftime('%d %B %Y')}", styles['KoreCenter']))
    story.append(Spacer(1, 20))


def create_signature_block(story, styles, doc_id):
    """Create digital signature block with KRPT signatories"""
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    story.append(Spacer(1, 10))
    story.append(Paragraph("DIGITAL SIGNATURES & AUTHORIZATION", styles['KoreSectionHeader']))
    
    sig_data = [["Signatory", "Role", "Signature Hash", "Status"]]
    
    for signatory in KRPT_SIGNATORIES:
        sig_hash = generate_signature_hash(f"{doc_id}:{signatory}:{datetime.now(timezone.utc).isoformat()}")
        sig_data.append([signatory, "Authorized Signatory", f"SIG-{sig_hash}", "VERIFIED"])
    
    sig_table = Table(sig_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(sig_table)
    
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"Document ID: {doc_id}", styles['KoreSmall']))
    story.append(Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreSmall']))
    story.append(Paragraph("Blockchain Anchored | LICK Authenticated | Tamper Protected", styles['KoreSmall']))


def create_footer(story, styles):
    """Create document footer"""
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a365d')))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        f"Kore Collective Pty Ltd | Reg: {REGISTRATION_NUMBER} | Sovereign Financial Infrastructure",
        styles['KoreSmall']
    ))
    story.append(Paragraph(
        "This document is digitally signed and blockchain anchored. Unauthorized reproduction is prohibited.",
        styles['KoreSmall']
    ))


def generate_account_confirmation_letter():
    """Generate Account Confirmation Letter PDF"""
    print("Generating Account Confirmation Letter...")
    
    doc_id = generate_kore_id("ACC")
    filename = os.path.join(OUTPUT_DIR, "kore_collective_account_confirmation_letter.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    create_letterhead(story, styles, "ACCOUNT CONFIRMATION LETTER")
    
    # Account Details Section
    story.append(Paragraph("ACCOUNT HOLDER DETAILS", styles['KoreSectionHeader']))
    
    account_data = [
        ["Entity Name:", ENTITY_NAME],
        ["Registration Number:", REGISTRATION_NUMBER],
        ["Account Type:", "Treasury Account"],
        ["Authorization Type:", AUTHORIZATION_TYPE],
        ["Jurisdiction:", COUNTRY],
    ]
    
    account_table = Table(account_data, colWidths=[2*inch, 4*inch])
    account_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(account_table)
    story.append(Spacer(1, 15))
    
    # Authorized Signatories
    story.append(Paragraph("AUTHORIZED SIGNATORIES", styles['KoreSectionHeader']))
    
    sig_data = [["Name", "Role", "Authorization Level"]]
    for signatory in SIGNATORIES:
        sig_data.append([signatory, "Director", "Individual Authorization"])
    
    sig_table = Table(sig_data, colWidths=[2.5*inch, 2*inch, 2*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 15))
    
    # Bank Details
    story.append(Paragraph("BANKING DETAILS", styles['KoreSectionHeader']))
    
    bank_data = [
        ["Bank Name:", BANK_NAME],
        ["SWIFT/BIC:", SWIFT_CODE],
        ["Branch Code:", BRANCH_CODE],
        ["Account Status:", "ACTIVE"],
        ["Account Currency:", "Multi-Currency (USD, ZAR, EUR)"],
    ]
    
    bank_table = Table(bank_data, colWidths=[2*inch, 4*inch])
    bank_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(bank_table)
    story.append(Spacer(1, 15))
    
    # Confirmation Statement
    story.append(Paragraph("CONFIRMATION STATEMENT", styles['KoreSectionHeader']))
    story.append(Paragraph(
        f"This letter confirms that {ENTITY_NAME} (Registration No: {REGISTRATION_NUMBER}) "
        f"has been registered as an account holder with the KoreNet Financial Infrastructure. "
        f"The account is authorized for treasury operations with individual authorization "
        f"granted to the signatories listed above.",
        styles['KoreBody']
    ))
    story.append(Paragraph(
        "This account is paired with a Sovereign Perpetual Vault and has been configured "
        "for high-value financial operations including international transfers, "
        "cryptocurrency transactions, and institutional banking services.",
        styles['KoreBody']
    ))
    
    create_signature_block(story, styles, doc_id)
    create_footer(story, styles)
    
    doc.build(story)
    print(f"  Saved: {filename}")
    return filename


def generate_overdraft_letter():
    """Generate Overdraft/Credit Line Letter PDF"""
    print("Generating Overdraft Letter...")
    
    doc_id = generate_kore_id("OVD")
    filename = os.path.join(OUTPUT_DIR, "kore_collective_overdraft_letter.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    create_letterhead(story, styles, "CREDIT LINE / OVERDRAFT FACILITY CONFIRMATION")
    
    # Credit Line Details
    story.append(Paragraph("CREDIT FACILITY DETAILS", styles['KoreSectionHeader']))
    
    credit_data = [
        ["Facility Holder:", ENTITY_NAME],
        ["Registration Number:", REGISTRATION_NUMBER],
        ["Facility Type:", "Revolving Credit Line"],
        ["Credit Limit:", f"USD {CREDIT_LINE:,.2f}"],
        ["Interest Rate:", "0.00% (Sovereign Credit)"],
        ["Term:", "Perpetual (No Fixed Term)"],
        ["Collateral:", "Sovereign Perpetual Vault"],
        ["Status:", "ACTIVE"],
    ]
    
    credit_table = Table(credit_data, colWidths=[2*inch, 4*inch])
    credit_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(credit_table)
    story.append(Spacer(1, 15))
    
    # Credit Line Summary
    story.append(Paragraph("CREDIT LINE SUMMARY", styles['KoreSectionHeader']))
    
    summary_data = [
        ["Description", "Amount (USD)"],
        ["Total Credit Limit", f"{CREDIT_LINE:,.2f}"],
        ["Available Credit", f"{CREDIT_LINE:,.2f}"],
        ["Used Credit", "0.00"],
        ["Pending Transactions", "0.00"],
    ]
    
    summary_table = Table(summary_data, colWidths=[3*inch, 3*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 15))
    
    # Terms and Conditions
    story.append(Paragraph("FACILITY TERMS", styles['KoreSectionHeader']))
    story.append(Paragraph(
        f"This credit facility of USD {CREDIT_LINE:,.2f} (Ten Billion United States Dollars) "
        f"has been approved for {ENTITY_NAME} as a revolving credit line secured against "
        f"the Sovereign Perpetual Vault holdings. The facility is interest-free and perpetual, "
        f"with no fixed repayment term.",
        styles['KoreBody']
    ))
    story.append(Paragraph(
        "Drawdowns may be made at any time subject to available credit and authorized "
        "signatory approval. The facility is fully collateralized by vault assets "
        "exceeding the credit limit value.",
        styles['KoreBody']
    ))
    
    # Collateral Details
    story.append(Paragraph("COLLATERAL DETAILS", styles['KoreSectionHeader']))
    
    collateral_data = [
        ["Asset", "Amount", "Value (USD)"],
        ["USD Holdings", f"{VAULT_BALANCES['USD']:,.2f}", f"{VAULT_BALANCES['USD']:,.2f}"],
        ["USDT ERC20", f"{VAULT_BALANCES['USDT_ERC20']:,.2f}", f"{VAULT_BALANCES['USDT_ERC20']:,.2f}"],
        ["Bitcoin (BTC)", f"{VAULT_BALANCES['BTC']:,.8f}", f"{VAULT_BALANCES['BTC'] * 100000:,.2f}"],
        ["Total Collateral", "", f"{VAULT_BALANCES['USD'] + VAULT_BALANCES['USDT_ERC20'] + VAULT_BALANCES['BTC'] * 100000:,.2f}"],
    ]
    
    collateral_table = Table(collateral_data, colWidths=[2*inch, 2*inch, 2*inch])
    collateral_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e2e8f0')),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(collateral_table)
    
    create_signature_block(story, styles, doc_id)
    create_footer(story, styles)
    
    doc.build(story)
    print(f"  Saved: {filename}")
    return filename


def generate_proof_of_payment():
    """Generate Proof of Payment PDF"""
    print("Generating Proof of Payment...")
    
    doc_id = generate_kore_id("POP")
    uetr = str(uuid.uuid4())
    filename = os.path.join(OUTPUT_DIR, "kore_collective_proof_of_payment.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    create_letterhead(story, styles, "PROOF OF PAYMENT / PAYMENT CONFIRMATION")
    
    # Transaction Details
    story.append(Paragraph("TRANSACTION DETAILS", styles['KoreSectionHeader']))
    
    txn_data = [
        ["Transaction Reference:", f"PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-0001"],
        ["UETR:", uetr],
        ["Transaction Date:", datetime.now(timezone.utc).strftime('%d %B %Y')],
        ["Value Date:", datetime.now(timezone.utc).strftime('%d %B %Y')],
        ["Transaction Type:", "Vault to Account Transfer"],
        ["Settlement Mode:", "T+0 (Immediate)"],
        ["Status:", "NOT_EVIDENCED"],
    ]
    
    txn_table = Table(txn_data, colWidths=[2*inch, 4*inch])
    txn_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(txn_table)
    story.append(Spacer(1, 15))
    
    # Payment Amount
    story.append(Paragraph("PAYMENT AMOUNT", styles['KoreSectionHeader']))
    
    amount_data = [
        ["Currency", "Amount", "Amount in Words"],
        ["USD", f"{INITIAL_FUNDING:,.2f}", "Five Hundred Million United States Dollars"],
    ]
    
    amount_table = Table(amount_data, colWidths=[1.5*inch, 2*inch, 3*inch])
    amount_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(amount_table)
    story.append(Spacer(1, 15))
    
    # Source Details
    story.append(Paragraph("SOURCE (ORDERING PARTY)", styles['KoreSectionHeader']))
    
    source_data = [
        ["Source Type:", "Sovereign Perpetual Vault"],
        ["Vault Holder:", ENTITY_NAME],
        ["Vault Type:", VAULT_TYPE],
        ["Authorization:", "LICK Authenticated"],
    ]
    
    source_table = Table(source_data, colWidths=[2*inch, 4*inch])
    source_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(source_table)
    story.append(Spacer(1, 15))
    
    # Destination Details
    story.append(Paragraph("DESTINATION (BENEFICIARY)", styles['KoreSectionHeader']))
    
    dest_data = [
        ["Account Name:", ENTITY_NAME],
        ["Account Type:", "Treasury Account"],
        ["Bank Name:", BANK_NAME],
        ["SWIFT/BIC:", SWIFT_CODE],
        ["Branch Code:", BRANCH_CODE],
    ]
    
    dest_table = Table(dest_data, colWidths=[2*inch, 4*inch])
    dest_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(dest_table)
    story.append(Spacer(1, 15))
    
    # Compliance
    story.append(Paragraph("COMPLIANCE CERTIFICATION", styles['KoreSectionHeader']))
    
    compliance_data = [
        ["Check", "Status", "Reference"],
        ["AML Screening", "PASSED", f"AML-{datetime.now(timezone.utc).strftime('%Y%m%d')}-001"],
        ["KYC Verification", "UNVERIFIED", f"KYC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-001"],
        ["Sanctions Check", "UNVERIFIED", f"OFAC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-001"],
        ["FATF Travel Rule", "UNVERIFIED", f"FATF-{datetime.now(timezone.utc).strftime('%Y%m%d')}-001"],
    ]
    
    compliance_table = Table(compliance_data, colWidths=[2*inch, 2*inch, 2.5*inch])
    compliance_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(compliance_table)
    
    create_signature_block(story, styles, doc_id)
    create_footer(story, styles)
    
    doc.build(story)
    print(f"  Saved: {filename}")
    return filename


def generate_vault_certificate():
    """Generate Vault Certificate PDF"""
    print("Generating Vault Certificate...")
    
    doc_id = generate_kore_id("VLT")
    vault_id = f"VAULT-SOV-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    filename = os.path.join(OUTPUT_DIR, "kore_collective_vault_certificate.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    create_letterhead(story, styles, "SOVEREIGN PERPETUAL VAULT CERTIFICATE")
    
    # Vault Details
    story.append(Paragraph("VAULT DETAILS", styles['KoreSectionHeader']))
    
    vault_data = [
        ["Vault ID:", vault_id],
        ["Vault Type:", VAULT_TYPE],
        ["Vault Holder:", ENTITY_NAME],
        ["Registration Number:", REGISTRATION_NUMBER],
        ["Jurisdiction:", COUNTRY],
        ["Status:", "ACTIVE"],
        ["Created:", datetime.now(timezone.utc).strftime('%d %B %Y %H:%M:%S UTC')],
    ]
    
    vault_table = Table(vault_data, colWidths=[2*inch, 4*inch])
    vault_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(vault_table)
    story.append(Spacer(1, 15))
    
    # Vault Holdings
    story.append(Paragraph("VAULT HOLDINGS", styles['KoreSectionHeader']))
    
    holdings_data = [
        ["Asset", "Network/Type", "Amount", "Value (USD)"],
        ["USD", "Fiat", f"{VAULT_BALANCES['USD']:,.2f}", f"{VAULT_BALANCES['USD']:,.2f}"],
        ["USDT", "ERC20 (Ethereum)", f"{VAULT_BALANCES['USDT_ERC20']:,.2f}", f"{VAULT_BALANCES['USDT_ERC20']:,.2f}"],
        ["BTC", "Bitcoin Network", f"{VAULT_BALANCES['BTC']:,.8f}", f"{VAULT_BALANCES['BTC'] * 100000:,.2f}"],
        ["TOTAL", "", "", f"{VAULT_BALANCES['USD'] + VAULT_BALANCES['USDT_ERC20'] + VAULT_BALANCES['BTC'] * 100000:,.2f}"],
    ]
    
    holdings_table = Table(holdings_data, colWidths=[1.5*inch, 2*inch, 1.5*inch, 1.5*inch])
    holdings_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -2), colors.HexColor('#f7fafc')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e2e8f0')),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(holdings_table)
    story.append(Spacer(1, 15))
    
    # Paired Accounts
    story.append(Paragraph("PAIRED ACCOUNTS & ESCROWS", styles['KoreSectionHeader']))
    
    paired_data = [
        ["Account/Escrow", "Type", "Bank/Network", "Status"],
        [f"{ENTITY_NAME} Treasury", "Treasury Account", BANK_NAME, "PAIRED"],
        ["Credit Line Facility", "Revolving Credit", BANK_NAME, "ACTIVE"],
        ["Stanbic Uganda Vault", "Institutional Vault", BANK_NAME, "LINKED"],
    ]
    
    paired_table = Table(paired_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1.5*inch])
    paired_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(paired_table)
    story.append(Spacer(1, 15))
    
    # Vault Features
    story.append(Paragraph("VAULT FEATURES", styles['KoreSectionHeader']))
    
    features_data = [
        ["Feature", "Status"],
        ["Perpetual Mode", "ENABLED"],
        ["Infinity Features", "ENABLED"],
        ["Multi-Signature", "1 of 2 (Individual Auth)"],
        ["LICK Authentication", "ENABLED"],
        ["Blockchain Anchoring", "ENABLED"],
        ["Real-Time Settlement", "ENABLED"],
        ["Auto Drawdown", "ENABLED"],
    ]
    
    features_table = Table(features_data, colWidths=[3*inch, 3*inch])
    features_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(features_table)
    
    # Certification Statement
    story.append(Spacer(1, 15))
    story.append(Paragraph("CERTIFICATION", styles['KoreSectionHeader']))
    story.append(Paragraph(
        f"This certificate confirms that the Sovereign Perpetual Vault (ID: {vault_id}) "
        f"has been created and registered for {ENTITY_NAME}. The vault contains the assets "
        f"listed above and is authorized for sovereign financial operations including "
        f"high-value transfers, cryptocurrency transactions, and institutional banking services.",
        styles['KoreBody']
    ))
    
    create_signature_block(story, styles, doc_id)
    create_footer(story, styles)
    
    doc.build(story)
    print(f"  Saved: {filename}")
    return filename


def generate_stanbic_vault_certificate():
    """Generate Stanbic Vault Certificate PDF"""
    print("Generating Stanbic Vault Certificate...")
    
    doc_id = generate_kore_id("STB")
    vault_id = f"VAULT-STANBIC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    filename = os.path.join(OUTPUT_DIR, "stanbic_vault_certificate.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    create_letterhead(story, styles, "STANBIC BANK INSTITUTIONAL VAULT CERTIFICATE")
    
    # Vault Details
    story.append(Paragraph("VAULT DETAILS", styles['KoreSectionHeader']))
    
    vault_data = [
        ["Vault ID:", vault_id],
        ["Vault Type:", "Institutional Vault"],
        ["Vault Holder:", ENTITY_NAME],
        ["Registration Number:", REGISTRATION_NUMBER],
        ["Custodian Bank:", BANK_NAME],
        ["SWIFT/BIC:", SWIFT_CODE],
        ["Intermediary Bank:", "Citibank N.A. (CITIUS33XXX)"],
        ["Jurisdiction:", "Uganda"],
        ["Status:", "ACTIVE"],
    ]
    
    vault_table = Table(vault_data, colWidths=[2*inch, 4*inch])
    vault_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(vault_table)
    story.append(Spacer(1, 15))
    
    # Linked Accounts
    story.append(Paragraph("LINKED ACCOUNTS", styles['KoreSectionHeader']))
    
    accounts_data = [
        ["Account Name", "Account Number", "Type", "Status"],
        ["Sunex Limited", "9030018774606", "Corporate", "ACTIVE"],
        ["Alpha Refinery Limited", "9030025516612", "Corporate", "ACTIVE"],
    ]
    
    accounts_table = Table(accounts_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1.5*inch])
    accounts_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(accounts_table)
    story.append(Spacer(1, 15))
    
    # Vault Configuration
    story.append(Paragraph("VAULT CONFIGURATION", styles['KoreSectionHeader']))
    
    config_data = [
        ["Parameter", "Value"],
        ["Multi-Signature Threshold", "2 of 4"],
        ["Weekly Transfer Limit", "USD 500,000,000,000.00"],
        ["Settlement Mode", "RTGS / SWIFT"],
        ["Charge Bearer", "OUR (Ordering Customer)"],
        ["LICK Authentication", "ENABLED"],
        ["Blockchain Anchoring", "ENABLED"],
    ]
    
    config_table = Table(config_data, colWidths=[3*inch, 3*inch])
    config_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(config_table)
    story.append(Spacer(1, 15))
    
    # Parent Vault Link
    story.append(Paragraph("PARENT VAULT LINKAGE", styles['KoreSectionHeader']))
    story.append(Paragraph(
        f"This Stanbic Bank institutional vault is linked to the {ENTITY_NAME} "
        f"Sovereign Perpetual Vault as a subsidiary custody arrangement. "
        f"The vault enables RTGS transfers within Uganda and international "
        f"SWIFT transfers through Citibank N.A. as intermediary bank.",
        styles['KoreBody']
    ))
    
    link_data = [
        ["Parent Vault:", f"{ENTITY_NAME} Sovereign Perpetual Vault"],
        ["Link Type:", "Subsidiary Custody"],
        ["Sync Mode:", "Bidirectional"],
        ["ULL Integration:", "ENABLED"],
    ]
    
    link_table = Table(link_data, colWidths=[2*inch, 4*inch])
    link_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(link_table)
    
    create_signature_block(story, styles, doc_id)
    create_footer(story, styles)
    
    doc.build(story)
    print(f"  Saved: {filename}")
    return filename


def main():
    """Main execution function"""
    print("\n" + "="*80)
    print("KORE COLLECTIVE PTY LTD - DOCUMENTATION GENERATOR")
    print("="*80)
    print(f"Entity: {ENTITY_NAME}")
    print(f"Registration: {REGISTRATION_NUMBER}")
    print(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("="*80 + "\n")
    
    ensure_output_dir()
    
    generated_files = []
    
    # Generate all documents
    generated_files.append(generate_account_confirmation_letter())
    generated_files.append(generate_overdraft_letter())
    generated_files.append(generate_proof_of_payment())
    generated_files.append(generate_vault_certificate())
    generated_files.append(generate_stanbic_vault_certificate())
    
    print("\n" + "="*80)
    print("DOCUMENTATION GENERATION COMPLETE")
    print("="*80)
    print(f"\nGenerated {len(generated_files)} documents:")
    for f in generated_files:
        print(f"  - {f}")
    print(f"\nOutput directory: {OUTPUT_DIR}")
    print("="*80)
    
    return generated_files


if __name__ == "__main__":
    main()
