#!/usr/bin/env python3
"""
Generate Kore Branded Sahara Sands Whitepaper PDF
===================================================
Creates a comprehensive Sahara Sands - Resource Repatriation & African
Development Platform whitepaper with Kore Collective branding.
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
KORE_SAND = colors.HexColor('#92400e')
KORE_EARTH = colors.HexColor('#78350f')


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


def create_sand_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_SAND),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fffbeb')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fde68a')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_earth_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_EARTH),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fef3c7')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#f59e0b')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_sahara_sands_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_SAHARA_SANDS_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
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
    story.append(Paragraph("Sahara Sands", styles['KoreTitle']))
    story.append(Paragraph("Resource Repatriation &amp; African Development Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("AFRICA'S RESOURCES FOR AFRICA'S PEOPLE", styles['SectionHeader']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 77777.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Paragraph("https://sahara.korenet.cloud", styles['KoreBody']))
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
        ("2. The Challenge: Africa's Resource Paradox", "5"),
        ("3. The Sahara Sands Vision", "7"),
        ("4. Platform Architecture", "9"),
        ("5. Resource Rights Registry (RRR) Integration", "11"),
        ("6. Afri-Commodity Trading Nexus", "13"),
        ("7. SaharaTradeX: Tokenized Resource Trading", "15"),
        ("8. Africa Economic Dashboard", "17"),
        ("9. Universal Basic Wealth (UBW) Engine", "19"),
        ("10. Cross-Border Trade &amp; AfCFTA Integration", "21"),
        ("11. Blockchain &amp; DeFi Infrastructure", "23"),
        ("12. Satellite Monitoring &amp; IoT Integration", "25"),
        ("13. Governance &amp; GIRC Framework", "27"),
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
        "Sahara Sands is the resource repatriation and African development platform within "
        "the KoreNet ecosystem. It provides a comprehensive framework for tracking, trading, "
        "and repatriating Africa's natural resources\u2014from gold and diamonds to lithium and "
        "cobalt\u2014ensuring that the wealth generated from African soil benefits African communities "
        "directly through blockchain-verified, transparent, and accountable systems.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "The platform integrates six subsystems: SaharaTradeX for tokenized resource trading, "
        "the Resource Rights Registry (RRR) for mineral and land rights tracking, the "
        "Afri-Commodity Trading Nexus for commodity exchange, the Universal Basic Wealth (UBW) "
        "Engine for wealth distribution, the Africa Economic Dashboard for real-time continental "
        "metrics, and the GIRC governance framework for transparent, community-driven "
        "resource management.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        '"Africa\'s resources. Africa\'s wealth. Africa\'s future."',
        styles['Quote']
    ))

    story.append(Paragraph("Key Figures", styles['SubSectionHeader']))

    figures_data = [
        ["Metric", "Value"],
        ["Tracked Commodities", "9 (Gold, Diamonds, Platinum, Cobalt, Lithium, Copper, Uranium, Oil, Gas)"],
        ["Land Ownership Types", "5 (Mining Concessions, Agricultural, Commercial, Residential, Tribal)"],
        ["Integrated Subsystems", "6 (SaharaTradeX, RRR, Afri-Commodity, UBW, Dashboard, GIRC)"],
        ["Payment Rails", "Fiat (SWIFT, SEPA, FedWire, ACH) + Crypto (BTC, ETH, SOL, USDT, RRR)"],
        ["Satellite Feed APIs", "OneWeb, Starlink, NASA"],
        ["AfCFTA Integration", "54 African Union member states"],
        ["Resource Verification", "Satellite + Ground Survey + Blockchain Anchoring"],
        ["Dashboard URL", "https://sahara.korenet.cloud"],
    ]

    figures_table = Table(figures_data, colWidths=[2*inch, 4*inch])
    figures_table.setStyle(create_table_style())
    story.append(figures_table)

    # ==================== SECTION 2: THE CHALLENGE ====================
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: AFRICA'S RESOURCE PARADOX", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Africa holds approximately 30% of the world's known mineral reserves, including 40% "
        "of its gold, 60% of its cobalt, 90% of its platinum group metals, and vast reserves "
        "of diamonds, lithium, copper, uranium, oil, and gas. Yet the continent remains the "
        "poorest on Earth, with over 490 million people living below the poverty line. This "
        "paradox\u2014resource wealth amid human poverty\u2014is the defining challenge of African "
        "development.",
        styles['KoreBody']
    ))

    challenges = [
        "Resource Extraction without Returns: Multinational corporations extract trillions in "
        "mineral wealth while host communities receive pennies per dollar of value created",
        "Opaque Ownership: Land and mineral rights are often undocumented, disputed, or held "
        "in colonial-era registries that exclude indigenous communities",
        "Transfer Pricing Abuse: Commodity traders use complex corporate structures to shift "
        "profits offshore, depriving African nations of tax revenue",
        "Environmental Devastation: Unmonitored extraction causes deforestation, water "
        "contamination, and soil degradation with no remediation accountability",
        "Fragmented Markets: African commodity markets are disconnected from each other, "
        "preventing intra-African trade and perpetuating dependence on external markets",
        "Exclusion of Communities: Indigenous and local communities have no voice in resource "
        "management decisions that affect their land and livelihoods",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("2.1 The Scale of the Problem", styles['SubSectionHeader']))

    scale_data = [
        ["Resource", "Africa's Global Share", "Revenue Retained in Africa"],
        ["Gold", "40% of global reserves", "< 15% of extraction value"],
        ["Diamonds", "65% of global production", "< 20% of retail value"],
        ["Platinum", "90% of global reserves", "< 25% of refining value"],
        ["Cobalt", "60% of global production", "< 10% of battery value chain"],
        ["Lithium", "Growing reserves (DRC, Zimbabwe)", "< 5% of EV value chain"],
        ["Oil &amp; Gas", "12% of global production", "< 30% of export revenue retained"],
    ]

    scale_table = Table(scale_data, colWidths=[1.5*inch, 2*inch, 2.5*inch])
    scale_table.setStyle(create_sand_table_style())
    story.append(scale_table)

    # ==================== SECTION 3: THE VISION ====================
    story.append(PageBreak())
    story.append(Paragraph("3. THE SAHARA SANDS VISION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Sahara Sands transforms Africa's relationship with its natural resources by creating "
        "a transparent, blockchain-verified platform where every ounce of gold, every carat "
        "of diamonds, and every ton of cobalt is tracked from extraction to sale\u2014with the "
        "economic benefits flowing directly to African communities through smart contracts "
        "and the Universal Basic Wealth distribution engine.",
        styles['KoreBody']
    ))

    story.append(Paragraph("3.1 Design Principles", styles['SubSectionHeader']))

    principles = [
        "Resource Sovereignty: African resources are managed by African communities through "
        "blockchain-governed decision-making frameworks (GIRC)",
        "Full Traceability: Every resource unit is tracked from extraction to final sale "
        "using satellite monitoring, IoT sensors, and blockchain anchoring",
        "Direct Benefit: Smart contracts automatically distribute resource revenues to "
        "local communities, eliminating intermediary leakage",
        "Intra-African Trade: The Afri-Commodity Trading Nexus prioritizes trade between "
        "African nations, aligned with AfCFTA objectives",
        "Environmental Accountability: Satellite monitoring detects and reports environmental "
        "damage, with automatic penalties enforced via smart contracts",
        "Tokenized Ownership: Resource rights are represented as blockchain tokens (RRGT), "
        "enabling fractional ownership and liquid secondary markets",
    ]
    for p in principles:
        story.append(Paragraph(f"\u2022 {p}", styles['BulletText']))

    # ==================== SECTION 4: PLATFORM ARCHITECTURE ====================
    story.append(PageBreak())
    story.append(Paragraph("4. PLATFORM ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Sahara Sands follows the 6-layer architecture of the Sahara Sands System Framework, "
        "spanning from the user interface through application services, blockchain middleware, "
        "finance integration, data storage, and infrastructure.",
        styles['KoreBody']
    ))

    layers_data = [
        ["Layer", "Components", "Responsibility"],
        ["1. User Layer", "Wallets, Banking UI, KYC Portals, CBDC/RRR Wallets", "User interaction and onboarding"],
        ["2. Application Layer", "Cross-Border Payment Engine, Token Swap, Escrow Smart Contracts, Resource Marketplace, Geo-Fenced Legal Validation, SniffSniff AI", "Core business logic and services"],
        ["3. Blockchain Layer", "Sahara Sands Hybrid Blockchain (L1 Public + L2 Private), Interop (Cosmos, Polkadot, LayerZero), Smart Contract Enforcement, Oracle Layer", "Distributed ledger and consensus"],
        ["4. Finance Layer", "Fiat Rails (SWIFT, SEPA, FedWire, ACH), Crypto Rails (BTC, ETH, SOL, USDT, RRR), FX Engine, On/Off Ramp (Ramp, Transak, MoonPay)", "Payment processing and settlement"],
        ["5. Data Layer", "IPFS/Filecoin, PostgreSQL, Encrypted Asset Registry (Token Claims, Geo Tags, CVI Scores)", "Persistent storage and indexing"],
        ["6. Infrastructure", "Validator Nodes, Guardian Nodes, AI Node Clusters, IoT Networks, Satellite APIs (OneWeb, Starlink, NASA), Kubernetes", "Compute, networking, monitoring"],
    ]

    layers_table = Table(layers_data, colWidths=[1.2*inch, 2.3*inch, 2.5*inch])
    layers_table.setStyle(create_table_style())
    story.append(layers_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("4.1 Integrated Subsystems", styles['SubSectionHeader']))

    subsystems_data = [
        ["Subsystem", "Function", "Status"],
        ["SaharaTradeX", "Tokenized resource trading with cross-border payments", "Active"],
        ["RRR (Resource Rights Registry)", "Blockchain-based mineral and land rights tracking", "Active"],
        ["Afri-Commodity Trading Nexus", "Continental commodity exchange and price discovery", "Active"],
        ["UBW (Universal Basic Wealth)", "Wealth distribution engine with DeFi pools", "Active"],
        ["Africa Economic Dashboard", "Real-time continental economic metrics", "Active"],
        ["GIRC Governance", "Community-driven resource management framework", "Active"],
    ]

    subsystems_table = Table(subsystems_data, colWidths=[1.8*inch, 2.7*inch, 1.5*inch])
    subsystems_table.setStyle(create_sand_table_style())
    story.append(subsystems_table)

    # ==================== SECTION 5: RRR INTEGRATION ====================
    story.append(PageBreak())
    story.append(Paragraph("5. RESOURCE RIGHTS REGISTRY (RRR) INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The Resource Rights Registry (RRR) is a blockchain-based registry for mineral and "
        "land rights that forms the ownership backbone of the Sahara Sands platform. Every "
        "mining concession, agricultural plot, and commercial property on the platform is "
        "recorded in the RRR with satellite-verified boundaries and blockchain-anchored deeds.",
        styles['KoreBody']
    ))

    story.append(Paragraph("5.1 Tracked Mineral Rights", styles['SubSectionHeader']))

    mineral_data = [
        ["Mineral", "Verification Method", "Key Producing Countries"],
        ["Gold", "Satellite + Ground Survey", "South Africa, Ghana, Tanzania, Mali"],
        ["Diamonds", "Satellite + Ground Survey", "Botswana, DRC, Angola, Sierra Leone"],
        ["Platinum", "Satellite + Ground Survey", "South Africa, Zimbabwe"],
        ["Cobalt", "Satellite + Ground Survey", "DRC, Zambia, Madagascar"],
        ["Lithium", "Satellite + Ground Survey", "DRC, Zimbabwe, Mali, Ghana"],
        ["Copper", "Satellite + Ground Survey", "DRC, Zambia, South Africa"],
        ["Uranium", "Satellite + Ground Survey", "Niger, Namibia, South Africa"],
        ["Oil", "Satellite + Ground Survey", "Nigeria, Angola, Algeria, Libya"],
        ["Gas", "Satellite + Ground Survey", "Mozambique, Tanzania, Nigeria, Egypt"],
    ]

    mineral_table = Table(mineral_data, colWidths=[1.2*inch, 1.8*inch, 3*inch])
    mineral_table.setStyle(create_earth_table_style())
    story.append(mineral_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("5.2 Land Ownership Types", styles['SubSectionHeader']))

    land_data = [
        ["Type", "Description", "Verification"],
        ["Mining Concessions", "Licensed extraction rights with defined boundaries", "Blockchain-anchored deeds"],
        ["Agricultural Land", "Farming and pastoral land with usage rights", "Blockchain-anchored deeds"],
        ["Commercial Property", "Business and industrial sites", "Blockchain-anchored deeds"],
        ["Residential", "Housing and residential communities", "Blockchain-anchored deeds"],
        ["Tribal Lands", "Communally held indigenous territories", "Blockchain-anchored deeds + Community consensus"],
    ]

    land_table = Table(land_data, colWidths=[1.3*inch, 2.5*inch, 2.2*inch])
    land_table.setStyle(create_sand_table_style())
    story.append(land_table)

    # ==================== SECTION 6: COMMODITY TRADING ====================
    story.append(PageBreak())
    story.append(Paragraph("6. AFRI-COMMODITY TRADING NEXUS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The Afri-Commodity Trading Nexus is a continental commodity exchange that enables "
        "African producers, traders, and consumers to trade 9 major commodities with real-time "
        "price discovery, instant settlement, and full traceability. The nexus prioritizes "
        "intra-African trade to reduce dependence on external markets and align with the "
        "African Continental Free Trade Area (AfCFTA) objectives.",
        styles['KoreBody']
    ))

    story.append(Paragraph("6.1 Traded Commodities", styles['SubSectionHeader']))

    commodity_data = [
        ["Commodity", "Unit", "Trading Hours", "Settlement"],
        ["Gold (XAU)", "Troy ounce", "24/7", "T+0 (blockchain) or T+2 (physical)"],
        ["Diamonds", "Carat", "24/7", "T+0 (tokenized) or T+5 (physical)"],
        ["Platinum (XPT)", "Troy ounce", "24/7", "T+0 (blockchain) or T+2 (physical)"],
        ["Cobalt", "Metric ton", "Mon-Fri 08:00-18:00 UTC", "T+0 (tokenized) or T+5 (physical)"],
        ["Lithium", "Metric ton", "Mon-Fri 08:00-18:00 UTC", "T+0 (tokenized) or T+5 (physical)"],
        ["Copper", "Metric ton", "Mon-Fri 08:00-18:00 UTC", "T+0 (tokenized) or T+3 (physical)"],
        ["Uranium (U3O8)", "Pound", "Mon-Fri 08:00-18:00 UTC", "T+0 (tokenized) or T+10 (physical)"],
        ["Crude Oil (Brent)", "Barrel", "24/5", "T+0 (tokenized) or T+2 (physical)"],
        ["Natural Gas", "MMBtu", "24/5", "T+0 (tokenized) or T+2 (physical)"],
    ]

    commodity_table = Table(commodity_data, colWidths=[1.3*inch, 1*inch, 1.5*inch, 2.2*inch])
    commodity_table.setStyle(create_earth_table_style())
    story.append(commodity_table)

    # ==================== SECTION 7: SAHARATRADEX ====================
    story.append(PageBreak())
    story.append(Paragraph("7. SAHARATRADEX: TOKENIZED RESOURCE TRADING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "SaharaTradeX tokenizes physical resources into blockchain-based digital assets, "
        "enabling fractional ownership, instant trading, and global liquidity for African "
        "commodities. Each tokenized resource is backed 1:1 by verified physical reserves, "
        "with satellite monitoring ensuring continuous asset backing.",
        styles['KoreBody']
    ))

    story.append(Paragraph("7.1 System Status Metrics", styles['SubSectionHeader']))

    tradex_data = [
        ["Metric", "Value"],
        ["Tokenized Resources", "5,000+ unique resource tokens"],
        ["Total Resource Value", "$2.5 Billion USD"],
        ["Cross-Border Payments", "125,000+ monthly transactions"],
        ["RRGT Tokens Issued", "1,000,000+ Resource Rights Governance Tokens"],
        ["Community Impact Score", "87.5/100"],
    ]

    tradex_table = Table(tradex_data, colWidths=[2.5*inch, 3.5*inch])
    tradex_table.setStyle(create_sand_table_style())
    story.append(tradex_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("7.2 Token Types", styles['SubSectionHeader']))

    token_data = [
        ["Token", "Backed By", "Use Case"],
        ["RRGT (Resource Rights Governance)", "Mineral rights and land ownership", "Governance voting, revenue distribution"],
        ["XAU-T (Gold Token)", "Physical gold in certified vaults", "Trading, settlement, collateral"],
        ["DIA-T (Diamond Token)", "Certified diamonds in escrow", "Trading, fractional ownership"],
        ["PGM-T (PGM Token)", "Platinum group metals in vaults", "Trading, industrial settlement"],
        ["CVI (Community Value Index)", "Community development metrics", "Impact measurement, incentive distribution"],
    ]

    token_table = Table(token_data, colWidths=[1.5*inch, 2*inch, 2.5*inch])
    token_table.setStyle(create_table_style())
    story.append(token_table)

    # ==================== SECTION 8: ECONOMIC DASHBOARD ====================
    story.append(PageBreak())
    story.append(Paragraph("8. AFRICA ECONOMIC DASHBOARD", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The Africa Economic Dashboard provides real-time continental economic metrics, "
        "resource flow visualization, and development impact tracking. The dashboard "
        "aggregates data from all Sahara Sands subsystems to present a comprehensive "
        "view of Africa's economic performance and resource wealth distribution.",
        styles['KoreBody']
    ))

    dashboard_data = [
        ["Indicator", "Description", "Source"],
        ["Global Wealth Index", "Aggregate measure of African wealth generation", "SaharaTradeX + RRR"],
        ["Resource Sustainability", "Environmental impact score for extraction activities", "Satellite + IoT sensors"],
        ["Economic Equality", "Gini coefficient tracking for resource wealth distribution", "UBW Engine"],
        ["Intra-African Trade Volume", "Total value of cross-border African trade", "Afri-Commodity Nexus"],
        ["Community Impact Score", "Weighted index of community development outcomes", "GIRC governance data"],
        ["Resource Repatriation Rate", "Percentage of resource wealth retained in Africa", "Blockchain analytics"],
        ["Job Creation Index", "Employment generated by resource-linked industries", "Labor market data"],
        ["Infrastructure Investment", "Capital deployed in African infrastructure", "Smart contract records"],
    ]

    dashboard_table = Table(dashboard_data, colWidths=[1.5*inch, 2.5*inch, 2*inch])
    dashboard_table.setStyle(create_table_style())
    story.append(dashboard_table)

    # ==================== SECTION 9: UBW ENGINE ====================
    story.append(PageBreak())
    story.append(Paragraph("9. UNIVERSAL BASIC WEALTH (UBW) ENGINE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The Universal Basic Wealth (UBW) Engine distributes resource revenues directly to "
        "African communities through DeFi pools and smart contracts. Unlike traditional aid "
        "programs, UBW creates sustainable wealth by linking distributions to resource "
        "extraction revenues, ensuring that communities benefit proportionally to the "
        "resources extracted from their land.",
        styles['KoreBody']
    ))

    ubw_data = [
        ["Metric", "Value"],
        ["Total Distributed", "$500 Million USD (cumulative)"],
        ["Active DeFi Pools", "12 community-managed pools"],
        ["Distribution Frequency", "Monthly (automatic via smart contracts)"],
        ["Community Coverage", "500+ communities across 35 African nations"],
        ["Revenue Source", "2.5% levy on all resource extraction transactions"],
        ["Global Wealth Index", "72.5/100"],
        ["Resource Sustainability Index", "68.3/100"],
        ["Economic Equality Index", "55.7/100"],
    ]

    ubw_table = Table(ubw_data, colWidths=[2.5*inch, 3.5*inch])
    ubw_table.setStyle(create_sand_table_style())
    story.append(ubw_table)

    # ==================== SECTION 10: CROSS-BORDER TRADE ====================
    story.append(PageBreak())
    story.append(Paragraph("10. CROSS-BORDER TRADE &amp; AfCFTA INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Sahara Sands is designed to accelerate the African Continental Free Trade Area "
        "(AfCFTA) objectives by providing the digital infrastructure for seamless cross-border "
        "commodity trading across all 54 African Union member states. The platform handles "
        "multi-currency settlement, regulatory compliance, and customs documentation "
        "automatically through smart contracts.",
        styles['KoreBody']
    ))

    story.append(Paragraph("10.1 Payment Rails", styles['SubSectionHeader']))

    rails_data = [
        ["Category", "Rails", "Coverage"],
        ["Fiat Traditional", "SWIFT, SEPA, FedWire, ACH", "Global"],
        ["Fiat Real-time", "RTP, PIX, UPI, FPS", "Americas, Brazil, India, UK"],
        ["Crypto", "BTC, ETH, SOL, USDT", "Global (blockchain networks)"],
        ["RRR Native", "RRR Token, RRGT", "Sahara Sands ecosystem"],
        ["CBDC", "e-Naira, e-Rand, Digital Real", "Nigeria, South Africa, Brazil"],
        ["Mobile Money", "M-PESA, MTN MoMo, Orange Money", "East/West/Central Africa"],
    ]

    rails_table = Table(rails_data, colWidths=[1.3*inch, 2.5*inch, 2.2*inch])
    rails_table.setStyle(create_table_style())
    story.append(rails_table)

    # ==================== SECTION 11: BLOCKCHAIN ====================
    story.append(PageBreak())
    story.append(Paragraph("11. BLOCKCHAIN &amp; DeFi INFRASTRUCTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Sahara Sands operates on a hybrid blockchain architecture combining a public Layer 1 "
        "chain for transparency and a private Layer 2 chain for sensitive resource data. The "
        "platform integrates with major interoperability protocols (Cosmos IBC, Polkadot XCMP, "
        "LayerZero) for cross-chain settlement and DeFi operations.",
        styles['KoreBody']
    ))

    story.append(Paragraph("11.1 Blockchain Architecture", styles['SubSectionHeader']))

    blockchain_data = [
        ["Component", "Technology", "Purpose"],
        ["L1 Public Chain", "Sahara Sands Mainnet", "Transparent resource tracking and trading"],
        ["L2 Private Chain", "Permissioned sidechain", "Sensitive ownership data and compliance"],
        ["Interop - Cosmos", "IBC Protocol", "Cross-chain asset transfers"],
        ["Interop - Polkadot", "XCMP Protocol", "Cross-chain messaging"],
        ["Interop - LayerZero", "Omnichain Protocol", "Multi-chain token bridging"],
        ["Smart Contracts", "RRR Geo-Smart Layer + ESG Lock", "Resource governance enforcement"],
        ["Oracle Layer", "Legal Oracle + Satellite Data + IoT", "Real-world data feeds"],
        ["Storage", "IPFS / Filecoin", "Decentralized document and media storage"],
    ]

    blockchain_table = Table(blockchain_data, colWidths=[1.5*inch, 1.8*inch, 2.7*inch])
    blockchain_table.setStyle(create_earth_table_style())
    story.append(blockchain_table)

    # ==================== SECTION 12: SATELLITE & IOT ====================
    story.append(PageBreak())
    story.append(Paragraph("12. SATELLITE MONITORING &amp; IoT INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Sahara Sands integrates real-time satellite monitoring and IoT sensor networks "
        "to verify resource extraction activities, monitor environmental impact, and "
        "validate ownership boundaries. Three satellite feed APIs (OneWeb, Starlink, NASA) "
        "provide continuous coverage of all registered mining and agricultural sites.",
        styles['KoreBody']
    ))

    story.append(Paragraph("12.1 Monitoring Capabilities", styles['SubSectionHeader']))

    monitoring_data = [
        ["Capability", "Technology", "Resolution", "Frequency"],
        ["Boundary Verification", "OneWeb + GPS", "< 1 meter", "Daily"],
        ["Extraction Monitoring", "Starlink + SAR", "< 5 meters", "Hourly"],
        ["Environmental Impact", "NASA Earth Observation", "< 10 meters", "Daily"],
        ["Equipment Tracking", "IoT sensors + BLE", "< 0.1 meters", "Real-time"],
        ["Water Quality", "IoT sensors + spectral", "Parts per billion", "Continuous"],
        ["Air Quality", "IoT sensors + PM2.5/PM10", "Microgram per m3", "Continuous"],
        ["Seismic Activity", "IoT seismometers", "Magnitude 0.1+", "Continuous"],
    ]

    monitoring_table = Table(monitoring_data, colWidths=[1.3*inch, 1.5*inch, 1.3*inch, 1.9*inch])
    monitoring_table.setStyle(create_sand_table_style())
    story.append(monitoring_table)

    # ==================== SECTION 13: GOVERNANCE ====================
    story.append(PageBreak())
    story.append(Paragraph("13. GOVERNANCE &amp; GIRC FRAMEWORK", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The GIRC (Governance, Impact, Repatriation, Community) framework provides "
        "transparent, community-driven governance for all resource management decisions "
        "on the Sahara Sands platform. RRGT token holders vote on extraction permits, "
        "revenue distribution, environmental remediation, and community development "
        "priorities through on-chain governance proposals.",
        styles['KoreBody']
    ))

    governance_data = [
        ["Pillar", "Function", "Mechanism"],
        ["Governance", "Decision-making on resource management", "RRGT token-weighted voting"],
        ["Impact", "Environmental and social impact assessment", "Satellite + IoT data feeds"],
        ["Repatriation", "Return of resource wealth to communities", "Smart contract auto-distribution"],
        ["Community", "Local development project prioritization", "Community proposal and voting"],
    ]

    governance_table = Table(governance_data, colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    governance_table.setStyle(create_earth_table_style())
    story.append(governance_table)

    # ==================== SECTION 14: API REFERENCE ====================
    story.append(PageBreak())
    story.append(Paragraph("14. API REFERENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/v1/sahara/resources", "GET", "List all tracked resources and current prices"],
        ["/api/v1/sahara/rrr/rights/{id}", "GET", "Get mineral or land rights details"],
        ["/api/v1/sahara/trade/order", "POST", "Submit commodity trade order"],
        ["/api/v1/sahara/tokenize", "POST", "Tokenize a physical resource asset"],
        ["/api/v1/sahara/ubw/distribution", "GET", "Get UBW distribution details"],
        ["/api/v1/sahara/dashboard/metrics", "GET", "Get Africa Economic Dashboard metrics"],
        ["/api/v1/sahara/satellite/status", "GET", "Get satellite monitoring status"],
        ["/api/v1/sahara/governance/proposals", "GET", "List active GIRC governance proposals"],
        ["/api/v1/sahara/governance/vote", "POST", "Submit governance vote"],
    ]

    api_table = Table(api_data, colWidths=[2.2*inch, 0.8*inch, 3*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # ==================== SECTION 15: CONCLUSION ====================
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Sahara Sands is more than a technology platform\u2014it is a vehicle for economic justice. "
        "By combining blockchain transparency, satellite monitoring, tokenized ownership, and "
        "community governance, Sahara Sands ensures that Africa's natural resources generate "
        "wealth for African people, not just for multinational extraction companies.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "With 9 tracked commodities, 5 land ownership types, 6 integrated subsystems, and "
        "coverage across all 54 African Union member states, Sahara Sands provides the "
        "complete digital infrastructure for resource repatriation. Every ounce of gold, "
        "every carat of diamonds, every ton of cobalt is tracked, tokenized, and traded "
        "with full transparency\u2014and the economic benefits flow directly to the communities "
        "who have been stewards of these resources for generations.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "The era of extractive colonialism is over. The era of resource sovereignty has begun.",
        styles['KoreBody']
    ))

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph(
        '"Africa\'s resources. Africa\'s wealth. Africa\'s future."',
        styles['Quote']
    ))

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("https://sahara.korenet.cloud", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    doc.build(story)
    print(f"Sahara Sands whitepaper generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_sahara_sands_whitepaper()
