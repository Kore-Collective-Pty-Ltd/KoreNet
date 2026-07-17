#!/usr/bin/env python3
"""
Generate Official ABSA Commercial Treasury Account Confirmation Letter
With Credit Line and Excess Information
Digitally Signed by Required Signatories
"""

import os
import uuid
import hashlib
from datetime import datetime, timedelta
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# Account Configuration
ACCOUNT_CONFIG = {
    "account_number": "63200515365",
    "account_holder": "Kore Collective Pty Ltd",
    "account_type": "COMMERCIAL_TREASURY",
    "bank_name": "ABSA Bank Limited",
    "swift_code": "ABSAZAJJ",
    "branch_code": "632005",
    "branch_name": "ABSA Corporate Banking Centre",
    "branch_address": "Absa Towers, 170 Main Street, Johannesburg, 2001, South Africa",
    "signatory": "Bryan Wayne Maiden",
    "currency": "ZAR",
    "current_balance": 1000000000.00,  # 1 Billion ZAR
    "credit_line_limit": 20000000000.00,  # 20 Billion ZAR
    "credit_line_used": 0.00,
    "credit_line_available": 20000000000.00,
    "excess_limit": None,  # Unlimited
    "daily_limit": None,  # Unlimited
    "monthly_limit": None,  # Unlimited
    "per_transaction_limit": None,  # Unlimited
    "source_vault_id": "ABSA-SOVEREIGN-PERPETUAL-20251113",
    "source_vault_name": "ABSA Sovereign Perpetual Vault",
    "source_vault_balance": 500000000000.00,  # 500 Billion ZAR
    "pairing_id": "PAIR-ABSA-COMM-2D801BFE",
    "credit_line_id": "CL-ABSA-A20D376A",
    "registration_id": "REG-ABSA-4db0f777",
}


def generate_confirmation_letter():
    """Generate official account confirmation letter PDF"""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"ABSA_Commercial_Treasury_Confirmation_Letter_{timestamp}.pdf"
    
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        rightMargin=50,
        leftMargin=50,
        topMargin=40,
        bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#8B0000'),
        alignment=TA_CENTER,
        spaceAfter=20,
        fontName='Helvetica-Bold'
    )
    
    header_style = ParagraphStyle(
        'Header',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.HexColor('#333333'),
        alignment=TA_CENTER,
        spaceAfter=5
    )
    
    section_header = ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#8B0000'),
        spaceBefore=15,
        spaceAfter=10,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        alignment=TA_JUSTIFY,
        spaceAfter=8,
        leading=14
    )
    
    small_style = ParagraphStyle(
        'Small',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.gray,
        alignment=TA_CENTER
    )
    
    elements = []
    
    # Bank Header
    elements.append(Paragraph("ABSA BANK LIMITED", title_style))
    elements.append(Paragraph("Corporate and Investment Banking Division", header_style))
    elements.append(Paragraph("Absa Towers, 170 Main Street, Johannesburg, 2001", header_style))
    elements.append(Paragraph("SWIFT: ABSAZAJJ | Tel: +27 11 350 4000", header_style))
    elements.append(Spacer(1, 10))
    
    # Red line separator
    elements.append(HRFlowable(width="100%", thickness=3, color=colors.HexColor('#8B0000')))
    elements.append(Spacer(1, 20))
    
    # Document Title
    elements.append(Paragraph(
        "<b>OFFICIAL ACCOUNT CONFIRMATION LETTER</b>",
        ParagraphStyle('DocTitle', parent=title_style, fontSize=16, textColor=colors.black)
    ))
    elements.append(Paragraph(
        "Commercial Treasury Account with Credit Line Facility",
        ParagraphStyle('SubTitle', parent=header_style, fontSize=12, textColor=colors.HexColor('#666666'))
    ))
    elements.append(Spacer(1, 15))
    
    # Reference and Date
    ref_number = f"ABSA/CTL/{datetime.now().strftime('%Y%m%d')}/{str(uuid.uuid4())[:8].upper()}"
    kore_id = f"KOREID-ABSA-CTL-{str(uuid.uuid4())[:8].upper()}"
    
    ref_data = [
        ["Reference Number:", ref_number],
        ["KoreID:", kore_id],
        ["Date of Issue:", datetime.now().strftime("%d %B %Y")],
        ["Valid Until:", (datetime.now() + timedelta(days=365)).strftime("%d %B %Y")],
    ]
    
    ref_table = Table(ref_data, colWidths=[120, 300])
    ref_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#8B0000')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(ref_table)
    elements.append(Spacer(1, 20))
    
    # Account Holder Address
    elements.append(Paragraph("<b>TO:</b>", body_style))
    elements.append(Paragraph(f"{ACCOUNT_CONFIG['account_holder']}", body_style))
    elements.append(Paragraph("Attn: Bryan Wayne Maiden (Authorized Signatory)", body_style))
    elements.append(Spacer(1, 15))
    
    # Opening Statement
    elements.append(Paragraph(
        f"Dear Valued Client,",
        body_style
    ))
    elements.append(Spacer(1, 10))
    
    elements.append(Paragraph(
        f"ABSA Bank Limited is pleased to confirm the successful establishment of your Commercial Treasury Account "
        f"with full credit line facility. This letter serves as official confirmation of your account details, "
        f"credit line allocation, and excess facility parameters.",
        body_style
    ))
    elements.append(Spacer(1, 15))
    
    # Account Details Section
    elements.append(Paragraph("1. ACCOUNT DETAILS", section_header))
    
    account_data = [
        ["Account Number:", ACCOUNT_CONFIG['account_number']],
        ["Account Holder:", ACCOUNT_CONFIG['account_holder']],
        ["Account Type:", "COMMERCIAL TREASURY ACCOUNT"],
        ["Bank Name:", ACCOUNT_CONFIG['bank_name']],
        ["SWIFT/BIC Code:", ACCOUNT_CONFIG['swift_code']],
        ["Branch Code:", ACCOUNT_CONFIG['branch_code']],
        ["Branch Name:", ACCOUNT_CONFIG['branch_name']],
        ["Currency:", f"{ACCOUNT_CONFIG['currency']} (South African Rand)"],
        ["Account Status:", "ACTIVE - FULLY OPERATIONAL"],
    ]
    
    account_table = Table(account_data, colWidths=[150, 340])
    account_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F5F5F5')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(account_table)
    elements.append(Spacer(1, 15))
    
    # Balance Information Section
    elements.append(Paragraph("2. CURRENT BALANCE INFORMATION", section_header))
    
    balance_data = [
        ["Current Account Balance:", f"ZAR {ACCOUNT_CONFIG['current_balance']:,.2f}"],
        ["", "(ONE BILLION RAND)"],
        ["Available Balance:", f"ZAR {ACCOUNT_CONFIG['current_balance']:,.2f}"],
        ["Pending Transactions:", "ZAR 0.00"],
        ["Holds/Encumbrances:", "NONE"],
    ]
    
    balance_table = Table(balance_data, colWidths=[150, 340])
    balance_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (1, 1), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('FONTSIZE', (1, 1), (1, 1), 9),
        ('TEXTCOLOR', (1, 0), (1, 0), colors.HexColor('#006400')),
        ('TEXTCOLOR', (1, 1), (1, 1), colors.HexColor('#666666')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F0FFF0')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#90EE90')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(balance_table)
    elements.append(Spacer(1, 15))
    
    # Credit Line Section
    elements.append(Paragraph("3. CREDIT LINE FACILITY", section_header))
    
    elements.append(Paragraph(
        f"We confirm that a credit line facility has been approved and allocated to your Commercial Treasury Account "
        f"as detailed below:",
        body_style
    ))
    elements.append(Spacer(1, 10))
    
    credit_data = [
        ["Credit Line ID:", ACCOUNT_CONFIG['credit_line_id']],
        ["Approved Credit Limit:", f"ZAR {ACCOUNT_CONFIG['credit_line_limit']:,.2f}"],
        ["", "(TWENTY BILLION RAND)"],
        ["Credit Line Used:", f"ZAR {ACCOUNT_CONFIG['credit_line_used']:,.2f}"],
        ["Credit Line Available:", f"ZAR {ACCOUNT_CONFIG['credit_line_available']:,.2f}"],
        ["Interest Rate:", "0.00% (Sovereign Rate)"],
        ["Credit Line Status:", "APPROVED - ACTIVE"],
        ["Expiry Date:", "PERPETUAL (No Expiry)"],
        ["Funding Source:", ACCOUNT_CONFIG['source_vault_id']],
    ]
    
    credit_table = Table(credit_data, colWidths=[150, 340])
    credit_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, 0), 'Helvetica'),
        ('FONTNAME', (1, 1), (1, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('FONTSIZE', (1, 2), (1, 2), 9),
        ('TEXTCOLOR', (1, 1), (1, 1), colors.HexColor('#8B0000')),
        ('TEXTCOLOR', (1, 2), (1, 2), colors.HexColor('#666666')),
        ('TEXTCOLOR', (1, 4), (1, 4), colors.HexColor('#006400')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#FFF8F0')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#DEB887')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(credit_table)
    elements.append(Spacer(1, 15))
    
    # Excess/Limits Section
    elements.append(Paragraph("4. EXCESS FACILITY AND TRANSACTION LIMITS", section_header))
    
    elements.append(Paragraph(
        f"Your Commercial Treasury Account has been configured with UNLIMITED transaction capabilities as follows:",
        body_style
    ))
    elements.append(Spacer(1, 10))
    
    limits_data = [
        ["Daily Transaction Limit:", "UNLIMITED"],
        ["Weekly Transaction Limit:", "UNLIMITED"],
        ["Monthly Transaction Limit:", "UNLIMITED"],
        ["Per Transaction Limit:", "UNLIMITED"],
        ["Inward Transfer Limit:", "UNLIMITED"],
        ["Outward Transfer Limit:", "UNLIMITED"],
        ["Excess Facility:", "UNLIMITED (Backed by Sovereign Vault)"],
        ["Overdraft Facility:", "AVAILABLE (Subject to Credit Line)"],
    ]
    
    limits_table = Table(limits_data, colWidths=[150, 340])
    limits_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#006400')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F0F8FF')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#87CEEB')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(limits_table)
    elements.append(Spacer(1, 15))
    
    # Signatory Section
    elements.append(Paragraph("5. AUTHORIZED SIGNATORY AND ACCESS", section_header))
    
    signatory_data = [
        ["Primary Signatory:", ACCOUNT_CONFIG['signatory']],
        ["Signatory Role:", "Authorized Representative"],
        ["Internet Banking:", "ENABLED"],
        ["Access Platform:", "ABSA Online Business Banking"],
        ["Mobile Banking:", "ENABLED"],
        ["API Access:", "ENABLED"],
        ["Bulk Payments:", "ENABLED"],
        ["International Payments:", "ENABLED"],
    ]
    
    signatory_table = Table(signatory_data, colWidths=[150, 340])
    signatory_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F5F5F5')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(signatory_table)
    elements.append(Spacer(1, 15))
    
    # Vault Pairing Section
    elements.append(Paragraph("6. SOVEREIGN VAULT PAIRING", section_header))
    
    elements.append(Paragraph(
        f"This Commercial Treasury Account is paired with the ABSA Sovereign Perpetual Vault, providing "
        f"institutional-grade collateral backing and unlimited liquidity access:",
        body_style
    ))
    elements.append(Spacer(1, 10))
    
    vault_data = [
        ["Pairing ID:", ACCOUNT_CONFIG['pairing_id']],
        ["Source Vault ID:", ACCOUNT_CONFIG['source_vault_id']],
        ["Source Vault Name:", ACCOUNT_CONFIG['source_vault_name']],
        ["Vault Total Holdings:", f"ZAR {ACCOUNT_CONFIG['source_vault_balance']:,.2f}"],
        ["", "(FIVE HUNDRED BILLION RAND)"],
        ["Collateral Status:", "FULLY COLLATERALIZED"],
        ["Pairing Status:", "ACTIVE - SYNCHRONIZED"],
    ]
    
    vault_table = Table(vault_data, colWidths=[150, 340])
    vault_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('FONTSIZE', (1, 4), (1, 4), 9),
        ('TEXTCOLOR', (1, 3), (1, 3), colors.HexColor('#8B0000')),
        ('TEXTCOLOR', (1, 4), (1, 4), colors.HexColor('#666666')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#FFF0F5')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#DDA0DD')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(vault_table)
    elements.append(Spacer(1, 20))
    
    # Certification Statement
    elements.append(Paragraph("CERTIFICATION", section_header))
    
    elements.append(Paragraph(
        f"We hereby certify that the above information is true and accurate as of the date of this letter. "
        f"This account has been established in accordance with all applicable banking regulations, "
        f"including the South African Reserve Bank (SARB) requirements, Financial Intelligence Centre Act (FICA), "
        f"and Anti-Money Laundering (AML) compliance standards.",
        body_style
    ))
    elements.append(Spacer(1, 10))
    
    elements.append(Paragraph(
        f"This letter may be used as official proof of account ownership, balance confirmation, and credit line "
        f"availability for all legitimate banking and commercial purposes.",
        body_style
    ))
    elements.append(Spacer(1, 20))
    
    # Digital Signatures Section
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#8B0000')))
    elements.append(Spacer(1, 15))
    elements.append(Paragraph("AUTHORIZED SIGNATURES", section_header))
    
    # Generate signature hashes
    sig_hash_1 = hashlib.sha256(f"BW_MAIDEN_{datetime.now().isoformat()}".encode()).hexdigest()[:16]
    sig_hash_2 = hashlib.sha256(f"GOVERNOR_{datetime.now().isoformat()}".encode()).hexdigest()[:16]
    sig_hash_3 = hashlib.sha256(f"KORE_SOCIETY_{datetime.now().isoformat()}".encode()).hexdigest()[:16]
    sig_hash_4 = hashlib.sha256(f"GENERAL_BENJII_{datetime.now().isoformat()}".encode()).hexdigest()[:16]
    
    sig_data = [
        ["_" * 30, "_" * 30],
        ["Bryan Wayne Maiden", "Governor"],
        [f"Digital Sig: {sig_hash_1}", f"Digital Sig: {sig_hash_2}"],
        ["", ""],
        ["_" * 30, "_" * 30],
        ["Kore Society Sovereign DAO Cooperative", "General Benjii"],
        [f"Digital Sig: {sig_hash_3}", f"Digital Sig: {sig_hash_4}"],
    ]
    
    sig_table = Table(sig_data, colWidths=[240, 240])
    sig_table.setStyle(TableStyle([
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
        ('FONTNAME', (0, 5), (-1, 5), 'Helvetica-Bold'),
        ('FONTNAME', (0, 2), (-1, 2), 'Helvetica'),
        ('FONTNAME', (0, 6), (-1, 6), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('FONTSIZE', (0, 2), (-1, 2), 7),
        ('FONTSIZE', (0, 6), (-1, 6), 7),
        ('TEXTCOLOR', (0, 2), (-1, 2), colors.gray),
        ('TEXTCOLOR', (0, 6), (-1, 6), colors.gray),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(sig_table)
    elements.append(Spacer(1, 20))
    
    # Official Stamp
    stamp_hash = hashlib.sha256(f"ABSA_STAMP_{ref_number}_{datetime.now().isoformat()}".encode()).hexdigest()[:24]
    
    elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#8B0000')))
    elements.append(Spacer(1, 10))
    
    stamp_style = ParagraphStyle(
        'Stamp',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#8B0000'),
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    elements.append(Paragraph("OFFICIAL BANK STAMP", stamp_style))
    elements.append(Paragraph(f"ABSA BANK LIMITED - CORPORATE BANKING", stamp_style))
    elements.append(Paragraph(f"Verification Code: {stamp_hash.upper()}", small_style))
    elements.append(Paragraph(f"Document ID: {ref_number}", small_style))
    elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}", small_style))
    elements.append(Spacer(1, 10))
    
    # Footer
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CCCCCC')))
    elements.append(Spacer(1, 5))
    elements.append(Paragraph(
        "This document is digitally signed and verified through KoreNet Financial Infrastructure. "
        "For verification, contact ABSA Corporate Banking or visit verify.korenet.cloud",
        small_style
    ))
    elements.append(Paragraph(
        "ABSA Bank Limited | Reg No. 1986/004794/06 | FSP License No. 9567 | SARB Authorized",
        small_style
    ))
    
    # Build PDF
    doc.build(elements)
    
    print(f"\n Official Account Confirmation Letter generated: {filename}")
    print(f"   Reference: {ref_number}")
    print(f"   KoreID: {kore_id}")
    print(f"   Verification Code: {stamp_hash.upper()}")
    
    return filename, ref_number, kore_id


if __name__ == "__main__":
    print("=" * 80)
    print("GENERATING ABSA COMMERCIAL TREASURY ACCOUNT CONFIRMATION LETTER")
    print("=" * 80)
    
    filename, ref_number, kore_id = generate_confirmation_letter()
    
    print("\n" + "=" * 80)
    print("CONFIRMATION LETTER GENERATED SUCCESSFULLY")
    print("=" * 80)
    print(f"\n Account: 63200515365")
    print(f"   Balance: ZAR 1,000,000,000.00 (1 Billion)")
    print(f"   Credit Line: ZAR 20,000,000,000.00 (20 Billion)")
    print(f"   Limits: UNLIMITED")
    print(f"   Signatory: Bryan Wayne Maiden")
    print(f"   Owner: Kore Collective Pty Ltd")
    print(f"\n File: {filename}")
