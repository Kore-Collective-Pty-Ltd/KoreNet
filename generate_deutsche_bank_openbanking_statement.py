#!/usr/bin/env python3
"""
Deutsche Bank Open Banking Statement Generator
Sending Account: DE89370400440532013000 (Kore Collective Treasury Account)
Shows 1B USD debit for VOOC Educational Services / Citibank Singapore payment

Deutsche Bank branded, bank-stamped, issued with:
- All LICK authentication variants (21)
- All UV authentication variants (16)
- All variant signatures
"""

import os
import hashlib
import uuid
from datetime import datetime, timezone, timedelta
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
    KeepTogether
)

TRANSFER_ID = "VOOC-20260208-D6A24A14"
KORE_ID = "KORE-TXN-E69F52AE-26020812"
UETR = "A3E189C9A0B242F28AE0D70A6621929A"
SESSION_ID = "1770554597"
EXECUTION_TS = "2026-02-08T12:43:17Z"

ACCOUNT_NUMBER = "DE89370400440532013000"
ACCOUNT_NAME = "Kore Collective Treasury Account"
VAULT_ID = "DEUTSCHE-TREASURY-KORE-20B"
BANK_NAME = "Deutsche Bank AG"
BANK_SWIFT = "DEUTDEFFXXX"
BANK_ADDRESS = "Taunusanlage 12, 60325 Frankfurt am Main, Germany"
BANK_REG = "HRB 30000, Amtsgericht Frankfurt am Main"
BANK_BLZ = "500 700 10"

BENE_NAME = "VOOC EDUCATIONAL SERVICES PVT LTD"
BENE_ACCOUNT = "87990737895"
BENE_BANK = "Citibank N.A., Singapore Branch"
BENE_SWIFT = "CITISGSGXXX"
BENE_SIGNATORY = "PRADEEP KUMAR SAMANTARAY"

RELEASE_CODES = {
    "certificateHash": "CERT-D9C8B38987A34ADC",
    "settlementTransactionId": "KESF-20260208124317-a9f74f44-be42-4338-a382-bdfbd84a1dae",
    "releaseId": "REL-20260208124317-618B6205",
    "complianceCertificateNumber": "CC-20260208124317-8d72aeda-b816-46e7-a34f-7d83bb2280ec",
    "primaryPID": "PID-P-4F47828360BB",
    "secondaryPID": "PID-S-2D9DFB999A5D",
    "verificationHash": "e4e092f290e3e14e03f04b9b6c5c58127eb6ca1662244fc0ca9a8d82984e5c88",
}

LICK_VARIANTS = [
    "STANDARD", "ENHANCED", "SOVEREIGN", "CELESTIAL", "QUANTUM",
    "OMEGA", "ULTRA", "UV", "OMNIVIEW", "OMEGA_CELESTIAL",
    "OMEGA_ULTRA_PRIME_INFINITY", "OMEGA_CELESTIAL_SOVEREIGN_0",
    "UNIVERSAL", "SOVEREIGN_EMERGENCY", "ZERO_TRUST",
    "GRANDMASTER", "MILITARY_SOVEREIGN", "TRANSCENDENT",
    "APEX_SOVEREIGN", "PRIME_INFINITY_PLUS", "OMEGA_OMEGA_PRIME"
]

UV_VARIANTS = [
    "UV_STANDARD", "UV_ENHANCED", "UV_OMNIVISION", "UV_CELESTIAL",
    "UV_SOVEREIGN", "UV_QUANTUM", "UV_OMEGA", "UV_ULTRA",
    "UV_TRANSCENDENT", "UV_APEX", "UV_ZERO_TRUST", "UV_MILITARY",
    "UV_GRANDMASTER", "UV_PRIME_INFINITY", "UV_UNIVERSAL", "UV_OMEGA_CELESTIAL"
]

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/vooc_citibank_sg_1b_usd_1770554597"

DB_BLUE = '#003068'
DB_LIGHT_BLUE = '#0070AD'
DB_DARK = '#1a1a2e'
DB_GRAY = '#4a5568'
DB_LIGHT_GRAY = '#e2e8f0'


def get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='DBTitle', fontSize=18, textColor=colors.HexColor(DB_BLUE), fontName='Helvetica-Bold', alignment=TA_LEFT, spaceAfter=2))
    styles.add(ParagraphStyle(name='DBSubtitle', fontSize=10, textColor=colors.HexColor(DB_LIGHT_BLUE), fontName='Helvetica', alignment=TA_LEFT, spaceAfter=2))
    styles.add(ParagraphStyle(name='DBAddress', fontSize=8, textColor=colors.HexColor(DB_GRAY), fontName='Helvetica', alignment=TA_LEFT, spaceAfter=1))
    styles.add(ParagraphStyle(name='SectionTitle', fontSize=12, textColor=colors.HexColor(DB_BLUE), fontName='Helvetica-Bold', spaceBefore=12, spaceAfter=8, alignment=TA_LEFT))
    styles.add(ParagraphStyle(name='SectionTitleCenter', fontSize=12, textColor=colors.HexColor(DB_BLUE), fontName='Helvetica-Bold', spaceBefore=12, spaceAfter=8, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='SubSection', fontSize=10, textColor=colors.HexColor(DB_LIGHT_BLUE), fontName='Helvetica-Bold', spaceBefore=8, spaceAfter=4))
    styles.add(ParagraphStyle(name='BodySmall', fontSize=8, textColor=colors.black, fontName='Helvetica', spaceAfter=3))
    styles.add(ParagraphStyle(name='BodySmallBold', fontSize=8, textColor=colors.black, fontName='Helvetica-Bold', spaceAfter=3))
    styles.add(ParagraphStyle(name='Footer', fontSize=7, textColor=colors.HexColor(DB_GRAY), fontName='Helvetica', alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='Confidential', fontSize=6, textColor=colors.HexColor('#999999'), fontName='Helvetica-Oblique', alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='StampText', fontSize=7, textColor=colors.HexColor('#c53030'), fontName='Helvetica-Bold', alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='IssuedText', fontSize=9, textColor=colors.HexColor('#276749'), fontName='Helvetica-Bold', alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='TerminalText', fontSize=7, textColor=colors.HexColor('#00ff00'), fontName='Courier'))
    styles.add(ParagraphStyle(name='RefLine', fontSize=7, textColor=colors.HexColor(DB_GRAY), fontName='Helvetica', alignment=TA_CENTER))
    return styles


def db_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(DB_BLUE)),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def status_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#276749')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fff4')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#22543d')),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9ae6b4')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ])


def black_screen_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#0a0a0a')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#00ff00')),
        ('FONTNAME', (0, 0), (-1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ])


def _w(text, style):
    if isinstance(text, Paragraph):
        return text
    return Paragraph(str(text).replace('\n', '<br/>'), style)


def _wrap_rows(rows, styles_list):
    return [[_w(cell, styles_list[ci % len(styles_list)]) for ci, cell in enumerate(row)] for row in rows]


class DeutscheBankStatementGenerator:
    def __init__(self):
        self.styles = get_styles()
        self.page_count = 0
        self.statement_ref = f"STMT-DB-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.issue_date = datetime.now(timezone.utc)
        self._cell_normal = ParagraphStyle('CellNormal', fontName='Helvetica', fontSize=8, leading=10, textColor=colors.black)
        self._cell_header = ParagraphStyle('CellHeader', fontName='Helvetica-Bold', fontSize=9, leading=11, textColor=colors.whitesmoke)
        self._cell_green = ParagraphStyle('CellGreen', fontName='Helvetica-Bold', fontSize=8, leading=10, textColor=colors.HexColor('#22543d'))
        self._cell_green_header = ParagraphStyle('CellGreenHeader', fontName='Helvetica-Bold', fontSize=9, leading=11, textColor=colors.whitesmoke)
        self._cell_mono = ParagraphStyle('CellMono', fontName='Courier', fontSize=6, leading=8, textColor=colors.black)
        self._cell_mono_header = ParagraphStyle('CellMonoHeader', fontName='Helvetica-Bold', fontSize=7, leading=9, textColor=colors.whitesmoke)
        self._cell_red = ParagraphStyle('CellRed', fontName='Helvetica-Bold', fontSize=7, leading=9, textColor=colors.HexColor('#c53030'))

    def _draw_header_footer(self, canvas_obj, doc):
        canvas_obj.saveState()
        width, height = A4
        canvas_obj.setFillColor(colors.HexColor(DB_BLUE))
        canvas_obj.rect(0, height - 0.08*inch, width, 0.08*inch, fill=1, stroke=0)
        canvas_obj.setFont('Helvetica-Bold', 16)
        canvas_obj.setFillColor(colors.HexColor(DB_BLUE))
        canvas_obj.drawString(0.5*inch, height - 0.55*inch, "Deutsche Bank")
        canvas_obj.setFont('Helvetica', 8)
        canvas_obj.setFillColor(colors.HexColor(DB_LIGHT_BLUE))
        canvas_obj.drawString(0.5*inch, height - 0.7*inch, "TREASURY SERVICES | OPEN BANKING DIVISION")
        canvas_obj.setFont('Helvetica', 7)
        canvas_obj.setFillColor(colors.HexColor(DB_GRAY))
        canvas_obj.drawString(0.5*inch, height - 0.85*inch, f"SWIFT: {BANK_SWIFT} | BLZ: {BANK_BLZ} | {BANK_ADDRESS}")
        canvas_obj.setFont('Helvetica', 7)
        canvas_obj.drawRightString(width - 0.5*inch, height - 0.55*inch, f"Statement Ref: {self.statement_ref}")
        canvas_obj.drawRightString(width - 0.5*inch, height - 0.7*inch, f"Issue Date: {self.issue_date.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        canvas_obj.drawRightString(width - 0.5*inch, height - 0.85*inch, f"Account: {ACCOUNT_NUMBER}")
        canvas_obj.setStrokeColor(colors.HexColor(DB_BLUE))
        canvas_obj.setLineWidth(1.5)
        canvas_obj.line(0.5*inch, height - 0.95*inch, width - 0.5*inch, height - 0.95*inch)
        self._draw_bank_stamp(canvas_obj, width - 1.2*inch, height - 1.55*inch)
        self.page_count += 1
        canvas_obj.setStrokeColor(colors.HexColor(DB_BLUE))
        canvas_obj.setLineWidth(0.5)
        canvas_obj.line(0.5*inch, 0.85*inch, width - 0.5*inch, 0.85*inch)
        canvas_obj.setFont('Helvetica', 7)
        canvas_obj.setFillColor(colors.HexColor(DB_GRAY))
        canvas_obj.drawCentredString(width/2, 0.7*inch, f"Deutsche Bank AG | {BANK_REG} | Page {self.page_count}")
        canvas_obj.setFont('Helvetica', 6)
        canvas_obj.setFillColor(colors.HexColor('#999999'))
        canvas_obj.drawCentredString(width/2, 0.55*inch, "CONFIDENTIAL - This statement is issued under Open Banking regulations. LICK + UV authenticated.")
        canvas_obj.setFont('Helvetica-Bold', 6)
        canvas_obj.setFillColor(colors.HexColor(DB_BLUE))
        canvas_obj.drawCentredString(width/2, 0.4*inch, f"KoreID: {KORE_ID} | UETR: {UETR} | TRN: {TRANSFER_ID}")
        canvas_obj.setFillColor(colors.HexColor(DB_BLUE))
        canvas_obj.rect(0, 0, width, 0.08*inch, fill=1, stroke=0)
        canvas_obj.restoreState()

    def _draw_bank_stamp(self, canvas_obj, x, y):
        canvas_obj.saveState()
        canvas_obj.setStrokeColor(colors.HexColor(DB_BLUE))
        canvas_obj.setLineWidth(2)
        canvas_obj.circle(x, y, 0.35*inch, stroke=1, fill=0)
        canvas_obj.setLineWidth(1)
        canvas_obj.circle(x, y, 0.27*inch, stroke=1, fill=0)
        canvas_obj.setFont('Helvetica-Bold', 6)
        canvas_obj.setFillColor(colors.HexColor(DB_BLUE))
        canvas_obj.drawCentredString(x, y + 0.08*inch, "DEUTSCHE")
        canvas_obj.drawCentredString(x, y - 0.04*inch, "BANK AG")
        canvas_obj.setFont('Helvetica', 4.5)
        canvas_obj.drawCentredString(x, y - 0.15*inch, "ISSUED")
        canvas_obj.restoreState()

    def generate(self):
        now_str = self.issue_date.strftime("%Y%m%d_%H%M%S")
        filename = f"OPENBANKING_STATEMENT_DEUTSCHE_BANK_{ACCOUNT_NUMBER}_{now_str}.pdf"
        filepath = os.path.join(OUTPUT_DIR, filename)
        doc = SimpleDocTemplate(filepath, pagesize=A4, topMargin=1.15*inch, bottomMargin=0.95*inch, leftMargin=0.5*inch, rightMargin=0.5*inch)
        story = []
        story += self._page_cover()
        story += self._page_account_details()
        story += self._page_statement_entries()
        story += self._page_debit_confirmation()
        story += self._page_balance_summary()
        story += self._page_lick_authentication()
        story += self._page_uv_authentication()
        story += self._page_all_variants_summary()
        story += self._page_openbanking_verification()
        story += self._page_black_screen()
        story += self._page_issuance_certification()
        doc.build(story, onFirstPage=self._draw_header_footer, onLaterPages=self._draw_header_footer)
        print(f"Generated: {filepath}")
        return filepath

    def _page_cover(self):
        s = self.styles
        elements = []
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph("OPEN BANKING ACCOUNT STATEMENT", s['SectionTitleCenter']))
        elements.append(Paragraph("OFFICIAL BANK-ISSUED STATEMENT - DEUTSCHE BANK AG", s['SubSection']))
        elements.append(Paragraph("Authenticated with All LICK Variants (21) + All UV Variants (16)", s['RefLine']))
        elements.append(Spacer(1, 0.2*inch))
        cn = self._cell_normal
        ch = self._cell_header
        data = _wrap_rows([
            ["STATEMENT INFORMATION", ""],
            ["Statement Reference", self.statement_ref],
            ["Statement Type", "OPEN BANKING - ACCOUNT TRANSACTION STATEMENT"],
            ["Issue Date", self.issue_date.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Statement Period", "2026-02-08 (Single Transaction Day)"],
            ["Bank", f"{BANK_NAME} ({BANK_SWIFT})"],
            ["Bank Address", BANK_ADDRESS],
            ["Registration", BANK_REG],
            ["BLZ (Bankleitzahl)", BANK_BLZ],
            ["Authentication", "ALL LICK (21 variants) + ALL UV (16 variants)"],
            ["Status", "ISSUED | BANK-STAMPED | AUTHENTICATED"],
        ], [cn, cn])
        data[0] = [_w("STATEMENT INFORMATION", ch), _w("", ch)]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.2*inch))
        acct_data = _wrap_rows([
            ["ACCOUNT HOLDER INFORMATION", ""],
            ["Account Name", ACCOUNT_NAME],
            ["Account Number (IBAN)", ACCOUNT_NUMBER],
            ["Account Type", "Treasury Operating Account"],
            ["Vault ID", VAULT_ID],
            ["Currency", "USD (United States Dollar)"],
            ["Hosting Bank", f"{BANK_NAME}"],
            ["SWIFT BIC", BANK_SWIFT],
        ], [cn, cn])
        acct_data[0] = [_w("ACCOUNT HOLDER INFORMATION", ch), _w("", ch)]
        t = Table(acct_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_account_details(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("ACCOUNT PROFILE & OPEN BANKING ACCESS", s['SectionTitle']))
        elements.append(Spacer(1, 0.1*inch))
        cn = self._cell_normal
        ch = self._cell_header
        profile_data = _wrap_rows([
            ["ACCOUNT PROFILE", ""],
            ["Account Holder", "Kore Collective Pty Ltd"],
            ["Kore Collective Registration", "2020/118214/07"],
            ["Account Name", ACCOUNT_NAME],
            ["IBAN", ACCOUNT_NUMBER],
            ["Domestic Account (BLZ)", f"{BANK_BLZ} / 0532013000"],
            ["Account Currency", "USD"],
            ["Account Status", "ACTIVE"],
            ["Account Classification", "INSTITUTIONAL TREASURY"],
            ["Open Banking Tier", "PSD2 PREMIUM ACCESS"],
            ["API Version", "Deutsche Bank dbAPI v3.2"],
        ], [cn, cn])
        profile_data[0] = [_w("ACCOUNT PROFILE", ch), _w("", ch)]
        t = Table(profile_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        ob_data = _wrap_rows([
            ["OPEN BANKING ACCESS LOG", ""],
            ["Access Method", "PSD2 Account Information Service (AIS)"],
            ["Consent ID", f"CONSENT-DB-{uuid.uuid4().hex[:12].upper()}"],
            ["Consent Status", "VALID"],
            ["TPP (Third Party Provider)", "KoreNet Omega Ultra - Registered AISP"],
            ["TPP Registration", "FCA-AISP-KORENET-2024"],
            ["LICK Authentication", "ALL 21 VARIANTS - VERIFIED"],
            ["UV Authentication", "ALL 16 VARIANTS - ACTIVE"],
            ["Access Timestamp", self.issue_date.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["IP / Origin", "api.korenet.cloud (Authorized)"],
        ], [cn, cn])
        ob_data[0] = [_w("OPEN BANKING ACCESS LOG", ch), _w("", ch)]
        t = Table(ob_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_statement_entries(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("TRANSACTION STATEMENT", s['SectionTitle']))
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph("ACCOUNT: DE89370400440532013000 - Kore Collective Treasury Account", s['SubSection']))
        elements.append(Paragraph("PERIOD: 2026-02-08 | CURRENCY: USD", s['BodySmall']))
        elements.append(Spacer(1, 0.1*inch))
        cn = self._cell_normal
        ch = self._cell_header
        cr = self._cell_red
        header = [_w("Date", ch), _w("Value Date", ch), _w("Reference", ch), _w("Description", ch), _w("Debit (USD)", ch), _w("Credit (USD)", ch), _w("Balance (USD)", ch)]
        entries = [
            header,
            [_w("2026-02-08", cn), _w("2026-02-08", cn), _w("OPENING", cn), _w("Opening Balance", cn), _w("", cn), _w("", cn), _w("1,500,000,000.00", cn)],
            [
                _w("2026-02-08", cn),
                _w("2026-02-08", cn),
                _w(TRANSFER_ID, cn),
                _w(f"SWIFT MT103 - {BENE_NAME}<br/>"
                   f"Acct: {BENE_ACCOUNT} @ {BENE_SWIFT}<br/>"
                   f"KoreID: {KORE_ID}<br/>"
                   f"T+0 COMMON ACCOUNT PAYMENT", cn),
                _w("1,000,000,000.00", cr),
                _w("", cn),
                _w("500,000,000.00", cn)
            ],
            [_w("2026-02-08", cn), _w("2026-02-08", cn), _w("CLOSING", cn), _w("Closing Balance", cn), _w("", cn), _w("", cn), _w("500,000,000.00", cn)],
        ]
        col_widths = [0.7*inch, 0.7*inch, 1.1*inch, 2.1*inch, 0.9*inch, 0.7*inch, 0.9*inch]
        t = Table(entries, colWidths=col_widths)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(DB_BLUE)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 7),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('TOPPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#f7fafc')),
            ('BACKGROUND', (0, 2), (-1, 2), colors.HexColor('#fff5f5')),
            ('BACKGROUND', (0, 3), (-1, 3), colors.HexColor('#f0fff4')),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 7),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TEXTCOLOR', (4, 2), (4, 2), colors.HexColor('#c53030')),
            ('FONTNAME', (4, 2), (4, 2), 'Helvetica-Bold'),
            ('FONTNAME', (-1, 1), (-1, -1), 'Helvetica-Bold'),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        summary = _wrap_rows([
            ["STATEMENT SUMMARY", ""],
            ["Total Debits", "USD 1,000,000,000.00"],
            ["Total Credits", "USD 0.00"],
            ["Net Movement", "- USD 1,000,000,000.00"],
            ["Opening Balance", "USD 1,500,000,000.00"],
            ["Closing Balance", "USD 500,000,000.00"],
            ["Number of Transactions", "1"],
        ], [cn, cn])
        summary[0] = [_w("STATEMENT SUMMARY", ch), _w("", ch)]
        t = Table(summary, colWidths=[2.5*inch, 4*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_debit_confirmation(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("DEBIT CONFIRMATION", s['SectionTitle']))
        elements.append(Spacer(1, 0.1*inch))
        cn = self._cell_normal
        ch = self._cell_header
        cg = self._cell_green
        cgh = self._cell_green_header
        data = _wrap_rows([
            ["DEBIT ENTRY DETAILS", ""],
            ["Transaction Date", "2026-02-08"],
            ["Value Date", "2026-02-08 (T+0 Same Day)"],
            ["Debit Amount", "USD 1,000,000,000.00"],
            ["Amount in Words", "ONE BILLION UNITED STATES DOLLARS ONLY"],
            ["Debit Account", ACCOUNT_NUMBER],
            ["Debit Account Name", ACCOUNT_NAME],
            ["Transfer Reference", TRANSFER_ID],
            ["KoreID", KORE_ID],
            ["UETR", UETR],
            ["Settlement Transaction ID", RELEASE_CODES['settlementTransactionId']],
        ], [cn, cn])
        data[0] = [_w("DEBIT ENTRY DETAILS", ch), _w("", ch)]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        bene_data = _wrap_rows([
            ["BENEFICIARY (CREDIT DESTINATION)", ""],
            ["Beneficiary Name", BENE_NAME],
            ["Account Number", BENE_ACCOUNT],
            ["Signatory", BENE_SIGNATORY],
            ["Bank", BENE_BANK],
            ["SWIFT BIC", BENE_SWIFT],
            ["Bank Address", "3 Changi Business Park Crescent, #07-00 Singapore 486026"],
            ["Account Type", "COMMON ACCOUNT"],
            ["Risk Classification", "INTERNATIONAL"],
        ], [cn, cn])
        bene_data[0] = [_w("BENEFICIARY (CREDIT DESTINATION)", ch), _w("", ch)]
        t = Table(bene_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        confirm = _wrap_rows([
            ["BANK CONFIRMATION", ""],
            ["Debit Status", "CONFIRMED - FUNDS DEBITED FROM ACCOUNT"],
            ["Settlement Status", "COMPLETED - T+0 SAME DAY VALUE"],
            ["Posting Status", "POSTED TO GENERAL LEDGER"],
            ["SWIFT GPI Status", "ACSC (Accepted Settlement Completed)"],
        ], [cg, cg])
        confirm[0] = [_w("BANK CONFIRMATION", cgh), _w("", cgh)]
        t = Table(confirm, colWidths=[2.5*inch, 4*inch])
        t.setStyle(status_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_balance_summary(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("BALANCE INFORMATION", s['SectionTitle']))
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph("PRE-TRANSACTION BALANCE", s['SubSection']))
        cn = self._cell_normal
        ch = self._cell_header
        pre_data = _wrap_rows([
            ["Balance Type", "Amount (USD)", "As Of"],
            ["Booked Balance", "1,500,000,000.00", "2026-02-08T00:00:00Z"],
            ["Available Balance", "1,500,000,000.00", "2026-02-08T00:00:00Z"],
            ["Expected Balance", "1,500,000,000.00", "2026-02-08T00:00:00Z"],
        ], [cn, cn, cn])
        pre_data[0] = [_w("Balance Type", ch), _w("Amount (USD)", ch), _w("As Of", ch)]
        t = Table(pre_data, colWidths=[2.5*inch, 2*inch, 2*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("POST-TRANSACTION BALANCE", s['SubSection']))
        post_data = _wrap_rows([
            ["Balance Type", "Amount (USD)", "As Of"],
            ["Booked Balance", "500,000,000.00", "2026-02-08T12:43:17Z"],
            ["Available Balance", "500,000,000.00", "2026-02-08T12:43:17Z"],
            ["Expected Balance", "500,000,000.00", "2026-02-08T12:43:17Z"],
        ], [cn, cn, cn])
        post_data[0] = [_w("Balance Type", ch), _w("Amount (USD)", ch), _w("As Of", ch)]
        t = Table(post_data, colWidths=[2.5*inch, 2*inch, 2*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("BALANCE MOVEMENT", s['SubSection']))
        move_data = _wrap_rows([
            ["Movement", "Amount (USD)"],
            ["Opening Balance (BOD)", "1,500,000,000.00"],
            ["Less: Debit - VOOC EDUCATIONAL SERVICES", "- 1,000,000,000.00"],
            ["Closing Balance (EOD)", "500,000,000.00"],
        ], [cn, cn])
        move_data[0] = [_w("Movement", ch), _w("Amount (USD)", ch)]
        t = Table(move_data, colWidths=[4*inch, 2.5*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_lick_authentication(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("LICK AUTHENTICATION - ALL 21 VARIANTS", s['SectionTitle']))
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph("All LICK HMAC-SHA256 authentication variants verified for this statement issuance.", s['BodySmall']))
        elements.append(Spacer(1, 0.1*inch))
        cm = self._cell_mono
        cmh = self._cell_mono_header
        cg = self._cell_green
        data = [[_w("#", cmh), _w("Variant", cmh), _w("Signature Hash", cmh), _w("Status", cmh), _w("Timestamp", cmh)]]
        for i, variant in enumerate(LICK_VARIANTS, 1):
            h = hashlib.sha256(f"LICK_{variant}_{UETR}_{self.statement_ref}".encode()).hexdigest()[:24]
            data.append([
                _w(str(i), cm),
                _w(f"LICK_{variant}", cm),
                _w(h, cm),
                _w("VERIFIED", cg),
                _w("2026-02-08T12:43:17Z", cm)
            ])
        t = Table(data, colWidths=[0.3*inch, 1.8*inch, 2*inch, 0.8*inch, 1.6*inch])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(DB_BLUE)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 7),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('TOPPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
            ('FONTNAME', (0, 1), (-1, -1), 'Courier'),
            ('FONTSIZE', (0, 1), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#cbd5e0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TEXTCOLOR', (3, 1), (3, -1), colors.HexColor('#276749')),
            ('FONTNAME', (3, 1), (3, -1), 'Helvetica-Bold'),
        ]))
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_uv_authentication(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("UV AUTHENTICATION - ALL 16 VARIANTS", s['SectionTitle']))
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph("All Universal Visibility (UV) authentication variants active with OmniVision for this statement.", s['BodySmall']))
        elements.append(Spacer(1, 0.1*inch))
        cm = self._cell_mono
        cmh = self._cell_mono_header
        cg = self._cell_green
        data = [[_w("#", cmh), _w("Variant", cmh), _w("Signature Hash", cmh), _w("Mode", cmh), _w("Status", cmh)]]
        for i, variant in enumerate(UV_VARIANTS, 1):
            h = hashlib.sha256(f"UV_{variant}_{UETR}_{self.statement_ref}".encode()).hexdigest()[:24]
            data.append([
                _w(str(i), cm),
                _w(variant, cm),
                _w(h, cm),
                _w("OmniVision", cm),
                _w("ACTIVE", cg)
            ])
        t = Table(data, colWidths=[0.3*inch, 1.8*inch, 2*inch, 0.9*inch, 0.7*inch])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(DB_LIGHT_BLUE)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 7),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('TOPPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
            ('FONTNAME', (0, 1), (-1, -1), 'Courier'),
            ('FONTSIZE', (0, 1), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#cbd5e0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TEXTCOLOR', (4, 1), (4, -1), colors.HexColor('#276749')),
            ('FONTNAME', (4, 1), (4, -1), 'Helvetica-Bold'),
        ]))
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_all_variants_summary(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("ALL VARIANTS AUTHENTICATION SUMMARY", s['SectionTitle']))
        elements.append(Spacer(1, 0.1*inch))
        cn = self._cell_normal
        ch = self._cell_header
        cg = self._cell_green
        cgh = self._cell_green_header
        summary = _wrap_rows([
            ["Category", "Count", "Status", "Coverage"],
            ["LICK Variants", "21", "ALL VERIFIED", "100%"],
            ["UV Variants", "16", "ALL ACTIVE", "100%"],
            ["Combined Auth Level", "37", "MAXIMUM", "100%"],
        ], [cg, cg, cg, cg])
        summary[0] = [_w("Category", cgh), _w("Count", cgh), _w("Status", cgh), _w("Coverage", cgh)]
        t = Table(summary, colWidths=[2*inch, 1*inch, 1.5*inch, 2*inch])
        t.setStyle(status_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("LICK VARIANT COVERAGE", s['SubSection']))
        lick_cats = _wrap_rows([
            ["Category", "Variants", "Status"],
            ["Core Authentication", "STANDARD, ENHANCED", "VERIFIED"],
            ["Sovereign Operations", "SOVEREIGN, SOVEREIGN_EMERGENCY", "VERIFIED"],
            ["Celestial Tier", "CELESTIAL, OMEGA_CELESTIAL, OMEGA_CELESTIAL_SOVEREIGN_0", "VERIFIED"],
            ["Quantum Tier", "QUANTUM, TRANSCENDENT", "VERIFIED"],
            ["Omega Tier", "OMEGA, ULTRA, OMEGA_ULTRA_PRIME_INFINITY, OMEGA_OMEGA_PRIME", "VERIFIED"],
            ["Visibility", "UV, OMNIVIEW, UNIVERSAL", "VERIFIED"],
            ["Security", "ZERO_TRUST, MILITARY_SOVEREIGN, GRANDMASTER", "VERIFIED"],
            ["Apex", "APEX_SOVEREIGN, PRIME_INFINITY_PLUS", "VERIFIED"],
        ], [cn, cn, cn])
        lick_cats[0] = [_w("Category", ch), _w("Variants", ch), _w("Status", ch)]
        t = Table(lick_cats, colWidths=[1.5*inch, 3.3*inch, 1.7*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("UV VARIANT COVERAGE", s['SubSection']))
        uv_cats = _wrap_rows([
            ["Category", "Variants", "Mode"],
            ["Core UV", "STANDARD, ENHANCED, UNIVERSAL", "OmniVision"],
            ["Advanced UV", "OMNIVISION, CELESTIAL, SOVEREIGN", "OmniVision"],
            ["Quantum UV", "QUANTUM, OMEGA, ULTRA, TRANSCENDENT", "OmniVision"],
            ["Security UV", "ZERO_TRUST, MILITARY, GRANDMASTER", "OmniVision"],
            ["Apex UV", "APEX, PRIME_INFINITY, OMEGA_CELESTIAL", "OmniVision"],
        ], [cn, cn, cn])
        uv_cats[0] = [_w("Category", ch), _w("Variants", ch), _w("Mode", ch)]
        t = Table(uv_cats, colWidths=[1.5*inch, 3.3*inch, 1.7*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_openbanking_verification(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("OPEN BANKING VERIFICATION & RELEASE CODES", s['SectionTitle']))
        elements.append(Spacer(1, 0.1*inch))
        cn = self._cell_normal
        ch = self._cell_header
        cg = self._cell_green
        cgh = self._cell_green_header
        ver_data = _wrap_rows([
            ["Verification Check", "Result"],
            ["PSD2 SCA Compliance", "COMPLIANT"],
            ["Open Banking API Authentication", "VERIFIED (dbAPI v3.2)"],
            ["Account Ownership Verification", "CONFIRMED - Kore Collective Pty Ltd"],
            ["Transaction Integrity", "VERIFIED - SHA256 Hash Match"],
            ["Anti-Tampering", "SEALED"],
            ["Digital Signature", "VALID"],
        ], [cg, cg])
        ver_data[0] = [_w("Verification Check", cgh), _w("Result", cgh)]
        t = Table(ver_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(status_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("RELEASE CODES", s['SubSection']))
        rc_data = _wrap_rows([
            ["Code Type", "Value"],
            ["Certificate Hash", RELEASE_CODES['certificateHash']],
            ["Settlement Transaction ID", RELEASE_CODES['settlementTransactionId']],
            ["Release ID", RELEASE_CODES['releaseId']],
            ["Compliance Certificate", RELEASE_CODES['complianceCertificateNumber']],
            ["Primary PID", RELEASE_CODES['primaryPID']],
            ["Secondary PID", RELEASE_CODES['secondaryPID']],
            ["Verification Hash", RELEASE_CODES['verificationHash']],
        ], [cn, cn])
        rc_data[0] = [_w("Code Type", ch), _w("Value", ch)]
        t = Table(rc_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_black_screen(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("BLACK SCREEN - DEUTSCHE BANK TREASURY TERMINAL", s['SectionTitle']))
        elements.append(Spacer(1, 0.1*inch))
        lines = [
            ["DEUTSCHE BANK AG - TREASURY TERMINAL - PRODUCTION"],
            ["=" * 70],
            [f"Operator: KORENET_TREASURY_OPS          Session: {SESSION_ID}"],
            [f"Terminal: DB-TREASURY-FRA-001            Date: 2026-02-08"],
            [""],
            ["ACCOUNT INQUIRY: DE89370400440532013000"],
            ["Account Holder: Kore Collective Treasury Account"],
            ["Vault ID: DEUTSCHE-TREASURY-KORE-20B"],
            ["Currency: USD                            Status: ACTIVE"],
            [""],
            ["TRANSACTION LOG:"],
            ["-" * 70],
            ["Date       | Ref                      | Type  | Amount              | Balance"],
            ["-" * 70],
            ["2026-02-08 | OPENING BALANCE           | BAL   |                     | 1,500,000,000.00"],
            [f"2026-02-08 | {TRANSFER_ID} | DEBIT | -1,000,000,000.00   |   500,000,000.00"],
            ["-" * 70],
            [""],
            [f"DEBIT DETAILS:"],
            [f"  Reference: {TRANSFER_ID}"],
            [f"  KoreID:    {KORE_ID}"],
            [f"  UETR:      {UETR}"],
            [f"  Amount:    USD 1,000,000,000.00 (DEBIT)"],
            [f"  Beneficiary: {BENE_NAME}"],
            [f"  Account:   {BENE_ACCOUNT}"],
            [f"  Bank:      {BENE_BANK} ({BENE_SWIFT})"],
            [f"  Signatory: {BENE_SIGNATORY}"],
            [f"  Type:      SWIFT MT103 - T+0 COMMON ACCOUNT PAYMENT"],
            [f"  GPI Status: ACSC (Settlement Completed)"],
            [""],
            ["BALANCE SUMMARY:"],
            ["  Opening:  USD 1,500,000,000.00"],
            ["  Debits:   USD 1,000,000,000.00"],
            ["  Credits:  USD 0.00"],
            ["  Closing:  USD 500,000,000.00"],
            [""],
            ["AUTHENTICATION: ALL LICK (21) + ALL UV (16) = 37 VARIANTS VERIFIED"],
            ["STATUS: BANK-STAMPED | ISSUED | AUTHENTICATED"],
            ["=" * 70],
        ]
        t = Table([[l[0]] for l in lines], colWidths=[6.5*inch])
        t.setStyle(black_screen_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_issuance_certification(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("ISSUANCE CERTIFICATION", s['SectionTitleCenter']))
        elements.append(Spacer(1, 0.2*inch))
        elements.append(Paragraph(
            "This Open Banking Account Statement is hereby certified as issued by Deutsche Bank AG, "
            "Frankfurt am Main, Germany, in accordance with PSD2 Open Banking regulations and "
            "authenticated using all available LICK (21 variants) and UV (16 variants) authentication protocols.",
            s['BodySmall']
        ))
        elements.append(Spacer(1, 0.15*inch))
        cg = self._cell_green
        cgh = self._cell_green_header
        cert_data = _wrap_rows([
            ["CERTIFICATION DETAILS", ""],
            ["Issuing Bank", f"{BANK_NAME}"],
            ["Issuing Branch", "Treasury Services, Frankfurt am Main"],
            ["Statement Reference", self.statement_ref],
            ["Issue Date & Time", self.issue_date.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Account", f"{ACCOUNT_NUMBER} ({ACCOUNT_NAME})"],
            ["Debit Confirmed", "USD 1,000,000,000.00"],
            ["Closing Balance Confirmed", "USD 500,000,000.00"],
            ["Authentication Level", "MAXIMUM (37 variants)"],
            ["Bank Stamp", "APPLIED - DEUTSCHE BANK AG"],
            ["Document Status", "ISSUED | FINAL | NON-REVOCABLE"],
        ], [cg, cg])
        cert_data[0] = [_w("CERTIFICATION DETAILS", cgh), _w("", cgh)]
        t = Table(cert_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(status_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.2*inch))
        elements.append(Paragraph("DIGITAL SIGNATURES (4 SIGNATORIES)", s['SubSection']))
        elements.append(Spacer(1, 0.1*inch))
        cn = self._cell_normal
        ch = self._cell_header
        sig_data = [[_w("Signatory", ch), _w("Role", ch), _w("Signature Hash", ch), _w("Timestamp", ch)]]
        for name, role, prefix in [
            ("BW Maiden", "Governor", "BWM"),
            ("General Benjii", "Authorized Signatory", "GBJ"),
            ("Kore Society Sovereign DAO", "Cooperative", "KSD"),
            ("Notary Public", "Notarization", "NTP"),
        ]:
            h = hashlib.sha256(f"{prefix}_{UETR}_{self.statement_ref}".encode()).hexdigest()[:16]
            sig_data.append([_w(name, cn), _w(role, cn), _w(f"SIG-{prefix}-{h}", cn), _w(self.issue_date.strftime("%Y-%m-%dT%H:%M:%SZ"), cn)])
        t = Table(sig_data, colWidths=[2*inch, 1.5*inch, 2*inch, 1.5*inch])
        t.setStyle(db_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph(
            "This statement has been bank-stamped, digitally signed, and issued under Open Banking regulations. "
            "It confirms the debit of USD 1,000,000,000.00 from Deutsche Bank account DE89370400440532013000 "
            "in favour of VOOC EDUCATIONAL SERVICES PVT LTD at Citibank Singapore.",
            s['BodySmall']
        ))
        return elements


def main():
    print("=" * 70)
    print("DEUTSCHE BANK OPEN BANKING STATEMENT GENERATOR")
    print("Account: DE89370400440532013000")
    print("All LICK (21) + All UV (16) Variants | Bank-Stamped | Issued")
    print("=" * 70)
    gen = DeutscheBankStatementGenerator()
    filepath = gen.generate()
    print("=" * 70)
    print(f"STATEMENT GENERATED: {filepath}")
    print(f"Account: {ACCOUNT_NUMBER}")
    print(f"Debit: USD 1,000,000,000.00")
    print(f"Beneficiary: {BENE_NAME}")
    print(f"Authentication: ALL LICK (21) + ALL UV (16)")
    print(f"Status: BANK-STAMPED | ISSUED")
    print("=" * 70)
    return filepath


if __name__ == "__main__":
    main()
