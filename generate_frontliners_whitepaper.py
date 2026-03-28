#!/usr/bin/env python3
"""
Generate Kore Branded Frontliners Whitepaper PDF
==================================================
Creates a comprehensive Frontliners - Crisis Arbitration & Geopolitical Protocol whitepaper.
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
KORE_FRONT_OLIVE = colors.HexColor('#3f6212')
KORE_FRONT_DARK = colors.HexColor('#1a2e05')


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


def create_olive_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_FRONT_OLIVE), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fee7')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#a3e635')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_frontliners_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_FRONTLINERS_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("Frontliners", styles['KoreTitle']))
    story.append(Paragraph("Crisis Arbitration, Geopolitical Protocols &amp; Emergency Routing Platform", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. Crisis in Financial Infrastructure", "5"),
        ("3. Frontliners Architecture", "7"), ("4. Arbitration Node Network", "9"),
        ("5. Geopolitical Protocol Engine", "11"), ("6. Emergency Routing System", "13"),
        ("7. Backup Communication Channels", "15"), ("8. Crisis Classification &amp; Response", "17"),
        ("9. Sanctions &amp; Embargo Management", "19"), ("10. Conflict Zone Operations", "21"),
        ("11. Diplomatic Channel Protocols", "23"), ("12. Recovery &amp; Restoration", "25"),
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
         "Frontliners is the crisis arbitration and geopolitical protocol platform within the KoreNet "
         "ecosystem. It provides emergency routing of financial operations during geopolitical crises, "
         "natural disasters, and infrastructure failures\u2014ensuring that critical financial flows "
         "continue even when primary systems, networks, or entire jurisdictions become unavailable. "
         "Operating through 4 global arbitration nodes and 4 backup communication channels, "
         "Frontliners guarantees financial continuity under the most extreme conditions.",
         [["Metric", "Value"],
          ["Arbitration Nodes", "Geneva, Singapore, London, New York"],
          ["Backup Channels", "Satellite, Quantum, Diplomatic, Radio"],
          ["Crisis Response Time", "< 30 seconds for automated response"],
          ["Geopolitical Protocols", "200+ country-specific crisis playbooks"],
          ["Sanctions Coverage", "Real-time OFAC, EU, UN, 30+ national lists"],
          ["Conflict Zone Support", "Active operations in 15+ conflict-affected regions"],
          ["Recovery SLA", "< 4 hours for full service restoration"],
          ["Communication Redundancy", "4-layer backup with zero single point of failure"]], "olive"),
        ("2. CRISIS IN FINANCIAL INFRASTRUCTURE",
         "Financial infrastructure faces existential threats from geopolitical conflicts, sanctions "
         "escalations, natural disasters, and infrastructure failures. A single submarine cable cut, "
         "sanctions escalation, or regime change can isolate entire financial networks.",
         [["Crisis Type", "Impact", "Historical Example"],
          ["Geopolitical Conflict", "Banking system isolation, SWIFT disconnection", "Russia SWIFT exclusion 2022"],
          ["Sanctions Escalation", "Sudden asset freezes, corridor closures", "Iran/DPRK sanctions"],
          ["Natural Disaster", "Data center destruction, network outage", "Japan earthquake 2011"],
          ["Submarine Cable", "Internet connectivity loss for regions", "Tonga cable cut 2022"],
          ["Regime Change", "Banking system collapse, currency crisis", "Zimbabwe, Lebanon"],
          ["Cyber Attack", "Financial system compromise at national level", "Bangladesh Bank heist"]], "table"),
        ("3. FRONTLINERS ARCHITECTURE",
         "Frontliners implements a distributed architecture with 4 global arbitration nodes operating "
         "independently, each capable of sustaining full financial operations for their region.",
         [["Component", "Function", "Redundancy"],
          ["Arbitration Nodes", "Regional crisis coordination centers", "4 global nodes, any 1 sufficient"],
          ["Protocol Engine", "Geopolitical protocol evaluation", "Replicated across all nodes"],
          ["Emergency Router", "Re-route financial flows during crisis", "Active-active across regions"],
          ["Channel Manager", "Manage backup communication channels", "4 independent channels"],
          ["Crisis Classifier", "Real-time crisis detection and classification", "AI-powered + manual override"],
          ["Recovery Engine", "Post-crisis service restoration", "Automated with human gates"]], "olive"),
        ("4. ARBITRATION NODE NETWORK",
         "Four geographically distributed arbitration nodes provide global coverage with jurisdictional "
         "neutrality and independent operation capability.",
         [["Node", "Location", "Region Coverage", "Jurisdiction"],
          ["Alpha", "Geneva, Switzerland", "EMEA + Central/South America", "Swiss neutrality"],
          ["Beta", "Singapore", "APAC + Middle East", "Singapore financial hub"],
          ["Gamma", "London, UK", "Europe + Africa", "UK common law"],
          ["Delta", "New York, USA", "Americas + Global USD", "US federal jurisdiction"]], "table"),
        ("5. GEOPOLITICAL PROTOCOL ENGINE",
         "The protocol engine maintains 200+ country-specific crisis playbooks that define automated "
         "responses to geopolitical events affecting financial operations.",
         [["Protocol Category", "Trigger", "Automated Response"],
          ["Sanctions Protocol", "New sanctions announced by OFAC/EU/UN", "Immediate corridor freeze + reroute"],
          ["War Protocol", "Armed conflict declaration", "Emergency routing + asset protection"],
          ["Coup Protocol", "Regime change or government collapse", "Banking system isolation + backup"],
          ["Embargo Protocol", "Trade/financial embargo imposed", "Corridor shutdown + alternative routing"],
          ["Disaster Protocol", "Natural disaster affecting infrastructure", "Failover to backup systems"],
          ["Cyber War Protocol", "State-sponsored cyber attack detected", "Network isolation + forensics"]], "olive"),
        ("6. EMERGENCY ROUTING SYSTEM",
         "When primary financial corridors become unavailable, the emergency routing system "
         "automatically finds alternative paths through the global financial network.",
         [["Routing Strategy", "Description", "Activation"],
          ["Geographic Reroute", "Route through alternative geographic corridors", "Automatic"],
          ["Rail Switch", "Switch from blocked rail to alternative (SWIFT to blockchain)", "Automatic"],
          ["Proxy Routing", "Route through neutral jurisdiction intermediary", "Semi-automatic"],
          ["Store-and-Forward", "Queue transactions for delivery when corridor reopens", "Automatic"],
          ["Diplomatic Pouch", "Route through diplomatic communication channels", "Manual approval"],
          ["Satellite Relay", "Route through satellite communication", "Automatic fallback"]], "table"),
        ("7. BACKUP COMMUNICATION CHANNELS",
         "Frontliners maintains 4 independent backup communication channels ensuring financial "
         "operations continue even when internet connectivity is completely lost.",
         [["Channel", "Technology", "Bandwidth", "Latency"],
          ["Satellite", "LEO satellite constellation (Starlink/Iridium)", "50 Mbps", "40-100ms"],
          ["Quantum", "QKD (Quantum Key Distribution) secured channel", "1 Gbps", "< 10ms"],
          ["Diplomatic", "Embassy-routed encrypted communication", "10 Mbps", "Variable"],
          ["Radio", "HF radio with digital encoding", "9.6 Kbps", "< 1 second"]], "olive"),
        ("8. CRISIS CLASSIFICATION &amp; RESPONSE",
         "Frontliners classifies crises into severity levels that determine the automated response "
         "and human escalation requirements.",
         [["Level", "Severity", "Response", "Approval"],
          ["Level 1", "Monitor", "Increase monitoring, no operational change", "Automatic"],
          ["Level 2", "Advisory", "Pre-position backup routes, alert teams", "Automatic + notification"],
          ["Level 3", "Elevated", "Activate backup routes for affected corridors", "Automatic + Tier C gate"],
          ["Level 4", "Critical", "Full emergency routing, backup channels active", "Tier B gate required"],
          ["Level 5", "Catastrophic", "Complete failover to backup infrastructure", "Crisis Committee + Tier A"]], "table"),
        ("9. SANCTIONS &amp; EMBARGO MANAGEMENT",
         "Frontliners provides real-time sanctions management including immediate corridor freezes, "
         "transaction rollback for in-flight transactions, and compliance evidence generation.",
         [["Sanctions Action", "Trigger", "Timeline"],
          ["Corridor Freeze", "New sanctions list publication", "< 5 minutes from publication"],
          ["In-Flight Review", "Transactions in pipeline to sanctioned entities", "Immediate hold"],
          ["Asset Freeze", "Freeze assets of newly sanctioned entities", "< 1 hour"],
          ["Compliance Report", "Generate compliance evidence for regulators", "< 24 hours"],
          ["Alternative Route", "Find compliant alternative corridors", "< 4 hours"],
          ["Client Notification", "Notify affected clients of sanctions impact", "< 2 hours"]], "olive"),
        ("10. CONFLICT ZONE OPERATIONS",
         "Frontliners enables continued financial operations in conflict-affected regions where "
         "traditional banking infrastructure has been disrupted or destroyed.",
         [["Capability", "Technology", "Use Case"],
          ["Mobile Banking", "Satellite-connected mobile terminals", "Displaced populations"],
          ["Cash Distribution", "Tracked cash distribution with KoreID", "Humanitarian aid"],
          ["Crypto Rails", "Blockchain-based value transfer", "Bypass destroyed banking infra"],
          ["Identity Continuity", "KoreID portable identity for displaced persons", "Refugee financial access"],
          ["Aid Tracking", "End-to-end humanitarian aid fund tracking", "Donor transparency"],
          ["Currency Stabilization", "Stablecoin issuance for collapsed currencies", "Economic continuity"]], "table"),
        ("11. DIPLOMATIC CHANNEL PROTOCOLS",
         "Diplomatic channels provide a final fallback communication mechanism using embassy "
         "networks and diplomatic pouch protocols for critical financial operations.",
         [["Protocol", "Description", "Security"],
          ["Embassy Relay", "Financial data relayed through embassy networks", "Diplomatic encryption"],
          ["Pouch Protocol", "Digital financial data via diplomatic pouch", "Physical + digital security"],
          ["Consul Authentication", "Embassy staff authenticate critical operations", "Biometric + credential"],
          ["Treaty Corridor", "Use bilateral treaty obligations for financial routing", "Treaty-backed"],
          ["Red Phone", "Direct head-of-state communication for critical flows", "Maximum security"],
          ["UN Channel", "United Nations communication infrastructure", "International law protected"]], "olive"),
        ("12. RECOVERY &amp; RESTORATION",
         "After a crisis subsides, the recovery engine manages the orderly restoration of normal "
         "financial operations with full reconciliation.",
         [["Recovery Phase", "Activity", "SLA"],
          ["Assessment", "Evaluate damage and current state", "< 1 hour"],
          ["Reconciliation", "Reconcile all transactions processed during crisis", "< 4 hours"],
          ["Restoration", "Restore primary corridors and systems", "< 8 hours"],
          ["Validation", "Verify all systems functioning correctly", "< 12 hours"],
          ["Reporting", "Generate crisis response report for regulators", "< 24 hours"],
          ["Lessons Learned", "Update playbooks based on crisis experience", "< 1 week"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "Frontliners APIs for crisis management, routing, and status monitoring.",
         [["Endpoint", "Method", "Description"],
          ["/api/frontliners/status", "GET", "Get current crisis level and active protocols"],
          ["/api/frontliners/crisis/activate", "POST", "Activate crisis protocol (authorized only)"],
          ["/api/frontliners/routing/alternatives", "GET", "Get alternative routes for corridor"],
          ["/api/frontliners/sanctions/check", "POST", "Check corridor against active sanctions"],
          ["/api/frontliners/channels/status", "GET", "Get backup channel availability"],
          ["/api/frontliners/recovery/initiate", "POST", "Initiate recovery procedures"],
          ["/api/frontliners/nodes/health", "GET", "Get arbitration node health status"],
          ["/ws/frontliners/alerts", "WS", "Real-time crisis alert stream"]], "olive"),
        ("14. INTEGRATION WITH KORENET",
         "Frontliners integrates with all KoreNet services to provide crisis resilience across "
         "the entire ecosystem.",
         [["Service", "Frontliners Support", "Crisis Benefit"],
          ["KoreSettlement", "Emergency rail switching and rerouting", "Settlement continuity"],
          ["KoreRouter", "Alternative routing during corridor disruption", "Payment continuity"],
          ["KoreBridge", "Bridge failover across chains during outages", "Cross-chain continuity"],
          ["Sentinel", "Crisis detection and threat intelligence sharing", "Early warning"],
          ["KoreVault", "Emergency vault operations and asset protection", "Asset preservation"],
          ["KoreGovernance", "Crisis governance with emergency approval paths", "Governance continuity"]], "table"),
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
        ts = create_olive_table_style() if style_type == "olive" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "Frontliners provides the crisis resilience layer that ensures KoreNet financial operations "
            "continue under the most extreme geopolitical, environmental, and infrastructure conditions. "
            "With 4 global arbitration nodes, 4 backup communication channels, and 200+ crisis "
            "playbooks, Frontliners guarantees that no single event can halt KoreNet operations.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "AI-powered crisis prediction with 48-hour advance warning"],
        ["Phase 2", "Q2 2026", "Quantum-encrypted backup communication network"],
        ["Phase 3", "Q3 2026", "Autonomous crisis response with zero human intervention"],
        ["Phase 4", "Q4 2026", "CBDC emergency issuance for currency collapse scenarios"],
        ["Phase 5", "Q1 2027", "Space-based financial relay nodes for global coverage"],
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
    generate_frontliners_whitepaper()
