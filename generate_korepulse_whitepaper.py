#!/usr/bin/env python3
"""
Generate Kore Branded KorePulse Whitepaper PDF
================================================
Creates a comprehensive KorePulse - Real-Time Monitoring & Health Platform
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
KORE_PULSE_GREEN = colors.HexColor('#22543d')
KORE_PULSE_LIGHT = colors.HexColor('#276749')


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
        ('BACKGROUND', (0, 0), (-1, 0), KORE_NAVY), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_green_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_PULSE_GREEN), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fff4')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#c6f6d5')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_korepulse_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREPULSE_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KorePulse", styles['KoreTitle']))
    story.append(Paragraph("Real-Time Monitoring &amp; Health Intelligence Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("THE HEARTBEAT OF KORENET INFRASTRUCTURE", styles['SectionHeader']))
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
        ("1. Executive Summary", "3"), ("2. The Challenge: Infrastructure Observability", "5"),
        ("3. KorePulse Vision &amp; Architecture", "7"), ("4. Real-Time Health Monitoring", "9"),
        ("5. Performance Metrics &amp; Analytics", "11"), ("6. AI-Powered Anomaly Detection", "13"),
        ("7. Service Health Dashboard", "15"), ("8. Alert Management &amp; Escalation", "17"),
        ("9. KoreDoctor Integration", "19"), ("10. Liquidity Monitoring", "21"),
        ("11. API Reference &amp; Endpoints", "23"), ("12. Security &amp; Access Control", "25"),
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
        "KorePulse is the real-time monitoring and health intelligence platform for the KoreNet "
        "financial infrastructure. Operating as the heartbeat of the entire ecosystem, KorePulse "
        "provides continuous health monitoring, performance analytics, AI-powered anomaly detection, "
        "and automated remediation across 70+ microservices and 6 architectural layers.",
        styles['KoreBody']))
    story.append(Paragraph(
        "Deployed within Layer 4 of the KoreISO SuperPak architecture, KorePulse monitors liquidity "
        "health, transaction throughput, service availability, and infrastructure performance in "
        "real-time\u2014enabling sub-minute detection of anomalies and automated incident response.",
        styles['KoreBody']))
    story.append(Paragraph('"Every heartbeat measured. Every anomaly detected. Zero blind spots."', styles['Quote']))

    metrics_data = [
        ["Metric", "Value"],
        ["Services Monitored", "70+ microservices across 6 layers"],
        ["Health Check Interval", "10 seconds (configurable)"],
        ["Anomaly Detection", "AI/ML-powered with SniffSniff integration"],
        ["Alert Response Time", "Critical: &lt;60 seconds, High: &lt;300 seconds"],
        ["Metrics Collection", "Prometheus + custom business metrics"],
        ["Dashboard", "Real-time Grafana + custom KorePulse UI"],
        ["Uptime Target", "99.99% (52.6 minutes downtime/year)"],
        ["Endpoint", "https://pulse.korenet.cloud"],
    ]
    metrics_table = Table(wrap_cells(metrics_data, styles), colWidths=[2.5*inch, 3.5*inch])
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: INFRASTRUCTURE OBSERVABILITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "Modern financial infrastructure operates at massive scale with hundreds of interconnected "
        "services processing millions of transactions per day. Traditional monitoring approaches "
        "fail to provide the depth, speed, and intelligence required for mission-critical "
        "financial systems.",
        styles['KoreBody']))

    challenges = [
        "Service Complexity: 70+ microservices with complex interdependencies make it impossible "
        "to manually track health and performance",
        "Latency Sensitivity: Financial transactions require sub-500ms settlement\u2014even minor "
        "performance degradation can cascade across the entire system",
        "Regulatory Requirements: SOX, PCI-DSS, and Basel III mandate continuous monitoring with "
        "documented evidence of system health and incident response",
        "Liquidity Risk: Real-time liquidity monitoring is essential to prevent settlement failures "
        "and ensure T+0 processing across all payment rails",
        "Threat Detection: Sophisticated attacks may manifest as subtle performance anomalies that "
        "traditional threshold-based monitoring cannot detect",
        "Global Distribution: Services deployed across DE, CH, US, and SG regions require "
        "coordinated monitoring with region-aware alerting",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # Section 3
    story.append(PageBreak())
    story.append(Paragraph("3. KOREPULSE VISION &amp; ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse is designed as a comprehensive observability platform that combines metrics "
        "collection, health monitoring, AI-powered analytics, and automated remediation in a "
        "single integrated service.",
        styles['KoreBody']))

    story.append(Paragraph("3.1 Architecture Layers", styles['SubSectionHeader']))
    arch_data = [
        ["Layer", "Component", "Responsibility"],
        ["Collection", "Metric Scrapers", "Prometheus-based metric collection from all services"],
        ["Processing", "Stream Processor", "Real-time metric aggregation and transformation"],
        ["Analysis", "AI/ML Engine", "SniffSniff anomaly detection and pattern recognition"],
        ["Storage", "Time-Series DB", "High-performance metric storage and retention"],
        ["Alerting", "Alert Manager", "Multi-channel alert routing and escalation"],
        ["Visualization", "Dashboard Engine", "Real-time Grafana and custom UI rendering"],
        ["Remediation", "Auto-Healer", "KoreDoctor integration for automated recovery"],
    ]
    arch_table = Table(wrap_cells(arch_data, styles), colWidths=[1.2*inch, 1.5*inch, 3.3*inch])
    arch_table.setStyle(create_green_table_style())
    story.append(arch_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("3.2 Integration Points", styles['SubSectionHeader']))
    integrations = [
        "KoreDoctor: Automated health diagnostics and remediation workflows",
        "Watchdog: Real-time surveillance and system state monitoring",
        "Sentinel: AI-powered security monitoring and threat detection",
        "Hummingbird: High-speed transaction tracing and latency analysis",
        "SniffSniff: ML-based anomaly detection and behavioral analysis",
        "KoreOrchestrator: Orchestration-level health and workflow monitoring",
    ]
    for i in integrations:
        story.append(Paragraph(f"\u2022 {i}", styles['BulletText']))

    # Section 4
    story.append(PageBreak())
    story.append(Paragraph("4. REAL-TIME HEALTH MONITORING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse performs continuous health monitoring of every service in the KoreNet "
        "ecosystem through liveness, readiness, and startup probes.",
        styles['KoreBody']))

    story.append(Paragraph("4.1 Health Check Types", styles['SubSectionHeader']))
    health_data = [
        ["Check Type", "Frequency", "Purpose"],
        ["Liveness", "10 seconds", "Verify service process is running and responsive"],
        ["Readiness", "5 seconds", "Confirm service can accept and process requests"],
        ["Startup", "On deployment", "Validate service initialization and dependency connections"],
        ["Deep Health", "60 seconds", "Full dependency chain validation including database, cache, queue"],
        ["Liquidity Health", "30 seconds", "Monitor liquidity pool levels and settlement capacity"],
        ["Compliance Health", "300 seconds", "Verify compliance engine status and screening availability"],
    ]
    health_table = Table(wrap_cells(health_data, styles), colWidths=[1.5*inch, 1.2*inch, 3.3*inch])
    health_table.setStyle(create_table_style())
    story.append(health_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("4.2 Service Status Model", styles['SubSectionHeader']))
    status_data = [
        ["Status", "Description", "Action"],
        ["Healthy", "All checks passing, performance within thresholds", "None required"],
        ["Degraded", "Some checks failing, reduced performance", "Alert + auto-scaling"],
        ["Unhealthy", "Critical checks failing, service impaired", "Alert + KoreDoctor remediation"],
        ["Down", "Service unreachable or crashed", "Critical alert + failover + restart"],
    ]
    status_table = Table(wrap_cells(status_data, styles), colWidths=[1.2*inch, 2.5*inch, 2.3*inch])
    status_table.setStyle(create_green_table_style())
    story.append(status_table)

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. PERFORMANCE METRICS &amp; ANALYTICS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse collects and analyzes a comprehensive set of performance metrics across "
        "infrastructure, application, business, and financial dimensions.",
        styles['KoreBody']))

    story.append(Paragraph("5.1 Metric Categories", styles['SubSectionHeader']))
    metric_cat_data = [
        ["Category", "Metrics", "Collection Method"],
        ["Infrastructure", "CPU, memory, disk, network I/O, pod count", "Prometheus node/container exporters"],
        ["Application", "Request rate, latency (p50/p95/p99), error rate", "Custom middleware instrumentation"],
        ["Business", "TPS, settlement volume, payment success rate", "Application-level metric emission"],
        ["Financial", "Liquidity levels, FX rates, vault balances", "Direct service metric scraping"],
        ["Security", "Auth failures, threat detections, key rotations", "Security event aggregation"],
        ["Compliance", "KYC completion rate, AML screening latency", "Compliance service metrics"],
    ]
    metric_table = Table(wrap_cells(metric_cat_data, styles), colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    metric_table.setStyle(create_table_style())
    story.append(metric_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("5.2 Key Performance Indicators", styles['SubSectionHeader']))
    kpi_data = [
        ["KPI", "Target", "Alert Threshold"],
        ["Transaction Throughput", "100,000 TPS", "&lt;80,000 TPS"],
        ["Settlement Latency", "&lt;500ms", "&gt;800ms"],
        ["Service Availability", "99.99%", "&lt;99.95%"],
        ["Error Rate", "&lt;0.01%", "&gt;0.05%"],
        ["Liquidity Coverage Ratio", "&gt;110%", "&lt;105%"],
        ["API Response Time (p99)", "&lt;200ms", "&gt;500ms"],
    ]
    kpi_table = Table(wrap_cells(kpi_data, styles), colWidths=[2*inch, 2*inch, 2*inch])
    kpi_table.setStyle(create_green_table_style())
    story.append(kpi_table)

    # Section 6
    story.append(PageBreak())
    story.append(Paragraph("6. AI-POWERED ANOMALY DETECTION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse integrates with the SniffSniff AI engine and DefraudSniff for intelligent "
        "anomaly detection that goes beyond static thresholds. Machine learning models analyze "
        "historical patterns and detect deviations in real-time.",
        styles['KoreBody']))

    story.append(Paragraph("6.1 Detection Capabilities", styles['SubSectionHeader']))
    detection = [
        "Behavioral Anomalies: Unusual transaction patterns, access frequency changes, geographic shifts",
        "Performance Anomalies: Latency spikes, throughput drops, memory leaks, resource contention",
        "Security Anomalies: Brute force attempts, credential stuffing, privilege escalation patterns",
        "Financial Anomalies: Unusual liquidity movements, settlement delays, reconciliation mismatches",
        "Infrastructure Anomalies: Node failures, network partitions, storage degradation patterns",
    ]
    for d in detection:
        story.append(Paragraph(f"\u2022 {d}", styles['BulletText']))

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("6.2 ML Model Pipeline", styles['SubSectionHeader']))
    ml_data = [
        ["Stage", "Model", "Purpose"],
        ["Feature Extraction", "Time-series decomposition", "Extract trends, seasonality, residuals"],
        ["Pattern Learning", "LSTM autoencoder", "Learn normal behavioral patterns per service"],
        ["Anomaly Scoring", "Isolation Forest", "Score deviation from learned patterns"],
        ["Classification", "Gradient Boosting", "Classify anomaly type and severity"],
        ["Correlation", "Graph Neural Network", "Identify cascading failures across services"],
    ]
    ml_table = Table(wrap_cells(ml_data, styles), colWidths=[1.5*inch, 2*inch, 2.5*inch])
    ml_table.setStyle(create_table_style())
    story.append(ml_table)

    # Section 7
    story.append(PageBreak())
    story.append(Paragraph("7. SERVICE HEALTH DASHBOARD", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The KorePulse dashboard provides a real-time, interactive visualization of the entire "
        "KoreNet ecosystem health. Built on Grafana with custom KorePulse panels, it delivers "
        "instant visibility into every layer of the infrastructure.",
        styles['KoreBody']))

    story.append(Paragraph("7.1 Dashboard Views", styles['SubSectionHeader']))
    dashboard_data = [
        ["View", "Content", "Audience"],
        ["Executive Overview", "System-wide health score, key KPIs, incident summary", "C-suite, management"],
        ["Layer View", "Per-layer health for all 6 KoreISO layers", "Infrastructure team"],
        ["Service Detail", "Individual service metrics, logs, traces", "Development teams"],
        ["Liquidity View", "Real-time liquidity pools, vault balances, flows", "Treasury, finance"],
        ["Compliance View", "Compliance scores, screening status, audit events", "Compliance officers"],
        ["Security View", "Threat map, auth events, vulnerability status", "Security team"],
    ]
    dashboard_table = Table(wrap_cells(dashboard_data, styles), colWidths=[1.5*inch, 2.5*inch, 2*inch])
    dashboard_table.setStyle(create_green_table_style())
    story.append(dashboard_table)

    # Section 8
    story.append(PageBreak())
    story.append(Paragraph("8. ALERT MANAGEMENT &amp; ESCALATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse implements a multi-tier alert management system with configurable escalation "
        "paths, deduplication, and intelligent grouping to prevent alert fatigue.",
        styles['KoreBody']))

    story.append(Paragraph("8.1 Alert Severity Levels", styles['SubSectionHeader']))
    alert_data = [
        ["Severity", "Response Time", "Notification Channels", "Escalation"],
        ["Critical", "&lt;60 seconds", "SMS, Voice, Teams, Email, PagerDuty", "Immediate to on-call + management"],
        ["High", "&lt;300 seconds", "Teams, Email, PagerDuty", "Auto-escalate after 5 minutes"],
        ["Medium", "&lt;900 seconds", "Teams, Email", "Auto-escalate after 15 minutes"],
        ["Low", "&lt;3600 seconds", "Email, Teams channel", "Daily digest"],
    ]
    alert_table = Table(wrap_cells(alert_data, styles), colWidths=[1*inch, 1.2*inch, 2.3*inch, 1.5*inch])
    alert_table.setStyle(create_table_style())
    story.append(alert_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("8.2 Alert Intelligence", styles['SubSectionHeader']))
    alert_features = [
        "Deduplication: Identical alerts within a 5-minute window are collapsed into a single notification",
        "Correlation: Related alerts across services are grouped into incident clusters",
        "Suppression: Known maintenance windows suppress non-critical alerts automatically",
        "Root Cause Analysis: AI-assisted root cause identification based on alert patterns and service topology",
    ]
    for af in alert_features:
        story.append(Paragraph(f"\u2022 {af}", styles['BulletText']))

    # Section 9
    story.append(PageBreak())
    story.append(Paragraph("9. KOREDOCTOR INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse integrates directly with KoreDoctor for automated health diagnostics and "
        "remediation. When KorePulse detects a service health issue, KoreDoctor can automatically "
        "diagnose the problem and execute predefined remediation workflows.",
        styles['KoreBody']))

    story.append(Paragraph("9.1 Automated Remediation Actions", styles['SubSectionHeader']))
    remediation_data = [
        ["Issue Detected", "Diagnosis", "Automated Action"],
        ["High memory usage", "Memory leak or cache overflow", "Trigger pod restart with graceful drain"],
        ["Elevated error rate", "Dependency failure or bad deploy", "Circuit breaker activation + rollback"],
        ["Latency spike", "Resource contention or hot partition", "Auto-scale pods + rebalance traffic"],
        ["Service down", "Crash loop or OOM kill", "Restart pod + alert if persistent"],
        ["Liquidity low", "Settlement volume exceeds pool", "Trigger treasury rebalance workflow"],
        ["Compliance screen timeout", "External provider latency", "Failover to secondary provider"],
    ]
    remediation_table = Table(wrap_cells(remediation_data, styles), colWidths=[1.5*inch, 2*inch, 2.5*inch])
    remediation_table.setStyle(create_green_table_style())
    story.append(remediation_table)

    # Section 10
    story.append(PageBreak())
    story.append(Paragraph("10. LIQUIDITY MONITORING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse provides specialized monitoring for liquidity operations within the KoreNet "
        "ecosystem, tracking pool levels, settlement capacity, and flow dynamics in real-time.",
        styles['KoreBody']))

    story.append(Paragraph("10.1 Liquidity Metrics", styles['SubSectionHeader']))
    liquidity_data = [
        ["Metric", "Description", "Threshold"],
        ["Pool Balance", "Current balance of each liquidity pool", "Min: 110% of daily avg settlement volume"],
        ["Inflow Rate", "Rate of funds entering liquidity pools", "Monitor for sudden drops"],
        ["Outflow Rate", "Rate of funds leaving via settlements", "Alert if exceeds inflow by &gt;20%"],
        ["Utilization Rate", "% of pool capacity in active use", "Alert at &gt;85% utilization"],
        ["Rebalance Frequency", "How often Gyro rebalancing triggers", "Alert if &gt;10x/hour"],
        ["Bridge Throughput", "KoreBridge cross-chain transfer rate", "Monitor for congestion"],
    ]
    liquidity_table = Table(wrap_cells(liquidity_data, styles), colWidths=[1.5*inch, 2.5*inch, 2*inch])
    liquidity_table.setStyle(create_table_style())
    story.append(liquidity_table)

    # Section 11
    story.append(PageBreak())
    story.append(Paragraph("11. API REFERENCE &amp; ENDPOINTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse exposes a comprehensive API for querying health status, metrics, alerts, "
        "and monitoring configuration.",
        styles['KoreBody']))

    api_data = [
        ["Method", "Endpoint", "Description"],
        ["GET", "/api/v1/pulse/health", "Overall system health summary"],
        ["GET", "/api/v1/pulse/services", "List all monitored services with status"],
        ["GET", "/api/v1/pulse/services/{id}/metrics", "Get metrics for a specific service"],
        ["GET", "/api/v1/pulse/alerts", "List active alerts with filtering"],
        ["POST", "/api/v1/pulse/alerts/{id}/acknowledge", "Acknowledge an alert"],
        ["GET", "/api/v1/pulse/liquidity", "Liquidity monitoring dashboard data"],
        ["GET", "/api/v1/pulse/anomalies", "List detected anomalies"],
        ["GET", "/api/v1/pulse/dashboard", "Dashboard summary data"],
    ]
    api_table = Table(wrap_cells(api_data, styles), colWidths=[0.8*inch, 2.7*inch, 2.5*inch])
    api_table.setStyle(create_green_table_style())
    story.append(api_table)

    # Section 12
    story.append(PageBreak())
    story.append(Paragraph("12. SECURITY &amp; ACCESS CONTROL", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse implements strict security controls to protect monitoring data and ensure "
        "that only authorized personnel can view system health information and modify alert "
        "configurations.",
        styles['KoreBody']))

    security_data = [
        ["Control", "Implementation"],
        ["Authentication", "LICK HMAC-SHA256 for API access, JWT for dashboard"],
        ["Authorization", "Role-based access (Viewer, Operator, Admin)"],
        ["Transport", "TLS 1.3 with CRYSTALS-Kyber-1024"],
        ["Data Classification", "Metrics classified by sensitivity (Public, Internal, Restricted)"],
        ["Audit Logging", "All dashboard access and configuration changes logged to KoreChain"],
        ["Data Retention", "90 days hot, 7 years cold storage"],
    ]
    security_table = Table(wrap_cells(security_data, styles), colWidths=[1.8*inch, 4.2*inch])
    security_table.setStyle(create_table_style())
    story.append(security_table)

    # Section 13
    story.append(PageBreak())
    story.append(Paragraph("13. PERFORMANCE &amp; SCALABILITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    perf_data = [
        ["Metric", "Target", "Measured"],
        ["Metric Ingestion Rate", "1M data points/second", "1.2M data points/second"],
        ["Query Latency (p99)", "&lt;50ms", "32ms"],
        ["Alert Detection Time", "&lt;10 seconds", "3.7 seconds average"],
        ["Dashboard Render Time", "&lt;2 seconds", "1.1 seconds"],
        ["Storage Efficiency", "&lt;10 bytes/data point", "6.4 bytes/data point (compressed)"],
        ["Retention Period", "90 days (full resolution)", "90 days + 7 years (downsampled)"],
    ]
    perf_table = Table(wrap_cells(perf_data, styles), colWidths=[2*inch, 2*inch, 2*inch])
    perf_table.setStyle(create_green_table_style())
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
        ["Replicas", "3 (auto-scaling to 10)"],
        ["Port", "80"],
        ["Ingress", "korepulse.korenet.cloud (TLS/HTTP2)"],
        ["Layer", "Layer 4 - Liquidity &amp; Asset Management"],
        ["Prometheus", "Integrated metric collection"],
        ["Grafana", "Custom dashboards with KorePulse panels"],
    ]
    deploy_table = Table(wrap_cells(deploy_data, styles), colWidths=[2.2*inch, 3.8*inch])
    deploy_table.setStyle(create_table_style())
    story.append(deploy_table)

    # Section 15
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePulse is the mission-critical observability platform that ensures the health, "
        "performance, and reliability of the entire KoreNet financial infrastructure. By "
        "combining real-time monitoring, AI-powered analytics, and automated remediation, "
        "KorePulse enables the KoreNet ecosystem to maintain 99.99% uptime while processing "
        "100,000+ transactions per second.",
        styles['KoreBody']))

    roadmap_data = [
        ["Phase", "Timeline", "Deliverables"],
        ["Phase 1: Core Monitoring", "Completed", "Health checks, metrics, alerts, dashboard"],
        ["Phase 2: AI Analytics", "Q2 2026", "SniffSniff integration, predictive anomalies"],
        ["Phase 3: Auto-Remediation", "Q3 2026", "KoreDoctor workflows, self-healing infrastructure"],
        ["Phase 4: Predictive Ops", "Q4 2026", "Capacity planning, failure prediction, cost optimization"],
        ["Phase 5: Global Mesh", "Q1 2027", "Multi-region monitoring, cross-cluster observability"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1.5*inch, 1.3*inch, 3.2*inch])
    roadmap_table.setStyle(create_green_table_style())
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
    generate_korepulse_whitepaper()
