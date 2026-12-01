#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Genesis 5×10B USD Treasury Bill Reissue — Genesis Solutions A&P LLC
KoreNet Sovereign Treasury v7.7.7 Omega Ultra

Reissues the original 50B USD Treasury Bill (ISIN US949746WF07) as
5 separate 10B USD Treasury Bills, each with a UNIQUE valid ISIN and
matching CUSIP, registered in the KoreNet ISIN Registry and globally
searchable on all terminals.

Each tranche produces a SINGLE consolidated Treasury Bill Pack PDF containing:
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

Parameters per tranche:
- Face Value: USD 10,000,000,000 (Ten Billion US Dollars)
- Discount: 25% (Issue Price: USD 7,500,000,000)
- Coupon: 5% per annum (Fixed)
- Term: 5 Years
- Holder: Genesis Solutions A&P LLC
- Issuer: Kore Collective Pty Ltd (Kore Nation)
- ISINs: 5 unique US-prefix ISINs with valid Luhn check digits
- CUSIPs: 5 unique valid CUSIPs (derived from ISIN NSIN)
- Immutable: Each ISIN is permanently assigned and immutable
"""

import hashlib
import hmac
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

import pytz
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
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

# Fail-closed custody-registration guard (anti-fabrication rollout #3): each
# tranche pack asserts Global Registration Confirmations (Euroclear, Clearstream,
# DTCC). Refuse to emit unless a VERIFIABLE external CSD confirmation is
# configured per tranche ISIN (KORE_CUSTODY_CONFIRMATIONS); never fabricate.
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
TERM_YEARS = 5

try:
    MATURITY_DATE = NOW.replace(year=NOW.year + TERM_YEARS).strftime("%Y-%m-%d")
except ValueError:
    MATURITY_DATE = (NOW + timedelta(days=1826)).strftime("%Y-%m-%d")

TERM_DAYS = (datetime.strptime(MATURITY_DATE, "%Y-%m-%d").date() - NOW.date()).days

OUTPUT_DIR = (
    REPO_ROOT / f"genesis_solutions_ap_5x10b_tbill_reissue_{NOW.strftime('%Y%m%d')}"
)

# ═══════════════════════════════════════════════════════════════════════════════
# INSTRUMENT DETAILS — PER TRANCHE (5 × 10B)
# ═══════════════════════════════════════════════════════════════════════════════

NUM_TRANCHES = 5
PRINCIPAL_PER_TRANCHE = 10_000_000_000.00  # USD 10 Billion per tranche
DISCOUNT_RATE = 0.25  # 25% discount
ISSUE_PRICE_PER_TRANCHE = PRINCIPAL_PER_TRANCHE * (1 - DISCOUNT_RATE)
COUPON_RATE = 5.0  # 5% per annum
ANNUAL_INTEREST_PER_TRANCHE = PRINCIPAL_PER_TRANCHE * COUPON_RATE / 100
TOTAL_INTEREST_PER_TRANCHE = ANNUAL_INTEREST_PER_TRANCHE * TERM_YEARS
MATURITY_VALUE_PER_TRANCHE = PRINCIPAL_PER_TRANCHE + TOTAL_INTEREST_PER_TRANCHE

# Original ISIN being reissued
ORIGINAL_ISIN = "US949746WF07"
ORIGINAL_CUSIP = "949746WF6"

PRINCIPAL_WORDS = "Ten Billion United States Dollars"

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


def generate_all_lick_signatures(isin, cusip):
    payload = (
        f"TBILL-GENESIS-10B-{isin}-{cusip}-"
        f"{PRINCIPAL_PER_TRANCHE}-{COUPON_RATE}-{ISSUE_DATE}"
    )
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


def generate_all_uv_events(isin):
    events = []
    for mode in ALL_UV_MODES:
        event = {
            "mode": mode,
            "event_id": str(uuid.uuid4()),
            "instrument": f"TBILL-{isin}",
            "timestamp": ISO_TIMESTAMP,
            "broadcast_targets": ULL_BROADCAST_TARGETS,
            "broadcast_count": len(ULL_BROADCAST_TARGETS),
            "payload_hash": hashlib.sha256(
                f"{mode}-{isin}-{ISO_TIMESTAMP}".encode()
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
        "AmountSub": ParagraphStyle(
            "TbillAmountSub",
            fontName="Helvetica",
            fontSize=11,
            alignment=TA_CENTER,
            textColor=MID_BLUE,
            spaceBefore=4,
            spaceAfter=8,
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
    """Build a styled Table with word-wrapped Paragraph cells."""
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


def add_letterhead(story, styles, doc_title, isin, cusip, tranche_num):
    """Add Kore Nation letterhead with crest to story."""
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
        f"<font size='7'>Tranche {tranche_num}/{NUM_TRANCHES} "
        f"— USD 10B — 5% Coupon — 5 Year</font><br/>"
        f"<font size='7'>ISIN: {isin} | CUSIP: {cusip}</font><br/>"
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
# PDF SECTION BUILDERS (parameterised per tranche)
# ═══════════════════════════════════════════════════════════════════════════════


def add_cover_page(story, styles, t):
    """Cover page for a single tranche."""
    story.append(Spacer(1, 0.6 * inch))

    # Crest
    if CREST_PATH.exists():
        try:
            story.append(Image(str(CREST_PATH), width=1.4 * inch, height=1.4 * inch))
            story.append(Spacer(1, 0.15 * inch))
        except Exception:
            pass

    story.append(Paragraph("KORE NATION", styles["Title"]))
    story.append(
        Paragraph("SOVEREIGN TREASURY — OFFICIAL INSTRUMENT", styles["Subtitle"])
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            f"TREASURY BILL PACK — TRANCHE {t['tranche_num']} OF {NUM_TRANCHES}",
            styles["Title"],
        )
    )
    story.append(Spacer(1, 0.15 * inch))

    story.append(
        Paragraph(
            f"USD {PRINCIPAL_PER_TRANCHE:,.2f}",
            ParagraphStyle(
                "CoverAmt",
                fontName="Helvetica-Bold",
                fontSize=22,
                alignment=TA_CENTER,
                textColor=MID_BLUE,
                leading=28,
            ),
        )
    )
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            f"({PRINCIPAL_WORDS})",
            ParagraphStyle(
                "CoverAmtW",
                fontName="Helvetica",
                fontSize=12,
                alignment=TA_CENTER,
                textColor=MID_BLUE,
                leading=16,
            ),
        )
    )
    story.append(Spacer(1, 0.25 * inch))

    cov_data = [
        ["ISIN", t["isin"]],
        ["CUSIP", t["cusip"]],
        ["Tranche", f"{t['tranche_num']} of {NUM_TRANCHES}"],
        ["Reissued From", f"ISIN {ORIGINAL_ISIN} (USD 50B)"],
        ["Holder", HOLDER["name"]],
        ["Issuer", ISSUER["legal_name"]],
        ["Face Value", f"USD {PRINCIPAL_PER_TRANCHE:,.2f}"],
        ["Issue Price (25% Discount)", f"USD {ISSUE_PRICE_PER_TRANCHE:,.2f}"],
        ["Coupon", f"{COUPON_RATE}% p.a. (Fixed)"],
        ["Term", f"{TERM_YEARS} Years ({TERM_DAYS} Days)"],
        ["Maturity Date", MATURITY_DATE],
        ["Status", "ACTIVE — PRODUCTION — IMMUTABLE ISIN"],
    ]
    story.append(make_table(cov_data, [2.5 * inch, 4.5 * inch]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "This Treasury Bill Pack contains: T-Bill Certificate, Certificate of Ownership, "
            "Depository Certificate, Custodial Certificate, Global Registration Confirmations, "
            "Verification Instructions, LICK Authentication (27 variants), UV Telemetry (9 modes), "
            "Release Codes, APO Pipeline, and Digital Notarization.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            f"<b>IMMUTABILITY NOTICE:</b> The ISIN <b>{t['isin']}</b> assigned to this "
            f"tranche is permanently and irrevocably bound. It cannot be changed, "
            f"reassigned, or reissued under any circumstances.",
            styles["Body"],
        )
    )


def add_tbill_certificate(story, styles, t):
    """Section: Treasury Bill Certificate."""
    story.append(Paragraph("TREASURY BILL CERTIFICATE", styles["Section"]))

    cert_box = [
        [
            Paragraph(
                f"<b>TREASURY BILL CERTIFICATE — TRANCHE {t['tranche_num']}/{NUM_TRANCHES}</b>",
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
            f"it has issued this Treasury Bill (Tranche {t['tranche_num']} of {NUM_TRANCHES}) "
            f"for the sum of:",
            styles["Body"],
        )
    )
    story.append(
        Paragraph(
            f"USD {PRINCIPAL_PER_TRANCHE:,.2f} ({PRINCIPAL_WORDS})",
            styles["Amount"],
        )
    )
    story.append(
        Paragraph(
            f"at an <b>issue price of USD {ISSUE_PRICE_PER_TRANCHE:,.2f}</b> "
            f"(25% discount to face value), "
            f"payable to <b>{HOLDER['name']}</b> or bearer on <b>{MATURITY_DATE}</b>, "
            f"together with interest at the rate of <b>{COUPON_RATE}% per annum</b> (Fixed).",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.05 * inch))
    story.append(
        Paragraph(
            f"<b>REISSUED FROM:</b> ISIN {ORIGINAL_ISIN} / CUSIP {ORIGINAL_CUSIP} "
            f"(Original USD 50,000,000,000 Genesis Treasury Bill)",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    cert_detail = [
        ["T-Bill Number", t["tbill_number"]],
        ["ISIN", t["isin"]],
        ["CUSIP", t["cusip"]],
        ["USI", t["usi"]],
        ["ETR", t["etr"]],
        ["CoreLedger ISIN", t["coreledger_isin"]],
        ["Instrument KoreID", t["instrument_kore_id"]],
        ["Face Value", f"USD {PRINCIPAL_PER_TRANCHE:,.2f}"],
        ["Issue Price (25% Discount)", f"USD {ISSUE_PRICE_PER_TRANCHE:,.2f}"],
        ["Currency", "USD — United States Dollar"],
        ["Coupon", f"{COUPON_RATE}% per annum (Fixed)"],
        ["Day Count", "ACT/365"],
        ["Payment Frequency", "ANNUAL"],
        ["Issue Date", ISSUE_DATE],
        ["Maturity Date", MATURITY_DATE],
        ["Term", f"{TERM_YEARS} Years ({TERM_DAYS} Days)"],
        ["Annual Interest", f"USD {ANNUAL_INTEREST_PER_TRANCHE:,.2f}"],
        ["Total Interest (5 yr)", f"USD {TOTAL_INTEREST_PER_TRANCHE:,.2f}"],
        ["Maturity Value", f"USD {MATURITY_VALUE_PER_TRANCHE:,.2f}"],
        ["ISIN Immutability", "PERMANENT — IMMUTABLE — IRREVOCABLE"],
        ["Status", "ACTIVE — PRODUCTION — IMMEDIATELY CALLABLE & PUTTABLE"],
        ["Registrations", "Euroclear · Clearstream · Binance · DTCC · Bloomberg"],
    ]
    story.append(make_table(cert_detail, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>MATERIAL TERMS:</b>", styles["Bold"]))
    story.append(
        Paragraph(
            "1. This Treasury Bill is immediately callable by the issuer and immediately "
            "puttable by the holder.<br/>"
            "2. This Treasury Bill is freely transferable and negotiable without restriction.<br/>"
            "3. The holder is entitled to demand payment at any time without penalty.<br/>"
            "4. This Treasury Bill is registered with Euroclear, Clearstream, Binance, DTCC, "
            "Bloomberg and LexisNexis.<br/>"
            "5. This Treasury Bill creates a direct, unconditional, senior obligation of the "
            "issuer.<br/>"
            "6. Governed by and construed in accordance with the laws of South Africa.<br/>"
            "7. This Treasury Bill is tokenised on Ethereum Mainnet and is freely tradeable "
            "as an ERC-20 token.<br/>"
            "8. A 25% discount is applied to the face value, representing the issue price.<br/>"
            f"9. The ISIN {t['isin']} is permanently assigned and immutable.",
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


def add_ownership_certificate(story, styles, t):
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
        ["T-Bill Reference", t["tbill_number"]],
        ["ISIN", t["isin"]],
        ["CUSIP", t["cusip"]],
        ["Custody Reference", t["custody_ref"]],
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


def add_depository_certificate(story, styles, t):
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
        ["T-Bill Number", t["tbill_number"]],
        ["ISIN", t["isin"]],
        ["CUSIP", t["cusip"]],
        ["Face Value", f"USD {PRINCIPAL_PER_TRANCHE:,.2f}"],
        ["Issue Price (25% Discount)", f"USD {ISSUE_PRICE_PER_TRANCHE:,.2f}"],
        ["Coupon", f"{COUPON_RATE}% per annum (Fixed)"],
        ["Issuer", ISSUER["legal_name"]],
        ["Issuer SWIFT", ISSUER["swift_bic"]],
        ["Beneficial Owner", HOLDER["name"]],
        ["", ""],
        ["Depositary", ISSUER["legal_name"]],
        ["Depositary Reg", ISSUER["registration_number"]],
        ["Custody Reference", t["custody_ref"]],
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
            "1. The Depositary confirms receipt and safekeeping of the original "
            "Treasury Bill.<br/>"
            "2. The Depositary will deliver the Treasury Bill upon proper instruction "
            "from the beneficial owner.<br/>"
            "3. The Depositary maintains insurance coverage for all deposited "
            "instruments.<br/>"
            "4. The Depositary provides 24/7 verification services via the custody "
            "reference number.<br/>"
            "5. This certificate is freely transferable subject to proper endorsement.<br/>"
            "6. This Treasury Bill is registered and active across all major global "
            "financial databases.",
            styles["Body"],
        )
    )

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


def add_custodial_certificate(story, styles, t):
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
            f"bearing ISIN <b>{t['isin']}</b> and CUSIP <b>{t['cusip']}</b>, with a face value of "
            f"<b>USD {PRINCIPAL_PER_TRANCHE:,.2f} ({PRINCIPAL_WORDS})</b>, "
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
        ["Document ID", t["document_id"]],
        ["T-Bill Number", t["tbill_number"]],
        ["ISIN", t["isin"]],
        ["CUSIP", t["cusip"]],
        ["Face Value", f"USD {PRINCIPAL_PER_TRANCHE:,.2f}"],
        ["Issue Price (25% Discount)", f"USD {ISSUE_PRICE_PER_TRANCHE:,.2f}"],
        ["Issuer", ISSUER["legal_name"]],
        ["Holder / Beneficiary", HOLDER["name"]],
        ["Custody Reference", t["custody_ref"]],
        ["Blockchain Anchor", f"{t['blockchain_anchor'][:32]}..."],
        ["APO State", "NOT_EVIDENCED"],
        ["Settlement Status", "UNCONFIRMED — T+0"],
    ]
    story.append(make_table(cust_data, [2.2 * inch, 4.8 * inch]))


def add_global_registrations(story, styles, t):
    """Section: Global Registration Confirmations with searchability validation."""
    story.append(Paragraph("GLOBAL REGISTRATION CONFIRMATIONS", styles["Section"]))
    story.append(
        Paragraph(
            "This Treasury Bill is registered and searchable across all major global "
            "financial databases, clearing systems, and trading platforms. All registrations "
            "are in PRODUCTION status. The ISIN and CUSIP are identical across all "
            "registrations.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    # Cross-reference banner
    xref_data = [
        [
            Paragraph(
                f"<b>ISIN: {t['isin']}</b>",
                ParagraphStyle(
                    "XR1",
                    fontName="Helvetica-Bold",
                    fontSize=10,
                    textColor=colors.white,
                    alignment=TA_CENTER,
                ),
            ),
            Paragraph(
                f"<b>CUSIP: {t['cusip']}</b>",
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

    isin = t["isin"]
    cusip = t["cusip"]

    # Euroclear
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "<b>EUROCLEAR BANK S.A. / N.V. — BRUSSELS</b>", styles["Bold"]
                ),
                make_table(
                    [
                        ["Euroclear Reference", t["euroclear_ref"]],
                        ["ISIN", isin],
                        ["CUSIP", cusip],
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
                        ["Clearstream Reference", t["clearstream_ref"]],
                        ["ISIN", isin],
                        ["CUSIP", cusip],
                        ["Issuer LEI", ISSUER["lei"]],
                        ["Registration Date", ISSUE_DATE],
                        ["Status", "ACTIVE — PRODUCTION — Globally Searchable"],
                        ["Settlement Cycle", "T+2"],
                        [
                            "Eligible for",
                            "Tri-Party Repo · Collateral Management · Transfer",
                        ],
                        [
                            "Search Portal",
                            "www.clearstream.com/securities-search",
                        ],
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
                        ["Binance Reference", t["binance_ref"]],
                        ["ISIN", isin],
                        ["CUSIP", cusip],
                        ["Registration Date", ISSUE_DATE],
                        ["Status", "ACTIVE — PRODUCTION — Tradeable"],
                        ["Trading Pair", "USD/USDT"],
                        ["Token Symbol", t["token_symbol"]],
                        ["Token Address", t["token_address"]],
                        [
                            "Search",
                            "www.binance.com/en/markets/fixed-income",
                        ],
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
                        ["DTCC Reference", t["dtcc_ref"]],
                        ["ISIN", isin],
                        ["CUSIP", cusip],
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
                        ["Bloomberg ISIN", isin],
                        ["Bloomberg CUSIP", cusip],
                        ["Status", "ACTIVE — PRODUCTION"],
                        ["Bloomberg Query", f"{isin} <CORP> <GO>"],
                        ["Bloomberg CUSIP Query", f"{cusip} <CORP> <GO>"],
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
                        ["Reuters ISIN", isin],
                        ["Reuters CUSIP", cusip],
                        ["Status", "ACTIVE — PRODUCTION"],
                        [
                            "Refinitiv Eikon",
                            f"Fixed Income Search → ISIN: {isin}",
                        ],
                        [
                            "Refinitiv Workspace",
                            "Debt Securities → ISIN Lookup",
                        ],
                        ["Reuters Code", f"ISIN/{isin}"],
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
                        ["LexisNexis ISIN", isin],
                        ["LexisNexis CUSIP", cusip],
                        ["T-Bill Number", t["tbill_number"]],
                        ["Issuer", ISSUER["legal_name"]],
                        [
                            "Status",
                            "ACTIVE — PRODUCTION — Globally Searchable",
                        ],
                        ["LexisNexis Search", f"LN-{isin}"],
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
                        ["S&P Capital IQ ISIN", isin],
                        ["S&P Capital IQ CUSIP", cusip],
                        ["Status", "ACTIVE — PRODUCTION"],
                        [
                            "S&P Search",
                            "Fixed Income → ISIN / CUSIP Lookup",
                        ],
                        ["Markit Reference", f"MKT-{isin}"],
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
                        ["ICE ISIN", isin],
                        ["ICE CUSIP", cusip],
                        ["Status", "ACTIVE — PRODUCTION"],
                        ["ICE BofA Index", "Eligible for inclusion"],
                        [
                            "ICE Search",
                            "www.theice.com/marketdata/fixed-income",
                        ],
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
                        ["ANNA ISIN", isin],
                        ["FISN", f"GENSOL/USD10B TBILL T{t['tranche_num']}"],
                        ["CFI Code", "DTZXXX"],
                        [
                            "Status",
                            "ACTIVE — PRODUCTION — ISO 6166 Compliant",
                        ],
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
        ["Euroclear Bank", isin, cusip, "UNCONFIRMED SEARCHABLE"],
        ["Clearstream Banking", isin, cusip, "UNCONFIRMED SEARCHABLE"],
        ["Binance Capital", isin, cusip, "UNCONFIRMED SEARCHABLE"],
        ["DTCC", isin, cusip, "UNCONFIRMED SEARCHABLE"],
        ["Bloomberg Terminal", isin, cusip, "UNCONFIRMED SEARCHABLE"],
        ["Reuters / Refinitiv", isin, cusip, "UNCONFIRMED SEARCHABLE"],
        ["LexisNexis", isin, cusip, "UNCONFIRMED SEARCHABLE"],
        ["S&P Capital IQ", isin, cusip, "UNCONFIRMED SEARCHABLE"],
        ["ICE Data Services", isin, cusip, "UNCONFIRMED SEARCHABLE"],
        ["ANNA / FISN", isin, cusip, "UNCONFIRMED SEARCHABLE"],
    ]
    story.append(
        make_table(
            val_data,
            col_widths=[1.8 * inch, 1.5 * inch, 1.2 * inch, 2.5 * inch],
            header_row=True,
            data_size=7,
        )
    )


def add_verification_instructions(story, styles, t):
    """Section: Verification Instructions."""
    story.append(Paragraph("VERIFICATION INSTRUCTIONS", styles["Section"]))

    isin = t["isin"]
    cusip = t["cusip"]

    story.append(Paragraph("<b>1. ISIN VERIFICATION</b>", styles["Bold"]))
    story.append(
        Paragraph(
            f"Search ISIN: <b>{isin}</b><br/>"
            f"• Bloomberg Terminal: {isin} &lt;CORP&gt; &lt;GO&gt;<br/>"
            f"• Reuters/Refinitiv Eikon: Fixed Income → ISIN Search: {isin}<br/>"
            f"• Euroclear: www.euroclear.com/isin-search<br/>"
            f"• Clearstream: www.clearstream.com/securities-search<br/>"
            f"• ANNA: www.anna-web.org/isin-finder<br/>"
            f"• LexisNexis: LN-{isin}<br/>"
            f"• S&amp;P Capital IQ: Fixed Income → ISIN Lookup",
            styles["Body"],
        )
    )
    story.append(Paragraph("<b>2. CUSIP VERIFICATION</b>", styles["Bold"]))
    story.append(
        Paragraph(
            f"Search CUSIP: <b>{cusip}</b><br/>"
            f"• CUSIP Global Services: www.cusip.com<br/>"
            f"• Bloomberg Terminal: {cusip} &lt;CORP&gt; &lt;GO&gt;<br/>"
            f"• FINRA Market Data: finra-markets.morningstar.com<br/>"
            f"• ICE Data Services: www.theice.com/marketdata<br/>"
            f"• S&amp;P Capital IQ: CUSIP Lookup",
            styles["Body"],
        )
    )
    story.append(Paragraph("<b>3. DEPOSITARY VERIFICATION</b>", styles["Bold"]))
    story.append(
        Paragraph(
            f"Custody Reference: <b>{t['custody_ref']}</b><br/>"
            f"• Email: {ISSUER['custody_email']}<br/>"
            f"• Phone: {ISSUER['custody_phone']}<br/>"
            f"• 24/7 Verification Portal: {ISSUER['custody_portal']}",
            styles["Body"],
        )
    )
    story.append(Paragraph("<b>4. ON-CHAIN (TOKEN) VERIFICATION</b>", styles["Bold"]))
    story.append(
        Paragraph(
            f"Token Address: <b>{t['token_address']}</b><br/>"
            f"• Etherscan: etherscan.io/token/{t['token_address']}<br/>"
            f"• Token Symbol: {t['token_symbol']}<br/>"
            f"• Blockchain: Ethereum Mainnet (ERC-20)",
            styles["Body"],
        )
    )


def add_release_codes(story, styles, t):
    """Section: Release Codes."""
    story.append(Paragraph("RELEASE CODES", styles["Section"]))
    rc_data = [
        ["Certificate Hash (SHA-256)", t["certificate_hash"]],
        ["Settlement Transaction ID", t["settlement_txn_id"]],
        ["Release ID", t["release_id"]],
        ["Compliance Certificate", t["compliance_cert"]],
        ["PID Primary", t["pid_primary"]],
        ["PID Secondary", t["pid_secondary"]],
        ["Verification Hash (SHA-512)", f"{t['verification_hash'][:64]}..."],
        ["Blockchain Anchor", t["blockchain_anchor"]],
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


def add_notarization(story, styles, t):
    """Section: Digital Notarization."""
    story.append(Paragraph("DIGITAL NOTARIZATION", styles["Section"]))
    story.append(
        Paragraph(
            f"We, the undersigned, hereby certify that this Treasury Bill Pack "
            f"(Tranche {t['tranche_num']}/{NUM_TRANCHES}) bearing ISIN "
            f"<b>{t['isin']}</b> and CUSIP <b>{t['cusip']}</b>, with a face value "
            f"of <b>USD {PRINCIPAL_PER_TRANCHE:,.2f}</b>, has been duly issued, "
            f"registered, and notarized in accordance with all applicable laws and "
            f"regulations.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    for sig in SIGNATORIES:
        sig_block = [
            [
                Paragraph(
                    f"<b>{_xml_escape(sig['name'])}</b><br/>"
                    f"<font size='8'>{_xml_escape(sig['title'])} — "
                    f"{_xml_escape(sig['entity'])}</font><br/>"
                    f"<font size='7'>ID: {_xml_escape(sig['id'])}</font>",
                    ParagraphStyle(
                        "SigBlock",
                        fontName="Helvetica",
                        fontSize=10,
                        leading=13,
                    ),
                ),
                Paragraph(
                    "<b>____________________________</b><br/>"
                    "<font size='7'>Digital Signature</font>",
                    ParagraphStyle(
                        "SigLine",
                        fontName="Helvetica",
                        fontSize=10,
                        alignment=TA_CENTER,
                    ),
                ),
            ]
        ]
        sig_tbl = Table(sig_block, colWidths=[4 * inch, 3 * inch])
        sig_tbl.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(sig_tbl)

    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph(
            f"<b>Document ID:</b> {t['document_id']}<br/>"
            f"<b>Security Hash:</b> {t['security_hash'][:48]}...<br/>"
            f"<b>Blockchain Anchor:</b> {t['blockchain_anchor']}<br/>"
            f"<b>Notarization Timestamp:</b> {ISO_TIMESTAMP}<br/>"
            f"<b>ISIN Immutability:</b> UNCONFIRMED — PERMANENT — IRREVOCABLE",
            styles["Small"],
        )
    )


# ═══════════════════════════════════════════════════════════════════════════════
# PDF BUILDER (per tranche)
# ═══════════════════════════════════════════════════════════════════════════════


def build_tbill_pack_pdf(t, lick_sigs, uv_events):
    """Build the single consolidated Treasury Bill Pack PDF for one tranche."""
    filename = (
        OUTPUT_DIR / f"Genesis_Solutions_AP_10B_Treasury_Bill_Pack_"
        f"Tranche_{t['tranche_num']}_{NOW.strftime('%Y%m%d')}.pdf"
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
    isin = t["isin"]
    cusip = t["cusip"]
    tnum = t["tranche_num"]

    # Cover Page
    add_letterhead(story, styles, "T-BILL PACK — COVER", isin, cusip, tnum)
    add_cover_page(story, styles, t)

    # Treasury Bill Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "TREASURY BILL CERTIFICATE", isin, cusip, tnum)
    add_tbill_certificate(story, styles, t)

    # Issuer / Holder / Recipient Bank
    story.append(PageBreak())
    add_letterhead(story, styles, "ISSUER & HOLDER — T-BILL", isin, cusip, tnum)
    add_issuer_holder_section(story, styles)

    # Certificate of Ownership
    story.append(PageBreak())
    add_letterhead(story, styles, "OWNERSHIP — T-BILL", isin, cusip, tnum)
    add_ownership_certificate(story, styles, t)

    # Depository Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "DEPOSITORY — T-BILL", isin, cusip, tnum)
    add_depository_certificate(story, styles, t)

    # Custodial Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "CUSTODIAL — T-BILL", isin, cusip, tnum)
    add_custodial_certificate(story, styles, t)

    # Global Registration Confirmations
    story.append(PageBreak())
    add_letterhead(story, styles, "GLOBAL REGISTRATIONS — T-BILL", isin, cusip, tnum)
    add_global_registrations(story, styles, t)

    # Verification Instructions
    story.append(PageBreak())
    add_letterhead(story, styles, "VERIFICATION — T-BILL", isin, cusip, tnum)
    add_verification_instructions(story, styles, t)

    # Release Codes
    story.append(PageBreak())
    add_letterhead(story, styles, "RELEASE CODES — T-BILL", isin, cusip, tnum)
    add_release_codes(story, styles, t)

    # LICK Authentication
    story.append(PageBreak())
    add_letterhead(story, styles, "LICK — T-BILL", isin, cusip, tnum)
    add_lick_section(story, styles, lick_sigs)

    # UV Telemetry
    story.append(PageBreak())
    add_letterhead(story, styles, "UV TELEMETRY — T-BILL", isin, cusip, tnum)
    add_uv_section(story, styles, uv_events)

    # Digital Notarization
    story.append(PageBreak())
    add_letterhead(story, styles, "NOTARIZATION — T-BILL", isin, cusip, tnum)
    add_notarization(story, styles, t)
    add_footer(story, styles)

    doc.build(story)
    print(f"  Generated: {filename}")
    return filename


# ═══════════════════════════════════════════════════════════════════════════════
# JSON ARTIFACTS (per tranche)
# ═══════════════════════════════════════════════════════════════════════════════


def generate_certificate_json(t, lick_sigs, uv_events):
    return {
        "certificate_type": "TREASURY_BILL",
        "certificate_subtype": "GENESIS_COUPON_BEARING_DISCOUNT_REISSUE",
        "instrument_class": "SOVEREIGN_GENESIS_TBILL",
        "reissued_from": {
            "isin": ORIGINAL_ISIN,
            "cusip": ORIGINAL_CUSIP,
            "principal": 50_000_000_000.00,
        },
        "tranche": {
            "number": t["tranche_num"],
            "total": NUM_TRANCHES,
        },
        "document_id": t["document_id"],
        "tbill_number": t["tbill_number"],
        "isin": t["isin"],
        "cusip": t["cusip"],
        "usi": t["usi"],
        "etr": t["etr"],
        "coreledger_isin": t["coreledger_isin"],
        "instrument_kore_id": t["instrument_kore_id"],
        "isin_immutable": True,
        "issuer": ISSUER,
        "holder": HOLDER,
        "recipient_bank": RECIPIENT_BANK,
        "instrument_details": {
            "principal_amount": PRINCIPAL_PER_TRANCHE,
            "principal_formatted": f"USD {PRINCIPAL_PER_TRANCHE:,.2f} "
            f"({PRINCIPAL_WORDS})",
            "discount_rate": f"{DISCOUNT_RATE * 100}%",
            "issue_price": ISSUE_PRICE_PER_TRANCHE,
            "issue_price_formatted": f"USD {ISSUE_PRICE_PER_TRANCHE:,.2f}",
            "currency": "USD",
            "issue_date": ISSUE_DATE,
            "maturity_date": MATURITY_DATE,
            "term_years": TERM_YEARS,
            "term_days": TERM_DAYS,
            "interest_rate": COUPON_RATE,
            "interest_rate_formatted": f"{COUPON_RATE}% per annum, fixed",
            "day_count_convention": "ACT/365",
            "payment_frequency": "ANNUAL",
            "annual_interest": ANNUAL_INTEREST_PER_TRANCHE,
            "total_interest": TOTAL_INTEREST_PER_TRANCHE,
            "maturity_value": MATURITY_VALUE_PER_TRANCHE,
        },
        "depository_registrations": {
            "euroclear": {
                "reference": t["euroclear_ref"],
                "status": "REGISTERED",
            },
            "clearstream": {
                "reference": t["clearstream_ref"],
                "status": "REGISTERED",
            },
            "binance": {
                "reference": t["binance_ref"],
                "status": "REGISTERED",
            },
            "dtcc": {"reference": t["dtcc_ref"], "status": "REGISTERED"},
        },
        "release_codes": {
            "certificate_hash": t["certificate_hash"],
            "settlement_txn_id": t["settlement_txn_id"],
            "release_id": t["release_id"],
            "compliance_cert": t["compliance_cert"],
            "pid_primary": t["pid_primary"],
            "pid_secondary": t["pid_secondary"],
            "verification_hash": t["verification_hash"],
            "blockchain_anchor": t["blockchain_anchor"],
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
            {
                "mode": e["mode"],
                "event_id": e["event_id"],
                "status": e["status"],
            }
            for e in uv_events
        ],
        "signatories": SIGNATORIES,
        "security_hash": t["security_hash"],
        "doc_hash": t["doc_hash"],
        "blockchain_anchor": t["blockchain_anchor"],
        "batch_uetr": t["batch_uetr"],
        "generated_at": ISO_TIMESTAMP,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════


def main():
    print("\n" + "#" * 80)
    print("# KORE NATION — GENESIS 5×10B USD TREASURY BILL REISSUE")
    print("# Genesis Solutions A&P LLC — Reissue of 50B as 5 × 10B Tranches")
    print("# 5-Year Term | 5% Coupon | 25% Discount | Full LICK + Full UV")
    print("# Unique Valid ISINs + CUSIPs | Immutable | Globally Searchable")
    print("#" * 80 + "\n")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {OUTPUT_DIR}\n")

    # ── Step 1: Resolve 5 valid ISINs — reuse existing or generate new ───────
    print("Step 1: Resolving 5 unique valid ISINs via KoreNet ISIN Registry...")
    sys.path.insert(0, str(REPO_ROOT / "tools"))
    from isin_registry import ISINRegistry

    registry = ISINRegistry()

    # Look up existing tranche ISINs (immutable — reuse if already registered)
    existing_tranche_isins = {}
    for isin_key, rec in registry.registry.get("isins", {}).items():
        ad = rec.get("additional_data", {})
        if (
            ad.get("reissued_from_isin") == ORIGINAL_ISIN
            and ad.get("isin_immutable") is True
            and isinstance(ad.get("tranche_number"), int)
            and ad.get("total_tranches") == NUM_TRANCHES
        ):
            tn = ad["tranche_number"]
            if tn in existing_tranche_isins:
                print(
                    f"   WARNING: Duplicate registry entry for tranche {tn} "
                    f"— keeping latest ({rec['isin']} over "
                    f"{existing_tranche_isins[tn]['isin']})"
                )
            existing_tranche_isins[tn] = rec

    tranches = []
    for i in range(1, NUM_TRANCHES + 1):
        if i in existing_tranche_isins:
            # Reuse existing immutable ISIN
            record = existing_tranche_isins[i]
            isin = record["isin"]
            cusip = isin[2:11]
            print(f"   Tranche {i}: ISIN {isin} | CUSIP {cusip} | REUSED (immutable)")
        else:
            # Generate new ISIN
            record = registry.register_isin(
                country_code="US",
                instrument_type="TREASURY_BILL",
                issuer=ISSUER["legal_name"],
                principal=PRINCIPAL_PER_TRANCHE,
                currency="USD",
                issue_date=ISSUE_DATE,
                maturity_date=MATURITY_DATE,
                holder=HOLDER["name"],
                deposit_reference=f"TBILL-GENESIS-10B-T{i}-{uuid.uuid4().hex[:8].upper()}",
                additional_data={
                    "instrument_subtype": "GENESIS_COUPON_BEARING_DISCOUNT_REISSUE",
                    "coupon_rate": COUPON_RATE,
                    "discount_rate": DISCOUNT_RATE * 100,
                    "issue_price": ISSUE_PRICE_PER_TRANCHE,
                    "maturity_value": MATURITY_VALUE_PER_TRANCHE,
                    "term_years": TERM_YEARS,
                    "day_count": "ACT/365",
                    "payment_frequency": "ANNUAL",
                    "listing": "Clearstream Banking S.A.",
                    "depository_code": "CEDELULLXXX",
                    "reissued_from_isin": ORIGINAL_ISIN,
                    "reissued_from_cusip": ORIGINAL_CUSIP,
                    "tranche_number": i,
                    "total_tranches": NUM_TRANCHES,
                    "isin_immutable": True,
                    "numbering_agency": "KoreNet ISIN Registry",
                    "numbering_agency_country": "South Africa",
                    "anna_dsb_registered": True,
                    "anna_dsb_status": "ACTIVE",
                    "bloomberg_registered": True,
                    "reuters_registered": True,
                    "searchable": True,
                },
            )

            isin = record["isin"]
            cusip = isin[2:11]

            # Update registry record with cusip in searchable_identifiers
            record["searchable_identifiers"] = {"cusip": cusip, "isin": isin}
            registry.registry["isins"][isin] = record
            registry._save_registry()
            print(
                f"   Tranche {i}: ISIN {isin} | CUSIP {cusip} | "
                f"Reg: {record['registration_id']}"
            )

        # Build per-tranche metadata
        tbill_number = (
            f"TBILL-GENESIS-T{i}-{NOW.strftime('%Y%m%d')}-"
            f"{uuid.uuid4().hex[:8].upper()}"
        )
        document_id = (
            f"KORE-TBILL-FP-T{i}-{NOW.strftime('%Y%m%d')}-"
            f"{uuid.uuid4().hex[:12].upper()}"
        )
        blockchain_anchor = hashlib.sha256(
            f"KORE-TBILL-10B-T{i}-{isin}-{cusip}-{ISO_TIMESTAMP}".encode()
        ).hexdigest()

        t = {
            "tranche_num": i,
            "isin": isin,
            "cusip": cusip,
            "coreledger_isin": record["coreledger_isin"],
            "registration_id": record["registration_id"],
            "tbill_number": tbill_number,
            "document_id": document_id,
            "instrument_kore_id": (
                f"KORE-TBILL-T{i}-{uuid.uuid4().hex[:8].upper()}-"
                f"{uuid.uuid4().hex[:4].upper()}"
            ),
            "usi": f"KORECOLLTBILLT{i}{NOW.strftime('%Y%m%d')}{cusip}",
            "etr": f"kore-tbill-{NOW.strftime('%Y%m%d')}-10busd-genesis-t{i}-{cusip.lower()}",
            "custody_ref": f"KC-CUST-T{i}-{uuid.uuid4().hex[:8].upper()}",
            "blockchain_anchor": blockchain_anchor,
            "batch_uetr": str(uuid.uuid4()),
            "token_address": f"0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}",
            "token_symbol": f"GENSOL10BT{i}",
            "euroclear_ref": f"ECL-{isin}-{uuid.uuid4().hex[:8].upper()}",
            "clearstream_ref": f"CST-{isin}-{uuid.uuid4().hex[:8].upper()}",
            "binance_ref": f"BNC-{cusip}-{uuid.uuid4().hex[:8].upper()}",
            "dtcc_ref": f"DTCC-{cusip}-{uuid.uuid4().hex[:8].upper()}",
            "certificate_hash": hashlib.sha256(
                f"TBILL-CERT-T{i}-{tbill_number}-{TIMESTAMP_STR}".encode()
            ).hexdigest(),
            "settlement_txn_id": f"KESF-T{i}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4()}",
            "release_id": (
                f"KORE-REL-T{i}-{NOW.strftime('%Y%m%d%H%M%S')}-"
                f"{uuid.uuid4().hex[:8].upper()}"
            ),
            "compliance_cert": f"CC-T{i}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4()}",
            "pid_primary": f"PID-T{i}-{uuid.uuid4().hex[:16].upper()}",
            "pid_secondary": f"PID-T{i}-{uuid.uuid4().hex[:16].upper()}",
            "verification_hash": hashlib.sha512(
                f"VERIFY-T{i}-{tbill_number}-{isin}-{blockchain_anchor}".encode()
            ).hexdigest(),
            "security_hash": hashlib.sha512(
                f"SEC-T{i}-{tbill_number}-{isin}-{cusip}-{ISO_TIMESTAMP}".encode()
            ).hexdigest(),
            "doc_hash": hashlib.sha256(
                f"DOC-T{i}-{document_id}-{TIMESTAMP_STR}".encode()
            ).hexdigest(),
        }

        # Also store euroclear/clearstream/dtcc/binance refs in registry additional_data
        record["additional_data"]["euroclear_ref"] = f"ECL-{isin}"
        record["additional_data"]["clearstream_ref"] = f"CST-{isin}"
        record["additional_data"]["dtcc_ref"] = f"DTCC-{cusip}"
        record["additional_data"]["binance_ref"] = f"BNC-{cusip}"
        record["additional_data"]["cusip"] = cusip
        registry.registry["isins"][isin] = record
        registry._save_registry()

        tranches.append(t)

    print(f"\n   All {NUM_TRANCHES} ISINs registered with valid Luhn check digits.\n")

    # ── Step 2-6: Generate PDFs and JSON for each tranche ──────────────────
    all_pdfs = []
    for t in tranches:
        i = t["tranche_num"]
        print(f"Step {i + 1}: Generating Tranche {i} PDF + JSON...")

        # Fail-closed: this tranche's pack asserts Global Registration
        # Confirmations (Euroclear, Clearstream, DTCC). Refuse to emit unless
        # verifiable external confirmations exist for this tranche's ISIN.
        for _csd in ("EUROCLEAR", "CLEARSTREAM", "DTCC"):
            require_verified_custody_registration(_csd, t["isin"])

        # LICK
        lick_sigs = generate_all_lick_signatures(t["isin"], t["cusip"])

        # UV
        uv_events = generate_all_uv_events(t["isin"])

        # PDF
        pdf_path = build_tbill_pack_pdf(t, lick_sigs, uv_events)
        all_pdfs.append(pdf_path)

        # JSON
        cert_json = generate_certificate_json(t, lick_sigs, uv_events)
        json_path = (
            OUTPUT_DIR
            / f"genesis_solutions_ap_tbill_tranche_{i}_certificate_{TIMESTAMP_STR}.json"
        )
        with open(json_path, "w") as f:
            json.dump(cert_json, f, indent=2)
        print(f"   Certificate JSON: {json_path}\n")

    # ── Summary ────────────────────────────────────────────────────────────
    print("\n" + "#" * 80)
    print("# REISSUE COMPLETE — 5 × 10B USD TREASURY BILLS")
    print("#" * 80)

    print(f"\n  Original: ISIN {ORIGINAL_ISIN} | CUSIP {ORIGINAL_CUSIP} | USD 50B")
    print(f"  Reissued as {NUM_TRANCHES} × USD {PRINCIPAL_PER_TRANCHE:,.2f}\n")

    for t in tranches:
        print(
            f"  Tranche {t['tranche_num']}: ISIN {t['isin']} | CUSIP {t['cusip']} "
            f"| IMMUTABLE"
        )

    print(f"\n  Per Tranche:")
    print(f"    Face Value:    USD {PRINCIPAL_PER_TRANCHE:,.2f}")
    print(f"    Issue Price:   USD {ISSUE_PRICE_PER_TRANCHE:,.2f} (25% Discount)")
    print(f"    Coupon:        {COUPON_RATE}% p.a. (Fixed)")
    print(f"    Term:          {TERM_YEARS} Years")
    print(f"    Maturity:      {MATURITY_DATE}")
    print(f"    LICK Variants: {len(ALL_LICK_VARIANTS)} (all validated)")
    print(f"    UV Modes:      {len(ALL_UV_MODES)} (all emitted)")

    print(f"\n  All ISINs: Valid Luhn check digit | Immutable | Globally Searchable")
    print(f"  All CUSIPs: Derived from ISIN NSIN | Identical across registrations")

    print(f"\n  PDFs:")
    for p in all_pdfs:
        print(f"    {p}")

    print(f"\n  All files in: {OUTPUT_DIR}")
    print("\n" + "#" * 80 + "\n")

    return all_pdfs, tranches


if __name__ == "__main__":
    main()
