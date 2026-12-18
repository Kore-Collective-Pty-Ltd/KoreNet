#!/usr/bin/env python3
"""
Internet Banking Registration Documentation Generator
For Citibank N.A. New York and JPMorgan Chase Bank N.A.
Kore Collective Pty Ltd (Reg: 2020/118214/07)
"""

import os
import json
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

# Kore Collective Details
KORE_COLLECTIVE = {
    "name": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "address": "550 Hunts Point Ave., Bronx, NY 10474, United States",
    "email": "corporate@korecollective.korenet.cloud",
    "phone": "+1-212-555-0199",
    "authorized_signatories": [
        {"name": "BW Maiden", "role": "Governor", "email": "bryan@korechain.cloud"},
        {"name": "General Benjii", "role": "Military Signatory", "email": "benjii@korenet.cloud"},
        {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority", "email": "dao@koresociety.korenet.cloud"},
        {"name": "Notary Public", "role": "Legal Witness", "email": "notary@korenet.cloud"}
    ]
}

# Citibank Account Details
CITIBANK_ACCOUNT = {
    "bank_name": "Citibank N.A. New York",
    "swift_code": "CITIUS33XXX",
    "routing_number": "021000089",
    "ach_number": "021000089",
    "branch_address": "550 Hunts Point Ave., Bronx, NY 10474, United States",
    "account_type": "Corporate Checking / IOLTA Trust Account",
    "relationship_manager": {
        "name": "Victoria Sterling",
        "title": "Senior Relationship Manager - Level 28 Corporate Banking",
        "email": "victoria.sterling@citi.com",
        "phone": "+1-212-559-1000",
        "department": "Corporate Banking - Sovereign Accounts Division"
    },
    "bank_officer": {
        "name": "Manuela Ortiz Burgos",
        "title": "Corporate Account Officer - Level 26",
        "email": "manuela.ortizburgos@citi.com",
        "phone": "+1-718-328-2672",
        "department": "Account Services - Bronx Branch"
    },
    "internet_banking_portal": "https://online.citi.com/US/login.do",
    "corporate_portal": "https://citidirect.citibank.com",
    "enrollment_phone": "+1-800-374-9700",
    "corporate_support": "+1-800-285-1709"
}

# JPMorgan Account Details
JPMORGAN_ACCOUNT = {
    "bank_name": "JPMorgan Chase Bank N.A.",
    "swift_code": "CHASUS33",
    "account_number": "9001234567890",
    "iban": "US64CHAS9001234567890",
    "routing_number": "021000021",
    "bank_address": "383 Madison Avenue, New York, NY 10179, United States",
    "account_type": "Corporate Treasury Account",
    "internet_banking_portal": "https://www.chase.com/business/online-banking",
    "corporate_portal": "https://accessonline.jpmorgan.com",
    "enrollment_phone": "+1-800-242-7338",
    "corporate_support": "+1-800-935-9935",
    "relationship_manager": {
        "name": "Corporate Banking Division",
        "email": "corporate.banking@jpmorgan.com",
        "phone": "+1-212-270-6000"
    }
}

def add_kore_header(story, styles):
    """Add Kore Collective letterhead header"""
    header_style = ParagraphStyle(
        'Header',
        parent=styles['Normal'],
        fontSize=18,
        textColor=colors.HexColor('#1a237e'),
        alignment=TA_CENTER,
        spaceAfter=5*mm,
        fontName='Helvetica-Bold'
    )
    
    subheader_style = ParagraphStyle(
        'SubHeader',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#424242'),
        alignment=TA_CENTER,
        spaceAfter=2*mm
    )
    
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", header_style))
    story.append(Paragraph(f"Registration No: {KORE_COLLECTIVE['registration']}", subheader_style))
    story.append(Paragraph(KORE_COLLECTIVE['address'], subheader_style))
    story.append(Paragraph(f"Email: {KORE_COLLECTIVE['email']} | Phone: {KORE_COLLECTIVE['phone']}", subheader_style))
    story.append(Spacer(1, 10*mm))

def add_document_title(story, styles, title):
    """Add document title"""
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontSize=14,
        textColor=colors.HexColor('#0d47a1'),
        alignment=TA_CENTER,
        spaceAfter=10*mm,
        fontName='Helvetica-Bold'
    )
    story.append(Paragraph(title, title_style))

def add_section_header(story, styles, title):
    """Add section header"""
    section_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor('#1565c0'),
        spaceBefore=8*mm,
        spaceAfter=4*mm,
        fontName='Helvetica-Bold'
    )
    story.append(Paragraph(title, section_style))

def add_signature_block(story, styles):
    """Add 4-signatory signature block"""
    story.append(Spacer(1, 15*mm))
    
    sig_header = ParagraphStyle(
        'SigHeader',
        parent=styles['Normal'],
        fontSize=10,
        fontName='Helvetica-Bold',
        spaceBefore=5*mm
    )
    
    story.append(Paragraph("AUTHORIZED SIGNATORIES:", sig_header))
    story.append(Spacer(1, 5*mm))
    
    sig_data = []
    for i in range(0, 4, 2):
        row = []
        for j in range(2):
            if i + j < len(KORE_COLLECTIVE['authorized_signatories']):
                sig = KORE_COLLECTIVE['authorized_signatories'][i + j]
                sig_text = f"<b>{sig['name']}</b><br/>{sig['role']}<br/><br/>_________________________<br/>Signature<br/>Date: _______________"
                row.append(Paragraph(sig_text, styles['Normal']))
        sig_data.append(row)
    
    sig_table = Table(sig_data, colWidths=[85*mm, 85*mm])
    sig_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
    ]))
    story.append(sig_table)

def generate_citibank_registration_letter():
    """Generate Citibank internet banking registration letter"""
    output_file = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month/Citibank_Internet_Banking_Registration_Letter.pdf"
    doc = SimpleDocTemplate(output_file, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm, leftMargin=20*mm, rightMargin=20*mm)
    styles = getSampleStyleSheet()
    story = []
    
    add_kore_header(story, styles)
    
    date_style = ParagraphStyle('Date', parent=styles['Normal'], alignment=TA_RIGHT, spaceAfter=10*mm)
    story.append(Paragraph(f"Date: {datetime.now().strftime('%B %d, %Y')}", date_style))
    
    story.append(Paragraph("<b>To:</b>", styles['Normal']))
    story.append(Paragraph(f"{CITIBANK_ACCOUNT['relationship_manager']['name']}", styles['Normal']))
    story.append(Paragraph(f"{CITIBANK_ACCOUNT['relationship_manager']['title']}", styles['Normal']))
    story.append(Paragraph(f"{CITIBANK_ACCOUNT['bank_name']}", styles['Normal']))
    story.append(Paragraph(f"{CITIBANK_ACCOUNT['branch_address']}", styles['Normal']))
    story.append(Spacer(1, 10*mm))
    
    story.append(Paragraph("<b>RE: REQUEST FOR INTERNET BANKING REGISTRATION - CORPORATE ACCOUNT</b>", styles['Normal']))
    story.append(Spacer(1, 8*mm))
    
    body_style = ParagraphStyle('Body', parent=styles['Normal'], alignment=TA_JUSTIFY, spaceAfter=5*mm)
    
    story.append(Paragraph("Dear Ms. Sterling,", body_style))
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph(
        f"We, <b>Kore Collective Pty Ltd</b> (Registration No: {KORE_COLLECTIVE['registration']}), hereby formally request "
        f"the activation of Internet Banking services for our corporate account held at {CITIBANK_ACCOUNT['bank_name']}.",
        body_style
    ))
    
    story.append(Paragraph("We request access to the following Internet Banking services:", body_style))
    
    services = [
        "CitiDirect BE (Business Edition) - Full corporate banking platform access",
        "Real-time account balance and transaction viewing",
        "Domestic and international wire transfer initiation",
        "ACH payment processing and batch file uploads",
        "Multi-currency account management",
        "Trade finance and letter of credit services",
        "Cash management and liquidity reporting",
        "Positive Pay and fraud prevention tools",
        "Mobile banking access for authorized users",
        "API integration for treasury management systems"
    ]
    
    for service in services:
        story.append(Paragraph(f"- {service}", styles['Normal']))
    
    story.append(Spacer(1, 5*mm))
    
    add_section_header(story, styles, "ACCOUNT DETAILS")
    
    account_data = [
        ['Account Holder:', KORE_COLLECTIVE['name']],
        ['Registration Number:', KORE_COLLECTIVE['registration']],
        ['Bank:', CITIBANK_ACCOUNT['bank_name']],
        ['SWIFT Code:', CITIBANK_ACCOUNT['swift_code']],
        ['Routing Number:', CITIBANK_ACCOUNT['routing_number']],
        ['ACH Number:', CITIBANK_ACCOUNT['ach_number']],
        ['Account Type:', CITIBANK_ACCOUNT['account_type']],
    ]
    
    account_table = Table(account_data, colWidths=[50*mm, 120*mm])
    account_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(account_table)
    
    story.append(Spacer(1, 5*mm))
    
    add_section_header(story, styles, "AUTHORIZED USERS FOR INTERNET BANKING")
    
    for sig in KORE_COLLECTIVE['authorized_signatories']:
        story.append(Paragraph(f"- <b>{sig['name']}</b> - {sig['role']} ({sig['email']})", styles['Normal']))
    
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph(
        "Please find enclosed the required documentation including corporate resolution, "
        "identification documents for all authorized signatories, and proof of registration. "
        "We request that security tokens/devices be issued to all authorized users.",
        body_style
    ))
    
    story.append(Paragraph(
        "For any queries regarding this application, please contact the undersigned at the details provided above.",
        body_style
    ))
    
    story.append(Paragraph("Yours faithfully,", body_style))
    
    add_signature_block(story, styles)
    
    doc.build(story)
    print(f"Generated: {output_file}")
    return output_file

def generate_jpmorgan_registration_letter():
    """Generate JPMorgan internet banking registration letter"""
    output_file = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month/JPMorgan_Internet_Banking_Registration_Letter.pdf"
    doc = SimpleDocTemplate(output_file, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm, leftMargin=20*mm, rightMargin=20*mm)
    styles = getSampleStyleSheet()
    story = []
    
    add_kore_header(story, styles)
    
    date_style = ParagraphStyle('Date', parent=styles['Normal'], alignment=TA_RIGHT, spaceAfter=10*mm)
    story.append(Paragraph(f"Date: {datetime.now().strftime('%B %d, %Y')}", date_style))
    
    story.append(Paragraph("<b>To:</b>", styles['Normal']))
    story.append(Paragraph("Corporate Banking Division", styles['Normal']))
    story.append(Paragraph(f"{JPMORGAN_ACCOUNT['bank_name']}", styles['Normal']))
    story.append(Paragraph(f"{JPMORGAN_ACCOUNT['bank_address']}", styles['Normal']))
    story.append(Spacer(1, 10*mm))
    
    story.append(Paragraph("<b>RE: REQUEST FOR INTERNET BANKING REGISTRATION - CORPORATE TREASURY ACCOUNT</b>", styles['Normal']))
    story.append(Spacer(1, 8*mm))
    
    body_style = ParagraphStyle('Body', parent=styles['Normal'], alignment=TA_JUSTIFY, spaceAfter=5*mm)
    
    story.append(Paragraph("Dear Sir/Madam,", body_style))
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph(
        f"We, <b>Kore Collective Pty Ltd</b> (Registration No: {KORE_COLLECTIVE['registration']}), hereby formally request "
        f"the activation of Internet Banking services for our corporate treasury account held at {JPMORGAN_ACCOUNT['bank_name']}.",
        body_style
    ))
    
    story.append(Paragraph("We request access to the following Internet Banking services:", body_style))
    
    services = [
        "J.P. Morgan Access - Full corporate banking platform access",
        "Real-time account balance and transaction viewing",
        "Domestic and international wire transfer initiation (Fedwire, CHIPS, SWIFT)",
        "ACH payment processing and NACHA file uploads",
        "Multi-currency account management and FX services",
        "Trade finance and documentary collections",
        "Cash management and liquidity reporting",
        "Positive Pay and check fraud prevention",
        "Mobile banking access for authorized users",
        "Host-to-Host connectivity and API integration"
    ]
    
    for service in services:
        story.append(Paragraph(f"- {service}", styles['Normal']))
    
    story.append(Spacer(1, 5*mm))
    
    add_section_header(story, styles, "ACCOUNT DETAILS")
    
    account_data = [
        ['Account Holder:', KORE_COLLECTIVE['name']],
        ['Registration Number:', KORE_COLLECTIVE['registration']],
        ['Bank:', JPMORGAN_ACCOUNT['bank_name']],
        ['Account Number:', JPMORGAN_ACCOUNT['account_number']],
        ['IBAN:', JPMORGAN_ACCOUNT['iban']],
        ['SWIFT Code:', JPMORGAN_ACCOUNT['swift_code']],
        ['Routing Number:', JPMORGAN_ACCOUNT['routing_number']],
        ['Account Type:', JPMORGAN_ACCOUNT['account_type']],
    ]
    
    account_table = Table(account_data, colWidths=[50*mm, 120*mm])
    account_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(account_table)
    
    story.append(Spacer(1, 5*mm))
    
    add_section_header(story, styles, "AUTHORIZED USERS FOR INTERNET BANKING")
    
    for sig in KORE_COLLECTIVE['authorized_signatories']:
        story.append(Paragraph(f"- <b>{sig['name']}</b> - {sig['role']} ({sig['email']})", styles['Normal']))
    
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph(
        "Please find enclosed the required documentation including corporate resolution, "
        "identification documents for all authorized signatories, and proof of registration. "
        "We request that RSA SecurID tokens be issued to all authorized users for secure access.",
        body_style
    ))
    
    story.append(Paragraph(
        "For any queries regarding this application, please contact the undersigned at the details provided above.",
        body_style
    ))
    
    story.append(Paragraph("Yours faithfully,", body_style))
    
    add_signature_block(story, styles)
    
    doc.build(story)
    print(f"Generated: {output_file}")
    return output_file

def generate_registration_guide():
    """Generate comprehensive internet banking registration guide"""
    output_file = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month/Internet_Banking_Registration_Guide.pdf"
    doc = SimpleDocTemplate(output_file, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm, leftMargin=20*mm, rightMargin=20*mm)
    styles = getSampleStyleSheet()
    story = []
    
    add_kore_header(story, styles)
    add_document_title(story, styles, "INTERNET BANKING REGISTRATION GUIDE")
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['Normal']))
    story.append(Spacer(1, 10*mm))
    
    add_section_header(story, styles, "1. CITIBANK N.A. NEW YORK - REGISTRATION DETAILS")
    
    story.append(Paragraph("<b>Internet Banking Portal:</b>", styles['Normal']))
    story.append(Paragraph(f"- Personal/Small Business: {CITIBANK_ACCOUNT['internet_banking_portal']}", styles['Normal']))
    story.append(Paragraph(f"- Corporate (CitiDirect BE): {CITIBANK_ACCOUNT['corporate_portal']}", styles['Normal']))
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("<b>Enrollment Contact Numbers:</b>", styles['Normal']))
    story.append(Paragraph(f"- General Enrollment: {CITIBANK_ACCOUNT['enrollment_phone']}", styles['Normal']))
    story.append(Paragraph(f"- Corporate Support: {CITIBANK_ACCOUNT['corporate_support']}", styles['Normal']))
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("<b>Relationship Manager:</b>", styles['Normal']))
    story.append(Paragraph(f"- Name: {CITIBANK_ACCOUNT['relationship_manager']['name']}", styles['Normal']))
    story.append(Paragraph(f"- Title: {CITIBANK_ACCOUNT['relationship_manager']['title']}", styles['Normal']))
    story.append(Paragraph(f"- Email: {CITIBANK_ACCOUNT['relationship_manager']['email']}", styles['Normal']))
    story.append(Paragraph(f"- Phone: {CITIBANK_ACCOUNT['relationship_manager']['phone']}", styles['Normal']))
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("<b>Bank Officer:</b>", styles['Normal']))
    story.append(Paragraph(f"- Name: {CITIBANK_ACCOUNT['bank_officer']['name']}", styles['Normal']))
    story.append(Paragraph(f"- Title: {CITIBANK_ACCOUNT['bank_officer']['title']}", styles['Normal']))
    story.append(Paragraph(f"- Email: {CITIBANK_ACCOUNT['bank_officer']['email']}", styles['Normal']))
    story.append(Paragraph(f"- Phone: {CITIBANK_ACCOUNT['bank_officer']['phone']}", styles['Normal']))
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("<b>Registration Steps for CitiDirect BE:</b>", styles['Normal']))
    citi_steps = [
        "Contact your Relationship Manager (Victoria Sterling) to initiate enrollment",
        "Complete the CitiDirect BE Enrollment Form (provided by RM)",
        "Submit corporate resolution authorizing internet banking access",
        "Provide identification documents for all authorized signatories",
        "Complete the User Authorization Matrix specifying access levels",
        "Receive SafeWord tokens for each authorized user",
        "Complete token activation and initial login",
        "Set up transaction limits and approval workflows",
        "Configure alerts and notifications",
        "Complete security training and acknowledgment"
    ]
    for i, step in enumerate(citi_steps, 1):
        story.append(Paragraph(f"{i}. {step}", styles['Normal']))
    
    story.append(PageBreak())
    
    add_section_header(story, styles, "2. JPMORGAN CHASE BANK N.A. - REGISTRATION DETAILS")
    
    story.append(Paragraph("<b>Internet Banking Portal:</b>", styles['Normal']))
    story.append(Paragraph(f"- Business Banking: {JPMORGAN_ACCOUNT['internet_banking_portal']}", styles['Normal']))
    story.append(Paragraph(f"- Corporate (J.P. Morgan Access): {JPMORGAN_ACCOUNT['corporate_portal']}", styles['Normal']))
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("<b>Enrollment Contact Numbers:</b>", styles['Normal']))
    story.append(Paragraph(f"- General Enrollment: {JPMORGAN_ACCOUNT['enrollment_phone']}", styles['Normal']))
    story.append(Paragraph(f"- Corporate Support: {JPMORGAN_ACCOUNT['corporate_support']}", styles['Normal']))
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("<b>Account Details:</b>", styles['Normal']))
    story.append(Paragraph(f"- Account Number: {JPMORGAN_ACCOUNT['account_number']}", styles['Normal']))
    story.append(Paragraph(f"- IBAN: {JPMORGAN_ACCOUNT['iban']}", styles['Normal']))
    story.append(Paragraph(f"- SWIFT Code: {JPMORGAN_ACCOUNT['swift_code']}", styles['Normal']))
    story.append(Paragraph(f"- Routing Number: {JPMORGAN_ACCOUNT['routing_number']}", styles['Normal']))
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("<b>Registration Steps for J.P. Morgan Access:</b>", styles['Normal']))
    jpm_steps = [
        "Contact Corporate Banking Division at +1-212-270-6000",
        "Request J.P. Morgan Access enrollment package",
        "Complete the Access Online Enrollment Agreement",
        "Submit corporate resolution and board authorization",
        "Provide identification documents for all authorized signatories",
        "Complete the Entitlement Request Form specifying user permissions",
        "Receive RSA SecurID tokens for each authorized user",
        "Complete token activation via enrollment hotline",
        "Set up dual control and approval workflows",
        "Configure payment templates and beneficiary lists",
        "Complete security awareness training"
    ]
    for i, step in enumerate(jpm_steps, 1):
        story.append(Paragraph(f"{i}. {step}", styles['Normal']))
    
    story.append(Spacer(1, 10*mm))
    
    add_section_header(story, styles, "3. REQUIRED DOCUMENTS FOR BOTH BANKS")
    
    docs = [
        "Certificate of Incorporation / Company Registration Certificate",
        "Memorandum and Articles of Association",
        "Board Resolution authorizing internet banking enrollment",
        "List of authorized signatories with specimen signatures",
        "Valid government-issued ID for each authorized signatory (passport/driver's license)",
        "Proof of address for each authorized signatory (utility bill/bank statement)",
        "Tax Identification Number (TIN) documentation",
        "Beneficial ownership declaration",
        "AML/KYC questionnaire (provided by bank)",
        "FATCA/CRS self-certification forms"
    ]
    for doc_item in docs:
        story.append(Paragraph(f"- {doc_item}", styles['Normal']))
    
    story.append(Spacer(1, 10*mm))
    
    story.append(Paragraph("<b>DIGITALLY CERTIFIED BY:</b>", styles['Normal']))
    story.append(Spacer(1, 3*mm))
    for sig in KORE_COLLECTIVE['authorized_signatories']:
        story.append(Paragraph(f"- {sig['name']} ({sig['role']})", styles['Normal']))
    
    story.append(Spacer(1, 5*mm))
    story.append(Paragraph(f"Document ID: IBR-{datetime.now().strftime('%Y%m%d%H%M%S')}", styles['Normal']))
    
    doc.build(story)
    print(f"Generated: {output_file}")
    return output_file

def main():
    """Generate all internet banking registration documents"""
    print("=" * 80)
    print("INTERNET BANKING REGISTRATION DOCUMENTATION GENERATOR")
    print("Kore Collective Pty Ltd - Citibank & JPMorgan")
    print("=" * 80)
    print()
    
    citibank_letter = generate_citibank_registration_letter()
    jpmorgan_letter = generate_jpmorgan_registration_letter()
    registration_guide = generate_registration_guide()
    
    summary = {
        "generation_timestamp": datetime.now(timezone.utc).isoformat(),
        "entity": KORE_COLLECTIVE,
        "banks": {
            "citibank": CITIBANK_ACCOUNT,
            "jpmorgan": JPMORGAN_ACCOUNT
        },
        "generated_documents": [
            citibank_letter,
            jpmorgan_letter,
            registration_guide
        ]
    }
    
    summary_file = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month/Internet_Banking_Registration_Summary.json"
    with open(summary_file, 'w') as f:
        json.dump(summary, f, indent=2)
    print(f"Generated: {summary_file}")
    
    print()
    print("=" * 80)
    print("ALL DOCUMENTS GENERATED SUCCESSFULLY")
    print("=" * 80)
    
    return [citibank_letter, jpmorgan_letter, registration_guide, summary_file]

if __name__ == "__main__":
    main()
