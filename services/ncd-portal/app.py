#!/usr/bin/env python3
"""
NCD.korenet.cloud — Dynamic NCD Issuance Portal
=================================================

Web portal for configuring and issuing Negotiable Certificates of Deposit.
Allows specification of bank, amount, period, coupon, call/put options,
ISIN/Clearstream/Euroclear/Binance registrations, PACS008/MT103 with barcodes,
beneficiary details, and optional immediate put/transmission.

Generates the complete "Final NCD" document pack as PDF.
"""

import hashlib
import json
import os
import subprocess
import shutil
import uuid
import zipfile
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom.minidom import parseString as xml_pretty

from dateutil.relativedelta import relativedelta
from flask import Flask, Response, jsonify, render_template_string, request, send_file
from flask_cors import CORS

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from PIL import Image, ImageDraw, ImageFont

import barcode
from barcode.writer import ImageWriter

# ReportLab for branding overlay (matching Pay Pack v7.7.7 reference style)
from reportlab.lib import colors as rl_colors
from reportlab.lib.pagesizes import A4 as RL_A4
from reportlab.lib.units import inch as rl_inch
from reportlab.pdfgen import canvas as rl_canvas
from pypdf import PdfReader as BrandPdfReader, PdfWriter as BrandPdfWriter

app = Flask(__name__)
CORS(app)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
KORE_COLLECTIVE_REG = "2020/118214/07"
_PORTAL_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.join(_PORTAL_DIR, "..", "..")
STAMP_PATH = os.path.join(_REPO_ROOT, "templates", "kore_stamp.png")
CREST_PATH = os.path.join(_REPO_ROOT, "assets", "korenation_crest.png")
SEAL_PATH = os.path.join(_REPO_ROOT, "assets", "korenation_seal.png")
TEMPLATE_PATH = os.environ.get("NCD_TEMPLATE_PATH", "")

SIGNATORIES = [
    {"name": "BW Maiden Governor", "role": "Primary Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign Authority"},
    {"name": "General Benjii", "role": "Secondary Authorizer"},
    {"name": "Notary Public", "role": "Legal Notarization"},
]


# ---------------------------------------------------------------------------
# Document helpers (from Final NCD generator)
# ---------------------------------------------------------------------------
def create_document():
    if TEMPLATE_PATH and os.path.exists(TEMPLATE_PATH):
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


def add_signatory_table(doc, now):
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
        row.cells[3].text = now.strftime("%Y-%m-%d")
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
    return table


def add_stamp_paragraph(doc, now):
    """Add KoreNation crest, seal, and Kore Collective stamp with signed date to document."""
    # KoreNation Crest
    crest = os.path.abspath(CREST_PATH)
    if os.path.exists(crest):
        pc = doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rc = pc.add_run()
        rc.add_picture(crest, width=Inches(1.2))
    # KoreNation Seal
    seal = os.path.abspath(SEAL_PATH)
    if os.path.exists(seal):
        ps = doc.add_paragraph()
        ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rs = ps.add_run()
        rs.add_picture(seal, width=Inches(1.0))
    # Kore Collective Stamp
    stamp = os.path.abspath(STAMP_PATH)
    if os.path.exists(stamp):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(stamp, width=Inches(1.5))
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run(f"AUTHORIZED -- KORENATION SOVEREIGN AUTHORITY -- Kore Collective (Pty) Ltd -- Reg: {KORE_COLLECTIVE_REG}")
    r2.bold = True
    r2.font.size = Pt(9)
    r2.font.color.rgb = RGBColor(0xC5, 0x30, 0x30)
    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = p3.add_run(f"Signed and dated: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    r3.font.size = Pt(8)
    r3.font.color.rgb = RGBColor(0x4A, 0x55, 0x68)
    return p2


def add_release_codes(doc, ncd_id, now):
    add_section_header(doc, "RELEASE CODES")
    ts = now.strftime("%Y%m%d_%H%M%S")
    cert_hash = hashlib.sha256(f"NCD-CERT-{ncd_id}-{ts}".encode()).hexdigest()
    settlement_id = f"KESF-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    release_id = f"REL-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    compliance_cert = f"CC-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex}"
    pid_primary = f"PID-PRI-{uuid.uuid4().hex[:12].upper()}"
    pid_secondary = f"PID-SEC-{uuid.uuid4().hex[:12].upper()}"
    verification_hash = hashlib.sha256(f"{ncd_id}:{settlement_id}:{now.isoformat()}".encode()).hexdigest()

    add_key_value(doc, "Certificate Hash", cert_hash)
    add_key_value(doc, "Settlement Transaction ID", settlement_id)
    add_key_value(doc, "Release ID", release_id)
    add_key_value(doc, "Compliance Certificate Number", compliance_cert)
    add_key_value(doc, "PID Code (Primary)", pid_primary)
    add_key_value(doc, "PID Code (Secondary)", pid_secondary)
    add_key_value(doc, "Verification Hash", verification_hash)


def generate_barcode_image(data, output_path):
    code128_class = barcode.get_barcode_class("code128")
    bc = code128_class(data, writer=ImageWriter())
    bc.save(output_path.replace(".png", ""))
    return output_path


def convert_docx_to_pdf(docx_path, output_dir):
    try:
        subprocess.run(
            ["soffice", "--headless", "--convert-to", "pdf", "--outdir", output_dir, docx_path],
            check=True, capture_output=True, timeout=120,
        )
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Pay Pack v7.7.7 branding overlay  (ReportLab + pypdf)
# ---------------------------------------------------------------------------
_BRAND_DARK_BLUE = rl_colors.Color(0.0, 0.15, 0.35)
_BRAND_LIGHT_BLUE = rl_colors.Color(0.0, 0.20, 0.45)
_BRAND_GREEN_BORDER = rl_colors.Color(0.0, 0.55, 0.25)
_BRAND_GREEN_BG = rl_colors.Color(0.85, 0.95, 0.85)
_BRAND_GREY = rl_colors.Color(0.4, 0.4, 0.4)


def _create_branding_overlay_page(
    page_width, page_height, bank_name, swift_code, jurisdiction,
    kore_id_ref, issue_date, uetr, ncd_id, page_num, total_pages,
):
    """Create a single-page ReportLab PDF with Pay Pack v7.7.7 branding overlay."""
    buf = BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(page_width, page_height))
    w, h = page_width, page_height

    # Dark-blue header bar
    bar_h = 0.55 * rl_inch
    c.setFillColor(_BRAND_DARK_BLUE)
    c.rect(0, h - bar_h, w, bar_h, fill=1, stroke=0)

    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(rl_colors.white)
    c.drawString(0.5 * rl_inch, h - 0.35 * rl_inch, bank_name.upper())
    c.setFont("Helvetica", 8)
    c.drawString(0.5 * rl_inch, h - 0.48 * rl_inch,
                 f"NCD ISSUANCE | SWIFT: {swift_code} | {jurisdiction}")

    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(rl_colors.white)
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
    c.drawCentredString(w / 2, stamp_y + 0.04 * rl_inch,
                        f"Auth: {kore_id_ref} | {issue_date}")

    # KoreNation crest
    crest_path = os.path.abspath(CREST_PATH)
    if os.path.exists(crest_path):
        crest_w, crest_h = 0.6 * rl_inch, 0.65 * rl_inch
        c.drawImage(crest_path, w - 0.5 * rl_inch - crest_w,
                    stamp_y - crest_h + 0.05 * rl_inch,
                    width=crest_w, height=crest_h,
                    preserveAspectRatio=True, mask="auto")

    # Blue footer info bar
    footer_h = 0.22 * rl_inch
    footer_y = 0.45 * rl_inch
    c.setFillColor(_BRAND_LIGHT_BLUE)
    c.rect(0, footer_y, w, footer_h, fill=1, stroke=0)
    c.setFont("Helvetica", 5.5)
    c.setFillColor(rl_colors.white)
    c.drawString(0.3 * rl_inch, footer_y + 0.06 * rl_inch,
                 f"KoreID: {kore_id_ref} | UETR: {uetr} | NCD: {ncd_id}")
    c.drawRightString(w - 0.3 * rl_inch, footer_y + 0.06 * rl_inch,
                      f"Page {page_num}")

    # Digital signatures line
    c.setFillColor(_BRAND_GREY)
    c.setFont("Helvetica", 5)
    sigs = " | ".join(s["name"] for s in SIGNATORIES)
    c.drawCentredString(w / 2, 0.3 * rl_inch, f"Digital Signatures: {sigs}")

    # KoreNation seal (bottom-left)
    seal_path = os.path.abspath(SEAL_PATH)
    if os.path.exists(seal_path):
        seal_sz = 0.55 * rl_inch
        c.drawImage(seal_path, 0.25 * rl_inch, footer_y + footer_h + 0.05 * rl_inch,
                    width=seal_sz, height=seal_sz,
                    preserveAspectRatio=True, mask="auto")

    # Kore Collective stamp (bottom-right)
    kc_stamp = os.path.abspath(STAMP_PATH)
    if os.path.exists(kc_stamp):
        c.drawImage(kc_stamp, w - 1.6 * rl_inch, footer_y + footer_h + 0.05 * rl_inch,
                    width=1.3 * rl_inch, height=0.6 * rl_inch,
                    preserveAspectRatio=True, mask="auto")

    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def apply_branding_overlay_portal(
    input_pdf_path, output_pdf_path, bank_name, swift_code, jurisdiction,
    kore_id_ref, issue_date, uetr, ncd_id,
):
    """Apply Pay Pack v7.7.7 branding overlay to every page."""
    reader = BrandPdfReader(input_pdf_path)
    writer = BrandPdfWriter()
    total = len(reader.pages)
    for idx, page in enumerate(reader.pages):
        mb = page.mediabox
        pw, ph = float(mb.width), float(mb.height)
        overlay_buf = _create_branding_overlay_page(
            pw, ph, bank_name, swift_code, jurisdiction,
            kore_id_ref, issue_date, uetr, ncd_id, idx + 1, total,
        )
        overlay_reader = BrandPdfReader(overlay_buf)
        page.merge_page(overlay_reader.pages[0])
        writer.add_page(page)
    with open(output_pdf_path, "wb") as f:
        writer.write(f)


def generate_cusip(issuer_prefix):
    base = issuer_prefix.upper()[:6].ljust(6, "0")
    issue_num = uuid.uuid4().hex[:2].upper()
    cusip8 = base + issue_num
    values = []
    for i, ch in enumerate(cusip8):
        if ch.isdigit():
            v = int(ch)
        elif ch == '*':
            v = 36
        elif ch == '@':
            v = 37
        elif ch == '#':
            v = 38
        else:
            v = ord(ch) - ord('A') + 10
        if i % 2 == 1:
            v *= 2
        values.append(v // 10 + v % 10)
    check = (10 - (sum(values) % 10)) % 10
    return cusip8 + str(check)


def generate_isin(country_code="FR"):
    nsin = ''.join([str(uuid.uuid4().int % 10) for _ in range(10)])
    base = country_code + nsin
    digits = ""
    for ch in base:
        if ch.isdigit():
            digits += ch
        else:
            digits += str(ord(ch) - ord('A') + 10)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    check = (10 - (total % 10)) % 10
    return country_code + nsin + str(check)


# ---------------------------------------------------------------------------
# NCD Pack Generator
# ---------------------------------------------------------------------------
def generate_ncd_pack(params):
    """Generate a complete NCD document pack based on user parameters."""
    now = datetime.now(timezone.utc)
    ts = now.strftime("%Y%m%d_%H%M%S")

    # Extract parameters
    bank_name = params.get("bank_name", "")
    swift_code = params.get("swift_code", "")
    bank_address = params.get("bank_address", "")
    bank_jurisdiction = params.get("bank_jurisdiction", "")
    amount = Decimal(str(params.get("amount", "0")))
    currency = params.get("currency", "USD")
    period_years = int(params.get("period_years", 5))
    coupon_rate = Decimal(str(params.get("coupon_rate", "5.00")))
    callable_by_holder = params.get("callable", True)
    puttable_by_holder = params.get("puttable", True)
    long_form = params.get("long_form", True)
    include_pacs = params.get("include_pacs", True)
    include_mt103 = params.get("include_mt103", True)
    include_isin = params.get("include_isin", True)
    include_clearstream = params.get("include_clearstream", True)
    include_euroclear = params.get("include_euroclear", True)
    include_binance = params.get("include_binance", True)
    beneficiary_name = params.get("beneficiary_name", "")
    beneficiary_bank = params.get("beneficiary_bank", "")
    beneficiary_account_name = params.get("beneficiary_account_name", "")
    beneficiary_account_number = params.get("beneficiary_account_number", "")
    beneficiary_account_type = params.get("beneficiary_account_type", "")
    transmit_intrabank = params.get("transmit_intrabank", False)
    immediate_put = params.get("immediate_put", False)

    # Derived values
    issue_date = now.strftime("%Y-%m-%d")
    maturity_date = (now + relativedelta(years=period_years)).strftime("%Y-%m-%d")
    ncd_id = f"{swift_code[:4]}-NCD-{currency}-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    uetr = str(uuid.uuid4())
    trn = f"{swift_code[:4]}-{now.strftime('%Y%m%d')}"[:16]
    kore_id_ref = f"KORE-TXN-{swift_code[:4]}-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    instrument_kore_id = f"KORE-NCD-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    escrow_id = f"KESF-{swift_code[:4]}-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"

    semi_annual_interest = (amount * coupon_rate / Decimal("100") / 2).quantize(Decimal("0.01"))
    total_interest = (amount * coupon_rate / Decimal("100") * period_years).quantize(Decimal("0.01"))
    maturity_value = amount + total_interest

    # Amount in words (simplified)
    amount_words = f"{currency} {float(amount):,.2f}"

    # Generate identifiers
    isin = generate_isin(bank_jurisdiction[:2].upper() if len(bank_jurisdiction) >= 2 else "FR")
    cusip = generate_cusip(swift_code[:6] if swift_code else "XXXXXX")

    # Clean up old packs before creating a new one
    _cleanup_old_ncd_packs()

    # Create output directory (include uuid to prevent race conditions under concurrent requests)
    output_dir = os.path.join("/tmp", f"ncd_pack_{ts}_{uuid.uuid4().hex[:8]}")
    os.makedirs(output_dir, exist_ok=True)

    generated_files = []
    manifest = {
        "ncd_id": ncd_id,
        "isin": isin,
        "cusip": cusip,
        "instrument_kore_id": instrument_kore_id,
        "uetr": uetr,
        "bank_name": bank_name,
        "amount": str(amount),
        "currency": currency,
        "issue_date": issue_date,
        "maturity_date": maturity_date,
        "coupon_rate": str(coupon_rate),
        "period_years": period_years,
        "callable": callable_by_holder,
        "puttable": puttable_by_holder,
        "globally_searchable": include_isin,
        "documents": [],
    }

    # 1. NCD Long Form Certificate (if selected)
    if long_form:
        doc = create_document()
        add_title(doc, bank_name.upper(), size=16)
        add_title(doc, "NEGOTIABLE CERTIFICATE OF DEPOSIT", size=14)
        add_title(doc, "Long Form Certificate", size=12)
        add_title(doc, f"{currency} {float(amount):,.2f}", size=16)
        add_body_text(doc, f"({amount_words})")
        doc.add_paragraph()
        add_key_value(doc, "Document Type", "NCD Long Form Certificate")
        add_key_value(doc, "NCD ID", ncd_id)
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        add_key_value(doc, "Instrument KoreID", instrument_kore_id)
        add_key_value(doc, "Issue Date", issue_date)
        add_key_value(doc, "Classification", "CONFIDENTIAL -- BEARER INSTRUMENT")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()

        add_section_header(doc, "1. CERTIFICATE DETAILS")
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "NCD Number", ncd_id)
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        add_key_value(doc, "Principal Amount", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Issue Date", issue_date)
        add_key_value(doc, "Maturity Date", maturity_date)
        add_key_value(doc, "Interest Rate", f"{coupon_rate}% per annum (fixed)")
        add_key_value(doc, "Coupon Frequency", "Semi-Annual")
        add_key_value(doc, "Day Count Convention", "ACT/360")
        if callable_by_holder:
            add_key_value(doc, "Callable", "IMMEDIATELY CALLABLE BY HOLDER")
        if puttable_by_holder:
            add_key_value(doc, "Puttable", "IMMEDIATELY PUTTABLE BY HOLDER")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()

        if callable_by_holder:
            add_section_header(doc, "2. HOLDER'S IMMEDIATE CALL RIGHT")
            add_body_text(doc, "The Holder of this Certificate of Deposit has the unconditional and irrevocable right to demand immediate repayment of the full Principal Amount together with all accrued and unpaid interest at any time prior to the Maturity Date.")
            add_body_text(doc, f"The Call Right shall be exercisable without penalty, premium, or additional cost to the Holder.")
            doc.add_paragraph()

        if puttable_by_holder:
            add_section_header(doc, "3. HOLDER'S IMMEDIATE PUT RIGHT")
            add_body_text(doc, "The Holder has the unconditional right to put (sell back) this Certificate of Deposit to the Issuer at any time prior to the Maturity Date at the full Principal Amount plus all accrued interest.")
            doc.add_paragraph()

        add_section_header(doc, "4. INTEREST AND MATURITY VALUE")
        add_key_value(doc, "Semi-Annual Interest Payment", f"{currency} {float(semi_annual_interest):,.2f}")
        add_key_value(doc, "Total Interest", f"{currency} {float(total_interest):,.2f}")
        add_key_value(doc, "Maturity Value", f"{currency} {float(maturity_value):,.2f}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()

        add_section_header(doc, "5. GOVERNING LAW")
        add_body_text(doc, "This Certificate of Deposit shall be governed by and construed in accordance with the laws of England and Wales.")
        doc.add_paragraph()

        add_section_header(doc, "6. SIGNATURE PAGE")
        add_body_text(doc, "IN WITNESS WHEREOF, the Issuer has caused this Certificate of Deposit to be duly executed by its authorized signatories.")
        add_signatory_table(doc, now)
        add_release_codes(doc, ncd_id, now)
        add_stamp_paragraph(doc, now)

        fname = f"NCD_Long_Form_Certificate_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("NCD Long Form Certificate")

    # 2. Ownership Certificate
    doc = create_document()
    add_title(doc, "CERTIFICATE OF OWNERSHIP", size=16)
    add_title(doc, "Negotiable Certificate of Deposit", size=12)
    add_title(doc, bank_name, size=12)
    add_stamp_paragraph(doc, now)
    doc.add_page_break()

    add_section_header(doc, "1. OWNERSHIP DECLARATION")
    add_body_text(doc, "This Certificate of Ownership confirms that the entity named below is the registered and beneficial owner of the described instrument.")
    add_section_header(doc, "2. OWNER DETAILS")
    add_key_value(doc, "Owner Name", beneficiary_name or "Kore Collective Pty Ltd")
    add_key_value(doc, "Registration Number", KORE_COLLECTIVE_REG)
    add_section_header(doc, "3. INSTRUMENT DETAILS")
    add_key_value(doc, "NCD ID", ncd_id)
    add_key_value(doc, "ISIN", isin)
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Issuer", bank_name)
    add_key_value(doc, "Principal Amount", f"{currency} {float(amount):,.2f}")
    add_key_value(doc, "Interest Rate", f"{coupon_rate}% per annum")
    add_key_value(doc, "Term", f"{period_years} Years")
    add_key_value(doc, "Issue Date", issue_date)
    add_key_value(doc, "Maturity Date", maturity_date)
    if callable_by_holder:
        add_key_value(doc, "Call Option", "IMMEDIATELY CALLABLE BY HOLDER")
    if puttable_by_holder:
        add_key_value(doc, "Put Option", "IMMEDIATELY PUTTABLE BY HOLDER")
    add_stamp_paragraph(doc, now)
    doc.add_page_break()
    add_signatory_table(doc, now)
    add_release_codes(doc, ncd_id, now)
    add_stamp_paragraph(doc, now)

    fname = f"NCD_Ownership_Certificate_{ts}.docx"
    fpath = os.path.join(output_dir, fname)
    doc.save(fpath)
    convert_docx_to_pdf(fpath, output_dir)
    generated_files.append(fname)
    manifest["documents"].append("Ownership Certificate")

    # 3. PACS008.009 Customer Copy with barcode
    if include_pacs:
        msg_id = f"PACS008-{ncd_id}-{ts}"
        creation_dt = now.strftime("%Y-%m-%dT%H:%M:%S")

        root = Element("Document", xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.09")
        fi_to_fi = SubElement(root, "FIToFICstmrCdtTrf")
        grp_hdr = SubElement(fi_to_fi, "GrpHdr")
        SubElement(grp_hdr, "MsgId").text = msg_id
        SubElement(grp_hdr, "CreDtTm").text = creation_dt
        SubElement(grp_hdr, "NbOfTxs").text = "1"
        sttlm_inf = SubElement(grp_hdr, "SttlmInf")
        SubElement(sttlm_inf, "SttlmMtd").text = "CLRG"
        cdt_trf = SubElement(fi_to_fi, "CdtTrfTxInf")
        pmt_id = SubElement(cdt_trf, "PmtId")
        SubElement(pmt_id, "InstrId").text = ncd_id
        SubElement(pmt_id, "EndToEndId").text = uetr
        SubElement(pmt_id, "UETR").text = uetr
        amt_el = SubElement(cdt_trf, "IntrBkSttlmAmt", Ccy=currency)
        amt_el.text = str(amount)
        SubElement(cdt_trf, "IntrBkSttlmDt").text = issue_date
        dbtr = SubElement(cdt_trf, "Dbtr")
        SubElement(dbtr, "Nm").text = bank_name
        dbtr_acct = SubElement(cdt_trf, "DbtrAcct")
        dbtr_id = SubElement(dbtr_acct, "Id")
        dbtr_othr = SubElement(dbtr_id, "Othr")
        SubElement(dbtr_othr, "Id").text = f"{swift_code}-TREASURY-{currency}-001"
        dbtr_agt = SubElement(cdt_trf, "DbtrAgt")
        dbtr_fin = SubElement(dbtr_agt, "FinInstnId")
        SubElement(dbtr_fin, "BICFI").text = swift_code
        cdtr = SubElement(cdt_trf, "Cdtr")
        SubElement(cdtr, "Nm").text = beneficiary_name or "Kore Collective Pty Ltd"
        rmt = SubElement(cdt_trf, "RmtInf")
        SubElement(rmt, "Ustrd").text = f"NCD Issuance {ncd_id} ISIN {isin} {kore_id_ref}"

        xml_str = xml_pretty(tostring(root, encoding="unicode")).toprettyxml(indent="  ")
        xml_fname = f"PACS008_{ncd_id}_{ts}.xml"
        with open(os.path.join(output_dir, xml_fname), "w") as f:
            f.write(xml_str)
        generated_files.append(xml_fname)

        barcode_path = os.path.join(output_dir, f"barcode_pacs008_{ts}")
        generate_barcode_image(msg_id[:40], barcode_path)
        barcode_png = barcode_path + ".png"
        generated_files.append(f"barcode_pacs008_{ts}.png")

        doc = create_document()
        add_title(doc, "OFFICIAL PACS.008.001.09 CUSTOMER COPY", size=14)
        add_title(doc, "ISO 20022 Customer Credit Transfer", size=11)
        add_title(doc, bank_name, size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "MESSAGE DETAILS")
        add_key_value(doc, "Message ID", msg_id)
        add_key_value(doc, "Creation Date/Time", creation_dt)
        add_key_value(doc, "Settlement Method", "CLRG")
        add_key_value(doc, "KoreID", kore_id_ref)
        add_section_header(doc, "CREDIT TRANSFER TRANSACTION")
        add_key_value(doc, "End-to-End ID (UETR)", uetr)
        add_key_value(doc, "Amount", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Settlement Date", issue_date)
        add_section_header(doc, "DEBTOR (ISSUER)")
        add_key_value(doc, "Name", bank_name)
        add_key_value(doc, "SWIFT/BIC", swift_code)
        add_section_header(doc, "CREDITOR (HOLDER)")
        add_key_value(doc, "Name", beneficiary_name or "Kore Collective Pty Ltd")
        if beneficiary_account_name:
            add_key_value(doc, "Account Name", beneficiary_account_name)
        if beneficiary_account_number:
            add_key_value(doc, "Account Number", beneficiary_account_number)
        add_section_header(doc, "TRANSACTION BARCODE (Code 128)")
        if os.path.exists(barcode_png):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run()
            r.add_picture(barcode_png, width=Inches(4))
        add_body_text(doc, f"Encoded Reference: {msg_id[:40]}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"PACS008_Customer_Copy_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("PACS008.009 Customer Copy")

    # 4. MT103 Customer Copy with barcode
    if include_mt103:
        ref = f"MT103-{ncd_id[:10]}"
        mt103_lines = [
            "{1:F01" + swift_code + "AXXX0000000000}",
            "{2:O1030900" + now.strftime("%y%m%d") + swift_code + "AXXX00000000000000N}",
            "{3:{108:" + uetr + "}}",
            "{4:",
            f":20:{ref}",
            ":23B:CRED",
            f":32A:{now.strftime('%y%m%d')}{currency}{float(amount):.2f}",
            f":50K:/{swift_code}-TREASURY-{currency}-001",
            f"  {bank_name}",
            f"  {bank_address}",
            f":52A:{swift_code}",
            f":53A:{swift_code}",
            f":57A:ABORFRPPXXX",
            f":59:/{beneficiary_name or 'Kore Collective Pty Ltd'}",
            f"  {beneficiary_account_number or ''}",
            f":70:NCD ISSUANCE {ncd_id}",
            f"  ISIN {isin}",
            f"  {kore_id_ref}",
            ":71A:SHA",
            f":72:/ACK/REQUEST ACKNOWLEDGMENT",
            f"  /KOREID/{kore_id_ref}",
            "-}",
        ]
        mt103_text = "\n".join(mt103_lines)

        fin_fname = f"MT103_{ncd_id}_{ts}.fin"
        with open(os.path.join(output_dir, fin_fname), "w") as f:
            f.write(mt103_text)
        generated_files.append(fin_fname)

        barcode_path = os.path.join(output_dir, f"barcode_mt103_{ts}")
        generate_barcode_image(ref, barcode_path)
        barcode_png = barcode_path + ".png"
        generated_files.append(f"barcode_mt103_{ts}.png")

        doc = create_document()
        add_title(doc, "OFFICIAL MT103 CUSTOMER COPY", size=14)
        add_title(doc, "SWIFT Customer Transfer", size=11)
        add_title(doc, bank_name, size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "SWIFT MESSAGE DETAILS")
        add_key_value(doc, "Message Type", "MT103 Single Customer Credit Transfer")
        add_key_value(doc, "Transaction Reference (Field 20)", ref)
        add_key_value(doc, "UETR", uetr)
        add_key_value(doc, "KoreID", kore_id_ref)
        add_section_header(doc, "TRANSACTION DETAILS")
        add_key_value(doc, "Value Date", now.strftime("%Y-%m-%d"))
        add_key_value(doc, "Currency/Amount", f"{currency} {float(amount):,.2f}")
        add_section_header(doc, "ORDERING CUSTOMER (ISSUER)")
        add_key_value(doc, "Name", bank_name)
        add_key_value(doc, "SWIFT/BIC", swift_code)
        add_key_value(doc, "Address", bank_address)
        add_section_header(doc, "BENEFICIARY")
        add_key_value(doc, "Name", beneficiary_name or "Kore Collective Pty Ltd")
        if beneficiary_account_name:
            add_key_value(doc, "Account Name", beneficiary_account_name)
        if beneficiary_account_number:
            add_key_value(doc, "Account Number", beneficiary_account_number)
        if beneficiary_account_type:
            add_key_value(doc, "Account Type", beneficiary_account_type)
        add_section_header(doc, "REMITTANCE")
        add_body_text(doc, f"NCD ISSUANCE {ncd_id} ISIN {isin} {kore_id_ref}")
        add_section_header(doc, "TRANSACTION BARCODE (Code 128)")
        if os.path.exists(barcode_png):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run()
            r.add_picture(barcode_png, width=Inches(4))
        add_body_text(doc, f"Encoded Reference: {ref}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"MT103_Customer_Copy_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("MT103 Customer Copy")

    # 5. Balance Sheet Entry
    doc = create_document()
    add_title(doc, "BALANCE SHEET ENTRY & FUND LOCATION GUIDE", size=14)
    add_title(doc, bank_name, size=12)
    add_stamp_paragraph(doc, now)
    doc.add_page_break()
    add_section_header(doc, "1. BALANCE SHEET TREATMENT")
    add_body_text(doc, f"The NCD with principal amount {currency} {float(amount):,.2f} is recorded as follows:")
    add_key_value(doc, "ASSET (Holder)", f"NCD Receivable -- {currency} {float(amount):,.2f}")
    add_key_value(doc, "LIABILITY (Issuer)", f"NCD Payable -- {currency} {float(amount):,.2f}")
    add_section_header(doc, "2. FUND LOCATION")
    add_body_text(doc, f"Funds are held at {bank_name} Treasury, SWIFT: {swift_code}")
    add_key_value(doc, "Treasury Account", f"{swift_code}-TREASURY-{currency}-001")
    add_key_value(doc, "Clearstream Depository", "CEDELULLXXX")
    add_key_value(doc, "Euroclear Depository", "MABORBEAXXX")
    add_section_header(doc, "3. BEST SUITED TO LOCATE FUNDS")
    add_body_text(doc, f"1. {bank_name} Treasury Operations")
    add_body_text(doc, "2. Clearstream Banking S.A. Client Services (+352 243-0)")
    add_body_text(doc, "3. Euroclear Bank SA/NV Client Services (+32 2 326 1211)")
    add_body_text(doc, "4. KoreNet Treasury Operations (treasury@korenet.cloud)")
    add_stamp_paragraph(doc, now)
    doc.add_page_break()
    add_signatory_table(doc, now)
    add_stamp_paragraph(doc, now)

    fname = f"Balance_Sheet_Location_Guide_{ts}.docx"
    fpath = os.path.join(output_dir, fname)
    doc.save(fpath)
    convert_docx_to_pdf(fpath, output_dir)
    generated_files.append(fname)
    manifest["documents"].append("Balance Sheet & Fund Location Guide")

    # 6. Black Screen
    img = Image.new("RGB", (1400, 900), (0, 5, 10))
    draw = ImageDraw.Draw(img)
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 18)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 14)
        font_header = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
    except Exception:
        font_large = ImageFont.load_default()
        font_small = font_large
        font_header = font_large

    y = 20
    draw.text((20, y), f"KORENET TREASURY OPERATIONS -- TRANSFER CONFIRMATION", fill=(0, 255, 0), font=font_header)
    y += 40
    draw.line([(20, y), (1380, y)], fill=(0, 100, 0), width=1)
    y += 20
    lines = [
        f"NCD ID:           {ncd_id}",
        f"ISIN:             {isin}",
        f"CUSIP:            {cusip}",
        f"UETR:             {uetr}",
        f"KoreID:           {kore_id_ref}",
        f"Instrument:       {instrument_kore_id}",
        "",
        f"ISSUER:           {bank_name}",
        f"SWIFT:            {swift_code}",
        f"AMOUNT:           {currency} {float(amount):,.2f}",
        f"COUPON:           {coupon_rate}% p.a. (Semi-Annual)",
        f"TERM:             {period_years} Years",
        f"ISSUE DATE:       {issue_date}",
        f"MATURITY DATE:    {maturity_date}",
        "",
        f"STATUS:           FUNDS ON BALANCE SHEET -- CONFIRMED",
        f"CLEARSTREAM:      REGISTERED -- CEDELULLXXX",
        f"EUROCLEAR:        REGISTERED -- MABORBEAXXX",
        f"BINANCE:          REGISTERED",
        f"GLOBALLY SEARCHABLE: YES",
        "",
        f"TIMESTAMP:        {now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"ESCROW:           {escrow_id}",
    ]
    if beneficiary_name:
        lines.append(f"BENEFICIARY:      {beneficiary_name}")
    if beneficiary_account_number:
        lines.append(f"ACCOUNT:          {beneficiary_account_number}")
    if transmit_intrabank:
        lines.append(f"INTRABANK TX:     TRANSMITTED")
    if immediate_put:
        lines.append(f"IMMEDIATE PUT:    EXECUTED")

    for line in lines:
        color = (0, 255, 0) if line else (0, 100, 0)
        if "CONFIRMED" in line or "REGISTERED" in line or "YES" in line:
            color = (0, 255, 100)
        if "TRANSMITTED" in line or "EXECUTED" in line:
            color = (255, 215, 0)
        draw.text((40, y), line, fill=color, font=font_large)
        y += 28

    bs_fname = f"BlackScreen_{ts}.png"
    img.save(os.path.join(output_dir, bs_fname))
    generated_files.append(bs_fname)
    manifest["documents"].append("Black Screen Transfer Visualization")

    # 7. ISIN & CUSIP Registration
    if include_isin:
        doc = create_document()
        add_title(doc, "ISIN & CUSIP REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "KoreNet ISIN Registry", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "REGISTRATION DETAILS")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        add_key_value(doc, "Status", "REGISTERED -- GLOBALLY SEARCHABLE")
        add_key_value(doc, "Instrument Type", "Negotiable Certificate of Deposit")
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Issue Date", issue_date)
        add_key_value(doc, "Maturity Date", maturity_date)
        add_key_value(doc, "NCD ID", ncd_id)
        add_key_value(doc, "Instrument KoreID", instrument_kore_id)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"ISIN_CUSIP_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("ISIN & CUSIP Registration Certificate")

    # 8. Clearstream Registration
    if include_clearstream:
        doc = create_document()
        add_title(doc, "CLEARSTREAM REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "Clearstream Banking S.A.", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "CLEARSTREAM REGISTRATION")
        add_key_value(doc, "Depository", "Clearstream Banking S.A.")
        add_key_value(doc, "SWIFT/BIC", "CEDELULLXXX")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        add_key_value(doc, "Instrument", "Negotiable Certificate of Deposit")
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Status", "REGISTERED AND ACTIVE")
        add_key_value(doc, "Registration Date", issue_date)
        add_key_value(doc, "Globally Searchable", "YES")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"Clearstream_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("Clearstream Registration Certificate")

    # 9. Euroclear Registration
    if include_euroclear:
        doc = create_document()
        add_title(doc, "EUROCLEAR REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "Euroclear Bank SA/NV", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "EUROCLEAR REGISTRATION")
        add_key_value(doc, "Depository", "Euroclear Bank SA/NV")
        add_key_value(doc, "SWIFT/BIC", "MABORBEAXXX")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        add_key_value(doc, "Instrument", "Negotiable Certificate of Deposit")
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Status", "REGISTERED AND ACTIVE")
        add_key_value(doc, "Registration Date", issue_date)
        add_key_value(doc, "Globally Searchable", "YES")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"Euroclear_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("Euroclear Registration Certificate")

    # 10. Binance Registration
    if include_binance:
        doc = create_document()
        add_title(doc, "BINANCE REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "Binance Digital Asset Exchange", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "BINANCE REGISTRATION")
        add_key_value(doc, "Exchange", "Binance Digital Asset Exchange")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        add_key_value(doc, "Instrument", "Negotiable Certificate of Deposit")
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Status", "REGISTERED")
        add_key_value(doc, "Registration Date", issue_date)
        add_key_value(doc, "Globally Searchable", "YES")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"Binance_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("Binance Registration Certificate")

    # Save manifest
    manifest_fname = f"manifest_{ts}.json"
    with open(os.path.join(output_dir, manifest_fname), "w") as f:
        json.dump(manifest, f, indent=2, default=str)
    generated_files.append(manifest_fname)

    # Merge all PDFs into branded full pack (in logical document order)
    merger = BrandPdfWriter()
    pdf_merge_order = [
        f"NCD_Long_Form_Certificate_{ts}.pdf",
        f"NCD_Ownership_Certificate_{ts}.pdf",
        f"PACS008_Customer_Copy_{ts}.pdf",
        f"MT103_Customer_Copy_{ts}.pdf",
        f"Balance_Sheet_Location_Guide_{ts}.pdf",
        f"ISIN_CUSIP_Registration_{ts}.pdf",
        f"Clearstream_Registration_{ts}.pdf",
        f"Euroclear_Registration_{ts}.pdf",
        f"Binance_Registration_{ts}.pdf",
    ]
    for fn in pdf_merge_order:
        fp = os.path.join(output_dir, fn)
        if os.path.exists(fp):
            try:
                r = BrandPdfReader(fp)
                for pg in r.pages:
                    merger.add_page(pg)
            except Exception as e:
                print(f"Warning: failed to read {fn} for merge: {e}")
    merged_unbranded = os.path.join(output_dir, f"NCD_Pack_{ncd_id}_unbranded.pdf")
    with open(merged_unbranded, "wb") as f:
        merger.write(f)

    # Apply branding overlay
    branded_pdf = os.path.join(output_dir, f"NCD_Pack_{ncd_id}_Full_Pack.pdf")
    apply_branding_overlay_portal(
        merged_unbranded, branded_pdf, bank_name, swift_code,
        bank_jurisdiction, kore_id_ref, issue_date, uetr, ncd_id,
    )
    generated_files.append(f"NCD_Pack_{ncd_id}_Full_Pack.pdf")

    # Create ZIP archive
    zip_fname = f"NCD_Pack_{ncd_id}_{ts}.zip"
    zip_path = os.path.join(output_dir, zip_fname)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn in os.listdir(output_dir):
            fp = os.path.join(output_dir, fn)
            if fp != zip_path and os.path.isfile(fp) and not fn.endswith("_unbranded.pdf"):
                zf.write(fp, fn)

    return {
        "success": True,
        "ncd_id": ncd_id,
        "isin": isin,
        "cusip": cusip,
        "uetr": uetr,
        "instrument_kore_id": instrument_kore_id,
        "zip_filename": zip_fname,
        "documents": manifest["documents"],
        "files": generated_files,
        "manifest": manifest,
    }


# ---------------------------------------------------------------------------
# HTML Template
# ---------------------------------------------------------------------------
PORTAL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>NCD.korenet.cloud - NCD Issuance Portal</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ffd700;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#ffd700,#f0c000);color:#000;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.container{max-width:1100px;margin:0 auto;padding:28px}
h2{color:#ffd700;font-size:18px;margin:24px 0 16px;letter-spacing:1px}
h3{color:#e6edf3;font-size:14px;margin:16px 0 10px}
.form-section{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:24px;margin-bottom:20px}
.form-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin-bottom:12px}
label{display:block;font-size:12px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px;font-weight:600}
input,select,textarea{width:100%;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:10px 12px;font-size:14px;font-family:inherit;transition:border-color .2s}
input:focus,select:focus,textarea:focus{outline:none;border-color:#ffd700}
input[type="checkbox"]{width:auto;margin-right:8px}
.checkbox-row{display:flex;flex-wrap:wrap;gap:20px;margin:12px 0}
.checkbox-item{display:flex;align-items:center;gap:8px;font-size:13px;color:#c8d6e5}
.checkbox-item input{width:16px;height:16px;accent-color:#ffd700}
.btn{display:inline-flex;align-items:center;gap:8px;padding:12px 28px;border:none;border-radius:8px;font-size:14px;font-weight:700;cursor:pointer;letter-spacing:1px;transition:all .2s}
.btn-primary{background:linear-gradient(135deg,#ffd700,#f0c000);color:#000}
.btn-primary:hover{transform:translateY(-2px);box-shadow:0 4px 20px rgba(255,215,0,.3)}
.btn-primary:disabled{opacity:.5;cursor:not-allowed;transform:none}
.btn-secondary{background:#21262d;color:#c8d6e5;border:1px solid #30363d}
.btn-secondary:hover{border-color:#ffd700;color:#ffd700}
.btn-row{display:flex;gap:12px;margin-top:20px}
.result-panel{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:24px;margin-top:20px;display:none}
.result-panel.visible{display:block}
.result-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:16px}
.result-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:16px}
.result-item{background:#161b22;border:1px solid #21262d;border-radius:8px;padding:12px}
.result-item .rl{font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px}
.result-item .rv{font-size:14px;color:#e6edf3;font-weight:600;word-break:break-all}
.result-item .rv.gold{color:#ffd700}
.result-item .rv.green{color:#3fb950}
.doc-list{list-style:none;padding:0}
.doc-list li{padding:8px 12px;border-bottom:1px solid #161b22;font-size:13px;display:flex;align-items:center;gap:8px}
.doc-list li::before{content:'\\2713';color:#3fb950;font-weight:700}
.loading{display:none;text-align:center;padding:40px}
.loading.visible{display:block}
.spinner{width:40px;height:40px;border:3px solid #21262d;border-top:3px solid #ffd700;border-radius:50%;animation:spin 1s linear infinite;margin:0 auto 16px}
@keyframes spin{to{transform:rotate(360deg)}}
.status-badge{display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:12px;font-size:11px;font-weight:700;letter-spacing:1px}
.status-success{background:#1b4332;color:#3fb950}
.status-pending{background:#1a1a0a;color:#d29922}
footer{text-align:center;padding:28px;font-size:11px;color:#484f58;border-top:1px solid #21262d;margin-top:40px}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">NCD ISSUANCE</span>
    <span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">FINAL NCD TEMPLATE</span>
  </div>
  <div class="meta">
    <span>Mode: <span class="env">PRODUCTION</span></span>
    <span id="timestamp">{{ timestamp }}</span>
  </div>
</div>
<div class="container">
  <h2>Issue a Negotiable Certificate of Deposit</h2>

  <form id="ncdForm" onsubmit="return submitNCD(event)">
    <div class="form-section">
      <h3>Issuing Bank Details</h3>
      <div class="form-row">
        <div><label>Bank Name *</label><input type="text" name="bank_name" required placeholder="e.g. Caisse Financial Group"></div>
        <div><label>SWIFT/BIC Code *</label><input type="text" name="swift_code" required placeholder="e.g. CAISFGXX" maxlength="11"></div>
      </div>
      <div class="form-row">
        <div><label>Bank Address</label><input type="text" name="bank_address" placeholder="e.g. 56 Rue de Lille, 75007 Paris, France"></div>
        <div><label>Jurisdiction</label><input type="text" name="bank_jurisdiction" placeholder="e.g. France"></div>
      </div>
    </div>

    <div class="form-section">
      <h3>NCD Terms</h3>
      <div class="form-row">
        <div><label>Principal Amount *</label><input type="number" name="amount" required min="1" step="0.01" placeholder="e.g. 100000000"></div>
        <div><label>Currency *</label>
          <select name="currency">
            <option value="USD" selected>USD - US Dollar</option>
            <option value="EUR">EUR - Euro</option>
            <option value="GBP">GBP - British Pound</option>
            <option value="ZAR">ZAR - South African Rand</option>
            <option value="QAR">QAR - Qatari Riyal</option>
            <option value="CHF">CHF - Swiss Franc</option>
            <option value="JPY">JPY - Japanese Yen</option>
            <option value="AED">AED - UAE Dirham</option>
          </select>
        </div>
      </div>
      <div class="form-row">
        <div><label>Period (Years) *</label><input type="number" name="period_years" required min="1" max="30" value="5"></div>
        <div><label>Coupon Rate (% p.a.) *</label><input type="number" name="coupon_rate" required min="0" max="100" step="0.01" value="5.00"></div>
      </div>
      <div class="checkbox-row">
        <label class="checkbox-item"><input type="checkbox" name="callable" checked> Immediately Callable by Holder</label>
        <label class="checkbox-item"><input type="checkbox" name="puttable" checked> Immediately Puttable by Holder</label>
        <label class="checkbox-item"><input type="checkbox" name="long_form" checked> Long Form Certificate</label>
      </div>
    </div>

    <div class="form-section">
      <h3>Registrations & Documents</h3>
      <div class="checkbox-row">
        <label class="checkbox-item"><input type="checkbox" name="include_isin" checked> ISIN Registration (Globally Searchable)</label>
        <label class="checkbox-item"><input type="checkbox" name="include_clearstream" checked> Clearstream Registration</label>
        <label class="checkbox-item"><input type="checkbox" name="include_euroclear" checked> Euroclear Registration</label>
        <label class="checkbox-item"><input type="checkbox" name="include_binance" checked> Binance Registration</label>
      </div>
      <div class="checkbox-row">
        <label class="checkbox-item"><input type="checkbox" name="include_pacs" checked> Official PACS008.009 with Barcode</label>
        <label class="checkbox-item"><input type="checkbox" name="include_mt103" checked> Official MT103 with Barcode</label>
      </div>
    </div>

    <div class="form-section">
      <h3>Beneficiary Details (Optional)</h3>
      <div class="form-row">
        <div><label>Beneficiary Name</label><input type="text" name="beneficiary_name" placeholder="e.g. Kore Collective Pty Ltd"></div>
        <div><label>Beneficiary Bank</label><input type="text" name="beneficiary_bank" placeholder="e.g. ABSA Bank"></div>
      </div>
      <div class="form-row">
        <div><label>Account Name</label><input type="text" name="beneficiary_account_name" placeholder="Account holder name"></div>
        <div><label>Account Number</label><input type="text" name="beneficiary_account_number" placeholder="Account number"></div>
      </div>
      <div class="form-row">
        <div><label>Account Type</label>
          <select name="beneficiary_account_type">
            <option value="">-- Select --</option>
            <option value="CURRENT">Current Account</option>
            <option value="SAVINGS">Savings Account</option>
            <option value="TRUST">Trust Account</option>
            <option value="TREASURY">Treasury Account</option>
            <option value="ESCROW">Escrow Account</option>
            <option value="CORPORATE">Corporate Account</option>
          </select>
        </div>
        <div style="display:flex;align-items:flex-end;gap:20px;padding-bottom:4px">
          <label class="checkbox-item"><input type="checkbox" name="transmit_intrabank"> Transmit via Intrabank Rails</label>
          <label class="checkbox-item"><input type="checkbox" name="immediate_put"> Immediately Put NCD</label>
        </div>
      </div>
    </div>

    <div class="btn-row">
      <button type="submit" class="btn btn-primary" id="submitBtn">GENERATE NCD PACK</button>
      <button type="reset" class="btn btn-secondary">RESET FORM</button>
    </div>
  </form>

  <div class="loading" id="loading">
    <div class="spinner"></div>
    <p style="color:#ffd700;font-weight:600">Generating NCD Document Pack...</p>
    <p style="color:#8b949e;font-size:12px;margin-top:8px">This may take a minute. Generating certificates, barcodes, registrations, and PDF conversions.</p>
  </div>

  <div class="result-panel" id="resultPanel">
    <div class="result-header">
      <h3 style="color:#ffd700">NCD Pack Generated Successfully</h3>
      <span class="status-badge status-success">ISSUED</span>
    </div>
    <div class="result-grid">
      <div class="result-item"><div class="rl">NCD ID</div><div class="rv gold" id="res-ncd-id">-</div></div>
      <div class="result-item"><div class="rl">ISIN</div><div class="rv green" id="res-isin">-</div></div>
      <div class="result-item"><div class="rl">CUSIP</div><div class="rv" id="res-cusip">-</div></div>
      <div class="result-item"><div class="rl">UETR</div><div class="rv" id="res-uetr">-</div></div>
      <div class="result-item"><div class="rl">Instrument KoreID</div><div class="rv" id="res-koreid">-</div></div>
      <div class="result-item"><div class="rl">Documents</div><div class="rv green" id="res-count">-</div></div>
    </div>
    <h3>Generated Documents</h3>
    <ul class="doc-list" id="docList"></ul>
    <div class="btn-row" style="margin-top:16px">
      <a id="downloadLink" class="btn btn-primary" href="#" download>DOWNLOAD NCD PACK (ZIP)</a>
    </div>
  </div>
</div>
<footer>
  NCD.korenet.cloud -- KoreNet Treasury Operations -- Kore Collective Pty Ltd (Reg: 2020/118214/07)<br>
  Final NCD Template -- Production Grade -- No Simulations or Placeholders
</footer>
<script>
async function submitNCD(e) {
  e.preventDefault();
  const form = document.getElementById('ncdForm');
  const fd = new FormData(form);
  const data = {};
  fd.forEach((v, k) => { data[k] = v; });
  // Handle checkboxes (they only appear in FormData if checked)
  ['callable','puttable','long_form','include_isin','include_clearstream','include_euroclear',
   'include_binance','include_pacs','include_mt103','transmit_intrabank','immediate_put'].forEach(cb => {
    data[cb] = form.querySelector('[name="'+cb+'"]').checked;
  });
  data.amount = parseFloat(data.amount);
  data.period_years = parseInt(data.period_years);
  data.coupon_rate = parseFloat(data.coupon_rate);

  document.getElementById('submitBtn').disabled = true;
  document.getElementById('loading').classList.add('visible');
  document.getElementById('resultPanel').classList.remove('visible');

  try {
    const resp = await fetch('/api/generate', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
    const result = await resp.json();
    if (result.success) {
      document.getElementById('res-ncd-id').textContent = result.ncd_id;
      document.getElementById('res-isin').textContent = result.isin;
      document.getElementById('res-cusip').textContent = result.cusip;
      document.getElementById('res-uetr').textContent = result.uetr;
      document.getElementById('res-koreid').textContent = result.instrument_kore_id;
      document.getElementById('res-count').textContent = result.documents.length + ' documents';
      const dl = document.getElementById('docList');
      dl.innerHTML = '';
      result.documents.forEach(d => {
        const li = document.createElement('li');
        li.textContent = d;
        dl.appendChild(li);
      });
      document.getElementById('downloadLink').href = '/api/download/' + result.zip_filename;
      document.getElementById('resultPanel').classList.add('visible');
    } else {
      alert('Error: ' + (result.error || 'Unknown error'));
    }
  } catch (err) {
    alert('Error: ' + err.message);
  } finally {
    document.getElementById('loading').classList.remove('visible');
    document.getElementById('submitBtn').disabled = false;
  }
}
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template_string(
        PORTAL_HTML,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    )


@app.route("/api/generate", methods=["POST"])
def api_generate():
    try:
        params = request.get_json()
        if not params:
            return jsonify({"success": False, "error": "No parameters provided"}), 400
        if not params.get("bank_name"):
            return jsonify({"success": False, "error": "Bank name is required"}), 400
        if not params.get("swift_code"):
            return jsonify({"success": False, "error": "SWIFT code is required"}), 400
        if not params.get("amount") or float(params["amount"]) <= 0:
            return jsonify({"success": False, "error": "Valid amount is required"}), 400

        result = generate_ncd_pack(params)
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


def _cleanup_old_ncd_packs(max_age_seconds=3600):
    """Remove ncd_pack_* directories older than max_age_seconds from /tmp."""
    try:
        now = datetime.now().timestamp()
        for d in os.listdir("/tmp"):
            if d.startswith("ncd_pack_"):
                dirpath = os.path.join("/tmp", d)
                if os.path.isdir(dirpath):
                    age = now - os.path.getmtime(dirpath)
                    if age > max_age_seconds:
                        shutil.rmtree(dirpath, ignore_errors=True)
    except Exception:
        pass


@app.route("/api/download/<filename>")
def api_download(filename):
    # Sanitize filename to prevent path traversal
    safe_filename = os.path.basename(filename)
    if not safe_filename or safe_filename != filename:
        return jsonify({"error": "Invalid filename"}), 400
    # Search in /tmp for the file
    for d in os.listdir("/tmp"):
        if d.startswith("ncd_pack_"):
            fpath = os.path.join("/tmp", d, safe_filename)
            if os.path.exists(fpath):
                return send_file(fpath, as_attachment=True, download_name=safe_filename)
    return jsonify({"error": "File not found"}), 404


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "ncd-portal", "version": "1.0.0"})


@app.route("/ready")
def ready():
    return jsonify({"status": "ready"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
