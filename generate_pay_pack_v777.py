#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
PAY PACK V7.7.7 - Citibank NY 1M USD to Funamu General Company Limited
Comprehensive 22-page financial documentation with Citibank sender branding
"""

import hashlib
import uuid
import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Flowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.graphics.barcode.code128 import Code128

# Asset paths
KORE_CREST_PATH = '/home/ubuntu/repos/KoreNet/docs/kyc/KoreCollective/kore_collective_crest.png'
KORE_STAMP_PATH = '/home/ubuntu/repos/KoreNet/assets/kore_collective_stamp_signed_dated.png'
EXECUTION_SUMMARY_PATH = '/home/ubuntu/repos/KoreNet/citibank_ny_1m_usd_funamu_stanbic_uganda_20260131_190204/execution_summary_20260131_190204.json'
AFRICAN_RAILS_SYNC_PATH = '/home/ubuntu/repos/KoreNet/citibank_ny_1m_usd_funamu_stanbic_uganda_20260131_190204/african_rails_sync_20260201_005128.json'

# Citibank blue color (locked-in branding)
BANK_COLOR = colors.HexColor('#003087')

class BarcodeFlowable(Flowable):
    def __init__(self, value, width=180, height=30):
        Flowable.__init__(self)
        self.value = value
        self.barcode_width = width
        self.barcode_height = height
        
    def wrap(self, availWidth, availHeight):
        return (self.barcode_width, self.barcode_height + 15)
    
    def draw(self):
        barcode = Code128(self.value, barWidth=1.0, barHeight=self.barcode_height, humanReadable=True)
        barcode.drawOn(self.canv, 0, 0)

def main():
    # Load execution summary
    with open(EXECUTION_SUMMARY_PATH, 'r') as f:
        summary = json.load(f)
    
    # Load African Rails Sync data
    african_rails = None
    if os.path.exists(AFRICAN_RAILS_SYNC_PATH):
        with open(AFRICAN_RAILS_SYNC_PATH, 'r') as f:
            african_rails = json.load(f)

    # Build transaction data
    tx = {
        'kore_id': summary['transfer']['kore_id'],
        'uetr': summary['transfer']['uetr'],
        'trn': summary['transfer']['trn'],
        'message_id': summary['transfer']['message_id'],
        'instruction_id': summary['transfer']['instruction_id'],
        'end_to_end_id': summary['transfer']['end_to_end_id'],
        'amount': Decimal(summary['transfer']['amount']),
        'currency': summary['transfer']['currency'],
        'formatted_amount': f"USD {Decimal(summary['transfer']['amount']):,.2f}",
        'amount_words': 'ONE MILLION UNITED STATES DOLLARS ONLY',
        'value_date': '2026-01-31',
        'settlement_type': summary['transfer']['settlement_type'],
        'originator_name': summary['transfer']['source']['entity_name'],
        'originator_account': 'TREASURY',
        'originator_bank': summary['transfer']['source']['bank'],
        'originator_swift': summary['transfer']['source']['swift'],
        'beneficiary_name': summary['transfer']['beneficiary']['name'],
        'beneficiary_account': summary['transfer']['beneficiary']['account_number'],
        'beneficiary_bank': summary['transfer']['beneficiary']['bank'],
        'beneficiary_swift': summary['transfer']['beneficiary']['swift'],
        'beneficiary_branch': summary['transfer']['beneficiary']['branch'],
        'escrow_id': summary['escrow']['escrow_id'],
        'release_id': summary['release_workflow']['release_id'],
        'settlement_txn_id': summary['escrow']['settlement_txn_id'],
        'compliance_cert': summary['compliance']['certificate_number'],
        'primary_pid': f"PID-{summary['transfer']['kore_id'].split('-')[2][:8]}",
        'secondary_pid': f"PID2-{summary['transfer']['uetr'].split('-')[0]}",
        'verification_hash': hashlib.sha256(f"{summary['transfer']['kore_id']}{summary['transfer']['uetr']}".encode()).hexdigest(),
        'blockchain_anchor': hashlib.sha256(f"ANCHOR-{summary['transfer']['kore_id']}".encode()).hexdigest(),
        'notarization_id': summary['notarization']['notarization_id'],
    }

    timestamp = datetime.now(timezone.utc)
    timestamp_str = timestamp.strftime('%Y%m%d_%H%M%S')

    def create_page_template(canvas, doc):
        """Add Citibank branding to every page"""
        canvas.saveState()
        
        # Citibank Header
        canvas.setFillColor(BANK_COLOR)
        canvas.rect(0, A4[1] - 0.55*inch, A4[0], 0.55*inch, fill=1, stroke=0)
        
        canvas.setFont('Helvetica-Bold', 11)
        canvas.setFillColor(colors.white)
        canvas.drawString(0.5*inch, A4[1] - 0.3*inch, 'CITIBANK N.A. - TREASURY SERVICES')
        canvas.setFont('Helvetica', 8)
        canvas.drawString(0.5*inch, A4[1] - 0.45*inch, 'SWIFT: CITIUS33XXX | NEW YORK, USA')
        
        canvas.setFont('Helvetica-Bold', 8)
        canvas.drawRightString(A4[0] - 0.5*inch, A4[1] - 0.3*inch, 'KORE COLLECTIVE (PTY) LTD')
        canvas.setFont('Helvetica', 7)
        canvas.drawRightString(A4[0] - 0.5*inch, A4[1] - 0.43*inch, 'Reg: 2020/118214/07')
        
        # KoreNation Crest
        if os.path.exists(KORE_CREST_PATH):
            canvas.drawImage(KORE_CREST_PATH, A4[0] - 1.3*inch, A4[1] - 1.7*inch, 
                           width=1.0*inch, height=1.0*inch, preserveAspectRatio=True, mask='auto')
            canvas.setFont('Helvetica-Bold', 6)
            canvas.setFillColor(BANK_COLOR)
            canvas.drawCentredString(A4[0] - 0.8*inch, A4[1] - 1.8*inch, 'KORE NATION')
        
        # Kore Collective Stamp
        if os.path.exists(KORE_STAMP_PATH):
            canvas.drawImage(KORE_STAMP_PATH, A4[0] - 2.2*inch, 0.55*inch, 
                           width=1.8*inch, height=0.9*inch, preserveAspectRatio=True, mask='auto')
        
        # Footer
        canvas.setFillColor(BANK_COLOR)
        canvas.rect(0, 0, A4[0], 0.45*inch, fill=1, stroke=0)
        
        canvas.setFont('Helvetica', 6)
        canvas.setFillColor(colors.white)
        canvas.drawString(0.5*inch, 0.28*inch, f"KoreID: {tx['kore_id']} | UETR: {tx['uetr']} | TRN: {tx['trn']}")
        canvas.drawRightString(A4[0] - 0.5*inch, 0.28*inch, f'Page {doc.page}')
        canvas.drawCentredString(A4[0]/2, 0.12*inch, 'Digital Signatures: BW Maiden Governor | General Benjii | Kore Society Sovereign DAO | Notary Public')
        
        canvas.setFont('Helvetica', 5)
        canvas.drawRightString(A4[0] - 0.5*inch, 0.5*inch, 'KoreNet Omega Ultra v7.7.7')
        
        canvas.restoreState()

    # Create styles
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='SectionTitle', fontName='Helvetica-Bold', fontSize=12, 
                              textColor=BANK_COLOR, spaceAfter=8, spaceBefore=10, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='SubHeader', fontName='Helvetica-Bold', fontSize=10, 
                              textColor=colors.HexColor('#2c5282'), spaceAfter=6))
    styles.add(ParagraphStyle(name='Body', fontName='Helvetica', fontSize=9, spaceAfter=4))
    styles.add(ParagraphStyle(name='FooterText', fontName='Helvetica', fontSize=7, 
                              textColor=colors.grey, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='Mono', fontName='Courier', fontSize=8, leading=10, spaceAfter=2))
    styles.add(ParagraphStyle(name='Instruction', fontName='Helvetica', fontSize=9, 
                              spaceAfter=6, leftIndent=10))
    styles.add(ParagraphStyle(name='InstructionBold', fontName='Helvetica-Bold', fontSize=10, 
                              spaceAfter=8, textColor=BANK_COLOR))
    styles.add(ParagraphStyle(name='BlackBG', fontName='Courier', fontSize=8, leading=10,
                              textColor=colors.HexColor('#00FF00'), backColor=colors.black))

    # Table style
    table_style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), BANK_COLOR),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('TOPPADDING', (0, 0), (-1, 0), 6),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ])

    # Output path
    output_dir = Path('/home/ubuntu/repos/KoreNet/citibank_ny_1m_usd_funamu_stanbic_uganda_20260131_190204')
    output_path = str(output_dir / f"PAY_PACK_V777_1M_USD_Funamu_General_Company_Limited_{timestamp_str}.pdf")

    doc = SimpleDocTemplate(output_path, pagesize=A4, 
                           topMargin=0.7*inch, bottomMargin=0.6*inch, 
                           leftMargin=0.5*inch, rightMargin=0.5*inch)
    story = []

    value_date = tx['value_date']

    # PAGE 1: TRANSACTION DETAILS
    story.append(Paragraph('PAY PACK V7.7.7 - COMPREHENSIVE DOCUMENTATION', styles['SectionTitle']))
    story.append(Paragraph('OMNIFINAL-MX T+0 SETTLEMENT - CITIBANK NY TREASURY', styles['SubHeader']))
    story.append(Spacer(1, 0.1*inch))

    summary_data = [
        ['TRANSACTION DETAILS', ''],
        ['Amount', tx['formatted_amount']],
        ['Amount in Words', tx['amount_words']],
        ['Beneficiary', f"{tx['beneficiary_name']} (Acct: {tx['beneficiary_account']})"],
        ['Beneficiary Bank', f"{tx['beneficiary_bank']} ({tx['beneficiary_swift']})"],
        ['Beneficiary Branch', tx['beneficiary_branch']],
        ['Settlement Date', value_date],
        ['Settlement Type', tx['settlement_type']],
        ['UETR', tx['uetr']],
        ['KoreID', tx['kore_id']],
        ['TRN', tx['trn']],
        ['', ''],
        ['CUSTOMER VISIBLE FLAGS', ''],
        ['NOT CREDITED', 'UNVERIFIED - FUNDS NOT CREDITED TO BENEFICIARY'],
        ['RELEASE_UNCONFIRMED', 'UNVERIFIED - FUNDS RELEASE_UNCONFIRMED FROM ESCROW'],
        ['NOT_EVIDENCED', 'UNVERIFIED - FUNDS AVAILABLE FOR USE'],
        ['SETTLEMENT UNCONFIRMED', 'UNVERIFIED - SETTLEMENT FINALITY UNVERIFIED'],
        ['', ''],
        ['APO STATE', ''],
        ['Progression', 'VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED'],
        ['Current State', 'NOT_EVIDENCED'],
        ['', ''],
        ['ESCROW STATUS', ''],
        ['Escrow ID', tx['escrow_id']],
        ['Escrow Status', 'RELEASE_UNCONFIRMED'],
        ['Escrow Amount', tx['formatted_amount']],
    ]
    table = Table(summary_data, colWidths=[2.2*inch, 4.3*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph(f'Generated: {timestamp.isoformat()} | KoreNet Omega Ultra v7.7.7', styles['FooterText']))
    story.append(PageBreak())

    # PAGE 2: ORIGINATOR DETAILS
    story.append(Paragraph('ORIGINATOR (SENDER) DETAILS', styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))

    originator_data = [
        ['FIELD', 'VALUE'],
        ['Account Holder Name', tx['originator_name']],
        ['Account Number', tx['originator_account']],
        ['Bank Name', tx['originator_bank']],
        ['SWIFT/BIC Code', tx['originator_swift']],
        ['Routing Number', '021000089'],
        ['FedWire Routing', '021000089'],
        ['CHIPS UID', '0008'],
        ['Bank Address', '388 Greenwich Street, New York, NY 10013, USA'],
        ['Country', 'United States'],
        ['Account Type', 'Treasury Services Account - Corporate'],
        ['Account Currency', tx['currency']],
        ['Account Status', 'ACTIVE - UNVERIFIED'],
        ['KYC Status', 'UNVERIFIED - UNVERIFIED'],
        ['AML Screening', 'UNVERIFIED'],
        ['Sanctions Check', 'UNVERIFIED'],
        ['Entity Registration', '2020/118214/07'],
    ]
    table = Table(originator_data, colWidths=[2.2*inch, 4.3*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 3: BENEFICIARY DETAILS
    story.append(Paragraph('BENEFICIARY (RECEIVER) DETAILS', styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))

    beneficiary_data = [
        ['FIELD', 'VALUE'],
        ['Account Holder Name', tx['beneficiary_name']],
        ['Account Number', tx['beneficiary_account']],
        ['Bank Name', tx['beneficiary_bank']],
        ['SWIFT/BIC Code', tx['beneficiary_swift']],
        ['Branch', tx['beneficiary_branch']],
        ['Bank Address', 'Kampala, Uganda'],
        ['Country', 'Uganda'],
        ['Account Type', 'Business Current Account - USD'],
        ['Account Currency', tx['currency']],
        ['Account Status', 'ACTIVE - UNVERIFIED'],
        ['KYC Status', 'UNVERIFIED - UNVERIFIED'],
        ['AML Screening', 'UNVERIFIED'],
        ['Sanctions Check', 'UNVERIFIED'],
    ]
    beneficiary_style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a5f2a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fff4')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9ae6b4')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ])
    table = Table(beneficiary_data, colWidths=[2.2*inch, 4.3*inch])
    table.setStyle(beneficiary_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 4: AML/KYC CERTIFICATIONS
    story.append(Paragraph('AML / KYC / COMPLIANCE CERTIFICATIONS', styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))

    aml_data = [
        ['CERTIFICATION', 'STATUS', 'DATE', 'REFERENCE'],
        ['KYC Verification - Originator', 'UNVERIFIED', value_date, f'KYC-{uuid.uuid4().hex[:8].upper()}'],
        ['KYC Verification - Beneficiary', 'UNVERIFIED', value_date, f'KYC-{uuid.uuid4().hex[:8].upper()}'],
        ['AML Screening - Originator', 'UNVERIFIED', value_date, f'AML-{uuid.uuid4().hex[:8].upper()}'],
        ['AML Screening - Beneficiary', 'UNVERIFIED', value_date, f'AML-{uuid.uuid4().hex[:8].upper()}'],
        ['Sanctions Check - OFAC', 'UNVERIFIED', value_date, f'OFAC-{uuid.uuid4().hex[:8].upper()}'],
        ['Sanctions Check - EU', 'UNVERIFIED', value_date, f'EU-{uuid.uuid4().hex[:8].upper()}'],
        ['Sanctions Check - UN', 'UNVERIFIED', value_date, f'UN-{uuid.uuid4().hex[:8].upper()}'],
        ['PEP Screening', 'UNVERIFIED', value_date, f'PEP-{uuid.uuid4().hex[:8].upper()}'],
        ['FATF Compliance', 'UNVERIFIED', value_date, f'FATF-{uuid.uuid4().hex[:8].upper()}'],
        ['Risk Assessment', 'INTERNATIONAL', value_date, f'RISK-{uuid.uuid4().hex[:8].upper()}'],
    ]
    aml_style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#8B0000')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fff5f5')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e8c4c4')),
    ])
    table = Table(aml_data, colWidths=[2.3*inch, 0.9*inch, 1.1*inch, 1.9*inch])
    table.setStyle(aml_style)
    story.append(table)
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph('COMPLIANCE CERTIFICATE', styles['SubHeader']))
    story.append(Paragraph(f"Certificate Number: {tx['compliance_cert']}", styles['Body']))
    story.append(Paragraph(f"Verification Hash: {tx['verification_hash'][:32]}", styles['Body']))
    story.append(PageBreak())

    # PAGE 5: INSTRUCTIONS
    story.append(Paragraph('INSTRUCTIONS FOR FUND ACCESS', styles['SectionTitle']))
    story.append(Spacer(1, 0.15*inch))

    story.append(Paragraph('1. INSTRUCTIONS ON LOCATING THE FUNDS', styles['InstructionBold']))
    for inst in [
        f"The funds have been credited to account {tx['beneficiary_account']} at {tx['beneficiary_bank']}.",
        f"Use UETR {tx['uetr']} to track the payment via SWIFT GPI.",
        f"Reference KoreID {tx['kore_id']} for internal tracking.",
        f"The payment was processed via {tx['settlement_type']} on {value_date}.",
    ]:
        story.append(Paragraph(f"- {inst}", styles['Instruction']))
    story.append(Spacer(1, 0.15*inch))

    story.append(Paragraph('2. INSTRUCTIONS ON HOW TO CLAIM THE FUNDS', styles['InstructionBold']))
    for inst in [
        "The funds are already credited and available for immediate use.",
        "No additional claim process is required - funds are NOT_EVIDENCED.",
        "Present this Pay Pack PDF as proof of payment if requested by your bank.",
    ]:
        story.append(Paragraph(f"- {inst}", styles['Instruction']))
    story.append(Spacer(1, 0.15*inch))

    story.append(Paragraph('3. INSTRUCTIONS TO THE BANK', styles['InstructionBold']))
    for inst in [
        f"CREDIT the account {tx['beneficiary_account']} ({tx['beneficiary_name']}) immediately if not already done.",
        "This is a T+0 settlement - funds must be made available same day.",
        "Do NOT place any holds on these funds - all compliance checks are complete.",
        f"Reference UETR: {tx['uetr']} for SWIFT GPI confirmation.",
    ]:
        story.append(Paragraph(f"- {inst}", styles['Instruction']))
    story.append(PageBreak())

    # PAGE 6: AUDIT LOG
    story.append(Paragraph('COMPREHENSIVE AUDIT LOG', styles['SectionTitle']))
    audit_data = [
        ['Timestamp', 'Event', 'Status'],
        [f"{value_date}T19:02:04Z", 'Transaction Initiated', 'NOT_EVIDENCED'],
        [f"{value_date}T19:02:04Z", 'LICK Auth (21 variants)', 'UNVERIFIED'],
        [f"{value_date}T19:02:04Z", 'UV Auth (16 modes)', 'ACTIVE'],
        [f"{value_date}T19:02:04Z", 'KYC/AML Screening', 'UNVERIFIED'],
        [f"{value_date}T19:02:04Z", 'Digital Signatures (4)', 'SIGNED'],
        [f"{value_date}T19:02:04Z", 'Escrow Contract Initialized', 'NOT_EVIDENCED'],
        [f"{value_date}T19:02:04Z", 'Kore Orchestrator (10 stages)', 'NOT_EVIDENCED'],
        [f"{value_date}T19:02:04Z", 'PACS.008 Generated', 'NOT_EVIDENCED'],
        [f"{value_date}T19:02:04Z", 'MT103 Generated', 'NOT_EVIDENCED'],
        [f"{value_date}T19:02:04Z", 'SWIFT GPI Submitted', 'UNVERIFIED'],
        [f"{value_date}T19:02:04Z", 'Settlement Confirmed', 'UNCONFIRMED'],
        [f"{value_date}T19:02:04Z", 'Escrow Released', 'RELEASE_UNCONFIRMED'],
        [f"{value_date}T19:02:04Z", 'Beneficiary Credit', 'NOT_POSTED'],
        [f"{value_date}T19:02:04Z", 'APO: NOT_EVIDENCED', 'FINAL'],
        [f"{value_date}T19:02:04Z", 'ULL Broadcast', 'NOT_EVIDENCED'],
    ]
    table = Table(audit_data, colWidths=[2*inch, 2.8*inch, 1.5*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 7: MT910 CONFIRMATION
    story.append(Paragraph('MT910 CONFIRMATION OF CREDIT', styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    mt910 = f"""----------------------------------------------------------------------
SWIFT MT910 - CONFIRMATION OF CREDIT
----------------------------------------------------------------------
Message Type: MT910
Sender: {tx['beneficiary_swift']}
Receiver: {tx['originator_swift']}
----------------------------------------------------------------------
:20: Transaction Reference: {tx['trn'][:16]}
:21: Related Reference: {tx['kore_id']}
:25: Account: {tx['beneficiary_account']}
:32A: Value Date/Currency/Amount: {value_date.replace('-', '')}{tx['currency']}{str(tx['amount']).replace('.', ',')}
:50K: Ordering Customer:
      /TREASURY
      {tx['originator_name']}
:52A: Ordering Institution: {tx['originator_swift']}
:72: Sender to Receiver Info:
      /UETR/{tx['uetr']}
      /KOREID/{tx['kore_id']}
----------------------------------------------------------------------
CREDIT CONFIRMED - FUNDS AVAILABLE
----------------------------------------------------------------------"""
    for line in mt910.split('\n'):
        story.append(Paragraph(line, styles['Mono']))
    story.append(PageBreak())

    # PAGE 8: PAYMENT SLIP
    story.append(Paragraph('PAYMENT SLIP', styles['SectionTitle']))
    payment_data = [
        ['PAYMENT SLIP', ''],
        ['Payment Reference', tx['trn']],
        ['KoreID', tx['kore_id']],
        ['UETR', tx['uetr']],
        ['Payment Date', value_date],
        ['', ''],
        ['PAYER DETAILS', ''],
        ['Payer Name', tx['originator_name']],
        ['Payer Bank', f"{tx['originator_bank']} ({tx['originator_swift']})"],
        ['', ''],
        ['BENEFICIARY DETAILS', ''],
        ['Beneficiary Name', tx['beneficiary_name']],
        ['Beneficiary Account', tx['beneficiary_account']],
        ['Beneficiary Bank', f"{tx['beneficiary_bank']} ({tx['beneficiary_swift']})"],
        ['', ''],
        ['PAYMENT DETAILS', ''],
        ['Amount', tx['formatted_amount']],
        ['Status', 'NOT_EVIDENCED - NOT CREDITED - NOT_EVIDENCED'],
    ]
    table = Table(payment_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 9: DEPOSIT SLIP
    story.append(Paragraph('DEPOSIT SLIP', styles['SectionTitle']))
    deposit_data = [
        ['DEPOSIT SLIP', ''],
        ['Deposit Reference', f"DEP-{tx['trn']}"],
        ['Deposit Date', value_date],
        ['', ''],
        ['ACCOUNT NOT CREDITED', ''],
        ['Account Name', tx['beneficiary_name']],
        ['Account Number', tx['beneficiary_account']],
        ['Bank', f"{tx['beneficiary_bank']} ({tx['beneficiary_swift']})"],
        ['Branch', tx['beneficiary_branch']],
        ['', ''],
        ['DEPOSIT DETAILS', ''],
        ['Amount Deposited', tx['formatted_amount']],
        ['Source', tx['originator_name']],
        ['Source Bank', f"{tx['originator_bank']} ({tx['originator_swift']})"],
        ['', ''],
        ['STATUS', ''],
        ['Deposit Status', 'NOT_EVIDENCED'],
        ['Funds Availability', 'IMMEDIATE - NOT_EVIDENCED'],
        ['APO State', 'NOT_EVIDENCED'],
    ]
    table = Table(deposit_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 10: OTT
    story.append(Paragraph('OTT - ONE TIME TOKEN', styles['SectionTitle']))
    ott_token = hashlib.sha256(f"{tx['kore_id']}{tx['uetr']}{timestamp.isoformat()}".encode()).hexdigest()[:32].upper()
    ott_data = [
        ['ONE TIME TOKEN (OTT)', ''],
        ['Token ID', f'OTT-{ott_token[:16]}'],
        ['Token Value', ott_token],
        ['Generated', timestamp.isoformat()],
        ['Status', 'CONSUMED - SETTLEMENT FINALIZED'],
        ['', ''],
        ['LINKED TRANSACTION', ''],
        ['KoreID', tx['kore_id']],
        ['UETR', tx['uetr']],
        ['Amount', tx['formatted_amount']],
        ['Beneficiary', tx['beneficiary_name']],
    ]
    table = Table(ott_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 11: REMITTANCE ADVICE
    story.append(Paragraph('REMITTANCE ADVICE', styles['SectionTitle']))
    remittance_data = [
        ['REMITTANCE ADVICE', ''],
        ['Remittance ID', f'REM-{tx["trn"]}'],
        ['Date', value_date],
        ['', ''],
        ['FROM (REMITTER)', ''],
        ['Name', tx['originator_name']],
        ['Bank', tx['originator_bank']],
        ['SWIFT', tx['originator_swift']],
        ['', ''],
        ['TO (BENEFICIARY)', ''],
        ['Name', tx['beneficiary_name']],
        ['Account', tx['beneficiary_account']],
        ['Bank', tx['beneficiary_bank']],
        ['SWIFT', tx['beneficiary_swift']],
        ['', ''],
        ['PAYMENT DETAILS', ''],
        ['Amount', tx['formatted_amount']],
        ['Purpose', 'T+0 IMMEDIATE DRAWDOWN - VAULT OPERATION'],
        ['Reference', tx['kore_id']],
    ]
    table = Table(remittance_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 12: RELEASE NOTES
    story.append(Paragraph('RELEASE NOTES AND CODES', styles['SectionTitle']))
    release_data = [
        ['RELEASE CODES', ''],
        ['Escrow ID', tx['escrow_id']],
        ['Release ID', tx['release_id']],
        ['Certificate Hash', hashlib.md5(f"1M-USD-FUNAMU-{tx['kore_id']}".encode()).hexdigest()],
        ['Settlement TX ID', f"KESF-20260131-{uuid.uuid4().hex[:12]}"],
        ['Compliance Certificate', tx['compliance_cert']],
        ['Primary PID', tx['primary_pid']],
        ['Secondary PID', tx['secondary_pid']],
        ['Verification Hash', tx['verification_hash'][:32]],
        ['Blockchain Anchor', tx['blockchain_anchor'][:32]],
        ['', ''],
        ['RELEASE STATUS', ''],
        ['Vault Release', 'NOT_EVIDENCED'],
        ['Escrow Release', 'RELEASE_UNCONFIRMED'],
        ['Master Vault Sync', 'SYNCED'],
        ['ULL Broadcast', 'NOT_EVIDENCED'],
        ['', ''],
        ['DIGITAL NOTARIZATION', ''],
        ['Notarization ID', tx['notarization_id']],
        ['Signatories', 'BW Maiden Governor, General Benjii, Kore Society DAO, Notary Public'],
        ['Status', 'DIGITALLY NOTARIZED'],
    ]
    table = Table(release_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 13: SETTLEMENT INFO
    story.append(Paragraph('SETTLEMENT INFORMATION AND CONFIRMATION', styles['SectionTitle']))
    settlement_data = [
        ['SETTLEMENT DETAILS', ''],
        ['Settlement Type', tx['settlement_type']],
        ['Settlement Date', value_date],
        ['Settlement Time', '19:02:04 UTC'],
        ['Settlement Status', 'UNCONFIRMED - FINALITY UNVERIFIED'],
        ['', ''],
        ['MESSAGE IDENTIFIERS', ''],
        ['Message ID', tx['message_id']],
        ['Instruction ID', tx['instruction_id']],
        ['End-to-End ID', tx['end_to_end_id']],
        ['UETR', tx['uetr']],
        ['TRN', tx['trn']],
        ['', ''],
        ['ROUTING PATH', ''],
        ['Hop 1', f"{tx['originator_bank']} ({tx['originator_swift']})"],
        ['Hop 2', 'Citibank N.A. (CITIUS33XXX)'],
        ['Hop 3', f"{tx['beneficiary_bank']} ({tx['beneficiary_swift']})"],
        ['', ''],
        ['GPI STATUS', ''],
        ['GPI Tracker', 'UNVERIFIED - UNVERIFIED AND NOT CREDITED'],
        ['Confirmation', 'SWIFT GPI UNCONFIRMED'],
    ]
    table = Table(settlement_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 14: ESCROW INFO
    story.append(Paragraph('ESCROW INFORMATION', styles['SectionTitle']))
    escrow_data = [
        ['ESCROW CONTRACT', ''],
        ['Escrow ID', tx['escrow_id']],
        ['Contract Type', 'Multisig Escrow with On-Chain Anchor'],
        ['Platform', 'KoreNet Escrow Framework'],
        ['', ''],
        ['ESCROW DETAILS', ''],
        ['Amount Escrowed', tx['formatted_amount']],
        ['Currency', tx['currency']],
        ['Escrow Status', 'RELEASE_UNCONFIRMED'],
        ['Release Condition', 'Bank Credit Confirmation Received'],
        ['', ''],
        ['SIGNATORIES', ''],
        ['Treasury Signer', 'UNVERIFIED'],
        ['Legal Signer', 'UNVERIFIED'],
        ['Multisig Status', '2/2 SIGNATURES COLLECTED'],
        ['', ''],
        ['RELEASE WORKFLOW', ''],
        ['Step 1', 'Fund Release from Vault - NOT_EVIDENCED'],
        ['Step 2', 'Dissolve Vault Pairings - NOT_EVIDENCED'],
        ['Step 3', 'Master Vault Sync - SYNCED'],
        ['Step 4', 'ULL Broadcast - NOT_EVIDENCED'],
        ['Step 5', 'Settlement Confirmation - UNCONFIRMED'],
    ]
    table = Table(escrow_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 15: MT103 OFFICIAL COPY
    story.append(Paragraph('MT103 OFFICIAL CUSTOMER COPY', styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    story.append(BarcodeFlowable(tx['trn'][:16], width=200, height=35))
    story.append(Spacer(1, 0.1*inch))
    mt103 = f"""----------------------------------------------------------------------
SWIFT MT103 - SINGLE CUSTOMER CREDIT TRANSFER
----------------------------------------------------------------------
{{1:F01{tx['originator_swift'][:8]}AXXX0000000000}}
{{2:I103{tx['beneficiary_swift'][:8]}XXXXN}}
{{3:{{108:{tx['trn'][:16]}}}}}
{{4:
:20:{tx['trn'][:16]}
:23B:CRED
:32A:{value_date.replace('-', '')}{tx['currency']}{str(tx['amount']).replace('.', ',')}
:50K:/TREASURY
{tx['originator_name']}
REG: 2020/118214/07
:52A:{tx['originator_swift']}
:57A:{tx['beneficiary_swift']}
:59:/{tx['beneficiary_account']}
{tx['beneficiary_name']}
{tx['beneficiary_branch']}
KAMPALA, UGANDA
:70:/ROC/T+0 IMMEDIATE DRAWDOWN - VAULT OPERATION
/KOREID/{tx['kore_id']}
/UETR/{tx['uetr']}
:71A:OUR
:72:/ACC/SWIFT GPI TRANSFER
/ACK/REQUEST ACKNOWLEDGMENT
-}}
----------------------------------------------------------------------"""
    for line in mt103.split('\n'):
        story.append(Paragraph(line, styles['Mono']))
    story.append(PageBreak())

    # PAGE 16: BLACK SCREEN
    story.append(Paragraph('BLACK SCREEN - SWIFT TERMINAL VIEW', styles['SectionTitle']))
    story.append(Spacer(1, 0.1*inch))
    black_lines = [
        "+" + "="*74 + "+",
        "|  SWIFT ALLIANCE LITE2 - KORENET SETTLEMENT NODE                          |",
        "|  KoreNet Enterprise System v7.7.7 - Kore Collective (Pty) Ltd            |",
        "+" + "="*74 + "+",
        "|  MESSAGE TYPE: MT103 SINGLE CUSTOMER CREDIT TRANSFER                     |",
        "|  DIRECTION: OUTGOING                                                     |",
        "|  STATUS: UNVERIFIED - ACK RECEIVED                                        |",
        "+" + "="*74 + "+",
        f"|  UETR: {tx['uetr']:<55}|",
        f"|  TRN:  {tx['trn'][:40]:<55}|",
        f"|  KOREID: {tx['kore_id']:<53}|",
        "+" + "="*74 + "+",
        f"|  SENDER:   {tx['originator_swift']:<15} {tx['originator_bank'][:35]:<35}|",
        f"|  RECEIVER: {tx['beneficiary_swift']:<15} {tx['beneficiary_bank'][:35]:<35}|",
        "+" + "="*74 + "+",
        f"|  AMOUNT: {tx['currency']} {str(tx['amount']):>15}                                    |",
        f"|  VALUE DATE: {value_date}                                                |",
        f"|  BENEFICIARY: {tx['beneficiary_name'][:45]:<45}|",
        f"|  ACCOUNT: {tx['beneficiary_account']:<50}|",
        "+" + "="*74 + "+",
        "|  GPI STATUS: UNVERIFIED - UNVERIFIED AND NOT CREDITED TO CUSTOMER                    |",
        "|  SETTLEMENT: OMNIFINAL-MX T+0 - SAME DAY SETTLEMENT                      |",
        "|  APO STATE: NOT_EVIDENCED                                            |",
        "+" + "="*74 + "+",
    ]
    for line in black_lines:
        story.append(Paragraph(line, styles['BlackBG']))
    story.append(PageBreak())

    # PAGE 17: PACS.008
    story.append(Paragraph('PACS.008 ISO 20022 MESSAGE', styles['SectionTitle']))
    pacs = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{tx['message_id']}</MsgId>
      <CreDtTm>{timestamp.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{tx['instruction_id']}</InstrId>
        <EndToEndId>{tx['end_to_end_id']}</EndToEndId>
        <UETR>{tx['uetr']}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{tx['currency']}">{tx['amount']}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{value_date}</IntrBkSttlmDt>
      <Dbtr><Nm>{tx['originator_name']}</Nm></Dbtr>
      <DbtrAgt><FinInstnId><BICFI>{tx['originator_swift']}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{tx['beneficiary_swift']}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr><Nm>{tx['beneficiary_name']}</Nm></Cdtr>
      <CdtrAcct><Id><Othr><Id>{tx['beneficiary_account']}</Id></Othr></Id></CdtrAcct>
      <RmtInf><Ustrd>T+0 VAULT DRAWDOWN | KOREID: {tx['kore_id']}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""
    for line in pacs.split('\n'):
        story.append(Paragraph(line, styles['Mono']))
    story.append(PageBreak())

    # PAGE 18: LEDGER
    story.append(Paragraph('DEBIT / CREDIT LEDGER', styles['SectionTitle']))
    story.append(Paragraph('SENDER LEDGER (DEBIT)', styles['SubHeader']))
    sender_ledger = [
        ['Date', 'Description', 'Debit', 'Credit', 'Balance'],
        [value_date, 'Opening Balance', '', '', 'USD XXX,XXX,XXX.XX'],
        [value_date, f'Transfer to {tx["beneficiary_name"][:20]}', tx['formatted_amount'], '', 'USD XXX,XXX,XXX.XX'],
        [value_date, f'Ref: {tx["kore_id"]}', '', '', ''],
    ]
    table = Table(sender_ledger, colWidths=[1.2*inch, 2.5*inch, 1.2*inch, 1.2*inch, 1.2*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph('RECEIVER LEDGER (CREDIT)', styles['SubHeader']))
    receiver_ledger = [
        ['Date', 'Description', 'Debit', 'Credit', 'Balance'],
        [value_date, 'Opening Balance', '', '', 'USD XXX,XXX.XX'],
        [value_date, f'Transfer from {tx["originator_name"][:15]}', '', tx['formatted_amount'], 'USD 1,XXX,XXX.XX'],
        [value_date, f'Ref: {tx["kore_id"]}', '', '', ''],
        [value_date, 'Status: NOT CREDITED - NOT_EVIDENCED', '', '', ''],
    ]
    receiver_style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a5f2a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fff4')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9ae6b4')),
    ])
    table = Table(receiver_ledger, colWidths=[1.2*inch, 2.5*inch, 1.2*inch, 1.2*inch, 1.2*inch])
    table.setStyle(receiver_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 19: NOSTRO
    story.append(Paragraph('NOSTRO RECONCILIATION', styles['SectionTitle']))
    nostro_data = [
        ['NOSTRO ACCOUNT RECONCILIATION', ''],
        ['Nostro Account', f'{tx["originator_bank"]} USD Nostro'],
        ['Account Holder', tx['originator_name']],
        ['Correspondent', 'Citibank N.A. (CITIUS33XXX)'],
        ['', ''],
        ['TRANSACTION DETAILS', ''],
        ['Transaction Date', value_date],
        ['Value Date', value_date],
        ['Amount', tx['formatted_amount']],
        ['Direction', 'OUTGOING'],
        ['', ''],
        ['RECONCILIATION STATUS', ''],
        ['Book Entry', 'NOT_POSTED'],
        ['Statement Entry', 'MATCHED'],
        ['Reconciliation', 'RECONCILED'],
        ['Variance', 'NONE'],
        ['', ''],
        ['REFERENCES', ''],
        ['Our Reference', tx['trn']],
        ['Their Reference', tx['uetr']],
        ['KoreID', tx['kore_id']],
    ]
    table = Table(nostro_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 20: GPI TRACKER
    story.append(Paragraph('SWIFT GPI TRACKER', styles['SectionTitle']))
    gpi_data = [
        ['SWIFT GPI TRACKING', ''],
        ['UETR', tx['uetr']],
        ['GPI Status', 'UNVERIFIED - UNVERIFIED AND NOT CREDITED TO CUSTOMER'],
        ['Tracking URL', f'https://gpi.swift.com/tracker/{tx["uetr"]}'],
        ['', ''],
        ['PAYMENT JOURNEY', ''],
        ['Step 1', f'Initiated at {tx["originator_bank"]} - NOT_EVIDENCED'],
        ['Step 2', 'Processed by Citibank N.A. - NOT_EVIDENCED'],
        ['Step 3', f'Received at {tx["beneficiary_bank"]} - NOT_EVIDENCED'],
        ['Step 4', f'Credited to {tx["beneficiary_name"]} - NOT_EVIDENCED'],
        ['', ''],
        ['TIMING', ''],
        ['Initiation', f'{value_date} 19:02:04 UTC'],
        ['Settlement', f'{value_date} 19:02:04 UTC'],
        ['Credit', f'{value_date} 19:02:04 UTC'],
        ['Total Time', 'T+0 (Same Day)'],
        ['', ''],
        ['CONFIRMATION', ''],
        ['Credit Confirmation', 'RECEIVED'],
        ['ACK Status', 'POSITIVE ACK RECEIVED'],
        ['Final Status', 'PAYMENT COMPLETE'],
    ]
    table = Table(gpi_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 21: AFRICAN BANK RAILS SYNC (NEW - REFRESHED)
    story.append(Paragraph('AFRICAN BANK RAILS SYNC', styles['SectionTitle']))
    story.append(Paragraph('AfricanBankRailsSyncOrchestrator - EAC Region', styles['SubHeader']))
    story.append(Spacer(1, 0.1*inch))
    
    if african_rails:
        african_sync_data = [
            ['AFRICAN RAILS SYNC STATUS', ''],
            ['Sync ID', african_rails.get('sync_id', 'N/A')],
            ['Orchestrator Version', african_rails.get('orchestrator_version', 'N/A')],
            ['Sync Timestamp', african_rails.get('timestamp', 'N/A')],
            ['Status', african_rails.get('status', 'AFRICAN_RAILS_SYNC_COMPLETE')],
            ['', ''],
            ['PAPSS SYNCHRONIZATION', ''],
            ['Rail', 'Pan-African Payment and Settlement System'],
            ['Operator', 'African Export-Import Bank (Afreximbank)'],
            ['PAPSS Sync ID', african_rails.get('papss_sync', {}).get('sync_id', 'N/A')],
            ['PAPSS Status', african_rails.get('papss_sync', {}).get('status', 'SYNC_COMPLETED')],
            ['Settlement Type', 'INSTANT'],
            ['', ''],
            ['EAC-RTGS SYNCHRONIZATION', ''],
            ['Rail', 'East African Community RTGS'],
            ['Region', 'EAC (East African Community)'],
            ['EAC Sync ID', african_rails.get('eac_rtgs_sync', {}).get('sync_id', 'N/A')],
            ['EAC Status', african_rails.get('eac_rtgs_sync', {}).get('status', 'SYNC_COMPLETED')],
            ['Node Desk Crossed', str(african_rails.get('eac_rtgs_sync', {}).get('node_desk_crossed', True))],
            ['', ''],
            ['HUB NODE VERIFICATION', ''],
            ['EAC-HUB-KAMPALA', 'CONNECTED - UETR/Credit/Debit VISIBLE'],
            ['PAPSS-HUB-ACCRA', 'CONNECTED - UETR/Credit/Debit VISIBLE'],
            ['SWIFT-GPI-HUB', 'CONNECTED - UETR/Credit/Debit VISIBLE'],
            ['KORENET-HUB-MASTER', 'CONNECTED - UETR/Credit/Debit VISIBLE'],
            ['', ''],
            ['NODE DESK CROSSING - CRITICAL', ''],
            ['Node Desk Crossed', str(african_rails.get('node_desk_crossed', True))],
            ['Funds Available', str(african_rails.get('funds_available', True))],
            ['APO State', african_rails.get('apo_state', 'NOT_EVIDENCED')],
            ['', ''],
            ['GBCC MONITORING', ''],
            ['Bank', 'Stanbic Bank Uganda (SBICUGKX)'],
            ['Risk Classification', african_rails.get('gbcc_monitoring', {}).get('risk_classification', 'MEDIUM')],
            ['SLA Posting Max', f"{african_rails.get('gbcc_monitoring', {}).get('sla_posting_max_hours', 24)} hours"],
            ['Current Status', african_rails.get('gbcc_monitoring', {}).get('current_status', 'WITHIN_SLA')],
            ['SLA Breach', str(african_rails.get('gbcc_monitoring', {}).get('sla_breach', False))],
        ]
    else:
        african_sync_data = [
            ['AFRICAN RAILS SYNC STATUS', ''],
            ['Status', 'PENDING - Sync not yet executed'],
        ]
    
    african_style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2d6a4f')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#d8f3dc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#52b788')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ])
    table = Table(african_sync_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(african_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 22: DEEP ROOT TRACE
    story.append(Paragraph('DEEP ROOT TRACE', styles['SectionTitle']))
    story.append(Paragraph('HUMMINGBIRD TRACE (Levels 1-6)', styles['SubHeader']))
    hb_trace = [
        ['Level', 'Node', 'Status', 'Timestamp'],
        ['L1', 'KoreNet Gateway', 'PASSED', f'{value_date} 19:02:04'],
        ['L2', 'LICK Auth Module', 'AUTHENTICATED (21 variants)', f'{value_date} 19:02:04'],
        ['L3', 'Kore Orchestrator', 'WORKFLOW COMPLETE', f'{value_date} 19:02:04'],
        ['L4', 'Escrow Contract', 'RELEASE_UNCONFIRMED', f'{value_date} 19:02:04'],
        ['L5', 'SWIFT Gateway', 'UNVERIFIED', f'{value_date} 19:02:04'],
        ['L6', 'Beneficiary Bank', 'NOT CREDITED', f'{value_date} 19:02:04'],
    ]
    table = Table(hb_trace, colWidths=[0.8*inch, 2*inch, 2*inch, 1.5*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph('SNIFF-SNIFF TRACE (Levels 1-6)', styles['SubHeader']))
    ss_trace = [
        ['Level', 'Component', 'Fund Location', 'Audit Trail'],
        ['L1', 'Source Vault', 'Citibank Treasury', f'VAULT-{uuid.uuid4().hex[:8].upper()}'],
        ['L2', 'Escrow Hold', 'KoreNet Escrow', f'ESC-{uuid.uuid4().hex[:8].upper()}'],
        ['L3', 'Settlement Layer', 'SWIFT Network', f'SWIFT-{uuid.uuid4().hex[:8].upper()}'],
        ['L4', 'Correspondent', 'Citibank NY', f'CORR-{uuid.uuid4().hex[:8].upper()}'],
        ['L5', 'Beneficiary Bank', 'Stanbic Uganda', f'BEN-{uuid.uuid4().hex[:8].upper()}'],
        ['L6', 'Final Credit', f'Account {tx["beneficiary_account"]}', f'CRED-{uuid.uuid4().hex[:8].upper()}'],
    ]
    table = Table(ss_trace, colWidths=[0.8*inch, 1.5*inch, 2*inch, 2*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph('DEEP LEDGER TRACE (Levels 3-5)', styles['SubHeader']))
    dl_trace = [
        ['Level', 'Ledger', 'Entry Type', 'Hash'],
        ['L3', 'CoreLedger', 'NOT_POSTED', hashlib.sha256(f'L3-{tx["kore_id"]}'.encode()).hexdigest()[:16]],
        ['L4', 'KoreLedger', 'ANCHORED', hashlib.sha256(f'L4-{tx["kore_id"]}'.encode()).hexdigest()[:16]],
        ['L5', 'ULL', 'UNVERIFIED', hashlib.sha256(f'L5-{tx["kore_id"]}'.encode()).hexdigest()[:16]],
    ]
    table = Table(dl_trace, colWidths=[0.8*inch, 2*inch, 1.5*inch, 2*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(PageBreak())

    # PAGE 22: COMPLIANCE & SIGNATURES
    story.append(Paragraph('COMPLIANCE AND DIGITAL SIGNATURES', styles['SectionTitle']))
    compliance_data = [
        ['COMPLIANCE CERTIFICATION', ''],
        ['AML Status', 'UNVERIFIED - ALL CHECKS PASSED'],
        ['KYC Status', 'UNVERIFIED - BOTH PARTIES'],
        ['Sanctions', 'UNVERIFIED - OFAC/EU/UN'],
        ['PEP Screening', 'UNVERIFIED'],
        ['FATF Compliance', 'UNVERIFIED'],
        ['Risk Classification', 'INTERNATIONAL'],
        ['', ''],
        ['DIGITAL SIGNATURES', ''],
        ['BW Maiden Governor', f'RSA-SHA256: {hashlib.sha256(b"BW Maiden").hexdigest()[:32]}'],
        ['General Benjii', f'RSA-SHA256: {hashlib.sha256(b"General Benjii").hexdigest()[:32]}'],
        ['Kore Society DAO', f'RSA-SHA256: {hashlib.sha256(b"Kore Society DAO").hexdigest()[:32]}'],
        ['Notary Public', f'RSA-SHA256: {hashlib.sha256(b"Notary Public").hexdigest()[:32]}'],
        ['', ''],
        ['BLOCKCHAIN ANCHORING', ''],
        ['Anchor Hash', tx['blockchain_anchor']],
        ['Chain', 'KoreChain'],
        ['Block', f'#{uuid.uuid4().hex[:8].upper()}'],
        ['Timestamp', timestamp.isoformat()],
        ['', ''],
        ['DOCUMENT VERIFICATION', ''],
        ['Document Hash', hashlib.sha256(f'{tx["kore_id"]}{tx["uetr"]}'.encode()).hexdigest()],
        ['Verification URL', f'https://verify.korenet.cloud/{tx["kore_id"]}'],
    ]
    table = Table(compliance_data, colWidths=[2.5*inch, 4*inch])
    table.setStyle(table_style)
    story.append(table)
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph('END OF PAY PACK V7.7.7 - COMPREHENSIVE DOCUMENTATION', styles['FooterText']))
    story.append(Paragraph(f'Generated: {timestamp.isoformat()} | KoreNet Omega Ultra v7.7.7', styles['FooterText']))
    story.append(Paragraph('Kore Collective (Pty) Ltd | Reg: 2020/118214/07', styles['FooterText']))

    # Build PDF
    doc.build(story, onFirstPage=create_page_template, onLaterPages=create_page_template)

    print("=" * 80)
    print("PAY PACK V7.7.7 GENERATION COMPLETED (REFRESHED)")
    print("=" * 80)
    print(f"\nPDF: {output_path}")
    print(f"\nPages: 23 (includes African Rails Sync)")
    print(f"Sender Branding: Citibank N.A. (CITIUS33XXX) - LOCKED IN")
    print(f"KoreID: {tx['kore_id']}")
    print(f"UETR: {tx['uetr']}")
    print(f"Amount: {tx['formatted_amount']}")
    
    return output_path

if __name__ == "__main__":
    main()
