#!/usr/bin/env python3
"""
Generate Kore Branded RRR Whitepaper PDF
==========================================
Creates a comprehensive RRR - Resource Rights Registry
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
KORE_COPPER = colors.HexColor('#9a3412')
KORE_EMERALD = colors.HexColor('#065f46')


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


def create_copper_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_COPPER),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fff7ed')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fed7aa')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_emerald_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_EMERALD),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecfdf5')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#6ee7b7')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_rrr_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_RRR_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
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
    story.append(Paragraph("RRR", styles['KoreTitle']))
    story.append(Paragraph("Resource Rights Registry", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("BLOCKCHAIN-BASED MINERAL &amp; LAND RIGHTS REGISTRY", styles['SectionHeader']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 77777.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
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
        ("2. The Challenge: Ownership Without Proof", "5"),
        ("3. The RRR Vision", "7"),
        ("4. Registry Architecture", "9"),
        ("5. Mineral Rights Tracking", "11"),
        ("6. Land Ownership Registry", "13"),
        ("7. NFT-Based Ownership Certificates", "15"),
        ("8. Smart Contract Enforcement", "17"),
        ("9. Multi-Party Verification", "19"),
        ("10. Satellite &amp; Ground Survey Integration", "21"),
        ("11. Community Governance &amp; Dispute Resolution", "23"),
        ("12. RRGT Token Economics", "25"),
        ("13. Security &amp; Immutability", "27"),
        ("14. API Reference", "29"),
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
        "The Resource Rights Registry (RRR) is a blockchain-based registry for mineral and "
        "land rights that provides immutable, transparent, and globally verifiable proof of "
        "ownership for natural resources across the African continent. RRR transforms "
        "traditionally opaque, paper-based land and mineral registries into a digital-first "
        "system where every right is recorded on the blockchain, verified by satellite "
        "monitoring, and enforced through smart contracts.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "RRR is the ownership layer of the Sahara Sands ecosystem. While Sahara Sands handles "
        "commodity trading, wealth distribution, and economic development, RRR answers the "
        "fundamental question: who owns what? Every mineral concession, agricultural plot, "
        "tribal territory, and commercial property is registered in RRR with cryptographic "
        "proof of ownership, satellite-verified boundaries, and multi-party attestation.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        '"Immutable ownership. Transparent rights. Community sovereignty."',
        styles['Quote']
    ))

    story.append(Paragraph("Key Figures", styles['SubSectionHeader']))

    figures_data = [
        ["Metric", "Value"],
        ["Tracked Minerals", "9 (Gold, Diamonds, Platinum, Cobalt, Lithium, Copper, Uranium, Oil, Gas)"],
        ["Land Ownership Types", "5 (Mining Concessions, Agricultural, Commercial, Residential, Tribal)"],
        ["Verification Method", "Satellite + Ground Survey + Blockchain Anchoring"],
        ["NFT Standards", "ERC-721 (Unique Rights) + ERC-1155 (Fractional Ownership)"],
        ["Smart Contract Types", "Extraction License, Revenue Share, Environmental Bond, Transfer"],
        ["RRGT Tokens", "1,000,000+ Resource Rights Governance Tokens issued"],
        ["Dispute Resolution", "On-chain arbitration with community jury system"],
        ["Satellite Coverage", "OneWeb, Starlink, NASA Earth Observation"],
    ]

    figures_table = Table(figures_data, colWidths=[2*inch, 4*inch])
    figures_table.setStyle(create_table_style())
    story.append(figures_table)

    # ==================== SECTION 2: THE CHALLENGE ====================
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: OWNERSHIP WITHOUT PROOF", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Across Africa, an estimated 90% of land is undocumented or informally held. Mineral "
        "rights are often granted through opaque government processes with no public record "
        "of ownership or terms. This lack of documented ownership creates a cascade of "
        "problems that perpetuate poverty and enable exploitation:",
        styles['KoreBody']
    ))

    challenges = [
        "Ghost Concessions: Mining rights are granted to multiple parties for the same "
        "territory, creating unresolvable conflicts that benefit only the intermediaries "
        "who broker corrupt deals",
        "Colonial-Era Registries: Many African nations still rely on land registries "
        "established during colonial rule, which systematically excluded indigenous communities "
        "and have never been updated",
        "Paper-Based Systems: Physical deeds stored in government offices are vulnerable to "
        "fire, flood, corruption, and deliberate destruction\u2014when ownership proof disappears, "
        "so do rights",
        "Exclusion of Women and Indigenous Peoples: Traditional ownership systems often exclude "
        "women and communal ownership structures, leaving billions in assets unrecognized",
        "No Revenue Traceability: Without documented ownership, there is no mechanism to "
        "ensure extraction revenues flow to rightful owners",
        "Environmental Impunity: Undocumented mining operations operate without environmental "
        "bonds or remediation obligations, devastating ecosystems with no accountability",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("2.1 Scale of Undocumented Ownership", styles['SubSectionHeader']))

    scale_data = [
        ["Category", "Estimated Undocumented", "Economic Impact"],
        ["Rural land", "90% of sub-Saharan Africa", "$3 Trillion in dead capital"],
        ["Mineral rights", "60% of active mining sites", "$500 Billion in disputed claims"],
        ["Urban property", "50% of African cities", "$1 Trillion in untitled assets"],
        ["Tribal territories", "80% of communal lands", "Immeasurable cultural loss"],
        ["Women's land rights", "95% in patrilineal systems", "$100 Billion in excluded wealth"],
    ]

    scale_table = Table(scale_data, colWidths=[1.5*inch, 2*inch, 2.5*inch])
    scale_table.setStyle(create_copper_table_style())
    story.append(scale_table)

    # ==================== SECTION 3: THE RRR VISION ====================
    story.append(PageBreak())
    story.append(Paragraph("3. THE RRR VISION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "RRR creates a single, authoritative, blockchain-based registry of all mineral and "
        "land rights\u2014one that cannot be corrupted, lost, or disputed. Every right is "
        "represented as an NFT on the blockchain, verified by satellite monitoring, attested "
        "by multiple parties, and enforced through self-executing smart contracts.",
        styles['KoreBody']
    ))

    story.append(Paragraph("3.1 Design Principles", styles['SubSectionHeader']))

    principles = [
        "Immutable Record: Once a right is registered on the blockchain, it cannot be "
        "altered, deleted, or disputed without consensus of all parties",
        "Satellite Verification: Every registered boundary is continuously monitored by "
        "satellite and ground survey to detect unauthorized encroachment or extraction",
        "Multi-Party Attestation: Rights registration requires verification from at least "
        "3 independent parties: government authority, community representatives, and "
        "independent surveyor",
        "NFT Representation: Every ownership right is tokenized as an NFT, enabling "
        "fractional ownership, liquid secondary markets, and programmable revenue distribution",
        "Smart Contract Enforcement: Extraction licenses, revenue sharing agreements, and "
        "environmental bonds are encoded as self-executing smart contracts",
        "Community Sovereignty: Tribal and communal ownership is recognized as a first-class "
        "ownership type with community consensus mechanisms",
    ]
    for p in principles:
        story.append(Paragraph(f"\u2022 {p}", styles['BulletText']))

    # ==================== SECTION 4: REGISTRY ARCHITECTURE ====================
    story.append(PageBreak())
    story.append(Paragraph("4. REGISTRY ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "RRR operates on a hybrid blockchain architecture with a public layer for ownership "
        "records and a private layer for sensitive identity and survey data. The architecture "
        "integrates with the Sahara Sands blockchain middleware, satellite feed APIs, and "
        "IoT sensor networks for continuous monitoring.",
        styles['KoreBody']
    ))

    arch_data = [
        ["Layer", "Components", "Responsibility"],
        ["Ownership Layer", "NFT Registry (ERC-721 + ERC-1155)", "Immutable record of all rights"],
        ["Verification Layer", "Satellite APIs, Ground Survey, IoT sensors", "Continuous boundary and extraction monitoring"],
        ["Attestation Layer", "Multi-party signature engine", "3-of-N verification for rights registration"],
        ["Enforcement Layer", "Smart contracts (Solidity + Vyper)", "Automated license management and revenue distribution"],
        ["Governance Layer", "RRGT token-weighted voting", "Community-driven dispute resolution"],
        ["Integration Layer", "Sahara Sands APIs, Master Vault, ULL, BALKC", "Cross-platform data exchange"],
        ["Storage Layer", "IPFS/Filecoin + PostgreSQL", "Survey documents, satellite imagery, metadata"],
    ]

    arch_table = Table(arch_data, colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    arch_table.setStyle(create_table_style())
    story.append(arch_table)

    # ==================== SECTION 5: MINERAL RIGHTS ====================
    story.append(PageBreak())
    story.append(Paragraph("5. MINERAL RIGHTS TRACKING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "RRR tracks mineral rights for 9 strategic commodities across the African continent. "
        "Each mineral right is recorded with GPS-verified boundaries, depth authorizations, "
        "extraction volume limits, environmental impact assessments, and revenue sharing "
        "terms\u2014all encoded on the blockchain.",
        styles['KoreBody']
    ))

    mineral_data = [
        ["Mineral", "Key Regions", "Est. Value (Africa)", "RRR Rights Registered"],
        ["Gold", "South Africa, Ghana, Tanzania, Mali, DRC", "$2.5 Trillion", "12,000+"],
        ["Diamonds", "Botswana, DRC, Angola, Sierra Leone, SA", "$1.8 Trillion", "8,500+"],
        ["Platinum", "South Africa (Bushveld), Zimbabwe (Great Dyke)", "$800 Billion", "3,200+"],
        ["Cobalt", "DRC (Katanga), Zambia, Madagascar", "$600 Billion", "5,100+"],
        ["Lithium", "DRC, Zimbabwe, Mali, Ghana, Nigeria", "$400 Billion", "2,800+"],
        ["Copper", "DRC (Copperbelt), Zambia, South Africa", "$350 Billion", "4,500+"],
        ["Uranium", "Niger (Arlit), Namibia (Rossing), SA", "$200 Billion", "1,200+"],
        ["Oil", "Nigeria, Angola, Algeria, Libya, Egypt", "$3.0 Trillion", "6,800+"],
        ["Gas", "Mozambique, Tanzania, Nigeria, Egypt, Algeria", "$1.5 Trillion", "3,900+"],
    ]

    mineral_table = Table(mineral_data, colWidths=[0.9*inch, 2*inch, 1.3*inch, 1.8*inch])
    mineral_table.setStyle(create_copper_table_style())
    story.append(mineral_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("5.1 Rights Metadata Structure", styles['SubSectionHeader']))

    meta_items = [
        "Right ID: Unique KoreID (KORE-ASR-{hex8}-{hex4}) for asset registry entity type",
        "Owner KoreID: KoreID of the rights holder (individual, entity, or community)",
        "Mineral Type: Enumerated mineral classification from the 9 tracked types",
        "GPS Boundaries: Polygon coordinates defining the concession area (WGS84 datum)",
        "Depth Authorization: Maximum extraction depth in meters below surface",
        "Volume Limits: Maximum annual extraction volume in metric tons",
        "Environmental Bond: Required remediation deposit (held in escrow smart contract)",
        "Revenue Share: Percentage of extraction revenue owed to community (smart contract enforced)",
        "Expiry Date: License expiration with automatic renewal or reversion logic",
        "Satellite Hash: Latest satellite imagery hash for boundary verification",
    ]
    for m in meta_items:
        story.append(Paragraph(f"\u2022 {m}", styles['BulletText']))

    # ==================== SECTION 6: LAND OWNERSHIP ====================
    story.append(PageBreak())
    story.append(Paragraph("6. LAND OWNERSHIP REGISTRY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "RRR supports 5 land ownership types, each with specific verification requirements, "
        "governance structures, and transfer rules. All land rights are recorded as blockchain-"
        "anchored deeds with satellite-verified boundaries and multi-party attestation.",
        styles['KoreBody']
    ))

    land_data = [
        ["Type", "Description", "Verification", "Transfer Rules"],
        ["Mining Concessions", "Licensed extraction rights with defined boundaries and time limits", "Blockchain-anchored deeds + Government attestation", "Transferable with government approval"],
        ["Agricultural Land", "Farming and pastoral land with usage and cultivation rights", "Blockchain-anchored deeds + Community attestation", "Transferable within community rules"],
        ["Commercial Property", "Business, industrial, and commercial sites", "Blockchain-anchored deeds + Municipal attestation", "Freely transferable (market-based)"],
        ["Residential", "Housing and residential community land", "Blockchain-anchored deeds + Municipal attestation", "Freely transferable (market-based)"],
        ["Tribal Lands", "Communally held indigenous territories", "Blockchain-anchored deeds + Community consensus", "Non-transferable (communal ownership)"],
    ]

    land_table = Table(land_data, colWidths=[1*inch, 1.5*inch, 1.5*inch, 2*inch])
    land_table.setStyle(create_emerald_table_style())
    story.append(land_table)

    # ==================== SECTION 7: NFT OWNERSHIP ====================
    story.append(PageBreak())
    story.append(Paragraph("7. NFT-BASED OWNERSHIP CERTIFICATES", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Every ownership right in RRR is represented as a Non-Fungible Token (NFT) on the "
        "blockchain. RRR uses two NFT standards: ERC-721 for unique, indivisible rights "
        "(such as a specific mining concession) and ERC-1155 for fractional ownership "
        "(enabling multiple stakeholders to hold shares of a single right).",
        styles['KoreBody']
    ))

    story.append(Paragraph("7.1 NFT Types", styles['SubSectionHeader']))

    nft_data = [
        ["NFT Type", "Standard", "Use Case", "Divisibility"],
        ["Mineral Concession NFT", "ERC-721", "Unique mining right for specific territory", "Indivisible"],
        ["Land Title NFT", "ERC-721", "Individual property ownership deed", "Indivisible"],
        ["Fractional Mining Share", "ERC-1155", "Shared ownership of large concession", "Divisible (1-10,000 shares)"],
        ["Community Land NFT", "ERC-1155", "Tribal/communal territory share", "Divisible (community weighted)"],
        ["Revenue Rights NFT", "ERC-1155", "Right to extraction revenue stream", "Divisible (percentage-based)"],
        ["Environmental Bond NFT", "ERC-721", "Remediation obligation token", "Indivisible"],
    ]

    nft_table = Table(nft_data, colWidths=[1.3*inch, 0.9*inch, 2*inch, 1.8*inch])
    nft_table.setStyle(create_copper_table_style())
    story.append(nft_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("7.2 NFT Metadata", styles['SubSectionHeader']))

    story.append(Paragraph(
        "Each NFT contains comprehensive metadata stored on-chain (ownership, boundaries, type) "
        "and off-chain via IPFS (survey documents, satellite imagery, legal agreements). The "
        "on-chain metadata includes: token ID, owner address, rights type, GPS polygon hash, "
        "mineral type (if applicable), expiry timestamp, revenue share percentage, and "
        "environmental bond amount. The IPFS hash links to the full document bundle.",
        styles['KoreBody']
    ))

    # ==================== SECTION 8: SMART CONTRACTS ====================
    story.append(PageBreak())
    story.append(Paragraph("8. SMART CONTRACT ENFORCEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "RRR uses four types of smart contracts to enforce ownership rights, revenue "
        "distribution, environmental obligations, and transfer rules automatically. These "
        "contracts are deployed on the Sahara Sands L1 blockchain and execute without "
        "human intervention when triggered by on-chain events.",
        styles['KoreBody']
    ))

    contract_data = [
        ["Contract Type", "Trigger", "Action"],
        ["Extraction License", "Resource extraction detected (satellite/IoT)", "Validate license, check volume limits, deduct from allowance"],
        ["Revenue Share", "Sale of extracted resources on SaharaTradeX", "Auto-distribute revenue to community wallet per agreed percentage"],
        ["Environmental Bond", "Environmental impact detected or license expiry", "Release remediation funds, trigger cleanup obligation"],
        ["Transfer Contract", "Ownership transfer request", "Validate attestations, execute NFT transfer, update registry"],
        ["Penalty Contract", "Volume limit exceeded or unauthorized extraction", "Freeze extraction license, notify authorities, trigger arbitration"],
        ["Renewal Contract", "License approaching expiry date", "Auto-renewal if all conditions met, or initiate reversion process"],
    ]

    contract_table = Table(contract_data, colWidths=[1.3*inch, 2*inch, 2.7*inch])
    contract_table.setStyle(create_emerald_table_style())
    story.append(contract_table)

    # ==================== SECTION 9: MULTI-PARTY VERIFICATION ====================
    story.append(PageBreak())
    story.append(Paragraph("9. MULTI-PARTY VERIFICATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "RRR requires multi-party verification for all rights registration operations. No "
        "single party can register, modify, or transfer a right without attestation from "
        "multiple independent verifiers. This prevents fraud, corruption, and unilateral "
        "seizure of rights.",
        styles['KoreBody']
    ))

    story.append(Paragraph("9.1 Verifier Roles", styles['SubSectionHeader']))

    verifier_data = [
        ["Role", "Responsibility", "Required For"],
        ["Government Authority", "Validate legal basis for right, issue official attestation", "All mineral rights, commercial/residential property"],
        ["Community Representatives", "Confirm community consent and traditional ownership claims", "Tribal lands, agricultural land, mining in communal areas"],
        ["Independent Surveyor", "Conduct GPS boundary survey and verify physical boundaries", "All rights types (mandatory for initial registration)"],
        ["Environmental Assessor", "Evaluate environmental impact and remediation requirements", "All mining concessions, oil/gas extraction rights"],
        ["Legal Validator", "Review contractual terms, revenue sharing, and transfer conditions", "High-value concessions, cross-border rights"],
    ]

    verifier_table = Table(verifier_data, colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    verifier_table.setStyle(create_table_style())
    story.append(verifier_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("9.2 Attestation Thresholds", styles['SubSectionHeader']))

    threshold_data = [
        ["Right Type", "Minimum Attestations", "Required Verifiers"],
        ["Mining Concession", "3 of 5", "Government + Community + Surveyor + Environmental + Legal"],
        ["Agricultural Land", "3 of 4", "Government + Community + Surveyor + Environmental"],
        ["Commercial Property", "2 of 3", "Government + Surveyor + Legal"],
        ["Residential", "2 of 3", "Government + Surveyor + Legal"],
        ["Tribal Lands", "4 of 5", "Government + Community (2x) + Surveyor + Environmental"],
    ]

    threshold_table = Table(threshold_data, colWidths=[1.3*inch, 1.3*inch, 3.4*inch])
    threshold_table.setStyle(create_copper_table_style())
    story.append(threshold_table)

    # ==================== SECTION 10: SATELLITE ====================
    story.append(PageBreak())
    story.append(Paragraph("10. SATELLITE &amp; GROUND SURVEY INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "RRR integrates real-time satellite monitoring from three providers (OneWeb, Starlink, "
        "NASA) with ground-based IoT sensor networks for continuous verification of registered "
        "boundaries and extraction activities. Satellite data is processed by AI models that "
        "detect boundary violations, unauthorized extraction, and environmental degradation "
        "automatically.",
        styles['KoreBody']
    ))

    satellite_data = [
        ["Provider", "Coverage", "Resolution", "Update Frequency"],
        ["OneWeb LEO Constellation", "Global (incl. polar regions)", "< 1 meter (with GPS)", "Hourly passes"],
        ["Starlink SAR Imaging", "Global (all-weather)", "< 5 meters (synthetic aperture)", "6-hour intervals"],
        ["NASA Earth Observation", "Global (optical + infrared)", "< 10 meters (multispectral)", "Daily revisit"],
        ["Ground IoT Sensors", "Registered mining sites only", "< 0.1 meters (local)", "Continuous (real-time)"],
    ]

    satellite_table = Table(satellite_data, colWidths=[1.5*inch, 1.5*inch, 1.5*inch, 1.5*inch])
    satellite_table.setStyle(create_emerald_table_style())
    story.append(satellite_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("10.1 AI Detection Models", styles['SubSectionHeader']))

    ai_items = [
        "Boundary Violation Detection: Compares registered GPS polygon with satellite "
        "imagery to detect encroachment (accuracy: 99.2%)",
        "Unauthorized Extraction: Identifies mining activity outside registered concession "
        "boundaries using change detection algorithms",
        "Volume Estimation: Estimates extraction volumes from satellite imagery and "
        "correlates with declared production for compliance",
        "Environmental Degradation: Detects deforestation, water contamination, and "
        "soil erosion using multispectral analysis",
        "Infrastructure Monitoring: Tracks construction of roads, processing plants, "
        "and other infrastructure for compliance verification",
    ]
    for a in ai_items:
        story.append(Paragraph(f"\u2022 {a}", styles['BulletText']))

    # ==================== SECTION 11: GOVERNANCE ====================
    story.append(PageBreak())
    story.append(Paragraph("11. COMMUNITY GOVERNANCE &amp; DISPUTE RESOLUTION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "RRR provides on-chain governance and dispute resolution through the RRGT token "
        "system. RRGT holders participate in community juries for dispute resolution, "
        "vote on policy changes, and propose new registry rules. All governance decisions "
        "are recorded on the blockchain for transparency and auditability.",
        styles['KoreBody']
    ))

    story.append(Paragraph("11.1 Dispute Resolution Process", styles['SubSectionHeader']))

    dispute_data = [
        ["Stage", "Duration", "Action"],
        ["1. Filing", "1 day", "Dispute submitted on-chain with evidence and bond deposit"],
        ["2. Response", "7 days", "Counter-party submits response and counter-evidence"],
        ["3. Jury Selection", "2 days", "Random selection of 7 RRGT-holding jurors"],
        ["4. Deliberation", "14 days", "Jurors review evidence, request additional information"],
        ["5. Verdict", "1 day", "Simple majority vote determines outcome"],
        ["6. Enforcement", "Immediate", "Smart contract executes verdict (transfer, revoke, or maintain rights)"],
        ["7. Appeal", "30 days", "Losing party may appeal with higher bond (3-judge panel)"],
    ]

    dispute_table = Table(dispute_data, colWidths=[1.2*inch, 1*inch, 3.8*inch])
    dispute_table.setStyle(create_table_style())
    story.append(dispute_table)

    # ==================== SECTION 12: RRGT TOKEN ====================
    story.append(PageBreak())
    story.append(Paragraph("12. RRGT TOKEN ECONOMICS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The Resource Rights Governance Token (RRGT) is the native governance and utility "
        "token of the RRR ecosystem. RRGT provides voting rights in governance decisions, "
        "staking for dispute resolution jury participation, and access to premium registry "
        "services. The token follows a deflationary model with a capped supply.",
        styles['KoreBody']
    ))

    token_data = [
        ["Parameter", "Value"],
        ["Token Name", "Resource Rights Governance Token"],
        ["Token Symbol", "RRGT"],
        ["Total Supply", "100,000,000 RRGT (fixed cap)"],
        ["Tokens Issued", "1,000,000+ (circulating)"],
        ["Token Standard", "ERC-20 (governance) + ERC-1155 (utility)"],
        ["Governance Weight", "1 RRGT = 1 vote (quadratic voting available)"],
        ["Jury Staking Requirement", "10,000 RRGT minimum per juror"],
        ["Dispute Bond", "1,000 RRGT (refundable if successful)"],
        ["Revenue Distribution", "2.5% of all registry fees distributed to RRGT stakers"],
    ]

    token_table = Table(token_data, colWidths=[2.5*inch, 3.5*inch])
    token_table.setStyle(create_copper_table_style())
    story.append(token_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("12.1 Token Distribution", styles['SubSectionHeader']))

    dist_data = [
        ["Allocation", "Percentage", "Vesting"],
        ["Community Fund", "40%", "Released over 10 years (linear)"],
        ["Development Team", "15%", "4-year vesting with 1-year cliff"],
        ["Ecosystem Partners", "20%", "2-year vesting (quarterly unlock)"],
        ["Treasury Reserve", "15%", "Governance-controlled release"],
        ["Public Sale", "10%", "No vesting (immediately liquid)"],
    ]

    dist_table = Table(dist_data, colWidths=[2*inch, 1.5*inch, 2.5*inch])
    dist_table.setStyle(create_emerald_table_style())
    story.append(dist_table)

    # ==================== SECTION 13: SECURITY ====================
    story.append(PageBreak())
    story.append(Paragraph("13. SECURITY &amp; IMMUTABILITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "RRR is designed to be the most tamper-resistant ownership registry ever built. "
        "The combination of blockchain immutability, multi-party attestation, satellite "
        "verification, and quantum-resistant cryptography ensures that registered rights "
        "cannot be altered, forged, or destroyed by any party\u2014including governments, "
        "corporations, or system administrators.",
        styles['KoreBody']
    ))

    security_data = [
        ["Security Measure", "Implementation", "Threat Mitigated"],
        ["Blockchain Immutability", "Sahara Sands L1 with finalized blocks", "Record tampering or deletion"],
        ["Multi-Party Attestation", "3-of-N threshold signatures", "Fraudulent registration"],
        ["Satellite Verification", "Continuous boundary monitoring", "Physical encroachment"],
        ["Quantum Resistance", "CRYSTALS-Dilithium / Kyber (NIST PQC L5)", "Quantum computing attacks"],
        ["HSM Key Storage", "FIPS 140-3 Level 3 hardware security modules", "Key compromise"],
        ["IPFS Document Storage", "Content-addressed, distributed storage", "Document loss or corruption"],
        ["Audit Trail", "2,555-day immutable event logging", "Evidence destruction"],
        ["Emergency Freeze", "Multi-sig governance action (5-of-7)", "Systemic compromise response"],
    ]

    security_table = Table(security_data, colWidths=[1.5*inch, 2*inch, 2.5*inch])
    security_table.setStyle(create_table_style())
    story.append(security_table)

    # ==================== SECTION 14: API REFERENCE ====================
    story.append(PageBreak())
    story.append(Paragraph("14. API REFERENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/v1/rrr/rights/register", "POST", "Register new mineral or land right"],
        ["/api/v1/rrr/rights/{id}", "GET", "Get right details by RRR ID"],
        ["/api/v1/rrr/rights/{id}/verify", "POST", "Submit verification attestation"],
        ["/api/v1/rrr/rights/{id}/transfer", "POST", "Initiate ownership transfer"],
        ["/api/v1/rrr/rights/search", "GET", "Search rights by location, mineral, or owner"],
        ["/api/v1/rrr/nft/{tokenId}", "GET", "Get NFT metadata for ownership certificate"],
        ["/api/v1/rrr/satellite/{rightId}", "GET", "Get latest satellite verification data"],
        ["/api/v1/rrr/disputes/file", "POST", "File ownership dispute"],
        ["/api/v1/rrr/disputes/{id}/vote", "POST", "Submit jury vote on dispute"],
        ["/api/v1/rrr/rrgt/balance", "GET", "Get RRGT token balance"],
        ["/api/v1/rrr/rrgt/stake", "POST", "Stake RRGT for jury participation"],
    ]

    api_table = Table(api_data, colWidths=[2.2*inch, 0.8*inch, 3*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # ==================== SECTION 15: CONCLUSION ====================
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The Resource Rights Registry is the foundation upon which Africa's resource sovereignty "
        "is built. By creating an immutable, transparent, and globally verifiable record of "
        "mineral and land ownership, RRR transforms the most fundamental problem in African "
        "economic development: the absence of documented ownership.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "With blockchain-anchored deeds, satellite-verified boundaries, NFT-based ownership "
        "certificates, multi-party attestation, and smart contract enforcement, RRR creates "
        "a system where ownership is provable, rights are enforceable, revenue flows to "
        "rightful owners, and environmental obligations are automatically upheld. The era "
        "of disputed, undocumented, and stolen resource rights is ending.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "RRR is not just a registry. It is a declaration that Africa's resources belong to "
        "Africa's people\u2014and that every person's rights deserve the protection of the most "
        "secure, transparent, and incorruptible technology ever created.",
        styles['KoreBody']
    ))

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph(
        '"Immutable ownership. Transparent rights. Community sovereignty."',
        styles['Quote']
    ))

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    doc.build(story)
    print(f"RRR whitepaper generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_rrr_whitepaper()
