#!/usr/bin/env python3
"""
Generate Kore Branded KMA (Kore Money Access) Whitepaper PDF
==============================================================
Creates a comprehensive KMA - Universal Money Address System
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
KORE_KMA_TEAL = colors.HexColor('#00695c')
KORE_KMA_DARK = colors.HexColor('#004d40')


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


def create_kma_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_KMA_DARK), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e0f2f1')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#80cbc4')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_kma_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KMA_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KMA \u2014 Kore Money Access", styles['KoreTitle']))
    story.append(Paragraph("Universal Money Address System for KoreNet", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("SEE YOUR MONEY. MOVE YOUR MONEY. OWN YOUR MONEY.", styles['SectionHeader']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 77777.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))
    toc_items = [
        ("1. Executive Summary", "3"), ("2. The Challenge: Money Fragmentation", "5"),
        ("3. KMA Vision &amp; Architecture", "7"), ("4. KMA Address System", "9"),
        ("5. Money Visibility Engine", "11"), ("6. Transfer &amp; Payment System", "13"),
        ("7. Infinity Pull &amp; Treasury Pull", "15"), ("8. Crypto Conversion Engine", "17"),
        ("9. Account Linking &amp; Integration", "19"), ("10. FX Rates &amp; Currency Management", "21"),
        ("11. Compliance &amp; Verification", "23"), ("12. API Reference", "25"),
        ("13. Security &amp; Authentication", "27"), ("14. Deployment Architecture", "29"),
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
        "KMA (Kore Money Access) is KoreNet's Universal Money Address System\u2014similar to UMA.me "
        "but built for the quantum financial era. KMA provides human-readable money addresses "
        "($user@kma.korenet.cloud), unified money visibility across all sources (vaults, infinity "
        "accounts, treasuries, exchanges, banks), and seamless fund movement with T+0 settlement.",
        styles['KoreBody']))
    story.append(Paragraph(
        "KMA aggregates all financial assets into a single view, enabling users to see, move, "
        "and manage their money across fiat, crypto, bonds, and treasury accounts through one "
        "unified interface with dual-protocol access (gRPC on port 50051 and REST on port 8080).",
        styles['KoreBody']))
    story.append(Paragraph('"$user@kma.korenet.cloud \u2014 One address. All your money. Infinite access."', styles['Quote']))

    metrics_data = [
        ["Metric", "Value"],
        ["Address Format", "$user@kma.korenet.cloud"],
        ["Protocol", "gRPC (port 50051) + REST (port 8080)"],
        ["Money Sources", "Vaults, Infinity Accounts, Treasuries, Exchanges, Banks"],
        ["Settlement", "T+0 real-time via KoreNow"],
        ["Crypto Support", "BTC, ETH, USDT, USDC, BNB, SOL + all KoreNet tokens"],
        ["Fiat Currencies", "EUR, USD, ZAR, GBP, AED, CHF, JPY, CNY, SGD, HKD, AUD, CAD, INR, KRW"],
        ["Compliance", "FATF Travel Rule, KYC/AML, multi-framework"],
        ["Module Integration", "97+ KoreNet modules, 20 blockchains, 16 settlement rails"],
    ]
    t = Table(wrap_cells(metrics_data, styles), colWidths=[1.8*inch, 4.2*inch])
    t.setStyle(create_table_style())
    story.append(t)

    # Section 2
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: MONEY FRAGMENTATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "Modern financial users have money scattered across dozens of accounts, wallets, exchanges, "
        "and instruments. There is no single view of total wealth, and moving money between these "
        "silos requires navigating different interfaces, protocols, and compliance requirements.",
        styles['KoreBody']))
    challenges = [
        "Fragmented Visibility: Users cannot see their total financial position across banks, "
        "crypto wallets, vaults, treasuries, and infinity accounts in one view",
        "Complex Addressing: Moving money requires knowing account numbers, SWIFT codes, wallet "
        "addresses, and network-specific routing information",
        "Slow Settlement: Cross-border and cross-asset transfers take days with T+1 or T+2 settlement",
        "Compliance Burden: Each transfer requires navigating different regulatory frameworks "
        "depending on source, destination, and asset type",
        "No Unified Control: Managing infinity accounts, treasury pulls, and crypto conversions "
        "requires separate tools and separate authentication",
        "FX Friction: Currency conversion adds cost and delay to every cross-currency transfer",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # Section 3
    story.append(PageBreak())
    story.append(Paragraph("3. KMA VISION &amp; ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KMA is built as a .NET 8 microservice with dual-protocol support (gRPC + REST), "
        "integrating with the full KoreNet ecosystem through the KMAService, MoneyVisibilityService, "
        "InfinityPullService, TreasuryPullService, and CryptoConversionService.",
        styles['KoreBody']))
    arch_data = [
        ["Service", "Interface", "Responsibility"],
        ["KMAService", "IKMAService", "Core address, transfer, and compliance operations"],
        ["KMAAddressRegistryService", "IKMAAddressRegistryService", "Address registration and resolution"],
        ["MoneyVisibilityService", "IMoneyVisibilityService", "Aggregated balance and source visibility"],
        ["InfinityPullService", "IInfinityPullService", "Pull funds from infinity accounts (T+0)"],
        ["TreasuryPullService", "ITreasuryPullService", "Pull funds from treasury (multi-sig required)"],
        ["CryptoConversionService", "ICryptoConversionService", "Fiat-crypto and crypto-crypto conversion"],
        ["GenesisCelestialOrchestrationService", "IGenesisCelestial...", "Full ecosystem orchestration (97+ modules)"],
        ["KMASwiftUniversalSettlementService", "IKMASwiftUniversal...", "SWIFT settlement with parallel 15 concurrency"],
    ]
    t = Table(wrap_cells(arch_data, styles), colWidths=[1.8*inch, 1.5*inch, 2.7*inch])
    t.setStyle(create_kma_table_style())
    story.append(t)

    # Section 4
    story.append(PageBreak())
    story.append(Paragraph("4. KMA ADDRESS SYSTEM", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KMA addresses are human-readable, universal money addresses in the format "
        "$user@kma.korenet.cloud. Each address is linked to a KoreID and can resolve to "
        "multiple underlying accounts, wallets, and vaults.",
        styles['KoreBody']))
    address_data = [
        ["Operation", "Endpoint", "Description"],
        ["Register", "POST /api/kma/addresses/register", "Register new KMA address for a username"],
        ["Resolve", "POST /api/kma/addresses/resolve", "Resolve KMA address to account details"],
        ["Validate", "GET /api/kma/addresses/validate/{addr}", "Validate address format and existence"],
        ["Get Details", "GET /api/kma/addresses/{addr}", "Full address details and linked accounts"],
        ["User Addresses", "GET /api/kma/addresses/by-user/{koreId}", "All KMA addresses for a KoreID"],
    ]
    t = Table(wrap_cells(address_data, styles), colWidths=[1.2*inch, 2.8*inch, 2*inch])
    t.setStyle(create_table_style())
    story.append(t)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("4.1 Address Format", styles['SubSectionHeader']))
    format_items = [
        "Format: $username@kma.korenet.cloud",
        "Username: Alphanumeric, 3-32 characters, unique within KMA registry",
        "KoreID Link: Each KMA address is linked to a 34-character KoreID",
        "Multi-Address: Users can have multiple KMA addresses linked to one KoreID",
        "Resolution: Address resolves to all linked accounts, wallets, vaults, and bonds",
    ]
    for f in format_items:
        story.append(Paragraph(f"\u2022 {f}", styles['BulletText']))

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. MONEY VISIBILITY ENGINE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The Money Visibility Engine aggregates balances from all sources in real-time, providing "
        "a unified view of total financial position. Users can see money in its 'natural state' "
        "across all linked accounts.",
        styles['KoreBody']))
    visibility_data = [
        ["Source Type", "Description", "Integration"],
        ["Vault", "KoreVault crypto custody wallets", "Direct API via KoreVault service"],
        ["Infinity", "Infinity pool accounts", "InfinityPullService real-time balance"],
        ["Treasury", "Treasury management accounts", "TreasuryPullService (Barclays default)"],
        ["Exchange", "Crypto exchange balances", "CryptoConversionService aggregation"],
        ["Bank", "Linked bank accounts", "Open Banking API integration"],
        ["Bond", "Bond holdings and certificates", "KoreConX bond registry integration"],
    ]
    t = Table(wrap_cells(visibility_data, styles), colWidths=[1*inch, 2.2*inch, 2.8*inch])
    t.setStyle(create_kma_table_style())
    story.append(t)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("5.1 Visibility API", styles['SubSectionHeader']))
    vis_api = [
        "POST /api/kma/visibility \u2014 Full money visibility state for a KMA address",
        "GET /api/kma/visibility/sources/{addr} \u2014 All money sources with balances",
        "GET /api/kma/visibility/total-usd/{addr} \u2014 Total USD value with breakdown by source type "
        "(vault, infinity, treasury, crypto, bank)",
    ]
    for v in vis_api:
        story.append(Paragraph(f"\u2022 {v}", styles['BulletText']))

    # Section 6
    story.append(PageBreak())
    story.append(Paragraph("6. TRANSFER &amp; PAYMENT SYSTEM", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KMA transfers enable sending money between KMA addresses with automatic source selection, "
        "FX conversion, and compliance verification. The system supports T+0 real-time settlement "
        "via KoreNow integration.",
        styles['KoreBody']))
    transfer_data = [
        ["Operation", "Endpoint", "Description"],
        ["Execute Transfer", "POST /api/kma/transfer", "Transfer between KMA addresses with auto-source selection"],
        ["Transfer Status", "GET /api/kma/transfer/{id}/status", "Real-time transfer status tracking"],
        ["Transfer History", "GET /api/kma/transfer/history/{addr}", "Transfer history with date range filter"],
        ["Pay from Vault", "POST /api/kma/pay/holding-vault", "Pay directly from a holding vault"],
        ["Pay to Linked", "POST /api/kma/pay/linked-account", "Pay to a linked bank/wallet account"],
    ]
    t = Table(wrap_cells(transfer_data, styles), colWidths=[1.3*inch, 2.5*inch, 2.2*inch])
    t.setStyle(create_table_style())
    story.append(t)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("6.1 Transfer Features", styles['SubSectionHeader']))
    transfer_features = [
        "Auto-Source Selection: Automatically selects optimal funding source (vault, infinity, treasury)",
        "Cross-Currency: Automatic FX conversion for cross-currency transfers",
        "Compliance Pre-Check: Real-time compliance verification before execution",
        "T+0 Settlement: Instant settlement via KoreNow for supported corridors",
        "Idempotency: Idempotency-Key header prevents duplicate transfers",
    ]
    for tf in transfer_features:
        story.append(Paragraph(f"\u2022 {tf}", styles['BulletText']))

    # Section 7
    story.append(PageBreak())
    story.append(Paragraph("7. INFINITY PULL &amp; TREASURY PULL", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("7.1 Infinity Pull", styles['SubSectionHeader']))
    story.append(Paragraph(
        "The Infinity Pull feature allows users to pull funds from infinity accounts with T+0 "
        "real-time settlement. Supports auto-approval for internal KMA operations and multi-signer "
        "approval for external operations.",
        styles['KoreBody']))
    infinity_data = [
        ["Parameter", "Description"],
        ["Endpoint", "POST /api/kma/infinity/pull"],
        ["Amount", "Pull amount (must be > 0)"],
        ["Currency", "Source currency (any supported fiat or crypto)"],
        ["InfinityAccountId", "Source infinity account (defaults to 'primary')"],
        ["Signers", "Required signers (auto-approval for internal operations)"],
        ["Settlement", "T+0 real-time settlement"],
    ]
    t = Table(wrap_cells(infinity_data, styles), colWidths=[1.5*inch, 4.5*inch])
    t.setStyle(create_kma_table_style())
    story.append(t)

    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("7.2 Treasury Pull", styles['SubSectionHeader']))
    story.append(Paragraph(
        "The Treasury Pull feature enables pulling funds from treasury accounts. Requires minimum "
        "2 authorized signers. Defaults to Barclays Treasury (BARC-TREASURY-GBP-001) if no treasury "
        "ID is specified.",
        styles['KoreBody']))
    treasury_data = [
        ["Parameter", "Description"],
        ["Endpoint", "POST /api/kma/treasury/pull"],
        ["Amount", "Pull amount (must be > 0)"],
        ["Currency", "Source currency"],
        ["TreasuryId", "Treasury ID (default: BARC-TREASURY-GBP-001)"],
        ["AuthorizedSigners", "Minimum 2 authorized signers required"],
        ["Default Bank", "Barclays Bank PLC (SWIFT: BARCGB2L)"],
    ]
    t = Table(wrap_cells(treasury_data, styles), colWidths=[1.5*inch, 4.5*inch])
    t.setStyle(create_table_style())
    story.append(t)

    # Section 8
    story.append(PageBreak())
    story.append(Paragraph("8. CRYPTO CONVERSION ENGINE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    conversion_data = [
        ["Operation", "Endpoint", "Description"],
        ["Get Quote", "POST /api/kma/conversion/quote", "Get conversion quote with rate and fees"],
        ["Execute Conversion", "POST /api/kma/conversion/execute", "Execute fiat-crypto or crypto-crypto conversion"],
        ["Get FX Rate", "POST /api/kma/fx/rate", "Get FX rate between two currencies"],
        ["All FX Rates", "GET /api/kma/fx/rates/{base}", "All FX rates for a base currency"],
    ]
    t = Table(wrap_cells(conversion_data, styles), colWidths=[1.3*inch, 2.5*inch, 2.2*inch])
    t.setStyle(create_kma_table_style())
    story.append(t)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("8.1 Conversion Features", styles['SubSectionHeader']))
    conv_features = [
        "Quote Validity: 5-minute quote expiry with locked-in rates",
        "Fee Structure: 0.5% conversion fee (configurable)",
        "Multi-Path: Supports direct conversion and multi-hop routing for best rates",
        "Cross-Chain: Convert between any supported fiat and crypto pairs",
        "Compliance: All conversions subject to real-time AML/KYC verification",
    ]
    for cf in conv_features:
        story.append(Paragraph(f"\u2022 {cf}", styles['BulletText']))

    # Section 9
    story.append(PageBreak())
    story.append(Paragraph("9. ACCOUNT LINKING &amp; INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    linking_data = [
        ["Account Type", "Endpoint", "Features"],
        ["Bank Account", "POST /api/kma/accounts/link-bank", "Account holder, bank name, currency, masked display"],
        ["Crypto Wallet", "POST /api/kma/accounts/link-wallet", "Wallet address, network, masked address display"],
        ["Vault", "POST /api/kma/accounts/link-vault", "KoreVault integration, multi-sig, HSM-backed"],
        ["Create Vault", "POST /api/kma/accounts/create-vault", "Create new KoreVault with configurable security"],
        ["Bond", "POST /api/kma/accounts/link-bond", "Bond certificate, ISIN, maturity, coupon rate"],
        ["Linked Accounts", "GET /api/kma/accounts/linked/{addr}", "List all linked accounts for a KMA address"],
    ]
    t = Table(wrap_cells(linking_data, styles), colWidths=[1.2*inch, 2.5*inch, 2.3*inch])
    t.setStyle(create_table_style())
    story.append(t)

    # Section 10
    story.append(PageBreak())
    story.append(Paragraph("10. FX RATES &amp; CURRENCY MANAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    fx_data = [
        ["Currency", "Type", "Coverage"],
        ["EUR", "Fiat", "Eurozone (SEPA, TARGET2)"],
        ["USD", "Fiat", "United States (FEDWIRE, ACH, CHIPS)"],
        ["ZAR", "Fiat", "South Africa (SARB)"],
        ["GBP", "Fiat", "United Kingdom (CHAPS, FPS)"],
        ["AED", "Fiat", "UAE (UAEFTS)"],
        ["CHF", "Fiat", "Switzerland (SIC)"],
        ["JPY", "Fiat", "Japan (BOJ-NET)"],
        ["CNY", "Fiat", "China (CNAPS)"],
        ["SGD", "Fiat", "Singapore (MEPS+)"],
        ["HKD", "Fiat", "Hong Kong (CHATS)"],
        ["AUD", "Fiat", "Australia (RITS)"],
        ["CAD", "Fiat", "Canada (LVTS)"],
        ["INR", "Fiat", "India (RTGS/NEFT)"],
        ["KRW", "Fiat", "South Korea (BOK-Wire+)"],
    ]
    t = Table(wrap_cells(fx_data, styles), colWidths=[1*inch, 0.8*inch, 4.2*inch])
    t.setStyle(create_kma_table_style())
    story.append(t)

    # Section 11
    story.append(PageBreak())
    story.append(Paragraph("11. COMPLIANCE &amp; VERIFICATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    compliance_data = [
        ["Check", "Description"],
        ["KYC Verification", "Multi-tier identity verification via KoreID (34-char universal ID)"],
        ["AML Screening", "Real-time anti-money laundering checks on all transfers"],
        ["Sanctions Screening", "OFAC, EU, UN sanctions list screening"],
        ["FATF Travel Rule", "Originator and beneficiary information exchange"],
        ["PEP Screening", "Politically Exposed Person identification"],
        ["Transaction Monitoring", "AI-powered pattern analysis and risk scoring"],
        ["Cross-Border Compliance", "Jurisdiction-specific regulatory compliance per KoreNation"],
    ]
    t = Table(wrap_cells(compliance_data, styles), colWidths=[1.8*inch, 4.2*inch])
    t.setStyle(create_table_style())
    story.append(t)

    # Section 12
    story.append(PageBreak())
    story.append(Paragraph("12. API REFERENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    api_data = [
        ["Category", "Endpoints"],
        ["Addresses", "POST register, POST resolve, GET validate, GET details, GET by-user"],
        ["Visibility", "POST visibility, GET sources, GET total-usd"],
        ["Transfers", "POST transfer, GET status, GET history"],
        ["Payments", "POST pay/holding-vault, POST pay/linked-account"],
        ["Infinity Pull", "POST infinity/pull"],
        ["Treasury Pull", "POST treasury/pull"],
        ["Conversion", "POST conversion/quote, POST conversion/execute"],
        ["FX Rates", "POST fx/rate, GET fx/rates/{base}"],
        ["Compliance", "POST compliance/verify"],
        ["Accounts", "POST link-bank, POST link-wallet, POST link-vault, POST create-vault, POST link-bond"],
        ["Admin", "GET admin/stats, GET settings, PUT settings"],
        ["Health", "GET /health, GET /api/info"],
        ["Celestial", "GET celestial/state, GET universal-visibility, POST lick/sign-all, POST lick/validate"],
    ]
    t = Table(wrap_cells(api_data, styles), colWidths=[1.3*inch, 4.7*inch])
    t.setStyle(create_kma_table_style())
    story.append(t)

    # Section 13
    story.append(PageBreak())
    story.append(Paragraph("13. SECURITY &amp; AUTHENTICATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    security_data = [
        ["Security Layer", "Implementation"],
        ["Service Authentication", "LICK HMAC-SHA256 (inter-service), JWT (user), OAuth2 (external)"],
        ["LICK Secret Key", "Mandatory production config (no default key allowed)"],
        ["gRPC Security", "HTTP/2 with TLS on port 50051"],
        ["REST Security", "HTTP/1.1 + HTTP/2 with TLS on port 8080"],
        ["CORS", "Configurable AllowAll policy for cross-origin"],
        ["Audit Trail", "Common.Fabric AuditTrailService (security, vault, compliance events)"],
        ["Vault Operations", "KoreVault integration with HSM-backed key management"],
        ["RBAC", "Role-based access control with 6 access levels"],
    ]
    t = Table(wrap_cells(security_data, styles), colWidths=[1.5*inch, 4.5*inch])
    t.setStyle(create_table_style())
    story.append(t)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("13.1 LICK Authentication", styles['SubSectionHeader']))
    lick_items = [
        "75 LICK variants supported (standard, sovereign, universal, omniversal, passport, symbolic, "
        "infinity, omega, omega-infinity, omega-omega, omega-ultra, omega-prime-infinity+++, and more)",
        "30 UV (Universal Visibility) variants for cross-domain visibility",
        "Sign-All endpoint: POST /api/kma/celestial/lick/sign-all",
        "Validate endpoint: POST /api/kma/celestial/lick/validate",
    ]
    for l in lick_items:
        story.append(Paragraph(f"\u2022 {l}", styles['BulletText']))

    # Section 14
    story.append(PageBreak())
    story.append(Paragraph("14. DEPLOYMENT ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    deploy_data = [
        ["Parameter", "Value"],
        ["Container Registry", "korenetsacr.azurecr.io"],
        ["gRPC Port", "50051 (HTTP/2)"],
        ["REST Port", "8080 (HTTP/1.1 + HTTP/2)"],
        ["Runtime", ".NET 8 (ASP.NET Core)"],
        ["Endpoint", "https://kma.korenet.cloud"],
        ["Swagger", "https://kma.korenet.cloud/swagger"],
        ["Kubernetes", "akskoreneet (korenetprod)"],
        ["Dashboard", "https://kma.korenet.cloud/ (static files)"],
        ["Logging", "Serilog (console + file, rolling daily)"],
        ["Module Integration", "97+ modules, 20 blockchains, 16 settlement rails"],
    ]
    t = Table(wrap_cells(deploy_data, styles), colWidths=[2.2*inch, 3.8*inch])
    t.setStyle(create_kma_table_style())
    story.append(t)

    # Section 15
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KMA (Kore Money Access) transforms how users interact with their money by providing "
        "a single, human-readable address that resolves to all financial assets. With T+0 settlement, "
        "97+ module integration, and quantum-secured authentication, KMA delivers the most comprehensive "
        "universal money address system ever built\u2014enabling users to see, move, and own their money "
        "without friction.",
        styles['KoreBody']))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverables"],
        ["v77777.7.7 (Current)", "Completed", "Address system, visibility, transfers, infinity/treasury pull, crypto conversion"],
        ["v8.0", "Q2 2026", "Open Banking integration, PSD2/PSD3 compliance, multi-bank aggregation"],
        ["v9.0", "Q3 2026", "CBDC integration, central bank digital currency addresses"],
        ["v10.0", "Q4 2026", "AI-powered money management, predictive cash flow, auto-rebalancing"],
        ["v11.0", "Q1 2027", "NFC/QR payment integration, contactless KMA payments"],
    ]
    t = Table(wrap_cells(roadmap_data, styles), colWidths=[1.3*inch, 1.2*inch, 3.5*inch])
    t.setStyle(create_table_style())
    story.append(t)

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
    generate_kma_whitepaper()
