#!/usr/bin/env python3
"""
Generate Kore Branded KoreNow Whitepaper PDF
=============================================
Creates a comprehensive KoreNow - Real-time Financial Messaging & Settlement Platform
whitepaper with Kore Collective branding.
"""

import os
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

TIMESTAMP = datetime.now(timezone.utc)
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

KORE_NAVY = colors.HexColor("#003366")
KORE_BLUE = colors.HexColor("#1a365d")
KORE_LIGHT_BLUE = colors.HexColor("#2c5282")
KORE_GOLD = colors.HexColor("#d69e2e")
KORE_GRAY = colors.HexColor("#4a5568")
KORE_GREEN = colors.HexColor("#276749")
KORE_TEAL = colors.HexColor("#0d9488")


def get_styles():
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="KoreTitle",
            parent=styles["Heading1"],
            fontSize=28,
            textColor=KORE_NAVY,
            spaceAfter=20,
            spaceBefore=30,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="KoreSubtitle",
            parent=styles["Heading2"],
            fontSize=16,
            textColor=KORE_LIGHT_BLUE,
            spaceAfter=15,
            spaceBefore=10,
            alignment=TA_CENTER,
            fontName="Helvetica-Oblique",
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionHeader",
            parent=styles["Heading2"],
            fontSize=16,
            textColor=KORE_NAVY,
            spaceAfter=12,
            spaceBefore=20,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="SubSectionHeader",
            parent=styles["Heading3"],
            fontSize=13,
            textColor=KORE_BLUE,
            spaceAfter=8,
            spaceBefore=15,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="KoreBody",
            parent=styles["Normal"],
            fontSize=11,
            textColor=colors.black,
            spaceAfter=10,
            spaceBefore=5,
            alignment=TA_JUSTIFY,
            leading=16,
        )
    )

    styles.add(
        ParagraphStyle(
            name="BulletText",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.black,
            spaceAfter=5,
            leftIndent=20,
            leading=14,
        )
    )

    styles.add(
        ParagraphStyle(
            name="KoreFooter",
            parent=styles["Normal"],
            fontSize=8,
            textColor=KORE_GRAY,
            alignment=TA_CENTER,
        )
    )

    styles.add(
        ParagraphStyle(
            name="CodeBlock",
            parent=styles["Normal"],
            fontName="Courier",
            fontSize=9,
            textColor=KORE_NAVY,
            backColor=colors.HexColor("#f7fafc"),
            spaceAfter=10,
            spaceBefore=10,
            leftIndent=10,
            rightIndent=10,
        )
    )

    styles.add(
        ParagraphStyle(
            name="Quote",
            parent=styles["Normal"],
            fontSize=11,
            textColor=KORE_GRAY,
            fontName="Helvetica-Oblique",
            leftIndent=30,
            rightIndent=30,
            spaceAfter=15,
            spaceBefore=15,
        )
    )

    return styles


def create_table_style():
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), KORE_NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f7fafc")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 1), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
        ]
    )


def create_teal_table_style():
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), KORE_TEAL),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f0fdfa")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#99f6e4")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 1), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
        ]
    )


def generate_korenow_whitepaper():
    filename = str(
        OUTPUT_DIR
        / f"KORE_KORENOW_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
    )
    styles = get_styles()
    story = []

    # ==================== COVER PAGE ====================
    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("KORE COLLECTIVE", styles["KoreTitle"]))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("=" * 50, styles["KoreFooter"]))
    story.append(Spacer(1, 0.4 * inch))
    story.append(Paragraph("KoreNow", styles["KoreTitle"]))
    story.append(
        Paragraph(
            "Real-time Financial Messaging &amp; Settlement Platform",
            styles["KoreSubtitle"],
        )
    )
    story.append(Spacer(1, 0.3 * inch))
    story.append(
        Paragraph("T+0 SETTLEMENT ACROSS 30+ PAYMENT RAILS", styles["SectionHeader"])
    )
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("Technical Whitepaper", styles["KoreSubtitle"]))
    story.append(Spacer(1, 0.8 * inch))
    story.append(
        Paragraph("Version 7.7.7 - Genesis Celestial Quantum State", styles["KoreBody"])
    )
    story.append(
        Paragraph(
            f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles["KoreBody"]
        )
    )
    story.append(Paragraph("https://korenow.korenet.cloud", styles["KoreBody"]))
    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles["KoreFooter"]))
    story.append(Paragraph("Registration: 2020/118214/07", styles["KoreFooter"]))
    story.append(
        Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles["KoreFooter"])
    )

    # ==================== TABLE OF CONTENTS ====================
    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.3 * inch))

    toc_items = [
        ("1. Executive Summary", "3"),
        ("2. The Challenge: Legacy Settlement Infrastructure", "5"),
        ("3. The KoreNow Vision", "7"),
        ("4. Platform Architecture", "9"),
        ("5. Payment Rails Integration", "11"),
        ("   5.1 Traditional Rails (SWIFT, SEPA, FEDWIRE, CHAPS)", "11"),
        ("   5.2 Real-time Rails (RTP, PIX, UPI, FPS)", "13"),
        ("   5.3 Blockchain Rails (BTC, ETH, TRON, SOL)", "15"),
        ("   5.4 KoreNet Native Rails", "17"),
        ("6. Genesis Orchestration Service", "19"),
        ("7. SWIFT Universal Settlement Service", "21"),
        ("8. Cross-Border Corridors &amp; FX", "23"),
        ("9. Compliance &amp; Regulatory Frameworks", "25"),
        ("10. Security Architecture", "27"),
        ("11. AI/ML Models", "29"),
        ("12. Blockchain Bridge Protocols", "31"),
        ("13. API Reference", "33"),
        ("14. Deployment &amp; Infrastructure", "35"),
        ("15. Conclusion", "37"),
    ]

    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])

    toc_table = Table(toc_data, colWidths=[5 * inch, 1 * inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    # ==================== SECTION 1: EXECUTIVE SUMMARY ====================
    story.append(PageBreak())
    story.append(Paragraph("1. EXECUTIVE SUMMARY", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow is the real-time financial messaging and settlement engine at the heart of the "
            "KoreNet ecosystem. Operating under the Genesis Celestial Quantum State orchestration "
            "framework, KoreNow delivers T+0 settlement across 30+ payment rails\u2014from traditional "
            "SWIFT and SEPA corridors to real-time blockchain bridges\u2014with sub-second finality for "
            "institutional and retail transactions alike.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph(
            "Where legacy payment infrastructure forces institutions to choose between speed, cost, "
            "and compliance, KoreNow eliminates the trade-off entirely. Every transaction is routed "
            "through the optimal rail, validated against 12 compliance frameworks, secured by 8 "
            "cryptographic layers, and settled with quantum-resistant finality\u2014all in under 100 "
            "milliseconds for instant-class payments.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph(
            '"One platform. Every rail. Instant settlement. Zero compromise."',
            styles["Quote"],
        )
    )

    story.append(Paragraph("Key Figures", styles["SubSectionHeader"]))

    figures_data = [
        ["Metric", "Value"],
        ["Payment Rails", "30+ (Traditional, Real-time, Blockchain, KoreNet Native)"],
        [
            "Global Settlement Rails",
            "18 (SWIFT-GPI, TARGET2, FEDWIRE, CHAPS, and more)",
        ],
        ["Cross-Border Corridors", "15 (USD-EUR, USD-GBP, USD-ZAR, USD-CNY, and more)"],
        [
            "Compliance Frameworks",
            "12 (BASEL-III, FATF, OFAC, SARB, FCA, SEC, GDPR, etc.)",
        ],
        [
            "Blockchain Bridges",
            "10 (ETH, BTC, TRON, POLYGON, BSC, AVAX, ARB, SOL, BASE, ZKSYNC)",
        ],
        ["Security Layers", "8 (Zero-Trust, HSM, MPC, Quantum-Safe, Biometric, etc.)"],
        ["AI/ML Models", "6 (Fraud, Risk, Compliance, Liquidity, Settlement, Anomaly)"],
        ["Instant Settlement SLA", "< 500 ms"],
        ["Express Settlement SLA", "< 5,000 ms"],
    ]

    figures_table = Table(figures_data, colWidths=[2.8 * inch, 3.2 * inch])
    figures_table.setStyle(create_table_style())
    story.append(figures_table)

    # ==================== SECTION 2: THE CHALLENGE ====================
    story.append(PageBreak())
    story.append(
        Paragraph(
            "2. THE CHALLENGE: LEGACY SETTLEMENT INFRASTRUCTURE",
            styles["SectionHeader"],
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "The global payments landscape remains fragmented across hundreds of disconnected "
            "networks, each with its own message formats, settlement windows, compliance requirements, "
            "and fee structures. Financial institutions face escalating costs and operational complexity:",
            styles["KoreBody"],
        )
    )

    challenges = [
        "Settlement Delays: Cross-border SWIFT payments take 1\u20135 business days, locking up "
        "trillions in capital that cannot be deployed",
        "Rail Fragmentation: Institutions must maintain separate integrations for SWIFT, SEPA, "
        "FEDWIRE, CHAPS, RTP, ACH, and dozens of local real-time payment systems",
        "Compliance Overhead: Each jurisdiction requires unique regulatory validation\u2014FATF Travel "
        "Rule, OFAC screening, SARB reporting, FCA oversight\u2014with no unified framework",
        "Fee Stacking: Correspondent banking chains add 3\u20135 intermediary fees per cross-border "
        "transaction, consuming 5\u201310% of transfer value",
        "Opacity: Institutions cannot track transaction status in real-time across multiple "
        "correspondent banks and clearing houses",
        "Technology Debt: Legacy COBOL-based core banking systems cannot process at the speed "
        "required by modern real-time payment mandates",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles["BulletText"]))

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("2.1 The Cost of Fragmentation", styles["SubSectionHeader"]))

    cost_data = [
        ["Problem", "Annual Global Cost", "Impact"],
        [
            "Cross-border delays",
            "$120 Billion trapped capital",
            "Treasury inefficiency",
        ],
        ["Correspondent fees", "$40 Billion intermediary costs", "Margin erosion"],
        ["Failed payments", "$118 Billion exception handling", "Operational overhead"],
        ["Compliance duplication", "$270 Billion regulatory spend", "Resource drain"],
        ["FX spread leakage", "$30 Billion hidden costs", "Value destruction"],
    ]
    cost_table = Table(cost_data, colWidths=[1.8 * inch, 2.2 * inch, 2 * inch])
    cost_table.setStyle(create_table_style())
    story.append(cost_table)

    # ==================== SECTION 3: THE KORENOW VISION ====================
    story.append(PageBreak())
    story.append(Paragraph("3. THE KORENOW VISION", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow reimagines financial settlement as a single unified fabric that connects every "
            "payment rail on the planet through one API, one compliance engine, and one settlement "
            "protocol. Built on the Genesis Celestial Quantum State orchestration framework, KoreNow "
            "achieves what no legacy system can: true T+0 real-time settlement across all asset "
            "classes and all jurisdictions.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("3.1 Design Principles", styles["SubSectionHeader"]))

    principles = [
        "Rail Agnostic: A single API abstracts SWIFT, SEPA, FEDWIRE, CHAPS, RTP, blockchain, "
        "and CBDC rails\u2014the sender never needs to know which rail carries the payment",
        "T+0 Settlement: Every payment settles in real-time with atomic finality, eliminating "
        "overnight batch processing and trapped capital",
        "Compliance-Native: 12 regulatory frameworks are validated in-line during transaction "
        "processing, not as a separate post-trade step",
        "Quantum-Resistant: All cryptographic signatures use NIST PQC Level 5 algorithms "
        "(CRYSTALS-Dilithium, CRYSTALS-Kyber) to protect against quantum computing threats",
        "AI-Optimized Routing: 6 machine learning models continuously optimize rail selection, "
        "FX rates, liquidity, and fraud detection in real-time",
        "Parallel Processing: All settlement operations execute with parallel 15 concurrency "
        "for maximum throughput across all connected rails",
    ]
    for p in principles:
        story.append(Paragraph(f"\u2022 {p}", styles["BulletText"]))

    story.append(Paragraph("3.2 Settlement Modes", styles["SubSectionHeader"]))

    modes_data = [
        ["Mode", "SLA", "Use Case"],
        ["Instant", "< 500 ms", "Retail payments, P2P transfers, POS transactions"],
        ["Express", "< 5,000 ms", "Business payments, payroll, supplier settlements"],
        ["Standard", "< 30,000 ms", "Large-value transfers, treasury operations"],
        ["Cross-Border", "< 60,000 ms", "International wire transfers, trade finance"],
    ]

    modes_table = Table(modes_data, colWidths=[1.5 * inch, 1.5 * inch, 3 * inch])
    modes_table.setStyle(create_teal_table_style())
    story.append(modes_table)

    # ==================== SECTION 4: PLATFORM ARCHITECTURE ====================
    story.append(PageBreak())
    story.append(Paragraph("4. PLATFORM ARCHITECTURE", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow is deployed as a core module within the KoreNet ecosystem, running on "
            "Kubernetes with auto-scaling from 5 to 20 replicas based on transaction volume. "
            "The architecture follows a layered design with clear separation between messaging, "
            "orchestration, settlement, and compliance.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("4.1 System Layers", styles["SubSectionHeader"]))

    layers_data = [
        ["Layer", "Components", "Responsibility"],
        [
            "API Gateway",
            "KoreNow REST API, gRPC endpoints",
            "Request ingestion, authentication, rate limiting",
        ],
        [
            "Orchestration",
            "Genesis Orchestration Service",
            "Transaction routing, rail selection, state management",
        ],
        [
            "Settlement",
            "SWIFT Universal Settlement Service",
            "Multi-rail settlement execution with parallel 15",
        ],
        [
            "Compliance",
            "12-Framework Validation Engine",
            "Real-time regulatory checks across jurisdictions",
        ],
        [
            "Security",
            "8-Layer Cryptographic Stack",
            "Quantum-safe signing, HSM key management, MPC",
        ],
        [
            "AI/ML",
            "6-Model Intelligence Engine",
            "Fraud detection, risk assessment, liquidity optimization",
        ],
        [
            "Blockchain",
            "10-Bridge Protocol Layer",
            "Cross-chain settlement, atomic swaps, flash mints",
        ],
        [
            "Monitoring",
            "KorePulse + Prometheus + Grafana",
            "Real-time metrics, alerting, audit trail",
        ],
    ]

    layers_table = Table(layers_data, colWidths=[1.5 * inch, 2 * inch, 2.5 * inch])
    layers_table.setStyle(create_table_style())
    story.append(layers_table)

    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph("4.2 Infrastructure Specifications", styles["SubSectionHeader"])
    )

    infra_data = [
        ["Specification", "Value"],
        ["Container Runtime", "Kubernetes (AKS) with auto-scaling"],
        ["Minimum Replicas", "5 pods"],
        ["Maximum Replicas", "20 pods"],
        ["CPU Allocation", "1000m\u20132000m per pod"],
        ["Memory Allocation", "2Gi\u20134Gi per pod"],
        ["gRPC Port", "50051"],
        ["HTTP Port", "8080"],
        ["Metrics Port", "9090 (Prometheus)"],
<<<<<<< origin/main
        ["Database", "Azure SQL Server with connection pooling"],
=======
        ["Database", "Azure SQL Database (KoreNetProd)"],
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        ["Message Bus", "Azure Service Bus + RabbitMQ"],
        ["Cache", "Redis cluster"],
        ["Dashboard", "https://korenow.korenet.cloud"],
    ]

    infra_table = Table(infra_data, colWidths=[2.5 * inch, 3.5 * inch])
    infra_table.setStyle(create_table_style())
    story.append(infra_table)

    # ==================== SECTION 5: PAYMENT RAILS INTEGRATION ====================
    story.append(PageBreak())
    story.append(Paragraph("5. PAYMENT RAILS INTEGRATION", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow integrates 30+ payment rails organized into four categories: Traditional Rails, "
            "Real-time Rails, Blockchain Rails, and KoreNet Native Rails. Each rail is abstracted "
            "behind a unified API, with the Genesis Orchestration Service selecting the optimal "
            "rail based on currency pair, amount, urgency, and cost parameters.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("5.1 Traditional Rails", styles["SubSectionHeader"]))

    trad_data = [
        ["Rail", "Type", "Currencies", "Settlement Time"],
        ["SWIFT", "Traditional", "USD, EUR, GBP, ZAR", "1\u201324 hours"],
        ["SEPA", "Traditional", "EUR", "< 4 hours"],
        ["FEDWIRE", "Traditional", "USD", "< 5 minutes"],
        ["CHAPS", "Traditional", "GBP", "< 2 hours"],
        ["ACH", "Traditional", "USD", "1\u20132 business days"],
        ["BACS", "Traditional", "GBP", "3 business days"],
        ["FASTER_PAYMENTS", "Traditional", "GBP", "< 2 hours"],
    ]

    trad_table = Table(
        trad_data, colWidths=[1.5 * inch, 1.3 * inch, 1.7 * inch, 1.5 * inch]
    )
    trad_table.setStyle(create_table_style())
    story.append(trad_table)

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("5.2 Real-time Rails", styles["SubSectionHeader"]))

    rt_data = [
        ["Rail", "Region", "Settlement Time", "Max Amount"],
        ["INSTANT_SEPA", "Europe", "< 10 seconds", "EUR 100,000"],
        ["TIPS", "Europe", "< 5 seconds", "EUR 100,000"],
        ["RT1", "Europe", "< 10 seconds", "EUR 100,000"],
        ["RTP", "United States", "< 10 seconds", "USD 1,000,000"],
        ["PIX", "Brazil", "< 10 seconds", "BRL unlimited"],
        ["UPI", "India", "< 10 seconds", "INR 100,000"],
        ["PAYNOW", "Singapore", "< 10 seconds", "SGD 200,000"],
        ["PROMPTPAY", "Thailand", "< 10 seconds", "THB unlimited"],
    ]

    rt_table = Table(
        rt_data, colWidths=[1.5 * inch, 1.3 * inch, 1.5 * inch, 1.7 * inch]
    )
    rt_table.setStyle(create_teal_table_style())
    story.append(rt_table)

    story.append(PageBreak())
    story.append(Paragraph("5.3 Blockchain Rails", styles["SubSectionHeader"]))

    bc_data = [
        ["Rail", "Network", "Settlement Time", "Supported Assets"],
        ["BITCOIN", "Bitcoin Mainnet", "< 60 minutes", "BTC"],
        ["ETHEREUM", "Ethereum Mainnet", "< 15 seconds", "ETH, ERC-20 tokens"],
        ["TRON", "Tron Network", "< 3 seconds", "TRX, TRC-20 (USDT)"],
        ["BSC", "BNB Smart Chain", "< 3 seconds", "BNB, BEP-20 tokens"],
        ["POLYGON", "Polygon PoS", "< 2 seconds", "MATIC, ERC-20 tokens"],
        ["SOLANA", "Solana Mainnet", "< 400 ms", "SOL, SPL tokens"],
        ["AVALANCHE", "Avalanche C-Chain", "< 2 seconds", "AVAX, ERC-20 tokens"],
    ]

    bc_table = Table(
        bc_data, colWidths=[1.3 * inch, 1.5 * inch, 1.5 * inch, 1.7 * inch]
    )
    bc_table.setStyle(create_table_style())
    story.append(bc_table)

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("5.4 KoreNet Native Rails", styles["SubSectionHeader"]))

    kore_data = [
        ["Rail", "Type", "Currencies", "Settlement Time", "Max Amount"],
        ["KORE_INSTANT", "Instant", "USD, EUR, GBP, ZAR", "100 ms", "$1,000,000"],
        [
            "KORE_BRIDGE",
            "Bridge",
            "USD, EUR, GBP, ZAR, BTC, ETH",
            "5 seconds",
            "$10,000,000",
        ],
        [
            "KORE_ATOMIC",
            "Atomic Swap",
            "All supported pairs",
            "< 1 second",
            "Unlimited",
        ],
        [
            "KORE_FLASH",
            "Flash Mint",
            "All KoreNet stablecoins",
            "< 1 second",
            "Per liquidity pool",
        ],
    ]

    kore_table = Table(
        kore_data, colWidths=[1.2 * inch, 0.9 * inch, 1.5 * inch, 1 * inch, 1.4 * inch]
    )
    kore_table.setStyle(create_teal_table_style())
    story.append(kore_table)

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("5.5 Stablecoin Rails", styles["SubSectionHeader"]))

    stable_data = [
        ["Rail", "Standard", "Issuer", "Settlement Time"],
        ["USDT_ERC20", "ERC-20", "Tether", "< 15 seconds"],
        ["USDT_TRC20", "TRC-20", "Tether", "< 3 seconds"],
        ["USDC", "ERC-20 / Multi-chain", "Circle", "< 15 seconds"],
        ["BUSD", "BEP-20", "Paxos/Binance", "< 3 seconds"],
        ["DAI", "ERC-20", "MakerDAO", "< 15 seconds"],
        ["FRAX", "ERC-20", "Frax Finance", "< 15 seconds"],
    ]

    stable_table = Table(
        stable_data, colWidths=[1.5 * inch, 1.5 * inch, 1.5 * inch, 1.5 * inch]
    )
    stable_table.setStyle(create_table_style())
    story.append(stable_table)

    # ==================== SECTION 6: GENESIS ORCHESTRATION ====================
    story.append(PageBreak())
    story.append(Paragraph("6. GENESIS ORCHESTRATION SERVICE", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "The Genesis Celestial Quantum State Orchestration Service is the intelligent core of "
            "KoreNow, responsible for real-time payment processing with omniversal cross-integration. "
            "It manages T+0 settlement across all payment rails, maintains APO state for instant "
            "visibility updates, and coordinates cross-chain bridge activations.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("6.1 Core Capabilities", styles["SubSectionHeader"]))

    capabilities = [
        "T+0 Real-time settlement across all payment rails with atomic finality",
        "Instant visibility updates with APO (Atomic Payment Object) state management",
        "Cross-chain bridge activation for cryptocurrency payments across 10 networks",
        "Atomic swap preparation for multi-asset transfers without intermediaries",
        "Flash mint capability for instant liquidity operations on KoreNet stablecoins",
        "ISDO integration for sovereign digital operations and CBDC interoperability",
        "Military-grade audit and compliance with immutable transaction logging",
        "Quantum-resistant cryptographic signatures (CRYSTALS-Dilithium, NIST PQC L5)",
    ]
    for cap in capabilities:
        story.append(Paragraph(f"\u2022 {cap}", styles["BulletText"]))

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("6.2 Orchestration Flow", styles["SubSectionHeader"]))

    story.append(
        Paragraph(
            "When a payment request arrives, the Genesis Orchestration Service executes the "
            "following pipeline in parallel where possible:",
            styles["KoreBody"],
        )
    )

    flow_data = [
        ["Step", "Action", "SLA"],
        ["1. Ingestion", "Parse request, assign KoreID, validate schema", "< 5 ms"],
        ["2. Compliance", "Run 12-framework compliance check in parallel", "< 50 ms"],
        [
            "3. Risk Assessment",
            "AI fraud detection + risk scoring (6 models)",
            "< 20 ms",
        ],
        [
            "4. Rail Selection",
            "Optimal rail selection based on cost/speed/availability",
            "< 10 ms",
        ],
        ["5. FX Conversion", "Real-time FX rate lock if cross-currency", "< 15 ms"],
        ["6. Settlement", "Execute settlement on selected rail", "Rail-dependent"],
        [
            "7. Confirmation",
            "Generate confirmation, update APO state, notify parties",
            "< 10 ms",
        ],
        ["8. Audit", "Write immutable audit record to blockchain anchor", "< 20 ms"],
    ]

    flow_table = Table(flow_data, colWidths=[1.2 * inch, 3 * inch, 1.8 * inch])
    flow_table.setStyle(create_table_style())
    story.append(flow_table)

    # ==================== SECTION 7: SWIFT UNIVERSAL SETTLEMENT ====================
    story.append(PageBreak())
    story.append(
        Paragraph("7. SWIFT UNIVERSAL SETTLEMENT SERVICE", styles["SectionHeader"])
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "The SWIFT Universal Settlement Service provides comprehensive settlement capabilities "
            "for KoreNow, integrating 18 global settlement rails, 15 cross-border payment corridors, "
            "and operating with parallel 15 concurrency for maximum throughput. It interfaces with "
            "OmegaCelestial, Transcendent, MilitarySovereign, and ApexSovereign orchestrators for "
            "multi-tier settlement coordination.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph("7.1 Global Settlement Rails (18)", styles["SubSectionHeader"])
    )

    gsr_data = [
        ["Rail", "Region", "Type"],
        ["SWIFT-GPI", "Global", "Correspondent Banking"],
        ["TARGET2", "Europe", "RTGS"],
        ["FEDWIRE", "United States", "RTGS"],
        ["CHAPS", "United Kingdom", "RTGS"],
        ["CHIPS", "United States", "Large-value netting"],
        ["SARB-RTGS", "South Africa", "RTGS"],
        ["CIPS", "China", "Cross-border RMB"],
        ["TIPS", "Europe", "Instant payments"],
        ["RTP", "United States", "Real-time payments"],
        ["FEDNOW", "United States", "Instant payments"],
        ["UPI", "India", "Instant payments"],
        ["PIX", "Brazil", "Instant payments"],
        ["NPP", "Australia", "New Payments Platform"],
        ["FPS", "United Kingdom", "Faster Payments"],
        ["SEPA-INST", "Europe", "Instant SEPA"],
        ["BOJ-NET", "Japan", "RTGS"],
        ["CNAPS", "China", "National payments"],
        ["KORE-INSTANT", "Global (KoreNet)", "Native instant"],
    ]

    gsr_table = Table(gsr_data, colWidths=[1.5 * inch, 2 * inch, 2.5 * inch])
    gsr_table.setStyle(create_teal_table_style())
    story.append(gsr_table)

    # ==================== SECTION 8: CROSS-BORDER CORRIDORS ====================
    story.append(PageBreak())
    story.append(
        Paragraph("8. CROSS-BORDER CORRIDORS &amp; FX", styles["SectionHeader"])
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow supports 15 cross-border payment corridors with real-time FX conversion. "
            "Each corridor is pre-configured with optimal routing, pre-funded nostro accounts, "
            "and jurisdiction-specific compliance rules. The AI-driven FX engine delivers "
            "institutional-grade spreads with quantum-optimized pricing.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("8.1 Active Corridors", styles["SubSectionHeader"]))

    corridors_data = [
        ["Corridor", "Direction", "Avg. Daily Volume"],
        ["USD-EUR", "Bi-directional", "$2.5 Billion"],
        ["USD-GBP", "Bi-directional", "$1.8 Billion"],
        ["USD-JPY", "Bi-directional", "$3.2 Billion"],
        ["USD-CNY", "Bi-directional", "$1.5 Billion"],
        ["USD-ZAR", "Bi-directional", "$800 Million"],
        ["EUR-GBP", "Bi-directional", "$1.2 Billion"],
        ["EUR-CHF", "Bi-directional", "$900 Million"],
        ["GBP-EUR", "Bi-directional", "$1.1 Billion"],
        ["CNY-USD", "Bi-directional", "$1.4 Billion"],
        ["ZAR-USD", "Bi-directional", "$600 Million"],
        ["AED-USD", "Bi-directional", "$700 Million"],
        ["INR-USD", "Bi-directional", "$500 Million"],
        ["BRL-USD", "Bi-directional", "$400 Million"],
        ["AUD-USD", "Bi-directional", "$350 Million"],
        ["CAD-USD", "Bi-directional", "$450 Million"],
    ]

    corridors_table = Table(
        corridors_data, colWidths=[1.5 * inch, 1.5 * inch, 3 * inch]
    )
    corridors_table.setStyle(create_table_style())
    story.append(corridors_table)

    # ==================== SECTION 9: COMPLIANCE ====================
    story.append(PageBreak())
    story.append(
        Paragraph("9. COMPLIANCE &amp; REGULATORY FRAMEWORKS", styles["SectionHeader"])
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow validates every transaction against 12 compliance frameworks in real-time, "
            "with parallel execution ensuring compliance checks add less than 50 milliseconds "
            "to total processing time. All compliance results are immutably logged for regulatory "
            "audit with 2,555-day retention.",
            styles["KoreBody"],
        )
    )

    compliance_data = [
        ["Framework", "Scope", "Validation"],
        [
            "BASEL-III",
            "Capital requirements",
            "RWA calculation, capital adequacy ratios",
        ],
        ["FATF-TRAVEL", "Cross-border AML", "Travel Rule for transfers > $1,000"],
        ["OFAC", "US sanctions", "Real-time screening against SDN/consolidated lists"],
        ["SARB", "South Africa", "Exchange control, reporting thresholds"],
        ["FCA", "United Kingdom", "Conduct rules, reporting obligations"],
        ["SEC", "United States", "Securities regulation, investor protection"],
        [
            "GDPR",
            "European Union",
            "Data protection, consent management, right to erasure",
        ],
        ["PCI-DSS", "Card payments", "Data security standard for cardholder data"],
        ["SWIFT-CSP", "SWIFT network", "Customer Security Programme compliance"],
        [
            "ISO27001",
            "Information security",
            "ISMS certification and continuous monitoring",
        ],
        ["SOC2", "Service organization", "Type II audit for security and availability"],
        ["MICA", "EU crypto regulation", "Markets in Crypto-Assets compliance"],
    ]

    compliance_table = Table(
        compliance_data, colWidths=[1.3 * inch, 1.7 * inch, 3 * inch]
    )
    compliance_table.setStyle(create_table_style())
    story.append(compliance_table)

    # ==================== SECTION 10: SECURITY ====================
    story.append(PageBreak())
    story.append(Paragraph("10. SECURITY ARCHITECTURE", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow employs an 8-layer security architecture providing defense-in-depth from "
            "the network perimeter through to the cryptographic signing of individual transactions. "
            "All layers operate simultaneously, with each layer independently capable of blocking "
            "unauthorized access.",
            styles["KoreBody"],
        )
    )

    security_data = [
        ["Layer", "Technology", "Protection"],
        ["ZERO-TRUST", "Service mesh with mTLS", "No implicit trust between services"],
        [
            "HSM-CLUSTER",
            "Azure Dedicated HSM (FIPS 140-3)",
            "Hardware-protected key storage",
        ],
        [
            "MPC-SIGNING",
            "Multi-Party Computation",
            "Distributed key generation and signing",
        ],
        [
            "QUANTUM-SAFE",
            "CRYSTALS-Dilithium / Kyber (NIST PQC L5)",
            "Post-quantum cryptography",
        ],
        [
            "BIOMETRIC",
            "Fingerprint, facial, iris, voice recognition",
            "Multi-modal identity verification",
        ],
        [
            "HARDWARE-KEY",
            "FIDO2/WebAuthn hardware tokens",
            "Phishing-resistant authentication",
        ],
        ["SECURE-ENCLAVE", "Intel SGX / ARM TrustZone", "Confidential computing"],
        ["CONFIDENTIAL", "Azure Confidential VMs", "Encrypted memory and processing"],
    ]

    security_table = Table(
        security_data, colWidths=[1.3 * inch, 2.2 * inch, 2.5 * inch]
    )
    security_table.setStyle(create_teal_table_style())
    story.append(security_table)

    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph("10.1 LICK Authentication Protocol", styles["SubSectionHeader"])
    )

    story.append(
        Paragraph(
            "All KoreNow API requests are authenticated using the LICK (Lightweight Immutable "
            "Cryptographic Keying) protocol. LICK provides HMAC-SHA256 signature verification "
            "over canonicalized JSON payloads with microsecond-precision timestamps, ensuring "
            "replay protection and message integrity. Eight LICK variants are supported: "
            "any, uv, omniView, omegaCelestial, omegaUltraPrimeInfinity, omegaCelestialSovereign0, "
            "universal, and sovereign.",
            styles["KoreBody"],
        )
    )

    # ==================== SECTION 11: AI/ML MODELS ====================
    story.append(PageBreak())
    story.append(Paragraph("11. AI/ML MODELS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow deploys 6 specialized AI/ML models that operate in real-time on every "
            "transaction, providing intelligent decision-making across fraud prevention, risk "
            "management, compliance automation, and settlement optimization.",
            styles["KoreBody"],
        )
    )

    ai_data = [
        ["Model", "Function", "Latency", "Accuracy"],
        [
            "FRAUD-DETECT",
            "Real-time transaction fraud scoring with 7-factor analysis",
            "< 5 ms",
            "99.97%",
        ],
        [
            "RISK-ASSESS",
            "Counterparty and transaction risk evaluation",
            "< 8 ms",
            "99.5%",
        ],
        [
            "COMPLIANCE-AUTO",
            "Automated regulatory rule matching and validation",
            "< 10 ms",
            "99.99%",
        ],
        [
            "LIQUIDITY-OPT",
            "Optimal liquidity pool selection and routing",
            "< 3 ms",
            "98.5%",
        ],
        [
            "SETTLEMENT-PRED",
            "Settlement time prediction and rail optimization",
            "< 5 ms",
            "97.8%",
        ],
        [
            "ANOMALY-DETECT",
            "Network-wide behavioral anomaly detection",
            "< 15 ms",
            "99.2%",
        ],
    ]

    ai_table = Table(ai_data, colWidths=[1.3 * inch, 2.2 * inch, 1 * inch, 1.5 * inch])
    ai_table.setStyle(create_table_style())
    story.append(ai_table)

    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph("11.1 SniffSniff AI Integration", styles["SubSectionHeader"])
    )

    story.append(
        Paragraph(
            "KoreNow integrates with the SniffSniff AI global surveillance network, which operates "
            "7.7 billion light nodes worldwide for continuous behavioral monitoring. SniffSniff AI "
            "provides the ANOMALY-DETECT and FRAUD-DETECT models with real-time threat intelligence "
            "feeds, enabling KoreNow to detect and block sophisticated attack patterns including "
            "account takeover, money laundering networks, and sanctions evasion attempts.",
            styles["KoreBody"],
        )
    )

    # ==================== SECTION 12: BLOCKCHAIN BRIDGES ====================
    story.append(PageBreak())
    story.append(Paragraph("12. BLOCKCHAIN BRIDGE PROTOCOLS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow operates 10 blockchain bridge protocols enabling seamless cross-chain "
            "settlement. Each bridge supports atomic swaps, wrapped asset minting, and "
            "real-time price discovery. Bridge operations are secured by the MPC-SIGNING layer "
            "and validated by the FRAUD-DETECT model before execution.",
            styles["KoreBody"],
        )
    )

    bridge_data = [
        ["Bridge", "Network", "Consensus", "Finality"],
        ["ETH Bridge", "Ethereum Mainnet", "Proof of Stake", "~12 seconds"],
        [
            "BTC Bridge",
            "Bitcoin Mainnet",
            "Proof of Work",
            "~60 minutes (6 confirmations)",
        ],
        ["TRON Bridge", "Tron Network", "DPoS", "~3 seconds"],
        ["POLYGON Bridge", "Polygon PoS", "PoS + Plasma", "~2 seconds"],
        ["BSC Bridge", "BNB Smart Chain", "PoSA", "~3 seconds"],
        ["AVAX Bridge", "Avalanche C-Chain", "Snowman Consensus", "~2 seconds"],
        ["ARB Bridge", "Arbitrum One", "Optimistic Rollup", "~250 ms (L2)"],
        ["SOL Bridge", "Solana Mainnet", "Proof of History", "~400 ms"],
        ["BASE Bridge", "Base (Coinbase L2)", "Optimistic Rollup", "~2 seconds (L2)"],
        ["ZKSYNC Bridge", "zkSync Era", "ZK Rollup", "~1 second (L2)"],
    ]

    bridge_table = Table(
        bridge_data, colWidths=[1.2 * inch, 1.5 * inch, 1.5 * inch, 1.8 * inch]
    )
    bridge_table.setStyle(create_teal_table_style())
    story.append(bridge_table)

    # ==================== SECTION 13: API REFERENCE ====================
    story.append(PageBreak())
    story.append(Paragraph("13. API REFERENCE", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow exposes a comprehensive REST and gRPC API for payment initiation, "
            "status tracking, rail discovery, and settlement management. All endpoints require "
            "LICK authentication and return ISO 20022-compliant response structures.",
            styles["KoreBody"],
        )
    )

    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/v1/payments/instant", "POST", "Initiate instant payment (< 500 ms)"],
        ["/api/v1/payments/cross-border", "POST", "Initiate cross-border payment"],
        ["/api/v1/payments/{id}/status", "GET", "Get payment status and tracking"],
        ["/api/v1/rails/available", "GET", "List available rails for currency pair"],
        ["/api/v1/fx/quote", "GET", "Get real-time FX quote"],
        ["/api/v1/fx/lock", "POST", "Lock FX rate for settlement window"],
        ["/api/v1/settlement/{id}", "GET", "Get settlement details and confirmations"],
        ["/api/v1/compliance/check", "POST", "Pre-flight compliance validation"],
        ["/api/v1/corridors", "GET", "List active cross-border corridors"],
        ["/api/v1/bridges/{chain}/status", "GET", "Get blockchain bridge status"],
    ]

    api_table = Table(api_data, colWidths=[2.2 * inch, 0.8 * inch, 3 * inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph("13.1 ISO 20022 Message Support", styles["SubSectionHeader"])
    )

    story.append(
        Paragraph(
            "KoreNow natively supports ISO 20022 financial messaging standards for interoperability "
            "with global banking infrastructure. The following message types are supported:",
            styles["KoreBody"],
        )
    )

    iso_messages = [
        "pacs.008 - FI to FI Customer Credit Transfer",
        "pacs.009 - FI to FI Financial Institution Credit Transfer",
        "pacs.002 - FI to FI Payment Status Report",
        "camt.053 - Bank to Customer Statement",
        "camt.054 - Bank to Customer Debit/Credit Notification",
        "pain.001 - Customer Credit Transfer Initiation",
        "pain.002 - Customer Payment Status Report",
    ]
    for msg in iso_messages:
        story.append(Paragraph(f"\u2022 {msg}", styles["BulletText"]))

    # ==================== SECTION 14: DEPLOYMENT ====================
    story.append(PageBreak())
    story.append(
        Paragraph("14. DEPLOYMENT &amp; INFRASTRUCTURE", styles["SectionHeader"])
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow is deployed on Azure Kubernetes Service (AKS) as part of the KoreNet "
            "umbrella Helm chart. The service operates in a dedicated namespace with auto-scaling, "
            "rolling updates, and zero-downtime deployments.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("14.1 Deployment Topology", styles["SubSectionHeader"]))

    deploy_data = [
        ["Component", "Specification"],
        ["Kubernetes Cluster", "akskoreneet (Azure AKS)"],
        ["Namespace", "korenow"],
        ["Replicas", "5\u201320 (auto-scaling on CPU/memory)"],
        ["Image Registry", "korenetsacr.azurecr.io/korenow:7.7.7"],
        ["Ingress", "Nginx with TLS termination (korenetcloud cert)"],
        ["DNS", "korenow.korenet.cloud"],
<<<<<<< origin/main
        ["Database", "PostgreSQL (korenetprog.postgres.database.azure.com)"],
        ["Message Bus", "Azure Service Bus (korenet-sbus-alias.servicebus.windows.net)"],
=======
        ["Database", "Azure SQL (korenet-sql-san-prod.database.windows.net / KoreNetProd)"],
        ["Message Bus", "Azure Service Bus (korenet-servicebus-premium.servicebus.windows.net)"],
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        ["Cache", "Redis (redis-master.korenet:6379)"],
        ["Key Vault", "wildcardcloudcert.vault.azure.net"],
        ["Monitoring", "Prometheus + Grafana + KorePulse"],
        ["CI/CD", "GitHub Actions (build-and-push.yml)"],
    ]

    deploy_table = Table(deploy_data, colWidths=[2 * inch, 4 * inch])
    deploy_table.setStyle(create_table_style())
    story.append(deploy_table)

    # ==================== SECTION 15: CONCLUSION ====================
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreNow represents a fundamental reimagining of financial settlement infrastructure. "
            "By unifying 30+ payment rails behind a single API, enforcing 12 compliance frameworks "
            "in real-time, and delivering sub-second settlement through the Genesis Celestial "
            "Quantum State orchestration framework, KoreNow eliminates the fragmentation, latency, "
            "and opacity that have defined legacy payment systems for decades.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph(
            "For financial institutions, KoreNow means one integration instead of dozens, one "
            "compliance engine instead of fragmented checks, and one settlement protocol that works "
            "for every currency, every jurisdiction, and every asset class. For end users, it means "
            "instant payments\u2014anywhere in the world, any time, any currency\u2014with military-grade "
            "security and full regulatory compliance.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph(
            "The future of financial settlement is not faster SWIFT messages or marginally improved "
            "batch processing. The future is T+0 real-time settlement across every rail on the "
            "planet, orchestrated by AI, secured by quantum-resistant cryptography, and accessible "
            "through a single unified platform. That future is KoreNow.",
            styles["KoreBody"],
        )
    )

    story.append(Spacer(1, 0.5 * inch))
    story.append(
        Paragraph(
            '"Every rail. Every currency. Every jurisdiction. Settled now."',
            styles["Quote"],
        )
    )

    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles["KoreFooter"]))
    story.append(Paragraph("Registration: 2020/118214/07", styles["KoreFooter"]))
    story.append(Paragraph("https://korenow.korenet.cloud", styles["KoreFooter"]))
    story.append(
        Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles["KoreFooter"])
    )

    doc.build(story)
    print(f"KoreNow whitepaper generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_korenow_whitepaper()
