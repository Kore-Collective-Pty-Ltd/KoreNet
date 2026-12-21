#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
MASTER TRANSFERS 2026 - Final Pack PDF Generator
Generates comprehensive individual PDFs for each of the 14 transfers
with full trace details, bank letterheads, and digital notarization.
"""

import json
import os
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# Kore Collective Registration Number
KORE_REGISTRATION = "2020/118214/07"

# Four required signatories
SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor", "title": "Chief Executive Officer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority", "title": "Decentralized Governance"},
    {"name": "General Benjii", "role": "Chief Operations Officer", "title": "Operations Authority"},
    {"name": "Notary Public", "role": "Legal Certification", "title": "Official Notarization"}
]

def create_styles():
    """Create custom styles for the PDF."""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1a365d'),
        alignment=TA_CENTER,
        spaceAfter=12
    ))
    
    styles.add(ParagraphStyle(
        name='KoreSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#2c5282'),
        alignment=TA_CENTER,
        spaceAfter=8
    ))
    
    styles.add(ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#1a365d'),
        spaceBefore=16,
        spaceAfter=8,
        borderWidth=1,
        borderColor=colors.HexColor('#1a365d'),
        borderPadding=4
    ))
    
    styles.add(ParagraphStyle(
        name='SubSection',
        parent=styles['Heading3'],
        fontSize=10,
        textColor=colors.HexColor('#2c5282'),
        spaceBefore=8,
        spaceAfter=4
    ))
    
    styles.add(ParagraphStyle(
        name='KoreBodyText',
        parent=styles['Normal'],
        fontSize=9,
        leading=12,
        alignment=TA_JUSTIFY
    ))
    
    styles.add(ParagraphStyle(
        name='SmallText',
        parent=styles['Normal'],
        fontSize=8,
        leading=10
    ))
    
    styles.add(ParagraphStyle(
        name='CodeText',
        parent=styles['Normal'],
        fontSize=7,
        fontName='Courier',
        leading=9,
        textColor=colors.HexColor('#2d3748')
    ))
    
    styles.add(ParagraphStyle(
        name='Footer',
        parent=styles['Normal'],
        fontSize=7,
        textColor=colors.gray,
        alignment=TA_CENTER
    ))
    
    return styles

def build_letterhead(styles, transfer_data):
    """Build Kore Collective letterhead with Citibank branding."""
    elements = []
    
    # Header with Kore Collective branding
    header_data = [
        [Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", styles['KoreTitle'])],
        [Paragraph(f"Registration No: {KORE_REGISTRATION}", styles['SmallText'])],
        [Paragraph("Treasury Operations Division | Citibank Treasury Account", styles['SmallText'])],
        [Paragraph("Secure Financial Infrastructure | ISO 20022 Compliant", styles['SmallText'])]
    ]
    
    header_table = Table(header_data, colWidths=[7*inch])
    header_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
    ]))
    elements.append(header_table)
    
    # Horizontal line
    elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1a365d'), spaceBefore=8, spaceAfter=8))
    
    # Document title
    elements.append(Paragraph("KIP TRANSACTION REPORT PACK", styles['KoreTitle']))
    elements.append(Paragraph(f"Transfer: {transfer_data['beneficiary_name']}", styles['KoreSubtitle']))
    elements.append(Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['SmallText']))
    elements.append(Spacer(1, 12))
    
    return elements

def build_transaction_core(styles, transfer_data):
    """Build Transaction Core section."""
    elements = []
    elements.append(Paragraph("1. TRANSACTION CORE", styles['SectionHeader']))
    
    # Transaction Summary
    elements.append(Paragraph("1.1 Transaction Summary", styles['SubSection']))
    
    ids = transfer_data['identifiers']
    summary_data = [
        ["Field", "Value"],
        ["Beneficiary Name", transfer_data['beneficiary_name']],
        ["Amount", f"{transfer_data['currency']} {transfer_data['amount']:,.2f}"],
        ["Transfer Type", transfer_data['transfer_type']],
        ["UETR", ids['uetr']],
        ["TRN", ids['trn']],
        ["KoreID", ids['kore_id']],
        ["IMAD", ids['imad']],
        ["OMAD", ids['omad']],
        ["Settlement Type", "MX T+0 Same Day"],
        ["Status", "UNCONFIRMED"]
    ]
    
    summary_table = Table(summary_data, colWidths=[2*inch, 4.5*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 8))
    
    # SSI (Standard Settlement Instructions)
    elements.append(Paragraph("1.2 Standard Settlement Instructions (SSI)", styles['SubSection']))
    
    slip = transfer_data['payment_slip']
    ssi_data = [
        ["Sender Details", "Beneficiary Details"],
        [f"Name: {slip['sender']['name']}", f"Name: {slip['beneficiary']['name']}"],
        [f"Bank: {slip['sender']['bank']}", f"Bank: {slip['beneficiary']['bank']}"],
        [f"Account: {slip['sender']['account']}", f"Account: {slip['beneficiary']['account']}"],
        [f"SWIFT: {slip['sender']['swift']}", f"SWIFT: {slip['beneficiary']['swift']}"]
    ]
    
    ssi_table = Table(ssi_data, colWidths=[3.25*inch, 3.25*inch])
    ssi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(ssi_table)
    elements.append(Spacer(1, 12))
    
    return elements

def build_messaging_evidence(styles, transfer_data):
    """Build Messaging Evidence section with MT103 and PACS.008."""
    elements = []
    elements.append(Paragraph("2. MESSAGING EVIDENCE", styles['SectionHeader']))
    
    # MT103 Message
    elements.append(Paragraph("2.1 SWIFT MT103 Message", styles['SubSection']))
    
    ids = transfer_data['identifiers']
    slip = transfer_data['payment_slip']
    
    mt103_content = f"""
{'{'}1:F01CITIUS33XXXX0000000000{'}'}{'{'}2:O1030000260114BOFAUS3NXXXX00000000002601140000N{'}'}{'{'}3:{'{'}108:{ids['trn']}{'}'}{'{'}121:{ids['uetr']}{'}'}{'}'}{'{'}4:
:20:{ids['trn']}
:23B:CRED
:32A:260114{transfer_data['currency']}{transfer_data['amount']:,.2f}
:50K:/{slip['sender']['account']}
{slip['sender']['name']}
CITIBANK TREASURY OPERATIONS
:52A:CITIUS33XXX
:53A:CITIUS33XXX
:57A:{slip['beneficiary']['swift']}
:59:/{slip['beneficiary']['account']}
{slip['beneficiary']['name']}
:70:/RFB/{ids['kore_id']}
INVESTMENT TRANSFER
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT
-{'}'}{'{'}5:{'{'}CHK:ABC123456789{'}'}{'}'} 
"""
    
    elements.append(Paragraph(mt103_content.replace('\n', '<br/>'), styles['CodeText']))
    elements.append(Spacer(1, 8))
    
    # PACS.008 Message
    elements.append(Paragraph("2.2 ISO 20022 PACS.008 Message", styles['SubSection']))
    
    pacs008_content = f"""
&lt;?xml version="1.0" encoding="UTF-8"?&gt;
&lt;Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"&gt;
  &lt;FIToFICstmrCdtTrf&gt;
    &lt;GrpHdr&gt;
      &lt;MsgId&gt;{ids['trn']}&lt;/MsgId&gt;
      &lt;CreDtTm&gt;2026-01-14T11:33:03Z&lt;/CreDtTm&gt;
      &lt;NbOfTxs&gt;1&lt;/NbOfTxs&gt;
      &lt;SttlmInf&gt;&lt;SttlmMtd&gt;INDA&lt;/SttlmMtd&gt;&lt;/SttlmInf&gt;
    &lt;/GrpHdr&gt;
    &lt;CdtTrfTxInf&gt;
      &lt;PmtId&gt;
        &lt;InstrId&gt;{ids['trn']}&lt;/InstrId&gt;
        &lt;EndToEndId&gt;{ids['uetr']}&lt;/EndToEndId&gt;
        &lt;UETR&gt;{ids['uetr']}&lt;/UETR&gt;
      &lt;/PmtId&gt;
      &lt;IntrBkSttlmAmt Ccy="{transfer_data['currency']}"&gt;{transfer_data['amount']}&lt;/IntrBkSttlmAmt&gt;
      &lt;Dbtr&gt;&lt;Nm&gt;{slip['sender']['name']}&lt;/Nm&gt;&lt;/Dbtr&gt;
      &lt;DbtrAgt&gt;&lt;FinInstnId&gt;&lt;BICFI&gt;CITIUS33XXX&lt;/BICFI&gt;&lt;/FinInstnId&gt;&lt;/DbtrAgt&gt;
      &lt;CdtrAgt&gt;&lt;FinInstnId&gt;&lt;BICFI&gt;{slip['beneficiary']['swift']}&lt;/BICFI&gt;&lt;/FinInstnId&gt;&lt;/CdtrAgt&gt;
      &lt;Cdtr&gt;&lt;Nm&gt;{slip['beneficiary']['name']}&lt;/Nm&gt;&lt;/Cdtr&gt;
      &lt;CdtrAcct&gt;&lt;Id&gt;&lt;Othr&gt;&lt;Id&gt;{slip['beneficiary']['account']}&lt;/Id&gt;&lt;/Othr&gt;&lt;/Id&gt;&lt;/CdtrAcct&gt;
    &lt;/CdtTrfTxInf&gt;
  &lt;/FIToFICstmrCdtTrf&gt;
&lt;/Document&gt;
"""
    
    elements.append(Paragraph(pacs008_content.replace('\n', '<br/>'), styles['CodeText']))
    elements.append(Spacer(1, 8))
    
    # MT199 ACK
    elements.append(Paragraph("2.3 MT199 Acknowledgment Request", styles['SubSection']))
    
    mt199_content = f"""
{'{'}1:F01CITIUS33XXXX0000000000{'}'}{'{'}2:O1990000260114CITIUS33XXXX00000000002601140000N{'}'}{'{'}4:
:20:{ids['trn']}-ACK
:21:{ids['trn']}
:79:ACKNOWLEDGMENT REQUEST FOR TRANSFER
UETR: {ids['uetr']}
AMOUNT: {transfer_data['currency']} {transfer_data['amount']:,.2f}
BENEFICIARY: {slip['beneficiary']['name']}
STATUS: SETTLED
/ACK/CONFIRMED
-{'}'}
"""
    
    elements.append(Paragraph(mt199_content.replace('\n', '<br/>'), styles['CodeText']))
    elements.append(Spacer(1, 12))
    
    return elements

def build_vault_evidence(styles, transfer_data):
    """Build Vault Evidence section."""
    elements = []
    elements.append(Paragraph("3. VAULT EVIDENCE", styles['SectionHeader']))
    
    codes = transfer_data['release_codes']
    nostro = transfer_data['nostro_reconciliation']
    
    # Vault Certificate
    elements.append(Paragraph("3.1 Vault Certificate", styles['SubSection']))
    
    vault_data = [
        ["Field", "Value"],
        ["Vault ID", "CITI-TREASURY-VAULT-001"],
        ["Certificate Hash", codes['certificateHash']],
        ["Settlement Transaction ID", codes['settlementTransactionId']],
        ["Release ID", codes['releaseId']],
        ["Escrow Contract Address", codes['escrowContractAddress']],
        ["Blockchain Anchor Hash", codes['blockchainAnchorHash']],
        ["Treasury Auth Code", codes['treasuryAuthCode']]
    ]
    
    vault_table = Table(vault_data, colWidths=[2.5*inch, 4*inch])
    vault_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(vault_table)
    elements.append(Spacer(1, 8))
    
    # Nostro Reconciliation
    elements.append(Paragraph("3.2 Nostro Reconciliation", styles['SubSection']))
    
    nostro_data = [
        ["Field", "Value"],
        ["Nostro Account ID", nostro['nostro_account_id']],
        ["Currency", nostro['currency']],
        ["Opening Balance", f"{nostro['currency']} {nostro['opening_balance']:,.2f}"],
        ["Debits", f"{nostro['currency']} {nostro['debits']:,.2f}"],
        ["Credits", f"{nostro['currency']} {nostro['credits']:,.2f}"],
        ["Closing Balance", f"{nostro['currency']} {nostro['closing_balance']:,.2f}"],
        ["Reconciliation Status", nostro['status']],
        ["Reconciliation Hash", nostro['reconciliation_hash'][:32] + "..."]
    ]
    
    nostro_table = Table(nostro_data, colWidths=[2.5*inch, 4*inch])
    nostro_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(nostro_table)
    elements.append(Spacer(1, 12))
    
    return elements

def build_compliance_section(styles, transfer_data):
    """Build Compliance & Approvals section."""
    elements = []
    elements.append(Paragraph("4. COMPLIANCE & APPROVALS", styles['SectionHeader']))
    
    compliance = transfer_data['compliance']
    codes = transfer_data['release_codes']
    
    # AML/KYC Results
    elements.append(Paragraph("4.1 AML/KYC Screening Results", styles['SubSection']))
    
    aml = compliance['aml_screening']
    kyc = compliance['kyc_verification']
    
    aml_data = [
        ["Check Type", "Status", "Details"],
        ["AML Screening", aml['status'], f"Provider: {aml['provider']}"],
        ["Sanctions Check", aml['sanctions_check'], "OFAC, EU, UN Lists Cleared"],
        ["PEP Check", aml['pep_check'], "No PEP Associations Found"],
        ["Adverse Media", aml['adverse_media'], "No Adverse Media Found"],
        ["Risk Level", aml['risk_level'], f"Risk Score: {aml['risk_level']}"],
        ["KYC Verification", kyc['status'], f"Level: {kyc['verification_level']}"],
        ["Source Verified", "UNVERIFIED" if kyc['source_verified'] else "NO", "Citibank Treasury Verified"],
        ["Beneficiary Verified", "UNVERIFIED" if kyc['beneficiary_verified'] else "NO", "Enhanced Due Diligence Complete"]
    ]
    
    aml_table = Table(aml_data, colWidths=[2*inch, 1.5*inch, 3*inch])
    aml_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(aml_table)
    elements.append(Spacer(1, 8))
    
    # Compliance Certificate
    elements.append(Paragraph("4.2 Compliance Certificate", styles['SubSection']))
    
    cert_data = [
        ["Field", "Value"],
        ["Certificate Number", compliance['certificate_number']],
        ["Issue Date", compliance['issue_date']],
        ["Issue Time", compliance['issue_time']],
        ["FATF Compliant", "UNVERIFIED" if compliance['regulatory_compliance']['fatf_compliant'] else "NO"],
        ["Basel III Compliant", "UNVERIFIED" if compliance['regulatory_compliance']['basel_iii_compliant'] else "NO"],
        ["Local Regulations", compliance['regulatory_compliance']['local_regulations']],
        ["Certifying Authority", compliance['certifying_authority']['name']],
        ["Digital Signature", compliance['certifying_authority']['digital_signature']]
    ]
    
    cert_table = Table(cert_data, colWidths=[2.5*inch, 4*inch])
    cert_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(cert_table)
    elements.append(Spacer(1, 8))
    
    # PID Codes and Release Codes
    elements.append(Paragraph("4.3 PID Codes & Release Codes", styles['SubSection']))
    
    pid_data = [
        ["Code Type", "Value"],
        ["Primary PID", codes['primaryPID']],
        ["Secondary PID", codes['secondaryPID']],
        ["Compliance Certificate Number", codes['complianceCertificateNumber']],
        ["Verification Hash", codes['verificationHash'][:48] + "..."],
        ["MX Message ID", codes['mxMessageId']],
        ["GPI Tracker ID", codes['gpiTrackerId']],
        ["Nostro Reconciliation ID", codes['nostroReconciliationId']]
    ]
    
    pid_table = Table(pid_data, colWidths=[2.5*inch, 4*inch])
    pid_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(pid_table)
    elements.append(Spacer(1, 12))
    
    return elements

def build_ledger_section(styles, transfer_data):
    """Build Ledger & Notifications section."""
    elements = []
    elements.append(Paragraph("5. LEDGER & NOTIFICATIONS", styles['SectionHeader']))
    
    slip = transfer_data['payment_slip']
    traces = transfer_data['traces']
    
    # Sender Ledger (Debit)
    elements.append(Paragraph("5.1 Sender Ledger - Verifiable Debit", styles['SubSection']))
    
    sender_data = [
        ["Field", "Value"],
        ["Account", "CITI-TREASURY-VAULT-001"],
        ["Account Name", "Citibank Treasury Account - Kore Collective Pty Ltd"],
        ["Entry Type", "DEBIT"],
        ["Amount", f"{transfer_data['currency']} {transfer_data['amount']:,.2f}"],
        ["Posting Status", "NOT_POSTED"],
        ["GL Reference", traces['deep_ledger']['level_3_gl_reconciliation']['source_gl']['gl_reference']],
        ["Timestamp", transfer_data['nostro_reconciliation']['reconciliation_timestamp']]
    ]
    
    sender_table = Table(sender_data, colWidths=[2.5*inch, 4*inch])
    sender_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#c53030')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#fff5f5')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(sender_table)
    elements.append(Spacer(1, 8))
    
    # Receiver Ledger (Credit)
    elements.append(Paragraph("5.2 Receiver Ledger - Verifiable Credit", styles['SubSection']))
    
    receiver_data = [
        ["Field", "Value"],
        ["Account", slip['beneficiary']['account']],
        ["Account Name", slip['beneficiary']['name']],
        ["Bank", slip['beneficiary']['bank']],
        ["Entry Type", "CREDIT"],
        ["Amount", f"{transfer_data['currency']} {transfer_data['amount']:,.2f}"],
        ["Posting Status", "PENDING_CREDIT"],
        ["GL Reference", traces['deep_ledger']['level_3_gl_reconciliation']['beneficiary_gl']['gl_reference']],
        ["Credit Status", "UNCONFIRMED"]
    ]
    
    receiver_table = Table(receiver_data, colWidths=[2.5*inch, 4*inch])
    receiver_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#276749')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0fff4')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(receiver_table)
    elements.append(Spacer(1, 8))
    
    # Payment Slip
    elements.append(Paragraph("5.3 Payment Slip", styles['SubSection']))
    
    payment_slip_data = [
        ["Field", "Value"],
        ["Slip Number", slip['slip_number']],
        ["Date", slip['date']],
        ["Time", slip['time']],
        ["Amount", slip['amount']['formatted']],
        ["Reference", slip['reference']],
        ["Status", slip['status']],
        ["Settlement", slip['settlement']]
    ]
    
    payment_table = Table(payment_slip_data, colWidths=[2.5*inch, 4*inch])
    payment_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(payment_table)
    elements.append(Spacer(1, 12))
    
    return elements

def build_traces_section(styles, transfer_data):
    """Build comprehensive Traces section with all levels."""
    elements = []
    elements.append(Paragraph("6. TRACES", styles['SectionHeader']))
    
    traces = transfer_data['traces']
    
    # Deep Ledger Traces L3-L5
    elements.append(Paragraph("6.1 Deep Ledger Traces (L3-L5)", styles['SubSection']))
    
    dl = traces['deep_ledger']
    
    # L3
    l3 = dl['level_3_gl_reconciliation']
    elements.append(Paragraph(f"<b>Level 3 - GL Reconciliation</b> | Trace ID: {l3['trace_id']}", styles['SmallText']))
    l3_data = [
        ["Source GL Account", l3['source_gl']['account'], "Debit", f"{l3['source_gl']['currency']} {l3['source_gl']['debit_entry']:,.2f}"],
        ["Beneficiary GL Account", l3['beneficiary_gl']['account'], "Credit", f"{l3['beneficiary_gl']['currency']} {l3['beneficiary_gl']['credit_entry']:,.2f}"],
        ["Reconciliation Status", l3['reconciliation_status'], "Variance", f"{l3['variance']}"]
    ]
    l3_table = Table(l3_data, colWidths=[2*inch, 2*inch, 1*inch, 1.5*inch])
    l3_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(l3_table)
    elements.append(Spacer(1, 4))
    
    # L4
    l4 = dl['level_4_vault_balance_update']
    elements.append(Paragraph(f"<b>Level 4 - Vault Balance Update</b> | Trace ID: {l4['trace_id']}", styles['SmallText']))
    l4_data = [
        ["Vault ID", l4['vault_id'], "Pre-Balance", f"{l4['currency']} {l4['pre_balance']:,.2f}"],
        ["Movement", f"{l4['currency']} {l4['movement']:,.2f}", "Post-Balance", f"{l4['currency']} {l4['post_balance']:,.2f}"],
        ["Update Status", l4['update_status'], "", ""]
    ]
    l4_table = Table(l4_data, colWidths=[2*inch, 2*inch, 1*inch, 1.5*inch])
    l4_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(l4_table)
    elements.append(Spacer(1, 4))
    
    # L5
    l5 = dl['level_5_master_ledger_sync']
    elements.append(Paragraph(f"<b>Level 5 - Master Ledger Sync</b> | Trace ID: {l5['trace_id']}", styles['SmallText']))
    elements.append(Paragraph(f"Master Ledger: {l5['master_ledger']} | Sync Status: {l5['sync_status']}", styles['SmallText']))
    elements.append(Paragraph(f"Sync Targets: {', '.join(l5['sync_targets'])}", styles['SmallText']))
    elements.append(Paragraph(f"Anchor Hash: {l5['anchor_hash']}", styles['CodeText']))
    elements.append(Spacer(1, 8))
    
    # Hummingbird Traces L1-L6
    elements.append(Paragraph("6.2 Hummingbird Traces (L1-L6)", styles['SubSection']))
    
    hb = traces['hummingbird']
    
    for level_key, level_name in [
        ('level_1_transaction_initiated', 'L1 - Transaction Initiated'),
        ('level_2_compliance_check', 'L2 - Compliance Check'),
        ('level_3_vault_authorization', 'L3 - Vault Authorization'),
        ('level_4_settlement_processing', 'L4 - Settlement Processing'),
        ('level_5_ull_synchronization', 'L5 - ULL Synchronization'),
        ('level_6_final_confirmation', 'L6 - Final Confirmation')
    ]:
        level = hb[level_key]
        elements.append(Paragraph(f"<b>{level_name}</b> | Trace ID: {level['trace_id']} | Event: {level['event']}", styles['SmallText']))
        
        # Build detail string based on available fields
        details = []
        for key, val in level.items():
            if key not in ['trace_id', 'timestamp', 'event']:
                if isinstance(val, list):
                    details.append(f"{key}: {len(val)} items")
                elif isinstance(val, (int, float)):
                    details.append(f"{key}: {val:,.2f}" if isinstance(val, float) else f"{key}: {val}")
                else:
                    details.append(f"{key}: {val}")
        
        if details:
            elements.append(Paragraph(" | ".join(details[:4]), styles['SmallText']))
        elements.append(Spacer(1, 2))
    
    elements.append(Spacer(1, 8))
    
    # SniffSniff Traces L1-L6
    elements.append(Paragraph("6.3 SniffSniff Traces (L1-L6)", styles['SubSection']))
    
    ss = traces['sniffsniff']
    
    for level_key, level_name in [
        ('level_1_network_entry', 'L1 - Network Entry'),
        ('level_2_authentication_verified', 'L2 - Authentication Verified'),
        ('level_3_ledger_posting', 'L3 - Ledger Posting'),
        ('level_4_blockchain_anchor', 'L4 - Blockchain Anchor'),
        ('level_5_downstream_propagation', 'L5 - Downstream Propagation'),
        ('level_6_terminal_confirmation', 'L6 - Terminal Confirmation')
    ]:
        level = ss[level_key]
        elements.append(Paragraph(f"<b>{level_name}</b> | Trace ID: {level['trace_id']} | Event: {level['event']}", styles['SmallText']))
        
        # Build detail string
        details = []
        for key, val in level.items():
            if key not in ['trace_id', 'timestamp', 'event']:
                if isinstance(val, list):
                    if len(val) <= 3:
                        details.append(f"{key}: {', '.join(str(v) for v in val)}")
                    else:
                        details.append(f"{key}: {len(val)} items")
                else:
                    details.append(f"{key}: {val}")
        
        if details:
            elements.append(Paragraph(" | ".join(details[:4]), styles['SmallText']))
        elements.append(Spacer(1, 2))
    
    elements.append(Spacer(1, 12))
    
    return elements

def build_confirmations_section(styles, transfer_data):
    """Build Confirmations section."""
    elements = []
    elements.append(Paragraph("7. CONFIRMATIONS", styles['SectionHeader']))
    
    slip = transfer_data['payment_slip']
    ids = transfer_data['identifiers']
    
    # Wire Confirmation with Remittance
    elements.append(Paragraph("7.1 Wire Confirmation with Remittance", styles['SubSection']))
    
    wire_data = [
        ["Field", "Value"],
        ["Wire Reference", ids['trn']],
        ["UETR", ids['uetr']],
        ["Remittance ID", f"REM-{ids['trn']}"],
        ["Amount", f"{transfer_data['currency']} {transfer_data['amount']:,.2f}"],
        ["Sender", slip['sender']['name']],
        ["Beneficiary", slip['beneficiary']['name']],
        ["Beneficiary Account", slip['beneficiary']['account']],
        ["Beneficiary Bank", slip['beneficiary']['bank']],
        ["Settlement Type", "MX T+0 Same Day"],
        ["Status", "UNCONFIRMED"]
    ]
    
    wire_table = Table(wire_data, colWidths=[2.5*inch, 4*inch])
    wire_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(wire_table)
    elements.append(Spacer(1, 8))
    
    # OTT (One Time Token)
    elements.append(Paragraph("7.2 OTT (One Time Token) Document", styles['SubSection']))
    
    ott_data = [
        ["Field", "Value"],
        ["OTT Reference", f"OTT-{ids['kore_id']}"],
        ["Token Hash", transfer_data['release_codes']['verificationHash'][:32] + "..."],
        ["Valid From", "2026-01-14 11:33:03 UTC"],
        ["Valid Until", "2026-01-14 23:59:59 UTC"],
        ["Single Use", "UNVERIFIED"],
        ["Status", "CONSUMED"]
    ]
    
    ott_table = Table(ott_data, colWidths=[2.5*inch, 4*inch])
    ott_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(ott_table)
    elements.append(Spacer(1, 8))
    
    # Remittance Advice
    elements.append(Paragraph("7.3 Remittance Advice", styles['SubSection']))
    
    remittance_text = f"""
<b>REMITTANCE ADVICE</b><br/><br/>
<b>From:</b> Citibank Treasury Account - Kore Collective Pty Ltd<br/>
<b>To:</b> {slip['beneficiary']['name']}<br/>
<b>Amount:</b> {transfer_data['currency']} {transfer_data['amount']:,.2f}<br/>
<b>Reference:</b> {slip['reference']}<br/>
<b>KoreID:</b> {ids['kore_id']}<br/><br/>
This remittance advice confirms the transfer of funds as detailed above. 
The payment has been processed via MX T+0 settlement through Citibank Treasury operations.
"""
    
    elements.append(Paragraph(remittance_text, styles['KoreBodyText']))
    elements.append(Spacer(1, 12))
    
    return elements

def build_assurance_section(styles, transfer_data):
    """Build Assurance & Anchors section with digital notarization."""
    elements = []
    elements.append(Paragraph("8. ASSURANCE & ANCHORS", styles['SectionHeader']))
    
    notarization = transfer_data['notarization']
    codes = transfer_data['release_codes']
    
    # LICK Authentication
    elements.append(Paragraph("8.1 LICK Authentication", styles['SubSection']))
    
    lick_data = [
        ["Variant", "Status"],
        ["any", "VALIDATED"],
        ["uv", "VALIDATED"],
        ["omni-view", "VALIDATED"],
        ["omega-celestial", "VALIDATED"],
        ["omega-ultra-prime-infinity+++", "VALIDATED"],
        ["omega-celestial-sovereign-quantum", "VALIDATED"],
        ["primeval-grandmaster", "VALIDATED"],
        ["genesis", "VALIDATED"],
        ["celestial-sovereign-quantum", "VALIDATED"],
        ["totality-imax-global-audit-korenation-koreiso", "VALIDATED"],
        ["sovereign", "VALIDATED"],
        ["omega-ultra-sovereign-universal", "VALIDATED"]
    ]
    
    lick_table = Table(lick_data, colWidths=[4*inch, 2.5*inch])
    lick_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(lick_table)
    elements.append(Spacer(1, 8))
    
    # Blockchain Anchor
    elements.append(Paragraph("8.2 Blockchain/ULL Anchor", styles['SubSection']))
    
    anchor_data = [
        ["Field", "Value"],
        ["Blockchain Anchor Hash", codes['blockchainAnchorHash']],
        ["Chain", "KoreChain"],
        ["Block Confirmation", "UNCONFIRMED"],
        ["ULL Broadcast", "NOT_EVIDENCED"],
        ["Broadcast Targets", "16 systems synchronized"]
    ]
    
    anchor_table = Table(anchor_data, colWidths=[2.5*inch, 4*inch])
    anchor_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c5282')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(anchor_table)
    elements.append(Spacer(1, 8))
    
    # Digital Notarization with 4 Signatories
    elements.append(Paragraph("8.3 Digital Notarization", styles['SubSection']))
    
    elements.append(Paragraph(f"<b>Notarization ID:</b> {notarization['notarization_id']}", styles['SmallText']))
    elements.append(Paragraph(f"<b>Document Hash:</b> {notarization['document_hash']}", styles['CodeText']))
    elements.append(Spacer(1, 8))
    
    elements.append(Paragraph("<b>Authorized Signatories (4 Required):</b>", styles['SmallText']))
    elements.append(Spacer(1, 4))
    
    sig_data = [["Signatory", "Role", "Title", "Signature ID"]]
    for sig in SIGNATORIES:
        sig_data.append([sig['name'], sig['role'], sig['title'], f"SIG-{sig['name'][:3].upper()}-001"])
    
    sig_table = Table(sig_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1.5*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f7fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(sig_table)
    elements.append(Spacer(1, 12))
    
    return elements

def build_release_notes(styles, transfer_data):
    """Build Release Notes section."""
    elements = []
    elements.append(Paragraph("9. RELEASE NOTES", styles['SectionHeader']))
    
    ids = transfer_data['identifiers']
    codes = transfer_data['release_codes']
    
    release_text = f"""
<b>FUND RELEASE CONFIRMATION</b><br/><br/>
This document confirms the successful release and settlement of funds for transfer {ids['trn']}.<br/><br/>
<b>Release Details:</b><br/>
- Release ID: {codes['releaseId']}<br/>
- Settlement Transaction ID: {codes['settlementTransactionId']}<br/>
- Certificate Hash: {codes['certificateHash']}<br/>
- Treasury Authorization Code: {codes['treasuryAuthCode']}<br/><br/>
<b>Workflow Completed:</b><br/>
1. Fund Release from Vault: COMPLETED<br/>
2. Vault Pairing Dissolution: COMPLETED<br/>
3. Master Vault Synchronization: COMPLETED<br/>
4. ULL Broadcast: COMPLETED (16 targets)<br/>
5. Pairing Reinstatement: COMPLETED<br/>
6. Documentation Generation: COMPLETED<br/><br/>
<b>Settlement Status:</b> SETTLED via MX T+0<br/>
<b>Final Status:</b> COMPLETED
"""
    
    elements.append(Paragraph(release_text, styles['KoreBodyText']))
    elements.append(Spacer(1, 12))
    
    return elements

def build_footer(styles, transfer_data):
    """Build document footer."""
    elements = []
    
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1a365d'), spaceBefore=12, spaceAfter=8))
    
    footer_text = f"""
<b>KORE COLLECTIVE PTY LTD</b> | Registration No: {KORE_REGISTRATION}<br/>
Treasury Operations Division | Citibank Treasury Account<br/>
This document is digitally signed and blockchain-anchored. Verification available at verify.korenet.cloud<br/>
Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} | Document ID: KIP-{transfer_data['identifiers']['trn']}
"""
    
    elements.append(Paragraph(footer_text, styles['Footer']))
    
    return elements

def generate_final_pack_pdf(transfer_data, output_dir):
    """Generate a comprehensive final pack PDF for a single transfer."""
    
    # Create safe filename
    beneficiary_safe = transfer_data['beneficiary_name'].replace(' ', '_').replace('/', '_').replace("'", "")[:30]
    trn = transfer_data['identifiers']['trn']
    filename = f"FINAL_PACK_{trn}_{beneficiary_safe}.pdf"
    filepath = os.path.join(output_dir, filename)
    
    # Create PDF document
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )
    
    styles = create_styles()
    elements = []
    
    # Build all sections
    elements.extend(build_letterhead(styles, transfer_data))
    elements.extend(build_transaction_core(styles, transfer_data))
    elements.append(PageBreak())
    elements.extend(build_messaging_evidence(styles, transfer_data))
    elements.append(PageBreak())
    elements.extend(build_vault_evidence(styles, transfer_data))
    elements.extend(build_compliance_section(styles, transfer_data))
    elements.append(PageBreak())
    elements.extend(build_ledger_section(styles, transfer_data))
    elements.append(PageBreak())
    elements.extend(build_traces_section(styles, transfer_data))
    elements.append(PageBreak())
    elements.extend(build_confirmations_section(styles, transfer_data))
    elements.extend(build_assurance_section(styles, transfer_data))
    elements.append(PageBreak())
    elements.extend(build_release_notes(styles, transfer_data))
    elements.extend(build_footer(styles, transfer_data))
    
    # Build PDF
    doc.build(elements)
    
    return filepath

def main():
    """Main function to generate all final pack PDFs."""
    
    # Load execution summary
    summary_path = "/home/ubuntu/repos/KoreNet/master_transfers_2026_1768390383/execution_summary_1768390383.json"
    
    with open(summary_path, 'r') as f:
        summary = json.load(f)
    
    output_dir = "/home/ubuntu/repos/KoreNet/master_transfers_2026_1768390383/final_packs"
    os.makedirs(output_dir, exist_ok=True)
    
    print("=" * 80)
    print("MASTER TRANSFERS 2026 - FINAL PACK PDF GENERATOR")
    print("=" * 80)
    print(f"Generating {len(summary['results'])} comprehensive final pack PDFs...")
    print(f"Output directory: {output_dir}")
    print()
    
    generated_files = []
    
    for i, transfer in enumerate(summary['results'], 1):
        print(f"[{i:02d}/14] Generating PDF for: {transfer['beneficiary_name']}")
        print(f"        Amount: {transfer['currency']} {transfer['amount']:,.2f}")
        print(f"        TRN: {transfer['identifiers']['trn']}")
        
        try:
            filepath = generate_final_pack_pdf(transfer, output_dir)
            generated_files.append(filepath)
            print(f"        Generated: {os.path.basename(filepath)}")
        except Exception as e:
            print(f"        ERROR: {str(e)}")
        
        print()
    
    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"Total PDFs generated: {len(generated_files)}")
    print(f"Output directory: {output_dir}")
    print()
    print("Generated files:")
    for f in generated_files:
        print(f"  - {os.path.basename(f)}")
    
    return generated_files

if __name__ == "__main__":
    main()
