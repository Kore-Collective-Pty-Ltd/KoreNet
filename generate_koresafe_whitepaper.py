#!/usr/bin/env python3
"""
Generate Kore Branded KoreSafe Whitepaper PDF
===============================================
Creates a comprehensive KoreSafe - Quantum-Protected
Security Module whitepaper with Kore Collective branding.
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
    ListFlowable, ListItem
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

TIMESTAMP = datetime.now(timezone.utc)
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
KORE_LIGHT_BLUE = colors.HexColor('#2c5282')
KORE_GOLD = colors.HexColor('#d69e2e')
KORE_GRAY = colors.HexColor('#4a5568')
KORE_GREEN = colors.HexColor('#276749')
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
        fontSize=16,
        textColor=KORE_NAVY,
        spaceAfter=12,
        spaceBefore=20,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='SubSectionHeader',
        parent=styles['Heading3'],
        fontSize=13,
        textColor=KORE_BLUE,
        spaceAfter=8,
        spaceBefore=15,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.black,
        spaceAfter=10,
        spaceBefore=5,
        alignment=TA_JUSTIFY,
        leading=16,
    ))

    styles.add(ParagraphStyle(
        name='BulletText',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        spaceAfter=5,
        leftIndent=20,
        leading=14,
    ))

    styles.add(ParagraphStyle(
        name='KoreFooter',
        parent=styles['Normal'],
        fontSize=8,
        textColor=KORE_GRAY,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='CodeBlock',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=9,
        textColor=KORE_NAVY,
        backColor=colors.HexColor('#f7fafc'),
        spaceAfter=10,
        spaceBefore=10,
        leftIndent=10,
        rightIndent=10,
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

    return styles


def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_NAVY),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_crimson_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_CRIMSON),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fff5f5')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#feb2b2')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_steel_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_STEEL),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f3f4f6')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9ca3af')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_koresafe_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KORESAFE_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=0.75*inch,
        bottomMargin=0.75*inch,
        leftMargin=0.75*inch,
        rightMargin=0.75*inch
    )
    styles = get_styles()
    story = []

    # ==================== COVER PAGE ====================
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreSafe", styles['KoreTitle']))
    story.append(Paragraph("Quantum-Protected Security Module", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("MILITARY-GRADE WALLET SECURITY &amp; CRYPTOGRAPHIC KEY MANAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 10.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    # ==================== TABLE OF CONTENTS ====================
    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))

    toc_items = [
        ("1. Executive Summary", "3"),
        ("2. The Challenge: Securing Digital Assets at Scale", "5"),
        ("3. The KoreSafe Architecture", "7"),
        ("4. Quantum-Resistant Cryptography", "9"),
        ("5. Multi-Network Wallet Management", "11"),
        ("6. Multi-Signature &amp; Threshold Security", "13"),
        ("7. Hardware Security Module (HSM) Integration", "15"),
        ("8. KoreSafe Decryption &amp; File Processing", "17"),
        ("9. Bridge Infrastructure (OVEX, Wise, OKX)", "19"),
        ("10. Vale Network Integration", "21"),
        ("11. Key Rotation &amp; Lifecycle Management", "23"),
        ("12. Audit Trail &amp; Compliance", "25"),
        ("13. Supersonic Performance Layer", "27"),
        ("14. API Reference", "29"),
        ("15. Conclusion", "31"),
    ]

    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])

    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    # ==================== SECTION 1: EXECUTIVE SUMMARY ====================
    story.append(PageBreak())
    story.append(Paragraph("1. EXECUTIVE SUMMARY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe is the quantum-protected security module at the heart of the KoreNet "
        "financial infrastructure. It provides military-grade cryptographic key management, "
        "multi-network wallet orchestration, and quantum-resistant encryption for all digital "
        "assets, transactions, and sensitive data flowing through the KoreNet ecosystem.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "Operating in production at version 10.7.7, KoreSafe manages 161+ wallets across "
        "8 blockchain networks (KoreChain, Ethereum, Bitcoin, BSC, Tron, Polygon, Avalanche, "
        "Arbitrum), secures every vault-to-vault transfer with quantum-resistant signatures, "
        "and provides real-time decryption services for financial document processing. KoreSafe "
        "is integrated with Azure Key Vault, HashiCorp Vault, and AWS KMS for HSM-backed key "
        "storage at FIPS 140-3 Level 3 compliance.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        '"Zero-trust. Quantum-resistant. Always auditable."',
        styles['Quote']
    ))

    story.append(Paragraph("Key Figures", styles['SubSectionHeader']))

    figures_data = [
        ["Metric", "Value"],
        ["Version", "10.7.7"],
        ["Managed Wallets", "161+ across 8 blockchain networks"],
        ["Encryption Algorithm", "CRYSTALS-Kyber (NIST PQC Standard)"],
        ["Signature Algorithm", "CRYSTALS-Dilithium (NIST PQC Standard)"],
        ["Multi-Signature Threshold", "3-of-N minimum for all operations"],
        ["Key Rotation Interval", "24 hours (automatic)"],
        ["HSM Backends", "Azure Key Vault, HashiCorp Vault, AWS KMS"],
        ["Bridge Integrations", "OVEX, Wise, OKX (with Vale network)"],
        ["Compliance", "FIPS 140-3 Level 3, SOC 2 Type II"],
        ["Endpoint", "https://koresafe.korenet.cloud"],
    ]

    figures_table = Table(figures_data, colWidths=[2*inch, 4*inch])
    figures_table.setStyle(create_table_style())
    story.append(figures_table)

    # ==================== SECTION 2: THE CHALLENGE ====================
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: SECURING DIGITAL ASSETS AT SCALE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The financial industry faces an unprecedented security challenge. With quantum "
        "computing advancing rapidly, traditional cryptographic algorithms (RSA-2048, "
        "ECDSA, AES-256) face obsolescence within the next decade. Simultaneously, "
        "institutional digital asset custody demands zero-tolerance security across "
        "multiple blockchain networks, each with distinct cryptographic requirements.",
        styles['KoreBody']
    ))

    challenges = [
        "Quantum Threat: Shor's algorithm on a sufficiently large quantum computer can "
        "break RSA and ECDSA, compromising every wallet and signature in existence",
        "Multi-Chain Complexity: Each blockchain network (Bitcoin, Ethereum, Tron, etc.) "
        "uses different key formats, signing algorithms, and address derivation\u2014requiring "
        "unified management across disparate systems",
        "Key Lifecycle: Institutional custody requires automated key rotation, secure "
        "generation, HSM-backed storage, and cryptographic proof of key destruction",
        "Regulatory Compliance: FIPS 140-3, SOC 2, PCI-DSS, and emerging quantum-readiness "
        "regulations demand auditable, HSM-backed key management",
        "Operational Risk: A single compromised key can result in catastrophic loss. "
        "Multi-signature enforcement, threshold cryptography, and real-time monitoring "
        "are essential safeguards",
        "Bridge Security: Cross-chain bridges are the most attacked vector in DeFi, with "
        "over $2.5 billion lost to bridge exploits in 2022-2024 alone",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("2.1 Industry Loss Statistics", styles['SubSectionHeader']))

    loss_data = [
        ["Year", "Attack Vector", "Total Losses", "Root Cause"],
        ["2022", "Bridge exploits", "$2.0 Billion", "Key management, signature bypass"],
        ["2023", "Exchange hacks", "$1.7 Billion", "Hot wallet compromise, insider threat"],
        ["2024", "Smart contract", "$1.3 Billion", "Reentrancy, oracle manipulation"],
        ["2025", "Quantum threat prep", "N/A (projected)", "Pre-emptive migration required"],
    ]

    loss_table = Table(loss_data, colWidths=[0.8*inch, 1.5*inch, 1.5*inch, 2.2*inch])
    loss_table.setStyle(create_crimson_table_style())
    story.append(loss_table)

    # ==================== SECTION 3: ARCHITECTURE ====================
    story.append(PageBreak())
    story.append(Paragraph("3. THE KORESAFE ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe operates as a dedicated Kubernetes deployment (3 replicas, 8 CPU / 16 GB "
        "memory per pod) within the koresafe-wallets namespace. The architecture separates "
        "concerns into five distinct layers: cryptographic core, wallet management, bridge "
        "orchestration, audit/compliance, and API gateway.",
        styles['KoreBody']
    ))

    arch_data = [
        ["Layer", "Components", "Responsibility"],
        ["Cryptographic Core", "CRYSTALS-Kyber, CRYSTALS-Dilithium, HSM drivers", "Key generation, encryption, signing, verification"],
        ["Wallet Management", "Multi-network wallet engine (8 chains)", "Address derivation, balance tracking, UTXO/account management"],
        ["Bridge Orchestration", "OVEX, Wise, OKX, Vale bridge services", "Cross-chain transfers, liquidity routing, atomic swaps"],
        ["Audit & Compliance", "Immutable event log, FIPS attestation", "2,555-day audit trail, compliance reporting, key lifecycle"],
        ["API Gateway", "REST + gRPC (ports 8080 / 50051)", "Authentication, rate limiting, request routing"],
        ["Supersonic Layer", "Parallel processing, caching, compression", "High-throughput batch operations (1,000 tx/batch)"],
    ]

    arch_table = Table(arch_data, colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    arch_table.setStyle(create_table_style())
    story.append(arch_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("3.1 Deployment Configuration", styles['SubSectionHeader']))

    deploy_data = [
        ["Parameter", "Value"],
        ["Namespace", "koresafe-wallets"],
        ["Replicas", "3 (high availability)"],
        ["Image", "korenetsacr.azurecr.io/koresafe:10.7.7"],
        ["CPU Request / Limit", "2 CPU / 8 CPU"],
        ["Memory Request / Limit", "4 Gi / 16 Gi"],
        ["Ports", "8080 (HTTP), 50051 (gRPC)"],
        ["Mode", "PRODUCTION"],
        ["Quantum Security", "Enabled"],
        ["Supersonic", "Enabled (parallel, cache, compression)"],
    ]

    deploy_table = Table(deploy_data, colWidths=[2.5*inch, 3.5*inch])
    deploy_table.setStyle(create_steel_table_style())
    story.append(deploy_table)

    # ==================== SECTION 4: QUANTUM CRYPTO ====================
    story.append(PageBreak())
    story.append(Paragraph("4. QUANTUM-RESISTANT CRYPTOGRAPHY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe implements NIST Post-Quantum Cryptography (PQC) standards as its primary "
        "cryptographic primitives. All key generation, encryption, and digital signatures "
        "use lattice-based algorithms that are resistant to both classical and quantum attacks.",
        styles['KoreBody']
    ))

    crypto_data = [
        ["Algorithm", "Type", "NIST Level", "Use Case"],
        ["CRYSTALS-Kyber", "Key Encapsulation (KEM)", "Level 5", "Key exchange, wallet encryption, session keys"],
        ["CRYSTALS-Dilithium", "Digital Signature", "Level 5", "Transaction signing, attestation, multi-sig"],
        ["AES-256-GCM", "Symmetric Encryption", "N/A (classical)", "Data-at-rest encryption, file processing"],
        ["SHA3-512", "Hash Function", "N/A (quantum-safe)", "Address derivation, integrity verification"],
        ["HMAC-SHA256", "Message Authentication", "N/A", "LICK protocol signatures, API authentication"],
    ]

    crypto_table = Table(crypto_data, colWidths=[1.5*inch, 1.3*inch, 1*inch, 2.2*inch])
    crypto_table.setStyle(create_crimson_table_style())
    story.append(crypto_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("4.1 Post-Quantum Migration Strategy", styles['SubSectionHeader']))

    story.append(Paragraph(
        "KoreSafe implements a hybrid cryptographic approach during the transition period. "
        "All signatures are dual-signed with both classical (ECDSA/Ed25519) and post-quantum "
        "(Dilithium) algorithms. This ensures backward compatibility with existing blockchain "
        "networks while providing quantum resistance for the KoreSafe internal trust chain.",
        styles['KoreBody']
    ))

    migration_items = [
        "Phase 1 (Current): Hybrid mode\u2014classical + PQC dual signatures on all internal operations",
        "Phase 2 (2026): PQC-primary mode\u2014post-quantum signatures as primary, classical as fallback",
        "Phase 3 (2027): PQC-only mode\u2014full transition to post-quantum primitives",
        "Phase 4 (2028): Quantum key distribution (QKD) integration for inter-node communication",
    ]
    for m in migration_items:
        story.append(Paragraph(f"\u2022 {m}", styles['BulletText']))

    # ==================== SECTION 5: MULTI-NETWORK WALLETS ====================
    story.append(PageBreak())
    story.append(Paragraph("5. MULTI-NETWORK WALLET MANAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe manages 161+ wallets across 8 blockchain networks. Each network has a "
        "configurable wallet count, with KoreChain holding the largest allocation (77 wallets) "
        "as the primary settlement network. Every wallet is paired to a KoreNet vault via "
        "KoreID, with keys stored in HSM-backed vaults and automated rotation every 24 hours.",
        styles['KoreBody']
    ))

    wallet_data = [
        ["Network", "Wallet Count", "Vale Integration", "OVEX Bridge", "Wise Bridge", "OKX Bridge"],
        ["KoreChain", "77", "Yes", "Yes", "Yes", "Yes"],
        ["Ethereum", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Bitcoin", "12", "Yes", "Yes", "Yes", "Yes"],
        ["BSC", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Tron", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Polygon", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Avalanche", "12", "Yes", "Yes", "Yes", "Yes"],
        ["Arbitrum", "12", "Yes", "Yes", "Yes", "Yes"],
    ]

    wallet_table = Table(wallet_data, colWidths=[1*inch, 0.8*inch, 0.9*inch, 0.9*inch, 0.9*inch, 0.9*inch])
    wallet_table.setStyle(create_table_style())
    story.append(wallet_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("5.1 Wallet Pairing Model", styles['SubSectionHeader']))

    story.append(Paragraph(
        "Each KoreSafe wallet is paired to a KoreNet vault through a cryptographic binding. "
        "When a vault is created (e.g., CreateDeutscheBankUSDTVault), KoreSafe generates "
        "three wallets per vault with the naming convention KORESAFE-{vaultId}-W{1..3}. "
        "Private keys are stored exclusively in Azure Key Vault under the reference "
        "koreconfigsa/secrets/KORESAFE-WALLET-{i}-{vaultId}.",
        styles['KoreBody']
    ))

    pairing_data = [
        ["Property", "Description"],
        ["WalletId", "KORESAFE-{vaultId}-W{1..3}"],
        ["WalletName", "KoreSafe Wallet {1..3}"],
        ["Address", "Network-specific derived address"],
        ["PrivateKey", "HSM-stored, never exposed in plaintext"],
        ["KeyVaultReference", "koreconfigsa/secrets/KORESAFE-WALLET-{i}-{vaultId}"],
        ["Network", "Target blockchain network"],
        ["PairedVaultId", "KoreID of the parent vault"],
        ["CreatedAt", "UTC timestamp of wallet generation"],
    ]

    pairing_table = Table(pairing_data, colWidths=[1.5*inch, 4.5*inch])
    pairing_table.setStyle(create_steel_table_style())
    story.append(pairing_table)

    # ==================== SECTION 6: MULTI-SIG ====================
    story.append(PageBreak())
    story.append(Paragraph("6. MULTI-SIGNATURE &amp; THRESHOLD SECURITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe enforces a minimum 3-of-N multi-signature threshold for all wallet "
        "operations. No single key holder can authorize a transaction, transfer, or key "
        "rotation. The multi-signature engine supports configurable thresholds per "
        "operation type, with higher thresholds for critical operations.",
        styles['KoreBody']
    ))

    multisig_data = [
        ["Operation", "Minimum Threshold", "Authorized Signers"],
        ["Standard Transfer", "3-of-5", "Vault owner + 2 KoreSafe validators"],
        ["High-Value Transfer (>$100M)", "5-of-7", "Vault owner + 4 validators + compliance officer"],
        ["Crypto Withdrawal (>10 BTC)", "4-of-5", "Vault owner + 3 validators + treasury"],
        ["Key Rotation", "3-of-5", "2 KoreSafe validators + HSM attestation"],
        ["Vault Dissolution", "5-of-7", "Full quorum required + compliance"],
        ["Emergency Freeze", "5-of-7", "Multi-sig governance action"],
        ["Bridge Transfer", "3-of-5", "Source validator + dest validator + KoreSafe"],
    ]

    multisig_table = Table(multisig_data, colWidths=[1.5*inch, 1.2*inch, 3.3*inch])
    multisig_table.setStyle(create_crimson_table_style())
    story.append(multisig_table)

    # ==================== SECTION 7: HSM ====================
    story.append(PageBreak())
    story.append(Paragraph("7. HARDWARE SECURITY MODULE (HSM) INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe integrates with three HSM backends for defense-in-depth key storage. "
        "All private keys are generated inside the HSM boundary and never leave in plaintext. "
        "Signing operations are performed within the HSM, with only the resulting signature "
        "returned to the application layer.",
        styles['KoreBody']
    ))

    hsm_data = [
        ["HSM Backend", "Compliance", "Key Types", "Use Case"],
        ["Azure Key Vault", "FIPS 140-3 Level 3", "RSA, EC, AES, PQC (preview)", "Primary key storage, wallet keys, LICK secrets"],
        ["HashiCorp Vault", "SOC 2 Type II", "AES, Transit, PKI", "Dynamic secrets, transit encryption, certificate management"],
        ["AWS KMS", "FIPS 140-2 Level 3", "RSA, EC, AES", "Disaster recovery, cross-cloud redundancy"],
    ]

    hsm_table = Table(hsm_data, colWidths=[1.3*inch, 1.2*inch, 1.5*inch, 2*inch])
    hsm_table.setStyle(create_steel_table_style())
    story.append(hsm_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("7.1 Key Storage Hierarchy", styles['SubSectionHeader']))

    hierarchy_items = [
        "Master Key (Level 0): HSM root key\u2014never exported, used to wrap all sub-keys",
        "Domain Keys (Level 1): Per-network master keys (one per blockchain network)",
        "Wallet Keys (Level 2): Individual wallet signing keys, derived from domain keys",
        "Session Keys (Level 3): Ephemeral keys for API sessions, rotated per request",
        "Transit Keys (Level 4): Used for inter-service encryption via HashiCorp Transit",
    ]
    for h in hierarchy_items:
        story.append(Paragraph(f"\u2022 {h}", styles['BulletText']))

    # ==================== SECTION 8: DECRYPTION & FILE PROCESSING ====================
    story.append(PageBreak())
    story.append(Paragraph("8. KORESAFE DECRYPTION &amp; FILE PROCESSING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe provides quantum-protected file processing and financial document "
        "decryption via its dedicated API. The CryptoHostService integrates with KoreSafe "
        "for all encrypted document handling, including SWIFT MT103 messages, payment "
        "confirmations, and KIP pack artifacts.",
        styles['KoreBody']
    ))

    story.append(Paragraph("8.1 Decryption Workflow", styles['SubSectionHeader']))

    decrypt_data = [
        ["Stage", "Action", "Component"],
        ["1. Ingest", "Encrypted file received via API", "CryptoHostService /api/files/upload"],
        ["2. RSA Decrypt", "Initial RSA decryption layer", "CryptoHostService fileProcessingService"],
        ["3. KoreSafe Decrypt", "Quantum-protected decryption via KoreSafe API", "POST /api/koresafe/decrypt"],
        ["4. Verify", "Signature verification and integrity check", "KoreSafe verification engine"],
        ["5. Process", "Financial document parsing and extraction", "CryptoHostService document parser"],
        ["6. Audit", "Immutable audit trail entry", "KoreSafe audit service"],
    ]

    decrypt_table = Table(decrypt_data, colWidths=[0.8*inch, 2.2*inch, 3*inch])
    decrypt_table.setStyle(create_table_style())
    story.append(decrypt_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("8.2 KoreSafe API Headers", styles['SubSectionHeader']))

    headers_data = [
        ["Header", "Description"],
        ["Authorization", "Bearer JWT with koresafe.access role"],
        ["x-lick-ts", "LICK protocol timestamp"],
        ["x-lick-sig", "LICK HMAC-SHA256 signature"],
        ["x-lick-variant", "LICK variant (omegaCelestial for KoreSafe)"],
        ["X-KoreSafe-Session", "Unique session ID for decryption context"],
        ["x-sentinel-trace", "Sentinel trace ID for monitoring"],
        ["idempotency-key", "Idempotency key for replay protection"],
    ]

    headers_table = Table(headers_data, colWidths=[2*inch, 4*inch])
    headers_table.setStyle(create_steel_table_style())
    story.append(headers_table)

    # ==================== SECTION 9: BRIDGE INFRASTRUCTURE ====================
    story.append(PageBreak())
    story.append(Paragraph("9. BRIDGE INFRASTRUCTURE (OVEX, WISE, OKX)", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe secures four bridge services that enable cross-chain and fiat-to-crypto "
        "transfers within the KoreNet ecosystem. Each bridge operates as a dedicated "
        "Kubernetes deployment (3 replicas) within the koresafe-wallets namespace, with "
        "Supersonic acceleration enabled for high-throughput batch processing.",
        styles['KoreBody']
    ))

    bridge_data = [
        ["Bridge", "Type", "Source", "Destination", "Networks"],
        ["OVEX-Vale", "Exchange Liquidity", "OVEX", "Vale Network", "All 8 chains"],
        ["Wise-OVEX-Vale", "Fiat-Crypto Exchange", "Wise (fiat)", "OVEX \u2192 Vale", "All 8 chains"],
        ["Wise-OKX-Vale", "Fiat-Crypto Exchange", "Wise (fiat)", "OKX \u2192 Vale", "All 8 chains"],
        ["OKX-OVEX-Vale", "Exchange-to-Exchange", "OKX", "OVEX \u2192 Vale", "All 8 chains"],
    ]

    bridge_table = Table(bridge_data, colWidths=[1.2*inch, 1.2*inch, 1*inch, 1.3*inch, 1.3*inch])
    bridge_table.setStyle(create_crimson_table_style())
    story.append(bridge_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("9.1 Bridge Security Model", styles['SubSectionHeader']))

    bridge_security = [
        "Atomic Execution: All bridge transfers are atomic\u2014either complete fully or revert entirely",
        "Multi-Sig Authorization: Every bridge transfer requires 3-of-5 multi-signature approval",
        "Rate Limiting: Configurable per-bridge rate limits to prevent flash loan attacks",
        "Supersonic Batching: Up to 500 transactions per batch with parallel processing",
        "Real-Time Monitoring: Sentinel integration for anomaly detection on all bridge traffic",
        "Fallback Routing: If a primary bridge fails, traffic is automatically routed to backup",
    ]
    for b in bridge_security:
        story.append(Paragraph(f"\u2022 {b}", styles['BulletText']))

    # ==================== SECTION 10: VALE NETWORK ====================
    story.append(PageBreak())
    story.append(Paragraph("10. VALE NETWORK INTEGRATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "The Vale Network is the liquidity and settlement layer that connects KoreSafe "
        "wallets to external financial systems. Vale operates as a dedicated service within "
        "the koresafe-wallets namespace, supporting integrations with Citibank, Capitec, "
        "JPMorgan, and Bank of China for institutional fiat settlement.",
        styles['KoreBody']
    ))

    vale_data = [
        ["Integration", "Type", "Status"],
        ["Citibank", "Institutional Banking", "Production (CITIBANK_INTEGRATION=true)"],
        ["Capitec", "Retail Banking (South Africa)", "Production (CAPITEC_INTEGRATION=true)"],
        ["JPMorgan", "Institutional Banking", "Production (JPMORGAN_INTEGRATION=true)"],
        ["Bank of China", "Institutional Banking + Payout", "Production (BOC_INTEGRATION=true, BOC_PAYOUT_ENABLED=true)"],
        ["OVEX", "Crypto Exchange", "Production (OVEX API v2)"],
        ["OKX", "Crypto Exchange", "Production (OKX API v5)"],
        ["Wise", "International Transfers", "Production (Wise API v1)"],
    ]

    vale_table = Table(vale_data, colWidths=[1.3*inch, 1.7*inch, 3*inch])
    vale_table.setStyle(create_table_style())
    story.append(vale_table)

    # ==================== SECTION 11: KEY ROTATION ====================
    story.append(PageBreak())
    story.append(Paragraph("11. KEY ROTATION &amp; LIFECYCLE MANAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe enforces automatic key rotation every 24 hours for all wallet keys. "
        "The rotation process is fully automated and zero-downtime\u2014new keys are generated "
        "and distributed before old keys are retired, ensuring continuous availability.",
        styles['KoreBody']
    ))

    rotation_data = [
        ["Stage", "Duration", "Action"],
        ["1. Generation", "< 1 second", "New key pair generated inside HSM boundary"],
        ["2. Distribution", "< 5 seconds", "New public key distributed to all validators"],
        ["3. Activation", "Instant", "New key becomes primary for signing"],
        ["4. Grace Period", "1 hour", "Old key remains valid for verification only"],
        ["5. Retirement", "Instant", "Old key marked as retired in HSM"],
        ["6. Destruction", "24 hours", "Cryptographic proof of key destruction generated"],
        ["7. Audit", "Immediate", "Full lifecycle recorded in immutable audit trail"],
    ]

    rotation_table = Table(rotation_data, colWidths=[1.2*inch, 1*inch, 3.8*inch])
    rotation_table.setStyle(create_steel_table_style())
    story.append(rotation_table)

    # ==================== SECTION 12: AUDIT & COMPLIANCE ====================
    story.append(PageBreak())
    story.append(Paragraph("12. AUDIT TRAIL &amp; COMPLIANCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Every operation in KoreSafe generates an immutable audit trail entry that is "
        "retained for 2,555 days (7 years). The audit trail captures key generation, "
        "signing operations, multi-sig approvals, bridge transfers, key rotations, and "
        "all API interactions\u2014providing complete forensic traceability.",
        styles['KoreBody']
    ))

    compliance_data = [
        ["Standard", "Requirement", "KoreSafe Implementation"],
        ["FIPS 140-3 Level 3", "HSM-backed key management", "Azure Key Vault (FIPS 140-3 L3 certified)"],
        ["SOC 2 Type II", "Continuous monitoring and auditing", "2,555-day immutable audit trail"],
        ["PCI-DSS v4.0", "Cardholder data protection", "All card keys encrypted with PQC, HSM-stored"],
        ["GDPR", "Data protection and right to erasure", "Encrypted storage with crypto-shredding capability"],
        ["Basel III", "Operational risk management", "Multi-sig + real-time monitoring + automated rotation"],
        ["NIST PQC", "Quantum-resistant cryptography", "CRYSTALS-Kyber + Dilithium at Level 5"],
    ]

    compliance_table = Table(compliance_data, colWidths=[1.3*inch, 1.7*inch, 3*inch])
    compliance_table.setStyle(create_table_style())
    story.append(compliance_table)

    # ==================== SECTION 13: SUPERSONIC ====================
    story.append(PageBreak())
    story.append(Paragraph("13. SUPERSONIC PERFORMANCE LAYER", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe integrates the Supersonic performance acceleration layer for "
        "high-throughput cryptographic operations. Supersonic provides parallel processing, "
        "intelligent caching, and data compression to achieve institutional-grade throughput "
        "without compromising security guarantees.",
        styles['KoreBody']
    ))

    supersonic_data = [
        ["Feature", "Configuration", "Impact"],
        ["Parallel Processing", "SUPERSONIC_PARALLEL_PROCESSING=true", "Multi-threaded signing and verification"],
        ["Batch Size", "SUPERSONIC_BATCH_SIZE=1000", "Up to 1,000 operations per batch"],
        ["Cache", "SUPERSONIC_CACHE_ENABLED=true", "Public key and address caching"],
        ["Compression", "SUPERSONIC_COMPRESSION=true", "Reduced I/O for large document processing"],
        ["Async Bridge", "SUPERSONIC_ASYNC_BRIDGE=true", "Non-blocking bridge transfers"],
    ]

    supersonic_table = Table(supersonic_data, colWidths=[1.3*inch, 2.5*inch, 2.2*inch])
    supersonic_table.setStyle(create_crimson_table_style())
    story.append(supersonic_table)

    # ==================== SECTION 14: API REFERENCE ====================
    story.append(PageBreak())
    story.append(Paragraph("14. API REFERENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/koresafe/decrypt", "POST", "Quantum-protected transaction decryption"],
        ["/api/koresafe/process", "POST", "File processing with KoreSafe encryption"],
        ["/api/koresafe/status", "GET", "System health and operational status"],
        ["/api/koresafe/wallets", "GET", "List all managed wallets"],
        ["/api/koresafe/wallets/{id}", "GET", "Get wallet details by ID"],
        ["/api/koresafe/wallets/create", "POST", "Create new wallet (requires multi-sig)"],
        ["/api/koresafe/keys/rotate", "POST", "Trigger manual key rotation"],
        ["/api/koresafe/keys/status", "GET", "Key lifecycle status report"],
        ["/api/koresafe/bridge/transfer", "POST", "Initiate bridge transfer"],
        ["/api/koresafe/bridge/status/{id}", "GET", "Bridge transfer status"],
        ["/api/koresafe/audit/trail", "GET", "Query audit trail entries"],
    ]

    api_table = Table(api_data, colWidths=[2.2*inch, 0.8*inch, 3*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # ==================== SECTION 15: CONCLUSION ====================
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreSafe represents the most comprehensive quantum-protected security module "
        "in institutional fintech. By combining NIST PQC standard algorithms, HSM-backed "
        "key management across three cloud providers, multi-signature enforcement, and "
        "161+ managed wallets across 8 blockchain networks, KoreSafe provides the "
        "security foundation upon which the entire KoreNet ecosystem operates.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "With automated 24-hour key rotation, 2,555-day immutable audit trails, Supersonic "
        "performance acceleration, and secure bridge infrastructure connecting OVEX, Wise, "
        "OKX, and the Vale network, KoreSafe is not merely a security module\u2014it is the "
        "trust layer that makes institutional digital asset custody possible in the "
        "quantum computing era.",
        styles['KoreBody']
    ))

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph(
        '"Zero-trust. Quantum-resistant. Always auditable."',
        styles['Quote']
    ))

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    doc.build(story)
    print(f"KoreSafe whitepaper generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_koresafe_whitepaper()
