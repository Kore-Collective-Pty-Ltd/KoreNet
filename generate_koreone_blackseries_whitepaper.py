#!/usr/bin/env python3
"""
Generate Kore Branded KoreOne Black Series & World Elite Whitepaper PDF
========================================================================
Creates a comprehensive KoreOne Black Series & World Elite premium card whitepaper.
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
KORE_BLACK = colors.HexColor('#0a0a0a')
KORE_PLATINUM = colors.HexColor('#71717a')
KORE_ELITE_GOLD = colors.HexColor('#b45309')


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


def create_black_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BLACK), ('TEXTCOLOR', (0, 0), (-1, 0), KORE_GOLD),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#18181b')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.white),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#3f3f46')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def create_gold_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_ELITE_GOLD), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fffbeb')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fbbf24')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_koreone_blackseries_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREONE_BLACKSERIES_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreOne Black Series &amp; World Elite", styles['KoreTitle']))
    story.append(Paragraph("Premium Card Issuance &amp; Ultra-High-Net-Worth Financial Platform", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. Premium Card Market Overview", "5"),
        ("3. Card Tier Architecture", "7"), ("4. KoreOne Black Series", "9"),
        ("5. KoreOne World Elite", "11"), ("6. Card Issuance &amp; Provisioning", "13"),
        ("7. Crypto-Fiat Spending Engine", "15"), ("8. Loyalty &amp; Rewards Platform", "17"),
        ("9. Concierge &amp; Lifestyle Services", "19"), ("10. Security &amp; Authentication", "21"),
        ("11. Multi-Currency &amp; FX", "23"), ("12. Integration with KoreNet", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Compliance &amp; Regulatory", "29"),
        ("15. Conclusion &amp; Roadmap", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    sections_data = [
        ("1. EXECUTIVE SUMMARY",
         "KoreOne Black Series and World Elite represent the pinnacle of premium card issuance within "
         "the KoreNet ecosystem. These ultra-premium tiers offer enhanced spending limits, crypto-to-fiat "
         "instant conversion, exclusive concierge services, and priority settlement across all KoreNet "
         "rails\u2014designed for ultra-high-net-worth individuals and institutional card holders.",
         [["Feature", "Black Series", "World Elite"],
          ["Spending Limit", "Up to $5M/month", "Unlimited"],
          ["Crypto Spending", "Real-time crypto-to-fiat at POS", "Real-time with priority FX"],
          ["Settlement Priority", "Priority settlement queue", "Instant settlement guarantee"],
          ["Concierge", "24/7 dedicated concierge", "24/7 personal relationship manager"],
          ["Airport Lounges", "1,300+ global lounges", "All lounges + private terminals"],
          ["Travel Insurance", "$2M comprehensive cover", "$10M comprehensive cover"],
          ["Card Material", "Titanium with laser engraving", "24K gold-plated titanium"],
          ["Annual Fee", "$2,500", "$10,000 (invite-only)"]], "black"),
        ("2. PREMIUM CARD MARKET OVERVIEW",
         "The global premium card market exceeds $500B in annual transaction volume, with ultra-premium "
         "segments growing 15% annually. KoreOne targets the intersection of traditional luxury and "
         "crypto-native wealth\u2014a rapidly expanding segment underserved by legacy card issuers.",
         [["Market Segment", "Size", "Growth"],
          ["Premium Cards (Global)", "$500B+ annual volume", "8% YoY"],
          ["Ultra-Premium/Black Cards", "$50B+ annual volume", "15% YoY"],
          ["Crypto-Linked Cards", "$20B+ annual volume", "40% YoY"],
          ["HNWI Population", "22M+ globally", "Growing 6% YoY"],
          ["Crypto Millionaires", "88,000+ globally", "Growing 25% YoY"],
          ["Cross-Border Premium Spend", "$150B+ annually", "12% YoY"]], "table"),
        ("3. CARD TIER ARCHITECTURE",
         "KoreOne implements a five-tier card architecture with Black Series and World Elite at the apex. "
         "Each tier builds on the previous with progressive feature unlocking and higher limits.",
         [["Tier", "Target Segment", "Minimum AUM"],
          ["KoreOne Standard", "General consumers", "No minimum"],
          ["KoreOne Gold", "Professionals and small business", "$10,000"],
          ["KoreOne Platinum", "High earners and executives", "$100,000"],
          ["KoreOne Black Series", "HNWI and crypto-wealthy", "$1,000,000"],
          ["KoreOne World Elite", "UHNWI (invite-only)", "$10,000,000"]], "gold"),
        ("4. KOREONE BLACK SERIES",
         "The Black Series is designed for high-net-worth individuals who require seamless crypto-fiat "
         "spending, priority settlement, and exclusive lifestyle benefits. The titanium card features "
         "laser-engraved personalization and embedded NFC with quantum-resistant authentication.",
         [["Feature", "Specification"],
          ["Card Material", "Grade 5 titanium with laser engraving"],
          ["Spending Limit", "$5,000,000 per month"],
          ["ATM Withdrawal", "$50,000 per day globally"],
          ["Crypto Wallets", "Access to all 161+ KoreSafe wallets"],
          ["FX Rate", "Interbank rate + 0% markup"],
          ["Settlement", "Priority queue, T+0 for most transactions"],
          ["Insurance", "$2M travel, $500K purchase protection"],
          ["Concierge", "24/7 dedicated Black Series concierge team"]], "black"),
        ("5. KOREONE WORLD ELITE",
         "World Elite is the invitation-only pinnacle tier reserved for ultra-high-net-worth individuals. "
         "It offers unlimited spending, a personal relationship manager, private jet access, and guaranteed "
         "instant settlement across all rails.",
         [["Feature", "Specification"],
          ["Card Material", "24K gold-plated titanium, numbered edition"],
          ["Spending Limit", "Unlimited (pre-approved)"],
          ["ATM Withdrawal", "$200,000 per day globally"],
          ["Crypto Wallets", "Full portfolio access with institutional features"],
          ["FX Rate", "Interbank mid-market rate, zero markup"],
          ["Settlement", "Instant settlement guarantee across all rails"],
          ["Insurance", "$10M comprehensive (travel, health, property, liability)"],
          ["Relationship Manager", "Dedicated personal RM with 24/7 availability"]], "gold"),
        ("6. CARD ISSUANCE &amp; PROVISIONING",
         "Card issuance follows a rigorous onboarding process including enhanced KYC, source of wealth "
         "verification, and compliance screening. Digital provisioning enables immediate virtual card "
         "access while physical cards are manufactured and shipped.",
         [["Issuance Phase", "Activity", "Timeline"],
          ["Application", "Enhanced KYC + source of wealth documentation", "24-48 hours"],
          ["Compliance", "AML screening, PEP check, sanctions screening", "4-8 hours"],
          ["Approval", "Credit committee or relationship manager approval", "24 hours"],
          ["Digital Provisioning", "Virtual card issued to Apple/Google Pay", "Immediate on approval"],
          ["Physical Manufacturing", "Titanium/gold card manufacturing", "5-7 business days"],
          ["Activation", "Biometric activation with liveness check", "Immediate"]], "table"),
        ("7. CRYPTO-FIAT SPENDING ENGINE",
         "The crypto-fiat spending engine enables real-time conversion of cryptocurrency holdings to fiat "
         "at the point of sale. When a cardholder makes a purchase, the system automatically selects the "
         "optimal crypto asset to liquidate based on configurable spending rules.",
         [["Spending Rule", "Description", "Configuration"],
          ["Priority Order", "Define which crypto to spend first", "User-configurable priority list"],
          ["Tax Optimization", "Select assets based on tax lot optimization", "FIFO, LIFO, specific lot"],
          ["Stablecoin First", "Always spend stablecoins before volatile crypto", "Default for most users"],
          ["Threshold Split", "Split between crypto and fiat balance", "Percentage-based split"],
          ["Auto-Replenish", "Auto-convert crypto to card balance on low fiat", "Trigger threshold"],
          ["Rate Lock", "Lock conversion rate for a time window", "15-minute to 24-hour lock"]], "black"),
        ("8. LOYALTY &amp; REWARDS PLATFORM",
         "Both Black Series and World Elite offer premium rewards programs with crypto cashback, "
         "NFT rewards, and exclusive access to KoreNet ecosystem benefits.",
         [["Reward Type", "Black Series", "World Elite"],
          ["Crypto Cashback", "2% on all purchases", "5% on all purchases"],
          ["Travel Rewards", "3x points on travel", "5x points on travel"],
          ["Dining Rewards", "2x points on dining", "4x points on dining"],
          ["NFT Drops", "Monthly exclusive NFT drops", "Weekly exclusive + early access"],
          ["Staking Bonus", "0.5% extra staking yield", "1% extra staking yield"],
          ["Referral Bonus", "$500 per qualified referral", "$2,500 per qualified referral"]], "gold"),
        ("9. CONCIERGE &amp; LIFESTYLE SERVICES",
         "Premium lifestyle services are integral to the Black Series and World Elite experience, "
         "providing cardholders with exclusive access to events, travel, and luxury services.",
         [["Service", "Black Series", "World Elite"],
          ["Airport Lounges", "1,300+ Priority Pass lounges", "All lounges + private terminals"],
          ["Travel Booking", "Luxury hotel and flight booking", "Private jet and yacht charter"],
          ["Restaurant Access", "Priority reservations at top restaurants", "Chef's table and private dining"],
          ["Event Access", "VIP access to select events", "Guaranteed access to any global event"],
          ["Health Services", "Premium health insurance", "Global medical concierge + air ambulance"],
          ["Legal Services", "Legal helpline", "24/7 international legal team"]], "table"),
        ("10. SECURITY &amp; AUTHENTICATION",
         "Multi-layer security protects every transaction with biometric authentication, device binding, "
         "quantum-resistant cryptography, and real-time fraud detection powered by Sentinel.",
         [["Security Layer", "Technology", "Protection"],
          ["Biometric Auth", "Face ID, fingerprint, voice recognition", "Transaction authorization"],
          ["Device Binding", "Hardware-bound cryptographic keys", "Prevent card cloning"],
          ["EMV Chip", "Contact and contactless EMV with dynamic CVV", "Physical security"],
          ["3D Secure 2.0", "Risk-based authentication for online purchases", "E-commerce protection"],
          ["Sentinel Integration", "AI-powered real-time fraud detection", "Behavioral analysis"],
          ["Quantum Resistant", "Post-quantum authentication migration path", "Future-proof security"]], "black"),
        ("11. MULTI-CURRENCY &amp; FX",
         "Both tiers support spending in 150+ currencies with real-time FX conversion at institutional "
         "rates via KoreOracle. World Elite cardholders receive zero-markup interbank rates.",
         [["FX Feature", "Black Series", "World Elite"],
          ["Supported Currencies", "150+ fiat currencies", "150+ fiat currencies"],
          ["FX Markup", "0% (interbank rate)", "0% (mid-market rate)"],
          ["Rate Source", "KoreOracle institutional feed", "KoreOracle premium feed"],
          ["Rate Lock", "15-minute rate lock available", "24-hour rate lock available"],
          ["DCC Protection", "Automatic DCC decline", "Automatic DCC decline"],
          ["Multi-Currency Wallet", "Hold 10 currencies simultaneously", "Unlimited currencies"]], "gold"),
        ("12. INTEGRATION WITH KORENET",
         "Black Series and World Elite cards are deeply integrated with the KoreNet ecosystem, providing "
         "seamless access to all platform capabilities through a single card.",
         [["Integration", "Function", "Benefit"],
          ["KoreSafe Wallets", "Direct access to 161+ crypto wallets", "Spend any crypto instantly"],
          ["KoreVault", "Vault-backed spending from secure reserves", "Institutional-grade custody"],
          ["KoreSettlement", "Multi-rail settlement for card transactions", "Fastest settlement times"],
          ["KoreBridge", "Cross-chain asset conversion at POS", "Universal crypto spending"],
          ["KoreID", "Unified identity for card and KoreNet services", "Single identity everywhere"],
          ["KoreTreasury", "Treasury-funded card operations", "Deep liquidity backing"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "Card management APIs for issuance, limits, transactions, and rewards management.",
         [["Endpoint", "Method", "Description"],
          ["/api/cards/blackseries/issue", "POST", "Issue Black Series card"],
          ["/api/cards/worldelite/issue", "POST", "Issue World Elite card (invite required)"],
          ["/api/cards/{id}/limits", "GET/PUT", "Get or update card spending limits"],
          ["/api/cards/{id}/transactions", "GET", "Get card transaction history"],
          ["/api/cards/{id}/crypto-rules", "GET/PUT", "Manage crypto spending rules"],
          ["/api/cards/{id}/rewards", "GET", "Get rewards balance and history"],
          ["/api/cards/{id}/concierge", "POST", "Submit concierge service request"],
          ["/api/cards/{id}/freeze", "POST", "Temporarily freeze/unfreeze card"]], "black"),
        ("14. COMPLIANCE &amp; REGULATORY",
         "Premium card operations comply with payment card industry standards, banking regulations, "
         "and anti-money laundering requirements across all operating jurisdictions.",
         [["Regulation", "Requirement", "Implementation"],
          ["PCI-DSS", "Payment card data security", "Level 1 PCI-DSS certified"],
          ["EMV Standards", "Chip card interoperability", "EMV Co certified"],
          ["PSD2/PSD3", "Payment services regulation", "SCA compliant"],
          ["AML/KYC", "Enhanced due diligence for premium tiers", "Source of wealth verification"],
          ["Card Scheme Rules", "Mastercard World Elite program rules", "Full compliance"],
          ["Cross-Border", "International card usage regulations", "Multi-jurisdiction licensed"]], "gold"),
    ]

    for title, body, table_data, style_type in sections_data:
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
        if style_type == "black":
            ts = create_black_table_style()
        elif style_type == "gold":
            ts = create_gold_table_style()
        else:
            ts = create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    # Section 15
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreOne Black Series and World Elite redefine premium card issuance for the digital asset era. "
            "By combining institutional-grade crypto spending, priority settlement, and world-class lifestyle "
            "services under a single premium card platform, KoreOne serves the most demanding financial "
            "needs of high-net-worth and ultra-high-net-worth individuals.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "Biometric authentication card with embedded fingerprint sensor"],
        ["Phase 2", "Q2 2026", "AI-powered spending optimization and tax efficiency engine"],
        ["Phase 3", "Q3 2026", "CBDC spending integration (Digital Rand, Digital Euro)"],
        ["Phase 4", "Q4 2026", "Quantum-resistant card authentication"],
        ["Phase 5", "Q1 2027", "Metaverse and virtual economy spending integration"],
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
    generate_koreone_blackseries_whitepaper()
