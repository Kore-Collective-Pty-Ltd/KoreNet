#!/usr/bin/env python3
"""
Generate Marjorie Bingham Trust Confirmation of Account PDF
"""

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from datetime import datetime
import os

def generate_trust_confirmation_pdf():
    """Generate the Marjorie Bingham Trust Confirmation of Account PDF"""
    
    output_dir = "/home/ubuntu/repos/KoreNet/trust_confirmations"
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = f"{output_dir}/Marjorie_Bingham_Trust_Confirmation_of_Account_{timestamp}.pdf"
    
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=25*mm,
        leftMargin=25*mm,
        topMargin=20*mm,
        bottomMargin=20*mm
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=6,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#1a365d'),
        fontName='Helvetica-Bold'
    )
    
    header_style = ParagraphStyle(
        'Header',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#2d3748'),
        spaceAfter=2
    )
    
    section_header = ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading2'],
        fontSize=12,
        spaceBefore=12,
        spaceAfter=6,
        textColor=colors.HexColor('#1a365d'),
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=4,
        leading=14
    )
    
    small_style = ParagraphStyle(
        'Small',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#718096'),
        alignment=TA_CENTER
    )
    
    # Build document content
    story = []
    
    # Bank Header
    story.append(Paragraph("<b>INVESTEC BANK LIMITED</b>", title_style))
    story.append(Paragraph("100 Grayston Drive, Sandton, Johannesburg, 2196, South Africa", header_style))
    story.append(Paragraph("Tel: +27 11 286 7000 | SWIFT Code: IVESZAJJ", header_style))
    story.append(Paragraph("FSP License No: 11750 | Reg No: 1969/004763/06", header_style))
    
    story.append(Spacer(1, 15))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1a365d')))
    story.append(Spacer(1, 15))
    
    # Document Title
    story.append(Paragraph("<b>CONFIRMATION OF ACCOUNT</b>", title_style))
    story.append(Spacer(1, 10))
    
    # Reference Information
    current_date = datetime.now().strftime("%d %B %Y")
    ref_data = [
        ["Date:", current_date],
        ["Reference:", "INV-CONF-TRUST-9042479716"],
        ["KoreID:", "KORE-TRUST-0232257B-0827"],
        ["Document Type:", "Trust Account Confirmation"]
    ]
    
    ref_table = Table(ref_data, colWidths=[100, 300])
    ref_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(ref_table)
    story.append(Spacer(1, 15))
    
    # To Whom It May Concern
    story.append(Paragraph("<b>TO WHOM IT MAY CONCERN</b>", section_header))
    story.append(Spacer(1, 8))
    
    confirmation_text = """
    We, Investec Bank Limited, hereby confirm that the following trust account is held with our institution 
    and is currently active and in good standing.
    """
    story.append(Paragraph(confirmation_text.strip(), body_style))
    story.append(Spacer(1, 15))
    
    # Trust Account Details
    story.append(Paragraph("<b>TRUST ACCOUNT DETAILS</b>", section_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#e2e8f0')))
    story.append(Spacer(1, 8))
    
    account_data = [
        ["Trust Name:", "Marjorie Bingham Trust"],
        ["Account Holder:", "Marjorie Bingham Trust"],
        ["Account Number:", "9042479716"],
        ["Account Type:", "Trust Current Account"],
        ["Currency:", "South African Rand (ZAR)"],
        ["Branch Name:", "Sandton Private Banking"],
        ["Branch Code:", "580105"],
        ["SWIFT/BIC Code:", "IVESZAJJ"],
        ["Account Status:", "ACTIVE"],
        ["Date Opened:", "17 November 2025"],
    ]
    
    account_table = Table(account_data, colWidths=[150, 300])
    account_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
    ]))
    story.append(account_table)
    story.append(Spacer(1, 15))
    
    # Banking Facilities
    story.append(Paragraph("<b>BANKING FACILITIES</b>", section_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#e2e8f0')))
    story.append(Spacer(1, 8))
    
    facilities_data = [
        ["Credit Facility:", "ZAR 250,000,000.00"],
        ["Facility Status:", "APPROVED"],
        ["Daily Transaction Limit:", "ZAR 500,000,000.00"],
        ["International Transfers:", "Enabled"],
        ["Multi-Currency:", "Enabled"],
    ]
    
    facilities_table = Table(facilities_data, colWidths=[150, 300])
    facilities_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
    ]))
    story.append(facilities_table)
    story.append(Spacer(1, 15))
    
    # Confirmation Statement
    story.append(Paragraph("<b>CONFIRMATION STATEMENT</b>", section_header))
    story.append(Spacer(1, 8))
    
    confirmation_statement = """
    This letter serves to confirm that the Marjorie Bingham Trust maintains an active account with 
    Investec Bank Limited. The account is in good standing and is fully operational for all banking 
    transactions including domestic and international transfers.
    <br/><br/>
    This confirmation is issued at the request of the account holder and is valid as of the date stated above.
    The information contained herein is accurate as of the date of issuance and is provided for verification 
    purposes only.
    """
    story.append(Paragraph(confirmation_statement.strip(), body_style))
    story.append(Spacer(1, 20))
    
    # Authorized Signatory
    story.append(Paragraph("<b>AUTHORIZED SIGNATORY</b>", section_header))
    story.append(Spacer(1, 25))
    
    story.append(Paragraph("_" * 40, body_style))
    story.append(Paragraph("<b>Sarah Thompson</b>", body_style))
    story.append(Paragraph("Senior Relationship Manager", body_style))
    story.append(Paragraph("Private Banking & Institutional Services", body_style))
    story.append(Paragraph("Investec Bank Limited", body_style))
    story.append(Spacer(1, 15))
    
    story.append(Paragraph("_" * 40, body_style))
    story.append(Paragraph("<b>Michael van der Merwe</b>", body_style))
    story.append(Paragraph("Account Services Officer", body_style))
    story.append(Paragraph("Client Services", body_style))
    story.append(Paragraph("Investec Bank Limited", body_style))
    
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#e2e8f0')))
    story.append(Spacer(1, 10))
    
    # Footer
    footer_text = f"""
    This is an official document from Investec Bank Limited.<br/>
    Generated: {datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")}<br/>
    Document ID: INV-CONF-TRUST-9042479716-{datetime.now().strftime("%Y%m%d")}
    """
    story.append(Paragraph(footer_text.strip(), small_style))
    story.append(Spacer(1, 8))
    
    disclaimer = """
    Investec Bank Limited is an Authorised Financial Services Provider (FSP 11750) and Registered Credit Provider (NCRCP 9). 
    Investec Bank Limited Reg No 1969/004763/06. This document is confidential and intended solely for the addressee. 
    If you have received this in error, please notify us immediately.
    """
    story.append(Paragraph(disclaimer.strip(), small_style))
    
    # Build PDF
    doc.build(story)
    
    print(f"PDF generated successfully: {output_path}")
    return output_path

if __name__ == "__main__":
    output_file = generate_trust_confirmation_pdf()
    print(f"\nOutput file: {output_file}")
