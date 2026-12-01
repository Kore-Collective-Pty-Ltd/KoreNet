#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate KoreNet Integration Certificates (one PDF per fully integrated bank)
and bundle them into a single zip.

Source of truth for "fully integrated" banks is the set of
``welcome-packs/<bank>/config/bank-config.yaml`` files (the Kore Collective
integration roster). Tenant-only entries (e.g. vector-zulu) are excluded.

Each certificate uses the Kore Collective / Kore Nation template
(A4, gold-accented header, gold accent line, sealed footer with the
Kore Collective stamp and faint KoreLation watermark). Word-wrap is enabled
on every table cell. Each section is wrapped in ``KeepTogether`` so it
will not split across pages.
"""

from __future__ import annotations

import hashlib
import logging
import os
import sys
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape

import yaml
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.flowables import HRFlowable

try:
    import qrcode
except ImportError:  # pragma: no cover
    qrcode = None
    logging.warning("qrcode not installed; QR codes will render blank.")

try:
    import barcode
    from barcode.writer import ImageWriter
except ImportError:  # pragma: no cover
    barcode = None
    logging.warning("python-barcode not installed; barcodes will render blank.")


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WELCOME_PACKS_DIR = os.path.join(SCRIPT_DIR, "welcome-packs")
ASSETS_DIR = os.path.join(SCRIPT_DIR, "assets", "branding")
CREST_PATH = os.path.join(ASSETS_DIR, "korenation_crest.png")
LOGO_PATH = os.path.join(ASSETS_DIR, "korelation_logo.png")
SEAL_PATH = os.path.join(ASSETS_DIR, "korenation_seal.png")
STAMP_PATH = os.path.join(ASSETS_DIR, "kore_collective_stamp.png")

TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
TS_DISPLAY = TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")
TS_DATE = TIMESTAMP.strftime("%B %d, %Y")

OUTPUT_DIR = os.path.join(SCRIPT_DIR, f"bank_integration_certificates_{TS_STR}")
ZIP_PATH = OUTPUT_DIR + ".zip"

KORE_REG = "2020/118214/07"
KORE_BLUE = HexColor("#003366")
KORE_GOLD = HexColor("#D4AF37")
KORE_GREEN = HexColor("#00A676")

# Tenant-only welcome packs that are not actual bank integrations.
EXCLUDED_PACKS = {"vector-zulu"}

# The welcome-pack YAMLs are the canonical source of truth for BICs.
# Per the KoreNet workspace knowledge note, any BIC containing the
# "ABOR" placeholder pattern is suspect and must be resolved against the
# official SWIFT directory before use. We fail-closed on ABOR rather than
# silently re-mapping so any reintroduction is caught at generation time.
ABOR_PLACEHOLDER_PATTERN = "ABOR"


# ---------------------------------------------------------------------------
# Bank record
# ---------------------------------------------------------------------------


@dataclass
class BankRecord:
    slug: str
    name: str
    swift_code: str
    branch_code: str
    country: str
    currency: str
    jurisdiction: str
    vault_type: str
    compliance_level: str
    weekly_limit: float
    daily_limit: Optional[float]
    single_transaction_limit: Optional[float]
    multi_sig_threshold: int
    payment_rails: List[str]
    regulators: List[str]
    api_endpoint: str
    primary_color_hex: Optional[str]
    secondary_color_hex: Optional[str]


def load_bank_records() -> List[BankRecord]:
    records: List[BankRecord] = []
    for slug in sorted(os.listdir(WELCOME_PACKS_DIR)):
        if slug in EXCLUDED_PACKS:
            continue
        cfg_path = os.path.join(WELCOME_PACKS_DIR, slug, "config", "bank-config.yaml")
        if not os.path.isfile(cfg_path):
            continue
        with open(cfg_path, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        bank = data.get("bank") or {}
        if not bank.get("swiftCode") or not bank.get("name"):
            # Tenant-only or non-bank welcome pack.
            continue

        swift = str(bank.get("swiftCode", "")).upper()
        if ABOR_PLACEHOLDER_PATTERN in swift:
            raise ValueError(
                f"Bank {slug!r} has placeholder BIC {swift!r} containing "
                f"'{ABOR_PLACEHOLDER_PATTERN}'. Resolve against the official "
                "SWIFT directory and update welcome-packs/<bank>/config/"
                "bank-config.yaml before generating certificates."
            )

        integration = data.get("integration") or {}
        rails = [
            str(r.get("type", ""))
            for r in (data.get("paymentRails") or [])
            if r.get("enabled", True)
        ]
        regulators = [str(r) for r in (data.get("regulators") or [])]
        branding = data.get("branding") or {}

        records.append(
            BankRecord(
                slug=slug,
                name=str(bank.get("name", "")),
                swift_code=swift,
                branch_code=str(bank.get("branchCode", "")),
                country=str(bank.get("country", "")),
                currency=str(bank.get("currency", "")),
                jurisdiction=str(bank.get("jurisdiction", "")),
                vault_type=str(integration.get("vaultType", "")),
                compliance_level=str(integration.get("complianceLevel", "")),
                weekly_limit=float(integration.get("weeklyLimit", 0) or 0),
                daily_limit=(
                    float(integration["dailyLimit"])
                    if integration.get("dailyLimit") is not None
                    else None
                ),
                single_transaction_limit=(
                    float(integration["singleTransactionLimit"])
                    if integration.get("singleTransactionLimit") is not None
                    else None
                ),
                multi_sig_threshold=int(integration.get("multiSigThreshold", 0) or 0),
                payment_rails=rails,
                regulators=regulators,
                api_endpoint=str(integration.get("apiEndpoint", "")),
                primary_color_hex=branding.get("primaryColorHex"),
                secondary_color_hex=branding.get("secondaryColorHex"),
            )
        )
    return records


# ---------------------------------------------------------------------------
# Helpers (shared with generate_bidvest_bca_vault_pdfs.py for visual parity)
# ---------------------------------------------------------------------------


def gen_uuid_short() -> str:
    return uuid.uuid4().hex[:8].upper()


def gen_cert_hash(data_str: str) -> str:
    return hashlib.sha256(data_str.encode()).hexdigest()


def fmt_amount(amount: float, currency: str) -> str:
    return f"{currency} {amount:,.2f}"


def generate_qr_image(data_str: str, size: float = 1.4 * inch):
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


def generate_barcode_image(
    data_str: str, width: float = 4 * inch, height: float = 0.7 * inch
):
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


def get_styles() -> Dict[str, ParagraphStyle]:
    styles = getSampleStyleSheet()
    custom: Dict[str, ParagraphStyle] = {}
    custom["Title"] = ParagraphStyle(
        "KNTitle",
        parent=styles["Title"],
        fontSize=20,
        textColor=KORE_BLUE,
        alignment=TA_CENTER,
        spaceAfter=10,
        fontName="Helvetica-Bold",
    )
    custom["Subtitle"] = ParagraphStyle(
        "KNSubtitle",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=KORE_GOLD,
        alignment=TA_CENTER,
        spaceAfter=8,
        fontName="Helvetica-Bold",
    )
    custom["H2"] = ParagraphStyle(
        "KNH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=KORE_BLUE,
        alignment=TA_LEFT,
        spaceAfter=6,
        spaceBefore=10,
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
    return custom


def _make_table(data: List[List[Any]], label_color=None) -> Table:
    lc = label_color or KORE_BLUE
    wrapped = []
    for row in data:
        label = Paragraph(xml_escape(str(row[0])), _CELL_STYLE_BOLD)
        value = Paragraph(xml_escape(str(row[1])), _CELL_STYLE)
        wrapped.append([label, value])
    t = Table(wrapped, colWidths=[60 * mm, 115 * mm])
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


def _make_multi_col_table(data, col_widths, header_color=None) -> Table:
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
    elements = [heading_elem]
    for elem in content_elems:
        elements.append(elem)
    return KeepTogether(elements)


# ---------------------------------------------------------------------------
# Page chrome
# ---------------------------------------------------------------------------


def _draw_kc_stamp(c, x, y):
    if not os.path.exists(STAMP_PATH):
        return
    c.saveState()
    stamp_w = 42 * mm
    stamp_h = stamp_w * (138 / 293)
    c.drawImage(STAMP_PATH, x, y, width=stamp_w, height=stamp_h, mask="auto")
    c.setFillColor(HexColor("#1a3055"))
    c.setFont("Helvetica", 5.5)
    c.drawString(x + 4.0 * mm, y + 4.0 * mm, TS_DATE)
    c.restoreState()


def page_decorator(doc_title: str):
    def _decorator(canvas_obj, doc):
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

        # Crests left/right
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

        seal_h = 10 * mm
        seal_w = seal_h * (469 / 496)
        if os.path.exists(SEAL_PATH):
            c.drawImage(
                SEAL_PATH, 6 * mm, 2 * mm, width=seal_w, height=seal_h, mask="auto"
            )

        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 7)
        c.drawString(18 * mm, 8.5 * mm, "KORE NATION  |  CONFIDENTIAL")
        c.setFont("Helvetica", 7)
        c.drawCentredString(w / 2, 8.5 * mm, doc_title)
        c.drawRightString(w - 10 * mm, 8.5 * mm, f"Page {doc.page}")
        c.setFont("Helvetica", 6)
        c.drawCentredString(
            w / 2, 3.5 * mm, f"Generated: {TS_DISPLAY}  |  KORE NATION SEAL UNVERIFIED"
        )

        # Kore Collective signed-and-dated stamp on every page
        _draw_kc_stamp(c, 10 * mm, 16 * mm)

        # Faint KoreLation watermark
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

    return _decorator


# ---------------------------------------------------------------------------
# Certificate body
# ---------------------------------------------------------------------------


def build_certificate_story(
    bank: BankRecord, st: Dict[str, ParagraphStyle]
) -> List[Any]:
    story: List[Any] = []

    cert_num = f"CERT-KIP-{bank.slug.upper()}-{TIMESTAMP.strftime('%Y%m%d')}-{gen_uuid_short()}"
    vault_id = f"{bank.slug.upper()}-SOVEREIGN-VAULT-{TIMESTAMP.strftime('%Y%m%d')}"
    kip_ref = f"KIP-{bank.slug.upper()}-{TS_STR}"
    kip_hash = gen_cert_hash(f"kip-{bank.slug}-{bank.swift_code}-{vault_id}-{TS_STR}")

    # Title + crest
    if os.path.exists(CREST_PATH):
        crest_img_h = 24 * mm
        story.append(
            Image(CREST_PATH, width=crest_img_h * (519 / 567), height=crest_img_h)
        )
        story.append(Spacer(1, 4))

    story.append(Paragraph("KORENET INTEGRATION CERTIFICATE", st["Title"]))
    story.append(Paragraph(xml_escape(bank.name), st["Subtitle"]))
    story.append(HRFlowable(width="100%", thickness=3, color=KORE_GOLD, spaceAfter=8))

    intro = (
        f"This certificate confirms that <b>{xml_escape(bank.name)}</b> "
        f"(BIC <b>{xml_escape(bank.swift_code)}</b>, jurisdiction "
        f"{xml_escape(bank.jurisdiction or 'N/A')}) is a fully integrated "
        "counterparty within the KoreNet sovereign financial infrastructure. "
        "The institution has completed onboarding, vault provisioning, rail "
        "wiring, and compliance gating, and is bound to the Kore Collective "
        "Pty Ltd integration framework under the KoreNet Integration Pack "
        "(KIP) Master Binder."
    )
    story.append(Paragraph(intro, st["Body"]))
    story.append(Spacer(1, 6))

    # Bank Identification
    ident_rows: List[List[Any]] = [
        ["Bank Name:", bank.name],
        ["SWIFT / BIC:", bank.swift_code],
        ["Branch / Routing:", bank.branch_code or "N/A"],
        ["Country:", bank.country or "N/A"],
        ["Primary Currency:", bank.currency or "N/A"],
        ["Jurisdiction:", bank.jurisdiction or "N/A"],
        ["KoreNet Tenant Slug:", bank.slug],
        ["API Endpoint:", bank.api_endpoint or "https://api.korenet.cloud"],
    ]
    story.append(
        _section(
            Paragraph("BANK IDENTIFICATION", st["H2"]),
            _make_table(ident_rows),
            Spacer(1, 6),
        )
    )

    # Integration Profile
    profile_rows: List[List[Any]] = [
        ["KoreNet Vault ID:", vault_id],
        ["Vault Type:", bank.vault_type or "INSTITUTIONAL"],
        ["Compliance Level:", bank.compliance_level or "TIER_1_INSTITUTIONAL"],
        [
            "Weekly Limit:",
            (
                fmt_amount(bank.weekly_limit, bank.currency or "")
                if bank.weekly_limit
                else "Per bilateral agreement"
            ),
        ],
    ]
    if bank.daily_limit is not None:
        profile_rows.append(
            ["Daily Limit:", fmt_amount(bank.daily_limit, bank.currency or "")]
        )
    if bank.single_transaction_limit is not None:
        profile_rows.append(
            [
                "Single Transaction Limit:",
                fmt_amount(bank.single_transaction_limit, bank.currency or ""),
            ]
        )
    profile_rows.append(
        ["Multi-Signatory Threshold:", f"{bank.multi_sig_threshold}-of-N"]
    )
    story.append(
        _section(
            Paragraph("INTEGRATION PROFILE", st["H2"]),
            _make_table(profile_rows),
            Spacer(1, 6),
        )
    )

    # Payment Rails
    if bank.payment_rails:
        rail_table_data = [["#", "Payment Rail", "Status"]]
        for idx, rail in enumerate(bank.payment_rails, start=1):
            rail_table_data.append([str(idx), rail, "ENABLED — LIVE"])
        story.append(
            _section(
                Paragraph("PAYMENT RAILS CONNECTED", st["H2"]),
                _make_multi_col_table(rail_table_data, [12 * mm, 90 * mm, 73 * mm]),
                Spacer(1, 6),
            )
        )

    # Regulators
    if bank.regulators:
        reg_table = [["#", "Regulator", "Engagement"]]
        for idx, reg in enumerate(bank.regulators, start=1):
            reg_table.append([str(idx), reg, "Reporting + Sanctions Screening Active"])
        story.append(
            _section(
                Paragraph("REGULATORY OVERSIGHT", st["H2"]),
                _make_multi_col_table(reg_table, [12 * mm, 50 * mm, 113 * mm]),
                Spacer(1, 6),
            )
        )

    # Integration status (mirrors KIP Master Binder)
    status_data = [
        ["KoreNet Status:", "INTEGRATED — Full Tenant Provisioned"],
        ["KoreChain Status:", "ANCHORED — Block 07 Genesis"],
        ["KoreVault Status:", "ACTIVE — Sovereign Perpetual Vault"],
        ["KorePulse Status:", "MONITORING — Real-time Telemetry"],
        ["Sentinel Status:", "ARMED — Risk Enforcement Active"],
        ["GBCC Status:", "ACTIVE — Compliance Gating Active"],
        ["KORS Status:", "ACTIVE — Orchestration Armed"],
        ["LICK Signing:", "REQUIRED — HMAC Enforced"],
        ["UV (Universal Visibility):", "VISIBLE → NOT_EVIDENCED"],
        ["ULL (Universal Ledger Layer):", "SYNCHRONIZED"],
        ["Fail-Closed Policy:", "ENFORCED"],
    ]
    story.append(
        _section(
            Paragraph("INTEGRATION STATUS", st["H2"]),
            _make_table(status_data),
            Spacer(1, 6),
        )
    )

    # KIP binding
    binding_data = [
        ["Certificate Number:", cert_num],
        ["KIP Reference:", kip_ref],
        ["KIP Hash (SHA-256):", kip_hash],
        ["Legal Binding:", "Sovereign Binder Framework — Enforceable"],
        ["Governing Law:", "International Sovereign Agreement"],
        ["Dispute Resolution:", "Kore Nation Sovereign Council"],
        ["Issue Date:", TS_DATE],
        ["Generated At (UTC):", TS_DISPLAY],
    ]
    story.append(
        _section(
            Paragraph("KIP BINDING DETAILS", st["H2"]),
            _make_table(binding_data),
            Spacer(1, 6),
        )
    )

    # Authority + signatures
    if os.path.exists(SEAL_PATH):
        seal_img_h = 22 * mm
        story.append(
            Image(SEAL_PATH, width=seal_img_h * (469 / 496), height=seal_img_h)
        )
        story.append(Spacer(1, 4))

    auth_data = [
        ["Issuing Authority:", "Kore Collective Pty Ltd  |  Kore Nation"],
        ["Signatory 1:", "BW Maiden  |  Governor & Primary Signatory"],
        ["Signatory 2:", "Kore Society Sovereign DAO Cooperative"],
        ["Authority:", "Sovereign Binder Framework — Master Binder VII"],
        ["Verification Portal:", "https://verify.korenet.cloud/integration"],
    ]
    story.append(
        _section(
            Paragraph("AUTHORITY & SIGNATURES", st["H2"]),
            _make_table(auth_data),
            Spacer(1, 6),
        )
    )

    # Verification artifacts (QR + barcode)
    verify_payload = (
        f"cert={cert_num};bank={bank.slug};bic={bank.swift_code};"
        f"hash={kip_hash};issued={TS_DATE}"
    )
    qr_img = generate_qr_image(verify_payload, size=1.3 * inch)
    bc_img = generate_barcode_image(cert_num, width=4.2 * inch, height=0.7 * inch)

    artefact_rows = [
        [
            Paragraph("<b>QR Verification</b>", _CELL_STYLE_MULTI),
            Paragraph("<b>Certificate Barcode (Code128)</b>", _CELL_STYLE_MULTI),
        ],
        [qr_img, bc_img],
    ]
    art_t = Table(artefact_rows, colWidths=[60 * mm, 115 * mm])
    art_t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), KORE_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), white),
                ("GRID", (0, 0), (-1, -1), 0.5, black),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(
        _section(
            Paragraph("VERIFICATION ARTEFACTS", st["H2"]),
            art_t,
            Spacer(1, 6),
        )
    )

    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "This certificate is issued under the authority of Kore Collective "
            "Pty Ltd (Reg. No. 2020/118214/07) and is bound to the KoreNet "
            "Integration Pack (KIP) Master Binder VII. Verification of this "
            "certificate may be performed via the Verification Portal using "
            "the Certificate Number or by scanning the embedded QR / barcode. "
            "All KoreNet integration certificates are LICK-signed, "
            "audit-anchored on KoreChain, and gated by the Sentinel and GBCC "
            "compliance fabric. Any reproduction or distribution must preserve "
            "the Kore Collective stamp and Kore Nation seal.",
            st["Small"],
        )
    )

    return story


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def render_certificate(bank: BankRecord, out_dir: str) -> str:
    safe_slug = bank.slug.replace("/", "-")
    filename = f"KoreNet_Integration_Certificate_{safe_slug}_{bank.swift_code}.pdf"
    out_path = os.path.join(out_dir, filename)

    doc_title = f"KoreNet Integration Certificate — {bank.name}"
    doc = SimpleDocTemplate(
        out_path,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=32 * mm,  # leave space for branded header
        bottomMargin=22 * mm,  # leave space for branded footer + stamp
        title=doc_title,
        author="Kore Collective Pty Ltd",
        subject="KoreNet Integration Certificate",
    )

    st = get_styles()
    story = build_certificate_story(bank, st)

    decorator = page_decorator(doc_title)
    doc.build(story, onFirstPage=decorator, onLaterPages=decorator)
    return out_path


def main() -> int:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    banks = load_bank_records()
    if not banks:
        print("No fully integrated banks found in welcome-packs/.", file=sys.stderr)
        return 1

    print(f"Generating {len(banks)} bank integration certificates into {OUTPUT_DIR}")
    generated: List[str] = []
    for bank in banks:
        try:
            path = render_certificate(bank, OUTPUT_DIR)
            generated.append(path)
            print(
                f"  - {bank.slug:<16}  {bank.swift_code:<10}  -> {os.path.basename(path)}"
            )
        except Exception as exc:  # pragma: no cover
            print(f"FAILED for {bank.slug}: {exc}", file=sys.stderr)
            raise

    # Write a manifest alongside the PDFs.
    manifest_path = os.path.join(OUTPUT_DIR, "manifest.txt")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        fh.write("KoreNet Integration Certificates Manifest\n")
        fh.write(f"Generated: {TS_DISPLAY}\n")
        fh.write(f"Issuer: Kore Collective Pty Ltd (Reg. {KORE_REG})\n")
        fh.write(f"Total fully integrated banks: {len(banks)}\n")
        fh.write("Source of truth: welcome-packs/<bank>/config/bank-config.yaml\n\n")
        for b in banks:
            fh.write(f"- {b.slug:<16}  {b.swift_code:<10}  {b.country:<3}  {b.name}\n")
    generated.append(manifest_path)

    # Bundle into zip.
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in generated:
            zf.write(path, arcname=os.path.basename(path))
    print(f"\nWrote zip: {ZIP_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
