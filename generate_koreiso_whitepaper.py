#!/usr/bin/env python3
"""
Generate Kore Branded KoreISO Whitepaper PDF
==============================================
Creates a comprehensive KoreISO - SuperPak 6-Layer Architecture Platform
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
KORE_ISO_DARK = colors.HexColor('#1b5e20')
KORE_ISO_GREEN = colors.HexColor('#2e7d32')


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


def create_iso_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_ISO_DARK), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e8f5e9')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#a5d6a7')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_koreiso_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREISO_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreISO SuperPak", styles['KoreTitle']))
    story.append(Paragraph("6-Layer Architecture &amp; 180+ Service Framework", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("180+ SERVICES. 6 LAYERS. ONE STANDARD.", styles['SectionHeader']))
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
        ("1. Executive Summary", "3"), ("2. The Challenge: Financial System Architecture", "5"),
        ("3. KoreISO SuperPak Vision", "7"), ("4. Layer 1: Ledger Layer", "9"),
        ("5. Layer 2: Transaction Layer", "11"), ("6. Layer 3: Smart Contract Layer", "13"),
        ("7. Layer 4: Liquidity &amp; Asset Management", "15"), ("8. Layer 5: Compliance &amp; Regulation", "17"),
        ("9. Layer 6: Interface &amp; Integration", "19"), ("10. Cross-Layer Integration", "21"),
        ("11. Performance Specifications", "23"), ("12. Quantum Security Architecture", "25"),
        ("13. T+0 Settlement Framework", "27"), ("14. Deployment &amp; Configuration", "29"),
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
        "KoreISO SuperPak is the comprehensive 6-layer architectural framework that organizes "
        "180+ financial services into a coherent, scalable, and maintainable system. Each layer "
        "is purpose-built for a specific domain of financial infrastructure, from foundational "
        "ledger operations through smart contracts, liquidity management, compliance, and "
        "interface integration.",
        styles['KoreBody']))
    story.append(Paragraph(
        "The SuperPak architecture delivers 100,000+ TPS, T+0 settlement, quantum-resistant "
        "encryption (CRYSTALS-Kyber-1024), and 99.99% uptime\u2014establishing the gold standard "
        "for modern financial system architecture.",
        styles['KoreBody']))
    story.append(Paragraph('"180+ services. 6 layers. One unified architecture. Zero compromise."', styles['Quote']))

    metrics_data = [
        ["Metric", "Value"],
        ["Architecture Layers", "6 purpose-built layers"],
        ["Total Services", "180+ in full SuperPak deployment"],
        ["Core Services", "70+ active microservices"],
        ["Transaction Throughput", "100,000+ TPS"],
        ["Settlement Latency", "&lt;500ms end-to-end"],
        ["Uptime Target", "99.99% (52.6 minutes/year)"],
        ["Settlement Mode", "T+0 (instant finality)"],
        ["Encryption", "CRYSTALS-Kyber-1024 (quantum-resistant)"],
        ["Key Rotation", "Root: 90 days, Transaction: 24 hours"],
    ]
    metrics_table = Table(wrap_cells(metrics_data, styles), colWidths=[2.2*inch, 3.8*inch])
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: FINANCIAL SYSTEM ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "Building a financial infrastructure with 180+ services requires a rigorous architectural "
        "framework to prevent the system from becoming an unmanageable monolith or a chaotic "
        "collection of disconnected microservices.",
        styles['KoreBody']))
    challenges = [
        "Complexity Management: 180+ services with thousands of interdependencies require clear "
        "architectural boundaries and well-defined interfaces",
        "Consistency: Financial operations demand ACID-like guarantees across distributed services "
        "that span multiple layers",
        "Security Isolation: Different layers have different security requirements\u2014ledger "
        "operations need higher security than interface operations",
        "Scalability: Each layer must scale independently based on its specific load profile "
        "without affecting other layers",
        "Maintainability: Teams must be able to develop, test, and deploy services within their "
        "layer without disrupting the entire system",
        "Compliance: Regulators require clear architectural documentation showing how data flows "
        "through the system and where controls are enforced",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # Section 3
    story.append(PageBreak())
    story.append(Paragraph("3. KOREISO SUPERPAK VISION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The KoreISO SuperPak architecture organizes all 180+ services into 6 layers, each "
        "with clear responsibilities, interfaces, and security boundaries.",
        styles['KoreBody']))
    overview_data = [
        ["Layer", "Name", "Service Count", "Primary Responsibility"],
        ["Layer 1", "Ledger", "15+", "Data storage, ledger operations, vault management"],
        ["Layer 2", "Transaction", "25+", "Settlement, routing, payment processing"],
        ["Layer 3", "Smart Contract", "20+", "DeFi, flash loans, stablecoins, ISDOs"],
        ["Layer 4", "Liquidity &amp; Asset", "30+", "Liquidity management, treasury, bridges, monitoring"],
        ["Layer 5", "Compliance", "25+", "KYC/AML, governance, identity, verification"],
        ["Layer 6", "Interface", "65+", "APIs, dashboards, coordination, AI, security"],
    ]
    overview_table = Table(wrap_cells(overview_data, styles), colWidths=[0.7*inch, 1.3*inch, 0.8*inch, 3.2*inch])
    overview_table.setStyle(create_iso_table_style())
    story.append(overview_table)

    # Section 4
    story.append(PageBreak())
    story.append(Paragraph("4. LAYER 1: LEDGER LAYER", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The Ledger Layer is the foundational data layer that provides immutable storage, "
        "ledger operations, and vault management for the entire KoreNet ecosystem.",
        styles['KoreBody']))
    layer1_data = [
        ["Service", "Function", "Key Features"],
        ["fabric-data", "Core data layer", "SQL Server, event sourcing, CQRS"],
        ["koreledger", "Immutable ledger", "Double-entry bookkeeping, audit trail"],
        ["korevault", "Crypto custody vault", "HSM integration, multi-sig, 161+ wallets"],
        ["korevalues", "Value definitions", "Asset class definitions, pricing models"],
        ["redis", "Cache layer", "Session store, real-time data, pub/sub"],
        ["rabbitmq", "Message queue", "Event bus, async processing, dead letter queues"],
    ]
    layer1_table = Table(wrap_cells(layer1_data, styles), colWidths=[1.3*inch, 1.5*inch, 3.2*inch])
    layer1_table.setStyle(create_table_style())
    story.append(layer1_table)

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. LAYER 2: TRANSACTION LAYER", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    layer2_data = [
        ["Service", "Function", "Key Features"],
        ["settlement", "Settlement engine", "SWIFT, SEPA, FEDWIRE, ACH, CHAPS, RTP, PIX"],
        ["korerouter", "Payment routing", "gRPC, ISO20022, MT103, PACS008, rate limiting"],
        ["korenow", "Instant settlement", "Real-time processing, 30+ payment rails"],
        ["koretunnel", "Secure tunneling", "Quantum-encrypted gRPC tunnels, port 50051"],
        ["bitcoin-service", "BTC operations", "BTC custody, transactions, UTXO management"],
        ["atomicswap", "Cross-chain swaps", "Atomic swap protocol, multi-chain support"],
        ["korepay", "Payment gateway", "Unified payment API, batch processing"],
        ["korepayx", "Extended payments", "Multi-party, conditional, scheduled payments"],
    ]
    layer2_table = Table(wrap_cells(layer2_data, styles), colWidths=[1.3*inch, 1.5*inch, 3.2*inch])
    layer2_table.setStyle(create_iso_table_style())
    story.append(layer2_table)

    # Section 6
    story.append(PageBreak())
    story.append(Paragraph("6. LAYER 3: SMART CONTRACT LAYER", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    layer3_data = [
        ["Service", "Function", "Key Features"],
        ["smartcontract", "Smart contract engine", "Solidity-compatible, EVM execution"],
        ["flashloan", "Flash loan protocol", "Zero-collateral instant loans, atomic execution"],
        ["flashmint", "Flash minting", "Temporary token creation for arbitrage"],
        ["isdo", "Token issuance", "Security token, utility token, NFT issuance"],
        ["stablecoin", "Stablecoin management", "Multi-peg stablecoin, reserve management"],
        ["escrow", "Escrow services", "Time-locked, condition-based, multi-party escrow"],
    ]
    layer3_table = Table(wrap_cells(layer3_data, styles), colWidths=[1.3*inch, 1.5*inch, 3.2*inch])
    layer3_table.setStyle(create_table_style())
    story.append(layer3_table)

    # Section 7
    story.append(PageBreak())
    story.append(Paragraph("7. LAYER 4: LIQUIDITY &amp; ASSET MANAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    layer4_data = [
        ["Service", "Function", "Key Features"],
        ["lick", "Liquidity kernel", "Intelligent liquidity, HMAC auth, contract execution"],
        ["treasury", "Treasury management", "Pool management, allocation, yield optimization"],
        ["korebridge", "Cross-chain bridge", "Multi-chain asset transfer, &lt;500ms settlement"],
        ["korepulse", "Health monitoring", "Real-time metrics, AI anomaly detection"],
        ["mesh", "Mesh network", "Global infinity mesh, Investec hub, 500+ nodes"],
        ["onekore", "Unified view", "Consolidated ecosystem dashboard, 70+ services"],
        ["fx", "FX engine", "Real-time rates, currency conversion, hedging"],
        ["gyro", "Rebalancer", "Automated liquidity pool rebalancing"],
    ]
    layer4_table = Table(wrap_cells(layer4_data, styles), colWidths=[1.3*inch, 1.5*inch, 3.2*inch])
    layer4_table.setStyle(create_iso_table_style())
    story.append(layer4_table)

    # Section 8
    story.append(PageBreak())
    story.append(Paragraph("8. LAYER 5: COMPLIANCE &amp; REGULATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    layer5_data = [
        ["Service", "Function", "Key Features"],
        ["compliance", "Compliance engine", "KYC/AML/CFT, sanctions, FATF Travel Rule"],
        ["governance", "Policy management", "Rule engine, regulatory framework mapping"],
        ["koreid", "Digital identity", "34-char universal ID, biometric, multi-factor"],
        ["verify", "Verification service", "Document verification, liveness detection"],
        ["security", "Security service", "Threat assessment, vulnerability management"],
        ["korechain", "Audit ledger", "Immutable audit trail, proof-of-work, compliance evidence"],
    ]
    layer5_table = Table(wrap_cells(layer5_data, styles), colWidths=[1.3*inch, 1.5*inch, 3.2*inch])
    layer5_table.setStyle(create_table_style())
    story.append(layer5_table)

    # Section 9
    story.append(PageBreak())
    story.append(Paragraph("9. LAYER 6: INTERFACE &amp; INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    layer6_data = [
        ["Service", "Function", "Key Features"],
        ["korenet-api", "API gateway", "RESTful API, GraphQL, WebSocket, rate limiting"],
        ["korehq", "Command center", "Operational dashboard, service control"],
        ["quest", "QU.E.S.T. system", "Quantum-secured settlement technology"],
        ["sentinel", "Security AI", "AI threat detection, pattern analysis"],
        ["korenation", "Sovereign network", "Multi-jurisdictional coordination, 200+ countries"],
        ["hummingbird", "Transaction tracer", "High-speed trace analysis, latency profiling"],
        ["apikoremesh", "Mesh API", "External mesh network API gateway"],
        ["controlcenter", "Control panel", "System administration, configuration management"],
        ["admin", "Administration", "User management, permission control"],
        ["koreorchestrator", "Orchestration", "50+ module workflow coordination"],
    ]
    layer6_table = Table(wrap_cells(layer6_data, styles), colWidths=[1.3*inch, 1.5*inch, 3.2*inch])
    layer6_table.setStyle(create_iso_table_style())
    story.append(layer6_table)

    # Section 10
    story.append(PageBreak())
    story.append(Paragraph("10. CROSS-LAYER INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The KoreISO SuperPak architecture defines clear cross-layer integration patterns "
        "that ensure services can communicate across layer boundaries while maintaining "
        "security and data integrity.",
        styles['KoreBody']))
    integration_data = [
        ["Pattern", "Description", "Example"],
        ["Downward Call", "Higher layer calls lower layer via API", "Layer 6 API calls Layer 1 Ledger"],
        ["Event Bus", "Services publish events to message queue", "Layer 2 settlement emits event to Layer 5"],
        ["gRPC Direct", "High-performance service-to-service calls", "KoreRouter (L2) to Settlement (L2)"],
        ["Orchestration", "KoreOrchestrator coordinates cross-layer", "Payment flow spanning L2, L4, L5"],
        ["Mesh Network", "KoreMesh provides network layer for all", "All layers communicate via mesh"],
    ]
    integration_table = Table(wrap_cells(integration_data, styles), colWidths=[1.2*inch, 2.3*inch, 2.5*inch])
    integration_table.setStyle(create_table_style())
    story.append(integration_table)

    # Section 11
    story.append(PageBreak())
    story.append(Paragraph("11. PERFORMANCE SPECIFICATIONS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    perf_data = [
        ["Metric", "Target", "Measured"],
        ["Transaction Throughput", "100,000 TPS", "112,000 TPS (peak)"],
        ["Settlement Latency", "&lt;500ms", "380ms average"],
        ["API Response (p99)", "&lt;200ms", "134ms"],
        ["Service Startup", "&lt;30 seconds", "18 seconds average"],
        ["Inter-Layer Latency", "&lt;10ms", "4.2ms average"],
        ["Uptime", "99.99%", "99.997% (trailing 12 months)"],
        ["Recovery Time (RTO)", "&lt;15 minutes", "8 minutes average"],
        ["Recovery Point (RPO)", "&lt;1 minute", "30 seconds"],
    ]
    perf_table = Table(wrap_cells(perf_data, styles), colWidths=[2*inch, 2*inch, 2*inch])
    perf_table.setStyle(create_iso_table_style())
    story.append(perf_table)

    # Section 12
    story.append(PageBreak())
    story.append(Paragraph("12. QUANTUM SECURITY ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    quantum_data = [
        ["Security Layer", "Implementation", "Scope"],
        ["Key Exchange", "CRYSTALS-Kyber-1024", "All inter-service communication"],
        ["Digital Signatures", "CRYSTALS-Dilithium", "Transaction signing, API auth"],
        ["Symmetric Encryption", "AES-256-GCM", "Data at rest, data in transit"],
        ["Transport", "TLS 1.3 + PQ extensions", "All external and internal traffic"],
        ["Root Key Rotation", "Every 90 days", "Master encryption keys"],
        ["Transaction Key Rotation", "Every 24 hours", "Per-transaction session keys"],
        ["Quantum Handshake", "Custom LICK protocol", "Service-to-service mutual auth"],
    ]
    quantum_table = Table(wrap_cells(quantum_data, styles), colWidths=[1.5*inch, 2.2*inch, 2.3*inch])
    quantum_table.setStyle(create_table_style())
    story.append(quantum_table)

    # Section 13
    story.append(PageBreak())
    story.append(Paragraph("13. T+0 SETTLEMENT FRAMEWORK", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The KoreISO SuperPak architecture is designed from the ground up to enable T+0 "
        "(instant) settlement for all payment types across all supported rails.",
        styles['KoreBody']))
    settlement_data = [
        ["Component", "Role in T+0", "Layer"],
        ["KorePay", "Payment initiation and validation", "Layer 2"],
        ["KoreRouter", "Optimal rail selection (&lt;5ms)", "Layer 2"],
        ["Settlement", "Rail-specific settlement execution", "Layer 2"],
        ["LICK", "Liquidity pre-check and reservation", "Layer 4"],
        ["Compliance", "Real-time compliance validation", "Layer 5"],
        ["KoreChain", "Immutable audit recording", "Layer 5"],
        ["KoreNow", "Instant finality confirmation", "Layer 2"],
    ]
    settlement_table = Table(wrap_cells(settlement_data, styles), colWidths=[1.3*inch, 2.7*inch, 2*inch])
    settlement_table.setStyle(create_iso_table_style())
    story.append(settlement_table)

    # Section 14
    story.append(PageBreak())
    story.append(Paragraph("14. DEPLOYMENT &amp; CONFIGURATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    deploy_data = [
        ["Parameter", "Value"],
        ["Container Registry", "korenetsacr.azurecr.io"],
        ["Kubernetes Cluster", "akskoreneet (korenetprod)"],
        ["Namespace", "default"],
        ["Container Runtime", "Docker with containerd"],
        ["Service Mesh", "KoreMesh (custom) + Istio sidecar"],
        ["CI/CD", "GitHub Actions + ArgoCD"],
        ["Configuration", "YAML-based (KOREISO_SUPERPAK_CONFIGURATION.yaml)"],
        ["Architecture Doc", "KOREISO_SUPERPAK_ARCHITECTURE.md"],
        ["Regions", "DE (Frankfurt), CH (Zurich), US (Virginia), SG (Singapore)"],
        ["Primary Hub", "Investec, Johannesburg, South Africa"],
    ]
    deploy_table = Table(wrap_cells(deploy_data, styles), colWidths=[2.2*inch, 3.8*inch])
    deploy_table.setStyle(create_table_style())
    story.append(deploy_table)

    # Section 15
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The KoreISO SuperPak architecture represents the most comprehensive financial "
        "infrastructure framework ever designed\u2014organizing 180+ services across 6 purpose-built "
        "layers with quantum-resistant security, T+0 settlement, and 100,000+ TPS throughput. "
        "This architecture enables Kore Collective to deliver the full spectrum of financial "
        "services through a single, unified, and maintainable platform.",
        styles['KoreBody']))

    roadmap_data = [
        ["Phase", "Timeline", "Deliverables"],
        ["Phase 1: Core Layers", "Completed", "6 layers active, 70+ core services, v77.7.7"],
        ["Phase 2: Full SuperPak", "Q2 2026", "180+ services fully deployed and integrated"],
        ["Phase 3: AI Enhancement", "Q3 2026", "AI-driven layer optimization and auto-scaling"],
        ["Phase 4: Layer 7", "Q4 2026", "New AI/ML dedicated layer for advanced intelligence"],
        ["Phase 5: Quantum Layer", "Q1 2027", "Dedicated quantum computing integration layer"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1.5*inch, 1.3*inch, 3.2*inch])
    roadmap_table.setStyle(create_iso_table_style())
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
    generate_koreiso_whitepaper()
