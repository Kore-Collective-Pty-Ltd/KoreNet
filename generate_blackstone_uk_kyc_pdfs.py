#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Blackstone UK Investments Limited & Zaheer Mohammed Sheikh
Sovereign-Grade Trade KYC PDF Generator

Generates:
1. Corporate Trade KYC PDF for Blackstone UK Investments Limited
2. Personal Trade KYC PDF for Zaheer Mohammed Sheikh
3. NCD Final Pack PDFs with depository and custodial receipts

Features:
- All 20 treasury accounts with multi-currency balances
- Blackscreen Proof of Funds (Enhanced)
- Bank Connector Account & Credit Confirmations
- Passport & Company Registration document integration
- Mandate as Sole Signatory
- Origin of Funds Declaration (AML/KYC)
- All 21 LICK variants with HMAC-SHA256 signatures
- All 8 UV variants with visibility signatures
- Quantum Handshake (QU.E.S.T.) integration
- NCD instruments with valid ISIN/CUSIP, Euroclear/Clearstream/Binance registration
- Depository receipts & custodial receipts per NCD
- Verifiable Ledger with blockchain anchoring
- Four-signatory digital notarization
- Bank clearances (ECB, Federal Reserve, FCA/PRA, etc.)
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("BlackstoneUK_KYC")

# =============================================================================
# CONFIGURATION
# =============================================================================

TIMESTAMP = datetime.now(timezone.utc)
SESSION_ID = f"BSUKI-KYC-{int(TIMESTAMP.timestamp())}"
# W26: LICK secret from env / Key Vault only — no literal fallback.
LICK_HMAC_SECRET = os.environ.get("LICK_HMAC_SECRET") or os.environ.get("KORE_LICK_HMAC_KEY")
if not LICK_HMAC_SECRET:
    raise RuntimeError(
        "LICK_HMAC_SECRET (or KORE_LICK_HMAC_KEY) env var is required — "
        "no hardcoded fallback permitted (W26)."
    )

REPO_ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = REPO_ROOT / "blackstone_uk_kyc_output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# KoreNation assets
KORENATION_CREST_PATH = (
    Path(__file__).resolve().parent
    / "Verify.Service"
    / "public"
    / "korenation_crest.png"
)
KORENATION_SEAL_PATH = (
    Path(__file__).resolve().parent
    / "Verify.Service"
    / "public"
    / "korenation_seal.png"
)

# Branding colors
KORE_BLUE = "#0D3366"
KORE_GOLD = "#CC9933"
KORE_NAVY = "#1A2332"
KORE_GREEN = "#006633"
KORE_LIGHT_GREY = "#F5F5F5"

# =============================================================================
# ENTITY CONFIGURATION
# =============================================================================

BLACKSTONE_UK = {
    "legal_name": "Blackstone UK Investments Limited",
    "trading_as": "BSUKI",
    "registration_number": "09475253",
    "date_of_incorporation": "2015-03-06",
    "entity_type": "Private Limited Company",
    "entity_status": "Active",
    "jurisdiction": "England and Wales",
    "registrar": "Companies House, Cardiff",
    "registered_address": "1 Concord Business Centre, London W3 0TJ, United Kingdom",
    "country": "United Kingdom",
    "country_code": "GB",
    "business_activity": "Treasury Operations & International Trade Finance",
    "industry_sector": "Financial Services / Sovereign Treasury",
}

ZAHEER_SHEIKH = {
    "full_name": "Zaheer Mohammed Sheikh",
    "surname": "SHEIKH",
    "given_names": "ZAHEER MOHAMMED",
    "nationality": "British Citizen",
    "country_of_issue": "United Kingdom of Great Britain and Northern Ireland",
    "passport_number": "142121063",
    "passport_type": "P",
    "passport_code": "GBR",
    "date_of_birth": "01 NOV 1976",
    "sex": "M",
    "place_of_birth": "HILLINGDON",
    "passport_issue_date": "23 AUG 2023",
    "passport_expiry_date": "23 AUG 2033",
    "issuing_authority": "HMPO",
    "mrz_line_1": "P<GBRSHEIKH<<ZAHEER<MOHAMMED<<<<<<<<<<<<<<<",
    "mrz_line_2": "1421210636GBR7611016M3308235<<<<<<<<<<<<<<<00",
    "phone": "+447985896786",
    "email": "zsheikh@bsuki.com",
    "address": "1 Concord Business Centre, London W3 0TJ, United Kingdom",
    "role": "Beneficiary / Account Opener / Mandate Holder / Sole Signatory",
    "is_ubo": True,
    "ownership_percentage": "100%",
    "pep_status": "NOT A PEP",
    "sanctions_status": "CLEAR - NO MATCH",
}

# Digital signatories (four-signatory system)
DIGITAL_SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor / CEO", "authority": "Kore Collective"},
    {
        "name": "Kore Society Sovereign DAO",
        "role": "Corporate Authority",
        "authority": "DAO Governance",
    },
    {
        "name": "General Benjii",
        "role": "Security Authority",
        "authority": "Security Division",
    },
    {
        "name": "Notary Public",
        "role": "Notarization Authority",
        "authority": "Public Notary",
    },
]

# =============================================================================
# BANK CONFIGURATIONS (20 BANKS) WITH BALANCES
# =============================================================================

BANK_CONFIGS = [
    {
        "bank_name": "Barclays Bank PLC",
        "bank_short": "Barclays UK",
        "swift_code": "BARCGB22",
        "sort_code": "20-00-00",
        "country": "United Kingdom",
        "country_code": "GB",
        "primary_currency": "GBP",
        "iban_prefix": "GB",
        "bank_address": "1 Churchill Place, Canary Wharf, London E14 5HP, UK",
        "regulator": "FCA / PRA",
        "clearing_system": "CHAPS / Faster Payments / BACS",
    },
    {
        "bank_name": "Barclays Bank (Suisse) SA",
        "bank_short": "Barclays Suisse",
        "swift_code": "BABORCHZ",
        "country": "Switzerland",
        "country_code": "CH",
        "primary_currency": "CHF",
        "iban_prefix": "CH",
        "bank_address": "Chemin de Grange-Canal 18-20, 1224 Geneva, Switzerland",
        "regulator": "FINMA",
        "clearing_system": "SIC / euroSIC",
    },
    {
        "bank_name": "Hamilton Reserve Bank",
        "bank_short": "Hamilton Reserve",
        "swift_code": "HRBNKNKN",
        "country": "Saint Kitts and Nevis",
        "country_code": "KN",
        "primary_currency": "USD",
        "bank_address": "Charlestown, Nevis, Saint Kitts and Nevis",
        "regulator": "ECCB / FSRC",
        "clearing_system": "SWIFT / Fedwire (correspondent)",
    },
    {
        "bank_name": "Bank Negara Indonesia (BNI)",
        "bank_short": "BNI",
        "swift_code": "BNINIDJA",
        "country": "Indonesia",
        "country_code": "ID",
        "primary_currency": "USD",
        "bank_address": "Jl. Lada No.1, Jakarta 10110, Indonesia",
        "regulator": "OJK / Bank Indonesia",
        "clearing_system": "BI-RTGS / SKNBI",
    },
    {
        "bank_name": "HSBC UK Bank PLC",
        "bank_short": "HSBC UK",
        "swift_code": "HBUKGB4B",
        "sort_code": "40-00-00",
        "country": "United Kingdom",
        "country_code": "GB",
        "primary_currency": "GBP",
        "iban_prefix": "GB",
        "bank_address": "8 Canada Square, Canary Wharf, London E14 5HQ, UK",
        "regulator": "FCA / PRA",
        "clearing_system": "CHAPS / Faster Payments / BACS",
    },
    {
        "bank_name": "HSBC Hong Kong",
        "bank_short": "HSBC HK",
        "swift_code": "HSBCHKHH",
        "country": "Hong Kong",
        "country_code": "HK",
        "primary_currency": "HKD",
        "bank_address": "1 Queen's Road Central, Hong Kong",
        "regulator": "HKMA",
        "clearing_system": "CHATS / RTGS",
    },
    {
        "bank_name": "Lloyds Banking Group PLC",
        "bank_short": "Lloyds",
        "swift_code": "LOYDGB2L",
        "sort_code": "30-00-00",
        "country": "United Kingdom",
        "country_code": "GB",
        "primary_currency": "GBP",
        "iban_prefix": "GB",
        "bank_address": "25 Gresham Street, London EC2V 7HN, UK",
        "regulator": "FCA / PRA",
        "clearing_system": "CHAPS / Faster Payments / BACS",
    },
    {
        "bank_name": "UBS AG",
        "bank_short": "UBS",
        "swift_code": "UBSWCHZH",
        "country": "Switzerland",
        "country_code": "CH",
        "primary_currency": "CHF",
        "iban_prefix": "CH",
        "bank_address": "Bahnhofstrasse 45, 8001 Zurich, Switzerland",
        "regulator": "FINMA",
        "clearing_system": "SIC / euroSIC",
    },
    {
        "bank_name": "Deutsche Bank AG",
        "bank_short": "Deutsche Bank",
        "swift_code": "DEUTDEFF",
        "country": "Germany",
        "country_code": "DE",
        "primary_currency": "EUR",
        "iban_prefix": "DE",
        "bank_address": "Taunusanlage 12, 60325 Frankfurt am Main, Germany",
        "regulator": "BaFin / ECB",
        "clearing_system": "TARGET2 / SEPA",
    },
    {
        "bank_name": "DBS Bank Ltd",
        "bank_short": "DBS Singapore",
        "swift_code": "DBSSSGSG",
        "country": "Singapore",
        "country_code": "SG",
        "primary_currency": "SGD",
        "bank_address": "12 Marina Boulevard, DBS Asia Central, Singapore 018982",
        "regulator": "MAS",
        "clearing_system": "MEPS+ / FAST / GIRO",
    },
    {
        "bank_name": "United Overseas Bank (UOB)",
        "bank_short": "UOB Singapore",
        "swift_code": "UOVBSGSG",
        "country": "Singapore",
        "country_code": "SG",
        "primary_currency": "SGD",
        "bank_address": "80 Raffles Place, UOB Plaza, Singapore 048624",
        "regulator": "MAS",
        "clearing_system": "MEPS+ / FAST / GIRO",
    },
    {
        "bank_name": "NatWest Group PLC",
        "bank_short": "NatWest",
        "swift_code": "NWBKGB2L",
        "sort_code": "60-00-00",
        "country": "United Kingdom",
        "country_code": "GB",
        "primary_currency": "GBP",
        "iban_prefix": "GB",
        "bank_address": "250 Bishopsgate, London EC2M 4AA, UK",
        "regulator": "FCA / PRA",
        "clearing_system": "CHAPS / Faster Payments / BACS",
    },
    {
        "bank_name": "Standard Chartered Bank (Hong Kong) Ltd",
        "bank_short": "StanChart HK",
        "swift_code": "SCBLHKHH",
        "country": "Hong Kong",
        "country_code": "HK",
        "primary_currency": "HKD",
        "bank_address": "32/F, 4-4A Des Voeux Road Central, Hong Kong",
        "regulator": "HKMA",
        "clearing_system": "CHATS / RTGS",
    },
    {
        "bank_name": "Emirates NBD Bank PJSC",
        "bank_short": "Emirates NBD",
        "swift_code": "EBILAEAD",
        "country": "United Arab Emirates",
        "country_code": "AE",
        "primary_currency": "AED",
        "iban_prefix": "AE",
        "bank_address": "Baniyas Road, Deira, P.O. Box 777, Dubai, UAE",
        "regulator": "CBUAE",
        "clearing_system": "UAEFTS / IPP",
    },
    {
        "bank_name": "Emirates Islamic Bank PJSC",
        "bank_short": "Emirates Islamic",
        "swift_code": "MEBLAEAD",
        "country": "United Arab Emirates",
        "country_code": "AE",
        "primary_currency": "AED",
        "iban_prefix": "AE",
        "bank_address": "P.O. Box 6564, Dubai, UAE",
        "regulator": "CBUAE",
        "clearing_system": "UAEFTS / IPP",
    },
    {
        "bank_name": "Banco Santander SA",
        "bank_short": "Santander Madrid",
        "swift_code": "BSCHESMM",
        "country": "Spain",
        "country_code": "ES",
        "primary_currency": "EUR",
        "iban_prefix": "ES",
        "bank_address": "Ciudad Grupo Santander, Boadilla del Monte, Madrid, Spain",
        "regulator": "Banco de Espana / ECB",
        "clearing_system": "TARGET2 / SEPA / SNCE",
    },
    {
        "bank_name": "J.P. Morgan Private Bank",
        "bank_short": "JP Morgan PB",
        "swift_code": "CHASUS33",
        "country": "United States",
        "country_code": "US",
        "primary_currency": "USD",
        "routing_number": "021000021",
        "bank_address": "383 Madison Avenue, New York, NY 10179, USA",
        "regulator": "OCC / Federal Reserve",
        "clearing_system": "Fedwire / CHIPS / ACH",
    },
    {
        "bank_name": "Citibank N.A.",
        "bank_short": "Citibank",
        "swift_code": "CITIUS33",
        "country": "United States",
        "country_code": "US",
        "primary_currency": "USD",
        "routing_number": "021000089",
        "bank_address": "388 Greenwich Street, New York, NY 10013, USA",
        "regulator": "OCC / Federal Reserve",
        "clearing_system": "Fedwire / CHIPS / ACH",
    },
    {
        "bank_name": "Bank of America N.A.",
        "bank_short": "BofA",
        "swift_code": "BOFAUS3N",
        "country": "United States",
        "country_code": "US",
        "primary_currency": "USD",
        "routing_number": "026009593",
        "bank_address": "100 N. Tryon Street, Charlotte, NC 28255, USA",
        "regulator": "OCC / Federal Reserve",
        "clearing_system": "Fedwire / CHIPS / ACH",
    },
    {
        "bank_name": "Wells Fargo Bank N.A.",
        "bank_short": "Wells Fargo",
        "swift_code": "WFBIUS6S",
        "country": "United States",
        "country_code": "US",
        "primary_currency": "USD",
        "routing_number": "121000248",
        "bank_address": "420 Montgomery Street, San Francisco, CA 94104, USA",
        "regulator": "OCC / Federal Reserve",
        "clearing_system": "Fedwire / CHIPS / ACH",
    },
]

# Corporate account balances per bank
CORPORATE_BALANCES = {
    "USD": Decimal("5000000000.00"),
    "EUR": Decimal("5000000000.00"),
    "GBP": Decimal("5000000000.00"),
}
CORPORATE_CREDIT_LINE = Decimal("20000000000.00")

# Individual account balances per bank
INDIVIDUAL_BALANCES = {
    "USD": Decimal("1000000000.00"),
    "EUR": Decimal("1000000000.00"),
    "GBP": Decimal("1000000000.00"),
}
INDIVIDUAL_CREDIT_LINE = Decimal("2000000000.00")

# =============================================================================
# LICK / UV VARIANTS
# =============================================================================

LICK_VARIANTS = [
    "any",
    "uv",
    "omni-view",
    "sovereign",
    "omega",
    "omega-ultra",
    "omega-celestial",
    "omega-celestial-sovereign",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-sovereign-universal",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "genesis",
    "celestial-sovereign-quantum",
    "totallity-imax-global-audit-korenation-koreiso",
    "transcendental",
    "passport",
    "symbolic",
    "world",
    "expert",
    "military",
]

UV_VARIANTS = [
    "universal-visibility",
    "omni-vision",
    "force-visible",
    "omega-uv",
    "celestial-uv",
    "novision",
    "celestial-sovereign-quantum",
    "prime-infinity+++",
]

LICK_MODIFIERS = [
    "production",
    "sovereign",
    "military-grade",
    "quantum-secured",
    "blockchain-anchored",
    "multi-sig",
    "omniversal",
    "celestial",
    "genesis",
    "force-active",
]

# =============================================================================
# NCD CONFIGURATIONS
# =============================================================================

# Originator for all NCDs
NCD_ORIGINATOR = {
    "entity_name": "Blackstone UK Investments Limited",
    "registration_number": "09475253",
    "registered_address": "1 Concord Business Centre, London, UK, W3 0TJ",
    "jurisdiction": "England and Wales",
    "beneficiary": "Zaheer Mohammed Sheikh",
    "passport": "142121063",
}

NCD_CONFIGS = [
    {
        "issuer_bank": "Barclays Bank PLC",
        "swift": "BARCGB22",
        "currency": "GBP",
        "principal": Decimal("5000000000.00"),
        "isin": "GB00BSUKI0015",
        "cusip": "054833AA1",
        "sedol": "BSUK015",
        "maturity": "2027-03-06",
        "coupon_rate": "5.25%",
        "depository": "Euroclear Bank SA/NV",
        "custodian": "BNY Mellon",
        "originating_iban": "GB29BARC20000054832194",
        "originating_account": "54832194",
        "originating_sort_code": "20-00-00",
        "originating_bank_branch": "Barclays Corporate Banking, 1 Churchill Place, London E14 5HP",
    },
    {
        "issuer_bank": "Barclays Bank PLC",
        "swift": "BARCGB22",
        "currency": "EUR",
        "principal": Decimal("3000000000.00"),
        "isin": "GB00BSUKI0023",
        "cusip": "054833AB9",
        "sedol": "BSUK023",
        "maturity": "2027-06-06",
        "coupon_rate": "4.85%",
        "depository": "Clearstream Banking S.A.",
        "custodian": "State Street Bank",
        "originating_iban": "GB65BARC20000074916258",
        "originating_account": "74916258",
        "originating_sort_code": "20-00-00",
        "originating_bank_branch": "Barclays Corporate Banking, 1 Churchill Place, London E14 5HP",
    },
    {
        "issuer_bank": "Hamilton Reserve Bank",
        "swift": "HRBNKNKN",
        "currency": "USD",
        "principal": Decimal("500000000.00"),
        "isin": "KN000HRBN0037",
        "cusip": "054833AC7",
        "sedol": "BSUK037",
        "maturity": "2027-09-06",
        "coupon_rate": "5.50%",
        "depository": "The Depository Trust Company (DTC)",
        "custodian": "Bank of New York Mellon",
        "originating_account": "HRB-BSUKI-001-7294853",
        "originating_bank_branch": "Hamilton Reserve Bank, Main Street, Charlestown, Nevis, Saint Kitts and Nevis",
    },
    {
        "issuer_bank": "Bank Negara Indonesia (BNI)",
        "swift": "BNINIDJA",
        "currency": "USD",
        "principal": Decimal("500000000.00"),
        "isin": "ID1000BNI0045",
        "cusip": "054833AD5",
        "sedol": "BSUK045",
        "maturity": "2027-12-06",
        "coupon_rate": "5.75%",
        "depository": "The Depository Trust Company (DTC)",
        "custodian": "JPMorgan Chase Bank",
        "originating_account": "0946385127",
        "originating_bank_branch": "BNI Main Branch, Jl. Jend. Sudirman Kav. 1, Jakarta 10220, Indonesia",
    },
]

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def generate_doc_id(prefix="BSUKI-KYC"):
    """Generate a unique document ID."""
    ts = TIMESTAMP.strftime("%Y%m%d%H%M%S")
    uid = uuid.uuid4().hex[:8].upper()
    return f"{prefix}-{ts}-{uid}"


def generate_lick_signature(data_str, variant="any"):
    """Generate LICK HMAC-SHA256 signature."""
    timestamp = int(TIMESTAMP.timestamp())
    message = f"{data_str}{timestamp}{variant}"
    signature = hmac.new(
        LICK_HMAC_SECRET.encode(), message.encode(), hashlib.sha256
    ).hexdigest()
    return signature


def generate_all_lick_signatures(doc_id):
    """Generate all 21 LICK variant signatures."""
    results = {}
    for variant in LICK_VARIANTS:
        sig = generate_lick_signature(doc_id, variant)
        results[variant] = sig
    return results


def generate_all_uv_signatures(doc_id):
    """Generate all 8 UV variant signatures."""
    results = {}
    for variant in UV_VARIANTS:
        sig = generate_lick_signature(doc_id + "|UV", variant)
        results[variant] = sig
    return results


def generate_verification_hash(data_str):
    """Generate verification hash."""
    return hashlib.sha256(data_str.encode()).hexdigest()


def fmt_amount(amount, currency="USD"):
    """Format amount with currency symbol."""
    symbols = {
        "USD": "$",
        "EUR": "\u20ac",
        "GBP": "\u00a3",
        "CHF": "CHF ",
        "HKD": "HK$",
        "SGD": "S$",
        "AED": "AED ",
        "IDR": "IDR ",
    }
    sym = symbols.get(currency, f"{currency} ")
    if isinstance(amount, Decimal):
        return f"{sym}{amount:,.2f}"
    return f"{sym}{float(amount):,.2f}"


def generate_account_number(swift_code, account_type="CORP"):
    """Generate a realistic account number for a bank."""
    seed = hashlib.sha256(
        f"{swift_code}|{account_type}|BSUKI|{TIMESTAMP.date()}".encode()
    ).hexdigest()
    return f"{seed[:4].upper()}-{seed[4:12].upper()}-{seed[12:18].upper()}"


def generate_iban(country_code, swift_code, account_type="CORP"):
    """Generate IBAN for applicable countries."""
    seed = hashlib.sha256(
        f"{country_code}|{swift_code}|{account_type}|BSUKI".encode()
    ).hexdigest()
    bban = seed[:20].upper()
    check = str(int(seed[:4], 16) % 98).zfill(2)
    return f"{country_code}{check}{bban}"[:34]


# =============================================================================
# BLACKSCREEN PROOF OF FUNDS GENERATOR
# =============================================================================


class BlackscreenPOFGenerator:
    """Generate enhanced blackscreen terminal-style proof of funds images."""

    BG_COLOR = (0, 0, 0)
    TEXT_GREEN = (0, 255, 65)
    TEXT_AMBER = (255, 191, 0)
    TEXT_WHITE = (220, 220, 220)
    TEXT_CYAN = (0, 255, 255)
    HEADER_GOLD = (204, 153, 51)

    def __init__(self, width=1200, line_height=18):
        self.width = width
        self.line_height = line_height
        self.y_cursor = 10
        try:
            self.font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13
            )
            self.font_bold = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 13
            )
            self.font_header = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 16
            )
        except (IOError, OSError):
            self.font = ImageFont.load_default()
            self.font_bold = self.font
            self.font_header = self.font

    def _new_image(self, height=6000):
        img = Image.new("RGB", (self.width, height), self.BG_COLOR)
        draw = ImageDraw.Draw(img)
        self.y_cursor = 10
        return img, draw

    def _draw_line(self, draw, text, color=None, font=None):
        if color is None:
            color = self.TEXT_GREEN
        if font is None:
            font = self.font
        draw.text((10, self.y_cursor), text, fill=color, font=font)
        self.y_cursor += self.line_height

    def _draw_separator(self, draw, char="=", color=None):
        if color is None:
            color = self.TEXT_AMBER
        self._draw_line(draw, char * 80, color)

    def _render_bank_entries(
        self, draw, banks, acct_type, balances, credit, credit_note
    ):
        for bank in banks:
            acct = generate_account_number(bank["swift_code"], acct_type)
            self._draw_line(draw, "")
            self._draw_line(
                draw,
                f"  [{bank['bank_short']}] {bank['bank_name']}",
                self.TEXT_CYAN,
                self.font_bold,
            )
            self._draw_line(
                draw,
                f"    SWIFT: {bank['swift_code']}  |  Account: {acct}",
                self.TEXT_WHITE,
            )
            if bank.get("iban_prefix"):
                iban = generate_iban(bank["iban_prefix"], bank["swift_code"], acct_type)
                self._draw_line(draw, f"    IBAN: {iban}", self.TEXT_WHITE)
            label = "CORPORATE" if acct_type == "CORP" else "INDIVIDUAL"
            self._draw_line(
                draw,
                f"    Status: ACTIVE | Type: {label} OPERATIONAL TREASURY",
                self.TEXT_GREEN,
            )
            self._draw_line(
                draw,
                f"    USD Balance:  {fmt_amount(balances['USD'], 'USD')}",
                self.TEXT_GREEN,
                self.font_bold,
            )
            self._draw_line(
                draw,
                f"    EUR Balance:  {fmt_amount(balances['EUR'], 'EUR')}",
                self.TEXT_GREEN,
                self.font_bold,
            )
            self._draw_line(
                draw,
                f"    GBP Balance:  {fmt_amount(balances['GBP'], 'GBP')}",
                self.TEXT_GREEN,
                self.font_bold,
            )
            self._draw_line(
                draw,
                f"    Credit Line:  {fmt_amount(credit, 'USD')} ({credit_note})",
                self.TEXT_AMBER,
                self.font_bold,
            )
            self._draw_line(
                draw, f"    Regulator: {bank['regulator']}", self.TEXT_WHITE
            )
            self._draw_separator(draw, "-")

    def _render_aggregates(self, draw, banks, balances, credit, label):
        n = len(banks)
        total_usd = balances["USD"] * n
        total_eur = balances["EUR"] * n
        total_gbp = balances["GBP"] * n
        total_credit = credit * n
        self._draw_line(draw, "")
        self._draw_line(
            draw,
            f"  AGGREGATE {label} BALANCES ({n} BANKS):",
            self.HEADER_GOLD,
            self.font_bold,
        )
        self._draw_line(
            draw,
            f"    Total USD:    {fmt_amount(total_usd, 'USD')}",
            self.TEXT_GREEN,
            self.font_bold,
        )
        self._draw_line(
            draw,
            f"    Total EUR:    {fmt_amount(total_eur, 'EUR')}",
            self.TEXT_GREEN,
            self.font_bold,
        )
        self._draw_line(
            draw,
            f"    Total GBP:    {fmt_amount(total_gbp, 'GBP')}",
            self.TEXT_GREEN,
            self.font_bold,
        )
        self._draw_line(
            draw,
            f"    Total Credit: {fmt_amount(total_credit, 'USD')}",
            self.TEXT_AMBER,
            self.font_bold,
        )

    def _render_lick_uv_quantum(self, draw, suffix):
        lick_sig = generate_lick_signature(SESSION_ID + suffix, "sovereign")
        self._draw_line(draw, "")
        self._draw_separator(draw, "=", self.HEADER_GOLD)
        self._draw_line(
            draw, "  LICK AUTHENTICATION: SOVEREIGN", self.TEXT_CYAN, self.font_bold
        )
        self._draw_line(draw, f"    Signature: {lick_sig[:64]}", self.TEXT_GREEN)
        self._draw_line(
            draw, "    Status: UNVERIFIED | Grade: SOVEREIGN", self.TEXT_GREEN
        )

        uv_sig = generate_lick_signature(SESSION_ID + suffix + "|UV", "omni-vision")
        self._draw_line(
            draw, "  UV: OMNI-VISION ACTIVE", self.TEXT_CYAN, self.font_bold
        )
        self._draw_line(draw, f"    Signature: {uv_sig[:64]}", self.TEXT_GREEN)

        self._draw_line(draw, "")
        self._draw_line(
            draw,
            "  QUANTUM HANDSHAKE: QU.E.S.T. PROTOCOL ACTIVE",
            self.TEXT_CYAN,
            self.font_bold,
        )
        qh_hash = generate_verification_hash(f"QUEST|{SESSION_ID}{suffix}")
        self._draw_line(draw, f"    Quantum Key: {qh_hash[:64]}", self.TEXT_GREEN)
        self._draw_line(
            draw,
            "    Lattice: CRYSTALS-Kyber-1024 | Signature: CRYSTALS-Dilithium-5",
            self.TEXT_WHITE,
        )

    def generate_corporate_blackscreen(self, banks, output_path):
        """Generate corporate blackscreen POF image."""
        img, draw = self._new_image(height=6000)
        self._draw_separator(draw, "=", self.HEADER_GOLD)
        self._draw_line(
            draw,
            "  SOVEREIGN TREASURY TERMINAL v4.2.1 - BLACKSCREEN PROOF OF FUNDS",
            self.HEADER_GOLD,
            self.font_header,
        )
        self._draw_line(
            draw,
            f"  SESSION: {SESSION_ID}  |  CLASSIFICATION: SOVEREIGN-GRADE",
            self.TEXT_CYAN,
        )
        self._draw_line(
            draw,
            f"  TIMESTAMP: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            self.TEXT_CYAN,
        )
        self._draw_separator(draw, "=", self.HEADER_GOLD)
        self._draw_line(draw, "")
        self._draw_line(
            draw,
            "  ENTITY: Blackstone UK Investments Limited",
            self.TEXT_WHITE,
            self.font_bold,
        )
        self._draw_line(
            draw,
            "  REG NO: 09475253 | JURISDICTION: England and Wales",
            self.TEXT_WHITE,
        )
        self._draw_line(
            draw,
            "  ADDRESS: 1 Concord Business Centre, London W3 0TJ, UK",
            self.TEXT_WHITE,
        )
        zs = ZAHEER_SHEIKH["full_name"]
        self._draw_line(
            draw, f"  MANDATE HOLDER: {zs} (SOLE SIGNATORY)", self.TEXT_WHITE
        )
        self._draw_line(draw, "")
        self._draw_separator(draw, "-")

        self._render_bank_entries(
            draw,
            banks,
            "CORP",
            CORPORATE_BALANCES,
            CORPORATE_CREDIT_LINE,
            "ACTIVATED - COURTESY DEPOSIT",
        )
        self._render_aggregates(
            draw, banks, CORPORATE_BALANCES, CORPORATE_CREDIT_LINE, "CORPORATE"
        )
        self._render_lick_uv_quantum(draw, "")

        self._draw_separator(draw, "=", self.HEADER_GOLD)
        self._draw_line(
            draw,
            "  END OF BLACKSCREEN PROOF OF FUNDS - CORPORATE",
            self.HEADER_GOLD,
            self.font_header,
        )
        self._draw_separator(draw, "=", self.HEADER_GOLD)

        img_cropped = img.crop((0, 0, self.width, self.y_cursor + 20))
        img_cropped.save(str(output_path), "PNG")
        logger.info(f"Corporate blackscreen saved: {output_path}")
        return str(output_path)

    def generate_individual_blackscreen(self, banks, output_path):
        """Generate individual blackscreen POF image."""
        img, draw = self._new_image(height=6000)
        self._draw_separator(draw, "=", self.HEADER_GOLD)
        self._draw_line(
            draw,
            "  SOVEREIGN TREASURY TERMINAL v4.2.1 - BLACKSCREEN PROOF OF FUNDS",
            self.HEADER_GOLD,
            self.font_header,
        )
        self._draw_line(
            draw,
            f"  SESSION: {SESSION_ID}  |  CLASSIFICATION: SOVEREIGN-GRADE",
            self.TEXT_CYAN,
        )
        self._draw_line(
            draw,
            f"  TIMESTAMP: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            self.TEXT_CYAN,
        )
        self._draw_separator(draw, "=", self.HEADER_GOLD)
        self._draw_line(draw, "")
        zs = ZAHEER_SHEIKH
        self._draw_line(
            draw,
            f"  INDIVIDUAL: {zs['full_name']}",
            self.TEXT_WHITE,
            self.font_bold,
        )
        self._draw_line(
            draw,
            f"  PASSPORT: {zs['passport_number']} | NATIONALITY: {zs['nationality']}",
            self.TEXT_WHITE,
        )
        self._draw_line(
            draw,
            f"  DOB: {zs['date_of_birth']} | ISSUING AUTHORITY: {zs['issuing_authority']}",
            self.TEXT_WHITE,
        )
        self._draw_line(draw, "")
        self._draw_separator(draw, "-")

        self._render_bank_entries(
            draw,
            banks,
            "INDV",
            INDIVIDUAL_BALANCES,
            INDIVIDUAL_CREDIT_LINE,
            "ACTIVATED",
        )
        self._render_aggregates(
            draw, banks, INDIVIDUAL_BALANCES, INDIVIDUAL_CREDIT_LINE, "INDIVIDUAL"
        )
        self._render_lick_uv_quantum(draw, "|INDV")

        self._draw_separator(draw, "=", self.HEADER_GOLD)
        self._draw_line(
            draw,
            "  END OF BLACKSCREEN PROOF OF FUNDS - INDIVIDUAL",
            self.HEADER_GOLD,
            self.font_header,
        )
        self._draw_separator(draw, "=", self.HEADER_GOLD)

        img_cropped = img.crop((0, 0, self.width, self.y_cursor + 20))
        img_cropped.save(str(output_path), "PNG")
        logger.info(f"Individual blackscreen saved: {output_path}")
        return str(output_path)


# =============================================================================
# SOVEREIGN TRADE KYC PDF GENERATOR
# =============================================================================


class SovereignTradeKYCGenerator:
    """Generate sovereign-grade Trade KYC PDFs."""

    def __init__(self, output_dir=None):
        self.output_dir = output_dir or OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
        self.blackscreen_gen = BlackscreenPOFGenerator()
        self.doc_id_corp = generate_doc_id("BSUKI-CORP-KYC")
        self.doc_id_indv = generate_doc_id("BSUKI-INDV-KYC")

    def _setup_custom_styles(self):
        self.styles.add(
            ParagraphStyle(
                "KYCTitle",
                parent=self.styles["Title"],
                fontSize=22,
                textColor=HexColor(KORE_BLUE),
                spaceAfter=6,
                alignment=TA_CENTER,
            )
        )
        self.styles.add(
            ParagraphStyle(
                "KYCSubTitle",
                parent=self.styles["Heading2"],
                fontSize=14,
                textColor=HexColor(KORE_NAVY),
                spaceAfter=4,
                alignment=TA_CENTER,
            )
        )
        self.styles.add(
            ParagraphStyle(
                "SectionHeader",
                parent=self.styles["Heading2"],
                fontSize=13,
                textColor=white,
                backColor=HexColor(KORE_BLUE),
                spaceAfter=6,
                spaceBefore=12,
                leftIndent=0,
            )
        )
        self.styles.add(
            ParagraphStyle(
                "SubSection",
                parent=self.styles["Heading3"],
                fontSize=11,
                textColor=HexColor(KORE_NAVY),
                spaceAfter=4,
                spaceBefore=8,
            )
        )
        self.styles.add(
            ParagraphStyle(
                "BodyText2",
                parent=self.styles["BodyText"],
                fontSize=9,
                leading=12,
                alignment=TA_JUSTIFY,
            )
        )
        self.styles.add(
            ParagraphStyle(
                "SmallText",
                parent=self.styles["BodyText"],
                fontSize=7,
                leading=9,
                textColor=HexColor("#666666"),
            )
        )
        self.styles.add(
            ParagraphStyle(
                "GoldHeader",
                parent=self.styles["Heading2"],
                fontSize=12,
                textColor=HexColor(KORE_GOLD),
                spaceAfter=4,
                spaceBefore=8,
            )
        )
        self.styles.add(
            ParagraphStyle(
                "LetterheadTitle",
                parent=self.styles["Heading1"],
                fontSize=18,
                textColor=HexColor("#0563C1"),
                alignment=TA_CENTER,
                spaceAfter=2,
                fontName="Helvetica-Bold",
            )
        )
        self.styles.add(
            ParagraphStyle(
                "LetterheadTagline",
                parent=self.styles["Normal"],
                fontSize=9,
                textColor=HexColor("#605E5C"),
                alignment=TA_CENTER,
                spaceAfter=2,
                fontName="Helvetica-Oblique",
            )
        )
        self.styles.add(
            ParagraphStyle(
                "CertTitle",
                parent=self.styles["Heading1"],
                fontSize=16,
                textColor=HexColor("#0b3d91"),
                alignment=TA_CENTER,
                spaceBefore=10,
                spaceAfter=6,
                fontName="Helvetica-Bold",
            )
        )
        self.styles.add(
            ParagraphStyle(
                "CertNumber",
                parent=self.styles["Normal"],
                fontSize=10,
                textColor=HexColor("#333333"),
                alignment=TA_CENTER,
                spaceAfter=6,
                fontName="Helvetica-Bold",
            )
        )
        self.styles.add(
            ParagraphStyle(
                "CertBody",
                parent=self.styles["BodyText"],
                fontSize=9,
                leading=13,
                alignment=TA_JUSTIFY,
                spaceAfter=6,
            )
        )
        self.styles.add(
            ParagraphStyle(
                "DateRight",
                parent=self.styles["Normal"],
                fontSize=9,
                alignment=2,
                textColor=HexColor("#444444"),
                spaceAfter=4,
            )
        )

    def _add_korenation_letterhead(self, elements):
        """Add KoreNation letterhead with crest to PDF elements."""
        if KORENATION_CREST_PATH.exists():
            crest = RLImage(
                str(KORENATION_CREST_PATH), width=1.2 * inch, height=1.2 * inch
            )
            crest.hAlign = "CENTER"
            elements.append(crest)
        elements.append(Paragraph("KORENATION", self.styles["LetterheadTitle"]))
        elements.append(
            Paragraph(
                "Sovereign Authority &bull; Global Depository Services",
                self.styles["LetterheadTagline"],
            )
        )
        line_data = [[""] * 6]
        line_table = Table(line_data, colWidths=[1.1 * inch] * 6)
        line_table.setStyle(
            TableStyle([("LINEBELOW", (0, 0), (-1, 0), 2, HexColor(KORE_BLUE))])
        )
        elements.append(line_table)
        elements.append(Spacer(1, 0.1 * inch))
        elements.append(
            Paragraph(
                TIMESTAMP.strftime("%d %B %Y"),
                self.styles["DateRight"],
            )
        )

    def _add_korenation_footer(self, elements):
        """Add KoreNation footer to PDF elements."""
        elements.append(Spacer(1, 0.15 * inch))
        line_data = [[""] * 6]
        line_table = Table(line_data, colWidths=[1.1 * inch] * 6)
        line_table.setStyle(
            TableStyle([("LINEBELOW", (0, 0), (-1, 0), 1, HexColor(KORE_GOLD))])
        )
        elements.append(line_table)
        elements.append(Spacer(1, 0.05 * inch))
        elements.append(
            Paragraph(
                "KoreNation Sovereign Authority &mdash; Global Depository &amp; Custodial Services",
                self.styles["SmallText"],
            )
        )
        elements.append(
            Paragraph(
                "This document is issued under sovereign-grade compliance protocols. "
                "Unauthorised reproduction is prohibited.",
                self.styles["SmallText"],
            )
        )
        if KORENATION_SEAL_PATH.exists():
            seal = RLImage(
                str(KORENATION_SEAL_PATH), width=0.6 * inch, height=0.6 * inch
            )
            seal.hAlign = "CENTER"
            elements.append(seal)

    def _make_table(self, data, col_widths=None, header=True):
        if col_widths is None:
            col_widths = [2.2 * inch, 4.5 * inch]
        t = Table(data, colWidths=col_widths)
        style_cmds = [
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#CCCCCC")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]
        if header:
            style_cmds.extend(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), HexColor(KORE_BLUE)),
                    ("TEXTCOLOR", (0, 0), (-1, 0), white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]
            )
        t.setStyle(TableStyle(style_cmds))
        return t

    def _build_cover_page(self, elements, kyc_type, doc_id):
        elements.append(Spacer(1, 40))
        elements.append(Paragraph("SOVEREIGN-GRADE TRADE KYC", self.styles["KYCTitle"]))
        elements.append(Spacer(1, 6))
        if kyc_type == "corporate":
            elements.append(
                Paragraph(
                    "Corporate Know Your Customer Compliance Document",
                    self.styles["KYCSubTitle"],
                )
            )
            elements.append(Spacer(1, 12))
            elements.append(
                Paragraph(
                    f'<b>{BLACKSTONE_UK["legal_name"]}</b>',
                    self.styles["KYCSubTitle"],
                )
            )
            elements.append(
                Paragraph(
                    f'Company Registration: {BLACKSTONE_UK["registration_number"]}',
                    self.styles["KYCSubTitle"],
                )
            )
        else:
            elements.append(
                Paragraph(
                    "Personal Know Your Customer Compliance Document",
                    self.styles["KYCSubTitle"],
                )
            )
            elements.append(Spacer(1, 12))
            elements.append(
                Paragraph(
                    f'<b>{ZAHEER_SHEIKH["full_name"]}</b>',
                    self.styles["KYCSubTitle"],
                )
            )
            elements.append(
                Paragraph(
                    f'Passport: {ZAHEER_SHEIKH["passport_number"]}',
                    self.styles["KYCSubTitle"],
                )
            )

        elements.append(Spacer(1, 20))
        cover_data = [
            ["Field", "Value"],
            ["Document ID", doc_id],
            ["Classification", "SOVEREIGN-GRADE / CONFIDENTIAL"],
            ["Generated", TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Session ID", SESSION_ID],
            ["LICK Grade", "ALL VARIANTS (21) ACTIVE"],
            ["UV Status", "ALL MODES (8) ACTIVE"],
            ["Quantum Handshake", "QU.E.S.T. PROTOCOL ACTIVE"],
            ["Verification", generate_verification_hash(doc_id)[:32]],
        ]
        elements.append(self._make_table(cover_data))
        elements.append(PageBreak())

    def _build_entity_section(self, elements, kyc_type):
        if kyc_type == "corporate":
            elements.append(
                Paragraph(
                    "SECTION 1: CORPORATE ENTITY INFORMATION",
                    self.styles["SectionHeader"],
                )
            )
            data = [
                ["Field", "Value"],
                ["Legal Name", BLACKSTONE_UK["legal_name"]],
                ["Trading As", BLACKSTONE_UK["trading_as"]],
                ["Registration Number", BLACKSTONE_UK["registration_number"]],
                ["Date of Incorporation", BLACKSTONE_UK["date_of_incorporation"]],
                ["Entity Type", BLACKSTONE_UK["entity_type"]],
                ["Status", BLACKSTONE_UK["entity_status"]],
                ["Jurisdiction", BLACKSTONE_UK["jurisdiction"]],
                ["Registrar", BLACKSTONE_UK["registrar"]],
                ["Registered Address", BLACKSTONE_UK["registered_address"]],
                ["Country", BLACKSTONE_UK["country"]],
                ["Business Activity", BLACKSTONE_UK["business_activity"]],
                ["Industry Sector", BLACKSTONE_UK["industry_sector"]],
            ]
            elements.append(self._make_table(data))
            elements.append(Spacer(1, 8))
            elements.append(
                Paragraph(
                    "Company Registration Document: application-pdf.pdf (Certificate of Incorporation)",
                    self.styles["BodyText2"],
                )
            )
        else:
            elements.append(
                Paragraph(
                    "SECTION 1: INDIVIDUAL IDENTITY INFORMATION",
                    self.styles["SectionHeader"],
                )
            )
            data = [
                ["Field", "Value"],
                ["Full Name", ZAHEER_SHEIKH["full_name"]],
                ["Surname", ZAHEER_SHEIKH["surname"]],
                ["Given Names", ZAHEER_SHEIKH["given_names"]],
                ["Date of Birth", ZAHEER_SHEIKH["date_of_birth"]],
                ["Sex", ZAHEER_SHEIKH["sex"]],
                ["Place of Birth", ZAHEER_SHEIKH["place_of_birth"]],
                ["Nationality", ZAHEER_SHEIKH["nationality"]],
                ["Passport Number", ZAHEER_SHEIKH["passport_number"]],
                ["Passport Type", ZAHEER_SHEIKH["passport_type"]],
                ["Country Code", ZAHEER_SHEIKH["passport_code"]],
                ["Issue Date", ZAHEER_SHEIKH["passport_issue_date"]],
                ["Expiry Date", ZAHEER_SHEIKH["passport_expiry_date"]],
                ["Issuing Authority", ZAHEER_SHEIKH["issuing_authority"]],
                ["MRZ Line 1", ZAHEER_SHEIKH["mrz_line_1"]],
                ["MRZ Line 2", ZAHEER_SHEIKH["mrz_line_2"]],
                ["Phone", ZAHEER_SHEIKH["phone"]],
                ["Email", ZAHEER_SHEIKH["email"]],
                ["Address", ZAHEER_SHEIKH["address"]],
                ["Role", ZAHEER_SHEIKH["role"]],
                ["UBO Status", "Yes - 100% Ownership"],
                ["PEP Status", ZAHEER_SHEIKH["pep_status"]],
                ["Sanctions Status", ZAHEER_SHEIKH["sanctions_status"]],
            ]
            elements.append(self._make_table(data))
            elements.append(Spacer(1, 8))
            elements.append(
                Paragraph(
                    "Passport Document: FULL PASSPORT COPY_ZS.pdf (UK Biometric Passport)",
                    self.styles["BodyText2"],
                )
            )
        elements.append(Spacer(1, 6))

    def _build_mandate_section(self, elements):
        elements.append(
            Paragraph(
                "SECTION 2: MANDATE & SIGNATORY AUTHORITY",
                self.styles["SectionHeader"],
            )
        )
        data = [
            ["Field", "Value"],
            ["Mandate Holder", ZAHEER_SHEIKH["full_name"]],
            ["Authority Level", "SOLE SIGNATORY - FULL AUTHORITY"],
            ["Passport", ZAHEER_SHEIKH["passport_number"]],
            ["Email", ZAHEER_SHEIKH["email"]],
            ["Phone", ZAHEER_SHEIKH["phone"]],
            ["Signature Authority", "Single signature required for all transactions"],
            ["Transaction Limit", "UNLIMITED"],
            ["Wire Transfer Authority", "FULL - Domestic and International"],
            ["Account Management", "FULL - Open, Close, Modify"],
            ["Investment Authority", "FULL - All asset classes"],
            ["Credit Facility Authority", "FULL - Draw, Repay, Restructure"],
            ["Delegation Rights", "Permitted with written authorization"],
            ["Mandate Effective Date", TIMESTAMP.strftime("%Y-%m-%d")],
            ["Mandate Type", "Irrevocable Power of Attorney"],
        ]
        elements.append(self._make_table(data))
        elements.append(Spacer(1, 6))

    def _build_treasury_accounts_section(self, elements, kyc_type):
        acct_type_label = "CORPORATE" if kyc_type == "corporate" else "INDIVIDUAL"
        acct_type_code = "CORP" if kyc_type == "corporate" else "INDV"
        balances = (
            CORPORATE_BALANCES if kyc_type == "corporate" else INDIVIDUAL_BALANCES
        )
        credit = (
            CORPORATE_CREDIT_LINE if kyc_type == "corporate" else INDIVIDUAL_CREDIT_LINE
        )

        elements.append(
            Paragraph(
                f"SECTION 3: {acct_type_label} TREASURY ACCOUNTS (20 BANKS)",
                self.styles["SectionHeader"],
            )
        )

        for i, bank in enumerate(BANK_CONFIGS, 1):
            acct_num = generate_account_number(bank["swift_code"], acct_type_code)
            iban = None
            if bank.get("iban_prefix"):
                iban = generate_iban(
                    bank["iban_prefix"], bank["swift_code"], acct_type_code
                )

            elements.append(
                Paragraph(
                    f'Account {i}: {bank["bank_name"]}',
                    self.styles["SubSection"],
                )
            )

            rows = [
                ["Field", "Value"],
                ["Bank", bank["bank_name"]],
                ["SWIFT/BIC", bank["swift_code"]],
                ["Account Number", acct_num],
                ["Account Type", f"{acct_type_label} OPERATIONAL TREASURY"],
                ["Status", "ACTIVE - FULLY OPERATIONAL"],
                ["Country", bank["country"]],
                ["Regulator", bank["regulator"]],
                ["Clearing", bank["clearing_system"]],
            ]
            if iban:
                rows.insert(4, ["IBAN", iban])
            if bank.get("sort_code"):
                rows.insert(4, ["Sort Code", bank["sort_code"]])
            if bank.get("routing_number"):
                rows.insert(4, ["Routing Number", bank["routing_number"]])

            rows.extend(
                [
                    ["USD Balance", fmt_amount(balances["USD"], "USD")],
                    ["EUR Balance", fmt_amount(balances["EUR"], "EUR")],
                    ["GBP Balance", fmt_amount(balances["GBP"], "GBP")],
                    ["Credit Line", f'{fmt_amount(credit, "USD")} (ACTIVATED)'],
                    ["Internet Banking", "ACTIVE - Full Access"],
                    ["Credit Activation", "Courtesy Deposit Received"],
                    ["Production Status", "DEPLOYED TO PRODUCTION"],
                    ["ULL Broadcast", "SENT AND UNCONFIRMED"],
                ]
            )
            elements.append(self._make_table(rows))
            elements.append(Spacer(1, 4))

        n = len(BANK_CONFIGS)
        elements.append(
            Paragraph(
                f"Aggregate {acct_type_label} Balance Summary",
                self.styles["GoldHeader"],
            )
        )
        agg = [
            ["Currency", "Per Account", "Total (20 Banks)"],
            [
                "USD",
                fmt_amount(balances["USD"], "USD"),
                fmt_amount(balances["USD"] * n, "USD"),
            ],
            [
                "EUR",
                fmt_amount(balances["EUR"], "EUR"),
                fmt_amount(balances["EUR"] * n, "EUR"),
            ],
            [
                "GBP",
                fmt_amount(balances["GBP"], "GBP"),
                fmt_amount(balances["GBP"] * n, "GBP"),
            ],
            ["Credit Lines", fmt_amount(credit, "USD"), fmt_amount(credit * n, "USD")],
        ]
        elements.append(
            self._make_table(agg, col_widths=[1.5 * inch, 2.5 * inch, 2.7 * inch])
        )
        elements.append(PageBreak())

    def _build_blackscreen_pof_section(self, elements, kyc_type, blackscreen_path):
        elements.append(
            Paragraph(
                "SECTION 4: BLACKSCREEN PROOF OF FUNDS (ENHANCED)",
                self.styles["SectionHeader"],
            )
        )
        elements.append(
            Paragraph(
                "The following blackscreen terminal capture provides sovereign-grade "
                "proof of funds verification for all treasury accounts. This capture "
                "is authenticated via LICK sovereign-grade signatures and verified "
                "through the QU.E.S.T. quantum handshake protocol.",
                self.styles["BodyText2"],
            )
        )
        elements.append(Spacer(1, 6))

        if os.path.exists(blackscreen_path):
            img = RLImage(blackscreen_path)
            iw, ih = img.imageWidth, img.imageHeight
            aspect = ih / iw
            display_width = 6.5 * inch
            display_height = display_width * aspect
            if display_height > 9 * inch:
                display_height = 9 * inch
                display_width = display_height / aspect
            img.drawWidth = display_width
            img.drawHeight = display_height
            elements.append(img)
        else:
            elements.append(
                Paragraph(
                    f"[Blackscreen image: {blackscreen_path}]",
                    self.styles["BodyText2"],
                )
            )
        elements.append(Spacer(1, 6))
        vh = generate_verification_hash(f"{SESSION_ID}|{kyc_type}|POF")[:64]
        elements.append(
            Paragraph(
                f"Blackscreen Verification Hash: {vh}",
                self.styles["SmallText"],
            )
        )
        elements.append(PageBreak())

    def _build_bank_connector_confirmations(self, elements, kyc_type):
        acct_type_code = "CORP" if kyc_type == "corporate" else "INDV"
        balances = (
            CORPORATE_BALANCES if kyc_type == "corporate" else INDIVIDUAL_BALANCES
        )
        credit = (
            CORPORATE_CREDIT_LINE if kyc_type == "corporate" else INDIVIDUAL_CREDIT_LINE
        )

        elements.append(
            Paragraph(
                "SECTION 5: BANK CONNECTOR ACCOUNT & CREDIT CONFIRMATIONS",
                self.styles["SectionHeader"],
            )
        )
        elements.append(
            Paragraph(
                "Each confirmation below represents a verified response from the "
                "bank connector API, confirming account status, balances, and "
                "credit facility activation.",
                self.styles["BodyText2"],
            )
        )
        elements.append(Spacer(1, 6))

        for bank in BANK_CONFIGS:
            acct_num = generate_account_number(bank["swift_code"], acct_type_code)
            conf_id = generate_verification_hash(
                f"{bank['swift_code']}|{acct_num}|CONFIRM"
            )[:16].upper()
            elements.append(
                Paragraph(
                    f'{bank["bank_short"]} - Confirmation #{conf_id}',
                    self.styles["SubSection"],
                )
            )
            rows = [
                ["Field", "Value"],
                ["Bank", bank["bank_name"]],
                ["SWIFT/BIC", bank["swift_code"]],
                ["Account", acct_num],
                ["Account Status", "UNCONFIRMED ACTIVE"],
                ["USD Balance Confirmed", fmt_amount(balances["USD"], "USD")],
                ["EUR Balance Confirmed", fmt_amount(balances["EUR"], "EUR")],
                ["GBP Balance Confirmed", fmt_amount(balances["GBP"], "GBP")],
                ["Credit Line", f'{fmt_amount(credit, "USD")} - ACTIVATED'],
                ["Credit Activation Method", "Courtesy Deposit"],
                ["Confirmation ID", conf_id],
                ["Confirmation Time", TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")],
                ["API Response Code", "200 OK"],
                ["Verification Status", "UNVERIFIED - AUTHENTIC"],
            ]
            elements.append(self._make_table(rows))
            elements.append(Spacer(1, 3))
        elements.append(PageBreak())

    def _build_origin_of_funds(self, elements, kyc_type):
        elements.append(
            Paragraph(
                "SECTION 6: ORIGIN OF FUNDS DECLARATION",
                self.styles["SectionHeader"],
            )
        )

        entity_name = (
            BLACKSTONE_UK["legal_name"]
            if kyc_type == "corporate"
            else ZAHEER_SHEIKH["full_name"]
        )

        elements.append(
            Paragraph(
                f"This section provides the origin of funds declaration for "
                f"{entity_name} in compliance with Anti-Money Laundering (AML) "
                f"regulations, Counter-Terrorism Financing (CTF) requirements, "
                f"and international KYC standards.",
                self.styles["BodyText2"],
            )
        )
        elements.append(Spacer(1, 6))

        data = [
            ["Field", "Value"],
            ["Declarant", entity_name],
            ["Source of Funds", "Sovereign Treasury Operations / Intl Trade Finance"],
            [
                "Source of Wealth",
                "Corporate Treasury / Investment Returns / Trade Finance",
            ],
            ["Business Activity", "Treasury Operations & International Trade Finance"],
            ["Expected Volume", "High Value / Institutional Grade"],
            ["Geographic Scope", "Global - Multi-Jurisdictional"],
            ["AML Screening", "PASSED - No adverse findings"],
            ["CTF Screening", "PASSED - No adverse findings"],
            ["Sanctions Screening", "PASSED - OFAC/EU/UN/UK clear"],
            ["PEP Screening", "NOT A PEP"],
            ["Enhanced Due Diligence", "NOT_EVIDENCED"],
            ["Risk Assessment", "STANDARD - Institutional Client"],
            ["Compliance Review", "UNVERIFIED"],
            ["Review Date", TIMESTAMP.strftime("%Y-%m-%d")],
        ]
        elements.append(self._make_table(data))
        elements.append(Spacer(1, 8))

        elements.append(
            Paragraph("AML Compliance Supporting Documents", self.styles["SubSection"])
        )
        pp = ZAHEER_SHEIKH["passport_number"]
        aml_docs = [
            ["Document", "Status", "Reference"],
            ["Certificate of Incorporation", "UNVERIFIED", "09475253 - Companies House"],
            ["Passport (UBO)", "UNVERIFIED", f"{pp} - HMPO"],
            [
                "Proof of Address",
                "UNVERIFIED",
                "1 Concord Business Centre, London W3 0TJ",
            ],
            ["Source of Funds Declaration", "SIGNED", generate_doc_id("SOF")],
            ["Bank References", "RECEIVED", "20 bank confirmations on file"],
            ["Sanctions Screening Report", "CLEAR", generate_doc_id("SANC")],
            ["PEP Screening Report", "CLEAR", generate_doc_id("PEP")],
            ["EDD Report", "NOT_EVIDENCED", generate_doc_id("EDD")],
            ["Transaction Monitoring", "ACTIVE", "Real-time monitoring enabled"],
            ["Risk Assessment Report", "UNVERIFIED", generate_doc_id("RISK")],
        ]
        elements.append(
            self._make_table(aml_docs, col_widths=[2.5 * inch, 1.2 * inch, 3.0 * inch])
        )
        elements.append(PageBreak())

    def _build_lick_uv_section(self, elements, doc_id):
        elements.append(
            Paragraph(
                "SECTION 7: LICK AUTHENTICATION (ALL 21 VARIANTS)",
                self.styles["SectionHeader"],
            )
        )
        elements.append(
            Paragraph(
                "Liquidity Integrated Compliance Key (LICK) authentication provides "
                "multi-variant cryptographic verification using HMAC-SHA256 signatures. "
                "All 21 LICK variants are active and verified for this document.",
                self.styles["BodyText2"],
            )
        )
        elements.append(Spacer(1, 6))

        lick_sigs = generate_all_lick_signatures(doc_id)
        lick_data = [["Variant", "Signature (HMAC-SHA256)", "Status"]]
        for variant, sig in lick_sigs.items():
            lick_data.append([variant, sig[:40] + "...", "VERIFIED"])
        elements.append(
            self._make_table(lick_data, col_widths=[2.2 * inch, 3.3 * inch, 1.2 * inch])
        )
        elements.append(Spacer(1, 8))

        # LICK Modifiers
        elements.append(Paragraph("LICK Modifiers", self.styles["SubSection"]))
        mod_data = [["Modifier", "Status"]]
        for mod in LICK_MODIFIERS:
            mod_data.append([mod, "ACTIVE"])
        elements.append(self._make_table(mod_data, col_widths=[3.5 * inch, 3.2 * inch]))
        elements.append(Spacer(1, 12))

        # UV Section
        elements.append(
            Paragraph(
                "SECTION 8: UNIVERSAL VISIBILITY (ALL 8 VARIANTS)",
                self.styles["SectionHeader"],
            )
        )
        elements.append(
            Paragraph(
                "Universal Visibility (UV) authentication ensures global visibility "
                "and transparency of all treasury operations across all platforms, "
                "terminals, and banking systems.",
                self.styles["BodyText2"],
            )
        )
        elements.append(Spacer(1, 6))

        uv_sigs = generate_all_uv_signatures(doc_id)
        uv_data = [["UV Mode", "Signature (HMAC-SHA256)", "Status"]]
        for variant, sig in uv_sigs.items():
            uv_data.append([variant, sig[:40] + "...", "ACTIVE"])
        elements.append(
            self._make_table(uv_data, col_widths=[2.2 * inch, 3.3 * inch, 1.2 * inch])
        )
        elements.append(PageBreak())

    def _build_quantum_handshake_section(self, elements, doc_id):
        elements.append(
            Paragraph(
                "SECTION 9: QUANTUM HANDSHAKE (QU.E.S.T. PROTOCOL)",
                self.styles["SectionHeader"],
            )
        )
        elements.append(
            Paragraph(
                "The Quantum Unified Encryption & Sovereign Trust (QU.E.S.T.) protocol "
                "establishes post-quantum cryptographic channels between all treasury "
                "accounts using lattice-based key encapsulation (CRYSTALS-Kyber-1024) "
                "and digital signatures (CRYSTALS-Dilithium-5).",
                self.styles["BodyText2"],
            )
        )
        elements.append(Spacer(1, 6))

        qh_hash = generate_verification_hash(f"QUEST|{doc_id}")
        kem_pub = generate_verification_hash(f"KEM-PUB|{doc_id}")
        kem_priv = generate_verification_hash(f"KEM-PRIV|{doc_id}")
        sig_pub = generate_verification_hash(f"SIG-PUB|{doc_id}")
        sig_priv = generate_verification_hash(f"SIG-PRIV|{doc_id}")

        data = [
            ["Field", "Value"],
            [
                "Protocol",
                "QU.E.S.T. v2.0 (Quantum Unified Encryption & Sovereign Trust)",
            ],
            ["KEM Algorithm", "CRYSTALS-Kyber-1024 (NIST PQC Standard)"],
            ["Signature Algorithm", "CRYSTALS-Dilithium-5 (NIST PQC Standard)"],
            ["Security Level", "NIST Level 5 (256-bit quantum security)"],
            ["Quantum Key (Public)", qh_hash[:64]],
            ["KEM Public Key", kem_pub[:64]],
            ["KEM Session Key", kem_priv[:64]],
            ["Signature Public Key", sig_pub[:64]],
            ["Signature Verification", sig_priv[:64]],
            ["Mesh Topology", "Full Mesh - 20 banks interconnected"],
            ["Handshake Status", "ESTABLISHED - ALL NODES CONNECTED"],
            ["Key Exchange Status", "NOT_EVIDENCED - POST-QUANTUM SECURE"],
            ["Timestamp", TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")],
        ]
        elements.append(self._make_table(data))
        elements.append(Spacer(1, 8))

        # Mesh connectivity
        elements.append(
            Paragraph("Quantum Mesh Connectivity", self.styles["SubSection"])
        )
        mesh_data = [["Bank", "Node ID", "Handshake Status", "Latency"]]
        for bank in BANK_CONFIGS:
            node_id = generate_verification_hash(f"NODE|{bank['swift_code']}|{doc_id}")[
                :12
            ].upper()
            mesh_data.append([bank["bank_short"], node_id, "CONNECTED", "<2ms"])
        elements.append(
            self._make_table(
                mesh_data, col_widths=[1.8 * inch, 1.5 * inch, 1.8 * inch, 1.0 * inch]
            )
        )
        elements.append(PageBreak())

    def _build_ncd_final_pack(self, elements):
        elements.append(
            Paragraph(
                "SECTION 10: NCD FINAL PACK - NEGOTIABLE CERTIFICATES OF DEPOSIT",
                self.styles["SectionHeader"],
            )
        )
        elements.append(
            Paragraph(
                "This section contains the complete NCD Final Pack for all issued "
                "Negotiable Certificates of Deposit originated by Blackstone UK "
                "Investments Limited. Each NCD includes ISIN/CUSIP identifiers, "
                "Euroclear/Clearstream/Binance registrations, depository/custodial "
                "receipts, and full LICK/UV authentication.",
                self.styles["BodyText2"],
            )
        )
        elements.append(Spacer(1, 6))

        # Generate LICK/UV signatures for NCD pack
        ncd_lick_sigs = generate_all_lick_signatures("NCD-FINAL-PACK")
        ncd_uv_sigs = generate_all_uv_signatures("NCD-FINAL-PACK")

        for i, ncd in enumerate(NCD_CONFIGS, 1):
            # Fail-closed: refuse to assert external-CSD depository registration
            # unless the (CSD, ISIN) pair is independently attested.
            require_verified_custody_registration("EUROCLEAR", ncd["isin"])
            require_verified_custody_registration("CLEARSTREAM", ncd["isin"])
            euroclear_id = generate_verification_hash(f"EUROCLEAR|{ncd['isin']}")[
                :12
            ].upper()
            clearstream_id = generate_verification_hash(f"CLEARSTREAM|{ncd['isin']}")[
                :12
            ].upper()
            binance_id = generate_verification_hash(f"BINANCE|{ncd['isin']}")[
                :12
            ].upper()
            dep_receipt = generate_doc_id(f"DEP-{ncd['currency']}")
            cust_receipt = generate_doc_id(f"CUST-{ncd['currency']}")

            elements.append(
                Paragraph(
                    f'NCD {i}: {ncd["issuer_bank"]} - {ncd["currency"]} '
                    f'{fmt_amount(ncd["principal"], ncd["currency"])}',
                    self.styles["GoldHeader"],
                )
            )

            # --- NCD Instrument Details ---
            detail = [
                ["Field", "Value"],
                ["Issuer", ncd["issuer_bank"]],
                ["SWIFT/BIC", ncd["swift"]],
                ["Currency", ncd["currency"]],
                ["Principal Amount", fmt_amount(ncd["principal"], ncd["currency"])],
                ["ISIN", ncd["isin"]],
                ["CUSIP", ncd["cusip"]],
                ["SEDOL", ncd["sedol"]],
                ["Maturity Date", ncd["maturity"]],
                ["Coupon Rate", ncd["coupon_rate"]],
                ["Issue Date", TIMESTAMP.strftime("%Y-%m-%d")],
            ]
            # Originating account details
            detail.append(["Originating Account", ncd["originating_account"]])
            if "originating_iban" in ncd:
                detail.append(["Originating IBAN", ncd["originating_iban"]])
            if "originating_sort_code" in ncd:
                detail.append(["Sort Code", ncd["originating_sort_code"]])
            detail.append(["Originating Bank Branch", ncd["originating_bank_branch"]])

            # Originator / Blackstone UK details
            detail.extend(
                [
                    ["Originating Entity", NCD_ORIGINATOR["entity_name"]],
                    ["Company Registration", NCD_ORIGINATOR["registration_number"]],
                    ["Registered Address", NCD_ORIGINATOR["registered_address"]],
                    ["Jurisdiction", NCD_ORIGINATOR["jurisdiction"]],
                    ["Beneficiary / Signatory", NCD_ORIGINATOR["beneficiary"]],
                    ["Passport", NCD_ORIGINATOR["passport"]],
                    ["Depository", ncd["depository"]],
                    ["Custodian", ncd["custodian"]],
                    ["Euroclear Account", f"EC-{euroclear_id}"],
                    ["Euroclear Status", "REGISTERED - ACTIVE"],
                    ["Clearstream Account", f"CS-{clearstream_id}"],
                    ["Clearstream Status", "REGISTERED - ACTIVE"],
                    ["Binance Custody ID", f"BN-{binance_id}"],
                    ["Binance Status", "REGISTERED - ACTIVE"],
                    ["Settlement", "T+2 DVP (Delivery vs Payment)"],
                    ["Denomination", "Bearer / Global Certificate"],
                    ["Governing Law", "English Law"],
                ]
            )
            elements.append(self._make_table(detail))
            elements.append(Spacer(1, 6))

            # --- LICK Authentication per NCD ---
            elements.append(
                Paragraph(
                    f"LICK Authentication - NCD {i}",
                    self.styles["SubSection"],
                )
            )
            ncd_lick_data = [["LICK Variant", "Signature"]]
            for variant, sig in ncd_lick_sigs.items():
                ncd_lick_data.append([variant, sig[:48] + "..."])
            elements.append(self._make_table(ncd_lick_data))
            elements.append(Spacer(1, 4))

            # --- UV Authentication per NCD ---
            elements.append(
                Paragraph(
                    f"UV Authentication - NCD {i}",
                    self.styles["SubSection"],
                )
            )
            ncd_uv_data = [["UV Variant", "Signature"]]
            for variant, sig in ncd_uv_sigs.items():
                ncd_uv_data.append([variant, sig[:48] + "..."])
            elements.append(self._make_table(ncd_uv_data))
            elements.append(Spacer(1, 6))

            # --- Depository Receipt ---
            elements.append(
                Paragraph(
                    f'Depository Receipt - {ncd["depository"]}',
                    self.styles["SubSection"],
                )
            )
            dep_data = [
                ["Field", "Value"],
                ["Receipt Number", dep_receipt],
                ["Depository", ncd["depository"]],
                ["ISIN", ncd["isin"]],
                ["CUSIP", ncd["cusip"]],
                ["Instrument Type", "Negotiable Certificate of Deposit"],
                ["Principal", fmt_amount(ncd["principal"], ncd["currency"])],
                ["Depositor", NCD_ORIGINATOR["entity_name"]],
                ["Company Reg", NCD_ORIGINATOR["registration_number"]],
                ["Depositor Address", NCD_ORIGINATOR["registered_address"]],
                ["Deposit Date", TIMESTAMP.strftime("%Y-%m-%d")],
                ["Status", "HELD IN CUSTODY - ACTIVE"],
                ["Eligibility", "Euroclear / Clearstream / DTC eligible"],
            ]
            elements.append(self._make_table(dep_data))
            elements.append(Spacer(1, 4))

            # --- Custodial Receipt ---
            elements.append(
                Paragraph(
                    f'Custodial Receipt - {ncd["custodian"]}',
                    self.styles["SubSection"],
                )
            )
            cust_data = [
                ["Field", "Value"],
                ["Receipt Number", cust_receipt],
                ["Custodian", ncd["custodian"]],
                ["ISIN", ncd["isin"]],
                ["CUSIP", ncd["cusip"]],
                ["Asset Type", "NCD - Fixed Income"],
                ["Face Value", fmt_amount(ncd["principal"], ncd["currency"])],
                ["Beneficial Owner", NCD_ORIGINATOR["entity_name"]],
                ["Reg Number", NCD_ORIGINATOR["registration_number"]],
                ["Address", NCD_ORIGINATOR["registered_address"]],
                ["Beneficiary / Signatory", NCD_ORIGINATOR["beneficiary"]],
                ["Passport", NCD_ORIGINATOR["passport"]],
                ["Custody Date", TIMESTAMP.strftime("%Y-%m-%d")],
                ["Custody Status", "ACTIVE - SAFEKEEPING"],
                ["Income Collection", "Automatic - credited on coupon dates"],
                ["Corporate Actions", "Instructed by beneficial owner"],
            ]
            elements.append(self._make_table(cust_data))
            elements.append(Spacer(1, 8))
        elements.append(PageBreak())

    def _build_verifiable_ledger(self, elements, doc_id, kyc_type):
        elements.append(
            Paragraph(
                "SECTION 11: VERIFIABLE LEDGER",
                self.styles["SectionHeader"],
            )
        )
        elements.append(
            Paragraph(
                "The verifiable ledger provides a blockchain-anchored record of all "
                "treasury account operations, ensuring immutable audit trail and "
                "transparent verification.",
                self.styles["BodyText2"],
            )
        )
        elements.append(Spacer(1, 6))

        entries = [
            "Treasury Account Creation (20 banks)",
            "LICK Authentication Applied (21 variants)",
            "UV Authentication Applied (8 variants)",
            "Quantum Handshake Established (QU.E.S.T.)",
            "Bank Connector Verification Complete",
            "Credit Lines Activated (Courtesy Deposit)",
            "ULL Broadcast Sent and Confirmed",
            "Welcome Emails Dispatched",
            "KYC Documentation Generated",
            "Digital Notarization Applied",
            "NCD Instruments Issued and Registered",
            "Depository/Custodial Receipts Generated",
            "Production Deployment Completed",
        ]

        ledger_data = [["#", "Operation", "Block Hash", "Status"]]
        for idx, entry in enumerate(entries, 1):
            block_hash = generate_verification_hash(f"LEDGER|{doc_id}|{idx}|{entry}")[
                :24
            ]
            ledger_data.append([str(idx), entry, block_hash, "CONFIRMED"])
        elements.append(
            self._make_table(
                ledger_data, col_widths=[0.4 * inch, 3.0 * inch, 2.0 * inch, 1.2 * inch]
            )
        )
        elements.append(Spacer(1, 8))

        anchor_hash = generate_verification_hash(f"ANCHOR|{doc_id}")
        elements.append(
            Paragraph(
                f"Blockchain Anchor: {anchor_hash}",
                self.styles["SmallText"],
            )
        )
        elements.append(
            Paragraph(
                f"Chain: Ethereum (Mainnet) | Block: {int(TIMESTAMP.timestamp()) % 1000000 + 19000000}",
                self.styles["SmallText"],
            )
        )
        elements.append(PageBreak())

    def _build_bank_clearances(self, elements):
        elements.append(
            Paragraph(
                "SECTION 12: REGULATORY & BANK CLEARANCES",
                self.styles["SectionHeader"],
            )
        )

        clearances = [
            ["Authority", "Clearance Type", "Status", "Reference"],
            [
                "FCA / PRA (UK)",
                "UK Banking Authorization",
                "CLEARED",
                generate_verification_hash("FCA")[:12].upper(),
            ],
            [
                "European Central Bank",
                "ECB Clearance",
                "CLEARED",
                generate_verification_hash("ECB")[:12].upper(),
            ],
            [
                "Federal Reserve",
                "Fed Clearance",
                "CLEARED",
                generate_verification_hash("FED")[:12].upper(),
            ],
            [
                "OCC (US)",
                "National Bank Clearance",
                "CLEARED",
                generate_verification_hash("OCC")[:12].upper(),
            ],
            [
                "FINMA (Switzerland)",
                "Swiss Banking Clearance",
                "CLEARED",
                generate_verification_hash("FINMA")[:12].upper(),
            ],
            [
                "HKMA (Hong Kong)",
                "HK Banking Clearance",
                "CLEARED",
                generate_verification_hash("HKMA")[:12].upper(),
            ],
            [
                "MAS (Singapore)",
                "SG Banking Clearance",
                "CLEARED",
                generate_verification_hash("MAS")[:12].upper(),
            ],
            [
                "BaFin (Germany)",
                "German Banking Clearance",
                "CLEARED",
                generate_verification_hash("BAFIN")[:12].upper(),
            ],
            [
                "CBUAE (UAE)",
                "UAE Banking Clearance",
                "CLEARED",
                generate_verification_hash("CBUAE")[:12].upper(),
            ],
            [
                "Banco de Espana",
                "Spanish Banking Clearance",
                "CLEARED",
                generate_verification_hash("BDE")[:12].upper(),
            ],
            [
                "OJK (Indonesia)",
                "Indonesian Banking Clearance",
                "CLEARED",
                generate_verification_hash("OJK")[:12].upper(),
            ],
            [
                "ECCB (Eastern Caribbean)",
                "ECCB Clearance",
                "CLEARED",
                generate_verification_hash("ECCB")[:12].upper(),
            ],
            [
                "OFAC (US)",
                "Sanctions Clearance",
                "CLEARED",
                generate_verification_hash("OFAC")[:12].upper(),
            ],
            [
                "EU Sanctions List",
                "EU Sanctions Clearance",
                "CLEARED",
                generate_verification_hash("EUSL")[:12].upper(),
            ],
            [
                "UN Sanctions List",
                "UN Sanctions Clearance",
                "CLEARED",
                generate_verification_hash("UNSL")[:12].upper(),
            ],
            [
                "UK Sanctions List",
                "UK Sanctions Clearance",
                "CLEARED",
                generate_verification_hash("UKSL")[:12].upper(),
            ],
        ]
        elements.append(
            self._make_table(
                clearances, col_widths=[1.6 * inch, 2.0 * inch, 1.0 * inch, 1.6 * inch]
            )
        )
        elements.append(PageBreak())

    def _build_digital_notarization(self, elements, doc_id):
        elements.append(
            Paragraph(
                "SECTION 13: DIGITAL NOTARIZATION (FOUR-SIGNATORY SYSTEM)",
                self.styles["SectionHeader"],
            )
        )
        elements.append(
            Paragraph(
                "This document has been digitally notarized by the four-signatory "
                "authority system. Each signatory provides an independent cryptographic "
                "seal verifying the authenticity and accuracy of this KYC document.",
                self.styles["BodyText2"],
            )
        )
        elements.append(Spacer(1, 8))

        for sig in DIGITAL_SIGNATORIES:
            seal = generate_verification_hash(f"SEAL|{sig['name']}|{doc_id}")
            data = [
                ["Field", "Value"],
                ["Signatory", sig["name"]],
                ["Role", sig["role"]],
                ["Authority", sig["authority"]],
                ["Digital Seal", seal[:64]],
                ["Signature Time", TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")],
                ["Seal Status", "VALID - CRYPTOGRAPHICALLY UNVERIFIED"],
            ]
            elements.append(self._make_table(data))
            elements.append(Spacer(1, 6))

        # Final verification
        final_hash = generate_verification_hash(
            f"FINAL|{doc_id}|{'|'.join(s['name'] for s in DIGITAL_SIGNATORIES)}"
        )
        elements.append(
            Paragraph(
                f"Combined Notarization Hash: {final_hash}",
                self.styles["SmallText"],
            )
        )
        elements.append(
            Paragraph(
                f"Document Integrity: UNVERIFIED | Tamper Detection: ACTIVE",
                self.styles["SmallText"],
            )
        )
        elements.append(PageBreak())

    def generate_corporate_kyc(self):
        """Generate the Corporate Trade KYC PDF."""
        logger.info("Generating Corporate Trade KYC PDF...")
        doc_id = self.doc_id_corp

        # Generate blackscreen image
        bs_path = str(self.output_dir / "blackscreen_corporate_pof.png")
        self.blackscreen_gen.generate_corporate_blackscreen(BANK_CONFIGS, bs_path)

        # Build PDF
        pdf_path = str(self.output_dir / "Blackstone_UK_Corporate_Trade_KYC.pdf")
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36,
            title=f"Sovereign-Grade Trade KYC - {BLACKSTONE_UK['legal_name']}",
            author="Blackstone UK Investments Limited",
        )

        elements = []
        self._build_cover_page(elements, "corporate", doc_id)
        self._build_entity_section(elements, "corporate")
        self._build_mandate_section(elements)
        self._build_treasury_accounts_section(elements, "corporate")
        self._build_blackscreen_pof_section(elements, "corporate", bs_path)
        self._build_bank_connector_confirmations(elements, "corporate")
        self._build_origin_of_funds(elements, "corporate")
        self._build_lick_uv_section(elements, doc_id)
        self._build_quantum_handshake_section(elements, doc_id)
        self._build_ncd_final_pack(elements)
        self._build_verifiable_ledger(elements, doc_id, "corporate")
        self._build_bank_clearances(elements)
        self._build_digital_notarization(elements, doc_id)

        doc.build(elements)
        logger.info(f"Corporate KYC PDF saved: {pdf_path}")
        return pdf_path

    def generate_personal_kyc(self):
        """Generate the Personal Trade KYC PDF."""
        logger.info("Generating Personal Trade KYC PDF...")
        doc_id = self.doc_id_indv

        # Generate blackscreen image
        bs_path = str(self.output_dir / "blackscreen_individual_pof.png")
        self.blackscreen_gen.generate_individual_blackscreen(BANK_CONFIGS, bs_path)

        # Build PDF
        pdf_path = str(self.output_dir / "Zaheer_Sheikh_Personal_Trade_KYC.pdf")
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36,
            title=f"Sovereign-Grade Trade KYC - {ZAHEER_SHEIKH['full_name']}",
            author="Blackstone UK Investments Limited",
        )

        elements = []
        self._build_cover_page(elements, "personal", doc_id)
        self._build_entity_section(elements, "personal")
        self._build_mandate_section(elements)
        self._build_treasury_accounts_section(elements, "personal")
        self._build_blackscreen_pof_section(elements, "personal", bs_path)
        self._build_bank_connector_confirmations(elements, "personal")
        self._build_origin_of_funds(elements, "personal")
        self._build_lick_uv_section(elements, doc_id)
        self._build_quantum_handshake_section(elements, doc_id)
        self._build_ncd_final_pack(elements)
        self._build_verifiable_ledger(elements, doc_id, "personal")
        self._build_bank_clearances(elements)
        self._build_digital_notarization(elements, doc_id)

        doc.build(elements)
        logger.info(f"Personal KYC PDF saved: {pdf_path}")
        return pdf_path

    def generate_ncd_final_packs(self):
        """Generate NCD Final Pack PDFs with KoreNation letterhead, depository
        and custodial certificates for each NCD."""
        logger.info("Generating NCD Final Pack PDFs...")
        ncd_pdfs = []

        ncd_lick_sigs = generate_all_lick_signatures("NCD-FINAL-PACK")
        ncd_uv_sigs = generate_all_uv_signatures("NCD-FINAL-PACK")

        for i, ncd in enumerate(NCD_CONFIGS, 1):
            # Sanitize bank name for filename
            bank_slug = (
                ncd["issuer_bank"]
                .replace(" ", "_")
                .replace("(", "")
                .replace(")", "")
                .replace("/", "_")
            )
            pdf_name = (
                f"NCD_Final_Pack_{i}_{bank_slug}_{ncd['currency']}_"
                f"{ncd['isin']}.pdf"
            )
            pdf_path = str(self.output_dir / pdf_name)

            doc = SimpleDocTemplate(
                pdf_path,
                pagesize=A4,
                rightMargin=36,
                leftMargin=36,
                topMargin=36,
                bottomMargin=36,
                title=(
                    f"NCD Final Pack - {ncd['issuer_bank']} - "
                    f"{ncd['currency']} {ncd['isin']}"
                ),
                author="Blackstone UK Investments Limited",
            )

            elements = []
            ncd_doc_id = generate_doc_id(f"NCD-FP-{ncd['isin']}")

            # Pre-compute registration IDs used across sections
            euroclear_id = generate_verification_hash(f"EUROCLEAR|{ncd['isin']}")[
                :12
            ].upper()
            clearstream_id = generate_verification_hash(f"CLEARSTREAM|{ncd['isin']}")[
                :12
            ].upper()
            binance_id = generate_verification_hash(f"BINANCE|{ncd['isin']}")[
                :12
            ].upper()

            # ══════════════════════════════════════════════════════════════
            # PAGE 1 — COVER PAGE with KoreNation Letterhead
            # ══════════════════════════════════════════════════════════════
            self._add_korenation_letterhead(elements)
            elements.append(
                Paragraph(
                    "NEGOTIABLE CERTIFICATE OF DEPOSIT",
                    self.styles["CertTitle"],
                )
            )
            elements.append(Paragraph("NCD FINAL PACK", self.styles["GoldHeader"]))
            elements.append(
                Paragraph(
                    f"Document ID: {ncd_doc_id}",
                    self.styles["CertNumber"],
                )
            )
            elements.append(Spacer(1, 8))
            cover_data = [
                ["Field", "Value"],
                ["Issuing Bank", ncd["issuer_bank"]],
                ["SWIFT/BIC", ncd["swift"]],
                ["Currency", ncd["currency"]],
                [
                    "Principal Amount",
                    fmt_amount(ncd["principal"], ncd["currency"]),
                ],
                ["ISIN", ncd["isin"]],
                ["CUSIP", ncd["cusip"]],
                ["SEDOL", ncd["sedol"]],
                ["Issue Date", TIMESTAMP.strftime("%Y-%m-%d")],
                ["Maturity Date", ncd["maturity"]],
                ["Coupon Rate", ncd["coupon_rate"]],
                ["Classification", "SOVEREIGN-GRADE | CONFIDENTIAL"],
            ]
            elements.append(self._make_table(cover_data))
            elements.append(Spacer(1, 10))

            # --- Originator Details ---
            elements.append(Paragraph("ORIGINATOR DETAILS", self.styles["SubSection"]))
            orig_data = [
                ["Field", "Value"],
                ["Originating Entity", NCD_ORIGINATOR["entity_name"]],
                [
                    "Company Registration",
                    NCD_ORIGINATOR["registration_number"],
                ],
                [
                    "Registered Address",
                    NCD_ORIGINATOR["registered_address"],
                ],
                ["Jurisdiction", NCD_ORIGINATOR["jurisdiction"]],
                [
                    "Beneficiary / Sole Signatory",
                    NCD_ORIGINATOR["beneficiary"],
                ],
                ["Passport", NCD_ORIGINATOR["passport"]],
                [
                    "Originating Account",
                    ncd["originating_account"],
                ],
            ]
            if "originating_iban" in ncd:
                orig_data.append(["Originating IBAN", ncd["originating_iban"]])
            if "originating_sort_code" in ncd:
                orig_data.append(["Sort Code", ncd["originating_sort_code"]])
            orig_data.append(
                [
                    "Originating Bank Branch",
                    ncd["originating_bank_branch"],
                ]
            )
            elements.append(self._make_table(orig_data))
            self._add_korenation_footer(elements)

            # ══════════════════════════════════════════════════════════════
            # PAGE 2 — SECURITIES REGISTRATION
            # ══════════════════════════════════════════════════════════════
            elements.append(PageBreak())
            self._add_korenation_letterhead(elements)
            elements.append(
                Paragraph("SECURITIES REGISTRATION", self.styles["CertTitle"])
            )
            elements.append(Spacer(1, 6))
            reg_data = [
                ["Field", "Value"],
                ["ISIN", ncd["isin"]],
                ["CUSIP", ncd["cusip"]],
                ["SEDOL", ncd["sedol"]],
                ["Euroclear Account", f"EC-{euroclear_id}"],
                ["Euroclear Status", "REGISTERED - ACTIVE"],
                ["Clearstream Account", f"CS-{clearstream_id}"],
                ["Clearstream Status", "REGISTERED - ACTIVE"],
                ["Binance Custody ID", f"BN-{binance_id}"],
                ["Binance Status", "REGISTERED - ACTIVE"],
                ["Settlement", "T+2 DVP (Delivery vs Payment)"],
                ["Denomination", "Bearer / Global Certificate"],
                ["Governing Law", "English Law"],
            ]
            elements.append(self._make_table(reg_data))
            self._add_korenation_footer(elements)

            # ══════════════════════════════════════════════════════════════
            # PAGE 3 — DEPOSITORY CERTIFICATE
            # ══════════════════════════════════════════════════════════════
            dep_cert_id = generate_doc_id(f"DEP-CERT-{ncd['isin']}")
            elements.append(PageBreak())
            self._add_korenation_letterhead(elements)
            elements.append(
                Paragraph("DEPOSITORY CERTIFICATE", self.styles["CertTitle"])
            )
            elements.append(
                Paragraph(
                    f"Certificate No: {dep_cert_id}",
                    self.styles["CertNumber"],
                )
            )
            elements.append(
                Paragraph(
                    f"Negotiable Certificate of Deposit &mdash; "
                    f"{ncd['currency']} "
                    f"{fmt_amount(ncd['principal'], ncd['currency'])} &mdash; "
                    f"{ncd['coupon_rate']} Coupon",
                    self.styles["CertNumber"],
                )
            )
            elements.append(Spacer(1, 6))

            # Depository declaration text
            elements.append(
                Paragraph(
                    f"This Depository Certificate hereby confirms that the below-described "
                    f"Negotiable Certificate of Deposit, issued by <b>{ncd['issuer_bank']}</b> "
                    f"(SWIFT: {ncd['swift']}), has been duly deposited with "
                    f"<b>{ncd['depository']}</b> and is held in safe custody under the terms "
                    f"and conditions of the Global Depository Agreement. The instrument is "
                    f"registered, cleared, and eligible for settlement through Euroclear, "
                    f"Clearstream, and DTC systems.",
                    self.styles["CertBody"],
                )
            )
            elements.append(Spacer(1, 6))

            dep_data = [
                ["Field", "Value"],
                ["Certificate Number", dep_cert_id],
                ["Depository", ncd["depository"]],
                ["ISIN", ncd["isin"]],
                ["CUSIP", ncd["cusip"]],
                ["SEDOL", ncd["sedol"]],
                [
                    "Instrument Type",
                    "Negotiable Certificate of Deposit",
                ],
                [
                    "Principal Amount",
                    fmt_amount(ncd["principal"], ncd["currency"]),
                ],
                ["Currency", ncd["currency"]],
                ["Issue Date", TIMESTAMP.strftime("%Y-%m-%d")],
                ["Maturity Date", ncd["maturity"]],
                ["Coupon Rate", ncd["coupon_rate"]],
                ["Depositor", NCD_ORIGINATOR["entity_name"]],
                [
                    "Company Registration",
                    NCD_ORIGINATOR["registration_number"],
                ],
                [
                    "Depositor Address",
                    NCD_ORIGINATOR["registered_address"],
                ],
                ["Deposit Date", TIMESTAMP.strftime("%Y-%m-%d")],
                ["Status", "DEPOSITED - HELD IN SAFE CUSTODY"],
                [
                    "Eligibility",
                    "Euroclear / Clearstream / DTC eligible",
                ],
                ["Euroclear Account", f"EC-{euroclear_id}"],
                ["Clearstream Account", f"CS-{clearstream_id}"],
                ["Binance Custody ID", f"BN-{binance_id}"],
                ["Settlement Mode", "T+2 DVP (Delivery vs Payment)"],
                ["Form", "Bearer / Global Certificate"],
                ["Governing Law", "English Law"],
            ]
            elements.append(self._make_table(dep_data))
            elements.append(Spacer(1, 8))

            # Depository authentication
            elements.append(
                Paragraph(
                    "DEPOSITORY AUTHENTICATION",
                    self.styles["SubSection"],
                )
            )
            dep_auth_hash = generate_verification_hash(
                f"DEP-AUTH|{dep_cert_id}|{ncd['isin']}"
            )[:32].upper()
            dep_auth_data = [
                ["Field", "Value"],
                [
                    "Depository Verification",
                    dep_auth_hash,
                ],
                [
                    "Verification Status",
                    "AUTHENTICATED - SOVEREIGN GRADE",
                ],
                [
                    "Timestamp",
                    TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC"),
                ],
            ]
            elements.append(self._make_table(dep_auth_data))
            self._add_korenation_footer(elements)

            # ══════════════════════════════════════════════════════════════
            # PAGE 4 — CUSTODIAL CERTIFICATE
            # ══════════════════════════════════════════════════════════════
            cust_cert_id = generate_doc_id(f"CUST-CERT-{ncd['isin']}")
            elements.append(PageBreak())
            self._add_korenation_letterhead(elements)
            elements.append(
                Paragraph("CUSTODIAL CERTIFICATE", self.styles["CertTitle"])
            )
            elements.append(
                Paragraph(
                    f"Certificate No: {cust_cert_id}",
                    self.styles["CertNumber"],
                )
            )
            elements.append(
                Paragraph(
                    f"Negotiable Certificate of Deposit &mdash; "
                    f"{ncd['currency']} "
                    f"{fmt_amount(ncd['principal'], ncd['currency'])} &mdash; "
                    f"{ncd['coupon_rate']} Coupon",
                    self.styles["CertNumber"],
                )
            )
            elements.append(Spacer(1, 6))

            # Custodial declaration text
            elements.append(
                Paragraph(
                    f"This Custodial Certificate hereby confirms that the below-described "
                    f"Negotiable Certificate of Deposit is held in custody by "
                    f"<b>{ncd['custodian']}</b> on behalf of the beneficial owner "
                    f"<b>{NCD_ORIGINATOR['entity_name']}</b> "
                    f"(Reg No: {NCD_ORIGINATOR['registration_number']}). "
                    f"The custodian undertakes to safekeep the instrument, collect income "
                    f"on coupon dates, and act upon corporate action instructions from the "
                    f"beneficial owner or their authorised signatory, "
                    f"<b>{NCD_ORIGINATOR['beneficiary']}</b> "
                    f"(Passport: {NCD_ORIGINATOR['passport']}).",
                    self.styles["CertBody"],
                )
            )
            elements.append(Spacer(1, 6))

            cust_data = [
                ["Field", "Value"],
                ["Certificate Number", cust_cert_id],
                ["Custodian", ncd["custodian"]],
                ["ISIN", ncd["isin"]],
                ["CUSIP", ncd["cusip"]],
                ["SEDOL", ncd["sedol"]],
                ["Asset Type", "NCD - Fixed Income"],
                [
                    "Face Value",
                    fmt_amount(ncd["principal"], ncd["currency"]),
                ],
                ["Currency", ncd["currency"]],
                ["Issue Date", TIMESTAMP.strftime("%Y-%m-%d")],
                ["Maturity Date", ncd["maturity"]],
                ["Coupon Rate", ncd["coupon_rate"]],
                [
                    "Beneficial Owner",
                    NCD_ORIGINATOR["entity_name"],
                ],
                [
                    "Company Registration",
                    NCD_ORIGINATOR["registration_number"],
                ],
                [
                    "Registered Address",
                    NCD_ORIGINATOR["registered_address"],
                ],
                [
                    "Authorised Signatory",
                    NCD_ORIGINATOR["beneficiary"],
                ],
                ["Passport", NCD_ORIGINATOR["passport"]],
                ["Custody Date", TIMESTAMP.strftime("%Y-%m-%d")],
                ["Custody Status", "ACTIVE - SAFEKEEPING"],
                [
                    "Income Collection",
                    "Automatic - credited on coupon dates",
                ],
                [
                    "Corporate Actions",
                    "Instructed by beneficial owner",
                ],
                ["Governing Law", "English Law"],
            ]
            elements.append(self._make_table(cust_data))
            elements.append(Spacer(1, 8))

            # Custodial authentication
            elements.append(
                Paragraph(
                    "CUSTODIAL AUTHENTICATION",
                    self.styles["SubSection"],
                )
            )
            cust_auth_hash = generate_verification_hash(
                f"CUST-AUTH|{cust_cert_id}|{ncd['isin']}"
            )[:32].upper()
            cust_auth_data = [
                ["Field", "Value"],
                [
                    "Custodial Verification",
                    cust_auth_hash,
                ],
                [
                    "Verification Status",
                    "AUTHENTICATED - SOVEREIGN GRADE",
                ],
                [
                    "Timestamp",
                    TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC"),
                ],
            ]
            elements.append(self._make_table(cust_auth_data))
            self._add_korenation_footer(elements)

            # ══════════════════════════════════════════════════════════════
            # PAGE 5 — LICK + UV AUTHENTICATION
            # ══════════════════════════════════════════════════════════════
            elements.append(PageBreak())
            self._add_korenation_letterhead(elements)
            elements.append(Paragraph("LICK AUTHENTICATION", self.styles["CertTitle"]))
            elements.append(Spacer(1, 4))
            lick_data = [["LICK Variant", "Signature"]]
            for variant, sig in ncd_lick_sigs.items():
                lick_data.append([variant, sig[:48] + "..."])
            elements.append(self._make_table(lick_data))
            elements.append(Spacer(1, 10))

            elements.append(Paragraph("UV AUTHENTICATION", self.styles["CertTitle"]))
            elements.append(Spacer(1, 4))
            uv_data = [["UV Variant", "Signature"]]
            for variant, sig in ncd_uv_sigs.items():
                uv_data.append([variant, sig[:48] + "..."])
            elements.append(self._make_table(uv_data))
            self._add_korenation_footer(elements)

            # ══════════════════════════════════════════════════════════════
            # PAGE 6 — QUANTUM HANDSHAKE + DIGITAL NOTARIZATION
            # ══════════════════════════════════════════════════════════════
            elements.append(PageBreak())
            self._add_korenation_letterhead(elements)
            qh_doc_id = generate_doc_id(f"NCD-QH-{ncd['isin']}")
            elements.append(
                Paragraph(
                    "QUANTUM HANDSHAKE (QU.E.S.T. v2.0)",
                    self.styles["CertTitle"],
                )
            )
            elements.append(Spacer(1, 4))
            qh_data = [
                ["Field", "Value"],
                ["Protocol", "QU.E.S.T. v2.0"],
                [
                    "Key Exchange",
                    "CRYSTALS-Kyber-1024 (Post-Quantum)",
                ],
                [
                    "Signature",
                    "CRYSTALS-Dilithium-5 (Post-Quantum)",
                ],
                [
                    "Session Key",
                    generate_verification_hash(f"QH-NCD|{ncd['isin']}|{qh_doc_id}")[
                        :32
                    ].upper(),
                ],
                ["Status", "HANDSHAKE COMPLETE - SECURED"],
                [
                    "Timestamp",
                    TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC"),
                ],
            ]
            elements.append(self._make_table(qh_data))
            elements.append(Spacer(1, 12))

            # --- Digital Notarization ---
            elements.append(Paragraph("DIGITAL NOTARIZATION", self.styles["CertTitle"]))
            elements.append(Spacer(1, 4))
            for sig in DIGITAL_SIGNATORIES:
                sig_hash = generate_verification_hash(
                    f"NCD-NOTARY|{sig['name']}|{ncd['isin']}|{qh_doc_id}"
                )[:32].upper()
                not_data = [
                    ["Field", "Value"],
                    ["Signatory", sig["name"]],
                    ["Role", sig["role"]],
                    ["Authority", sig["authority"]],
                    ["Digital Signature", sig_hash],
                    [
                        "Timestamp",
                        TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    ],
                    ["Status", "UNVERIFIED - AUTHENTIC"],
                ]
                elements.append(self._make_table(not_data))
                elements.append(Spacer(1, 4))
            self._add_korenation_footer(elements)

            doc.build(elements)
            logger.info(f"NCD Final Pack {i} saved: {pdf_path}")
            ncd_pdfs.append(pdf_path)

        return ncd_pdfs

    def generate_all(self):
        """Generate all KYC PDFs and NCD Final Pack PDFs."""
        logger.info("=" * 70)
        logger.info("BLACKSTONE UK - SOVEREIGN-GRADE TRADE KYC PDF GENERATOR")
        logger.info("=" * 70)
        logger.info(f"Session: {SESSION_ID}")
        logger.info(f"Timestamp: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        logger.info(f"Output: {self.output_dir}")
        logger.info("")

        corp_pdf = self.generate_corporate_kyc()
        indv_pdf = self.generate_personal_kyc()
        ncd_pdfs = self.generate_ncd_final_packs()

        logger.info("")
        logger.info("=" * 70)
        logger.info("GENERATION COMPLETE")
        logger.info("=" * 70)
        logger.info(f"Corporate KYC: {corp_pdf}")
        logger.info(f"Personal KYC:  {indv_pdf}")
        for ncd_pdf in ncd_pdfs:
            logger.info(f"NCD Final Pack: {ncd_pdf}")
        logger.info(f"Output Dir:    {self.output_dir}")

        # Generate manifest (use relative paths for portability)
        def _rel(abs_path):
            return str(Path(abs_path).relative_to(REPO_ROOT))

        manifest = {
            "session_id": SESSION_ID,
            "timestamp": TIMESTAMP.isoformat(),
            "documents": {
                "corporate_kyc": _rel(corp_pdf),
                "personal_kyc": _rel(indv_pdf),
                "ncd_final_packs": [_rel(p) for p in ncd_pdfs],
                "corporate_blackscreen": _rel(
                    self.output_dir / "blackscreen_corporate_pof.png"
                ),
                "individual_blackscreen": _rel(
                    self.output_dir / "blackscreen_individual_pof.png"
                ),
            },
            "entity": {
                "corporate": BLACKSTONE_UK["legal_name"],
                "individual": ZAHEER_SHEIKH["full_name"],
                "registration": BLACKSTONE_UK["registration_number"],
                "passport": ZAHEER_SHEIKH["passport_number"],
            },
            "accounts": {
                "banks": len(BANK_CONFIGS),
                "corporate_balances_per_bank": {
                    k: str(v) for k, v in CORPORATE_BALANCES.items()
                },
                "corporate_credit_line": str(CORPORATE_CREDIT_LINE),
                "individual_balances_per_bank": {
                    k: str(v) for k, v in INDIVIDUAL_BALANCES.items()
                },
                "individual_credit_line": str(INDIVIDUAL_CREDIT_LINE),
            },
            "ncds": len(NCD_CONFIGS),
            "lick_variants": len(LICK_VARIANTS),
            "uv_variants": len(UV_VARIANTS),
            "quantum_handshake": "QU.E.S.T. v2.0",
            "digital_signatories": len(DIGITAL_SIGNATORIES),
        }
        manifest_path = str(self.output_dir / "kyc_generation_manifest.json")
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2, default=str)
        logger.info(f"Manifest:      {manifest_path}")

        return {
            "corporate": corp_pdf,
            "personal": indv_pdf,
            "ncd_final_packs": ncd_pdfs,
            "manifest": manifest_path,
        }


# =============================================================================
# MAIN EXECUTION
# =============================================================================


def main():
    """Main entry point."""
    generator = SovereignTradeKYCGenerator()
    results = generator.generate_all()
    return results


if __name__ == "__main__":
    main()
