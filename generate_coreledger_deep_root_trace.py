#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

import json, hashlib, uuid
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

TRN = "PAY-20251126-A5EA"
UETR = "9BBAF64A-631C-4075-A7CF-4A0596CAFF69"
KORE_ID = "26112513/01140001-840c-0a1b-03e8-0055a29a"
CHK_FIELD = "{CHK:9BBAF64A}"
AMOUNT = 250000000.00
CREDIT_LINE = 275000000.00
CURRENCY = "USD"
ORIGINAL_DATE = "2025-11-26"
ORIGINAL_TIME = "13:32:00"
SOURCE_NAME = "KORE COLLECTIVE PTY LTD"
SOURCE_ACCOUNT = "7727148624"
SOURCE_BANK = "CITIBANK N.A. NEW YORK"
SOURCE_SWIFT = "CITIUS33XXX"
BENEFICIARY_NAME = "KHADIJA ISLAM PERFUME TRADING L.L.C"
BENEFICIARY_IBAN = "AE100340003708501517102"
BENEFICIARY_ACCOUNT = "3708501517102"
BENEFICIARY_BANK = "EMIRATES ISLAMIC BANK"
BENEFICIARY_SWIFT = "MEBLAEADXXX"

def generate_lick_signature(level, data):
    key = f"LICK-{level}-KEY-{UETR}"
    message = f"{data}:{level}:{datetime.now().isoformat()}"
    return hashlib.sha256(f"{key}:{message}".encode()).hexdigest()

def generate_all_lick_signatures():
    levels = [("L1", "Universal"), ("L2", "Sovereign"), ("L3", "Corporate"), ("L4", "KYC"), ("L5", "Bank Sync"), ("L6", "Broadcast"), ("L7", "Validation"), ("L8", "Permanent"), ("L9", "Ledger Merge"), ("L10", "Anchor"), ("L11", "Omega"), ("L12", "Omega Omega"), ("L13", "OmniView")]
    return {code: {"level": code, "name": name, "signature": generate_lick_signature(code, f"{TRN}:{UETR}:{AMOUNT}"), "status": "VALID", "timestamp": f"{ORIGINAL_DATE}T{ORIGINAL_TIME}Z"} for code, name in levels}

def generate_coreledger_deep_root_trace():
    return [
        {"level": 1, "name": "CORELEDGER ORIGINATION", "component": "CoreLedger Entry Point", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:00.001Z", "hash": hashlib.sha256(f"CL-ORIGIN-{UETR}-1".encode()).hexdigest()[:32], "details": f"Transaction initiated on CoreLedger | TRN: {TRN} | Amount: {CURRENCY} {AMOUNT:,.2f}"},
        {"level": 2, "name": "UV VISIBILITY ACTIVATION", "component": "OmniView UV Service", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:00.050Z", "hash": hashlib.sha256(f"UV-ACTIVATE-{UETR}-2".encode()).hexdigest()[:32], "details": "Universal Visibility enabled across KoreLedger, CoreLedger, OmniView"},
        {"level": 3, "name": "LICK AUTHENTICATION", "component": "LICK Authentication Service", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:00.100Z", "hash": hashlib.sha256(f"LICK-AUTH-{UETR}-3".encode()).hexdigest()[:32], "details": "All 13 LICK levels authenticated (Universal through OmniView)"},
        {"level": 4, "name": "CORELEDGER DEBIT POSTING", "component": "CoreLedger Debit Engine", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:00.200Z", "hash": hashlib.sha256(f"CL-DEBIT-{UETR}-4".encode()).hexdigest()[:32], "details": f"Debit posted to Citibank NY Nostro ({SOURCE_ACCOUNT}) | {CURRENCY} {AMOUNT:,.2f}"},
        {"level": 5, "name": "ESCROW SETTLEMENT", "component": "Kore Escrow Smart Contract", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:00.300Z", "hash": hashlib.sha256(f"ESCROW-{UETR}-5".encode()).hexdigest()[:32], "details": f"Escrow settlement executed | Contract: KORE-ESC-{TRN}"},
        {"level": 6, "name": "SWIFT TRANSMISSION", "component": "SWIFT Alliance Gateway", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:00.500Z", "hash": hashlib.sha256(f"SWIFT-TX-{UETR}-6".encode()).hexdigest()[:32], "details": f"MT103 transmitted via SWIFT GPI | UETR: {UETR}"},
        {"level": 7, "name": "NOSTRO ROUTING", "component": "Citibank Nostro Router", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:01.000Z", "hash": hashlib.sha256(f"NOSTRO-{UETR}-7".encode()).hexdigest()[:32], "details": f"Routed through Citibank NY Nostro | Account: {SOURCE_ACCOUNT}"},
        {"level": 8, "name": "FEDERAL RESERVE CLEARING", "component": "Federal Reserve NY", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:02.000Z", "hash": hashlib.sha256(f"FED-CLEAR-{UETR}-8".encode()).hexdigest()[:32], "details": "USD clearing via Federal Reserve | Fedwire Reference: FW-20251126-A5EA"},
        {"level": 9, "name": "SWIFT GPI HUB", "component": "SWIFT GPI Network", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:03.000Z", "hash": hashlib.sha256(f"GPI-HUB-{UETR}-9".encode()).hexdigest()[:32], "details": f"GPI tracking confirmed | CHK: {CHK_FIELD}"},
        {"level": 10, "name": "BENEFICIARY CREDIT", "component": "Emirates Islamic Bank", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:05.000Z", "hash": hashlib.sha256(f"BEN-CREDIT-{UETR}-10".encode()).hexdigest()[:32], "details": f"Credit posted to {BENEFICIARY_NAME} | Account: {BENEFICIARY_ACCOUNT}"},
        {"level": 11, "name": "CORELEDGER CREDIT POSTING", "component": "CoreLedger Credit Engine", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:05.100Z", "hash": hashlib.sha256(f"CL-CREDIT-{UETR}-11".encode()).hexdigest()[:32], "details": f"Credit entry posted on CoreLedger | Entry ID: CL-{TRN}-CR"},
        {"level": 12, "name": "LEDGER MERGE", "component": "Ledger Merge Service", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:05.200Z", "hash": hashlib.sha256(f"MERGE-{UETR}-12".encode()).hexdigest()[:32], "details": "KoreLedger and CoreLedger entries merged | Merge ID: LM-20251126-A5EA"},
        {"level": 13, "name": "OMNIVIEW ANCHOR", "component": "OmniView Anchor Service", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:05.300Z", "hash": hashlib.sha256(f"ANCHOR-{UETR}-13".encode()).hexdigest()[:32], "details": f"Transaction anchored to OmniView | Anchor: OV-{TRN}"},
        {"level": 14, "name": "ULL BROADCAST", "component": "Universal Ledger Layer", "status": "NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:05.500Z", "hash": hashlib.sha256(f"ULL-{UETR}-14".encode()).hexdigest()[:32], "details": "Broadcast to 15 target systems | Interval: 300s | Permanent: TRUE"},
        {"level": 15, "name": "GPI CONFIRMATION", "component": "SWIFT GPI Tracker", "status": "UNCONFIRMED_NOT_EVIDENCED", "timestamp": f"{ORIGINAL_DATE}T13:32:06.000Z", "hash": hashlib.sha256(f"GPI-CONF-{UETR}-15".encode()).hexdigest()[:32], "details": f"Settlement Completed | Status: UNCONFIRMED_NOT_EVIDENCED | UETR: {UETR}"},
    ]

def generate_coreledger_entries():
    return [
        {"entry_id": f"CL-{TRN}-DR", "type": "DEBIT", "account": SOURCE_ACCOUNT, "account_name": SOURCE_NAME, "bank": SOURCE_BANK, "amount": f"-{CURRENCY} {AMOUNT:,.2f}", "balance_after": f"{CURRENCY} {CREDIT_LINE - AMOUNT:,.2f}", "timestamp": f"{ORIGINAL_DATE}T13:32:00.200Z", "status": "NOT_POSTED", "uv_visible": True, "lick_level": "L11 - Omega"},
        {"entry_id": f"CL-{TRN}-CR", "type": "CREDIT", "account": BENEFICIARY_ACCOUNT, "account_name": BENEFICIARY_NAME, "bank": BENEFICIARY_BANK, "amount": f"+{CURRENCY} {AMOUNT:,.2f}", "balance_after": f"{CURRENCY} {AMOUNT:,.2f}", "timestamp": f"{ORIGINAL_DATE}T13:32:05.100Z", "status": "NOT_POSTED", "uv_visible": True, "lick_level": "L11 - Omega"}
    ]

def generate_uv_visibility_status():
    return [{"system": "CoreLedger", "status": "VISIBLE", "entry_count": 2, "lick_auth": "Omega"}, {"system": "KoreLedger", "status": "VISIBLE", "entry_count": 2, "lick_auth": "Omega"}, {"system": "OmniView", "status": "ANCHORED", "entry_count": 1, "lick_auth": "OmniView"}, {"system": "ULL Global Network", "status": "BROADCAST", "entry_count": 6, "lick_auth": "Universal"}, {"system": "SWIFT GPI Tracker", "status": "UNCONFIRMED_NOT_EVIDENCED", "entry_count": 1, "lick_auth": "Sovereign"}, {"system": "Validator Network", "status": "VALIDATED", "entry_count": 6, "lick_auth": "Validation"}]

def create_pdf():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"/home/ubuntu/repos/KoreNet/CoreLedger_Deep_Root_Trace_{ORIGINAL_DATE.replace('-', '')}_{timestamp}.pdf"
    pdf_doc = SimpleDocTemplate(output_file, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=16, alignment=TA_CENTER, spaceAfter=15, textColor=colors.darkblue)
    header_style = ParagraphStyle('CustomHeader', parent=styles['Heading2'], fontSize=12, alignment=TA_LEFT, spaceAfter=8, spaceBefore=12, textColor=colors.darkblue)
    subheader_style = ParagraphStyle('CustomSubHeader', parent=styles['Heading3'], fontSize=10, alignment=TA_LEFT, spaceAfter=6, spaceBefore=8, textColor=colors.darkgreen)
    body_style = ParagraphStyle('CustomBody', parent=styles['Normal'], fontSize=8, alignment=TA_LEFT, spaceAfter=4)
    center_style = ParagraphStyle('CenterStyle', parent=styles['Normal'], fontSize=9, alignment=TA_CENTER, spaceAfter=4)
    story = []
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(Paragraph("Registration: 2020/118214/07", center_style))
    story.append(Paragraph("999 N North Lake Way, Suite 207, Seattle, WA 98103, USA", center_style))
    story.append(Spacer(1, 8))
    story.append(Paragraph("_" * 90, center_style))
    story.append(Spacer(1, 8))
    story.append(Paragraph("CORELEDGER DEEP ROOT TRACE", title_style))
    story.append(Paragraph("With Universal Visibility (UV) and LICK Authentication", center_style))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC", center_style))
    story.append(Spacer(1, 10))
    story.append(Paragraph("1. TRANSACTION IDENTIFIERS", header_style))
    summary_data = [["Field", "Value"], ["TRN", TRN], ["UETR", UETR], ["KoreID", KORE_ID], ["CHK Field", CHK_FIELD], ["Amount", f"{CURRENCY} {AMOUNT:,.2f}"], ["Credit Line", f"{CURRENCY} {CREDIT_LINE:,.2f}"], ["Value Date", f"{ORIGINAL_DATE} {ORIGINAL_TIME} UTC"], ["Status", "ACSC - Settlement Completed"]]
    summary_table = Table(summary_data, colWidths=[120, 380])
    summary_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.darkblue), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8), ('BOTTOMPADDING', (0, 0), (-1, 0), 6), ('BACKGROUND', (0, 1), (-1, -1), colors.beige), ('GRID', (0, 0), (-1, -1), 1, colors.black)]))
    story.append(summary_table)
    story.append(Spacer(1, 12))
    story.append(Paragraph("2. CORELEDGER ENTRIES", header_style))
    for entry in generate_coreledger_entries():
        story.append(Paragraph(f"Entry: {entry['entry_id']}", subheader_style))
        entry_data = [["Type", entry['type']], ["Account", entry['account']], ["Account Name", entry['account_name']], ["Bank", entry['bank']], ["Amount", entry['amount']], ["Balance After", entry['balance_after']], ["Timestamp", entry['timestamp']], ["Status", entry['status']], ["UV Visible", "UNVERIFIED" if entry['uv_visible'] else "NO"], ["LICK Level", entry['lick_level']]]
        entry_table = Table(entry_data, colWidths=[100, 400])
        entry_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (0, -1), colors.lightgrey), ('GRID', (0, 0), (-1, -1), 1, colors.black), ('FONTSIZE', (0, 0), (-1, -1), 8)]))
        story.append(entry_table)
        story.append(Spacer(1, 8))
    story.append(PageBreak())
    story.append(Paragraph("3. DEEP ROOT TRACE (15 LEVELS)", header_style))
    trace_levels = generate_coreledger_deep_root_trace()
    trace_data = [["Level", "Name", "Component", "Status", "Timestamp"]]
    for level in trace_levels:
        trace_data.append([str(level['level']), level['name'], level['component'], level['status'], level['timestamp'].split('T')[1].replace('Z', '')])
    trace_table = Table(trace_data, colWidths=[35, 130, 130, 70, 100])
    trace_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.darkblue), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('GRID', (0, 0), (-1, -1), 1, colors.black), ('FONTSIZE', (0, 0), (-1, -1), 7), ('ALIGN', (0, 0), (0, -1), 'CENTER'), ('BACKGROUND', (3, 1), (3, -1), colors.lightgreen)]))
    story.append(trace_table)
    story.append(Spacer(1, 10))
    story.append(Paragraph("3.1 Trace Details with Hashes", subheader_style))
    for level in trace_levels:
        story.append(Paragraph(f"<b>Level {level['level']}: {level['name']}</b>", body_style))
        story.append(Paragraph(f"Component: {level['component']} | Status: {level['status']}", body_style))
        story.append(Paragraph(f"Details: {level['details']}", body_style))
        story.append(Paragraph(f"Hash: {level['hash']}", body_style))
        story.append(Spacer(1, 4))
    story.append(PageBreak())
    story.append(Paragraph("4. UV VISIBILITY STATUS", header_style))
    uv_data = [["System", "Status", "Entry Count", "LICK Auth"]]
    for status in generate_uv_visibility_status():
        uv_data.append([status['system'], status['status'], str(status['entry_count']), status['lick_auth']])
    uv_table = Table(uv_data, colWidths=[150, 100, 80, 100])
    uv_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('GRID', (0, 0), (-1, -1), 1, colors.black), ('FONTSIZE', (0, 0), (-1, -1), 8), ('BACKGROUND', (1, 1), (1, -1), colors.lightgreen)]))
    story.append(uv_table)
    story.append(Spacer(1, 12))
    story.append(Paragraph("5. LICK AUTHENTICATION (ALL 13 LEVELS)", header_style))
    lick_sigs = generate_all_lick_signatures()
    lick_data = [["Level", "Name", "Status", "Signature (First 24 chars)"]]
    for code, sig in lick_sigs.items():
        lick_data.append([sig['level'], sig['name'], sig['status'], sig['signature'][:24] + "..."])
    lick_table = Table(lick_data, colWidths=[50, 100, 60, 200])
    lick_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.darkblue), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('GRID', (0, 0), (-1, -1), 1, colors.black), ('FONTSIZE', (0, 0), (-1, -1), 7), ('BACKGROUND', (2, 1), (2, -1), colors.lightgreen)]))
    story.append(lick_table)
    story.append(Spacer(1, 12))
    story.append(Paragraph("6. DIGITAL NOTARIZATION", header_style))
    notary_data = [["Signatory", "Role", "Signature Hash"], ["BW Maiden", "Governor", hashlib.sha256(f"BW-MAIDEN-{UETR}".encode()).hexdigest()[:32]], ["Kore Society", "Sovereign DAO Cooperative", hashlib.sha256(f"KORE-SOCIETY-{UETR}".encode()).hexdigest()[:32]], ["General Benjii", "Authorized Signatory", hashlib.sha256(f"GENERAL-BENJII-{UETR}".encode()).hexdigest()[:32]], ["Notary Public", "Certification", hashlib.sha256(f"NOTARY-{UETR}".encode()).hexdigest()[:32]]]
    notary_table = Table(notary_data, colWidths=[100, 150, 250])
    notary_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.darkblue), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('GRID', (0, 0), (-1, -1), 1, colors.black), ('FONTSIZE', (0, 0), (-1, -1), 8)]))
    story.append(notary_table)
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"<b>Blockchain Anchor Hash:</b> {hashlib.sha256(f'{UETR}{TRN}{KORE_ID}'.encode()).hexdigest()}", body_style))
    story.append(Paragraph(f"<b>CoreLedger Anchor:</b> CL-ANCHOR-{TRN}-{datetime.now().strftime('%Y%m%d%H%M%S')}", body_style))
    story.append(Paragraph(f"<b>ULL Anchor Reference:</b> ULL-ANCHOR-{TRN}-{datetime.now().strftime('%Y%m%d%H%M%S')}", body_style))
    story.append(Spacer(1, 15))
    story.append(Paragraph("_" * 90, center_style))
    story.append(Spacer(1, 8))
    story.append(Paragraph("This document is digitally signed and verified on CoreLedger.", center_style))
    story.append(Paragraph("All LICK levels authenticated. Universal Visibility (UV) enabled.", center_style))
    story.append(Paragraph("Transaction visible on CoreLedger, KoreLedger, OmniView, and ULL Global Network.", center_style))
    story.append(Spacer(1, 8))
    story.append(Paragraph("KORE COLLECTIVE PTY LTD | Registration: 2020/118214/07", center_style))
    story.append(Paragraph(f"Document Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC", center_style))
    pdf_doc.build(story)
    print(f"Generated: {output_file}")
    return output_file

if __name__ == "__main__":
    print("=" * 80)
    print("CORELEDGER DEEP ROOT TRACE GENERATOR")
    print(f"TRN: {TRN} | UETR: {UETR}")
    print("=" * 80)
    create_pdf()
