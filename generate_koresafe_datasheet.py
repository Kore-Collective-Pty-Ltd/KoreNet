#!/usr/bin/env python3
"""
Generate Kore Branded KoreSafe Data Sheet PDF
===============================================
Creates a concise, professional KoreSafe data sheet
with key specifications, features, and deployment details.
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
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

TIMESTAMP = datetime.now(timezone.utc)
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
KORE_LIGHT_BLUE = colors.HexColor('#2c5282')
KORE_GOLD = colors.HexColor('#d69e2e')
KORE_GRAY = colors.HexColor('#4a5568')
KORE_CRIMSON = colors.HexColor('#9b1c31')
KORE_STEEL = colors.HexColor('#374151')


def get_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=28,
        textColor=KORE_NAVY,
        spaceAfter=20,
        spaceBefore=30,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='KoreSubtitle',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=KORE_LIGHT_BLUE,
        spaceAfter=15,
        spaceBefore=10,
        alignment=TA_CENTER,
        fontName='Helvetica-Oblique',
    ))

    styles.add(ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=KORE_NAVY,
        spaceAfter=10,
        spaceBefore=16,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='SubSectionHeader',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=KORE_BLUE,
        spaceAfter=6,
        spaceBefore=12,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        spaceAfter=8,
        spaceBefore=4,
        alignment=TA_JUSTIFY,
        leading=14,
    ))

    styles.add(ParagraphStyle(
        name='BulletText',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.black,
        spaceAfter=4,
        leftIndent=20,
        leading=13,
    ))

    styles.add(ParagraphStyle(
        name='KoreFooter',
        parent=styles['Normal'],
        fontSize=8,
        textColor=KORE_GRAY,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='Quote',
        parent=styles['Normal'],
        fontSize=11,
        textColor=KORE_GRAY,
        fontName='Helvetica-Oblique',
        leftIndent=30,
        rightIndent=30,
        spaceAfter=15,
        spaceBefore=15,
    ))

    styles.add(ParagraphStyle(
        name='SpecLabel',
        parent=styles['Normal'],
        fontSize=9,
        textColor=KORE_NAVY,
        fontName='Helvetica-Bold',
    ))

    return styles


def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_NAVY),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 7),
        ('TOPPADDING', (0, 0), (-1, 0), 7),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 5),
    ])


def create_spec_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), KORE_STEEL),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('BACKGROUND', (1, 0), (-1, -1), colors.HexColor('#f3f4f6')),
        ('TEXTCOLOR', (1, 0), (-1, -1), colors.black),
        ('FONTNAME', (1, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9ca3af')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ])


def create_crimson_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_CRIMSON),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 7),
        ('TOPPADDING', (0, 0), (-1, 0), 7),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fff5f5')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#feb2b2')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 5),
    ])


def generate_koresafe_datasheet():
    filename = str(OUTPUT_DIR / f"KORE_KORESAFE_DATASHEET_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=0.6*inch,
        bottomMargin=0.6*inch,
        leftMargin=0.6*inch,
        rightMargin=0.6*inch
    )
    styles = get_styles()
    story = []

    # ==================== HEADER ====================
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("KoreSafe Data Sheet", styles['KoreSubtitle']))
    story.append(Paragraph("Quantum-Protected Security Module | Version 77.7.7", styles['KoreFooter']))
    story.append(Spacer(1, 0.3*inch))

    # ==================== PRODUCT OVERVIEW ====================
    story.append(Paragraph("PRODUCT OVERVIEW", styles['SectionHeader']))

    story.append(Paragraph(
        "KoreSafe is the quantum-protected security module for the KoreNet financial "
        "infrastructure. It provides military-grade cryptographic key management, "
        "multi-network wallet orchestration across 8 blockchain networks (161+ wallets), "
        "and quantum-resistant encryption using NIST PQC standards (CRYSTALS-Kyber and "
        "CRYSTALS-Dilithium at Level 5).",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        '"Zero-trust. Quantum-resistant. Always auditable."',
        styles['Quote']
    ))

    # ==================== GENERAL SPECIFICATIONS ====================
    story.append(Paragraph("GENERAL SPECIFICATIONS", styles['SectionHeader']))

    gen_spec_data = [
        ["Product Name", "KoreSafe"],
        ["Version", "77.7.7"],
        ["Category", "Quantum-Protected Security Module"],
        ["Vendor", "Kore Collective (Pty) Ltd (Reg: 2020/118214/07)"],
        ["Production Endpoint", "https://koresafe.korenet.cloud"],
        ["API Ports", "8080 (HTTP REST), 50051 (gRPC)"],
        ["Deployment", "Kubernetes (3 replicas, HA)"],
        ["Container Image", "korenetsacr.azurecr.io/koresafe:77.7.7"],
        ["Operating Mode", "PRODUCTION"],
    ]

    gen_spec_table = Table(gen_spec_data, colWidths=[2*inch, 4.2*inch])
    gen_spec_table.setStyle(create_spec_table_style())
    story.append(gen_spec_table)

    # ==================== CRYPTOGRAPHY SPECIFICATIONS ====================
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("CRYPTOGRAPHY SPECIFICATIONS", styles['SectionHeader']))

    crypto_spec_data = [
        ["Encryption (Asymmetric)", "CRYSTALS-Kyber (NIST PQC Level 5)"],
        ["Digital Signatures", "CRYSTALS-Dilithium (NIST PQC Level 5)"],
        ["Encryption (Symmetric)", "AES-256-GCM"],
        ["Hash Function", "SHA3-512 (quantum-safe)"],
        ["API Authentication", "HMAC-SHA256 (LICK protocol)"],
        ["Hybrid Mode", "Dual signatures: Dilithium + ECDSA (classical fallback)"],
        ["Key Encapsulation", "Kyber-1024 (256-bit security)"],
        ["Signature Size", "Dilithium-5 (4,627 bytes)"],
    ]

    crypto_spec_table = Table(crypto_spec_data, colWidths=[2*inch, 4.2*inch])
    crypto_spec_table.setStyle(create_spec_table_style())
    story.append(crypto_spec_table)

    # ==================== WALLET & NETWORK SPECS ====================
    story.append(PageBreak())
    story.append(Paragraph("WALLET &amp; NETWORK SPECIFICATIONS", styles['SectionHeader']))

    network_data = [
        ["Network", "Wallets", "Vale", "OVEX", "Wise", "OKX"],
        ["KoreChain", "77", "Yes", "Yes", "Yes", "Yes"],
        ["Ethereum", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Bitcoin", "12", "Yes", "Yes", "Yes", "Yes"],
        ["BSC (BNB Chain)", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Tron", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Polygon", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Avalanche", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Arbitrum", "12", "Yes", "Yes", "Yes", "Yes"],
        ["TOTAL", "161+", "-", "-", "-", "-"],
    ]

    network_table = Table(network_data, colWidths=[1.3*inch, 0.8*inch, 0.8*inch, 0.8*inch, 0.8*inch, 0.8*inch])
    network_table.setStyle(create_table_style())
    story.append(network_table)

    # ==================== HSM & KEY MANAGEMENT ====================
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("HSM &amp; KEY MANAGEMENT", styles['SectionHeader']))

    hsm_spec_data = [
        ["Primary HSM", "Azure Key Vault (FIPS 140-3 Level 3)"],
        ["Secondary HSM", "HashiCorp Vault (SOC 2 Type II)"],
        ["Disaster Recovery HSM", "AWS KMS (FIPS 140-2 Level 3)"],
        ["Key Rotation Interval", "24 hours (automatic, zero-downtime)"],
        ["Multi-Signature Threshold", "3-of-N minimum (5-of-7 for critical ops)"],
        ["Key Hierarchy", "5 levels: Master > Domain > Wallet > Session > Transit"],
        ["Key Destruction", "Cryptographic proof of destruction generated"],
        ["Vault Pairing", "3 wallets per vault (automatic on vault creation)"],
        ["Key Storage Reference", "koreconfigsa/secrets/KORESAFE-WALLET-{i}-{vaultId}"],
    ]

    hsm_spec_table = Table(hsm_spec_data, colWidths=[2*inch, 4.2*inch])
    hsm_spec_table.setStyle(create_spec_table_style())
    story.append(hsm_spec_table)

    # ==================== SECURITY FEATURES ====================
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("SECURITY FEATURES", styles['SectionHeader']))

    security_data = [
        ["Feature", "Specification"],
        ["Authentication", "LICK protocol (HMAC-SHA256) with 8 security variants"],
        ["Zero-Trust Model", "Every request authenticated, no implicit trust"],
        ["Multi-Sig Enforcement", "Configurable per operation (3-of-5 to 5-of-7)"],
        ["Emergency Freeze", "5-of-7 multi-sig governance action"],
        ["Real-Time Monitoring", "Sentinel integration with 6-tier escalation framework"],
        ["Quantum Resistance", "NIST PQC Level 5 (CRYSTALS-Kyber + Dilithium)"],
        ["Audit Retention", "2,555 days (7 years) immutable trail"],
        ["Bridge Security", "Atomic execution, rate limiting, multi-sig per transfer"],
    ]

    security_table = Table(security_data, colWidths=[2*inch, 4.2*inch])
    security_table.setStyle(create_crimson_table_style())
    story.append(security_table)

    # ==================== BRIDGE INFRASTRUCTURE ====================
    story.append(PageBreak())
    story.append(Paragraph("BRIDGE INFRASTRUCTURE", styles['SectionHeader']))

    bridge_data = [
        ["Bridge", "Type", "Source", "Destination"],
        ["OVEX-Vale", "Exchange Liquidity", "OVEX (crypto)", "Vale Network"],
        ["Wise-OVEX-Vale", "Fiat-Crypto Exchange", "Wise (fiat)", "OVEX > Vale"],
        ["Wise-OKX-Vale", "Fiat-Crypto Exchange", "Wise (fiat)", "OKX > Vale"],
        ["OKX-OVEX-Vale", "Exchange-to-Exchange", "OKX (crypto)", "OVEX > Vale"],
    ]

    bridge_table = Table(bridge_data, colWidths=[1.3*inch, 1.5*inch, 1.5*inch, 1.9*inch])
    bridge_table.setStyle(create_table_style())
    story.append(bridge_table)

    # ==================== VALE NETWORK INTEGRATIONS ====================
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("VALE NETWORK BANKING INTEGRATIONS", styles['SectionHeader']))

    vale_data = [
        ["Institution", "Type", "Status"],
        ["Citibank", "Institutional Banking", "Production"],
        ["Capitec", "Retail Banking (South Africa)", "Production"],
        ["JPMorgan", "Institutional Banking", "Production"],
        ["Bank of China", "Institutional Banking + Payout", "Production"],
    ]

    vale_table = Table(vale_data, colWidths=[2*inch, 2*inch, 2.2*inch])
    vale_table.setStyle(create_table_style())
    story.append(vale_table)

    # ==================== PERFORMANCE SPECIFICATIONS ====================
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("PERFORMANCE SPECIFICATIONS (SUPERSONIC)", styles['SectionHeader']))

    perf_spec_data = [
        ["Parallel Processing", "Enabled (multi-threaded signing and verification)"],
        ["Batch Size", "1,000 operations per batch"],
        ["Caching", "Enabled (public key and address cache)"],
        ["Compression", "Enabled (reduced I/O for large documents)"],
        ["Async Bridge", "Enabled (non-blocking bridge transfers)"],
        ["Bridge Batch Size", "500 transactions per batch"],
    ]

    perf_spec_table = Table(perf_spec_data, colWidths=[2*inch, 4.2*inch])
    perf_spec_table.setStyle(create_spec_table_style())
    story.append(perf_spec_table)

    # ==================== COMPUTE REQUIREMENTS ====================
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("COMPUTE REQUIREMENTS", styles['SectionHeader']))

    compute_data = [
        ["Resource", "Request", "Limit"],
        ["CPU (KoreSafe)", "2 cores", "8 cores"],
        ["Memory (KoreSafe)", "4 Gi", "16 Gi"],
        ["CPU (Vale Network)", "2 cores", "8 cores"],
        ["Memory (Vale Network)", "4 Gi", "16 Gi"],
        ["CPU (Bridge Services)", "1 core", "4 cores"],
        ["Memory (Bridge Services)", "2 Gi", "8 Gi"],
        ["Replicas (all services)", "3 (high availability)", "-"],
        ["Kubernetes Namespace", "koresafe-wallets", "-"],
    ]

    compute_table = Table(compute_data, colWidths=[2*inch, 2.1*inch, 2.1*inch])
    compute_table.setStyle(create_table_style())
    story.append(compute_table)

    # ==================== COMPLIANCE ====================
    story.append(PageBreak())
    story.append(Paragraph("COMPLIANCE &amp; CERTIFICATIONS", styles['SectionHeader']))

    compliance_data = [
        ["Standard", "Status"],
        ["FIPS 140-3 Level 3", "Certified (via Azure Key Vault HSM)"],
        ["SOC 2 Type II", "Compliant"],
        ["PCI-DSS v4.0", "Compliant (card key management)"],
        ["NIST PQC (FIPS 203/204)", "Level 5 (production deployed)"],
        ["GDPR", "Compliant (crypto-shredding capable)"],
        ["Basel III", "Integrated (RWA calculations)"],
        ["FATF Travel Rule", "Built-in compliance"],
        ["ISO 27001", "Aligned"],
    ]

    compliance_table = Table(compliance_data, colWidths=[2.5*inch, 3.7*inch])
    compliance_table.setStyle(create_crimson_table_style())
    story.append(compliance_table)

    # ==================== API ENDPOINTS ====================
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("API ENDPOINTS", styles['SectionHeader']))

    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/koresafe/decrypt", "POST", "Quantum-protected transaction decryption"],
        ["/api/koresafe/process", "POST", "File processing with KoreSafe encryption"],
        ["/api/koresafe/status", "GET", "System health and operational status"],
        ["/api/koresafe/wallets", "GET", "List all managed wallets"],
        ["/api/koresafe/wallets/{id}", "GET", "Wallet details by ID"],
        ["/api/koresafe/wallets/create", "POST", "Create wallet (requires multi-sig)"],
        ["/api/koresafe/keys/rotate", "POST", "Trigger manual key rotation"],
        ["/api/koresafe/keys/status", "GET", "Key lifecycle status"],
        ["/api/koresafe/bridge/transfer", "POST", "Initiate bridge transfer"],
        ["/api/koresafe/bridge/status/{id}", "GET", "Bridge transfer status"],
        ["/api/koresafe/audit/trail", "GET", "Query audit trail"],
    ]

    api_table = Table(api_data, colWidths=[2.2*inch, 0.7*inch, 3.3*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # ==================== CONTACT & FOOTER ====================
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("=" * 70, styles['KoreFooter']))
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("https://koresafe.korenet.cloud", styles['KoreFooter']))
    story.append(Paragraph(f"Data Sheet Version 77.7.7 | {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    doc.build(story)
    print(f"KoreSafe data sheet generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_koresafe_datasheet()
