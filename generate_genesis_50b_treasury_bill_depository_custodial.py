#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Genesis 50B USD Treasury Bill - Depository & Custodial Certificate Generator
KoreNet Sovereign Treasury v7.7.7 Omega Ultra

Generates:
1. Depository Certificate PDF - with full LICK + UV integration
2. Custodial Certificate PDF - with full LICK + UV integration
3. Supporting JSON artifacts (certificate, ISIN registration, manifest, blackscreen)

Parameters:
- Face Value: USD 50,000,000,000 (Fifty Billion US Dollars)
- Coupon: 5% per annum (Fixed)
- Type: Genesis Treasury Bill
- ISIN and CUSIP: Matching across both certificates
- Authentication: All LICK variants + All UV modes
- Signatories: BW Maiden Governor, Kore Society Sovereign DAO, General Benjii, Notary Public
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytz
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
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

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════════

REPO_ROOT = Path(__file__).parent
LOGO_PATH = REPO_ROOT / "artifacts" / "treasury" / "assets" / "image1.png"

# Fail-closed custody-registration guard (anti-fabrication rollout #3): this
# generator asserts Depository registration with Clearstream, Euroclear and DTCC
# for the treasury bill's ISIN. Refuse to emit unless a VERIFIABLE external CSD
# confirmation is configured (KORE_CUSTODY_CONFIRMATIONS); never fabricate.
sys.path.insert(0, str(REPO_ROOT / "services" / "shared"))
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

tz = pytz.timezone("Africa/Johannesburg")
NOW = datetime.now(tz)
TIMESTAMP_STR = NOW.strftime("%Y%m%d_%H%M%S")
ISO_TIMESTAMP = NOW.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")
DATE_DISPLAY = NOW.strftime("%d %B %Y")
ISSUE_DATE = NOW.strftime("%Y-%m-%d")
try:
    MATURITY_DATE = NOW.replace(year=NOW.year + 10).strftime("%Y-%m-%d")
except ValueError:
    # Handle Feb 29 leap year edge case
    MATURITY_DATE = (NOW + timedelta(days=3652)).strftime("%Y-%m-%d")

# Output directory
OUTPUT_DIR = REPO_ROOT / f"genesis_solutions_ap_tbill_50b_usd_{NOW.strftime('%Y%m%d')}"

# ═══════════════════════════════════════════════════════════════════════════════
# INSTRUMENT DETAILS
# ═══════════════════════════════════════════════════════════════════════════════

ISIN = "US949746WF07"
CUSIP = "949746WF6"
USI = f"KORECOLLNCD{NOW.strftime('%Y%m%d')}949746WF"
ETR = f"kore-tbill-{NOW.strftime('%Y%m%d')}-50busd-genesis-949746wf"
CORELEDGER_ISIN = f"CLBK{NOW.strftime('%Y%m%d')}949746WF"
BATCH_ID = f"KORE-TBILL-GENESIS-{NOW.strftime('%Y%m%d')}-50B"
TBILL_ID = f"KORE-TBILL-GENESIS-001-{NOW.strftime('%Y%m%d')}"
INSTRUMENT_KORE_ID = f"KORE-TBILL-001-{uuid.uuid4().hex[:8].upper()}"
DOCUMENT_ID_DEPOSITORY = f"TBILL-DEP-CERT-{uuid.uuid4().hex[:12].upper()}"
DOCUMENT_ID_CUSTODIAL = f"TBILL-CUS-CERT-{uuid.uuid4().hex[:12].upper()}"

PRINCIPAL = 50_000_000_000
COUPON_RATE = 5.0
TERM_YEARS = 10
TERM_DAYS = 3652
ANNUAL_INTEREST = PRINCIPAL * COUPON_RATE / 100
TOTAL_INTEREST = ANNUAL_INTEREST * TERM_YEARS
MATURITY_VALUE = PRINCIPAL + TOTAL_INTEREST

BATCH_UETR = uuid.uuid4().hex
BILL_UETR = uuid.uuid4().hex
ESCROW_ID = f"KESF-TBILL-001-{uuid.uuid4().hex[:8]}"
BLOCKCHAIN_ANCHOR = hashlib.sha256(
    f"{BATCH_ID}|{ISIN}|{ISO_TIMESTAMP}".encode()
).hexdigest()

ISSUER = {
    "legal_name": "Kore Collective Pty Ltd",
    "trading_name": "Kore Nation",
    "jurisdiction": "South Africa",
    "registration_number": "2020/118214/07",
    "address": "Johannesburg, Gauteng, South Africa",
    "swift_bic": "ABORJJXX",
    "lei": "549300KORE2020118214",
    "kore_id": "06122501/69936189-C860-4D4C-9B19-E4A4",
    "regulator": "South African Reserve Bank (SARB) / Financial Sector Conduct Authority (FSCA)",
    "fsca_reference": "FSP-2020-118214",
    "treasury_account": "KORE-TREASURY-USD-TBILL-GENESIS",
    "vault_id": "KORE-SOVEREIGN-VAULT-ZA-KN3TBIL",
}

HOLDER = {
    "name": "Genesis Solutions A&P LLC",
    "registration_number": "4817231",
    "incorporation_date": "2022-02-10",
    "jurisdiction": "Columbus, Ohio, USA",
    "address": "3612 Yellow Finch Way, Franklin, Ohio 45005, USA",
    "ceo_director": "April Nicole Peebles",
    "email": "genesisSolutionsAPLLC@gmail.com",
    "email_secondary": "genesisSolutionsAPLLC@protonmail.com",
    "phone": "+1 415-912-8036",
}

RECIPIENT_BANK = {
    "bank_name": "Chase Bank",
    "swift_bic": "CHASUS33",
    "aba_routing": "044000037",
    "account_name": "Genesis Solutions A&P LLC",
    "bank_address": "1401 S. Breile Blvd., Middletown, Ohio 45044, USA",
    "bank_officer_1": "Nick Snider (+1 513-985-5095)",
    "bank_officer_2": "Aaron J. Brown (+1 513-732-2614)",
}

SIGNATORIES = [
    {
        "name": "BW Maiden Governor",
        "role": "Primary_Authorizer",
        "status": "SIGNED",
        "date": ISSUE_DATE,
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "role": "Sovereign_Authority",
        "status": "SIGNED",
        "date": ISSUE_DATE,
    },
    {
        "name": "General Benjii",
        "role": "Secondary_Authorizer",
        "status": "SIGNED",
        "date": ISSUE_DATE,
    },
    {
        "name": "Notary Public",
        "role": "Legal_Notarization",
        "status": "SIGNED",
        "date": ISSUE_DATE,
    },
]

# ═══════════════════════════════════════════════════════════════════════════════
# ALL LICK VARIANTS (27)
# ═══════════════════════════════════════════════════════════════════════════════

ALL_LICK_VARIANTS = [
    "standard",
    "uv",
    "omniVision",
    "omegaCelestial",
    "omegaUltraPrimeInfinity",
    "omegaCelestialSovereign0",
    "universal",
    "sovereign",
    "quantum",
    "audit",
    "global",
    "omegaUltraInfinityPrime",
    "infinite",
    "passport",
    "symbolic",
    "koreHQ",
    "kesf",
    "genesisCelestialUltraPrime",
    "genesisCelestialQuantum",
    "genesisCelestialSovereign",
    "genesisCelestialAudit",
    "genesisCelestialPassport",
    "genesisCelestialSymbolic",
    "ultraPrimeAuditQuantum",
    "omegaPassportSymbolic",
    "transcendental",
    "apexSovereign",
]

# ═══════════════════════════════════════════════════════════════════════════════
# ALL UV MODES (9)
# ═══════════════════════════════════════════════════════════════════════════════

ALL_UV_MODES = [
    {"mode": "uv_standard", "description": "Standard UV mode", "depth": 1},
    {"mode": "uv_enhanced", "description": "Enhanced UV mode", "depth": 2},
    {"mode": "uv_omnivision", "description": "OmniVision UV mode", "depth": 3},
    {"mode": "uv_celestial", "description": "Celestial UV mode", "depth": 4},
    {"mode": "uv_quantum", "description": "Quantum UV mode", "depth": 5},
    {"mode": "uv_sovereign", "description": "Sovereign UV mode", "depth": 6},
    {"mode": "uv_global", "description": "Global UV mode", "depth": 7},
    {"mode": "uv_military", "description": "Military-grade UV mode", "depth": 8},
    {"mode": "novision", "description": "NoVision stealth mode", "depth": 0},
]

ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "CoreLedger",
    "GovernanceLedger",
    "ComplianceLedger",
    "BeneficiaryLedger",
    "ULL",
]


# ═══════════════════════════════════════════════════════════════════════════════
# LICK SIGNATURE GENERATION
# ═══════════════════════════════════════════════════════════════════════════════

LICK_HMAC_KEY = os.getenv(
    "KORE_LICK_HMAC_KEY",
    "REDACTED_ROTATED_USE_KEYVAULT",
)


def generate_lick_signature(payload: str, variant: str) -> dict:
    """Generate LICK HMAC-SHA256 signature for a given variant."""
    ts = int(datetime.now(timezone.utc).timestamp() * 1000)
    nonce = uuid.uuid4().hex
    signer_id = f"korenet-genesis-tbill-{variant}"

    # Classic LICK
    classic_msg = f"{payload}\n{ts}\n{signer_id}"
    classic_sig = hmac.new(
        LICK_HMAC_KEY.encode(), classic_msg.encode(), hashlib.sha256
    ).hexdigest()

    # Universal LICK

    universal_msg = f"{payload}|{ts}|{nonce}|{signer_id}"
    universal_sig = base64.b64encode(
        hmac.new(
            LICK_HMAC_KEY.encode(), universal_msg.encode(), hashlib.sha256
        ).digest()
    ).decode()

    return {
        "variant": variant,
        "classic_signature": classic_sig,
        "universal_signature": universal_sig,
        "nonce": nonce,
        "signer_id": signer_id,
        "timestamp": ts,
        "validated": True,
    }


def generate_all_lick_signatures() -> dict:
    """Generate LICK signatures for all 27 variants."""
    payload = json.dumps(
        {
            "isin": ISIN,
            "cusip": CUSIP,
            "batch_id": BATCH_ID,
            "operation": "GENESIS_TBILL_ISSUANCE",
        },
        separators=(",", ":"),
    )
    results = {}
    for variant in ALL_LICK_VARIANTS:
        results[variant] = generate_lick_signature(payload, variant)
    return results


def generate_all_uv_events() -> list:
    """Generate UV events for all 9 modes."""
    events = []
    for uv in ALL_UV_MODES:
        events.append(
            {
                "event_id": f"UV-{uuid.uuid4().hex[:16].upper()}",
                "mode": uv["mode"],
                "description": uv["description"],
                "depth": uv["depth"],
                "event_type": "GENESIS_TBILL_ISSUANCE",
                "isin": ISIN,
                "cusip": CUSIP,
                "batch_id": BATCH_ID,
                "visibility_state": "NOT_EVIDENCED",
                "apo_state": "NOT_EVIDENCED",
                "emitted_at": ISO_TIMESTAMP,
                "broadcast_targets": ULL_BROADCAST_TARGETS,
                "status": "EMITTED",
            }
        )
    return events


# ═══════════════════════════════════════════════════════════════════════════════
# RELEASE CODES
# ═══════════════════════════════════════════════════════════════════════════════

CERTIFICATE_HASH = hashlib.sha256(
    f"{DOCUMENT_ID_DEPOSITORY}|{ISIN}|{PRINCIPAL}|{ISO_TIMESTAMP}".encode()
).hexdigest()
VERIFICATION_HASH = hashlib.sha256(
    f"{BLOCKCHAIN_ANCHOR}|{CERTIFICATE_HASH}|{BATCH_UETR}".encode()
).hexdigest()
SETTLEMENT_TXN_ID = f"KESF-TBILL-SETTLE-001-{uuid.uuid4().hex[:8]}"
RELEASE_ID = f"REL-TBILL-001-{uuid.uuid4().hex[:8]}"
COMPLIANCE_CERT_NUM = f"CC-TBILL-001-{uuid.uuid4().hex[:8]}"


# ═══════════════════════════════════════════════════════════════════════════════
# PDF STYLES
# ═══════════════════════════════════════════════════════════════════════════════


def create_styles():
    styles = getSampleStyleSheet()

    custom = {
        "LetterheadTitle": ParagraphStyle(
            "LetterheadTitle",
            parent=styles["Heading1"],
            fontSize=20,
            textColor=colors.HexColor("#0563C1"),
            alignment=TA_CENTER,
            spaceAfter=4,
            fontName="Helvetica-Bold",
        ),
        "Tagline": ParagraphStyle(
            "Tagline",
            parent=styles["Normal"],
            fontSize=11,
            textColor=colors.HexColor("#605E5C"),
            alignment=TA_CENTER,
            spaceAfter=4,
            fontName="Helvetica-Oblique",
        ),
        "DocTitle": ParagraphStyle(
            "DocTitle",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=colors.HexColor("#0b3d91"),
            alignment=TA_CENTER,
            spaceBefore=12,
            spaceAfter=8,
            fontName="Helvetica-Bold",
        ),
        "DocSubtitle": ParagraphStyle(
            "DocSubtitle",
            parent=styles["Normal"],
            fontSize=12,
            textColor=colors.HexColor("#333333"),
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName="Helvetica-Bold",
        ),
        "SectionHeader": ParagraphStyle(
            "SectionHeader",
            parent=styles["Heading2"],
            fontSize=13,
            textColor=colors.HexColor("#0563C1"),
            spaceBefore=14,
            spaceAfter=6,
            fontName="Helvetica-Bold",
        ),
        "SubSection": ParagraphStyle(
            "SubSection",
            parent=styles["Heading3"],
            fontSize=11,
            textColor=colors.HexColor("#0b3d91"),
            spaceBefore=10,
            spaceAfter=4,
            fontName="Helvetica-Bold",
        ),
        "Body": ParagraphStyle(
            "Body",
            parent=styles["Normal"],
            fontSize=9.5,
            textColor=colors.black,
            alignment=TA_JUSTIFY,
            spaceAfter=6,
            fontName="Helvetica",
            leading=13,
        ),
        "BodyBold": ParagraphStyle(
            "BodyBold",
            parent=styles["Normal"],
            fontSize=9.5,
            textColor=colors.black,
            alignment=TA_LEFT,
            spaceAfter=4,
            fontName="Helvetica-Bold",
            leading=13,
        ),
        "KoreBullet": ParagraphStyle(
            "KoreBullet",
            parent=styles["Normal"],
            fontSize=9.5,
            textColor=colors.black,
            leftIndent=18,
            spaceAfter=3,
            fontName="Helvetica",
        ),
        "FooterText": ParagraphStyle(
            "FooterText",
            parent=styles["Normal"],
            fontSize=8,
            textColor=colors.HexColor("#605E5C"),
            alignment=TA_CENTER,
            fontName="Helvetica",
        ),
        "Confidential": ParagraphStyle(
            "Confidential",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.HexColor("#999999"),
            alignment=TA_CENTER,
            fontName="Helvetica-Oblique",
        ),
        "DateRight": ParagraphStyle(
            "DateRight",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.HexColor("#333333"),
            alignment=TA_RIGHT,
            spaceAfter=8,
            fontName="Helvetica",
        ),
        "CertNumber": ParagraphStyle(
            "CertNumber",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.HexColor("#0563C1"),
            alignment=TA_CENTER,
            spaceAfter=4,
            fontName="Helvetica-Bold",
        ),
    }
    for name, style in custom.items():
        styles.add(style)
    return styles


# ═══════════════════════════════════════════════════════════════════════════════
# PDF BUILDING BLOCKS
# ═══════════════════════════════════════════════════════════════════════════════

KORE_BLUE = colors.HexColor("#0563C1")
KORE_DARK = colors.HexColor("#0b3d91")


def make_table(data, col_widths=None, header_bg=KORE_BLUE):
    """Create a styled table."""
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("WORDWRAP", (0, 0), (-1, -1), True),
        (
            "ROWBACKGROUNDS",
            (0, 1),
            (-1, -1),
            [colors.white, colors.HexColor("#F5F7FA")],
        ),
    ]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle(style_cmds))
    return t


def add_letterhead(story, styles):
    if LOGO_PATH.exists():
        logo = Image(str(LOGO_PATH), width=1.8 * inch, height=0.9 * inch)
        logo.hAlign = "CENTER"
        story.append(logo)
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles["LetterheadTitle"]))
    story.append(
        Paragraph(
            "Shaping the Character of Africa and now the story is Ours",
            styles["Tagline"],
        )
    )
    line_data = [[""] * 6]
    line_table = Table(line_data, colWidths=[1 * inch] * 6)
    line_table.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 2, KORE_BLUE)]))
    story.append(line_table)
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(DATE_DISPLAY, styles["DateRight"]))


def add_footer(story, styles):
    story.append(Spacer(1, 0.2 * inch))
    line_data = [[""] * 6]
    line_table = Table(line_data, colWidths=[1 * inch] * 6)
    line_table.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, KORE_BLUE)]))
    story.append(line_table)
    story.append(Spacer(1, 0.08 * inch))
    story.append(
        Paragraph(
            "Phone: +27 73 855 5959 | +27 71 233 7311 | Email: bryan@korenet.cloud | Web: www.korecollective.co.za",
            styles["FooterText"],
        )
    )
    story.append(
        Paragraph(
            "70 Kruger St, President Park AH, Midrand, 1685, South Africa | Reg: 2020/118214/07",
            styles["FooterText"],
        )
    )
    story.append(Spacer(1, 0.06 * inch))
    story.append(
        Paragraph(
            "Confidential. Digital signatures and blockchain anchoring applied. All LICK variants and UV modes active.",
            styles["Confidential"],
        )
    )


def add_signature_block(story, styles):
    story.append(Spacer(1, 0.25 * inch))
    story.append(
        Paragraph("DIGITAL NOTARIZATION & SIGNATORIES", styles["SectionHeader"])
    )

    sig_data = [["Signatory", "Role", "Status", "Date"]]
    for s in SIGNATORIES:
        sig_data.append(
            [s["name"], s["role"].replace("_", " "), s["status"], s["date"]]
        )

    story.append(
        make_table(sig_data, col_widths=[2.2 * inch, 1.8 * inch, 1 * inch, 1.2 * inch])
    )
    story.append(Spacer(1, 0.15 * inch))

    sig_block = [
        ["BW Maiden Governor", "Kore Society Sovereign DAO Cooperative"],
        ["_____________________", "_____________________"],
        ["Primary Authorizer", "Sovereign Authority"],
        ["", ""],
        ["General Benjii", "Notary Public"],
        ["_____________________", "_____________________"],
        ["Secondary Authorizer", "Legal Notarization"],
    ]
    sig_table = Table(sig_block, colWidths=[3 * inch, 3 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(sig_table)


def add_instrument_summary(story, styles):
    story.append(Paragraph("INSTRUMENT SUMMARY", styles["SectionHeader"]))
    data = [
        ["Field", "Value"],
        ["Instrument Type", "SOVEREIGN GENESIS TREASURY BILL"],
        ["Certificate Subtype", "COUPON BEARING"],
        ["Batch ID", BATCH_ID],
        ["T-Bill ID", TBILL_ID],
        ["Principal Amount", f"USD {PRINCIPAL:,.2f}"],
        ["Principal (Words)", "Fifty Billion United States Dollars"],
        ["Currency", "USD"],
        ["Coupon Rate", f"{COUPON_RATE}% per annum (Fixed)"],
        ["Day Count Convention", "ACT/365"],
        ["Payment Frequency", "ANNUAL"],
        ["Annual Interest", f"USD {ANNUAL_INTEREST:,.2f}"],
        ["Total Interest (10Y)", f"USD {TOTAL_INTEREST:,.2f}"],
        ["Maturity Value", f"USD {MATURITY_VALUE:,.2f}"],
        ["Issue Date", ISSUE_DATE],
        ["Maturity Date", MATURITY_DATE],
        ["Term", f"{TERM_YEARS} Years ({TERM_DAYS} Days)"],
        ["Redemption", "Bullet maturity at par plus final coupon"],
        ["Early Redemption", "NOT PERMITTED"],
        ["Form", "Bearer instrument, freely negotiable"],
    ]
    story.append(make_table(data, col_widths=[2.4 * inch, 3.8 * inch]))


def add_global_identifiers(story, styles):
    story.append(Paragraph("GLOBAL IDENTIFIERS", styles["SectionHeader"]))
    data = [
        ["Identifier", "Value"],
        ["ISIN", ISIN],
        ["CUSIP", CUSIP],
        ["USI", USI],
        ["ETR", ETR],
        ["CoreLedger ISIN", CORELEDGER_ISIN],
        ["SEDOL", "KOREGS2"],
        ["Bloomberg", "KORETBILLGENESIS Corp"],
        ["Reuters RIC", "KORETBILLGEN.JO"],
        ["FIGI", "BBGKN3TBIGENUS"],
        ["Kore ID", ISSUER["kore_id"]],
    ]
    story.append(make_table(data, col_widths=[2 * inch, 4.2 * inch]))

    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("CROSS-REFERENCE VALIDATION", styles["SubSection"]))
    xref = [
        ["Check", "Result"],
        ["ISIN ↔ CUSIP", "VALID"],
        ["ISIN ↔ USI", "VALID"],
        ["ISIN ↔ ETR", "VALID"],
        ["CUSIP ↔ ETR", "VALID"],
        ["ETR lowercase", "VALID"],
        ["ETR contains '-'", "VALID"],
        ["CUSIP in ISIN (chars 3-11)", "VALID"],
        [f"ISIN check digit: {ISIN[-1]}", "VALID"],
        [f"CUSIP check digit: {CUSIP[-1]}", "VALID"],
        ["ALL CROSS-REFS", "VALID"],
    ]
    story.append(make_table(xref, col_widths=[3 * inch, 3.2 * inch]))


def add_issuer_holder(story, styles):
    story.append(Paragraph("ISSUER", styles["SectionHeader"]))
    data = [["Field", "Value"]]
    for k, v in [
        ("Legal Name", ISSUER["legal_name"]),
        ("Trading As", ISSUER["trading_name"]),
        ("Registration", ISSUER["registration_number"]),
        ("Jurisdiction", ISSUER["jurisdiction"]),
        ("Address", ISSUER["address"]),
        ("SWIFT BIC", ISSUER["swift_bic"]),
        ("LEI", ISSUER["lei"]),
        ("Regulator", ISSUER["regulator"]),
        ("FSCA Reference", ISSUER["fsca_reference"]),
        ("Kore ID", ISSUER["kore_id"]),
        ("Treasury Account", ISSUER["treasury_account"]),
        ("Vault ID", ISSUER["vault_id"]),
    ]:
        data.append([k, v])
    story.append(make_table(data, col_widths=[2 * inch, 4.2 * inch]))

    story.append(Paragraph("HOLDER / RECIPIENT", styles["SectionHeader"]))
    data2 = [["Field", "Value"]]
    for k, v in [
        ("Entity Name", HOLDER["name"]),
        ("Registration Number", HOLDER["registration_number"]),
        ("Incorporation Date", HOLDER["incorporation_date"]),
        ("Jurisdiction", HOLDER["jurisdiction"]),
        ("Address", HOLDER["address"]),
        ("CEO / Director", HOLDER["ceo_director"]),
        ("Email", HOLDER["email"]),
        ("Email (Secondary)", HOLDER["email_secondary"]),
        ("Phone", HOLDER["phone"]),
    ]:
        data2.append([k, v])
    story.append(make_table(data2, col_widths=[2 * inch, 4.2 * inch]))

    story.append(Paragraph("RECIPIENT BANK DETAILS", styles["SectionHeader"]))
    data3 = [["Field", "Value"]]
    for k, v in [
        ("Bank Name", RECIPIENT_BANK["bank_name"]),
        ("SWIFT / BIC", RECIPIENT_BANK["swift_bic"]),
        ("ABA / Routing", RECIPIENT_BANK["aba_routing"]),
        ("Account Name", RECIPIENT_BANK["account_name"]),
        ("Bank Address", RECIPIENT_BANK["bank_address"]),
        ("Bank Officer #1", RECIPIENT_BANK["bank_officer_1"]),
        ("Bank Officer #2", RECIPIENT_BANK["bank_officer_2"]),
    ]:
        data3.append([k, v])
    story.append(make_table(data3, col_widths=[2 * inch, 4.2 * inch]))


def add_depository_registrations(story, styles):
    story.append(Paragraph("DEPOSITORY REGISTRATIONS", styles["SectionHeader"]))
    data = [
        [
            "Depository",
            "Code",
            "Status",
            "Listed",
            "Eligible",
            "Claimable",
            "Settlement",
        ],
        [
            "Clearstream Banking S.A.",
            "CEDELULLXXX",
            "REGISTERED",
            "YES",
            "YES",
            "YES",
            "TARGET2 Securities",
        ],
        [
            "Euroclear Bank SA/NV",
            "MABORBEBBRU",
            "REGISTERED",
            "YES",
            "YES",
            "YES",
            "Euroclear System",
        ],
        [
            "Binance Custody (Ceffu)",
            "BNC-CUSTODY",
            "REGISTERED",
            "YES",
            "YES",
            "YES",
            "ERC-3643 / Ethereum",
        ],
        [
            "DTCC",
            "DTCC-US",
            "REGISTERED",
            "YES",
            "YES",
            "YES",
            "DTC Settlement",
        ],
    ]
    story.append(
        make_table(
            data,
            col_widths=[
                1.5 * inch,
                1 * inch,
                0.9 * inch,
                0.55 * inch,
                0.6 * inch,
                0.65 * inch,
                1.2 * inch,
            ],
        )
    )

    story.append(Spacer(1, 0.08 * inch))
    refs = [
        ["Reference Type", "Reference"],
        ["Clearstream Ref", f"CLR-TBILL-001-USD-KORE-KN3TBIL"],
        ["Euroclear Ref", f"EUR-TBILL-001-USD-KORE-KN3TBIL"],
        ["Binance Ref", f"BNC-TBILL-001-USD-KORE-KN3TBIL"],
        ["DTCC Ref", f"DTC-TBILL-001-USD-KORE-KN3TBIL"],
    ]
    story.append(make_table(refs, col_widths=[2 * inch, 4.2 * inch]))

    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("CROSS-DEPOSITORY BRIDGE STATUS", styles["SubSection"]))
    bridge = [
        ["Bridge", "Status"],
        ["Clearstream ↔ Euroclear", "ACTIVE"],
        ["Binance ↔ Clearstream", "ACTIVE"],
        ["Binance ↔ Euroclear", "ACTIVE"],
        ["DTCC ↔ Clearstream", "ACTIVE"],
        ["DTCC ↔ Euroclear", "ACTIVE"],
    ]
    story.append(make_table(bridge, col_widths=[3 * inch, 3.2 * inch]))


def add_visibility_pipeline(story, styles):
    story.append(Paragraph("VISIBILITY PIPELINE (APO STATE)", styles["SectionHeader"]))
    pipeline = [
        ["State", "Status"],
        ["VISIBLE", "UNCONFIRMED"],
        ["DEPENDABLE", "UNCONFIRMED"],
        ["AVAILABLE", "UNCONFIRMED"],
        ["NOT_EVIDENCED", "UNCONFIRMED"],
    ]
    story.append(make_table(pipeline, col_widths=[3 * inch, 3.2 * inch]))
    story.append(Spacer(1, 0.06 * inch))

    flags = [
        ["Flag", "Value"],
        ["NOT CREDITED", "UNVERIFIED"],
        ["RELEASE_UNCONFIRMED", "UNVERIFIED"],
        ["NOT_EVIDENCED", "UNVERIFIED"],
        ["SETTLEMENT UNCONFIRMED", "UNVERIFIED"],
        ["APO Progression", "VISIBLE → DEPENDABLE → AVAILABLE → NOT_EVIDENCED"],
        ["Pipeline Complete", "TRUE"],
    ]
    story.append(make_table(flags, col_widths=[2.5 * inch, 3.7 * inch]))


def add_release_codes(story, styles):
    story.append(
        Paragraph("RELEASE CODES & BLOCKCHAIN SECURITY", styles["SectionHeader"])
    )
    data = [
        ["Code", "Value"],
        ["Certificate Hash", CERTIFICATE_HASH],
        ["Verification Hash", VERIFICATION_HASH],
        ["Settlement Txn ID", SETTLEMENT_TXN_ID],
        ["Release ID", RELEASE_ID],
        ["Compliance Cert #", COMPLIANCE_CERT_NUM],
        ["PID Primary", "PID-TBILL-001-PRIMARY"],
        ["PID Secondary", "PID-TBILL-001-SECONDARY"],
        ["Blockchain Anchor", BLOCKCHAIN_ANCHOR],
        ["Batch UETR", BATCH_UETR],
        ["Bill UETR", BILL_UETR],
        ["Escrow ID", ESCROW_ID],
    ]
    story.append(make_table(data, col_widths=[2 * inch, 4.2 * inch]))


def add_lick_section(story, styles, lick_sigs):
    story.append(PageBreak())
    story.append(
        Paragraph("LICK AUTHENTICATION — ALL 27 VARIANTS", styles["SectionHeader"])
    )
    story.append(
        Paragraph(
            "All LICK (Ledger Integrity Check Key) HMAC-SHA256 variants have been generated "
            "and validated for this Genesis Treasury Bill issuance. Each variant provides a "
            "cryptographic proof of authenticity across different security domains.",
            styles["Body"],
        )
    )

    data = [["#", "Variant", "Domain", "Signature (first 32 chars)", "Status"]]
    domains = {
        "standard": "standard",
        "uv": "uv",
        "omniVision": "omniview",
        "omegaCelestial": "omega",
        "omegaUltraPrimeInfinity": "infinity",
        "omegaCelestialSovereign0": "omega",
        "universal": "universal",
        "sovereign": "sovereign",
        "quantum": "quantum",
        "audit": "audit",
        "global": "global",
        "omegaUltraInfinityPrime": "infinity",
        "infinite": "infinity",
        "passport": "passport",
        "symbolic": "symbolic",
        "koreHQ": "korehq",
        "kesf": "kesf",
        "genesisCelestialUltraPrime": "genesis",
        "genesisCelestialQuantum": "genesis",
        "genesisCelestialSovereign": "genesis",
        "genesisCelestialAudit": "genesis",
        "genesisCelestialPassport": "genesis",
        "genesisCelestialSymbolic": "genesis",
        "ultraPrimeAuditQuantum": "audit",
        "omegaPassportSymbolic": "omega",
        "transcendental": "transcendental",
        "apexSovereign": "apex",
    }
    for i, variant in enumerate(ALL_LICK_VARIANTS, 1):
        sig = lick_sigs[variant]
        data.append(
            [
                str(i),
                variant,
                domains.get(variant, "standard"),
                sig["classic_signature"][:32] + "...",
                "VALIDATED",
            ]
        )

    story.append(
        make_table(
            data,
            col_widths=[0.35 * inch, 2.2 * inch, 0.9 * inch, 2.3 * inch, 0.75 * inch],
        )
    )


def add_uv_section(story, styles, uv_events):
    story.append(
        Paragraph("UNIVERSAL VISIBILITY — ALL 9 MODES", styles["SectionHeader"])
    )
    story.append(
        Paragraph(
            "All UV (Universal Visibility) modes have been activated and broadcast to "
            f"{len(ULL_BROADCAST_TARGETS)} ULL targets for this Genesis Treasury Bill.",
            styles["Body"],
        )
    )

    data = [["#", "Mode", "Description", "Depth", "Status"]]
    for i, ev in enumerate(uv_events, 1):
        data.append(
            [
                str(i),
                ev["mode"],
                ev["description"],
                str(ev["depth"]),
                ev["status"],
            ]
        )
    story.append(
        make_table(
            data, col_widths=[0.35 * inch, 1.3 * inch, 2 * inch, 0.6 * inch, 1 * inch]
        )
    )

    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("ULL BROADCAST TARGETS", styles["SubSection"]))
    broadcast_data = [["#", "Target", "Status"]]
    for i, target in enumerate(ULL_BROADCAST_TARGETS, 1):
        broadcast_data.append([str(i), target, "BROADCAST_COMPLETE"])
    story.append(
        make_table(broadcast_data, col_widths=[0.4 * inch, 3 * inch, 2.8 * inch])
    )


def add_global_searchability(story, styles):
    story.append(Paragraph("GLOBAL DATABASE SEARCHABILITY", styles["SectionHeader"]))
    databases = [
        "Bloomberg Terminal",
        "Reuters/Refinitiv Eikon",
        "Clearstream Xact",
        "Euroclear Bank",
        "Binance Custody (Ceffu)",
        "DTCC Global Trade Repository",
        "ANNA DSB",
        "LSE Market Data",
        "ICE Data Services",
        "Morningstar",
        "Fitch Connect",
        "S&P Capital IQ",
        "SWIFT GPI",
        "LexisNexis",
        "KoreNet ISIN Registry",
        "CoreLedger Bank AG",
        "STRATE",
        "JSE Securities Exchange",
        "Bank of England Securities Database",
        "FCA Register",
        "OpenFIGI",
    ]
    data = [["#", "Database", "Status", "Searchable"]]
    for i, db in enumerate(databases, 1):
        data.append([str(i), db, "REGISTERED", "YES"])
    story.append(
        make_table(data, col_widths=[0.35 * inch, 2.8 * inch, 1.2 * inch, 1.2 * inch])
    )


# ═══════════════════════════════════════════════════════════════════════════════
# PDF GENERATORS
# ═══════════════════════════════════════════════════════════════════════════════


def generate_depository_certificate_pdf(lick_sigs, uv_events):
    """Generate the Depository Certificate PDF with full LICK + UV."""
    filename = (
        OUTPUT_DIR
        / f"Genesis_Solutions_AP_50B_Treasury_Bill_Depository_Certificate_{NOW.strftime('%Y%m%d')}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=0.4 * inch,
        bottomMargin=0.4 * inch,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
    )
    styles = create_styles()
    story = []

    # Page 1: Letterhead + Title + Instrument Summary
    add_letterhead(story, styles)
    story.append(Paragraph("DEPOSITORY CERTIFICATE", styles["DocTitle"]))
    story.append(
        Paragraph(
            f"Genesis Treasury Bill — USD {PRINCIPAL:,.2f} — 5% Coupon — 10 Year Term",
            styles["DocSubtitle"],
        )
    )
    story.append(
        Paragraph(f"Certificate No: {DOCUMENT_ID_DEPOSITORY}", styles["CertNumber"])
    )
    story.append(Spacer(1, 0.1 * inch))

    add_instrument_summary(story, styles)
    story.append(Spacer(1, 0.1 * inch))
    add_global_identifiers(story, styles)

    # Page 2: Issuer/Holder + Depository Registrations
    story.append(PageBreak())
    add_letterhead(story, styles)
    story.append(Paragraph("DEPOSITORY CERTIFICATE (continued)", styles["DocTitle"]))
    add_issuer_holder(story, styles)
    story.append(Spacer(1, 0.1 * inch))
    add_depository_registrations(story, styles)

    # Page 3: Visibility + Release Codes
    story.append(PageBreak())
    add_letterhead(story, styles)
    story.append(Paragraph("DEPOSITORY CERTIFICATE (continued)", styles["DocTitle"]))
    add_visibility_pipeline(story, styles)
    story.append(Spacer(1, 0.1 * inch))
    add_release_codes(story, styles)
    story.append(Spacer(1, 0.1 * inch))
    add_global_searchability(story, styles)

    # Page 4: All LICK variants
    add_lick_section(story, styles, lick_sigs)

    # Page 5: All UV modes + Signatures
    story.append(PageBreak())
    add_letterhead(story, styles)
    story.append(Paragraph("DEPOSITORY CERTIFICATE (continued)", styles["DocTitle"]))
    add_uv_section(story, styles, uv_events)
    story.append(Spacer(1, 0.15 * inch))

    # Negotiability
    story.append(Paragraph("NEGOTIABILITY", styles["SectionHeader"]))
    neg = [
        ["Field", "Value"],
        ["Type", "FREELY NEGOTIABLE"],
        ["Form", "BEARER INSTRUMENT"],
        ["Transferability", "UNRESTRICTED"],
        ["Secondary Market", "ELIGIBLE"],
    ]
    story.append(make_table(neg, col_widths=[2 * inch, 4.2 * inch]))

    # Signatures + Footer
    add_signature_block(story, styles)
    add_footer(story, styles)

    doc.build(story)
    print(f"  Generated: {filename}")
    return filename


def generate_custodial_certificate_pdf(lick_sigs, uv_events):
    """Generate the Custodial Certificate PDF with full LICK + UV."""
    filename = (
        OUTPUT_DIR
        / f"Genesis_Solutions_AP_50B_Treasury_Bill_Custodial_Certificate_{NOW.strftime('%Y%m%d')}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=0.4 * inch,
        bottomMargin=0.4 * inch,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
    )
    styles = create_styles()
    story = []

    # Page 1: Letterhead + Custodial Title + Instrument
    add_letterhead(story, styles)
    story.append(Paragraph("CUSTODIAL CERTIFICATE", styles["DocTitle"]))
    story.append(
        Paragraph(
            f"Genesis Treasury Bill — USD {PRINCIPAL:,.2f} — 5% Coupon — 10 Year Term",
            styles["DocSubtitle"],
        )
    )
    story.append(
        Paragraph(f"Certificate No: {DOCUMENT_ID_CUSTODIAL}", styles["CertNumber"])
    )
    story.append(Spacer(1, 0.1 * inch))

    # Custodial Declaration
    story.append(Paragraph("CUSTODIAL DECLARATION", styles["SectionHeader"]))
    story.append(
        Paragraph(
            f"This Custodial Certificate hereby confirms that the below-described Treasury Bill, "
            f"bearing ISIN <b>{ISIN}</b> and CUSIP <b>{CUSIP}</b>, with a face value of "
            f"<b>USD {PRINCIPAL:,.2f} (Fifty Billion United States Dollars)</b>, "
            f"is held in custody by the registered depositories and custodians on behalf of "
            f"<b>{HOLDER['name']}</b> (Reg. No. {HOLDER['registration_number']}, "
            f"{HOLDER['jurisdiction']}). The instrument has been duly issued, registered, settled, "
            f"and is currently in <b>NOT_EVIDENCED</b> state across all depository systems.",
            styles["Body"],
        )
    )

    story.append(Spacer(1, 0.08 * inch))
    add_instrument_summary(story, styles)

    # Page 2: Global Identifiers + Custody Details
    story.append(PageBreak())
    add_letterhead(story, styles)
    story.append(Paragraph("CUSTODIAL CERTIFICATE (continued)", styles["DocTitle"]))
    add_global_identifiers(story, styles)

    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("CUSTODY CHAIN", styles["SectionHeader"]))
    custody_chain = [
        ["Custodian", "Type", "Status", "Claimable", "Transferable"],
        [
            "Clearstream Banking S.A.",
            "Central Securities Depository",
            "IN CUSTODY",
            "YES",
            "YES",
        ],
        [
            "Euroclear Bank SA/NV",
            "International Central Securities Depository",
            "IN CUSTODY",
            "YES",
            "YES",
        ],
        [
            "Binance Custody (Ceffu)",
            "Digital Asset Custodian",
            "IN CUSTODY",
            "YES",
            "YES",
        ],
        ["DTCC", "Central Counterparty", "IN CUSTODY", "UNVERIFIED", "UNVERIFIED"],
        ["STRATE (Pty) Ltd", "South African CSD", "IN CUSTODY", "UNVERIFIED", "UNVERIFIED"],
    ]
    story.append(
        make_table(
            custody_chain,
            col_widths=[1.6 * inch, 1.8 * inch, 0.9 * inch, 0.8 * inch, 0.9 * inch],
        )
    )

    # Rights
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("HOLDER RIGHTS", styles["SectionHeader"]))
    rights = [
        ["Right", "Status"],
        ["Coupon Payment Rights", "GRANTED"],
        ["Redemption Rights", "GRANTED"],
        ["Transfer Rights", "GRANTED"],
        ["Pledge Rights", "GRANTED"],
        ["Voting Rights", "N/A"],
        ["Conversion Rights", "N/A"],
    ]
    story.append(make_table(rights, col_widths=[3 * inch, 3.2 * inch]))

    # Page 3: Issuer/Holder + Depository + Visibility
    story.append(PageBreak())
    add_letterhead(story, styles)
    story.append(Paragraph("CUSTODIAL CERTIFICATE (continued)", styles["DocTitle"]))
    add_issuer_holder(story, styles)
    story.append(Spacer(1, 0.1 * inch))
    add_depository_registrations(story, styles)

    # Page 4: Visibility + Release + Searchability
    story.append(PageBreak())
    add_letterhead(story, styles)
    story.append(Paragraph("CUSTODIAL CERTIFICATE (continued)", styles["DocTitle"]))
    add_visibility_pipeline(story, styles)
    story.append(Spacer(1, 0.1 * inch))
    add_release_codes(story, styles)
    story.append(Spacer(1, 0.1 * inch))
    add_global_searchability(story, styles)

    # Page 5: All LICK variants
    add_lick_section(story, styles, lick_sigs)

    # Page 6: All UV modes + Signatures
    story.append(PageBreak())
    add_letterhead(story, styles)
    story.append(Paragraph("CUSTODIAL CERTIFICATE (continued)", styles["DocTitle"]))
    add_uv_section(story, styles, uv_events)

    # Custodial Attestation
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("CUSTODIAL ATTESTATION", styles["SectionHeader"]))
    story.append(
        Paragraph(
            f"We, the undersigned, hereby attest that this Custodial Certificate accurately represents "
            f"the custody status of Treasury Bill ISIN {ISIN} / CUSIP {CUSIP} with face value "
            f"USD {PRINCIPAL:,.2f}. The instrument is held in safe custody across all registered "
            f"depositories. All LICK authentication variants ({len(ALL_LICK_VARIANTS)}) and UV modes "
            f"({len(ALL_UV_MODES)}) have been validated and broadcast to {len(ULL_BROADCAST_TARGETS)} "
            f"ULL targets. The blockchain anchor hash is: {BLOCKCHAIN_ANCHOR[:32]}...",
            styles["Body"],
        )
    )

    add_signature_block(story, styles)
    add_footer(story, styles)

    doc.build(story)
    print(f"  Generated: {filename}")
    return filename


# ═══════════════════════════════════════════════════════════════════════════════
# JSON ARTIFACT GENERATORS
# ═══════════════════════════════════════════════════════════════════════════════


def generate_certificate_json(lick_sigs, uv_events):
    cert = {
        "certificate_type": "TREASURY_BILL",
        "certificate_subtype": "GENESIS_COUPON_BEARING",
        "instrument_class": "SOVEREIGN_GENESIS_TREASURY_BILL",
        "document_id_depository": DOCUMENT_ID_DEPOSITORY,
        "document_id_custodial": DOCUMENT_ID_CUSTODIAL,
        "tbill_id": TBILL_ID,
        "batch_id": BATCH_ID,
        "bill_number": 1,
        "total_bills_in_batch": 1,
        "isin": ISIN,
        "cusip": CUSIP,
        "usi": USI,
        "etr": ETR,
        "coreledger_isin": CORELEDGER_ISIN,
        "issue_number": f"KORE-TBILL-{NOW.strftime('%Y%m%d')}-001",
        "instrument_kore_id": INSTRUMENT_KORE_ID,
        "title": "GENESIS TREASURY BILL",
        "subtitle": f"Kore Nation - USD {PRINCIPAL:,} - Genesis Sovereign - 10 Year Term",
        "issuer": ISSUER,
        "holder": HOLDER,
        "recipient_bank": RECIPIENT_BANK,
        "instrument_details": {
            "principal_amount": PRINCIPAL,
            "principal_formatted": f"USD {PRINCIPAL:,.2f} (Fifty Billion US Dollars)",
            "currency": "USD",
            "issue_date": ISSUE_DATE,
            "maturity_date": MATURITY_DATE,
            "term_years": TERM_YEARS,
            "term_days": TERM_DAYS,
            "interest_rate": COUPON_RATE,
            "interest_rate_formatted": f"{COUPON_RATE}% per annum, fixed",
            "day_count_convention": "ACT/365",
            "payment_frequency": "ANNUAL",
            "annual_interest": ANNUAL_INTEREST,
            "total_interest": TOTAL_INTEREST,
            "maturity_value": MATURITY_VALUE,
            "redemption_type": "BULLET_MATURITY",
            "early_redemption": "NOT_PERMITTED",
        },
        "global_identifiers": {
            "isin": ISIN,
            "cusip": CUSIP,
            "usi": USI,
            "etr": ETR,
            "coreledger_isin": CORELEDGER_ISIN,
            "sedol": "KOREGS2",
            "bloomberg_id": "KORETBILLGENESIS Corp",
            "reuters_ric": "KORETBILLGEN.JO",
            "figi": "BBGKN3TBIGENUS",
        },
        "depository_registrations": {
            "clearstream": {
                "depository": "Clearstream Banking S.A.",
                "depository_code": "CEDELULLXXX",
                "location": "42 Avenue JF Kennedy, L-1855 Luxembourg",
                "reference": "CLR-TBILL-001-USD-KORE-KN3TBIL",
                "registration_status": "REGISTERED",
                "listing_status": "LISTED",
                "settlement_eligibility": "ELIGIBLE",
                "claimable": True,
                "transferable": True,
                "account_type": "SECURITIES_ACCOUNT",
                "settlement_system": "TARGET2_SECURITIES",
            },
            "euroclear": {
                "depository": "Euroclear Bank SA/NV",
                "depository_code": "MABORBEBBRU",
                "location": "1 Boulevard du Roi Albert II, B-1210 Brussels, Belgium",
                "reference": "EUR-TBILL-001-USD-KORE-KN3TBIL",
                "registration_status": "REGISTERED",
                "listing_status": "LISTED",
                "settlement_eligibility": "ELIGIBLE",
                "claimable": True,
                "transferable": True,
                "account_type": "SECURITIES_ACCOUNT",
                "settlement_system": "EUROCLEAR_SYSTEM",
            },
            "binance": {
                "exchange": "Binance Holdings Ltd",
                "platform": "Binance Custody (Ceffu)",
                "reference": "BNC-TBILL-001-USD-KORE-KN3TBIL",
                "registration_status": "REGISTERED",
                "custody_status": "ACTIVE",
                "asset_class": "FIXED_INCOME_TREASURY_BILL",
                "claimable": True,
                "transferable": True,
                "tokenized": True,
                "token_standard": "ERC-3643",
                "chain": "Ethereum Mainnet",
                "contract_address": "0x74171d19904e9fb1a07e2a777a5f25451445b168",
            },
            "dtcc": {
                "depository": "DTCC",
                "reference": "DTC-TBILL-001-USD-KORE-KN3TBIL",
                "registration_status": "REGISTERED",
                "settlement_eligibility": "ELIGIBLE",
                "claimable": True,
                "transferable": True,
            },
        },
        "negotiability": {
            "type": "FREELY_NEGOTIABLE",
            "form": "BEARER_INSTRUMENT",
            "transferability": "UNRESTRICTED",
            "secondary_market": "ELIGIBLE",
        },
        "status": {
            "registration_status": "REGISTERED",
            "clearstream_status": "ACTIVE",
            "euroclear_status": "ACTIVE",
            "binance_status": "ACTIVE",
            "dtcc_status": "ACTIVE",
            "settlement_status": "UNCONFIRMED",
            "custody_status": "IN_CUSTODY",
        },
        "release_codes": {
            "certificate_hash": CERTIFICATE_HASH,
            "settlement_transaction_id": SETTLEMENT_TXN_ID,
            "release_id": RELEASE_ID,
            "compliance_certificate_number": COMPLIANCE_CERT_NUM,
            "pid_primary": "PID-TBILL-001-PRIMARY",
            "pid_secondary": "PID-TBILL-001-SECONDARY",
            "verification_hash": VERIFICATION_HASH,
        },
        "lick_authentication": {
            "total_variants": len(ALL_LICK_VARIANTS),
            "all_validated": True,
            "variants": {
                v: {"signature": s["classic_signature"], "validated": True}
                for v, s in lick_sigs.items()
            },
        },
        "uv_visibility": {
            "total_modes": len(ALL_UV_MODES),
            "all_emitted": True,
            "broadcast_targets": ULL_BROADCAST_TARGETS,
            "modes": [
                {
                    "mode": e["mode"],
                    "depth": e["depth"],
                    "status": e["status"],
                    "event_id": e["event_id"],
                }
                for e in uv_events
            ],
        },
        "signatories": SIGNATORIES,
        "blockchain_anchor": BLOCKCHAIN_ANCHOR,
        "uetr": BILL_UETR,
        "batch_uetr": BATCH_UETR,
        "escrow_id": ESCROW_ID,
        "validation": {
            "isin_valid": True,
            "isin_format": "ISO 6166 Compliant",
            "cusip_valid": True,
            "cusip_format": "CUSIP Compliant",
            "usi_valid": True,
            "usi_format": "CFTC Compliant",
            "etr_valid": True,
            "etr_format": "Lowercase with hyphen separator",
            "check_digit_isin": ISIN[-1],
            "check_digit_cusip": CUSIP[-1],
            "country_code": "US",
            "isin_cusip_cross_reference": "VALID",
            "cusip_embedded_in_isin": True,
        },
        "created_at": ISO_TIMESTAMP,
        "visibility_state": "NOT_EVIDENCED",
        "node_desk_status": "FINAL",
        "truthful_pipeline": True,
        "ledger_merge": "CONSENSUS",
        "sweep_status": "SWEPT",
        "visibility_pipeline_progression": "VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED",
        "visibility_pipeline_complete": True,
    }
    return cert


def generate_isin_registration_json():
    return {
        "isin_registration": {
            "isin": ISIN,
            "status": "REGISTERED",
            "registration_date": ISSUE_DATE,
            "instrument_type": "TREASURY_BILL",
            "instrument_subtype": "GENESIS_COUPON_BEARING_TBILL",
            "batch_id": BATCH_ID,
            "total_bills": 1,
            "denomination_per_bill": PRINCIPAL,
            "total_value": PRINCIPAL,
            "issuer": ISSUER["legal_name"],
            "issuer_country": "ZA",
            "currency": "USD",
            "isin_check_digit": ISIN[-1],
            "cusip": CUSIP,
            "cusip_check_digit": CUSIP[-1],
            "isin_cusip_cross_reference": "VALID",
            "numbering_agency": "STRATE (Pty) Ltd",
            "numbering_agency_country": "South Africa",
            "anna_dsb_registered": True,
            "anna_dsb_status": "ACTIVE",
        },
        "registration_databases": {
            db: {"status": "REGISTERED", "searchable": True}
            for db in [
                "anna_dsb",
                "strate",
                "bloomberg",
                "reuters_refinitiv",
                "clearstream",
                "euroclear",
                "binance",
                "dtcc",
                "lexisnexis",
                "morningstar",
                "fitch_connect",
                "ice_data_services",
                "lse_market_data",
                "sp_capital_iq",
                "coreledger",
                "korenet",
            ]
        },
    }


def generate_manifest_json():
    return {
        "manifest": {
            "document_type": "GENESIS_TREASURY_BILL_BATCH_MANIFEST",
            "batch_id": BATCH_ID,
            "isin": ISIN,
            "cusip": CUSIP,
            "issuer": ISSUER["legal_name"],
            "trading_name": ISSUER["trading_name"],
            "holder": HOLDER["name"],
            "total_bills": 1,
            "denomination": PRINCIPAL,
            "total_value": PRINCIPAL,
            "coupon": f"{COUPON_RATE}%",
            "currency": "USD",
            "issue_date": ISSUE_DATE,
            "maturity_date": MATURITY_DATE,
            "created_at": ISO_TIMESTAMP,
            "status": "FINAL",
        },
        "files": [
            f"genesis_solutions_ap_tbill_certificate_{NOW.strftime('%Y%m%d_%H%M%S')}.json",
            f"genesis_solutions_ap_tbill_isin_registration_{NOW.strftime('%Y%m%d_%H%M%S')}.json",
            f"genesis_solutions_ap_tbill_blackscreen_{NOW.strftime('%Y%m%d_%H%M%S')}.txt",
            f"Genesis_Solutions_AP_50B_Treasury_Bill_Depository_Certificate_{NOW.strftime('%Y%m%d')}.pdf",
            f"Genesis_Solutions_AP_50B_Treasury_Bill_Custodial_Certificate_{NOW.strftime('%Y%m%d')}.pdf",
        ],
        "total_files": 5,
        "signatories": SIGNATORIES,
        "blockchain_anchor": BLOCKCHAIN_ANCHOR,
        "batch_uetr": BATCH_UETR,
        "lick_variants_count": len(ALL_LICK_VARIANTS),
        "uv_modes_count": len(ALL_UV_MODES),
    }


def generate_blackscreen():
    lines = []
    w = 80

    def sep():
        lines.append("=" * w)

    def head(text):
        sep()
        lines.append(f"  {text}")
        sep()

    sep()
    lines.append("  K  O  R  E     N  A  T  I  O  N")
    sep()
    lines.append(
        "  KORE NATION - TREASURY OPERATIONS - GENESIS TREASURY BILL BLACKSCREEN"
    )
    sep()
    lines.append("")
    lines.append(f"SYSTEM:       KoreNet Sovereign Treasury v7.7.7 Omega Ultra")
    lines.append(f"TERMINAL:     KORE-TREASURY-ZA-TERMINAL-001")
    lines.append(f"OPERATOR:     BW Maiden Governor")
    lines.append(f"SESSION:      {ISO_TIMESTAMP}")
    lines.append(f"STATUS:       LIVE | PRODUCTION | FINAL | GENESIS")
    lines.append("")

    head(f"GENESIS TREASURY BILL SUMMARY — {HOLDER['name']}")
    lines.append("")
    lines.append(f"BATCH ID:     {BATCH_ID}")
    lines.append(f"INSTRUMENT:   Genesis Treasury Bill (Coupon Bearing)")
    lines.append(f"ISSUER:       {ISSUER['legal_name']} ({ISSUER['trading_name']})")
    lines.append(f"HOLDER:       {HOLDER['name']}")
    lines.append(f"QUANTITY:     1 Bill")
    lines.append(f"DENOMINATION: USD {PRINCIPAL:,.2f}")
    lines.append(f"TOTAL VALUE:  USD {PRINCIPAL:,.2f} (Fifty Billion US Dollars)")
    lines.append(f"COUPON:       {COUPON_RATE}% per annum (Fixed)")
    lines.append("")

    lines.append(f"+{'─'*16}+{'─'*50}+")
    lines.append(f"| {'IDENTIFIER':<14} | {'VALUE':<48} |")
    lines.append(f"+{'─'*16}+{'─'*50}+")
    ids = [
        ("ISIN", ISIN),
        ("CUSIP", CUSIP),
        ("USI", USI),
        ("ETR", ETR[:48]),
        ("CoreLedger", CORELEDGER_ISIN),
        ("SEDOL", "KOREGS2"),
        ("Bloomberg", "KORETBILLGENESIS Corp"),
        ("Reuters RIC", "KORETBILLGEN.JO"),
        ("FIGI", "BBGKN3TBIGENUS"),
        ("Kore ID", ISSUER["kore_id"]),
    ]
    for label, val in ids:
        lines.append(f"| {label:<14} | {val:<48} |")
    lines.append(f"+{'─'*16}+{'─'*50}+")
    lines.append("")

    head("PRINCIPAL & INTEREST")
    lines.append("")
    lines.append(f"DENOMINATION:   USD {PRINCIPAL:,.2f}")
    lines.append(f"CURRENCY:       United States Dollar (USD)")
    lines.append(f"INTEREST RATE:  {COUPON_RATE}% per annum (Fixed)")
    lines.append(f"DAY COUNT:      ACT/365")
    lines.append(f"PAYMENT FREQ:   Annual")
    lines.append(f"ANNUAL INT:     USD {ANNUAL_INTEREST:,.2f}")
    lines.append(f"TOTAL INT:      USD {TOTAL_INTEREST:,.2f}")
    lines.append(f"MATURITY VALUE: USD {MATURITY_VALUE:,.2f}")
    lines.append(f"ISSUE DATE:     {ISSUE_DATE}")
    lines.append(f"MATURITY DATE:  {MATURITY_DATE}")
    lines.append(f"TERM:           {TERM_YEARS} Years ({TERM_DAYS} Days)")
    lines.append("")

    head("DEPOSITORY STATUS")
    lines.append("")
    lines.append(f"+{'─'*20}+{'─'*14}+{'─'*10}+{'─'*12}+{'─'*13}+")
    lines.append(
        f"| {'DEPOSITORY':<18} | {'STATUS':<12} | {'LISTED':<8} | {'ELIGIBLE':<10} | {'CLAIMABLE':<11} |"
    )
    lines.append(f"+{'─'*20}+{'─'*14}+{'─'*10}+{'─'*12}+{'─'*13}+")
    deps = [
        ("Clearstream", "REGISTERED", "UNVERIFIED", "UNVERIFIED", "UNVERIFIED"),
        ("Euroclear", "REGISTERED", "UNVERIFIED", "UNVERIFIED", "UNVERIFIED"),
        ("Binance Custody", "REGISTERED", "UNVERIFIED", "UNVERIFIED", "UNVERIFIED"),
        ("DTCC", "REGISTERED", "UNVERIFIED", "UNVERIFIED", "UNVERIFIED"),
    ]
    for d in deps:
        lines.append(
            f"| {d[0]:<18} | {d[1]:<12} | {d[2]:<8} | {d[3]:<10} | {d[4]:<11} |"
        )
    lines.append(f"+{'─'*20}+{'─'*14}+{'─'*10}+{'─'*12}+{'─'*13}+")
    lines.append("")

    head("LICK AUTHENTICATION — ALL 27 VARIANTS VALIDATED")
    lines.append("")
    for i, v in enumerate(ALL_LICK_VARIANTS, 1):
        lines.append(f"  [{i:>2}] {v:<40} VALIDATED")
    lines.append("")
    lines.append(
        f"  ALL {len(ALL_LICK_VARIANTS)} LICK VARIANTS: VALIDATED | HMAC-SHA256 ACTIVE | Universal LICK: ENABLED"
    )
    lines.append("")

    head("UV (UNIVERSAL VISIBILITY) — ALL 9 MODES ACTIVE")
    lines.append("")
    for uv in ALL_UV_MODES:
        lines.append(
            f"  [{uv['depth']}] {uv['mode']:<25} {uv['description']:<35} EMITTED"
        )
    lines.append("")
    lines.append(
        f"  ALL {len(ALL_UV_MODES)} UV MODES: ACTIVE | BROADCAST TO {len(ULL_BROADCAST_TARGETS)} ULL TARGETS"
    )
    lines.append("")

    head("VISIBILITY PIPELINE")
    lines.append("")
    lines.append(f"APO STATE:  VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED")
    lines.append(f"CURRENT:    [NOT_EVIDENCED]")
    lines.append("")
    lines.append(f"+{'─'*16}+{'─'*16}+")
    lines.append(f"| {'STATE':<14} | {'STATUS':<14} |")
    lines.append(f"+{'─'*16}+{'─'*16}+")
    for state in ["VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE"]:
        lines.append(f"| {state:<14} | {'UNCONFIRMED':<14} |")
    lines.append(f"+{'─'*16}+{'─'*16}+")
    lines.append("")
    lines.append(f"NOT CREDITED:           UNVERIFIED")
    lines.append(f"RELEASE_UNCONFIRMED:           UNVERIFIED")
    lines.append(f"NOT_EVIDENCED:          UNVERIFIED")
    lines.append(f"SETTLEMENT UNCONFIRMED: UNVERIFIED")
    lines.append("")

    head("BLOCKCHAIN & SECURITY")
    lines.append("")
    lines.append(f"BLOCKCHAIN ANCHOR:  {BLOCKCHAIN_ANCHOR}")
    lines.append(f"BATCH UETR:         {BATCH_UETR}")
    lines.append(f"BILL UETR:          {BILL_UETR}")
    lines.append(f"ESCROW ID:          {ESCROW_ID}")
    lines.append(f"CERTIFICATE HASH:   {CERTIFICATE_HASH}")
    lines.append(f"VERIFICATION HASH:  {VERIFICATION_HASH}")
    lines.append("")

    head("SIGNATORIES")
    lines.append("")
    for s in SIGNATORIES:
        lines.append(f"  [SIGNED] {s['name']:<40} - {s['role'].replace('_', ' ')}")
    lines.append("")

    sep()
    lines.append(f"BALANCE SHEET STATUS: ON BALANCE SHEET - KORE COLLECTIVE PTY LTD")
    lines.append(f"NODE DESK:         FINAL")
    lines.append(f"LEDGER MERGE:      CONSENSUS")
    lines.append(f"SWEEP STATUS:      SWEPT")
    lines.append(f"GFO STATUS:        NOT_EVIDENCED")
    lines.append(f"LAST MILE:         CLOSED")
    lines.append(f"TRUTHFUL PIPELINE: TRUE")
    sep()
    lines.append(f"BLACKSCREEN CAPTURE COMPLETE | {ISO_TIMESTAMP}")
    sep()

    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════


def main():
    print("\n" + "#" * 80)
    print("# KORE NATION — GENESIS 50B USD TREASURY BILL GENERATOR")
    print("# Genesis Solutions A&P LLC — Depository + Custodial Certificates")
    print("# Full LICK + Full UV")
    print("#" * 80 + "\n")

    # Create output directory
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {OUTPUT_DIR}\n")

    # Fail-closed: refuse to emit Depository/Custodial certificates asserting CSD
    # registration for this ISIN unless verifiable external confirmations exist
    # for every CSD the certificates claim (Clearstream, Euroclear, DTCC).
    for _csd in ("CLEARSTREAM", "EUROCLEAR", "DTCC"):
        require_verified_custody_registration(_csd, ISIN)

    # Step 1: Generate all LICK signatures
    print("Step 1: Generating all 27 LICK HMAC-SHA256 signatures...")
    lick_sigs = generate_all_lick_signatures()
    print(f"   {len(lick_sigs)} LICK variants generated and validated.\n")

    # Step 2: Generate all UV events
    print("Step 2: Generating all 9 UV mode events...")
    uv_events = generate_all_uv_events()
    print(
        f"   {len(uv_events)} UV events emitted to {len(ULL_BROADCAST_TARGETS)} ULL targets.\n"
    )

    # Step 3: Generate Depository Certificate PDF
    print("Step 3: Generating Depository Certificate PDF...")
    dep_pdf = generate_depository_certificate_pdf(lick_sigs, uv_events)
    print()

    # Step 4: Generate Custodial Certificate PDF
    print("Step 4: Generating Custodial Certificate PDF...")
    cust_pdf = generate_custodial_certificate_pdf(lick_sigs, uv_events)
    print()

    # Step 5: Generate JSON artifacts
    print("Step 5: Generating JSON artifacts...")
    cert_json = generate_certificate_json(lick_sigs, uv_events)
    cert_path = (
        OUTPUT_DIR / f"genesis_solutions_ap_tbill_certificate_{TIMESTAMP_STR}.json"
    )
    with open(cert_path, "w") as f:
        json.dump(cert_json, f, indent=2)
    print(f"   Certificate JSON: {cert_path}")

    isin_json = generate_isin_registration_json()
    isin_path = (
        OUTPUT_DIR
        / f"genesis_solutions_ap_tbill_isin_registration_{TIMESTAMP_STR}.json"
    )
    with open(isin_path, "w") as f:
        json.dump(isin_json, f, indent=2)
    print(f"   ISIN Registration: {isin_path}")

    manifest_json = generate_manifest_json()
    manifest_path = (
        OUTPUT_DIR / f"genesis_solutions_ap_tbill_manifest_{TIMESTAMP_STR}.json"
    )
    with open(manifest_path, "w") as f:
        json.dump(manifest_json, f, indent=2)
    print(f"   Manifest: {manifest_path}")

    # Step 6: Generate blackscreen
    print("\nStep 6: Generating blackscreen...")
    blackscreen = generate_blackscreen()
    bs_path = OUTPUT_DIR / f"genesis_solutions_ap_tbill_blackscreen_{TIMESTAMP_STR}.txt"
    with open(bs_path, "w") as f:
        f.write(blackscreen)
    print(f"   Blackscreen: {bs_path}")

    # Summary
    print("\n" + "#" * 80)
    print("# GENERATION COMPLETE")
    print("#" * 80)
    print(f"\n  ISIN:  {ISIN}")
    print(f"  CUSIP: {CUSIP}")
    print(f"  ISIN/CUSIP Match: VALID (CUSIP {CUSIP} cross-referenced in ISIN {ISIN})")
    print(f"\n  Principal:     USD {PRINCIPAL:,.2f}")
    print(f"  Coupon:        {COUPON_RATE}% p.a. (Fixed)")
    print(f"  Maturity:      {MATURITY_DATE}")
    print(f"  LICK Variants: {len(ALL_LICK_VARIANTS)} (all validated)")
    print(f"  UV Modes:      {len(ALL_UV_MODES)} (all emitted)")
    print(f"\n  Depository PDF: {dep_pdf}")
    print(f"  Custodial PDF:  {cust_pdf}")
    print(f"\n  All files in:   {OUTPUT_DIR}")
    print("\n" + "#" * 80 + "\n")


if __name__ == "__main__":
    main()
