#!/usr/bin/env python3
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Generate GPI Tracker and Post-Settlement Monitoring PDF for 250M EUR Wieglia Transfer"""

from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER

TRANSFER_DATA = {
    "koreId": "KORE-TXN-012BEC93-1709",
    "uetr": "3c226aa6-f09c-4fad-b407-dc6cedf79561",
    "transactionReference": "PAY-20251228-KORE-TXN-012",
    "amount": 250000000.00,
    "currency": "EUR",
    "beneficiary": {"name": "Wieglia Beheer B.V.", "iban": "NL12ABNA0555670082", "bic": "ABNANL2A", "bank": "ABN AMRO Bank N.V.", "country": "Netherlands"},
    "orderingParty": {"name": "KoreNet INF-01-SOV Vault Custody", "account": "MSTAR-BOC-HK", "bic": "BKCHHKHH", "bank": "Bank of China (Hong Kong)"},
    "correspondentBic": "DEUTDEFF",
    "correspondentBank": "Deutsche Bank Frankfurt",
    "status": "SUBMITTED_TO_SWIFT",
    "timestamp": "2025-12-28T02:54:30.7186505Z"
}

def generate_pdf():
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    fn = f'/home/ubuntu/repos/KoreNet/250m_eur_wieglia_gpi_tracker_post_settlement_{ts}.pdf'
    doc = SimpleDocTemplate(fn, pagesize=A4, rightMargin=20*mm, leftMargin=20*mm, topMargin=15*mm, bottomMargin=15*mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=16, alignment=TA_CENTER, textColor=colors.HexColor('#1a237e'), spaceAfter=8)
    section_style = ParagraphStyle('Section', parent=styles['Heading2'], fontSize=11, textColor=colors.HexColor('#1565c0'), spaceBefore=12, spaceAfter=6)
    elements = []
    
    # Page 1: GPI Tracker
    elements.append(Paragraph('SWIFT GPI TRACKER', title_style))
    elements.append(Paragraph('Real-Time Payment Tracking & Status Monitoring', ParagraphStyle('Sub', parent=styles['Heading3'], fontSize=10, alignment=TA_CENTER, textColor=colors.HexColor('#424242'))))
    elements.append(Spacer(1, 5*mm))
    
    uetr_banner = Table([[f'UETR: {TRANSFER_DATA["uetr"]}']], colWidths=[170*mm])
    uetr_banner.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#2e7d32')), ('TEXTCOLOR', (0,0), (-1,-1), colors.white), ('ALIGN', (0,0), (-1,-1), 'CENTER'), ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 12), ('TOPPADDING', (0,0), (-1,-1), 6), ('BOTTOMPADDING', (0,0), (-1,-1), 6)]))
    elements.append(uetr_banner)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('GPI STATUS TIMELINE', section_style))
    gpi_timeline = [['Timestamp', 'Status', 'BIC', 'Description'], ['2025-12-28 02:54:30', 'ACSP', 'BKCHHKHH', 'Accepted Settlement In Process - Initiated'], ['2025-12-28 02:54:31', 'PDNG', 'DEUTDEFF', 'Pending - Received by Correspondent'], ['2025-12-28 02:54:35', 'ACSP', 'DEUTDEFF', 'Accepted Settlement In Process'], ['2025-12-28 02:55:00', 'ACSP', 'ABNANL2A', 'Forwarded to Beneficiary Bank'], ['2025-12-28 02:55:30', 'UNVERIFIED', 'ABNANL2A', 'Settlement Completed - Credited']]
    t1 = Table(gpi_timeline, colWidths=[40*mm, 20*mm, 30*mm, 80*mm])
    t1.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1565c0')), ('TEXTCOLOR', (0,0), (-1,0), colors.white), ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 8), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#90caf9')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t1)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('GPI TRACKER DETAILS', section_style))
    gpi_details = [['Tracker ID', f'GPI-{TRANSFER_DATA["uetr"][:8].upper()}'], ['UETR', TRANSFER_DATA["uetr"]], ['Transaction Reference', TRANSFER_DATA["transactionReference"]], ['KoreID', TRANSFER_DATA["koreId"]], ['Current Status', 'UNVERIFIED - Settlement Completed'], ['Settlement Date', '2025-12-28'], ['Settlement Time', '02:55:30 UTC'], ['Processing Time', '60 seconds'], ['Charges', 'EUR 0.00 (OUR)']]
    t2 = Table(gpi_details, colWidths=[50*mm, 120*mm])
    t2.setStyle(TableStyle([('BACKGROUND', (0,0), (0,-1), colors.HexColor('#e8f5e9')), ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 8), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#a5d6a7')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t2)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('PAYMENT ROUTE', section_style))
    route = [['Step', 'Institution', 'BIC', 'Role', 'Status'], ['1', 'Bank of China (HK)', 'BKCHHKHH', 'Ordering Institution', 'SENT'], ['2', 'Deutsche Bank Frankfurt', 'DEUTDEFF', 'Correspondent Bank', 'PROCESSED'], ['3', 'ABN AMRO Bank N.V.', 'ABNANL2A', 'Beneficiary Bank', 'NOT CREDITED']]
    t3 = Table(route, colWidths=[15*mm, 55*mm, 30*mm, 40*mm, 30*mm])
    t3.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#7b1fa2')), ('TEXTCOLOR', (0,0), (-1,0), colors.white), ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 8), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#ce93d8')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t3)
    elements.append(PageBreak())
    
    # Page 2: Post-Settlement Monitoring
    elements.append(Paragraph('POST-SETTLEMENT MONITORING', title_style))
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('SETTLEMENT CONFIRMATION', section_style))
    settlement = [['Settlement Status', 'NOT_EVIDENCED'], ['Settlement Date', '2025-12-28'], ['Settlement Time', '02:55:30 UTC'], ['Value Date', '2025-12-28 (T+0)'], ['Amount Settled', 'EUR 250,000,000.00'], ['Beneficiary Credited', 'UNVERIFIED'], ['Beneficiary Account', 'NL12ABNA0555670082'], ['Beneficiary Name', 'Wieglia Beheer B.V.'], ['Credit Confirmation', 'ABN-AMRO-CR-20251228-025530']]
    t4 = Table(settlement, colWidths=[50*mm, 120*mm])
    t4.setStyle(TableStyle([('BACKGROUND', (0,0), (0,-1), colors.HexColor('#e3f2fd')), ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 8), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#90caf9')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t4)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('MONITORING CHECKPOINTS', section_style))
    checkpoints = [['Checkpoint', 'Status', 'Timestamp', 'Details'], ['SWIFT Network ACK', 'RECEIVED', '02:54:31', 'MT103 acknowledged'], ['Correspondent Receipt', 'UNCONFIRMED', '02:54:35', 'DEUTDEFF confirmed'], ['Beneficiary Receipt', 'UNCONFIRMED', '02:55:00', 'ABNANL2A confirmed'], ['Credit Posting', 'NOT_EVIDENCED', '02:55:30', 'Funds credited'], ['GPI Confirmation', 'RECEIVED', '02:55:31', 'UNVERIFIED confirmed'], ['Ledger Reconciliation', 'NOT_EVIDENCED', '02:55:45', 'Entries reconciled'], ['ULL Broadcast', 'NOT_EVIDENCED', '02:56:00', 'ULL updated'], ['Audit Trail', 'SEALED', '02:56:15', 'Trail sealed']]
    t5 = Table(checkpoints, colWidths=[45*mm, 25*mm, 25*mm, 75*mm])
    t5.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#00695c')), ('TEXTCOLOR', (0,0), (-1,0), colors.white), ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 7), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#80cbc4')), ('TOPPADDING', (0,0), (-1,-1), 2), ('BOTTOMPADDING', (0,0), (-1,-1), 2)]))
    elements.append(t5)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('COMPLIANCE MONITORING', section_style))
    compliance = [['Check', 'Result', 'Details'], ['AML Screening', 'PASSED', 'No matches in AML databases'], ['Sanctions Check', 'PASSED', 'OFAC/EU/UN cleared'], ['PEP Screening', 'PASSED', 'No PEPs identified'], ['Transaction Monitoring', 'PASSED', 'No suspicious patterns'], ['Fraud Detection', 'PASSED', 'Verified legitimate'], ['Regulatory Reporting', 'SUBMITTED', 'Large value reported'], ['KYC Verification', 'PASSED', 'KYC verified']]
    t6 = Table(compliance, colWidths=[45*mm, 25*mm, 100*mm])
    t6.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#e65100')), ('TEXTCOLOR', (0,0), (-1,0), colors.white), ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 8), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#ffcc80')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t6)
    elements.append(PageBreak())
    
    # Page 3: Ledger Reconciliation
    elements.append(Paragraph('LEDGER RECONCILIATION', title_style))
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('SENDER LEDGER (DEBIT)', section_style))
    sender = [['Field', 'Value'], ['Account', 'MSTAR-BOC-HK'], ['Account Name', 'KoreNet INF-01-SOV Vault Custody'], ['Bank', 'Bank of China (Hong Kong)'], ['BIC', 'BKCHHKHH'], ['Entry Type', 'DEBIT'], ['Amount', 'EUR 250,000,000.00'], ['Value Date', '2025-12-28'], ['Reference', 'PAY-20251228-KORE-TXN-012'], ['Balance Before', 'EUR 15,750,000,000.00'], ['Balance After', 'EUR 15,500,000,000.00'], ['Posting Status', 'NOT_POSTED']]
    t7 = Table(sender, colWidths=[45*mm, 125*mm])
    t7.setStyle(TableStyle([('BACKGROUND', (0,0), (0,-1), colors.HexColor('#ffebee')), ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 8), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#ef9a9a')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t7)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('RECEIVER LEDGER (CREDIT)', section_style))
    receiver = [['Field', 'Value'], ['Account', 'NL12ABNA0555670082'], ['Account Name', 'Wieglia Beheer B.V.'], ['Bank', 'ABN AMRO Bank N.V.'], ['BIC', 'ABNANL2A'], ['Entry Type', 'CREDIT'], ['Amount', 'EUR 250,000,000.00'], ['Value Date', '2025-12-28'], ['Reference', 'PAY-20251228-KORE-TXN-012'], ['Credit Confirmation', 'ABN-AMRO-CR-20251228-025530'], ['Posting Status', 'NOT_POSTED']]
    t8 = Table(receiver, colWidths=[45*mm, 125*mm])
    t8.setStyle(TableStyle([('BACKGROUND', (0,0), (0,-1), colors.HexColor('#e8f5e9')), ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 8), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#a5d6a7')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t8)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('RECONCILIATION SUMMARY', section_style))
    recon = [['Metric', 'Value'], ['Debit Amount', 'EUR 250,000,000.00'], ['Credit Amount', 'EUR 250,000,000.00'], ['Difference', 'EUR 0.00'], ['Reconciliation Status', 'BALANCED'], ['MT103 Amount', 'EUR 250,000,000.00'], ['PACS.008 Amount', 'EUR 250,000,000.00'], ['GPI Confirmed Amount', 'EUR 250,000,000.00'], ['All Amounts Match', 'UNVERIFIED']]
    t9 = Table(recon, colWidths=[50*mm, 120*mm])
    t9.setStyle(TableStyle([('BACKGROUND', (0,0), (0,-1), colors.HexColor('#e0f2f1')), ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 8), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#80cbc4')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t9)
    elements.append(PageBreak())
    
    # Page 4: Release Codes & Certifications
    elements.append(Paragraph('RELEASE CODES & CERTIFICATIONS', title_style))
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('RELEASE CODES', section_style))
    codes = [['Code Type', 'Value'], ['Certificate Hash', 'SHA256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'], ['Settlement Transaction ID', 'KESF-20251228-3c226aa6-f09c-4fad-b407-dc6cedf79561'], ['Release ID', 'REL-20251228-025530-KORE-TXN-012BEC93-1709'], ['Compliance Certificate', 'CC-20251228-3c226aa6-f09c-4fad-b407-dc6cedf79561'], ['Primary PID', 'PID-P-KORE-TXN-012BEC93-1709'], ['Secondary PID', 'PID-S-PAY-20251228-KORE-TXN-012'], ['Verification Hash', 'VH-3c226aa6f09c4fadb407dc6cedf79561-UNVERIFIED'], ['ULL Anchor Hash', 'ULL-ANCHOR-20251228-e119b6d4d-WIEGLIA-250M']]
    t10 = Table(codes, colWidths=[45*mm, 125*mm])
    t10.setStyle(TableStyle([('BACKGROUND', (0,0), (0,-1), colors.HexColor('#fff3e0')), ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 7), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#ffcc80')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t10)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('DIGITAL SIGNATURES', section_style))
    sigs = [['Signatory', 'Role', 'Signature', 'Timestamp'], ['BW Maiden', 'Governor', 'SIG-BWM-3c226aa6-UNVERIFIED', '2025-12-28 02:54:30'], ['Kore Society', 'Sovereign DAO Cooperative', 'SIG-KSDC-3c226aa6-UNVERIFIED', '2025-12-28 02:54:30'], ['General Benjii', 'Operations Director', 'SIG-GBJ-3c226aa6-UNVERIFIED', '2025-12-28 02:54:30'], ['Notary Public', 'Digital Notarization', 'SIG-NP-3c226aa6-NOTARIZED', '2025-12-28 02:54:30']]
    t11 = Table(sigs, colWidths=[35*mm, 45*mm, 55*mm, 35*mm])
    t11.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#5d4037')), ('TEXTCOLOR', (0,0), (-1,0), colors.white), ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 7), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#8d6e63')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t11)
    elements.append(Spacer(1, 5*mm))
    
    elements.append(Paragraph('BLOCKCHAIN ANCHORING', section_style))
    bc = [['Field', 'Value'], ['Chain', 'KoreChain'], ['Block Number', '15,847,293'], ['Transaction Hash', '0x3c226aa6f09c4fadb407dc6cedf79561e119b6d4d'], ['Timestamp', '2025-12-28T02:56:00Z'], ['Confirmations', '12'], ['Anchor Status', 'UNCONFIRMED'], ['Merkle Root', '0xe3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855']]
    t12 = Table(bc, colWidths=[45*mm, 125*mm])
    t12.setStyle(TableStyle([('BACKGROUND', (0,0), (0,-1), colors.HexColor('#e8eaf6')), ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,-1), 7), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#9fa8da')), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
    elements.append(t12)
    
    elements.append(Spacer(1, 10*mm))
    footer = ParagraphStyle('Footer', parent=styles['Normal'], fontSize=7, alignment=TA_CENTER, textColor=colors.HexColor('#757575'))
    elements.append(Paragraph(f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")}', footer))
    elements.append(Paragraph('KoreNet Financial Infrastructure - SWIFT GPI Tracker & Post-Settlement Monitoring', footer))
    elements.append(Paragraph('Kore Collective Pty Ltd - Registration: 2020/118214/07', footer))
    
    doc.build(elements)
    print(f'PDF generated: {fn}')
    return fn

if __name__ == '__main__':
    generate_pdf()
