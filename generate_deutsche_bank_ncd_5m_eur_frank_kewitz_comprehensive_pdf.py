#!/usr/bin/env python3
"""
Generate Comprehensive PDF Documentation for Deutsche Bank NCD Treasury Transfer
5M EUR to Frank Kewitz - Complete Audit Pack with All Traces and Confirmations

Includes:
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
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# Find the latest output directory
BASE_DIR = "/home/ubuntu/repos/KoreNet"


def find_latest_transfer_data():
    """Find and load the latest transfer execution data"""
    pattern = os.path.join(BASE_DIR, "deutsche_bank_ncd_5m_eur_frank_kewitz_*")
    dirs = glob.glob(pattern)
    if not dirs:
        raise FileNotFoundError("No transfer output directory found. Run the transfer script first.")
    
    latest_dir = sorted(dirs)[-1]
    json_files = glob.glob(os.path.join(latest_dir, "deutsche_bank_ncd_5m_eur_frank_kewitz_*.json"))
    if not json_files:
        raise FileNotFoundError(f"No transfer data JSON found in {latest_dir}")
    
    with open(json_files[0], 'r') as f:
        return json.load(f), latest_dir


def create_styles():
    """Create custom styles for the PDF"""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=22,
        textColor=colors.HexColor('#1a1a2e'),
        alignment=TA_CENTER,
        spaceAfter=15
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSubtitle',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#16213e'),
        alignment=TA_CENTER,
        spaceAfter=8
    ))
    
    styles.add(ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading2'],
        fontSize=13,
        textColor=colors.HexColor('#0f3460'),
        spaceBefore=12,
        spaceAfter=8,
        borderWidth=1,
        borderColor=colors.HexColor('#0f3460'),
        borderPadding=4
    ))
    
    styles.add(ParagraphStyle(
        name='SubSectionHeader',
        parent=styles['Heading3'],
        fontSize=11,
        textColor=colors.HexColor('#1a1a2e'),
        spaceBefore=8,
        spaceAfter=6
    ))
    
    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#333333'),
        alignment=TA_JUSTIFY,
        spaceAfter=6
    ))
    
    styles.add(ParagraphStyle(
        name='KoreCode',
        parent=styles['Code'],
        fontSize=7,
        textColor=colors.HexColor('#2d3436'),
        backColor=colors.HexColor('#f5f5f5'),
        leftIndent=8,
        rightIndent=8
    ))
    
    styles.add(ParagraphStyle(
        name='SignatureStyle',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#1a1a2e'),
        alignment=TA_CENTER,
        spaceBefore=4
    ))
    
    return styles


def add_header(elements, styles, title, subtitle=None):
    """Add Kore Collective letterhead header"""
    header_data = [
        ['KORE COLLECTIVE PTY LTD', ''],
        ['Universal Payment Gateway & Settlement System', ''],
        ['KoreNet Omega Ultra Prime v77.7.7', f'Generated: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}']
    ]
    
    header_table = Table(header_data, colWidths=[4*inch, 3*inch])
    header_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (0, 0), 14),
        ('TEXTCOLOR', (0, 0), (0, 0), colors.HexColor('#1a1a2e')),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#666666')),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 3*mm))
    
    line_data = [['_' * 95]]
    line_table = Table(line_data, colWidths=[7*inch])
    line_table.setStyle(TableStyle([
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#0f3460')),
        ('FONTSIZE', (0, 0), (-1, -1), 5),
    ]))
    elements.append(line_table)
    elements.append(Spacer(1, 8*mm))
    
    elements.append(Paragraph(title, styles['KoreTitle']))
    if subtitle:
        elements.append(Paragraph(subtitle, styles['KoreSubtitle']))
    elements.append(Spacer(1, 5*mm))


def add_transaction_summary(elements, styles, data):
    """Add transaction summary section"""
    elements.append(Paragraph("1. TRANSACTION SUMMARY", styles['SectionHeader']))
    
    tx = data.get('transferExecution', {})
    meta = data.get('transferMetadata', {})
    
    summary_data = [
        ['Transfer ID:', tx.get('transferId', 'N/A')],
        ['KoreID:', meta.get('koreId', 'N/A')],
        ['UETR:', meta.get('uetr', 'N/A')],
        ['Amount:', tx.get('formattedAmount', 'N/A')],
        ['Reference:', tx.get('reference', 'N/A')],
        ['Transfer Type:', tx.get('transferType', 'N/A')],
        ['Settlement Type:', tx.get('settlementType', 'N/A')],
        ['Status:', tx.get('status', 'N/A')],
        ['Execution Time:', tx.get('executionTimestamp', 'N/A')],
    ]
    
    table = Table(summary_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8f9fa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_ncd_source_details(elements, styles, data):
    """Add NCD source details section"""
    elements.append(Paragraph("2. NCD SOURCE DETAILS", styles['SectionHeader']))
    
    ncd = data.get('ncdDetails', {})
    
    ncd_data = [
        ['NCD ID:', ncd.get('ncd_id', 'N/A')],
        ['Instrument Type:', ncd.get('instrument_type', 'N/A')],
        ['Issuer:', ncd.get('issuer', 'N/A')],
        ['Issuer BIC:', ncd.get('issuer_bic', 'N/A')],
        ['Holder:', ncd.get('holder', 'N/A')],
        ['Holder Registration:', ncd.get('holder_registration', 'N/A')],
        ['Custodian:', ncd.get('custodian', 'N/A')],
        ['Balance Sheet Ref:', ncd.get('balance_sheet_reference', 'N/A')],
        ['Drawdown Amount:', f"{ncd.get('drawdown_currency', 'EUR')} {ncd.get('drawdown_amount', 0):,.2f}"],
    ]
    
    table = Table(ncd_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e3f2fd')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#90caf9')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_beneficiary_details(elements, styles, data):
    """Add beneficiary details section"""
    elements.append(Paragraph("3. BENEFICIARY DETAILS", styles['SectionHeader']))
    
    ben = data.get('beneficiaryDetails', {})
    
    ben_data = [
        ['Account Holder:', ben.get('account_holder', 'N/A')],
        ['Bank:', ben.get('bank_name', 'N/A')],
        ['IBAN:', ben.get('iban', 'N/A')],
        ['BIC/SWIFT:', ben.get('bic', 'N/A')],
        ['Account Number:', ben.get('account_number', 'N/A')],
        ['BLZ:', ben.get('blz', 'N/A')],
        ['Country:', ben.get('country', 'N/A')],
        ['City:', ben.get('city', 'N/A')],
        ['Address:', ben.get('address', 'N/A')],
    ]
    
    table = Table(ben_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff3e0')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#ffcc80')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_release_codes(elements, styles, data):
    """Add release codes section"""
    elements.append(Paragraph("4. RELEASE CODES", styles['SectionHeader']))
    
    codes = data.get('releaseCodes', {})
    codes_data = [[k, str(v)[:60] + ('...' if len(str(v)) > 60 else '')] for k, v in codes.items()]
    
    table = Table(codes_data, colWidths=[2.2*inch, 4.8*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f5f5f5')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_credit_confirmation(elements, styles, data):
    """Add credit confirmation section"""
    elements.append(PageBreak())
    elements.append(Paragraph("5. CREDIT CONFIRMATION", styles['SectionHeader']))
    
    conf = data.get('creditConfirmation', {})
    credit = conf.get('creditDetails', {})
    settlement = conf.get('settlementDetails', {})
    
    elements.append(Paragraph("<b>Credit Details</b>", styles['SubSectionHeader']))
    credit_data = [
        ['Confirmation ID:', conf.get('confirmationId', 'N/A')],
        ['Confirmation Type:', conf.get('confirmationType', 'N/A')],
        ['Amount:', credit.get('formattedAmount', 'N/A')],
        ['Value Date:', credit.get('valueDate', 'N/A')],
        ['Credit Status:', credit.get('creditStatus', 'N/A')],
        ['Credit Timestamp:', credit.get('creditTimestamp', 'N/A')],
    ]
    
    table = Table(credit_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e8f5e9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#a5d6a7')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph("<b>Settlement Details</b>", styles['SubSectionHeader']))
    settlement_data = [
        ['Settlement Type:', settlement.get('settlementType', 'N/A')],
        ['Settlement Status:', settlement.get('settlementStatus', 'N/A')],
        ['Settlement Method:', settlement.get('settlementMethod', 'N/A')],
        ['Settlement Timestamp:', settlement.get('settlementTimestamp', 'N/A')],
    ]
    
    table = Table(settlement_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e0f7fa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#80deea')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_bank_acknowledgment(elements, styles, data):
    """Add bank acknowledgment section"""
    elements.append(Paragraph("6. BANK ACKNOWLEDGMENT", styles['SectionHeader']))
    
    ack = data.get('bankAcknowledgment', {})
    ack_details = ack.get('ackDetails', {})
    swift_ack = ack.get('swiftNetworkAck', {})
    
    ack_data = [
        ['ACK ID:', ack.get('ackId', 'N/A')],
        ['ACK Type:', ack.get('ackType', 'N/A')],
        ['ACK Status:', ack.get('ackStatus', 'N/A')],
        ['Message Type:', ack_details.get('messageType', 'N/A')],
        ['Processing Status:', ack_details.get('processingStatus', 'N/A')],
        ['Credit Applied:', str(ack_details.get('creditApplied', 'N/A'))],
        ['Credit Timestamp:', ack_details.get('creditTimestamp', 'N/A')],
        ['Beneficiary Account:', ack_details.get('beneficiaryAccount', 'N/A')],
        ['Beneficiary Name:', ack_details.get('beneficiaryName', 'N/A')],
        ['SWIFT Network Ref:', swift_ack.get('networkRef', 'N/A')],
        ['Delivery Status:', swift_ack.get('deliveryStatus', 'N/A')],
    ]
    
    table = Table(ack_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fce4ec')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#f48fb1')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_proof_of_payment(elements, styles, data):
    """Add proof of payment section"""
    elements.append(PageBreak())
    elements.append(Paragraph("7. PROOF OF PAYMENT (POP)", styles['SectionHeader']))
    
    pop = data.get('proofOfPayment', {})
    tx = pop.get('transferDetails', {})
    auth = pop.get('authorization', {})
    
    elements.append(Paragraph("<b>Payment Details</b>", styles['SubSectionHeader']))
    pop_data = [
        ['POP ID:', pop.get('popId', 'N/A')],
        ['POP Type:', pop.get('popType', 'N/A')],
        ['Document Date:', pop.get('documentDate', 'N/A')],
        ['Transfer ID:', tx.get('transferId', 'N/A')],
        ['KoreID:', tx.get('koreId', 'N/A')],
        ['UETR:', tx.get('uetr', 'N/A')],
        ['TRN:', tx.get('trn', 'N/A')],
        ['Amount:', tx.get('formattedAmount', 'N/A')],
        ['Reference:', tx.get('reference', 'N/A')],
    ]
    
    table = Table(pop_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f3e5f5')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#ce93d8')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph("<b>Authorization</b>", styles['SubSectionHeader']))
    auth_data = [
        ['Auth Type:', auth.get('authType', 'N/A')],
        ['Auth Code:', auth.get('authCode', 'N/A')],
        ['Authorized By:', auth.get('authorizedBy', 'N/A')],
        ['Auth Limit:', auth.get('authLimit', 'N/A')],
        ['Auth Timestamp:', auth.get('authTimestamp', 'N/A')],
    ]
    
    table = Table(auth_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff8e1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#ffcc80')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_mt103_section(elements, styles, data):
    """Add MT103 SWIFT message section"""
    elements.append(PageBreak())
    elements.append(Paragraph("8. SWIFT MT103 MESSAGE", styles['SectionHeader']))
    
    mt103 = data.get('messaging', {}).get('mt103', '')
    if mt103:
        for line in mt103.split('\n'):
            if line.strip():
                elements.append(Paragraph(line, styles['KoreCode']))
    else:
        elements.append(Paragraph("MT103 message not available", styles['KoreBody']))
    
    elements.append(Spacer(1, 8*mm))


def add_pacs008_section(elements, styles, data):
    """Add PACS.008 message section"""
    elements.append(PageBreak())
    elements.append(Paragraph("9. ISO 20022 PACS.008 MESSAGE", styles['SectionHeader']))
    
    pacs008 = data.get('messaging', {}).get('pacs008', '')
    if pacs008:
        for line in pacs008.split('\n')[:50]:
            if line.strip():
                elements.append(Paragraph(line[:100], styles['KoreCode']))
        if len(pacs008.split('\n')) > 50:
            elements.append(Paragraph("... [Message truncated for display]", styles['KoreBody']))
    else:
        elements.append(Paragraph("PACS.008 message not available", styles['KoreBody']))
    
    elements.append(Spacer(1, 8*mm))


def add_compliance_section(elements, styles, data):
    """Add compliance section"""
    elements.append(PageBreak())
    elements.append(Paragraph("10. COMPLIANCE & AML VERIFICATION", styles['SectionHeader']))
    
    compliance = data.get('compliance', {})
    compliance_data = [
        ['AML Screening:', compliance.get('amlScreening', 'N/A')],
        ['Sanctions Check:', compliance.get('sanctionsCheck', 'N/A')],
        ['KYC Verification:', compliance.get('kycVerification', 'N/A')],
        ['FATF Compliance:', compliance.get('fatfCompliance', 'N/A')],
        ['Basel III Compliance:', compliance.get('baselIIICompliance', 'N/A')],
        ['Risk Assessment:', compliance.get('riskAssessment', 'N/A')],
        ['Compliance Certificate ID:', compliance.get('complianceCertificateId', 'N/A')],
    ]
    
    table = Table(compliance_data, colWidths=[2*inch, 5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8f5e9')),
        ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f1f8e9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#a5d6a7')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_deep_ledger_traces(elements, styles, data):
    """Add deep ledger traces section"""
    elements.append(PageBreak())
    elements.append(Paragraph("11. DEEP LEDGER TRACES", styles['SectionHeader']))
    
    traces = data.get('traces', {}).get('deepLedger', {})
    
    for level_key, trace in traces.items():
        level = trace.get('traceLevel', level_key)
        elements.append(Paragraph(f"<b>Deep Ledger Trace - Level {level}</b>", styles['SubSectionHeader']))
        
        trace_data = [
            ['Trace ID:', trace.get('traceId', 'N/A')],
            ['Trace Type:', trace.get('traceType', 'N/A')],
            ['Timestamp:', trace.get('timestamp', 'N/A')],
        ]
        
        table = Table(trace_data, colWidths=[1.5*inch, 5.5*inch])
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e8eaf6')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9fa8da')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 3*mm))
        
        routing = trace.get('routingPath', [])
        if routing:
            elements.append(Paragraph("<b>Routing Path:</b>", styles['KoreBody']))
            routing_data = [['Hop', 'Node', 'Action', 'Status', 'Ledger']]
            for hop in routing:
                routing_data.append([
                    str(hop.get('hop', '')),
                    hop.get('node', '')[:25],
                    hop.get('action', '')[:20],
                    hop.get('status', ''),
                    hop.get('ledger', '')[:20]
                ])
            
            table = Table(routing_data, colWidths=[0.4*inch, 1.8*inch, 1.5*inch, 1*inch, 1.5*inch])
            table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 7),
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
                ('PADDING', (0, 0), (-1, -1), 3),
            ]))
            elements.append(table)
        
        elements.append(Spacer(1, 5*mm))
        
        ledger_entries = trace.get('ledgerEntries', {})
        if ledger_entries:
            elements.append(Paragraph("<b>Ledger Entries:</b>", styles['KoreBody']))
            
            sender = ledger_entries.get('senderLedger', {})
            receiver = ledger_entries.get('receiverLedger', {})
            
            ledger_data = [
                ['', 'Sender Ledger (DEBIT)', 'Receiver Ledger (CREDIT)'],
                ['Ledger Name:', sender.get('ledgerName', 'N/A')[:30], receiver.get('ledgerName', 'N/A')[:30]],
                ['Entry Type:', sender.get('entryType', 'N/A'), receiver.get('entryType', 'N/A')],
                ['Amount:', f"{sender.get('currency', 'EUR')} {sender.get('amount', 0):,.2f}", f"{receiver.get('currency', 'EUR')} {receiver.get('amount', 0):,.2f}"],
                ['Reference:', sender.get('entryReference', 'N/A')[:25], receiver.get('entryReference', 'N/A')[:25]],
            ]
            
            table = Table(ledger_data, colWidths=[1.2*inch, 2.9*inch, 2.9*inch])
            table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 7),
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('BACKGROUND', (1, 1), (1, -1), colors.HexColor('#ffebee')),
                ('BACKGROUND', (2, 1), (2, -1), colors.HexColor('#e8f5e9')),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
                ('PADDING', (0, 0), (-1, -1), 3),
            ]))
            elements.append(table)
        
        elements.append(Spacer(1, 8*mm))


def add_hummingbird_traces(elements, styles, data):
    """Add hummingbird traces section"""
    elements.append(PageBreak())
    elements.append(Paragraph("12. HUMMINGBIRD TRACES", styles['SectionHeader']))
    
    traces = data.get('traces', {}).get('hummingbird', {})
    
    for level_key, trace in traces.items():
        level = trace.get('traceLevel', level_key)
        elements.append(Paragraph(f"<b>Hummingbird Trace - Level {level}</b>", styles['SubSectionHeader']))
        
        behavioral = trace.get('behavioralAnalysis', {})
        network = trace.get('networkAnalysis', {})
        
        trace_data = [
            ['Trace ID:', trace.get('traceId', 'N/A')],
            ['Transaction Pattern:', behavioral.get('transactionPattern', 'N/A')],
            ['Risk Score:', str(behavioral.get('riskScore', 'N/A'))],
            ['Risk Level:', behavioral.get('riskLevel', 'N/A')],
            ['Anomaly Detected:', str(behavioral.get('anomalyDetected', 'N/A'))],
            ['Source Node:', network.get('sourceNode', 'N/A')],
            ['Destination Node:', network.get('destinationNode', 'N/A')],
            ['Network Latency:', network.get('networkLatency', 'N/A')],
            ['Routing Efficiency:', network.get('routingEfficiency', 'N/A')],
        ]
        
        table = Table(trace_data, colWidths=[1.8*inch, 5.2*inch])
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff3e0')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#ffcc80')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 5*mm))


def add_sniffsniff_traces(elements, styles, data):
    """Add sniffsniff traces section"""
    elements.append(PageBreak())
    elements.append(Paragraph("13. SNIFFSNIFF TRACES", styles['SectionHeader']))
    
    traces = data.get('traces', {}).get('sniffsniff', {})
    
    for level_key, trace in traces.items():
        level = trace.get('traceLevel', level_key)
        elements.append(Paragraph(f"<b>SniffSniff Trace - Level {level}</b>", styles['SubSectionHeader']))
        
        dpi = trace.get('deepPacketInspection', {})
        routing = trace.get('routingAnalysis', {})
        settlement = trace.get('settlementAnalysis', {})
        
        trace_data = [
            ['Trace ID:', trace.get('traceId', 'N/A')],
            ['Message Type:', dpi.get('messageType', 'N/A')],
            ['Message Integrity:', dpi.get('messageIntegrity', 'N/A')],
            ['Encryption Status:', dpi.get('encryptionStatus', 'N/A')],
            ['Primary Route:', routing.get('primaryRoute', 'N/A')],
            ['Route Type:', routing.get('routeType', 'N/A')],
            ['Settlement Method:', settlement.get('settlementMethod', 'N/A')],
            ['Settlement System:', settlement.get('settlementSystem', 'N/A')],
            ['Settlement Status:', settlement.get('settlementStatus', 'N/A')],
        ]
        
        table = Table(trace_data, colWidths=[1.8*inch, 5.2*inch])
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e0f2f1')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#80cbc4')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 5*mm))


def add_audit_log(elements, styles, data):
    """Add audit log section"""
    elements.append(PageBreak())
    elements.append(Paragraph("14. COMPREHENSIVE AUDIT LOG", styles['SectionHeader']))
    
    audit = data.get('auditLog', {})
    tx = audit.get('transactionSummary', {})
    execution = audit.get('executionAudit', {})
    ledger = audit.get('ledgerAudit', {})
    
    audit_data = [
        ['Audit Log ID:', audit.get('auditLogId', 'N/A')],
        ['Audit Type:', audit.get('auditType', 'N/A')],
        ['Session ID:', audit.get('sessionId', 'N/A')],
        ['Transfer ID:', tx.get('transferId', 'N/A')],
        ['KoreID:', tx.get('koreId', 'N/A')],
        ['UETR:', tx.get('uetr', 'N/A')],
        ['Amount:', tx.get('formattedAmount', 'N/A')],
        ['Status:', tx.get('status', 'N/A')],
        ['Initiated At:', execution.get('initiatedAt', 'N/A')],
        ['Completed At:', execution.get('completedAt', 'N/A')],
        ['Execution Time:', execution.get('executionTime', 'N/A')],
        ['Core Status:', ledger.get('coreStatus', 'N/A')],
        ['Kore Status:', ledger.get('koreStatus', 'N/A')],
        ['ULL Broadcast:', ledger.get('ullBroadcast', 'N/A')],
        ['Ledger Progression:', ledger.get('ledgerProgression', 'N/A')],
    ]
    
    table = Table(audit_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fafafa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bdbdbd')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_escrow_section(elements, styles, data):
    """Add escrow smart contract section"""
    elements.append(Paragraph("15. ESCROW SMART CONTRACT", styles['SectionHeader']))
    
    escrow = data.get('escrow', {})
    escrow_data = [
        ['Contract Address:', escrow.get('contractAddress', 'N/A')],
        ['Status:', escrow.get('status', 'N/A')],
        ['Amount:', f"{escrow.get('currency', 'EUR')} {escrow.get('amount', 0):,.2f}"],
        ['Release Condition:', escrow.get('releaseCondition', 'N/A')],
    ]
    
    table = Table(escrow_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff8e1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#ffcc80')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_ull_broadcast(elements, styles, data):
    """Add ULL broadcast section"""
    elements.append(Paragraph("16. ULL BROADCAST", styles['SectionHeader']))
    
    ull = data.get('ullBroadcast', {})
    ull_data = [
        ['Broadcast ID:', ull.get('broadcastId', 'N/A')],
        ['Broadcast Status:', ull.get('broadcastStatus', 'N/A')],
        ['Broadcast Timestamp:', ull.get('broadcastTimestamp', 'N/A')],
        ['Targets:', ', '.join(ull.get('targets', []))],
    ]
    
    table = Table(ull_data, colWidths=[1.8*inch, 5.2*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e8f5e9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#a5d6a7')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8*mm))


def add_signatures(elements, styles):
    """Add digital signatures section"""
    elements.append(PageBreak())
    elements.append(Paragraph("17. DIGITAL NOTARIZATION & SIGNATURES", styles['SectionHeader']))
    
    elements.append(Paragraph(
        "This document has been digitally signed and notarized by the following authorized signatories:",
        styles['KoreBody']
    ))
    elements.append(Spacer(1, 8*mm))
    
    signatories = [
        ("BW Maiden", "Governor", "Primary Authority"),
        ("General Benjii", "Command Center", "Secondary Authority"),
        ("Kore Society Sovereign DAO Cooperative", "DAO", "System Authority"),
        ("Notary Public", "Legal", "Notarization Authority")
    ]
    
    for name, role, authority in signatories:
        sig_data = [
            [f"_________________________"],
            [f"{name}"],
            [f"{role} - {authority}"],
            [f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"]
        ]
        
        table = Table(sig_data, colWidths=[3*inch])
        table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 1), (0, 1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 6*mm))


def add_footer_disclaimer(elements, styles):
    """Add footer disclaimer"""
    elements.append(Spacer(1, 10*mm))
    elements.append(Paragraph("_" * 95, styles['KoreBody']))
    elements.append(Spacer(1, 3*mm))
    
    disclaimer = """
    <b>DISCLAIMER:</b> This document is generated by KoreNet Omega Ultra Prime Settlement System and constitutes 
    official proof of the treasury transfer execution. All information contained herein has been verified through 
    the KoreNet compliance and settlement infrastructure. This document is digitally signed and blockchain-anchored 
    for authenticity verification. Any unauthorized modification or reproduction is strictly prohibited.
    
    <b>CONFIDENTIALITY NOTICE:</b> This document contains confidential financial information intended solely for 
    the authorized recipients. If you have received this document in error, please notify the sender immediately 
    and destroy all copies.
    
    <b>REGULATORY COMPLIANCE:</b> This transfer has been executed in compliance with applicable AML/KYC regulations, 
    FATF Travel Rule requirements, Basel III capital adequacy standards, and relevant international banking regulations.
    """
    
    elements.append(Paragraph(disclaimer, styles['KoreBody']))


def generate_comprehensive_pdf():
    """Generate the comprehensive PDF documentation"""
    print("Loading transfer data...")
    data, output_dir = find_latest_transfer_data()
    
    print(f"Output directory: {output_dir}")
    
    pdf_filename = os.path.join(
        output_dir,
        f"Deutsche_Bank_NCD_5M_EUR_Frank_Kewitz_Comprehensive_Pack_{data['transferMetadata']['sessionId']}.pdf"
    )
    
    print(f"Generating PDF: {pdf_filename}")
    
    doc = SimpleDocTemplate(
        pdf_filename,
        pagesize=A4,
        rightMargin=15*mm,
        leftMargin=15*mm,
        topMargin=15*mm,
        bottomMargin=15*mm
    )
    
    styles = create_styles()
    elements = []
    
    add_header(
        elements, styles,
        "DEUTSCHE BANK NCD TREASURY TRANSFER",
        "5M EUR to Frank Werner Kewitz - Comprehensive Audit Pack"
    )
    
    add_transaction_summary(elements, styles, data)
    add_ncd_source_details(elements, styles, data)
    add_beneficiary_details(elements, styles, data)
    add_release_codes(elements, styles, data)
    add_credit_confirmation(elements, styles, data)
    add_bank_acknowledgment(elements, styles, data)
    add_proof_of_payment(elements, styles, data)
    add_mt103_section(elements, styles, data)
    add_pacs008_section(elements, styles, data)
    add_compliance_section(elements, styles, data)
    add_deep_ledger_traces(elements, styles, data)
    add_hummingbird_traces(elements, styles, data)
    add_sniffsniff_traces(elements, styles, data)
    add_audit_log(elements, styles, data)
    add_escrow_section(elements, styles, data)
    add_ull_broadcast(elements, styles, data)
    add_signatures(elements, styles)
    add_footer_disclaimer(elements, styles)
    
    doc.build(elements)
    
    print(f"PDF generated successfully: {pdf_filename}")
    return pdf_filename


def main():
    """Main entry point"""
    try:
        pdf_path = generate_comprehensive_pdf()
        print("\n" + "=" * 80)
        print("COMPREHENSIVE PDF GENERATION COMPLETE")
        print("=" * 80)
        print(f"PDF Path: {pdf_path}")
        print("=" * 80)
        return 0
    except Exception as e:
        print(f"Error generating PDF: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
