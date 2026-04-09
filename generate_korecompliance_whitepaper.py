#!/usr/bin/env python3
"""
Generate Kore Branded KoreCompliance Whitepaper PDF
====================================================
Creates a comprehensive KoreCompliance - Regulatory Compliance Engine whitepaper.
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
KORE_COMPLY_RED = colors.HexColor('#991b1b')
KORE_COMPLY_DARK = colors.HexColor('#450a0a')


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


def create_red_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_COMPLY_RED), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fef2f2')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fca5a5')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_korecompliance_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KORECOMPLIANCE_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreCompliance", styles['KoreTitle']))
    story.append(Paragraph("Regulatory Compliance Engine &amp; AML/KYC Framework", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. The Compliance Landscape", "5"),
        ("3. KoreCompliance Architecture", "7"), ("4. KYC - Know Your Customer Engine", "9"),
        ("5. AML - Anti-Money Laundering Framework", "11"), ("6. Transaction Monitoring", "13"),
        ("7. Sanctions Screening &amp; PEP Checks", "15"), ("8. FATF Travel Rule Compliance", "17"),
        ("9. Data Protection (GDPR/CCPA/POPIA)", "19"), ("10. Suspicious Activity Reporting", "21"),
        ("11. Regulatory Framework Coverage", "23"), ("12. Risk-Based Approach (RBA)", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Audit &amp; Examination Support", "29"),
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
         "KoreCompliance is the regulatory compliance engine ensuring that every financial operation across the "
         "KoreNet ecosystem meets global regulatory requirements. From KYC identity verification to AML transaction "
         "monitoring, sanctions screening, FATF travel rule compliance, and data protection\u2014KoreCompliance "
         "provides a unified compliance layer that operates in real-time across 200+ jurisdictions.",
         [["Metric", "Value"],
          ["Jurisdictions Covered", "200+ countries with jurisdiction-specific rule sets"],
          ["Compliance Checks", "Real-time screening on every transaction"],
          ["KYC Levels", "Tiered KYC: Basic, Enhanced, Corporate, Institutional"],
          ["Sanctions Lists", "OFAC, EU, UN, UK, AU, CA, and 30+ national lists"],
          ["Transaction Monitoring", "ML-powered pattern detection across all rails"],
          ["FATF Compliance", "Full Travel Rule implementation for cross-border transactions"],
          ["Data Protection", "GDPR, CCPA, POPIA, and 40+ data protection frameworks"],
          ["Reporting", "Automated SAR/STR generation with regulatory filing"]], "red"),
        ("2. THE COMPLIANCE LANDSCAPE",
         "Financial compliance has become increasingly complex with overlapping regulatory frameworks across "
         "traditional finance and digital assets. Organizations face fines exceeding $10B annually for "
         "compliance failures. KoreCompliance addresses this with a unified, real-time compliance engine.",
         [["Challenge", "Impact", "KoreCompliance Solution"],
          ["Multi-Jurisdiction", "Different rules per country", "200+ jurisdiction rule engine"],
          ["Real-Time Requirements", "Instant screening needed", "Sub-100ms compliance checks"],
          ["Crypto Regulations", "Evolving crypto rules", "Adaptive crypto compliance module"],
          ["Data Privacy", "Conflicting data requirements", "Privacy-preserving compliance"],
          ["Scale", "Millions of transactions daily", "100K+ checks per second"],
          ["Evidence", "Regulators demand proof", "LICK-signed compliance certificates"]], "table"),
        ("3. KORECOMPLIANCE ARCHITECTURE",
         "KoreCompliance implements a multi-engine architecture with dedicated modules for KYC, AML, sanctions, "
         "transaction monitoring, and reporting. Each module operates independently but shares a unified risk "
         "scoring framework and evidence management system.",
         [["Engine", "Function", "Integration"],
          ["KYC Engine", "Identity verification and risk classification", "KoreID, Onfido, Jumio"],
          ["AML Engine", "Anti-money laundering pattern detection", "All transaction rails"],
          ["Sanctions Engine", "Real-time sanctions list screening", "OFAC, EU, UN, 30+ lists"],
          ["Transaction Monitor", "ML-powered suspicious activity detection", "All KoreNet services"],
          ["FATF Engine", "Travel rule data collection and transmission", "SWIFT, blockchain, gRPC"],
          ["Reporting Engine", "Automated regulatory report generation", "200+ regulatory bodies"]], "red"),
        ("4. KYC - KNOW YOUR CUSTOMER ENGINE",
         "The KYC engine provides tiered identity verification with progressive disclosure. Customers start "
         "with basic KYC and upgrade to enhanced verification as their transaction volumes and risk profiles increase.",
         [["KYC Tier", "Requirements", "Transaction Limits"],
          ["Basic (Tier 1)", "Name, email, phone, selfie", "Low-value transactions only"],
          ["Standard (Tier 2)", "Government ID, address proof, liveness check", "Standard limits"],
          ["Enhanced (Tier 3)", "Source of funds, employment, additional ID", "High-value enabled"],
          ["Corporate", "Company registration, UBO identification, directors", "Corporate limits"],
          ["Institutional", "Regulatory license, financial statements, AML program", "Unlimited"]], "table"),
        ("5. AML - ANTI-MONEY LAUNDERING FRAMEWORK",
         "The AML framework implements a risk-based approach to detecting money laundering, terrorist financing, "
         "and proliferation financing. Machine learning models analyze transaction patterns across all rails to "
         "identify suspicious behavior in real-time.",
         [["AML Feature", "Detection Method", "Action"],
          ["Structuring Detection", "Pattern analysis for split transactions", "Alert + SAR consideration"],
          ["Layering Detection", "Complex transaction chain analysis", "Investigation trigger"],
          ["Round-Trip Detection", "Funds returning to originator patterns", "Auto-flag + review"],
          ["Velocity Analysis", "Unusual transaction frequency/volume", "Risk score adjustment"],
          ["Peer Group Analysis", "Compare behavior to similar profiles", "Anomaly flagging"],
          ["Geographic Risk", "High-risk jurisdiction transaction patterns", "Enhanced monitoring"]], "red"),
        ("6. TRANSACTION MONITORING",
         "The transaction monitoring engine processes every financial operation in real-time, applying rule-based "
         "and ML-based detection to identify suspicious patterns across all KoreNet settlement rails.",
         [["Monitor Type", "Description", "Coverage"],
          ["Rule-Based", "Deterministic rules for known patterns (thresholds, lists)", "All transactions"],
          ["ML-Based", "Machine learning for unknown patterns and anomalies", "All transactions"],
          ["Network Analysis", "Graph-based relationship and flow analysis", "Cross-entity"],
          ["Behavioral", "Customer behavioral deviation detection", "Per-customer"],
          ["Cross-Border", "Enhanced monitoring for international transactions", "All cross-border"],
          ["Crypto-Specific", "On-chain analysis, mixer detection, darknet flagging", "All crypto transactions"]], "table"),
        ("7. SANCTIONS SCREENING &amp; PEP CHECKS",
         "KoreCompliance performs real-time sanctions screening against 30+ global sanctions lists and PEP "
         "databases. Screening occurs at onboarding, per-transaction, and on batch schedule to catch new listings.",
         [["Sanctions List", "Jurisdiction", "Update Frequency"],
          ["OFAC SDN", "United States", "Real-time (within minutes)"],
          ["EU Consolidated", "European Union", "Daily"],
          ["UN Security Council", "Global", "Real-time"],
          ["UK HMT", "United Kingdom", "Daily"],
          ["FATF High-Risk List", "Global", "Updated per FATF plenary"],
          ["30+ National Lists", "Country-specific", "Daily to weekly"]], "red"),
        ("8. FATF TRAVEL RULE COMPLIANCE",
         "KoreCompliance implements the FATF Travel Rule (Recommendation 16) requiring originator and beneficiary "
         "information to travel with cross-border transactions. This applies to both traditional wire transfers "
         "and virtual asset transfers.",
         [["Data Element", "Requirement", "Validation"],
          ["Originator Name", "Full legal name of sender", "KoreID verified"],
          ["Originator Account", "Account/wallet identifier", "System validated"],
          ["Originator Address", "Physical or registered address", "Address verification"],
          ["Beneficiary Name", "Full legal name of recipient", "KoreID or external verification"],
          ["Beneficiary Account", "Account/wallet identifier", "Format validated"],
          ["Transaction Reference", "Unique transaction reference (UETR)", "System generated"]], "table"),
        ("9. DATA PROTECTION (GDPR/CCPA/POPIA)",
         "KoreCompliance implements data protection controls compliant with GDPR, CCPA, POPIA, and 40+ global "
         "data protection frameworks. Privacy-by-design principles are embedded throughout.",
         [["Framework", "Key Requirements", "Implementation"],
          ["GDPR", "Consent, minimization, right to erasure", "Consent management, pseudonymization"],
          ["CCPA", "Right to know, delete, opt-out of sale", "Data inventory, deletion workflows"],
          ["POPIA", "SA data protection, responsible party duties", "POPIA-specific controls"],
          ["LGPD", "Brazil data protection requirements", "Brazilian data handler compliance"],
          ["PDPA", "Singapore personal data protection", "Asia-Pacific data controls"],
          ["Cross-Border", "International data transfer restrictions", "Adequacy decisions, SCCs"]], "red"),
        ("10. SUSPICIOUS ACTIVITY REPORTING",
         "KoreCompliance automates the generation and filing of Suspicious Activity Reports (SARs), Suspicious "
         "Transaction Reports (STRs), and Currency Transaction Reports (CTRs) across all applicable jurisdictions.",
         [["Report Type", "Trigger", "Filing Authority"],
          ["SAR (US)", "Suspicious activity exceeding thresholds", "FinCEN"],
          ["STR (SA)", "Suspicious transactions per FIC Act", "FIC South Africa"],
          ["SAR (UK)", "Proceeds of crime suspicion", "NCA (UK)"],
          ["CTR (US)", "Cash transactions > $10,000", "FinCEN"],
          ["Cross-Border Report", "Cross-border transfers > threshold", "Jurisdiction-specific"],
          ["Terrorism Financing", "Any terrorism financing suspicion", "Multiple authorities"]], "table"),
        ("11. REGULATORY FRAMEWORK COVERAGE",
         "KoreCompliance provides coverage across major global regulatory frameworks for both traditional "
         "finance and digital assets.",
         [["Framework", "Scope", "KoreCompliance Coverage"],
          ["FATF Standards", "Global AML/CFT standards", "Full 40 recommendations"],
          ["Basel III/IV", "Banking supervision", "Capital, liquidity, leverage"],
          ["MiCA", "EU crypto-asset regulation", "Full MiCA compliance module"],
          ["SEC Regulations", "US securities law", "Securities compliance"],
          ["FCA Rules", "UK financial conduct", "FCA rule engine"],
          ["SARB/FSCA", "South African financial regulation", "Full SA compliance"]], "red"),
        ("12. RISK-BASED APPROACH (RBA)",
         "KoreCompliance implements a risk-based approach to compliance, allocating more resources and controls "
         "to higher-risk customers, transactions, and jurisdictions. Risk scores are continuously recalculated.",
         [["Risk Factor", "Assessment", "Control Level"],
          ["Customer Risk", "KYC tier, source of funds, occupation", "Low/Medium/High/Very High"],
          ["Geographic Risk", "Country risk rating, sanctions proximity", "Low/Medium/High/Prohibited"],
          ["Product Risk", "Service type, complexity, anonymity potential", "Low/Medium/High"],
          ["Channel Risk", "In-person vs remote, mobile vs desktop", "Low/Medium/High"],
          ["Transaction Risk", "Amount, frequency, counterparty, destination", "Dynamic per-transaction"],
          ["Behavioral Risk", "Deviation from established patterns", "ML-scored continuous"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "KoreCompliance exposes APIs for compliance screening, KYC management, monitoring, and reporting.",
         [["Endpoint", "Method", "Description"],
          ["/api/compliance/screen", "POST", "Real-time compliance screening for transaction"],
          ["/api/compliance/kyc/verify", "POST", "Initiate KYC verification for customer"],
          ["/api/compliance/kyc/{id}/status", "GET", "Get KYC verification status"],
          ["/api/compliance/sanctions/check", "POST", "Sanctions list screening"],
          ["/api/compliance/monitoring/alerts", "GET", "Get active monitoring alerts"],
          ["/api/compliance/sar/generate", "POST", "Generate suspicious activity report"],
          ["/api/compliance/travel-rule/submit", "POST", "Submit FATF travel rule data"],
          ["/api/compliance/risk-score/{id}", "GET", "Get customer risk score"]], "red"),
        ("14. AUDIT &amp; EXAMINATION SUPPORT",
         "KoreCompliance provides comprehensive audit and regulatory examination support with pre-built "
         "examination packages and real-time data room capabilities.",
         [["Audit Feature", "Description", "Output"],
          ["Examination Package", "Pre-built regulatory exam data packages", "PDF + structured data"],
          ["Data Room", "Secure virtual data room for examiner access", "Web portal + API"],
          ["Evidence Chain", "LICK-signed compliance evidence chain", "Cryptographic proof"],
          ["Sampling Support", "Statistical sampling tools for auditors", "Sample sets + methodology"],
          ["Gap Analysis", "Automated compliance gap identification", "Gap report + remediation"],
          ["Historical Replay", "Replay compliance decisions with full context", "Decision audit trail"]], "table"),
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
        else:
            cw = [2*inch, 2*inch, 2*inch]
        ts = create_red_table_style() if style_type == "red" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    # Section 15
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreCompliance delivers comprehensive regulatory compliance across the entire KoreNet ecosystem. "
            "By unifying KYC, AML, sanctions screening, transaction monitoring, and regulatory reporting under "
            "a single real-time compliance engine, KoreCompliance ensures that every financial operation meets "
            "the strictest global regulatory standards.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "AI-powered compliance officer assistant"],
        ["Phase 2", "Q2 2026", "Real-time regulatory change management engine"],
        ["Phase 3", "Q3 2026", "Privacy-preserving compliance with zero-knowledge proofs"],
        ["Phase 4", "Q4 2026", "Global regulatory harmonization engine"],
        ["Phase 5", "Q1 2027", "Predictive compliance with pre-emptive risk mitigation"],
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
    generate_korecompliance_whitepaper()
