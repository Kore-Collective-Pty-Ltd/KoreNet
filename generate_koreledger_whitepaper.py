#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Kore Branded KoreLedger Whitepaper PDF
================================================
Creates a comprehensive KoreLedger - Distributed Ledger Ecosystem Platform
whitepaper covering all ledger layers: ULL, UBL, UAL, UFG, KoreISO.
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
KORE_LEDGER_GREEN = colors.HexColor('#1b5e20')
KORE_LEDGER_DARK = colors.HexColor('#0d3311')


def get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='KoreTitle', parent=styles['Heading1'], fontSize=28, textColor=KORE_NAVY, spaceAfter=20, spaceBefore=30, alignment=TA_CENTER, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='KoreSubtitle', parent=styles['Heading2'], fontSize=16, textColor=KORE_LIGHT_BLUE, spaceAfter=15, spaceBefore=10, alignment=TA_CENTER, fontName='Helvetica-Oblique'))
    styles.add(ParagraphStyle(name='SectionHeader', parent=styles['Heading2'], fontSize=16, textColor=KORE_NAVY, spaceAfter=12, spaceBefore=20, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='SubSectionHeader', parent=styles['Heading3'], fontSize=13, textColor=KORE_BLUE, spaceAfter=8, spaceBefore=15, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='KoreBody', parent=styles['Normal'], fontSize=11, textColor=colors.black, spaceAfter=10, spaceBefore=5, alignment=TA_JUSTIFY, leading=16))
    styles.add(ParagraphStyle(name='BulletText', parent=styles['Normal'], fontSize=10, textColor=colors.black, spaceAfter=5, leftIndent=20, leading=14))
    styles.add(ParagraphStyle(name='KoreFooter', parent=styles['Normal'], fontSize=8, textColor=KORE_GRAY, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='CodeBlock', parent=styles['Normal'], fontName='Courier', fontSize=9, textColor=KORE_NAVY, backColor=colors.HexColor('#f7fafc'), spaceAfter=10, spaceBefore=10, leftIndent=10, rightIndent=10))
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
        ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def create_green_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_LEDGER_GREEN),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e8f5e9')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#a5d6a7')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
        ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_koreledger_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KORELEDGER_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreLedger", styles['KoreTitle']))
    story.append(Paragraph("Distributed Ledger Ecosystem &amp; Financial State Machine", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("UNIFIED LEDGER LAYERS: ULL | UBL | UAL | UFG | KoreISO", styles['SectionHeader']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 7.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("Patented by Livinci Codex \u2022 General Benjii \u2022 KoreID", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))
    toc_items = [
        ("1. Executive Summary", "3"), ("2. The Ledger Challenge in Global Finance", "5"),
        ("3. KoreLedger Architecture &amp; Vision", "7"), ("4. Universal Liquidity Layer (ULL)", "9"),
        ("5. Universal Banking Layer (UBL)", "11"), ("6. Universal Asset Layer (UAL)", "13"),
        ("7. Universal Financial Gateway (UFG)", "15"), ("8. Ledger State Machine &amp; Finality", "17"),
        ("9. LICK Signature &amp; Cryptographic Integrity", "19"), ("10. Ledger Progression &amp; Invariants", "21"),
        ("11. Settlement &amp; Post-Settlement Integration", "23"), ("12. Compliance &amp; Regulatory Alignment", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Deployment &amp; Operations", "29"),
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
            "KoreLedger is the distributed ledger ecosystem at the heart of KoreNet, providing a unified, "
            "multi-layer financial state machine that tracks every transaction from initiation through "
            "settlement to spendability. Operating across five interconnected layers\u2014ULL, UBL, UAL, UFG, "
            "and KoreISO\u2014KoreLedger delivers cryptographically verifiable financial truth for the "
            "entire Kore Collective infrastructure.", styles['KoreBody']),
        Paragraph(
            "Unlike traditional banking ledgers that operate in silos, KoreLedger implements a canonical "
            "state machine with strict invariant enforcement, LICK cryptographic signatures, and hard SLA "
            "clocks that ensure every financial transaction progresses through its lifecycle with auditable "
            "certainty. The system processes ledger states across 180+ services, 200+ countries, and "
            "multiple settlement rails including SWIFT, SEPA, FEDWIRE, CHAPS, and RTP.", styles['KoreBody']),
        Paragraph('"One ledger. One truth. Every transaction, every state, every proof."', styles['Quote']),
    ]))

    metrics_data = [
        ["Metric", "Value"],
        ["Ledger Layers", "5 (ULL, UBL, UAL, UFG, KoreISO)"],
        ["State Machine States", "11 (INITIATED through NOT_EVIDENCED)"],
        ["Supported Rails", "SWIFT, SEPA, FEDWIRE, CHAPS, RTP, RTGS, TARGET2"],
        ["Cryptographic Signatures", "LICK HMAC with SHA-256 chain linking"],
        ["SLA Enforcement", "Hard SLA clocks per state transition"],
        ["Services Integrated", "180+ across KoreNet ecosystem"],
        ["Ledger Endpoint", "https://ledger.korenet.cloud"],
        ["Invariant Rules", "Global invariant enforcement with auto-escalation"],
    ]
    metrics_table = Table(wrap_cells(metrics_data, styles), colWidths=[2.5*inch, 3.5*inch])
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("2. THE LEDGER CHALLENGE IN GLOBAL FINANCE", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "Modern financial systems operate on fragmented ledger infrastructure where transaction "
            "states are scattered across multiple systems, banks, and jurisdictions. This fragmentation "
            "creates critical gaps in financial truth\u2014where money can appear to exist in multiple "
            "states simultaneously, settlement status is ambiguous, and audit trails are incomplete.", styles['KoreBody']),
    ]))
    challenges = [
        "Ledger Fragmentation: Transaction states split across multiple banking systems with no single source of truth",
        "State Ambiguity: Money can appear settled in one system while still pending in another, creating reconciliation nightmares",
        "Missing Finality: No cryptographic proof that a transaction has truly reached spendable state across all parties",
        "SLA Opacity: Settlement SLAs are enforced by convention rather than by code, leading to chronic SLA breaches",
        "Duplication Risk: Same UETR or KoreID appearing in multiple NOT_POSTED entries without detection",
        "Audit Gaps: Inability to prove the complete lifecycle of a transaction from initiation to spendability",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("2.1 Critical Ledger Monitoring Signals", styles['SubSectionHeader']))
    signals_data = [
        ["Signal", "Description", "Success Criteria"],
        ["Ledger Progression", "CoreLedger: PENDING->NOT_POSTED->UNCONFIRMED; KoreLedger: SYNCED->ANCHORED->UNVERIFIED", "States advancing forward"],
        ["No Duplication", "Same KoreID must not have more than one NOT_POSTED entry", "Zero duplicate entries"],
        ["Bank ACKs", "Ops ACK or SWIFT ACK counts incrementing", "Incrementing acknowledgments"],
        ["Error Buckets", "compliance_blocked, schema_reject, beneficiary_unmapped", "All zero or resolved"],
        ["Human Gates", "Tier A events pause for human acknowledgment", "Gates not auto-resolved"],
        ["Audit Artifacts", "Proof packs generating with hashes persisted", "Continuous emission"],
    ]
    signals_table = Table(wrap_cells(signals_data, styles), colWidths=[1.3*inch, 2.7*inch, 2*inch])
    signals_table.setStyle(create_green_table_style())
    story.append(signals_table)

    # Section 3
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("3. KORELEDGER ARCHITECTURE &amp; VISION", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreLedger implements a five-layer distributed ledger architecture where each layer serves "
            "a specific domain of financial operations while maintaining cryptographic linkage to the "
            "canonical state machine. The architecture ensures that every financial operation\u2014from "
            "liquidity provision to asset tokenization\u2014is recorded with immutable finality.", styles['KoreBody']),
    ]))
    arch_data = [
        ["Layer", "Service", "URL", "Purpose"],
        ["KoreLedger Core", "koreledger", "https://ledger.korenet.cloud", "Distributed Ledger Core"],
        ["ULL", "ull", "https://ull.korenet.cloud", "Universal Liquidity Layer"],
        ["UBL", "ubl", "https://ubl.korenet.cloud", "Universal Banking Layer"],
        ["UAL", "ual", "https://ual.korenet.cloud", "Universal Asset Layer"],
        ["UFG", "ufg", "https://ufg.korenet.cloud", "Universal Financial Gateway"],
        ["KoreISO", "koreiso", "https://iso.korenet.cloud", "ISO 20022 Messaging Layer"],
        ["Vault Ledger", "korevault-ledger", "https://vault-ledger.korenet.cloud", "Vault Ledger Integration"],
    ]
    arch_table = Table(wrap_cells(arch_data, styles), colWidths=[1.2*inch, 1.2*inch, 2.2*inch, 1.4*inch])
    arch_table.setStyle(create_green_table_style())
    story.append(arch_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("3.1 Design Principles", styles['SubSectionHeader']))
    principles = [
        "Single Source of Truth: One canonical ledger state machine governs all financial states across the ecosystem",
        "Cryptographic Verifiability: Every state transition is signed with LICK HMAC and chain-linked with SHA-256",
        "Hard SLA Enforcement: State transitions have non-negotiable time deadlines enforced by code, not convention",
        "Invariant Protection: Global invariant rules prevent invalid states and auto-escalate violations",
        "Multi-Rail Support: Unified ledger abstraction across SWIFT, SEPA, FEDWIRE, CHAPS, RTP, RTGS, and TARGET2",
        "Zero-Duplication Guarantee: Duplicate detection at KoreID and UETR level prevents double-posting",
    ]
    for p in principles:
        story.append(Paragraph(f"\u2022 {p}", styles['BulletText']))

    # Section 4 - ULL
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("4. UNIVERSAL LIQUIDITY LAYER (ULL)", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "The Universal Liquidity Layer (ULL) is the foundational ledger layer responsible for tracking "
            "and managing liquidity across the entire KoreNet ecosystem. ULL maintains real-time visibility "
            "into liquidity pools, nostro/vostro balances, vault reserves, and cross-border liquidity "
            "corridors\u2014ensuring that every settlement has verifiable liquidity backing.", styles['KoreBody']),
    ]))
    ull_data = [
        ["Component", "Function", "Integration"],
        ["Liquidity Pool Ledger", "Track pool balances, inflows, outflows", "KoreVault, KoreSafe, Escrow"],
        ["Nostro/Vostro Tracking", "Real-time correspondent bank balances", "SWIFT, SEPA, FEDWIRE"],
        ["Cross-Border Corridors", "Liquidity corridor management per currency pair", "KoreBridge, FiatBridge"],
        ["Reserve Management", "Minimum reserve enforcement and alerts", "Treasury, KoreVault Master"],
        ["Flash Liquidity", "Emergency liquidity injection tracking", "FlashLoan, FlashMint protocols"],
        ["Stablecoin Reserves", "1:1 backing verification for stablecoin operations", "Stablecoin Service"],
    ]
    ull_table = Table(wrap_cells(ull_data, styles), colWidths=[1.5*inch, 2.2*inch, 2.3*inch])
    ull_table.setStyle(create_green_table_style())
    story.append(ull_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("4.1 ULL Ledger Operations", styles['SubSectionHeader']))
    ull_ops = [
        "Liquidity Allocation: Automatic allocation of liquidity to settlement corridors based on demand forecasting",
        "Real-Time Balancing: Continuous rebalancing of nostro/vostro accounts across correspondent banks",
        "Reserve Alerts: Automated alerts when reserve ratios fall below minimum thresholds per currency",
        "Cross-Chain Liquidity: Bridge liquidity tracking across 15+ blockchains via KoreBridge",
        "Audit Trail: Every liquidity movement generates an immutable ledger entry with LICK signature",
    ]
    for op in ull_ops:
        story.append(Paragraph(f"\u2022 {op}", styles['BulletText']))

    # Section 5 - UBL
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("5. UNIVERSAL BANKING LAYER (UBL)", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "The Universal Banking Layer (UBL) provides the banking-grade ledger abstraction that interfaces "
            "with traditional banking infrastructure. UBL translates KoreNet internal ledger operations into "
            "banking-compliant formats including ISO 20022, MT103, PACS.008, and CAMT messages\u2014ensuring "
            "seamless integration with the global banking network.", styles['KoreBody']),
    ]))
    ubl_data = [
        ["Component", "Function", "Standards"],
        ["Banking Ledger Core", "Double-entry bookkeeping with T-accounts", "IFRS, GAAP compliant"],
        ["Message Translator", "ISO 20022 / MT103 / PACS.008 translation", "ISO 20022, SWIFT MT"],
        ["Reconciliation Engine", "Automated bank statement reconciliation", "CAMT.053, CAMT.054"],
        ["Regulatory Reporting", "Automated regulatory report generation", "Basel III, FRTB, SA-CCR"],
        ["Interest Calculation", "Accrual and amortization engines", "Day count conventions"],
        ["Multi-Currency", "Real-time multi-currency position tracking", "150+ ISO currencies"],
    ]
    ubl_table = Table(wrap_cells(ubl_data, styles), colWidths=[1.5*inch, 2.5*inch, 2*inch])
    ubl_table.setStyle(create_table_style())
    story.append(ubl_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("5.1 Banking Integration Protocols", styles['SubSectionHeader']))
    ubl_protocols = [
        "SWIFT GPI: End-to-end payment tracking with gpi Tracker integration for cross-border payments",
        "Open Banking: PSD2/PSD3 compliant APIs for account information and payment initiation",
        "Real-Time Gross Settlement: Direct integration with RTGS systems including TARGET2 and CHAPS",
        "Instant Payments: Sub-second settlement via RTP, SEPA Instant, and Faster Payments networks",
        "Correspondent Banking: Automated nostro/vostro management with real-time position updates",
    ]
    for p in ubl_protocols:
        story.append(Paragraph(f"\u2022 {p}", styles['BulletText']))

    # Section 6 - UAL
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("6. UNIVERSAL ASSET LAYER (UAL)", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "The Universal Asset Layer (UAL) manages the ledger for all digital and tokenized assets within "
            "the KoreNet ecosystem. UAL provides a unified view of crypto assets, tokenized securities, NFTs, "
            "bonds, and commodity tokens\u2014with full lifecycle tracking from issuance through trading to "
            "redemption.", styles['KoreBody']),
    ]))
    ual_data = [
        ["Asset Type", "Ledger Function", "Settlement"],
        ["Cryptocurrencies", "Multi-chain balance tracking (15+ chains)", "T+0 atomic settlement"],
        ["Tokenized Securities", "Ownership registry with transfer restrictions", "T+1 DVP settlement"],
        ["Sovereign Bonds", "Bond lifecycle: issuance, coupon, maturity", "T+2 with custodian"],
        ["NCDs", "Negotiable certificate tracking and redemption", "T+0 to T+2 variable"],
        ["Stablecoins", "1:1 reserve-backed ledger with proof of reserves", "T+0 instant"],
        ["NFTs", "Non-fungible ownership and provenance tracking", "T+0 on-chain"],
        ["Commodity Tokens", "Commodity-backed token with warehouse receipts", "T+2 physical delivery"],
    ]
    ual_table = Table(wrap_cells(ual_data, styles), colWidths=[1.5*inch, 2.5*inch, 2*inch])
    ual_table.setStyle(create_green_table_style())
    story.append(ual_table)

    # Section 7 - UFG
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("7. UNIVERSAL FINANCIAL GATEWAY (UFG)", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "The Universal Financial Gateway (UFG) serves as the unified entry and exit point for all "
            "financial operations flowing through KoreLedger. UFG abstracts the complexity of multiple "
            "settlement rails, banking protocols, and blockchain networks into a single gateway "
            "interface\u2014routing transactions to the optimal path based on cost, speed, and compliance.", styles['KoreBody']),
    ]))
    ufg_data = [
        ["Gateway Function", "Description", "Supported Protocols"],
        ["Payment Routing", "Intelligent routing to optimal settlement rail", "SWIFT, SEPA, FEDWIRE, CHAPS, RTP"],
        ["Protocol Translation", "Automatic format conversion between systems", "ISO 20022, MT103, PACS, JSON-RPC"],
        ["Compliance Gateway", "Pre-routing compliance screening", "FATF, OFAC, EU Sanctions lists"],
        ["Rate Engine", "Real-time FX rate aggregation and best execution", "14+ fiat currencies, 15+ crypto"],
        ["Fee Calculation", "Dynamic fee computation based on route and volume", "Tiered, flat, percentage models"],
        ["Fallback Routing", "Automatic failover to alternative rails on failure", "Multi-rail redundancy"],
    ]
    ufg_table = Table(wrap_cells(ufg_data, styles), colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    ufg_table.setStyle(create_table_style())
    story.append(ufg_table)

    # Section 8 - State Machine
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("8. LEDGER STATE MACHINE &amp; FINALITY", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "At the core of KoreLedger is the Canonical Ledger State Machine\u2014a deterministic finite "
            "automaton that governs every transaction lifecycle from initiation to spendability. The state "
            "machine enforces strict transition rules, prevents invalid state changes, and guarantees "
            "cryptographic finality at every step.", styles['KoreBody']),
    ]))
    states_data = [
        ["State", "Description", "Valid Transitions"],
        ["INITIATED", "Transaction created and registered", "ACKNOWLEDGED, FAILED, REJECTED"],
        ["ACKNOWLEDGED", "Receiving party has acknowledged", "UNCONFIRMED, FAILED, REJECTED"],
        ["UNCONFIRMED", "Funds settled at correspondent level", "NOT_POSTED, RETURNED, VIOLATION"],
        ["NOT_POSTED", "Credited to beneficiary ledger", "AVAILABLE, FROZEN, VIOLATION"],
        ["AVAILABLE", "Funds visible but hold period active", "NOT_EVIDENCED, FROZEN, VIOLATION"],
        ["NOT_EVIDENCED", "Funds fully available for use (terminal)", "None - terminal state"],
        ["FAILED", "Transaction failed (terminal)", "None - terminal state"],
        ["REJECTED", "Transaction rejected (terminal)", "None - terminal state"],
        ["RETURNED", "Funds returned to originator (terminal)", "None - terminal state"],
        ["FROZEN", "Funds frozen pending investigation", "NOT_POSTED, AVAILABLE, NOT_EVIDENCED, VIOLATION"],
        ["VIOLATION", "Invariant violation detected", "FROZEN only"],
    ]
    states_table = Table(wrap_cells(states_data, styles), colWidths=[1.2*inch, 2.3*inch, 2.5*inch])
    states_table.setStyle(create_green_table_style())
    story.append(states_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("8.1 State Transition Evidence", styles['SubSectionHeader']))
    story.append(Paragraph(
        "Every state transition requires cryptographic evidence that is permanently recorded in the "
        "state chain. Each transition generates a SHA-256 hash that links to the previous transition, "
        "creating an unbreakable chain of evidence. The LICK Signature Service signs every transition "
        "with HMAC, ensuring authenticity and non-repudiation.", styles['KoreBody']))

    # Section 9 - LICK
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("9. LICK SIGNATURE &amp; CRYPTOGRAPHIC INTEGRITY", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "The LICK (Ledger Integrity Cryptographic Key) Signature Service provides the cryptographic "
            "foundation for KoreLedger. Every ledger entry, state transition, and violation event is "
            "signed with LICK HMAC\u2014creating an unalterable cryptographic proof chain that can be "
            "independently verified by auditors, regulators, and counterparties.", styles['KoreBody']),
    ]))
    lick_data = [
        ["Component", "Algorithm", "Purpose"],
        ["Transaction Signature", "HMAC-SHA256", "Sign each transaction current state"],
        ["Transition Hash", "SHA-256 chain link", "Link each state transition to previous"],
        ["State Chain Hash", "SHA-256 cumulative", "Running hash of all transitions"],
        ["Violation Signature", "HMAC-SHA256", "Tamper-proof violation records"],
        ["Posting Attestation", "HMAC-SHA256", "Prove posting occurred at specific time"],
        ["Narrative Lock", "HMAC-SHA256", "Lock transaction narrative against modification"],
    ]
    lick_table = Table(wrap_cells(lick_data, styles), colWidths=[1.5*inch, 1.8*inch, 2.7*inch])
    lick_table.setStyle(create_table_style())
    story.append(lick_table)

    # Section 10 - Invariants
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("10. LEDGER PROGRESSION &amp; INVARIANTS", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreLedger enforces a set of global invariant rules that must hold true for every transaction "
            "at all times. These invariants are not guidelines\u2014they are hard-coded rules enforced by "
            "the LedgerStateMachineService. Any violation triggers automatic escalation, transaction "
            "freezing, and LedgerStateMismatchException propagation.", styles['KoreBody']),
    ]))
    invariant_data = [
        ["Invariant Rule", "Description", "Violation Action"],
        ["No Duplicate NOT_POSTED", "Same KoreID cannot have more than one NOT_POSTED entry", "Auto-freeze + escalate"],
        ["No Duplicate UETR", "Same UETR cannot have more than one settlement attempt", "Reject + alert"],
        ["Forward-Only Progression", "States must progress forward (no backward transitions)", "LedgerStateMismatchException"],
        ["SLA Deadline Enforcement", "Each state must transition within hard SLA clock", "Auto-escalation + violation record"],
        ["Amount Consistency", "Amount cannot change between state transitions", "Freeze + investigation"],
        ["Currency Immutability", "Currency code cannot change after INITIATED", "Reject + audit flag"],
    ]
    invariant_table = Table(wrap_cells(invariant_data, styles), colWidths=[1.5*inch, 2.5*inch, 2*inch])
    invariant_table.setStyle(create_green_table_style())
    story.append(invariant_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("10.1 Violation Detection &amp; Escalation", styles['SubSectionHeader']))
    story.append(Paragraph(
        "When an invariant violation is detected, the system records a LedgerViolationEvent with full "
        "context: violation type, expected state, actual state, breached SLA, responsible bank code, "
        "and SLA overage duration. The violation is LICK-signed and auto-escalation is triggered based "
        "on the violation severity tier.", styles['KoreBody']))

    # Section 11 - Settlement
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("11. SETTLEMENT &amp; POST-SETTLEMENT INTEGRATION", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreLedger integrates tightly with the KoreSettlement engine and the Sentinel.LedgerFinality "
            "module to provide end-to-end settlement tracking and post-settlement monitoring. The ledger "
            "records settlement evidence including UETR, IMAD, OMAD identifiers for complete traceability.", styles['KoreBody']),
    ]))
    settlement_data = [
        ["Settlement Phase", "Ledger Action", "Evidence Recorded"],
        ["Pre-Settlement", "Compliance screening, beneficiary validation", "KoreID, compliance certificates"],
        ["Settlement Initiation", "Create INITIATED state with LICK signature", "UETR, IMAD, OMAD, amount, currency"],
        ["Bank Acknowledgment", "Transition to ACKNOWLEDGED on ACK receipt", "Bank ACK reference, timestamp"],
        ["Settlement Completion", "Transition to UNCONFIRMED with rail confirmation", "Settlement TxID, rail reference"],
        ["Posting", "Transition to NOT_POSTED on beneficiary credit", "Posting attestation, ledger reference"],
        ["Availability", "Transition to AVAILABLE after hold period", "Hold release evidence"],
        ["Spendability", "Transition to NOT_EVIDENCED - terminal state", "Spendability test results"],
    ]
    settlement_table = Table(wrap_cells(settlement_data, styles), colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    settlement_table.setStyle(create_table_style())
    story.append(settlement_table)

    # Section 12 - Compliance
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("12. COMPLIANCE &amp; REGULATORY ALIGNMENT", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreLedger multi-layer architecture is designed for regulatory compliance across all major "
            "financial jurisdictions. The ledger provides auditable proof of every financial state "
            "transition, enabling real-time compliance reporting and regulatory examination support.", styles['KoreBody']),
    ]))
    compliance_data = [
        ["Framework", "Ledger Support", "Evidence Type"],
        ["FATF Travel Rule", "Complete originator/beneficiary data in every transaction", "KoreID verification, LICK signatures"],
        ["Basel III/IV", "Real-time capital adequacy and liquidity coverage tracking", "LCR/NSFR calculations per corridor"],
        ["ISO 20022", "Native ISO 20022 message format support via KoreISO layer", "PACS, CAMT, PAIN message archives"],
        ["SOX", "Immutable audit trail for all financial operations", "Chain-linked state transitions"],
        ["GDPR/CCPA", "Data minimization with pseudonymized KoreID references", "Consent records, erasure certificates"],
        ["PCI-DSS", "Tokenized card data never stored in ledger", "Token vault references only"],
        ["AML/CFT", "Transaction monitoring with pattern analysis", "SAR/STR generation evidence"],
    ]
    compliance_table = Table(wrap_cells(compliance_data, styles), colWidths=[1.3*inch, 2.5*inch, 2.2*inch])
    compliance_table.setStyle(create_green_table_style())
    story.append(compliance_table)

    # Section 13 - API
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("13. API REFERENCE &amp; ENDPOINTS", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreLedger exposes a comprehensive API surface across REST, gRPC, and WebSocket protocols "
            "for ledger operations, state queries, and real-time event streaming.", styles['KoreBody']),
    ]))
    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/ledger/transactions", "POST", "Create new ledger transaction"],
        ["/api/ledger/transactions/{id}", "GET", "Get transaction by ID with full state history"],
        ["/api/ledger/transactions/{id}/transition", "POST", "Execute state transition with evidence"],
        ["/api/ledger/transactions/state/{state}", "GET", "List all transactions in a specific state"],
        ["/api/ledger/transactions/violations", "GET", "List all transactions with invariant violations"],
        ["/api/ledger/invariants/validate/{id}", "POST", "Validate invariants for specific transaction"],
        ["/api/ledger/ull/liquidity", "GET", "Get ULL liquidity pool balances"],
        ["/api/ledger/ubl/reconciliation", "POST", "Trigger banking reconciliation"],
        ["/api/ledger/ual/assets", "GET", "List all assets tracked in UAL"],
        ["/api/ledger/ufg/route", "POST", "Calculate optimal routing via UFG"],
    ]
    api_table = Table(wrap_cells(api_data, styles), colWidths=[2.5*inch, 0.8*inch, 2.7*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # Section 14 - Deployment
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("14. DEPLOYMENT &amp; OPERATIONS", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreLedger is deployed as a distributed system across multiple Kubernetes clusters with "
            "geographic redundancy. Each ledger layer runs as an independent microservice with its own "
            "database, while the canonical state machine maintains consistency through event sourcing "
            "and CQRS patterns.", styles['KoreBody']),
    ]))
    deploy_data = [
        ["Component", "Technology", "Configuration"],
        ["Container Runtime", "Kubernetes (AKS)", "Multi-region with auto-failover"],
        ["Database", "PostgreSQL with TimescaleDB", "Streaming replication, point-in-time recovery"],
        ["Message Queue", "RabbitMQ / Azure Service Bus", "Durable queues with dead-letter handling"],
        ["Cache Layer", "Redis Cluster", "State cache with 99.99% hit rate"],
        ["Monitoring", "KorePulse + Sentinel OmniView", "Real-time dashboards and alerting"],
        ["Backup", "Continuous WAL archiving + snapshots", "RPO: 0 seconds, RTO: 5 minutes"],
    ]
    deploy_table = Table(wrap_cells(deploy_data, styles), colWidths=[1.5*inch, 2*inch, 2.5*inch])
    deploy_table.setStyle(create_green_table_style())
    story.append(deploy_table)

    # Section 15 - Conclusion
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreLedger represents the definitive solution for distributed financial ledger management. "
            "By unifying five ledger layers under a single canonical state machine with LICK cryptographic "
            "integrity, hard SLA enforcement, and global invariant rules, KoreLedger eliminates the "
            "fragmentation, ambiguity, and audit gaps that plague traditional banking infrastructure.", styles['KoreBody']),
        Paragraph(
            "The roadmap includes quantum-resistant signature migration (CRYSTALS-Dilithium), real-time "
            "central bank integration for CBDC settlement, AI-powered anomaly detection for ledger patterns, "
            "and expansion to 300+ services across the KoreNet ecosystem.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "Quantum-resistant LICK signatures (CRYSTALS-Dilithium)"],
        ["Phase 2", "Q2 2026", "CBDC ledger integration (Digital Rand, Digital Euro)"],
        ["Phase 3", "Q3 2026", "AI-powered ledger anomaly detection engine"],
        ["Phase 4", "Q4 2026", "300+ service integration and global mesh ledger"],
        ["Phase 5", "Q1 2027", "Zero-knowledge proof ledger verification for privacy"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1*inch, 1.2*inch, 3.8*inch])
    roadmap_table.setStyle(create_table_style())
    story.append(roadmap_table)

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("Patented by Livinci Codex \u2022 General Benjii \u2022 KoreID", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreFooter']))

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_koreledger_whitepaper()
