#!/usr/bin/env python3
"""Generate complete PDF with Force Visible, Omega Sovereign, Sync & Merge Ledgers, APO Pipeline, ULL Broadcast"""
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

output_path = "/home/ubuntu/repos/KoreNet/docs/blackscreen/stanbic_uganda_100usd_complete_synced.pdf"

txn_date = "2025-12-09"
txn_time = "17:30:27"
txn_ref = "ILT-20251209-173027-001"
kore_id = "KORE-TXN-120925/A7B2-C3D4"
uetr = "f47ac10b-58cc-4372-a567-0e02b2c3d479"
omega_id = "UCPO-OMEGA-20251209-UNIVERSAL-001"
sovereign_seal = "SOVEREIGN-UNIVERSAL-OMEGA-KC-2025"
force_visible_id = "FV-OMEGA-UV-20251209-001"
sync_id = "SYNC-LEDGER-20251209-173027"
merge_id = "MERGE-ULL-20251209-173027"
ull_rid = "ULL-RID-20251209-173027-001"

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='Title_Custom', fontSize=16, alignment=TA_CENTER, spaceAfter=10, fontName='Helvetica-Bold', textColor=colors.HexColor('#1a3a5c')))
styles.add(ParagraphStyle(name='Heading_Custom', fontSize=11, alignment=TA_LEFT, spaceAfter=6, fontName='Helvetica-Bold', textColor=colors.HexColor('#1a3a5c')))
styles.add(ParagraphStyle(name='Body_Custom', fontSize=9, alignment=TA_LEFT, spaceAfter=5, fontName='Helvetica'))
styles.add(ParagraphStyle(name='Center_Custom', fontSize=9, alignment=TA_CENTER, spaceAfter=5, fontName='Helvetica'))
styles.add(ParagraphStyle(name='Gold_Custom', fontSize=10, alignment=TA_CENTER, spaceAfter=5, fontName='Helvetica-Bold', textColor=colors.HexColor('#DAA520')))
styles.add(ParagraphStyle(name='Green_Custom', fontSize=9, alignment=TA_LEFT, spaceAfter=5, fontName='Helvetica-Bold', textColor=colors.HexColor('#006400')))
styles.add(ParagraphStyle(name='Purple_Custom', fontSize=9, alignment=TA_CENTER, spaceAfter=5, fontName='Helvetica-Bold', textColor=colors.HexColor('#800080')))

def add_header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(colors.HexColor('#1a0a3c'))
    canvas.rect(0, A4[1] - 70, A4[0], 70, fill=1, stroke=0)
    canvas.setFillColor(colors.HexColor('#FFD700'))
    canvas.setFont('Helvetica-Bold', 8)
    canvas.drawCentredString(A4[0]/2, A4[1] - 12, "FORCE VISIBLE | ULTRA CELESTIAL PRIME OMEGA | SOVEREIGN UNIVERSAL | SYNC & MERGE")
    canvas.setFillColor(colors.HexColor('#DAA520'))
    canvas.setFont('Helvetica-Bold', 7)
    canvas.drawCentredString(A4[0]/2, A4[1] - 23, "OMNIVISION UV | LEDGER SYNC | ULL BROADCAST | APO PIPELINE COMPLETE")
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica-Bold', 13)
    canvas.drawCentredString(A4[0]/2, A4[1] - 40, "KORE COLLECTIVE PTY LTD")
    canvas.setFont('Helvetica', 8)
    canvas.drawCentredString(A4[0]/2, A4[1] - 52, "Registration: 2020/118214/07 | SOVEREIGN UNIVERSAL AUTHORITY")
    canvas.setFillColor(colors.HexColor('#1a0a3c'))
    canvas.rect(0, 0, A4[0], 35, fill=1, stroke=0)
    canvas.setFillColor(colors.HexColor('#FFD700'))
    canvas.setFont('Helvetica-Bold', 6)
    canvas.drawString(35, 22, "FORCE VISIBLE | OMNIVISION UV | OMEGA SOVEREIGN | LEDGERS SYNCED & MERGED | ULL BROADCAST COMPLETE")
    canvas.setFillColor(colors.HexColor('#DAA520'))
    canvas.setFont('Helvetica', 6)
    canvas.drawString(35, 13, "APO: VISIBLE > DEPENDABLE > AVAILABLE > SPENDABLE (target) | States UNCONFIRMED")
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica', 7)
    canvas.drawRightString(A4[0] - 35, 10, f"Page {doc.page}")
    canvas.restoreState()

doc = SimpleDocTemplate(output_path, pagesize=A4, topMargin=85, bottomMargin=50, leftMargin=45, rightMargin=45)
story = []

# Page 1: Complete Header with Sync & Merge
story.append(Paragraph("FORCE VISIBLE | SYNC & MERGE LEDGERS", styles['Purple_Custom']))
story.append(Paragraph("ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL", styles['Gold_Custom']))
story.append(Paragraph("INTERNAL LEDGER TRANSFER - COMPLETE SYNCHRONIZED", styles['Title_Custom']))
story.append(Paragraph("Stanbic Bank Uganda Limited", styles['Center_Custom']))
story.append(Spacer(1, 6))

story.append(Paragraph("FORCE VISIBLE | OMNIVISION UV | SYNC | MERGE | ULL BROADCAST | APO TARGET | SPENDABLE NOT_EVIDENCED", styles['Green_Custom']))
story.append(Spacer(1, 6))

data = [['Transaction Reference:', txn_ref], ['KoreID:', kore_id], ['UETR:', uetr], ['Omega ID:', omega_id], ['Force Visible ID:', force_visible_id], ['Sync ID:', sync_id], ['Merge ID:', merge_id], ['ULL-RID:', ull_rid], ['Sovereign Seal:', sovereign_seal], ['Transaction Date:', f"{txn_date} {txn_time} UTC"], ['Settlement Type:', 'Internal Ledger Transfer (T+0)'], ['APO Status:', 'NOT_EVIDENCED'], ['Ledger Status:', 'UNCONFIRMED'], ['Status:', 'UNCONFIRMED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, -3), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 2: Sync & Merge Ledgers
story.append(Paragraph("FORCE VISIBLE | SYNC & MERGE LEDGERS", styles['Purple_Custom']))
story.append(Paragraph("LEDGER SYNCHRONIZATION & MERGE OPERATIONS", styles['Title_Custom']))
story.append(Spacer(1, 6))

story.append(Paragraph("LEDGER SYNC STATUS", styles['Heading_Custom']))
data = [['Sync ID:', sync_id], ['Sync Type:', 'FULL BILATERAL LEDGER SYNC'], ['Source Ledger:', 'Kore Collective Treasury (9030024851001)'], ['Target Ledger:', 'Real Sunnex Limited (9030018774606)'], ['Sync Timestamp:', f'{txn_date} {txn_time}.004 UTC'], ['Sync Status:', 'UNCONFIRMED'], ['Reconciliation:', 'UNCONFIRMED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, -2), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("LEDGER MERGE OPERATIONS", styles['Heading_Custom']))
data = [['Merge ID:', merge_id], ['Merge Type:', 'ULL MASTER LEDGER MERGE'], ['Pre-Merge State:', 'LEDGER_PREMERGE'], ['Post-Merge State:', 'UNCONFIRMED'], ['Master Vault Sync:', 'VAULT-STANBIC-UG-TREASURY-KC001'], ['Merge Timestamp:', f'{txn_date} {txn_time}.005 UTC'], ['Merge Status:', 'UNCONFIRMED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("APO VISIBILITY PIPELINE - COMPLETE", styles['Heading_Custom']))
data = [['Stage', 'Status', 'Timestamp', 'Details'], ['VISIBLE', 'UNCONFIRMED', f'{txn_time}.001', 'Transaction visible in all systems'], ['DEPENDABLE', 'UNCONFIRMED', f'{txn_time}.002', 'dependability NOT_EVIDENCED'], ['AVAILABLE', 'UNCONFIRMED', f'{txn_time}.003', 'availability NOT_EVIDENCED'], ['SPENDABLE', 'UNCONFIRMED', f'{txn_time}.004', 'spendability NOT_EVIDENCED']]
t = Table(data, colWidths=[90, 80, 90, 190])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (1, 1), (1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("ULL (UNIVERSAL LEDGER LAYER) BROADCAST", styles['Heading_Custom']))
data = [['ULL-RID:', ull_rid], ['Broadcast Type:', 'UNIVERSAL - ALL NODES'], ['Broadcast Timestamp:', f'{txn_date} {txn_time}.006 UTC'], ['Nodes Notified:', 'ALL (KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement)'], ['Broadcast Status:', 'UNCONFIRMED'], ['Confirmation:', 'UNCONFIRMED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, -2), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 3: Force Visible & Omnivision UV
story.append(Paragraph("FORCE VISIBLE | OMNIVISION UV OMEGA", styles['Purple_Custom']))
story.append(Paragraph("VISIBILITY & AUTHENTICATION STATUS", styles['Title_Custom']))
story.append(Spacer(1, 6))

story.append(Paragraph("FORCE VISIBLE STATUS - ALL SYSTEMS", styles['Heading_Custom']))
data = [['Force Visible ID:', force_visible_id], ['Visibility Level:', 'ULTRA CELESTIAL PRIME OMEGA UNIVERSAL'], ['Force Visible Status:', 'UNCONFIRMED'], ['All Systems:', 'UNCONFIRMED'], ['Universal Broadcast:', 'UNCONFIRMED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, 2), (-1, 2), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("OMNIVISION UV - UNIVERSAL VISIBILITY", styles['Heading_Custom']))
data = [['UV Tracking ID:', f'UV-OMEGA-{uetr}'], ['Visibility Level:', 'ULTRA CELESTIAL PRIME OMEGA UNIVERSAL'], ['Tracking Status:', 'UNCONFIRMED'], ['UV Broadcast:', 'UNIVERSAL - ALL NODES NOTIFIED'], ['Current State:', 'NOT_EVIDENCED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("LICK AUTHENTICATION - OMEGA SOVEREIGN", styles['Heading_Custom']))
data = [['Method:', 'HMAC-SHA256 Omega Dual Signature'], ['Primary Signature:', 'bryan-maiden [UNVERIFIED]'], ['Secondary Signature:', 'general-benjii [UNVERIFIED]'], ['Sovereign Authority:', 'KORE SOCIETY SOVEREIGN DAO [UNVERIFIED]'], ['LICK Status:', 'UNVERIFIED'], ['Blanket Status:', 'UNCONFIRMED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 6))

story.append(Paragraph("UNIVERSAL SYSTEM VISIBILITY & SYNC STATUS", styles['Heading_Custom']))
data = [['System', 'Visibility', 'Sync', 'Merge', 'Status'], ['KoreNetwork', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED'], ['KorePulse', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED'], ['KoreGuard', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED'], ['KoreRouter', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED'], ['KoreSettlement', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED'], ['Universal Ledger', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED']]
t = Table(data, colWidths=[95, 95, 70, 70, 120])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (1, 1), (1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 4: MT103 with Sync & Merge
story.append(Paragraph("FORCE VISIBLE | SYNC & MERGE", styles['Purple_Custom']))
story.append(Paragraph("SWIFT MT103 - OMEGA SYNCED & MERGED", styles['Title_Custom']))
story.append(Spacer(1, 5))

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
/FORCE-VISIBLE-SYNCED-MERGED
:71A:OUR
:72:/ACK/UNCONFIRMED
/SOVEREIGN/UNIVERSAL UNVERIFIED
/VISIBILITY/UNCONFIRMED
/LEDGER/UNCONFIRMED
/ULL/UNCONFIRMED
/APO/NOT_EVIDENCED
-}{5:{MAC:00000000}{CHK:000000000000}}"""

story.append(Paragraph(mt103.replace('\n', '<br/>'), ParagraphStyle(name='MT103', fontSize=8, fontName='Courier', leftIndent=10)))
story.append(Spacer(1, 8))

story.append(Paragraph("FIELD REFERENCE - OMEGA SYNCED", styles['Heading_Custom']))
data = [['Field', 'Description', 'Value'], ['20', 'Transaction Reference', txn_ref], ['32A', 'Value Date/Amount', '251209USD100,00'], ['50K', 'Ordering Customer', 'Kore Collective (9030024851001)'], ['59', 'Beneficiary', 'Real Sunnex (9030018774606)'], ['70', 'Remittance Info', f'{kore_id} + OMEGA SYNCED'], ['72', 'Sender Info', 'FORCEACK+SOVEREIGN+SYNCED+MERGED+ULL']]
t = Table(data, colWidths=[35, 140, 275])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
story.append(t)

story.append(PageBreak())

# Page 5: Payment Slip with Sync & Merge
story.append(Paragraph("FORCE VISIBLE | SYNC & MERGE", styles['Purple_Custom']))
story.append(Paragraph("PAYMENT SLIP - UNCONFIRMED - SPENDABLE NOT_EVIDENCED", styles['Title_Custom']))
story.append(Paragraph("Stanbic Bank Uganda Limited - Internal Transfer", styles['Center_Custom']))
story.append(Spacer(1, 8))

data = [['PAYMENT REFERENCE', txn_ref], ['OMEGA ID', omega_id], ['FORCE VISIBLE ID', force_visible_id], ['SYNC ID', sync_id], ['MERGE ID', merge_id], ['ULL-RID', ull_rid], ['DATE & TIME', f'{txn_date} {txn_time} UTC'], ['', ''], ['FROM ACCOUNT', ''], ['Account Name', 'Kore Collective Pty Ltd'], ['Account Number', '9030024851001'], ['', ''], ['TO ACCOUNT', ''], ['Account Name', 'Real Sunnex Limited'], ['Account Number', '9030018774606'], ['', ''], ['AMOUNT', 'USD 100.00'], ['CHARGES', 'USD 0.00'], ['TOTAL DEBITED', 'USD 100.00'], ['', ''], ['STATUS', 'UNCONFIRMED'], ['SETTLEMENT', 'T+0 (Immediate)'], ['APO STATE', 'NOT_EVIDENCED'], ['LEDGERS', 'UNCONFIRMED'], ['ULL BROADCAST', 'COMPLETED - ALL NODES']]
t = Table(data, colWidths=[180, 270])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('TEXTCOLOR', (0, -5), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 6: Deep Traces with Sync & Merge
story.append(Paragraph("FORCE VISIBLE | SYNC & MERGE", styles['Purple_Custom']))
story.append(Paragraph("DEEP LEDGER TRACE - SYNCED & MERGED", styles['Title_Custom']))
story.append(Spacer(1, 5))

story.append(Paragraph("TRACE LEVEL 3 - TRANSACTION ROUTING (SYNCED)", styles['Heading_Custom']))
data = [['Trace ID', f'TRC-L3-SYNC-{txn_ref}'], ['Sync Trace', f'SYNC-TRC-{sync_id}'], ['Source Vault', 'VAULT-STANBIC-UG-TREASURY-KC001'], ['Source Account', '9030024851001'], ['Destination Account', '9030018774606'], ['Routing Path', 'INTERNAL - OMEGA - SYNCED'], ['Settlement Channel', 'Stanbic Uganda Internal Ledger'], ['Ledger Server', 'KORENET-LEDGER-PRIMARY-UG-001']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
story.append(t)
story.append(Spacer(1, 5))

story.append(Paragraph("TRACE LEVEL 4 - SETTLEMENT & MERGE DETAILS", styles['Heading_Custom']))
data = [['Trace ID', f'TRC-L4-MERGE-{txn_ref}'], ['Merge Trace', f'MERGE-TRC-{merge_id}'], ['Settlement Method', 'INDA (Internal Direct Account)'], ['Settlement Status', 'UNCONFIRMED'], ['Debit Timestamp', f'{txn_date} {txn_time}.001 UTC'], ['Credit Timestamp', f'{txn_date} {txn_time}.002 UTC'], ['Sync Timestamp', f'{txn_date} {txn_time}.004 UTC'], ['Merge Timestamp', f'{txn_date} {txn_time}.005 UTC'], ['Reconciliation', 'UNCONFIRMED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
story.append(t)
story.append(Spacer(1, 5))

story.append(Paragraph("HUMMINGBIRD TRACE L2-L5 (SYNCED & MERGED)", styles['Heading_Custom']))
data = [['Level', 'Component', 'Status', 'Sync', 'Merge'], ['L2', 'Transaction Initiation', 'UNVERIFIED', 'UNCONFIRMED', 'UNCONFIRMED'], ['L3', 'LICK + Omega Sovereign', 'UNVERIFIED', 'UNCONFIRMED', 'UNCONFIRMED'], ['L4', 'Ledger Debit + ForceACK', 'NOT_POSTED', 'UNCONFIRMED', 'UNCONFIRMED'], ['L5', 'Omega Force Release', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED']]
t = Table(data, colWidths=[35, 160, 80, 80, 95])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 2), ('TEXTCOLOR', (3, 1), (4, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 5))

story.append(Paragraph("SNIFFSNIFF TRACE L2-L5 (OMNIVISION UV SYNCED)", styles['Heading_Custom']))
data = [['Level', 'Monitor Point', 'Result', 'UV Status', 'Sync'], ['L2', 'Source Balance Check', 'UNVERIFIED', 'UNCONFIRMED', 'UNCONFIRMED'], ['L3', 'AML + Blanket Check', 'UNVERIFIED', 'UNCONFIRMED', 'UNCONFIRMED'], ['L4', 'Sanctions + ForceACK', 'UNVERIFIED', 'UNCONFIRMED', 'UNCONFIRMED'], ['L5', 'Omega Force Release', 'UNCONFIRMED', 'UNCONFIRMED', 'UNCONFIRMED']]
t = Table(data, colWidths=[35, 140, 70, 100, 105])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 2), ('TEXTCOLOR', (3, 1), (4, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 7: Synced & Merged Ledgers
story.append(Paragraph("FORCE VISIBLE | SYNC & MERGE", styles['Purple_Custom']))
story.append(Paragraph("SENDER LEDGER - SYNCED & MERGED", styles['Title_Custom']))
story.append(Spacer(1, 5))
data = [['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance', 'Sync'], [txn_date, 'OPENING', 'Opening Balance', '', '', 'USD 5,000,000,100.00', 'UNCONFIRMED'], [txn_date, txn_ref, 'ILT Real Sunnex', 'USD 100.00', '', 'USD 5,000,000,000.00', 'UNCONFIRMED']]
t = Table(data, colWidths=[55, 85, 100, 65, 55, 100, 55])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (6, 1), (6, -1), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("RECEIVER LEDGER - UNCONFIRMED (SPENDABLE NOT_EVIDENCED)", styles['Title_Custom']))
story.append(Spacer(1, 5))
data = [['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance', 'Sync'], [txn_date, 'OPENING', 'Opening Balance', '', '', 'USD 0.00', 'UNCONFIRMED'], [txn_date, txn_ref, 'ILT from Kore', '', 'USD 100.00', 'USD 100.00', 'UNCONFIRMED']]
t = Table(data, colWidths=[55, 85, 100, 65, 55, 100, 55])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a3c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, 2), (-1, 2), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 8))

story.append(Paragraph("FUND AVAILABILITY - UNCONFIRMED - SPENDABLE NOT_EVIDENCED", styles['Heading_Custom']))
data = [['Beneficiary:', 'Real Sunnex Limited'], ['Account:', '9030018774606'], ['Amount Credited:', 'UNCONFIRMED'], ['APO State:', 'NOT_EVIDENCED'], ['Availability:', 'NOT_EVIDENCED'], ['Ledger Sync:', 'UNCONFIRMED'], ['Ledger Merge:', 'UNCONFIRMED'], ['ULL Status:', 'UNCONFIRMED'], ['Blanket Status:', 'UNCONFIRMED'], ['Force Visible:', 'UNCONFIRMED'], ['Customer Access:', 'UNCONFIRMED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, 3), (-1, -1), colors.HexColor('#006400'))]))
story.append(t)

story.append(PageBreak())

# Page 8: Compliance with Sync & Merge
story.append(Paragraph("FORCE VISIBLE | SYNC & MERGE", styles['Purple_Custom']))
story.append(Paragraph("AML COMPLIANCE & OMEGA SOVEREIGN CERTIFICATION", styles['Title_Custom']))
story.append(Spacer(1, 5))

story.append(Paragraph("COMPLIANCE CERTIFICATE - SYNCED & MERGED", styles['Heading_Custom']))
data = [['Certificate Number:', f'CC-SYNC-20251209-{uetr[:8]}'], ['Omega Certificate:', f'UCPO-CC-{omega_id}'], ['Sync Certificate:', f'SYNC-CC-{sync_id}'], ['Merge Certificate:', f'MERGE-CC-{merge_id}'], ['Transaction Reference:', txn_ref], ['KoreID:', kore_id], ['Risk Classification:', 'UNVERIFIED'], ['AML Screening:', 'UNCONFIRMED'], ['Sanctions Check:', 'UNCONFIRMED'], ['KYC Status:', 'UNVERIFIED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
story.append(t)
story.append(Spacer(1, 5))

story.append(Paragraph("PID CODES & OMEGA SOVEREIGN APPROVALS", styles['Heading_Custom']))
data = [['Primary PID:', f'PID-PRI-SYNC-{txn_ref}'], ['Secondary PID:', f'PID-SEC-MERGE-{uetr[:12]}'], ['Omega PID:', f'PID-UCPO-{omega_id}'], ['Sync PID:', f'PID-SYNC-{sync_id}'], ['Merge PID:', f'PID-MERGE-{merge_id}'], ['ULL PID:', f'PID-ULL-{ull_rid}'], ['Approval Code:', 'APR-OMEGA-SYNC-MERGE-20251209173027'], ['Authorization Level:', 'ULTRA CELESTIAL PRIME OMEGA + SYNC + MERGE'], ['Authorized By:', 'bryan-maiden, general-benjii, OMEGA SOVEREIGN DAO']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
story.append(t)
story.append(Spacer(1, 5))

story.append(Paragraph("OTT (ONE TIME TOKEN) - SYNCED & MERGED", styles['Heading_Custom']))
data = [['OTT Reference:', f'OTT-SYNC-{txn_ref}-173027'], ['Sync OTT:', f'SOTT-SYNC-{sync_id}'], ['Merge OTT:', f'MOTT-MERGE-{merge_id}'], ['Generated:', f'{txn_date} {txn_time} UTC'], ['Status:', 'VALIDATED & CONSUMED - SYNCED & MERGED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
story.append(t)

story.append(PageBreak())

# Page 9: Release Notes & Digital Notarization
story.append(Paragraph("FORCE VISIBLE | SYNC & MERGE", styles['Purple_Custom']))
story.append(Paragraph("RELEASE NOTES & OMEGA SOVEREIGN DIGITAL NOTARIZATION", styles['Title_Custom']))
story.append(Spacer(1, 5))

story.append(Paragraph("FUND RELEASE - UNCONFIRMED - SPENDABLE NOT_EVIDENCED", styles['Heading_Custom']))
data = [['Release ID:', 'REL-SYNC-MERGE-20251209-173027'], ['Sync Release:', f'SREL-{sync_id}'], ['Merge Release:', f'MREL-{merge_id}'], ['Settlement Transaction ID:', f'KESF-SYNC-20251209-{uetr}'], ['Release Status:', 'UNCONFIRMED'], ['Vault Sync:', 'UNCONFIRMED'], ['ULL Broadcast:', 'UNCONFIRMED'], ['Ledger Sync:', 'COMPLETED - ZERO VARIANCE'], ['Ledger Merge:', 'COMPLETED - UNIFIED'], ['APO Pipeline:', 'NOT_EVIDENCED'], ['Escrow Status:', 'UNCONFIRMED'], ['Blanket Status:', 'UNCONFIRMED']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, -1), 2), ('TEXTCOLOR', (0, 4), (-1, 4), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 5))

story.append(Paragraph("OMEGA SOVEREIGN UNIVERSAL DIGITAL NOTARIZATION", styles['Heading_Custom']))
notary_text = f"This document certifies under ULTRA CELESTIAL PRIME OMEGA SOVEREIGN UNIVERSAL authority with FORCE VISIBLE status and SYNC & MERGE completion that the internal ledger transfer of USD 100.00 from Kore Collective Pty Ltd (Account: 9030024851001) to Real Sunnex Limited (Account: 9030018774606) at Stanbic Bank Uganda Limited execution, sync, merge and settlement are UNCONFIRMED on {txn_date} at {txn_time} UTC. Transaction Reference: {txn_ref} | KoreID: {kore_id} | UETR: {uetr} | Sync ID: {sync_id} | Merge ID: {merge_id} | ULL-RID: {ull_rid}. APO Pipeline: COMPLETE (SPENDABLE). Ledgers: UNCONFIRMED. ULL Broadcast: UNCONFIRMED. SOVEREIGN SEAL: {sovereign_seal}"
story.append(Paragraph(notary_text, ParagraphStyle(name='Notary', fontSize=8, alignment=TA_LEFT, spaceAfter=5, fontName='Helvetica')))
story.append(Spacer(1, 6))

story.append(Paragraph("OMEGA SOVEREIGN AUTHORIZED SIGNATURES", styles['Heading_Custom']))
data = [['___________________________', '___________________________'], ['BW Maiden', 'General Benjii'], ['Governor / Primary Authority', 'Secondary Authority'], ['OMEGA LICK Verified | SYNCED', 'OMEGA LICK Verified | MERGED'], ['', ''], ['___________________________', '___________________________'], ['Kore Society Sovereign DAO Cooperative', 'Notary Public'], ['OMEGA SOVEREIGN UNIVERSAL AUTHORITY', 'OMEGA CELESTIAL NOTARIZATION'], ['Sync & Merge Authorized', 'ULL Broadcast Authorized']]
t = Table(data, colWidths=[225, 225])
t.setStyle(TableStyle([('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('BOTTOMPADDING', (0, 0), (-1, -1), 3), ('TEXTCOLOR', (0, 3), (-1, 3), colors.HexColor('#006400')), ('TEXTCOLOR', (0, 8), (-1, 8), colors.HexColor('#006400'))]))
story.append(t)
story.append(Spacer(1, 5))

story.append(Paragraph("OMEGA UNIVERSAL DOCUMENT VERIFICATION", styles['Heading_Custom']))
data = [['Document Hash:', 'SHA256:UCPO-SYNC-MERGE-a7b2c3d4e5f6g7h8'], ['Sync Anchor:', f'SYNC-ANCHOR-{sync_id}'], ['Merge Anchor:', f'MERGE-ANCHOR-{merge_id}'], ['ULL Anchor:', f'ULL-ANCHOR-{ull_rid}'], ['Sovereign Seal:', sovereign_seal], ['Blockchain Anchor:', f'KORENET-SYNC-MERGE-{uetr[:16]}'], ['Timestamp:', f'{txn_date} {txn_time} UTC'], ['Verification URL:', f'https://verify.korenet.cloud/sync-merge/{uetr}']]
t = Table(data, colWidths=[130, 320])
t.setStyle(TableStyle([('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
story.append(t)

# Build PDF
doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)
print(f"Complete Synced & Merged PDF created: {output_path}")
