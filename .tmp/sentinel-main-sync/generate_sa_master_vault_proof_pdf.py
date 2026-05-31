#!/usr/bin/env python3
"""
South Africa Master Vault - Proof of Funds PDF Generator
Generate enhanced high-resolution proof of funds document with black screen display
"""

import json
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from datetime import datetime
import os

# Load the proof of funds data
with open('SA_Master_Vault_Proof_of_Funds_20260326.json', 'r') as f:
    pof_data = json.load(f)

# Create PDF
pdf_filename = 'SA_Master_Vault_Enhanced_Proof_of_Funds_20260326.pdf'
doc = SimpleDocTemplate(
    pdf_filename,
    pagesize=A4,
    rightMargin=0.5*inch,
    leftMargin=0.5*inch,
    topMargin=0.5*inch,
    bottomMargin=0.5*inch
)

# Container for PDF elements
elements = []

# Styles
styles = getSampleStyleSheet()
title_style = ParagraphStyle(
    'CustomTitle',
    parent=styles['Heading1'],
    fontSize=24,
    textColor=colors.HexColor('#1a1a1a'),
    spaceAfter=30,
    alignment=TA_CENTER,
    fontName='Helvetica-Bold'
)

heading_style = ParagraphStyle(
    'CustomHeading',
    parent=styles['Heading2'],
    fontSize=16,
    textColor=colors.HexColor('#2c3e50'),
    spaceAfter=12,
    spaceBefore=20,
    fontName='Helvetica-Bold',
    borderWidth=1,
    borderColor=colors.HexColor('#2c3e50'),
    borderPadding=5,
    backColor=colors.HexColor('#ecf0f1')
)

body_style = ParagraphStyle(
    'CustomBody',
    parent=styles['Normal'],
    fontSize=10,
    textColor=colors.HexColor('#2c3e50'),
    spaceAfter=6,
    fontName='Helvetica'
)

blackscreen_style = ParagraphStyle(
    'BlackScreen',
    parent=styles['Normal'],
    fontSize=9,
    textColor=colors.HexColor('#00ff00'),
    fontName='Courier',
    backColor=colors.HexColor('#000000'),
    leftIndent=10,
    rightIndent=10,
    spaceAfter=2
)

# =============================================================================
# TITLE PAGE
# =============================================================================
elements.append(Spacer(1, 1*inch))
elements.append(Paragraph("SOUTH AFRICA MASTER VAULT", title_style))
elements.append(Paragraph("COMPREHENSIVE PROOF OF FUNDS", title_style))
elements.append(Spacer(1, 0.3*inch))

# Document details table
doc_details_data = [
    ['Document Type:', 'MASTER VAULT PROOF OF FUNDS'],
    ['Jurisdiction:', 'SOUTH AFRICA'],
    ['Kore ID:', pof_data['kore_id']],
    ['Reference:', pof_data['document_reference']],
    ['Generated:', datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')],
    ['Classification:', 'BANK VERIFIABLE'],
]

doc_details_table = Table(doc_details_data, colWidths=[2*inch, 4*inch])
doc_details_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#34495e')),
    ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
    ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#ecf0f1')),
    ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2c3e50')),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, -1), 11),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#2c3e50')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ('TOPPADDING', (0, 0), (-1, -1), 8),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
]))
elements.append(doc_details_table)
elements.append(Spacer(1, 0.5*inch))

# Issuer Information
elements.append(Paragraph("ISSUER INFORMATION", heading_style))
issuer_data = [
    ['Organization:', pof_data['issuer']['organization']],
    ['Registration Number:', pof_data['issuer']['registration_number']],
    ['Jurisdiction:', pof_data['issuer']['jurisdiction']],
    ['Address:', pof_data['issuer']['address']],
]

issuer_table = Table(issuer_data, colWidths=[2*inch, 4.5*inch])
issuer_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#3498db')),
    ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
    ('BACKGROUND', (1, 0), (1, -1), colors.white),
    ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2c3e50')),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 0), (-1, -1), 10),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ('RIGHTPADDING', (0, 0), (-1, -1), 8),
]))
elements.append(issuer_table)

elements.append(PageBreak())

# =============================================================================
# BLACK SCREEN - MASTER VAULT DISPLAY
# =============================================================================
elements.append(Paragraph("MASTER VAULT - BLACK SCREEN DISPLAY", heading_style))
elements.append(Spacer(1, 0.2*inch))

master_vault = pof_data['master_vault_summary']

blackscreen_content = [
    "╔════════════════════════════════════════════════════════════════════════════╗",
    "║                    SOUTH AFRICA MASTER VAULT SYSTEM                        ║",
    "║                         REAL-TIME BALANCE DISPLAY                           ║",
    "╚════════════════════════════════════════════════════════════════════════════╝",
    "",
    f"VAULT NAME:           {master_vault['vault_name']}",
    f"VAULT ID:             {master_vault['vault_id']}",
    f"STATUS:               {master_vault['status']} ✓",
    "",
    "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    "  TOTAL HOLDINGS",
    "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    f"  {master_vault['total_zar_formatted']}",
    f"  {master_vault['total_zar_words']}",
    "",
    "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    "  CUSTODIANS",
    "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    f"  Primary:             {master_vault['custodian_1']}",
    f"  Secondary:           {master_vault['custodian_2']}",
    "",
]

for line in blackscreen_content:
    elements.append(Paragraph(line, blackscreen_style))

elements.append(Spacer(1, 0.3*inch))

# =============================================================================
# SUBSIDIARY VAULTS - BLACK SCREEN
# =============================================================================
blackscreen_subsidiary = [
    "╔════════════════════════════════════════════════════════════════════════════╗",
    "║                        SUBSIDIARY VAULT BALANCES                            ║",
    "╚════════════════════════════════════════════════════════════════════════════╝",
    "",
]

for vault in pof_data['south_african_vaults']:
    blackscreen_subsidiary.extend([
        f"┌─ {vault['bank']} ".ljust(77, '─') + "┐",
        f"│ VAULT ID:        {vault['vault_id']}".ljust(77) + "│",
        f"│ SWIFT:           {vault['swift_code']}".ljust(77) + "│",
        f"│ BALANCE:         {vault['balance_formatted']}".ljust(77) + "│",
        f"│ STATUS:          {vault['status']} ✓".ljust(77) + "│",
        f"└".ljust(78, '─') + "┘",
        "",
    ])

for line in blackscreen_subsidiary:
    elements.append(Paragraph(line, blackscreen_style))

elements.append(PageBreak())

# =============================================================================
# BANK ACCOUNT CONFIRMATIONS
# =============================================================================
elements.append(Paragraph("BANK ACCOUNT CONFIRMATIONS - SOUTH AFRICA", heading_style))
elements.append(Spacer(1, 0.2*inch))

# Main vaults table
vault_data = [['Bank', 'SWIFT Code', 'Vault ID', 'Balance', 'Status']]
for vault in pof_data['south_african_vaults']:
    vault_data.append([
        vault['bank'],
        vault['swift_code'],
        vault['vault_id'][-12:] + '...',
        vault['balance_formatted'],
        vault['status']
    ])

vault_table = Table(vault_data, colWidths=[1.8*inch, 1*inch, 1.3*inch, 1.5*inch, 0.9*inch])
vault_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c3e50')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, 0), 10),
    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecf0f1')),
    ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2c3e50')),
    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 1), (-1, -1), 9),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#ecf0f1')]),
]))
elements.append(vault_table)

elements.append(Spacer(1, 0.3*inch))

# =============================================================================
# INVESTEC NOSTRO ACCOUNTS
# =============================================================================
elements.append(Paragraph("INVESTEC NOSTRO ACCOUNTS - VERIFIED", heading_style))
elements.append(Spacer(1, 0.2*inch))

nostro_data = [['Account Number', 'SWIFT', 'Status', 'Features']]
for account in pof_data['investec_nostro_accounts']:
    features = []
    if account['escrow_enabled']:
        features.append('Escrow')
    if account['stp_enabled']:
        features.append('STP')
    if account['money_creation_enabled']:
        features.append('MC')
    
    nostro_data.append([
        account['account_number'],
        account['swift_code'],
        'ACTIVE ✓',
        ', '.join(features)
    ])

nostro_table = Table(nostro_data, colWidths=[1.5*inch, 1.2*inch, 1.2*inch, 2.6*inch])
nostro_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#27ae60')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, 0), 10),
    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
    ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2c3e50')),
    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 1), (-1, -1), 9),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#e8f8f5'), colors.white]),
]))
elements.append(nostro_table)

elements.append(PageBreak())

# =============================================================================
# BANK LEDGERS
# =============================================================================
elements.append(Paragraph("BANK LEDGERS - VERIFIED COLLATERAL", heading_style))
elements.append(Spacer(1, 0.2*inch))

ledger_data = [['Bank', 'Ledger File', 'Amount', 'Currency', 'Status']]
for ledger in pof_data['bank_ledgers']:
    ledger_data.append([
        ledger['bank_name'],
        ledger['filename'],
        f"{ledger['amount']:,.2f}",
        ledger['currency'],
        ledger['status']
    ])

ledger_table = Table(ledger_data, colWidths=[1.5*inch, 2.5*inch, 1.2*inch, 0.8*inch, 0.8*inch])
ledger_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e74c3c')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('ALIGN', (2, 0), (3, -1), 'CENTER'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, 0), 10),
    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
    ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2c3e50')),
    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 1), (-1, -1), 8),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#fadbd8'), colors.white]),
]))
elements.append(ledger_table)

elements.append(Spacer(1, 0.3*inch))

# =============================================================================
# CREDIT LINES
# =============================================================================
elements.append(Paragraph("CREDIT LINES & FACILITIES", heading_style))
elements.append(Spacer(1, 0.2*inch))

credit_data = [['Issuing Bank', 'Amount', 'Type', 'Status', 'Maturity']]
for credit in pof_data['credit_lines']:
    credit_data.append([
        credit['issuing_bank'],
        credit['formatted'],
        credit['type'].replace('_', ' '),
        credit['status'],
        credit.get('maturity', 'N/A')
    ])

credit_table = Table(credit_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 0.9*inch, 1*inch])
credit_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#8e44ad')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
    ('ALIGN', (3, 0), (4, -1), 'CENTER'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, 0), 10),
    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
    ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2c3e50')),
    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 1), (-1, -1), 9),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#f4ecf7'), colors.white]),
]))
elements.append(credit_table)

elements.append(Spacer(1, 0.3*inch))

# =============================================================================
# LIQUIDITY PROVIDERS
# =============================================================================
elements.append(Paragraph("LIQUIDITY PROVIDERS (LPs)", heading_style))
elements.append(Spacer(1, 0.2*inch))

lp_data = [['Provider', 'Type', 'Services', 'Status']]
for lp in pof_data['liquidity_providers']:
    lp_data.append([
        lp['provider_name'],
        lp['provider_type'].replace('_', ' '),
        '\n'.join(lp['services'][:3]),
        lp['status']
    ])

lp_table = Table(lp_data, colWidths=[2*inch, 1.5*inch, 2.5*inch, 0.9*inch])
lp_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#16a085')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('ALIGN', (3, 0), (3, -1), 'CENTER'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, 0), 10),
    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
    ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2c3e50')),
    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 1), (-1, -1), 8),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#d1f2eb'), colors.white]),
]))
elements.append(lp_table)

elements.append(PageBreak())

# =============================================================================
# AGGREGATE SUMMARY
# =============================================================================
elements.append(Paragraph("AGGREGATE SUMMARY", heading_style))
elements.append(Spacer(1, 0.2*inch))

agg = pof_data['aggregate_summary']
aggregate_data = [
    ['Total SA Vaults:', str(agg['total_sa_vaults'])],
    ['Total Vault Balance (ZAR):', agg['total_vault_balance_formatted']],
    ['Master Vault Holdings (ZAR):', agg['master_vault_formatted']],
    ['Total Collateral Allocated:', agg['total_collateral_formatted']],
    ['Total Investec Nostro Accounts:', str(agg['total_investec_nostro_accounts'])],
    ['Total Credit Lines:', str(agg['total_credit_lines'])],
    ['Total Credit Line Value (USD):', f"USD {agg['total_credit_line_value_usd']:,.2f}"],
    ['Total Credit Line Value (ZAR):', f"ZAR {agg['total_credit_line_value_zar']:,.2f}"],
    ['Total Liquidity Providers:', str(agg['total_liquidity_providers'])],
    ['Total Bank Ledgers:', str(agg['total_bank_ledgers'])],
]

aggregate_table = Table(aggregate_data, colWidths=[3*inch, 3.5*inch])
aggregate_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#34495e')),
    ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
    ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#3498db')),
    ('TEXTCOLOR', (1, 0), (1, -1), colors.white),
    ('ALIGN', (0, 0), (0, -1), 'LEFT'),
    ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, -1), 11),
    ('GRID', (0, 0), (-1, -1), 2, colors.HexColor('#2c3e50')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('LEFTPADDING', (0, 0), (-1, -1), 10),
    ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ('TOPPADDING', (0, 0), (-1, -1), 10),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
]))
elements.append(aggregate_table)

elements.append(Spacer(1, 0.5*inch))

# =============================================================================
# VERIFICATION & COMPLIANCE
# =============================================================================
elements.append(Paragraph("VERIFICATION & COMPLIANCE", heading_style))
elements.append(Spacer(1, 0.2*inch))

compliance = pof_data['compliance']
compliance_data = [
    ['KYC Status:', compliance['kyc_status']],
    ['AML Status:', compliance['aml_status']],
    ['OFAC Status:', compliance['ofac_status']],
    ['FATF Compliance:', compliance['fatf_compliance']],
    ['Basel IV:', compliance['basel_iv']],
    ['SARB Compliance:', compliance['sarb_compliance']],
]

compliance_table = Table(compliance_data, colWidths=[2.5*inch, 4*inch])
compliance_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#27ae60')),
    ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
    ('BACKGROUND', (1, 0), (1, -1), colors.white),
    ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#27ae60')),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, -1), 10),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ('RIGHTPADDING', (0, 0), (-1, -1), 8),
]))
elements.append(compliance_table)

elements.append(Spacer(1, 0.3*inch))

# =============================================================================
# AUTHORIZED SIGNATORIES
# =============================================================================
elements.append(Paragraph("AUTHORIZED SIGNATORIES", heading_style))
elements.append(Spacer(1, 0.2*inch))

sig_data = [['Name', 'Title', 'Status', 'Date']]
for sig in pof_data['authorized_signatories']:
    sig_data.append([
        sig['name'],
        sig['title'],
        sig['status'],
        sig['date']
    ])

sig_table = Table(sig_data, colWidths=[2.5*inch, 1.5*inch, 1.5*inch, 1*inch])
sig_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#c0392b')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('ALIGN', (2, 0), (3, -1), 'CENTER'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, 0), 10),
    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
    ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2c3e50')),
    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 1), (-1, -1), 10),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
]))
elements.append(sig_table)

elements.append(PageBreak())

# =============================================================================
# BANK VERIFICATION METHODS
# =============================================================================
elements.append(Paragraph("BANK VERIFICATION METHODS", heading_style))
elements.append(Spacer(1, 0.2*inch))

verify_data = [['Institution', 'SWIFT Code', 'Verification Method']]
for v in pof_data['verifiable_at']:
    if 'swift' in v:
        verify_data.append([
            v['institution'],
            v.get('swift', 'N/A'),
            v['method']
        ])

verify_table = Table(verify_data, colWidths=[2*inch, 1.2*inch, 3.3*inch])
verify_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2980b9')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, 0), 10),
    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
    ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2c3e50')),
    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 1), (-1, -1), 9),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#ebf5fb'), colors.white]),
]))
elements.append(verify_table)

elements.append(Spacer(1, 0.5*inch))

# =============================================================================
# BLOCKCHAIN VERIFICATION
# =============================================================================
elements.append(Paragraph("BLOCKCHAIN VERIFICATION", heading_style))
elements.append(Spacer(1, 0.2*inch))

blockchain_data = [
    ['Verification Hash:', pof_data['verification']['verification_hash']],
    ['Blockchain Anchor:', pof_data['verification']['blockchain_anchor']],
    ['Verification URL:', pof_data['verification']['verification_url']],
    ['Timestamp:', pof_data['verification']['timestamp']],
]

blockchain_table = Table(blockchain_data, colWidths=[2*inch, 4.5*inch])
blockchain_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#16a085')),
    ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
    ('BACKGROUND', (1, 0), (1, -1), colors.white),
    ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2c3e50')),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ('FONTNAME', (1, 0), (1, -1), 'Courier'),
    ('FONTSIZE', (0, 0), (-1, -1), 8),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ('RIGHTPADDING', (0, 0), (-1, -1), 8),
]))
elements.append(blockchain_table)

elements.append(Spacer(1, 0.5*inch))

# =============================================================================
# FOOTER NOTES
# =============================================================================
elements.append(Paragraph("IMPORTANT NOTES", heading_style))
for note in pof_data['notes']:
    elements.append(Paragraph(f"• {note}", body_style))

elements.append(Spacer(1, 0.3*inch))

# Final statement
final_statement = ParagraphStyle(
    'FinalStatement',
    parent=styles['Normal'],
    fontSize=10,
    textColor=colors.HexColor('#c0392b'),
    alignment=TA_CENTER,
    fontName='Helvetica-Bold',
    borderWidth=2,
    borderColor=colors.HexColor('#c0392b'),
    borderPadding=10,
    backColor=colors.HexColor('#fadbd8')
)

elements.append(Paragraph(
    "This document constitutes an official proof of funds for the South Africa Master Vault System. "
    "All information herein is bank-verifiable and blockchain-anchored. "
    "For verification, contact the respective banking institutions listed above.",
    final_statement
))

# Build PDF
print(f"🔨 Building enhanced PDF: {pdf_filename}")
doc.build(elements)
print(f"✅ PDF generated successfully: {pdf_filename}")
print(f"📄 Document contains:")
print(f"   - Master Vault Display (Black Screen)")
print(f"   - {len(pof_data['south_african_vaults'])} South African Vault Balances")
print(f"   - {len(pof_data['investec_nostro_accounts'])} Investec Nostro Account Confirmations")
print(f"   - {len(pof_data['bank_ledgers'])} Bank Ledgers")
print(f"   - {len(pof_data['credit_lines'])} Credit Lines")
print(f"   - {len(pof_data['liquidity_providers'])} Liquidity Providers")
print(f"   - Aggregate Summary & Compliance Information")
print(f"   - Bank Verification Methods & Blockchain Anchoring")
