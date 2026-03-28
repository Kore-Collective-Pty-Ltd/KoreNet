#!/usr/bin/env python3
"""
Generate Kore Branded KoreOne Whitepaper PDF
==============================================
Creates a comprehensive KoreOne - Premium Card Issuance Platform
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
KORE_BLACK = colors.HexColor('#1a202c')
KORE_PLATINUM = colors.HexColor('#718096')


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
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_black_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BLACK), ('TEXTCOLOR', (0, 0), (-1, 0), KORE_GOLD),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_koreone_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREONE_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreOne", styles['KoreTitle']))
    story.append(Paragraph("Premium Card Issuance &amp; Digital Banking Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("THE KOREONE BLACK CARD. UNLIMITED. BORDERLESS.", styles['SectionHeader']))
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
        ("1. Executive Summary", "3"), ("2. The Challenge: Premium Digital Banking", "5"),
        ("3. KoreOne Vision &amp; Architecture", "7"), ("4. KoreOne Black Card Program", "9"),
        ("5. Card Tiers &amp; Benefits", "11"), ("6. Card Issuance &amp; Management", "13"),
        ("7. Multi-Currency &amp; Crypto Integration", "15"), ("8. Rewards &amp; Loyalty Program", "17"),
        ("9. Concierge &amp; Premium Services", "19"), ("10. KoreVault Integration", "21"),
        ("11. API Reference &amp; Endpoints", "23"), ("12. Security &amp; Fraud Prevention", "25"),
        ("13. Performance &amp; Scalability", "27"), ("14. Deployment Architecture", "29"),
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
    story.append(Paragraph("1. EXECUTIVE SUMMARY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreOne is the premium card issuance and digital banking platform within the KoreNet "
        "ecosystem. Anchored by the KoreOne Black Card\u2014an invitation-only, unlimited, borderless "
        "payment card\u2014KoreOne bridges traditional card-based payments with the full power of "
        "KoreNet's settlement infrastructure, crypto vaults, and multi-currency capabilities.",
        styles['KoreBody']))
    story.append(Paragraph(
        "KoreOne supports a tiered card program from standard to ultra-premium, each integrated "
        "with KoreVault for crypto-backed spending, KorePay for multi-rail settlement, and "
        "KoreID for biometric-secured authentication.",
        styles['KoreBody']))
    story.append(Paragraph('"One card. Every currency. No limits. Pure prestige."', styles['Quote']))

    metrics_data = [
        ["Metric", "Value"],
        ["Card Tiers", "Standard, Gold, Platinum, Black, Ultra Black"],
        ["Card Networks", "Visa, Mastercard, UnionPay"],
        ["Currencies Supported", "50+ fiat + 9 cryptocurrencies"],
        ["Authentication", "KoreID biometric + 3DS2 + quantum signatures"],
        ["Daily Spend Limit (Black)", "Unlimited"],
        ["Crypto-Backed Spending", "Real-time conversion from KoreVault"],
        ["Rewards Program", "KorePoints with multi-tier cashback"],
        ["Card Processor", "Integrated with KoreNet CardProcessor"],
    ]
    metrics_table = Table(wrap_cells(metrics_data, styles), colWidths=[2.2*inch, 3.8*inch])
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: PREMIUM DIGITAL BANKING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "Traditional premium card programs fail to bridge the gap between fiat and digital "
        "assets, leaving high-net-worth individuals with fragmented financial experiences.",
        styles['KoreBody']))
    challenges = [
        "Fiat-Crypto Divide: No premium card seamlessly integrates fiat spending with crypto "
        "vault assets for real-time conversion at point of sale",
        "Geographic Restrictions: Traditional cards impose country-specific limits, currency "
        "restrictions, and foreign transaction fees",
        "Static Rewards: Legacy reward programs offer fixed-rate cashback without dynamic "
        "optimization or multi-asset rewards",
        "Security Gaps: Magnetic stripe and static CVV systems remain vulnerable to fraud "
        "despite chip technology improvements",
        "Exclusivity Without Utility: Many ultra-premium cards charge high annual fees but "
        "offer limited real financial utility beyond status",
        "Settlement Delays: Merchant settlements take 2-5 business days, creating float and "
        "reconciliation complexity",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # Section 3
    story.append(PageBreak())
    story.append(Paragraph("3. KOREONE VISION &amp; ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreOne integrates card issuance, processing, and management with the full KoreNet "
        "financial infrastructure\u2014creating a premium card experience backed by institutional-grade "
        "technology.",
        styles['KoreBody']))
    arch_data = [
        ["Component", "Function", "Integration"],
        ["Card Issuer", "Physical and virtual card issuance", "Visa/Mastercard network"],
        ["Card Processor", "Transaction authorization and processing", "KoreNet CardProcessor"],
        ["Crypto Engine", "Real-time crypto-to-fiat conversion", "KoreVault + FX Engine"],
        ["Rewards Engine", "Dynamic reward calculation and distribution", "KorePoints system"],
        ["Fraud Engine", "AI-powered fraud detection and prevention", "SniffSniff + Sentinel"],
        ["Concierge", "Premium lifestyle and travel services", "Partner API integrations"],
        ["Identity", "Biometric card authentication", "KoreID integration"],
    ]
    arch_table = Table(wrap_cells(arch_data, styles), colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    arch_table.setStyle(create_black_table_style())
    story.append(arch_table)

    # Section 4
    story.append(PageBreak())
    story.append(Paragraph("4. KOREONE BLACK CARD PROGRAM", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The KoreOne Black Card is the flagship product\u2014an invitation-only, unlimited payment "
        "card designed for ultra-high-net-worth individuals, institutional operators, and "
        "sovereign entities operating within the KoreNet ecosystem.",
        styles['KoreBody']))
    story.append(Paragraph("4.1 Black Card Features", styles['SubSectionHeader']))
    black_features = [
        "Unlimited Spending: No daily, monthly, or annual spending caps",
        "Multi-Currency: Spend in 50+ currencies with real-time FX at interbank rates",
        "Crypto-Backed: Spend directly from KoreVault crypto holdings with instant conversion",
        "Metal Construction: Titanium-core card with embedded NFC and quantum-secured chip",
        "Biometric Access: Fingerprint authentication for high-value transactions",
        "Dedicated Concierge: 24/7 personal concierge for travel, dining, and lifestyle",
        "Airport Lounge: Unlimited access to 1,300+ airport lounges worldwide",
        "Insurance: Comprehensive travel, purchase, and liability insurance included",
    ]
    for f in black_features:
        story.append(Paragraph(f"\u2022 {f}", styles['BulletText']))

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. CARD TIERS &amp; BENEFITS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    tier_data = [
        ["Feature", "Standard", "Gold", "Platinum", "Black"],
        ["Annual Fee", "$0", "$150", "$500", "By invitation"],
        ["Daily Limit", "$5,000", "$25,000", "$100,000", "Unlimited"],
        ["Cashback", "1%", "2%", "3%", "5%"],
        ["Crypto Spending", "Limited", "Full", "Full", "Full + OTC"],
        ["FX Markup", "1.5%", "0.5%", "0%", "0% + rebate"],
        ["Lounge Access", "None", "4 visits/year", "Unlimited", "Unlimited + guest"],
        ["Concierge", "None", "Business hours", "24/7 shared", "24/7 dedicated"],
        ["Insurance", "Basic", "Enhanced", "Premium", "Comprehensive"],
    ]
    tier_table = Table(wrap_cells(tier_data, styles), colWidths=[1.2*inch, 1.1*inch, 1.1*inch, 1.1*inch, 1.5*inch])
    tier_table.setStyle(create_black_table_style())
    story.append(tier_table)

    # Section 6
    story.append(PageBreak())
    story.append(Paragraph("6. CARD ISSUANCE &amp; MANAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreOne provides comprehensive card lifecycle management from application through "
        "issuance, activation, usage, and replacement.",
        styles['KoreBody']))
    lifecycle_data = [
        ["Stage", "Process", "Timeline"],
        ["Application", "KoreID verification, credit assessment, tier selection", "Instant (digital)"],
        ["Approval", "Automated underwriting with AI risk scoring", "&lt;60 seconds"],
        ["Issuance", "Virtual card instant, physical card production", "Instant / 5-7 days"],
        ["Activation", "Biometric activation via KoreOne app", "Instant"],
        ["Management", "PIN change, limit adjustment, card controls", "Real-time via app/API"],
        ["Replacement", "Lost/stolen card instant virtual replacement", "Instant (virtual)"],
    ]
    lifecycle_table = Table(wrap_cells(lifecycle_data, styles), colWidths=[1.2*inch, 3*inch, 1.8*inch])
    lifecycle_table.setStyle(create_table_style())
    story.append(lifecycle_table)

    # Section 7
    story.append(PageBreak())
    story.append(Paragraph("7. MULTI-CURRENCY &amp; CRYPTO INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreOne cards support spending in any currency with automatic conversion, including "
        "direct spending from cryptocurrency holdings in KoreVault.",
        styles['KoreBody']))
    crypto_data = [
        ["Asset", "Spending Method", "Conversion"],
        ["EUR, USD, GBP, ZAR, CHF", "Direct fiat settlement", "No conversion needed"],
        ["50+ other fiat currencies", "Real-time FX conversion", "Interbank rates via FX Engine"],
        ["BTC, ETH", "Auto-convert from KoreVault", "Real-time market rate"],
        ["USDT, USDC", "Stablecoin direct settlement", "1:1 fiat equivalent"],
        ["BNB, SOL, TRON", "Auto-convert from KoreVault", "Real-time market rate"],
    ]
    crypto_table = Table(wrap_cells(crypto_data, styles), colWidths=[1.8*inch, 2.2*inch, 2*inch])
    crypto_table.setStyle(create_black_table_style())
    story.append(crypto_table)

    # Section 8
    story.append(PageBreak())
    story.append(Paragraph("8. REWARDS &amp; LOYALTY PROGRAM", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The KorePoints rewards program provides dynamic, multi-asset rewards that can be "
        "redeemed across the KoreNet ecosystem.",
        styles['KoreBody']))
    rewards_data = [
        ["Reward Type", "Description", "Availability"],
        ["Cashback", "1-5% based on card tier, paid monthly", "All tiers"],
        ["KorePoints", "1 point per $1 spent, redeemable for travel/crypto", "Gold+"],
        ["Crypto Rewards", "Earn BTC/ETH on qualifying purchases", "Platinum+"],
        ["Travel Miles", "1.5x points on travel and dining", "Gold+"],
        ["Merchant Offers", "AI-curated merchant offers and discounts", "All tiers"],
        ["Referral Bonus", "Points for successful card referrals", "All tiers"],
    ]
    rewards_table = Table(wrap_cells(rewards_data, styles), colWidths=[1.3*inch, 2.7*inch, 2*inch])
    rewards_table.setStyle(create_table_style())
    story.append(rewards_table)

    # Section 9
    story.append(PageBreak())
    story.append(Paragraph("9. CONCIERGE &amp; PREMIUM SERVICES", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    concierge_data = [
        ["Service", "Description", "Tier"],
        ["Personal Concierge", "24/7 dedicated lifestyle manager", "Black"],
        ["Travel Booking", "Luxury travel planning and booking", "Platinum+"],
        ["Airport Services", "Meet-and-greet, fast track, lounge access", "Gold+"],
        ["Dining Reservations", "Priority reservations at premium restaurants", "Platinum+"],
        ["Event Access", "VIP tickets to exclusive events", "Black"],
        ["Medical Assistance", "Global emergency medical coordination", "Gold+"],
        ["Legal Assistance", "Emergency legal referral service", "Platinum+"],
        ["OTC Trading", "Personal OTC desk for large crypto trades", "Black"],
    ]
    concierge_table = Table(wrap_cells(concierge_data, styles), colWidths=[1.5*inch, 2.8*inch, 1.7*inch])
    concierge_table.setStyle(create_black_table_style())
    story.append(concierge_table)

    # Section 10
    story.append(PageBreak())
    story.append(Paragraph("10. KOREVAULT INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreOne integrates directly with KoreVault to enable crypto-backed card spending, "
        "allowing cardholders to spend their digital asset holdings at any merchant worldwide.",
        styles['KoreBody']))
    vault_data = [
        ["Feature", "Description"],
        ["Real-Time Conversion", "Instant crypto-to-fiat at point of sale"],
        ["Spending Priority", "Configurable asset spending order (e.g., USDT > ETH > BTC)"],
        ["Auto-Replenish", "Automatic fiat buffer replenishment from crypto holdings"],
        ["Vault Dashboard", "Real-time view of vault balances and spending impact"],
        ["Tax Reporting", "Automated cost basis tracking for crypto spending events"],
        ["Multi-Sig Protection", "High-value crypto spends require multi-signature approval"],
    ]
    vault_table = Table(wrap_cells(vault_data, styles), colWidths=[1.8*inch, 4.2*inch])
    vault_table.setStyle(create_table_style())
    story.append(vault_table)

    # Section 11
    story.append(PageBreak())
    story.append(Paragraph("11. API REFERENCE &amp; ENDPOINTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    api_data = [
        ["Method", "Endpoint", "Description"],
        ["POST", "/api/v1/cards/apply", "Apply for a new KoreOne card"],
        ["GET", "/api/v1/cards/{id}", "Get card details and status"],
        ["POST", "/api/v1/cards/{id}/activate", "Activate a new card"],
        ["PUT", "/api/v1/cards/{id}/controls", "Update card controls and limits"],
        ["GET", "/api/v1/cards/{id}/transactions", "Get card transaction history"],
        ["POST", "/api/v1/cards/{id}/freeze", "Freeze card temporarily"],
        ["GET", "/api/v1/cards/{id}/rewards", "Get reward balance and history"],
        ["POST", "/api/v1/cards/{id}/replace", "Request card replacement"],
    ]
    api_table = Table(wrap_cells(api_data, styles), colWidths=[0.8*inch, 2.5*inch, 2.7*inch])
    api_table.setStyle(create_black_table_style())
    story.append(api_table)

    # Section 12
    story.append(PageBreak())
    story.append(Paragraph("12. SECURITY &amp; FRAUD PREVENTION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    security_data = [
        ["Control", "Implementation"],
        ["EMV Chip", "Embedded chip with dynamic cryptogram generation"],
        ["3DS2", "Strong customer authentication for online transactions"],
        ["Biometric", "Fingerprint/face authentication via KoreID"],
        ["Dynamic CVV", "Rotating CVV that changes every 30 minutes"],
        ["AI Fraud Detection", "SniffSniff real-time transaction scoring"],
        ["Geo-Fencing", "Location-based transaction authorization"],
        ["Quantum Signatures", "Post-quantum digital signatures on high-value transactions"],
        ["Tokenization", "Card number tokenization for online/mobile payments"],
    ]
    security_table = Table(wrap_cells(security_data, styles), colWidths=[1.5*inch, 4.5*inch])
    security_table.setStyle(create_table_style())
    story.append(security_table)

    # Sections 13-15
    story.append(PageBreak())
    story.append(Paragraph("13. PERFORMANCE &amp; SCALABILITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    perf_data = [
        ["Metric", "Target", "Measured"],
        ["Authorization Latency", "&lt;200ms", "147ms average"],
        ["Crypto Conversion", "&lt;500ms", "312ms average"],
        ["Virtual Card Issuance", "&lt;3 seconds", "1.8 seconds"],
        ["Fraud Detection", "&lt;100ms", "67ms average"],
        ["Concurrent Cards", "10M+ active cards", "Tested to 15M"],
        ["Transaction TPS", "50,000 card TPS", "62,000 TPS peak"],
    ]
    perf_table = Table(wrap_cells(perf_data, styles), colWidths=[2*inch, 2*inch, 2*inch])
    perf_table.setStyle(create_black_table_style())
    story.append(perf_table)

    story.append(PageBreak())
    story.append(Paragraph("14. DEPLOYMENT ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    deploy_data = [
        ["Parameter", "Value"],
        ["Container Registry", "korenetsacr.azurecr.io"],
        ["Kubernetes Cluster", "akskoreneet (korenetprod)"],
        ["Namespace", "default"],
        ["Card Processor Replicas", "5 (auto-scaling to 15)"],
        ["PCI-DSS", "Level 1 certified environment"],
        ["HSM Integration", "Hardware security modules for key storage"],
        ["Network Partners", "Visa, Mastercard, UnionPay direct connections"],
        ["Disaster Recovery", "Active-active across DE and CH regions"],
    ]
    deploy_table = Table(wrap_cells(deploy_data, styles), colWidths=[2.2*inch, 3.8*inch])
    deploy_table.setStyle(create_table_style())
    story.append(deploy_table)

    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreOne redefines premium digital banking by unifying traditional card payments with "
        "cryptocurrency vaults, multi-currency settlement, and institutional-grade security. "
        "The KoreOne Black Card represents the ultimate expression of financial power\u2014unlimited, "
        "borderless, and backed by the full KoreNet infrastructure.",
        styles['KoreBody']))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverables"],
        ["Phase 1: Card Launch", "Completed", "Standard through Black tiers, Visa/Mastercard"],
        ["Phase 2: Crypto Spend", "Q2 2026", "Full KoreVault integration, real-time conversion"],
        ["Phase 3: Ultra Black", "Q3 2026", "Ultra Black tier, sovereign entity cards"],
        ["Phase 4: Metal Cards", "Q4 2026", "Titanium metal cards with NFC + quantum chip"],
        ["Phase 5: Global Issuing", "Q1 2027", "Direct issuance in 50+ countries"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1.5*inch, 1.3*inch, 3.2*inch])
    roadmap_table.setStyle(create_black_table_style())
    story.append(roadmap_table)

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_koreone_whitepaper()
