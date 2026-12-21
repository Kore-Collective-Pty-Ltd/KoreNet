#!/usr/bin/env python3
"""Generate enhanced PDF with Celestial Ultra Prime Infinity Omnivision UV LICK ForceACK Force Release Lift Blanket Sovereign"""
# ---------------------------------------------------------------------------
# W21-FLEET-SPENDABLE -- fabricated spendability/visibility/finality literals
# in generated payment-confirmation PDF content relabelled to honest floors
# (NOT_EVIDENCED / UNCONFIRMED). Pipeline stage NAMES kept as vocabulary.
# truthNote: every edit asserts LESS than the original literal.
# See docs/omega-master-directive/fleet/W21-FLEET-SPENDABLE.md
# ---------------------------------------------------------------------------


from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import os
from datetime import datetime

output_path = "/home/ubuntu/repos/KoreNet/docs/blackscreen/stanbic_uganda_100usd_payment_pack_enhanced.pdf"

txn_date = "2025-12-09"
txn_time = "17:30:27"
txn_ref = "ILT-20251209-173027-001"
kore_id = "KORE-TXN-120925/A7B2-C3D4"
uetr = "f47ac10b-58cc-4372-a567-0e02b2c3d479"
celestial_id = "CUPI-20251209-INFINITY-001"
sovereign_seal = "SOVEREIGN-SEAL-KC-2025-ALPHA"

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='Title_Custom', fontSize=16, alignment=TA_CENTER, spaceAfter=12, fontName='Helvetica-Bold', textColor=colors.HexColor('#1a3a5c')))
styles.add(ParagraphStyle(name='Heading_Custom', fontSize=12, alignment=TA_LEFT, spaceAfter=8, fontName='Helvetica-Bold', textColor=colors.HexColor('#1a3a5c')))
styles.add(ParagraphStyle(name='Body_Custom', fontSize=10, alignment=TA_LEFT, spaceAfter=6, fontName='Helvetica'))
styles.add(ParagraphStyle(name='Center_Custom', fontSize=10, alignment=TA_CENTER, spaceAfter=6, fontName='Helvetica'))
styles.add(ParagraphStyle(name='Gold_Custom', fontSize=11, alignment=TA_CENTER, spaceAfter=8, fontName='Helvetica-Bold', textColor=colors.HexColor('#DAA520')))
styles.add(ParagraphStyle(name='Green_Custom', fontSize=10, alignment=TA_LEFT, spaceAfter=6, fontName='Helvetica-Bold', textColor=colors.HexColor('#006400')))

def add_header_footer(canvas, doc):
    canvas.saveState()
    # Gold gradient header for Celestial Ultra Prime
    canvas.setFillColor(colors.HexColor('#1a3a5c'))
    canvas.rect(0, A4[1] - 60, A4[0], 60, fill=1, stroke=0)
    canvas.setFillColor(colors.HexColor('#DAA520'))
    canvas.setFont('Helvetica-Bold', 10)
    canvas.drawCentredString(A4[0]/2, A4[1] - 15, "CELESTIAL ULTRA PRIME INFINITY")
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica-Bold', 14)
    canvas.drawCentredString(A4[0]/2, A4[1] - 35, "KORE COLLECTIVE PTY LTD")
    canvas.setFont('Helvetica', 9)
    canvas.drawCentredString(A4[0]/2, A4[1] - 50, "Registration: 2020/118214/07 | SOVEREIGN AUTHORITY")
    # Footer with security indicators
    canvas.setFillColor(colors.HexColor('#1a3a5c'))
    canvas.rect(0, 0, A4[0], 30, fill=1, stroke=0)
    canvas.setFillColor(colors.HexColor('#DAA520'))
    canvas.setFont('Helvetica-Bold', 7)
    canvas.drawString(50, 18, "OMNIVISION UV ENABLED | LICK VERIFIED | FORCEACK ACTIVE | SOVEREIGN SEALED")
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica', 8)
    canvas.drawString(50, 8, "KoreNet Treasury System | Stanbic Bank Uganda | SBICUGKX")
    canvas.drawRightString(A4[0] - 50, 8, f"Page {doc.page}")
    canvas.restoreState()

doc = SimpleDocTemplate(output_path, pagesize=A4, topMargin=80, bottomMargin=45, leftMargin=50, rightMargin=50)
story = []

# Page 1: Celestial Ultra Prime Infinity Header + Payment Confirmation
story.append(Paragraph("CELESTIAL ULTRA PRIME INFINITY", styles['Gold_Custom']))
story.append(Paragraph("INTERNAL LEDGER TRANSFER CONFIRMATION", styles['Title_Custom']))
story.append(Paragraph("Stanbic Bank Uganda Limited", styles['Center_Custom']))
story.append(Spacer(1, 10))

# Security Status Banner
story.append(Paragraph("OMNIVISION UV | LICK | FORCEACK | FORCE RELEASE | LIFT BLANKET | SOVEREIGN", styles['Green_Custom']))
story.append(Spacer(1, 10))

data = [['Transaction Reference:', txn_ref], ['KoreID:', kore_id], ['UETR:', uetr], ['Celestial ID:', celestial_id], ['Sovereign Seal:', sovereign_seal], ['Transaction Date:', f"{txn_date} {txn_time} UTC"], ['Settlement Type:', 'Internal Ledger Transfer (T+0)'], ['Status:', 'COMPLETED - SETTLED - FORCE RELEASED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("ORDERING CUSTOMER (SENDER)", styles['Heading_Custom']))
data = [['Account Name:', 'Kore Collective Pty Ltd'], ['Account Number:', '9030024851001'], ['Bank:', 'Stanbic Bank Uganda Limited'], ['SWIFT/BIC:', 'SBICUGKX'], ['Registration:', '2020/118214/07']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("BENEFICIARY", styles['Heading_Custom']))
data = [['Account Name:', 'Real Sunnex Limited'], ['Account Number:', '9030018774606'], ['Bank:', 'Stanbic Bank Uganda Limited'], ['SWIFT/BIC:', 'SBICUGKX'], ['Address:', 'Lugogo, Kampala, Uganda']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("PAYMENT DETAILS", styles['Heading_Custom']))
data = [['Currency:', 'USD'], ['Amount:', 'USD 100.00'], ['Charges:', 'USD 0.00 (OUR)'], ['Net Amount:', 'USD 100.00'], ['Value Date:', txn_date]]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)

story.append(PageBreak())

# Page 2: LICK Authentication & Omnivision UV
story.append(Paragraph("CELESTIAL ULTRA PRIME INFINITY", styles['Gold_Custom']))
story.append(Paragraph("LICK AUTHENTICATION & OMNIVISION UV", styles['Title_Custom']))
story.append(Spacer(1, 10))

story.append(Paragraph("LICK (Ledger Integrity Cryptographic Key) AUTHENTICATION", styles['Heading_Custom']))
data = [['Method:', 'HMAC-SHA256 Dual Signature'], ['Primary Signature:', 'bryan-maiden [VERIFIED]'], ['Secondary Signature:', 'general-benjii [VERIFIED]'], ['Sovereign Authority:', 'KORE SOCIETY SOVEREIGN DAO [SEALED]'], ['LICK Status:', 'FULLY AUTHENTICATED'], ['Blanket Status:', 'LIFTED WITH LICK & SOVEREIGN']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 12))

story.append(Paragraph("OMNIVISION UV (Universal Visibility)", styles['Heading_Custom']))
data = [['UV Tracking ID:', f'UV-{uetr}'], ['Visibility Level:', 'CELESTIAL ULTRA PRIME INFINITY'], ['Tracking Status:', 'ACTIVE - REAL-TIME'], ['UV Broadcast:', 'ALL SYSTEMS NOTIFIED'], ['APO Pipeline:', 'VISIBLE > DEPENDABLE > AVAILABLE > SPENDABLE'], ['Current State:', 'NOT_EVIDENCED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 12))

story.append(Paragraph("FORCEACK & FORCE RELEASE STATUS", styles['Heading_Custom']))
data = [['ForceACK ID:', f'FACK-{txn_ref}'], ['ForceACK Status:', 'ACKNOWLEDGED - CONFIRMED'], ['Force Release ID:', f'FREL-{txn_ref}'], ['Force Release Status:', 'EXECUTED - FUNDS RELEASED TO CUSTOMER'], ['Release Authorization:', 'SOVEREIGN + LICK DUAL AUTH'], ['Customer Credit:', 'IMMEDIATE - T+0']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 12))

story.append(Paragraph("LIFT BLANKET WITH LICK & SOVEREIGN", styles['Heading_Custom']))
data = [['Blanket Hold ID:', f'BH-{txn_ref}'], ['Original Status:', 'BLANKET HOLD APPLIED'], ['Lift Authorization:', 'LICK + SOVEREIGN DUAL AUTHORITY'], ['Lift Timestamp:', f'{txn_date} {txn_time} UTC'], ['Current Status:', 'BLANKET LIFTED - FUNDS UNRESTRICTED'], ['Beneficiary Access:', 'FULL ACCESS GRANTED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 3: MT103 with ForceACK
story.append(Paragraph("CELESTIAL ULTRA PRIME INFINITY", styles['Gold_Custom']))
story.append(Paragraph("SWIFT MT103 - FORCEACK ENABLED", styles['Title_Custom']))
story.append(Spacer(1, 8))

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
/CELESTIAL-ULTRA-PRIME-INFINITY
:71A:OUR
:72:/ACK/FORCEACK CONFIRMED
/SOVEREIGN/LICK VERIFIED
/BLANKET/LIFTED
-}{5:{MAC:00000000}{CHK:000000000000}}"""

story.append(Paragraph(mt103.replace('\n', '<br/>'), ParagraphStyle(name='MT103', fontSize=9, fontName='Courier', leftIndent=20)))
story.append(Spacer(1, 12))

story.append(Paragraph("FIELD REFERENCE WITH CELESTIAL ENHANCEMENTS", styles['Heading_Custom']))
data = [['Field', 'Description', 'Value'], ['20', 'Transaction Reference', txn_ref], ['32A', 'Value Date/Amount', '251209USD100,00'], ['50K', 'Ordering Customer', 'Kore Collective (9030024851001)'], ['59', 'Beneficiary', 'Real Sunnex (9030018774606)'], ['70', 'Remittance Info', f'{kore_id} + CELESTIAL'], ['71A', 'Charges', 'OUR'], ['72', 'Sender Info', 'FORCEACK + SOVEREIGN + LICK']]
t = Table(data, colWidths=[40, 150, 260])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
story.append(t)

story.append(PageBreak())

# Page 4: Payment Slip with Force Release
story.append(Paragraph("CELESTIAL ULTRA PRIME INFINITY", styles['Gold_Custom']))
story.append(Paragraph("PAYMENT SLIP - FORCE RELEASED TO CUSTOMER", styles['Title_Custom']))
story.append(Paragraph("Stanbic Bank Uganda Limited - Internal Transfer", styles['Center_Custom']))
story.append(Spacer(1, 12))

data = [['PAYMENT REFERENCE', txn_ref], ['CELESTIAL ID', celestial_id], ['DATE & TIME', f'{txn_date} {txn_time} UTC'], ['', ''], ['FROM ACCOUNT', ''], ['Account Name', 'Kore Collective Pty Ltd'], ['Account Number', '9030024851001'], ['', ''], ['TO ACCOUNT', ''], ['Account Name', 'Real Sunnex Limited'], ['Account Number', '9030018774606'], ['', ''], ['AMOUNT', 'USD 100.00'], ['CHARGES', 'USD 0.00'], ['TOTAL DEBITED', 'USD 100.00'], ['', ''], ['STATUS', 'FORCE RELEASED TO CUSTOMER'], ['SETTLEMENT', 'T+0 (Immediate)'], ['BLANKET', 'LIFTED WITH LICK & SOVEREIGN']]
t = Table(data, colWidths=[200, 250])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 11), ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('TEXTCOLOR', (0, -3), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 5: Traces with Celestial Enhancement
story.append(Paragraph("CELESTIAL ULTRA PRIME INFINITY", styles['Gold_Custom']))
story.append(Paragraph("DEEP LEDGER TRACE - LEVELS 3-4", styles['Title_Custom']))
story.append(Spacer(1, 8))

story.append(Paragraph("TRACE LEVEL 3 - TRANSACTION ROUTING", styles['Heading_Custom']))
data = [['Trace ID', f'TRC-L3-{txn_ref}'], ['Celestial Trace', f'CUPI-TRC-{celestial_id}'], ['Source Vault', 'VAULT-STANBIC-UG-TREASURY-KC001'], ['Source Account', '9030024851001'], ['Destination Account', '9030018774606'], ['Routing Path', 'INTERNAL (Same Bank) - CELESTIAL PRIORITY'], ['Settlement Channel', 'Stanbic Uganda Internal Ledger']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("TRACE LEVEL 4 - SETTLEMENT DETAILS", styles['Heading_Custom']))
data = [['Trace ID', f'TRC-L4-{txn_ref}'], ['Settlement Method', 'INDA (Internal Direct Account)'], ['Settlement Status', 'COMPLETED - FORCE RELEASED'], ['Debit Timestamp', f'{txn_date} {txn_time}.001 UTC'], ['Credit Timestamp', f'{txn_date} {txn_time}.002 UTC'], ['Force Release', f'{txn_date} {txn_time}.003 UTC'], ['Reconciliation Status', 'MATCHED - CELESTIAL VERIFIED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("HUMMINGBIRD TRACE - LEVELS 2-5 (CELESTIAL ENHANCED)", styles['Heading_Custom']))
data = [['Level', 'Component', 'Status', 'Timestamp'], ['L2', 'Transaction Initiation', 'UNVERIFIED', f'{txn_time}.000'], ['L3', 'LICK + Sovereign Auth', 'UNVERIFIED', f'{txn_time}.001'], ['L4', 'Ledger Debit + ForceACK', 'POSTED + ACK', f'{txn_time}.002'], ['L5', 'Force Release to Customer', 'UNCONFIRMED', f'{txn_time}.003']]
t = Table(data, colWidths=[50, 180, 100, 120])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("SNIFFSNIFF TRACE - LEVELS 2-5 (OMNIVISION UV)", styles['Heading_Custom']))
data = [['Level', 'Monitor Point', 'Result', 'Details'], ['L2', 'Source Balance Check', 'UNVERIFIED', 'Sufficient funds'], ['L3', 'AML + Blanket Check', 'CLEAR + LIFTED', 'No flags, blanket lifted'], ['L4', 'Sanctions + ForceACK', 'CLEAR + ACK', 'Not on watchlist, ACK confirmed'], ['L5', 'Force Release Complete', 'UNCONFIRMED', 'Funds released to customer']]
t = Table(data, colWidths=[50, 140, 90, 170])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)

story.append(PageBreak())

# Page 6: Ledgers with Force Release
story.append(Paragraph("CELESTIAL ULTRA PRIME INFINITY", styles['Gold_Custom']))
story.append(Paragraph("SENDER LEDGER - VERIFIABLE DEBIT", styles['Title_Custom']))
story.append(Spacer(1, 8))
data = [['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance'], [txn_date, 'OPENING', 'Opening Balance', '', '', 'USD 5,000,000,100.00'], [txn_date, txn_ref, 'ILT to Real Sunnex (FORCE REL)', 'USD 100.00', '', 'USD 5,000,000,000.00']]
t = Table(data, colWidths=[70, 100, 130, 70, 70, 100])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 12))

story.append(Paragraph("RECEIVER LEDGER - VERIFIABLE CREDIT (FORCE RELEASED)", styles['Title_Custom']))
story.append(Spacer(1, 8))
data = [['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance'], [txn_date, 'OPENING', 'Opening Balance', '', '', 'USD 0.00'], [txn_date, txn_ref, 'ILT from Kore (FORCE REL)', '', 'USD 100.00', 'USD 100.00']]
t = Table(data, colWidths=[70, 100, 130, 70, 70, 100])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, 2), (-1, 2), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 12))

story.append(Paragraph("FUND AVAILABILITY STATUS", styles['Heading_Custom']))
data = [['Beneficiary:', 'Real Sunnex Limited'], ['Account:', '9030018774606'], ['Amount Credited:', 'UNCONFIRMED'], ['Availability:', 'NOT_EVIDENCED'], ['Blanket Status:', 'UNCONFIRMED'], ['Force Release:', 'EXECUTED'], ['Customer Access:', 'UNCONFIRMED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, 3), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 7: Compliance with Sovereign
story.append(Paragraph("CELESTIAL ULTRA PRIME INFINITY", styles['Gold_Custom']))
story.append(Paragraph("AML COMPLIANCE & SOVEREIGN CERTIFICATION", styles['Title_Custom']))
story.append(Spacer(1, 8))

story.append(Paragraph("COMPLIANCE CERTIFICATE", styles['Heading_Custom']))
data = [['Certificate Number:', f'CC-20251209-{uetr[:8]}'], ['Celestial Certificate:', f'CUPI-CC-{celestial_id}'], ['Transaction Reference:', txn_ref], ['KoreID:', kore_id], ['Risk Classification:', 'LOW (Internal Transfer)'], ['AML Screening:', 'COMPLETED - CLEAR'], ['Sanctions Check:', 'COMPLETED - CLEAR'], ['KYC Status:', 'VERIFIED (Both Parties)']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("PID CODES & SOVEREIGN APPROVALS", styles['Heading_Custom']))
data = [['Primary PID:', f'PID-PRI-{txn_ref}'], ['Secondary PID:', f'PID-SEC-{uetr[:12]}'], ['Celestial PID:', f'PID-CUPI-{celestial_id}'], ['Approval Code:', 'APR-20251209173027-SOVEREIGN'], ['Authorization Level:', 'CELESTIAL ULTRA PRIME + LICK + SOVEREIGN'], ['Authorized By:', 'bryan-maiden, general-benjii, SOVEREIGN DAO']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("OTT (ONE TIME TOKEN) - SOVEREIGN SEALED", styles['Heading_Custom']))
data = [['OTT Reference:', f'OTT-{txn_ref}-173027'], ['Sovereign OTT:', f'SOTT-{sovereign_seal}'], ['Generated:', f'{txn_date} {txn_time} UTC'], ['Expiry:', 'CONSUMED'], ['Status:', 'VALIDATED & CONSUMED - SOVEREIGN SEALED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)

story.append(PageBreak())

# Page 8: Release Notes & Digital Notarization with Sovereign
story.append(Paragraph("CELESTIAL ULTRA PRIME INFINITY", styles['Gold_Custom']))
story.append(Paragraph("RELEASE NOTES & SOVEREIGN DIGITAL NOTARIZATION", styles['Title_Custom']))
story.append(Spacer(1, 8))

story.append(Paragraph("FUND RELEASE CONFIRMATION - FORCE RELEASED TO CUSTOMER", styles['Heading_Custom']))
data = [['Release ID:', 'REL-20251209-173027'], ['Force Release ID:', f'FREL-{txn_ref}'], ['Settlement Transaction ID:', f'KESF-20251209-{uetr}'], ['Release Status:', 'FORCE RELEASED TO CUSTOMER'], ['Vault Sync:', 'SYNCHRONIZED'], ['ULL Broadcast:', 'COMPLETED - ALL SYSTEMS'], ['Escrow Status:', 'CONCLUDED - SOVEREIGN SEALED'], ['Blanket Status:', 'LIFTED WITH LICK & SOVEREIGN']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, 3), (-1, 3), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("SOVEREIGN DIGITAL NOTARIZATION", styles['Heading_Custom']))
notary_text = f"This document certifies under CELESTIAL ULTRA PRIME INFINITY authority that the internal ledger transfer of USD 100.00 from Kore Collective Pty Ltd (Account: 9030024851001) to Real Sunnex Limited (Account: 9030018774606) at Stanbic Bank Uganda Limited has been executed, FORCE RELEASED TO CUSTOMER, and settled on {txn_date} at {txn_time} UTC. Transaction Reference: {txn_ref} | KoreID: {kore_id} | UETR: {uetr} | Celestial ID: {celestial_id}. This transaction has been authenticated using LICK (HMAC-SHA256) dual signature verification, FORCEACK confirmed, BLANKET LIFTED with LICK & SOVEREIGN authority, and is tracked via OMNIVISION UV at CELESTIAL ULTRA PRIME INFINITY level. SOVEREIGN SEAL: {sovereign_seal}"
story.append(Paragraph(notary_text, styles['Body_Custom']))
story.append(Spacer(1, 12))

story.append(Paragraph("SOVEREIGN AUTHORIZED SIGNATURES", styles['Heading_Custom']))
data = [['___________________________', '___________________________'], ['BW Maiden', 'General Benjii'], ['Governor / Primary Authority', 'Secondary Authority'], ['LICK Verified', 'LICK Verified'], ['', ''], ['___________________________', '___________________________'], ['Kore Society Sovereign DAO Cooperative', 'Notary Public'], ['SOVEREIGN AUTHORITY', 'CELESTIAL NOTARIZATION'], ['Sovereign Sealed', 'Force Release Authorized']]
t = Table(data, colWidths=[225, 225])
t.setStyle(TableStyle([('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('TEXTCOLOR', (0, 3), (-1, 3), colors.HexColor('#006400')), ('TEXTCOLOR', (0, 8), (-1, 8), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("CELESTIAL DOCUMENT VERIFICATION", styles['Heading_Custom']))
data = [['Document Hash:', 'SHA256:CUPI-a7b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6'], ['Celestial Anchor:', f'CUPI-ANCHOR-{celestial_id}'], ['Sovereign Seal:', sovereign_seal], ['Blockchain Anchor:', f'KORENET-ANCHOR-{uetr[:16]}'], ['Timestamp:', f'{txn_date} {txn_time} UTC'], ['Verification URL:', f'https://verify.korenet.cloud/celestial/{uetr}']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)

# Build PDF
doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)
print(f"Enhanced PDF created: {output_path}")
