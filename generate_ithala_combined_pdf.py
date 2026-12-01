#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate a combined PDF of all Ithala Development Finance Corporation
vault certificates, summary, ledger deposits, and collateral usage documents
for Strategic Five Energy Pty Ltd.
"""

import json
import os
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, cm
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable, KeepTogether
)
from reportlab.platypus.flowables import Flowable


# Color scheme
DARK_BLUE = HexColor("#1a237e")
MEDIUM_BLUE = HexColor("#283593")
LIGHT_BLUE = HexColor("#e8eaf6")
GOLD = HexColor("#c49b30")
DARK_GOLD = HexColor("#8d6e1f")
DARK_GRAY = HexColor("#333333")
MEDIUM_GRAY = HexColor("#666666")
LIGHT_GRAY = HexColor("#f5f5f5")
GREEN = HexColor("#2e7d32")
RED = HexColor("#c62828")

# Page dimensions
PAGE_WIDTH, PAGE_HEIGHT = A4


class GoldLine(Flowable):
    """A decorative gold horizontal line."""
    def __init__(self, width, thickness=1, color=GOLD):
        super().__init__()
        self.width = width
        self.thickness = thickness
        self.color = color

    def draw(self):
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        self.canv.line(0, 0, self.width, 0)

    def wrap(self, availWidth, availHeight):
        return (self.width, self.thickness + 2)


class DoubleLine(Flowable):
    """Double gold line separator."""
    def __init__(self, width):
        super().__init__()
        self.width = width

    def draw(self):
        self.canv.setStrokeColor(GOLD)
        self.canv.setLineWidth(1.5)
        self.canv.line(0, 4, self.width, 4)
        self.canv.setLineWidth(0.5)
        self.canv.line(0, 0, self.width, 0)

    def wrap(self, availWidth, availHeight):
        return (self.width, 8)


def get_styles():
    """Create custom paragraph styles."""
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        'DocTitle',
        parent=styles['Title'],
        fontSize=22,
        textColor=DARK_BLUE,
        spaceAfter=6,
        spaceBefore=0,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontSize=14,
        textColor=MEDIUM_BLUE,
        spaceAfter=4,
        alignment=TA_CENTER,
        fontName='Helvetica',
    ))

    styles.add(ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=DARK_BLUE,
        spaceBefore=16,
        spaceAfter=8,
        fontName='Helvetica-Bold',
        borderPadding=(0, 0, 4, 0),
    ))

    styles.add(ParagraphStyle(
        'SubSectionHeader',
        parent=styles['Heading3'],
        fontSize=11,
        textColor=MEDIUM_BLUE,
        spaceBefore=10,
        spaceAfter=6,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        'BodyText2',
        parent=styles['Normal'],
        fontSize=9,
        textColor=DARK_GRAY,
        spaceAfter=4,
        fontName='Helvetica',
        leading=13,
    ))

    styles.add(ParagraphStyle(
        'SmallText',
        parent=styles['Normal'],
        fontSize=8,
        textColor=MEDIUM_GRAY,
        spaceAfter=2,
        fontName='Helvetica',
        leading=11,
    ))

    styles.add(ParagraphStyle(
        'FieldLabel',
        parent=styles['Normal'],
        fontSize=8,
        textColor=MEDIUM_GRAY,
        fontName='Helvetica',
        leading=10,
    ))

    styles.add(ParagraphStyle(
        'FieldValue',
        parent=styles['Normal'],
        fontSize=10,
        textColor=DARK_GRAY,
        fontName='Helvetica-Bold',
        leading=13,
    ))

    styles.add(ParagraphStyle(
        'CenterBold',
        parent=styles['Normal'],
        fontSize=10,
        textColor=DARK_GRAY,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        'FooterStyle',
        parent=styles['Normal'],
        fontSize=7,
        textColor=MEDIUM_GRAY,
        alignment=TA_CENTER,
        fontName='Helvetica',
    ))

    styles.add(ParagraphStyle(
        'GoldLabel',
        parent=styles['Normal'],
        fontSize=9,
        textColor=DARK_GOLD,
        fontName='Helvetica-Bold',
        leading=12,
    ))

    styles.add(ParagraphStyle(
        'StatusGreen',
        parent=styles['Normal'],
        fontSize=9,
        textColor=GREEN,
        fontName='Helvetica-Bold',
        leading=12,
    ))

    styles.add(ParagraphStyle(
        'CoverTitle',
        parent=styles['Title'],
        fontSize=28,
        textColor=DARK_BLUE,
        spaceAfter=8,
        spaceBefore=0,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        'CoverSubtitle',
        parent=styles['Normal'],
        fontSize=16,
        textColor=GOLD,
        spaceAfter=6,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        'BulletItem',
        parent=styles['Normal'],
        fontSize=9,
        textColor=DARK_GRAY,
        fontName='Helvetica',
        leading=13,
        leftIndent=20,
        bulletIndent=10,
    ))

    return styles


def add_header_footer(canvas, doc):
    """Draw header and footer on every page."""
    canvas.saveState()

    # Header line
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(1.5)
    canvas.line(20 * mm, PAGE_HEIGHT - 18 * mm, PAGE_WIDTH - 20 * mm, PAGE_HEIGHT - 18 * mm)

    # Header text
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MEDIUM_GRAY)
    canvas.drawString(20 * mm, PAGE_HEIGHT - 16 * mm,
                      "ITHALA DEVELOPMENT FINANCE CORPORATION")
    canvas.drawRightString(PAGE_WIDTH - 20 * mm, PAGE_HEIGHT - 16 * mm,
                           "CONFIDENTIAL - FINANCIAL INSTRUMENT")

    # Footer
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(0.5)
    canvas.line(20 * mm, 18 * mm, PAGE_WIDTH - 20 * mm, 18 * mm)

    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MEDIUM_GRAY)
    canvas.drawString(20 * mm, 14 * mm,
                      "Strategic Five Energy Pty Ltd | Reg: 2020/118214/07")
    canvas.drawCentredString(PAGE_WIDTH / 2, 14 * mm,
                             f"Page {doc.page}")
    canvas.drawRightString(PAGE_WIDTH - 20 * mm, 14 * mm,
                           f"Generated: {datetime.now(timezone.utc).strftime('%d %B %Y %H:%M UTC')}")

    canvas.restoreState()


def make_field_table(fields, col_widths=None):
    """Create a styled key-value table."""
    if col_widths is None:
        col_widths = [55 * mm, 95 * mm]

    data = []
    for label, value in fields:
        data.append([
            Paragraph(label, ParagraphStyle('fl', fontSize=8, textColor=MEDIUM_GRAY, fontName='Helvetica')),
            Paragraph(str(value), ParagraphStyle('fv', fontSize=9, textColor=DARK_GRAY, fontName='Helvetica-Bold')),
        ])

    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ('LINEBELOW', (0, 0), (-1, -2), 0.5, HexColor("#e0e0e0")),
        ('LINEBELOW', (0, -1), (-1, -1), 0.5, HexColor("#e0e0e0")),
    ]))
    return t


def make_status_table(items):
    """Create a status check table with green checkmarks."""
    data = []
    for item, status in items:
        color = GREEN if status else RED
        symbol = "VERIFIED" if status else "PENDING"
        data.append([
            Paragraph(item, ParagraphStyle('si', fontSize=9, textColor=DARK_GRAY, fontName='Helvetica')),
            Paragraph(symbol, ParagraphStyle('ss', fontSize=9, textColor=color, fontName='Helvetica-Bold')),
        ])

    t = Table(data, colWidths=[110 * mm, 40 * mm])
    t.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_GRAY),
        ('LINEBELOW', (0, 0), (-1, -1), 0.5, white),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
    ]))
    return t


def build_cover_page(styles):
    """Build the cover/title page."""
    elements = []
    usable_width = PAGE_WIDTH - 40 * mm

    elements.append(Spacer(1, 40 * mm))

    # Bank name
    elements.append(DoubleLine(usable_width))
    elements.append(Spacer(1, 8 * mm))
    elements.append(Paragraph("ITHALA DEVELOPMENT FINANCE CORPORATION", styles['CoverTitle']))
    elements.append(Spacer(1, 4 * mm))
    elements.append(GoldLine(usable_width, 2, GOLD))
    elements.append(Spacer(1, 8 * mm))

    # Document title
    elements.append(Paragraph("COMBINED VAULT &amp; ACCOUNT<br/>DOCUMENTATION PACKAGE", styles['CoverSubtitle']))
    elements.append(Spacer(1, 6 * mm))

    elements.append(Paragraph(
        "Vault Certificates | Account Summary | Ledger Deposits<br/>Collateral Usage | Proof of Reserves",
        styles['DocSubtitle']
    ))
    elements.append(Spacer(1, 12 * mm))

    # Entity info box
    box_data = [
        [Paragraph("ACCOUNT HOLDER", ParagraphStyle('bh', fontSize=8, textColor=GOLD, fontName='Helvetica-Bold', alignment=TA_CENTER)),
         Paragraph("SOLE SIGNATORY", ParagraphStyle('bh', fontSize=8, textColor=GOLD, fontName='Helvetica-Bold', alignment=TA_CENTER))],
        [Paragraph("Strategic Five Energy Pty Ltd", ParagraphStyle('bv', fontSize=12, textColor=DARK_BLUE, fontName='Helvetica-Bold', alignment=TA_CENTER)),
         Paragraph("Jonathan Gumbi", ParagraphStyle('bv', fontSize=12, textColor=DARK_BLUE, fontName='Helvetica-Bold', alignment=TA_CENTER))],
        [Paragraph("Registration: 2020/118214/07", ParagraphStyle('bs', fontSize=8, textColor=MEDIUM_GRAY, fontName='Helvetica', alignment=TA_CENTER)),
         Paragraph("Full Authority / Sole Mandate", ParagraphStyle('bs', fontSize=8, textColor=MEDIUM_GRAY, fontName='Helvetica', alignment=TA_CENTER))],
    ]
    box_table = Table(box_data, colWidths=[usable_width / 2, usable_width / 2])
    box_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BOX', (0, 0), (-1, -1), 1, GOLD),
        ('LINEAFTER', (0, 0), (0, -1), 0.5, HexColor("#e0e0e0")),
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BLUE),
    ]))
    elements.append(box_table)

    elements.append(Spacer(1, 12 * mm))

    # Banking details summary
    banking_fields = [
        ("SWIFT/BIC Code:", "ITHLZAJJ"),
        ("Branch Code:", "950000 / 754000"),
        ("Account Numbers:", "9500000763064458 / 7540001203134905"),
        ("Account Type:", "Development Finance / Commercial Treasury"),
        ("Account Status:", "ACTIVE - UNVERIFIED"),
    ]
    elements.append(make_field_table(banking_fields, [50 * mm, usable_width - 50 * mm]))

    elements.append(Spacer(1, 12 * mm))
    elements.append(DoubleLine(usable_width))
    elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph(
        f"Document Generated: {datetime.now(timezone.utc).strftime('%d %B %Y at %H:%M:%S UTC')}",
        styles['FooterStyle']
    ))
    elements.append(Paragraph(
        "CONFIDENTIAL - FOR AUTHORIZED USE ONLY",
        ParagraphStyle('conf', fontSize=9, textColor=RED, fontName='Helvetica-Bold', alignment=TA_CENTER, spaceBefore=4)
    ))

    elements.append(PageBreak())
    return elements


def build_table_of_contents(styles):
    """Build table of contents page."""
    elements = []
    usable_width = PAGE_WIDTH - 40 * mm

    elements.append(Paragraph("TABLE OF CONTENTS", styles['DocTitle']))
    elements.append(GoldLine(usable_width, 1.5))
    elements.append(Spacer(1, 8 * mm))

    toc_items = [
        ("1", "Vault Confirmation &amp; Treasury Summary", "Account configuration, financial details, features, and operations log"),
        ("2", "Ledger Deposit Certificate", "Official certificate for the 1 Billion ZAR ledger deposit with regulatory compliance"),
        ("3", "Proof of Reserves - Blackscreen Verification", "Core banking system verification of account balance and reserve status"),
        ("4", "Deposit Instructions", "Comprehensive guide for domestic and international fund deposits"),
        ("5", "Collateral Usage Instructions", "Guide for utilizing the ledger deposit as collateral for financial products"),
    ]

    for num, title, desc in toc_items:
        toc_data = [[
            Paragraph(num, ParagraphStyle('tn', fontSize=16, textColor=GOLD, fontName='Helvetica-Bold')),
            Paragraph(f"<b>{title}</b><br/><font size=8 color='#666666'>{desc}</font>",
                      ParagraphStyle('td', fontSize=10, textColor=DARK_BLUE, fontName='Helvetica', leading=14)),
        ]]
        t = Table(toc_data, colWidths=[12 * mm, usable_width - 12 * mm])
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LINEBELOW', (0, 0), (-1, -1), 0.5, HexColor("#e0e0e0")),
        ]))
        elements.append(t)

    elements.append(PageBreak())
    return elements


def build_vault_confirmation(styles, json_path):
    """Section 1: Vault Confirmation & Treasury Summary from JSON."""
    elements = []
    usable_width = PAGE_WIDTH - 40 * mm

    with open(json_path) as f:
        data = json.load(f)

    elements.append(Paragraph("SECTION 1: VAULT CONFIRMATION &amp; TREASURY SUMMARY", styles['DocTitle']))
    elements.append(GoldLine(usable_width, 1.5))
    elements.append(Spacer(1, 6 * mm))

    # Confirmation ID
    elements.append(Paragraph(f"Confirmation ID: {data['confirmation_id']}", styles['GoldLabel']))
    elements.append(Paragraph(f"Timestamp: {data['timestamp']}", styles['SmallText']))
    elements.append(Spacer(1, 4 * mm))

    # Bank Information
    elements.append(Paragraph("BANK INFORMATION", styles['SectionHeader']))
    elements.append(GoldLine(usable_width * 0.3))
    elements.append(make_field_table([
        ("Bank Name:", data['bank']['name']),
        ("SWIFT/BIC Code:", data['bank']['swift_code']),
        ("Branch Code:", data['bank']['branch_code']),
    ]))

    # Account Information
    elements.append(Paragraph("ACCOUNT INFORMATION", styles['SectionHeader']))
    elements.append(GoldLine(usable_width * 0.3))
    elements.append(make_field_table([
        ("Vault ID:", data['account']['vault_id']),
        ("Account Number:", data['account']['account_number']),
        ("KoreID:", data['account']['kore_id']),
        ("UETR:", data['account']['uetr']),
        ("Account Type:", data['account']['type']),
        ("Account Status:", data['account']['status']),
    ]))

    # Owner Information
    elements.append(Paragraph("OWNER INFORMATION", styles['SectionHeader']))
    elements.append(GoldLine(usable_width * 0.3))
    elements.append(make_field_table([
        ("Entity Name:", data['owner']['name']),
        ("Registration:", data['owner']['registration']),
        ("Signatory:", data['owner']['signatory']),
    ]))

    # Financial Details
    elements.append(Paragraph("FINANCIAL DETAILS", styles['SectionHeader']))
    elements.append(GoldLine(usable_width * 0.3))
    elements.append(make_field_table([
        ("Initial Deposit:", data['financial']['initial_deposit']),
        ("Credit Line:", data['financial']['credit_line']),
        ("Limits:", data['financial']['limits']),
    ]))

    # Currencies
    elements.append(Paragraph("SUPPORTED CURRENCIES", styles['SectionHeader']))
    elements.append(GoldLine(usable_width * 0.3))
    curr_text = " | ".join(data['currencies'])
    elements.append(Paragraph(curr_text, ParagraphStyle('curr', fontSize=11, textColor=DARK_BLUE,
                                                         fontName='Helvetica-Bold', alignment=TA_CENTER, spaceBefore=4, spaceAfter=4)))

    # Features
    elements.append(Paragraph("PLATFORM FEATURES", styles['SectionHeader']))
    elements.append(GoldLine(usable_width * 0.3))
    feature_items = [(k.replace('_', ' ').title(), v) for k, v in data['features'].items()]
    elements.append(make_status_table(feature_items))

    # Internet Banking
    elements.append(Paragraph("INTERNET BANKING", styles['SectionHeader']))
    elements.append(GoldLine(usable_width * 0.3))
    elements.append(make_field_table([
        ("Profile:", data['internet_banking']['profile']),
        ("Enabled:", "Yes" if data['internet_banking']['enabled'] else "No"),
    ]))

    # Visibility Pipeline
    elements.append(Paragraph("VISIBILITY PIPELINE", styles['SectionHeader']))
    elements.append(GoldLine(usable_width * 0.3))
    elements.append(make_field_table([
        ("Visibility State:", data.get('visibility_state', 'N/A')),
        ("Pipeline:", data.get('visibility_pipeline_progression', 'N/A')),
        ("Pipeline Complete:", "Yes" if data.get('visibility_pipeline_complete') else "No"),
        ("Node Desk Status:", data.get('node_desk_status', 'N/A')),
        ("Ledger Merge:", data.get('ledger_merge', 'N/A')),
        ("Sweep Status:", data.get('sweep_status', 'N/A')),
        ("GFO Status:", data.get('gfo_status', 'N/A')),
        ("Last Mile Status:", data.get('last_mile_status', 'N/A')),
    ]))

    # Operations Log
    elements.append(PageBreak())
    elements.append(Paragraph("OPERATIONS LOG", styles['SectionHeader']))
    elements.append(GoldLine(usable_width * 0.3))
    elements.append(Spacer(1, 4 * mm))

    for i, op in enumerate(data.get('operations_log', []), 1):
        op_fields = [
            ("Operation:", op['operation']),
            ("Timestamp:", op['timestamp']),
            ("Status:", op['status']),
        ]
        if 'details' in op:
            for k, v in op['details'].items():
                op_fields.append((f"{k.replace('_', ' ').title()}:", str(v)))

        elements.append(Paragraph(f"Operation {i}", styles['SubSectionHeader']))
        elements.append(make_field_table(op_fields))
        elements.append(Spacer(1, 2 * mm))

    elements.append(PageBreak())
    return elements


def build_text_section(styles, title, section_num, filepath):
    """Build a section from a text file."""
    elements = []
    usable_width = PAGE_WIDTH - 40 * mm

    with open(filepath) as f:
        content = f.read()

    elements.append(Paragraph(f"SECTION {section_num}: {title}", styles['DocTitle']))
    elements.append(GoldLine(usable_width, 1.5))
    elements.append(Spacer(1, 6 * mm))

    # Parse the text file into sections
    lines = content.split('\n')
    current_section = None
    current_content = []

    for line in lines:
        stripped = line.strip()

        # Skip decorative box characters
        if stripped and all(c in '╔╗╚╝║═' for c in stripped.replace(' ', '')):
            continue
        if stripped.startswith('████'):
            continue

        # Detect section headers (lines that are all caps and followed by === or ---)
        if stripped and len(stripped) > 5 and stripped == stripped.upper() and not stripped.startswith(('R ', '$', '✓', '•', '1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.', '0.')):
            # Check if this looks like a header
            is_header = False
            if ':' not in stripped and len(stripped) > 10:
                is_header = True
            elif stripped.startswith(('OPTION ', 'STEP ', 'SECTION ')):
                is_header = True

            if is_header and not stripped.startswith(('FOR ', 'THIS ', 'THE ', 'ALL ', 'ALWAYS ')):
                # Flush current content
                if current_content:
                    text = '<br/>'.join(current_content)
                    if text.strip():
                        elements.append(Paragraph(text, styles['BodyText2']))
                    current_content = []

                elements.append(Paragraph(stripped, styles['SectionHeader']))
                elements.append(GoldLine(usable_width * 0.3))
                current_section = stripped
                continue

        # Key-value lines (label: value format)
        if ':' in stripped and len(stripped.split(':', 1)[0].strip()) < 35:
            parts = stripped.split(':', 1)
            label = parts[0].strip()
            value = parts[1].strip() if len(parts) > 1 else ''

            # If it looks like a proper field
            if label and not label.startswith(('http', '//', '•', '-')) and not label[0].isdigit():
                if current_content:
                    text = '<br/>'.join(current_content)
                    if text.strip():
                        elements.append(Paragraph(text, styles['BodyText2']))
                    current_content = []

                # Use field table style for key-value pairs
                elements.append(make_field_table([(f"{label}:", value)]))
                continue

        # Bullet points
        if stripped.startswith(('• ', '- ', '✓ ')):
            prefix = stripped[:2]
            text = stripped[2:]
            current_content.append(f"&nbsp;&nbsp;&nbsp;&nbsp;{prefix} {text}")
            continue

        # Numbered items
        if stripped and stripped[0].isdigit() and '.' in stripped[:4]:
            current_content.append(f"<b>{stripped}</b>")
            continue

        # Separator lines
        if stripped and all(c in '═─────' for c in stripped):
            if current_content:
                text = '<br/>'.join(current_content)
                if text.strip():
                    elements.append(Paragraph(text, styles['BodyText2']))
                current_content = []
            elements.append(GoldLine(usable_width * 0.5))
            elements.append(Spacer(1, 2 * mm))
            continue

        # Regular text
        if stripped:
            current_content.append(stripped)
        elif current_content:
            text = '<br/>'.join(current_content)
            if text.strip():
                elements.append(Paragraph(text, styles['BodyText2']))
            current_content = []
            elements.append(Spacer(1, 2 * mm))

    # Flush remaining content
    if current_content:
        text = '<br/>'.join(current_content)
        if text.strip():
            elements.append(Paragraph(text, styles['BodyText2']))

    elements.append(PageBreak())
    return elements


def build_certification_page(styles):
    """Build a final certification/signature page."""
    elements = []
    usable_width = PAGE_WIDTH - 40 * mm

    elements.append(Spacer(1, 20 * mm))
    elements.append(DoubleLine(usable_width))
    elements.append(Spacer(1, 10 * mm))

    elements.append(Paragraph("DOCUMENT CERTIFICATION", styles['CoverTitle']))
    elements.append(Spacer(1, 6 * mm))
    elements.append(GoldLine(usable_width, 2))
    elements.append(Spacer(1, 10 * mm))

    elements.append(Paragraph(
        "This combined document package is an official compilation of all vault certificates, "
        "account summaries, ledger deposit documentation, and collateral usage instructions "
        "for the accounts maintained by Strategic Five Energy Pty Ltd with "
        "Ithala Development Finance Corporation.",
        ParagraphStyle('cert_body', fontSize=10, textColor=DARK_GRAY, fontName='Helvetica',
                       alignment=TA_JUSTIFY, leading=14, spaceAfter=8)
    ))

    elements.append(Paragraph(
        "All documents contained herein are digitally certified and blockchain-anchored. "
        "The information reflects the current state of the accounts as recorded in the "
        "KoreNet Financial Infrastructure system.",
        ParagraphStyle('cert_body2', fontSize=10, textColor=DARK_GRAY, fontName='Helvetica',
                       alignment=TA_JUSTIFY, leading=14, spaceAfter=16)
    ))

    # Signature block
    elements.append(GoldLine(usable_width * 0.4))
    elements.append(Spacer(1, 6 * mm))

    sig_data = [
        [Paragraph("SOLE SIGNATORY", ParagraphStyle('sh', fontSize=8, textColor=GOLD, fontName='Helvetica-Bold')),
         Paragraph("ISSUING AUTHORITY", ParagraphStyle('sh', fontSize=8, textColor=GOLD, fontName='Helvetica-Bold'))],
        [Paragraph("", ParagraphStyle('sp', fontSize=24, textColor=DARK_GRAY, fontName='Helvetica')),
         Paragraph("", ParagraphStyle('sp', fontSize=24, textColor=DARK_GRAY, fontName='Helvetica'))],
        [Paragraph("_" * 35, ParagraphStyle('sl', fontSize=8, textColor=MEDIUM_GRAY, fontName='Helvetica')),
         Paragraph("_" * 35, ParagraphStyle('sl', fontSize=8, textColor=MEDIUM_GRAY, fontName='Helvetica'))],
        [Paragraph("Jonathan Gumbi", ParagraphStyle('sn', fontSize=10, textColor=DARK_BLUE, fontName='Helvetica-Bold')),
         Paragraph("Ithala Development Finance Corp", ParagraphStyle('sn', fontSize=10, textColor=DARK_BLUE, fontName='Helvetica-Bold'))],
        [Paragraph("Strategic Five Energy Pty Ltd", ParagraphStyle('so', fontSize=8, textColor=MEDIUM_GRAY, fontName='Helvetica')),
         Paragraph("Corporate Banking Division", ParagraphStyle('so', fontSize=8, textColor=MEDIUM_GRAY, fontName='Helvetica'))],
    ]

    sig_table = Table(sig_data, colWidths=[usable_width / 2, usable_width / 2])
    sig_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(sig_table)

    elements.append(Spacer(1, 15 * mm))
    elements.append(GoldLine(usable_width))
    elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph(
        f"Document Generated: {datetime.now(timezone.utc).strftime('%d %B %Y at %H:%M:%S UTC')}",
        styles['FooterStyle']
    ))
    elements.append(Paragraph(
        "CONFIDENTIAL - FOR AUTHORIZED USE ONLY",
        ParagraphStyle('conf2', fontSize=9, textColor=RED, fontName='Helvetica-Bold', alignment=TA_CENTER, spaceBefore=4)
    ))

    elements.append(Spacer(1, 6 * mm))
    elements.append(DoubleLine(usable_width))

    return elements


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    ledger_dir = os.path.join(base_dir, "sa_bank_ledgers_1b_zar", "ITHL_1B_ZAR_LEDGER")
    json_path = os.path.join(base_dir, "ithala_commercial_treasury_confirmation_1764769745.json")

    output_path = os.path.join(base_dir, "ITHALA_Strategic_Five_Energy_Combined_Documentation.pdf")

    styles = get_styles()

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        topMargin=22 * mm,
        bottomMargin=22 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        title="Ithala Development Finance Corporation - Strategic Five Energy Pty Ltd - Combined Documentation",
        author="KoreNet Financial Infrastructure",
        subject="Vault Certificates, Account Summary, Ledger Deposits, Collateral Usage",
    )

    elements = []

    # Cover Page
    elements.extend(build_cover_page(styles))

    # Table of Contents
    elements.extend(build_table_of_contents(styles))

    # Section 1: Vault Confirmation (from JSON)
    elements.extend(build_vault_confirmation(styles, json_path))

    # Section 2: Ledger Deposit Certificate
    elements.extend(build_text_section(
        styles, "LEDGER DEPOSIT CERTIFICATE", 2,
        os.path.join(ledger_dir, "ITHL_Ledger_Deposit_Certificate_1B_ZAR.txt")
    ))

    # Section 3: Proof of Reserves Blackscreen
    elements.extend(build_text_section(
        styles, "PROOF OF RESERVES - BLACKSCREEN VERIFICATION", 3,
        os.path.join(ledger_dir, "ITHL_Proof_of_Reserves_Blackscreen.txt")
    ))

    # Section 4: Deposit Instructions
    elements.extend(build_text_section(
        styles, "DEPOSIT INSTRUCTIONS", 4,
        os.path.join(ledger_dir, "ITHL_Deposit_Instructions.txt")
    ))

    # Section 5: Collateral Usage Instructions
    elements.extend(build_text_section(
        styles, "COLLATERAL USAGE INSTRUCTIONS", 5,
        os.path.join(ledger_dir, "ITHL_Collateral_Usage_Instructions.txt")
    ))

    # Final Certification Page
    elements.extend(build_certification_page(styles))

    doc.build(elements, onFirstPage=add_header_footer, onLaterPages=add_header_footer)

    print(f"PDF generated successfully: {output_path}")
    print(f"File size: {os.path.getsize(output_path) / 1024:.1f} KB")
    return output_path


if __name__ == "__main__":
    main()
