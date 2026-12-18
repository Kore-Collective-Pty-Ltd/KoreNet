#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Kore Branded Sentinel Whitepaper PDF
===============================================
Creates a comprehensive Sentinel - Security Monitoring & Threat Detection whitepaper.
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
KORE_SENTINEL_RED = colors.HexColor('#b91c1c')
KORE_SENTINEL_DARK = colors.HexColor('#450a0a')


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


def create_sentinel_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_SENTINEL_RED), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fef2f2')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fca5a5')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_sentinel_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_SENTINEL_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("Sentinel", styles['KoreTitle']))
    story.append(Paragraph("Security Monitoring, Threat Detection &amp; OmniView Dashboard Platform", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. The Security Challenge", "5"),
        ("3. Sentinel Architecture", "7"), ("4. OmniView Dashboard", "9"),
        ("5. Threat Detection Engine", "11"), ("6. Real-Time Monitoring", "13"),
        ("7. Alert Management &amp; Escalation", "15"), ("8. Ledger Finality Module", "17"),
        ("9. AI-Powered Anomaly Detection", "19"), ("10. Incident Response Automation", "21"),
        ("11. Security Intelligence &amp; Reporting", "23"), ("12. Integration with KoreNet", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Compliance &amp; Audit", "29"),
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
         "Sentinel is the security monitoring and threat detection platform operating at "
         "https://sentinel.korenet.cloud. It provides real-time monitoring of 180+ KoreNet services, "
         "AI-powered threat detection, the OmniView unified security dashboard, ledger finality "
         "verification, and automated incident response\u2014protecting the entire Kore Collective "
         "financial infrastructure from cyber threats, fraud, and operational failures.",
         [["Metric", "Value"],
          ["Sentinel Endpoint", "https://sentinel.korenet.cloud"],
          ["Services Monitored", "180+ across the KoreNet ecosystem"],
          ["Threat Detection", "AI-powered with ML models trained on financial threat patterns"],
          ["Alert Response", "Sub-second automated response for critical threats"],
          ["OmniView Dashboard", "Unified security command center with real-time visualization"],
          ["Ledger Finality", "Sentinel.LedgerFinality module for state machine verification"],
          ["Incident Response", "Automated playbooks with human escalation for Tier A events"],
          ["Uptime Monitoring", "99.9999% monitoring availability"]], "sentinel"),
        ("2. THE SECURITY CHALLENGE",
         "Financial infrastructure faces sophisticated threats including APT attacks, insider threats, "
         "smart contract exploits, and transaction manipulation. Sentinel provides defense-in-depth "
         "protection across every layer of the KoreNet stack.",
         [["Threat Category", "Examples", "Sentinel Protection"],
          ["Cyber Attacks", "DDoS, APT, ransomware, zero-day exploits", "Network monitoring, WAF, IDS/IPS"],
          ["Financial Fraud", "Transaction manipulation, double-spending", "Ledger integrity verification"],
          ["Insider Threats", "Unauthorized access, data exfiltration", "Behavioral analytics, UEBA"],
          ["Smart Contract", "Reentrancy, flash loan attacks, oracle manipulation", "Contract monitoring"],
          ["Infrastructure", "Server compromise, network intrusion", "Infrastructure monitoring"],
          ["Compliance", "Regulatory violations, data breaches", "Compliance monitoring"]], "table"),
        ("3. SENTINEL ARCHITECTURE",
         "Sentinel implements a multi-layer security architecture with detection, response, and "
         "recovery capabilities operating across all KoreNet infrastructure.",
         [["Layer", "Component", "Function"],
          ["Collection", "Agent Network", "Collect logs, metrics, and events from 180+ services"],
          ["Processing", "Stream Processor", "Real-time event processing and correlation"],
          ["Detection", "Threat Engine", "AI/ML-based threat detection and classification"],
          ["Response", "Response Orchestrator", "Automated and manual incident response"],
          ["Visualization", "OmniView Dashboard", "Unified security command center"],
          ["Intelligence", "Threat Intelligence", "External threat feed integration"]], "sentinel"),
        ("4. OMNIVIEW DASHBOARD",
         "OmniView is the unified security command center providing real-time visualization of the "
         "entire KoreNet security posture across all services, regions, and threat categories.",
         [["Dashboard Component", "Visualization", "Data Source"],
          ["Threat Map", "Global threat activity heat map", "All Sentinel agents"],
          ["Service Health", "180+ service status indicators", "Watchdog + Sentinel"],
          ["Transaction Monitor", "Real-time transaction flow visualization", "KoreLedger"],
          ["Alert Feed", "Prioritized alert stream with context", "Threat Engine"],
          ["Incident Tracker", "Active incident status and timeline", "Response Orchestrator"],
          ["Compliance Score", "Real-time compliance posture scoring", "KoreCompliance"]], "table"),
        ("5. THREAT DETECTION ENGINE",
         "The threat detection engine combines rule-based detection, ML anomaly detection, and "
         "behavioral analytics to identify threats across all KoreNet operations.",
         [["Detection Type", "Method", "Coverage"],
          ["Signature-Based", "Known threat pattern matching", "Known malware, attack signatures"],
          ["Anomaly Detection", "ML deviation from baseline behavior", "Unknown threats, zero-day"],
          ["Behavioral Analytics", "User and entity behavior analysis (UEBA)", "Insider threats"],
          ["Network Analysis", "Traffic pattern and flow analysis", "Network intrusions, DDoS"],
          ["Transaction Analysis", "Financial transaction pattern detection", "Fraud, manipulation"],
          ["Smart Contract Monitor", "On-chain activity monitoring", "Contract exploits"]], "sentinel"),
        ("6. REAL-TIME MONITORING",
         "Sentinel provides sub-second monitoring across all KoreNet infrastructure with "
         "agent-based collection and centralized stream processing.",
         [["Monitor Type", "Metrics", "Frequency"],
          ["Infrastructure", "CPU, memory, disk, network, container health", "1-second intervals"],
          ["Application", "Request rates, error rates, latency (p50/p99)", "1-second intervals"],
          ["Transaction", "Settlement rates, failure rates, SLA compliance", "Real-time"],
          ["Security", "Authentication events, access patterns, firewall logs", "Real-time"],
          ["Blockchain", "Block production, validator health, gas usage", "Block-level"],
          ["Compliance", "Policy violations, audit events, regulatory alerts", "Real-time"]], "table"),
        ("7. ALERT MANAGEMENT &amp; ESCALATION",
         "Sentinel implements a tiered alert system with automated response for low-severity alerts "
         "and human escalation for critical threats.",
         [["Alert Tier", "Severity", "Response", "SLA"],
          ["P1 Critical", "System compromise or data breach", "Immediate auto-response + CISO paging", "< 1 minute"],
          ["P2 High", "Active attack or significant anomaly", "Auto-mitigation + security team alert", "< 5 minutes"],
          ["P3 Medium", "Suspicious activity or degradation", "Team notification + investigation", "< 30 minutes"],
          ["P4 Low", "Minor anomaly or informational", "Logged for review", "< 4 hours"],
          ["P5 Info", "System events and audit entries", "Dashboard display only", "Next business day"]], "sentinel"),
        ("8. LEDGER FINALITY MODULE",
         "Sentinel.LedgerFinality is a specialized module that monitors the KoreLedger state machine "
         "for integrity violations, state inconsistencies, and finality failures.",
         [["Monitor", "Check", "Action on Failure"],
          ["State Progression", "Verify forward-only state transitions", "LedgerStateMismatchException"],
          ["Duplicate Detection", "Check for duplicate NOT_POSTED entries", "Auto-freeze + escalation"],
          ["SLA Monitoring", "Verify state transition SLA compliance", "Violation record + escalation"],
          ["LICK Verification", "Verify LICK signature chain integrity", "Tamper alert + lockdown"],
          ["Invariant Check", "Validate all global invariants continuously", "Auto-freeze + investigation"],
          ["Bank ACK Tracking", "Monitor bank acknowledgment flow", "Timeout alert + retry"]], "table"),
        ("9. AI-POWERED ANOMALY DETECTION",
         "Sentinel uses machine learning models trained on KoreNet operational data to detect "
         "anomalies that rule-based systems would miss.",
         [["ML Model", "Purpose", "Training Data"],
          ["Transaction Anomaly", "Detect unusual transaction patterns", "12 months historical transactions"],
          ["User Behavior", "Detect unusual user access patterns", "User activity logs"],
          ["Network Anomaly", "Detect unusual network traffic", "Network flow data"],
          ["Settlement Anomaly", "Detect settlement timing irregularities", "Settlement history"],
          ["Price Anomaly", "Detect oracle price manipulation", "KoreOracle price history"],
          ["System Anomaly", "Detect infrastructure degradation patterns", "Infrastructure metrics"]], "sentinel"),
        ("10. INCIDENT RESPONSE AUTOMATION",
         "Sentinel automates incident response with pre-defined playbooks for common threat scenarios, "
         "reducing mean time to response (MTTR) to sub-second for automated responses.",
         [["Playbook", "Trigger", "Automated Response"],
          ["DDoS Mitigation", "Traffic volume threshold breach", "WAF rules + traffic scrubbing"],
          ["Account Lockout", "Brute force authentication attempts", "Account lock + IP block"],
          ["Transaction Freeze", "Anomalous transaction patterns", "Halt transactions + investigation"],
          ["Bridge Pause", "Bridge anomaly detected", "Pause bridge operations"],
          ["Key Compromise", "Unauthorized key access attempt", "Key rotation + lockdown"],
          ["Data Breach", "Data exfiltration detected", "Network isolation + forensics"]], "table"),
        ("11. SECURITY INTELLIGENCE &amp; REPORTING",
         "Sentinel generates comprehensive security intelligence reports for management, regulators, "
         "and auditors.",
         [["Report", "Content", "Frequency"],
          ["Daily Security Brief", "Threat summary, alerts, incidents", "Daily"],
          ["Weekly Threat Report", "Threat trends, attack patterns, vulnerabilities", "Weekly"],
          ["Monthly Executive Report", "Security posture, KPIs, recommendations", "Monthly"],
          ["Incident Report", "Detailed incident analysis and lessons learned", "Per incident"],
          ["Compliance Report", "Security compliance status across frameworks", "Monthly"],
          ["Threat Intelligence", "External threat landscape and indicators", "Real-time"]], "sentinel"),
        ("12. INTEGRATION WITH KORENET",
         "Sentinel is embedded in every KoreNet service through lightweight agents that provide "
         "comprehensive monitoring coverage.",
         [["Service", "Sentinel Coverage", "Primary Threat"],
          ["KoreSettlement", "Transaction monitoring, rail integrity", "Settlement fraud"],
          ["KoreVault", "Vault access monitoring, key operations", "Key compromise"],
          ["KoreBridge", "Bridge operation monitoring, validator health", "Bridge exploits"],
          ["KoreLedger", "Ledger state integrity, LICK verification", "State manipulation"],
          ["KoreOne", "Card transaction monitoring, fraud detection", "Card fraud"],
          ["KoreSafe", "Wallet activity, withdrawal monitoring", "Unauthorized access"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "Sentinel exposes APIs for monitoring, alerting, and incident management.",
         [["Endpoint", "Method", "Description"],
          ["/api/sentinel/alerts", "GET", "Get active security alerts"],
          ["/api/sentinel/alerts/{id}/acknowledge", "POST", "Acknowledge an alert"],
          ["/api/sentinel/incidents", "GET", "Get active incidents"],
          ["/api/sentinel/incidents/{id}", "GET", "Get incident details"],
          ["/api/sentinel/threats/indicators", "GET", "Get threat indicators"],
          ["/api/sentinel/health", "GET", "Get Sentinel system health"],
          ["/api/sentinel/reports/{type}", "GET", "Generate security report"],
          ["/ws/sentinel/alerts", "WS", "Real-time alert stream"]], "sentinel"),
        ("14. COMPLIANCE &amp; AUDIT",
         "Sentinel maintains compliance with security frameworks and provides audit support.",
         [["Framework", "Requirement", "Sentinel Coverage"],
          ["ISO 27001", "Information security management", "Full ISMS support"],
          ["SOC 2", "Security, availability, confidentiality", "Continuous monitoring"],
          ["PCI-DSS", "Payment card data security", "Cardholder data monitoring"],
          ["NIST CSF", "Cybersecurity framework", "Identify, Protect, Detect, Respond, Recover"],
          ["CIS Controls", "Critical security controls", "20 CIS controls coverage"],
          ["GDPR", "Data protection monitoring", "Breach detection and notification"]], "table"),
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
        ts = create_sentinel_table_style() if style_type == "sentinel" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "Sentinel provides comprehensive security monitoring and threat detection for the entire "
            "KoreNet ecosystem. With AI-powered anomaly detection, the OmniView command center, and "
            "automated incident response, Sentinel ensures that every financial operation is protected "
            "against cyber threats, fraud, and operational failures.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "Quantum threat detection and post-quantum security monitoring"],
        ["Phase 2", "Q2 2026", "Decentralized threat intelligence sharing network"],
        ["Phase 3", "Q3 2026", "Autonomous AI-powered incident response with self-healing"],
        ["Phase 4", "Q4 2026", "Predictive threat modeling with attack simulation"],
        ["Phase 5", "Q1 2027", "Zero-trust architecture enforcement engine"],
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
    generate_sentinel_whitepaper()
