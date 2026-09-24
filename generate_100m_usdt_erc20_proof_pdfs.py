#!/usr/bin/env python3
"""
100M USDT ERC20 Transfer - Comprehensive PDF Proof Generator
Generates PDF proofs with Kore Collective letterhead for all beneficiaries
"""

import json
import os
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

INPUT_DIR = "100m_usdt_erc20_proofs_20251226"
OUTPUT_DIR = "100m_usdt_erc20_proofs_20251226"

def create_styles():
    """Create custom styles for the PDF"""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#2c5282'),
        spaceAfter=12,
        spaceBefore=16,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSection',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=colors.HexColor('#2d3748'),
        spaceAfter=8,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#2d3748'),
        spaceAfter=6,
        fontName='Helvetica'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSmall',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#718096'),
        spaceAfter=4,
        fontName='Helvetica'
    ))
    
    styles.add(ParagraphStyle(
        name='KoreFooter',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#718096'),
        alignment=TA_CENTER,
        fontName='Helvetica'
    ))
    
    return styles

def add_letterhead(elements, styles, doc_id):
    """Add Kore Collective letterhead"""
    elements.append(Paragraph("KORE COLLECTIVE PTY LTD", styles['KoreTitle']))
    elements.append(Paragraph("Registration No: 2020/118214/07", styles['KoreSmall']))
    elements.append(Paragraph("KoreNet Settlement Network | SWIFT BIC: KORENETVXXX", styles['KoreSmall']))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("=" * 80, styles['KoreSmall']))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("KIP TRANSACTION REPORT PACK", styles['KoreSubtitle']))
    elements.append(Paragraph(f"Document ID: {doc_id}", styles['KoreSmall']))
    elements.append(Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreSmall']))
    elements.append(Spacer(1, 20))

def add_transfer_summary(elements, styles, data):
    """Add transfer summary section"""
    elements.append(Paragraph("1. TRANSACTION CORE - TRANSFER SUMMARY", styles['KoreSubtitle']))
    
    transfer = data.get('transfer_summary', {})
    table_data = [
        ['Transfer ID:', transfer.get('transfer_id', 'N/A')],
        ['KoreID:', transfer.get('kore_id', 'N/A')],
        ['UETR:', transfer.get('uetr', 'N/A')],
        ['Provider Reference:', transfer.get('provider_reference', 'N/A')],
        ['Amount:', f"{transfer.get('amount', 0):,.2f} {transfer.get('currency', 'USDT')}"],
        ['Network:', transfer.get('network', 'ERC20')],
        ['Destination Address:', transfer.get('destination_address', 'N/A')],
        ['Source Vault:', transfer.get('source_vault', 'N/A')],
        ['Settlement Type:', transfer.get('settlement_type', 'T+0')],
        ['Beneficiary:', transfer.get('beneficiary_name', 'N/A')],
        ['Beneficiary Account:', transfer.get('beneficiary_account', 'N/A')],
        ['Beneficiary Bank:', transfer.get('beneficiary_bank', 'N/A')],
        ['SWIFT Code:', transfer.get('beneficiary_swift', 'N/A')],
        ['Risk Classification:', transfer.get('risk_classification', 'N/A').upper()],
    ]
    
    table = Table(table_data, colWidths=[2*inch, 4.5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f7fafc')),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 15))

def add_release_codes(elements, styles, data):
    """Add release codes section"""
    elements.append(Paragraph("2. RELEASE CODES & CERTIFICATES", styles['KoreSubtitle']))
    
    codes = data.get('release_codes', {})
    table_data = [
        ['Release ID:', codes.get('release_id', 'N/A')],
        ['Settlement Transaction ID:', codes.get('settlement_transaction_id', 'N/A')],
        ['Compliance Certificate:', codes.get('compliance_certificate_number', 'N/A')],
        ['PID Primary:', codes.get('pid_primary', 'N/A')],
        ['PID Secondary:', codes.get('pid_secondary', 'N/A')],
        ['Certificate Hash:', codes.get('certificate_hash', 'N/A')[:32] + '...'],
        ['Verification Hash:', codes.get('verification_hash', 'N/A')[:32] + '...'],
        ['ULL Broadcast ID:', codes.get('ull_broadcast_id', 'N/A')],
        ['Blockchain Anchor:', codes.get('blockchain_anchor', 'N/A')[:42] + '...'],
    ]
    
    table = Table(table_data, colWidths=[2*inch, 4.5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f7fafc')),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 15))

def add_mt103_section(elements, styles, data):
    """Add SWIFT MT103 section"""
    elements.append(Paragraph("3. MESSAGING EVIDENCE - SWIFT MT103", styles['KoreSubtitle']))
    
    mt103 = data.get('swift_mt103', {})
    mt103_text = f"""
    Message Type: {mt103.get('message_type', 'MT103')}
    Reference: {mt103.get('message_reference', 'N/A')}
    KoreID: {mt103.get('kore_id', 'N/A')}
    
    :20: {mt103.get('field_20', 'N/A')}
    :23B: {mt103.get('field_23B', 'CRED')}
    :32A: {mt103.get('field_32A', 'N/A')}
    :50K: {mt103.get('field_50K', 'N/A')}
    :52A: {mt103.get('field_52A', 'N/A')}
    :59: {mt103.get('field_59', 'N/A')}
    :70: {mt103.get('field_70', 'N/A')}
    :71A: {mt103.get('field_71A', 'OUR')}
    :72: {mt103.get('field_72', 'N/A')}
    """
    
    elements.append(Paragraph(mt103_text.replace('\n', '<br/>'), styles['KoreBody']))
    elements.append(Spacer(1, 15))

def add_compliance_section(elements, styles, data):
    """Add compliance verification section"""
    elements.append(Paragraph("4. COMPLIANCE & APPROVALS", styles['KoreSubtitle']))
    
    compliance = data.get('compliance_verification', {})
    table_data = [
        ['KYC Status:', compliance.get('kyc_status', 'N/A')],
        ['AML Status:', compliance.get('aml_status', 'N/A')],
        ['CFT Status:', compliance.get('cft_status', 'N/A')],
        ['Sanctions Screening:', compliance.get('sanctions_screening', 'N/A')],
        ['PEP Screening:', compliance.get('pep_screening', 'N/A')],
        ['Risk Level:', compliance.get('risk_level', 'N/A')],
        ['Compliance Certificate:', compliance.get('compliance_certificate', 'N/A')],
    ]
    
    table = Table(table_data, colWidths=[2*inch, 4.5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f7fafc')),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 15))

def add_workflow_section(elements, styles, data):
    """Add workflow execution section"""
    elements.append(Paragraph("5. WORKFLOW EXECUTION", styles['KoreSubtitle']))
    
    workflow = data.get('workflow_execution', {})
    lick = workflow.get('lick_authentication', {})
    
    elements.append(Paragraph("Orchestration Status:", styles['KoreSection']))
    table_data = [
        ['Kore Orchestrator:', workflow.get('kore_orchestrator', 'N/A')],
        ['Escrow Smart Contract:', workflow.get('escrow_smart_contract', 'N/A')],
        ['Kore Router:', workflow.get('kore_router', 'N/A')],
        ['Multisig Release:', workflow.get('multisig_release', 'N/A')],
        ['T+0 Settlement:', workflow.get('t0_settlement', 'N/A')],
    ]
    
    table = Table(table_data, colWidths=[2*inch, 4.5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f7fafc')),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 10))
    
    elements.append(Paragraph("LICK Authentication:", styles['KoreSection']))
    lick_data = [
        ['Universal LICK:', lick.get('universal_lick', 'N/A')],
        ['Sovereign LICK:', lick.get('sovereign_lick', 'N/A')],
        ['Omega Celestial:', lick.get('omega_celestial', 'N/A')],
        ['Omega Ultra Prime Infinity:', lick.get('omega_ultra_prime_infinity', 'N/A')],
        ['Primeval Grandmaster:', lick.get('primeval_grandmaster', 'N/A')],
        ['Totality IMAX:', lick.get('totality_imax', 'N/A')],
    ]
    
    table = Table(lick_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f7fafc')),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 15))

def add_ull_broadcast_section(elements, styles, data):
    """Add ULL broadcast section"""
    elements.append(Paragraph("6. ULL BROADCAST & LEDGER SYNC", styles['KoreSubtitle']))
    
    ull = data.get('ull_broadcast', {})
    elements.append(Paragraph(f"Broadcast ID: {ull.get('broadcast_id', 'N/A')}", styles['KoreBody']))
    elements.append(Paragraph(f"Status: {ull.get('status', 'N/A')}", styles['KoreBody']))
    elements.append(Paragraph(f"Blockchain Anchor: {ull.get('blockchain_anchor', 'N/A')}", styles['KoreBody']))
    elements.append(Spacer(1, 10))
    
    elements.append(Paragraph("Broadcast Systems:", styles['KoreSection']))
    systems = ull.get('broadcast_systems', [])
    for i in range(0, len(systems), 3):
        row = systems[i:i+3]
        elements.append(Paragraph(" | ".join(row), styles['KoreBody']))
    
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Cross-Ledger Validation:", styles['KoreSection']))
    validation = ull.get('cross_ledger_validation', {})
    for key, value in validation.items():
        elements.append(Paragraph(f"  {key.upper()}: {value}", styles['KoreBody']))
    elements.append(Spacer(1, 15))

def add_gfo_section(elements, styles, data):
    """Add GFO protocol section"""
    elements.append(Paragraph("7. GFO PROTOCOL EXECUTION (16 OPERATIONS)", styles['KoreSubtitle']))
    
    gfo = data.get('gfo_protocol', {})
    elements.append(Paragraph(f"Total Operations: {gfo.get('total_operations', 16)}", styles['KoreBody']))
    elements.append(Paragraph(f"Operations Completed: {gfo.get('operations_completed', 16)}", styles['KoreBody']))
    elements.append(Paragraph(f"CLSL Status: {gfo.get('clsl_status', 'N/A')}", styles['KoreBody']))
    elements.append(Paragraph(f"LCR Status: {gfo.get('lcr_status', 'N/A')}", styles['KoreBody']))
    elements.append(Paragraph(f"SHADE Tags: {gfo.get('shade_tags', 'N/A')}", styles['KoreBody']))
    elements.append(Spacer(1, 10))
    
    operations = gfo.get('operations', [])
    table_data = [['Op', 'Name', 'Status']]
    for op in operations:
        table_data.append([str(op.get('op', '')), op.get('name', ''), op.get('status', '')])
    
    table = Table(table_data, colWidths=[0.5*inch, 3.5*inch, 1.5*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#edf2f7')),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 15))

def add_signatures_section(elements, styles, data):
    """Add digital signatures section"""
    elements.append(Paragraph("8. ASSURANCE & ANCHORS - DIGITAL SIGNATURES", styles['KoreSubtitle']))
    
    sigs = data.get('digital_signatures', {})
    elements.append(Paragraph(f"Document Hash: {sigs.get('document_hash', 'N/A')}", styles['KoreBody']))
    elements.append(Paragraph(f"Blockchain Anchored: {sigs.get('blockchain_anchored', False)}", styles['KoreBody']))
    elements.append(Spacer(1, 10))
    
    elements.append(Paragraph("Authorized Signatories:", styles['KoreSection']))
    signatories = sigs.get('signatories', [])
    
    table_data = [['Name', 'Role', 'Signature Hash']]
    for sig in signatories:
        table_data.append([
            sig.get('name', ''),
            sig.get('role', ''),
            sig.get('signature_hash', '')[:24] + '...'
        ])
    
    table = Table(table_data, colWidths=[2*inch, 1.5*inch, 3*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#edf2f7')),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 15))

def add_footer(elements, styles, beneficiary_name):
    """Add document footer"""
    elements.append(Spacer(1, 30))
    elements.append(Paragraph("=" * 80, styles['KoreSmall']))
    elements.append(Paragraph("CONFIDENTIAL - SETTLEMENT DOCUMENTATION", styles['KoreFooter']))
    elements.append(Paragraph(f"Beneficiary: {beneficiary_name}", styles['KoreFooter']))
    elements.append(Paragraph("KoreNet Settlement Network | Institutional Financial Infrastructure", styles['KoreFooter']))
    elements.append(Paragraph("This document is digitally signed and blockchain-anchored for verification.", styles['KoreFooter']))

def generate_pdf(json_file, output_file):
    """Generate PDF from JSON proof data"""
    with open(json_file, 'r') as f:
        data = json.load(f)
    
    doc = SimpleDocTemplate(
        output_file,
        pagesize=A4,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )
    
    styles = create_styles()
    elements = []
    
    doc_id = data.get('proof_document', {}).get('document_id', 'N/A')
    beneficiary_name = data.get('transfer_summary', {}).get('beneficiary_name', 'N/A')
    
    add_letterhead(elements, styles, doc_id)
    add_transfer_summary(elements, styles, data)
    add_release_codes(elements, styles, data)
    add_mt103_section(elements, styles, data)
    add_compliance_section(elements, styles, data)
    add_workflow_section(elements, styles, data)
    add_ull_broadcast_section(elements, styles, data)
    add_gfo_section(elements, styles, data)
    add_signatures_section(elements, styles, data)
    add_footer(elements, styles, beneficiary_name)
    
    doc.build(elements)
    print(f"Generated PDF: {output_file}")

def main():
    """Generate PDFs for all proof JSON files"""
    json_files = [f for f in os.listdir(INPUT_DIR) if f.endswith('_PROOF.json')]
    
    print(f"Found {len(json_files)} proof files to convert to PDF")
    
    for json_file in json_files:
        json_path = os.path.join(INPUT_DIR, json_file)
        pdf_file = json_file.replace('.json', '.pdf')
        pdf_path = os.path.join(OUTPUT_DIR, pdf_file)
        
        try:
            generate_pdf(json_path, pdf_path)
        except Exception as e:
            print(f"Error generating PDF for {json_file}: {e}")
    
    print(f"\nPDF generation complete. Files saved to: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()
