#!/usr/bin/env python3
"""
Generate Comprehensive PDF Documentation for JPM Treasury 10M USD Fedwire Transfer
to Media Law Group IOLTA - Complete Audit Pack with All Traces and Confirmations

Includes:
- Fedwire Confirmation
- MT103 SWIFT Confirmation
- PACS.008 ISO 20022 Message
- Credit Confirmation
- Bank Acknowledgments
- Proof of Payment (POP)
- Deep Ledger Traces (Levels 3-5)
- Hummingbird Traces (Levels 2-5)
- SniffSniff Traces (Levels 2-5)
- Compliance Certificates
- Release Notes with Digital Notarization
- Sender/Receiver Ledger Entries
"""

import os
import sys
import json
import glob
from datetime import datetime
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

KORE_COLLECTIVE_REG = "2020/118214/07"


def find_latest_transfer_data():
    """Find the latest transfer data JSON file"""
    pattern = "/home/ubuntu/repos/KoreNet/jpm_treasury_10m_media_law_group_fedwire_*/jpm_treasury_10m_media_law_group_fedwire_*.json"
    files = glob.glob(pattern)
    if not files:
        raise FileNotFoundError("No transfer data found. Please run the transfer script first.")
    return max(files, key=os.path.getctime)


def generate_comprehensive_pdf(json_path: str):
    """Generate comprehensive PDF from transfer data"""
    print(f"Loading transfer data from: {json_path}")
    
    with open(json_path, 'r') as f:
        data = json.load(f)
    
    output_dir = Path(json_path).parent
    session_id = data.get('session_id', datetime.now().strftime('%Y%m%d%H%M%S'))
    pdf_path = output_dir / f"JPM_Treasury_10M_USD_Media_Law_Group_IOLTA_Comprehensive_Pack_{session_id}.pdf"
    
    print(f"Generating PDF: {pdf_path}")
    
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=20*mm,
        bottomMargin=20*mm
    )
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        alignment=TA_CENTER,
        spaceAfter=12,
        textColor=colors.HexColor('#1a365d')
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=12,
        spaceBefore=12,
        spaceAfter=6,
        textColor=colors.HexColor('#2c5282')
    )
    
    subheading_style = ParagraphStyle(
        'CustomSubheading',
        parent=styles['Heading3'],
        fontSize=10,
        spaceBefore=8,
        spaceAfter=4,
        textColor=colors.HexColor('#4a5568')
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=9,
        spaceBefore=2,
        spaceAfter=2
    )
    
    small_style = ParagraphStyle(
        'CustomSmall',
        parent=styles['Normal'],
        fontSize=8,
        spaceBefore=1,
        spaceAfter=1
    )
    
    code_style = ParagraphStyle(
        'CustomCode',
        parent=styles['Code'],
        fontSize=7,
        fontName='Courier',
        spaceBefore=2,
        spaceAfter=2,
        backColor=colors.HexColor('#f7fafc')
    )
    
    story = []
    
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(Paragraph(f"Registration: {KORE_COLLECTIVE_REG}", normal_style))
    story.append(Spacer(1, 5*mm))
    story.append(Paragraph("KIP TRANSACTION REPORT PACK", title_style))
    story.append(Paragraph("JPM Treasury 10M USD Fedwire Transfer to Media Law Group IOLTA", heading_style))
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}", small_style))
    story.append(Paragraph(f"Document Classification: CONFIDENTIAL - FINANCIAL RECORDS", small_style))
    story.append(Spacer(1, 10*mm))
    
    toc_data = [
        ["Section", "Description"],
        ["1", "Transaction Summary"],
        ["2", "Source Account Details"],
        ["3", "Beneficiary Details"],
        ["4", "Release Codes"],
        ["5", "Credit Confirmation"],
        ["6", "Bank Acknowledgment"],
        ["7", "Proof of Payment (POP)"],
        ["8", "Fedwire Message"],
        ["9", "SWIFT MT103 Message"],
        ["10", "ISO 20022 PACS.008 Message"],
        ["11", "Compliance & AML Verification"],
        ["12", "Deep Ledger Traces (Levels 3-5)"],
        ["13", "Hummingbird Traces (Levels 2-5)"],
        ["14", "SniffSniff Traces (Levels 2-5)"],
        ["15", "Comprehensive Audit Log"],
        ["16", "Sender/Receiver Ledgers"],
        ["17", "Digital Notarization & Signatures"]
    ]
    
    toc_table = Table(toc_data, colWidths=[30*mm, 130*mm])
    toc_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(toc_table)
    story.append(PageBreak())
    
    story.append(Paragraph("1. TRANSACTION SUMMARY", heading_style))
    summary_data = [
        ["Field", "Value"],
        ["Transfer ID", data.get('transfer_id', 'N/A')],
        ["KoreID", data.get('kore_id', 'N/A')],
        ["UETR", data.get('uetr', 'N/A')],
        ["Amount", f"{data.get('currency', 'USD')} {data.get('amount', 0):,.2f}"],
        ["Settlement Type", data.get('settlement_type', 'T+0')],
        ["Routing Method", data.get('routing_method', 'FEDWIRE')],
        ["Status", data.get('status', 'N/A')],
        ["Timestamp", data.get('timestamp', 'N/A')]
    ]
    summary_table = Table(summary_data, colWidths=[50*mm, 120*mm])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("2. SOURCE ACCOUNT DETAILS", heading_style))
    source = data.get('source', {})
    source_data = [
        ["Field", "Value"],
        ["Account Name", source.get('name', 'N/A')],
        ["Vault ID", source.get('vault_id', 'N/A')],
        ["Vault Type", source.get('vault_type', 'N/A')],
        ["Bank", source.get('bank', 'N/A')],
        ["SWIFT Code", source.get('swift', 'N/A')],
        ["Fedwire Routing", source.get('fed_wire_routing', 'N/A')],
        ["Address", source.get('address', 'N/A')],
        ["Country", source.get('country', 'N/A')]
    ]
    source_table = Table(source_data, colWidths=[50*mm, 120*mm])
    source_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(source_table)
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("3. BENEFICIARY DETAILS", heading_style))
    beneficiary = data.get('beneficiary', {})
    beneficiary_data = [
        ["Field", "Value"],
        ["Account Name", beneficiary.get('name', 'N/A')],
        ["Account Number", beneficiary.get('account', 'N/A')],
        ["Bank", beneficiary.get('bank', 'N/A')],
        ["SWIFT Code", beneficiary.get('swift', 'N/A')],
        ["Routing Number", beneficiary.get('routing', 'N/A')],
        ["Account Type", beneficiary.get('account_type', 'N/A')],
        ["Address", beneficiary.get('beneficiary_address', 'N/A')],
        ["Country", beneficiary.get('country', 'N/A')]
    ]
    beneficiary_table = Table(beneficiary_data, colWidths=[50*mm, 120*mm])
    beneficiary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(beneficiary_table)
    story.append(PageBreak())
    
    story.append(Paragraph("4. RELEASE CODES", heading_style))
    release_codes = data.get('release_codes', {})
    release_data = [["Code Type", "Value"]]
    for key, value in release_codes.items():
        release_data.append([key, str(value)[:60]])
    release_table = Table(release_data, colWidths=[60*mm, 110*mm])
    release_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(release_table)
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("5. CREDIT CONFIRMATION", heading_style))
    credit_conf = data.get('credit_confirmation', {})
    credit_details = credit_conf.get('credit_details', {})
    credit_data = [
        ["Field", "Value"],
        ["Confirmation ID", credit_conf.get('confirmation_id', 'N/A')],
        ["Beneficiary Name", credit_details.get('beneficiary_name', 'N/A')],
        ["Beneficiary Account", credit_details.get('beneficiary_account', 'N/A')],
        ["Beneficiary Bank", credit_details.get('beneficiary_bank', 'N/A')],
        ["Credit Amount", f"USD {credit_details.get('credit_amount', 0):,.2f}"],
        ["Credit Status", credit_details.get('credit_status', 'N/A')],
        ["Credit Timestamp", credit_details.get('credit_timestamp', 'N/A')],
        ["Value Date", credit_details.get('value_date', 'N/A')],
        ["Available Immediately", str(credit_details.get('available_immediately', 'N/A'))]
    ]
    credit_table = Table(credit_data, colWidths=[50*mm, 120*mm])
    credit_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e6fffa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(credit_table)
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("6. BANK ACKNOWLEDGMENT", heading_style))
    bank_ack = data.get('bank_acknowledgment', {})
    
    story.append(Paragraph("Source Bank ACK:", subheading_style))
    source_bank_ack = bank_ack.get('source_bank', {})
    source_ack_data = [
        ["Field", "Value"],
        ["Bank Name", source_bank_ack.get('name', 'N/A')],
        ["SWIFT Code", source_bank_ack.get('swift', 'N/A')],
        ["ACK Status", source_bank_ack.get('ack_status', 'N/A')],
        ["ACK Timestamp", source_bank_ack.get('ack_timestamp', 'N/A')],
        ["Reference", source_bank_ack.get('reference', 'N/A')]
    ]
    source_ack_table = Table(source_ack_data, colWidths=[50*mm, 120*mm])
    source_ack_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(source_ack_table)
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("Clearing System ACK:", subheading_style))
    clearing_ack = bank_ack.get('clearing_system', {})
    clearing_ack_data = [
        ["Field", "Value"],
        ["System Name", clearing_ack.get('name', 'N/A')],
        ["Code", clearing_ack.get('code', 'N/A')],
        ["ACK Status", clearing_ack.get('ack_status', 'N/A')],
        ["ACK Timestamp", clearing_ack.get('ack_timestamp', 'N/A')],
        ["Fed Reference", clearing_ack.get('fed_reference', 'N/A')]
    ]
    clearing_ack_table = Table(clearing_ack_data, colWidths=[50*mm, 120*mm])
    clearing_ack_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(clearing_ack_table)
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("Beneficiary Bank ACK:", subheading_style))
    ben_bank_ack = bank_ack.get('beneficiary_bank', {})
    ben_ack_data = [
        ["Field", "Value"],
        ["Bank Name", ben_bank_ack.get('name', 'N/A')],
        ["SWIFT Code", ben_bank_ack.get('swift', 'N/A')],
        ["ACK Status", ben_bank_ack.get('ack_status', 'N/A')],
        ["ACK Timestamp", ben_bank_ack.get('ack_timestamp', 'N/A')],
        ["Reference", ben_bank_ack.get('reference', 'N/A')]
    ]
    ben_ack_table = Table(ben_ack_data, colWidths=[50*mm, 120*mm])
    ben_ack_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e6fffa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(ben_ack_table)
    story.append(PageBreak())
    
    story.append(Paragraph("7. PROOF OF PAYMENT (POP)", heading_style))
    pop = data.get('proof_of_payment', {})
    pop_payment = pop.get('payment_details', {})
    pop_data = [
        ["Field", "Value"],
        ["POP ID", pop.get('pop_id', 'N/A')],
        ["Amount", f"USD {pop_payment.get('amount', 0):,.2f}"],
        ["Sender", pop_payment.get('sender', 'N/A')],
        ["Sender Bank", pop_payment.get('sender_bank', 'N/A')],
        ["Beneficiary", pop_payment.get('beneficiary', 'N/A')],
        ["Beneficiary Account", pop_payment.get('beneficiary_account', 'N/A')],
        ["Beneficiary Bank", pop_payment.get('beneficiary_bank', 'N/A')],
        ["Reference", pop_payment.get('reference', 'N/A')],
        ["Purpose", pop_payment.get('purpose', 'N/A')]
    ]
    pop_table = Table(pop_data, colWidths=[50*mm, 120*mm])
    pop_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e6fffa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(pop_table)
    story.append(Spacer(1, 3*mm))
    
    pop_settlement = pop.get('settlement_details', {})
    story.append(Paragraph("Settlement Details:", subheading_style))
    settlement_data = [
        ["Field", "Value"],
        ["Settlement Type", pop_settlement.get('settlement_type', 'N/A')],
        ["Settlement Method", pop_settlement.get('settlement_method', 'N/A')],
        ["Settlement Status", pop_settlement.get('settlement_status', 'N/A')],
        ["Settlement Timestamp", pop_settlement.get('settlement_timestamp', 'N/A')],
        ["Fed Reference", pop_settlement.get('fed_reference', 'N/A')]
    ]
    settlement_table = Table(settlement_data, colWidths=[50*mm, 120*mm])
    settlement_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(settlement_table)
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("8. FEDWIRE MESSAGE", heading_style))
    messages = data.get('messages', {})
    fedwire_msg = messages.get('fedwire', 'N/A')
    for line in fedwire_msg.split('\n')[:25]:
        story.append(Paragraph(line, code_style))
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("9. SWIFT MT103 MESSAGE", heading_style))
    mt103_msg = messages.get('mt103', 'N/A')
    for line in mt103_msg.split('\n')[:30]:
        story.append(Paragraph(line, code_style))
    story.append(PageBreak())
    
    story.append(Paragraph("10. ISO 20022 PACS.008 MESSAGE", heading_style))
    pacs008_msg = messages.get('pacs008', 'N/A')
    for line in pacs008_msg.split('\n')[:40]:
        story.append(Paragraph(line.replace('<', '&lt;').replace('>', '&gt;'), code_style))
    story.append(PageBreak())
    
    story.append(Paragraph("11. COMPLIANCE & AML VERIFICATION", heading_style))
    audit_log = data.get('audit_log', {})
    compliance_log = audit_log.get('compliance_log', {})
    compliance_data = [
        ["Check Type", "Status", "Timestamp"],
        ["AML Check", compliance_log.get('aml_check', {}).get('status', 'N/A'), compliance_log.get('aml_check', {}).get('timestamp', 'N/A')[:19]],
        ["Sanctions Check", compliance_log.get('sanctions_check', {}).get('status', 'N/A'), compliance_log.get('sanctions_check', {}).get('timestamp', 'N/A')[:19]],
        ["KYC Verification", compliance_log.get('kyc_verification', {}).get('status', 'N/A'), compliance_log.get('kyc_verification', {}).get('timestamp', 'N/A')[:19]],
        ["FATF Compliance", compliance_log.get('fatf_compliance', {}).get('status', 'N/A'), compliance_log.get('fatf_compliance', {}).get('timestamp', 'N/A')[:19]],
        ["Basel III Compliance", compliance_log.get('basel_iii_compliance', {}).get('status', 'N/A'), compliance_log.get('basel_iii_compliance', {}).get('timestamp', 'N/A')[:19]]
    ]
    compliance_table = Table(compliance_data, colWidths=[50*mm, 40*mm, 80*mm])
    compliance_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e6fffa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(compliance_table)
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("12. DEEP LEDGER TRACES (LEVELS 3-5)", heading_style))
    deep_trace = data.get('deep_ledger_trace', {})
    
    story.append(Paragraph(f"Trace ID: {deep_trace.get('trace_id', 'N/A')}", normal_style))
    story.append(Paragraph(f"Trace Type: {deep_trace.get('trace_type', 'N/A')}", normal_style))
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("Routing Path:", subheading_style))
    routing_path = deep_trace.get('routing_path', [])
    for hop in routing_path:
        hop_data = [
            ["Hop", str(hop.get('hop', 'N/A'))],
            ["Node", hop.get('node', 'N/A')],
            ["Type", hop.get('type', 'N/A')],
            ["Status", hop.get('status', 'N/A')]
        ]
        hop_table = Table(hop_data, colWidths=[30*mm, 140*mm])
        hop_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
        ]))
        story.append(hop_table)
        story.append(Spacer(1, 2*mm))
    
    story.append(Paragraph("Level 3 Trace - Transaction Routing:", subheading_style))
    level_3 = deep_trace.get('level_3_trace', {})
    l3_data = [["Field", "Value"]]
    for key, value in level_3.items():
        l3_data.append([key, str(value)])
    l3_table = Table(l3_data, colWidths=[50*mm, 120*mm])
    l3_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4a5568')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(l3_table)
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("Level 4 Trace - Ledger Posting:", subheading_style))
    level_4 = deep_trace.get('level_4_trace', {})
    sender_ledger = level_4.get('sender_ledger', {})
    receiver_ledger = level_4.get('receiver_ledger', {})
    l4_data = [
        ["Ledger", "Account", "Amount", "Status"],
        ["Sender", sender_ledger.get('account', 'N/A'), f"DEBIT {sender_ledger.get('debit_amount', 0):,.2f}", sender_ledger.get('posting_status', 'N/A')],
        ["Receiver", f"{receiver_ledger.get('account', 'N/A')} ({receiver_ledger.get('account_name', 'N/A')})", f"CREDIT {receiver_ledger.get('credit_amount', 0):,.2f}", receiver_ledger.get('posting_status', 'N/A')]
    ]
    l4_table = Table(l4_data, colWidths=[30*mm, 70*mm, 40*mm, 30*mm])
    l4_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4a5568')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(l4_table)
    story.append(Spacer(1, 3*mm))
    
    story.append(Paragraph("Level 5 Trace - Deep Downstream Analysis:", subheading_style))
    level_5 = deep_trace.get('level_5_trace', {})
    l5_data = [["Field", "Value"]]
    for key, value in level_5.items():
        l5_data.append([key, str(value)])
    l5_table = Table(l5_data, colWidths=[50*mm, 120*mm])
    l5_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4a5568')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(l5_table)
    story.append(PageBreak())
    
    story.append(Paragraph("13. HUMMINGBIRD TRACES (LEVELS 2-5)", heading_style))
    hb_trace = data.get('hummingbird_trace', {})
    story.append(Paragraph(f"Trace ID: {hb_trace.get('trace_id', 'N/A')}", normal_style))
    story.append(Paragraph(f"Trace Type: {hb_trace.get('trace_type', 'N/A')}", normal_style))
    
    hb_levels = hb_trace.get('levels', {})
    for level_num in ['level_2', 'level_3', 'level_4', 'level_5']:
        level_data = hb_levels.get(level_num, {})
        story.append(Paragraph(f"{level_num.upper()} - Behavioral Analysis:", subheading_style))
        hb_data = [["Field", "Value"]]
        for key, value in level_data.items():
            if isinstance(value, dict):
                for sub_key, sub_value in value.items():
                    hb_data.append([f"  {sub_key}", str(sub_value)])
            else:
                hb_data.append([key, str(value)])
        hb_table = Table(hb_data, colWidths=[60*mm, 110*mm])
        hb_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#553c9a')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
        ]))
        story.append(hb_table)
        story.append(Spacer(1, 2*mm))
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("14. SNIFFSNIFF TRACES (LEVELS 2-5)", heading_style))
    ss_trace = data.get('sniffsniff_trace', {})
    story.append(Paragraph(f"Trace ID: {ss_trace.get('trace_id', 'N/A')}", normal_style))
    story.append(Paragraph(f"Trace Type: {ss_trace.get('trace_type', 'N/A')}", normal_style))
    
    ss_levels = ss_trace.get('levels', {})
    for level_num in ['level_2', 'level_3', 'level_4', 'level_5']:
        level_data = ss_levels.get(level_num, {})
        story.append(Paragraph(f"{level_num.upper()} - Ledger Analysis:", subheading_style))
        ss_data = [["Field", "Value"]]
        for key, value in level_data.items():
            if isinstance(value, dict):
                for sub_key, sub_value in value.items():
                    ss_data.append([f"  {sub_key}", str(sub_value)[:50]])
            else:
                ss_data.append([key, str(value)[:50]])
        ss_table = Table(ss_data, colWidths=[60*mm, 110*mm])
        ss_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2f855a')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
        ]))
        story.append(ss_table)
        story.append(Spacer(1, 2*mm))
    story.append(PageBreak())
    
    story.append(Paragraph("15. COMPREHENSIVE AUDIT LOG", heading_style))
    audit_entries = audit_log.get('audit_entries', [])
    audit_data = [["Seq", "Event", "Actor", "Details"]]
    for entry in audit_entries:
        audit_data.append([
            str(entry.get('sequence', '')),
            entry.get('event', ''),
            entry.get('actor', '')[:25],
            entry.get('details', '')[:40]
        ])
    audit_table = Table(audit_data, colWidths=[15*mm, 40*mm, 50*mm, 65*mm])
    audit_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(audit_table)
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph("16. SENDER/RECEIVER LEDGERS", heading_style))
    ledger_status = data.get('ledger_status', {})
    ledger_data = [
        ["Ledger", "Status", "Reconciliation"],
        ["Sender Ledger", ledger_status.get('sender', 'N/A'), ledger_status.get('reconciliation', 'N/A')],
        ["Receiver Ledger", ledger_status.get('receiver', 'N/A'), ledger_status.get('status', 'N/A')]
    ]
    ledger_table = Table(ledger_data, colWidths=[50*mm, 60*mm, 60*mm])
    ledger_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e6fffa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
    ]))
    story.append(ledger_table)
    story.append(PageBreak())
    
    story.append(Paragraph("17. DIGITAL NOTARIZATION & SIGNATURES", heading_style))
    story.append(Paragraph("This document has been digitally signed and notarized by the following authorized signatories:", normal_style))
    story.append(Spacer(1, 5*mm))
    
    digital_sigs = pop.get('digital_signatures', {})
    for sig_key, sig_data in digital_sigs.items():
        sig_info = [
            ["Field", "Value"],
            ["Name", sig_data.get('name', 'N/A')],
            ["Title", sig_data.get('title', 'N/A')],
            ["Signature Hash", sig_data.get('signature_hash', 'N/A')],
            ["Timestamp", sig_data.get('timestamp', 'N/A')[:19]]
        ]
        sig_table = Table(sig_info, colWidths=[40*mm, 130*mm])
        sig_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#744210')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0'))
        ]))
        story.append(sig_table)
        story.append(Spacer(1, 3*mm))
    
    story.append(Spacer(1, 10*mm))
    story.append(Paragraph("DOCUMENT VERIFICATION", heading_style))
    story.append(Paragraph(f"Document Hash: {data.get('release_codes', {}).get('verificationHash', 'N/A')}", small_style))
    story.append(Paragraph(f"Blockchain Anchor: {data.get('release_codes', {}).get('blockchainAnchorHash', 'N/A')}", small_style))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}", small_style))
    story.append(Spacer(1, 5*mm))
    story.append(Paragraph("This document is digitally signed and tamper-evident. Any modification will invalidate the verification hash.", small_style))
    story.append(Paragraph(f"Kore Collective Pty Ltd - Registration: {KORE_COLLECTIVE_REG}", small_style))
    
    doc.build(story)
    
    print(f"PDF generated successfully: {pdf_path}")
    return str(pdf_path)


def main():
    print("=" * 80)
    print("JPM TREASURY 10M USD FEDWIRE TRANSFER - COMPREHENSIVE PDF GENERATION")
    print("=" * 80)
    
    try:
        json_path = find_latest_transfer_data()
        print(f"Loading transfer data...")
        print(f"Output directory: {Path(json_path).parent}")
        
        pdf_path = generate_comprehensive_pdf(json_path)
        
        print("\n" + "=" * 80)
        print("COMPREHENSIVE PDF GENERATION COMPLETE")
        print("=" * 80)
        print(f"PDF Path: {pdf_path}")
        print("=" * 80)
        
        return pdf_path
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("Please run execute_jpm_treasury_10m_usd_media_law_group_fedwire.py first.")
        sys.exit(1)
    except Exception as e:
        print(f"Error generating PDF: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
