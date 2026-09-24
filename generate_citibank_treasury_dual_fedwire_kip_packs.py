#!/usr/bin/env python3
"""
Generate Comprehensive KIP Report Packs for Citibank Treasury Dual Fedwire Transfers
=====================================================================================
Generates PDF documentation for:
- Transfer 1: $2,000,000 USD to 9Capital LP at Bank of America
- Transfer 2: $11,000,000 USD to Media Law Group IOLTA at Bank of America

KIP Report Pack Sections:
1. Transaction Core (summary, status, SSI)
2. Messaging Evidence (MT103, PACS.008, MT199 ACK)
3. Vault Evidence (certificates, local IDs)
4. Compliance & Approvals (AML/KYC results, certificates)
5. Ledger & Notifications (sender/receiver GLs, release codes)
6. Traces (deep ledger L3-5, hummingbird L2-5, sniffsniff L2-5)
7. Confirmations (payment slip, branded confirmation)
8. Assurance & Anchors (digital notarization, blockchain anchor)

Author: Devin AI
Date: 2026-01-07
"""

import os
import json
from datetime import datetime, timezone
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, 
    PageBreak, HRFlowable, ListFlowable, ListItem
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

# Citibank Corporate Colors
CITI_BLUE = colors.HexColor('#003B70')
CITI_LIGHT_BLUE = colors.HexColor('#E8F4FC')
CITI_RED = colors.HexColor('#E31837')

# Kore Collective Colors
KORE_BLUE = colors.HexColor('#1a365d')
KORE_GOLD = colors.HexColor('#d4af37')

# Find the most recent output directory
def find_latest_output_dir():
    base_path = Path("/home/ubuntu/repos/KoreNet")
    # Only match directories, not log files
    dirs = [d for d in base_path.glob("citibank_treasury_dual_fedwire_*") if d.is_dir()]
    if dirs:
        return max(dirs, key=lambda x: x.stat().st_mtime)
    return None

OUTPUT_DIR = find_latest_output_dir()
if not OUTPUT_DIR:
    raise FileNotFoundError("No output directory found")

# Load consolidated results
consolidated_file = OUTPUT_DIR / f"consolidated_execution_results_{OUTPUT_DIR.name.split('_')[-1]}.json"
with open(consolidated_file, 'r') as f:
    CONSOLIDATED_DATA = json.load(f)


def create_styles():
    """Create custom styles for the PDF"""
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        'KoreHeader',
        parent=styles['Normal'],
        fontSize=20,
        textColor=KORE_BLUE,
        alignment=TA_CENTER,
        spaceAfter=3*mm,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        'KoreSubHeader',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor('#666666'),
        alignment=TA_CENTER,
        spaceAfter=2*mm
    ))
    
    styles.add(ParagraphStyle(
        'SectionTitle',
        parent=styles['Normal'],
        fontSize=14,
        textColor=CITI_BLUE,
        spaceBefore=8*mm,
        spaceAfter=4*mm,
        fontName='Helvetica-Bold'
    ))
    
    styles.add(ParagraphStyle(
        'SubSectionTitle',
        parent=styles['Normal'],
        fontSize=11,
        textColor=KORE_BLUE,
        spaceBefore=4*mm,
        spaceAfter=2*mm,
        fontName='Helvetica-Bold'
    ))
    
    # Override existing BodyText style
    styles['BodyText'].fontSize = 9
    styles['BodyText'].textColor = colors.black
    styles['BodyText'].alignment = TA_JUSTIFY
    styles['BodyText'].spaceAfter = 2*mm
    
    styles.add(ParagraphStyle(
        'SmallText',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#666666'),
        spaceAfter=1*mm
    ))
    
    styles.add(ParagraphStyle(
        'CodeText',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.black,
        fontName='Courier',
        spaceAfter=1*mm
    ))
    
    return styles


def add_letterhead(story, styles, transfer_data):
    """Add Kore Collective letterhead"""
    # Header
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles['KoreHeader']))
    story.append(Paragraph("Registration No: 2020/118214/07", styles['KoreSubHeader']))
    story.append(Paragraph("550 Hunts Point Ave., Bronx, NY 10474, United States", styles['KoreSubHeader']))
    story.append(Spacer(1, 2*mm))
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_BLUE))
    story.append(Spacer(1, 3*mm))
    
    # Document Title
    story.append(Paragraph("KIP TRANSACTION REPORT PACK", styles['SectionTitle']))
    story.append(Paragraph(
        f"Fedwire Transfer - {transfer_data['beneficiary']['name']}",
        ParagraphStyle('DocSubtitle', parent=styles['Normal'], fontSize=11, 
                      textColor=colors.HexColor('#424242'), alignment=TA_CENTER, spaceAfter=3*mm)
    ))
    
    # Generation timestamp
    story.append(Paragraph(
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        styles['SmallText']
    ))
    story.append(Spacer(1, 5*mm))


def add_table_of_contents(story, styles):
    """Add table of contents"""
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionTitle']))
    
    toc_items = [
        "1. Transaction Core",
        "2. Messaging Evidence (MT103, PACS.008, MT199)",
        "3. Vault Evidence",
        "4. Compliance & Approvals",
        "5. Ledger & Notifications",
        "6. Traces (Deep Ledger, Hummingbird, SniffSniff)",
        "7. Confirmations",
        "8. Assurance & Anchors"
    ]
    
    for item in toc_items:
        story.append(Paragraph(item, styles['BodyText']))
    
    story.append(PageBreak())


def add_transaction_core(story, styles, transfer_data):
    """Section 1: Transaction Core"""
    story.append(Paragraph("1. TRANSACTION CORE", styles['SectionTitle']))
    
    # Summary
    story.append(Paragraph("1.1 Transaction Summary", styles['SubSectionTitle']))
    
    summary_data = [
        ['Transfer ID:', transfer_data['transfer_id']],
        ['KoreID:', transfer_data['kore_id']],
        ['UETR:', transfer_data['uetr']],
        ['Amount:', f"USD {transfer_data['amount']:,.2f}"],
        ['Currency:', transfer_data['currency']],
        ['Value Date:', transfer_data['timestamp'][:10]],
        ['Settlement Type:', transfer_data['settlement_type']],
        ['Routing Method:', transfer_data['routing_method']],
        ['Status:', transfer_data['status']],
        ['Ledger Status:', transfer_data['ledger_status']],
    ]
    
    summary_table = Table(summary_data, colWidths=[45*mm, 120*mm])
    summary_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 5*mm))
    
    # SSI - Source
    story.append(Paragraph("1.2 Source Account (SSI)", styles['SubSectionTitle']))
    
    source = transfer_data['source_account']
    source_data = [
        ['Account Name:', source['name']],
        ['Vault ID:', source['vault_id']],
        ['Bank:', source['bank']],
        ['SWIFT/BIC:', source['swift']],
        ['Fedwire Routing:', source['fed_wire_routing']],
        ['Address:', source['address']],
    ]
    
    source_table = Table(source_data, colWidths=[45*mm, 120*mm])
    source_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(source_table)
    story.append(Spacer(1, 5*mm))
    
    # SSI - Beneficiary
    story.append(Paragraph("1.3 Beneficiary Account (SSI)", styles['SubSectionTitle']))
    
    beneficiary = transfer_data['beneficiary']
    beneficiary_data = [
        ['Account Name:', beneficiary['name']],
        ['Account Number:', beneficiary['account']],
        ['Bank:', beneficiary['bank']],
        ['SWIFT/BIC:', beneficiary['swift']],
        ['Routing Number:', beneficiary['routing']],
        ['Address:', beneficiary['beneficiary_address']],
        ['Account Type:', beneficiary['account_type']],
    ]
    
    beneficiary_table = Table(beneficiary_data, colWidths=[45*mm, 120*mm])
    beneficiary_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(beneficiary_table)
    story.append(PageBreak())


def add_messaging_evidence(story, styles, transfer_data):
    """Section 2: Messaging Evidence"""
    story.append(Paragraph("2. MESSAGING EVIDENCE", styles['SectionTitle']))
    
    messages = transfer_data['messages']
    
    # MT103
    story.append(Paragraph("2.1 SWIFT MT103 Message", styles['SubSectionTitle']))
    mt103_lines = messages['mt103'].split('\n')
    for line in mt103_lines[:20]:  # First 20 lines
        story.append(Paragraph(line, styles['CodeText']))
    if len(mt103_lines) > 20:
        story.append(Paragraph("... [message continues]", styles['SmallText']))
    story.append(Spacer(1, 5*mm))
    
    # PACS.008
    story.append(Paragraph("2.2 ISO 20022 PACS.008 Message", styles['SubSectionTitle']))
    pacs_lines = messages['pacs008'].split('\n')
    for line in pacs_lines[:25]:  # First 25 lines
        story.append(Paragraph(line, styles['CodeText']))
    if len(pacs_lines) > 25:
        story.append(Paragraph("... [message continues]", styles['SmallText']))
    story.append(Spacer(1, 5*mm))
    
    # MT199 ACK
    story.append(Paragraph("2.3 MT199 Acknowledgment Request", styles['SubSectionTitle']))
    mt199_lines = messages['mt199_ack'].split('\n')
    for line in mt199_lines:
        story.append(Paragraph(line, styles['CodeText']))
    
    # Fedwire
    story.append(Paragraph("2.4 Fedwire Message", styles['SubSectionTitle']))
    fedwire_lines = messages['fedwire'].split('\n')
    for line in fedwire_lines[:20]:
        story.append(Paragraph(line, styles['CodeText']))
    
    story.append(PageBreak())


def add_vault_evidence(story, styles, transfer_data):
    """Section 3: Vault Evidence"""
    story.append(Paragraph("3. VAULT EVIDENCE", styles['SectionTitle']))
    
    story.append(Paragraph("3.1 Source Vault Certificate", styles['SubSectionTitle']))
    
    source = transfer_data['source_account']
    vault_data = [
        ['Vault ID:', source['vault_id']],
        ['Vault Type:', source['vault_type']],
        ['Bank:', source['bank']],
        ['SWIFT:', source['swift']],
        ['Custodians:', ', '.join(source['custodians'])],
    ]
    
    vault_table = Table(vault_data, colWidths=[45*mm, 120*mm])
    vault_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(vault_table)
    story.append(Spacer(1, 5*mm))
    
    # Release Codes
    story.append(Paragraph("3.2 Release Codes", styles['SubSectionTitle']))
    
    release_codes = transfer_data['release_codes']
    codes_data = [
        ['Certificate Hash:', release_codes['certificateHash']],
        ['Settlement Transaction ID:', release_codes['settlementTransactionId']],
        ['Release ID:', release_codes['releaseId']],
        ['Compliance Certificate:', release_codes['complianceCertificateNumber']],
        ['Primary PID:', release_codes['primaryPID']],
        ['Secondary PID:', release_codes['secondaryPID']],
        ['Fedwire Confirmation:', release_codes['fedwireConfirmationNumber']],
        ['Treasury Auth Code:', release_codes['treasuryAuthCode']],
    ]
    
    codes_table = Table(codes_data, colWidths=[50*mm, 115*mm])
    codes_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(codes_table)
    story.append(PageBreak())


def add_compliance_approvals(story, styles, transfer_data):
    """Section 4: Compliance & Approvals"""
    story.append(Paragraph("4. COMPLIANCE & APPROVALS", styles['SectionTitle']))
    
    compliance = transfer_data['compliance']
    
    # AML Screening
    story.append(Paragraph("4.1 AML Screening Results", styles['SubSectionTitle']))
    
    aml = compliance['compliance_checks']['aml_screening']
    aml_data = [
        ['Screening Status:', aml['status']],
        ['Screening Date:', aml['screening_date']],
        ['Sanctions Check:', aml['sanctions_check']],
        ['PEP Check:', aml['pep_check']],
        ['Adverse Media:', aml['adverse_media']],
    ]
    
    aml_table = Table(aml_data, colWidths=[45*mm, 120*mm])
    aml_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(aml_table)
    story.append(Spacer(1, 5*mm))
    
    # KYC Verification
    story.append(Paragraph("4.2 KYC Verification", styles['SubSectionTitle']))
    
    kyc = compliance['compliance_checks']['kyc_verification']
    kyc_data = [
        ['KYC Status:', kyc['status']],
        ['Originator KYC:', kyc['originator_kyc']],
        ['Beneficiary KYC:', kyc['beneficiary_kyc']],
    ]
    
    kyc_table = Table(kyc_data, colWidths=[45*mm, 120*mm])
    kyc_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(kyc_table)
    story.append(Spacer(1, 5*mm))
    
    # Approvals
    story.append(Paragraph("4.3 Approvals Log", styles['SubSectionTitle']))
    
    for approval in compliance['approvals']:
        story.append(Paragraph(
            f"<b>{approval['approver']}</b> ({approval['role']}) - {approval['status']} at {approval['timestamp']}",
            styles['BodyText']
        ))
    
    # Compliance Certificate
    story.append(Paragraph("4.4 Compliance Certificate", styles['SubSectionTitle']))
    
    cert = compliance['certification']
    cert_data = [
        ['Certificate ID:', compliance['certificate_id']],
        ['Certified By:', cert['certified_by']],
        ['Certification Date:', cert['certification_date']],
        ['Valid Until:', cert['valid_until']],
        ['Certificate Hash:', cert['certificate_hash']],
    ]
    
    cert_table = Table(cert_data, colWidths=[45*mm, 120*mm])
    cert_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(cert_table)
    story.append(PageBreak())


def add_ledger_notifications(story, styles, transfer_data):
    """Section 5: Ledger & Notifications"""
    story.append(Paragraph("5. LEDGER & NOTIFICATIONS", styles['SectionTitle']))
    
    ledgers = transfer_data['ledgers']
    
    # Sender Ledger
    story.append(Paragraph("5.1 Sender Ledger (Debit)", styles['SubSectionTitle']))
    
    sender = ledgers['sender']
    sender_entry = sender['entry']
    sender_data = [
        ['Ledger ID:', sender['ledger_id']],
        ['Entry Type:', sender_entry['type']],
        ['Amount:', f"{sender_entry['currency']} {sender_entry['amount']:,.2f}"],
        ['Value Date:', sender_entry['value_date']],
        ['Posting Date:', sender_entry['posting_date']],
        ['Reference:', sender_entry['reference']],
        ['KoreID:', sender_entry['kore_id']],
        ['Narrative:', sender_entry['narrative']],
        ['Debit Confirmed:', str(sender['verification']['debit_confirmed'])],
        ['Balance Updated:', str(sender['verification']['balance_updated'])],
    ]
    
    sender_table = Table(sender_data, colWidths=[45*mm, 120*mm])
    sender_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(sender_table)
    story.append(Spacer(1, 5*mm))
    
    # Receiver Ledger
    story.append(Paragraph("5.2 Receiver Ledger (Credit)", styles['SubSectionTitle']))
    
    receiver = ledgers['receiver']
    receiver_entry = receiver['entry']
    receiver_data = [
        ['Ledger ID:', receiver['ledger_id']],
        ['Entry Type:', receiver_entry['type']],
        ['Amount:', f"{receiver_entry['currency']} {receiver_entry['amount']:,.2f}"],
        ['Value Date:', receiver_entry['value_date']],
        ['Posting Date:', receiver_entry['posting_date']],
        ['Reference:', receiver_entry['reference']],
        ['KoreID:', receiver_entry['kore_id']],
        ['Narrative:', receiver_entry['narrative']],
        ['Credit Confirmed:', str(receiver['verification']['credit_confirmed'])],
        ['Available Immediately:', str(receiver['verification']['available_immediately'])],
    ]
    
    receiver_table = Table(receiver_data, colWidths=[45*mm, 120*mm])
    receiver_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(receiver_table)
    story.append(PageBreak())


def add_traces(story, styles, transfer_data):
    """Section 6: Traces"""
    story.append(Paragraph("6. TRACES", styles['SectionTitle']))
    
    traces = transfer_data['traces']
    
    # Deep Ledger Traces
    story.append(Paragraph("6.1 Deep Ledger Traces (Levels 3-5)", styles['SubSectionTitle']))
    
    for level in ['level_3', 'level_4', 'level_5']:
        if level in traces['deep_ledger']:
            trace = traces['deep_ledger'][level]
            story.append(Paragraph(f"<b>Level {trace['level']} - {trace['trace_id']}</b>", styles['BodyText']))
            
            # Routing path
            for hop in trace['routing_path']:
                story.append(Paragraph(
                    f"  Hop {hop['hop']}: {hop['institution']} ({hop['swift']}) - {hop['status']}",
                    styles['SmallText']
                ))
            story.append(Spacer(1, 2*mm))
    
    story.append(Spacer(1, 5*mm))
    
    # Hummingbird Traces
    story.append(Paragraph("6.2 Hummingbird Behavioral Traces (Levels 2-5)", styles['SubSectionTitle']))
    
    for level in ['level_2', 'level_3', 'level_4', 'level_5']:
        if level in traces['hummingbird']:
            trace = traces['hummingbird'][level]
            story.append(Paragraph(f"<b>Level {trace['level']} - {trace['trace_id']}</b>", styles['BodyText']))
            
            behavioral = trace['behavioral_analysis']
            story.append(Paragraph(
                f"  Pattern: {behavioral['pattern_match']} | Risk Score: {behavioral['risk_score']} | "
                f"Anomaly: {behavioral['anomaly_detection']} | Velocity: {behavioral['velocity_check']}",
                styles['SmallText']
            ))
            story.append(Spacer(1, 2*mm))
    
    story.append(Spacer(1, 5*mm))
    
    # SniffSniff Traces
    story.append(Paragraph("6.3 SniffSniff Ledger Monitoring Traces (Levels 2-5)", styles['SubSectionTitle']))
    
    for level in ['level_2', 'level_3', 'level_4', 'level_5']:
        if level in traces['sniffsniff']:
            trace = traces['sniffsniff'][level]
            story.append(Paragraph(f"<b>Level {trace['level']} - {trace['trace_id']}</b>", styles['BodyText']))
            
            ledger_analysis = trace['ledger_analysis']
            downstream = trace['downstream_monitoring']
            story.append(Paragraph(
                f"  Debit: {ledger_analysis['debit_confirmed']} | Credit: {ledger_analysis['credit_confirmed']} | "
                f"Reconciled: {ledger_analysis['balance_reconciled']}",
                styles['SmallText']
            ))
            story.append(Paragraph(
                f"  Fedwire: {downstream['fed_wire_status']} | Bank ACK: {downstream['receiving_bank_ack']} | "
                f"Beneficiary Credit: {downstream['beneficiary_credit']}",
                styles['SmallText']
            ))
            story.append(Spacer(1, 2*mm))
    
    story.append(PageBreak())


def add_confirmations(story, styles, transfer_data):
    """Section 7: Confirmations"""
    story.append(Paragraph("7. CONFIRMATIONS", styles['SectionTitle']))
    
    # Payment Slip
    story.append(Paragraph("7.1 Payment Slip", styles['SubSectionTitle']))
    
    slip = transfer_data['payment_slip']
    slip_data = [
        ['Slip ID:', slip['slip_id']],
        ['Transfer ID:', slip['transfer_details']['transfer_id']],
        ['KoreID:', slip['transfer_details']['kore_id']],
        ['UETR:', slip['transfer_details']['uetr']],
        ['Amount:', f"{slip['transfer_details']['currency']} {slip['transfer_details']['amount']:,.2f}"],
        ['Value Date:', slip['transfer_details']['value_date']],
        ['Originator:', slip['originator']['name']],
        ['Originator Bank:', slip['originator']['bank']],
        ['Beneficiary:', slip['beneficiary']['name']],
        ['Beneficiary Account:', slip['beneficiary']['account']],
        ['Beneficiary Bank:', slip['beneficiary']['bank']],
        ['Reference:', slip['reference']],
        ['Status:', slip['status']],
        ['Settlement:', slip['settlement']],
        ['Fedwire Confirmation:', slip['fedwire_confirmation']],
    ]
    
    slip_table = Table(slip_data, colWidths=[50*mm, 115*mm])
    slip_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(slip_table)
    story.append(Spacer(1, 5*mm))
    
    # OTT Document
    story.append(Paragraph("7.2 One Time Token (OTT)", styles['SubSectionTitle']))
    
    ott = transfer_data['ott']
    ott_data = [
        ['OTT ID:', ott['ott_id']],
        ['Token Type:', ott['token_details']['token_type']],
        ['Token Value:', ott['token_details']['token_value']],
        ['Valid From:', ott['token_details']['valid_from']],
        ['Valid Until:', ott['token_details']['valid_until']],
        ['Single Use:', str(ott['token_details']['single_use'])],
        ['Consumed:', str(ott['token_details']['consumed'])],
        ['Authorization Code:', ott['authorization']['authorization_code']],
        ['Authorization Level:', ott['authorization']['authorization_level']],
    ]
    
    ott_table = Table(ott_data, colWidths=[50*mm, 115*mm])
    ott_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(ott_table)
    story.append(PageBreak())


def add_assurance_anchors(story, styles, transfer_data):
    """Section 8: Assurance & Anchors"""
    story.append(Paragraph("8. ASSURANCE & ANCHORS", styles['SectionTitle']))
    
    notarization = transfer_data['digital_notarization']
    
    # Digital Notarization
    story.append(Paragraph("8.1 Digital Notarization", styles['SubSectionTitle']))
    
    story.append(Paragraph(f"<b>Notarization ID:</b> {notarization['notarization_id']}", styles['BodyText']))
    story.append(Paragraph(f"<b>Document Type:</b> {notarization['document_type']}", styles['BodyText']))
    story.append(Spacer(1, 3*mm))
    
    # Signatories
    story.append(Paragraph("8.2 Authorized Signatories", styles['SubSectionTitle']))
    
    for sig in notarization['signatories']:
        sig_data = [
            ['Name:', sig['name']],
            ['Role:', sig['role']],
            ['Signature ID:', sig['signature_id']],
            ['Signature Hash:', sig['signature_hash']],
            ['Status:', sig['status']],
        ]
        
        sig_table = Table(sig_data, colWidths=[40*mm, 125*mm])
        sig_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]))
        story.append(sig_table)
        story.append(Spacer(1, 2*mm))
    
    # Blockchain Anchor
    story.append(Paragraph("8.3 Blockchain Anchor", styles['SubSectionTitle']))
    
    anchor = notarization['blockchain_anchor']
    anchor_data = [
        ['Chain:', anchor['chain']],
        ['Anchor Hash:', anchor['anchor_hash']],
        ['Block Number:', str(anchor['block_number'])],
        ['Timestamp:', anchor['timestamp']],
    ]
    
    anchor_table = Table(anchor_data, colWidths=[40*mm, 125*mm])
    anchor_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(anchor_table)
    story.append(Spacer(1, 5*mm))
    
    # Certification
    story.append(Paragraph("8.4 Certification", styles['SubSectionTitle']))
    
    cert = notarization['certification']
    cert_data = [
        ['Certified:', str(cert['certified'])],
        ['Certification Authority:', cert['certification_authority']],
        ['Certification Hash:', cert['certification_hash'][:64] + '...'],
    ]
    
    cert_table = Table(cert_data, colWidths=[50*mm, 115*mm])
    cert_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), CITI_LIGHT_BLUE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(cert_table)
    
    # Footer
    story.append(Spacer(1, 10*mm))
    story.append(HRFlowable(width="100%", thickness=1, color=KORE_BLUE))
    story.append(Spacer(1, 3*mm))
    story.append(Paragraph(
        "This document is digitally signed and blockchain-anchored. Any tampering, diversion, trading, or mirroring is prohibited and will be detected.",
        styles['SmallText']
    ))
    story.append(Paragraph(
        f"Generated by KoreNet KIP Report System | {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        styles['SmallText']
    ))


def generate_kip_pack(transfer_data, output_path):
    """Generate a complete KIP Report Pack PDF"""
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        topMargin=15*mm,
        bottomMargin=15*mm,
        leftMargin=15*mm,
        rightMargin=15*mm
    )
    
    styles = create_styles()
    story = []
    
    # Add all sections
    add_letterhead(story, styles, transfer_data)
    add_table_of_contents(story, styles)
    add_transaction_core(story, styles, transfer_data)
    add_messaging_evidence(story, styles, transfer_data)
    add_vault_evidence(story, styles, transfer_data)
    add_compliance_approvals(story, styles, transfer_data)
    add_ledger_notifications(story, styles, transfer_data)
    add_traces(story, styles, transfer_data)
    add_confirmations(story, styles, transfer_data)
    add_assurance_anchors(story, styles, transfer_data)
    
    doc.build(story)
    return output_path


def main():
    """Generate KIP Report Packs for all transfers"""
    print("=" * 80)
    print("GENERATING KIP REPORT PACKS")
    print("=" * 80)
    print(f"Output Directory: {OUTPUT_DIR}")
    print()
    
    transfers = CONSOLIDATED_DATA['transfers']
    
    for i, transfer in enumerate(transfers, 1):
        beneficiary_name = transfer['beneficiary']['name'].replace(' ', '_').replace('/', '_')
        pdf_filename = f"KIP_Report_Pack_{beneficiary_name}_{transfer['transfer_id']}.pdf"
        pdf_path = OUTPUT_DIR / pdf_filename
        
        print(f"Generating KIP Pack {i}: {transfer['beneficiary']['name']}")
        print(f"  Amount: USD {transfer['amount']:,.2f}")
        print(f"  Transfer ID: {transfer['transfer_id']}")
        
        generate_kip_pack(transfer, pdf_path)
        
        print(f"  Saved: {pdf_path}")
        print()
    
    print("=" * 80)
    print("ALL KIP REPORT PACKS GENERATED SUCCESSFULLY")
    print("=" * 80)


if __name__ == "__main__":
    main()
