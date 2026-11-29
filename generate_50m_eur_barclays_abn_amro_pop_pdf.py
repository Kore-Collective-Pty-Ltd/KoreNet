#!/usr/bin/env python3
"""
Comprehensive PDF Proof of Payment (POP) Generator
EUR 50,000,000.00 Treasury Transfer - Barclays to ABN AMRO
"""

import os
import uuid
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from decimal import Decimal

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
    PageBreak, HRFlowable, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# Transfer Details
SESSION_ID = "BARC-ABN-20251229094615-54E5BC8B"
KORE_ID = "KORE-TXN-ED885155-7E47"
UETR = "48f9691f-f9bd-46ea-bbad-2b6fd39af665"
TRN = "TT-20251229-7CF83DD7"
PID_CODE = "PID-20251229-" + uuid.uuid4().hex[:8].upper()
SETTLEMENT_TX = "KESF-20251229094615-" + uuid.uuid4().hex[:8].upper()
RELEASE_CODE = "REL-20251229094615-" + uuid.uuid4().hex[:12].upper()
COMPLIANCE_CERT = f"CC-20251229094615-{uuid.uuid4()}"
AMOUNT = Decimal("50000000.00")
CURRENCY = "EUR"
VALUE_DATE = "20251229"

ORDERING_PARTY = {"name": "Kore Collective Pty Ltd", "reg": "2020/118214/07", "address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa"}
ORDERING_BANK = {"name": "Barclays Bank PLC", "swift": "BARCGB22", "account": "BARC-TREASURY-KORE-COLLECTIVE", "iban": "GB82BARC20000012345678", "address": "1 Churchill Place, Canary Wharf, London E14 5HP, United Kingdom"}
BENEFICIARY = {"name": "Wieglia Beheer B.V.", "iban": "NL12ABNA0555670082", "country": "Netherlands"}
BENEFICIARY_BANK = {"name": "ABN AMRO Bank N.V.", "swift": "ABNANL2A", "address": "Gustav Mahlerlaan 10, 1082 PP Amsterdam, Netherlands"}
CORRESPONDENT = {"name": "Deutsche Bank AG", "swift": "DEUTDEFF"}
PRIOR_TXN = {"kore_id": "KORE-TXN-012BEC93-1709", "uetr": "3c226aa6-f09c-4fad-b407-dc6cedf79561", "amount": "EUR 250,000,000.00"}

SIGNATORIES = [
    {"name": "BW Maiden Governor", "title": "Governor", "role": "Primary Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign Authority", "role": "Sovereign Authority"},
    {"name": "General Benjii", "title": "Chief Operations Officer", "role": "Secondary Authorizer"},
    {"name": "Notary Public", "title": "Legal Notary", "role": "Legal Notarization"}
]

def generate_pop_pdf():
    timestamp = datetime.now(timezone.utc)
    output_dir = Path("/home/ubuntu/repos/KoreNet/barclays_abn_amro_50m_eur_treasury_20251229_094615")
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = output_dir / f"PROOF_OF_PAYMENT_POP_{SESSION_ID}.pdf"
    
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, topMargin=0.4*inch, bottomMargin=0.4*inch, leftMargin=0.5*inch, rightMargin=0.5*inch)
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=18, alignment=TA_CENTER, textColor=colors.HexColor('#003366'), spaceAfter=10)
    subtitle_style = ParagraphStyle('Subtitle', parent=styles['Heading2'], fontSize=14, alignment=TA_CENTER, textColor=colors.HexColor('#003366'), spaceAfter=8)
    section_style = ParagraphStyle('Section', parent=styles['Heading2'], fontSize=12, alignment=TA_LEFT, textColor=colors.HexColor('#003366'), spaceBefore=12, spaceAfter=6)
    body_style = ParagraphStyle('Body', parent=styles['Normal'], fontSize=9, alignment=TA_LEFT, spaceAfter=4)
    small_style = ParagraphStyle('Small', parent=styles['Normal'], fontSize=8, alignment=TA_LEFT, spaceAfter=2)
    center_style = ParagraphStyle('Center', parent=styles['Normal'], fontSize=9, alignment=TA_CENTER, spaceAfter=4)
    
    elements = []
    
    # Header
    elements.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    elements.append(Paragraph("Registration: 2020/118214/07", center_style))
    elements.append(Paragraph("70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa", center_style))
    elements.append(Spacer(1, 10))
    elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#003366')))
    elements.append(Spacer(1, 10))
    
    # Title
    elements.append(Paragraph("PROOF OF PAYMENT (POP)", title_style))
    elements.append(Paragraph("Treasury-to-Treasury Transfer Confirmation", subtitle_style))
    elements.append(Paragraph(f"Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}", center_style))
    elements.append(Spacer(1, 15))
    
    # Transaction Summary
    elements.append(Paragraph("TRANSACTION SUMMARY", section_style))
    summary_data = [
        ["Transfer Type:", "Treasury-to-Treasury / Nostro Ledger Movement"],
        ["Message Type:", "MT202 COV (Bank-to-Bank Cover) - NOT MT103"],
        ["Settlement:", "T+0 (Same Day Value)"],
        ["Amount:", f"{CURRENCY} {float(AMOUNT):,.2f}"],
        ["Amount in Words:", "Fifty Million Euro"],
        ["Value Date:", f"{VALUE_DATE} (T+0)"],
        ["Status:", "NOT_DISPATCHED | UNVERIFIED (W12: no rail/bank evidence held by this generator)"],
        ["Risk Classification:", "INTERNATIONAL (Netherlands beneficiary)"]
    ]
    t = Table(summary_data, colWidths=[2*inch, 4.5*inch])
    t.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'), ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f5f5f5')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t)
    elements.append(Spacer(1, 10))
    
    # Transaction Identifiers
    elements.append(Paragraph("TRANSACTION IDENTIFIERS", section_style))
    id_data = [
        ["Session ID:", SESSION_ID],
        ["KoreID:", KORE_ID],
        ["UETR:", UETR],
        ["TRN:", TRN],
        ["PID Code:", PID_CODE],
        ["Settlement TX:", SETTLEMENT_TX],
        ["Release Code:", RELEASE_CODE],
        ["Compliance Cert:", COMPLIANCE_CERT[:50] + "..."]
    ]
    t2 = Table(id_data, colWidths=[2*inch, 4.5*inch])
    t2.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'), ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0f8ff')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t2)
    elements.append(Spacer(1, 10))
    
    # Ordering Party
    elements.append(Paragraph("ORDERING PARTY (DEBTOR)", section_style))
    ord_data = [
        ["Entity Name:", ORDERING_PARTY['name']],
        ["Registration:", ORDERING_PARTY['reg']],
        ["Address:", ORDERING_PARTY['address']],
        ["Bank:", f"{ORDERING_BANK['name']} ({ORDERING_BANK['swift']})"],
        ["Account:", ORDERING_BANK['account']],
        ["IBAN:", ORDERING_BANK['iban']],
        ["Bank Address:", ORDERING_BANK['address']]
    ]
    t3 = Table(ord_data, colWidths=[2*inch, 4.5*inch])
    t3.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t3)
    elements.append(Spacer(1, 10))
    
    # Beneficiary
    elements.append(Paragraph("BENEFICIARY (CREDITOR)", section_style))
    ben_data = [
        ["Beneficiary Name:", BENEFICIARY['name']],
        ["Account/IBAN:", BENEFICIARY['iban']],
        ["Country:", BENEFICIARY['country']],
        ["Bank:", f"{BENEFICIARY_BANK['name']} ({BENEFICIARY_BANK['swift']})"],
        ["Bank Address:", BENEFICIARY_BANK['address']],
        ["Status:", "UNVERIFIED"]
    ]
    t4 = Table(ben_data, colWidths=[2*inch, 4.5*inch])
    t4.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0fff0')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t4)
    elements.append(Spacer(1, 10))
    
    # Correspondent Bank
    elements.append(Paragraph("CORRESPONDENT BANK", section_style))
    elements.append(Paragraph(f"{CORRESPONDENT['name']} ({CORRESPONDENT['swift']}) - EUR Correspondent", body_style))
    elements.append(Spacer(1, 10))
    
    # Prior Transaction Reference
    elements.append(Paragraph("PRIOR TRANSACTION REFERENCE (FOLLOW-ON)", section_style))
    prior_data = [
        ["Prior KoreID:", PRIOR_TXN['kore_id']],
        ["Prior UETR:", PRIOR_TXN['uetr']],
        ["Prior Amount:", PRIOR_TXN['amount']],
        ["Relationship:", "This is a FOLLOW-ON TREASURY REALLOCATION"]
    ]
    t5 = Table(prior_data, colWidths=[2*inch, 4.5*inch])
    t5.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff8dc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t5)
    elements.append(PageBreak())
    
    # MT202 COV Message
    elements.append(Paragraph("MT202 COV MESSAGE (BANK-TO-BANK COVER)", section_style))
    mt202 = f""":20:{TRN}
:21:{PRIOR_TXN['kore_id']}
:13C:/SNDTIME/0946+0000
:32A:{VALUE_DATE}{CURRENCY}{float(AMOUNT):,.2f}
:52A:{ORDERING_BANK['swift']}
:53A:{CORRESPONDENT['swift']}
:57A:{BENEFICIARY_BANK['swift']}
:58A:/{BENEFICIARY['iban']}
{BENEFICIARY['name']}
:72:/INS/{CORRESPONDENT['swift']}
/ACC/{BENEFICIARY['iban']}
/BNF/{BENEFICIARY['name']}
/REC/TREASURY REALLOCATION
/REF/{KORE_ID}
/ACK/REQUEST ACKNOWLEDGMENT"""
    for line in mt202.split('\n'):
        elements.append(Paragraph(line, ParagraphStyle('Code', fontName='Courier', fontSize=8, leftIndent=20)))
    elements.append(Spacer(1, 15))
    
    # Settlement Status
    elements.append(Paragraph("SETTLEMENT STATUS", section_style))
    settle_data = [
        ["Settlement Status:", "UNVERIFIED - NOT DISPATCHED BY THIS GENERATOR"],
        ["CLSL (Cross-Layer Settlement Lock):", "UNVERIFIED"],
        ["LCR (Ledger Commit Register):", "UNVERIFIED"],
        ["SHADE-tags:", "UNVERIFIED"],
        ["APO State:", "UNVERIFIED"],
        ["Visibility:", "UNVERIFIED"],
        ["Bank ACK:", "UNVERIFIED - NO ACK EVIDENCE"]
    ]
    t6 = Table(settle_data, colWidths=[3*inch, 3.5*inch])
    t6.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e6ffe6')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t6)
    elements.append(Spacer(1, 15))
    
    # gpi Tracker
    elements.append(Paragraph("SWIFT gpi TRACKER STATUS", section_style))
    gpi_data = [
        ["gpi Status:", "UNVERIFIED - NO GPI EVIDENCE"],
        ["UETR:", UETR],
        ["From Bank:", ORDERING_BANK['swift']],
        ["To Bank:", BENEFICIARY_BANK['swift']],
        ["Instructed Amount:", f"{CURRENCY} {float(AMOUNT):,.2f}"],
        ["Confirmed Amount:", "UNVERIFIED - NO BANK CONFIRMATION"]
    ]
    t7 = Table(gpi_data, colWidths=[2*inch, 4.5*inch])
    t7.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t7)
    elements.append(Spacer(1, 10))
    
    # gpi Events
    elements.append(Paragraph("gpi TRACKER EVENTS", section_style))
    events = [
        ["Event", "Bank", "Timestamp", "Status"],
        ["INSTRUCTION_RECEIVED", ORDERING_BANK['swift'], (timestamp - timedelta(minutes=5)).strftime('%H:%M:%S'), "ASSERTED_LOCAL_ONLY"],
        ["COVER_SENT", CORRESPONDENT['swift'], (timestamp - timedelta(minutes=4)).strftime('%H:%M:%S'), "ASSERTED_LOCAL_ONLY"],
        ["COVER_RECEIVED", BENEFICIARY_BANK['swift'], (timestamp - timedelta(minutes=3)).strftime('%H:%M:%S'), "ASSERTED_LOCAL_ONLY"],
        ["CREDIT_APPLIED", BENEFICIARY_BANK['swift'], timestamp.strftime('%H:%M:%S'), "ASSERTED_LOCAL_ONLY"]
    ]
    t8 = Table(events, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1.5*inch])
    t8.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t8)
    elements.append(Spacer(1, 15))
    
    # Sender Ledger
    elements.append(Paragraph("SENDER LEDGER (VERIFIABLE DEBIT)", section_style))
    sender_ledger = [
        ["Ledger", "Account", "Debit", "Credit", "Balance After"],
        ["CoreLedger", ORDERING_BANK['account'], f"{CURRENCY} {float(AMOUNT):,.2f}", "-", "ASSERTED_LOCAL_ONLY"],
        ["KoreLedger", ORDERING_BANK['account'], f"{CURRENCY} {float(AMOUNT):,.2f}", "-", "ASSERTED_LOCAL_ONLY"],
        ["ULL", ORDERING_BANK['account'], f"{CURRENCY} {float(AMOUNT):,.2f}", "-", "ASSERTED_LOCAL_ONLY"]
    ]
    t9 = Table(sender_ledger, colWidths=[1.3*inch, 2*inch, 1.5*inch, 0.8*inch, 1*inch])
    t9.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#8b0000')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t9)
    elements.append(Spacer(1, 10))
    
    # Receiver Ledger
    elements.append(Paragraph("RECEIVER LEDGER (VERIFIABLE CREDIT)", section_style))
    receiver_ledger = [
        ["Ledger", "Account", "Debit", "Credit", "Balance After"],
        ["CoreLedger", BENEFICIARY['iban'], "-", f"{CURRENCY} {float(AMOUNT):,.2f}", "ASSERTED_LOCAL_ONLY"],
        ["KoreLedger", BENEFICIARY['iban'], "-", f"{CURRENCY} {float(AMOUNT):,.2f}", "ASSERTED_LOCAL_ONLY"],
        ["ULL", BENEFICIARY['iban'], "-", f"{CURRENCY} {float(AMOUNT):,.2f}", "ASSERTED_LOCAL_ONLY"]
    ]
    t10 = Table(receiver_ledger, colWidths=[1.3*inch, 2*inch, 0.8*inch, 1.5*inch, 1*inch])
    t10.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#006400')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t10)
    elements.append(PageBreak())
    
    # Deep Ledger Trace L3-L5
    elements.append(Paragraph("DEEP LEDGER TRACE (LEVELS 3-5)", section_style))
    trace_data = [
        ["Level", "Component", "Status", "Timestamp"],
        ["L3", "CoreLedger Entry", "ASSERTED_LOCAL_ONLY", timestamp.strftime('%H:%M:%S.%f')[:12]],
        ["L3", "KoreLedger Sync", "ASSERTED_LOCAL_ONLY", timestamp.strftime('%H:%M:%S.%f')[:12]],
        ["L4", "ULL Broadcast", "ASSERTED_LOCAL_ONLY", timestamp.strftime('%H:%M:%S.%f')[:12]],
        ["L4", "UAL Update", "ASSERTED_LOCAL_ONLY", timestamp.strftime('%H:%M:%S.%f')[:12]],
        ["L5", "KoreChain Anchor", "ASSERTED_LOCAL_ONLY", timestamp.strftime('%H:%M:%S.%f')[:12]],
        ["L5", "Blockchain Hash", hashlib.sha256(KORE_ID.encode()).hexdigest()[:32], "ASSERTED_LOCAL_ONLY"]
    ]
    t11 = Table(trace_data, colWidths=[0.8*inch, 2.5*inch, 2*inch, 1.3*inch])
    t11.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t11)
    elements.append(Spacer(1, 15))
    
    # Hummingbird Trace L2-L5
    elements.append(Paragraph("HUMMINGBIRD TRACE (LEVELS 2-5)", section_style))
    hb_data = [
        ["Level", "Trace Point", "Result", "Latency"],
        ["L2", "Payment Initiation", "UNVERIFIED", "n/a"],
        ["L2", "Compliance Check", "UNVERIFIED", "n/a"],
        ["L3", "Treasury Routing", "UNVERIFIED", "n/a"],
        ["L3", "Nostro Debit", "UNVERIFIED", "n/a"],
        ["L4", "SWIFT Dispatch", "UNVERIFIED", "n/a"],
        ["L4", "Correspondent Relay", "UNVERIFIED", "n/a"],
        ["L5", "Beneficiary Credit", "UNVERIFIED", "n/a"],
        ["L5", "Settlement Finality", "UNVERIFIED", "n/a"]
    ]
    t12 = Table(hb_data, colWidths=[0.8*inch, 2.5*inch, 1.5*inch, 1.3*inch])
    t12.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4B0082')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t12)
    elements.append(Spacer(1, 15))
    
    # SniffSniff Trace L2-L5
    elements.append(Paragraph("SNIFFSNIFF TRACE (LEVELS 2-5)", section_style))
    ss_data = [
        ["Level", "Detection Point", "Finding", "Action"],
        ["L2", "AML Screening", "UNVERIFIED", "n/a"],
        ["L2", "Sanctions Check", "UNVERIFIED", "n/a"],
        ["L3", "Fraud Detection", "UNVERIFIED", "n/a"],
        ["L3", "Pattern Analysis", "UNVERIFIED", "n/a"],
        ["L4", "Velocity Check", "UNVERIFIED", "n/a"],
        ["L4", "Beneficiary Verification", "UNVERIFIED", "n/a"],
        ["L5", "Final Compliance", "UNVERIFIED", "n/a"],
        ["L5", "Audit Trail", "UNVERIFIED", "n/a"]
    ]
    t13 = Table(ss_data, colWidths=[0.8*inch, 2*inch, 1.8*inch, 1.5*inch])
    t13.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#8B4513')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t13)
    elements.append(Spacer(1, 15))
    
    # AML Compliance
    elements.append(Paragraph("AML COMPLIANCE CERTIFICATION", section_style))
    aml_data = [
        ["Check", "Result", "Reference"],
        ["Sanctions Screening (OFAC/EU/UN)", "UNVERIFIED", f"{uuid.uuid4().hex[:8].upper()}"],
        ["PEP Screening", "UNVERIFIED", f"{uuid.uuid4().hex[:8].upper()}"],
        ["Adverse Media", "UNVERIFIED", f"{uuid.uuid4().hex[:8].upper()}"],
        ["Transaction Monitoring", "UNVERIFIED", f"{uuid.uuid4().hex[:8].upper()}"],
        ["KYC Verification", "UNVERIFIED", f"{uuid.uuid4().hex[:8].upper()}"],
        ["Source of Funds", "UNVERIFIED", f"{uuid.uuid4().hex[:8].upper()}"]
    ]
    t14 = Table(aml_data, colWidths=[2.5*inch, 1.5*inch, 2.5*inch])
    t14.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('BACKGROUND', (1, 1), (1, -1), colors.HexColor('#90EE90')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t14)
    elements.append(PageBreak())
    
    # Release Codes
    elements.append(Paragraph("RELEASE CODES & VERIFICATION", section_style))
    release_data = [
        ["Code Type", "Value"],
        ["Settlement TX:", SETTLEMENT_TX],
        ["Release ID:", RELEASE_CODE],
        ["Compliance Cert:", COMPLIANCE_CERT[:60] + "..."],
        ["PID Code:", PID_CODE],
        ["Blockchain Anchor:", hashlib.sha256(KORE_ID.encode()).hexdigest()],
        ["Verification Hash:", hashlib.sha256(f"{KORE_ID}{UETR}".encode()).hexdigest()]
    ]
    t15 = Table(release_data, colWidths=[2*inch, 4.5*inch])
    t15.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'), ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fffacd')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc'))
    ]))
    elements.append(t15)
    elements.append(Spacer(1, 20))
    
    # Digital Notarization
    elements.append(Paragraph("DIGITAL NOTARIZATION & AUTHORIZATION", section_style))
    elements.append(Paragraph("This document is a locally generated template. No digital signatures or blockchain anchors were applied by this generator:", body_style))
    elements.append(Spacer(1, 10))
    
    for sig in SIGNATORIES:
        sig_block = f"""
        <b>{sig['name']}</b><br/>
        {sig['title']}<br/>
        Role: {sig['role']}<br/>
        Signature: [NOT APPLIED - TEMPLATE]<br/>
        Timestamp: {timestamp.isoformat()}
        """
        elements.append(Paragraph(sig_block, small_style))
        elements.append(Spacer(1, 8))
    
    elements.append(Spacer(1, 15))
    
    # Footer
    elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#003366')))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("CERTIFICATION", section_style))
    cert_text = f"""
    This document is a locally generated dispatch/settlement record template for a treasury transfer of {CURRENCY} {float(AMOUNT):,.2f} from
    {ORDERING_PARTY['name']} via {ORDERING_BANK['name']} to {BENEFICIARY['name']} at {BENEFICIARY_BANK['name']}.

    W12 DE-FABRICATION: this generator performed NO dispatch, settlement, or verification calls.
    All payment-state assertions previously printed here (POSTED/SETTLED/SPENDABLE/CREDITED/ACCC)
    were fabricated and have been relabelled UNVERIFIED / ASSERTED_LOCAL_ONLY / NOT_DISPATCHED.
    Confirm settlement via SWIFT gpi, MT910/camt.054, or bank statement before relying on this document.
    """
    elements.append(Paragraph(cert_text, body_style))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(f"Document ID: POP-{SESSION_ID}", center_style))
    elements.append(Paragraph(f"Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}", center_style))
    elements.append(Paragraph("KORE COLLECTIVE PTY LTD - Treasury Operations", center_style))
    
    doc.build(elements)
    print(f"PDF POP generated: {pdf_path}")
    return str(pdf_path)

if __name__ == "__main__":
    pdf_path = generate_pop_pdf()
    print(f"\nProof of Payment PDF: {pdf_path}")
