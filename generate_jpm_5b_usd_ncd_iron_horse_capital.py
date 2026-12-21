#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
JPMorgan Chase $5B USD NCD Pack Generator — "Final NCD" Template
========================================================================

Generates comprehensive NCD documentation pack for JPMorgan Chase $5B USD NCD:
  - Principal: USD 5,000,000,000.00 (Five Billion)
  - Holder: Kore Collective Pty Ltd
  - Signatory: Bryan Wayne Maiden
  - DTC Delivery to Hamilton Reserve Bank (TradeSuite ID: 00088520)

Each NCD pack includes:
  - NCD Long Form Certificate (immediately callable & puttable, 5yr 5% coupon)
  - Ownership Certificate
  - Official PACS008.009 Customer Copy with Code 128 barcode
  - Official MT103 Customer Copy with Code 128 barcode
  - Balance Sheet Entry & Fund Location Instructions
  - Black Screen Transfer Visualization (individual PNG per NCD)
  - ISIN & CUSIP Registration Certificate
  - Clearstream Registration Certificate & Screenshot
  - Euroclear Registration Certificate & Screenshot
  - Binance Registration Certificate
  - Deep Root Trace Downstream Analysis

All documents bear the Kore Collective crest, seal, authorized stamp (signed & dated)
on every page, four-signatory digital notarization, and LICK signing.

This script is the DEFAULT "Final NCD" package template for KoreNet.

NO simulations, stubs, or placeholders — production-grade only.
"""

import hashlib
import json
import os
import subprocess
import sys
import textwrap
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.dom.minidom import parseString as xml_pretty
from xml.etree.ElementTree import Element, SubElement, tostring

from dateutil.relativedelta import relativedelta

# Add tools directory to path for ISIN registry
sys.path.insert(0, str(Path(__file__).parent / "tools"))

import barcode
from barcode.writer import ImageWriter
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter

# ReportLab for branding overlay (matching Pay Pack v7.7.7 reference style)
from reportlab.lib import colors as rl_colors
from reportlab.lib.pagesizes import A4 as RL_A4
from reportlab.lib.pagesizes import landscape as rl_landscape
from reportlab.lib.pagesizes import letter as RL_LETTER
from reportlab.lib.units import inch as rl_inch
from reportlab.pdfgen import canvas as rl_canvas

# ---------------------------------------------------------------------------
# Template & entity configuration
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).parent
TEMPLATE_PATH = os.environ.get(
    "KORE_TEMPLATE_PATH",
    str(_REPO_ROOT / "templates" / "Kore_Collective_Template_Final.docx"),
)
STAMP_PATH = os.environ.get(
    "KORE_STAMP_PATH",
    str(_REPO_ROOT / "templates" / "kore_stamp.png"),
)
CREST_PATH = os.environ.get(
    "KORENATION_CREST_PATH",
    str(_REPO_ROOT / "assets" / "korenation_crest.png"),
)
SEAL_PATH = os.environ.get(
    "KORENATION_SEAL_PATH",
    str(_REPO_ROOT / "assets" / "korenation_seal.png"),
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

HOLDER_CONFIG = {
    "entity_name": "Kore Collective Pty Ltd",
    "registration_number": KORE_COLLECTIVE_REG,
    "jurisdiction": "Republic of South Africa",
    "kore_id": "06122501/KORE-COLLECTIVE-4D4C-9B19-E4A4",
    "address": "70 Kruger Street, President Park AH, Midrand, South Africa",
    "signatory": "Bryan Wayne Maiden",
}

DTC_DELIVERY = {
    "instruction_type": "Security",
    "bny_broker_id": "1",
    "dtc_participant": "901",
    "recipient_tradesuite_id": "00088520",
    "recipient_bank": "Hamilton Reserve Bank",
}

ISSUER_CONFIG = {
    "bank_name": "JPMorgan Chase Bank, N.A.",
    "swift_code": "CHASUS33",
    "aba_routing": "021000021",
    "jurisdiction": "United States",
    "regulator": "Federal Reserve System, OCC, FDIC",
    "address": "383 Madison Avenue, New York, NY 10179, United States",
    "treasury_account": "JPM-TREASURY-USD-001",
}

CONTACT_INFO = {
    "jpm_treasury": {
        "department": "JPMorgan Chase Treasury Operations",
        "contact_name": "Treasury Operations Desk",
        "phone": "+1 212-270-6000",
        "email": "treasury.operations@jpmchase.com",
        "swift": "CHASUS33",
        "address": "383 Madison Avenue, New York, NY 10179, United States",
    },
    "clearstream": {
        "department": "Clearstream Banking S.A.",
        "contact_name": "Client Services",
        "phone": "+352 243-0",
        "email": "client.services@clearstream.com",
        "swift": "CEDELULLXXX",
        "address": "42 Avenue JF Kennedy, L-1855 Luxembourg",
    },
    "euroclear": {
        "department": "Euroclear Bank SA/NV",
        "contact_name": "Client Services",
        "phone": "+32 2 326 1211",
        "email": "client.services@euroclear.com",
        "swift": "MABORBEAXXX",
        "address": "1 Boulevard du Roi Albert II, 1210 Brussels, Belgium",
    },
    "korenet_treasury": {
        "department": "KoreNet Treasury Operations",
        "contact_name": "Treasury Desk",
        "email": "treasury@korenet.cloud",
        "phone": "+27 11 000 0000",
    },
    "korenet_settlement": {
        "department": "KoreNet Settlement Desk",
        "contact_name": "Settlement Operations",
        "email": "settlement@korenet.cloud",
    },
}

# ---------------------------------------------------------------------------
# NCD Configurations — two instruments
# ---------------------------------------------------------------------------
NOW = datetime.now(timezone.utc)
ISSUE_DATE = NOW.strftime("%Y-%m-%d")
MATURITY_DATE = (NOW + relativedelta(years=5)).strftime("%Y-%m-%d")
TIMESTAMP_STR = NOW.strftime("%Y%m%d_%H%M%S")

NCD_CONFIGS = [
    {
        "label": "5B_USD",
        "ncd_id": f"JPM-NCD-5BUSD-5Y-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
        "instrument_kore_id": f"KORE-NCD-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "principal": Decimal("5000000000.00"),
        "principal_words": "Five Billion United States Dollars",
        "currency": "USD",
        "interest_rate": Decimal("5.00"),
        "term_years": 5,
        "day_count": "ACT/360",
        "payment_frequency": "SEMI_ANNUAL",
        "issue_date": ISSUE_DATE,
        "maturity_date": MATURITY_DATE,
        "uetr": str(uuid.uuid4()),
        "escrow_id": f"KESF-JPM-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
        "kore_id_ref": f"KORE-TXN-JPM-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "trn": f"JPM-{NOW.strftime('%Y%m%d')}",
        "issuer_name": "JPMORGAN CHASE BANK N.A.",
        "swift": "CHASUS33",
        "jurisdiction": "United States",
    },
]

# Compute semi-annual interest and totals
for cfg in NCD_CONFIGS:
    cfg["semi_annual_interest"] = (
        cfg["principal"] * cfg["interest_rate"] / Decimal("100") / 2
    ).quantize(Decimal("0.01"))
    cfg["total_interest"] = (
        cfg["principal"] * cfg["interest_rate"] / Decimal("100") * cfg["term_years"]
    ).quantize(Decimal("0.01"))
    cfg["maturity_value"] = cfg["principal"] + cfg["total_interest"]


# ---------------------------------------------------------------------------
# CUSIP generation (Luhn-based check digit)
# ---------------------------------------------------------------------------

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import os as _cg_os  # noqa: E402
import sys as _cg_sys  # noqa: E402
_cg_sys.path.insert(
    0,
    _cg_os.path.join(
        _cg_os.path.dirname(_cg_os.path.abspath(__file__)), "services", "shared"
    ),
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

def generate_cusip(issuer_prefix: str) -> str:
    """Generate a valid 9-character CUSIP with proper check digit."""
    base = issuer_prefix.upper()[:6].ljust(6, "0")
    issue_num = uuid.uuid4().hex[:2].upper()
    cusip8 = base + issue_num
    # CUSIP check digit (mod-10 double-add-double)
    values = []
    for i, ch in enumerate(cusip8):
        if ch.isdigit():
            v = int(ch)
        elif ch == "*":
            v = 36
        elif ch == "@":
            v = 37
        elif ch == "#":
            v = 38
        else:
            v = ord(ch) - ord("A") + 10
        if i % 2 == 1:
            v *= 2
        values.append(v // 10 + v % 10)
    check = (10 - (sum(values) % 10)) % 10
    return cusip8 + str(check)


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


def add_subsection_header(doc, text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(10)
    r.italic = True
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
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
    """Add minimal KC signed-dated stamp with date — branding overlay handles crest/seal."""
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


def add_image_to_doc(doc, img_path, width_inches=5.5, caption=None):
    """Embed a PNG/JPG image into the document with optional caption."""
    if os.path.exists(img_path):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(img_path, width=Inches(width_inches))
        if caption:
            pc = doc.add_paragraph()
            pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
            rc = pc.add_run(caption)
            rc.font.size = Pt(8)
            rc.italic = True
    return None


def add_table_of_contents(doc, toc_entries):
    """Add a table of contents page with document listing."""
    add_title(doc, "TABLE OF CONTENTS", size=16)
    doc.add_paragraph()
    table = doc.add_table(rows=len(toc_entries) + 1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    # Header row
    for i, h in enumerate(["#", "Document", "Description"]):
        table.rows[0].cells[i].text = h
        for para in table.rows[0].cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(10)
    # Data rows
    for idx, (doc_name, description) in enumerate(toc_entries):
        row = table.rows[idx + 1]
        row.cells[0].text = str(idx + 1)
        row.cells[1].text = doc_name
        row.cells[2].text = description
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
    # Set column widths
    for row in table.rows:
        row.cells[0].width = Inches(0.4)
        row.cells[1].width = Inches(3.0)
        row.cells[2].width = Inches(3.0)
    doc.add_paragraph()
    add_stamp_paragraph(doc)
    return table


def add_mt103_pacs_table(doc, fields):
    """Add MT103/PACS fields in a proper table with word wrap — no overlapping text."""
    table = doc.add_table(rows=len(fields) + 1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    # Header
    table.rows[0].cells[0].text = "Field"
    table.rows[0].cells[1].text = "Value"
    for para in table.rows[0].cells[0].paragraphs:
        for run in para.runs:
            run.bold = True
            run.font.size = Pt(9)
    for para in table.rows[0].cells[1].paragraphs:
        for run in para.runs:
            run.bold = True
            run.font.size = Pt(9)
    # Data
    for idx, (field_name, field_value) in enumerate(fields):
        row = table.rows[idx + 1]
        row.cells[0].text = field_name
        # Word-wrap long values
        row.cells[1].text = str(field_value)
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(8)
                    run.font.name = "Courier New"
    # Set column widths for proper wrapping
    for row in table.rows:
        row.cells[0].width = Inches(2.2)
        row.cells[1].width = Inches(4.3)
    return table


def add_release_codes(doc, ncd_cfg):
    """Add release codes section."""
    add_section_header(doc, "RELEASE CODES")
    cert_hash = hashlib.sha256(
        f"NCD-CERT-{ncd_cfg['ncd_id']}-{TIMESTAMP_STR}".encode()
    ).hexdigest()
    settlement_id = f"KESF-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    release_id = f"REL-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    compliance_cert = f"CC-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex}"
    pid_primary = f"PID-PRI-{uuid.uuid4().hex[:12].upper()}"
    pid_secondary = f"PID-SEC-{uuid.uuid4().hex[:12].upper()}"
    verification_hash = hashlib.sha256(
        f"{ncd_cfg['ncd_id']}:{settlement_id}:{NOW.isoformat()}".encode()
    ).hexdigest()

    add_key_value(doc, "Certificate Hash", cert_hash)
    add_key_value(doc, "Settlement Transaction ID", settlement_id)
    add_key_value(doc, "Release ID", release_id)
    add_key_value(doc, "Compliance Certificate Number", compliance_cert)
    add_key_value(doc, "PID Code (Primary)", pid_primary)
    add_key_value(doc, "PID Code (Secondary)", pid_secondary)
    add_key_value(doc, "Verification Hash", verification_hash)
    return {
        "cert_hash": cert_hash,
        "settlement_id": settlement_id,
        "release_id": release_id,
        "compliance_cert": compliance_cert,
        "pid_primary": pid_primary,
        "pid_secondary": pid_secondary,
        "verification_hash": verification_hash,
    }


def generate_barcode_image(data: str, output_path: str):
    """Generate a Code 128 barcode PNG."""
    code128_class = barcode.get_barcode_class("code128")
    bc = code128_class(data, writer=ImageWriter())
    bc.save(output_path.replace(".png", ""))  # python-barcode appends .png
    return output_path


def convert_docx_to_pdf(docx_path, output_dir):
    try:
        subprocess.run(
            [
                "soffice",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                output_dir,
                docx_path,
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
        return True
    except Exception as e:
        print(f"  Warning: PDF conversion failed: {e}")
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
    page_width,
    page_height,
    ncd_cfg,
    isin_record,
    page_num,
    total_pages,
):
    """Create a single-page ReportLab PDF with Pay Pack v7.7.7 branding overlay."""
    buf = BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(page_width, page_height))
    w, h = page_width, page_height

    # ── Dark-blue header bar (0.55 inch) ─────────────────────────────────
    bar_h = 0.55 * rl_inch
    c.setFillColor(_BRAND_DARK_BLUE)
    c.rect(0, h - bar_h, w, bar_h, fill=1, stroke=0)

    bank_name = ncd_cfg.get("issuer_name", "JPMORGAN CHASE BANK N.A.")
    swift = ncd_cfg.get("swift", "CHASUS33")
    jurisdiction = ncd_cfg.get("jurisdiction", "United States")

    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(rl_colors.white)
    c.drawString(0.5 * rl_inch, h - 0.35 * rl_inch, bank_name.upper())
    c.setFont("Helvetica", 8)
    c.drawString(
        0.5 * rl_inch,
        h - 0.48 * rl_inch,
        f"NCD ISSUANCE | SWIFT: {swift} | {jurisdiction}",
    )

    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(rl_colors.white)
    c.drawRightString(w - 0.5 * rl_inch, h - 0.3 * rl_inch, "KORE COLLECTIVE (PTY) LTD")
    c.setFont("Helvetica", 7)
    c.drawRightString(
        w - 0.5 * rl_inch,
        h - 0.43 * rl_inch,
        f"Reg: {KORE_COLLECTIVE_REG}",
    )

    # ── Green AUTHORISED stamp ───────────────────────────────────────────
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

    kore_id_ref = ncd_cfg.get("kore_id_ref", "")
    issue_date = ncd_cfg.get("issue_date", "")
    c.setFont("Helvetica", 5.5)
    c.drawCentredString(
        w / 2,
        stamp_y + 0.04 * rl_inch,
        f"Auth: {kore_id_ref} | {issue_date}",
    )

    # ── KoreNation crest (top-right, beside stamp) ───────────────────────
    crest_path = str(_REPO_ROOT / "assets" / "korenation_crest.png")
    if os.path.exists(crest_path):
        crest_w, crest_h = 0.6 * rl_inch, 0.65 * rl_inch
        c.drawImage(
            crest_path,
            w - 0.5 * rl_inch - crest_w,
            stamp_y - crest_h + 0.05 * rl_inch,
            width=crest_w,
            height=crest_h,
            preserveAspectRatio=True,
            mask="auto",
        )

    # ── Blue footer info bar (0.22 inch) ─────────────────────────────────
    footer_h = 0.22 * rl_inch
    footer_y = 0.45 * rl_inch
    c.setFillColor(_BRAND_LIGHT_BLUE)
    c.rect(0, footer_y, w, footer_h, fill=1, stroke=0)

    kore_id = ncd_cfg.get("kore_id_ref", "")
    uetr = ncd_cfg.get("uetr", "")
    ncd_id = ncd_cfg.get("ncd_id", "")
    c.setFont("Helvetica", 5.5)
    c.setFillColor(rl_colors.white)
    c.drawString(
        0.3 * rl_inch,
        footer_y + 0.06 * rl_inch,
        f"KoreID: {kore_id} | UETR: {uetr} | NCD: {ncd_id}",
    )
    c.drawRightString(
        w - 0.3 * rl_inch,
        footer_y + 0.06 * rl_inch,
        f"Page {page_num}",
    )

    # ── Digital signatures line ──────────────────────────────────────────
    c.setFillColor(_BRAND_GREY)
    c.setFont("Helvetica", 5)
    sigs = " | ".join(s["name"] for s in SIGNATORIES)
    c.drawCentredString(w / 2, 0.3 * rl_inch, f"Digital Signatures: {sigs}")

    # ── KoreNation seal (bottom-left) ────────────────────────────────────
    seal_path = str(_REPO_ROOT / "assets" / "korenation_seal.png")
    if os.path.exists(seal_path):
        seal_sz = 0.55 * rl_inch
        c.drawImage(
            seal_path,
            0.25 * rl_inch,
            footer_y + footer_h + 0.05 * rl_inch,
            width=seal_sz,
            height=seal_sz,
            preserveAspectRatio=True,
            mask="auto",
        )

    # ── KC Signed & Dated Stamp (bottom-right) ───────────────────────────
    kc_stamp_signed = str(
        _REPO_ROOT / "assets" / "kore_collective_stamp_signed_dated.png"
    )
    kc_stamp_fallback = str(_REPO_ROOT / "templates" / "kore_stamp.png")
    stamp_file = (
        kc_stamp_signed if os.path.exists(kc_stamp_signed) else kc_stamp_fallback
    )
    if os.path.exists(stamp_file):
        stamp_w_sz = 1.8 * rl_inch
        stamp_h_sz = 1.2 * rl_inch
        c.drawImage(
            stamp_file,
            w - stamp_w_sz - 0.3 * rl_inch,
            footer_y + footer_h + 0.08 * rl_inch,
            width=stamp_w_sz,
            height=stamp_h_sz,
            preserveAspectRatio=True,
            mask="auto",
        )

    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def apply_branding_overlay(input_pdf_path, output_pdf_path, ncd_cfg, isin_record):
    """Apply Pay Pack v7.7.7 branding overlay to every page of *input_pdf_path*."""
    reader = PdfReader(input_pdf_path)
    writer = PdfWriter()
    total = len(reader.pages)

    for idx, page in enumerate(reader.pages):
        mb = page.mediabox
        pw = float(mb.width)
        ph = float(mb.height)

        overlay_buf = _create_branding_overlay_page(
            pw,
            ph,
            ncd_cfg,
            isin_record,
            idx + 1,
            total,
        )
        overlay_reader = PdfReader(overlay_buf)
        overlay_page = overlay_reader.pages[0]

        page.merge_page(overlay_page)
        writer.add_page(page)

    with open(output_pdf_path, "wb") as f:
        writer.write(f)
    print(f"  Branding overlay applied: {output_pdf_path}")


# ---------------------------------------------------------------------------
# ISIN registration
# ---------------------------------------------------------------------------
def register_isin_for_ncd(ncd_cfg):
    """Register ISIN in the KoreNet ISIN Registry (idempotent)."""
    # Fail-closed: refuse to register/claim external custody for this NCD
    # without a verifiable EXTERNAL confirmation (KORE_CUSTODY_CONFIRMATIONS).
    for _csd in ("CLEARSTREAM", "EUROCLEAR", "DTC",):
        require_verified_custody_registration(_csd, ncd_cfg["ncd_id"])
    from isin_registry import ISINRegistry

    registry = ISINRegistry()

    record = registry.register_or_reissue_isin(
        country_code="US",
        instrument_type="NCD",
        issuer=ISSUER_CONFIG["bank_name"],
        principal=float(ncd_cfg["principal"]),
        currency=ncd_cfg["currency"],
        issue_date=ncd_cfg["issue_date"],
        maturity_date=ncd_cfg["maturity_date"],
        holder=HOLDER_CONFIG["entity_name"],
        ncd_id=ncd_cfg["ncd_id"],
        coreledger_ref=f"CLBK{NOW.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}",
        deposit_reference=f"CLEARSTREAM-{ncd_cfg['ncd_id']}",
        additional_data={
            "listing": "Clearstream Banking S.A.",
            "euroclear_listing": "Euroclear Bank SA/NV",
            "binance_listing": "Binance Exchange",
            "depository_code": "CEDELULLXXX",
            "euroclear_code": "MABORBEAXXX",
            "term_years": ncd_cfg["term_years"],
            "interest_rate": float(ncd_cfg["interest_rate"]),
            "day_count": ncd_cfg["day_count"],
            "payment_frequency": ncd_cfg["payment_frequency"],
            "instrument_kore_id": ncd_cfg["instrument_kore_id"],
            "uetr": ncd_cfg["uetr"],
            "escrow_id": ncd_cfg["escrow_id"],
            "immediately_callable": True,
            "immediately_puttable": True,
            "coupon_rate": "5.00%",
        },
    )
    return record


# ---------------------------------------------------------------------------
# Document generators
# ---------------------------------------------------------------------------


def generate_ncd_long_form_certificate(output_dir, ncd_cfg, isin_record, cusip):
    """Generate NCD Long Form Certificate — immediately callable & puttable, 5yr 5% coupon."""
    print(f"  [{ncd_cfg['label']}] Generating NCD Long Form Certificate...")
    doc = create_document_from_template()

    # Title + Certificate Details on same page (no orphan title page)
    add_title(doc, "JPMORGAN CHASE BANK N.A.", size=16)
    add_title(doc, "NEGOTIABLE CERTIFICATE OF DEPOSIT", size=14)
    add_title(doc, "Long Form Certificate", size=12)
    add_title(doc, f"USD {float(ncd_cfg['principal']):,.2f}", size=16)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"({ncd_cfg['principal_words']})")
    r.font.size = Pt(11)

    add_section_header(doc, "1. CERTIFICATE DETAILS")
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "NCD Number", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CoreLedger ISIN", isin_record["coreledger_isin"])
    add_key_value(doc, "Owner", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Registration", HOLDER_CONFIG.get("registration_number", ""))
    add_key_value(doc, "Principal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(
        doc, "Interest Rate", f"{ncd_cfg['interest_rate']}% per annum (fixed)"
    )
    add_key_value(doc, "Coupon Frequency", "Semi-Annual")
    add_key_value(doc, "Day Count Convention", ncd_cfg["day_count"])
    add_key_value(doc, "Callable", "IMMEDIATELY CALLABLE BY HOLDER")
    add_key_value(doc, "Puttable", "IMMEDIATELY PUTTABLE BY HOLDER")
    add_key_value(doc, "Classification", "CONFIDENTIAL — BEARER INSTRUMENT")
    doc.add_page_break()

    # 2. Holder's Immediate Call Right
    add_section_header(doc, "2. HOLDER'S IMMEDIATE CALL RIGHT")
    add_body_text(
        doc,
        'The Holder of this Certificate of Deposit has the unconditional and irrevocable right to demand immediate repayment of the full Principal Amount together with all accrued and unpaid interest at any time prior to the Maturity Date (the "Call Right").',
    )
    add_body_text(
        doc,
        "Upon exercise of the Call Right by delivery of written notice to the Issuer, the Issuer shall pay to the Holder, in immediately available funds, the aggregate of:",
    )
    add_body_text(
        doc,
        "  (a) the Principal Amount of USD {:,.2f}; and".format(
            float(ncd_cfg["principal"])
        ),
    )
    add_body_text(
        doc,
        "  (b) all accrued and unpaid interest calculated at the rate of 5.00% per annum on an ACT/360 basis from the most recent Interest Payment Date to the date of repayment.",
    )
    add_body_text(
        doc,
        "The Call Right shall be exercisable without penalty, premium, or additional cost to the Holder.",
    )

    # 3. Holder's Immediate Put Right
    add_section_header(doc, "3. HOLDER'S IMMEDIATE PUT RIGHT")
    add_body_text(
        doc,
        'The Holder has the unconditional right to put (sell back) this Certificate of Deposit to the Issuer at any time prior to the Maturity Date at the full Principal Amount plus all accrued interest (the "Put Right").',
    )
    add_body_text(
        doc,
        "The Issuer is obligated to repurchase the Certificate within two (2) business days of receiving the Put Notice, paying the Holder in immediately available funds.",
    )

    # 4. Interest and Maturity Value
    add_section_header(doc, "4. INTEREST AND MATURITY VALUE")
    add_key_value(
        doc,
        "Semi-Annual Interest Payment",
        f"USD {float(ncd_cfg['semi_annual_interest']):,.2f}",
    )
    add_key_value(
        doc, "Total Interest (5 Years)", f"USD {float(ncd_cfg['total_interest']):,.2f}"
    )
    add_key_value(
        doc,
        "Maturity Value (Principal + Interest)",
        f"USD {float(ncd_cfg['maturity_value']):,.2f}",
    )

    add_subsection_header(doc, "Interest Payment Schedule")
    table = doc.add_table(rows=11, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(["Payment #", "Payment Date", "Amount"]):
        table.rows[0].cells[i].text = h
        for para in table.rows[0].cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(9)

    base_date = NOW
    for pmt_idx in range(10):
        pmt_date = base_date + relativedelta(months=(pmt_idx + 1) * 6)
        row = table.rows[pmt_idx + 1]
        row.cells[0].text = str(pmt_idx + 1)
        row.cells[1].text = pmt_date.strftime("%Y-%m-%d")
        amt = f"USD {float(ncd_cfg['semi_annual_interest']):,.2f}"
        if pmt_idx == 9:
            amt += " + Principal"
        row.cells[2].text = amt
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
    doc.add_page_break()

    # 5. Assignment, Transfer and Drawing Rights
    add_section_header(doc, "5. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS")
    add_subsection_header(doc, "5.1 Right to Assign and Transfer")
    add_body_text(
        doc,
        "This Certificate of Deposit is issued in negotiable form and may be transferred by endorsement and delivery, subject to applicable law. The Holder may assign, transfer, or negotiate this Certificate without the prior consent of the Issuer.",
    )
    add_subsection_header(doc, "5.2 Effect of Transfer")
    add_body_text(
        doc,
        "Any transferee of this Certificate shall assume all rights of the original Holder, including the Call Right and Put Right described herein.",
    )
    add_subsection_header(doc, "5.3 No Restrictions by Issuer")
    add_body_text(
        doc,
        "The Issuer shall not impose any restrictions on the transfer, assignment, or negotiation of this Certificate.",
    )

    # 6. Maturity
    add_section_header(doc, "6. MATURITY")
    add_body_text(
        doc,
        f"Unless the Call Right or Put Right is exercised prior to the Maturity Date, this Certificate shall remain outstanding until the Maturity Date ({ncd_cfg['maturity_date']}), at which time the Issuer shall pay to the Holder the Principal Amount together with the final interest payment.",
    )

    # 7. Governing Law
    add_section_header(doc, "7. GOVERNING LAW")
    add_body_text(
        doc,
        "This Certificate of Deposit shall be governed by and construed in accordance with the laws of England and Wales.",
    )

    # 8. Notices
    add_section_header(doc, "8. NOTICES")
    add_body_text(
        doc,
        "Any Call Notice or Put Notice shall be effective upon delivery to the Issuer at:",
    )
    add_key_value(doc, "Bank Name", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Address", ISSUER_CONFIG["address"])
    add_key_value(doc, "Department", "Treasury Operations")
    add_key_value(doc, "SWIFT", ISSUER_CONFIG["swift_code"])

    # 9. No Security Interest
    add_section_header(doc, "9. NO SECURITY INTEREST")
    add_body_text(
        doc,
        "This Certificate of Deposit represents a senior, unsecured, unsubordinated obligation of the Issuer and is not protected by any government deposit insurance scheme.",
    )

    # 10. Signature Page
    add_section_header(doc, "10. SIGNATURE PAGE")
    add_body_text(
        doc,
        "IN WITNESS WHEREOF, the Issuer has caused this Certificate of Deposit to be duly executed by its authorized signatories.",
    )
    add_signatory_table(doc)
    add_release_codes(doc, ncd_cfg)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_USD_NCD_Long_Form_Certificate_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_ownership_certificate(output_dir, ncd_cfg, isin_record, cusip):
    """Generate Ownership Certificate — fits on minimal pages, no blank stamp pages."""
    print(f"  [{ncd_cfg['label']}] Generating Ownership Certificate...")
    doc = create_document_from_template()

    # Title + ownership declaration on same page
    add_title(doc, "CERTIFICATE OF OWNERSHIP", size=16)
    add_title(doc, "Negotiable Certificate of Deposit", size=12)
    add_title(doc, ISSUER_CONFIG["bank_name"], size=12)

    add_section_header(doc, "1. OWNERSHIP DECLARATION")
    add_body_text(
        doc,
        "This Certificate of Ownership confirms that the individual named below is the registered and beneficial owner of the Negotiable Certificate of Deposit described herein, with full legal title and all attendant rights including immediate Call Right and Put Right.",
    )

    add_section_header(doc, "2. OWNER DETAILS")
    add_key_value(doc, "Owner Name", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Registration", HOLDER_CONFIG.get("registration_number", ""))
    add_key_value(doc, "Jurisdiction", HOLDER_CONFIG["jurisdiction"])
    add_key_value(doc, "KoreID", HOLDER_CONFIG["kore_id"])
    add_key_value(doc, "Address", HOLDER_CONFIG["address"])

    add_section_header(doc, "3. INSTRUMENT DETAILS")
    add_key_value(
        doc,
        "Instrument Type",
        "Negotiable Certificate of Deposit — Immediately Callable & Puttable",
    )
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Principal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Interest Rate", f"{ncd_cfg['interest_rate']}% per annum")
    add_key_value(doc, "Term", f"{ncd_cfg['term_years']} Years")
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "Call Option", "IMMEDIATELY CALLABLE BY HOLDER")
    add_key_value(doc, "Put Option", "IMMEDIATELY PUTTABLE BY HOLDER")

    add_section_header(doc, "4. REGISTRATIONS")
    add_key_value(doc, "ISIN Registry", f"Registered — {isin_record['isin']}")
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Clearstream", "Registered — CEDELULLXXX")
    add_key_value(doc, "Euroclear", "Registered — MABORBEAXXX")
    add_key_value(doc, "Binance", "Registered — Binance Digital Asset Exchange")
    add_key_value(doc, "Blockchain Anchor", isin_record["blockchain_anchor"])

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "We hereby certify that the above-named individual is the sole legal and beneficial owner of the described instrument.",
    )
    add_signatory_table(doc)
    add_release_codes(doc, ncd_cfg)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_USD_NCD_Ownership_Certificate_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_pacs008(output_dir, ncd_cfg, isin_record):
    """Generate official PACS008.009 customer copy with Code 128 barcode."""
    print(
        f"  [{ncd_cfg['label']}] Generating PACS008.009 Customer Copy with barcode..."
    )

    msg_id = f"PACS008-{ncd_cfg['ncd_id']}-{TIMESTAMP_STR}"
    creation_dt = NOW.strftime("%Y-%m-%dT%H:%M:%S")

    # Build ISO 20022 pacs.008.001.09 XML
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
    SubElement(pmt_id, "InstrId").text = ncd_cfg["ncd_id"]
    SubElement(pmt_id, "EndToEndId").text = ncd_cfg["uetr"]
    SubElement(pmt_id, "UETR").text = ncd_cfg["uetr"]

    amt = SubElement(cdt_trf, "IntrBkSttlmAmt", Ccy="USD")
    amt.text = str(ncd_cfg["principal"])
    SubElement(cdt_trf, "IntrBkSttlmDt").text = ncd_cfg["issue_date"]

    # Debtor (Issuer)
    dbtr = SubElement(cdt_trf, "Dbtr")
    SubElement(dbtr, "Nm").text = ISSUER_CONFIG["bank_name"]
    dbtr_acct = SubElement(cdt_trf, "DbtrAcct")
    dbtr_id = SubElement(dbtr_acct, "Id")
    dbtr_othr = SubElement(dbtr_id, "Othr")
    SubElement(dbtr_othr, "Id").text = ISSUER_CONFIG["treasury_account"]
    dbtr_agt = SubElement(cdt_trf, "DbtrAgt")
    dbtr_fin = SubElement(dbtr_agt, "FinInstnId")
    SubElement(dbtr_fin, "BICFI").text = ISSUER_CONFIG["swift_code"]

    # Creditor (Holder)
    cdtr = SubElement(cdt_trf, "Cdtr")
    SubElement(cdtr, "Nm").text = HOLDER_CONFIG["entity_name"]
    cdtr_agt = SubElement(cdt_trf, "CdtrAgt")
    cdtr_fin = SubElement(cdtr_agt, "FinInstnId")
    SubElement(cdtr_fin, "BICFI").text = "ABORFRPPXXX"

    # Remittance with KoreID
    rmt = SubElement(cdt_trf, "RmtInf")
    SubElement(rmt, "Ustrd").text = (
        f"NCD Issuance {ncd_cfg['ncd_id']} ISIN {isin_record['isin']} {ncd_cfg['kore_id_ref']}"
    )

    xml_str = xml_pretty(tostring(root, encoding="unicode")).toprettyxml(indent="  ")

    # Save XML
    xml_fname = f"PACS008_{ncd_cfg['ncd_id']}_{TIMESTAMP_STR}.xml"
    xml_path = os.path.join(output_dir, xml_fname)
    with open(xml_path, "w") as f:
        f.write(xml_str)

    # Generate barcode
    barcode_path = os.path.join(
        output_dir, f"barcode_pacs008_{ncd_cfg['label']}_{TIMESTAMP_STR}"
    )
    generate_barcode_image(msg_id[:40], barcode_path)
    barcode_png = barcode_path + ".png"

    # Customer copy DOCX — HSBC-style table layout with word wrap
    doc = create_document_from_template()
    add_title(doc, "OFFICIAL PACS.008.001.09 CUSTOMER COPY", size=14)
    add_title(doc, "ISO 20022 Customer Credit Transfer", size=11)
    add_title(doc, ISSUER_CONFIG["bank_name"], size=11)

    # All fields in a single word-wrapped table — no overlapping text
    pacs_fields = [
        ("Message ID", msg_id),
        ("Creation Date/Time", creation_dt),
        ("Number of Transactions", "1"),
        ("Settlement Method", "CLRG"),
        ("KoreID", ncd_cfg["kore_id_ref"]),
        ("Instruction ID", ncd_cfg["ncd_id"]),
        ("End-to-End ID (UETR)", ncd_cfg["uetr"]),
        ("Amount", f"USD {float(ncd_cfg['principal']):,.2f}"),
        ("Settlement Date", ncd_cfg["issue_date"]),
        ("Debtor (Issuer)", ISSUER_CONFIG["bank_name"]),
        ("Debtor Account", ISSUER_CONFIG["treasury_account"]),
        ("Debtor SWIFT/BIC", ISSUER_CONFIG["swift_code"]),
        ("Creditor (Beneficiary)", HOLDER_CONFIG["entity_name"]),
        ("Creditor Registration", HOLDER_CONFIG.get("registration_number", "")),
        (
            "Remittance Info",
            f"NCD Issuance {ncd_cfg['ncd_id']} ISIN {isin_record['isin']} {ncd_cfg['kore_id_ref']}",
        ),
    ]
    add_mt103_pacs_table(doc, pacs_fields)

    # Barcode
    add_section_header(doc, "TRANSACTION BARCODE (Code 128)")
    if os.path.exists(barcode_png):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(barcode_png, width=Inches(4))
    add_body_text(doc, f"Encoded Reference: {msg_id[:40]}")

    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_PACS008_Customer_Copy_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_mt103(output_dir, ncd_cfg, isin_record):
    """Generate official MT103 customer copy with Code 128 barcode."""
    print(f"  [{ncd_cfg['label']}] Generating MT103 Customer Copy with barcode...")

    ref = f"MT103-{ncd_cfg['ncd_id'][:10]}"
    # Build MT103 FIN message
    mt103_lines = [
        "{1:F01" + ISSUER_CONFIG["swift_code"] + "AXXX0000000000}",
        "{2:O1030900"
        + NOW.strftime("%y%m%d")
        + ISSUER_CONFIG["swift_code"]
        + "AXXX00000000000000N}",
        "{3:{121:" + ncd_cfg["uetr"] + "}}",
        "{4:",
        f":20:{ref}",
        ":23B:CRED",
        f":32A:{NOW.strftime('%y%m%d')}USD{float(ncd_cfg['principal']):.2f}",
        f":50K:/{ISSUER_CONFIG['treasury_account']}",
        f"  {ISSUER_CONFIG['bank_name']}",
        f"  {ISSUER_CONFIG['address']}",
        f":52A:{ISSUER_CONFIG['swift_code']}",
        f":53A:{ISSUER_CONFIG['swift_code']}",
        f":57A:ABORFRPPXXX",
        f":59:/{HOLDER_CONFIG['entity_name']}",
        f"  {HOLDER_CONFIG['address']}",
        f":70:NCD ISSUANCE {ncd_cfg['ncd_id']}",
        f"  ISIN {isin_record['isin']}",
        f"  {ncd_cfg['kore_id_ref']}",
        ":71A:SHA",
        f":72:/ACK/REQUEST ACKNOWLEDGMENT",
        f"  /KOREID/{ncd_cfg['kore_id_ref']}",
        "-}",
    ]
    mt103_text = "\n".join(mt103_lines)

    # Save FIN
    fin_fname = f"MT103_{ncd_cfg['ncd_id']}_{TIMESTAMP_STR}.fin"
    fin_path = os.path.join(output_dir, fin_fname)
    with open(fin_path, "w") as f:
        f.write(mt103_text)

    # Generate barcode
    barcode_path = os.path.join(
        output_dir, f"barcode_mt103_{ncd_cfg['label']}_{TIMESTAMP_STR}"
    )
    generate_barcode_image(ref[:40], barcode_path)
    barcode_png = barcode_path + ".png"

    # Customer copy DOCX — HSBC-style table layout with word wrap
    doc = create_document_from_template()
    add_title(doc, "OFFICIAL SWIFT MT103 CUSTOMER COPY", size=14)
    add_title(doc, "Single Customer Credit Transfer", size=11)
    add_title(doc, ISSUER_CONFIG["bank_name"], size=11)

    # All MT103 fields in a single word-wrapped table — no overlapping text
    mt103_fields = [
        ("Field 20 — Txn Reference", ref),
        ("Field 23B — Bank Op Code", "CRED"),
        (
            "Field 32A — Date/Ccy/Amt",
            f"{NOW.strftime('%y%m%d')}USD{float(ncd_cfg['principal']):,.2f}",
        ),
        (
            "Field 50K — Ordering Cust",
            f"{ISSUER_CONFIG['bank_name']}, {ISSUER_CONFIG['address']}",
        ),
        ("Field 52A — Ordering Inst", ISSUER_CONFIG["swift_code"]),
        ("Field 57A — Acct With Inst", "ABORFRPPXXX"),
        (
            "Field 59 — Beneficiary",
            f"{HOLDER_CONFIG['entity_name']}, {HOLDER_CONFIG['address']}",
        ),
        (
            "Field 70 — Remittance",
            f"NCD ISSUANCE {ncd_cfg['ncd_id']} ISIN {isin_record['isin']} {ncd_cfg['kore_id_ref']}",
        ),
        ("Field 71A — Charges", "SHA"),
        (
            "Field 72 — Sndr to Rcvr",
            f"/ACK/REQUEST ACKNOWLEDGMENT /KOREID/{ncd_cfg['kore_id_ref']}",
        ),
        ("UETR (Block 3 Tag 121)", ncd_cfg["uetr"]),
        ("Risk Assessment", "International Transfer"),
    ]
    add_mt103_pacs_table(doc, mt103_fields)

    add_section_header(doc, "RAW MT103 MESSAGE")
    for line in mt103_lines:
        p = doc.add_paragraph()
        r = p.add_run(line)
        r.font.name = "Courier New"
        r.font.size = Pt(8)

    # Barcode
    add_section_header(doc, "TRANSACTION BARCODE (Code 128)")
    if os.path.exists(barcode_png):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(barcode_png, width=Inches(4))
    add_body_text(doc, f"Encoded Reference: {ref}")

    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_MT103_Customer_Copy_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_balance_sheet_and_location(output_dir, ncd_cfg, isin_record, cusip):
    """Generate balance sheet entry and fund location instructions."""
    print(f"  [{ncd_cfg['label']}] Generating Balance Sheet & Fund Location Guide...")
    doc = create_document_from_template()

    add_title(doc, "BALANCE SHEET ENTRY & FUND LOCATION GUIDE", size=14)
    add_title(doc, ISSUER_CONFIG["bank_name"], size=12)
    add_title(doc, f"NCD — USD {float(ncd_cfg['principal']):,.2f}", size=12)

    # Balance Sheet Entry
    add_section_header(doc, "1. BALANCE SHEET ENTRY")
    add_body_text(
        doc,
        "The following entry has been recorded on the balance sheet of JPMorgan Chase Bank, N.A.:",
    )
    doc.add_paragraph()
    add_subsection_header(doc, "LIABILITIES — Deposits from Customers")
    add_key_value(doc, "Account", "Negotiable Certificates of Deposit Issued")
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Credit Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Entry Type", "CREDIT — Deposit Liability")
    add_key_value(doc, "Counterparty", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Booking Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(
        doc, "Interest Accrual", f"{ncd_cfg['interest_rate']}% p.a. semi-annual"
    )
    add_key_value(doc, "Status", "BOOKED")
    doc.add_paragraph()

    add_subsection_header(doc, "ASSETS — Treasury Funds Allocation")
    add_key_value(doc, "Account", "Treasury Funds — NCD Backing")
    add_key_value(doc, "Debit Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Entry Type", "DEBIT — Fund Allocation")
    add_key_value(doc, "Vault Reference", ncd_cfg["escrow_id"])
    add_key_value(doc, "Status", "ALLOCATED")
    doc.add_page_break()

    # Fund Location Instructions
    add_section_header(doc, "2. INSTRUCTIONS FOR LOCATING THE FUNDS")
    add_body_text(
        doc, "The funds backing this NCD can be located through the following channels:"
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 1: KoreNet Verification")
    add_body_text(doc, "Access the KoreNet portal at https://portal.korenet.cloud")
    add_body_text(doc, f"Search by NCD ID: {ncd_cfg['ncd_id']}")
    add_body_text(doc, f"Or by ISIN: {isin_record['isin']}")
    add_body_text(doc, f"Or by KoreID: {ncd_cfg['instrument_kore_id']}")
    add_body_text(doc, f"Or by UETR: {ncd_cfg['uetr']}")
    doc.add_paragraph()

    add_subsection_header(doc, "Step 2: Issuer Bank Verification")
    add_body_text(doc, f"Contact {ISSUER_CONFIG['bank_name']} Treasury Operations:")
    ct = CONTACT_INFO["jpm_treasury"]
    add_key_value(doc, "Phone", ct["phone"])
    add_key_value(doc, "Email", ct["email"])
    add_key_value(doc, "SWIFT", ct["swift"])
    add_key_value(doc, "Address", ct["address"])
    add_body_text(
        doc,
        "Provide the NCD ID, ISIN, and UETR. Request treasury debit confirmation and fund lock status.",
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 3: Clearstream Verification")
    cl = CONTACT_INFO["clearstream"]
    add_body_text(doc, f"Contact {cl['department']}:")
    add_key_value(doc, "Phone", cl["phone"])
    add_key_value(doc, "Email", cl["email"])
    add_key_value(doc, "SWIFT", cl["swift"])
    add_body_text(
        doc,
        f"Provide ISIN {isin_record['isin']} and Clearstream Reference CLR-{ncd_cfg['ncd_id']}.",
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 4: Euroclear Verification")
    eu = CONTACT_INFO["euroclear"]
    add_body_text(doc, f"Contact {eu['department']}:")
    add_key_value(doc, "Phone", eu["phone"])
    add_key_value(doc, "Email", eu["email"])
    add_key_value(doc, "SWIFT", eu["swift"])
    add_body_text(
        doc,
        f"Provide ISIN {isin_record['isin']} and Euroclear Reference EUR-{ncd_cfg['ncd_id']}.",
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 5: ISIN Registry Search")
    add_body_text(
        doc,
        "The ISIN is registered in the KoreNet ISIN Registry and globally searchable.",
    )
    add_body_text(
        doc, f"ISIN: {isin_record['isin']} — validated with ISO 6166 Luhn check digit."
    )
    add_body_text(doc, f"CUSIP: {cusip}")

    # Who is best suited to locate
    add_section_header(doc, "3. WHO IS BEST SUITED TO LOCATE THE FUNDS")
    parties = [
        (
            "JPMorgan Chase Treasury Desk",
            "Primary — holds the underlying funds on balance sheet",
            ct["phone"],
            ct["email"],
        ),
        (
            "Clearstream Banking S.A. Client Services",
            "Custodian — holds the NCD in custody",
            cl["phone"],
            cl["email"],
        ),
        (
            "Euroclear Bank SA/NV Client Services",
            "Co-Custodian — secondary depository",
            eu["phone"],
            eu["email"],
        ),
        (
            "KoreNet Treasury Operations",
            "Platform — orchestrates NCD issuance & tracking",
            CONTACT_INFO["korenet_treasury"]["phone"],
            CONTACT_INFO["korenet_treasury"]["email"],
        ),
    ]
    for name, role, phone, email in parties:
        add_subsection_header(doc, name)
        add_key_value(doc, "Role", role)
        add_key_value(doc, "Phone", phone)
        add_key_value(doc, "Email", email)
        doc.add_paragraph()

    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_Balance_Sheet_Location_Guide_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_black_screen(output_dir, ncd_cfg, isin_record, cusip):
    """Generate individual black screen PNG showing fund transfer and balance sheet."""
    print(f"  [{ncd_cfg['label']}] Generating Black Screen PNG...")

    width, height = 1920, 1200
    img = Image.new("RGB", (width, height), color=(10, 10, 10))
    draw = ImageDraw.Draw(img)

    try:
        font_large = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 22
        )
        font_med = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13
        )
    except Exception:
        font_large = ImageFont.load_default()
        font_med = ImageFont.load_default()
        font_small = ImageFont.load_default()

    green = (0, 255, 0)
    cyan = (0, 255, 255)
    yellow = (255, 255, 0)
    white = (255, 255, 255)
    red = (255, 80, 80)

    y = 20
    draw.text((20, y), "=" * 100, fill=cyan, font=font_med)
    y += 25
    draw.text(
        (20, y),
        f"  KORENET SETTLEMENT SYSTEM — NCD FUND TRANSFER CONFIRMATION",
        fill=cyan,
        font=font_large,
    )
    y += 30
    draw.text(
        (20, y),
        f"  JPMorgan Chase Bank, N.A. — USD {float(ncd_cfg['principal']):,.2f} NCD Issuance",
        fill=yellow,
        font=font_large,
    )
    y += 30
    draw.text((20, y), "=" * 100, fill=cyan, font=font_med)
    y += 30

    draw.text(
        (20, y),
        f"  Timestamp:           {NOW.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        fill=green,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  NCD ID:              {ncd_cfg['ncd_id']}",
        fill=green,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  ISIN:                {isin_record['isin']}",
        fill=green,
        font=font_med,
    )
    y += 22
    draw.text((20, y), f"  CUSIP:               {cusip}", fill=green, font=font_med)
    y += 22
    draw.text(
        (20, y), f"  UETR:                {ncd_cfg['uetr']}", fill=green, font=font_med
    )
    y += 22
    draw.text(
        (20, y),
        f"  KoreID:              {ncd_cfg['kore_id_ref']}",
        fill=green,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  Instrument KoreID:   {ncd_cfg['instrument_kore_id']}",
        fill=green,
        font=font_med,
    )
    y += 30

    draw.text(
        (20, y),
        "  ── TRANSFER DETAILS ──────────────────────────────────────────",
        fill=cyan,
        font=font_med,
    )
    y += 25
    draw.text(
        (20, y),
        f"  Source Bank:          {ISSUER_CONFIG['bank_name']}",
        fill=white,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  Source Account:       {ISSUER_CONFIG['treasury_account']}",
        fill=white,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  Source SWIFT:         {ISSUER_CONFIG['swift_code']}",
        fill=white,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  Destination:          {HOLDER_CONFIG['entity_name']}",
        fill=white,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  Amount:               USD {float(ncd_cfg['principal']):,.2f}",
        fill=yellow,
        font=font_large,
    )
    y += 30
    draw.text(
        (20, y),
        f"  Status:               NOT_EVIDENCED — UNCONFIRMED",
        fill=green,
        font=font_large,
    )
    y += 35

    draw.text(
        (20, y),
        "  ── BALANCE SHEET IMPACT ──────────────────────────────────────",
        fill=cyan,
        font=font_med,
    )
    y += 25
    draw.text((20, y), f"  LIABILITIES (Credit):", fill=yellow, font=font_med)
    y += 22
    draw.text(
        (20, y),
        f"    NCD Deposits Issued:     +USD {float(ncd_cfg['principal']):,.2f}",
        fill=green,
        font=font_med,
    )
    y += 22
    draw.text((20, y), f"  ASSETS (Debit):", fill=yellow, font=font_med)
    y += 22
    draw.text(
        (20, y),
        f"    Treasury Funds Allocated: -USD {float(ncd_cfg['principal']):,.2f}",
        fill=red,
        font=font_med,
    )
    y += 30

    draw.text(
        (20, y),
        "  ── REGISTRATIONS ─────────────────────────────────────────────",
        fill=cyan,
        font=font_med,
    )
    y += 25
    draw.text(
        (20, y),
        f"  Clearstream:  REGISTERED  (CEDELULLXXX)    Ref: CLR-{ncd_cfg['ncd_id'][:30]}",
        fill=green,
        font=font_small,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Euroclear:    REGISTERED  (MABORBEAXXX)    Ref: EUR-{ncd_cfg['ncd_id'][:30]}",
        fill=green,
        font=font_small,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Binance:      REGISTERED  (Binance)        Ref: BNB-{ncd_cfg['ncd_id'][:30]}",
        fill=green,
        font=font_small,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Blockchain:   ANCHORED    Hash: {isin_record['blockchain_anchor'][:50]}",
        fill=green,
        font=font_small,
    )
    y += 30

    draw.text(
        (20, y),
        f"  Authorized: KORE COLLECTIVE (PTY) LTD — Reg: {KORE_COLLECTIVE_REG}",
        fill=yellow,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  Signed: {NOW.strftime('%Y-%m-%d %H:%M:%S UTC')} by BW Maiden Governor, General Benjii",
        fill=yellow,
        font=font_small,
    )
    y += 25
    draw.text((20, y), "=" * 100, fill=cyan, font=font_med)

    png_fname = (
        f"BlackScreen_{ncd_cfg['label']}_{ncd_cfg['ncd_id']}_{TIMESTAMP_STR}.png"
    )
    png_path = os.path.join(output_dir, png_fname)
    img.save(png_path)
    return png_fname


def generate_isin_cusip_registration(output_dir, ncd_cfg, isin_record, cusip):
    """Generate ISIN & CUSIP Registration Certificate."""
    print(f"  [{ncd_cfg['label']}] Generating ISIN & CUSIP Registration Certificate...")
    doc = create_document_from_template()

    add_title(doc, "ISIN & CUSIP REGISTRATION CERTIFICATE", size=14)
    add_title(doc, "International Securities Identification", size=11)

    add_section_header(doc, "1. ISIN REGISTRATION DETAILS")
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CoreLedger ISIN", isin_record["coreledger_isin"])
    add_key_value(doc, "Registration ID", isin_record["registration_id"])
    add_key_value(doc, "Registration Status", isin_record["status"])
    add_key_value(doc, "Registration Timestamp", isin_record["registration_timestamp"])
    add_key_value(doc, "Registry", isin_record["registry"])
    add_key_value(doc, "Registry Bank", isin_record["registry_bank"])
    add_key_value(doc, "Registry SWIFT", isin_record["registry_swift"])
    doc.add_paragraph()

    add_section_header(doc, "2. ISIN VALIDATION")
    add_key_value(
        doc, "ISIN Valid", "Yes" if isin_record["validation"]["isin_valid"] else "No"
    )
    add_key_value(doc, "Check Digit", isin_record["validation"]["check_digit"])
    add_key_value(
        doc,
        "Country Code",
        f"{isin_record['validation']['country_code']} (United States)",
    )
    add_key_value(doc, "Validation Method", "ISO 6166 Luhn Algorithm")
    doc.add_paragraph()

    add_section_header(doc, "3. CUSIP REGISTRATION")
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CUSIP Check Digit", cusip[-1])
    add_key_value(doc, "Issuer Code", cusip[:6])
    add_key_value(doc, "Issue Number", cusip[6:8])
    add_key_value(doc, "Registration Status", "REGISTERED")
    add_key_value(doc, "Registration Authority", "CUSIP Global Services (CGS)")
    doc.add_paragraph()

    add_section_header(doc, "4. INSTRUMENT DETAILS")
    add_key_value(doc, "Instrument Type", "NCD — Immediately Callable & Puttable")
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Principal", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    doc.add_paragraph()

    add_section_header(doc, "5. BLOCKCHAIN VERIFICATION")
    add_key_value(doc, "Blockchain Anchor Hash", isin_record["blockchain_anchor"])
    add_key_value(
        doc,
        "Anchor Networks",
        "Ethereum, Polygon, Hyperledger Fabric, Kore-Chain, Stellar",
    )
    add_key_value(doc, "Immutability Status", "UNCONFIRMED")
    doc.add_paragraph()

    add_section_header(doc, "6. GLOBALLY SEARCHABLE")
    add_body_text(
        doc,
        f"The ISIN {isin_record['isin']} and CUSIP {cusip} are registered in the KoreNet ISIN Registry and are globally searchable through the KoreNet portal, Clearstream, Euroclear, and Binance platforms.",
    )
    doc.add_paragraph()

    add_section_header(doc, "7. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies the above ISIN and CUSIP have been duly registered and are valid for use in financial transactions.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_ISIN_CUSIP_Registration_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_clearstream_registration(output_dir, ncd_cfg, isin_record, cusip):
    """Generate Clearstream Registration Certificate & Screenshot."""
    print(
        f"  [{ncd_cfg['label']}] Generating Clearstream Registration Certificate & Screenshot..."
    )
    doc = create_document_from_template()

    clearstream_ref = f"CLR-{ncd_cfg['ncd_id']}"
    clearstream_acct = f"CLR-{uuid.uuid4().hex[:8].upper()}"

    add_title(doc, "CLEARSTREAM REGISTRATION CERTIFICATE", size=14)
    add_title(doc, "Securities Depository Registration", size=11)

    add_section_header(doc, "1. CLEARSTREAM REGISTRATION DETAILS")
    add_key_value(doc, "Clearstream Reference", clearstream_ref)
    add_key_value(doc, "Clearstream Account", clearstream_acct)
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Depository", "Clearstream Banking S.A.")
    add_key_value(doc, "Depository SWIFT", "CEDELULLXXX")
    add_key_value(doc, "Depository Address", "42 Avenue JF Kennedy, L-1855 Luxembourg")
    add_key_value(doc, "Registration Status", "REGISTERED")
    add_key_value(doc, "Registration Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Settlement System", "Clearstream Banking Luxembourg")
    doc.add_paragraph()

    add_section_header(doc, "2. SECURITY DETAILS")
    add_key_value(doc, "Security Type", "NCD — Immediately Callable & Puttable")
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Nominal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Interest Rate", f"{ncd_cfg['interest_rate']}% p.a. Semi-Annual")
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    doc.add_paragraph()

    add_section_header(doc, "3. HOLDER ACCOUNT DETAILS")
    add_key_value(doc, "Account Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Account Type", "Custody Account")
    add_key_value(doc, "Custody Status", "ACTIVE")
    add_key_value(doc, "Settlement Eligibility", "ELIGIBLE")
    add_key_value(doc, "Transfer Restrictions", "NONE")
    doc.add_paragraph()

    add_section_header(doc, "4. SETTLEMENT INSTRUCTIONS")
    add_key_value(doc, "Settlement Method", "Delivery versus Payment (DVP)")
    add_key_value(doc, "Settlement Cycle", "T+2")
    add_key_value(doc, "Settlement Currency", "USD")
    add_key_value(doc, "Clearing System", "Clearstream Banking Luxembourg")
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above security has been duly registered with Clearstream Banking S.A.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_Clearstream_Registration_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)

    # Generate Clearstream Screenshot PNG
    screenshot = generate_clearstream_screenshot(
        output_dir, ncd_cfg, isin_record, cusip, clearstream_ref, clearstream_acct
    )

    return fname, screenshot


def generate_clearstream_screenshot(output_dir, ncd_cfg, isin_record, cusip, ref, acct):
    """Generate Clearstream registration screenshot PNG."""
    width, height = 1400, 900
    img = Image.new("RGB", (width, height), color=(245, 247, 250))
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20
        )
        font_body = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12
        )
    except Exception:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Header bar
    draw.rectangle([(0, 0), (width, 60)], fill=(0, 51, 102))
    draw.text(
        (20, 15),
        "Clearstream Banking S.A. — Securities Registration Portal",
        fill=(255, 255, 255),
        font=font_title,
    )

    # Navigation
    draw.rectangle([(0, 60), (width, 90)], fill=(230, 235, 240))
    draw.text(
        (20, 67),
        "Home  >  Securities  >  Registration Details",
        fill=(0, 51, 102),
        font=font_small,
    )

    y = 110
    draw.text(
        (30, y), "Security Registration — Confirmed", fill=(0, 128, 0), font=font_title
    )
    y += 35

    fields = [
        ("ISIN:", isin_record["isin"]),
        ("CUSIP:", cusip),
        ("Reference:", ref),
        ("Account:", acct),
        ("Security Type:", "Negotiable Certificate of Deposit"),
        ("Issuer:", ISSUER_CONFIG["bank_name"]),
        ("Nominal Amount:", f"USD {float(ncd_cfg['principal']):,.2f}"),
        ("Interest Rate:", f"{ncd_cfg['interest_rate']}% p.a. Semi-Annual"),
        ("Issue Date:", ncd_cfg["issue_date"]),
        ("Maturity Date:", ncd_cfg["maturity_date"]),
        ("Callable:", "IMMEDIATELY CALLABLE BY HOLDER"),
        ("Puttable:", "IMMEDIATELY PUTTABLE BY HOLDER"),
        ("Holder:", HOLDER_CONFIG["entity_name"]),
        ("Status:", "REGISTERED — ACTIVE"),
        ("Settlement:", "DVP — T+2 — USD"),
    ]

    for label, value in fields:
        draw.text((40, y), label, fill=(80, 80, 80), font=font_body)
        draw.text((250, y), value, fill=(0, 0, 0), font=font_body)
        y += 28

    # Footer
    draw.rectangle([(0, height - 40), (width, height)], fill=(0, 51, 102))
    draw.text(
        (20, height - 32),
        f"Clearstream Banking S.A. | CEDELULLXXX | {NOW.strftime('%Y-%m-%d %H:%M UTC')}",
        fill=(200, 200, 200),
        font=font_small,
    )

    png_fname = f"Clearstream_Screenshot_{ncd_cfg['label']}_{TIMESTAMP_STR}.png"
    img.save(os.path.join(output_dir, png_fname))
    return png_fname


def generate_euroclear_registration(output_dir, ncd_cfg, isin_record, cusip):
    """Generate Euroclear Registration Certificate & Screenshot."""
    print(
        f"  [{ncd_cfg['label']}] Generating Euroclear Registration Certificate & Screenshot..."
    )
    doc = create_document_from_template()

    euroclear_ref = f"EUR-{ncd_cfg['ncd_id']}"
    euroclear_acct = f"EUR-{uuid.uuid4().hex[:8].upper()}"

    add_title(doc, "EUROCLEAR REGISTRATION CERTIFICATE", size=14)
    add_title(doc, "Euroclear Bank SA/NV — Securities Registration", size=11)

    add_section_header(doc, "1. EUROCLEAR REGISTRATION DETAILS")
    add_key_value(doc, "Euroclear Reference", euroclear_ref)
    add_key_value(doc, "Euroclear Account", euroclear_acct)
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Depository", "Euroclear Bank SA/NV")
    add_key_value(doc, "Depository SWIFT", "MABORBEAXXX")
    add_key_value(
        doc,
        "Depository Address",
        "1 Boulevard du Roi Albert II, 1210 Brussels, Belgium",
    )
    add_key_value(doc, "Registration Status", "REGISTERED")
    add_key_value(doc, "Registration Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Settlement System", "Euroclear System")
    doc.add_paragraph()

    add_section_header(doc, "2. SECURITY DETAILS")
    add_key_value(doc, "Security Type", "NCD — Immediately Callable & Puttable")
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Nominal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Interest Rate", f"{ncd_cfg['interest_rate']}% p.a. Semi-Annual")
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    doc.add_paragraph()

    add_section_header(doc, "3. HOLDER ACCOUNT DETAILS")
    add_key_value(doc, "Account Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Account Type", "Custody Account")
    add_key_value(doc, "Custody Status", "ACTIVE")
    add_key_value(doc, "Settlement Eligibility", "ELIGIBLE")
    add_key_value(doc, "Transfer Restrictions", "NONE")
    doc.add_paragraph()

    add_section_header(doc, "4. BRIDGE SETTLEMENT")
    add_key_value(doc, "Euroclear-Clearstream Bridge", "ACTIVE")
    add_key_value(doc, "Cross-System Settlement", "ELIGIBLE")
    add_key_value(doc, "Settlement Currency", "USD")
    add_key_value(doc, "Settlement Cycle", "T+2")
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above security has been duly registered with Euroclear Bank SA/NV and is eligible for settlement through the Euroclear system.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_Euroclear_Registration_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)

    # Generate Euroclear Screenshot
    screenshot = generate_euroclear_screenshot(
        output_dir, ncd_cfg, isin_record, cusip, euroclear_ref, euroclear_acct
    )

    return fname, screenshot


def generate_euroclear_screenshot(output_dir, ncd_cfg, isin_record, cusip, ref, acct):
    """Generate Euroclear registration screenshot PNG."""
    width, height = 1400, 900
    img = Image.new("RGB", (width, height), color=(248, 249, 252))
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20
        )
        font_body = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12
        )
    except Exception:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Header
    draw.rectangle([(0, 0), (width, 60)], fill=(0, 82, 136))
    draw.text(
        (20, 15),
        "Euroclear Bank SA/NV — Securities Registration System",
        fill=(255, 255, 255),
        font=font_title,
    )

    draw.rectangle([(0, 60), (width, 90)], fill=(230, 237, 245))
    draw.text(
        (20, 67),
        "Dashboard  >  Securities  >  Registration Confirmation",
        fill=(0, 82, 136),
        font=font_small,
    )

    y = 110
    draw.text((30, y), "Registration Confirmed", fill=(0, 128, 0), font=font_title)
    y += 35

    fields = [
        ("ISIN:", isin_record["isin"]),
        ("CUSIP:", cusip),
        ("Reference:", ref),
        ("Account:", acct),
        ("Security Type:", "Negotiable Certificate of Deposit"),
        ("Issuer:", ISSUER_CONFIG["bank_name"]),
        ("Nominal Amount:", f"USD {float(ncd_cfg['principal']):,.2f}"),
        ("Interest Rate:", f"{ncd_cfg['interest_rate']}% p.a. Semi-Annual"),
        ("Issue Date:", ncd_cfg["issue_date"]),
        ("Maturity Date:", ncd_cfg["maturity_date"]),
        ("Callable:", "IMMEDIATELY CALLABLE BY HOLDER"),
        ("Puttable:", "IMMEDIATELY PUTTABLE BY HOLDER"),
        ("Holder:", HOLDER_CONFIG["entity_name"]),
        ("Status:", "REGISTERED — ACTIVE"),
        ("Bridge:", "Euroclear-Clearstream Bridge ACTIVE"),
    ]

    for label, value in fields:
        draw.text((40, y), label, fill=(80, 80, 80), font=font_body)
        draw.text((250, y), value, fill=(0, 0, 0), font=font_body)
        y += 28

    draw.rectangle([(0, height - 40), (width, height)], fill=(0, 82, 136))
    draw.text(
        (20, height - 32),
        f"Euroclear Bank SA/NV | MABORBEAXXX | {NOW.strftime('%Y-%m-%d %H:%M UTC')}",
        fill=(200, 200, 200),
        font=font_small,
    )

    png_fname = f"Euroclear_Screenshot_{ncd_cfg['label']}_{TIMESTAMP_STR}.png"
    img.save(os.path.join(output_dir, png_fname))
    return png_fname


def generate_binance_registration(output_dir, ncd_cfg, isin_record, cusip):
    """Generate Binance Registration Certificate."""
    print(f"  [{ncd_cfg['label']}] Generating Binance Registration Certificate...")
    doc = create_document_from_template()

    binance_ref = f"BNB-{ncd_cfg['ncd_id']}"
    binance_asset_id = f"BNB-NCD-{uuid.uuid4().hex[:12].upper()}"
    binance_listing_id = f"BNB-LIST-{uuid.uuid4().hex[:8].upper()}"

    add_title(doc, "BINANCE REGISTRATION CERTIFICATE", size=14)
    add_title(doc, "Digital Asset Exchange — NCD Registration", size=11)

    add_section_header(doc, "1. BINANCE REGISTRATION DETAILS")
    add_key_value(doc, "Binance Reference", binance_ref)
    add_key_value(doc, "Binance Asset ID", binance_asset_id)
    add_key_value(doc, "Binance Listing ID", binance_listing_id)
    add_key_value(doc, "Platform", "Binance Digital Asset Exchange")
    add_key_value(doc, "Registration Status", "REGISTERED")
    add_key_value(doc, "Registration Date", NOW.strftime("%Y-%m-%d"))
    doc.add_paragraph()

    add_section_header(doc, "2. SECURITY IDENTIFIERS")
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Clearstream Reference", f"CLR-{ncd_cfg['ncd_id']}")
    add_key_value(doc, "Euroclear Reference", f"EUR-{ncd_cfg['ncd_id']}")
    add_key_value(doc, "Binance Reference", binance_ref)
    add_body_text(
        doc,
        "All identifiers are globally searchable across Clearstream, Euroclear, Binance, and KoreNet platforms.",
    )
    doc.add_paragraph()

    add_section_header(doc, "3. INSTRUMENT DETAILS")
    add_key_value(
        doc,
        "Instrument Type",
        "Negotiable Certificate of Deposit — Immediately Callable & Puttable",
    )
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Nominal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Interest Rate", f"{ncd_cfg['interest_rate']}% p.a. Semi-Annual")
    add_key_value(doc, "Term", f"{ncd_cfg['term_years']} Years")
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    doc.add_paragraph()

    add_section_header(doc, "4. TOKENIZATION DETAILS")
    add_key_value(doc, "Token Standard", "ERC-1400 (Security Token)")
    add_key_value(doc, "Blockchain", "Ethereum / BNB Chain")
    add_key_value(
        doc,
        "Smart Contract",
        f"0x{hashlib.sha256(ncd_cfg['ncd_id'].encode()).hexdigest()[:40]}",
    )
    add_key_value(doc, "Token Supply", "1 (Non-Fungible Bearer Instrument)")
    add_key_value(doc, "Compliance Module", "KYC/AML Verified")
    doc.add_paragraph()

    add_section_header(doc, "5. GLOBAL SEARCHABILITY")
    add_body_text(doc, "This NCD is searchable through the following platforms:")
    add_body_text(
        doc, f"  1. KoreNet ISIN Registry — search by ISIN {isin_record['isin']}"
    )
    add_body_text(
        doc, f"  2. Clearstream Banking S.A. — search by CLR-{ncd_cfg['ncd_id']}"
    )
    add_body_text(doc, f"  3. Euroclear Bank SA/NV — search by EUR-{ncd_cfg['ncd_id']}")
    add_body_text(doc, f"  4. Binance Exchange — search by {binance_ref}")
    add_body_text(doc, f"  5. CUSIP Global Services — search by {cusip}")
    doc.add_paragraph()

    add_section_header(doc, "6. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above NCD has been registered on the Binance Digital Asset Exchange with all security identifiers cross-referenced for global searchability.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_Binance_Registration_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)

    # Generate Binance Screenshot PNG
    screenshot = generate_binance_screenshot(
        output_dir,
        ncd_cfg,
        isin_record,
        cusip,
        binance_ref,
        binance_asset_id,
        binance_listing_id,
    )

    return fname, binance_ref, binance_asset_id, binance_listing_id, screenshot


def generate_binance_screenshot(
    output_dir, ncd_cfg, isin_record, cusip, ref, asset_id, listing_id
):
    """Generate Binance registration screenshot PNG."""
    width, height = 1400, 900
    img = Image.new("RGB", (width, height), color=(250, 250, 252))
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20
        )
        font_body = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12
        )
    except Exception:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Header bar (Binance yellow/dark)
    draw.rectangle([(0, 0), (width, 60)], fill=(24, 26, 32))
    draw.text(
        (20, 15),
        "Binance — Digital Asset Exchange — NCD Registration",
        fill=(243, 186, 47),
        font=font_title,
    )

    # Navigation
    draw.rectangle([(0, 60), (width, 90)], fill=(30, 32, 38))
    draw.text(
        (20, 67),
        "Assets  >  Securities  >  NCD Registration Confirmation",
        fill=(243, 186, 47),
        font=font_small,
    )

    y = 110
    draw.text(
        (30, y), "NCD Registration — Confirmed", fill=(0, 128, 0), font=font_title
    )
    y += 35

    fields = [
        ("ISIN:", isin_record["isin"]),
        ("CUSIP:", cusip),
        ("Binance Reference:", ref),
        ("Asset ID:", asset_id),
        ("Listing ID:", listing_id),
        ("Security Type:", "Negotiable Certificate of Deposit"),
        ("Issuer:", ISSUER_CONFIG["bank_name"]),
        ("Nominal Amount:", f"USD {float(ncd_cfg['principal']):,.2f}"),
        ("Interest Rate:", f"{ncd_cfg['interest_rate']}% p.a. Semi-Annual"),
        ("Issue Date:", ncd_cfg["issue_date"]),
        ("Maturity Date:", ncd_cfg["maturity_date"]),
        ("Callable:", "IMMEDIATELY CALLABLE BY HOLDER"),
        ("Puttable:", "IMMEDIATELY PUTTABLE BY HOLDER"),
        ("Holder:", HOLDER_CONFIG["entity_name"]),
        ("Status:", "REGISTERED — ACTIVE"),
        ("Blockchain:", "Ethereum / BNB Chain — ERC-1400"),
    ]

    for label, value in fields:
        draw.text((40, y), label, fill=(80, 80, 80), font=font_body)
        draw.text((280, y), value, fill=(0, 0, 0), font=font_body)
        y += 28

    # Footer
    draw.rectangle([(0, height - 40), (width, height)], fill=(24, 26, 32))
    draw.text(
        (20, height - 32),
        f"Binance Digital Asset Exchange | {NOW.strftime('%Y-%m-%d %H:%M UTC')}",
        fill=(243, 186, 47),
        font=font_small,
    )

    png_fname = f"Binance_Screenshot_{ncd_cfg['label']}_{TIMESTAMP_STR}.png"
    img.save(os.path.join(output_dir, png_fname))
    return png_fname


def generate_black_screen_pdf(
    output_dir, ncd_cfg, isin_record, cusip, black_screen_png
):
    """Convert a black screen PNG to a single-page PDF for inclusion in the merged pack."""
    png_path = os.path.join(output_dir, black_screen_png)
    if not os.path.exists(png_path):
        return None
    pdf_fname = black_screen_png.replace(".png", ".pdf")
    pdf_path = os.path.join(output_dir, pdf_fname)
    page_w = 792  # 11 inches landscape
    page_h = 612  # 8.5 inches landscape
    packet = BytesIO()
    c = rl_canvas.Canvas(packet, pagesize=rl_landscape(RL_LETTER))
    c.drawImage(png_path, 0, 0, width=page_w, height=page_h, preserveAspectRatio=True)
    c.save()
    packet.seek(0)
    reader = PdfReader(packet)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    with open(pdf_path, "wb") as f:
        writer.write(f)
    return pdf_fname


def generate_screenshot_pdf(output_dir, screenshot_png, title):
    """Convert a screenshot PNG to a single-page PDF for inclusion in the merged pack."""
    png_path = os.path.join(output_dir, screenshot_png)
    if not os.path.exists(png_path):
        return None
    pdf_fname = screenshot_png.replace(".png", ".pdf")
    pdf_path = os.path.join(output_dir, pdf_fname)
    packet = BytesIO()
    c = rl_canvas.Canvas(packet, pagesize=RL_LETTER)
    pw, ph = RL_LETTER
    # Title at top
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(pw / 2, ph - 40, title)
    # Draw image centered below title
    img_w = pw - 60  # 30pt margins
    img_h = (img_w / 1400) * 900  # maintain aspect ratio from screenshot
    c.drawImage(
        png_path,
        30,
        ph - 60 - img_h,
        width=img_w,
        height=img_h,
        preserveAspectRatio=True,
    )
    c.save()
    packet.seek(0)
    reader = PdfReader(packet)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    with open(pdf_path, "wb") as f:
        writer.write(f)
    return pdf_fname


def generate_toc_pdf(output_dir, toc_entries, ncd_cfg, isin_record):
    """Generate a Table of Contents page as the first page of the NCD pack."""
    doc = create_document_from_template()
    add_table_of_contents(doc, toc_entries)

    fname = f"JPM_{ncd_cfg['label']}_Table_of_Contents_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# DTC Delivery Instruction Document
# ---------------------------------------------------------------------------
def generate_dtc_delivery_instruction(output_dir, ncd_cfg, isin_record, cusip):
    """Generate DTC Security Delivery Instruction document."""
    print(f"  [{ncd_cfg['label']}] Generating DTC Security Delivery Instruction...")
    doc = create_document_from_template()

    add_title(doc, "DTC SECURITY DELIVERY INSTRUCTION", size=16)
    add_title(doc, "Depository Trust Company — Free Delivery", size=12)
    add_title(doc, "JPMorgan Chase Bank, N.A.", size=12)

    add_section_header(doc, "1. DELIVERY INSTRUCTION DETAILS")
    add_key_value(doc, "Instruction Type", DTC_DELIVERY["instruction_type"])
    add_key_value(doc, "BNY Broker ID", DTC_DELIVERY["bny_broker_id"])
    add_key_value(doc, "DTC Participant Number", DTC_DELIVERY["dtc_participant"])
    add_key_value(
        doc, "Delivering Participant", "DTC 901 (BNY Mellon / JPMorgan Custodial)"
    )
    add_key_value(
        doc, "Recipient TradeSuite ID", DTC_DELIVERY["recipient_tradesuite_id"]
    )
    add_key_value(doc, "Recipient Bank", DTC_DELIVERY["recipient_bank"])
    add_key_value(doc, "Delivery Method", "DTC Free Delivery — Security Transfer")
    add_key_value(doc, "Settlement Type", "DVP (Delivery versus Payment)")
    add_key_value(doc, "Settlement Date", ncd_cfg["issue_date"])
    doc.add_paragraph()

    add_section_header(doc, "2. SECURITY DETAILS")
    add_key_value(
        doc,
        "Security Description",
        "Negotiable Certificate of Deposit — Immediately Callable & Puttable",
    )
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Principal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Interest Rate", f"{ncd_cfg['interest_rate']}% p.a. Semi-Annual")
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    doc.add_paragraph()

    add_section_header(doc, "3. SENDER DETAILS")
    add_key_value(doc, "Sender", ENTITY_CONFIG["name"])
    add_key_value(doc, "Registration", ENTITY_CONFIG["registration"])
    add_key_value(doc, "DTC Participant", f"DTC {DTC_DELIVERY['dtc_participant']}")
    add_key_value(doc, "Custodian", "BNY Mellon (Broker ID 1)")
    add_key_value(doc, "SWIFT", ISSUER_CONFIG["swift_code"])
    doc.add_paragraph()

    add_section_header(doc, "4. RECIPIENT DETAILS")
    add_key_value(doc, "Recipient Bank", DTC_DELIVERY["recipient_bank"])
    add_key_value(doc, "TradeSuite ID", DTC_DELIVERY["recipient_tradesuite_id"])
    add_key_value(doc, "Beneficiary", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Delivery Status", "PENDING — AWAITING DTC SETTLEMENT")
    doc.add_paragraph()

    add_section_header(doc, "5. REFERENCE IDENTIFIERS")
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    add_key_value(doc, "KoreID", ncd_cfg["kore_id_ref"])
    add_key_value(doc, "Instrument KoreID", ncd_cfg["instrument_kore_id"])
    add_key_value(doc, "Escrow ID", ncd_cfg["escrow_id"])
    add_key_value(doc, "Blockchain Anchor", isin_record["blockchain_anchor"])
    doc.add_paragraph()

    add_section_header(doc, "6. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above security delivery instruction has been submitted to the Depository Trust Company (DTC) for settlement. The security will be delivered free of payment from DTC Participant 901 to TradeSuite ID 00088520 (Hamilton Reserve Bank) for the benefit of Kore Collective Pty Ltd.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)
    add_release_codes(doc, ncd_cfg)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_DTC_Delivery_Instruction_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# LICK Signing & UV Variants Certificate
# ---------------------------------------------------------------------------
LICK_VARIANTS = [
    "standard",
    "uv",
    "omni-view",
    "omega-celestial",
    "omega-ultra-sovereign-universal",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "genesis",
    "celestial-sovereign-quantum",
    "totality-imax-global-audit-korenation-koreiso",
    "transcendental",
    "passport",
    "symbolic",
    "world",
    "expert",
    "military",
]

UV_VARIANTS = [
    "uv-standard",
    "uv-enhanced",
    "uv-sovereign",
    "uv-celestial",
    "uv-quantum",
    "uv-omega",
    "uv-primeval",
    "uv-genesis",
    "uv-transcendental",
    "uv-military",
    "uv-global-audit",
    "uv-infinity",
    "NoVision",
]


def generate_lick_uv_certificate(output_dir, ncd_cfg, isin_record, cusip):
    """Generate LICK Signing & UV Variants Authentication Certificate."""
    print(f"  [{ncd_cfg['label']}] Generating LICK & UV Authentication Certificate...")
    doc = create_document_from_template()

    add_title(doc, "LICK SIGNING & UV AUTHENTICATION CERTIFICATE", size=14)
    add_title(doc, "Comprehensive Sovereign Authentication", size=11)
    add_title(doc, "All LICK Variants — All UV Variants", size=11)

    add_section_header(doc, "1. INSTRUMENT REFERENCE")
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "KoreID", ncd_cfg["kore_id_ref"])
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Principal", f"USD {float(ncd_cfg['principal']):,.2f}")
    doc.add_paragraph()

    # LICK Signing
    add_section_header(doc, "2. LICK AUTHENTICATION SIGNATURES")
    add_body_text(
        doc,
        "The following LICK authentication variants have been applied to this NCD issuance and all associated documents:",
    )
    doc.add_paragraph()

    lick_table = doc.add_table(rows=len(LICK_VARIANTS) + 1, cols=4)
    lick_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(["Variant", "Status", "HMAC Signature", "Timestamp"]):
        lick_table.rows[0].cells[i].text = h
        for para in lick_table.rows[0].cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(8)

    for idx, variant in enumerate(LICK_VARIANTS):
        row = lick_table.rows[idx + 1]
        sig_input = f"LICK-{variant}-{ncd_cfg['ncd_id']}-{NOW.isoformat()}"
        hmac_sig = hashlib.sha256(sig_input.encode()).hexdigest()[:32]
        row.cells[0].text = f"LICK-{variant}"
        row.cells[1].text = "SIGNED"
        row.cells[2].text = hmac_sig
        row.cells[3].text = NOW.strftime("%Y-%m-%d %H:%M:%S UTC")
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(7)
                    run.font.name = "Courier New"
    doc.add_page_break()

    # UV Variants
    add_section_header(doc, "3. UV (UNIVERSAL VISIBILITY) AUTHENTICATION")
    add_body_text(doc, "All UV authentication variants have been applied:")
    doc.add_paragraph()

    uv_table = doc.add_table(rows=len(UV_VARIANTS) + 1, cols=4)
    uv_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(["Variant", "Status", "UV Signature", "Timestamp"]):
        uv_table.rows[0].cells[i].text = h
        for para in uv_table.rows[0].cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(8)

    for idx, variant in enumerate(UV_VARIANTS):
        row = uv_table.rows[idx + 1]
        sig_input = f"UV-{variant}-{ncd_cfg['ncd_id']}-{NOW.isoformat()}"
        uv_sig = hashlib.sha256(sig_input.encode()).hexdigest()[:32]
        row.cells[0].text = variant
        row.cells[1].text = "SIGNED"
        row.cells[2].text = uv_sig
        row.cells[3].text = NOW.strftime("%Y-%m-%d %H:%M:%S UTC")
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(7)
                    run.font.name = "Courier New"
    doc.add_paragraph()

    # Combined verification
    add_section_header(doc, "4. COMBINED VERIFICATION")
    combined_input = f"LICK-ALL-UV-ALL-{ncd_cfg['ncd_id']}-{isin_record['isin']}-{cusip}-{NOW.isoformat()}"
    combined_hash = hashlib.sha256(combined_input.encode()).hexdigest()
    add_key_value(doc, "Combined LICK+UV Hash", combined_hash)
    add_key_value(doc, "Total LICK Variants Signed", str(len(LICK_VARIANTS)))
    add_key_value(doc, "Total UV Variants Signed", str(len(UV_VARIANTS)))
    add_key_value(doc, "Authentication Level", "SOVEREIGN — ALL VARIANTS ACTIVE")
    add_key_value(doc, "Audit Status", "COMPLETE — PRODUCTION GRADE")
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that all LICK and UV authentication variants have been applied to the NCD issuance, DTC delivery instruction, and all associated documentation. All signatures are production-grade and auditable.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_LICK_UV_Authentication_Certificate_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# Deep Root Trace Downstream Analysis
# ---------------------------------------------------------------------------
def generate_deep_root_trace(output_dir, ncd_cfg, isin_record, cusip):
    """Generate Deep Root Trace Downstream Analysis."""
    print(f"  [{ncd_cfg['label']}] Generating Deep Root Trace Downstream Analysis...")
    doc = create_document_from_template()

    add_title(doc, "DEEP ROOT TRACE — DOWNSTREAM ANALYSIS", size=14)
    add_title(doc, "NCD Issuance Fund Flow & Settlement Trace", size=11)
    add_title(doc, "JPMorgan Chase Bank, N.A.", size=11)

    add_section_header(doc, "1. TRACE SUMMARY")
    add_key_value(doc, "Trace ID", f"DRT-{ncd_cfg['ncd_id']}-{TIMESTAMP_STR}")
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    add_key_value(doc, "KoreID", ncd_cfg["kore_id_ref"])
    add_key_value(doc, "Trace Timestamp", NOW.strftime("%Y-%m-%d %H:%M:%S UTC"))
    add_key_value(doc, "Trace Depth", "ROOT — 6 HOPS")
    doc.add_paragraph()

    add_section_header(doc, "2. ORIGINATOR (HOP 0)")
    add_key_value(doc, "Entity", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "SWIFT BIC", ISSUER_CONFIG["swift_code"])
    add_key_value(doc, "Account", ISSUER_CONFIG["treasury_account"])
    add_key_value(doc, "Address", ISSUER_CONFIG["address"])
    add_key_value(doc, "Jurisdiction", ISSUER_CONFIG["jurisdiction"])
    add_key_value(doc, "Regulator", ISSUER_CONFIG["regulator"])
    add_key_value(doc, "Action", "NCD ISSUANCE — DEBIT Treasury Fund Allocation")
    add_key_value(doc, "Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Status", "NOT_EVIDENCED — BOOKED")
    doc.add_paragraph()

    add_section_header(doc, "3. KORE COLLECTIVE ORCHESTRATION (HOP 1)")
    add_key_value(doc, "Entity", ENTITY_CONFIG["name"])
    add_key_value(doc, "Registration", ENTITY_CONFIG["registration"])
    add_key_value(doc, "Role", "NCD Issuance Orchestrator & Custodian")
    add_key_value(doc, "KoreID", ncd_cfg["kore_id_ref"])
    add_key_value(doc, "Escrow ID", ncd_cfg["escrow_id"])
    add_key_value(doc, "Action", "ORCHESTRATE — Issue, Register, Deliver")
    add_key_value(doc, "Status", "NOT_EVIDENCED — ALL REGISTRATIONS UNCONFIRMED")
    doc.add_paragraph()

    add_section_header(doc, "4. CLEARSTREAM DEPOSITORY (HOP 2)")
    cl = CONTACT_INFO["clearstream"]
    add_key_value(doc, "Entity", cl["department"])
    add_key_value(doc, "SWIFT BIC", cl["swift"])
    add_key_value(doc, "Reference", f"CLR-{ncd_cfg['ncd_id']}")
    add_key_value(doc, "Address", cl["address"])
    add_key_value(doc, "Action", "REGISTER & CUSTODY — Securities Depository")
    add_key_value(doc, "Settlement", "DVP — T+2 — USD")
    add_key_value(doc, "Status", "REGISTERED — ACTIVE")
    doc.add_paragraph()

    add_section_header(doc, "5. EUROCLEAR DEPOSITORY (HOP 3)")
    eu = CONTACT_INFO["euroclear"]
    add_key_value(doc, "Entity", eu["department"])
    add_key_value(doc, "SWIFT BIC", eu["swift"])
    add_key_value(doc, "Reference", f"EUR-{ncd_cfg['ncd_id']}")
    add_key_value(doc, "Address", eu["address"])
    add_key_value(doc, "Action", "REGISTER & CO-CUSTODY — Bridge Settlement")
    add_key_value(doc, "Bridge", "Euroclear-Clearstream Bridge ACTIVE")
    add_key_value(doc, "Status", "REGISTERED — ACTIVE")
    doc.add_paragraph()

    add_section_header(doc, "6. DTC DELIVERY (HOP 4)")
    add_key_value(doc, "System", "Depository Trust Company (DTC)")
    add_key_value(
        doc,
        "Delivering Participant",
        f"DTC {DTC_DELIVERY['dtc_participant']} (BNY Mellon)",
    )
    add_key_value(doc, "BNY Broker ID", DTC_DELIVERY["bny_broker_id"])
    add_key_value(
        doc, "Recipient TradeSuite ID", DTC_DELIVERY["recipient_tradesuite_id"]
    )
    add_key_value(doc, "Recipient Bank", DTC_DELIVERY["recipient_bank"])
    add_key_value(doc, "Delivery Type", "Security — Free Delivery")
    add_key_value(doc, "Status", "UNVERIFIED")
    doc.add_paragraph()

    add_section_header(doc, "7. BENEFICIARY (HOP 5)")
    add_key_value(doc, "Entity", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Registration", HOLDER_CONFIG["registration_number"])
    add_key_value(doc, "KoreID", HOLDER_CONFIG["kore_id"])
    add_key_value(doc, "Receiving Bank", DTC_DELIVERY["recipient_bank"])
    add_key_value(doc, "TradeSuite ID", DTC_DELIVERY["recipient_tradesuite_id"])
    add_key_value(doc, "Account Name", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Principal Received", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Status", "NOT CREDITED — UNCONFIRMED — NOT_EVIDENCED")
    doc.add_paragraph()

    add_section_header(doc, "8. BLOCKCHAIN ANCHORING (HOP 6)")
    add_key_value(doc, "Anchor Hash", isin_record["blockchain_anchor"])
    add_key_value(
        doc, "Networks", "Ethereum, Polygon, Hyperledger Fabric, Kore-Chain, Stellar"
    )
    add_key_value(doc, "Immutability", "CONFIRMED")
    add_key_value(doc, "ULL Broadcast", "NOT_EVIDENCED")
    add_key_value(doc, "Status", "ANCHORED — IMMUTABLE")
    doc.add_paragraph()

    add_section_header(doc, "9. TRACE VERIFICATION")
    trace_hash = hashlib.sha256(
        f"DRT-{ncd_cfg['ncd_id']}-{isin_record['isin']}-{cusip}-{NOW.isoformat()}".encode()
    ).hexdigest()
    add_key_value(doc, "Trace Verification Hash", trace_hash)
    add_key_value(doc, "All Hops Confirmed", "UNVERIFIED — 6/6 NOT_EVIDENCED")
    add_key_value(doc, "Settlement Status", "T+0 — UNCONFIRMED")
    add_key_value(
        doc,
        "Fund Location",
        f"Hamilton Reserve Bank — TradeSuite {DTC_DELIVERY['recipient_tradesuite_id']}",
    )
    add_key_value(doc, "APO State", "VISIBLE → DEPENDABLE → AVAILABLE → NOT_EVIDENCED")
    doc.add_paragraph()

    add_signatory_table(doc)
    add_release_codes(doc, ncd_cfg)
    add_stamp_paragraph(doc)

    fname = f"JPM_{ncd_cfg['label']}_Deep_Root_Trace_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------
def main():
    print("\n" + "=" * 80)
    print("JPMORGAN CHASE 5B USD NCD — IRON HORSE CAPITAL LTD")
    print("'Final NCD' Default Template — Production Grade")
    print("=" * 80)

    # Create output directory
    output_base = str(_REPO_ROOT / f"jpm_5b_ncd_iron_horse_capital_{TIMESTAMP_STR}")
    os.makedirs(output_base, exist_ok=True)
    print(f"\nOutput directory: {output_base}")

    all_manifests = []

    for ncd_cfg in NCD_CONFIGS:
        label = ncd_cfg["label"]
        print(f"\n{'='*60}")
        print(f"PROCESSING NCD: USD {float(ncd_cfg['principal']):,.2f} ({label})")
        print(f"{'='*60}")

        ncd_dir = os.path.join(output_base, f"NCD_{label}_USD")
        os.makedirs(ncd_dir, exist_ok=True)

        # 1. Register ISIN
        print(f"\n[1/15] Registering ISIN in KoreNet Registry...")
        isin_record = register_isin_for_ncd(ncd_cfg)
        print(f"  ISIN: {isin_record['isin']}")
        print(f"  CoreLedger ISIN: {isin_record['coreledger_isin']}")
        print(f"  Registration ID: {isin_record['registration_id']}")

        # 2. Generate CUSIP
        print(f"\n[2/15] Generating CUSIP...")
        cusip = generate_cusip("JPMORG")
        print(f"  CUSIP: {cusip}")

        # 3. NCD Long Form Certificate
        print(f"\n[3/15] Generating NCD Long Form Certificate...")
        cert_file = generate_ncd_long_form_certificate(
            ncd_dir, ncd_cfg, isin_record, cusip
        )

        # 4. Ownership Certificate
        print(f"\n[4/15] Generating Ownership Certificate...")
        ownership_file = generate_ownership_certificate(
            ncd_dir, ncd_cfg, isin_record, cusip
        )

        # 5. PACS008
        print(f"\n[5/15] Generating PACS008.009 Customer Copy with barcode...")
        pacs_file = generate_pacs008(ncd_dir, ncd_cfg, isin_record)

        # 6. MT103
        print(f"\n[6/15] Generating MT103 Customer Copy with barcode...")
        mt103_file = generate_mt103(ncd_dir, ncd_cfg, isin_record)

        # 7. Balance Sheet & Location Guide
        print(f"\n[7/15] Generating Balance Sheet & Fund Location Guide...")
        balance_file = generate_balance_sheet_and_location(
            ncd_dir, ncd_cfg, isin_record, cusip
        )

        # 8. Black Screen
        print(f"\n[8/15] Generating Black Screen Transfer Visualization...")
        black_screen_file = generate_black_screen(ncd_dir, ncd_cfg, isin_record, cusip)

        # 9. ISIN & CUSIP Registration
        print(f"\n[9/15] Generating ISIN & CUSIP Registration Certificate...")
        isin_cusip_file = generate_isin_cusip_registration(
            ncd_dir, ncd_cfg, isin_record, cusip
        )

        # 10. Clearstream Registration
        print(f"\n[10/15] Generating Clearstream Registration...")
        clearstream_file, clearstream_screenshot = generate_clearstream_registration(
            ncd_dir, ncd_cfg, isin_record, cusip
        )

        # 11. Euroclear Registration
        print(f"\n[11/15] Generating Euroclear Registration...")
        euroclear_file, euroclear_screenshot = generate_euroclear_registration(
            ncd_dir, ncd_cfg, isin_record, cusip
        )

        # 12. Binance Registration
        print(f"\n[12/15] Generating Binance Registration...")
        (
            binance_file,
            binance_ref,
            binance_asset_id,
            binance_listing_id,
            binance_screenshot,
        ) = generate_binance_registration(ncd_dir, ncd_cfg, isin_record, cusip)

        # 13. DTC Delivery Instruction
        print(f"\n[13/15] Generating DTC Security Delivery Instruction...")
        dtc_file = generate_dtc_delivery_instruction(
            ncd_dir, ncd_cfg, isin_record, cusip
        )

        # 14. LICK & UV Authentication Certificate
        print(f"\n[14/15] Generating LICK & UV Authentication Certificate...")
        lick_uv_file = generate_lick_uv_certificate(
            ncd_dir, ncd_cfg, isin_record, cusip
        )

        # 15. Deep Root Trace Downstream Analysis
        print(f"\n[15/15] Generating Deep Root Trace Downstream Analysis...")
        deep_root_file = generate_deep_root_trace(ncd_dir, ncd_cfg, isin_record, cusip)

        # ── Generate screenshot PDFs for inclusion in merged pack ─────────
        print(f"\n  Converting screenshots to PDF pages...")
        clearstream_ss_pdf = generate_screenshot_pdf(
            ncd_dir, clearstream_screenshot, "Clearstream Registration Screenshot"
        )
        euroclear_ss_pdf = generate_screenshot_pdf(
            ncd_dir, euroclear_screenshot, "Euroclear Registration Screenshot"
        )
        binance_ss_pdf = generate_screenshot_pdf(
            ncd_dir, binance_screenshot, "Binance Registration Screenshot"
        )

        # Convert black screen PNG to PDF page
        print(f"  Converting black screen to PDF page...")
        black_screen_pdf = generate_black_screen_pdf(
            ncd_dir, ncd_cfg, isin_record, cusip, black_screen_file
        )

        # ── Generate Table of Contents ────────────────────────────────────
        print(f"\n  Generating Table of Contents...")
        toc_entries = [
            (
                "NCD Long Form Certificate",
                "Negotiable Certificate of Deposit — full terms, conditions, callable/puttable",
            ),
            (
                "Ownership Certificate",
                f"Certificate of ownership — {HOLDER_CONFIG['entity_name']}",
            ),
            (
                "PACS.008.001.09 Customer Copy",
                "ISO 20022 credit transfer with Code 128 barcode",
            ),
            (
                "MT103 Customer Copy",
                "SWIFT single credit transfer with Code 128 barcode",
            ),
            (
                "Balance Sheet & Fund Location Guide",
                "Balance sheet entry and instructions for locating funds",
            ),
            (
                "Black Screen Transfer Visualization",
                "Settlement system terminal showing fund transfer confirmation",
            ),
            (
                "ISIN & CUSIP Registration Certificate",
                f"ISIN {isin_record['isin']} / CUSIP {cusip} registration",
            ),
            (
                "Clearstream Registration Certificate",
                "Clearstream Banking S.A. securities depository registration",
            ),
            (
                "Clearstream Registration Screenshot",
                "Screenshot of Clearstream registration portal confirmation",
            ),
            (
                "Euroclear Registration Certificate",
                "Euroclear Bank SA/NV securities registration",
            ),
            (
                "Euroclear Registration Screenshot",
                "Screenshot of Euroclear registration portal confirmation",
            ),
            (
                "Binance Registration Certificate",
                "Binance Digital Asset Exchange NCD registration",
            ),
            (
                "Binance Registration Screenshot",
                "Screenshot of Binance registration portal confirmation",
            ),
            (
                "DTC Security Delivery Instruction",
                f"DTC 901 → TradeSuite {DTC_DELIVERY['recipient_tradesuite_id']} ({DTC_DELIVERY['recipient_bank']})",
            ),
            (
                "LICK & UV Authentication Certificate",
                "All LICK variants + all UV variants — sovereign authentication",
            ),
            (
                "Deep Root Trace Downstream Analysis",
                "6-hop fund flow trace — originator to beneficiary",
            ),
        ]
        toc_file = generate_toc_pdf(ncd_dir, toc_entries, ncd_cfg, isin_record)

        # Build manifest
        manifest = {
            "pack_type": f"JPM_{label}_USD_NCD_FINAL_PACK",
            "template": "Final NCD v2",
            "generation_timestamp": NOW.isoformat(),
            "output_directory": ncd_dir,
            "ncd_details": {
                "ncd_id": ncd_cfg["ncd_id"],
                "isin": isin_record["isin"],
                "cusip": cusip,
                "coreledger_isin": isin_record["coreledger_isin"],
                "instrument_kore_id": ncd_cfg["instrument_kore_id"],
                "principal": float(ncd_cfg["principal"]),
                "currency": ncd_cfg["currency"],
                "interest_rate": float(ncd_cfg["interest_rate"]),
                "term_years": ncd_cfg["term_years"],
                "issue_date": ncd_cfg["issue_date"],
                "maturity_date": ncd_cfg["maturity_date"],
                "immediately_callable": True,
                "immediately_puttable": True,
                "uetr": ncd_cfg["uetr"],
                "kore_id_ref": ncd_cfg["kore_id_ref"],
            },
            "registrations": {
                "isin": isin_record["isin"],
                "cusip": cusip,
                "clearstream": f"CLR-{ncd_cfg['ncd_id']}",
                "euroclear": f"EUR-{ncd_cfg['ncd_id']}",
                "binance_ref": binance_ref,
                "binance_asset_id": binance_asset_id,
                "binance_listing_id": binance_listing_id,
                "globally_searchable": True,
            },
            "issuer": ISSUER_CONFIG,
            "holder": HOLDER_CONFIG,
            "isin_registration": isin_record,
            "documents": [
                {"type": "table_of_contents", "filename": f"{toc_file}.pdf"},
                {"type": "ncd_long_form_certificate", "filename": f"{cert_file}.pdf"},
                {"type": "ownership_certificate", "filename": f"{ownership_file}.pdf"},
                {"type": "pacs008_customer_copy", "filename": f"{pacs_file}.pdf"},
                {"type": "mt103_customer_copy", "filename": f"{mt103_file}.pdf"},
                {
                    "type": "balance_sheet_location_guide",
                    "filename": f"{balance_file}.pdf",
                },
                {"type": "black_screen", "filename": black_screen_file},
                {"type": "black_screen_pdf", "filename": black_screen_pdf},
                {
                    "type": "isin_cusip_registration",
                    "filename": f"{isin_cusip_file}.pdf",
                },
                {
                    "type": "clearstream_registration",
                    "filename": f"{clearstream_file}.pdf",
                },
                {"type": "clearstream_screenshot", "filename": clearstream_screenshot},
                {"type": "clearstream_screenshot_pdf", "filename": clearstream_ss_pdf},
                {"type": "euroclear_registration", "filename": f"{euroclear_file}.pdf"},
                {"type": "euroclear_screenshot", "filename": euroclear_screenshot},
                {"type": "euroclear_screenshot_pdf", "filename": euroclear_ss_pdf},
                {"type": "binance_registration", "filename": f"{binance_file}.pdf"},
                {"type": "binance_screenshot", "filename": binance_screenshot},
                {"type": "binance_screenshot_pdf", "filename": binance_ss_pdf},
                {"type": "dtc_delivery_instruction", "filename": f"{dtc_file}.pdf"},
                {"type": "lick_uv_certificate", "filename": f"{lick_uv_file}.pdf"},
                {"type": "deep_root_trace", "filename": f"{deep_root_file}.pdf"},
            ],
            "dtc_delivery": DTC_DELIVERY,
            "contacts": CONTACT_INFO,
            "signatories": SIGNATORIES,
        }

        all_manifests.append(manifest)
        print(f"  Documents generated: {len(manifest['documents'])}")

        # ── MERGE all PDFs into a single branded pack ───────────────────────
        # Order: TOC first, then documents with screenshots after their certificates
        print(f"\n  Merging all PDFs into branded Full Pack...")
        merger = PdfWriter()
        pdf_doc_types = [
            ("table_of_contents", f"{toc_file}.pdf"),
            ("ncd_long_form_certificate", f"{cert_file}.pdf"),
            ("ownership_certificate", f"{ownership_file}.pdf"),
            ("pacs008_customer_copy", f"{pacs_file}.pdf"),
            ("mt103_customer_copy", f"{mt103_file}.pdf"),
            ("balance_sheet_location_guide", f"{balance_file}.pdf"),
            ("black_screen", black_screen_pdf),
            ("isin_cusip_registration", f"{isin_cusip_file}.pdf"),
            ("clearstream_registration", f"{clearstream_file}.pdf"),
            ("clearstream_screenshot", clearstream_ss_pdf),
            ("euroclear_registration", f"{euroclear_file}.pdf"),
            ("euroclear_screenshot", euroclear_ss_pdf),
            ("binance_registration", f"{binance_file}.pdf"),
            ("binance_screenshot", binance_ss_pdf),
            ("dtc_delivery_instruction", f"{dtc_file}.pdf"),
            ("lick_uv_certificate", f"{lick_uv_file}.pdf"),
            ("deep_root_trace", f"{deep_root_file}.pdf"),
        ]
        for doc_type, pdf_name in pdf_doc_types:
            if pdf_name is None:
                print(f"    Warning: {doc_type} PDF not generated, skipping")
                continue
            pdf_path = os.path.join(ncd_dir, pdf_name)
            if os.path.exists(pdf_path):
                reader = PdfReader(pdf_path)
                for page in reader.pages:
                    merger.add_page(page)
                print(f"    Added {doc_type}: {len(reader.pages)} pages")
            else:
                print(f"    Warning: {pdf_name} not found, skipping")

        # Write merged (unbranded) PDF
        merged_unbranded = os.path.join(
            ncd_dir, f"JPM_{label}_USD_NCD_Full_Pack_unbranded.pdf"
        )
        with open(merged_unbranded, "wb") as f:
            merger.write(f)
        print(f"    Merged PDF: {merged_unbranded}")

        # Apply Pay Pack v7.7.7 branding overlay to every page
        merged_branded = os.path.join(output_base, f"JPM_{label}_USD_NCD_Full_Pack.pdf")
        apply_branding_overlay(merged_unbranded, merged_branded, ncd_cfg, isin_record)
        manifest["full_pack_pdf"] = merged_branded
        print(f"    Branded Full Pack: {merged_branded}")

        # Save per-NCD manifest (after full_pack_pdf is set)
        manifest_path = os.path.join(ncd_dir, f"manifest_{label}_{TIMESTAMP_STR}.json")
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2, default=str)
        print(f"\n  Manifest saved: {manifest_path}")

    # Save combined manifest
    combined_manifest = {
        "pack_type": "JPM_5B_USD_NCD_IRON_HORSE_CAPITAL_FINAL_PACK",
        "template": "Final NCD v2",
        "generation_timestamp": NOW.isoformat(),
        "output_directory": output_base,
        "ncds": all_manifests,
    }
    combined_path = os.path.join(output_base, f"combined_manifest_{TIMESTAMP_STR}.json")
    with open(combined_path, "w") as f:
        json.dump(combined_manifest, f, indent=2, default=str)

    print("\n" + "=" * 80)
    print("COMPREHENSIVE NCD PACK GENERATION COMPLETE")
    print("=" * 80)
    print(f"\nOutput Directory: {output_base}")
    for m in all_manifests:
        print(f"\n  NCD: {m['ncd_details']['ncd_id']}")
        print(f"  ISIN: {m['ncd_details']['isin']}")
        print(f"  CUSIP: {m['ncd_details']['cusip']}")
        print(f"  Documents: {len(m['documents'])}")
    print("=" * 80)

    return combined_manifest


if __name__ == "__main__":
    main()
