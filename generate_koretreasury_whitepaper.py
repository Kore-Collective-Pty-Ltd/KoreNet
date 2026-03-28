#!/usr/bin/env python3
"""
Generate Kore Branded KoreTreasury Whitepaper PDF
==================================================
Creates a comprehensive KoreTreasury - Treasury Management System whitepaper.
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
KORE_TREASURY_EMERALD = colors.HexColor('#065f46')
KORE_TREASURY_DARK = colors.HexColor('#022c22')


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


def create_emerald_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_TREASURY_EMERALD), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecfdf5')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#6ee7b7')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_koretreasury_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KORETREASURY_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreTreasury", styles['KoreTitle']))
    story.append(Paragraph("Enterprise Treasury Management &amp; Liquidity Operations Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("UNIFIED FUND MANAGEMENT | LIQUIDITY OPERATIONS | RISK CONTROL", styles['SectionHeader']))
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
        ("1. Executive Summary", "3"), ("2. Treasury Challenges in Digital Finance", "5"),
        ("3. KoreTreasury Architecture", "7"), ("4. Fund Management Operations", "9"),
        ("5. Liquidity Pool Management", "11"), ("6. Cash Flow Forecasting", "13"),
        ("7. Multi-Currency Position Management", "15"), ("8. Investment Portfolio Engine", "17"),
        ("9. Risk Management Framework", "19"), ("10. Infinity &amp; Treasury Pull Operations", "21"),
        ("11. Reporting &amp; Analytics", "23"), ("12. Integration with KoreNet Services", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Compliance &amp; Regulatory", "29"),
        ("15. Conclusion &amp; Roadmap", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    # Section 1
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("1. EXECUTIVE SUMMARY", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreTreasury is the enterprise treasury management platform operating at "
            "https://treasury.korenet.cloud, providing unified fund management, liquidity operations, "
            "and risk control across the entire KoreNet ecosystem. It manages multi-currency positions, "
            "liquidity pools, investment portfolios, and cash flow forecasting\u2014serving as the "
            "financial nerve center for all Kore Collective operations.", styles['KoreBody']),
        Paragraph('"Master every fund. Control every flow. Optimize every position."', styles['Quote']),
    ]))
    metrics_data = [
        ["Metric", "Value"],
        ["Managed Currencies", "150+ fiat, 500+ crypto tokens"],
        ["Liquidity Pools", "50+ managed pools across all asset classes"],
        ["Treasury Endpoint", "https://treasury.korenet.cloud"],
        ["Cash Flow Forecast", "AI-powered 90-day rolling forecast"],
        ["Risk Models", "VaR, CVaR, stress testing, scenario analysis"],
        ["Integration Points", "KoreVault, KoreSettlement, KoreBridge, KoreOracle"],
        ["Reporting", "Real-time dashboards + automated regulatory reports"],
        ["Fund Operations", "Infinity Pull, Treasury Pull, Rebalancing, Sweep"],
    ]
    metrics_table = Table(wrap_cells(metrics_data, styles), colWidths=[2.5*inch, 3.5*inch])
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("2. TREASURY CHALLENGES IN DIGITAL FINANCE", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "Modern treasury operations face unprecedented complexity with the convergence of traditional "
            "finance and digital assets. Managing liquidity across fiat currencies, cryptocurrencies, "
            "stablecoins, and tokenized assets requires a unified platform that bridges both worlds.", styles['KoreBody']),
    ]))
    challenges = [
        "Multi-Asset Complexity: Managing positions across fiat, crypto, stablecoins, and tokenized assets simultaneously",
        "Liquidity Fragmentation: Liquidity scattered across banks, exchanges, vaults, and DeFi protocols",
        "24/7 Markets: Crypto markets never close, requiring continuous treasury monitoring and management",
        "Regulatory Divergence: Different regulatory requirements for fiat and crypto treasury operations",
        "FX Volatility: Managing exposure across 150+ currencies with real-time position tracking",
        "Counterparty Risk: Monitoring counterparty exposure across traditional and crypto counterparties",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # Sections 3-15
    for section_num, (title, content, table_data, table_style_fn) in enumerate([
        ("3. KORETREASURY ARCHITECTURE", "KoreTreasury implements a modular architecture with dedicated engines for fund management, liquidity operations, risk calculation, and reporting. Each engine operates independently while sharing a unified position database and event bus.",
         [["Layer", "Component", "Function"],
          ["Position Engine", "Multi-Currency Tracker", "Real-time position tracking across all asset classes"],
          ["Liquidity Engine", "Pool Manager", "Manage liquidity pools, sweeps, and rebalancing operations"],
          ["Risk Engine", "Risk Calculator", "VaR, CVaR, stress testing, and limit monitoring"],
          ["Forecast Engine", "AI Forecaster", "ML-powered cash flow and liquidity demand forecasting"],
          ["Reporting Engine", "Dashboard + Reports", "Real-time dashboards and automated regulatory reports"],
          ["Operations Engine", "Fund Operations", "Infinity Pull, Treasury Pull, sweep, and transfer operations"]], "emerald"),
        ("4. FUND MANAGEMENT OPERATIONS", "The fund management module provides comprehensive control over all treasury fund operations including allocations, transfers, sweeps, and rebalancing across multiple accounts and asset classes.",
         [["Operation", "Description", "Frequency"],
          ["Fund Allocation", "Allocate funds to specific purposes, accounts, or pools", "On-demand"],
          ["Sweep Operations", "Automatic sweep of excess balances to investment accounts", "Daily / Hourly"],
          ["Rebalancing", "Rebalance portfolio to target allocations across asset classes", "Weekly / Triggered"],
          ["Inter-Account Transfer", "Move funds between internal accounts with full audit trail", "On-demand"],
          ["External Funding", "Process incoming and outgoing external fund transfers", "Real-time"],
          ["Reserve Management", "Maintain minimum reserves per currency and account type", "Continuous"]], "table"),
        ("5. LIQUIDITY POOL MANAGEMENT", "KoreTreasury manages 50+ liquidity pools across the ecosystem, ensuring adequate liquidity for settlements, bridge operations, card funding, and escrow releases.",
         [["Pool Type", "Purpose", "Rebalancing"],
          ["Settlement Pool", "Fund settlement operations across all rails", "Continuous"],
          ["Bridge Liquidity", "Provide liquidity for KoreBridge cross-chain swaps", "Hourly"],
          ["Card Funding Pool", "Pre-fund KoreOne card operations", "Daily"],
          ["Escrow Reserve", "Reserve for KESF escrow settlement releases", "On-demand"],
          ["Stablecoin Reserve", "1:1 backing for stablecoin operations", "Continuous"],
          ["Emergency Fund", "Emergency liquidity for crisis operations", "Weekly review"]], "emerald"),
        ("6. CASH FLOW FORECASTING", "The AI-powered cash flow forecasting engine provides 90-day rolling forecasts for all currencies and asset classes, enabling proactive liquidity management.",
         [["Forecast Model", "Horizon", "Accuracy"],
          ["Short-Term (1-7 days)", "Daily granularity", "95%+ accuracy"],
          ["Medium-Term (8-30 days)", "Weekly granularity", "90%+ accuracy"],
          ["Long-Term (31-90 days)", "Monthly granularity", "85%+ accuracy"],
          ["Settlement Forecast", "Predicted settlement volumes per rail", "92% accuracy"],
          ["FX Demand Forecast", "Currency conversion demand prediction", "88% accuracy"],
          ["Seasonal Adjustment", "Holiday, month-end, quarter-end patterns", "Automatic detection"]], "table"),
        ("7. MULTI-CURRENCY POSITION MANAGEMENT", "The position management engine tracks real-time positions across 150+ fiat currencies and 500+ crypto tokens with automatic mark-to-market using KoreOracle prices.",
         [["Position Type", "Tracking", "Valuation Source"],
          ["Fiat Balances", "Real-time per-currency balance tracking", "KoreOracle FX rates"],
          ["Crypto Holdings", "Multi-chain balance aggregation", "KoreOracle crypto prices"],
          ["Stablecoin Reserves", "1:1 peg monitoring with deviation alerts", "On-chain + KoreOracle"],
          ["Bond Portfolio", "Mark-to-market with yield curve pricing", "KoreOracle bond yields"],
          ["Nostro/Vostro", "Correspondent bank position tracking", "Bank statement reconciliation"],
          ["Escrow Positions", "Locked funds in KoreVault escrow", "KoreVault integration"]], "emerald"),
        ("8. INVESTMENT PORTFOLIO ENGINE", "The investment portfolio engine manages treasury investments across money market instruments, government bonds, corporate bonds, and short-term crypto yield strategies.",
         [["Asset Class", "Instruments", "Risk Profile"],
          ["Money Market", "T-Bills, commercial paper, repos", "Ultra-low risk"],
          ["Government Bonds", "US Treasuries, UK Gilts, SA Bonds", "Low risk"],
          ["Corporate Bonds", "Investment grade corporate debt", "Low-Medium risk"],
          ["Stablecoin Yield", "DeFi lending, liquidity provision", "Medium risk"],
          ["Structured Products", "Crypto-backed structured notes", "Medium-High risk"],
          ["Cash Equivalents", "Bank deposits, money market funds", "Ultra-low risk"]], "table"),
        ("9. RISK MANAGEMENT FRAMEWORK", "KoreTreasury implements a comprehensive risk management framework covering market risk, credit risk, liquidity risk, and operational risk across all treasury operations.",
         [["Risk Type", "Measurement", "Mitigation"],
          ["Market Risk", "VaR (99% confidence, 1-day), Stress Testing", "Position limits, hedging"],
          ["Credit Risk", "Counterparty exposure, credit ratings", "Exposure limits, diversification"],
          ["Liquidity Risk", "Liquidity Coverage Ratio (LCR), NSFR", "Reserve requirements, stress buffers"],
          ["FX Risk", "Currency exposure, correlation analysis", "Natural hedging, forward contracts"],
          ["Operational Risk", "Loss event tracking, scenario analysis", "Controls, insurance, BCP"],
          ["Concentration Risk", "Single counterparty/currency exposure", "Diversification limits"]], "emerald"),
        ("10. INFINITY &amp; TREASURY PULL OPERATIONS", "Infinity Pull and Treasury Pull are proprietary fund mobilization operations that enable rapid liquidity injection from designated funding sources into the KoreNet ecosystem.",
         [["Operation", "Description", "Use Case"],
          ["Infinity Pull", "Pull liquidity from Infinity funding sources", "Emergency liquidity injection"],
          ["Treasury Pull", "Pull funds from treasury reserve accounts", "Scheduled fund mobilization"],
          ["Vault Pull", "Release funds from KoreVault master vault", "Escrow and settlement funding"],
          ["Bridge Pull", "Pull liquidity into bridge pools from reserves", "Cross-chain liquidity"],
          ["Card Pull", "Fund KoreOne card pools from treasury", "Card loading operations"],
          ["Emergency Pull", "Crisis-triggered fund mobilization", "Frontliners crisis response"]], "table"),
        ("11. REPORTING &amp; ANALYTICS", "Real-time dashboards and automated reports provide complete visibility into treasury positions, performance, and compliance status.",
         [["Report", "Frequency", "Recipients"],
          ["Daily Position Report", "Daily at 00:00 UTC", "Treasury team, CFO"],
          ["Liquidity Dashboard", "Real-time", "Treasury operations, Risk"],
          ["Risk Report (VaR)", "Daily + ad-hoc", "Risk committee, Compliance"],
          ["Regulatory Report", "Monthly/Quarterly", "Regulators, Auditors"],
          ["Performance Attribution", "Weekly", "Portfolio managers, CIO"],
          ["Cash Flow Forecast", "Daily refresh", "Treasury, Finance"]], "emerald"),
        ("12. INTEGRATION WITH KORENET SERVICES", "KoreTreasury integrates with every major KoreNet service to provide unified treasury operations across the ecosystem.",
         [["Service", "Integration", "Data Flow"],
          ["KoreVault", "Vault balance management and escrow operations", "Bi-directional"],
          ["KoreSettlement", "Settlement funding and liquidity provision", "Treasury -> Settlement"],
          ["KoreBridge", "Bridge liquidity pool funding and rebalancing", "Treasury -> Bridge"],
          ["KoreOracle", "Real-time pricing for position valuation", "Oracle -> Treasury"],
          ["KoreLedger", "Ledger entries for all treasury operations", "Treasury -> Ledger"],
          ["KoreOne", "Card pool funding and limit management", "Treasury -> Card"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS", "KoreTreasury exposes a comprehensive API for treasury operations, position queries, and reporting.",
         [["Endpoint", "Method", "Description"],
          ["/api/treasury/positions", "GET", "Get all current positions by currency"],
          ["/api/treasury/positions/{currency}", "GET", "Get position for specific currency"],
          ["/api/treasury/liquidity/pools", "GET", "Get all liquidity pool balances"],
          ["/api/treasury/operations/pull", "POST", "Execute Infinity/Treasury Pull operation"],
          ["/api/treasury/forecast", "GET", "Get cash flow forecast"],
          ["/api/treasury/risk/var", "GET", "Get current VaR calculations"],
          ["/api/treasury/reports/{type}", "GET", "Generate specific report type"],
          ["/api/treasury/sweep", "POST", "Execute sweep operation"]], "emerald"),
        ("14. COMPLIANCE &amp; REGULATORY", "KoreTreasury maintains full compliance with treasury management regulations including Basel III LCR/NSFR requirements.",
         [["Regulation", "Requirement", "KoreTreasury Support"],
          ["Basel III LCR", "Maintain adequate high-quality liquid assets", "Real-time LCR monitoring"],
          ["Basel III NSFR", "Stable funding ratio above 100%", "NSFR calculation and reporting"],
          ["IFRS 9", "Financial instrument classification and measurement", "Automated IFRS 9 reporting"],
          ["SOX", "Internal controls over financial reporting", "Full audit trail and controls"],
          ["MiFID II", "Best execution for treasury investments", "KoreOracle price verification"],
          ["Local Regulations", "Country-specific treasury requirements", "Configurable per jurisdiction"]], "table"),
    ], start=3):
        story.append(PageBreak())
        story.append(KeepTogether([
            Paragraph(title.upper() if not title[0].isdigit() else title, styles['SectionHeader']),
            Spacer(1, 0.2*inch),
            Paragraph(content, styles['KoreBody']),
        ]))
        ts = create_emerald_table_style() if table_style_fn == "emerald" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=[2*inch, 2*inch, 2*inch])
        t.setStyle(ts)
        story.append(t)

    # Section 15
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreTreasury delivers enterprise-grade treasury management for the digital finance era. "
            "By unifying fiat and crypto treasury operations under a single platform with AI-powered "
            "forecasting, comprehensive risk management, and real-time position tracking, KoreTreasury "
            "enables the Kore Collective to optimize every financial resource across the ecosystem.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "AI-powered dynamic rebalancing with reinforcement learning"],
        ["Phase 2", "Q2 2026", "CBDC treasury integration (Digital Rand, Digital Euro)"],
        ["Phase 3", "Q3 2026", "Quantum-secured treasury vault with HSM cluster"],
        ["Phase 4", "Q4 2026", "Automated DeFi yield optimization engine"],
        ["Phase 5", "Q1 2027", "Cross-border treasury pooling with real-time netting"],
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
    generate_koretreasury_whitepaper()
