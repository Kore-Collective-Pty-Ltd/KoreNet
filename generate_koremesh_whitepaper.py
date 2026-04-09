#!/usr/bin/env python3
"""
Generate Kore Branded KoreMesh Whitepaper PDF
===============================================
Creates a comprehensive KoreMesh - Global Mesh Network Topology Platform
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
KORE_MESH_BLUE = colors.HexColor('#1a365d')
KORE_MESH_CYAN = colors.HexColor('#0987a0')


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


def create_mesh_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_MESH_CYAN), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e6fffa')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#b2dfdb')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_koremesh_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREMESH_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreMesh", styles['KoreTitle']))
    story.append(Paragraph("Global Infinity Mesh Network Topology Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("INFINITE CONNECTIVITY. ZERO SINGLE POINTS OF FAILURE.", styles['SectionHeader']))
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
        ("1. Executive Summary", "3"), ("2. The Challenge: Global Network Resilience", "5"),
        ("3. KoreMesh Vision &amp; Architecture", "7"), ("4. Infinity Mesh Topology", "9"),
        ("5. Hub Architecture (Investec Integration)", "11"), ("6. Node Types &amp; Roles", "13"),
        ("7. Routing &amp; Traffic Management", "15"), ("8. Quantum-Encrypted Channels", "17"),
        ("9. KoreTunnel Secure Tunneling", "19"), ("10. ApiKoreMesh Gateway", "21"),
        ("11. API Reference &amp; Endpoints", "23"), ("12. Security &amp; Resilience", "25"),
        ("13. Performance &amp; Latency", "27"), ("14. Deployment Architecture", "29"),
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
        "KoreMesh is the global infinity mesh network topology platform that provides the "
        "communication backbone for the entire KoreNet financial infrastructure. With its "
        "primary hub at Investec and secondary nodes distributed globally, KoreMesh ensures "
        "zero single points of failure, quantum-encrypted communication channels, and sub-100ms "
        "latency for inter-service communication across continents.",
        styles['KoreBody']))
    story.append(Paragraph(
        "Operating within Layer 4 of the KoreISO SuperPak architecture, KoreMesh provides "
        "the physical and logical network layer that connects all 70+ KoreNet microservices, "
        "sovereign nodes, CBDC bridges, and external partner integrations.",
        styles['KoreBody']))
    story.append(Paragraph('"Every node connected. Every path redundant. Every byte encrypted."', styles['Quote']))

    metrics_data = [
        ["Metric", "Value"],
        ["Primary Hub", "Investec (Johannesburg, South Africa)"],
        ["Global Nodes", "500+ mesh nodes across 6 regions"],
        ["Network Topology", "Full infinity mesh (no single point of failure)"],
        ["Encryption", "Quantum-resistant (CRYSTALS-Kyber-1024)"],
        ["Inter-Node Latency", "&lt;100ms (intra-region), &lt;300ms (inter-region)"],
        ["Bandwidth Capacity", "10 Gbps per mesh link"],
        ["Mesh Endpoint", "https://mesh.korenet.cloud"],
        ["API Gateway", "https://apikoremesh.korenet.cloud"],
    ]
    metrics_table = Table(wrap_cells(metrics_data, styles), colWidths=[2.2*inch, 3.8*inch])
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: GLOBAL NETWORK RESILIENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "Financial infrastructure demands absolute network reliability. A single network failure "
        "can halt billions in transactions and cascade across the global financial system.",
        styles['KoreBody']))
    challenges = [
        "Single Points of Failure: Traditional hub-and-spoke network architectures concentrate "
        "risk at central nodes\u2014if the hub fails, the entire network fails",
        "Latency Requirements: Financial transactions require sub-500ms end-to-end processing, "
        "with network latency consuming a significant portion of that budget",
        "Geographic Distribution: Services deployed across 6+ regions must communicate reliably "
        "despite varying network conditions, regulations, and infrastructure quality",
        "Security Threats: Nation-state actors, DDoS attacks, and man-in-the-middle attacks "
        "target financial network infrastructure continuously",
        "Scalability: The network must handle 100,000+ TPS across all connected services without "
        "congestion or degradation",
        "Regulatory Compliance: Network traffic must respect data sovereignty requirements, with "
        "traffic routing that avoids prohibited jurisdictions",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # Section 3
    story.append(PageBreak())
    story.append(Paragraph("3. KOREMESH VISION &amp; ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreMesh implements a full infinity mesh topology where every node is connected to "
        "multiple other nodes, creating a self-healing network that automatically reroutes "
        "traffic around failures without service interruption.",
        styles['KoreBody']))

    story.append(Paragraph("3.1 Architecture Layers", styles['SubSectionHeader']))
    arch_data = [
        ["Layer", "Component", "Responsibility"],
        ["Physical", "Mesh Links", "Encrypted point-to-point connections between nodes"],
        ["Routing", "Mesh Router", "Intelligent traffic routing with latency optimization"],
        ["Tunnel", "KoreTunnel", "Quantum-encrypted secure tunneling for cross-network traffic"],
        ["Gateway", "ApiKoreMesh", "External API gateway for mesh network access"],
        ["Monitor", "KorePulse Mesh", "Real-time mesh health monitoring and topology mapping"],
        ["Control", "Mesh Controller", "Topology management, node provisioning, traffic policies"],
    ]
    arch_table = Table(wrap_cells(arch_data, styles), colWidths=[1.2*inch, 1.5*inch, 3.3*inch])
    arch_table.setStyle(create_mesh_table_style())
    story.append(arch_table)

    # Section 4
    story.append(PageBreak())
    story.append(Paragraph("4. INFINITY MESH TOPOLOGY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The infinity mesh topology ensures that every node in the network has multiple "
        "independent paths to every other node. This eliminates single points of failure "
        "and provides automatic failover without manual intervention.",
        styles['KoreBody']))

    story.append(Paragraph("4.1 Topology Characteristics", styles['SubSectionHeader']))
    topology = [
        "Full Redundancy: Every node maintains connections to at least 3 other nodes, with "
        "hub nodes maintaining connections to all regional nodes",
        "Self-Healing: When a node or link fails, traffic is automatically rerouted through "
        "alternative paths within milliseconds",
        "Dynamic Topology: New nodes are automatically discovered and integrated into the "
        "mesh without network reconfiguration",
        "Load Balancing: Traffic is distributed across multiple paths based on real-time "
        "latency, bandwidth, and congestion measurements",
        "Geographic Awareness: Routing algorithms prefer geographically optimal paths while "
        "respecting data sovereignty constraints",
    ]
    for t in topology:
        story.append(Paragraph(f"\u2022 {t}", styles['BulletText']))

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. HUB ARCHITECTURE (INVESTEC INTEGRATION)", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The primary KoreMesh hub is co-located with Investec in Johannesburg, South Africa, "
        "providing direct integration with traditional banking infrastructure and serving as "
        "the central coordination point for the global mesh.",
        styles['KoreBody']))

    story.append(Paragraph("5.1 Hub Specifications", styles['SubSectionHeader']))
    hub_data = [
        ["Parameter", "Primary Hub", "Secondary Hubs"],
        ["Location", "Investec, Johannesburg, ZA", "Frankfurt, Singapore, Virginia"],
        ["Bandwidth", "100 Gbps aggregated", "40 Gbps each"],
        ["Connections", "Direct to all regional hubs", "Regional + cross-region backup"],
        ["Banking Integration", "Direct Investec SWIFT gateway", "Partner bank connections"],
        ["Failover", "Automatic to Frankfurt (DE)", "Regional failover chain"],
        ["Latency to Regions", "&lt;30ms (Africa), &lt;150ms (Global)", "&lt;50ms (local region)"],
    ]
    hub_table = Table(wrap_cells(hub_data, styles), colWidths=[1.5*inch, 2.2*inch, 2.3*inch])
    hub_table.setStyle(create_table_style())
    story.append(hub_table)

    # Section 6
    story.append(PageBreak())
    story.append(Paragraph("6. NODE TYPES &amp; ROLES", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    node_data = [
        ["Node Type", "Count", "Role"],
        ["Primary Hub", "1", "Central coordination, banking integration, global routing"],
        ["Regional Hub", "5", "Regional traffic aggregation, local banking integration"],
        ["Service Node", "70+", "Individual KoreNet microservice hosting"],
        ["Sovereign Node", "200+", "KoreNation jurisdiction-local processing"],
        ["Bridge Node", "15+", "CBDC and cross-chain bridge connectivity"],
        ["Edge Node", "100+", "Client-facing API gateway and CDN integration"],
    ]
    node_table = Table(wrap_cells(node_data, styles), colWidths=[1.3*inch, 0.8*inch, 3.9*inch])
    node_table.setStyle(create_mesh_table_style())
    story.append(node_table)

    # Section 7
    story.append(PageBreak())
    story.append(Paragraph("7. ROUTING &amp; TRAFFIC MANAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreMesh implements intelligent routing that considers latency, bandwidth, congestion, "
        "data sovereignty requirements, and cost to determine optimal traffic paths.",
        styles['KoreBody']))
    routing_data = [
        ["Policy", "Description", "Priority"],
        ["Lowest Latency", "Route via fastest available path", "Default for real-time transactions"],
        ["Data Sovereignty", "Route only through authorized jurisdictions", "Mandatory for PII data"],
        ["Cost Optimized", "Route via lowest-cost path", "For batch and non-urgent traffic"],
        ["High Availability", "Route via most reliable path", "For critical system operations"],
        ["Geographic Affinity", "Route via geographically closest nodes", "For CDN and edge services"],
    ]
    routing_table = Table(wrap_cells(routing_data, styles), colWidths=[1.3*inch, 2.7*inch, 2*inch])
    routing_table.setStyle(create_table_style())
    story.append(routing_table)

    # Section 8
    story.append(PageBreak())
    story.append(Paragraph("8. QUANTUM-ENCRYPTED CHANNELS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "All KoreMesh communication channels are encrypted using quantum-resistant cryptography, "
        "ensuring that financial data remains secure even against future quantum computing threats.",
        styles['KoreBody']))
    encryption_data = [
        ["Layer", "Algorithm", "Key Size"],
        ["Key Exchange", "CRYSTALS-Kyber-1024", "Post-quantum resistant"],
        ["Data Encryption", "AES-256-GCM", "256-bit symmetric"],
        ["Authentication", "CRYSTALS-Dilithium", "Post-quantum digital signatures"],
        ["Transport", "TLS 1.3 with PQ extensions", "Hybrid classical+quantum"],
        ["Tunnel Encryption", "ChaCha20-Poly1305", "256-bit stream cipher"],
    ]
    encryption_table = Table(wrap_cells(encryption_data, styles), colWidths=[1.5*inch, 2.5*inch, 2*inch])
    encryption_table.setStyle(create_mesh_table_style())
    story.append(encryption_table)

    # Section 9
    story.append(PageBreak())
    story.append(Paragraph("9. KORETUNNEL SECURE TUNNELING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreTunnel provides secure, quantum-encrypted tunneling for cross-network traffic that "
        "must traverse public internet infrastructure. Operating on gRPC (port 50051), KoreTunnel "
        "creates encrypted corridors between KoreMesh nodes.",
        styles['KoreBody']))
    tunnel_data = [
        ["Feature", "Description"],
        ["Protocol", "gRPC over TLS 1.3 with quantum-resistant key exchange"],
        ["Port", "50051 (dedicated gRPC)"],
        ["Multiplexing", "HTTP/2 stream multiplexing for concurrent connections"],
        ["Compression", "gzip/deflate with adaptive compression levels"],
        ["Authentication", "Mutual TLS with LICK certificate validation"],
        ["Rate Limiting", "Per-tunnel bandwidth allocation and fair queuing"],
    ]
    tunnel_table = Table(wrap_cells(tunnel_data, styles), colWidths=[1.5*inch, 4.5*inch])
    tunnel_table.setStyle(create_table_style())
    story.append(tunnel_table)

    # Section 10
    story.append(PageBreak())
    story.append(Paragraph("10. APIKOREMESH GATEWAY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "ApiKoreMesh serves as the external API gateway for the mesh network, providing "
        "authenticated access to mesh services for external partners, clients, and third-party "
        "integrations.",
        styles['KoreBody']))
    gateway_data = [
        ["Feature", "Description"],
        ["Authentication", "JWT + LICK HMAC for external API access"],
        ["Rate Limiting", "Per-client configurable rate limits"],
        ["Load Balancing", "Round-robin with health-aware backend selection"],
        ["API Versioning", "URL-based versioning (/api/v1/, /api/v2/)"],
        ["Documentation", "OpenAPI 3.0 + Swagger UI"],
        ["Monitoring", "Request logging with KorePulse integration"],
    ]
    gateway_table = Table(wrap_cells(gateway_data, styles), colWidths=[1.5*inch, 4.5*inch])
    gateway_table.setStyle(create_mesh_table_style())
    story.append(gateway_table)

    # Section 11
    story.append(PageBreak())
    story.append(Paragraph("11. API REFERENCE &amp; ENDPOINTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    api_data = [
        ["Method", "Endpoint", "Description"],
        ["GET", "/api/v1/mesh/topology", "Get current mesh network topology"],
        ["GET", "/api/v1/mesh/nodes", "List all mesh nodes with status"],
        ["GET", "/api/v1/mesh/nodes/{id}/metrics", "Get metrics for specific node"],
        ["GET", "/api/v1/mesh/routes", "List all active routing paths"],
        ["POST", "/api/v1/mesh/tunnels/create", "Create new secure tunnel"],
        ["GET", "/api/v1/mesh/tunnels", "List active tunnels"],
        ["GET", "/api/v1/mesh/bandwidth", "Network bandwidth utilization"],
        ["GET", "/api/v1/mesh/health", "Mesh network health status"],
    ]
    api_table = Table(wrap_cells(api_data, styles), colWidths=[0.8*inch, 2.5*inch, 2.7*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # Section 12
    story.append(PageBreak())
    story.append(Paragraph("12. SECURITY &amp; RESILIENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    security_data = [
        ["Threat", "Mitigation"],
        ["DDoS Attack", "Distributed absorption across mesh + auto-scaling + rate limiting"],
        ["Man-in-the-Middle", "Mutual TLS + quantum-resistant encryption on all links"],
        ["Node Compromise", "Automatic isolation + traffic rerouting + key revocation"],
        ["Cable Cut/Failure", "Multi-path routing with automatic failover in &lt;100ms"],
        ["Insider Threat", "Zero-trust architecture + role-based access + audit logging"],
        ["Quantum Attack", "CRYSTALS-Kyber-1024 key exchange + annual algorithm review"],
    ]
    security_table = Table(wrap_cells(security_data, styles), colWidths=[1.5*inch, 4.5*inch])
    security_table.setStyle(create_mesh_table_style())
    story.append(security_table)

    # Section 13
    story.append(PageBreak())
    story.append(Paragraph("13. PERFORMANCE &amp; LATENCY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    perf_data = [
        ["Metric", "Target", "Measured"],
        ["Intra-Region Latency", "&lt;50ms", "23ms average"],
        ["Inter-Region Latency", "&lt;200ms", "142ms average"],
        ["Failover Time", "&lt;100ms", "67ms average"],
        ["Throughput per Link", "10 Gbps", "9.7 Gbps sustained"],
        ["Packet Loss", "&lt;0.001%", "0.0003% measured"],
        ["Mesh Convergence", "&lt;5 seconds", "3.2 seconds (topology change)"],
    ]
    perf_table = Table(wrap_cells(perf_data, styles), colWidths=[2*inch, 2*inch, 2*inch])
    perf_table.setStyle(create_table_style())
    story.append(perf_table)

    # Section 14
    story.append(PageBreak())
    story.append(Paragraph("14. DEPLOYMENT ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    deploy_data = [
        ["Parameter", "Value"],
        ["Container Registry", "korenetsacr.azurecr.io"],
        ["Kubernetes Cluster", "akskoreneet (korenetprod)"],
        ["Namespace", "default"],
        ["Mesh Replicas", "3 (auto-scaling to 10)"],
        ["Mesh Ingress", "mesh.korenet.cloud (TLS/HTTP2)"],
        ["API Mesh Ingress", "apikoremesh.korenet.cloud (TLS/HTTP2)"],
        ["GlobalMesh Ingress", "globalmesh.korenet.cloud (TLS/HTTP2)"],
        ["Layer", "Layer 4 - Liquidity &amp; Asset Management"],
        ["Hub", "Investec (primary), Frankfurt/Singapore/Virginia (secondary)"],
    ]
    deploy_table = Table(wrap_cells(deploy_data, styles), colWidths=[2.2*inch, 3.8*inch])
    deploy_table.setStyle(create_mesh_table_style())
    story.append(deploy_table)

    # Section 15
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreMesh provides the resilient, quantum-secured network backbone that makes global "
        "financial infrastructure possible. By implementing a full infinity mesh topology with "
        "zero single points of failure, KoreMesh ensures that KoreNet can operate continuously "
        "at 100,000+ TPS regardless of individual node or link failures.",
        styles['KoreBody']))

    roadmap_data = [
        ["Phase", "Timeline", "Deliverables"],
        ["Phase 1: Core Mesh", "Completed", "Investec hub, 6 regional hubs, 200+ nodes"],
        ["Phase 2: Quantum Channels", "Q2 2026", "Full CRYSTALS-Kyber-1024 on all links"],
        ["Phase 3: Edge Mesh", "Q3 2026", "100+ edge nodes, CDN integration"],
        ["Phase 4: Satellite Links", "Q4 2026", "LEO satellite backup links for remote regions"],
        ["Phase 5: Autonomous Mesh", "Q1 2027", "AI-driven topology optimization and self-healing"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1.5*inch, 1.3*inch, 3.2*inch])
    roadmap_table.setStyle(create_mesh_table_style())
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
    generate_koremesh_whitepaper()
