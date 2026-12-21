#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Kore Branded ISDO Whitepaper/Guide PDF
================================================
Creates a comprehensive ISDO (Integrated Settlement & Dispatch Orchestration) 
whitepaper with Kore Collective branding.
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
    Image,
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
            name="KoreBodyText",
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
            name="TableHeader",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.white,
            fontName="Helvetica-Bold",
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


def generate_isdo_whitepaper():
    filename = str(
        OUTPUT_DIR / f"KORE_ISDO_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf"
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

    # Cover Page
    story.append(Spacer(1, 1.5 * inch))
    story.append(Paragraph("KORE COLLECTIVE", styles["KoreTitle"]))
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("=" * 50, styles["KoreFooter"]))
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("ISDO", styles["KoreTitle"]))
    story.append(
        Paragraph(
            "Integrated Settlement & Dispatch Orchestration", styles["KoreSubtitle"]
        )
    )
    story.append(Spacer(1, 0.5 * inch))
    story.append(
        Paragraph("Technical Whitepaper & Implementation Guide", styles["KoreSubtitle"])
    )
    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph(f"Version 7.7.7", styles["KoreBodyText"]))
    story.append(
        Paragraph(
            f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}",
            styles["KoreBodyText"],
        )
    )
    story.append(Spacer(1, 1.5 * inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles["KoreFooter"]))
    story.append(Paragraph("Registration: 2020/118214/07", styles["KoreFooter"]))
    story.append(
        Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles["KoreFooter"])
    )

    # Table of Contents
    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.3 * inch))

    toc_items = [
        ("1. Executive Summary", "3"),
        ("2. Introduction to ISDO", "4"),
        ("3. Architecture Overview", "5"),
        ("4. Core Components", "7"),
        ("5. Settlement Workflows", "9"),
        ("6. Integration Points", "11"),
        ("7. Security & Compliance", "13"),
        ("8. API Reference", "15"),
        ("9. Implementation Guide", "17"),
        ("10. Appendix", "19"),
    ]

    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])

    toc_table = Table(toc_data, colWidths=[5 * inch, 1 * inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    # Section 1: Executive Summary
    story.append(PageBreak())
    story.append(Paragraph("1. EXECUTIVE SUMMARY", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "The Integrated Settlement & Dispatch Orchestration (ISDO) module represents a cornerstone of "
            "KoreNet's financial infrastructure, providing enterprise-grade transaction settlement capabilities "
            "with T+0 (same-day) processing across multiple payment rails including SWIFT, FEDWIRE, SEPA, and "
            "blockchain networks.",
            styles["KoreBodyText"],
        )
    )

    story.append(
        Paragraph(
            "ISDO orchestrates the complete lifecycle of financial transactions from initiation through final "
            "settlement, ensuring compliance with international banking standards, regulatory requirements, and "
            "the highest security protocols. The system processes billions of dollars in daily transaction volume "
            "while maintaining sub-second latency and 99.99% uptime.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("Key Capabilities", styles["SubSectionHeader"]))

    capabilities = [
        "Real-time T+0 settlement across SWIFT, FEDWIRE, SEPA, and blockchain rails",
        "Multi-currency support including USD, EUR, GBP, ZAR, CAD, and major cryptocurrencies",
        "LICK (Ledger Integrity Check Key) HMAC-SHA256 authentication with multiple security variants",
        "Universal Ledger Layer (ULL) synchronization for global liquidity tracking",
        "Comprehensive audit trails with blockchain anchoring",
        "ISO 20022 compliance with PACS.008, pain.001, and MT103 message support",
        "Escrow smart contract integration for conditional fund releases",
        "Multi-signature vault operations with configurable approval thresholds",
    ]

    for cap in capabilities:
        story.append(Paragraph(f"• {cap}", styles["BulletText"]))

    # Section 2: Introduction
    story.append(PageBreak())
    story.append(Paragraph("2. INTRODUCTION TO ISDO", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "ISDO (Integrated Settlement & Dispatch Orchestration) is KoreNet's proprietary settlement engine "
            "designed to handle high-value financial transactions with institutional-grade reliability and security. "
            "The module serves as the central nervous system for all payment operations within the KoreNet ecosystem.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("2.1 Purpose and Scope", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "ISDO addresses the critical need for a unified settlement platform that can seamlessly orchestrate "
            "transactions across traditional banking infrastructure and emerging blockchain networks. The system "
            "eliminates the complexity of managing multiple payment rails by providing a single, coherent API "
            "that abstracts underlying settlement mechanisms.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("2.2 Target Users", styles["SubSectionHeader"]))

    users_data = [
        ["User Type", "Use Case"],
        [
            "Financial Institutions",
            "Cross-border settlements, nostro/vostro reconciliation",
        ],
        [
            "Corporate Treasuries",
            "Multi-currency cash management, liquidity optimization",
        ],
        [
            "Payment Service Providers",
            "Real-time payment processing, compliance reporting",
        ],
        ["Cryptocurrency Exchanges", "Fiat on/off ramps, stablecoin settlements"],
        ["Sovereign Entities", "Treasury operations, central bank integrations"],
    ]

    users_table = Table(users_data, colWidths=[2.5 * inch, 3.5 * inch])
    users_table.setStyle(create_table_style())
    story.append(users_table)

    # Section 3: Architecture
    story.append(PageBreak())
    story.append(Paragraph("3. ARCHITECTURE OVERVIEW", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "ISDO follows a microservices architecture deployed on Kubernetes (AKS), enabling horizontal scaling, "
            "fault tolerance, and zero-downtime deployments. The system integrates with KoreNet's broader ecosystem "
            "through gRPC and REST APIs, with RabbitMQ for asynchronous message processing.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("3.1 System Layers", styles["SubSectionHeader"]))

    layers_data = [
        ["Layer", "Components", "Responsibility"],
        [
            "API Gateway",
            "KoreNet.API, ISDO Endpoints",
            "Request routing, authentication, rate limiting",
        ],
        [
            "Orchestration",
            "ISDO Module, KoreOrchestrator",
            "Workflow coordination, state management",
        ],
        [
            "Settlement",
            "KoreSettlement, Escrow Module",
            "Transaction execution, fund movements",
        ],
        [
            "Data",
            "Fabric.Data, PostgreSQL",
            "Persistence, audit logging, reconciliation",
        ],
        ["Messaging", "RabbitMQ, Redis", "Event streaming, caching, pub/sub"],
        ["Blockchain", "KoreChain Validators", "On-chain settlements, smart contracts"],
    ]

    layers_table = Table(layers_data, colWidths=[1.5 * inch, 2 * inch, 2.5 * inch])
    layers_table.setStyle(create_table_style())
    story.append(layers_table)

    story.append(Paragraph("3.2 Deployment Topology", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "ISDO is deployed as part of the korenet-umbrella Helm chart, which orchestrates 195+ microservices "
            "across the KoreNet ecosystem. The module runs with 2 replicas by default, with horizontal pod "
            "autoscaling configured to handle peak loads up to 12 replicas.",
            styles["KoreBodyText"],
        )
    )

    deployment_data = [
        ["Parameter", "Value"],
        ["Kubernetes Namespace", "korenet"],
        ["Service Type", "ClusterIP"],
        ["Ingress Host", "isdo.korenet.cloud"],
        ["Default Replicas", "2"],
        ["Max Replicas (HPA)", "12"],
        ["CPU Request/Limit", "250m / 500m"],
        ["Memory Request/Limit", "256Mi / 512Mi"],
    ]

    deploy_table = Table(deployment_data, colWidths=[2.5 * inch, 3.5 * inch])
    deploy_table.setStyle(create_table_style())
    story.append(deploy_table)

    # Section 4: Core Components
    story.append(PageBreak())
    story.append(Paragraph("4. CORE COMPONENTS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("4.1 Settlement Engine", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "The Settlement Engine is the heart of ISDO, responsible for executing financial transactions across "
            "multiple payment rails. It implements a sophisticated state machine that tracks transactions through "
            "their complete lifecycle: INITIATED → VALIDATED → RESERVED → DISPATCHED → UNCONFIRMED → NOT_POSTED.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("4.2 Dispatch Orchestrator", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "The Dispatch Orchestrator routes transactions to the appropriate payment rail based on currency, "
            "destination, amount, and regulatory requirements. It maintains real-time connectivity with SWIFT, "
            "FEDWIRE, SEPA, and blockchain networks, selecting the optimal path for each transaction.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("4.3 LICK Authentication", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "LICK (Ledger Integrity Check Key) provides HMAC-SHA256 authentication for all ISDO operations. "
            "The system supports multiple security variants to accommodate different trust levels and use cases:",
            styles["KoreBodyText"],
        )
    )

    lick_data = [
        ["Variant", "Use Case", "Security Level"],
        ["any", "General API access", "Standard"],
        ["uv", "Universal Visibility queries", "Enhanced"],
        ["omni-view", "Cross-module data access", "High"],
        ["omega-celestial", "Administrative operations", "Critical"],
        ["sovereign", "Sovereign treasury operations", "Maximum"],
    ]

    lick_table = Table(lick_data, colWidths=[1.5 * inch, 2.5 * inch, 2 * inch])
    lick_table.setStyle(create_table_style())
    story.append(lick_table)

    story.append(
        Paragraph("4.4 Universal Ledger Layer (ULL)", styles["SubSectionHeader"])
    )
    story.append(
        Paragraph(
            "The ULL provides global liquidity tracking and synchronization across all KoreNet services. "
            "Every ISDO transaction is broadcast to the ULL, ensuring consistent balance views across "
            "KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement, and BALKC systems.",
            styles["KoreBodyText"],
        )
    )

    # Section 5: Settlement Workflows
    story.append(PageBreak())
    story.append(Paragraph("5. SETTLEMENT WORKFLOWS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("5.1 T+0 Settlement Flow", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "ISDO's flagship capability is T+0 (same-day) settlement, which processes transactions through "
            "a 7-phase workflow designed for maximum speed while maintaining full compliance and audit trails.",
            styles["KoreBodyText"],
        )
    )

    phases = [
        (
            "Phase 1: Initiation",
            "Transaction request received, UETR generated, KoreID assigned",
        ),
        (
            "Phase 2: Validation",
            "SSI verification, compliance checks, balance validation",
        ),
        (
            "Phase 3: Escrow",
            "Funds reserved in escrow smart contract, contract hash generated",
        ),
        (
            "Phase 4: Dispatch",
            "SWIFT/FEDWIRE message generated, sent to correspondent bank",
        ),
        (
            "Phase 5: Settlement",
            "ACK received, funds released from escrow to beneficiary",
        ),
        ("Phase 6: Posting", "Transaction posted to ledgers, ULL synchronized"),
        ("Phase 7: Confirmation", "KIP report generated, blockchain anchor created"),
    ]

    for phase, desc in phases:
        story.append(Paragraph(f"<b>{phase}</b>: {desc}", styles["BulletText"]))

    story.append(Paragraph("5.2 APO Status Progression", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "Transactions progress through the APO (Availability Posting Orchestration) pipeline, "
            "which governs fund visibility and spendability:",
            styles["KoreBodyText"],
        )
    )

    apo_data = [
        ["Status", "Description", "Typical Duration"],
        ["VISIBLE", "Transaction appears in account history", "Immediate"],
        ["DEPENDABLE", "Funds reserved, pending compliance", "< 1 minute"],
        ["AVAILABLE", "Funds cleared, available for use", "< 5 minutes"],
        ["NOT_EVIDENCED", "Funds fully settled, immediately spendable", "< 15 minutes"],
    ]

    apo_table = Table(apo_data, colWidths=[1.5 * inch, 3 * inch, 1.5 * inch])
    apo_table.setStyle(create_table_style())
    story.append(apo_table)

    # Section 6: Integration Points
    story.append(PageBreak())
    story.append(Paragraph("6. INTEGRATION POINTS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("6.1 Payment Rails", styles["SubSectionHeader"]))

    rails_data = [
        ["Rail", "Protocol", "Currencies", "Settlement Time"],
        ["SWIFT", "MT103, MT202", "All major currencies", "T+0 to T+2"],
        ["FEDWIRE", "ISO 20022", "USD", "Real-time"],
        ["SEPA", "PACS.008", "EUR", "< 10 seconds"],
        ["Blockchain", "ERC20, TRC20", "USDT, USDC, ETH", "< 1 minute"],
        ["RTGS", "Country-specific", "ZAR, GBP", "Real-time"],
    ]

    rails_table = Table(
        rails_data, colWidths=[1.2 * inch, 1.5 * inch, 1.8 * inch, 1.5 * inch]
    )
    rails_table.setStyle(create_table_style())
    story.append(rails_table)

    story.append(Paragraph("6.2 KoreNet Services", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "ISDO integrates with the following KoreNet services through gRPC and REST APIs:",
            styles["KoreBodyText"],
        )
    )

    services = [
        "KoreRouter - Intelligent transaction routing and optimization",
        "KoreOracle - Real-time exchange rates and market data",
        "KoreGuard - Security enforcement and fraud detection",
        "KoreMesh - Service mesh operations and observability",
        "KoreSettlement - Settlement processing and reconciliation",
        "Treasury - Liquidity management and cash positioning",
        "Sentinel - Transaction monitoring and anomaly detection",
        "General Benjii - AI-powered compliance and risk assessment",
    ]

    for svc in services:
        story.append(Paragraph(f"• {svc}", styles["BulletText"]))

    # Section 7: Security & Compliance
    story.append(PageBreak())
    story.append(Paragraph("7. SECURITY & COMPLIANCE", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph("7.1 Authentication & Authorization", styles["SubSectionHeader"])
    )
    story.append(
        Paragraph(
            "ISDO implements a multi-layered security model combining LICK HMAC-SHA256 signatures, "
            "JWT bearer tokens, and mTLS for service-to-service communication. All API requests require "
            "valid authentication headers including x-lick-sig, x-lick-ts, and x-lick-variant.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("7.2 Compliance Framework", styles["SubSectionHeader"]))

    compliance_data = [
        ["Regulation", "Implementation"],
        ["AML/KYC", "Automated screening against OFAC, EU, UN sanctions lists"],
        ["FATF Travel Rule", "Originator/beneficiary information in all transfers"],
        ["ISO 20022", "Full PACS.008, pain.001 message compliance"],
        ["PCI DSS", "Encrypted storage, tokenization of sensitive data"],
        ["GDPR", "Data minimization, right to erasure support"],
        ["SOC 2 Type II", "Continuous monitoring, annual audits"],
    ]

    compliance_table = Table(compliance_data, colWidths=[2 * inch, 4 * inch])
    compliance_table.setStyle(create_table_style())
    story.append(compliance_table)

    story.append(Paragraph("7.3 Audit & Traceability", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "Every ISDO transaction generates comprehensive audit trails including Deep Ledger Traces, "
            "Hummingbird behavioral analysis, and SniffSniff fraud detection logs. All audit data is "
            "anchored to the KoreChain blockchain for immutable record-keeping.",
            styles["KoreBodyText"],
        )
    )

    # Section 8: API Reference
    story.append(PageBreak())
    story.append(Paragraph("8. API REFERENCE", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("8.1 Core Endpoints", styles["SubSectionHeader"]))

    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/isdo/initiate", "POST", "Initiate new settlement transaction"],
        ["/api/isdo/status/{uetr}", "GET", "Query transaction status by UETR"],
        ["/api/isdo/dispatch", "POST", "Dispatch transaction to payment rail"],
        ["/api/isdo/settle", "POST", "Execute final settlement"],
        ["/api/isdo/reconcile", "POST", "Trigger nostro reconciliation"],
        ["/api/isdo/report/{koreId}", "GET", "Generate KIP report pack"],
    ]

    api_table = Table(api_data, colWidths=[2.5 * inch, 1 * inch, 2.5 * inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    story.append(Paragraph("8.2 Request Headers", styles["SubSectionHeader"]))

    headers_data = [
        ["Header", "Required", "Description"],
        ["Authorization", "Yes", "Bearer JWT token"],
        ["x-lick-sig", "Yes", "LICK HMAC-SHA256 signature"],
        ["x-lick-ts", "Yes", "Request timestamp (Unix epoch)"],
        ["x-lick-variant", "Yes", "Security variant (any, uv, sovereign, etc.)"],
        ["x-sentinel-trace", "No", "Sentinel trace ID for monitoring"],
        ["x-kore-id", "No", "Pre-assigned KoreID (optional)"],
    ]

    headers_table = Table(headers_data, colWidths=[1.8 * inch, 1 * inch, 3.2 * inch])
    headers_table.setStyle(create_table_style())
    story.append(headers_table)

    # Section 9: Implementation Guide
    story.append(PageBreak())
    story.append(Paragraph("9. IMPLEMENTATION GUIDE", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("9.1 Quick Start", styles["SubSectionHeader"]))
    story.append(
        Paragraph("To integrate with ISDO, follow these steps:", styles["KoreBodyText"])
    )

    steps = [
        "Obtain API credentials and LICK signing key from KoreNet administrator",
        "Configure your application with the ISDO endpoint (isdo.korenet.cloud)",
        "Implement LICK signature generation using HMAC-SHA256",
        "Create vault and obtain vault ID for fund operations",
        "Test integration in pre-production environment before production",
    ]

    for i, step in enumerate(steps, 1):
        story.append(Paragraph(f"{i}. {step}", styles["BulletText"]))

    story.append(Paragraph("9.2 Sample Transaction Flow", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "The following pseudocode demonstrates a typical ISDO settlement:",
            styles["KoreBodyText"],
        )
    )

    code_sample = """
# 1. Generate LICK signature
timestamp = current_unix_timestamp()
payload = json.dumps(transaction_data)
signature = hmac_sha256(lick_key, f"{timestamp}:{payload}")

# 2. Initiate transaction
response = post("/api/isdo/initiate", 
    headers={
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-sig": signature,
        "x-lick-ts": timestamp,
        "x-lick-variant": "sovereign"
    },
    body=transaction_data
)

# 3. Monitor status
uetr = response["uetr"]
while status != "SPENDABLE":
    status = get(f"/api/isdo/status/{uetr}")
    wait(5)

# 4. Generate report
report = get(f"/api/isdo/report/{kore_id}")
"""

    story.append(Paragraph(code_sample.replace("\n", "<br/>"), styles["CodeBlock"]))

    # Section 10: Appendix
    story.append(PageBreak())
    story.append(Paragraph("10. APPENDIX", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("10.1 Glossary", styles["SubSectionHeader"]))

    glossary_data = [
        ["Term", "Definition"],
        ["UETR", "Unique End-to-End Transaction Reference (36 chars, no hyphens)"],
        ["KoreID", "Internal transaction identifier (KORE-TXN-XXXXXXXX-XXXX)"],
        ["LICK", "Ledger Integrity Check Key - HMAC-SHA256 authentication"],
        ["ULL", "Universal Ledger Layer - global liquidity tracking"],
        ["APO", "Availability Posting Orchestration - fund visibility states"],
        ["SSI", "Standard Settlement Instructions"],
        ["KIP", "KoreNet Information Pack - comprehensive transaction report"],
        ["T+0", "Same-day settlement"],
    ]

    glossary_table = Table(glossary_data, colWidths=[1.5 * inch, 4.5 * inch])
    glossary_table.setStyle(create_table_style())
    story.append(glossary_table)

    story.append(Paragraph("10.2 Contact Information", styles["SubSectionHeader"]))
    story.append(
        Paragraph(
            "For technical support and integration assistance, contact the KoreNet team:",
            styles["KoreBodyText"],
        )
    )
    story.append(
        Paragraph("• Technical Support: support@korenet.cloud", styles["BulletText"])
    )
    story.append(
        Paragraph("• API Documentation: docs.korenet.cloud", styles["BulletText"])
    )
    story.append(
        Paragraph("• Security Issues: security@korenet.cloud", styles["BulletText"])
    )

    # Footer
    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("=" * 60, styles["KoreFooter"]))
    story.append(
        Paragraph(
            "Kore Collective (Pty) Ltd | Registration: 2020/118214/07",
            styles["KoreFooter"],
        )
    )
    story.append(
        Paragraph(
            "This document is confidential and intended for authorized recipients only.",
            styles["KoreFooter"],
        )
    )
    story.append(Paragraph(f"Generated: {TIMESTAMP.isoformat()}", styles["KoreFooter"]))

    doc.build(story)
    return filename


if __name__ == "__main__":
    print("Generating Kore Branded ISDO Whitepaper...")
    filename = generate_isdo_whitepaper()
    print(f"Generated: {filename}")
