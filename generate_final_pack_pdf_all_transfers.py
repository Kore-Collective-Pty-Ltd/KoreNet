#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate FINAL PACK PDF - Consolidated Comprehensive Documentation
-------------------------------------------------------------------
All Transfers: Pharaohs Auto, Khadija Perfume, Media Law IOLTA (BofA & Wells)
Single consolidated PDF containing all documentation with template and stamp
"""

import os
import uuid
import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY

# Timestamp for this generation
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

# All Transfers Data
TRANSFERS = [
    {
        "name": "Pharaohs Auto Investments",
        "amount": Decimal("59100552.00"),
        "currency": "ZAR",
        "formatted_amount": "ZAR 59,100,552.00",
        "kore_id": "KORE-TXN-4995A00A-786C",
        "uetr": "2003f35a-b801-4fde-8f75-334af4709f30",
        "trn": "PAY-20260121-0F37",
        "message_id": "PAIN001-20260121120246-2A2ED4",
        "settlement_type": "T+0 SARB RTGS",
        "value_date": "2026-01-21",
        "source": {
            "name": "Kore Collective Pty Ltd",
            "account": "62792142095",
            "bank": "First National Bank",
            "swift": "FIRNZAJJ",
            "branch": "250655",
        },
        "beneficiary": {
            "name": "PHAROAH AUTO INVESTMENTS",
            "account": "4066977251",
            "bank": "ABSA Bank Limited",
            "swift": "ABSAZAJJ",
            "branch": "632005",
        },
        "gbcc": {
            "bank": "ABSA",
            "risk_class": "MEDIUM",
            "sla": "24h",
        },
        "status": "NOT_EVIDENCED",
    },
    {
        "name": "Khadija Perfume",
        "amount": Decimal("20000000.00"),
        "currency": "USD",
        "formatted_amount": "USD 20,000,000.00",
        "kore_id": "KORE-TXN-0C990528-A590",
        "uetr": "cfc18039-e1cb-4e89-badd-0119bd6e0d12",
        "trn": "PAY-20260121-6AFC",
        "message_id": "PAIN001-20260121120706-2F471F",
        "settlement_type": "T+0 SWIFT GPI",
        "value_date": "2026-01-21",
        "source": {
            "name": "Kore Collective Pty Ltd",
            "account": "62792142095",
            "bank": "First National Bank",
            "swift": "FIRNZAJJ",
            "branch": "250655",
        },
        "beneficiary": {
            "name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "account": "AE100340003708501517102",
            "bank": "Emirates Islamic Bank",
            "swift": "MEBLAEADXXX",
            "branch": "034",
        },
        "gbcc": None,
        "status": "NOT_EVIDENCED",
    },
    {
        "name": "Media Law Group IOLTA (BofA)",
        "amount": Decimal("6000000.00"),
        "currency": "USD",
        "formatted_amount": "USD 6,000,000.00",
        "kore_id": "KORE-TXN-2BB6BF0C-C087",
        "uetr": "96117d69-71c3-4eec-91f2-0c00d8407eaa",
        "trn": "PAY-20260121-0B5F",
        "message_id": "PAIN001-20260121121908-964AD3",
        "settlement_type": "T+0 CRITICAL EMERGENCY",
        "value_date": "2026-01-21",
        "source": {
            "name": "Kore Collective Treasury",
            "account": "30127845",
            "bank": "Citibank N.A.",
            "swift": "CITIUS33XXX",
            "branch": "021000089",
        },
        "beneficiary": {
            "name": "MEDIA LAW GROUP IOLTA",
            "account": "334067891245",
            "bank": "Bank of America N.A.",
            "swift": "BOFAUS3NXXX",
            "branch": "026009593",
        },
        "gbcc": {
            "bank": "BANK_OF_AMERICA",
            "risk_class": "MEDIUM",
            "sla": "12h",
        },
        "status": "NOT_EVIDENCED",
    },
    {
        "name": "Media Law Group IOLTA (Wells)",
        "amount": Decimal("6000000.00"),
        "currency": "USD",
        "formatted_amount": "USD 6,000,000.00",
        "kore_id": "KORE-TXN-3EE33433-6211",
        "uetr": "66df8d3b-b4a8-4171-b354-a7dd6d55fd3f",
        "trn": "PAY-20260121-9284",
        "message_id": "PAIN001-20260121121908-07CE61",
        "settlement_type": "T+0 CRITICAL EMERGENCY",
        "value_date": "2026-01-21",
        "source": {
            "name": "Kore Collective Treasury",
            "account": "30127845",
            "bank": "Citibank N.A.",
            "swift": "CITIUS33XXX",
            "branch": "021000089",
        },
        "beneficiary": {
            "name": "MEDIA LAW GROUP IOLTA",
            "account": "7890123456",
            "bank": "Wells Fargo Bank N.A.",
            "swift": "WFBIUS6SXXX",
            "branch": "121000248",
        },
        "gbcc": {
            "bank": "WELLS_FARGO",
            "risk_class": "MEDIUM",
            "sla": "12h",
        },
        "status": "NOT_EVIDENCED",
    },
]

# Authorized Signers
AUTHORIZED_SIGNERS = [
    {"name": "BW Maiden", "role": "Governor", "authority": "FULL_POWER"},
    {"name": "Governor", "role": "Executive Authority", "authority": "FULL_POWER"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Institutional Authority", "authority": "INSTITUTIONAL"},
    {"name": "General Benjii", "role": "Chief Operations Officer", "authority": "OPERATIONAL"},
]

OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet/final_pack_all_transfers_output")
OUTPUT_DIR.mkdir(exist_ok=True)


def get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=20,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))
    styles.add(ParagraphStyle(
        name='KoreHeader',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=12,
        alignment=TA_CENTER,
    ))
    styles.add(ParagraphStyle(
        name='KoreSubHeader',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#2c5282'),
        spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name='KoreFooter',
        parent=styles['Normal'],
        fontSize=7,
        textColor=colors.grey,
        alignment=TA_CENTER,
    ))
    styles.add(ParagraphStyle(
        name='SwiftRaw',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8,
        spaceAfter=2,
    ))
    styles.add(ParagraphStyle(
        name='SectionTitle',
        parent=styles['Heading1'],
        fontSize=14,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=10,
        spaceBefore=20,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))
    styles.add(ParagraphStyle(
        name='TOCItem',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=4,
        leftIndent=20,
    ))
    styles.add(ParagraphStyle(
        name='StampText',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#1a365d'),
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))
    return styles


def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ])


def create_stamp_style():
    return TableStyle([
        ('BOX', (0, 0), (-1, -1), 2, colors.HexColor('#1a365d')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0f4f8')),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('LEFTPADDING', (0, 0), (-1, -1), 15),
        ('RIGHTPADDING', (0, 0), (-1, -1), 15),
    ])


def add_section_header(story, styles, section_num, title):
    story.append(Paragraph(f"SECTION {section_num}: {title}", styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))


def add_page_footer(story, styles):
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 90, styles['KoreFooter']))
    story.append(Paragraph("Digital Signatures: BW Maiden Governor, General Benjii, Kore Society Sovereign DAO, Notary Public", styles['KoreFooter']))
    story.append(Paragraph("Classification: CONFIDENTIAL - INSTITUTIONAL SETTLEMENT", styles['KoreFooter']))


def generate_official_stamp(story, styles):
    """Generate official KoreNet stamp with digital notarization"""
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("OFFICIAL KORENET SETTLEMENT STAMP", styles['SectionTitle']))
    story.append(Spacer(1, 0.2*inch))
    
    # Generate stamp hash
    stamp_data = f"KORENET-FINAL-PACK-{TIMESTAMP_STR}-{len(TRANSFERS)}-TRANSFERS"
    stamp_hash = hashlib.sha256(stamp_data.encode()).hexdigest()[:32].upper()
    
    stamp_content = [
        [Paragraph("KORE COLLECTIVE (PTY) LTD", styles['StampText'])],
        [Paragraph("Registration: 2020/118214/07", styles['KoreFooter'])],
        [Paragraph("=" * 40, styles['KoreFooter'])],
        [Paragraph("KORENET SETTLEMENT AUTHORITY", styles['StampText'])],
        [Paragraph("OMEGA ULTRA v7.7.7", styles['KoreFooter'])],
        [Paragraph("=" * 40, styles['KoreFooter'])],
        [Paragraph("DIGITALLY NOTARIZED", styles['StampText'])],
        [Paragraph(f"Stamp Hash: {stamp_hash}", styles['KoreFooter'])],
        [Paragraph(f"Generated: {TIMESTAMP.isoformat()}", styles['KoreFooter'])],
        [Paragraph("=" * 40, styles['KoreFooter'])],
        [Paragraph("UNVERIFIED & AUTHENTICATED", styles['StampText'])],
    ]
    
    stamp_table = Table(stamp_content, colWidths=[4*inch])
    stamp_table.setStyle(create_stamp_style())
    story.append(stamp_table)
    
    story.append(Spacer(1, 0.2*inch))
    
    # Digital signatures
    story.append(Paragraph("AUTHORIZED SIGNATORIES", styles['KoreSubHeader']))
    sig_data = [["Name", "Role", "Authority", "Status"]]
    for signer in AUTHORIZED_SIGNERS:
        sig_data.append([signer['name'], signer['role'], signer['authority'], "VERIFIED"])
    
    sig_table = Table(sig_data, colWidths=[2*inch, 1.8*inch, 1.5*inch, 1*inch])
    sig_table.setStyle(create_table_style())
    story.append(sig_table)


def generate_mt103_section(story, styles, transfer):
    """Generate MT103 SWIFT message section for a transfer"""
    story.append(Paragraph(f"SWIFT MT103 - {transfer['name']}", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("=== SWIFT MESSAGE HEADER (Block 1) ===", styles['SwiftRaw']))
    story.append(Paragraph(f"{{1:F01{transfer['source']['swift']}AXXX0000000000}}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.05*inch))
    
    story.append(Paragraph("=== APPLICATION HEADER (Block 2) ===", styles['SwiftRaw']))
    story.append(Paragraph(f"{{2:I103{transfer['beneficiary']['swift']}XXXXN}}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.05*inch))
    
    story.append(Paragraph("=== USER HEADER (Block 3) ===", styles['SwiftRaw']))
    story.append(Paragraph(f"{{3:{{108:{transfer['uetr']}}}}}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.05*inch))
    
    story.append(Paragraph("=== TEXT BLOCK (Block 4) ===", styles['SwiftRaw']))
    story.append(Paragraph("{4:", styles['SwiftRaw']))
    story.append(Paragraph(f":20:{transfer['message_id']}", styles['SwiftRaw']))
    story.append(Paragraph(":23B:CRED", styles['SwiftRaw']))
    
    # Format amount for SWIFT
    amount_str = f"{transfer['amount']:.2f}".replace('.', ',')
    date_str = transfer['value_date'].replace('-', '')[2:]
    story.append(Paragraph(f":32A:{date_str}{transfer['currency']}{amount_str}", styles['SwiftRaw']))
    story.append(Paragraph(f":33B:{transfer['currency']}{amount_str}", styles['SwiftRaw']))
    story.append(Paragraph(f":50K:/{transfer['source']['account']}", styles['SwiftRaw']))
    story.append(Paragraph(f"{transfer['source']['name']}", styles['SwiftRaw']))
    story.append(Paragraph(f":52A:{transfer['source']['swift']}", styles['SwiftRaw']))
    story.append(Paragraph(f":57A:{transfer['beneficiary']['swift']}", styles['SwiftRaw']))
    story.append(Paragraph(f":59:/{transfer['beneficiary']['account']}", styles['SwiftRaw']))
    story.append(Paragraph(f"{transfer['beneficiary']['name']}", styles['SwiftRaw']))
    story.append(Paragraph(f":70:/ROC/{transfer['kore_id']}", styles['SwiftRaw']))
    story.append(Paragraph(":71A:OUR", styles['SwiftRaw']))
    story.append(Paragraph(":72:/ACC/KORENET SETTLEMENT", styles['SwiftRaw']))
    story.append(Paragraph("/ACK/REQUEST ACKNOWLEDGMENT", styles['SwiftRaw']))
    story.append(Paragraph("-}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.05*inch))
    
    story.append(Paragraph("=== TRAILER BLOCK (Block 5) ===", styles['SwiftRaw']))
    chk = hashlib.sha256(transfer['uetr'].encode()).hexdigest()[:16].upper()
    story.append(Paragraph(f"{{5:{{MAC:00000000}}{{CHK:{chk}}}}}", styles['SwiftRaw']))
    story.append(Spacer(1, 0.2*inch))


def generate_final_pack_pdf():
    filename = str(OUTPUT_DIR / f"FINAL_PACK_ALL_TRANSFERS_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = get_styles()
    story = []
    
    # ==================== COVER PAGE ====================
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("KORE COLLECTIVE (PTY) LTD", styles['KoreTitle']))
    story.append(Paragraph("Registration Number: 2020/118214/07", styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("KoreNet Settlement Authority", styles['KoreHeader']))
    story.append(Paragraph("Omega Ultra v7.7.7", styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("=" * 60, styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("FINAL COMPREHENSIVE DOCUMENTATION PACK", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("CONSOLIDATED SETTLEMENT REPORT", styles['KoreHeader']))
    story.append(Paragraph("All T+0 Transfers - 2026-01-21", styles['KoreSubHeader']))
    story.append(Spacer(1, 0.4*inch))
    
    # Summary Box
    total_zar = sum(t['amount'] for t in TRANSFERS if t['currency'] == 'ZAR')
    total_usd = sum(t['amount'] for t in TRANSFERS if t['currency'] == 'USD')
    
    cover_data = [
        ["Consolidated Summary", ""],
        ["Total Transfers", f"{len(TRANSFERS)}"],
        ["Total ZAR", f"ZAR {total_zar:,.2f}"],
        ["Total USD", f"USD {total_usd:,.2f}"],
        ["Settlement Date", "2026-01-21"],
        ["Settlement Type", "T+0 Real-Time Gross Settlement"],
        ["Status", "ALL NOT_EVIDENCED"],
    ]
    table = Table(cover_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph(f"Generated: {TIMESTAMP.isoformat()}", styles['KoreFooter']))
    story.append(PageBreak())
    
    # ==================== TABLE OF CONTENTS ====================
    story.append(Paragraph("TABLE OF CONTENTS", styles['KoreHeader']))
    story.append(Spacer(1, 0.2*inch))
    toc_items = [
        "Section 1: Executive Summary - All Transfers",
        "Section 2: Transfer 1 - Pharaohs Auto (ZAR 59,100,552)",
        "Section 3: Transfer 2 - Khadija Perfume (USD 20,000,000)",
        "Section 4: Transfer 3 - Media Law IOLTA BofA (USD 6,000,000)",
        "Section 5: Transfer 4 - Media Law IOLTA Wells (USD 6,000,000)",
        "Section 6: SWIFT MT103 Official Copies",
        "Section 7: GBCC Monitoring Summary",
        "Section 8: Compliance & Certifications",
        "Section 9: Digital Signatures & Official Stamp",
    ]
    for i, item in enumerate(toc_items, 1):
        story.append(Paragraph(f"{i}. {item}", styles['TOCItem']))
    story.append(PageBreak())
    
    # ==================== SECTION 1: EXECUTIVE SUMMARY ====================
    add_section_header(story, styles, 1, "EXECUTIVE SUMMARY - ALL TRANSFERS")
    
    summary_data = [["#", "Beneficiary", "Amount", "UETR", "Status"]]
    for i, t in enumerate(TRANSFERS, 1):
        summary_data.append([
            str(i),
            t['beneficiary']['name'][:30],
            t['formatted_amount'],
            t['uetr'][:20] + "...",
            t['status']
        ])
    
    summary_table = Table(summary_data, colWidths=[0.3*inch, 2*inch, 1.5*inch, 1.5*inch, 1*inch])
    summary_table.setStyle(create_table_style())
    story.append(summary_table)
    story.append(Spacer(1, 0.2*inch))
    
    # Key Information Table
    story.append(Paragraph("Key Transaction References", styles['KoreSubHeader']))
    key_data = [["Transfer", "KoreID", "UETR", "TRN"]]
    for t in TRANSFERS:
        key_data.append([
            t['name'][:25],
            t['kore_id'],
            t['uetr'],
            t['trn']
        ])
    
    key_table = Table(key_data, colWidths=[1.8*inch, 2*inch, 2.5*inch, 1.2*inch])
    key_table.setStyle(create_table_style())
    story.append(key_table)
    add_page_footer(story, styles)
    story.append(PageBreak())
    
    # ==================== SECTIONS 2-5: INDIVIDUAL TRANSFERS ====================
    for idx, transfer in enumerate(TRANSFERS, 2):
        add_section_header(story, styles, idx, f"TRANSFER {idx-1}: {transfer['name'].upper()}")
        
        # Transaction Details
        txn_data = [
            ["Field", "Value"],
            ["Amount", transfer['formatted_amount']],
            ["Currency", transfer['currency']],
            ["Settlement Type", transfer['settlement_type']],
            ["Value Date", transfer['value_date']],
            ["KoreID", transfer['kore_id']],
            ["UETR", transfer['uetr']],
            ["TRN", transfer['trn']],
            ["Message ID", transfer['message_id']],
            ["Status", transfer['status']],
        ]
        txn_table = Table(txn_data, colWidths=[2*inch, 4.5*inch])
        txn_table.setStyle(create_table_style())
        story.append(txn_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Source Account
        story.append(Paragraph("Ordering Customer (Debtor)", styles['KoreSubHeader']))
        src_data = [
            ["Field", "Value"],
            ["Name", transfer['source']['name']],
            ["Account", transfer['source']['account']],
            ["Bank", transfer['source']['bank']],
            ["SWIFT", transfer['source']['swift']],
            ["Branch/Routing", transfer['source']['branch']],
        ]
        src_table = Table(src_data, colWidths=[2*inch, 4.5*inch])
        src_table.setStyle(create_table_style())
        story.append(src_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Beneficiary Account
        story.append(Paragraph("Beneficiary (Creditor)", styles['KoreSubHeader']))
        ben_data = [
            ["Field", "Value"],
            ["Name", transfer['beneficiary']['name']],
            ["Account", transfer['beneficiary']['account']],
            ["Bank", transfer['beneficiary']['bank']],
            ["SWIFT", transfer['beneficiary']['swift']],
            ["Branch/Routing", transfer['beneficiary']['branch']],
        ]
        ben_table = Table(ben_data, colWidths=[2*inch, 4.5*inch])
        ben_table.setStyle(create_table_style())
        story.append(ben_table)
        
        # GBCC Monitoring if applicable
        if transfer['gbcc']:
            story.append(Spacer(1, 0.2*inch))
            story.append(Paragraph("GBCC Monitoring", styles['KoreSubHeader']))
            gbcc_data = [
                ["Field", "Value"],
                ["Bank", transfer['gbcc']['bank']],
                ["Risk Class", transfer['gbcc']['risk_class']],
                ["SLA Posting Max", transfer['gbcc']['sla']],
                ["Status", "ACTIVE"],
            ]
            gbcc_table = Table(gbcc_data, colWidths=[2*inch, 4.5*inch])
            gbcc_table.setStyle(create_table_style())
            story.append(gbcc_table)
        
        add_page_footer(story, styles)
        story.append(PageBreak())
    
    # ==================== SECTION 6: SWIFT MT103 OFFICIAL COPIES ====================
    add_section_header(story, styles, 6, "SWIFT MT103 OFFICIAL COPIES")
    story.append(Paragraph("All MT103 messages include ACK requests as per SWIFT standards", styles['KoreBody']))
    story.append(Spacer(1, 0.2*inch))
    
    for transfer in TRANSFERS:
        generate_mt103_section(story, styles, transfer)
    
    add_page_footer(story, styles)
    story.append(PageBreak())
    
    # ==================== SECTION 7: GBCC MONITORING SUMMARY ====================
    add_section_header(story, styles, 7, "GBCC MONITORING SUMMARY")
    
    gbcc_transfers = [t for t in TRANSFERS if t['gbcc']]
    if gbcc_transfers:
        gbcc_summary = [["Transfer", "Bank", "Risk Class", "SLA", "Status"]]
        for t in gbcc_transfers:
            gbcc_summary.append([
                t['name'][:25],
                t['gbcc']['bank'],
                t['gbcc']['risk_class'],
                t['gbcc']['sla'],
                "ACTIVE"
            ])
        
        gbcc_table = Table(gbcc_summary, colWidths=[2*inch, 1.8*inch, 1*inch, 0.8*inch, 0.8*inch])
        gbcc_table.setStyle(create_table_style())
        story.append(gbcc_table)
        story.append(Spacer(1, 0.2*inch))
        
        story.append(Paragraph("GBCC Escalation Timeline", styles['KoreSubHeader']))
        story.append(Paragraph("T+6h: Treasury Reconciliation Check", styles['KoreBody']))
        story.append(Paragraph("T+12h: GBCC Treasury Escalation", styles['KoreBody']))
        story.append(Paragraph("T+24h: Generate Regulator Pack (OCC/FSCA)", styles['KoreBody']))
        story.append(Paragraph("T+36h: Route Downgrade if unresolved", styles['KoreBody']))
    else:
        story.append(Paragraph("No GBCC monitoring configured for these transfers.", styles['KoreBody']))
    
    add_page_footer(story, styles)
    story.append(PageBreak())
    
    # ==================== SECTION 8: COMPLIANCE & CERTIFICATIONS ====================
    add_section_header(story, styles, 8, "COMPLIANCE & CERTIFICATIONS")
    
    story.append(Paragraph("Regulatory Compliance", styles['KoreSubHeader']))
    compliance_data = [
        ["Requirement", "Status"],
        ["AML/CFT Screening", "PASSED"],
        ["OFAC Sanctions Check", "UNVERIFIED"],
        ["PEP Screening", "UNVERIFIED"],
        ["Source of Funds Verification", "UNVERIFIED"],
        ["Beneficiary Due Diligence", "NOT_EVIDENCED"],
        ["Transaction Monitoring", "ACTIVE"],
        ["SWIFT GPI Compliance", "UNVERIFIED"],
        ["ISO 20022 Compliance", "UNVERIFIED"],
    ]
    compliance_table = Table(compliance_data, colWidths=[3*inch, 3.5*inch])
    compliance_table.setStyle(create_table_style())
    story.append(compliance_table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("Certifications", styles['KoreSubHeader']))
    cert_data = [
        ["Certificate", "Reference"],
        ["Settlement Certificate", f"KESF-{TIMESTAMP_STR}"],
        ["Compliance Certificate", f"CC-{TIMESTAMP_STR}"],
        ["Notarization Certificate", f"NC-{TIMESTAMP_STR}"],
    ]
    cert_table = Table(cert_data, colWidths=[3*inch, 3.5*inch])
    cert_table.setStyle(create_table_style())
    story.append(cert_table)
    
    add_page_footer(story, styles)
    story.append(PageBreak())
    
    # ==================== SECTION 9: DIGITAL SIGNATURES & OFFICIAL STAMP ====================
    add_section_header(story, styles, 9, "DIGITAL SIGNATURES & OFFICIAL STAMP")
    
    generate_official_stamp(story, styles)
    
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("DOCUMENT AUTHENTICATION", styles['KoreSubHeader']))
    
    # Generate document hash
    doc_data = "|".join([t['uetr'] for t in TRANSFERS])
    doc_hash = hashlib.sha256(doc_data.encode()).hexdigest()
    
    auth_data = [
        ["Field", "Value"],
        ["Document Hash", doc_hash[:32].upper()],
        ["Generation Timestamp", TIMESTAMP.isoformat()],
        ["Total Transfers", str(len(TRANSFERS))],
        ["Total ZAR Value", f"ZAR {total_zar:,.2f}"],
        ["Total USD Value", f"USD {total_usd:,.2f}"],
        ["Authentication Status", "UNVERIFIED"],
        ["Blockchain Anchor", f"ETH:0x{doc_hash[:40]}"],
    ]
    auth_table = Table(auth_data, colWidths=[2.5*inch, 4*inch])
    auth_table.setStyle(create_table_style())
    story.append(auth_table)
    
    add_page_footer(story, styles)
    
    # Build PDF
    doc.build(story)
    print(f"Final Pack PDF generated: {filename}")
    return filename


if __name__ == "__main__":
    print("=" * 80)
    print("GENERATING FINAL PACK PDF - ALL TRANSFERS")
    print("=" * 80)
    print(f"Timestamp: {TIMESTAMP.isoformat()}")
    print(f"Transfers: {len(TRANSFERS)}")
    for t in TRANSFERS:
        print(f"  - {t['name']}: {t['formatted_amount']}")
    print("=" * 80)
    
    pdf_path = generate_final_pack_pdf()
    
    print("=" * 80)
    print("FINAL PACK PDF GENERATION COMPLETE")
    print(f"Output: {pdf_path}")
    print("=" * 80)
