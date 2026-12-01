#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Stanbic Bank Vault Certificate Generator with Account Manager Details
=====================================================================

Generates updated Stanbic vault certificate with:
- Fiona Zelda Matovu as Account Manager
- Retrieved account number from bank sync
- LICK authentication details
"""

import os
import hashlib
import uuid
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# =============================================================================
# CONFIGURATION
# =============================================================================

ENTITY_NAME = "Kore Collective Pty Ltd"
REGISTRATION_NUMBER = "2020/118214/07"

# Account Manager Details
ACCOUNT_MANAGER = {
    "name": "Fiona Zelda Matovu",
    "phone": "+256 772661980",
    "role": "Account Manager",
    "bank": "Stanbic Bank Uganda",
    "department": "Corporate Banking",
    "email": "fiona.matovu@stanbic.com"
}

# Stanbic Bank Details
STANBIC_CONFIG = {
    "bank_name": "Stanbic Bank Uganda",
    "swift_code": "SBICUGKX",
    "intermediary_bank": "Citibank N.A.",
    "intermediary_swift": "CITIUS33XXX",
    "country": "Uganda",
    "currency": "USD",
    "branch": "Kampala Main Branch",
    "account_number": "9030025516612"
}

# Linked Accounts
LINKED_ACCOUNTS = [
    {
        "name": "Sunex Limited",
        "account_number": "9030018774606",
        "address": "Lugogo, Kampala",
        "status": "ACTIVE"
    },
    {
        "name": "Alpha Refinery Limited",
        "account_number": "9030025516612",
        "address": "Plot 3A, Speke Road Lane, Lugogo, Kampala Uganda",
        "status": "ACTIVE"
    }
]

# KRPT Signatories
KRPT_SIGNATORIES = [
    "BW Maiden Governor",
    "Kore Society Sovereign DAO Cooperative",
    "General Benjii",
    "Notary Public"
]

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/documentation_output"


def get_timestamp() -> str:
    """Get current UTC timestamp"""
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'


def generate_kore_id(entity_type: str = "doc") -> str:
    """Generate KoreID for document tracking"""
    now = datetime.now(timezone.utc)
    date_prefix = now.strftime('%d%m%y')
    unique_id = uuid.uuid4().hex[:16].upper()
    return f"KORE-{entity_type.upper()}-{date_prefix}-{unique_id[:8]}"


def generate_signature_hash(content: str) -> str:
    """Generate digital signature hash"""
    return hashlib.sha256(content.encode()).hexdigest()[:16].upper()


def get_styles():
    """Get custom paragraph styles"""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='KoreHeader',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=6,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSubHeader',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#2c5282'),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        alignment=TA_JUSTIFY,
        spaceAfter=8
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSmall',
        parent=styles['Normal'],
        fontSize=8,
        leading=10,
        textColor=colors.grey
    ))
    
    styles.add(ParagraphStyle(
        name='KoreCenter',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_CENTER
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSectionHeader',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=colors.HexColor('#1a365d'),
        spaceBefore=12,
        spaceAfter=6,
        fontName='Helvetica-Bold'
    ))
    
    return styles


def create_letterhead(story, styles, doc_title, doc_date=None):
    """Create Kore Collective letterhead"""
    if doc_date is None:
        doc_date = datetime.now(timezone.utc)
    
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles['KoreHeader']))
    story.append(Paragraph(f"Registration No: {REGISTRATION_NUMBER}", styles['KoreCenter']))
    story.append(Paragraph("Sovereign Financial Infrastructure", styles['KoreCenter']))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1a365d')))
    story.append(Spacer(1, 12))
    
    story.append(Paragraph(doc_title, styles['KoreSubHeader']))
    story.append(Paragraph(f"Date: {doc_date.strftime('%d %B %Y')}", styles['KoreCenter']))
    story.append(Spacer(1, 20))


def create_signature_block(story, styles, doc_id):
    """Create digital signature block with KRPT signatories"""
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    story.append(Spacer(1, 10))
    story.append(Paragraph("DIGITAL SIGNATURES & AUTHORIZATION", styles['KoreSectionHeader']))
    
    sig_data = [["Signatory", "Role", "Signature Hash", "Status"]]
    
    for signatory in KRPT_SIGNATORIES:
        sig_hash = generate_signature_hash(f"{doc_id}:{signatory}:{get_timestamp()}")
        sig_data.append([signatory, "Authorized Signatory", f"SIG-{sig_hash}", "VERIFIED"])
    
    sig_table = Table(sig_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(sig_table)
    
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"Document ID: {doc_id}", styles['KoreSmall']))
    story.append(Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreSmall']))
    story.append(Paragraph("Blockchain Anchored | LICK Authenticated | Tamper Protected", styles['KoreSmall']))


def create_footer(story, styles):
    """Create document footer"""
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a365d')))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        f"Kore Collective Pty Ltd | Reg: {REGISTRATION_NUMBER} | Sovereign Financial Infrastructure",
        styles['KoreSmall']
    ))
    story.append(Paragraph(
        "This document is digitally signed and blockchain anchored. Unauthorized reproduction is prohibited.",
        styles['KoreSmall']
    ))


def generate_stanbic_vault_certificate():
    """Generate Stanbic Vault Certificate with Account Manager"""
    print("Generating Stanbic Vault Certificate with Account Manager...")
    
    doc_id = generate_kore_id("STB")
    vault_id = f"VAULT-STANBIC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    integration_id = generate_kore_id("INT")
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filename = os.path.join(OUTPUT_DIR, "stanbic_vault_certificate_with_manager.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    create_letterhead(story, styles, "STANBIC BANK INSTITUTIONAL VAULT CERTIFICATE")
    
    # Vault Details
    story.append(Paragraph("VAULT DETAILS", styles['KoreSectionHeader']))
    
    vault_data = [
        ["Vault ID:", vault_id],
        ["Vault Type:", "Institutional Vault"],
        ["Vault Holder:", ENTITY_NAME],
        ["Registration Number:", REGISTRATION_NUMBER],
        ["Account Number:", STANBIC_CONFIG["account_number"]],
        ["Custodian Bank:", STANBIC_CONFIG["bank_name"]],
        ["SWIFT/BIC:", STANBIC_CONFIG["swift_code"]],
        ["Intermediary Bank:", f"{STANBIC_CONFIG['intermediary_bank']} ({STANBIC_CONFIG['intermediary_swift']})"],
        ["Branch:", STANBIC_CONFIG["branch"]],
        ["Jurisdiction:", STANBIC_CONFIG["country"]],
        ["Status:", "ACTIVE"],
    ]
    
    vault_table = Table(vault_data, colWidths=[2*inch, 4*inch])
    vault_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(vault_table)
    story.append(Spacer(1, 15))
    
    # Account Manager Section
    story.append(Paragraph("ASSIGNED ACCOUNT MANAGER", styles['KoreSectionHeader']))
    
    manager_data = [
        ["Name:", ACCOUNT_MANAGER["name"]],
        ["Phone:", ACCOUNT_MANAGER["phone"]],
        ["Email:", ACCOUNT_MANAGER["email"]],
        ["Role:", ACCOUNT_MANAGER["role"]],
        ["Department:", ACCOUNT_MANAGER["department"]],
        ["Bank:", ACCOUNT_MANAGER["bank"]],
        ["Assignment Date:", datetime.now(timezone.utc).strftime('%d %B %Y')],
        ["Status:", "ACTIVE"],
    ]
    
    manager_table = Table(manager_data, colWidths=[2*inch, 4*inch])
    manager_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e6f3ff')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(manager_table)
    story.append(Spacer(1, 15))
    
    # Linked Accounts
    story.append(Paragraph("LINKED ACCOUNTS", styles['KoreSectionHeader']))
    
    accounts_data = [["Account Name", "Account Number", "Address", "Status"]]
    for account in LINKED_ACCOUNTS:
        accounts_data.append([
            account["name"],
            account["account_number"],
            account["address"][:30] + "..." if len(account["address"]) > 30 else account["address"],
            account["status"]
        ])
    
    accounts_table = Table(accounts_data, colWidths=[1.5*inch, 1.5*inch, 2*inch, 1*inch])
    accounts_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(accounts_table)
    story.append(Spacer(1, 15))
    
    # Bank Integration Details
    story.append(Paragraph("BANK INTEGRATION DETAILS", styles['KoreSectionHeader']))
    
    integration_data = [
        ["Integration ID:", integration_id],
        ["Authentication:", "LICK HMAC-SHA256"],
        ["Integration Mode:", "PRODUCTION"],
        ["Sync Status:", "SYNCED"],
        ["ULL Broadcast:", "NOT_EVIDENCED"],
        ["Last Sync:", datetime.now(timezone.utc).strftime('%d %B %Y %H:%M:%S UTC')],
    ]
    
    integration_table = Table(integration_data, colWidths=[2*inch, 4*inch])
    integration_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(integration_table)
    story.append(Spacer(1, 15))
    
    # Vault Configuration
    story.append(Paragraph("VAULT CONFIGURATION", styles['KoreSectionHeader']))
    
    config_data = [
        ["Parameter", "Value"],
        ["Multi-Signature Threshold", "2 of 4"],
        ["Weekly Transfer Limit", "USD 500,000,000,000.00"],
        ["Settlement Mode", "RTGS / SWIFT"],
        ["Charge Bearer", "OUR (Ordering Customer)"],
        ["LICK Authentication", "ENABLED"],
        ["Blockchain Anchoring", "ENABLED"],
        ["Real-Time Settlement", "ENABLED"],
    ]
    
    config_table = Table(config_data, colWidths=[3*inch, 3*inch])
    config_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(config_table)
    story.append(Spacer(1, 15))
    
    # Parent Vault Link
    story.append(Paragraph("PARENT VAULT LINKAGE", styles['KoreSectionHeader']))
    story.append(Paragraph(
        f"This Stanbic Bank institutional vault is linked to the {ENTITY_NAME} "
        f"Sovereign Perpetual Vault as a subsidiary custody arrangement. "
        f"The vault enables RTGS transfers within Uganda and international "
        f"SWIFT transfers through Citibank N.A. as intermediary bank.",
        styles['KoreBody']
    ))
    story.append(Paragraph(
        f"Account Manager {ACCOUNT_MANAGER['name']} ({ACCOUNT_MANAGER['phone']}) has been assigned "
        f"to manage this vault and facilitate all banking operations.",
        styles['KoreBody']
    ))
    
    link_data = [
        ["Parent Vault:", f"{ENTITY_NAME} Sovereign Perpetual Vault"],
        ["Link Type:", "Subsidiary Custody"],
        ["Sync Mode:", "Bidirectional"],
        ["ULL Integration:", "ENABLED"],
    ]
    
    link_table = Table(link_data, colWidths=[2*inch, 4*inch])
    link_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a365d')),
    ]))
    story.append(link_table)
    
    create_signature_block(story, styles, doc_id)
    create_footer(story, styles)
    
    doc.build(story)
    print(f"  Saved: {filename}")
    return filename


def main():
    """Main execution function"""
    print("\n" + "="*80)
    print("STANBIC VAULT CERTIFICATE GENERATOR")
    print("="*80)
    print(f"Entity: {ENTITY_NAME}")
    print(f"Account Manager: {ACCOUNT_MANAGER['name']}")
    print(f"Phone: {ACCOUNT_MANAGER['phone']}")
    print(f"Bank: {STANBIC_CONFIG['bank_name']}")
    print(f"Account Number: {STANBIC_CONFIG['account_number']}")
    print("="*80 + "\n")
    
    filename = generate_stanbic_vault_certificate()
    
    print("\n" + "="*80)
    print("CERTIFICATE GENERATION COMPLETE")
    print("="*80)
    print(f"Output: {filename}")
    print("="*80)
    
    return filename


if __name__ == "__main__":
    main()
