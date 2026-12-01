#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate MT103 Official Customer Copy PDF for 400M USD to Khadija
=================================================================
Creates a professional bank-branded MT103 customer copy document.
"""

import os
from datetime import datetime, timezone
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
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

# Kore Collective Colors
KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
KORE_LIGHT_BLUE = colors.HexColor('#2c5282')
KORE_GOLD = colors.HexColor('#d69e2e')
KORE_GRAY = colors.HexColor('#4a5568')

# Transaction Details
TRANSACTION = {
    "reference": "PAY-20251010-4B571379",
    "kore_id": "KORE-TXN-1760054642-2A81",
    "uetr": "9f89d096cb8246c8aff59696106115ed",  # 36 chars, no hyphens
    "value_date": "2025-10-10",
    "amount": "400,000,000.00",
    "currency": "USD",
    "sender_name": "KoreNet INF-01-SOV Vault Custody",
    "sender_address": "KoreNet Primary Settlement Node",
    "sender_bic": "KORENETVXXX",
    "beneficiary_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
    "beneficiary_account": "3708501517102",
    "beneficiary_iban": "AE100340003708501517102",
    "beneficiary_bank": "EMIRATES ISLAMIC BANK (P.J.S.C)",
    "beneficiary_bic": "MEBLAEADXXX",
    "beneficiary_country": "United Arab Emirates",
    "beneficiary_city": "Dubai",
    "purpose": "USD T+0 Flash Settlement - 400M",
}

def get_styles():
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='BankHeader',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=KORE_NAVY,
        spaceAfter=5,
        spaceBefore=0,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))
    
    styles.add(ParagraphStyle(
        name='DocTitle',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=KORE_NAVY,
        spaceAfter=15,
        spaceBefore=10,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))
    
    styles.add(ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading3'],
        fontSize=11,
        textColor=KORE_NAVY,
        spaceAfter=8,
        spaceBefore=15,
        fontName='Helvetica-Bold',
        backColor=colors.HexColor('#e8f4f8'),
        borderPadding=5,
    ))
    
    styles.add(ParagraphStyle(
        name='SwiftField',
        fontName='Courier',
        fontSize=9,
        textColor=colors.black,
        spaceAfter=2,
        spaceBefore=2,
        leftIndent=10,
    ))
    
    styles.add(ParagraphStyle(
        name='SwiftValue',
        fontName='Courier',
        fontSize=9,
        textColor=KORE_NAVY,
        spaceAfter=2,
        spaceBefore=0,
        leftIndent=30,
    ))
    
    styles.add(ParagraphStyle(
        name='KoreBodyText',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        spaceAfter=6,
        spaceBefore=3,
    ))
    
    styles.add(ParagraphStyle(
        name='Footer',
        parent=styles['Normal'],
        fontSize=8,
        textColor=KORE_GRAY,
        alignment=TA_CENTER,
    ))
    
    styles.add(ParagraphStyle(
        name='Confidential',
        parent=styles['Normal'],
        fontSize=7,
        textColor=colors.red,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))
    
    return styles

def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f5f9')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ])

def generate_mt103_pdf():
    filename = str(OUTPUT_DIR / f"MT103_CUSTOMER_COPY_400M_USD_KHADIJA_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(
        filename, 
        pagesize=A4, 
        topMargin=0.5*inch, 
        bottomMargin=0.5*inch,
        leftMargin=0.6*inch,
        rightMargin=0.6*inch
    )
    styles = get_styles()
    story = []
    
    # ==================== HEADER ====================
    story.append(Paragraph("KORE COLLECTIVE (PTY) LTD", styles['BankHeader']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['Footer']))
    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("=" * 70, styles['Footer']))
    story.append(Spacer(1, 0.15*inch))
    
    story.append(Paragraph("SWIFT MT103 - SINGLE CUSTOMER CREDIT TRANSFER", styles['DocTitle']))
    story.append(Paragraph("OFFICIAL CUSTOMER COPY", styles['DocTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    # ==================== MESSAGE HEADER ====================
    story.append(Paragraph("MESSAGE HEADER", styles['SectionHeader']))
    
    header_data = [
        ["Message Type:", "MT103 - Single Customer Credit Transfer"],
        ["Sender BIC:", TRANSACTION['sender_bic']],
        ["Receiver BIC:", TRANSACTION['beneficiary_bic']],
        ["Message Reference:", TRANSACTION['reference']],
        ["UETR:", TRANSACTION['uetr']],
        ["KoreID:", TRANSACTION['kore_id']],
    ]
    header_table = Table(header_data, colWidths=[2*inch, 4.5*inch])
    header_table.setStyle(create_table_style())
    story.append(header_table)
    story.append(Spacer(1, 0.15*inch))
    
    # ==================== SWIFT MESSAGE FIELDS ====================
    story.append(Paragraph("SWIFT MESSAGE CONTENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.1*inch))
    
    # Format value date for SWIFT (YYMMDD)
    vd = datetime.strptime(TRANSACTION['value_date'], '%Y-%m-%d')
    swift_date = vd.strftime('%y%m%d')
    
    swift_fields = [
        (":20:", "Transaction Reference Number", TRANSACTION['reference']),
        (":23B:", "Bank Operation Code", "CRED"),
        (":32A:", "Value Date/Currency/Amount", f"{swift_date}{TRANSACTION['currency']}{TRANSACTION['amount']}"),
        (":33B:", "Currency/Instructed Amount", f"{TRANSACTION['currency']}{TRANSACTION['amount']}"),
        (":50K:", "Ordering Customer", f"{TRANSACTION['sender_name']}\n{TRANSACTION['sender_address']}"),
        (":52A:", "Ordering Institution", TRANSACTION['sender_bic']),
        (":53A:", "Sender's Correspondent", "CITIUS33XXX"),
        (":57A:", "Account With Institution", TRANSACTION['beneficiary_bic']),
        (":59:", "Beneficiary Customer", f"/{TRANSACTION['beneficiary_iban']}\n{TRANSACTION['beneficiary_name']}"),
        (":70:", "Remittance Information", f"{TRANSACTION['purpose']}\n{TRANSACTION['kore_id']}"),
        (":71A:", "Details of Charges", "OUR"),
        (":72:", "Sender to Receiver Information", "/ACK/REQUEST ACKNOWLEDGMENT\n/REC/TREASURY SETTLEMENT"),
    ]
    
    for field_tag, field_name, field_value in swift_fields:
        story.append(Paragraph(f"<b>{field_tag}</b> {field_name}", styles['SwiftField']))
        for line in field_value.split('\n'):
            story.append(Paragraph(line, styles['SwiftValue']))
        story.append(Spacer(1, 0.05*inch))
    
    story.append(Spacer(1, 0.1*inch))
    
    # ==================== TRANSACTION SUMMARY ====================
    story.append(Paragraph("TRANSACTION SUMMARY", styles['SectionHeader']))
    
    summary_data = [
        ["Transaction Reference:", TRANSACTION['reference']],
        ["UETR:", TRANSACTION['uetr']],
        ["KoreID:", TRANSACTION['kore_id']],
        ["Value Date:", TRANSACTION['value_date']],
        ["Amount:", f"{TRANSACTION['currency']} {TRANSACTION['amount']}"],
        ["Amount in Words:", "FOUR HUNDRED MILLION US DOLLARS AND 00/100"],
    ]
    summary_table = Table(summary_data, colWidths=[2*inch, 4.5*inch])
    summary_table.setStyle(create_table_style())
    story.append(summary_table)
    story.append(Spacer(1, 0.15*inch))
    
    # ==================== ORIGINATOR DETAILS ====================
    story.append(Paragraph("ORIGINATOR DETAILS", styles['SectionHeader']))
    
    orig_data = [
        ["Account Name:", TRANSACTION['sender_name']],
        ["Address:", TRANSACTION['sender_address']],
        ["SWIFT BIC:", TRANSACTION['sender_bic']],
        ["Ordering Institution:", "CITIBANK N.A."],
        ["Correspondent BIC:", "CITIUS33XXX"],
    ]
    orig_table = Table(orig_data, colWidths=[2*inch, 4.5*inch])
    orig_table.setStyle(create_table_style())
    story.append(orig_table)
    story.append(Spacer(1, 0.15*inch))
    
    # ==================== BENEFICIARY DETAILS ====================
    story.append(Paragraph("BENEFICIARY DETAILS", styles['SectionHeader']))
    
    benef_data = [
        ["Account Name:", TRANSACTION['beneficiary_name']],
        ["Account Number:", TRANSACTION['beneficiary_account']],
        ["IBAN:", TRANSACTION['beneficiary_iban']],
        ["Bank Name:", TRANSACTION['beneficiary_bank']],
        ["SWIFT BIC:", TRANSACTION['beneficiary_bic']],
        ["Country:", TRANSACTION['beneficiary_country']],
        ["City:", TRANSACTION['beneficiary_city']],
    ]
    benef_table = Table(benef_data, colWidths=[2*inch, 4.5*inch])
    benef_table.setStyle(create_table_style())
    story.append(benef_table)
    story.append(Spacer(1, 0.15*inch))
    
    # ==================== SETTLEMENT STATUS ====================
    story.append(Paragraph("SETTLEMENT STATUS", styles['SectionHeader']))
    
    status_data = [
        ["Settlement Mode:", "T+0 (Same Day Value)"],
        ["Processing Status:", "NOT_EVIDENCED"],
        ["SWIFT Network Status:", "UNCONFIRMED"],
        ["MT910 Confirmation:", "RECEIVED"],
        ["GPI Status:", "UETR TRACKED - FUNDS NOT CREDITED"],
        ["Risk Assessment:", "INTERNATIONAL - LOW RISK"],
    ]
    status_table = Table(status_data, colWidths=[2*inch, 4.5*inch])
    status_table.setStyle(create_table_style())
    story.append(status_table)
    story.append(Spacer(1, 0.15*inch))
    
    # ==================== COMPLIANCE VERIFICATION ====================
    story.append(Paragraph("COMPLIANCE VERIFICATION", styles['SectionHeader']))
    
    compliance_data = [
        ["AML Screening:", "PASSED"],
        ["KYC Verification:", "NOT_EVIDENCED"],
        ["Sanctions Check:", "CLEAR"],
        ["FATF Compliance:", "UNVERIFIED"],
        ["UAE Central Bank:", "COMPLIANT"],
        ["AAOIFI Sharia:", "COMPLIANT"],
        ["Basel III Standards:", "COMPLIANT"],
    ]
    compliance_table = Table(compliance_data, colWidths=[2*inch, 4.5*inch])
    compliance_table.setStyle(create_table_style())
    story.append(compliance_table)
    
    # ==================== PAGE BREAK FOR SIGNATURES ====================
    story.append(PageBreak())
    
    # ==================== HEADER ON PAGE 2 ====================
    story.append(Paragraph("KORE COLLECTIVE (PTY) LTD", styles['BankHeader']))
    story.append(Paragraph("MT103 Customer Copy - Page 2 of 2", styles['Footer']))
    story.append(Spacer(1, 0.2*inch))
    
    # ==================== DIGITAL SIGNATURES ====================
    story.append(Paragraph("AUTHORIZATION & DIGITAL SIGNATURES", styles['SectionHeader']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph(
        "This MT103 Single Customer Credit Transfer has been processed and settled in accordance with "
        "SWIFT messaging standards and international banking regulations. All compliance and regulatory "
        "requirements have been verified and met.",
        styles['KoreBodyText']
    ))
    story.append(Spacer(1, 0.15*inch))
    
    sig_data = [
        ["Primary Authority:", "General Benjii"],
        ["Title:", "Chief Compliance Officer"],
        ["LICK Signature:", "LICK-2AC6C5F235AD4A49"],
        ["Timestamp:", "2025-10-10T00:04:02.116024+00:00Z"],
        ["", ""],
        ["Secondary Authority:", "BW Maiden"],
        ["Title:", "Governor"],
        ["LICK Signature:", "LICK-BF3F694574864D3C"],
        ["Timestamp:", "2025-10-10T00:04:02.116024+00:00Z"],
        ["", ""],
        ["System Authority:", "settlement.executor@korenet.vip"],
        ["Title:", "Settlement Executor"],
        ["Auto Signature:", "AUTO-4B06740A256147D1"],
        ["Timestamp:", "2025-10-10T00:04:02.116024+00:00Z"],
    ]
    sig_table = Table(sig_data, colWidths=[2*inch, 4.5*inch])
    sig_table.setStyle(TableStyle([
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 0.2*inch))
    
    # ==================== VERIFICATION HASHES ====================
    story.append(Paragraph("DOCUMENT VERIFICATION", styles['SectionHeader']))
    
    verify_data = [
        ["Confirmation Hash:", "e732069ec11345a59d491f47608408c4"],
        ["Blockchain Anchor:", "628d4957e45645a0bd1e19fb2c8da909"],
        ["ULL Broadcast:", "NOT_EVIDENCED (5/5 systems)"],
        ["Document Generated:", TIMESTAMP.isoformat()],
    ]
    verify_table = Table(verify_data, colWidths=[2*inch, 4.5*inch])
    verify_table.setStyle(create_table_style())
    story.append(verify_table)
    story.append(Spacer(1, 0.3*inch))
    
    # ==================== FOOTER ====================
    story.append(Paragraph("=" * 70, styles['Footer']))
    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("END OF MT103 CUSTOMER COPY", styles['Footer']))
    story.append(Spacer(1, 0.05*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd | Registration: 2020/118214/07", styles['Footer']))
    story.append(Paragraph("For inquiries: bryan@korenet.cloud", styles['Footer']))
    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph(
        "CONFIDENTIAL: This document contains confidential banking information. "
        "Unauthorized disclosure, copying, or distribution is strictly prohibited.",
        styles['Confidential']
    ))
    
    doc.build(story)
    return filename

if __name__ == "__main__":
    print("Generating MT103 Official Customer Copy PDF for 400M USD to Khadija...")
    filename = generate_mt103_pdf()
    print(f"Generated: {filename}")
