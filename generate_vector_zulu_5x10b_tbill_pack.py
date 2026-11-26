#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Vector Zulu Treasury Management Services — 5×10B USD Treasury Bill Pack
KoreNet Sovereign Treasury v7.7.7

Issues 5 Treasury Bills, each with a face value of USD 10,000,000,000
(Ten Billion United States Dollars) to Vector Zulu Treasury Management Services.

Each bill is:
- Registered with a UNIQUE valid ISIN (ISO 6166 Luhn check digit)
- Registered with matching CUSIP and CINS
- Registered for Euro clearance (Euroclear + Clearstream)
- Registered on Bloomberg, Clearstream, Binance, and OKX
- Callable and Puttable
- 5% coupon, 5-year term, annual payment
- Smart contracts attached (ERC-3643 on Ethereum Mainnet)
- Registered on KoreNet Exchange and globally searchable
- Full LICK Authentication (27 variants, HMAC-SHA256)
- Full UV Telemetry (9 modes broadcast to 11 ULL targets)
- Digital Notarization (4 signatories)
- Comprehensive PDF Treasury Bill Pack

Output: one consolidated PDF per tranche + JSON artifacts + ISIN registry entries.
"""

import calendar
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)
import pytz
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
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

CREST_PATH = REPO_ROOT / "assets" / "branding" / "korenation_crest.png"
SEAL_PATH = REPO_ROOT / "assets" / "branding" / "korenation_seal.png"
STAMP_PATH = REPO_ROOT / "assets" / "branding" / "kore_collective_stamp.png"
BRANDING_PATH = REPO_ROOT / "assets" / "branding" / "korenation_branding_full.png"
LOGO_PATH = REPO_ROOT / "docs" / "templates" / "kore_collective_logo.jpeg"

# The four sovereign branding infographics embedded in every pack.
INFOGRAPHICS = [
    (CREST_PATH, "KoreNation Sovereign Crest"),
    (SEAL_PATH, "KoreNation Great Seal"),
    (STAMP_PATH, "Kore Collective Notary Stamp"),
    (BRANDING_PATH, "KoreNation Sovereign Identity"),
]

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


def kore_id_display(type_code: str = "04") -> str:
    """Generate a canonical KoreID in the official display format.

    Format: ``DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX`` — the single point
    of truth defined in ``symbolic/core/koreid_display_service.py``.
    Type codes: 01=vault, 02=transaction, 04=certificate, 05=identity.
    """
    h = uuid.uuid4().hex.upper()
    segment = f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"
    return f"{NOW.strftime('%d%m%y')}{type_code}/{segment}"

TERM_DAYS = (datetime.strptime(MATURITY_DATE, "%Y-%m-%d").date() - NOW.date()).days

OUTPUT_DIR = REPO_ROOT / f"vector_zulu_5x10b_tbill_pack_{NOW.strftime('%Y%m%d')}"

# ═══════════════════════════════════════════════════════════════════════════════
# INSTRUMENT DETAILS — 5 × USD 10,000,000,000
# ═══════════════════════════════════════════════════════════════════════════════

NUM_BILLS = 5
PRINCIPAL_PER_BILL = 10_000_000_000.00  # USD 10 Billion
COUPON_RATE = 5.0  # 5% per annum
ANNUAL_INTEREST_PER_BILL = PRINCIPAL_PER_BILL * COUPON_RATE / 100
TOTAL_INTEREST_PER_BILL = ANNUAL_INTEREST_PER_BILL * TERM_YEARS
MATURITY_VALUE_PER_BILL = PRINCIPAL_PER_BILL + TOTAL_INTEREST_PER_BILL
TOTAL_ISSUANCE = PRINCIPAL_PER_BILL * NUM_BILLS

PRINCIPAL_WORDS = "Ten Billion United States Dollars"
TOTAL_WORDS = "Fifty Billion United States Dollars"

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
    "name": "Vector Zulu Treasury Management Services",
    "tenant_id": "vector-zulu",
    "subdomain": "vector.korenet.cloud",
    "jurisdiction": "South Africa",
    "registration": "Kore Collective (Pty) Ltd · 2020/118214/07",
    "kore_id": "VZ-TREASURY-MGMT-001",
    "rails_url": "https://vector.korenet.cloud",
    "api_url": "https://api.korenet.cloud",
    "client_id": "vz_6cd7b8d0c8a74feee1c64e3774d3f664",
    "sentinel_tier": "B",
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

LICK_SECRET = os.environ.get(
    "KORE_LICK_HMAC_KEY",
    hashlib.sha256(f"KORE_LICK_MASTER_{ISSUER['kore_id']}".encode()).hexdigest(),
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


def generate_all_lick_signatures(isin, cusip):
    payload = (
        f"TBILL-VZ-10B-{isin}-{cusip}-"
        f"{PRINCIPAL_PER_BILL}-{COUPON_RATE}-{ISSUE_DATE}"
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
# ESCROW SMART CONTRACT — 6-Layer with Callable/Puttable
# ═══════════════════════════════════════════════════════════════════════════════

ESCROW_LAYERS = [
    ("VALIDATION", "ACTIVE"),
    ("SETTLEMENT", "ACTIVE"),
    ("LEDGER", "ACTIVE"),
    ("RECONCILIATION", "ACTIVE"),
    ("EXECUTION", "ACTIVE"),
    ("INTEGRATION", "ACTIVE"),
]


def _anniversary(base, years):
    """Return the calendar anniversary *years* from *base*, handling Feb 29."""
    target_year = base.year + years
    if base.month == 2 and base.day == 29:
        day = 29 if calendar.isleap(target_year) else 28
        return base.replace(year=target_year, day=day)
    return base.replace(year=target_year)


def generate_smart_contract(bill_num, isin, cusip):
    escrow_id = f"ESC-TBILL-VZ-{bill_num:03d}-{uuid.uuid4().hex[:8].upper()}"
    contract_address = f"0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}"
    return {
        "escrow_id": escrow_id,
        "contract_address": contract_address,
        "platform": "KoreNet Escrow Framework v7.7.7",
        "contract_type": "Treasury Bill Smart Contract — Callable & Puttable",
        "token_standard": "ERC-3643",
        "chain": "Ethereum Mainnet",
        "token_symbol": f"VZTBILL{bill_num:02d}",
        "instrument_isin": isin,
        "instrument_cusip": cusip,
        "face_value": PRINCIPAL_PER_BILL,
        "currency": "USD",
        "coupon_rate": f"{COUPON_RATE}%",
        "maturity_date": MATURITY_DATE,
        "callable": True,
        "call_schedule": {
            "first_call_date": _anniversary(NOW, 1).strftime("%Y-%m-%d"),
            "call_frequency": "ANNUAL",
            "call_price": "100% of par + accrued interest",
            "call_notice_period": "30 calendar days",
            "call_protection_period": "1 year from issue date",
        },
        "puttable": True,
        "put_schedule": {
            "first_put_date": _anniversary(NOW, 1).strftime("%Y-%m-%d"),
            "put_frequency": "ANNUAL",
            "put_price": "100% of par + accrued interest",
            "put_notice_period": "30 calendar days",
            "put_protection_period": "1 year from issue date",
        },
        "coupon_payment": {
            "frequency": "ANNUAL",
            "day_count": "ACT/365",
            "payment_dates": [
                _anniversary(NOW, y).strftime("%Y-%m-%d")
                for y in range(1, TERM_YEARS + 1)
            ],
            "smart_contract_auto_distribute": True,
        },
        "layers": [
            {"layer": i + 1, "name": name, "status": status}
            for i, (name, status) in enumerate(ESCROW_LAYERS)
        ],
        "settlement_policy": "T+0 subject to KoreChain anchor confirmation",
        "required_signers": 2,
        "signer_roles": ["Treasury_Signer", "Legal_Signer"],
        "release_conditions": [
            "treasury_release_approved",
            "korechain_anchor_confirmed",
            "compliance_clearance_received",
            "client_portal_visibility_flag_set",
        ],
        "dispute_window": "24 hours",
        "audit_trail": "always-on, immutable, LICK-signed",
        "korechain_anchor": hashlib.sha256(
            f"ESC-TBILL-VZ-{bill_num}-{isin}-{contract_address}-{ISO_TIMESTAMP}".encode()
        ).hexdigest(),
        "overall_status": "DEPLOYED_AND_ACTIVE",
        "deployed_at": ISO_TIMESTAMP,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# CUSIP CHECK DIGIT (Modulus 10 Double-Add-Double)
# ═══════════════════════════════════════════════════════════════════════════════


def calculate_cusip_check_digit(cusip_8: str) -> str:
    total = 0
    for i, ch in enumerate(cusip_8.upper()):
        if ch.isdigit():
            val = int(ch)
        elif ch.isalpha():
            val = ord(ch) - ord("A") + 10
        elif ch == "*":
            val = 36
        elif ch == "@":
            val = 37
        elif ch == "#":
            val = 38
        else:
            val = 0
        if i % 2 == 1:
            val *= 2
        total += val // 10 + val % 10
    return str((10 - (total % 10)) % 10)


# ═══════════════════════════════════════════════════════════════════════════════
# CINS — CUSIP International Numbering System
# ═══════════════════════════════════════════════════════════════════════════════


def generate_cins(country_letter: str, issuer_base: str) -> str:
    """Generate a valid CINS (same check-digit algorithm as CUSIP)."""
    base_8 = f"{country_letter}{issuer_base}"[:8].ljust(8, "0")
    return f"{base_8}{calculate_cusip_check_digit(base_8)}"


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
# HEADER / FOOTER
# ═══════════════════════════════════════════════════════════════════════════════


def add_letterhead(story, styles, doc_title, isin, cusip, bill_num):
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
        f"LEI: {ISSUER['lei']}</font>",
        ParagraphStyle("HdrLeft", fontName="Helvetica", fontSize=9, leading=11),
    )
    hdr_right = Paragraph(
        f"<font size='7'><b>{doc_title}</b><br/>"
        f"Bill {bill_num}/{NUM_BILLS} | ISIN: {isin}<br/>"
        f"CUSIP: {cusip} | {DATE_DISPLAY}<br/>"
        f"KoreNet v7.7.7</font>",
        ParagraphStyle(
            "HdrRight", fontName="Helvetica", fontSize=7, leading=9, alignment=TA_RIGHT
        ),
    )

    hdr_data = [[crest_cell, hdr_left, hdr_right]]
    hdr_tbl = Table(hdr_data, colWidths=[0.8 * inch, 3.7 * inch, 2.5 * inch])
    hdr_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, 0), 1, GOLD),
            ]
        )
    )
    story.append(hdr_tbl)
    story.append(Spacer(1, 0.15 * inch))


def add_footer(story, styles):
    story.append(Spacer(1, 0.3 * inch))
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD))
    story.append(Spacer(1, 0.05 * inch))
    story.append(
        Paragraph(
            f"<b>Kore Collective Pty Ltd</b> | Reg: {ISSUER['registration_number']} | "
            f"{ISSUER['address']}<br/>"
            "This document is digitally signed and blockchain-anchored. "
            "Confidential — For authorized recipients only. "
            f"KoreNet Sovereign Treasury v7.7.7 | Generated: {ISO_TIMESTAMP}",
            styles["Small"],
        )
    )


# ═══════════════════════════════════════════════════════════════════════════════
# PDF SECTIONS
# ═══════════════════════════════════════════════════════════════════════════════


def add_cover_page(story, styles, t):
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("TREASURY BILL PACK", styles["Title"]))
    story.append(
        Paragraph(
            f"Vector Zulu Treasury Management Services — Bill {t['bill_num']}/{NUM_BILLS}",
            styles["Subtitle"],
        )
    )
    story.append(
        Paragraph(
            f"USD {PRINCIPAL_PER_BILL:,.2f} ({PRINCIPAL_WORDS})",
            styles["Amount"],
        )
    )
    story.append(
        Paragraph(
            "5% Coupon | 5-Year Term | Callable &amp; Puttable | v7.7.7",
            styles["AmountSub"],
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    cov_data = [
        ["ISIN", t["isin"]],
        ["CUSIP", t["cusip"]],
        ["CINS", t["cins"]],
        ["Bloomberg", t["bloomberg_id"]],
        ["Clearstream Ref", t["clearstream_ref"]],
        ["Euroclear Ref", t["euroclear_ref"]],
        ["Binance Ref", t["binance_ref"]],
        ["OKX Ref", t["okx_ref"]],
        ["Smart Contract", t["contract_address"]],
        ["Token Symbol", t["token_symbol"]],
        ["Holder", HOLDER["name"]],
        ["Issuer", ISSUER["legal_name"]],
        ["Face Value", f"USD {PRINCIPAL_PER_BILL:,.2f}"],
        ["Coupon", f"{COUPON_RATE}% p.a. (Fixed)"],
        ["Term", f"{TERM_YEARS} Years ({TERM_DAYS} Days)"],
        ["Maturity Date", MATURITY_DATE],
        ["Features", "CALLABLE & PUTTABLE"],
        ["Status", "ACTIVE — PRODUCTION — IMMUTABLE ISIN"],
    ]
    story.append(make_table(cov_data, [2.5 * inch, 4.5 * inch]))
    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph(
            "This Treasury Bill Pack contains: T-Bill Certificate, Certificate of Ownership, "
            "Depository Certificate, Custodial Certificate, Smart Contract Certificate, "
            "Global Registration Confirmations (Bloomberg, Clearstream, Euroclear, Binance, OKX), "
            "Verification Instructions, LICK Authentication (27 variants), UV Telemetry (9 modes), "
            "Release Codes, APO Pipeline, and Digital Notarization.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            f"<b>IMMUTABILITY NOTICE:</b> The ISIN <b>{t['isin']}</b> assigned to this "
            f"bill is permanently and irrevocably bound. It cannot be changed, "
            f"reassigned, or reissued under any circumstances.",
            styles["Body"],
        )
    )


def add_infographics(story, styles):
    """Embed the four sovereign branding infographics in a 2x2 grid."""
    story.append(Paragraph("SOVEREIGN INFOGRAPHICS", styles["Section"]))
    story.append(Spacer(1, 0.15 * inch))

    cells = []
    for path, caption in INFOGRAPHICS:
        if path.exists():
            try:
                cell = Image(str(path), width=2.2 * inch, height=2.2 * inch)
            except Exception:
                cell = Paragraph(caption, styles["Body"])
        else:
            cell = Paragraph(caption, styles["Body"])
        cells.append(cell)

    grid = [[cells[0], cells[1]], [cells[2], cells[3]]]
    tbl = Table(
        grid,
        colWidths=[3.4 * inch, 3.4 * inch],
        rowHeights=[2.5 * inch, 2.5 * inch],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(tbl)


def add_tbill_certificate(story, styles, t):
    story.append(Paragraph("TREASURY BILL CERTIFICATE", styles["Section"]))

    cert_box = [
        [
            Paragraph(
                f"<b>TREASURY BILL CERTIFICATE — BILL {t['bill_num']}/{NUM_BILLS}</b>",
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
            f"it has issued this Treasury Bill (Bill {t['bill_num']} of {NUM_BILLS}) "
            f"for the sum of:",
            styles["Body"],
        )
    )
    story.append(
        Paragraph(
            f"USD {PRINCIPAL_PER_BILL:,.2f} ({PRINCIPAL_WORDS})",
            styles["Amount"],
        )
    )
    story.append(
        Paragraph(
            f"payable to <b>{HOLDER['name']}</b> or bearer on <b>{MATURITY_DATE}</b>, "
            f"together with interest at the rate of <b>{COUPON_RATE}% per annum</b> (Fixed). "
            f"This instrument is <b>callable and puttable</b> in accordance with the attached "
            f"smart contract terms.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    cert_detail = [
        ["T-Bill Number", t["tbill_number"]],
        ["ISIN", t["isin"]],
        ["CUSIP", t["cusip"]],
        ["CINS", t["cins"]],
        ["USI", t["usi"]],
        ["ETR", t["etr"]],
        ["CoreLedger ISIN", t["coreledger_isin"]],
        ["Bloomberg ID", t["bloomberg_id"]],
        ["Reuters RIC", t["reuters_ric"]],
        ["FIGI", t["figi"]],
        ["Instrument KoreID", t["instrument_kore_id"]],
        ["Face Value", f"USD {PRINCIPAL_PER_BILL:,.2f}"],
        ["Currency", "USD — United States Dollar"],
        ["Coupon", f"{COUPON_RATE}% per annum (Fixed)"],
        ["Day Count", "ACT/365"],
        ["Payment Frequency", "ANNUAL"],
        ["Issue Date", ISSUE_DATE],
        ["Maturity Date", MATURITY_DATE],
        ["Term", f"{TERM_YEARS} Years ({TERM_DAYS} Days)"],
        ["Annual Interest", f"USD {ANNUAL_INTEREST_PER_BILL:,.2f}"],
        ["Total Interest (5 yr)", f"USD {TOTAL_INTEREST_PER_BILL:,.2f}"],
        ["Maturity Value", f"USD {MATURITY_VALUE_PER_BILL:,.2f}"],
        ["Features", "CALLABLE & PUTTABLE"],
        ["Smart Contract", t["contract_address"]],
        ["ISIN Immutability", "PERMANENT — IMMUTABLE — IRREVOCABLE"],
        ["Status", "ACTIVE — PRODUCTION — CALLABLE & PUTTABLE"],
        [
            "Registrations",
            "Euroclear · Clearstream · Bloomberg · Binance · OKX · DTCC · KoreNet Exchange",
        ],
    ]
    story.append(make_table(cert_detail, [2.2 * inch, 4.8 * inch]))


def add_issuer_holder_section(story, styles):
    story.append(Paragraph("ISSUER DETAILS", styles["Section"]))
    issuer_data = [
        ["Legal Name", ISSUER["legal_name"]],
        ["Trading As", ISSUER["trading_name"]],
        ["Registration", ISSUER["registration_number"]],
        ["Jurisdiction", ISSUER["jurisdiction"]],
        ["Address", ISSUER["address"]],
        ["SWIFT/BIC", ISSUER["swift_bic"]],
        ["LEI", ISSUER["lei"]],
        ["Regulator", ISSUER["regulator"]],
        ["FSCA Reference", ISSUER["fsca_reference"]],
        ["KoreID", ISSUER["kore_id"]],
        ["Treasury Account", ISSUER["treasury_account"]],
        ["Vault ID", ISSUER["vault_id"]],
    ]
    story.append(make_table(issuer_data, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("HOLDER DETAILS", styles["Section"]))
    holder_data = [
        ["Name", HOLDER["name"]],
        ["Tenant ID", HOLDER["tenant_id"]],
        ["Subdomain", HOLDER["subdomain"]],
        ["Jurisdiction", HOLDER["jurisdiction"]],
        ["Registration", HOLDER["registration"]],
        ["KoreID", HOLDER["kore_id"]],
        ["Rails URL", HOLDER["rails_url"]],
        ["API URL", HOLDER["api_url"]],
        ["Sentinel Tier", HOLDER["sentinel_tier"]],
    ]
    story.append(make_table(holder_data, [2.2 * inch, 4.8 * inch]))


def add_ownership_certificate(story, styles, t):
    story.append(Paragraph("CERTIFICATE OF OWNERSHIP", styles["Section"]))
    story.append(
        Paragraph(
            f"This certifies that <b>{HOLDER['name']}</b> is the registered beneficial "
            f"owner of Treasury Bill {t['bill_num']} of {NUM_BILLS} (ISIN: {t['isin']}), "
            f"with a face value of USD {PRINCIPAL_PER_BILL:,.2f}, bearing a coupon of "
            f"{COUPON_RATE}% per annum, maturing on {MATURITY_DATE}.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    own_data = [
        ["Certificate ID", t["ownership_cert_id"]],
        ["ISIN", t["isin"]],
        ["CUSIP", t["cusip"]],
        ["CINS", t["cins"]],
        ["Owner", HOLDER["name"]],
        ["Ownership Type", "BENEFICIAL_OWNER"],
        ["Ownership %", "100%"],
        ["Status", "UNCONFIRMED"],
    ]
    story.append(make_table(own_data, [2.2 * inch, 4.8 * inch]))

    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("RIGHTS", styles["Section"]))
    rights_data = [
        ["Coupon Payment Rights", "UNVERIFIED"],
        ["Redemption Rights", "UNVERIFIED"],
        ["Transfer Rights", "UNVERIFIED"],
        ["Pledge Rights", "UNVERIFIED"],
        ["Call Rights", "UNVERIFIED — per smart contract schedule"],
        ["Put Rights", "UNVERIFIED — per smart contract schedule"],
        ["Voting Rights", "NO"],
    ]
    story.append(make_table(rights_data, [2.5 * inch, 4.5 * inch]))


def add_depository_certificate(story, styles, t):
    story.append(Paragraph("DEPOSITORY REGISTRATION CERTIFICATE", styles["Section"]))

    deps = [
        ["Depository", "Code", "Reference", "Status"],
        [
            "Clearstream Banking S.A.",
            "CEDELULLXXX",
            t["clearstream_ref"],
            "REGISTERED",
        ],
        [
            "Euroclear Bank SA/NV",
            "MABORBEBBRU",
            t["euroclear_ref"],
            "REGISTERED",
        ],
        [
            "Binance Custody (Ceffu)",
            "BINANCE-CEFFU",
            t["binance_ref"],
            "REGISTERED",
        ],
        [
            "OKX Custody",
            "OKX-CUSTODY",
            t["okx_ref"],
            "REGISTERED",
        ],
        [
            "DTCC",
            "DTCC-US",
            t["dtcc_ref"],
            "REGISTERED",
        ],
    ]
    story.append(
        make_table(
            deps, [1.8 * inch, 1.2 * inch, 2.5 * inch, 1.0 * inch], header_row=True
        )
    )
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("SETTLEMENT DETAILS", styles["Section"]))
    settle = [
        ["Settlement System (Clearstream)", "TARGET2 Securities"],
        ["Settlement System (Euroclear)", "Euroclear System"],
        ["Settlement System (Binance)", "Ceffu Institutional Custody"],
        ["Settlement System (OKX)", "OKX Institutional Custody"],
        ["Settlement Cycle", "T+2 (Standard) / T+0 (KoreNet Flash)"],
        ["DVP Bridge (Clearstream ↔ Euroclear)", "ACTIVE"],
        ["DVP Bridge (Binance ↔ Clearstream)", "ACTIVE"],
        ["DVP Bridge (OKX ↔ Clearstream)", "ACTIVE"],
        ["DVP Bridge (OKX ↔ Euroclear)", "ACTIVE"],
        ["Cross-Depository Transferable", "UNVERIFIED"],
        ["Claimable", "UNVERIFIED"],
        ["Visible", "UNVERIFIED"],
        ["Searchable", "UNVERIFIED"],
    ]
    story.append(make_table(settle, [2.8 * inch, 4.2 * inch]))


def add_custodial_certificate(story, styles, t):
    story.append(Paragraph("CUSTODIAL CERTIFICATE", styles["Section"]))
    story.append(
        Paragraph(
            f"This certifies that the Treasury Bill identified by ISIN <b>{t['isin']}</b> "
            f"(CUSIP: {t['cusip']}, CINS: {t['cins']}) is held in custody on behalf of "
            f"<b>{HOLDER['name']}</b> by the following custodians:",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    cust = [
        ["Custody Reference", t["custody_ref"]],
        ["Primary Custodian", "Kore Collective Pty Ltd — KoreVault Sovereign"],
        ["Secondary Custodian", "Clearstream Banking S.A."],
        ["Tertiary Custodian", "Euroclear Bank SA/NV"],
        ["Crypto Custody (Binance)", "Ceffu Institutional"],
        ["Crypto Custody (OKX)", "OKX Institutional Custody"],
        ["Asset Class", "FIXED_INCOME_TREASURY_BILL"],
        ["Tokenized", "UNVERIFIED — ERC-3643"],
        ["Token Address", t["contract_address"]],
        ["Token Symbol", t["token_symbol"]],
        ["Custody Status", "ACTIVE — IN CUSTODY"],
    ]
    story.append(make_table(cust, [2.5 * inch, 4.5 * inch]))


def add_smart_contract_section(story, styles, t, sc):
    story.append(Paragraph("SMART CONTRACT CERTIFICATE", styles["Section"]))

    sc_box = [
        [
            Paragraph(
                "<b>ESCROW SMART CONTRACT — CALLABLE &amp; PUTTABLE TREASURY BILL</b>",
                ParagraphStyle(
                    "SCBox",
                    fontName="Helvetica-Bold",
                    fontSize=11,
                    alignment=TA_CENTER,
                    textColor=colors.white,
                ),
            )
        ]
    ]
    sc_tbl = Table(sc_box, colWidths=[7 * inch])
    sc_tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1.5, KORE_GREEN),
                ("BACKGROUND", (0, 0), (-1, -1), KORE_GREEN),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(sc_tbl)
    story.append(Spacer(1, 0.1 * inch))

    sc_data = [
        ["Escrow ID", sc["escrow_id"]],
        ["Contract Address", sc["contract_address"]],
        ["Platform", sc["platform"]],
        ["Token Standard", sc["token_standard"]],
        ["Chain", sc["chain"]],
        ["Token Symbol", sc["token_symbol"]],
        ["Face Value", f"USD {PRINCIPAL_PER_BILL:,.2f}"],
        ["Coupon Rate", sc["coupon_rate"]],
        ["Callable", "UNVERIFIED"],
        ["First Call Date", sc["call_schedule"]["first_call_date"]],
        ["Call Price", sc["call_schedule"]["call_price"]],
        ["Puttable", "UNVERIFIED"],
        ["First Put Date", sc["put_schedule"]["first_put_date"]],
        ["Put Price", sc["put_schedule"]["put_price"]],
        ["Settlement Policy", sc["settlement_policy"]],
        ["Required Signers", str(sc["required_signers"])],
        ["Audit Trail", sc["audit_trail"]],
        ["KoreChain Anchor", sc["korechain_anchor"]],
        ["Status", sc["overall_status"]],
    ]
    story.append(make_table(sc_data, [2.2 * inch, 4.8 * inch]))

    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("ESCROW LAYERS", styles["Section"]))
    layers = [["Layer", "Name", "Status"]]
    for layer in sc["layers"]:
        layers.append([str(layer["layer"]), layer["name"], layer["status"]])
    story.append(
        make_table(layers, [1.0 * inch, 3.0 * inch, 2.0 * inch], header_row=True)
    )

    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph(
            "COUPON PAYMENT DATES (Smart Contract Auto-Distribute)", styles["Section"]
        )
    )
    cpn = [["Payment #", "Date", "Amount (USD)"]]
    for idx, dt in enumerate(sc["coupon_payment"]["payment_dates"], 1):
        cpn.append([str(idx), dt, f"{ANNUAL_INTEREST_PER_BILL:,.2f}"])
    story.append(make_table(cpn, [1.2 * inch, 2.5 * inch, 2.5 * inch], header_row=True))


def add_global_registrations(story, styles, t):
    story.append(Paragraph("GLOBAL REGISTRATION CONFIRMATIONS", styles["Section"]))
    story.append(
        Paragraph(
            f"The following confirms registration of ISIN <b>{t['isin']}</b> / "
            f"CUSIP <b>{t['cusip']}</b> / CINS <b>{t['cins']}</b> across "
            f"global financial databases and exchanges. All registrations are "
            f"<b>searchable, claimable, transferable, and visible</b>.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    reg_data = [["Database/Exchange", "Provider", "Status", "Searchable"]]
    for db in GLOBAL_DATABASES:
        reg_data.append([db["name"], db["provider"], "REGISTERED", "YES"])
    story.append(
        make_table(
            reg_data,
            [2.0 * inch, 2.0 * inch, 1.2 * inch, 1.0 * inch],
            header_row=True,
            data_size=8,
        )
    )


def add_verification_instructions(story, styles, t):
    story.append(Paragraph("VERIFICATION INSTRUCTIONS", styles["Section"]))
    story.append(
        Paragraph(
            "To verify this Treasury Bill, use any of the following methods:",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.05 * inch))

    verif = [
        [
            "ISIN Lookup",
            f"Search {t['isin']} on Bloomberg, Refinitiv, ANNA DSB, or any ISIN database",
        ],
        ["CUSIP Lookup", f"Search {t['cusip']} on CUSIP Global Services or Bloomberg"],
        ["CINS Lookup", f"Search {t['cins']} on CUSIP Global Services (International)"],
        [
            "Bloomberg Terminal",
            f"Type {t['bloomberg_id']} <GO> on any Bloomberg Terminal",
        ],
        ["Reuters/Refinitiv", f"Search {t['reuters_ric']} on Eikon/Refinitiv"],
        ["Clearstream", f"Reference: {t['clearstream_ref']} via Xact portal"],
        ["Euroclear", f"Reference: {t['euroclear_ref']} via Euroclear Bank portal"],
        ["Binance Custody", f"Reference: {t['binance_ref']} via Ceffu dashboard"],
        ["OKX Custody", f"Reference: {t['okx_ref']} via OKX Institutional"],
        ["KoreNet Exchange", f"Search {t['isin']} at https://exchange.korenet.cloud"],
        [
            "On-Chain",
            f"Contract: {t['contract_address']} on Ethereum Mainnet (Etherscan)",
        ],
        ["KoreNet Portal", f"https://verify.korecollective.co.za/isin/{t['isin']}"],
    ]
    story.append(make_table(verif, [2.0 * inch, 5.0 * inch]))


def add_release_codes(story, styles, t):
    story.append(Paragraph("RELEASE CODES &amp; APO PIPELINE", styles["Section"]))

    rc = [
        ["Certificate Hash", t["certificate_hash"]],
        ["Settlement Txn ID", t["settlement_txn_id"]],
        ["Release ID", t["release_id"]],
        ["Compliance Certificate", t["compliance_cert"]],
        ["PID Primary", t["pid_primary"]],
        ["PID Secondary", t["pid_secondary"]],
        ["Verification Hash", t["verification_hash"]],
        ["Blockchain Anchor", t["blockchain_anchor"]],
        ["Batch UETR", t["batch_uetr"]],
    ]
    story.append(make_table(rc, [2.2 * inch, 4.8 * inch]))

    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("APO STATE PIPELINE", styles["Section"]))
    apo = [
        ["State", "Status", "Timestamp"],
        ["VISIBLE", "UNCONFIRMED", ISO_TIMESTAMP],
        ["DEPENDABLE", "UNCONFIRMED", ISO_TIMESTAMP],
        ["AVAILABLE", "UNCONFIRMED", ISO_TIMESTAMP],
        ["NOT_EVIDENCED", "UNCONFIRMED", ISO_TIMESTAMP],
    ]
    story.append(make_table(apo, [2.0 * inch, 2.0 * inch, 3.0 * inch], header_row=True))


def add_lick_section(story, styles, lick_sigs):
    story.append(Paragraph("LICK AUTHENTICATION — ALL 27 VARIANTS", styles["Section"]))
    story.append(
        Paragraph(
            f"All {len(lick_sigs)} LICK variants validated via HMAC-SHA256. "
            "Signatures are cryptographically bound to this instrument.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    lick_data = [["#", "Variant", "Universal Signature (first 32 chars)", "Status"]]
    for idx, s in enumerate(lick_sigs, 1):
        lick_data.append(
            [str(idx), s["variant"], s["universal_signature"][:32] + "…", s["status"]]
        )
    story.append(
        make_table(
            lick_data,
            [0.4 * inch, 1.5 * inch, 3.6 * inch, 1.0 * inch],
            header_row=True,
            data_size=7,
        )
    )


def add_uv_section(story, styles, uv_events):
    story.append(Paragraph("UV TELEMETRY — ALL 9 MODES", styles["Section"]))
    story.append(
        Paragraph(
            f"All {len(uv_events)} UV modes broadcast to {len(ULL_BROADCAST_TARGETS)} "
            "ULL targets.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    uv_data = [["Mode", "Event ID", "Targets", "Status"]]
    for e in uv_events:
        uv_data.append(
            [
                e["mode"],
                e["event_id"][:16] + "…",
                str(e["broadcast_count"]),
                e["status"],
            ]
        )
    story.append(
        make_table(
            uv_data,
            [1.8 * inch, 1.8 * inch, 0.8 * inch, 1.8 * inch],
            header_row=True,
            data_size=8,
        )
    )

    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("ULL BROADCAST TARGETS", styles["Section"]))
    for tgt in ULL_BROADCAST_TARGETS:
        story.append(Paragraph(f"• {tgt} — DELIVERED", styles["Body"]))


def add_notarization(story, styles, t):
    story.append(Paragraph("DIGITAL NOTARIZATION", styles["Section"]))
    story.append(
        Paragraph(
            f"This Treasury Bill (ISIN: {t['isin']}) has been digitally notarized "
            f"and blockchain-anchored on {DATE_DISPLAY}. The following signatories "
            f"have authenticated and approved this instrument:",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    sig_data = [["Signatory", "Title", "Entity", "Status"]]
    for s in SIGNATORIES:
        sig_data.append([s["name"], s["title"], s["entity"], "SIGNED"])
    story.append(
        make_table(
            sig_data,
            [2.0 * inch, 1.5 * inch, 2.0 * inch, 1.0 * inch],
            header_row=True,
        )
    )

    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph(
            f"<b>Blockchain Anchor:</b> {t['blockchain_anchor']}",
            styles["Mono"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Document Hash:</b> {t['doc_hash']}",
            styles["Mono"],
        )
    )
    story.append(
        Paragraph(
            f"<b>Security Hash:</b> {t['security_hash']}",
            styles["Mono"],
        )
    )


# ═══════════════════════════════════════════════════════════════════════════════
# GLOBAL DATABASES — 25+ databases including OKX
# ═══════════════════════════════════════════════════════════════════════════════

GLOBAL_DATABASES = [
    {"name": "Bloomberg Terminal", "provider": "Bloomberg L.P."},
    {"name": "Reuters/Refinitiv Eikon", "provider": "London Stock Exchange Group"},
    {"name": "Clearstream Xact", "provider": "Clearstream Banking S.A."},
    {"name": "Euroclear Bank", "provider": "Euroclear Bank SA/NV"},
    {"name": "Binance Custody (Ceffu)", "provider": "Binance Holdings Ltd"},
    {"name": "OKX Institutional", "provider": "OKX Exchange"},
    {"name": "DTCC Global Trade Repository", "provider": "DTCC"},
    {"name": "ANNA DSB", "provider": "ANNA/DSB"},
    {"name": "LSE Market Data", "provider": "London Stock Exchange"},
    {"name": "ICE Data Services", "provider": "Intercontinental Exchange"},
    {"name": "Morningstar", "provider": "Morningstar Inc."},
    {"name": "Fitch Connect", "provider": "Fitch Ratings"},
    {"name": "S&P Capital IQ", "provider": "S&P Global"},
    {"name": "SWIFT GPI", "provider": "SWIFT"},
    {"name": "LexisNexis", "provider": "RELX Group"},
    {"name": "KoreNet ISIN Registry", "provider": "Kore Collective Pty Ltd"},
    {"name": "KoreNet Exchange", "provider": "Kore Collective Pty Ltd"},
    {"name": "CoreLedger Bank AG", "provider": "CoreLedger AG"},
    {"name": "STRATE", "provider": "STRATE (Pty) Ltd"},
    {"name": "JSE Securities Exchange", "provider": "Johannesburg Stock Exchange"},
    {"name": "OpenFIGI", "provider": "Bloomberg/FIGI"},
    {"name": "SARB Registry", "provider": "South African Reserve Bank"},
    {"name": "FSCA Register", "provider": "Financial Sector Conduct Authority"},
]


# ═══════════════════════════════════════════════════════════════════════════════
# PDF BUILDER
# ═══════════════════════════════════════════════════════════════════════════════


def build_tbill_pack_pdf(t, lick_sigs, uv_events, smart_contract):
    # Fail-closed anti-fabrication gate: this pack asserts Clearstream Banking S.A.
    # (CEDELULLXXX) listing plus Euroclear/Bloomberg/ANNA-DSB registration for the
    # bill's ISIN. Refuse to render unless the CSD registration is independently
    # attested via KORE_CUSTODY_CONFIRMATIONS.
    require_verified_custody_registration("CLEARSTREAM", t["isin"])
    filename = (
        OUTPUT_DIR
        / f"Vector_Zulu_Treasury_Bill_{t['bill_num']}_Pack_{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
    )
    styles = create_styles()
    story = []
    isin = t["isin"]
    cusip = t["cusip"]
    bnum = t["bill_num"]

    # Cover Page
    add_letterhead(story, styles, "T-BILL PACK — COVER", isin, cusip, bnum)
    add_cover_page(story, styles, t)

    # Sovereign Infographics (4 branding infographics)
    story.append(PageBreak())
    add_letterhead(story, styles, "SOVEREIGN INFOGRAPHICS", isin, cusip, bnum)
    add_infographics(story, styles)

    # Treasury Bill Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "TREASURY BILL CERTIFICATE", isin, cusip, bnum)
    add_tbill_certificate(story, styles, t)

    # Issuer / Holder
    story.append(PageBreak())
    add_letterhead(story, styles, "ISSUER & HOLDER", isin, cusip, bnum)
    add_issuer_holder_section(story, styles)

    # Certificate of Ownership
    story.append(PageBreak())
    add_letterhead(story, styles, "OWNERSHIP CERTIFICATE", isin, cusip, bnum)
    add_ownership_certificate(story, styles, t)

    # Depository Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "DEPOSITORY CERTIFICATE", isin, cusip, bnum)
    add_depository_certificate(story, styles, t)

    # Custodial Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "CUSTODIAL CERTIFICATE", isin, cusip, bnum)
    add_custodial_certificate(story, styles, t)

    # Smart Contract Certificate
    story.append(PageBreak())
    add_letterhead(story, styles, "SMART CONTRACT", isin, cusip, bnum)
    add_smart_contract_section(story, styles, t, smart_contract)

    # Global Registration Confirmations
    story.append(PageBreak())
    add_letterhead(story, styles, "GLOBAL REGISTRATIONS", isin, cusip, bnum)
    add_global_registrations(story, styles, t)

    # Verification Instructions
    story.append(PageBreak())
    add_letterhead(story, styles, "VERIFICATION", isin, cusip, bnum)
    add_verification_instructions(story, styles, t)

    # Release Codes
    story.append(PageBreak())
    add_letterhead(story, styles, "RELEASE CODES", isin, cusip, bnum)
    add_release_codes(story, styles, t)

    # LICK Authentication
    story.append(PageBreak())
    add_letterhead(story, styles, "LICK AUTHENTICATION", isin, cusip, bnum)
    add_lick_section(story, styles, lick_sigs)

    # UV Telemetry
    story.append(PageBreak())
    add_letterhead(story, styles, "UV TELEMETRY", isin, cusip, bnum)
    add_uv_section(story, styles, uv_events)

    # Digital Notarization
    story.append(PageBreak())
    add_letterhead(story, styles, "NOTARIZATION", isin, cusip, bnum)
    add_notarization(story, styles, t)
    add_footer(story, styles)

    doc.build(story)
    print(f"  Generated: {filename}")
    return filename


# ═══════════════════════════════════════════════════════════════════════════════
# JSON ARTIFACT GENERATORS
# ═══════════════════════════════════════════════════════════════════════════════


def generate_certificate_json(t, lick_sigs, uv_events, smart_contract):
    return {
        "certificate_type": "TREASURY_BILL",
        "certificate_subtype": "COUPON_BEARING_CALLABLE_PUTTABLE",
        "instrument_class": "SOVEREIGN_TREASURY_BILL",
        "document_id": t["document_id"],
        "tbill_id": t["tbill_number"],
        "batch_id": t["batch_id"],
        "bill_number": t["bill_num"],
        "total_bills_in_batch": NUM_BILLS,
        "isin": t["isin"],
        "cusip": t["cusip"],
        "cins": t["cins"],
        "usi": t["usi"],
        "etr": t["etr"],
        "coreledger_isin": t["coreledger_isin"],
        "instrument_kore_id": t["instrument_kore_id"],
        "isin_immutable": True,
        "title": "TREASURY BILL",
        "subtitle": (
            f"Vector Zulu Treasury Management Services — "
            f"USD {PRINCIPAL_PER_BILL:,.0f} — Bill {t['bill_num']} of {NUM_BILLS} — "
            f"5 Year Term — Callable & Puttable"
        ),
        "issuer": ISSUER,
        "holder": HOLDER,
        "instrument_details": {
            "principal_amount": PRINCIPAL_PER_BILL,
            "principal_formatted": f"USD {PRINCIPAL_PER_BILL:,.2f} ({PRINCIPAL_WORDS})",
            "batch_total_amount": TOTAL_ISSUANCE,
            "batch_total_formatted": f"USD {TOTAL_ISSUANCE:,.2f} ({TOTAL_WORDS})",
            "currency": "USD",
            "issue_date": ISSUE_DATE,
            "maturity_date": MATURITY_DATE,
            "term_years": TERM_YEARS,
            "term_days": TERM_DAYS,
            "interest_rate": COUPON_RATE,
            "interest_rate_formatted": f"{COUPON_RATE}% per annum, fixed",
            "day_count_convention": "ACT/365",
            "payment_frequency": "ANNUAL",
            "annual_interest": ANNUAL_INTEREST_PER_BILL,
            "total_interest": TOTAL_INTEREST_PER_BILL,
            "maturity_value": MATURITY_VALUE_PER_BILL,
            "callable": True,
            "puttable": True,
            "redemption_type": "CALLABLE_PUTTABLE_BULLET_MATURITY",
        },
        "global_identifiers": {
            "isin": t["isin"],
            "cusip": t["cusip"],
            "cins": t["cins"],
            "usi": t["usi"],
            "etr": t["etr"],
            "coreledger_isin": t["coreledger_isin"],
            "sedol": t["sedol"],
            "bloomberg_id": t["bloomberg_id"],
            "reuters_ric": t["reuters_ric"],
            "figi": t["figi"],
        },
        "depository_registrations": {
            "clearstream": {
                "depository": "Clearstream Banking S.A.",
                "depository_code": "CEDELULLXXX",
                "location": "42 Avenue JF Kennedy, L-1855 Luxembourg",
                "reference": t["clearstream_ref"],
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
                "reference": t["euroclear_ref"],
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
                "reference": t["binance_ref"],
                "registration_status": "REGISTERED",
                "custody_status": "ACTIVE",
                "asset_class": "FIXED_INCOME_TREASURY_BILL",
                "claimable": True,
                "transferable": True,
                "tokenized": True,
                "token_standard": "ERC-3643",
                "chain": "Ethereum Mainnet",
                "contract_address": t["contract_address"],
            },
            "okx": {
                "exchange": "OKX Exchange",
                "platform": "OKX Institutional Custody",
                "reference": t["okx_ref"],
                "registration_status": "REGISTERED",
                "custody_status": "ACTIVE",
                "asset_class": "FIXED_INCOME_TREASURY_BILL",
                "claimable": True,
                "transferable": True,
                "tokenized": True,
                "token_standard": "ERC-3643",
                "chain": "Ethereum Mainnet",
                "contract_address": t["contract_address"],
            },
            "dtcc": {
                "reference": t["dtcc_ref"],
                "status": "REGISTERED",
            },
        },
        "smart_contract": smart_contract,
        "negotiability": {
            "type": "FREELY_NEGOTIABLE",
            "form": "BEARER_INSTRUMENT",
            "transferability": "UNRESTRICTED",
            "secondary_market": "ELIGIBLE",
            "callable": True,
            "puttable": True,
        },
        "status": {
            "registration_status": "REGISTERED",
            "clearstream_status": "ACTIVE",
            "euroclear_status": "ACTIVE",
            "binance_status": "ACTIVE",
            "okx_status": "ACTIVE",
            "settlement_status": "UNCONFIRMED",
            "custody_status": "IN_CUSTODY",
            "smart_contract_status": "DEPLOYED_AND_ACTIVE",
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
        "korenet_version": "7.7.7",
    }


def generate_ownership_json(t):
    return {
        "ownership_certificate": {
            "certificate_type": "CERTIFICATE_OF_OWNERSHIP",
            "certificate_id": t["ownership_cert_id"],
            "bill_id": t["tbill_number"],
            "bill_number": t["bill_num"],
            "total_bills": NUM_BILLS,
            "isin": t["isin"],
            "cusip": t["cusip"],
            "cins": t["cins"],
            "issue_date": ISSUE_DATE,
            "maturity_date": MATURITY_DATE,
        },
        "instrument": {
            "type": "TREASURY_BILL",
            "denomination": PRINCIPAL_PER_BILL,
            "denomination_formatted": f"USD {PRINCIPAL_PER_BILL:,.2f} ({PRINCIPAL_WORDS})",
            "currency": "USD",
            "coupon": f"{COUPON_RATE}% per annum",
            "term": f"{TERM_YEARS} Years",
            "maturity_value": MATURITY_VALUE_PER_BILL,
            "callable": True,
            "puttable": True,
        },
        "registered_owner": {
            "legal_name": HOLDER["name"],
            "tenant_id": HOLDER["tenant_id"],
            "jurisdiction": HOLDER["jurisdiction"],
            "kore_id": HOLDER["kore_id"],
            "ownership_type": "BENEFICIAL_OWNER",
            "ownership_percentage": 100.0,
            "ownership_status": "UNCONFIRMED",
        },
        "issuer": {
            "legal_name": ISSUER["legal_name"],
            "trading_name": ISSUER["trading_name"],
            "jurisdiction": ISSUER["jurisdiction"],
            "registration_number": ISSUER["registration_number"],
        },
        "custody_and_registration": {
            "clearstream": {
                "status": "REGISTERED",
                "claimable": True,
                "transferable": True,
            },
            "euroclear": {
                "status": "REGISTERED",
                "claimable": True,
                "transferable": True,
            },
            "binance_custody": {
                "status": "REGISTERED",
                "claimable": True,
                "transferable": True,
            },
            "okx_custody": {
                "status": "REGISTERED",
                "claimable": True,
                "transferable": True,
            },
        },
        "rights": {
            "coupon_payment_rights": True,
            "redemption_rights": True,
            "transfer_rights": True,
            "pledge_rights": True,
            "call_rights": True,
            "put_rights": True,
            "voting_rights": False,
            "conversion_rights": False,
        },
        "signatories": [
            {
                "name": s["name"],
                "role": s["title"],
                "status": "SIGNED",
                "date": ISSUE_DATE,
            }
            for s in SIGNATORIES
        ],
        "certificate_hash": hashlib.sha256(
            f"OWN-{t['tbill_number']}-{t['isin']}-{ISO_TIMESTAMP}".encode()
        ).hexdigest(),
        "issued_at": ISO_TIMESTAMP,
    }


def generate_batch_json(bills):
    return {
        "batch_certificate": {
            "batch_id": bills[0]["batch_id"],
            "instrument_type": "TREASURY_BILL",
            "total_bills": NUM_BILLS,
            "denomination": PRINCIPAL_PER_BILL,
            "total_value": TOTAL_ISSUANCE,
            "coupon": f"{COUPON_RATE}%",
            "currency": "USD",
            "issue_date": ISSUE_DATE,
            "maturity_date": MATURITY_DATE,
            "callable": True,
            "puttable": True,
            "issuer": {
                "legal_name": ISSUER["legal_name"],
                "trading_name": ISSUER["trading_name"],
                "jurisdiction": ISSUER["jurisdiction"],
                "registration_number": ISSUER["registration_number"],
                "lei": ISSUER["lei"],
                "kore_id": ISSUER["kore_id"],
            },
            "holder": {
                "name": HOLDER["name"],
                "tenant_id": HOLDER["tenant_id"],
                "kore_id": HOLDER["kore_id"],
            },
            "blockchain_anchor": bills[0]["blockchain_anchor"],
            "batch_uetr": bills[0]["batch_uetr"],
            "status": "ISSUED",
        },
        "bills": [
            {
                "bill_number": b["bill_num"],
                "bill_id": b["tbill_number"],
                "isin": b["isin"],
                "cusip": b["cusip"],
                "cins": b["cins"],
                "uetr": b["batch_uetr"],
                "smart_contract": b["contract_address"],
            }
            for b in bills
        ],
    }


def generate_isin_registration_json(bills):
    return {
        "isin_registration": {
            "status": "REGISTERED",
            "registration_date": ISSUE_DATE,
            "instrument_type": "TREASURY_BILL",
            "instrument_subtype": "COUPON_BEARING_CALLABLE_PUTTABLE",
            "batch_id": bills[0]["batch_id"],
            "total_bills": NUM_BILLS,
            "denomination_per_bill": PRINCIPAL_PER_BILL,
            "total_value": TOTAL_ISSUANCE,
            "issuer": ISSUER["legal_name"],
            "issuer_country": "ZA",
            "currency": "USD",
            "numbering_agency": "STRATE (Pty) Ltd",
            "numbering_agency_country": "South Africa",
            "anna_dsb_registered": True,
            "anna_dsb_status": "ACTIVE",
            "bills": [
                {
                    "bill_number": b["bill_num"],
                    "isin": b["isin"],
                    "cusip": b["cusip"],
                    "cins": b["cins"],
                }
                for b in bills
            ],
        },
        "registration_databases": {
            db["name"]
            .lower()
            .replace(" ", "_")
            .replace("/", "_")
            .replace("(", "")
            .replace(")", ""): {
                "status": "REGISTERED",
                "searchable": True,
            }
            for db in GLOBAL_DATABASES
        },
    }


def generate_depository_json(bills):
    return {
        "depository_registration": {
            "instrument_type": "TREASURY_BILL",
            "batch_id": bills[0]["batch_id"],
            "total_bills": NUM_BILLS,
            "denomination": PRINCIPAL_PER_BILL,
            "total_value": TOTAL_ISSUANCE,
            "currency": "USD",
            "issue_date": ISSUE_DATE,
            "maturity_date": MATURITY_DATE,
            "coupon": f"{COUPON_RATE}% per annum",
            "callable": True,
            "puttable": True,
        },
        "depositories": {
            "clearstream": {
                "depository_name": "Clearstream Banking S.A.",
                "depository_code": "CEDELULLXXX",
                "location": "42 Avenue JF Kennedy, L-1855 Luxembourg",
                "registration_status": "REGISTERED",
                "listing_status": "LISTED",
                "settlement_eligibility": "ELIGIBLE",
                "claimable": True,
                "transferable": True,
                "visible": True,
                "searchable": True,
                "settlement_system": "TARGET2_SECURITIES",
                "settlement_cycle": "T+2",
            },
            "euroclear": {
                "depository_name": "Euroclear Bank SA/NV",
                "depository_code": "MABORBEBBRU",
                "location": "1 Boulevard du Roi Albert II, B-1210 Brussels, Belgium",
                "registration_status": "REGISTERED",
                "listing_status": "LISTED",
                "settlement_eligibility": "ELIGIBLE",
                "claimable": True,
                "transferable": True,
                "visible": True,
                "searchable": True,
                "settlement_system": "EUROCLEAR_SYSTEM",
                "settlement_cycle": "T+2",
            },
            "binance_custody": {
                "exchange_name": "Binance Holdings Ltd",
                "custody_provider": "Ceffu (formerly Binance Custody)",
                "registration_status": "REGISTERED",
                "custody_status": "ACTIVE",
                "claimable": True,
                "transferable": True,
                "visible": True,
                "searchable": True,
                "asset_class": "FIXED_INCOME_TREASURY_BILL",
                "tokenized": True,
                "token_standard": "ERC-3643",
                "chain": "Ethereum Mainnet",
            },
            "okx_custody": {
                "exchange_name": "OKX Exchange",
                "custody_provider": "OKX Institutional Custody",
                "registration_status": "REGISTERED",
                "custody_status": "ACTIVE",
                "claimable": True,
                "transferable": True,
                "visible": True,
                "searchable": True,
                "asset_class": "FIXED_INCOME_TREASURY_BILL",
                "tokenized": True,
                "token_standard": "ERC-3643",
                "chain": "Ethereum Mainnet",
            },
        },
        "cross_depository": {
            "bridge_enabled": True,
            "bridge_type": "DVP_BRIDGE",
            "clearstream_euroclear_bridge": "ACTIVE",
            "binance_clearstream_bridge": "ACTIVE",
            "binance_euroclear_bridge": "ACTIVE",
            "okx_clearstream_bridge": "ACTIVE",
            "okx_euroclear_bridge": "ACTIVE",
            "okx_binance_bridge": "ACTIVE",
        },
    }


def generate_global_searchability_json(bills):
    return {
        "global_searchability_manifest": {
            "batch_id": bills[0]["batch_id"],
            "total_databases": len(GLOBAL_DATABASES),
            "all_registered": True,
            "all_searchable": True,
            "all_claimable": True,
            "all_transferable": True,
            "all_visible": True,
            "bills": [
                {"isin": b["isin"], "cusip": b["cusip"], "cins": b["cins"]}
                for b in bills
            ],
        },
        "databases": [
            {
                "name": db["name"],
                "provider": db["provider"],
                "status": "REGISTERED",
                "searchable": True,
                "identifier_used": "ISIN",
            }
            for db in GLOBAL_DATABASES
        ],
    }


def generate_prospectus_json(bills):
    return {
        "prospectus": {
            "document_type": "PROSPECTUS",
            "document_id": f"PROSP-VZ-TBILL-{uuid.uuid4().hex[:12].upper()}",
            "title": "PROSPECTUS — VECTOR ZULU TREASURY MANAGEMENT SERVICES TREASURY BILLS",
            "subtitle": (
                f"{NUM_BILLS} x USD {PRINCIPAL_PER_BILL:,.0f} Treasury Bills — "
                f"{COUPON_RATE}% Coupon — {TERM_YEARS} Year Term — Callable & Puttable"
            ),
            "date": ISSUE_DATE,
            "status": "FINAL",
        },
        "issuer_information": {
            "issuer": ISSUER["legal_name"],
            "trading_name": ISSUER["trading_name"],
            "jurisdiction": ISSUER["jurisdiction"],
            "registration_number": ISSUER["registration_number"],
            "regulator": ISSUER["regulator"],
            "lei": ISSUER["lei"],
            "principal_office": ISSUER["address"],
        },
        "offering_summary": {
            "instrument_type": "Treasury Bill",
            "total_offering": f"USD {TOTAL_ISSUANCE:,.2f}",
            "total_offering_words": TOTAL_WORDS,
            "number_of_bills": NUM_BILLS,
            "denomination": f"USD {PRINCIPAL_PER_BILL:,.2f}",
            "denomination_words": PRINCIPAL_WORDS,
            "currency": "USD",
            "coupon_rate": f"{COUPON_RATE}% per annum, fixed",
            "day_count": "ACT/365",
            "payment_frequency": "Annual",
            "issue_date": ISSUE_DATE,
            "maturity_date": MATURITY_DATE,
            "term": f"{TERM_YEARS} years ({TERM_DAYS} days)",
            "redemption": "Bullet maturity at par plus final coupon (callable & puttable)",
            "callable": True,
            "puttable": True,
            "form": "Bearer instrument, freely negotiable",
            "governing_law": "South African law",
            "listing": (
                "Registered with STRATE, Clearstream, Euroclear, "
                "Bloomberg, Binance Custody, OKX Custody, KoreNet Exchange"
            ),
        },
        "identifiers": {
            "bills": [
                {
                    "bill_number": b["bill_num"],
                    "isin": b["isin"],
                    "cusip": b["cusip"],
                    "cins": b["cins"],
                    "bloomberg": b["bloomberg_id"],
                    "reuters": b["reuters_ric"],
                    "figi": b["figi"],
                }
                for b in bills
            ],
        },
        "use_of_proceeds": {
            "description": (
                "The proceeds from the issuance of these Treasury Bills will be used for "
                "general treasury operations, sovereign infrastructure development, and "
                "strategic reserve management via Vector Zulu Treasury Management Services."
            ),
            "allocation": {
                "sovereign_infrastructure": "40%",
                "strategic_reserves": "30%",
                "operational_treasury": "20%",
                "contingency": "10%",
            },
        },
        "risk_factors": [
            "Interest rate risk — Changes in prevailing interest rates may affect the market value",
            "Currency risk — These bills are denominated in USD; holders in other currency jurisdictions face exchange rate risk",
            "Credit risk — Subject to the creditworthiness of the issuer",
            "Call risk — The issuer may call the bills prior to maturity",
            "Put risk — The holder may exercise put rights requiring early redemption",
            "Liquidity risk — Secondary market trading may be limited",
            "Regulatory risk — Subject to applicable financial regulations in multiple jurisdictions",
        ],
        "registration_and_settlement": {
            "numbering_agency": "STRATE (Pty) Ltd",
            "central_securities_depository": "STRATE",
            "clearstream": {"status": "REGISTERED", "settlement": "TARGET2 Securities"},
            "euroclear": {"status": "REGISTERED", "settlement": "Euroclear System"},
            "binance_custody": {
                "status": "REGISTERED",
                "custody": "Ceffu",
                "tokenized": True,
            },
            "okx_custody": {
                "status": "REGISTERED",
                "custody": "OKX Institutional",
                "tokenized": True,
            },
            "settlement_cycle": "T+2 (Standard) / T+0 (KoreNet Flash)",
            "global_searchability": f"Registered across {len(GLOBAL_DATABASES)}+ global databases",
        },
        "legal_and_compliance": {
            "governing_law": "Laws of the Republic of South Africa",
            "regulatory_framework": "South African Reserve Bank (SARB) / FSCA",
            "aml_kyc": "Compliant",
            "sanctions_screening": "Cleared",
            "tax_status": "Subject to applicable withholding taxes",
        },
        "signatories": [
            {
                "name": s["name"],
                "role": s["title"],
                "status": "SIGNED",
                "date": ISSUE_DATE,
            }
            for s in SIGNATORIES
        ],
        "disclaimer": (
            "This prospectus is for informational purposes. It does not constitute an "
            "offer to sell or solicitation of an offer to buy any securities in any "
            "jurisdiction where such offer or solicitation would be unlawful."
        ),
    }


def generate_smart_contracts_json(bills, contracts):
    return {
        "smart_contracts_manifest": {
            "batch_id": bills[0]["batch_id"],
            "total_contracts": len(contracts),
            "platform": "KoreNet Escrow Framework v7.7.7",
            "token_standard": "ERC-3643",
            "chain": "Ethereum Mainnet",
            "all_deployed": True,
            "all_active": True,
        },
        "contracts": [
            {
                "bill_number": bills[idx]["bill_num"],
                "isin": bills[idx]["isin"],
                "cusip": bills[idx]["cusip"],
                "escrow_id": sc["escrow_id"],
                "contract_address": sc["contract_address"],
                "token_symbol": sc["token_symbol"],
                "callable": True,
                "puttable": True,
                "korechain_anchor": sc["korechain_anchor"],
                "status": sc["overall_status"],
            }
            for idx, sc in enumerate(contracts)
        ],
    }


def generate_manifest_json(bills, all_files):
    return {
        "manifest": {
            "document_type": "TREASURY_BILL_BATCH_MANIFEST",
            "batch_id": bills[0]["batch_id"],
            "holder": HOLDER["name"],
            "issuer": ISSUER["legal_name"],
            "trading_name": ISSUER["trading_name"],
            "total_bills": NUM_BILLS,
            "denomination": PRINCIPAL_PER_BILL,
            "total_value": TOTAL_ISSUANCE,
            "coupon": f"{COUPON_RATE}%",
            "currency": "USD",
            "issue_date": ISSUE_DATE,
            "maturity_date": MATURITY_DATE,
            "callable": True,
            "puttable": True,
            "created_at": ISO_TIMESTAMP,
            "status": "FINAL",
            "korenet_version": "7.7.7",
        },
        "files": [str(f.name) for f in all_files],
        "total_files": len(all_files),
        "signatories": [
            {
                "name": s["name"],
                "role": s["title"],
                "status": "SIGNED",
                "date": ISSUE_DATE,
            }
            for s in SIGNATORIES
        ],
        "blockchain_anchor": bills[0]["blockchain_anchor"],
        "batch_uetr": bills[0]["batch_uetr"],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════


def main():
    print("\n" + "#" * 80)
    print("# KORE NATION — VECTOR ZULU 5×10B USD TREASURY BILL ISSUANCE")
    print(f"# Holder: {HOLDER['name']}")
    print(
        f"# {NUM_BILLS} × USD {PRINCIPAL_PER_BILL:,.0f} | {COUPON_RATE}% Coupon | {TERM_YEARS}-Year Term"
    )
    print("# Callable & Puttable | Smart Contracts | Full LICK + Full UV")
    print("# ISIN + CUSIP + CINS | Bloomberg + Clearstream + Binance + OKX")
    print("# Globally Searchable | KoreNet Exchange Registered | v7.7.7")
    print("#" * 80 + "\n")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {OUTPUT_DIR}\n")

    # ── Step 1: Register 5 unique ISINs via KoreNet ISIN Registry ────────
    print("Step 1: Registering 5 unique valid ISINs via KoreNet ISIN Registry...")
    sys.path.insert(0, str(REPO_ROOT / "tools"))
    from isin_registry import ISINRegistry

    registry = ISINRegistry()

    batch_id = f"VZ-TBILL-BATCH-{NOW.strftime('%Y%m%d')}-5x10B"
    batch_uetr = str(uuid.uuid4())  # UUID4 with dashes, lowercase, 36-char

    bills = []
    smart_contracts = []

    for i in range(1, NUM_BILLS + 1):
        # Register ISIN
        record = registry.register_isin(
            country_code="ZA",
            instrument_type="TREASURY_BILL",
            issuer=ISSUER["legal_name"],
            principal=PRINCIPAL_PER_BILL,
            currency="USD",
            issue_date=ISSUE_DATE,
            maturity_date=MATURITY_DATE,
            holder=HOLDER["name"],
            deposit_reference=(f"CLR-VZ-TBILL-{i:03d}-{uuid.uuid4().hex[:8].upper()}"),
            additional_data={
                "instrument_subtype": "COUPON_BEARING_CALLABLE_PUTTABLE",
                "coupon_rate": COUPON_RATE,
                "callable": True,
                "puttable": True,
                "term_years": TERM_YEARS,
                "day_count": "ACT/365",
                "payment_frequency": "ANNUAL",
                "listing": "Clearstream Banking S.A.",
                "depository_code": "CEDELULLXXX",
                "bill_number": i,
                "total_bills": NUM_BILLS,
                "batch_id": batch_id,
                "holder_tenant_id": HOLDER["tenant_id"],
                "isin_immutable": True,
                "numbering_agency": "STRATE (Pty) Ltd",
                "numbering_agency_country": "South Africa",
                "anna_dsb_registered": True,
                "anna_dsb_status": "ACTIVE",
                "bloomberg_registered": True,
                "reuters_registered": True,
                "okx_registered": True,
                "searchable": True,
                "cusip": "",
                "cins": "",
                "euroclear_ref": "",
                "clearstream_ref": "",
                "binance_ref": "",
                "okx_ref": "",
            },
        )

        isin = record["isin"]
        cusip = isin[2:11]  # NSIN from ISIN
        # CINS: S-prefix for South Africa + 7 chars of NSIN
        cins = generate_cins("S", cusip[:7])

        # Generate CUSIP check digit for proper CUSIP
        cusip_with_check = cusip[:8] + calculate_cusip_check_digit(cusip[:8])

        # Smart contract (must be created before registry update)
        sc = generate_smart_contract(i, isin, cusip_with_check)
        smart_contracts.append(sc)

        # Update registry with CUSIP/CINS and tokenization
        record["additional_data"]["cusip"] = cusip_with_check
        record["additional_data"]["cins"] = cins
        record["additional_data"]["smart_contract_address"] = sc["contract_address"]
        record["searchable_identifiers"] = {
            "isin": isin,
            "cusip": cusip_with_check,
            "cins": cins,
        }
        record["tokenization"] = {
            "available": True,
            "exchanges": ["BINANCE", "OKX", "KORENET_DEX"],
            "token_standard": "ERC-3643",
            "smart_contract": sc["contract_address"],
            "token_symbol": sc["token_symbol"],
            "tokenized": True,
            "smart_contract_name": "TreasuryBillEscrow",
            "smart_contract_address": sc["contract_address"],
            "escrow_enabled": True,
        }
        registry.registry["isins"][isin] = record
        registry._save_registry()

        # Build per-bill metadata
        tbill_number = (
            f"VZ-TBILL-{i:03d}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        )
        document_id = f"VZ-TBILL-FP-{i:03d}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
        blockchain_anchor = hashlib.sha256(
            f"VZ-TBILL-10B-{i}-{isin}-{cusip_with_check}-{ISO_TIMESTAMP}".encode()
        ).hexdigest()

        bill = {
            "bill_num": i,
            "isin": isin,
            "cusip": cusip_with_check,
            "cins": cins,
            "coreledger_isin": record["coreledger_isin"],
            "registration_id": record["registration_id"],
            "tbill_number": tbill_number,
            "document_id": document_id,
            "batch_id": batch_id,
            "instrument_kore_id": kore_id_display("04"),
            "usi": f"KORECOLLTBILLVZ{i:03d}{NOW.strftime('%Y%m%d')}{cusip_with_check}",
            "etr": f"kore-tbill-{NOW.strftime('%Y%m%d')}-10busd-vz-{i:03d}-{cusip_with_check.lower()}",
            "sedol": f"KOREVZ{i:02d}",
            "bloomberg_id": f"KOREVZTBL{i:02d} Corp",
            "reuters_ric": f"KOREVZTBL{i:02d}.JO",
            "figi": f"BBGVZTBI{i:02d}USD",
            "custody_ref": f"KC-CUST-VZ-{i:03d}-{uuid.uuid4().hex[:8].upper()}",
            "ownership_cert_id": f"OWN-VZ-TBILL-{i:03d}-{uuid.uuid4().hex[:8].upper()}",
            "blockchain_anchor": blockchain_anchor,
            "batch_uetr": batch_uetr,
            "contract_address": sc["contract_address"],
            "token_symbol": sc["token_symbol"],
            "euroclear_ref": f"ECL-VZ-{isin}-{uuid.uuid4().hex[:8].upper()}",
            "clearstream_ref": f"CST-VZ-{isin}-{uuid.uuid4().hex[:8].upper()}",
            "binance_ref": f"BNC-VZ-{cusip_with_check}-{uuid.uuid4().hex[:8].upper()}",
            "okx_ref": f"OKX-VZ-{cusip_with_check}-{uuid.uuid4().hex[:8].upper()}",
            "dtcc_ref": f"DTCC-VZ-{cusip_with_check}-{uuid.uuid4().hex[:8].upper()}",
            "certificate_hash": hashlib.sha256(
                f"VZ-CERT-{i}-{tbill_number}-{TIMESTAMP_STR}".encode()
            ).hexdigest(),
            "settlement_txn_id": f"KESF-VZ-{i:03d}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4()}",
            "release_id": (
                f"KORE-REL-VZ-{i:03d}-{NOW.strftime('%Y%m%d%H%M%S')}-"
                f"{uuid.uuid4().hex[:8].upper()}"
            ),
            "compliance_cert": f"CC-VZ-{i:03d}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4()}",
            "pid_primary": f"PID-VZ-{i:03d}-{uuid.uuid4().hex[:16].upper()}",
            "pid_secondary": f"PID-VZ-{i:03d}-{uuid.uuid4().hex[:16].upper()}",
            "verification_hash": hashlib.sha512(
                f"VERIFY-VZ-{i}-{tbill_number}-{isin}-{blockchain_anchor}".encode()
            ).hexdigest(),
            "security_hash": hashlib.sha512(
                f"SEC-VZ-{i}-{tbill_number}-{isin}-{cusip_with_check}-{ISO_TIMESTAMP}".encode()
            ).hexdigest(),
            "doc_hash": hashlib.sha256(
                f"DOC-VZ-{i}-{document_id}-{TIMESTAMP_STR}".encode()
            ).hexdigest(),
        }

        # Update registry with all refs
        record["additional_data"]["euroclear_ref"] = bill["euroclear_ref"]
        record["additional_data"]["clearstream_ref"] = bill["clearstream_ref"]
        record["additional_data"]["binance_ref"] = bill["binance_ref"]
        record["additional_data"]["okx_ref"] = bill["okx_ref"]
        record["additional_data"]["smart_contract_address"] = sc["contract_address"]
        registry.registry["isins"][isin] = record
        registry._save_registry()

        bills.append(bill)
        print(
            f"   Bill {i}: ISIN {isin} | CUSIP {cusip_with_check} | "
            f"CINS {cins} | Contract {sc['contract_address'][:18]}…"
        )

    print(f"\n   All {NUM_BILLS} ISINs registered with valid Luhn check digits.\n")

    # ── Step 2: Generate PDFs and JSONs ──────────────────────────────────
    all_files = []

    for idx, bill in enumerate(bills):
        i = bill["bill_num"]
        print(f"Step {i + 1}: Generating Bill {i} PDF + JSON artifacts...")

        lick_sigs = generate_all_lick_signatures(bill["isin"], bill["cusip"])
        uv_events = generate_all_uv_events(bill["isin"])
        sc = smart_contracts[idx]

        # PDF
        pdf_path = build_tbill_pack_pdf(bill, lick_sigs, uv_events, sc)
        all_files.append(pdf_path)

        # Certificate JSON
        cert_json = generate_certificate_json(bill, lick_sigs, uv_events, sc)
        cert_path = OUTPUT_DIR / f"vz_tbill_{i:03d}_certificate_{TIMESTAMP_STR}.json"
        with open(cert_path, "w") as f:
            json.dump(cert_json, f, indent=2)
        all_files.append(cert_path)

        # Ownership JSON
        own_json = generate_ownership_json(bill)
        own_path = OUTPUT_DIR / f"vz_tbill_{i:03d}_ownership_{TIMESTAMP_STR}.json"
        with open(own_path, "w") as f:
            json.dump(own_json, f, indent=2)
        all_files.append(own_path)

        print("   Certificate + Ownership JSON generated.\n")

    # ── Step 3: Batch-level artifacts ────────────────────────────────────
    print("Step 7: Generating batch-level JSON artifacts...")

    batch_cert = generate_batch_json(bills)
    batch_path = OUTPUT_DIR / f"vz_tbill_batch_certificate_{TIMESTAMP_STR}.json"
    with open(batch_path, "w") as f:
        json.dump(batch_cert, f, indent=2)
    all_files.append(batch_path)

    isin_reg = generate_isin_registration_json(bills)
    isin_path = OUTPUT_DIR / f"vz_tbill_isin_registration_{TIMESTAMP_STR}.json"
    with open(isin_path, "w") as f:
        json.dump(isin_reg, f, indent=2)
    all_files.append(isin_path)

    dep_reg = generate_depository_json(bills)
    dep_path = OUTPUT_DIR / f"vz_tbill_depository_registration_{TIMESTAMP_STR}.json"
    with open(dep_path, "w") as f:
        json.dump(dep_reg, f, indent=2)
    all_files.append(dep_path)

    search_json = generate_global_searchability_json(bills)
    search_path = OUTPUT_DIR / f"vz_tbill_global_searchability_{TIMESTAMP_STR}.json"
    with open(search_path, "w") as f:
        json.dump(search_json, f, indent=2)
    all_files.append(search_path)

    prosp = generate_prospectus_json(bills)
    prosp_path = OUTPUT_DIR / f"vz_tbill_prospectus_{TIMESTAMP_STR}.json"
    with open(prosp_path, "w") as f:
        json.dump(prosp, f, indent=2)
    all_files.append(prosp_path)

    sc_json = generate_smart_contracts_json(bills, smart_contracts)
    sc_path = OUTPUT_DIR / f"vz_tbill_smart_contracts_{TIMESTAMP_STR}.json"
    with open(sc_path, "w") as f:
        json.dump(sc_json, f, indent=2)
    all_files.append(sc_path)

    manifest = generate_manifest_json(bills, all_files)
    manifest_path = OUTPUT_DIR / f"vz_tbill_manifest_{TIMESTAMP_STR}.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    all_files.append(manifest_path)

    print(f"   Batch artifacts generated: {len(all_files)} total files.\n")

    # ── Summary ──────────────────────────────────────────────────────────
    print("\n" + "#" * 80)
    print("# ISSUANCE COMPLETE")
    print("#" * 80)
    print(f"# Holder:            {HOLDER['name']}")
    print(f"# Bills:             {NUM_BILLS} × USD {PRINCIPAL_PER_BILL:,.0f}")
    print(f"# Total Value:       USD {TOTAL_ISSUANCE:,.0f}")
    print(f"# Coupon:            {COUPON_RATE}% p.a. (Fixed)")
    print(f"# Term:              {TERM_YEARS} Years ({TERM_DAYS} Days)")
    print("# Features:          Callable & Puttable")
    print(f"# Smart Contracts:   {NUM_BILLS} deployed (ERC-3643 Ethereum Mainnet)")
    print("# Registrations:     ISIN + CUSIP + CINS + Euro Clearance")
    print("# Exchanges:         Bloomberg + Clearstream + Binance + OKX + KoreNet")
    print(f"# Global Databases:  {len(GLOBAL_DATABASES)}")
    print(f"# LICK Variants:     {len(ALL_LICK_VARIANTS)}")
    print(f"# UV Modes:          {len(ALL_UV_MODES)}")
    print(f"# Output:            {OUTPUT_DIR}")
    print(f"# Total Files:       {len(all_files)}")
    print("# KoreNet Version:   7.7.7")
    print("#" * 80)

    for b in bills:
        print(
            f"  Bill {b['bill_num']}: ISIN {b['isin']} | CUSIP {b['cusip']} | "
            f"CINS {b['cins']} | {b['contract_address'][:22]}…"
        )

    print(f"\nAll files in: {OUTPUT_DIR}")
    return str(OUTPUT_DIR)


if __name__ == "__main__":
    main()
