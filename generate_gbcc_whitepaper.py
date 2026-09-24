#!/usr/bin/env python3
"""
Generate Kore Branded GBCC Whitepaper PDF
===========================================
Creates a comprehensive GBCC - Global Business Continuity Center whitepaper.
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
    KeepTogether,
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

KORE_NAVY = colors.HexColor("#003366")
KORE_BLUE = colors.HexColor("#1a365d")
KORE_LIGHT_BLUE = colors.HexColor("#2c5282")
KORE_GOLD = colors.HexColor("#d69e2e")
KORE_GRAY = colors.HexColor("#4a5568")
KORE_GBCC_MAROON = colors.HexColor("#7f1d1d")
KORE_GBCC_DARK = colors.HexColor("#450a0a")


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
            name="KoreBody",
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
            name="Quote",
            parent=styles["Normal"],
            fontSize=11,
            textColor=KORE_GRAY,
            fontName="Helvetica-Oblique",
            leftIndent=30,
            rightIndent=30,
            spaceAfter=15,
            spaceBefore=15,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CellText",
            parent=styles["Normal"],
            fontSize=9,
            leading=12,
            wordWrap="CJK",
        )
    )
    return styles


def wrap_cells(data, styles):
    cell_style = styles["CellText"]
    result = [data[0]]
    for row in data[1:]:
        wrapped = []
        for cell in row:
            text = (
                str(cell)
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            wrapped.append(Paragraph(text, cell_style))
        result.append(wrapped)
    return result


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
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]
    )


def create_maroon_table_style():
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), KORE_GBCC_MAROON),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fef2f2")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#fca5a5")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 1), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]
    )


def generate_gbcc_whitepaper():
    filename = str(
        OUTPUT_DIR / f"KORE_GBCC_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf"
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

    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("KORE COLLECTIVE", styles["KoreTitle"]))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("=" * 50, styles["KoreFooter"]))
    story.append(Spacer(1, 0.4 * inch))
    story.append(Paragraph("GBCC", styles["KoreTitle"]))
    story.append(
        Paragraph(
            "Global Business Continuity Center - Enterprise Resilience Platform",
            styles["KoreSubtitle"],
        )
    )
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("Technical Whitepaper", styles["KoreSubtitle"]))
    story.append(Spacer(1, 0.8 * inch))
    story.append(Paragraph("Version 7.7.7", styles["KoreBody"]))
    story.append(
        Paragraph(
            f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles["KoreBody"]
        )
    )
    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles["KoreFooter"]))
    story.append(Paragraph("Registration: 2020/118214/07", styles["KoreFooter"]))
    story.append(
        Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles["KoreFooter"])
    )

    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.3 * inch))
    toc_items = [
        ("1. Executive Summary", "3"),
        ("2. Business Continuity Imperative", "5"),
        ("3. GBCC Architecture", "7"),
        ("4. Disaster Recovery Framework", "9"),
        ("5. Multi-Region Failover", "11"),
        ("6. Data Replication &amp; Backup", "13"),
        ("7. Business Impact Analysis", "15"),
        ("8. Recovery Time &amp; Point Objectives", "17"),
        ("9. Crisis Communication", "19"),
        ("10. Pandemic &amp; Remote Operations", "21"),
        ("11. Testing &amp; Drills", "23"),
        ("12. Regulatory Compliance", "25"),
        ("13. API Reference &amp; Endpoints", "27"),
        ("14. Integration with KoreNet", "29"),
        ("15. Conclusion &amp; Roadmap", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5 * inch, 1 * inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    sections = [
        (
            "1. EXECUTIVE SUMMARY",
            "The Global Business Continuity Center (GBCC) is the enterprise resilience platform ensuring "
            "that KoreNet financial operations survive and recover from any disruption\u2014natural disasters, "
            "cyber attacks, pandemics, geopolitical events, or infrastructure failures. GBCC provides "
            "multi-region failover, automated disaster recovery, business impact analysis, crisis "
            "communication, and regulatory-compliant continuity planning across the entire ecosystem.",
            [
                ["Metric", "Value"],
                [
                    "Recovery Regions",
                    "5+ geographic regions with independent operation capability",
                ],
                ["RTO (Critical Services)", "< 15 minutes for Tier 1 services"],
                [
                    "RPO (Critical Data)",
                    "< 0 seconds (synchronous replication) for Tier 1",
                ],
                [
                    "DR Test Frequency",
                    "Quarterly full DR drills with documented results",
                ],
                ["Business Impact Analysis", "Annual BIA with 180+ service assessment"],
                [
                    "Crisis Communication",
                    "Multi-channel with < 5 minute stakeholder notification",
                ],
                ["Compliance", "ISO 22301, FFIEC, PRA, APRA BC/DR requirements"],
                ["Pandemic Readiness", "100% remote operation capability"],
            ],
            "maroon",
        ),
        (
            "2. BUSINESS CONTINUITY IMPERATIVE",
            "Financial regulators worldwide require comprehensive business continuity programs. A single "
            "hour of downtime for critical financial infrastructure can result in billions in losses and "
            "regulatory penalties. GBCC ensures KoreNet meets the strictest continuity requirements.",
            [
                ["Threat", "Impact", "GBCC Mitigation"],
                [
                    "Data Center Loss",
                    "Complete loss of primary site",
                    "Active-active multi-region",
                ],
                [
                    "Cyber Attack",
                    "Ransomware or destructive malware",
                    "Isolated recovery environment",
                ],
                [
                    "Natural Disaster",
                    "Earthquake, flood, hurricane",
                    "Geographic distribution",
                ],
                ["Pandemic", "Workforce unavailability", "100% remote operations"],
                [
                    "Supply Chain",
                    "Vendor or cloud provider failure",
                    "Multi-cloud strategy",
                ],
                [
                    "Insider Threat",
                    "Deliberate sabotage",
                    "Air-gapped backups + integrity checks",
                ],
            ],
            "table",
        ),
        (
            "3. GBCC ARCHITECTURE",
            "GBCC implements a multi-layer resilience architecture with active-active operations across "
            "regions, automated failover, and isolated recovery environments.",
            [
                ["Layer", "Component", "Function"],
                [
                    "Active-Active",
                    "Multi-Region Cluster",
                    "Concurrent operation across 5+ regions",
                ],
                [
                    "Failover",
                    "Automated Failover Controller",
                    "Detect failure and redirect traffic",
                ],
                [
                    "Replication",
                    "Data Replication Engine",
                    "Synchronous and async data replication",
                ],
                [
                    "Recovery",
                    "DR Orchestrator",
                    "Automated disaster recovery procedures",
                ],
                [
                    "Communication",
                    "Crisis Comm Platform",
                    "Stakeholder notification and coordination",
                ],
                ["Testing", "DR Test Engine", "Automated and manual DR testing"],
            ],
            "maroon",
        ),
        (
            "4. DISASTER RECOVERY FRAMEWORK",
            "GBCC implements a tiered DR framework with different recovery strategies based on "
            "service criticality and business impact.",
            [
                ["DR Strategy", "Description", "Applicable Tier"],
                [
                    "Active-Active",
                    "Both sites process live traffic simultaneously",
                    "Tier 1 (Critical)",
                ],
                [
                    "Hot Standby",
                    "Standby ready to take over in minutes",
                    "Tier 2 (High)",
                ],
                [
                    "Warm Standby",
                    "Standby with recent data, needs startup",
                    "Tier 3 (Standard)",
                ],
                [
                    "Cold Standby",
                    "Infrastructure provisioned on demand",
                    "Tier 4 (Best Effort)",
                ],
                [
                    "Backup Restore",
                    "Restore from backups to new infrastructure",
                    "Archival services",
                ],
                [
                    "Isolated Recovery",
                    "Air-gapped recovery for cyber incidents",
                    "All tiers (cyber DR)",
                ],
            ],
            "table",
        ),
        (
            "5. MULTI-REGION FAILOVER",
            "GBCC manages automated failover across 5+ geographic regions with health-based "
            "routing and deterministic failover order.",
            [
                ["Region", "Role", "Failover Priority"],
                ["Europe (London)", "Primary for EMEA operations", "Priority 1"],
                [
                    "North America (Virginia)",
                    "Primary for Americas operations",
                    "Priority 1",
                ],
                [
                    "Asia-Pacific (Singapore)",
                    "Primary for APAC operations",
                    "Priority 1",
                ],
                [
                    "Africa (Johannesburg)",
                    "Primary for Africa + home base",
                    "Priority 1",
                ],
                ["Middle East (Dubai)", "Secondary for EMEA overflow", "Priority 2"],
                ["Oceania (Sydney)", "Secondary for APAC overflow", "Priority 2"],
            ],
            "maroon",
        ),
        (
            "6. DATA REPLICATION &amp; BACKUP",
            "GBCC ensures all critical data is replicated across regions with appropriate consistency "
            "levels and backup strategies.",
            [
                ["Data Type", "Replication", "Backup", "RPO"],
                [
                    "Ledger Data",
                    "Synchronous multi-region",
                    "Hourly snapshots + WAL",
                    "0 seconds",
                ],
                [
                    "Transaction Data",
                    "Synchronous primary + async secondary",
                    "Hourly to 3 regions",
                    "0 seconds",
                ],
                [
                    "Configuration",
                    "GitOps (version controlled)",
                    "Git + encrypted backup",
                    "0 (git)",
                ],
                [
                    "Vault Keys",
                    "Shamir shards across 3+ regions",
                    "HSM backup per region",
                    "0 seconds",
                ],
                [
                    "User Data",
                    "Async replication to DR site",
                    "Daily encrypted backup",
                    "< 1 minute",
                ],
                [
                    "Logs &amp; Metrics",
                    "Async to centralized logging",
                    "30-day retention + archive",
                    "< 5 minutes",
                ],
            ],
            "table",
        ),
        (
            "7. BUSINESS IMPACT ANALYSIS",
            "GBCC conducts annual Business Impact Analysis (BIA) across all 180+ KoreNet services "
            "to classify criticality and determine recovery requirements.",
            [
                ["BIA Factor", "Assessment", "Output"],
                [
                    "Revenue Impact",
                    "Financial loss per hour of downtime",
                    "Dollar value per service",
                ],
                [
                    "Regulatory Impact",
                    "Regulatory penalties for service disruption",
                    "Risk classification",
                ],
                [
                    "Customer Impact",
                    "Number of customers affected by disruption",
                    "Customer impact score",
                ],
                [
                    "Operational Impact",
                    "Dependency on other services and processes",
                    "Dependency criticality",
                ],
                [
                    "Reputational Impact",
                    "Brand and market confidence impact",
                    "Reputation risk score",
                ],
                [
                    "Recovery Priority",
                    "Composite score determining recovery order",
                    "Tier 1/2/3/4 classification",
                ],
            ],
            "maroon",
        ),
        (
            "8. RECOVERY TIME &amp; POINT OBJECTIVES",
            "Recovery objectives are defined per service tier based on BIA results and regulatory "
            "requirements.",
            [
                ["Service Tier", "RTO", "RPO", "Examples"],
                [
                    "Tier 1 (Critical)",
                    "< 15 minutes",
                    "0 seconds",
                    "KoreSettlement, KoreVault, KoreLedger",
                ],
                [
                    "Tier 2 (High)",
                    "< 1 hour",
                    "< 5 minutes",
                    "KoreBridge, KoreOracle, KoreRouter",
                ],
                [
                    "Tier 3 (Standard)",
                    "< 4 hours",
                    "< 1 hour",
                    "KoreOne, KorePay, KoreValues",
                ],
                [
                    "Tier 4 (Best Effort)",
                    "< 24 hours",
                    "< 24 hours",
                    "Reporting, analytics, batch",
                ],
            ],
            "table",
        ),
        (
            "9. CRISIS COMMUNICATION",
            "GBCC provides multi-channel crisis communication for stakeholder notification during "
            "business continuity events.",
            [
                ["Stakeholder", "Channel", "Notification SLA"],
                ["Executive Team", "Phone call + secure app", "< 2 minutes"],
                ["Operations Teams", "PagerDuty + SMS + Teams", "< 5 minutes"],
                ["Regulators", "Secure portal + encrypted email", "< 30 minutes"],
                ["Clients (Institutional)", "Dedicated hotline + email", "< 1 hour"],
                ["Clients (Retail)", "App notification + email + web", "< 2 hours"],
                ["Media / Public", "Press release + website", "< 4 hours"],
            ],
            "maroon",
        ),
        (
            "10. PANDEMIC &amp; REMOTE OPERATIONS",
            "GBCC ensures KoreNet can operate with 100% of workforce remote, addressing pandemic "
            "and workforce disruption scenarios.",
            [
                ["Capability", "Description", "Readiness"],
                [
                    "Remote Access",
                    "Secure VPN + zero-trust access for all staff",
                    "100% ready",
                ],
                [
                    "Communication",
                    "Video conferencing, chat, collaboration tools",
                    "100% ready",
                ],
                [
                    "Operations",
                    "Remote monitoring, deployment, incident response",
                    "100% ready",
                ],
                [
                    "Key Management",
                    "Remote key ceremony capability",
                    "Available with MPC",
                ],
                ["Compliance", "Remote compliance and audit operations", "100% ready"],
                ["Testing", "Remote DR testing and validation", "100% ready"],
            ],
            "table",
        ),
        (
            "11. TESTING &amp; DRILLS",
            "GBCC conducts regular testing to validate recovery capabilities and identify gaps.",
            [
                ["Test Type", "Frequency", "Scope"],
                [
                    "Tabletop Exercise",
                    "Monthly",
                    "Scenario-based discussion with key personnel",
                ],
                [
                    "Component Test",
                    "Monthly",
                    "Individual service failover and recovery",
                ],
                [
                    "Partial DR Drill",
                    "Quarterly",
                    "Multi-service failover to DR region",
                ],
                [
                    "Full DR Drill",
                    "Semi-Annually",
                    "Complete failover of all critical services",
                ],
                ["Cyber Recovery", "Quarterly", "Recovery from cyber attack drill"],
                [
                    "Communication Test",
                    "Monthly",
                    "Crisis communication chain validation",
                ],
            ],
            "maroon",
        ),
        (
            "12. REGULATORY COMPLIANCE",
            "GBCC ensures compliance with global business continuity and disaster recovery regulations.",
            [
                ["Regulation", "Requirement", "GBCC Coverage"],
                [
                    "ISO 22301",
                    "Business continuity management system",
                    "Full BCMS implementation",
                ],
                [
                    "FFIEC",
                    "US financial institution BC/DR requirements",
                    "Full compliance",
                ],
                [
                    "PRA (UK)",
                    "Operational resilience requirements",
                    "Impact tolerances defined",
                ],
                [
                    "APRA (AU)",
                    "CPS 232 Business Continuity Management",
                    "Full compliance",
                ],
                [
                    "SARB/FSCA (SA)",
                    "South African BC/DR requirements",
                    "Full compliance",
                ],
                [
                    "MAS (SG)",
                    "Technology Risk Management Guidelines",
                    "Full compliance",
                ],
            ],
            "table",
        ),
        (
            "13. API REFERENCE &amp; ENDPOINTS",
            "GBCC APIs for continuity management, failover control, and status monitoring.",
            [
                ["Endpoint", "Method", "Description"],
                [
                    "/api/gbcc/status",
                    "GET",
                    "Get current GBCC status and active events",
                ],
                [
                    "/api/gbcc/failover/initiate",
                    "POST",
                    "Initiate regional failover (authorized)",
                ],
                [
                    "/api/gbcc/failover/status",
                    "GET",
                    "Get failover progress and health",
                ],
                [
                    "/api/gbcc/recovery/plan",
                    "GET",
                    "Get current recovery plan and priorities",
                ],
                [
                    "/api/gbcc/communication/notify",
                    "POST",
                    "Send crisis communication to stakeholders",
                ],
                ["/api/gbcc/tests/schedule", "POST", "Schedule DR test or drill"],
                ["/api/gbcc/bia/report", "GET", "Get latest BIA report"],
                ["/api/gbcc/compliance/status", "GET", "Get BC/DR compliance status"],
            ],
            "maroon",
        ),
        (
            "14. INTEGRATION WITH KORENET",
            "GBCC provides business continuity coverage for the entire KoreNet ecosystem.",
            [
                ["Service", "GBCC Coverage", "DR Strategy"],
                [
                    "KoreSettlement",
                    "Active-active multi-region settlement",
                    "Active-Active",
                ],
                [
                    "KoreVault",
                    "Multi-region vault with key shard distribution",
                    "Active-Active",
                ],
                [
                    "KoreLedger",
                    "Synchronous ledger replication across regions",
                    "Active-Active",
                ],
                ["KoreBridge", "Multi-region bridge validators", "Hot Standby"],
                ["Frontliners", "Crisis coordination with GBCC", "Active-Active"],
                ["KoreOps", "Multi-region deployment infrastructure", "Hot Standby"],
            ],
            "table",
        ),
    ]

    for title, body, table_data, style_type in sections:
        story.append(PageBreak())
        story.append(
            KeepTogether(
                [
                    Paragraph(title, styles["SectionHeader"]),
                    Spacer(1, 0.2 * inch),
                    Paragraph(body, styles["KoreBody"]),
                ]
            )
        )
        ncols = len(table_data[0])
        if ncols == 2:
            cw = [2.5 * inch, 3.5 * inch]
        elif ncols == 3:
            cw = [2 * inch, 2 * inch, 2 * inch]
        else:
            cw = [1.5 * inch] * ncols
        ts = (
            create_maroon_table_style()
            if style_type == "maroon"
            else create_table_style()
        )
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    story.append(PageBreak())
    story.append(
        KeepTogether(
            [
                Paragraph("15. CONCLUSION &amp; ROADMAP", styles["SectionHeader"]),
                Spacer(1, 0.2 * inch),
                Paragraph(
                    "The Global Business Continuity Center ensures that KoreNet financial operations survive "
                    "any disruption. With multi-region active-active architecture, automated failover, "
                    "comprehensive DR testing, and regulatory-compliant continuity planning, GBCC provides "
                    "the resilience foundation that financial infrastructure demands.",
                    styles["KoreBody"],
                ),
            ]
        )
    )
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        [
            "Phase 1",
            "Q1 2026",
            "AI-powered disruption prediction with 24-hour early warning",
        ],
        ["Phase 2", "Q2 2026", "Autonomous failover with zero human intervention"],
        ["Phase 3", "Q3 2026", "Space-based DR infrastructure for ultimate resilience"],
        ["Phase 4", "Q4 2026", "Quantum-resistant data replication and backup"],
        ["Phase 5", "Q1 2027", "Digital twin for real-time DR simulation"],
    ]
    roadmap_table = Table(
        wrap_cells(roadmap_data, styles), colWidths=[1 * inch, 1.2 * inch, 3.8 * inch]
    )
    roadmap_table.setStyle(create_table_style())
    story.append(roadmap_table)

    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles["KoreFooter"]))
    story.append(Paragraph("Registration: 2020/118214/07", styles["KoreFooter"]))
    story.append(
        Paragraph(
            f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["KoreFooter"],
        )
    )

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_gbcc_whitepaper()
