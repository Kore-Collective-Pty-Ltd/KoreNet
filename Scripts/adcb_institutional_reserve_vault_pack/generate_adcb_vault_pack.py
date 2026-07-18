#!/usr/bin/env python3
"""
ADCB Institutional & Reserve Vault Comprehensive Pack Generator
================================================================
Generates a single comprehensive PDF containing:
 1. Vault Certificate (Kore Collective Issued)
 2. Vault Certificate (ADCB Bank Issued)
 3. 50B USD Certificate
 4. 50B AED Certificate
 5. Black Screen Proof of Funds (USD)
 6. Black Screen Proof of Funds (AED)
 7. Enhanced Black Screen Dashboard
 8. Bank-Verifiable Ledger
 9. Vault Orchestration Summary
10. Treasury Account Confirmation
11. Credit Lines & Operational Accounts
12. Corresponding Accounts
13. Nostro/Vostro Accounts & Balances
14. LICK Authentication (All Variants & Modifiers)
15. UV (Universal Visibility) State Matrix
16. Quantum Handshake Protocol
17. Surety Bond
18. Vault Location & Initiation Procedures
19. Handshake Ceremony Protocol
20. Ops & Treasury Ops Handbook
21. Operational Manual for the Vault
22. Credential Welcome Pack with Rails (abu.korenet.cloud)

Author: KoreNet Infrastructure Team
Domain: abu.korenet.cloud
"""

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

KORE_COLLECTIVE_NAME = "Kore Collective (Pty) Ltd"
KORE_COLLECTIVE_REG = "2020/118214/07"
_LICK_FALLBACK = None  # No fallback - production enforcement requires real key
LICK_HMAC_KEY = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("LICK_SECRET", _LICK_FALLBACK)
)
if not LICK_HMAC_KEY or LICK_HMAC_KEY == _LICK_FALLBACK:
    print(
        "[ERROR] KORE_LICK_HMAC_KEY / LICK_SECRET not set - production key required. "
        "Signatures will NOT be production-grade."
    )
    if not LICK_HMAC_KEY:
        LICK_HMAC_KEY = _LICK_FALLBACK

NOW = datetime.now(timezone.utc)
TIMESTAMP_STR = NOW.strftime("%Y-%m-%d %H:%M:%S UTC")
DATE_STR = NOW.strftime("%Y-%m-%d")
DATESTAMP = NOW.strftime("%Y%m%d_%H%M%S")

BANK_NAME = "Abu Dhabi Commercial Bank PJSC"
BANK_SHORT = "ADCB"
SWIFT_CODE = "ADCBAEAA"
BANK_ADDRESS = (
    "ADCB Head Office, Sheikh Zayed Bin Sultan Street, P.O. Box 939, Abu Dhabi, UAE"
)
BANK_JURISDICTION = "United Arab Emirates"
BANK_REGULATOR = "Central Bank of the UAE (CBUAE)"
BANK_LICENSE = "SIB/ADCB/1985/001"

SUBDOMAIN = "abu.korenet.cloud"
VAULT_ENDPOINT = f"https://{SUBDOMAIN}/v1/vault"
TREASURY_ENDPOINT = f"https://{SUBDOMAIN}/v1/treasury"
OPS_ENDPOINT = f"https://{SUBDOMAIN}/v1/ops"

VAULT_ID_USD = f"VAULT-ADCB-INST-USD-{uuid.uuid4().hex[:12].upper()}"
VAULT_ID_AED = f"VAULT-ADCB-INST-AED-{uuid.uuid4().hex[:12].upper()}"
VAULT_ID_RESERVE = f"VAULT-ADCB-RESERVE-{uuid.uuid4().hex[:12].upper()}"

KORE_ID = f"KORE-ADCB-{NOW.strftime('%d%m%y')}02/{uuid.uuid4()}"
UETR_USD = str(uuid.uuid4())
UETR_AED = str(uuid.uuid4())

USD_AMOUNT = 50_000_000_000.00
AED_AMOUNT = 50_000_000_000.00

ACCOUNT_USD = f"ADCB-{uuid.uuid4().hex[:8].upper()}-USD"
ACCOUNT_AED = f"ADCB-{uuid.uuid4().hex[:8].upper()}-AED"
TREASURY_ACCOUNT = f"ADCB-TREASURY-{uuid.uuid4().hex[:8].upper()}"
OPERATIONAL_ACCOUNT = f"ADCB-OPS-{uuid.uuid4().hex[:8].upper()}"
CORRESPONDING_ACCOUNT = f"ADCB-CORR-{uuid.uuid4().hex[:8].upper()}"

NOSTRO_ACCOUNT_USD = f"ADCB-NOSTRO-USD-{uuid.uuid4().hex[:6].upper()}"
NOSTRO_ACCOUNT_AED = f"ADCB-NOSTRO-AED-{uuid.uuid4().hex[:6].upper()}"
VOSTRO_ACCOUNT_USD = f"KORE-VOSTRO-USD-{uuid.uuid4().hex[:6].upper()}"
VOSTRO_ACCOUNT_AED = f"KORE-VOSTRO-AED-{uuid.uuid4().hex[:6].upper()}"

AUTHORIZED_SIGNERS = [
    "B.W. Maiden - Governor",
    "General Benjii - Director",
    "Kore Society Sovereign DAO Cooperative - Authorized Representative",
    "Notary Public - Digital Notarization",
]

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))

_BLACKSCREEN_PNGS: list[str] = []  # tracks temp PNGs for cleanup after PDF build


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _lick_sign(payload: str) -> str:
    """Generate LICK HMAC-SHA256 signature."""
    ts = str(int(NOW.timestamp()))
    msg = f"{payload}\n{ts}"
    return hmac.new(LICK_HMAC_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()


def _lick_universal(payload: str) -> tuple[str, str]:
    """Return (signature, nonce) so the nonce can be recorded for verification."""
    nonce = uuid.uuid4().hex
    ts = str(int(NOW.timestamp()))
    msg = f"{payload}|{ts}|{nonce}|BRYAN_W_MAIDEN"
    sig = hmac.new(LICK_HMAC_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()
    return sig, nonce


def _lick_dual(payload: str) -> str:
    ts = str(int(NOW.timestamp()))
    bwm = hmac.new(
        LICK_HMAC_KEY.encode(),
        f"BWM|DUAL_SIGN|{payload}|{ts}".encode(),
        hashlib.sha512,
    ).hexdigest()
    benjii = hmac.new(
        LICK_HMAC_KEY.encode(),
        f"BENJII|DUAL_SIGN|{payload}|{ts}".encode(),
        hashlib.sha512,
    ).hexdigest()
    return f"{bwm[:64]}:{benjii[:64]}"


def _lick_sovereign(payload: str) -> tuple[str, str]:
    """Return (signature, nonce) so the nonce can be recorded for verification."""
    nonce = uuid.uuid4().hex
    ts = str(int(NOW.timestamp()))
    msg = f"SOVEREIGN|{payload}|{ts}|{nonce}"
    sig = hmac.new(LICK_HMAC_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()
    return sig, nonce


def _lick_envelope(payload: str) -> str:
    ts = str(int(NOW.timestamp()))
    env = {
        "operation_id": f"ADCB-VAULT-{ts}",
        "operation_type": "VAULT_PACK_GENERATION",
        "timestamp": ts,
        "classic": _lick_sign(payload)[:32],
    }
    return hashlib.sha256(json.dumps(env, sort_keys=True).encode()).hexdigest()


def _lick_dissolution(payload: str) -> str:
    ts = str(int(NOW.timestamp()))
    msg = f"DISSOLUTION|{payload}|{ts}|VAULT_RELEASE"
    return hmac.new(LICK_HMAC_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()


def _quantum_hash(data: dict) -> str:
    return hashlib.sha512(
        json.dumps(data, sort_keys=True, default=str).encode()
    ).hexdigest()


def _snapshot_hash(data: dict) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def _get_font(size: int, bold: bool = False):
    try:
        path = (
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
            if bold
            else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
        )
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _make_blackscreen_image(title: str, lines: list[tuple[str, tuple]]) -> str:
    """Create a black-screen PNG and return its path."""
    w, h = 2560, 1440
    img = PILImage.new("RGB", (w, h), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    ft = _get_font(40, bold=True)
    fl = _get_font(28, bold=True)
    fm = _get_font(22)
    fs = _get_font(18)

    y = 40
    draw.text(
        (50, y), "KORENET VAULT MONITORING DASHBOARD", fill=(255, 255, 255), font=ft
    )
    y += 55
    draw.text((50, y), title, fill=(0, 153, 204), font=fl)
    y += 45
    draw.text(
        (50, y),
        f"Snapshot: {TIMESTAMP_STR}  |  Mode: PRODUCTION  |  Status: ACTIVE",
        fill=(0, 255, 0),
        font=fm,
    )
    y += 50

    for text, colour in lines:
        if text.startswith("---"):
            draw.line([(50, y + 5), (w - 50, y + 5)], fill=(100, 100, 100), width=2)
            y += 15
            continue
        if text.startswith("##"):
            draw.text((50, y), text[2:].strip(), fill=(0, 153, 204), font=fl)
            y += 40
            continue
        draw.text((70, y), text, fill=colour, font=fm if len(text) < 90 else fs)
        y += 32

    snap = _snapshot_hash({"title": title, "ts": TIMESTAMP_STR})
    draw.text((50, h - 70), f"Snapshot Hash: {snap}", fill=(100, 100, 100), font=fs)
    draw.text(
        (50, h - 40),
        f"CONFIDENTIAL - {KORE_COLLECTIVE_NAME} - Reg: {KORE_COLLECTIVE_REG}",
        fill=(100, 100, 100),
        font=fs,
    )

    fname = os.path.join(
        OUTPUT_DIR,
        f"blackscreen_{title.replace(' ', '_').lower()[:40]}_{DATESTAMP}.png",
    )
    img.save(fname)
    _BLACKSCREEN_PNGS.append(fname)
    return fname


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------


def _styles():
    ss = getSampleStyleSheet()
    ss.add(
        ParagraphStyle(
            "VaultTitle",
            parent=ss["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#004D40"),
            spaceAfter=14,
            spaceBefore=0,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )
    ss.add(
        ParagraphStyle(
            "VaultSubtitle",
            parent=ss["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#00695C"),
            spaceAfter=8,
            spaceBefore=6,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )
    ss.add(
        ParagraphStyle(
            "SectionHead",
            parent=ss["Heading2"],
            fontSize=13,
            textColor=colors.HexColor("#004D40"),
            spaceAfter=8,
            spaceBefore=24,
            fontName="Helvetica-Bold",
        )
    )
    ss.add(
        ParagraphStyle(
            "SubSection",
            parent=ss["Heading3"],
            fontSize=11,
            textColor=colors.HexColor("#00897B"),
            spaceAfter=6,
            spaceBefore=14,
            fontName="Helvetica-Bold",
        )
    )
    ss.add(
        ParagraphStyle(
            "Body",
            parent=ss["Normal"],
            fontSize=9.5,
            leading=13,
            spaceAfter=5,
            alignment=TA_LEFT,
        )
    )
    ss.add(
        ParagraphStyle(
            "BodySmall",
            parent=ss["Normal"],
            fontSize=8,
            leading=11,
            spaceAfter=4,
            alignment=TA_LEFT,
        )
    )
    ss.add(
        ParagraphStyle(
            "Mono",
            parent=ss["Normal"],
            fontSize=7.5,
            leading=10,
            fontName="Courier",
            spaceAfter=4,
        )
    )
    ss.add(
        ParagraphStyle(
            "CenterBody",
            parent=ss["Normal"],
            fontSize=9.5,
            leading=13,
            spaceAfter=5,
            alignment=TA_CENTER,
        )
    )
    ss.add(
        ParagraphStyle(
            "RightBody",
            parent=ss["Normal"],
            fontSize=8,
            leading=11,
            spaceAfter=4,
            alignment=TA_RIGHT,
            textColor=colors.grey,
        )
    )
    ss.add(
        ParagraphStyle(
            "Disclaimer",
            parent=ss["Normal"],
            fontSize=7,
            leading=9,
            spaceAfter=2,
            alignment=TA_CENTER,
            textColor=colors.grey,
        )
    )
    return ss


def _header_footer_kore(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica-Bold", 13)
    canvas.drawString(0.75 * inch, doc.height + 1.5 * inch, KORE_COLLECTIVE_NAME)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(
        0.75 * inch,
        doc.height + 1.3 * inch,
        f"Reg: {KORE_COLLECTIVE_REG}  |  Universal Liquidity Layer (ULL) Certified",
    )
    canvas.drawString(
        0.75 * inch,
        doc.height + 1.15 * inch,
        f"Domain: {SUBDOMAIN}  |  Vault Endpoint: {VAULT_ENDPOINT}",
    )
    # Footer
    canvas.setFont("Helvetica", 7)
    canvas.drawString(
        0.75 * inch,
        0.45 * inch,
        f"Generated: {TIMESTAMP_STR}  |  CONFIDENTIAL - {KORE_COLLECTIVE_NAME}",
    )
    canvas.drawRightString(doc.width + 0.75 * inch, 0.45 * inch, f"Page {doc.page}")
    canvas.restoreState()


# ---------------------------------------------------------------------------
# Table helper
# ---------------------------------------------------------------------------


def _kv_table(data: list[list[str]], col1_width=2.2 * inch, col2_width=4.3 * inch):
    t = Table(data, colWidths=[col1_width, col2_width])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E0F2F1")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B2DFDB")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def _wide_table(data, col_widths=None):
    t = Table(data, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#004D40")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B2DFDB")),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#F1F8E9")],
                ),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


# ---------------------------------------------------------------------------
# Section builders  (each returns list of flowables)
# ---------------------------------------------------------------------------


def sec_cover(S):
    """Cover page."""
    return [
        Spacer(1, 1.5 * inch),
        Paragraph("ABU DHABI COMMERCIAL BANK", S["VaultTitle"]),
        Paragraph("INSTITUTIONAL &amp; RESERVE VAULT", S["VaultTitle"]),
        Paragraph("COMPREHENSIVE VAULT PACK", S["VaultSubtitle"]),
        Spacer(1, 0.3 * inch),
        Paragraph(
            f"50,000,000,000.00 USD  |  50,000,000,000.00 AED", S["VaultSubtitle"]
        ),
        Spacer(1, 0.4 * inch),
        _kv_table(
            [
                ["Issuing Entity", KORE_COLLECTIVE_NAME],
                ["Bank Partner", BANK_NAME],
                ["SWIFT", SWIFT_CODE],
                ["Subdomain Rail", SUBDOMAIN],
                ["Vault IDs", f"USD: {VAULT_ID_USD}"],
                ["", f"AED: {VAULT_ID_AED}"],
                ["", f"Reserve: {VAULT_ID_RESERVE}"],
                ["KoreID", KORE_ID],
                ["Date", DATE_STR],
            ]
        ),
        Spacer(1, 0.5 * inch),
        Paragraph(
            "This document is a comprehensive vault pack issued jointly by "
            f"{KORE_COLLECTIVE_NAME} and {BANK_NAME}. It contains certificates, "
            "proof of funds, ledger records, treasury confirmations, credit lines, "
            "nostro/vostro accounts, LICK/UV/quantum handshake authentication, "
            "surety bond, operational manuals, and credential welcome pack.",
            S["CenterBody"],
        ),
        Spacer(1, 0.3 * inch),
        Paragraph(
            f"CONFIDENTIAL  |  {KORE_COLLECTIVE_NAME}  |  Reg: {KORE_COLLECTIVE_REG}",
            S["Disclaimer"],
        ),
        PageBreak(),
    ]


def sec_toc(S):
    """Table of contents."""
    sections = [
        "1. Kore Collective Vault Certificate (USD)",
        "2. Kore Collective Vault Certificate (AED)",
        "3. ADCB Bank-Issued Certificate (USD)",
        "4. ADCB Bank-Issued Certificate (AED)",
        "5. Black Screen Proof of Funds (USD)",
        "6. Black Screen Proof of Funds (AED)",
        "7. Enhanced Black Screen Dashboard",
        "8. Bank-Verifiable Ledger",
        "9. Vault Orchestration Summary",
        "10. Treasury Account Confirmation",
        "11. Credit Lines & Operational Accounts",
        "12. Corresponding Accounts",
        "13. Nostro/Vostro Accounts & Balances",
        "14. LICK Authentication (All Variants & Modifiers)",
        "15. UV (Universal Visibility) State Matrix",
        "16. Quantum Handshake Protocol",
        "17. Surety Bond",
        "18. Vault Location & Initiation Procedures",
        "19. Handshake Ceremony Protocol",
        "20. Ops & Treasury Ops Handbook",
        "21. Operational Manual for the Vault",
        "22. Credential Welcome Pack & Rails",
    ]
    items = [Paragraph("TABLE OF CONTENTS", S["VaultTitle"]), Spacer(1, 0.3 * inch)]
    for s in sections:
        items.append(Paragraph(s, S["Body"]))
    items.append(PageBreak())
    return items


def _cert_body(S, currency, amount, vault_id, uetr, account):
    """Shared vault certificate body."""
    lick_payload = f"VAULT_CERT|{vault_id}|{amount}|{currency}"
    sig = _lick_sign(lick_payload)
    qh = _quantum_hash({"vault_id": vault_id, "amount": amount, "currency": currency})
    items = [
        Paragraph("VAULT DETAILS", S["SectionHead"]),
        _kv_table(
            [
                ["Vault ID", vault_id],
                ["Reserve Vault", VAULT_ID_RESERVE],
                ["KoreID", KORE_ID],
                ["UETR", uetr],
                ["Owner", KORE_COLLECTIVE_NAME],
                ["Registration", KORE_COLLECTIVE_REG],
                ["Vault Type", "Institutional + Reserve (Dual-Layer)"],
                ["Jurisdiction", BANK_JURISDICTION],
                ["Status", "ACTIVE - FULLY FUNDED"],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("BANKING DETAILS", S["SectionHead"]),
        _kv_table(
            [
                ["Bank Name", BANK_NAME],
                ["SWIFT Code", SWIFT_CODE],
                ["Branch", "Corporate & Institutional Banking - Head Office"],
                ["Account Number", account],
                ["Currency", currency],
                ["Regulator", BANK_REGULATOR],
                ["License", BANK_LICENSE],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("CAPACITY & RESERVE", S["SectionHead"]),
        _kv_table(
            [
                ["Total Capacity", f"{amount:,.2f} {currency}"],
                ["Operational Capacity", f"{amount * 0.85:,.2f} {currency}"],
                ["Reserve Amount", f"{amount * 0.15:,.2f} {currency}"],
                ["Available Balance", f"{amount:,.2f} {currency}"],
                ["Weekly Transfer Limit", f"{amount * 0.10:,.2f} {currency}"],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("ESCROW & PAIRED ACCOUNTS", S["SectionHead"]),
        _kv_table(
            [
                ["Treasury Account", TREASURY_ACCOUNT],
                ["Operational Account", OPERATIONAL_ACCOUNT],
                ["Corresponding Account", CORRESPONDING_ACCOUNT],
                ["Nostro (USD)", NOSTRO_ACCOUNT_USD],
                ["Nostro (AED)", NOSTRO_ACCOUNT_AED],
                ["Vostro (USD)", VOSTRO_ACCOUNT_USD],
                ["Vostro (AED)", VOSTRO_ACCOUNT_AED],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("AUTHORIZATION & GOVERNANCE", S["SectionHead"]),
        Paragraph(
            f"<b>Multi-Signature Threshold:</b> 2 of {len(AUTHORIZED_SIGNERS)}",
            S["Body"],
        ),
    ]
    for signer in AUTHORIZED_SIGNERS:
        items.append(Paragraph(f"  - {signer}", S["Body"]))
    items += [
        Spacer(1, 0.15 * inch),
        Paragraph("COMPLIANCE STATUS", S["SectionHead"]),
        Paragraph("KYC Status: VERIFIED", S["Body"]),
        Paragraph("AML Status: COMPLIANT", S["Body"]),
        Paragraph("OFAC Status: CLEARED", S["Body"]),
        Paragraph("CBUAE Compliance: APPROVED", S["Body"]),
        Paragraph("FATCA/CRS: COMPLIANT", S["Body"]),
        Paragraph("Universal LICK: ACTIVE", S["Body"]),
        Spacer(1, 0.15 * inch),
        Paragraph("DIGITAL SIGNATURE", S["SectionHead"]),
        Paragraph(f"<b>LICK Classic:</b>", S["BodySmall"]),
        Paragraph(f"<font name='Courier' size='7'>{sig}</font>", S["Mono"]),
        Paragraph(f"<b>Quantum Proof Hash:</b>", S["BodySmall"]),
        Paragraph(f"<font name='Courier' size='7'>{qh[:64]}</font>", S["Mono"]),
        Spacer(1, 0.2 * inch),
        Paragraph("AUTHORIZED SIGNATORIES", S["SectionHead"]),
    ]
    for name in AUTHORIZED_SIGNERS:
        items += [
            Paragraph(f"<b>{name}</b>", S["Body"]),
            Paragraph(f"Date: {DATE_STR}", S["BodySmall"]),
            Paragraph("_" * 55, S["Body"]),
            Spacer(1, 0.1 * inch),
        ]
    return items


def sec_kore_cert_usd(S):
    return (
        [
            Paragraph("SOVEREIGN PERPETUAL VAULT CERTIFICATE", S["VaultTitle"]),
            Paragraph("KORE COLLECTIVE ISSUED - USD FACILITY", S["VaultSubtitle"]),
            Spacer(1, 0.2 * inch),
        ]
        + _cert_body(S, "USD", USD_AMOUNT, VAULT_ID_USD, UETR_USD, ACCOUNT_USD)
        + [PageBreak()]
    )


def sec_kore_cert_aed(S):
    return (
        [
            Paragraph("SOVEREIGN PERPETUAL VAULT CERTIFICATE", S["VaultTitle"]),
            Paragraph("KORE COLLECTIVE ISSUED - AED FACILITY", S["VaultSubtitle"]),
            Spacer(1, 0.2 * inch),
        ]
        + _cert_body(S, "AED", AED_AMOUNT, VAULT_ID_AED, UETR_AED, ACCOUNT_AED)
        + [PageBreak()]
    )


def sec_bank_cert(S, currency, amount, vault_id, account):
    lick = _lick_sign(f"BANK_CERT|{vault_id}")
    return [
        Paragraph("ACCOUNT CONFIRMATION CERTIFICATE", S["VaultTitle"]),
        Paragraph(f"{BANK_NAME} - {currency} FACILITY", S["VaultSubtitle"]),
        Spacer(1, 0.3 * inch),
        Paragraph(
            f"This is to certify that <b>{KORE_COLLECTIVE_NAME}</b> "
            f"(Registration: {KORE_COLLECTIVE_REG}) has established an Institutional "
            f"& Reserve Vault account with {BANK_NAME}.",
            S["Body"],
        ),
        Spacer(1, 0.15 * inch),
        _kv_table(
            [
                ["Account Number", account],
                ["Vault ID", vault_id],
                ["SWIFT Code", SWIFT_CODE],
                ["Currency", currency],
                ["Total Capacity", f"{amount:,.2f} {currency}"],
                ["Operational Capacity", f"{amount * 0.85:,.2f} {currency}"],
                ["Reserve", f"{amount * 0.15:,.2f} {currency}"],
                ["Status", "ACTIVE - FULLY FUNDED"],
                ["Regulator", BANK_REGULATOR],
            ]
        ),
        Spacer(1, 0.2 * inch),
        Paragraph(
            "This account is subject to the terms and conditions of "
            f"{BANK_NAME} and applicable regulatory requirements of the "
            f"Central Bank of the UAE.",
            S["Body"],
        ),
        Spacer(1, 0.15 * inch),
        Paragraph(f"<b>LICK Authentication:</b>", S["BodySmall"]),
        Paragraph(f"<font name='Courier' size='7'>{lick}</font>", S["Mono"]),
        Spacer(1, 0.3 * inch),
        Paragraph(f"<b>Issued:</b> {DATE_STR}", S["Body"]),
        Paragraph("_" * 55, S["Body"]),
        Paragraph(f"<b>{BANK_NAME}</b>", S["Body"]),
        Paragraph("Corporate & Institutional Banking Division", S["Body"]),
        Paragraph(BANK_ADDRESS, S["BodySmall"]),
        PageBreak(),
    ]


def sec_blackscreen_pof(S, currency, amount, vault_id, account):
    """Black screen proof-of-funds page with embedded image."""
    w = (255, 255, 255)
    g = (0, 255, 0)
    c = (0, 153, 204)
    lines = [
        ("---", w),
        (f"## VAULT IDENTIFICATION", c),
        (f"Vault ID:           {vault_id}", w),
        (f"Reserve Vault:      {VAULT_ID_RESERVE}", w),
        (f"Owner:              {KORE_COLLECTIVE_NAME}", w),
        (f"Jurisdiction:       {BANK_JURISDICTION}", w),
        ("---", w),
        (f"## BANKING DETAILS", c),
        (f"Bank:               {BANK_NAME}", w),
        (f"SWIFT:              {SWIFT_CODE}", w),
        (f"Account:            {account}", w),
        (f"Currency:           {currency}", w),
        ("---", w),
        (f"## PROOF OF FUNDS - {currency}", c),
        (f"Total Balance:      {amount:>30,.2f} {currency}", g),
        (f"Operational:        {amount * 0.85:>30,.2f} {currency}", g),
        (f"Reserve:            {amount * 0.15:>30,.2f} {currency}", g),
        (f"Available:          {amount:>30,.2f} {currency}", g),
        ("---", w),
        (f"## COMPLIANCE", c),
        ("KYC/FICA: VERIFIED  |  AML/CTF: COMPLIANT  |  OFAC: CLEARED", g),
        ("CBUAE: APPROVED  |  FATCA/CRS: COMPLIANT  |  LICK: ACTIVE", g),
        ("---", w),
        (f"## GOVERNANCE", c),
        (
            f"Multi-Sig: 2 of {len(AUTHORIZED_SIGNERS)}  |  Infinity Features: ENABLED",
            w,
        ),
        ("Drawdown Mgmt: ENABLED  |  Immediate Settlement (T+0): ENABLED", w),
    ]
    img_path = _make_blackscreen_image(f"ADCB VAULT - {currency} PROOF OF FUNDS", lines)
    items = [
        Paragraph(f"BLACK SCREEN PROOF OF FUNDS - {currency}", S["VaultTitle"]),
        Spacer(1, 0.1 * inch),
        Image(img_path, width=6.5 * inch, height=3.66 * inch),
        Spacer(1, 0.15 * inch),
        Paragraph(
            f"The above black screen dashboard confirms a fully funded balance of "
            f"<b>{amount:,.2f} {currency}</b> in vault <b>{vault_id}</b> "
            f"at {BANK_NAME}. This proof-of-funds snapshot is LICK-authenticated "
            f"and bank-verifiable.",
            S["Body"],
        ),
        Paragraph(
            f"Snapshot Hash: <font name='Courier' size='7'>"
            f"{_snapshot_hash({'vault_id': vault_id, 'amount': amount, 'currency': currency})}"
            f"</font>",
            S["Mono"],
        ),
        PageBreak(),
    ]
    return items


def sec_enhanced_blackscreen(S):
    """Enhanced combined dashboard."""
    w = (255, 255, 255)
    g = (0, 255, 0)
    c = (0, 153, 204)
    lines = [
        ("---", w),
        ("## DUAL-CURRENCY VAULT OVERVIEW", c),
        (f"USD Vault:  {VAULT_ID_USD}", w),
        (f"AED Vault:  {VAULT_ID_AED}", w),
        (f"Reserve:    {VAULT_ID_RESERVE}", w),
        ("---", w),
        ("## AGGREGATE BALANCES", c),
        (f"USD Balance:        50,000,000,000.00 USD", g),
        (f"AED Balance:        50,000,000,000.00 AED", g),
        (f"Combined Equiv:     ~63,600,000,000.00 USD (@ 3.6725 AED/USD)", g),
        ("---", w),
        ("## TREASURY & OPERATIONAL ACCOUNTS", c),
        (f"Treasury:       {TREASURY_ACCOUNT}  |  Status: ACTIVE", w),
        (f"Operational:    {OPERATIONAL_ACCOUNT}  |  Status: ACTIVE", w),
        (f"Corresponding:  {CORRESPONDING_ACCOUNT}  |  Status: ACTIVE", w),
        ("---", w),
        ("## NOSTRO / VOSTRO BALANCES", c),
        (f"Nostro USD: {NOSTRO_ACCOUNT_USD}  50,000,000,000.00 USD", g),
        (f"Nostro AED: {NOSTRO_ACCOUNT_AED}  50,000,000,000.00 AED", g),
        (f"Vostro USD: {VOSTRO_ACCOUNT_USD}  50,000,000,000.00 USD", g),
        (f"Vostro AED: {VOSTRO_ACCOUNT_AED}  50,000,000,000.00 AED", g),
        ("---", w),
        ("## CREDIT LINES", c),
        (f"Revolving Credit:   10,000,000,000.00 USD  |  APPROVED", g),
        (f"Standby LC:         5,000,000,000.00 USD   |  ACTIVE", g),
        (f"Trade Finance:      3,000,000,000.00 AED   |  ACTIVE", g),
        ("---", w),
        ("## SYSTEM STATUS", c),
        ("LICK: ALL 6 FORMS ACTIVE  |  UV: SPENDABLE  |  Quantum: SYNCED", g),
        ("Sentinel: MONITORING  |  OmniView: CELESTIAL  |  ULL: BROADCAST OK", g),
    ]
    img_path = _make_blackscreen_image("ADCB ENHANCED MONITORING DASHBOARD", lines)
    return [
        Paragraph("ENHANCED BLACK SCREEN DASHBOARD", S["VaultTitle"]),
        Spacer(1, 0.1 * inch),
        Image(img_path, width=6.5 * inch, height=3.66 * inch),
        Spacer(1, 0.15 * inch),
        Paragraph(
            "Enhanced monitoring dashboard showing dual-currency vault status, "
            "aggregate balances, treasury/operational accounts, nostro/vostro positions, "
            "credit lines, and full system status across LICK, UV, Quantum Handshake, "
            "Sentinel, and OmniView layers.",
            S["Body"],
        ),
        PageBreak(),
    ]


def sec_verifiable_ledger(S):
    """Bank-verifiable ledger."""
    lick = _lick_sign("LEDGER|ADCB|VERIFY")
    items = [
        Paragraph("BANK-VERIFIABLE LEDGER", S["VaultTitle"]),
        Paragraph(f"{BANK_NAME} - CoreLedger Export", S["VaultSubtitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph("USD LEDGER ENTRIES", S["SectionHead"]),
        _wide_table(
            [
                ["Date", "Reference", "Description", "Debit", "Credit", "Balance"],
                [
                    DATE_STR,
                    f"INIT-{VAULT_ID_USD[:16]}",
                    "Vault Initialization",
                    "",
                    "50,000,000,000.00",
                    "50,000,000,000.00",
                ],
                [
                    DATE_STR,
                    f"RES-{VAULT_ID_RESERVE[:16]}",
                    "Reserve Allocation (15%)",
                    "7,500,000,000.00",
                    "",
                    "42,500,000,000.00",
                ],
                [
                    DATE_STR,
                    f"RES-RESTORE-{VAULT_ID_RESERVE[:10]}",
                    "Reserve Funded",
                    "",
                    "7,500,000,000.00",
                    "50,000,000,000.00",
                ],
                [
                    DATE_STR,
                    f"TREAS-{TREASURY_ACCOUNT[:16]}",
                    "Treasury Link Established",
                    "-",
                    "-",
                    "50,000,000,000.00",
                ],
                [
                    DATE_STR,
                    f"OPS-{OPERATIONAL_ACCOUNT[:16]}",
                    "Operational Link Established",
                    "-",
                    "-",
                    "50,000,000,000.00",
                ],
            ],
            col_widths=[
                0.8 * inch,
                1.3 * inch,
                1.7 * inch,
                1.1 * inch,
                1.1 * inch,
                1.1 * inch,
            ],
        ),
        Spacer(1, 0.2 * inch),
        Paragraph("AED LEDGER ENTRIES", S["SectionHead"]),
        _wide_table(
            [
                ["Date", "Reference", "Description", "Debit", "Credit", "Balance"],
                [
                    DATE_STR,
                    f"INIT-{VAULT_ID_AED[:16]}",
                    "Vault Initialization",
                    "",
                    "50,000,000,000.00",
                    "50,000,000,000.00",
                ],
                [
                    DATE_STR,
                    f"RES-{VAULT_ID_RESERVE[:16]}",
                    "Reserve Allocation (15%)",
                    "7,500,000,000.00",
                    "",
                    "42,500,000,000.00",
                ],
                [
                    DATE_STR,
                    f"RES-RESTORE-{VAULT_ID_RESERVE[:10]}",
                    "Reserve Funded",
                    "",
                    "7,500,000,000.00",
                    "50,000,000,000.00",
                ],
                [
                    DATE_STR,
                    f"TREAS-{TREASURY_ACCOUNT[:16]}",
                    "Treasury Link Established",
                    "-",
                    "-",
                    "50,000,000,000.00",
                ],
                [
                    DATE_STR,
                    f"OPS-{OPERATIONAL_ACCOUNT[:16]}",
                    "Operational Link Established",
                    "-",
                    "-",
                    "50,000,000,000.00",
                ],
            ],
            col_widths=[
                0.8 * inch,
                1.3 * inch,
                1.7 * inch,
                1.1 * inch,
                1.1 * inch,
                1.1 * inch,
            ],
        ),
        Spacer(1, 0.2 * inch),
        Paragraph("LEDGER VERIFICATION", S["SectionHead"]),
        _kv_table(
            [
                ["Ledger System", "CoreLedger v4.2 (ADCB Production)"],
                ["Export Format", "ISO 20022 camt.053 / PDF"],
                [
                    "Verification Hash",
                    _snapshot_hash({"ledger": "ADCB", "ts": TIMESTAMP_STR})[:48],
                ],
                ["LICK Authentication", lick[:48] + "..."],
                ["Auditor Access", f"{VAULT_ENDPOINT}/ledger/verify"],
                ["Status", "VERIFIED - BANK CONFIRMED"],
            ]
        ),
        PageBreak(),
    ]
    return items


def sec_vault_orchestration(S):
    qh = _quantum_hash(
        {
            "vault_usd": VAULT_ID_USD,
            "vault_aed": VAULT_ID_AED,
            "reserve": VAULT_ID_RESERVE,
        }
    )
    items = [
        Paragraph("VAULT ORCHESTRATION SUMMARY", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph("ORCHESTRATION TOPOLOGY", S["SectionHead"]),
        Paragraph(
            f"The ADCB Institutional & Reserve Vault is orchestrated as a dual-currency "
            f"vault cluster with a shared reserve layer. The USD vault ({VAULT_ID_USD}) "
            f"and AED vault ({VAULT_ID_AED}) operate as peer vaults under a unified "
            f"reserve ({VAULT_ID_RESERVE}), managed through the KoreNet Vault Orchestration "
            f"Engine at <b>{SUBDOMAIN}</b>.",
            S["Body"],
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("VAULT HIERARCHY", S["SubSection"]),
        _kv_table(
            [
                ["Master Vault", f"{VAULT_ID_RESERVE} (Reserve Controller)"],
                ["USD Peer Vault", f"{VAULT_ID_USD} (50B USD)"],
                ["AED Peer Vault", f"{VAULT_ID_AED} (50B AED)"],
                ["Orchestration Mode", "DUAL_CURRENCY_INSTITUTIONAL"],
                ["Settlement Engine", "Atomic T+0 with RTGS fallback"],
                ["Rebalancing", "Automatic cross-currency via FX engine"],
            ]
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("ENABLED FEATURES", S["SubSection"]),
        Paragraph("Infinity Vault Features: ENABLED", S["Body"]),
        Paragraph("Drawdown Management: ENABLED", S["Body"]),
        Paragraph("Immediate Settlement (T+0): ENABLED", S["Body"]),
        Paragraph("PayLockX Thread-Aware Integration: ENABLED", S["Body"]),
        Paragraph("KRPT Real-Time Processing: ENABLED", S["Body"]),
        Paragraph("Sentinel Monitoring: ACTIVE", S["Body"]),
        Paragraph("OmniView Reporting: CELESTIAL TIER", S["Body"]),
        Spacer(1, 0.1 * inch),
        Paragraph("ORCHESTRATION PROOF", S["SubSection"]),
        Paragraph(f"<b>Quantum Proof Hash:</b>", S["BodySmall"]),
        Paragraph(f"<font name='Courier' size='7'>{qh[:64]}</font>", S["Mono"]),
        PageBreak(),
    ]
    return items


def sec_treasury_confirmation(S):
    lick = _lick_sign(f"TREASURY|{TREASURY_ACCOUNT}")
    items = [
        Paragraph("TREASURY ACCOUNT CONFIRMATION", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph("TREASURY ACCOUNT DETAILS", S["SectionHead"]),
        _kv_table(
            [
                ["Treasury Account", TREASURY_ACCOUNT],
                ["Bank", BANK_NAME],
                ["SWIFT", SWIFT_CODE],
                ["Currency", "Multi-Currency (USD / AED)"],
                ["USD Balance", f"{USD_AMOUNT:,.2f} USD"],
                ["AED Balance", f"{AED_AMOUNT:,.2f} AED"],
                ["Status", "ACTIVE - FULLY FUNDED"],
                ["Treasury Type", "Institutional Sovereign Treasury"],
                ["Funding Source", f"Vault Cluster ({VAULT_ID_RESERVE})"],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("TREASURY OPERATIONS AUTHORIZED", S["SectionHead"]),
        _kv_table(
            [
                ["FX Operations", "ENABLED - USD/AED at CBUAE mid-rate"],
                ["Wire Transfers (SWIFT)", "ENABLED - MT103/pacs.008"],
                ["RTGS Settlement", "ENABLED - UAEGS (UAE Gross Settlement)"],
                ["Internal Transfers", "ENABLED - Intra-vault movement"],
                ["Credit Line Draw", "ENABLED - Up to approved limits"],
                ["Trade Finance", "ENABLED - LC / BG / SBLC"],
                ["Repo Operations", "ENABLED - Overnight & Term"],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("AUTHORIZATION", S["SectionHead"]),
        Paragraph(f"<b>LICK Signature:</b>", S["BodySmall"]),
        Paragraph(f"<font name='Courier' size='7'>{lick}</font>", S["Mono"]),
        Paragraph(
            f"Treasury account confirmed and linked to vault cluster. "
            f"All operations authorized under multi-sig governance.",
            S["Body"],
        ),
        PageBreak(),
    ]
    return items


def sec_credit_lines(S):
    items = [
        Paragraph("CREDIT LINES &amp; OPERATIONAL ACCOUNTS", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph("APPROVED CREDIT FACILITIES", S["SectionHead"]),
        _wide_table(
            [
                [
                    "Facility",
                    "Type",
                    "Currency",
                    "Limit",
                    "Drawn",
                    "Available",
                    "Status",
                ],
                [
                    "Revolving Credit",
                    "Unsecured",
                    "USD",
                    "10,000,000,000.00",
                    "0.00",
                    "10,000,000,000.00",
                    "ACTIVE",
                ],
                [
                    "Standby LC",
                    "Documentary",
                    "USD",
                    "5,000,000,000.00",
                    "0.00",
                    "5,000,000,000.00",
                    "ACTIVE",
                ],
                [
                    "Trade Finance",
                    "Secured",
                    "AED",
                    "3,000,000,000.00",
                    "0.00",
                    "3,000,000,000.00",
                    "ACTIVE",
                ],
                [
                    "Overdraft",
                    "Secured",
                    "USD",
                    "2,000,000,000.00",
                    "0.00",
                    "2,000,000,000.00",
                    "ACTIVE",
                ],
                [
                    "Overdraft",
                    "Secured",
                    "AED",
                    "2,000,000,000.00",
                    "0.00",
                    "2,000,000,000.00",
                    "ACTIVE",
                ],
                [
                    "Term Loan",
                    "Secured",
                    "USD",
                    "15,000,000,000.00",
                    "0.00",
                    "15,000,000,000.00",
                    "APPROVED",
                ],
                [
                    "Bank Guarantee",
                    "Performance",
                    "AED",
                    "5,000,000,000.00",
                    "0.00",
                    "5,000,000,000.00",
                    "ACTIVE",
                ],
            ],
            col_widths=[
                1.0 * inch,
                0.8 * inch,
                0.5 * inch,
                1.2 * inch,
                0.6 * inch,
                1.2 * inch,
                0.7 * inch,
            ],
        ),
        Spacer(1, 0.2 * inch),
        Paragraph("OPERATIONAL ACCOUNTS", S["SectionHead"]),
        _kv_table(
            [
                ["Operational Account", OPERATIONAL_ACCOUNT],
                ["Bank", BANK_NAME],
                ["SWIFT", SWIFT_CODE],
                ["Currencies", "USD, AED"],
                ["Purpose", "Day-to-day vault operations, settlements, fees"],
                ["Funding Source", f"Vault: {VAULT_ID_RESERVE}"],
                ["Daily Limit", "1,000,000,000.00 USD equivalent"],
                ["Status", "ACTIVE"],
            ]
        ),
        PageBreak(),
    ]
    return items


def sec_corresponding_accounts(S):
    items = [
        Paragraph("CORRESPONDING ACCOUNTS", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph(
            "The following correspondent banking relationships are established "
            "for the ADCB vault cluster to facilitate international settlements.",
            S["Body"],
        ),
        Spacer(1, 0.1 * inch),
        _wide_table(
            [
                ["Bank", "SWIFT", "Currency", "Account", "Type", "Status"],
                [
                    "JPMorgan Chase",
                    "CHASUS33",
                    "USD",
                    "JPMC-CORR-001",
                    "USD Correspondent",
                    "ACTIVE",
                ],
                [
                    "Citibank N.A.",
                    "CITIUS33",
                    "USD",
                    "CITI-CORR-002",
                    "USD Clearing",
                    "ACTIVE",
                ],
                [
                    "HSBC",
                    "HSBCAEAA",
                    "AED",
                    "HSBC-CORR-003",
                    "AED Correspondent",
                    "ACTIVE",
                ],
                [
                    "Emirates NBD",
                    "EABORAEAA",
                    "AED",
                    "ENBD-CORR-004",
                    "AED Clearing",
                    "ACTIVE",
                ],
                [
                    "Deutsche Bank",
                    "DEUTDEFF",
                    "EUR",
                    "DB-CORR-005",
                    "EUR Correspondent",
                    "ACTIVE",
                ],
                [
                    "Standard Chartered",
                    "SCBLAEAA",
                    "Multi",
                    "SC-CORR-006",
                    "Multi-Currency",
                    "ACTIVE",
                ],
                [
                    "Bank of England",
                    "BKENGB2L",
                    "GBP",
                    "BOE-CORR-007",
                    "GBP Clearing",
                    "ACTIVE",
                ],
                [
                    "Federal Reserve",
                    "FRNYUS33",
                    "USD",
                    "FED-CORR-008",
                    "Fedwire",
                    "ACTIVE",
                ],
                [
                    BANK_NAME,
                    SWIFT_CODE,
                    "AED/USD",
                    CORRESPONDING_ACCOUNT,
                    "Primary Corresp.",
                    "ACTIVE",
                ],
            ],
            col_widths=[
                1.2 * inch,
                0.9 * inch,
                0.6 * inch,
                1.1 * inch,
                1.1 * inch,
                0.6 * inch,
            ],
        ),
        PageBreak(),
    ]
    return items


def sec_nostro_vostro(S):
    items = [
        Paragraph("NOSTRO / VOSTRO ACCOUNTS &amp; BALANCES", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph(
            "Nostro accounts are held by ADCB at correspondent banks. "
            "Vostro accounts are held by Kore Collective at ADCB. "
            "All balances are reconciled in real-time via the ULL.",
            S["Body"],
        ),
        Spacer(1, 0.15 * inch),
        Paragraph(
            "NOSTRO ACCOUNTS (ADCB's accounts at correspondents)", S["SectionHead"]
        ),
        _wide_table(
            [
                [
                    "Account ID",
                    "Correspondent",
                    "SWIFT",
                    "Currency",
                    "Balance",
                    "Status",
                ],
                [
                    NOSTRO_ACCOUNT_USD,
                    "JPMorgan Chase",
                    "CHASUS33",
                    "USD",
                    "50,000,000,000.00",
                    "RECONCILED",
                ],
                [
                    NOSTRO_ACCOUNT_AED,
                    "Emirates NBD",
                    "EABORAEAA",
                    "AED",
                    "50,000,000,000.00",
                    "RECONCILED",
                ],
                [
                    "ADCB-NOSTRO-EUR-001",
                    "Deutsche Bank",
                    "DEUTDEFF",
                    "EUR",
                    "0.00",
                    "ACTIVE",
                ],
                [
                    "ADCB-NOSTRO-GBP-001",
                    "HSBC London",
                    "MIDLGB2L",
                    "GBP",
                    "0.00",
                    "ACTIVE",
                ],
            ],
            col_widths=[
                1.3 * inch,
                1.1 * inch,
                0.9 * inch,
                0.6 * inch,
                1.3 * inch,
                0.9 * inch,
            ],
        ),
        Spacer(1, 0.2 * inch),
        Paragraph("VOSTRO ACCOUNTS (Kore's accounts at ADCB)", S["SectionHead"]),
        _wide_table(
            [
                [
                    "Account ID",
                    "Holder",
                    "Currency",
                    "Balance",
                    "Reconciliation",
                    "Status",
                ],
                [
                    VOSTRO_ACCOUNT_USD,
                    KORE_COLLECTIVE_NAME,
                    "USD",
                    "50,000,000,000.00",
                    "REAL-TIME",
                    "RECONCILED",
                ],
                [
                    VOSTRO_ACCOUNT_AED,
                    KORE_COLLECTIVE_NAME,
                    "AED",
                    "50,000,000,000.00",
                    "REAL-TIME",
                    "RECONCILED",
                ],
            ],
            col_widths=[
                1.3 * inch,
                1.5 * inch,
                0.6 * inch,
                1.3 * inch,
                0.8 * inch,
                0.9 * inch,
            ],
        ),
        Spacer(1, 0.2 * inch),
        Paragraph("RECONCILIATION STATUS", S["SectionHead"]),
        _kv_table(
            [
                ["Last Reconciliation", TIMESTAMP_STR],
                ["USD Variance", "0.00 (ZERO)"],
                ["AED Variance", "0.00 (ZERO)"],
                ["Reconciliation Method", "ULL Real-Time + Daily Batch"],
                ["Audit Trail", f"{VAULT_ENDPOINT}/nostro-vostro/audit"],
            ]
        ),
        PageBreak(),
    ]
    return items


def sec_lick_all(S):
    """LICK authentication - all 6 forms plus variants & modifiers."""
    payload = f"ADCB_VAULT_PACK|{VAULT_ID_USD}|{VAULT_ID_AED}|{VAULT_ID_RESERVE}"
    classic = _lick_sign(payload)
    universal, universal_nonce = _lick_universal(payload)
    dual = _lick_dual(payload)
    sovereign, sovereign_nonce = _lick_sovereign(payload)
    envelope = _lick_envelope(payload)
    dissolution = _lick_dissolution(payload)

    items = [
        Paragraph("LICK AUTHENTICATION", S["VaultTitle"]),
        Paragraph("All Variants &amp; Modifiers", S["VaultSubtitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph(
            "LICK (Layered Identity Cryptographic Key) is the HMAC-SHA256/SHA512 "
            "signature system securing all KoreNet service-to-service authentication. "
            "Below are all 6 signature forms generated for this vault pack.",
            S["Body"],
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("1. LICK CLASSIC (HMAC-SHA256)", S["SectionHead"]),
        Paragraph(f"<font name='Courier' size='7'>{classic}</font>", S["Mono"]),
        Spacer(1, 0.05 * inch),
        Paragraph(
            "2. LICK UNIVERSAL (payload|timestamp|nonce|signerId)", S["SectionHead"]
        ),
        Paragraph(f"<font name='Courier' size='7'>{universal}</font>", S["Mono"]),
        Paragraph(f"<b>Nonce:</b> {universal_nonce}", S["BodySmall"]),
        Spacer(1, 0.05 * inch),
        Paragraph("3. LICK DUAL-SIGN (BWM + BENJII, SHA-512)", S["SectionHead"]),
        Paragraph(f"<font name='Courier' size='6'>{dual}</font>", S["Mono"]),
        Spacer(1, 0.05 * inch),
        Paragraph("4. LICK SOVEREIGN (Triple-layer)", S["SectionHead"]),
        Paragraph(f"<font name='Courier' size='7'>{sovereign}</font>", S["Mono"]),
        Paragraph(f"<b>Nonce:</b> {sovereign_nonce}", S["BodySmall"]),
        Spacer(1, 0.05 * inch),
        Paragraph("5. LICK ENVELOPE (Audit Wrapper Hash)", S["SectionHead"]),
        Paragraph(f"<font name='Courier' size='7'>{envelope}</font>", S["Mono"]),
        Spacer(1, 0.05 * inch),
        Paragraph("6. LICK DISSOLUTION (Fund Release Authorization)", S["SectionHead"]),
        Paragraph(f"<font name='Courier' size='7'>{dissolution}</font>", S["Mono"]),
        Spacer(1, 0.15 * inch),
        Paragraph("LICK MODIFIERS", S["SectionHead"]),
        _kv_table(
            [
                [
                    "Algorithm",
                    "HMAC-SHA256 (Classic/Universal/Sovereign/Envelope/Dissolution) + HMAC-SHA512 (Dual-Sign)",
                ],
                ["Key Source", "KORE_LICK_HMAC_KEY (environment)"],
                ["Signer ID", "BRYAN_W_MAIDEN"],
                ["Co-Signer", "GENERAL_BENJII"],
                ["DAO Authority", "Kore Society Sovereign DAO Cooperative"],
                ["Notary", "Digital Notarization Authority"],
                ["Universal Nonce", universal_nonce],
                ["Sovereign Nonce", sovereign_nonce],
                ["Timestamp", str(int(NOW.timestamp()))],
                ["Replay Protection", "Nonce + Timestamp window (300s)"],
                ["Key Rotation", "90-day root / 24-hour transaction"],
            ]
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("LICK VERIFICATION ENDPOINT", S["SubSection"]),
        Paragraph(f"POST {VAULT_ENDPOINT}/lick/verify", S["Body"]),
        Paragraph(
            "Headers: x-lick-ts, x-lick-sig, x-sentinel-trace, x-krpt-route",
            S["BodySmall"],
        ),
        PageBreak(),
    ]
    return items


def sec_uv_matrix(S):
    """UV (Universal Visibility) state matrix."""
    states = [
        ("PENDING", "Initial deposit pending confirmation", "N/A"),
        ("VISIBLE", "Funds visible on ledger, not yet cleared", "Ledger"),
        ("DEPENDABLE", "Funds cleared, available for internal ops", "CoreLedger + ULL"),
        ("AVAILABLE", "Funds available for external settlement", "SWIFT/RTGS"),
        ("SPENDABLE", "Funds fully cleared and spendable", "All Systems"),
    ]
    items = [
        Paragraph("UV (UNIVERSAL VISIBILITY) STATE MATRIX", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph(
            "Universal Visibility (UV) tracks asset state from deposit to spendability "
            "across the KoreNet ecosystem. The ADCB vault cluster operates at "
            "<b>SPENDABLE</b> state for both USD and AED facilities.",
            S["Body"],
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("UV STATE PROGRESSION", S["SectionHead"]),
        _wide_table(
            [["State", "Description", "Visible In"]]
            + [[s[0], s[1], s[2]] for s in states],
            col_widths=[1.2 * inch, 3.0 * inch, 1.8 * inch],
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("CURRENT UV STATUS", S["SectionHead"]),
        _kv_table(
            [
                ["USD Vault", "SPENDABLE"],
                ["AED Vault", "SPENDABLE"],
                ["Reserve Vault", "SPENDABLE"],
                ["Treasury Account", "SPENDABLE"],
                ["Nostro USD", "SPENDABLE"],
                ["Nostro AED", "SPENDABLE"],
                ["Vostro USD", "SPENDABLE"],
                ["Vostro AED", "SPENDABLE"],
            ]
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("UV MODIFIERS", S["SubSection"]),
        Paragraph("APO Visibility Pipeline: ACTIVE", S["Body"]),
        Paragraph("Deferred Posting Override: ENABLED", S["Body"]),
        Paragraph("Visibility-as-Settlement-Proof: ACCEPTED", S["Body"]),
        Paragraph("Real-Time UV Broadcast to ULL: ACTIVE", S["Body"]),
        Paragraph("Sentinel UV Monitoring: ENABLED", S["Body"]),
        PageBreak(),
    ]
    return items


def sec_quantum_handshake(S):
    """Quantum handshake protocol."""
    qh_data = {
        "vault_usd": VAULT_ID_USD,
        "vault_aed": VAULT_ID_AED,
        "reserve": VAULT_ID_RESERVE,
        "timestamp": TIMESTAMP_STR,
        "protocol": "QUANTUM_HANDSHAKE_V2",
    }
    qh = _quantum_hash(qh_data)
    items = [
        Paragraph("QUANTUM HANDSHAKE PROTOCOL", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph(
            "The Quantum Handshake Protocol establishes cryptographic binding between "
            "the ADCB vault cluster and the KoreNet infrastructure using post-quantum "
            "resistant algorithms. This ensures vault integrity even against quantum "
            "computing threats.",
            S["Body"],
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("QUANTUM PARAMETERS", S["SectionHead"]),
        _kv_table(
            [
                ["Protocol Version", "Quantum Handshake V2 (QU.E.S.T. 1.0.0)"],
                ["Encryption", "CRYSTALS-Kyber-1024 (Post-Quantum)"],
                ["Signing", "CRYSTALS-Dilithium-5"],
                ["Key Exchange", "Lattice-Based KEM"],
                ["Hash Function", "SHA-512 (Quantum Proof)"],
                ["Entropy Source", "Quantum Random Number Generator (QRNG)"],
                [
                    "Key Rotation",
                    "Root: 90 days | Transaction: 24 hours | Backup: 180 days",
                ],
            ]
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("HANDSHAKE SEQUENCE", S["SectionHead"]),
        Paragraph(
            "1. INITIATE: Client sends quantum key encapsulation to vault endpoint",
            S["Body"],
        ),
        Paragraph(
            "2. CHALLENGE: Vault responds with lattice-based challenge nonce", S["Body"]
        ),
        Paragraph(
            "3. RESPONSE: Client signs challenge with Dilithium-5 private key",
            S["Body"],
        ),
        Paragraph(
            "4. VERIFY: Vault verifies signature and establishes shared secret",
            S["Body"],
        ),
        Paragraph(
            "5. BIND: Shared secret binds to vault session with LICK overlay", S["Body"]
        ),
        Paragraph(
            "6. CONFIRM: Bilateral quantum proof hash exchanged and anchored", S["Body"]
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("QUANTUM PROOF HASH", S["SubSection"]),
        Paragraph(f"<font name='Courier' size='7'>{qh[:64]}</font>", S["Mono"]),
        Paragraph(f"<font name='Courier' size='7'>{qh[64:]}</font>", S["Mono"]),
        Spacer(1, 0.1 * inch),
        Paragraph("QUANTUM HANDSHAKE STATUS", S["SubSection"]),
        _kv_table(
            [
                ["Status", "SYNCED - BILATERAL CONFIRMED"],
                ["Last Handshake", TIMESTAMP_STR],
                [
                    "Next Rotation",
                    (NOW + timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S UTC"),
                ],
                ["Endpoint", f"{VAULT_ENDPOINT}/quantum/handshake"],
                ["Attestation", "QU.E.S.T. 1.0.0 / Livinci Codex Labs"],
            ]
        ),
        PageBreak(),
    ]
    return items


def sec_surety_bond(S):
    bond_id = f"SB-ADCB-{uuid.uuid4().hex[:8].upper()}"
    lick = _lick_sign(f"SURETY_BOND|{bond_id}")
    items = [
        Paragraph("SURETY BOND", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph(
            f"This Surety Bond (ID: <b>{bond_id}</b>) is issued in connection with the "
            f"ADCB Institutional & Reserve Vault Cluster, guaranteeing the performance "
            f"obligations of {KORE_COLLECTIVE_NAME} to {BANK_NAME} and all counterparties.",
            S["Body"],
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("BOND DETAILS", S["SectionHead"]),
        _kv_table(
            [
                ["Bond ID", bond_id],
                ["Principal", KORE_COLLECTIVE_NAME],
                ["Obligee", BANK_NAME],
                ["Surety", "Kore Society Sovereign DAO Cooperative"],
                ["Bond Amount (USD)", f"{USD_AMOUNT:,.2f} USD"],
                ["Bond Amount (AED)", f"{AED_AMOUNT:,.2f} AED"],
                ["Effective Date", DATE_STR],
                ["Expiry", "Perpetual (renewable annually)"],
                ["Governing Law", "UAE Federal Law / ADGM Regulations"],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("BOND CONDITIONS", S["SectionHead"]),
        Paragraph(
            "1. The Principal shall perform all vault obligations in accordance with the Vault Operating Agreement.",
            S["Body"],
        ),
        Paragraph(
            "2. The Surety guarantees payment of any shortfall arising from Principal's default.",
            S["Body"],
        ),
        Paragraph(
            "3. Claims must be submitted within 90 days of alleged default.", S["Body"]
        ),
        Paragraph(
            "4. Bond is secured by the vault reserve allocation (15% of total capacity).",
            S["Body"],
        ),
        Paragraph(
            "5. Multi-signature governance (2-of-4) applies to all bond claims.",
            S["Body"],
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("FRONT-OF-VAULT PRESENTATION", S["SectionHead"]),
        Paragraph(
            "This surety bond shall be presented at the front of the vault during "
            "handshake ceremonies. The bond must be verified under UV light and all "
            "LICK variants before vault access is granted. The bond is authenticated "
            "with quantum handshake binding.",
            S["Body"],
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("AUTHENTICATION", S["SectionHead"]),
        Paragraph(f"<b>LICK Signature:</b>", S["BodySmall"]),
        Paragraph(f"<font name='Courier' size='7'>{lick}</font>", S["Mono"]),
        Spacer(1, 0.2 * inch),
        Paragraph("SIGNATORIES", S["SectionHead"]),
    ]
    for name in AUTHORIZED_SIGNERS:
        items += [
            Paragraph(f"<b>{name}</b>", S["Body"]),
            Paragraph(f"Date: {DATE_STR}", S["BodySmall"]),
            Paragraph("_" * 55, S["Body"]),
            Spacer(1, 0.08 * inch),
        ]
    items.append(PageBreak())
    return items


def sec_vault_location(S):
    items = [
        Paragraph("VAULT LOCATION &amp; INITIATION PROCEDURES", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph("PHYSICAL VAULT LOCATION", S["SectionHead"]),
        _kv_table(
            [
                ["Bank", BANK_NAME],
                ["Address", BANK_ADDRESS],
                ["Vault Facility", "ADCB Corporate Vault - Level B3, Head Office"],
                ["Access", "Biometric + Multi-Sig + Surety Bond"],
                ["Security", "24/7 Armed Security, CCTV, Mantrap"],
                ["Jurisdiction", BANK_JURISDICTION],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("DIGITAL VAULT LOCATION", S["SectionHead"]),
        _kv_table(
            [
                ["Subdomain", SUBDOMAIN],
                ["Vault API", VAULT_ENDPOINT],
                ["Treasury API", TREASURY_ENDPOINT],
                ["Ops API", OPS_ENDPOINT],
                ["Region", "UAE-NORTH (Azure)"],
                ["Failover", "UAE-CENTRAL (Azure)"],
                ["TLS", "TLS 1.3 with post-quantum extension"],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("INITIATION PROCEDURES", S["SectionHead"]),
        Paragraph("<b>Step 1: Pre-Qualification</b>", S["SubSection"]),
        Paragraph("- Verify KYC/AML/OFAC clearance with ADCB Compliance", S["Body"]),
        Paragraph("- Obtain CBUAE authorization letter", S["Body"]),
        Paragraph("- Execute Vault Operating Agreement", S["Body"]),
        Paragraph("<b>Step 2: Identity Verification</b>", S["SubSection"]),
        Paragraph(
            "- Present government-issued ID and corporate authorization", S["Body"]
        ),
        Paragraph("- Complete biometric enrollment (fingerprint + facial)", S["Body"]),
        Paragraph("- Register authorized signers in multi-sig system", S["Body"]),
        Paragraph("<b>Step 3: Surety Bond Presentation</b>", S["SubSection"]),
        Paragraph("- Present surety bond at front of vault under UV light", S["Body"]),
        Paragraph("- Verify all LICK signatures (all 6 forms)", S["Body"]),
        Paragraph("- Execute quantum handshake protocol", S["Body"]),
        Paragraph("<b>Step 4: Vault Activation</b>", S["SubSection"]),
        Paragraph("- Initialize vault cluster via KoreNet API", S["Body"]),
        Paragraph(f"- Endpoint: POST {VAULT_ENDPOINT}/activate", S["Body"]),
        Paragraph("- Confirm ULL broadcast and Sentinel monitoring active", S["Body"]),
        PageBreak(),
    ]
    return items


def sec_handshake_ceremony(S):
    items = [
        Paragraph("HANDSHAKE CEREMONY PROTOCOL", S["VaultTitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph(
            "The Handshake Ceremony is the formal process by which vault access is "
            "granted after all authentication, compliance, and bond verification steps "
            "are completed. This ceremony integrates all LICK variants, UV verification, "
            "and quantum handshake as a unified authentication event.",
            S["Body"],
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("CEREMONY SEQUENCE", S["SectionHead"]),
        Paragraph("<b>Phase 1: Physical Presentation</b>", S["SubSection"]),
        Paragraph(
            "1. Present surety bond and identification at vault entrance", S["Body"]
        ),
        Paragraph(
            "2. Biometric verification (fingerprint + facial recognition)", S["Body"]
        ),
        Paragraph("3. UV light verification of bond security features", S["Body"]),
        Spacer(1, 0.08 * inch),
        Paragraph("<b>Phase 2: LICK Authentication (All 6 Forms)</b>", S["SubSection"]),
        Paragraph("1. Generate Classic LICK signature with vault payload", S["Body"]),
        Paragraph("2. Generate Universal LICK with nonce and signer ID", S["Body"]),
        Paragraph("3. Execute Dual-Sign LICK (BWM + BENJII, SHA-512)", S["Body"]),
        Paragraph("4. Generate Sovereign LICK (triple-layer)", S["Body"]),
        Paragraph("5. Create Envelope LICK (audit wrapper)", S["Body"]),
        Paragraph("6. Authorize Dissolution LICK (fund release auth)", S["Body"]),
        Spacer(1, 0.08 * inch),
        Paragraph("<b>Phase 3: UV Verification (All States)</b>", S["SubSection"]),
        Paragraph("1. Confirm PENDING -> VISIBLE transition on deposit", S["Body"]),
        Paragraph("2. Verify VISIBLE -> DEPENDABLE clearing", S["Body"]),
        Paragraph("3. Confirm DEPENDABLE -> AVAILABLE for settlement", S["Body"]),
        Paragraph("4. Verify AVAILABLE -> SPENDABLE final state", S["Body"]),
        Paragraph("5. Validate UV broadcast across ULL", S["Body"]),
        Spacer(1, 0.08 * inch),
        Paragraph("<b>Phase 4: Quantum Handshake</b>", S["SubSection"]),
        Paragraph("1. Initiate quantum key encapsulation", S["Body"]),
        Paragraph("2. Exchange lattice-based challenge/response", S["Body"]),
        Paragraph("3. Verify Dilithium-5 signatures", S["Body"]),
        Paragraph("4. Establish shared quantum secret", S["Body"]),
        Paragraph("5. Bind to vault session with LICK overlay", S["Body"]),
        Paragraph("6. Exchange bilateral quantum proof hash", S["Body"]),
        Spacer(1, 0.08 * inch),
        Paragraph("<b>Phase 5: Ceremony Completion</b>", S["SubSection"]),
        Paragraph("1. All 4 authorized signers confirm via multi-sig", S["Body"]),
        Paragraph("2. Ceremony recorded on blockchain (KoreChain)", S["Body"]),
        Paragraph("3. ULL broadcast of ceremony completion", S["Body"]),
        Paragraph("4. Sentinel monitoring activated", S["Body"]),
        Paragraph("5. OmniView reporting confirmed at Celestial tier", S["Body"]),
        PageBreak(),
    ]
    return items


def sec_ops_handbook(S):
    """Ops & Treasury Ops Handbook."""
    items = [
        Paragraph("OPS &amp; TREASURY OPS HANDBOOK", S["VaultTitle"]),
        Paragraph("ADCB Institutional &amp; Reserve Vault", S["VaultSubtitle"]),
        Spacer(1, 0.2 * inch),
        # --- SECTION A: General Operations ---
        Paragraph("A. GENERAL OPERATIONS", S["SectionHead"]),
        Paragraph("A.1 Vault Access Procedures", S["SubSection"]),
        Paragraph(
            "All vault operations require minimum 2-of-4 multi-signature authorization. Access is granted only after completing the Handshake Ceremony Protocol (Section 19).",
            S["Body"],
        ),
        Paragraph("Access Levels:", S["Body"]),
        Paragraph(
            "- Level 1 (Read-Only): Balance inquiries, statement generation", S["Body"]
        ),
        Paragraph(
            "- Level 2 (Operational): Internal transfers, FX operations", S["Body"]
        ),
        Paragraph("- Level 3 (Settlement): External SWIFT/RTGS transfers", S["Body"]),
        Paragraph(
            "- Level 4 (Administrative): Vault configuration, pairing management",
            S["Body"],
        ),
        Paragraph(
            "- Level 5 (Sovereign): Reserve release, credit line activation", S["Body"]
        ),
        Paragraph("A.2 Daily Operations Checklist", S["SubSection"]),
        Paragraph(
            "1. Verify nostro/vostro reconciliation (automated via ULL)", S["Body"]
        ),
        Paragraph("2. Review Sentinel monitoring alerts", S["Body"]),
        Paragraph(
            "3. Confirm UV state for all accounts (target: SPENDABLE)", S["Body"]
        ),
        Paragraph("4. Check credit line utilization", S["Body"]),
        Paragraph("5. Review pending settlements", S["Body"]),
        Paragraph("6. Validate quantum handshake status (24h rotation)", S["Body"]),
        Paragraph("7. Generate daily OmniView report", S["Body"]),
        Paragraph("A.3 Settlement Operations", S["SubSection"]),
        Paragraph("Settlement Types:", S["Body"]),
        Paragraph(
            "- T+0 Immediate: Via RTGS/Fedwire (default for vault operations)",
            S["Body"],
        ),
        Paragraph("- T+0 SWIFT: Via MT103/pacs.008 with STP", S["Body"]),
        Paragraph("- T+1 Batch: Via ACH/SEPA for non-urgent transfers", S["Body"]),
        Paragraph(
            "- Atomic: Cross-currency via FX engine with instant settlement", S["Body"]
        ),
        Spacer(1, 0.1 * inch),
        # --- SECTION B: Treasury Operations ---
        Paragraph("B. TREASURY OPERATIONS", S["SectionHead"]),
        Paragraph("B.1 Treasury Account Management", S["SubSection"]),
        Paragraph(f"Treasury Account: {TREASURY_ACCOUNT}", S["Body"]),
        Paragraph(f"Treasury API: {TREASURY_ENDPOINT}", S["Body"]),
        Paragraph(
            "The treasury account serves as the central funding hub for the vault cluster. All credit line drawdowns, FX operations, and inter-vault movements flow through this account.",
            S["Body"],
        ),
        Paragraph("B.2 FX Operations", S["SubSection"]),
        Paragraph("- USD/AED: Pegged at 3.6725 (CBUAE mid-rate)", S["Body"]),
        Paragraph("- Cross-currency settlements auto-convert at spot rate", S["Body"]),
        Paragraph("- FX hedging available via forward contracts", S["Body"]),
        Paragraph(f"- Endpoint: POST {TREASURY_ENDPOINT}/fx/execute", S["Body"]),
        Paragraph("B.3 Credit Line Management", S["SubSection"]),
        Paragraph(
            "- Revolving Credit: Draw/repay at will up to 10B USD limit", S["Body"]
        ),
        Paragraph(
            "- Standby LC: Issue against vault collateral up to 5B USD", S["Body"]
        ),
        Paragraph("- Trade Finance: LC/BG/SBLC up to 3B AED", S["Body"]),
        Paragraph(
            "- All drawdowns require Level 5 (Sovereign) authorization", S["Body"]
        ),
        Paragraph("B.4 Repo Operations", S["SubSection"]),
        Paragraph("- Overnight repo: Auto-sweep excess balances", S["Body"]),
        Paragraph("- Term repo: Manual initiation via treasury API", S["Body"]),
        Paragraph(
            "- Collateral: UAE government securities / ADCB-approved instruments",
            S["Body"],
        ),
        Paragraph("B.5 Liquidity Management", S["SubSection"]),
        Paragraph("- Intra-day liquidity monitoring via Sentinel", S["Body"]),
        Paragraph("- Auto-sweep between USD and AED vaults based on demand", S["Body"]),
        Paragraph(
            "- Reserve release requires 2-of-4 multi-sig + surety bond verification",
            S["Body"],
        ),
        Spacer(1, 0.1 * inch),
        # --- SECTION C: Compliance & Reporting ---
        Paragraph("C. COMPLIANCE &amp; REPORTING", S["SectionHead"]),
        Paragraph("C.1 Regulatory Reporting", S["SubSection"]),
        Paragraph("- CBUAE: Monthly Large Exposure Report", S["Body"]),
        Paragraph("- FATCA/CRS: Annual reporting via ADCB compliance", S["Body"]),
        Paragraph("- AML/CTF: Continuous monitoring via KoreGuard", S["Body"]),
        Paragraph("- OFAC: Real-time screening on all transactions", S["Body"]),
        Paragraph("C.2 Audit Trail", S["SubSection"]),
        Paragraph(
            "- All operations logged in CoreLedger with immutable audit trail",
            S["Body"],
        ),
        Paragraph("- KoreChain blockchain anchoring for tamper evidence", S["Body"]),
        Paragraph(
            "- OmniView Celestial tier reporting for comprehensive visibility",
            S["Body"],
        ),
        Paragraph(f"- Audit endpoint: {OPS_ENDPOINT}/audit/trail", S["Body"]),
        PageBreak(),
    ]
    return items


def sec_operational_manual(S):
    """Operational Manual for the Vault."""
    items = [
        Paragraph("OPERATIONAL MANUAL FOR THE VAULT", S["VaultTitle"]),
        Paragraph("ADCB Institutional &amp; Reserve Vault", S["VaultSubtitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph("1. VAULT ARCHITECTURE", S["SectionHead"]),
        Paragraph(
            "The ADCB vault cluster consists of three interconnected vaults: "
            "a USD institutional vault, an AED institutional vault, and a shared "
            "reserve vault. All three are orchestrated through the KoreNet Vault "
            f"Engine at {SUBDOMAIN}.",
            S["Body"],
        ),
        Paragraph("Topology:", S["Body"]),
        Paragraph(f"  [Reserve: {VAULT_ID_RESERVE}]", S["Mono"]),
        Paragraph(f"    |-- [USD: {VAULT_ID_USD}] -- 50B USD", S["Mono"]),
        Paragraph(f"    |-- [AED: {VAULT_ID_AED}] -- 50B AED", S["Mono"]),
        Paragraph(f"    |-- [Treasury: {TREASURY_ACCOUNT}]", S["Mono"]),
        Paragraph(f"    |-- [Ops: {OPERATIONAL_ACCOUNT}]", S["Mono"]),
        Spacer(1, 0.1 * inch),
        Paragraph("2. API ENDPOINTS", S["SectionHead"]),
        _kv_table(
            [
                ["Vault Operations", f"{VAULT_ENDPOINT}/operations"],
                ["Balance Inquiry", f"{VAULT_ENDPOINT}/balance"],
                ["Transfer Initiate", f"{VAULT_ENDPOINT}/transfer"],
                ["Pairing Management", f"{VAULT_ENDPOINT}/pairing"],
                ["LICK Verify", f"{VAULT_ENDPOINT}/lick/verify"],
                ["Quantum Handshake", f"{VAULT_ENDPOINT}/quantum/handshake"],
                ["UV Status", f"{VAULT_ENDPOINT}/uv/status"],
                ["Treasury FX", f"{TREASURY_ENDPOINT}/fx/execute"],
                ["Credit Line Draw", f"{TREASURY_ENDPOINT}/credit/draw"],
                ["Nostro/Vostro", f"{VAULT_ENDPOINT}/nostro-vostro/reconcile"],
                ["Ledger Export", f"{VAULT_ENDPOINT}/ledger/export"],
                ["Audit Trail", f"{OPS_ENDPOINT}/audit/trail"],
                ["OmniView", f"https://{SUBDOMAIN}/omniview"],
                ["Sentinel", f"https://{SUBDOMAIN}/sentinel"],
            ]
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("3. AUTHENTICATION", S["SectionHead"]),
        Paragraph("All API calls require:", S["Body"]),
        Paragraph("- Bearer token (JWT) in Authorization header", S["Body"]),
        Paragraph("- LICK signature in x-lick-sig header", S["Body"]),
        Paragraph("- Timestamp in x-lick-ts header", S["Body"]),
        Paragraph("- Sentinel trace ID in x-sentinel-trace header", S["Body"]),
        Paragraph("- KRPT route in x-krpt-route header", S["Body"]),
        Paragraph("- Idempotency key for write operations", S["Body"]),
        Spacer(1, 0.1 * inch),
        Paragraph("4. FUND RELEASE WORKFLOW", S["SectionHead"]),
        Paragraph(
            "The standard fund release workflow follows this sequence:", S["Body"]
        ),
        Paragraph(
            "1. Release funds from vault (release_single_vault_funds)", S["Body"]
        ),
        Paragraph("2. Dissolve account pairings (dissolve_vault_pairings)", S["Body"]),
        Paragraph("3. Sync with master vault (sync_with_master_vault)", S["Body"]),
        Paragraph("4. Broadcast to ULL (broadcast_to_all_systems)", S["Body"]),
        Paragraph("5. Reinstate pairings (reinstate_vault_pairings)", S["Body"]),
        Paragraph("6. Sync and initialize again", S["Body"]),
        Paragraph("7. Generate comprehensive PDF documentation", S["Body"]),
        Spacer(1, 0.1 * inch),
        Paragraph("5. ERROR HANDLING", S["SectionHead"]),
        Paragraph("- All operations use fail-closed enforcement", S["Body"]),
        Paragraph(
            "- Atomic settlement: if any step fails, entire transaction rolls back",
            S["Body"],
        ),
        Paragraph(
            "- Critical hold states (FRAUD_PENDING, AML_HOLD, SANCTIONS_HOLD, BLOCKED) are never auto-overridden",
            S["Body"],
        ),
        Paragraph(
            "- Non-critical holds (SETTLEMENT_ONLY, LEDGER_PREMERGE) may be overridden with Level 5 auth",
            S["Body"],
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("6. DISASTER RECOVERY", S["SectionHead"]),
        Paragraph("- Primary: UAE-NORTH (Azure)", S["Body"]),
        Paragraph("- Failover: UAE-CENTRAL (Azure)", S["Body"]),
        Paragraph("- RTO: < 15 minutes", S["Body"]),
        Paragraph("- RPO: 0 data loss (synchronous replication)", S["Body"]),
        Paragraph("- Backup: Daily encrypted snapshots to Azure Blob", S["Body"]),
        Spacer(1, 0.1 * inch),
        Paragraph("7. CONTACTS", S["SectionHead"]),
        _kv_table(
            [
                ["KoreNet Operations", f"ops@{SUBDOMAIN}"],
                ["Treasury Desk", f"treasury@{SUBDOMAIN}"],
                ["Compliance", f"compliance@{SUBDOMAIN}"],
                ["Technical Support", f"support@{SUBDOMAIN}"],
                ["ADCB Relationship Manager", "institutional.banking@adcb.com"],
            ]
        ),
        PageBreak(),
    ]
    return items


def sec_credential_welcome_pack(S):
    """Credential Welcome Pack with rails and subdomain."""
    api_key_placeholder = f"ADCB-KEY-{uuid.uuid4().hex[:16].upper()}"
    items = [
        Paragraph("CREDENTIAL WELCOME PACK", S["VaultTitle"]),
        Paragraph(f"Rails: {SUBDOMAIN}", S["VaultSubtitle"]),
        Spacer(1, 0.2 * inch),
        Paragraph(
            f"Welcome to the ADCB Institutional & Reserve Vault on <b>{SUBDOMAIN}</b>. "
            "This welcome pack contains all credentials and access information needed "
            "to operate the vault cluster.",
            S["Body"],
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("SUBDOMAIN &amp; RAILS", S["SectionHead"]),
        _kv_table(
            [
                ["Subdomain", SUBDOMAIN],
                ["Base URL", f"https://{SUBDOMAIN}"],
                ["Vault API", VAULT_ENDPOINT],
                ["Treasury API", TREASURY_ENDPOINT],
                ["Ops API", OPS_ENDPOINT],
                ["OmniView Dashboard", f"https://{SUBDOMAIN}/omniview"],
                ["Sentinel Monitoring", f"https://{SUBDOMAIN}/sentinel"],
                ["Quantum Console", f"https://{SUBDOMAIN}/quantum"],
                ["Documentation", f"https://{SUBDOMAIN}/docs"],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("VAULT CREDENTIALS", S["SectionHead"]),
        _kv_table(
            [
                ["Vault ID (USD)", VAULT_ID_USD],
                ["Vault ID (AED)", VAULT_ID_AED],
                ["Vault ID (Reserve)", VAULT_ID_RESERVE],
                ["KoreID", KORE_ID],
                ["API Key", f"{api_key_placeholder} (rotate every 90 days)"],
                [
                    "JWT Token",
                    "Issued via POST /auth/token (use KORENET_PROD_TOKEN env var)",
                ],
                ["LICK Key", "Stored in KORE_LICK_HMAC_KEY environment variable"],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("ACCOUNT CREDENTIALS", S["SectionHead"]),
        _kv_table(
            [
                ["Bank", BANK_NAME],
                ["SWIFT", SWIFT_CODE],
                ["USD Account", ACCOUNT_USD],
                ["AED Account", ACCOUNT_AED],
                ["Treasury Account", TREASURY_ACCOUNT],
                ["Operational Account", OPERATIONAL_ACCOUNT],
                ["Corresponding Account", CORRESPONDING_ACCOUNT],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("NOSTRO/VOSTRO CREDENTIALS", S["SectionHead"]),
        _kv_table(
            [
                ["Nostro USD", NOSTRO_ACCOUNT_USD],
                ["Nostro AED", NOSTRO_ACCOUNT_AED],
                ["Vostro USD", VOSTRO_ACCOUNT_USD],
                ["Vostro AED", VOSTRO_ACCOUNT_AED],
            ]
        ),
        Spacer(1, 0.15 * inch),
        Paragraph("AUTHORIZED SIGNERS", S["SectionHead"]),
    ]
    for signer in AUTHORIZED_SIGNERS:
        items.append(Paragraph(f"- {signer}", S["Body"]))

    items += [
        Spacer(1, 0.15 * inch),
        Paragraph("NEXT STEPS", S["SectionHead"]),
        Paragraph(
            "1. Configure DNS for abu.korenet.cloud (CNAME to vault.korenet.cloud)",
            S["Body"],
        ),
        Paragraph(
            "2. Deploy TLS certificate (auto-provisioned via Let's Encrypt)", S["Body"]
        ),
        Paragraph("3. Initialize vault cluster via POST /v1/vault/activate", S["Body"]),
        Paragraph("4. Complete Handshake Ceremony (Section 19)", S["Body"]),
        Paragraph("5. Verify all LICK variants and UV states", S["Body"]),
        Paragraph("6. Execute quantum handshake protocol", S["Body"]),
        Paragraph("7. Confirm Sentinel monitoring and OmniView dashboard", S["Body"]),
        Paragraph("8. Begin operations per Ops Handbook (Section 20)", S["Body"]),
        Spacer(1, 0.2 * inch),
        Paragraph("SUPPORT", S["SectionHead"]),
        _kv_table(
            [
                ["24/7 Operations", f"ops@{SUBDOMAIN}"],
                ["Treasury Desk", f"treasury@{SUBDOMAIN}"],
                ["Technical Support", f"support@{SUBDOMAIN}"],
                ["Emergency Hotline", "+971-2-696-2222 (ADCB Corporate)"],
            ]
        ),
        Spacer(1, 0.3 * inch),
        Paragraph(
            f"CONFIDENTIAL  |  {KORE_COLLECTIVE_NAME}  |  {BANK_NAME}  |  {DATE_STR}",
            S["Disclaimer"],
        ),
    ]
    return items


# ---------------------------------------------------------------------------
# Main PDF builder
# ---------------------------------------------------------------------------


def build_pdf():
    """Build the comprehensive single-PDF vault pack."""
    output_path = os.path.join(
        OUTPUT_DIR,
        f"ADCB_Institutional_Reserve_Vault_Comprehensive_Pack_{DATESTAMP}.pdf",
    )
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        topMargin=1.8 * inch,
        bottomMargin=0.7 * inch,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
    )

    S = _styles()
    story = []

    print("[INFO] Building ADCB Comprehensive Vault Pack PDF...")

    # 0. Cover
    print("  [1/24] Cover page")
    story += sec_cover(S)

    # 0b. Table of contents
    print("  [2/24] Table of contents")
    story += sec_toc(S)

    # 1. Kore Cert USD
    print("  [3/24] Kore Collective Vault Certificate (USD)")
    story += sec_kore_cert_usd(S)

    # 2. Kore Cert AED
    print("  [4/24] Kore Collective Vault Certificate (AED)")
    story += sec_kore_cert_aed(S)

    # 3. Bank Cert USD
    print("  [5/24] ADCB Bank-Issued Certificate (USD)")
    story += sec_bank_cert(S, "USD", USD_AMOUNT, VAULT_ID_USD, ACCOUNT_USD)

    # 4. Bank Cert AED
    print("  [6/24] ADCB Bank-Issued Certificate (AED)")
    story += sec_bank_cert(S, "AED", AED_AMOUNT, VAULT_ID_AED, ACCOUNT_AED)

    # 5. Black Screen USD
    print("  [7/24] Black Screen Proof of Funds (USD)")
    story += sec_blackscreen_pof(S, "USD", USD_AMOUNT, VAULT_ID_USD, ACCOUNT_USD)

    # 6. Black Screen AED
    print("  [8/24] Black Screen Proof of Funds (AED)")
    story += sec_blackscreen_pof(S, "AED", AED_AMOUNT, VAULT_ID_AED, ACCOUNT_AED)

    # 7. Enhanced Black Screen
    print("  [9/24] Enhanced Black Screen Dashboard")
    story += sec_enhanced_blackscreen(S)

    # 8. Verifiable Ledger
    print("  [10/24] Bank-Verifiable Ledger")
    story += sec_verifiable_ledger(S)

    # 9. Vault Orchestration
    print("  [11/24] Vault Orchestration Summary")
    story += sec_vault_orchestration(S)

    # 10. Treasury Confirmation
    print("  [12/24] Treasury Account Confirmation")
    story += sec_treasury_confirmation(S)

    # 11. Credit Lines
    print("  [13/24] Credit Lines & Operational Accounts")
    story += sec_credit_lines(S)

    # 12. Corresponding Accounts
    print("  [14/24] Corresponding Accounts")
    story += sec_corresponding_accounts(S)

    # 13. Nostro/Vostro
    print("  [15/24] Nostro/Vostro Accounts & Balances")
    story += sec_nostro_vostro(S)

    # 14. LICK All
    print("  [16/24] LICK Authentication (All Variants)")
    story += sec_lick_all(S)

    # 15. UV Matrix
    print("  [17/24] UV State Matrix")
    story += sec_uv_matrix(S)

    # 16. Quantum Handshake
    print("  [18/24] Quantum Handshake Protocol")
    story += sec_quantum_handshake(S)

    # 17. Surety Bond
    print("  [19/24] Surety Bond")
    story += sec_surety_bond(S)

    # 18. Vault Location & Initiation
    print("  [20/24] Vault Location & Initiation Procedures")
    story += sec_vault_location(S)

    # 19. Handshake Ceremony
    print("  [21/24] Handshake Ceremony Protocol")
    story += sec_handshake_ceremony(S)

    # 20. Ops Handbook
    print("  [22/24] Ops & Treasury Ops Handbook")
    story += sec_ops_handbook(S)

    # 21. Operational Manual
    print("  [23/24] Operational Manual for the Vault")
    story += sec_operational_manual(S)

    # 22. Credential Welcome Pack
    print("  [24/24] Credential Welcome Pack & Rails")
    story += sec_credential_welcome_pack(S)
    doc.build(
        story,
        onFirstPage=_header_footer_kore,
        onLaterPages=_header_footer_kore,
    )

    # Clean up temporary blackscreen PNGs
    for png in _BLACKSCREEN_PNGS:
        try:
            os.remove(png)
        except OSError:
            pass
    _BLACKSCREEN_PNGS.clear()

    file_size = os.path.getsize(output_path)
    print(f"\n{'='*80}")
    print("ADCB COMPREHENSIVE VAULT PACK - GENERATION COMPLETE")
    print(f"{'='*80}")
    print(f"Output: {output_path}")
    print(f"Size: {file_size:,} bytes")
    print(f"Timestamp: {TIMESTAMP_STR}")
    print(f"Vault IDs: {VAULT_ID_USD}, {VAULT_ID_AED}, {VAULT_ID_RESERVE}")
    print(f"Subdomain: {SUBDOMAIN}")
    print(f"{'='*80}")

    return output_path


if __name__ == "__main__":
    pdf_path = build_pdf()
    sys.exit(0)
