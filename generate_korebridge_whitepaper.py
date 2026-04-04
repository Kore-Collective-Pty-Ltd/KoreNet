#!/usr/bin/env python3
"""
Generate Kore Branded KoreBridge Whitepaper PDF
=================================================
Creates a comprehensive KoreBridge - Cross-Chain Bridge & Liquidity Platform whitepaper.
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
    ListFlowable, ListItem, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

TIMESTAMP = datetime.now(timezone.utc)
OUTPUT_DIR = Path(os.environ.get("KORENET_OUTPUT_DIR", r"C:\Code\KoreNetFinal\KoreNet"))

KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
KORE_LIGHT_BLUE = colors.HexColor('#2c5282')
KORE_GOLD = colors.HexColor('#d69e2e')
KORE_GRAY = colors.HexColor('#4a5568')
KORE_BRIDGE_VIOLET = colors.HexColor('#6d28d9')
KORE_BRIDGE_DARK = colors.HexColor('#2e1065')


def get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='KoreTitle', parent=styles['Heading1'], fontSize=28, textColor=KORE_NAVY, spaceAfter=20, spaceBefore=30, alignment=TA_CENTER, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='KoreSubtitle', parent=styles['Heading2'], fontSize=16, textColor=KORE_LIGHT_BLUE, spaceAfter=15, spaceBefore=10, alignment=TA_CENTER, fontName='Helvetica-Oblique'))
    styles.add(ParagraphStyle(name='SectionHeader', parent=styles['Heading2'], fontSize=16, textColor=KORE_NAVY, spaceAfter=12, spaceBefore=20, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='SubSectionHeader', parent=styles['Heading3'], fontSize=13, textColor=KORE_BLUE, spaceAfter=8, spaceBefore=15, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='KoreBody', parent=styles['Normal'], fontSize=11, textColor=colors.black, spaceAfter=10, spaceBefore=5, alignment=TA_JUSTIFY, leading=16))
    styles.add(ParagraphStyle(name='BulletText', parent=styles['Normal'], fontSize=10, textColor=colors.black, spaceAfter=5, leftIndent=20, leading=14))
    styles.add(ParagraphStyle(name='KoreFooter', parent=styles['Normal'], fontSize=8, textColor=KORE_GRAY, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='Quote', parent=styles['Normal'], fontSize=11, textColor=KORE_GRAY, fontName='Helvetica-Oblique', leftIndent=30, rightIndent=30, spaceAfter=15, spaceBefore=15))
    styles.add(ParagraphStyle(name='CellText', parent=styles['Normal'], fontSize=9, leading=12, wordWrap='CJK'))
    return styles


def wrap_cells(data, styles):
    cell_style = styles['CellText']
    result = [data[0]]
    for row in data[1:]:
        wrapped = []
        for cell in row:
            text = str(cell).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            wrapped.append(Paragraph(text, cell_style))
        result.append(wrapped)
    return result


def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_NAVY), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def create_violet_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BRIDGE_VIOLET), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f3ff')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#c4b5fd')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_korebridge_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREBRIDGE_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreBridge 2.0", styles['KoreTitle']))
    story.append(Paragraph("Cross-Chain Bridge, Liquidity Pools &amp; Atomic Settlement Protocol", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 77.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))
    toc_items = [
        ("1. Executive Summary", "3"), ("2. The Cross-Chain Challenge", "5"),
        ("3. KoreBridge Architecture", "7"), ("4. Bridge Types &amp; Protocols", "9"),
        ("5. Supported Blockchains", "11"), ("6. Liquidity Pool Management", "13"),
        ("7. Fee Structure &amp; Economics", "15"), ("8. Validator Network &amp; Consensus", "17"),
        ("9. Atomic Settlement Protocol", "19"), ("10. Fiat-Crypto Bridge", "21"),
        ("11. Security &amp; Risk Management", "23"), ("12. Integration with KoreNet", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Compliance &amp; Regulatory", "29"),
        ("15. Conclusion &amp; Roadmap", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    sections = [
        ("1. EXECUTIVE SUMMARY",
         "KoreBridge 2.0 is the cross-chain bridge and liquidity protocol operating at "
         "https://bridge.korenet.cloud. It enables seamless asset transfers across 15+ blockchains with "
         "sub-500ms settlement times, liquidity pool management, and atomic settlement guarantees. "
         "Supporting lock-and-mint, burn-and-mint, atomic swap, and liquidity bridge types, KoreBridge "
         "connects the entire blockchain ecosystem to KoreNet financial infrastructure.",
         [["Metric", "Value"],
          ["Bridge Endpoint", "https://bridge.korenet.cloud"],
          ["Supported Chains", "15+ (Ethereum, BSC, Polygon, Solana, Avalanche, Arbitrum, etc.)"],
          ["Bridge Types", "Lock-and-Mint, Burn-and-Mint, Atomic, Liquidity"],
          ["Settlement Time", "< 500ms for most bridge operations"],
          ["Liquidity Pools", "30+ cross-chain liquidity pools"],
          ["Validator Network", "21 validators with 2/3 consensus threshold"],
          ["Total Value Locked", "Dynamic, managed by KoreTreasury"],
          ["Fee Model", "Dynamic fees based on route, volume, and congestion"]], "violet"),
        ("2. THE CROSS-CHAIN CHALLENGE",
         "Blockchain fragmentation creates isolated liquidity pools, incompatible token standards, and "
         "complex user experiences. Moving assets between chains requires trust in bridge operators, "
         "exposure to smart contract risk, and tolerance for slow settlement.",
         [["Challenge", "Risk", "KoreBridge Solution"],
          ["Liquidity Fragmentation", "Assets trapped on single chains", "Unified liquidity pools"],
          ["Security Risk", "Bridge exploits ($2B+ lost in 2022)", "Multi-layer validator consensus"],
          ["Slow Settlement", "Minutes to hours for bridge transfers", "Sub-500ms settlement"],
          ["High Fees", "Gas fees + bridge fees + slippage", "Optimized routing, batched transactions"],
          ["UX Complexity", "Multiple wallets, confirmations, waiting", "Single-API bridge abstraction"],
          ["Regulatory Gray Area", "Cross-chain compliance gaps", "KoreCompliance integration"]], "table"),
        ("3. KOREBRIDGE ARCHITECTURE",
         "KoreBridge implements a hub-and-spoke architecture with the bridge controller at the center, "
         "connected to chain-specific adapters, a validator network, and liquidity pools.",
         [["Component", "Function", "Technology"],
          ["Bridge Controller", "Central coordination and routing", "Rust, high-performance engine"],
          ["Chain Adapters", "Chain-specific transaction handling", "Per-chain SDKs"],
          ["Validator Network", "Consensus on bridge operations", "21 validators, 2/3 threshold"],
          ["Liquidity Pools", "Cross-chain liquidity provision", "AMM with concentrated liquidity"],
          ["Fee Engine", "Dynamic fee calculation", "Route + volume + congestion model"],
          ["Settlement Engine", "Atomic settlement coordination", "Two-phase commit protocol"]], "violet"),
        ("4. BRIDGE TYPES &amp; PROTOCOLS",
         "KoreBridge supports four bridge types, each optimized for different use cases and security models.",
         [["Bridge Type", "Mechanism", "Best For"],
          ["Lock-and-Mint", "Lock on source, mint wrapped on destination", "Large value transfers"],
          ["Burn-and-Mint", "Burn on source, mint native on destination", "Native token transfers"],
          ["Atomic Swap", "Trustless hash-time-locked contracts", "Peer-to-peer swaps"],
          ["Liquidity Bridge", "Pool-based instant swaps across chains", "Speed-sensitive transfers"],
          ["Fiat Bridge", "Fiat on/off ramp via KoreSettlement", "Fiat-to-crypto conversions"],
          ["CBDC Bridge", "Central bank digital currency bridging", "Sovereign digital currencies"]], "table"),
        ("5. SUPPORTED BLOCKCHAINS",
         "KoreBridge connects 15+ major blockchains with optimized adapters for each chain.",
         [["Blockchain", "Type", "Settlement Speed"],
          ["Ethereum", "L1 EVM", "12s block time, 2 confirmations"],
          ["BNB Chain", "L1 EVM", "3s block time, 1 confirmation"],
          ["Polygon", "L2 EVM", "2s block time, instant"],
          ["Solana", "L1 Non-EVM", "400ms block time, instant"],
          ["Avalanche", "L1 EVM", "2s block time, instant"],
          ["Arbitrum", "L2 EVM", "250ms sequencer, instant"],
          ["Base", "L2 EVM", "2s block time, instant"],
          ["Optimism", "L2 EVM", "2s block time, instant"]], "violet"),
        ("6. LIQUIDITY POOL MANAGEMENT",
         "KoreBridge manages 30+ cross-chain liquidity pools funded by KoreTreasury and external "
         "liquidity providers. Pools use concentrated liquidity AMM for capital efficiency.",
         [["Pool", "Pairs", "TVL Management"],
          ["ETH Bridge Pool", "ETH/WETH across L1 and L2s", "KoreTreasury funded"],
          ["Stablecoin Pool", "USDT/USDC/DAI across chains", "Highest utilization"],
          ["BTC Bridge Pool", "WBTC/BTC across supported chains", "KoreTreasury funded"],
          ["SOL Bridge Pool", "SOL/wSOL Solana bridging", "LP incentivized"],
          ["Fiat On-Ramp Pool", "Fiat-to-stablecoin conversion", "KoreSettlement backed"],
          ["Multi-Asset Pool", "Cross-chain multi-asset swaps", "Rebalanced hourly"]], "table"),
        ("7. FEE STRUCTURE &amp; ECONOMICS",
         "KoreBridge uses a dynamic fee model that adjusts based on route, volume, congestion, and "
         "liquidity utilization. Fees are denominated in the bridged asset.",
         [["Fee Component", "Range", "Determined By"],
          ["Bridge Fee", "0.05% - 0.30%", "Route and bridge type"],
          ["Gas Fee", "Varies by chain", "Source and destination chain gas"],
          ["Liquidity Fee", "0.01% - 0.10%", "Pool utilization rate"],
          ["Priority Fee", "0.00% - 0.20%", "Speed tier selected by user"],
          ["Volume Discount", "Up to 50% reduction", "30-day rolling volume"],
          ["LP Revenue Share", "70% of fees to LPs", "Fixed revenue share model"]], "violet"),
        ("8. VALIDATOR NETWORK &amp; CONSENSUS",
         "KoreBridge operates a 21-validator network with 2/3 (14/21) consensus threshold for bridge "
         "operations. Validators are geographically distributed and economically bonded.",
         [["Validator Role", "Responsibility", "Requirement"],
          ["Bridge Validator", "Verify and attest bridge transactions", "Minimum stake + uptime"],
          ["Relay Node", "Relay cross-chain messages between chains", "Low-latency connectivity"],
          ["Watchtower", "Monitor for invalid bridge operations", "Continuous monitoring"],
          ["Sequencer", "Order bridge transactions for processing", "Deterministic ordering"],
          ["Finalizer", "Confirm bridge operation finality", "Consensus participation"],
          ["Slashing Agent", "Detect and penalize malicious validators", "Automated detection"]], "table"),
        ("9. ATOMIC SETTLEMENT PROTOCOL",
         "KoreBridge atomic settlement ensures all-or-nothing execution of bridge operations. If any "
         "step fails, the entire operation is rolled back with funds returned to the originator.",
         [["Phase", "Action", "Rollback"],
          ["Lock", "Lock assets on source chain", "Automatic unlock after timeout"],
          ["Validate", "Validator consensus on lock proof", "Reject if consensus not reached"],
          ["Mint/Release", "Mint or release on destination chain", "Burn if confirmation fails"],
          ["Confirm", "Confirm receipt on destination chain", "Full rollback if unconfirmed"],
          ["Finalize", "Record in KoreLedger with LICK signature", "Dispute resolution"],
          ["Settle", "Update liquidity pool balances", "Revert pool changes"]], "violet"),
        ("10. FIAT-CRYPTO BRIDGE",
         "The fiat-crypto bridge enables seamless on/off ramp between fiat currencies and crypto assets "
         "using KoreSettlement rails for fiat and blockchain for crypto.",
         [["Direction", "Fiat Rail", "Crypto Chain", "Speed"],
          ["Fiat -> Crypto", "RTP/SEPA/FEDWIRE", "Any supported chain", "Minutes"],
          ["Crypto -> Fiat", "Any supported chain", "RTP/SEPA/FEDWIRE", "Minutes to hours"],
          ["Fiat -> Stablecoin", "Instant payment rail", "Ethereum/Polygon", "Seconds"],
          ["Stablecoin -> Fiat", "Ethereum/Polygon", "Instant payment rail", "Minutes"],
          ["CBDC -> Crypto", "Central bank rail", "Any supported chain", "Seconds"],
          ["Crypto -> CBDC", "Any supported chain", "Central bank rail", "Minutes"]], "table"),
        ("11. SECURITY &amp; RISK MANAGEMENT",
         "KoreBridge implements multi-layer security with validator consensus, rate limiting, circuit "
         "breakers, and real-time monitoring via Sentinel.",
         [["Security Layer", "Protection", "Response"],
          ["Validator Consensus", "2/3 threshold prevents single-point attacks", "Reject invalid operations"],
          ["Rate Limiting", "Maximum bridge volume per time window", "Queue excess transactions"],
          ["Circuit Breaker", "Halt bridge on anomalous activity", "Automatic pause + investigation"],
          ["Sentinel Monitoring", "AI-powered anomaly detection", "Real-time alerts"],
          ["Smart Contract Audit", "Regular third-party audits of bridge contracts", "Remediation SLA"],
          ["Insurance Fund", "Bridge insurance fund for covered losses", "Automatic claims"]], "violet"),
        ("12. INTEGRATION WITH KORENET",
         "KoreBridge is deeply integrated with the KoreNet ecosystem for unified cross-chain operations.",
         [["Service", "Bridge Usage", "Protocol"],
          ["KoreSafe", "Cross-chain wallet transfers", "Bridge API"],
          ["KoreSettlement", "Blockchain settlement rail", "Settlement integration"],
          ["KoreTreasury", "Bridge pool funding and management", "Treasury Pull"],
          ["KoreOracle", "Cross-chain price feeds for swaps", "Price API"],
          ["KoreOne", "Card-to-crypto bridge funding", "Card integration"],
          ["KoreCompliance", "Cross-chain transaction compliance", "Compliance screening"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "KoreBridge exposes REST and WebSocket APIs for bridge operations and monitoring.",
         [["Endpoint", "Method", "Description"],
          ["/api/bridge/transfer", "POST", "Initiate cross-chain bridge transfer"],
          ["/api/bridge/transfer/{id}", "GET", "Get bridge transfer status"],
          ["/api/bridge/quote", "POST", "Get bridge fee quote for transfer"],
          ["/api/bridge/chains", "GET", "List supported chains and tokens"],
          ["/api/bridge/pools", "GET", "Get liquidity pool balances"],
          ["/api/bridge/validators", "GET", "Get validator network status"],
          ["/api/bridge/fiat/onramp", "POST", "Initiate fiat-to-crypto bridge"],
          ["/ws/bridge/transfers", "WS", "Real-time bridge transfer updates"]], "violet"),
        ("14. COMPLIANCE &amp; REGULATORY",
         "All bridge operations undergo compliance screening via KoreCompliance integration.",
         [["Regulation", "Requirement", "Implementation"],
          ["FATF Travel Rule", "Originator/beneficiary data for cross-chain transfers", "KoreID integration"],
          ["MiCA", "Crypto-asset transfer regulation in EU", "MiCA compliance module"],
          ["AML/KYC", "Identity verification for bridge users", "KoreCompliance screening"],
          ["Sanctions", "Sanctions screening for wallet addresses", "On-chain analytics"],
          ["Tax Reporting", "Cross-chain transaction reporting", "Tax event tracking"],
          ["Chain Analytics", "On-chain forensics for suspicious activity", "Chainalysis integration"]], "table"),
    ]

    for title, body, table_data, style_type in sections:
        story.append(PageBreak())
        story.append(KeepTogether([
            Paragraph(title, styles['SectionHeader']),
            Spacer(1, 0.2*inch),
            Paragraph(body, styles['KoreBody']),
        ]))
        ncols = len(table_data[0])
        if ncols == 2:
            cw = [2.5*inch, 3.5*inch]
        elif ncols == 3:
            cw = [2*inch, 2*inch, 2*inch]
        else:
            cw = [1.5*inch] * ncols
        ts = create_violet_table_style() if style_type == "violet" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreBridge 2.0 delivers institutional-grade cross-chain bridging with sub-500ms settlement, "
            "validator consensus, and deep KoreNet integration. By unifying 15+ blockchains under a single "
            "bridge protocol with atomic settlement guarantees, KoreBridge eliminates the fragmentation "
            "and risk that plague existing bridge solutions.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "ZK-proof bridge verification for trustless bridging"],
        ["Phase 2", "Q2 2026", "CBDC bridge corridors (Digital Rand, Digital Euro)"],
        ["Phase 3", "Q3 2026", "Cross-chain intent-based bridging engine"],
        ["Phase 4", "Q4 2026", "Quantum-resistant bridge signatures"],
        ["Phase 5", "Q1 2027", "Universal chain abstraction layer"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1*inch, 1.2*inch, 3.8*inch])
    roadmap_table.setStyle(create_table_style())
    story.append(roadmap_table)

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreFooter']))

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_korebridge_whitepaper()
