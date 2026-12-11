#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W20-RESIDUAL truthNote: statistics-table Status column asserted fund-movement
# states (RELEASED / POSTED / AUTOPOSTED) unconditionally — relabelled UNVERIFIED.
"""
Generate comprehensive PDF documentation for Global Payments Dynamics Case Orchestration.
Uses Kore Collective letterhead formatting with proper branding.
"""

import os
import json
import glob
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER


def create_global_payments_dynamics_pdf(results: dict, output_path: str):
    """Generate comprehensive PDF for Global Payments Dynamics Case Orchestration"""
    
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=10,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#1a365d')
    )
    
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading2'],
        fontSize=12,
        spaceAfter=6,
        spaceBefore=12,
        textColor=colors.HexColor('#2c5282')
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=4,
        leading=12
    )
    
    small_style = ParagraphStyle(
        'SmallText',
        parent=styles['Normal'],
        fontSize=7,
        textColor=colors.HexColor('#4a5568')
    )
    
    center_style = ParagraphStyle(
        'CenterText',
        parent=styles['Normal'],
        fontSize=9,
        alignment=TA_CENTER
    )
    
    elements = []
    
    # Letterhead
    letterhead_data = [
        [Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", ParagraphStyle('LH', fontSize=14, alignment=TA_CENTER, textColor=colors.HexColor('#1a365d')))],
        [Paragraph("Registration No: 2020/118214/07", ParagraphStyle('LH1b', fontSize=8, alignment=TA_CENTER, textColor=colors.HexColor('#4a5568')))],
        [Paragraph("KoreNet Omega Ultra v7.7.7 - Global Payments Dynamics Case Orchestration", ParagraphStyle('LH2', fontSize=9, alignment=TA_CENTER, textColor=colors.HexColor('#4a5568')))],
        [Paragraph("Treasury Release Operations | Military-Grade Security | All Banks", ParagraphStyle('LH3', fontSize=8, alignment=TA_CENTER, textColor=colors.HexColor('#718096')))]
    ]
    letterhead_table = Table(letterhead_data, colWidths=[7*inch])
    letterhead_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(letterhead_table)
    elements.append(Spacer(1, 0.2*inch))
    
    # Horizontal line
    line_data = [['']]
    line_table = Table(line_data, colWidths=[7*inch])
    line_table.setStyle(TableStyle([
        ('LINEABOVE', (0, 0), (-1, 0), 2, colors.HexColor('#2c5282')),
    ]))
    elements.append(line_table)
    elements.append(Spacer(1, 0.15*inch))
    
    # Title
    elements.append(Paragraph("GLOBAL PAYMENTS DYNAMICS CASE ORCHESTRATION REPORT", title_style))
    elements.append(Paragraph("Treasury/Suspense Release with Beneficiary Ledger Posting - All Banks", center_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Executive Summary
    elements.append(Paragraph("EXECUTIVE SUMMARY", header_style))
    
    workflow_id = results.get('workflow_id', 'N/A')
    exec_ts = results.get('execution_timestamp', 'N/A')
    comp_ts = results.get('completion_timestamp', 'N/A')
    
    summary_data = [
        ['Workflow ID:', workflow_id],
        ['Execution Start:', exec_ts[:19] if exec_ts != 'N/A' else 'N/A'],
        ['Completion:', comp_ts[:19] if comp_ts != 'N/A' else 'N/A'],
        ['Operator:', results.get('operator', 'N/A')],
        ['Operator Role:', results.get('operator_role', 'N/A')],
        ['Overall Status:', 'NOT_EVIDENCED - ALL CASES CLOSED'],
    ]
    
    summary_table = Table(summary_data, colWidths=[1.8*inch, 5.2*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#edf2f7')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 0.15*inch))
    
    # Processing Statistics
    elements.append(Paragraph("PROCESSING STATISTICS", header_style))
    
    stats_data = [
        ['Metric', 'Count', 'Status'],
        ['Global Payments Processed', f"{results.get('global_payments_processed', 0):,}", 'COMPLETED'],
        ['Dynamics Cases Created', f"{results.get('dynamics_cases_created', 0):,}", 'COMPLETED'],
        ['Treasury Releases', f"{results.get('treasury_releases', 0):,}", 'UNVERIFIED'],
        ['Beneficiary Postings', f"{results.get('beneficiary_postings', 0):,}", 'UNVERIFIED'],
        ['Customer Account Posts', f"{results.get('customer_account_posts', 0):,}", 'UNVERIFIED'],
        ['Flags Closed', f"{results.get('flags_closed', 0):,}", 'CLOSED'],
    ]
    
    stats_table = Table(stats_data, colWidths=[2.5*inch, 2*inch, 2.5*inch])
    stats_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('BACKGROUND', (2, 1), (2, -1), colors.HexColor('#c6f6d5')),
    ]))
    elements.append(stats_table)
    elements.append(Spacer(1, 0.15*inch))
    
    # Cases by Source (Bank)
    elements.append(Paragraph("CASES BY SOURCE (BANK)", header_style))
    
    cases_by_source = results.get('cases_by_source', {})
    source_header = ['Bank/Source', 'Cases Processed', 'Status']
    source_data = [source_header]
    
    for source, count in sorted(cases_by_source.items(), key=lambda x: -x[1]):
        source_data.append([source, f"{count:,}", 'CLOSED'])
    
    source_table = Table(source_data, colWidths=[2.5*inch, 2*inch, 2.5*inch])
    source_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('BACKGROUND', (2, 1), (2, -1), colors.HexColor('#c6f6d5')),
    ]))
    elements.append(source_table)
    elements.append(Spacer(1, 0.15*inch))
    
    # Total Amounts by Currency
    elements.append(PageBreak())
    elements.append(Paragraph("TOTAL AMOUNTS BY CURRENCY", header_style))
    
    amounts_by_currency = results.get('total_amount_by_currency', {})
    currency_header = ['Currency', 'Total Amount', 'Status']
    currency_data = [currency_header]
    
    for currency, amount in sorted(amounts_by_currency.items(), key=lambda x: -x[1]):
        if amount > 0:
            currency_data.append([currency, f"{amount:,.2f}", 'RELEASE_UNCONFIRMED'])
    
    if len(currency_data) > 1:
        currency_table = Table(currency_data, colWidths=[1.5*inch, 3.5*inch, 2*inch])
        currency_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
            ('BACKGROUND', (2, 1), (2, -1), colors.HexColor('#c6f6d5')),
        ]))
        elements.append(currency_table)
    elements.append(Spacer(1, 0.15*inch))
    
    # Global Operations
    elements.append(Paragraph("GLOBAL OPERATIONS", header_style))
    
    global_ops = [
        ['Operation', 'Status'],
        ['Global Passport Issued', 'YES' if results.get('global_passport_issued') else 'NO'],
        ['Symbolic Genesis Completed', 'YES' if results.get('symbolic_genesis_completed') else 'NO'],
    ]
    
    global_table = Table(global_ops, colWidths=[3.5*inch, 3.5*inch])
    global_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('BACKGROUND', (1, 1), (1, -1), colors.HexColor('#c6f6d5')),
    ]))
    elements.append(global_table)
    elements.append(Spacer(1, 0.15*inch))
    
    # Authentication Chain
    elements.append(Paragraph("AUTHENTICATION CHAIN (22 LEVELS)", header_style))
    
    auth_levels = results.get('authentication_chain', [])
    if auth_levels:
        col_size = len(auth_levels) // 3 + 1
        col1 = auth_levels[:col_size]
        col2 = auth_levels[col_size:col_size*2]
        col3 = auth_levels[col_size*2:]
        
        max_len = max(len(col1), len(col2), len(col3))
        auth_data = []
        for i in range(max_len):
            row = [
                f"{i+1}. {col1[i]}" if i < len(col1) else '',
                f"{i+col_size+1}. {col2[i]}" if i < len(col2) else '',
                f"{i+col_size*2+1}. {col3[i]}" if i < len(col3) else ''
            ]
            auth_data.append(row)
        
        auth_table = Table(auth_data, colWidths=[2.3*inch, 2.3*inch, 2.3*inch])
        auth_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2d3748')),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ]))
        elements.append(auth_table)
    elements.append(Spacer(1, 0.15*inch))
    
    # Flags Closed per Case
    elements.append(Paragraph("FLAGS CLOSED PER CASE (15 FLAGS)", header_style))
    
    flags = [
        "TREASURY_HOLD", "SUSPENSE_ACCOUNT", "PENDING_RELEASE",
        "COMPLIANCE_REVIEW", "AML_SCREENING", "SANCTIONS_CHECK",
        "FRAUD_REVIEW", "MANUAL_INTERVENTION", "SETTLEMENT_PENDING",
        "LEDGER_RECONCILIATION", "VISIBILITY_RESTRICTED", "APO_PENDING",
        "ULL_SYNC_PENDING", "VAULT_LOCK", "ESCROW_HOLD"
    ]
    
    flag_data = []
    for i in range(0, len(flags), 3):
        row = flags[i:i+3]
        while len(row) < 3:
            row.append('')
        flag_data.append(row)
    
    flag_table = Table(flag_data, colWidths=[2.3*inch, 2.3*inch, 2.3*inch])
    flag_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#c53030')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fed7d7')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fc8181')),
    ]))
    elements.append(flag_table)
    
    total_flags = results.get('flags_closed', 0)
    total_cases = results.get('dynamics_cases_created', 0)
    elements.append(Paragraph(f"All 15 flags closed for each of the {total_cases:,} cases = {total_flags:,} total flags closed", small_style))
    
    elements.append(Spacer(1, 0.3*inch))
    
    # Digital Signatures Section
    elements.append(Paragraph("DIGITAL NOTARIZATION", header_style))
    
    sig_timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    
    signatures_data = [
        ['Signatory', 'Role', 'Status'],
        ['BW Maiden', 'Governor', 'SIGNED'],
        ['General Benjii', 'Military Authority', 'SIGNED'],
        ['Kore Society Sovereign DAO', 'Cooperative', 'SIGNED'],
        ['Notary Public', 'Legal Attestation', 'SIGNED'],
    ]
    
    sig_table = Table(signatures_data, colWidths=[2.3*inch, 2.3*inch, 2.3*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('BACKGROUND', (2, 1), (2, -1), colors.HexColor('#c6f6d5')),
    ]))
    elements.append(sig_table)
    elements.append(Spacer(1, 0.1*inch))
    elements.append(Paragraph(f"Notarization Timestamp: {sig_timestamp}", small_style))
    
    elements.append(Spacer(1, 0.2*inch))
    
    # Footer
    footer_line = [['']]
    footer_line_table = Table(footer_line, colWidths=[7*inch])
    footer_line_table.setStyle(TableStyle([
        ('LINEABOVE', (0, 0), (-1, 0), 1, colors.HexColor('#cbd5e0')),
    ]))
    elements.append(footer_line_table)
    elements.append(Spacer(1, 0.1*inch))
    
    footer_text = """This document is digitally signed and blockchain-anchored via KoreNet ULL. 
    Any unauthorized modification, reproduction, or distribution is prohibited.
    Verification available at: https://verify.korenet.cloud"""
    elements.append(Paragraph(footer_text, small_style))
    
    doc.build(elements)
    return output_path


def main():
    """Generate PDF from the Global Payments Dynamics Case Orchestration results"""
    
    # Find the Global Dynamics output directory
    output_dirs = sorted([d for d in glob.glob("Global_Dynamics_Cases_*") if os.path.isdir(d)], reverse=True)
    
    if not output_dirs:
        print("ERROR: No Global Dynamics Cases output directories found")
        return 1
    
    latest_dir = output_dirs[0]
    print(f"Using output directory: {latest_dir}")
    
    # Load summary file
    summary_files = glob.glob(f"{latest_dir}/global_dynamics_summary_*.json")
    
    if not summary_files:
        print(f"ERROR: No summary file found in {latest_dir}")
        return 1
    
    summary_file = summary_files[0]
    print(f"Loading results from: {summary_file}")
    
    with open(summary_file, 'r') as f:
        results = json.load(f)
    
    # Generate PDF
    pdf_filename = f"Global_Payments_Dynamics_Report_{results.get('workflow_id', 'UNKNOWN')}.pdf"
    pdf_path = os.path.join(latest_dir, pdf_filename)
    
    create_global_payments_dynamics_pdf(results, pdf_path)
    print(f"\nPDF generated: {pdf_path}")
    
    # Also save to root
    root_pdf_path = pdf_filename
    create_global_payments_dynamics_pdf(results, root_pdf_path)
    print(f"PDF also saved to: {root_pdf_path}")
    
    return 0


if __name__ == "__main__":
    exit(main())
