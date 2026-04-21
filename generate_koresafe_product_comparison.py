#!/usr/bin/env python3
"""
Generate Kore Branded KoreSafe Product Comparison PDF
======================================================
Creates a professional product comparison document showing
KoreSafe vs industry competitors across key security dimensions.
"""

import os
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

TIMESTAMP = datetime.now(timezone.utc)
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

KORE_NAVY = colors.HexColor("#003366")
KORE_BLUE = colors.HexColor("#1a365d")
KORE_LIGHT_BLUE = colors.HexColor("#2c5282")
KORE_GOLD = colors.HexColor("#d69e2e")
KORE_GRAY = colors.HexColor("#4a5568")
KORE_CRIMSON = colors.HexColor("#9b1c31")
KORE_STEEL = colors.HexColor("#374151")
KORE_GREEN_CHECK = colors.HexColor("#276749")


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
            name="WinnerCell",
            parent=styles["Normal"],
            fontSize=9,
            textColor=KORE_GREEN_CHECK,
            fontName="Helvetica-Bold",
        )
    )

    return styles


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
        ]
    )


def create_comparison_table_style():
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), KORE_NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f7fafc")),
            ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#ebf8ff")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 1), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
        ]
    )


def create_scoring_table_style():
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), KORE_CRIMSON),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("ALIGN", (0, 0), (0, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fff5f5")),
            ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#c6f6d5")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#feb2b2")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 1), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
        ]
    )


def generate_koresafe_comparison():
    filename = str(
        OUTPUT_DIR
        / f"KORE_KORESAFE_PRODUCT_COMPARISON_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
    )
    styles = get_styles()
    story = []

    # ==================== COVER PAGE ====================
    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("KORE COLLECTIVE", styles["KoreTitle"]))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("=" * 50, styles["KoreFooter"]))
    story.append(Spacer(1, 0.4 * inch))
    story.append(Paragraph("KoreSafe", styles["KoreTitle"]))
    story.append(Paragraph("Product Comparison", styles["KoreSubtitle"]))
    story.append(Spacer(1, 0.3 * inch))
    story.append(
        Paragraph(
            "HOW KORESAFE COMPARES TO INDUSTRY ALTERNATIVES", styles["SectionHeader"]
        )
    )
    story.append(Spacer(1, 0.5 * inch))
    story.append(
        Paragraph("Competitive Analysis &amp; Feature Matrix", styles["KoreSubtitle"])
    )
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

    # ==================== PRODUCTS COMPARED ====================
    story.append(PageBreak())
    story.append(Paragraph("PRODUCTS COMPARED", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "This document compares KoreSafe against five leading institutional digital asset "
            "security and custody solutions. Each product is evaluated across cryptography, "
            "wallet management, compliance, bridge security, and operational capabilities.",
            styles["KoreBody"],
        )
    )

    products_data = [
        ["Product", "Vendor", "Category", "Primary Market"],
        [
            "KoreSafe 7.7.7",
            "Kore Collective",
            "Quantum-Protected Security Module",
            "Institutional Fintech",
        ],
        [
            "Fireblocks MPC",
            "Fireblocks",
            "MPC-based Custody Platform",
            "Institutional Crypto Custody",
        ],
        [
            "BitGo Enterprise",
            "BitGo (acquired by Galaxy)",
            "Multi-Sig Custody",
            "Enterprise Crypto Custody",
        ],
        [
            "Ledger Enterprise",
            "Ledger",
            "HSM-based Key Management",
            "Enterprise Key Management",
        ],
        [
            "Fordefi MPC",
            "Fordefi",
            "MPC Wallet Infrastructure",
            "DeFi-Native Institutions",
        ],
        [
            "Copper ClearLoop",
            "Copper.co",
            "Off-Exchange Settlement",
            "Trading & Settlement",
        ],
    ]

    products_table = Table(
        products_data, colWidths=[1.3 * inch, 1.3 * inch, 2 * inch, 1.6 * inch]
    )
    products_table.setStyle(create_table_style())
    story.append(products_table)

    # ==================== CRYPTOGRAPHY COMPARISON ====================
    story.append(PageBreak())
    story.append(Paragraph("1. CRYPTOGRAPHY COMPARISON", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    crypto_data = [
        [
            "Capability",
            "KoreSafe",
            "Fireblocks",
            "BitGo",
            "Ledger",
            "Fordefi",
            "Copper",
        ],
        [
            "Quantum Resistance",
            "CRYSTALS-Kyber + Dilithium (NIST L5)",
            "No (MPC-ECDSA only)",
            "No (ECDSA/EdDSA)",
            "No (classical HSM)",
            "No (MPC-TSS)",
            "No (MPC-CMP)",
        ],
        [
            "Key Generation",
            "HSM + PQC hybrid",
            "MPC key shares",
            "Multi-sig key gen",
            "Hardware secure element",
            "MPC-TSS distributed",
            "MPC-CMP distributed",
        ],
        [
            "Signature Algorithm",
            "Dual: Dilithium + ECDSA",
            "MPC-ECDSA threshold",
            "ECDSA multi-sig",
            "ECDSA on secure element",
            "MPC-TSS ECDSA",
            "MPC-CMP ECDSA",
        ],
        [
            "Key Rotation",
            "24h automatic",
            "Manual resharing",
            "Manual rotation",
            "Firmware-dependent",
            "Automatic resharing",
            "Manual rotation",
        ],
        [
            "Post-Quantum Ready",
            "Yes (production hybrid mode)",
            "Roadmap only",
            "No plan published",
            "Research phase",
            "No plan published",
            "No plan published",
        ],
    ]

    crypto_table = Table(
        crypto_data,
        colWidths=[
            1.1 * inch,
            1.1 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
        ],
    )
    crypto_table.setStyle(create_comparison_table_style())
    story.append(crypto_table)

    story.append(Spacer(1, 0.3 * inch))
    story.append(
        Paragraph(
            "KoreSafe is the only solution in this comparison with production-deployed "
            "post-quantum cryptography. While competitors rely exclusively on classical "
            "algorithms (ECDSA, EdDSA), KoreSafe implements NIST-standardized PQC at Level 5 "
            "in a hybrid dual-signature mode, providing both backward compatibility and "
            "quantum resistance.",
            styles["KoreBody"],
        )
    )

    # ==================== WALLET & NETWORK COMPARISON ====================
    story.append(PageBreak())
    story.append(Paragraph("2. WALLET &amp; NETWORK SUPPORT", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    wallet_comp_data = [
        [
            "Capability",
            "KoreSafe",
            "Fireblocks",
            "BitGo",
            "Ledger",
            "Fordefi",
            "Copper",
        ],
        [
            "Managed Wallets",
            "161+ (production)",
            "Unlimited (cloud)",
            "Unlimited (cloud)",
            "Hardware-limited",
            "Unlimited (cloud)",
            "Unlimited (cloud)",
        ],
        [
            "Blockchain Networks",
            "8 native chains",
            "50+ chains",
            "20+ chains",
            "10+ chains",
            "30+ chains",
            "15+ chains",
        ],
        ["Proprietary Chain", "KoreChain (77 wallets)", "No", "No", "No", "No", "No"],
        [
            "Vault Pairing",
            "3 wallets per vault (auto)",
            "Policy-based assignment",
            "Manual assignment",
            "Device-based",
            "Policy-based",
            "Account-based",
        ],
        [
            "HSM Backends",
            "3 (Azure KV, HashiCorp, AWS KMS)",
            "1 (proprietary SGX)",
            "1 (proprietary HSM)",
            "1 (Ledger secure element)",
            "1 (AWS Nitro)",
            "1 (proprietary)",
        ],
        [
            "Bridge Infrastructure",
            "4 built-in (OVEX, Wise, OKX, Vale)",
            "3rd party integrations",
            "3rd party integrations",
            "None native",
            "DeFi protocol native",
            "ClearLoop (off-exchange)",
        ],
    ]

    wallet_comp_table = Table(
        wallet_comp_data,
        colWidths=[
            1.1 * inch,
            1.1 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
        ],
    )
    wallet_comp_table.setStyle(create_comparison_table_style())
    story.append(wallet_comp_table)

    story.append(Spacer(1, 0.3 * inch))
    story.append(
        Paragraph(
            "While competitors like Fireblocks and Fordefi support more blockchain networks, "
            "KoreSafe differentiates with its proprietary KoreChain integration (77 dedicated "
            "wallets), triple-HSM redundancy across three cloud providers, and built-in bridge "
            "infrastructure connecting directly to OVEX, Wise, OKX, and the Vale network "
            "for institutional liquidity.",
            styles["KoreBody"],
        )
    )

    # ==================== SECURITY FEATURES ====================
    story.append(PageBreak())
    story.append(Paragraph("3. SECURITY FEATURES", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    security_comp_data = [
        ["Feature", "KoreSafe", "Fireblocks", "BitGo", "Ledger", "Fordefi", "Copper"],
        [
            "Multi-Sig Type",
            "3-of-N threshold (configurable)",
            "MPC threshold (2-of-3 default)",
            "Multi-sig (2-of-3 default)",
            "HSM + admin approval",
            "MPC-TSS (flexible)",
            "MPC-CMP (2-of-3)",
        ],
        [
            "Max Threshold",
            "5-of-7 (critical ops)",
            "Configurable",
            "3-of-5",
            "3-of-5",
            "Configurable",
            "3-of-3",
        ],
        [
            "Zero-Trust Model",
            "Yes (LICK protocol)",
            "Partial (API keys)",
            "Partial (API keys)",
            "Hardware-based",
            "Partial (API keys)",
            "Partial",
        ],
        [
            "Key Destruction Proof",
            "Cryptographic attestation",
            "Not published",
            "Not available",
            "Firmware wipe",
            "MPC share deletion",
            "Not published",
        ],
        [
            "Real-Time Monitoring",
            "Sentinel integration (6-tier escalation)",
            "Policy engine alerts",
            "Webhook alerts",
            "Ledger Live alerts",
            "Policy engine alerts",
            "Dashboard alerts",
        ],
        [
            "Emergency Freeze",
            "5-of-7 multi-sig governance",
            "Admin console action",
            "Admin console action",
            "Device unpair",
            "Admin action",
            "Admin action",
        ],
    ]

    security_comp_table = Table(
        security_comp_data,
        colWidths=[
            1.1 * inch,
            1.1 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
        ],
    )
    security_comp_table.setStyle(create_comparison_table_style())
    story.append(security_comp_table)

    # ==================== COMPLIANCE COMPARISON ====================
    story.append(PageBreak())
    story.append(Paragraph("4. COMPLIANCE &amp; AUDIT", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    compliance_comp_data = [
        ["Standard", "KoreSafe", "Fireblocks", "BitGo", "Ledger", "Fordefi", "Copper"],
        [
            "FIPS 140-3",
            "Level 3 (Azure KV)",
            "FIPS 140-2 L3 (SGX)",
            "FIPS 140-2 L3",
            "CC EAL5+",
            "FIPS 140-2 (Nitro)",
            "Not published",
        ],
        ["SOC 2 Type II", "Yes", "Yes", "Yes", "Yes", "In progress", "Yes"],
        [
            "PCI-DSS",
            "v4.0 compliant",
            "Not applicable",
            "Not applicable",
            "Not applicable",
            "Not applicable",
            "Not applicable",
        ],
        [
            "NIST PQC",
            "Level 5 (production)",
            "Not supported",
            "Not supported",
            "Not supported",
            "Not supported",
            "Not supported",
        ],
        [
            "Audit Trail Retention",
            "2,555 days (7 years)",
            "Configurable",
            "1 year default",
            "Device-limited",
            "Configurable",
            "1 year default",
        ],
        [
            "Basel III Integration",
            "Yes (RWA calculations)",
            "No",
            "No",
            "No",
            "No",
            "No",
        ],
        [
            "FATF Travel Rule",
            "Yes (built-in)",
            "Yes (via Notabene)",
            "Yes (via partner)",
            "No",
            "No",
            "Yes (via partner)",
        ],
    ]

    compliance_comp_table = Table(
        compliance_comp_data,
        colWidths=[
            1.1 * inch,
            1.1 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
        ],
    )
    compliance_comp_table.setStyle(create_comparison_table_style())
    story.append(compliance_comp_table)

    # ==================== PERFORMANCE COMPARISON ====================
    story.append(PageBreak())
    story.append(Paragraph("5. PERFORMANCE &amp; SCALABILITY", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    perf_comp_data = [
        ["Metric", "KoreSafe", "Fireblocks", "BitGo", "Ledger", "Fordefi", "Copper"],
        [
            "Batch Processing",
            "1,000 tx/batch (Supersonic)",
            "Not published",
            "Not published",
            "Sequential only",
            "Not published",
            "Not published",
        ],
        [
            "Parallel Processing",
            "Yes (multi-threaded)",
            "Yes",
            "Limited",
            "No (sequential)",
            "Yes",
            "Limited",
        ],
        [
            "Caching Layer",
            "Yes (Supersonic cache)",
            "Yes",
            "Limited",
            "No",
            "Yes",
            "Limited",
        ],
        [
            "Compression",
            "Yes (Supersonic)",
            "Standard",
            "Standard",
            "N/A",
            "Standard",
            "Standard",
        ],
        [
            "Deployment Model",
            "Kubernetes (3 replicas, 8 CPU / 16 GB)",
            "SaaS (cloud-hosted)",
            "SaaS + on-prem option",
            "Hardware + SaaS",
            "SaaS (cloud-hosted)",
            "SaaS (cloud-hosted)",
        ],
        [
            "Self-Hosted Option",
            "Yes (K8s native)",
            "No (SaaS only)",
            "Yes (BitGo Express)",
            "Partial (hardware)",
            "No (SaaS only)",
            "No (SaaS only)",
        ],
    ]

    perf_comp_table = Table(
        perf_comp_data,
        colWidths=[
            1.1 * inch,
            1.1 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
            0.85 * inch,
        ],
    )
    perf_comp_table.setStyle(create_comparison_table_style())
    story.append(perf_comp_table)

    # ==================== OVERALL SCORING ====================
    story.append(PageBreak())
    story.append(Paragraph("6. OVERALL SCORING MATRIX", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "Each product is scored on a 1-10 scale across six dimensions. Scores reflect "
            "production-deployed capabilities as of the publication date.",
            styles["KoreBody"],
        )
    )

    scoring_data = [
        ["Dimension", "KoreSafe", "Fireblocks", "BitGo", "Ledger", "Fordefi", "Copper"],
        ["Quantum Readiness", "10", "2", "1", "2", "1", "1"],
        ["HSM & Key Management", "10", "8", "7", "9", "7", "6"],
        ["Multi-Chain Support", "7", "10", "8", "7", "9", "7"],
        ["Bridge Security", "10", "7", "5", "3", "8", "8"],
        ["Compliance & Audit", "10", "9", "8", "7", "6", "7"],
        ["Self-Hosted / Control", "10", "3", "7", "6", "3", "3"],
        ["Performance (Batch)", "9", "8", "6", "4", "7", "6"],
        ["TOTAL (out of 70)", "66", "47", "42", "38", "41", "38"],
    ]

    scoring_table = Table(
        scoring_data,
        colWidths=[
            1.3 * inch,
            0.9 * inch,
            0.9 * inch,
            0.9 * inch,
            0.9 * inch,
            0.9 * inch,
            0.9 * inch,
        ],
    )
    scoring_table.setStyle(create_scoring_table_style())
    story.append(scoring_table)

    story.append(Spacer(1, 0.3 * inch))
    story.append(
        Paragraph(
            "KoreSafe leads in quantum readiness, HSM diversity, bridge security, compliance "
            "depth, self-hosted deployment, and batch performance. Fireblocks leads in multi-chain "
            "coverage. KoreSafe's total score of 66/70 reflects its position as the most "
            "comprehensive quantum-protected institutional security module available today.",
            styles["KoreBody"],
        )
    )

    # ==================== KEY DIFFERENTIATORS ====================
    story.append(PageBreak())
    story.append(Paragraph("7. KEY KORESAFE DIFFERENTIATORS", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    diff_data = [
        ["Differentiator", "KoreSafe Advantage", "Competitor Gap"],
        [
            "Post-Quantum Cryptography",
            "Production-deployed CRYSTALS-Kyber + Dilithium at NIST Level 5 in hybrid mode",
            "No competitor has production PQC deployment",
        ],
        [
            "Triple-HSM Redundancy",
            "Azure Key Vault + HashiCorp Vault + AWS KMS for cross-cloud resilience",
            "Competitors use single HSM vendor",
        ],
        [
            "Integrated Bridge Infrastructure",
            "4 native bridges (OVEX, Wise, OKX, Vale) with atomic execution",
            "Competitors rely on third-party bridge integrations",
        ],
        [
            "LICK Zero-Trust Protocol",
            "Proprietary HMAC-SHA256 authentication with 8 security variants",
            "Competitors use standard API key authentication",
        ],
        [
            "Sentinel 6-Tier Escalation",
            "Integrated real-time monitoring with automated 6-tier escalation to regulatory readiness",
            "Competitors offer basic alerting and webhook notifications",
        ],
        [
            "2,555-Day Audit Trail",
            "7-year immutable audit retention with blockchain anchoring",
            "Industry standard is 1 year",
        ],
        [
            "Basel III Integration",
            "Built-in RWA calculations and regulatory capital compliance",
            "No competitor offers native Basel III integration",
        ],
        [
            "Supersonic Acceleration",
            "1,000 tx/batch parallel processing with caching and compression",
            "No competitor publishes comparable batch throughput",
        ],
    ]

    diff_table = Table(diff_data, colWidths=[1.5 * inch, 2.3 * inch, 2.4 * inch])
    diff_table.setStyle(create_table_style())
    story.append(diff_table)

    # ==================== CONCLUSION ====================
    story.append(PageBreak())
    story.append(Paragraph("CONCLUSION", styles["SectionHeader"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "KoreSafe stands alone as the only institutional digital asset security module "
            "with production-deployed post-quantum cryptography, triple-HSM redundancy, "
            "integrated bridge infrastructure, and a proprietary zero-trust authentication "
            "protocol. While competitors excel in specific areas\u2014Fireblocks in multi-chain "
            "coverage, Ledger in hardware security\u2014no single competitor matches KoreSafe's "
            "breadth and depth of security capabilities.",
            styles["KoreBody"],
        )
    )

    story.append(
        Paragraph(
            "For institutions preparing for the quantum computing era while requiring "
            "self-hosted deployment, regulatory compliance (FIPS 140-3, Basel III, FATF), "
            "and integrated liquidity infrastructure, KoreSafe is the clear choice.",
            styles["KoreBody"],
        )
    )

    story.append(Spacer(1, 0.5 * inch))
    story.append(
        Paragraph('"Zero-trust. Quantum-resistant. Always auditable."', styles["Quote"])
    )

    story.append(Spacer(1, 1 * inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles["KoreFooter"]))
    story.append(Paragraph("Registration: 2020/118214/07", styles["KoreFooter"]))
    story.append(
        Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles["KoreFooter"])
    )

    doc.build(story)
    print(f"KoreSafe product comparison generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_koresafe_comparison()
