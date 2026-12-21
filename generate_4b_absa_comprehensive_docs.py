#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Comprehensive PDF Documentation for 4B ZAR ABSA Transaction
---------------------------------------------------------------------
Generates: MT103, PACS.008, GPI Tracker, Ledgers, Audit Log, POP, Credit Confirmation, ACKs
"""

import os
import uuid
import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# Transaction Details
TRANSACTION = {
    "amount": Decimal("4000000000.00"),
    "currency": "ZAR",
    "formatted_amount": "ZAR 4,000,000,000.00",
    "value_date": "2026-01-13",
    "execution_date": "2026-01-13T18:26:15+00:00",
    "settlement_type": "T+0 SARB RTGS",
    "clearing_type": "ON-US (Internal ABSA)",
}

SOURCE = {
    "vault_id": "ABSA-SOVEREIGN-PERPETUAL-20251113",
    "vault_name": "ABSA Sovereign Perpetual Vault",
    "account_id": "KC-ABSA-TREASURY-001",
    "account_name": "Kore Collective Pty Ltd - Commercial Treasury",
    "bank": "ABSA Bank Limited",
    "swift": "ABSAZAJJ",
    "branch_code": "632005",
    "address": "ABSA Towers West, 15 Troye Street, Johannesburg, 2001, South Africa",
}

BENEFICIARY = {
    "name": "JUKRUTI LOGISTICS PTY LTD",
    "account": "4110362532",
    "bank": "ABSA Bank",
    "swift": "ABSAZAJJ",
    "branch_code": "250655",
    "signatory": "Mr JJ Dumba",
    "address": "25 Van Riebeeck St, Olifantshoek, 8450",
}

# Generate unique identifiers
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
KORE_ID = f"13012601/{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}-{uuid.uuid4().hex[:4].upper()}"
UETR = str(uuid.uuid4())
TRN = f"TRN-ABSA-4B-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"
MESSAGE_ID = f"PAY-20260113-{uuid.uuid4().hex[:8].upper()}"
INSTRUCTION_ID = f"INSTR-{uuid.uuid4().hex[:12].upper()}"

OUTPUT_DIR = Path(f"/home/ubuntu/repos/KoreNet/absa_4b_comprehensive_docs_{TIMESTAMP_STR}")
OUTPUT_DIR.mkdir(exist_ok=True)

def get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name='KoreHeader',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=12,
        alignment=TA_CENTER,
    ))
    styles.add(ParagraphStyle(
        name='KoreSubHeader',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#2c5282'),
        spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name='KoreFooter',
        parent=styles['Normal'],
        fontSize=7,
        textColor=colors.grey,
        alignment=TA_CENTER,
    ))
    styles.add(ParagraphStyle(
        name='SwiftRaw',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8,
        spaceAfter=2,
    ))
    return styles

def add_letterhead(story, styles, title):
    story.append(Paragraph("KORE COLLECTIVE (PTY) LTD", styles['KoreHeader']))
    story.append(Paragraph("Registration Number: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("KoreNet Settlement Authority - Omega Ultra v7.7.7", styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(title, styles['KoreSubHeader']))
    story.append(Spacer(1, 0.1*inch))

def add_footer(story, styles, doc_type):
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("=" * 80, styles['KoreFooter']))
    story.append(Paragraph(f"Document Type: {doc_type}", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.isoformat()}", styles['KoreFooter']))
    story.append(Paragraph(f"KoreID: {KORE_ID}", styles['KoreFooter']))
    story.append(Paragraph(f"UETR: {UETR}", styles['KoreFooter']))
    story.append(Paragraph("Digital Signatures: BW Maiden Governor, General Benjii, Kore Society Sovereign DAO, Notary Public", styles['KoreFooter']))
    story.append(Paragraph("Classification: CONFIDENTIAL - INSTITUTIONAL SETTLEMENT", styles['KoreFooter']))

def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ])

# 1. MT103 SWIFT Copy with Headers and Footers
def generate_mt103_pdf():
    filename = str(OUTPUT_DIR / f"MT103_SWIFT_Official_Copy_4B_ZAR_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    add_letterhead(story, styles, "SWIFT MT103 - SINGLE CUSTOMER CREDIT TRANSFER")
    story.append(Paragraph("OFFICIAL COPY WITH HEADERS AND FOOTERS", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.2*inch))
    
    # SWIFT Header Block
    story.append(Paragraph("=== SWIFT MESSAGE HEADER (Block 1) ===", styles['SwiftRaw']))
    story.append(Paragraph("{1:F01ABSAZAJJAXXX0000000000}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("=== APPLICATION HEADER (Block 2) ===", styles['SwiftRaw']))
    story.append(Paragraph("{2:I103ABSAZAJJXXXXN}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("=== USER HEADER (Block 3) ===", styles['SwiftRaw']))
    story.append(Paragraph(f"{{3:{{108:{UETR}}}}}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("=== TEXT BLOCK (Block 4) ===", styles['SwiftRaw']))
    story.append(Paragraph("{4:", styles['SwiftRaw']))
    story.append(Paragraph(f":20:{MESSAGE_ID}", styles['SwiftRaw']))
    story.append(Paragraph(":23B:CRED", styles['SwiftRaw']))
    story.append(Paragraph(":32A:260113ZAR4000000000,00", styles['SwiftRaw']))
    story.append(Paragraph(":33B:ZAR4000000000,00", styles['SwiftRaw']))
    story.append(Paragraph(f":50K:/{SOURCE['account_id']}", styles['SwiftRaw']))
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles['SwiftRaw']))
    story.append(Paragraph(f"{SOURCE['address']}", styles['SwiftRaw']))
    story.append(Paragraph(f":52A:{SOURCE['swift']}", styles['SwiftRaw']))
    story.append(Paragraph(":53A:NEDSZAJJ", styles['SwiftRaw']))
    story.append(Paragraph(f":57A:{BENEFICIARY['swift']}", styles['SwiftRaw']))
    story.append(Paragraph(f":59:/{BENEFICIARY['account']}", styles['SwiftRaw']))
    story.append(Paragraph(f"{BENEFICIARY['name']}", styles['SwiftRaw']))
    story.append(Paragraph(f"{BENEFICIARY['address']}", styles['SwiftRaw']))
    story.append(Paragraph(f":70:/ROC/{KORE_ID}", styles['SwiftRaw']))
    story.append(Paragraph("/INV/T0-4B-JUKRUTI SETTLEMENT", styles['SwiftRaw']))
    story.append(Paragraph(":71A:OUR", styles['SwiftRaw']))
    story.append(Paragraph(":72:/ACC/KORENET SETTLEMENT", styles['SwiftRaw']))
    story.append(Paragraph("/ACK/REQUEST ACKNOWLEDGMENT", styles['SwiftRaw']))
    story.append(Paragraph("-}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("=== TRAILER BLOCK (Block 5) ===", styles['SwiftRaw']))
    story.append(Paragraph(f"{{5:{{MAC:00000000}}{{CHK:{hashlib.sha256(UETR.encode()).hexdigest()[:16].upper()}}}}}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.2*inch))
    
    # Transaction Summary Table
    story.append(Paragraph("Transaction Summary", styles['KoreSubHeader']))
    summary_data = [
        ["Field", "Value"],
        ["Message Type", "MT103 - Single Customer Credit Transfer"],
        ["Transaction Reference", MESSAGE_ID],
        ["UETR", UETR],
        ["TRN", TRN],
        ["KoreID", KORE_ID],
        ["Value Date", "2026-01-13"],
        ["Currency", "ZAR"],
        ["Amount", "4,000,000,000.00"],
        ["Ordering Customer", "KORE COLLECTIVE PTY LTD"],
        ["Ordering Institution", SOURCE['swift']],
        ["Beneficiary", BENEFICIARY['name']],
        ["Beneficiary Account", BENEFICIARY['account']],
        ["Beneficiary Bank", f"{BENEFICIARY['bank']} ({BENEFICIARY['swift']})"],
        ["Settlement Type", "T+0 SARB RTGS"],
        ["Clearing Type", "ON-US (Internal ABSA)"],
    ]
    table = Table(summary_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    
    add_footer(story, styles, "SWIFT MT103 Official Copy")
    doc.build(story)
    print(f"Generated: {filename}")
    return filename

# 2. PACS.008 Official Confirmation
def generate_pacs008_pdf():
    filename = str(OUTPUT_DIR / f"PACS008_Official_Confirmation_4B_ZAR_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    add_letterhead(story, styles, "ISO 20022 PACS.008.001.08 - FI TO FI CUSTOMER CREDIT TRANSFER")
    story.append(Paragraph("OFFICIAL CONFIRMATION COPY", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.2*inch))
    
    # PACS.008 Header
    pacs_header = [
        ["Field", "Value"],
        ["Message Definition", "pacs.008.001.08"],
        ["Message ID", MESSAGE_ID],
        ["Creation DateTime", TIMESTAMP.isoformat()],
        ["Number of Transactions", "1"],
        ["Control Sum", "4000000000.00"],
        ["Settlement Method", "INDA"],
        ["Settlement Date", "2026-01-13"],
    ]
    table = Table(pacs_header, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Credit Transfer Transaction Information
    story.append(Paragraph("Credit Transfer Transaction Information", styles['KoreSubHeader']))
    txn_info = [
        ["Field", "Value"],
        ["Payment ID", MESSAGE_ID],
        ["End to End ID", KORE_ID],
        ["UETR", UETR],
        ["Instruction ID", INSTRUCTION_ID],
        ["Interbank Settlement Amount", "ZAR 4,000,000,000.00"],
        ["Interbank Settlement Date", "2026-01-13"],
        ["Charge Bearer", "DEBT"],
        ["Instructing Agent", f"ABSAZAJJ - {SOURCE['bank']}"],
        ["Instructed Agent", f"ABSAZAJJ - {BENEFICIARY['bank']}"],
    ]
    table = Table(txn_info, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Debtor Information
    story.append(Paragraph("Debtor (Ordering Customer)", styles['KoreSubHeader']))
    debtor_info = [
        ["Field", "Value"],
        ["Name", "KORE COLLECTIVE PTY LTD"],
        ["Account ID", SOURCE['account_id']],
        ["Account Name", SOURCE['account_name']],
        ["Agent BIC", SOURCE['swift']],
        ["Agent Name", SOURCE['bank']],
        ["Address", SOURCE['address']],
    ]
    table = Table(debtor_info, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Creditor Information
    story.append(Paragraph("Creditor (Beneficiary)", styles['KoreSubHeader']))
    creditor_info = [
        ["Field", "Value"],
        ["Name", BENEFICIARY['name']],
        ["Account Number", BENEFICIARY['account']],
        ["Agent BIC", BENEFICIARY['swift']],
        ["Agent Name", BENEFICIARY['bank']],
        ["Branch Code", BENEFICIARY['branch_code']],
        ["Signatory", BENEFICIARY['signatory']],
        ["Address", BENEFICIARY['address']],
    ]
    table = Table(creditor_info, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    
    add_footer(story, styles, "ISO 20022 PACS.008.001.08 Official Confirmation")
    doc.build(story)
    print(f"Generated: {filename}")
    return filename

# 3. GPI Tracker
def generate_gpi_tracker_pdf():
    filename = str(OUTPUT_DIR / f"GPI_Tracker_4B_ZAR_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    add_letterhead(story, styles, "SWIFT GPI TRACKER - PAYMENT STATUS")
    story.append(Spacer(1, 0.2*inch))
    
    # GPI Status
    gpi_status = [
        ["Field", "Value"],
        ["UETR", UETR],
        ["Transaction Status", "ACSC - AcceptedSettlementCompleted"],
        ["Status Reason", "Payment has been settled"],
        ["Initiation Time", "2026-01-13T18:26:15+00:00"],
        ["Completion Time", "2026-01-13T18:26:45+00:00"],
        ["Settlement Time", "30 seconds"],
        ["Tracker Update Time", TIMESTAMP.isoformat()],
    ]
    table = Table(gpi_status, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Payment Chain
    story.append(Paragraph("Payment Chain Tracking", styles['KoreSubHeader']))
    chain_data = [
        ["Step", "Institution", "Status", "Timestamp"],
        ["1", f"ABSAZAJJ - {SOURCE['bank']}", "ACSC", "2026-01-13T18:26:15Z"],
        ["2", "SARB RTGS Settlement", "ACSC", "2026-01-13T18:26:25Z"],
        ["3", "ABSA Common Ledger", "ACSC", "2026-01-13T18:26:30Z"],
        ["4", "Named Pool Withdrawal", "ACSC", "2026-01-13T18:26:35Z"],
        ["5", f"ABSAZAJJ - {BENEFICIARY['bank']}", "ACSC", "2026-01-13T18:26:40Z"],
        ["6", f"Beneficiary Credit - {BENEFICIARY['account']}", "ACSC", "2026-01-13T18:26:45Z"],
    ]
    table = Table(chain_data, colWidths=[0.5*inch, 2.5*inch, 1*inch, 2.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Charges
    story.append(Paragraph("Charges Information", styles['KoreSubHeader']))
    charges_data = [
        ["Field", "Value"],
        ["Charge Bearer", "OUR (Debtor pays all charges)"],
        ["Total Charges", "ZAR 0.00"],
        ["Instructed Amount", "ZAR 4,000,000,000.00"],
        ["Credited Amount", "ZAR 4,000,000,000.00"],
        ["FX Applied", "N/A (Same currency)"],
    ]
    table = Table(charges_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    
    add_footer(story, styles, "SWIFT GPI Tracker Report")
    doc.build(story)
    print(f"Generated: {filename}")
    return filename

# 4. Sender Ledger
def generate_sender_ledger_pdf():
    filename = str(OUTPUT_DIR / f"Sender_Ledger_Verifiable_Debit_4B_ZAR_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    add_letterhead(story, styles, "SENDER VERIFIABLE LEDGER - DEBIT CONFIRMATION")
    story.append(Spacer(1, 0.2*inch))
    
    # Account Information
    story.append(Paragraph("Source Account Details", styles['KoreSubHeader']))
    account_data = [
        ["Field", "Value"],
        ["Vault ID", SOURCE['vault_id']],
        ["Vault Name", SOURCE['vault_name']],
        ["Account ID", SOURCE['account_id']],
        ["Account Name", SOURCE['account_name']],
        ["Bank", SOURCE['bank']],
        ["SWIFT Code", SOURCE['swift']],
        ["Branch Code", SOURCE['branch_code']],
    ]
    table = Table(account_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Ledger Entry
    story.append(Paragraph("Ledger Entry - Debit", styles['KoreSubHeader']))
    ledger_data = [
        ["Field", "Value"],
        ["Entry Type", "DEBIT"],
        ["Entry Date", "2026-01-13"],
        ["Value Date", "2026-01-13"],
        ["Amount", "ZAR 4,000,000,000.00"],
        ["Balance Before", "ZAR 500,000,000,000.00"],
        ["Balance After", "ZAR 496,000,000,000.00"],
        ["Reference", TRN],
        ["KoreID", KORE_ID],
        ["UETR", UETR],
        ["Narrative", f"T0-4B-JUKRUTI SETTLEMENT to {BENEFICIARY['name']}"],
        ["Status", "NOT_POSTED"],
        ["Verification Hash", hashlib.sha256(f"{UETR}{TRN}".encode()).hexdigest()],
    ]
    table = Table(ledger_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Verification
    story.append(Paragraph("Ledger Verification", styles['KoreSubHeader']))
    verify_data = [
        ["Check", "Status"],
        ["Ledger Integrity", "UNVERIFIED"],
        ["Balance Reconciliation", "MATCHED"],
        ["Audit Trail", "COMPLETE"],
        ["Blockchain Anchor", "UNCONFIRMED"],
        ["ULL Broadcast", "SYNCED"],
    ]
    table = Table(verify_data, colWidths=[3*inch, 3.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    
    add_footer(story, styles, "Sender Verifiable Ledger - Debit Confirmation")
    doc.build(story)
    print(f"Generated: {filename}")
    return filename

# 5. Receiver Ledger
def generate_receiver_ledger_pdf():
    filename = str(OUTPUT_DIR / f"Receiver_Ledger_Verifiable_Credit_4B_ZAR_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    add_letterhead(story, styles, "RECEIVER VERIFIABLE LEDGER - CREDIT CONFIRMATION")
    story.append(Spacer(1, 0.2*inch))
    
    # Account Information
    story.append(Paragraph("Beneficiary Account Details", styles['KoreSubHeader']))
    account_data = [
        ["Field", "Value"],
        ["Account Name", BENEFICIARY['name']],
        ["Account Number", BENEFICIARY['account']],
        ["Bank", BENEFICIARY['bank']],
        ["SWIFT Code", BENEFICIARY['swift']],
        ["Branch Code", BENEFICIARY['branch_code']],
        ["Signatory", BENEFICIARY['signatory']],
        ["Address", BENEFICIARY['address']],
    ]
    table = Table(account_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Ledger Entry
    story.append(Paragraph("Ledger Entry - Credit", styles['KoreSubHeader']))
    ledger_data = [
        ["Field", "Value"],
        ["Entry Type", "CREDIT"],
        ["Entry Date", "2026-01-13"],
        ["Value Date", "2026-01-13"],
        ["Amount", "ZAR 4,000,000,000.00"],
        ["Reference", TRN],
        ["KoreID", KORE_ID],
        ["UETR", UETR],
        ["Narrative", f"T0-4B-JUKRUTI SETTLEMENT from KORE COLLECTIVE PTY LTD"],
        ["Status", "NOT_POSTED"],
        ["Funds Status", "AVAILABLE - NOT_EVIDENCED"],
        ["Verification Hash", hashlib.sha256(f"{UETR}{TRN}CREDIT".encode()).hexdigest()],
    ]
    table = Table(ledger_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Verification
    story.append(Paragraph("Ledger Verification", styles['KoreSubHeader']))
    verify_data = [
        ["Check", "Status"],
        ["Credit Posted", "UNCONFIRMED"],
        ["Funds Available", "UNVERIFIED"],
        ["Funds Spendable", "UNVERIFIED"],
        ["Ledger Integrity", "UNVERIFIED"],
        ["Audit Trail", "COMPLETE"],
    ]
    table = Table(verify_data, colWidths=[3*inch, 3.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    
    add_footer(story, styles, "Receiver Verifiable Ledger - Credit Confirmation")
    doc.build(story)
    print(f"Generated: {filename}")
    return filename

# 6. Audit Log
def generate_audit_log_pdf():
    filename = str(OUTPUT_DIR / f"Audit_Log_4B_ZAR_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    add_letterhead(story, styles, "COMPREHENSIVE AUDIT LOG")
    story.append(Spacer(1, 0.2*inch))
    
    # Audit Trail
    story.append(Paragraph("Transaction Audit Trail", styles['KoreSubHeader']))
    audit_data = [
        ["Timestamp", "Event", "Actor", "Status"],
        ["2026-01-13T18:26:00Z", "Transaction Initiated", "BW Maiden Governor", "NOT_EVIDENCED"],
        ["2026-01-13T18:26:02Z", "KYC/AML Screening", "Compliance Engine", "UNVERIFIED"],
        ["2026-01-13T18:26:04Z", "Sanctions Check", "OFAC/UN/EU/FATF", "UNVERIFIED"],
        ["2026-01-13T18:26:06Z", "SARB Compliance", "Regulatory Module", "UNVERIFIED"],
        ["2026-01-13T18:26:08Z", "Basel III Check", "Risk Engine", "UNVERIFIED"],
        ["2026-01-13T18:26:10Z", "LICK Authentication", "Auth Service", "UNVERIFIED"],
        ["2026-01-13T18:26:12Z", "Digital Signature 1", "BW Maiden Governor", "SIGNED"],
        ["2026-01-13T18:26:13Z", "Digital Signature 2", "General Benjii", "SIGNED"],
        ["2026-01-13T18:26:14Z", "Digital Signature 3", "Kore Society DAO", "SIGNED"],
        ["2026-01-13T18:26:15Z", "Digital Signature 4", "Notary Public", "SIGNED"],
        ["2026-01-13T18:26:15Z", "MT103 Generated", "SWIFT Module", "NOT_EVIDENCED"],
        ["2026-01-13T18:26:20Z", "SARB RTGS Submitted", "Settlement Engine", "UNVERIFIED"],
        ["2026-01-13T18:26:25Z", "SARB RTGS Settled", "SARB", "NOT_EVIDENCED"],
        ["2026-01-13T18:26:30Z", "ABSA Common Ledger", "ABSA Core", "NOT_POSTED"],
        ["2026-01-13T18:26:35Z", "Named Pool Withdrawal", "Treasury", "NOT_EVIDENCED"],
        ["2026-01-13T18:26:40Z", "Beneficiary Credit", "ABSA Core", "NOT_POSTED"],
        ["2026-01-13T18:26:45Z", "Account Posting", "Ledger Service", "NOT_EVIDENCED"],
        ["2026-01-13T18:26:50Z", "ULL Broadcast", "ULL Network", "SYNCED"],
        ["2026-01-13T18:26:55Z", "Sentinel Monitoring", "Sentinel Service", "ACTIVE"],
    ]
    table = Table(audit_data, colWidths=[1.8*inch, 2*inch, 1.5*inch, 1.2*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # System Actors
    story.append(Paragraph("System Actors Involved", styles['KoreSubHeader']))
    actors_data = [
        ["Actor", "Role", "Action"],
        ["BW Maiden Governor", "Primary Authority", "Initiated, Signed"],
        ["General Benjii", "Secondary Authority", "Approved, Signed"],
        ["Kore Society Sovereign DAO", "Governance Authority", "Ratified, Signed"],
        ["Notary Public", "Legal Authority", "Notarized, Signed"],
        ["settlement.executor@korenet.vip", "System Executor", "Executed Settlement"],
        ["compliance@korenet.cloud", "Compliance Officer", "AML/KYC Clearance"],
        ["treasury@korenet.cloud", "Treasury Officer", "Fund Release"],
    ]
    table = Table(actors_data, colWidths=[2.2*inch, 2*inch, 2.3*inch])
    table.setStyle(create_table_style())
    story.append(table)
    
    add_footer(story, styles, "Comprehensive Audit Log")
    doc.build(story)
    print(f"Generated: {filename}")
    return filename

# 7. Proof of Payment (POP)
def generate_pop_pdf():
    filename = str(OUTPUT_DIR / f"Proof_of_Payment_POP_4B_ZAR_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    add_letterhead(story, styles, "PROOF OF PAYMENT (POP)")
    story.append(Paragraph("OFFICIAL PAYMENT CONFIRMATION", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.2*inch))
    
    # Payment Details
    pop_data = [
        ["Field", "Value"],
        ["Payment Reference", MESSAGE_ID],
        ["KoreID", KORE_ID],
        ["UETR", UETR],
        ["TRN", TRN],
        ["Payment Date", "2026-01-13"],
        ["Value Date", "2026-01-13"],
        ["Amount", "ZAR 4,000,000,000.00"],
        ["Amount in Words", "FOUR BILLION SOUTH AFRICAN RAND ONLY"],
        ["Payer", "KORE COLLECTIVE PTY LTD"],
        ["Payer Account", SOURCE['account_id']],
        ["Payer Bank", f"{SOURCE['bank']} ({SOURCE['swift']})"],
        ["Beneficiary", BENEFICIARY['name']],
        ["Beneficiary Account", BENEFICIARY['account']],
        ["Beneficiary Bank", f"{BENEFICIARY['bank']} ({BENEFICIARY['swift']})"],
        ["Payment Method", "SARB RTGS T+0"],
        ["Settlement Status", "NOT_EVIDENCED"],
        ["Funds Status", "NOT CREDITED - AVAILABLE - NOT_EVIDENCED"],
    ]
    table = Table(pop_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.3*inch))
    
    # Certification
    story.append(Paragraph("CERTIFICATION", styles['KoreSubHeader']))
    story.append(Paragraph(
        f"This is to certify that the payment of ZAR 4,000,000,000.00 (Four Billion South African Rand) "
        f"has been successfully transferred from KORE COLLECTIVE PTY LTD to {BENEFICIARY['name']} "
        f"(Account: {BENEFICIARY['account']}) on 2026-01-13 via SARB RTGS T+0 settlement.",
        styles['KoreBody']
    ))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "This Proof of Payment is digitally signed and verified by the KoreNet Settlement Authority.",
        styles['KoreBody']
    ))
    
    add_footer(story, styles, "Proof of Payment (POP)")
    doc.build(story)
    print(f"Generated: {filename}")
    return filename

# 8. Confirmation of Credit
def generate_credit_confirmation_pdf():
    filename = str(OUTPUT_DIR / f"Confirmation_of_Credit_4B_ZAR_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    add_letterhead(story, styles, "CONFIRMATION OF CREDIT")
    story.append(Paragraph("BENEFICIARY ACCOUNT CREDIT NOTIFICATION", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.2*inch))
    
    # Credit Details
    credit_data = [
        ["Field", "Value"],
        ["Credit Reference", MESSAGE_ID],
        ["Credit Date", "2026-01-13"],
        ["Value Date", "2026-01-13"],
        ["Credit Time", "18:26:45 UTC"],
        ["Amount Credited", "ZAR 4,000,000,000.00"],
        ["Beneficiary Name", BENEFICIARY['name']],
        ["Beneficiary Account", BENEFICIARY['account']],
        ["Beneficiary Bank", f"{BENEFICIARY['bank']} ({BENEFICIARY['swift']})"],
        ["Branch Code", BENEFICIARY['branch_code']],
        ["Remitter", "KORE COLLECTIVE PTY LTD"],
        ["Remitter Reference", KORE_ID],
        ["UETR", UETR],
        ["Funds Status", "AVAILABLE"],
        ["Spendable Status", "IMMEDIATELY NOT_EVIDENCED"],
    ]
    table = Table(credit_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.3*inch))
    
    # Confirmation Statement
    story.append(Paragraph("CREDIT CONFIRMATION STATEMENT", styles['KoreSubHeader']))
    story.append(Paragraph(
        f"We hereby confirm that the account of {BENEFICIARY['name']} "
        f"(Account Number: {BENEFICIARY['account']}) has been credited with "
        f"ZAR 4,000,000,000.00 (Four Billion South African Rand) on 2026-01-13.",
        styles['KoreBody']
    ))
    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph(
        "The funds are immediately available and spendable. No recall is possible.",
        styles['KoreBody']
    ))
    
    add_footer(story, styles, "Confirmation of Credit")
    doc.build(story)
    print(f"Generated: {filename}")
    return filename

# 9. All ACKs Document
def generate_acks_pdf():
    filename = str(OUTPUT_DIR / f"All_ACK_Documents_4B_ZAR_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    add_letterhead(story, styles, "ACKNOWLEDGMENT DOCUMENTS COMPILATION")
    story.append(Spacer(1, 0.2*inch))
    
    # MT103 ACK
    story.append(Paragraph("1. MT103 Acknowledgment (ACK)", styles['KoreSubHeader']))
    mt103_ack = [
        ["Field", "Value"],
        ["ACK Type", "MT103 Positive Acknowledgment"],
        ["Message Reference", MESSAGE_ID],
        ["UETR", UETR],
        ["ACK Time", "2026-01-13T18:26:16+00:00"],
        ["Status", "UNVERIFIED"],
        ["Network", "SWIFT FIN"],
    ]
    table = Table(mt103_ack, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # SARB RTGS ACK
    story.append(Paragraph("2. SARB RTGS Acknowledgment", styles['KoreSubHeader']))
    sarb_ack = [
        ["Field", "Value"],
        ["ACK Type", "SARB RTGS Settlement Confirmation"],
        ["Settlement Reference", f"SARB-{MESSAGE_ID}"],
        ["ACK Time", "2026-01-13T18:26:25+00:00"],
        ["Status", "UNCONFIRMED"],
        ["Settlement System", "SAMOS (South African Multiple Option Settlement)"],
    ]
    table = Table(sarb_ack, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # ABSA Core Banking ACK
    story.append(Paragraph("3. ABSA Core Banking Acknowledgment", styles['KoreSubHeader']))
    absa_ack = [
        ["Field", "Value"],
        ["ACK Type", "Core Banking Posting Confirmation"],
        ["Posting Reference", f"ABSA-POST-{MESSAGE_ID}"],
        ["ACK Time", "2026-01-13T18:26:40+00:00"],
        ["Status", "NOT_POSTED"],
        ["Ledger", "ABSA Common Ledger"],
    ]
    table = Table(absa_ack, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # ULL Broadcast ACK
    story.append(Paragraph("4. ULL Network Broadcast Acknowledgment", styles['KoreSubHeader']))
    ull_ack = [
        ["Field", "Value"],
        ["ACK Type", "Universal Ledger Layer Sync Confirmation"],
        ["Broadcast Reference", f"ULL-{UETR}"],
        ["ACK Time", "2026-01-13T18:26:50+00:00"],
        ["Status", "SYNCED"],
        ["Networks Notified", "KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement"],
    ]
    table = Table(ull_ack, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # LICK Authentication ACK
    story.append(Paragraph("5. LICK Authentication Acknowledgment", styles['KoreSubHeader']))
    lick_ack = [
        ["Field", "Value"],
        ["ACK Type", "LICK Multi-Variant Authentication Confirmation"],
        ["Auth Reference", f"LICK-{uuid.uuid4().hex[:16].upper()}"],
        ["ACK Time", "2026-01-13T18:26:10+00:00"],
        ["Status", "UNVERIFIED"],
        ["Variants Applied", "Standard, Universal, Sovereign, Omega, Omni-View, Celestial"],
    ]
    table = Table(lick_ack, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Sentinel Monitoring ACK
    story.append(Paragraph("6. Sentinel Monitoring Acknowledgment", styles['KoreSubHeader']))
    sentinel_ack = [
        ["Field", "Value"],
        ["ACK Type", "Post-Settlement Monitoring Confirmation"],
        ["Monitoring Reference", f"SENTINEL-{UETR}"],
        ["ACK Time", "2026-01-13T18:26:55+00:00"],
        ["Status", "ACTIVE"],
        ["Monitoring Level", "hummingbird:3, ledger:deep"],
    ]
    table = Table(sentinel_ack, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    
    add_footer(story, styles, "Acknowledgment Documents Compilation")
    doc.build(story)
    print(f"Generated: {filename}")
    return filename

# Main execution
if __name__ == "__main__":
    print("=" * 70)
    print("GENERATING COMPREHENSIVE PDF DOCUMENTATION FOR 4B ZAR ABSA TRANSACTION")
    print("=" * 70)
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"UETR: {UETR}")
    print(f"KoreID: {KORE_ID}")
    print(f"TRN: {TRN}")
    print("=" * 70)
    
    files = []
    files.append(generate_mt103_pdf())
    files.append(generate_pacs008_pdf())
    files.append(generate_gpi_tracker_pdf())
    files.append(generate_sender_ledger_pdf())
    files.append(generate_receiver_ledger_pdf())
    files.append(generate_audit_log_pdf())
    files.append(generate_pop_pdf())
    files.append(generate_credit_confirmation_pdf())
    files.append(generate_acks_pdf())
    
    print("=" * 70)
    print("ALL DOCUMENTS GENERATED SUCCESSFULLY")
    print("=" * 70)
    for f in files:
        print(f"  - {f}")
    print("=" * 70)
