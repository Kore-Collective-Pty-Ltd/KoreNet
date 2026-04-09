#!/usr/bin/env python3
"""
Generate Kore Branded KorePay Whitepaper PDF
==============================================
Creates a comprehensive KorePay - Payment Gateway & Settlement Platform
whitepaper with Kore Collective branding.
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
KORE_PAY_GREEN = colors.HexColor('#276749')
KORE_PAY_DARK = colors.HexColor('#22543d')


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
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_pay_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_PAY_GREEN), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fff4')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#c6f6d5')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_korepay_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREPAY_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KorePay", styles['KoreTitle']))
    story.append(Paragraph("Universal Payment Gateway &amp; Settlement Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("EVERY RAIL. EVERY CURRENCY. INSTANT SETTLEMENT.", styles['SectionHeader']))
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
        ("1. Executive Summary", "3"), ("2. The Challenge: Global Payment Fragmentation", "5"),
        ("3. KorePay Vision &amp; Architecture", "7"), ("4. Payment Initiation &amp; Processing", "9"),
        ("5. Settlement Rails &amp; Networks", "11"), ("6. KorePayX Extended Payments", "13"),
        ("7. MT103 &amp; PACS008 Generation", "15"), ("8. Batch Processing &amp; Reconciliation", "17"),
        ("9. Payment Method Management", "19"), ("10. Refund &amp; Dispute Resolution", "21"),
        ("11. API Reference &amp; Endpoints", "23"), ("12. Security &amp; Compliance", "25"),
        ("13. Performance &amp; Scalability", "27"), ("14. Deployment Architecture", "29"),
        ("15. Conclusion &amp; Roadmap", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    # Section 1
    story.append(PageBreak())
    story.append(Paragraph("1. EXECUTIVE SUMMARY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePay is the universal payment gateway and settlement platform at the core of the "
        "KoreNet financial infrastructure. It provides a unified interface for initiating, processing, "
        "confirming, and settling payments across every major payment rail\u2014SWIFT, SEPA, FEDWIRE, "
        "ACH, CHAPS, RTP, PIX\u2014and across all blockchain networks through KoreBridge 2.0.",
        styles['KoreBody']))
    story.append(Paragraph(
        "With KorePayX extended payments, batch processing capabilities, automated MT103 and PACS008 "
        "message generation, and full reconciliation workflows, KorePay enables T+0 settlement for "
        "all payment types with 100,000+ TPS throughput.",
        styles['KoreBody']))
    story.append(Paragraph('"One gateway. Every rail. Instant settlement. Total transparency."', styles['Quote']))

    metrics_data = [
        ["Metric", "Value"],
        ["Settlement Rails", "SWIFT, SEPA, FEDWIRE, ACH, CHAPS, RTP, PIX"],
        ["Blockchain Networks", "BTC, ETH, TRON, BSC, Polygon via KoreBridge"],
        ["Settlement Speed", "T+0 (instant) for all payment types"],
        ["Throughput", "100,000+ transactions per second"],
        ["Message Standards", "MT103, PACS008 (ISO 20022), SWIFT gpi"],
        ["Batch Processing", "Up to 100,000 payments per batch"],
        ["Reconciliation", "Real-time automated reconciliation"],
        ["Endpoint", "https://pay.korenet.cloud"],
    ]
    metrics_table = Table(wrap_cells(metrics_data, styles), colWidths=[2.2*inch, 3.8*inch])
    metrics_table.setStyle(create_table_style())
    story.append(metrics_table)

    # Section 2
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: GLOBAL PAYMENT FRAGMENTATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "The global payments landscape is deeply fragmented. Organizations must integrate with "
        "dozens of payment networks, each with different protocols, message formats, settlement "
        "times, and compliance requirements.",
        styles['KoreBody']))
    challenges = [
        "Rail Fragmentation: SWIFT, SEPA, FEDWIRE, ACH, CHAPS, RTP, PIX each require separate "
        "integrations with different APIs, message formats, and settlement cycles",
        "Message Complexity: ISO 20022 migration requires simultaneous support for legacy MT "
        "formats and new PACS/CAMT message types",
        "Settlement Latency: Traditional cross-border SWIFT payments take 1-5 business days, "
        "creating liquidity lock-up and reconciliation challenges",
        "Crypto-Fiat Gap: No unified gateway handles both traditional fiat rails and blockchain "
        "settlement in a single API",
        "Reconciliation Burden: Manual reconciliation across multiple rails costs financial "
        "institutions billions annually in operational overhead",
        "Compliance Overhead: Each payment rail has jurisdiction-specific compliance requirements "
        "that must be satisfied before settlement",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # Section 3
    story.append(PageBreak())
    story.append(Paragraph("3. KOREPAY VISION &amp; ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePay provides a single, unified API that abstracts the complexity of multiple payment "
        "rails, message formats, and settlement mechanisms behind a consistent interface.",
        styles['KoreBody']))
    arch_data = [
        ["Layer", "Component", "Responsibility"],
        ["Initiation", "Payment API", "Accept payment requests via unified REST API"],
        ["Routing", "KoreRouter", "Intelligent routing to optimal payment rail"],
        ["Processing", "Payment Engine", "Execute payment across selected rail"],
        ["Messaging", "ISO 20022 Engine", "Generate MT103, PACS008, PACS002 messages"],
        ["Settlement", "Settlement Matrix", "T+0 settlement across all rails"],
        ["Confirmation", "Confirmation Service", "Payment confirmation and PDF generation"],
        ["Reconciliation", "Recon Engine", "Automated multi-rail reconciliation"],
    ]
    arch_table = Table(wrap_cells(arch_data, styles), colWidths=[1.2*inch, 1.8*inch, 3*inch])
    arch_table.setStyle(create_pay_table_style())
    story.append(arch_table)

    # Section 4
    story.append(PageBreak())
    story.append(Paragraph("4. PAYMENT INITIATION &amp; PROCESSING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePay supports the complete payment lifecycle from initiation through confirmation, "
        "with full status tracking and compliance validation at each stage.",
        styles['KoreBody']))
    story.append(Paragraph("4.1 Payment Lifecycle", styles['SubSectionHeader']))
    lifecycle_data = [
        ["Stage", "Method", "Description"],
        ["Initiate", "InitiatePaymentAsync", "Create payment with sender, receiver, amount, currency"],
        ["Validate", "Automated", "KYC/AML check, sanctions screening, compliance validation"],
        ["Route", "KoreRouter", "Select optimal payment rail based on speed, cost, compliance"],
        ["Process", "ProcessPaymentAsync", "Execute payment on selected rail"],
        ["Confirm", "ConfirmPaymentAsync", "Settlement confirmation with all parties"],
        ["Document", "GeneratePaymentConfirmationAsync", "PDF confirmation and MT103/PACS008"],
    ]
    lifecycle_table = Table(wrap_cells(lifecycle_data, styles), colWidths=[1*inch, 2.2*inch, 2.8*inch])
    lifecycle_table.setStyle(create_table_style())
    story.append(lifecycle_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("4.2 Payment Status Model", styles['SubSectionHeader']))
    status_data = [
        ["Status", "Description"],
        ["Pending", "Payment created and awaiting compliance validation"],
        ["Validated", "Compliance checks passed, ready for processing"],
        ["Processing", "Payment submitted to selected rail for settlement"],
        ["Confirmed", "Settlement confirmed by receiving institution"],
        ["Completed", "Full lifecycle complete with documentation generated"],
        ["Failed", "Payment failed at any stage with error details"],
        ["Cancelled", "Payment cancelled by sender before processing"],
        ["Refunded", "Payment reversed after successful settlement"],
    ]
    status_table = Table(wrap_cells(status_data, styles), colWidths=[1.5*inch, 4.5*inch])
    status_table.setStyle(create_pay_table_style())
    story.append(status_table)

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. SETTLEMENT RAILS &amp; NETWORKS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePay integrates with all major global payment rails and blockchain networks, "
        "providing unified access through a single API.",
        styles['KoreBody']))
    rails_data = [
        ["Rail", "Region", "Speed", "Message Format"],
        ["SWIFT", "Global", "T+0 (via gpi)", "MT103, PACS008"],
        ["SEPA", "Europe", "T+0 (Instant)", "PACS008 (ISO 20022)"],
        ["FEDWIRE", "United States", "T+0 (same-day)", "Fedwire format"],
        ["ACH", "United States", "T+1", "NACHA format"],
        ["CHAPS", "United Kingdom", "T+0 (same-day)", "CHAPS format"],
        ["RTP", "United States", "T+0 (instant)", "ISO 20022"],
        ["PIX", "Brazil", "T+0 (instant)", "PIX dict"],
        ["KoreBridge", "Global (crypto)", "T+0 (&lt;500ms)", "KoreNet proprietary"],
    ]
    rails_table = Table(wrap_cells(rails_data, styles), colWidths=[1.3*inch, 1.3*inch, 1.3*inch, 2.1*inch])
    rails_table.setStyle(create_table_style())
    story.append(rails_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("5.1 Supported Currencies", styles['SubSectionHeader']))
    story.append(Paragraph(
        "KorePay supports 50+ fiat currencies (EUR, USD, ZAR, GBP, CHF, JPY, AUD, CAD, SGD, "
        "AED, and more) plus cryptocurrency settlement via KoreBridge for BTC, ETH, USDT, USDC, "
        "BNB, SOL, and TRON. Real-time FX conversion is available for all currency pairs through "
        "the integrated FX engine.",
        styles['KoreBody']))

    # Section 6
    story.append(PageBreak())
    story.append(Paragraph("6. KOREPAY X EXTENDED PAYMENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePayX extends the core KorePay platform with advanced payment capabilities for "
        "institutional and high-value transactions.",
        styles['KoreBody']))
    korepax_data = [
        ["Feature", "Description"],
        ["Multi-Party Payments", "Split payments across multiple receivers with configurable ratios"],
        ["Scheduled Payments", "Future-dated and recurring payment scheduling"],
        ["Conditional Payments", "Escrow-backed payments released on condition satisfaction"],
        ["Cross-Chain Payments", "Atomic swaps between fiat and crypto in single transaction"],
        ["Treasury Payments", "High-value institutional payments with multi-signature approval"],
        ["Payroll Batch", "Bulk payroll processing with per-employee currency selection"],
        ["Marketplace Payments", "Platform-level payment splitting for marketplace operators"],
        ["Subscription Payments", "Recurring billing with automatic retry and dunning"],
    ]
    korepax_table = Table(wrap_cells(korepax_data, styles), colWidths=[1.8*inch, 4.2*inch])
    korepax_table.setStyle(create_pay_table_style())
    story.append(korepax_table)

    # Section 7
    story.append(PageBreak())
    story.append(Paragraph("7. MT103 &amp; PACS008 GENERATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePay automatically generates industry-standard MT103 and PACS008 (ISO 20022) messages "
        "for every payment, ensuring compliance with SWIFT standards and enabling seamless "
        "interoperability with the global banking network.",
        styles['KoreBody']))
    story.append(Paragraph("7.1 MT103 Message Fields", styles['SubSectionHeader']))
    mt103_data = [
        ["Field", "Tag", "Description"],
        ["Sender Reference", "F20", "Unique transaction reference from KorePay"],
        ["Value Date/Currency/Amount", "F32A", "Settlement date, currency, and amount"],
        ["Ordering Customer", "F50K", "Sender name, address, account details"],
        ["Beneficiary Customer", "F59", "Receiver name, address, account details"],
        ["Remittance Information", "F70", "Payment reference and description"],
        ["Charges", "F71A", "Charge allocation (SHA/BEN/OUR)"],
    ]
    mt103_table = Table(wrap_cells(mt103_data, styles), colWidths=[1.8*inch, 0.8*inch, 3.4*inch])
    mt103_table.setStyle(create_table_style())
    story.append(mt103_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("7.2 PACS008 (ISO 20022) Structure", styles['SubSectionHeader']))
    pacs_data = [
        ["Element", "Path", "Description"],
        ["Group Header", "GrpHdr", "Message ID, creation date, number of transactions"],
        ["Payment ID", "PmtId", "Instruction ID, End-to-End ID, UETR"],
        ["Settlement Amount", "IntrBkSttlmAmt", "Amount with currency code"],
        ["Instructing Agent", "InstgAgt", "Sender's BIC and institution name"],
        ["Instructed Agent", "InstdAgt", "Receiver's BIC and institution name"],
        ["Debtor", "Dbtr/DbtrAcct", "Sender party and account details"],
        ["Creditor", "Cdtr/CdtrAcct", "Receiver party and account details"],
        ["Remittance Info", "RmtInf", "Structured/unstructured payment details"],
    ]
    pacs_table = Table(wrap_cells(pacs_data, styles), colWidths=[1.5*inch, 1.5*inch, 3*inch])
    pacs_table.setStyle(create_pay_table_style())
    story.append(pacs_table)

    # Section 8
    story.append(PageBreak())
    story.append(Paragraph("8. BATCH PROCESSING &amp; RECONCILIATION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePay supports high-volume batch payment processing and automated reconciliation "
        "across all payment rails.",
        styles['KoreBody']))
    story.append(Paragraph("8.1 Batch Processing", styles['SubSectionHeader']))
    batch_data = [
        ["Feature", "Specification"],
        ["Max Batch Size", "100,000 payments per batch"],
        ["Processing Mode", "Parallel with configurable concurrency"],
        ["Error Handling", "Continue-on-error with per-payment status tracking"],
        ["Scheduling", "Immediate, scheduled, or recurring batch execution"],
        ["Notification", "Webhook callbacks on batch completion"],
        ["Reporting", "Detailed batch report with success/failure breakdown"],
    ]
    batch_table = Table(wrap_cells(batch_data, styles), colWidths=[1.8*inch, 4.2*inch])
    batch_table.setStyle(create_table_style())
    story.append(batch_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("8.2 Reconciliation Engine", styles['SubSectionHeader']))
    recon_data = [
        ["Feature", "Description"],
        ["Auto-Matching", "ML-powered transaction matching across payment rails"],
        ["Exception Handling", "Automated flagging and routing of unmatched transactions"],
        ["Multi-Rail", "Simultaneous reconciliation across SWIFT, SEPA, crypto rails"],
        ["Reporting", "Configurable reconciliation reports with audit trail"],
        ["Real-Time", "Continuous reconciliation with sub-minute matching cycles"],
    ]
    recon_table = Table(wrap_cells(recon_data, styles), colWidths=[1.5*inch, 4.5*inch])
    recon_table.setStyle(create_pay_table_style())
    story.append(recon_table)

    # Section 9
    story.append(PageBreak())
    story.append(Paragraph("9. PAYMENT METHOD MANAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePay provides comprehensive payment method management for both senders and receivers, "
        "supporting bank accounts, cards, crypto wallets, and mobile money.",
        styles['KoreBody']))
    method_data = [
        ["Method Type", "Details", "Verification"],
        ["Bank Account", "IBAN, BBAN, routing/account number", "Micro-deposit or instant verification"],
        ["Debit/Credit Card", "Visa, Mastercard, UnionPay", "3DS2 + tokenization"],
        ["Crypto Wallet", "BTC, ETH, TRON, BSC, Polygon addresses", "Signature verification"],
        ["Mobile Money", "M-Pesa, Airtel Money, MTN MoMo", "OTP verification"],
        ["Digital Wallet", "KoreVault, Apple Pay, Google Pay", "Device attestation"],
    ]
    method_table = Table(wrap_cells(method_data, styles), colWidths=[1.3*inch, 2.5*inch, 2.2*inch])
    method_table.setStyle(create_table_style())
    story.append(method_table)

    # Section 10
    story.append(PageBreak())
    story.append(Paragraph("10. REFUND &amp; DISPUTE RESOLUTION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePay provides full refund and dispute resolution capabilities with automated "
        "processing and compliance-compliant audit trails.",
        styles['KoreBody']))
    refund_data = [
        ["Feature", "Description"],
        ["Full Refund", "Complete reversal of original payment amount"],
        ["Partial Refund", "Configurable partial amount reversal"],
        ["Auto-Refund", "Rule-based automatic refund for qualifying conditions"],
        ["Dispute Filing", "Structured dispute submission with evidence attachment"],
        ["Arbitration", "Automated arbitration workflow with KoreChain evidence"],
        ["Chargeback", "Card network chargeback handling with response automation"],
    ]
    refund_table = Table(wrap_cells(refund_data, styles), colWidths=[1.5*inch, 4.5*inch])
    refund_table.setStyle(create_pay_table_style())
    story.append(refund_table)

    # Section 11
    story.append(PageBreak())
    story.append(Paragraph("11. API REFERENCE &amp; ENDPOINTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    api_data = [
        ["Method", "Endpoint", "Description"],
        ["POST", "/api/v1/payments/initiate", "Initiate a new payment"],
        ["GET", "/api/v1/payments/{id}", "Get payment status and details"],
        ["POST", "/api/v1/payments/{id}/process", "Process a validated payment"],
        ["POST", "/api/v1/payments/{id}/confirm", "Confirm payment settlement"],
        ["POST", "/api/v1/payments/{id}/cancel", "Cancel a pending payment"],
        ["POST", "/api/v1/payments/{id}/refund", "Initiate payment refund"],
        ["POST", "/api/v1/payments/batch", "Create payment batch"],
        ["GET", "/api/v1/payments/batch/{id}/status", "Get batch processing status"],
        ["POST", "/api/v1/payments/{id}/mt103", "Generate MT103 message"],
        ["GET", "/api/v1/payments/reconciliation", "Get reconciliation report"],
        ["POST", "/api/v1/payment-methods", "Add payment method"],
        ["GET", "/api/v1/payment-methods", "List payment methods"],
    ]
    api_table = Table(wrap_cells(api_data, styles), colWidths=[0.7*inch, 2.5*inch, 2.8*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # Section 12
    story.append(PageBreak())
    story.append(Paragraph("12. SECURITY &amp; COMPLIANCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    security_data = [
        ["Control", "Implementation"],
        ["PCI-DSS", "Level 1 certified payment card processing"],
        ["Encryption", "AES-256-GCM at rest, TLS 1.3 + CRYSTALS-Kyber in transit"],
        ["Authentication", "LICK HMAC-SHA256 + multi-factor for high-value"],
        ["Tokenization", "Card and account number tokenization"],
        ["KYC/AML", "Real-time screening via Chainalysis, Elliptic, ComplyAdvantage"],
        ["Sanctions", "OFAC, UN, EU sanctions screening (15-second refresh)"],
        ["FATF Travel Rule", "Automated compliance for cross-border transfers"],
        ["Audit Trail", "Every payment event recorded on KoreChain immutable ledger"],
    ]
    security_table = Table(wrap_cells(security_data, styles), colWidths=[1.5*inch, 4.5*inch])
    security_table.setStyle(create_pay_table_style())
    story.append(security_table)

    # Section 13
    story.append(PageBreak())
    story.append(Paragraph("13. PERFORMANCE &amp; SCALABILITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    perf_data = [
        ["Metric", "Target", "Measured"],
        ["Transaction Throughput", "100,000 TPS", "112,000 TPS (peak)"],
        ["Payment Initiation Latency", "&lt;200ms", "147ms average"],
        ["Settlement Time (SWIFT)", "T+0 via gpi", "Avg 23 minutes (down from 2-5 days)"],
        ["Settlement Time (SEPA)", "T+0 Instant", "&lt;10 seconds"],
        ["Settlement Time (Crypto)", "T+0", "&lt;500ms via KoreBridge"],
        ["Batch Processing", "100K payments/batch", "92K payments in 4.2 minutes"],
        ["Reconciliation Cycle", "&lt;60 seconds", "34 seconds average"],
    ]
    perf_table = Table(wrap_cells(perf_data, styles), colWidths=[2*inch, 2*inch, 2*inch])
    perf_table.setStyle(create_table_style())
    story.append(perf_table)

    # Section 14
    story.append(PageBreak())
    story.append(Paragraph("14. DEPLOYMENT ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    deploy_data = [
        ["Parameter", "Value"],
        ["Container Registry", "korenetsacr.azurecr.io"],
        ["Kubernetes Cluster", "akskoreneet (korenetprod)"],
        ["Namespace", "default"],
        ["Replicas", "5 (auto-scaling to 10)"],
        ["Ingress", "pay.korenet.cloud (TLS/HTTP2)"],
        ["Layer", "Layer 2 - Transaction Processing"],
        ["Dependencies", "KoreRouter, Settlement, KoreChain, Compliance"],
        ["PDF Generation", "Automatic payment confirmation PDFs"],
        ["Disaster Recovery", "DE > CH > US > SG with zero data loss"],
    ]
    deploy_table = Table(wrap_cells(deploy_data, styles), colWidths=[2.2*inch, 3.8*inch])
    deploy_table.setStyle(create_pay_table_style())
    story.append(deploy_table)

    # Section 15
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KorePay unifies the fragmented global payments landscape into a single, powerful gateway "
        "that supports every major payment rail, every currency, and every blockchain network. "
        "With T+0 settlement, automated compliance, and 100,000+ TPS throughput, KorePay "
        "eliminates the complexity of multi-rail payment integration.",
        styles['KoreBody']))

    roadmap_data = [
        ["Phase", "Timeline", "Deliverables"],
        ["Phase 1: Core Gateway", "Completed", "7 fiat rails, crypto bridge, MT103/PACS008"],
        ["Phase 2: KorePayX", "Q2 2026", "Extended payments, multi-party, conditional"],
        ["Phase 3: Global Rails", "Q3 2026", "PIX, UPI, FPS, BACS, additional regional rails"],
        ["Phase 4: AI Routing", "Q4 2026", "ML-optimized rail selection, cost prediction"],
        ["Phase 5: CBDC Payments", "Q1 2027", "Direct CBDC settlement for 15+ digital currencies"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1.5*inch, 1.3*inch, 3.2*inch])
    roadmap_table.setStyle(create_pay_table_style())
    story.append(roadmap_table)

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_korepay_whitepaper()
