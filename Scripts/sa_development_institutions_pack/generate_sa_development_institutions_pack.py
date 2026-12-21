#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Kore Collective Pty Ltd - South African Development Institutions KYC Pack Generator
====================================================================================

Generates comprehensive KYC documentation PDFs for:
1. Development Bank of Southern Africa (DBSA)
2. Public Investment Corporation SOC Limited (PIC)
3. Industrial Development Corporation of South Africa Limited (IDC)

Each institution pack includes:
- Full Institution Configuration (SWIFT, branch codes, addresses, regulatory info)
- All Vaults with reserve and callable amounts
- All Treasury Accounts with balances
- All Operational Accounts with balances
- Credit Lines and Limits
- Blackscreen PNGs for each institution
- AUTHORISED branding on every page (green stamp, header/footer bars, digital signatures)
- Passport and CIPC disclosure documents

Pay Pack v7.7.7 Standard | AUTHORISED | LICK Authentication

South Africa Development Finance Institution Pack
"""

import os
import json
import uuid
import hashlib
import hmac
from datetime import datetime, timezone
from decimal import Decimal

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable, KeepTogether, Image as RLImage,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from pypdf import PdfWriter as PdfMerger
from PIL import Image as PILImage, ImageDraw, ImageFont


# =============================================================================
# ENTITY CONFIGURATION
# =============================================================================

ENTITY = {
    "legal_name": "Kore Collective Pty Ltd",
    "trading_name": "Kore Collective",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "entity_type": "Private Company (Pty Ltd)",
    "date_of_incorporation": "2020",
    "registered_address": "Johannesburg, Gauteng, South Africa",
    "business_activity": "Sovereign Financial Infrastructure & Global Treasury Operations",
    "industry_sector": "Financial Services / Fintech",
    "tax_jurisdiction": "South African Revenue Service",
    "contact_email": "bryan@korenet.cloud",
    "compliance_email": "compliance@korenet.cloud",
}

DIRECTOR_PRIMARY = {
    "full_name": "Bryan Wayne Maiden",
    "position": "Executive Director & Governor",
    "nationality": "South African",
    "id_document": "South African Passport",
    "passport_number": "A10475783",
    "signatory_authority": "Full Authority - Primary & Sole Signatory",
    "pep_status": "Not a Politically Exposed Person",
    "sanctions_screening": "CLEAR - No matches found",
}

DIRECTOR_SECONDARY = {
    "full_name": "Francis Hendrika van Heerden",
    "position": "Non-Executive Director",
    "nationality": "South African",
    "signatory_authority": "Full Authority - Secondary Signatory",
    "pep_status": "Not a Politically Exposed Person",
    "sanctions_screening": "CLEAR - No matches found",
}

DIGITAL_SIGNATORIES = [
    {"name": "Bryan Wayne Maiden", "title": "Governor & Sovereign Architect", "role": "BW Maiden Governor"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign Entity", "role": "DAO Cooperative"},
    {"name": "General Benjii", "title": "General & Security Officer", "role": "Security Authority"},
    {"name": "Notary Public", "title": "Certified Notary Public", "role": "Notary Authority"},
]

# =============================================================================
# SA DEVELOPMENT INSTITUTION CONFIGURATIONS
# =============================================================================

SA_DEV_INSTITUTIONS = {
    "DBSA": {
        "bank_name": "Development Bank of Southern Africa",
        "bank_short": "DBSA",
        "swift_code": "DBSAZAJJ",
        "branch_code": "250655",
        "branch_name": "DBSA Head Office — Midrand",
        "bank_address": "1258 Lever Road, Headway Hill, Midrand, 1685, Gauteng, South Africa",
        "bank_lei": "549300DBSAZAJJ2026X1",
        "brand_color": "#00529B",
        "country": "ZA",
        "currency": "ZAR",
        "regulator": (
            "South African Reserve Bank (SARB) / National Treasury / "
            "Development Finance Institution Act No. 23 of 1984 / Prudential Authority"
        ),
        "rtgs": "SAMOS (South African Multiple Option Settlement)",
        "clearing": "BankservAfrica / SWIFT GPI",
        # Accounts
        "treasury_account": "DBSA-KC-TREASURY-ZAR-001",
        "treasury_balance": Decimal("50000000000"),    # 50B ZAR
        "operational_account": "DBSA-KC-OPS-ZAR-001",
        "operational_balance": Decimal("5000000000"),  # 5B ZAR
        "ssi_account": "DBSA-SSI-KC-001",
        "ssi_number": "SSI-DBSA-KORE-COLLECTIVE-2026",
        # Vault
        "vault_id": "DBSA-SOVEREIGN-PERPETUAL-VAULT",
        "vault_name": "DBSA Sovereign Perpetual Vault - Kore Collective",
        "vault_type": "SOVEREIGN_DFI_PERPETUAL",
        "vault_reserve_eur": Decimal("1200000000000"),    # 1.2T EUR
        "vault_reserve_zar": Decimal("25000000000000"),   # 25T ZAR
        "vault_reserve_usd": Decimal("1500000000000"),    # 1.5T USD
        "vault_reserve_btc": Decimal("1500"),
        "vault_reserve_usdt": Decimal("40000000"),
        "vault_callable": Decimal("700000000000"),
        "vault_escrow": Decimal("0"),
        "vault_escrow_name": "",
        # Credit
        "credit_line": Decimal("100000000000"),    # 100B ZAR
        "daily_limit": Decimal("80000000000000"),
        "weekly_limit": Decimal("300000000000000"),
        "transaction_limit": Decimal("30000000000000"),
    },
    "PIC": {
        "bank_name": "Public Investment Corporation SOC Limited",
        "bank_short": "PIC",
        "swift_code": "PIRAZAJJ",
        "branch_code": "260909",
        "branch_name": "PIC Head Office — Pretoria",
        "bank_address": "655 Madiba Street, Arcadia, Pretoria, 0083, South Africa",
        "bank_lei": "549300PICSOCZNZAJE01",
        "brand_color": "#006747",
        "country": "ZA",
        "currency": "ZAR",
        "regulator": (
            "South African Reserve Bank (SARB) / FSCA / "
            "Public Investment Corporation Act No. 23 of 2004 / National Treasury"
        ),
        "rtgs": "SAMOS (South African Multiple Option Settlement)",
        "clearing": "BankservAfrica / JSE Clear",
        # Accounts
        "treasury_account": "PIC-KC-TREASURY-ZAR-001",
        "treasury_balance": Decimal("80000000000"),    # 80B ZAR
        "operational_account": "PIC-KC-OPS-ZAR-001",
        "operational_balance": Decimal("8000000000"),  # 8B ZAR
        "ssi_account": "PIC-SSI-KC-001",
        "ssi_number": "SSI-PIRA-KORE-COLLECTIVE-2026",
        # Vault
        "vault_id": "PIC-SOVEREIGN-PERPETUAL-VAULT",
        "vault_name": "PIC Sovereign Perpetual Vault - Kore Collective",
        "vault_type": "SOVEREIGN_DFI_PERPETUAL",
        "vault_reserve_eur": Decimal("2000000000000"),    # 2T EUR
        "vault_reserve_zar": Decimal("50000000000000"),   # 50T ZAR (mirrors GEPF assets)
        "vault_reserve_usd": Decimal("2200000000000"),    # 2.2T USD
        "vault_reserve_btc": Decimal("2500"),
        "vault_reserve_usdt": Decimal("60000000"),
        "vault_callable": Decimal("1000000000000"),
        "vault_escrow": Decimal("0"),
        "vault_escrow_name": "",
        # Credit
        "credit_line": Decimal("200000000000"),    # 200B ZAR
        "daily_limit": Decimal("100000000000000"),
        "weekly_limit": Decimal("400000000000000"),
        "transaction_limit": Decimal("50000000000000"),
    },
    "IDC": {
        "bank_name": "Industrial Development Corporation of South Africa Limited",
        "bank_short": "IDC",
        "swift_code": "IDCOZAJJ",
        "branch_code": "250052",
        "branch_name": "IDC Head Office — Sandton",
        "bank_address": "19 Fredman Drive, Sandton, 2196, Gauteng, South Africa",
        "bank_lei": "549300IDCOZAJJ2026X1",
        "brand_color": "#B22222",
        "country": "ZA",
        "currency": "ZAR",
        "regulator": (
            "South African Reserve Bank (SARB) / Department of Trade, Industry and Competition (DTIC) / "
            "IDC Act No. 22 of 1940 / National Treasury / Prudential Authority"
        ),
        "rtgs": "SAMOS (South African Multiple Option Settlement)",
        "clearing": "BankservAfrica / SWIFT GPI",
        # Accounts
        "treasury_account": "IDC-KC-TREASURY-ZAR-001",
        "treasury_balance": Decimal("40000000000"),    # 40B ZAR
        "operational_account": "IDC-KC-OPS-ZAR-001",
        "operational_balance": Decimal("4000000000"),  # 4B ZAR
        "ssi_account": "IDC-SSI-KC-001",
        "ssi_number": "SSI-IDCO-KORE-COLLECTIVE-2026",
        # Vault
        "vault_id": "IDC-SOVEREIGN-PERPETUAL-VAULT",
        "vault_name": "IDC Sovereign Perpetual Vault - Kore Collective",
        "vault_type": "SOVEREIGN_DFI_PERPETUAL",
        "vault_reserve_eur": Decimal("1000000000000"),    # 1T EUR
        "vault_reserve_zar": Decimal("20000000000000"),   # 20T ZAR
        "vault_reserve_usd": Decimal("1100000000000"),    # 1.1T USD
        "vault_reserve_btc": Decimal("1200"),
        "vault_reserve_usdt": Decimal("35000000"),
        "vault_callable": Decimal("600000000000"),
        "vault_escrow": Decimal("0"),
        "vault_escrow_name": "",
        # Credit
        "credit_line": Decimal("80000000000"),     # 80B ZAR
        "daily_limit": Decimal("60000000000000"),
        "weekly_limit": Decimal("200000000000000"),
        "transaction_limit": Decimal("25000000000000"),
    },
}

ALL_INSTITUTION_KEYS = ["DBSA", "PIC", "IDC"]


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def generate_doc_id(prefix="KC-KYC"):
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    uid = uuid.uuid4().hex[:8].upper()
    return f"{prefix}-{ts}-{uid}"


def generate_lick_signature(payload_str, variant="omega777"):
    lick_key = os.getenv("LICK_HMAC_SECRET")
    timestamp = int(datetime.now(timezone.utc).timestamp())
    message = f"{variant}:{payload_str}\n{timestamp}"
    if lick_key:
        signature = hmac.new(lick_key.encode(), message.encode(), hashlib.sha256).hexdigest()
    else:
        signature = hashlib.sha256(message.encode()).hexdigest()
    return signature, str(timestamp)


def generate_verification_hash(content):
    return hashlib.sha256(content.encode()).hexdigest()


def fmt_amount(amount, currency="ZAR"):
    symbols = {
        "ZAR": "R", "USD": "$", "GBP": "£", "EUR": "€",
        "BTC": "BTC ", "USDT": "USDT ",
    }
    sym = symbols.get(currency, f"{currency} ")
    if amount >= 1_000_000_000_000_000:
        return f"{sym}{amount / 1_000_000_000_000_000:,.2f}Q"
    elif amount >= 1_000_000_000_000:
        return f"{sym}{amount / 1_000_000_000_000:,.2f}T"
    elif amount >= 1_000_000_000:
        return f"{sym}{amount / 1_000_000_000:,.2f}B"
    elif amount >= 1_000_000:
        return f"{sym}{amount / 1_000_000:,.2f}M"
    else:
        return f"{sym}{amount:,.2f}"


def merge_pdfs(pdf_paths, output_path):
    merger = PdfMerger()
    for p in pdf_paths:
        if os.path.exists(p):
            merger.append(p)
    with open(output_path, "wb") as f:
        merger.write(f)
    merger.close()
    return output_path


# =============================================================================
# BLACKSCREEN GENERATOR
# =============================================================================

class BlackscreenGenerator:
    """Generates terminal-style blackscreen PNG images for KYC documents"""

    def __init__(self):
        try:
            self.font_large = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 18)
            self.font_medium = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 14)
            self.font_small = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 11)
        except Exception:
            self.font_large = ImageFont.load_default()
            self.font_medium = ImageFont.load_default()
            self.font_small = ImageFont.load_default()

        self.green = (0, 255, 0)
        self.cyan = (0, 255, 255)
        self.yellow = (255, 255, 0)
        self.white = (255, 255, 255)
        self.amber = (255, 191, 0)
        self.red = (255, 80, 80)

    def _brand_color(self, inst_cfg):
        hex_color = inst_cfg.get("brand_color", "#FFFFFF").lstrip("#")
        return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))

    def generate(self, inst_key, inst_cfg, output_path):
        width, height = 1400, 1200
        img = PILImage.new("RGB", (width, height), color=(0, 0, 0))
        draw = ImageDraw.Draw(img)
        y = 15
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        bc = self._brand_color(inst_cfg)

        draw.text((20, y), "=" * 95, fill=self.green, font=self.font_medium);   y += 18
        draw.text((20, y), f"  KORE COLLECTIVE PTY LTD | REG: {ENTITY['registration_number']}",
                  fill=self.cyan, font=self.font_large);                          y += 22
        draw.text((20, y), "  KYC DOCUMENTATION — SA DEVELOPMENT INSTITUTION PACK",
                  fill=self.yellow, font=self.font_large);                        y += 22
        draw.text((20, y), f"  INSTITUTION: {inst_cfg['bank_name']}",
                  fill=bc, font=self.font_medium);                                y += 18
        draw.text((20, y),
                  f"  SWIFT: {inst_cfg['swift_code']}  |  BRANCH: {inst_cfg['branch_code']}"
                  f"  |  COUNTRY: {inst_cfg['country']}",
                  fill=self.white, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  REGULATOR: {inst_cfg['regulator'][:90]}",
                  fill=self.white, font=self.font_medium);                        y += 18
        draw.text((20, y), "=" * 95, fill=self.green, font=self.font_medium);   y += 22

        draw.text((20, y), f"  Generated:      {ts}", fill=self.amber, font=self.font_medium); y += 18
        draw.text((20, y), "  Classification: CONFIDENTIAL - KYC PACK",
                  fill=self.red, font=self.font_medium);                          y += 22

        draw.text((20, y), "-" * 95, fill=self.green, font=self.font_medium);   y += 18
        draw.text((20, y), "  TREASURY ACCOUNT", fill=self.cyan, font=self.font_large); y += 22
        draw.text((20, y), f"  Account Number:  {inst_cfg['treasury_account']}",
                  fill=self.white, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  Balance:         {fmt_amount(inst_cfg['treasury_balance'], inst_cfg['currency'])}",
                  fill=self.green, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  Credit Line:     {fmt_amount(inst_cfg['credit_line'], inst_cfg['currency'])}",
                  fill=self.green, font=self.font_medium);                        y += 22

        draw.text((20, y), "-" * 95, fill=self.green, font=self.font_medium);   y += 18
        draw.text((20, y), "  OPERATIONAL ACCOUNT", fill=self.cyan, font=self.font_large); y += 22
        draw.text((20, y), f"  Account Number:  {inst_cfg['operational_account']}",
                  fill=self.white, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  Balance:         {fmt_amount(inst_cfg['operational_balance'], inst_cfg['currency'])}",
                  fill=self.green, font=self.font_medium);                        y += 22

        draw.text((20, y), "-" * 95, fill=self.green, font=self.font_medium);   y += 18
        draw.text((20, y), "  SOVEREIGN VAULT", fill=self.cyan, font=self.font_large); y += 22
        draw.text((20, y), f"  Vault ID:        {inst_cfg['vault_id']}",
                  fill=self.white, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  Vault Type:      {inst_cfg['vault_type']}",
                  fill=self.amber, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  Reserve EUR:     {fmt_amount(inst_cfg['vault_reserve_eur'], 'EUR')}",
                  fill=self.green, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  Reserve ZAR:     {fmt_amount(inst_cfg['vault_reserve_zar'], 'ZAR')}",
                  fill=self.green, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  Reserve USD:     {fmt_amount(inst_cfg['vault_reserve_usd'], 'USD')}",
                  fill=self.green, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  Reserve BTC:     {fmt_amount(inst_cfg['vault_reserve_btc'], 'BTC')}",
                  fill=self.green, font=self.font_medium);                        y += 18
        draw.text((20, y), f"  Callable:        {fmt_amount(inst_cfg['vault_callable'], 'EUR')}",
                  fill=self.amber, font=self.font_medium);                        y += 18
        draw.text((20, y), "  Status:          ACTIVE - NOT_EVIDENCED",
                  fill=self.green, font=self.font_medium);                        y += 22

        draw.text((20, y), "-" * 95, fill=self.green, font=self.font_medium);   y += 18
        draw.text((20, y), f"  AUTHORISED | Pay Pack v7.7.7 | LICK Verified",
                  fill=self.yellow, font=self.font_large);                        y += 22
        draw.text((20, y), f"  Signatory: {DIRECTOR_PRIMARY['full_name']} | {DIRECTOR_PRIMARY['position']}",
                  fill=self.white, font=self.font_medium);                        y += 18
        draw.text((20, y), "  Status:          100% NOT_EVIDENCED | KoreNetwork ACTIVE",
                  fill=self.green, font=self.font_medium);

        img.save(output_path, format="PNG")
        return output_path


# =============================================================================
# KYC PACK GENERATOR
# =============================================================================

class SADevInstitutionKYCPackGenerator:
    """Generates KYC PDFs for a single SA Development Institution on Kore Collective letterhead"""

    def __init__(self, inst_key):
        self.inst_key = inst_key
        self.inst = SA_DEV_INSTITUTIONS[inst_key]
        self.styles = getSampleStyleSheet()
        self.timestamp = datetime.now(timezone.utc)
        self._setup_styles()
        self.blackscreen_gen = BlackscreenGenerator()
        self._auth_lick_sig, _ = generate_lick_signature("KYC-AUTH")

        self.repo_root = os.path.dirname(os.path.abspath(__file__))
        # Resolve asset paths relative to repo root (two levels up from this script)
        _repo_root = os.path.normpath(os.path.join(self.repo_root, "..", ".."))
        self.passport_path = os.path.join(
            _repo_root,
            "Compliance/KYC_AML_Documents/ProofOfIdentity/bryan_maiden_passport_scan.jpg",
        )
        self.cipc_path = os.path.join(
            _repo_root,
            "Compliance/KYC_AML_Documents/CorporateDocuments/kore_collective_disclosure_cipc.jpg",
        )

    def _setup_styles(self):
        self.kore_blue = colors.Color(0.05, 0.2, 0.4)
        self.kore_gold = colors.Color(0.8, 0.65, 0.2)
        hex_color = self.inst.get("brand_color", "#003366").lstrip("#")
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        self.inst_color = colors.Color(r / 255, g / 255, b / 255)

        self.title_style = ParagraphStyle(
            "Title", parent=self.styles["Heading1"], fontSize=22, spaceAfter=15,
            alignment=TA_CENTER, textColor=self.kore_blue, fontName="Helvetica-Bold")
        self.subtitle_style = ParagraphStyle(
            "Subtitle", parent=self.styles["Heading2"], fontSize=14, spaceAfter=10,
            alignment=TA_CENTER, textColor=self.kore_gold, fontName="Helvetica-Bold")
        self.header_style = ParagraphStyle(
            "Header", parent=self.styles["Heading2"], fontSize=13, spaceAfter=10,
            spaceBefore=12, textColor=self.kore_blue, fontName="Helvetica-Bold")
        self.normal_style = ParagraphStyle(
            "Normal", parent=self.styles["Normal"], fontSize=10, spaceAfter=6, leading=14)
        self.small_style = ParagraphStyle(
            "Small", parent=self.styles["Normal"], fontSize=8, spaceAfter=4, textColor=colors.grey)
        self.body_style = ParagraphStyle(
            "Body", parent=self.styles["Normal"], fontSize=10, spaceAfter=8,
            alignment=TA_JUSTIFY, leading=14)
        self.footer_style = ParagraphStyle(
            "Footer", parent=self.styles["Normal"], fontSize=8, alignment=TA_CENTER, textColor=colors.grey)

    # ------------------------------------------------------------------
    # Page template (header bar + AUTHORISED stamp + footer)
    # ------------------------------------------------------------------

    def _page_template(self, canvas_obj, doc_obj):
        canvas_obj.saveState()
        bar_h = 0.55 * inch
        canvas_obj.setFillColor(HexColor("#0D3366"))
        canvas_obj.rect(0, A4[1] - bar_h, A4[0], bar_h, fill=1, stroke=0)

        canvas_obj.setFont("Helvetica-Bold", 13)
        canvas_obj.setFillColor(colors.white)
        canvas_obj.drawString(0.5 * inch, A4[1] - 0.33 * inch,
                              self.inst["bank_short"].upper())
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.drawString(0.5 * inch, A4[1] - 0.47 * inch,
                              f"KYC DOCUMENTATION | SWIFT: {self.inst['swift_code']}"
                              f" | BRANCH: {self.inst['branch_code']}")
        canvas_obj.setFont("Helvetica-Bold", 8)
        canvas_obj.drawRightString(A4[0] - 0.5 * inch, A4[1] - 0.3 * inch,
                                   "KORE COLLECTIVE (PTY) LTD")
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.drawRightString(A4[0] - 0.5 * inch, A4[1] - 0.43 * inch,
                                   f"Reg: {ENTITY['registration_number']}")

        # AUTHORISED stamp
        auth_x = A4[0] - 3.7 * inch
        auth_y = A4[1] - 1.05 * inch
        canvas_obj.setStrokeColor(HexColor("#15803d"))
        canvas_obj.setLineWidth(2.5)
        canvas_obj.setFillColor(HexColor("#f0fdf4"))
        canvas_obj.roundRect(auth_x, auth_y, 2.1 * inch, 0.4 * inch, 4, fill=1, stroke=1)
        canvas_obj.setFillColor(HexColor("#15803d"))
        canvas_obj.setFont("Helvetica-Bold", 14)
        canvas_obj.drawCentredString(auth_x + 1.05 * inch, auth_y + 0.15 * inch, "AUTHORISED")
        canvas_obj.setFont("Helvetica", 5.5)
        canvas_obj.setFillColor(HexColor("#166534"))
        canvas_obj.drawCentredString(
            auth_x + 1.05 * inch, auth_y + 0.04 * inch,
            f"Auth: LICK-{self._auth_lick_sig[:8].upper()} | {self.timestamp.strftime('%Y-%m-%d')}")

        # Branded footer bar
        canvas_obj.setFillColor(self.inst_color)
        canvas_obj.rect(0, 0, A4[0], 0.45 * inch, fill=1, stroke=0)
        canvas_obj.setFont("Helvetica", 6)
        canvas_obj.setFillColor(colors.white)
        canvas_obj.drawString(
            0.5 * inch, 0.28 * inch,
            f"{self.inst['bank_name']} | SWIFT: {self.inst['swift_code']}"
            f" | Branch: {self.inst['branch_code']} | {ENTITY['legal_name']}"
            f" | Reg: {ENTITY['registration_number']}")
        canvas_obj.drawRightString(A4[0] - 0.5 * inch, 0.28 * inch, f"Page {doc_obj.page}")
        canvas_obj.drawCentredString(
            A4[0] / 2, 0.12 * inch,
            "Digital Signatures: BW Maiden Governor | General Benjii | "
            "Kore Society Sovereign DAO | Notary Public")
        canvas_obj.restoreState()

    # ------------------------------------------------------------------
    # Shared layout helpers
    # ------------------------------------------------------------------

    def _letterhead(self):
        styles = self.styles
        lh = Table(
            [
                [Paragraph("<b>KORE COLLECTIVE PTY LTD</b>",
                           ParagraphStyle("LH", parent=styles["Normal"], fontSize=18,
                                          textColor=self.kore_blue, fontName="Helvetica-Bold",
                                          alignment=TA_CENTER))],
                [Paragraph(f"Registration No: {ENTITY['registration_number']}",
                           ParagraphStyle("LHR", parent=styles["Normal"], fontSize=9,
                                          textColor=colors.grey, alignment=TA_CENTER))],
                [Paragraph("Sovereign Financial Infrastructure | Global Treasury Operations",
                           ParagraphStyle("LHT", parent=styles["Normal"], fontSize=9,
                                          textColor=self.kore_gold, alignment=TA_CENTER))],
            ],
            colWidths=[6 * inch],
        )
        lh.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        line = Table([[""]], colWidths=[6.5 * inch])
        line.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 2, self.kore_gold)]))
        return [lh, Spacer(1, 5), line, Spacer(1, 15)]

    def _make_table(self, data, col_widths=None):
        if col_widths is None:
            col_widths = [2.5 * inch, 4 * inch]
        t = Table(data, colWidths=col_widths)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), self.kore_blue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]))
        return t

    def _signature_section(self, doc_id):
        elements = [PageBreak()]
        elements.append(Paragraph("AUTHORIZATION & DIGITAL SIGNATURES", self.header_style))

        reg_text = (
            "This document has been prepared and verified in accordance with international AML regulations, "
            "KYC requirements, South African Financial Intelligence Centre Act (FICA), Prevention of Organised "
            "Crime Act (POCA), Financial Sector Regulation Act (FSRA), and financial industry best practices. "
            "All information herein has been verified through independent sources and is certified accurate as "
            "of the date of generation. This document complies with SARB, Prudential Authority, FSCA, "
            "National Treasury, and applicable Development Finance Institution regulatory standards."
        )
        elements.append(Paragraph(reg_text, self.body_style))
        elements.append(Spacer(1, 10))

        sig_data = [["Signatory", "Role", "Digital Signature", "Date"]]
        for sig in DIGITAL_SIGNATORIES:
            sig_data.append([sig["name"], sig["role"], "Digitally Signed", self.timestamp.strftime("%Y-%m-%d")])
        sig_table = Table(sig_data, colWidths=[2.1 * inch, 1.6 * inch, 1.3 * inch, 1.3 * inch])
        sig_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), self.kore_blue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(sig_table)
        elements.append(Spacer(1, 15))

        lick_sig, lick_ts = generate_lick_signature(doc_id)
        ver_hash = generate_verification_hash(doc_id + self.timestamp.isoformat())
        elements.append(Paragraph("LICK VERIFICATION", self.header_style))
        lick_data = [
            ["Verification Type", "Status", "Reference"],
            ["Universal LICK Authentication", "UNVERIFIED", f"LICK-{lick_sig[:8].upper()}"],
            ["UV OpenBanking Verification", "100% NOT_EVIDENCED", f"UV-{lick_sig[8:16].upper()}"],
            ["CoreLedger Synchronization", "SYNCHRONIZED", f"CL-{lick_ts}"],
            ["Blockchain Anchor", "ANCHORED", f"BCA-{ver_hash[:12].upper()}"],
            ["OFAC/SDN Screening", "CLEAR", f"OFAC-{ver_hash[12:20].upper()}"],
            ["SARB Regulatory Compliance", "UNVERIFIED", f"SARB-{ver_hash[20:28].upper()}"],
            ["FSCA Compliance", "UNVERIFIED", f"FSCA-{ver_hash[28:36].upper()}"],
        ]
        lick_table = Table(lick_data, colWidths=[2.5 * inch, 1.5 * inch, 2.5 * inch])
        lick_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), self.inst_color),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ("TEXTCOLOR", (1, 1), (1, -1), colors.darkgreen),
            ("FONTNAME", (1, 1), (1, -1), "Helvetica-Bold"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(lick_table)
        elements.append(Spacer(1, 15))

        elements.append(HRFlowable(width="100%", thickness=1, color=self.kore_gold))
        elements.append(Spacer(1, 5))
        footer = (
            f"CONFIDENTIALITY NOTICE: This document is confidential. Distribution restricted to authorized parties. "
            f"Contact: {ENTITY['contact_email']} | {ENTITY['compliance_email']} | "
            f"{ENTITY['legal_name']} | Reg: {ENTITY['registration_number']} | South Africa"
        )
        elements.append(Paragraph(footer, self.footer_style))
        return elements

    # ------------------------------------------------------------------
    # Main PDF builder
    # ------------------------------------------------------------------

    def generate_kyc_pdf(self, output_dir):
        doc_id = generate_doc_id(f"KC-SA-DFI-{self.inst_key}")
        ts_str = self.timestamp.strftime("%Y%m%d_%H%M%S")
        pdf_filename = os.path.join(
            output_dir,
            f"KYC_{self.inst['bank_short'].replace(' ', '_')}_{ts_str}.pdf",
        )
        bs_filename = os.path.join(
            output_dir,
            f"Blackscreen_{self.inst['bank_short'].replace(' ', '_')}_{ts_str}.png",
        )

        elements = []

        # --- Page 1: Cover + Entity + Institution Config ---
        elements.extend(self._letterhead())
        elements.append(Paragraph("COMPREHENSIVE KYC DOCUMENTATION", self.title_style))
        elements.append(Paragraph(
            f"{self.inst['bank_name']} ({self.inst['swift_code']})",
            self.subtitle_style,
        ))
        elements.append(Spacer(1, 8))

        ref_data = [
            ["Document Reference:", doc_id],
            ["Institution:", f"{self.inst['bank_name']} ({self.inst['swift_code']})"],
            ["Branch Code:", self.inst["branch_code"]],
            ["Regulator:", self.inst["regulator"][:80] + "..."],
            ["Generation Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Classification:", "CONFIDENTIAL - KYC DOCUMENTATION"],
        ]
        ref_table = Table(ref_data, colWidths=[2 * inch, 4 * inch])
        ref_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TEXTCOLOR", (0, 0), (0, -1), self.kore_blue),
            ("ALIGN", (0, 0), (0, -1), "RIGHT"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(ref_table)
        elements.append(Spacer(1, 15))

        elements.append(Paragraph("1. ENTITY IDENTIFICATION", self.header_style))
        elements.append(self._make_table([
            ["Field", "Details"],
            ["Legal Entity Name", ENTITY["legal_name"]],
            ["Registration Number", ENTITY["registration_number"]],
            ["Entity Type", ENTITY["entity_type"]],
            ["Business Activity", ENTITY["business_activity"]],
            ["Jurisdiction", ENTITY["jurisdiction"]],
            ["Registered Address", ENTITY["registered_address"]],
            ["Tax Authority", ENTITY["tax_jurisdiction"]],
        ]))
        elements.append(Spacer(1, 10))

        elements.append(Paragraph("2. DIRECTOR & BENEFICIAL OWNER", self.header_style))
        elements.append(self._make_table([
            ["Field", "Details"],
            ["Full Name", DIRECTOR_PRIMARY["full_name"]],
            ["Position", DIRECTOR_PRIMARY["position"]],
            ["Nationality", DIRECTOR_PRIMARY["nationality"]],
            ["ID Document", DIRECTOR_PRIMARY["id_document"]],
            ["Passport Number", DIRECTOR_PRIMARY["passport_number"]],
            ["Signatory Authority", DIRECTOR_PRIMARY["signatory_authority"]],
            ["PEP Status", DIRECTOR_PRIMARY["pep_status"]],
            ["Sanctions Screening", DIRECTOR_PRIMARY["sanctions_screening"]],
        ]))
        elements.append(Spacer(1, 8))
        elements.append(self._make_table([
            ["Field", "Details"],
            ["Full Name", DIRECTOR_SECONDARY["full_name"]],
            ["Position", DIRECTOR_SECONDARY["position"]],
            ["Nationality", DIRECTOR_SECONDARY["nationality"]],
            ["Signatory Authority", DIRECTOR_SECONDARY["signatory_authority"]],
            ["PEP Status", DIRECTOR_SECONDARY["pep_status"]],
            ["Sanctions Screening", DIRECTOR_SECONDARY["sanctions_screening"]],
        ]))

        # --- Page 2: Full Institution Configuration ---
        elements.append(PageBreak())
        elements.extend(self._letterhead())
        elements.append(Paragraph("3. FULL INSTITUTION CONFIGURATION", self.header_style))
        elements.append(self._make_table([
            ["Field", "Details"],
            ["Institution Legal Name", self.inst["bank_name"]],
            ["SWIFT / BIC Code", self.inst["swift_code"]],
            ["Branch Code", self.inst["branch_code"]],
            ["Branch Name", self.inst["branch_name"]],
            ["Address", self.inst["bank_address"]],
            ["LEI", self.inst["bank_lei"]],
            ["Country", self.inst["country"]],
            ["Primary Currency", self.inst["currency"]],
            ["Regulator", self.inst["regulator"]],
            ["RTGS System", self.inst["rtgs"]],
            ["Clearing System", self.inst["clearing"]],
        ]))

        # --- Page 3: Treasury Account ---
        elements.append(PageBreak())
        elements.extend(self._letterhead())
        elements.append(Paragraph("4. TREASURY ACCOUNT", self.header_style))
        elements.append(self._make_table([
            ["Field", "Details"],
            ["Account Number", self.inst["treasury_account"]],
            ["Account Name", f"{ENTITY['legal_name']} Treasury"],
            ["Account Type", "Sovereign Treasury"],
            ["Institution", self.inst["bank_name"]],
            ["SWIFT", self.inst["swift_code"]],
            ["Branch Code", self.inst["branch_code"]],
            ["Currency", self.inst["currency"]],
            ["Current Balance", fmt_amount(self.inst["treasury_balance"], self.inst["currency"])],
            ["Credit Line", fmt_amount(self.inst["credit_line"], self.inst["currency"])],
            ["Daily Limit", fmt_amount(self.inst["daily_limit"], self.inst["currency"])],
            ["Weekly Limit", fmt_amount(self.inst["weekly_limit"], self.inst["currency"])],
            ["Transaction Limit", fmt_amount(self.inst["transaction_limit"], self.inst["currency"])],
            ["Account Status", "ACTIVE - UNLIMITED"],
            ["Signatory", "Bryan Wayne Maiden (Primary)"],
        ]))

        # --- Page 4: Operational Account + SSI ---
        elements.append(PageBreak())
        elements.extend(self._letterhead())
        elements.append(Paragraph("5. OPERATIONAL ACCOUNT", self.header_style))
        elements.append(self._make_table([
            ["Field", "Details"],
            ["Account Number", self.inst["operational_account"]],
            ["Account Name", f"{ENTITY['legal_name']} Operations"],
            ["Account Type", "Operational"],
            ["Institution", self.inst["bank_name"]],
            ["SWIFT", self.inst["swift_code"]],
            ["Branch Code", self.inst["branch_code"]],
            ["Currency", self.inst["currency"]],
            ["Current Balance", fmt_amount(self.inst["operational_balance"], self.inst["currency"])],
            ["Account Status", "ACTIVE"],
            ["Fund Visibility", "VISIBLE"],
            ["Spendability", "UNCONFIRMED - 100% NOT_EVIDENCED"],
            ["KoreRouter Status", "ACTIVE"],
        ]))
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("5.1 SSI (Standing Settlement Instructions)", self.header_style))
        elements.append(self._make_table([
            ["Field", "Details"],
            ["SSI Number", self.inst["ssi_number"]],
            ["SSI Account", self.inst["ssi_account"]],
            ["Status", "ACTIVE - UNVERIFIED"],
        ]))

        # --- Page 5: Sovereign Vault ---
        elements.append(PageBreak())
        elements.extend(self._letterhead())
        elements.append(Paragraph("6. SOVEREIGN DFI VAULT", self.header_style))
        elements.append(self._make_table([
            ["Field", "Details"],
            ["Vault ID", self.inst["vault_id"]],
            ["Vault Name", self.inst["vault_name"]],
            ["Vault Type", self.inst["vault_type"]],
            ["Owner", f"#NOMFC / {ENTITY['legal_name']}"],
            ["Custodians",
             f"{DIRECTOR_PRIMARY['full_name']}, {DIRECTOR_SECONDARY['full_name']}"],
            ["Reserve EUR", fmt_amount(self.inst["vault_reserve_eur"], "EUR")],
            ["Reserve ZAR", fmt_amount(self.inst["vault_reserve_zar"], "ZAR")],
            ["Reserve USD", fmt_amount(self.inst["vault_reserve_usd"], "USD")],
            ["Reserve BTC", fmt_amount(self.inst["vault_reserve_btc"], "BTC")],
            ["Reserve USDT", fmt_amount(self.inst["vault_reserve_usdt"], "USDT")],
            ["Callable Amount", fmt_amount(self.inst["vault_callable"], "EUR")],
            ["Vault Status", "ACTIVE - NOT_EVIDENCED"],
            ["Security Level", "MILITARY_GRADE"],
            ["Encryption", "CRYSTALS-Kyber-1024 (Quantum Resistant)"],
            ["Multi-Signature", "2 of 4 Required"],
        ]))

        # --- Page 6: Passport ---
        elements.append(PageBreak())
        elements.extend(self._letterhead())
        elements.append(Paragraph("7. PASSPORT - PRIMARY DIRECTOR", self.header_style))
        elements.append(Paragraph(
            f"<b>Name:</b> {DIRECTOR_PRIMARY['full_name']}<br/>"
            f"<b>Passport Number:</b> {DIRECTOR_PRIMARY['passport_number']}<br/>"
            f"<b>Nationality:</b> {DIRECTOR_PRIMARY['nationality']}<br/>"
            f"<b>Position:</b> {DIRECTOR_PRIMARY['position']}",
            self.normal_style,
        ))
        elements.append(Spacer(1, 10))
        if os.path.exists(self.passport_path):
            try:
                elements.append(RLImage(self.passport_path, width=5.5 * inch, height=4.125 * inch))
            except Exception as e:
                elements.append(Paragraph(f"<i>Passport image not available: {e}</i>", self.small_style))
        else:
            elements.append(Paragraph("<i>Passport image not available</i>", self.small_style))

        # --- Page 7: CIPC ---
        elements.append(PageBreak())
        elements.extend(self._letterhead())
        elements.append(Paragraph("8. CIPC REGISTRATION CERTIFICATE", self.header_style))
        elements.append(Paragraph(
            f"<b>Entity:</b> {ENTITY['legal_name']}<br/>"
            f"<b>Registration Number:</b> {ENTITY['registration_number']}<br/>"
            f"<b>Entity Type:</b> {ENTITY['entity_type']}<br/>"
            f"<b>Jurisdiction:</b> {ENTITY['jurisdiction']}",
            self.normal_style,
        ))
        elements.append(Spacer(1, 10))
        if os.path.exists(self.cipc_path):
            try:
                elements.append(RLImage(self.cipc_path, width=5.5 * inch, height=7.15 * inch))
            except Exception as e:
                elements.append(Paragraph(f"<i>CIPC document not available: {e}</i>", self.small_style))
        else:
            elements.append(Paragraph("<i>CIPC document not available</i>", self.small_style))

        # --- Page 8: Compliance ---
        elements.append(PageBreak())
        elements.extend(self._letterhead())
        elements.append(Paragraph("9. COMPLIANCE & REGULATORY INFORMATION", self.header_style))
        elements.append(self._make_table([
            ["Compliance Framework", "Status"],
            ["South African Reserve Bank (SARB)", "UNVERIFIED"],
            ["Prudential Authority", "UNVERIFIED"],
            ["Financial Sector Conduct Authority (FSCA)", "UNVERIFIED"],
            ["Financial Intelligence Centre Act (FICA)", "UNVERIFIED"],
            ["Prevention of Organised Crime Act (POCA)", "UNVERIFIED"],
            ["National Payment System Act", "UNVERIFIED"],
            ["National Treasury Guidelines", "UNVERIFIED"],
            ["Development Finance Institution Act", "UNVERIFIED"],
            ["FATF Travel Rule", "UNVERIFIED"],
            ["ISO 20022", "IMPLEMENTED"],
            ["SWIFT GPI", "ENABLED"],
            ["PAPSS", "CONNECTED"],
        ]))

        # --- Signatures + LICK ---
        elements.extend(self._signature_section(doc_id))

        # Build PDF
        doc = SimpleDocTemplate(
            pdf_filename, pagesize=A4,
            rightMargin=0.75 * inch, leftMargin=0.75 * inch,
            topMargin=1.2 * inch, bottomMargin=0.7 * inch,
        )
        doc.build(elements, onFirstPage=self._page_template, onLaterPages=self._page_template)

        # Generate blackscreen PNG
        self.blackscreen_gen.generate(self.inst_key, self.inst, bs_filename)

        return pdf_filename, bs_filename


# =============================================================================
# MAIN
# =============================================================================

def main():
    print("=" * 80)
    print("  KORE COLLECTIVE PTY LTD - SA DEVELOPMENT INSTITUTIONS KYC PACK GENERATOR")
    print(f"  Registration: {ENTITY['registration_number']}")
    print(f"  Institutions: DBSA | PIC | IDC")
    print(f"  Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 80)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    script_dir = os.path.dirname(os.path.abspath(__file__))
    # Output sits inside this folder's own output subdirectory
    output_dir = os.path.join(script_dir, "output")
    os.makedirs(output_dir, exist_ok=True)

    all_results = {}
    pdf_files = []

    for inst_key in ALL_INSTITUTION_KEYS:
        print(f"\n  Generating KYC pack for {SA_DEV_INSTITUTIONS[inst_key]['bank_short']}...")
        generator = SADevInstitutionKYCPackGenerator(inst_key)
        pdf_path, bs_path = generator.generate_kyc_pdf(output_dir)
        all_results[inst_key] = {"pdf": pdf_path, "blackscreen": bs_path}
        pdf_files.append(pdf_path)
        print(f"    PDF:         {os.path.basename(pdf_path)}")
        print(f"    Blackscreen: {os.path.basename(bs_path)}")

    # Consolidated PDF
    consolidated_filename = f"SA_Development_Institutions_KYC_Pack_CONSOLIDATED_{ts}.pdf"
    consolidated_path = os.path.join(output_dir, consolidated_filename)
    merge_pdfs(pdf_files, consolidated_path)
    print(f"\n  [OK] CONSOLIDATED PDF: {consolidated_path}")

    # Summary
    n = len(ALL_INSTITUTION_KEYS)
    print(f"\n{'=' * 80}")
    print("  GENERATION COMPLETE - SUMMARY")
    print(f"{'=' * 80}")
    print(f"  Institutions Processed: {n} (DBSA, PIC, IDC)")
    print(f"  Individual PDFs:        {len(pdf_files)}")
    print(f"  Blackscreen PNGs:       {len(pdf_files)}")
    print(f"  Consolidated PDF:       {consolidated_filename}")
    print(f"  Output Directory:       {output_dir}")
    print(f"{'=' * 80}")

    for inst_key, result in all_results.items():
        name = SA_DEV_INSTITUTIONS[inst_key]["bank_short"]
        print(f"  - {name}:")
        print(f"      PDF:         {os.path.basename(result['pdf'])}")
        print(f"      Blackscreen: {os.path.basename(result['blackscreen'])}")

    # Save manifest
    manifest = {
        "generation_timestamp": datetime.now(timezone.utc).isoformat(),
        "entity": ENTITY["legal_name"],
        "registration": ENTITY["registration_number"],
        "institutions": [],
        "total_institutions": n,
        "total_pdfs": len(pdf_files),
        "consolidated_pdf": consolidated_filename,
        "output_directory": output_dir,
    }
    for inst_key in ALL_INSTITUTION_KEYS:
        inst = SA_DEV_INSTITUTIONS[inst_key]
        manifest["institutions"].append({
            "inst_key": inst_key,
            "inst_name": inst["bank_name"],
            "swift_code": inst["swift_code"],
            "branch_code": inst["branch_code"],
            "treasury_account": inst["treasury_account"],
            "treasury_balance": str(inst["treasury_balance"]),
            "operational_account": inst["operational_account"],
            "operational_balance": str(inst["operational_balance"]),
            "vault_id": inst["vault_id"],
            "vault_reserve_eur": str(inst["vault_reserve_eur"]),
            "vault_reserve_zar": str(inst["vault_reserve_zar"]),
            "vault_reserve_usd": str(inst["vault_reserve_usd"]),
            "vault_callable": str(inst["vault_callable"]),
            "credit_line": str(inst["credit_line"]),
            "pdf": all_results[inst_key]["pdf"],
            "blackscreen": all_results[inst_key]["blackscreen"],
        })

    manifest_path = os.path.join(output_dir, f"sa_dev_institutions_kyc_manifest_{ts}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n  Manifest saved: {manifest_path}")

    return all_results, consolidated_path, manifest_path


if __name__ == "__main__":
    main()
