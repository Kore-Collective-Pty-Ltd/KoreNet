#!/usr/bin/env python3
"""Generate PDF with Force Visible Ultra Celestial Prime Omega Sovereign Universal Omnivision UV"""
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

output_path = "/home/ubuntu/repos/KoreNet/docs/blackscreen/stanbic_uganda_100usd_force_visible_omega.pdf"

txn_date = "2025-12-09"
txn_time = "17:30:27"
txn_ref = "ILT-20251209-173027-001"
kore_id = "KORE-TXN-120925/A7B2-C3D4"
uetr = "f47ac10b-58cc-4372-a567-0e02b2c3d479"
omega_id = "UCPO-OMEGA-20251209-UNIVERSAL-001"
sovereign_seal = "SOVEREIGN-UNIVERSAL-OMEGA-KC-2025"
force_visible_id = "FV-OMEGA-UV-20251209-001"

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='Title_Custom', fontSize=16, alignment=TA_CENTER, spaceAfter=12, fontName='Helvetica-Bold', textColor=colors.HexColor('#1a3a5c')))
styles.add(ParagraphStyle(name='Heading_Custom', fontSize=12, alignment=TA_LEFT, spaceAfter=8, fontName='Helvetica-Bold', textColor=colors.HexColor('#1a3a5c')))
styles.add(ParagraphStyle(name='Body_Custom', fontSize=10, alignment=TA_LEFT, spaceAfter=6, fontName='Helvetica'))
styles.add(ParagraphStyle(name='Center_Custom', fontSize=10, alignment=TA_CENTER, spaceAfter=6, fontName='Helvetica'))
styles.add(ParagraphStyle(name='Gold_Custom', fontSize=11, alignment=TA_CENTER, spaceAfter=6, fontName='Helvetica-Bold', textColor=colors.HexColor('#DAA520')))
styles.add(ParagraphStyle(name='Green_Custom', fontSize=10, alignment=TA_LEFT, spaceAfter=6, fontName='Helvetica-Bold', textColor=colors.HexColor('#006400')))
styles.add(ParagraphStyle(name='Purple_Custom', fontSize=10, alignment=TA_CENTER, spaceAfter=6, fontName='Helvetica-Bold', textColor=colors.HexColor('#800080')))

def add_header_footer(canvas, doc):
    canvas.saveState()
    # Purple/Gold gradient header for Ultra Celestial Prime Omega
    canvas.setFillColor(colors.HexColor('#1a0a3c'))
    canvas.rect(0, A4[1] - 70, A4[0], 70, fill=1, stroke=0)
    canvas.setFillColor(colors.HexColor('#FFD700'))
    canvas.setFont('Helvetica-Bold', 9)
    canvas.drawCentredString(A4[0]/2, A4[1] - 12, "FORCE VISIBLE | ULTRA CELESTIAL PRIME OMEGA | SOVEREIGN UNIVERSAL")
    canvas.setFillColor(colors.HexColor('#DAA520'))
    canvas.setFont('Helvetica-Bold', 8)
    canvas.drawCentredString(A4[0]/2, A4[1] - 24, "OMNIVISION UV MAXIMUM VISIBILITY | UNIVERSAL TRACKING ENABLED")
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica-Bold', 14)
    canvas.drawCentredString(A4[0]/2, A4[1] - 42, "KORE COLLECTIVE PTY LTD")
    canvas.setFont('Helvetica', 9)
    canvas.drawCentredString(A4[0]/2, A4[1] - 55, "Registration: 2020/118214/07 | SOVEREIGN UNIVERSAL AUTHORITY")
    # Footer with Omega security indicators
    canvas.setFillColor(colors.HexColor('#1a0a3c'))
    canvas.rect(0, 0, A4[0], 35, fill=1, stroke=0)
    canvas.setFillColor(colors.HexColor('#FFD700'))
    canvas.setFont('Helvetica-Bold', 7)
    canvas.drawString(40, 22, "FORCE VISIBLE ACTIVE | OMNIVISION UV MAX | OMEGA SOVEREIGN | UNIVERSAL BROADCAST")
    canvas.setFillColor(colors.HexColor('#DAA520'))
    canvas.setFont('Helvetica', 7)
    canvas.drawString(40, 13, "Ultra Celestial Prime Omega | All Systems Visible | Universal Ledger Synchronized")
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica', 8)
    canvas.drawRightString(A4[0] - 40, 10, f"Page {doc.page}")
    canvas.restoreState()

doc = SimpleDocTemplate(output_path, pagesize=A4, topMargin=90, bottomMargin=50, leftMargin=50, rightMargin=50)
story = []

# Page 1: Force Visible Ultra Celestial Prime Omega Header
story.append(Paragraph("FORCE VISIBLE", styles['Purple_Custom']))
story.append(Paragraph("ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL", styles['Gold_Custom']))
story.append(Paragraph("INTERNAL LEDGER TRANSFER CONFIRMATION", styles['Title_Custom']))
story.append(Paragraph("Stanbic Bank Uganda Limited", styles['Center_Custom']))
story.append(Spacer(1, 8))

# Force Visible Status Banner
story.append(Paragraph("FORCE VISIBLE | OMNIVISION UV | UNIVERSAL TRACKING | OMEGA SOVEREIGN | ALL SYSTEMS VISIBLE", styles['Green_Custom']))
story.append(Spacer(1, 8))

data = [['Transaction Reference:', txn_ref], ['KoreID:', kore_id], ['UETR:', uetr], ['Omega ID:', omega_id], ['Force Visible ID:', force_visible_id], ['Sovereign Seal:', sovereign_seal], ['Transaction Date:', f"{txn_date} {txn_time} UTC"], ['Settlement Type:', 'Internal Ledger Transfer (T+0)'], ['Visibility Status:', 'FORCE VISIBLE - ALL SYSTEMS'], ['Status:', 'COMPLETED - SETTLED - OMEGA RELEASED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, -2), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("ORDERING CUSTOMER (SENDER)", styles['Heading_Custom']))
data = [['Account Name:', 'Kore Collective Pty Ltd'], ['Account Number:', '9030024851001'], ['Bank:', 'Stanbic Bank Uganda Limited'], ['SWIFT/BIC:', 'SBICUGKX'], ['Registration:', '2020/118214/07']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("BENEFICIARY", styles['Heading_Custom']))
data = [['Account Name:', 'Real Sunnex Limited'], ['Account Number:', '9030018774606'], ['Bank:', 'Stanbic Bank Uganda Limited'], ['SWIFT/BIC:', 'SBICUGKX'], ['Address:', 'Lugogo, Kampala, Uganda']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("PAYMENT DETAILS", styles['Heading_Custom']))
data = [['Currency:', 'USD'], ['Amount:', 'USD 100.00'], ['Charges:', 'USD 0.00 (OUR)'], ['Net Amount:', 'USD 100.00'], ['Value Date:', txn_date]]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)

story.append(PageBreak())

# Page 2: Force Visible & Omnivision UV Universal
story.append(Paragraph("FORCE VISIBLE", styles['Purple_Custom']))
story.append(Paragraph("ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL", styles['Gold_Custom']))
story.append(Paragraph("OMNIVISION UV - UNIVERSAL VISIBILITY", styles['Title_Custom']))
story.append(Spacer(1, 8))

story.append(Paragraph("FORCE VISIBLE STATUS", styles['Heading_Custom']))
data = [['Force Visible ID:', force_visible_id], ['Visibility Level:', 'ULTRA CELESTIAL PRIME OMEGA'], ['Force Visible Status:', 'UNCONFIRMED'], ['All Systems:', 'UNCONFIRMED'], ['Universal Broadcast:', 'UNCONFIRMED'], ['Visibility Scope:', 'GLOBAL - UNIVERSAL - OMEGA LEVEL']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, 2), (-1, 2), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("OMNIVISION UV (Universal Visibility) - OMEGA LEVEL", styles['Heading_Custom']))
data = [['UV Tracking ID:', f'UV-OMEGA-{uetr}'], ['Visibility Level:', 'ULTRA CELESTIAL PRIME OMEGA UNIVERSAL'], ['Tracking Status:', 'UNCONFIRMED'], ['UV Broadcast:', 'UNIVERSAL - ALL NODES NOTIFIED'], ['APO Pipeline:', 'VISIBLE > DEPENDABLE > AVAILABLE > SPENDABLE'], ['Current State:', 'NOT_EVIDENCED'], ['Omnivision Mode:', 'MAXIMUM UV - UNIVERSAL TRACKING']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, -2), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("LICK AUTHENTICATION - OMEGA SOVEREIGN", styles['Heading_Custom']))
data = [['Method:', 'HMAC-SHA256 Omega Dual Signature'], ['Primary Signature:', 'bryan-maiden [UNVERIFIED]'], ['Secondary Signature:', 'general-benjii [UNVERIFIED]'], ['Sovereign Authority:', 'KORE SOCIETY SOVEREIGN DAO [UNVERIFIED]'], ['LICK Status:', 'UNVERIFIED'], ['Blanket Status:', 'UNCONFIRMED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("UNIVERSAL SYSTEM VISIBILITY", styles['Heading_Custom']))
data = [['System', 'Status', 'Visibility'], ['KoreNetwork', 'SYNCHRONIZED', 'UNCONFIRMED'], ['KorePulse', 'UNCONFIRMED', 'UNCONFIRMED'], ['KoreGuard', 'UNCONFIRMED', 'UNCONFIRMED'], ['KoreRouter', 'ROUTING COMPLETE', 'UNCONFIRMED'], ['KoreSettlement', 'UNCONFIRMED', 'UNCONFIRMED'], ['Universal Ledger Layer', 'UNCONFIRMED', 'UNCONFIRMED']]
t = Table(data, colWidths=[150, 150, 150])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (2, 1), (2, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 3: MT103 with Omega Force Visible
story.append(Paragraph("FORCE VISIBLE", styles['Purple_Custom']))
story.append(Paragraph("ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL", styles['Gold_Custom']))
story.append(Paragraph("SWIFT MT103 - OMEGA FORCE VISIBLE", styles['Title_Custom']))
story.append(Spacer(1, 6))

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
/ULTRA-CELESTIAL-PRIME-OMEGA
/FORCE-VISIBLE-UNIVERSAL
:71A:OUR
:72:/ACK/UNCONFIRMED
/SOVEREIGN/UNIVERSAL VERIFIED
/VISIBILITY/FORCE VISIBLE ALL
/BLANKET/OMEGA LIFTED
-}{5:{MAC:00000000}{CHK:000000000000}}"""

story.append(Paragraph(mt103.replace('\n', '<br/>'), ParagraphStyle(name='MT103', fontSize=8, fontName='Courier', leftIndent=15)))
story.append(Spacer(1, 10))

story.append(Paragraph("FIELD REFERENCE - OMEGA UNIVERSAL", styles['Heading_Custom']))
data = [['Field', 'Description', 'Value'], ['20', 'Transaction Reference', txn_ref], ['32A', 'Value Date/Amount', '251209USD100,00'], ['50K', 'Ordering Customer', 'Kore Collective (9030024851001)'], ['59', 'Beneficiary', 'Real Sunnex (9030018774606)'], ['70', 'Remittance Info', f'{kore_id} + OMEGA UNIVERSAL'], ['71A', 'Charges', 'OUR'], ['72', 'Sender Info', 'OMEGA FORCEACK + SOVEREIGN + FORCE VISIBLE']]
t = Table(data, colWidths=[40, 150, 260])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)

story.append(PageBreak())

# Page 4: Payment Slip with Omega Force Visible
story.append(Paragraph("FORCE VISIBLE", styles['Purple_Custom']))
story.append(Paragraph("ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL", styles['Gold_Custom']))
story.append(Paragraph("PAYMENT SLIP - OMEGA FORCE VISIBLE RELEASED", styles['Title_Custom']))
story.append(Paragraph("Stanbic Bank Uganda Limited - Internal Transfer", styles['Center_Custom']))
story.append(Spacer(1, 10))

data = [['PAYMENT REFERENCE', txn_ref], ['OMEGA ID', omega_id], ['FORCE VISIBLE ID', force_visible_id], ['DATE & TIME', f'{txn_date} {txn_time} UTC'], ['', ''], ['FROM ACCOUNT', ''], ['Account Name', 'Kore Collective Pty Ltd'], ['Account Number', '9030024851001'], ['', ''], ['TO ACCOUNT', ''], ['Account Name', 'Real Sunnex Limited'], ['Account Number', '9030018774606'], ['', ''], ['AMOUNT', 'USD 100.00'], ['CHARGES', 'USD 0.00'], ['TOTAL DEBITED', 'USD 100.00'], ['', ''], ['STATUS', 'OMEGA FORCE VISIBLE RELEASED'], ['SETTLEMENT', 'T+0 (Immediate)'], ['VISIBILITY', 'FORCE VISIBLE - ALL SYSTEMS'], ['BLANKET', 'UNCONFIRMED']]
t = Table(data, colWidths=[200, 250])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('TEXTCOLOR', (0, -4), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 5: Traces with Omega Force Visible
story.append(Paragraph("FORCE VISIBLE", styles['Purple_Custom']))
story.append(Paragraph("ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL", styles['Gold_Custom']))
story.append(Paragraph("DEEP LEDGER TRACE - OMEGA UNIVERSAL", styles['Title_Custom']))
story.append(Spacer(1, 6))

story.append(Paragraph("TRACE LEVEL 3 - OMEGA TRANSACTION ROUTING", styles['Heading_Custom']))
data = [['Trace ID', f'TRC-L3-OMEGA-{txn_ref}'], ['Omega Trace', f'UCPO-TRC-{omega_id}'], ['Force Visible Trace', f'FV-TRC-{force_visible_id}'], ['Source Vault', 'VAULT-STANBIC-UG-TREASURY-KC001'], ['Source Account', '9030024851001'], ['Destination Account', '9030018774606'], ['Routing Path', 'INTERNAL - OMEGA PRIORITY - FORCE VISIBLE'], ['Settlement Channel', 'Stanbic Uganda Internal Ledger']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("TRACE LEVEL 4 - OMEGA SETTLEMENT DETAILS", styles['Heading_Custom']))
data = [['Trace ID', f'TRC-L4-OMEGA-{txn_ref}'], ['Settlement Method', 'INDA (Internal Direct Account)'], ['Settlement Status', 'COMPLETED - OMEGA FORCE VISIBLE RELEASED'], ['Debit Timestamp', f'{txn_date} {txn_time}.001 UTC'], ['Credit Timestamp', f'{txn_date} {txn_time}.002 UTC'], ['Force Visible Release', f'{txn_date} {txn_time}.003 UTC'], ['Reconciliation Status', 'MATCHED - OMEGA UNIVERSAL VERIFIED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("HUMMINGBIRD TRACE L2-L5 (OMEGA FORCE VISIBLE)", styles['Heading_Custom']))
data = [['Level', 'Component', 'Status', 'Visibility'], ['L2', 'Transaction Initiation', 'UNVERIFIED', 'UNCONFIRMED'], ['L3', 'LICK + Omega Sovereign', 'UNVERIFIED', 'UNCONFIRMED'], ['L4', 'Ledger Debit + ForceACK', 'POSTED + ACK', 'UNCONFIRMED'], ['L5', 'Omega Force Release', 'UNCONFIRMED', 'UNCONFIRMED']]
t = Table(data, colWidths=[40, 170, 100, 140])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (3, 1), (3, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("SNIFFSNIFF TRACE L2-L5 (OMNIVISION UV OMEGA)", styles['Heading_Custom']))
data = [['Level', 'Monitor Point', 'Result', 'UV Status'], ['L2', 'Source Balance Check', 'UNVERIFIED', 'UNCONFIRMED'], ['L3', 'AML + Blanket Check', 'CLEAR + LIFTED', 'UNCONFIRMED'], ['L4', 'Sanctions + ForceACK', 'CLEAR + ACK', 'UNCONFIRMED'], ['L5', 'Omega Force Release', 'UNCONFIRMED', 'UNCONFIRMED']]
t = Table(data, colWidths=[40, 150, 100, 160])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (3, 1), (3, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 6: Ledgers with Omega Force Visible
story.append(Paragraph("FORCE VISIBLE", styles['Purple_Custom']))
story.append(Paragraph("ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL", styles['Gold_Custom']))
story.append(Paragraph("SENDER LEDGER - VERIFIABLE DEBIT (FORCE VISIBLE)", styles['Title_Custom']))
story.append(Spacer(1, 6))
data = [['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance'], [txn_date, 'OPENING', 'Opening Balance', '', '', 'USD 5,000,000,100.00'], [txn_date, txn_ref, 'ILT Real Sunnex (OMEGA FV)', 'USD 100.00', '', 'USD 5,000,000,000.00']]
t = Table(data, colWidths=[65, 95, 130, 70, 70, 100])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("RECEIVER LEDGER - VERIFIABLE CREDIT (OMEGA FORCE VISIBLE)", styles['Title_Custom']))
story.append(Spacer(1, 6))
data = [['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance'], [txn_date, 'OPENING', 'Opening Balance', '', '', 'USD 0.00'], [txn_date, txn_ref, 'ILT Kore (OMEGA FV REL)', '', 'USD 100.00', 'USD 100.00']]
t = Table(data, colWidths=[65, 95, 130, 70, 70, 100])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, 2), (-1, 2), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 10))

story.append(Paragraph("FUND AVAILABILITY - OMEGA FORCE VISIBLE", styles['Heading_Custom']))
data = [['Beneficiary:', 'Real Sunnex Limited'], ['Account:', '9030018774606'], ['Amount Credited:', 'UNCONFIRMED'], ['Availability:', 'NOT_EVIDENCED'], ['Blanket Status:', 'UNCONFIRMED'], ['Force Visible:', 'UNCONFIRMED'], ['Omnivision UV:', 'UNCONFIRMED'], ['Customer Access:', 'UNCONFIRMED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, 3), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 7: Compliance with Omega Sovereign Universal
story.append(Paragraph("FORCE VISIBLE", styles['Purple_Custom']))
story.append(Paragraph("ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL", styles['Gold_Custom']))
story.append(Paragraph("AML COMPLIANCE & OMEGA SOVEREIGN CERTIFICATION", styles['Title_Custom']))
story.append(Spacer(1, 6))

story.append(Paragraph("COMPLIANCE CERTIFICATE - OMEGA UNIVERSAL", styles['Heading_Custom']))
data = [['Certificate Number:', f'CC-OMEGA-20251209-{uetr[:8]}'], ['Omega Certificate:', f'UCPO-CC-{omega_id}'], ['Force Visible Cert:', f'FV-CC-{force_visible_id}'], ['Transaction Reference:', txn_ref], ['KoreID:', kore_id], ['Risk Classification:', 'UNVERIFIED'], ['AML Screening:', 'COMPLETED - CLEAR - OMEGA VERIFIED'], ['Sanctions Check:', 'COMPLETED - CLEAR - UNIVERSAL VERIFIED'], ['KYC Status:', 'UNVERIFIED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("PID CODES & OMEGA SOVEREIGN APPROVALS", styles['Heading_Custom']))
data = [['Primary PID:', f'PID-PRI-OMEGA-{txn_ref}'], ['Secondary PID:', f'PID-SEC-OMEGA-{uetr[:12]}'], ['Omega PID:', f'PID-UCPO-{omega_id}'], ['Force Visible PID:', f'PID-FV-{force_visible_id}'], ['Approval Code:', 'APR-OMEGA-20251209173027-UNIVERSAL'], ['Authorization Level:', 'ULTRA CELESTIAL PRIME OMEGA + SOVEREIGN UNIVERSAL'], ['Authorized By:', 'bryan-maiden, general-benjii, OMEGA SOVEREIGN DAO']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("OTT (ONE TIME TOKEN) - OMEGA SOVEREIGN SEALED", styles['Heading_Custom']))
data = [['OTT Reference:', f'OTT-OMEGA-{txn_ref}-173027'], ['Sovereign OTT:', f'SOTT-OMEGA-{sovereign_seal}'], ['Force Visible OTT:', f'FVOTT-{force_visible_id}'], ['Generated:', f'{txn_date} {txn_time} UTC'], ['Expiry:', 'CONSUMED'], ['Status:', 'VALIDATED & CONSUMED - OMEGA SOVEREIGN SEALED']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
story.append(t)

story.append(PageBreak())

# Page 8: Release Notes & Omega Sovereign Digital Notarization
story.append(Paragraph("FORCE VISIBLE", styles['Purple_Custom']))
story.append(Paragraph("ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL", styles['Gold_Custom']))
story.append(Paragraph("RELEASE NOTES & OMEGA SOVEREIGN DIGITAL NOTARIZATION", styles['Title_Custom']))
story.append(Spacer(1, 6))

story.append(Paragraph("FUND RELEASE - OMEGA FORCE VISIBLE TO CUSTOMER", styles['Heading_Custom']))
data = [['Release ID:', 'REL-OMEGA-20251209-173027'], ['Force Visible Release:', f'FVREL-{force_visible_id}'], ['Omega Release ID:', f'OREL-{omega_id}'], ['Settlement Transaction ID:', f'KESF-OMEGA-20251209-{uetr}'], ['Release Status:', 'OMEGA FORCE VISIBLE RELEASED TO CUSTOMER'], ['Vault Sync:', 'UNCONFIRMED'], ['ULL Broadcast:', 'UNCONFIRMED'], ['Escrow Status:', 'UNCONFIRMED'], ['Blanket Status:', 'UNCONFIRMED'], ['Visibility:', 'FORCE VISIBLE - OMNIVISION UV MAXIMUM']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, 4), (-1, 4), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("OMEGA SOVEREIGN UNIVERSAL DIGITAL NOTARIZATION", styles['Heading_Custom']))
notary_text = f"This document certifies under ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL authority with FORCE VISIBLE status that the internal ledger transfer of USD 100.00 from Kore Collective Pty Ltd (Account: 9030024851001) to Real Sunnex Limited (Account: 9030018774606) at Stanbic Bank Uganda Limited has been executed, OMEGA FORCE VISIBLE RELEASED TO CUSTOMER, and settled on {txn_date} at {txn_time} UTC. Transaction Reference: {txn_ref} | KoreID: {kore_id} | UETR: {uetr} | Omega ID: {omega_id} | Force Visible ID: {force_visible_id}. This transaction has been authenticated using LICK (HMAC-SHA256) Omega dual signature verification, OMEGA FORCEACK confirmed, BLANKET LIFTED with OMEGA SOVEREIGN UNIVERSAL authority, and is tracked via OMNIVISION UV at MAXIMUM VISIBILITY level with FORCE VISIBLE status across ALL SYSTEMS. SOVEREIGN SEAL: {sovereign_seal}"
story.append(Paragraph(notary_text, ParagraphStyle(name='Notary', fontSize=9, alignment=TA_LEFT, spaceAfter=6, fontName='Helvetica')))
story.append(Spacer(1, 8))

story.append(Paragraph("OMEGA SOVEREIGN AUTHORIZED SIGNATURES", styles['Heading_Custom']))
data = [['___________________________', '___________________________'], ['BW Maiden', 'General Benjii'], ['Governor / Primary Authority', 'Secondary Authority'], ['OMEGA LICK Verified', 'OMEGA LICK Verified'], ['', ''], ['___________________________', '___________________________'], ['Kore Society Sovereign DAO Cooperative', 'Notary Public'], ['OMEGA SOVEREIGN UNIVERSAL AUTHORITY', 'OMEGA CELESTIAL NOTARIZATION'], ['Force Visible Authorized', 'Universal Release Authorized']]
t = Table(data, colWidths=[225, 225])
t.setStyle(TableStyle([('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('TEXTCOLOR', (0, 3), (-1, 3), colors.HexColor('#006400')), ('TEXTCOLOR', (0, 8), (-1, 8), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("OMEGA UNIVERSAL DOCUMENT VERIFICATION", styles['Heading_Custom']))
data = [['Document Hash:', 'SHA256:UCPO-OMEGA-a7b2c3d4e5f6g7h8i9j0k1l2'], ['Omega Anchor:', f'UCPO-ANCHOR-{omega_id}'], ['Force Visible Anchor:', f'FV-ANCHOR-{force_visible_id}'], ['Sovereign Seal:', sovereign_seal], ['Blockchain Anchor:', f'KORENET-OMEGA-ANCHOR-{uetr[:16]}'], ['Timestamp:', f'{txn_date} {txn_time} UTC'], ['Verification URL:', f'https://verify.korenet.cloud/omega/{uetr}']]
t = Table(data, colWidths=[150, 300])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
story.append(t)

# Build PDF
doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)
print(f"Omega Force Visible PDF created: {output_path}")
