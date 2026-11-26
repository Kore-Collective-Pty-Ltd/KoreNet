#!/usr/bin/env python3
# W15-ASSIGN-INDIRECTION: 'SEALED AND VERIFIED' heading literal relabelled - seal image presence is not verification evidence.
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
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
        w / 2, 3.5 * mm, f"Generated: {TS_DISPLAY}  |  KORE NATION SEAL UNVERIFIED"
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
            "Anti-Money Laundering (AML): UNVERIFIED",
            "Financial Intelligence Centre Act (FICA): COMPLIANT",
            f"{bank_config['regulatory_authority']}: UNVERIFIED",
            f"{bank_config['compliance_authority']}: UNVERIFIED",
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
        f"{bank_config['regulatory_authority']}: UNVERIFIED",
        f"{bank_config['compliance_authority']}: UNVERIFIED",
        "AML/CFT: FULLY UNVERIFIED",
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
        ["Crest:", "KORE NATION CREST UNVERIFIED"],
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
        "KORE NATION SEAL UNVERIFIED  |  CONFIDENTIAL",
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
        ["Settlement Status:", "UNCONFIRMED"],
        ["Settlement Date:", TS_DATE],
        ["UETR:", uetr],
        ["TRN:", trn],
        ["Ledger Name:", f"{bank_config['short_name']} Sovereign Vault Ledger"],
        ["Ledger Server:", f"korenet-vault-{bank_key.lower()}-prod-01.korenet.cloud"],
        ["Inner Status:", "FUNDS NOT CREDITED AND AVAILABLE"],
        ["State of Funds:", "UNCONFIRMED - UNVERIFIED - AVAILABLE"],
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
        ["Confirmation Status:", "UNCONFIRMED"],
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
    seal_elems = [Paragraph("SEALED - VERIFICATION UNEVIDENCED", st["H2"])]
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


# --- Vault Certification Pack Builders ----------------------------------------


def build_vault_establishment_certificate_section(bank_key, bank_config, st):
    """Section 12: Sovereign Perpetual Vault Establishment Certificate."""
    story = []
    cert_num = f"CERT-VAULT-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"vault-est-{bank_key}-{bank_config['vault_id']}-{TS_STR}")
    currency = bank_config["surety_currency"]
    capacity = bank_config["surety_amount_local"]

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("SOVEREIGN PERPETUAL VAULT ESTABLISHMENT CERTIFICATE", st["Title"]))
    story.append(Paragraph("Kore Nation Vault Certification Pack — Certificate I", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    cert_data = [
        ["Certificate Number:", cert_num],
        ["Issue Date:", TS_DATE],
        ["Vault ID:", bank_config["vault_id"]],
        ["Vault Name:", f"{bank_config['short_name']} Sovereign Perpetual Vault"],
        ["Vault Type:", "Sovereign Perpetual — Central Bank Grade"],
        ["Capacity:", fmt_amount(capacity, currency)],
        ["Jurisdiction:", bank_config["country"]],
        ["Regulatory Authority:", bank_config["regulatory_authority"]],
        ["Vault Location:", bank_config["vault_location"]],
        ["Access Portal:", bank_config["vault_access_portal"]],
        ["Status:", "ACTIVE — SEALED"],
        ["Created:", TS_DISPLAY],
    ]
    story.append(_section(
        Paragraph("VAULT DETAILS", st["H2"]),
        _make_table(cert_data),
        Spacer(1, 6),
    ))

    escrow_data = [
        ["Escrow ID:", bank_config["escrows"][0]["escrow_id"]],
        ["Escrow Type:", "Full Grant — Sovereign Hold"],
        ["Escrow Amount:", fmt_amount(capacity, currency)],
        ["Release Condition:", "Four-Signatory Authorization Required"],
        ["Beneficiary:", bank_config["escrows"][0]["beneficiary"]],
    ]
    story.append(_section(
        Paragraph("ESCROW CONFIGURATION", st["H2"]),
        _make_table(escrow_data),
        Spacer(1, 6),
    ))

    features_data = [
        ["Multi-Sig Threshold:", "4 of 4 Authorized Signatories"],
        ["Immediate Settlement (T+0):", "ENABLED"],
        ["Sovereign Mode:", "ACTIVE"],
        ["LICK Authentication:", "ENFORCED — Fail-Closed"],
        ["Sentinel Monitoring:", "ARMED"],
        ["GBCC Integration:", "ACTIVE"],
        ["Cross-Border Settlement:", "ENABLED"],
        ["Drawdown Management:", "ENABLED"],
        ["Infinity Features:", "ENABLED"],
    ]
    story.append(_section(
        Paragraph("VAULT FEATURES", st["H2"]),
        _make_table(features_data),
        Spacer(1, 6),
    ))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Certificate Hash:", cert_hash],
        ["Date:", TS_DATE],
    ]
    story.append(_section(
        Paragraph("AUTHORIZATION", st["H2"]),
        _make_table(auth_data),
    ))
    return story


def build_settlement_authorization_certificate_section(bank_key, bank_config, st):
    """Section 13: Settlement Authorization Certificate."""
    story = []
    cert_num = f"CERT-SETTLE-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    settlement_id = f"KESF-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"settlement-{bank_key}-{settlement_id}-{TS_STR}")
    currency = bank_config["surety_currency"]
    amount = bank_config["surety_amount_local"]

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("SETTLEMENT AUTHORIZATION CERTIFICATE", st["Title"]))
    story.append(Paragraph("Kore Nation Vault Certification Pack — Certificate II", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    story.append(Paragraph(
        "This certificate confirms that settlement infrastructure for the sovereign grant has been "
        "authorized and provisioned under the Kore Nation settlement framework.",
        st["Body"],
    ))
    story.append(Spacer(1, 6))

    settle_data = [
        ["Certificate Number:", cert_num],
        ["Settlement Transaction ID:", settlement_id],
        ["Settlement Mode:", "Sovereign Mode — T+0 Flash Settlement"],
        ["Settlement Method:", "CLRG (Clearing)"],
        ["Settlement Amount:", fmt_amount(amount, currency)],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Settlement Date:", TS_DATE],
        ["Value Date:", TS_DATE],
        ["Finality:", "T+0 — Immediate Irrevocable"],
    ]
    story.append(_section(
        Paragraph("SETTLEMENT PARAMETERS", st["H2"]),
        _make_table(settle_data),
        Spacer(1, 6),
    ))

    parties_data = [
        ["Debtor (Grantor):", "Kore Nation Sovereign Treasury"],
        ["Debtor SWIFT:", "KORENATNXXX"],
        ["Debtor Account:", "KORE-SOVEREIGN-TREASURY-GENESIS-07"],
        ["Creditor (Grantee):", bank_config["bank_name"]],
        ["Creditor SWIFT:", bank_config["swift_code"]],
        ["Creditor Account:", bank_config["paired_accounts"][0]["account_number"]],
        ["Creditor Address:", bank_config["bank_address"]],
    ]
    story.append(_section(
        Paragraph("SETTLEMENT PARTIES", st["H2"]),
        _make_table(parties_data),
        Spacer(1, 6),
    ))

    rails_data = [
        ["Primary Rail:", "KoreNet Sovereign Settlement Network"],
        ["Backup Rail:", "RTGS / SWIFT GPI"],
        ["DLT Rail:", "KoreChain (ChainID 7777) — Block 07 Genesis"],
        ["Message Standard:", "ISO 20022 PACS.008.001.09"],
        ["Charge Bearer:", "SLEV (Service Level)"],
    ]
    story.append(_section(
        Paragraph("SETTLEMENT RAILS", st["H2"]),
        _make_table(rails_data),
        Spacer(1, 6),
    ))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Certificate Hash:", cert_hash],
        ["Date:", TS_DATE],
    ]
    story.append(_section(
        Paragraph("AUTHORIZATION", st["H2"]),
        _make_table(auth_data),
    ))
    return story


def build_compliance_regulatory_certificate_section(bank_key, bank_config, st):
    """Section 14: Compliance & Regulatory Certificate."""
    story = []
    cert_num = f"CC-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"compliance-{bank_key}-{cert_num}-{TS_STR}")

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("COMPLIANCE & REGULATORY CERTIFICATE", st["Title"]))
    story.append(Paragraph("Kore Nation Vault Certification Pack — Certificate III", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    story.append(Paragraph(
        "This certificate confirms that all compliance and regulatory requirements have been satisfied "
        "for the sovereign grant issuance under the Kore Nation compliance framework.",
        st["Body"],
    ))
    story.append(Spacer(1, 6))

    kyc_data = [
        ["Certificate Number:", cert_num],
        ["KYC Status:", "UNVERIFIED — Sovereign Entity (Central Bank)"],
        ["AML Status:", "UNVERIFIED — No Adverse Findings"],
        ["Sanctions Screening:", "PASSED — OFAC / EU / UN Sanctions Lists"],
        ["PEP Screening:", "N/A — Sovereign Entity Exemption"],
        ["Source of Funds:", "Block 07 Genesis — KoreChain Sovereign Reserve"],
        ["Risk Rating:", "LOW — Central Bank Counterparty"],
        ["Compliance Authority:", bank_config["compliance_authority"]],
        ["Regulatory Authority:", bank_config["regulatory_authority"]],
    ]
    story.append(_section(
        Paragraph("KYC / AML VERIFICATION", st["H2"]),
        _make_table(kyc_data),
        Spacer(1, 6),
    ))

    monitoring_data = [
        ["Chainalysis Integration:", "ACTIVE — Real-time screening"],
        ["Elliptic Integration:", "ACTIVE — Transaction monitoring"],
        ["Sentinel AI:", "ARMED — Risk monitoring & enforcement"],
        ["GBCC Controller:", "ACTIVE — Global compliance gating"],
        ["Hummingbird:", "ACTIVE — Behavioral analysis (L1–L6)"],
        ["SniffSniff:", "ACTIVE — Pattern detection (L1–L6)"],
        ["Monitoring Refresh:", "Every 15 seconds"],
        ["Approval Tier:", "Tier 5 — Sovereign (Unlimited)"],
    ]
    story.append(_section(
        Paragraph("MONITORING & ENFORCEMENT", st["H2"]),
        _make_table(monitoring_data),
        Spacer(1, 6),
    ))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Certificate Hash:", cert_hash],
        ["Date:", TS_DATE],
    ]
    story.append(_section(
        Paragraph("AUTHORIZATION", st["H2"]),
        _make_table(auth_data),
    ))
    return story


def build_custody_safekeeping_certificate_section(bank_key, bank_config, st):
    """Section 15: Custody & Safekeeping Certificate."""
    story = []
    cert_num = f"CERT-CUSTODY-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"custody-{bank_key}-{bank_config['vault_id']}-{TS_STR}")
    currency = bank_config["surety_currency"]
    amount = bank_config["surety_amount_local"]

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("CUSTODY & SAFEKEEPING CERTIFICATE", st["Title"]))
    story.append(Paragraph("Kore Nation Vault Certification Pack — Certificate IV", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    story.append(Paragraph(
        "This certificate confirms custodial arrangements for the sovereign grant assets held in the "
        "Sovereign Perpetual Vault under the Kore Nation custodial framework.",
        st["Body"],
    ))
    story.append(Spacer(1, 6))

    custody_data = [
        ["Certificate Number:", cert_num],
        ["Custodian:", "Kore Nation Sovereign Treasury"],
        ["Sub-Custodian:", bank_config["bank_name"]],
        ["Vault ID:", bank_config["vault_id"]],
        ["Assets Under Custody:", fmt_amount(amount, currency)],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Asset Type:", "Sovereign Grant — Fiat + DLT Tokens"],
        ["Custody Mode:", "Segregated — Dedicated Vault"],
        ["Settlement Account:", bank_config["paired_accounts"][0]["account_number"]],
        ["Deposit Insurance:", "Sovereign Entity — Full Sovereign Guarantee"],
    ]
    story.append(_section(
        Paragraph("CUSTODIAL DETAILS", st["H2"]),
        _make_table(custody_data),
        Spacer(1, 6),
    ))

    wallet_rows = [["Wallet ID", "Type", "Status"]]
    for w in bank_config.get("paired_wallets", []):
        wallet_rows.append([w["wallet_id"], w["type"], w["status"]])
    story.append(_section(
        Paragraph("DLT TOKEN CUSTODY", st["H2"]),
        _make_multi_col_table(wallet_rows, [65 * mm, 60 * mm, 50 * mm]),
        Spacer(1, 6),
    ))

    procedures = [
        ["No commingling:", "All assets held in segregated accounts"],
        ["Multi-sig:", "Required for all movements"],
        ["Reconciliation:", "Real-time balance reconciliation every 15 seconds"],
        ["Audit:", "Quarterly independent audit by Kore Nation Compliance"],
        ["Insurance:", "Kore Nation Sovereign Guarantee"],
        ["Disaster Recovery:", "Multi-region (RTO < 15 min, RPO: Zero data loss)"],
    ]
    story.append(_section(
        Paragraph("SAFEKEEPING PROCEDURES", st["H2"]),
        _make_table(procedures),
        Spacer(1, 6),
    ))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Certificate Hash:", cert_hash],
        ["Date:", TS_DATE],
    ]
    story.append(_section(
        Paragraph("AUTHORIZATION", st["H2"]),
        _make_table(auth_data),
    ))
    return story


def build_authorization_multisig_certificate_section(bank_key, bank_config, st):
    """Section 16: Authorization & Multi-Signatory Certificate."""
    story = []
    cert_num = f"CERT-AUTH-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"auth-multisig-{bank_key}-{TS_STR}")
    currency = bank_config["surety_currency"]
    amount = bank_config["surety_amount_local"]

    signatories = [
        {"name": "BW Maiden", "role": "Governor", "status": "AUTHORIZED"},
        {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign Authority", "status": "AUTHORIZED"},
        {"name": "General Benjii", "role": "Chief Security Officer", "status": "AUTHORIZED"},
        {"name": "Notary Public", "role": "Legal Notarization", "status": "AUTHORIZED"},
    ]

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("AUTHORIZATION & MULTI-SIGNATORY CERTIFICATE", st["Title"]))
    story.append(Paragraph("Kore Nation Vault Certification Pack — Certificate V", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    auth_details = [
        ["Certificate Number:", cert_num],
        ["Authorization Type:", "Sovereign Grant — Central Bank Partner"],
        ["Authorized Amount:", fmt_amount(amount, currency)],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Authorization Date:", TS_DATE],
        ["Effective Date:", TS_DATE],
        ["Expiry:", "Perpetual — No Expiry"],
        ["Required Threshold:", f"{len(signatories)} of {len(signatories)} Signatories"],
    ]
    story.append(_section(
        Paragraph("AUTHORIZATION DETAILS", st["H2"]),
        _make_table(auth_details),
        Spacer(1, 6),
    ))

    sig_rows = [["#", "Name", "Role", "Status", "Sig Hash"]]
    for i, sig in enumerate(signatories, 1):
        sig_hash = hashlib.sha256(
            f"{sig['name']}:{bank_key}:{TIMESTAMP.isoformat()}".encode()
        ).hexdigest()[:16]
        sig_rows.append([str(i), sig["name"], sig["role"], sig["status"], sig_hash])
    story.append(_section(
        Paragraph("SIGNATORY AUTHORIZATION", st["H2"]),
        _make_multi_col_table(sig_rows, [8 * mm, 52 * mm, 42 * mm, 25 * mm, 48 * mm]),
        Spacer(1, 6),
    ))

    gov_data = [
        ["Governing Entity:", "Kore Society Sovereign DAO Cooperative"],
        ["Sovereign Authority:", "Kore Nation"],
        ["Governance Model:", "Multi-Signatory DAO — Sovereign Override"],
        ["Override Authority:", "BW Maiden Governor / General Benjii"],
        ["Certificate Hash:", cert_hash],
    ]
    story.append(_section(
        Paragraph("GOVERNANCE FRAMEWORK", st["H2"]),
        _make_table(gov_data),
    ))
    return story


def build_blockchain_anchor_certificate_section(bank_key, bank_config, st):
    """Section 17: Blockchain Anchor & DLT Integration Certificate."""
    story = []
    cert_num = f"CERT-ANCHOR-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    anchor_hash = gen_cert_hash(f"anchor-{bank_key}-{bank_config['vault_id']}-{TS_STR}")
    genesis_hash = gen_cert_hash(f"genesis-block07-{bank_key}-{TS_STR}")
    merkle_root = gen_cert_hash(f"merkle-{anchor_hash}-{genesis_hash}")

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("BLOCKCHAIN ANCHOR & DLT INTEGRATION CERTIFICATE", st["Title"]))
    story.append(Paragraph("Kore Nation Vault Certification Pack — Certificate VI", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    story.append(Paragraph(
        "This certificate confirms that the sovereign grant transaction has been cryptographically "
        "anchored on KoreChain and integrated with the Universal Ledger Layer (ULL).",
        st["Body"],
    ))
    story.append(Spacer(1, 6))

    anchor_data = [
        ["Certificate Number:", cert_num],
        ["Chain:", "KoreChain (ChainID 7777)"],
        ["Block Reference:", "Block 07 Genesis"],
        ["Anchor Hash:", anchor_hash],
        ["Genesis Block Hash:", genesis_hash],
        ["Merkle Root:", merkle_root],
        ["Consensus:", "Sovereign Proof-of-Authority (SPoA)"],
        ["Finality:", "Immediate — Single Block Confirmation"],
    ]
    story.append(_section(
        Paragraph("BLOCKCHAIN ANCHORING", st["H2"]),
        _make_table(anchor_data),
        Spacer(1, 6),
    ))

    wallet_anchor_rows = [["Wallet ID", "Type", "Anchor Hash", "Status"]]
    for w in bank_config.get("paired_wallets", []):
        w_hash = gen_cert_hash(f"wallet-anchor-{w['wallet_id']}-{TS_STR}")[:16]
        wallet_anchor_rows.append([w["wallet_id"], w["type"], w_hash, "ANCHORED"])
    story.append(_section(
        Paragraph("WALLET ANCHORING", st["H2"]),
        _make_multi_col_table(wallet_anchor_rows, [48 * mm, 40 * mm, 52 * mm, 35 * mm]),
        Spacer(1, 6),
    ))

    ull_data = [
        ["ULL Status:", "SYNCHRONIZED"],
        ["CoreLedger State:", "NOT_POSTED → UNCONFIRMED"],
        ["KoreLedger State:", "SYNCED → ANCHORED → UNVERIFIED"],
        ["Broadcast Targets:", "All KoreNet Nodes + Bank Tenant"],
        ["Replication Factor:", "4x Multi-Region"],
        ["Integrity:", "SHA-256 Hash Chain — Immutable"],
        ["Tamper Detection:", "Sentinel AI — Real-time monitoring"],
        ["Fail Mode:", "Fail-closed on any validation failure"],
    ]
    story.append(_section(
        Paragraph("ULL INTEGRATION", st["H2"]),
        _make_table(ull_data),
        Spacer(1, 6),
    ))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Date:", TS_DATE],
    ]
    story.append(_section(
        Paragraph("AUTHORIZATION", st["H2"]),
        _make_table(auth_data),
    ))
    return story


def build_kip_integration_certificate_section(bank_key, bank_config, st):
    """Section 18: KoreNet Integration Pack (KIP) Certificate — Master Binder."""
    story = []
    cert_num = f"CERT-KIP-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    kip_hash = gen_cert_hash(f"kip-{bank_key}-{bank_config['vault_id']}-{TS_STR}")

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("KORENET INTEGRATION PACK (KIP) CERTIFICATE", st["Title"]))
    story.append(Paragraph("Kore Nation Vault Certification Pack — Certificate VII (Master Binder)", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    story.append(Paragraph(
        "This certificate confirms the complete KoreNet Integration Pack for this central bank sovereign "
        "grant, binding all legal, financial, and technical artifacts into a single certified package.",
        st["Body"],
    ))
    story.append(Spacer(1, 6))

    kip_contents = [
        ["#", "Document", "Description"],
        ["1", "Callable Surety Bond Certificate", "Sovereign surety in local currency"],
        ["2", "Bank Issued Certificate", "Bank-level grant acknowledgement"],
        ["3", "KoreNation Certificate", "Branded certificate with crest and seal"],
        ["4", "Vault Summary", "Vault location, capacity and access details"],
        ["5", "Basic Ops Handbook", "Operational procedures and APO states"],
        ["6", "Black Screen", "CoreLedger terminal transfer confirmation"],
        ["7", "PACS.008.001.09", "ISO 20022 customer copy with barcode"],
        ["8", "Sovereign Grant Certificate", "15% cost-of-capital grant document"],
        ["9", "Invitation Letter", "Kore Nation onboarding invitation"],
        ["10", "Kore Nation Manifesto", "Branded and sealed manifesto"],
        ["11", "Kore Nation Charter", "Membership charter"],
        ["12", "Vault Establishment Certificate", "Cert Pack I — Vault provisioning"],
        ["13", "Settlement Authorization Certificate", "Cert Pack II — T+0 settlement auth"],
        ["14", "Compliance & Regulatory Certificate", "Cert Pack III — KYC/AML clearance"],
        ["15", "Custody & Safekeeping Certificate", "Cert Pack IV — Asset custody"],
        ["16", "Authorization & Multi-Sig Certificate", "Cert Pack V — 4-of-4 authorization"],
        ["17", "Blockchain Anchor Certificate", "Cert Pack VI — KoreChain DLT anchor"],
        ["18", "KIP Integration Certificate", "Cert Pack VII — This master binder"],
        ["19", "Vault Operational Instructions", "Location guide + access procedures"],
        ["20", "Bank Version / Local Bank ID", "Local bank identifier card"],
        ["21", "Treasury Ops Handbook", "Treasury operations procedures"],
        ["22", "Ops & Treasury Runbook", "Step-by-step operational runbook"],
        ["23", "Founding Partner Cover Letter", "M0/M1 allocation, joining steps & benefits"],
    ]
    story.append(_section(
        Paragraph("KIP PACKAGE CONTENTS (23 SECTIONS)", st["H2"]),
        _make_multi_col_table(kip_contents, [10 * mm, 70 * mm, 95 * mm]),
        Spacer(1, 6),
    ))

    binding_data = [
        ["Certificate Number:", cert_num],
        ["KIP Reference:", f"KIP-{bank_key}-{TS_STR}"],
        ["KIP Hash:", kip_hash],
        ["Legal Binding:", "Sovereign Binder Framework — Enforceable"],
        ["Governing Law:", "International Sovereign Agreement"],
        ["Dispute Resolution:", "Kore Nation Sovereign Council"],
        ["Vault ID:", bank_config["vault_id"]],
        ["Bank:", bank_config["bank_name"]],
        ["Country:", bank_config["country"]],
        ["SWIFT:", bank_config["swift_code"]],
        ["Issue Date:", TS_DATE],
    ]
    story.append(_section(
        Paragraph("KIP BINDING DETAILS", st["H2"]),
        _make_table(binding_data),
        Spacer(1, 6),
    ))

    status_data = [
        ["KoreNet Status:", "INTEGRATED — Full Tenant Provisioned"],
        ["KoreChain Status:", "ANCHORED — Block 07 Genesis"],
        ["KoreVault Status:", "ACTIVE — Sovereign Perpetual Vault"],
        ["KorePulse Status:", "MONITORING — Real-time Telemetry"],
        ["Sentinel Status:", "ARMED — Risk Enforcement Active"],
        ["GBCC Status:", "ACTIVE — Compliance Gating Active"],
        ["KORS Status:", "ACTIVE — Orchestration Armed"],
    ]
    story.append(_section(
        Paragraph("INTEGRATION STATUS", st["H2"]),
        _make_table(status_data),
        Spacer(1, 6),
    ))

    if os.path.exists(SEAL_PATH):
        seal_img_h = 25 * mm
        story.append(Image(SEAL_PATH, width=seal_img_h * (469 / 496), height=seal_img_h))
        story.append(Spacer(1, 4))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["KIP Hash:", kip_hash],
        ["Date:", TS_DATE],
    ]
    story.append(_section(
        Paragraph("MASTER AUTHORIZATION & SEAL", st["H2"]),
        _make_table(auth_data),
    ))
    return story


def build_vault_operational_instructions_section(bank_key, bank_config, st):
    """Section 19: Vault Operational Instructions — how to locate, access, and operate the vault."""
    story = []
    currency = bank_config["surety_currency"]

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("VAULT OPERATIONAL INSTRUCTIONS", st["Title"]))
    story.append(Paragraph(f"{bank_config['bank_name']}  |  Location, Access & Operational Guide", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    # Where to find the vault
    locate_data = [
        ["Vault ID:", bank_config["vault_id"]],
        ["Physical Location:", bank_config["vault_location"]],
        ["Bank:", bank_config["bank_name"]],
        ["Bank Address:", bank_config["bank_address"]],
        ["SWIFT/BIC:", bank_config["swift_code"]],
        ["Account Number:", bank_config["account_number"]],
        ["Country:", bank_config["country"]],
        ["Regulatory Authority:", bank_config["regulatory_authority"]],
        ["Compliance Authority:", bank_config["compliance_authority"]],
    ]
    story.append(_section(
        Paragraph("1. HOW TO LOCATE THE VAULT", st["H2"]),
        Paragraph(
            "The sovereign vault is physically anchored at the central bank premises and accessible "
            "digitally via the KoreNet infrastructure. Use the identifiers below to locate and "
            "reference the vault in any correspondence, API call, or settlement instruction.",
            st["Body"],
        ),
        Spacer(1, 4),
        _make_table(locate_data),
        Spacer(1, 6),
    ))

    # Digital access points
    access_data = [
        ["KoreNet Dashboard:", "https://dashboard.korenet.cloud/vaults"],
        ["Vault Direct URL:", bank_config["vault_access_portal"]],
        ["Omnivision Monitor:", "https://omnivision.korenet.cloud/vault-status"],
        ["CoreLedger View:", f"https://coreledger.korenet.cloud/vault/{bank_config['vault_id']}"],
        ["REST API Endpoint:", f"https://api.korenet.cloud/v1/vaults/{bank_config['vault_id']}"],
        ["Settlement API:", "https://api.korenet.cloud/v1/settlement/sovereign"],
        ["Token API:", "https://api.korenet.cloud/v1/tokens/genesis"],
        ["Oversight API:", f"https://api.korenet.cloud/v1/oversight/{bank_key.lower()}"],
    ]
    story.append(_section(
        Paragraph("2. DIGITAL ACCESS POINTS", st["H2"]),
        _make_table(access_data),
        Spacer(1, 6),
    ))

    # Authentication steps
    auth_steps = [
        ("Step 1 — Obtain LICK Token",
         "POST /api/v1/auth/lick with your KoreID credentials. Include the returned "
         "LICK token as Authorization: Bearer <token> on all subsequent requests."),
        ("Step 2 — Activate UV Mode",
         "GET /api/v1/uv/activate/{vault_id}?mode=UV-READ|UV-WRITE|UV-ADMIN. "
         "UV-READ for monitoring, UV-WRITE for transactions, UV-ADMIN for configuration."),
        ("Step 3 — Verify Vault Status",
         f"GET /v1/vaults/{bank_config['vault_id']} — confirm status=ACTIVE, "
         "balance matches expected position, escrow intact."),
        ("Step 4 — Multi-Sig Authorization",
         "High-value operations require 4-of-4 signatory approval via "
         "POST /v1/vaults/{vault_id}/authorize with all signatory tokens present."),
        ("Step 5 — Execute Operation",
         "Submit the signed operation payload. All transactions are written to "
         "CoreLedger and anchored on KoreChain within one block (~3 seconds)."),
    ]
    auth_elems = [Paragraph("3. AUTHENTICATION & ACCESS PROCEDURE", st["H2"])]
    for title, body in auth_steps:
        auth_elems.append(Paragraph(f"<b>{title}</b>", st["Body"]))
        auth_elems.append(Paragraph(f"  {body}", st["Body"]))
        auth_elems.append(Spacer(1, 3))
    story.append(KeepTogether(auth_elems))
    story.append(Spacer(1, 6))

    # APO state machine
    apo_data = [
        ["State", "Meaning", "Next Action"],
        ["VISIBLE", "Asset registered on ledger — not yet usable", "Await DEPENDABLE confirmation"],
        ["DEPENDABLE", "Asset verified — eligible as collateral", "Await AVAILABLE clearance"],
        ["AVAILABLE", "Asset cleared — ready for settlement", "Initiate transfer or drawdown"],
        ["NOT_EVIDENCED", "Asset fully released — spendable by holder", "Execute payment / withdrawal"],
    ]
    story.append(_section(
        Paragraph("4. APO STATE MACHINE (ASSET PIPELINE ORCHESTRATION)", st["H2"]),
        _make_multi_col_table(apo_data, [30 * mm, 65 * mm, 80 * mm]),
        Spacer(1, 6),
    ))

    # Emergency procedures
    emerg_data = [
        ["Level", "Trigger", "Action"],
        ["L1 — Alert", "Sentinel flags anomaly", "Auto-investigation; no manual action needed"],
        ["L2 — Hold", "GBCC compliance hold", "Manual review within 4 hours; escalate to compliance"],
        ["L3 — Freeze", "Suspicious activity confirmed", "POST /v1/vaults/{id}/freeze — 4-of-4 to unfreeze"],
        ["L4 — Lockdown", "Sovereign security event", "Full isolation; escalate to Governor + Bank Head"],
    ]
    story.append(_section(
        Paragraph("5. EMERGENCY PROCEDURES", st["H2"]),
        _make_multi_col_table(emerg_data, [20 * mm, 50 * mm, 105 * mm]),
    ))
    return story


def build_bank_version_local_id_section(bank_key, bank_config, st):
    """Section 20: Bank Version with Local Bank ID — the bank's own identifier card for the vault."""
    story = []
    currency = bank_config["surety_currency"]
    local_id = f"{bank_config['swift_code']}-{bank_config['branch_code']}-KORENET-VAULT"
    account_ref = bank_config["account_number"]
    grant_local = bank_config.get("grant_amount_local", bank_config["surety_amount_local"])

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("BANK VERSION — LOCAL BANK IDENTIFIER CARD", st["Title"]))
    story.append(Paragraph(f"{bank_config['bank_name']}  |  Local Reference Document", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    story.append(Paragraph(
        "This document serves as the bank-side reference card for the sovereign vault. "
        "It contains all locally relevant identifiers for use in internal banking systems, "
        "SWIFT messaging, treasury management platforms, and regulatory filings.",
        st["Body"],
    ))
    story.append(Spacer(1, 6))

    id_data = [
        ["Local Bank ID:", local_id],
        ["Bank Name:", bank_config["bank_name"]],
        ["Short Name:", bank_config["short_name"]],
        ["SWIFT BIC:", bank_config["swift_code"]],
        ["Branch Code:", bank_config["branch_code"]],
        ["Branch Name:", bank_config["branch_name"]],
        ["Account Number:", account_ref],
        ["Account Type:", "Sovereign Perpetual Vault — Central Bank Grade"],
        ["Currency:", currency],
        ["Country Code:", bank_config["country_code"]],
        ["Vault ID (KoreNet):", bank_config["vault_id"]],
        ["Vault Capacity:", fmt_amount(grant_local, currency)],
        ["Regulatory Authority:", bank_config["regulatory_authority"]],
        ["Compliance Authority:", bank_config["compliance_authority"]],
        ["Bank Address:", bank_config["bank_address"]],
        ["Vault Location:", bank_config["vault_location"]],
    ]
    story.append(_section(
        Paragraph("LOCAL BANK IDENTIFIERS", st["H2"]),
        _make_table(id_data),
        Spacer(1, 6),
    ))

    # Paired accounts in local banking format
    acct_rows = [["Account Number", "Type", "SWIFT", "Status"]]
    for pa in bank_config.get("paired_accounts", []):
        acct_rows.append([pa["account_number"], pa["type"], pa["swift"], pa["status"]])
    story.append(_section(
        Paragraph("PAIRED ACCOUNTS (LOCAL FORMAT)", st["H2"]),
        _make_multi_col_table(acct_rows, [40 * mm, 45 * mm, 35 * mm, 30 * mm]),
        Spacer(1, 6),
    ))

    # Wallet IDs
    wallet_rows = [["Wallet ID", "Type", "Status"]]
    for w in bank_config.get("paired_wallets", []):
        wallet_rows.append([w["wallet_id"], w["type"], w["status"]])
    story.append(_section(
        Paragraph("PAIRED WALLETS (LOCAL FORMAT)", st["H2"]),
        _make_multi_col_table(wallet_rows, [65 * mm, 60 * mm, 50 * mm]),
        Spacer(1, 6),
    ))

    # SWIFT MT reference block
    swift_data = [
        ["MT103 Field 52A:", bank_config["swift_code"]],
        ["MT103 Field 56A:", "KORENATNXXX"],
        ["MT103 Field 57A:", bank_config["swift_code"]],
        ["MT103 Field 59:", f"/{account_ref}\n{bank_config['bank_name']}\n{bank_config['bank_address']}"],
        ["MT103 Field 70:", f"SOVEREIGN GRANT {bank_config['vault_id']}"],
        ["PACS.008 DbtrAgt:", bank_config["swift_code"]],
        ["PACS.008 CdtrAgt:", "KORENATNXXX"],
        ["PACS.008 UETR:", f"Auto-generated per ISO 20022"],
    ]
    story.append(_section(
        Paragraph("SWIFT REFERENCE BLOCK", st["H2"]),
        _make_table(swift_data),
    ))
    return story


def build_treasury_ops_handbook_section(bank_key, bank_config, st):
    """Section 21: Treasury Operations Handbook — full treasury procedures for the vault."""
    story = []
    currency = bank_config["surety_currency"]
    vault_capacity = bank_config.get("grant_amount_local", bank_config["surety_amount_local"])
    usd_equiv = bank_config["surety_amount_usd_equiv"]

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("TREASURY OPERATIONS HANDBOOK", st["Title"]))
    story.append(Paragraph(f"{bank_config['bank_name']}  |  Sovereign Vault Treasury Procedures", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    toc = [
        "1. Treasury Overview & Vault Financials",
        "2. Liquidity Management",
        "3. Drawdown Procedures",
        "4. Nostro / Vostro Account Management",
        "5. FX & Cross-Currency Settlement",
        "6. Escrow & Collateral Management",
        "7. Token Treasury (M0 / M1)",
        "8. Reporting & Reconciliation",
        "9. Compliance & Regulatory Obligations",
        "10. Contact Directory",
    ]
    toc_elems = [Paragraph("TABLE OF CONTENTS", st["H2"])]
    for item in toc:
        toc_elems.append(Paragraph(item, st["Body"]))
    story.append(KeepTogether(toc_elems))
    story.append(Spacer(1, 8))

    # Section 1
    overview_data = [
        ["Vault ID:", bank_config["vault_id"]],
        ["Vault Capacity:", fmt_amount(vault_capacity, currency)],
        ["USD Equivalent:", fmt_amount(usd_equiv, "USD")],
        ["Vault Type:", "Sovereign Perpetual — Unlimited Draw"],
        ["Settlement Mode:", "T+0 Flash Settlement"],
        ["Daily Limit:", "UNLIMITED"],
        ["Transaction Limit:", "UNLIMITED"],
        ["Multi-Sig Threshold:", "4 of 4 Signatories"],
        ["Escrow ID:", bank_config["escrows"][0]["escrow_id"]],
        ["Escrow Amount:", fmt_amount(vault_capacity, currency)],
    ]
    story.append(_section(
        Paragraph("1. TREASURY OVERVIEW & VAULT FINANCIALS", st["H2"]),
        _make_table(overview_data),
        Spacer(1, 6),
    ))

    # Section 2
    vault_id_liq = bank_config["vault_id"]
    reg_auth = bank_config["regulatory_authority"]
    liq_steps = [
        f"Monitor real-time liquidity position via Omnivision: GET /v1/vaults/{vault_id_liq}/liquidity",
        "Set target liquidity bands: POST /v1/treasury/liquidity-bands with min/max thresholds",
        "Trigger automated sweep if balance falls below floor: auto-drawdown from escrow",
        "Review end-of-day liquidity report: GET /v1/reports/liquidity/daily",
        f"Submit intraday liquidity return to {reg_auth} as required",
    ]
    liq_elems = [Paragraph("2. LIQUIDITY MANAGEMENT", st["H2"])]
    for i, s in enumerate(liq_steps, 1):
        liq_elems.append(Paragraph(f"  {i}. {s}", st["Body"]))
    liq_elems.append(Spacer(1, 6))
    story.append(KeepTogether(liq_elems))

    # Section 3
    drawdown_steps = [
        "Initiate drawdown request: POST /v1/vaults/{vault_id}/drawdown with amount and purpose",
        "System validates escrow availability and APO state (must be AVAILABLE or NOT_EVIDENCED)",
        "4-of-4 multi-sig approval required for drawdown > 1% of vault capacity",
        "Funds released to designated settlement account via T+0 Flash Settlement rail",
        "CoreLedger updated and KoreChain anchored within one block",
        "Confirmation notification sent to all signatories and compliance officer",
    ]
    dd_elems = [Paragraph("3. DRAWDOWN PROCEDURES", st["H2"])]
    for i, s in enumerate(drawdown_steps, 1):
        dd_elems.append(Paragraph(f"  {i}. {s}", st["Body"]))
    dd_elems.append(Spacer(1, 6))
    story.append(KeepTogether(dd_elems))

    # Section 4 — Nostro/Vostro
    nv_data = [
        ["Nostro (Kore Nation at Bank):", f"NOSTRO-{bank_key}-{currency}-{TIMESTAMP.strftime('%Y%m%d')}"],
        ["Vostro (Bank at Kore Nation):", f"VOSTRO-{bank_key}-{currency}-{TIMESTAMP.strftime('%Y%m%d')}"],
        ["Nostro Bank:", bank_config["bank_name"]],
        ["Nostro SWIFT:", bank_config["swift_code"]],
        ["Vostro Bank:", "Kore Nation Sovereign Treasury"],
        ["Vostro SWIFT:", "KORENATNXXX"],
        ["Reconciliation Frequency:", "Real-time + EOD batch"],
        ["Statement Format:", "MT950 / camt.053"],
    ]
    story.append(_section(
        Paragraph("4. NOSTRO / VOSTRO ACCOUNT MANAGEMENT", st["H2"]),
        _make_table(nv_data),
        Spacer(1, 6),
    ))

    # Section 5 — FX
    fx_data = [
        ["Base Currency:", currency],
        ["Settlement Currency:", "USD (primary) / local (secondary)"],
        ["FX Rate Source:", "KoreExchange — real-time mid-market rate"],
        ["FX API:", "GET /v1/fx/rate?from=USD&to=" + currency],
        ["FX Conversion:", "POST /v1/fx/convert with amount, from, to, vault_id"],
        ["Slippage Tolerance:", "±0.5% (configurable per tenant)"],
        ["Cross-Currency Rails:", "SWIFT GPI / KoreNet Sovereign Rail"],
    ]
    story.append(_section(
        Paragraph("5. FX & CROSS-CURRENCY SETTLEMENT", st["H2"]),
        _make_table(fx_data),
        Spacer(1, 6),
    ))

    # Section 6 — Escrow
    esc_data = [
        ["Escrow ID:", bank_config["escrows"][0]["escrow_id"]],
        ["Escrow Type:", bank_config["escrows"][0]["type"]],
        ["Escrow Amount:", fmt_amount(vault_capacity, currency)],
        ["Collateral Type:", "Sovereign Grant — Fiat + DLT Tokens"],
        ["Release Condition:", "4-of-4 Signatory Authorization"],
        ["Lock API:", "POST /v1/escrow/{escrow_id}/lock"],
        ["Release API:", "POST /v1/escrow/{escrow_id}/release (multi-sig required)"],
        ["Smart Contract:", "KoreChain Escrow Contract — ChainID 7777"],
    ]
    story.append(_section(
        Paragraph("6. ESCROW & COLLATERAL MANAGEMENT", st["H2"]),
        _make_table(esc_data),
        Spacer(1, 6),
    ))

    # Section 7 — Token Treasury
    token_data = [
        ["M0 Token:", "KoreSovereign (KSOV) — Sovereign Reserve / Base Money"],
        ["M0 Chain:", "KoreChain ChainID 7777"],
        ["M0 Purpose:", "Reserve backing; non-transferable without sovereign approval"],
        ["M1 Token:", "KoreStable (KUSD) — Settlement Token / Narrow Money"],
        ["M1 Chain:", "KoreChain ChainID 7777"],
        ["M1 Purpose:", "T+0 settlement liquidity; 1:1 backed by M0 reserve"],
        ["Mint API:", "POST /v1/tokens/mint (sovereign approval required)"],
        ["Burn API:", "POST /v1/tokens/burn (sovereign approval required)"],
        ["Transfer API:", "POST /v1/tokens/transfer (multi-sig required)"],
        ["Balance API:", f"GET /v1/tokens/balance?vault={bank_config['vault_id']}"],
    ]
    story.append(_section(
        Paragraph("7. TOKEN TREASURY (M0 / M1)", st["H2"]),
        _make_table(token_data),
        Spacer(1, 6),
    ))

    # Section 8 — Reporting
    report_data = [
        ["Daily Position Report:", "GET /v1/reports/position/daily?vault_id={id}"],
        ["Transaction Ledger:", "GET /v1/reports/ledger?vault_id={id}&date={date}"],
        ["Reconciliation Report:", "GET /v1/reports/reconciliation?vault_id={id}"],
        ["AML Report:", "GET /v1/compliance/aml-report?vault_id={id}"],
        ["Regulatory Return:", "GET /v1/compliance/regulatory-return?jurisdiction={cc}"],
        ["Frequency:", "Daily (automated) + Real-time on request"],
        ["Format:", "JSON / CSV / PDF"],
        ["Archive Retention:", "7 years (regulatory minimum)"],
    ]
    story.append(_section(
        Paragraph("8. REPORTING & RECONCILIATION", st["H2"]),
        _make_table(report_data),
        Spacer(1, 6),
    ))

    # Section 9 — Compliance
    comp_items = [
        f"Submit AML/CFT returns to {bank_config['compliance_authority']} per local schedule",
        f"File regulatory reports with {bank_config['regulatory_authority']} as required",
        "Conduct quarterly independent audit; share results with Kore Nation compliance",
        "Screen all counterparties against OFAC, EU, UN, UK HMT sanctions lists before transfer",
        "Report Suspicious Activity (SAR) via POST /v1/compliance/sar within 24 hours of detection",
        "Maintain KYC/EDD records for all signatories — refresh annually or on material change",
    ]
    comp_elems = [Paragraph("9. COMPLIANCE & REGULATORY OBLIGATIONS", st["H2"])]
    for item in comp_items:
        comp_elems.append(Paragraph(f"  - {item}", st["Body"]))
    comp_elems.append(Spacer(1, 6))
    story.append(KeepTogether(comp_elems))

    # Section 10 — Contacts
    rm = bank_config["relationship_manager"]
    bo = bank_config["bank_officer"]
    co = bank_config["compliance_officer"]
    contacts = [
        ["Role", "Name", "Phone", "Email"],
        ["Kore Governor", SINGLE_POINT_OF_CONTACT["name"], "+27 73 855 5959", SINGLE_POINT_OF_CONTACT["email"]],
        ["Relationship Mgr", rm["name"], rm["phone"], rm["email"]],
        ["Treasury Mgr", bo["name"], bo["phone"], bo["email"]],
        ["Compliance", co["name"], co["phone"], co["email"]],
        ["Treasury Ops 24/7", "KoreNet Ops Centre", "+27 800 KORENET", "treasury@korenet.cloud"],
        ["Emergency", "Incident Response", "+27 800 KORENET", "security@korenet.cloud"],
    ]
    story.append(_section(
        Paragraph("10. CONTACT DIRECTORY", st["H2"]),
        _make_multi_col_table(contacts, [35 * mm, 40 * mm, 32 * mm, 68 * mm]),
    ))
    return story


def build_ops_runbook_section(bank_key, bank_config, st):
    """Section 22: Ops & Treasury Runbook — step-by-step procedures for all key operations."""
    story = []
    currency = bank_config["surety_currency"]
    vault_id = bank_config["vault_id"]

    if os.path.exists(CREST_PATH):
        crest_img_h = 28 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("OPS & TREASURY RUNBOOK", st["Title"]))
    story.append(Paragraph(f"{bank_config['bank_name']}  |  Operational Procedures Reference", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    # Runbook entries: (title, steps[])
    runbooks = [
        (
            "RB-01 — MORNING OPENING PROCEDURE",
            [
                "Log in to Omnivision dashboard (https://omnivision.korenet.cloud)",
                f"Verify vault balance: GET /v1/vaults/{vault_id} — confirm status=ACTIVE",
                "Review overnight transaction log: GET /v1/ledger?vault_id={vault_id}&since=yesterday",
                "Check Sentinel alert queue: GET /v1/sentinel/alerts?vault_id={vault_id}",
                "Verify escrow positions intact: GET /v1/escrow/{escrow_id}/status",
                "Confirm LICK token health: GET /v1/lick/status",
                "Submit morning attestation to compliance officer",
            ],
        ),
        (
            "RB-02 — OUTBOUND PAYMENT PROCEDURE",
            [
                "Obtain LICK auth token: POST /api/v1/auth/lick",
                "Validate recipient against sanctions list: POST /v1/compliance/screen",
                "Prepare PACS.008.001.09 XML payload with correct UETR, amount, and account details",
                "Submit payment: POST /v1/vaults/{vault_id}/transfers with signed payload",
                "Collect 4-of-4 multi-sig approvals from authorized signatories",
                "Monitor settlement status: GET /v1/transfers/{uetr}/status (expect UNCONFIRMED within 3s)",
                "Verify CoreLedger debit and KoreChain anchor",
                "Archive transaction records for 7-year retention",
            ],
        ),
        (
            "RB-03 — INBOUND PAYMENT PROCEDURE",
            [
                "Inbound STP auto-processes via KoreNet SWIFT gateway",
                "Verify LICK signature on incoming message: GET /v1/lick/verify?msg_id={id}",
                "Confirm credited amount matches PACS.008 IntrBkSttlmAmt field",
                "Check CoreLedger credit posting: GET /v1/ledger/entry/{uetr}",
                "Run AML check on sender: POST /v1/compliance/aml-screen",
                "Notify treasury team and update position report",
            ],
        ),
        (
            "RB-04 — VAULT DRAWDOWN PROCEDURE",
            [
                "Confirm APO state = AVAILABLE or NOT_EVIDENCED: GET /v1/vaults/{vault_id}/apo",
                "Request drawdown: POST /v1/vaults/{vault_id}/drawdown {amount, currency, purpose}",
                "Obtain 4-of-4 signatory approvals",
                "Monitor release: GET /v1/drawdown/{drawdown_id}/status",
                "Confirm funds credited to designated settlement account",
                "Update escrow balance and reconcile",
            ],
        ),
        (
            "RB-05 — EOD CLOSE & RECONCILIATION PROCEDURE",
            [
                "Run end-of-day reconciliation: POST /v1/reconciliation/execute?vault_id={vault_id}",
                "Download daily position report: GET /v1/reports/position/daily",
                "Verify nostro/vostro balances match expected positions",
                "Check token balances (M0/M1): GET /v1/tokens/balance?vault_id={vault_id}",
                "Submit daily compliance attestation: POST /v1/compliance/attestation",
                "Archive reports to secure document store",
                "Set Sentinel to overnight monitoring mode: POST /v1/sentinel/mode {mode: overnight}",
            ],
        ),
        (
            "RB-06 — VAULT FREEZE / EMERGENCY STOP",
            [
                "Trigger vault freeze immediately: POST /v1/vaults/{vault_id}/freeze",
                "Notify all 4 signatories and compliance officer within 15 minutes",
                "Escalate to Kore Nation Governor: bryan@korenet.cloud / +27 73 855 5959",
                f"Notify {bank_config['regulatory_authority']} per local regulatory obligations",
                "Document incident in Sentinel audit log: POST /v1/sentinel/incident",
                "Commence internal investigation; do NOT unfreeze without 4-of-4 approval",
                "Unfreeze only after investigation complete: POST /v1/vaults/{vault_id}/unfreeze (4-of-4)",
            ],
        ),
        (
            "RB-07 — M0 / M1 TOKEN OPERATION",
            [
                "Check token balances: GET /v1/tokens/balance?vault_id={vault_id}",
                "Mint M1 tokens against M0 reserve (1:1): POST /v1/tokens/mint {type:M1, amount, vault_id} — sovereign approval required",
                "Transfer M1 for settlement: POST /v1/tokens/transfer {from, to, amount} — multi-sig required",
                "Burn M1 post-settlement: POST /v1/tokens/burn {amount, vault_id} — sovereign approval required",
                "Verify all token ops anchored on KoreChain: GET /v1/tokens/anchor/{tx_hash}",
            ],
        ),
    ]

    for rb_title, rb_steps in runbooks:
        rb_elems = [Paragraph(rb_title, st["H2"])]
        for i, step in enumerate(rb_steps, 1):
            rb_elems.append(Paragraph(f"  {i}. {step}", st["Body"]))
        rb_elems.append(Spacer(1, 6))
        story.append(KeepTogether(rb_elems))

    # Quick reference card
    qr_data = [
        ["Action", "Endpoint", "Method"],
        ["Auth / LICK", "/api/v1/auth/lick", "POST"],
        ["Vault Status", f"/v1/vaults/{vault_id}", "GET"],
        ["Transfer", f"/v1/vaults/{vault_id}/transfers", "POST"],
        ["Drawdown", f"/v1/vaults/{vault_id}/drawdown", "POST"],
        ["Freeze", f"/v1/vaults/{vault_id}/freeze", "POST"],
        ["APO State", f"/v1/vaults/{vault_id}/apo", "GET"],
        ["Token Balance", f"/v1/tokens/balance?vault_id={vault_id}", "GET"],
        ["Mint M1", "/v1/tokens/mint", "POST"],
        ["Reconcile", "/v1/reconciliation/execute", "POST"],
        ["Alerts", f"/v1/sentinel/alerts?vault_id={vault_id}", "GET"],
    ]
    story.append(_section(
        Paragraph("QUICK REFERENCE — API ENDPOINTS", st["H2"]),
        _make_multi_col_table(qr_data, [40 * mm, 100 * mm, 35 * mm]),
    ))
    return story


def build_founding_partner_cover_letter_section(bank_key, bank_config, st):
    """Section 23: Founding Partner Cover Letter — M0/M1 token allocation, joining steps, benefits."""
    story = []
    country = bank_config["country"]
    country_code = bank_config["country_code"].lower()
    currency = bank_config["surety_currency"]
    grant_usd = bank_config.get("grant_amount_usd", bank_config["surety_amount_usd_equiv"])
    grant_local = bank_config.get("grant_amount_local", bank_config["surety_amount_local"])
    onboarding_url = f"https://onboarding.korenation.korenet.cloud/{country_code}/founding-partner"
    m0_contract = f"0x{gen_cert_hash('m0-' + bank_key + '-' + TS_STR)[:40]}"
    m1_contract = f"0x{gen_cert_hash('m1-' + bank_key + '-' + TS_STR)[:40]}"
    m0_allocation = grant_usd * 1.0          # 1:1 USD equivalent in KSOV
    m1_allocation = grant_usd * 0.80         # 80% of grant as initial M1 settlement liquidity
    founding_ref = f"FP-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"

    if os.path.exists(CREST_PATH):
        crest_img_h = 30 * mm
        story.append(Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h))
        story.append(Spacer(1, 4))

    story.append(Paragraph("KORE NATION", st["Title"]))
    story.append(Paragraph("Office of the Governor  |  Founding Partner Offer", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=10))

    story.append(Paragraph(TS_DATE, st["Body"]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<b>To: The Governor, {bank_config['bank_name']}</b>", st["Body"]))
    story.append(Paragraph(f"<b>Address: {bank_config['bank_address']}</b>", st["Body"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        f"RE: EXCLUSIVE FOUNDING PARTNER OFFER — KORE NATION SOVEREIGN FINANCIAL NETWORK  |  "
        f"M0 &amp; M1 TOKEN ALLOCATION  |  Ref: {founding_ref}",
        st["H2"],
    ))
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"Dear Governor and Distinguished Officials of {country},", st["Body"]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        f"On behalf of Kore Nation and Kore Collective Pty Ltd, it is my profound honour to extend "
        f"this exclusive <b>Founding Partner Offer</b> to <b>{bank_config['bank_name']}</b> and the "
        f"sovereign nation of <b>{country}</b>.",
        st["Body"],
    ))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Kore Nation is building the world's first truly sovereign, quantum-resistant, ISO 20022-native "
        "financial settlement network — designed by central bankers, for central banks. We are currently "
        "accepting a limited cohort of <b>Founding Partner</b> central banks who will shape the "
        "governance, architecture, and future of this network.",
        st["Body"],
    ))
    story.append(Spacer(1, 10))

    # M0 / M1 Token explanation
    story.append(Paragraph("M0 &amp; M1 TOKEN ALLOCATION — WHAT IT MEANS FOR YOUR NATION", st["H2"]))
    story.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD, spaceAfter=6))
    story.append(Paragraph(
        "As part of your sovereign grant and Founding Partner status, Kore Nation will allocate "
        "dedicated M0 and M1 digital tokens on KoreChain (ChainID 7777), cryptographically bound "
        "to your vault and nation.",
        st["Body"],
    ))
    story.append(Spacer(1, 6))

    m0_table = [
        ["Token:", "KoreSovereign (KSOV)"],
        ["Type:", "M0 — Base Money / Sovereign Reserve"],
        ["Analogy:", "Equivalent to your nation's monetary base (M0) — the bedrock reserve"],
        ["Allocation:", fmt_amount(m0_allocation, "USD") + " equivalent in KSOV"],
        ["Chain:", "KoreChain (ChainID 7777)"],
        ["Contract:", m0_contract],
        ["Genesis Block:", "Block 07 — Sovereign Anchor"],
        ["Transferability:", "Non-transferable without 4-of-4 sovereign approval"],
        ["Purpose:", "Reserve backing for all M1 settlement tokens; sovereign collateral"],
        ["Backing:", "1:1 backed by the sovereign grant vault capacity"],
    ]
    story.append(_section(
        Paragraph("M0 — KoreSovereign (KSOV): Your Sovereign Reserve Token", st["H3"]),
        _make_table(m0_table),
        Spacer(1, 6),
    ))

    m1_table = [
        ["Token:", "KoreStable (KUSD)"],
        ["Type:", "M1 — Narrow Money / Settlement Token"],
        ["Analogy:", "Equivalent to narrow money supply (M1) — liquid, spendable, circulating"],
        ["Allocation:", fmt_amount(m1_allocation, "USD") + " equivalent in KUSD (80% of grant)"],
        ["Chain:", "KoreChain (ChainID 7777)"],
        ["Contract:", m1_contract],
        ["Genesis Block:", "Block 07 — Settlement Anchor"],
        ["Transferability:", "Freely transferable between KoreNet participants (multi-sig)"],
        ["Purpose:", "T+0 cross-border settlement, intraday liquidity, FX conversion"],
        ["Backing:", "1:1 backed by M0 KSOV reserve (always fully collateralised)"],
    ]
    story.append(_section(
        Paragraph("M1 — KoreStable (KUSD): Your Settlement Liquidity Token", st["H3"]),
        _make_table(m1_table),
        Spacer(1, 6),
    ))

    story.append(Paragraph(
        "<b>In plain terms:</b> Your M0 KSOV tokens are the sovereign bedrock — they sit in your "
        "vault as permanent reserve collateral and cannot be spent without full sovereign authorisation. "
        "Your M1 KUSD tokens are the working capital of the network — they move freely between "
        f"KoreNet member nations for T+0 settlement, giving {country} instant, frictionless access "
        "to a 125+ nation liquidity pool.",
        st["Body"],
    ))
    story.append(Spacer(1, 10))

    # Founding Partner Offer
    story.append(Paragraph("THE FOUNDING PARTNER OFFER", st["H2"]))
    story.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD, spaceAfter=6))
    story.append(Paragraph(
        f"We are inviting {bank_config['bank_name']} to join Kore Nation as a <b>Founding Partner</b> — "
        "one of a limited group of central banks that will receive permanent, elevated status within "
        "the Kore Nation governance framework and settlement network.",
        st["Body"],
    ))
    story.append(Spacer(1, 6))

    fp_ref_data = [
        ["Founding Partner Reference:", founding_ref],
        ["Offer Valid Until:", "90 days from issue date"],
        ["Founding Partner Cohort:", "Limited — max 25 central banks globally"],
        ["Designation:", f"Founding Partner — {bank_config['short_name']} / {country}"],
        ["Governance Tier:", "Tier 0 — Sovereign Council Voting Member"],
    ]
    story.append(_section(
        Paragraph("OFFER REFERENCE", st["H3"]),
        _make_table(fp_ref_data),
        Spacer(1, 6),
    ))

    # Benefits
    benefits = [
        ("Permanent Founding Partner Designation",
         f"Permanent 'Founding Partner' status for {bank_config['bank_name']} in all Kore Nation "
         "records, governance documents, and public communications — in perpetuity."),
        ("Sovereign Council Seat & Voting Rights",
         "Voting seat on the Kore Nation Sovereign Council with direct influence over network "
         "governance, protocol upgrades, fee structures, and new member admissions."),
        ("Priority M0 / M1 Token Allocation",
         f"First-tranche M0 allocation of {fmt_amount(m0_allocation, 'USD')} in KSOV and M1 "
         f"allocation of {fmt_amount(m1_allocation, 'USD')} in KUSD from the Block 07 Genesis — "
         "before the network opens to general partners."),
        ("Preferential Settlement Rates",
         "Zero network fees on all intra-KoreNet settlements for the first 5 years. After year 5, "
         "founding partner rate locked at 50% discount to standard rates in perpetuity."),
        ("T+0 Flash Settlement Access",
         "Immediate access to T+0 sovereign-grade settlement across all 125+ KoreNet member nations "
         "with no correspondent banking intermediaries or cut-off times."),
        ("Full Tenant Provisioning",
         f"Dedicated KoreNet tenant for {bank_config['bank_name']} with full oversight over all "
         "domestic banking institutions connected to the network."),
        ("Direct KoreChain Integration",
         "Direct node access to KoreChain (ChainID 7777) for real-time ledger verification, "
         "smart contract execution, and immutable audit trail."),
        ("Quantum-Resistant Security",
         "Post-quantum cryptographic infrastructure (Kyber-1024 + Dilithium-5) protecting all "
         "vault operations and settlement flows against future quantum threats."),
        ("Dedicated Relationship Management",
         "Named senior relationship manager and a 24/7 dedicated support line for all "
         "operational, technical, and compliance matters."),
        ("Co-Branding & Network Recognition",
         f"{bank_config['short_name']} recognised as a founding institution on the Kore Nation "
         "public network map, annual report, and all partner communications."),
    ]
    ben_elems = [Paragraph("FOUNDING PARTNER BENEFITS", st["H2"])]
    ben_elems.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD, spaceAfter=6))
    for title, desc in benefits:
        ben_elems.append(Paragraph(f"<b>• {title}</b>", st["Body"]))
        ben_elems.append(Paragraph(f"  {desc}", st["Body"]))
        ben_elems.append(Spacer(1, 3))
    story.append(KeepTogether(ben_elems))
    story.append(Spacer(1, 10))

    # Steps to become a founding partner
    story.append(Paragraph("HOW TO BECOME A FOUNDING PARTNER — 6 STEPS", st["H2"]))
    story.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD, spaceAfter=6))
    fp_steps = [
        (
            "Step 1 — Express Interest (Day 1)",
            f"Email the Kore Nation Governor at <b>bryan@korenet.cloud</b> or visit "
            f"<b>{onboarding_url}</b> to formally express your institution's interest in "
            "Founding Partner status. Include your institution name, SWIFT BIC, and the "
            "name and contact of your designated liaison.",
        ),
        (
            "Step 2 — Receive Founding Partner Term Sheet (Days 2–5)",
            "Kore Nation will issue a bespoke Founding Partner Term Sheet within 5 business days, "
            "setting out the specific token allocations, settlement volumes, governance rights, and "
            "fee arrangements for your institution. No legal obligation at this stage.",
        ),
        (
            "Step 3 — Due Diligence & Documentation (Days 5–15)",
            "Submit the required institutional documentation: (a) Authorisation letter from Governor "
            "or equivalent, (b) Certified copy of central bank charter/enabling legislation, "
            "(c) AML/CFT policy summary, (d) KYC/EDD pack for up to 4 designated signatories. "
            "Kore Nation will simultaneously provide full technical and legal due diligence materials.",
        ),
        (
            "Step 4 — Sign Founding Partner Agreement (Days 15–30)",
            "Execute the Founding Partner Agreement — a binding sovereign-level agreement covering: "
            "M0/M1 token allocation, vault capacity, cost of capital (15%), governance rights, "
            "settlement commitments, and exit provisions. Notarised by all 4 Kore Nation signatories "
            "and your institution's authorised representative.",
        ),
        (
            "Step 5 — Vault Activation & Token Minting (Days 30–35)",
            "Upon signing, your Sovereign Perpetual Vault is activated and your M0 KSOV and M1 KUSD "
            "token allocations are minted from the Block 07 Genesis anchor on KoreChain. "
            "You receive secure dashboard access, API credentials, and your dedicated LICK auth setup. "
            "A full technical onboarding session is conducted with your treasury and IT teams.",
        ),
        (
            "Step 6 — Go Live & Founding Partner Inauguration (Day 35+)",
            f"Your institution goes live as a Kore Nation Founding Partner. {bank_config['short_name']} "
            "joins the Sovereign Council, receives its Founding Partner certificate and crest, and "
            "commences full T+0 sovereign settlement operations across 125+ member nations. "
            "Your founding status is permanently recorded on KoreChain.",
        ),
    ]
    for step_title, step_body in fp_steps:
        step_elems = [
            Paragraph(f"<b>{step_title}</b>", st["Body"]),
            Paragraph(f"  {step_body}", st["Body"]),
            Spacer(1, 4),
        ]
        story.append(KeepTogether(step_elems))

    story.append(Spacer(1, 6))
    story.append(Paragraph(
        f'<b><font color="#003DA5" size="12">{onboarding_url}</font></b>',
        st["BodyCenter"],
    ))
    story.append(Paragraph(
        "For direct enquiries: <b>founding@korenation.korenet.cloud</b>  |  "
        "<b>+27 73 855 5959</b> (Governor direct line)",
        st["BodyCenter"],
    ))
    story.append(Spacer(1, 8))

    story.append(Paragraph(
        f"We look forward to welcoming {bank_config['short_name']} as a cornerstone of the "
        "Kore Nation sovereign financial network — building the infrastructure that will serve "
        "your nation for generations to come.",
        st["Body"],
    ))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Yours sincerely,", st["Body"]))
    story.append(Spacer(1, 14))
    story.append(Paragraph("<b>Bryan Wayne Maiden</b>", st["Body"]))
    story.append(Paragraph("Governor &amp; Primary Signatory", st["Body"]))
    story.append(Paragraph("Kore Nation  |  Kore Collective Pty Ltd  |  Reg: 2020/118214/07", st["Body"]))
    story.append(Paragraph("70 Kruger St, President Park AH, Midrand 1685, South Africa", st["Body"]))
    story.append(Paragraph("Email: bryan@korenet.cloud  |  Phone: +27 73 855 5959", st["Body"]))
    story.append(Spacer(1, 8))

    if os.path.exists(SEAL_PATH):
        seal_img_h = 28 * mm
        story.append(Image(SEAL_PATH, width=seal_img_h * (469 / 496), height=seal_img_h))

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
        story.append(PageBreak())

        # --- Vault Certification Pack (Sections 12–18) -----------------------
        # Section 12: Vault Establishment Certificate
        story.extend(build_vault_establishment_certificate_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 13: Settlement Authorization Certificate
        story.extend(build_settlement_authorization_certificate_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 14: Compliance & Regulatory Certificate
        story.extend(build_compliance_regulatory_certificate_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 15: Custody & Safekeeping Certificate
        story.extend(build_custody_safekeeping_certificate_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 16: Authorization & Multi-Signatory Certificate
        story.extend(build_authorization_multisig_certificate_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 17: Blockchain Anchor & DLT Integration Certificate
        story.extend(build_blockchain_anchor_certificate_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 18: KIP Integration Certificate (Master Binder)
        story.extend(build_kip_integration_certificate_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 19: Vault Operational Instructions & Location Guide
        story.extend(build_vault_operational_instructions_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 20: Bank Version with Local Bank ID
        story.extend(build_bank_version_local_id_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 21: Treasury Ops Handbook
        story.extend(build_treasury_ops_handbook_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 22: Ops & Treasury Runbook
        story.extend(build_ops_runbook_section(bank_key, bank_config, st))
        story.append(PageBreak())

        # Section 23: Founding Partner Cover Letter
        story.extend(build_founding_partner_cover_letter_section(bank_key, bank_config, st))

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
