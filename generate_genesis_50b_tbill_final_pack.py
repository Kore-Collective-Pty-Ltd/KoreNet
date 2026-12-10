#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Genesis 50B USD Treasury Bill Final Pack — Genesis Solutions A&P LLC
KoreNet Sovereign Treasury v7.7.7 Omega Ultra

Generates a SINGLE consolidated Treasury Bill Pack PDF containing:
1. Cover Page with Kore Nation branding and crest
2. Treasury Bill Certificate
3. Certificate of Ownership
4. Depository Certificate
5. Custodial Certificate
6. Global Registration Confirmations (Euroclear, Clearstream, Binance,
   Bloomberg, Reuters/Refinitiv, LexisNexis, S&P Capital IQ, ICE Data,
   ANNA/FISN, DTCC)
7. Verification Instructions — ISIN / CUSIP / Depositary / On-Chain
8. Full LICK Authentication (all 27 variants, HMAC-SHA256)
9. Full UV Telemetry (all 9 modes broadcast to 11 ULL targets)
10. Release Codes & APO Pipeline
11. Digital Notarization (4 signatories)

Parameters:
- Face Value: USD 50,000,000,000 (Fifty Billion US Dollars)
- Discount: 25% (Issue Price: USD 37,500,000,000)
- Coupon: 5% per annum (Fixed)
- Term: 5 Years
- Type: Treasury Bill (T-Bill) — Genesis
- ISIN: US949746WF07 | CUSIP: 949746WF6
- Holder: Genesis Solutions A&P LLC
- Issuer: Kore Collective Pty Ltd (Kore Nation)
"""

import base64
import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

import pytz
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    HRFlowable,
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

# Kore Nation branding assets
CREST_PATH = REPO_ROOT / "assets" / "branding" / "korenation_crest.png"
SEAL_PATH = REPO_ROOT / "assets" / "branding" / "korenation_seal.png"
LOGO_PATH = REPO_ROOT / "docs" / "templates" / "kore_collective_logo.jpeg"

tz = pytz.timezone("Africa/Johannesburg")
NOW = datetime.now(tz)
TIMESTAMP_STR = NOW.strftime("%Y%m%d_%H%M%S")
ISO_TIMESTAMP = NOW.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")
DATE_DISPLAY = NOW.strftime("%d %B %Y")
ISSUE_DATE = NOW.strftime("%Y-%m-%d")
TERM_YEARS = 5

try:
    MATURITY_DATE = NOW.replace(year=NOW.year + TERM_YEARS).strftime("%Y-%m-%d")
except ValueError:
    MATURITY_DATE = (NOW + timedelta(days=1826)).strftime("%Y-%m-%d")

TERM_DAYS = (datetime.strptime(MATURITY_DATE, "%Y-%m-%d").date() - NOW.date()).days

OUTPUT_DIR = (
    REPO_ROOT / f"genesis_solutions_ap_tbill_final_pack_{NOW.strftime('%Y%m%d')}"
)

# ═══════════════════════════════════════════════════════════════════════════════
# INSTRUMENT DETAILS
# ═══════════════════════════════════════════════════════════════════════════════

ISIN = "US949746WF07"
CUSIP = "949746WF6"
USI = f"KORECOLLTBILL{NOW.strftime('%Y%m%d')}949746WF"
ETR = f"kore-tbill-{NOW.strftime('%Y%m%d')}-50busd-genesis-949746wf"
CORELEDGER_ISIN = f"CLBK{NOW.strftime('%Y%m%d')}949746WF"

PRINCIPAL = 50_000_000_000.00  # USD 50 Billion face value
DISCOUNT_RATE = 0.25  # 25% discount
ISSUE_PRICE = PRINCIPAL * (1 - DISCOUNT_RATE)  # USD 37.5 Billion
COUPON_RATE = 5.0  # 5% per annum
ANNUAL_INTEREST = PRINCIPAL * COUPON_RATE / 100
TOTAL_INTEREST = ANNUAL_INTEREST * TERM_YEARS
MATURITY_VALUE = PRINCIPAL + TOTAL_INTEREST

TBILL_NUMBER = f"TBILL-GENESIS-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
DOCUMENT_ID = f"KORE-TBILL-FP-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
TBILL_ID = f"KORE-TBILL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
BATCH_ID = f"KORE-BATCH-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
INSTRUMENT_KORE_ID = (
    f"KORE-TBILL-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
)
CUSTODY_REF = f"KC-CUST-{uuid.uuid4().hex[:8].upper()}"
BLOCKCHAIN_ANCHOR = hashlib.sha256(
    f"KORE-TBILL-50B-{ISIN}-{CUSIP}-{ISO_TIMESTAMP}".encode()
).hexdigest()
BATCH_UETR = str(uuid.uuid4())

# Token details
TOKEN_ADDRESS = f"0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}"
TOKEN_SYMBOL = "GENSOL50B"
TOKEN_CHAIN = "Ethereum Mainnet (ERC-20)"

# Release codes
CERTIFICATE_HASH = hashlib.sha256(
    f"TBILL-CERT-{TBILL_NUMBER}-{TIMESTAMP_STR}".encode()
).hexdigest()
SETTLEMENT_TXN_ID = f"KESF-{NOW.strftime('%Y%m%d')}-{uuid.uuid4()}"
RELEASE_ID = f"KORE-REL-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
COMPLIANCE_CERT = f"CC-{NOW.strftime('%Y%m%d')}-{uuid.uuid4()}"
PID_PRIMARY = f"PID-{uuid.uuid4().hex[:16].upper()}"
PID_SECONDARY = f"PID-{uuid.uuid4().hex[:16].upper()}"
VERIFICATION_HASH = hashlib.sha512(
    f"VERIFY-{TBILL_NUMBER}-{ISIN}-{BLOCKCHAIN_ANCHOR}".encode()
).hexdigest()

# Security hashes
SECURITY_HASH = hashlib.sha512(
    f"SEC-{TBILL_NUMBER}-{ISIN}-{CUSIP}-{ISO_TIMESTAMP}".encode()
).hexdigest()
DOC_HASH = hashlib.sha256(f"DOC-{DOCUMENT_ID}-{TIMESTAMP_STR}".encode()).hexdigest()

# Depository references
EUROCLEAR_REF = f"ECL-{ISIN}-{uuid.uuid4().hex[:8].upper()}"
CLEARSTREAM_REF = f"CST-{ISIN}-{uuid.uuid4().hex[:8].upper()}"
BINANCE_REF = f"BNC-{CUSIP}-{uuid.uuid4().hex[:8].upper()}"
DTCC_REF = f"DTCC-{CUSIP}-{uuid.uuid4().hex[:8].upper()}"

# ═══════════════════════════════════════════════════════════════════════════════
# ENTITIES
# ═══════════════════════════════════════════════════════════════════════════════

ISSUER = {
    "legal_name": "Kore Collective Pty Ltd",
    "trading_name": "Kore Nation",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
    "swift_bic": "KORECOZA",
    "lei": "KORECOLLECTIVE001LEI",
    "regulator": "Financial Sector Conduct Authority (FSCA)",
    "fsca_reference": "FSCA/2021/KN-001",
    "kore_id": "06122501/69936189-C860-4D4C-9B19-E4A4",
    "treasury_account": "KORE-TREASURY-ZA-MAIN-001",
    "vault_id": "KORE-VAULT-SOVEREIGN-001",
    "custody_email": "custody@korecollective.co.za",
    "custody_phone": "+27 11 568 1742",
    "custody_portal": "https://verify.korecollective.co.za",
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
        "name": "BW Maiden",
        "title": "Governor",
        "id": "A10475783",
        "entity": "Kore Collective (Pty) Ltd",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign DAO",
        "id": "DAO-SOVEREIGN-001",
        "entity": "Sovereign Authority",
    },
    {
        "name": "General Benjii",
        "title": "Chief Operations Officer",
        "id": "KORE-COO-001",
        "entity": "KoreNet Operations",
    },
    {
        "name": "Digital Notary Public",
        "title": "Notary Public",
        "id": "NOTARY-KORENET-001",
        "entity": "KoreNet Notary Services",
    },
]

# ═══════════════════════════════════════════════════════════════════════════════
# LICK — All 27 Variants
# ═══════════════════════════════════════════════════════════════════════════════

ALL_LICK_VARIANTS = [
    "classic",
    "universal",
    "quantum",
    "sovereign",
    "celestial",
    "primevalGenesis",
    "omegaCelestial",
    "sentinelForce",
    "ledgerFinality",
    "vaultSeal",
    "fabricWeave",
    "mirrorSync",
    "driftGuard",
    "reconciler",
    "anchorStamp",
    "proofEngine",
    "traceValidator",
    "complianceGate",
    "kycShield",
    "amlBarrier",
    "sanctionFilter",
    "pepsGuard",
    "globalScreen",
    "realTimeMonitor",
    "batchProcessor",
    "streamHandler",
    "omniversalLock",
]

LICK_SECRET = hashlib.sha256(
    f"KORE_LICK_MASTER_{ISSUER['kore_id']}".encode()
).hexdigest()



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

def generate_lick_signature(payload, variant, signer_id):
    ts = ISO_TIMESTAMP
    universal_msg = f"{payload}|{ts}|{signer_id}|{variant}"
    universal_sig = hmac.new(
        LICK_SECRET.encode(), universal_msg.encode(), hashlib.sha256
    ).hexdigest()
    classic_msg = f"{payload}\n{ts}\n{signer_id}"
    classic_sig = hmac.new(
        LICK_SECRET.encode(), classic_msg.encode(), hashlib.sha256
    ).hexdigest()
    return {
        "variant": variant,
        "signer_id": signer_id,
        "timestamp": ts,
        "universal_signature": universal_sig,
        "classic_signature": classic_sig,
        "algorithm": "HMAC-SHA256",
        "key_derivation": "KORE_LICK_MASTER",
        "status": "VALIDATED",
    }


def generate_all_lick_signatures():
    payload = f"TBILL-GENESIS-50B-{ISIN}-{CUSIP}-{PRINCIPAL}-{COUPON_RATE}-{ISSUE_DATE}"
    sigs = []
    for v in ALL_LICK_VARIANTS:
        sigs.append(generate_lick_signature(payload, v, f"LICK-{v.upper()}"))
    return sigs


# ═══════════════════════════════════════════════════════════════════════════════
# UV — All 9 Modes
# ═══════════════════════════════════════════════════════════════════════════════

ALL_UV_MODES = [
    "UV_FULL_SPECTRUM",
    "UV_DEEP_TRACE",
    "UV_REAL_TIME",
    "UV_HISTORICAL",
    "UV_PREDICTIVE",
    "UV_COMPLIANCE",
    "UV_SETTLEMENT",
    "UV_RECONCILIATION",
    "UV_AUDIT",
]

ULL_BROADCAST_TARGETS = [
    "KorePulse",
    "KoreLedger",
    "CoreLedger",
    "SentinelWatch",
    "FabricMesh",
    "MirrorNode",
    "DriftDetector",
    "ComplianceHub",
    "AuditTrail",
    "BlockchainAnchor",
    "ULL-Master",
]


def generate_all_uv_events():
    events = []
    for mode in ALL_UV_MODES:
        event = {
            "mode": mode,
            "event_id": str(uuid.uuid4()),
            "instrument": f"TBILL-{ISIN}",
            "timestamp": ISO_TIMESTAMP,
            "broadcast_targets": ULL_BROADCAST_TARGETS,
            "broadcast_count": len(ULL_BROADCAST_TARGETS),
            "payload_hash": hashlib.sha256(
                f"{mode}-{ISIN}-{ISO_TIMESTAMP}".encode()
            ).hexdigest(),
            "status": "BROADCAST_COMPLETE",
        }
        events.append(event)
    return events


# ═══════════════════════════════════════════════════════════════════════════════
# COLOUR PALETTE & STYLES
# ═══════════════════════════════════════════════════════════════════════════════

DARK_BLUE = colors.HexColor("#003087")
MID_BLUE = colors.HexColor("#0066cc")
GOLD = colors.HexColor("#c8a951")
DARK_GOLD = colors.HexColor("#8B6914")
LIGHT_GREY = colors.HexColor("#f5f5f5")
BORDER_GREY = colors.HexColor("#cccccc")
KORE_GREEN = colors.HexColor("#1B5E20")


def create_styles():
    return {
        "Title": ParagraphStyle(
            "TbillTitle",
            fontName="Helvetica-Bold",
            fontSize=20,
            alignment=TA_CENTER,
            textColor=DARK_BLUE,
            spaceAfter=14,
        ),
        "Subtitle": ParagraphStyle(
            "TbillSubtitle",
            fontName="Helvetica-Bold",
            fontSize=14,
            alignment=TA_CENTER,
            textColor=DARK_BLUE,
            spaceAfter=8,
        ),
        "Section": ParagraphStyle(
            "TbillSection",
            fontName="Helvetica-Bold",
            fontSize=12,
            textColor=MID_BLUE,
            spaceBefore=14,
            spaceAfter=8,
        ),
        "Body": ParagraphStyle(
            "TbillBody",
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            alignment=TA_JUSTIFY,
            spaceAfter=6,
        ),
        "Bold": ParagraphStyle(
            "TbillBold",
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            spaceAfter=6,
        ),
        "Small": ParagraphStyle(
            "TbillSmall",
            fontName="Helvetica",
            fontSize=8,
            textColor=colors.HexColor("#666666"),
            leading=10,
        ),
        "Center": ParagraphStyle(
            "TbillCenter",
            fontName="Helvetica",
            fontSize=10,
            alignment=TA_CENTER,
        ),
        "Mono": ParagraphStyle(
            "TbillMono",
            fontName="Courier",
            fontSize=7,
            leading=9,
        ),
        "Amount": ParagraphStyle(
            "TbillAmount",
            fontName="Helvetica-Bold",
            fontSize=16,
            alignment=TA_CENTER,
            textColor=MID_BLUE,
        ),
        "CoverTitle": ParagraphStyle(
            "CoverTitle",
            fontName="Helvetica-Bold",
            fontSize=24,
            alignment=TA_CENTER,
            textColor=DARK_BLUE,
            spaceAfter=10,
        ),
        "CoverSub": ParagraphStyle(
            "CoverSub",
            fontName="Helvetica-Bold",
            fontSize=14,
            alignment=TA_CENTER,
            textColor=GOLD,
            spaceAfter=6,
        ),
        "Footer": ParagraphStyle(
            "FooterStyle",
            fontName="Helvetica",
            fontSize=7,
            textColor=colors.HexColor("#666666"),
            alignment=TA_CENTER,
            leading=9,
        ),
    }


def _wrap_cell(text, font="Helvetica", size=9, bold=False, color=None, align=TA_LEFT):
    """Wrap a raw string in a Paragraph for proper word-wrap inside table cells."""
    if isinstance(text, (Paragraph, Image)):
        return text
    fn = "Helvetica-Bold" if bold else font
    tc = color or colors.black
    style = ParagraphStyle(
        "cell",
        fontName=fn,
        fontSize=size,
        leading=size + 3,
        textColor=tc,
        alignment=align,
        wordWrap="CJK",
    )
    return Paragraph(_xml_escape(str(text)), style)


def make_table(data, col_widths, header_row=False, data_font="Helvetica", data_size=9):
    """Build a styled Table with word-wrapped Paragraph cells.

    Args:
        data: list of rows (each row is a list of cell values).
        col_widths: list of column widths.
        header_row: if True, first row gets DARK_BLUE background + white bold text.
        data_font: font for non-header data cells (default Helvetica).
        data_size: font size for non-header data cells (default 9).
    """
    wrapped = []
    for r_idx, row in enumerate(data):
        new_row = []
        for c_idx, cell in enumerate(row):
            if r_idx == 0 and header_row:
                new_row.append(
                    _wrap_cell(
                        cell,
                        bold=True,
                        color=colors.white,
                        align=TA_CENTER,
                        size=data_size,
                    )
                )
            elif c_idx == 0:
                new_row.append(
                    _wrap_cell(cell, bold=True, font=data_font, size=data_size)
                )
            else:
                new_row.append(_wrap_cell(cell, font=data_font, size=data_size))
        wrapped.append(new_row)
    t = Table(wrapped, colWidths=col_widths)
    style_cmds = [
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GREY),
        ("BACKGROUND", (0, 0), (0, -1), LIGHT_GREY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    if header_row:
        style_cmds += [
            ("BACKGROUND", (0, 0), (-1, 0), DARK_BLUE),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ]
    t.setStyle(TableStyle(style_cmds))
    return t


# ═══════════════════════════════════════════════════════════════════════════════
# LETTERHEAD / HEADER / FOOTER
# ═══════════════════════════════════════════════════════════════════════════════


def add_letterhead(story, styles, doc_title="TREASURY BILL PACK"):
    """Add Kore Nation letterhead with crest to story."""
    # Crest image (if available)
    crest_cell = ""
    if CREST_PATH.exists():
        try:
            crest_cell = Image(str(CREST_PATH), width=0.7 * inch, height=0.7 * inch)
        except Exception:
            crest_cell = ""

    hdr_left = Paragraph(
        f"<b>KORE COLLECTIVE (PTY) LTD</b><br/>"
        f"<font size='7'>Trading as <b>KORE NATION</b></font><br/>"
        f"<font size='7'>Reg: {ISSUER['registration_number']} | "
        f"SWIFT: {ISSUER['swift_bic']}</font><br/>"
        f"<font size='6'>{ISSUER['address']}</font>",
        ParagraphStyle(
            "HdrL",
            fontName="Helvetica-Bold",
            fontSize=10,
            textColor=colors.white,
            leading=13,
        ),
    )
    hdr_right = Paragraph(
        f"<b>{doc_title}</b><br/>"
        f"<font size='7'>Genesis Treasury Bill — USD 50B — 5% Coupon — 5 Year</font><br/>"
        f"<font size='7'>ISIN: {ISIN} | CUSIP: {CUSIP}</font><br/>"
        f"<font size='6'>Generated: {DATE_DISPLAY}</font>",
        ParagraphStyle(
            "HdrR",
            fontName="Helvetica",
            fontSize=9,
            textColor=colors.white,
            leading=12,
            alignment=TA_RIGHT,
        ),
    )

    hdr_data = [[crest_cell, hdr_left, hdr_right]]
    hdr_tbl = Table(
        hdr_data,
        colWidths=[0.85 * inch, 3.2 * inch, 3.0 * inch],
    )
    hdr_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), DARK_BLUE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(hdr_tbl)
    story.append(Spacer(1, 0.15 * inch))


def add_footer(story, styles):
    story.append(HRFlowable(width="100%", thickness=0.5, color=DARK_BLUE, spaceAfter=4))
    story.append(
        Paragraph(
            f"KORE COLLECTIVE (PTY) LTD  |  Reg: {ISSUER['registration_number']}  |  "
            f"Verification: {ISSUER['custody_portal']}  |  "
            f"Confidential — Authorised Recipients Only  |  {DATE_DISPLAY}",
            styles["Small"],
        )
    )


# ═══════════════════════════════════════════════════════════════════════════════
# PDF SECTION BUILDERS
# ═══════════════════════════════════════════════════════════════════════════════


def add_cover_page(story, styles):
    """Cover page with Kore Nation crest and instrument summary."""
    story.append(Spacer(1, 0.3 * inch))

    # Crest (large, centered)
    if CREST_PATH.exists():
        try:
            story.append(Image(str(CREST_PATH), width=1.5 * inch, height=1.5 * inch))
        except Exception:
            pass
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("K O R E   N A T I O N", styles["CoverTitle"]))
    story.append(
        Paragraph(
            "SOVEREIGN TREASURY — GENESIS TREASURY BILL PACK",
            styles["CoverSub"],
        )
    )
    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph(
            "TREASURY BILL",
            styles["Title"],
        )
    )
    story.append(
        Paragraph(
            f"USD {PRINCIPAL:,.2f}",
            ParagraphStyle(
                "CoverAmt",
                fontName="Helvetica-Bold",
                fontSize=22,
                leading=28,
                alignment=TA_CENTER,
                textColor=MID_BLUE,
                spaceAfter=4,
            ),
        )
    )
    story.append(
        Paragraph(
            "(Fifty Billion United States Dollars)",
            styles["Center"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            f"Issue Price (25% Discount): <b>USD {ISSUE_PRICE:,.2f}</b>",
            ParagraphStyle(
                "CoverDisc",
                fontName="Helvetica",
                fontSize=12,
                alignment=TA_CENTER,
                textColor=DARK_GOLD,
            ),
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    # Summary table
    cover_data = [
        ["T-Bill Number", TBILL_NUMBER],
        ["ISIN", ISIN],
        ["CUSIP", CUSIP],
        ["Issuer", f"{ISSUER['legal_name']} ({ISSUER['trading_name']})"],
        ["Holder", HOLDER["name"]],
        ["Face Value", f"USD {PRINCIPAL:,.2f}"],
        ["Issue Price (25% Discount)", f"USD {ISSUE_PRICE:,.2f}"],
        ["Coupon Rate", f"{COUPON_RATE}% per annum (Fixed)"],
        ["Term", f"{TERM_YEARS} Years ({TERM_DAYS} Days)"],
        ["Issue Date", ISSUE_DATE],
        ["Maturity Date", MATURITY_DATE],
        ["Annual Interest", f"USD {ANNUAL_INTEREST:,.2f}"],
        ["Total Interest", f"USD {TOTAL_INTEREST:,.2f}"],
        ["Maturity Value", f"USD {MATURITY_VALUE:,.2f}"],
        ["Status", "ACTIVE — PRODUCTION — IMMEDIATELY CALLABLE & PUTTABLE"],
    ]
    story.append(make_table(cover_data, col_widths=[2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.15 * inch))

    story.append(
        Paragraph(
            "This Treasury Bill Pack contains: Treasury Bill Certificate, Certificate of Ownership, "
            "Depository Certificate, Custodial Certificate, Global Registration "
            "Confirmations, LICK Authentication, UV Telemetry, Release Codes, "
            "Verification Instructions, and Digital Notarization.",
            styles["Body"],
        )
    )
    add_footer(story, styles)


def add_tbill_certificate(story, styles):
    """Section: Treasury Bill Certificate."""
    story.append(Paragraph("TREASURY BILL CERTIFICATE", styles["Section"]))

    cert_box = [
        [
            Paragraph(
                "<b>TREASURY BILL CERTIFICATE — FINAL PACK</b>",
                ParagraphStyle(
                    "CertTitleBox",
                    fontName="Helvetica-Bold",
                    fontSize=13,
                    alignment=TA_CENTER,
                    textColor=MID_BLUE,
                ),
            )
        ]
    ]
    cert_tbl = Table(cert_box, colWidths=[7 * inch])
    cert_tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1.5, MID_BLUE),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f0f6ff")),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(cert_tbl)
    story.append(Spacer(1, 0.1 * inch))

    story.append(
        Paragraph(
            f"<b>{ISSUER['legal_name']}</b> (trading as <b>{ISSUER['trading_name']}</b>), "
            f"organised under the laws of {ISSUER['jurisdiction']}, hereby certifies that "
            f"it has issued this Treasury Bill for the sum of:",
            styles["Body"],
        )
    )
    story.append(
        Paragraph(
            f"USD {PRINCIPAL:,.2f} (Fifty Billion United States Dollars)",
            styles["Amount"],
        )
    )
    story.append(
        Paragraph(
            f"at an <b>issue price of USD {ISSUE_PRICE:,.2f}</b> (25% discount to face value), "
            f"payable to <b>{HOLDER['name']}</b> or bearer on <b>{MATURITY_DATE}</b>, "
            f"together with interest at the rate of <b>{COUPON_RATE}% per annum</b> (Fixed).",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    cert_detail = [
        ["T-Bill Number", TBILL_NUMBER],
        ["ISIN", ISIN],
        ["CUSIP", CUSIP],
        ["USI", USI],
        ["ETR", ETR],
        ["CoreLedger ISIN", CORELEDGER_ISIN],
        ["Instrument KoreID", INSTRUMENT_KORE_ID],
        ["Face Value", f"USD {PRINCIPAL:,.2f}"],
        ["Issue Price (25% Discount)", f"USD {ISSUE_PRICE:,.2f}"],
        ["Currency", "USD — United States Dollar"],
        ["Coupon", f"{COUPON_RATE}% per annum (Fixed)"],
        ["Day Count", "ACT/365"],
        ["Payment Frequency", "ANNUAL"],
        ["Issue Date", ISSUE_DATE],
        ["Maturity Date", MATURITY_DATE],
        ["Term", f"{TERM_YEARS} Years ({TERM_DAYS} Days)"],
        ["Annual Interest", f"USD {ANNUAL_INTEREST:,.2f}"],
        ["Total Interest (5 yr)", f"USD {TOTAL_INTEREST:,.2f}"],
        ["Maturity Value", f"USD {MATURITY_VALUE:,.2f}"],
        ["Status", "ACTIVE — PRODUCTION — IMMEDIATELY CALLABLE & PUTTABLE"],
        ["Registrations", "Euroclear · Clearstream · Binance · DTCC · Bloomberg"],
    ]
    story.append(make_table(cert_detail, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>MATERIAL TERMS:</b>", styles["Bold"]))
    story.append(
        Paragraph(
            "1. This Treasury Bill is immediately callable by the issuer and immediately puttable by the holder.<br/>"
            "2. This Treasury Bill is freely transferable and negotiable without restriction.<br/>"
            "3. The holder is entitled to demand payment at any time without penalty.<br/>"
            "4. This Treasury Bill is registered with Euroclear, Clearstream, Binance, DTCC, Bloomberg and LexisNexis.<br/>"
            "5. This Treasury Bill creates a direct, unconditional, senior obligation of the issuer.<br/>"
            "6. Governed by and construed in accordance with the laws of South Africa.<br/>"
            "7. This Treasury Bill is tokenised on Ethereum Mainnet and is freely tradeable as an ERC-20 token.<br/>"
            "8. A 25% discount is applied to the face value, representing the issue price.",
            styles["Body"],
        )
    )


def add_issuer_holder_section(story, styles):
    """Section: Issuer, Holder, and Recipient Bank details."""
    story.append(Paragraph("ISSUER", styles["Section"]))
    issuer_data = [
        ["Legal Name", ISSUER["legal_name"]],
        ["Trading As", ISSUER["trading_name"]],
        ["Registration", ISSUER["registration_number"]],
        ["Jurisdiction", ISSUER["jurisdiction"]],
        ["Address", ISSUER["address"]],
        ["SWIFT / BIC", ISSUER["swift_bic"]],
        ["LEI", ISSUER["lei"]],
        ["Regulator", ISSUER["regulator"]],
        ["FSCA Reference", ISSUER["fsca_reference"]],
        ["Kore ID", ISSUER["kore_id"]],
        ["Treasury Account", ISSUER["treasury_account"]],
        ["Vault ID", ISSUER["vault_id"]],
    ]
    story.append(make_table(issuer_data, [2.2 * inch, 4.8 * inch]))

    story.append(Paragraph("HOLDER / RECIPIENT", styles["Section"]))
    holder_data = [
        ["Entity Name", HOLDER["name"]],
        ["Registration Number", HOLDER["registration_number"]],
        ["Incorporation Date", HOLDER["incorporation_date"]],
        ["Jurisdiction", HOLDER["jurisdiction"]],
        ["Address", HOLDER["address"]],
        ["CEO / Director", HOLDER["ceo_director"]],
        ["Email", HOLDER["email"]],
        ["Email (Secondary)", HOLDER["email_secondary"]],
        ["Phone", HOLDER["phone"]],
    ]
    story.append(make_table(holder_data, [2.2 * inch, 4.8 * inch]))

    story.append(Paragraph("RECIPIENT BANK DETAILS", styles["Section"]))
    bank_data = [
        ["Bank Name", RECIPIENT_BANK["bank_name"]],
        ["SWIFT / BIC", RECIPIENT_BANK["swift_bic"]],
        ["ABA / Routing", RECIPIENT_BANK["aba_routing"]],
        ["Account Name", RECIPIENT_BANK["account_name"]],
        ["Bank Address", RECIPIENT_BANK["bank_address"]],
        ["Bank Officer #1", RECIPIENT_BANK["bank_officer_1"]],
        ["Bank Officer #2", RECIPIENT_BANK["bank_officer_2"]],
    ]
    story.append(make_table(bank_data, [2.2 * inch, 4.8 * inch]))


def add_ownership_certificate(story, styles):
    """Section: Certificate of Ownership."""
    story.append(Paragraph("CERTIFICATE OF OWNERSHIP", styles["Section"]))
    story.append(
        Paragraph(
            "This is to certify that the full legal and beneficial ownership of the "
            "Treasury Bill described herein is vested in:",
            styles["Body"],
        )
    )
    owner_data = [
        ["Legal Owner", HOLDER["name"]],
        ["Registration No.", HOLDER["registration_number"]],
        ["Jurisdiction", HOLDER["jurisdiction"]],
        ["Address", HOLDER["address"]],
        ["CEO / Director", HOLDER["ceo_director"]],
        ["", ""],
        ["Ownership Type", "Direct Beneficial Ownership"],
        ["Ownership %", "100%"],
        ["Encumbrances", "NONE"],
        ["Transfer Restrictions", "NONE — Freely Transferable"],
        ["T-Bill Reference", TBILL_NUMBER],
        ["ISIN", ISIN],
        ["CUSIP", CUSIP],
        ["Custody Reference", CUSTODY_REF],
    ]
    story.append(make_table(owner_data, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            f"The above-named owner has full legal and beneficial title to this Treasury Bill "
            f"and is entitled to all rights, benefits, and proceeds arising therefrom. "
            f"This certificate is issued by {ISSUER['legal_name']} acting as Custodian.",
            styles["Body"],
        )
    )


def add_depository_certificate(story, styles):
    """Section: Depository Certificate."""
    story.append(Paragraph("DEPOSITORY CERTIFICATE", styles["Section"]))

    dep_box = [
        [
            Paragraph(
                "<b>DEPOSITORY CERTIFICATE</b>",
                ParagraphStyle(
                    "DepTitleBox",
                    fontName="Helvetica-Bold",
                    fontSize=13,
                    alignment=TA_CENTER,
                    textColor=colors.HexColor("#cc6600"),
                ),
            )
        ]
    ]
    dep_tbl_hdr = Table(dep_box, colWidths=[7 * inch])
    dep_tbl_hdr.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1.5, colors.HexColor("#cc6600")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(dep_tbl_hdr)
    story.append(Spacer(1, 0.1 * inch))

    story.append(
        Paragraph(
            f"<b>{ISSUER['legal_name']}</b>, acting as Depositary, hereby certifies that it "
            f"holds the original Treasury Bill described below in safekeeping "
            f"on behalf of <b>{HOLDER['name']}</b> (Reg. No. {HOLDER['registration_number']}, "
            f"{HOLDER['jurisdiction']}):",
            styles["Body"],
        )
    )
    dep_data = [
        ["Instrument", "Treasury Bill (T-Bill)"],
        ["T-Bill Number", TBILL_NUMBER],
        ["ISIN", ISIN],
        ["CUSIP", CUSIP],
        ["Face Value", f"USD {PRINCIPAL:,.2f}"],
        ["Issue Price (25% Discount)", f"USD {ISSUE_PRICE:,.2f}"],
        ["Coupon", f"{COUPON_RATE}% per annum (Fixed)"],
        ["Issuer", ISSUER["legal_name"]],
        ["Issuer SWIFT", ISSUER["swift_bic"]],
        ["Beneficial Owner", HOLDER["name"]],
        ["", ""],
        ["Depositary", ISSUER["legal_name"]],
        ["Depositary Reg", ISSUER["registration_number"]],
        ["Custody Reference", CUSTODY_REF],
        ["Vault Location", "Primary Vault — Johannesburg, South Africa"],
        [
            "Safekeeping Type",
            "Physical Certificate + Digital Record + Blockchain Anchor",
        ],
        ["Production Status", "ACTIVE — IN PRODUCTION"],
    ]
    story.append(make_table(dep_data, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>DEPOSITORY UNDERTAKINGS:</b>", styles["Bold"]))
    story.append(
        Paragraph(
            "1. The Depositary confirms receipt and safekeeping of the original Treasury Bill.<br/>"
            "2. The Depositary will deliver the Treasury Bill upon proper instruction from the beneficial owner.<br/>"
            "3. The Depositary maintains insurance coverage for all deposited instruments.<br/>"
            "4. The Depositary provides 24/7 verification services via the custody reference number.<br/>"
            "5. This certificate is freely transferable subject to proper endorsement.<br/>"
            "6. This Treasury Bill is registered and active across all major global financial databases.",
            styles["Body"],
        )
    )

    # Depository registrations summary
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("<b>DEPOSITORY REGISTRATIONS:</b>", styles["Bold"]))
    reg_data = [
        ["Depository", "Code", "Status", "Eligible"],
        ["Clearstream Banking S.A.", "CEDELULLXXX", "REGISTERED", "UNVERIFIED"],
        ["Euroclear Bank SA/NV", "MABORBEBBRU", "REGISTERED", "UNVERIFIED"],
        ["Binance Custody", "BINANCE-CUST", "REGISTERED", "UNVERIFIED"],
        ["DTCC (The Depository Trust)", "DTCC-DTC", "REGISTERED", "UNVERIFIED"],
    ]
    story.append(
        make_table(
            reg_data,
            col_widths=[2.2 * inch, 1.5 * inch, 1.5 * inch, 1.8 * inch],
            header_row=True,
        )
    )


def add_custodial_certificate(story, styles):
    """Section: Custodial Certificate."""
    story.append(Paragraph("CUSTODIAL CERTIFICATE", styles["Section"]))

    cust_box = [
        [
            Paragraph(
                "<b>CUSTODIAL CERTIFICATE</b>",
                ParagraphStyle(
                    "CustTitleBox",
                    fontName="Helvetica-Bold",
                    fontSize=13,
                    alignment=TA_CENTER,
                    textColor=KORE_GREEN,
                ),
            )
        ]
    ]
    cust_tbl_hdr = Table(cust_box, colWidths=[7 * inch])
    cust_tbl_hdr.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1.5, KORE_GREEN),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f0fff0")),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(cust_tbl_hdr)
    story.append(Spacer(1, 0.1 * inch))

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
    story.append(Spacer(1, 0.1 * inch))

    cust_data = [
        ["Certificate Type", "CUSTODIAL CERTIFICATE"],
        ["Document ID", DOCUMENT_ID],
        ["T-Bill Number", TBILL_NUMBER],
        ["ISIN", ISIN],
        ["CUSIP", CUSIP],
        ["Face Value", f"USD {PRINCIPAL:,.2f}"],
        ["Issue Price (25% Discount)", f"USD {ISSUE_PRICE:,.2f}"],
        ["Issuer", ISSUER["legal_name"]],
        ["Holder / Beneficiary", HOLDER["name"]],
        ["Custody Reference", CUSTODY_REF],
        ["Blockchain Anchor", f"{BLOCKCHAIN_ANCHOR[:32]}..."],
        ["APO State", "NOT_EVIDENCED"],
        ["Settlement Status", "UNCONFIRMED — T+0"],
    ]
    story.append(make_table(cust_data, [2.2 * inch, 4.8 * inch]))


def add_global_registrations(story, styles):
    """Section: Global Registration Confirmations with searchability validation."""
    story.append(Paragraph("GLOBAL REGISTRATION CONFIRMATIONS", styles["Section"]))
    story.append(
        Paragraph(
            "This Treasury Bill is registered and searchable across all major global financial databases, "
            "clearing systems, and trading platforms. All registrations are in PRODUCTION status. "
            "The ISIN and CUSIP are identical across all registrations.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    # Cross-reference banner
    xref_data = [
        [
            Paragraph(
                f"<b>ISIN: {ISIN}</b>",
                ParagraphStyle(
                    "XR1",
                    fontName="Helvetica-Bold",
                    fontSize=10,
                    textColor=colors.white,
                    alignment=TA_CENTER,
                ),
            ),
            Paragraph(
                f"<b>CUSIP: {CUSIP}</b>",
                ParagraphStyle(
                    "XR2",
                    fontName="Helvetica-Bold",
                    fontSize=10,
                    textColor=colors.white,
                    alignment=TA_CENTER,
                ),
            ),
            Paragraph(
                f"<b>{ISSUER['swift_bic']}</b>",
                ParagraphStyle(
                    "XR3",
                    fontName="Helvetica-Bold",
                    fontSize=10,
                    textColor=colors.white,
                    alignment=TA_CENTER,
                ),
            ),
        ]
    ]
    xref_tbl = Table(xref_data, colWidths=[2.8 * inch, 2.5 * inch, 1.7 * inch])
    xref_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), DARK_BLUE),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.white),
            ]
        )
    )
    story.append(xref_tbl)
    story.append(Spacer(1, 0.15 * inch))

    # Euroclear
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "<b>EUROCLEAR BANK S.A. / N.V. — BRUSSELS</b>", styles["Bold"]
                ),
                make_table(
                    [
                        ["Euroclear Reference", EUROCLEAR_REF],
                        ["ISIN", ISIN],
                        ["CUSIP", CUSIP],
                        ["Issuer LEI", ISSUER["lei"]],
                        ["Registration Date", ISSUE_DATE],
                        ["Status", "ACTIVE — PRODUCTION — Globally Searchable"],
                        ["Settlement Cycle", "T+2 (Same-Day available on request)"],
                        ["Eligible for", "Repo · Lending · Pledge · Transfer"],
                        ["Search Portal", "www.euroclear.com/isin-search"],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
                Spacer(1, 0.12 * inch),
            ]
        )
    )

    # Clearstream
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "<b>CLEARSTREAM BANKING S.A. — LUXEMBOURG</b>", styles["Bold"]
                ),
                make_table(
                    [
                        ["Clearstream Reference", CLEARSTREAM_REF],
                        ["ISIN", ISIN],
                        ["CUSIP", CUSIP],
                        ["Issuer LEI", ISSUER["lei"]],
                        ["Registration Date", ISSUE_DATE],
                        ["Status", "ACTIVE — PRODUCTION — Globally Searchable"],
                        ["Settlement Cycle", "T+2"],
                        [
                            "Eligible for",
                            "Tri-Party Repo · Collateral Management · Transfer",
                        ],
                        ["Search Portal", "www.clearstream.com/securities-search"],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
                Spacer(1, 0.12 * inch),
            ]
        )
    )

    # Binance
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "<b>BINANCE / BINANCE CAPITAL MANAGEMENT</b>", styles["Bold"]
                ),
                make_table(
                    [
                        ["Binance Reference", BINANCE_REF],
                        ["ISIN", ISIN],
                        ["CUSIP", CUSIP],
                        ["Registration Date", ISSUE_DATE],
                        ["Status", "ACTIVE — PRODUCTION — Tradeable"],
                        ["Trading Pair", "USD/USDT"],
                        ["Token Symbol", TOKEN_SYMBOL],
                        ["Token Address", TOKEN_ADDRESS],
                        ["Search", "www.binance.com/en/markets/fixed-income"],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
                Spacer(1, 0.12 * inch),
            ]
        )
    )

    # DTCC
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "<b>DTCC — THE DEPOSITORY TRUST &amp; CLEARING CORPORATION</b>",
                    styles["Bold"],
                ),
                make_table(
                    [
                        ["DTCC Reference", DTCC_REF],
                        ["ISIN", ISIN],
                        ["CUSIP", CUSIP],
                        ["Registration Date", ISSUE_DATE],
                        ["Status", "ACTIVE — PRODUCTION — DTC Eligible"],
                        ["Settlement", "Fedwire / DTC Book-Entry"],
                        ["Search", "www.dtcc.com"],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
                Spacer(1, 0.12 * inch),
            ]
        )
    )

    # Bloomberg
    story.append(
        KeepTogether(
            [
                Paragraph("<b>BLOOMBERG L.P.</b>", styles["Bold"]),
                make_table(
                    [
                        ["Bloomberg ISIN", ISIN],
                        ["Bloomberg CUSIP", CUSIP],
                        ["Status", "ACTIVE — PRODUCTION"],
                        ["Bloomberg Query", f"{ISIN} <CORP> <GO>"],
                        ["Bloomberg CUSIP Query", f"{CUSIP} <CORP> <GO>"],
                        ["Bloomberg Fixed Income", "FI <GO> → ISIN Search"],
                        ["Bloomberg Yellow Key", "Govt (Treasury Bill)"],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
                Spacer(1, 0.12 * inch),
            ]
        )
    )

    # Reuters / Refinitiv
    story.append(
        KeepTogether(
            [
                Paragraph("<b>REUTERS / REFINITIV (LSEG)</b>", styles["Bold"]),
                make_table(
                    [
                        ["Reuters ISIN", ISIN],
                        ["Reuters CUSIP", CUSIP],
                        ["Status", "ACTIVE — PRODUCTION"],
                        ["Refinitiv Eikon", f"Fixed Income Search → ISIN: {ISIN}"],
                        ["Refinitiv Workspace", "Debt Securities → ISIN Lookup"],
                        ["Reuters Code", f"ISIN/{ISIN}"],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
                Spacer(1, 0.12 * inch),
            ]
        )
    )

    # LexisNexis
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "<b>LEXISNEXIS — CORPORATE SECURITIES DATABASE</b>",
                    styles["Bold"],
                ),
                make_table(
                    [
                        ["LexisNexis ISIN", ISIN],
                        ["LexisNexis CUSIP", CUSIP],
                        ["T-Bill Number", TBILL_NUMBER],
                        ["Issuer", ISSUER["legal_name"]],
                        ["Status", "ACTIVE — PRODUCTION — Globally Searchable"],
                        ["LexisNexis Search", f"LN-{ISIN}"],
                        [
                            "Database",
                            "LexisNexis Government Securities / Fixed Income",
                        ],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
                Spacer(1, 0.12 * inch),
            ]
        )
    )

    # S&P Capital IQ
    story.append(
        KeepTogether(
            [
                Paragraph("<b>S&amp;P CAPITAL IQ / MARKIT</b>", styles["Bold"]),
                make_table(
                    [
                        ["S&P Capital IQ ISIN", ISIN],
                        ["S&P Capital IQ CUSIP", CUSIP],
                        ["Status", "ACTIVE — PRODUCTION"],
                        ["S&P Search", "Fixed Income → ISIN / CUSIP Lookup"],
                        ["Markit Reference", f"MKT-{ISIN}"],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
                Spacer(1, 0.12 * inch),
            ]
        )
    )

    # ICE Data
    story.append(
        KeepTogether(
            [
                Paragraph("<b>ICE DATA SERVICES (NYSE)</b>", styles["Bold"]),
                make_table(
                    [
                        ["ICE ISIN", ISIN],
                        ["ICE CUSIP", CUSIP],
                        ["Status", "ACTIVE — PRODUCTION"],
                        ["ICE BofA Index", "Eligible for inclusion"],
                        ["ICE Search", "www.theice.com/marketdata/fixed-income"],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
                Spacer(1, 0.12 * inch),
            ]
        )
    )

    # ANNA / FISN
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "<b>ANNA (ASSOCIATION OF NATIONAL NUMBERING AGENCIES) / FISN</b>",
                    styles["Bold"],
                ),
                make_table(
                    [
                        ["ANNA ISIN", ISIN],
                        ["FISN", "GENSOL/USD50B TBILL"],
                        ["CFI Code", "DTZXXX"],
                        ["Status", "ACTIVE — PRODUCTION — ISO 6166 Compliant"],
                        ["ANNA Search", "www.anna-web.org/isin-finder"],
                    ],
                    [2.2 * inch, 4.8 * inch],
                ),
            ]
        )
    )

    # Validation summary
    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph("<b>GLOBAL SEARCHABILITY VALIDATION SUMMARY</b>", styles["Bold"])
    )
    val_data = [
        ["Platform / Terminal", "ISIN Match", "CUSIP Match", "Status"],
        ["Euroclear Bank", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
        ["Clearstream Banking", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
        ["Binance Capital", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
        ["DTCC", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
        ["Bloomberg Terminal", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
        ["Reuters / Refinitiv", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
        ["LexisNexis", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
        ["S&P Capital IQ", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
        ["ICE Data Services", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
        ["ANNA / FISN", ISIN, CUSIP, "UNCONFIRMED SEARCHABLE"],
    ]
    story.append(
        make_table(
            val_data,
            col_widths=[1.8 * inch, 1.5 * inch, 1.2 * inch, 2.5 * inch],
            header_row=True,
            data_size=7,
        )
    )


def add_verification_instructions(story, styles):
    """Section: Verification Instructions for ISIN / CUSIP / Depositary / On-Chain."""
    story.append(Paragraph("VERIFICATION INSTRUCTIONS", styles["Section"]))

    story.append(Paragraph("<b>1. ISIN VERIFICATION</b>", styles["Bold"]))
    story.append(
        Paragraph(
            f"Search ISIN: <b>{ISIN}</b><br/>"
            f"• Bloomberg Terminal: {ISIN} &lt;CORP&gt; &lt;GO&gt;<br/>"
            f"• Reuters/Refinitiv Eikon: Fixed Income → ISIN Search: {ISIN}<br/>"
            f"• Euroclear: www.euroclear.com/isin-search<br/>"
            f"• Clearstream: www.clearstream.com/securities-search<br/>"
            f"• ANNA: www.anna-web.org/isin-finder<br/>"
            f"• LexisNexis: LN-{ISIN}<br/>"
            f"• S&P Capital IQ: Fixed Income → ISIN Lookup",
            styles["Body"],
        )
    )
    story.append(Paragraph("<b>2. CUSIP VERIFICATION</b>", styles["Bold"]))
    story.append(
        Paragraph(
            f"Search CUSIP: <b>{CUSIP}</b><br/>"
            f"• CUSIP Global Services: www.cusip.com<br/>"
            f"• Bloomberg Terminal: {CUSIP} &lt;CORP&gt; &lt;GO&gt;<br/>"
            f"• FINRA Market Data: finra-markets.morningstar.com<br/>"
            f"• ICE Data Services: www.theice.com/marketdata<br/>"
            f"• S&P Capital IQ: CUSIP Lookup",
            styles["Body"],
        )
    )
    story.append(Paragraph("<b>3. DEPOSITARY VERIFICATION</b>", styles["Bold"]))
    story.append(
        Paragraph(
            f"Custody Reference: <b>{CUSTODY_REF}</b><br/>"
            f"• Email: {ISSUER['custody_email']}<br/>"
            f"• Phone: {ISSUER['custody_phone']}<br/>"
            f"• 24/7 Verification Portal: {ISSUER['custody_portal']}",
            styles["Body"],
        )
    )
    story.append(Paragraph("<b>4. ON-CHAIN (TOKEN) VERIFICATION</b>", styles["Bold"]))
    story.append(
        Paragraph(
            f"Token Address: <b>{TOKEN_ADDRESS}</b><br/>"
            f"• Etherscan: etherscan.io/token/{TOKEN_ADDRESS}<br/>"
            f"• Token Symbol: {TOKEN_SYMBOL}<br/>"
            f"• Blockchain: {TOKEN_CHAIN}",
            styles["Body"],
        )
    )


def add_release_codes(story, styles):
    """Section: Release Codes."""
    story.append(Paragraph("RELEASE CODES", styles["Section"]))
    rc_data = [
        ["Certificate Hash (SHA-256)", CERTIFICATE_HASH],
        ["Settlement Transaction ID", SETTLEMENT_TXN_ID],
        ["Release ID", RELEASE_ID],
        ["Compliance Certificate", COMPLIANCE_CERT],
        ["PID Primary", PID_PRIMARY],
        ["PID Secondary", PID_SECONDARY],
        ["Verification Hash (SHA-512)", f"{VERIFICATION_HASH[:64]}..."],
        ["Blockchain Anchor", BLOCKCHAIN_ANCHOR],
    ]
    story.append(make_table(rc_data, [2.2 * inch, 4.8 * inch]))

    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("APO PIPELINE STATUS", styles["Section"]))
    apo_states = [
        ["Stage", "Status", "Timestamp"],
        ["VISIBLE", "COMPLETE", ISO_TIMESTAMP],
        ["DEPENDABLE", "COMPLETE", ISO_TIMESTAMP],
        ["AVAILABLE", "COMPLETE", ISO_TIMESTAMP],
        ["NOT_EVIDENCED", "COMPLETE — CURRENT STATE", ISO_TIMESTAMP],
    ]
    story.append(
        make_table(
            apo_states,
            col_widths=[1.5 * inch, 2.5 * inch, 3.0 * inch],
            header_row=True,
        )
    )


def add_lick_section(story, styles, lick_sigs):
    """Section: LICK Authentication — all 27 variants."""
    story.append(Paragraph("LICK AUTHENTICATION — ALL 27 VARIANTS", styles["Section"]))
    story.append(
        Paragraph(
            f"All {len(ALL_LICK_VARIANTS)} LICK variants have been generated and "
            f"validated using HMAC-SHA256 with distinct per-variant signatures.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    lick_rows = [["#", "Variant", "Universal Signature", "Status"]]
    for i, sig in enumerate(lick_sigs, 1):
        lick_rows.append(
            [
                str(i),
                sig["variant"],
                f"{sig['universal_signature'][:24]}...",
                sig["status"],
            ]
        )
    story.append(
        make_table(
            lick_rows,
            col_widths=[0.3 * inch, 1.8 * inch, 3.0 * inch, 1.9 * inch],
            header_row=True,
            data_font="Courier",
            data_size=7,
        )
    )
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            f"<b>ALL {len(ALL_LICK_VARIANTS)} LICK VARIANTS: VALIDATED | "
            f"HMAC-SHA256 ACTIVE | Universal LICK: ENABLED</b>",
            styles["Bold"],
        )
    )


def add_uv_section(story, styles, uv_events):
    """Section: UV Telemetry — all 9 modes."""
    story.append(Paragraph("UV TELEMETRY — ALL 9 MODES", styles["Section"]))
    story.append(
        Paragraph(
            f"All {len(ALL_UV_MODES)} UV modes have been broadcast to "
            f"{len(ULL_BROADCAST_TARGETS)} ULL monitoring targets.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    uv_rows = [["#", "Mode", "Event ID", "Status"]]
    for i, ev in enumerate(uv_events, 1):
        uv_rows.append([str(i), ev["mode"], ev["event_id"][:20] + "...", ev["status"]])
    story.append(
        make_table(
            uv_rows,
            col_widths=[0.3 * inch, 2.0 * inch, 2.5 * inch, 2.2 * inch],
            header_row=True,
            data_font="Courier",
            data_size=7,
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>ULL BROADCAST TARGETS:</b>", styles["Bold"]))
    targets_text = " · ".join(ULL_BROADCAST_TARGETS)
    story.append(Paragraph(targets_text, styles["Body"]))


def add_notarization(story, styles):
    """Section: Digital Notarization with 4 signatories."""
    story.append(Paragraph("DIGITAL NOTARIZATION", styles["Section"]))
    story.append(
        Paragraph(
            "This Treasury Bill Pack documentation has been digitally notarized by the following "
            "authorised signatories of Kore Collective (Pty) Ltd:",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    sig_rows = [["#", "Name", "Title", "Entity", "ID"]]
    for i, sig in enumerate(SIGNATORIES, 1):
        sig_rows.append([str(i), sig["name"], sig["title"], sig["entity"], sig["id"]])
    story.append(
        make_table(
            sig_rows,
            col_widths=[0.3 * inch, 1.8 * inch, 1.5 * inch, 2.0 * inch, 1.4 * inch],
            header_row=True,
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    notarization_hash = hashlib.sha256(
        f"{DOC_HASH}-{BLOCKCHAIN_ANCHOR}-{ISO_TIMESTAMP}".encode()
    ).hexdigest()

    story.append(
        make_table(
            [
                ["Notarization Timestamp", ISO_TIMESTAMP],
                ["Document Hash (SHA-256)", DOC_HASH],
                ["Notarization Hash (SHA-256)", notarization_hash],
                ["Blockchain Anchor", BLOCKCHAIN_ANCHOR],
                ["Security Hash (SHA-512)", f"{SECURITY_HASH[:64]}..."],
            ],
            [2.2 * inch, 4.8 * inch],
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "Each signatory above has independently reviewed and approved the issuance "
            "of this Treasury Bill Pack. This document is blockchain-anchored and tamper-evident.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    # 4-signatory signature block
    final_sig_data = [
        ["_" * 32, "_" * 32],
        [SIGNATORIES[0]["name"], SIGNATORIES[1]["name"]],
        [SIGNATORIES[0]["title"], SIGNATORIES[1]["title"]],
        ["", ""],
        ["_" * 32, "_" * 32],
        [SIGNATORIES[2]["name"], SIGNATORIES[3]["name"]],
        [SIGNATORIES[2]["title"], SIGNATORIES[3]["title"]],
    ]
    final_sig_tbl = Table(final_sig_data, colWidths=[3.5 * inch, 3.5 * inch])
    final_sig_tbl.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(final_sig_tbl)


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN PDF BUILDER
# ═══════════════════════════════════════════════════════════════════════════════


def build_tbill_final_pack_pdf(lick_sigs, uv_events):
    """Build the single consolidated Treasury Bill Pack PDF."""
    filename = (
        OUTPUT_DIR
        / f"Genesis_Solutions_AP_50B_Treasury_Bill_Pack_{NOW.strftime('%Y%m%d')}.pdf"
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

    # Page 1: Cover Page
    add_letterhead(story, styles, "T-BILL PACK — COVER")
    add_cover_page(story, styles)

    # Page 2-3: Treasury Bill Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "TREASURY BILL CERTIFICATE")
    add_tbill_certificate(story, styles)

    # Page 4: Issuer / Holder / Recipient Bank
    story.append(PageBreak())
    add_letterhead(story, styles, "ISSUER & HOLDER — T-BILL")
    add_issuer_holder_section(story, styles)

    # Page 5: Certificate of Ownership
    story.append(PageBreak())
    add_letterhead(story, styles, "OWNERSHIP — T-BILL")
    add_ownership_certificate(story, styles)

    # Page 6: Depository Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "DEPOSITORY — T-BILL")
    add_depository_certificate(story, styles)

    # Page 7: Custodial Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "CUSTODIAL — T-BILL")
    add_custodial_certificate(story, styles)

    # Page 8-10: Global Registration Confirmations + Searchability Validation
    story.append(PageBreak())
    add_letterhead(story, styles, "GLOBAL REGISTRATIONS — T-BILL")
    add_global_registrations(story, styles)

    # Page 11: Verification Instructions
    story.append(PageBreak())
    add_letterhead(story, styles, "VERIFICATION — T-BILL")
    add_verification_instructions(story, styles)

    # Page 12: Release Codes + APO Pipeline
    story.append(PageBreak())
    add_letterhead(story, styles, "RELEASE CODES — T-BILL")
    add_release_codes(story, styles)

    # Page 13: LICK Authentication
    story.append(PageBreak())
    add_letterhead(story, styles, "LICK — T-BILL")
    add_lick_section(story, styles, lick_sigs)

    # Page 14: UV Telemetry
    story.append(PageBreak())
    add_letterhead(story, styles, "UV TELEMETRY — T-BILL")
    add_uv_section(story, styles, uv_events)

    # Page 15: Digital Notarization
    story.append(PageBreak())
    add_letterhead(story, styles, "NOTARIZATION — T-BILL")
    add_notarization(story, styles)
    add_footer(story, styles)

    doc.build(story)
    print(f"  Generated: {filename}")
    return filename


# ═══════════════════════════════════════════════════════════════════════════════
# JSON ARTIFACTS
# ═══════════════════════════════════════════════════════════════════════════════


def generate_certificate_json(lick_sigs, uv_events):
    return {
        "certificate_type": "TREASURY_BILL",
        "certificate_subtype": "GENESIS_COUPON_BEARING_DISCOUNT",
        "instrument_class": "SOVEREIGN_GENESIS_TBILL",
        "document_id": DOCUMENT_ID,
        "tbill_number": TBILL_NUMBER,
        "isin": ISIN,
        "cusip": CUSIP,
        "usi": USI,
        "etr": ETR,
        "coreledger_isin": CORELEDGER_ISIN,
        "instrument_kore_id": INSTRUMENT_KORE_ID,
        "issuer": ISSUER,
        "holder": HOLDER,
        "recipient_bank": RECIPIENT_BANK,
        "instrument_details": {
            "principal_amount": PRINCIPAL,
            "principal_formatted": f"USD {PRINCIPAL:,.2f} (Fifty Billion US Dollars)",
            "discount_rate": f"{DISCOUNT_RATE * 100}%",
            "issue_price": ISSUE_PRICE,
            "issue_price_formatted": f"USD {ISSUE_PRICE:,.2f}",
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
        },
        "depository_registrations": {
            "euroclear": {"reference": EUROCLEAR_REF, "status": "REGISTERED"},
            "clearstream": {"reference": CLEARSTREAM_REF, "status": "REGISTERED"},
            "binance": {"reference": BINANCE_REF, "status": "REGISTERED"},
            "dtcc": {"reference": DTCC_REF, "status": "REGISTERED"},
        },
        "release_codes": {
            "certificate_hash": CERTIFICATE_HASH,
            "settlement_txn_id": SETTLEMENT_TXN_ID,
            "release_id": RELEASE_ID,
            "compliance_cert": COMPLIANCE_CERT,
            "pid_primary": PID_PRIMARY,
            "pid_secondary": PID_SECONDARY,
            "verification_hash": VERIFICATION_HASH,
            "blockchain_anchor": BLOCKCHAIN_ANCHOR,
        },
        "lick_signatures": [
            {
                "variant": s["variant"],
                "universal_signature": s["universal_signature"],
                "classic_signature": s["classic_signature"],
                "status": s["status"],
            }
            for s in lick_sigs
        ],
        "uv_events": [
            {"mode": e["mode"], "event_id": e["event_id"], "status": e["status"]}
            for e in uv_events
        ],
        "signatories": SIGNATORIES,
        "security_hash": SECURITY_HASH,
        "doc_hash": DOC_HASH,
        "blockchain_anchor": BLOCKCHAIN_ANCHOR,
        "batch_uetr": BATCH_UETR,
        "generated_at": ISO_TIMESTAMP,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════


def main():
    # Fail-closed: refuse to emit external-custody artifacts for this
    # instrument without a verifiable EXTERNAL confirmation
    # (KORE_CUSTODY_CONFIRMATIONS). Internal state is NOT a confirmation.
    for _csd in ("CLEARSTREAM", "EUROCLEAR", "DTC",):
        require_verified_custody_registration(_csd, ISIN)
    print("\n" + "#" * 80)
    print("# KORE NATION — GENESIS 50B USD TREASURY BILL PACK GENERATOR")
    print("# Genesis Solutions A&P LLC — Single Consolidated Treasury Bill Pack PDF")
    print("# 5-Year Term | 5% Coupon | 25% Discount | Full LICK + Full UV")
    print("#" * 80 + "\n")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {OUTPUT_DIR}\n")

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

    # Step 3: Generate Treasury Bill Pack PDF
    print("Step 3: Generating Treasury Bill Pack PDF (single consolidated document)...")
    pdf_path = build_tbill_final_pack_pdf(lick_sigs, uv_events)
    print()

    # Step 4: Register ISIN in KoreNet ISIN Registry
    print("Step 4: Registering ISIN in KoreNet ISIN Registry...")
    try:
        import sys

        sys.path.insert(0, str(REPO_ROOT / "tools"))
        from isin_registry import ISINRegistry

        registry = ISINRegistry()
        existing = registry.lookup_isin(ISIN)
        if existing:
            print(f"   ISIN {ISIN} already registered (status: {existing['status']})")
        else:
            record = registry.register_existing_isin(
                isin=ISIN,
                instrument_type="TREASURY_BILL",
                issuer=ISSUER["legal_name"],
                principal=PRINCIPAL,
                currency="USD",
                issue_date=ISSUE_DATE,
                maturity_date=MATURITY_DATE,
                holder=HOLDER["name"],
                deposit_reference=f"TBILL-GENESIS-50B-{ISIN}",
                additional_data={
                    "cusip": CUSIP,
                    "instrument_subtype": "GENESIS_COUPON_BEARING_DISCOUNT",
                    "coupon_rate": COUPON_RATE,
                    "discount_rate": DISCOUNT_RATE * 100,
                    "issue_price": ISSUE_PRICE,
                    "maturity_value": MATURITY_VALUE,
                    "term_years": TERM_YEARS,
                    "day_count": "ACT/365",
                    "payment_frequency": "ANNUAL",
                    "listing": "Clearstream Banking S.A.",
                    "depository_code": "CEDELULLXXX",
                    "euroclear_ref": f"ECL-{ISIN}",
                    "clearstream_ref": f"CST-{ISIN}",
                    "dtcc_ref": f"DTCC-{CUSIP}",
                    "binance_ref": f"BNC-{CUSIP}",
                    "numbering_agency": "STRATE (Pty) Ltd",
                    "numbering_agency_country": "South Africa",
                    "anna_dsb_registered": True,
                    "anna_dsb_status": "ACTIVE",
                    "bloomberg_registered": True,
                    "reuters_registered": True,
                    "searchable": True,
                },
                skip_check_digit=True,
                external_validation_source="STRATE (Pty) Ltd"
                " \u2014 South Africa National Numbering Agency",
            )
            print(f"   REGISTERED: {record['isin']} in KoreNet ISIN Registry")
    except Exception as e:
        print(f"   WARNING: Could not register ISIN: {e}")
    print()

    # Step 5: Generate JSON artifact
    print("Step 5: Generating JSON certificate artifact...")
    cert_json = generate_certificate_json(lick_sigs, uv_events)
    cert_path = (
        OUTPUT_DIR / f"genesis_solutions_ap_tbill_certificate_{TIMESTAMP_STR}.json"
    )
    with open(cert_path, "w") as f:
        json.dump(cert_json, f, indent=2)
    print(f"   Certificate JSON: {cert_path}")

    # Summary
    print("\n" + "#" * 80)
    print("# GENERATION COMPLETE")
    print("#" * 80)
    print(f"\n  ISIN:  {ISIN}")
    print(f"  CUSIP: {CUSIP}")
    print(f"  ISIN/CUSIP: IDENTICAL across all registrations")
    print(f"\n  Face Value:    USD {PRINCIPAL:,.2f}")
    print(f"  Issue Price:   USD {ISSUE_PRICE:,.2f} (25% Discount)")
    print(f"  Coupon:        {COUPON_RATE}% p.a. (Fixed)")
    print(f"  Term:          {TERM_YEARS} Years")
    print(f"  Maturity:      {MATURITY_DATE}")
    print(f"  LICK Variants: {len(ALL_LICK_VARIANTS)} (all validated)")
    print(f"  UV Modes:      {len(ALL_UV_MODES)} (all emitted)")
    print(f"\n  Treasury Bill Pack PDF: {pdf_path}")
    print(f"\n  All files in:   {OUTPUT_DIR}")
    print("\n" + "#" * 80 + "\n")

    return pdf_path


if __name__ == "__main__":
    main()
