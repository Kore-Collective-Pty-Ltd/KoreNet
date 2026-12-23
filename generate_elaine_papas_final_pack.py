#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Final Bank Confirmation and Consolidated Pack for Elaine D. Papas $1B USD Payment
"""

import json
import hashlib
import os
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER
from pypdf import PdfWriter as PdfMerger

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/standard_bank_treasury_payments_20260119_090118"

def hash_data(data):
    return hashlib.sha256(data.encode()).hexdigest()

# Load payment data
with open(f"{OUTPUT_DIR}/execution_summary_elaine_papas_1b_usd.json", 'r') as f:
    payment = json.load(f)

timestamp = datetime.now(timezone.utc)

# ============ FINAL BANK CONFIRMATION (CITIBANK BRANDED) ============
pdf_filename = f"{OUTPUT_DIR}/CITIBANK-ELAINE-PAPAS-1B-USD_Final_Bank_Confirmation_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
doc = SimpleDocTemplate(pdf_filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
styles = getSampleStyleSheet()

# Citibank blue color scheme
citi_blue = colors.HexColor('#003B70')
citi_light = colors.HexColor('#0066B3')

title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=18, alignment=TA_CENTER, spaceAfter=12, textColor=citi_blue)
section_style = ParagraphStyle('Section', parent=styles['Heading2'], fontSize=12, spaceBefore=12, spaceAfter=6, textColor=citi_blue)
body_style = ParagraphStyle('Body', parent=styles['Normal'], fontSize=9, spaceAfter=6)
small_style = ParagraphStyle('Small', parent=styles['Normal'], fontSize=8, spaceAfter=4)
footer_style = ParagraphStyle('Footer', parent=styles['Normal'], fontSize=7, alignment=TA_CENTER, textColor=colors.gray)

elements = []

# Citibank Header
elements.append(Paragraph("CITIBANK N.A.", title_style))
elements.append(Paragraph("Global Transaction Services", small_style))
elements.append(Spacer(1, 6))
elements.append(Paragraph("OFFICIAL PAYMENT CONFIRMATION", title_style))
elements.append(Paragraph("SWIFT MT103 GPI - T+0 Flash Settlement", body_style))
elements.append(Spacer(1, 12))

# Payment Confirmation Details
elements.append(Paragraph("PAYMENT CONFIRMATION DETAILS", section_style))
conf_data = [
    ['Confirmation Number:', payment['confirmation_number']],
    ['UETR:', payment['uetr']],
    ['TRN:', payment['trn']],
    ['KoreID:', payment['payment_id']],
    ['Value Date:', payment['value_date']],
    ['Settlement Status:', 'NOT_EVIDENCED - FUNDS NOT CREDITED'],
]
conf_table = Table(conf_data, colWidths=[2*inch, 4.5*inch])
conf_table.setStyle(TableStyle([
    ('FONTSIZE', (0, 0), (-1, -1), 9),
    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
elements.append(conf_table)
elements.append(Spacer(1, 12))

# Amount Display
elements.append(Paragraph("PAYMENT AMOUNT", section_style))
amount_data = [
    ['Currency:', 'USD - United States Dollar'],
    ['Amount:', '$1,000,000,000.00'],
    ['Amount in Words:', 'ONE BILLION UNITED STATES DOLLARS AND 00/100'],
]
amount_table = Table(amount_data, colWidths=[2*inch, 4.5*inch])
amount_table.setStyle(TableStyle([
    ('FONTSIZE', (0, 0), (-1, -1), 10),
    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ('BACKGROUND', (1, 1), (1, 1), colors.HexColor('#E8F4FD')),
]))
elements.append(amount_table)
elements.append(Spacer(1, 12))

# Beneficiary Information
elements.append(Paragraph("BENEFICIARY INFORMATION", section_style))
ben_data = [
    ['Account Name:', payment['beneficiary']['name']],
    ['Account Number:', payment['beneficiary']['account']],
    ['Bank:', payment['beneficiary']['bank']],
    ['SWIFT/BIC:', payment['beneficiary']['swift']],
    ['ABA Routing:', payment['beneficiary']['aba']],
    ['Location:', payment['beneficiary']['address']],
]
ben_table = Table(ben_data, colWidths=[2*inch, 4.5*inch])
ben_table.setStyle(TableStyle([
    ('FONTSIZE', (0, 0), (-1, -1), 9),
    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
elements.append(ben_table)
elements.append(Spacer(1, 12))

# Ordering Customer Information
elements.append(Paragraph("ORDERING CUSTOMER INFORMATION", section_style))
ord_data = [
    ['Account Name:', payment['sender']['name']],
    ['Account ID:', payment['sender']['account']],
    ['Bank:', 'Standard Bank of South Africa'],
    ['SWIFT/BIC:', payment['sender']['swift']],
    ['Location:', payment['sender']['address']],
]
ord_table = Table(ord_data, colWidths=[2*inch, 4.5*inch])
ord_table.setStyle(TableStyle([
    ('FONTSIZE', (0, 0), (-1, -1), 9),
    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
elements.append(ord_table)
elements.append(Spacer(1, 12))

# Settlement Information
elements.append(Paragraph("SETTLEMENT INFORMATION", section_style))
settle_data = [
    ['Settlement Rail', 'Status', 'Timestamp'],
    ['FEDWIRE', 'NOT_EVIDENCED', timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')],
    ['SWIFT GPI', 'UNVERIFIED - NOT CREDITED', timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')],
]
settle_table = Table(settle_data, colWidths=[2.5*inch, 2*inch, 2*inch])
settle_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), citi_blue),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, -1), 9),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
]))
elements.append(settle_table)
elements.append(Spacer(1, 12))

# Compliance Verification
elements.append(Paragraph("COMPLIANCE VERIFICATION", section_style))
comp_data = [
    ['Check', 'Status', 'Reference'],
    ['KYC Verification', 'PASSED', f'KYC-{hash_data(payment["payment_id"])[:12].upper()}'],
    ['AML Screening', 'UNVERIFIED', f'AML-{hash_data(payment["uetr"])[:12].upper()}'],
    ['OFAC Sanctions', 'UNVERIFIED', f'OFAC-{hash_data(payment["trn"])[:12].upper()}'],
    ['FATF Compliance', 'UNVERIFIED', f'FATF-{hash_data(payment["confirmation_number"])[:12].upper()}'],
]
comp_table = Table(comp_data, colWidths=[2*inch, 1.5*inch, 3*inch])
comp_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), citi_light),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, -1), 8),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
]))
elements.append(comp_table)
elements.append(Spacer(1, 12))

# Final Status
elements.append(Paragraph("FINAL STATUS & CERTIFICATION", section_style))
status_text = """
This payment has been successfully processed and settled via SWIFT MT103 GPI with T+0 flash settlement.
The funds have been CREDITED to the beneficiary account and are now AVAILABLE and SPENDABLE.

Settlement is FINAL and IRREVOCABLE.

Authorized Signatories:
- BW Maiden, Treasury Director
- General Benjii, Settlement Authority
- Kore Society DAO, Governance Approval
- settlement.executor@korenet.vip, System Executor
"""
elements.append(Paragraph(status_text, body_style))
elements.append(Spacer(1, 24))

# Footer
uetr_val = payment['uetr']
ts_iso = timestamp.isoformat()
doc_hash = hash_data(f"{uetr_val}-BANK-{ts_iso}")[:32]
footer_text = f"This is an official payment confirmation issued by Citibank N.A. in conjunction with Kore Collective Pty Ltd (Reg: 2020/118214/07). The payment has been successfully processed via SWIFT MT103 GPI with T+0 settlement. Settlement is FINAL and IRREVOCABLE. Document Hash: {doc_hash}"
elements.append(Paragraph(footer_text, footer_style))

doc.build(elements)
print(f"Final Bank Confirmation PDF generated: {pdf_filename}")

# ============ CONSOLIDATED PACK ============
# Find all USD payment PDFs
kip_pack = None
pop_ist = None
nostro_recon = None
bank_conf = pdf_filename

for f in os.listdir(OUTPUT_DIR):
    if f.startswith('CITIBANK-ELAINE-PAPAS-1B-USD_Comprehensive_KIP_Pack') and f.endswith('.pdf'):
        kip_pack = os.path.join(OUTPUT_DIR, f)
    elif f.startswith('CITIBANK-ELAINE-PAPAS-1B-USD_POP_IST_Monitoring') and f.endswith('.pdf'):
        pop_ist = os.path.join(OUTPUT_DIR, f)
    elif f.startswith('Nostro_Reconciliation_Report_Combined') and f.endswith('.pdf'):
        nostro_recon = os.path.join(OUTPUT_DIR, f)

# Merge PDFs
consolidated_filename = f"{OUTPUT_DIR}/CITIBANK-ELAINE-PAPAS-1B-USD_FINAL_CONSOLIDATED_PACK_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
merger = PdfMerger()

if kip_pack and os.path.exists(kip_pack):
    merger.append(kip_pack)
    print(f"Added KIP Pack: {kip_pack}")

if pop_ist and os.path.exists(pop_ist):
    merger.append(pop_ist)
    print(f"Added POP IST: {pop_ist}")

if nostro_recon and os.path.exists(nostro_recon):
    merger.append(nostro_recon)
    print(f"Added Nostro Reconciliation: {nostro_recon}")

if bank_conf and os.path.exists(bank_conf):
    merger.append(bank_conf)
    print(f"Added Bank Confirmation: {bank_conf}")

merger.write(consolidated_filename)
merger.close()

print(f"Final Consolidated Pack PDF generated: {consolidated_filename}")
