#!/usr/bin/env python3
"""
Generate Kore Branded KoreRouter Whitepaper PDF
=================================================
Creates a comprehensive KoreRouter - Intelligent Payment Routing Platform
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
KORE_ROUTER_ORANGE = colors.HexColor('#c05621')
KORE_ROUTER_DARK = colors.HexColor('#9c4221')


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


def create_router_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_ROUTER_ORANGE), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fffaf0')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fbd38d')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_korerouter_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREROUTER_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreRouter", styles['KoreTitle']))
    story.append(Paragraph("Intelligent Payment Routing &amp; ISO 20022 Gateway", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("EVERY PAYMENT. OPTIMAL PATH. INSTANT DELIVERY.", styles['SectionHeader']))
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
        ("1. Executive Summary", "3"), ("2. The Challenge: Payment Routing Complexity", "5"),
        ("3. KoreRouter Vision &amp; Architecture", "7"), ("4. gRPC Service Architecture", "9"),
        ("5. ISO 20022 Message Routing", "11"), ("6. MT103 &amp; PACS008 Support", "13"),
        ("7. Routing Rules &amp; Policies", "15"), ("8. Load Balancing &amp; Traffic Management", "17"),
        ("9. Route Metrics &amp; Analytics", "19"), ("10. Intelligent Route Optimization", "21"),
        ("11. API Reference &amp; Endpoints", "23"), ("12. Security &amp; Authentication", "25"),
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
        "KoreRouter is the intelligent payment routing platform within the KoreNet ecosystem, "
        "providing gRPC-based high-performance routing for all payment flows across ISO 20022, "
        "MT103, and PACS008 message standards. Operating within Layer 2 of the KoreISO SuperPak "
        "architecture, KoreRouter determines the optimal path for every payment based on speed, "
        "cost, compliance requirements, and destination capabilities.",
        styles['KoreBody']))
    story.append(Paragraph(
        "With support for dynamic routing rules, load balancing, traffic management, rate limiting, "
        "and real-time analytics, KoreRouter ensures that every payment reaches its destination "
        "through the fastest, most cost-effective, and most compliant path available.",
        styles['KoreBody']))
    story.append(Paragraph('"Every payment. Optimal path. Maximum speed. Minimum cost."', styles['Quote']))

    metrics_data = [
        ["Metric", "Value"],
        ["Routing Protocols", "ISO 20022, MT103, PACS008"],
        ["Service Protocol", "gRPC over TLS 1.3 (port 50051)"],
        ["Payment Rails Routed", "SWIFT, SEPA, FEDWIRE, ACH, CHAPS, RTP, PIX, Crypto"],
        ["Routing Decision Time", "&lt;5ms average"],
        ["Route Management", "Create, update, enable, disable routes"],
        ["Load Balancing", "Weighted round-robin with health-aware selection"],
        ["Rate Limiting", "Per-route and per-client configurable limits"],
        ["Endpoint", "https://router.korenet.cloud:50051"],
    ]
    metrics_table = Table(wrap_cells(metrics_data, styles), colWidths=[2.2*inch, 3.8*inch])
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: PAYMENT ROUTING COMPLEXITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "Routing payments across multiple rails, message formats, and jurisdictions is one of "
        "the most complex challenges in financial infrastructure.",
        styles['KoreBody']))
    challenges = [
        "Multi-Rail Selection: Choosing between SWIFT, SEPA, FEDWIRE, ACH, CHAPS, RTP, PIX, "
        "and crypto rails requires real-time evaluation of speed, cost, and availability",
        "ISO 20022 Migration: Simultaneous support for legacy MT messages and new ISO 20022 "
        "PACS/CAMT formats during the global migration period",
        "Compliance Routing: Different payment corridors have different compliance requirements "
        "that must be evaluated before routing decisions",
        "Cost Optimization: The same payment can cost vastly different amounts depending on the "
        "rail, intermediary banks, and FX conversion path selected",
        "Failover Complexity: When a primary rail is unavailable, payments must be automatically "
        "rerouted to alternative paths without delay",
        "Real-Time Decision Making: Routing decisions must be made in single-digit milliseconds "
        "to maintain T+0 settlement commitments",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # Section 3
    story.append(PageBreak())
    story.append(Paragraph("3. KOREROUTER VISION &amp; ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    arch_data = [
        ["Component", "Function", "Protocol"],
        ["Route Manager", "CRUD operations for routing rules", "gRPC"],
        ["Decision Engine", "Real-time routing decision making", "In-process"],
        ["Load Balancer", "Traffic distribution across rail endpoints", "gRPC"],
        ["Rate Limiter", "Per-route and per-client rate enforcement", "In-process"],
        ["Message Transformer", "ISO 20022/MT103/PACS008 conversion", "gRPC"],
        ["Metrics Collector", "Route performance and analytics", "Prometheus"],
        ["Alert Manager", "Route health and failure alerting", "KorePulse"],
    ]
    arch_table = Table(wrap_cells(arch_data, styles), colWidths=[1.5*inch, 2.5*inch, 2*inch])
    arch_table.setStyle(create_router_table_style())
    story.append(arch_table)

    # Section 4
    story.append(PageBreak())
    story.append(Paragraph("4. gRPC SERVICE ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreRouter is built as a high-performance gRPC service operating on port 50051, "
        "providing sub-millisecond routing decisions through binary protocol buffers and "
        "HTTP/2 multiplexing.",
        styles['KoreBody']))
    story.append(Paragraph("4.1 gRPC Service Methods", styles['SubSectionHeader']))
    grpc_data = [
        ["Method", "Type", "Description"],
        ["CreateRouteAsync", "Unary", "Create a new routing rule"],
        ["GetRouteAsync", "Unary", "Retrieve route configuration by ID"],
        ["ListRoutesAsync", "Server Stream", "List all active routes with filtering"],
        ["UpdateRouteAsync", "Unary", "Update routing rule configuration"],
        ["DeleteRouteAsync", "Unary", "Remove a routing rule"],
        ["EnableRouteAsync", "Unary", "Enable a disabled route"],
        ["DisableRouteAsync", "Unary", "Temporarily disable a route"],
        ["GetRouteMetricsAsync", "Unary", "Get performance metrics for a route"],
        ["GetRequestLogsAsync", "Server Stream", "Stream request logs for a route"],
        ["GetActiveAlertsAsync", "Unary", "Get active alerts for route health"],
    ]
    grpc_table = Table(wrap_cells(grpc_data, styles), colWidths=[1.8*inch, 1.2*inch, 3*inch])
    grpc_table.setStyle(create_table_style())
    story.append(grpc_table)

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. ISO 20022 MESSAGE ROUTING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreRouter provides native support for ISO 20022 message routing, including automatic "
        "message validation, enrichment, and format conversion.",
        styles['KoreBody']))
    iso_data = [
        ["Message Type", "Standard", "Usage"],
        ["pacs.008.001", "ISO 20022", "Customer credit transfer initiation"],
        ["pacs.002.001", "ISO 20022", "Payment status report / acknowledgement"],
        ["pacs.004.001", "ISO 20022", "Payment return"],
        ["camt.053.001", "ISO 20022", "Bank-to-customer statement"],
        ["camt.054.001", "ISO 20022", "Bank-to-customer debit/credit notification"],
        ["pain.001.001", "ISO 20022", "Customer payment initiation"],
    ]
    iso_table = Table(wrap_cells(iso_data, styles), colWidths=[1.5*inch, 1.5*inch, 3*inch])
    iso_table.setStyle(create_router_table_style())
    story.append(iso_table)

    # Section 6
    story.append(PageBreak())
    story.append(Paragraph("6. MT103 &amp; PACS008 SUPPORT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreRouter handles both legacy SWIFT MT103 messages and modern PACS008 (ISO 20022) "
        "messages, with automatic bidirectional conversion capabilities.",
        styles['KoreBody']))
    conversion_data = [
        ["Capability", "Description"],
        ["MT103 to PACS008", "Automatic conversion of legacy SWIFT MT103 to ISO 20022 pacs.008"],
        ["PACS008 to MT103", "Reverse conversion for legacy correspondent banks"],
        ["Dual Emission", "Simultaneous MT103 and PACS008 generation for transition period"],
        ["Validation", "Schema validation for both MT and ISO 20022 message formats"],
        ["Enrichment", "Automatic field enrichment from KoreID and compliance databases"],
        ["UETR Generation", "Automatic Unique End-to-End Transaction Reference generation"],
    ]
    conversion_table = Table(wrap_cells(conversion_data, styles), colWidths=[1.5*inch, 4.5*inch])
    conversion_table.setStyle(create_table_style())
    story.append(conversion_table)

    # Section 7
    story.append(PageBreak())
    story.append(Paragraph("7. ROUTING RULES &amp; POLICIES", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreRouter supports configurable routing rules that determine how payments are "
        "directed to specific rails based on multiple criteria.",
        styles['KoreBody']))
    rules_data = [
        ["Rule Type", "Criteria", "Example"],
        ["Currency-Based", "Payment currency", "EUR payments route to SEPA"],
        ["Amount-Based", "Transaction amount", "&gt;$1M routes via SWIFT gpi"],
        ["Geography-Based", "Sender/receiver country", "US domestic routes to FEDWIRE"],
        ["Speed-Based", "Settlement urgency", "Urgent routes to RTP/Instant"],
        ["Cost-Based", "Total transaction cost", "Non-urgent routes via cheapest rail"],
        ["Compliance-Based", "Regulatory requirements", "Sanctioned corridors blocked"],
        ["Time-Based", "Time of day/week", "After-hours routes to 24/7 rails"],
        ["Fallback", "Primary rail unavailable", "Auto-failover to secondary rail"],
    ]
    rules_table = Table(wrap_cells(rules_data, styles), colWidths=[1.3*inch, 1.7*inch, 3*inch])
    rules_table.setStyle(create_router_table_style())
    story.append(rules_table)

    # Section 8
    story.append(PageBreak())
    story.append(Paragraph("8. LOAD BALANCING &amp; TRAFFIC MANAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    lb_data = [
        ["Feature", "Description"],
        ["Weighted Round-Robin", "Distribute traffic across rail endpoints based on weights"],
        ["Health-Aware", "Automatically remove unhealthy endpoints from rotation"],
        ["Rate Limiting", "Per-route and per-client configurable rate limits"],
        ["Circuit Breaker", "Auto-open circuit on repeated failures, gradual recovery"],
        ["Request Queuing", "Queue requests during brief outages with timeout"],
        ["Traffic Shaping", "Smooth burst traffic to prevent rail congestion"],
        ["Priority Routing", "High-priority payments bypass queues and rate limits"],
    ]
    lb_table = Table(wrap_cells(lb_data, styles), colWidths=[1.8*inch, 4.2*inch])
    lb_table.setStyle(create_table_style())
    story.append(lb_table)

    # Section 9
    story.append(PageBreak())
    story.append(Paragraph("9. ROUTE METRICS &amp; ANALYTICS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    analytics_data = [
        ["Metric", "Description", "Granularity"],
        ["Request Count", "Total requests per route", "Per-second"],
        ["Success Rate", "Percentage of successful routings", "Per-minute"],
        ["Latency (p50/p95/p99)", "Routing decision latency percentiles", "Per-second"],
        ["Error Rate", "Failed routing attempts by error type", "Per-minute"],
        ["Throughput", "Payment volume per route in currency", "Per-minute"],
        ["Rail Distribution", "Traffic distribution across payment rails", "Real-time"],
        ["Cost Analytics", "Average cost per payment by route", "Per-hour"],
    ]
    analytics_table = Table(wrap_cells(analytics_data, styles), colWidths=[1.5*inch, 2.5*inch, 2*inch])
    analytics_table.setStyle(create_router_table_style())
    story.append(analytics_table)

    # Section 10
    story.append(PageBreak())
    story.append(Paragraph("10. INTELLIGENT ROUTE OPTIMIZATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreRouter integrates with the KoreOrchestrator intelligent routing module to provide "
        "ML-powered route optimization that learns from historical payment patterns.",
        styles['KoreBody']))
    optimization = [
        "Historical Analysis: ML models analyze payment success rates, latency, and cost "
        "across all routes to identify optimal paths",
        "Real-Time Adaptation: Routes are dynamically adjusted based on current rail conditions, "
        "congestion, and availability",
        "Cost Prediction: ML models predict total cost (fees + FX) for each candidate route "
        "before selection",
        "Compliance Pre-Check: Routes are pre-validated for compliance before payment submission "
        "to avoid rejection-related delays",
        "Seasonal Patterns: Routing weights automatically adjust for known seasonal payment "
        "patterns and peak periods",
    ]
    for o in optimization:
        story.append(Paragraph(f"\u2022 {o}", styles['BulletText']))

    # Section 11
    story.append(PageBreak())
    story.append(Paragraph("11. API REFERENCE &amp; ENDPOINTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("11.1 gRPC Endpoints (port 50051)", styles['SubSectionHeader']))
    grpc_api_data = [
        ["Service", "Method", "Description"],
        ["RouteService", "CreateRoute", "Create new routing rule"],
        ["RouteService", "GetRoute", "Get route by ID"],
        ["RouteService", "ListRoutes", "List all routes"],
        ["RouteService", "UpdateRoute", "Update route configuration"],
        ["RouteService", "DeleteRoute", "Delete route"],
        ["RouteService", "EnableRoute", "Enable route"],
        ["RouteService", "DisableRoute", "Disable route"],
        ["MetricsService", "GetRouteMetrics", "Get route performance metrics"],
        ["MetricsService", "GetRequestLogs", "Stream request logs"],
        ["AlertService", "GetActiveAlerts", "Get route health alerts"],
    ]
    grpc_api_table = Table(wrap_cells(grpc_api_data, styles), colWidths=[1.3*inch, 1.5*inch, 3.2*inch])
    grpc_api_table.setStyle(create_router_table_style())
    story.append(grpc_api_table)

    # Sections 12-15
    story.append(PageBreak())
    story.append(Paragraph("12. SECURITY &amp; AUTHENTICATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    security_data = [
        ["Control", "Implementation"],
        ["Transport", "Mutual TLS 1.3 for all gRPC connections"],
        ["Authentication", "LICK HMAC-SHA256 per-request authentication"],
        ["Authorization", "Route-level access control per client"],
        ["Encryption", "CRYSTALS-Kyber-1024 for quantum-resistant channels"],
        ["Audit Trail", "All routing decisions logged to KoreChain"],
        ["Rate Limiting", "Per-client and per-route configurable limits"],
    ]
    security_table = Table(wrap_cells(security_data, styles), colWidths=[1.5*inch, 4.5*inch])
    security_table.setStyle(create_table_style())
    story.append(security_table)

    story.append(PageBreak())
    story.append(Paragraph("13. PERFORMANCE &amp; SCALABILITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    perf_data = [
        ["Metric", "Target", "Measured"],
        ["Routing Decision", "&lt;5ms", "2.3ms average"],
        ["Message Conversion", "&lt;10ms", "6.7ms (MT103 to PACS008)"],
        ["Route CRUD", "&lt;50ms", "23ms average"],
        ["Throughput", "100,000 routing decisions/sec", "134,000/sec"],
        ["Concurrent Connections", "10,000+ gRPC streams", "Tested to 15,000"],
        ["Failover Time", "&lt;100ms", "47ms average"],
    ]
    perf_table = Table(wrap_cells(perf_data, styles), colWidths=[2*inch, 2*inch, 2*inch])
    perf_table.setStyle(create_router_table_style())
    story.append(perf_table)

    story.append(PageBreak())
    story.append(Paragraph("14. DEPLOYMENT ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    deploy_data = [
        ["Parameter", "Value"],
        ["Container Registry", "korenetsacr.azurecr.io"],
        ["Kubernetes Cluster", "akskoreneet (korenetprod)"],
        ["Namespace", "default"],
        ["Replicas", "5 (auto-scaling to 10)"],
        ["Port", "50051 (gRPC)"],
        ["Ingress", "korerouter.korenet.cloud (gRPC/TLS/HTTP2)"],
        ["Layer", "Layer 2 - Transaction Processing"],
        ["Protocol", "gRPC with Protocol Buffers v3"],
    ]
    deploy_table = Table(wrap_cells(deploy_data, styles), colWidths=[2.2*inch, 3.8*inch])
    deploy_table.setStyle(create_table_style())
    story.append(deploy_table)

    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreRouter is the intelligent nerve center that directs every payment through the "
        "KoreNet ecosystem to its optimal destination. By combining high-performance gRPC "
        "architecture, ISO 20022 native support, and ML-powered route optimization, KoreRouter "
        "ensures every payment arrives faster, cheaper, and more reliably than any competing "
        "routing solution.",
        styles['KoreBody']))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverables"],
        ["Phase 1: Core Routing", "Completed", "gRPC service, ISO 20022, MT103, 7 rails"],
        ["Phase 2: ML Optimization", "Q2 2026", "AI-powered route selection, cost prediction"],
        ["Phase 3: CBDC Routes", "Q3 2026", "Direct CBDC settlement routes for 15+ currencies"],
        ["Phase 4: GraphQL API", "Q4 2026", "REST/GraphQL companion API for route management"],
        ["Phase 5: Autonomous", "Q1 2027", "Self-optimizing routes with zero manual configuration"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1.5*inch, 1.3*inch, 3.2*inch])
    roadmap_table.setStyle(create_router_table_style())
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
    generate_korerouter_whitepaper()
