#!/usr/bin/env python3
"""
Generate Kore Branded Watchdog Whitepaper PDF
===============================================
Creates a comprehensive Watchdog - Service Monitoring & Health Check Platform whitepaper.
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
KORE_WATCH_ORANGE = colors.HexColor('#c2410c')
KORE_WATCH_DARK = colors.HexColor('#431407')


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


def create_orange_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_WATCH_ORANGE), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fff7ed')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fdba74')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_watchdog_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_WATCHDOG_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("Watchdog", styles['KoreTitle']))
    story.append(Paragraph("Service Monitoring, Health Checks &amp; Incident Recovery Platform", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. Service Reliability Challenge", "5"),
        ("3. Watchdog Architecture", "7"), ("4. Health Check Framework", "9"),
        ("5. Service Discovery &amp; Registry", "11"), ("6. Uptime Monitoring", "13"),
        ("7. Alert &amp; Notification System", "15"), ("8. Incident Management", "17"),
        ("9. Auto-Recovery Actions", "19"), ("10. SLA Management &amp; Reporting", "21"),
        ("11. Dependency Mapping", "23"), ("12. Performance Profiling", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Integration with KoreNet", "29"),
        ("15. Conclusion &amp; Roadmap", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    sections = [
        ("1. EXECUTIVE SUMMARY",
         "Watchdog is the service monitoring and health check platform operating at "
         "https://watchdog.korenet.cloud. It provides comprehensive health monitoring for 180+ "
         "KoreNet services, automated incident detection, SLA management, auto-recovery actions, "
         "and dependency mapping\u2014ensuring maximum uptime and reliability across the entire "
         "financial infrastructure.",
         [["Metric", "Value"],
          ["Watchdog Endpoint", "https://watchdog.korenet.cloud"],
          ["Services Monitored", "180+ across the KoreNet ecosystem"],
          ["Health Check Interval", "5-second interval for critical services"],
          ["Uptime Target", "99.999% (five nines) for critical services"],
          ["MTTR Target", "< 5 minutes for auto-recoverable incidents"],
          ["Alert Channels", "Email, SMS, Teams, PagerDuty, webhook"],
          ["Auto-Recovery", "50+ automated recovery playbooks"],
          ["SLA Reports", "Real-time SLA dashboard and monthly reports"]], "orange"),
        ("2. SERVICE RELIABILITY CHALLENGE",
         "Operating 180+ interconnected financial services requires proactive monitoring, rapid "
         "incident detection, and automated recovery to maintain the five-nines uptime required "
         "for financial infrastructure.",
         [["Challenge", "Impact", "Watchdog Solution"],
          ["Cascading Failures", "One service failure affects many", "Dependency-aware monitoring"],
          ["Silent Failures", "Service degraded but not failing", "Deep health checks beyond ping"],
          ["Configuration Drift", "Gradual performance degradation", "Baseline monitoring"],
          ["Capacity Planning", "Running out of resources", "Predictive capacity alerts"],
          ["Incident Fatigue", "Too many alerts overwhelm teams", "Intelligent alert grouping"],
          ["Recovery Time", "Manual recovery is slow", "Automated recovery playbooks"]], "table"),
        ("3. WATCHDOG ARCHITECTURE",
         "Watchdog implements a distributed monitoring architecture with agents on every service, "
         "centralized data collection, and an intelligent alerting engine.",
         [["Component", "Function", "Technology"],
          ["Health Agents", "Per-service health check execution", "Lightweight sidecars"],
          ["Collector", "Centralized metric and event collection", "Time-series database"],
          ["Alert Engine", "Intelligent alert generation and routing", "Rule + ML-based"],
          ["Recovery Engine", "Automated recovery action execution", "Playbook-driven"],
          ["Dashboard", "Real-time monitoring visualization", "Web dashboard"],
          ["SLA Tracker", "SLA calculation and reporting", "Continuous calculation"]], "orange"),
        ("4. HEALTH CHECK FRAMEWORK",
         "Watchdog performs multi-layer health checks that go beyond simple ping/pong to verify "
         "actual service functionality and data integrity.",
         [["Check Type", "What It Verifies", "Interval"],
          ["Liveness", "Service process is running", "5 seconds"],
          ["Readiness", "Service can accept requests", "10 seconds"],
          ["Deep Health", "Full functional verification with test transaction", "30 seconds"],
          ["Dependency", "All upstream dependencies accessible", "15 seconds"],
          ["Data Integrity", "Database consistency and LICK chain validity", "60 seconds"],
          ["Performance", "Response time within SLA thresholds", "10 seconds"]], "table"),
        ("5. SERVICE DISCOVERY &amp; REGISTRY",
         "Watchdog automatically discovers all KoreNet services through the service registry and "
         "begins monitoring them without manual configuration.",
         [["Feature", "Description", "Benefit"],
          ["Auto-Discovery", "Automatically detect new service deployments", "Zero-config monitoring"],
          ["Service Registry", "Central catalog of all 180+ services", "Single source of truth"],
          ["Health Topology", "Visual map of service dependencies", "Impact analysis"],
          ["Version Tracking", "Track service versions and deployments", "Change correlation"],
          ["Tag-Based Grouping", "Organize services by team, tier, region", "Focused monitoring"],
          ["Deregistration", "Detect and alert on missing services", "Gap detection"]], "orange"),
        ("6. UPTIME MONITORING",
         "Watchdog tracks uptime for every service with sub-second precision, calculating real-time "
         "availability percentages against SLA targets.",
         [["SLA Tier", "Target Uptime", "Max Downtime/Month", "Services"],
          ["Tier 1 (Critical)", "99.999%", "26 seconds", "KoreSettlement, KoreVault, KoreLedger"],
          ["Tier 2 (High)", "99.99%", "4.3 minutes", "KoreBridge, KoreOracle, KoreRouter"],
          ["Tier 3 (Standard)", "99.95%", "21.9 minutes", "KoreOne, KorePay, KoreValues"],
          ["Tier 4 (Best Effort)", "99.9%", "43.8 minutes", "Reporting, analytics, batch services"]], "table"),
        ("7. ALERT &amp; NOTIFICATION SYSTEM",
         "The alert system provides intelligent, context-rich notifications with de-duplication, "
         "grouping, and escalation to prevent alert fatigue.",
         [["Alert Feature", "Description", "Configuration"],
          ["Smart Grouping", "Group related alerts into single notification", "Automatic correlation"],
          ["De-Duplication", "Suppress duplicate alerts for same issue", "Time-window based"],
          ["Escalation", "Auto-escalate unacknowledged alerts", "Configurable escalation chain"],
          ["Snooze", "Temporarily silence known issues", "Time-limited snooze"],
          ["Routing", "Route alerts to correct team based on service owner", "Service ownership map"],
          ["Multi-Channel", "Send via email, SMS, Teams, PagerDuty, webhook", "Per-service configuration"]], "orange"),
        ("8. INCIDENT MANAGEMENT",
         "Watchdog provides a complete incident management lifecycle from detection through "
         "resolution, post-mortem, and prevention.",
         [["Phase", "Activity", "Automation"],
          ["Detection", "Automated incident detection from alert patterns", "Fully automated"],
          ["Triage", "Classify severity and assign to team", "Semi-automated"],
          ["Investigation", "Collect relevant logs, metrics, and context", "Automated evidence collection"],
          ["Mitigation", "Apply recovery actions to restore service", "Automated + manual"],
          ["Resolution", "Confirm service restored and close incident", "Semi-automated"],
          ["Post-Mortem", "Root cause analysis and prevention planning", "Template-guided"]], "table"),
        ("9. AUTO-RECOVERY ACTIONS",
         "Watchdog includes 50+ automated recovery playbooks that can restore services without "
         "human intervention for common failure modes.",
         [["Recovery Action", "Trigger", "Success Rate"],
          ["Service Restart", "Service process unresponsive", "95%"],
          ["Pod Reschedule", "Container health check failure", "90%"],
          ["Connection Pool Reset", "Database connection exhaustion", "85%"],
          ["Cache Flush", "Cache corruption or stale data", "80%"],
          ["Circuit Breaker Reset", "Downstream dependency recovered", "95%"],
          ["Scale Out", "CPU/memory threshold exceeded", "90%"]], "orange"),
        ("10. SLA MANAGEMENT &amp; REPORTING",
         "Watchdog calculates and reports SLA compliance in real-time with historical trending "
         "and management dashboards.",
         [["Report", "Content", "Audience"],
          ["Real-Time Dashboard", "Live uptime, latency, error rates for all services", "Operations team"],
          ["Daily Summary", "24-hour uptime, incidents, and SLA status", "Team leads"],
          ["Weekly Report", "7-day trends, notable incidents, capacity alerts", "Engineering management"],
          ["Monthly SLA Report", "SLA compliance with error budget tracking", "Executive management"],
          ["Quarterly Business Review", "Reliability trends, improvements, roadmap", "Board/stakeholders"],
          ["Audit Report", "Compliance-focused uptime and incident evidence", "Regulators/auditors"]], "table"),
        ("11. DEPENDENCY MAPPING",
         "Watchdog automatically maps service dependencies to understand blast radius and "
         "predict cascading failure patterns.",
         [["Map Feature", "Description", "Use Case"],
          ["Auto-Discovery", "Trace actual service calls to build dependency graph", "Accurate mapping"],
          ["Blast Radius", "Calculate impact of single service failure", "Risk assessment"],
          ["Critical Path", "Identify services on critical transaction paths", "Priority monitoring"],
          ["Circular Detection", "Detect circular dependencies that cause deadlocks", "Architecture health"],
          ["Version Compatibility", "Track API version compatibility across services", "Upgrade planning"],
          ["Heat Map", "Visualize service health across dependency graph", "Operations dashboard"]], "orange"),
        ("12. PERFORMANCE PROFILING",
         "Watchdog collects detailed performance metrics for capacity planning, optimization, "
         "and SLA verification.",
         [["Metric", "Collection", "Use"],
          ["Request Latency", "p50, p90, p95, p99 per endpoint", "SLA verification"],
          ["Throughput", "Requests per second per service", "Capacity planning"],
          ["Error Rate", "Error percentage by type and endpoint", "Quality monitoring"],
          ["CPU/Memory", "Resource utilization per container", "Scaling triggers"],
          ["Queue Depth", "Message queue depth and processing rate", "Backpressure detection"],
          ["Database", "Query latency, connection pool usage", "Database health"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "Watchdog APIs for monitoring, health checks, and incident management.",
         [["Endpoint", "Method", "Description"],
          ["/api/watchdog/services", "GET", "List all monitored services and health"],
          ["/api/watchdog/services/{id}/health", "GET", "Get detailed health for service"],
          ["/api/watchdog/incidents", "GET", "List active incidents"],
          ["/api/watchdog/incidents/{id}", "GET", "Get incident details and timeline"],
          ["/api/watchdog/sla/status", "GET", "Get current SLA status for all services"],
          ["/api/watchdog/alerts/active", "GET", "Get active alerts"],
          ["/api/watchdog/dependencies", "GET", "Get service dependency map"],
          ["/api/watchdog/recovery/{id}/trigger", "POST", "Manually trigger recovery action"]], "orange"),
        ("14. INTEGRATION WITH KORENET",
         "Watchdog monitors every service in the KoreNet ecosystem with service-specific health checks.",
         [["Service", "Watchdog Coverage", "Recovery Action"],
          ["KoreSettlement", "Settlement rate, failure rate, SLA compliance", "Queue drain + restart"],
          ["KoreVault", "Vault accessibility, HSM health, key operations", "HSM failover"],
          ["KoreBridge", "Bridge throughput, validator health, pool depth", "Pool rebalance"],
          ["KoreLedger", "Ledger write latency, state progression", "Cache flush + restart"],
          ["KoreOracle", "Price feed freshness, consensus health", "Source failover"],
          ["Sentinel", "Alert processing rate, detection latency", "Pipeline restart"]], "table"),
    ]

    for title, body, table_data, style_type in sections:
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
        ts = create_orange_table_style() if style_type == "orange" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "Watchdog delivers comprehensive service monitoring and automated recovery for the "
            "KoreNet ecosystem. By combining deep health checks, intelligent alerting, automated "
            "recovery, and SLA management, Watchdog ensures that 180+ services maintain the "
            "five-nines reliability required for global financial infrastructure.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "AI-powered predictive failure detection"],
        ["Phase 2", "Q2 2026", "Self-healing infrastructure with autonomous recovery"],
        ["Phase 3", "Q3 2026", "Chaos engineering integration for resilience testing"],
        ["Phase 4", "Q4 2026", "Cross-region health correlation and global SLA dashboard"],
        ["Phase 5", "Q1 2027", "AIOps platform for fully autonomous operations"],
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
    generate_watchdog_whitepaper()
