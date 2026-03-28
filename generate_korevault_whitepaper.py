#!/usr/bin/env python3
"""
Generate Kore Branded KoreVault Whitepaper PDF
================================================
Creates a comprehensive KoreVault - Secure Storage & Master Vault Platform whitepaper.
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
KORE_VAULT_STEEL = colors.HexColor('#374151')
KORE_VAULT_DARK = colors.HexColor('#111827')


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


def create_steel_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_VAULT_STEEL), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f3f4f6')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9ca3af')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_korevault_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREVAULT_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreVault", styles['KoreTitle']))
    story.append(Paragraph("Enterprise Secure Storage &amp; Master Vault Controller Platform", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. The Digital Asset Custody Challenge", "5"),
        ("3. KoreVault Architecture", "7"), ("4. Master Vault Controller", "9"),
        ("5. Vault Ledger Integration", "11"), ("6. HSM &amp; Key Management", "13"),
        ("7. Multi-Signature Operations", "15"), ("8. Escrow Vault Services", "17"),
        ("9. Cold, Warm &amp; Hot Storage", "19"), ("10. Vault Access Control", "21"),
        ("11. Backup &amp; Disaster Recovery", "23"), ("12. Integration with KoreNet", "25"),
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
         "KoreVault is the enterprise secure storage and master vault controller platform operating at "
         "https://vault.korenet.cloud. It provides institutional-grade custody for digital assets, fiat "
         "reserves, and financial instruments\u2014with HSM-protected key management, multi-signature "
         "operations, escrow services, and full ledger integration through the Vault Ledger.",
         [["Metric", "Value"],
          ["Vault Endpoint", "https://vault.korenet.cloud"],
          ["Supported Assets", "500+ crypto tokens, 150+ fiat currencies, bonds, NCDs"],
          ["HSM Protection", "FIPS 140-2 Level 3 certified HSM clusters"],
          ["Key Management", "BIP-32/44/84 hierarchical deterministic keys"],
          ["Multi-Sig", "Configurable M-of-N threshold signatures"],
          ["Storage Tiers", "Cold (air-gapped), Warm (HSM), Hot (API-accessible)"],
          ["Escrow", "Smart contract and KESF escrow services"],
          ["LICK Integrity", "Every vault operation LICK-signed and chain-linked"]], "steel"),
        ("2. THE DIGITAL ASSET CUSTODY CHALLENGE",
         "Institutional digital asset custody requires balancing security with accessibility. Assets must "
         "be protected against theft, loss, and insider threats while remaining accessible for settlement, "
         "trading, and redemption operations within strict SLA windows.",
         [["Challenge", "Risk", "KoreVault Solution"],
          ["Key Security", "Private key theft or loss", "HSM-protected, multi-sig, MPC"],
          ["Insider Threat", "Malicious insider accessing keys", "Segregated duties, multi-sig"],
          ["Availability", "Assets locked and inaccessible", "Tiered storage with SLA guarantees"],
          ["Regulatory", "Custody regulations compliance", "SOC 2 Type II, ISAE 3402"],
          ["Disaster Recovery", "Key loss in disaster scenario", "Geo-distributed backup shards"],
          ["Audit", "Proving custody at point in time", "LICK-signed proof of reserves"]], "table"),
        ("3. KOREVAULT ARCHITECTURE",
         "KoreVault implements a layered architecture with the Master Vault Controller at the top, "
         "managing sub-vaults for different asset classes and operational purposes.",
         [["Layer", "Component", "Function"],
          ["Master Controller", "Vault Controller Service", "Central coordination of all vault operations"],
          ["Key Management", "HSM Cluster", "Hardware-secured key generation and signing"],
          ["Storage Engine", "Tiered Storage Manager", "Cold, warm, and hot storage management"],
          ["Ledger", "Vault Ledger", "Immutable record of all vault operations"],
          ["Escrow", "Escrow Service", "Conditional release and multi-sig escrow"],
          ["API Gateway", "Vault API", "Authenticated API access for vault operations"]], "steel"),
        ("4. MASTER VAULT CONTROLLER",
         "The Master Vault Controller is the central coordination engine that manages all vault operations "
         "including deposits, withdrawals, transfers, and escrow releases. It enforces governance policies "
         "and maintains the vault ledger state.",
         [["Controller Function", "Description", "Authorization"],
          ["Deposit Processing", "Accept and verify incoming asset deposits", "Automatic verification"],
          ["Withdrawal Processing", "Process withdrawal requests with multi-sig", "M-of-N approval required"],
          ["Internal Transfer", "Move assets between vault accounts", "Governance policy check"],
          ["Escrow Management", "Create and manage escrow conditions", "Compliance approval"],
          ["Reserve Management", "Maintain minimum reserve levels", "Automatic enforcement"],
          ["Emergency Lockdown", "Lock all vault operations on security alert", "CISO or emergency approver"]], "table"),
        ("5. VAULT LEDGER INTEGRATION",
         "The Vault Ledger maintains an immutable record of every vault operation, linked to KoreLedger "
         "for ecosystem-wide financial truth. Every deposit, withdrawal, and transfer is LICK-signed.",
         [["Ledger Entry", "Trigger", "Evidence"],
          ["Deposit Record", "Asset received and verified", "Transaction hash, amount, source"],
          ["Withdrawal Record", "Asset sent from vault", "Multi-sig evidence, destination"],
          ["Transfer Record", "Internal vault-to-vault move", "Transfer authorization chain"],
          ["Escrow Lock", "Funds locked in escrow", "Escrow conditions, LICK signature"],
          ["Escrow Release", "Conditions met, funds released", "Release evidence, multi-sig"],
          ["Reserve Update", "Reserve balance change", "Reserve calculation evidence"]], "steel"),
        ("6. HSM &amp; KEY MANAGEMENT",
         "KoreVault uses FIPS 140-2 Level 3 certified HSM clusters for all cryptographic operations. "
         "Private keys never leave the HSM boundary\u2014all signing operations occur within the "
         "hardware security module.",
         [["HSM Feature", "Specification", "Protection"],
          ["HSM Standard", "FIPS 140-2 Level 3", "Tamper-evident + active zeroization"],
          ["Key Generation", "True random number generator within HSM", "Never exposed externally"],
          ["Key Storage", "Encrypted key store within HSM boundary", "Hardware-protected encryption"],
          ["Signing", "All signing within HSM, keys never exported", "Side-channel resistant"],
          ["Key Rotation", "Automated key rotation per policy", "Zero-downtime rotation"],
          ["Backup", "Encrypted key backup with M-of-N recovery", "Geographic distribution"]], "table"),
        ("7. MULTI-SIGNATURE OPERATIONS",
         "KoreVault supports configurable multi-signature schemes for vault operations. High-value "
         "withdrawals, escrow releases, and key management operations require M-of-N approval.",
         [["Operation", "Default Threshold", "Configurable"],
          ["Standard Withdrawal", "2-of-3", "Yes, per vault policy"],
          ["High-Value Withdrawal", "3-of-5", "Yes, per governance"],
          ["Escrow Release", "2-of-3 + compliance", "Yes, per escrow terms"],
          ["Key Rotation", "3-of-5 admins", "Yes, per security policy"],
          ["Emergency Lockdown", "1-of-3 emergency", "Fixed, not configurable"],
          ["Master Vault Access", "4-of-7 board members", "Yes, per board resolution"]], "steel"),
        ("8. ESCROW VAULT SERVICES",
         "The escrow vault provides conditional fund locking and release services for KESF settlement "
         "flows, bond operations, and other conditional transactions.",
         [["Escrow Type", "Condition", "Release Mechanism"],
          ["KESF Escrow", "Settlement conditions met", "Multi-sig + compliance cert"],
          ["Bond Escrow", "Bond maturity or call", "Automatic on date or call trigger"],
          ["Trade Escrow", "DVP conditions satisfied", "Atomic swap or DVP confirmation"],
          ["Time-Lock Escrow", "Time condition elapsed", "Automatic on timestamp"],
          ["Multi-Party Escrow", "All parties approve", "M-of-N multi-party signature"],
          ["Smart Contract Escrow", "On-chain conditions met", "Smart contract execution"]], "table"),
        ("9. COLD, WARM &amp; HOT STORAGE",
         "KoreVault implements three storage tiers optimized for different security and accessibility "
         "requirements. The majority of assets are held in cold storage for maximum security.",
         [["Tier", "Security", "Accessibility", "Typical Allocation"],
          ["Cold Storage", "Air-gapped HSM, no network", "Hours (manual process)", "80% of total assets"],
          ["Warm Storage", "Network-connected HSM", "Minutes (automated approval)", "15% of total assets"],
          ["Hot Storage", "API-accessible, rate-limited", "Seconds (instant)", "5% of total assets"]], "steel"),
        ("10. VAULT ACCESS CONTROL",
         "Access to vault operations is controlled through a layered security model with RBAC, "
         "IP whitelisting, biometric authentication, and time-based access windows.",
         [["Access Control", "Method", "Scope"],
          ["RBAC", "Role-based access per vault and operation type", "All operations"],
          ["IP Whitelisting", "Restrict API access to known IP ranges", "API access"],
          ["Biometric", "Biometric authentication for high-value operations", "Withdrawals, escrow"],
          ["Time Windows", "Operations restricted to business hours for some tiers", "Policy-based"],
          ["Rate Limiting", "Maximum operations per time window", "API and manual"],
          ["Anomaly Detection", "Sentinel-powered unusual access pattern detection", "All access"]], "table"),
        ("11. BACKUP &amp; DISASTER RECOVERY",
         "KoreVault maintains geographically distributed encrypted backup shards with M-of-N recovery "
         "thresholds. No single location holds sufficient data to reconstruct vault keys.",
         [["DR Feature", "Specification", "RPO/RTO"],
          ["Key Backup", "Shamir Secret Sharing with geographic distribution", "RPO: 0, RTO: 4 hours"],
          ["Ledger Backup", "Continuous replication to secondary site", "RPO: 0 seconds"],
          ["Configuration Backup", "Versioned config backup with encryption", "RPO: 0, RTO: 1 hour"],
          ["DR Testing", "Quarterly DR drill with full key recovery test", "Tested quarterly"],
          ["Geographic Distribution", "Backup shards in 3+ geographic regions", "No single point of failure"],
          ["Recovery Process", "Documented, tested, and audited recovery procedures", "Board-approved"]], "steel"),
        ("12. INTEGRATION WITH KORENET",
         "KoreVault provides custody services to all KoreNet services requiring secure asset storage.",
         [["Service", "Vault Usage", "Integration Type"],
          ["KoreSafe", "Hot wallet backing for 161+ validator wallets", "Direct API"],
          ["KoreSettlement", "Escrow funding for KESF settlement flows", "Event-driven"],
          ["KoreTreasury", "Master vault for treasury reserve management", "Treasury Pull API"],
          ["KoreBridge", "Bridge liquidity pool custody", "Bridge integration"],
          ["KoreOne", "Card spending reserve custody", "Card funding API"],
          ["Bond Portal", "Bond custody and safekeeping", "Custody API"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "KoreVault exposes secure APIs for vault operations, escrow management, and reporting.",
         [["Endpoint", "Method", "Description"],
          ["/api/vault/deposit", "POST", "Initiate asset deposit to vault"],
          ["/api/vault/withdraw", "POST", "Request withdrawal (requires multi-sig)"],
          ["/api/vault/balance/{account}", "GET", "Get vault account balance"],
          ["/api/vault/escrow/create", "POST", "Create new escrow"],
          ["/api/vault/escrow/{id}/release", "POST", "Release escrow with signatures"],
          ["/api/vault/reserves/proof", "GET", "Generate proof of reserves report"],
          ["/api/vault/keys/rotate", "POST", "Initiate key rotation (admin only)"],
          ["/api/vault/health", "GET", "Vault system health check"]], "steel"),
        ("14. COMPLIANCE &amp; AUDIT",
         "KoreVault maintains SOC 2 Type II compliance with continuous audit capabilities and "
         "regulatory examination support.",
         [["Compliance", "Standard", "Status"],
          ["SOC 2 Type II", "Trust services criteria", "Certified"],
          ["ISAE 3402", "International assurance standard", "Certified"],
          ["FIPS 140-2", "HSM security certification", "Level 3 certified"],
          ["PCI-DSS", "Payment card data security", "Level 1 compliant"],
          ["Proof of Reserves", "Cryptographic reserve attestation", "Real-time available"],
          ["Custody Rules", "CASS, FSCA, SEC custody requirements", "Multi-jurisdiction"]], "table"),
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
        ts = create_steel_table_style() if style_type == "steel" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    # Section 15
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreVault delivers institutional-grade digital asset custody with HSM-protected keys, "
            "multi-signature operations, and tiered storage. As the secure foundation of the KoreNet "
            "ecosystem, KoreVault ensures that every asset under management is protected, auditable, "
            "and accessible within strict operational and governance parameters.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "MPC (Multi-Party Computation) key management"],
        ["Phase 2", "Q2 2026", "Quantum-resistant key generation and storage"],
        ["Phase 3", "Q3 2026", "Decentralized vault network with geographic consensus"],
        ["Phase 4", "Q4 2026", "AI-powered threat detection for vault access patterns"],
        ["Phase 5", "Q1 2027", "Self-sovereign vault with user-controlled key shards"],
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
    generate_korevault_whitepaper()
