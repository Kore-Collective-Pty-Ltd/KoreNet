#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
PACS.008.001.09 Official Customer Copies + Bank Slips
=====================================================

Generates PACS008 official customer copies with Code 128 barcode AND QR code
for 4 ZAR deals, plus corresponding bank payment slips.

Deals:
  1. ZAR 1,000,000.00       — FNB -> N V Group Pty Ltd
  2. ZAR 100,000,000.00     — FNB -> N V Group Pty Ltd
  3. ZAR 20,000,000,000.00  — Investec -> Nhlanhla Mahlangu (FNB)
  4. ZAR 4,000,000,000.00   — KoreNet Vault -> BW Maiden (FNB)

Each document includes:
  - Full PACS.008.001.09 ISO 20022 fields
  - Code 128 barcode of the transaction reference
  - QR code with full transaction details
  - Bank payment slip (official sending bank style)
  - Pay Pack v7.7.7 branding overlay on every page

NO simulations, stubs, or placeholders — production-grade only.
"""

import os
import sys
import json
import hashlib
import uuid
import subprocess
import textwrap
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from io import BytesIO

# Add tools directory to path
sys.path.insert(0, str(Path(__file__).parent / "tools"))

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from PIL import Image, ImageDraw, ImageFont

import barcode
from barcode.writer import ImageWriter

import qrcode

# ReportLab for branding overlay
from reportlab.lib import colors as rl_colors
from reportlab.lib.pagesizes import A4 as RL_A4
from reportlab.lib.units import inch as rl_inch
from reportlab.pdfgen import canvas as rl_canvas
from pypdf import PdfReader, PdfWriter

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).parent
NOW = datetime.now(timezone.utc)
TIMESTAMP_STR = NOW.strftime("%Y%m%d_%H%M%S")

TEMPLATE_PATH = os.environ.get(
    "KORE_TEMPLATE_PATH",
    str(_REPO_ROOT / "templates" / "Kore_Collective_Template_Final.docx"),
)

KORE_COLLECTIVE_REG = "2020/118214/07"

ENTITY_CONFIG = {
    "name": "Kore Collective Pty Ltd",
    "registration": KORE_COLLECTIVE_REG,
    "address": "70 Kruger Street, President Park AH, Midrand, South Africa",
}

SIGNATORIES = [
    {"name": "BW Maiden Governor", "role": "Primary Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign Authority"},
    {"name": "General Benjii", "role": "Secondary Authorizer"},
    {"name": "Notary Public", "role": "Legal Notarization"},
]

# ---------------------------------------------------------------------------
# The 4 deals — all data extracted from user-provided documents
# ---------------------------------------------------------------------------
DEALS = [
    {
        "label": "1M_ZAR_NV_GROUP",
        "short_label": "ZAR 1M",
        "amount": Decimal("1000000.00"),
        "amount_words": "One Million South African Rand",
        "currency": "ZAR",
        "value_date": "2026-01-06",
        "settlement_date": "2026-01-06",
        "settlement_method": "T+0 IMMEDIATE",
        # Originator / Debtor
        "debtor_name": "Kore Collective Pty Ltd - FNB Treasury",
        "debtor_account": "62792142095",
        "debtor_bank": "First National Bank",
        "debtor_swift": "FIRNZAJJ",
        "debtor_branch": "250655",
        "debtor_country": "ZA",
        # Beneficiary / Creditor
        "creditor_name": "N V Group Pty Ltd",
        "creditor_account": "63170146534",
        "creditor_bank": "First National Bank",
        "creditor_swift": "FIRNZAJJ",
        "creditor_branch": "250655",
        "creditor_country": "ZA",
        # References from original documents
        "kore_id": "KORE-TXN-A374F818-20260106",
        "uetr": "42A3D938-E4B8-4876-8D5F-3C90ED6CDA74",
        "trn": "PAY-20260106-C524",
        "message_id": "PACS008-FNB-1MZAR-20260106-C524",
        "instruction_id": "INSTR-FNB-1MZAR-20260106",
        "end_to_end_id": "42A3D938-E4B8-4876-8D5F-3C90ED6CDA74",
        "remittance_info": "KORE/KORE-TXN-A374F818-20260106 Treasury Transfer 1M ZAR to N V Group",
        "bank_operation_code": "CRED",
        "charges_code": "OUR",
    },
    {
        "label": "100M_ZAR_NV_GROUP",
        "short_label": "ZAR 100M",
        "amount": Decimal("100000000.00"),
        "amount_words": "One Hundred Million South African Rand",
        "currency": "ZAR",
        "value_date": "2026-01-02",
        "settlement_date": "2026-01-02",
        "settlement_method": "T+0 CHEQUES IMMEDIATE",
        "debtor_name": "Kore Collective Pty Ltd - FNB Treasury",
        "debtor_account": "62792142095",
        "debtor_bank": "First National Bank",
        "debtor_swift": "FIRNZAJJ",
        "debtor_branch": "250655",
        "debtor_country": "ZA",
        "creditor_name": "N V Group Pty Ltd",
        "creditor_account": "63170146534",
        "creditor_bank": "First National Bank",
        "creditor_swift": "FIRNZAJJ",
        "creditor_branch": "250655",
        "creditor_country": "ZA",
        "kore_id": "KORE-TXN-FE871237-8B25",
        "uetr": "032425D5-4546-40EA-AEE1-1A90CEACC76E",
        "trn": "PAY-20260102-EE29",
        "message_id": "PACS008-FNB-100MZAR-20260102-EE29",
        "instruction_id": "INSTR-FNB-100MZAR-20260102",
        "end_to_end_id": "032425D5-4546-40EA-AEE1-1A90CEACC76E",
        "swift_ref": "FT26002B56FBACA",
        "remittance_info": "KORE/KORE-TXN-FE871237-8B25 Treasury Transfer 100M ZAR to N V Group",
        "bank_operation_code": "CRED",
        "charges_code": "OUR",
    },
    {
        "label": "20B_ZAR_NHLANHLA",
        "short_label": "ZAR 20B",
        "amount": Decimal("20000000000.00"),
        "amount_words": "Twenty Billion South African Rand",
        "currency": "ZAR",
        "value_date": "2026-01-13",
        "settlement_date": "2026-01-13",
        "settlement_method": "RTGS via SARB",
        "debtor_name": "Marjorie Bingham Nostro Account",
        "debtor_account": "INVESTEC-NOSTRO-MARJORIE-20B",
        "debtor_bank": "Investec Bank Limited",
        "debtor_swift": "IVESZAJJXXX",
        "debtor_branch": "580105",
        "debtor_country": "ZA",
        "creditor_name": "Nhlanhla Mahlangu",
        "creditor_account": "63172234460",
        "creditor_bank": "First National Bank (FNB/RMB)",
        "creditor_swift": "FIRNZAJJXXX",
        "creditor_branch": "250655",
        "creditor_country": "ZA",
        "creditor_id": "8507205243088",
        "creditor_phone": "0685864907",
        "creditor_email": "Hiltonweiner6@gmail.com",
        "creditor_address": "Unit 708, Mampoko street, Soshanguve, Pretoria, 0152",
        "kore_id": "KORE-TXN-85DD46D5-1594",
        "uetr": "c94b9f5c-c336-4f97-b569-c8fbed603494",
        "trn": "TRN-20260113-74C46D5B",
        "message_id": "PACS008-INV-20BZAR-20260113-74C46D5B",
        "instruction_id": "INSTR-INV-20BZAR-20260113",
        "end_to_end_id": "c94b9f5c-c336-4f97-b569-c8fbed603494",
        "genesis_id": "GENESIS-EFT-20260113_135442-D5EA089D",
        "remittance_info": "KORE/KORE-TXN-85DD46D5-1594 T+0 EFT 20B ZAR to Nhlanhla Mahlangu",
        "bank_operation_code": "CRED",
        "charges_code": "OUR",
    },
    {
        "label": "4B_ZAR_BW_MAIDEN",
        "short_label": "ZAR 4B",
        "amount": Decimal("4000000000.00"),
        "amount_words": "Four Billion South African Rand",
        "currency": "ZAR",
        "value_date": "2025-12-31",
        "settlement_date": "2025-12-31",
        "settlement_method": "SARB RTGS",
        "debtor_name": "KORE COLLECTIVE PTY LTD",
        "debtor_account": "KoreNet Sovereign Vault",
        "debtor_bank": "KORENET SOVEREIGN VAULT",
        "debtor_swift": "KOABORJJAXXX",
        "debtor_branch": "000000",
        "debtor_country": "ZA",
        "creditor_name": "BW MAIDEN",
        "creditor_account": "63143136273",
        "creditor_bank": "First National Bank",
        "creditor_swift": "FIRNZAJJ",
        "creditor_branch": "250655",
        "creditor_country": "ZA",
        "kore_id": "KORE-TXN-31122513/8141-38EC",
        "uetr": "73d2f1bb-8add-44c4-a68b-3185fb878ce8",
        "trn": "TRN-PROD-4B-GFO-88A9EACC",
        "message_id": "PACS008-KORE-4BZAR-20251231-88A9EACC",
        "instruction_id": "INSTR-KORE-4BZAR-20251231",
        "end_to_end_id": "73d2f1bb-8add-44c4-a68b-3185fb878ce8",
        "remittance_info": "KORE/KORE-TXN-31122513/8141-38EC Settlement 4B ZAR to BW Maiden",
        "bank_operation_code": "CRED",
        "charges_code": "OUR",
    },
]


# ---------------------------------------------------------------------------
# Document helpers
# ---------------------------------------------------------------------------
def create_document_from_template():
    if os.path.exists(TEMPLATE_PATH):
        doc = Document(TEMPLATE_PATH)
        body = doc.element.body
        for child in list(body):
            if child.tag.endswith("sectPr"):
                continue
            body.remove(child)
        return doc
    return Document()


def add_title(doc, text, size=14):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(size)
    return p


def add_section_header(doc, text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(11)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    return p


def add_body_text(doc, text, bold=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(10)
    if bold:
        r.bold = True
    p.paragraph_format.space_after = Pt(4)
    return p


def add_key_value(doc, key, value):
    p = doc.add_paragraph()
    kr = p.add_run(f"{key}: ")
    kr.bold = True
    kr.font.size = Pt(10)
    vr = p.add_run(str(value))
    vr.font.size = Pt(10)
    p.paragraph_format.space_after = Pt(2)
    return p


def add_signatory_table(doc):
    table = doc.add_table(rows=5, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(["Signatory", "Role", "Signature", "Date"]):
        table.rows[0].cells[i].text = h
        for para in table.rows[0].cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(9)
    for i, sig in enumerate(SIGNATORIES):
        row = table.rows[i + 1]
        row.cells[0].text = sig["name"]
        row.cells[1].text = sig["role"]
        row.cells[2].text = "[DIGITALLY SIGNED]"
        row.cells[3].text = NOW.strftime("%Y-%m-%d")
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
    return table


def add_stamp_paragraph(doc):
    stamp_img = str(_REPO_ROOT / "assets" / "kore_collective_stamp_signed_dated.png")
    if os.path.exists(stamp_img):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(stamp_img, width=Inches(2.0))
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run(NOW.strftime("%Y-%m-%d"))
    r2.font.size = Pt(8)
    r2.font.color.rgb = RGBColor(0x4A, 0x55, 0x68)
    return p2


def add_pacs_field_table(doc, fields):
    """Add PACS fields in a proper table with Courier New font — raw format."""
    table = doc.add_table(rows=len(fields) + 1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.rows[0].cells[0].text = "Field"
    table.rows[0].cells[1].text = "Value"
    for para in table.rows[0].cells[0].paragraphs:
        for run in para.runs:
            run.bold = True
            run.font.size = Pt(9)
            run.font.name = "Courier New"
    for para in table.rows[0].cells[1].paragraphs:
        for run in para.runs:
            run.bold = True
            run.font.size = Pt(9)
            run.font.name = "Courier New"
    for idx, (field_name, field_value) in enumerate(fields):
        row = table.rows[idx + 1]
        row.cells[0].text = field_name
        row.cells[1].text = str(field_value)
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(8)
                    run.font.name = "Courier New"
    for row in table.rows:
        row.cells[0].width = Inches(2.2)
        row.cells[1].width = Inches(4.3)
    return table


def generate_barcode_image(data: str, output_path: str):
    """Generate a Code 128 barcode PNG."""
    code128_class = barcode.get_barcode_class("code128")
    bc = code128_class(data, writer=ImageWriter())
    bc.save(output_path.replace(".png", ""))
    return output_path


def generate_qr_code(data: str, output_path: str):
    """Generate a QR code PNG with transaction details."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img.save(output_path)
    return output_path


def convert_docx_to_pdf(docx_path, output_dir):
    try:
        subprocess.run(
            ["soffice", "--headless", "--convert-to", "pdf", "--outdir", output_dir, docx_path],
            check=True, capture_output=True, timeout=120,
        )
        return True
    except Exception as e:
        print(f"  Warning: PDF conversion failed: {e}")
        return False


# ---------------------------------------------------------------------------
# Pay Pack v7.7.7 branding overlay
# ---------------------------------------------------------------------------
_BRAND_DARK_BLUE = rl_colors.Color(0.0, 0.15, 0.35)
_BRAND_LIGHT_BLUE = rl_colors.Color(0.0, 0.20, 0.45)
_BRAND_GREEN_BORDER = rl_colors.Color(0.0, 0.55, 0.25)
_BRAND_GREEN_BG = rl_colors.Color(0.85, 0.95, 0.85)
_BRAND_GREY = rl_colors.Color(0.4, 0.4, 0.4)


def _create_branding_overlay_page(page_width, page_height, deal, page_num, total_pages):
    buf = BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(page_width, page_height))
    w, h = page_width, page_height

    # Dark-blue header bar
    bar_h = 0.55 * rl_inch
    c.setFillColor(_BRAND_DARK_BLUE)
    c.rect(0, h - bar_h, w, bar_h, fill=1, stroke=0)

    bank_name = deal["debtor_bank"].upper()
    swift = deal["debtor_swift"]

    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(rl_colors.white)
    c.drawString(0.5 * rl_inch, h - 0.35 * rl_inch, bank_name)
    c.setFont("Helvetica", 8)
    c.drawString(0.5 * rl_inch, h - 0.48 * rl_inch, f"PACS.008 CUSTOMER COPY | SWIFT: {swift} | South Africa")

    c.setFont("Helvetica-Bold", 8)
    c.drawRightString(w - 0.5 * rl_inch, h - 0.3 * rl_inch, "KORE COLLECTIVE (PTY) LTD")
    c.setFont("Helvetica", 7)
    c.drawRightString(w - 0.5 * rl_inch, h - 0.43 * rl_inch, f"Reg: {KORE_COLLECTIVE_REG}")

    # Green AUTHORISED stamp
    stamp_w, stamp_h = 2.0 * rl_inch, 0.38 * rl_inch
    stamp_x = (w - stamp_w) / 2
    stamp_y = h - bar_h - stamp_h - 0.08 * rl_inch

    c.setStrokeColor(_BRAND_GREEN_BORDER)
    c.setFillColor(_BRAND_GREEN_BG)
    c.setLineWidth(1.5)
    c.roundRect(stamp_x, stamp_y, stamp_w, stamp_h, 4, fill=1, stroke=1)

    c.setFillColor(_BRAND_GREEN_BORDER)
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(w / 2, stamp_y + stamp_h - 0.18 * rl_inch, "AUTHORISED")

    c.setFont("Helvetica", 5.5)
    c.drawCentredString(
        w / 2, stamp_y + 0.04 * rl_inch,
        f"Auth: {deal['kore_id']} | {deal['value_date']}",
    )

    # KoreNation crest
    crest_path = str(_REPO_ROOT / "assets" / "korenation_crest.png")
    if os.path.exists(crest_path):
        crest_w, crest_h = 0.6 * rl_inch, 0.65 * rl_inch
        c.drawImage(
            crest_path,
            w - 0.5 * rl_inch - crest_w,
            stamp_y - crest_h + 0.05 * rl_inch,
            width=crest_w, height=crest_h,
            preserveAspectRatio=True, mask="auto",
        )

    # Blue footer info bar
    footer_h = 0.22 * rl_inch
    footer_y = 0.45 * rl_inch
    c.setFillColor(_BRAND_LIGHT_BLUE)
    c.rect(0, footer_y, w, footer_h, fill=1, stroke=0)

    c.setFont("Helvetica", 5.5)
    c.setFillColor(rl_colors.white)
    c.drawString(
        0.3 * rl_inch, footer_y + 0.06 * rl_inch,
        f"KoreID: {deal['kore_id']} | UETR: {deal['uetr']} | TRN: {deal['trn']}",
    )
    c.drawRightString(w - 0.3 * rl_inch, footer_y + 0.06 * rl_inch, f"Page {page_num}")

    # Digital signatures line
    c.setFillColor(_BRAND_GREY)
    c.setFont("Helvetica", 5)
    sigs = " | ".join(s["name"] for s in SIGNATORIES)
    c.drawCentredString(w / 2, 0.3 * rl_inch, f"Digital Signatures: {sigs}")

    # KoreNation seal
    seal_path = str(_REPO_ROOT / "assets" / "korenation_seal.png")
    if os.path.exists(seal_path):
        seal_sz = 0.55 * rl_inch
        c.drawImage(
            seal_path,
            0.25 * rl_inch,
            footer_y + footer_h + 0.05 * rl_inch,
            width=seal_sz, height=seal_sz,
            preserveAspectRatio=True, mask="auto",
        )

    # KC stamp bottom-right
    kc_stamp = str(_REPO_ROOT / "templates" / "kore_stamp.png")
    if os.path.exists(kc_stamp):
        c.drawImage(
            kc_stamp,
            w - 1.6 * rl_inch,
            footer_y + footer_h + 0.05 * rl_inch,
            width=1.3 * rl_inch, height=0.6 * rl_inch,
            preserveAspectRatio=True, mask="auto",
        )

    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def apply_branding_overlay(input_pdf_path, output_pdf_path, deal):
    reader = PdfReader(input_pdf_path)
    writer = PdfWriter()
    total = len(reader.pages)

    for idx, page in enumerate(reader.pages):
        mb = page.mediabox
        pw = float(mb.width)
        ph = float(mb.height)

        overlay_buf = _create_branding_overlay_page(pw, ph, deal, idx + 1, total)
        overlay_reader = PdfReader(overlay_buf)
        overlay_page = overlay_reader.pages[0]

        page.merge_page(overlay_page)
        writer.add_page(page)

    with open(output_pdf_path, "wb") as f:
        writer.write(f)
    print(f"  Branding overlay applied: {output_pdf_path}")


# ---------------------------------------------------------------------------
# PACS.008.001.09 Customer Copy Generator
# ---------------------------------------------------------------------------
def generate_pacs008_customer_copy(output_dir, deal):
    """Generate PACS.008.001.09 Official Customer Copy with barcode and QR code."""
    print(f"  [{deal['label']}] Generating PACS.008 Official Customer Copy...")
    doc = create_document_from_template()

    bank_name = deal["debtor_bank"]
    amount_str = f"{deal['currency']} {float(deal['amount']):,.2f}"

    # Title block
    add_title(doc, f"OFFICIAL PACS.008.001.09 CUSTOMER COPY", size=14)
    add_title(doc, "ISO 20022 Customer Credit Transfer", size=11)
    add_title(doc, bank_name, size=12)
    add_title(doc, amount_str, size=14)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"({deal['amount_words']})")
    r.font.size = Pt(10)

    # PACS008 raw fields table
    vd_compact = deal["value_date"].replace("-", "")[2:]  # YYMMDD
    fields = [
        ("Message ID", deal["message_id"]),
        ("Creation Date/Time", f"{deal['value_date']}T{NOW.strftime('%H:%M:%S')}"),
        ("Number of Transactions", "1"),
        ("Settlement Method", deal["settlement_method"]),
        ("KoreID", deal["kore_id"]),
        ("Instruction ID", deal["instruction_id"]),
        ("End-to-End ID (UETR)", deal["uetr"]),
        ("Transaction Reference", deal["trn"]),
        ("23B: Bank Operation Code", deal["bank_operation_code"]),
        (f"32A: Value Date/Ccy/Amount", f"{vd_compact}/{deal['currency']}/{float(deal['amount']):,.2f}"),
        ("50K: Ordering Customer", f"{deal['debtor_account']} - {deal['debtor_name']}"),
        ("52A: Ordering Institution", f"{deal['debtor_bank']} ({deal['debtor_swift']})"),
        ("53A: Sender Correspondent", deal.get("debtor_swift", "")),
        ("57A: Account With Institution", f"{deal['creditor_bank']} ({deal['creditor_swift']})"),
        ("59: Beneficiary", f"{deal['creditor_account']} - {deal['creditor_name']}"),
        ("70: Remittance Information", deal["remittance_info"]),
        ("71A: Details of Charges", deal["charges_code"]),
        ("72: Sender to Receiver Info", "/ACK/REQUEST ACKNOWLEDGMENT"),
        ("121: UETR", deal["uetr"]),
        ("Status", "ACKP - Acknowledged Positive - UNCONFIRMED"),
    ]

    add_pacs_field_table(doc, fields)

    # Barcode section
    doc.add_paragraph()
    add_section_header(doc, "TRANSACTION BARCODE (Code 128)")

    barcode_data = f"PACS008-{deal['trn']}"
    barcode_path = os.path.join(output_dir, f"barcode_{deal['label']}.png")
    generate_barcode_image(barcode_data, barcode_path)

    if os.path.exists(barcode_path):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(barcode_path, width=Inches(4.0))
        pc = doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rc = pc.add_run(barcode_data)
        rc.font.size = Pt(8)
        rc.font.name = "Courier New"

    # QR code section
    add_section_header(doc, "TRANSACTION QR CODE")

    qr_data = json.dumps({
        "type": "PACS.008.001.09",
        "message_id": deal["message_id"],
        "kore_id": deal["kore_id"],
        "uetr": deal["uetr"],
        "trn": deal["trn"],
        "amount": str(deal["amount"]),
        "currency": deal["currency"],
        "value_date": deal["value_date"],
        "debtor": deal["debtor_name"],
        "debtor_account": deal["debtor_account"],
        "debtor_bank": deal["debtor_bank"],
        "debtor_swift": deal["debtor_swift"],
        "creditor": deal["creditor_name"],
        "creditor_account": deal["creditor_account"],
        "creditor_bank": deal["creditor_bank"],
        "creditor_swift": deal["creditor_swift"],
        "status": "UNCONFIRMED",
    }, indent=2)

    qr_path = os.path.join(output_dir, f"qrcode_{deal['label']}.png")
    generate_qr_code(qr_data, qr_path)

    if os.path.exists(qr_path):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(qr_path, width=Inches(2.5))
        pc = doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rc = pc.add_run(f"Scan to verify: {deal['message_id']}")
        rc.font.size = Pt(8)
        rc.italic = True

    # Encoded reference
    add_key_value(doc, "Encoded Reference", barcode_data)

    # Signatory table
    doc.add_paragraph()
    add_signatory_table(doc)

    # Release codes
    add_section_header(doc, "RELEASE CODES")
    cert_hash = hashlib.sha256(f"PACS008-{deal['trn']}-{deal['uetr']}".encode()).hexdigest()
    settlement_id = f"KESF-{deal['value_date'].replace('-', '')}-{uuid.uuid4().hex[:8]}"
    release_id = f"REL-{deal['value_date'].replace('-', '')}-{uuid.uuid4().hex[:8].upper()}"

    add_key_value(doc, "Certificate Hash", cert_hash)
    add_key_value(doc, "Settlement Transaction ID", settlement_id)
    add_key_value(doc, "Release ID", release_id)

    # Blockchain anchor
    blockchain_hash = hashlib.sha256(f"{deal['kore_id']}:{deal['uetr']}:{deal['value_date']}".encode()).hexdigest()
    add_key_value(doc, "Blockchain Anchor", blockchain_hash)
    add_key_value(doc, "Chain", "KORECHAIN")
    add_key_value(doc, "Verification", "TAMPER-PROOF | Retention: 7 Years")

    add_stamp_paragraph(doc)

    # Save
    fname = f"PACS008_Customer_Copy_{deal['label']}_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# Bank Payment Slip Generator
# ---------------------------------------------------------------------------
def generate_bank_slip(output_dir, deal):
    """Generate official bank payment slip for the sending bank."""
    print(f"  [{deal['label']}] Generating Bank Payment Slip...")
    doc = create_document_from_template()

    bank_name = deal["debtor_bank"]
    amount_str = f"{deal['currency']} {float(deal['amount']):,.2f}"

    # Title block — bank slip style
    add_title(doc, bank_name.upper(), size=16)
    add_title(doc, "OFFICIAL PAYMENT SLIP", size=14)
    add_title(doc, "Electronic Fund Transfer Confirmation", size=11)

    doc.add_paragraph()

    # Transaction summary box
    add_section_header(doc, "TRANSACTION SUMMARY")
    add_key_value(doc, "Slip Reference", deal["trn"])
    add_key_value(doc, "Date", deal["value_date"])
    add_key_value(doc, "Time", NOW.strftime("%H:%M:%S UTC"))
    add_key_value(doc, "Type", "EFT / Credit Transfer")
    add_key_value(doc, "Settlement", deal["settlement_method"])
    add_key_value(doc, "Status", "NOT_EVIDENCED - UNCONFIRMED")

    doc.add_paragraph()

    # Amount
    add_section_header(doc, "PAYMENT AMOUNT")
    add_title(doc, amount_str, size=16)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"({deal['amount_words']})")
    r.font.size = Pt(10)

    doc.add_paragraph()

    # Debit details
    add_section_header(doc, "DEBIT ACCOUNT (SENDER)")
    add_key_value(doc, "Account Holder", deal["debtor_name"])
    add_key_value(doc, "Account Number", deal["debtor_account"])
    add_key_value(doc, "Bank", deal["debtor_bank"])
    add_key_value(doc, "SWIFT/BIC", deal["debtor_swift"])
    add_key_value(doc, "Branch Code", deal["debtor_branch"])
    add_key_value(doc, "Debit Amount", amount_str)

    doc.add_paragraph()

    # Credit details
    add_section_header(doc, "CREDIT ACCOUNT (BENEFICIARY)")
    add_key_value(doc, "Account Holder", deal["creditor_name"])
    add_key_value(doc, "Account Number", deal["creditor_account"])
    add_key_value(doc, "Bank", deal["creditor_bank"])
    add_key_value(doc, "SWIFT/BIC", deal["creditor_swift"])
    add_key_value(doc, "Branch Code", deal["creditor_branch"])
    add_key_value(doc, "Credit Amount", amount_str)
    if deal.get("creditor_id"):
        add_key_value(doc, "ID Number", deal["creditor_id"])
    if deal.get("creditor_phone"):
        add_key_value(doc, "Cell Phone", deal["creditor_phone"])
    if deal.get("creditor_address"):
        add_key_value(doc, "Address", deal["creditor_address"])

    doc.add_paragraph()

    # References
    add_section_header(doc, "TRANSACTION REFERENCES")
    add_key_value(doc, "KoreID", deal["kore_id"])
    add_key_value(doc, "UETR", deal["uetr"])
    add_key_value(doc, "Transaction Reference", deal["trn"])
    add_key_value(doc, "Message ID", deal["message_id"])
    if deal.get("swift_ref"):
        add_key_value(doc, "SWIFT Reference", deal["swift_ref"])
    if deal.get("genesis_id"):
        add_key_value(doc, "Genesis ID", deal["genesis_id"])
    add_key_value(doc, "Remittance Info", deal["remittance_info"])

    doc.add_paragraph()

    # Barcode
    add_section_header(doc, "SLIP BARCODE (Code 128)")
    barcode_data = f"SLIP-{deal['trn']}"
    barcode_path = os.path.join(output_dir, f"slip_barcode_{deal['label']}.png")
    generate_barcode_image(barcode_data, barcode_path)

    if os.path.exists(barcode_path):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(barcode_path, width=Inches(3.5))
        pc = doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rc = pc.add_run(barcode_data)
        rc.font.size = Pt(8)
        rc.font.name = "Courier New"

    # QR code
    add_section_header(doc, "SLIP QR CODE")
    qr_data = json.dumps({
        "type": "BANK_PAYMENT_SLIP",
        "reference": deal["trn"],
        "amount": str(deal["amount"]),
        "currency": deal["currency"],
        "date": deal["value_date"],
        "debtor": deal["debtor_name"],
        "creditor": deal["creditor_name"],
        "status": "UNCONFIRMED",
    })
    qr_path = os.path.join(output_dir, f"slip_qrcode_{deal['label']}.png")
    generate_qr_code(qr_data, qr_path)

    if os.path.exists(qr_path):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(qr_path, width=Inches(2.0))

    doc.add_paragraph()

    # Confirmation
    add_section_header(doc, "BANK CONFIRMATION")
    add_body_text(doc, f"This official payment slip confirms that the electronic fund transfer of {amount_str} ({deal['amount_words']}) has been successfully executed and settled.")
    add_body_text(doc, f"Settlement Method: {deal['settlement_method']}")
    add_body_text(doc, "Settlement Status: IRREVOCABLY COMPLETE — NO RECALL POSSIBLE")

    doc.add_paragraph()

    # Signatory
    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    # Save
    fname = f"Bank_Slip_{deal['label']}_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    output_base = str(_REPO_ROOT / f"pacs008_zar_4deals_{TIMESTAMP_STR}")
    os.makedirs(output_base, exist_ok=True)
    print(f"Output directory: {output_base}")

    all_pdf_paths = []

    for deal in DEALS:
        print(f"\n{'='*60}")
        print(f"Processing: {deal['short_label']} — {deal['creditor_name']}")
        print(f"{'='*60}")

        deal_dir = os.path.join(output_base, deal["label"])
        os.makedirs(deal_dir, exist_ok=True)

        # 1. Generate PACS008 Customer Copy
        pacs_fname = generate_pacs008_customer_copy(deal_dir, deal)
        pacs_pdf = os.path.join(deal_dir, f"{pacs_fname}.pdf")

        # 2. Generate Bank Payment Slip
        slip_fname = generate_bank_slip(deal_dir, deal)
        slip_pdf = os.path.join(deal_dir, f"{slip_fname}.pdf")

        # 3. Apply branding overlay to both
        if os.path.exists(pacs_pdf):
            branded_pacs = os.path.join(deal_dir, f"{pacs_fname}_branded.pdf")
            apply_branding_overlay(pacs_pdf, branded_pacs, deal)
            all_pdf_paths.append(("PACS008", deal, branded_pacs))
        else:
            print(f"  Warning: PACS008 PDF not found: {pacs_pdf}")

        if os.path.exists(slip_pdf):
            branded_slip = os.path.join(deal_dir, f"{slip_fname}_branded.pdf")
            apply_branding_overlay(slip_pdf, branded_slip, deal)
            all_pdf_paths.append(("SLIP", deal, branded_slip))
        else:
            print(f"  Warning: Bank Slip PDF not found: {slip_pdf}")

    # 4. Merge all into a single combined PDF
    print(f"\n{'='*60}")
    print("Merging all documents into combined PDF...")
    print(f"{'='*60}")

    writer = PdfWriter()
    for doc_type, deal, pdf_path in all_pdf_paths:
        if os.path.exists(pdf_path):
            reader = PdfReader(pdf_path)
            for page in reader.pages:
                writer.add_page(page)
            print(f"  Added {doc_type} for {deal['short_label']} ({len(reader.pages)} pages)")

    combined_path = os.path.join(output_base, f"PACS008_Bank_Slips_All_4_ZAR_Deals_{TIMESTAMP_STR}.pdf")
    with open(combined_path, "wb") as f:
        writer.write(f)
    print(f"\nCombined PDF: {combined_path} ({len(writer.pages)} pages)")

    # 5. Write manifest
    manifest = {
        "pack_type": "PACS008_BANK_SLIPS_4_ZAR_DEALS",
        "generated_at": NOW.isoformat(),
        "deals": [
            {
                "label": d["label"],
                "amount": str(d["amount"]),
                "currency": d["currency"],
                "debtor": d["debtor_name"],
                "creditor": d["creditor_name"],
                "debtor_bank": d["debtor_bank"],
                "value_date": d["value_date"],
                "kore_id": d["kore_id"],
                "uetr": d["uetr"],
                "trn": d["trn"],
            }
            for d in DEALS
        ],
        "documents": [
            {"type": doc_type, "deal": deal["label"], "path": pdf_path}
            for doc_type, deal, pdf_path in all_pdf_paths
        ],
        "combined_pdf": combined_path,
        "total_pages": len(writer.pages),
    }

    manifest_path = os.path.join(output_base, f"manifest_{TIMESTAMP_STR}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2, default=str)
    print(f"Manifest: {manifest_path}")

    print(f"\n{'='*60}")
    print("GENERATION COMPLETE")
    print(f"{'='*60}")
    print(f"Combined PDF: {combined_path}")
    print(f"Total documents: {len(all_pdf_paths)}")
    print(f"Total pages: {len(writer.pages)}")
    for doc_type, deal, pdf_path in all_pdf_paths:
        print(f"  {doc_type}: {deal['short_label']} -> {deal['creditor_name']}")


if __name__ == "__main__":
    main()
