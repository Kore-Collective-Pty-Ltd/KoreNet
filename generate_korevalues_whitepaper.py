#!/usr/bin/env python3
"""
Generate Kore Branded KoreValues Whitepaper PDF
=================================================
Creates a comprehensive KoreValues - Asset Valuation & Market Data Platform whitepaper.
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
KORE_VALUES_CYAN = colors.HexColor('#0e7490')
KORE_VALUES_DARK = colors.HexColor('#083344')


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


def create_cyan_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_VALUES_CYAN), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecfeff')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#67e8f9')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_korevalues_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREVALUES_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreValues", styles['KoreTitle']))
    story.append(Paragraph("Asset Valuation, Exchange Rates &amp; Portfolio Pricing Platform", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. The Valuation Challenge", "5"),
        ("3. KoreValues Architecture", "7"), ("4. Exchange Rate Engine", "9"),
        ("5. Price Feed Integration", "11"), ("6. Portfolio Valuation Engine", "13"),
        ("7. Mark-to-Market Service", "15"), ("8. NAV Calculation Engine", "17"),
        ("9. Yield Curve Construction", "19"), ("10. Risk Factor Generation", "21"),
        ("11. Historical Data &amp; Analytics", "23"), ("12. gRPC Service Interface", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Integration with KoreNet", "29"),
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
         "KoreValues is the asset valuation and market data platform operating at https://values.korenet.cloud "
         "(gRPC). It provides real-time exchange rates, portfolio valuation, mark-to-market calculations, "
         "NAV computation, yield curve construction, and risk factor generation\u2014serving as the "
         "canonical valuation engine for the entire KoreNet ecosystem.",
         [["Metric", "Value"],
          ["Endpoint", "https://values.korenet.cloud (gRPC)"],
          ["Exchange Rate Pairs", "150+ fiat currencies, 500+ crypto tokens"],
          ["Portfolio Valuation", "Real-time multi-asset portfolio pricing"],
          ["NAV Calculation", "Continuous NAV for all managed funds"],
          ["Yield Curves", "Sovereign and corporate yield curve construction"],
          ["Risk Factors", "VaR, CVaR, Greeks, sensitivity analysis"],
          ["Update Frequency", "Sub-second for FX, real-time for crypto"],
          ["Data Source", "KoreOracle consensus-validated prices"]], "cyan"),
        ("2. THE VALUATION CHALLENGE",
         "Accurate real-time valuation across multiple asset classes is critical for financial operations. "
         "Traditional valuation systems struggle with crypto assets, cross-asset correlations, and the "
         "speed required for modern settlement operations.",
         [["Challenge", "Impact", "KoreValues Solution"],
          ["Multi-Asset Complexity", "Different pricing models per asset class", "Unified valuation framework"],
          ["Real-Time Requirements", "Stale valuations cause settlement errors", "Sub-second updates"],
          ["Cross-Currency", "FX conversion accuracy for global operations", "KoreOracle institutional rates"],
          ["Historical Data", "Backtesting and risk model calibration", "TimescaleDB nanosecond history"],
          ["Regulatory Reporting", "Consistent valuations for regulatory reports", "Auditable, LICK-signed"],
          ["Portfolio Analytics", "Complex portfolio risk and return analysis", "Real-time analytics engine"]], "table"),
        ("3. KOREVALUES ARCHITECTURE",
         "KoreValues implements a high-performance gRPC service architecture optimized for low-latency "
         "valuation delivery. The gRPC interface enables streaming valuations to consumers.",
         [["Component", "Technology", "Function"],
          ["gRPC Server", "Protocol Buffers + gRPC", "High-performance valuation delivery"],
          ["Valuation Engine", "Multi-model pricing", "Asset-class-specific pricing models"],
          ["Rate Engine", "Real-time FX engine", "150+ currency pair management"],
          ["NAV Calculator", "Continuous NAV", "Fund-level NAV computation"],
          ["Risk Engine", "Risk factor generation", "VaR, CVaR, sensitivities"],
          ["Data Store", "TimescaleDB", "Nanosecond historical data"]], "cyan"),
        ("4. EXCHANGE RATE ENGINE",
         "The exchange rate engine manages real-time rates for 150+ fiat currencies and 500+ crypto tokens, "
         "consuming consensus-validated prices from KoreOracle and applying cross-rate triangulation.",
         [["Rate Type", "Source", "Update Frequency"],
          ["G10 FX Majors", "KoreOracle (ECB, interbank)", "1-second intervals"],
          ["EM Currencies", "KoreOracle (central banks, Reuters)", "5-second intervals"],
          ["Crypto/Fiat", "KoreOracle (exchange aggregation)", "100ms intervals"],
          ["Cross Rates", "Triangulation engine", "On-demand calculation"],
          ["Stablecoin Rates", "KoreOracle (on-chain + exchange)", "100ms intervals"],
          ["Forward Rates", "Interest rate parity model", "Hourly recalculation"]], "table"),
        ("5. PRICE FEED INTEGRATION",
         "KoreValues consumes price feeds exclusively from KoreOracle, ensuring all valuations are based "
         "on consensus-validated, LICK-attested market data.",
         [["Feed", "Asset Class", "Valuation Model"],
          ["Spot FX", "Fiat currency pairs", "Mid-market rate"],
          ["Crypto Spot", "Cryptocurrency tokens", "VWAP from top exchanges"],
          ["Bond Yields", "Sovereign and corporate bonds", "Yield-to-maturity pricing"],
          ["Commodities", "Precious metals, energy, agriculture", "Spot and futures"],
          ["Derivatives", "Options, futures, swaps", "Black-Scholes, binomial"],
          ["Real Estate", "Tokenized real estate assets", "Appraisal-based NAV"]], "cyan"),
        ("6. PORTFOLIO VALUATION ENGINE",
         "The portfolio valuation engine provides real-time multi-asset portfolio pricing with "
         "attribution analysis, performance measurement, and benchmark comparison.",
         [["Feature", "Description", "Output"],
          ["Position Valuation", "Real-time mark-to-market for all positions", "Per-position P&L"],
          ["Portfolio NAV", "Aggregate portfolio net asset value", "Total NAV + per-fund NAV"],
          ["Attribution", "Performance attribution by asset class, region, currency", "Attribution report"],
          ["Benchmark", "Performance vs benchmark comparison", "Tracking error, alpha, beta"],
          ["Currency Effect", "FX impact on portfolio returns", "Currency attribution"],
          ["Risk Decomposition", "Risk contribution by position and factor", "Risk budget report"]], "table"),
        ("7. MARK-TO-MARKET SERVICE",
         "The mark-to-market service provides continuous position revaluation using current market prices "
         "from KoreOracle. All MTM calculations are LICK-signed for audit purposes.",
         [["MTM Feature", "Frequency", "Scope"],
          ["Continuous MTM", "Real-time for trading positions", "All active positions"],
          ["End-of-Day MTM", "Daily official valuations at market close", "All positions"],
          ["Intraday MTM", "Periodic snapshots during trading hours", "Risk reporting positions"],
          ["Historical MTM", "Point-in-time historical valuations", "Audit and backtesting"],
          ["Hypothetical MTM", "What-if scenario valuations", "Stress testing"],
          ["Multi-Currency MTM", "MTM in multiple reporting currencies", "Regulatory reporting"]], "cyan"),
        ("8. NAV CALCULATION ENGINE",
         "The NAV calculation engine computes continuous net asset values for all managed funds, pools, "
         "and investment vehicles within the KoreNet ecosystem.",
         [["NAV Type", "Calculation", "Frequency"],
          ["Fund NAV", "Total assets - total liabilities / units", "Continuous"],
          ["Pool NAV", "Liquidity pool total value with LP token pricing", "Real-time"],
          ["ETF iNAV", "Indicative NAV for traded funds", "Every 15 seconds"],
          ["Bond Fund NAV", "Accrued interest + mark-to-market", "Daily"],
          ["Stablecoin NAV", "Reserve assets / tokens outstanding", "Real-time"],
          ["Multi-Asset NAV", "Cross-asset-class fund valuation", "Continuous"]], "table"),
        ("9. YIELD CURVE CONSTRUCTION",
         "KoreValues constructs sovereign and corporate yield curves for bond pricing, interest rate "
         "risk management, and forward rate calculation.",
         [["Curve Type", "Instruments", "Method"],
          ["Sovereign (US)", "Treasuries, TIPS, Fed Funds", "Cubic spline interpolation"],
          ["Sovereign (UK)", "Gilts, SONIA", "Nelson-Siegel-Svensson"],
          ["Sovereign (SA)", "SA Government Bonds, JIBAR", "Cubic spline"],
          ["Corporate (IG)", "Investment grade corporate bonds", "Z-spread over sovereign"],
          ["Corporate (HY)", "High yield corporate bonds", "OAS spread model"],
          ["Swap Curve", "Interest rate swaps", "Bootstrap from swap rates"]], "cyan"),
        ("10. RISK FACTOR GENERATION",
         "The risk factor engine generates risk metrics for portfolio risk management, regulatory "
         "capital calculation, and stress testing.",
         [["Risk Metric", "Method", "Confidence"],
          ["VaR (Historical)", "Historical simulation with 500-day window", "95% and 99%"],
          ["VaR (Parametric)", "Variance-covariance with GARCH volatility", "95% and 99%"],
          ["CVaR", "Expected shortfall beyond VaR threshold", "95% and 99%"],
          ["Greeks", "Delta, gamma, vega, theta for derivatives", "Real-time"],
          ["Duration/DV01", "Interest rate sensitivity for bonds", "Per-position"],
          ["Stress Scenarios", "Historical and hypothetical stress tests", "Custom scenarios"]], "table"),
        ("11. HISTORICAL DATA &amp; ANALYTICS",
         "KoreValues maintains comprehensive historical market data in TimescaleDB with nanosecond "
         "precision for backtesting, regulatory reporting, and analytics.",
         [["Data Type", "History", "Granularity"],
          ["FX Rates", "10+ years", "Tick-level to daily"],
          ["Crypto Prices", "Full history per token", "Sub-second to daily"],
          ["Bond Yields", "20+ years for sovereigns", "Daily"],
          ["Commodity Prices", "10+ years", "Intraday to daily"],
          ["Portfolio NAV", "Full fund history", "Continuous"],
          ["Risk Factors", "5+ years", "Daily"]], "cyan"),
        ("12. gRPC SERVICE INTERFACE",
         "KoreValues exposes its primary interface via gRPC for high-performance, low-latency "
         "communication with all KoreNet services.",
         [["gRPC Service", "Method", "Description"],
          ["ValuationService", "GetRate", "Get exchange rate for currency pair"],
          ["ValuationService", "StreamRates", "Stream real-time rate updates"],
          ["PortfolioService", "GetNAV", "Get portfolio NAV"],
          ["PortfolioService", "StreamNAV", "Stream continuous NAV updates"],
          ["RiskService", "GetVaR", "Get VaR calculation for portfolio"],
          ["YieldService", "GetCurve", "Get yield curve for specified tenor"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "REST API endpoints supplement the gRPC interface for broader client compatibility.",
         [["Endpoint", "Method", "Description"],
          ["/api/values/rates/{pair}", "GET", "Get exchange rate for pair"],
          ["/api/values/rates/bulk", "POST", "Get rates for multiple pairs"],
          ["/api/values/portfolio/{id}/nav", "GET", "Get portfolio NAV"],
          ["/api/values/portfolio/{id}/mtm", "GET", "Get mark-to-market valuations"],
          ["/api/values/risk/{id}/var", "GET", "Get VaR for portfolio"],
          ["/api/values/yields/{curve}", "GET", "Get yield curve data"],
          ["/api/values/history/{pair}", "GET", "Get historical rate data"],
          ["/api/values/analytics/attribution", "POST", "Run performance attribution"]], "cyan"),
        ("14. INTEGRATION WITH KORENET",
         "KoreValues serves as the canonical valuation source for the entire KoreNet ecosystem.",
         [["Service", "Values Usage", "Protocol"],
          ["KoreTreasury", "Position valuation, risk metrics", "gRPC streaming"],
          ["KoreSettlement", "FX conversion rates for settlement", "gRPC unary"],
          ["KoreBridge", "Cross-chain asset pricing", "gRPC unary"],
          ["KoreOne", "Card balance valuation in multiple currencies", "gRPC unary"],
          ["Bond Portal", "Bond pricing, yield curves", "gRPC streaming"],
          ["KoreSafe", "Wallet portfolio valuation", "gRPC streaming"]], "table"),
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
        else:
            cw = [2*inch, 2*inch, 2*inch]
        ts = create_cyan_table_style() if style_type == "cyan" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreValues delivers institutional-grade asset valuation and market data services via "
            "high-performance gRPC. As the canonical pricing engine for KoreNet, it ensures every "
            "valuation decision is based on consensus-validated, LICK-attested market data.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "AI-powered valuation models for illiquid assets"],
        ["Phase 2", "Q2 2026", "Real-time collateral revaluation engine"],
        ["Phase 3", "Q3 2026", "CBDC valuation integration"],
        ["Phase 4", "Q4 2026", "Decentralized valuation consensus network"],
        ["Phase 5", "Q1 2027", "Quantum-resistant valuation attestation"],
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
    generate_korevalues_whitepaper()
