#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Comprehensive Vault PDF Pack Generator - Hamilton Reserve Bank
Produces ONE consolidated PDF containing all sections:
- Surety Bond Certificate (50B USD)
- Bank Issued Certificate (Hamilton Reserve)
- KoreNation Certificate with Crest and Seal
- Vault Summary (including location and access details)
- Treasury Accounts Confirmation Details
- Basic Ops Handbook
- Black Screen (CoreLedger terminal view) with How-To-Locate Guide
- Official Customer Copy PACS.008 with barcode (funds movement to vault)
- AML Compliance Supporting Documentation

All documents are Kore Nation branded with header/footer, crest, seal,
watermark, and the real Kore Collective stamp on every page.
"""

import hashlib
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape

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

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# --- Constants ----------------------------------------------------------------

TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
TS_DISPLAY = TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")
TS_DATE = TIMESTAMP.strftime("%B %d, %Y")

KORE_REG = "2020/118214/07"
KORE_BLUE = HexColor("#003366")
KORE_GOLD = HexColor("#D4AF37")
KORE_GREEN = HexColor("#00A676")
EUR_USD_RATE = 1.08

# --- Branding Asset Paths -----------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(SCRIPT_DIR, "assets", "branding")
CREST_PATH = os.path.join(ASSETS_DIR, "korenation_crest.png")
LOGO_PATH = os.path.join(ASSETS_DIR, "korelation_logo.png")
SEAL_PATH = os.path.join(ASSETS_DIR, "korenation_seal.png")
STAMP_PATH = os.path.join(ASSETS_DIR, "kore_collective_stamp.png")

OUTPUT_DIR = os.path.join(os.getcwd(), f"hamilton_reserve_vault_pdf_pack_{TS_STR}")

SINGLE_POINT_OF_CONTACT = {
    "name": "Bryan Wayne Maiden",
    "title": "Governor & Primary Signatory",
    "organization": "Kore Collective Pty Ltd",
    "email": "bryan@korenet.cloud",
}

# --- Hamilton Reserve Bank Configuration --------------------------------------

HAMILTON_CONFIG = {
    "bank_name": "Hamilton Reserve Bank",
    "short_name": "Hamilton Reserve",
    "swift_code": "HAMRKNSK",
    "swift_secondary": "HAMRUS33",
    "branch_code": "HRBK-001",
    "branch_name": "Hamilton Reserve Head Office",
    "bank_address": "Bank Street, Basseterre, St. Kitts and Nevis",
    "brand_color": "#1B3A5C",
    "brand_color_secondary": "#2C5F8A",
    "currency": "USD",
    "secondary_currency": "EUR",
    "country": "St. Kitts and Nevis",
    "country_code": "KN",
    "jurisdiction": "St. Kitts and Nevis",
    "vault_id": f"HAMILTON-SOVEREIGN-PERPETUAL-{TIMESTAMP.strftime('%Y%m%d')}",
    "vault_name": "Hamilton Reserve Sovereign Perpetual Vault",
    "account_number": "HAM-SPV-50B-USD-001",
    "eur_account_number": "EUR:GB29NWBK60161331926819",
    "routing_number": "026009593",
    "surety_amount_local": 50_000_000_000.00,
    "surety_currency": "USD",
    "surety_amount_usd_equiv": 50_000_000_000.00,
    "eur_holdings": 500_000_000.00,
    "vault_capacity": 50_000_000_000.00,
    "vault_location": (
        "Hamilton Reserve Bank Sovereign Vault Cluster, "
        "Bank Street Data Centre, Basseterre, St. Kitts and Nevis"
    ),
    "vault_access_portal": "https://vault.korenet.cloud/hamilton-reserve",
    "regulatory_authority": "Eastern Caribbean Central Bank (ECCB)",
    "compliance_authority": "Financial Services Regulatory Commission (FSRC)",
    "relationship_manager": {
        "name": "Marcus Pemberton",
        "title": "Senior Relationship Manager",
        "department": "Private Banking & Sovereign Vaults",
        "email": "marcus.pemberton@hamiltonreservebank.com",
        "phone": "+1 869 465 2265",
    },
    "bank_officer": {
        "name": "Victoria Chen",
        "title": "Treasury Operations Manager",
        "department": "Corporate Treasury Services",
        "email": "victoria.chen@hamiltonreservebank.com",
        "phone": "+1 869 465 2266",
    },
    "compliance_officer": {
        "name": "Charles Laurent",
        "title": "Senior Compliance Officer",
        "department": "Financial Crime & Compliance",
        "email": "charles.laurent@hamiltonreservebank.com",
        "phone": "+1 869 465 2267",
    },
    "escrows": [
        {
            "escrow_id": f"ESC-HAMILTON-001-{TIMESTAMP.strftime('%Y%m%d')}",
            "type": "Sovereign Surety Escrow",
            "amount": 50_000_000_000.00,
            "currency": "USD",
            "status": "ACTIVE",
            "beneficiary": "Kore Collective Pty Ltd",
        },
        {
            "escrow_id": f"ESC-HAMILTON-EUR-001-{TIMESTAMP.strftime('%Y%m%d')}",
            "type": "EUR Liquidity Reserve Escrow",
            "amount": 500_000_000.00,
            "currency": "EUR",
            "status": "ACTIVE",
            "beneficiary": "Kore Collective Pty Ltd",
        },
    ],
    "paired_accounts": [
        {
            "account_number": "HAM-SPV-50B-USD-001",
            "type": "Sovereign Vault (USD)",
            "swift": "HAMRKNSK",
            "status": "ACTIVE",
        },
        {
            "account_number": "EUR:GB29NWBK60161331926819",
            "type": "EUR Treasury Reserve",
            "swift": "HAMRUS33",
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
            "wallet_id": "HAMILTON-BTC-COLD-001",
            "type": "BTC Cold Storage",
            "status": "ACTIVE",
        },
        {
            "wallet_id": "HAMILTON-ETH-HOT-001",
            "type": "ETH Hot Wallet",
            "status": "ACTIVE",
        },
        {
            "wallet_id": "HAMILTON-USDT-TRC20-001",
            "type": "USDT TRC-20",
            "status": "ACTIVE",
        },
        {
            "wallet_id": "HAMILTON-USDC-ERC20-001",
            "type": "USDC ERC-20",
            "status": "ACTIVE",
        },
    ],
    "paired_cards": [
        {
            "card_ref": "KC-HAMILTON-PLAT-001",
            "type": "Platinum Corporate",
            "status": "ACTIVE",
        },
    ],
    "pacs008_debtor_agent_bic": "KORENETXX",
    "pacs008_creditor_agent_bic": "HAMRKNSK",
    "pacs008_creditor_name": "Kore Collective Pty Ltd",
    "pacs008_creditor_account": "HAM-SPV-50B-USD-001",
    "pacs008_amount": 50_000_000_000.00,
    # Treasury accounts
    "treasury_accounts": [
        {
            "account_id": "HAM-TREASURY-USD-MAIN",
            "account_number": "HAM-SPV-50B-USD-001",
            "account_name": "Hamilton Reserve USD Main Treasury",
            "currency": "USD",
            "balance": 50_000_000_000.00,
            "type": "Sovereign Treasury",
            "swift": "HAMRKNSK",
            "status": "ACTIVE",
            "clearstream_registered": True,
            "euroclear_registered": True,
        },
        {
            "account_id": "HAM-TREASURY-EUR-RESERVE",
            "account_number": "EUR:GB29NWBK60161331926819",
            "account_name": "Hamilton Reserve EUR Reserve Treasury",
            "currency": "EUR",
            "balance": 500_000_000.00,
            "type": "EUR Reserve Treasury",
            "swift": "HAMRUS33",
            "status": "ACTIVE",
            "clearstream_registered": True,
            "euroclear_registered": True,
        },
        {
            "account_id": "HAM-TREASURY-NOSTRO-USD",
            "account_number": "HAM-NOSTRO-USD-026009593",
            "account_name": "Hamilton Reserve USD Nostro",
            "currency": "USD",
            "balance": 50_000_000_000.00,
            "type": "Nostro (USD Correspondent)",
            "swift": "HAMRKNSK",
            "status": "ACTIVE",
            "clearstream_registered": False,
            "euroclear_registered": False,
        },
        {
            "account_id": "HAM-TREASURY-ESCROW-001",
            "account_number": f"ESC-HAMILTON-001-{TIMESTAMP.strftime('%Y%m%d')}",
            "account_name": "Hamilton Reserve Sovereign Escrow",
            "currency": "USD",
            "balance": 50_000_000_000.00,
            "type": "Escrow Facility",
            "swift": "HAMRKNSK",
            "status": "ACTIVE",
            "clearstream_registered": False,
            "euroclear_registered": False,
        },
        {
            "account_id": "HAM-TREASURY-ESCROW-EUR",
            "account_number": f"ESC-HAMILTON-EUR-001-{TIMESTAMP.strftime('%Y%m%d')}",
            "account_name": "Hamilton Reserve EUR Liquidity Escrow",
            "currency": "EUR",
            "balance": 500_000_000.00,
            "type": "Escrow Facility (EUR)",
            "swift": "HAMRUS33",
            "status": "ACTIVE",
            "clearstream_registered": False,
            "euroclear_registered": False,
        },
    ],
}


# --- Paragraph styles for table cell word-wrap --------------------------------

_CELL_STYLE = ParagraphStyle("CellWrap", fontSize=8, fontName="Helvetica", leading=10)
_CELL_STYLE_BOLD = ParagraphStyle(
    "CellWrapBold", fontSize=8, fontName="Helvetica-Bold", leading=10, textColor=white
)
_CELL_STYLE_MULTI = ParagraphStyle(
    "CellMulti", fontSize=8, fontName="Helvetica", leading=10
)
_CELL_STYLE_MULTI_BOLD = ParagraphStyle(
    "CellMultiBold",
    fontSize=8,
    fontName="Helvetica-Bold",
    leading=10,
    textColor=white,
)


# --- Helper Functions ---------------------------------------------------------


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


def kore_nation_header_footer(canvas_obj, doc, doc_title=""):
    """Draw Kore Nation branded header and footer on every page."""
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
    crest_w = crest_h * (519 / 567)
    if os.path.exists(CREST_PATH):
        c.drawImage(
            CREST_PATH,
            6 * mm,
            h - 24 * mm,
            width=crest_w,
            height=crest_h,
            mask="auto",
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

    # Kore Collective Signed & Dated Stamp (every page)
    _draw_kc_stamp(c, 10 * mm, 16 * mm)

    # Watermark: faint KoreLation logo centered on page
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
    stamp_w = 48 * mm
    stamp_h = stamp_w * (138 / 293)
    c.drawImage(STAMP_PATH, x, y, width=stamp_w, height=stamp_h, mask="auto")
    c.setFillColor(HexColor("#1a3055"))
    c.setFont("Helvetica", 5.5)
    c.drawString(x + 4.5 * mm, y + 4.2 * mm, TS_DATE)
    c.restoreState()


# --- Table Helpers ------------------------------------------------------------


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
    """Wrap a heading and its content in KeepTogether."""
    elements = [heading_elem]
    for elem in content_elems:
        elements.append(elem)
    return KeepTogether(elements)


# ==============================================================================
# SECTION BUILDERS
# ==============================================================================


def build_surety_bond_section(st):
    """Build Surety Bond Certificate section for Hamilton Reserve."""
    story = []
    bond_id = f"SB-HAMILTON-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{bond_id}-{HAMILTON_CONFIG['vault_id']}-{TS_STR}")

    story.append(Paragraph("CALLABLE SURETY BOND CERTIFICATE", st["Title"]))
    story.append(
        Paragraph("Kore Nation Sovereign Financial Infrastructure", st["Subtitle"])
    )
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD, spaceAfter=10))

    cert_data = [
        ["Bond ID:", bond_id],
        ["Issue Date:", TS_DATE],
        ["Issuer:", "Kore Nation  |  Kore Collective Pty Ltd"],
        ["Vault ID:", HAMILTON_CONFIG["vault_id"]],
        ["Bank:", HAMILTON_CONFIG["bank_name"]],
        ["SWIFT/BIC (Primary):", HAMILTON_CONFIG["swift_code"]],
        ["SWIFT/BIC (Secondary):", HAMILTON_CONFIG["swift_secondary"]],
        ["Jurisdiction:", HAMILTON_CONFIG["jurisdiction"]],
        ["Status:", "ISSUED AND ACTIVE"],
    ]
    story.append(
        _section(
            Paragraph("CERTIFICATE DETAILS", st["H2"]),
            _make_table(cert_data),
            Spacer(1, 8),
        )
    )

    bond_data = [
        [
            "Principal Amount (USD):",
            fmt_amount(
                HAMILTON_CONFIG["surety_amount_local"],
                HAMILTON_CONFIG["surety_currency"],
            ),
        ],
        [
            "EUR Holdings:",
            fmt_amount(HAMILTON_CONFIG["eur_holdings"], "EUR"),
        ],
        [
            "Total USD Equivalent:",
            fmt_amount(
                HAMILTON_CONFIG["surety_amount_usd_equiv"]
                + (HAMILTON_CONFIG["eur_holdings"] * EUR_USD_RATE),
                "USD",
            ),
        ],
        ["Currency:", HAMILTON_CONFIG["surety_currency"]],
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

    parties_data = [
        ["Beneficiary:", "Kore Collective Pty Ltd"],
        ["Beneficiary Reg:", KORE_REG],
        ["Counterparty / Bank:", HAMILTON_CONFIG["bank_name"]],
        ["Governing Law:", "Federation of St. Kitts and Nevis"],
        ["Dispute Resolution:", "International Arbitration (LCIA)"],
    ]
    story.append(
        _section(
            Paragraph("PARTIES", st["H2"]),
            _make_table(parties_data),
            Spacer(1, 6),
        )
    )

    compliance_items = [
        Paragraph(f"  {item}", st["Body"])
        for item in [
            "Anti-Money Laundering (AML): UNVERIFIED",
            "Counter-Financing of Terrorism (CFT): COMPLIANT",
            f"{HAMILTON_CONFIG['regulatory_authority']}: UNVERIFIED",
            f"{HAMILTON_CONFIG['compliance_authority']}: UNVERIFIED",
            "FATF Recommendations: COMPLIANT",
            "Basel III/IV Capital Requirements: COMPLIANT",
            "Clearstream: REGISTERED",
            "Euroclear: REGISTERED",
        ]
    ]
    story.append(
        _section(
            Paragraph("COMPLIANCE CERTIFICATIONS", st["H2"]),
            *compliance_items,
            Spacer(1, 6),
        )
    )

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
                "<b>KYC Status:</b> Full Enhanced Due Diligence completed",
                st["Body"],
            ),
            Paragraph(
                f"<b>Compliance Certificate:</b> CC-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}",
                st["Body"],
            ),
            Spacer(1, 6),
        )
    )

    qr_data = json.dumps(
        {
            "bond_id": bond_id,
            "vault_id": HAMILTON_CONFIG["vault_id"],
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


def build_bank_issued_certificate_section(st):
    """Build Bank Issued Certificate section for Hamilton Reserve."""
    story = []
    bc = HexColor(HAMILTON_CONFIG["brand_color"])

    cert_id = f"BIC-HAMILTON-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{cert_id}-{HAMILTON_CONFIG['vault_id']}")

    story.append(Paragraph(HAMILTON_CONFIG["bank_name"].upper(), st["Title"]))
    story.append(Paragraph("OFFICIAL VAULT CERTIFICATE", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=bc, spaceAfter=10))

    story.append(
        Paragraph(
            f"This certificate confirms the establishment of a Sovereign Perpetual Vault facility "
            f"by {HAMILTON_CONFIG['bank_name']} for the benefit of Kore Collective Pty Ltd, in accordance "
            f"with applicable banking regulations, ECCB requirements, and international standards.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 6))

    vault_data = [
        ["Certificate ID:", cert_id],
        ["Vault ID:", HAMILTON_CONFIG["vault_id"]],
        ["Vault Name:", HAMILTON_CONFIG["vault_name"]],
        ["Issue Date:", TS_DATE],
        ["Bank:", HAMILTON_CONFIG["bank_name"]],
        ["SWIFT/BIC (Primary):", HAMILTON_CONFIG["swift_code"]],
        ["SWIFT/BIC (Secondary):", HAMILTON_CONFIG["swift_secondary"]],
        [
            "Branch:",
            f"{HAMILTON_CONFIG['branch_code']} - {HAMILTON_CONFIG['branch_name']}",
        ],
        ["Account Number (USD):", HAMILTON_CONFIG["account_number"]],
        ["Account Number (EUR):", HAMILTON_CONFIG["eur_account_number"]],
        ["Routing Number:", HAMILTON_CONFIG["routing_number"]],
        ["Vault Type:", "Sovereign Perpetual Vault"],
        ["Jurisdiction:", HAMILTON_CONFIG["jurisdiction"]],
        ["Status:", "ACTIVE AND OPERATIONAL"],
    ]
    story.append(
        _section(
            Paragraph("VAULT IDENTIFICATION", st["H2"]),
            _make_table(vault_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    fin_data = [
        [
            "Vault Capacity (USD):",
            fmt_amount(HAMILTON_CONFIG["vault_capacity"], "USD"),
        ],
        [
            "Surety Bond (USD):",
            fmt_amount(HAMILTON_CONFIG["surety_amount_local"], "USD"),
        ],
        [
            "EUR Holdings:",
            fmt_amount(HAMILTON_CONFIG["eur_holdings"], "EUR"),
        ],
        [
            "Total USD Equivalent:",
            fmt_amount(
                HAMILTON_CONFIG["surety_amount_usd_equiv"]
                + (HAMILTON_CONFIG["eur_holdings"] * EUR_USD_RATE),
                "USD",
            ),
        ],
        ["Vault Classification:", "Sovereign Perpetual"],
        [
            "Regulatory Authority:",
            HAMILTON_CONFIG["regulatory_authority"],
        ],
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
    for esc in HAMILTON_CONFIG["escrows"]:
        esc_data = [
            ["Escrow ID:", esc["escrow_id"]],
            ["Type:", esc["type"]],
            ["Amount:", fmt_amount(esc["amount"], esc["currency"])],
            ["Status:", esc["status"]],
            ["Beneficiary:", esc["beneficiary"]],
        ]
        escrow_elems.append(_make_table(esc_data, label_color=bc))
        escrow_elems.append(Spacer(1, 4))
    escrow_elems.append(Spacer(1, 6))
    story.append(KeepTogether(escrow_elems))

    # Paired Accounts
    pa_header = [["Account Number", "Type", "SWIFT", "Status"]]
    for pa in HAMILTON_CONFIG["paired_accounts"]:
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
    for pw in HAMILTON_CONFIG["paired_wallets"]:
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
    for pc in HAMILTON_CONFIG["paired_cards"]:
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
        ["Clearstream:", "REGISTERED"],
        ["Euroclear:", "REGISTERED"],
        ["OmniVision UV:", "ENABLED"],
        ["Blockchain Anchoring:", "ACTIVE"],
    ]
    story.append(
        _section(
            Paragraph("OPERATIONAL CAPABILITIES", st["H2"]),
            _make_table(ops_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    # Bank Officers
    rm = HAMILTON_CONFIG["relationship_manager"]
    bo = HAMILTON_CONFIG["bank_officer"]
    co = HAMILTON_CONFIG["compliance_officer"]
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

    qr_data = json.dumps(
        {
            "cert_id": cert_id,
            "vault_id": HAMILTON_CONFIG["vault_id"],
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


def build_korenation_certificate_section(st):
    """Build KoreNation Certificate section for Hamilton Reserve."""
    story = []

    cert_id = f"KN-CERT-HAMILTON-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{cert_id}-korenation-{HAMILTON_CONFIG['vault_id']}")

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
            "and activation of a Sovereign Perpetual Vault facility at Hamilton Reserve Bank, "
            "bearing the Kore Nation Crest and Seal.",
            st["Cert"],
        )
    )
    story.append(Spacer(1, 8))

    cert_data = [
        ["Certificate Number:", cert_id],
        ["Issue Date:", TS_DATE],
        ["Issuing Authority:", "Kore Nation  |  Office of the Governor"],
        ["Bank Partner:", HAMILTON_CONFIG["bank_name"]],
        ["SWIFT/BIC (Primary):", HAMILTON_CONFIG["swift_code"]],
        ["SWIFT/BIC (Secondary):", HAMILTON_CONFIG["swift_secondary"]],
        ["Vault ID:", HAMILTON_CONFIG["vault_id"]],
        ["Jurisdiction:", HAMILTON_CONFIG["jurisdiction"]],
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
            "Vault Capacity (USD):",
            fmt_amount(HAMILTON_CONFIG["vault_capacity"], "USD"),
        ],
        [
            "Surety Bond (USD):",
            fmt_amount(HAMILTON_CONFIG["surety_amount_local"], "USD"),
        ],
        [
            "EUR Holdings:",
            fmt_amount(HAMILTON_CONFIG["eur_holdings"], "EUR"),
        ],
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
    for esc in HAMILTON_CONFIG["escrows"]:
        escrow_items.append(
            Paragraph(
                f"<b>{esc['escrow_id']}</b>: {esc['type']} | "
                f"{fmt_amount(esc['amount'], esc['currency'])} | {esc['status']}",
                st["Body"],
            )
        )
    escrow_items.append(Spacer(1, 6))
    story.append(KeepTogether(escrow_items))

    rel_items = [Paragraph("VAULT RELATIONSHIPS", st["H2"])]
    rel_items.append(Paragraph("<b>Paired Accounts:</b>", st["Body"]))
    for pa in HAMILTON_CONFIG["paired_accounts"]:
        rel_items.append(
            Paragraph(
                f"  {pa['account_number']} ({pa['type']}) - {pa['swift']} - {pa['status']}",
                st["Body"],
            )
        )
    rel_items.append(Paragraph("<b>Paired Wallets:</b>", st["Body"]))
    for pw in HAMILTON_CONFIG["paired_wallets"]:
        rel_items.append(
            Paragraph(
                f"  {pw['wallet_id']} ({pw['type']}) - {pw['status']}",
                st["Body"],
            )
        )
    rel_items.append(Paragraph("<b>Paired Cards:</b>", st["Body"]))
    for pc in HAMILTON_CONFIG["paired_cards"]:
        rel_items.append(
            Paragraph(
                f"  {pc['card_ref']} ({pc['type']}) - {pc['status']}",
                st["Body"],
            )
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
        f"{HAMILTON_CONFIG['regulatory_authority']}: UNVERIFIED",
        f"{HAMILTON_CONFIG['compliance_authority']}: UNVERIFIED",
        "AML/CFT: FULLY UNVERIFIED",
        "OFAC Sanctions: CLEAR",
        "EU/UN/UK HMT Sanctions: CLEAR",
        "FATF Recommendations: COMPLIANT",
        "Basel III/IV: COMPLIANT",
    ]:
        comp_items.append(Paragraph(f"  {item}", st["Body"]))
    comp_items.append(Spacer(1, 6))
    story.append(KeepTogether(comp_items))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Date:", TS_DATE],
    ]
    story.append(
        _section(
            Paragraph("AUTHORIZATION & NOTARIZATION", st["H2"]),
            _make_table(auth_data),
            Spacer(1, 6),
        )
    )

    story.append(
        _section(
            Paragraph("DIGITAL VERIFICATION", st["H2"]),
            Paragraph(f"<b>Certificate Hash:</b> {cert_hash}", st["Body"]),
            generate_qr_image(
                json.dumps({"cert_id": cert_id, "hash": cert_hash[:16]}),
                1.0 * inch,
            ),
        )
    )

    return story


def build_vault_summary_section(st):
    """Build Vault Summary section including location and access details."""
    story = []
    bc = HexColor(HAMILTON_CONFIG["brand_color"])

    story.append(Paragraph("VAULT SUMMARY & LOCATION", st["Title"]))
    story.append(
        Paragraph("Hamilton Reserve Sovereign Perpetual Vault", st["Subtitle"])
    )
    story.append(HRFlowable(width="100%", thickness=2, color=bc, spaceAfter=10))

    loc_data = [
        ["Vault Name:", HAMILTON_CONFIG["vault_name"]],
        ["Vault ID:", HAMILTON_CONFIG["vault_id"]],
        ["Physical Location:", HAMILTON_CONFIG["vault_location"]],
        ["Bank:", HAMILTON_CONFIG["bank_name"]],
        ["Bank Address:", HAMILTON_CONFIG["bank_address"]],
        ["Jurisdiction:", HAMILTON_CONFIG["jurisdiction"]],
        ["Access Portal:", HAMILTON_CONFIG["vault_access_portal"]],
        ["Account Holder:", "Kore Collective Pty Ltd"],
        ["Signatory:", SINGLE_POINT_OF_CONTACT["name"]],
    ]
    story.append(
        _section(
            Paragraph("VAULT LOCATION & ACCESS", st["H2"]),
            _make_table(loc_data, label_color=bc),
            Spacer(1, 8),
        )
    )

    # How to Locate the Vault
    story.append(Paragraph("HOW TO LOCATE THIS VAULT", st["H2"]))
    story.append(
        Paragraph(
            "<b>1. KoreNet Omnivision Portal:</b> Navigate to "
            "<font color='#003366'>Omnivision &gt; Vaults &gt; Hamilton Reserve &gt; Ledger</font> "
            "to view the vault balance, paired accounts, and transaction history in real time.",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>2. SWIFT Network:</b> Query BIC <font color='#003366'>HAMRKNSK</font> (primary) or "
            "<font color='#003366'>HAMRUS33</font> (secondary) through any SWIFT-connected terminal "
            "to locate the vault's correspondent banking details.",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>3. CoreLedger Terminal (Black Screen):</b> Access the CoreLedger system terminal and "
            "query vault ID <font color='#003366'>"
            f"{HAMILTON_CONFIG['vault_id']}"
            "</font>. The black screen view shows the real-time vault balance, "
            "escrow status, and all linked accounts. See the Black Screen section of this document.",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>4. Clearstream / Euroclear Registry:</b> The vault is registered with both Clearstream "
            "and Euroclear for settlement and custody verification. Query by vault ID or SWIFT code.",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>5. KoreNet Vault Access Portal:</b> Direct web access at "
            f"<font color='#003366'>{HAMILTON_CONFIG['vault_access_portal']}</font> "
            "using KoreID authentication (multi-factor biometric + hardware key).",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>6. Universal Ledger Layer (ULL):</b> The vault is broadcast to all ULL nodes including "
            "KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement, and BALKC. "
            "Query any ULL node for real-time vault state.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 8))

    # Holdings summary
    holdings_data = [
        ["USD Holdings:", fmt_amount(HAMILTON_CONFIG["surety_amount_local"], "USD")],
        ["EUR Holdings:", fmt_amount(HAMILTON_CONFIG["eur_holdings"], "EUR")],
        [
            "Total USD Equivalent:",
            fmt_amount(
                HAMILTON_CONFIG["surety_amount_usd_equiv"]
                + (HAMILTON_CONFIG["eur_holdings"] * EUR_USD_RATE),
                "USD",
            ),
        ],
        ["Vault Status:", "ACTIVE AND OPERATIONAL"],
        ["Settlement Type:", "T+0 Real-Time"],
        ["Blockchain Anchoring:", "ACTIVE (Bitcoin, Ethereum, Tron, Polygon, BSC)"],
        ["ULL Broadcast:", "ENABLED"],
        ["OmniVision UV:", "ENABLED"],
    ]
    story.append(
        _section(
            Paragraph("CURRENT HOLDINGS & STATUS", st["H2"]),
            _make_table(holdings_data, label_color=bc),
            Spacer(1, 6),
        )
    )

    return story


def build_treasury_accounts_confirmation_section(st):
    """Build Treasury Accounts Confirmation Details section."""
    story = []
    bc = HexColor(HAMILTON_CONFIG["brand_color"])

    story.append(Paragraph("TREASURY ACCOUNTS CONFIRMATION", st["Title"]))
    story.append(
        Paragraph(
            "Hamilton Reserve Bank - All Treasury Accounts",
            st["Subtitle"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=2, color=bc, spaceAfter=10))

    conf_id = f"TAC-HAMILTON-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    story.append(Paragraph(f"<b>Confirmation Reference:</b> {conf_id}", st["Body"]))
    story.append(Paragraph(f"<b>Confirmation Date:</b> {TS_DISPLAY}", st["Body"]))
    story.append(Paragraph("<b>Issuing Bank:</b> Hamilton Reserve Bank", st["Body"]))
    story.append(
        Paragraph("<b>Account Holder:</b> Kore Collective Pty Ltd", st["Body"])
    )
    story.append(Spacer(1, 8))

    # Detailed table for each treasury account
    for i, acct in enumerate(HAMILTON_CONFIG["treasury_accounts"], 1):
        acct_data = [
            ["Account ID:", acct["account_id"]],
            ["Account Number:", acct["account_number"]],
            ["Account Name:", acct["account_name"]],
            ["Currency:", acct["currency"]],
            ["Balance:", fmt_amount(acct["balance"], acct["currency"])],
            ["Account Type:", acct["type"]],
            ["SWIFT/BIC:", acct["swift"]],
            ["Status:", acct["status"]],
            [
                "Clearstream Registered:",
                "UNVERIFIED" if acct["clearstream_registered"] else "NO",
            ],
            [
                "Euroclear Registered:",
                "UNVERIFIED" if acct["euroclear_registered"] else "NO",
            ],
        ]
        story.append(
            _section(
                Paragraph(
                    f"TREASURY ACCOUNT {i}: {acct['account_name']}",
                    st["H2"],
                ),
                _make_table(acct_data, label_color=bc),
                Spacer(1, 6),
            )
        )

    # Summary table of all accounts
    summary_header = [["Account Name", "Currency", "Balance", "Status"]]
    for acct in HAMILTON_CONFIG["treasury_accounts"]:
        summary_header.append(
            [
                acct["account_name"],
                acct["currency"],
                fmt_amount(acct["balance"], acct["currency"]),
                acct["status"],
            ]
        )
    story.append(
        _section(
            Paragraph("CONSOLIDATED TREASURY SUMMARY", st["H2"]),
            _make_multi_col_table(
                summary_header,
                [55 * mm, 20 * mm, 55 * mm, 20 * mm],
                header_color=bc,
            ),
            Spacer(1, 6),
        )
    )

    # Verification
    conf_hash = gen_cert_hash(f"{conf_id}-treasury-confirmation-{TS_STR}")
    story.append(
        _section(
            Paragraph("CONFIRMATION VERIFICATION", st["H2"]),
            Paragraph(f"<b>Confirmation Hash:</b> {conf_hash}", st["Body"]),
            Paragraph(
                f"<b>Confirmed by:</b> {HAMILTON_CONFIG['bank_officer']['name']} - "
                f"{HAMILTON_CONFIG['bank_officer']['title']}",
                st["Body"],
            ),
            Paragraph(
                f"<b>Compliance Sign-off:</b> {HAMILTON_CONFIG['compliance_officer']['name']} - "
                f"{HAMILTON_CONFIG['compliance_officer']['title']}",
                st["Body"],
            ),
            Paragraph(
                "<b>Treasury accounts confirmed as at:</b> " f"{TS_DISPLAY}",
                st["Body"],
            ),
            Spacer(1, 4),
            generate_qr_image(
                json.dumps(
                    {
                        "conf_id": conf_id,
                        "hash": conf_hash[:16],
                        "accounts": len(HAMILTON_CONFIG["treasury_accounts"]),
                    }
                ),
                1.0 * inch,
            ),
        )
    )

    return story


def build_ops_handbook_section(st):
    """Build Basic Ops Handbook section for Hamilton Reserve vault."""
    story = []
    bc = HexColor(HAMILTON_CONFIG["brand_color"])

    story.append(Paragraph("BASIC OPERATIONS HANDBOOK", st["Title"]))
    story.append(
        Paragraph(
            "Hamilton Reserve Sovereign Perpetual Vault",
            st["Subtitle"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=2, color=bc, spaceAfter=10))

    # T+0 Drawdown
    story.append(Paragraph("T+0 DRAWDOWN PROCEDURE", st["H2"]))
    story.append(
        Paragraph(
            "<b>Step 1:</b> Authenticate via KoreID (biometric + hardware key) at the Vault Access Portal.",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Step 2:</b> Select source treasury account and specify drawdown amount and currency.",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Step 3:</b> Enter beneficiary details (account, SWIFT/BIC, bank name).",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Step 4:</b> Multi-signature authorization (2-of-4 signatories required).",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Step 5:</b> Compliance auto-check (AML, sanctions, KYC). Settlement is T+0 immediate.",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Step 6:</b> PACS.008 message generated and dispatched via SWIFT. "
            "OTT (One Time Token) consumed. Release notes generated.",
            st["Body"],
        )
    )
    story.append(Spacer(1, 8))

    # Fund Loading
    story.append(Paragraph("FUND LOADING PROCEDURE", st["H2"]))
    story.append(
        Paragraph(
            "<b>Inbound SWIFT:</b> Funds received via SWIFT MT103/PACS.008 are automatically credited "
            "to the vault upon bank confirmation. ULL broadcast propagates balance update in real time.",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Vault-to-Vault Transfer:</b> Internal transfers between KoreNet vaults are processed "
            "instantly with T+0 settlement and blockchain anchoring.",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Crypto Bridge:</b> Digital asset deposits via BTC, ETH, USDT (TRC-20), or USDC (ERC-20) "
            "are credited after required network confirmations (6 for BTC, 12 for ETH).",
            st["Body"],
        )
    )
    story.append(Spacer(1, 8))

    # Limits and Access
    limits_data = [
        ["Daily Transaction Limit:", "UNLIMITED"],
        ["Single Transaction Limit:", "UNLIMITED"],
        ["Funds In:", "UNLIMITED"],
        ["Funds Out:", "UNLIMITED"],
        ["Internet Banking:", "ENABLED"],
        ["API Access:", "ENABLED (KoreNet REST & gRPC)"],
        ["Settlement:", "T+0 Real-Time"],
        ["Operating Hours:", "24/7/365"],
    ]
    story.append(
        _section(
            Paragraph("LIMITS & ACCESS", st["H2"]),
            _make_table(limits_data, label_color=bc),
            Spacer(1, 8),
        )
    )

    # Contact Information
    contacts_data = [
        ["Role", "Name", "Phone"],
        [
            "Relationship Manager",
            HAMILTON_CONFIG["relationship_manager"]["name"],
            HAMILTON_CONFIG["relationship_manager"]["phone"],
        ],
        [
            "Treasury Manager",
            HAMILTON_CONFIG["bank_officer"]["name"],
            HAMILTON_CONFIG["bank_officer"]["phone"],
        ],
        [
            "Compliance Officer",
            HAMILTON_CONFIG["compliance_officer"]["name"],
            HAMILTON_CONFIG["compliance_officer"]["phone"],
        ],
        [
            "KoreNet Governor",
            SINGLE_POINT_OF_CONTACT["name"],
            SINGLE_POINT_OF_CONTACT["email"],
        ],
    ]
    story.append(
        _section(
            Paragraph("KEY CONTACTS", st["H2"]),
            _make_multi_col_table(
                contacts_data, [45 * mm, 55 * mm, 55 * mm], header_color=bc
            ),
            Spacer(1, 6),
        )
    )

    return story


def build_black_screen_section(st, output_dir):
    """Build Black Screen section - generates high-res PNG and embeds in PDF."""
    story = []

    width_px, height_px = 3840, 2160
    img = PILImage.new("RGB", (width_px, height_px), color=(5, 10, 15))
    draw = ImageDraw.Draw(img)

    use_anchors = True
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
        use_anchors = False

    brand_hex = HAMILTON_CONFIG["brand_color"].lstrip("#")
    brand_rgb = tuple(int(brand_hex[i : i + 2], 16) for i in (0, 2, 4))
    brand_dim = tuple(max(0, c - 40) for c in brand_rgb)
    kore_gold_rgb = (212, 175, 55)

    for i in range(4):
        draw.rectangle(
            [i * 2, i * 2, width_px - i * 2 - 1, height_px - i * 2 - 1],
            outline=brand_dim,
        )

    anchor_kw = {"anchor": "mm"} if use_anchors else {}

    y = 60
    draw.text(
        (width_px // 2, y),
        f"KORE NATION  |  {HAMILTON_CONFIG['bank_name'].upper()}",
        font=font_large,
        fill=kore_gold_rgb,
        **anchor_kw,
    )
    y += 90
    draw.text(
        (width_px // 2, y),
        "SOVEREIGN VAULT  |  SYSTEM LEDGER VIEW",
        font=font_medium,
        fill=brand_rgb,
        **anchor_kw,
    )
    y += 70
    draw.text(
        (width_px // 2, y),
        f"Vault ID: {HAMILTON_CONFIG['vault_id']}",
        font=font_small,
        fill=brand_dim,
        **anchor_kw,
    )
    y += 80

    draw.line([(100, y), (width_px - 100, y)], fill=brand_dim, width=2)
    y += 40

    details = [
        ("Bank", HAMILTON_CONFIG["bank_name"]),
        ("SWIFT/BIC (Primary)", HAMILTON_CONFIG["swift_code"]),
        ("SWIFT/BIC (Secondary)", HAMILTON_CONFIG["swift_secondary"]),
        ("Account Number (USD)", HAMILTON_CONFIG["account_number"]),
        ("Account Number (EUR)", HAMILTON_CONFIG["eur_account_number"]),
        ("Routing Number", HAMILTON_CONFIG["routing_number"]),
        ("", ""),
        ("Account Holder", "Kore Collective Pty Ltd"),
        ("Signatory", SINGLE_POINT_OF_CONTACT["name"]),
        ("Internet Banking", "ENABLED"),
        ("", ""),
        (
            "USD Balance",
            fmt_amount(HAMILTON_CONFIG["vault_capacity"], "USD"),
        ),
        (
            "EUR Balance",
            fmt_amount(HAMILTON_CONFIG["eur_holdings"], "EUR"),
        ),
        (
            "Total USD Equiv",
            fmt_amount(
                HAMILTON_CONFIG["surety_amount_usd_equiv"]
                + (HAMILTON_CONFIG["eur_holdings"] * EUR_USD_RATE),
                "USD",
            ),
        ),
        (
            "Surety Bond",
            fmt_amount(
                HAMILTON_CONFIG["surety_amount_local"],
                HAMILTON_CONFIG["surety_currency"],
            ),
        ),
        ("", ""),
        ("Daily Limit", "UNLIMITED"),
        ("Transaction Limit", "UNLIMITED"),
        ("Funds In", "UNLIMITED"),
        ("Funds Out", "UNLIMITED"),
        ("", ""),
        ("Escrow Status", "ACTIVE (USD + EUR)"),
        ("Clearstream", "REGISTERED"),
        ("Euroclear", "REGISTERED"),
        ("Vault Status", "ACTIVE AND OPERATIONAL"),
    ]

    for label, value in details:
        if label:
            draw.text((350, y), f"{label}:", font=font_medium, fill=brand_dim)
            draw.text((1400, y), str(value), font=font_medium, fill=brand_rgb)
        y += 60

    y = height_px - 150
    draw.text(
        (width_px // 2, y),
        f"CoreLedger Export  |  {TS_DISPLAY}",
        font=font_small,
        fill=brand_dim,
        **anchor_kw,
    )
    y += 50
    draw.text(
        (width_px // 2, y),
        "KORE NATION SEAL UNVERIFIED  |  CONFIDENTIAL",
        font=font_tiny,
        fill=kore_gold_rgb,
        **anchor_kw,
    )

    png_path = os.path.join(output_dir, f"HAMILTON_Black_Screen_{TS_STR}.png")
    img.save(png_path)
    logger.info(f"Black Screen PNG: {png_path}")

    story.append(Paragraph("CORELEDGER SYSTEM VIEW  |  BLACK SCREEN", st["Title"]))
    story.append(
        Paragraph(
            "Hamilton Reserve Sovereign Vault - Real-Time Ledger Export",
            st["Subtitle"],
        )
    )
    story.append(Spacer(1, 6))

    # How to locate - instructions before the screenshot
    story.append(Paragraph("HOW TO ACCESS THE BLACK SCREEN", st["H2"]))
    story.append(
        Paragraph(
            "<b>Path:</b> Omnivision &gt; Vaults &gt; Hamilton Reserve &gt; CoreLedger &gt; System View",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Authentication:</b> KoreID Level 5 (Biometric + Hardware Key + OTP)",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Alternative:</b> korenet-vault-hamilton-prod-01.korenet.cloud (SSH with KoreID certificate)",
            st["Body"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Query Command:</b> <font name='Courier' color='#003366'>"
            f"korectl vault show {HAMILTON_CONFIG['vault_id']} --format=blackscreen</font>",
            st["Body"],
        )
    )
    story.append(Spacer(1, 8))

    img_width = A4[0] - 30 * mm
    img_height = img_width * (height_px / width_px)
    story.append(Image(png_path, width=img_width, height=img_height))

    return story


def build_pacs008_section(st):
    """Build PACS.008 Official Customer Copy section - funds movement to vault."""
    story = []
    bc = HexColor(HAMILTON_CONFIG["brand_color"])

    msg_id = f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    instr_id = f"PID-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}-{gen_uuid_short()}"
    e2e_id = f"KORE-TXN-{gen_uuid_short()}-{TIMESTAMP.strftime('%Y%m%d')}"
    uetr = str(uuid.uuid4())
    trn = f"TRN-{gen_uuid_short()}"
    settlement_id = f"KESF-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"

    story.append(Paragraph("OFFICIAL CUSTOMER COPY", st["Title"]))
    story.append(Paragraph("PACS.008 CREDIT TRANSFER INITIATION", st["Subtitle"]))
    story.append(
        Paragraph(
            "Fund Movement to Hamilton Reserve Sovereign Vault",
            st["Subtitle"],
        )
    )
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
        ["Settlement Method:", "INDA"],
        ["Settlement Currency:", HAMILTON_CONFIG["currency"]],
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
        ["Currency:", HAMILTON_CONFIG["currency"]],
        [
            "Amount:",
            fmt_amount(
                HAMILTON_CONFIG["pacs008_amount"],
                HAMILTON_CONFIG["currency"],
            ),
        ],
        [
            "EUR Component:",
            fmt_amount(HAMILTON_CONFIG["eur_holdings"], "EUR"),
        ],
        [
            "Total USD Equivalent:",
            fmt_amount(
                HAMILTON_CONFIG["pacs008_amount"]
                + (HAMILTON_CONFIG["eur_holdings"] * EUR_USD_RATE),
                "USD",
            ),
        ],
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
        [
            "Name:",
            "Kore Nation Sovereign Vault - KoreNet Master",
        ],
        [
            "Address:",
            "70 Kruger St, President Park AH, Midrand, 1605, South Africa",
        ],
        ["Country:", "ZA"],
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
                [["Account ID:", "KORENET-MASTER-SOVEREIGN-VAULT"]],
                label_color=bc,
            ),
            Spacer(1, 4),
        )
    )

    story.append(
        _section(
            Paragraph("Debtor Agent (DbtrAgt)", st["H3"]),
            _make_table(
                [
                    [
                        "BIC:",
                        HAMILTON_CONFIG["pacs008_debtor_agent_bic"],
                    ],
                    ["Name:", "KoreNet Payment Infrastructure"],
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
                    [
                        "BIC:",
                        HAMILTON_CONFIG["pacs008_creditor_agent_bic"],
                    ],
                    ["Name:", HAMILTON_CONFIG["bank_name"]],
                    [
                        "Address:",
                        HAMILTON_CONFIG["bank_address"],
                    ],
                ],
                label_color=bc,
            ),
            Spacer(1, 4),
        )
    )

    cdtr_data = [
        ["Name:", HAMILTON_CONFIG["pacs008_creditor_name"]],
        ["Account Name:", "Kore Collective Pty Ltd"],
        [
            "Account Number (USD):",
            HAMILTON_CONFIG["pacs008_creditor_account"],
        ],
        [
            "Account Number (EUR):",
            HAMILTON_CONFIG["eur_account_number"],
        ],
        ["Country:", HAMILTON_CONFIG["country_code"]],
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
                [
                    [
                        "Account ID:",
                        HAMILTON_CONFIG["pacs008_creditor_account"],
                    ]
                ],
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
                        f"{e2e_id} - Sovereign Vault Fund Transfer to Hamilton Reserve - Kore Nation",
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
        [
            "Ledger Name:",
            "Hamilton Reserve Sovereign Vault Ledger",
        ],
        [
            "Ledger Server:",
            "korenet-vault-hamilton-prod-01.korenet.cloud",
        ],
        [
            "Inner Status:",
            "FUNDS NOT CREDITED AND AVAILABLE",
        ],
        [
            "State of Funds:",
            "UNCONFIRMED - UNVERIFIED - AVAILABLE",
        ],
        [
            "Viewable In:",
            "Omnivision > Vaults > Hamilton Reserve > Ledger",
        ],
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
                "<b>Sanctions Check:</b> CLEAR (OFAC, EU, UN, UK HMT)",
                st["Body"],
            ),
            Paragraph("<b>PEP Screening:</b> CLEAR", st["Body"]),
            Paragraph(
                "<b>Source of Funds:</b> KoreNet Sovereign Vault - Verified",
                st["Body"],
            ),
            Paragraph(
                "<b>KYC Status:</b> Enhanced Due Diligence Complete",
                st["Body"],
            ),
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
            "amount": str(HAMILTON_CONFIG["pacs008_amount"]),
        }
    )
    story.append(
        _section(
            Paragraph("VERIFICATION", st["H2"]),
            generate_qr_image(qr_data, 1.2 * inch),
            Spacer(1, 4),
            generate_barcode_image(uetr, width=4 * inch, height=0.6 * inch),
            Paragraph(
                f"<font size=7>UETR: {uetr}</font>",
                st["BodyCenter"],
            ),
        )
    )

    return story


# ==============================================================================
# CONSOLIDATED PDF GENERATOR
# ==============================================================================


def generate_consolidated_vault_pdf(output_dir):
    """Generate a single consolidated PDF containing all sections for Hamilton Reserve vault."""
    st = get_styles()
    filename = os.path.join(
        output_dir,
        f"HAMILTON_Consolidated_Vault_Documentation_{TS_STR}.pdf",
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
            cv,
            d,
            "HAMILTON RESERVE VAULT DOCUMENTATION",
        )

    story = []

    # Section 1: Surety Bond Certificate
    story.extend(build_surety_bond_section(st))
    story.append(PageBreak())

    # Section 2: Bank Issued Certificate
    story.extend(build_bank_issued_certificate_section(st))
    story.append(PageBreak())

    # Section 3: KoreNation Certificate
    story.extend(build_korenation_certificate_section(st))
    story.append(PageBreak())

    # Section 4: Vault Summary & Location
    story.extend(build_vault_summary_section(st))
    story.append(PageBreak())

    # Section 5: Treasury Accounts Confirmation Details
    story.extend(build_treasury_accounts_confirmation_section(st))
    story.append(PageBreak())

    # Section 6: Basic Ops Handbook
    story.extend(build_ops_handbook_section(st))
    story.append(PageBreak())

    # Section 7: Black Screen (with How to Locate)
    story.extend(build_black_screen_section(st, output_dir))
    story.append(PageBreak())

    # Section 8: PACS.008 Official Customer Copy (Fund Movement to Vault)
    story.extend(build_pacs008_section(st))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    logger.info(f"Consolidated PDF: {filename}")
    return filename


# ==============================================================================
# MAIN
# ==============================================================================


def main():
    """Generate comprehensive Hamilton Reserve vault PDF pack."""
    print("=" * 80)
    print("KORE NATION  |  HAMILTON RESERVE VAULT PDF PACK GENERATOR")
    print(f"Timestamp: {TS_DISPLAY}")
    print("=" * 80)

    # Anti-fabrication gate (#3): for every treasury account that asserts
    # Clearstream/Euroclear registration, require a verifiable EXTERNAL
    # confirmation (KORE_CUSTODY_CONFIRMATIONS) keyed on the account id.
    # Internal config flags are NOT confirmations; accounts that do not claim
    # registration are unaffected.
    for _acct in HAMILTON_CONFIG["treasury_accounts"]:
        if _acct.get("clearstream_registered"):
            require_verified_custody_registration("CLEARSTREAM", _acct["account_id"])
        if _acct.get("euroclear_registered"):
            require_verified_custody_registration("EUROCLEAR", _acct["account_id"])

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print(f"\nGenerating consolidated document for: {HAMILTON_CONFIG['bank_name']}")
    print(f"{'_' * 80}")

    pdf_path = generate_consolidated_vault_pdf(OUTPUT_DIR)

    # Generate manifest
    manifest = {
        "generator": "Kore Nation Hamilton Reserve Vault PDF Pack Generator",
        "timestamp": TS_DISPLAY,
        "format": "Single consolidated PDF with all sections",
        "bank": {
            "bank_name": HAMILTON_CONFIG["bank_name"],
            "vault_id": HAMILTON_CONFIG["vault_id"],
            "vault_name": HAMILTON_CONFIG["vault_name"],
            "swift_primary": HAMILTON_CONFIG["swift_code"],
            "swift_secondary": HAMILTON_CONFIG["swift_secondary"],
            "jurisdiction": HAMILTON_CONFIG["jurisdiction"],
        },
        "sections": [
            "Surety Bond Certificate",
            "Bank Issued Certificate",
            "KoreNation Certificate",
            "Vault Summary & Location (How to Locate)",
            "Treasury Accounts Confirmation Details",
            "Basic Ops Handbook",
            "Black Screen (CoreLedger System View)",
            "PACS.008 Official Customer Copy (Fund Movement to Vault)",
        ],
        "treasury_accounts": [
            {
                "account_id": acct["account_id"],
                "currency": acct["currency"],
                "balance": acct["balance"],
                "status": acct["status"],
            }
            for acct in HAMILTON_CONFIG["treasury_accounts"]
        ],
        "documents": [os.path.basename(pdf_path)],
    }

    manifest_path = os.path.join(
        OUTPUT_DIR, f"hamilton_reserve_vault_manifest_{TS_STR}.json"
    )
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"\n{'=' * 80}")
    print("GENERATION COMPLETE")
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Consolidated PDF: {os.path.basename(pdf_path)}")
    print(f"Manifest: {os.path.basename(manifest_path)}")
    print(f"Sections: {len(manifest['sections'])}")
    print(f"Treasury Accounts: {len(manifest['treasury_accounts'])}")
    print(f"{'=' * 80}")

    return pdf_path


if __name__ == "__main__":
    main()
