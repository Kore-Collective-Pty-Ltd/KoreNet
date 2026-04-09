#!/usr/bin/env python3
"""
Generate Kore Branded KoreGovernance Whitepaper PDF
====================================================
Creates a comprehensive KoreGovernance - Governance Framework Platform whitepaper.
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
KORE_GOV_PURPLE = colors.HexColor('#5b21b6')
KORE_GOV_DARK = colors.HexColor('#2e1065')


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


def create_purple_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_GOV_PURPLE), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f3ff')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#c4b5fd')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_koregovernance_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREGOVERNANCE_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreGovernance", styles['KoreTitle']))
    story.append(Paragraph("Enterprise Governance Framework &amp; Policy Enforcement Platform", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. Governance in Financial Infrastructure", "5"),
        ("3. KoreGovernance Architecture", "7"), ("4. Policy Engine &amp; Rule Framework", "9"),
        ("5. Role-Based Access Control (RBAC)", "11"), ("6. Approval Workflows &amp; Human Gates", "13"),
        ("7. Audit Trail &amp; Evidence Management", "15"), ("8. Board &amp; Committee Governance", "17"),
        ("9. Change Management &amp; Versioning", "19"), ("10. Risk Governance Framework", "21"),
        ("11. Compliance Reporting &amp; Attestation", "23"), ("12. Smart Contract Governance", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Integration with KoreNet Services", "29"),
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
         "KoreGovernance is the enterprise governance framework powering policy enforcement, approval workflows, "
         "and audit management across the entire KoreNet ecosystem. It provides role-based access control, "
         "automated policy enforcement, human gate approvals for high-risk operations, and comprehensive "
         "audit trails\u2014ensuring that every action within KoreNet is governed by policy, approved by "
         "authorized personnel, and recorded for regulatory examination.",
         [["Metric", "Value"],
          ["Governance Policies", "500+ active policies across all KoreNet services"],
          ["Approval Workflows", "50+ configurable multi-stage approval workflows"],
          ["RBAC Roles", "200+ roles with granular permission management"],
          ["Human Gates", "Tier A/B/C gates for risk-based approval routing"],
          ["Audit Records", "Every action logged with LICK-signed evidence chain"],
          ["Compliance Frameworks", "FATF, Basel III, SOX, GDPR, PCI-DSS, AML/CFT"],
          ["Services Governed", "180+ services under centralized governance control"],
          ["Policy Engine", "Real-time policy evaluation with sub-millisecond latency"]]),
        ("2. GOVERNANCE IN FINANCIAL INFRASTRUCTURE",
         "Financial infrastructure governance requires balancing operational speed with control, compliance, and risk management. "
         "Traditional governance models are either too rigid (slowing operations) or too loose (creating regulatory exposure). "
         "KoreGovernance implements adaptive governance that scales controls proportionally to risk.",
         [["Challenge", "Traditional Approach", "KoreGovernance Solution"],
          ["Policy Enforcement", "Manual review and approval", "Automated real-time policy engine"],
          ["Access Control", "Role-based with annual reviews", "Continuous RBAC with anomaly detection"],
          ["Audit Trail", "Periodic audit sampling", "100% coverage with LICK-signed evidence"],
          ["Change Management", "CAB meetings and manual tracking", "Automated change workflow with versioning"],
          ["Risk Governance", "Quarterly risk committee reviews", "Real-time risk governance dashboards"],
          ["Compliance", "Annual compliance assessments", "Continuous compliance monitoring and attestation"]]),
        ("3. KOREGOVERNANCE ARCHITECTURE",
         "KoreGovernance implements a centralized policy engine with distributed enforcement points across all KoreNet "
         "services. Policies are defined centrally, versioned, and distributed to enforcement agents embedded in every service.",
         [["Layer", "Component", "Function"],
          ["Policy Engine", "Central Policy Repository", "Store, version, and distribute governance policies"],
          ["Enforcement", "Policy Enforcement Points (PEPs)", "Evaluate policies in real-time at each service"],
          ["Approval", "Workflow Engine", "Multi-stage approval workflows with human gates"],
          ["Identity", "RBAC Engine", "Role-based access control with attribute-based extensions"],
          ["Audit", "Audit Trail Service", "Comprehensive audit logging with LICK signatures"],
          ["Reporting", "Compliance Reporter", "Automated compliance reports and attestations"]]),
        ("4. POLICY ENGINE &amp; RULE FRAMEWORK",
         "The policy engine evaluates governance rules in real-time using a declarative rule language. Policies can express "
         "complex conditions including amount thresholds, geographic restrictions, time-based controls, and multi-factor "
         "authorization requirements.",
         [["Policy Type", "Description", "Example"],
          ["Transaction Limits", "Amount-based approval thresholds", "Transactions > $1M require Tier A approval"],
          ["Geographic Controls", "Country/jurisdiction-based restrictions", "Block transactions to sanctioned jurisdictions"],
          ["Time Controls", "Time-of-day and business-hour restrictions", "High-value transfers only during business hours"],
          ["Segregation of Duties", "Prevent same person from initiating and approving", "Maker-checker enforcement"],
          ["Velocity Controls", "Rate limiting on operations per time window", "Max 10 high-value transfers per hour per user"],
          ["Compliance Rules", "Regulatory requirement enforcement", "FATF travel rule data completeness check"]]),
        ("5. ROLE-BASED ACCESS CONTROL (RBAC)",
         "KoreGovernance implements a hierarchical RBAC model with 200+ predefined roles and support for custom role creation. "
         "Roles are organized in a hierarchy where higher-level roles inherit permissions from lower levels, with explicit "
         "deny rules for sensitive operations.",
         [["Role Category", "Example Roles", "Permission Level"],
          ["Executive", "CEO, CFO, CTO, CISO", "Full ecosystem oversight"],
          ["Operations", "Treasury Manager, Settlement Ops, Bridge Ops", "Service-specific operations"],
          ["Compliance", "Compliance Officer, AML Analyst, Risk Manager", "Compliance and risk functions"],
          ["Technology", "System Admin, DevOps, Security Engineer", "Technical infrastructure"],
          ["Audit", "Internal Auditor, External Auditor, Regulator", "Read-only audit access"],
          ["Service Account", "API Service, Automated Process, Scheduler", "Programmatic access with restrictions"]]),
        ("6. APPROVAL WORKFLOWS &amp; HUMAN GATES",
         "Human gates are critical control points where automated processing pauses for human review and approval. "
         "KoreGovernance implements tiered human gates based on risk classification, ensuring that high-risk "
         "operations always receive appropriate human oversight.",
         [["Gate Tier", "Risk Level", "Approval Requirement"],
          ["Tier A", "Critical/High", "C-level approval + compliance sign-off, no auto-resolve"],
          ["Tier B", "Medium", "Department head approval within 4-hour SLA"],
          ["Tier C", "Low", "Team lead approval within 24-hour SLA"],
          ["Auto-Approve", "Minimal", "System-approved within policy parameters"],
          ["Emergency", "Crisis", "Designated emergency approver with post-facto audit"],
          ["Multi-Sig", "Custom", "M-of-N approval from designated approval group"]]),
        ("7. AUDIT TRAIL &amp; EVIDENCE MANAGEMENT",
         "Every action within the governed KoreNet ecosystem generates a LICK-signed audit record. The audit trail is "
         "immutable, chain-linked, and independently verifiable\u2014providing complete forensic capability for "
         "regulatory examinations and internal investigations.",
         [["Audit Component", "Description", "Retention"],
          ["Action Log", "Every user and system action with full context", "7 years minimum"],
          ["Approval Evidence", "Complete approval chain with timestamps and signatures", "7 years minimum"],
          ["Policy Evaluation", "Every policy evaluation result with inputs and outputs", "5 years minimum"],
          ["Access Log", "Authentication and authorization events", "3 years minimum"],
          ["Change Log", "Every configuration and policy change with diff", "Permanent"],
          ["Violation Log", "Policy violations with context and resolution", "7 years minimum"]]),
        ("8. BOARD &amp; COMMITTEE GOVERNANCE",
         "KoreGovernance supports formal board and committee governance structures with meeting management, "
         "resolution tracking, and delegated authority frameworks.",
         [["Committee", "Scope", "Meeting Frequency"],
          ["Board of Directors", "Strategic direction, major decisions, risk appetite", "Quarterly"],
          ["Risk Committee", "Enterprise risk management, risk limits, escalations", "Monthly"],
          ["Compliance Committee", "Regulatory compliance, policy updates, audit findings", "Monthly"],
          ["Technology Committee", "IT governance, security, architecture decisions", "Monthly"],
          ["Audit Committee", "Internal/external audit oversight, financial reporting", "Quarterly"],
          ["Crisis Committee", "Emergency response, crisis management, Frontliners activation", "Ad-hoc"]]),
        ("9. CHANGE MANAGEMENT &amp; VERSIONING",
         "All governance artifacts\u2014policies, roles, workflows, and configurations\u2014are version-controlled with "
         "full change history. Changes follow a formal change management process with impact assessment, approval, "
         "testing, and rollback capability.",
         [["Change Phase", "Activity", "Gate"],
          ["Request", "Submit change request with business justification", "Auto-logged"],
          ["Impact Assessment", "Automated impact analysis across all services", "Risk scoring"],
          ["Approval", "Route to appropriate approval workflow based on risk", "Human gate"],
          ["Testing", "Deploy to governance staging environment for validation", "Automated tests"],
          ["Deployment", "Progressive rollout with canary deployment", "Health checks"],
          ["Post-Deploy", "Monitor for policy evaluation changes and rollback if needed", "Watchdog monitoring"]]),
        ("10. RISK GOVERNANCE FRAMEWORK",
         "The risk governance framework defines the risk appetite, risk limits, and escalation paths for all KoreNet "
         "operations. It integrates with KoreTreasury risk models and Sentinel threat detection.",
         [["Risk Category", "Governance Control", "Escalation Path"],
          ["Market Risk", "VaR limits, position limits, concentration limits", "Risk Committee -> Board"],
          ["Credit Risk", "Counterparty limits, exposure caps, rating triggers", "Risk Committee -> CFO"],
          ["Operational Risk", "Loss event thresholds, control failures", "Operations -> Risk Committee"],
          ["Compliance Risk", "Regulatory breach severity classification", "Compliance -> Legal -> Board"],
          ["Cyber Risk", "Security incident severity classification", "CISO -> Crisis Committee"],
          ["Reputational Risk", "Brand impact assessment triggers", "PR -> CEO -> Board"]]),
        ("11. COMPLIANCE REPORTING &amp; ATTESTATION",
         "KoreGovernance generates automated compliance reports and attestation certificates for all regulatory "
         "frameworks. Reports are generated on schedule or on-demand with full evidence backing.",
         [["Report", "Framework", "Frequency"],
          ["AML/CFT Report", "FATF, FIC Act, FinCEN", "Monthly + ad-hoc"],
          ["Capital Adequacy", "Basel III/IV", "Quarterly"],
          ["Data Protection", "GDPR, CCPA, POPIA", "Annual + breach reports"],
          ["SOX Attestation", "Sarbanes-Oxley", "Annual"],
          ["PCI Compliance", "PCI-DSS", "Annual assessment"],
          ["Board Report", "Corporate Governance Code", "Quarterly"]]),
        ("12. SMART CONTRACT GOVERNANCE",
         "KoreGovernance extends governance controls to smart contract operations across 15+ blockchains. "
         "Smart contract deployments, upgrades, and high-value interactions require governance approval.",
         [["Governance Control", "Smart Contract Scope", "Approval"],
          ["Deployment", "New smart contract deployment to any chain", "Tier A approval + security audit"],
          ["Upgrade", "Proxy upgrade or contract migration", "Tier A approval + code review"],
          ["High-Value Tx", "Contract interaction above value threshold", "Tier B approval"],
          ["Admin Functions", "Contract admin role changes", "Multi-sig (3-of-5)"],
          ["Emergency Pause", "Contract pause in security incident", "Emergency approver (post-facto audit)"],
          ["Parameter Change", "Contract parameter modification", "Tier C approval"]]),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "KoreGovernance exposes APIs for policy management, approval workflows, audit queries, and compliance reporting.",
         [["Endpoint", "Method", "Description"],
          ["/api/governance/policies", "GET", "List all active governance policies"],
          ["/api/governance/policies/{id}/evaluate", "POST", "Evaluate policy against action context"],
          ["/api/governance/approvals/pending", "GET", "Get pending approval requests"],
          ["/api/governance/approvals/{id}/approve", "POST", "Approve a pending request"],
          ["/api/governance/audit/search", "POST", "Search audit trail with filters"],
          ["/api/governance/roles", "GET", "List all RBAC roles and permissions"],
          ["/api/governance/compliance/reports", "GET", "List available compliance reports"],
          ["/api/governance/changes/history", "GET", "Get change management history"]]),
        ("14. INTEGRATION WITH KORENET SERVICES",
         "KoreGovernance is embedded in every KoreNet service through Policy Enforcement Points (PEPs) that "
         "evaluate governance policies before every significant action.",
         [["Service", "Governance Controls", "Gate Level"],
          ["KoreSettlement", "Transaction limits, corridor restrictions, compliance gates", "Tier A/B"],
          ["KoreTreasury", "Fund movement limits, investment policy, reserve thresholds", "Tier A"],
          ["KoreVault", "Vault access controls, release authorization, key management", "Tier A"],
          ["KoreBridge", "Bridge limits, chain restrictions, fee policy", "Tier B"],
          ["KoreOne", "Card limits, spending controls, issuance approval", "Tier B/C"],
          ["KoreSafe", "Wallet creation limits, withdrawal thresholds, key rotation", "Tier B"]]),
    ]

    for title, body, table_data in sections:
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
        ts = create_purple_table_style() if sections.index((title, body, table_data)) % 2 == 0 else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    # Section 15
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreGovernance provides the definitive enterprise governance framework for financial infrastructure. "
            "By embedding policy enforcement, human gates, and audit trails into every KoreNet service, "
            "KoreGovernance ensures that the entire ecosystem operates within defined risk appetites, "
            "regulatory requirements, and organizational policies.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "AI-powered governance anomaly detection"],
        ["Phase 2", "Q2 2026", "DAO governance integration for decentralized operations"],
        ["Phase 3", "Q3 2026", "Quantum-resistant governance attestation signatures"],
        ["Phase 4", "Q4 2026", "Regulatory technology (RegTech) marketplace integration"],
        ["Phase 5", "Q1 2027", "Cross-jurisdictional governance harmonization engine"],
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
    generate_koregovernance_whitepaper()
