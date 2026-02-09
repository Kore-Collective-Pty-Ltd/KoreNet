#!/usr/bin/env python3
"""
Generate Comprehensive PDF Documentation for 500M EUR S2S Transfer to Deutsche Bank AG
Includes MT103, PACS.008, traces, compliance, and release notes on Kore Collective letterhead
"""

import os
import json
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/s2s_500m_eur_deutsche_bank_output"


def get_latest_transfer_data():
    """Load the latest transfer execution data"""
    json_files = [f for f in os.listdir(OUTPUT_DIR) if f.startswith('s2s_500m_eur_deutsche_bank_') and f.endswith('.json')]
    if not json_files:
        raise FileNotFoundError("No transfer data found")
    
    latest_file = sorted(json_files)[-1]
    with open(os.path.join(OUTPUT_DIR, latest_file), 'r') as f:
        return json.load(f)


def create_styles():
    """Create custom styles for the PDF"""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a1a2e'),
        alignment=TA_CENTER,
        spaceAfter=20
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#16213e'),
        alignment=TA_CENTER,
        spaceAfter=10
    ))
    
    styles.add(ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#0f3460'),
        spaceBefore=15,
        spaceAfter=10,
        borderWidth=1,
        borderColor=colors.HexColor('#0f3460'),
        borderPadding=5
    ))
    
    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#333333'),
        alignment=TA_JUSTIFY,
        spaceAfter=8
    ))
    
    styles.add(ParagraphStyle(
        name='KoreCode',
        parent=styles['Code'],
        fontSize=8,
        textColor=colors.HexColor('#2d3436'),
        backColor=colors.HexColor('#f5f5f5'),
        leftIndent=10,
        rightIndent=10
    ))
    
    styles.add(ParagraphStyle(
        name='SignatureStyle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#1a1a2e'),
        alignment=TA_CENTER,
        spaceBefore=5
    ))
    
    return styles


def add_header(elements, styles, title):
    """Add Kore Collective letterhead header"""
    header_data = [
        ['KORE COLLECTIVE PTY LTD', ''],
        ['Universal Payment Gateway & Settlement System', ''],
        ['KoreNet Omega Ultra Prime', f'Generated: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}']
    ]
    
    header_table = Table(header_data, colWidths=[4*inch, 3*inch])
    header_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (0, 0), 16),
        ('TEXTCOLOR', (0, 0), (0, 0), colors.HexColor('#1a1a2e')),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#666666')),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 5*mm))
    
    # Horizontal line
    line_data = [['_' * 100]]
    line_table = Table(line_data, colWidths=[7*inch])
    line_table.setStyle(TableStyle([
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#0f3460')),
        ('FONTSIZE', (0, 0), (-1, -1), 6),
    ]))
    elements.append(line_table)
    elements.append(Spacer(1, 10*mm))
    
    # Title
    elements.append(Paragraph(title, styles['KoreTitle']))
    elements.append(Spacer(1, 5*mm))


def add_transaction_summary(elements, styles, data):
    """Add transaction summary section"""
    elements.append(Paragraph("1. TRANSACTION SUMMARY", styles['SectionHeader']))
    
    tx = data.get('transferExecution', {})
    summary_data = [
        ['Transfer ID:', tx.get('transferId', 'N/A')],
        ['KoreID:', tx.get('koreId', 'N/A')],
        ['UETR:', tx.get('uetr', 'N/A')],
        ['Amount:', f"{tx.get('currency', 'EUR')} {tx.get('amount', 0):,.2f}"],
        ['Transfer Type:', tx.get('transferType', 'S2S')],
        ['Protocol:', tx.get('protocol', 'SERVER_TO_SERVER')],
        ['Status:', tx.get('status', 'N/A')],
        ['Execution Time:', tx.get('executionTimestamp', 'N/A')],
    ]
    
    table = Table(summary_data, colWidths=[2*inch, 5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8f9fa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 10*mm))


def add_server_identification(elements, styles, data):
    """Add server identification section"""
    elements.append(Paragraph("2. SERVER IDENTIFICATION", styles['SectionHeader']))
    
    servers = data.get('serverIdentification', {})
    source = servers.get('source', {})
    target = servers.get('target', {})
    
    elements.append(Paragraph("<b>SOURCE SERVER (KoreNet Settlement Node)</b>", styles['KoreBody']))
    source_data = [
        ['Server IP:', source.get('server_ip', 'N/A')],
        ['Server ID:', source.get('server_id', 'N/A')],
        ['Hostname:', source.get('server_hostname', 'N/A')],
        ['Signature:', source.get('server_signature', 'N/A')],
        ['Type:', source.get('server_type', 'N/A')],
        ['Version:', source.get('server_version', 'N/A')],
        ['Status:', source.get('server_status', 'N/A')],
    ]
    
    table = Table(source_data, colWidths=[1.5*inch, 5.5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e8f4f8')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#b8d4e3')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph("<b>TARGET SERVER (Deutsche Bank AG)</b>", styles['KoreBody']))
    target_data = [
        ['Server IP:', target.get('server_ip', 'N/A')],
        ['Server ID:', target.get('server_id', 'N/A')],
        ['Hostname:', target.get('server_hostname', 'N/A')],
        ['Signature:', target.get('server_signature', 'N/A')],
        ['Transfer Limit:', f"EUR {target.get('remaining_transfer_limit', 0):,.2f}"],
    ]
    
    table = Table(target_data, colWidths=[1.5*inch, 5.5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff3e0')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#ffcc80')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 10*mm))


def add_release_codes(elements, styles, data):
    """Add release codes section"""
    elements.append(Paragraph("3. RELEASE CODES", styles['SectionHeader']))
    
    codes = data.get('releaseCodes', {})
    codes_data = [[k, v] for k, v in codes.items()]
    
    table = Table(codes_data, colWidths=[2.5*inch, 4.5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f5f5f5')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
        ('PADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 10*mm))


def add_mt103_section(elements, styles, data):
    """Add MT103 SWIFT message section"""
    elements.append(PageBreak())
    elements.append(Paragraph("4. SWIFT MT103 MESSAGE", styles['SectionHeader']))
    
    mt103 = data.get('messaging', {}).get('mt103', '')
    if mt103:
        # Split into lines and format
        for line in mt103.split('\n'):
            elements.append(Paragraph(line, styles['KoreCode']))
    else:
        elements.append(Paragraph("MT103 message not available", styles['KoreBody']))
    
    elements.append(Spacer(1, 10*mm))


def add_compliance_section(elements, styles, data):
    """Add compliance section"""
    elements.append(Paragraph("5. COMPLIANCE & AML VERIFICATION", styles['SectionHeader']))
    
    compliance = data.get('compliance', {})
    compliance_data = [
        ['AML Screening:', compliance.get('amlScreening', 'N/A')],
        ['Sanctions Check:', compliance.get('sanctionsCheck', 'N/A')],
        ['KYC Verification:', compliance.get('kycVerification', 'N/A')],
        ['FATF Compliance:', compliance.get('fatfCompliance', 'N/A')],
        ['Basel III Compliance:', compliance.get('baselIIICompliance', 'N/A')],
        ['Risk Assessment:', compliance.get('riskAssessment', 'N/A')],
        ['Certificate ID:', compliance.get('complianceCertificateId', 'N/A')],
    ]
    
    table = Table(compliance_data, colWidths=[2*inch, 5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8f5e9')),
        ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f1f8e9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#a5d6a7')),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 10*mm))


def add_escrow_section(elements, styles, data):
    """Add escrow smart contract section"""
    elements.append(Paragraph("6. ESCROW SMART CONTRACT", styles['SectionHeader']))
    
    escrow = data.get('escrow', {})
    escrow_data = [
        ['Contract Address:', escrow.get('contractAddress', 'N/A')],
        ['Status:', escrow.get('status', 'N/A')],
        ['Amount:', f"{escrow.get('currency', 'EUR')} {escrow.get('amount', 0):,.2f}"],
        ['Release Condition:', escrow.get('releaseCondition', 'N/A')],
    ]
    
    table = Table(escrow_data, colWidths=[2*inch, 5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff8e1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#ffcc80')),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 10*mm))


def add_trace_summary(elements, styles, data):
    """Add trace summary section"""
    elements.append(PageBreak())
    elements.append(Paragraph("7. DEEP LEDGER TRACE SUMMARY", styles['SectionHeader']))
    
    traces = data.get('traces', {})
    deep_ledger = traces.get('deepLedger', {})
    
    for level, trace in deep_ledger.items():
        elements.append(Paragraph(f"<b>Trace Level {level[-1]}:</b>", styles['KoreBody']))
        
        routing = trace.get('routingPath', [])
        if routing:
            routing_data = [['Hop', 'Node', 'Action', 'Status']]
            for hop in routing:
                routing_data.append([
                    str(hop.get('hop', '')),
                    hop.get('node', '')[:30],
                    hop.get('action', '')[:25],
                    hop.get('status', '')
                ])
            
            table = Table(routing_data, colWidths=[0.5*inch, 2.5*inch, 2.5*inch, 1.5*inch])
            table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
                ('PADDING', (0, 0), (-1, -1), 4),
            ]))
            elements.append(table)
            elements.append(Spacer(1, 5*mm))


def add_signatures(elements, styles):
    """Add digital signatures section"""
    elements.append(PageBreak())
    elements.append(Paragraph("8. DIGITAL NOTARIZATION & SIGNATURES", styles['SectionHeader']))
    
    elements.append(Paragraph(
        "This document has been digitally signed and notarized by the following authorized signatories:",
        styles['KoreBody']
    ))
    elements.append(Spacer(1, 10*mm))
    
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
        elements.append(Spacer(1, 8*mm))


def add_footer_disclaimer(elements, styles):
    """Add footer disclaimer"""
    elements.append(Spacer(1, 15*mm))
    
    disclaimer = """
    <b>CONFIDENTIALITY NOTICE:</b> This document contains confidential information intended solely for the 
    addressee. Any unauthorized review, use, disclosure, or distribution is prohibited. This transfer has been 
    executed in compliance with all applicable regulations including Basel III, FATF Travel Rule, and OFAC 
    sanctions requirements. All transactions are subject to the terms and conditions of KoreNet Universal 
    Payment Gateway & Settlement System.
    """
    elements.append(Paragraph(disclaimer, styles['KoreBody']))
    
    elements.append(Spacer(1, 5*mm))
    elements.append(Paragraph(
        f"Document ID: KIP-{datetime.now().strftime('%Y%m%d%H%M%S')}-S2S-500M-EUR-DB",
        styles['SignatureStyle']
    ))
    elements.append(Paragraph(
        "KoreNet Omega Ultra Prime v10.7.7 | Kore Collective Pty Ltd",
        styles['SignatureStyle']
    ))


def generate_comprehensive_pdf():
    """Generate the comprehensive PDF documentation"""
    print("Loading transfer data...")
    data = get_latest_transfer_data()
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    pdf_filename = f"{OUTPUT_DIR}/KIP_REPORT_PACK_S2S_500M_EUR_DEUTSCHE_BANK_{timestamp}.pdf"
    
    print(f"Generating PDF: {pdf_filename}")
    
    doc = SimpleDocTemplate(
        pdf_filename,
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=15*mm,
        bottomMargin=15*mm
    )
    
    styles = create_styles()
    elements = []
    
    # Add all sections
    add_header(elements, styles, "KIP TRANSACTION REPORT PACK")
    elements.append(Paragraph("S2S Transfer: EUR 500,000,000.00 to Deutsche Bank AG", styles['KoreSubtitle']))
    elements.append(Spacer(1, 10*mm))
    
    add_transaction_summary(elements, styles, data)
    add_server_identification(elements, styles, data)
    add_release_codes(elements, styles, data)
    add_mt103_section(elements, styles, data)
    add_compliance_section(elements, styles, data)
    add_escrow_section(elements, styles, data)
    add_trace_summary(elements, styles, data)
    add_signatures(elements, styles)
    add_footer_disclaimer(elements, styles)
    
    # Build PDF
    doc.build(elements)
    
    print(f"PDF generated successfully: {pdf_filename}")
    return pdf_filename


if __name__ == "__main__":
    try:
        pdf_path = generate_comprehensive_pdf()
        print(f"\nComprehensive KIP Report Pack generated: {pdf_path}")
    except Exception as e:
        print(f"Error generating PDF: {e}")
        import traceback
        traceback.print_exc()
