#!/usr/bin/env python3
"""
Generate Kore Branded KoreID Whitepaper PDF
============================================
Creates a comprehensive KoreID - Military-Grade Enterprise Identity Integration
whitepaper with Kore Collective branding.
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
    ListFlowable, ListItem
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

TIMESTAMP = datetime.now(timezone.utc)
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
KORE_LIGHT_BLUE = colors.HexColor('#2c5282')
KORE_GOLD = colors.HexColor('#d69e2e')
KORE_GRAY = colors.HexColor('#4a5568')
KORE_GREEN = colors.HexColor('#276749')
KORE_PURPLE = colors.HexColor('#6b21a8')


def get_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=28,
        textColor=KORE_NAVY,
        spaceAfter=20,
        spaceBefore=30,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='KoreSubtitle',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=KORE_LIGHT_BLUE,
        spaceAfter=15,
        spaceBefore=10,
        alignment=TA_CENTER,
        fontName='Helvetica-Oblique',
    ))

    styles.add(ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=KORE_NAVY,
        spaceAfter=12,
        spaceBefore=20,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='SubSectionHeader',
        parent=styles['Heading3'],
        fontSize=13,
        textColor=KORE_BLUE,
        spaceAfter=8,
        spaceBefore=15,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.black,
        spaceAfter=10,
        spaceBefore=5,
        alignment=TA_JUSTIFY,
        leading=16,
    ))

    styles.add(ParagraphStyle(
        name='BulletText',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        spaceAfter=5,
        leftIndent=20,
        leading=14,
    ))

    styles.add(ParagraphStyle(
        name='KoreFooter',
        parent=styles['Normal'],
        fontSize=8,
        textColor=KORE_GRAY,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='CodeBlock',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=9,
        textColor=KORE_NAVY,
        backColor=colors.HexColor('#f7fafc'),
        spaceAfter=10,
        spaceBefore=10,
        leftIndent=10,
        rightIndent=10,
    ))

    styles.add(ParagraphStyle(
        name='Quote',
        parent=styles['Normal'],
        fontSize=11,
        textColor=KORE_GRAY,
        fontName='Helvetica-Oblique',
        leftIndent=30,
        rightIndent=30,
        spaceAfter=15,
        spaceBefore=15,
    ))

    return styles


def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_NAVY),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_purple_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_PURPLE),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#faf5ff')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#d8b4fe')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_koreid_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREID_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=0.75*inch,
        bottomMargin=0.75*inch,
        leftMargin=0.75*inch,
        rightMargin=0.75*inch
    )
    styles = get_styles()
    story = []

    # ==================== COVER PAGE ====================
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreID", styles['KoreTitle']))
    story.append(Paragraph("Military-Grade Enterprise Identity Integration", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("UNIVERSAL IDENTITY FOR THE FINANCIAL UNIVERSE", styles['SectionHeader']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 77.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Paragraph("https://koreid.korenet.cloud", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    # ==================== TABLE OF CONTENTS ====================
    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))

    toc_items = [
        ("1. Executive Summary", "3"),
        ("2. The Challenge: Identity in Financial Systems", "5"),
        ("3. The KoreID Specification", "7"),
        ("4. KoreID Format &amp; Structure", "9"),
        ("5. Entity Types", "11"),
        ("6. Cross-Module Integration", "13"),
        ("7. Compliance &amp; KYC/AML Integration", "15"),
        ("8. Biometric Verification", "17"),
        ("9. Central Bank ID Systems Integration", "19"),
        ("10. Validation &amp; Checksum", "21"),
        ("11. Security Architecture", "23"),
        ("12. Database &amp; Persistence", "25"),
        ("13. API Reference", "27"),
        ("14. Deployment &amp; Infrastructure", "29"),
        ("15. Conclusion", "31"),
    ]

    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])

    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    # ==================== SECTION 1: EXECUTIVE SUMMARY ====================
    story.append(PageBreak())
    story.append(Paragraph("1. EXECUTIVE SUMMARY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID is the universal identity layer of the KoreNet ecosystem\u2014a military-grade "
        "enterprise identity integration system that assigns a unique, cryptographically "
        "verifiable identifier to every entity, transaction, message, and asset across the "
        "entire platform. From vaults and payments to biometric identities and smart contracts, "
        "every object in KoreNet carries a KoreID that guarantees provenance, traceability, "
        "and compliance.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "KoreID is not a conventional UUID or account number. It is a structured, semantically "
        "rich identifier that encodes the entity type, creation date, parent relationship, "
        "currency, network, treasury, and sequence information into a 34-character format with "
        "built-in XOR checksum validation. Every KoreID is unique across the entire KoreNet "
        "universe and can be independently validated without a database lookup.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        '"One identity. Every entity. Full traceability. Zero ambiguity."',
        styles['Quote']
    ))

    story.append(Paragraph("Key Figures", styles['SubSectionHeader']))

    figures_data = [
        ["Metric", "Value"],
        ["KoreID Format Length", "34 characters (DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX)"],
        ["Entity Types Supported", "15 (Vault, Transaction, Message, User, Organization, etc.)"],
        ["Cross-Module Integrations", "6+ (KoreVault, KorePay, KoreBridge, Escrow, Smart Contracts, KorePassport)"],
        ["Biometric Modalities", "4 (Fingerprint, Facial Recognition, Voice, Iris Scan)"],
        ["Central Bank Integrations", "7 (Fed Reserve, ECB, BoE, RBA, CBN, BCB, SARB)"],
        ["Compliance Standards", "KYC, KYB, AML, FATF, Basel III, GDPR, CCPA"],
        ["Global AML/KYC APIs", "7 (SWIFT KYC Registry, World-Check, LexisNexis, Refinitiv, OFAC, EU, UN)"],
        ["Validation Rules", "5 (Format, Checksum, Uniqueness, Parent, Sequence)"],
    ]

    figures_table = Table(figures_data, colWidths=[2.5*inch, 3.5*inch])
    figures_table.setStyle(create_table_style())
    story.append(figures_table)

    # ==================== SECTION 2: THE CHALLENGE ====================
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: IDENTITY IN FINANCIAL SYSTEMS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Financial identity today is a patchwork of incompatible systems. Banks use account "
        "numbers, SWIFT codes, and BICs. Blockchain networks use wallet addresses. Regulatory "
        "bodies use LEIs and tax identifiers. Payment networks use their own reference formats. "
        "The result is a fragmented identity landscape that creates:",
        styles['KoreBody']
    ))

    challenges = [
        "Identity Fragmentation: A single entity may have dozens of identifiers across "
        "different systems with no reliable way to correlate them",
        "Compliance Gaps: KYC/AML checks performed in one system are not portable to "
        "another, forcing redundant verification and increasing costs",
        "Traceability Failures: When transactions cross system boundaries, the audit trail "
        "breaks, making it impossible to trace end-to-end flows",
        "Reconciliation Overhead: Financial institutions spend billions annually reconciling "
        "identifiers across internal systems, counterparties, and regulators",
        "Fraud Vulnerability: Inconsistent identity verification across systems creates "
        "gaps that sophisticated attackers exploit for identity fraud and money laundering",
        "Scalability Limits: Legacy identifier schemes (account numbers, UUIDs) carry no "
        "semantic information, requiring expensive database lookups for every operation",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # ==================== SECTION 3: THE KOREID SPECIFICATION ====================
    story.append(PageBreak())
    story.append(Paragraph("3. THE KOREID SPECIFICATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID solves the identity problem by providing a single, universal identifier format "
        "that works across every module, every transaction type, and every integration point "
        "in the KoreNet ecosystem. The KoreID specification (version 3.0) defines a structured "
        "34-character identifier with six segments, each encoding critical metadata.",
        styles['KoreBody']
    ))

    story.append(Paragraph("3.1 Format Pattern", styles['SubSectionHeader']))

    story.append(Paragraph(
        "DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX",
        styles['CodeBlock']
    ))

    story.append(Paragraph("3.2 Segment Breakdown", styles['SubSectionHeader']))

    segment_data = [
        ["Segment", "Length", "Format", "Description"],
        ["S1", "8 chars", "DDMMYY + 2-hex ID-type", "Date prefix and entity type"],
        ["S2", "8 chars", "2-hex parent type + 1-hex treasury + 5-hex network", "Parent entity information"],
        ["S3", "4 chars", "3-hex ISO currency + 1-hex XOR checksum", "Currency and validation"],
        ["S4", "4 chars", "4-hex network (first half)", "Network identifier part 1"],
        ["S5", "4 chars", "4-hex network (second half)", "Network identifier part 2"],
        ["S6", "12 chars", "4-hex parent seq + 1-hex treasury + 4-hex seq + 3-hex nonce", "Sequence and nonce"],
    ]

    segment_table = Table(segment_data, colWidths=[0.8*inch, 0.9*inch, 2*inch, 2.3*inch])
    segment_table.setStyle(create_purple_table_style())
    story.append(segment_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("3.3 KoreID Types", styles['SubSectionHeader']))

    story.append(Paragraph(
        "KoreID supports three generation modes: Standard (KORE{yyyyMMdd}{random8}), "
        "Typed (KORE-{TYPE}-{hex8}-{hex4}), and the full PDF Specification format above. "
        "The typed format uses prefixes: VLT (Vault), TXN (Transaction), ENT (Entity), "
        "BIO (BiometricIdentity), SOV (SovereignRegistry), ASR (AssetRegistry), "
        "CLR (ClearingChannel), MSG (Message).",
        styles['KoreBody']
    ))

    # ==================== SECTION 4: KOREID FORMAT ====================
    story.append(PageBreak())
    story.append(Paragraph("4. KOREID FORMAT &amp; STRUCTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The KoreID format is designed for both human readability and machine parseability. "
        "The date prefix enables chronological sorting, the entity type enables type-safe "
        "routing, and the XOR checksum enables offline validation without database access.",
        styles['KoreBody']
    ))

    story.append(Paragraph("4.1 Generation Modes", styles['SubSectionHeader']))

    gen_data = [
        ["Mode", "Format", "Example", "Use Case"],
        ["Standard", "KORE{yyyyMMdd}{random8}", "KORE20260212A3F8B2C1", "General-purpose"],
        ["Typed (Vault)", "KORE-VLT-{hex8}-{hex4}", "KORE-VLT-A3F8B2C1-D4E5", "Vault operations"],
        ["Typed (Transaction)", "KORE-TXN-{hex8}-{hex4}", "KORE-TXN-F7A2B8C3-E1D2", "Payment tracking"],
        ["Typed (Entity)", "KORE-ENT-{hex8}-{hex4}", "KORE-ENT-B1C2D3E4-F5A6", "Entity registration"],
        ["Typed (Biometric)", "KORE-BIO-{hex8}-{hex4}", "KORE-BIO-D4E5F6A7-B8C9", "Identity verification"],
        ["Typed (Sovereign)", "KORE-SOV-{hex8}-{hex4}", "KORE-SOV-E5F6A7B8-C9D0", "Sovereign registry"],
        ["Typed (Asset)", "KORE-ASR-{hex8}-{hex4}", "KORE-ASR-F6A7B8C9-D0E1", "Asset registration"],
        ["Full Specification", "DDMMYYTT/XXXXXXXX-XXXX-...", "120226A3/F8B2C1D4-E5F6-...", "Full traceability"],
    ]

    gen_table = Table(gen_data, colWidths=[1.2*inch, 1.5*inch, 1.8*inch, 1.5*inch])
    gen_table.setStyle(create_table_style())
    story.append(gen_table)

    # ==================== SECTION 5: ENTITY TYPES ====================
    story.append(PageBreak())
    story.append(Paragraph("5. ENTITY TYPES", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID supports 15 entity types, each identified by a 2-character hex code in the "
        "first segment. The entity type determines the validation rules, access control "
        "policies, and compliance requirements applied to the identifier.",
        styles['KoreBody']
    ))

    entity_data = [
        ["Code", "Entity Type", "Description"],
        ["01", "Vault", "Secure digital vault for fiat and crypto holdings"],
        ["02", "Transaction", "Financial transaction record (payment, transfer, settlement)"],
        ["03", "Message", "Financial messaging (ISO 20022, SWIFT MT, internal)"],
        ["04", "Voucher", "Digital voucher or prepaid instrument"],
        ["05", "Krpt", "Keyed Random Proof Token for authorization"],
        ["06", "Lick", "LICK authentication credential"],
        ["07", "Entity", "Legal entity (company, trust, fund)"],
        ["08", "BiometricIdentity", "Biometric identity profile (fingerprint, face, iris, voice)"],
        ["09", "SmartContract", "Deployed smart contract on KoreChain"],
        ["0A", "Escrow", "Escrow arrangement for conditional settlement"],
        ["0B", "Payment", "Payment instruction or initiation"],
        ["0C", "Settlement", "Settlement confirmation or finality record"],
        ["0D", "User", "Individual user account"],
        ["0E", "Organization", "Organizational entity with sub-entities"],
        ["0F", "Device", "Registered device (hardware key, mobile, HSM)"],
    ]

    entity_table = Table(entity_data, colWidths=[0.8*inch, 1.5*inch, 3.7*inch])
    entity_table.setStyle(create_purple_table_style())
    story.append(entity_table)

    # ==================== SECTION 6: CROSS-MODULE INTEGRATION ====================
    story.append(PageBreak())
    story.append(Paragraph("6. CROSS-MODULE INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Every module in the KoreNet ecosystem requires KoreID for all operations. The "
        "cross-module integration framework ensures that KoreIDs are generated, validated, "
        "and tracked consistently across all 40+ microservices. Each module registers its "
        "KoreID requirements including entity types, generation triggers, and validation "
        "points.",
        styles['KoreBody']
    ))

    integration_data = [
        ["Module", "KoreID Type", "Generated On", "Validated On"],
        ["KoreVault", "01 (Vault)", "Vault creation, vault update", "All vault operations"],
        ["KorePay", "0B (Payment)", "Payment initiation", "Payment processing, settlement"],
        ["KoreBridge", "03 (Message)", "Message translation", "Message routing"],
        ["Escrow", "0A (Escrow)", "Escrow creation", "All escrow operations"],
        ["SmartContracts", "09 (SmartContract)", "Contract deployment", "Contract execution"],
        ["KorePassport", "08 (Biometric)", "Identity verification", "Cross-border operations"],
    ]

    integration_table = Table(integration_data, colWidths=[1.3*inch, 1.2*inch, 1.5*inch, 2*inch])
    integration_table.setStyle(create_table_style())
    story.append(integration_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("6.1 Integration Requirements", styles['SubSectionHeader']))

    requirements = [
        "All modules MUST require KoreID for entity identification, transaction tracking, "
        "message routing, and user authentication",
        "Validation mode is set to STRICT: all KoreIDs must pass format, checksum, "
        "uniqueness, parent, and sequence validation before acceptance",
        "Cross-module consistency checks ensure KoreIDs reference valid entities across "
        "module boundaries via the CheckKoreIdConsistency service",
        "Balance limit checks validate that vault KoreIDs reference accounts within "
        "authorized transaction limits",
        "Compliance rule checks ensure all KoreID-bearing entities meet jurisdictional "
        "regulatory requirements",
    ]
    for r in requirements:
        story.append(Paragraph(f"\u2022 {r}", styles['BulletText']))

    # ==================== SECTION 7: COMPLIANCE ====================
    story.append(PageBreak())
    story.append(Paragraph("7. COMPLIANCE &amp; KYC/AML INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID serves as the universal identity for compliance operations across the KoreNet "
        "ecosystem. Every KoreID-bearing entity is subject to KYC (Know Your Customer), "
        "KYB (Know Your Business), and AML (Anti-Money Laundering) validation through "
        "integrated global compliance APIs.",
        styles['KoreBody']
    ))

    story.append(Paragraph("7.1 Global AML/KYC API Integrations", styles['SubSectionHeader']))

    aml_data = [
        ["API Provider", "Service", "Coverage"],
        ["SWIFT KYC Registry", "KYC due diligence", "Global correspondent banking"],
        ["Thomson Reuters World-Check", "Risk screening", "2.2 million profiles, 240 countries"],
        ["LexisNexis Risk Solutions", "Identity verification", "Global consumer and business data"],
        ["Refinitiv Compliance Solutions", "AML screening", "Sanctions, PEPs, adverse media"],
        ["OFAC Sanctions Lists", "US sanctions screening", "SDN, Consolidated, Sectoral lists"],
        ["EU Sanctions Lists", "European sanctions", "EU restrictive measures registry"],
        ["UN Sanctions Lists", "International sanctions", "UN Security Council consolidated list"],
    ]

    aml_table = Table(aml_data, colWidths=[2*inch, 1.5*inch, 2.5*inch])
    aml_table.setStyle(create_table_style())
    story.append(aml_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("7.2 Compliance Standards", styles['SubSectionHeader']))

    standards = [
        "FATF: Financial Action Task Force Travel Rule compliance for cross-border transfers",
        "Basel III: Capital adequacy and risk-weighted asset calculations tied to entity KoreIDs",
        "GDPR: Data protection and right to erasure for EU-resident KoreID holders",
        "CCPA: California Consumer Privacy Act compliance for US-based entities",
        "KYC/KYB: Full identity verification with document validation and liveness checks",
        "AML: Real-time transaction monitoring and suspicious activity reporting",
    ]
    for s in standards:
        story.append(Paragraph(f"\u2022 {s}", styles['BulletText']))

    # ==================== SECTION 8: BIOMETRIC VERIFICATION ====================
    story.append(PageBreak())
    story.append(Paragraph("8. BIOMETRIC VERIFICATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID integrates multi-modal biometric verification for enhanced identity assurance. "
        "Every KoreID with entity type 08 (BiometricIdentity) links to a biometric profile "
        "containing one or more verified biometric modalities, enabling passwordless "
        "authentication and identity verification at any point in the financial workflow.",
        styles['KoreBody']
    ))

    bio_data = [
        ["Modality", "Technology", "Accuracy", "Use Case"],
        ["Fingerprint", "Capacitive + optical sensor fusion", "99.9% FAR < 0.001%", "Device unlock, transaction signing"],
        ["Facial Recognition", "3D depth mapping + liveness detection", "99.7% FAR < 0.01%", "Onboarding, high-value authorization"],
        ["Voice Recognition", "Neural voiceprint + anti-spoofing", "98.5% FAR < 0.1%", "Phone banking, voice commands"],
        ["Iris Scan", "Near-infrared pattern matching", "99.99% FAR < 0.0001%", "Maximum security operations"],
    ]

    bio_table = Table(bio_data, colWidths=[1.2*inch, 1.8*inch, 1.3*inch, 1.7*inch])
    bio_table.setStyle(create_purple_table_style())
    story.append(bio_table)

    # ==================== SECTION 9: CENTRAL BANK INTEGRATION ====================
    story.append(PageBreak())
    story.append(Paragraph("9. CENTRAL BANK ID SYSTEMS INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID integrates with central bank identity systems across major jurisdictions, "
        "enabling sovereign identity verification and regulatory reporting. These integrations "
        "allow KoreID to serve as a bridge between the KoreNet ecosystem and national "
        "financial identity infrastructure.",
        styles['KoreBody']
    ))

    cb_data = [
        ["Central Bank", "Region", "Integration"],
        ["Federal Reserve", "North America", "FedID interoperability, Fedwire participant registry"],
        ["European Central Bank", "Europe", "ECB identifier mapping, TARGET2 participant codes"],
        ["Bank of England", "United Kingdom", "BoE entity registry, CHAPS sort code mapping"],
        ["Reserve Bank of Australia", "Australia", "NPP PayID integration, BSB mapping"],
        ["Central Bank of Nigeria", "Africa", "BVN (Bank Verification Number) linking"],
        ["Banco Central do Brasil", "South America", "CPF/CNPJ mapping, PIX key integration"],
        ["South African Reserve Bank", "Africa", "SARB entity registry, BankservAfrica integration"],
    ]

    cb_table = Table(cb_data, colWidths=[1.8*inch, 1.3*inch, 2.9*inch])
    cb_table.setStyle(create_table_style())
    story.append(cb_table)

    # ==================== SECTION 10: VALIDATION ====================
    story.append(PageBreak())
    story.append(Paragraph("10. VALIDATION &amp; CHECKSUM", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID enforces five validation rules that guarantee identifier integrity without "
        "requiring a database lookup. These rules are applied in strict mode across all "
        "KoreNet modules, meaning any KoreID that fails validation is immediately rejected.",
        styles['KoreBody']
    ))

    validation_data = [
        ["Rule", "Description", "Failure Action"],
        ["Format Validation", "Verify 34-char format with correct segment delimiters", "Reject with INVALID_FORMAT"],
        ["Checksum Validation", "XOR checksum in S3 matches computed value from other segments", "Reject with CHECKSUM_MISMATCH"],
        ["Uniqueness Validation", "KoreID does not already exist in the GUID registry", "Reject with DUPLICATE_ID"],
        ["Parent Validation", "Parent KoreID in S2 references a valid existing entity", "Reject with INVALID_PARENT"],
        ["Sequence Validation", "Sequence counter in S6 is monotonically increasing", "Reject with SEQUENCE_GAP"],
    ]

    validation_table = Table(validation_data, colWidths=[1.3*inch, 2.7*inch, 2*inch])
    validation_table.setStyle(create_purple_table_style())
    story.append(validation_table)

    # ==================== SECTION 11: SECURITY ====================
    story.append(PageBreak())
    story.append(Paragraph("11. SECURITY ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID employs military-grade security measures to protect identity integrity. "
        "The centralized generation mode ensures all KoreIDs are created by the authoritative "
        "KoreID service, preventing forgery. All KoreID operations are encrypted in transit "
        "(mTLS) and at rest (AES-256), with HSM-backed signing for critical operations.",
        styles['KoreBody']
    ))

    security_data = [
        ["Security Measure", "Implementation"],
        ["Generation Mode", "CENTRALIZED (single authoritative service)"],
        ["Transport Security", "mTLS with gRPC (port 50051) and HTTPS"],
        ["Encryption at Rest", "AES-256 with Azure Key Vault managed keys"],
        ["HSM Protection", "Azure Dedicated HSM (FIPS 140-3 Level 3)"],
        ["LICK Authentication", "HMAC-SHA256 signature on all KoreID API calls"],
        ["Audit Trail", "Immutable logging with blockchain anchoring (2,555-day retention)"],
        ["Anti-Tampering", "XOR checksum prevents identifier modification"],
        ["Rate Limiting", "Per-client generation limits to prevent enumeration"],
    ]

    security_table = Table(security_data, colWidths=[2*inch, 4*inch])
    security_table.setStyle(create_table_style())
    story.append(security_table)

    # ==================== SECTION 12: DATABASE ====================
    story.append(PageBreak())
    story.append(Paragraph("12. DATABASE &amp; PERSISTENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID maintains its state across six core database tables in PostgreSQL, with "
        "Redis caching for high-frequency lookups and RabbitMQ for cross-module event "
        "distribution. The GUID registry provides UUIDv4 mappings for full traceability "
        "across external systems.",
        styles['KoreBody']
    ))

    db_data = [
        ["Table", "Description", "Key Columns"],
        ["kore_id_type", "Entity type definitions", "type_code, type_name, validation_rules"],
        ["kore_treasury", "Treasury identifiers", "treasury_id, treasury_name, jurisdiction"],
        ["kore_network", "Network configurations", "network_id, network_name, endpoints"],
        ["kore_network_current", "Current network state", "network_id, current_block, sync_status"],
        ["kore_currency", "ISO currency codes", "currency_code, currency_name, decimal_places"],
        ["kore_sequence", "Sequence counters", "entity_type, current_seq, last_generated"],
        ["kore_guid_registry", "UUIDv4 mappings for traceability", "kore_id, uuid_v4, created_at"],
    ]

    db_table = Table(db_data, colWidths=[1.5*inch, 2*inch, 2.5*inch])
    db_table.setStyle(create_table_style())
    story.append(db_table)

    # ==================== SECTION 13: API REFERENCE ====================
    story.append(PageBreak())
    story.append(Paragraph("13. API REFERENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID exposes REST and gRPC APIs for identifier generation, validation, lookup, "
        "and compliance integration. All endpoints require LICK authentication.",
        styles['KoreBody']
    ))

    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/KoreId/generate", "GET", "Generate a new KoreID with optional type, entity, and verification level"],
        ["/api/KoreId/validate/{id}", "GET", "Validate a KoreID against all 5 rules"],
        ["/api/KoreId/lookup/{id}", "GET", "Look up entity details by KoreID"],
        ["/api/KoreId/compliance/{id}", "GET", "Get compliance status for a KoreID"],
        ["/api/KoreId/biometric/{id}", "POST", "Submit biometric data for KoreID verification"],
        ["/api/KoreId/link/{id}", "POST", "Link KoreID to external identifier (BVN, CPF, etc.)"],
        ["/api/KoreId/audit/{id}", "GET", "Retrieve full audit trail for a KoreID"],
        ["/api/KoreId/batch/generate", "POST", "Batch generate multiple KoreIDs"],
    ]

    api_table = Table(api_data, colWidths=[2.2*inch, 0.8*inch, 3*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # ==================== SECTION 14: DEPLOYMENT ====================
    story.append(PageBreak())
    story.append(Paragraph("14. DEPLOYMENT &amp; INFRASTRUCTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    deploy_data = [
        ["Specification", "Value"],
        ["Kubernetes Cluster", "akskoreneet (Azure AKS)"],
        ["Namespace", "koreid"],
        ["Replicas", "5\u201320 (auto-scaling on CPU 70% / Memory 80%)"],
        ["Image", "korenetsacr.azurecr.io/koreid:77.7.7"],
        ["HTTP Port", "8080"],
        ["gRPC Port", "50051"],
        ["Metrics Port", "9090 (Prometheus)"],
        ["DNS", "koreid.korenet.cloud"],
        ["Database", "PostgreSQL (koreid database, dedicated credentials)"],
        ["Cache", "Redis (redis-master.korenet:6379)"],
        ["Message Bus", "RabbitMQ (rabbitmq.korenet:5672)"],
        ["Key Vault", "wildcardcloudcert.vault.azure.net"],
        ["TLS", "korenetcloud certificate (cert-manager)"],
        ["Generation Mode", "CENTRALIZED"],
        ["Format Version", "3.0"],
        ["Strict Validation", "Enabled"],
    ]

    deploy_table = Table(deploy_data, colWidths=[2*inch, 4*inch])
    deploy_table.setStyle(create_table_style())
    story.append(deploy_table)

    # ==================== SECTION 15: CONCLUSION ====================
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreID is the foundational identity layer that makes the entire KoreNet ecosystem "
        "possible. By assigning a unique, semantically rich, cryptographically verifiable "
        "identifier to every entity, transaction, and asset, KoreID eliminates the identity "
        "fragmentation that plagues legacy financial systems.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "With 15 entity types, 5 validation rules, multi-modal biometric integration, "
        "7 central bank system connections, and 7 global AML/KYC API integrations, KoreID "
        "provides complete identity coverage for the most demanding institutional and "
        "regulatory requirements. Every KoreID is traceable, auditable, and compliant "
        "from the moment of creation through the entire lifecycle of the entity it represents.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "In a world where identity is the key to trust, KoreID is the key to the financial "
        "universe.",
        styles['KoreBody']
    ))

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph(
        '"One identity. Every entity. Full traceability. Zero ambiguity."',
        styles['Quote']
    ))

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("https://koreid.korenet.cloud", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    doc.build(story)
    print(f"KoreID whitepaper generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_koreid_whitepaper()
