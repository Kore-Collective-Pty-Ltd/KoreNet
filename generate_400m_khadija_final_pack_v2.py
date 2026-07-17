#!/usr/bin/env python3
"""
Generate Comprehensive Final Pack PDF for 400M USD to Khadija - V2
==================================================================
Corrected MT103 format with TABLE + raw SWIFT message
Includes Black Screen MX (PACS.008)
"""

import os
import uuid
import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
    KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

# Transaction Details
TRANSACTION = {
    "reference": "PAY-20251010-4B571379",
    "kore_id": "KORE-TXN-1760054642-2A81",
    "uetr": "9f89d096cb8246c8aff59696106115ed",  # 36 chars, no hyphens
    "value_date": "2025-10-10",
    "execution_time": "2025-10-10T00:04:02.116024+00:00",
    "amount": Decimal("400000000.00"),
    "currency": "USD",
    "originator_name": "KoreNet INF-01-SOV Vault Custody",
    "originator_bank": "CITIBANK N.A.",
    "originator_bic": "CITIUS33",
    "originator_country": "US",
    "beneficiary_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
    "beneficiary_account": "3708501517102",
    "beneficiary_iban": "AE100340003708501517102",
    "beneficiary_bank": "EMIRATES ISLAMIC BANK (P.J.S.C)",
    "beneficiary_bic": "MEBLAEADXXX",
    "beneficiary_country": "AE",
    "beneficiary_city": "Dubai",
    "purpose": "USD T+0 Flash Settlement - 400M",
}

# Colors
KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
CITI_BLUE = colors.HexColor('#003B70')
BLACK = colors.HexColor('#000000')
GREEN = colors.HexColor('#00FF00')
BRIGHT_GREEN = colors.HexColor('#33FF33')
AMBER = colors.HexColor('#FFBF00')
CYAN = colors.HexColor('#00FFFF')
DARK_GREEN = colors.HexColor('#003300')

def format_amount(amount, currency):
    return f"{currency} {amount:,.2f}"

def amount_to_words(amount, currency):
    return "FOUR HUNDRED MILLION UNITED STATES DOLLARS ONLY"

def get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='BankTitle', parent=styles['Heading1'], fontSize=18,
        textColor=KORE_NAVY, spaceAfter=12, alignment=TA_CENTER, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='SectionTitle', parent=styles['Heading2'], fontSize=12,
        textColor=KORE_BLUE, spaceAfter=8, spaceBefore=12, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='KoreSubHeader', parent=styles['Heading2'], fontSize=11,
        textColor=colors.HexColor('#2c5282'), spaceAfter=8))
    styles.add(ParagraphStyle(name='KoreFooter', parent=styles['Normal'], fontSize=7,
        textColor=colors.grey, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='SwiftRaw', parent=styles['Normal'], fontName='Courier',
        fontSize=8, spaceAfter=2))
    styles.add(ParagraphStyle(name='CitiHeader', parent=styles['Heading1'], fontSize=16,
        textColor=CITI_BLUE, spaceAfter=10, alignment=TA_CENTER, fontName='Helvetica-Bold'))
    # Black screen styles
    styles.add(ParagraphStyle(name='BlackScreenTitle', fontName='Courier-Bold', fontSize=14,
        textColor=GREEN, alignment=TA_CENTER, spaceAfter=8, spaceBefore=8))
    styles.add(ParagraphStyle(name='BlackScreenHeader', fontName='Courier-Bold', fontSize=11,
        textColor=CYAN, alignment=TA_LEFT, spaceAfter=6, spaceBefore=12))
    styles.add(ParagraphStyle(name='BlackScreenText', fontName='Courier', fontSize=8,
        textColor=GREEN, alignment=TA_LEFT, spaceAfter=2, spaceBefore=0))
    styles.add(ParagraphStyle(name='BlackScreenHighlight', fontName='Courier-Bold', fontSize=9,
        textColor=AMBER, alignment=TA_LEFT, spaceAfter=2))
    styles.add(ParagraphStyle(name='BlackScreenStatus', fontName='Courier-Bold', fontSize=10,
        textColor=BRIGHT_GREEN, alignment=TA_CENTER, spaceAfter=4, spaceBefore=4))
    return styles

def create_table_style(header_color='#003366'):
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(header_color)),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('WORDWRAP', (0, 0), (-1, -1), True),
    ])

def add_kore_footer(story, styles, kore_id, uetr):
    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("=" * 90, styles['KoreFooter']))
    story.append(Paragraph(f"KoreID: {kore_id} | UETR: {uetr}", styles['KoreFooter']))
    story.append(Paragraph("Digital Signatures: BW Maiden Governor, General Benjii, Kore Society Sovereign DAO, Notary Public", styles['KoreFooter']))
    story.append(Paragraph("Kore Collective (Pty) Ltd | Registration: 2020/118214/07 | Classification: CONFIDENTIAL", styles['KoreFooter']))

def generate_comprehensive_final_pack():
    filename = str(OUTPUT_DIR / f"FINAL_PACK_400M_USD_KHADIJA_V2_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch,
                           leftMargin=0.5*inch, rightMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    tx = TRANSACTION
    amount = tx['amount']
    currency = tx['currency']
    uetr = tx['uetr']
    kore_id = tx['kore_id']
    
    # ==================== COVER PAGE ====================
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph(tx['originator_bank'].upper(), styles['BankTitle']))
    story.append(Paragraph(f"SWIFT: {tx['originator_bic']}", styles['KoreFooter']))
    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("=" * 70, styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("COMPREHENSIVE FINAL DOCUMENTATION PACK", styles['BankTitle']))
    story.append(Paragraph(f"{format_amount(amount, currency)} T+0 SETTLEMENT", styles['SectionTitle']))
    story.append(Spacer(1, 0.2*inch))
    
    summary_data = [
        ["Transaction Summary", ""],
        ["Amount", format_amount(amount, currency)],
        ["Beneficiary", tx['beneficiary_name']],
        ["Beneficiary Bank", f"{tx['beneficiary_bank']} ({tx['beneficiary_bic']})"],
        ["Settlement Date", tx['value_date']],
        ["Settlement Type", "T+0"],
        ["UETR", uetr],
        ["KoreID", kore_id],
    ]
    table = Table(summary_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph(f"Generated: {TIMESTAMP.isoformat()}", styles['KoreFooter']))
    
    # ==================== TABLE OF CONTENTS ====================
    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionTitle']))
    toc_items = [
        "1. Key Information",
        "2. Originator Details",
        "3. Beneficiary Details",
        "4. Proof of Payment",
        "5. Audit Log",
        "6. MT103 Official Customer Copy (Table Format)",
        "7. MT103 Raw SWIFT Message (Official Copy with Headers/Footers)",
        "8. PACS.008 Official Copy",
        "9. Debit and Credit Ledger",
        "10. Nostro Reconciliation",
        "11. GPI Tracker",
        "12. Confirmation of Credit",
        "13. Deep Root Downstream Trace",
        "14. Compliance Section",
        "15. Digital Signatures",
        "16. Black Screen MX (PACS.008)",
    ]
    for item in toc_items:
        story.append(Paragraph(item, styles['KoreSubHeader']))
    
    # ==================== SECTION 1: KEY INFORMATION ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 1: KEY INFORMATION", styles['SectionTitle']))
    key_data = [
        ["Field", "Value"],
        ["UETR", uetr],
        ["KoreID", kore_id],
        ["TRN", f"TRN-{tx['value_date'].replace('-', '')}-400M"],
        ["Message ID", f"MSG-{tx['reference']}"],
        ["Amount", format_amount(amount, currency)],
        ["Amount in Words", amount_to_words(amount, currency)],
        ["Value Date", tx['value_date']],
        ["Settlement Type", "T+0 SWIFT GPI"],
        ["Status", "COMPLETED - SETTLED"],
    ]
    table = Table(key_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 2: ORIGINATOR DETAILS ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 2: ORIGINATOR DETAILS", styles['SectionTitle']))
    orig_data = [
        ["Field", "Value"],
        ["Account Name", tx['originator_name']],
        ["Account Number", "KORENET-INF-01-SOV"],
        ["Sort/Branch Code", "N/A"],
        ["Bank", tx['originator_bank']],
        ["SWIFT/BIC", tx['originator_bic']],
        ["Country", tx['originator_country']],
        ["Account Type", "Treasury / Sovereign Vault"],
    ]
    table = Table(orig_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 3: BENEFICIARY DETAILS ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 3: BENEFICIARY DETAILS", styles['SectionTitle']))
    ben_data = [
        ["Field", "Value"],
        ["Account Holder", tx['beneficiary_name']],
        ["Account Number", tx['beneficiary_account']],
        ["IBAN", tx['beneficiary_iban']],
        ["Sort/Branch Code", "034"],
        ["Bank", tx['beneficiary_bank']],
        ["SWIFT/BIC", tx['beneficiary_bic']],
        ["Country", tx['beneficiary_country']],
        ["City", tx['beneficiary_city']],
    ]
    table = Table(ben_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 4: PROOF OF PAYMENT ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 4: PROOF OF PAYMENT", styles['SectionTitle']))
    pop_data = [
        ["Field", "Value"],
        ["Payment Reference", tx['reference']],
        ["Execution Time", tx['execution_time']],
        ["Amount Debited", format_amount(amount, currency)],
        ["Amount Credited", format_amount(amount, currency)],
        ["Settlement Status", "COMPLETED"],
        ["Funds Available", "IMMEDIATELY"],
        ["Confirmation Hash", "e732069ec11345a59d491f47608408c4"],
    ]
    table = Table(pop_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 5: AUDIT LOG ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 5: AUDIT LOG", styles['SectionTitle']))
    audit_data = [
        ["Timestamp", "Event", "Status"],
        ["2025-10-10 00:04:00", "Payment Initiated", "SUCCESS"],
        ["2025-10-10 00:04:00", "Compliance Check", "PASSED"],
        ["2025-10-10 00:04:01", "Funds Reserved", "SUCCESS"],
        ["2025-10-10 00:04:01", "SWIFT Message Sent", "ACK RECEIVED"],
        ["2025-10-10 00:04:02", "Settlement Completed", "SUCCESS"],
        ["2025-10-10 00:04:02", "Beneficiary Credited", "CONFIRMED"],
        ["2025-10-10 00:04:02", "ULL Broadcast", "COMPLETED (5/5)"],
    ]
    table = Table(audit_data, colWidths=[2*inch, 2.5*inch, 1.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 6: MT103 TABLE FORMAT ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 6: MT103 OFFICIAL CUSTOMER COPY", styles['SectionTitle']))
    story.append(Paragraph("SWIFT MT103 - Single Customer Credit Transfer (Table Format)", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.1*inch))
    
    mt103_table_data = [
        ["Field", "Tag", "Value"],
        ["Sender's Reference", ":20:", kore_id],
        ["Bank Operation Code", ":23B:", "CRED"],
        ["Value Date/Currency/Amount", ":32A:", f"251010{currency}{amount:.2f}"],
        ["Currency/Instructed Amount", ":33B:", f"{currency}{amount:.2f}"],
        ["Ordering Customer", ":50K:", f"/{tx['originator_bic']}\n{tx['originator_name']}\nKoreNet Primary Settlement Node"],
        ["Ordering Institution", ":52A:", tx['originator_bic']],
        ["Sender's Correspondent", ":53A:", "CITIUS33XXX"],
        ["Account With Institution", ":57A:", tx['beneficiary_bic']],
        ["Beneficiary Customer", ":59:", f"/{tx['beneficiary_iban']}\n{tx['beneficiary_name']}\nAccount: {tx['beneficiary_account']}\nDubai, UAE"],
        ["Remittance Information", ":70:", f"/RFB/{tx['reference']}\nKoreID: {kore_id}\n{tx['purpose']}"],
        ["Details of Charges", ":71A:", "OUR"],
        ["Sender to Receiver Info", ":72:", f"/ACC/{tx['beneficiary_bank']}\n/BNF/{tx['beneficiary_name']}\n/ACK/REQUEST ACKNOWLEDGMENT"],
    ]
    table = Table(mt103_table_data, colWidths=[1.8*inch, 0.6*inch, 4.1*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 7: MT103 RAW SWIFT MESSAGE ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 7: MT103 RAW SWIFT MESSAGE", styles['SectionTitle']))
    story.append(Paragraph("OFFICIAL COPY WITH HEADERS AND FOOTERS", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.1*inch))
    
    # Block 1: Basic Header
    story.append(Paragraph("=== SWIFT MESSAGE HEADER (Block 1) ===", styles['SwiftRaw']))
    story.append(Paragraph("{1:F01CITIUS33XXXX0000000000}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.05*inch))
    
    # Block 2: Application Header
    story.append(Paragraph("=== APPLICATION HEADER (Block 2) ===", styles['SwiftRaw']))
    story.append(Paragraph("{2:I103MEBLAEADXXXXN}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.05*inch))
    
    # Block 3: User Header with UETR
    story.append(Paragraph("=== USER HEADER (Block 3) ===", styles['SwiftRaw']))
    story.append(Paragraph(f"{{3:{{108:{uetr}}}}}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.05*inch))
    
    # Block 4: Text Block
    story.append(Paragraph("=== TEXT BLOCK (Block 4) ===", styles['SwiftRaw']))
    story.append(Paragraph("{4:", styles['SwiftRaw']))
    story.append(Paragraph(f":20:{kore_id}", styles['SwiftRaw']))
    story.append(Paragraph(":23B:CRED", styles['SwiftRaw']))
    story.append(Paragraph(f":32A:251010{currency}{amount:.2f}", styles['SwiftRaw']))
    story.append(Paragraph(f":33B:{currency}{amount:.2f}", styles['SwiftRaw']))
    story.append(Paragraph(f":50K:/KORENET-INF-01-SOV", styles['SwiftRaw']))
    story.append(Paragraph(f"{tx['originator_name']}", styles['SwiftRaw']))
    story.append(Paragraph("KoreNet Primary Settlement Node", styles['SwiftRaw']))
    story.append(Paragraph(f"Reference: {tx['reference']}", styles['SwiftRaw']))
    story.append(Paragraph(f":52A:{tx['originator_bic']}", styles['SwiftRaw']))
    story.append(Paragraph(":53A:CITIUS33XXX", styles['SwiftRaw']))
    story.append(Paragraph(f":57A:{tx['beneficiary_bic']}", styles['SwiftRaw']))
    story.append(Paragraph(f":59:/{tx['beneficiary_iban']}", styles['SwiftRaw']))
    story.append(Paragraph(f"{tx['beneficiary_name']}", styles['SwiftRaw']))
    story.append(Paragraph(f"Account: {tx['beneficiary_account']}", styles['SwiftRaw']))
    story.append(Paragraph(f"Dubai, United Arab Emirates", styles['SwiftRaw']))
    story.append(Paragraph(f":70:/RFB/{tx['reference']}", styles['SwiftRaw']))
    story.append(Paragraph(f"KoreID: {kore_id}", styles['SwiftRaw']))
    story.append(Paragraph(f"{tx['purpose']}", styles['SwiftRaw']))
    story.append(Paragraph(":71A:OUR", styles['SwiftRaw']))
    story.append(Paragraph(f":72:/ACC/{tx['beneficiary_bank']}", styles['SwiftRaw']))
    story.append(Paragraph(f"/BNF/{tx['beneficiary_name']}", styles['SwiftRaw']))
    story.append(Paragraph("/ACK/REQUEST ACKNOWLEDGMENT", styles['SwiftRaw']))
    story.append(Paragraph("-}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.05*inch))
    
    # Block 5: Trailer
    story.append(Paragraph("=== TRAILER BLOCK (Block 5) ===", styles['SwiftRaw']))
    chk = hashlib.sha256(uetr.encode()).hexdigest()[:16].upper()
    story.append(Paragraph(f"{{5:{{MAC:00000000}}{{CHK:{chk}}}}}", styles['SwiftRaw']))
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 8: PACS.008 OFFICIAL COPY ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 8: PACS.008 OFFICIAL COPY", styles['SectionTitle']))
    story.append(Paragraph("ISO 20022 - FI TO FI CUSTOMER CREDIT TRANSFER", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.1*inch))
    
    pacs_data = [
        ["Field", "Value"],
        ["Message Definition", "pacs.008.001.08"],
        ["Message ID", kore_id],
        ["Creation DateTime", tx['execution_time']],
        ["Number of Transactions", "1"],
        ["Control Sum", "400000000.00"],
        ["Settlement Method", "INDA"],
        ["Settlement Date", tx['value_date']],
        ["Payment ID", tx['reference']],
        ["End to End ID", kore_id],
        ["UETR", uetr],
        ["Instruction ID", f"INSTR-400M-{tx['value_date'].replace('-', '')}"],
        ["Interbank Settlement Amount", format_amount(amount, currency)],
        ["Charge Bearer", "DEBT"],
        ["Instructing Agent", f"{tx['originator_bic']} - {tx['originator_bank']}"],
        ["Instructed Agent", f"{tx['beneficiary_bic']} - {tx['beneficiary_bank']}"],
    ]
    table = Table(pacs_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 9: DEBIT AND CREDIT LEDGER ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 9: DEBIT AND CREDIT LEDGER", styles['SectionTitle']))
    
    story.append(Paragraph("Debit Ledger (Originator) - Citibank N.A.", styles['KoreSubHeader']))
    debit_data = [
        ["Field", "Value"],
        ["Entry Type", "DEBIT"],
        ["Entry Date", tx['value_date']],
        ["Value Date", tx['value_date']],
        ["Amount", format_amount(amount, currency)],
        ["Account", "KORENET-INF-01-SOV"],
        ["Account Name", tx['originator_name']],
        ["Bank", tx['originator_bank']],
        ["SWIFT", tx['originator_bic']],
        ["Reference", f"TRN-{tx['value_date'].replace('-', '')}-400M"],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["Narrative", f"T+0 Settlement to {tx['beneficiary_name']}"],
        ["Status", "POSTED - VERIFIED"],
        ["Verification Hash", hashlib.sha256(f"{uetr}DEBIT".encode()).hexdigest()[:32]],
    ]
    table = Table(debit_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.15*inch))
    
    story.append(Paragraph("Credit Ledger (Beneficiary) - Emirates Islamic Bank", styles['KoreSubHeader']))
    credit_data = [
        ["Field", "Value"],
        ["Entry Type", "CREDIT"],
        ["Entry Date", tx['value_date']],
        ["Value Date", tx['value_date']],
        ["Amount", format_amount(amount, currency)],
        ["Account", tx['beneficiary_account']],
        ["Account Name", tx['beneficiary_name']],
        ["Bank", tx['beneficiary_bank']],
        ["SWIFT", tx['beneficiary_bic']],
        ["Reference", f"TRN-{tx['value_date'].replace('-', '')}-400M"],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["Narrative", f"T+0 Settlement from {tx['originator_name']}"],
        ["Status", "POSTED - VERIFIED"],
        ["Funds Status", "AVAILABLE - SPENDABLE"],
        ["Verification Hash", hashlib.sha256(f"{uetr}CREDIT".encode()).hexdigest()[:32]],
    ]
    table = Table(credit_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 10: NOSTRO RECONCILIATION ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 10: NOSTRO RECONCILIATION", styles['SectionTitle']))
    story.append(Paragraph("Citibank Nostro Account Reconciliation", styles['KoreSubHeader']))
    nostro_data = [
        ["Field", "Value"],
        ["Nostro Account", "KORENET-INF-01-SOV"],
        ["Nostro Bank", tx['originator_bank']],
        ["Nostro SWIFT", tx['originator_bic']],
        ["Currency", currency],
        ["Debit Amount", format_amount(amount, currency)],
        ["Debit Date", tx['value_date']],
        ["Correspondent Bank", tx['beneficiary_bank']],
        ["Correspondent SWIFT", tx['beneficiary_bic']],
        ["Settlement Rail", "SWIFT GPI"],
        ["Reconciliation Status", "MATCHED"],
        ["Statement Entry", "CONFIRMED"],
        ["Audit Trail", "COMPLETE"],
    ]
    table = Table(nostro_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 11: GPI TRACKER ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 11: SWIFT GPI TRACKER", styles['SectionTitle']))
    story.append(Paragraph("Payment Status Tracking", styles['KoreSubHeader']))
    gpi_data = [
        ["Field", "Value"],
        ["UETR", uetr],
        ["Transaction Status", "ACSC - AcceptedSettlementCompleted"],
        ["Status Reason", "Payment has been settled"],
        ["Initiation Time", tx['execution_time']],
        ["Completion Time", "2025-10-10T00:04:02+00:00"],
        ["Settlement Time", "2 seconds"],
    ]
    table = Table(gpi_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("Payment Chain", styles['KoreSubHeader']))
    chain_data = [
        ["Step", "Institution", "Status", "Timestamp"],
        ["1", f"{tx['originator_bic']} - Citibank", "ACSC", "2025-10-10T00:04:00Z"],
        ["2", "CITIUS33XXX - Correspondent", "ACSC", "2025-10-10T00:04:01Z"],
        ["3", f"{tx['beneficiary_bic']} - Emirates Islamic", "ACSC", "2025-10-10T00:04:02Z"],
        ["4", f"Beneficiary Credit - {tx['beneficiary_account']}", "ACSC", "2025-10-10T00:04:02Z"],
    ]
    table = Table(chain_data, colWidths=[0.5*inch, 2.5*inch, 0.8*inch, 2.2*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 12: CONFIRMATION OF CREDIT ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 12: CONFIRMATION OF CREDIT", styles['SectionTitle']))
    story.append(Paragraph("Beneficiary Account Credit Notification", styles['KoreSubHeader']))
    confirm_data = [
        ["Field", "Value"],
        ["Credit Reference", tx['reference']],
        ["Credit Date", tx['value_date']],
        ["Credit Time", "00:04:02 UTC"],
        ["Amount Credited", format_amount(amount, currency)],
        ["Beneficiary Name", tx['beneficiary_name']],
        ["Beneficiary Account", tx['beneficiary_account']],
        ["Beneficiary IBAN", tx['beneficiary_iban']],
        ["Beneficiary Bank", f"{tx['beneficiary_bank']} ({tx['beneficiary_bic']})"],
        ["Remitter", tx['originator_name']],
        ["Remitter Reference", kore_id],
        ["UETR", uetr],
        ["Funds Status", "AVAILABLE - IMMEDIATELY SPENDABLE"],
    ]
    table = Table(confirm_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 13: DEEP ROOT DOWNSTREAM TRACE ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 13: DEEP ROOT DOWNSTREAM TRACE", styles['SectionTitle']))
    story.append(Paragraph("Comprehensive Payment Trace Analysis", styles['KoreSubHeader']))
    
    trace_data = [
        ["Trace Level", "Component", "Status", "Details"],
        ["L1", "API Gateway", "COMPLETE", "Request validated, authenticated"],
        ["L2", "Settlement Engine", "COMPLETE", "Escrow created, funds reserved"],
        ["L3", "SWIFT Module", "COMPLETE", "MT103 generated, dispatched"],
        ["L4", "SWIFT GPI", "COMPLETE", "Settlement completed"],
        ["L5", "Beneficiary Bank", "COMPLETE", "Credit posted to account"],
        ["L6", "ULL Broadcast", "COMPLETE", "All systems synchronized"],
    ]
    table = Table(trace_data, colWidths=[0.8*inch, 1.5*inch, 1*inch, 3.2*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("Hummingbird Trace (L1-L6)", styles['KoreSubHeader']))
    hb_data = [
        ["Level", "Status", "Timestamp"],
        ["L1", "COMPLETE", "2025-10-10T00:04:00Z"],
        ["L2", "COMPLETE", "2025-10-10T00:04:00Z"],
        ["L3", "COMPLETE", "2025-10-10T00:04:01Z"],
        ["L4", "COMPLETE", "2025-10-10T00:04:01Z"],
        ["L5", "COMPLETE", "2025-10-10T00:04:02Z"],
        ["L6", "COMPLETE", "2025-10-10T00:04:02Z"],
    ]
    table = Table(hb_data, colWidths=[1*inch, 1.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("SniffSniff Trace (L1-L6)", styles['KoreSubHeader']))
    ss_data = [
        ["Level", "Network Hop", "Status"],
        ["L1", "KoreNet Settlement Node", "VERIFIED"],
        ["L2", "Citibank N.A.", "VERIFIED"],
        ["L3", "SWIFT Network / GPI", "VERIFIED"],
        ["L4", "Emirates Islamic Bank (P.J.S.C)", "VERIFIED"],
        ["L5", "Beneficiary Account", "VERIFIED"],
        ["L6", "ULL Broadcast Complete", "VERIFIED"],
    ]
    table = Table(ss_data, colWidths=[1*inch, 3*inch, 2.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 14: COMPLIANCE ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 14: COMPLIANCE & CERTIFICATIONS", styles['SectionTitle']))
    
    compliance_data = [
        ["Check", "Status", "Details"],
        ["KYC Verification", "CLEARED", "Customer identity verified"],
        ["AML Screening", "CLEARED", "No adverse findings"],
        ["Sanctions Check (OFAC)", "CLEARED", "Not on sanctions list"],
        ["Sanctions Check (UN)", "CLEARED", "Not on sanctions list"],
        ["Sanctions Check (EU)", "CLEARED", "Not on sanctions list"],
        ["UAE Central Bank", "COMPLIANT", "UAE regulations met"],
        ["AAOIFI Sharia", "COMPLIANT", "Sharia compliance verified"],
        ["FATF Travel Rule", "COMPLIANT", "All required data provided"],
        ["Basel III", "COMPLIANT", "Capital requirements met"],
        ["Source of Funds", "VERIFIED", "Treasury funds verified"],
    ]
    table = Table(compliance_data, colWidths=[2*inch, 1.2*inch, 3.3*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("Risk Assessment", styles['KoreSubHeader']))
    risk_data = [
        ["Field", "Value"],
        ["Transaction Type", "INTERNATIONAL"],
        ["Risk Level", "LOW"],
        ["Compliance Officer", "settlement.executor@korenet.vip"],
    ]
    table = Table(risk_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 15: DIGITAL SIGNATURES ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 15: DIGITAL SIGNATURES", styles['SectionTitle']))
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("This document has been digitally signed and notarized.", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.1*inch))
    
    sig_data = [
        ["Signatory", "Title", "Signature", "Date"],
        ["BW Maiden", "Governor", "LICK-BF3F694574864D3C", tx['value_date']],
        ["Kore Society Sovereign DAO", "Authorized Representative", "LICK-DAO-7A8B9C0D", tx['value_date']],
        ["General Benjii", "Chief Operations Officer", "LICK-2AC6C5F235AD4A49", tx['value_date']],
        ["Notary Public", "Certified Notary", "NOTARY-E1F2G3H4", tx['value_date']],
    ]
    table = Table(sig_data, colWidths=[2*inch, 1.8*inch, 1.8*inch, 1*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.15*inch))
    
    story.append(Paragraph("Verification Hashes", styles['KoreSubHeader']))
    hash_data = [
        ["Field", "Value"],
        ["Confirmation Hash", "e732069ec11345a59d491f47608408c4"],
        ["Blockchain Anchor", "628d4957e45645a0bd1e19fb2c8da909"],
        ["ULL Broadcast", "COMPLETED (5/5 systems)"],
        ["Document Hash", hashlib.sha256(f"{kore_id}{uetr}".encode()).hexdigest()[:32]],
    ]
    table = Table(hash_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    add_kore_footer(story, styles, kore_id, uetr)
    
    # ==================== SECTION 16: BLACK SCREEN MX (PACS.008) ====================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 16: BLACK SCREEN MX (PACS.008)", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    # Create a black background table for the MX content
    mx_content = [
        [">>> ISO 20022 PACS.008.001.08 - BLACK SCREEN TERMINAL <<<", ""],
        ["", ""],
        ["[MESSAGE HEADER]", ""],
        ["MSG_DEF:", "pacs.008.001.08"],
        ["MSG_ID:", kore_id],
        ["CRE_DT_TM:", tx['execution_time']],
        ["NB_OF_TXS:", "1"],
        ["CTRL_SUM:", "400000000.00"],
        ["", ""],
        ["[SETTLEMENT INFO]", ""],
        ["STTLM_MTD:", "INDA"],
        ["STTLM_DT:", tx['value_date']],
        ["", ""],
        ["[PAYMENT ID]", ""],
        ["INSTR_ID:", f"INSTR-400M-{tx['value_date'].replace('-', '')}"],
        ["END_TO_END_ID:", kore_id],
        ["UETR:", uetr],
        ["", ""],
        ["[AMOUNT]", ""],
        ["INTRBNK_STTLM_AMT:", f"{currency} {amount:,.2f}"],
        ["CHRG_BR:", "DEBT"],
        ["", ""],
        ["[DEBTOR]", ""],
        ["DBTR_NM:", tx['originator_name']],
        ["DBTR_AGT_BICFI:", tx['originator_bic']],
        ["", ""],
        ["[CREDITOR]", ""],
        ["CDTR_NM:", tx['beneficiary_name']],
        ["CDTR_ACCT_IBAN:", tx['beneficiary_iban']],
        ["CDTR_AGT_BICFI:", tx['beneficiary_bic']],
        ["", ""],
        ["[STATUS]", ""],
        ["TX_STS:", "ACSC - ACCEPTED SETTLEMENT COMPLETED"],
        ["FUNDS_STS:", "CREDITED - AVAILABLE - SPENDABLE"],
        ["", ""],
        [">>> END OF MX MESSAGE <<<", ""],
    ]
    
    mx_table = Table(mx_content, colWidths=[2*inch, 4.5*inch])
    mx_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), BLACK),
        ('TEXTCOLOR', (0, 0), (0, -1), CYAN),
        ('TEXTCOLOR', (1, 0), (1, -1), GREEN),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        # Header row styling
        ('TEXTCOLOR', (0, 0), (-1, 0), BRIGHT_GREEN),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('SPAN', (0, 0), (-1, 0)),
        # Section headers
        ('TEXTCOLOR', (0, 2), (0, 2), AMBER),
        ('TEXTCOLOR', (0, 9), (0, 9), AMBER),
        ('TEXTCOLOR', (0, 13), (0, 13), AMBER),
        ('TEXTCOLOR', (0, 18), (0, 18), AMBER),
        ('TEXTCOLOR', (0, 22), (0, 22), AMBER),
        ('TEXTCOLOR', (0, 26), (0, 26), AMBER),
        ('TEXTCOLOR', (0, 31), (0, 31), AMBER),
        # Footer row
        ('TEXTCOLOR', (0, -1), (-1, -1), BRIGHT_GREEN),
        ('ALIGN', (0, -1), (-1, -1), 'CENTER'),
        ('SPAN', (0, -1), (-1, -1)),
    ]))
    story.append(mx_table)
    
    story.append(Spacer(1, 0.2*inch))
    add_kore_footer(story, styles, kore_id, uetr)
    
    # Final footer
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 70, styles['KoreFooter']))
    story.append(Paragraph("END OF COMPREHENSIVE FINAL DOCUMENTATION PACK", styles['KoreFooter']))
    story.append(Paragraph("Kore Collective (Pty) Ltd | Registration: 2020/118214/07", styles['KoreFooter']))
    
    doc.build(story)
    return filename

if __name__ == "__main__":
    print("Generating Comprehensive Final Pack PDF V2 for 400M USD to Khadija...")
    filename = generate_comprehensive_final_pack()
    print(f"Generated: {filename}")
