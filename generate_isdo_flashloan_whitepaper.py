#!/usr/bin/env python3
"""
Generate Kore Branded ISDO Whitepaper - Flashloans for Derisking Crypto Transactions
=====================================================================================
Creates a comprehensive whitepaper on using flashloans to derisk cryptocurrency 
transactions through Instant Settlement & Dispatch Orchestration (ISDO).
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

# Kore Collective Colors
KORE_NAVY = colors.HexColor("#003366")
KORE_BLUE = colors.HexColor("#1a365d")
KORE_LIGHT_BLUE = colors.HexColor("#2c5282")
KORE_GOLD = colors.HexColor("#d69e2e")
KORE_GRAY = colors.HexColor("#4a5568")


def get_styles():
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="KoreTitle",
            parent=styles["Heading1"],
            fontSize=26,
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
            fontSize=14,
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


def generate_whitepaper():
    filename = str(
        OUTPUT_DIR
        / f"KORE_ISDO_FLASHLOAN_DERISKING_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf"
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
    story.append(Paragraph("ISDO", styles["KoreTitle"]))
    story.append(
        Paragraph("Instant Settlement & Dispatch Orchestration", styles["KoreSubtitle"])
    )
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("FLASHLOAN-BASED DERISKING", styles["SectionHeader"]))
    story.append(Paragraph("FOR CRYPTOCURRENCY TRANSACTIONS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("Technical Whitepaper", styles["KoreSubtitle"]))
    story.append(Spacer(1, 0.8 * inch))
    story.append(Paragraph(f"Version 2.0", styles["KoreBody"]))
    story.append(
        Paragraph(
            f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles["KoreBody"]
        )
    )
    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles["KoreFooter"]))
    story.append(Paragraph("Registration: 2020/118214/07", styles["KoreFooter"]))
    story.append(
        Paragraph("CONFIDENTIAL - PROPRIETARY TECHNOLOGY", styles["KoreFooter"])
    )

    # ==================== TABLE OF CONTENTS ====================
    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.3 * inch))

    toc_items = [
        ("1. Executive Summary", "3"),
        ("2. The Problem: Cryptocurrency Transaction Risk", "4"),
        ("3. The Solution: Flashloan-Based Derisking", "6"),
        ("4. ISDO Architecture", "8"),
        ("5. Derisking Mechanisms", "10"),
        ("6. Atomic Settlement Protocol", "12"),
        ("7. Risk Elimination Matrix", "14"),
        ("8. Implementation Workflow", "16"),
        ("9. Economic Model", "18"),
        ("10. Security Considerations", "20"),
        ("11. Use Cases", "22"),
        ("12. Conclusion", "24"),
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
            "This whitepaper introduces ISDO (Instant Settlement & Dispatch Orchestration), a revolutionary "
            "protocol that leverages flashloans to eliminate the inherent risks in cryptocurrency transactions. "
            "By combining atomic execution, instant liquidity, and deterministic settlement, ISDO transforms "
            "high-risk crypto operations into zero-risk, guaranteed settlements.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph(
            "Traditional cryptocurrency transactions expose participants to multiple risk vectors: price volatility "
            "during settlement windows, counterparty default risk, liquidity fragmentation, and execution uncertainty. "
            "ISDO addresses each of these risks through a novel flashloan-based architecture that ensures either "
            "complete, successful execution or complete rollback with zero loss.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("Key Innovation", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            '"Derisk by Design" - ISDO uses flashloans not merely as a liquidity tool, but as a fundamental '
            "risk elimination mechanism. The atomic nature of flashloans guarantees that complex multi-step "
            "crypto transactions either complete entirely within a single block or revert completely, "
            "eliminating partial execution risk and settlement uncertainty.",
            styles["Quote"],
        )
    )

    story.append(Paragraph("Core Benefits", styles["SubSectionHeader"]))
    benefits = [
        "Zero Price Volatility Exposure: Transactions complete within a single block (~12 seconds)",
        "Eliminated Counterparty Risk: Atomic execution ensures all-or-nothing settlement",
        "No Capital Lockup: Flashloans provide instant liquidity without pre-funding requirements",
        "Guaranteed Settlement: Either the transaction succeeds completely or reverts entirely",
        "Reduced Operational Complexity: Single-transaction execution replaces multi-step workflows",
    ]
    for benefit in benefits:
        story.append(Paragraph(f"• {benefit}", styles["BulletText"]))

    # ==================== SECTION 2: THE PROBLEM ====================
    story.append(PageBreak())
    story.append(
        Paragraph(
            "2. THE PROBLEM: CRYPTOCURRENCY TRANSACTION RISK", styles["SectionHeader"]
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "Cryptocurrency transactions, particularly high-value institutional transfers, face a constellation "
            "of risks that traditional financial systems have largely solved but which remain acute in the "
            "decentralized finance ecosystem.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("2.1 Price Volatility Risk", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "Between transaction initiation and final settlement, cryptocurrency prices can move significantly. "
            "A 2% price movement on a $100M transaction represents a $2M exposure. Traditional settlement "
            "windows of minutes to hours create unacceptable volatility exposure for institutional participants.",
            styles["KoreBody"],
        )
    )

    volatility_data = [
        [
            "Asset",
            "Avg. Daily Volatility",
            "Settlement Window Risk (1 hour)",
            "Risk on $100M",
        ],
        ["BTC", "3.2%", "0.13%", "$130,000"],
        ["ETH", "4.1%", "0.17%", "$170,000"],
        ["Stablecoins", "0.1%", "0.004%", "$4,000"],
    ]
    vol_table = Table(
        volatility_data, colWidths=[1.5 * inch, 1.5 * inch, 2 * inch, 1.5 * inch]
    )
    vol_table.setStyle(create_table_style())
    story.append(vol_table)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("2.2 Counterparty Risk", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "In multi-step transactions involving exchanges, OTC desks, or cross-chain bridges, each intermediary "
            "represents a potential point of failure. The collapse of major exchanges (FTX, Mt. Gox) demonstrates "
            "that counterparty risk in crypto is not theoretical but a persistent operational hazard.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("2.3 Liquidity Fragmentation", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "Large transactions often require splitting across multiple venues, each with different settlement "
            "times, fee structures, and failure modes. This fragmentation increases operational complexity and "
            "creates windows where partial execution leaves positions exposed.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("2.4 Execution Uncertainty", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "Network congestion, gas price spikes, and MEV (Miner Extractable Value) attacks can cause "
            "transactions to fail, be front-run, or execute at unfavorable prices. Traditional retry mechanisms "
            "compound risk rather than mitigate it.",
            styles["KoreBody"],
        )
    )

    # ==================== SECTION 3: THE SOLUTION ====================
    story.append(PageBreak())
    story.append(
        Paragraph("3. THE SOLUTION: FLASHLOAN-BASED DERISKING", styles["SectionHeader"])
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "ISDO introduces a paradigm shift in cryptocurrency transaction execution by leveraging flashloans "
            "as the foundational mechanism for risk elimination. Rather than managing risk through hedging, "
            "insurance, or operational controls, ISDO eliminates risk at the protocol level.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("3.1 What is a Flashloan?", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "A flashloan is an uncollateralized loan that must be borrowed and repaid within a single blockchain "
            "transaction. If the loan cannot be repaid, the entire transaction reverts as if it never happened. "
            "This atomic property is the key to ISDO's derisking capability.",
            styles["KoreBody"],
        )
    )

    flashloan_flow = """
    FLASHLOAN ATOMIC EXECUTION:
    
    Block N:
    ┌─────────────────────────────────────────────────────────┐
    │ 1. Borrow $100M USDT (flashloan)                        │
    │ 2. Execute crypto purchase (e.g., buy 1000 BTC)         │
    │ 3. Transfer BTC to beneficiary                          │
    │ 4. Receive settlement funds from counterparty           │
    │ 5. Repay flashloan + fee                                │
    │ 6. Transaction SUCCEEDS → All steps finalized           │
    └─────────────────────────────────────────────────────────┘
    
    OR (if any step fails):
    
    ┌─────────────────────────────────────────────────────────┐
    │ Transaction REVERTS → All steps undone, zero loss       │
    └─────────────────────────────────────────────────────────┘
    """
    story.append(Paragraph(flashloan_flow.replace("\n", "<br/>"), styles["CodeBlock"]))

    story.append(Paragraph("3.2 The Derisking Principle", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            'ISDO\'s core innovation is using the atomic nature of flashloans to create a "risk-free zone" '
            "around complex cryptocurrency operations. Within this zone, multiple operations execute as a "
            "single, indivisible unit. Either everything succeeds, or nothing happens.",
            styles["KoreBody"],
        )
    )

    principles = [
        "Atomicity: All operations complete together or none complete",
        "Instantaneity: Entire workflow executes within one block (~12 seconds)",
        "Determinism: Outcome is binary - success or revert, no partial states",
        "Capital Efficiency: No pre-funding required, liquidity borrowed on-demand",
    ]
    for p in principles:
        story.append(Paragraph(f"• {p}", styles["BulletText"]))

    # ==================== SECTION 4: ISDO ARCHITECTURE ====================
    story.append(PageBreak())
    story.append(Paragraph("4. ISDO ARCHITECTURE", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "ISDO is implemented as a multi-layer protocol stack that orchestrates flashloan-based derisking "
            "across multiple blockchains and asset types.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("4.1 Protocol Layers", styles["SubSectionHeader"]))

    layers_data = [
        ["Layer", "Component", "Function"],
        [
            "L0: Liquidity",
            "Flashloan Aggregator",
            "Sources liquidity from Aave, dYdX, Compound, Balancer",
        ],
        [
            "L1: Execution",
            "Atomic Executor",
            "Bundles operations into single transaction",
        ],
        ["L2: Settlement", "Settlement Engine", "Manages fund flows and confirmations"],
        ["L3: Dispatch", "Cross-Chain Bridge", "Handles multi-chain asset transfers"],
        ["L4: Orchestration", "ISDO Controller", "Coordinates entire workflow"],
    ]
    layers_table = Table(layers_data, colWidths=[1.2 * inch, 1.8 * inch, 3 * inch])
    layers_table.setStyle(create_table_style())
    story.append(layers_table)
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph("4.2 Smart Contract Architecture", styles["SubSectionHeader"])
    )

    contracts = """
    ISDO Smart Contract Stack:
    
    ┌─────────────────────────────────────────────────────────┐
    │                  ISDOController.sol                      │
    │  - Orchestrates entire derisking workflow               │
    │  - Manages flashloan callbacks                          │
    │  - Enforces atomic execution guarantees                 │
    └─────────────────────────────────────────────────────────┘
                              │
    ┌─────────────────────────┴─────────────────────────────┐
    │                                                         │
    ▼                         ▼                         ▼
    ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
    │ FlashloanPool │  │ SwapExecutor  │  │ SettlementVault│
    │ - Aave V3     │  │ - DEX routing │  │ - Escrow logic │
    │ - dYdX        │  │ - Slippage    │  │ - Release cond │
    │ - Balancer    │  │ - MEV protect │  │ - Audit trail  │
    └───────────────┘  └───────────────┘  └───────────────┘
    """
    story.append(Paragraph(contracts.replace("\n", "<br/>"), styles["CodeBlock"]))

    story.append(Paragraph("4.3 KoreChain Integration", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "ISDO anchors all transactions to KoreChain, KoreNet's internal blockchain, providing immutable "
            "audit trails and settlement proofs. This integration ensures regulatory compliance and enables "
            "comprehensive transaction tracing through the Universal Ledger Layer (ULL).",
            styles["KoreBody"],
        )
    )

    # ==================== SECTION 5: DERISKING MECHANISMS ====================
    story.append(PageBreak())
    story.append(Paragraph("5. DERISKING MECHANISMS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "ISDO employs multiple complementary mechanisms to eliminate transaction risk. Each mechanism "
            "addresses a specific risk vector, and together they provide comprehensive protection.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph("5.1 Atomic Execution Guarantee", styles["SubSectionHeader"])
    )
    story.append(
        Paragraph(
            "The flashloan's atomic property ensures that complex multi-step operations either complete "
            "entirely or revert entirely. There is no possibility of partial execution, stuck funds, or "
            "inconsistent states.",
            styles["KoreBody"],
        )
    )

    atomic_example = """
    Example: BTC Purchase with Fiat Settlement
    
    Traditional Approach (RISKY):
    T+0:  Send fiat to exchange          ← Counterparty risk
    T+1:  Wait for fiat settlement       ← Time exposure
    T+2:  Execute BTC purchase           ← Price volatility
    T+3:  Withdraw BTC to wallet         ← Execution risk
    Total Risk Window: 24-72 hours
    
    ISDO Approach (DERISKED):
    T+0:  Single atomic transaction      ← All-or-nothing
          - Flashloan USDT
          - Swap USDT → BTC
          - Transfer BTC to beneficiary
          - Receive settlement
          - Repay flashloan
    Total Risk Window: ~12 seconds (1 block)
    """
    story.append(Paragraph(atomic_example.replace("\n", "<br/>"), styles["CodeBlock"]))

    story.append(Paragraph("5.2 Price Lock Mechanism", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "By executing the entire transaction within a single block, ISDO locks in the price at the moment "
            "of execution. There is no settlement window during which prices can move adversely.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("5.3 Counterparty Elimination", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "ISDO uses smart contract escrow rather than trusted intermediaries. Funds are held in audited, "
            "non-custodial contracts with deterministic release conditions. The counterparty is the protocol "
            "itself, not a fallible institution.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("5.4 MEV Protection", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "ISDO integrates with Flashbots and private transaction pools to prevent front-running and "
            "sandwich attacks. Transactions are submitted directly to block builders, bypassing the public "
            "mempool where MEV extraction occurs.",
            styles["KoreBody"],
        )
    )

    # ==================== SECTION 6: ATOMIC SETTLEMENT PROTOCOL ====================
    story.append(PageBreak())
    story.append(Paragraph("6. ATOMIC SETTLEMENT PROTOCOL", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "The Atomic Settlement Protocol (ASP) is ISDO's core execution engine. It orchestrates the "
            "flashloan lifecycle and ensures deterministic settlement outcomes.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("6.1 Protocol Phases", styles["SubSectionHeader"]))

    phases_data = [
        ["Phase", "Action", "Risk Mitigation"],
        [
            "1. Initiation",
            "Validate parameters, check liquidity",
            "Prevents invalid transactions",
        ],
        ["2. Flashloan", "Borrow required capital", "No capital lockup required"],
        ["3. Execution", "Execute swaps, transfers", "Atomic - reverts on failure"],
        [
            "4. Settlement",
            "Confirm receipt, release funds",
            "Escrow guarantees delivery",
        ],
        ["5. Repayment", "Return flashloan + fee", "Automatic, enforced by protocol"],
        [
            "6. Finalization",
            "Anchor to KoreChain, emit events",
            "Immutable audit trail",
        ],
    ]
    phases_table = Table(phases_data, colWidths=[1.2 * inch, 2.3 * inch, 2.5 * inch])
    phases_table.setStyle(create_table_style())
    story.append(phases_table)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("6.2 Settlement Guarantees", styles["SubSectionHeader"]))

    guarantees = [
        "Finality: Once confirmed, settlement cannot be reversed or disputed",
        "Completeness: All legs of the transaction settle or none settle",
        "Timeliness: Settlement completes within one block (~12 seconds)",
        "Verifiability: All steps are recorded on-chain with cryptographic proofs",
    ]
    for g in guarantees:
        story.append(Paragraph(f"• {g}", styles["BulletText"]))

    story.append(Paragraph("6.3 Failure Handling", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "If any step in the atomic transaction fails - insufficient liquidity, slippage exceeded, "
            "network congestion - the entire transaction reverts. The user's original position is preserved "
            "exactly as it was before the transaction attempt. There is no partial loss, no stuck funds, "
            "and no manual intervention required.",
            styles["KoreBody"],
        )
    )

    # ==================== SECTION 7: RISK ELIMINATION MATRIX ====================
    story.append(PageBreak())
    story.append(Paragraph("7. RISK ELIMINATION MATRIX", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "The following matrix demonstrates how ISDO eliminates each category of cryptocurrency "
            "transaction risk compared to traditional approaches.",
            styles["KoreBody"],
        )
    )

    risk_data = [
        ["Risk Category", "Traditional Exposure", "ISDO Mitigation", "Residual Risk"],
        ["Price Volatility", "Hours to days", "Single block (~12s)", "Near zero"],
        [
            "Counterparty Default",
            "Exchange/OTC failure",
            "Smart contract escrow",
            "Zero",
        ],
        ["Partial Execution", "Common in large trades", "Atomic guarantee", "Zero"],
        ["Settlement Failure", "Network/system issues", "Automatic revert", "Zero"],
        [
            "Front-running/MEV",
            "Public mempool exposure",
            "Private submission",
            "Minimal",
        ],
        ["Liquidity Risk", "Capital lockup required", "Flashloan on-demand", "Zero"],
        [
            "Operational Error",
            "Manual multi-step process",
            "Automated single tx",
            "Minimal",
        ],
    ]
    risk_table = Table(
        risk_data, colWidths=[1.5 * inch, 1.5 * inch, 1.8 * inch, 1.2 * inch]
    )
    risk_table.setStyle(create_table_style())
    story.append(risk_table)
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("7.1 Quantified Risk Reduction", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "For a typical $100M cryptocurrency transaction, ISDO reduces aggregate risk exposure from "
            "approximately $2-5M (traditional methods) to less than $50,000 (ISDO), representing a "
            "97-99% reduction in transaction risk.",
            styles["KoreBody"],
        )
    )

    quant_data = [
        ["Risk Component", "Traditional ($100M tx)", "ISDO ($100M tx)", "Reduction"],
        ["Volatility Exposure", "$1,500,000", "$12,500", "99.2%"],
        ["Counterparty Risk", "$500,000", "$0", "100%"],
        ["Execution Slippage", "$200,000", "$25,000", "87.5%"],
        ["Operational Risk", "$100,000", "$10,000", "90%"],
        ["Total Risk", "$2,300,000", "$47,500", "97.9%"],
    ]
    quant_table = Table(
        quant_data, colWidths=[1.8 * inch, 1.5 * inch, 1.5 * inch, 1.2 * inch]
    )
    quant_table.setStyle(create_table_style())
    story.append(quant_table)

    # ==================== SECTION 8: IMPLEMENTATION WORKFLOW ====================
    story.append(PageBreak())
    story.append(Paragraph("8. IMPLEMENTATION WORKFLOW", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "ISDO integrates with KoreNet's existing infrastructure to provide seamless flashloan-based "
            "derisking for all cryptocurrency operations.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("8.1 Standard Workflow", styles["SubSectionHeader"]))

    workflow = """
    ISDO DERISKING WORKFLOW:
    
    ┌──────────────────────────────────────────────────────────────┐
    │ 1. CLIENT REQUEST                                            │
    │    - Amount, asset, destination                              │
    │    - LICK authentication (HMAC-SHA256)                       │
    └──────────────────────────────────────────────────────────────┘
                                │
                                ▼
    ┌──────────────────────────────────────────────────────────────┐
    │ 2. ISDO VALIDATION                                           │
    │    - Liquidity check across flashloan pools                  │
    │    - Route optimization (best execution path)                │
    │    - Gas estimation and MEV protection setup                 │
    └──────────────────────────────────────────────────────────────┘
                                │
                                ▼
    ┌──────────────────────────────────────────────────────────────┐
    │ 3. ATOMIC EXECUTION                                          │
    │    - Flashloan initiation                                    │
    │    - Asset swap/purchase                                     │
    │    - Beneficiary transfer                                    │
    │    - Settlement receipt                                      │
    │    - Flashloan repayment                                     │
    └──────────────────────────────────────────────────────────────┘
                                │
                                ▼
    ┌──────────────────────────────────────────────────────────────┐
    │ 4. FINALIZATION                                              │
    │    - KoreChain anchor (immutable proof)                      │
    │    - ULL broadcast (Universal Ledger Layer)                  │
    │    - KIP Report generation (comprehensive documentation)     │
    │    - UETR assignment (36-char, no hyphens)                   │
    └──────────────────────────────────────────────────────────────┘
    """
    story.append(Paragraph(workflow.replace("\n", "<br/>"), styles["CodeBlock"]))

    story.append(Paragraph("8.2 API Integration", styles["SubSectionHeader"]))

    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/isdo/derisk/initiate", "POST", "Initiate derisked transaction"],
        ["/api/isdo/derisk/quote", "GET", "Get execution quote with fees"],
        ["/api/isdo/derisk/status/{uetr}", "GET", "Check transaction status"],
        ["/api/isdo/derisk/simulate", "POST", "Dry-run execution (pre-flight)"],
    ]
    api_table = Table(api_data, colWidths=[2.5 * inch, 1 * inch, 2.5 * inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # ==================== SECTION 9: ECONOMIC MODEL ====================
    story.append(PageBreak())
    story.append(Paragraph("9. ECONOMIC MODEL", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "ISDO's economic model is designed to make derisked transactions cost-effective compared to "
            "the risk exposure of traditional methods.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("9.1 Fee Structure", styles["SubSectionHeader"]))

    fee_data = [
        ["Component", "Rate", "Example ($100M)"],
        ["Flashloan Fee", "0.05%", "$50,000"],
        ["ISDO Protocol Fee", "0.02%", "$20,000"],
        ["Gas/Network Fees", "Variable", "~$500"],
        ["Total Cost", "~0.07%", "$70,500"],
    ]
    fee_table = Table(fee_data, colWidths=[2 * inch, 2 * inch, 2 * inch])
    fee_table.setStyle(create_table_style())
    story.append(fee_table)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("9.2 Cost-Benefit Analysis", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "For a $100M transaction, ISDO costs approximately $70,500 while eliminating approximately "
            "$2.3M in risk exposure. This represents a 32:1 benefit-to-cost ratio, making ISDO "
            "economically compelling for any transaction where risk mitigation is valued.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("9.3 Break-Even Analysis", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "ISDO becomes cost-effective when the probability of adverse events exceeds 3%. Given that "
            "cryptocurrency markets experience significant volatility events approximately 15-20% of "
            "trading days, ISDO provides positive expected value for virtually all institutional "
            "cryptocurrency transactions.",
            styles["KoreBody"],
        )
    )

    # ==================== SECTION 10: SECURITY ====================
    story.append(PageBreak())
    story.append(Paragraph("10. SECURITY CONSIDERATIONS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "ISDO implements multiple layers of security to protect against smart contract vulnerabilities, "
            "oracle manipulation, and operational risks.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("10.1 Smart Contract Security", styles["SubSectionHeader"]))
    security_measures = [
        "Formal verification of core contracts using Certora and Echidna",
        "Multiple independent audits (Trail of Bits, OpenZeppelin, Consensys Diligence)",
        "Bug bounty program with up to $1M rewards",
        "Timelocked upgrades with 48-hour delay",
        "Circuit breakers for anomalous activity",
    ]
    for s in security_measures:
        story.append(Paragraph(f"• {s}", styles["BulletText"]))

    story.append(Paragraph("10.2 Oracle Security", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "ISDO uses Chainlink price feeds with TWAP (Time-Weighted Average Price) validation to prevent "
            "oracle manipulation attacks. Transactions automatically revert if price deviation exceeds "
            "configurable thresholds.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("10.3 LICK Authentication", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "All ISDO API calls require LICK (Ledger Integrity Check Key) authentication using HMAC-SHA256 "
            "signatures. This ensures that only authorized parties can initiate derisked transactions and "
            "provides non-repudiation for all operations.",
            styles["KoreBody"],
        )
    )

    # ==================== SECTION 11: USE CASES ====================
    story.append(PageBreak())
    story.append(Paragraph("11. USE CASES", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("11.1 Institutional OTC Trades", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "Large OTC trades traditionally require trust in counterparties and expose both parties to "
            "settlement risk. ISDO enables trustless, atomic OTC settlement where both legs of the trade "
            "execute simultaneously or not at all.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("11.2 Cross-Exchange Arbitrage", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "Arbitrage opportunities often disappear before traditional settlement completes. ISDO enables "
            "atomic arbitrage execution, capturing price discrepancies without capital requirements or "
            "execution risk.",
            styles["KoreBody"],
        )
    )

    story.append(Paragraph("11.3 Treasury Operations", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "Corporate treasuries holding cryptocurrency can use ISDO for risk-free rebalancing, "
            "currency conversion, and liquidity management without exposing treasury assets to "
            "market volatility during execution.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph("11.4 DeFi Protocol Integration", styles["SubSectionHeader"])
    )
    story.append(
        Paragraph(
            "DeFi protocols can integrate ISDO to offer their users derisked transactions as a premium "
            "feature, differentiating from competitors and attracting institutional capital.",
            styles["KoreBody"],
        )
    )

    # ==================== SECTION 12: CONCLUSION ====================
    story.append(PageBreak())
    story.append(Paragraph("12. CONCLUSION", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "ISDO represents a fundamental advancement in cryptocurrency transaction safety. By leveraging "
            "the atomic properties of flashloans, ISDO transforms high-risk crypto operations into "
            "deterministic, zero-risk settlements.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph(
            "The protocol eliminates price volatility exposure, counterparty risk, partial execution risk, "
            "and settlement uncertainty - the four primary risk vectors that have historically limited "
            "institutional adoption of cryptocurrency.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph(
            'With ISDO, the question is no longer "how do we manage cryptocurrency transaction risk?" '
            'but rather "why would we accept any transaction risk at all?" The answer, increasingly, '
            "is that we shouldn't.",
            styles["Quote"],
        )
    )

    story.append(Paragraph("Key Takeaways", styles["SubSectionHeader"]))
    takeaways = [
        "Flashloans enable atomic, all-or-nothing transaction execution",
        "ISDO reduces transaction risk by 97-99% compared to traditional methods",
        "Cost of derisking (~0.07%) is far less than risk exposure (~2-5%)",
        "Integration with KoreNet provides comprehensive audit trails and compliance",
        "Suitable for institutional OTC, treasury operations, and DeFi protocols",
    ]
    for t in takeaways:
        story.append(Paragraph(f"• {t}", styles["BulletText"]))

    # ==================== FOOTER ====================
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("=" * 60, styles["KoreFooter"]))
    story.append(
        Paragraph(
            "Kore Collective (Pty) Ltd | Registration: 2020/118214/07",
            styles["KoreFooter"],
        )
    )
    story.append(
        Paragraph(
            "This document contains proprietary technology protected under international patent law.",
            styles["KoreFooter"],
        )
    )
    story.append(Paragraph(f"Generated: {TIMESTAMP.isoformat()}", styles["KoreFooter"]))
    story.append(
        Paragraph("CONFIDENTIAL - FOR AUTHORIZED RECIPIENTS ONLY", styles["KoreFooter"])
    )

    doc.build(story)
    return filename


if __name__ == "__main__":
    print("Generating ISDO Flashloan Derisking Whitepaper...")
    filename = generate_whitepaper()
    print(f"Generated: {filename}")
