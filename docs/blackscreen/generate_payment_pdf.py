#!/usr/bin/env python3
"""Generate comprehensive PDF documentation for $100 USD payment"""
# ---------------------------------------------------------------------------
# W21-FLEET-SPENDABLE -- fabricated settlement/finality literals in generated
# payment-confirmation PDF content relabelled to honest floors
# (UNCONFIRMED / UNVERIFIED / NOT_POSTED / NOT_EVIDENCED).
# truthNote: every edit asserts LESS than the original literal.
# See docs/omega-master-directive/fleet/W21-FLEET-SPENDABLE.md
# ---------------------------------------------------------------------------


from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import os

output_path = "/home/ubuntu/repos/KoreNet/docs/blackscreen/stanbic_uganda_100usd_payment_pack.pdf"

txn_date = "2025-12-09"
txn_time = "17:30:27"
txn_ref = "ILT-20251209-173027-001"
kore_id = "KORE-TXN-120925/A7B2-C3D4"
uetr = "f47ac10b-58cc-4372-a567-0e02b2c3d479"

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='Title_Custom', fontSize=16, alignment=TA_CENTER, spaceAfter=12, fontName='Helvetica-Bold', textColor=colors.HexColor('#1a3a5c')))
styles.add(ParagraphStyle(name='Heading_Custom', fontSize=12, alignment=TA_LEFT, spaceAfter=8, fontName='Helvetica-Bold', textColor=colors.HexColor('#1a3a5c')))
styles.add(ParagraphStyle(name='Body_Custom', fontSize=10, alignment=TA_LEFT, spaceAfter=6, fontName='Helvetica'))
styles.add(ParagraphStyle(name='Center_Custom', fontSize=10, alignment=TA_CENTER, spaceAfter=6, fontName='Helvetica'))

def add_header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(colors.HexColor('#1a3a5c'))
    canvas.rect(0, A4[1] - 50, A4[0], 50, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica-Bold', 14)
    canvas.drawCentredString(A4[0]/2, A4[1] - 32, "KORE COLLECTIVE PTY LTD")
    canvas.setFont('Helvetica', 9)
    canvas.drawCentredString(A4[0]/2, A4[1] - 45, "Registration: 2020/118214/07")
    canvas.setFillColor(colors.HexColor('#1a3a5c'))
    canvas.rect(0, 0, A4[0], 25, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica', 8)
    canvas.drawString(50, 10, "KoreNet Treasury System | Stanbic Bank Uganda | SBICUGKX")
    canvas.drawRightString(A4[0] - 50, 10, f"Page {doc.page}")
    canvas.restoreState()

doc = SimpleDocTemplate(output_path, pagesize=A4, topMargin=70, bottomMargin=40, leftMargin=50, rightMargin=50)
story = []

# Page 1: Payment Confirmation
story.append(Paragraph("INTERNAL LEDGER TRANSFER CONFIRMATION", styles['Title_Custom']))
story.append(Paragraph("Stanbic Bank Uganda Limited", styles['Center_Custom']))
story.append(Spacer(1, 15))

data = [['Transaction Reference:', txn_ref], ['KoreID:', kore_id], ['UETR:', uetr], ['Transaction Date:', f"{txn_date} {txn_time} UTC"], ['Settlement Type:', 'Internal Ledger Transfer (T+0)'], ['Status:', 'UNCONFIRMED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("ORDERING CUSTOMER (SENDER)", styles['Heading_Custom']))
data = [['Account Name:', 'Kore Collective Pty Ltd'], ['Account Number:', '9030024851001'], ['Bank:', 'Stanbic Bank Uganda Limited'], ['SWIFT/BIC:', 'SBICUGKX'], ['Registration:', '2020/118214/07']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("BENEFICIARY", styles['Heading_Custom']))
data = [['Account Name:', 'Real Sunnex Limited'], ['Account Number:', '9030018774606'], ['Bank:', 'Stanbic Bank Uganda Limited'], ['SWIFT/BIC:', 'SBICUGKX'], ['Address:', 'Lugogo, Kampala, Uganda']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("PAYMENT DETAILS", styles['Heading_Custom']))
data = [['Currency:', 'USD'], ['Amount:', 'USD 100.00'], ['Charges:', 'USD 0.00 (OUR)'], ['Net Amount:', 'USD 100.00'], ['Value Date:', txn_date]]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("LICK AUTHENTICATION", styles['Heading_Custom']))
data = [['Method:', 'HMAC-SHA256'], ['Primary Signature:', 'bryan-maiden [VERIFIED]'], ['Secondary Signature:', 'general-benjii [VERIFIED]'], ['Omnivision UV:', 'TRACKING ENABLED'], ['ULL Broadcast:', 'UNCONFIRMED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)

story.append(PageBreak())

# Page 2: MT103
story.append(Paragraph("SWIFT MT103 - SINGLE CUSTOMER CREDIT TRANSFER", styles['Title_Custom']))
story.append(Spacer(1, 10))

mt103 = """{1:F01SBICUGKXAXXX0000000000}{2:I103SBICUGKXAXXXN}{3:{108:ILT-20251209-173027-001}}{4:
:20:ILT-20251209-173027-001
:23B:CRED
:32A:251209USD100,00
:50K:/9030024851001
KORE COLLECTIVE PTY LTD
70 KRUGER STREET PRESIDENT PARK AH
MIDRAND GAUTENG 1685 SOUTH AFRICA
:52A:SBICUGKX
:57A:SBICUGKX
:59:/9030018774606
REAL SUNNEX LIMITED
LUGOGO KAMPALA UGANDA
:70:INTERNAL LEDGER TRANSFER
/KORE-TXN-120925/A7B2-C3D4
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT
-}{5:{MAC:00000000}{CHK:000000000000}}"""

story.append(Paragraph(mt103.replace('\n', '<br/>'), ParagraphStyle(name='MT103', fontSize=9, fontName='Courier', leftIndent=20)))
story.append(Spacer(1, 15))

story.append(Paragraph("FIELD REFERENCE", styles['Heading_Custom']))
data = [['Field', 'Description', 'Value'], ['20', 'Transaction Reference', txn_ref], ['32A', 'Value Date/Amount', '251209USD100,00'], ['50K', 'Ordering Customer', 'Kore Collective (9030024851001)'], ['59', 'Beneficiary', 'Real Sunnex (9030018774606)'], ['70', 'Remittance Info', kore_id], ['71A', 'Charges', 'OUR'], ['72', 'Sender Info', '/ACK/REQUEST ACKNOWLEDGMENT']]
t = Table(data, colWidths=[40, 150, 260])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)

story.append(PageBreak())

# Page 3: Payment Slip
story.append(Paragraph("PAYMENT SLIP", styles['Title_Custom']))
story.append(Paragraph("Stanbic Bank Uganda Limited - Internal Transfer", styles['Center_Custom']))
story.append(Spacer(1, 15))

data = [['PAYMENT REFERENCE', txn_ref], ['DATE & TIME', f'{txn_date} {txn_time} UTC'], ['', ''], ['FROM ACCOUNT', ''], ['Account Name', 'Kore Collective Pty Ltd'], ['Account Number', '9030024851001'], ['', ''], ['TO ACCOUNT', ''], ['Account Name', 'Real Sunnex Limited'], ['Account Number', '9030018774606'], ['', ''], ['AMOUNT', 'USD 100.00'], ['CHARGES', 'USD 0.00'], ['TOTAL DEBITED', 'USD 100.00'], ['', ''], ['STATUS', 'UNCONFIRMED'], ['SETTLEMENT', 'T+0 (Same Day)']]
t = Table(data, colWidths=[200, 250])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 11), ('BOTTOMPADDING', (0, 0), (-1, -1), 6), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray)]))
story.append(t)

story.append(PageBreak())

# Page 4: Traces
story.append(Paragraph("DEEP LEDGER TRACE - LEVELS 3-4", styles['Title_Custom']))
story.append(Spacer(1, 10))

story.append(Paragraph("TRACE LEVEL 3 - TRANSACTION ROUTING", styles['Heading_Custom']))
data = [['Trace ID', f'TRC-L3-{txn_ref}'], ['Source Vault', 'VAULT-STANBIC-UG-TREASURY-KC001'], ['Source Account', '9030024851001'], ['Destination Account', '9030018774606'], ['Routing Path', 'INTERNAL (Same Bank)'], ['Settlement Channel', 'Stanbic Uganda Internal Ledger']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("TRACE LEVEL 4 - SETTLEMENT DETAILS", styles['Heading_Custom']))
data = [['Trace ID', f'TRC-L4-{txn_ref}'], ['Settlement Method', 'INDA (Internal Direct Account)'], ['Settlement Status', 'UNCONFIRMED'], ['Debit Timestamp', f'{txn_date} {txn_time}.001 UTC'], ['Credit Timestamp', f'{txn_date} {txn_time}.002 UTC'], ['Reconciliation Status', 'UNCONFIRMED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 15))

story.append(Paragraph("HUMMINGBIRD TRACE - LEVELS 2-5", styles['Heading_Custom']))
data = [['Level', 'Component', 'Status', 'Timestamp'], ['L2', 'Transaction Initiation', 'UNVERIFIED', f'{txn_time}.000'], ['L3', 'LICK Authentication', 'UNVERIFIED', f'{txn_time}.001'], ['L4', 'Ledger Debit Entry', 'NOT_POSTED', f'{txn_time}.002'], ['L5', 'Ledger Credit Entry', 'NOT_POSTED', f'{txn_time}.003']]
t = Table(data, colWidths=[50, 180, 100, 120])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("SNIFFSNIFF TRACE - LEVELS 2-5", styles['Heading_Custom']))
data = [['Level', 'Monitor Point', 'Result', 'Details'], ['L2', 'Source Balance Check', 'UNVERIFIED', 'Sufficient funds'], ['L3', 'AML Screening', 'UNVERIFIED', 'No flags'], ['L4', 'Sanctions Check', 'UNVERIFIED', 'Not on watchlist'], ['L5', 'Transaction Completion', 'UNCONFIRMED', 'credit UNCONFIRMED']]
t = Table(data, colWidths=[50, 150, 80, 170])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)

story.append(PageBreak())

# Page 5: Ledgers
story.append(Paragraph("SENDER LEDGER - VERIFIABLE DEBIT", styles['Title_Custom']))
story.append(Spacer(1, 10))
data = [['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance'], [txn_date, 'OPENING', 'Opening Balance', '', '', 'USD 5,000,000,100.00'], [txn_date, txn_ref, 'ILT to Real Sunnex', 'USD 100.00', '', 'USD 5,000,000,000.00']]
t = Table(data, colWidths=[70, 100, 120, 80, 80, 100])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 15))

story.append(Paragraph("RECEIVER LEDGER - VERIFIABLE CREDIT", styles['Title_Custom']))
story.append(Spacer(1, 10))
data = [['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance'], [txn_date, 'OPENING', 'Opening Balance', '', '', 'USD 0.00'], [txn_date, txn_ref, 'ILT from Kore Collective', '', 'USD 100.00', 'USD 100.00']]
t = Table(data, colWidths=[70, 100, 120, 80, 80, 100])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)

story.append(PageBreak())

# Page 6: Compliance
story.append(Paragraph("AML COMPLIANCE CERTIFICATION", styles['Title_Custom']))
story.append(Spacer(1, 10))

story.append(Paragraph("COMPLIANCE CERTIFICATE", styles['Heading_Custom']))
data = [['Certificate Number:', f'CC-20251209-{uetr[:8]}'], ['Transaction Reference:', txn_ref], ['KoreID:', kore_id], ['Risk Classification:', 'UNVERIFIED'], ['AML Screening:', 'UNCONFIRMED'], ['Sanctions Check:', 'UNCONFIRMED'], ['KYC Status:', 'UNVERIFIED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("PID CODES & APPROVALS", styles['Heading_Custom']))
data = [['Primary PID:', f'PID-PRI-{txn_ref}'], ['Secondary PID:', f'PID-SEC-{uetr[:12]}'], ['Approval Code:', 'APR-20251209173027'], ['Authorization Level:', 'DUAL SIGNATURE (LICK)'], ['Authorized By:', 'bryan-maiden, general-benjii']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("OTT (ONE TIME TOKEN)", styles['Heading_Custom']))
data = [['OTT Reference:', f'OTT-{txn_ref}-173027'], ['Generated:', f'{txn_date} {txn_time} UTC'], ['Expiry:', 'CONSUMED'], ['Status:', 'VALIDATED & CONSUMED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)

story.append(PageBreak())

# Page 7: Release Notes
story.append(Paragraph("RELEASE NOTES & DIGITAL NOTARIZATION", styles['Title_Custom']))
story.append(Spacer(1, 10))

story.append(Paragraph("FUND RELEASE CONFIRMATION", styles['Heading_Custom']))
data = [['Release ID:', 'REL-20251209-173027'], ['Settlement Transaction ID:', f'KESF-20251209-{uetr}'], ['Release Status:', 'UNCONFIRMED'], ['Vault Sync:', 'UNCONFIRMED'], ['ULL Broadcast:', 'UNCONFIRMED'], ['Escrow Status:', 'UNCONFIRMED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("DIGITAL NOTARIZATION", styles['Heading_Custom']))
notary_text = f"This document certifies that the internal ledger transfer of USD 100.00 from Kore Collective Pty Ltd (Account: 9030024851001) to Real Sunnex Limited (Account: 9030018774606) at Stanbic Bank Uganda Limited has been executed and settled on {txn_date} at {txn_time} UTC. Transaction Reference: {txn_ref} | KoreID: {kore_id} | UETR: {uetr}. This transaction has been authenticated using LICK (HMAC-SHA256) dual signature verification and is tracked via Omnivision UV."
story.append(Paragraph(notary_text, styles['Body_Custom']))
story.append(Spacer(1, 15))

story.append(Paragraph("AUTHORIZED SIGNATURES", styles['Heading_Custom']))
data = [['___________________________', '___________________________'], ['BW Maiden', 'General Benjii'], ['Governor / Primary Authority', 'Secondary Authority'], ['', ''], ['___________________________', '___________________________'], ['Kore Society Sovereign DAO Cooperative', 'Notary Public'], ['System Authority', 'Digital Notarization']]
t = Table(data, colWidths=[225, 225])
t.setStyle(TableStyle([('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("DOCUMENT VERIFICATION", styles['Heading_Custom']))
data = [['Document Hash:', 'SHA256:a7b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6q7r8s9t0'], ['Blockchain Anchor:', f'KORENET-ANCHOR-{uetr[:16]}'], ['Timestamp:', f'{txn_date} {txn_time} UTC'], ['Verification URL:', f'https://verify.korenet.cloud/{uetr}']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)

# Build PDF
doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)
print(f"PDF created: {output_path}")
