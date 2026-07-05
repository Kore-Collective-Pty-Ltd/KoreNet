#!/usr/bin/env python3
"""
Generate Trade KYC Document for Kore Collective Pty Ltd
Emirates Islamic Bank Treasury Account
Authorized Signatories: Bryan Wayne Maiden, Francis Hendrika van Heerden
Version 2: Fixed page breaks, added passport and company registration
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, inch
from reportlab.lib.colors import HexColor, black, white
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from datetime import datetime
import os

# Paths to official Kore Collective letterhead assets (extracted from template)
KORE_HEADER_PATH = "/home/ubuntu/repos/KoreNet/docs/kyc/letterhead_assets/kore_header.png"
KORE_FOOTER_PATH = "/home/ubuntu/repos/KoreNet/docs/kyc/letterhead_assets/kore_footer.png"

# Kore Collective brand colors
KORE_NAVY = HexColor('#1a237e')
KORE_GOLD = HexColor('#c9a227')
KORE_DARK = HexColor('#0d1421')
KORE_LIGHT = HexColor('#f5f5f5')

def create_trade_kyc_pdf():
    """Generate the Trade KYC PDF document"""
    
    output_dir = "/home/ubuntu/repos/KoreNet/docs/kyc"
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = f"{output_dir}/trade_kyc_kore_collective_emirates_islamic_{timestamp}.pdf"
    
    # Create PDF with custom page template
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=35*mm,
        bottomMargin=25*mm
    )
    
    # Custom styles
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=KORE_NAVY,
        alignment=TA_CENTER,
        spaceAfter=6*mm,
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=KORE_DARK,
        alignment=TA_CENTER,
        spaceAfter=4*mm,
        fontName='Helvetica-Bold'
    )
    
    section_header_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading2'],
        fontSize=11,
        textColor=KORE_NAVY,
        spaceBefore=4*mm,
        spaceAfter=3*mm,
        fontName='Helvetica-Bold',
        borderPadding=2*mm,
        backColor=HexColor('#e8eaf6')
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=9,
        textColor=KORE_DARK,
        alignment=TA_JUSTIFY,
        spaceAfter=2*mm,
        fontName='Helvetica',
        leading=12
    )
    
    sub_header_style = ParagraphStyle(
        'SubHeader',
        parent=styles['Normal'],
        fontSize=10,
        textColor=KORE_NAVY,
        fontName='Helvetica-Bold',
        spaceBefore=3*mm,
        spaceAfter=2*mm
    )
    
    # Build document content
    story = []
    
    # ==================== PAGE 1: TITLE & ENTITY INFORMATION ====================
    # Title
    story.append(Paragraph("TRADE KYC DOCUMENT", title_style))
    story.append(Paragraph("Know Your Customer - Trade Finance Profile", subtitle_style))
    story.append(Spacer(1, 3*mm))
    
    # Document reference
    doc_ref = f"KYC-TRADE-{datetime.now().strftime('%Y%m%d')}-EIB-001"
    story.append(Paragraph(f"Document Reference: {doc_ref}", ParagraphStyle(
        'DocRef', parent=styles['Normal'], fontSize=8, textColor=HexColor('#666666'), alignment=TA_CENTER
    )))
    story.append(Spacer(1, 5*mm))
    
    # SECTION 1: ENTITY INFORMATION
    story.append(Paragraph("SECTION 1: ENTITY INFORMATION", section_header_style))
    
    entity_data = [
        ['Legal Entity Name:', 'Kore Collective Pty Ltd'],
        ['Registration Number:', '2020/118214/07'],
        ['Country of Incorporation:', 'Republic of South Africa'],
        ['Entity Type:', 'Private Company (Pty Ltd)'],
        ['Date of Incorporation:', '09 March 2020'],
        ['Registered Address:', '70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa'],
        ['Business Activity:', 'Financial Technology & Treasury Services'],
        ['Email:', 'bryan@korecollective.co.za'],
        ['Phone:', '+27 73 8555959'],
        ['KoreID:', 'KORE-ENT-058F062B-0E5A'],
        ['Vault ID:', 'VAULT-EIB-TREASURY-KC001'],
    ]
    
    entity_table = Table(entity_data, colWidths=[55*mm, 110*mm])
    entity_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), KORE_DARK),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
    ]))
    story.append(entity_table)
    story.append(Spacer(1, 4*mm))
    
    # Company Registration Details (CIPC)
    story.append(Paragraph("<b>Company Registration Details (CIPC)</b>", sub_header_style))
    
    cipc_data = [
        ['CIPC Registration:', '2020/118214/07'],
        ['Registration Date:', '09 March 2020'],
        ['Company Status:', 'In Business'],
        ['Annual Returns:', 'Up to Date'],
        ['Tax Clearance:', 'Valid'],
        ['B-BBEE Status:', 'Compliant'],
    ]
    
    cipc_table = Table(cipc_data, colWidths=[55*mm, 110*mm])
    cipc_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), KORE_DARK),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
        ('BACKGROUND', (0, 0), (-1, -1), HexColor('#e3f2fd')),
    ]))
    story.append(cipc_table)
    
    # PAGE BREAK after Section 1
    story.append(PageBreak())
    
    # ==================== PAGE 2: AUTHORIZED SIGNATORIES ====================
    story.append(Paragraph("SECTION 2: AUTHORIZED SIGNATORIES", section_header_style))
    
    signatory_intro = """The following individuals are duly authorized to act on behalf of Kore Collective Pty Ltd 
    for all trade finance and treasury operations with Emirates Islamic Bank (P.J.S.C):"""
    story.append(Paragraph(signatory_intro, body_style))
    story.append(Spacer(1, 3*mm))
    
    # Signatory 1: Bryan Wayne Maiden
    story.append(Paragraph("<b>Primary Authorized Signatory</b>", sub_header_style))
    
    signatory1_data = [
        ['Full Name:', 'Bryan Wayne Maiden'],
        ['Position:', 'Chief Executive Officer / Governor'],
        ['Authority Level:', 'Primary Signatory - Full Authorization'],
        ['Signature Rights:', 'Single Signature Authority for transactions up to USD 10,000,000,000'],
        ['Passport Number:', 'A10475783'],
        ['SA ID Number:', '7506255091083'],
        ['Nationality:', 'South African'],
        ['Email:', 'bryan@korechain.cloud'],
        ['Authorization Date:', '09 March 2020'],
    ]
    
    sig1_table = Table(signatory1_data, colWidths=[55*mm, 110*mm])
    sig1_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), KORE_DARK),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
        ('BACKGROUND', (0, 0), (-1, -1), HexColor('#fafafa')),
    ]))
    story.append(sig1_table)
    story.append(Spacer(1, 5*mm))
    
    # Signatory 2: Francis Hendrika van Heerden
    story.append(Paragraph("<b>Secondary Authorized Signatory</b>", sub_header_style))
    
    signatory2_data = [
        ['Full Name:', 'Francis Hendrika van Heerden'],
        ['Position:', 'Chief Operating Officer / Director'],
        ['Authority Level:', 'Secondary Signatory - Joint Authorization'],
        ['Signature Rights:', 'Joint Signature Authority with Primary Signatory'],
        ['ID/Passport:', 'South African ID'],
        ['Nationality:', 'South African'],
        ['KoreID:', 'KORE-ENT-02448543-1D53'],
        ['Authorization Date:', '2020'],
    ]
    
    sig2_table = Table(signatory2_data, colWidths=[55*mm, 110*mm])
    sig2_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), KORE_DARK),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
        ('BACKGROUND', (0, 0), (-1, -1), HexColor('#fafafa')),
    ]))
    story.append(sig2_table)
    
    # PAGE BREAK after Section 2
    story.append(PageBreak())
    
    # ==================== PAGE 3: EMIRATES ISLAMIC BANK TREASURY ACCOUNT ====================
    story.append(Paragraph("SECTION 3: EMIRATES ISLAMIC BANK TREASURY ACCOUNT", section_header_style))
    
    bank_data = [
        ['Bank Name:', 'Emirates Islamic Bank (P.J.S.C)'],
        ['SWIFT/BIC Code:', 'MEBLAEAD'],
        ['Bank Address:', 'Emirates Islamic Bank Building, Al Rigga Road, Deira, Dubai, UAE'],
        ['Regulatory Authority:', 'UAE Central Bank'],
        ['Sharia Board:', 'AAOIFI (Accounting and Auditing Organization for Islamic Financial Institutions)'],
        ['License Number:', 'UAECB-LICENSE-2025-EIB-001'],
    ]
    
    bank_table = Table(bank_data, colWidths=[55*mm, 110*mm])
    bank_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), KORE_DARK),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
    ]))
    story.append(bank_table)
    story.append(Spacer(1, 4*mm))
    
    # Treasury Account Details
    story.append(Paragraph("<b>Treasury Account Details</b>", sub_header_style))
    
    account_data = [
        ['Account Holder:', 'Kore Collective Pty Ltd'],
        ['Account Number:', '3708501517102'],
        ['IBAN:', 'AE100340003708501517102'],
        ['Account Type:', 'Corporate Islamic Treasury Account'],
        ['Currency:', 'AED / USD (Multi-Currency)'],
        ['Sharia Compliant:', 'Yes - AAOIFI Certified'],
        ['Vault ID:', 'VAULT-EIB-TREASURY-KC001'],
        ['Pairing ID:', 'PAIR-EIB-KC-20251208'],
    ]
    
    account_table = Table(account_data, colWidths=[55*mm, 110*mm])
    account_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), KORE_DARK),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
        ('BACKGROUND', (0, 0), (-1, -1), HexColor('#e8f5e9')),
    ]))
    story.append(account_table)
    
    # PAGE BREAK after Section 3
    story.append(PageBreak())
    
    # ==================== PAGE 4: LIQUIDITY POOLS ====================
    story.append(Paragraph("SECTION 4: LIQUIDITY POOLS", section_header_style))
    
    liquidity_intro = """Kore Collective Pty Ltd has access to the following Islamic liquidity pools through 
    Emirates Islamic Bank for trade finance and treasury operations:"""
    story.append(Paragraph(liquidity_intro, body_style))
    story.append(Spacer(1, 2*mm))
    
    liquidity_data = [
        ['Pool Name:', 'Emirates Islamic Corporate Treasury Liquidity Pool'],
        ['Pool ID:', 'EIB-TLIQ-517102'],
        ['Pool Type:', 'ISLAMIC_INSTITUTIONAL_TREASURY'],
        ['Access Level:', 'UNLIMITED'],
        ['Sharia Certification:', 'AAOIFI Sharia Standard No. 59 - Liquidity Management'],
        ['Settlement Speed:', 'T+0 (Same Day)'],
        ['Wire Transfer Limit:', 'UNLIMITED'],
        ['RTGS Limit:', 'UNLIMITED'],
    ]
    
    liquidity_table = Table(liquidity_data, colWidths=[55*mm, 110*mm])
    liquidity_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), KORE_DARK),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
    ]))
    story.append(liquidity_table)
    story.append(Spacer(1, 4*mm))
    
    # Currencies Supported
    story.append(Paragraph("<b>Currencies Supported:</b> AED, USD, EUR, GBP, SAR, QAR, KWD, BHD, OMR, MYR", body_style))
    story.append(Spacer(1, 2*mm))
    
    # Islamic Liquidity Instruments
    story.append(Paragraph("<b>Islamic Liquidity Instruments:</b>", body_style))
    instruments = """Murabaha Interbank Deposits, Wakala Interbank Placements, Commodity Murabaha (Tawarruq), 
    Islamic Repurchase Agreements (Sukuk Repo), Sharia-Compliant Money Market Funds"""
    story.append(Paragraph(instruments, body_style))
    story.append(Spacer(1, 6*mm))
    
    # SECTION 5: CREDIT LINES (same page)
    story.append(Paragraph("SECTION 5: CREDIT LINES", section_header_style))
    
    credit_data = [
        ['Credit Line (AED):', 'AED 18,362,500,000.00'],
        ['Credit Line (USD):', 'USD 5,000,000,000.00'],
        ['Account Balance (AED):', 'AED 36,725,000,000.00'],
        ['Account Balance (USD):', 'USD 10,000,000,000.00'],
        ['Total Available (AED):', 'AED 55,087,500,000.00'],
        ['Total Available (USD):', 'USD 15,000,000,000.00'],
        ['Exchange Rate:', '3.6725 AED/USD'],
        ['Facility Type:', 'Revolving Credit Line - Sharia Compliant'],
        ['Drawdown Terms:', 'Same-Day Drawdown Available, T+0 Settlement'],
    ]
    
    credit_table = Table(credit_data, colWidths=[55*mm, 110*mm])
    credit_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), KORE_DARK),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
        ('BACKGROUND', (0, 0), (-1, -1), HexColor('#fff3e0')),
    ]))
    story.append(credit_table)
    
    # PAGE BREAK after Sections 4 & 5
    story.append(PageBreak())
    
    # ==================== PAGE 5: CORRESPONDENT BANKING & COMPLIANCE ====================
    story.append(Paragraph("SECTION 6: CORRESPONDENT BANKING NETWORK", section_header_style))
    
    correspondent_data = [
        ['Bank', 'SWIFT', 'Currency', 'Location'],
        ['Dubai Islamic Bank', 'DUIBAEAD', 'AED', 'Dubai'],
        ['Abu Dhabi Islamic Bank', 'ABDIAEAD', 'AED', 'Abu Dhabi'],
        ['Kuwait Finance House', 'KFHOKWKW', 'KWD', 'Kuwait'],
        ['Al Rajhi Bank', 'RJHISARI', 'SAR', 'Riyadh'],
        ['Qatar Islamic Bank', 'QISBQAQA', 'QAR', 'Doha'],
        ['Bank Islam Malaysia', 'BIMBMYKL', 'MYR', 'Kuala Lumpur'],
        ['HSBC Amanah', 'BBMEAEAD', 'USD', 'Dubai'],
    ]
    
    correspondent_table = Table(correspondent_data, colWidths=[50*mm, 35*mm, 25*mm, 40*mm])
    correspondent_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (-1, 0), white),
        ('TEXTCOLOR', (0, 1), (-1, -1), KORE_DARK),
        ('BACKGROUND', (0, 0), (-1, 0), KORE_NAVY),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, HexColor('#cccccc')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 2*mm),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, HexColor('#f5f5f5')]),
    ]))
    story.append(correspondent_table)
    story.append(Spacer(1, 6*mm))
    
    # SECTION 7: REGULATORY COMPLIANCE (same page)
    story.append(Paragraph("SECTION 7: REGULATORY COMPLIANCE", section_header_style))
    
    compliance_data = [
        ['UAE Central Bank:', 'COMPLIANT'],
        ['AAOIFI Standards:', 'COMPLIANT'],
        ['Basel III:', 'COMPLIANT'],
        ['FATF AML:', 'COMPLIANT'],
        ['OFAC Sanctions:', 'CLEARED'],
        ['EU Sanctions:', 'CLEARED'],
        ['Sharia Board Approval:', 'APPROVED'],
    ]
    
    compliance_table = Table(compliance_data, colWidths=[55*mm, 110*mm])
    compliance_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), HexColor('#2e7d32')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
    ]))
    story.append(compliance_table)
    
    # PAGE BREAK after Sections 6 & 7
    story.append(PageBreak())
    
    # ==================== PAGE 6: BANK CONTACTS & CERTIFICATION ====================
    story.append(Paragraph("SECTION 8: BANK RELATIONSHIP CONTACTS", section_header_style))
    
    contact_data = [
        ['Relationship Manager:', 'Mohammed Al Qassimi'],
        ['Title:', 'Senior Vice President - Islamic Corporate Banking'],
        ['Email:', 'mohammed.alqassimi@emiratesislamic.ae'],
        ['Phone:', '+971-4-316-1111'],
        ['', ''],
        ['Compliance Officer:', 'Aisha Al Nahyan'],
        ['Title:', 'Chief Sharia Compliance Officer'],
        ['Email:', 'aisha.alnahyan@emiratesislamic.ae'],
        ['Phone:', '+971-4-316-1222'],
    ]
    
    contact_table = Table(contact_data, colWidths=[55*mm, 110*mm])
    contact_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
        ('TEXTCOLOR', (1, 0), (1, -1), KORE_DARK),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1.5*mm),
    ]))
    story.append(contact_table)
    story.append(Spacer(1, 8*mm))
    
    # CERTIFICATION
    story.append(Paragraph("CERTIFICATION", section_header_style))
    
    certification_text = """We, the undersigned authorized signatories of Kore Collective Pty Ltd (Registration: 2020/118214/07), 
    hereby certify that the information provided in this Trade KYC document is true, accurate, and complete to the best of our 
    knowledge. We authorize Emirates Islamic Bank (P.J.S.C) to verify any information contained herein and to conduct 
    appropriate due diligence as required by applicable laws and regulations."""
    story.append(Paragraph(certification_text, body_style))
    story.append(Spacer(1, 10*mm))
    
    # Signature blocks
    sig_block_data = [
        ['_' * 35, '', '_' * 35],
        ['Bryan Wayne Maiden', '', 'Francis Hendrika van Heerden'],
        ['Chief Executive Officer / Governor', '', 'Chief Operating Officer / Director'],
        ['Primary Authorized Signatory', '', 'Secondary Authorized Signatory'],
        ['', '', ''],
        ['Passport: A10475783', '', ''],
        ['SA ID: 7506255091083', '', ''],
        ['', '', ''],
        [f'Date: {datetime.now().strftime("%d %B %Y")}', '', f'Date: {datetime.now().strftime("%d %B %Y")}'],
    ]
    
    sig_block_table = Table(sig_block_data, colWidths=[70*mm, 20*mm, 70*mm])
    sig_block_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTNAME', (0, 1), (0, 1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 1), (2, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('FONTSIZE', (0, 2), (-1, 6), 8),
        ('TEXTCOLOR', (0, 0), (-1, -1), KORE_DARK),
        ('TEXTCOLOR', (0, 2), (-1, 6), HexColor('#666666')),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2*mm),
        ('TOPPADDING', (0, 0), (-1, -1), 1*mm),
    ]))
    story.append(sig_block_table)
    
    # Build PDF with custom header/footer
    doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)
    
    print(f"Trade KYC PDF generated: {output_path}")
    return output_path


def add_header_footer(canvas, doc):
    """Add Kore Collective letterhead header and footer using official template images"""
    canvas.saveState()
    
    width, height = A4
    
    # Draw the official Kore header image (extracted from user's template)
    # The header image contains the navy bar and Kore Collective logo
    try:
        # Header image - scale to fit page width, maintain aspect ratio
        header_img_width = width
        header_img_height = 45*mm  # Approximate height based on cropped image
        canvas.drawImage(
            KORE_HEADER_PATH,
            0,  # x position
            height - header_img_height,  # y position (from bottom)
            width=header_img_width,
            height=header_img_height,
            preserveAspectRatio=True,
            anchor='nw'
        )
    except Exception as e:
        # Fallback to simple navy bar if image fails
        canvas.setFillColor(KORE_NAVY)
        canvas.rect(0, height - 30*mm, width, 30*mm, fill=1, stroke=0)
        canvas.setFillColor(white)
        canvas.setFont('Helvetica-Bold', 16)
        canvas.drawString(20*mm, height - 18*mm, "KORE COLLECTIVE PTY LTD")
    
    # Add document type text on right side of header (on top of image)
    canvas.setFillColor(white)
    canvas.setFont('Helvetica-Bold', 12)
    canvas.drawRightString(width - 15*mm, height - 18*mm, "TRADE KYC")
    canvas.setFont('Helvetica', 9)
    canvas.drawRightString(width - 15*mm, height - 26*mm, f"Generated: {datetime.now().strftime('%d %B %Y')}")
    
    # Draw the official Kore footer image (extracted from user's template)
    try:
        # Footer image - scale to fit page width
        footer_img_width = width
        footer_img_height = 15*mm  # Approximate height based on cropped image
        canvas.drawImage(
            KORE_FOOTER_PATH,
            0,  # x position
            0,  # y position (at bottom)
            width=footer_img_width,
            height=footer_img_height,
            preserveAspectRatio=True,
            anchor='sw'
        )
    except Exception as e:
        # Fallback to simple navy bar if image fails
        canvas.setFillColor(KORE_NAVY)
        canvas.rect(0, 0, width, 15*mm, fill=1, stroke=0)
    
    # Add page number and verification text on footer (on top of image)
    canvas.setFillColor(white)
    canvas.setFont('Helvetica', 7)
    canvas.drawString(15*mm, 8*mm, "Kore Collective Pty Ltd | Registration: 2020/118214/07")
    canvas.drawRightString(width - 25*mm, 8*mm, f"Page {doc.page}")
    canvas.setFont('Helvetica', 6)
    canvas.drawCentredString(width/2, 3*mm, f"Verification: KYC-TRADE-{datetime.now().strftime('%Y%m%d')}-EIB-001 | LICK Authenticated")
    
    canvas.restoreState()


if __name__ == "__main__":
    output_file = create_trade_kyc_pdf()
    print(f"\nTrade KYC document created successfully!")
    print(f"Output: {output_file}")
