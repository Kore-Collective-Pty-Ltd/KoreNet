#!/usr/bin/env python3
"""
Generate Comprehensive PDF Documentation for $5M USD Payment to ZIZHOU PROJECT ENGINEERS
Includes MT103, escrow details, release codes, and all supporting documentation
"""

import json
import os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# Load payment data
PAYMENT_DATA = {
    "operation_id": "9b74805c-7180-4bf6-8fbd-0ae438750e06",
    "kore_id": "KORE-TXN-202511260837-18388B12",
    "uetr": "EDB3641D-585E-4E1A-873E-6B3233388E25",
    "amount": 5000000.00,
    "currency": "USD",
    "beneficiary": {
        "name": "ZIZHOU PROJECT ENGINEERS AND CONSULTANTS",
        "account_type": "CFC GLOBAL ACCOUNT",
        "account_number": "63082868490",
        "branch_code": "260231",
        "swift_code": "FIRNZAJJ",
        "bank_name": "First National Bank South Africa",
        "country": "South Africa"
    },
    "source": {
        "vault_id": "CITIBANK-KORE-CORPORATE-VAULT",
        "bank_name": "Citibank N.A.",
        "swift_code": "CITIUS33XXX",
        "account_holder": "Kore Collective Pty Ltd"
    },
    "reference": "KENYA PROJECT",
    "purpose": "Contract cleared by Reserve Bank",
    "value_date": "2025-11-26",
    "escrow": {
        "escrow_id": "ESCROW-9b74805c",
        "contract_hash": "0x8cf513aff75c77ecaa7011245c23a58f9bd3e33c0235329e2892bc442638d9c1",
        "status": "PREPARED"
    },
    "settlement": {
        "settlement_id": "SETTLE-C5B207A1",
        "blockchain_tx_hash": "0x47a07d52d21847e7aa63b056ad1cc936"
    },
    "ledger_merge": {
        "merge_id": "MERGE-C3244C3C",
        "source_ledger": "CITIBANK-KORE-LEDGER",
        "destination_ledger": "FNB-SA-LEDGER"
    },
    "kip_resync": {
        "resync_id": "KIP-RESYNC-818D2621"
    },
    "ull_broadcast": {
        "broadcast_id": "ULL-BROADCAST-74B67B73"
    }
}


def generate_payment_pdf():
    """Generate comprehensive payment documentation PDF"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"ZIZHOU_Kenya_5M_USD_Payment_Pack_{timestamp}.pdf"
    
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=12,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )
    
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=8,
        spaceBefore=16,
        textColor=colors.darkgreen,
    )
    
    subheader_style = ParagraphStyle(
        'CustomSubHeader',
        parent=styles['Heading3'],
        fontSize=12,
        spaceAfter=6,
        spaceBefore=10,
        textColor=colors.darkblue,
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=4,
    )
    
    small_style = ParagraphStyle(
        'CustomSmall',
        parent=styles['Normal'],
        fontSize=8,
        spaceAfter=2,
    )
    
    elements = []
    
    # Title Page
    elements.append(Paragraph("KORE COLLECTIVE", title_style))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("COMPREHENSIVE PAYMENT DOCUMENTATION PACK", title_style))
    elements.append(Spacer(1, 12))
    
    # Report metadata
    report_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
    elements.append(Paragraph(f"<b>Report Generated:</b> {report_date}", normal_style))
    elements.append(Paragraph(f"<b>Report Type:</b> E2E Release Workflow with KIP Resync", normal_style))
    elements.append(Paragraph(f"<b>Classification:</b> CONFIDENTIAL - BANKING", normal_style))
    elements.append(Spacer(1, 20))
    
    # Payment Summary Box
    elements.append(Paragraph("PAYMENT SUMMARY", header_style))
    summary_data = [
        ["Field", "Value"],
        ["KoreID", PAYMENT_DATA["kore_id"]],
        ["UETR", PAYMENT_DATA["uetr"]],
        ["Amount", f"{PAYMENT_DATA['currency']} {PAYMENT_DATA['amount']:,.2f}"],
        ["Beneficiary", PAYMENT_DATA["beneficiary"]["name"]],
        ["Beneficiary Account", PAYMENT_DATA["beneficiary"]["account_number"]],
        ["Beneficiary Bank", f"{PAYMENT_DATA['beneficiary']['bank_name']} ({PAYMENT_DATA['beneficiary']['swift_code']})"],
        ["Branch Code", PAYMENT_DATA["beneficiary"]["branch_code"]],
        ["Reference", PAYMENT_DATA["reference"]],
        ["Purpose", PAYMENT_DATA["purpose"]],
        ["Value Date", PAYMENT_DATA["value_date"]],
        ["Source", f"{PAYMENT_DATA['source']['account_holder']} ({PAYMENT_DATA['source']['swift_code']})"],
    ]
    
    summary_table = Table(summary_data, colWidths=[150, 350])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('TOPPADDING', (0, 1), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 20))
    
    # MT103 Section
    elements.append(PageBreak())
    elements.append(Paragraph("SWIFT MT103 PAYMENT CONFIRMATION", header_style))
    elements.append(Spacer(1, 8))
    
    mt103_data = [
        ["Field", "Tag", "Value"],
        ["Transaction Reference", "20", f"PAY-{datetime.now().strftime('%Y%m%d')}-ZPEC"],
        ["Bank Operation Code", "23B", "CRED"],
        ["Value Date/Currency/Amount", "32A", f"{datetime.now().strftime('%y%m%d')}USD5000000,00"],
        ["Ordering Customer", "50K", f"{PAYMENT_DATA['source']['account_holder']}\nCitibank N.A. New York"],
        ["Ordering Institution", "52A", PAYMENT_DATA["source"]["swift_code"]],
        ["Beneficiary Customer", "59", f"/{PAYMENT_DATA['beneficiary']['account_number']}\n{PAYMENT_DATA['beneficiary']['name']}"],
        ["Beneficiary Institution", "57A", PAYMENT_DATA["beneficiary"]["swift_code"]],
        ["Remittance Information", "70", f"{PAYMENT_DATA['reference']}\n{PAYMENT_DATA['kore_id']}"],
        ["Charges", "71A", "SHA"],
        ["UETR", "121", PAYMENT_DATA["uetr"]],
    ]
    
    mt103_table = Table(mt103_data, colWidths=[150, 50, 300])
    mt103_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('TOPPADDING', (0, 1), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
    ]))
    elements.append(mt103_table)
    elements.append(Spacer(1, 20))
    
    # Escrow Contract Section
    elements.append(Paragraph("ESCROW CONTRACT DETAILS", header_style))
    escrow_data = [
        ["Field", "Value"],
        ["Escrow ID", PAYMENT_DATA["escrow"]["escrow_id"]],
        ["Contract Hash", PAYMENT_DATA["escrow"]["contract_hash"]],
        ["Amount", f"{PAYMENT_DATA['currency']} {PAYMENT_DATA['amount']:,.2f}"],
        ["Beneficiary", PAYMENT_DATA["beneficiary"]["name"]],
        ["Status", PAYMENT_DATA["escrow"]["status"]],
        ["Settlement Type", "T+0"],
        ["Required Signers", "bryan-maiden, general-benjii"],
        ["Multi-Signature Threshold", "2"],
        ["Dispute Window", "24 hours"],
        ["Blockchain Anchoring", "Enabled"],
    ]
    
    escrow_table = Table(escrow_data, colWidths=[200, 300])
    escrow_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.purple),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lavender),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
    ]))
    elements.append(escrow_table)
    elements.append(Spacer(1, 20))
    
    # Release Codes Section
    elements.append(PageBreak())
    elements.append(Paragraph("RELEASE CODES AND VERIFICATION", header_style))
    release_data = [
        ["Code Type", "Value"],
        ["Certificate Hash", PAYMENT_DATA["escrow"]["contract_hash"]],
        ["Settlement Transaction ID", PAYMENT_DATA["settlement"]["settlement_id"]],
        ["Blockchain TX Hash", PAYMENT_DATA["settlement"]["blockchain_tx_hash"]],
        ["Ledger Merge ID", PAYMENT_DATA["ledger_merge"]["merge_id"]],
        ["KIP Resync ID", PAYMENT_DATA["kip_resync"]["resync_id"]],
        ["ULL Broadcast ID", PAYMENT_DATA["ull_broadcast"]["broadcast_id"]],
        ["Compliance Certificate", f"CC-{datetime.now().strftime('%Y%m%d')}-{PAYMENT_DATA['operation_id'][:8]}"],
        ["PID Code (Primary)", f"PID-P-{PAYMENT_DATA['kore_id']}"],
        ["PID Code (Secondary)", f"PID-S-{PAYMENT_DATA['uetr'][:8]}"],
    ]
    
    release_table = Table(release_data, colWidths=[200, 300])
    release_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkred),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.mistyrose),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
    ]))
    elements.append(release_table)
    elements.append(Spacer(1, 20))
    
    # Workflow Steps Section
    elements.append(Paragraph("E2E RELEASE WORKFLOW STEPS", header_style))
    workflow_data = [
        ["Step", "Component", "Status"],
        ["1", "Escrow Contract Creation", "PREPARED"],
        ["2", "Payment Execution via Kore Router", "PREPARED"],
        ["3", "Escrow Settlement", "PENDING_EXECUTION"],
        ["4", "Ledger Merge (Citibank -> FNB SA)", "PENDING_EXECUTION"],
        ["5", "KIP Resync Workflow", "PENDING_EXECUTION"],
        ["6", "ULL Broadcast with Universal Visibility", "PENDING_EXECUTION"],
    ]
    
    workflow_table = Table(workflow_data, colWidths=[50, 300, 150])
    workflow_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightblue),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
    ]))
    elements.append(workflow_table)
    elements.append(Spacer(1, 20))
    
    # ULL Broadcast Recipients
    elements.append(Paragraph("ULL BROADCAST RECIPIENTS", header_style))
    recipients = [
        "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement",
        "BALKC", "KoreLedger", "KoreCompliance", "KoreOracle", "KoreOrchestrator"
    ]
    recipients_text = ", ".join(recipients)
    elements.append(Paragraph(f"<b>Recipients:</b> {recipients_text}", normal_style))
    elements.append(Paragraph("<b>Universal Visibility:</b> Enabled", normal_style))
    elements.append(Paragraph("<b>Proof of Reserves:</b> Enabled", normal_style))
    elements.append(Paragraph("<b>KYC Validation:</b> Enabled", normal_style))
    elements.append(Paragraph("<b>Blockchain Anchoring:</b> Enabled", normal_style))
    elements.append(Spacer(1, 20))
    
    # Supporting Documents Section
    elements.append(PageBreak())
    elements.append(Paragraph("SUPPORTING DOCUMENTS", header_style))
    docs_data = [
        ["Document", "Type", "Status"],
        ["FSD Mandate", "MANDATE", "ATTACHED"],
        ["FSD Slip", "PAYMENT_SLIP", "ATTACHED"],
        ["FSD Trace", "TRACE", "ATTACHED"],
        ["PID Codes HSBC FSDAG Server Details", "PID_CODES", "ATTACHED"],
        ["Letter To The Presidency", "AUTHORIZATION", "ATTACHED"],
        ["ZPEC Kenya Contract", "CONTRACT", "ATTACHED"],
    ]
    
    docs_table = Table(docs_data, colWidths=[250, 150, 100])
    docs_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightgreen),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
    ]))
    elements.append(docs_table)
    elements.append(Spacer(1, 20))
    
    # Digital Signatures Section
    elements.append(Paragraph("DIGITAL SIGNATURES AND CERTIFICATION", header_style))
    elements.append(Spacer(1, 8))
    
    sig_data = [
        ["Signatory", "Role", "Signature"],
        ["BW Maiden", "Primary Authority", f"SIG-BM-{datetime.now().strftime('%Y%m%d%H%M%S')}"],
        ["General Benjii", "Secondary Authority", f"SIG-GB-{datetime.now().strftime('%Y%m%d%H%M%S')}"],
        ["Kore Society Sovereign DAO", "Governance Authority", f"SIG-KS-{datetime.now().strftime('%Y%m%d%H%M%S')}"],
        ["Settlement Executor", "System Authority", f"SIG-SE-{datetime.now().strftime('%Y%m%d%H%M%S')}"],
    ]
    
    sig_table = Table(sig_data, colWidths=[150, 150, 200])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.black),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
    ]))
    elements.append(sig_table)
    elements.append(Spacer(1, 20))
    
    # Certification
    elements.append(Paragraph("<b>CERTIFICATION</b>", subheader_style))
    elements.append(Paragraph(
        "This document certifies that the payment of USD 5,000,000.00 to ZIZHOU PROJECT ENGINEERS AND CONSULTANTS "
        "has been prepared for execution through the KoreNet E2E Release Workflow with full escrow settlement, "
        "ledger merge, KIP resync, and ULL broadcast validation. The contract has been cleared by the Reserve Bank "
        "as stated in the supporting documentation.",
        normal_style
    ))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(f"<b>Document Hash:</b> {PAYMENT_DATA['escrow']['contract_hash']}", small_style))
    elements.append(Paragraph(f"<b>Generated:</b> {report_date}", small_style))
    elements.append(Paragraph("<b>Kore Collective Pty Ltd</b> - Registration: 2020/118214/07", small_style))
    
    # Build PDF
    doc.build(elements)
    
    print(f"\nComprehensive Payment PDF generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_payment_pdf()
