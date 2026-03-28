#!/usr/bin/env python3
"""
Generate Kore Branded KoreNet Whitepaper PDF
==============================================
Creates a comprehensive KoreNet - Global Financial Infrastructure Platform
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
KORE_DEEP_BLUE = colors.HexColor('#1a237e')
KORE_ROYAL = colors.HexColor('#283593')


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


def create_royal_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_DEEP_BLUE), ('TEXTCOLOR', (0, 0), (-1, 0), KORE_GOLD),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e8eaf6')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9fa8da')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_korenet_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KORENET_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreNet", styles['KoreTitle']))
    story.append(Paragraph("Global Quantum Financial Infrastructure Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("THE FUTURE OF FINANCIAL INFRASTRUCTURE. TODAY.", styles['SectionHeader']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 10.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))
    toc_items = [
        ("1. Executive Summary", "3"), ("2. The Challenge: Legacy Financial Infrastructure", "5"),
        ("3. KoreNet Vision &amp; Platform Overview", "7"), ("4. KoreISO 6-Layer Architecture", "9"),
        ("5. Core Service Ecosystem (70+ Services)", "11"), ("6. Quantum Security Framework", "13"),
        ("7. Settlement Infrastructure", "15"), ("8. Payment &amp; Routing", "17"),
        ("9. Identity &amp; Compliance", "19"), ("10. AI &amp; Intelligence Layer", "21"),
        ("11. Monitoring &amp; Operations", "23"), ("12. Network &amp; Mesh Infrastructure", "25"),
        ("13. API Gateway &amp; Integration", "27"), ("14. Deployment &amp; Global Infrastructure", "29"),
        ("15. Conclusion &amp; Vision", "31"),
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
        "KoreNet is a comprehensive, quantum-secured global financial infrastructure platform "
        "built by Kore Collective (Pty) Ltd. With 70+ microservices organized across a 6-layer "
        "architecture (KoreISO SuperPak), KoreNet provides end-to-end financial services "
        "including payment processing, settlement, custody, identity, compliance, and network "
        "coordination\u2014all secured by quantum-resistant cryptography and operating at "
        "100,000+ transactions per second with T+0 settlement.",
        styles['KoreBody']))
    story.append(Paragraph(
        "KoreNet integrates traditional banking rails (SWIFT, SEPA, FEDWIRE, ACH, CHAPS, RTP, PIX) "
        "with blockchain networks, CBDC bridges, and a global mesh network topology to create "
        "a unified financial infrastructure that serves retail, institutional, and sovereign "
        "clients across 200+ jurisdictions.",
        styles['KoreBody']))
    story.append(Paragraph('"One infrastructure. Every financial service. Quantum-secured. Global."', styles['Quote']))

    metrics_data = [
        ["Metric", "Value"],
        ["Version", "10.7.7"],
        ["Microservices", "70+ across 6 architectural layers"],
        ["Total Services (KoreISO)", "180+ in full SuperPak deployment"],
        ["Transaction Throughput", "100,000+ TPS"],
        ["Settlement Speed", "T+0 (instant) across all rails"],
        ["Settlement Latency", "&lt;500ms end-to-end"],
        ["Uptime Target", "99.99% (52.6 minutes downtime/year)"],
        ["Quantum Security", "CRYSTALS-Kyber-1024 / Dilithium"],
        ["Global Coverage", "200+ jurisdictions"],
        ["API Gateway", "https://api.korenet.cloud/v1"],
        ["Sandbox", "https://sandbox-api.korenet.cloud/v1"],
    ]
    metrics_table = Table(wrap_cells(metrics_data, styles), colWidths=[2.2*inch, 3.8*inch])
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: LEGACY FINANCIAL INFRASTRUCTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The global financial system runs on infrastructure designed decades ago. Legacy systems "
        "are fragmented, slow, expensive, and increasingly vulnerable to modern threats.",
        styles['KoreBody']))
    challenges = [
        "Fragmentation: Banks, payment processors, and custodians operate on incompatible systems "
        "with no unified infrastructure layer",
        "Settlement Delays: Cross-border SWIFT payments take 1-5 days, locking up trillions "
        "in float and creating reconciliation nightmares",
        "Security Threats: Quantum computing threatens to break current RSA/ECC encryption, "
        "exposing all financial data to future decryption",
        "Compliance Cost: Financial institutions spend $270+ billion annually on compliance, "
        "much of it on manual, duplicative processes",
        "Crypto-Fiat Gap: No unified platform handles both traditional banking and cryptocurrency "
        "custody, payments, and settlement in a single stack",
        "Scalability Limits: Legacy core banking systems cannot handle modern transaction volumes "
        "or the speed demanded by real-time payment schemes",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # Section 3
    story.append(PageBreak())
    story.append(Paragraph("3. KORENET VISION &amp; PLATFORM OVERVIEW", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreNet replaces the fragmented financial technology landscape with a single, "
        "integrated platform that handles every aspect of financial infrastructure.",
        styles['KoreBody']))
    platform_data = [
        ["Domain", "Services", "Key Capability"],
        ["Payments", "KorePay, KorePayX, KoreNow", "Universal payment gateway, T+0 settlement"],
        ["Routing", "KoreRouter, KoreBridge", "Intelligent multi-rail payment routing"],
        ["Custody", "KoreVault, KoreSafe", "Quantum-secured crypto and fiat custody"],
        ["Identity", "KoreID, KorePassport", "Universal identity with 34-char format"],
        ["Compliance", "Compliance, Governance", "Automated multi-jurisdictional compliance"],
        ["Network", "KoreMesh, KoreTunnel", "Global infinity mesh with Investec hub"],
        ["Monitoring", "KorePulse, KoreDoctor", "Real-time health and auto-remediation"],
        ["Orchestration", "KoreOrchestrator", "50+ module workflow coordination"],
        ["Governance", "KoreNation, KoreHQ", "Sovereign network and command center"],
        ["Unified", "OneKore, One.KoreNet", "Consolidated ecosystem view"],
    ]
    platform_table = Table(wrap_cells(platform_data, styles), colWidths=[1.2*inch, 2.3*inch, 2.5*inch])
    platform_table.setStyle(create_royal_table_style())
    story.append(platform_table)

    # Section 4
    story.append(PageBreak())
    story.append(Paragraph("4. KOREISO 6-LAYER ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreNet is organized into the KoreISO SuperPak architecture\u2014a 6-layer model that "
        "separates concerns while enabling seamless cross-layer integration.",
        styles['KoreBody']))
    layer_data = [
        ["Layer", "Name", "Key Services"],
        ["Layer 1", "Ledger Layer", "fabric-data, koreledger, korevault, korevalues"],
        ["Layer 2", "Transaction Layer", "settlement, korerouter, korenow, koretunnel, bitcoin-service"],
        ["Layer 3", "Smart Contract Layer", "smartcontract, flashloan, flashmint, isdo, stablecoin"],
        ["Layer 4", "Liquidity &amp; Asset Mgmt", "lick, treasury, korebridge, korepulse, mesh, onekore"],
        ["Layer 5", "Compliance &amp; Regulation", "compliance, governance, koreid, verify, security"],
        ["Layer 6", "Interface &amp; Integration", "korenet-api, korehq, quest, sentinel, korenation"],
    ]
    layer_table = Table(wrap_cells(layer_data, styles), colWidths=[0.8*inch, 1.7*inch, 3.5*inch])
    layer_table.setStyle(create_table_style())
    story.append(layer_table)

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. CORE SERVICE ECOSYSTEM (70+ SERVICES)", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The KoreNet ecosystem consists of 70+ microservices, each purpose-built for a specific "
        "domain within the financial infrastructure.",
        styles['KoreBody']))
    services_data = [
        ["Category", "Count", "Example Services"],
        ["Core Financial", "15", "KorePay, Settlement, Treasury, FX, KoreNow, LICK"],
        ["Security &amp; Identity", "10", "KoreVault, KoreID, KoreGuard, Sentinel, LICK, Quantum"],
        ["AI/ML", "8", "NvidiaAI, SymbolicAI, KoreAI, SniffSniff, DefraudSniff"],
        ["Blockchain", "8", "Escrow, SmartContracts, Stablecoin, BitcoinService, AtomicSwap"],
        ["Network &amp; Mesh", "7", "KoreMesh, GlobalMesh, KoreTunnel, ApiKoreMesh, SignalR"],
        ["Monitoring", "6", "KorePulse, KoreDoctor, Watchdog, Hummingbird"],
        ["Integration", "8", "KoreRouter, KoreBridge, KoreOrchestrator, KoreNation"],
        ["Universal", "8", "ULL, UCC, UFG, Morrison, OneKore, One.KoreNet, KoreValues"],
    ]
    services_table = Table(wrap_cells(services_data, styles), colWidths=[1.5*inch, 0.8*inch, 3.7*inch])
    services_table.setStyle(create_royal_table_style())
    story.append(services_table)

    # Section 6
    story.append(PageBreak())
    story.append(Paragraph("6. QUANTUM SECURITY FRAMEWORK", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreNet implements a comprehensive quantum security framework based on the QU.E.S.T. "
        "(Quantum-Secured Enterprise Settlement Technology) system.",
        styles['KoreBody']))
    quantum_data = [
        ["Component", "Algorithm", "Purpose"],
        ["Key Exchange", "CRYSTALS-Kyber-1024", "Post-quantum key encapsulation"],
        ["Digital Signatures", "CRYSTALS-Dilithium", "Post-quantum authentication"],
        ["Symmetric Encryption", "AES-256-GCM", "Data encryption at rest and in transit"],
        ["Transport", "TLS 1.3 + PQ", "Hybrid classical+quantum transport security"],
        ["Key Rotation", "Root: 90 days, Tx: 24 hours", "Regular cryptographic key rotation"],
        ["Quantum Handshake", "Custom protocol", "Service-to-service quantum authentication"],
    ]
    quantum_table = Table(wrap_cells(quantum_data, styles), colWidths=[1.5*inch, 2*inch, 2.5*inch])
    quantum_table.setStyle(create_table_style())
    story.append(quantum_table)

    # Section 7
    story.append(PageBreak())
    story.append(Paragraph("7. SETTLEMENT INFRASTRUCTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    rails_data = [
        ["Rail", "Region", "Settlement Speed", "Standard"],
        ["SWIFT", "Global", "T+0 (via gpi acceleration)", "MT103 / PACS008"],
        ["SEPA", "Europe", "T+0 (SEPA Instant)", "ISO 20022"],
        ["FEDWIRE", "United States", "T+0 (same-day)", "Fedwire format"],
        ["ACH", "United States", "T+1 / same-day", "NACHA format"],
        ["CHAPS", "United Kingdom", "T+0 (same-day)", "CHAPS format"],
        ["RTP", "United States", "T+0 (instant)", "ISO 20022"],
        ["PIX", "Brazil", "T+0 (instant)", "PIX dictionary"],
        ["KoreBridge", "Global (crypto)", "&lt;500ms", "KoreNet proprietary"],
        ["KoreNow", "Global", "T+0 (instant)", "KoreNet native"],
    ]
    rails_table = Table(wrap_cells(rails_data, styles), colWidths=[1.1*inch, 1.3*inch, 1.6*inch, 2*inch])
    rails_table.setStyle(create_royal_table_style())
    story.append(rails_table)

    # Section 8
    story.append(PageBreak())
    story.append(Paragraph("8. PAYMENT &amp; ROUTING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreNet's payment infrastructure consists of KorePay (universal gateway), KoreRouter "
        "(intelligent routing), and KoreNow (instant settlement) working together to process "
        "100,000+ TPS with T+0 settlement across all rails.",
        styles['KoreBody']))
    payment_data = [
        ["Service", "Function", "Key Features"],
        ["KorePay", "Universal payment gateway", "Unified API, batch processing, reconciliation"],
        ["KorePayX", "Extended payments", "Multi-party, conditional, subscription payments"],
        ["KoreRouter", "Intelligent routing", "gRPC, ISO 20022, ML optimization, 7+ rails"],
        ["KoreNow", "Instant settlement", "Real-time, 30+ payment rails, v77777.7.7"],
        ["Settlement", "Settlement matrix", "T+0, multi-rail, automated finality"],
        ["KoreBridge", "Cross-chain bridge", "Atomic swaps, &lt;500ms, multi-chain"],
    ]
    payment_table = Table(wrap_cells(payment_data, styles), colWidths=[1.2*inch, 1.8*inch, 3*inch])
    payment_table.setStyle(create_table_style())
    story.append(payment_table)

    # Section 9
    story.append(PageBreak())
    story.append(Paragraph("9. IDENTITY &amp; COMPLIANCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    identity_data = [
        ["Service", "Function", "Integration"],
        ["KoreID", "Universal digital identity", "34-char format, biometric, multi-factor"],
        ["KorePassport", "Identity verification", "Document verification, liveness detection"],
        ["Compliance", "Regulatory compliance", "KYC/AML/CFT, sanctions, FATF Travel Rule"],
        ["Governance", "Policy management", "Rule engine, regulatory framework mapping"],
        ["KoreChain", "Audit ledger", "Immutable audit trail, compliance evidence"],
    ]
    identity_table = Table(wrap_cells(identity_data, styles), colWidths=[1.2*inch, 2*inch, 2.8*inch])
    identity_table.setStyle(create_royal_table_style())
    story.append(identity_table)

    # Section 10
    story.append(PageBreak())
    story.append(Paragraph("10. AI &amp; INTELLIGENCE LAYER", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    ai_data = [
        ["AI Service", "Purpose", "Technology"],
        ["NvidiaAIFoundry", "GPU-accelerated AI inference", "NVIDIA NIM, TensorRT"],
        ["SymbolicAI", "Rule-based reasoning engine", "Symbolic logic, knowledge graphs"],
        ["KoreAI", "Financial AI models", "Custom ML models for finance"],
        ["SniffSniff", "Anomaly detection", "LSTM, Isolation Forest, behavioral analysis"],
        ["DefraudSniff", "Fraud detection", "Real-time transaction scoring"],
        ["Benjii", "AI assistant persona", "NLP, conversational AI"],
        ["Sentinel", "Security AI", "Threat detection, pattern analysis"],
        ["Hummingbird", "Transaction tracing", "High-speed trace analysis"],
    ]
    ai_table = Table(wrap_cells(ai_data, styles), colWidths=[1.5*inch, 2*inch, 2.5*inch])
    ai_table.setStyle(create_table_style())
    story.append(ai_table)

    # Section 11
    story.append(PageBreak())
    story.append(Paragraph("11. MONITORING &amp; OPERATIONS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    monitoring_data = [
        ["Service", "Function"],
        ["KorePulse", "Real-time health monitoring, metrics collection, AI anomaly detection"],
        ["KoreDoctor", "Automated diagnostics and remediation workflows"],
        ["Watchdog", "System surveillance and state monitoring"],
        ["Hummingbird", "High-speed transaction tracing and latency analysis"],
        ["SniffSniff", "ML-based anomaly detection and behavioral analysis"],
        ["KoreOrchestrator", "50+ module workflow coordination and orchestration"],
    ]
    monitoring_table = Table(wrap_cells(monitoring_data, styles), colWidths=[1.5*inch, 4.5*inch])
    monitoring_table.setStyle(create_royal_table_style())
    story.append(monitoring_table)

    # Section 12
    story.append(PageBreak())
    story.append(Paragraph("12. NETWORK &amp; MESH INFRASTRUCTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    network_data = [
        ["Service", "Function"],
        ["KoreMesh", "Global infinity mesh network with Investec hub, 500+ nodes"],
        ["GlobalMesh", "Extended global mesh with cross-region connectivity"],
        ["KoreTunnel", "Quantum-encrypted secure tunneling (gRPC, port 50051)"],
        ["ApiKoreMesh", "External API gateway for mesh network access"],
        ["KoreNation", "Sovereign network coordination across 200+ jurisdictions"],
        ["SignalR", "Real-time bidirectional communication for live updates"],
    ]
    network_table = Table(wrap_cells(network_data, styles), colWidths=[1.5*inch, 4.5*inch])
    network_table.setStyle(create_table_style())
    story.append(network_table)

    # Section 13
    story.append(PageBreak())
    story.append(Paragraph("13. API GATEWAY &amp; INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    api_data = [
        ["API", "Endpoint", "Purpose"],
        ["Banking API", "https://api.korenet.cloud/v1", "Full banking and financial services"],
        ["Crypto Custody", "https://vault.korenet.cloud/v1", "Vault and custody operations"],
        ["Sandbox", "https://sandbox-api.korenet.cloud/v1", "Testing and development"],
        ["gRPC Router", "router.korenet.cloud:50051", "Payment routing (gRPC)"],
        ["Mesh Gateway", "apikoremesh.korenet.cloud", "Mesh network API access"],
        ["WebSocket", "wss://api.korenet.cloud/ws", "Real-time event streaming"],
    ]
    api_table = Table(wrap_cells(api_data, styles), colWidths=[1.2*inch, 2.5*inch, 2.3*inch])
    api_table.setStyle(create_royal_table_style())
    story.append(api_table)

    # Section 14
    story.append(PageBreak())
    story.append(Paragraph("14. DEPLOYMENT &amp; GLOBAL INFRASTRUCTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    deploy_data = [
        ["Parameter", "Value"],
        ["Container Registry", "korenetsacr.azurecr.io"],
        ["Kubernetes Cluster", "akskoreneet (korenetprod)"],
        ["Regions", "DE (Frankfurt), CH (Zurich), US (Virginia), SG (Singapore)"],
        ["Primary Hub", "Investec, Johannesburg, South Africa"],
        ["DR Strategy", "DE > CH > US > SG failover chain"],
        ["Total Services", "70+ microservices in production"],
        ["Infrastructure", "Azure Kubernetes Service (AKS)"],
        ["CI/CD", "GitHub Actions + ArgoCD"],
        ["Monitoring", "Prometheus + Grafana + KorePulse"],
    ]
    deploy_table = Table(wrap_cells(deploy_data, styles), colWidths=[2.2*inch, 3.8*inch])
    deploy_table.setStyle(create_table_style())
    story.append(deploy_table)

    # Section 15
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION &amp; VISION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreNet represents a paradigm shift in financial infrastructure\u2014replacing decades of "
        "fragmented, legacy systems with a single, quantum-secured, globally distributed platform "
        "that handles every aspect of modern finance. With 70+ microservices, 6 architectural "
        "layers, T+0 settlement across all rails, and quantum-resistant security, KoreNet is not "
        "just keeping pace with the future of finance\u2014it is defining it.",
        styles['KoreBody']))

    roadmap_data = [
        ["Phase", "Timeline", "Deliverables"],
        ["Phase 1: Foundation", "Completed", "Core services, 7 rails, quantum security, v10.7.7"],
        ["Phase 2: AI Layer", "Q2 2026", "Full AI/ML integration, predictive analytics"],
        ["Phase 3: CBDC Native", "Q3 2026", "15+ CBDC bridges, direct central bank integration"],
        ["Phase 4: Autonomous", "Q4 2026", "Self-healing, self-optimizing infrastructure"],
        ["Phase 5: Quantum Native", "Q1 2027", "Full quantum computing integration"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1.5*inch, 1.3*inch, 3.2*inch])
    roadmap_table.setStyle(create_royal_table_style())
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
    generate_korenet_whitepaper()
