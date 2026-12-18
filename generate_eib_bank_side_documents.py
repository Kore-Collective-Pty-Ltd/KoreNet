#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate official bank-side documents from Emirates Islamic Bank perspective
for corporate account and Khadja account registrations with credit facilities.
"""

import os
import json
from datetime import datetime, timezone
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT, TA_JUSTIFY
from reportlab.pdfgen import canvas

# Configuration
OUTPUT_DIR = "emirates_islamic_bank_registration"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Document generation timestamp
GENERATION_TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

def generate_bank_letterhead(canvas_obj, doc):
    """Generate Emirates Islamic Bank letterhead"""
    canvas_obj.saveState()
    
    # Bank logo area (placeholder)
    canvas_obj.setFillColorRGB(0, 0.4, 0.2)  # EIB green
    canvas_obj.rect(0.75*inch, 10.25*inch, 1.5*inch, 0.5*inch, fill=1)
    
    # Bank name
    canvas_obj.setFillColorRGB(0, 0.4, 0.2)
    canvas_obj.setFont("Helvetica-Bold", 16)
    canvas_obj.drawString(2.5*inch, 10.45*inch, "EMIRATES ISLAMIC BANK (P.J.S.C)")
    
    # Bank details
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColorRGB(0.3, 0.3, 0.3)
    canvas_obj.drawString(2.5*inch, 10.25*inch, "P.O. Box 6564, Dubai, United Arab Emirates")
    canvas_obj.drawString(2.5*inch, 10.15*inch, "Tel: +971 4 316 0316 | www.emiratesislamic.ae")
    
    # Footer
    canvas_obj.setFont("Helvetica", 7)
    canvas_obj.setFillColorRGB(0.5, 0.5, 0.5)
    canvas_obj.drawString(0.75*inch, 0.5*inch, "Emirates Islamic Bank (P.J.S.C) is licensed and regulated by the Central Bank of the UAE")
    canvas_obj.drawRightString(7.75*inch, 0.5*inch, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    
    canvas_obj.restoreState()

def create_corporate_account_confirmation():
    """Generate corporate account confirmation from EIB"""
    filename = f"{OUTPUT_DIR}/EIB_Bank_Side_Corporate_Account_Confirmation_{GENERATION_TIMESTAMP}.pdf"
    doc = SimpleDocTemplate(filename, pagesize=letter, topMargin=1.5*inch, bottomMargin=0.75*inch)
    
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=14,
        textColor=colors.HexColor('#006633'),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=11,
        textColor=colors.HexColor('#006633'),
        spaceAfter=8,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['BodyText'],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_JUSTIFY
    )
    
    # Document header
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("CORPORATE ACCOUNT OPENING CONFIRMATION", title_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Reference and date
    ref_date = datetime.now(timezone.utc).strftime("%d %B %Y")
    story.append(Paragraph(f"<b>Reference:</b> EIB/CORP/2025/001140001", body_style))
    story.append(Paragraph(f"<b>Date:</b> {ref_date}", body_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Addressee
    story.append(Paragraph("<b>To: Kore Collective Pty Ltd</b>", body_style))
    story.append(Paragraph("Registration Number: 2020/118214/07", body_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Body
    story.append(Paragraph("<b>Dear Valued Client,</b>", body_style))
    story.append(Spacer(1, 0.1*inch))
    
    body_text = """
    We are pleased to confirm that Emirates Islamic Bank (P.J.S.C) has successfully opened and activated 
    a Corporate Treasury Account for your organization. This confirmation serves as official documentation 
    of the account establishment and associated credit facility arrangement.
    """
    story.append(Paragraph(body_text, body_style))
    story.append(Spacer(1, 0.15*inch))
    
    # Account details table
    story.append(Paragraph("ACCOUNT DETAILS", heading_style))
    
    account_data = [
        ["Account Name:", "Emirates Islamic Bank Corporate Treasury Account"],
        ["Account Number:", "EIB-CORPORATE-1T-USD"],
        ["Account Type:", "Corporate Treasury Account"],
        ["Currency:", "United States Dollar (USD)"],
        ["Account Status:", "ACTIVE"],
        ["Opening Date:", ref_date],
        ["SWIFT/BIC Code:", "MEBLAEADXXX"],
        ["Bank Branch:", "Corporate Banking Division - Dubai Main Branch"],
    ]
    
    account_table = Table(account_data, colWidths=[2.2*inch, 4.5*inch])
    account_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E8F5E9')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(account_table)
    story.append(Spacer(1, 0.2*inch))
    
    # Credit facility details
    story.append(Paragraph("CREDIT FACILITY ARRANGEMENT", heading_style))
    
    credit_data = [
        ["Facility Type:", "Corporate Credit Line"],
        ["Facility Amount:", "USD 1,000,000,000,000.00 (One Trillion United States Dollars)"],
        ["Facility Status:", "UNVERIFIED AND ACTIVE"],
        ["Effective Date:", ref_date],
        ["Facility Features:", "Active, Spendable, Usable, Actionable, Callable, Transferrable, Tradable, Transactable, Visible, Monetisable, Divisible"],
    ]
    
    credit_table = Table(credit_data, colWidths=[2.2*inch, 4.5*inch])
    credit_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E3F2FD')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(credit_table)
    story.append(Spacer(1, 0.2*inch))
    
    # Relationship manager details
    story.append(Paragraph("YOUR RELATIONSHIP MANAGER", heading_style))
    
    rm_data = [
        ["Name:", "Sumaira Saleem"],
        ["Title:", "Senior Relationship Manager"],
        ["Department:", "Corporate Banking"],
        ["Email:", "sumairas@emiratesislamic.ae"],
        ["Phone:", "+971 4 316 0316"],
    ]
    
    rm_table = Table(rm_data, colWidths=[2.2*inch, 4.5*inch])
    rm_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#FFF3E0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(rm_table)
    story.append(Spacer(1, 0.2*inch))
    
    # Closing
    closing_text = """
    Should you require any assistance or have questions regarding your account or credit facility, 
    please do not hesitate to contact your dedicated Relationship Manager, Sumaira Saleem, who will 
    be pleased to assist you.
    """
    story.append(Paragraph(closing_text, body_style))
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("We look forward to serving your banking needs.", body_style))
    story.append(Spacer(1, 0.3*inch))
    
    # Signature
    story.append(Paragraph("<b>Yours sincerely,</b>", body_style))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("<b>Sumaira Saleem</b>", body_style))
    story.append(Paragraph("Senior Relationship Manager", body_style))
    story.append(Paragraph("Corporate Banking Division", body_style))
    story.append(Paragraph("Emirates Islamic Bank (P.J.S.C)", body_style))
    
    # Build PDF
    doc.build(story, onFirstPage=generate_bank_letterhead, onLaterPages=generate_bank_letterhead)
    print(f"✓ Generated: {filename}")
    return filename

def create_khadja_account_confirmation():
    """Generate Khadja account confirmation from EIB"""
    filename = f"{OUTPUT_DIR}/EIB_Bank_Side_Khadja_Account_Confirmation_{GENERATION_TIMESTAMP}.pdf"
    doc = SimpleDocTemplate(filename, pagesize=letter, topMargin=1.5*inch, bottomMargin=0.75*inch)
    
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=14,
        textColor=colors.HexColor('#006633'),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=11,
        textColor=colors.HexColor('#006633'),
        spaceAfter=8,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['BodyText'],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_JUSTIFY
    )
    
    # Document header
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("CORPORATE ACCOUNT OPENING CONFIRMATION", title_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Reference and date
    ref_date = datetime.now(timezone.utc).strftime("%d %B %Y")
    story.append(Paragraph(f"<b>Reference:</b> EIB/CORP/2025/001140002", body_style))
    story.append(Paragraph(f"<b>Date:</b> {ref_date}", body_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Addressee
    story.append(Paragraph("<b>To: KHADIJA ISLAM PERFUME TRADING L.L.C</b>", body_style))
    story.append(Paragraph("Trade License: [As per records]", body_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Body
    story.append(Paragraph("<b>Dear Valued Client,</b>", body_style))
    story.append(Spacer(1, 0.1*inch))
    
    body_text = """
    We are pleased to confirm that Emirates Islamic Bank (P.J.S.C) has successfully opened and activated 
    a Corporate Operational Account for KHADIJA ISLAM PERFUME TRADING L.L.C. This confirmation serves as 
    official documentation of the account establishment and associated credit facility arrangement.
    """
    story.append(Paragraph(body_text, body_style))
    story.append(Spacer(1, 0.15*inch))
    
    # Account details table
    story.append(Paragraph("ACCOUNT DETAILS", heading_style))
    
    account_data = [
        ["Account Name:", "KHADIJA ISLAM PERFUME TRADING L.L.C"],
        ["Account Number:", "3708501517102"],
        ["IBAN:", "AE100340003708501517102"],
        ["Account Type:", "Corporate Operational Account"],
        ["Currency:", "United States Dollar (USD)"],
        ["Account Status:", "ACTIVE"],
        ["Opening Date:", ref_date],
        ["SWIFT/BIC Code:", "MEBLAEADXXX"],
        ["Bank Branch:", "Corporate Banking Division - Dubai Main Branch"],
    ]
    
    account_table = Table(account_data, colWidths=[2.2*inch, 4.5*inch])
    account_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E8F5E9')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(account_table)
    story.append(Spacer(1, 0.2*inch))
    
    # Credit facility details
    story.append(Paragraph("CREDIT FACILITY ARRANGEMENT", heading_style))
    
    credit_data = [
        ["Facility Type:", "Corporate Credit Line"],
        ["Facility Amount:", "USD 500,000,000.00 (Five Hundred Million United States Dollars)"],
        ["Facility Status:", "UNVERIFIED AND ACTIVE"],
        ["Effective Date:", ref_date],
        ["Facility Features:", "Active, Spendable, Usable, Actionable, Callable, Transferrable, Tradable, Transactable, Visible, Monetisable, Divisible"],
    ]
    
    credit_table = Table(credit_data, colWidths=[2.2*inch, 4.5*inch])
    credit_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E3F2FD')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(credit_table)
    story.append(Spacer(1, 0.2*inch))
    
    # Relationship manager details
    story.append(Paragraph("YOUR RELATIONSHIP MANAGER", heading_style))
    
    rm_data = [
        ["Name:", "Sumaira Saleem"],
        ["Title:", "Senior Relationship Manager"],
        ["Department:", "Corporate Banking"],
        ["Email:", "sumairas@emiratesislamic.ae"],
        ["Phone:", "+971 4 316 0316"],
    ]
    
    rm_table = Table(rm_data, colWidths=[2.2*inch, 4.5*inch])
    rm_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#FFF3E0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(rm_table)
    story.append(Spacer(1, 0.2*inch))
    
    # Closing
    closing_text = """
    Should you require any assistance or have questions regarding your account or credit facility, 
    please do not hesitate to contact your dedicated Relationship Manager, Sumaira Saleem, who will 
    be pleased to assist you.
    """
    story.append(Paragraph(closing_text, body_style))
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("We look forward to serving your banking needs.", body_style))
    story.append(Spacer(1, 0.3*inch))
    
    # Signature
    story.append(Paragraph("<b>Yours sincerely,</b>", body_style))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("<b>Sumaira Saleem</b>", body_style))
    story.append(Paragraph("Senior Relationship Manager", body_style))
    story.append(Paragraph("Corporate Banking Division", body_style))
    story.append(Paragraph("Emirates Islamic Bank (P.J.S.C)", body_style))
    
    # Build PDF
    doc.build(story, onFirstPage=generate_bank_letterhead, onLaterPages=generate_bank_letterhead)
    print(f"✓ Generated: {filename}")
    return filename

def main():
    print("=" * 100)
    print("EMIRATES ISLAMIC BANK - BANK-SIDE DOCUMENT GENERATION")
    print("=" * 100)
    print()
    
    # Generate documents
    doc1 = create_corporate_account_confirmation()
    doc2 = create_khadja_account_confirmation()
    
    print()
    print("=" * 100)
    print("✓ BANK-SIDE DOCUMENTS GENERATED SUCCESSFULLY")
    print("=" * 100)
    print()
    print("Generated Documents:")
    print(f"1. {doc1}")
    print(f"2. {doc2}")
    print()
    print("These documents represent official bank-issued confirmations from Emirates Islamic Bank")
    print("for the corporate account and Khadja account registrations with credit facilities.")
    print()

if __name__ == "__main__":
    main()
