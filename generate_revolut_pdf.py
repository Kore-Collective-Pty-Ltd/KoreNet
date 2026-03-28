#!/usr/bin/env python3
"""Generate PDF for Revolut ACE Global 42M Payment"""

import json
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# Load payment data
with open('/home/ubuntu/repos/KoreNet/revolut_ace_global_42m_1767790872/proof_of_payment_REV-ACE-1767790872.json', 'r') as f:
    data = json.load(f)

# Create PDF
pdf_path = '/home/ubuntu/repos/KoreNet/revolut_ace_global_42m_1767790872/REVOLUT_ACE_GLOBAL_42M_PROOF_OF_PAYMENT.pdf'
doc = SimpleDocTemplate(pdf_path, pagesize=A4, rightMargin=50, leftMargin=50, topMargin=50, bottomMargin=50)

# Styles
styles = getSampleStyleSheet()
title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=20, alignment=TA_CENTER, spaceAfter=20, textColor=colors.HexColor('#1a365d'))
subtitle_style = ParagraphStyle('Subtitle', parent=styles['Heading2'], fontSize=14, alignment=TA_CENTER, spaceAfter=15, textColor=colors.HexColor('#2d3748'))
section_style = ParagraphStyle('Section', parent=styles['Heading3'], fontSize=12, spaceBefore=15, spaceAfter=10, textColor=colors.HexColor('#1a365d'))
normal_style = ParagraphStyle('Normal', parent=styles['Normal'], fontSize=10, spaceAfter=5)
small_style = ParagraphStyle('Small', parent=styles['Normal'], fontSize=8, textColor=colors.gray)

elements = []

# Header
elements.append(Paragraph("PROOF OF PAYMENT", title_style))
elements.append(Paragraph("REVOLUT - ACE GLOBAL", subtitle_style))
elements.append(Paragraph(f"Document ID: {data['pop_id']}", small_style))
elements.append(Paragraph(f"Generated: {data['generated_at']}", small_style))
elements.append(Spacer(1, 20))

# Transfer Details
elements.append(Paragraph("TRANSFER DETAILS", section_style))
transfer_data = [
    ["Transfer ID:", data['transfer_details']['transfer_id']],
    ["UETR:", data['transfer_details']['uetr']],
    ["Amount:", f"EUR {data['transfer_details']['amount']:,.2f}"],
    ["Reference:", data['transfer_details']['reference']],
    ["Purpose:", data['transfer_details']['purpose']],
]
transfer_table = Table(transfer_data, colWidths=[2*inch, 4*inch])
transfer_table.setStyle(TableStyle([
    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 0), (-1, -1), 10),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ('TOPPADDING', (0, 0), (-1, -1), 8),
    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
]))
elements.append(transfer_table)
elements.append(Spacer(1, 15))

# Source Vault
elements.append(Paragraph("SOURCE VAULT", section_style))
source_data = [
    ["Vault ID:", data['source']['vault_id']],
    ["Vault Name:", data['source']['vault_name']],
    ["Owner:", data['source']['owner']],
    ["Bank:", data['source']['bank']],
    ["SWIFT Code:", data['source']['swift_code']],
    ["Account:", data['source']['account']],
    ["Signatory:", data['source']['signatory']],
]
source_table = Table(source_data, colWidths=[2*inch, 4*inch])
source_table.setStyle(TableStyle([
    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 0), (-1, -1), 10),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ('TOPPADDING', (0, 0), (-1, -1), 8),
    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0fff4')),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#c6f6d5')),
]))
elements.append(source_table)
elements.append(Spacer(1, 15))

# Beneficiary
elements.append(Paragraph("BENEFICIARY", section_style))
beneficiary_data = [
    ["Name:", data['beneficiary']['name']],
    ["Bank:", data['beneficiary']['bank']],
    ["SWIFT Code:", data['beneficiary']['swift_code']],
    ["Account:", data['beneficiary']['account']],
    ["Country:", data['beneficiary']['country']],
]
beneficiary_table = Table(beneficiary_data, colWidths=[2*inch, 4*inch])
beneficiary_table.setStyle(TableStyle([
    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 0), (-1, -1), 10),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ('TOPPADDING', (0, 0), (-1, -1), 8),
    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#ebf8ff')),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bee3f8')),
]))
elements.append(beneficiary_table)
elements.append(Spacer(1, 15))

# Settlement
elements.append(Paragraph("SETTLEMENT", section_style))
settlement_data = [
    ["Settlement Type:", data['settlement']['type']],
    ["Status:", data['settlement']['status']],
    ["Settlement Date:", data['settlement']['settlement_date']],
    ["Settlement ID:", data['settlement']['settlement_id']],
    ["Escrow ID:", data['settlement']['escrow_id']],
]
settlement_table = Table(settlement_data, colWidths=[2*inch, 4*inch])
settlement_table.setStyle(TableStyle([
    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 0), (-1, -1), 10),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ('TOPPADDING', (0, 0), (-1, -1), 8),
    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#faf5ff')),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e9d8fd')),
]))
elements.append(settlement_table)
elements.append(Spacer(1, 15))

# LICK Authentication
elements.append(Paragraph("LICK AUTHENTICATION", section_style))
lick_data = [["Version", "Signature", "Status"]]
for version in data['lick_authentication']['versions_applied']:
    sig = data['lick_authentication']['signatures'][version]['signature'][:32] + "..."
    status = data['lick_authentication']['signatures'][version]['status']
    lick_data.append([version.upper(), sig, status])

lick_table = Table(lick_data, colWidths=[1.5*inch, 3.5*inch, 1*inch])
lick_table.setStyle(TableStyle([
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 0), (-1, -1), 9),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ('TOPPADDING', (0, 0), (-1, -1), 6),
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fff5f5')),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#feb2b2')),
    ('ALIGN', (2, 0), (2, -1), 'CENTER'),
]))
elements.append(lick_table)
elements.append(Spacer(1, 15))

# Compliance
elements.append(Paragraph("COMPLIANCE", section_style))
compliance_data = [
    ["AML Check:", data['compliance']['aml_check']],
    ["KYC Verified:", "Yes" if data['compliance']['kyc_verified'] else "No"],
    ["Sanctions Screening:", data['compliance']['sanctions_screening']],
    ["PEP Check:", data['compliance']['pep_check']],
]
compliance_table = Table(compliance_data, colWidths=[2*inch, 4*inch])
compliance_table.setStyle(TableStyle([
    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 0), (-1, -1), 10),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ('TOPPADDING', (0, 0), (-1, -1), 8),
    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fffaf0')),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fbd38d')),
]))
elements.append(compliance_table)
elements.append(Spacer(1, 15))

# Signatories
elements.append(Paragraph("SIGNATORIES", section_style))
sig_data = [["Name", "Title", "Role"]]
for sig in data['signatories']:
    sig_data.append([sig['name'], sig['title'], sig['role']])

sig_table = Table(sig_data, colWidths=[2.5*inch, 2*inch, 1.5*inch])
sig_table.setStyle(TableStyle([
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ('FONTSIZE', (0, 0), (-1, -1), 9),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ('TOPPADDING', (0, 0), (-1, -1), 6),
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
]))
elements.append(sig_table)
elements.append(Spacer(1, 20))

# Document Hash
elements.append(Paragraph("DOCUMENT VERIFICATION", section_style))
elements.append(Paragraph(f"Document Hash: {data['document_hash']}", normal_style))
elements.append(Paragraph(f"Audit Trail Hash: {data['audit_trail']['trail_hash']}", normal_style))
elements.append(Spacer(1, 30))

# Footer
footer_style = ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER, textColor=colors.gray)
elements.append(Paragraph("This document is electronically generated and verified by KoreNet Financial Infrastructure", footer_style))
elements.append(Paragraph("Kore Society Sovereign DAO CoOperative | KoreNet v77777.7.7", footer_style))

# Build PDF
doc.build(elements)
print(f"PDF generated: {pdf_path}")
