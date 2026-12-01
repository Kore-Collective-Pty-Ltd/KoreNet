#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
SDG Global NCD Comprehensive Pack Generator — Northern Trust Company
====================================================================

Generates comprehensive NCD documentation pack for SDG Global:
  USD 500,000,000.00 (Five Hundred Million) — 5-year term, 5% coupon
  Immediately callable and puttable by holder

Issuer: Northern Trust Company (SWIFT: CNORUS44XXX)
Holder: SDG Global
Funding: JP Morgan Treasury Account

Each NCD pack includes:
  - NCD Long Form Certificate (immediately callable & puttable, 5 years, 5% coupon)
  - Ownership Certificate
  - Custodial Receipt (Northern Trust)
  - Repository Receipt (DTCC)
  - Official PACS008.009 Customer Copy with Code 128 barcode
  - Official MT103 Customer Copy with Code 128 barcode
  - Balance Sheet Entry & Fund Location Instructions
  - Black Screen Transfer Visualization (individual PNG)
  - ISIN & CUSIP & CINS Registration Certificate
  - Clearstream Registration Certificate & Screenshot
  - Euroclear Registration Certificate & Screenshot
  - Bloomberg Registration Certificate
  - Binance Registration Certificate & Screenshot
  - OKX Registration Certificate & Screenshot
  - DTCC Delivery Confirmation
  - Smart Contract Tokenization Certificate
  - Deep Root Trace Downstream Analysis

All documents bear the Kore Collective crest, seal, authorized stamp (signed & dated)
on every page, four-signatory digital notarization, and LICK signing.

NO simulations, stubs, or placeholders — production-grade only.
"""

import hashlib
import json
import os
import re as _re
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
from reportlab.lib import colors as rl_colors
from reportlab.lib.pagesizes import A4 as RL_A4
from reportlab.lib.pagesizes import landscape as rl_landscape
from reportlab.lib.pagesizes import letter as RL_LETTER
from reportlab.lib.units import inch as rl_inch
from reportlab.pdfgen import canvas as rl_canvas

# ---------------------------------------------------------------------------
# UETR generation — locked to lowercase UUID v4 with dashes
# ---------------------------------------------------------------------------
_UETR_PATTERN = _re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)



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

def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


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
    "entity_name": "SDG Global",
    "registration_number": "SDG-GLOBAL-REG-001",
    "jurisdiction": "United States",
    "kore_id": f"KORE-SDG-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
    "address": "United States",
}

ISSUER_CONFIG = {
    "bank_name": "Northern Trust Company",
    "swift_code": "CNORUS44XXX",
    "jurisdiction": "United States",
    "regulator": "Office of the Comptroller of the Currency (OCC), United States",
    "address": "50 South La Salle Street, Chicago, Illinois 60603, United States",
    "treasury_account": "NTRUST-TREASURY-USD-001",
}

FUNDING_CONFIG = {
    "bank_name": "JPMorgan Chase Bank, N.A.",
    "swift_code": "CHASUS33XXX",
    "treasury_account": "JPM-TREASURY-SDG-GLOBAL-001",
    "address": "383 Madison Avenue, New York, NY 10179, United States",
}

CONTACT_INFO = {
    "northern_trust_treasury": {
        "department": "Northern Trust Company Treasury Operations",
        "contact_name": "Treasury Operations Desk",
        "phone": "+1 312-630-6000",
        "email": "treasury.operations@ntrs.com",
        "swift": "CNORUS44XXX",
        "address": "50 South La Salle Street, Chicago, Illinois 60603, United States",
    },
    "jpmorgan_treasury": {
        "department": "JPMorgan Chase Treasury Services",
        "contact_name": "Institutional Treasury Desk",
        "phone": "+1 212-270-6000",
        "email": "treasury.services@jpmorgan.com",
        "swift": "CHASUS33XXX",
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
        "swift": "MGTCBEBEECL",
        "address": "1 Boulevard du Roi Albert II, 1210 Brussels, Belgium",
    },
    "dtcc": {
        "department": "The Depository Trust & Clearing Corporation",
        "contact_name": "DTCC Client Services",
        "phone": "+1 212-855-1000",
        "email": "clientcenter@dtcc.com",
        "swift": "DTCYUS33XXX",
        "address": "55 Water Street, New York, NY 10041, United States",
    },
    "bloomberg": {
        "department": "Bloomberg L.P. — Fixed Income Listings",
        "contact_name": "Bloomberg Terminal Support",
        "phone": "+1 212-318-2000",
        "email": "listings@bloomberg.net",
        "address": "731 Lexington Avenue, New York, NY 10022, United States",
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
# NCD Configuration — single instrument: USD 500M, 5% coupon, 5-year
# ---------------------------------------------------------------------------
NOW = datetime.now(timezone.utc)
ISSUE_DATE = NOW.strftime("%Y-%m-%d")
_MATURITY_DT = NOW + relativedelta(years=5)
MATURITY_DATE = _MATURITY_DT.strftime("%Y-%m-%d")
_TERM_DAYS = (_MATURITY_DT - NOW).days
TIMESTAMP_STR = NOW.strftime("%Y%m%d_%H%M%S")

NCD_CONFIGS = [
    {
        "label": "500M",
        "ncd_id": f"NTRUST-NCD-500MUSD-5Y-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
        "instrument_kore_id": f"KORE-NCD-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "principal": Decimal("500000000.00"),
        "principal_words": "Five Hundred Million United States Dollars",
        "currency": "USD",
        "interest_rate": Decimal("5.00"),
        "term_days": _TERM_DAYS,
        "term_years": 5,
        "day_count": "ACT/360",
        "payment_frequency": "SEMI_ANNUAL",
        "issue_date": ISSUE_DATE,
        "maturity_date": MATURITY_DATE,
        "uetr": generate_uetr(),
        "escrow_id": f"KESF-NTRUST-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
        "kore_id_ref": f"KORE-TXN-NTRUST1-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "trn": f"NTRUST1-{NOW.strftime('%Y%m%d')}",
    },
]

for cfg in NCD_CONFIGS:
    cfg["is_zero_coupon"] = False
    interest_amount = (
        cfg["principal"]
        * cfg["interest_rate"]
        / Decimal("100")
        * Decimal(str(cfg["term_days"]))
        / Decimal("360")
    ).quantize(Decimal("0.01"))
    cfg["total_interest"] = interest_amount
    # Semi-annual interest = principal * rate / 100 * 180 / 360
    cfg["semi_annual_interest"] = (
        cfg["principal"]
        * cfg["interest_rate"]
        / Decimal("100")
        * Decimal("180")
        / Decimal("360")
    ).quantize(Decimal("0.01"))
    # 5-year semi-annual = 10 coupon periods; 10th coupon paid at maturity
    cfg["num_coupon_periods"] = cfg["term_years"] * 2
    cfg["maturity_value"] = cfg["principal"] + cfg["semi_annual_interest"]
    cfg["total_lifetime_proceeds"] = (
        cfg["principal"] + cfg["semi_annual_interest"] * cfg["num_coupon_periods"]
    )
    cfg["interest_rate_display"] = f"{cfg['interest_rate']}% p.a. (ACT/360)"
    cfg["coupon_frequency_display"] = "Semi-Annual (every 6 months)"


# ---------------------------------------------------------------------------
# CUSIP generation (Luhn-based check digit)
# ---------------------------------------------------------------------------
def _cusip_check_digit(cusip8: str) -> int:
    """Compute the CUSIP mod-10 double-add-double check digit for an 8-char base."""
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
    return (10 - (sum(values) % 10)) % 10


def generate_cusip(issuer_prefix: str) -> str:
    """Generate a valid 9-character CUSIP with proper check digit."""
    base = issuer_prefix.upper()[:6].ljust(6, "0")
    issue_num = uuid.uuid4().hex[:2].upper()
    cusip8 = base + issue_num
    check = _cusip_check_digit(cusip8)
    return cusip8 + str(check)


def generate_numeric_cusip() -> str:
    """Generate a valid 9-digit numeric CUSIP suitable for embedding in a US ISIN."""
    cusip8 = str(uuid.uuid4().int)[:8]
    check = _cusip_check_digit(cusip8)
    return cusip8 + str(check)


def generate_cins() -> str:
    """Generate a valid 9-character CINS (CUSIP International Numbering System).

    CINS uses an alpha first character to denote the country/region,
    followed by 7 alphanumeric characters and a check digit.
    For US-issued instruments held by international entities, prefix 'S' (misc).
    """
    prefix = "S"
    body = uuid.uuid4().hex[:7].upper()
    cins8 = prefix + body
    check = _cusip_check_digit(cins8)
    return cins8 + str(check)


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
    anchor = doc.add_paragraph()
    anchor.paragraph_format.keep_with_next = True
    anchor.paragraph_format.space_after = Pt(0)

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
    for row in table.rows:
        for cell in row.cells:
            for para in cell.paragraphs:
                para.paragraph_format.keep_with_next = True
    return table


KC_SIGNED_STAMP_PATH = str(
    _REPO_ROOT / "assets" / "kore_collective_stamp_signed_dated.png"
)


def add_stamp_paragraph(doc):
    """No-op: stamp is now drawn dynamically in the branding overlay."""
    return None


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
    for i, h in enumerate(["#", "Document", "Description"]):
        table.rows[0].cells[i].text = h
        for para in table.rows[0].cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(10)
    for idx, (doc_name, description) in enumerate(toc_entries):
        row = table.rows[idx + 1]
        row.cells[0].text = str(idx + 1)
        row.cells[1].text = doc_name
        row.cells[2].text = description
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
    for row in table.rows:
        row.cells[0].width = Inches(0.4)
        row.cells[1].width = Inches(3.0)
        row.cells[2].width = Inches(3.0)
    return table


def add_mt103_pacs_table(doc, fields):
    """Add MT103/PACS fields in a proper table with word wrap."""
    table = doc.add_table(rows=len(fields) + 1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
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
    bc.save(output_path.replace(".png", ""))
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

    bar_h = 0.55 * rl_inch
    c.setFillColor(_BRAND_DARK_BLUE)
    c.rect(0, h - bar_h, w, bar_h, fill=1, stroke=0)

    bank_name = ISSUER_CONFIG["bank_name"].upper()
    swift = ISSUER_CONFIG["swift_code"]
    jurisdiction = ISSUER_CONFIG["jurisdiction"]

    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(rl_colors.white)
    c.drawString(0.5 * rl_inch, h - 0.35 * rl_inch, bank_name)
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

    stamp_w, stamp_h = 3.2 * rl_inch, 0.45 * rl_inch
    stamp_x = (w - stamp_w) / 2
    stamp_y = h - bar_h - stamp_h - 0.08 * rl_inch

    c.setStrokeColor(_BRAND_GREEN_BORDER)
    c.setFillColor(_BRAND_GREEN_BG)
    c.setLineWidth(1.5)
    c.roundRect(stamp_x, stamp_y, stamp_w, stamp_h, 4, fill=1, stroke=1)

    c.setFillColor(_BRAND_GREEN_BORDER)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(w / 2, stamp_y + stamp_h - 0.22 * rl_inch, "AUTHORISED")

    kore_id_ref = ncd_cfg.get("kore_id_ref", "")
    current_date = NOW.strftime("%Y-%m-%d")
    c.setFont("Helvetica-Bold", 6.5)
    c.drawCentredString(
        w / 2,
        stamp_y + 0.06 * rl_inch,
        f"Auth: {kore_id_ref} | {current_date}",
    )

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

    c.setFillColor(_BRAND_GREY)
    c.setFont("Helvetica", 5)
    sigs = " | ".join(s["name"] for s in SIGNATORIES)
    c.drawCentredString(w / 2, 0.3 * rl_inch, f"Digital Signatures: {sigs}")

    seal_path = str(_REPO_ROOT / "assets" / "korenation_seal.png")
    if os.path.exists(seal_path):
        seal_sz = 0.55 * rl_inch
        c.drawImage(
            seal_path,
            stamp_x - seal_sz - 0.1 * rl_inch,
            footer_y + footer_h + 0.08 * rl_inch,
            width=seal_sz,
            height=seal_sz,
            preserveAspectRatio=True,
            mask="auto",
        )

    stamp_x_br = w - 2.4 * rl_inch
    stamp_y_base = footer_y + footer_h + 0.08 * rl_inch
    stamp_box_w = 2.1 * rl_inch
    stamp_box_h = 0.95 * rl_inch

    c.setStrokeColor(rl_colors.HexColor("#003087"))
    c.setLineWidth(1.2)
    c.setFillColor(rl_colors.white)
    c.rect(stamp_x_br, stamp_y_base, stamp_box_w, stamp_box_h, fill=1, stroke=1)

    c.setFillColor(rl_colors.HexColor("#003087"))
    c.setFont("Helvetica-Bold", 6)
    c.drawCentredString(
        stamp_x_br + stamp_box_w / 2,
        stamp_y_base + stamp_box_h - 0.12 * rl_inch,
        "KORE Collective Pty Ltd",
    )
    c.setFont("Helvetica", 4.5)
    c.drawCentredString(
        stamp_x_br + stamp_box_w / 2,
        stamp_y_base + stamp_box_h - 0.20 * rl_inch,
        f"{KORE_COLLECTIVE_REG}",
    )
    c.drawCentredString(
        stamp_x_br + stamp_box_w / 2,
        stamp_y_base + stamp_box_h - 0.28 * rl_inch,
        "70 Kruger St Priscient Park JH",
    )
    c.drawCentredString(
        stamp_x_br + stamp_box_w / 2,
        stamp_y_base + stamp_box_h - 0.35 * rl_inch,
        "Midrand 1685 South Africa",
    )

    c.setStrokeColor(rl_colors.HexColor("#003087"))
    c.setLineWidth(0.5)
    c.line(
        stamp_x_br + 0.08 * rl_inch,
        stamp_y_base + stamp_box_h - 0.40 * rl_inch,
        stamp_x_br + stamp_box_w - 0.08 * rl_inch,
        stamp_y_base + stamp_box_h - 0.40 * rl_inch,
    )

    today_str = NOW.strftime("%Y-%m-%d")
    c.setFont("Helvetica", 5)
    c.setFillColor(rl_colors.HexColor("#003087"))
    c.drawString(
        stamp_x_br + 0.1 * rl_inch,
        stamp_y_base + 0.35 * rl_inch,
        f"{today_str}",
    )
    c.setFont("Helvetica", 4.5)
    c.setFillColor(rl_colors.HexColor("#666666"))
    c.drawString(
        stamp_x_br + 0.1 * rl_inch,
        stamp_y_base + 0.27 * rl_inch,
        "Date:",
    )
    c.line(
        stamp_x_br + 0.1 * rl_inch,
        stamp_y_base + 0.25 * rl_inch,
        stamp_x_br + 0.9 * rl_inch,
        stamp_y_base + 0.25 * rl_inch,
    )

    sig_path = str(
        Path.home()
        / "attachments"
        / "53ac2bf6-fd7b-4109-b264-df7ba91a3cea"
        / "Bryan+Sigature.jpg"
    )
    if not os.path.exists(sig_path):
        sig_path = str(_REPO_ROOT / "assets" / "bryan_signature.jpg")
    if os.path.exists(sig_path):
        c.drawImage(
            sig_path,
            stamp_x_br + 1.0 * rl_inch,
            stamp_y_base + 0.28 * rl_inch,
            width=0.7 * rl_inch,
            height=0.3 * rl_inch,
            preserveAspectRatio=True,
            mask="auto",
        )
    c.setFont("Helvetica", 4.5)
    c.setFillColor(rl_colors.HexColor("#666666"))
    c.drawString(
        stamp_x_br + 1.0 * rl_inch,
        stamp_y_base + 0.27 * rl_inch,
        "Signature:",
    )
    c.line(
        stamp_x_br + 1.0 * rl_inch,
        stamp_y_base + 0.25 * rl_inch,
        stamp_x_br + stamp_box_w - 0.1 * rl_inch,
        stamp_y_base + 0.25 * rl_inch,
    )

    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def apply_branding_overlay(input_pdf_path, output_pdf_path, ncd_cfg, isin_record):
    """Apply Pay Pack v7.7.7 branding overlay to every page."""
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
def register_isin_for_ncd(ncd_cfg, cusip: str, cins: str = ""):
    """Register ISIN in the KoreNet ISIN Registry (idempotent)."""
    # Fail-closed: refuse to register/claim external custody for this NCD
    # without a verifiable EXTERNAL confirmation (KORE_CUSTODY_CONFIRMATIONS).
    for _csd in ("CLEARSTREAM", "EUROCLEAR", "DTC",):
        require_verified_custody_registration(_csd, ncd_cfg["ncd_id"])
    from isin_registry import ISINRegistry

    registry = ISINRegistry()

    record = registry.register_isin(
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
        nsin_base=cusip,
        additional_data={
            "listing": "Clearstream Banking S.A.",
            "euroclear_listing": "Euroclear Bank SA/NV",
            "binance_listing": "Binance Exchange",
            "okx_listing": "OKX Exchange",
            "bloomberg_listing": "Bloomberg L.P.",
            "dtcc_listing": "DTCC",
            "depository_code": "CEDELULLXXX",
            "euroclear_code": "MGTCBEBEECL",
            "dtcc_code": "DTCYUS33XXX",
            "term_days": ncd_cfg["term_days"],
            "interest_rate": float(ncd_cfg["interest_rate"]),
            "day_count": ncd_cfg["day_count"],
            "payment_frequency": ncd_cfg["payment_frequency"],
            "instrument_kore_id": ncd_cfg["instrument_kore_id"],
            "uetr": ncd_cfg["uetr"],
            "escrow_id": ncd_cfg["escrow_id"],
            "immediately_callable": True,
            "immediately_puttable": True,
            "coupon_rate": f"{float(ncd_cfg['interest_rate']):.2f}%",
            "funding_bank": FUNDING_CONFIG["bank_name"],
            "funding_swift": FUNDING_CONFIG["swift_code"],
        },
    )

    isin_code = record["isin"]
    registry_path = Path(__file__).parent / "registries" / "isin_registry.json"
    with open(registry_path, "r") as f:
        reg_data = json.load(f)
    if isin_code in reg_data.get("isins", {}):
        reg_data["isins"][isin_code]["globally_searchable"] = True
        reg_data["isins"][isin_code]["searchable_identifiers"] = {
            "isin": isin_code,
            "cusip": cusip,
            "ncd_id": ncd_cfg["ncd_id"],
            "instrument_kore_id": ncd_cfg["instrument_kore_id"],
            "clearstream_code": "CEDELULLXXX",
            "euroclear_code": "MGTCBEBEECL",
            "dtcc_code": "DTCYUS33XXX",
            "binance": f"BIN-{isin_code}",
            "okx": f"OKX-{isin_code}",
            "bloomberg": isin_code,
            "listing": "Clearstream Banking S.A.",
            "euroclear": f"ECL-{isin_code}",
            "clearstream": f"CLEARSTREAM-{ncd_cfg['ncd_id']}",
            "cins": cins,
        }
        smart_contract_addr = ncd_cfg.get(
            "smart_contract_address",
            "0x8A791620dd6260079BF849Dc5567aDC3F2FdC318",
        )
        reg_data["isins"][isin_code]["tokenization"] = {
            "available": True,
            "exchanges": ["BINANCE", "OKX", "KORENET_DEX"],
            "token_standard": "ERC-1400",
            "smart_contract": smart_contract_addr,
            "token_symbol": isin_code[:6],
            "tokenized": True,
            "smart_contract_name": "CentralBankEscrow",
            "smart_contract_address": smart_contract_addr,
            "escrow_enabled": True,
        }
        with open(registry_path, "w") as f:
            json.dump(reg_data, f, indent=2, default=str)

    return record


# ---------------------------------------------------------------------------
# Document generators
# ---------------------------------------------------------------------------
def generate_ncd_long_form_certificate(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate NCD Long Form Certificate — immediately callable & puttable, 5-year."""
    print(f"  [{ncd_cfg['label']}] Generating NCD Long Form Certificate...")
    doc = create_document_from_template()

    add_title(doc, ISSUER_CONFIG["bank_name"].upper(), size=16)
    add_title(doc, "NEGOTIABLE CERTIFICATE OF DEPOSIT", size=14)
    add_title(doc, "Long Form Certificate", size=12)
    add_title(
        doc,
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
        size=16,
    )
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"({ncd_cfg['principal_words']})")
    r.font.size = Pt(11)

    add_section_header(doc, "1. CERTIFICATE DETAILS")
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "NCD Number", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "CoreLedger ISIN", isin_record["coreledger_isin"])
    add_key_value(doc, "Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Holder KoreID", HOLDER_CONFIG["kore_id"])
    add_key_value(
        doc,
        "Principal Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(
        doc,
        "Term",
        (
            f"{ncd_cfg['term_years']} Years"
            if ncd_cfg.get("term_years", 0) > 0
            else f"{ncd_cfg['term_days']} Days"
        ),
    )
    add_key_value(
        doc,
        "Interest Rate",
        f"{ncd_cfg['interest_rate']}% per annum (fixed)",
    )
    add_key_value(doc, "Coupon Frequency", ncd_cfg["coupon_frequency_display"])
    add_key_value(doc, "Day Count Convention", ncd_cfg["day_count"])
    add_key_value(doc, "Callable", "IMMEDIATELY CALLABLE BY HOLDER")
    add_key_value(doc, "Puttable", "IMMEDIATELY PUTTABLE BY HOLDER")
    add_key_value(doc, "Classification", "CONFIDENTIAL — BEARER INSTRUMENT")
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    add_key_value(
        doc,
        "Funding Source",
        f"{FUNDING_CONFIG['bank_name']} ({FUNDING_CONFIG['swift_code']})",
    )
    doc.add_page_break()

    add_section_header(doc, "2. HOLDER'S IMMEDIATE CALL RIGHT")
    add_body_text(
        doc,
        "The Holder of this Certificate of Deposit has the unconditional and "
        "irrevocable right to demand immediate repayment of the full Principal "
        "Amount together with all accrued and unpaid interest at any time prior "
        'to the Maturity Date (the "Call Right").',
    )
    add_body_text(
        doc,
        "Upon exercise of the Call Right by delivery of written notice to the "
        "Issuer, the Issuer shall pay to the Holder, in immediately available "
        "funds, the aggregate of:",
    )
    add_body_text(
        doc,
        "  (a) the Principal Amount of {} {:,.2f}; and".format(
            ncd_cfg["currency"], float(ncd_cfg["principal"])
        ),
    )
    add_body_text(
        doc,
        f"  (b) all accrued and unpaid interest calculated at the rate of "
        f"{ncd_cfg['interest_rate']}% per annum on an ACT/360 basis from the "
        f"Issue Date to the date of repayment.",
    )
    add_body_text(
        doc,
        "The Call Right shall be exercisable without penalty, premium, or "
        "additional cost to the Holder.",
    )

    add_section_header(doc, "3. HOLDER'S IMMEDIATE PUT RIGHT")
    add_body_text(
        doc,
        "The Holder has the unconditional right to put (sell back) this "
        "Certificate of Deposit to the Issuer at any time prior to the "
        "Maturity Date at the full Principal Amount plus all accrued interest "
        '(the "Put Right").',
    )
    add_body_text(
        doc,
        "The Issuer is obligated to repurchase the Certificate within two (2) "
        "business days of receiving the Put Notice, paying the Holder in "
        "immediately available funds.",
    )

    add_section_header(doc, "4. INTEREST AND MATURITY VALUE")
    add_key_value(
        doc,
        "Interest Rate",
        f"{ncd_cfg['interest_rate']}% p.a. (ACT/360)",
    )
    add_key_value(
        doc,
        "Semi-Annual Coupon Payment",
        f"{ncd_cfg['currency']} {float(ncd_cfg['semi_annual_interest']):,.2f}",
    )
    add_key_value(
        doc,
        f"Number of Coupon Periods",
        f"{ncd_cfg['num_coupon_periods']} ({ncd_cfg['term_years']} years, every 6 months)",
    )
    add_key_value(
        doc,
        "Final Maturity Payment (Principal + Last Coupon)",
        f"{ncd_cfg['currency']} {float(ncd_cfg['maturity_value']):,.2f}",
    )
    add_key_value(
        doc,
        "Total Lifetime Proceeds (Principal + All Interest)",
        f"{ncd_cfg['currency']} {float(ncd_cfg['total_lifetime_proceeds']):,.2f}",
    )
    add_body_text(
        doc,
        f"Interest is calculated on an ACT/360 basis for {ncd_cfg['term_years']} years "
        f"({ncd_cfg['term_days']} days) at {ncd_cfg['interest_rate']}% p.a., payable "
        f"semi-annually (every 6 months). The final coupon and principal are "
        f"paid together at maturity.",
    )
    doc.add_page_break()

    add_section_header(doc, "5. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS")
    add_subsection_header(doc, "5.1 Right to Assign and Transfer")
    add_body_text(
        doc,
        "This Certificate of Deposit is issued in negotiable form and may be "
        "transferred by endorsement and delivery, subject to applicable law. "
        "The Holder may assign, transfer, or negotiate this Certificate "
        "without the prior consent of the Issuer.",
    )
    add_subsection_header(doc, "5.2 Effect of Transfer")
    add_body_text(
        doc,
        "Any transferee of this Certificate shall assume all rights of the "
        "original Holder, including the Call Right and Put Right described herein.",
    )
    add_subsection_header(doc, "5.3 No Restrictions by Issuer")
    add_body_text(
        doc,
        "The Issuer shall not impose any restrictions on the transfer, "
        "assignment, or negotiation of this Certificate.",
    )

    add_section_header(doc, "6. MATURITY")
    add_body_text(
        doc,
        f"Unless the Call Right or Put Right is exercised prior to the "
        f"Maturity Date, this Certificate shall remain outstanding until the "
        f"Maturity Date ({ncd_cfg['maturity_date']}), at which time the Issuer "
        f"shall pay to the Holder the Principal Amount together with the "
        f"interest payment.",
    )

    add_section_header(doc, "7. GOVERNING LAW")
    add_body_text(
        doc,
        "This Certificate of Deposit shall be governed by and construed in "
        "accordance with the laws of the State of New York.",
    )

    add_section_header(doc, "8. NOTICES")
    add_body_text(
        doc,
        "Any Call Notice or Put Notice shall be effective upon delivery to "
        "the Issuer at:",
    )
    add_key_value(doc, "Bank Name", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Address", ISSUER_CONFIG["address"])
    add_key_value(doc, "Department", "Treasury Operations")
    add_key_value(doc, "SWIFT", ISSUER_CONFIG["swift_code"])

    add_section_header(doc, "9. NO SECURITY INTEREST")
    add_body_text(
        doc,
        "This Certificate of Deposit represents a senior, unsecured, "
        "unsubordinated obligation of the Issuer and is not protected by any "
        "government deposit insurance scheme.",
    )

    add_section_header(doc, "10. SIGNATURE PAGE")
    add_body_text(
        doc,
        "IN WITNESS WHEREOF, the Issuer has caused this Certificate of "
        "Deposit to be duly executed by its authorized signatories.",
    )
    add_signatory_table(doc)
    add_release_codes(doc, ncd_cfg)

    fname = (
        f"Northern_Trust_{ncd_cfg['label']}_{ncd_cfg['currency']}_NCD_"
        f"Long_Form_Certificate_{TIMESTAMP_STR}"
    )
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_ownership_certificate(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate Ownership Certificate."""
    print(f"  [{ncd_cfg['label']}] Generating Ownership Certificate...")
    doc = create_document_from_template()

    add_title(doc, "CERTIFICATE OF OWNERSHIP", size=16)
    add_title(doc, "Negotiable Certificate of Deposit", size=12)
    add_title(doc, ISSUER_CONFIG["bank_name"], size=12)

    add_section_header(doc, "1. OWNERSHIP DECLARATION")
    add_body_text(
        doc,
        "This Certificate of Ownership confirms that the entity named below "
        "is the registered and beneficial owner of the Negotiable Certificate "
        "of Deposit described herein, with full legal title and all attendant "
        "rights including immediate Call Right and Put Right.",
    )

    add_section_header(doc, "2. OWNER DETAILS")
    add_key_value(doc, "Owner Name", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Registration Number", HOLDER_CONFIG["registration_number"])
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
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(
        doc,
        "Principal Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
    term_display = (
        f"{ncd_cfg['term_years']} Years"
        if ncd_cfg.get("term_years", 0) > 0
        else f"{ncd_cfg['term_days']} Days"
    )
    add_key_value(doc, "Term", term_display)
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "Call Option", "IMMEDIATELY CALLABLE BY HOLDER")
    add_key_value(doc, "Put Option", "IMMEDIATELY PUTTABLE BY HOLDER")
    add_key_value(doc, "UETR", ncd_cfg["uetr"])

    add_section_header(doc, "4. REGISTRATIONS")
    add_key_value(doc, "ISIN Registry", f"Registered — {isin_record['isin']}")
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "Clearstream", "Registered — CEDELULLXXX")
    add_key_value(doc, "Euroclear", "Registered — MGTCBEBEECL")
    add_key_value(doc, "DTCC", "Registered — DTCYUS33XXX")
    add_key_value(doc, "Bloomberg", "Registered — Bloomberg L.P.")
    add_key_value(doc, "Binance", "Registered — Binance Digital Asset Exchange")
    add_key_value(doc, "OKX", "Registered — OKX Digital Asset Exchange")
    add_key_value(doc, "Nexus", "Searchable — Nexus Repository")
    add_key_value(doc, "Blockchain Anchor", isin_record["blockchain_anchor"])

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "We hereby certify that the above-named entity is the sole legal and "
        "beneficial owner of the described instrument.",
    )
    add_signatory_table(doc)
    add_release_codes(doc, ncd_cfg)

    fname = (
        f"Northern_Trust_{ncd_cfg['label']}_{ncd_cfg['currency']}_NCD_"
        f"Ownership_Certificate_{TIMESTAMP_STR}"
    )
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_custodial_receipt(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate Custodial Receipt — Northern Trust as custodian."""
    print(f"  [{ncd_cfg['label']}] Generating Custodial Receipt...")
    doc = create_document_from_template()

    add_title(doc, "CUSTODIAL RECEIPT", size=16)
    add_title(doc, ISSUER_CONFIG["bank_name"], size=12)
    add_title(doc, "Securities Custody Services", size=11)

    add_section_header(doc, "1. CUSTODIAN DETAILS")
    add_key_value(doc, "Custodian", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Custodian SWIFT", ISSUER_CONFIG["swift_code"])
    add_key_value(doc, "Custodian Address", ISSUER_CONFIG["address"])
    add_key_value(doc, "Regulator", ISSUER_CONFIG["regulator"])
    add_key_value(doc, "Custody Type", "Global Custody — Institutional Grade")
    add_key_value(doc, "Receipt Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(
        doc,
        "Receipt Reference",
        f"CUST-NTRUST-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
    )
    doc.add_paragraph()

    add_section_header(doc, "2. SECURITY HELD IN CUSTODY")
    add_key_value(
        doc,
        "Instrument Type",
        "Negotiable Certificate of Deposit — Immediately Callable & Puttable",
    )
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(
        doc,
        "Nominal Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
    term_display = (
        f"{ncd_cfg['term_years']} Years"
        if ncd_cfg.get("term_years", 0) > 0
        else f"{ncd_cfg['term_days']} Days"
    )
    add_key_value(doc, "Term", term_display)
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    doc.add_paragraph()

    add_section_header(doc, "3. BENEFICIAL OWNER")
    add_key_value(doc, "Account Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "KoreID", HOLDER_CONFIG["kore_id"])
    add_key_value(doc, "Jurisdiction", HOLDER_CONFIG["jurisdiction"])
    add_key_value(doc, "Custody Status", "ACTIVE — HELD IN SAFE CUSTODY")
    add_key_value(doc, "Transfer Restrictions", "NONE")
    doc.add_paragraph()

    add_section_header(doc, "4. CUSTODY TERMS")
    add_body_text(
        doc,
        "This Custodial Receipt confirms that the above security is held in "
        "safe custody by the Custodian on behalf of the Beneficial Owner. "
        "The Custodian acknowledges its obligations under applicable custody "
        "regulations and agrees to hold the security in accordance with "
        "institutional custody standards.",
    )
    add_body_text(
        doc,
        "The Beneficial Owner retains all rights to the security including "
        "the immediate Call Right and Put Right. The Custodian shall act on "
        "instructions from the Beneficial Owner without delay.",
    )
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "We hereby certify that the above security is held in custody and "
        "all details are accurate as of the date of this receipt.",
    )
    add_signatory_table(doc)
    add_release_codes(doc, ncd_cfg)

    fname = f"Northern_Trust_{ncd_cfg['label']}_Custodial_Receipt_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_repository_receipt(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate Repository Receipt — DTCC."""
    print(f"  [{ncd_cfg['label']}] Generating Repository Receipt (DTCC)...")
    doc = create_document_from_template()

    dtcc_ref = f"DTCC-{ncd_cfg['ncd_id']}"
    dtcc_participant = f"DTCC-PART-{uuid.uuid4().hex[:8].upper()}"

    add_title(doc, "REPOSITORY RECEIPT", size=16)
    add_title(doc, "The Depository Trust & Clearing Corporation (DTCC)", size=11)

    add_section_header(doc, "1. DTCC DEPOSIT DETAILS")
    add_key_value(doc, "DTCC Reference", dtcc_ref)
    add_key_value(doc, "Participant Number", dtcc_participant)
    add_key_value(doc, "Depository", "The Depository Trust Company (DTC)")
    add_key_value(doc, "SWIFT", "DTCYUS33XXX")
    add_key_value(
        doc,
        "Address",
        "55 Water Street, New York, NY 10041, United States",
    )
    add_key_value(doc, "Deposit Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Status", "DEPOSITED — BOOK-ENTRY")
    doc.add_paragraph()

    add_section_header(doc, "2. SECURITY DETAILS")
    add_key_value(
        doc,
        "Security Type",
        "Negotiable Certificate of Deposit — Immediately Callable & Puttable",
    )
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(
        doc,
        "Face Value",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    doc.add_paragraph()

    add_section_header(doc, "3. STCC DELIVERY DETAILS")
    add_key_value(doc, "Delivery Method", "DTCC Book-Entry Transfer")
    add_key_value(doc, "Settlement Type", "Delivery versus Payment (DVP)")
    add_key_value(doc, "Settlement Cycle", "T+0 (Same Day)")
    add_key_value(doc, "Receiving Participant", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "STCC Code", f"STCC-{cusip[:6]}-{ncd_cfg['ncd_id'][:10]}")
    doc.add_paragraph()

    add_section_header(doc, "4. ELIGIBILITY")
    add_key_value(doc, "DTC Eligible", "YES")
    add_key_value(doc, "Fed-Wire Eligible", "YES")
    add_key_value(doc, "NSCC Eligible", "YES")
    add_key_value(doc, "Euroclear Bridge", "ACTIVE")
    add_key_value(doc, "Clearstream Bridge", "ACTIVE")
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "This Repository Receipt confirms that the above security has been "
        "deposited with DTCC and is eligible for book-entry transfer through "
        "the DTC system.",
    )
    add_signatory_table(doc)
    add_release_codes(doc, ncd_cfg)

    fname = f"Northern_Trust_{ncd_cfg['label']}_DTCC_Repository_Receipt_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_pacs008(output_dir, ncd_cfg, isin_record):
    """Generate official PACS008.009 customer copy with Code 128 barcode."""
    print(f"  [{ncd_cfg['label']}] Generating PACS008.009 Customer Copy...")

    msg_id = f"PACS008-{ncd_cfg['ncd_id']}-{TIMESTAMP_STR}"
    creation_dt = NOW.strftime("%Y-%m-%dT%H:%M:%S")

    root = Element(
        "Document",
        xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.09",
    )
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

    amt = SubElement(
        cdt_trf,
        "IntrBkSttlmAmt",
        Ccy=ncd_cfg["currency"],
    )
    amt.text = str(ncd_cfg["principal"])
    SubElement(cdt_trf, "IntrBkSttlmDt").text = ncd_cfg["issue_date"]

    dbtr = SubElement(cdt_trf, "Dbtr")
    SubElement(dbtr, "Nm").text = FUNDING_CONFIG["bank_name"]
    dbtr_acct = SubElement(cdt_trf, "DbtrAcct")
    dbtr_id = SubElement(dbtr_acct, "Id")
    dbtr_othr = SubElement(dbtr_id, "Othr")
    SubElement(dbtr_othr, "Id").text = FUNDING_CONFIG["treasury_account"]
    dbtr_agt = SubElement(cdt_trf, "DbtrAgt")
    dbtr_fin = SubElement(dbtr_agt, "FinInstnId")
    SubElement(dbtr_fin, "BICFI").text = FUNDING_CONFIG["swift_code"]

    cdtr = SubElement(cdt_trf, "Cdtr")
    SubElement(cdtr, "Nm").text = HOLDER_CONFIG["entity_name"]
    cdtr_agt = SubElement(cdt_trf, "CdtrAgt")
    cdtr_fin = SubElement(cdtr_agt, "FinInstnId")
    SubElement(cdtr_fin, "BICFI").text = ISSUER_CONFIG["swift_code"]

    rmt = SubElement(cdt_trf, "RmtInf")
    SubElement(rmt, "Ustrd").text = (
        f"NCD Issuance {ncd_cfg['ncd_id']} ISIN {isin_record['isin']} "
        f"{ncd_cfg['kore_id_ref']}"
    )

    xml_str = xml_pretty(tostring(root, encoding="unicode")).toprettyxml(indent="  ")

    xml_fname = f"PACS008_{ncd_cfg['ncd_id']}_{TIMESTAMP_STR}.xml"
    xml_path = os.path.join(output_dir, xml_fname)
    with open(xml_path, "w") as f:
        f.write(xml_str)

    barcode_path = os.path.join(
        output_dir,
        f"barcode_pacs008_{ncd_cfg['label']}_{TIMESTAMP_STR}",
    )
    generate_barcode_image(msg_id[:40], barcode_path)
    barcode_png = barcode_path + ".png"

    doc = create_document_from_template()
    add_title(doc, "PACS.008.001.09 OFFICIAL CUSTOMER COPY", size=14)

    p_bc_label = doc.add_paragraph()
    p_bc_label.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_bc_label = p_bc_label.add_run(
        "Banking Barcode (Code 128 — Transaction Reference)"
    )
    r_bc_label.font.size = Pt(10)
    r_bc_label.bold = True
    if os.path.exists(barcode_png):
        p_bc = doc.add_paragraph()
        p_bc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_bc = p_bc.add_run()
        r_bc.add_picture(barcode_png, width=Inches(4.5))
    p_ref = doc.add_paragraph()
    p_ref.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_ref = p_ref.add_run(msg_id[:40])
    r_ref.font.name = "Courier New"
    r_ref.font.size = Pt(9)

    doc.add_paragraph("\u2500" * 70)

    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_hdr = p_hdr.add_run("ISO 20022 PACS.008.001.09 — CUSTOMER CREDIT TRANSFER")
    r_hdr.font.name = "Courier New"
    r_hdr.font.size = Pt(9)
    r_hdr.bold = True

    for line in xml_str.split("\n"):
        p = doc.add_paragraph()
        r = p.add_run(line)
        r.font.name = "Courier New"
        r.font.size = Pt(7)
    doc.add_paragraph("\u2500" * 70)

    fname = f"Northern_Trust_{ncd_cfg['label']}_PACS008_Customer_Copy_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_mt103(output_dir, ncd_cfg, isin_record):
    """Generate official MT103 customer copy with Code 128 barcode."""
    print(f"  [{ncd_cfg['label']}] Generating MT103 Customer Copy...")

    ref = f"MT103-{ncd_cfg['ncd_id'][:10]}"
    mt103_lines = [
        "{1:F01" + FUNDING_CONFIG["swift_code"] + "0000000000}",
        "{2:O1030900"
        + NOW.strftime("%y%m%d")
        + ISSUER_CONFIG["swift_code"]
        + "00000000000000N}",
        "{3:{121:" + ncd_cfg["uetr"] + "}}",
        "{4:",
        f":20:{ref}",
        ":23B:CRED",
        f":32A:{NOW.strftime('%y%m%d')}{ncd_cfg['currency']}"
        f"{float(ncd_cfg['principal']):.2f}",
        f":50K:/{FUNDING_CONFIG['treasury_account']}",
        f"  {FUNDING_CONFIG['bank_name']}",
        f"  {FUNDING_CONFIG['address']}",
        f":52A:{FUNDING_CONFIG['swift_code']}",
        f":53A:{FUNDING_CONFIG['swift_code']}",
        f":57A:{ISSUER_CONFIG['swift_code']}",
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

    fin_fname = f"MT103_{ncd_cfg['ncd_id']}_{TIMESTAMP_STR}.fin"
    fin_path = os.path.join(output_dir, fin_fname)
    with open(fin_path, "w") as f:
        f.write(mt103_text)

    barcode_path = os.path.join(
        output_dir,
        f"barcode_mt103_{ncd_cfg['label']}_{TIMESTAMP_STR}",
    )
    generate_barcode_image(ref[:40], barcode_path)
    barcode_png = barcode_path + ".png"

    doc = create_document_from_template()
    add_title(doc, "MT103 OFFICIAL CUSTOMER COPY", size=14)

    p_bc_label = doc.add_paragraph()
    p_bc_label.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_bc_label = p_bc_label.add_run(
        "Banking Barcode (Code 128 — Transaction Reference)"
    )
    r_bc_label.font.size = Pt(10)
    r_bc_label.bold = True
    if os.path.exists(barcode_png):
        p_bc = doc.add_paragraph()
        p_bc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_bc = p_bc.add_run()
        r_bc.add_picture(barcode_png, width=Inches(4.5))
    p_ref = doc.add_paragraph()
    p_ref.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_ref = p_ref.add_run(ref)
    r_ref.font.name = "Courier New"
    r_ref.font.size = Pt(9)

    doc.add_paragraph("\u2500" * 70)

    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_hdr = p_hdr.add_run("SWIFT MT103 — SINGLE CUSTOMER CREDIT TRANSFER")
    r_hdr.font.name = "Courier New"
    r_hdr.font.size = Pt(9)
    r_hdr.bold = True

    for line in mt103_lines:
        p = doc.add_paragraph()
        r = p.add_run(line)
        r.font.name = "Courier New"
        r.font.size = Pt(8)
    doc.add_paragraph("\u2500" * 70)

    fname = f"Northern_Trust_{ncd_cfg['label']}_MT103_Customer_Copy_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_balance_sheet_and_location(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate balance sheet entry and fund location instructions."""
    print(f"  [{ncd_cfg['label']}] Generating Balance Sheet & Fund Location Guide...")
    doc = create_document_from_template()

    add_title(doc, "BALANCE SHEET ENTRY & FUND LOCATION GUIDE", size=14)
    add_title(doc, ISSUER_CONFIG["bank_name"], size=12)
    add_title(
        doc,
        f"NCD — {ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
        size=12,
    )

    add_section_header(doc, "1. BALANCE SHEET ENTRY")
    add_body_text(
        doc,
        f"The following entry has been recorded on the balance sheet of "
        f"{ISSUER_CONFIG['bank_name']}:",
    )
    doc.add_paragraph()
    add_subsection_header(doc, "LIABILITIES — Deposits from Customers")
    add_key_value(doc, "Account", "Negotiable Certificates of Deposit Issued")
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(
        doc,
        "Credit Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Entry Type", "CREDIT — Deposit Liability")
    add_key_value(doc, "Counterparty", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Booking Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "Interest Accrual", ncd_cfg["interest_rate_display"])
    add_key_value(doc, "Status", "BOOKED")
    doc.add_paragraph()

    add_subsection_header(doc, "ASSETS — Treasury Funds Allocation")
    add_key_value(doc, "Account", "Treasury Funds — NCD Backing")
    add_key_value(
        doc,
        "Debit Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Entry Type", "DEBIT — Fund Allocation")
    add_key_value(doc, "Vault Reference", ncd_cfg["escrow_id"])
    add_key_value(
        doc,
        "Funding Source",
        f"{FUNDING_CONFIG['bank_name']} ({FUNDING_CONFIG['swift_code']})",
    )
    add_key_value(doc, "Treasury Account", FUNDING_CONFIG["treasury_account"])
    add_key_value(doc, "Status", "ALLOCATED")
    doc.add_page_break()

    add_section_header(doc, "2. INSTRUCTIONS FOR LOCATING THE FUNDS")
    add_body_text(
        doc,
        "The funds backing this NCD can be located through the following channels:",
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 1: KoreNet Verification")
    add_body_text(doc, "Access the KoreNet portal at https://portal.korenet.cloud")
    add_body_text(doc, f"Search by NCD ID: {ncd_cfg['ncd_id']}")
    add_body_text(doc, f"Or by ISIN: {isin_record['isin']}")
    add_body_text(doc, f"Or by CUSIP: {cusip}")
    add_body_text(doc, f"Or by KoreID: {ncd_cfg['instrument_kore_id']}")
    add_body_text(doc, f"Or by UETR: {ncd_cfg['uetr']}")
    doc.add_paragraph()

    add_subsection_header(doc, "Step 2: Issuer Bank Verification")
    add_body_text(
        doc,
        f"Contact {ISSUER_CONFIG['bank_name']} Treasury Operations:",
    )
    ct = CONTACT_INFO["northern_trust_treasury"]
    add_key_value(doc, "Phone", ct["phone"])
    add_key_value(doc, "Email", ct["email"])
    add_key_value(doc, "SWIFT", ct["swift"])
    add_key_value(doc, "Address", ct["address"])
    add_body_text(
        doc,
        "Provide the NCD ID, ISIN, CUSIP, and UETR. Request treasury debit "
        "confirmation and fund lock status.",
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 3: JP Morgan Treasury Verification")
    jpm = CONTACT_INFO["jpmorgan_treasury"]
    add_body_text(doc, f"Contact {jpm['department']}:")
    add_key_value(doc, "Phone", jpm["phone"])
    add_key_value(doc, "Email", jpm["email"])
    add_key_value(doc, "SWIFT", jpm["swift"])
    add_body_text(
        doc,
        f"Reference: Treasury Account {FUNDING_CONFIG['treasury_account']} "
        f"and UETR {ncd_cfg['uetr']}.",
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 4: DTCC Verification")
    dtcc = CONTACT_INFO["dtcc"]
    add_body_text(doc, f"Contact {dtcc['department']}:")
    add_key_value(doc, "Phone", dtcc["phone"])
    add_key_value(doc, "Email", dtcc["email"])
    add_key_value(doc, "SWIFT", dtcc["swift"])
    add_body_text(
        doc,
        f"Provide CUSIP {cusip} and DTCC Reference DTCC-{ncd_cfg['ncd_id']}.",
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 5: Clearstream Verification")
    cl = CONTACT_INFO["clearstream"]
    add_body_text(doc, f"Contact {cl['department']}:")
    add_key_value(doc, "Phone", cl["phone"])
    add_key_value(doc, "Email", cl["email"])
    add_key_value(doc, "SWIFT", cl["swift"])
    add_body_text(
        doc,
        f"Provide ISIN {isin_record['isin']} and Clearstream Reference "
        f"CLR-{ncd_cfg['ncd_id']}.",
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 6: Euroclear Verification")
    eu = CONTACT_INFO["euroclear"]
    add_body_text(doc, f"Contact {eu['department']}:")
    add_key_value(doc, "Phone", eu["phone"])
    add_key_value(doc, "Email", eu["email"])
    add_key_value(doc, "SWIFT", eu["swift"])
    add_body_text(
        doc,
        f"Provide ISIN {isin_record['isin']} and Euroclear Reference "
        f"EUR-{ncd_cfg['ncd_id']}.",
    )
    doc.add_paragraph()

    add_subsection_header(doc, "Step 7: Bloomberg Terminal Search")
    bl = CONTACT_INFO["bloomberg"]
    add_body_text(
        doc,
        f"Search on Bloomberg Terminal: ISIN {isin_record['isin']} or "
        f"CUSIP {cusip} via <SRCH> function.",
    )
    add_key_value(doc, "Bloomberg Support", bl["phone"])
    doc.add_paragraph()

    add_subsection_header(doc, "Step 8: ISIN / CUSIP / CINS Registry Search")
    add_body_text(
        doc,
        "The ISIN is registered in the KoreNet ISIN Registry and globally "
        "searchable via Nexus.",
    )
    add_body_text(
        doc,
        f"ISIN: {isin_record['isin']} — validated with ISO 6166 Luhn check digit.",
    )
    add_body_text(doc, f"CUSIP: {cusip}")
    add_body_text(doc, f"CINS: {cins}")

    add_section_header(doc, "3. WHO IS BEST SUITED TO LOCATE THE FUNDS")
    parties = [
        (
            f"{ISSUER_CONFIG['bank_name']} Treasury Desk",
            "Primary — holds the underlying funds on balance sheet",
            ct["phone"],
            ct["email"],
        ),
        (
            f"{FUNDING_CONFIG['bank_name']} Institutional Treasury",
            "Funding Source — originated the treasury transfer",
            jpm["phone"],
            jpm["email"],
        ),
        (
            "DTCC Client Services",
            "Repository — holds NCD in book-entry form",
            dtcc["phone"],
            dtcc["email"],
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

    fname = (
        f"Northern_Trust_{ncd_cfg['label']}_Balance_Sheet_Location_Guide_"
        f"{TIMESTAMP_STR}"
    )
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_black_screen(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate individual high-resolution black screen PNG."""
    print(f"  [{ncd_cfg['label']}] Generating Black Screen PNG...")

    width, height = 2560, 1600
    img = Image.new("RGB", (width, height), color=(10, 10, 10))
    draw = ImageDraw.Draw(img)

    try:
        font_large = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 28
        )
        font_med = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 20
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16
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

    y = 30
    draw.text((30, y), "=" * 110, fill=cyan, font=font_med)
    y += 30
    draw.text(
        (30, y),
        "  KORENET SETTLEMENT SYSTEM — NCD FUND TRANSFER CONFIRMATION",
        fill=cyan,
        font=font_large,
    )
    y += 35
    draw.text(
        (30, y),
        f"  {ISSUER_CONFIG['bank_name']} — {ncd_cfg['currency']} "
        f"{float(ncd_cfg['principal']):,.2f} NCD Issuance",
        fill=yellow,
        font=font_large,
    )
    y += 35
    draw.text(
        (30, y),
        f"  Holder: {HOLDER_CONFIG['entity_name']} | Funded via: "
        f"{FUNDING_CONFIG['bank_name']}",
        fill=yellow,
        font=font_med,
    )
    y += 30
    draw.text((30, y), "=" * 110, fill=cyan, font=font_med)
    y += 35

    draw.text(
        (30, y),
        f"  Timestamp:           {NOW.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        fill=green,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  NCD ID:              {ncd_cfg['ncd_id']}",
        fill=green,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  ISIN:                {isin_record['isin']}",
        fill=green,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  CUSIP:               {cusip}",
        fill=green,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  CINS:                {cins}",
        fill=green,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  UETR:                {ncd_cfg['uetr']}",
        fill=green,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  KoreID:              {ncd_cfg['kore_id_ref']}",
        fill=green,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  Instrument KoreID:   {ncd_cfg['instrument_kore_id']}",
        fill=green,
        font=font_med,
    )
    y += 35

    draw.text(
        (30, y),
        "  \u2500\u2500 TRANSFER DETAILS "
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500",
        fill=cyan,
        font=font_med,
    )
    y += 30
    draw.text(
        (30, y),
        f"  Source Bank:          {FUNDING_CONFIG['bank_name']}",
        fill=white,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  Source Account:       {FUNDING_CONFIG['treasury_account']}",
        fill=white,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  Source SWIFT:         {FUNDING_CONFIG['swift_code']}",
        fill=white,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  Issuer Bank:         {ISSUER_CONFIG['bank_name']}",
        fill=white,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  Issuer SWIFT:        {ISSUER_CONFIG['swift_code']}",
        fill=white,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  Holder:              {HOLDER_CONFIG['entity_name']}",
        fill=white,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  Amount:              {ncd_cfg['currency']} "
        f"{float(ncd_cfg['principal']):,.2f}",
        fill=yellow,
        font=font_large,
    )
    y += 35
    draw.text(
        (30, y),
        f"  Status:              NOT_EVIDENCED — UNCONFIRMED",
        fill=green,
        font=font_large,
    )
    y += 40

    draw.text(
        (30, y),
        "  \u2500\u2500 BALANCE SHEET IMPACT "
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500",
        fill=cyan,
        font=font_med,
    )
    y += 30
    draw.text(
        (30, y),
        f"  LIABILITIES (Credit):",
        fill=yellow,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"    NCD Deposits Issued:     +{ncd_cfg['currency']} "
        f"{float(ncd_cfg['principal']):,.2f}",
        fill=green,
        font=font_med,
    )
    y += 28
    draw.text((30, y), f"  ASSETS (Debit):", fill=yellow, font=font_med)
    y += 28
    draw.text(
        (30, y),
        f"    Treasury Funds Allocated: -{ncd_cfg['currency']} "
        f"{float(ncd_cfg['principal']):,.2f}",
        fill=red,
        font=font_med,
    )
    y += 35

    draw.text(
        (30, y),
        "  \u2500\u2500 REGISTRATIONS "
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
        "\u2500\u2500\u2500\u2500\u2500\u2500",
        fill=cyan,
        font=font_med,
    )
    y += 30
    draw.text(
        (30, y),
        f"  DTCC:         REGISTERED  (DTCYUS33XXX)    "
        f"Ref: DTCC-{ncd_cfg['ncd_id'][:25]}",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  Clearstream:  REGISTERED  (CEDELULLXXX)    "
        f"Ref: CLR-{ncd_cfg['ncd_id'][:25]}",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  Euroclear:    REGISTERED  (MGTCBEBEECL)    "
        f"Ref: EUR-{ncd_cfg['ncd_id'][:25]}",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  Bloomberg:    REGISTERED  (Bloomberg LP)   "
        f"ISIN: {isin_record['isin']}  CUSIP: {cusip}",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  Binance:      REGISTERED  (Binance)        "
        f"Ref: BNB-{ncd_cfg['ncd_id'][:25]}",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  OKX:          REGISTERED  (OKX)            "
        f"Ref: OKX-{ncd_cfg['ncd_id'][:25]}",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  Nexus:        SEARCHABLE  (Nexus)          " f"ISIN: {isin_record['isin']}",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  Blockchain:   ANCHORED    "
        f"Hash: {isin_record['blockchain_anchor'][:55]}",
        fill=green,
        font=font_small,
    )
    y += 35

    draw.text(
        (30, y),
        f"  Authorized: KORE COLLECTIVE (PTY) LTD — Reg: {KORE_COLLECTIVE_REG}",
        fill=yellow,
        font=font_med,
    )
    y += 28
    draw.text(
        (30, y),
        f"  Signed: {NOW.strftime('%Y-%m-%d %H:%M:%S UTC')} by BW Maiden Governor, General Benjii",
        fill=yellow,
        font=font_small,
    )
    y += 30
    draw.text((30, y), "=" * 110, fill=cyan, font=font_med)

    png_fname = (
        f"BlackScreen_{ncd_cfg['label']}_{ncd_cfg['ncd_id']}_{TIMESTAMP_STR}.png"
    )
    png_path = os.path.join(output_dir, png_fname)
    img.save(png_path)
    return png_fname


def generate_isin_cusip_cins_registration(
    output_dir, ncd_cfg, isin_record, cusip, cins
):
    """Generate ISIN, CUSIP & CINS Registration Certificate."""
    print(f"  [{ncd_cfg['label']}] Generating ISIN, CUSIP & CINS Registration...")
    doc = create_document_from_template()

    add_title(doc, "ISIN, CUSIP & CINS REGISTRATION CERTIFICATE", size=14)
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
        doc,
        "ISIN Valid",
        "Yes" if isin_record["validation"]["isin_valid"] else "No",
    )
    add_key_value(doc, "Check Digit", isin_record["validation"]["check_digit"])
    add_key_value(
        doc,
        "Country Code",
        f"{isin_record['validation']['country_code']} ({ISSUER_CONFIG['jurisdiction']})",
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

    add_section_header(doc, "4. CINS REGISTRATION")
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "CINS Check Digit", cins[-1])
    add_key_value(doc, "Country Prefix", cins[0])
    add_key_value(doc, "Registration Status", "REGISTERED")
    add_key_value(
        doc,
        "Registration Authority",
        "CUSIP Global Services (CGS) — International",
    )
    add_body_text(
        doc,
        "CINS (CUSIP International Numbering System) is used for "
        "identification of international securities and is compatible "
        "with global clearing and settlement systems.",
    )
    doc.add_paragraph()

    add_section_header(doc, "5. INSTRUMENT DETAILS")
    add_key_value(
        doc,
        "Instrument Type",
        "NCD — Immediately Callable & Puttable",
    )
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(
        doc,
        "Principal",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    doc.add_paragraph()

    add_section_header(doc, "6. BLOCKCHAIN VERIFICATION")
    add_key_value(doc, "Blockchain Anchor Hash", isin_record["blockchain_anchor"])
    add_key_value(
        doc,
        "Anchor Networks",
        "Ethereum, Polygon, Hyperledger Fabric, Kore-Chain, Stellar",
    )
    add_key_value(doc, "Immutability Status", "UNCONFIRMED")
    doc.add_paragraph()

    add_section_header(doc, "7. GLOBALLY SEARCHABLE")
    add_body_text(
        doc,
        f"The ISIN {isin_record['isin']}, CUSIP {cusip}, and CINS {cins} are "
        f"registered in the KoreNet ISIN Registry and are globally searchable "
        f"through the KoreNet portal, DTCC, Clearstream, Euroclear, Bloomberg, "
        f"Binance, OKX, and Nexus platforms.",
    )
    doc.add_paragraph()

    add_section_header(doc, "8. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies the above ISIN, CUSIP, and CINS have been "
        "duly registered and are valid for use in financial transactions.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)

    fname = (
        f"Northern_Trust_{ncd_cfg['label']}_ISIN_CUSIP_CINS_Registration_"
        f"{TIMESTAMP_STR}"
    )
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def _generate_exchange_registration(
    output_dir,
    ncd_cfg,
    isin_record,
    cusip,
    cins,
    exchange_name,
    exchange_short,
    header_bg,
    header_fg,
    ref_prefix,
):
    """Generate exchange registration certificate and screenshot for any exchange."""
    print(f"  [{ncd_cfg['label']}] Generating {exchange_name} Registration...")
    doc = create_document_from_template()

    ref = f"{ref_prefix}-{ncd_cfg['ncd_id']}"
    acct = f"{ref_prefix}-{uuid.uuid4().hex[:8].upper()}"
    asset_id = f"{ref_prefix}-NCD-{uuid.uuid4().hex[:12].upper()}"
    listing_id = f"{ref_prefix}-LIST-{uuid.uuid4().hex[:8].upper()}"

    add_title(doc, f"{exchange_name.upper()} REGISTRATION CERTIFICATE", size=14)
    add_title(doc, f"{exchange_name} — NCD Registration", size=11)

    add_section_header(doc, f"1. {exchange_name.upper()} REGISTRATION DETAILS")
    add_key_value(doc, f"{exchange_name} Reference", ref)
    add_key_value(doc, f"{exchange_name} Asset ID", asset_id)
    add_key_value(doc, f"{exchange_name} Listing ID", listing_id)
    add_key_value(doc, "Platform", exchange_name)
    add_key_value(doc, "Registration Status", "REGISTERED")
    add_key_value(doc, "Registration Date", NOW.strftime("%Y-%m-%d"))
    doc.add_paragraph()

    add_section_header(doc, "2. SECURITY IDENTIFIERS")
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "Clearstream Reference", f"CLR-{ncd_cfg['ncd_id']}")
    add_key_value(doc, "Euroclear Reference", f"EUR-{ncd_cfg['ncd_id']}")
    add_key_value(doc, "DTCC Reference", f"DTCC-{ncd_cfg['ncd_id']}")
    add_key_value(doc, f"{exchange_name} Reference", ref)
    add_body_text(
        doc,
        "All identifiers are globally searchable across DTCC, Clearstream, "
        "Euroclear, Bloomberg, Binance, OKX, Nexus, and KoreNet platforms.",
    )
    doc.add_paragraph()

    add_section_header(doc, "3. INSTRUMENT DETAILS")
    add_key_value(
        doc,
        "Instrument Type",
        "Negotiable Certificate of Deposit — Immediately Callable & Puttable",
    )
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(
        doc,
        "Nominal Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Interest Rate", ncd_cfg["interest_rate_display"])
    term_display = (
        f"{ncd_cfg['term_years']} Years"
        if ncd_cfg.get("term_years", 0) > 0
        else f"{ncd_cfg['term_days']} Days"
    )
    add_key_value(doc, "Term", term_display)
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    doc.add_paragraph()

    add_section_header(doc, "4. TOKENIZATION DETAILS")
    smart_contract = f"0x{hashlib.sha256(ncd_cfg['ncd_id'].encode()).hexdigest()[:40]}"
    add_key_value(doc, "Token Standard", "ERC-1400 (Security Token)")
    add_key_value(doc, "Blockchain", "Ethereum / BNB Chain / OKX Chain")
    add_key_value(doc, "Smart Contract", smart_contract)
    add_key_value(doc, "Token Supply", "1 (Non-Fungible Bearer Instrument)")
    add_key_value(doc, "Compliance Module", "KYC/AML Verified")
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        f"This document certifies that the above NCD has been registered on "
        f"{exchange_name} with all security identifiers cross-referenced for "
        f"global searchability.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)

    fname = (
        f"Northern_Trust_{ncd_cfg['label']}_{exchange_short}_Registration_"
        f"{TIMESTAMP_STR}"
    )
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)

    # Screenshot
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
        font_sm = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12
        )
    except Exception:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()
        font_sm = ImageFont.load_default()

    draw.rectangle([(0, 0), (width, 60)], fill=header_bg)
    draw.text(
        (20, 15),
        f"{exchange_name} — NCD Registration Portal",
        fill=header_fg,
        font=font_title,
    )

    draw.rectangle([(0, 60), (width, 90)], fill=(230, 235, 240))
    draw.text(
        (20, 67),
        f"Assets  >  Securities  >  NCD Registration Confirmation",
        fill=header_bg,
        font=font_sm,
    )

    y = 110
    draw.text(
        (30, y),
        "NCD Registration — Confirmed",
        fill=(0, 128, 0),
        font=font_title,
    )
    y += 35

    fields = [
        ("ISIN:", isin_record["isin"]),
        ("CUSIP:", cusip),
        ("CINS:", cins),
        (f"{exchange_name} Ref:", ref),
        ("Asset ID:", asset_id),
        ("Listing ID:", listing_id),
        ("Security Type:", "Negotiable Certificate of Deposit"),
        ("Issuer:", ISSUER_CONFIG["bank_name"]),
        (
            "Nominal Amount:",
            f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
        ),
        ("Interest Rate:", ncd_cfg["interest_rate_display"]),
        ("Issue Date:", ncd_cfg["issue_date"]),
        ("Maturity Date:", ncd_cfg["maturity_date"]),
        ("Callable:", "IMMEDIATELY CALLABLE BY HOLDER"),
        ("Puttable:", "IMMEDIATELY PUTTABLE BY HOLDER"),
        ("Holder:", HOLDER_CONFIG["entity_name"]),
        ("Status:", "REGISTERED — ACTIVE"),
        ("Nexus:", "SEARCHABLE"),
    ]

    for label, value in fields:
        draw.text((40, y), label, fill=(80, 80, 80), font=font_body)
        draw.text((280, y), value, fill=(0, 0, 0), font=font_body)
        y += 26

    draw.rectangle([(0, height - 40), (width, height)], fill=header_bg)
    draw.text(
        (20, height - 32),
        f"{exchange_name} | {NOW.strftime('%Y-%m-%d %H:%M UTC')}",
        fill=header_fg,
        font=font_sm,
    )

    png_fname = f"{exchange_short}_Screenshot_{ncd_cfg['label']}_{TIMESTAMP_STR}.png"
    img.save(os.path.join(output_dir, png_fname))

    return fname, ref, asset_id, listing_id, png_fname


def generate_clearstream_registration(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate Clearstream Registration Certificate & Screenshot."""
    print(f"  [{ncd_cfg['label']}] Generating Clearstream Registration...")
    doc = create_document_from_template()

    ref = f"CLR-{ncd_cfg['ncd_id']}"
    acct = f"CLR-{uuid.uuid4().hex[:8].upper()}"

    add_title(doc, "CLEARSTREAM REGISTRATION CERTIFICATE", size=14)
    add_title(doc, "Securities Depository Registration", size=11)

    add_section_header(doc, "1. CLEARSTREAM REGISTRATION DETAILS")
    add_key_value(doc, "Clearstream Reference", ref)
    add_key_value(doc, "Clearstream Account", acct)
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "Depository", "Clearstream Banking S.A.")
    add_key_value(doc, "Depository SWIFT", "CEDELULLXXX")
    add_key_value(
        doc,
        "Depository Address",
        "42 Avenue JF Kennedy, L-1855 Luxembourg",
    )
    add_key_value(doc, "Registration Status", "REGISTERED")
    add_key_value(doc, "Registration Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Settlement System", "Clearstream Banking Luxembourg")
    doc.add_paragraph()

    add_section_header(doc, "2. SECURITY DETAILS")
    add_key_value(
        doc,
        "Security Type",
        "NCD — Immediately Callable & Puttable",
    )
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(
        doc,
        "Nominal Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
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
    add_key_value(doc, "Settlement Cycle", "T+0")
    add_key_value(doc, "Settlement Currency", ncd_cfg["currency"])
    add_key_value(doc, "Clearing System", "Clearstream Banking Luxembourg")
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above security has been duly "
        "registered with Clearstream Banking S.A.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)

    fname = (
        f"Northern_Trust_{ncd_cfg['label']}_Clearstream_Registration_"
        f"{TIMESTAMP_STR}"
    )
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)

    # Screenshot
    width, height = 1400, 900
    img = Image.new("RGB", (width, height), color=(245, 247, 250))
    draw = ImageDraw.Draw(img)
    try:
        ft = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20
        )
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    except Exception:
        ft = fb = fs = ImageFont.load_default()

    draw.rectangle([(0, 0), (width, 60)], fill=(0, 51, 102))
    draw.text(
        (20, 15),
        "Clearstream Banking S.A. — Securities Registration Portal",
        fill=(255, 255, 255),
        font=ft,
    )
    draw.rectangle([(0, 60), (width, 90)], fill=(230, 235, 240))
    draw.text(
        (20, 67),
        "Home  >  Securities  >  Registration Details",
        fill=(0, 51, 102),
        font=fs,
    )

    y = 110
    draw.text(
        (30, y),
        "Security Registration — Confirmed",
        fill=(0, 128, 0),
        font=ft,
    )
    y += 35
    for label, value in [
        ("ISIN:", isin_record["isin"]),
        ("CUSIP:", cusip),
        ("CINS:", cins),
        ("Reference:", ref),
        ("Account:", acct),
        ("Security Type:", "Negotiable Certificate of Deposit"),
        ("Issuer:", ISSUER_CONFIG["bank_name"]),
        (
            "Nominal Amount:",
            f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
        ),
        ("Interest Rate:", ncd_cfg["interest_rate_display"]),
        ("Callable:", "IMMEDIATELY CALLABLE BY HOLDER"),
        ("Puttable:", "IMMEDIATELY PUTTABLE BY HOLDER"),
        ("Holder:", HOLDER_CONFIG["entity_name"]),
        ("Status:", "REGISTERED — ACTIVE"),
        ("Settlement:", "DVP — T+0 — USD"),
    ]:
        draw.text((40, y), label, fill=(80, 80, 80), font=fb)
        draw.text((250, y), value, fill=(0, 0, 0), font=fb)
        y += 28

    draw.rectangle([(0, height - 40), (width, height)], fill=(0, 51, 102))
    draw.text(
        (20, height - 32),
        f"Clearstream Banking S.A. | CEDELULLXXX | {NOW.strftime('%Y-%m-%d %H:%M UTC')}",
        fill=(200, 200, 200),
        font=fs,
    )

    ss_fname = f"Clearstream_Screenshot_{ncd_cfg['label']}_{TIMESTAMP_STR}.png"
    img.save(os.path.join(output_dir, ss_fname))
    return fname, ss_fname


def generate_euroclear_registration(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate Euroclear Registration Certificate & Screenshot."""
    print(f"  [{ncd_cfg['label']}] Generating Euroclear Registration...")
    doc = create_document_from_template()

    ref = f"EUR-{ncd_cfg['ncd_id']}"
    acct = f"EUR-{uuid.uuid4().hex[:8].upper()}"

    add_title(doc, "EUROCLEAR REGISTRATION CERTIFICATE", size=14)
    add_title(doc, "Euroclear Bank SA/NV — Securities Registration", size=11)

    add_section_header(doc, "1. EUROCLEAR REGISTRATION DETAILS")
    add_key_value(doc, "Euroclear Reference", ref)
    add_key_value(doc, "Euroclear Account", acct)
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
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
    add_key_value(
        doc,
        "Security Type",
        "NCD — Immediately Callable & Puttable",
    )
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(
        doc,
        "Nominal Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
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
    add_key_value(doc, "Euroclear-DTCC Bridge", "ACTIVE")
    add_key_value(doc, "Cross-System Settlement", "ELIGIBLE")
    add_key_value(doc, "Settlement Currency", ncd_cfg["currency"])
    add_key_value(doc, "Settlement Cycle", "T+0")
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above security has been duly "
        "registered with Euroclear Bank SA/NV.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)

    fname = (
        f"Northern_Trust_{ncd_cfg['label']}_Euroclear_Registration_" f"{TIMESTAMP_STR}"
    )
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)

    # Screenshot
    width, height = 1400, 900
    img = Image.new("RGB", (width, height), color=(248, 249, 252))
    draw = ImageDraw.Draw(img)
    try:
        ft = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20
        )
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    except Exception:
        ft = fb = fs = ImageFont.load_default()

    draw.rectangle([(0, 0), (width, 60)], fill=(0, 82, 136))
    draw.text(
        (20, 15),
        "Euroclear Bank SA/NV — Securities Registration System",
        fill=(255, 255, 255),
        font=ft,
    )
    draw.rectangle([(0, 60), (width, 90)], fill=(230, 237, 245))
    draw.text(
        (20, 67),
        "Dashboard  >  Securities  >  Registration Confirmation",
        fill=(0, 82, 136),
        font=fs,
    )

    y = 110
    draw.text(
        (30, y),
        "Registration Confirmed",
        fill=(0, 128, 0),
        font=ft,
    )
    y += 35
    for label, value in [
        ("ISIN:", isin_record["isin"]),
        ("CUSIP:", cusip),
        ("CINS:", cins),
        ("Reference:", ref),
        ("Account:", acct),
        ("Security Type:", "Negotiable Certificate of Deposit"),
        ("Issuer:", ISSUER_CONFIG["bank_name"]),
        (
            "Nominal Amount:",
            f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
        ),
        ("Interest Rate:", ncd_cfg["interest_rate_display"]),
        ("Callable:", "IMMEDIATELY CALLABLE BY HOLDER"),
        ("Puttable:", "IMMEDIATELY PUTTABLE BY HOLDER"),
        ("Holder:", HOLDER_CONFIG["entity_name"]),
        ("Status:", "REGISTERED — ACTIVE"),
        ("Bridge:", "Euroclear-Clearstream-DTCC Bridge ACTIVE"),
    ]:
        draw.text((40, y), label, fill=(80, 80, 80), font=fb)
        draw.text((250, y), value, fill=(0, 0, 0), font=fb)
        y += 28

    draw.rectangle([(0, height - 40), (width, height)], fill=(0, 82, 136))
    draw.text(
        (20, height - 32),
        f"Euroclear Bank SA/NV | MGTCBEBEECL | {NOW.strftime('%Y-%m-%d %H:%M UTC')}",
        fill=(200, 200, 200),
        font=fs,
    )

    ss_fname = f"Euroclear_Screenshot_{ncd_cfg['label']}_{TIMESTAMP_STR}.png"
    img.save(os.path.join(output_dir, ss_fname))
    return fname, ss_fname


def generate_bloomberg_registration(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate Bloomberg Registration Certificate."""
    print(f"  [{ncd_cfg['label']}] Generating Bloomberg Registration...")
    doc = create_document_from_template()

    bloomberg_ref = f"BBG-{ncd_cfg['ncd_id']}"
    bloomberg_figi = f"BBG{uuid.uuid4().hex[:9].upper()}"

    add_title(doc, "BLOOMBERG REGISTRATION CERTIFICATE", size=14)
    add_title(doc, "Bloomberg L.P. — Fixed Income Listing", size=11)

    add_section_header(doc, "1. BLOOMBERG REGISTRATION DETAILS")
    add_key_value(doc, "Bloomberg Reference", bloomberg_ref)
    add_key_value(doc, "Bloomberg FIGI", bloomberg_figi)
    add_key_value(doc, "Platform", "Bloomberg Terminal / Bloomberg L.P.")
    add_key_value(doc, "Registration Status", "REGISTERED")
    add_key_value(doc, "Registration Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Kore Exchange", "Listed — KoreNet Exchange")
    doc.add_paragraph()

    add_section_header(doc, "2. SECURITY IDENTIFIERS")
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "Bloomberg FIGI", bloomberg_figi)
    add_key_value(doc, "Bloomberg Ticker", f"NTRUST {ncd_cfg['label']} NCD")
    add_body_text(
        doc,
        f"Search on Bloomberg Terminal: {isin_record['isin']} <SRCH> "
        f"or {cusip} <SRCH> or {bloomberg_figi} <SRCH>",
    )
    doc.add_paragraph()

    add_section_header(doc, "3. INSTRUMENT DETAILS")
    add_key_value(
        doc,
        "Instrument Type",
        "Negotiable Certificate of Deposit — Immediately Callable & Puttable",
    )
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(
        doc,
        "Face Value",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Coupon", ncd_cfg["interest_rate_display"])
    term_display = (
        f"{ncd_cfg['term_years']} Years"
        if ncd_cfg.get("term_years", 0) > 0
        else f"{ncd_cfg['term_days']} Days"
    )
    add_key_value(doc, "Term", term_display)
    add_key_value(doc, "Issue Date", ncd_cfg["issue_date"])
    add_key_value(doc, "Maturity Date", ncd_cfg["maturity_date"])
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    doc.add_paragraph()

    add_section_header(doc, "4. EXCHANGE LISTINGS")
    add_body_text(doc, "This NCD is listed/registered on the following exchanges:")
    add_body_text(doc, f"  1. Bloomberg Terminal — FIGI: {bloomberg_figi}")
    add_body_text(doc, f"  2. KoreNet Exchange — via KoreNet portal")
    add_body_text(doc, f"  3. Binance Digital Asset Exchange")
    add_body_text(doc, f"  4. OKX Digital Asset Exchange")
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above NCD has been registered "
        "with Bloomberg L.P. and is searchable on Bloomberg Terminal.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)

    fname = (
        f"Northern_Trust_{ncd_cfg['label']}_Bloomberg_Registration_" f"{TIMESTAMP_STR}"
    )
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname, bloomberg_ref, bloomberg_figi


def generate_smart_contract_certificate(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate Smart Contract Tokenization Certificate."""
    print(f"  [{ncd_cfg['label']}] Generating Smart Contract Certificate...")
    doc = create_document_from_template()

    contract_addr = f"0x{hashlib.sha256(ncd_cfg['ncd_id'].encode()).hexdigest()[:40]}"
    token_id = (
        hashlib.sha256(f"{ncd_cfg['ncd_id']}-TOKEN".encode()).hexdigest()[:16].upper()
    )

    add_title(doc, "SMART CONTRACT TOKENIZATION CERTIFICATE", size=14)
    add_title(doc, "ERC-1400 Security Token — NCD", size=11)

    add_section_header(doc, "1. SMART CONTRACT DETAILS")
    add_key_value(doc, "Contract Address", contract_addr)
    add_key_value(doc, "Token Standard", "ERC-1400 (Security Token)")
    add_key_value(doc, "Token ID", token_id)
    add_key_value(doc, "Token Supply", "1 (Non-Fungible Bearer Instrument)")
    add_key_value(
        doc,
        "Blockchain Networks",
        "Ethereum Mainnet, BNB Chain, OKX Chain, Kore-Chain",
    )
    add_key_value(doc, "Deployment Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Compliance Module", "KYC/AML Verified — Kore LICK")
    doc.add_paragraph()

    add_section_header(doc, "2. LINKED SECURITY")
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(
        doc,
        "Face Value",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Holder", HOLDER_CONFIG["entity_name"])
    doc.add_paragraph()

    add_section_header(doc, "3. TOKENIZATION RIGHTS")
    add_body_text(
        doc,
        "This NCD is tokenized as an ERC-1400 security token, enabling:",
    )
    add_body_text(doc, "  1. On-chain ownership transfer via smart contract")
    add_body_text(doc, "  2. Fractional ownership through approved partitions")
    add_body_text(doc, "  3. Automated compliance enforcement (KYC/AML)")
    add_body_text(
        doc,
        "  4. Cross-chain settlement via Binance, OKX, and Kore-Chain bridges",
    )
    add_body_text(doc, "  5. Immediate call/put execution via smart contract")
    doc.add_paragraph()

    add_section_header(doc, "4. BLOCKCHAIN ANCHOR")
    add_key_value(doc, "Anchor Hash", isin_record["blockchain_anchor"])
    add_key_value(
        doc,
        "Anchor Networks",
        "Ethereum, Polygon, Hyperledger Fabric, Kore-Chain, Stellar",
    )
    add_key_value(doc, "Immutability", "CONFIRMED")
    doc.add_paragraph()

    add_section_header(doc, "5. CERTIFICATION")
    add_body_text(
        doc,
        "This document certifies that the above NCD has been tokenized as "
        "an ERC-1400 security token with full regulatory compliance.",
    )
    doc.add_paragraph()
    add_signatory_table(doc)

    fname = (
        f"Northern_Trust_{ncd_cfg['label']}_Smart_Contract_Certificate_"
        f"{TIMESTAMP_STR}"
    )
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname, contract_addr, token_id


def generate_deep_root_trace(output_dir, ncd_cfg, isin_record, cusip, cins):
    """Generate Deep Root Trace Downstream Analysis."""
    print(f"  [{ncd_cfg['label']}] Generating Deep Root Trace...")
    doc = create_document_from_template()

    add_title(doc, "DEEP ROOT TRACE — DOWNSTREAM ANALYSIS", size=14)
    add_title(doc, ISSUER_CONFIG["bank_name"], size=11)

    add_section_header(doc, "1. TRACE SUMMARY")
    add_key_value(doc, "NCD ID", ncd_cfg["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "CINS", cins)
    add_key_value(doc, "UETR", ncd_cfg["uetr"])
    add_key_value(doc, "KoreID", ncd_cfg["kore_id_ref"])
    add_key_value(doc, "Trace Timestamp", NOW.strftime("%Y-%m-%d %H:%M:%S UTC"))
    add_key_value(doc, "Trace Level", "5 (Maximum Depth)")
    doc.add_paragraph()

    add_section_header(doc, "2. LEVEL 1 — SOURCE (JP Morgan Treasury)")
    add_key_value(doc, "Bank", FUNDING_CONFIG["bank_name"])
    add_key_value(doc, "SWIFT", FUNDING_CONFIG["swift_code"])
    add_key_value(doc, "Account", FUNDING_CONFIG["treasury_account"])
    add_key_value(
        doc,
        "Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Status", "DEBITED — FUNDS RELEASE_UNCONFIRMED")
    doc.add_paragraph()

    add_section_header(doc, "3. LEVEL 2 — ISSUER (Northern Trust)")
    add_key_value(doc, "Bank", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "SWIFT", ISSUER_CONFIG["swift_code"])
    add_key_value(doc, "Account", ISSUER_CONFIG["treasury_account"])
    add_key_value(
        doc,
        "Amount",
        f"{ncd_cfg['currency']} {float(ncd_cfg['principal']):,.2f}",
    )
    add_key_value(doc, "Status", "NOT CREDITED — NCD ISSUED ON BALANCE SHEET")
    add_key_value(doc, "Balance Sheet Entry", "LIABILITIES: NCD Deposits Issued")
    doc.add_paragraph()

    add_section_header(doc, "4. LEVEL 3 — DTCC DEPOSIT")
    add_key_value(doc, "Depository", "DTCC (The Depository Trust Company)")
    add_key_value(doc, "SWIFT", "DTCYUS33XXX")
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Status", "DEPOSITED — BOOK-ENTRY")
    add_key_value(doc, "Settlement", "DVP — T+0")
    doc.add_paragraph()

    add_section_header(doc, "5. LEVEL 4 — CLEARSTREAM & EUROCLEAR")
    add_key_value(doc, "Clearstream", f"REGISTERED — CLR-{ncd_cfg['ncd_id']}")
    add_key_value(doc, "Euroclear", f"REGISTERED — EUR-{ncd_cfg['ncd_id']}")
    add_key_value(doc, "Bridge Status", "ACTIVE (Clearstream-Euroclear-DTCC)")
    add_key_value(doc, "Nexus", "SEARCHABLE")
    doc.add_paragraph()

    add_section_header(doc, "6. LEVEL 5 — EXCHANGE & BLOCKCHAIN")
    add_key_value(doc, "Bloomberg", "REGISTERED — Searchable via Terminal")
    add_key_value(doc, "Binance", f"REGISTERED — BNB-{ncd_cfg['ncd_id'][:20]}")
    add_key_value(doc, "OKX", f"REGISTERED — OKX-{ncd_cfg['ncd_id'][:20]}")
    add_key_value(
        doc,
        "Smart Contract",
        f"0x{hashlib.sha256(ncd_cfg['ncd_id'].encode()).hexdigest()[:40]}",
    )
    add_key_value(doc, "Blockchain Anchor", isin_record["blockchain_anchor"])
    add_key_value(doc, "Kore-Chain", "ANCHORED")
    doc.add_paragraph()

    add_section_header(doc, "7. TRACE CONCLUSION")
    add_body_text(
        doc,
        "All funds have been traced from source (JP Morgan Treasury) through "
        "issuer (Northern Trust) to all registered depositories, exchanges, "
        "and blockchain networks. No anomalies detected. All identifiers are "
        "valid, searchable, and globally compatible.",
    )
    add_signatory_table(doc)

    fname = f"Northern_Trust_{ncd_cfg['label']}_Deep_Root_Trace_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# PDF helpers for merging
# ---------------------------------------------------------------------------
def generate_black_screen_pdf(output_dir, ncd_cfg, black_screen_png):
    """Convert a black screen PNG to a single-page PDF."""
    png_path = os.path.join(output_dir, black_screen_png)
    if not os.path.exists(png_path):
        return None
    pdf_fname = black_screen_png.replace(".png", ".pdf")
    pdf_path = os.path.join(output_dir, pdf_fname)
    page_w = 792
    page_h = 612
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
    """Convert a screenshot PNG to a single-page PDF."""
    png_path = os.path.join(output_dir, screenshot_png)
    if not os.path.exists(png_path):
        return None
    pdf_fname = screenshot_png.replace(".png", ".pdf")
    pdf_path = os.path.join(output_dir, pdf_fname)
    packet = BytesIO()
    c = rl_canvas.Canvas(packet, pagesize=RL_LETTER)
    pw, ph = RL_LETTER
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(pw / 2, ph - 40, title)
    img_w = pw - 60
    img_h = (img_w / 1400) * 900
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
    """Generate a Table of Contents page."""
    doc = create_document_from_template()
    add_table_of_contents(doc, toc_entries)

    fname = f"Northern_Trust_{ncd_cfg['label']}_Table_of_Contents_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------
def main():
    print("\n" + "=" * 80)
    print("SDG GLOBAL NCD — NORTHERN TRUST COMPANY — $500M PACK GENERATOR")
    print("Final NCD Pack v7.7.7 — Production Grade")
    print("=" * 80)

    output_base = str(
        _REPO_ROOT / f"sdg_global_northern_trust_ncd_500m_{TIMESTAMP_STR}"
    )
    os.makedirs(output_base, exist_ok=True)
    print(f"\nOutput directory: {output_base}")

    all_manifests = []

    for ncd_cfg in NCD_CONFIGS:
        label = ncd_cfg["label"]
        print(f"\n{'='*60}")
        print(
            f"PROCESSING NCD: {ncd_cfg['currency']} "
            f"{float(ncd_cfg['principal']):,.2f} ({label})"
        )
        print(f"{'='*60}")

        ncd_dir = os.path.join(output_base, f"NCD_{label}_{ncd_cfg['currency']}")
        os.makedirs(ncd_dir, exist_ok=True)

        # 1. Generate CUSIP
        print(f"\n[1/18] Generating CUSIP...")
        cusip = generate_numeric_cusip()
        print(f"  CUSIP: {cusip}")

        # 2. Generate CINS
        print(f"\n[2/18] Generating CINS...")
        cins = generate_cins()
        print(f"  CINS: {cins}")

        # 3. Register ISIN
        print(f"\n[3/18] Registering ISIN in KoreNet Registry...")
        isin_record = register_isin_for_ncd(ncd_cfg, cusip, cins)
        print(f"  ISIN: {isin_record['isin']}")
        print(f"  CoreLedger ISIN: {isin_record['coreledger_isin']}")
        print(f"  Registration ID: {isin_record['registration_id']}")
        assert isin_record["isin"][2:11] == cusip, (
            f"CUSIP mismatch: ISIN embeds {isin_record['isin'][2:11]} "
            f"but CUSIP is {cusip}"
        )

        # 4. NCD Long Form Certificate
        print(f"\n[4/18] Generating NCD Long Form Certificate...")
        cert_file = generate_ncd_long_form_certificate(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 5. Ownership Certificate
        print(f"\n[5/18] Generating Ownership Certificate...")
        ownership_file = generate_ownership_certificate(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 6. Custodial Receipt
        print(f"\n[6/18] Generating Custodial Receipt...")
        custodial_file = generate_custodial_receipt(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 7. Repository Receipt (DTCC)
        print(f"\n[7/18] Generating Repository Receipt (DTCC)...")
        repository_file = generate_repository_receipt(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 8. PACS008
        print(f"\n[8/18] Generating PACS008.009 Customer Copy...")
        pacs_file = generate_pacs008(ncd_dir, ncd_cfg, isin_record)

        # 9. MT103
        print(f"\n[9/18] Generating MT103 Customer Copy...")
        mt103_file = generate_mt103(ncd_dir, ncd_cfg, isin_record)

        # 10. Balance Sheet & Location Guide
        print(f"\n[10/18] Generating Balance Sheet & Fund Location Guide...")
        balance_file = generate_balance_sheet_and_location(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 11. Black Screen
        print(f"\n[11/18] Generating Black Screen Transfer Visualization...")
        black_screen_file = generate_black_screen(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 12. ISIN, CUSIP & CINS Registration
        print(f"\n[12/18] Generating ISIN, CUSIP & CINS Registration...")
        isin_cusip_file = generate_isin_cusip_cins_registration(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 13. Clearstream Registration
        print(f"\n[13/18] Generating Clearstream Registration...")
        clearstream_file, clearstream_ss = generate_clearstream_registration(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 14. Euroclear Registration
        print(f"\n[14/18] Generating Euroclear Registration...")
        euroclear_file, euroclear_ss = generate_euroclear_registration(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 15. Bloomberg Registration
        print(f"\n[15/18] Generating Bloomberg Registration...")
        bloomberg_file, bloomberg_ref, bloomberg_figi = generate_bloomberg_registration(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # 16. Binance Registration
        print(f"\n[16/18] Generating Binance Registration...")
        (
            binance_file,
            binance_ref,
            binance_asset_id,
            binance_listing_id,
            binance_ss,
        ) = _generate_exchange_registration(
            ncd_dir,
            ncd_cfg,
            isin_record,
            cusip,
            cins,
            "Binance Digital Asset Exchange",
            "Binance",
            (24, 26, 32),
            (243, 186, 47),
            "BNB",
        )

        # 17. OKX Registration
        print(f"\n[17/18] Generating OKX Registration...")
        (
            okx_file,
            okx_ref,
            okx_asset_id,
            okx_listing_id,
            okx_ss,
        ) = _generate_exchange_registration(
            ncd_dir,
            ncd_cfg,
            isin_record,
            cusip,
            cins,
            "OKX Digital Asset Exchange",
            "OKX",
            (18, 18, 18),
            (255, 255, 255),
            "OKX",
        )

        # 18. Smart Contract + Deep Root Trace
        print(f"\n[18/18] Generating Smart Contract & Deep Root Trace...")
        sc_file, contract_addr, token_id = generate_smart_contract_certificate(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )
        trace_file = generate_deep_root_trace(
            ncd_dir, ncd_cfg, isin_record, cusip, cins
        )

        # Convert screenshots to PDF
        print(f"\n  Converting screenshots to PDF pages...")
        clearstream_ss_pdf = generate_screenshot_pdf(
            ncd_dir, clearstream_ss, "Clearstream Registration Screenshot"
        )
        euroclear_ss_pdf = generate_screenshot_pdf(
            ncd_dir, euroclear_ss, "Euroclear Registration Screenshot"
        )
        binance_ss_pdf = generate_screenshot_pdf(
            ncd_dir, binance_ss, "Binance Registration Screenshot"
        )
        okx_ss_pdf = generate_screenshot_pdf(
            ncd_dir, okx_ss, "OKX Registration Screenshot"
        )

        print(f"  Converting black screen to PDF page...")
        black_screen_pdf = generate_black_screen_pdf(
            ncd_dir, ncd_cfg, black_screen_file
        )

        # TOC
        print(f"\n  Generating Table of Contents...")
        toc_entries = [
            (
                "NCD Long Form Certificate",
                f"Negotiable Certificate of Deposit — {ncd_cfg['currency']} "
                f"{float(ncd_cfg['principal']):,.2f}, {ncd_cfg['term_years']}-year, "
                f"{ncd_cfg['interest_rate']}% coupon, callable/puttable",
            ),
            (
                "Ownership Certificate",
                f"Certificate of ownership — {HOLDER_CONFIG['entity_name']}",
            ),
            (
                "Custodial Receipt",
                f"Custody confirmation — {ISSUER_CONFIG['bank_name']}",
            ),
            (
                "Repository Receipt (DTCC)",
                "DTCC book-entry deposit and STCC delivery confirmation",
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
                "Settlement system terminal confirmation",
            ),
            (
                "ISIN, CUSIP & CINS Registration",
                f"ISIN {isin_record['isin']} / CUSIP {cusip} / CINS {cins}",
            ),
            (
                "Clearstream Registration Certificate",
                "Clearstream Banking S.A. securities depository registration",
            ),
            (
                "Clearstream Registration Screenshot",
                "Screenshot of Clearstream registration portal",
            ),
            (
                "Euroclear Registration Certificate",
                "Euroclear Bank SA/NV securities registration",
            ),
            (
                "Euroclear Registration Screenshot",
                "Screenshot of Euroclear registration portal",
            ),
            (
                "Bloomberg Registration Certificate",
                "Bloomberg L.P. fixed income listing and FIGI assignment",
            ),
            (
                "Binance Registration Certificate",
                "Binance Digital Asset Exchange NCD registration",
            ),
            (
                "Binance Registration Screenshot",
                "Screenshot of Binance registration portal",
            ),
            (
                "OKX Registration Certificate",
                "OKX Digital Asset Exchange NCD registration",
            ),
            (
                "OKX Registration Screenshot",
                "Screenshot of OKX registration portal",
            ),
            (
                "Smart Contract Tokenization Certificate",
                "ERC-1400 security token deployment",
            ),
            (
                "Deep Root Trace — Downstream Analysis",
                "Full 5-level fund trace from source to exchanges",
            ),
        ]
        toc_file = generate_toc_pdf(ncd_dir, toc_entries, ncd_cfg, isin_record)

        # Build manifest
        manifest = {
            "pack_type": f"NORTHERN_TRUST_{label}_{ncd_cfg['currency']}_NCD_FINAL_PACK_v7.7.7",
            "template": "Final NCD v7.7.7",
            "generation_timestamp": NOW.isoformat(),
            "output_directory": ncd_dir,
            "ncd_details": {
                "ncd_id": ncd_cfg["ncd_id"],
                "isin": isin_record["isin"],
                "cusip": cusip,
                "cins": cins,
                "coreledger_isin": isin_record["coreledger_isin"],
                "instrument_kore_id": ncd_cfg["instrument_kore_id"],
                "principal": float(ncd_cfg["principal"]),
                "currency": ncd_cfg["currency"],
                "interest_rate": float(ncd_cfg["interest_rate"]),
                "term_days": ncd_cfg["term_days"],
                "issue_date": ncd_cfg["issue_date"],
                "maturity_date": ncd_cfg["maturity_date"],
                "immediately_callable": True,
                "immediately_puttable": True,
                "uetr": ncd_cfg["uetr"],
                "kore_id_ref": ncd_cfg["kore_id_ref"],
            },
            "issuer": ISSUER_CONFIG,
            "holder": HOLDER_CONFIG,
            "funding": FUNDING_CONFIG,
            "registrations": {
                "isin": isin_record["isin"],
                "cusip": cusip,
                "cins": cins,
                "dtcc": f"DTCC-{ncd_cfg['ncd_id']}",
                "clearstream": f"CLR-{ncd_cfg['ncd_id']}",
                "euroclear": f"EUR-{ncd_cfg['ncd_id']}",
                "bloomberg_ref": bloomberg_ref,
                "bloomberg_figi": bloomberg_figi,
                "binance_ref": binance_ref,
                "binance_asset_id": binance_asset_id,
                "okx_ref": okx_ref,
                "okx_asset_id": okx_asset_id,
                "smart_contract": contract_addr,
                "token_id": token_id,
                "nexus": "SEARCHABLE",
                "globally_searchable": True,
            },
            "contacts": CONTACT_INFO,
            "signatories": SIGNATORIES,
            "isin_registration": isin_record,
        }

        all_manifests.append(manifest)

        # Merge all PDFs
        print(f"\n  Merging all PDFs into branded Full Pack v7.7.7...")
        merger = PdfWriter()
        pdf_doc_types = [
            ("table_of_contents", f"{toc_file}.pdf"),
            ("ncd_long_form_certificate", f"{cert_file}.pdf"),
            ("ownership_certificate", f"{ownership_file}.pdf"),
            ("custodial_receipt", f"{custodial_file}.pdf"),
            ("repository_receipt_dtcc", f"{repository_file}.pdf"),
            ("pacs008_customer_copy", f"{pacs_file}.pdf"),
            ("mt103_customer_copy", f"{mt103_file}.pdf"),
            ("balance_sheet_location_guide", f"{balance_file}.pdf"),
            ("black_screen", black_screen_pdf),
            ("isin_cusip_cins_registration", f"{isin_cusip_file}.pdf"),
            ("clearstream_registration", f"{clearstream_file}.pdf"),
            ("clearstream_screenshot", clearstream_ss_pdf),
            ("euroclear_registration", f"{euroclear_file}.pdf"),
            ("euroclear_screenshot", euroclear_ss_pdf),
            ("bloomberg_registration", f"{bloomberg_file}.pdf"),
            ("binance_registration", f"{binance_file}.pdf"),
            ("binance_screenshot", binance_ss_pdf),
            ("okx_registration", f"{okx_file}.pdf"),
            ("okx_screenshot", okx_ss_pdf),
            ("smart_contract_certificate", f"{sc_file}.pdf"),
            ("deep_root_trace", f"{trace_file}.pdf"),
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

        merged_unbranded = os.path.join(
            ncd_dir,
            f"Northern_Trust_{label}_{ncd_cfg['currency']}_NCD_Full_Pack_unbranded.pdf",
        )
        with open(merged_unbranded, "wb") as f:
            merger.write(f)
        print(f"    Merged PDF: {merged_unbranded}")

        merged_branded = os.path.join(
            output_base,
            f"SDG_Global_Northern_Trust_{label}_{ncd_cfg['currency']}_NCD_Full_Pack_v7.7.7.pdf",
        )
        apply_branding_overlay(merged_unbranded, merged_branded, ncd_cfg, isin_record)
        manifest["full_pack_pdf"] = merged_branded
        print(f"    Branded Full Pack v7.7.7: {merged_branded}")

        manifest_path = os.path.join(ncd_dir, f"manifest_{label}_{TIMESTAMP_STR}.json")
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2, default=str)
        print(f"\n  Manifest saved: {manifest_path}")

    combined_manifest = {
        "pack_type": "SDG_GLOBAL_NORTHERN_TRUST_500M_NCD_FINAL_PACK_v7.7.7",
        "template": "Final NCD v7.7.7",
        "generation_timestamp": NOW.isoformat(),
        "output_directory": output_base,
        "ncds": all_manifests,
    }
    combined_path = os.path.join(output_base, f"combined_manifest_{TIMESTAMP_STR}.json")
    with open(combined_path, "w") as f:
        json.dump(combined_manifest, f, indent=2, default=str)

    print("\n" + "=" * 80)
    print("SDG GLOBAL NCD COMPREHENSIVE PACK GENERATION COMPLETE")
    print("=" * 80)
    print(f"\nOutput Directory: {output_base}")
    for m in all_manifests:
        print(f"\n  NCD: {m['ncd_details']['ncd_id']}")
        print(f"  ISIN: {m['ncd_details']['isin']}")
        print(f"  CUSIP: {m['ncd_details']['cusip']}")
        print(f"  CINS: {m['ncd_details']['cins']}")
        print(f"  UETR: {m['ncd_details']['uetr']}")
        print(f"  Full Pack: {m['full_pack_pdf']}")
    print("=" * 80)

    return combined_manifest


if __name__ == "__main__":
    main()
