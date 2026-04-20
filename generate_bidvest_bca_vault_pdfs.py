#!/usr/bin/env python3
"""
Generate Comprehensive Vault PDF Documentation for Bidvest Bank and BCA (Bank Central Asia).

Produces ONE consolidated PDF per vault containing all sections:
- Surety Bond Certificate (500B ZAR equivalent in local currency)
- Bank Issued Certificate
- KoreNation Certificate with Crest and Seal
- Vault Summary (including location and access details)
- Basic Ops Handbook
- Black Screen (CoreLedger terminal view)
- Official Customer Copy PACS.008 with barcode

All documents are Kore Nation branded.
"""

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape

from dateutil.relativedelta import relativedelta
from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.flowables import HRFlowable

try:
    import qrcode
except ImportError:
    qrcode = None
    logging.warning(
        "qrcode package not installed - QR codes will render as blank space"
    )

try:
    import barcode
    from barcode.writer import ImageWriter
except ImportError:
    barcode = None
    logging.warning(
        "python-barcode package not installed - barcodes will render as blank space"
    )

# --- Constants ----------------------------------------------------------------

TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
TS_DISPLAY = TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")
TS_DATE = TIMESTAMP.strftime("%B %d, %Y")

KORE_REG = "2020/118214/07"
KORE_BLUE = HexColor("#003366")
KORE_GOLD = HexColor("#D4AF37")
KORE_GREEN = HexColor("#00A676")

# --- Branding Asset Paths -----------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(SCRIPT_DIR, "assets", "branding")
CREST_PATH = os.path.join(ASSETS_DIR, "korenation_crest.png")
LOGO_PATH = os.path.join(ASSETS_DIR, "korelation_logo.png")
SEAL_PATH = os.path.join(ASSETS_DIR, "korenation_seal.png")
STAMP_PATH = os.path.join(ASSETS_DIR, "kore_collective_stamp.png")

OUTPUT_DIR = os.path.join(os.getcwd(), f"bidvest_bca_vault_documents_{TS_STR}")

SINGLE_POINT_OF_CONTACT = {
    "name": "Bryan Wayne Maiden",
    "title": "Governor & Primary Signatory",
    "organization": "Kore Collective Pty Ltd",
    "email": "bryan@korenet.cloud",
}


# --- Bank Configurations -----------------------------------------------------

BANK_CONFIGS = {
    "BIDVEST": {
        "bank_name": "Bidvest Bank Limited",
        "short_name": "Bidvest Bank",
        "swift_code": "BIDVZAJJ",
        "branch_code": "462005",
        "branch_name": "Bidvest Bank Corporate Centre",
        "bank_address": "Bidvest House, 18 Crescent Drive, Melrose Arch, Johannesburg, 2196, South Africa",
        "brand_color": "#003366",
        "brand_color_secondary": "#0055A4",
        "currency": "ZAR",
        "country": "South Africa",
        "country_code": "ZA",
        "vault_id": f"BIDVEST-SOVEREIGN-PERPETUAL-{TIMESTAMP.strftime('%Y%m%d')}",
        "account_number": "4620050918273",
        "surety_amount_local": 500_000_000_000.00,
        "surety_currency": "ZAR",
        "surety_amount_usd_equiv": 27_500_000_000.00,
        "vault_capacity": 500_000_000_000.00,
        "vault_location": "Bidvest Bank Sovereign Vault Cluster, Melrose Arch Data Centre, Johannesburg, South Africa",
        "vault_access_portal": "https://vault.korenet.cloud/bidvest",
        "regulatory_authority": "South African Reserve Bank (SARB)",
        "compliance_authority": "Financial Intelligence Centre (FIC)",
        "relationship_manager": {
            "name": "Johan van der Merwe",
            "title": "Senior Relationship Manager",
            "department": "Corporate and Investment Banking",
            "email": "johan.vandermerwe@bidvestbank.co.za",
            "phone": "+27 11 407 3156",
        },
        "bank_officer": {
            "name": "Ayanda Zulu",
            "title": "Treasury Operations Manager",
            "department": "Corporate Treasury Services",
            "email": "ayanda.zulu@bidvestbank.co.za",
            "phone": "+27 11 407 3278",
        },
        "compliance_officer": {
            "name": "Francois du Toit",
            "title": "Senior Compliance Officer",
            "department": "Financial Crime and Compliance",
            "email": "francois.dutoit@bidvestbank.co.za",
            "phone": "+27 11 407 3389",
        },
        "escrows": [
            {
                "escrow_id": f"ESC-BIDVEST-001-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Sovereign Surety Escrow",
                "amount": 500_000_000_000.00,
                "currency": "ZAR",
                "status": "ACTIVE",
                "beneficiary": "Kore Collective Pty Ltd",
            },
        ],
        "paired_accounts": [
            {
                "account_number": "4620050918273",
                "type": "Commercial Treasury",
                "swift": "BIDVZAJJ",
                "status": "ACTIVE",
            },
            {
                "account_number": "1053597150",
                "type": "Operational (Capitec)",
                "swift": "CABLZAJJ",
                "status": "ACTIVE",
            },
        ],
        "paired_wallets": [
            {
                "wallet_id": "BIDVEST-BTC-COLD-001",
                "type": "BTC Cold Storage",
                "status": "ACTIVE",
            },
            {
                "wallet_id": "BIDVEST-ETH-HOT-001",
                "type": "ETH Hot Wallet",
                "status": "ACTIVE",
            },
            {
                "wallet_id": "BIDVEST-USDT-TRC20-001",
                "type": "USDT TRC-20",
                "status": "ACTIVE",
            },
        ],
        "paired_cards": [
            {
                "card_ref": "KC-BIDVEST-PLAT-001",
                "type": "Platinum Corporate",
                "status": "ACTIVE",
            },
        ],
        "pacs008_debtor_agent_bic": "BIDVZAJJ",
        "pacs008_creditor_name": "Kore Collective Pty Ltd",
        "pacs008_creditor_account": "4620050918273",
        "pacs008_amount": 500_000_000_000.00,
    },
    "BCA": {
        "bank_name": "Bank Central Asia (BCA)",
        "short_name": "BCA",
        "swift_code": "CENAIDJA",
        "branch_code": "0140",
        "branch_name": "BCA KCU Jakarta Pusat",
        "bank_address": "Menara BCA, Grand Indonesia, Jl. M.H. Thamrin No. 1, Jakarta 10310, Indonesia",
        "brand_color": "#003DA5",
        "brand_color_secondary": "#0066CC",
        "currency": "IDR",
        "country": "Indonesia",
        "country_code": "ID",
        "vault_id": f"BCA-SOVEREIGN-PERPETUAL-{TIMESTAMP.strftime('%Y%m%d')}",
        "account_number": "0140827364519",
        "surety_amount_local": 8_850_000_000_000_000.00,
        "surety_currency": "IDR",
        "surety_amount_usd_equiv": 27_500_000_000.00,
        "vault_capacity": 8_850_000_000_000_000.00,
        "vault_location": "BCA Sovereign Vault Cluster, BCA Tower Data Centre, Jakarta, Indonesia",
        "vault_access_portal": "https://vault.korenet.cloud/bca",
        "regulatory_authority": "Bank Indonesia (BI)",
        "compliance_authority": "Otoritas Jasa Keuangan (OJK)",
        "relationship_manager": {
            "name": "Adi Kurniawan",
            "title": "Senior Relationship Manager",
            "department": "Corporate & Transaction Banking",
            "email": "adi.kurniawan@bca.co.id",
            "phone": "+62 21 2358 8000",
        },
        "bank_officer": {
            "name": "Siti Rahayu",
            "title": "Treasury Operations Manager",
            "department": "Treasury & Global Markets",
            "email": "siti.rahayu@bca.co.id",
            "phone": "+62 21 2358 8100",
        },
        "compliance_officer": {
            "name": "Budi Santoso",
            "title": "Senior Compliance Officer",
            "department": "Financial Crime & Compliance",
            "email": "budi.santoso@bca.co.id",
            "phone": "+62 21 2358 8200",
        },
        "escrows": [
            {
                "escrow_id": f"ESC-BCA-001-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Sovereign Surety Escrow",
                "amount": 8_850_000_000_000_000.00,
                "currency": "IDR",
                "status": "ACTIVE",
                "beneficiary": "Kore Collective Pty Ltd",
            },
        ],
        "paired_accounts": [
            {
                "account_number": "0140827364519",
                "type": "Commercial Treasury",
                "swift": "CENAIDJA",
                "status": "ACTIVE",
            },
            {
                "account_number": "1053597150",
                "type": "Operational (Capitec)",
                "swift": "CABLZAJJ",
                "status": "ACTIVE",
            },
        ],
        "paired_wallets": [
            {
                "wallet_id": "BCA-BTC-COLD-001",
                "type": "BTC Cold Storage",
                "status": "ACTIVE",
            },
            {
                "wallet_id": "BCA-ETH-HOT-001",
                "type": "ETH Hot Wallet",
                "status": "ACTIVE",
            },
            {
                "wallet_id": "BCA-USDT-TRC20-001",
                "type": "USDT TRC-20",
                "status": "ACTIVE",
            },
        ],
        "paired_cards": [
            {
                "card_ref": "KC-BCA-PLAT-001",
                "type": "Platinum Corporate",
                "status": "ACTIVE",
            },
        ],
        "pacs008_debtor_agent_bic": "CENAIDJA",
        "pacs008_creditor_name": "Kore Collective Pty Ltd",
        "pacs008_creditor_account": "0140827364519",
        "pacs008_amount": 8_850_000_000_000_000.00,
    },
    "ABSA": {
        "bank_name": "Absa Bank Limited",
        "short_name": "Absa",
        "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "branch_name": "Absa Towers Main",
        "bank_address": "Absa Towers, 160 Main Street, Johannesburg, 2001, South Africa",
        "brand_color": "#AF0038",
        "brand_color_secondary": "#DC0032",
        "currency": "ZAR",
        "country": "South Africa",
        "country_code": "ZA",
        "vault_id": f"ABSA-SOVEREIGN-PERPETUAL-{TIMESTAMP.strftime('%Y%m%d')}",
        "account_number": "6320051847362",
        "surety_amount_local": 500_000_000_000.00,
        "surety_currency": "ZAR",
        "surety_amount_usd_equiv": 27_500_000_000.00,
        "surety_amount_zar": 500_000_000_000.00,
        "vault_capacity": 500_000_000_000.00,
        "vault_location": "Absa Sovereign Vault Cluster, Absa Towers Data Centre, Johannesburg, South Africa",
        "vault_access_portal": "https://vault.korenet.cloud/absa",
        "regulatory_authority": "South African Reserve Bank (SARB)",
        "compliance_authority": "Financial Intelligence Centre (FIC)",
        "relationship_manager": {
            "name": "Thabo Mokoena",
            "title": "Senior Relationship Manager",
            "department": "Corporate and Investment Banking",
            "email": "thabo.mokoena@absa.co.za",
            "phone": "+27 11 350 4000",
        },
        "bank_officer": {
            "name": "Lerato Ndlovu",
            "title": "Treasury Operations Manager",
            "department": "Corporate Treasury Services",
            "email": "lerato.ndlovu@absa.co.za",
            "phone": "+27 11 350 4100",
        },
        "compliance_officer": {
            "name": "Pieter van Wyk",
            "title": "Senior Compliance Officer",
            "department": "Financial Crime and Compliance",
            "email": "pieter.vanwyk@absa.co.za",
            "phone": "+27 11 350 4200",
        },
        "escrows": [
            {
                "escrow_id": f"ESC-ABSA-001-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Sovereign Surety Escrow",
                "amount": 500_000_000_000.00,
                "currency": "ZAR",
                "status": "ACTIVE",
                "beneficiary": "Kore Collective Pty Ltd",
            },
        ],
        "paired_accounts": [
            {
                "account_number": "6320051847362",
                "type": "Commercial Treasury",
                "swift": "ABSAZAJJ",
                "status": "ACTIVE",
            },
            {
                "account_number": "1053597150",
                "type": "Operational (Capitec)",
                "swift": "CABLZAJJ",
                "status": "ACTIVE",
            },
        ],
        "paired_wallets": [
            {
                "wallet_id": "ABSA-BTC-COLD-001",
                "type": "BTC Cold Storage",
                "status": "ACTIVE",
            },
            {
                "wallet_id": "ABSA-ETH-HOT-001",
                "type": "ETH Hot Wallet",
                "status": "ACTIVE",
            },
            {
                "wallet_id": "ABSA-USDT-TRC20-001",
                "type": "USDT TRC-20",
                "status": "ACTIVE",
            },
        ],
        "paired_cards": [
            {
                "card_ref": "KC-ABSA-PLAT-001",
                "type": "Platinum Corporate",
                "status": "ACTIVE",
            },
        ],
        "pacs008_debtor_agent_bic": "ABSAZAJJ",
        "pacs008_creditor_name": "Kore Collective Pty Ltd",
        "pacs008_creditor_account": "6320051847362",
        "pacs008_amount": 500_000_000_000.00,
        "bonds": [
            {
                "bond_id": f"BOND-ABSA-001-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Sovereign Infrastructure Bond",
                "face_value": 100_000_000_000.00,
                "coupon_rate": "8.50%",
                "maturity": "Perpetual (Callable after 10 years)",
                "issue_date": TS_DATE,
                "currency": "ZAR",
                "status": "ISSUED AND ACTIVE",
                "isin": f"ZAE000{int(hashlib.md5('ABSA-BOND-001'.encode()).hexdigest(), 16) % 100000:05d}9",
                "listing": "Johannesburg Stock Exchange (JSE)",
            },
            {
                "bond_id": f"BOND-ABSA-002-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Green Sovereign Bond",
                "face_value": 50_000_000_000.00,
                "coupon_rate": "7.75%",
                "maturity": "20 Years",
                "issue_date": TS_DATE,
                "currency": "ZAR",
                "status": "ISSUED AND ACTIVE",
                "isin": f"ZAE000{int(hashlib.md5('ABSA-BOND-002'.encode()).hexdigest(), 16) % 100000:05d}7",
                "listing": "Johannesburg Stock Exchange (JSE)",
            },
            {
                "bond_id": f"BOND-ABSA-003-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Kore Nation Trade Finance Bond",
                "face_value": 75_000_000_000.00,
                "coupon_rate": "9.00%",
                "maturity": "15 Years",
                "issue_date": TS_DATE,
                "currency": "ZAR",
                "status": "ISSUED AND ACTIVE",
                "isin": f"ZAE000{int(hashlib.md5('ABSA-BOND-003'.encode()).hexdigest(), 16) % 100000:05d}5",
                "listing": "Johannesburg Stock Exchange (JSE)",
            },
        ],
        "ncds": [
            {
                "ncd_id": f"NCD-ABSA-001-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Fixed Rate NCD",
                "face_value": 25_000_000_000.00,
                "interest_rate": "10.25%",
                "term": "12 Months",
                "issue_date": TS_DATE,
                "maturity_date": (TIMESTAMP + relativedelta(months=12)).strftime(
                    "%B %d, %Y"
                ),
                "currency": "ZAR",
                "status": "ISSUED AND ACTIVE",
            },
            {
                "ncd_id": f"NCD-ABSA-002-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Floating Rate NCD (JIBAR + 250bps)",
                "face_value": 50_000_000_000.00,
                "interest_rate": "JIBAR + 2.50%",
                "term": "36 Months",
                "issue_date": TS_DATE,
                "maturity_date": (TIMESTAMP + relativedelta(months=36)).strftime(
                    "%B %d, %Y"
                ),
                "currency": "ZAR",
                "status": "ISSUED AND ACTIVE",
            },
            {
                "ncd_id": f"NCD-ABSA-003-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Senior Unsecured NCD",
                "face_value": 25_000_000_000.00,
                "interest_rate": "9.75%",
                "term": "24 Months",
                "issue_date": TS_DATE,
                "maturity_date": (TIMESTAMP + relativedelta(months=24)).strftime(
                    "%B %d, %Y"
                ),
                "currency": "ZAR",
                "status": "ISSUED AND ACTIVE",
            },
        ],
    },
}


# --- Helper Functions ---------------------------------------------------------


def ensure_output_dir(bank_key):
    """Create output directory for bank documents."""
    bank_dir = os.path.join(OUTPUT_DIR, bank_key)
    os.makedirs(bank_dir, exist_ok=True)
    return bank_dir


def gen_uuid_short():
    return uuid.uuid4().hex[:8].upper()


def gen_cert_hash(data_str):
    return hashlib.sha256(data_str.encode()).hexdigest()


def fmt_amount(amount, currency):
    """Format large amounts with commas."""
    return f"{currency} {amount:,.2f}"


def generate_qr_image(data_str, size=1.5 * inch):
    """Generate a QR code as a ReportLab Image flowable."""
    if qrcode is None:
        return Spacer(1, size)
    qr_obj = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr_obj.add_data(data_str)
    qr_obj.make(fit=True)
    img = qr_obj.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return Image(buf, width=size, height=size)


def generate_barcode_image(data_str, width=4 * inch, height=0.8 * inch):
    """Generate a Code128 barcode as a ReportLab Image flowable."""
    if barcode is None:
        return Spacer(1, height)
    code128 = barcode.get_barcode_class("code128")
    buf = BytesIO()
    writer = ImageWriter()
    writer.set_options(
        {"module_width": 0.25, "module_height": 8, "quiet_zone": 2, "font_size": 8}
    )
    bc = code128(data_str, writer=writer)
    bc.write(buf)
    buf.seek(0)
    return Image(buf, width=width, height=height)


# --- Paragraph styles for table cell word-wrap --------------------------------

_CELL_STYLE = ParagraphStyle("CellWrap", fontSize=8, fontName="Helvetica", leading=10)
_CELL_STYLE_BOLD = ParagraphStyle(
    "CellWrapBold", fontSize=8, fontName="Helvetica-Bold", leading=10, textColor=white
)
_CELL_STYLE_MULTI = ParagraphStyle(
    "CellMulti", fontSize=8, fontName="Helvetica", leading=10
)
_CELL_STYLE_MULTI_BOLD = ParagraphStyle(
    "CellMultiBold", fontSize=8, fontName="Helvetica-Bold", leading=10, textColor=white
)


def get_styles():
    """Create standardised Kore Nation styles."""
    styles = getSampleStyleSheet()

    custom = {}
    custom["Title"] = ParagraphStyle(
        "KNTitle",
        parent=styles["Title"],
        fontSize=22,
        textColor=KORE_BLUE,
        alignment=TA_CENTER,
        spaceAfter=12,
        fontName="Helvetica-Bold",
    )
    custom["Subtitle"] = ParagraphStyle(
        "KNSubtitle",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=KORE_GOLD,
        alignment=TA_CENTER,
        spaceAfter=10,
        fontName="Helvetica-Bold",
    )
    custom["H2"] = ParagraphStyle(
        "KNH2",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=KORE_BLUE,
        alignment=TA_LEFT,
        spaceAfter=8,
        spaceBefore=12,
        fontName="Helvetica-Bold",
    )
    custom["H3"] = ParagraphStyle(
        "KNH3",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=HexColor("#374151"),
        alignment=TA_LEFT,
        spaceAfter=6,
        spaceBefore=8,
        fontName="Helvetica-Bold",
    )
    custom["Body"] = ParagraphStyle(
        "KNBody",
        parent=styles["Normal"],
        fontSize=10,
        textColor=black,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
        fontName="Helvetica",
    )
    custom["BodyCenter"] = ParagraphStyle(
        "KNBodyCenter",
        parent=styles["Normal"],
        fontSize=10,
        textColor=black,
        alignment=TA_CENTER,
        spaceAfter=6,
        fontName="Helvetica",
    )
    custom["Small"] = ParagraphStyle(
        "KNSmall",
        parent=styles["Normal"],
        fontSize=8,
        textColor=HexColor("#666666"),
        alignment=TA_LEFT,
        spaceAfter=4,
        fontName="Helvetica",
    )
    custom["Cert"] = ParagraphStyle(
        "KNCert",
        parent=styles["Normal"],
        fontSize=12,
        textColor=black,
        alignment=TA_CENTER,
        spaceAfter=10,
        fontName="Helvetica",
    )
    return custom


# --- Page Decorators ----------------------------------------------------------


def kore_nation_header_footer(canvas_obj, doc, bank_config=None, doc_title=""):
    """Draw Kore Nation branded header and footer on every page with real branding assets."""
    c = canvas_obj
    w, h = A4
    c.saveState()

    # Header bar
    c.setFillColor(KORE_BLUE)
    c.rect(0, h - 26 * mm, w, 26 * mm, stroke=0, fill=1)

    # Gold accent line
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.line(0, h - 26 * mm, w, h - 26 * mm)

    # Draw real crest images in header (left and right)
    crest_h = 18 * mm
    crest_w = crest_h * (519 / 567)  # maintain aspect ratio
    if os.path.exists(CREST_PATH):
        c.drawImage(
            CREST_PATH, 6 * mm, h - 24 * mm, width=crest_w, height=crest_h, mask="auto"
        )
        c.drawImage(
            CREST_PATH,
            w - 6 * mm - crest_w,
            h - 24 * mm,
            width=crest_w,
            height=crest_h,
            mask="auto",
        )

    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(w / 2, h - 10 * mm, "KORE NATION")

    c.setFont("Helvetica", 8)
    c.drawCentredString(
        w / 2,
        h - 16 * mm,
        "Sovereign Financial Infrastructure  |  Kore Collective Pty Ltd",
    )

    c.setFont("Helvetica", 7)
    c.drawCentredString(
        w / 2,
        h - 21 * mm,
        f"Registration: {KORE_REG}  |  Shaping the Character of Africa",
    )

    # Footer bar
    c.setFillColor(KORE_GREEN)
    c.rect(0, 0, w, 14 * mm, stroke=0, fill=1)

    # Draw real seal in footer
    seal_h = 10 * mm
    seal_w = seal_h * (469 / 496)
    if os.path.exists(SEAL_PATH):
        c.drawImage(SEAL_PATH, 6 * mm, 2 * mm, width=seal_w, height=seal_h, mask="auto")

    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 7)
    c.drawString(18 * mm, 8.5 * mm, "KORE NATION  |  CONFIDENTIAL")

    c.setFont("Helvetica", 7)
    c.drawCentredString(w / 2, 8.5 * mm, f"{doc_title}")

    c.drawRightString(w - 10 * mm, 8.5 * mm, f"Page {doc.page}")

    c.setFont("Helvetica", 6)
    c.drawCentredString(
        w / 2, 3.5 * mm, f"Generated: {TS_DISPLAY}  |  KORE NATION SEAL VERIFIED"
    )

    # --- Kore Collective Signed & Dated Stamp (every page) ---
    _draw_kc_stamp(c, 10 * mm, 16 * mm)

    # --- Watermark: faint KoreLation logo centered on page ---
    if os.path.exists(LOGO_PATH):
        c.saveState()
        c.setFillAlpha(0.04)
        wm_w = 120 * mm
        wm_h = wm_w * (419 / 420)
        c.drawImage(
            LOGO_PATH,
            (w - wm_w) / 2,
            (h - wm_h) / 2,
            width=wm_w,
            height=wm_h,
            mask="auto",
        )
        c.restoreState()

    c.restoreState()


def _draw_kc_stamp(c, x, y):
    """Draw the real Kore Collective stamp image at (x, y) with date overlay."""
    if not os.path.exists(STAMP_PATH):
        return
    c.saveState()
    # Stamp image is 293x138 pixels; render at a reasonable size above the footer
    stamp_w = 48 * mm
    stamp_h = stamp_w * (138 / 293)  # maintain aspect ratio
    c.drawImage(STAMP_PATH, x, y, width=stamp_w, height=stamp_h, mask="auto")
    # Draw the date just above the "Date:" line on the bottom-left of the stamp
    c.setFillColor(HexColor("#1a3055"))  # match stamp's dark blue text
    c.setFont("Helvetica", 5.5)
    c.drawString(x + 4.5 * mm, y + 4.2 * mm, TS_DATE)
    c.restoreState()


def _draw_crest_inline(c, x, y, img_h):
    """Draw the real KoreNation crest image centered at (x, y)."""
    img_w = img_h * (519 / 567)
    if os.path.exists(CREST_PATH):
        c.drawImage(
            CREST_PATH,
            x - img_w / 2,
            y - img_h / 2,
            width=img_w,
            height=img_h,
            mask="auto",
        )


def _draw_seal_inline(c, x, y, img_h):
    """Draw the real KoreNation seal image centered at (x, y)."""
    img_w = img_h * (469 / 496)
    if os.path.exists(SEAL_PATH):
        c.drawImage(
            SEAL_PATH,
            x - img_w / 2,
            y - img_h / 2,
            width=img_w,
            height=img_h,
            mask="auto",
        )


# --- Table Helpers (word-wrap via Paragraph cells) ----------------------------


def _make_table(data, label_color=None):
    """Create a standard two-column table with word-wrap via Paragraph cells."""
    lc = label_color or KORE_BLUE
    wrapped = []
    for row in data:
        label = Paragraph(xml_escape(str(row[0])), _CELL_STYLE_BOLD)
        value = Paragraph(xml_escape(str(row[1])), _CELL_STYLE)
        wrapped.append([label, value])
    t = Table(wrapped, colWidths=[55 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), lc),
                ("TEXTCOLOR", (0, 0), (0, -1), white),
                ("GRID", (0, 0), (-1, -1), 0.5, black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def _make_multi_col_table(data, col_widths, header_color=None):
    """Create a multi-column table with word-wrap and header row styling."""
    hc = header_color or KORE_BLUE
    wrapped = []
    for i, row in enumerate(data):
        if i == 0:
            wrapped.append(
                [Paragraph(xml_escape(str(c)), _CELL_STYLE_MULTI_BOLD) for c in row]
            )
        else:
            wrapped.append(
                [Paragraph(xml_escape(str(c)), _CELL_STYLE_MULTI) for c in row]
            )
    t = Table(wrapped, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), hc),
                ("TEXTCOLOR", (0, 0), (-1, 0), white),
                ("GRID", (0, 0), (-1, -1), 0.5, black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def _section(heading_elem, *content_elems):
    """Wrap a heading and its content in KeepTogether so it stays on one page."""
    elements = [heading_elem]
    for elem in content_elems:
        elements.append(elem)
    return KeepTogether(elements)


# --- Section Builders (return story elements) ---------------------------------


def build_surety_bond_section(bank_key, bank_config, st):
    """Build Surety Bond Certificate section elements."""
    story = []

    bond_id = f"SB-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{bond_id}-{bank_config['vault_id']}-{TS_STR}")

    story.append(Paragraph("CALLABLE SURETY BOND CERTIFICATE", st["Title"]))
    story.append(
        Paragraph("Kore Nation Sovereign Financial Infrastructure", st["Subtitle"])
    )
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD, spaceAfter=10))

    # Certificate Details
    cert_data = [
        ["Bond ID:", bond_id],
        ["Issue Date:", TS_DATE],
        ["Issuer:", "Kore Nation  |  Kore Collective Pty Ltd"],
        ["Vault ID:", bank_config["vault_id"]],
        ["Bank:", bank_config["bank_name"]],
        ["SWIFT/BIC:", bank_config["swift_code"]],
        ["Status:", "ISSUED AND ACTIVE"],
    ]
    story.append(
        _section(
            Paragraph("CERTIFICATE DETAILS", st["H2"]),
            _make_table(cert_data),
            Spacer(1, 8),
        )
    )

    # Bond Specifications
    bond_data = [
        [
            "Principal Amount (Local):",
            fmt_amount(
                bank_config["surety_amount_local"], bank_config["surety_currency"]
            ),
        ],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        [
            "ZAR Equivalent:",
            fmt_amount(bank_config.get("surety_amount_zar", 500_000_000_000.00), "ZAR"),
        ],
        ["Currency:", bank_config["surety_currency"]],
        ["Bond Type:", "Callable Sovereign Surety Bond"],
        ["Call Mechanism:", "Immediately Callable on Demand"],
        ["Backing:", "Full Sovereign Vault Collateral"],
    ]
    story.append(
        _section(
            Paragraph("BOND SPECIFICATIONS", st["H2"]),
            _make_table(bond_data),
            Spacer(1, 8),
        )
    )

    # Holder's Immediate Call Right
    story.append(
        _section(
            Paragraph("HOLDER'S IMMEDIATE CALL RIGHT", st["H2"]),
            Paragraph(
                "The holder of this Surety Bond Certificate may, at any time and for any reason, demand "
                "immediate repayment of the full Principal Amount by delivering a Call Notice to the Issuer. "
                "Upon receipt of a valid Call Notice, the Issuer shall pay the full Principal Amount and any "
                "accrued interest in immediately available funds within two (2) business days.",
                st["Body"],
            ),
            Spacer(1, 6),
        )
    )

    # Assignment & Transfer
    story.append(
        _section(
            Paragraph("ASSIGNMENT, TRANSFER AND DRAWING RIGHTS", st["H2"]),
            Paragraph(
                "<b>3.1 Right to Assign and Transfer:</b> The Holder may assign or transfer this Certificate "
                "without the prior consent of the Issuer. Transfer is effected by endorsement and delivery.",
                st["Body"],
            ),
            Paragraph(
                "<b>3.2 Effect of Transfer:</b> Any transferee shall assume all rights of the original Holder, "
                "including the right to Call.",
                st["Body"],
            ),
            Paragraph(
                "<b>3.3 No Restrictions by Issuer:</b> The Issuer may not impose any restriction on the transfer "
                "or negotiation of this Certificate.",
                st["Body"],
            ),
            Spacer(1, 6),
        )
    )

    # Parties
    parties_data = [
        ["Beneficiary:", "Kore Collective Pty Ltd"],
        ["Beneficiary Reg:", KORE_REG],
        ["Counterparty / Bank:", bank_config["bank_name"]],
        ["Governing Law:", "Republic of South Africa"],
        ["Dispute Resolution:", "International Arbitration (LCIA)"],
    ]
    story.append(
        _section(
            Paragraph("PARTIES", st["H2"]), _make_table(parties_data), Spacer(1, 6)
        )
    )

    # Compliance
    compliance_items = [
        Paragraph(f"  {item}", st["Body"])
        for item in [
            "Anti-Money Laundering (AML): COMPLIANT",
            "Financial Intelligence Centre Act (FICA): COMPLIANT",
            f"{bank_config['regulatory_authority']}: COMPLIANT",
            f"{bank_config['compliance_authority']}: COMPLIANT",
            "FATF Recommendations: COMPLIANT",
            "Basel III/IV Capital Requirements: COMPLIANT",
        ]
    ]
    story.append(
        _section(
            Paragraph("COMPLIANCE CERTIFICATIONS", st["H2"]),
            *compliance_items,
            Spacer(1, 6),
        )
    )

    # AML Supporting Documentation
    aml_id = f"AML-SCR-{gen_uuid_short()}"
    story.append(
        _section(
            Paragraph("AML SUPPORTING DOCUMENTATION", st["H2"]),
            Paragraph(f"<b>AML Screening ID:</b> {aml_id}", st["Body"]),
            Paragraph(f"<b>Screening Date:</b> {TS_DISPLAY}", st["Body"]),
            Paragraph(
                "<b>Sanctions Screening:</b> CLEAR - No matches found (OFAC, EU, UN, UK HMT)",
                st["Body"],
            ),
            Paragraph("<b>PEP Screening:</b> CLEAR - No adverse findings", st["Body"]),
            Paragraph(
                "<b>Source of Funds:</b> Verified - KoreNet Sovereign Vault Infrastructure",
                st["Body"],
            ),
            Paragraph(
                "<b>KYC Status:</b> Full Enhanced Due Diligence completed", st["Body"]
            ),
            Paragraph(
                f"<b>Compliance Certificate:</b> CC-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}",
                st["Body"],
            ),
            Spacer(1, 6),
        )
    )

    # Digital Verification
    qr_data = json.dumps(
        {
            "bond_id": bond_id,
            "vault_id": bank_config["vault_id"],
            "hash": cert_hash[:16],
        }
    )
    story.append(
        _section(
            Paragraph("DIGITAL VERIFICATION", st["H2"]),
            Paragraph(f"<b>Certificate Hash:</b> {cert_hash}", st["Body"]),
            Paragraph(
                f"<b>Release Code:</b> RC-{gen_uuid_short()}-{TIMESTAMP.strftime('%Y%m%d')}",
                st["Body"],
            ),
            Spacer(1, 4),
            generate_qr_image(qr_data, 1.2 * inch),
            Spacer(1, 8),
        )
    )

    # Authorization
    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Date:", TS_DATE],
    ]
    story.append(
        _section(
            Paragraph("AUTHORIZATION", st["H2"]),
            Paragraph(
                "This Surety Bond Certificate is issued under the authority of Kore Nation and is digitally "
                "notarized by the undersigned authorized signatories.",
                st["Body"],
            ),
            Spacer(1, 8),
            _make_table(auth_data),
        )
    )

    return story


def build_bank_issued_certificate_section(bank_key, bank_config, st):
    """Build Bank Issued Certificate section elements."""
    story = []
    bc = HexColor(bank_config["brand_color"])

    cert_id = f"BIC-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{cert_id}-{bank_config['vault_id']}")

    story.append(Paragraph(f"{bank_config['bank_name'].upper()}", st["Title"]))
    story.append(Paragraph("OFFICIAL VAULT CERTIFICATE", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=bc, spaceAfter=10))

    story.append(
        Paragraph(
            f"This certificate confirms the establishment of a Sovereign Perpetual Vault facility "
            f"by {bank_config['bank_name']} for the benefit of Kore Collective Pty Ltd, in accordance "
            f"with applicable banking regulations and international standards.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    # Vault Identification
    vault_data = [
        ["Certificate ID:", cert_id],
        ["Vault ID:", bank_config["vault_id"]],
        ["Issue Date:", TS_DATE],
        ["Bank:", bank_config["bank_name"]],
        ["SWIFT/BIC:", bank_config["swift_code"]],
        ["Branch:", f"{bank_config['branch_code']} - {bank_config['branch_name']}"],
        ["Account Number:", bank_config["account_number"]],
        ["Vault Type:", "Sovereign Perpetual Vault"],
        ["Status:", "ACTIVE AND OPERATIONAL"],
    ]
    story.append(
        _section(
            Paragraph("VAULT IDENTIFICATION", st["H2"]),
            _make_table(vault_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    # Financial Specifications
    fin_data = [
        [
            "Vault Capacity:",
            fmt_amount(bank_config["vault_capacity"], bank_config["currency"]),
        ],
        [
            "Surety Bond:",
            fmt_amount(
                bank_config["surety_amount_local"], bank_config["surety_currency"]
            ),
        ],
        [
            "ZAR Equivalent:",
            fmt_amount(bank_config.get("surety_amount_zar", 500_000_000_000.00), "ZAR"),
        ],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Vault Classification:", "Sovereign Perpetual"],
        ["Regulatory Authority:", bank_config["regulatory_authority"]],
    ]
    story.append(
        _section(
            Paragraph("FINANCIAL SPECIFICATIONS", st["H2"]),
            _make_table(fin_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    # Escrows
    escrow_elems = [Paragraph("ESCROW FACILITIES", st["H2"])]
    for esc in bank_config["escrows"]:
        esc_data = [
            ["Escrow ID:", esc["escrow_id"]],
            ["Type:", esc["type"]],
            ["Amount:", fmt_amount(esc["amount"], esc["currency"])],
            ["Status:", esc["status"]],
            ["Beneficiary:", esc["beneficiary"]],
        ]
        escrow_elems.append(_make_table(esc_data, label_color=bc))
    escrow_elems.append(Spacer(1, 6))
    story.append(KeepTogether(escrow_elems))

    # Paired Accounts
    pa_header = [["Account Number", "Type", "SWIFT", "Status"]]
    for pa in bank_config["paired_accounts"]:
        pa_header.append([pa["account_number"], pa["type"], pa["swift"], pa["status"]])
    story.append(
        _section(
            Paragraph("PAIRED ACCOUNTS", st["H2"]),
            _make_multi_col_table(
                pa_header, [40 * mm, 55 * mm, 30 * mm, 25 * mm], header_color=bc
            ),
            Spacer(1, 6),
        )
    )

    # Paired Wallets
    pw_header = [["Wallet ID", "Type", "Status"]]
    for pw in bank_config["paired_wallets"]:
        pw_header.append([pw["wallet_id"], pw["type"], pw["status"]])
    story.append(
        _section(
            Paragraph("PAIRED WALLETS", st["H2"]),
            _make_multi_col_table(
                pw_header, [60 * mm, 50 * mm, 30 * mm], header_color=bc
            ),
            Spacer(1, 6),
        )
    )

    # Paired Cards
    pc_header = [["Card Reference", "Type", "Status"]]
    for pc in bank_config["paired_cards"]:
        pc_header.append([pc["card_ref"], pc["type"], pc["status"]])
    story.append(
        _section(
            Paragraph("PAIRED CARDS", st["H2"]),
            _make_multi_col_table(
                pc_header, [60 * mm, 50 * mm, 30 * mm], header_color=bc
            ),
            Spacer(1, 6),
        )
    )

    # Operational Capabilities
    ops_data = [
        ["STP Processing:", "ENABLED"],
        ["Ledger Synchronization:", "ENABLED"],
        ["Escrow Facilities:", "ENABLED"],
        ["Nostro Capability:", "ENABLED"],
        ["Quantum Security:", "ENABLED"],
        ["Multi-Signature Auth:", "2-of-4 Required"],
        ["Internet Banking:", "ENABLED"],
        ["Daily Limit:", "UNLIMITED"],
    ]
    story.append(
        _section(
            Paragraph("OPERATIONAL CAPABILITIES", st["H2"]),
            _make_table(ops_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    # Bank Officers
    rm = bank_config["relationship_manager"]
    bo = bank_config["bank_officer"]
    co = bank_config["compliance_officer"]
    off_data = [
        ["Role", "Name", "Contact"],
        ["Relationship Manager", rm["name"], rm["phone"]],
        ["Treasury Manager", bo["name"], bo["phone"]],
        ["Compliance Officer", co["name"], co["phone"]],
    ]
    story.append(
        _section(
            Paragraph("BANK OFFICERS", st["H2"]),
            _make_multi_col_table(
                off_data, [45 * mm, 55 * mm, 50 * mm], header_color=bc
            ),
            Spacer(1, 6),
        )
    )

    # Digital Verification
    qr_data = json.dumps(
        {
            "cert_id": cert_id,
            "vault_id": bank_config["vault_id"],
            "hash": cert_hash[:16],
        }
    )
    story.append(
        _section(
            Paragraph("DIGITAL VERIFICATION", st["H2"]),
            Paragraph(f"<b>Certificate Hash:</b> {cert_hash}", st["Body"]),
            generate_qr_image(qr_data, 1.0 * inch),
        )
    )

    return story


def build_korenation_certificate_section(bank_key, bank_config, st):
    """Build KoreNation Certificate section elements."""
    story = []

    cert_id = f"KN-CERT-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{cert_id}-korenation-{bank_config['vault_id']}")

    # Embed real crest image at top of certificate
    if os.path.exists(CREST_PATH):
        crest_img_h = 35 * mm
        crest_img_w = crest_img_h * (519 / 567)
        story.append(Image(CREST_PATH, width=crest_img_w, height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("KORE NATION", st["Title"]))
    story.append(Paragraph("OFFICIAL CERTIFICATE OF SOVEREIGN VAULT", st["Subtitle"]))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=12))

    story.append(
        Paragraph(
            "This Certificate is issued under the authority of Kore Nation to certify the establishment "
            "and activation of a Sovereign Perpetual Vault facility, bearing the Kore Nation Crest and Seal.",
            st["Cert"],
        )
    )
    story.append(Spacer(1, 8))

    cert_data = [
        ["Certificate Number:", cert_id],
        ["Issue Date:", TS_DATE],
        ["Issuing Authority:", "Kore Nation  |  Office of the Governor"],
        ["Bank Partner:", bank_config["bank_name"]],
        ["SWIFT/BIC:", bank_config["swift_code"]],
        ["Vault ID:", bank_config["vault_id"]],
        ["Country:", bank_config["country"]],
        ["Certificate Status:", "ISSUED, SEALED AND ACTIVE"],
    ]
    story.append(
        _section(
            Paragraph("CERTIFICATE PARTICULARS", st["H2"]),
            _make_table(cert_data),
            Spacer(1, 8),
        )
    )

    vault_data = [
        [
            "Vault Capacity:",
            fmt_amount(bank_config["vault_capacity"], bank_config["currency"]),
        ],
        [
            "Surety Bond:",
            fmt_amount(
                bank_config["surety_amount_local"], bank_config["surety_currency"]
            ),
        ],
        [
            "ZAR Equivalent:",
            fmt_amount(bank_config.get("surety_amount_zar", 500_000_000_000.00), "ZAR"),
        ],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Vault Type:", "Sovereign Perpetual"],
        ["Security Level:", "Quantum Resistant"],
        ["Multi-Sig Threshold:", "2-of-4"],
    ]
    story.append(
        _section(
            Paragraph("VAULT CONFIGURATION", st["H2"]),
            _make_table(vault_data),
            Spacer(1, 8),
        )
    )

    escrow_items = [Paragraph("ESCROW RELATIONSHIPS", st["H2"])]
    for esc in bank_config["escrows"]:
        escrow_items.append(
            Paragraph(
                f"<b>{esc['escrow_id']}</b>: {esc['type']} | {fmt_amount(esc['amount'], esc['currency'])} | {esc['status']}",
                st["Body"],
            )
        )
    escrow_items.append(Spacer(1, 6))
    story.append(KeepTogether(escrow_items))

    rel_items = [Paragraph("VAULT RELATIONSHIPS", st["H2"])]
    rel_items.append(Paragraph("<b>Paired Accounts:</b>", st["Body"]))
    for pa in bank_config["paired_accounts"]:
        rel_items.append(
            Paragraph(
                f"  {pa['account_number']} ({pa['type']}) - {pa['swift']} - {pa['status']}",
                st["Body"],
            )
        )
    rel_items.append(Paragraph("<b>Paired Wallets:</b>", st["Body"]))
    for pw in bank_config["paired_wallets"]:
        rel_items.append(
            Paragraph(
                f"  {pw['wallet_id']} ({pw['type']}) - {pw['status']}", st["Body"]
            )
        )
    rel_items.append(Paragraph("<b>Paired Cards:</b>", st["Body"]))
    for pc in bank_config["paired_cards"]:
        rel_items.append(
            Paragraph(f"  {pc['card_ref']} ({pc['type']}) - {pc['status']}", st["Body"])
        )
    rel_items.append(Spacer(1, 8))
    story.append(KeepTogether(rel_items))

    holder_data = [
        ["Name:", "Kore Collective Pty Ltd"],
        ["Registration:", KORE_REG],
        ["Representative:", SINGLE_POINT_OF_CONTACT["name"]],
        ["Title:", SINGLE_POINT_OF_CONTACT["title"]],
    ]
    story.append(
        _section(
            Paragraph("CERTIFICATE HOLDER", st["H2"]),
            _make_table(holder_data),
            Spacer(1, 8),
        )
    )

    comp_items = [Paragraph("REGULATORY COMPLIANCE", st["H2"])]
    for item in [
        f"{bank_config['regulatory_authority']}: COMPLIANT",
        f"{bank_config['compliance_authority']}: COMPLIANT",
        "AML/CFT: FULLY COMPLIANT",
        "FICA: COMPLIANT",
        "FATF Recommendations: COMPLIANT",
        "Basel III/IV: COMPLIANT",
    ]:
        comp_items.append(Paragraph(f"  {item}", st["Body"]))
    comp_items.append(Spacer(1, 8))
    story.append(KeepTogether(comp_items))

    qr_data = json.dumps(
        {"cert_id": cert_id, "type": "KoreNation", "hash": cert_hash[:16]}
    )

    # Build verification section with real seal image
    verif_elems = [
        Paragraph("DIGITAL VERIFICATION & SEAL", st["H2"]),
        Paragraph(f"<b>Certificate Hash:</b> {cert_hash}", st["Body"]),
        Paragraph(
            f"<b>Seal Verification:</b> KORE-SEAL-{gen_uuid_short()}", st["Body"]
        ),
        Paragraph(
            f"<b>Crest Verification:</b> KORE-CREST-{gen_uuid_short()}", st["Body"]
        ),
        Spacer(1, 4),
    ]
    # Embed real seal image
    if os.path.exists(SEAL_PATH):
        seal_img_h = 30 * mm
        seal_img_w = seal_img_h * (469 / 496)
        verif_elems.append(Image(SEAL_PATH, width=seal_img_w, height=seal_img_h))
        verif_elems.append(Spacer(1, 4))
    verif_elems.append(generate_qr_image(qr_data, 1.2 * inch))
    verif_elems.append(Spacer(1, 10))
    story.append(KeepTogether(verif_elems))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Date:", TS_DATE],
        ["Seal:", "KORE NATION OFFICIAL SEAL APPLIED"],
        ["Crest:", "KORE NATION CREST VERIFIED"],
    ]
    story.append(
        _section(
            Paragraph("AUTHORIZATION & NOTARIZATION", st["H2"]),
            Paragraph("Digitally Notarized by:", st["Body"]),
            _make_table(auth_data),
        )
    )

    return story


def build_vault_summary_section(bank_key, bank_config, st):
    """Build Vault Summary section elements."""
    story = []

    story.append(Paragraph("SOVEREIGN VAULT SUMMARY", st["Title"]))
    story.append(Paragraph(f"{bank_config['bank_name']}", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD, spaceAfter=10))

    overview_data = [
        ["Vault ID:", bank_config["vault_id"]],
        ["Bank:", bank_config["bank_name"]],
        ["SWIFT:", bank_config["swift_code"]],
        ["Account:", bank_config["account_number"]],
        ["Country:", bank_config["country"]],
        ["Vault Type:", "Sovereign Perpetual"],
        ["Status:", "ACTIVE AND OPERATIONAL"],
        ["Owner:", "Kore Collective Pty Ltd"],
        ["Signatory:", SINGLE_POINT_OF_CONTACT["name"]],
    ]
    story.append(
        _section(
            Paragraph("VAULT OVERVIEW", st["H2"]),
            _make_table(overview_data),
            Spacer(1, 8),
        )
    )

    fin_data = [
        [
            "Vault Capacity:",
            fmt_amount(bank_config["vault_capacity"], bank_config["currency"]),
        ],
        [
            "Surety Bond:",
            fmt_amount(
                bank_config["surety_amount_local"], bank_config["surety_currency"]
            ),
        ],
        [
            "ZAR Equivalent:",
            fmt_amount(bank_config.get("surety_amount_zar", 500_000_000_000.00), "ZAR"),
        ],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Daily Limit:", "UNLIMITED"],
        ["Transaction Limit:", "UNLIMITED"],
    ]
    story.append(
        _section(
            Paragraph("FINANCIAL SUMMARY", st["H2"]),
            _make_table(fin_data),
            Spacer(1, 8),
        )
    )

    loc_data = [
        ["Physical Location:", bank_config["vault_location"]],
        ["Access Portal:", bank_config["vault_access_portal"]],
        ["KoreNet Dashboard:", "https://dashboard.korenet.cloud/vaults"],
        ["Omnivision:", "https://omnivision.korenet.cloud/vault-status"],
        [
            "CoreLedger:",
            f"https://coreledger.korenet.cloud/vault/{bank_config['vault_id']}",
        ],
        [
            "API Endpoint:",
            f"https://api.korenet.cloud/v1/vaults/{bank_config['vault_id']}",
        ],
    ]
    story.append(
        _section(
            Paragraph("WHERE TO FIND THE VAULT", st["H2"]),
            _make_table(loc_data),
            Spacer(1, 8),
        )
    )

    access_items = [
        Paragraph("ACCESS METHODS", st["H2"]),
        Paragraph(
            "<b>1. KoreNet Dashboard:</b> Navigate to Vaults &gt; Sovereign &gt; Select vault",
            st["Body"],
        ),
        Paragraph(
            "<b>2. API Access:</b> GET /v1/vaults/{vault_id} with LICK authentication",
            st["Body"],
        ),
        Paragraph(
            "<b>3. Omnivision:</b> Real-time vault monitoring via Omnivision portal",
            st["Body"],
        ),
        Paragraph(
            "<b>4. CoreLedger:</b> System ledger view with full audit trail", st["Body"]
        ),
        Paragraph(
            f"<b>5. Bank Portal:</b> {bank_config['bank_name']} internet banking (enabled)",
            st["Body"],
        ),
        Spacer(1, 8),
    ]
    story.append(KeepTogether(access_items))

    escrow_items = [Paragraph("ESCROW SUMMARY", st["H2"])]
    for esc in bank_config["escrows"]:
        esc_data = [
            ["Escrow ID:", esc["escrow_id"]],
            ["Type:", esc["type"]],
            ["Amount:", fmt_amount(esc["amount"], esc["currency"])],
            ["Status:", esc["status"]],
        ]
        escrow_items.append(_make_table(esc_data))
    escrow_items.append(Spacer(1, 6))
    story.append(KeepTogether(escrow_items))

    rel_items = [Paragraph("PAIRED RELATIONSHIPS", st["H2"])]
    rel_items.append(Paragraph("<b>Accounts:</b>", st["Body"]))
    for pa in bank_config["paired_accounts"]:
        rel_items.append(
            Paragraph(
                f"  {pa['account_number']} | {pa['type']} | {pa['swift']} | {pa['status']}",
                st["Body"],
            )
        )
    rel_items.append(Paragraph("<b>Wallets:</b>", st["Body"]))
    for pw in bank_config["paired_wallets"]:
        rel_items.append(
            Paragraph(
                f"  {pw['wallet_id']} | {pw['type']} | {pw['status']}", st["Body"]
            )
        )
    rel_items.append(Paragraph("<b>Cards:</b>", st["Body"]))
    for pc in bank_config["paired_cards"]:
        rel_items.append(
            Paragraph(f"  {pc['card_ref']} | {pc['type']} | {pc['status']}", st["Body"])
        )
    rel_items.append(Spacer(1, 6))
    story.append(KeepTogether(rel_items))

    rm = bank_config["relationship_manager"]
    bo = bank_config["bank_officer"]
    co = bank_config["compliance_officer"]
    contacts_data = [
        ["Role", "Name", "Email", "Phone"],
        ["Relationship Manager", rm["name"], rm["email"], rm["phone"]],
        ["Treasury Manager", bo["name"], bo["email"], bo["phone"]],
        ["Compliance Officer", co["name"], co["email"], co["phone"]],
    ]
    story.append(
        _section(
            Paragraph("KEY CONTACTS", st["H2"]),
            _make_multi_col_table(contacts_data, [35 * mm, 40 * mm, 50 * mm, 35 * mm]),
        )
    )

    return story


def build_ops_handbook_section(bank_key, bank_config, st):
    """Build Basic Ops Handbook section elements."""
    story = []

    story.append(Paragraph("BASIC OPERATIONS HANDBOOK", st["Title"]))
    story.append(
        Paragraph(
            f"{bank_config['bank_name']}  |  Sovereign Vault Operations", st["Subtitle"]
        )
    )
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD, spaceAfter=12))

    toc_items = [
        "1. Vault Overview",
        "2. Authentication & Access",
        "3. Daily Operations",
        "4. Fund Transfers",
        "5. Escrow Management",
        "6. Compliance & Reporting",
        "7. Emergency Procedures",
        "8. Contact Directory",
    ]
    toc_elems = [Paragraph("TABLE OF CONTENTS", st["H2"])]
    for item in toc_items:
        toc_elems.append(Paragraph(item, st["Body"]))
    story.append(KeepTogether(toc_elems))
    story.append(PageBreak())

    vault_overview = [
        ["Vault ID:", bank_config["vault_id"]],
        ["Bank:", bank_config["bank_name"]],
        ["SWIFT:", bank_config["swift_code"]],
        ["Account:", bank_config["account_number"]],
        ["Owner:", "Kore Collective Pty Ltd"],
        ["Signatory:", SINGLE_POINT_OF_CONTACT["name"]],
    ]
    story.append(
        _section(
            Paragraph("1. VAULT OVERVIEW", st["H2"]),
            Paragraph(
                f"This handbook covers the basic operational procedures for the {bank_config['bank_name']} "
                f"Sovereign Perpetual Vault (ID: {bank_config['vault_id']}). The vault holds "
                f"{fmt_amount(bank_config['vault_capacity'], bank_config['currency'])} and is backed by a "
                f"callable surety bond equivalent to ZAR 500 billion.",
                st["Body"],
            ),
            Spacer(1, 4),
            _make_table(vault_overview),
            Spacer(1, 8),
        )
    )

    story.append(
        _section(
            Paragraph("2. AUTHENTICATION & ACCESS", st["H2"]),
            Paragraph("<b>2.1 LICK Authentication</b>", st["H3"]),
            Paragraph(
                "All vault operations require LICK (Ledger Integrity Confirmation Key) authentication. "
                "LICK tokens are generated via the KoreNet authentication service and must be included "
                "in all API requests.",
                st["Body"],
            ),
            Paragraph("<b>2.2 UV (Universal Visibility) Modes</b>", st["H3"]),
            Paragraph(
                "UV provides real-time visibility into vault status. Available modes: UV-READ (view only), "
                "UV-WRITE (transactional), UV-ADMIN (administrative).",
                st["Body"],
            ),
            Paragraph("<b>2.3 Omnivision</b>", st["H3"]),
            Paragraph(
                "Omnivision provides a unified monitoring dashboard for all vault operations, including "
                "real-time balance tracking, transaction monitoring, and compliance alerts.",
                st["Body"],
            ),
            Paragraph("<b>2.4 Multi-Signature Authorization</b>", st["H3"]),
            Paragraph(
                "Critical operations require 2-of-4 multi-signature authorization. Ensure the required "
                "number of authorized signatories approve all high-value transactions.",
                st["Body"],
            ),
            Spacer(1, 8),
        )
    )

    story.append(
        _section(
            Paragraph("3. DAILY OPERATIONS", st["H2"]),
            Paragraph("<b>3.1 Morning Check</b>", st["Body"]),
            Paragraph("  1. Log in to Omnivision dashboard", st["Body"]),
            Paragraph(
                "  2. Verify vault balance matches expected position", st["Body"]
            ),
            Paragraph("  3. Review overnight transactions", st["Body"]),
            Paragraph("  4. Check compliance alerts", st["Body"]),
            Paragraph("  5. Verify escrow positions", st["Body"]),
            Paragraph("<b>3.2 End of Day</b>", st["Body"]),
            Paragraph("  1. Reconcile all transactions", st["Body"]),
            Paragraph("  2. Generate daily position report", st["Body"]),
            Paragraph("  3. Verify all paired account balances", st["Body"]),
            Paragraph("  4. Submit compliance attestation", st["Body"]),
            Spacer(1, 8),
        )
    )

    story.append(
        _section(
            Paragraph("4. FUND TRANSFERS", st["H2"]),
            Paragraph("<b>4.1 Outbound Transfers</b>", st["Body"]),
            Paragraph(
                "  1. Initiate via API: POST /v1/vaults/{vault_id}/transfers\n"
                "  2. Include LICK authentication headers\n"
                "  3. Specify PACS.008 payment message format\n"
                "  4. Obtain multi-sig authorization\n"
                "  5. Monitor via Omnivision for settlement confirmation",
                st["Body"],
            ),
            Paragraph("<b>4.2 Inbound Transfers</b>", st["Body"]),
            Paragraph(
                "  1. Inbound transfers are auto-detected via STP\n"
                "  2. LICK validates the incoming payment\n"
                "  3. CoreLedger updates vault balance\n"
                "  4. Notification sent to authorized contacts",
                st["Body"],
            ),
            Spacer(1, 8),
        )
    )

    story.append(
        _section(
            Paragraph("5. ESCROW MANAGEMENT", st["H2"]),
            Paragraph(
                "Escrow facilities are managed through the KoreNet Escrow Smart Contract Service. "
                "All escrow operations are logged in the Universal Liquidity Ledger (ULL) and are "
                "subject to the same compliance controls as vault operations.",
                st["Body"],
            ),
            Spacer(1, 8),
        )
    )

    story.append(
        _section(
            Paragraph("6. COMPLIANCE & REPORTING", st["H2"]),
            Paragraph("<b>6.1 AML/CFT</b>", st["Body"]),
            Paragraph(
                "All transactions are screened against OFAC, EU, UN, and UK HMT sanctions lists. "
                "PEP screening is performed on all counterparties. Suspicious activity reports (SARs) "
                "are automatically generated when thresholds are met.",
                st["Body"],
            ),
            Paragraph("<b>6.2 Regulatory Reporting</b>", st["Body"]),
            Paragraph(
                f"Reports are submitted to {bank_config['regulatory_authority']} and "
                f"{bank_config['compliance_authority']} as required by local regulations.",
                st["Body"],
            ),
            Spacer(1, 8),
        )
    )

    story.append(
        _section(
            Paragraph("7. EMERGENCY PROCEDURES", st["H2"]),
            Paragraph("<b>7.1 Vault Freeze</b>", st["Body"]),
            Paragraph(
                "  In case of suspicious activity, initiate vault freeze via:",
                st["Body"],
            ),
            Paragraph("  - API: POST /v1/vaults/{vault_id}/freeze", st["Body"]),
            Paragraph("  - Phone: Contact Kore Nation Operations Centre", st["Body"]),
            Paragraph("<b>7.2 Emergency Drawdown</b>", st["Body"]),
            Paragraph(
                "  Emergency drawdown requires 3-of-4 multi-sig authorization and can be initiated "
                "24/7 via the emergency operations API endpoint.",
                st["Body"],
            ),
            Spacer(1, 8),
        )
    )

    rm = bank_config["relationship_manager"]
    bo = bank_config["bank_officer"]
    co = bank_config["compliance_officer"]
    contacts = [
        ["Role", "Name", "Phone", "Email"],
        [
            "Kore Governor",
            SINGLE_POINT_OF_CONTACT["name"],
            "",
            SINGLE_POINT_OF_CONTACT["email"],
        ],
        ["Relationship Mgr", rm["name"], rm["phone"], rm["email"]],
        ["Treasury Mgr", bo["name"], bo["phone"], bo["email"]],
        ["Compliance", co["name"], co["phone"], co["email"]],
        [
            "KoreNet Ops",
            "Operations Centre",
            "+27 800 KORE NET",
            "acbops@korenet.cloud",
        ],
    ]
    story.append(
        _section(
            Paragraph("8. CONTACT DIRECTORY", st["H2"]),
            _make_multi_col_table(contacts, [30 * mm, 40 * mm, 35 * mm, 55 * mm]),
        )
    )

    return story


def build_black_screen_section(bank_key, bank_config, st, output_dir):
    """Build Black Screen section - generates PNG and returns story elements."""
    story = []

    width_px, height_px = 3840, 2160
    img = PILImage.new("RGB", (width_px, height_px), color=(5, 10, 15))
    draw = ImageDraw.Draw(img)

    try:
        font_large = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 72
        )
        font_medium = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 48
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 36
        )
        font_tiny = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 28
        )
    except Exception:
        font_large = ImageFont.load_default()
        font_medium = font_large
        font_small = font_large
        font_tiny = font_large

    brand_hex = bank_config["brand_color"].lstrip("#")
    brand_rgb = tuple(int(brand_hex[i : i + 2], 16) for i in (0, 2, 4))
    brand_dim = tuple(max(0, c - 40) for c in brand_rgb)
    kore_gold_rgb = (212, 175, 55)

    for i in range(4):
        draw.rectangle(
            [i * 2, i * 2, width_px - i * 2 - 1, height_px - i * 2 - 1],
            outline=brand_dim,
        )

    y = 60
    draw.text(
        (width_px // 2, y),
        f"KORE NATION  |  {bank_config['bank_name'].upper()}",
        font=font_large,
        fill=kore_gold_rgb,
        anchor="mm",
    )
    y += 90
    draw.text(
        (width_px // 2, y),
        "SOVEREIGN VAULT  |  SYSTEM LEDGER VIEW",
        font=font_medium,
        fill=brand_rgb,
        anchor="mm",
    )
    y += 70
    draw.text(
        (width_px // 2, y),
        f"Vault ID: {bank_config['vault_id']}",
        font=font_small,
        fill=brand_dim,
        anchor="mm",
    )
    y += 80

    draw.line([(100, y), (width_px - 100, y)], fill=brand_dim, width=2)
    y += 40

    details = [
        ("Bank", bank_config["bank_name"]),
        ("SWIFT/BIC", bank_config["swift_code"]),
        ("Account Number", bank_config["account_number"]),
        ("Branch", f"{bank_config['branch_code']} - {bank_config['branch_name']}"),
        ("", ""),
        ("Account Holder", "Kore Collective Pty Ltd"),
        ("Signatory", SINGLE_POINT_OF_CONTACT["name"]),
        ("Internet Banking", "ENABLED"),
        ("", ""),
        (
            "Vault Balance",
            fmt_amount(bank_config["vault_capacity"], bank_config["currency"]),
        ),
        (
            "Surety Bond",
            fmt_amount(
                bank_config["surety_amount_local"], bank_config["surety_currency"]
            ),
        ),
        (
            "ZAR Equivalent",
            fmt_amount(bank_config.get("surety_amount_zar", 500_000_000_000.00), "ZAR"),
        ),
        ("USD Equivalent", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")),
        ("", ""),
        ("Daily Limit", "UNLIMITED"),
        ("Transaction Limit", "UNLIMITED"),
        ("Funds In", "UNLIMITED"),
        ("Funds Out", "UNLIMITED"),
        ("", ""),
        ("Escrow Status", "ACTIVE"),
        ("Vault Status", "ACTIVE AND OPERATIONAL"),
    ]

    for label, value in details:
        if label:
            draw.text((350, y), f"{label}:", font=font_medium, fill=brand_dim)
            draw.text((1200, y), str(value), font=font_medium, fill=brand_rgb)
        y += 60

    y = height_px - 150
    draw.text(
        (width_px // 2, y),
        f"CoreLedger Export  |  {TS_DISPLAY}",
        font=font_small,
        fill=brand_dim,
        anchor="mm",
    )
    y += 50
    draw.text(
        (width_px // 2, y),
        "KORE NATION SEAL VERIFIED  |  CONFIDENTIAL",
        font=font_tiny,
        fill=kore_gold_rgb,
        anchor="mm",
    )

    png_path = os.path.join(output_dir, f"{bank_key}_Black_Screen_{TS_STR}.png")
    img.save(png_path)
    print(f"  Black Screen PNG: {png_path}")

    story.append(Paragraph("CORELEDGER SYSTEM VIEW  |  BLACK SCREEN", st["Title"]))
    story.append(Spacer(1, 6))
    img_width = A4[0] - 30 * mm
    img_height = img_width * (height_px / width_px)
    story.append(Image(png_path, width=img_width, height=img_height))

    return story


def build_pacs008_section(bank_key, bank_config, st):
    """Build PACS.008 Customer Copy section elements."""
    story = []
    bc = HexColor(bank_config["brand_color"])

    msg_id = f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    instr_id = f"PID-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}-{gen_uuid_short()}"
    e2e_id = f"KORE-TXN-{gen_uuid_short()}-{TIMESTAMP.strftime('%Y%m%d')}"
    uetr = str(uuid.uuid4())
    trn = f"TRN-{gen_uuid_short()}"
    settlement_id = f"KESF-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"

    story.append(Paragraph("OFFICIAL CUSTOMER COPY", st["Title"]))
    story.append(Paragraph("PACS.008 CREDIT TRANSFER INITIATION", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=bc, spaceAfter=6))

    barcode_ref = f"{msg_id}/{e2e_id}"
    story.append(Spacer(1, 4))
    story.append(generate_barcode_image(barcode_ref, width=5 * inch, height=0.7 * inch))
    story.append(Paragraph(f"<font size=7>{barcode_ref}</font>", st["BodyCenter"]))
    story.append(Spacer(1, 6))

    grp_data = [
        ["Message ID (MsgId):", msg_id],
        ["Creation Date/Time:", TIMESTAMP.isoformat()],
        ["Number of Transactions:", "1"],
        ["Settlement Method:", "CLRG"],
        ["Settlement Currency:", bank_config["currency"]],
    ]
    story.append(
        _section(
            Paragraph("GROUP HEADER (GrpHdr)", st["H2"]),
            _make_table(grp_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    story.append(Paragraph("CREDIT TRANSFER TRANSACTION (CdtTrfTxInf)", st["H2"]))

    pid_data = [
        ["Instruction ID (InstrId):", instr_id],
        ["End-to-End ID (EndToEndId):", e2e_id],
        ["UETR:", uetr],
        ["TRN:", trn],
    ]
    story.append(
        _section(
            Paragraph("Payment Identification (PmtId)", st["H3"]),
            _make_table(pid_data, label_color=bc),
            Spacer(1, 4),
        )
    )

    amt_data = [
        ["Currency:", bank_config["currency"]],
        ["Amount:", fmt_amount(bank_config["pacs008_amount"], bank_config["currency"])],
        [
            "ZAR Equivalent:",
            fmt_amount(bank_config.get("surety_amount_zar", 500_000_000_000.00), "ZAR"),
        ],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Charge Bearer:", "SLEV"],
    ]
    story.append(
        _section(
            Paragraph("Settlement Amount", st["H3"]),
            _make_table(amt_data, label_color=bc),
            Spacer(1, 4),
        )
    )

    dbtr_data = [
        ["Name:", f"Kore Nation Sovereign Vault - {bank_config['short_name']}"],
        ["Address:", bank_config["bank_address"]],
        ["Country:", bank_config["country_code"]],
    ]
    story.append(
        _section(
            Paragraph("Debtor (Dbtr)", st["H3"]),
            _make_table(dbtr_data, label_color=bc),
            Spacer(1, 4),
        )
    )

    story.append(
        _section(
            Paragraph("Debtor Account (DbtrAcct)", st["H3"]),
            _make_table(
                [["Account ID:", bank_config["account_number"]]], label_color=bc
            ),
            Spacer(1, 4),
        )
    )

    story.append(
        _section(
            Paragraph("Debtor Agent (DbtrAgt)", st["H3"]),
            _make_table(
                [
                    ["BIC:", bank_config["pacs008_debtor_agent_bic"]],
                    ["Name:", bank_config["bank_name"]],
                ],
                label_color=bc,
            ),
            Spacer(1, 4),
        )
    )

    story.append(
        _section(
            Paragraph("Creditor Agent (CdtrAgt)", st["H3"]),
            _make_table(
                [
                    ["BIC:", "CABLZAJJ"],
                    ["Name:", "Capitec Business Bank"],
                ],
                label_color=bc,
            ),
            Spacer(1, 4),
        )
    )

    cdtr_data = [
        ["Name:", bank_config["pacs008_creditor_name"]],
        ["Account Name:", "Kore Collective Pty Ltd"],
        ["Account Number:", bank_config["pacs008_creditor_account"]],
        ["Country:", "ZA"],
    ]
    story.append(
        _section(
            Paragraph("Creditor (Cdtr)", st["H3"]),
            _make_table(cdtr_data, label_color=bc),
            Spacer(1, 4),
        )
    )

    story.append(
        _section(
            Paragraph("Creditor Account (CdtrAcct)", st["H3"]),
            _make_table(
                [["Account ID:", bank_config["pacs008_creditor_account"]]],
                label_color=bc,
            ),
            Spacer(1, 4),
        )
    )

    story.append(
        _section(
            Paragraph("Remittance Information (RmtInf)", st["H3"]),
            _make_table(
                [
                    [
                        "Unstructured:",
                        f"{e2e_id} - Sovereign Vault Surety Bond Funding - Kore Nation",
                    ]
                ],
                label_color=bc,
            ),
            Spacer(1, 8),
        )
    )

    settle_data = [
        ["Settlement Transaction ID:", settlement_id],
        ["Settlement Status:", "SETTLED"],
        ["Settlement Date:", TS_DATE],
        ["UETR:", uetr],
        ["TRN:", trn],
        ["Ledger Name:", f"{bank_config['short_name']} Sovereign Vault Ledger"],
        ["Ledger Server:", f"korenet-vault-{bank_key.lower()}-prod-01.korenet.cloud"],
        ["Inner Status:", "FUNDS CREDITED AND AVAILABLE"],
        ["State of Funds:", "SETTLED - CLEARED - AVAILABLE"],
        ["Viewable In:", f"Omnivision > Vaults > {bank_config['short_name']} > Ledger"],
        ["Release Code Required:", "NO - Auto-settled"],
    ]
    story.append(
        _section(
            Paragraph("SETTLEMENT & TRACKING", st["H2"]),
            _make_table(settle_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    wire_data = [
        ["Wire Confirmation ID:", f"WIRE-{gen_uuid_short()}"],
        ["Remittance ID:", f"RMT-{gen_uuid_short()}"],
        ["Confirmation Status:", "CONFIRMED"],
        ["Receiver References:", f"{e2e_id}, {trn}"],
    ]
    story.append(
        _section(
            Paragraph("WIRE CONFIRMATION", st["H2"]),
            _make_table(wire_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    aml_id = f"AML-{gen_uuid_short()}"
    cc_id = f"CC-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    story.append(
        _section(
            Paragraph("AML COMPLIANCE DOCUMENTATION", st["H2"]),
            Paragraph(f"<b>AML Screening ID:</b> {aml_id}", st["Body"]),
            Paragraph(f"<b>Screening Date:</b> {TS_DISPLAY}", st["Body"]),
            Paragraph(
                "<b>Sanctions Check:</b> CLEAR (OFAC, EU, UN, UK HMT)", st["Body"]
            ),
            Paragraph("<b>PEP Screening:</b> CLEAR", st["Body"]),
            Paragraph(
                "<b>Source of Funds:</b> KoreNet Sovereign Vault - Verified", st["Body"]
            ),
            Paragraph("<b>KYC Status:</b> Enhanced Due Diligence Complete", st["Body"]),
            Paragraph(f"<b>Compliance Certificate:</b> {cc_id}", st["Body"]),
            Spacer(1, 6),
        )
    )

    pid_codes_data = [
        ["Primary PID:", instr_id],
        ["Secondary PID:", f"SPID-{gen_uuid_short()}"],
        ["End-to-End ID:", e2e_id],
        ["UETR:", uetr],
        ["TRN:", trn],
        ["Compliance Certificate:", cc_id],
    ]
    story.append(
        _section(
            Paragraph("PID CODES & REFERENCES", st["H2"]),
            _make_table(pid_codes_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    ott_id = f"OTT-{gen_uuid_short()}-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"
    story.append(
        _section(
            Paragraph("ONE TIME TOKEN (OTT)", st["H2"]),
            Paragraph(f"<b>OTT:</b> {ott_id}", st["Body"]),
            Paragraph("<b>OTT Status:</b> CONSUMED", st["Body"]),
            Paragraph(f"<b>OTT Timestamp:</b> {TS_DISPLAY}", st["Body"]),
            Spacer(1, 6),
        )
    )

    story.append(
        _section(
            Paragraph("DIGITAL NOTARIZATION", st["H2"]),
            Paragraph(
                "<b>Notarized by:</b> BW Maiden Governor | Kore Society Sovereign DAO Cooperative "
                "| General Benjii | Notary Public",
                st["Body"],
            ),
            Paragraph(
                f"<b>Notarization Hash:</b> {gen_cert_hash(f'{msg_id}-notarized')}",
                st["Body"],
            ),
            Paragraph(f"<b>Date:</b> {TS_DISPLAY}", st["Body"]),
            Spacer(1, 6),
        )
    )

    qr_data = json.dumps(
        {
            "msg_id": msg_id,
            "uetr": uetr,
            "e2e_id": e2e_id,
            "amount": str(bank_config["pacs008_amount"]),
        }
    )
    story.append(
        _section(
            Paragraph("VERIFICATION", st["H2"]),
            generate_qr_image(qr_data, 1.2 * inch),
            Spacer(1, 4),
            generate_barcode_image(uetr, width=4 * inch, height=0.6 * inch),
            Paragraph(f"<font size=7>UETR: {uetr}</font>", st["BodyCenter"]),
        )
    )

    return story


# --- Grant, Invitation, Manifesto & Charter Section Builders ------------------
# These sections are used by the global central bank generator to build
# the complete "country binder" PDF for each central bank.


def build_grant_certificate_section(bank_key, bank_config, st):
    """Build Sovereign Grant Certificate section with 15% cost-of-capital breakdown."""
    story = []

    grant_id = f"GC-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{grant_id}-grant-{bank_config['vault_id']}")

    # Crest at top
    if os.path.exists(CREST_PATH):
        crest_img_h = 30 * mm
        crest_img_w = crest_img_h * (519 / 567)
        story.append(Image(CREST_PATH, width=crest_img_w, height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("SOVEREIGN GRANT CERTIFICATE", st["Title"]))
    story.append(
        Paragraph("Kore Nation Financial Infrastructure Program", st["Subtitle"])
    )
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=10))

    story.append(
        Paragraph(
            "This Grant Certificate is issued under the authority of Kore Nation to certify the allocation "
            "of a Sovereign Grant to the below-named central bank, for the purpose of establishing perpetual "
            "sovereign financial infrastructure under the Kore Nation program.",
            st["Cert"],
        )
    )
    story.append(Spacer(1, 8))

    # Grant Details
    grant_usd = bank_config.get(
        "grant_amount_usd", bank_config["surety_amount_usd_equiv"]
    )
    grant_local = bank_config.get(
        "grant_amount_local", bank_config["surety_amount_local"]
    )
    currency = bank_config["surety_currency"]

    grant_data = [
        ["Grant ID:", grant_id],
        ["Issue Date:", TS_DATE],
        ["Grantor:", "Kore Nation  |  Kore Collective Pty Ltd"],
        ["Grantee:", f"{bank_config['bank_name']} / {bank_config['country']}"],
        ["Grant Type:", "Sovereign Infrastructure Grant"],
        ["Grant Amount (USD):", fmt_amount(grant_usd, "USD")],
        ["Grant Amount (Local):", fmt_amount(grant_local, currency)],
        ["Status:", "ISSUED AND ACTIVE"],
    ]
    story.append(
        _section(
            Paragraph("GRANT DETAILS", st["H2"]), _make_table(grant_data), Spacer(1, 8)
        )
    )

    # Cost of Capital Breakdown (15%)
    coc_total = grant_usd * 0.15
    coc_perpetual = grant_usd * 0.05
    coc_kc_margin = grant_usd * 0.05
    coc_local = grant_usd * 0.05

    coc_data = [
        ["Total Cost of Capital:", "15% per annum"],
        ["Perpetual Trade Coverage (5%):", fmt_amount(coc_perpetual, "USD")],
        ["Kore Collective Margin (5%):", fmt_amount(coc_kc_margin, "USD")],
        ["Local Partners & Intermediaries (5%):", fmt_amount(coc_local, "USD")],
        ["Total Annual Cost:", fmt_amount(coc_total, "USD")],
    ]
    story.append(
        _section(
            Paragraph("COST OF CAPITAL STRUCTURE", st["H2"]),
            Paragraph(
                "The Grant is subject to an annual cost of capital of fifteen percent (15%), "
                "allocated as follows:",
                st["Body"],
            ),
            Spacer(1, 4),
            _make_table(coc_data),
            Spacer(1, 8),
        )
    )

    # Allocation Details
    story.append(
        _section(
            Paragraph("CAPITAL ALLOCATION", st["H2"]),
            Paragraph(
                "<b>5% - Perpetual Trade Coverage:</b> Reserved to fund and sustain the perpetual sovereign "
                "trade facility, ensuring continuous operation of the vault infrastructure and settlement "
                "mechanisms across all counterparties.",
                st["Body"],
            ),
            Paragraph(
                "<b>5% - Kore Collective Margin:</b> Allocated to Kore Collective Pty Ltd's repository "
                "and treasury account as the program administrator's operational margin, covering technology "
                "maintenance, compliance, audit, and governance costs.",
                st["Body"],
            ),
            Paragraph(
                "<b>5% - Local Partners &amp; Intermediaries:</b> Distributed to appointed local partners "
                "and intermediaries in the grantee's jurisdiction, facilitating on-the-ground operations, "
                "regulatory liaison, banking relationships, and market access.",
                st["Body"],
            ),
            Spacer(1, 8),
        )
    )

    # Treasury Account Details
    treasury_data = [
        ["Kore Collective Treasury Account:", "Held at Bidvest Bank  |  BIDVZAJJ"],
        [
            "Perpetual Trade Escrow:",
            f"ESC-TRADE-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}",
        ],
        [
            "Local Partner Disbursement:",
            f"LP-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}",
        ],
        ["Grant Tenor:", "Perpetual (no maturity date)"],
        ["Governing Law:", "Republic of South Africa"],
        ["Dispute Resolution:", "International Arbitration (LCIA)"],
    ]
    story.append(
        _section(
            Paragraph("TREASURY & ESCROW", st["H2"]),
            _make_table(treasury_data),
            Spacer(1, 8),
        )
    )

    # Digital Verification
    qr_data = json.dumps(
        {"grant_id": grant_id, "type": "SovereignGrant", "hash": cert_hash[:16]}
    )
    story.append(
        _section(
            Paragraph("DIGITAL VERIFICATION", st["H2"]),
            Paragraph(f"<b>Grant Certificate Hash:</b> {cert_hash}", st["Body"]),
            Spacer(1, 4),
            generate_qr_image(qr_data, 1.2 * inch),
            Spacer(1, 8),
        )
    )

    # Authorization
    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Date:", TS_DATE],
    ]
    story.append(
        _section(
            Paragraph("AUTHORIZATION", st["H2"]),
            Paragraph(
                "This Sovereign Grant Certificate is issued under the authority of Kore Nation and is "
                "digitally notarized by the undersigned authorized signatories.",
                st["Body"],
            ),
            Spacer(1, 4),
            _make_table(auth_data),
        )
    )

    return story


def build_invitation_letter_section(bank_key, bank_config, st):
    """Build Kore Nation invitation letter addressed to the country with onboarding link."""
    story = []
    country = bank_config["country"]
    country_code = bank_config["country_code"].lower()
    onboarding_url = f"https://onboarding.korenation.korenet.cloud/{country_code}"

    # Crest at top
    if os.path.exists(CREST_PATH):
        crest_img_h = 25 * mm
        crest_img_w = crest_img_h * (519 / 567)
        story.append(Image(CREST_PATH, width=crest_img_w, height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("KORE NATION", st["Title"]))
    story.append(Paragraph("Office of the Governor", st["Subtitle"]))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD, spaceAfter=12))

    story.append(Paragraph(TS_DATE, st["Body"]))
    story.append(Spacer(1, 8))

    story.append(
        Paragraph(
            f"<b>To: The Government and Central Bank of {country}</b>", st["Body"]
        )
    )
    story.append(
        Paragraph(f"<b>Attn: The Governor, {bank_config['bank_name']}</b>", st["Body"])
    )
    story.append(
        Paragraph(f"<b>Address: {bank_config['bank_address']}</b>", st["Body"])
    )
    story.append(Spacer(1, 12))

    story.append(
        Paragraph(
            f"<b>RE: INVITATION TO JOIN KORE NATION — SOVEREIGN FINANCIAL INFRASTRUCTURE PROGRAM</b>",
            st["H2"],
        )
    )
    story.append(Spacer(1, 8))

    story.append(
        Paragraph(f"Dear Governor and Esteemed Officials of {country},", st["Body"])
    )
    story.append(Spacer(1, 6))

    story.append(
        Paragraph(
            "On behalf of Kore Nation and Kore Collective Pty Ltd (Registration: 2020/118214/07), "
            "it is my honour and privilege to formally invite the nation of "
            f"<b>{country}</b> to join the Kore Nation Sovereign Financial Infrastructure Program.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    story.append(
        Paragraph(
            "Kore Nation is a sovereign financial infrastructure initiative designed to provide nations "
            "with access to perpetual vault facilities, sovereign surety bonds, digital settlement "
            "infrastructure, and compliant cross-border payment mechanisms — all underpinned by "
            "quantum-resistant security and multi-signature governance.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    grant_usd = bank_config.get(
        "grant_amount_usd", bank_config["surety_amount_usd_equiv"]
    )
    grant_local = bank_config.get(
        "grant_amount_local", bank_config["surety_amount_local"]
    )
    currency = bank_config["surety_currency"]

    story.append(
        Paragraph(
            f"As part of this invitation, we are pleased to extend a <b>Sovereign Grant</b> of "
            f"<b>{fmt_amount(grant_usd, 'USD')}</b> (equivalent to approximately "
            f"<b>{fmt_amount(grant_local, currency)}</b> in your local currency) to establish the "
            f"sovereign vault infrastructure for {country}.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    story.append(
        Paragraph(
            "The grant is structured with a cost of capital of 15% per annum, allocated as follows:",
            st["Body"],
        )
    )
    story.append(Spacer(1, 4))

    story.append(
        Paragraph(
            "  <b>5%</b> — Perpetual trade coverage (sustaining the vault and settlement operations)",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "  <b>5%</b> — Kore Collective operational margin (technology, compliance, governance)",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            f"  <b>5%</b> — Local partners and intermediaries in {country}", st["Body"]
        )
    )
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>What Kore Nation Membership Provides:</b>", st["H3"]))
    story.append(Spacer(1, 4))
    benefits = [
        "Sovereign Perpetual Vault facility with quantum-resistant security",
        "Callable Surety Bond backed by full sovereign vault collateral",
        "SWIFT-integrated settlement infrastructure (PACS.008/PACS.009 compliant)",
        "Real-time cross-border payment capabilities across 123+ member nations",
        "Digital notarization and blockchain-verified documentation",
        "Dedicated relationship management and operational support",
        "Access to the Kore Nation economic zone and partner network",
        "AML/CFT/FICA/FATF compliant infrastructure",
    ]
    for b in benefits:
        story.append(Paragraph(f"  - {b}", st["Body"]))
    story.append(Spacer(1, 8))

    story.append(
        Paragraph("<b>How to Onboard Your Country with Kore Nation:</b>", st["H3"])
    )
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"To begin the onboarding process for {country}, follow these steps:",
            st["Body"],
        )
    )
    story.append(Spacer(1, 4))

    onboarding_steps = [
        f"<b>Step 1 — Register:</b> Visit the dedicated country onboarding portal at "
        f'<font color="#003DA5">{onboarding_url}</font> and complete the Sovereign '
        f"Member Registration Form on behalf of {country}.",
        "<b>Step 2 — Appoint a National Liaison:</b> Designate an authorised representative "
        "(typically the Governor or Deputy Governor of your central bank) as the primary "
        "Kore Nation liaison for your country. This representative will serve as the "
        "single point of contact for all vault and settlement matters.",
        "<b>Step 3 — Submit Sovereign Documentation:</b> Upload the required documents "
        "including: (a) Official government authorisation letter, (b) Central bank "
        "regulatory licence, (c) AML/CFT compliance certification, (d) KYC/EDD pack for "
        "the appointed liaison and key signatories.",
        "<b>Step 4 — Review &amp; Sign the Grant Agreement:</b> Once documentation is "
        "verified, your country will receive the Sovereign Grant Agreement for review "
        "and execution. This agreement formalises the grant amount, cost of capital terms "
        "(15% — 5% perpetual trade, 5% Kore Collective margin, 5% local partners), "
        "and the obligations of both parties.",
        "<b>Step 5 — Vault Activation:</b> Upon signing, your Sovereign Perpetual Vault "
        "will be activated. You will receive secure access credentials to the KoreNet "
        "Dashboard, Omnivision monitoring portal, and CoreLedger settlement interface.",
        "<b>Step 6 — Operational Handover:</b> A dedicated Kore Nation relationship manager "
        "will conduct a full operational handover including: vault access training, "
        "settlement procedures, SWIFT integration (PACS.008/PACS.009), multi-signature "
        "authorisation setup, and 24/7 support channel activation.",
        "<b>Step 7 — Go Live:</b> Your country's sovereign vault becomes fully operational. "
        "Cross-border settlements, treasury operations, and partner integrations can "
        "commence immediately across 125+ member nations.",
    ]
    for step in onboarding_steps:
        story.append(Paragraph(f"  {step}", st["Body"]))
        story.append(Spacer(1, 3))

    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Country Onboarding Portal:</b>", st["H3"]))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f'<b><font color="#003DA5" size="12">{onboarding_url}</font></b>',
            st["BodyCenter"],
        )
    )
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "For assistance with onboarding, contact: <b>onboarding@korenation.korenet.cloud</b>",
            st["BodyCenter"],
        )
    )
    story.append(Spacer(1, 8))

    story.append(
        Paragraph(
            "We look forward to welcoming your nation into the Kore Nation family and building "
            "a prosperous, sovereign financial future together.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("Respectfully yours,", st["Body"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph("<b>Bryan Wayne Maiden</b>", st["Body"]))
    story.append(Paragraph("Governor &amp; Primary Signatory", st["Body"]))
    story.append(Paragraph("Kore Nation  |  Kore Collective Pty Ltd", st["Body"]))
    story.append(Paragraph("Registration: 2020/118214/07", st["Body"]))
    story.append(
        Paragraph(
            "70 Kruger St, President Park AH, Midrand 1685, South Africa", st["Body"]
        )
    )
    story.append(Paragraph("Email: bryan@korenet.cloud", st["Body"]))
    story.append(Spacer(1, 8))

    # Seal
    if os.path.exists(SEAL_PATH):
        seal_img_h = 25 * mm
        seal_img_w = seal_img_h * (469 / 496)
        story.append(Image(SEAL_PATH, width=seal_img_w, height=seal_img_h))

    return story


def build_manifesto_section(bank_key, bank_config, st):
    """Build Kore Nation Manifesto section — branded and sealed."""
    story = []

    # Crest at top
    if os.path.exists(CREST_PATH):
        crest_img_h = 30 * mm
        crest_img_w = crest_img_h * (519 / 567)
        story.append(Image(CREST_PATH, width=crest_img_w, height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("KORE NATION MANIFESTO", st["Title"]))
    story.append(
        Paragraph("Shaping the Character of Africa — and the World", st["Subtitle"])
    )
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=12))

    story.append(Paragraph("<b>PREAMBLE</b>", st["H2"]))
    story.append(
        Paragraph(
            "We, the founders and stewards of Kore Nation, guided by an unwavering commitment to "
            "sovereignty, prosperity, and dignity for all peoples, do hereby declare our vision and "
            "principles for a new era of financial infrastructure.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>ARTICLE I — VISION</b>", st["H2"]))
    story.append(
        Paragraph(
            "Kore Nation envisions a world where every nation, regardless of size or economic standing, "
            "has access to sovereign-grade financial infrastructure. We believe that financial sovereignty "
            "is a fundamental right, not a privilege reserved for the few.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>ARTICLE II — MISSION</b>", st["H2"]))
    story.append(
        Paragraph(
            "Our mission is to build, deploy, and maintain perpetual sovereign vault facilities and "
            "settlement infrastructure for every central bank in the world, providing:",
            st["Body"],
        )
    )
    mission_items = [
        "Quantum-resistant security for sovereign assets",
        "Real-time cross-border settlement capabilities",
        "Full regulatory compliance (AML/CFT/FICA/FATF/Basel III-IV)",
        "Digital notarization and immutable audit trails",
        "Multi-signature governance with 2-of-4 threshold signing",
        "Interoperability with SWIFT, blockchain, and emerging payment rails",
    ]
    for item in mission_items:
        story.append(Paragraph(f"  - {item}", st["Body"]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>ARTICLE III — PRINCIPLES</b>", st["H2"]))
    principles = [
        (
            "<b>Sovereignty:</b>",
            "Every nation retains full sovereign control over its vault and assets. "
            "Kore Nation provides infrastructure, not governance.",
        ),
        (
            "<b>Transparency:</b>",
            "All operations are digitally verified, auditable, and subject to "
            "independent compliance review.",
        ),
        (
            "<b>Inclusivity:</b>",
            "No nation is excluded. From the largest economies to the smallest island "
            "states, every country has an equal right to participate.",
        ),
        (
            "<b>Perpetuity:</b>",
            "Infrastructure is designed to operate in perpetuity, not subject to "
            "political cycles or short-term interests.",
        ),
        (
            "<b>Security:</b>",
            "Quantum-resistant cryptography and multi-layered security protect every "
            "transaction and asset.",
        ),
        (
            "<b>Compliance:</b>",
            "Full adherence to international regulatory standards, including FATF "
            "recommendations, Basel accords, and local regulatory requirements.",
        ),
    ]
    for title, desc in principles:
        story.append(Paragraph(f"  {title} {desc}", st["Body"]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>ARTICLE IV — COMMITMENT TO AFRICA</b>", st["H2"]))
    story.append(
        Paragraph(
            "Born in South Africa, Kore Nation carries a special commitment to the African continent. "
            "We are dedicated to shaping the character of Africa by providing world-class financial "
            "infrastructure that empowers African nations to participate fully in the global economy "
            "on their own terms, with their own sovereign vaults, and under their own authority.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>ARTICLE V — GLOBAL REACH</b>", st["H2"]))
    story.append(
        Paragraph(
            "While rooted in Africa, Kore Nation's mandate is global. We serve 123 central banks "
            "across 5 regions — Africa, Asia-Pacific, Europe, the Americas, and the Middle East — "
            "providing each with equal access to sovereign financial infrastructure.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>ARTICLE VI — THE KORE COLLECTIVE</b>", st["H2"]))
    story.append(
        Paragraph(
            "Kore Collective Pty Ltd (Registration: 2020/118214/07), headquartered at 70 Kruger St, "
            "President Park AH, Midrand 1685, South Africa, serves as the operational custodian and "
            "administrator of the Kore Nation program. Under the governorship of Bryan Wayne Maiden, "
            "the Collective is responsible for technology, compliance, partnerships, and the day-to-day "
            "stewardship of the sovereign infrastructure.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 10))

    # Seal at bottom
    seal_elems = [Paragraph("SEALED AND VERIFIED", st["H2"])]
    if os.path.exists(SEAL_PATH):
        seal_img_h = 30 * mm
        seal_img_w = seal_img_h * (469 / 496)
        seal_elems.append(Image(SEAL_PATH, width=seal_img_w, height=seal_img_h))
        seal_elems.append(Spacer(1, 4))
    seal_elems.append(
        Paragraph(
            f"This Manifesto is sealed under the authority of Kore Nation on {TS_DATE}.",
            st["Body"],
        )
    )
    seal_elems.append(
        Paragraph(
            f"<b>Document Hash:</b> {gen_cert_hash('manifesto-korenation-' + TS_STR)}",
            st["Small"],
        )
    )
    story.append(KeepTogether(seal_elems))

    return story


def build_charter_section(bank_key, bank_config, st):
    """Build Kore Nation Charter section — branded and sealed."""
    story = []
    country = bank_config["country"]

    # Crest at top
    if os.path.exists(CREST_PATH):
        crest_img_h = 30 * mm
        crest_img_w = crest_img_h * (519 / 567)
        story.append(Image(CREST_PATH, width=crest_img_w, height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("KORE NATION CHARTER", st["Title"]))
    story.append(
        Paragraph("Sovereign Financial Infrastructure Charter", st["Subtitle"])
    )
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=12))

    story.append(
        Paragraph(
            f"This Charter establishes the terms and framework under which {country} participates "
            "in the Kore Nation Sovereign Financial Infrastructure Program.",
            st["Cert"],
        )
    )
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>CHAPTER 1 — ESTABLISHMENT</b>", st["H2"]))
    charter_items_1 = [
        (
            "1.1",
            "Kore Nation is established as a sovereign financial infrastructure cooperative, "
            "administered by Kore Collective Pty Ltd (Reg: 2020/118214/07).",
        ),
        (
            "1.2",
            f"This Charter grants {country} membership in the Kore Nation network, "
            "with all associated rights, privileges, and obligations.",
        ),
        (
            "1.3",
            "Membership is perpetual and may only be terminated by mutual written agreement "
            "between the member nation and the Kore Nation Governing Council.",
        ),
    ]
    for num, text in charter_items_1:
        story.append(Paragraph(f"<b>{num}</b> {text}", st["Body"]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>CHAPTER 2 — SOVEREIGN VAULT RIGHTS</b>", st["H2"]))
    charter_items_2 = [
        (
            "2.1",
            f"{country} is entitled to a dedicated Sovereign Perpetual Vault facility, "
            "fully funded by the Sovereign Grant allocated under this program.",
        ),
        (
            "2.2",
            "The vault operates under quantum-resistant security with multi-signature "
            "governance (2-of-4 threshold).",
        ),
        (
            "2.3",
            "All assets held in the vault remain the sovereign property of the member nation.",
        ),
        (
            "2.4",
            "Kore Nation provides infrastructure and custodial services only; it does not "
            "assume ownership of any sovereign assets.",
        ),
    ]
    for num, text in charter_items_2:
        story.append(Paragraph(f"<b>{num}</b> {text}", st["Body"]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>CHAPTER 3 — FINANCIAL TERMS</b>", st["H2"]))
    grant_usd = bank_config.get(
        "grant_amount_usd", bank_config["surety_amount_usd_equiv"]
    )
    charter_items_3 = [
        (
            "3.1",
            f"The Sovereign Grant of {fmt_amount(grant_usd, 'USD')} is provided as "
            "infrastructure capital, not as a loan or debt instrument.",
        ),
        (
            "3.2",
            "A cost of capital of 15% per annum applies, distributed as: 5% perpetual trade "
            "coverage, 5% Kore Collective margin, 5% local partners and intermediaries.",
        ),
        ("3.3", "The Grant has no maturity date and operates in perpetuity."),
        (
            "3.4",
            "The Callable Surety Bond may be called at any time by the holder for "
            "immediate repayment of the principal amount.",
        ),
    ]
    for num, text in charter_items_3:
        story.append(Paragraph(f"<b>{num}</b> {text}", st["Body"]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>CHAPTER 4 — GOVERNANCE</b>", st["H2"]))
    charter_items_4 = [
        (
            "4.1",
            "The Kore Nation Governing Council consists of the Governor (BW Maiden), "
            "the Kore Society Sovereign DAO Cooperative, the Chief Security Officer (General Benjii), "
            "and a rotating Notary Public.",
        ),
        (
            "4.2",
            "All material decisions require multi-signature authorization (2-of-4).",
        ),
        (
            "4.3",
            "Member nations may appoint a local representative to liaise with the Governing Council.",
        ),
        (
            "4.4",
            "Dispute resolution is conducted through International Arbitration (LCIA).",
        ),
    ]
    for num, text in charter_items_4:
        story.append(Paragraph(f"<b>{num}</b> {text}", st["Body"]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>CHAPTER 5 — COMPLIANCE & REGULATORY</b>", st["H2"]))
    charter_items_5 = [
        (
            "5.1",
            "All operations under this Charter comply with FATF recommendations, "
            "Basel III/IV capital requirements, and applicable local regulations.",
        ),
        ("5.2", "AML/CFT screening is performed on all transactions."),
        (
            "5.3",
            "Member nations are required to maintain compliance with their local "
            "regulatory authorities.",
        ),
        (
            "5.4",
            f"For {country}, the primary regulatory authority is "
            f"{bank_config['regulatory_authority']} and the compliance authority is "
            f"{bank_config['compliance_authority']}.",
        ),
    ]
    for num, text in charter_items_5:
        story.append(Paragraph(f"<b>{num}</b> {text}", st["Body"]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>CHAPTER 6 — TECHNOLOGY & SECURITY</b>", st["H2"]))
    charter_items_6 = [
        (
            "6.1",
            "Vault infrastructure utilizes quantum-resistant cryptographic algorithms.",
        ),
        (
            "6.2",
            "All transactions are SWIFT-compliant (ISO 20022 / PACS.008 / PACS.009).",
        ),
        ("6.3", "Digital notarization ensures immutable, verifiable audit trails."),
        (
            "6.4",
            "Real-time settlement is available across all Kore Nation member vaults.",
        ),
    ]
    for num, text in charter_items_6:
        story.append(Paragraph(f"<b>{num}</b> {text}", st["Body"]))
    story.append(Spacer(1, 10))

    # Seal and Authorization
    seal_auth = [Paragraph("CHARTER AUTHORIZATION & SEAL", st["H2"])]
    if os.path.exists(SEAL_PATH):
        seal_img_h = 30 * mm
        seal_img_w = seal_img_h * (469 / 496)
        seal_auth.append(Image(SEAL_PATH, width=seal_img_w, height=seal_img_h))
        seal_auth.append(Spacer(1, 4))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Date:", TS_DATE],
        ["Seal:", "KORE NATION OFFICIAL SEAL APPLIED"],
        ["Charter Status:", "RATIFIED AND IN FORCE"],
    ]
    seal_auth.append(
        Paragraph(
            f"This Charter is ratified and sealed under the authority of Kore Nation on {TS_DATE}, "
            f"granting {country} full membership in the Kore Nation Sovereign Financial "
            "Infrastructure Program.",
            st["Body"],
        )
    )
    seal_auth.append(Spacer(1, 4))
    seal_auth.append(_make_table(auth_data))
    seal_auth.append(Spacer(1, 4))
    seal_auth.append(
        Paragraph(
            f"<b>Charter Hash:</b> {gen_cert_hash('charter-' + bank_key + '-' + TS_STR)}",
            st["Small"],
        )
    )
    story.append(KeepTogether(seal_auth))

    return story


# --- Consolidated PDF Builder -------------------------------------------------


def generate_consolidated_vault_pdf(
    bank_key, bank_config, output_dir, include_country_binder=False
):
    """Generate a single consolidated PDF containing all sections for one vault."""
    st = get_styles()
    filename = os.path.join(
        output_dir, f"{bank_key}_Consolidated_Vault_Documentation_{TS_STR}.pdf"
    )

    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=32 * mm,
        bottomMargin=20 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )

    def on_page(cv, d):
        kore_nation_header_footer(
            cv, d, bank_config, f"{bank_config['short_name']} VAULT DOCUMENTATION"
        )

    story = []

    # Section 1: Surety Bond Certificate
    story.extend(build_surety_bond_section(bank_key, bank_config, st))
    story.append(PageBreak())

    # Section 2: Bank Issued Certificate
    story.extend(build_bank_issued_certificate_section(bank_key, bank_config, st))
    story.append(PageBreak())

    # Section 3: KoreNation Certificate
    story.extend(build_korenation_certificate_section(bank_key, bank_config, st))
    story.append(PageBreak())

    # Section 4: Vault Summary
    story.extend(build_vault_summary_section(bank_key, bank_config, st))
    story.append(PageBreak())

    # Section 5: Basic Ops Handbook
    story.extend(build_ops_handbook_section(bank_key, bank_config, st))
    story.append(PageBreak())

    # Section 6: Black Screen
    story.extend(build_black_screen_section(bank_key, bank_config, st, output_dir))
    story.append(PageBreak())

    # Section 7: PACS.008 Customer Copy
    story.extend(build_pacs008_section(bank_key, bank_config, st))

    # --- Country Binder sections (only for global central bank PDFs) ----------
    if include_country_binder:
        story.append(PageBreak())

        # Section 8: Grant Certificate
        story.extend(build_grant_certificate_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 9: Invitation Letter
        story.extend(build_invitation_letter_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 10: Kore Nation Manifesto
        story.extend(build_manifesto_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 11: Kore Nation Charter
        story.extend(build_charter_section(bank_key, bank_config, st))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"  Consolidated PDF: {filename}")
    return filename


# --- Main ---------------------------------------------------------------------


def main():
    """Generate one consolidated PDF per vault for both Bidvest and BCA banks."""
    print("=" * 80)
    print("KORE NATION  |  VAULT DOCUMENTATION GENERATOR")
    print(f"Timestamp: {TS_DISPLAY}")
    print("=" * 80)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    all_files = {}

    for bank_key, bank_config in BANK_CONFIGS.items():
        print(f"\n{'_' * 80}")
        print(f"Generating consolidated document for: {bank_config['bank_name']}")
        print(f"{'_' * 80}")

        bank_dir = ensure_output_dir(bank_key)

        pdf_path = generate_consolidated_vault_pdf(bank_key, bank_config, bank_dir)
        all_files[bank_key] = [pdf_path]

    # Generate manifest
    manifest = {
        "generator": "Kore Nation Vault Documentation Generator",
        "timestamp": TS_DISPLAY,
        "format": "Single consolidated PDF per vault",
        "banks": {},
    }
    for bank_key, files in all_files.items():
        manifest["banks"][bank_key] = {
            "bank_name": BANK_CONFIGS[bank_key]["bank_name"],
            "vault_id": BANK_CONFIGS[bank_key]["vault_id"],
            "documents": [os.path.basename(f) for f in files],
        }

    manifest_path = os.path.join(
        OUTPUT_DIR, f"vault_documentation_manifest_{TS_STR}.json"
    )
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"\n{'=' * 80}")
    print("GENERATION COMPLETE")
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Manifest: {manifest_path}")
    print(f"Total banks: {len(all_files)}")
    print(f"Total consolidated PDFs: {sum(len(v) for v in all_files.values())}")
    print(f"{'=' * 80}")


if __name__ == "__main__":
    main()
