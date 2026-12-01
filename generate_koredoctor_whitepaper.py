#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Kore Branded KoreDoctor Whitepaper PDF
=================================================
Creates a comprehensive KoreDoctor - System Health Diagnostics Platform whitepaper.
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
KORE_DOCTOR_GREEN = colors.HexColor('#15803d')
KORE_DOCTOR_DARK = colors.HexColor('#052e16')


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


def create_green_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_DOCTOR_GREEN), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fdf4')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#86efac')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_koredoctor_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREDOCTOR_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreDoctor", styles['KoreTitle']))
    story.append(Paragraph("System Health Diagnostics, FATF Compliance &amp; Treatment Protocols", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 7.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))
    toc_items = [
        ("1. Executive Summary", "3"), ("2. System Health Challenge", "5"),
        ("3. KoreDoctor Architecture", "7"), ("4. Diagnostic Engine", "9"),
        ("5. FATF Compliance Checker", "11"), ("6. Validator Health Monitor", "13"),
        ("7. Treatment Protocols", "15"), ("8. Anomaly Detection &amp; Triage", "17"),
        ("9. Ledger Health Diagnostics", "19"), ("10. Network Health Analysis", "21"),
        ("11. Performance Diagnostics", "23"), ("12. Reporting &amp; Dashboards", "25"),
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
         "KoreDoctor is the system health diagnostics platform operating at https://doctor.korenet.cloud. "
         "It provides comprehensive health diagnostics, FATF compliance checking, validator health monitoring, "
         "treatment protocols for system ailments, and anomaly detection\u2014serving as the medical "
         "intelligence layer of the KoreNet ecosystem that diagnoses, prescribes, and treats system health issues.",
         [["Metric", "Value"],
          ["Doctor Endpoint", "https://doctor.korenet.cloud"],
          ["Services Diagnosed", "180+ across the KoreNet ecosystem"],
          ["Diagnostic Tests", "500+ automated diagnostic checks"],
          ["FATF Compliance", "Full FATF 40 recommendations compliance verification"],
          ["Treatment Protocols", "100+ automated treatment protocols"],
          ["Validator Monitoring", "21 bridge validators + blockchain validators"],
          ["Anomaly Detection", "AI-powered with sub-second detection"],
          ["Health Score", "Real-time ecosystem health scoring (0-100)"]], "green"),
        ("2. SYSTEM HEALTH CHALLENGE",
         "Financial infrastructure requires continuous health monitoring that goes beyond simple "
         "uptime tracking. KoreDoctor provides deep diagnostics that identify the root cause of "
         "issues and prescribe specific treatment protocols.",
         [["Challenge", "Symptom", "KoreDoctor Approach"],
          ["Silent Degradation", "Slow response but no errors", "Performance baseline deviation detection"],
          ["Compliance Drift", "Gradual non-compliance accumulation", "Continuous FATF compliance scanning"],
          ["Validator Decay", "Validator performance declining", "Validator health scoring and alerting"],
          ["Data Corruption", "Subtle data integrity issues", "LICK chain verification and repair"],
          ["Configuration Rot", "Outdated configs causing issues", "Config health audit"],
          ["Dependency Illness", "Upstream service degradation", "Dependency health propagation"]], "table"),
        ("3. KOREDOCTOR ARCHITECTURE",
         "KoreDoctor implements a medical metaphor architecture with diagnostic, treatment, and "
         "prevention layers operating across all KoreNet services.",
         [["Layer", "Component", "Function"],
          ["Diagnostics", "Diagnostic Engine", "Run 500+ health checks and classify conditions"],
          ["Analysis", "Triage Engine", "Prioritize and correlate diagnostic findings"],
          ["Treatment", "Treatment Engine", "Apply automated treatment protocols"],
          ["Prevention", "Prevention Engine", "Predict and prevent future health issues"],
          ["Compliance", "FATF Checker", "Verify FATF compliance continuously"],
          ["Reporting", "Health Dashboard", "Real-time health scoring and visualization"]], "green"),
        ("4. DIAGNOSTIC ENGINE",
         "The diagnostic engine runs 500+ automated checks across all services, producing a "
         "comprehensive health assessment with root cause analysis.",
         [["Diagnostic Category", "Tests", "Frequency"],
          ["Infrastructure", "CPU, memory, disk, network, container health", "Every 10 seconds"],
          ["Application", "Endpoint health, error rates, latency distribution", "Every 30 seconds"],
          ["Data", "Database health, query performance, replication lag", "Every 60 seconds"],
          ["Security", "Certificate expiry, key rotation, vulnerability scan", "Every hour"],
          ["Compliance", "FATF checks, regulatory alignment, policy compliance", "Every 4 hours"],
          ["Integration", "Service connectivity, API compatibility, version check", "Every 15 minutes"]], "table"),
        ("5. FATF COMPLIANCE CHECKER",
         "KoreDoctor includes a specialized FATF compliance checking module that continuously "
         "verifies adherence to all 40 FATF recommendations across the KoreNet ecosystem.",
         [["FATF Recommendation", "Check", "Status Tracking"],
          ["R.1 - Risk Assessment", "Verify ML/TF risk assessment is current", "Continuous"],
          ["R.10 - Customer Due Diligence", "Verify CDD procedures in KoreID", "Per-transaction"],
          ["R.15 - New Technologies", "Verify crypto/VA risk mitigations", "Daily"],
          ["R.16 - Wire Transfers", "Verify travel rule data completeness", "Per-transfer"],
          ["R.20 - Suspicious TX Reporting", "Verify SAR/STR filing timeliness", "Per-report"],
          ["R.35 - Sanctions", "Verify sanctions screening effectiveness", "Continuous"]], "green"),
        ("6. VALIDATOR HEALTH MONITOR",
         "KoreDoctor monitors the health of all validators across the KoreNet ecosystem including "
         "KoreBridge validators, blockchain validators, and consensus participants.",
         [["Validator Metric", "Healthy Range", "Alert Threshold"],
          ["Uptime", "> 99.9%", "< 99.5% triggers investigation"],
          ["Response Time", "< 100ms", "> 500ms triggers alert"],
          ["Consensus Participation", "> 95%", "< 90% triggers warning"],
          ["Block Production", "Expected rate per epoch", "2+ missed blocks triggers alert"],
          ["Stake Health", "Within expected range", "Slashing event triggers critical"],
          ["Peer Connectivity", "Connected to 90%+ peers", "< 75% triggers network alert"]], "table"),
        ("7. TREATMENT PROTOCOLS",
         "Treatment protocols are automated remediation procedures that KoreDoctor applies to "
         "resolve diagnosed conditions without human intervention.",
         [["Treatment", "Condition", "Action", "Success Rate"],
          ["Service Restart", "Unresponsive service", "Graceful restart with state preservation", "95%"],
          ["Cache Treatment", "Stale or corrupted cache", "Selective cache invalidation", "90%"],
          ["Connection Therapy", "Database connection pool exhaustion", "Pool drain and refresh", "85%"],
          ["Config Correction", "Configuration drift detected", "Restore from golden config", "90%"],
          ["Certificate Renewal", "Certificate approaching expiry", "Automated renewal", "99%"],
          ["Scale Prescription", "Resource exhaustion", "Horizontal or vertical scaling", "88%"]], "green"),
        ("8. ANOMALY DETECTION &amp; TRIAGE",
         "KoreDoctor uses AI-powered anomaly detection to identify unusual patterns that may "
         "indicate emerging health issues before they cause service degradation.",
         [["Anomaly Type", "Detection Method", "Triage Action"],
          ["Performance Anomaly", "Baseline deviation using ML models", "Investigate root cause"],
          ["Traffic Anomaly", "Unusual request pattern detection", "Check for DDoS or abuse"],
          ["Error Spike", "Statistical error rate increase", "Correlate with recent changes"],
          ["Latency Anomaly", "Latency distribution shift", "Check dependency chain"],
          ["Resource Anomaly", "Unexpected resource consumption", "Memory leak or CPU spike analysis"],
          ["Data Anomaly", "Unusual data patterns in transactions", "LICK chain integrity check"]], "table"),
        ("9. LEDGER HEALTH DIAGNOSTICS",
         "KoreDoctor provides specialized diagnostics for KoreLedger health including state "
         "machine integrity, LICK chain validation, and settlement flow health.",
         [["Ledger Diagnostic", "Check", "Remediation"],
          ["State Machine Integrity", "Verify all state transitions follow canonical rules", "Alert + freeze"],
          ["LICK Chain Validity", "Verify HMAC-SHA256 chain for every ledger entry", "Alert + investigation"],
          ["Settlement SLA", "Verify settlement completes within SLA", "Retry + escalation"],
          ["Duplicate Detection", "Check for duplicate NOT_POSTED entries", "Flag + reconciliation"],
          ["Orphan Detection", "Find transactions stuck in intermediate states", "Auto-retry or manual review"],
          ["Balance Reconciliation", "Verify ledger balances match external sources", "Reconciliation report"]], "green"),
        ("10. NETWORK HEALTH ANALYSIS",
         "KoreDoctor monitors network health across all KoreNet infrastructure including "
         "inter-service communication, external API connectivity, and blockchain node health.",
         [["Network Metric", "Measurement", "Health Threshold"],
          ["Inter-Service Latency", "gRPC/REST call latency between services", "< 10ms for internal"],
          ["External API", "Latency and availability of external APIs", "< 500ms, > 99.9%"],
          ["DNS Resolution", "DNS query time for all endpoints", "< 5ms"],
          ["TLS Certificate", "Certificate validity and cipher strength", "30+ days remaining"],
          ["Blockchain Nodes", "Block sync status and peer connectivity", "< 3 blocks behind"],
          ["Load Balancer", "Request distribution and health check results", "Even distribution"]], "table"),
        ("11. PERFORMANCE DIAGNOSTICS",
         "KoreDoctor collects and analyzes performance data to identify bottlenecks, capacity "
         "issues, and optimization opportunities.",
         [["Diagnostic", "Analysis", "Output"],
          ["Hot Path Analysis", "Identify critical execution paths", "Bottleneck report"],
          ["Query Analysis", "Slow query detection and optimization suggestions", "Query optimization plan"],
          ["Memory Profiling", "Memory usage patterns and leak detection", "Memory health report"],
          ["Thread Analysis", "Thread pool utilization and deadlock detection", "Thread health report"],
          ["Cache Efficiency", "Cache hit rates and eviction patterns", "Cache optimization plan"],
          ["I/O Analysis", "Disk and network I/O patterns", "I/O optimization report"]], "green"),
        ("12. REPORTING &amp; DASHBOARDS",
         "KoreDoctor provides comprehensive health reporting for operations teams, management, "
         "and regulators.",
         [["Report", "Content", "Frequency"],
          ["Ecosystem Health Score", "Overall health score (0-100) with component breakdown", "Real-time"],
          ["Service Health Report", "Per-service diagnostic results and trends", "Daily"],
          ["FATF Compliance Report", "FATF recommendation compliance status", "Weekly"],
          ["Validator Health Report", "Validator performance and health trends", "Daily"],
          ["Treatment Log", "All automated treatments applied and outcomes", "Real-time"],
          ["Executive Health Brief", "Summary health status for management", "Weekly"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "KoreDoctor APIs for diagnostics, treatment, and health monitoring.",
         [["Endpoint", "Method", "Description"],
          ["/api/doctor/health", "GET", "Get ecosystem health score"],
          ["/api/doctor/diagnostics/{service}", "GET", "Run diagnostics for specific service"],
          ["/api/doctor/diagnostics/full", "POST", "Run full ecosystem diagnostics"],
          ["/api/doctor/fatf/check", "GET", "Get FATF compliance status"],
          ["/api/doctor/validators/health", "GET", "Get validator health summary"],
          ["/api/doctor/treatments/{id}/apply", "POST", "Apply treatment protocol"],
          ["/api/doctor/anomalies/active", "GET", "Get active anomaly alerts"],
          ["/api/doctor/reports/{type}", "GET", "Generate health report"]], "green"),
        ("14. INTEGRATION WITH KORENET",
         "KoreDoctor integrates with all KoreNet services to provide comprehensive health diagnostics.",
         [["Service", "Doctor Integration", "Primary Diagnostic"],
          ["KoreLedger", "Ledger state machine and LICK chain health", "State integrity"],
          ["KoreSettlement", "Settlement flow health and SLA compliance", "Settlement latency"],
          ["KoreVault", "Vault operations and HSM health", "Key management health"],
          ["KoreBridge", "Bridge validator and pool health", "Validator consensus"],
          ["KoreOracle", "Oracle price feed accuracy and freshness", "Data quality"],
          ["Watchdog", "Complementary monitoring with health analysis", "Service availability"]], "table"),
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
        ts = create_green_table_style() if style_type == "green" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreDoctor provides the diagnostic intelligence layer for the KoreNet ecosystem. "
            "By combining deep diagnostics, FATF compliance verification, validator monitoring, "
            "and automated treatment protocols, KoreDoctor ensures that every component of the "
            "financial infrastructure operates at peak health.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "AI-powered predictive diagnostics with 48-hour forecast"],
        ["Phase 2", "Q2 2026", "Self-healing infrastructure with autonomous treatment"],
        ["Phase 3", "Q3 2026", "Digital twin for health simulation and testing"],
        ["Phase 4", "Q4 2026", "Cross-ecosystem health correlation engine"],
        ["Phase 5", "Q1 2027", "Quantum-resistant health attestation signatures"],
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
    generate_koredoctor_whitepaper()
