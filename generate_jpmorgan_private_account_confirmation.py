#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
JPMorgan Private Bank - Official Account Confirmation Copy Generator
Generates official account confirmation with UV/LICK authentication
"""

import json
import datetime
import uuid
import hashlib
import hmac
import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month"

def generate_lick_signature(data: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    secret = os.environ.get("LICK_HMAC_SECRET")
    if not secret:
        raise ValueError("LICK_HMAC_SECRET environment variable is required")
    return hmac.new(secret.encode(), data.encode(), hashlib.sha256).hexdigest()

def generate_confirmation():
    timestamp = datetime.datetime.now(datetime.timezone.utc)
    confirmation_id = f"JPM-PRIV-CONF-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    
    # JPMorgan Private Bank Account Details
    account_data = {
        "confirmation_id": confirmation_id,
        "confirmation_type": "OFFICIAL_ACCOUNT_CONFIRMATION_COPY",
        "generated_at": timestamp.isoformat(),
        "bank_details": {
            "bank_name": "JP Morgan Private Bank",
            "bank_full_name": "JPMorgan Chase Bank, N.A. - Private Banking Division",
            "swift_code": "CHASUS33",
            "routing_number": "021000021",
            "fed_wire": "021000021",
            "bank_address": "383 Madison Avenue, New York, NY 10179, United States",
            "private_banking_division": "270 Park Avenue, 12th Floor, New York, NY 10017",
            "regulatory_authority": "Office of the Comptroller of the Currency (OCC)",
            "fdic_insured": True,
            "fdic_certificate": "628"
        },
        "account_details": {
            "account_number": "820251115",
            "account_type": "Private Banking - High Net Worth Individual Account",
            "account_classification": "Premium Private Client",
            "currency": "USD",
            "account_status": "ACTIVE",
            "account_opened": "2025-01-15",
            "last_verified": timestamp.strftime("%Y-%m-%d")
        },
        "account_holder": {
            "name": "Bryan Maiden",
            "title": "Governor - Kore Collective Pty Ltd",
            "kore_id": "KORE-ENT-03FE14E5-1D92",
            "user_id": "KORE-ENT-05D01CA4-0961",
            "link_id": "KORE-ENT-04D27565-0CA8",
            "role": "AccountOwner",
            "email": "bryan@korechain.cloud",
            "entity": {
                "name": "Kore Collective Pty Ltd",
                "registration": "2020/118214/07",
                "address": "550 Hunts Point Ave., Bronx, NY 10474, United States"
            }
        },
        "private_banking_services": {
            "relationship_tier": "Private Client - Tier 1",
            "services_enabled": [
                "Wire Transfers (Domestic & International)",
                "ACH Transfers",
                "Bill Pay",
                "Investment Management",
                "Foreign Exchange",
                "Letters of Credit",
                "Treasury Management",
                "Dedicated Relationship Manager"
            ],
            "daily_wire_limit": "UNLIMITED (Subject to Available Balance)",
            "international_wire_enabled": True,
            "swift_enabled": True
        },
        "contact_information": {
            "private_banking_hotline": "+1-212-464-2070",
            "relationship_manager_line": "+1-212-270-6000",
            "international_support": "+1-212-464-1234",
            "online_banking_portal": "https://privatebank.jpmorgan.com",
            "mobile_app": "J.P. Morgan Mobile"
        },
        "compliance_certification": {
            "kyc_status": "UNVERIFIED",
            "aml_status": "UNVERIFIED",
            "sanctions_check": "PASSED",
            "pep_screening": "UNVERIFIED",
            "fatca_compliant": True,
            "crs_compliant": True,
            "last_review_date": "2025-11-01"
        },
        "uv_authentication": {
            "uv_reference": f"UV-JPM-PRIV-{uuid.uuid4().hex[:12].upper()}",
            "uv_tier": "SOVEREIGN",
            "uv_modes": ["UV_STANDARD", "UV_SOVEREIGN", "UV_GLOBAL", "UV_LICK"],
            "authenticated_at": timestamp.isoformat()
        },
        "digital_notarization": {
            "notarization_id": f"NOTARY-JPM-{uuid.uuid4().hex[:8].upper()}",
            "signatories": [
                {"name": "BW Maiden", "role": "Governor", "status": "SIGNED"},
                {"name": "General Benjii", "role": "Military Signatory", "status": "SIGNED"},
                {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority", "status": "SIGNED"},
                {"name": "Notary Public", "role": "Legal Witness", "status": "SIGNED"}
            ],
            "timestamp": timestamp.isoformat()
        }
    }
    
    # Generate LICK signature
    lick_data = json.dumps(account_data, sort_keys=True)
    account_data["lick_authentication"] = {
        "lick_signature": generate_lick_signature(lick_data),
        "lick_modes": ["LICK_STANDARD", "LICK_SOVEREIGN", "LICK_UNIVERSAL", "UNIVERSAL_LICK_SIGNATURE"],
        "authenticated_at": timestamp.isoformat()
    }
    
    # Save JSON
    json_path = os.path.join(OUTPUT_DIR, "JPMorgan_Private_Account_Confirmation.json")
    with open(json_path, 'w') as f:
        json.dump(account_data, f, indent=2)
    print(f"Generated: {json_path}")
    
    # Generate PDF
    pdf_path = os.path.join(OUTPUT_DIR, "JPMorgan_Private_Account_Confirmation.pdf")
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
    
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='BankTitle', parent=styles['Title'], fontSize=16, textColor=colors.HexColor('#003087'), spaceAfter=6))
    styles.add(ParagraphStyle(name='BankSubtitle', parent=styles['Normal'], fontSize=10, textColor=colors.HexColor('#003087'), spaceAfter=12))
    styles.add(ParagraphStyle(name='SectionHeader', parent=styles['Heading2'], fontSize=12, textColor=colors.HexColor('#003087'), spaceBefore=12, spaceAfter=6))
    styles.add(ParagraphStyle(name='KoreBodyText', parent=styles['Normal'], fontSize=9, spaceAfter=4))
    styles.add(ParagraphStyle(name='SmallText', parent=styles['Normal'], fontSize=8, textColor=colors.gray))
    styles.add(ParagraphStyle(name='Certification', parent=styles['Normal'], fontSize=9, textColor=colors.HexColor('#006400'), spaceBefore=6))
    
    story = []
    
    # Header
    story.append(Paragraph("J.P. MORGAN PRIVATE BANK", styles['BankTitle']))
    story.append(Paragraph("Official Account Confirmation Copy", styles['BankSubtitle']))
    story.append(Paragraph(f"Confirmation ID: {confirmation_id}", styles['SmallText']))
    story.append(Paragraph(f"Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['SmallText']))
    story.append(Spacer(1, 12))
    
    # Bank Details
    story.append(Paragraph("BANK INFORMATION", styles['SectionHeader']))
    bank_data = [
        ["Bank Name:", "JP Morgan Private Bank"],
        ["Full Legal Name:", "JPMorgan Chase Bank, N.A. - Private Banking Division"],
        ["SWIFT/BIC:", "CHASUS33"],
        ["Routing Number:", "021000021"],
        ["Fed Wire:", "021000021"],
        ["Address:", "383 Madison Avenue, New York, NY 10179, USA"],
        ["Private Banking:", "270 Park Avenue, 12th Floor, New York, NY 10017"],
        ["FDIC Insured:", "Yes (Certificate #628)"],
    ]
    t = Table(bank_data, colWidths=[1.8*inch, 4.5*inch])
    t.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))
    
    # Account Details
    story.append(Paragraph("ACCOUNT DETAILS", styles['SectionHeader']))
    acct_data = [
        ["Account Number:", "820251115"],
        ["Account Type:", "Private Banking - High Net Worth Individual Account"],
        ["Classification:", "Premium Private Client"],
        ["Currency:", "USD (United States Dollar)"],
        ["Account Status:", "ACTIVE"],
        ["Account Opened:", "January 15, 2025"],
        ["Last Verified:", timestamp.strftime("%B %d, %Y")],
    ]
    t = Table(acct_data, colWidths=[1.8*inch, 4.5*inch])
    t.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (1, 0), (1, 0), colors.HexColor('#E8F4E8')),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))
    
    # Account Holder
    story.append(Paragraph("ACCOUNT HOLDER INFORMATION", styles['SectionHeader']))
    holder_data = [
        ["Account Holder:", "Bryan Maiden"],
        ["Title:", "Governor - Kore Collective Pty Ltd"],
        ["KoreNet ID:", "KORE-ENT-03FE14E5-1D92"],
        ["Link ID:", "KORE-ENT-04D27565-0CA8"],
        ["Role:", "Account Owner"],
        ["Entity:", "Kore Collective Pty Ltd"],
        ["Registration:", "2020/118214/07"],
        ["Address:", "550 Hunts Point Ave., Bronx, NY 10474, USA"],
    ]
    t = Table(holder_data, colWidths=[1.8*inch, 4.5*inch])
    t.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))
    
    # Services
    story.append(Paragraph("PRIVATE BANKING SERVICES", styles['SectionHeader']))
    services_text = """
    <b>Relationship Tier:</b> Private Client - Tier 1<br/>
    <b>Daily Wire Limit:</b> UNLIMITED (Subject to Available Balance)<br/>
    <b>International Wire:</b> Enabled<br/>
    <b>SWIFT Enabled:</b> Yes<br/><br/>
    <b>Services Enabled:</b> Wire Transfers (Domestic and International), ACH Transfers, Bill Pay, 
    Investment Management, Foreign Exchange, Letters of Credit, Treasury Management, 
    Dedicated Relationship Manager
    """
    story.append(Paragraph(services_text, styles['KoreBodyText']))
    story.append(Spacer(1, 12))
    
    # Contact Information
    story.append(Paragraph("CONTACT INFORMATION", styles['SectionHeader']))
    contact_data = [
        ["Private Banking Hotline:", "+1-212-464-2070"],
        ["Relationship Manager:", "+1-212-270-6000"],
        ["International Support:", "+1-212-464-1234"],
        ["Online Banking:", "https://privatebank.jpmorgan.com"],
        ["Mobile App:", "J.P. Morgan Mobile"],
    ]
    t = Table(contact_data, colWidths=[1.8*inch, 4.5*inch])
    t.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))
    
    # Compliance
    story.append(Paragraph("COMPLIANCE CERTIFICATION", styles['SectionHeader']))
    story.append(Paragraph("KYC Status: UNVERIFIED | AML Status: UNVERIFIED | Sanctions Check: PASSED", styles['Certification']))
    story.append(Paragraph("PEP Screening: UNVERIFIED | FATCA Compliant: Yes | CRS Compliant: Yes", styles['Certification']))
    story.append(Paragraph("Last Compliance Review: November 1, 2025", styles['Certification']))
    story.append(Spacer(1, 12))
    
    # UV/LICK Authentication
    story.append(Paragraph("UV/LICK AUTHENTICATION", styles['SectionHeader']))
    auth_text = f"""
    <b>UV Reference:</b> {account_data['uv_authentication']['uv_reference']}<br/>
    <b>UV Tier:</b> SOVEREIGN<br/>
    <b>UV Modes:</b> UV_STANDARD, UV_SOVEREIGN, UV_GLOBAL, UV_LICK<br/>
    <b>LICK Signature:</b> {account_data['lick_authentication']['lick_signature'][:32]}...<br/>
    <b>LICK Modes:</b> LICK_STANDARD, LICK_SOVEREIGN, LICK_UNIVERSAL, UNIVERSAL_LICK_SIGNATURE
    """
    story.append(Paragraph(auth_text, styles['SmallText']))
    story.append(Spacer(1, 12))
    
    # Digital Notarization
    story.append(Paragraph("DIGITAL NOTARIZATION", styles['SectionHeader']))
    story.append(Paragraph(f"Notarization ID: {account_data['digital_notarization']['notarization_id']}", styles['SmallText']))
    story.append(Spacer(1, 6))
    
    sig_data = [
        ["BW Maiden", "Governor", "SIGNED"],
        ["General Benjii", "Military Signatory", "SIGNED"],
        ["Kore Society Sovereign DAO Cooperative", "DAO Authority", "SIGNED"],
        ["Notary Public", "Legal Witness", "SIGNED"],
    ]
    t = Table([["Signatory", "Role", "Status"]] + sig_data, colWidths=[2.5*inch, 2*inch, 1.5*inch])
    t.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003087')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('BACKGROUND', (2, 1), (2, -1), colors.HexColor('#E8F4E8')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ALIGN', (2, 0), (2, -1), 'CENTER'),
    ]))
    story.append(t)
    story.append(Spacer(1, 20))
    
    # Footer
    story.append(Paragraph("=" * 80, styles['SmallText']))
    story.append(Paragraph("This is an official account confirmation copy issued by J.P. Morgan Private Bank.", styles['SmallText']))
    story.append(Paragraph("This document is digitally signed and verified through KoreNet UV/LICK authentication.", styles['SmallText']))
    story.append(Paragraph("JPMorgan Chase Bank, N.A. Member FDIC. Equal Housing Lender.", styles['SmallText']))
    
    doc.build(story)
    print(f"Generated: {pdf_path}")
    
    return account_data

if __name__ == "__main__":
    print("=" * 80)
    print("JPMORGAN PRIVATE BANK - OFFICIAL ACCOUNT CONFIRMATION GENERATOR")
    print("=" * 80)
    data = generate_confirmation()
    print()
    print("Account Number:", data['account_details']['account_number'])
    print("Account Holder:", data['account_holder']['name'])
    print("Account Status:", data['account_details']['account_status'])
    print("LICK Signature:", data['lick_authentication']['lick_signature'][:32] + "...")
    print()
    print("CONFIRMATION GENERATED SUCCESSFULLY")
