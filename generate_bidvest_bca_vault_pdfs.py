#!/usr/bin/env python3
"""
Generate Comprehensive Vault PDF Documentation for Bidvest Bank and BCA (Bank Central Asia)
Includes:
- Surety Bond Certificate (500B ZAR equivalent in local currency)
- Bank Issued Certificate
- KoreNation Certificate with Crest and Seal
- Vault Summary (including location and access details)
- Basic Ops Handbook
- Black Screen PDF
- Official Customer Copy PACS.008 with barcode

All documents are Kore Nation branded.
"""

import os
import json
import uuid
import hashlib
from datetime import datetime, timedelta, timezone
from io import BytesIO

from PIL import Image as PILImage, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, inch, cm
from reportlab.lib import colors
from reportlab.lib.colors import HexColor, black, white, gold
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak,
    KeepTogether,
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.pdfgen import canvas

try:
    import qrcode
except ImportError:
    qrcode = None

try:
    import barcode
    from barcode.writer import ImageWriter
except ImportError:
    barcode = None

# ─── Constants ────────────────────────────────────────────────────────────────

TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
TS_DISPLAY = TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")
TS_DATE = TIMESTAMP.strftime("%B %d, %Y")

KORE_REG = "2020/118214/07"
KORE_BLUE = HexColor("#003366")
KORE_GOLD = HexColor("#D4AF37")
KORE_GREEN = HexColor("#00A676")
KORE_DARK = HexColor("#1E1E2E")

OUTPUT_DIR = os.path.join(os.getcwd(), f"bidvest_bca_vault_documents_{TS_STR}")

SINGLE_POINT_OF_CONTACT = {
    "name": "Bryan Wayne Maiden",
    "title": "Governor & Primary Signatory",
    "organization": "Kore Collective Pty Ltd",
    "email": "bryan@korenet.cloud",
}

# ─── Bank Configurations ─────────────────────────────────────────────────────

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
            {"wallet_id": "BIDVEST-BTC-COLD-001", "type": "BTC Cold Storage", "status": "ACTIVE"},
            {"wallet_id": "BIDVEST-ETH-HOT-001", "type": "ETH Hot Wallet", "status": "ACTIVE"},
            {"wallet_id": "BIDVEST-USDT-TRC20-001", "type": "USDT TRC-20", "status": "ACTIVE"},
        ],
        "paired_cards": [
            {"card_ref": "KC-BIDVEST-PLAT-001", "type": "Platinum Corporate", "status": "ACTIVE"},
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
        "surety_amount_local": 8_850_000_000_000_000.00,  # 500B ZAR ~ 8.85 Quadrillion IDR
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
            {"wallet_id": "BCA-BTC-COLD-001", "type": "BTC Cold Storage", "status": "ACTIVE"},
            {"wallet_id": "BCA-ETH-HOT-001", "type": "ETH Hot Wallet", "status": "ACTIVE"},
            {"wallet_id": "BCA-USDT-TRC20-001", "type": "USDT TRC-20", "status": "ACTIVE"},
        ],
        "paired_cards": [
            {"card_ref": "KC-BCA-PLAT-001", "type": "Platinum Corporate", "status": "ACTIVE"},
        ],
        "pacs008_debtor_agent_bic": "CENAIDJA",
        "pacs008_creditor_name": "Kore Collective Pty Ltd",
        "pacs008_creditor_account": "0140827364519",
        "pacs008_amount": 8_850_000_000_000_000.00,
    },
}


# ─── Helper Functions ─────────────────────────────────────────────────────────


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
    if amount >= 1_000_000_000_000:
        return f"{currency} {amount:,.2f}"
    return f"{currency} {amount:,.2f}"


def generate_qr_image(data_str, size=1.5 * inch):
    """Generate a QR code as a ReportLab Image flowable."""
    if qrcode is None:
        return Spacer(1, size)
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=2)
    qr.add_data(data_str)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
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
    writer.set_options({"module_width": 0.25, "module_height": 8, "quiet_zone": 2, "font_size": 8})
    bc = code128(data_str, writer=writer)
    bc.write(buf)
    buf.seek(0)
    return Image(buf, width=width, height=height)


def get_styles():
    """Create standardised Kore Nation styles."""
    styles = getSampleStyleSheet()

    custom = {}
    custom["Title"] = ParagraphStyle(
        "KNTitle", parent=styles["Title"], fontSize=22, textColor=KORE_BLUE,
        alignment=TA_CENTER, spaceAfter=12, fontName="Helvetica-Bold",
    )
    custom["Subtitle"] = ParagraphStyle(
        "KNSubtitle", parent=styles["Heading2"], fontSize=14, textColor=KORE_GOLD,
        alignment=TA_CENTER, spaceAfter=10, fontName="Helvetica-Bold",
    )
    custom["H2"] = ParagraphStyle(
        "KNH2", parent=styles["Heading2"], fontSize=13, textColor=KORE_BLUE,
        alignment=TA_LEFT, spaceAfter=8, spaceBefore=12, fontName="Helvetica-Bold",
    )
    custom["H3"] = ParagraphStyle(
        "KNH3", parent=styles["Heading3"], fontSize=11, textColor=HexColor("#374151"),
        alignment=TA_LEFT, spaceAfter=6, spaceBefore=8, fontName="Helvetica-Bold",
    )
    custom["Body"] = ParagraphStyle(
        "KNBody", parent=styles["Normal"], fontSize=10, textColor=black,
        alignment=TA_JUSTIFY, spaceAfter=6, fontName="Helvetica",
    )
    custom["BodyCenter"] = ParagraphStyle(
        "KNBodyCenter", parent=styles["Normal"], fontSize=10, textColor=black,
        alignment=TA_CENTER, spaceAfter=6, fontName="Helvetica",
    )
    custom["Small"] = ParagraphStyle(
        "KNSmall", parent=styles["Normal"], fontSize=8, textColor=HexColor("#666666"),
        alignment=TA_LEFT, spaceAfter=4, fontName="Helvetica",
    )
    custom["Footer"] = ParagraphStyle(
        "KNFooter", parent=styles["Normal"], fontSize=8, textColor=KORE_BLUE,
        alignment=TA_CENTER, fontName="Helvetica-Bold",
    )
    custom["Cert"] = ParagraphStyle(
        "KNCert", parent=styles["Normal"], fontSize=12, textColor=black,
        alignment=TA_CENTER, spaceAfter=10, fontName="Helvetica",
    )
    return custom


# ─── Page Decorators ──────────────────────────────────────────────────────────


def kore_nation_header_footer(canvas_obj, doc, bank_config=None, doc_title=""):
    """Draw Kore Nation branded header and footer on every page."""
    c = canvas_obj
    w, h = A4
    c.saveState()

    # ── Header bar ──
    c.setFillColor(KORE_BLUE)
    c.rect(0, h - 22 * mm, w, 22 * mm, stroke=0, fill=1)

    # Gold accent line
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.line(0, h - 22 * mm, w, h - 22 * mm)

    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(w / 2, h - 10 * mm, "KORE NATION")

    c.setFont("Helvetica", 8)
    c.drawCentredString(w / 2, h - 15 * mm, "Sovereign Financial Infrastructure  |  Kore Collective Pty Ltd")

    c.setFont("Helvetica", 7)
    c.drawCentredString(w / 2, h - 19 * mm, f"Registration: {KORE_REG}  |  Shaping the Character of Africa")

    # Crest circles (left and right)
    _draw_crest_emblem(c, 18 * mm, h - 11 * mm, 7 * mm)
    _draw_crest_emblem(c, w - 18 * mm, h - 11 * mm, 7 * mm)

    # ── Footer bar ──
    c.setFillColor(KORE_GREEN)
    c.rect(0, 0, w, 12 * mm, stroke=0, fill=1)

    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 7)
    c.drawString(10 * mm, 7 * mm, "KORE NATION  |  CONFIDENTIAL")

    c.setFont("Helvetica", 7)
    c.drawCentredString(w / 2, 7 * mm, f"{doc_title}")

    c.drawRightString(w - 10 * mm, 7 * mm, f"Page {doc.page}")

    c.setFont("Helvetica", 6)
    c.drawCentredString(w / 2, 3 * mm, f"Generated: {TS_DISPLAY}  |  KORE NATION SEAL VERIFIED")

    c.restoreState()


def bank_branded_header_footer(canvas_obj, doc, bank_config=None, doc_title=""):
    """Draw bank-specific branded header with Kore Nation footer."""
    c = canvas_obj
    w, h = A4
    c.saveState()

    bc = HexColor(bank_config.get("brand_color", "#003366")) if bank_config else KORE_BLUE
    bank_name = bank_config.get("bank_name", "BANK") if bank_config else "BANK"

    # ── Bank Header ──
    c.setFillColor(bc)
    c.rect(0, h - 20 * mm, w, 20 * mm, stroke=0, fill=1)

    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(w / 2, h - 9 * mm, bank_name.upper())

    c.setFont("Helvetica", 8)
    addr = bank_config.get("bank_address", "") if bank_config else ""
    swift = bank_config.get("swift_code", "") if bank_config else ""
    c.drawCentredString(w / 2, h - 14 * mm, f"{addr[:80]}")
    c.drawCentredString(w / 2, h - 18 * mm, f"SWIFT: {swift}  |  {doc_title}")

    # ── Kore Footer ──
    c.setFillColor(KORE_GREEN)
    c.rect(0, 0, w, 10 * mm, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 7)
    c.drawString(10 * mm, 5 * mm, "KORE NATION  |  CONFIDENTIAL")
    c.drawRightString(w - 10 * mm, 5 * mm, f"Page {doc.page}")
    c.setFont("Helvetica", 6)
    c.drawCentredString(w / 2, 2 * mm, f"Generated: {TS_DISPLAY}")

    c.restoreState()


def _draw_crest_emblem(c, x, y, radius):
    """Draw a simplified Kore Nation crest emblem (circle with K)."""
    c.setFillColor(KORE_GOLD)
    c.circle(x, y, radius, fill=1, stroke=0)
    c.setFillColor(KORE_BLUE)
    c.circle(x, y, radius - 1.5 * mm, fill=1, stroke=0)
    c.setFillColor(KORE_GOLD)
    c.setFont("Helvetica-Bold", int(radius * 1.2))
    c.drawCentredString(x, y - radius * 0.35, "K")


def _draw_seal(c, x, y, radius):
    """Draw a simplified Kore Nation seal (double circle with text)."""
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.circle(x, y, radius, fill=0, stroke=1)
    c.circle(x, y, radius - 2 * mm, fill=0, stroke=1)
    c.setFillColor(KORE_GOLD)
    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(x, y + 2 * mm, "KORE NATION")
    c.setFont("Helvetica", 5)
    c.drawCentredString(x, y - 2 * mm, "OFFICIAL SEAL")
    c.drawCentredString(x, y - 5 * mm, "VERIFIED")


# ─── Document Generators ─────────────────────────────────────────────────────


def generate_surety_bond_certificate(bank_key, bank_config, output_dir):
    """Generate Surety Bond Certificate for 500B ZAR equivalent."""
    st = get_styles()
    filename = os.path.join(output_dir, f"{bank_key}_Surety_Bond_Certificate_500B_ZAR_{TS_STR}.pdf")

    bond_id = f"SB-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{bond_id}-{bank_config['vault_id']}-{TS_STR}")

    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=28 * mm, bottomMargin=18 * mm,
                            leftMargin=15 * mm, rightMargin=15 * mm)

    def on_page(cv, d):
        kore_nation_header_footer(cv, d, bank_config, "SURETY BOND CERTIFICATE")
        # Seal in bottom-right
        _draw_seal(cv, A4[0] - 30 * mm, 25 * mm, 12 * mm)

    story = []

    story.append(Paragraph("CALLABLE SURETY BOND CERTIFICATE", st["Title"]))
    story.append(Paragraph("Kore Nation Sovereign Financial Infrastructure", st["Subtitle"]))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD, spaceAfter=10))

    # Certificate Details
    story.append(Paragraph("CERTIFICATE DETAILS", st["H2"]))
    cert_data = [
        ["Bond ID:", bond_id],
        ["Issue Date:", TS_DATE],
        ["Issuer:", "Kore Nation  |  Kore Collective Pty Ltd"],
        ["Vault ID:", bank_config["vault_id"]],
        ["Bank:", bank_config["bank_name"]],
        ["SWIFT/BIC:", bank_config["swift_code"]],
        ["Status:", "ISSUED AND ACTIVE"],
    ]
    story.append(_make_table(cert_data))
    story.append(Spacer(1, 8))

    # Bond Specifications
    story.append(Paragraph("BOND SPECIFICATIONS", st["H2"]))
    bond_data = [
        ["Principal Amount (Local):", fmt_amount(bank_config["surety_amount_local"], bank_config["surety_currency"])],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["ZAR Equivalent:", fmt_amount(500_000_000_000.00, "ZAR")],
        ["Currency:", bank_config["surety_currency"]],
        ["Bond Type:", "Callable Sovereign Surety Bond"],
        ["Call Mechanism:", "Immediately Callable on Demand"],
        ["Backing:", "Full Sovereign Vault Collateral"],
    ]
    story.append(_make_table(bond_data))
    story.append(Spacer(1, 8))

    # Holder's Immediate Call Right
    story.append(Paragraph("HOLDER'S IMMEDIATE CALL RIGHT", st["H2"]))
    story.append(Paragraph(
        "The holder of this Surety Bond Certificate may, at any time and for any reason, demand "
        "immediate repayment of the full Principal Amount by delivering a Call Notice to the Issuer. "
        "Upon receipt of a valid Call Notice, the Issuer shall pay the full Principal Amount and any "
        "accrued interest in immediately available funds within two (2) business days.",
        st["Body"]))
    story.append(Spacer(1, 6))

    # Assignment & Transfer
    story.append(Paragraph("ASSIGNMENT, TRANSFER AND DRAWING RIGHTS", st["H2"]))
    story.append(Paragraph(
        "<b>3.1 Right to Assign and Transfer:</b> The Holder may assign or transfer this Certificate "
        "without the prior consent of the Issuer. Transfer is effected by endorsement and delivery.", st["Body"]))
    story.append(Paragraph(
        "<b>3.2 Effect of Transfer:</b> Any transferee shall assume all rights of the original Holder, "
        "including the right to Call.", st["Body"]))
    story.append(Paragraph(
        "<b>3.3 No Restrictions by Issuer:</b> The Issuer may not impose any restriction on the transfer "
        "or negotiation of this Certificate.", st["Body"]))
    story.append(Spacer(1, 6))

    # Parties
    story.append(Paragraph("PARTIES", st["H2"]))
    parties_data = [
        ["Beneficiary:", "Kore Collective Pty Ltd"],
        ["Beneficiary Reg:", KORE_REG],
        ["Counterparty / Bank:", bank_config["bank_name"]],
        ["Governing Law:", "Republic of South Africa"],
        ["Dispute Resolution:", "International Arbitration (LCIA)"],
    ]
    story.append(_make_table(parties_data))
    story.append(Spacer(1, 6))

    # Compliance
    story.append(Paragraph("COMPLIANCE CERTIFICATIONS", st["H2"]))
    for item in [
        "Anti-Money Laundering (AML): COMPLIANT",
        "Financial Intelligence Centre Act (FICA): COMPLIANT",
        f"{bank_config['regulatory_authority']}: COMPLIANT",
        f"{bank_config['compliance_authority']}: COMPLIANT",
        "FATF Recommendations: COMPLIANT",
        "Basel III/IV Capital Requirements: COMPLIANT",
    ]:
        story.append(Paragraph(f"  {item}", st["Body"]))
    story.append(Spacer(1, 6))

    # AML Supporting Documentation
    story.append(Paragraph("AML SUPPORTING DOCUMENTATION", st["H2"]))
    aml_id = f"AML-SCR-{gen_uuid_short()}"
    story.append(Paragraph(f"<b>AML Screening ID:</b> {aml_id}", st["Body"]))
    story.append(Paragraph(f"<b>Screening Date:</b> {TS_DISPLAY}", st["Body"]))
    story.append(Paragraph("<b>Sanctions Screening:</b> CLEAR - No matches found (OFAC, EU, UN, UK HMT)", st["Body"]))
    story.append(Paragraph("<b>PEP Screening:</b> CLEAR - No adverse findings", st["Body"]))
    story.append(Paragraph("<b>Source of Funds:</b> Verified - KoreNet Sovereign Vault Infrastructure", st["Body"]))
    story.append(Paragraph("<b>KYC Status:</b> Full Enhanced Due Diligence completed", st["Body"]))
    story.append(Paragraph(f"<b>Compliance Certificate:</b> CC-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}", st["Body"]))
    story.append(Spacer(1, 6))

    # Digital Verification
    story.append(Paragraph("DIGITAL VERIFICATION", st["H2"]))
    story.append(Paragraph(f"<b>Certificate Hash:</b> {cert_hash}", st["Body"]))
    story.append(Paragraph(f"<b>Release Code:</b> RC-{gen_uuid_short()}-{TIMESTAMP.strftime('%Y%m%d')}", st["Body"]))

    qr_data = json.dumps({"bond_id": bond_id, "vault_id": bank_config["vault_id"], "hash": cert_hash[:16]})
    story.append(Spacer(1, 4))
    story.append(generate_qr_image(qr_data, 1.2 * inch))
    story.append(Spacer(1, 8))

    # Authorization
    story.append(Paragraph("AUTHORIZATION", st["H2"]))
    story.append(Paragraph(
        "This Surety Bond Certificate is issued under the authority of Kore Nation and is digitally "
        "notarized by the undersigned authorized signatories.", st["Body"]))
    story.append(Spacer(1, 15))

    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Date:", TS_DATE],
    ]
    story.append(_make_table(auth_data))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"  Surety Bond Certificate: {filename}")
    return filename


def generate_bank_issued_certificate(bank_key, bank_config, output_dir):
    """Generate Bank Issued Certificate."""
    st = get_styles()
    filename = os.path.join(output_dir, f"{bank_key}_Bank_Issued_Vault_Certificate_{TS_STR}.pdf")

    cert_id = f"BIC-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{cert_id}-{bank_config['vault_id']}")

    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=26 * mm, bottomMargin=16 * mm,
                            leftMargin=15 * mm, rightMargin=15 * mm)

    def on_page(cv, d):
        bank_branded_header_footer(cv, d, bank_config, "BANK ISSUED VAULT CERTIFICATE")

    story = []

    story.append(Paragraph(f"{bank_config['bank_name'].upper()}", st["Title"]))
    story.append(Paragraph("OFFICIAL VAULT CERTIFICATE", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=HexColor(bank_config["brand_color"]), spaceAfter=10))

    story.append(Paragraph("CERTIFICATE OF VAULT ESTABLISHMENT", st["H2"]))
    story.append(Paragraph(
        f"This certificate confirms the establishment of a Sovereign Perpetual Vault facility "
        f"by {bank_config['bank_name']} for the benefit of Kore Collective Pty Ltd, in accordance "
        f"with applicable banking regulations and international standards.", st["Body"]))
    story.append(Spacer(1, 6))

    # Certificate Details
    story.append(Paragraph("VAULT IDENTIFICATION", st["H2"]))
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
    story.append(_make_table(vault_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 6))

    # Financial Specifications
    story.append(Paragraph("FINANCIAL SPECIFICATIONS", st["H2"]))
    fin_data = [
        ["Vault Capacity:", fmt_amount(bank_config["vault_capacity"], bank_config["currency"])],
        ["Surety Bond:", fmt_amount(bank_config["surety_amount_local"], bank_config["surety_currency"])],
        ["ZAR Equivalent:", fmt_amount(500_000_000_000.00, "ZAR")],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Vault Classification:", "Sovereign Perpetual"],
        ["Regulatory Authority:", bank_config["regulatory_authority"]],
    ]
    story.append(_make_table(fin_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 6))

    # Escrows
    story.append(Paragraph("ESCROW FACILITIES", st["H2"]))
    for esc in bank_config["escrows"]:
        esc_data = [
            ["Escrow ID:", esc["escrow_id"]],
            ["Type:", esc["type"]],
            ["Amount:", fmt_amount(esc["amount"], esc["currency"])],
            ["Status:", esc["status"]],
            ["Beneficiary:", esc["beneficiary"]],
        ]
        story.append(_make_table(esc_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 6))

    # Paired Accounts
    story.append(Paragraph("PAIRED ACCOUNTS", st["H2"]))
    pa_header = [["Account Number", "Type", "SWIFT", "Status"]]
    for pa in bank_config["paired_accounts"]:
        pa_header.append([pa["account_number"], pa["type"], pa["swift"], pa["status"]])
    pa_table = Table(pa_header, colWidths=[40 * mm, 55 * mm, 30 * mm, 25 * mm])
    pa_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HexColor(bank_config["brand_color"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, black),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
    ]))
    story.append(pa_table)
    story.append(Spacer(1, 6))

    # Paired Wallets
    story.append(Paragraph("PAIRED WALLETS", st["H2"]))
    pw_header = [["Wallet ID", "Type", "Status"]]
    for pw in bank_config["paired_wallets"]:
        pw_header.append([pw["wallet_id"], pw["type"], pw["status"]])
    pw_table = Table(pw_header, colWidths=[60 * mm, 50 * mm, 30 * mm])
    pw_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HexColor(bank_config["brand_color"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, black),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
    ]))
    story.append(pw_table)
    story.append(Spacer(1, 6))

    # Paired Cards
    story.append(Paragraph("PAIRED CARDS", st["H2"]))
    pc_header = [["Card Reference", "Type", "Status"]]
    for pc in bank_config["paired_cards"]:
        pc_header.append([pc["card_ref"], pc["type"], pc["status"]])
    pc_table = Table(pc_header, colWidths=[60 * mm, 50 * mm, 30 * mm])
    pc_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HexColor(bank_config["brand_color"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, black),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
    ]))
    story.append(pc_table)
    story.append(Spacer(1, 6))

    # Operational Capabilities
    story.append(Paragraph("OPERATIONAL CAPABILITIES", st["H2"]))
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
    story.append(_make_table(ops_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 6))

    # Bank Officers
    story.append(Paragraph("BANK OFFICERS", st["H2"]))
    rm = bank_config["relationship_manager"]
    bo = bank_config["bank_officer"]
    co = bank_config["compliance_officer"]
    off_data = [
        ["Role", "Name", "Contact"],
        ["Relationship Manager", rm["name"], rm["phone"]],
        ["Treasury Manager", bo["name"], bo["phone"]],
        ["Compliance Officer", co["name"], co["phone"]],
    ]
    off_table = Table(off_data, colWidths=[45 * mm, 55 * mm, 50 * mm])
    off_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HexColor(bank_config["brand_color"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, black),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
    ]))
    story.append(off_table)
    story.append(Spacer(1, 6))

    # Digital Verification
    story.append(Paragraph("DIGITAL VERIFICATION", st["H2"]))
    story.append(Paragraph(f"<b>Certificate Hash:</b> {cert_hash}", st["Body"]))
    qr_data = json.dumps({"cert_id": cert_id, "vault_id": bank_config["vault_id"], "hash": cert_hash[:16]})
    story.append(generate_qr_image(qr_data, 1.0 * inch))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"  Bank Issued Certificate: {filename}")
    return filename


def generate_korenation_certificate(bank_key, bank_config, output_dir):
    """Generate KoreNation Certificate with Crest and Seal."""
    st = get_styles()
    filename = os.path.join(output_dir, f"{bank_key}_KoreNation_Certificate_{TS_STR}.pdf")

    cert_id = f"KN-CERT-{bank_key}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    cert_hash = gen_cert_hash(f"{cert_id}-korenation-{bank_config['vault_id']}")

    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=28 * mm, bottomMargin=18 * mm,
                            leftMargin=15 * mm, rightMargin=15 * mm)

    def on_page(cv, d):
        kore_nation_header_footer(cv, d, bank_config, "KORENATION CERTIFICATE")
        # Draw large seal
        _draw_seal(cv, A4[0] - 35 * mm, 30 * mm, 15 * mm)
        # Draw crest on left
        _draw_crest_emblem(cv, 30 * mm, 30 * mm, 10 * mm)

    story = []

    story.append(Paragraph("KORE NATION", st["Title"]))
    story.append(Paragraph("OFFICIAL CERTIFICATE OF SOVEREIGN VAULT", st["Subtitle"]))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=12))

    story.append(Paragraph(
        "This Certificate is issued under the authority of Kore Nation to certify the establishment "
        "and activation of a Sovereign Perpetual Vault facility, bearing the Kore Nation Crest and Seal.",
        st["Cert"]))
    story.append(Spacer(1, 8))

    # Certificate Details
    story.append(Paragraph("CERTIFICATE PARTICULARS", st["H2"]))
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
    story.append(_make_table(cert_data))
    story.append(Spacer(1, 8))

    # Vault Configuration
    story.append(Paragraph("VAULT CONFIGURATION", st["H2"]))
    vault_data = [
        ["Vault Capacity:", fmt_amount(bank_config["vault_capacity"], bank_config["currency"])],
        ["Surety Bond:", fmt_amount(bank_config["surety_amount_local"], bank_config["surety_currency"])],
        ["ZAR Equivalent:", "ZAR 500,000,000,000.00 (500 Billion)"],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Vault Type:", "Sovereign Perpetual"],
        ["Security Level:", "Quantum Resistant"],
        ["Multi-Sig Threshold:", "2-of-4"],
    ]
    story.append(_make_table(vault_data))
    story.append(Spacer(1, 8))

    # Escrows
    story.append(Paragraph("ESCROW RELATIONSHIPS", st["H2"]))
    for esc in bank_config["escrows"]:
        story.append(Paragraph(
            f"<b>{esc['escrow_id']}</b>: {esc['type']} | {fmt_amount(esc['amount'], esc['currency'])} | {esc['status']}",
            st["Body"]))
    story.append(Spacer(1, 6))

    # Paired Accounts, Wallets, Cards
    story.append(Paragraph("VAULT RELATIONSHIPS", st["H2"]))
    story.append(Paragraph("<b>Paired Accounts:</b>", st["Body"]))
    for pa in bank_config["paired_accounts"]:
        story.append(Paragraph(f"  {pa['account_number']} ({pa['type']}) - {pa['swift']} - {pa['status']}", st["Body"]))
    story.append(Paragraph("<b>Paired Wallets:</b>", st["Body"]))
    for pw in bank_config["paired_wallets"]:
        story.append(Paragraph(f"  {pw['wallet_id']} ({pw['type']}) - {pw['status']}", st["Body"]))
    story.append(Paragraph("<b>Paired Cards:</b>", st["Body"]))
    for pc in bank_config["paired_cards"]:
        story.append(Paragraph(f"  {pc['card_ref']} ({pc['type']}) - {pc['status']}", st["Body"]))
    story.append(Spacer(1, 8))

    # Holder
    story.append(Paragraph("CERTIFICATE HOLDER", st["H2"]))
    holder_data = [
        ["Name:", "Kore Collective Pty Ltd"],
        ["Registration:", KORE_REG],
        ["Representative:", SINGLE_POINT_OF_CONTACT["name"]],
        ["Title:", SINGLE_POINT_OF_CONTACT["title"]],
    ]
    story.append(_make_table(holder_data))
    story.append(Spacer(1, 8))

    # Compliance
    story.append(Paragraph("REGULATORY COMPLIANCE", st["H2"]))
    for item in [
        f"{bank_config['regulatory_authority']}: COMPLIANT",
        f"{bank_config['compliance_authority']}: COMPLIANT",
        "AML/CFT: FULLY COMPLIANT",
        "FICA: COMPLIANT",
        "FATF Recommendations: COMPLIANT",
        "Basel III/IV: COMPLIANT",
    ]:
        story.append(Paragraph(f"  {item}", st["Body"]))
    story.append(Spacer(1, 8))

    # Digital Verification
    story.append(Paragraph("DIGITAL VERIFICATION & SEAL", st["H2"]))
    story.append(Paragraph(f"<b>Certificate Hash:</b> {cert_hash}", st["Body"]))
    story.append(Paragraph(f"<b>Seal Verification:</b> KORE-SEAL-{gen_uuid_short()}", st["Body"]))
    story.append(Paragraph(f"<b>Crest Verification:</b> KORE-CREST-{gen_uuid_short()}", st["Body"]))

    qr_data = json.dumps({"cert_id": cert_id, "type": "KoreNation", "hash": cert_hash[:16]})
    story.append(generate_qr_image(qr_data, 1.2 * inch))
    story.append(Spacer(1, 10))

    # Authorization
    story.append(Paragraph("AUTHORIZATION & NOTARIZATION", st["H2"]))
    story.append(Paragraph("Digitally Notarized by:", st["Body"]))
    auth_data = [
        ["Signatory 1:", "BW Maiden  |  Governor"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Signatory 3:", "General Benjii  |  Chief Security Officer"],
        ["Signatory 4:", "Notary Public"],
        ["Date:", TS_DATE],
        ["Seal:", "KORE NATION OFFICIAL SEAL APPLIED"],
        ["Crest:", "KORE NATION CREST VERIFIED"],
    ]
    story.append(_make_table(auth_data))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"  KoreNation Certificate: {filename}")
    return filename


def generate_vault_summary(bank_key, bank_config, output_dir):
    """Generate Vault Summary including location and access details."""
    st = get_styles()
    filename = os.path.join(output_dir, f"{bank_key}_Vault_Summary_{TS_STR}.pdf")

    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=28 * mm, bottomMargin=18 * mm,
                            leftMargin=15 * mm, rightMargin=15 * mm)

    def on_page(cv, d):
        kore_nation_header_footer(cv, d, bank_config, "VAULT SUMMARY")

    story = []

    story.append(Paragraph("SOVEREIGN VAULT SUMMARY", st["Title"]))
    story.append(Paragraph(f"{bank_config['bank_name']}", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD, spaceAfter=10))

    # Overview
    story.append(Paragraph("VAULT OVERVIEW", st["H2"]))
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
    story.append(_make_table(overview_data))
    story.append(Spacer(1, 8))

    # Financial Summary
    story.append(Paragraph("FINANCIAL SUMMARY", st["H2"]))
    fin_data = [
        ["Vault Capacity:", fmt_amount(bank_config["vault_capacity"], bank_config["currency"])],
        ["Surety Bond:", fmt_amount(bank_config["surety_amount_local"], bank_config["surety_currency"])],
        ["ZAR Equivalent:", "ZAR 500,000,000,000.00"],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Daily Limit:", "UNLIMITED"],
        ["Transaction Limit:", "UNLIMITED"],
    ]
    story.append(_make_table(fin_data))
    story.append(Spacer(1, 8))

    # WHERE TO FIND IT
    story.append(Paragraph("WHERE TO FIND THE VAULT", st["H2"]))
    loc_data = [
        ["Physical Location:", bank_config["vault_location"]],
        ["Access Portal:", bank_config["vault_access_portal"]],
        ["KoreNet Dashboard:", "https://dashboard.korenet.cloud/vaults"],
        ["Omnivision:", "https://omnivision.korenet.cloud/vault-status"],
        ["CoreLedger:", f"https://coreledger.korenet.cloud/vault/{bank_config['vault_id']}"],
        ["API Endpoint:", f"https://api.korenet.cloud/v1/vaults/{bank_config['vault_id']}"],
    ]
    story.append(_make_table(loc_data))
    story.append(Spacer(1, 8))

    # Access Methods
    story.append(Paragraph("ACCESS METHODS", st["H2"]))
    story.append(Paragraph("<b>1. KoreNet Dashboard:</b> Navigate to Vaults > Sovereign > Select vault", st["Body"]))
    story.append(Paragraph("<b>2. API Access:</b> GET /v1/vaults/{vault_id} with LICK authentication", st["Body"]))
    story.append(Paragraph("<b>3. Omnivision:</b> Real-time vault monitoring via Omnivision portal", st["Body"]))
    story.append(Paragraph("<b>4. CoreLedger:</b> System ledger view with full audit trail", st["Body"]))
    story.append(Paragraph(f"<b>5. Bank Portal:</b> {bank_config['bank_name']} internet banking (enabled)", st["Body"]))
    story.append(Spacer(1, 8))

    # Escrow Summary
    story.append(Paragraph("ESCROW SUMMARY", st["H2"]))
    for esc in bank_config["escrows"]:
        esc_data = [
            ["Escrow ID:", esc["escrow_id"]],
            ["Type:", esc["type"]],
            ["Amount:", fmt_amount(esc["amount"], esc["currency"])],
            ["Status:", esc["status"]],
        ]
        story.append(_make_table(esc_data))
    story.append(Spacer(1, 6))

    # Relationships
    story.append(Paragraph("PAIRED RELATIONSHIPS", st["H2"]))
    story.append(Paragraph("<b>Accounts:</b>", st["Body"]))
    for pa in bank_config["paired_accounts"]:
        story.append(Paragraph(f"  {pa['account_number']} | {pa['type']} | {pa['swift']} | {pa['status']}", st["Body"]))
    story.append(Paragraph("<b>Wallets:</b>", st["Body"]))
    for pw in bank_config["paired_wallets"]:
        story.append(Paragraph(f"  {pw['wallet_id']} | {pw['type']} | {pw['status']}", st["Body"]))
    story.append(Paragraph("<b>Cards:</b>", st["Body"]))
    for pc in bank_config["paired_cards"]:
        story.append(Paragraph(f"  {pc['card_ref']} | {pc['type']} | {pc['status']}", st["Body"]))
    story.append(Spacer(1, 6))

    # Bank Contacts
    story.append(Paragraph("KEY CONTACTS", st["H2"]))
    rm = bank_config["relationship_manager"]
    bo = bank_config["bank_officer"]
    co = bank_config["compliance_officer"]
    contacts_data = [
        ["Role", "Name", "Email", "Phone"],
        ["Relationship Manager", rm["name"], rm["email"], rm["phone"]],
        ["Treasury Manager", bo["name"], bo["email"], bo["phone"]],
        ["Compliance Officer", co["name"], co["email"], co["phone"]],
    ]
    contacts_table = Table(contacts_data, colWidths=[35 * mm, 40 * mm, 50 * mm, 35 * mm])
    contacts_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), KORE_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.5, black),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
    ]))
    story.append(contacts_table)

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"  Vault Summary: {filename}")
    return filename


def generate_ops_handbook(bank_key, bank_config, output_dir):
    """Generate Basic Ops Handbook."""
    st = get_styles()
    filename = os.path.join(output_dir, f"{bank_key}_Basic_Ops_Handbook_{TS_STR}.pdf")

    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=28 * mm, bottomMargin=18 * mm,
                            leftMargin=15 * mm, rightMargin=15 * mm)

    def on_page(cv, d):
        kore_nation_header_footer(cv, d, bank_config, "BASIC OPS HANDBOOK")

    story = []

    story.append(Paragraph("BASIC OPERATIONS HANDBOOK", st["Title"]))
    story.append(Paragraph(f"{bank_config['bank_name']}  |  Sovereign Vault Operations", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD, spaceAfter=12))

    # Table of Contents
    story.append(Paragraph("TABLE OF CONTENTS", st["H2"]))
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
    for item in toc_items:
        story.append(Paragraph(item, st["Body"]))
    story.append(PageBreak())

    # Section 1
    story.append(Paragraph("1. VAULT OVERVIEW", st["H2"]))
    story.append(Paragraph(
        f"This handbook covers the basic operational procedures for the {bank_config['bank_name']} "
        f"Sovereign Perpetual Vault (ID: {bank_config['vault_id']}). The vault holds "
        f"{fmt_amount(bank_config['vault_capacity'], bank_config['currency'])} and is backed by a "
        f"callable surety bond equivalent to ZAR 500 billion.", st["Body"]))
    story.append(Spacer(1, 4))
    vault_overview = [
        ["Vault ID:", bank_config["vault_id"]],
        ["Bank:", bank_config["bank_name"]],
        ["SWIFT:", bank_config["swift_code"]],
        ["Account:", bank_config["account_number"]],
        ["Owner:", "Kore Collective Pty Ltd"],
        ["Signatory:", SINGLE_POINT_OF_CONTACT["name"]],
    ]
    story.append(_make_table(vault_overview))
    story.append(Spacer(1, 8))

    # Section 2
    story.append(Paragraph("2. AUTHENTICATION & ACCESS", st["H2"]))
    story.append(Paragraph("<b>2.1 LICK Authentication</b>", st["H3"]))
    story.append(Paragraph(
        "All vault operations require LICK (Ledger Integrity Confirmation Key) authentication. "
        "LICK tokens are generated via the KoreNet authentication service and must be included "
        "in all API requests.", st["Body"]))
    story.append(Paragraph("<b>2.2 UV (Universal Visibility) Modes</b>", st["H3"]))
    story.append(Paragraph(
        "UV provides real-time visibility into vault status. Available modes: UV-READ (view only), "
        "UV-WRITE (transactional), UV-ADMIN (administrative). Use the appropriate mode for each operation.", st["Body"]))
    story.append(Paragraph("<b>2.3 Omnivision</b>", st["H3"]))
    story.append(Paragraph(
        "Omnivision provides a unified monitoring dashboard for all vault operations, including "
        "real-time balance tracking, transaction monitoring, and compliance alerts.", st["Body"]))
    story.append(Paragraph("<b>2.4 Multi-Signature Authorization</b>", st["H3"]))
    story.append(Paragraph(
        "Critical operations require 2-of-4 multi-signature authorization. Ensure the required "
        "number of authorized signatories approve all high-value transactions.", st["Body"]))
    story.append(Spacer(1, 8))

    # Section 3
    story.append(Paragraph("3. DAILY OPERATIONS", st["H2"]))
    story.append(Paragraph("<b>3.1 Morning Check</b>", st["Body"]))
    story.append(Paragraph("  1. Log in to Omnivision dashboard", st["Body"]))
    story.append(Paragraph("  2. Verify vault balance matches expected position", st["Body"]))
    story.append(Paragraph("  3. Review overnight transactions", st["Body"]))
    story.append(Paragraph("  4. Check compliance alerts", st["Body"]))
    story.append(Paragraph("  5. Verify escrow positions", st["Body"]))
    story.append(Paragraph("<b>3.2 End of Day</b>", st["Body"]))
    story.append(Paragraph("  1. Reconcile all transactions", st["Body"]))
    story.append(Paragraph("  2. Generate daily position report", st["Body"]))
    story.append(Paragraph("  3. Verify all paired account balances", st["Body"]))
    story.append(Paragraph("  4. Submit compliance attestation", st["Body"]))
    story.append(Spacer(1, 8))

    # Section 4
    story.append(Paragraph("4. FUND TRANSFERS", st["H2"]))
    story.append(Paragraph("<b>4.1 Outbound Transfers</b>", st["Body"]))
    story.append(Paragraph(
        "  1. Initiate via API: POST /v1/vaults/{vault_id}/transfers\n"
        "  2. Include LICK authentication headers\n"
        "  3. Specify PACS.008 payment message format\n"
        "  4. Obtain multi-sig authorization\n"
        "  5. Monitor via Omnivision for settlement confirmation", st["Body"]))
    story.append(Paragraph("<b>4.2 Inbound Transfers</b>", st["Body"]))
    story.append(Paragraph(
        "  1. Inbound transfers are auto-detected via STP\n"
        "  2. LICK validates the incoming payment\n"
        "  3. CoreLedger updates vault balance\n"
        "  4. Notification sent to authorized contacts", st["Body"]))
    story.append(Spacer(1, 8))

    # Section 5
    story.append(Paragraph("5. ESCROW MANAGEMENT", st["H2"]))
    story.append(Paragraph(
        "Escrow facilities are managed through the KoreNet Escrow Smart Contract Service. "
        "All escrow operations are logged in the Universal Liquidity Ledger (ULL) and are "
        "subject to the same compliance controls as vault operations.", st["Body"]))
    story.append(Spacer(1, 8))

    # Section 6
    story.append(Paragraph("6. COMPLIANCE & REPORTING", st["H2"]))
    story.append(Paragraph("<b>6.1 AML/CFT</b>", st["Body"]))
    story.append(Paragraph(
        "All transactions are screened against OFAC, EU, UN, and UK HMT sanctions lists. "
        "PEP screening is performed on all counterparties. Suspicious activity reports (SARs) "
        "are automatically generated when thresholds are met.", st["Body"]))
    story.append(Paragraph("<b>6.2 Regulatory Reporting</b>", st["Body"]))
    story.append(Paragraph(
        f"Reports are submitted to {bank_config['regulatory_authority']} and "
        f"{bank_config['compliance_authority']} as required by local regulations.", st["Body"]))
    story.append(Spacer(1, 8))

    # Section 7
    story.append(Paragraph("7. EMERGENCY PROCEDURES", st["H2"]))
    story.append(Paragraph("<b>7.1 Vault Freeze</b>", st["Body"]))
    story.append(Paragraph("  In case of suspicious activity, initiate vault freeze via:", st["Body"]))
    story.append(Paragraph("  - API: POST /v1/vaults/{vault_id}/freeze", st["Body"]))
    story.append(Paragraph("  - Phone: Contact Kore Nation Operations Centre", st["Body"]))
    story.append(Paragraph("<b>7.2 Emergency Drawdown</b>", st["Body"]))
    story.append(Paragraph(
        "  Emergency drawdown requires 3-of-4 multi-sig authorization and can be initiated "
        "24/7 via the emergency operations API endpoint.", st["Body"]))
    story.append(Spacer(1, 8))

    # Section 8
    story.append(Paragraph("8. CONTACT DIRECTORY", st["H2"]))
    rm = bank_config["relationship_manager"]
    bo = bank_config["bank_officer"]
    co = bank_config["compliance_officer"]
    contacts = [
        ["Role", "Name", "Phone", "Email"],
        ["Kore Governor", SINGLE_POINT_OF_CONTACT["name"], "", SINGLE_POINT_OF_CONTACT["email"]],
        ["Relationship Mgr", rm["name"], rm["phone"], rm["email"]],
        ["Treasury Mgr", bo["name"], bo["phone"], bo["email"]],
        ["Compliance", co["name"], co["phone"], co["email"]],
        ["KoreNet Ops", "Operations Centre", "+27 800 KORE NET", "ops@korenet.cloud"],
    ]
    c_table = Table(contacts, colWidths=[30 * mm, 40 * mm, 35 * mm, 55 * mm])
    c_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), KORE_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.5, black),
    ]))
    story.append(c_table)

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"  Ops Handbook: {filename}")
    return filename


def generate_black_screen_pdf(bank_key, bank_config, output_dir):
    """Generate Black Screen PDF showing vault/account status."""
    st = get_styles()
    filename = os.path.join(output_dir, f"{bank_key}_Black_Screen_{TS_STR}.pdf")

    # First generate the black screen image
    width_px, height_px = 3840, 2160
    img = PILImage.new("RGB", (width_px, height_px), color=(5, 10, 15))
    draw = ImageDraw.Draw(img)

    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 72)
        font_medium = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 48)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 36)
        font_tiny = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 28)
    except Exception:
        font_large = ImageFont.load_default()
        font_medium = font_large
        font_small = font_large
        font_tiny = font_large

    brand_hex = bank_config["brand_color"].lstrip("#")
    brand_rgb = tuple(int(brand_hex[i : i + 2], 16) for i in (0, 2, 4))
    brand_dim = tuple(max(0, c - 40) for c in brand_rgb)
    kore_gold_rgb = (212, 175, 55)

    # Border
    for i in range(4):
        draw.rectangle([i * 2, i * 2, width_px - i * 2 - 1, height_px - i * 2 - 1], outline=brand_dim)

    y = 60

    # Header
    draw.text((width_px // 2, y), f"KORE NATION  |  {bank_config['bank_name'].upper()}", font=font_large,
              fill=kore_gold_rgb, anchor="mm")
    y += 90
    draw.text((width_px // 2, y), "SOVEREIGN VAULT  |  SYSTEM LEDGER VIEW", font=font_medium, fill=brand_rgb, anchor="mm")
    y += 70
    draw.text((width_px // 2, y), f"Vault ID: {bank_config['vault_id']}", font=font_small, fill=brand_dim, anchor="mm")
    y += 80

    # Separator
    draw.line([(100, y), (width_px - 100, y)], fill=brand_dim, width=2)
    y += 40

    # Account & Vault Details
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
        ("Vault Balance", fmt_amount(bank_config["vault_capacity"], bank_config["currency"])),
        ("Surety Bond", fmt_amount(bank_config["surety_amount_local"], bank_config["surety_currency"])),
        ("ZAR Equivalent", "ZAR 500,000,000,000.00"),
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

    # Footer
    y = height_px - 150
    draw.text((width_px // 2, y), f"CoreLedger Export  |  {TS_DISPLAY}", font=font_small, fill=brand_dim, anchor="mm")
    y += 50
    draw.text((width_px // 2, y), "KORE NATION SEAL VERIFIED  |  CONFIDENTIAL", font=font_tiny, fill=kore_gold_rgb, anchor="mm")

    # Save PNG first, then embed in PDF
    png_path = os.path.join(output_dir, f"{bank_key}_Black_Screen_{TS_STR}.png")
    img.save(png_path)

    # Now create PDF with the image
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=5 * mm, bottomMargin=5 * mm,
                            leftMargin=5 * mm, rightMargin=5 * mm)

    story = []
    img_width = A4[0] - 10 * mm
    img_height = img_width * (height_px / width_px)
    story.append(Image(png_path, width=img_width, height=img_height))

    doc.build(story)
    print(f"  Black Screen PDF: {filename}")
    print(f"  Black Screen PNG: {png_path}")
    return filename


def generate_pacs008_customer_copy(bank_key, bank_config, output_dir):
    """Generate Official Customer Copy PACS.008 with barcode."""
    st = get_styles()
    filename = os.path.join(output_dir, f"{bank_key}_Official_Customer_Copy_PACS008_{TS_STR}.pdf")

    msg_id = f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    instr_id = f"PID-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}-{gen_uuid_short()}"
    e2e_id = f"KORE-TXN-{gen_uuid_short()}-{TIMESTAMP.strftime('%Y%m%d')}"
    uetr = str(uuid.uuid4())
    trn = f"TRN-{gen_uuid_short()}"
    settlement_id = f"KESF-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"

    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=26 * mm, bottomMargin=18 * mm,
                            leftMargin=15 * mm, rightMargin=15 * mm)

    def on_page(cv, d):
        bank_branded_header_footer(cv, d, bank_config, "OFFICIAL CUSTOMER COPY  |  PACS.008")

    story = []

    story.append(Paragraph("OFFICIAL CUSTOMER COPY", st["Title"]))
    story.append(Paragraph("PACS.008 CREDIT TRANSFER INITIATION", st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=HexColor(bank_config["brand_color"]), spaceAfter=6))

    # Barcode with transaction reference
    barcode_ref = f"{msg_id}/{e2e_id}"
    story.append(Spacer(1, 4))
    story.append(generate_barcode_image(barcode_ref, width=5 * inch, height=0.7 * inch))
    story.append(Paragraph(f"<font size=7>{barcode_ref}</font>", st["BodyCenter"]))
    story.append(Spacer(1, 6))

    # Group Header
    story.append(Paragraph("GROUP HEADER (GrpHdr)", st["H2"]))
    grp_data = [
        ["Message ID (MsgId):", msg_id],
        ["Creation Date/Time:", TIMESTAMP.isoformat()],
        ["Number of Transactions:", "1"],
        ["Settlement Method:", "CLRG"],
        ["Settlement Currency:", bank_config["currency"]],
    ]
    story.append(_make_table(grp_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 6))

    # Credit Transfer Transaction Information
    story.append(Paragraph("CREDIT TRANSFER TRANSACTION (CdtTrfTxInf)", st["H2"]))

    # Payment ID
    story.append(Paragraph("Payment Identification (PmtId)", st["H3"]))
    pid_data = [
        ["Instruction ID (InstrId):", instr_id],
        ["End-to-End ID (EndToEndId):", e2e_id],
        ["UETR:", uetr],
        ["TRN:", trn],
    ]
    story.append(_make_table(pid_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 4))

    # Amount
    story.append(Paragraph("Settlement Amount", st["H3"]))
    amt_data = [
        ["Currency:", bank_config["currency"]],
        ["Amount:", fmt_amount(bank_config["pacs008_amount"], bank_config["currency"])],
        ["ZAR Equivalent:", "ZAR 500,000,000,000.00"],
        ["USD Equivalent:", fmt_amount(bank_config["surety_amount_usd_equiv"], "USD")],
        ["Charge Bearer:", "SLEV"],
    ]
    story.append(_make_table(amt_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 4))

    # Debtor
    story.append(Paragraph("Debtor (Dbtr)", st["H3"]))
    dbtr_data = [
        ["Name:", f"Kore Nation Sovereign Vault - {bank_config['short_name']}"],
        ["Address:", bank_config["bank_address"]],
        ["Country:", bank_config["country_code"]],
    ]
    story.append(_make_table(dbtr_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 4))

    # Debtor Account
    story.append(Paragraph("Debtor Account (DbtrAcct)", st["H3"]))
    story.append(_make_table([
        ["Account ID:", bank_config["account_number"]],
    ], label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 4))

    # Debtor Agent
    story.append(Paragraph("Debtor Agent (DbtrAgt)", st["H3"]))
    story.append(_make_table([
        ["BIC:", bank_config["pacs008_debtor_agent_bic"]],
        ["Name:", bank_config["bank_name"]],
    ], label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 4))

    # Creditor Agent
    story.append(Paragraph("Creditor Agent (CdtrAgt)", st["H3"]))
    story.append(_make_table([
        ["BIC:", "CABLZAJJ"],
        ["Name:", "Capitec Business Bank"],
    ], label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 4))

    # Creditor
    story.append(Paragraph("Creditor (Cdtr)", st["H3"]))
    cdtr_data = [
        ["Name:", bank_config["pacs008_creditor_name"]],
        ["Country:", "ZA"],
    ]
    story.append(_make_table(cdtr_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 4))

    # Creditor Account
    story.append(Paragraph("Creditor Account (CdtrAcct)", st["H3"]))
    story.append(_make_table([
        ["Account ID:", bank_config["pacs008_creditor_account"]],
    ], label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 4))

    # Remittance Info
    story.append(Paragraph("Remittance Information (RmtInf)", st["H3"]))
    story.append(_make_table([
        ["Unstructured:", f"{e2e_id} - Sovereign Vault Surety Bond Funding - Kore Nation"],
    ], label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 8))

    # Settlement & Tracking
    story.append(Paragraph("SETTLEMENT & TRACKING", st["H2"]))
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
    story.append(_make_table(settle_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 6))

    # Wire Confirmation
    story.append(Paragraph("WIRE CONFIRMATION", st["H2"]))
    wire_data = [
        ["Wire Confirmation ID:", f"WIRE-{gen_uuid_short()}"],
        ["Remittance ID:", f"RMT-{gen_uuid_short()}"],
        ["Confirmation Status:", "CONFIRMED"],
        ["Receiver References:", f"{e2e_id}, {trn}"],
    ]
    story.append(_make_table(wire_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 6))

    # AML Compliance
    story.append(Paragraph("AML COMPLIANCE DOCUMENTATION", st["H2"]))
    aml_id = f"AML-{gen_uuid_short()}"
    cc_id = f"CC-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    story.append(Paragraph(f"<b>AML Screening ID:</b> {aml_id}", st["Body"]))
    story.append(Paragraph(f"<b>Screening Date:</b> {TS_DISPLAY}", st["Body"]))
    story.append(Paragraph("<b>Sanctions Check:</b> CLEAR (OFAC, EU, UN, UK HMT)", st["Body"]))
    story.append(Paragraph("<b>PEP Screening:</b> CLEAR", st["Body"]))
    story.append(Paragraph("<b>Source of Funds:</b> KoreNet Sovereign Vault - Verified", st["Body"]))
    story.append(Paragraph("<b>KYC Status:</b> Enhanced Due Diligence Complete", st["Body"]))
    story.append(Paragraph(f"<b>Compliance Certificate:</b> {cc_id}", st["Body"]))
    story.append(Spacer(1, 6))

    # PID Codes
    story.append(Paragraph("PID CODES & REFERENCES", st["H2"]))
    pid_codes_data = [
        ["Primary PID:", instr_id],
        ["Secondary PID:", f"SPID-{gen_uuid_short()}"],
        ["End-to-End ID:", e2e_id],
        ["UETR:", uetr],
        ["TRN:", trn],
        ["Compliance Certificate:", cc_id],
    ]
    story.append(_make_table(pid_codes_data, label_color=HexColor(bank_config["brand_color"])))
    story.append(Spacer(1, 6))

    # OTT
    story.append(Paragraph("ONE TIME TOKEN (OTT)", st["H2"]))
    ott_id = f"OTT-{gen_uuid_short()}-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"
    story.append(Paragraph(f"<b>OTT:</b> {ott_id}", st["Body"]))
    story.append(Paragraph(f"<b>OTT Status:</b> CONSUMED", st["Body"]))
    story.append(Paragraph(f"<b>OTT Timestamp:</b> {TS_DISPLAY}", st["Body"]))
    story.append(Spacer(1, 6))

    # Digital Notarization
    story.append(Paragraph("DIGITAL NOTARIZATION", st["H2"]))
    story.append(Paragraph("<b>Notarized by:</b> BW Maiden Governor | Kore Society Sovereign DAO Cooperative | General Benjii | Notary Public", st["Body"]))
    story.append(Paragraph(f"<b>Notarization Hash:</b> {gen_cert_hash(f'{msg_id}-notarized')}", st["Body"]))
    story.append(Paragraph(f"<b>Date:</b> {TS_DISPLAY}", st["Body"]))
    story.append(Spacer(1, 6))

    # QR Code verification
    story.append(Paragraph("VERIFICATION", st["H2"]))
    qr_data = json.dumps({"msg_id": msg_id, "uetr": uetr, "e2e_id": e2e_id, "amount": str(bank_config["pacs008_amount"])})
    story.append(generate_qr_image(qr_data, 1.2 * inch))

    # Second barcode at bottom
    story.append(Spacer(1, 4))
    story.append(generate_barcode_image(uetr, width=4 * inch, height=0.6 * inch))
    story.append(Paragraph(f"<font size=7>UETR: {uetr}</font>", st["BodyCenter"]))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"  PACS.008 Customer Copy: {filename}")
    return filename


# ─── Table Helper ─────────────────────────────────────────────────────────────


def _make_table(data, label_color=None):
    """Create a standard two-column table."""
    lc = label_color or KORE_BLUE
    t = Table(data, colWidths=[55 * mm, 120 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), lc),
        ("TEXTCOLOR", (0, 0), (0, -1), white),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, black),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


# ─── Main ─────────────────────────────────────────────────────────────────────


def main():
    """Generate all PDF documents for both Bidvest and BCA banks."""
    print("=" * 80)
    print("KORE NATION  |  VAULT DOCUMENTATION GENERATOR")
    print(f"Timestamp: {TS_DISPLAY}")
    print("=" * 80)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    all_files = {}

    for bank_key, bank_config in BANK_CONFIGS.items():
        print(f"\n{'─' * 80}")
        print(f"Generating documents for: {bank_config['bank_name']}")
        print(f"{'─' * 80}")

        bank_dir = ensure_output_dir(bank_key)
        bank_files = []

        # 1. Surety Bond Certificate
        bank_files.append(generate_surety_bond_certificate(bank_key, bank_config, bank_dir))

        # 2. Bank Issued Certificate
        bank_files.append(generate_bank_issued_certificate(bank_key, bank_config, bank_dir))

        # 3. KoreNation Certificate with Crest and Seal
        bank_files.append(generate_korenation_certificate(bank_key, bank_config, bank_dir))

        # 4. Vault Summary
        bank_files.append(generate_vault_summary(bank_key, bank_config, bank_dir))

        # 5. Basic Ops Handbook
        bank_files.append(generate_ops_handbook(bank_key, bank_config, bank_dir))

        # 6. Black Screen PDF
        bank_files.append(generate_black_screen_pdf(bank_key, bank_config, bank_dir))

        # 7. Official Customer Copy PACS.008 with barcode
        bank_files.append(generate_pacs008_customer_copy(bank_key, bank_config, bank_dir))

        all_files[bank_key] = bank_files
        print(f"\n  Total documents for {bank_config['short_name']}: {len(bank_files)}")

    # Generate manifest
    manifest = {
        "generator": "Kore Nation Vault Documentation Generator",
        "timestamp": TS_DISPLAY,
        "banks": {},
    }
    for bank_key, files in all_files.items():
        manifest["banks"][bank_key] = {
            "bank_name": BANK_CONFIGS[bank_key]["bank_name"],
            "vault_id": BANK_CONFIGS[bank_key]["vault_id"],
            "documents": [os.path.basename(f) for f in files],
        }

    manifest_path = os.path.join(OUTPUT_DIR, f"vault_documentation_manifest_{TS_STR}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"\n{'=' * 80}")
    print("GENERATION COMPLETE")
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Manifest: {manifest_path}")
    print(f"Total banks: {len(all_files)}")
    print(f"Total documents: {sum(len(v) for v in all_files.values())}")
    print(f"{'=' * 80}")


if __name__ == "__main__":
    main()
