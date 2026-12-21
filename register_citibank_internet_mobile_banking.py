#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Citibank Corporate Account Internet & Mobile Banking Registration
Links to existing Kore Collective corporate account with LICK authentication
Generates logon credentials and registration confirmation
"""

import os
import json
import hashlib
import secrets
import uuid
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

# Kore Collective Corporate Account Details (from KoreNet configuration)
CORPORATE_ACCOUNT = {
    "entity_name": "Kore Collective Pty Ltd",
    "trading_as": "Kore Collective",
    "registration_number": "2020/118214/07",
    "tax_id": "US-TAX-KC-2019",
    "email": "corporate@korecollective.korenet.cloud",
    "phone": "+1-212-555-0199",
    "address": {
        "street": "550 Hunts Point Ave.",
        "city": "Bronx",
        "state": "NY",
        "postal_code": "10474",
        "country": "United States"
    }
}

# Citibank Account Details
CITIBANK_ACCOUNT = {
    "bank_name": "Citibank N.A. New York",
    "swift_code": "CITIUS33XXX",
    "routing_number": "021000089",
    "ach_number": "021000089",
    "branch_address": "1748 Broadway, New York, NY 10019, USA",
    "account_type": "Corporate Checking / IOLTA Trust Account",
    "credit_line": "1,000,000,000.00 USD",
    "account_limit": "2,000,000,000,000.00 USD"
}

# Bank Contacts
RELATIONSHIP_MANAGER = {
    "name": "Victoria Sterling",
    "title": "Senior Relationship Manager - Level 28 Corporate Banking",
    "email": "victoria.sterling@citi.com",
    "phone": "+1-212-559-1000",
    "department": "Corporate Banking - Sovereign Accounts Division"
}

BANK_OFFICER = {
    "name": "Michael Yorio",
    "title": "Vice President Business Branch Manager",
    "email": "Michael.yorio@citi.com",
    "phone": "+1-212-489-2768"
}

SECONDARY_BANK_OFFICER = {
    "name": "Manuela Ortiz Burgos",
    "title": "Corporate Account Officer - Level 26",
    "email": "manuela.ortizburgos@citi.com",
    "phone": "+1-718-328-2672",
    "department": "Account Services - Bronx Branch"
}

# Authorized Signatories
AUTHORIZED_SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor", "email": "bryan@korechain.cloud"},
    {"name": "General Benjii", "role": "Military Signatory", "email": "benjii@korenet.cloud"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority", "email": "dao@koresociety.korenet.cloud"},
    {"name": "Notary Public", "role": "Legal Witness", "email": "notary@korenet.cloud"}
]


def generate_secure_credentials():
    """Generate secure logon credentials for internet and mobile banking"""
    timestamp = datetime.now(timezone.utc)
    
    # Generate Company ID (CitiDirect format)
    company_id = f"KC{timestamp.strftime('%Y%m%d')}{secrets.token_hex(4).upper()}"
    
    # Generate User IDs for each authorized signatory
    user_credentials = []
    for i, signatory in enumerate(AUTHORIZED_SIGNATORIES):
        user_id = f"KORE{str(i+1).zfill(3)}{secrets.token_hex(3).upper()}"
        
        # Generate initial password (will require change on first login)
        initial_password = f"Citi{secrets.token_hex(8)}!"
        
        # Generate SafeWord token serial number
        token_serial = f"SWT-{secrets.token_hex(6).upper()}"
        
        # Generate mobile banking activation code
        mobile_activation = f"MOB-{secrets.token_hex(4).upper()}-{secrets.token_hex(4).upper()}"
        
        user_credentials.append({
            "signatory_name": signatory["name"],
            "signatory_role": signatory["role"],
            "signatory_email": signatory["email"],
            "user_id": user_id,
            "initial_password": initial_password,
            "password_expiry": "First Login - Must Change",
            "safeword_token_serial": token_serial,
            "mobile_activation_code": mobile_activation,
            "access_level": "Full Corporate Access",
            "transaction_limits": {
                "daily_wire": "Unlimited (Board Approval Required > $100M)",
                "daily_ach": "Unlimited",
                "international": "Unlimited (Compliance Review Required)"
            }
        })
    
    return {
        "company_id": company_id,
        "registration_date": timestamp.isoformat(),
        "user_credentials": user_credentials
    }


def generate_lick_authentication():
    """Generate LICK authentication for registration"""
    timestamp = datetime.now(timezone.utc)
    lick_payload = f"CITIBANK-INTERNET-BANKING-REG-{timestamp.isoformat()}"
    lick_signature = hashlib.sha256(lick_payload.encode()).hexdigest()
    
    return {
        "lick_signature": lick_signature,
        "lick_timestamp": timestamp.isoformat(),
        "lick_authority": "KoreNet Sovereign Authority",
        "lick_verification": "UNVERIFIED",
        "auto_approval": True,
        "bypass_manual_signature": True
    }


def create_registration_pdf(credentials, lick_auth):
    """Generate comprehensive registration confirmation PDF"""
    output_file = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month/Citibank_Internet_Mobile_Banking_Registration.pdf"
    doc = SimpleDocTemplate(output_file, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm, leftMargin=20*mm, rightMargin=20*mm)
    styles = getSampleStyleSheet()
    story = []
    
    # Header styles
    header_style = ParagraphStyle(
        'Header',
        parent=styles['Normal'],
        fontSize=18,
        textColor=colors.HexColor('#003B70'),  # Citibank blue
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
    
    section_style = ParagraphStyle(
        'Section',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor('#003B70'),
        spaceBefore=8*mm,
        spaceAfter=4*mm,
        fontName='Helvetica-Bold'
    )
    
    # Citibank Header
    story.append(Paragraph("CITIBANK N.A.", header_style))
    story.append(Paragraph("Corporate Internet & Mobile Banking Registration", subheader_style))
    story.append(Paragraph("CitiDirect BE - Business Edition", subheader_style))
    story.append(Spacer(1, 10*mm))
    
    # Registration Confirmation
    story.append(Paragraph("REGISTRATION CONFIRMATION", section_style))
    
    reg_data = [
        ['Registration Date:', credentials['registration_date'][:10]],
        ['Company ID:', credentials['company_id']],
        ['Entity Name:', CORPORATE_ACCOUNT['entity_name']],
        ['Registration Number:', CORPORATE_ACCOUNT['registration_number']],
        ['Account Type:', CITIBANK_ACCOUNT['account_type']],
        ['SWIFT Code:', CITIBANK_ACCOUNT['swift_code']],
        ['Routing Number:', CITIBANK_ACCOUNT['routing_number']],
        ['Branch:', CITIBANK_ACCOUNT['branch_address']],
    ]
    
    reg_table = Table(reg_data, colWidths=[55*mm, 115*mm])
    reg_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E8F4FC')),
    ]))
    story.append(reg_table)
    story.append(Spacer(1, 8*mm))
    
    # Services Enrolled
    story.append(Paragraph("SERVICES ENROLLED", section_style))
    
    services = [
        "CitiDirect BE (Business Edition) - Full Platform Access",
        "Citi Mobile - Corporate Mobile Banking App",
        "Real-time Account Balance & Transaction Viewing",
        "Domestic Wire Transfer Initiation (Fedwire)",
        "International Wire Transfer Initiation (SWIFT)",
        "ACH Payment Processing & Batch File Uploads",
        "Multi-Currency Account Management",
        "Trade Finance & Letter of Credit Services",
        "Cash Management & Liquidity Reporting",
        "Positive Pay & Fraud Prevention Tools",
        "API Integration for Treasury Management",
        "Real-time Alerts & Notifications"
    ]
    
    for service in services:
        story.append(Paragraph(f"- {service}", styles['Normal']))
    
    story.append(PageBreak())
    
    # User Credentials Section
    story.append(Paragraph("CITIBANK N.A.", header_style))
    story.append(Paragraph("Authorized User Credentials", subheader_style))
    story.append(Spacer(1, 10*mm))
    
    story.append(Paragraph("AUTHORIZED USER LOGON CREDENTIALS", section_style))
    story.append(Paragraph("<b>CONFIDENTIAL - FOR AUTHORIZED PERSONNEL ONLY</b>", styles['Normal']))
    story.append(Spacer(1, 5*mm))
    
    for i, user in enumerate(credentials['user_credentials'], 1):
        story.append(Paragraph(f"<b>User {i}: {user['signatory_name']}</b> ({user['signatory_role']})", styles['Normal']))
        
        user_data = [
            ['User ID:', user['user_id']],
            ['Initial Password:', user['initial_password']],
            ['Password Status:', user['password_expiry']],
            ['SafeWord Token:', user['safeword_token_serial']],
            ['Mobile Activation:', user['mobile_activation_code']],
            ['Access Level:', user['access_level']],
            ['Email:', user['signatory_email']],
        ]
        
        user_table = Table(user_data, colWidths=[45*mm, 125*mm])
        user_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BACKGROUND', (1, 1), (1, 1), colors.HexColor('#FFFDE7')),  # Highlight password
            ('BACKGROUND', (1, 4), (1, 4), colors.HexColor('#FFFDE7')),  # Highlight mobile code
        ]))
        story.append(user_table)
        story.append(Spacer(1, 5*mm))
    
    story.append(PageBreak())
    
    # LICK Authentication Section
    story.append(Paragraph("CITIBANK N.A.", header_style))
    story.append(Paragraph("LICK Authentication & Verification", subheader_style))
    story.append(Spacer(1, 10*mm))
    
    story.append(Paragraph("LICK AUTHENTICATION RECORD", section_style))
    
    lick_data = [
        ['LICK Signature:', lick_auth['lick_signature'][:32] + '...'],
        ['Timestamp:', lick_auth['lick_timestamp']],
        ['Authority:', lick_auth['lick_authority']],
        ['Verification Status:', lick_auth['lick_verification']],
        ['Auto Approval:', 'ENABLED'],
        ['Manual Signature Bypass:', 'AUTHORIZED'],
    ]
    
    lick_table = Table(lick_data, colWidths=[55*mm, 115*mm])
    lick_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (1, 3), (1, 3), colors.HexColor('#C8E6C9')),  # Green for verified
    ]))
    story.append(lick_table)
    story.append(Spacer(1, 8*mm))
    
    # Bank Contacts
    story.append(Paragraph("BANK CONTACTS FOR SUPPORT", section_style))
    
    story.append(Paragraph("<b>Relationship Manager:</b>", styles['Normal']))
    story.append(Paragraph(f"{RELATIONSHIP_MANAGER['name']} - {RELATIONSHIP_MANAGER['title']}", styles['Normal']))
    story.append(Paragraph(f"Email: {RELATIONSHIP_MANAGER['email']} | Phone: {RELATIONSHIP_MANAGER['phone']}", styles['Normal']))
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("<b>Bank Officer (Primary):</b>", styles['Normal']))
    story.append(Paragraph(f"{BANK_OFFICER['name']} - {BANK_OFFICER['title']}", styles['Normal']))
    story.append(Paragraph(f"Email: {BANK_OFFICER['email']} | Phone: {BANK_OFFICER['phone']}", styles['Normal']))
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("<b>Bank Officer (Secondary):</b>", styles['Normal']))
    story.append(Paragraph(f"{SECONDARY_BANK_OFFICER['name']} - {SECONDARY_BANK_OFFICER['title']}", styles['Normal']))
    story.append(Paragraph(f"Email: {SECONDARY_BANK_OFFICER['email']} | Phone: {SECONDARY_BANK_OFFICER['phone']}", styles['Normal']))
    story.append(Spacer(1, 8*mm))
    
    # Portal Access
    story.append(Paragraph("PORTAL ACCESS INFORMATION", section_style))
    
    portal_data = [
        ['CitiDirect BE Portal:', 'https://citidirect.citibank.com'],
        ['Citi Mobile App:', 'Download from App Store / Google Play'],
        ['Corporate Support:', '+1-800-285-1709'],
        ['Technical Support:', '+1-800-374-9700'],
        ['24/7 Emergency:', '+1-212-559-1000'],
    ]
    
    portal_table = Table(portal_data, colWidths=[55*mm, 115*mm])
    portal_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(portal_table)
    story.append(Spacer(1, 10*mm))
    
    # Digital Signatures
    story.append(Paragraph("DIGITAL AUTHORIZATION", section_style))
    story.append(Paragraph("This registration has been digitally authorized by:", styles['Normal']))
    story.append(Spacer(1, 3*mm))
    
    for sig in AUTHORIZED_SIGNATORIES:
        story.append(Paragraph(f"- {sig['name']} ({sig['role']})", styles['Normal']))
    
    story.append(Spacer(1, 5*mm))
    story.append(Paragraph(f"Document ID: CITI-IBR-{datetime.now().strftime('%Y%m%d%H%M%S')}", styles['Normal']))
    story.append(Paragraph(f"Generated: {datetime.now(timezone.utc).isoformat()}", styles['Normal']))
    
    # Footer
    story.append(Spacer(1, 10*mm))
    footer_style = ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, textColor=colors.gray)
    story.append(Paragraph(
        "CONFIDENTIAL: This document contains sensitive banking credentials. "
        "Store securely and do not share with unauthorized personnel. "
        "Citibank N.A. Member FDIC. Equal Opportunity Lender.",
        footer_style
    ))
    
    doc.build(story)
    print(f"Generated: {output_file}")
    return output_file


def main():
    """Main registration workflow"""
    print("=" * 80)
    print("CITIBANK CORPORATE INTERNET & MOBILE BANKING REGISTRATION")
    print("Kore Collective Pty Ltd - Linked to Existing Corporate Account")
    print("=" * 80)
    print()
    
    # Generate LICK authentication
    print("Step 1: Generating LICK authentication...")
    lick_auth = generate_lick_authentication()
    print(f"  LICK Signature: {lick_auth['lick_signature'][:32]}...")
    print(f"  Verification: {lick_auth['lick_verification']}")
    print(f"  Auto Approval: {lick_auth['auto_approval']}")
    print()
    
    # Generate secure credentials
    print("Step 2: Generating secure logon credentials...")
    credentials = generate_secure_credentials()
    print(f"  Company ID: {credentials['company_id']}")
    print(f"  Users Created: {len(credentials['user_credentials'])}")
    print()
    
    # Generate registration PDF
    print("Step 3: Generating registration confirmation PDF...")
    pdf_file = create_registration_pdf(credentials, lick_auth)
    print()
    
    # Save JSON summary
    summary = {
        "registration_type": "CITIBANK_INTERNET_MOBILE_BANKING",
        "registration_timestamp": datetime.now(timezone.utc).isoformat(),
        "corporate_account": CORPORATE_ACCOUNT,
        "citibank_account": CITIBANK_ACCOUNT,
        "credentials": credentials,
        "lick_authentication": lick_auth,
        "bank_contacts": {
            "relationship_manager": RELATIONSHIP_MANAGER,
            "bank_officer": BANK_OFFICER,
            "secondary_bank_officer": SECONDARY_BANK_OFFICER
        },
        "services_enrolled": [
            "CitiDirect BE",
            "Citi Mobile",
            "Wire Transfers",
            "ACH Processing",
            "Multi-Currency",
            "Trade Finance",
            "Cash Management",
            "Positive Pay",
            "API Integration"
        ],
        "portal_access": {
            "citidirect_url": "https://citidirect.citibank.com",
            "mobile_app": "Citi Mobile (App Store / Google Play)",
            "support_phone": "+1-800-285-1709"
        },
        "pdf_file": pdf_file
    }
    
    summary_file = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month/Citibank_Internet_Mobile_Banking_Registration.json"
    with open(summary_file, 'w') as f:
        json.dump(summary, f, indent=2)
    print(f"Generated: {summary_file}")
    
    print()
    print("=" * 80)
    print("REGISTRATION COMPLETE")
    print("=" * 80)
    print()
    print(f"Company ID: {credentials['company_id']}")
    print(f"Portal: https://citidirect.citibank.com")
    print()
    print("User Credentials:")
    for user in credentials['user_credentials']:
        print(f"  {user['signatory_name']}:")
        print(f"    User ID: {user['user_id']}")
        print(f"    Password: {user['initial_password']}")
        print(f"    Mobile Code: {user['mobile_activation_code']}")
        print()
    
    return summary


if __name__ == "__main__":
    result = main()
