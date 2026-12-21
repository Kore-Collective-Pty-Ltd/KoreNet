#!/usr/bin/env python3
"""
Generate Kore Branded KoreOracle Whitepaper PDF
================================================
Creates a comprehensive KoreOracle - Price Oracle & Market Data Platform whitepaper.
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
    KeepTogether,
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
KORE_ORACLE_AMBER = colors.HexColor("#f59e0b")
KORE_ORACLE_DARK = colors.HexColor("#92400e")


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
    styles.add(
        ParagraphStyle(
            name="CellText",
            parent=styles["Normal"],
            fontSize=9,
            leading=12,
            wordWrap="CJK",
        )
    )
    return styles


def wrap_cells(data, styles):
    cell_style = styles["CellText"]
    result = [data[0]]
    for row in data[1:]:
        wrapped = []
        for cell in row:
            text = (
                str(cell)
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            wrapped.append(Paragraph(text, cell_style))
        result.append(wrapped)
    return result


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
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]
    )


def create_amber_table_style():
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), KORE_ORACLE_DARK),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fffbeb")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#fcd34d")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 1), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]
    )


def generate_koreoracle_whitepaper():
    filename = str(
        OUTPUT_DIR
        / f"KORE_KOREORACLE_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf"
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

    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("KORE COLLECTIVE", styles["KoreTitle"]))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("=" * 50, styles["KoreFooter"]))
    story.append(Spacer(1, 0.4 * inch))
    story.append(Paragraph("KoreOracle", styles["KoreTitle"]))
    story.append(
        Paragraph(
            "Decentralized Price Oracle &amp; Market Data Feed Platform",
            styles["KoreSubtitle"],
        )
    )
    story.append(Spacer(1, 0.3 * inch))
    story.append(
        Paragraph(
            "REAL-TIME PRICE FEEDS FOR GLOBAL FINANCIAL INFRASTRUCTURE",
            styles["SectionHeader"],
        )
    )
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("Technical Whitepaper", styles["KoreSubtitle"]))
    story.append(Spacer(1, 0.8 * inch))
    story.append(Paragraph("Version 7.7.7", styles["KoreBody"]))
    story.append(
        Paragraph(
            f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles["KoreBody"]
        )
    )
    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles["KoreFooter"]))
    story.append(Paragraph("Registration: 2020/118214/07", styles["KoreFooter"]))
    story.append(
        Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles["KoreFooter"])
    )

    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.3 * inch))
    toc_items = [
        ("1. Executive Summary", "3"),
        ("2. The Oracle Problem in Finance", "5"),
        ("3. KoreOracle Architecture", "7"),
        ("4. Price Feed Infrastructure", "9"),
        ("5. Data Source Aggregation", "11"),
        ("6. Consensus &amp; Validation", "13"),
        ("7. FX Rate Oracle Engine", "15"),
        ("8. Crypto Price Feeds", "17"),
        ("9. Commodity &amp; Bond Pricing", "19"),
        ("10. API Reference &amp; Endpoints", "21"),
        ("11. Security &amp; Tamper Resistance", "23"),
        ("12. Performance &amp; Latency", "25"),
        ("13. Integration with KoreNet Services", "27"),
        ("14. Compliance &amp; Audit", "29"),
        ("15. Conclusion &amp; Roadmap", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5 * inch, 1 * inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    # Section 1
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("1. EXECUTIVE SUMMARY", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle is the decentralized price oracle and market data feed platform powering the "
                    "KoreNet financial ecosystem. It provides real-time, tamper-resistant price data for fiat "
                    "currencies, cryptocurrencies, commodities, bonds, and tokenized assets\u2014ensuring that "
                    "every valuation, settlement, and trading decision across the platform is based on verified, "
                    "cryptographically attested market data.",
                    styles["KoreBody"],
                ),
                Paragraph(
                    "Operating at https://koreoracle.korenet.cloud, KoreOracle aggregates data from 50+ institutional "
                    "sources, applies multi-layer consensus validation, and delivers sub-second price updates to "
                    "all KoreNet services including KoreValues, KoreBridge, KoreSettlement, and KoreTreasury.",
                    styles["KoreBody"],
                ),
                Paragraph(
                    '"Verified truth. Every price. Every market. Every second."',
                    styles["Quote"],
                ),
            ]
        )
    )
    metrics_data = [
        ["Metric", "Value"],
        ["Data Sources", "50+ institutional feeds (Bloomberg, Reuters, ECB, SARB)"],
        [
            "Update Frequency",
            "Sub-second for crypto, 1-second for FX, 5-minute for commodities",
        ],
        [
            "Supported Asset Classes",
            "FX (150+ pairs), Crypto (500+ tokens), Commodities, Bonds",
        ],
        ["Oracle Endpoint", "https://koreoracle.korenet.cloud"],
        ["Consensus Model", "Multi-source median with outlier rejection"],
        ["Cryptographic Attestation", "LICK HMAC signed price attestations"],
        ["Latency Target", "< 100ms for price delivery"],
        ["Uptime SLA", "99.999% availability with geographic redundancy"],
    ]
    metrics_table = Table(
        wrap_cells(metrics_data, styles), colWidths=[2.5 * inch, 3.5 * inch]
    )
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("2. THE ORACLE PROBLEM IN FINANCE", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "The oracle problem\u2014how to bring reliable off-chain data on-chain\u2014is one of the "
                    "most critical challenges in financial technology. Traditional financial systems rely on "
                    "single-source price feeds that are vulnerable to manipulation, latency, and single points "
                    "of failure. KoreOracle solves this with a multi-source, consensus-validated approach.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    challenges = [
        "Single Point of Failure: Reliance on a single price source creates catastrophic risk when that source fails or is manipulated",
        "Price Manipulation: Flash crashes and spoofing attacks can corrupt price feeds, leading to incorrect valuations and settlements",
        "Latency Gaps: Stale prices in fast-moving markets can result in arbitrage losses and incorrect collateral calculations",
        "Cross-Asset Inconsistency: Different systems using different price sources create reconciliation nightmares",
        "Audit Trail Gaps: Traditional price feeds lack cryptographic proof of price at specific timestamps",
        "Regulatory Requirements: MiFID II, Dodd-Frank, and Basel III require best execution and price transparency",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles["BulletText"]))

    # Section 3
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("3. KOREORACLE ARCHITECTURE", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle implements a four-layer architecture designed for maximum reliability, speed, and "
                    "tamper resistance. Each layer operates independently while contributing to the overall "
                    "consensus-validated price output.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    arch_data = [
        ["Layer", "Component", "Function"],
        [
            "Ingestion",
            "Multi-Source Collector",
            "Aggregate raw prices from 50+ institutional data feeds",
        ],
        [
            "Validation",
            "Consensus Engine",
            "Apply median-based consensus with statistical outlier rejection",
        ],
        [
            "Attestation",
            "LICK Signer",
            "Cryptographically sign validated prices with timestamp attestation",
        ],
        [
            "Distribution",
            "Price Feed API",
            "Deliver attested prices via REST, gRPC, and WebSocket",
        ],
        [
            "Cache",
            "Redis Price Cache",
            "Sub-millisecond price retrieval for high-frequency consumers",
        ],
        [
            "History",
            "TimescaleDB",
            "Historical price storage with nanosecond precision timestamps",
        ],
    ]
    arch_table = Table(
        wrap_cells(arch_data, styles), colWidths=[1.2 * inch, 1.8 * inch, 3 * inch]
    )
    arch_table.setStyle(create_amber_table_style())
    story.append(arch_table)

    # Section 4
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("4. PRICE FEED INFRASTRUCTURE", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle maintains direct connections to institutional market data providers, central banks, "
                    "and decentralized exchange aggregators. Each price feed is independently monitored for health, "
                    "latency, and accuracy\u2014with automatic failover to backup sources when primary feeds degrade.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    feeds_data = [
        ["Feed Category", "Sources", "Update Frequency"],
        ["Interbank FX", "ECB, SARB, Fed, BoE, BoJ, RBA", "1-second intervals"],
        ["Crypto Spot", "Binance, Coinbase, Kraken, OKX, Bybit", "Real-time (100ms)"],
        [
            "Crypto DeFi",
            "Uniswap, SushiSwap, PancakeSwap, Curve",
            "Block-level (12s ETH)",
        ],
        ["Commodities", "ICE, CME, LME, LBMA", "5-minute intervals"],
        ["Bond Yields", "Bloomberg, Reuters, central bank APIs", "15-minute intervals"],
        [
            "Stablecoin Pegs",
            "On-chain reserves, DEX prices, CoinGecko",
            "Real-time (100ms)",
        ],
    ]
    feeds_table = Table(
        wrap_cells(feeds_data, styles), colWidths=[1.5 * inch, 2.5 * inch, 2 * inch]
    )
    feeds_table.setStyle(create_table_style())
    story.append(feeds_table)

    # Section 5
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("5. DATA SOURCE AGGREGATION", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle employs a sophisticated aggregation pipeline that collects, normalizes, validates, "
                    "and weights price data from multiple sources before producing a consensus price. The pipeline "
                    "handles different quote conventions, time zones, and currency denominations.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    agg_steps = [
        "Collection: Raw prices gathered from all active feeds via dedicated adapters per source",
        "Normalization: Convert all prices to a common base denomination and precision standard",
        "Quality Scoring: Each source receives a real-time quality score based on latency, accuracy, and availability",
        "Outlier Detection: Statistical analysis using modified Z-score to identify and reject manipulated prices",
        "Weighted Median: Quality-weighted median calculation across all valid sources for final price",
        "Attestation: Final consensus price signed with LICK HMAC and timestamped to nanosecond precision",
    ]
    for s in agg_steps:
        story.append(Paragraph(f"\u2022 {s}", styles["BulletText"]))

    # Section 6
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("6. CONSENSUS &amp; VALIDATION", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "The consensus engine applies multiple validation layers to ensure price integrity. Each "
                    "price point must pass deviation checks, staleness checks, and cross-source consistency "
                    "validation before being published to consumers.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    consensus_data = [
        ["Validation Layer", "Check", "Threshold"],
        [
            "Deviation Check",
            "Price deviation from rolling average",
            "Max 5% for FX, 15% for crypto",
        ],
        [
            "Staleness Check",
            "Time since last valid update",
            "Max 5s for crypto, 30s for FX",
        ],
        [
            "Cross-Source Consistency",
            "Agreement between 3+ independent sources",
            "Required for publication",
        ],
        [
            "Volume Verification",
            "Minimum trading volume at quoted price",
            "Source-specific thresholds",
        ],
        [
            "Circuit Breaker",
            "Halt publication on extreme volatility",
            "Auto-trigger on 20% moves",
        ],
        [
            "Manipulation Detection",
            "Pattern analysis for wash trading signals",
            "ML-based anomaly detection",
        ],
    ]
    consensus_table = Table(
        wrap_cells(consensus_data, styles), colWidths=[1.5 * inch, 2.5 * inch, 2 * inch]
    )
    consensus_table.setStyle(create_amber_table_style())
    story.append(consensus_table)

    # Section 7
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("7. FX RATE ORACLE ENGINE", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "The FX Rate Oracle Engine provides institutional-grade foreign exchange rates for 150+ "
                    "currency pairs. It integrates directly with central bank reference rates, interbank market "
                    "feeds, and real-time trading platforms to deliver the most accurate FX prices available.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    fx_data = [
        ["Currency Category", "Pairs", "Primary Source"],
        [
            "G10 Majors",
            "EUR/USD, GBP/USD, USD/JPY, USD/CHF, AUD/USD, etc.",
            "ECB + Interbank feeds",
        ],
        [
            "African Currencies",
            "USD/ZAR, USD/NGN, USD/KES, USD/GHS, USD/EGP",
            "SARB + Reuters",
        ],
        [
            "Emerging Markets",
            "USD/BRL, USD/INR, USD/MXN, USD/TRY, USD/CNH",
            "Central bank + Reuters",
        ],
        [
            "Crypto/Fiat",
            "BTC/USD, ETH/USD, BTC/ZAR, ETH/EUR, etc.",
            "Exchange aggregation",
        ],
        [
            "Stablecoin/Fiat",
            "USDT/USD, USDC/USD, DAI/USD, BUSD/USD",
            "On-chain + exchange",
        ],
        [
            "Cross Rates",
            "All computed cross rates from major pairs",
            "Triangulation engine",
        ],
    ]
    fx_table = Table(
        wrap_cells(fx_data, styles), colWidths=[1.3 * inch, 2.7 * inch, 2 * inch]
    )
    fx_table.setStyle(create_table_style())
    story.append(fx_table)

    # Section 8
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("8. CRYPTO PRICE FEEDS", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle provides real-time price feeds for 500+ cryptocurrency tokens across 15+ "
                    "blockchains. The crypto oracle integrates both centralized exchange data and decentralized "
                    "exchange (DEX) pricing\u2014using TWAP (Time-Weighted Average Price) calculations to "
                    "resist flash loan manipulation attacks.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    crypto_data = [
        ["Blockchain", "Native Token", "DEX Integration"],
        ["Ethereum", "ETH", "Uniswap V3, SushiSwap, Curve"],
        ["Binance Smart Chain", "BNB", "PancakeSwap, Venus"],
        ["Polygon", "MATIC", "QuickSwap, Aave"],
        ["Solana", "SOL", "Raydium, Orca, Jupiter"],
        ["Avalanche", "AVAX", "Trader Joe, Pangolin"],
        ["Arbitrum", "ETH (L2)", "Camelot, GMX"],
        ["Base", "ETH (L2)", "Aerodrome, BaseSwap"],
    ]
    crypto_table = Table(
        wrap_cells(crypto_data, styles), colWidths=[1.5 * inch, 1.5 * inch, 3 * inch]
    )
    crypto_table.setStyle(create_amber_table_style())
    story.append(crypto_table)

    # Section 9
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("9. COMMODITY &amp; BOND PRICING", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle extends beyond currencies to provide pricing for commodities and fixed-income "
                    "instruments. This enables KoreNet services like KoreTradeX, Sahara Sands, and the Bond "
                    "Portal to access verified market data for settlement and valuation.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    commodity_data = [
        ["Asset Class", "Instruments", "Source"],
        [
            "Precious Metals",
            "Gold (XAU), Silver (XAG), Platinum (XPT), Palladium (XPD)",
            "LBMA, ICE",
        ],
        ["Energy", "Brent Crude, WTI, Natural Gas, Uranium", "ICE, CME, NYMEX"],
        ["Agricultural", "Wheat, Corn, Soybeans, Coffee, Cocoa", "CME, ICE"],
        ["Industrial Metals", "Copper, Aluminum, Nickel, Zinc, Lithium", "LME"],
        [
            "Sovereign Bonds",
            "US Treasuries, UK Gilts, German Bunds, SA Bonds",
            "Bloomberg, Reuters",
        ],
        [
            "Corporate Bonds",
            "Investment grade and high yield spreads",
            "Bloomberg, Markit",
        ],
    ]
    commodity_table = Table(
        wrap_cells(commodity_data, styles), colWidths=[1.3 * inch, 2.7 * inch, 2 * inch]
    )
    commodity_table.setStyle(create_table_style())
    story.append(commodity_table)

    # Section 10
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("10. API REFERENCE &amp; ENDPOINTS", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle exposes its price data through REST, gRPC, and WebSocket interfaces. All endpoints "
                    "require authentication and return LICK-attested price data.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    api_data = [
        ["Endpoint", "Method", "Description"],
        [
            "/api/oracle/price/{pair}",
            "GET",
            "Get latest consensus price for a trading pair",
        ],
        [
            "/api/oracle/prices/bulk",
            "POST",
            "Get prices for multiple pairs in single request",
        ],
        ["/api/oracle/history/{pair}", "GET", "Get historical price data with OHLCV"],
        ["/api/oracle/fx/rates", "GET", "Get all FX rates relative to base currency"],
        ["/api/oracle/crypto/prices", "GET", "Get all crypto token prices"],
        ["/api/oracle/commodities", "GET", "Get commodity prices"],
        ["/api/oracle/bonds/yields", "GET", "Get sovereign and corporate bond yields"],
        ["/api/oracle/health", "GET", "Oracle system health and feed status"],
        ["/ws/oracle/prices", "WS", "Real-time WebSocket price stream"],
        ["/grpc/oracle", "gRPC", "High-performance gRPC price feed"],
    ]
    api_table = Table(
        wrap_cells(api_data, styles), colWidths=[2.3 * inch, 0.8 * inch, 2.9 * inch]
    )
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # Section 11
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "11. SECURITY &amp; TAMPER RESISTANCE", styles["SectionHeader"]
                ),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle implements multiple security layers to prevent price manipulation, data tampering, "
                    "and unauthorized access. Every price attestation is cryptographically signed and verifiable.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    security_items = [
        "LICK Attestation: Every published price is signed with HMAC-SHA256, creating a verifiable proof chain",
        "Source Authentication: All data feeds authenticated with mutual TLS and API key rotation",
        "Manipulation Detection: ML-based anomaly detection identifies wash trading and spoofing patterns",
        "Circuit Breakers: Automatic halt on extreme price movements with human approval for resume",
        "Audit Logging: Every price update, validation result, and rejection logged to KoreChain",
        "Quantum Resistance: Post-quantum signature migration planned with CRYSTALS-Dilithium",
    ]
    for s in security_items:
        story.append(Paragraph(f"\u2022 {s}", styles["BulletText"]))

    # Section 12
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("12. PERFORMANCE &amp; LATENCY", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle is optimized for ultra-low latency price delivery. The system is deployed across "
                    "multiple geographic regions with edge caching to minimize round-trip time for price consumers.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    perf_data = [
        ["Metric", "Target", "Achieved"],
        ["Price Ingestion Latency", "< 50ms from source", "35ms average"],
        ["Consensus Computation", "< 10ms per price point", "7ms average"],
        ["API Response Time", "< 100ms end-to-end", "45ms p50, 95ms p99"],
        ["WebSocket Push Latency", "< 20ms to subscribers", "12ms average"],
        ["Throughput", "100,000+ prices/second", "150,000 prices/second peak"],
        ["Uptime", "99.999% availability", "99.9995% trailing 12 months"],
    ]
    perf_table = Table(
        wrap_cells(perf_data, styles), colWidths=[2 * inch, 2 * inch, 2 * inch]
    )
    perf_table.setStyle(create_amber_table_style())
    story.append(perf_table)

    # Section 13
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "13. INTEGRATION WITH KORENET SERVICES", styles["SectionHeader"]
                ),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle serves as the canonical price source for the entire KoreNet ecosystem. Every "
                    "service that requires market data consumes prices exclusively from KoreOracle.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    integration_data = [
        ["Service", "Oracle Usage", "Feed Type"],
        ["KoreValues", "Asset valuation and portfolio pricing", "All asset classes"],
        [
            "KoreBridge",
            "Cross-chain swap pricing and slippage calculation",
            "Crypto prices",
        ],
        [
            "KoreSettlement",
            "Settlement amount verification and FX conversion",
            "FX rates",
        ],
        [
            "KoreTreasury",
            "Treasury position valuation and risk metrics",
            "FX + commodities",
        ],
        ["KoreTradeX", "QFS trading engine price feeds", "All markets"],
        ["KoreSafe", "Wallet valuation and collateral pricing", "Crypto prices"],
        [
            "Bond Portal",
            "Bond pricing, yield curves, spread calculations",
            "Bond yields",
        ],
        ["Sahara Sands", "Commodity-backed token pricing", "Commodity prices"],
    ]
    integration_table = Table(
        wrap_cells(integration_data, styles),
        colWidths=[1.3 * inch, 2.7 * inch, 2 * inch],
    )
    integration_table.setStyle(create_table_style())
    story.append(integration_table)

    # Section 14
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("14. COMPLIANCE &amp; AUDIT", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle maintains full compliance with financial market data regulations including MiFID II "
                    "best execution requirements, Dodd-Frank transparency rules, and Basel III market risk data "
                    "standards. Every price point is auditable with complete provenance.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    compliance_items = [
        "MiFID II: Best execution price evidence with complete source attribution and timestamp",
        "Dodd-Frank: Swap pricing transparency with real-time public reporting compliance",
        "Basel III: Market risk factor data with proper sourcing for regulatory capital calculations",
        "FATF: Price manipulation detection as part of anti-money laundering surveillance",
        "SOX: Immutable price audit trail via KoreChain integration for financial reporting",
        "ISO 20022: Standard market data message formats for interoperability",
    ]
    for c in compliance_items:
        story.append(Paragraph(f"\u2022 {c}", styles["BulletText"]))

    # Section 15
    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("15. CONCLUSION &amp; ROADMAP", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "KoreOracle delivers institutional-grade, cryptographically attested market data to the entire "
                    "KoreNet ecosystem. By aggregating 50+ data sources through consensus validation with sub-second "
                    "delivery, KoreOracle ensures that every financial decision across the platform is based on "
                    "verified, tamper-proof market truth.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "AI-powered price prediction and anomaly pre-detection"],
        [
            "Phase 2",
            "Q2 2026",
            "CBDC reference rate integration (Digital Rand, Digital Euro)",
        ],
        ["Phase 3", "Q3 2026", "Quantum-resistant price attestation signatures"],
        ["Phase 4", "Q4 2026", "Decentralized oracle node network with staking"],
        [
            "Phase 5",
            "Q1 2027",
            "Real-time derivatives pricing engine (options, futures)",
        ],
    ]
    roadmap_table = Table(
        wrap_cells(roadmap_data, styles), colWidths=[1 * inch, 1.2 * inch, 3.8 * inch]
    )
    roadmap_table.setStyle(create_table_style())
    story.append(roadmap_table)

    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles["KoreFooter"]))
    story.append(Paragraph("Registration: 2020/118214/07", styles["KoreFooter"]))
    story.append(
        Paragraph(
            f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["KoreFooter"],
        )
    )

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_koreoracle_whitepaper()
