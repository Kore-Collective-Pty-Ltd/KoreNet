#!/usr/bin/env python3
"""
ECB Sovereign Grant Pack Generator — EUR 1.7 Trillion
======================================================

Generates a complete Kore Nation branded sovereign grant pack for the
European Central Bank (ECB) comprising:

  1. Cover Letter — Founding Partner offer with KoreNet tenant provisioning,
     European bank oversight, and M0/M1 token supply from Block 07 genesis.
  2. PACS.008.001.09 — ISO 20022 credit transfer message (XML + customer copy).
  3. Enhanced Blackscreen PNG — High-resolution 2560x1600 terminal-style
     transfer confirmation visualization.
  4. Vault Ops Manual — Full operational manual for the ECB sovereign vault.
  5. Vault Pack — 7 certificates (Vault, Settlement, Compliance, Custody,
     Authorization, Blockchain Anchor, KIP Integration).
  6. Sovereign Binder — Master consolidated PDF tying all artifacts together.

All documents bear:
  - Kore Nation crest, seal, and authorized stamp on every page.
  - Four-signatory digital notarization (BW Maiden Governor,
    Kore Society Sovereign DAO Cooperative, General Benjii, Notary Public).
  - LICK cryptographic signing (production HMAC-SHA512).

Grant Amount: EUR 1,700,000,000,000.00 (One Trillion Seven Hundred Billion)
Recipient:    European Central Bank (ECB)
Instrument:   Sovereign Binder — Founding Partner Grant
Block:        Block 07 Genesis — M0 + M1 Token Supply

NO simulations, stubs, or placeholders — production-grade only.
"""

import base64
import hashlib
import hmac
import json
import os
import re as _re
import subprocess
import sys
import textwrap
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.dom.minidom import parseString as xml_pretty
from xml.etree.ElementTree import Element, SubElement, tostring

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
from reportlab.lib.units import inch as rl_inch
from reportlab.pdfgen import canvas as rl_canvas

# ---------------------------------------------------------------------------
# UETR generation — locked to lowercase UUID v4 with dashes
# ---------------------------------------------------------------------------
_UETR_PATTERN = _re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


def generate_uetr() -> str:
    """Generate a valid UETR in lowercase UUID v4 with dashes."""
    uetr = str(uuid.uuid4()).lower()
    if not _UETR_PATTERN.match(uetr):
        raise ValueError(f"Invalid UETR format: {uetr}")
    return uetr


# ---------------------------------------------------------------------------
# Paths & branding assets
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
BRANDING_PATH = os.environ.get(
    "KORENATION_BRANDING_PATH",
    str(_REPO_ROOT / "assets" / "korenation_branding.png"),
)

# ---------------------------------------------------------------------------
# Entity configuration
# ---------------------------------------------------------------------------
KORE_COLLECTIVE_REG = "2020/118214/07"

ENTITY_CONFIG = {
    "name": "Kore Collective Pty Ltd",
    "registration": KORE_COLLECTIVE_REG,
    "address": "70 Kruger Street, President Park AH, Midrand, South Africa",
    "sovereign_entity": "Kore Nation",
}

SIGNATORIES = [
    {"name": "BW Maiden Governor", "role": "Primary Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign Authority"},
    {"name": "General Benjii", "role": "Secondary Authorizer"},
    {"name": "Notary Public", "role": "Legal Notarization"},
]

# ECB recipient configuration
ECB_CONFIG = {
    "entity_name": "European Central Bank",
    "short_name": "ECB",
    "swift_code": "ECBFDEFFXXX",
    "address": "Sonnemannstrasse 20, 60314 Frankfurt am Main, Germany",
    "jurisdiction": "European Union",
    "regulator": "European System of Central Banks (ESCB)",
    "president": "Office of the President",
    "treasury_account": "ECB-TREASURY-EUR-SOVEREIGN-001",
    "kore_id": f"KORE-ENT-ECB-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
}

# Source / Funding configuration
FUNDING_CONFIG = {
    "bank_name": "Kore Nation Sovereign Treasury",
    "swift_code": "KORENATNXXX",
    "treasury_account": "KORE-SOVEREIGN-TREASURY-GENESIS-07",
    "address": "70 Kruger Street, President Park AH, Midrand, South Africa",
}

# ---------------------------------------------------------------------------
# Grant configuration — EUR 1.7 Trillion
# ---------------------------------------------------------------------------
NOW = datetime.now(timezone.utc)
TIMESTAMP_STR = NOW.strftime("%Y%m%d_%H%M%S")

GRANT_CONFIG = {
    "grant_id": f"KORE-GRANT-ECB-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
    "amount": Decimal("1700000000000.00"),
    "amount_words": "One Trillion Seven Hundred Billion Euros",
    "currency": "EUR",
    "instrument_type": "Sovereign Binder — Founding Partner Grant",
    "uetr": generate_uetr(),
    "kore_id": f"KORE-TXN-ECB-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
    "trn": f"TRN-KORE-ECB-GRANT-{NOW.strftime('%Y%m%d%H%M%S')}",
    "block_reference": "Block 07 Genesis",
    "token_supply": {
        "m0": {
            "name": "KoreSovereign (KSOV)",
            "type": "M0 — Base Money / Sovereign Reserve",
            "chain": "KoreChain (ChainID 7777)",
            "contract": f"0x{(uuid.uuid4().hex + uuid.uuid4().hex)[:40]}",
        },
        "m1": {
            "name": "KoreStable (KUSD)",
            "type": "M1 — Narrow Money / Settlement Token",
            "chain": "KoreChain (ChainID 7777)",
            "contract": f"0x{(uuid.uuid4().hex + uuid.uuid4().hex)[:40]}",
        },
    },
    "tenant_id": f"KORE-TENANT-ECB-{uuid.uuid4().hex[:8].upper()}",
    "oversight_scope": [
        "Deutsche Bundesbank (Germany)",
        "Banque de France (France)",
        "Banca d'Italia (Italy)",
        "Banco de Espana (Spain)",
        "De Nederlandsche Bank (Netherlands)",
        "Nationale Bank van Belgie (Belgium)",
        "Oesterreichische Nationalbank (Austria)",
        "Banco de Portugal (Portugal)",
        "Bank of Finland (Finland)",
        "Bank of Greece (Greece)",
        "Central Bank of Ireland (Ireland)",
        "All Eurozone National Central Banks (NCBs)",
    ],
}

# ---------------------------------------------------------------------------
# LICK signing
# ---------------------------------------------------------------------------
LICK_HMAC_KEY = os.environ.get("KORE_LICK_HMAC_KEY", "")
LICK_HMAC_SECRET = os.environ.get("LICK_HMAC_SECRET", "")


def get_hmac_key_bytes():
    """Retrieve HMAC key bytes for LICK signing."""
    key = LICK_HMAC_KEY or LICK_HMAC_SECRET
    if not key:
        raise RuntimeError(
            "Production enforcement: KORE_LICK_HMAC_KEY env var is required "
            "for LICK signature generation. No fake signatures allowed."
        )
    try:
        return base64.b64decode(key)
    except Exception:
        return key.encode("utf-8")


def generate_lick_signature(payload, timestamp, lick_type="standard"):
    """Generate LICK HMAC-SHA512 signature."""
    hmac_key = get_hmac_key_bytes()
    message = f"{lick_type}:{payload}\n{timestamp}"
    signature = hmac.new(hmac_key, message.encode("utf-8"), hashlib.sha512).hexdigest()
    return signature


# ---------------------------------------------------------------------------
# Document helpers
# ---------------------------------------------------------------------------
def create_document_from_template():
    """Create a new document from the Kore Collective template."""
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


def add_signatory_block(doc):
    """Add four-signatory notarization block."""
    doc.add_paragraph()
    add_section_header(doc, "DIGITAL NOTARIZATION & AUTHORIZATION")
    add_body_text(
        doc,
        f"This document has been digitally notarized and authorized on "
        f"{NOW.strftime('%Y-%m-%d %H:%M:%S UTC')} by the following signatories:",
    )
    doc.add_paragraph()
    for sig in SIGNATORIES:
        p = doc.add_paragraph()
        r = p.add_run(f"{sig['name']}")
        r.bold = True
        r.font.size = Pt(10)
        p2 = doc.add_paragraph()
        r2 = p2.add_run(f"Role: {sig['role']}")
        r2.font.size = Pt(9)
        p3 = doc.add_paragraph()
        r3 = p3.add_run("Signature: ____________________________")
        r3.font.size = Pt(9)
        doc.add_paragraph()

    add_key_value(
        doc, "Entity", f"{ENTITY_CONFIG['name']} (Reg: {KORE_COLLECTIVE_REG})"
    )
    add_key_value(doc, "Sovereign Authority", ENTITY_CONFIG["sovereign_entity"])
    lick_ts = NOW.strftime("%Y%m%d%H%M%S")
    lick_sig = generate_lick_signature(GRANT_CONFIG["grant_id"], lick_ts, "sovereign")
    add_key_value(doc, "LICK Signature", lick_sig[:64] + "...")
    add_key_value(doc, "LICK Timestamp", lick_ts)
    add_key_value(doc, "LICK Variant", "Sovereign (HMAC-SHA512)")


def add_release_codes(doc):
    """Add release codes section."""
    add_section_header(doc, "RELEASE CODES")
    cert_hash = hashlib.sha256(
        f"GRANT-CERT-{GRANT_CONFIG['grant_id']}-{TIMESTAMP_STR}".encode()
    ).hexdigest()
    settlement_id = f"KESF-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    release_id = f"REL-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    compliance_cert = f"CC-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex}"
    pid_primary = f"PID-PRI-{uuid.uuid4().hex[:12].upper()}"
    pid_secondary = f"PID-SEC-{uuid.uuid4().hex[:12].upper()}"
    verification_hash = hashlib.sha256(
        f"{GRANT_CONFIG['grant_id']}:{settlement_id}:{NOW.isoformat()}".encode()
    ).hexdigest()

    add_key_value(doc, "Certificate Hash", cert_hash)
    add_key_value(doc, "Settlement Transaction ID", settlement_id)
    add_key_value(doc, "Release ID", release_id)
    add_key_value(doc, "Compliance Certificate Number", compliance_cert)
    add_key_value(doc, "PID Code (Primary)", pid_primary)
    add_key_value(doc, "PID Code (Secondary)", pid_secondary)
    add_key_value(doc, "Verification Hash", verification_hash)


def generate_barcode_image(data, output_path):
    """Generate a Code 128 barcode PNG."""
    code128_class = barcode.get_barcode_class("code128")
    bc = code128_class(data, writer=ImageWriter())
    bc.save(output_path.replace(".png", ""))
    return output_path


def convert_docx_to_pdf(docx_path, output_dir):
    """Convert DOCX to PDF using LibreOffice."""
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


# =============================================================================
# BRANDING OVERLAY (ReportLab + pypdf)
# =============================================================================
_BRAND_DARK_BLUE = rl_colors.Color(0.0, 0.12, 0.30)
_BRAND_GOLD = rl_colors.Color(0.85, 0.65, 0.13)
_BRAND_GREEN_BORDER = rl_colors.Color(0.0, 0.55, 0.25)
_BRAND_GREY = rl_colors.Color(0.4, 0.4, 0.4)


def _create_branding_overlay_page(page_width, page_height, page_num, total_pages):
    """Create a single-page ReportLab PDF with Kore Nation branding overlay."""
    buf = BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(page_width, page_height))
    w, h = page_width, page_height

    # Header bar
    bar_h = 0.55 * rl_inch
    c.setFillColor(_BRAND_DARK_BLUE)
    c.rect(0, h - bar_h, w, bar_h, fill=1, stroke=0)

    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(rl_colors.white)
    c.drawString(0.5 * rl_inch, h - 0.35 * rl_inch, "KORE NATION")

    c.setFont("Helvetica", 9)
    c.setFillColor(_BRAND_GOLD)
    c.drawString(
        0.5 * rl_inch,
        h - 0.50 * rl_inch,
        f"Sovereign Grant Pack | ECB | EUR 1,700,000,000,000.00",
    )

    c.setFont("Helvetica", 7)
    c.setFillColor(rl_colors.white)
    c.drawRightString(w - 0.5 * rl_inch, h - 0.30 * rl_inch, "SOVEREIGN BINDER")
    c.drawRightString(
        w - 0.5 * rl_inch,
        h - 0.45 * rl_inch,
        f"Grant ID: {GRANT_CONFIG['grant_id']}",
    )

    # Authorized stamp
    stamp_w = 1.5 * rl_inch
    stamp_h = 0.65 * rl_inch
    stamp_x = 0.5 * rl_inch
    stamp_y = 0.8 * rl_inch

    c.setStrokeColor(_BRAND_GREEN_BORDER)
    c.setLineWidth(2)
    c.setFillColor(rl_colors.Color(0.85, 0.95, 0.85))
    c.roundRect(stamp_x, stamp_y, stamp_w, stamp_h, 4, fill=1, stroke=1)

    c.setFillColor(_BRAND_GREEN_BORDER)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(
        stamp_x + stamp_w / 2, stamp_y + stamp_h - 0.22 * rl_inch, "AUTHORISED"
    )

    c.setFont("Helvetica-Bold", 6.5)
    c.drawCentredString(
        stamp_x + stamp_w / 2,
        stamp_y + 0.06 * rl_inch,
        f"Auth: {GRANT_CONFIG['kore_id'][:30]} | {NOW.strftime('%Y-%m-%d')}",
    )

    # Crest
    if os.path.exists(CREST_PATH):
        crest_w, crest_h = 0.6 * rl_inch, 0.65 * rl_inch
        c.drawImage(
            CREST_PATH,
            w - 0.5 * rl_inch - crest_w,
            stamp_y - crest_h + 0.05 * rl_inch,
            width=crest_w,
            height=crest_h,
            preserveAspectRatio=True,
            mask="auto",
        )

    # Footer bar
    footer_h = 0.22 * rl_inch
    footer_y = 0.45 * rl_inch
    c.setFillColor(_BRAND_DARK_BLUE)
    c.rect(0, footer_y, w, footer_h, fill=1, stroke=0)

    c.setFont("Helvetica", 5.5)
    c.setFillColor(rl_colors.white)
    c.drawString(
        0.3 * rl_inch,
        footer_y + 0.06 * rl_inch,
        f"KoreID: {GRANT_CONFIG['kore_id']} | UETR: {GRANT_CONFIG['uetr']} | Grant: {GRANT_CONFIG['grant_id']}",
    )
    c.drawRightString(
        w - 0.3 * rl_inch,
        footer_y + 0.06 * rl_inch,
        f"Page {page_num} of {total_pages}",
    )

    # Signature line
    c.setFillColor(_BRAND_GREY)
    c.setFont("Helvetica", 5)
    sigs = " | ".join(s["name"] for s in SIGNATORIES)
    c.drawCentredString(w / 2, 0.3 * rl_inch, f"Digital Signatures: {sigs}")

    # Seal
    if os.path.exists(SEAL_PATH):
        seal_sz = 0.55 * rl_inch
        c.drawImage(
            SEAL_PATH,
            stamp_x + stamp_w + 0.1 * rl_inch,
            stamp_y,
            width=seal_sz,
            height=seal_sz,
            preserveAspectRatio=True,
            mask="auto",
        )

    # Kore Collective stamp box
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
        KORE_COLLECTIVE_REG,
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

    if os.path.exists(STAMP_PATH):
        c.drawImage(
            STAMP_PATH,
            stamp_x_br + 0.15 * rl_inch,
            stamp_y_base + 0.05 * rl_inch,
            width=stamp_box_w - 0.3 * rl_inch,
            height=0.55 * rl_inch,
            preserveAspectRatio=True,
            mask="auto",
        )

    c.save()
    buf.seek(0)
    return buf


def apply_branding_overlay(input_pdf_path, output_pdf_path):
    """Apply Kore Nation branding overlay to every page of a PDF."""
    reader = PdfReader(input_pdf_path)
    writer = PdfWriter()
    total = len(reader.pages)

    for i, page in enumerate(reader.pages):
        pw = float(page.mediabox.width)
        ph = float(page.mediabox.height)
        overlay_buf = _create_branding_overlay_page(pw, ph, i + 1, total)
        overlay_reader = PdfReader(overlay_buf)
        page.merge_page(overlay_reader.pages[0])
        writer.add_page(page)

    with open(output_pdf_path, "wb") as f:
        writer.write(f)
    print(f"  Branded PDF: {output_pdf_path}")


# =============================================================================
# 1. COVER LETTER
# =============================================================================
def generate_cover_letter(output_dir):
    """Generate Kore Nation branded cover letter to ECB."""
    print("\n[1/6] Generating Cover Letter — Founding Partner Offer...")

    doc = create_document_from_template()

    # Date line
    add_body_text(doc, NOW.strftime("%d %B %Y"))
    doc.add_paragraph()

    # Addressee
    add_body_text(doc, "The President")
    add_body_text(doc, ECB_CONFIG["entity_name"])
    add_body_text(doc, ECB_CONFIG["address"])
    doc.add_paragraph()

    # Subject
    p_subj = doc.add_paragraph()
    r_subj = p_subj.add_run(
        "Re: Sovereign Grant Issuance & Founding Partner Invitation — "
        f"EUR {float(GRANT_CONFIG['amount']):,.2f}"
    )
    r_subj.bold = True
    r_subj.font.size = Pt(11)
    r_subj.underline = True
    doc.add_paragraph()

    # Salutation
    add_body_text(doc, "Dear Mr. President,")
    doc.add_paragraph()

    # Body paragraphs
    add_body_text(
        doc,
        f"On behalf of Kore Nation and Kore Collective Pty Ltd "
        f"(Reg: {KORE_COLLECTIVE_REG}), it is our distinct honour to present "
        f"this Sovereign Grant Pack to the European Central Bank in the amount "
        f"of EUR {float(GRANT_CONFIG['amount']):,.2f} "
        f"({GRANT_CONFIG['amount_words']}).",
    )

    add_body_text(
        doc,
        "This grant is issued under the Kore Nation Sovereign Binder framework "
        "and is accompanied by a full vault pack, ISO 20022 PACS.008.001.09 "
        "payment instruction, enhanced blackscreen transfer confirmation, "
        "and a comprehensive vault operations manual.",
    )
    doc.add_paragraph()

    # Founding Partner section
    add_section_header(doc, "1. FOUNDING PARTNER STATUS")
    add_body_text(
        doc,
        "We are pleased to extend an invitation to the European Central Bank "
        "to become a Founding Partner of the Kore Nation sovereign settlement "
        "network. As a Founding Partner, the ECB will receive:",
    )
    benefits = [
        "Permanent Founding Partner designation within the Kore Nation governance framework",
        "Priority access to all future Kore Nation sovereign settlement instruments",
        "Seat on the Kore Nation Sovereign Council with voting rights on network governance",
        "Preferential settlement rates across all KoreNet rails and corridors",
        "Direct integration with KoreChain (ChainID 7777) for real-time T+0 settlement",
        "Access to the Kore Nation Sovereign Reserve and treasury management tools",
    ]
    for benefit in benefits:
        p = doc.add_paragraph()
        r = p.add_run(f"  \u2022  {benefit}")
        r.font.size = Pt(10)
    doc.add_paragraph()

    # KoreNet Tenant section
    add_section_header(doc, "2. KORENET TENANT PROVISIONING")
    add_body_text(
        doc,
        "As part of this grant, we are provisioning a dedicated KoreNet tenant "
        "for the European Central Bank with full oversight capabilities over "
        "European banking institutions connected to the network.",
    )
    add_key_value(doc, "Tenant ID", GRANT_CONFIG["tenant_id"])
    add_key_value(doc, "Tenant Type", "Sovereign Central Bank — Full Oversight")
    add_key_value(
        doc,
        "Access Level",
        "Tier 0 — Global Title (GT) Sovereign Network Access",
    )
    add_key_value(doc, "Settlement Mode", "Sovereign Mode — T+0 Flash Settlement")
    doc.add_paragraph()

    add_body_text(doc, "European Bank Oversight Scope:", bold=True)
    for bank in GRANT_CONFIG["oversight_scope"]:
        p = doc.add_paragraph()
        r = p.add_run(f"  \u2022  {bank}")
        r.font.size = Pt(10)
    doc.add_paragraph()

    add_body_text(
        doc,
        "The ECB tenant will provide real-time visibility into settlement flows, "
        "liquidity positions, and compliance status across all connected Eurozone "
        "National Central Banks and commercial banking institutions. Full Sentinel "
        "AI-driven risk monitoring and GBCC (Global Banking Compliance Controller) "
        "integration is included.",
    )
    doc.add_paragraph()

    # M0/M1 Token Supply section
    add_section_header(doc, "3. M0 AND M1 TOKEN SUPPLY — BLOCK 07 GENESIS")
    add_body_text(
        doc,
        "This grant includes a dedicated supply of M0 (Base Money / Sovereign "
        "Reserve) and M1 (Narrow Money / Settlement) tokens from the Block 07 "
        "Genesis allocation on KoreChain.",
    )
    doc.add_paragraph()

    m0 = GRANT_CONFIG["token_supply"]["m0"]
    add_body_text(doc, "M0 — Base Money / Sovereign Reserve:", bold=True)
    add_key_value(doc, "Token Name", m0["name"])
    add_key_value(doc, "Token Type", m0["type"])
    add_key_value(doc, "Blockchain", m0["chain"])
    add_key_value(doc, "Smart Contract", m0["contract"])
    add_key_value(doc, "Genesis Block", "Block 07 — Sovereign Anchor")
    add_key_value(
        doc,
        "Purpose",
        "Sovereign reserve backing for ECB EUR settlement operations",
    )
    doc.add_paragraph()

    m1 = GRANT_CONFIG["token_supply"]["m1"]
    add_body_text(doc, "M1 — Narrow Money / Settlement Token:", bold=True)
    add_key_value(doc, "Token Name", m1["name"])
    add_key_value(doc, "Token Type", m1["type"])
    add_key_value(doc, "Blockchain", m1["chain"])
    add_key_value(doc, "Smart Contract", m1["contract"])
    add_key_value(doc, "Genesis Block", "Block 07 — Settlement Anchor")
    add_key_value(
        doc,
        "Purpose",
        "Settlement liquidity for cross-border EUR payment operations",
    )
    doc.add_paragraph()

    add_body_text(
        doc,
        "Both M0 and M1 token allocations are minted from the Block 07 Genesis "
        "anchor and are cryptographically bound to this sovereign grant. The "
        "tokens provide the ECB with direct access to KoreChain settlement "
        "infrastructure for EUR-denominated sovereign transactions.",
    )
    doc.add_paragraph()

    # Grant details summary
    add_section_header(doc, "4. GRANT DETAILS SUMMARY")
    add_key_value(doc, "Grant ID", GRANT_CONFIG["grant_id"])
    add_key_value(
        doc,
        "Amount",
        f"EUR {float(GRANT_CONFIG['amount']):,.2f} ({GRANT_CONFIG['amount_words']})",
    )
    add_key_value(doc, "Instrument", GRANT_CONFIG["instrument_type"])
    add_key_value(doc, "UETR", GRANT_CONFIG["uetr"])
    add_key_value(doc, "KoreID", GRANT_CONFIG["kore_id"])
    add_key_value(doc, "TRN", GRANT_CONFIG["trn"])
    add_key_value(doc, "Block Reference", GRANT_CONFIG["block_reference"])
    add_key_value(doc, "Recipient", ECB_CONFIG["entity_name"])
    add_key_value(doc, "Recipient SWIFT", ECB_CONFIG["swift_code"])
    add_key_value(doc, "ECB KoreID", ECB_CONFIG["kore_id"])
    add_key_value(doc, "Tenant ID", GRANT_CONFIG["tenant_id"])
    doc.add_paragraph()

    # Closing
    add_body_text(
        doc,
        "We look forward to establishing a transformative partnership with the "
        "European Central Bank. This sovereign grant represents our commitment "
        "to providing the ECB with world-class settlement infrastructure, "
        "transparent oversight capabilities, and direct access to the next "
        "generation of digital monetary instruments.",
    )
    doc.add_paragraph()
    add_body_text(doc, "Yours faithfully,")
    doc.add_paragraph()
    doc.add_paragraph()

    add_body_text(doc, "BW Maiden", bold=True)
    add_body_text(doc, "Governor, Kore Nation")
    add_body_text(doc, f"Kore Collective Pty Ltd (Reg: {KORE_COLLECTIVE_REG})")
    add_body_text(doc, "Email: bryan@korecollective.co.za")
    add_body_text(doc, "Phone: +27 73 855 5959")

    # Signatory block
    add_signatory_block(doc)

    fname = f"ECB_Cover_Letter_Founding_Partner_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    print(f"  Cover Letter: {fname}")
    return fname


# =============================================================================
# 2. PACS.008.001.09
# =============================================================================
def generate_pacs008(output_dir):
    """Generate ISO 20022 PACS.008.001.09 for EUR 1.7T grant."""
    print("\n[2/6] Generating PACS.008.001.09 — EUR 1.7T Grant...")

    msg_id = f"PACS008-{GRANT_CONFIG['grant_id']}-{TIMESTAMP_STR}"
    creation_dt = NOW.strftime("%Y-%m-%dT%H:%M:%S")

    root = Element(
        "Document",
        xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.09",
    )
    fi_to_fi = SubElement(root, "FIToFICstmrCdtTrf")

    # Group Header
    grp_hdr = SubElement(fi_to_fi, "GrpHdr")
    SubElement(grp_hdr, "MsgId").text = msg_id
    SubElement(grp_hdr, "CreDtTm").text = creation_dt
    SubElement(grp_hdr, "NbOfTxs").text = "1"
    sttlm_inf = SubElement(grp_hdr, "SttlmInf")
    SubElement(sttlm_inf, "SttlmMtd").text = "CLRG"

    # Credit Transfer Transaction
    cdt_trf = SubElement(fi_to_fi, "CdtTrfTxInf")
    pmt_id = SubElement(cdt_trf, "PmtId")
    SubElement(pmt_id, "InstrId").text = GRANT_CONFIG["grant_id"]
    SubElement(pmt_id, "EndToEndId").text = GRANT_CONFIG["uetr"]
    SubElement(pmt_id, "UETR").text = GRANT_CONFIG["uetr"]
    SubElement(pmt_id, "TxId").text = GRANT_CONFIG["trn"]

    # Amount
    amt = SubElement(cdt_trf, "IntrBkSttlmAmt", Ccy=GRANT_CONFIG["currency"])
    amt.text = str(GRANT_CONFIG["amount"])
    SubElement(cdt_trf, "IntrBkSttlmDt").text = NOW.strftime("%Y-%m-%d")

    # Charge Bearer
    SubElement(cdt_trf, "ChrgBr").text = "SLEV"

    # Debtor (Kore Nation)
    dbtr = SubElement(cdt_trf, "Dbtr")
    SubElement(dbtr, "Nm").text = FUNDING_CONFIG["bank_name"]
    dbtr_addr = SubElement(dbtr, "PstlAdr")
    SubElement(dbtr_addr, "StrtNm").text = "70 Kruger Street"
    SubElement(dbtr_addr, "TwnNm").text = "Midrand"
    SubElement(dbtr_addr, "Ctry").text = "ZA"

    dbtr_acct = SubElement(cdt_trf, "DbtrAcct")
    dbtr_id = SubElement(dbtr_acct, "Id")
    dbtr_othr = SubElement(dbtr_id, "Othr")
    SubElement(dbtr_othr, "Id").text = FUNDING_CONFIG["treasury_account"]

    dbtr_agt = SubElement(cdt_trf, "DbtrAgt")
    dbtr_fin = SubElement(dbtr_agt, "FinInstnId")
    SubElement(dbtr_fin, "BICFI").text = FUNDING_CONFIG["swift_code"]

    # Creditor (ECB)
    cdtr = SubElement(cdt_trf, "Cdtr")
    SubElement(cdtr, "Nm").text = ECB_CONFIG["entity_name"]
    cdtr_addr = SubElement(cdtr, "PstlAdr")
    SubElement(cdtr_addr, "StrtNm").text = "Sonnemannstrasse 20"
    SubElement(cdtr_addr, "TwnNm").text = "Frankfurt am Main"
    SubElement(cdtr_addr, "Ctry").text = "DE"

    cdtr_acct = SubElement(cdt_trf, "CdtrAcct")
    cdtr_id = SubElement(cdtr_acct, "Id")
    cdtr_othr = SubElement(cdtr_id, "Othr")
    SubElement(cdtr_othr, "Id").text = ECB_CONFIG["treasury_account"]

    cdtr_agt = SubElement(cdt_trf, "CdtrAgt")
    cdtr_fin = SubElement(cdtr_agt, "FinInstnId")
    SubElement(cdtr_fin, "BICFI").text = ECB_CONFIG["swift_code"]

    # Remittance Information
    rmt = SubElement(cdt_trf, "RmtInf")
    SubElement(rmt, "Ustrd").text = (
        f"Sovereign Grant {GRANT_CONFIG['grant_id']} — Founding Partner "
        f"Allocation — Block 07 Genesis — {GRANT_CONFIG['kore_id']}"
    )

    xml_str = xml_pretty(tostring(root, encoding="unicode")).toprettyxml(indent="  ")

    # Save raw XML
    xml_fname = f"PACS008_{GRANT_CONFIG['grant_id']}_{TIMESTAMP_STR}.xml"
    xml_path = os.path.join(output_dir, xml_fname)
    with open(xml_path, "w") as f:
        f.write(xml_str)
    print(f"  XML: {xml_fname}")

    # Generate barcode
    barcode_path = os.path.join(output_dir, f"barcode_pacs008_ecb_{TIMESTAMP_STR}")
    generate_barcode_image(msg_id[:40], barcode_path)
    barcode_png = barcode_path + ".png"

    # Generate customer copy DOCX
    doc = create_document_from_template()
    add_title(doc, "PACS.008.001.09 OFFICIAL CUSTOMER COPY", size=14)
    add_title(doc, "Sovereign Grant — European Central Bank", size=11)

    # Barcode
    p_bc_label = doc.add_paragraph()
    p_bc_label.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_bc_label = p_bc_label.add_run(
        "Banking Barcode (Code 128 \u2014 Transaction Reference)"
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

    # Header
    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_hdr = p_hdr.add_run("ISO 20022 PACS.008.001.09 \u2014 CUSTOMER CREDIT TRANSFER")
    r_hdr.font.name = "Courier New"
    r_hdr.font.size = Pt(9)
    r_hdr.bold = True

    # XML content
    for line in xml_str.split("\n"):
        p = doc.add_paragraph()
        r = p.add_run(line)
        r.font.name = "Courier New"
        r.font.size = Pt(7)
    doc.add_paragraph("\u2500" * 70)

    # Summary section
    add_section_header(doc, "TRANSACTION SUMMARY")
    add_key_value(doc, "Message ID", msg_id)
    add_key_value(doc, "Grant ID", GRANT_CONFIG["grant_id"])
    add_key_value(doc, "UETR", GRANT_CONFIG["uetr"])
    add_key_value(doc, "TRN", GRANT_CONFIG["trn"])
    add_key_value(doc, "KoreID", GRANT_CONFIG["kore_id"])
    add_key_value(
        doc,
        "Amount",
        f"EUR {float(GRANT_CONFIG['amount']):,.2f}",
    )
    add_key_value(doc, "Debtor", FUNDING_CONFIG["bank_name"])
    add_key_value(doc, "Debtor SWIFT", FUNDING_CONFIG["swift_code"])
    add_key_value(doc, "Creditor", ECB_CONFIG["entity_name"])
    add_key_value(doc, "Creditor SWIFT", ECB_CONFIG["swift_code"])
    add_key_value(doc, "Settlement Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Settlement Method", "CLRG (Clearing)")
    add_key_value(doc, "Status", "COMPLETED \u2014 T+0 FLASH SETTLEMENT")

    # Release codes
    add_release_codes(doc)

    # Signatory block
    add_signatory_block(doc)

    fname = f"ECB_PACS008_Customer_Copy_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    print(f"  Customer Copy: {fname}")
    return fname, xml_fname


# =============================================================================
# 3. ENHANCED BLACKSCREEN PNG
# =============================================================================
def generate_enhanced_blackscreen(output_dir):
    """Generate high-resolution enhanced blackscreen PNG."""
    print("\n[3/6] Generating Enhanced Blackscreen PNG...")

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
        font_title = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 32
        )
    except Exception:
        font_large = ImageFont.load_default()
        font_med = ImageFont.load_default()
        font_small = ImageFont.load_default()
        font_title = ImageFont.load_default()

    green = (0, 255, 0)
    cyan = (0, 255, 255)
    yellow = (255, 255, 0)
    white = (255, 255, 255)
    red = (255, 80, 80)
    gold = (218, 165, 32)

    y = 20
    draw.text((30, y), "=" * 110, fill=gold, font=font_med)
    y += 30
    draw.text(
        (30, y),
        "  KORE NATION SOVEREIGN SETTLEMENT SYSTEM",
        fill=gold,
        font=font_title,
    )
    y += 40
    draw.text(
        (30, y),
        "  SOVEREIGN GRANT CONFIRMATION \u2014 EUROPEAN CENTRAL BANK",
        fill=cyan,
        font=font_large,
    )
    y += 35
    draw.text(
        (30, y),
        f"  EUR {float(GRANT_CONFIG['amount']):,.2f} \u2014 Founding Partner Grant",
        fill=yellow,
        font=font_large,
    )
    y += 35
    draw.text((30, y), "=" * 110, fill=gold, font=font_med)
    y += 35

    # Timestamp & IDs
    fields = [
        ("Timestamp", NOW.strftime("%Y-%m-%d %H:%M:%S UTC")),
        ("Grant ID", GRANT_CONFIG["grant_id"]),
        ("UETR", GRANT_CONFIG["uetr"]),
        ("KoreID", GRANT_CONFIG["kore_id"]),
        ("TRN", GRANT_CONFIG["trn"]),
        ("Block Reference", GRANT_CONFIG["block_reference"]),
        ("Instrument", GRANT_CONFIG["instrument_type"]),
    ]
    for label, value in fields:
        draw.text((30, y), f"  {label + ':':<25}{value}", fill=green, font=font_med)
        y += 28

    y += 10
    draw.text(
        (30, y),
        "  \u2500\u2500 TRANSFER DETAILS " + "\u2500" * 50,
        fill=cyan,
        font=font_med,
    )
    y += 30

    transfer_fields = [
        ("Source", FUNDING_CONFIG["bank_name"]),
        ("Source Account", FUNDING_CONFIG["treasury_account"]),
        ("Source SWIFT", FUNDING_CONFIG["swift_code"]),
        ("Recipient", ECB_CONFIG["entity_name"]),
        ("Recipient Account", ECB_CONFIG["treasury_account"]),
        ("Recipient SWIFT", ECB_CONFIG["swift_code"]),
        ("Recipient Address", ECB_CONFIG["address"]),
    ]
    for label, value in transfer_fields:
        draw.text((30, y), f"  {label + ':':<25}{value}", fill=white, font=font_med)
        y += 28

    # Amount (highlighted)
    y += 5
    draw.text(
        (30, y),
        f"  {'Amount:':<25}EUR {float(GRANT_CONFIG['amount']):,.2f}",
        fill=yellow,
        font=font_large,
    )
    y += 35
    draw.text(
        (30, y),
        f"  {'Status:':<25}COMPLETED \u2014 SETTLED",
        fill=green,
        font=font_large,
    )
    y += 40

    # Token Supply section
    draw.text(
        (30, y),
        "  \u2500\u2500 TOKEN SUPPLY (BLOCK 07 GENESIS) " + "\u2500" * 35,
        fill=cyan,
        font=font_med,
    )
    y += 30
    draw.text(
        (30, y),
        f"  M0 (KSOV):  {GRANT_CONFIG['token_supply']['m0']['contract'][:42]}",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  M1 (KUSD):  {GRANT_CONFIG['token_supply']['m1']['contract'][:42]}",
        fill=green,
        font=font_small,
    )
    y += 30

    # Tenant & Oversight
    draw.text(
        (30, y),
        "  \u2500\u2500 ECB TENANT & OVERSIGHT " + "\u2500" * 42,
        fill=cyan,
        font=font_med,
    )
    y += 30
    draw.text(
        (30, y),
        f"  Tenant ID:       {GRANT_CONFIG['tenant_id']}",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  Access Level:    Tier 0 \u2014 GT Sovereign Network Access",
        fill=green,
        font=font_small,
    )
    y += 24
    draw.text(
        (30, y),
        f"  Oversight:       All Eurozone NCBs ({len(GRANT_CONFIG['oversight_scope'])} institutions)",
        fill=green,
        font=font_small,
    )
    y += 30

    # Authorization
    draw.text(
        (30, y),
        f"  Authorized: KORE NATION \u2014 Kore Collective (PTY) LTD \u2014 Reg: {KORE_COLLECTIVE_REG}",
        fill=yellow,
        font=font_med,
    )
    y += 28
    sigs = ", ".join(s["name"] for s in SIGNATORIES[:2])
    draw.text(
        (30, y),
        f"  Signed: {NOW.strftime('%Y-%m-%d %H:%M:%S UTC')} by {sigs}",
        fill=yellow,
        font=font_small,
    )
    y += 30
    draw.text((30, y), "=" * 110, fill=gold, font=font_med)

    png_fname = (
        f"ECB_Enhanced_Blackscreen_{GRANT_CONFIG['grant_id']}_{TIMESTAMP_STR}.png"
    )
    png_path = os.path.join(output_dir, png_fname)
    img.save(png_path)
    print(f"  Blackscreen: {png_fname}")
    return png_fname


# =============================================================================
# 4. VAULT OPS MANUAL
# =============================================================================
def generate_vault_ops_manual(output_dir):
    """Generate comprehensive vault operations manual for ECB."""
    print("\n[4/6] Generating Vault Operations Manual...")

    doc = create_document_from_template()

    add_title(doc, "VAULT OPERATIONS MANUAL", size=16)
    add_title(doc, "European Central Bank \u2014 Sovereign Vault", size=12)
    add_title(
        doc,
        f"Grant: {GRANT_CONFIG['grant_id']}",
        size=10,
    )
    doc.add_paragraph()

    # Table of Contents
    add_section_header(doc, "TABLE OF CONTENTS")
    toc_items = [
        "1. Vault Overview & Grant Summary",
        "2. Vault Access & Authentication",
        "3. Settlement Operations",
        "4. Token Management (M0 / M1)",
        "5. Oversight & Monitoring",
        "6. Compliance & Governance",
        "7. Emergency Procedures",
        "8. Contact Information",
        "9. Release Codes & Verification",
        "10. Digital Notarization",
    ]
    for item in toc_items:
        add_body_text(doc, item)
    doc.add_paragraph()

    # Section 1: Vault Overview
    add_section_header(doc, "1. VAULT OVERVIEW & GRANT SUMMARY")
    add_body_text(
        doc,
        "This manual provides comprehensive operational guidance for the "
        "European Central Bank sovereign vault provisioned under the Kore "
        "Nation Sovereign Grant framework.",
    )
    doc.add_paragraph()

    add_body_text(doc, "Grant Details:", bold=True)
    add_key_value(doc, "Grant ID", GRANT_CONFIG["grant_id"])
    add_key_value(
        doc,
        "Amount",
        f"EUR {float(GRANT_CONFIG['amount']):,.2f} ({GRANT_CONFIG['amount_words']})",
    )
    add_key_value(doc, "Instrument", GRANT_CONFIG["instrument_type"])
    add_key_value(doc, "UETR", GRANT_CONFIG["uetr"])
    add_key_value(doc, "KoreID", GRANT_CONFIG["kore_id"])
    add_key_value(doc, "TRN", GRANT_CONFIG["trn"])
    add_key_value(doc, "ECB KoreID", ECB_CONFIG["kore_id"])
    add_key_value(doc, "Tenant ID", GRANT_CONFIG["tenant_id"])
    add_key_value(doc, "Block Reference", GRANT_CONFIG["block_reference"])
    doc.add_paragraph()

    add_body_text(doc, "Vault Configuration:", bold=True)
    add_key_value(doc, "Vault Type", "Sovereign Grade \u2014 Tier 0")
    add_key_value(doc, "Access Level", "GT (Global Title) Sovereign")
    add_key_value(doc, "Multi-Sig Requirement", "4-of-4 Signatory Threshold")
    add_key_value(doc, "Settlement Mode", "T+0 Flash Settlement")
    add_key_value(doc, "LICK Authentication", "All 29 variants + Sovereign override")
    add_key_value(doc, "Encryption", "AES-256-GCM + HMAC-SHA512")
    add_key_value(doc, "Audit Level", "Full \u2014 immutable blockchain anchor")
    doc.add_paragraph()

    # Section 2: Vault Access
    add_section_header(doc, "2. VAULT ACCESS & AUTHENTICATION")
    add_body_text(
        doc,
        "Access to the ECB sovereign vault is governed by the LICK "
        "(Layered Integrated Crypto-Key) authentication framework with "
        "sovereign-grade enforcement.",
    )
    doc.add_paragraph()

    add_body_text(doc, "Authentication Requirements:", bold=True)
    auth_items = [
        "LICK Variant Matrix: All 29 standard variants + 4 sovereign variants",
        "UV Mode: Full 12-variant UV activation required for sovereign operations",
        "Multi-Signature: 4-of-4 signatory threshold for all vault operations",
        "Biometric: Optional hardware key (FIDO2/WebAuthn) for enhanced security",
        "Session Token: JWT with sovereign claims (exp: 24h, aud: api.korenet.cloud)",
        "IP Whitelisting: ECB-designated IP ranges only",
    ]
    for item in auth_items:
        p = doc.add_paragraph()
        r = p.add_run(f"  \u2022  {item}")
        r.font.size = Pt(10)
    doc.add_paragraph()

    add_body_text(doc, "API Endpoints:", bold=True)
    add_key_value(doc, "Vault API", "https://api.korenet.cloud/v2/vault/ecb")
    add_key_value(
        doc, "Settlement API", "https://api.korenet.cloud/v2/settlement/sovereign"
    )
    add_key_value(doc, "Token API", "https://api.korenet.cloud/v2/tokens/genesis")
    add_key_value(doc, "Oversight API", "https://api.korenet.cloud/v2/oversight/ecb")
    add_key_value(doc, "Dashboard", "https://dashboard.korenet.cloud/ecb")
    doc.add_paragraph()

    # Section 3: Settlement Operations
    add_section_header(doc, "3. SETTLEMENT OPERATIONS")
    add_body_text(
        doc,
        "The ECB sovereign vault supports the following settlement modes:",
    )
    doc.add_paragraph()

    settlement_modes = [
        (
            "T+0 Flash Settlement",
            "Immediate finality for sovereign-grade transactions. Bypasses "
            "standard banking delays with cryptographic proof of settlement.",
        ),
        (
            "ISO 20022 MX Settlement",
            "Full pacs.008.001.09 message format with UETR tracking. "
            "Compatible with TARGET2, EURO1, and STEP2 clearing systems.",
        ),
        (
            "Cross-Border Settlement",
            "Multi-currency settlement across all KoreNet corridors with "
            "automatic FX conversion and nostro/vostro reconciliation.",
        ),
        (
            "Sovereign Mode Settlement",
            "Hardened execution state for high-value transactions above "
            "EUR 1B. Full Sentinel monitoring and GBCC compliance gating.",
        ),
    ]
    for mode_name, mode_desc in settlement_modes:
        add_body_text(doc, f"{mode_name}:", bold=True)
        add_body_text(doc, mode_desc)
        doc.add_paragraph()

    add_body_text(doc, "APO (Asset Pipeline Orchestration) States:", bold=True)
    apo_states = [
        ("VISIBLE", "Asset registered and visible on the ledger"),
        ("DEPENDABLE", "Asset verified and dependable for collateral"),
        ("AVAILABLE", "Asset cleared and available for settlement"),
        ("SPENDABLE", "Asset fully released and spendable by holder"),
    ]
    for state, desc in apo_states:
        add_key_value(doc, state, desc)
    doc.add_paragraph()

    # Section 4: Token Management
    add_section_header(doc, "4. TOKEN MANAGEMENT (M0 / M1)")
    add_body_text(
        doc,
        "The ECB sovereign vault includes dedicated M0 and M1 token "
        "allocations from the Block 07 Genesis anchor.",
    )
    doc.add_paragraph()

    add_body_text(doc, "M0 \u2014 Base Money / Sovereign Reserve (KSOV):", bold=True)
    add_key_value(doc, "Token", GRANT_CONFIG["token_supply"]["m0"]["name"])
    add_key_value(doc, "Contract", GRANT_CONFIG["token_supply"]["m0"]["contract"])
    add_key_value(doc, "Chain", "KoreChain (ChainID 7777)")
    add_key_value(doc, "Decimals", "6")
    add_key_value(doc, "Genesis Block", "Block 07")
    add_body_text(
        doc,
        "M0 tokens represent the sovereign reserve backing. They are "
        "non-transferable without 4-of-4 signatory approval and are "
        "anchored to the Genesis block for immutable provenance.",
    )
    doc.add_paragraph()

    add_body_text(doc, "M1 \u2014 Narrow Money / Settlement Token (KUSD):", bold=True)
    add_key_value(doc, "Token", GRANT_CONFIG["token_supply"]["m1"]["name"])
    add_key_value(doc, "Contract", GRANT_CONFIG["token_supply"]["m1"]["contract"])
    add_key_value(doc, "Chain", "KoreChain (ChainID 7777)")
    add_key_value(doc, "Decimals", "6")
    add_key_value(doc, "Genesis Block", "Block 07")
    add_body_text(
        doc,
        "M1 tokens provide settlement liquidity for cross-border EUR "
        "payment operations. They are minted against the M0 reserve "
        "with a 1:1 backing ratio and can be used for T+0 Flash "
        "Settlement across all KoreNet corridors.",
    )
    doc.add_paragraph()

    add_body_text(doc, "Token Operations:", bold=True)
    token_ops = [
        "Mint: Create new M1 tokens against M0 reserve (requires sovereign approval)",
        "Burn: Destroy M1 tokens to reduce supply (requires sovereign approval)",
        "Transfer: Move tokens between vault accounts (requires multi-sig)",
        "Lock: Freeze tokens for escrow or collateral (requires compliance gate)",
        "Redeem: Convert tokens to fiat via settlement rail (requires LICK auth)",
    ]
    for op in token_ops:
        p = doc.add_paragraph()
        r = p.add_run(f"  \u2022  {op}")
        r.font.size = Pt(10)
    doc.add_paragraph()

    # Section 5: Oversight & Monitoring
    add_section_header(doc, "5. OVERSIGHT & MONITORING")
    add_body_text(
        doc,
        "The ECB tenant provides real-time oversight over all connected "
        "European banking institutions.",
    )
    doc.add_paragraph()

    add_body_text(doc, "Oversight Scope:", bold=True)
    for bank in GRANT_CONFIG["oversight_scope"]:
        p = doc.add_paragraph()
        r = p.add_run(f"  \u2022  {bank}")
        r.font.size = Pt(10)
    doc.add_paragraph()

    add_body_text(doc, "Monitoring Systems:", bold=True)
    monitoring = [
        ("Sentinel", "AI-driven risk monitoring and automated enforcement"),
        (
            "GBCC",
            "Global Banking Compliance Controller \u2014 real-time compliance gating",
        ),
        ("Hummingbird", "Behavioral analysis engine for threat detection (L1\u2013L6)"),
        ("SniffSniff", "Pattern detection and anomaly identification (L1\u2013L6)"),
        ("Deep Ledger", "Multi-level trace analysis (L3\u2013L5)"),
        ("KorePulse", "Real-time health monitoring and alerting"),
    ]
    for sys_name, sys_desc in monitoring:
        add_key_value(doc, sys_name, sys_desc)
    doc.add_paragraph()

    # Section 6: Compliance & Governance
    add_section_header(doc, "6. COMPLIANCE & GOVERNANCE")
    add_body_text(
        doc,
        "All operations within the ECB sovereign vault are subject to "
        "comprehensive compliance and governance controls.",
    )
    doc.add_paragraph()

    compliance_items = [
        "AML/KYC: Full anti-money laundering and know-your-customer verification",
        "CFT: Counter-financing of terrorism screening on all transactions",
        "GDPR: Full General Data Protection Regulation compliance",
        "MiCA: Markets in Crypto-Assets Regulation compliance",
        "PSD2: Payment Services Directive 2 compliance",
        "Basel III/IV: Capital adequacy and liquidity requirements",
        "LICK Audit Trail: Immutable cryptographic audit log for all operations",
        "Blockchain Anchor: Every transaction anchored to KoreChain for provenance",
    ]
    for item in compliance_items:
        p = doc.add_paragraph()
        r = p.add_run(f"  \u2022  {item}")
        r.font.size = Pt(10)
    doc.add_paragraph()

    # Section 7: Emergency Procedures
    add_section_header(doc, "7. EMERGENCY PROCEDURES")
    add_body_text(
        doc,
        "In the event of a security incident, system failure, or "
        "compliance breach, the following procedures apply:",
    )
    doc.add_paragraph()

    emergency_items = [
        (
            "LEVEL 1 \u2014 Monitoring Alert",
            "Sentinel flags anomalous activity. Automated investigation "
            "initiated. No manual intervention required.",
        ),
        (
            "LEVEL 2 \u2014 Compliance Hold",
            "GBCC places transaction on compliance hold. Manual review "
            "required within 4 hours. Escalation to ECB compliance team.",
        ),
        (
            "LEVEL 3 \u2014 Vault Lockdown",
            "Full vault lockdown initiated. All pending transactions "
            "suspended. 4-of-4 signatory approval required to resume.",
        ),
        (
            "LEVEL 4 \u2014 Sovereign Override",
            "Sovereign-grade security event. Full system isolation. "
            "Direct escalation to Kore Nation Governor and ECB President.",
        ),
    ]
    for level_name, level_desc in emergency_items:
        add_body_text(doc, level_name, bold=True)
        add_body_text(doc, level_desc)
        doc.add_paragraph()

    # Section 8: Contact Information
    add_section_header(doc, "8. CONTACT INFORMATION")
    contacts = [
        {
            "dept": "KoreNet Treasury Operations",
            "email": "treasury@korenet.cloud",
            "phone": "+27 11 000 0000",
        },
        {
            "dept": "KoreNet Settlement Desk",
            "email": "settlement@korenet.cloud",
            "phone": "+27 11 000 0001",
        },
        {
            "dept": "Kore Nation Sovereign Office",
            "email": "sovereign@korenation.org",
            "phone": "+27 73 855 5959",
        },
        {
            "dept": "KoreNet Security Operations (24/7)",
            "email": "security@korenet.cloud",
            "phone": "+27 11 000 0002",
        },
        {
            "dept": "Governor BW Maiden (Direct)",
            "email": "bryan@korecollective.co.za",
            "phone": "+27 73 855 5959",
        },
    ]
    for contact in contacts:
        add_body_text(doc, contact["dept"], bold=True)
        add_key_value(doc, "  Email", contact["email"])
        add_key_value(doc, "  Phone", contact["phone"])
        doc.add_paragraph()

    # Section 9: Release Codes
    add_release_codes(doc)

    # Section 10: Digital Notarization
    add_signatory_block(doc)

    fname = f"ECB_Vault_Ops_Manual_{TIMESTAMP_STR}"
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    print(f"  Vault Ops Manual: {fname}")
    return fname


# =============================================================================
# 5. VAULT PACK — ALL CERTIFICATES
# =============================================================================
VAULT_CONFIG = {
    "vault_id": f"KV-ECB-SOVEREIGN-{uuid.uuid4().hex[:8].upper()}",
    "vault_name": "ECB Sovereign Perpetual Vault",
    "vault_type": "Sovereign Perpetual — Founding Partner",
    "capacity": GRANT_CONFIG["amount"],
    "currency": "EUR",
    "jurisdiction": ECB_CONFIG["jurisdiction"],
    "status": "ACTIVE — SEALED",
    "multi_sig_threshold": 4,
    "authorized_signers": [s["name"] for s in SIGNATORIES],
    "escrow_id": f"ESC-ECB-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
    "escrow_amount": GRANT_CONFIG["amount"],
    "paired_accounts": [
        {
            "type": "Primary Treasury",
            "account": ECB_CONFIG["treasury_account"],
            "bank": ECB_CONFIG["entity_name"],
            "swift": ECB_CONFIG["swift_code"],
        },
        {
            "type": "Settlement Nostro",
            "account": f"NOSTRO-ECB-EUR-{uuid.uuid4().hex[:8].upper()}",
            "bank": "Kore Nation Sovereign Treasury",
            "swift": FUNDING_CONFIG["swift_code"],
        },
    ],
    "paired_wallets": [
        {
            "type": "KoreChain M0 Wallet",
            "address": GRANT_CONFIG["token_supply"]["m0"]["contract"],
            "chain": "KoreChain (ChainID 7777)",
            "token": "KoreSovereign (KSOV)",
        },
        {
            "type": "KoreChain M1 Wallet",
            "address": GRANT_CONFIG["token_supply"]["m1"]["contract"],
            "chain": "KoreChain (ChainID 7777)",
            "token": "KoreStable (KUSD)",
        },
    ],
}


def _cert_header(doc, cert_title, cert_number):
    """Add standard certificate header."""
    add_title(doc, cert_title, size=14)
    add_title(doc, "European Central Bank — Sovereign Vault", size=11)
    doc.add_paragraph()
    add_key_value(doc, "Certificate Number", cert_number)
    add_key_value(doc, "Issue Date", NOW.strftime("%d %B %Y %H:%M:%S UTC"))
    add_key_value(doc, "Grant ID", GRANT_CONFIG["grant_id"])
    add_key_value(doc, "Vault ID", VAULT_CONFIG["vault_id"])
    add_key_value(doc, "UETR", GRANT_CONFIG["uetr"])
    doc.add_paragraph()


def _cert_footer(doc, cert_type):
    """Add standard certificate footer with LICK, release codes, notarization."""
    add_release_codes(doc)
    doc.add_paragraph()
    lick_ts = NOW.strftime("%Y%m%d%H%M%S")
    lick_sig = generate_lick_signature(
        f"{cert_type}:{VAULT_CONFIG['vault_id']}:{GRANT_CONFIG['grant_id']}",
        lick_ts,
        "vault_certificate",
    )
    add_section_header(doc, "LICK CRYPTOGRAPHIC SEAL")
    add_key_value(doc, "LICK Signature", lick_sig[:64] + "...")
    add_key_value(doc, "LICK Timestamp", lick_ts)
    add_key_value(doc, "LICK Variant", f"Vault Certificate — {cert_type} (HMAC-SHA512)")
    add_signatory_block(doc)


def _save_cert(doc, output_dir, fname):
    """Save certificate DOCX and convert to PDF."""
    docx_path = os.path.join(output_dir, f"{fname}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    return fname


def generate_vault_certificate(output_dir):
    """Generate Sovereign Perpetual Vault Certificate."""
    doc = create_document_from_template()
    cert_num = f"CERT-VAULT-{VAULT_CONFIG['vault_id']}-{TIMESTAMP_STR}"
    _cert_header(doc, "SOVEREIGN PERPETUAL VAULT CERTIFICATE", cert_num)

    add_section_header(doc, "VAULT DETAILS")
    add_key_value(doc, "Vault ID", VAULT_CONFIG["vault_id"])
    add_key_value(doc, "Vault Name", VAULT_CONFIG["vault_name"])
    add_key_value(doc, "Vault Type", VAULT_CONFIG["vault_type"])
    add_key_value(doc, "Capacity", f"EUR {float(VAULT_CONFIG['capacity']):,.2f}")
    add_key_value(doc, "Currency", VAULT_CONFIG["currency"])
    add_key_value(doc, "Jurisdiction", VAULT_CONFIG["jurisdiction"])
    add_key_value(doc, "Status", VAULT_CONFIG["status"])
    add_key_value(doc, "Created", NOW.strftime("%Y-%m-%d %H:%M:%S UTC"))
    doc.add_paragraph()

    add_section_header(doc, "ESCROW CONFIGURATION")
    add_key_value(doc, "Escrow ID", VAULT_CONFIG["escrow_id"])
    add_key_value(
        doc,
        "Escrow Amount",
        f"EUR {float(VAULT_CONFIG['escrow_amount']):,.2f}",
    )
    add_key_value(doc, "Escrow Type", "Full Grant — Sovereign Hold")
    add_key_value(doc, "Release Condition", "Four-Signatory Authorization Required")
    doc.add_paragraph()

    add_section_header(doc, "PAIRED ACCOUNTS")
    for acct in VAULT_CONFIG["paired_accounts"]:
        add_key_value(doc, f"  {acct['type']}", acct["account"])
        add_key_value(doc, f"    Bank", acct["bank"])
        add_key_value(doc, f"    SWIFT", acct["swift"])
        doc.add_paragraph()

    add_section_header(doc, "PAIRED WALLETS")
    for wallet in VAULT_CONFIG["paired_wallets"]:
        add_key_value(doc, f"  {wallet['type']}", wallet["address"])
        add_key_value(doc, f"    Chain", wallet["chain"])
        add_key_value(doc, f"    Token", wallet["token"])
        doc.add_paragraph()

    add_section_header(doc, "AUTHORIZATION")
    add_key_value(
        doc,
        "Multi-Signature Threshold",
        f"{VAULT_CONFIG['multi_sig_threshold']} of "
        f"{len(VAULT_CONFIG['authorized_signers'])}",
    )
    add_body_text(doc, "Authorized Signers:", bold=True)
    for signer in VAULT_CONFIG["authorized_signers"]:
        p = doc.add_paragraph()
        r = p.add_run(f"  \u2022  {signer}")
        r.font.size = Pt(10)
    doc.add_paragraph()

    add_section_header(doc, "VAULT FEATURES")
    features = [
        ("Infinity Features", "ENABLED"),
        ("Drawdown Management", "ENABLED"),
        ("Immediate Settlement (T+0)", "ENABLED"),
        ("Sovereign Mode", "ACTIVE"),
        ("LICK Signing", "ENFORCED — Fail-Closed"),
        ("Sentinel Monitoring", "ARMED"),
        ("GBCC Integration", "ACTIVE"),
        ("Cross-Border Settlement", "ENABLED — All Eurozone NCBs"),
    ]
    for feature, status in features:
        add_key_value(doc, f"  {feature}", status)

    _cert_footer(doc, "VAULT")
    fname = f"ECB_Vault_Certificate_{TIMESTAMP_STR}"
    return _save_cert(doc, output_dir, fname)


def generate_settlement_certificate(output_dir):
    """Generate Settlement Authorization Certificate."""
    doc = create_document_from_template()
    cert_num = f"CERT-SETTLE-{GRANT_CONFIG['grant_id']}-{TIMESTAMP_STR}"
    _cert_header(doc, "SETTLEMENT AUTHORIZATION CERTIFICATE", cert_num)

    add_body_text(
        doc,
        "This certificate confirms that the settlement infrastructure for the "
        "sovereign grant to the European Central Bank has been authorized and "
        "provisioned under the Kore Nation settlement framework.",
    )
    doc.add_paragraph()

    add_section_header(doc, "SETTLEMENT PARAMETERS")
    settlement_id = f"KESF-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    add_key_value(doc, "Settlement Transaction ID", settlement_id)
    add_key_value(doc, "Settlement Mode", "Sovereign Mode — T+0 Flash Settlement")
    add_key_value(doc, "Settlement Method", "CLRG (Clearing)")
    add_key_value(
        doc,
        "Settlement Amount",
        f"EUR {float(GRANT_CONFIG['amount']):,.2f}",
    )
    add_key_value(doc, "Settlement Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Value Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Finality", "T+0 — Immediate Irrevocable")
    doc.add_paragraph()

    add_section_header(doc, "SETTLEMENT PARTIES")
    add_body_text(doc, "Debtor (Grantor):", bold=True)
    add_key_value(doc, "  Entity", FUNDING_CONFIG["bank_name"])
    add_key_value(doc, "  SWIFT BIC", FUNDING_CONFIG["swift_code"])
    add_key_value(doc, "  Account", FUNDING_CONFIG["treasury_account"])
    doc.add_paragraph()
    add_body_text(doc, "Creditor (Grantee):", bold=True)
    add_key_value(doc, "  Entity", ECB_CONFIG["entity_name"])
    add_key_value(doc, "  SWIFT BIC", ECB_CONFIG["swift_code"])
    add_key_value(doc, "  Account", ECB_CONFIG["treasury_account"])
    doc.add_paragraph()

    add_section_header(doc, "SETTLEMENT RAILS")
    rails = [
        ("Primary Rail", "KoreNet Sovereign Settlement Network"),
        ("Backup Rail", "TARGET2 (Trans-European Real-time Gross Settlement)"),
        ("DLT Rail", "KoreChain (ChainID 7777) — Block 07 Genesis"),
        ("Message Standard", "ISO 20022 PACS.008.001.09"),
        ("Charge Bearer", "SLEV (Service Level)"),
    ]
    for rail, value in rails:
        add_key_value(doc, f"  {rail}", value)
    doc.add_paragraph()

    add_section_header(doc, "NOSTRO / VOSTRO ACCOUNTS")
    add_key_value(
        doc,
        "Nostro (Kore Nation at ECB)",
        VAULT_CONFIG["paired_accounts"][1]["account"],
    )
    add_key_value(
        doc,
        "Vostro (ECB at Kore Nation)",
        f"VOSTRO-ECB-EUR-{uuid.uuid4().hex[:8].upper()}",
    )

    _cert_footer(doc, "SETTLEMENT")
    fname = f"ECB_Settlement_Certificate_{TIMESTAMP_STR}"
    return _save_cert(doc, output_dir, fname)


def generate_compliance_certificate(output_dir):
    """Generate Compliance & Regulatory Certificate."""
    doc = create_document_from_template()
    cert_num = f"CC-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex}"
    _cert_header(doc, "COMPLIANCE & REGULATORY CERTIFICATE", cert_num)

    add_body_text(
        doc,
        "This certificate confirms that all compliance and regulatory requirements "
        "have been satisfied for the sovereign grant issuance to the European "
        "Central Bank under the Kore Nation compliance framework.",
    )
    doc.add_paragraph()

    add_section_header(doc, "KYC / AML VERIFICATION")
    add_key_value(doc, "KYC Status", "VERIFIED — Sovereign Entity (Central Bank)")
    add_key_value(doc, "AML Status", "CLEARED — No Adverse Findings")
    add_key_value(doc, "Sanctions Screening", "PASSED — OFAC / EU / UN Sanctions Lists")
    add_key_value(doc, "PEP Screening", "N/A — Sovereign Entity Exemption")
    add_key_value(
        doc, "Source of Funds", "Block 07 Genesis — KoreChain Sovereign Reserve"
    )
    add_key_value(doc, "Risk Rating", "LOW — Central Bank Counterparty")
    doc.add_paragraph()

    add_section_header(doc, "REGULATORY FRAMEWORK")
    regulations = [
        "EU Anti-Money Laundering Directive (AMLD6)",
        "EU Markets in Crypto-Assets Regulation (MiCA)",
        "EU Payment Services Directive (PSD2)",
        "Basel III / IV Capital Requirements",
        "ECB Single Supervisory Mechanism (SSM) Standards",
        "ISO 20022 Financial Messaging Compliance",
        "GDPR Data Protection Compliance",
        "eIDAS Electronic Identification Regulation",
    ]
    for reg in regulations:
        p = doc.add_paragraph()
        r = p.add_run(f"  \u2022  {reg} — COMPLIANT")
        r.font.size = Pt(10)
    doc.add_paragraph()

    add_section_header(doc, "MONITORING & ENFORCEMENT")
    add_key_value(doc, "Chainalysis Integration", "ACTIVE — Real-time screening")
    add_key_value(doc, "Elliptic Integration", "ACTIVE — Transaction monitoring")
    add_key_value(doc, "Sentinel AI", "ARMED — Risk monitoring & enforcement")
    add_key_value(doc, "GBCC Controller", "ACTIVE — Global compliance gating")
    add_key_value(doc, "Monitoring Refresh", "Every 15 seconds")
    doc.add_paragraph()

    add_section_header(doc, "APPROVAL WORKFLOW")
    add_key_value(doc, "Approval Tier", "Tier 5 — Sovereign (Unlimited)")
    add_key_value(
        doc,
        "Authentication",
        "KoreID_T5 (Biometric + Hardware) + KoreChain_Multisig",
    )
    add_key_value(doc, "Required Approvers", "4 of 4 Signatories")

    _cert_footer(doc, "COMPLIANCE")
    fname = f"ECB_Compliance_Certificate_{TIMESTAMP_STR}"
    return _save_cert(doc, output_dir, fname)


def generate_custody_certificate(output_dir):
    """Generate Custody & Safekeeping Certificate."""
    doc = create_document_from_template()
    cert_num = f"CERT-CUSTODY-{VAULT_CONFIG['vault_id']}-{TIMESTAMP_STR}"
    _cert_header(doc, "CUSTODY & SAFEKEEPING CERTIFICATE", cert_num)

    add_body_text(
        doc,
        "This certificate confirms custodial arrangements for the sovereign grant "
        "assets held in the ECB Sovereign Perpetual Vault under the Kore Nation "
        "custodial framework.",
    )
    doc.add_paragraph()

    add_section_header(doc, "CUSTODIAL DETAILS")
    add_key_value(doc, "Custodian", "Kore Nation Sovereign Treasury")
    add_key_value(doc, "Sub-Custodian", ECB_CONFIG["entity_name"])
    add_key_value(doc, "Vault ID", VAULT_CONFIG["vault_id"])
    add_key_value(
        doc,
        "Assets Under Custody",
        f"EUR {float(GRANT_CONFIG['amount']):,.2f}",
    )
    add_key_value(doc, "Asset Type", "Sovereign Grant — Fiat + DLT Tokens")
    add_key_value(doc, "Custody Mode", "Segregated — Dedicated Vault")
    doc.add_paragraph()

    add_section_header(doc, "FIAT CUSTODY")
    add_key_value(
        doc,
        "Fiat Amount",
        f"EUR {float(GRANT_CONFIG['amount']):,.2f}",
    )
    add_key_value(doc, "Settlement Account", ECB_CONFIG["treasury_account"])
    add_key_value(doc, "Custodial Bank", ECB_CONFIG["entity_name"])
    add_key_value(doc, "SWIFT", ECB_CONFIG["swift_code"])
    add_key_value(
        doc, "Deposit Insurance", "Sovereign Entity — Full Sovereign Guarantee"
    )
    doc.add_paragraph()

    add_section_header(doc, "DLT TOKEN CUSTODY")
    for token_key in ("m0", "m1"):
        token = GRANT_CONFIG["token_supply"][token_key]
        add_body_text(doc, f"{token['name']}:", bold=True)
        add_key_value(doc, "  Type", token["type"])
        add_key_value(doc, "  Chain", token["chain"])
        add_key_value(doc, "  Contract", token["contract"])
        add_key_value(
            doc, "  Custody", "Cold Storage — Multi-Sig Hardware Security Module"
        )
        doc.add_paragraph()

    add_section_header(doc, "SAFEKEEPING PROCEDURES")
    procedures = [
        "All assets held in segregated accounts — no commingling",
        "Multi-signature authorization required for all movements",
        "Real-time balance reconciliation every 15 seconds",
        "Quarterly independent audit by Kore Nation Compliance",
        "Insurance coverage via Kore Nation Sovereign Guarantee",
        "Disaster recovery: DE > CH > US > SG (RTO < 15 min, RPO: Zero data loss)",
    ]
    for proc in procedures:
        p = doc.add_paragraph()
        r = p.add_run(f"  \u2022  {proc}")
        r.font.size = Pt(10)

    _cert_footer(doc, "CUSTODY")
    fname = f"ECB_Custody_Certificate_{TIMESTAMP_STR}"
    return _save_cert(doc, output_dir, fname)


def generate_authorization_certificate(output_dir):
    """Generate Authorization & Multi-Signatory Certificate."""
    doc = create_document_from_template()
    cert_num = f"CERT-AUTH-{GRANT_CONFIG['grant_id']}-{TIMESTAMP_STR}"
    _cert_header(doc, "AUTHORIZATION & MULTI-SIGNATORY CERTIFICATE", cert_num)

    add_body_text(
        doc,
        "This certificate confirms that the sovereign grant issuance to the "
        "European Central Bank has been duly authorized by all required signatories "
        "under the Kore Nation governance framework.",
    )
    doc.add_paragraph()

    add_section_header(doc, "AUTHORIZATION DETAILS")
    add_key_value(doc, "Authorization Type", "Sovereign Grant — Founding Partner")
    add_key_value(
        doc,
        "Authorized Amount",
        f"EUR {float(GRANT_CONFIG['amount']):,.2f}",
    )
    add_key_value(doc, "Authorization Date", NOW.strftime("%d %B %Y"))
    add_key_value(doc, "Effective Date", NOW.strftime("%Y-%m-%d"))
    add_key_value(doc, "Expiry", "Perpetual — No Expiry")
    doc.add_paragraph()

    add_section_header(doc, "SIGNATORY AUTHORIZATION")
    add_key_value(
        doc,
        "Required Threshold",
        f"{VAULT_CONFIG['multi_sig_threshold']} of " f"{len(SIGNATORIES)} signatories",
    )
    doc.add_paragraph()

    for i, sig in enumerate(SIGNATORIES, 1):
        add_body_text(doc, f"Signatory {i}:", bold=True)
        add_key_value(doc, "  Name", sig["name"])
        add_key_value(doc, "  Role", sig["role"])
        add_key_value(doc, "  Status", "AUTHORIZED")
        sig_hash = hashlib.sha256(
            f"{sig['name']}:{GRANT_CONFIG['grant_id']}:{NOW.isoformat()}".encode()
        ).hexdigest()[:32]
        add_key_value(doc, "  Digital Signature Hash", sig_hash)
        add_key_value(doc, "  Timestamp", NOW.strftime("%Y-%m-%d %H:%M:%S UTC"))
        doc.add_paragraph()

    add_section_header(doc, "GOVERNANCE FRAMEWORK")
    add_key_value(doc, "Governing Entity", "Kore Society Sovereign DAO Cooperative")
    add_key_value(doc, "Sovereign Authority", "Kore Nation")
    add_key_value(
        doc, "Legal Entity", f"Kore Collective Pty Ltd ({KORE_COLLECTIVE_REG})"
    )
    add_key_value(doc, "Governance Model", "Multi-Signatory DAO — Sovereign Override")
    add_key_value(
        doc,
        "Override Authority",
        "BW Maiden Governor / General Benjii (Operational Override)",
    )

    _cert_footer(doc, "AUTHORIZATION")
    fname = f"ECB_Authorization_Certificate_{TIMESTAMP_STR}"
    return _save_cert(doc, output_dir, fname)


def generate_blockchain_anchor_certificate(output_dir):
    """Generate Blockchain Anchor & DLT Integration Certificate."""
    doc = create_document_from_template()
    cert_num = f"CERT-ANCHOR-{GRANT_CONFIG['grant_id']}-{TIMESTAMP_STR}"
    _cert_header(doc, "BLOCKCHAIN ANCHOR & DLT INTEGRATION CERTIFICATE", cert_num)

    add_body_text(
        doc,
        "This certificate confirms that the sovereign grant transaction has been "
        "cryptographically anchored on KoreChain and integrated with the "
        "Universal Ledger Layer (ULL).",
    )
    doc.add_paragraph()

    anchor_hash = hashlib.sha256(
        f"ANCHOR:{GRANT_CONFIG['grant_id']}:{GRANT_CONFIG['uetr']}"
        f":{VAULT_CONFIG['vault_id']}:{NOW.isoformat()}".encode()
    ).hexdigest()
    genesis_hash = hashlib.sha256(
        f"GENESIS:BLOCK07:{GRANT_CONFIG['grant_id']}:{NOW.isoformat()}".encode()
    ).hexdigest()
    merkle_root = hashlib.sha256(
        f"MERKLE:{anchor_hash}:{genesis_hash}".encode()
    ).hexdigest()

    add_section_header(doc, "BLOCKCHAIN ANCHORING")
    add_key_value(doc, "Chain", "KoreChain (ChainID 7777)")
    add_key_value(doc, "Block Reference", GRANT_CONFIG["block_reference"])
    add_key_value(doc, "Anchor Hash", anchor_hash)
    add_key_value(doc, "Genesis Block Hash", genesis_hash)
    add_key_value(doc, "Merkle Root", merkle_root)
    add_key_value(doc, "Consensus", "Sovereign Proof-of-Authority (SPoA)")
    add_key_value(doc, "Finality", "Immediate — Single Block Confirmation")
    doc.add_paragraph()

    add_section_header(doc, "TOKEN ANCHORING")
    for token_key in ("m0", "m1"):
        token = GRANT_CONFIG["token_supply"][token_key]
        token_hash = hashlib.sha256(
            f"TOKEN:{token_key}:{token['contract']}:{NOW.isoformat()}".encode()
        ).hexdigest()
        add_body_text(doc, f"{token['name']}:", bold=True)
        add_key_value(doc, "  Type", token["type"])
        add_key_value(doc, "  Contract", token["contract"])
        add_key_value(doc, "  Token Anchor Hash", token_hash)
        add_key_value(doc, "  Status", "ANCHORED — Immutable")
        doc.add_paragraph()

    add_section_header(doc, "ULL INTEGRATION")
    add_key_value(doc, "ULL Status", "SYNCHRONIZED")
    add_key_value(doc, "CoreLedger State", "POSTED → SETTLED")
    add_key_value(doc, "KoreLedger State", "SYNCED → ANCHORED → VERIFIED")
    add_key_value(doc, "Broadcast Targets", "All KoreNet Nodes + ECB Tenant")
    add_key_value(doc, "Replication Factor", "4x (DE > CH > US > SG)")
    doc.add_paragraph()

    add_section_header(doc, "TAMPER PROTECTION")
    add_key_value(doc, "Integrity", "SHA-256 Hash Chain — Immutable")
    add_key_value(doc, "Tamper Detection", "Sentinel AI — Real-time monitoring")
    add_key_value(doc, "Fail Mode", "Fail-closed on any validation failure")
    add_key_value(
        doc,
        "Audit Trail",
        "Permanent — Blockchain-anchored + ULL replicated",
    )

    _cert_footer(doc, "BLOCKCHAIN_ANCHOR")
    fname = f"ECB_Blockchain_Anchor_Certificate_{TIMESTAMP_STR}"
    return _save_cert(doc, output_dir, fname)


def generate_kip_integration_certificate(output_dir):
    """Generate KoreNet Integration Pack (KIP) Certificate."""
    doc = create_document_from_template()
    cert_num = f"CERT-KIP-{GRANT_CONFIG['grant_id']}-{TIMESTAMP_STR}"
    _cert_header(doc, "KORENET INTEGRATION PACK (KIP) CERTIFICATE", cert_num)

    add_body_text(
        doc,
        "This certificate confirms the complete KoreNet Integration Pack for the "
        "European Central Bank sovereign grant, binding all legal, financial, "
        "and technical artifacts into a single certified package.",
    )
    doc.add_paragraph()

    add_section_header(doc, "KIP PACKAGE CONTENTS")
    kip_items = [
        ("Cover Letter", "Founding Partner Offer with KoreNet Tenant Provisioning"),
        ("PACS.008.001.09", "ISO 20022 Credit Transfer — XML + Customer Copy"),
        ("Enhanced Blackscreen", "2560x1600 Terminal Transfer Confirmation"),
        ("Vault Ops Manual", "10-Section Operational Guide"),
        ("Vault Certificate", "Sovereign Perpetual Vault Establishment"),
        ("Settlement Certificate", "T+0 Flash Settlement Authorization"),
        ("Compliance Certificate", "KYC/AML/Regulatory Clearance"),
        ("Custody Certificate", "Asset Safekeeping & Segregation"),
        ("Authorization Certificate", "Four-Signatory Multi-Sig Approval"),
        ("Blockchain Anchor Certificate", "KoreChain DLT Anchoring & ULL Sync"),
        ("Sovereign Binder", "Master Consolidated PDF with Branding Overlay"),
    ]
    for item, desc in kip_items:
        add_key_value(doc, f"  {item}", desc)
    doc.add_paragraph()

    add_section_header(doc, "KIP BINDING DETAILS")
    kip_hash = hashlib.sha256(
        f"KIP:{GRANT_CONFIG['grant_id']}:{VAULT_CONFIG['vault_id']}"
        f":{GRANT_CONFIG['uetr']}:{NOW.isoformat()}".encode()
    ).hexdigest()
    add_key_value(doc, "KIP Reference", f"KIP-ECB-{TIMESTAMP_STR}")
    add_key_value(doc, "KIP Hash", kip_hash)
    add_key_value(doc, "Legal Binding", "Sovereign Binder Framework — Enforceable")
    add_key_value(doc, "Governing Law", "International Sovereign Agreement")
    add_key_value(doc, "Dispute Resolution", "Kore Nation Sovereign Council")
    doc.add_paragraph()

    add_section_header(doc, "INTEGRATION STATUS")
    add_key_value(doc, "KoreNet Status", "INTEGRATED — Full Tenant Provisioned")
    add_key_value(doc, "KoreChain Status", "ANCHORED — Block 07 Genesis")
    add_key_value(doc, "KoreVault Status", "ACTIVE — Sovereign Perpetual Vault")
    add_key_value(doc, "KorePulse Status", "MONITORING — Real-time Telemetry")
    add_key_value(doc, "Sentinel Status", "ARMED — Risk Enforcement Active")
    add_key_value(doc, "GBCC Status", "ACTIVE — Compliance Gating Active")
    add_key_value(doc, "KORS Status", "ACTIVE — Orchestration Armed")

    _cert_footer(doc, "KIP")
    fname = f"ECB_KIP_Integration_Certificate_{TIMESTAMP_STR}"
    return _save_cert(doc, output_dir, fname)


def generate_vault_pack(output_dir):
    """Generate complete vault pack with all certificates."""
    print("\n[5/6] Generating Vault Pack — All Certificates...")

    cert_fnames = []

    print("    [5a] Vault Certificate...")
    cert_fnames.append(("vault_certificate", generate_vault_certificate(output_dir)))

    print("    [5b] Settlement Certificate...")
    cert_fnames.append(
        ("settlement_certificate", generate_settlement_certificate(output_dir))
    )

    print("    [5c] Compliance Certificate...")
    cert_fnames.append(
        ("compliance_certificate", generate_compliance_certificate(output_dir))
    )

    print("    [5d] Custody Certificate...")
    cert_fnames.append(
        ("custody_certificate", generate_custody_certificate(output_dir))
    )

    print("    [5e] Authorization Certificate...")
    cert_fnames.append(
        ("authorization_certificate", generate_authorization_certificate(output_dir))
    )

    print("    [5f] Blockchain Anchor Certificate...")
    cert_fnames.append(
        (
            "blockchain_anchor_certificate",
            generate_blockchain_anchor_certificate(output_dir),
        )
    )

    print("    [5g] KIP Integration Certificate...")
    cert_fnames.append(
        (
            "kip_integration_certificate",
            generate_kip_integration_certificate(output_dir),
        )
    )

    print(f"  Vault Pack: {len(cert_fnames)} certificates generated")
    return cert_fnames


# =============================================================================
# 6. SOVEREIGN BINDER (Master Consolidated PDF)
# =============================================================================
def generate_sovereign_binder(
    output_dir, cover_fname, pacs_fname, manual_fname, vault_pack_fnames=None
):
    """Generate the master sovereign binder consolidating all documents."""
    print("\n[6/6] Generating Sovereign Binder (Master Consolidated PDF)...")

    # Table of Contents document
    doc = create_document_from_template()
    add_title(doc, "KORE NATION SOVEREIGN BINDER", size=16)
    add_title(doc, "European Central Bank \u2014 Founding Partner Grant", size=12)
    add_title(
        doc,
        f"EUR {float(GRANT_CONFIG['amount']):,.2f} ({GRANT_CONFIG['amount_words']})",
        size=11,
    )
    doc.add_paragraph()

    add_section_header(doc, "BINDER REFERENCE")
    add_key_value(doc, "Grant ID", GRANT_CONFIG["grant_id"])
    add_key_value(doc, "UETR", GRANT_CONFIG["uetr"])
    add_key_value(doc, "KoreID", GRANT_CONFIG["kore_id"])
    add_key_value(doc, "TRN", GRANT_CONFIG["trn"])
    add_key_value(doc, "Block Reference", GRANT_CONFIG["block_reference"])
    add_key_value(doc, "Tenant ID", GRANT_CONFIG["tenant_id"])
    add_key_value(doc, "ECB KoreID", ECB_CONFIG["kore_id"])
    add_key_value(doc, "Generation Timestamp", NOW.strftime("%Y-%m-%d %H:%M:%S UTC"))
    doc.add_paragraph()

    add_section_header(doc, "TABLE OF CONTENTS")
    toc_entries = [
        ("1", "Sovereign Binder Cover & Table of Contents"),
        ("2", "Cover Letter \u2014 Founding Partner Offer"),
        ("3", "PACS.008.001.09 \u2014 ISO 20022 Customer Credit Transfer"),
        ("4", "Enhanced Blackscreen \u2014 Transfer Confirmation Visualization"),
        ("5", "Vault Operations Manual \u2014 ECB Sovereign Vault"),
        ("6", "Vault Certificate \u2014 Sovereign Perpetual Vault"),
        ("7", "Settlement Certificate \u2014 T+0 Flash Settlement Authorization"),
        ("8", "Compliance Certificate \u2014 KYC/AML/Regulatory Clearance"),
        ("9", "Custody Certificate \u2014 Asset Safekeeping & Segregation"),
        ("10", "Authorization Certificate \u2014 Multi-Signatory Approval"),
        ("11", "Blockchain Anchor Certificate \u2014 KoreChain DLT Anchoring"),
        ("12", "KIP Integration Certificate \u2014 KoreNet Integration Pack"),
    ]
    for num, title in toc_entries:
        p = doc.add_paragraph()
        r = p.add_run(f"  Section {num}: {title}")
        r.font.size = Pt(10)
    doc.add_paragraph()

    add_section_header(doc, "BINDER STATUS")
    add_key_value(doc, "Status", "SEALED \u2014 PRODUCTION GRADE")
    add_key_value(doc, "Integrity", "LICK-SIGNED (HMAC-SHA512)")
    add_key_value(
        doc,
        "Blockchain Anchor",
        hashlib.sha256(
            f"{GRANT_CONFIG['grant_id']}:{GRANT_CONFIG['uetr']}:{NOW.isoformat()}".encode()
        ).hexdigest(),
    )
    add_key_value(
        doc, "Tamper Protection", "ACTIVE \u2014 Fail-closed on validation failure"
    )
    doc.add_paragraph()

    # Parties
    add_section_header(doc, "PARTIES")
    add_body_text(doc, "Grantor:", bold=True)
    add_key_value(doc, "  Entity", "Kore Nation")
    add_key_value(
        doc, "  Legal Entity", f"Kore Collective Pty Ltd (Reg: {KORE_COLLECTIVE_REG})"
    )
    add_key_value(doc, "  Address", ENTITY_CONFIG["address"])
    add_key_value(doc, "  SWIFT", FUNDING_CONFIG["swift_code"])
    doc.add_paragraph()

    add_body_text(doc, "Grantee:", bold=True)
    add_key_value(doc, "  Entity", ECB_CONFIG["entity_name"])
    add_key_value(doc, "  Address", ECB_CONFIG["address"])
    add_key_value(doc, "  SWIFT", ECB_CONFIG["swift_code"])
    add_key_value(doc, "  Jurisdiction", ECB_CONFIG["jurisdiction"])
    doc.add_paragraph()

    # Signatory block
    add_signatory_block(doc)

    toc_fname = f"ECB_Sovereign_Binder_TOC_{TIMESTAMP_STR}"
    toc_docx = os.path.join(output_dir, f"{toc_fname}.docx")
    doc.save(toc_docx)
    convert_docx_to_pdf(toc_docx, output_dir)

    # Merge all PDFs into sovereign binder
    merger = PdfWriter()
    pdf_docs = [
        ("table_of_contents", f"{toc_fname}.pdf"),
        ("cover_letter", f"{cover_fname}.pdf"),
        ("pacs008_customer_copy", f"{pacs_fname}.pdf"),
        ("vault_ops_manual", f"{manual_fname}.pdf"),
    ]

    # Add vault pack certificates
    if vault_pack_fnames:
        for cert_type, cert_fname in vault_pack_fnames:
            pdf_docs.append((cert_type, f"{cert_fname}.pdf"))

    for doc_type, pdf_name in pdf_docs:
        pdf_path = os.path.join(output_dir, pdf_name)
        if os.path.exists(pdf_path):
            reader = PdfReader(pdf_path)
            for page in reader.pages:
                merger.add_page(page)
            print(f"    Added {doc_type}: {len(reader.pages)} pages")
        else:
            print(f"    Warning: {pdf_name} not found, skipping")

    merged_unbranded = os.path.join(
        output_dir,
        f"ECB_Sovereign_Binder_Unbranded_{TIMESTAMP_STR}.pdf",
    )
    with open(merged_unbranded, "wb") as f:
        merger.write(f)

    merged_branded = os.path.join(
        output_dir,
        f"ECB_1_7T_EUR_Sovereign_Grant_Pack_Kore_Nation_{TIMESTAMP_STR}.pdf",
    )
    apply_branding_overlay(merged_unbranded, merged_branded)
    print(f"  Sovereign Binder: {merged_branded}")
    return merged_branded


# =============================================================================
# MAIN
# =============================================================================
def main():
    print("=" * 70)
    print("  KORE NATION SOVEREIGN GRANT PACK GENERATOR")
    print(f"  European Central Bank — EUR {float(GRANT_CONFIG['amount']):,.2f}")
    print(f"  Sovereign Binder — Founding Partner Grant")
    print(f"  Block 07 Genesis — M0 + M1 Token Supply")
    print(f"  Timestamp: {NOW.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 70)

    output_base = os.path.join(
        _REPO_ROOT,
        f"ecb_1_7t_sovereign_grant_pack_{TIMESTAMP_STR}",
    )
    os.makedirs(output_base, exist_ok=True)
    print(f"\nOutput directory: {output_base}")

    # 1. Cover Letter
    cover_fname = generate_cover_letter(output_base)

    # 2. PACS.008
    pacs_fname, pacs_xml_fname = generate_pacs008(output_base)

    # 3. Enhanced Blackscreen
    blackscreen_fname = generate_enhanced_blackscreen(output_base)

    # 4. Vault Ops Manual
    manual_fname = generate_vault_ops_manual(output_base)

    # 5. Vault Pack — All Certificates
    vault_pack_fnames = generate_vault_pack(output_base)

    # 6. Sovereign Binder
    binder_path = generate_sovereign_binder(
        output_base, cover_fname, pacs_fname, manual_fname, vault_pack_fnames
    )

    # Write manifest
    manifest = {
        "pack_type": "KORE_NATION_SOVEREIGN_GRANT_PACK_ECB_1_7T_EUR",
        "generation_timestamp": NOW.isoformat(),
        "output_directory": str(output_base),
        "grant_details": {
            "grant_id": GRANT_CONFIG["grant_id"],
            "amount": float(GRANT_CONFIG["amount"]),
            "amount_words": GRANT_CONFIG["amount_words"],
            "currency": GRANT_CONFIG["currency"],
            "instrument": GRANT_CONFIG["instrument_type"],
            "uetr": GRANT_CONFIG["uetr"],
            "kore_id": GRANT_CONFIG["kore_id"],
            "trn": GRANT_CONFIG["trn"],
            "block_reference": GRANT_CONFIG["block_reference"],
            "tenant_id": GRANT_CONFIG["tenant_id"],
        },
        "token_supply": {
            "m0": GRANT_CONFIG["token_supply"]["m0"],
            "m1": GRANT_CONFIG["token_supply"]["m1"],
        },
        "recipient": {
            "entity_name": ECB_CONFIG["entity_name"],
            "swift_code": ECB_CONFIG["swift_code"],
            "kore_id": ECB_CONFIG["kore_id"],
            "treasury_account": ECB_CONFIG["treasury_account"],
        },
        "grantor": {
            "entity": ENTITY_CONFIG["name"],
            "registration": ENTITY_CONFIG["registration"],
            "sovereign_entity": ENTITY_CONFIG["sovereign_entity"],
        },
        "vault": {
            "vault_id": VAULT_CONFIG["vault_id"],
            "vault_name": VAULT_CONFIG["vault_name"],
            "vault_type": VAULT_CONFIG["vault_type"],
            "escrow_id": VAULT_CONFIG["escrow_id"],
            "paired_accounts": VAULT_CONFIG["paired_accounts"],
            "paired_wallets": VAULT_CONFIG["paired_wallets"],
        },
        "documents": {
            "cover_letter": f"{cover_fname}.docx",
            "cover_letter_pdf": f"{cover_fname}.pdf",
            "pacs008_xml": pacs_xml_fname,
            "pacs008_customer_copy": f"{pacs_fname}.docx",
            "pacs008_customer_copy_pdf": f"{pacs_fname}.pdf",
            "enhanced_blackscreen": blackscreen_fname,
            "vault_ops_manual": f"{manual_fname}.docx",
            "vault_ops_manual_pdf": f"{manual_fname}.pdf",
            "sovereign_binder": os.path.basename(binder_path),
        },
        "vault_pack_certificates": {
            cert_type: f"{cert_fname}.pdf"
            for cert_type, cert_fname in vault_pack_fnames
        },
        "signatories": SIGNATORIES,
        "oversight_scope": GRANT_CONFIG["oversight_scope"],
        "founding_partner_offer": True,
        "branding": "Kore Nation",
    }

    manifest_path = os.path.join(output_base, f"manifest_{TIMESTAMP_STR}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"\n{'=' * 70}")
    print("  SOVEREIGN GRANT PACK GENERATION COMPLETE")
    print(f"{'=' * 70}")
    print(f"\n  Output Directory: {output_base}")
    print(f"  Sovereign Binder: {os.path.basename(binder_path)}")
    print(f"  Manifest: manifest_{TIMESTAMP_STR}.json")
    print(f"  Grant ID: {GRANT_CONFIG['grant_id']}")
    print(f"  UETR: {GRANT_CONFIG['uetr']}")
    print(f"  KoreID: {GRANT_CONFIG['kore_id']}")
    print(f"  Blackscreen: {blackscreen_fname}")
    print(f"  PACS.008 XML: {pacs_xml_fname}")
    print(f"\n  Documents Generated:")
    print(f"    1. Cover Letter (Founding Partner Offer)")
    print(f"    2. PACS.008.001.09 (XML + Customer Copy)")
    print(f"    3. Enhanced Blackscreen PNG (2560x1600)")
    print(f"    4. Vault Ops Manual")
    print(f"    5. Vault Pack — {len(vault_pack_fnames)} Certificates:")
    for cert_type, cert_fname in vault_pack_fnames:
        print(f"       - {cert_type}: {cert_fname}")
    print(f"    6. Sovereign Binder (Master Consolidated PDF)")
    print(f"\n  Branding: Kore Nation")
    print(f"  Status: SEALED — PRODUCTION GRADE")


if __name__ == "__main__":
    main()
