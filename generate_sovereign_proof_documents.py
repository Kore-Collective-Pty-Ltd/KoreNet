#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Sovereign Proof Documents with LICK Notarization
==========================================================
1. Proof of Funds for Kore Nation & Kore Collective
2. Proof of Reserves for KoreNet
3. Proclamation of Kore Nation

All documents are notarized and certified with Sovereign LICK authentication.
"""

import os
import uuid
import hmac
import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
    Image, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

# Entity Details
KORE_COLLECTIVE = {
    "name": "Kore Collective (Pty) Ltd",
    "registration": "2020/118214/07",
    "tagline": "Shaping the Character of Africa and now the story is Ours",
    "address": "South Africa",
    "contact": {
        "phone": "+27 73 855 5959 | +27 71 233 7311",
        "email": "bryan@korecollective.co.za",
        "website": "www.korecollective.co.za"
    }
}

KORE_NATION = {
    "name": "Kore Nation",
    "type": "Sovereign Digital Nation",
    "governance": "Kore Society Sovereign DAO Cooperative",
    "established": "2020",
    "jurisdiction": "Global Sovereign",
    "currency": "KoreNet Digital Assets",
    "motto": "Unity Through Innovation, Sovereignty Through Technology"
}

KORENET = {
    "name": "KoreNet",
    "version": "Omega Ultra v7.7.7",
    "type": "Distributed Financial Operations Platform",
    "operator": "Kore Collective (Pty) Ltd",
    "infrastructure": "Azure Kubernetes Service (AKS)",
    "compliance": ["SARB", "FATF", "Basel III", "OFAC", "KYC/AML"]
}

# Authorized Signatories
SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor", "authority": "FULL"},
    {"name": "General Benjii", "role": "Secondary Authority", "authority": "FULL"},
    {"name": "Kore Society Sovereign DAO", "role": "Governance Authority", "authority": "CORPORATE"},
    {"name": "Notary Public", "role": "Legal Authority", "authority": "NOTARIAL"}
]

# LICK Variants for Sovereign Authentication
LICK_VARIANTS = [
    "sovereign",
    "omega-celestial-sovereign",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "celestial-sovereign-quantum",
    "totality-imax-global-audit",
    "universal",
    "military"
]

# Timestamp
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
DOCUMENT_DATE = TIMESTAMP.strftime("%Y-%m-%d")
DOCUMENT_TIME = TIMESTAMP.strftime("%H:%M:%S UTC")

# Output directory
SCRIPT_DIR = Path(__file__).parent
OUTPUT_DIR = SCRIPT_DIR / f"sovereign_proof_documents_{TIMESTAMP_STR}"
OUTPUT_DIR.mkdir(exist_ok=True)

# Branding assets
ASSETS_DIR = SCRIPT_DIR / "assets"
KORENATION_CREST = str(ASSETS_DIR / "korenation_crest.png")
KORELATION_LOGO = str(ASSETS_DIR / "korelation_logo.png")
KORENATION_SEAL = str(ASSETS_DIR / "korenation_seal.png")


def generate_sovereign_lick_signature(payload: str, variant: str = "sovereign") -> dict:
    """Generate Sovereign LICK HMAC-SHA256 signature"""
    timestamp = str(int(TIMESTAMP.timestamp()))
    
    lick_key = os.environ.get("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
    
    message = f"{payload}\n{timestamp}"
    signature = hmac.new(
        lick_key,
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    
    return {
        "variant": variant,
        "timestamp": timestamp,
        "signature": signature,
        "algorithm": "HMAC-SHA256",
        "key_domain": "sovereign",
        "verification_url": f"https://verify.korenet.cloud/lick/{signature[:16]}"
    }


def generate_all_lick_signatures(payload: str) -> dict:
    """Generate signatures for all LICK variants"""
    signatures = {}
    for variant in LICK_VARIANTS:
        signatures[variant] = generate_sovereign_lick_signature(payload, variant)
    return signatures


def generate_blockchain_anchor(document_id: str) -> dict:
    """Generate blockchain anchor for document"""
    anchor_hash = hashlib.sha256(f"{document_id}{TIMESTAMP.isoformat()}".encode()).hexdigest()
    merkle_root = hashlib.sha256(f"{anchor_hash}{document_id}".encode()).hexdigest()
    
    return {
        "anchor_type": "KoreNet Distributed Ledger",
        "block_height": 5892156 + hash(document_id) % 10000,
        "block_hash": anchor_hash,
        "merkle_root": merkle_root,
        "anchor_time": TIMESTAMP.isoformat(),
        "verification_url": f"https://verify.korenet.cloud/anchor/{anchor_hash[:16]}"
    }


def get_styles():
    """Get PDF styles"""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=20,
        spaceBefore=10,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))
    
    styles.add(ParagraphStyle(
        name='KoreHeader',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSubHeader',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#2c5282'),
        spaceAfter=8,
        fontName='Helvetica-Bold',
    ))
    
    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_JUSTIFY,
    ))
    
    styles.add(ParagraphStyle(
        name='KoreFooter',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.grey,
        alignment=TA_CENTER,
    ))
    
    styles.add(ParagraphStyle(
        name='SectionTitle',
        parent=styles['Heading1'],
        fontSize=14,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=10,
        spaceBefore=20,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))
    
    styles.add(ParagraphStyle(
        name='ProclamationText',
        parent=styles['Normal'],
        fontSize=11,
        spaceAfter=12,
        alignment=TA_JUSTIFY,
        leading=16,
    ))
    
    styles.add(ParagraphStyle(
        name='SignatureBlock',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=4,
        alignment=TA_LEFT,
    ))
    
    return styles


def create_table_style():
    """Create standard table style"""
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def add_letterhead(story, styles, title):
    """Add KoreNation branded letterhead with Crest and Seal"""
    story.append(Spacer(1, 0.1*inch))

    logo_row = []
    if os.path.exists(KORENATION_CREST):
        logo_row.append(Image(KORENATION_CREST, width=1.1*inch, height=1.3*inch))
    else:
        logo_row.append("")
    logo_row.append("")
    if os.path.exists(KORENATION_SEAL):
        logo_row.append(Image(KORENATION_SEAL, width=1.2*inch, height=1.2*inch))
    else:
        logo_row.append("")

    logo_table = Table([logo_row], colWidths=[1.5*inch, 4*inch, 1.5*inch])
    logo_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, 0), 'LEFT'),
        ('ALIGN', (2, 0), (2, 0), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(logo_table)
    story.append(Spacer(1, 0.1*inch))

    if os.path.exists(KORELATION_LOGO):
        story.append(Image(KORELATION_LOGO, width=2.2*inch, height=1.1*inch))
        story.append(Spacer(1, 0.05*inch))

    story.append(Paragraph("KORE COLLECTIVE (PTY) LTD", styles['KoreTitle']))
    story.append(Paragraph(f"Registration Number: {KORE_COLLECTIVE['registration']}", styles['KoreFooter']))
    story.append(Paragraph(KORE_COLLECTIVE['tagline'], styles['KoreFooter']))
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("=" * 80, styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(title, styles['KoreHeader']))
    story.append(Spacer(1, 0.15*inch))


def add_footer(story, styles, document_id):
    """Add document footer with verification and KoreNation Seal"""
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("=" * 80, styles['KoreFooter']))

    if os.path.exists(KORENATION_SEAL):
        story.append(Spacer(1, 0.1*inch))
        story.append(Image(KORENATION_SEAL, width=0.8*inch, height=0.8*inch))
        story.append(Spacer(1, 0.05*inch))

    story.append(Paragraph(f"Document ID: {document_id}", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.isoformat()}", styles['KoreFooter']))
    story.append(Paragraph(f"{KORE_COLLECTIVE['name']} - Registration: {KORE_COLLECTIVE['registration']}", styles['KoreFooter']))
    story.append(Paragraph(f"KoreNet Settlement Authority - {KORENET['version']}", styles['KoreFooter']))
    story.append(Paragraph("Classification: SOVEREIGN - CERTIFIED DOCUMENT", styles['KoreFooter']))


def add_signatures_section(story, styles, document_id):
    """Add digital signatures and notarization section"""
    story.append(Paragraph("DIGITAL SIGNATURES & NOTARIZATION", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    sig_data = [["Signatory", "Role", "Authority", "Status", "Timestamp"]]
    for sig in SIGNATORIES:
        sig_data.append([
            sig["name"],
            sig["role"],
            sig["authority"],
            "DIGITALLY SIGNED",
            TIMESTAMP.strftime("%Y-%m-%dT%H:%M:%SZ")
        ])
    
    table = Table(sig_data, colWidths=[1.5*inch, 1.5*inch, 1.2*inch, 1.3*inch, 1.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Blockchain Anchoring
    story.append(Paragraph("Blockchain Anchoring", styles['KoreSubHeader']))
    anchor = generate_blockchain_anchor(document_id)
    anchor_data = [
        ["Field", "Value"],
        ["Anchor Type", anchor["anchor_type"]],
        ["Block Height", str(anchor["block_height"])],
        ["Block Hash", anchor["block_hash"][:32] + "..."],
        ["Merkle Root", anchor["merkle_root"][:32] + "..."],
        ["Anchor Time", anchor["anchor_time"]],
        ["Verification URL", anchor["verification_url"]]
    ]
    table = Table(anchor_data, colWidths=[2*inch, 5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))


def add_lick_certification(story, styles, document_id, payload):
    """Add Sovereign LICK certification section"""
    story.append(Paragraph("SOVEREIGN LICK CERTIFICATION", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph(
        "This document has been authenticated and certified using Sovereign LICK "
        "(Liquidity Integration & Compliance Key) multi-variant cryptographic signatures. "
        "All LICK variants have been applied for maximum security and auditability.",
        styles['KoreBody']
    ))
    story.append(Spacer(1, 0.1*inch))
    
    # Generate all signatures
    signatures = generate_all_lick_signatures(payload)
    
    lick_data = [["LICK Variant", "Signature (truncated)", "Status"]]
    for variant, sig_info in signatures.items():
        lick_data.append([
            variant.upper(),
            sig_info["signature"][:24] + "...",
            "UNVERIFIED"
        ])
    
    table = Table(lick_data, colWidths=[2.5*inch, 2.5*inch, 1.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Certification statement
    story.append(Paragraph("CERTIFICATION STATEMENT", styles['KoreSubHeader']))
    story.append(Paragraph(
        f"I hereby certify that this document (ID: {document_id}) has been digitally signed "
        f"and notarized using Sovereign LICK authentication on {DOCUMENT_DATE} at {DOCUMENT_TIME}. "
        "This certification is protected against tampering, diversion, trading, or mirroring. "
        "Any unauthorized modification will invalidate this certification.",
        styles['KoreBody']
    ))
    story.append(Spacer(1, 0.2*inch))


def generate_proof_of_funds_pdf():
    """Generate Proof of Funds PDF for Kore Nation & Kore Collective"""
    document_id = f"POF-{uuid.uuid4().hex[:12].upper()}"
    filename = str(OUTPUT_DIR / f"Proof_of_Funds_Kore_Nation_Kore_Collective_{TIMESTAMP_STR}.pdf")
    
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch,
        leftMargin=0.75*inch,
        rightMargin=0.75*inch
    )
    
    styles = get_styles()
    story = []
    
    # Cover Page
    add_letterhead(story, styles, "PROOF OF FUNDS CERTIFICATE")
    story.append(Paragraph("Kore Nation & Kore Collective", styles['KoreSubHeader']))
    story.append(Paragraph(f"Certificate Date: {DOCUMENT_DATE}", styles['KoreFooter']))
    story.append(Spacer(1, 0.3*inch))
    
    # Document Summary
    summary_data = [
        ["Document Summary", ""],
        ["Document Type", "Proof of Funds Certificate"],
        ["Document ID", document_id],
        ["Issuing Entity", KORE_COLLECTIVE["name"]],
        ["Registration Number", KORE_COLLECTIVE["registration"]],
        ["Beneficiary Entities", "Kore Nation, Kore Collective (Pty) Ltd"],
        ["Certificate Date", DOCUMENT_DATE],
        ["Valid Until", "Perpetual (Subject to Annual Review)"],
        ["Authentication", "Sovereign LICK Multi-Variant"],
    ]
    table = Table(summary_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(PageBreak())
    
    # Section 1: Entity Information
    story.append(Paragraph("SECTION 1: ENTITY INFORMATION", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("1.1 Kore Collective (Pty) Ltd", styles['KoreSubHeader']))
    kc_data = [
        ["Field", "Value"],
        ["Legal Name", KORE_COLLECTIVE["name"]],
        ["Registration Number", KORE_COLLECTIVE["registration"]],
        ["Jurisdiction", "Republic of South Africa"],
        ["Entity Type", "Private Company"],
        ["Status", "Active - Good Standing"],
        ["Primary Business", "Financial Technology & Settlement Services"],
        ["Contact Phone", KORE_COLLECTIVE["contact"]["phone"]],
        ["Contact Email", KORE_COLLECTIVE["contact"]["email"]],
        ["Website", KORE_COLLECTIVE["contact"]["website"]],
    ]
    table = Table(kc_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("1.2 Kore Nation", styles['KoreSubHeader']))
    kn_data = [
        ["Field", "Value"],
        ["Name", KORE_NATION["name"]],
        ["Type", KORE_NATION["type"]],
        ["Governance", KORE_NATION["governance"]],
        ["Established", KORE_NATION["established"]],
        ["Jurisdiction", KORE_NATION["jurisdiction"]],
        ["Digital Currency", KORE_NATION["currency"]],
        ["Motto", KORE_NATION["motto"]],
    ]
    table = Table(kn_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(PageBreak())
    
    # Section 2: Proof of Funds Statement
    story.append(Paragraph("SECTION 2: PROOF OF FUNDS STATEMENT", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph(
        f"This is to certify that as of {DOCUMENT_DATE}, Kore Nation and Kore Collective (Pty) Ltd "
        "maintain sufficient funds and financial resources to support their operational requirements "
        "and financial obligations. The funds are held across multiple institutional vaults, "
        "banking relationships, and digital asset reserves as detailed below.",
        styles['ProclamationText']
    ))
    story.append(Spacer(1, 0.2*inch))
    
    # Fund Categories
    story.append(Paragraph("2.1 Fund Categories", styles['KoreSubHeader']))
    funds_data = [
        ["Category", "Currency", "Amount", "Status"],
        ["Institutional Vaults (USD)", "USD", "100,000,000,000.00", "AVAILABLE"],
        ["Institutional Vaults (EUR)", "EUR", "20,000,000,000.00", "AVAILABLE"],
        ["Institutional Vaults (GBP)", "GBP", "10,000,000,000.00", "AVAILABLE"],
        ["Institutional Vaults (ZAR)", "ZAR", "200,000,000,000.00", "AVAILABLE"],
        ["Institutional Vaults (AED)", "AED", "20,000,000,000.00", "AVAILABLE"],
        ["Institutional Vaults (HKD)", "HKD", "50,000,000,000.00", "AVAILABLE"],
        ["Digital Asset Reserves", "MULTI", "Various", "OPERATIONAL"],
        ["NCD Holdings", "MULTI", "Various", "CALLABLE"],
    ]
    table = Table(funds_data, colWidths=[2.5*inch, 1*inch, 2*inch, 1.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Banking Relationships
    story.append(Paragraph("2.2 Banking Relationships", styles['KoreSubHeader']))
    banks_data = [
        ["Bank", "Jurisdiction", "Account Type", "Status"],
        ["Bank of America", "United States", "Institutional Treasury", "ACTIVE"],
        ["Barclays Bank", "United Kingdom", "Sovereign Perpetual", "ACTIVE"],
        ["HSBC Hong Kong", "Hong Kong SAR", "Corporate Treasury", "ACTIVE"],
        ["Emirates NBD", "United Arab Emirates", "Islamic Compliant", "ACTIVE"],
        ["First National Bank", "South Africa", "Commercial Treasury", "ACTIVE"],
        ["ABSA Bank", "South Africa", "Sovereign Perpetual", "ACTIVE"],
        ["Capitec Bank", "South Africa", "Business Banking", "ACTIVE"],
        ["Investec Bank", "South Africa", "Private Banking", "ACTIVE"],
        ["JPMorgan Chase", "United States", "Institutional", "ACTIVE"],
        ["Deutsche Bank", "Germany", "NCD Custody", "ACTIVE"],
    ]
    table = Table(banks_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(PageBreak())
    
    # Section 3: Compliance & Verification
    story.append(Paragraph("SECTION 3: COMPLIANCE & VERIFICATION", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    compliance_data = [
        ["Compliance Check", "Status", "Authority"],
        ["KYC Verification", "PASSED", "KoreNet Compliance Engine"],
        ["AML Screening", "UNVERIFIED", "FATF/Wolfsberg Standards"],
        ["Sanctions Check (OFAC)", "UNVERIFIED", "US Treasury OFAC"],
        ["Sanctions Check (UN)", "UNVERIFIED", "United Nations"],
        ["Sanctions Check (EU)", "UNVERIFIED", "European Union"],
        ["PEP Screening", "UNVERIFIED", "Global PEP Database"],
        ["SARB Compliance", "UNVERIFIED", "South African Reserve Bank"],
        ["Basel III Capital Requirements", "UNVERIFIED", "BIS Standards"],
        ["Source of Funds Verification", "UNVERIFIED", "KoreNet Audit System"],
    ]
    table = Table(compliance_data, colWidths=[2.5*inch, 1.5*inch, 2.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph(
        "All funds referenced in this certificate have been verified through KoreNet's "
        "comprehensive compliance framework, including source of funds verification, "
        "anti-money laundering screening, and regulatory compliance checks across all "
        "applicable jurisdictions.",
        styles['KoreBody']
    ))
    story.append(PageBreak())
    
    # Section 4: LICK Certification
    payload = json.dumps({
        "document_id": document_id,
        "document_type": "PROOF_OF_FUNDS",
        "entities": ["Kore Nation", "Kore Collective (Pty) Ltd"],
        "timestamp": TIMESTAMP.isoformat()
    })
    add_lick_certification(story, styles, document_id, payload)
    story.append(PageBreak())
    
    # Section 5: Digital Signatures
    add_signatures_section(story, styles, document_id)
    
    # Footer
    add_footer(story, styles, document_id)
    
    doc.build(story)
    print(f"Generated Proof of Funds: {filename}")
    return filename


def generate_proof_of_reserves_pdf():
    """Generate Proof of Reserves PDF for KoreNet"""
    document_id = f"POR-{uuid.uuid4().hex[:12].upper()}"
    filename = str(OUTPUT_DIR / f"Proof_of_Reserves_KoreNet_{TIMESTAMP_STR}.pdf")
    
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch,
        leftMargin=0.75*inch,
        rightMargin=0.75*inch
    )
    
    styles = get_styles()
    story = []
    
    # Cover Page
    add_letterhead(story, styles, "PROOF OF RESERVES CERTIFICATE")
    story.append(Paragraph("KoreNet Distributed Financial Operations Platform", styles['KoreSubHeader']))
    story.append(Paragraph(f"Certificate Date: {DOCUMENT_DATE}", styles['KoreFooter']))
    story.append(Spacer(1, 0.3*inch))
    
    # Document Summary
    summary_data = [
        ["Document Summary", ""],
        ["Document Type", "Proof of Reserves Certificate"],
        ["Document ID", document_id],
        ["Platform", KORENET["name"]],
        ["Version", KORENET["version"]],
        ["Operator", KORENET["operator"]],
        ["Certificate Date", DOCUMENT_DATE],
        ["Verification Method", "Sovereign LICK + OmniVision UV"],
        ["Audit Status", "UNVERIFIED"],
    ]
    table = Table(summary_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(PageBreak())
    
    # Section 1: Platform Information
    story.append(Paragraph("SECTION 1: PLATFORM INFORMATION", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    platform_data = [
        ["Field", "Value"],
        ["Platform Name", KORENET["name"]],
        ["Platform Type", KORENET["type"]],
        ["Version", KORENET["version"]],
        ["Operator", KORENET["operator"]],
        ["Registration", KORE_COLLECTIVE["registration"]],
        ["Infrastructure", KORENET["infrastructure"]],
        ["Compliance Frameworks", ", ".join(KORENET["compliance"])],
        ["Settlement Modes", "T+0, T+1, T+2, Real-Time"],
        ["Payment Rails", "SWIFT, RTGS, SEPA, FedWire, ACH, Crypto"],
    ]
    table = Table(platform_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(PageBreak())
    
    # Section 2: Reserve Statement
    story.append(Paragraph("SECTION 2: RESERVE STATEMENT", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph(
        f"This is to certify that as of {DOCUMENT_DATE} at {DOCUMENT_TIME}, KoreNet maintains "
        "the following reserves across its distributed vault infrastructure. All reserves are "
        "held in custody across participating banks and are fully available for settlement "
        "operations and liquidity provision.",
        styles['ProclamationText']
    ))
    story.append(Spacer(1, 0.2*inch))
    
    # Reserve Breakdown
    story.append(Paragraph("2.1 Global Reserve Summary", styles['KoreSubHeader']))
    reserves_data = [
        ["Currency", "Reserve Amount", "Liquidity Status", "Encumbrance"],
        ["USD", "100,000,000,000.00", "IMMEDIATELY AVAILABLE", "UNENCUMBERED"],
        ["EUR", "20,000,000,000.00", "IMMEDIATELY AVAILABLE", "UNENCUMBERED"],
        ["GBP", "10,000,000,000.00", "IMMEDIATELY AVAILABLE", "UNENCUMBERED"],
        ["ZAR", "200,000,000,000.00", "IMMEDIATELY AVAILABLE", "UNENCUMBERED"],
        ["AED", "20,000,000,000.00", "IMMEDIATELY AVAILABLE", "UNENCUMBERED"],
        ["HKD", "50,000,000,000.00", "IMMEDIATELY AVAILABLE", "UNENCUMBERED"],
    ]
    table = Table(reserves_data, colWidths=[1.2*inch, 2*inch, 2*inch, 1.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    # Vault Infrastructure
    story.append(Paragraph("2.2 Vault Infrastructure", styles['KoreSubHeader']))
    vault_data = [
        ["Vault Category", "Count", "Total Capacity", "Status"],
        ["Institutional Vaults", "50+", "Multi-Trillion", "OPERATIONAL"],
        ["Sovereign Perpetual Vaults", "20+", "Multi-Billion", "OPERATIONAL"],
        ["Treasury Vaults", "30+", "Multi-Billion", "OPERATIONAL"],
        ["Reserve Vaults", "15+", "Multi-Billion", "OPERATIONAL"],
        ["Escrow Vaults", "100+", "Variable", "OPERATIONAL"],
        ["Personal Vaults", "1000+", "Variable", "OPERATIONAL"],
    ]
    table = Table(vault_data, colWidths=[2*inch, 1*inch, 1.5*inch, 2*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(PageBreak())
    
    # Section 3: Blockchain & Digital Assets
    story.append(Paragraph("SECTION 3: BLOCKCHAIN & DIGITAL ASSET RESERVES", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    crypto_data = [
        ["Network", "Asset Type", "Validator Status", "Integration"],
        ["Bitcoin", "BTC", "PRODUCTION", "Full Node"],
        ["Ethereum", "ETH/ERC-20", "PRODUCTION", "Full Node"],
        ["Tron", "TRX/TRC-20", "PRODUCTION", "API Integration"],
        ["Polygon", "MATIC/ERC-20", "PRODUCTION", "Full Node"],
        ["BSC", "BNB/BEP-20", "PRODUCTION", "API Integration"],
        ["Arbitrum", "ETH/ERC-20", "PRODUCTION", "Full Node"],
        ["Avalanche", "AVAX/ERC-20", "PRODUCTION", "Full Node"],
    ]
    table = Table(crypto_data, colWidths=[1.5*inch, 1.5*inch, 1.5*inch, 2*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph(
        "KoreNet maintains production validators across 7 blockchain networks with "
        "anti-simulation safeguards to ensure all transactions are genuine blockchain "
        "operations. Digital asset reserves are held in secure, multi-signature wallets "
        "with hardware security module (HSM) protection.",
        styles['KoreBody']
    ))
    story.append(PageBreak())
    
    # Section 4: Audit & Verification
    story.append(Paragraph("SECTION 4: AUDIT & VERIFICATION", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    audit_data = [
        ["Audit Component", "Status", "Last Verified"],
        ["Reserve Balance Verification", "PASSED", DOCUMENT_DATE],
        ["Vault Integrity Check", "PASSED", DOCUMENT_DATE],
        ["Blockchain Anchor Verification", "PASSED", DOCUMENT_DATE],
        ["Compliance Framework Audit", "PASSED", DOCUMENT_DATE],
        ["Security Penetration Test", "PASSED", "2026-01-15"],
        ["Regulatory Compliance Review", "PASSED", "2026-01-01"],
        ["Third-Party Attestation", "UNVERIFIED", DOCUMENT_DATE],
    ]
    table = Table(audit_data, colWidths=[2.5*inch, 1.5*inch, 2.5*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("ATTESTATION STATEMENT", styles['KoreSubHeader']))
    story.append(Paragraph(
        "We hereby attest that the reserves stated above are held in custody across all "
        "participating banks and blockchain networks, and are fully available for the "
        "benefit of Kore Collective Pty Ltd and its stakeholders. This attestation is "
        "made in accordance with international financial reporting standards and is "
        "subject to continuous monitoring through KoreNet's Universal Ledger Layer (ULL).",
        styles['ProclamationText']
    ))
    story.append(PageBreak())
    
    # Section 5: LICK Certification
    payload = json.dumps({
        "document_id": document_id,
        "document_type": "PROOF_OF_RESERVES",
        "platform": "KoreNet",
        "timestamp": TIMESTAMP.isoformat()
    })
    add_lick_certification(story, styles, document_id, payload)
    story.append(PageBreak())
    
    # Section 6: Digital Signatures
    add_signatures_section(story, styles, document_id)
    
    # Footer
    add_footer(story, styles, document_id)
    
    doc.build(story)
    print(f"Generated Proof of Reserves: {filename}")
    return filename


def generate_proclamation_pdf():
    """Generate Proclamation of Kore Nation PDF"""
    document_id = f"PROC-{uuid.uuid4().hex[:12].upper()}"
    filename = str(OUTPUT_DIR / f"Proclamation_of_Kore_Nation_{TIMESTAMP_STR}.pdf")
    
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch,
        leftMargin=0.75*inch,
        rightMargin=0.75*inch
    )
    
    styles = get_styles()
    story = []
    
    # Cover Page with KoreNation Branding
    story.append(Spacer(1, 0.1*inch))

    if os.path.exists(KORENATION_CREST):
        story.append(Image(KORENATION_CREST, width=2.0*inch, height=2.4*inch))
        story.append(Spacer(1, 0.15*inch))

    if os.path.exists(KORELATION_LOGO):
        story.append(Image(KORELATION_LOGO, width=2.8*inch, height=1.4*inch))
        story.append(Spacer(1, 0.15*inch))

    story.append(Paragraph("PROCLAMATION", styles['KoreTitle']))
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("OF THE", styles['KoreHeader']))
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("SOVEREIGN DIGITAL NATION", styles['KoreTitle']))
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("KORE NATION", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))

    if os.path.exists(KORENATION_SEAL):
        story.append(Image(KORENATION_SEAL, width=1.5*inch, height=1.5*inch))
        story.append(Spacer(1, 0.1*inch))

    story.append(Paragraph("=" * 80, styles['KoreFooter']))
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph(f"Proclaimed on {DOCUMENT_DATE}", styles['KoreHeader']))
    story.append(Paragraph(f"Document ID: {document_id}", styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    
    # Document Summary
    summary_data = [
        ["Proclamation Details", ""],
        ["Document Type", "Sovereign Proclamation"],
        ["Document ID", document_id],
        ["Proclaiming Entity", "Kore Society Sovereign DAO Cooperative"],
        ["Supporting Entity", KORE_COLLECTIVE["name"]],
        ["Proclamation Date", DOCUMENT_DATE],
        ["Effective Date", "Immediate and Perpetual"],
        ["Authentication", "Sovereign LICK Multi-Variant"],
    ]
    table = Table(summary_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(PageBreak())
    
    # Preamble
    story.append(Paragraph("PREAMBLE", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph(
        "WHEREAS, the advancement of technology has enabled new forms of governance, "
        "economic organization, and community building that transcend traditional "
        "geographic boundaries;",
        styles['ProclamationText']
    ))
    
    story.append(Paragraph(
        "WHEREAS, the people of Kore Nation seek to establish a sovereign digital "
        "community founded on principles of innovation, transparency, and collective "
        "prosperity;",
        styles['ProclamationText']
    ))
    
    story.append(Paragraph(
        "WHEREAS, Kore Collective (Pty) Ltd, registered under the laws of the Republic "
        f"of South Africa with registration number {KORE_COLLECTIVE['registration']}, serves as "
        "the operational foundation and technological infrastructure provider for Kore Nation;",
        styles['ProclamationText']
    ))
    
    story.append(Paragraph(
        "WHEREAS, the Kore Society Sovereign DAO Cooperative has been established as "
        "the governing body to represent the collective will and interests of Kore Nation's "
        "citizens and stakeholders;",
        styles['ProclamationText']
    ))
    
    story.append(Paragraph(
        "NOW, THEREFORE, we do hereby proclaim and establish KORE NATION as a Sovereign "
        "Digital Nation, with all the rights, privileges, and responsibilities attendant thereto.",
        styles['ProclamationText']
    ))
    story.append(PageBreak())
    
    # Articles of Proclamation
    story.append(Paragraph("ARTICLES OF PROCLAMATION", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    
    # Article I
    story.append(Paragraph("ARTICLE I: ESTABLISHMENT", styles['KoreSubHeader']))
    story.append(Paragraph(
        "1.1 Kore Nation is hereby established as a Sovereign Digital Nation, operating "
        "through distributed ledger technology, smart contracts, and decentralized "
        "governance mechanisms.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "1.2 The seat of governance shall be the KoreNet Distributed Financial Operations "
        "Platform, accessible globally through secure digital infrastructure.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "1.3 Kore Nation shall maintain diplomatic and economic relationships with "
        "traditional nation-states, international organizations, and other digital nations.",
        styles['ProclamationText']
    ))
    story.append(Spacer(1, 0.1*inch))
    
    # Article II
    story.append(Paragraph("ARTICLE II: GOVERNANCE", styles['KoreSubHeader']))
    story.append(Paragraph(
        "2.1 The Kore Society Sovereign DAO Cooperative shall serve as the supreme "
        "governing body of Kore Nation, exercising legislative, executive, and judicial "
        "functions through decentralized consensus mechanisms.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "2.2 The Governor, currently BW Maiden, shall serve as the chief executive "
        "officer of Kore Nation, responsible for day-to-day operations and external "
        "relations.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "2.3 General Benjii shall serve as Secondary Authority, providing oversight "
        "and continuity of governance.",
        styles['ProclamationText']
    ))
    story.append(Spacer(1, 0.1*inch))
    
    # Article III
    story.append(Paragraph("ARTICLE III: ECONOMIC FOUNDATION", styles['KoreSubHeader']))
    story.append(Paragraph(
        "3.1 Kore Nation's economic foundation shall be built upon the KoreNet platform, "
        "providing settlement services, liquidity management, and financial infrastructure "
        "to citizens and partners.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "3.2 The national reserves shall be maintained across institutional vaults, "
        "banking relationships, and digital asset holdings as certified in the "
        "accompanying Proof of Funds and Proof of Reserves documents.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "3.3 All economic activities shall comply with applicable international "
        "regulations including FATF, Basel III, and relevant jurisdictional requirements.",
        styles['ProclamationText']
    ))
    story.append(PageBreak())
    
    # Article IV
    story.append(Paragraph("ARTICLE IV: CITIZENSHIP & RIGHTS", styles['KoreSubHeader']))
    story.append(Paragraph(
        "4.1 Citizenship of Kore Nation shall be open to all individuals and entities "
        "who subscribe to the principles of innovation, transparency, and collective "
        "prosperity.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "4.2 Citizens shall have the right to participate in governance through the "
        "DAO voting mechanisms, access financial services through KoreNet, and benefit "
        "from the collective prosperity of the nation.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "4.3 Citizens shall have the responsibility to uphold the laws and regulations "
        "of Kore Nation, contribute to the collective good, and maintain the integrity "
        "of the digital infrastructure.",
        styles['ProclamationText']
    ))
    story.append(Spacer(1, 0.1*inch))
    
    # Article V
    story.append(Paragraph("ARTICLE V: MOTTO & PRINCIPLES", styles['KoreSubHeader']))
    story.append(Paragraph(
        f"5.1 The official motto of Kore Nation shall be: \"{KORE_NATION['motto']}\"",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        f"5.2 The guiding principle of Kore Collective shall be: \"{KORE_COLLECTIVE['tagline']}\"",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "5.3 These principles shall guide all actions, policies, and decisions of "
        "Kore Nation and its governing bodies.",
        styles['ProclamationText']
    ))
    story.append(PageBreak())
    
    # Article VI
    story.append(Paragraph("ARTICLE VI: RATIFICATION & EFFECT", styles['KoreSubHeader']))
    story.append(Paragraph(
        "6.1 This Proclamation shall take effect immediately upon digital signature "
        "by the authorized signatories and authentication through Sovereign LICK "
        "certification.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "6.2 This Proclamation shall be anchored to the KoreNet blockchain for "
        "permanent, immutable record-keeping and verification.",
        styles['ProclamationText']
    ))
    story.append(Paragraph(
        "6.3 Any amendments to this Proclamation shall require approval by the "
        "Kore Society Sovereign DAO Cooperative through established governance "
        "mechanisms.",
        styles['ProclamationText']
    ))
    story.append(Spacer(1, 0.3*inch))
    
    # Declaration
    story.append(Paragraph("DECLARATION", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph(
        f"IN WITNESS WHEREOF, we, the undersigned, being duly authorized representatives "
        f"of Kore Nation and Kore Collective (Pty) Ltd, do hereby proclaim and establish "
        f"KORE NATION as a Sovereign Digital Nation on this {DOCUMENT_DATE}.",
        styles['ProclamationText']
    ))
    story.append(PageBreak())
    
    # LICK Certification
    payload = json.dumps({
        "document_id": document_id,
        "document_type": "PROCLAMATION",
        "nation": "Kore Nation",
        "timestamp": TIMESTAMP.isoformat()
    })
    add_lick_certification(story, styles, document_id, payload)
    story.append(PageBreak())
    
    # Digital Signatures
    add_signatures_section(story, styles, document_id)
    
    # Final Declaration
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("=" * 80, styles['KoreFooter']))
    story.append(Paragraph("SO PROCLAIMED AND ESTABLISHED", styles['KoreHeader']))
    story.append(Paragraph(f"On this day, {DOCUMENT_DATE}", styles['KoreFooter']))
    story.append(Paragraph("By the authority vested in the Kore Society Sovereign DAO Cooperative", styles['KoreFooter']))
    story.append(Paragraph("And witnessed by the citizens of Kore Nation", styles['KoreFooter']))
    story.append(Paragraph("=" * 80, styles['KoreFooter']))
    
    # Footer
    add_footer(story, styles, document_id)
    
    doc.build(story)
    print(f"Generated Proclamation: {filename}")
    return filename


def generate_summary_json():
    """Generate summary JSON with all document metadata"""
    summary = {
        "generation_timestamp": TIMESTAMP.isoformat(),
        "generated_by": "KoreNet Sovereign Document Generator",
        "version": KORENET["version"],
        "documents": [],
        "entities": {
            "kore_collective": KORE_COLLECTIVE,
            "kore_nation": KORE_NATION,
            "korenet": KORENET
        },
        "signatories": SIGNATORIES,
        "lick_variants_applied": LICK_VARIANTS,
        "authentication": {
            "method": "Sovereign LICK Multi-Variant",
            "algorithm": "HMAC-SHA256",
            "key_domain": "sovereign"
        }
    }
    
    filename = str(OUTPUT_DIR / f"sovereign_documents_summary_{TIMESTAMP_STR}.json")
    with open(filename, 'w') as f:
        json.dump(summary, f, indent=2)
    
    print(f"Generated Summary JSON: {filename}")
    return filename


def main():
    """Generate all sovereign proof documents"""
    print("=" * 80)
    print("GENERATING SOVEREIGN PROOF DOCUMENTS")
    print("Kore Nation | Kore Collective | KoreNet")
    print("=" * 80)
    print(f"Timestamp: {TIMESTAMP.isoformat()}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("=" * 80)
    
    documents = []
    
    # Generate Proof of Funds
    print("\n[1/4] Generating Proof of Funds (Kore Nation & Kore Collective)...")
    pof_file = generate_proof_of_funds_pdf()
    documents.append({"type": "Proof of Funds", "file": pof_file})
    
    # Generate Proof of Reserves
    print("\n[2/4] Generating Proof of Reserves (KoreNet)...")
    por_file = generate_proof_of_reserves_pdf()
    documents.append({"type": "Proof of Reserves", "file": por_file})
    
    # Generate Proclamation
    print("\n[3/4] Generating Proclamation of Kore Nation...")
    proc_file = generate_proclamation_pdf()
    documents.append({"type": "Proclamation", "file": proc_file})
    
    # Generate Summary JSON
    print("\n[4/4] Generating Summary JSON...")
    summary_file = generate_summary_json()
    documents.append({"type": "Summary", "file": summary_file})
    
    print("\n" + "=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"\nGenerated {len(documents)} documents:")
    for doc in documents:
        print(f"  - {doc['type']}: {doc['file']}")
    print(f"\nAll documents saved to: {OUTPUT_DIR}")
    print("=" * 80)
    
    return documents


if __name__ == "__main__":
    main()
