#!/usr/bin/env python3
"""
Generate Kore Branded Vale Liquidity Bridge Whitepaper PDF
===========================================================
Creates a comprehensive Vale Liquidity Bridge whitepaper.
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
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
KORE_LIGHT_BLUE = colors.HexColor('#2c5282')
KORE_GOLD = colors.HexColor('#d69e2e')
KORE_GRAY = colors.HexColor('#4a5568')
KORE_VALE_ROSE = colors.HexColor('#9f1239')
KORE_VALE_DARK = colors.HexColor('#4c0519')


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


def create_rose_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_VALE_ROSE), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fff1f2')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fda4af')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_vale_liquidity_bridge_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_VALE_LIQUIDITY_BRIDGE_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("Vale Liquidity Bridge", styles['KoreTitle']))
    story.append(Paragraph("Specialized Liquidity Bridge for Vale Integration &amp; Cross-Chain Operations", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. Vale Integration Overview", "5"),
        ("3. Liquidity Bridge Architecture", "7"), ("4. Vale Token Economics", "9"),
        ("5. Liquidity Pool Design", "11"), ("6. Cross-Chain Vale Operations", "13"),
        ("7. Stablecoin Integration", "15"), ("8. Settlement &amp; Finality", "17"),
        ("9. Fee Structure &amp; Incentives", "19"), ("10. LP (Liquidity Provider) Framework", "21"),
        ("11. Risk Management", "23"), ("12. Security &amp; Monitoring", "25"),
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
         "The Vale Liquidity Bridge is a specialized liquidity bridge designed for Vale token integration "
         "within the KoreNet ecosystem. It provides dedicated liquidity pools, optimized routing, and "
         "instant settlement for Vale-denominated operations across multiple blockchains\u2014connecting "
         "Vale token holders to the full suite of KoreNet financial services including KoreSettlement, "
         "KoreBridge, KoreSafe, and KoreOne card spending.",
         [["Metric", "Value"],
          ["Bridge Type", "Specialized liquidity bridge for Vale tokens"],
          ["Supported Chains", "Ethereum, Polygon, BSC, Solana, Avalanche"],
          ["Liquidity Pools", "Vale/USDT, Vale/USDC, Vale/ETH, Vale/BTC"],
          ["Settlement Speed", "Sub-500ms via KoreBridge 2.0 protocol"],
          ["LP Incentives", "Dynamic yield for liquidity providers"],
          ["Fee Structure", "0.05% - 0.15% based on pool utilization"],
          ["Integration", "KoreSafe, KoreOne, KoreSettlement, KoreTreasury"],
          ["Governance", "Vale DAO participation for bridge parameters"]], "rose"),
        ("2. VALE INTEGRATION OVERVIEW",
         "Vale represents the utility and governance token within the Kore ecosystem. The Vale Liquidity "
         "Bridge ensures that Vale tokens can be seamlessly moved across chains, converted to fiat, "
         "used for card spending, and staked for yield\u2014all within the KoreNet infrastructure.",
         [["Integration Point", "Function", "Benefit"],
          ["KoreSafe Wallets", "Store and manage Vale across 161+ wallets", "Multi-chain custody"],
          ["KoreOne Cards", "Spend Vale at any merchant via card", "Instant fiat conversion"],
          ["KoreSettlement", "Settle Vale transactions across rails", "Multi-rail settlement"],
          ["KoreBridge", "Bridge Vale across 15+ blockchains", "Cross-chain mobility"],
          ["KoreTradeX", "Trade Vale on QFS trading engine", "Deep liquidity"],
          ["Staking", "Stake Vale for governance and yield", "Passive income"]], "table"),
        ("3. LIQUIDITY BRIDGE ARCHITECTURE",
         "The Vale Liquidity Bridge operates as a specialized extension of KoreBridge 2.0, with "
         "dedicated liquidity pools, optimized routing algorithms, and Vale-specific fee structures.",
         [["Component", "Function", "Technology"],
          ["Vale Pool Manager", "Manage dedicated Vale liquidity pools", "Concentrated liquidity AMM"],
          ["Cross-Chain Router", "Route Vale transfers across chains", "KoreBridge 2.0 protocol"],
          ["Price Oracle", "Real-time Vale pricing from KoreOracle", "Multi-source consensus"],
          ["Settlement Engine", "Atomic settlement for Vale operations", "Two-phase commit"],
          ["LP Manager", "Liquidity provider onboarding and rewards", "Yield distribution engine"],
          ["Bridge Monitor", "Real-time bridge health monitoring", "Sentinel integration"]], "rose"),
        ("4. VALE TOKEN ECONOMICS",
         "The Vale token serves multiple functions within the ecosystem including utility for service "
         "fees, governance participation, staking rewards, and liquidity provision incentives.",
         [["Function", "Mechanism", "Rate"],
          ["Service Fees", "Vale used for bridge and service fee payment", "10% fee discount"],
          ["Governance", "Vote on bridge parameters and upgrades", "1 token = 1 vote"],
          ["Staking", "Stake Vale for yield and validator rewards", "Variable APY"],
          ["LP Incentives", "Additional Vale rewards for liquidity providers", "Dynamic per pool"],
          ["Burn Mechanism", "Portion of bridge fees burned permanently", "10% of fees burned"],
          ["Treasury Reserve", "Vale held in KoreTreasury for operations", "Strategic reserve"]], "table"),
        ("5. LIQUIDITY POOL DESIGN",
         "The Vale Liquidity Bridge maintains dedicated pools for major trading pairs with concentrated "
         "liquidity design for maximum capital efficiency.",
         [["Pool", "Pair", "Fee Tier", "Target TVL"],
          ["Primary", "Vale/USDT", "0.05%", "Highest priority"],
          ["Secondary", "Vale/USDC", "0.05%", "High priority"],
          ["Crypto Pair", "Vale/ETH", "0.10%", "Medium priority"],
          ["BTC Pair", "Vale/BTC", "0.10%", "Medium priority"],
          ["Cross-Chain", "Vale/wVale (wrapped)", "0.01%", "Bridge operations"],
          ["Stablecoin", "Vale/DAI", "0.05%", "DeFi integration"]], "rose"),
        ("6. CROSS-CHAIN VALE OPERATIONS",
         "Vale tokens can be bridged across all supported chains using the Vale Liquidity Bridge, "
         "maintaining consistent token properties and full fungibility.",
         [["Operation", "Source", "Destination", "Method"],
          ["ETH -> Polygon", "Ethereum Vale", "Polygon Vale", "Lock-and-mint"],
          ["Polygon -> BSC", "Polygon Vale", "BSC Vale", "Burn-and-mint"],
          ["Any -> Solana", "EVM chains", "Solana Vale", "Lock-and-mint"],
          ["Fiat -> Vale", "Bank account", "Any chain Vale", "KoreSettlement + mint"],
          ["Vale -> Fiat", "Any chain Vale", "Bank account", "Burn + KoreSettlement"],
          ["Vale -> Card", "Any chain Vale", "KoreOne card balance", "Bridge + card load"]], "table"),
        ("7. STABLECOIN INTEGRATION",
         "The Vale Liquidity Bridge provides seamless integration with major stablecoins for "
         "on/off ramp operations and stable value storage.",
         [["Stablecoin", "Integration", "Pool"],
          ["USDT", "Direct swap pool with deep liquidity", "Vale/USDT primary pool"],
          ["USDC", "Direct swap pool with institutional backing", "Vale/USDC secondary pool"],
          ["DAI", "Decentralized stablecoin integration", "Vale/DAI pool"],
          ["BUSD", "BSC-native stablecoin pairing", "Vale/BUSD on BSC"],
          ["Vale-Stable", "Vale-pegged stablecoin (1:1 USD)", "Dedicated redemption pool"],
          ["CBDC", "Central bank digital currency integration", "Future CBDC pools"]], "rose"),
        ("8. SETTLEMENT &amp; FINALITY",
         "All Vale bridge operations achieve cryptographic finality through the KoreBridge 2.0 "
         "atomic settlement protocol with LICK-signed evidence.",
         [["Settlement Phase", "Action", "Evidence"],
          ["Initiation", "User submits Vale bridge request", "Request hash, LICK signature"],
          ["Locking", "Vale locked in source chain escrow", "Lock transaction hash"],
          ["Validation", "Validator consensus on lock proof", "2/3 validator attestations"],
          ["Minting/Release", "Vale minted or released on destination", "Mint/release transaction hash"],
          ["Confirmation", "Bridge completion confirmed", "Confirmation hash, LICK signature"],
          ["Ledger Entry", "KoreLedger entry for audit trail", "Ledger entry with LICK chain"]], "table"),
        ("9. FEE STRUCTURE &amp; INCENTIVES",
         "The Vale Liquidity Bridge uses a dynamic fee model designed to incentivize liquidity "
         "provision and maintain efficient pool utilization.",
         [["Fee Type", "Rate", "Distribution"],
          ["Bridge Fee", "0.05% - 0.15%", "70% to LPs, 20% to treasury, 10% burned"],
          ["Gas Subsidy", "Up to 50% gas subsidy for Vale holders", "From bridge revenue"],
          ["LP Yield", "Variable APY based on pool utilization", "Continuous distribution"],
          ["Staking Bonus", "Extra yield for Vale stakers providing LP", "Weekly distribution"],
          ["Volume Discount", "Up to 40% fee reduction for high volume", "30-day rolling calculation"],
          ["Referral Bonus", "0.01% of referred volume", "Monthly payout"]], "rose"),
        ("10. LP (LIQUIDITY PROVIDER) FRAMEWORK",
         "The LP framework enables users to provide liquidity to Vale pools and earn proportional "
         "fees and Vale token rewards.",
         [["LP Feature", "Description", "Benefit"],
          ["Concentrated LP", "Provide liquidity in specific price ranges", "Higher capital efficiency"],
          ["Auto-Compound", "Automatically reinvest earned fees", "Compound returns"],
          ["Impermanent Loss Protection", "Insurance against IL for long-term LPs", "Risk reduction"],
          ["Multi-Pool", "Provide liquidity across multiple pools", "Diversified returns"],
          ["LP NFT", "NFT representing LP position with metadata", "Position management"],
          ["Emergency Exit", "Quick exit with minimal slippage guarantee", "Liquidity assurance"]], "table"),
        ("11. RISK MANAGEMENT",
         "The Vale Liquidity Bridge implements comprehensive risk management including circuit "
         "breakers, rate limiting, and continuous monitoring.",
         [["Risk Type", "Control", "Response"],
          ["Liquidity Risk", "Minimum pool depth requirements", "Pause bridge if below threshold"],
          ["Price Risk", "Oracle deviation circuit breakers", "Halt on 10%+ price deviation"],
          ["Smart Contract Risk", "Regular audits, bug bounty program", "Emergency pause capability"],
          ["Validator Risk", "2/3 consensus with economic penalties", "Slashing for malicious behavior"],
          ["Volume Risk", "Maximum bridge volume per time window", "Rate limiting"],
          ["Concentration Risk", "Maximum single-user pool share", "LP concentration limits"]], "rose"),
        ("12. SECURITY &amp; MONITORING",
         "Sentinel provides 24/7 monitoring of all Vale bridge operations with AI-powered anomaly "
         "detection and real-time alerting.",
         [["Security Layer", "Technology", "Coverage"],
          ["Sentinel OmniView", "Real-time bridge monitoring dashboard", "All bridge operations"],
          ["Anomaly Detection", "ML-based unusual pattern detection", "Transaction patterns"],
          ["Smart Contract Guard", "Automated contract state verification", "All bridge contracts"],
          ["Validator Monitoring", "Validator health and behavior tracking", "21 validators"],
          ["Oracle Guard", "Price feed integrity verification", "KoreOracle integration"],
          ["Emergency Response", "Automated circuit breakers + manual override", "Crisis response"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "Vale Liquidity Bridge APIs for bridge operations, pool management, and LP interaction.",
         [["Endpoint", "Method", "Description"],
          ["/api/vale-bridge/transfer", "POST", "Initiate Vale bridge transfer"],
          ["/api/vale-bridge/quote", "POST", "Get bridge fee quote"],
          ["/api/vale-bridge/pools", "GET", "Get all Vale liquidity pool data"],
          ["/api/vale-bridge/lp/deposit", "POST", "Deposit liquidity to Vale pool"],
          ["/api/vale-bridge/lp/withdraw", "POST", "Withdraw liquidity from pool"],
          ["/api/vale-bridge/lp/rewards", "GET", "Get LP rewards and yield data"],
          ["/api/vale-bridge/staking/stake", "POST", "Stake Vale tokens"],
          ["/api/vale-bridge/governance/vote", "POST", "Submit governance vote"]], "rose"),
        ("14. COMPLIANCE &amp; REGULATORY",
         "All Vale bridge operations comply with KoreCompliance regulatory framework including "
         "AML/KYC verification and FATF travel rule for cross-chain transfers.",
         [["Regulation", "Requirement", "Implementation"],
          ["AML/KYC", "Identity verification for all bridge users", "KoreID integration"],
          ["FATF Travel Rule", "Originator/beneficiary data for transfers", "Automatic data inclusion"],
          ["MiCA", "EU crypto-asset regulation compliance", "MiCA module"],
          ["Tax Reporting", "Transaction reporting for tax purposes", "Per-jurisdiction reporting"],
          ["Sanctions", "Wallet address sanctions screening", "Real-time OFAC/EU screening"],
          ["Token Classification", "Regulatory classification of Vale token", "Utility token framework"]], "table"),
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
        ts = create_rose_table_style() if style_type == "rose" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "The Vale Liquidity Bridge provides the dedicated cross-chain infrastructure for Vale token "
            "operations within the KoreNet ecosystem. By combining concentrated liquidity pools, atomic "
            "settlement, and deep KoreNet integration, the bridge ensures Vale holders have seamless "
            "access to all financial services across multiple blockchains.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "ZK-proof bridge verification for trustless Vale transfers"],
        ["Phase 2", "Q2 2026", "Vale CBDC integration corridors"],
        ["Phase 3", "Q3 2026", "Automated market-making with AI optimization"],
        ["Phase 4", "Q4 2026", "Cross-chain Vale governance with snapshot voting"],
        ["Phase 5", "Q1 2027", "Quantum-resistant Vale bridge signatures"],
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
    generate_vale_liquidity_bridge_whitepaper()
