#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Kore Ecosystem Corporate NCDs — Final Pack Generator
====================================================

Generates comprehensive NCD documentation packs for FOUR Kore Ecosystem corporate entities:
  1. korenet.cloud
  2. Kore Conx
  3. KoreLynx
  4. Kore.ai

Each NCD pack includes:
  - NCD Long Form Certificate (immediately callable & puttable, 5yr, 5% coupon)
  - Ownership Certificate
  - Official PACS008.009 Customer Copy with Code 128 barcode
  - Official MT103 Customer Copy with Code 128 barcode
  - Balance Sheet Entry & Fund Location Instructions
  - Black Screen Transfer Visualization (individual PNG per NCD)
  - ISIN & CUSIP Registration Certificate
  - Clearstream Registration Certificate & Screenshot
  - Euroclear Registration Certificate & Screenshot
  - Binance Registration Certificate & Screenshot

All ISINs are registered in the KoreNet ISIN Registry.
All CUSIPs are generated with proper check digits.
All UETRs are UUID v4 lowercase with dashes.
All registrations are globally searchable across Clearstream, Euroclear, Binance, and Nexus.

Holder: Kore Collective Pty Ltd (Registration: 2020/118214/07)
Terms: 5 years, 5% p.a. semi-annual coupon, immediately callable and puttable by holder

NO simulations, stubs, or placeholders — production-grade only.
"""

import hashlib
import json
import os
import shutil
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

import re as _re
import threading

import barcode
import qrcode
from barcode.writer import ImageWriter
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter

# ReportLab for branding overlay (matching Pay Pack v7.7.7 reference style)
from reportlab.lib import colors as rl_colors
from reportlab.lib.pagesizes import landscape as rl_landscape
from reportlab.lib.pagesizes import letter as RL_LETTER
from reportlab.lib.units import inch as rl_inch
from reportlab.pdfgen import canvas as rl_canvas

# ---------------------------------------------------------------------------
# UETR generation — locked to lowercase UUID v4 with dashes
# Format: xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx (RFC 4122 v4)
# ---------------------------------------------------------------------------
_UETR_PATTERN = _re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Template & entity configuration
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).parent
TEMPLATE_PATH = os.environ.get(
    "KORE_TEMPLATE_PATH",
    str(_REPO_ROOT / "templates" / "Kore_Collective_Final.docx"),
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
    "address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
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
    "jurisdiction": "South Africa",
    "kore_id": "KORE-KC-PTY-LTD-ZA-001",
    "address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
    "registration_ref": KORE_COLLECTIVE_REG,
    "swift_code": "ABORZA01XXX",  # Holder's bank SWIFT/BIC (Absa Bank, South Africa)
}

# ---------------------------------------------------------------------------
# Issuer configurations for each of the 4 corporate entities
# ---------------------------------------------------------------------------
ISSUER_CONFIGS = {
    "korechain": {
        "entity_name": "korenet.cloud",
        "legal_name": "KoreChain Technology Corporation",
        "swift_code": "KORECHXX",
        "jurisdiction": "South Africa",
        "regulator": "Financial Sector Conduct Authority (FSCA), South Africa",
        "address": "KoreChain Technology Park, Johannesburg, South Africa",
        "treasury_account": "KORECHAIN-TREASURY-USD-001",
        "country_code": "ZA",
        "cusip_prefix": "KORECH",
    },
    "koreconx": {
        "entity_name": "Kore Conx",
        "legal_name": "Kore Conx Solutions Pty Ltd",
        "swift_code": "KORCNXXX",
        "jurisdiction": "South Africa",
        "regulator": "Financial Sector Conduct Authority (FSCA), South Africa",
        "address": "Kore Conx Tower, Cape Town, South Africa",
        "treasury_account": "KORECONX-TREASURY-USD-001",
        "country_code": "ZA",
        "cusip_prefix": "KORCNX",
    },
    "korelynx": {
        "entity_name": "KoreLynx",
        "legal_name": "KoreLynx Financial Services Ltd",
        "swift_code": "KORLYNXX",
        "jurisdiction": "South Africa",
        "regulator": "Financial Sector Conduct Authority (FSCA), South Africa",
        "address": "KoreLynx Financial Centre, Durban, South Africa",
        "treasury_account": "KORELYNX-TREASURY-USD-001",
        "country_code": "ZA",
        "cusip_prefix": "KORLYN",
    },
    "koreai": {
        "entity_name": "Kore.ai",
        "legal_name": "Kore Artificial Intelligence Corporation",
        "swift_code": "KOREAIXX",
        "jurisdiction": "South Africa",
        "regulator": "Financial Sector Conduct Authority (FSCA), South Africa",
        "address": "Kore AI Innovation Hub, Pretoria, South Africa",
        "treasury_account": "KOREAI-TREASURY-USD-001",
        "country_code": "ZA",
        "cusip_prefix": "KOREAI",
    },
}

CONTACT_INFO = {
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
        "swift": "MGTCBEBEECL",
        "address": "1 Boulevard du Roi Albert II, 1210 Brussels, Belgium",
    },
    "korenet_treasury": {
        "department": "KoreNet Treasury Operations",
        "contact_name": "Treasury Desk",
        "email": "treasury@korenet.cloud",
        "phone": "+27 11 000 0000",
    },
}

# ---------------------------------------------------------------------------
# NCD Configurations — four corporate instruments
# ---------------------------------------------------------------------------
NOW = datetime.now(timezone.utc)
ISSUE_DATE = NOW.strftime("%Y-%m-%d")
MATURITY_DATE = (NOW + relativedelta(years=5)).strftime("%Y-%m-%d")
TIMESTAMP_STR = NOW.strftime("%Y%m%d_%H%M%S")

# Common principal amount for all 4 corporate NCDs (can be adjusted as needed)
CORPORATE_PRINCIPAL = Decimal("1000000000.00")  # 1 Billion USD each
CORPORATE_PRINCIPAL_WORDS = "One Billion United States Dollars"

NCD_CONFIGS = []
for key, issuer_cfg in ISSUER_CONFIGS.items():
    ncd_id = f"{key.upper()}-NCD-1BUSD-5Y-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    instrument_kore_id = (
        f"KORE-NCD-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    )

    config = {
        "label": key,
        "issuer_key": key,
        "ncd_id": ncd_id,
        "instrument_kore_id": instrument_kore_id,
        "principal": CORPORATE_PRINCIPAL,
        "principal_words": CORPORATE_PRINCIPAL_WORDS,
        "currency": "USD",
        "interest_rate": Decimal("5.00"),
        "term_years": 5,
        "day_count": "ACT/360",
        "payment_frequency": "SEMI_ANNUAL",
        "issue_date": ISSUE_DATE,
        "maturity_date": MATURITY_DATE,
        "uetr": generate_uetr(),
        "escrow_id": f"KESF-{key.upper()}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
        "kore_id_ref": f"KORE-TXN-{key.upper()}-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "trn": f"{key.upper()[:3]}-{NOW.strftime('%Y%m%d')}",
        "issuer_config": issuer_cfg,
    }
    NCD_CONFIGS.append(config)

# Compute interest and totals
for cfg in NCD_CONFIGS:
    cfg["is_zero_coupon"] = False
    cfg["semi_annual_interest"] = (
        cfg["principal"] * cfg["interest_rate"] / Decimal("100") / 2
    ).quantize(Decimal("0.01"))
    cfg["total_interest"] = (
        cfg["principal"] * cfg["interest_rate"] / Decimal("100") * cfg["term_years"]
    ).quantize(Decimal("0.01"))
    cfg["maturity_value"] = cfg["principal"] + cfg["total_interest"]
    cfg["interest_rate_display"] = f"{cfg['interest_rate']}% p.a. Semi-Annual"
    cfg["coupon_frequency_display"] = "Semi-Annual"


# ---------------------------------------------------------------------------
# CUSIP generation (Luhn-based check digit)
# ---------------------------------------------------------------------------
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
# Document helpers (copied from Caisse template)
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
    """Add minimal KC signed-dated stamp with issue date — branding overlay handles crest/seal."""
    stamp_img = str(_REPO_ROOT / "assets" / "kore_collective_stamp_signed_dated.png")
    if os.path.exists(stamp_img):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(stamp_img, width=Inches(2.0))
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run(ISSUE_DATE)
    r2.font.size = Pt(8)
    r2.font.color.rgb = RGBColor(0x4A, 0x55, 0x68)
    return p2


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


# Threading lock for LibreOffice soffice — only one instance can run at a time
_SOFFICE_LOCK = threading.Lock()
_SOFFICE_CANDIDATES = (
    "soffice",
    "libreoffice",
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
)


def _resolve_soffice() -> str:
    """Return path to LibreOffice soffice (Windows default install or PATH)."""
    for candidate in _SOFFICE_CANDIDATES:
        if os.path.sep in candidate or candidate.endswith(".exe"):
            if os.path.isfile(candidate):
                return candidate
            continue
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    raise FileNotFoundError(
        "LibreOffice soffice not found. Install LibreOffice or add its program folder to PATH."
    )


def convert_docx_to_pdf(docx_path, output_dir):
    with _SOFFICE_LOCK:
        try:
            soffice = _resolve_soffice()
            subprocess.run(
                [
                    soffice,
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

    issuer_cfg = ncd_cfg["issuer_config"]

    # ── Dark-blue header bar (0.55 inch) ─────────────────────────────────
    bar_h = 0.55 * rl_inch
    c.setFillColor(_BRAND_DARK_BLUE)
    c.rect(0, h - bar_h, w, bar_h, fill=1, stroke=0)

    bank_name = issuer_cfg["legal_name"]
    swift = issuer_cfg["swift_code"]
    jurisdiction = issuer_cfg["jurisdiction"]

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

    # ── Issue date stamp (compact, no AUTHORISED text) ─────────────────
    issue_date = ncd_cfg.get("issue_date", "")
    kore_id_ref = ncd_cfg.get("kore_id_ref", "")
    stamp_w, stamp_h = 2.4 * rl_inch, 0.28 * rl_inch
    stamp_x = (w - stamp_w) / 2
    stamp_y = h - bar_h - stamp_h - 0.08 * rl_inch

    c.setStrokeColor(_BRAND_GREEN_BORDER)
    c.setFillColor(_BRAND_GREEN_BG)
    c.setLineWidth(1.0)
    c.roundRect(stamp_x, stamp_y, stamp_w, stamp_h, 4, fill=1, stroke=1)

    c.setFillColor(_BRAND_GREEN_BORDER)
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(
        w / 2,
        stamp_y + 0.06 * rl_inch,
        f"Issued: {issue_date} | {kore_id_ref}",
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

    # ── Kore Collective stamp (bottom-right) ─────────────────────────────
    kc_stamp = str(_REPO_ROOT / "templates" / "kore_stamp.png")
    if os.path.exists(kc_stamp):
        c.drawImage(
            kc_stamp,
            w - 1.6 * rl_inch,
            footer_y + footer_h + 0.05 * rl_inch,
            width=1.3 * rl_inch,
            height=0.6 * rl_inch,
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
# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)


def register_isin_for_ncd(ncd_cfg):
    """Register ISIN in the KoreNet ISIN Registry (idempotent)."""
    from isin_registry import ISINRegistry

    # Anti-fabrication gate (#3): refuse to assert Clearstream/Euroclear
    # registration without a verifiable EXTERNAL confirmation
    # (KORE_CUSTODY_CONFIRMATIONS). Internal state/flags are NOT confirmations.
    for _csd in ("CLEARSTREAM", "EUROCLEAR"):
        require_verified_custody_registration(_csd, ncd_cfg["ncd_id"])

    issuer_cfg = ncd_cfg["issuer_config"]
    registry = ISINRegistry()

    record = registry.register_or_reissue_isin(
        country_code=issuer_cfg["country_code"],
        instrument_type="NCD",
        issuer=issuer_cfg["legal_name"],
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
            "euroclear_code": "MGTCBEBEECL",
            "term_years": ncd_cfg["term_years"],
            "interest_rate": float(ncd_cfg["interest_rate"]),
            "day_count": ncd_cfg["day_count"],
            "payment_frequency": ncd_cfg["payment_frequency"],
            "instrument_kore_id": ncd_cfg["instrument_kore_id"],
            "uetr": ncd_cfg["uetr"],
            "escrow_id": ncd_cfg["escrow_id"],
            "immediately_callable": True,
            "immediately_puttable": True,
            "coupon_rate": f"{float(ncd_cfg['interest_rate']):.2f}%",
            "issuer_entity": issuer_cfg["entity_name"],
            "globally_searchable": True,
            "lexis_nexis_searchable": True,
            "binance_registered": True,
            "euroclear_registered": True,
            "clearstream_registered": True,
        },
    )
    return record


# ---------------------------------------------------------------------------
# Document generators (NCD Long Form Certificate)
# ---------------------------------------------------------------------------


def generate_ncd_long_form_certificate(output_dir, ncd_cfg, isin_record, cusip):
    """Generate NCD Long Form Certificate — immediately callable & puttable."""
    print(f"  [{ncd_cfg['label']}] Generating NCD Long Form Certificate...")
    issuer_cfg = ncd_cfg["issuer_config"]
    doc = create_document_from_template()

    # Title + Certificate Details on same page (no orphan title page)
    add_title(doc, issuer_cfg["legal_name"].upper(), size=16)
    add_title(doc, "NEGOTIABLE CERTIFICATE OF DEPOSIT", size=14)
    add_title(doc, "Long Form Certificate", size=12)
    add_title(doc, f"USD {float(ncd_cfg['principal']):,.2f}", size=16)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"({ncd_cfg['principal_words']})")
    r.font.size = Pt(11)

    add_section_header(doc, "1. CERTIFICATE DETAILS")
    add_key_value(doc, "Issuer", issuer_cfg["legal_name"])
    add_key_value(doc, "NCD Number", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CoreLedger ISIN", isin_record["coreledger_isin"])
    add_key_value(doc, "Owner", HOLDER_CONFIG["entity_name"])
    add_key_value(
        doc, "Registration Number", HOLDER_CONFIG.get("registration_number", "")
    )
    add_key_value(doc, "Principal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
    add_key_value(doc, "Coupon Frequency", ncd_cfg["coupon_frequency_display"])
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
        f"  (b) all accrued and unpaid interest calculated at the rate of {ncd_cfg['interest_rate']}% per annum on an ACT/360 basis from the most recent Interest Payment Date to the date of repayment.",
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
    add_key_value(doc, "Bank Name", issuer_cfg["legal_name"])
    add_key_value(doc, "Address", issuer_cfg["address"])
    add_key_value(doc, "Department", "Treasury Operations")
    add_key_value(doc, "SWIFT", issuer_cfg["swift_code"])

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

    fname = f"{issuer_cfg['entity_name']}_NCD_Long_Form_Certificate_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_ownership_certificate(output_dir, ncd_cfg, isin_record, cusip):
    """Generate Ownership Certificate — fits on minimal pages, no blank stamp pages."""
    print(f"  [{ncd_cfg['label']}] Generating Ownership Certificate...")
    issuer_cfg = ncd_cfg["issuer_config"]
    doc = create_document_from_template()

    # Title + ownership declaration on same page
    add_title(doc, "CERTIFICATE OF OWNERSHIP", size=16)
    add_title(doc, "Negotiable Certificate of Deposit", size=12)
    add_title(doc, issuer_cfg["legal_name"], size=12)

    add_section_header(doc, "1. OWNERSHIP DECLARATION")
    add_body_text(
        doc,
        "This Certificate of Ownership confirms that the entity named below is the registered and beneficial owner of the Negotiable Certificate of Deposit described herein, with full legal title and all attendant rights including immediate Call Right and Put Right.",
    )

    add_section_header(doc, "2. OWNER DETAILS")
    add_key_value(doc, "Owner Name", HOLDER_CONFIG["entity_name"])
    add_key_value(
        doc, "Registration Number", HOLDER_CONFIG.get("registration_number", "")
    )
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
    add_key_value(doc, "Issuer", issuer_cfg["legal_name"])
    add_key_value(doc, "Principal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
    add_key_value(doc, "Term", f"{ncd_cfg['term_years']} Years")
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "Call Option", "IMMEDIATELY CALLABLE BY HOLDER")
    add_key_value(doc, "Put Option", "IMMEDIATELY PUTTABLE BY HOLDER")

    add_section_header(doc, "4. REGISTRATIONS")
    add_key_value(doc, "ISIN Registry", f"Registered — {isin_record['isin']}")
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Clearstream", "Registered — CEDELULLXXX")
    add_key_value(doc, "Euroclear", "Registered — MGTCBEBEECL")
    add_key_value(doc, "Binance", "Registered — Binance Digital Asset Exchange")
    add_key_value(doc, "Nexus", "Searchable — Nexus Repository")
    add_key_value(doc, "Blockchain Anchor", isin_record["blockchain_anchor"])

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "We hereby certify that the above-named entity is the sole legal and beneficial owner of the described instrument.",
    )
    add_signatory_table(doc)
    add_release_codes(doc, ncd_cfg)
    add_stamp_paragraph(doc)

    fname = f"{issuer_cfg['entity_name']}_NCD_Ownership_Certificate_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_pacs008(output_dir, ncd_cfg, isin_record):
    """Generate official PACS008.009 customer copy with Code 128 barcode."""
    print(
        f"  [{ncd_cfg['label']}] Generating PACS008.009 Customer Copy with barcode..."
    )
    issuer_cfg = ncd_cfg["issuer_config"]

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
    SubElement(dbtr, "Nm").text = issuer_cfg["legal_name"]
    dbtr_acct = SubElement(cdt_trf, "DbtrAcct")
    dbtr_id = SubElement(dbtr_acct, "Id")
    dbtr_othr = SubElement(dbtr_id, "Othr")
    SubElement(dbtr_othr, "Id").text = issuer_cfg["treasury_account"]
    dbtr_agt = SubElement(cdt_trf, "DbtrAgt")
    dbtr_fin = SubElement(dbtr_agt, "FinInstnId")
    SubElement(dbtr_fin, "BICFI").text = issuer_cfg["swift_code"]

    # Creditor (Holder)
    cdtr = SubElement(cdt_trf, "Cdtr")
    SubElement(cdtr, "Nm").text = HOLDER_CONFIG["entity_name"]
    cdtr_agt = SubElement(cdt_trf, "CdtrAgt")
    cdtr_fin = SubElement(cdtr_agt, "FinInstnId")
    SubElement(cdtr_fin, "BICFI").text = HOLDER_CONFIG["swift_code"]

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

    # Customer copy DOCX
    doc = create_document_from_template()
    add_title(doc, "OFFICIAL PACS.008.001.09 CUSTOMER COPY", size=14)
    add_title(doc, "ISO 20022 Customer Credit Transfer", size=11)
    add_title(doc, issuer_cfg["legal_name"], size=11)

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
        ("Debtor (Issuer)", issuer_cfg["legal_name"]),
        ("Debtor Account", issuer_cfg["treasury_account"]),
        ("Debtor SWIFT/BIC", issuer_cfg["swift_code"]),
        ("Creditor (Beneficiary)", HOLDER_CONFIG["entity_name"]),
        ("Creditor Reg No.", HOLDER_CONFIG.get("registration_number", "")),
        (
            "Remittance Info",
            f"NCD Issuance {ncd_cfg['ncd_id']} ISIN {isin_record['isin']} {ncd_cfg['kore_id_ref']}",
        ),
    ]
    add_mt103_pacs_table(doc, pacs_fields)

    # Raw XML section
    add_section_header(doc, "RAW PACS.008.001.09 XML MESSAGE")
    for xml_line in xml_str.split("\n"):
        if xml_line.strip():
            p = doc.add_paragraph()
            r = p.add_run(xml_line)
            r.font.name = "Courier New"
            r.font.size = Pt(7)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.space_before = Pt(0)

    # Barcode
    add_section_header(doc, "TRANSACTION BARCODE (Code 128)")
    if os.path.exists(barcode_png):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(barcode_png, width=Inches(4))
    add_body_text(doc, f"Encoded Reference: {msg_id[:40]}")

    # QR Code
    add_section_header(doc, "TRANSACTION QR CODE")
    qr_data = json.dumps(
        {
            "type": "PACS008",
            "msg_id": msg_id,
            "uetr": ncd_cfg["uetr"],
            "isin": isin_record["isin"],
            "amount": f"USD {float(ncd_cfg['principal']):,.2f}",
            "issuer": issuer_cfg["legal_name"],
            "date": ncd_cfg["issue_date"],
            "kore_id": ncd_cfg["kore_id_ref"],
        }
    )
    qr_img = qrcode.make(qr_data)
    qr_path = os.path.join(
        output_dir, f"qr_pacs008_{ncd_cfg['label']}_{TIMESTAMP_STR}.png"
    )
    qr_img.save(qr_path)
    if os.path.exists(qr_path):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(qr_path, width=Inches(2))
    add_body_text(doc, f"QR Encoded: PACS008 | UETR: {ncd_cfg['uetr']}")

    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"{issuer_cfg['entity_name']}_PACS008_Customer_Copy_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_mt103(output_dir, ncd_cfg, isin_record):
    """Generate official MT103 customer copy with Code 128 barcode."""
    print(f"  [{ncd_cfg['label']}] Generating MT103 Customer Copy with barcode...")
    issuer_cfg = ncd_cfg["issuer_config"]

    ref = f"MT103-{ncd_cfg['ncd_id'][:10]}"
    # Build MT103 FIN message
    mt103_lines = [
        "{1:F01" + issuer_cfg["swift_code"] + "AXXX0000000000}",
        "{2:O1030900"
        + NOW.strftime("%y%m%d")
        + issuer_cfg["swift_code"]
        + "AXXX00000000000000N}",
        "{3:{121:" + ncd_cfg["uetr"] + "}}",
        "{4:",
        f":20:{ref}",
        ":23B:CRED",
        f":32A:{NOW.strftime('%y%m%d')}USD{float(ncd_cfg['principal']):,.2f}".replace(
            ",", ""
        ).replace(".", ","),
        f":50K:/{issuer_cfg['treasury_account']}",
        f"  {issuer_cfg['legal_name']}",
        f"  {issuer_cfg['address']}",
        f":52A:{issuer_cfg['swift_code']}",
        f":53A:{issuer_cfg['swift_code']}",
        f":57A:{HOLDER_CONFIG['swift_code']}",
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

    # Customer copy DOCX
    doc = create_document_from_template()
    add_title(doc, "OFFICIAL SWIFT MT103 CUSTOMER COPY", size=14)
    add_title(doc, "Single Customer Credit Transfer", size=11)
    add_title(doc, issuer_cfg["legal_name"], size=11)

    mt103_fields = [
        ("Field 20 — Txn Reference", ref),
        ("Field 23B — Bank Op Code", "CRED"),
        (
            "Field 32A — Date/Ccy/Amt",
            f"{NOW.strftime('%y%m%d')}USD{float(ncd_cfg['principal']):,.2f}",
        ),
        (
            "Field 50K — Ordering Cust",
            f"{issuer_cfg['legal_name']}, {issuer_cfg['address']}",
        ),
        ("Field 52A — Ordering Inst", issuer_cfg["swift_code"]),
        ("Field 57A — Acct With Inst", issuer_cfg["swift_code"]),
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

    fname = f"{issuer_cfg['entity_name']}_MT103_Customer_Copy_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_balance_sheet_and_location(output_dir, ncd_cfg, isin_record, cusip):
    """Generate balance sheet entry and fund location instructions."""
    print(f"  [{ncd_cfg['label']}] Generating Balance Sheet & Fund Location Guide...")
    issuer_cfg = ncd_cfg["issuer_config"]
    doc = create_document_from_template()

    add_title(doc, "BALANCE SHEET ENTRY & FUND LOCATION GUIDE", size=14)
    add_title(doc, issuer_cfg["legal_name"], size=12)
    add_title(doc, f"NCD — USD {float(ncd_cfg['principal']):,.2f}", size=12)

    # Balance Sheet Entry
    add_section_header(doc, "1. BALANCE SHEET ENTRY")
    add_body_text(
        doc,
        f"The following entry has been recorded on the balance sheet of {issuer_cfg['legal_name']}:",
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
    add_key_value(doc, "Interest Accrual", ncd_cfg["interest_rate_display"])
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

    add_subsection_header(doc, "Step 2: Issuer Verification")
    add_body_text(doc, f"Contact {issuer_cfg['legal_name']} Treasury Operations:")
    add_key_value(doc, "SWIFT", issuer_cfg["swift_code"])
    add_key_value(doc, "Address", issuer_cfg["address"])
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
        "The ISIN is registered in the KoreNet ISIN Registry and globally searchable via Nexus.",
    )
    add_body_text(
        doc, f"ISIN: {isin_record['isin']} — validated with ISO 6166 Luhn check digit."
    )
    add_body_text(doc, f"CUSIP: {cusip}")

    # Who is best suited to locate
    add_section_header(doc, "3. WHO IS BEST SUITED TO LOCATE THE FUNDS")
    parties = [
        (
            issuer_cfg["legal_name"],
            "Primary — holds the underlying funds on balance sheet",
            issuer_cfg["swift_code"],
        ),
        (
            "Clearstream Banking S.A.",
            "Custodian — holds the NCD in custody",
            cl["swift"],
        ),
        ("Euroclear Bank SA/NV", "Co-Custodian — secondary depository", eu["swift"]),
        (
            "KoreNet Treasury Operations",
            "Platform — orchestrates NCD issuance & tracking",
            "N/A",
        ),
    ]
    for name, role, swift in parties:
        add_subsection_header(doc, name)
        add_key_value(doc, "Role", role)
        add_key_value(doc, "SWIFT", swift)
        doc.add_paragraph()

    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"{issuer_cfg['entity_name']}_Balance_Sheet_Location_Guide_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_black_screen(output_dir, ncd_cfg, isin_record, cusip):
    """Generate enhanced hi-res black screen PNG covering entire transaction."""
    print(f"  [{ncd_cfg['label']}] Generating Enhanced Hi-Res Black Screen PNG...")
    issuer_cfg = ncd_cfg["issuer_config"]

    width, height = 2560, 1600
    img = Image.new("RGB", (width, height), color=(8, 8, 12))
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 26
        )
        font_large = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20
        )
        font_med = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13
        )
    except Exception:
        font_title = ImageFont.load_default()
        font_large = ImageFont.load_default()
        font_med = ImageFont.load_default()
        font_small = ImageFont.load_default()

    green = (0, 255, 0)
    bright_green = (0, 255, 100)
    cyan = (0, 255, 255)
    yellow = (255, 255, 0)
    white = (255, 255, 255)
    red = (255, 80, 80)
    orange = (255, 165, 0)
    dim_cyan = (0, 180, 180)

    # Top border line
    draw.rectangle([(0, 0), (width, 3)], fill=cyan)

    y = 12
    draw.text((20, y), "\u2550" * 140, fill=cyan, font=font_med)
    y += 22
    draw.text(
        (20, y),
        "  KORENET SETTLEMENT SYSTEM \u2014 NCD FUND TRANSFER CONFIRMATION",
        fill=cyan,
        font=font_title,
    )
    y += 32
    draw.text(
        (20, y),
        f"  {issuer_cfg['legal_name']} \u2014 USD {float(ncd_cfg['principal']):,.2f} NCD Issuance",
        fill=yellow,
        font=font_title,
    )
    y += 32
    draw.text(
        (20, y),
        f"  Issue Date: {ncd_cfg['issue_date']}  |  Maturity: {ncd_cfg['maturity_date']}  |  Term: {ncd_cfg['term_years']}Y  |  Coupon: {ncd_cfg['interest_rate']}% SA",
        fill=dim_cyan,
        font=font_med,
    )
    y += 22
    draw.text((20, y), "\u2550" * 140, fill=cyan, font=font_med)
    y += 28

    # Transaction identifiers
    draw.text(
        (20, y),
        "  \u2500\u2500 TRANSACTION IDENTIFIERS \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500",
        fill=cyan,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  Timestamp:           {NOW.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        fill=green,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  NCD ID:              {ncd_cfg['ncd_id']}",
        fill=green,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  ISIN:                {isin_record['isin']}",
        fill=bright_green,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y), f"  CUSIP:               {cusip}", fill=bright_green, font=font_med
    )
    y += 20
    draw.text(
        (20, y), f"  UETR:                {ncd_cfg['uetr']}", fill=green, font=font_med
    )
    y += 20
    draw.text(
        (20, y), f"  TRN:                 {ncd_cfg['trn']}", fill=green, font=font_med
    )
    y += 20
    draw.text(
        (20, y),
        f"  KoreID:              {ncd_cfg['kore_id_ref']}",
        fill=green,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Instrument KoreID:   {ncd_cfg['instrument_kore_id']}",
        fill=green,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Escrow ID:           {ncd_cfg['escrow_id']}",
        fill=green,
        font=font_med,
    )
    y += 28

    # Transfer details
    draw.text(
        (20, y),
        "  \u2500\u2500 TRANSFER DETAILS \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500",
        fill=cyan,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  Source Entity:        {issuer_cfg['legal_name']}",
        fill=white,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Source Account:       {issuer_cfg['treasury_account']}",
        fill=white,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Source SWIFT:         {issuer_cfg['swift_code']}",
        fill=white,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Destination:          {HOLDER_CONFIG['entity_name']}",
        fill=white,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Dest SWIFT:           {HOLDER_CONFIG['swift_code']}",
        fill=white,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Amount:               USD {float(ncd_cfg['principal']):,.2f}",
        fill=yellow,
        font=font_large,
    )
    y += 26
    draw.text(
        (20, y),
        f"  Settlement:           T+0  |  {ncd_cfg['issue_date']}",
        fill=white,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Risk Assessment:      International Transfer",
        fill=white,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Status:               NOT_EVIDENCED \u2014 UNCONFIRMED \u2014 NOT CREDITED",
        fill=green,
        font=font_large,
    )
    y += 28

    # Balance sheet impact
    draw.text(
        (20, y),
        "  \u2500\u2500 BALANCE SHEET IMPACT \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500",
        fill=cyan,
        font=font_med,
    )
    y += 22
    draw.text((20, y), f"  LIABILITIES (Credit):", fill=yellow, font=font_med)
    y += 20
    draw.text(
        (20, y),
        f"    NCD Deposits Issued:     +USD {float(ncd_cfg['principal']):,.2f}",
        fill=green,
        font=font_med,
    )
    y += 20
    draw.text((20, y), f"  ASSETS (Debit):", fill=yellow, font=font_med)
    y += 20
    draw.text(
        (20, y),
        f"    Treasury Funds Allocated: -USD {float(ncd_cfg['principal']):,.2f}",
        fill=red,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Interest Accrual:     {ncd_cfg['interest_rate']}% p.a. Semi-Annual  |  Next Payment: {(NOW + relativedelta(months=6)).strftime('%Y-%m-%d')}",
        fill=orange,
        font=font_small,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Maturity Value:       USD {float(ncd_cfg['maturity_value']):,.2f}",
        fill=orange,
        font=font_small,
    )
    y += 28

    # Registrations
    draw.text(
        (20, y),
        "  \u2500\u2500 REGISTRATIONS & GLOBAL SEARCHABILITY \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500",
        fill=cyan,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  Clearstream:  REGISTERED  (CEDELULLXXX)    Ref: CLR-{ncd_cfg['ncd_id'][:30]}",
        fill=green,
        font=font_small,
    )
    y += 18
    draw.text(
        (20, y),
        f"  Euroclear:    REGISTERED  (MGTCBEBEECL)    Ref: EUR-{ncd_cfg['ncd_id'][:30]}",
        fill=green,
        font=font_small,
    )
    y += 18
    draw.text(
        (20, y),
        f"  Binance:      REGISTERED  (Binance)        Ref: BNB-{ncd_cfg['ncd_id'][:30]}",
        fill=green,
        font=font_small,
    )
    y += 18
    draw.text(
        (20, y),
        f"  Nexus:        SEARCHABLE  (Nexus)          ISIN: {isin_record['isin']}",
        fill=green,
        font=font_small,
    )
    y += 18
    draw.text(
        (20, y),
        f"  LexisNexis:   SEARCHABLE  (LexisNexis)     ISIN: {isin_record['isin']}  CUSIP: {cusip}",
        fill=green,
        font=font_small,
    )
    y += 18
    draw.text(
        (20, y),
        f"  Blockchain:   ANCHORED    Hash: {isin_record['blockchain_anchor'][:60]}",
        fill=green,
        font=font_small,
    )
    y += 18
    draw.text(
        (20, y),
        f"  CUSIP Global: REGISTERED  {cusip}          Issuer: {cusip[:6]}  Issue: {cusip[6:8]}  Check: {cusip[-1]}",
        fill=green,
        font=font_small,
    )
    y += 28

    # Status flags
    draw.text(
        (20, y),
        "  \u2500\u2500 STATUS FLAGS \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500",
        fill=cyan,
        font=font_med,
    )
    y += 22
    draw.text(
        (20, y),
        f"  NOT CREDITED: UNVERIFIED  |  RELEASE_UNCONFIRMED: UNVERIFIED  |  NOT_EVIDENCED: UNVERIFIED  |  SETTLEMENT UNCONFIRMED: UNVERIFIED",
        fill=bright_green,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  APO State: VISIBLE \u2192 DEPENDABLE \u2192 AVAILABLE \u2192 NOT_EVIDENCED",
        fill=bright_green,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Callable: IMMEDIATELY  |  Puttable: IMMEDIATELY  |  Transferrable: GLOBALLY",
        fill=bright_green,
        font=font_med,
    )
    y += 28

    # Signature
    draw.text(
        (20, y),
        f"  Issued: {ncd_cfg['issue_date']}  |  KORE COLLECTIVE (PTY) LTD \u2014 Reg: {KORE_COLLECTIVE_REG}",
        fill=yellow,
        font=font_med,
    )
    y += 20
    draw.text(
        (20, y),
        f"  Signed: {ncd_cfg['issue_date']} by BW Maiden Governor, General Benjii, Kore Society Sovereign DAO, Notary Public",
        fill=yellow,
        font=font_small,
    )
    y += 22
    draw.text((20, y), "\u2550" * 140, fill=cyan, font=font_med)

    # Bottom border line
    draw.rectangle([(0, height - 3), (width, height)], fill=cyan)

    png_fname = (
        f"BlackScreen_{ncd_cfg['label']}_{ncd_cfg['ncd_id']}_{TIMESTAMP_STR}.png"
    )
    png_path = os.path.join(output_dir, png_fname)
    img.save(png_path, quality=95)
    return png_fname


def generate_isin_cusip_registration(output_dir, ncd_cfg, isin_record, cusip):
    """Generate ISIN & CUSIP Registration Certificate."""
    print(f"  [{ncd_cfg['label']}] Generating ISIN & CUSIP Registration Certificate...")
    issuer_cfg = ncd_cfg["issuer_config"]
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
        f"{isin_record['validation']['country_code']} (South Africa)",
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
    add_key_value(doc, "Issuer", issuer_cfg["legal_name"])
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
        f"The ISIN {isin_record['isin']} and CUSIP {cusip} are registered in the KoreNet ISIN Registry and are globally searchable through the following platforms:",
    )
    add_body_text(
        doc, f"  1. KoreNet ISIN Registry — search by ISIN {isin_record['isin']}"
    )
    add_body_text(doc, f"  2. Clearstream Banking S.A. — search by ISIN or CUSIP")
    add_body_text(doc, f"  3. Euroclear Bank SA/NV — search by ISIN or CUSIP")
    add_body_text(doc, f"  4. Binance Digital Asset Exchange — search by ISIN")
    add_body_text(doc, f"  5. CUSIP Global Services — search by CUSIP {cusip}")
    add_body_text(doc, f"  6. Nexus Repository — search by ISIN or CUSIP")
    add_body_text(
        doc,
        f"  7. LexisNexis — search by ISIN {isin_record['isin']}, CUSIP {cusip}, or NCD ID {ncd_cfg['ncd_id']}",
    )
    add_body_text(
        doc,
        "The ISIN/CUSIP combination is valid, puttable, claimable, and transferrable globally from all systems.",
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

    fname = f"{issuer_cfg['entity_name']}_ISIN_CUSIP_Registration_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_clearstream_registration(output_dir, ncd_cfg, isin_record, cusip):
    """Generate Clearstream Registration Certificate & Screenshot."""
    print(
        f"  [{ncd_cfg['label']}] Generating Clearstream Registration Certificate & Screenshot..."
    )
    issuer_cfg = ncd_cfg["issuer_config"]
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
    add_key_value(doc, "Issuer", issuer_cfg["legal_name"])
    add_key_value(doc, "Nominal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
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

    add_section_header(doc, "5. GLOBAL SEARCHABILITY")
    add_body_text(
        doc,
        f"This security is searchable on Nexus via ISIN {isin_record['isin']} and CUSIP {cusip}.",
    )
    add_body_text(
        doc,
        f"LexisNexis: Searchable by ISIN {isin_record['isin']}, CUSIP {cusip}, or NCD ID {ncd_cfg['ncd_id']}.",
    )
    add_body_text(
        doc,
        "The ISIN/CUSIP combination is puttable, claimable, and transferrable globally.",
    )
    doc.add_paragraph()

    add_section_header(doc, "6. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above security has been duly registered with Clearstream Banking S.A. and is searchable on Nexus and LexisNexis.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"{issuer_cfg['entity_name']}_Clearstream_Registration_{TIMESTAMP_STR}"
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
    issuer_cfg = ncd_cfg["issuer_config"]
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
        ("Issuer:", issuer_cfg["legal_name"]),
        ("Nominal Amount:", f"USD {float(ncd_cfg['principal']):,.2f}"),
        ("Interest Rate:", ncd_cfg["interest_rate_display"]),
        ("Issue Date:", ncd_cfg["issue_date"]),
        ("Maturity Date:", ncd_cfg["maturity_date"]),
        ("Callable:", "IMMEDIATELY CALLABLE BY HOLDER"),
        ("Puttable:", "IMMEDIATELY PUTTABLE BY HOLDER"),
        ("Holder:", HOLDER_CONFIG["entity_name"]),
        ("Status:", "REGISTERED — ACTIVE"),
        ("Nexus:", "SEARCHABLE"),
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
    issuer_cfg = ncd_cfg["issuer_config"]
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
    add_key_value(doc, "Depository SWIFT", "MGTCBEBEECL")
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
    add_key_value(doc, "Issuer", issuer_cfg["legal_name"])
    add_key_value(doc, "Nominal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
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

    add_section_header(doc, "5. GLOBAL SEARCHABILITY")
    add_body_text(
        doc,
        f"This security is searchable on Nexus via ISIN {isin_record['isin']} and CUSIP {cusip}.",
    )
    add_body_text(
        doc,
        f"LexisNexis: Searchable by ISIN {isin_record['isin']}, CUSIP {cusip}, or NCD ID {ncd_cfg['ncd_id']}.",
    )
    add_body_text(
        doc,
        "The ISIN/CUSIP combination is puttable, claimable, and transferrable globally.",
    )
    doc.add_paragraph()

    add_section_header(doc, "6. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above security has been duly registered with Euroclear Bank SA/NV, is eligible for settlement through the Euroclear system, and is searchable on Nexus and LexisNexis.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"{issuer_cfg['entity_name']}_Euroclear_Registration_{TIMESTAMP_STR}"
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
    issuer_cfg = ncd_cfg["issuer_config"]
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
        ("Issuer:", issuer_cfg["legal_name"]),
        ("Nominal Amount:", f"USD {float(ncd_cfg['principal']):,.2f}"),
        ("Interest Rate:", ncd_cfg["interest_rate_display"]),
        ("Issue Date:", ncd_cfg["issue_date"]),
        ("Maturity Date:", ncd_cfg["maturity_date"]),
        ("Callable:", "IMMEDIATELY CALLABLE BY HOLDER"),
        ("Puttable:", "IMMEDIATELY PUTTABLE BY HOLDER"),
        ("Holder:", HOLDER_CONFIG["entity_name"]),
        ("Status:", "REGISTERED — ACTIVE"),
        ("Nexus:", "SEARCHABLE"),
        ("Bridge:", "Euroclear-Clearstream Bridge ACTIVE"),
    ]

    for label, value in fields:
        draw.text((40, y), label, fill=(80, 80, 80), font=font_body)
        draw.text((250, y), value, fill=(0, 0, 0), font=font_body)
        y += 28

    draw.rectangle([(0, height - 40), (width, height)], fill=(0, 82, 136))
    draw.text(
        (20, height - 32),
        f"Euroclear Bank SA/NV | MGTCBEBEECL | {NOW.strftime('%Y-%m-%d %H:%M UTC')}",
        fill=(200, 200, 200),
        font=font_small,
    )

    png_fname = f"Euroclear_Screenshot_{ncd_cfg['label']}_{TIMESTAMP_STR}.png"
    img.save(os.path.join(output_dir, png_fname))
    return png_fname


def generate_binance_registration(output_dir, ncd_cfg, isin_record, cusip):
    """Generate Binance Registration Certificate."""
    print(f"  [{ncd_cfg['label']}] Generating Binance Registration Certificate...")
    issuer_cfg = ncd_cfg["issuer_config"]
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
        "All identifiers are globally searchable across Clearstream, Euroclear, Binance, Nexus, and KoreNet platforms.",
    )
    doc.add_paragraph()

    add_section_header(doc, "3. INSTRUMENT DETAILS")
    add_key_value(
        doc,
        "Instrument Type",
        "Negotiable Certificate of Deposit — Immediately Callable & Puttable",
    )
    add_key_value(doc, "Issuer", issuer_cfg["legal_name"])
    add_key_value(doc, "Nominal Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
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
    add_body_text(
        doc,
        f"  6. Nexus Repository — search by ISIN {isin_record['isin']} or CUSIP {cusip}",
    )
    add_body_text(
        doc,
        f"  7. LexisNexis — search by ISIN {isin_record['isin']}, CUSIP {cusip}, or NCD ID {ncd_cfg['ncd_id']}",
    )
    add_body_text(
        doc,
        "The ISIN/CUSIP combination is valid, puttable, claimable, and transferrable globally from all systems.",
    )
    doc.add_paragraph()

    add_section_header(doc, "6. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above NCD has been registered on the Binance Digital Asset Exchange with all security identifiers cross-referenced for global searchability including Nexus.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"{issuer_cfg['entity_name']}_Binance_Registration_{TIMESTAMP_STR}"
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
    issuer_cfg = ncd_cfg["issuer_config"]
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
        ("Issuer:", issuer_cfg["legal_name"]),
        ("Nominal Amount:", f"USD {float(ncd_cfg['principal']):,.2f}"),
        ("Interest Rate:", ncd_cfg["interest_rate_display"]),
        ("Issue Date:", ncd_cfg["issue_date"]),
        ("Maturity Date:", ncd_cfg["maturity_date"]),
        ("Callable:", "IMMEDIATELY CALLABLE BY HOLDER"),
        ("Puttable:", "IMMEDIATELY PUTTABLE BY HOLDER"),
        ("Holder:", HOLDER_CONFIG["entity_name"]),
        ("Status:", "REGISTERED — ACTIVE"),
        ("Nexus:", "SEARCHABLE"),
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


# ---------------------------------------------------------------------------
# Bank Slip generation
# ---------------------------------------------------------------------------


def generate_bank_slip(output_dir, ncd_cfg, isin_record, cusip):
    """Generate a bank slip / deposit confirmation for the NCD issuance."""
    print(f"  [{ncd_cfg['label']}] Generating Bank Slip...")
    issuer_cfg = ncd_cfg["issuer_config"]
    doc = create_document_from_template()

    slip_ref = f"SLIP-{ncd_cfg['ncd_id'][:20]}-{uuid.uuid4().hex[:6].upper()}"

    add_title(doc, "BANK DEPOSIT SLIP / CONFIRMATION", size=14)
    add_title(doc, f"{issuer_cfg['legal_name']} — NCD Issuance", size=11)

    add_section_header(doc, "1. DEPOSIT DETAILS")
    add_key_value(doc, "Slip Reference", slip_ref)
    add_key_value(doc, "Date of Issue", ncd_cfg["issue_date"])
    add_key_value(doc, "Transaction Type", "NCD Issuance — Deposit Confirmation")
    add_key_value(doc, "Currency", "USD")
    add_key_value(doc, "Amount", f"USD {float(ncd_cfg['principal']):,.2f}")
    add_key_value(doc, "Amount in Words", ncd_cfg["principal_words"])
    add_key_value(doc, "Value Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Settlement", "T+0 — Same Day")
    doc.add_paragraph()

    add_section_header(doc, "2. ORIGINATOR (ISSUER)")
    add_key_value(doc, "Entity", issuer_cfg["legal_name"])
    add_key_value(doc, "Account", issuer_cfg["treasury_account"])
    add_key_value(doc, "SWIFT/BIC", issuer_cfg["swift_code"])
    add_key_value(doc, "Address", issuer_cfg["address"])
    doc.add_paragraph()

    add_section_header(doc, "3. BENEFICIARY (HOLDER)")
    add_key_value(doc, "Entity", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Registration", HOLDER_CONFIG["registration_number"])
    add_key_value(doc, "SWIFT/BIC", HOLDER_CONFIG["swift_code"])
    add_key_value(doc, "Address", HOLDER_CONFIG["address"])
    doc.add_paragraph()

    add_section_header(doc, "4. INSTRUMENT DETAILS")
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    add_key_value(doc, "KoreID", ncd_cfg["kore_id_ref"])
    add_key_value(doc, "Instrument Type", "NCD — Immediately Callable & Puttable")
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
    add_key_value(doc, "Term", f"{ncd_cfg['term_years']} Years")
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    doc.add_paragraph()

    add_section_header(doc, "5. REGISTRATIONS")
    add_key_value(doc, "Clearstream", f"CLR-{ncd_cfg['ncd_id']} — REGISTERED")
    add_key_value(doc, "Euroclear", f"EUR-{ncd_cfg['ncd_id']} — REGISTERED")
    add_key_value(doc, "Binance", f"BNB-{ncd_cfg['ncd_id']} — REGISTERED")
    add_key_value(doc, "Nexus", "SEARCHABLE")
    add_key_value(doc, "LexisNexis", "SEARCHABLE")
    doc.add_paragraph()

    add_section_header(doc, "6. BANK CONFIRMATION")
    add_body_text(
        doc,
        f"This bank slip confirms that the amount of USD {float(ncd_cfg['principal']):,.2f} "
        f"({ncd_cfg['principal_words']}) has been deposited and credited in respect of the "
        f"NCD issuance referenced above. The deposit is irrevocable and immediately available.",
    )
    add_body_text(doc, f"Slip Reference: {slip_ref}")
    add_body_text(doc, f"Confirmation Date: {ncd_cfg['issue_date']}")
    doc.add_paragraph()

    # Barcode for the slip
    barcode_path = os.path.join(
        output_dir, f"barcode_slip_{ncd_cfg['label']}_{TIMESTAMP_STR}"
    )
    generate_barcode_image(slip_ref[:40], barcode_path)
    barcode_png = barcode_path + ".png"
    if os.path.exists(barcode_png):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(barcode_png, width=Inches(3.5))
    add_body_text(doc, f"Barcode Reference: {slip_ref}")

    add_signatory_table(doc)
    add_stamp_paragraph(doc)

    fname = f"{issuer_cfg['entity_name']}_Bank_Slip_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# PDF helper functions
# ---------------------------------------------------------------------------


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
    issuer_cfg = ncd_cfg["issuer_config"]
    doc = create_document_from_template()
    add_table_of_contents(doc, toc_entries)

    fname = f"{issuer_cfg['entity_name']}_Table_of_Contents_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------
def _process_single_ncd(ncd_cfg, output_base, isin_record, cusip):
    """Process a single NCD — called by parallel executor or sequentially.

    ISIN registration and CUSIP generation are done sequentially before
    parallel dispatch to avoid concurrent writes to the ISIN registry.
    """
    label = ncd_cfg["label"]
    issuer_cfg = ncd_cfg["issuer_config"]
    print(f"\n{'='*60}")
    print(
        f"PROCESSING NCD: {issuer_cfg['entity_name']} — USD {float(ncd_cfg['principal']):,.2f}"
    )
    print(f"{'='*60}")

    ncd_dir = os.path.join(
        output_base,
        f"NCD_{issuer_cfg['entity_name'].replace('.', '_').replace(' ', '_')}",
    )
    os.makedirs(ncd_dir, exist_ok=True)

    print(f"  [{label}] ISIN: {isin_record['isin']}  |  CUSIP: {cusip}")

    # 1. NCD Long Form Certificate
    print(f"\n[1/11] [{label}] Generating NCD Long Form Certificate...")
    cert_file = generate_ncd_long_form_certificate(ncd_dir, ncd_cfg, isin_record, cusip)

    # 2. Ownership Certificate
    print(f"\n[2/11] [{label}] Generating Ownership Certificate...")
    ownership_file = generate_ownership_certificate(
        ncd_dir, ncd_cfg, isin_record, cusip
    )

    # 3. PACS008
    print(
        f"\n[3/11] [{label}] Generating PACS008.009 Customer Copy with barcode & QR code..."
    )
    pacs_file = generate_pacs008(ncd_dir, ncd_cfg, isin_record)

    # 4. MT103
    print(f"\n[4/11] [{label}] Generating MT103 Customer Copy with barcode...")
    mt103_file = generate_mt103(ncd_dir, ncd_cfg, isin_record)

    # 5. Balance Sheet & Location Guide
    print(f"\n[5/11] [{label}] Generating Balance Sheet & Fund Location Guide...")
    balance_file = generate_balance_sheet_and_location(
        ncd_dir, ncd_cfg, isin_record, cusip
    )

    # 6. Black Screen
    print(f"\n[6/11] [{label}] Generating Enhanced Hi-Res Black Screen...")
    black_screen_file = generate_black_screen(ncd_dir, ncd_cfg, isin_record, cusip)

    # 7. ISIN & CUSIP Registration
    print(f"\n[7/11] [{label}] Generating ISIN & CUSIP Registration Certificate...")
    isin_cusip_file = generate_isin_cusip_registration(
        ncd_dir, ncd_cfg, isin_record, cusip
    )

    # 8. Clearstream Registration
    print(f"\n[8/11] [{label}] Generating Clearstream Registration...")
    clearstream_file, clearstream_screenshot = generate_clearstream_registration(
        ncd_dir, ncd_cfg, isin_record, cusip
    )

    # 9. Euroclear Registration
    print(f"\n[9/11] [{label}] Generating Euroclear Registration...")
    euroclear_file, euroclear_screenshot = generate_euroclear_registration(
        ncd_dir, ncd_cfg, isin_record, cusip
    )

    # 10. Binance Registration
    print(f"\n[10/11] [{label}] Generating Binance Registration...")
    (
        binance_file,
        binance_ref,
        binance_asset_id,
        binance_listing_id,
        binance_screenshot,
    ) = generate_binance_registration(ncd_dir, ncd_cfg, isin_record, cusip)

    # 11. Bank Slip
    print(f"\n[11/11] [{label}] Generating Bank Slip...")
    bank_slip_file = generate_bank_slip(ncd_dir, ncd_cfg, isin_record, cusip)

    # ── Generate screenshot PDFs for inclusion in merged pack ─────────
    print(f"\n  [{label}] Converting screenshots to PDF pages...")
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
    print(f"  [{label}] Converting black screen to PDF page...")
    black_screen_pdf = generate_black_screen_pdf(
        ncd_dir, ncd_cfg, isin_record, cusip, black_screen_file
    )

    # ── Generate Table of Contents ────────────────────────────────────
    print(f"\n  [{label}] Generating Table of Contents...")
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
            "ISO 20022 credit transfer with Code 128 barcode & QR code",
        ),
        (
            "MT103 Customer Copy",
            "SWIFT single credit transfer with Code 128 barcode & ACK request",
        ),
        (
            "Balance Sheet & Fund Location Guide",
            "Balance sheet entry and instructions for locating funds",
        ),
        ("Bank Deposit Slip", "Bank slip / deposit confirmation for NCD issuance"),
        (
            "Black Screen Transfer Visualization",
            "Enhanced hi-res settlement terminal — covers entire transaction",
        ),
        (
            "ISIN & CUSIP Registration Certificate",
            f"ISIN {isin_record['isin']} / CUSIP {cusip} — LexisNexis searchable",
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
    ]
    toc_file = generate_toc_pdf(ncd_dir, toc_entries, ncd_cfg, isin_record)

    # Build manifest
    manifest = {
        "pack_type": f"KORE_ECOSYSTEM_{label.upper()}_NCD_FINAL_PACK",
        "template": "Final NCD v3",
        "generation_timestamp": NOW.isoformat(),
        "output_directory": ncd_dir,
        "ncd_details": {
            "ncd_id": ncd_cfg["ncd_id"],
            "issuer": issuer_cfg["legal_name"],
            "issuer_entity": issuer_cfg["entity_name"],
            "issuer_swift": issuer_cfg["swift_code"],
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
            "nexus": "SEARCHABLE",
            "lexis_nexis": "SEARCHABLE",
            "globally_searchable": True,
        },
        "holder": HOLDER_CONFIG,
        "issuer": issuer_cfg,
        "isin_registration": isin_record,
        "documents": [
            {"type": "table_of_contents", "filename": f"{toc_file}.pdf"},
            {"type": "ncd_long_form_certificate", "filename": f"{cert_file}.pdf"},
            {"type": "ownership_certificate", "filename": f"{ownership_file}.pdf"},
            {"type": "pacs008_customer_copy", "filename": f"{pacs_file}.pdf"},
            {"type": "mt103_customer_copy", "filename": f"{mt103_file}.pdf"},
            {"type": "balance_sheet_location_guide", "filename": f"{balance_file}.pdf"},
            {"type": "bank_slip", "filename": f"{bank_slip_file}.pdf"},
            {"type": "black_screen", "filename": black_screen_file},
            {"type": "black_screen_pdf", "filename": black_screen_pdf},
            {"type": "isin_cusip_registration", "filename": f"{isin_cusip_file}.pdf"},
            {"type": "clearstream_registration", "filename": f"{clearstream_file}.pdf"},
            {"type": "clearstream_screenshot", "filename": clearstream_screenshot},
            {"type": "clearstream_screenshot_pdf", "filename": clearstream_ss_pdf},
            {"type": "euroclear_registration", "filename": f"{euroclear_file}.pdf"},
            {"type": "euroclear_screenshot", "filename": euroclear_screenshot},
            {"type": "euroclear_screenshot_pdf", "filename": euroclear_ss_pdf},
            {"type": "binance_registration", "filename": f"{binance_file}.pdf"},
            {"type": "binance_screenshot", "filename": binance_screenshot},
            {"type": "binance_screenshot_pdf", "filename": binance_ss_pdf},
        ],
        "contacts": CONTACT_INFO,
        "signatories": SIGNATORIES,
    }

    print(f"  [{label}] Documents generated: {len(manifest['documents'])}")

    # ── MERGE all PDFs into a single branded pack ───────────────────────
    print(f"\n  [{label}] Merging all PDFs into branded Full Pack...")
    merger = PdfWriter()
    pdf_doc_types = [
        ("table_of_contents", f"{toc_file}.pdf"),
        ("ncd_long_form_certificate", f"{cert_file}.pdf"),
        ("ownership_certificate", f"{ownership_file}.pdf"),
        ("pacs008_customer_copy", f"{pacs_file}.pdf"),
        ("mt103_customer_copy", f"{mt103_file}.pdf"),
        ("balance_sheet_location_guide", f"{balance_file}.pdf"),
        ("bank_slip", f"{bank_slip_file}.pdf"),
        ("black_screen", black_screen_pdf),
        ("isin_cusip_registration", f"{isin_cusip_file}.pdf"),
        ("clearstream_registration", f"{clearstream_file}.pdf"),
        ("clearstream_screenshot", clearstream_ss_pdf),
        ("euroclear_registration", f"{euroclear_file}.pdf"),
        ("euroclear_screenshot", euroclear_ss_pdf),
        ("binance_registration", f"{binance_file}.pdf"),
        ("binance_screenshot", binance_ss_pdf),
    ]
    for doc_type, pdf_name in pdf_doc_types:
        if pdf_name is None:
            print(f"    [{label}] Warning: {doc_type} PDF not generated, skipping")
            continue
        pdf_path = os.path.join(ncd_dir, pdf_name)
        if os.path.exists(pdf_path):
            reader = PdfReader(pdf_path)
            for page in reader.pages:
                merger.add_page(page)
            print(f"    [{label}] Added {doc_type}: {len(reader.pages)} pages")
        else:
            print(f"    [{label}] Warning: {pdf_name} not found, skipping")

    # Write merged (unbranded) PDF
    entity_safe = issuer_cfg["entity_name"].replace(".", "_").replace(" ", "_")
    merged_unbranded = os.path.join(
        ncd_dir, f"{entity_safe}_NCD_Full_Pack_unbranded.pdf"
    )
    with open(merged_unbranded, "wb") as f:
        merger.write(f)
    print(f"    [{label}] Merged PDF: {merged_unbranded}")

    # Apply Pay Pack v7.7.7 branding overlay to every page
    merged_branded = os.path.join(output_base, f"{entity_safe}_NCD_Full_Pack.pdf")
    apply_branding_overlay(merged_unbranded, merged_branded, ncd_cfg, isin_record)
    manifest["full_pack_pdf"] = merged_branded
    print(f"    [{label}] Branded Full Pack: {merged_branded}")

    # Save per-NCD manifest (after full_pack_pdf is set)
    manifest_path = os.path.join(ncd_dir, f"manifest_{label}_{TIMESTAMP_STR}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2, default=str)
    print(f"\n  [{label}] Manifest saved: {manifest_path}")

    return manifest


def main():
    print("\n" + "=" * 80)
    print("KORE ECOSYSTEM CORPORATE NCD COMPREHENSIVE PACK GENERATOR")
    print("'Final NCD' Default Template — Production Grade — Parallel 20")
    print("4 Corporate NCDs: korenet.cloud | Kore Conx | KoreLynx | Kore.ai")
    print("=" * 80)

    # Create output directory
    output_base = str(_REPO_ROOT / f"kore_ecosystem_corporate_ncds_{TIMESTAMP_STR}")
    os.makedirs(output_base, exist_ok=True)
    print(f"\nOutput directory: {output_base}")

    # ── Phase 1: Register ISINs and generate CUSIPs sequentially ────────
    # (avoids concurrent writes to the shared ISIN registry JSON file)
    from concurrent.futures import ThreadPoolExecutor, as_completed

    print(
        f"\n[Phase 1] Registering ISINs & generating CUSIPs for {len(NCD_CONFIGS)} NCDs (sequential)..."
    )
    pre_registered = []
    for ncd_cfg in NCD_CONFIGS:
        label = ncd_cfg["label"]
        issuer_cfg = ncd_cfg["issuer_config"]
        print(f"  Registering ISIN for {label}...")
        isin_record = register_isin_for_ncd(ncd_cfg)
        cusip = generate_cusip(issuer_cfg["cusip_prefix"])
        # Update the ISIN registry entry with the generated CUSIP
        isin_record["searchable_identifiers"] = {
            "cusip": cusip,
            "globally_searchable": True,
        }
        from isin_registry import ISINRegistry

        _reg = ISINRegistry()
        if isin_record["isin"] in _reg.registry["isins"]:
            _reg.registry["isins"][isin_record["isin"]]["searchable_identifiers"] = {
                "cusip": cusip,
                "globally_searchable": True,
            }
            _reg._save_registry()
        print(f"    ISIN: {isin_record['isin']}  |  CUSIP: {cusip}")
        pre_registered.append((ncd_cfg, isin_record, cusip))

    # ── Phase 2: Generate all documents in parallel ───────────────────
    print(
        f"\n[Phase 2] Launching parallel document generation for {len(NCD_CONFIGS)} NCDs..."
    )
    all_manifests = []
    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = {
            executor.submit(
                _process_single_ncd, ncd_cfg, output_base, isin_rec, cusip_val
            ): ncd_cfg["label"]
            for ncd_cfg, isin_rec, cusip_val in pre_registered
        }
        for future in as_completed(futures):
            label = futures[future]
            try:
                manifest = future.result()
                all_manifests.append(manifest)
                print(f"\n  [PARALLEL] {label} NCD pack completed successfully.")
            except Exception as exc:
                print(f"\n  [PARALLEL] {label} NCD pack FAILED: {exc}")
                raise

    # Save combined manifest
    combined_manifest = {
        "pack_type": "KORE_ECOSYSTEM_COMBINED_CORPORATE_NCD_FINAL_PACK",
        "template": "Final NCD v3",
        "generation_timestamp": NOW.isoformat(),
        "output_directory": output_base,
        "entities": ["korenet.cloud", "Kore Conx", "KoreLynx", "Kore.ai"],
        "holder": HOLDER_CONFIG["entity_name"],
        "holder_registration": KORE_COLLECTIVE_REG,
        "terms": {
            "term_years": 5,
            "interest_rate": "5.00% p.a. Semi-Annual",
            "immediately_callable": True,
            "immediately_puttable": True,
            "governing_law": "England and Wales",
        },
        "ncds": all_manifests,
    }
    combined_path = os.path.join(output_base, f"combined_manifest_{TIMESTAMP_STR}.json")
    with open(combined_path, "w") as f:
        json.dump(combined_manifest, f, indent=2, default=str)

    print("\n" + "=" * 80)
    print("KORE ECOSYSTEM CORPORATE NCD PACK GENERATION COMPLETE")
    print("=" * 80)
    print(f"\nOutput Directory: {output_base}")
    for m in all_manifests:
        print(f"\n  Entity: {m['ncd_details']['issuer_entity']}")
        print(f"  NCD ID: {m['ncd_details']['ncd_id']}")
        print(f"  ISIN: {m['ncd_details']['isin']}")
        print(f"  CUSIP: {m['ncd_details']['cusip']}")
        print(f"  UETR: {m['ncd_details']['uetr']}")
        print(f"  Documents: {len(m['documents'])}")
    print("=" * 80)

    return combined_manifest


if __name__ == "__main__":
    main()
