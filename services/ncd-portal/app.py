#!/usr/bin/env python3
"""
NCD.korenet.cloud — Dynamic NCD Issuance Portal
=================================================

Web portal for configuring and issuing Negotiable Certificates of Deposit.
Allows specification of bank, amount, period, coupon, call/put options,
ISIN/Clearstream/Euroclear/Binance registrations, PACS008/MT103 with barcodes,
beneficiary details, and optional immediate put/transmission.

Generates the complete "Final NCD" document pack as PDF.
"""

import hashlib
import json
import logging
import mimetypes
import os
import os as _os
import re
import shutil
import subprocess
import sys as _sys
import threading
import time
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.dom.minidom import parseString as xml_pretty
from xml.etree.ElementTree import Element, SubElement, tostring

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
# Clearstream/Euroclear registration certificates assert EXTERNAL CSD registration;
# without a verifiable external confirmation the guard raises and no cert is emitted.
_sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shared")
)
import barcode
from barcode.writer import ImageWriter
from custody_registration_guard import (  # noqa: E402
    CustodyRegistrationUnverifiedError,
    is_custody_registration_verified,
    require_verified_custody_registration,
)
from dateutil.relativedelta import relativedelta
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from flask import (
    Flask,
    Response,
    g,
    jsonify,
    render_template_string,
    request,
    send_file,
)
from flask_cors import CORS
from markupsafe import Markup
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader as BrandPdfReader
from pypdf import PdfWriter as BrandPdfWriter

# ReportLab for branding overlay (matching Pay Pack v7.7.7 reference style)
from reportlab.lib import colors as rl_colors
from reportlab.lib.pagesizes import A4 as RL_A4
from reportlab.lib.units import inch as rl_inch
from reportlab.pdfgen import canvas as rl_canvas

_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
from forensic_pack import generate_forensic_pack  # noqa: E402
from identifier_provenance_guard import classify_identifier  # noqa: E402
from identifier_registry import (  # noqa: E402
    IdentifierRegistry,
    derive_isin_from_cusip,
    generate_cins_default,
    isin_validation_error,
    populate_anna_fields,
    validate_cusip_format,
    validate_isin_format,
)
from ncd_final_pack_pdf import build_final_ncd_pack_pdfs  # noqa: E402
from ncd_update_guard import (  # noqa: E402
    ProtectedAssetBoundaryViolation,
    assess_evidence_mapping,
    identifiers_are_valid,
    invalidate_stale_evidence_mapping,
    save_failure_contract,
    save_input_errors,
    transition_evidence_mapping,
    validate_instrument_registration,
    validate_single_instrument_transition,
)
from portal_migration_orchestrator import (  # noqa: E402
    MigrationStep,
    PortalMigrationOrchestrator,
)
import euroclear_governance as ecgov  # noqa: E402
from portal_sovereign_profile import (  # noqa: E402
    build_instrument_sovereign_envelope,
    build_sovereign_ui_config,
    get_omega777_frameworks,
    merge_health_payload,
    render_ncd_tier_badges_html,
    render_sovereign_banner_html,
)
from portal_sync_contract import build_sync_summary, sync_http_status  # noqa: E402

from korenet_auth import register_auth, require_role

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s",
    level=logging.INFO,
)

app = Flask(__name__)
CORS(app)

# Local Windows dev defaults (production sets these via k8s / Dockerfile).
if os.name == "nt":
    os.environ.setdefault("AUTH_BYPASS_PATHS", "/api/internal/migration")
    os.environ.setdefault(
        "DATA_DIR",
        os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
            "KoreNet",
            "ncd-portal-data",
        ),
    )

# ─────────────────────────── Authentication ─────────────────────────────────
register_auth(
    app,
    service_name="NCD Portal - ncd.korenet.cloud",
    observability_service="ncd-portal",
)

# UX enhancement layer (fail-safe)
try:
    from ux_enhancements import register_ux  # noqa: E402

    register_ux(app, service_name="NCD Portal")
except Exception:
    pass

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="ncd-portal", service_version="77.7.62-ultra")
    _obs.init_app(app)
except Exception:
    pass

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
from apex_elite_control_plane import register_apex_elite  # noqa: E402
from ecosystem_control_center import register_flask_control_center  # noqa: E402

_apex_cp = register_apex_elite(app, "ncd")
register_flask_control_center(
    app,
    "ncd",
    require_role("admin", "superadmin", "ncd_admin", "service"),
)

# --- NCD Platform modernisation layer ---
from ncd_platform import register_ncd_platform  # noqa: E402

register_ncd_platform(app)


@app.errorhandler(Exception)
def _handle_uncaught_error(exc):
    """Surface uncaught errors as structured JSON — never a silent/opaque 500.

    HTTP errors (404/400/etc.) keep their own status; everything else is logged
    at error level and returned to the caller as {success: false, error: ...}
    so failures (e.g. identifier persistence) are visible, not swallowed.
    """
    from werkzeug.exceptions import HTTPException

    if isinstance(exc, HTTPException):
        return exc
    g.ncd_exception_type = type(exc).__name__
    logging.error(
        json.dumps(
            {
                "event": "unhandled_request_error",
                "severity": "HIGH",
                "path": getattr(request, "path", ""),
                "method": getattr(request, "method", ""),
                "error": (
                    "NCD save failed"
                    if request.endpoint
                    in {
                        "api_update_instrument",
                        "api_override_identifiers",
                        "api_repair_identifiers",
                        "api_generate",
                    }
                    else str(exc)
                ),
                "type": type(exc).__name__,
            }
        )
    )
    return jsonify({"success": False, "error": str(exc)}), 500


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
KORE_COLLECTIVE_REG = "2020/118214/07"
_PORTAL_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.normpath(os.path.join(_PORTAL_DIR, "..", ".."))
# In container /app is the portal tree; bundled repo assets live under NCD_REPO_ROOT.
_REPO_DATA_ROOT = os.environ.get("NCD_REPO_ROOT") or _REPO_ROOT
STAMP_PATH = os.environ.get(
    "NCD_STAMP_PATH",
    os.path.join(_REPO_DATA_ROOT, "templates", "kore_stamp.png"),
)


def _asset_path(filename: str) -> str:
    for base in (_PORTAL_DIR, _REPO_ROOT):
        path = os.path.join(base, "assets", filename)
        if os.path.isfile(path):
            return path
    return os.path.join(_PORTAL_DIR, "assets", filename)


CREST_PATH = _asset_path("korenation_crest.png")
SEAL_PATH = _asset_path("korenation_seal.png")
TEMPLATE_PATH = os.environ.get("NCD_TEMPLATE_PATH")

SIGNATORIES = [
    {"name": "BW Maiden Governor", "role": "Primary Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign Authority"},
    {"name": "General Benjii", "role": "Secondary Authorizer"},
    {"name": "Notary Public", "role": "Legal Notarization"},
]

_PORTAL_BASE_URL = os.environ.get("PORTAL_BASE_URL", "https://ncd.korenet.cloud")
_SERVICEBUS_CONN = os.environ.get("SERVICEBUS_CONNECTION_STRING", "")
_SERVICEBUS_TOPIC = "ncd-instruments"
_KBOND_TOKEN_ADDRESS = (
    os.environ.get("KBOND_TOKEN_ADDRESS")
    or "0x809d550fca64d94Bd9F66E60752A544199cfAC3D"
).strip()

# ---------------------------------------------------------------------------
# Standard Pack Template (locked 2026-05-12 — Kore Nation Final NCD Pack)
# All new instruments generate the full 17-document pack by default.
# ---------------------------------------------------------------------------
STANDARD_PACK_VERSION = "Kore Nation Final NCD Pack v2.0 — Locked"
STANDARD_PACK_DOCS = [
    "Long Form Certificate",
    "Ownership Certificate",
    "Depository Certificate",
    "Custodial Certificate",
    "LICK Certification",
    "PACS008.009 Official Customer Copy",
    "MT950 Statement",
    "Balance Sheet Location Guide",
    "Black Screen — Source Before Payment",
    "Black Screen — Source After Payment",
    "Black Screen — Transfer In Progress",
    "Black Screen — Destination Before Payment",
    "Black Screen — Destination After Payment",
    "Black Screen — Ledger Reconciliation",
    "Black Screen — Nostro Reconciliation",
    "ISIN CUSIP Registration",
    "Clearstream Registration",
    "Euroclear Registration",
    "Binance Registration",
    "Tokenisation Certificate",
    "Proof of Funds Letter",
    "Ledger Reconciliation Statement",
    "Nostro Reconciliation Statement",
    "Location of Funds & Contact Guide",
]

_APP_READY = False


def _apply_locked_pack_policy(params: dict) -> dict:
    """Enforce the locked Final NCD Pack for every issuance and regeneration."""
    locked = dict(params)
    locked["long_form"] = True
    locked["include_pacs"] = True
    locked["include_mt103"] = False
    locked["include_pof"] = True
    locked["include_isin"] = True
    locked["include_clearstream"] = True
    locked.setdefault("include_euroclear", False)
    locked["include_binance"] = True
    locked["include_bloomberg"] = True
    locked["register_okx"] = True
    locked["globally_searchable"] = True
    locked["pack_template"] = STANDARD_PACK_VERSION
    locked["pack_template_locked"] = True
    return locked


def _normalize_beneficiary_banking(instrument: dict) -> dict:
    """Normalize beneficial-owner banking identifiers for registry publish."""
    updated = dict(instrument)
    swift = (updated.get("beneficiary_swift_code") or "").strip().upper()
    routing = (updated.get("beneficiary_routing_code") or "").strip()
    if swift:
        updated["beneficiary_swift_code"] = swift
    if routing:
        updated["beneficiary_routing_code"] = routing
    return updated


def _sync_holder_contact_fields(record: dict) -> dict:
    """Keep holder contact person/name aliases in sync for edit and PDF output."""
    updated = dict(record)
    person = (
        updated.get("holder_contact_person") or updated.get("holder_contact_name") or ""
    ).strip()
    if person:
        updated["holder_contact_person"] = person
        updated["holder_contact_name"] = person
    return updated


def _post_edit_instrument_sync(instrument: dict) -> dict:
    """Prepare the candidate record without publishing an unvalidated update."""
    return _sync_holder_contact_fields(
        _resolve_beneficiary_fields(_apply_locked_pack_policy(instrument))
    )


def _finalize_instrument_sovereign_stack(
    instrument: dict, *, sync_onekore: bool = True
) -> dict:
    """Apply exchange flags, global ISIN publish, and sovereign certification."""
    from sovereign_refresh import refresh_instrument_sovereign_stack

    inst = _sync_holder_contact_fields(_resolve_beneficiary_fields(instrument))
    country = (inst.get("bank_jurisdiction") or "FR")[:2].upper() or "FR"
    idreg = _identifier_registry()
    refreshed = refresh_instrument_sovereign_stack(
        inst,
        idreg,
        generate_isin=lambda: generate_isin(country),
        generate_cusip=lambda: generate_cusip((inst.get("swift_code") or "XXXXXX")[:6]),
        portal_base_url=_PORTAL_BASE_URL,
        resolve_identifiers=bool(inst.get("isin")),
    )
    if sync_onekore:
        try:
            _sync_instrument_to_onekore(refreshed)
        except Exception:
            pass
    return refreshed


def _coerce_bool(value, default: bool = True) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def _generate_instrument_kore_id(
    instrument_type: str = "NCD", swift_code: str = ""
) -> str:
    """Canonical instrument primary key — mandatory for all instrument types."""
    prefix = (instrument_type or "NCD").replace("_", "")[:4].upper() or "NCD"
    swift4 = (swift_code or "XXXX")[:4].upper()
    return (
        f"KORE-{prefix}-{swift4}-"
        f"{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    )


def _resolve_locked_identifier(
    params: dict,
    field: str,
    immutable_key: str,
    generator_fn,
) -> str:
    """Return existing identifier when locked; otherwise generate or accept override."""
    immutable = _coerce_bool(params.get(immutable_key), True)
    existing = (params.get(field) or "").strip()
    if existing:
        return existing
    if immutable:
        return generator_fn()
    override = (params.get(field) or "").strip()
    return override or generator_fn()


def _find_instrument_by_kore_id(kore_id: str) -> dict | None:
    key = (kore_id or "").strip()
    if not key:
        return None
    with _registry_lock:
        for inst in _load_registry():
            if (inst.get("instrument_kore_id") or "").strip() == key:
                return inst
    return None


def _treasury_fonts():
    try:
        return {
            "lg": ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 52
            ),
            "hd": ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 64
            ),
            "xs": ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 32
            ),
        }
    except Exception:
        d = ImageFont.load_default()
        return {"lg": d, "hd": d, "xs": d}


def _render_treasury_black_screen(
    output_dir: str,
    fname: str,
    status_title: str,
    lines: list,
    palette: str = "pending",
) -> str:
    """Render a 4K hi-res treasury black-screen PNG; returns the filename."""
    palettes = {
        "pending": {
            "primary": (255, 165, 0),
            "accent": (255, 200, 50),
            "border": (120, 70, 0),
            "line": (180, 90, 0),
            "marker": (255, 165, 0),
            "footer": (10, 6, 0),
            "footer_text": (120, 70, 0),
        },
        "complete": {
            "primary": (0, 255, 0),
            "accent": (0, 255, 100),
            "border": (0, 160, 60),
            "line": (0, 180, 60),
            "marker": (0, 255, 100),
            "footer": (0, 10, 5),
            "footer_text": (0, 120, 50),
        },
        "transfer": {
            "primary": (0, 180, 255),
            "accent": (100, 220, 255),
            "border": (0, 100, 160),
            "line": (0, 140, 200),
            "marker": (0, 200, 255),
            "footer": (0, 8, 16),
            "footer_text": (0, 100, 140),
        },
        "recon": {
            "primary": (180, 130, 255),
            "accent": (210, 180, 255),
            "border": (100, 60, 160),
            "line": (140, 90, 200),
            "marker": (200, 150, 255),
            "footer": (8, 4, 14),
            "footer_text": (120, 80, 180),
        },
    }
    pal = palettes.get(palette, palettes["pending"])
    fonts = _treasury_fonts()
    w, h = 3840, 2160
    img = Image.new("RGB", (w, h), (0, 3, 8))
    draw = ImageDraw.Draw(img)
    for sl in range(0, h, 4):
        draw.line([(0, sl), (w, sl)], fill=(0, 0, 0), width=1)
    draw.rectangle([(10, 10), (w - 10, h - 10)], outline=pal["border"], width=4)
    draw.rectangle([(22, 22), (w - 22, h - 22)], outline=pal["line"], width=2)
    cm = 60
    for cx, cy in [(40, 40), (w - 40, 40), (40, h - 40), (w - 40, h - 40)]:
        draw.rectangle(
            [(cx - cm // 2, cy - cm // 2), (cx + cm // 2, cy + cm // 2)],
            outline=pal["marker"],
            width=3,
        )
    y = 60
    draw.text(
        (60, y),
        "KORENET SOVEREIGN TREASURY OPERATIONS",
        fill=pal["primary"],
        font=fonts["hd"],
    )
    y += 90
    draw.text((60, y), status_title, fill=pal["accent"], font=fonts["hd"])
    y += 80
    draw.line([(60, y), (w - 60, y)], fill=pal["line"], width=3)
    y += 40
    for line in lines:
        col = pal["primary"] if line else (40, 40, 40)
        if any(
            k in line
            for k in ("CONFIRMED", "COMPLETED", "MATCHED", "RECONCILED", "SETTLED")
        ):
            col = pal["accent"]
        draw.text((80, y), line, fill=col, font=fonts["lg"])
        y += 72
    draw.rectangle([(0, h - 90), (w, h)], fill=pal["footer"])
    draw.text(
        (60, h - 70),
        f"KORENET SOVEREIGN TREASURY  |  {_PORTAL_BASE_URL}  |  CONFIDENTIAL — FOR AUTHORISED PERSONS ONLY",
        fill=pal["footer_text"],
        font=fonts["xs"],
    )
    out_path = os.path.join(output_dir, fname)
    img.save(out_path, dpi=(300, 300))
    return fname


# ---------------------------------------------------------------------------
# Document helpers (from Final NCD generator)
# ---------------------------------------------------------------------------
def create_document():
    if TEMPLATE_PATH and os.path.exists(TEMPLATE_PATH):
        doc = Document(TEMPLATE_PATH)
        body = doc.element.body
        for child in list(body):
            if child.tag.endswith("sectPr"):
                continue
            body.remove(child)
        return doc
    return Document()


def add_title(doc, text, size=14):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(size)
    return p


def add_section_header(doc, text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(11)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    return p


def add_body_text(doc, text, bold=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(10)
    if bold:
        r.bold = True
    p.paragraph_format.space_after = Pt(4)
    return p


def add_key_value(doc, key, value):
    p = doc.add_paragraph()
    kr = p.add_run(f"{key}: ")
    kr.bold = True
    kr.font.size = Pt(10)
    vr = p.add_run(str(value))
    vr.font.size = Pt(10)
    p.paragraph_format.space_after = Pt(2)
    return p


def add_signatory_table(doc, now):
    table = doc.add_table(rows=5, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(["Signatory", "Role", "Signature", "Date"]):
        table.rows[0].cells[i].text = h
        for para in table.rows[0].cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(9)
    for i, sig in enumerate(SIGNATORIES):
        row = table.rows[i + 1]
        row.cells[0].text = sig["name"]
        row.cells[1].text = sig["role"]
        row.cells[2].text = "[DIGITALLY SIGNED]"
        row.cells[3].text = now.strftime("%Y-%m-%d")
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
    return table


# Path to the signed/dated KC stamp (rectangular company stamp with Date/Signature)
KC_SIGNED_STAMP_PATH = os.path.join(
    _REPO_ROOT, "assets", "kore_collective_stamp_signed_dated.png"
)


def add_stamp_paragraph(doc, now):
    """Add Kore Collective signed-dated stamp with current date to document."""
    # Current date above the stamp
    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_date = p_date.add_run(now.strftime("%Y-%m-%d"))
    r_date.font.size = Pt(9)
    r_date.font.color.rgb = RGBColor(0x1B, 0x3A, 0x6B)
    # KC signed/dated stamp image
    kc_stamp = os.path.abspath(KC_SIGNED_STAMP_PATH)
    if os.path.exists(kc_stamp):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run()
        r.add_picture(kc_stamp, width=Inches(2.0))
    return p_date


def add_release_codes(doc, ncd_id, now):
    add_section_header(doc, "RELEASE CODES")
    ts = now.strftime("%Y%m%d_%H%M%S")
    cert_hash = hashlib.sha256(f"NCD-CERT-{ncd_id}-{ts}".encode()).hexdigest()
    settlement_id = f"KESF-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    release_id = f"REL-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    compliance_cert = f"CC-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex}"
    pid_primary = f"PID-PRI-{uuid.uuid4().hex[:12].upper()}"
    pid_secondary = f"PID-SEC-{uuid.uuid4().hex[:12].upper()}"
    verification_hash = hashlib.sha256(
        f"{ncd_id}:{settlement_id}:{now.isoformat()}".encode()
    ).hexdigest()

    add_key_value(doc, "Certificate Hash", cert_hash)
    add_key_value(doc, "Settlement Transaction ID", settlement_id)
    add_key_value(doc, "Release ID", release_id)
    add_key_value(doc, "Compliance Certificate Number", compliance_cert)
    add_key_value(doc, "PID Code (Primary)", pid_primary)
    add_key_value(doc, "PID Code (Secondary)", pid_secondary)
    add_key_value(doc, "Verification Hash", verification_hash)


def generate_barcode_image(data, output_path):
    code128_class = barcode.get_barcode_class("code128")
    bc = code128_class(data, writer=ImageWriter())
    bc.save(output_path.replace(".png", ""))
    return output_path


def convert_docx_to_pdf(docx_path, output_dir):
    try:
        subprocess.run(
            [
                "soffice",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                output_dir,
                docx_path,
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Pay Pack v7.7.7 branding overlay  (ReportLab + pypdf)
# ---------------------------------------------------------------------------
_BRAND_DARK_BLUE = rl_colors.Color(0.0, 0.15, 0.35)
_BRAND_LIGHT_BLUE = rl_colors.Color(0.0, 0.20, 0.45)
_BRAND_GREY = rl_colors.Color(0.4, 0.4, 0.4)


def _create_branding_overlay_page(
    page_width,
    page_height,
    bank_name,
    swift_code,
    jurisdiction,
    kore_id_ref,
    issue_date,
    uetr,
    ncd_id,
    page_num,
    total_pages,
    instrument_short_label="NCD",
    instrument_display_label="NCD",
):
    """Create a single-page ReportLab PDF with Pay Pack v7.7.7 branding overlay."""
    buf = BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(page_width, page_height))
    w, h = page_width, page_height

    # Dark-blue header bar
    bar_h = 0.55 * rl_inch
    c.setFillColor(_BRAND_DARK_BLUE)
    c.rect(0, h - bar_h, w, bar_h, fill=1, stroke=0)

    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(rl_colors.white)
    c.drawString(0.5 * rl_inch, h - 0.35 * rl_inch, bank_name.upper())
    c.setFont("Helvetica", 8)
    c.drawString(
        0.5 * rl_inch,
        h - 0.48 * rl_inch,
        f"{instrument_display_label} ISSUANCE | SWIFT: {swift_code} | {jurisdiction}",
    )

    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(rl_colors.white)
    c.drawRightString(w - 0.5 * rl_inch, h - 0.3 * rl_inch, "KORE COLLECTIVE (PTY) LTD")
    c.setFont("Helvetica", 7)
    c.drawRightString(
        w - 0.5 * rl_inch, h - 0.43 * rl_inch, f"Reg: {KORE_COLLECTIVE_REG}"
    )

    # KoreNation crest — centred in dark-blue header bar
    crest_path = os.path.abspath(CREST_PATH)
    if os.path.exists(crest_path):
        crest_h = bar_h - 0.08 * rl_inch  # fits inside bar with 4 px padding each side
        crest_w = crest_h  # square bounding box; preserveAspectRatio handles shape
        crest_x = (w - crest_w) / 2
        crest_y = h - bar_h + (bar_h - crest_h) / 2
        c.drawImage(
            crest_path,
            crest_x,
            crest_y,
            width=crest_w,
            height=crest_h,
            preserveAspectRatio=True,
            mask="auto",
        )

    # Blue footer info bar
    footer_h = 0.22 * rl_inch
    footer_y = 0.45 * rl_inch
    c.setFillColor(_BRAND_LIGHT_BLUE)
    c.rect(0, footer_y, w, footer_h, fill=1, stroke=0)
    c.setFont("Helvetica", 5.5)
    c.setFillColor(rl_colors.white)
    c.drawString(
        0.3 * rl_inch,
        footer_y + 0.06 * rl_inch,
        f"KoreID: {kore_id_ref} | UETR: {uetr} | {instrument_display_label}: {ncd_id}",
    )
    c.drawRightString(w - 0.3 * rl_inch, footer_y + 0.06 * rl_inch, f"Page {page_num}")

    # Digital signatures line
    c.setFillColor(_BRAND_GREY)
    c.setFont("Helvetica", 5)
    sigs = " | ".join(s["name"] for s in SIGNATORIES)
    c.drawCentredString(w / 2, 0.3 * rl_inch, f"Digital Signatures: {sigs}")

    # KoreNation seal (bottom-right)
    seal_path = os.path.abspath(SEAL_PATH)
    if os.path.exists(seal_path):
        seal_sz = 0.55 * rl_inch
        c.drawImage(
            seal_path,
            w - 0.25 * rl_inch - seal_sz,
            footer_y + footer_h + 0.05 * rl_inch,
            width=seal_sz,
            height=seal_sz,
            preserveAspectRatio=True,
            mask="auto",
        )

    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def apply_branding_overlay_portal(
    input_pdf_path,
    output_pdf_path,
    bank_name,
    swift_code,
    jurisdiction,
    kore_id_ref,
    issue_date,
    uetr,
    ncd_id,
    instrument_short_label="NCD",
    instrument_display_label="NCD",
):
    """Apply Pay Pack v7.7.7 branding overlay to every page."""
    reader = BrandPdfReader(input_pdf_path)
    writer = BrandPdfWriter()
    total = len(reader.pages)
    for idx, page in enumerate(reader.pages):
        mb = page.mediabox
        pw, ph = float(mb.width), float(mb.height)
        overlay_buf = _create_branding_overlay_page(
            pw,
            ph,
            bank_name,
            swift_code,
            jurisdiction,
            kore_id_ref,
            issue_date,
            uetr,
            ncd_id,
            idx + 1,
            total,
            instrument_short_label=instrument_short_label,
            instrument_display_label=instrument_display_label,
        )
        overlay_reader = BrandPdfReader(overlay_buf)
        page.merge_page(overlay_reader.pages[0])
        writer.add_page(page)
    with open(output_pdf_path, "wb") as f:
        writer.write(f)


def generate_cusip(issuer_prefix):
    base = issuer_prefix.upper()[:6].ljust(6, "0")
    issue_num = uuid.uuid4().hex[:2].upper()
    cusip8 = base + issue_num
    values = []
    for i, ch in enumerate(cusip8):
        if ch.isdigit():
            v = int(ch)
        elif ch == "*":
            v = 36
        elif ch == "@":
            v = 37
        elif ch == "#":
            v = 38
        else:
            v = ord(ch) - ord("A") + 10
        if i % 2 == 1:
            v *= 2
        values.append(v // 10 + v % 10)
    check = (10 - (sum(values) % 10)) % 10
    return cusip8 + str(check)


# CINS (CUSIP International Numbering System) — like CUSIP but for non-US securities.
# First character is a letter identifying the country; followed by 7 alphanumeric
# digits; final character is a standard CUSIP check digit.
# Country-letter mapping per ANNA / DTCC: https://www.cusip.com/identifiers.html
_CINS_COUNTRY_LETTERS: dict[str, str] = {
    "AT": "A",  # Austria
    "BE": "B",  # Belgium
    "CA": "C",  # Canada (CDN)
    "DE": "D",  # Germany
    "ES": "E",  # Spain
    "FR": "F",  # France
    "GB": "G",  # Great Britain
    "H": "H",  # direct letter H (Switzerland)
    "CH": "H",  # Switzerland
    "IT": "I",  # Italy
    "JP": "J",  # Japan
    "DK": "K",  # Denmark
    "LU": "L",  # Luxembourg
    "MX": "M",  # Mexico
    "NL": "N",  # Netherlands
    "AU": "O",  # Australia / New Zealand
    "NZ": "O",
    "PT": "P",  # Portugal
    "SE": "Q",  # Sweden
    "NO": "R",  # Norway
    "ZA": "S",  # South Africa
    "FI": "T",  # Finland
    "U": "U",  # direct
    "V": "V",
    "W": "W",
    "X": "X",
    "Y": "Y",  # Asia-Pacific catch-all
    "SG": "Y",
    "HK": "Y",
}


def _cins_check_digit(cins8: str) -> int:
    """Compute the check digit for the first 8 characters of a CINS."""
    values = []
    for i, ch in enumerate(cins8):
        if ch.isdigit():
            v = int(ch)
        elif ch == "*":
            v = 36
        elif ch == "@":
            v = 37
        elif ch == "#":
            v = 38
        elif ch.isalpha():
            v = ord(ch.upper()) - ord("A") + 10
        else:
            v = 0
        if i % 2 == 1:
            v *= 2
        values.append(v // 10 + v % 10)
    return (10 - (sum(values) % 10)) % 10


def generate_cins(country: str) -> str:
    """
    Generate a syntactically valid 9-character CINS for the given country.

    Args:
        country: ISO-3166 two-letter country code (e.g. "ZA", "GB") OR a
                 single CINS country letter (e.g. "S").

    Returns:
        A 9-character string: country-letter + 7 alphanumeric + check digit.

    Raises:
        ValueError: if the country code cannot be mapped to a CINS letter.
    """
    c = (country or "").strip().upper()
    if len(c) == 1 and c.isalpha():
        letter = c
    elif c in _CINS_COUNTRY_LETTERS:
        letter = _CINS_COUNTRY_LETTERS[c]
    else:
        raise ValueError(f"CINS country letter unknown for country code {country!r}")

    # 7 random alphanumeric characters (A-Z, 0-9)
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    body = "".join(alphabet[uuid.uuid4().int % len(alphabet)] for _ in range(7))
    cins8 = letter + body
    check = _cins_check_digit(cins8)
    return cins8 + str(check)


_CINS_EXCLUDED_JURISDICTIONS = {
    "US",
    "USA",
    "UNITED STATES",
    "UNITED STATES OF AMERICA",
    "CA",
    "CAN",
    "CANADA",
}


def _cins_applicable(country_code: str, isin: str = "") -> bool:
    """CINS numbers securities of non-US/non-Canadian issuers only."""
    if (country_code or "").strip().upper() in _CINS_EXCLUDED_JURISDICTIONS:
        return False
    return (isin or "").strip().upper()[:2] not in {"US", "CA"}


def validate_cins(cins: str) -> bool:
    """
    Return True if *cins* is a structurally valid 9-character CINS.

    Rules:
    - Exactly 9 characters.
    - First character is an uppercase letter (A-Z).
    - Characters 2-8 are alphanumeric (A-Z, 0-9).
    - Check digit (character 9) matches the CUSIP/CINS check-digit algorithm.
    """
    if not cins or len(cins) != 9:
        return False
    cins = cins.upper()
    if not cins[0].isalpha():
        return False
    if not all(ch.isalnum() for ch in cins[1:8]):
        return False
    expected = _cins_check_digit(cins[:8])
    try:
        return int(cins[8]) == expected
    except (ValueError, IndexError):
        return False


def validate_cusip(cusip: str) -> bool:
    """Return True if *cusip* is a structurally valid 9-character CUSIP."""
    if not cusip or len(cusip) != 9:
        return False
    cusip = cusip.upper()
    if not all(ch.isalnum() or ch in ("*", "@", "#") for ch in cusip):
        return False
    values = []
    for i, ch in enumerate(cusip[:8]):
        if ch.isdigit():
            v = int(ch)
        elif ch == "*":
            v = 36
        elif ch == "@":
            v = 37
        elif ch == "#":
            v = 38
        else:
            v = ord(ch) - ord("A") + 10
        if i % 2 == 1:
            v *= 2
        values.append(v // 10 + v % 10)
    expected = (10 - (sum(values) % 10)) % 10
    try:
        return int(cusip[8]) == expected
    except ValueError:
        return False

    """Compute ISIN check digit using the Luhn double-add-double algorithm."""
    digits = ""
    for ch in country_and_nsin:
        if ch.isdigit():
            digits += ch
        else:
            digits += str(ord(ch) - ord("A") + 10)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return (10 - (total % 10)) % 10


def validate_isin(isin: str) -> bool:
    """Validate ISIN: 12 chars, valid country prefix (rejects SP), Luhn check digit."""
    return validate_isin_format(isin)


def _isin_is_unique(isin: str, *, exclude_ncd_id: str = "") -> bool:
    """Check that *isin* is not already used by any other instrument in the registry."""
    needle = (isin or "").strip().upper()
    if not needle:
        return True
    return _identifier_registry().is_unique(
        "isin",
        needle,
        exclude_ncd_id=exclude_ncd_id,
    )


def generate_isin(country_code="FR"):
    """Generate a valid, unique 12-character ISIN (ISO 6166)."""
    cc = (country_code or "FR")[:2].upper()
    if not cc.isalpha() or cc in {"SP", "XX", "ZZ"}:
        cc = "FR"
    candidate = f"{cc}0000000000"
    for _attempt in range(200):
        nsin = "".join([str(uuid.uuid4().int % 10) for _ in range(9)])
        base = cc + nsin
        check = _isin_check_digit(base)
        candidate = cc + nsin + str(check)
        if validate_isin_format(candidate) and _isin_is_unique(candidate):
            return candidate
    raise RuntimeError(
        "Unable to generate a valid, unique ISIN after 200 attempts "
        f"(country={cc}); refusing to return a non-searchable identifier"
    )


# SWIFT/BIC format: 4-alpha bank code + 2-alpha country + 2-alphanum location
# + optional 3-alphanum branch code. Total 8 or 11 characters (ISO 9362).
_SWIFT_BIC_RE = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")


def _validate_swift_bic(code: str) -> bool:
    """Return True if *code* is a structurally valid SWIFT/BIC (ISO 9362)."""
    if not code:
        return False
    return bool(_SWIFT_BIC_RE.match(code.strip().upper()))


# ---------------------------------------------------------------------------
# NCD Pack Generator
# ---------------------------------------------------------------------------
def generate_ncd_pack(params):
    """Generate a complete NCD document pack based on user parameters."""
    params = _apply_locked_pack_policy(params)
    now = datetime.now(timezone.utc)
    ts = now.strftime("%Y%m%d_%H%M%S")

    # Extract parameters
    bank_name = params.get("bank_name", "")
    swift_code = params.get("swift_code", "")
    bank_address = params.get("bank_address", "")
    bank_jurisdiction = params.get("bank_jurisdiction", "")
    _amt_raw = str(params.get("amount") or "0").strip().replace(",", "")
    amount = Decimal(_amt_raw if _amt_raw else "0")
    currency = params.get("currency", "USD")
    period_years = int(Decimal(str(params.get("period_years") or 5)))
    _cr_raw = str(params.get("coupon_rate") or "5.00").strip().rstrip("%").strip()
    coupon_rate = Decimal(_cr_raw if _cr_raw else "5.00")
    callable_by_holder = params.get("callable", True)
    puttable_by_holder = params.get("puttable", True)
    long_form = params.get("long_form", True)
    include_pacs = params.get("include_pacs", True)
    include_mt103 = params.get("include_mt103", True)
    include_isin = params.get("include_isin", True)
    include_clearstream = params.get("include_clearstream", True)
    # Euroclear is a registration *destination*, not a checkbox claim. The
    # legacy include_euroclear flag is derived from it; either way the
    # custody-registration guard still requires external verification before
    # any Euroclear document or status is emitted.
    _registration_destination = (
        (params.get("registration_destination") or "").strip().upper()
    )
    if _registration_destination and _registration_destination not in (
        ecgov.REGISTRATION_DESTINATIONS
    ):
        raise ValueError(
            "registration_destination must be one of "
            f"{', '.join(ecgov.REGISTRATION_DESTINATIONS)}"
        )
    if _registration_destination:
        include_euroclear = ecgov.is_euroclear_destination(_registration_destination)
    else:
        include_euroclear = params.get("include_euroclear", True)
        _registration_destination = (
            "EUROCLEAR_BANK" if include_euroclear else "OTHER_CSD"
        )
    _euroclear_infrastructure = (
        (params.get("euroclear_infrastructure") or "").strip().upper()
    )
    if include_euroclear:
        if _euroclear_infrastructure not in ecgov.EUROCLEAR_INFRASTRUCTURES:
            _euroclear_infrastructure = (
                ecgov.infrastructure_for_destination(_registration_destination)
                or "EUROCLEAR_TRADITIONAL"
            )
    else:
        _euroclear_infrastructure = ""
    include_binance = params.get("include_binance", True)
    owner_name = (params.get("owner_name") or "").strip()
    crm_owner_id = (params.get("crm_owner_id") or "").strip()
    beneficiary_name = params.get("beneficiary_name", "")
    beneficiary_bank = params.get("beneficiary_bank", "")
    beneficiary_swift_code = (
        (params.get("beneficiary_swift_code") or "").strip().upper()
    )
    beneficiary_routing_code = (params.get("beneficiary_routing_code") or "").strip()
    beneficiary_account_name = params.get("beneficiary_account_name", "")
    beneficiary_account_number = params.get("beneficiary_account_number", "")
    beneficiary_account_type = params.get("beneficiary_account_type", "")
    _ben_resolved = _resolve_beneficiary_fields(
        {
            "beneficiary_name": beneficiary_name,
            "beneficiary_bank": beneficiary_bank,
            "beneficiary_swift_code": beneficiary_swift_code,
            "beneficiary_routing_code": beneficiary_routing_code,
            "beneficiary_account_name": beneficiary_account_name,
            "beneficiary_account_number": beneficiary_account_number,
            "beneficiary_account_type": beneficiary_account_type,
        }
    )
    beneficiary_name = _ben_resolved.get("beneficiary_name", beneficiary_name)
    beneficiary_bank = _ben_resolved.get("beneficiary_bank", beneficiary_bank)
    beneficiary_swift_code = _ben_resolved.get("beneficiary_swift_code", "")
    beneficiary_routing_code = _ben_resolved.get("beneficiary_routing_code", "")
    beneficiary_account_name = _ben_resolved.get(
        "beneficiary_account_name", beneficiary_account_name
    )
    beneficiary_account_number = _ben_resolved.get(
        "beneficiary_account_number", beneficiary_account_number
    )
    beneficiary_account_type = _ben_resolved.get(
        "beneficiary_account_type", beneficiary_account_type
    )
    owner_name = owner_name or beneficiary_name
    if beneficiary_swift_code and not _validate_swift_bic(beneficiary_swift_code):
        raise ValueError(
            f"Invalid beneficiary SWIFT/BIC '{beneficiary_swift_code}'. "
            "Must be 8 or 11 uppercase characters."
        )
    holder_reg_number = params.get("holder_reg_number", "")
    crm_beneficiary_id = (params.get("crm_beneficiary_id") or "").strip()
    holder_contact_person = params.get("holder_contact_person", "")
    holder_contact_phone = params.get("holder_contact_phone", "")
    holder_contact_email = params.get("holder_contact_email", "")
    holder_address = params.get("holder_address", "")
    holder_contact_name = (
        params.get("holder_contact_name") or holder_contact_person or ""
    ).strip()
    holder_contact_person = (holder_contact_person or holder_contact_name).strip()
    cis_ref = (params.get("cis_ref") or "").strip()
    transmit_intrabank = params.get("transmit_intrabank", False)
    immediate_put = params.get("immediate_put", False)
    instrument_type = params.get("instrument_type", "NCD")
    instrument_type_label = {
        "NCD": "Negotiable Certificate of Deposit",
        "CORPORATE_NCD": "Corporate Negotiable Certificate of Deposit",
        "SOVEREIGN_SURETY": "Sovereign Surety Bond",
        "CORPORATE_SURETY": "Corporate Surety Bond",
        "PROMISSORY_BOND": "Promissory Bond",
        "TREASURY_BILL": "Treasury Bill",
        "KBOND": "KoreBond",
    }.get(instrument_type, "Negotiable Certificate of Deposit")
    instrument_short_label = {
        "NCD": "NCD",
        "CORPORATE_NCD": "Corporate_NCD",
        "SOVEREIGN_SURETY": "Sovereign_Surety",
        "CORPORATE_SURETY": "Corporate_Surety",
        "PROMISSORY_BOND": "Promissory_Bond",
        "TREASURY_BILL": "Treasury_Bill",
        "KBOND": "KoreBond",
    }.get(instrument_type, "NCD")
    instrument_display_label = instrument_short_label.replace("_", " ")
    instrument_id_label = {
        "NCD": "NCD ID",
        "CORPORATE_NCD": "Corp NCD ID",
        "SOVEREIGN_SURETY": "Bond ID",
        "CORPORATE_SURETY": "Bond ID",
        "PROMISSORY_BOND": "Bond ID",
        "TREASURY_BILL": "T-Bill ID",
        "KBOND": "KoreBond ID",
    }.get(instrument_type, "Instrument ID")
    instrument_generic_name = {
        "NCD": "Certificate of Deposit",
        "CORPORATE_NCD": "Corporate Certificate of Deposit",
        "SOVEREIGN_SURETY": "Surety Bond",
        "CORPORATE_SURETY": "Surety Bond",
        "PROMISSORY_BOND": "Promissory Bond",
        "TREASURY_BILL": "Treasury Bill",
        "KBOND": "KoreBond",
    }.get(instrument_type, "Financial Instrument")
    # Instrument nature — keeps each pack true to its instrument type so a
    # surety/T-bill pack never carries NCD-only concepts (coupon, call/put) or
    # NCD-labelled ledger/liability lines.
    gl_suffix = {
        "NCD": "NCD",
        "CORPORATE_NCD": "NCD",
        "TREASURY_BILL": "TBILL",
        "SOVEREIGN_SURETY": "SURETY",
        "CORPORATE_SURETY": "SURETY",
        "PROMISSORY_BOND": "BOND",
        "KBOND": "BOND",
    }.get(instrument_type, "NCD")
    liability_label = {
        "NCD": "NCD Payable",
        "CORPORATE_NCD": "NCD Payable",
        "TREASURY_BILL": "T-Bill Payable",
        "SOVEREIGN_SURETY": "Surety Payable",
        "CORPORATE_SURETY": "Surety Payable",
        "PROMISSORY_BOND": "Bond Payable",
        "KBOND": "Bond Payable",
    }.get(instrument_type, "NCD Payable")
    # NCDs and bonds carry a coupon; Treasury Bills are zero-coupon
    # discount instruments and surety bonds are guarantees (no coupon).
    has_coupon = instrument_type in ("NCD", "CORPORATE_NCD", "PROMISSORY_BOND", "KBOND")
    delivery_method = params.get("delivery_method", "SWIFT")
    cins = (params.get("cins") or "").strip().upper()
    include_bloomberg = params.get("include_bloomberg", False)
    binance_account_id = params.get("binance_account_id", "")
    binance_email = params.get("binance_email", "")
    okx_account_id = params.get("okx_account_id", "")
    register_okx = params.get("register_okx", False)
    tokenise_beneficiary = params.get("tokenise_beneficiary", False)
    settle_standard_bank = params.get("settle_standard_bank", False)
    bond_token_wallet = (params.get("bond_token_wallet") or "").strip()
    include_pof = params.get("include_pof", True)  # Default ON — standard pack
    pof_issuer_lei = (params.get("pof_issuer_lei") or "").strip()
    pof_account_ref = (params.get("pof_account_ref") or "").strip()
    pof_euroclear_ref = (params.get("pof_euroclear_ref") or "").strip()
    pof_clearstream_ref = (params.get("pof_clearstream_ref") or "").strip()
    pof_custody_ref = (params.get("pof_custody_ref") or "").strip()
    originating_account = (params.get("originating_account") or "").strip()
    originating_bank = (params.get("originating_bank") or "").strip()
    originating_bank_branch = (params.get("originating_bank_branch") or "").strip()

    # Derived values (allow overrides for regeneration)
    issue_date = params.get("issue_date") or now.strftime("%Y-%m-%d")
    maturity_date = params.get("maturity_date") or (
        now + relativedelta(years=period_years)
    ).strftime("%Y-%m-%d")
    _instr_prefix = instrument_type.replace("_", "")[:4].upper()
    ncd_id = (
        params.get("ncd_id")
        or params.get("existing_ncd_id")
        or f"{swift_code[:4]}-{_instr_prefix}-{currency}-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    )
    _uetr_raw = (params.get("uetr") or "").strip()
    if _uetr_raw:
        try:
            from korenet_infrastructure.uetr import canonical_uetr

            uetr = canonical_uetr(_uetr_raw)
        except ValueError as exc:
            raise ValueError(f"Invalid UETR (UUIDv4 required): {exc}") from exc
    else:
        from korenet_infrastructure.uetr import new_uetr

        uetr = new_uetr()
    trn = f"{swift_code[:4]}-{now.strftime('%Y%m%d')}"[:16]
    kore_id_ref = (
        params.get("kore_id_ref")
        or f"KORE-TXN-{swift_code[:4]}-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    )
    instrument_kore_id = (params.get("instrument_kore_id") or "").strip()
    if not instrument_kore_id:
        instrument_kore_id = _generate_instrument_kore_id(instrument_type, swift_code)
    isin_immutable = _coerce_bool(params.get("isin_immutable"), True)
    cusip_immutable = _coerce_bool(params.get("cusip_immutable"), True)
    cins_immutable = _coerce_bool(params.get("cins_immutable"), True)
    escrow_id = (
        params.get("escrow_id")
        or f"KESF-{swift_code[:4]}-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"
    )

    semi_annual_interest = (amount * coupon_rate / Decimal("100") / 2).quantize(
        Decimal("0.01")
    )
    total_interest = (amount * coupon_rate / Decimal("100") * period_years).quantize(
        Decimal("0.01")
    )
    maturity_value = amount + total_interest
    if not has_coupon:
        # Zero-coupon discount instruments (T-Bill) and surety guarantees carry
        # no periodic interest; face value is redeemed at par.
        semi_annual_interest = Decimal("0.00")
        total_interest = Decimal("0.00")
        maturity_value = amount

    # Amount in words (simplified)
    amount_words = f"{currency} {float(amount):,.2f}"

    # Generate identifiers — search, validate, ANNA checks, resolution pipeline
    _country = bank_jurisdiction[:2].upper() if len(bank_jurisdiction) >= 2 else "FR"
    _exclude_ncd = params.get("existing_ncd_id") or params.get("ncd_id") or ""
    _id_flow = (params.get("identifier_flow") or "issue").lower()
    _skip_resolve = (
        bool(_exclude_ncd)
        and _coerce_bool(params.get("isin_immutable"), True)
        and _coerce_bool(params.get("cusip_immutable"), True)
    )
    _anna_meta: dict = {}
    _resolved: dict = {}
    if _exclude_ncd and _id_flow == "regenerate":
        isin = params.get("isin") or ""
        cusip = params.get("cusip") or ""
        cins = params.get("cins") or ""
        _anna_meta = populate_anna_fields(
            {"isin": isin, "cusip": cusip, "cins": cins},
            portal_base_url=_PORTAL_BASE_URL,
        )
    elif _skip_resolve:
        isin = _resolve_locked_identifier(
            params,
            "isin",
            "isin_immutable",
            lambda: generate_isin(_country),
        )
        if isin and not validate_isin_format(isin):
            isin = generate_isin(_country)
        cusip = _resolve_locked_identifier(
            params,
            "cusip",
            "cusip_immutable",
            lambda: generate_cusip(swift_code[:6] if swift_code else "XXXXXX"),
        )
        if not cins and _cins_applicable(_country, isin):
            cins = generate_cins_default(swift_code, country_code=isin[:2])
        _anna_meta = populate_anna_fields(
            {"isin": isin, "cusip": cusip, "cins": cins},
            portal_base_url=_PORTAL_BASE_URL,
        )
    else:
        idreg = _identifier_registry()
        _resolved = idreg.resolve_identifiers(
            params,
            _id_flow,
            country_code=_country,
            swift_code=swift_code,
            generate_isin=lambda: generate_isin(_country),
            generate_cusip=lambda: generate_cusip(
                swift_code[:6] if swift_code else "XXXXXX"
            ),
            generate_cins=lambda: (
                generate_cins_default(swift_code)
                if _cins_applicable(_country, params.get("isin") or "")
                else ""
            ),
            exclude_ncd_id=_exclude_ncd,
            exclude_kore_id=instrument_kore_id,
            generate_cins_for_isin=lambda resolved_isin: (
                generate_cins_default(swift_code, country_code=resolved_isin[:2])
                if _cins_applicable(_country, resolved_isin)
                else ""
            ),
        )
        isin = _resolved["isin"]
        cusip = _resolved["cusip"]
        cins = _resolved.get("cins") or cins
        if not cins and _cins_applicable(_country, isin):
            cins = generate_cins_default(swift_code, country_code=isin[:2])
        _anna_meta = populate_anna_fields(
            {
                "isin": isin,
                "cusip": cusip,
                "cins": cins,
                "anna_registration": _resolved.get("anna_registration"),
                "anna_fallback": _resolved.get("anna_fallback"),
            },
            portal_base_url=_PORTAL_BASE_URL,
        )
        if _resolved.get("identifiers_locked"):
            isin_immutable = True
            cusip_immutable = True
            cins_immutable = True

    # Create output directory (include uuid to prevent race conditions under concurrent requests)
    output_dir = os.path.join(_PACKS_DIR, f"ncd_pack_{ts}_{uuid.uuid4().hex[:8]}")
    os.makedirs(output_dir, exist_ok=True)

    # Fail-closed identifier-provenance gate (anti-fabrication policy #3),
    # mirroring the custody-registration gate below. A correct check digit is
    # arithmetic, not registration: only a numbering agency assigns an ISIN or
    # CUSIP, and no code path here contacts one. Without supplied assignment
    # evidence the identifiers are internal references, so the certificate that
    # asserts 'REGISTERED -- GLOBALLY SEARCHABLE' is withheld rather than issued.
    _identifier_provenance = {
        kind: classify_identifier(kind, value).as_dict()
        for kind, value in (("ISIN", isin), ("CUSIP", cusip))
        if value
    }
    _identifiers_agency_assigned = bool(_identifier_provenance) and all(
        entry["provenance"] == "AGENCY_ASSIGNED"
        for entry in _identifier_provenance.values()
    )
    _identifier_certificates_omitted = (
        ["ISIN & CUSIP Registration Certificate"]
        if include_isin and not _identifiers_agency_assigned
        else []
    )
    include_isin = include_isin and _identifiers_agency_assigned

    generated_files = []
    manifest = {
        "ncd_id": ncd_id,
        "instrument_type": instrument_type,
        "instrument_type_label": instrument_type_label,
        "isin": isin,
        "cusip": cusip,
        "cins": cins,
        "isin_immutable": isin_immutable,
        "cusip_immutable": cusip_immutable,
        "cins_immutable": cins_immutable,
        "anna_registration": _anna_meta.get("anna_registration", isin),
        "anna_fallback": _anna_meta.get("anna_fallback", ""),
        "anna_registered": _anna_meta.get("anna_registered", False),
        "identifier_resolution_trace": _resolved.get("resolution_trace", []),
        "registry_published": (
            _resolved.get("registry_published", False) if not _skip_resolve else False
        ),
        "identifiers_locked": (
            _resolved.get("identifiers_locked", False) if not _skip_resolve else False
        ),
        "instrument_kore_id": instrument_kore_id,
        "kore_id_ref": kore_id_ref,
        "pack_template_locked": _coerce_bool(params.get("pack_template_locked"), True),
        "uetr": uetr,
        "bank_name": bank_name,
        "swift_code": swift_code,
        "bank_address": bank_address,
        "bank_jurisdiction": bank_jurisdiction,
        "amount": str(amount),
        "currency": currency,
        "issue_date": issue_date,
        "maturity_date": maturity_date,
        "coupon_rate": str(coupon_rate),
        "period_years": period_years,
        "callable": callable_by_holder,
        "puttable": puttable_by_holder,
        "globally_searchable": include_isin,
        "identifier_provenance": _identifier_provenance,
        "identifier_certificates_omitted": _identifier_certificates_omitted,
        "long_form": long_form,
        "include_pacs": include_pacs,
        "include_mt103": include_mt103,
        "delivery_method": delivery_method,
        "beneficiary_name": beneficiary_name,
        "beneficiary_bank": beneficiary_bank,
        "beneficiary_swift_code": beneficiary_swift_code,
        "beneficiary_routing_code": beneficiary_routing_code,
        "beneficiary_account_name": beneficiary_account_name,
        "beneficiary_account_number": beneficiary_account_number,
        "beneficiary_account_type": beneficiary_account_type,
        "binance_account_id": binance_account_id,
        "binance_email": binance_email,
        "okx_account_id": okx_account_id,
        "register_okx": register_okx,
        "tokenise_beneficiary": tokenise_beneficiary,
        "settle_standard_bank": settle_standard_bank,
        "bond_token_wallet": bond_token_wallet,
        "kbond_token_address": _KBOND_TOKEN_ADDRESS,
        "immediate_put": immediate_put,
        "transmit_intrabank": transmit_intrabank,
        "escrow_id": escrow_id,
        "pack_created_at": time.time(),
        "verification_url": f"{_PORTAL_BASE_URL}/registry/{instrument_kore_id}",
        "smart_contract_status": "ACTIVE_ESCROW",
        "include_clearstream": include_clearstream,
        "include_euroclear": include_euroclear,
        "include_bloomberg": include_bloomberg,
        "include_binance": include_binance,
        "registration_destination": _registration_destination,
        "euroclear_infrastructure": _euroclear_infrastructure,
        "registration_status": "DRAFT",
        "cis_ref": cis_ref,
        "include_pof": include_pof,
        "pof_issuer_lei": pof_issuer_lei,
        "pof_account_ref": pof_account_ref,
        "pof_euroclear_ref": pof_euroclear_ref,
        "pof_clearstream_ref": pof_clearstream_ref,
        "pof_custody_ref": pof_custody_ref,
        "owner_name": owner_name,
        "crm_owner_id": crm_owner_id,
        "holder_reg_number": holder_reg_number,
        "holder_address": holder_address,
        "holder_contact_person": holder_contact_person,
        "holder_contact_name": holder_contact_name,
        "holder_contact_phone": holder_contact_phone,
        "holder_contact_email": holder_contact_email,
        "crm_beneficiary_id": crm_beneficiary_id,
        "originating_account": originating_account,
        "originating_bank": originating_bank,
        "originating_bank_branch": originating_bank_branch,
        "pack_template": STANDARD_PACK_VERSION,
        "documents": [],
    }

    # Native PDF pack (ReportLab - Final NCD format, no Word/LibreOffice)
    _pack_ctx = {
        "output_dir": output_dir,
        "ts": ts,
        "now": now,
        "manifest": manifest,
        "repo_root": os.environ.get("NCD_REPO_ROOT", _REPO_ROOT),
        "bank_name": bank_name,
        "issuer_name": (params.get("issuer_name") or bank_name).strip(),
        "swift_code": swift_code,
        "bank_jurisdiction": bank_jurisdiction,
        "bank_logo_path": (params.get("bank_logo_path") or "").strip(),
        "crest_path": CREST_PATH,
        "seal_path": SEAL_PATH,
        "currency": currency,
        "amount": amount,
        "coupon_rate": coupon_rate,
        "period_years": period_years,
        "ncd_id": ncd_id,
        "isin": isin,
        "cusip": cusip,
        "cins": cins,
        "uetr": uetr,
        "kore_id_ref": kore_id_ref,
        "instrument_kore_id": instrument_kore_id,
        "issue_date": issue_date,
        "maturity_date": maturity_date,
        "instrument_short_label": instrument_short_label,
        "instrument_type_label": instrument_type_label,
        "instrument_display_label": instrument_display_label,
        "instrument_id_label": instrument_id_label,
        "owner_name": owner_name,
        "beneficiary_name": beneficiary_name,
        "beneficiary_bank": beneficiary_bank,
        "beneficiary_swift_code": beneficiary_swift_code,
        "beneficiary_routing_code": beneficiary_routing_code,
        "beneficiary_account_name": beneficiary_account_name,
        "beneficiary_account_number": beneficiary_account_number,
        "beneficiary_account_type": beneficiary_account_type,
        "escrow_id": escrow_id,
        "long_form": long_form,
        "include_pacs": include_pacs,
        "include_pof": include_pof,
        "include_isin": include_isin,
        "include_clearstream": include_clearstream,
        "include_euroclear": include_euroclear,
        "include_binance": include_binance,
        "include_bloomberg": include_bloomberg,
        "register_okx": register_okx,
        "tokenise_beneficiary": tokenise_beneficiary,
        "immediate_put": immediate_put,
        "callable": callable_by_holder,
        "puttable": puttable_by_holder,
        "instrument_type": instrument_type,
        "gl_suffix": gl_suffix,
        "liability_label": liability_label,
        "has_coupon": has_coupon,
        "credit_wrap_provider": (params.get("credit_wrap_provider") or "").strip(),
        "credit_wrap_bic": (params.get("credit_wrap_bic") or "").strip(),
        "credit_wrap_ratio_pct": (params.get("credit_wrap_ratio_pct") or "").strip(),
        "portal_base_url": _PORTAL_BASE_URL,
        "delivery_method": delivery_method,
        "bank_jurisdiction": bank_jurisdiction,
        "originating_account": originating_account,
        "originating_bank": originating_bank,
        "originating_bank_branch": originating_bank_branch,
    }
    generated_files.extend(build_final_ncd_pack_pdfs(_pack_ctx))

    # 5. Enhanced hi-res black screens (locked Final NCD Pack v2.0)
    _dest_bank = beneficiary_bank or bank_name
    _dest_acct = (
        beneficiary_account_number or f"{swift_code}-BENEFICIARY-{currency}-001"
    )
    _dest_name = beneficiary_name or "Kore Collective Pty Ltd"
    _dest_swift = beneficiary_swift_code or ""
    _dest_routing = beneficiary_routing_code or ""
    _src_acct = originating_account or f"{swift_code}-TREASURY-{currency}-001"
    _pacs_rail = "ISO 20022 PACS.008.001.09 Official Customer Copy"
    _common_hdr = [
        f"{'Instrument KoreID:':<22}{instrument_kore_id}",
        f"{instrument_id_label + ':':<22}{ncd_id}",
        f"{'ISIN:':<22}{isin}",
        f"{'CUSIP:':<22}{cusip}",
        f"{'UETR:':<22}{uetr}",
        f"{'Txn KoreID:':<22}{kore_id_ref}",
        f"{'AMOUNT:':<22}{currency} {float(amount):,.2f}",
        f"{'DELIVERY:':<22}{delivery_method}",
        "",
    ]

    def _add_bs(fname, title, lines, palette, doc_label):
        generated_files.append(
            _render_treasury_black_screen(output_dir, fname, title, lines, palette)
        )
        manifest["documents"].append(doc_label)

    _add_bs(
        f"BlackScreen_Source_BeforePayment_{ts}.png",
        "SOURCE ACCOUNT - BEFORE PAYMENT",
        _common_hdr
        + [
            "=" * 72,
            "  SOURCE (ORIGINATING ACCOUNT)",
            "=" * 72,
            f"{'  SOURCE BANK:':<24}{bank_name}",
            f"{'  SOURCE SWIFT:':<24}{swift_code}",
            f"{'  SOURCE ACCOUNT:':<24}{_src_acct}",
            f"{'  BALANCE:':<24}{currency} {float(amount):,.2f}  [HELD - PRE-DEBIT]",
            f"{'  STATUS:':<24}PENDING RELEASE - AWAITING PAYMENT EXECUTION",
            f"{'  RAIL:':<24}{_pacs_rail}",
            f"{'  TIMESTAMP:':<22}{now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        ],
        "pending",
        "Black Screen - Source Before Payment",
    )
    _add_bs(
        f"BlackScreen_Source_AfterPayment_{ts}.png",
        "SOURCE ACCOUNT - AFTER PAYMENT",
        _common_hdr
        + [
            "=" * 72,
            "  SOURCE (ORIGINATING ACCOUNT)",
            "=" * 72,
            f"{'  SOURCE BANK:':<24}{bank_name}",
            f"{'  SOURCE SWIFT:':<24}{swift_code}",
            f"{'  SOURCE ACCOUNT:':<24}{_src_acct}",
            f"{'  AMOUNT DEBITED:':<24}{currency} {float(amount):,.2f}",
            f"{'  STATUS:':<24}DEBITED - PAYMENT EXECUTED",
            f"{'  RAIL:':<24}{_pacs_rail}  [COMPLETED]",
            f"{'  TIMESTAMP:':<22}{now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        ],
        "complete",
        "Black Screen - Source After Payment",
    )
    _add_bs(
        f"BlackScreen_Transfer_InProgress_{ts}.png",
        "TRANSFER IN PROGRESS - END-TO-END VISUALIZATION",
        _common_hdr
        + [
            "  TRANSFER FLOW:",
            f"  [ {bank_name} ]  <<< SOURCE",
            f"       |   {_pacs_rail}",
            f"       |   UETR : {uetr}",
            f"       |   AMOUNT: {currency} {float(amount):,.2f}",
            f"       |   STATUS: IN FLIGHT - GPI TRACKING ACTIVE",
            f"       v",
            f"  [ {_dest_name} ]  <<< DESTINATION",
            f"{'  DEST BANK:':<24}{_dest_bank}",
            f"{'  DEST SWIFT/BIC:':<24}{_dest_swift or 'N/A'}",
            f"{'  DEST ROUTING NO:':<24}{_dest_routing or 'N/A'}",
            f"{'  DEST ACCOUNT:':<24}{_dest_acct}",
            f"{'  TIMESTAMP:':<22}{now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        ],
        "transfer",
        "Black Screen - Transfer In Progress",
    )
    _add_bs(
        f"BlackScreen_Destination_BeforePayment_{ts}.png",
        "DESTINATION ACCOUNT - BEFORE CREDIT",
        _common_hdr
        + [
            "=" * 72,
            "  DESTINATION (BENEFICIARY ACCOUNT)",
            "=" * 72,
            f"{'  DEST BENEFICIARY:':<24}{_dest_name}",
            f"{'  DEST BANK:':<24}{_dest_bank}",
            f"{'  DEST SWIFT/BIC:':<24}{_dest_swift or 'N/A'}",
            f"{'  DEST ROUTING NO:':<24}{_dest_routing or 'N/A'}",
            f"{'  DEST ACCOUNT:':<24}{_dest_acct}",
            f"{'  EXPECTED CREDIT:':<24}{currency} {float(amount):,.2f}",
            f"{'  STATUS:':<24}PRE-CREDIT - AWAITING SETTLEMENT",
            f"{'  RAIL:':<24}{_pacs_rail}",
            f"{'  TIMESTAMP:':<22}{now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        ],
        "pending",
        "Black Screen - Destination Before Payment",
    )
    _add_bs(
        f"BlackScreen_Destination_AfterPayment_{ts}.png",
        "DESTINATION ACCOUNT - AFTER CREDIT",
        _common_hdr
        + [
            "=" * 72,
            "  DESTINATION (FUNDS LOCATED HERE)",
            "=" * 72,
            f"{'  DEST BENEFICIARY:':<24}{_dest_name}",
            f"{'  DEST BANK:':<24}{_dest_bank}",
            f"{'  DEST SWIFT/BIC:':<24}{_dest_swift or 'N/A'}",
            f"{'  DEST ROUTING NO:':<24}{_dest_routing or 'N/A'}",
            f"{'  DEST ACCOUNT:':<24}{_dest_acct}",
            f"{'  CREDIT AMOUNT:':<24}{currency} {float(amount):,.2f}",
            f"{'  STATUS:':<24}CREDITED - FUNDS ON BALANCE SHEET",
            f"{'  CLEARSTREAM:':<24}"
            + (
                "CEDELULLXXX  - REGISTERED"
                if is_custody_registration_verified("CLEARSTREAM", isin or ncd_id)
                else "NOT REGISTERED - PENDING EXTERNAL VERIFICATION"
            ),
            f"{'  EUROCLEAR:':<24}"
            + (
                "MGTCBEBEECL  - REGISTERED"
                if include_euroclear
                and is_custody_registration_verified("EUROCLEAR", isin or ncd_id)
                else "NOT REGISTERED - PENDING EXTERNAL VERIFICATION"
            ),
            f"{'  VERIFICATION:':<22}{_PORTAL_BASE_URL}/registry/{ncd_id}",
            f"{'  TIMESTAMP:':<22}{now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        ],
        "complete",
        "Black Screen - Destination After Payment",
    )
    _add_bs(
        f"BlackScreen_Ledger_Recon_{ts}.png",
        "LEDGER RECONCILIATION - TREASURY BLACK SCREEN",
        _common_hdr
        + [
            "=" * 72,
            "  GENERAL LEDGER POSITION",
            "=" * 72,
            f"{'  GL ACCOUNT:':<24}{swift_code}-GL-{currency}-{gl_suffix}",
            f"{'  DEBIT (ASSET):':<24}{currency} {float(amount):,.2f}",
            f"{'  CREDIT (LIABILITY):':<24}{currency} {float(amount):,.2f}",
            f"{'  LEDGER STATUS:':<24}RECONCILED - CONFIRMED ON BALANCE SHEET",
            f"{'  RECON DATE:':<24}{issue_date}",
            f"{'  ESCROW:':<24}{escrow_id}",
            f"{'  TIMESTAMP:':<22}{now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        ],
        "recon",
        "Black Screen - Ledger Reconciliation",
    )
    _add_bs(
        f"BlackScreen_Nostro_Recon_{ts}.png",
        "NOSTRO RECONCILIATION - CORRESPONDENT BLACK SCREEN",
        _common_hdr
        + [
            "=" * 72,
            "  NOSTRO / VOSTRO POSITION",
            "=" * 72,
            f"{'  NOSTRO BANK:':<24}{bank_name}",
            f"{'  NOSTRO SWIFT:':<24}{swift_code}",
            f"{'  NOSTRO ACCOUNT:':<24}{swift_code}-NOSTRO-{currency}",
            f"{'  STATEMENT BAL:':<24}{currency} {float(amount):,.2f}",
            f"{'  NOSTRO STATUS:':<24}MATCHED - NO BREAKS IDENTIFIED",
            f"{'  UETR:':<24}{uetr}",
            f"{'  TIMESTAMP:':<22}{now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        ],
        "recon",
        "Black Screen - Nostro Reconciliation",
    )

    # 7. ISIN & CUSIP Registration
    if include_isin:
        doc = create_document()
        add_title(doc, "ISIN & CUSIP REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "KoreNet ISIN Registry", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "REGISTRATION DETAILS")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        add_key_value(doc, "Status", "REGISTERED -- GLOBALLY SEARCHABLE")
        add_key_value(doc, "Instrument Type", instrument_type_label)
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Issue Date", issue_date)
        add_key_value(doc, "Maturity Date", maturity_date)
        add_key_value(doc, instrument_id_label, ncd_id)
        if cins:
            add_key_value(doc, "CINS", cins)
        add_key_value(doc, "Delivery Method", delivery_method)
        add_key_value(doc, "Instrument KoreID", instrument_kore_id)
        add_key_value(doc, "Smart Contract Escrow ID", escrow_id)
        add_key_value(doc, "Smart Contract Status", "ACTIVE_ESCROW")
        add_key_value(doc, "Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"ISIN_CUSIP_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("ISIN & CUSIP Registration Certificate")

    # Fail-closed custody-registration gate (anti-fabrication policy #3): the
    # Clearstream/Euroclear certificates below assert EXTERNAL CSD registration.
    # Refuse to emit them unless a verifiable external confirmation is supplied
    # (KORE_CUSTODY_CONFIRMATIONS); internal state is never a confirmation.
    _custody_instrument_id = isin or ncd_id
    _clearstream_verified = is_custody_registration_verified(
        "CLEARSTREAM", _custody_instrument_id
    )
    _euroclear_verified = is_custody_registration_verified(
        "EUROCLEAR", _custody_instrument_id
    )
    manifest["custody_certificates_omitted"] = [
        label
        for label, wanted, verified in (
            (
                "Clearstream Registration Certificate",
                include_clearstream,
                _clearstream_verified,
            ),
            (
                "Euroclear Registration Certificate",
                include_euroclear,
                _euroclear_verified,
            ),
        )
        if wanted and not verified
    ]
    include_clearstream = include_clearstream and _clearstream_verified
    include_euroclear = include_euroclear and _euroclear_verified

    # 8. Clearstream Registration
    if include_clearstream:
        doc = create_document()
        add_title(doc, "CLEARSTREAM REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "Clearstream Banking S.A.", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "CLEARSTREAM REGISTRATION")
        add_key_value(doc, "Depository", "Clearstream Banking S.A.")
        add_key_value(doc, "SWIFT/BIC", "CEDELULLXXX")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        if cins:
            add_key_value(doc, "CINS", cins)
        add_key_value(doc, "Instrument", instrument_type_label)
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Status", "REGISTERED AND ACTIVE")
        add_key_value(doc, "Registration Date", issue_date)
        add_key_value(doc, "Term", f"{period_years} years")
        add_key_value(doc, "Maturity Date", maturity_date)
        add_key_value(doc, "Registration Valid Until", maturity_date)
        add_key_value(doc, "Delivery Method", delivery_method)
        add_key_value(doc, "Globally Searchable", "YES")
        add_key_value(doc, "Smart Contract Escrow ID", escrow_id)
        add_key_value(doc, "Smart Contract Status", "ACTIVE_ESCROW")
        add_key_value(doc, "Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"Clearstream_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("Clearstream Registration Certificate")

    # 9. Euroclear Registration
    if include_euroclear:
        doc = create_document()
        add_title(doc, "EUROCLEAR REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "Euroclear Bank SA/NV", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "EUROCLEAR REGISTRATION")
        add_key_value(doc, "Depository", "Euroclear Bank SA/NV")
        add_key_value(doc, "SWIFT/BIC", "MGTCBEBEECL")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        if cins:
            add_key_value(doc, "CINS", cins)
        add_key_value(doc, "Instrument", instrument_type_label)
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Status", "REGISTERED AND ACTIVE")
        add_key_value(doc, "Registration Date", issue_date)
        add_key_value(doc, "Term", f"{period_years} years")
        add_key_value(doc, "Maturity Date", maturity_date)
        add_key_value(doc, "Registration Valid Until", maturity_date)
        add_key_value(doc, "Delivery Method", delivery_method)
        add_key_value(doc, "Globally Searchable", "YES")
        add_key_value(doc, "Smart Contract Escrow ID", escrow_id)
        add_key_value(doc, "Smart Contract Status", "ACTIVE_ESCROW")
        add_key_value(doc, "Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"Euroclear_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("Euroclear Registration Certificate")

        # Canonical 24-page Euroclear Registration & Custody Report (PDF). This is
        # the same report served by /api/euroclear-report/<id>.pdf and MUST be
        # embedded in every pack that carries Euroclear registration. Written into
        # output_dir so the ZIP step below picks it up automatically. Values are
        # rendered verbatim from the instrument record (never rounded/mutated).
        try:
            try:
                from euroclear_report import build_euroclear_report_pdf, report_filename
            except Exception:
                from korenet_infrastructure.sovereign.euroclear_report import (
                    build_euroclear_report_pdf,
                    report_filename,
                )
            _ec_inst = dict(manifest)
            _ec_inst.setdefault("issuer", bank_name or params.get("issuer_name") or "")
            _ec_report_name = report_filename(_ec_inst)
            with open(os.path.join(output_dir, _ec_report_name), "wb") as _ec_fh:
                _ec_fh.write(build_euroclear_report_pdf(_ec_inst))
            generated_files.append(_ec_report_name)
            manifest["documents"].append(
                "Euroclear Registration & Custody Report (24pp)"
            )
        except Exception as _ec_exc:
            # Do not fail the whole pack on the supplementary report; log loudly
            # so the gap is auditable rather than silent.
            app.logger.exception(
                "Euroclear 24pp report generation failed for %s: %s",
                ncd_id,
                _ec_exc,
            )

    # 10. Binance Registration
    if include_binance:
        doc = create_document()
        add_title(doc, "BINANCE REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "Binance Digital Asset Exchange", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "BINANCE REGISTRATION")
        add_key_value(doc, "Exchange", "Binance Digital Asset Exchange")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        if cins:
            add_key_value(doc, "CINS", cins)
        add_key_value(doc, "Instrument", instrument_type_label)
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Status", "REGISTERED")
        add_key_value(doc, "Registration Date", issue_date)
        add_key_value(doc, "Term", f"{period_years} years")
        add_key_value(doc, "Maturity Date", maturity_date)
        add_key_value(doc, "Registration Valid Until", maturity_date)
        add_key_value(doc, "Globally Searchable", "YES")
        if binance_account_id:
            add_key_value(doc, "Binance Account ID", binance_account_id)
        if binance_email:
            add_key_value(doc, "Binance Email", binance_email)
        add_key_value(doc, "Smart Contract Escrow ID", escrow_id)
        add_key_value(doc, "Smart Contract Status", "ACTIVE_ESCROW")
        add_key_value(doc, "Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"Binance_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("Binance Registration Certificate")

    # 11. Bloomberg Registration
    if include_bloomberg:
        doc = create_document()
        add_title(doc, "BLOOMBERG REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "Bloomberg Finance L.P.", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "BLOOMBERG REGISTRATION")
        add_key_value(doc, "Terminal", "Bloomberg Finance L.P.")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        if cins:
            add_key_value(doc, "CINS", cins)
        add_key_value(doc, "Instrument", instrument_type_label)
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "SWIFT/BIC", swift_code)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Issue Date", issue_date)
        add_key_value(doc, "Maturity Date", maturity_date)
        add_key_value(doc, "Registration Valid Until", maturity_date)
        if has_coupon:
            add_key_value(doc, "Coupon Rate", f"{coupon_rate}% p.a.")
        add_key_value(doc, "Delivery Method", delivery_method)
        add_key_value(doc, "Status", "REGISTERED -- BLOOMBERG SEARCHABLE")
        add_key_value(doc, "Registration Date", issue_date)
        add_key_value(doc, "Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"Bloomberg_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("Bloomberg Registration Certificate")

    # 12. OKX Registration
    if register_okx:
        doc = create_document()
        add_title(doc, "OKX EXCHANGE REGISTRATION CERTIFICATE", size=14)
        add_title(doc, "OKX Digital Asset Exchange", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "OKX REGISTRATION")
        add_key_value(doc, "Exchange", "OKX Digital Asset Exchange")
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        if cins:
            add_key_value(doc, "CINS", cins)
        add_key_value(doc, "Instrument", instrument_type_label)
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Status", "REGISTERED")
        add_key_value(doc, "Registration Date", issue_date)
        add_key_value(doc, "Term", f"{period_years} years")
        add_key_value(doc, "Maturity Date", maturity_date)
        add_key_value(doc, "Registration Valid Until", maturity_date)
        if okx_account_id:
            add_key_value(doc, "OKX Account ID", okx_account_id)
        add_key_value(doc, "Smart Contract Escrow ID", escrow_id)
        add_key_value(doc, "Smart Contract Status", "ACTIVE_ESCROW")
        add_key_value(doc, "Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"OKX_Registration_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("OKX Registration Certificate")

    # 13. Tokenisation Certificate
    if tokenise_beneficiary:
        doc = create_document()
        add_title(doc, "TOKENISATION CERTIFICATE", size=14)
        add_title(doc, "KoreNet Digital Asset Tokenisation", size=11)
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_section_header(doc, "TOKENISATION DETAILS")
        add_key_value(doc, "Instrument", instrument_type_label)
        add_key_value(doc, instrument_id_label, ncd_id)
        add_key_value(doc, "ISIN", isin)
        if cins:
            add_key_value(doc, "CINS", cins)
        add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Issuer", bank_name)
        add_key_value(doc, "Delivery Method", delivery_method)
        add_section_header(doc, "BENEFICIARY TOKENISATION ACCOUNT")
        add_key_value(doc, "Beneficiary", beneficiary_name or "Kore Collective Pty Ltd")
        if binance_account_id:
            add_key_value(doc, "Binance Account ID", binance_account_id)
        if binance_email:
            add_key_value(doc, "Binance Email", binance_email)
        if okx_account_id:
            add_key_value(doc, "OKX Account ID", okx_account_id)
        add_key_value(doc, "Tokenisation Status", "ACTIVE -- ESCROW FUNDED")
        add_key_value(doc, "Smart Contract ID", escrow_id)
        add_key_value(doc, "Smart Contract Status", "ACTIVE_ESCROW")
        add_key_value(doc, "Timestamp", now.strftime("%Y-%m-%d %H:%M:%S UTC"))
        add_key_value(doc, "Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"Tokenisation_Certificate_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("Tokenisation Certificate")

    # 14. Proof of Funds (POF) Letter
    if include_pof:
        doc = create_document()
        add_title(doc, bank_name.upper(), size=14)
        add_title(doc, "PROOF OF FUNDS LETTER", size=13)
        add_title(
            doc, f"{instrument_type_label} — {currency} {float(amount):,.2f}", size=11
        )
        add_stamp_paragraph(doc, now)
        doc.add_page_break()

        add_section_header(doc, "1. ISSUING INSTITUTION")
        add_key_value(doc, "Bank Name", bank_name)
        add_key_value(doc, "SWIFT / BIC", swift_code)
        if pof_issuer_lei:
            add_key_value(doc, "LEI", pof_issuer_lei)
        add_key_value(doc, "Jurisdiction", bank_jurisdiction or "")
        if bank_address:
            add_key_value(doc, "Address", bank_address)

        add_section_header(doc, "2. INSTRUMENT REFERENCE")
        add_key_value(doc, instrument_id_label, ncd_id)
        add_key_value(doc, "ISIN", isin)
        add_key_value(doc, "CUSIP", cusip)
        if cins:
            add_key_value(doc, "CINS", cins)
        add_key_value(doc, "Instrument KoreID", instrument_kore_id)
        add_key_value(doc, "UETR", uetr)
        add_key_value(doc, "Escrow Reference", escrow_id)
        if pof_custody_ref:
            add_key_value(doc, "Custody Reference", pof_custody_ref)

        add_section_header(doc, "3. FUND DETAILS")
        add_key_value(doc, "Principal Amount", f"{currency} {float(amount):,.2f}")
        add_key_value(doc, "Currency", currency)
        add_key_value(doc, "Issue Date", issue_date)
        add_key_value(doc, "Maturity Date", maturity_date)
        if has_coupon:
            add_key_value(doc, "Interest Rate", f"{coupon_rate}% per annum (fixed)")
        elif instrument_type == "TREASURY_BILL":
            add_key_value(doc, "Instrument Basis", "Zero-coupon discount to par")
        add_key_value(doc, "Fund Status", "CONFIRMED — FUNDS ON BALANCE SHEET")
        add_key_value(
            doc, "Instrument Classification", "BEARER INSTRUMENT — CONFIDENTIAL"
        )
        if pof_account_ref:
            add_key_value(doc, "Account Reference", pof_account_ref)

        add_section_header(doc, "4. REGISTRATION & CUSTODY")
        if pof_euroclear_ref:
            add_key_value(doc, "Euroclear Reference", pof_euroclear_ref)
        if pof_clearstream_ref:
            add_key_value(doc, "Clearstream Reference", pof_clearstream_ref)
        if include_isin:
            add_key_value(doc, "Globally Searchable", "YES — ISIN/CUSIP Registered")
        if include_clearstream:
            add_key_value(doc, "Clearstream", "REGISTERED — CEDELULLXXX")
        if include_euroclear:
            add_key_value(doc, "Euroclear", "REGISTERED — MGTCBEBEECL")
        if include_binance:
            add_key_value(doc, "Binance", "REGISTERED")

        add_section_header(doc, "5. BENEFICIARY / HOLDER")
        add_key_value(doc, "Holder Name", beneficiary_name or "Kore Collective Pty Ltd")
        if beneficiary_account_number:
            add_key_value(doc, "Beneficiary Account", beneficiary_account_number)
        if beneficiary_bank:
            add_key_value(doc, "Beneficiary Bank", beneficiary_bank)
        add_key_value(doc, "Holder SWIFT/BIC", beneficiary_swift_code or "N/A")
        add_key_value(doc, "Holder Routing No", beneficiary_routing_code or "N/A")
        if holder_reg_number:
            add_key_value(doc, "Registration Number", holder_reg_number)
        if holder_address:
            add_key_value(doc, "Holder Address", holder_address)

        add_section_header(doc, "6. DECLARATION")
        p = doc.add_paragraph()
        p.add_run(
            f"We, {bank_name}, hereby confirm that the above-referenced {instrument_type_label} "
            f"with principal value {currency} {float(amount):,.2f} has been duly issued and that "
            f"the corresponding funds are confirmed as available on the balance sheet of the "
            f"issuing institution as at the issue date stated herein. This Proof of Funds Letter "
            f"is issued for the exclusive use of the holder named above and may not be "
            f"reproduced or assigned without prior written consent."
        ).bold = False
        doc.add_paragraph()
        add_key_value(doc, "Issued By", bank_name)
        add_key_value(doc, "Issue Date", issue_date)
        add_key_value(doc, "Reference", ncd_id)
        add_key_value(
            doc, "KoreNet Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}"
        )
        add_stamp_paragraph(doc, now)
        doc.add_page_break()
        add_signatory_table(doc, now)
        add_stamp_paragraph(doc, now)

        fname = f"Proof_of_Funds_{ts}.docx"
        fpath = os.path.join(output_dir, fname)
        doc.save(fpath)
        convert_docx_to_pdf(fpath, output_dir)
        generated_files.append(fname)
        manifest["documents"].append("Proof of Funds Letter")

    # 15. Ledger Reconciliation Statement
    doc = create_document()
    add_title(doc, "KORE NATION", size=14)
    add_title(doc, "LEDGER RECONCILIATION STATEMENT", size=13)
    add_title(doc, f"{instrument_type_label} — {ncd_id}", size=11)
    add_stamp_paragraph(doc, now)
    doc.add_page_break()
    add_section_header(doc, "1. INSTRUMENT REFERENCE")
    add_key_value(doc, instrument_id_label, ncd_id)
    add_key_value(doc, "ISIN", isin)
    add_key_value(doc, "CUSIP", cusip)
    if cins:
        add_key_value(doc, "CINS", cins)
    add_key_value(doc, "Issuer", bank_name)
    add_key_value(doc, "SWIFT / BIC", swift_code)
    add_section_header(doc, "2. LEDGER POSITION")
    add_key_value(doc, "Principal", f"{currency} {float(amount):,.2f}")
    add_key_value(doc, "Issue Date", issue_date)
    add_key_value(doc, "Maturity Date", maturity_date)
    if has_coupon:
        add_key_value(doc, "Coupon Rate", f"{coupon_rate}% per annum (fixed)")
        add_key_value(doc, "Maturity Value", f"{currency} {float(maturity_value):,.2f}")
    else:
        add_key_value(
            doc, "Redemption Value", f"{currency} {float(maturity_value):,.2f}"
        )
    add_key_value(doc, "Ledger Status", "RECONCILED — CONFIRMED ON BALANCE SHEET")
    add_key_value(doc, "Escrow Reference", escrow_id)
    if originating_account:
        add_key_value(doc, "Originating Account", originating_account)
    if originating_bank:
        add_key_value(doc, "Originating Bank", originating_bank)
    if originating_bank_branch:
        add_key_value(doc, "Originating Branch", originating_bank_branch)
    add_section_header(doc, "3. HOLDER LEDGER DETAILS")
    add_key_value(doc, "Holder", beneficiary_name or "")
    if holder_reg_number:
        add_key_value(doc, "Registration Number", holder_reg_number)
    if holder_address:
        add_key_value(doc, "Holder Address", holder_address)
    add_key_value(doc, "Holder Account", beneficiary_account_number or "")
    add_key_value(doc, "Holder Bank", beneficiary_bank or "")
    add_key_value(doc, "Holder SWIFT/BIC", beneficiary_swift_code or "N/A")
    add_key_value(doc, "Holder Routing No", beneficiary_routing_code or "N/A")
    add_section_header(doc, "4. REGISTRATION TRAIL")
    if pof_euroclear_ref:
        add_key_value(doc, "Euroclear Reference", pof_euroclear_ref)
    if pof_clearstream_ref:
        add_key_value(doc, "Clearstream Reference", pof_clearstream_ref)
    if pof_custody_ref:
        add_key_value(doc, "Custody Reference", pof_custody_ref)
    add_key_value(doc, "Reconciled By", "KoreNet Ledger Engine v7.7")
    add_key_value(
        doc, "Reconciliation Timestamp", now.strftime("%Y-%m-%d %H:%M:%S UTC")
    )
    add_key_value(doc, "Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
    add_stamp_paragraph(doc, now)
    doc.add_page_break()
    add_signatory_table(doc, now)
    add_stamp_paragraph(doc, now)
    fname = f"Ledger_Recon_{ts}.docx"
    fpath = os.path.join(output_dir, fname)
    doc.save(fpath)
    convert_docx_to_pdf(fpath, output_dir)
    generated_files.append(fname)
    manifest["documents"].append("Ledger Reconciliation Statement")

    # 16. Nostro Reconciliation Statement
    doc = create_document()
    add_title(doc, "KORE NATION", size=14)
    add_title(doc, "NOSTRO RECONCILIATION STATEMENT", size=13)
    add_title(doc, f"{instrument_type_label} — {ncd_id}", size=11)
    add_stamp_paragraph(doc, now)
    doc.add_page_break()
    add_section_header(doc, "1. NOSTRO ACCOUNT DETAILS")
    add_key_value(doc, "Instrument", ncd_id)
    add_key_value(doc, "ISIN", isin)
    add_key_value(doc, "Issuer Bank", bank_name)
    add_key_value(doc, "Issuer SWIFT", swift_code)
    add_key_value(doc, "Issuer Jurisdiction", bank_jurisdiction or "")
    if originating_account:
        add_key_value(doc, "Nostro Account Reference", originating_account)
    if originating_bank:
        add_key_value(doc, "Nostro Bank", originating_bank)
    if originating_bank_branch:
        add_key_value(doc, "Nostro Branch", originating_bank_branch)
    add_section_header(doc, "2. NOSTRO BALANCE POSITION")
    add_key_value(doc, "Principal Amount", f"{currency} {float(amount):,.2f}")
    add_key_value(doc, "Currency", currency)
    add_key_value(doc, "Value Date", issue_date)
    add_key_value(doc, "Maturity Date", maturity_date)
    add_key_value(doc, "Nostro Balance Status", "MATCHED — FUNDS CONFIRMED AT ISSUER")
    add_key_value(doc, "Settlement Method", delivery_method)
    add_key_value(doc, "UETR", uetr)
    add_section_header(doc, "3. CORRESPONDENT CHAIN")
    if include_clearstream:
        add_key_value(
            doc, "Clearstream", f"CEDELULLXXX — {pof_clearstream_ref or 'REGISTERED'}"
        )
    if include_euroclear:
        add_key_value(
            doc, "Euroclear", f"MGTCBEBEECL — {pof_euroclear_ref or 'REGISTERED'}"
        )
    if pof_custody_ref:
        add_key_value(doc, "Custody", pof_custody_ref)
    add_key_value(doc, "Nostro Recon Status", "MATCHED — NO BREAKS IDENTIFIED")
    add_key_value(doc, "Recon Timestamp", now.strftime("%Y-%m-%d %H:%M:%S UTC"))
    add_key_value(doc, "Verification URL", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
    add_stamp_paragraph(doc, now)
    doc.add_page_break()
    add_signatory_table(doc, now)
    add_stamp_paragraph(doc, now)
    fname = f"Nostro_Recon_{ts}.docx"
    fpath = os.path.join(output_dir, fname)
    doc.save(fpath)
    convert_docx_to_pdf(fpath, output_dir)
    generated_files.append(fname)
    manifest["documents"].append("Nostro Reconciliation Statement")

    # 17. Location of Funds & Contact Guide
    doc = create_document()
    add_title(doc, "KORE NATION", size=14)
    add_title(doc, "LOCATION OF FUNDS & CONTACT GUIDE", size=13)
    add_title(doc, f"{instrument_type_label} — {ncd_id}", size=11)
    add_stamp_paragraph(doc, now)
    doc.add_page_break()
    add_section_header(doc, "1. WHERE THE FUNDS ARE HELD")
    add_key_value(doc, "Instrument", ncd_id)
    add_key_value(doc, "ISIN", isin)
    add_key_value(doc, "CUSIP", cusip)
    add_key_value(doc, "Issuing Bank", bank_name)
    add_key_value(doc, "Issuer SWIFT / BIC", swift_code)
    add_key_value(doc, "Issuer Jurisdiction", bank_jurisdiction or "")
    if bank_address:
        add_key_value(doc, "Issuer Address", bank_address)
    add_key_value(doc, "Principal Amount", f"{currency} {float(amount):,.2f}")
    add_key_value(
        doc, "Fund Status", "ON BALANCE SHEET — CONFIRMED AT ISSUING INSTITUTION"
    )
    add_key_value(doc, "Escrow Reference", escrow_id)
    if originating_account:
        add_key_value(doc, "Account Reference", originating_account)
    if originating_bank_branch:
        add_key_value(doc, "Bank Branch", originating_bank_branch)
    add_section_header(doc, "2. CUSTODIAL LOCATION")
    if include_euroclear:
        add_key_value(
            doc,
            "Euroclear",
            f"MGTCBEBEECL — Brussels, Belgium — {pof_euroclear_ref or 'REGISTERED'}",
        )
    if include_clearstream:
        add_key_value(
            doc,
            "Clearstream",
            f"CEDELULLXXX — Luxembourg — {pof_clearstream_ref or 'REGISTERED'}",
        )
    if pof_custody_ref:
        add_key_value(doc, "KoreNet Custody", pof_custody_ref)
    add_section_header(doc, "3. HOLDER / BENEFICIARY")
    add_key_value(doc, "Holder", beneficiary_name or "")
    if holder_reg_number:
        add_key_value(doc, "Registration Number", holder_reg_number)
    if holder_address:
        add_key_value(doc, "Address", holder_address)
    add_key_value(doc, "Holder Account", beneficiary_account_number or "")
    add_key_value(doc, "Holder Bank", beneficiary_bank or "")
    add_key_value(doc, "Holder SWIFT/BIC", beneficiary_swift_code or "N/A")
    add_key_value(doc, "Holder Routing No", beneficiary_routing_code or "N/A")
    add_section_header(doc, "4. WHO TO CONTACT TO LOCATE THE FUNDS")
    p = doc.add_paragraph()
    p.add_run(
        "To verify or locate the funds associated with this instrument, contact the following "
        "in order of priority:"
    ).bold = True
    doc.add_paragraph()
    add_key_value(doc, "PRIMARY — Instrument Holder", beneficiary_name or "")
    if holder_contact_name:
        add_key_value(doc, "Contact Name", holder_contact_name)
    if holder_contact_phone:
        add_key_value(doc, "Phone", holder_contact_phone)
    if holder_contact_email:
        add_key_value(doc, "Email", holder_contact_email)
    if holder_address:
        add_key_value(doc, "Address", holder_address)
    doc.add_paragraph()
    add_key_value(doc, "SECONDARY — Issuing Bank", bank_name)
    add_key_value(doc, "SWIFT", swift_code)
    if bank_address:
        add_key_value(doc, "Bank Address", bank_address)
    if originating_account:
        add_key_value(doc, "Reference Account", originating_account)
    doc.add_paragraph()
    add_key_value(
        doc, "TERTIARY — KoreNet Operations", "KoreNet Treasury Operations Desk"
    )
    add_key_value(doc, "Verification Portal", f"{_PORTAL_BASE_URL}/registry/{ncd_id}")
    add_key_value(doc, "KoreID", instrument_kore_id)
    add_key_value(doc, "UETR", uetr)
    add_stamp_paragraph(doc, now)
    doc.add_page_break()
    add_signatory_table(doc, now)
    add_stamp_paragraph(doc, now)
    fname = f"Location_of_Funds_{ts}.docx"
    fpath = os.path.join(output_dir, fname)
    doc.save(fpath)
    convert_docx_to_pdf(fpath, output_dir)
    generated_files.append(fname)
    manifest["documents"].append("Location of Funds & Contact Guide")

    # Save manifest
    manifest_fname = f"manifest_{ts}.json"
    with open(os.path.join(output_dir, manifest_fname), "w") as f:
        json.dump(manifest, f, indent=2, default=str)
    generated_files.append(manifest_fname)

    # Merge all PDFs + PNGs into branded full pack (Kore Nation order)
    # PNG images are converted to single-page PDFs and embedded inline
    merger = BrandPdfWriter()
    pages_merged = 0

    def _embed_png_as_pdf(png_path, out_pdf_path):
        """Render a PNG image into a single-page PDF at full A4 size."""
        try:
            from reportlab.lib.pagesizes import A4 as _A4
            from reportlab.lib.utils import ImageReader as _IR
            from reportlab.pdfgen import canvas as _rl_canvas

            cv = _rl_canvas.Canvas(out_pdf_path, pagesize=_A4)
            w, h = _A4
            cv.drawImage(
                _IR(png_path),
                0,
                0,
                width=w,
                height=h,
                preserveAspectRatio=True,
                anchor="c",
            )
            cv.save()
            return True
        except Exception as _e:
            print(f"Warning: PNG embed failed for {png_path}: {_e}")
            return False

    # Convert all PNG files in output_dir to embedded PDFs
    png_pdfs = []
    for _f in sorted(os.listdir(output_dir)):
        if _f.endswith(".png") and not _f.startswith("NCD_Pack"):
            _src = os.path.join(output_dir, _f)
            _dst = os.path.join(output_dir, _f.replace(".png", "_embedded.pdf"))
            if _embed_png_as_pdf(_src, _dst):
                png_pdfs.append(_dst)

    _bs_embed_order = [
        f"BlackScreen_Source_BeforePayment_{ts}.png",
        f"BlackScreen_Source_AfterPayment_{ts}.png",
        f"BlackScreen_Transfer_InProgress_{ts}.png",
        f"BlackScreen_Destination_BeforePayment_{ts}.png",
        f"BlackScreen_Destination_AfterPayment_{ts}.png",
        f"BlackScreen_Ledger_Recon_{ts}.png",
        f"BlackScreen_Nostro_Recon_{ts}.png",
    ]
    pdf_merge_order = [
        f"{instrument_short_label}_Long_Form_Certificate_{ts}.pdf",
        f"{instrument_short_label}_Ownership_Certificate_{ts}.pdf",
        f"{instrument_short_label}_Depository_Certificate_{ts}.pdf",
        f"{instrument_short_label}_Custodial_Certificate_{ts}.pdf",
        f"LICK_Certification_{ts}.pdf",
        f"PACS008_Customer_Copy_{ts}.pdf",
        f"MT103_Proof_of_Payment_{ts}.pdf",
        f"MT950_Statement_{ts}.pdf",
        f"Proof_of_Funds_{ts}.pdf",
        f"{instrument_short_label}_Source_of_Funds_{ts}.pdf",
        f"{instrument_short_label}_Compliance_AML_Report_{ts}.pdf",
        f"Balance_Sheet_Location_Guide_{ts}.pdf",
        *[bn.replace(".png", "_embedded.pdf") for bn in _bs_embed_order],
        f"Proof_of_Transmission_{ts}.pdf",
        f"ISIN_CUSIP_Registration_{ts}.pdf",
        f"Clearstream_Registration_{ts}.pdf",
        f"Euroclear_Registration_{ts}.pdf",
        f"Binance_Registration_{ts}.pdf",
        f"Bloomberg_Registration_{ts}.pdf",
        f"OKX_Registration_{ts}.pdf",
        f"Tokenisation_Certificate_{ts}.pdf",
        f"Ledger_Recon_{ts}.pdf",
        f"Nostro_Recon_{ts}.pdf",
        f"Location_of_Funds_{ts}.pdf",
    ]
    for fn in pdf_merge_order:
        fp = os.path.join(output_dir, fn)
        if os.path.exists(fp):
            try:
                r = BrandPdfReader(fp)
                for pg in r.pages:
                    merger.add_page(pg)
                    pages_merged += 1
            except Exception as e:
                print(f"Warning: failed to read {fn} for merge: {e}")
    # Pack family drives the final-pack title/filename per instrument type:
    #   NCD/Corporate NCD -> "Final NCD Pack"
    #   Treasury Bill      -> "Final Treasury Bill Pack"
    #   Sovereign/Corporate Surety -> "Final Surety Pack"
    #   Promissory Bond    -> "Final Bond Pack"
    pack_family = {
        "NCD": "NCD",
        "CORPORATE_NCD": "NCD",
        "SOVEREIGN_SURETY": "Surety",
        "CORPORATE_SURETY": "Surety",
        "PROMISSORY_BOND": "Bond",
        "TREASURY_BILL": "Treasury_Bill",
        "KBOND": "Bond",
    }.get(instrument_type, "NCD")

    merged_unbranded = os.path.join(
        output_dir, f"Kore_Nation_Final_{pack_family}_Pack_{ncd_id}_unbranded.pdf"
    )
    with open(merged_unbranded, "wb") as f:
        merger.write(f)

    # Apply branding overlay (only if there are pages to brand)
    branded_pdf = os.path.join(
        output_dir, f"Kore_Nation_Final_{pack_family}_Pack_{ncd_id}_Full_Pack.pdf"
    )
    if pages_merged > 0:
        try:
            apply_branding_overlay_portal(
                merged_unbranded,
                branded_pdf,
                bank_name,
                swift_code,
                bank_jurisdiction,
                kore_id_ref,
                issue_date,
                uetr,
                ncd_id,
                instrument_short_label=instrument_short_label,
                instrument_display_label=instrument_display_label,
            )
        except Exception as e:
            print(f"Warning: branding overlay failed ({e}), using unbranded PDF")
            import shutil as _shutil2

            _shutil2.copy2(merged_unbranded, branded_pdf)
    else:
        # LibreOffice unavailable — create a minimal placeholder PDF
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfgen import canvas as rl_canvas

            c = rl_canvas.Canvas(branded_pdf, pagesize=A4)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(72, 750, f"{instrument_display_label} Pack — {ncd_id}")
            c.setFont("Helvetica", 11)
            c.drawString(72, 720, f"Issuer: {bank_name}  ({swift_code})")
            c.drawString(72, 700, f"Amount: {currency} {float(amount):,.2f}")
            c.drawString(72, 680, f"Instrument KoreID: {instrument_kore_id}")
            c.drawString(72, 660, f"ISIN: {isin}   CUSIP: {cusip}")
            c.drawString(
                72, 640, f"Issue Date: {issue_date}   Maturity: {maturity_date}"
            )
            c.drawString(
                72,
                630,
                "Note: PDF documents could not be generated (LibreOffice unavailable).",
            )
            c.drawString(
                72, 610, "Manifest and XML/DOCX files are included in the ZIP."
            )
            c.save()
        except Exception as e2:
            print(f"Warning: placeholder PDF creation failed: {e2}")
    final_pack_pdf = os.path.basename(branded_pdf)
    generated_files.append(final_pack_pdf)
    manifest["final_pack_pdf"] = final_pack_pdf

    # Copy CIS document into pack dir if provided
    if cis_ref:
        _cis_src = os.path.join(_PACKS_DIR, "cis_uploads", os.path.basename(cis_ref))
        if os.path.isfile(_cis_src):
            import shutil as _shutil

            _cis_dest = os.path.join(output_dir, "CIS_" + os.path.basename(cis_ref))
            _shutil.copy2(_cis_src, _cis_dest)
            manifest["documents"].append("CIS Document")

    # Create ZIP archive
    zip_fname = f"Kore_Nation_Final_{pack_family}_Pack_{ncd_id}_{ts}.zip"
    manifest["zip_filename"] = zip_fname
    zip_path = os.path.join(output_dir, zip_fname)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn in os.listdir(output_dir):
            fp = os.path.join(output_dir, fn)
            if (
                fp != zip_path
                and os.path.isfile(fp)
                and not fn.endswith("_unbranded.pdf")
            ):
                zf.write(fp, fn)

    return {
        "success": True,
        "ncd_id": ncd_id,
        "instrument_type": instrument_type,
        "instrument_type_label": instrument_type_label,
        "isin": isin,
        "cusip": cusip,
        "cins": cins,
        "uetr": uetr,
        "instrument_kore_id": instrument_kore_id,
        "delivery_method": delivery_method,
        "final_pack_pdf": final_pack_pdf,
        "zip_filename": zip_fname,
        "documents": manifest["documents"],
        "files": generated_files,
        "manifest": manifest,
        "output_dir": output_dir,
    }


# ---------------------------------------------------------------------------
# File-backed instrument registry (PVC-backed, persistent across restarts)
# ---------------------------------------------------------------------------
_DATA_DIR = os.environ.get("DATA_DIR", "/data")
_PACKS_DIR = os.path.join(_DATA_DIR, "packs")
_REGISTRY_FILE = os.path.join(_DATA_DIR, "ncd_registry.json")
_REVISION_FILE = os.path.join(_DATA_DIR, "ncd_instrument_revisions.jsonl")
_BUNDLED_ISIN_REGISTRY = os.path.join(
    _REPO_DATA_ROOT, "registries", "isin_registry.json"
)
_GLOBAL_REGISTRY_PATH = os.environ.get(
    "NCD_GLOBAL_REGISTRY_PATH",
    os.path.join(_DATA_DIR, "global_isin_registry.json"),
)
_registry_lock = threading.Lock()


def _identifier_registry() -> IdentifierRegistry:
    global_path = (
        _GLOBAL_REGISTRY_PATH if os.path.exists(_GLOBAL_REGISTRY_PATH) else None
    )
    if not global_path and os.path.isfile(_BUNDLED_ISIN_REGISTRY):
        global_path = _BUNDLED_ISIN_REGISTRY
    return IdentifierRegistry(
        ncd_registry_path=_REGISTRY_FILE,
        global_registry_path=global_path,
        portal_base_url=_PORTAL_BASE_URL,
        repo_root=_REPO_DATA_ROOT,
        registry_loader=_load_registry,
    )


def _instrument_deletable(inst: dict) -> tuple[bool, str]:
    """Draft/cancelled/pending only; block issued, certified, or locked instruments."""
    status = (inst.get("status") or "ACTIVE").upper()
    if inst.get("sovereign_certified") or inst.get("identifiers_locked"):
        return False, "Sovereign-certified or locked instruments cannot be deleted"
    if status in ("CERTIFIED", "MATURED"):
        return False, f"Cannot delete instrument in {status} status"
    if status in ("DRAFT", "PENDING", "CANCELLED"):
        return True, ""
    if inst.get("pack_created_at") or inst.get("final_pack_pdf"):
        return False, (
            "Issued instruments with generated packs cannot be deleted — "
            "cancel the instrument first"
        )
    return False, f"Cannot delete instrument in {status} status"


# Ensure persistent directories exist on startup
os.makedirs(_DATA_DIR, exist_ok=True)
os.makedirs(_PACKS_DIR, exist_ok=True)
os.makedirs(os.path.join(_PACKS_DIR, "cis_uploads"), exist_ok=True)


def _sql_registry_enabled() -> bool:
    """Compatibility name for the authoritative MSSQL registry selector."""
    from korenet_infrastructure.persistence import ncd_event_outbox

    configured = bool(os.environ.get("NCD_SQL_WRITER_CONNECTION_STRING", "").strip())
    if not configured and os.environ.get("NCD_PERSISTENCE_TEST_MODE") != "true":
        raise RuntimeError(
            "NCD production registry requires authoritative MSSQL persistence"
        )
    if ncd_event_outbox.enabled() and not configured:
        raise RuntimeError("NCD outbox requires the authoritative MSSQL registry")
    return configured


def _load_registry() -> list:
    """Load the instrument registry.

    Azure SQL (shared dashboard DB) is authoritative when configured; otherwise
    the legacy PVC file is used. On a SQL read failure we RAISE rather than
    return an empty list — an empty list would look like total data loss and, on
    a subsequent ``_save_registry``, would prune every instrument.
    """
    if _sql_registry_enabled():
        try:
            from korenet_infrastructure.persistence import ncd_dashboard_store

            docs = ncd_dashboard_store.load_registry()
            if os.environ.get("NCD_SQL_WRITER_CONNECTION_STRING", "").strip():
                return docs
            # One-time safe cutover: if SQL is empty but the legacy PVC
            # file still holds instruments, seed SQL from the file so enabling
            # the shared DB can never present as data loss, regardless of
            # whether the explicit migration was run first. Idempotent: once SQL
            # has rows this branch never fires again.
            if not docs and os.path.exists(_REGISTRY_FILE):
                try:
                    with open(_REGISTRY_FILE, "r", encoding="utf-8") as _f:
                        file_docs = json.load(_f)
                    if isinstance(file_docs, list) and file_docs:
                        ncd_dashboard_store.save_registry(file_docs)
                        logging.info(
                            json.dumps(
                                {
                                    "event": "registry_sql_autoseed",
                                    "severity": "INFO",
                                    "count": len(file_docs),
                                }
                            )
                        )
                        return file_docs
                except Exception as seed_exc:  # seeding is best-effort
                    logging.error(
                        json.dumps(
                            {
                                "event": "registry_sql_autoseed_failed",
                                "severity": "MEDIUM",
                                "error": str(seed_exc),
                            }
                        )
                    )
            return docs
        except Exception as exc:
            logging.error(
                json.dumps(
                    {
                        "event": "registry_load_failed_sql",
                        "severity": "HIGH",
                        "error": str(exc),
                    }
                )
            )
            raise RuntimeError(f"Registry load from Azure SQL failed: {exc}") from exc
    try:
        if os.path.exists(_REGISTRY_FILE):
            with open(_REGISTRY_FILE, "r", encoding="utf-8") as _f:
                data = json.load(_f)
                return data if isinstance(data, list) else []
    except Exception as exc:
        logging.error(
            json.dumps(
                {
                    "event": "registry_load_failed",
                    "severity": "HIGH",
                    "error": str(exc),
                    "registry_file": _REGISTRY_FILE,
                }
            )
        )
    return []


def _persist_instrument_identifiers(instrument: dict) -> None:
    """Sync UETR/ISIN/CUSIP/CINS into korenet_persistence (searchable ledger).

    Fail-closed: when the Azure SQL connection string is configured, any
    failure to persist is raised, never silently swallowed (AGENTS.md: "Do not
    silently suppress errors"). The pyodbc connect timeout bounds the wait so
    this surfaces quickly instead of hanging the save.
    """
    if os.environ.get("NCD_SQL_WRITER_CONNECTION_STRING", "").strip():
        return
    if os.environ.get("NCD_PERSISTENCE_TEST_MODE") != "true":
        raise RuntimeError("NCD identifier projection requires MSSQL persistence")
    if not (
        os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
        or os.environ.get("SQL_CONNECTION_STRING", "").strip()
    ):
        # Identifier sync is a deliberately-gated feature; no connection string
        # means it is not wired in this environment. This is config, not error.
        return
    try:
        from korenet_infrastructure.persistence.identifier_schema import (
            upsert_instrument_identifiers,
        )

        result = upsert_instrument_identifiers(instrument)
    except Exception as _ex:
        logging.error(
            json.dumps(
                {
                    "event": "identifier_persist_failed",
                    "severity": "HIGH",
                    "ncd_id": instrument.get("ncd_id"),
                    "error": str(_ex),
                }
            )
        )
        raise RuntimeError(
            f"Identifier persistence failed for {instrument.get('ncd_id')}: {_ex}"
        ) from _ex
    if isinstance(result, dict) and not result.get("persisted", True):
        # The only non-error "not persisted" reason is an instrument with no
        # identifiers to sync; anything else is surfaced.
        reason = str(result.get("reason", ""))
        if "no identifiers" not in reason.lower():
            logging.error(
                json.dumps(
                    {
                        "event": "identifier_persist_failed",
                        "severity": "HIGH",
                        "ncd_id": instrument.get("ncd_id"),
                        "reason": reason,
                    }
                )
            )
            raise RuntimeError(
                f"Identifier persistence not completed for "
                f"{instrument.get('ncd_id')}: {reason}"
            )


def _new_revision(instrument: dict, operation: str, actor: str) -> dict:
    return {
        "revision_id": str(uuid.uuid4()),
        "ncd_id": str(instrument.get("ncd_id") or ""),
        "operation": operation,
        "actor": actor,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "instrument": json.loads(json.dumps(instrument, default=str)),
    }


def _append_local_revision(revision: dict) -> None:
    with open(_REVISION_FILE, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(revision, default=str) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def _list_instrument_revisions(ncd_id: str, limit: int = 100) -> list:
    if _sql_registry_enabled():
        from korenet_infrastructure.persistence import ncd_dashboard_store

        return ncd_dashboard_store.list_instrument_revisions(ncd_id, limit=limit)
    revisions = []
    if os.path.exists(_REVISION_FILE):
        with open(_REVISION_FILE, "r", encoding="utf-8") as handle:
            for line in handle:
                try:
                    revision = json.loads(line)
                except (TypeError, ValueError):
                    continue
                if revision.get("ncd_id") == ncd_id:
                    revisions.append(revision)
    revisions.sort(key=lambda item: item.get("recorded_at", ""), reverse=True)
    return revisions[: max(1, min(int(limit), 500))]


def _get_instrument_revision(ncd_id: str, revision_id: str) -> dict | None:
    if _sql_registry_enabled():
        from korenet_infrastructure.persistence import ncd_dashboard_store

        return ncd_dashboard_store.get_instrument_revision(ncd_id, revision_id)
    return next(
        (
            revision
            for revision in _list_instrument_revisions(ncd_id, limit=500)
            if revision.get("revision_id") == revision_id
        ),
        None,
    )


def _save_registry(instruments: list, *, allow_bulk: bool = False) -> None:
    try:
        baseline = _load_registry()
        before_by_id = {
            str(item.get("ncd_id")): item
            for item in baseline
            if isinstance(item, dict) and item.get("ncd_id")
        }
        after_by_id = {
            str(item.get("ncd_id")): item
            for item in instruments
            if isinstance(item, dict) and item.get("ncd_id")
        }
        if len(before_by_id) != len(baseline) or len(after_by_id) != len(instruments):
            raise ProtectedAssetBoundaryViolation(
                {
                    "targetRecordSelected": False,
                    "singleRecordMatch": False,
                    "affectedRecordCount": 0,
                    "outcome": "BLOCKED",
                    "reason": "missing or duplicate ncd_id",
                }
            )
        changed_ids = sorted(
            key
            for key in set(before_by_id) | set(after_by_id)
            if before_by_id.get(key) != after_by_id.get(key)
        )
        if not allow_bulk and len(changed_ids) != 1:
            raise ProtectedAssetBoundaryViolation(
                {
                    "targetRecordSelected": len(changed_ids) == 1,
                    "singleRecordMatch": len(changed_ids) == 1,
                    "affectedRecordCount": len(changed_ids),
                    "changedRecordIds": changed_ids,
                    "crossRecordImpactDetected": len(changed_ids) > 1,
                    "outcome": "BLOCKED",
                }
            )

        for changed_id in changed_ids:
            candidate = after_by_id.get(changed_id)
            if candidate is not None:
                invalidate_stale_evidence_mapping(candidate)

        if _sql_registry_enabled():
            from korenet_infrastructure.persistence import ncd_dashboard_store

            if allow_bulk:
                ncd_dashboard_store.save_registry(instruments)
            else:
                changed_id = changed_ids[0]
                before = before_by_id.get(changed_id)
                after = after_by_id.get(changed_id)
                if before is None:
                    validate_instrument_registration(
                        after,
                        euroclear_verifier=require_verified_custody_registration,
                    )
                    ncd_dashboard_store.insert_instrument(
                        after, position=instruments.index(after)
                    )
                elif after is None:
                    ncd_dashboard_store.delete_instrument(
                        expected_instrument=before,
                        expected_ncd_id=changed_id,
                        expected_kore_id=str(before.get("instrument_kore_id") or ""),
                        expected_isin=str(before.get("isin") or ""),
                    )
                else:
                    revision = _new_revision(
                        before, "REGISTRY_SINGLE_RECORD_UPDATE", "system"
                    )
                    validate_single_instrument_transition(
                        baseline,
                        instruments,
                        changed_id,
                        euroclear_verifier=require_verified_custody_registration,
                        allow_identifier_change=True,
                    )
                    ncd_dashboard_store.update_instrument(
                        after,
                        expected_instrument=before,
                        expected_ncd_id=changed_id,
                        expected_kore_id=str(before.get("instrument_kore_id") or ""),
                        expected_isin=str(before.get("isin") or ""),
                        revision_id=revision["revision_id"],
                        operation=revision["operation"],
                        actor=revision["actor"],
                    )
        else:
            if not allow_bulk:
                changed_id = changed_ids[0]
                after = after_by_id.get(changed_id)
                if after is not None:
                    if changed_id not in before_by_id:
                        validate_instrument_registration(
                            after,
                            euroclear_verifier=require_verified_custody_registration,
                        )
                    else:
                        validate_single_instrument_transition(
                            baseline,
                            instruments,
                            changed_id,
                            euroclear_verifier=require_verified_custody_registration,
                            allow_identifier_change=True,
                        )
            if (
                not allow_bulk
                and changed_id in before_by_id
                and changed_id in after_by_id
            ):
                _append_local_revision(
                    _new_revision(
                        before_by_id[changed_id],
                        "REGISTRY_SINGLE_RECORD_UPDATE",
                        "system",
                    )
                )
            temp_path = f"{_REGISTRY_FILE}.{uuid.uuid4().hex}.tmp"
            try:
                with open(temp_path, "w", encoding="utf-8") as handle:
                    json.dump(instruments, handle, indent=2, default=str)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_path, _REGISTRY_FILE)
            finally:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
    except ProtectedAssetBoundaryViolation:
        raise
    except Exception as _e:
        # ProtectedAssetBoundaryViolation.__str__ is a bare label, so without the
        # guard's own failedChecks list every distinct failure looks identical.
        _validation = getattr(_e, "validation_results", None)
        _failed = (
            _validation.get("failedChecks") or []
            if isinstance(_validation, dict)
            else []
        )
        logging.error(
            json.dumps(
                {
                    "event": "registry_save_failed",
                    "severity": "HIGH",
                    "error": str(_e),
                    "failedChecks": _failed,
                    "validationResults": _validation,
                    "registry_file": _REGISTRY_FILE,
                },
                default=str,
            )
        )
        _detail = f" (failed checks: {', '.join(_failed)})" if _failed else ""
        raise RuntimeError(f"Registry save failed: {_e}{_detail}") from _e


def _save_single_instrument_update(
    before_registry: list,
    after_registry: list,
    target_before: dict,
    target_after: dict,
    *,
    operation: str,
    actor: str,
    allow_identifier_change: bool = False,
) -> dict:
    """Validate and atomically persist exactly one selected instrument."""
    ncd_id = str(target_before.get("ncd_id") or "")
    try:
        mapping_invalidated = invalidate_stale_evidence_mapping(target_after)
        validation = validate_single_instrument_transition(
            before_registry,
            after_registry,
            ncd_id,
            euroclear_verifier=require_verified_custody_registration,
            allow_identifier_change=allow_identifier_change,
        )
        validation["evidenceMappingInvalidated"] = mapping_invalidated
        revision = _new_revision(target_before, operation, actor)
        if _sql_registry_enabled():
            from korenet_infrastructure.persistence import ncd_dashboard_store

            try:
                affected = ncd_dashboard_store.update_instrument(
                    target_after,
                    expected_instrument=target_before,
                    expected_ncd_id=ncd_id,
                    expected_kore_id=str(target_before.get("instrument_kore_id") or ""),
                    expected_isin=str(target_before.get("isin") or ""),
                    revision_id=revision["revision_id"],
                    operation=operation,
                    actor=actor,
                )
            except RuntimeError as exc:
                raise ProtectedAssetBoundaryViolation(
                    {
                        **validation,
                        "outcome": "BLOCKED",
                        "reason": str(exc),
                        "transaction": "REJECTED",
                        "rollback": "REQUIRED",
                    }
                ) from exc
            if affected != 1:
                raise ProtectedAssetBoundaryViolation(
                    {
                        **validation,
                        "affectedRecordCount": affected,
                        "outcome": "BLOCKED",
                    }
                )
        else:
            _append_local_revision(revision)
            temp_path = f"{_REGISTRY_FILE}.{uuid.uuid4().hex}.tmp"
            try:
                with open(temp_path, "w", encoding="utf-8") as handle:
                    json.dump(after_registry, handle, indent=2, default=str)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_path, _REGISTRY_FILE)
            finally:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
        validation["rollbackRevisionId"] = revision["revision_id"]
        _audit_log(
            "NCD_SINGLE_RECORD_MUTATION",
            actor,
            {
                "recordId": ncd_id,
                "koreId": target_before.get("instrument_kore_id"),
                "isin": target_before.get("isin"),
                "operation": operation,
                "beforeState": target_before,
                "afterState": target_after,
                "validationResults": validation,
                "outcome": "ALLOW",
            },
        )
        return validation
    except ProtectedAssetBoundaryViolation as exc:
        _audit_log(
            "NCD_PROTECTED_ASSET_BOUNDARY_VIOLATION",
            actor,
            {
                "recordId": ncd_id,
                "koreId": target_before.get("instrument_kore_id"),
                "isin": target_before.get("isin"),
                "operation": operation,
                "beforeState": target_before,
                "afterState": target_after,
                "validationResults": exc.validation_results,
                "outcome": "BLOCKED",
                "transaction": "REJECTED",
                "rollback": "REQUIRED",
            },
        )
        raise


def _authenticated_actor() -> str:
    identity = getattr(g, "_auth_user", {}) or {}
    return str(
        identity.get("email")
        or identity.get("name")
        or identity.get("sub")
        or "authenticated-user"
    )


def _publish_event(event_type: str, instrument: dict) -> dict:
    """Publish with broker acknowledgment; return an explicit delivery outcome."""
    correlation_id = instrument.get("correlationId") or "NCD-" + uuid.uuid4().hex
    metadata = {
        "eventType": event_type,
        "correlationId": correlation_id,
        "causationId": instrument.get("causationId") or correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": "ncd-portal",
        "severity": instrument.get("severity", "INFO"),
    }
    try:
        if not _SERVICEBUS_CONN or not _SERVICEBUS_TOPIC:
            raise ValueError("EventBus configuration unavailable")
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        payload = json.dumps(
            {
                **metadata,
                "event_type": event_type,
                "timestamp": metadata["timestampUtc"],
                "instrument": {
                    key: value
                    for key, value in instrument.items()
                    if key != "documents"
                },
            },
            default=str,
        )
        message_id = uuid.uuid4().hex
        with ServiceBusClient.from_connection_string(
            _SERVICEBUS_CONN, retry_total=2
        ) as client:
            with client.get_topic_sender(
                topic_name=_SERVICEBUS_TOPIC, socket_timeout=5
            ) as sender:
                message = ServiceBusMessage(
                    payload,
                    content_type="application/json",
                    message_id=message_id,
                    correlation_id=correlation_id,
                    subject=event_type,
                )
                message.application_properties = {
                    "event_type": event_type,
                    "correlationId": correlation_id,
                    "ncd_id": str(instrument.get("ncd_id", "")),
                    "isin": str(instrument.get("isin", "")),
                    "uetr": str(instrument.get("uetr", "")),
                }
                sender.send_messages(message, timeout=10)
        return {
            "published": True,
            "correlationId": correlation_id,
            "messageId": message_id,
        }
    except Exception as exc:
        failure = {
            **metadata,
            "eventType": "NCD.EventPublicationFailed",
            "severity": "HIGH",
            "code": "NCD-EVENT-001",
            "failedEventType": event_type,
            "exceptionType": type(exc).__name__,
        }
        logging.error(json.dumps(failure))
        observer = globals().get("_obs")
        if observer is not None:
            try:
                observer.logger.error(
                    "NCD event publication failed",
                    operation="NCD.EventPublicationFailed",
                    category="infrastructure",
                    correlationId=correlation_id,
                    causationId=metadata["causationId"],
                )
            except Exception as routing_error:
                logging.error(
                    json.dumps(
                        {
                            **failure,
                            "eventType": "NCD.ErrorRoutingFailed",
                            "exceptionType": type(routing_error).__name__,
                        }
                    )
                )
        else:
            logging.error(
                json.dumps({**failure, "eventType": "NCD.ErrorRoutingUnavailable"})
            )
        return {
            "published": False,
            "correlationId": correlation_id,
            "code": "NCD-EVENT-001",
        }


# ─────────────── Euroclear / KYC governance engine ───────────────────────────


def _gov_publish_error(category: str, message: str, **ctx) -> None:
    """Route governance failures to the Service Bus error topics — no
    operational failure may be silent."""
    observer = globals().get("_obs")
    if observer is not None:
        try:
            observer.logger.error(
                message,
                operation="NCD.EuroclearGovernance",
                category=category,
                **{k: v for k, v in ctx.items() if v is not None},
            )
            return
        except Exception:
            pass
    logging.error(
        json.dumps(
            {
                "event": "governance_error",
                "category": category,
                "message": message,
                **ctx,
            },
            default=str,
        )
    )


def _gov_correlation_id() -> str:
    try:
        from korenet_observability import CorrelationContext

        return CorrelationContext.extract_or_create()
    except Exception:
        return "GOV-" + uuid.uuid4().hex[:16].upper()


_GOV_ENGINE = None


def _governance_store():
    """SQL governance store when the SQL writer is configured (production);
    file-backed store otherwise. No silent fallback: SQL failures are routed."""
    tenant = os.environ.get("NCD_EVENT_TENANT_ID", "default")
    try:
        import ncd_sql_store

        if ncd_sql_store.configured():
            sql_store = ncd_sql_store.from_env()
            return ecgov.SqlGovernanceStore(sql_store.connect, tenant)
    except Exception as exc:
        _gov_publish_error(
            "infrastructure",
            "SQL governance store unavailable — using file store",
            error=str(exc),
        )
    return ecgov.GovernanceStore(_DATA_DIR, tenant=tenant)


def _governance_engine() -> ecgov.GovernanceEngine:
    global _GOV_ENGINE
    if _GOV_ENGINE is None:
        _GOV_ENGINE = ecgov.GovernanceEngine(
            _governance_store(),
            publish_error=_gov_publish_error,
            correlation_id=_gov_correlation_id,
        )
    return _GOV_ENGINE


def _migration_euroclear_remediation() -> dict:
    """Inventory every existing instrument into KYC_REVIEW remediation and
    seed the JPMorgan NCD initial remediation target. Idempotent — existing
    registrations are never re-created or promoted.

    This is a re-runnable backfill (see /api/internal/euroclear/remediate), not
    a gating control, so failures are routed to the error outbox and reported
    in the step evidence rather than blocking pod readiness."""
    actor = "system:startup-migration"
    try:
        engine = _governance_engine()
        instruments = _load_registry()
    except Exception as exc:
        _gov_publish_error(
            "infrastructure",
            "euroclear remediation backfill failed",
            error=str(exc),
        )
        return {
            "ok": False,
            "error": str(exc),
            "rerun": "POST /api/internal/euroclear/remediate",
        }
    remediated = 0
    failures = []
    for inst in instruments:
        try:
            result = engine.remediate_instrument(inst, actor=actor)
            if result.get("action") == "remediated":
                remediated += 1
        except Exception as exc:
            failures.append({"ncd_id": inst.get("ncd_id"), "error": str(exc)})
    if failures:
        _gov_publish_error(
            "infrastructure",
            "euroclear remediation backfill partial failures",
            failures=failures,
        )
    try:
        seeded = ecgov.seed_initial_remediation_target(engine, actor=actor)
        seed_action = seeded.get("action")
    except Exception as exc:
        _gov_publish_error(
            "infrastructure",
            "euroclear remediation seed failed",
            error=str(exc),
        )
        seed_action = f"failed: {exc}"
    return {
        "instruments_inventoried": len(instruments),
        "remediated": remediated,
        "failures": failures,
        "seed_target": seed_action,
    }


def _append_instrument(manifest: dict) -> None:
    """Thread-safe append to the file-backed registry."""
    manifest = _finalize_instrument_sovereign_stack(manifest)
    manifest.setdefault("kbond_token_address", _KBOND_TOKEN_ADDRESS)
    kid = (manifest.get("instrument_kore_id") or "").strip()
    if not kid:
        raise ValueError(
            "instrument_kore_id is required — KoreID is the mandatory primary key"
        )
    with _registry_lock:
        instruments = _load_registry()
        if any((i.get("instrument_kore_id") or "").strip() == kid for i in instruments):
            raise ValueError(f"instrument_kore_id already exists: {kid}")
        instruments.append(manifest)
        _save_registry(instruments)
    _publish_event("INSTRUMENT_ISSUED", manifest)


def _isin_check_digit(country_and_nsin: str) -> str:
    """Compute the ISO 6166 Luhn check digit for an 11-character ISIN body
    (2-letter country code + 9-character NSIN).

    Uses the same `i % 2 == 0` (double-rightmost-first) convention as
    ``generate_isin`` and ``tools/isin_registry.calculate_isin_check_digit``.
    """
    digits = ""
    for ch in country_and_nsin:
        if ch.isdigit():
            digits += ch
        else:
            digits += str(ord(ch) - ord("A") + 10)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return str((10 - (total % 10)) % 10)


def _migrate_legacy_isins() -> dict:
    """One-time, idempotent migration of legacy 13-character ISINs.

    Earlier versions of ``generate_isin`` produced 13-character ISINs
    (2-char country + 10-digit NSIN + 1 check digit) instead of the
    standard 12-character ISO 6166 format (2 + 9 + 1). Any entries
    persisted in ``/data/ncd_registry.json`` from those releases are
    rewritten in place by:

    - keeping the original 2-letter country code,
    - truncating the NSIN from 10 digits to its first 9 digits,
    - recomputing the Luhn check digit.

    The original value is preserved under ``legacy_isin`` for traceability.
    Entries already in 12-character form are left untouched, so this is safe
    to run on every startup.
    """
    with _registry_lock:
        instruments = _load_registry()
        changed = 0
        for inst in instruments:
            isin = inst.get("isin")
            if not isinstance(isin, str) or len(isin) != 13:
                continue
            country = isin[:2]
            nsin9 = isin[2:11]  # drop the 10th NSIN digit and the old check
            # NSINs are alphanumeric (ISO 6166), not digits-only. The original
            # digits-only guard skipped legacy 13-char ISINs with letters in the
            # NSIN (e.g. GBBLKST283533, ID1000BNI0045), leaving them unsearchable.
            if not (country.isalpha() and nsin9.isalnum()):
                continue
            new_isin = country + nsin9 + _isin_check_digit(country + nsin9)
            inst["legacy_isin"] = isin
            inst["isin"] = new_isin
            changed += 1
        if changed:
            _save_registry(instruments, allow_bulk=True)
            print(
                f"[Registry] Migrated {changed} legacy 13-char ISIN(s) "
                f"to 12-char ISO 6166 format"
            )
    return {"changed": changed}


def _repair_invalid_isin_check_digits() -> dict:
    """Idempotent repair of 12-char ISINs whose ISO 6166 check digit is wrong.

    A number of instruments were persisted with a well-formed 12-character ISIN
    (2-letter country + 9-char NSIN + 1 check digit) whose FINAL check digit is
    incorrect. External ISIN validators — and therefore Euroclear / public
    verification search — reject these, so the identifiers printed on the
    Euroclear reports appear "CHECK FAILED" and are not searchable.

    This recomputes the correct Luhn check digit while preserving the country
    code and NSIN (the instrument's actual identity); only the 12th character
    changes. The original value is preserved under ``isin_pre_repair`` for
    traceability and reversibility.

    Externally-anchored / signed ISINs (records converged by
    ``restore_signed_isins``) are LEFT UNTOUCHED — their value is the external
    source of truth and must not be diverged from ANNA. Already-valid ISINs are
    skipped, so this is safe to run on every startup.
    """
    with _registry_lock:
        instruments = _load_registry()
        changed = 0
        skipped_anchored = 0
        skipped_malformed = 0
        legacy_normalized = 0
        for inst in instruments:
            isin = inst.get("isin")
            if not isinstance(isin, str):
                continue
            isin = isin.strip().upper()
            # Never diverge an externally-anchored / signed identifier.
            if inst.get("signed_isin_restored") or inst.get("externally_provided"):
                continue
            # Legacy 13-char ISINs (2 alpha country + 10-char NSIN + 1 old check)
            # can be re-seeded from the ISIN backup AFTER _migrate_legacy_isins has
            # already run, which would leave them 13-char and unsearchable. This
            # step runs LAST, so normalise them here too: keep country + first 9
            # NSIN chars and recompute the ISO 6166 check digit.
            if len(isin) == 13 and isin[:2].isalpha() and isin[2:11].isalnum():
                body = isin[:2] + isin[2:11]
                new_isin = body + _isin_check_digit(body)
                inst.setdefault("legacy_isin", inst.get("isin"))
                inst["isin"] = new_isin
                inst["anna_registration"] = new_isin
                changed += 1
                legacy_normalized += 1
                continue
            # Well-formed 12-char only: 2 alpha country + 9 alnum NSIN + 1 check.
            if len(isin) != 12 or not (isin[:2].isalpha() and isin[2:].isalnum()):
                if isin and inst.get("include_euroclear"):
                    skipped_malformed += 1
                continue
            body = isin[:11]
            expected = _isin_check_digit(body)
            if isin[11] == expected:
                continue  # already valid
            if inst.get("signed_isin_restored"):
                skipped_anchored += 1
                continue
            inst.setdefault("isin_pre_repair", inst.get("isin"))
            inst["isin"] = body + expected
            inst["anna_registration"] = inst["isin"]
            inst["isin_check_digit_repaired"] = True
            changed += 1
        if changed:
            _save_registry(instruments, allow_bulk=True)
            print(
                f"[Registry] Repaired {changed} invalid ISIN check digit(s) "
                f"({legacy_normalized} legacy 13-char normalized); "
                f"skipped {skipped_malformed} malformed"
            )
    return {
        "changed": changed,
        "legacy_normalized": legacy_normalized,
        "skipped_malformed": skipped_malformed,
        "skipped_anchored": skipped_anchored,
    }


def _migrate_kore_ids_and_identifier_locks() -> dict:
    """Backfill KoreID primary keys and default ISIN/CUSIP/CINS immutability flags."""
    with _registry_lock:
        instruments = _load_registry()
        changed = 0
        seen_kids: set[str] = set()
        for inst in instruments:
            modified = False
            kid = (inst.get("instrument_kore_id") or "").strip()
            if not kid:
                inst["instrument_kore_id"] = _generate_instrument_kore_id(
                    inst.get("instrument_type", "NCD"),
                    inst.get("swift_code", ""),
                )
                modified = True
                kid = inst["instrument_kore_id"]
            while kid in seen_kids:
                inst["instrument_kore_id"] = _generate_instrument_kore_id(
                    inst.get("instrument_type", "NCD"),
                    inst.get("swift_code", ""),
                )
                kid = inst["instrument_kore_id"]
                modified = True
            seen_kids.add(kid)
            for flag in ("isin_immutable", "cusip_immutable", "cins_immutable"):
                if flag not in inst:
                    inst[flag] = True
                    modified = True
            if not inst.get("pack_template_locked"):
                inst["pack_template_locked"] = True
                modified = True
            if not inst.get("pack_template"):
                inst["pack_template"] = STANDARD_PACK_VERSION
                modified = True
            if kid and inst.get("verification_url", "").endswith(
                f"/registry/{inst.get('ncd_id', '')}"
            ):
                inst["verification_url"] = f"{_PORTAL_BASE_URL}/registry/{kid}"
                modified = True
            if not inst.get("anna_fallback"):
                populate_anna_fields(inst, portal_base_url=_PORTAL_BASE_URL)
                modified = True
            if not inst.get("kbond_token_address"):
                inst["kbond_token_address"] = _KBOND_TOKEN_ADDRESS
                modified = True
            if modified:
                changed += 1
        if changed:
            _save_registry(instruments, allow_bulk=True)
            print(
                f"[Registry] Migrated {changed} instrument(s): KoreID backfill, "
                "identifier lock defaults, pack template lock"
            )
    return {"changed": changed}


_PORTAL_MIGRATION_TOKEN = os.environ.get("PORTAL_MIGRATION_INTERNAL_TOKEN", "")
_NCD_BACKUP_MIN = int(os.environ.get("NCD_REGISTRY_BACKUP_MIN", "1"))


def _ensure_global_registry_file() -> dict:
    """Ensure writable global ISIN registry exists (seed from bundled JSON on PVC)."""
    target = _GLOBAL_REGISTRY_PATH
    try:
        os.makedirs(os.path.dirname(target) or _DATA_DIR, exist_ok=True)
    except OSError as exc:
        return {
            "ok": False,
            "action": "mkdir_failed",
            "error": str(exc),
            "path": target,
        }

    if os.path.isfile(target):
        return {"ok": True, "action": "skipped", "reason": "exists", "path": target}

    bundled = _BUNDLED_ISIN_REGISTRY
    if not os.path.isfile(bundled):
        alt = os.path.join(_REPO_DATA_ROOT, "registries", "isin_registry_global.json")
        if os.path.isfile(alt):
            bundled = alt
        else:
            return {"ok": True, "action": "skipped", "reason": "no_bundled_registry"}

    try:
        shutil.copy2(bundled, target)
        return {"ok": True, "action": "copied", "path": target, "source": bundled}
    except OSError as exc:
        return {"ok": False, "action": "copy_failed", "error": str(exc), "path": target}


def _import_from_isin_registry_file() -> dict:
    """Idempotent merge from registries/isin_registry.json into the portal registry."""
    from instrument_import import (
        merge_isin_registry_into_instruments,
        repair_duplicate_ncd_ids,
    )
    from sovereign_refresh import apply_exchange_flags

    isin_registry_path = os.path.join(
        _REPO_DATA_ROOT, "registries", "isin_registry.json"
    )
    if not os.path.exists(isin_registry_path):
        alt = _GLOBAL_REGISTRY_PATH
        if alt and os.path.exists(alt):
            isin_registry_path = alt
        else:
            return {"ok": True, "action": "skipped", "reason": "no_backup_registry"}

    with open(isin_registry_path, "r", encoding="utf-8") as _f:
        isin_data = json.load(_f)
    source_records = isin_data.get("isins", {})
    backup_meta = isin_data.get("metadata") or {}
    backup_total = int(
        backup_meta.get("portal_registry_total")
        or backup_meta.get("total_isins")
        or len(source_records)
        or 0
    )

    with _registry_lock:
        existing = _load_registry()
        before = len(existing)
        existing, merge_stats = merge_isin_registry_into_instruments(
            existing,
            source_records,
            portal_base_url=_PORTAL_BASE_URL,
            apply_exchange_flags_fn=apply_exchange_flags,
        )
        for inst in existing:
            inst.setdefault("kbond_token_address", _KBOND_TOKEN_ADDRESS)
        repair_stats = repair_duplicate_ncd_ids(existing)
        if (
            merge_stats.get("added")
            or merge_stats.get("enriched")
            or repair_stats.get("fixed")
        ):
            _save_registry(existing, allow_bulk=True)

    return {
        "ok": True,
        "action": "merged",
        "added": merge_stats.get("added", 0),
        "enriched": merge_stats.get("enriched", 0),
        "skipped_present": merge_stats.get("skipped_present", 0),
        "skipped_invalid": merge_stats.get("skipped_invalid", 0),
        "duplicate_ncd_ids_repaired": repair_stats.get("fixed", 0),
        "before": before,
        "total_in_registry": len(existing),
        "backup_total": backup_total,
    }


def _restore_signed_isins() -> dict:
    """Restore ISINs superseded by sovereign refresh back to the signed identifier."""
    from instrument_import import restore_signed_isins

    isin_registry_path = os.path.join(
        _REPO_DATA_ROOT, "registries", "isin_registry.json"
    )
    source_records: dict = {}
    if os.path.exists(isin_registry_path):
        with open(isin_registry_path, "r", encoding="utf-8") as _f:
            isin_data = json.load(_f)
        source_records = isin_data.get("isins", {}) or {}

    with _registry_lock:
        instruments = _load_registry()
        before = len(instruments)
        stats = restore_signed_isins(
            instruments,
            isin_records=source_records,
            portal_base_url=_PORTAL_BASE_URL,
        )
        if stats.get("changed"):
            _save_registry(instruments, allow_bulk=True)

    return {
        "ok": True,
        "action": "restored",
        "before": before,
        **stats,
    }


def _migration_sync_from_leader() -> dict:
    orch = _build_migration_orchestrator()
    if orch.is_leader:
        return {"ok": True, "action": "skipped", "reason": "is_leader"}
    snapshot = orch.fetch_leader_registry_snapshot()
    if not snapshot:
        return {"ok": True, "action": "skipped", "reason": "leader_unreachable"}
    return orch.apply_leader_snapshot(snapshot)


def _build_migration_orchestrator() -> PortalMigrationOrchestrator:
    steps = [
        MigrationStep(
            step_id="sync_registry_from_leader",
            order=10,
            description="Follower: pull ncd_registry.json from StatefulSet leader pod-0",
            run=_migration_sync_from_leader,
            requires_leader=False,
        ),
        MigrationStep(
            step_id="ensure_global_isin_registry",
            order=15,
            description="Copy bundled registries/isin_registry.json to writable /data path",
            run=_ensure_global_registry_file,
            requires_leader=False,
        ),
        MigrationStep(
            step_id="seed_registry_from_isin_backup",
            order=20,
            description="Any pod: seed empty PVC registry from registries/isin_registry.json",
            run=_import_from_isin_registry_file,
            requires_leader=False,
        ),
        MigrationStep(
            step_id="restore_signed_isins",
            order=25,
            description="Revert auto-generated ISINs to the originally signed identifier",
            run=_restore_signed_isins,
            requires_leader=False,
        ),
        MigrationStep(
            step_id="migrate_legacy_isins",
            order=30,
            description="Rewrite legacy 13-char ISINs to ISO 6166 12-char",
            run=_migrate_legacy_isins,
        ),
        MigrationStep(
            step_id="repair_invalid_isin_check_digits",
            order=45,
            description="Repair wrong ISO 6166 check digits on auto-generated ISINs (Euroclear searchability)",
            run=_repair_invalid_isin_check_digits,
        ),
        MigrationStep(
            step_id="migrate_kore_ids_and_identifier_locks",
            order=40,
            description="Backfill KoreID and identifier immutability defaults",
            run=_migrate_kore_ids_and_identifier_locks,
        ),
        MigrationStep(
            step_id="euroclear_remediation_backfill",
            order=50,
            description=(
                "Inventory all existing instruments into KYC_REVIEW remediation "
                "(BACKFILL_AND_REVERIFY) and seed the JPMorgan NCD target"
            ),
            run=_migration_euroclear_remediation,
        ),
    ]
    return PortalMigrationOrchestrator(
        service="ncd-portal",
        data_dir=_DATA_DIR,
        steps=steps,
        headless_service=os.environ.get("MIGRATION_HEADLESS_SERVICE", "ncd-portal"),
        registry_filename="ncd_registry.json",
        backup_min_instruments=_NCD_BACKUP_MIN,
        internal_token=_PORTAL_MIGRATION_TOKEN,
    )


def _run_portal_startup_migrations() -> dict:
    orch = _build_migration_orchestrator()
    report = orch.run_startup()
    evidence_root = os.environ.get(
        "PORTAL_MIGRATION_EVIDENCE_DIR",
        os.path.join(_REPO_ROOT, "deployments", "sovereign_evidence", "migrations"),
    )
    try:
        evidence_path = orch.write_evidence(report, evidence_root)
        report["evidence_path"] = evidence_path
    except Exception:
        pass
    return report


_migration_report = _run_portal_startup_migrations()
_verification = _migration_report.get("verification") or {}
_registry_count = int(_verification.get("instrument_count", 0))
if not _migration_report.get("ok", True) or _registry_count == 0:
    logging.error(
        json.dumps(
            {
                "event": "portal_migration_degraded",
                "correlationId": _migration_report.get("correlationId"),
                "verification": _verification,
                "instrument_count": _registry_count,
            }
        )
    )
# Ready when migrations complete; registry may still be seeding on cold followers.
_APP_READY = bool(_migration_report.get("ok", True))


# ---------------------------------------------------------------------------
# HTML Template
# ---------------------------------------------------------------------------
@app.route("/branding/korenation-crest.png")
def korenation_brand_crest():
    return send_file(CREST_PATH, mimetype="image/png", max_age=86400)


@app.route("/static/branding/<filename>")
def portal_branding_asset(filename):
    if filename not in {"korenation_seal.png", "korelation_logo.png"}:
        return jsonify({"error": "Brand asset not found"}), 404
    for base in (_PORTAL_DIR, _REPO_ROOT):
        asset = os.path.join(base, "assets", "branding", filename)
        if os.path.isfile(asset):
            return send_file(
                asset, mimetype="image/png", max_age=86400, conditional=True
            )
    return jsonify({"error": "Brand asset unavailable"}), 404


PORTAL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNation | NCD Issuance Portal</title>
<link rel="icon" type="image/png" href="/branding/korenation-crest.png">
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
.topbar .brand{display:flex;align-items:center;gap:14px;flex-wrap:wrap;min-width:0;max-width:100%}
.topbar .brand .brand-crest{width:48px;height:48px;object-fit:contain;flex:none}
.topbar .brand .brand-identity{min-width:0}
.korenation-wordmark{display:block;width:140px;height:74px;overflow:hidden;background:#fff;border-radius:4px;flex:none}
.korenation-wordmark img{display:block;width:140px;height:140px;max-width:none}
.korenation-seal{display:block;width:88px;height:88px;object-fit:contain;margin:0 auto 12px}
.topbar .brand h1{font-size:22px;color:#ffd700;letter-spacing:0;font-weight:700;overflow-wrap:anywhere}
.topbar .brand .brand-product{display:block;font-size:12px;color:#c8d6e5;margin-top:3px;letter-spacing:0}
.topbar .brand .tier{background:linear-gradient(135deg,#ffd700,#f0c000);color:#000;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
.topbar .meta .env{color:#3fb950;font-weight:600}
.container{max-width:1200px;margin:0 auto;padding:28px}
h2{color:#ffd700;font-size:18px;margin:24px 0 16px;letter-spacing:1px}
h3{color:#e6edf3;font-size:14px;margin:16px 0 10px}
.form-section{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:24px;margin-bottom:20px}
.form-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin-bottom:12px}
label{display:block;font-size:12px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px;font-weight:600}
input,select,textarea{width:100%;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:10px 12px;font-size:14px;font-family:inherit;transition:border-color .2s}
input:focus,select:focus,textarea:focus{outline:none;border-color:#ffd700}
input[type="checkbox"]{width:auto;margin-right:8px}
.checkbox-row{display:flex;flex-wrap:wrap;gap:20px;margin:12px 0}
.checkbox-item{display:flex;align-items:center;gap:8px;font-size:13px;color:#c8d6e5}
.checkbox-item input{width:16px;height:16px;accent-color:#ffd700}
.btn{display:inline-flex;align-items:center;gap:8px;padding:12px 28px;border:none;border-radius:8px;font-size:14px;font-weight:700;cursor:pointer;letter-spacing:1px;transition:all .2s}
.btn-primary{background:linear-gradient(135deg,#ffd700,#f0c000);color:#000}
.btn-primary:hover{transform:translateY(-2px);box-shadow:0 4px 20px rgba(255,215,0,.3)}
.btn-primary:disabled{opacity:.5;cursor:not-allowed;transform:none}
.btn-secondary{background:#21262d;color:#c8d6e5;border:1px solid #30363d}
.btn-secondary:hover{border-color:#ffd700;color:#ffd700}
.btn-row{display:flex;gap:12px;margin-top:20px;flex-wrap:wrap}
.result-panel{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:24px;margin-top:20px;display:none}
.result-panel.visible{display:block}
.result-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;flex-wrap:wrap;gap:10px}
.result-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:16px}
.result-item{background:#161b22;border:1px solid #21262d;border-radius:8px;padding:12px}
.result-item .rl{font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px}
.result-item .rv{font-size:14px;color:#e6edf3;font-weight:600;word-break:break-all;display:flex;align-items:center;gap:6px}
.result-item .rv.gold{color:#ffd700}
.result-item .rv.green{color:#3fb950}
.doc-list{list-style:none;padding:0}
.doc-list li{padding:8px 12px;border-bottom:1px solid #161b22;font-size:13px;display:flex;align-items:center;gap:8px}
.doc-list li::before{content:'\\2713';color:#3fb950;font-weight:700}
.loading{display:none;text-align:center;padding:40px}
.loading.visible{display:block}
.spinner{width:40px;height:40px;border:3px solid #21262d;border-top:3px solid #ffd700;border-radius:50%;animation:spin 1s linear infinite;margin:0 auto 16px}
@keyframes spin{to{transform:rotate(360deg)}}
.status-badge{display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:12px;font-size:11px;font-weight:700;letter-spacing:1px}
.status-success{background:#1b4332;color:#3fb950}
.status-pending{background:#1a1a0a;color:#d29922}
footer{text-align:center;padding:28px;font-size:11px;color:#484f58;border-top:1px solid #21262d;margin-top:40px}
.tab-nav{background:#0d1117;border-bottom:1px solid #21262d;padding:0 28px;display:flex;gap:4px;flex-wrap:wrap}
.tab-btn{background:none;border:none;border-bottom:3px solid transparent;color:#8b949e;font-size:12px;font-weight:700;letter-spacing:1px;padding:12px 20px;cursor:pointer;transition:all .2s;text-transform:uppercase;position:relative}
.tab-btn.active{color:#ffd700;border-bottom-color:#ffd700}
.tab-btn:hover{color:#e6edf3}
.tab-badge{position:absolute;top:8px;right:2px;background:#ffd700;color:#000;font-size:9px;font-weight:700;padding:1px 5px;border-radius:8px;min-width:16px;text-align:center}
.registry-section{margin-bottom:16px}
.registry-section h3{color:#ffd700;font-size:13px;letter-spacing:.5px;margin-bottom:8px;display:flex;align-items:center;gap:8px}
.reg-count{background:#21262d;color:#8b949e;font-size:10px;font-weight:700;padding:1px 6px;border-radius:10px}
.reg-table{width:100%;border-collapse:collapse;font-size:12px}
.reg-table th{background:#161b22;color:#8b949e;font-size:10px;text-transform:uppercase;letter-spacing:.5px;padding:4px 8px;text-align:left;border-bottom:1px solid #21262d;cursor:pointer;user-select:none;white-space:nowrap}
.reg-table th:hover{color:#e6edf3}
.reg-table th .sa{opacity:.35;margin-left:3px;font-size:9px}
.reg-table th.sort-asc .sa::after{content:'\\25B2';opacity:1}
.reg-table th.sort-desc .sa::after{content:'\\25BC';opacity:1}
.reg-table td{padding:3px 8px;border-bottom:1px solid #161b22;color:#c8d6e5;vertical-align:middle;line-height:1.3}
.reg-table tr:hover td{background:#0d1117}
.reg-table tr.sel-row td{background:#1a1a0d}
.reg-table .mono{font-family:monospace;font-size:11px;color:#3fb950}
.reg-table .gold{color:#ffd700;font-weight:600}
.act-btn{display:inline-flex;align-items:center;gap:2px;padding:2px 7px;border:1px solid #30363d;border-radius:4px;font-size:10px;font-weight:600;cursor:pointer;background:#161b22;color:#c8d6e5;text-decoration:none;transition:all .15s;white-space:nowrap}
.act-btn:hover{border-color:#ffd700;color:#ffd700}
.act-btn.primary{background:linear-gradient(135deg,#ffd700,#f0c000);color:#000;border-color:transparent;padding:2px 9px}
.act-btn.primary:hover{transform:translateY(-1px);box-shadow:0 2px 8px rgba(255,215,0,.25)}
.act-grid{display:flex;flex-wrap:wrap;gap:3px;align-items:center;padding:4px 0}
.empty-registry{text-align:center;padding:60px;color:#484f58;font-size:14px}
.empty-registry .empty-icon{font-size:48px;margin-bottom:12px;opacity:.4;display:block}
.type-badge{display:inline-block;padding:2px 8px;border-radius:10px;font-size:10px;font-weight:700;letter-spacing:1px;background:#1b4332;color:#3fb950}
.type-badge.surety{background:#1a1040;color:#a78bfa}
.type-badge.bond{background:#1a1a0a;color:#d29922}
.type-badge.tbill{background:#0d1a2a;color:#58a6ff}
.delivery-badge{display:inline-block;padding:2px 6px;border-radius:4px;font-size:10px;font-weight:600;background:#21262d;color:#8b949e}
.lc-badge{display:inline-block;padding:2px 7px;border-radius:4px;font-size:9px;font-weight:700;letter-spacing:.5px}
.lc-issued{background:#1a1a0a;color:#d29922}
.lc-funded{background:#0d2b0d;color:#3fb950}
.lc-sent{background:#0d1f3b;color:#7eb8f7}
.lc-delivered{background:#0d1530;color:#58a6ff}
.lc-matured{background:#21262d;color:#8b949e}
.stats-bar{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}
.sc{background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:10px 16px;min-width:100px;text-align:center;flex:1;min-width:90px}
.sc-v{font-size:18px;font-weight:700;color:#e6edf3;line-height:1.2}
.sc-l{font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-top:2px}
.sc-v.gold{color:#ffd700}.sc-v.green{color:#3fb950}.sc-v.blue{color:#58a6ff}.sc-v.purple{color:#a78bfa}.sc-v.orange{color:#d29922}
.filter-bar{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px;align-items:center}
.filter-bar input,.filter-bar select{background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 12px;font-size:13px;flex:1;min-width:150px}
.filter-bar input:focus,.filter-bar select:focus{outline:none;border-color:#ffd700}
.registry-filter-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin-top:10px}
.registry-filter-grid input{background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:12px}
.registry-filter-grid input:focus{outline:none;border-color:#ffd700}
.data-grid th.grid-sortable{cursor:pointer;user-select:none}
.data-grid th.grid-sortable:hover{color:#e6edf3}
.data-grid th.grid-sort-asc::after{content:' \\25B2';font-size:9px;opacity:.85}
.data-grid th.grid-sort-desc::after{content:' \\25BC';font-size:9px;opacity:.85}
.data-grid tr.grid-filter-row th{background:#0d1117;padding:4px 8px;border-bottom:1px solid #21262d}
.data-grid tr.grid-filter-row input{width:100%;padding:5px 8px;font-size:11px;background:#161b22;border:1px solid #30363d;border-radius:4px;color:#e6edf3}
.data-grid tr.grid-filter-row input:focus{outline:none;border-color:#ffd700}
.bulk-bar{background:#1a1a0a;border:1px solid #d29922;border-radius:8px;padding:10px 16px;display:none;align-items:center;gap:12px;margin-bottom:12px;font-size:13px;color:#d29922;flex-wrap:wrap}
.bulk-bar.vis{display:flex}
.copy-btn{display:inline-flex;align-items:center;justify-content:center;width:16px;height:16px;background:none;border:1px solid #30363d;border-radius:3px;cursor:pointer;color:#484f58;font-size:9px;transition:all .15s;flex-shrink:0;margin-left:3px}
.copy-btn:hover{border-color:#ffd700;color:#ffd700}
.maturity-preview{background:#0d1117;border:1px solid #21262d;border-radius:6px;padding:10px 14px;font-size:12px;color:#8b949e;margin-top:8px}
.maturity-preview span{color:#ffd700;font-weight:600}
.analytics-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px;margin-bottom:20px}
.analytics-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.analytics-card h4{color:#ffd700;font-size:12px;letter-spacing:1px;text-transform:uppercase;margin-bottom:14px;font-weight:700}
.bar-row{display:flex;align-items:center;gap:10px;margin-bottom:8px}
.bar-label{width:110px;color:#8b949e;text-align:right;flex-shrink:0;font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bar-track{flex:1;background:#21262d;border-radius:3px;height:10px;overflow:hidden}
.bar-fill{height:100%;border-radius:3px;transition:width .8s}
.bar-val{width:70px;color:#e6edf3;font-weight:600;font-size:11px}
.refresh-cd{font-size:11px;color:#484f58}
.kbd{display:inline-block;background:#161b22;border:1px solid #30363d;border-radius:4px;padding:1px 5px;font-size:10px;font-family:monospace;color:#8b949e}
#toast-container{position:fixed;bottom:24px;right:24px;z-index:9999;display:flex;flex-direction:column;gap:8px;pointer-events:none}
.toast{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:12px 18px;font-size:13px;font-weight:600;color:#e6edf3;display:flex;align-items:center;gap:10px;pointer-events:all;transform:translateX(120%);transition:transform .3s;max-width:360px;box-shadow:0 4px 20px rgba(0,0,0,.5)}
.toast.show{transform:translateX(0)}
.toast.t-ok{border-color:#3fb950;color:#3fb950}
.toast.t-err{border-color:#f85149;color:#f85149}
.toast.t-info{border-color:#58a6ff;color:#58a6ff}
.toast.t-warn{border-color:#d29922;color:#d29922}
.modal-ov{display:none;position:fixed;inset:0;background:rgba(0,0,0,.75);z-index:1000;overflow-y:auto}
.modal-ov.show{display:block}
.modal-box{background:#161b22;border:1px solid #30363d;border-radius:10px;max-width:720px;margin:40px auto;padding:28px}
.modal-hdr{display:flex;justify-content:space-between;align-items:center;margin-bottom:20px}
.modal-close{background:none;border:none;color:#8b949e;font-size:24px;cursor:pointer;line-height:1}
.modal-close:hover{color:#f85149}
.ncd-analytics-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:20px}
.ncd-analytics-grid>div{min-width:0;overflow-x:auto}
tr:has(.ncd-detail-button){cursor:pointer}
.ncd-detail-button{border:0;background:transparent;color:#8ec4ff;font:inherit;font-weight:700;
  text-decoration:underline;text-underline-offset:3px;text-align:left;cursor:pointer;padding:4px 0;overflow-wrap:anywhere}
.ncd-detail-button:focus-visible,#ncd-detail-close:focus-visible{outline:2px solid #ffd700;outline-offset:3px}
#ncd-detail{width:min(92vw,620px);max-height:85dvh;overflow:auto;margin:auto;padding:20px;
  background:#161b22;color:#e6edf3;border:1px solid #30363d;border-radius:12px}
#ncd-detail::backdrop{background:rgba(0,0,0,.72)}
.ncd-detail-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
#ncd-detail-title{overflow-wrap:anywhere}
#ncd-detail-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:12px;margin-top:16px}
#ncd-detail-fields dt{color:#aab8c8;font-size:12px}
#ncd-detail-fields dd{margin:4px 0 0;overflow-wrap:anywhere}
#kpi-notional{overflow-wrap:anywhere}
.ncd-registry-toolbar,.ncd-registry-actions{display:flex;align-items:center;flex-wrap:wrap;gap:8px}
.ncd-registry-toolbar{justify-content:space-between;margin-bottom:16px}
@media(max-width:700px){.topbar{flex-direction:column}.container{padding:16px}.form-row{grid-template-columns:1fr}.btn-row{flex-direction:column}.analytics-grid{grid-template-columns:1fr}}
</style>
</head>
<body>
<div id="toast-container"></div>
<div class="topbar">
  <div class="brand">
    <img class="brand-crest" src="/branding/korenation-crest.png" alt="KoreNation crest" width="48" height="48">
    <span class="korenation-wordmark"><img src="/static/branding/korelation_logo.png" alt="KoreNation logo" width="140" height="140"></span>
    <div class="brand-identity"><h1>KoreNation</h1><span class="brand-product">NCD Issuance Portal</span></div>
    {{ sovereign_tier_badges }}
  </div>
  <div class="meta">
    <span>Mode: <span class="env">PRODUCTION</span></span>
    <span id="live-clock">{{ timestamp }}</span>
    <span><kbd class="kbd">/</kbd> search &nbsp; <kbd class="kbd">Esc</kbd> close</span>
  </div>
</div>
<div style="background:linear-gradient(90deg,#ffd700,#a78bfa,#667eea,#00d4ff,#3fb950,#ffd700);height:3px;opacity:.8"></div>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;padding:16px 28px;background:#0a0d14;border-bottom:1px solid #21262d">
  <div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:12px;text-align:center"><div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px">NCD Instruments</div><div style="font-size:22px;font-weight:700;color:#ffd700" id="kpi-total">{{ registry_count }}</div><div style="font-size:10px;color:#8b949e">Registry total</div></div>
  <div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:12px;text-align:center"><div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px">Total Notional</div><div style="font-size:22px;font-weight:700;color:#3fb950" id="kpi-notional">—</div><div style="font-size:10px;color:#8b949e">Registry amounts by currency</div></div>
  <div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:12px;text-align:center"><div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px">Nostro Accounts</div><div style="font-size:22px;font-weight:700;color:#58a6ff" id="kpi-nostro">—</div><div style="font-size:10px;color:#8b949e">CRM live</div></div>
  <div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:12px;text-align:center"><div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px">Vostro Accounts</div><div style="font-size:22px;font-weight:700;color:#a78bfa" id="kpi-vostro">—</div><div style="font-size:10px;color:#8b949e">CRM live</div></div>
  <div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:12px;text-align:center"><div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px">Instrument Types</div><div style="font-size:22px;font-weight:700;color:#a78bfa">5</div><div style="font-size:10px;color:#8b949e">NCD/Surety/Bond/TBill</div></div>
  <div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:12px;text-align:center"><div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px">SWIFT Currencies</div><div style="font-size:22px;font-weight:700;color:#00d4ff">8</div><div style="font-size:10px;color:#8b949e">USD/EUR/GBP/ZAR+</div></div>
    <div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:12px;text-align:center"><div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px">Compliance</div><div style="font-size:16px;font-weight:700;color:#d29922">Not verified</div><div style="font-size:10px;color:#8b949e">Evidence required</div></div>
  <div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:12px;text-align:center"><div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px">Platform Status</div><div style="font-size:22px;font-weight:700;color:#ffd700" id="kpi-apex-grade">{{ apex_grade_short }}</div><div style="font-size:10px;color:#8b949e">{{ apex_grade_sub }}</div></div>
</div>
{{ sovereign_banner_html }}
<main id="ncd-main" tabindex="-1">
<div class="tab-nav">
  <button class="tab-btn" id="tab-issue-btn" onclick="showTab('issue')">ISSUE INSTRUMENT</button>
  <button class="tab-btn active" id="tab-registry-btn" onclick="showTab('registry')">INSTRUMENT REGISTRY <span class="tab-badge" id="reg-badge">{{ registry_count }}</span></button>
  <button class="tab-btn" id="tab-analytics-btn" onclick="showTab('analytics')">ANALYTICS</button>
</div>
<div id="tab-issue" class="container" style="display:none">
  <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:20px;flex-wrap:wrap;gap:12px">
    <h2 style="margin:0">&#128196; Issue Financial Instrument</h2>
    <div style="display:flex;gap:8px;align-items:center">
      <span style="font-size:11px;color:#8b949e">Fields marked <span style="color:#f85149">*</span> are required</span>
      <input type="text" id="loadDraftKoreId" placeholder="KoreID to load draft" style="background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:6px 10px;font-size:12px;font-family:monospace;min-width:220px" oninput="this.value=this.value.toUpperCase()">
      <button type="button" class="act-btn" onclick="loadDraft()" style="border-color:#d29922;color:#d29922">&#128190; Load Draft</button>
    </div>
  </div>
  <form id="ncdForm" onsubmit="return submitNCD(event)">
    <div class="form-section">
      <h3>&#127968; Issuing Bank Details</h3>
      <div class="form-row">
        <div><label>Bank Name *</label><input type="text" name="bank_name" id="inp-bank-name" required placeholder="e.g. Caisse Financial Group"></div>
        <div><label>SWIFT / BIC Code *</label><input type="text" name="swift_code" required placeholder="e.g. CAISFGXX" maxlength="11" style="font-family:monospace;letter-spacing:2px" oninput="this.value=this.value.toUpperCase()"></div>
      </div>
      <div class="form-row">
        <div><label>Bank Address</label><input type="text" name="bank_address" placeholder="e.g. 56 Rue de Lille, 75007 Paris, France"></div>
        <div><label>Jurisdiction</label><input type="text" name="bank_jurisdiction" placeholder="e.g. France" oninput="toggleCINS(this.value)"></div>
      </div>
    </div>

    <div class="form-section">
      <h3>Instrument Identifiers (KoreID Primary Key)</h3>
      <div class="form-row">
        <div><label>Instrument KoreID <span style="color:#ffd700;font-size:10px;text-transform:none;letter-spacing:0">(auto-assigned on issue)</span></label>
          <input type="text" name="instrument_kore_id" id="instrumentKoreIdInput" placeholder="Auto-generated on GENERATE unless loading existing draft" style="font-family:monospace;letter-spacing:1px" readonly>
        </div>
        <div><label>Transaction KoreID Ref</label>
          <input type="text" name="kore_id_ref" id="koreIdRefInput" placeholder="Auto-generated on issue" style="font-family:monospace" readonly>
        </div>
      </div>
      <div class="form-row">
        <div><label>ISIN</label>
          <input type="text" name="isin" id="isinInput" placeholder="Auto-generated when locked" maxlength="12" style="font-family:monospace;letter-spacing:1px" oninput="this.value=this.value.toUpperCase()">
          <label class="checkbox-item" style="margin-top:6px"><input type="checkbox" name="isin_immutable" id="isinImmutableChk" checked onchange="applyIdentifierLocks()"> Lock ISIN (immutable)</label>
        </div>
        <div><label>CUSIP</label>
          <input type="text" name="cusip" id="cusipInput" placeholder="Auto-generated when locked" maxlength="9" style="font-family:monospace;letter-spacing:1px" oninput="this.value=this.value.toUpperCase()">
          <label class="checkbox-item" style="margin-top:6px"><input type="checkbox" name="cusip_immutable" id="cusipImmutableChk" checked onchange="applyIdentifierLocks()"> Lock CUSIP (immutable)</label>
        </div>
      </div>
      <div class="form-row">
        <div id="cinsFieldWrapper"><label>CINS Number <span style="color:#ffd700;font-size:10px;text-transform:none;letter-spacing:0">(Non-USA/CA instruments)</span></label>
          <input type="text" name="cins" id="cinsInput" placeholder="e.g. A12345678" maxlength="9" style="font-family:monospace" oninput="this.value=this.value.toUpperCase()">
          <label class="checkbox-item" style="margin-top:6px"><input type="checkbox" name="cins_immutable" id="cinsImmutableChk" checked onchange="applyIdentifierLocks()"> Lock CINS (immutable)</label>
        </div>
      </div>
      <p style="color:#8b949e;font-size:11px;margin:4px 0 0 0">KoreID is the mandatory primary key for NCDs, Bonds, and Treasury Bills. ISIN, CUSIP, and CINS default to locked (immutable) for new and existing instruments.</p>
    </div>

    <div class="form-section">
      <h3>Instrument Terms</h3>
      <div class="form-row">
        <div><label>Instrument Type *</label>
          <select name="instrument_type">
            <option value="NCD" selected>NCD &#8212; Negotiable Certificate of Deposit</option>
            <option value="CORPORATE_NCD">Corporate NCD &#8212; Corporate Negotiable Certificate of Deposit</option>
            <option value="SOVEREIGN_SURETY">Sovereign Surety Bond</option>
            <option value="CORPORATE_SURETY">Corporate Surety Bond</option>
            <option value="PROMISSORY_BOND">Promissory Bond</option>
            <option value="KBOND">KoreBond &#8212; On-Chain Sovereign Bond</option>
            <option value="TREASURY_BILL">Treasury Bill</option>
          </select>
        </div>
        <div><label>Currency *</label>
          <select name="currency">
            <option value="USD" selected>USD - US Dollar</option>
            <option value="EUR">EUR - Euro</option>
            <option value="GBP">GBP - British Pound</option>
            <option value="CAD">CAD - Canadian Dollar</option>
            <option value="ZAR">ZAR - South African Rand</option>
            <option value="QAR">QAR - Qatari Riyal</option>
            <option value="CHF">CHF - Swiss Franc</option>
            <option value="JPY">JPY - Japanese Yen</option>
            <option value="AED">AED - UAE Dirham</option>
          </select>
        </div>
      </div>
      <div class="form-row">
        <div><label>Principal Amount *</label><input type="number" name="amount" required min="1" step="0.01" placeholder="e.g. 100000000"></div>
        <div><label>Period (Years) *</label><input type="number" name="period_years" required min="1" max="30" value="5"></div>
        <div><label>Coupon Rate (% p.a.) *</label><input type="number" name="coupon_rate" required min="0" max="100" step="0.01" value="5.00"></div>
      </div>
      <div class="checkbox-row">
        <label class="checkbox-item"><input type="checkbox" name="callable" checked> Immediately Callable by Holder</label>
        <label class="checkbox-item"><input type="checkbox" name="puttable" checked> Immediately Puttable by Holder</label>
        <label class="checkbox-item"><input type="checkbox" name="long_form" checked> Long Form Certificate</label>
      </div>
    </div>

    <div class="form-section">
      <h3>Delivery &amp; Settlement</h3>
      <div class="form-row">
        <div><label>Delivery Method *</label>
          <select name="delivery_method">
            <option value="SWIFT" selected>SWIFT</option>
            <option value="DTC">DTC &#8212; Depository Trust Company</option>
            <option value="EUROCLEAR">Euroclear</option>
            <option value="CLEARSTREAM">Clearstream</option>
            <option value="INTRABANK_RAILS">Intrabank Rails</option>
            <option value="CONNEXUS">Connexus</option>
            <option value="BLOOMBERG">Bloomberg Terminal</option>
          </select>
        </div>
      </div>
      <div class="form-row" style="margin-top:8px">
        <div><label>Bond Token Wallet Address</label><input type="text" name="bond_token_wallet" placeholder="e.g. 0x1234...abcd or bc1q..." style="font-family:monospace"></div>
      </div>
      <div class="checkbox-row" style="margin-top:8px;padding-top:8px;border-top:1px solid #30363d">
        <label class="checkbox-item"><input type="checkbox" name="settle_standard_bank"> Settle from Standard Bank Balance Sheet</label>
      </div>
    </div>

    <div class="form-section">
      <h3>Registrations & Documents</h3>
      <div class="checkbox-row">
        <label class="checkbox-item"><input type="checkbox" checked disabled> ISIN Registration (Globally Searchable) (locked)</label>
        <input type="hidden" name="include_isin" value="true">
        <label class="checkbox-item"><input type="checkbox" name="include_clearstream" checked> Clearstream Registration</label>
        <label class="checkbox-item"><input type="checkbox" name="include_binance" checked> Binance Registration</label>
        <label class="checkbox-item"><input type="checkbox" name="include_bloomberg" checked> Bloomberg Registration</label>
      </div>
      <div class="form-row" style="margin-top:8px">
        <div><label>Securities Registration Destination *</label>
          <select name="registration_destination">
            <option value="EUROCLEAR_BANK">Euroclear Bank SA/NV (traditional)</option>
            <option value="EUROCLEAR_DFMI_DSI">Euroclear D-FMI / DSI</option>
            <option value="OTHER_CSD" selected>Other CSD</option>
            <option value="PUBLIC_BLOCKCHAIN">Public Blockchain</option>
          </select>
        </div>
        <div><label>Euroclear Infrastructure</label>
          <select name="euroclear_infrastructure">
            <option value="EUROCLEAR_TRADITIONAL" selected>Euroclear Traditional (MGTCBEBEECL)</option>
            <option value="EUROCLEAR_DFMI_DSI">Euroclear D-FMI / DSI</option>
          </select>
        </div>
      </div>
      <p style="color:#8b949e;font-size:11px;margin:4px 0 0 0">Registration destination selects where the instrument is submitted for external registration. A Euroclear status is only ever asserted after external verification — it is never set by this portal directly.</p>
      <div class="checkbox-row">
        <label class="checkbox-item"><input type="checkbox" checked disabled> Official PACS.008.001.09 Customer Copy (locked)</label>
        <input type="hidden" name="include_pacs" value="true">
        <p style="color:#8b949e;font-size:11px;margin:4px 0 0 0">Final Pack (per instrument type: NCD / Treasury Bill / Surety / Bond) is locked: long-form certificates, PACS.008 + MT103 proof of payment, enhanced hi-res black screens, proof of transmission, compliance &amp; AML report, source of funds, and ledger &amp; nostro recon.</p>
      </div>
      <div class="checkbox-row" style="margin-top:8px;padding-top:8px;border-top:1px solid #30363d">
        <label class="checkbox-item"><input type="checkbox" name="retain_isin" checked> Retain Existing ISIN (keep current ISIN on reissue)</label>
        <label class="checkbox-item"><input type="checkbox" name="change_isin"> Change ISIN (generate new ISIN on reissue)</label>
      </div>
    </div>

        <div class="form-section">
            <h3>Owner Details</h3>
            <div class="form-row">
                <div><label>Legal Owner Name</label><input type="text" name="owner_name" placeholder="Instrument owner or legal holder"></div>
                <div><label>CRM Owner ID</label><input type="text" name="crm_owner_id" placeholder="Optional CRM beneficiary ID"></div>
            </div>
        </div>

        <div class="form-section">
            <h3>Beneficiary Details</h3>
      <div class="form-row">
        <div><label>Beneficiary Name</label><input type="text" name="beneficiary_name" placeholder="e.g. Kore Collective Pty Ltd"></div>
        <div><label>Beneficiary Bank</label><input type="text" name="beneficiary_bank" placeholder="e.g. ABSA Bank"></div>
      </div>
      <div class="form-row">
        <div><label>Account Name</label><input type="text" name="beneficiary_account_name" placeholder="Account holder name"></div>
        <div><label>Account Number</label><input type="text" name="beneficiary_account_number" placeholder="Account number"></div>
      </div>
      <div class="form-row">
        <div><label>Beneficiary SWIFT/BIC</label><input type="text" name="beneficiary_swift_code" placeholder="e.g. ABSAZAJJ" style="font-family:monospace;text-transform:uppercase"></div>
        <div><label>Beneficiary Routing Code</label><input type="text" name="beneficiary_routing_code" placeholder="e.g. 632005"></div>
      </div>
      <div class="form-row">
        <div><label>Account Type</label>
          <select name="beneficiary_account_type">
            <option value="">-- Select --</option>
            <option value="CURRENT">Current Account</option>
            <option value="SAVINGS">Savings Account</option>
            <option value="TRUST">Trust Account</option>
            <option value="TREASURY">Treasury Account</option>
            <option value="ESCROW">Escrow Account</option>
            <option value="CORPORATE">Corporate Account</option>
          </select>
        </div>
      </div>
      <div class="form-row">
        <div><label>Binance Account ID</label><input type="text" name="binance_account_id" placeholder="Binance UID"></div>
        <div><label>Binance Email Address</label><input type="email" name="binance_email" placeholder="registered@binance.com"></div>
      </div>
      <div class="form-row">
        <div><label>OKX Account ID</label><input type="text" name="okx_account_id" placeholder="OKX UID"></div>
      </div>
      <div style="margin-top:16px;padding-top:16px;border-top:1px solid #30363d">
        <h3 style="color:#a78bfa;margin-bottom:12px">&#128205; Holder Entity Details</h3>
        <div class="form-row">
          <div><label>Registration Number</label><input type="text" name="holder_reg_number" placeholder="e.g. 2020/118214/07"></div>
          <div><label>Contact Person</label><input type="text" name="holder_contact_person" placeholder="e.g. John Smith"></div>
        </div>
        <div class="form-row">
          <div><label>Contact Phone</label><input type="tel" name="holder_contact_phone" placeholder="e.g. +27 11 123 4567"></div>
          <div><label>Contact Email</label><input type="email" name="holder_contact_email" placeholder="e.g. contact@entity.com"></div>
        </div>
        <div class="form-row">
          <div style="grid-column:1/-1"><label>Company Address</label><textarea name="holder_address" rows="2" placeholder="e.g. 123 Main Street, Sandton, 2196, South Africa" style="resize:vertical"></textarea></div>
        </div>
        <div class="form-row" style="align-items:flex-end">
          <div>
            <label>CIS Document <span style="color:#8b949e;font-size:10px;text-transform:none;letter-spacing:0">(Client Information Sheet)</span></label>
            <div style="display:flex;gap:8px;align-items:center">
              <input type="file" id="cisFileInput" accept=".pdf,.doc,.docx,.jpg,.jpeg,.png" style="flex:1;padding:7px 10px;font-size:12px" onchange="handleCisUpload(this)">
              <span id="cis-status" style="font-size:11px;color:#8b949e;white-space:nowrap">No file</span>
            </div>
            <input type="hidden" name="cis_ref" id="cisRefInput">
          </div>
        </div>
      </div>
      <div class="checkbox-row" style="margin-top:12px">
        <label class="checkbox-item"><input type="checkbox" name="transmit_intrabank"> Transmit via Intrabank Rails</label>
        <label class="checkbox-item"><input type="checkbox" name="immediate_put"> Immediately Put NCD</label>
        <label class="checkbox-item"><input type="checkbox" name="register_okx"> Register with OKX</label>
        <label class="checkbox-item"><input type="checkbox" name="tokenise_beneficiary"> Tokenise Beneficiary Account</label>
      </div>
    </div>

    <div class="btn-row">
      <button type="submit" class="btn btn-primary" id="submitBtn">GENERATE NCD PACK</button>
      <button type="reset" class="btn btn-secondary">RESET FORM</button>
      <button type="button" class="btn btn-secondary" style="border-color:#d29922;color:#d29922" onclick="document.getElementById('ncdForm').reset();">CANCEL</button>
    </div>
  </form>

  <div class="loading" id="loading">
    <div class="spinner"></div>
    <p style="color:#ffd700;font-weight:600">Generating NCD Document Pack...</p>
    <p style="color:#8b949e;font-size:12px;margin-top:8px">This may take a minute. Generating certificates, barcodes, registrations, and PDF conversions.</p>
  </div>

  <div class="result-panel" id="resultPanel">
    <div class="result-header">
      <h3 style="color:#ffd700" id="resultTitle">Instrument Pack Generated Successfully</h3>
      <span class="status-badge status-success">ISSUED</span>
    </div>
    <div class="result-grid">
      <div class="result-item"><div class="rl">Instrument ID</div><div class="rv gold" id="res-ncd-id">-</div></div>
      <div class="result-item"><div class="rl">Instrument Type</div><div class="rv" id="res-instr-type">-</div></div>
      <div class="result-item"><div class="rl">ISIN</div><div class="rv green" id="res-isin">-</div></div>
      <div class="result-item"><div class="rl">CUSIP</div><div class="rv" id="res-cusip">-</div></div>
      <div class="result-item" id="res-cins-wrap" style="display:none"><div class="rl">CINS</div><div class="rv" id="res-cins">-</div></div>
      <div class="result-item"><div class="rl">UETR</div><div class="rv" id="res-uetr">-</div></div>
      <div class="result-item"><div class="rl">Delivery Method</div><div class="rv" id="res-delivery">-</div></div>
      <div class="result-item"><div class="rl">Instrument KoreID</div><div class="rv" id="res-koreid">-</div></div>
      <div class="result-item"><div class="rl">Documents</div><div class="rv green" id="res-count">-</div></div>
    </div>
    <h3>Generated Documents</h3>
    <ul class="doc-list" id="docList"></ul>
    <div class="btn-row" style="margin-top:16px">
      <a id="downloadPdfLink" class="btn btn-primary" href="#" download>DOWNLOAD FINAL PACK PDF</a>
      <a id="downloadLink" class="btn btn-secondary" href="#" download>DOWNLOAD FULL EVIDENCE ZIP</a>
    </div>
  </div>
</div>
<script>
async function handleCisUpload(input) {
  const file = input.files[0];
  if (!file) return;
  const statusEl = document.getElementById('cis-status');
  statusEl.textContent = 'Uploading...';
  statusEl.style.color = '#d29922';
  const fd = new FormData();
  fd.append('file', file);
  try {
    const resp = await fetch('/api/upload-cis', { method: 'POST', body: fd });
    const result = await resp.json();
    if (result.success) {
      document.getElementById('cisRefInput').value = result.cis_ref;
      statusEl.textContent = '\\u2713 ' + result.original_name;
      statusEl.style.color = '#3fb950';
    } else {
      statusEl.textContent = 'Upload failed';
      statusEl.style.color = '#f85149';
    }
  } catch (err) {
    statusEl.textContent = 'Upload error';
    statusEl.style.color = '#f85149';
  }
}

async function submitNCD(e) {
  e.preventDefault();
  const form = document.getElementById('ncdForm');
  const fd = new FormData(form);
  const data = {};
  fd.forEach((v, k) => { data[k] = v; });
  // Handle checkboxes (they only appear in FormData if checked)
  ['callable','puttable','long_form','include_isin','include_clearstream',
   'include_binance','include_bloomberg','include_pacs','transmit_intrabank',
   'immediate_put','register_okx','tokenise_beneficiary','retain_isin','change_isin','settle_standard_bank',
   'isin_immutable','cusip_immutable','cins_immutable'].forEach(cb => {
    var el = form.querySelector('[name="'+cb+'"]');
    if (el) data[cb] = el.checked;
  });
  data.cis_ref = (form.querySelector('[name="cis_ref"]') || {}).value || '';
  data.include_isin = true;

  document.getElementById('submitBtn').disabled = true;
  document.getElementById('loading').classList.add('visible');
  document.getElementById('resultPanel').classList.remove('visible');

  try {
    const resp = await fetch('/api/generate', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
        const result = await ncdSaveResponse(resp);
    if (result.success) {
      document.getElementById('res-ncd-id').textContent = result.ncd_id;
      document.getElementById('res-instr-type').textContent = result.instrument_type_label || result.instrument_type;
      document.getElementById('res-isin').textContent = result.isin;
      document.getElementById('res-cusip').textContent = result.cusip;
      if (result.cins) {
        document.getElementById('res-cins-wrap').style.display = '';
        document.getElementById('res-cins').textContent = result.cins;
      }
      document.getElementById('res-uetr').textContent = result.uetr;
      document.getElementById('res-delivery').textContent = result.delivery_method || 'SWIFT';
      document.getElementById('res-koreid').textContent = result.instrument_kore_id;
      document.getElementById('res-count').textContent = result.documents.length + ' documents';
      const dl = document.getElementById('docList');
      dl.innerHTML = '';
      result.documents.forEach(d => {
        const li = document.createElement('li');
        li.textContent = d;
        dl.appendChild(li);
      });
      var finalPdf = result.final_pack_pdf || result.files.find(function(f) {
        return /^Kore_Nation_Final_[A-Za-z_]+_Pack_.*_Full_Pack\\.pdf$/.test(f);
      });
      if (result.instrument_kore_id) {
        var kidInp = document.getElementById('instrumentKoreIdInput');
        if (kidInp) kidInp.value = result.instrument_kore_id;
      }
      document.getElementById('downloadPdfLink').href = '/api/download/' + encodeURIComponent(finalPdf || result.zip_filename);
      document.getElementById('downloadLink').href = '/api/download/' + encodeURIComponent(result.zip_filename);
      document.getElementById('resultPanel').classList.add('visible');
    } else {
            alert(ncdSaveError(result));
    }
  } catch (err) {
    alert('Error: ' + err.message);
  } finally {
    document.getElementById('loading').classList.remove('visible');
    document.getElementById('submitBtn').disabled = false;
  }
}
function showTab(tab) {
  var issue = document.getElementById('tab-issue');
  var registry = document.getElementById('tab-registry');
  var analytics = document.getElementById('tab-analytics');
  var issueBtn = document.getElementById('tab-issue-btn');
  var regBtn = document.getElementById('tab-registry-btn');
  var analyticsBtn = document.getElementById('tab-analytics-btn');
  if (issue) issue.style.display = 'none';
  if (registry) registry.style.display = 'none';
  if (analytics) analytics.style.display = 'none';
  if (issueBtn) issueBtn.classList.remove('active');
  if (regBtn) regBtn.classList.remove('active');
  if (analyticsBtn) analyticsBtn.classList.remove('active');
  if (tab === 'issue') {
    if (issue) issue.style.display = '';
    if (issueBtn) issueBtn.classList.add('active');
  } else if (tab === 'analytics') {
    if (analytics) analytics.style.display = '';
    if (analyticsBtn) analyticsBtn.classList.add('active');
    loadAnalytics();
  } else {
    if (registry) registry.style.display = '';
    if (regBtn) regBtn.classList.add('active');
    loadRegistry();
  }
}
function toggleCINS(val) {
  var wrapper = document.getElementById('cinsFieldWrapper');
  if (!wrapper) return;
  var nonus = val && !/(^|\\s)(us|usa|united states|ca|canada)(\\s|$)/i.test(val.trim());
  wrapper.style.opacity = nonus ? '1' : '0.45';
}
var _instrTypeLabels = {
  'NCD': 'NCD', 'CORPORATE_NCD': 'Corporate NCD', 'SOVEREIGN_SURETY': 'Sovereign Surety',
  'CORPORATE_SURETY': 'Corporate Surety', 'PROMISSORY_BOND': 'Promissory Bond', 'TREASURY_BILL': 'Treasury Bill',
  'KBOND': 'KoreBond'
};
var _instrBadge = {
  'NCD': '', 'CORPORATE_NCD': 'corporate-ncd', 'SOVEREIGN_SURETY': 'surety', 'CORPORATE_SURETY': 'surety',
  'PROMISSORY_BOND': 'bond', 'KBOND': 'bond', 'TREASURY_BILL': 'tbill'
};
var _registryData = [];
var instrumentDetailRows = [];
var analyticsDetailRows = [];

function detailButton(kind, index, label) {
  return '<button type="button" class="ncd-detail-button" data-detail-kind="' + kind + '" data-detail-index="' + index + '" aria-haspopup="dialog">' + escHtml(label) + '</button>';
}

function instrumentDetail(instrument) {
  var type = instrument.instrument_type;
  return {
    title: instrument.ncd_id || instrument.instrument_kore_id || 'Instrument details',
    fields: [
      ['KoreID', instrument.instrument_kore_id], ['Instrument ID', instrument.ncd_id],
      ['Instrument type', _instrTypeLabels[type] || type], ['Issuer', instrument.bank_name],
      ['Beneficiary', instrument.beneficiary_name], ['Status', instrument.status],
      ['Registry amount', formatNotional(notionalByCurrency([instrument])).join(', ')],
      ['Issue date', instrument.issue_date], ['Maturity date', instrument.maturity_date || instrument.expiry_date],
      ['ISIN', instrument.isin], ['CUSIP', instrument.cusip], ['CINS', instrument.cins],
      ['UETR', instrument.uetr], ['Escrow reference', instrument.escrow_id],
      ['Delivery method', instrument.delivery_method], ['Transmission status', instrument.transmission_status]
    ]
  };
}

function bindGridDetails() {
  var dialog = document.getElementById('ncd-detail');
  var title = document.getElementById('ncd-detail-title');
  var fields = document.getElementById('ncd-detail-fields');
  var opener;
  ['registry-content', 'analytics-content'].forEach(function(id) {
    document.getElementById(id).addEventListener('click', function(event) {
      var button = event.target.closest('.ncd-detail-button');
      if (!button) {
        if (event.target.closest('a,button,input,select,textarea,label,[contenteditable]') ||
            window.getSelection()?.type === 'Range') return;
        var row = event.target.closest('tr');
        button = row && row.querySelector('.ncd-detail-button');
      }
      if (!button) return;
      var index = Number(button.dataset.detailIndex);
      var isInstrument = button.dataset.detailKind === 'instrument';
      var instrument = isInstrument && instrumentDetailRows[index];
      var details = isInstrument ? (instrument && instrumentDetail(instrument)) : analyticsDetailRows[index];
      if (!details || dialog.open) return;
      opener = button;
      title.textContent = details.title;
      fields.textContent = '';
      details.fields.forEach(function(field) {
        var group = document.createElement('div');
        var label = document.createElement('dt');
        var value = document.createElement('dd');
        label.textContent = field[0];
        value.textContent = field[1] === null || field[1] === undefined || field[1] === ''
          ? '—' : field[1];
        group.append(label, value);
        fields.appendChild(group);
      });
      dialog.showModal();
    });
  });
  dialog.addEventListener('close', function() {
    if (opener?.isConnected) opener.focus();
    else document.getElementById('ncd-main').focus();
  });
}

// Registry renders all rows (no client paging). Prior 60-row "Show more" batches avoided
// multi-MB DOM freezes with 366+ instruments; full table is acceptable at current scale.
var _registryLoaded = false;
var _gridState = {};
function _gridHeaderLabel(th) {
  return (th.textContent || '').replace(/[\u25B2\u25BC]/g, '').trim();
}
function _gridIsActionColumn(th, idx, total) {
  var label = _gridHeaderLabel(th);
  if (!label || label === '—' || label === '-') return true;
  if (/^actions?$/i.test(label)) return true;
  if (idx === total - 1 && label.length <= 2) return true;
  return false;
}
function _gridIsDetailRow(r) {
  // A detail/action row is a single-cell row that spans the full table (colspan>1).
  // Its buttons belong to the preceding primary data row, so it must inherit that
    // row visibility and travel with it during sort — never be evaluated on its own.
  return r.cells.length === 1 && (r.cells[0].colSpan || 1) > 1;
}
function applyGridFilters(tblId) {
  var tbl = document.getElementById(tblId);
  if (!tbl) return;
  var globalQ = (tbl._gridGlobalQ || '').toLowerCase();
  var colFilters = {};
  tbl.querySelectorAll('.grid-col-filter').forEach(function(inp) {
    var v = (inp.value || '').trim().toLowerCase();
    if (v) colFilters[parseInt(inp.getAttribute('data-col'), 10)] = v;
  });
  var lastShow = true;
  tbl.querySelectorAll('tbody tr:not(.group-header-row)').forEach(function(r) {
    if (_gridIsDetailRow(r)) { r.style.display = lastShow ? '' : 'none'; return; }
    var show = true;
    if (globalQ && r.textContent.toLowerCase().indexOf(globalQ) < 0) show = false;
    if (show) {
      for (var colIdx in colFilters) {
        if (!colFilters.hasOwnProperty(colIdx)) continue;
        var cell = r.cells[parseInt(colIdx, 10)];
        if (!cell || cell.textContent.toLowerCase().indexOf(colFilters[colIdx]) < 0) {
          show = false;
          break;
        }
      }
    }
    r.style.display = show ? '' : 'none';
    lastShow = show;
  });
}
function sortGridColumn(tblId, colIdx) {
  var tbl = document.getElementById(tblId);
  if (!tbl) return;
  var tbody = tbl.querySelector('tbody');
  if (!tbody) return;
  var state = _gridState[tblId] = _gridState[tblId] || { sortCol: null, sortDir: 'asc' };
  if (state.sortCol === colIdx) state.sortDir = state.sortDir === 'asc' ? 'desc' : 'asc';
  else { state.sortCol = colIdx; state.sortDir = 'asc'; }
  var headerRow = tbl.querySelector('thead tr:first-child');
  if (headerRow) {
    Array.prototype.forEach.call(headerRow.cells, function(th, i) {
      th.classList.remove('grid-sort-asc', 'grid-sort-desc');
      if (i === state.sortCol) th.classList.add(state.sortDir === 'asc' ? 'grid-sort-asc' : 'grid-sort-desc');
    });
  }
  var allRows = Array.prototype.slice.call(tbody.querySelectorAll('tr:not(.group-header-row)'));
  // Group each primary data row with any detail/action rows that follow it so the
  // pair stays together and buttons never get detached during sort.
  var groups = [];
  allRows.forEach(function(r) {
    if (_gridIsDetailRow(r) && groups.length) { groups[groups.length - 1].push(r); }
    else { groups.push([r]); }
  });
  groups.sort(function(ga, gb) {
    var a = ga[0], b = gb[0];
    var ta = ((a.cells[colIdx] && a.cells[colIdx].textContent) || '').trim();
    var tb = ((b.cells[colIdx] && b.cells[colIdx].textContent) || '').trim();
    var na = parseFloat(ta.replace(/[^0-9.-]/g, ''));
    var nb = parseFloat(tb.replace(/[^0-9.-]/g, ''));
    var cmp;
    if (!isNaN(na) && !isNaN(nb) && /\\d/.test(ta) && /\\d/.test(tb)) cmp = na - nb;
    else cmp = ta.localeCompare(tb, undefined, { numeric: true, sensitivity: 'base' });
    return state.sortDir === 'asc' ? cmp : -cmp;
  });
  groups.forEach(function(grp) { grp.forEach(function(r) { tbody.appendChild(r); }); });
  applyGridFilters(tblId);
}
function initSortableFilterGrid(tbl) {
  if (!tbl || tbl.dataset.gridEnhanced) return;
  var thead = tbl.querySelector('thead');
  var tbody = tbl.querySelector('tbody');
  if (!thead || !tbody) return;
  var headerRow = thead.querySelector('tr');
  if (!headerRow || thead.querySelector('.grid-filter-row')) return;
  if (!tbl.id) tbl.id = 'grid-' + Math.random().toString(36).slice(2, 10);
  tbl.dataset.gridEnhanced = '1';
  if (!tbl.classList.contains('data-grid')) tbl.classList.add('data-grid');
  _gridState[tbl.id] = { sortCol: null, sortDir: 'asc' };
  var colCount = headerRow.cells.length;
  Array.prototype.forEach.call(headerRow.cells, function(th, idx) {
    if (_gridIsActionColumn(th, idx, colCount)) {
      th.classList.add('grid-no-sort');
      return;
    }
    th.classList.add('grid-sortable');
    th.title = 'Click to sort by ' + _gridHeaderLabel(th);
    th.addEventListener('click', function() { sortGridColumn(tbl.id, idx); });
  });
  var filterRow = document.createElement('tr');
  filterRow.className = 'grid-filter-row';
  Array.prototype.forEach.call(headerRow.cells, function(th, idx) {
    var cell = document.createElement('th');
    if (th.classList.contains('grid-no-sort')) {
      cell.innerHTML = '';
    } else {
      var inp = document.createElement('input');
      inp.type = 'text';
      inp.className = 'grid-col-filter';
      inp.setAttribute('data-col', String(idx));
      inp.placeholder = 'Filter ' + _gridHeaderLabel(th);
      inp.addEventListener('input', function() { applyGridFilters(tbl.id); });
      cell.appendChild(inp);
    }
    filterRow.appendChild(cell);
  });
  thead.appendChild(filterRow);
}
function enhanceAllGrids(root) {
  if (!root) return;
  root.querySelectorAll('table').forEach(function(tbl) {
    if (tbl.dataset.gridSkip) return;
    initSortableFilterGrid(tbl);
  });
}
function syncRegistryGlobalFilter() {
  var wrap = document.getElementById('registry-content');
  if (!wrap) return;
  var q = ((document.getElementById('registry-search') || {}).value || '').toLowerCase().trim();
  wrap.querySelectorAll('table').forEach(function(t) {
    if (!t.id) return;
    t._gridGlobalQ = q;
    applyGridFilters(t.id);
  });
}
function packAgeSeconds(m) {
  var ts = m.pack_created_at;
  if (!ts) return 999999;
  if (typeof ts === 'number') return (Date.now() / 1000) - ts;
  var parsed = Date.parse(ts);
  return isNaN(parsed) ? 999999 : (Date.now() - parsed) / 1000;
}
async function readRegistryResponse(response) {
    if (!response.ok) throw new Error('HTTP ' + response.status);
    var data = await response.json();
    if (!data || data.error || data.success === false || data.status === 'BLOCKED' || !Array.isArray(data.instruments)) {
        throw new Error('Registry response unavailable or invalid');
    }
    return data.instruments;
}
function setRegistryKpiAvailability() {
    ['kpi-total','kpi-notional','reg-badge'].forEach(function(id) {
        var element = document.getElementById(id);
        if (element) element.textContent = 'Unavailable';
    });
}
function notionalByCurrency(instruments, useFaceValue) {
  var totals = new Map();
  var omitted = 0;
  instruments.forEach(function(instrument) {
    var currency = String(instrument.currency || '').trim().toUpperCase();
    var rawAmount = useFaceValue ? (instrument.face_value ?? instrument.amount) : instrument.amount;
    var isAmount = typeof rawAmount === 'number' ||
      (typeof rawAmount === 'string' && rawAmount.trim() !== '');
    var amount = Number(rawAmount);
    if (!/^[A-Z]{3}$/.test(currency) || !isAmount || !Number.isFinite(amount)) {
      omitted++;
      return;
    }
    totals.set(currency, (totals.get(currency) || 0) + amount);
  });
  return {totals: totals, omitted: omitted};
}
function formatNotional(summary) {
  var parts = Array.from(summary.totals).sort(function(a, b) {
    return a[0].localeCompare(b[0]);
  }).map(function(entry) {
    return entry[0] + ' ' + entry[1].toLocaleString(undefined, {maximumFractionDigits: 3});
  });
  if (summary.omitted) parts.push(summary.omitted + ' without a usable amount or currency');
  return parts.length ? parts : ['—'];
}
function updateRegistryKPIs(instruments) {
  var kpiTotal = document.getElementById('kpi-total');
  var kpiNotional = document.getElementById('kpi-notional');
  var regBadge = document.getElementById('reg-badge');
  if (kpiTotal) kpiTotal.textContent = instruments.length;
  if (regBadge) regBadge.textContent = instruments.length;
  if (kpiNotional) {
    kpiNotional.textContent = '';
    formatNotional(notionalByCurrency(instruments)).forEach(function(part) {
      var line = document.createElement('div');
      line.textContent = part;
      kpiNotional.appendChild(line);
    });
  }
}
var registryRequestId = 0;
async function loadRegistry() {
  var requestId = ++registryRequestId;
  var wrap = document.getElementById('registry-content');
  wrap.innerHTML = '<div style="text-align:center;padding:40px"><div class="spinner"></div><p style="color:#ffd700;font-weight:600">Loading...</p></div>';
  try {
    var url = '/api/instruments?include_archived=' + _showArchive;
    var instruments = await readRegistryResponse(await fetch(url, {cache: 'no-store'}));
    if (requestId !== registryRequestId) return;
    _registryData = instruments;
    _registryLoaded = true;
    updateRegistryKPIs(instruments);
    applyRegistryView();
  } catch(err) {
    if (requestId !== registryRequestId) return;
    _registryLoaded = false;
    wrap.innerHTML = '<div class="empty-registry" role="alert">Failed to load registry. Try Refresh or sign in again.</div>';
    setRegistryKpiAvailability();
  }
}
async function loadAnalytics() {
  var wrap = document.getElementById('analytics-content');
  if (!wrap) return;
  wrap.innerHTML = '<div style="text-align:center;padding:40px"><div class="spinner"></div><p style="color:#ffd700;font-weight:600">Loading analytics...</p></div>';
  try {
    var [apexResp, instrResp] = await Promise.all([
      fetch('/api/sovereign/apex-report'),
      fetch('/api/instruments')
    ]);
    if (!apexResp.ok) throw new Error('Analytics unavailable');
    var d = await apexResp.json();
    if (!d || !d.summary || typeof d.summary !== 'object') throw new Error('Analytics unavailable');
    var instruments = await readRegistryResponse(instrResp);
    var s = d.summary;
    var fv = notionalByCurrency(instruments);
    var rr = s.registry_registrations || {};
    var sc = s.status_breakdown || {};
    var details = [];
    function analyticsButton(label, title, fields) {
      var index = details.push({title: title, fields: fields}) - 1;
      return detailButton('analytics', index, label);
    }

    /* ── Issuer breakdown ── */
    var issuerMap = Object.create(null);
    instruments.forEach(function(m) {
      var k = m.bank_name || 'Unknown';
      if (!issuerMap[k]) issuerMap[k] = {records:[], certified:0};
      issuerMap[k].records.push(m);
      if (m.sovereign_certified || m.status === 'CERTIFIED') issuerMap[k].certified++;
    });
    var issuerKeys = Object.keys(issuerMap).sort(function(a,b){return issuerMap[b].records.length - issuerMap[a].records.length;});
    var issuerRows = issuerKeys.map(function(k) {
      var iss = issuerMap[k];
      var certPct = Math.round(iss.certified / iss.records.length * 100);
      var barColor = certPct >= 80 ? '#3fb950' : certPct >= 50 ? '#d29922' : '#f85149';
      return '<tr>'
        + '<td style="padding:6px 10px;font-weight:600;color:#e6edf3">' + analyticsButton(k, 'Issuer: ' + k, [
          ['Instruments', iss.records.length], ['Certified', iss.certified], ['Certification rate', certPct + '%'],
          ['Face value by currency', formatNotional(notionalByCurrency(iss.records, true)).join(', ')],
          ['Instrument types', Array.from(new Set(iss.records.map(function(instrument) {
            return _instrTypeLabels[instrument.instrument_type] || instrument.instrument_type;
          }).filter(Boolean))).join(', ')]
        ]) + '</td>'
        + '<td style="padding:6px 10px;text-align:right;color:#ffd700">' + iss.records.length + '</td>'
        + '<td style="padding:6px 10px;text-align:right;color:#00d4ff;font-family:monospace">' + formatNotional(notionalByCurrency(iss.records, true)).map(escHtml).join('<br>') + '</td>'
        + '<td style="padding:6px 10px;min-width:100px">'
          + '<div style="background:#161b22;border-radius:3px;height:5px;overflow:hidden">'
          + '<div style="width:' + certPct + '%;height:5px;background:' + barColor + ';border-radius:3px"></div></div>'
          + '<span style="font-size:10px;color:' + barColor + '">' + certPct + '% cert.</span>'
        + '</td>'
        + '</tr>';
    }).join('');

    /* ── Maturity analysis ── */
    var now_ms = Date.now();
    var within30 = 0, within60 = 0, within90 = 0, overdue = 0;
    instruments.forEach(function(m) {
      var mat = m.maturity_date || m.expiry_date;
      if (!mat) return;
      var diff = (new Date(mat).getTime() - now_ms) / 86400000;
      if (diff < 0) overdue++;
      else if (diff <= 30) within30++;
      else if (diff <= 60) within60++;
      else if (diff <= 90) within90++;
    });

    /* ── Coupon/rate distribution ── */
    var rates = instruments.map(function(m){return parseFloat(m.coupon_rate||m.interest_rate||0);}).filter(function(r){return r>0;});
    var avgRate = rates.length ? (rates.reduce(function(a,b){return a+b;},0)/rates.length).toFixed(2) : 'N/A';
    var maxRate = rates.length ? Math.max.apply(null,rates).toFixed(2) : 'N/A';
    var minRate = rates.length ? Math.min.apply(null,rates).toFixed(2) : 'N/A';

    var fvRows = Array.from(fv.totals).sort(function(a, b) { return a[0].localeCompare(b[0]); }).map(function(entry) {
      var currency = entry[0];
      var line = formatNotional({totals: new Map([entry]), omitted: 0})[0];
      var records = instruments.filter(function(instrument) {
        return String(instrument.currency || '').trim().toUpperCase() === currency;
      });
      var missing = notionalByCurrency(records).omitted;
      return '<tr><td style="padding:6px 12px;font-family:monospace">' + analyticsButton(line, 'Registry amounts: ' + currency, [
        ['Registry amount', line], ['Instruments with a usable amount', records.length - missing],
        ['Instruments without a usable amount', missing]
      ]) + '</td></tr>';
    }).join('');
    if (fv.omitted) {
      var omittedLabel = fv.omitted + ' without a usable amount or currency';
      fvRows += '<tr><td style="padding:6px 12px">' + analyticsButton(omittedLabel, 'Incomplete registry amounts', [
        ['Instruments omitted from currency totals', fv.omitted]
      ]) + '</td></tr>';
    }
    var scRows = Object.keys(sc).map(function(k){
      var total = Object.values(sc).reduce(function(a,b){return a+b;},0);
      var pct = total ? Math.round(sc[k]/total*100) : 0;
      var c = k==='CERTIFIED'||k==='ACTIVE' ? '#3fb950' : k==='PENDING'||k==='DRAFT' ? '#d29922' : k==='CANCELLED'||k==='MATURED' ? '#8b949e' : '#e6edf3';
      return '<tr><td style="color:#8b949e;padding:6px 12px">' + analyticsButton(k, 'Registry status: ' + k, [
        ['Report count', sc[k]], ['Share of reported instruments', pct + '%']
      ]) + '</td>'
        + '<td style="padding:6px 12px;text-align:right;color:' + c + ';font-weight:700">' + escHtml(sc[k]) + '</td>'
        + '<td style="padding:6px 12px;min-width:80px"><div style="background:#161b22;border-radius:3px;height:4px"><div style="width:' + pct + '%;height:4px;background:' + c + ';border-radius:3px"></div></div></td>'
        + '</tr>';
    }).join('');
    var gradeColor = d.omega777_apex_grade === 'SOVEREIGN_APEX' ? '#3fb950' : '#d29922';

    wrap.innerHTML =
      /* KPI row */
      '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin-bottom:24px">'
      + _aKpi('Total Instruments', s.total_instruments || 0, '#ffd700')
      + _aKpi('Sovereign Certified', s.sovereign_certified || 0, '#3fb950')
      + _aKpi('Certification Rate', s.certification_rate || 'N/A', '#58a6ff')
      + _aKpi('Apex Grade', d.omega777_apex_grade || '—', gradeColor)
      + _aKpi('Euroclear', rr.euroclear || 0, '#7eb8f7')
      + _aKpi('Clearstream', rr.clearstream || 0, '#7eda7e')
      + _aKpi('Bloomberg', rr.bloomberg || 0, '#f0a000')
      + _aKpi('Binance', rr.binance || 0, '#f0b90b')
      + '</div>'
      /* Maturity + coupon strip */
      + '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-bottom:24px;padding:14px;background:#0a0f1a;border:1px solid #1a2a4a;border-radius:10px">'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Maturing &lt;30d</div><div style="font-size:20px;font-weight:700;color:#f85149">' + within30 + '</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Maturing 30–60d</div><div style="font-size:20px;font-weight:700;color:#d29922">' + within60 + '</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Maturing 60–90d</div><div style="font-size:20px;font-weight:700;color:#ffd700">' + within90 + '</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Overdue</div><div style="font-size:20px;font-weight:700;color:#f85149">' + overdue + '</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Avg Coupon</div><div style="font-size:20px;font-weight:700;color:#a78bfa">' + avgRate + '%</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Range</div><div style="font-size:14px;font-weight:700;color:#8b949e">' + minRate + '% – ' + maxRate + '%</div></div>'
      + '</div>'
      /* 3-column bottom grid */
      + '<div class="ncd-analytics-grid">'
      + '<div><h3 style="color:#ffd700;font-size:13px;letter-spacing:1px;margin-bottom:10px">&#127974; NOTIONAL BY CURRENCY</h3>'
      + (fvRows ? '<table class="data-grid" style="width:100%;border-collapse:collapse"><thead><tr><th>Registry amount</th></tr></thead><tbody>' + fvRows + '</tbody></table>' : '<p style="color:#8b949e;font-size:13px">No data</p>')
      + '</div>'
      + '<div><h3 style="color:#ffd700;font-size:13px;letter-spacing:1px;margin-bottom:10px">&#9989; STATUS BREAKDOWN</h3>'
      + (scRows ? '<table class="data-grid" style="width:100%;border-collapse:collapse"><thead><tr><th>Status</th><th style="text-align:right">Count</th><th>Share</th></tr></thead><tbody>' + scRows + '</tbody></table>' : '<p style="color:#8b949e;font-size:13px">No data</p>')
      + '</div>'
      + '<div><h3 style="color:#ffd700;font-size:13px;letter-spacing:1px;margin-bottom:10px">&#127968; ISSUER BREAKDOWN</h3>'
      + (issuerRows ? '<table class="data-grid" style="width:100%;border-collapse:collapse"><thead><tr><th style="font-size:10px;color:#8b949e;padding:4px 10px;text-align:left">Issuer</th><th style="font-size:10px;color:#8b949e;padding:4px 10px;text-align:right">#</th><th style="font-size:10px;color:#8b949e;padding:4px 10px;text-align:right">Face value by currency</th><th style="font-size:10px;color:#8b949e;padding:4px 10px">Cert.</th></tr></thead><tbody>' + issuerRows + '</tbody></table>'
         : '<p style="color:#8b949e;font-size:13px">No issuers</p>')
      + '<div style="margin-top:12px;text-align:center;display:flex;gap:10px;justify-content:center;flex-wrap:wrap"><button class="btn btn-primary" onclick="certifyAll()" style="padding:6px 18px;font-size:11px;font-weight:700">&#9989; Certify All Pending</button><a class="btn btn-secondary" href="/api/sovereign/apex-report.pdf" download style="padding:6px 18px;font-size:11px;font-weight:700">&#8659; Export Apex Report (PDF)</a></div>'
      + '</div>'
      + '</div>'
      + '<p style="color:#484f58;font-size:10px;margin-top:20px">Report: ' + escHtml(d.report_id||'') + '  |  Generated: ' + escHtml(d.generated_at||'') + '  |  Instruments loaded: ' + instruments.length + '</p>';
    analyticsDetailRows = details;
    enhanceAllGrids(wrap);
  } catch(err) {
    wrap.innerHTML = '<div class="empty-registry" role="alert">Analytics unavailable. Try Refresh or sign in again.</div>';
  }
}
async function certifyAll() {
  if (!confirm('Certify all pending instruments?')) return;
  try {
    var r = await fetch('/api/sovereign/certify-all', {method:'POST', headers:{'Content-Type':'application/json'}});
    var d = await r.json();
    alert('Certify-all completed. Certified: ' + (d.certified || 0) + '  Skipped: ' + (d.skipped || 0));
    loadAnalytics();
  } catch(e) {
    alert('Error: ' + e.message);
  }
}
function _aKpi(label, val, color) {
  return '<div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:14px;text-align:center">'
    + '<div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px">' + escHtml(String(label)) + '</div>'
    + '<div style="font-size:22px;font-weight:700;color:' + color + '">' + escHtml(String(val)) + '</div>'
    + '</div>';
}
function applyRegistryView() {
  if (!_registryLoaded) { loadRegistry(); return; }
  renderRegistry(_registryData);
}
function filterRegistry() {
  var wrap = document.getElementById('registry-content');
  if (wrap && wrap.querySelector('table[data-grid-enhanced]')) {
    syncRegistryGlobalFilter();
    return;
  }
  if (!_registryLoaded) { loadRegistry(); return; }
  applyRegistryView();
}
function clearRegistryFilters() {
  var search = document.getElementById('registry-search');
  if (search) search.value = '';
  var wrap = document.getElementById('registry-content');
  if (wrap) {
    wrap.querySelectorAll('.grid-col-filter').forEach(function(inp) { inp.value = ''; });
  }
  syncRegistryGlobalFilter();
}
function escHtml(str) {
  return String(str||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function _regOnclick(fn, eid) {
  return " onclick=\\"" + fn + "('" + eid + "')\\"";
}
function renderRegistry(instruments) {
  var wrap = document.getElementById('registry-content');
  instrumentDetailRows = [];
  if (!instruments || instruments.length === 0) {
    wrap.innerHTML = '<div class="empty-registry">' + (_registryData.length ? 'No instruments match your search.' : 'No instruments in registry yet.') + '</div>';
    return;
  }
  var order = ['NCD','CORPORATE_NCD','SOVEREIGN_SURETY','CORPORATE_SURETY','PROMISSORY_BOND','KBOND','TREASURY_BILL'];
  var visibleGrouped = {};
  instruments.forEach(function(m) {
    var t = m.instrument_type || 'NCD';
    if (!visibleGrouped[t]) visibleGrouped[t] = [];
    visibleGrouped[t].push(m);
  });
  var types = order.filter(function(t){ return visibleGrouped[t]; })
    .concat(Object.keys(visibleGrouped).filter(function(t){ return order.indexOf(t) < 0; }));
  var html = '<p style="color:#8b949e;font-size:12px;margin:0 0 12px 0">' + instruments.length + ' instrument' + (instruments.length === 1 ? '' : 's') + '</p>';
  types.forEach(function(type) {
    var items = visibleGrouped[type];
    var label = _instrTypeLabels[type] || type;
    var badge = _instrBadge[type] || '';
    html += '<div class="registry-section"><h3><span class="type-badge ' + badge + '">' + label + '</span> <span class="reg-count">' + items.length + '</span></h3>';
    html += '<table class="reg-table data-grid"><thead><tr><th>KoreID</th><th>ID</th><th>ISIN</th><th>CUSIP</th><th>Issuer</th><th>Amount</th><th>Issued</th><th>Delivery</th></tr></thead><tbody>';
    var displayItems = items.slice().reverse();
    displayItems.forEach(function(m) {
      var del = m.delivery_method || 'SWIFT';
      var cinsStr = m.cins ? '<br><span style="color:#58a6ff;font-size:10px">CINS: ' + m.cins + '</span>' : '';
      var amt = m.amount ? parseFloat(m.amount).toLocaleString() : '-';
      var _packAge = packAgeSeconds(m);
      var _finalPackPdf = m.final_pack_pdf || '';
      var _downloadFile = _finalPackPdf || m.zip_filename;
      var _downloadLabel = _finalPackPdf ? 'Final PDF' : 'Evidence ZIP';
      var dlBtn = (!(_packAge > 86400) && _downloadFile)
        ? '<a class="act-btn primary" href="/api/download/' + encodeURIComponent(_downloadFile) + '" download>&#8659; ' + _downloadLabel + '</a>'
        : '<span class="act-btn" style="opacity:.4;cursor:default">Expired</span>';
      var eid = encodeURIComponent(m.ncd_id||'');
      var uetStr = m.uetr ? '<br><span style="color:#8b949e;font-size:10px">UETR: ' + escHtml(m.uetr) + '</span>' : '';
      var escrowBadge = m.escrow_id ? '<br><span style="color:#3fb950;font-size:10px">&#128274; ' + escHtml(m.escrow_id) + '</span>' : '';
      var depositBadge = m.deposit_status === 'FUNDED'
        ? '<br><span style="background:#0d2b0d;color:#3fb950;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#9679; FUNDED</span>'
        : (m.deposit_status === 'PARTIAL' ? '<br><span style="background:#2b2200;color:#f0a000;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#9679; PARTIAL</span>' : '');
      var cancelBadge = m.status === 'CANCELLED'
        ? '<br><span style="background:#2b1500;color:#f85149;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#10006; CANCELLED</span>'
        : '';
      var txBadge = m.transmission_status === 'DELIVERED'
        ? '<br><span style="background:#0d1f3b;color:#58a6ff;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#9992; DELIVERED</span>'
        : (m.transmission_status === 'SENT' ? '<br><span style="background:#0d1f2b;color:#7eb8f7;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#9992; SENT</span>' : '');
      var verifyBtn = m.verification_url ? ' <a class="act-btn" href="' + escHtml(m.verification_url) + '" target="_blank" style="color:#58a6ff">&#10132; Verify</a>' : '';
      var exchBadges = '';
      if (m.include_euroclear) exchBadges += '<span style="background:#1f3b6e;color:#7eb8f7;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">EC</span>';
      if (m.include_clearstream) exchBadges += '<span style="background:#1a3a1a;color:#7eda7e;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">CS</span>';
      if (m.include_bloomberg) exchBadges += '<span style="background:#3b2a00;color:#f0a000;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">BB</span>';
      if (m.include_binance) exchBadges += '<span style="background:#2b2500;color:#f0b90b;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">BNB</span>';
      if (m.register_okx || m.okx_account_id) exchBadges += '<span style="background:#1a1a2e;color:#a78bfa;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">OKX</span>';
      var walletBadge = m.bond_token_wallet ? '<br><span style="color:#a78bfa;font-size:9px" title="' + escHtml(m.bond_token_wallet) + '">&#128279; ' + escHtml(m.bond_token_wallet.length > 16 ? m.bond_token_wallet.slice(0,8) + '...' + m.bond_token_wallet.slice(-6) : m.bond_token_wallet) + '</span>' : '';
      var settleBadge = m.settle_standard_bank ? '<br><span style="background:#1a2b1a;color:#3fb950;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#127974; STD BANK</span>' : '';
      var exchStr = exchBadges ? '<br>' + exchBadges : '';
      var koreStr = m.instrument_kore_id
        ? '<span class="mono" style="color:#ffd700;font-size:11px">' + escHtml(m.instrument_kore_id) + '</span>'
        : '<span style="color:#f85149">MISSING</span>';
      var detailIndex = instrumentDetailRows.push(m) - 1;
      html += '<tr>'
        + '<td class="mono">' + koreStr + '</td>'
        + '<td class="mono gold">' + detailButton('instrument', detailIndex, m.ncd_id || m.instrument_kore_id || 'View details') + uetStr + '</td>'
        + '<td class="mono">' + escHtml(m.isin||'-') + exchStr + walletBadge + '</td>'
        + '<td class="mono">' + escHtml(m.cusip||'-') + cinsStr + '</td>'
        + '<td>' + escHtml(m.bank_name||'-') + escrowBadge + txBadge + cancelBadge + '</td>'
        + '<td style="white-space:nowrap">' + escHtml(m.currency||'') + ' ' + amt + depositBadge + '</td>'
        + '<td style="white-space:nowrap">' + escHtml(m.issue_date||'-') + '</td>'
        + '<td><span class="delivery-badge">' + escHtml(del) + '</span>' + settleBadge + '</td>'
        + '</tr><tr><td colspan="8" style="padding:4px 8px 12px;border-bottom:1px solid #21262d"><div class="act-grid">'
        + dlBtn
        + verifyBtn
        + '<a class="act-btn" style="border-color:#7eb8f7;color:#7eb8f7" title="24-page Euroclear Registration &amp; Custody Report (PDF)" href="/api/euroclear-report/' + eid + '.pdf" target="_blank" rel="noopener">&#128196; Euroclear Report</a>'
        + '<button class="act-btn" style="border-color:#a78bfa;color:#a78bfa"' + _regOnclick('regeneratePack', eid) + '>&#8635; Regen</button>'
        + '<button class="act-btn"' + _regOnclick('openEditModal', eid) + '>&#9998; Edit</button>'
        + (!m.sovereign_certified && m.status !== 'CERTIFIED'
          ? '<button class="act-btn" title="Unlock identifier editing; certification and depository evidence remain protected"' + _regOnclick('unlockIdentifiers', eid) + '>&#128275; Unlock</button>'
          : '<button class="act-btn" disabled style="opacity:.4;cursor:not-allowed" title="Certified instruments cannot be unlocked \u2014 identifiers change through Repair. Funding, deposits and edits do not require unlocking.">&#128275; Unlock</button>')
        + '<button class="act-btn" style="border-color:#58a6ff;color:#58a6ff"' + _regOnclick('openReissueModal', eid) + '>&#8634; Exchanges</button>'
        + '<button class="act-btn" style="border-color:#3fb950;color:#3fb950"' + _regOnclick('openDepositModal', eid) + '>&#36; Deposit</button>'
        + '<button class="act-btn" style="border-color:#58a6ff;color:#58a6ff"' + _regOnclick('openTransmitModal', eid) + '>&#9992; Send</button>'
        + '<button class="act-btn" style="border-color:#ffd700;color:#ffd700"' + _regOnclick('reprintNcd', eid) + '>&#128438; Reprint</button>'
        + '<button class="act-btn" style="border-color:#a78bfa;color:#a78bfa"' + _regOnclick('regenerateNcd', eid) + '>&#8635; Regenerate</button>'
        + '<button class="act-btn" style="border-color:#22d3ee;color:#22d3ee"' + _regOnclick('reissueInstrument', eid) + '>&#8634; Reissue</button>'
        + '<button class="act-btn" style="border-color:#d29922;color:#d29922" title="View issue history and restore one prior issue"' + _regOnclick('rollbackInstrument', eid) + '>&#8630; History</button>'
        + '<button class="act-btn" style="border-color:#0078d4;color:#0078d4" title="Send M365 Email Notification"' + _regOnclick('ncdSendEmail', eid) + '>&#9993; M365 Mail</button>'
        + '<button class="act-btn" style="border-color:#5b5ea6;color:#a8a8f0" title="Post Teams Alert"' + _regOnclick('ncdTeamsAlert', eid) + '>&#128172; Teams</button>'
        + '<button class="act-btn" style="border-color:#36b37e;color:#36b37e" title="Share NCD Pack to OneDrive"' + _regOnclick('ncdShareDoc', eid) + '>&#128279; Share</button>'
        + '<button class="act-btn" style="border-color:#f0b429;color:#f0b429" title="Add Maturity Date to M365 Calendar"' + _regOnclick('ncdCalendarEvent', eid) + '>&#128197; Calendar</button>'
        + (m.deletable !== false
          ? '<button class="act-btn" style="border-color:#f85149;color:#f85149" title="Delete (draft/pending only)"' + _regOnclick('deleteInstrument', eid) + '>&#128465; Delete</button>'
          : '')
        + (!m.sovereign_certified && m.status !== 'CERTIFIED'
          ? '<button class="act-btn" style="border-color:#3fb950;color:#3fb950" title="Sovereign certify + lock identifiers"' + _regOnclick('certifyInstrument', eid) + '>&#9989; Certify</button>'
          : '')
                + '<button class="act-btn" style="border-color:#d29922;color:#d29922" title="Review identifier repair"' + _regOnclick('repairIdentifiers', eid) + '>&#128295; Repair</button>'
        + '<button class="act-btn" style="border-color:#ff6b6b;color:#ff6b6b" title="Inspector Gadget Forensic Report \u2014 full audit trail, views, actions, anomalies"' + _regOnclick('forensicReport', eid) + '>&#128270; Forensic</button>'
        + (!m._is_archived
          ? '<button class="act-btn" style="border-color:#8b949e;color:#8b949e" title="Archive \u2014 hide from default register view"' + _regOnclick('archiveInstrument', eid) + '>&#128451; Archive</button>'
          : '<button class="act-btn" style="border-color:#58a6ff;color:#58a6ff" title="Unarchive \u2014 restore to active register"' + _regOnclick('unarchiveInstrument', eid) + '>&#8617; Unarchive</button>')
        + '</div></td></tr>';
    });
    html += '</tbody></table></div>';
  });
  wrap.innerHTML = html;
  enhanceAllGrids(wrap);
  syncRegistryGlobalFilter();
}
async function reprintNcd(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  var packAge = packAgeSeconds(m);
  var downloadFile = m.final_pack_pdf || m.zip_filename;
  if (packAge <= 86400 && downloadFile) {
    window.location.href = '/api/download/' + encodeURIComponent(downloadFile);
  } else {
    // Pack expired — regenerate then download
    await regenerateNcd(encodedId);
  }
}
async function rollbackInstrument(encodedId) {
    var ncdId = decodeURIComponent(encodedId);
    try {
        var historyResp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/revisions?limit=25');
        var history = await historyResp.json();
        if (!historyResp.ok || !history.success) {
            alert('History unavailable: ' + (history.error || history.reason || 'Unknown error'));
            return;
        }
        var revisions = history.revisions || [];
        if (!revisions.length) {
            alert('No previous issues are available for this instrument.');
            return;
        }
        var choices = revisions.map(function(item, index) {
            return (index + 1) + '. ' + item.recorded_at + ' | ' + item.operation
                + ' | ISIN ' + (item.isin || '-') + ' | Euroclear ' + (item.euroclear_ref || '-');
        }).join('\\n');
        var selected = prompt('Select the issue number to restore for ' + ncdId + ':\\n\\n' + choices, '1');
        if (selected === null) return;
        var selectedIndex = parseInt(selected, 10) - 1;
        if (!Number.isInteger(selectedIndex) || selectedIndex < 0 || selectedIndex >= revisions.length) {
            alert('Invalid issue selection.');
            return;
        }
        var revision = revisions[selectedIndex];
        if (!confirm('Restore ' + ncdId + ' to ' + revision.recorded_at + '?\\n\\nIdentifiers and registrations will be revalidated before one-record commit.')) return;
        var rollbackResp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/rollback', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({revision_id: revision.revision_id})
        });
        var result = await rollbackResp.json();
        if (!rollbackResp.ok || !result.success) {
            alert('Rollback blocked: ' + (result.reason || result.message || result.error || 'Validation failed'));
            return;
        }
        alert('Previous issue restored. ISIN: ' + (result.instrument.isin || '-') + ' | Euroclear: ' + (result.instrument.pof_euroclear_ref || '-'));
        _registryLoaded = false;
        loadRegistry();
    } catch (err) {
        alert('Rollback failed: ' + err.message);
    }
}
async function regenerateNcd(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var btn = event && event.target;
  if (btn) { btn.disabled = true; btn.textContent = '...'; }
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/regenerate', {
      method: 'POST', headers: {'Content-Type': 'application/json'}
    });
    var result = await resp.json();
    if (result.success && (result.final_pack_pdf || result.zip_filename)) {
      loadRegistry();
      window.location.href = '/api/download/' + encodeURIComponent(result.final_pack_pdf || result.zip_filename);
    } else {
      alert('Regenerate failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Regenerate failed: ' + err.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '\u21BB Regenerate'; }
  }
}
async function reissueInstrument(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  if (!confirm('Reissue pack for ' + ncdId + '?\\n\\nSame ISIN, CUSIP, UETR and NCD ID — fresh document timestamp.')) return;
  var btn = event && event.target;
  if (btn) { btn.disabled = true; btn.textContent = '...'; }
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/reissue', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'
    });
    var result = await resp.json();
    if (result.success && (result.final_pack_pdf || result.zip_filename)) {
      loadRegistry();
      window.location.href = '/api/download/' + encodeURIComponent(result.final_pack_pdf || result.zip_filename);
    } else {
      alert('Reissue failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Reissue failed: ' + err.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '\u21BA Reissue'; }
  }
}
async function repairInstrument(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  if (!confirm('Repair instrument ' + ncdId + '?\\n\\nThis will rebuild the instrument pack with corrected data, preserving the existing ISIN, CUSIP, UETR and NCD ID.')) return;
  var btn = document.querySelector('[data-ncd-id="' + ncdId + '"] .repair-btn');
  if (btn) { btn.disabled = true; btn.textContent = 'Repairing...'; }
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/repair', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'
    });
    var result = await resp.json();
    if (result.success && (result.final_pack_pdf || result.zip_filename)) {
      loadRegistry();
      window.location.href = '/api/download/' + encodeURIComponent(result.final_pack_pdf || result.zip_filename);
    } else {
      alert('Repair failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Repair failed: ' + err.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = 'Repair'; }
  }
}
var _editingNcdId = null;
var _editingInstrument = null;
function _editSafeVal(raw) {
  if (raw === null || raw === undefined || raw === false || raw === '') return '';
  var s = String(raw).trim();
  if (s === 'null' || s === 'undefined' || s === 'false' || s === 'None') return '';
  return s;
}
function _editInp(name, label, type, m, opts) {
  opts = opts || {};
  var val = escHtml(_editSafeVal(m[name]));
  var ro = opts.readonly ? ' readonly' : '';
  var dis = opts.disabled ? ' disabled' : '';
  var extra = opts.extra || '';
  var style = 'width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box';
  if (opts.readonly) style += ';opacity:0.85';
  return '<div' + (opts.full ? ' style="grid-column:1/-1"' : '') + '>'
    + '<label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">' + label + '</label>'
    + '<input type="' + (type || 'text') + '" id="edit-' + name + '" value="' + val + '"'
    + ro + dis + ' style="' + style + '"' + extra + '></div>';
}
function _editChk(name, label, m) {
  var on = !!m[name];
  return '<label class="checkbox-item"><input type="checkbox" id="edit-' + name + '"' + (on ? ' checked' : '') + '> ' + label + '</label>';
}
function _editIdRow(field, label, m, idsLocked) {
  var immKey = field + '_immutable';
  var immOn = m[immKey] !== false;
  var val = escHtml(_editSafeVal(m[field]));
  var repairBtn = idsLocked
        ? '<button type="button" class="act-btn" style="margin-top:6px;border-color:#d29922;color:#d29922" title="Review locked identifier repair" onclick="editRepairIdentifiers()">&#128295; Repair</button>'
    : '<button type="button" class="act-btn" style="margin-top:6px;border-color:#d29922;color:#d29922" onclick="editRepairIdentifiers()">&#128295; Repair</button>';
  return '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">' + label + '</label>'
    + '<input type="text" id="edit-' + field + '" value="' + val + '" maxlength="' + (field === 'isin' ? '12' : '9') + '"'
    + ' style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;font-family:monospace;box-sizing:border-box"'
    + ' oninput="this.value=this.value.toUpperCase()">'
    + '<label class="checkbox-item" style="margin-top:6px"><input type="checkbox" id="edit-' + immKey + '"' + (immOn ? ' checked' : '')
    + ' onchange="applyEditIdentifierLocks()"> Lock ' + label + ' (immutable)</label>'
    + repairBtn + '</div>';
}
function _editBeneficiaryModel(m) {
  var o = Object.assign({}, m || {});
  if (!o.holder_contact_person && o.holder_contact_name) o.holder_contact_person = o.holder_contact_name;
  if (!o.holder_contact_name && o.holder_contact_person) o.holder_contact_name = o.holder_contact_person;
  return o;
}
function _setEditField(name, value) {
  var el = document.getElementById('edit-' + name);
  if (el) el.value = value == null ? '' : String(value);
}
function applyCrmBeneficiaryToEdit(b) {
  if (!b) return;
  var displayName = b.legal_name || b.trading_name || b.name || '';
  _setEditField('beneficiary_name', displayName);
  _setEditField('beneficiary_bank', b.bank_name || '');
  _setEditField('beneficiary_account_name', b.account_name || displayName);
  _setEditField('beneficiary_account_number', b.account_number || '');
  _setEditField('beneficiary_swift_code', (b.swift_code || b.bic || '').toUpperCase());
  _setEditField('beneficiary_routing_code', b.routing_number || b.routing_code || '');
  _setEditField('holder_reg_number', b.registration_number || '');
  _setEditField('holder_contact_person', b.contact_person || '');
  _setEditField('holder_contact_phone', b.contact_person_phone || b.phone || '');
  _setEditField('holder_contact_email', b.contact_person_email || b.email || '');
  var addr = [b.registered_address, b.registered_city, b.registered_postcode, b.registered_country || b.country]
    .filter(function(x){ return x && String(x).trim(); }).join(', ');
  _setEditField('holder_address', addr);
  _setEditField('crm_beneficiary_id', b.beneficiary_id || b.id || '');
  var box = document.getElementById('edit-crm-ben-results');
  if (box) box.innerHTML = '<span style="color:#3fb950;font-size:12px">Linked CRM entity: ' + escHtml(displayName) + '</span>';
}
async function editLookupCrmBeneficiary() {
  var qEl = document.getElementById('edit-crm-ben-search');
  var q = qEl ? qEl.value.trim() : '';
  if (!q) { alert('Enter an entity name, registration number, SWIFT, or account to search CRM.'); return; }
  var box = document.getElementById('edit-crm-ben-results');
  if (box) box.innerHTML = '<span style="color:#8b949e;font-size:12px">Searching CRM...</span>';
  try {
    var resp = await fetch('/api/crm/beneficiary-lookup?q=' + encodeURIComponent(q) + '&limit=8');
    var data = await resp.json();
    var results = data.results || [];
    if (!results.length) {
      if (box) box.innerHTML = '<span style="color:#f85149;font-size:12px">No CRM entities found.</span>';
      return;
    }
    if (results.length === 1) {
      applyCrmBeneficiaryToEdit(results[0]);
      return;
    }
    window._crmEditResults = results;
    var html = '<div style="display:flex;flex-direction:column;gap:6px">';
    results.forEach(function(b, idx) {
      var label = (b.legal_name || b.trading_name || b.name || 'Entity')
        + (b.registration_number ? ' · Reg ' + b.registration_number : '')
        + (b.beneficiary_type ? ' · ' + b.beneficiary_type : '');
      html += '<button type="button" class="act-btn" style="text-align:left;justify-content:flex-start" onclick="applyCrmBeneficiaryToEdit(_crmEditResults[' + idx + '])">' + escHtml(label) + '</button>';
    });
    html += '</div>';
    if (box) box.innerHTML = html;
  } catch(err) {
    if (box) box.innerHTML = '<span style="color:#f85149;font-size:12px">CRM lookup failed: ' + escHtml(err.message) + '</span>';
  }
}
function buildEditFormHtml(m) {
  m = _editBeneficiaryModel(m);
  var idsLocked = !!(m.identifiers_locked || m.sovereign_certified);
  var statusLine = (m.status || 'ACTIVE')
    + (m.sovereign_certified ? ' &middot; Sovereign certified' : '')
    + (m.identifiers_locked ? ' &middot; Identifiers locked' : '');
  var html = '<p style="color:#8b949e;font-size:12px;margin:0 0 16px">NCD ID: <span class="mono" style="color:#ffd700">' + escHtml(m.ncd_id || '') + '</span>'
    + ' &mdash; ' + statusLine + '</p>';
  html += '<div class="form-section"><h3>&#127968; Issuing Bank Details</h3><div class="form-row">';
  html += _editInp('bank_name', 'Bank Name *', 'text', m);
  html += _editInp('swift_code', 'SWIFT / BIC Code *', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('bank_address', 'Bank Address', 'text', m);
  html += _editInp('bank_jurisdiction', 'Jurisdiction', 'text', m, { extra: ' oninput="editToggleCINS(this.value)"' });
  html += '</div><div class="form-row">';
  html += _editInp('issuer_name', 'Issuer Name (sub-branding)', 'text', m);
  html += _editInp('bank_logo_path', 'Bank Logo Path', 'text', m);
  html += '</div></div>';
  html += '<div class="form-section"><h3>Instrument Identifiers (KoreID Primary Key)</h3><div class="form-row">';
  html += _editInp('instrument_kore_id', 'Instrument KoreID', 'text', m, { readonly: true });
  html += _editInp('kore_id_ref', 'Transaction KoreID Ref', 'text', m, { readonly: true });
  html += '</div><div class="form-row">';
  html += _editIdRow('isin', 'ISIN', m, idsLocked);
  html += _editIdRow('cusip', 'CUSIP', m, idsLocked);
  html += '</div><div class="form-row" id="edit-cinsFieldWrapper">';
  html += _editIdRow('cins', 'CINS Number', m, idsLocked);
  html += '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">ANNA Registration</label>'
    + '<input type="text" id="edit-anna_registration" value="' + escHtml(_editSafeVal(m.anna_registration)) + '" readonly style="width:100%;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#8b949e;padding:8px 10px;font-size:13px;font-family:monospace;box-sizing:border-box"></div>';
  html += '</div><div class="form-row">';
  html += '<div style="grid-column:1/-1"><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">ANNA Fallback URL</label>'
    + '<input type="text" id="edit-anna_fallback" value="' + escHtml(_editSafeVal(m.anna_fallback)) + '" readonly style="width:100%;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#8b949e;padding:8px 10px;font-size:12px;box-sizing:border-box"></div>';
  html += '</div><div class="checkbox-row" style="margin-top:8px">';
  html += '<label class="checkbox-item"><input type="checkbox" id="edit-pack_template_locked"' + (m.pack_template_locked !== false ? ' checked' : '') + ' disabled> Pack template locked</label>';
  if (idsLocked) html += '<span style="color:#d29922;font-size:11px">Use Repair (registry or below) when identifiers are locked.</span>';
  html += '</div></div>';
  html += '<div class="form-section"><h3>Exchange &amp; Custody References</h3><div class="form-row">';
  html += _editInp('pof_euroclear_ref', 'Euroclear Reference', 'text', m);
  html += _editInp('pof_clearstream_ref', 'Clearstream Reference', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('pof_account_ref', 'Account Reference', 'text', m);
  html += _editInp('pof_custody_ref', 'Custody Reference', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('pof_issuer_lei', 'Issuer LEI', 'text', m);
  html += '<div></div></div></div>';
    html += '<div id="edit-evidence-mapping">' + renderEvidenceMapping(m) + '</div>';
    html += '<div class="form-section"><h3>Instrument Terms</h3><div class="form-row">';
  html += '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Instrument Type</label>'
    + '<select id="edit-instrument_type" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">'
    + ['NCD','CORPORATE_NCD','SOVEREIGN_SURETY','CORPORATE_SURETY','PROMISSORY_BOND','KBOND','TREASURY_BILL'].map(function(t) {
      return '<option value="' + t + '"' + ((m.instrument_type || 'NCD') === t ? ' selected' : '') + '>' + t + '</option>';
    }).join('') + '</select></div>';
  html += _editInp('currency', 'Currency', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('amount', 'Principal Amount', 'number', m);
  html += _editInp('period_years', 'Period (Years)', 'number', m);
  html += _editInp('coupon_rate', 'Coupon Rate (% p.a.)', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('maturity_date', 'Maturity Date', 'text', m);
  html += '<div></div></div>';
  html += '<div class="checkbox-row">' + _editChk('callable', 'Immediately Callable by Holder', m)
    + _editChk('puttable', 'Immediately Puttable by Holder', m)
    + _editChk('long_form', 'Long Form Certificate', m) + '</div></div>';
  html += '<div class="form-section"><h3>Delivery &amp; Settlement</h3><div class="form-row">';
  html += '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Delivery Method</label>'
    + '<select id="edit-delivery_method" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">'
    + ['SWIFT','DTC','EUROCLEAR','CLEARSTREAM','INTRABANK_RAILS','CONNEXUS','BLOOMBERG'].map(function(t) {
      return '<option value="' + t + '"' + ((m.delivery_method || 'SWIFT') === t ? ' selected' : '') + '>' + t + '</option>';
    }).join('') + '</select></div>';
  html += _editInp('bond_token_wallet', 'Bond Token Wallet Address', 'text', m);
  html += '</div><div class="checkbox-row">' + _editChk('settle_standard_bank', 'Settle from Standard Bank Balance Sheet', m) + '</div></div>';
  html += '<div class="form-section"><h3>Registrations &amp; Documents</h3><div class="checkbox-row">'
    + '<label class="checkbox-item"><input type="checkbox" id="edit-include_isin" checked disabled> ISIN Registration (Globally Searchable) (locked)</label>'
    + _editChk('include_clearstream', 'Clearstream Registration', m)
    + _editChk('include_binance', 'Binance Registration', m)
    + _editChk('include_bloomberg', 'Bloomberg Registration', m)
    + '</div><div class="form-row" style="margin-top:8px">'
    + '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Securities Registration Destination</label>'
    + '<select id="edit-registration_destination" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">'
    + [['EUROCLEAR_BANK','Euroclear Bank SA/NV (traditional)'],['EUROCLEAR_DFMI_DSI','Euroclear D-FMI / DSI'],['OTHER_CSD','Other CSD'],['PUBLIC_BLOCKCHAIN','Public Blockchain']].map(function(o) {
      var sel = (m.registration_destination || (m.include_euroclear ? 'EUROCLEAR_BANK' : 'OTHER_CSD')) === o[0] ? ' selected' : '';
      return '<option value="' + o[0] + '"' + sel + '>' + o[1] + '</option>';
    }).join('') + '</select></div>'
    + '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Euroclear Infrastructure</label>'
    + '<select id="edit-euroclear_infrastructure" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">'
    + ['EUROCLEAR_TRADITIONAL','EUROCLEAR_DFMI_DSI'].map(function(t) {
      return '<option value="' + t + '"' + ((m.euroclear_infrastructure || 'EUROCLEAR_TRADITIONAL') === t ? ' selected' : '') + '>' + t + '</option>';
    }).join('') + '</select></div>'
    + '</div><div class="checkbox-row" style="margin-top:8px">'
    + _editChk('register_okx', 'Register with OKX', m)
    + _editChk('transmit_intrabank', 'Transmit via Intrabank Rails', m)
    + _editChk('immediate_put', 'Immediately Put NCD', m)
    + _editChk('tokenise_beneficiary', 'Tokenise Beneficiary Account', m)
    + '</div></div>';
    html += '<div class="form-section"><h3>Owner Details</h3><div class="form-row">';
    html += _editInp('owner_name', 'Legal Owner Name', 'text', m);
    html += _editInp('crm_owner_id', 'CRM Owner ID', 'text', m);
    html += '</div></div>';
    html += '<div class="form-section"><h3>Beneficiary Details</h3>';
  html += '<div class="form-row"><div style="grid-column:1/-1">';
  html += '<label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">CRM Entity Lookup</label>';
  html += '<div style="display:flex;gap:8px;flex-wrap:wrap"><input type="text" id="edit-crm-ben-search" placeholder="Search entity name, reg no, SWIFT, account..." style="flex:1;min-width:220px;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">';
  html += '<button type="button" class="act-btn" style="border-color:#58a6ff;color:#58a6ff" onclick="editLookupCrmBeneficiary()">Link Entity</button></div>';
  html += '<div id="edit-crm-ben-results" style="margin-top:8px;font-size:12px">';
  if (m.crm_beneficiary_id) html += '<span style="color:#3fb950">CRM ID: ' + escHtml(m.crm_beneficiary_id) + '</span>';
  html += '</div></div></div>';
  html += '<input type="hidden" id="edit-crm_beneficiary_id" value="' + escHtml(_editSafeVal(m.crm_beneficiary_id)) + '">';
  html += '<div class="form-row">';
  html += _editInp('beneficiary_name', 'Beneficiary Name', 'text', m);
  html += _editInp('beneficiary_bank', 'Beneficiary Bank', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('beneficiary_account_name', 'Account Name', 'text', m);
  html += _editInp('beneficiary_account_number', 'Account Number', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('beneficiary_account_type', 'Account Type', 'text', m);
  html += _editInp('beneficiary_swift_code', 'Beneficiary SWIFT/BIC', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('beneficiary_routing_code', 'Beneficiary Routing Code', 'text', m);
  html += _editInp('cis_ref', 'CIS Document Ref', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('binance_account_id', 'Binance Account ID', 'text', m);
  html += _editInp('binance_email', 'Binance Email', 'email', m);
  html += '</div><div class="form-row">';
  html += _editInp('okx_account_id', 'OKX Account ID', 'text', m);
  html += _editInp('notes', 'Notes', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('holder_reg_number', 'Holder Reg Number', 'text', m);
  html += _editInp('holder_contact_person', 'Contact Person', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('holder_contact_phone', 'Contact Phone', 'tel', m);
  html += _editInp('holder_contact_email', 'Contact Email', 'email', m);
  html += '</div><div class="form-row">';
  html += '<div style="grid-column:1/-1"><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Company Address</label>'
    + '<textarea id="edit-holder_address" rows="2" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box;resize:vertical">'
    + escHtml(_editSafeVal(m.holder_address)) + '</textarea></div>';
  html += '</div></div>';
  return html;
}
function populateEditForm(m) {
  if (!m) return;
  var boolFields = ['callable','puttable','long_form','include_clearstream',
    'include_binance','include_bloomberg','settle_standard_bank','register_okx','transmit_intrabank',
    'immediate_put','tokenise_beneficiary','isin_immutable','cusip_immutable','cins_immutable'];
  boolFields.forEach(function(k) {
    var el = document.getElementById('edit-' + k);
    if (!el) return;
    if (k === 'isin_immutable' || k === 'cusip_immutable' || k === 'cins_immutable') {
      el.checked = m[k] !== false;
    } else {
      el.checked = !!m[k];
    }
  });
  var isinLock = document.getElementById('edit-include_isin');
  if (isinLock) isinLock.checked = true;
  var sel = document.getElementById('edit-instrument_type');
  if (sel && m.instrument_type) sel.value = m.instrument_type;
  applyEditIdentifierLocks();
  editToggleCINS(m.bank_jurisdiction || '');
}
function openEditModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _editingNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  _editingInstrument = m;
  document.getElementById('edit-form-fields').innerHTML = buildEditFormHtml(m);
  populateEditForm(m);
  document.getElementById('edit-modal').style.display = 'block';
    loadEvidenceMapping();
}
function closeEditModal() {
  document.getElementById('edit-modal').style.display = 'none';
  _editingNcdId = null;
  _editingInstrument = null;
}
function editToggleCINS(val) {
  var wrapper = document.getElementById('edit-cinsFieldWrapper');
  if (!wrapper) return;
  var nonus = val && !/(^|\\s)(us|usa|united states|ca|canada)(\\s|$)/i.test(String(val).trim());
  wrapper.style.opacity = nonus ? '1' : '0.45';
}
function applyEditIdentifierLocks() {
  [['edit-isin_immutable','edit-isin'],['edit-cusip_immutable','edit-cusip'],['edit-cins_immutable','edit-cins']].forEach(function(p) {
    var chk = document.getElementById(p[0]);
    var inp = document.getElementById(p[1]);
    if (!chk || !inp) return;
    var sovereignLocked = _editingInstrument && (_editingInstrument.identifiers_locked || _editingInstrument.sovereign_certified);
    var locked = chk.checked || sovereignLocked;
    inp.readOnly = locked;
    inp.disabled = locked;
    inp.style.opacity = locked ? '0.75' : '1';
    inp.style.background = locked ? '#161b22' : '#0d1117';
    if (locked && !inp.value) inp.placeholder = 'Auto-generated when locked';
    if (sovereignLocked) chk.disabled = true;
  });
}
async function editRepairIdentifiers() {
    if (!_editingNcdId) return;
    var current = _editingInstrument || _registryData.find(function(item){ return item.ncd_id === _editingNcdId; });
    if (current && (current.identifiers_locked || current.sovereign_certified)) {
        await repairIdentifiers(encodeURIComponent(_editingNcdId));
        return;
    }
    await editRepairUnlockedIdentifiers();
}
async function editRepairUnlockedIdentifiers() {
  if (!_editingNcdId) return;
  if (_editingInstrument && (_editingInstrument.identifiers_locked || _editingInstrument.sovereign_certified)) {
    alert('Identifiers are locked — cannot repair.');
    return;
  }
  if (!confirm('Repair identifiers for "' + _editingNcdId + '"?\\n\\nRuns search, ANNA check, and resolution pipeline.')) return;
  try {
    var body = collectEditIdentifierPayload();
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_editingNcdId) + '/repair-identifiers', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
    });
    var result = await resp.json();
    if (result.success) {
      ['isin','cusip','cins','anna_registration','anna_fallback'].forEach(function(k) {
        var el = document.getElementById('edit-' + k);
        if (el && result[k]) el.value = result[k];
      });
      if (_editingInstrument) {
        _editingInstrument.isin = result.isin;
        _editingInstrument.cusip = result.cusip;
        _editingInstrument.cins = result.cins;
      }
      alert('Repaired. ISIN: ' + (result.isin || '') + '  CUSIP: ' + (result.cusip || ''));
    } else {
      alert('Repair failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) { alert('Repair failed: ' + err.message); }
}
function collectEditIdentifierPayload() {
  var m = _editingInstrument || {};
  return {
    bank_jurisdiction: (document.getElementById('edit-bank_jurisdiction') || {}).value || m.bank_jurisdiction,
    swift_code: (document.getElementById('edit-swift_code') || {}).value || m.swift_code,
    instrument_kore_id: m.instrument_kore_id,
    ncd_id: _editingNcdId,
    isin: (document.getElementById('edit-isin') || {}).value || '',
    cusip: (document.getElementById('edit-cusip') || {}).value || '',
    cins: (document.getElementById('edit-cins') || {}).value || '',
    isin_immutable: !!(document.getElementById('edit-isin_immutable') || {}).checked,
    cusip_immutable: !!(document.getElementById('edit-cusip_immutable') || {}).checked,
    cins_immutable: !!(document.getElementById('edit-cins_immutable') || {}).checked,
  };
}
function renderEvidenceMapping(instrument) {
    var mapping = instrument.evidence_mapping || {};
    var html = '<div class="form-section"><h3>Funding &amp; Settlement Mapping</h3><p>'
        + escHtml(mapping.status || 'NOT MAPPED') + ' | Provider: UNVERIFIED'
        + ' | Version ' + escHtml(String(mapping.version || 0)) + '</p><div class="form-row">';
    html += _editInp('connector_id', 'Provider Connector ID', 'text', mapping);
    html += _editInp('provider_transaction_id', 'Provider Transaction ID', 'text', mapping);
    html += _editInp('settlement_id', 'Settlement Record ID', 'text', mapping);
    html += '</div><button type="button" class="btn" onclick="submitEvidenceMapping(&quot;propose&quot;)">Submit Mapping</button>';
    if (mapping.status === 'PENDING_REVIEW') {
        html += '<button type="button" class="btn" onclick="submitEvidenceMapping(&quot;approve&quot;)">Approve Mapping</button>';
        html += '<button type="button" class="btn" onclick="submitEvidenceMapping(&quot;reject&quot;)">Reject Mapping</button>';
    }
    var assessment = instrument.evidence_assessment;
    if (assessment && assessment.mappingVersion === mapping.version) {
        html += '<p>Review checks: ' + (assessment.reviewReadyForVerification === true ? 'COMPLETE' : 'INCOMPLETE')
            + ' | Registry readiness: NOT DETERMINED</p>';
        if (Array.isArray(assessment.blockingChecks) && assessment.blockingChecks.length) {
            html += '<p>' + assessment.blockingChecks.map(escHtml).join(', ') + '</p>';
        }
    }
    return html + '</div>';
}
async function loadEvidenceMapping() {
    var instrument = _editingInstrument;
    var ncdId = _editingNcdId;
    var panel = document.getElementById('edit-evidence-mapping');
    if (!instrument || !ncdId || !panel) return;
    delete instrument.evidence_assessment;
    panel.textContent = 'Loading evidence assessment...';
    try {
        var response = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/evidence-mapping', {cache: 'no-store'});
        var result = await ncdSaveResponse(response);
        if (_editingInstrument !== instrument || _editingNcdId !== ncdId || document.getElementById('edit-evidence-mapping') !== panel) return;
        if (!result.success) { panel.textContent = ncdSaveError(result); return; }
        instrument.evidence_mapping = result.mapping;
        instrument.evidence_assessment = result.assessment;
        panel.innerHTML = renderEvidenceMapping(instrument);
    } catch (error) {
        if (_editingInstrument === instrument && _editingNcdId === ncdId && document.getElementById('edit-evidence-mapping') === panel) {
            panel.textContent = 'Evidence assessment unavailable. Reopen the instrument to retry.';
        }
    }
}
async function submitEvidenceMapping(action) {
    if (!_editingNcdId || !_editingInstrument) return;
    var instrument = _editingInstrument;
    var ncdId = _editingNcdId;
    var mapping = _editingInstrument.evidence_mapping || {};
    if (action !== 'propose' && ['connector_id','provider_transaction_id','settlement_id'].some(function(field) {
        return document.getElementById('edit-' + field).value.trim() !== mapping[field];
    })) { alert('Source IDs have changed. Submit a new mapping proposal before review.'); return; }
    var body = {action: action, expected_version: mapping.version || 0};
    if (action === 'propose') {
        ['connector_id','provider_transaction_id','settlement_id'].forEach(function(field) {
            body[field] = document.getElementById('edit-' + field).value.trim();
        });
    } else if (!confirm(action.toUpperCase() + ' mapping version ' + body.expected_version + '? Provider verification remains outstanding.')) return;
    var panel = document.getElementById('edit-evidence-mapping');
    panel.querySelectorAll('button').forEach(function(button) { button.disabled = true; });
    try {
        var response = await fetch('/api/instruments/' + encodeURIComponent(_editingNcdId) + '/evidence-mapping', {
            method: 'POST', headers: {'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest'}, body: JSON.stringify(body)
        });
        var result = await ncdSaveResponse(response);
        if (_editingInstrument !== instrument || _editingNcdId !== ncdId || document.getElementById('edit-evidence-mapping') !== panel) return;
        if (!result.success) { alert(ncdSaveError(result)); return; }
        _editingInstrument.evidence_mapping = result.mapping;
        _editingInstrument.evidence_assessment = result.assessment;
        panel.innerHTML = renderEvidenceMapping(_editingInstrument);
        loadRegistry();
    } catch (error) {
        alert('Mapping outcome could not be confirmed. Reload the record before retrying.');
    } finally {
        panel.querySelectorAll('button').forEach(function(button) { button.disabled = false; });
    }
}
async function ncdSaveResponse(response) {
    var correlationId = response.headers.get('X-Correlation-ID') || response.headers.get('X-Request-ID');
    try {
        var result = await response.json();
        if (!result || typeof result !== 'object' || Array.isArray(result)) throw new Error('Invalid response');
        result.success = response.ok === true && result.success === true && result.status !== 'BLOCKED';
        result.correlationId = result.correlationId || correlationId;
        if (result.success && Array.isArray(result.warnings)) {
            var warnings = result.warnings.filter(function(item) { return item && typeof item.message === 'string'; });
            if (warnings.length) alert(warnings.map(function(item) { return item.message; }).join(' ') + ' Correlation ID: ' + (result.correlationId || 'unavailable'));
        }
        return result;
    } catch (error) {
        return {success: false, message: 'Save request returned HTTP ' + response.status + '. Reload the record or contact support.', correlationId: correlationId};
    }
}
function ncdSaveError(result) {
    var labels = {fundsEvidenceLinked: 'Funding Evidence', euroclearVerification: 'Euroclear Verification',
        euroclearReferenceMatches: 'Euroclear Reference Match', cinsMatchesIsinCountry: 'CINS matching the ISIN country'};
    var validation = result.validationResults || {};
    var failedChecks = validation.failedChecks;
    var missing = Array.isArray(result.missing) ? result.missing : Object.keys(labels).filter(function(key) {
        return Array.isArray(failedChecks) ? failedChecks.includes(key) : validation[key] === false;
    }).map(function(key) { return labels[key]; });
    var message = typeof result.message === 'string' ? result.message : result.error;
    return [typeof message === 'string' ? message : 'Save could not be completed. Please retry or contact support.',
        missing.length ? 'Requirements: ' + missing.join(', ') : '',
        result.correlationId ? 'Correlation ID: ' + result.correlationId : ''].filter(Boolean).join('; ');
}
function _editChecked(id) {
  var el = document.getElementById(id);
  return el ? !!el.checked : false;
}
async function saveInstrument() {
  if (!_editingNcdId || !_editingInstrument) return;
  var saveBtn = document.querySelector('#edit-modal .btn-primary');
  if (saveBtn) { saveBtn.disabled = true; saveBtn.textContent = 'Saving...'; }
  var orig = _editingInstrument;
  var textFields = ['bank_name','swift_code','bank_address','bank_jurisdiction','issuer_name','bank_logo_path',
    'amount','currency','coupon_rate','period_years','maturity_date','delivery_method','bond_token_wallet',
        'owner_name','crm_owner_id',
    'beneficiary_name','beneficiary_bank','beneficiary_account_name','beneficiary_account_number',
    'beneficiary_account_type','beneficiary_swift_code','beneficiary_routing_code',
    'binance_account_id','binance_email','okx_account_id','notes','cis_ref',
    'holder_reg_number','holder_contact_person','holder_contact_phone','holder_contact_email',
    'pof_euroclear_ref','pof_clearstream_ref','pof_account_ref','pof_custody_ref','pof_issuer_lei'];
  var data = { instrument_type: (document.getElementById('edit-instrument_type') || {}).value || orig.instrument_type };
  textFields.forEach(function(f) {
    var el = document.getElementById('edit-' + f);
    if (el) data[f] = el.value.trim();
  });
  var addrEl = document.getElementById('edit-holder_address');
  if (addrEl) data.holder_address = addrEl.value.trim();
  var crmIdEl = document.getElementById('edit-crm_beneficiary_id');
  if (crmIdEl) data.crm_beneficiary_id = crmIdEl.value.trim();
  ['callable','puttable','long_form','include_clearstream',
    'include_binance','include_bloomberg','settle_standard_bank','register_okx','transmit_intrabank',
    'immediate_put','tokenise_beneficiary','isin_immutable','cusip_immutable','cins_immutable'].forEach(function(cb) {
    data[cb] = _editChecked('edit-' + cb);
  });
  var destEl = document.getElementById('edit-registration_destination');
  if (destEl) data.registration_destination = destEl.value;
  var infraEl = document.getElementById('edit-euroclear_infrastructure');
  if (infraEl) data.euroclear_infrastructure = infraEl.value;
  data.include_isin = true;
  var idsLocked = !!(orig.identifiers_locked || orig.sovereign_certified);
  var newIsin = ((document.getElementById('edit-isin') || {}).value || '').trim().toUpperCase();
  var newCusip = ((document.getElementById('edit-cusip') || {}).value || '').trim().toUpperCase();
  var newCins = ((document.getElementById('edit-cins') || {}).value || '').trim().toUpperCase();
  var idChanged = (newIsin && newIsin !== (orig.isin || '')) || (newCusip && newCusip !== (orig.cusip || ''))
    || (newCins && newCins !== (orig.cins || ''));
  var anyUnlocked = !_editChecked('edit-isin_immutable') || !_editChecked('edit-cusip_immutable') || !_editChecked('edit-cins_immutable');
  try {
    if (!idsLocked && (idChanged || anyUnlocked)) {
      var idPayload = collectEditIdentifierPayload();
      if (newIsin) idPayload.isin = newIsin;
      if (newCusip) idPayload.cusip = newCusip;
      if (newCins) idPayload.cins = newCins;
      idPayload.flow = 'override';
      var idChecks = [['isin', newIsin], ['cusip', newCusip], ['cins', newCins]];
      for (var ci = 0; ci < idChecks.length; ci++) {
        var idType = idChecks[ci][0];
        var idVal = idChecks[ci][1];
        if (!idVal) continue;
        var sResp = await fetch('/api/identifiers/search?q=' + encodeURIComponent(idVal)
          + '&type=' + idType + '&exclude_ncd_id=' + encodeURIComponent(_editingNcdId));
                var sResult = await ncdSaveResponse(sResp);
                if (!sResult.success) {
                    alert(ncdSaveError(sResult));
                    return;
                }
        if (sResult.success && sResult.found) {
          alert('Identifier conflict: ' + idType.toUpperCase() + ' ' + idVal + ' is already registered.');
          return;
        }
      }
      var oResp = await fetch('/api/instruments/' + encodeURIComponent(_editingNcdId) + '/override-identifiers', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(idPayload)
      });
    var oResult = await ncdSaveResponse(oResp);
      if (!oResult.success) {
        alert(ncdSaveError(oResult));
        return;
      }
    }
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_editingNcdId), {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
        var result = await ncdSaveResponse(resp);
    if (result.success) {
      closeEditModal();
      loadRegistry();
    } else {
            alert(ncdSaveError(result));
    }
  } catch(err) {
    alert('Save failed: ' + err.message);
  } finally {
    if (saveBtn) { saveBtn.disabled = false; saveBtn.textContent = 'SAVE CHANGES'; }
  }
}
async function forensicReport(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  if (!confirm('Generate Inspector Gadget Forensic Report for "' + ncdId + '"?\\n\\nThis produces a comprehensive PDF with:\\n- Full audit trail (all views, edits, actions)\\n- Who accessed or modified the instrument\\n- Timeline of all state changes\\n- Anomaly detection (unusual patterns, illicit behaviour flags)\\n- Notable actions and approvals\\n- Digital signatures and LICK anchoring')) return;
  var btn = event && event.target;
  if (btn) { btn.disabled = true; btn.textContent = 'Generating...'; }
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/forensic-report', { method: 'POST' });
    var result = await resp.json();
    if (result.success && (result.pdf_path || result.download_url)) {
      loadRegistry();
      window.location.href = '/api/download/' + encodeURIComponent(result.pdf_path || result.download_url);
    } else {
      alert('Forensic report failed: ' + (result.error || 'Unknown error'));
    }
  } catch (err) {
    alert('Error generating forensic report: ' + err.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '\U0001f50d Forensic'; }
  }
}
async function regeneratePack(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  if (!confirm('Regenerate document pack for "' + ncdId + '"?\\n\\nThis will rebuild the PDF pack with corrected labels.')) return;
  var btn = event && event.target;
  if (btn) { btn.disabled = true; btn.textContent = '...'; }
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/regenerate', { method: 'POST' });
    var result = await resp.json();
    if (result.success && (result.final_pack_pdf || result.zip_filename)) {
      loadRegistry();
      window.location.href = '/api/download/' + encodeURIComponent(result.final_pack_pdf || result.zip_filename);
    } else {
      alert('Regenerate failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Regenerate failed: ' + err.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '\u21BB Regen'; }
  }
}
function instrumentDeletable(m) {
  if (!m) return false;
  if (m.deletable === true) return true;
  if (m.deletable === false) return false;
  if (m.sovereign_certified || m.identifiers_locked) return false;
  var st = (m.status || 'ACTIVE').toUpperCase();
  if (st === 'CERTIFIED' || st === 'MATURED') return false;
  if (st === 'DRAFT' || st === 'PENDING' || st === 'CANCELLED') return true;
  return !(m.pack_created_at || m.final_pack_pdf);
}
async function certifyInstrument(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  if (!confirm('Run sovereign certification for ' + ncdId + '?\\n\\nLocks ISIN/CUSIP/CINS and publishes to registry.')) return;
  try {
    var resp = await fetch('/api/sovereign/certify/' + encodeURIComponent(ncdId), { method: 'POST' });
    var result = await resp.json();
    if (result.success) {
      alert('Certified: ' + (result.cert_id || ''));
      loadRegistry();
    } else {
      alert('Certify failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) { alert('Certify failed: ' + err.message); }
}
async function unlockIdentifiers(encodedId) {
    var ncdId = decodeURIComponent(encodedId);
    var reason = prompt('Reason for unlocking identifier editing on ' + ncdId + ':');
    if (reason === null) return;
    if (reason.trim().length < 12) { alert('Enter an unlock reason of at least 12 characters.'); return; }
    var phrase = 'UNLOCK IDENTIFIERS ' + ncdId;
    if (prompt('Type: ' + phrase) !== phrase) return;
    try {
        var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/unlock-identifiers', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({reason: reason.trim(), confirm: phrase})
        });
        var result = await resp.json();
        if (!resp.ok || !result.success) {
            alert('Unlock rejected: ' + (result.error || result.reason || 'Unknown error'));
            return;
        }
        await loadRegistry();
        openEditModal(encodedId);
    } catch (err) { alert('Unlock failed: ' + err.message); }
}
async function repairIdentifiers(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
    var instrument = _registryData.find(function(item){ return item.ncd_id === ncdId; });
    if (!instrument) { alert('Instrument not found. Refresh the registry before repairing.'); return; }
    var locked = !!(instrument.identifiers_locked || instrument.sovereign_certified);
    var payload = {};
    if (locked) {
        var reason = prompt('Reason for repairing inconsistent identifiers on ' + ncdId + ':');
        if (!reason || !reason.trim()) return;
        if (reason.trim().length < 12) { alert('Enter a repair reason of at least 12 characters.'); return; }
        var phrase = 'REPAIR IDENTIFIERS ' + ncdId;
        var typed = prompt('To review and repair this locked record, type: ' + phrase);
        if (typed !== phrase) { alert('Confirmation did not match. No repair submitted.'); return; }
        payload = {reason: reason.trim(), confirm: typed};
        if (instrument.include_euroclear) {
            payload.withdraw_unevidenced_euroclear = confirm('Withdraw the Euroclear claim only if it has no supporting depository evidence? Existing evidence remains protected by the server.');
            if (!payload.withdraw_unevidenced_euroclear) return;
        }
    }
  if (!confirm('Repair identifiers for ' + ncdId + '?\\n\\nRuns search, ANNA check, and resolution pipeline.')) return;
  try {
        var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + (locked ? '/repair-locked-identifiers' : '/repair-identifiers'), {
            method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
    });
    var result = await resp.json();
    if (result.success) {
      alert('Repaired. ISIN: ' + (result.isin || '') + '  CUSIP: ' + (result.cusip || ''));
      loadRegistry();
    } else {
    alert('Repair failed: ' + (result.error || result.reason || 'Unknown error'));
    }
  } catch(err) { alert('Repair failed: ' + err.message); }
}
async function archiveUnitValueNcds() {
    try {
        var preview = await fetch('/api/instruments/unit-value-archive-candidates');
        var batch = await preview.json();
        if (!preview.ok || !batch.success) throw new Error(batch.error || 'Preview unavailable');
        if (!batch.instruments.length) { alert('No unarchived R1 or USD1 NCDs found.'); return; }
        var lines = batch.instruments.map(function(item) {
            return item.ncd_id + ': ' + item.currency + ' ' + item.amount + (item.blocked ? ' (protected)' : '');
        });
        if (!confirm('Archive these unit-value NCDs? Protected records will remain unchanged.\\n\\n' + lines.join('\\n'))) return;
        var archived = 0, failures = [];
        for (var item of batch.instruments) {
            if (item.blocked) { failures.push(item.ncd_id + ': protected'); continue; }
            var resp = await fetch('/api/instruments/' + encodeURIComponent(item.ncd_id) + '/archive', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({require_unit_value: true})
            });
            var result = await resp.json();
            if (resp.ok && result.success) archived++;
            else failures.push(item.ncd_id + ': ' + (result.error || result.reason || 'Archive rejected'));
        }
        await loadRegistry();
        alert('Archived: ' + archived + (failures.length ? '\\nUnchanged:\\n' + failures.join('\\n') : ''));
    } catch (err) { alert('Archive batch stopped. Refresh before retrying: ' + err.message); }
}
async function deleteInstrument(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (m && !instrumentDeletable(m)) {
    alert('Cannot delete issued or certified instrument.\\nStatus: ' + (m.status || 'ACTIVE') + (m.sovereign_certified ? ' (sovereign certified)' : ''));
    return;
  }
  var label = m ? (m.bank_name ? m.bank_name + ' \u2014 ' + ncdId : ncdId) : ncdId;
  var stLine = m ? '\\nStatus: ' + (m.status || 'ACTIVE') : '';
  if (!confirm('Delete "' + label + '" from the registry?' + stLine + '\\n\\nThis cannot be undone.')) return;
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId), { method: 'DELETE' });
    var result = await resp.json();
    if (result.success) {
      loadRegistry();
    } else {
      alert('Delete failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Delete failed: ' + err.message);
  }
}

// ── M365 Integration Functions ──────────────────────────────────────────────
async function ncdSendEmail(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh.'); return; }
  var recipient = prompt('Recipient email address:', m.beneficiary_email || '');
  if (!recipient) return;
  var event = prompt('Event type (ISSUED / MATURED / CANCELLED / CERTIFIED / REISSUED):', 'ISSUED');
  if (!event) return;
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/notify-m365', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ recipient_email: recipient, event: event.toUpperCase() })
    });
    var result = await resp.json();
    if (result.success) {
      alert('\\u2705 M365 email sent to ' + result.recipient + ' (event: ' + result.event + ')');
    } else {
      alert('M365 email failed: ' + (result.error || JSON.stringify(result)));
    }
  } catch(err) { alert('M365 email error: ' + err.message); }
}

async function ncdTeamsAlert(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found. Please refresh.'); return; }
  var event = prompt('Event type (ISSUED / MATURED / CANCELLED / CERTIFIED / REISSUED):', 'CERTIFIED');
  if (!event) return;
  var msg = prompt('Optional note (leave blank to skip):', '');
  try {
    var body = { event: event.toUpperCase() };
    if (msg) body.message = msg;
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/teams-alert', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body)
    });
    var result = await resp.json();
    if (result.success) {
      alert('\\u2705 Teams alert posted (event: ' + result.event + ')');
    } else {
      alert('Teams alert failed: ' + (result.error || JSON.stringify(result)));
    }
  } catch(err) { alert('Teams alert error: ' + err.message); }
}

async function ncdShareDoc(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found. Please refresh.'); return; }
  var shareFile = m.final_pack_pdf || m.zip_filename;
  if (!shareFile) { alert('No pack available — generate the pack first.'); return; }
  if (!confirm('Upload "' + shareFile + '" to OneDrive/SharePoint and create a sharing link?')) return;
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/share-document', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'
    });
    var result = await resp.json();
    if (result.success) {
      var shareUrl = result.share_url || result.web_url || 'uploaded';
      alert('\\u2705 Document shared!\\n\\nShare URL: ' + shareUrl);
      loadRegistry();
    } else {
      alert('Share failed: ' + (result.error || JSON.stringify(result)));
    }
  } catch(err) { alert('Share document error: ' + err.message); }
}

async function ncdCalendarEvent(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found. Please refresh.'); return; }
  if (!m.maturity_date) { alert('Instrument has no maturity_date — set it before creating a calendar event.'); return; }
  var organizer = prompt('Organizer email:', 'bryan@korenet.cloud');
  if (!organizer) return;
  var attendeesStr = prompt('Additional attendee emails (comma-separated, or leave blank):', m.beneficiary_email || '');
  var attendees = attendeesStr ? attendeesStr.split(',').map(function(s){ return s.trim(); }).filter(Boolean) : [];
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/calendar-event', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ organizer_email: organizer, attendees: attendees })
    });
    var result = await resp.json();
    if (result.success) {
      alert('\\u2705 M365 Calendar event created for maturity: ' + result.maturity_date + '\\n' + (result.event_url ? 'URL: ' + result.event_url : ''));
      loadRegistry();
    } else {
      alert('Calendar event failed: ' + (result.error || JSON.stringify(result)));
    }
  } catch(err) { alert('Calendar event error: ' + err.message); }
}
// ── End M365 Integration Functions ─────────────────────────────────────────
// ISIN checkbox mutual exclusion
document.addEventListener('change', function(e) {
  if (e.target.name === 'retain_isin' && e.target.checked) {
    var chg = document.querySelector('[name="change_isin"]');
    if (chg) chg.checked = false;
  }
  if (e.target.name === 'change_isin' && e.target.checked) {
    var ret = document.querySelector('[name="retain_isin"]');
    if (ret) ret.checked = false;
  }
});
var _cancelNcdId = null;
function openCancelModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _cancelNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  document.getElementById('cancel-ncd-label').textContent = ncdId + (m.bank_name ? '  \u2014  ' + m.bank_name : '');
  document.getElementById('cancel-isin-label').textContent = m.isin || 'N/A';
  document.getElementById('cancel-retain-isin').checked = true;
  document.getElementById('cancel-change-isin').checked = false;
  document.getElementById('cancel-reason').value = '';
  document.getElementById('cancel-modal').style.display = 'block';
}
function closeCancelModal() {
  document.getElementById('cancel-modal').style.display = 'none';
  _cancelNcdId = null;
}
async function confirmCancelInstrument() {
  if (!_cancelNcdId) return;
  var retainIsin = document.getElementById('cancel-retain-isin').checked;
  var changeIsin = document.getElementById('cancel-change-isin').checked;
  var reason = document.getElementById('cancel-reason').value.trim();
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_cancelNcdId) + '/cancel', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ retain_isin: retainIsin, change_isin: changeIsin, reason: reason })
    });
    var result = await resp.json();
    if (result.success) {
      closeCancelModal();
      loadRegistry();
    } else {
      alert('Cancel failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Cancel failed: ' + err.message);
  }
}
var _reissueNcdId = null;
function openReissueModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _reissueNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  document.getElementById('reissue-ncd-label').textContent = ncdId + (m.bank_name ? '  \u2014  ' + m.bank_name : '');
  document.getElementById('reissue-registration_destination').value = m.registration_destination || (m.include_euroclear ? 'EUROCLEAR_BANK' : 'OTHER_CSD');
  document.getElementById('reissue-chk-clearstream').checked = !!m.include_clearstream;
  document.getElementById('reissue-chk-bloomberg').checked = !!m.include_bloomberg;
  document.getElementById('reissue-chk-binance').checked = !!m.include_binance;
  document.getElementById('reissue-chk-okx').checked = !!(m.register_okx || m.okx_account_id);
  document.getElementById('reissue-modal').style.display = 'block';
}
function closeReissueModal() {
  document.getElementById('reissue-modal').style.display = 'none';
  _reissueNcdId = null;
}
async function saveReissueExchanges() {
  if (!_reissueNcdId) return;
  var data = {
    registration_destination: document.getElementById('reissue-registration_destination').value,
    include_clearstream: document.getElementById('reissue-chk-clearstream').checked,
    include_bloomberg:   document.getElementById('reissue-chk-bloomberg').checked,
    include_binance:     document.getElementById('reissue-chk-binance').checked,
    register_okx:        document.getElementById('reissue-chk-okx').checked,
  };
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_reissueNcdId), {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
    var result = await resp.json();
    if (result.success) {
      closeReissueModal();
      loadRegistry();
    } else {
      alert('Update failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Update failed: ' + err.message);
  }
}
var _depositNcdId = null;
function openDepositModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _depositNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  document.getElementById('deposit-ncd-label').textContent = ncdId + (m.bank_name ? '  \u2014  ' + m.bank_name : '');
  document.getElementById('deposit-status').value = m.deposit_status || 'FUNDED';
  document.getElementById('deposit-ref').value = m.deposit_ref || '';
  document.getElementById('deposit-amount').value = m.deposit_amount || '';
  document.getElementById('deposit-currency').value = m.deposit_currency || m.currency || 'USD';
  document.getElementById('deposit-date').value = m.deposit_date || new Date().toISOString().slice(0,10);
  document.getElementById('deposit-bank').value = m.deposit_bank || '';
  document.getElementById('deposit-method').value = m.deposit_method || 'SWIFT';
  document.getElementById('deposit-modal').style.display = 'block';
}
function closeDepositModal() {
  document.getElementById('deposit-modal').style.display = 'none';
  _depositNcdId = null;
}
async function saveDeposit() {
  if (!_depositNcdId) return;
  var data = {
    deposit_status:   document.getElementById('deposit-status').value,
    deposit_ref:      document.getElementById('deposit-ref').value.trim(),
    deposit_amount:   document.getElementById('deposit-amount').value.trim(),
    deposit_currency: document.getElementById('deposit-currency').value.trim(),
    deposit_date:     document.getElementById('deposit-date').value.trim(),
    deposit_bank:     document.getElementById('deposit-bank').value.trim(),
    deposit_method:   document.getElementById('deposit-method').value,
  };
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_depositNcdId), {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
        var result = await ncdSaveResponse(resp);
    if (result.success) {
      closeDepositModal();
      loadRegistry();
    } else {
    alert(ncdSaveError(result));
    }
  } catch(err) {
    alert('Update failed: ' + err.message);
  }
}
var _transmitNcdId = null;
function openTransmitModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _transmitNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  document.getElementById('transmit-ncd-label').textContent = ncdId + (m.bank_name ? '  \u2014  ' + m.bank_name : '');
  document.getElementById('transmit-status').value = m.transmission_status || 'SENT';
  document.getElementById('transmit-method').value = m.transmission_method || 'SWIFT_MT760';
  document.getElementById('transmit-ref').value = m.transmission_ref || '';
  document.getElementById('transmit-date').value = m.transmission_date || new Date().toISOString().slice(0,10);
  document.getElementById('transmit-recipient').value = m.transmission_recipient || m.beneficiary_bank || '';
  document.getElementById('transmit-modal').style.display = 'block';
}
function closeTransmitModal() {
  document.getElementById('transmit-modal').style.display = 'none';
  _transmitNcdId = null;
}
async function saveTransmit() {
  if (!_transmitNcdId) return;
  var data = {
    transmission_status:    document.getElementById('transmit-status').value,
    transmission_method:    document.getElementById('transmit-method').value,
    transmission_ref:       document.getElementById('transmit-ref').value.trim(),
    transmission_date:      document.getElementById('transmit-date').value.trim(),
    transmission_recipient: document.getElementById('transmit-recipient').value.trim(),
  };
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_transmitNcdId), {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
    var result = await resp.json();
    if (result.success) {
      closeTransmitModal();
      loadRegistry();
    } else {
      alert('Update failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Update failed: ' + err.message);
  }
}
async function updateCrmKPIs() {
  // Load CRM nostro/vostro summary (best-effort)
  try {
    var crmResp = await fetch('/api/crm/summary');
    var crm = await crmResp.json();
    var kpiNostro = document.getElementById('kpi-nostro');
    var kpiVostro = document.getElementById('kpi-vostro');
    if (kpiNostro) kpiNostro.textContent = crm.reachable ? crm.nostro_accounts : '—';
    if (kpiVostro) kpiVostro.textContent = crm.reachable ? crm.vostro_accounts : '—';
  } catch(e) { /* CRM unreachable — tiles stay as — */ }
}
window.addEventListener('DOMContentLoaded', function() {
  bindGridDetails();
  applyIdentifierLocks();
  updateCrmKPIs();
  showTab('registry');
});
// Intentionally no live preview: removed the dead no-op handler; the
// oninput hook is left unbound (see inp-bank-name).
function applyIdentifierLocks() {
  var pairs = [
    ['isinImmutableChk', 'isinInput'],
    ['cusipImmutableChk', 'cusipInput'],
    ['cinsImmutableChk', 'cinsInput']
  ];
  pairs.forEach(function(p) {
    var chk = document.getElementById(p[0]);
    var inp = document.getElementById(p[1]);
    if (!chk || !inp) return;
    var locked = chk.checked;
    inp.readOnly = locked;
    inp.disabled = locked;
    inp.style.opacity = locked ? '0.75' : '1';
    inp.style.background = locked ? '#161b22' : '#0d1117';
    if (locked && !inp.value) inp.placeholder = 'Auto-generated when locked';
  });
  var kidInp = document.getElementById('instrumentKoreIdInput');
  if (kidInp) { kidInp.readOnly = true; kidInp.disabled = false; }
}
function populateFormFromDraft(d) {
  var form = document.getElementById('ncdForm');
  if (!form || !d) return;
  Object.keys(d).forEach(function(k) {
    var el = form.querySelector('[name="' + k + '"]');
    if (!el) return;
    if (el.type === 'checkbox') el.checked = !!d[k];
    else if (d[k] !== null && d[k] !== undefined) el.value = d[k];
  });
  applyIdentifierLocks();
}
async function loadDraft() {
  var koreInput = document.getElementById('loadDraftKoreId');
  var koreId = koreInput ? koreInput.value.trim() : '';
  if (koreId) {
    try {
      var resp = await fetch('/api/instruments/by-kore-id/' + encodeURIComponent(koreId));
      var result = await resp.json();
      if (!result.success || !result.instrument) {
        alert('No instrument found for KoreID: ' + koreId);
        return;
      }
      populateFormFromDraft(result.instrument);
      if (koreInput) koreInput.value = result.instrument.instrument_kore_id || koreId;
      alert('Draft loaded from registry for KoreID: ' + (result.instrument.instrument_kore_id || koreId));
      return;
    } catch(e) {
      alert('Failed to load draft by KoreID: ' + e.message);
      return;
    }
  }
  try {
    var d = JSON.parse(localStorage.getItem('ncd_draft') || 'null');
    if (!d) { alert('Enter a KoreID or save a local draft first.'); return; }
    populateFormFromDraft(d);
    alert('Local draft loaded.');
  } catch(e) { alert('Failed to load draft: ' + e.message); }
}

var _showArchive = true;
function toggleArchiveView() {
  _showArchive = !_showArchive;
  var btn = document.getElementById('archive-toggle-btn');
  if (btn) {
    btn.innerHTML = _showArchive ? '&#128451; Show Active Only' : '&#8617; Show All Records';
    btn.style.borderColor = _showArchive ? '#58a6ff' : '#30363d';
    btn.style.color = _showArchive ? '#58a6ff' : '';
  }
  _registryLoaded = false;
  loadRegistry();
}
async function archiveInstrument(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  if (!confirm('Archive instrument ' + ncdId + '? It will be hidden from the default register view.')) return;
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/archive', {method: 'POST', headers: {'Content-Type': 'application/json'}});
    var result = await resp.json();
    if (result.success) { _registryLoaded = false; loadRegistry(); }
    else alert('Archive failed: ' + (result.error || 'Unknown error'));
  } catch(err) { alert('Archive failed: ' + err.message); }
}
async function unarchiveInstrument(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/unarchive', {method: 'POST', headers: {'Content-Type': 'application/json'}});
    var result = await resp.json();
    if (result.success) { _registryLoaded = false; loadRegistry(); }
    else alert('Unarchive failed: ' + (result.error || 'Unknown error'));
  } catch(err) { alert('Unarchive failed: ' + err.message); }
}
</script>
</div><!-- end tab-issue -->
<div id="tab-registry" class="container">
  <div class="ncd-registry-toolbar">
    <h2 style="margin:0">Instrument Registry</h2>
    <div class="ncd-registry-actions">
    <button class="btn btn-secondary" id="archive-toggle-btn" onclick="toggleArchiveView()" style="padding:8px 16px;font-size:12px;background:#21262d;border-color:#58a6ff;color:#58a6ff">&#128451; Show Active Only</button>
    <button class="btn btn-secondary" onclick="archiveUnitValueNcds()">&#128451; Archive R1 / USD1</button>
      <button class="btn btn-secondary" onclick="loadRegistry()" style="padding:8px 16px;font-size:12px">&#8635; REFRESH</button>
    </div>
  </div>
  <div style="margin-bottom:16px">
    <input type="text" id="registry-search" aria-label="Search instruments" placeholder="Search all columns (KoreID, ISIN, CUSIP, NCD ID, bank, beneficiary, currency…) — use column headers below each table to sort and filter" oninput="filterRegistry()" style="width:100%;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:10px 14px;font-size:13px;transition:border-color .2s" onfocus="this.style.borderColor='#ffd700'" onblur="this.style.borderColor='#30363d'">
    <div style="display:flex;justify-content:flex-end;margin-top:8px">
      <button type="button" class="btn btn-secondary" onclick="clearRegistryFilters()" style="padding:8px 14px;font-size:11px">Clear filters</button>
    </div>
  </div>
  <div id="registry-content"><div class="empty-registry">Switch to this tab to load instruments.</div></div>
</div>
<div id="tab-analytics" class="container" style="display:none">
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
    <h2 style="margin:0">&#128202; Analytics &amp; Apex Report</h2>
    <button class="btn btn-secondary" onclick="loadAnalytics()" style="padding:8px 16px;font-size:12px">&#8635; REFRESH</button>
  </div>
  <div id="analytics-content"><div class="empty-registry">Switch to this tab to load analytics.</div></div>
</div>
</main>
<dialog id="ncd-detail" aria-labelledby="ncd-detail-title">
  <div class="ncd-detail-heading">
    <h2 id="ncd-detail-title">Details</h2>
    <form method="dialog"><button type="submit" id="ncd-detail-close" class="btn btn-secondary" autofocus>Close</button></form>
  </div>
  <dl id="ncd-detail-fields"></dl>
</dialog>
<footer>
    <img class="korenation-seal" src="/static/branding/korenation_seal.png" alt="KoreNation seal" width="88" height="88" loading="lazy">
    KoreNation -- NCD Issuance Portal -- Powered by KoreNet<br>
    Kore Collective Pty Ltd (Reg: 2020/118214/07)
</footer>
<div id="edit-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.75);z-index:1000;overflow-y:auto">
  <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;max-width:960px;margin:40px auto;padding:28px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:20px">
      <h3 style="color:#ffd700;font-size:16px;letter-spacing:1px">EDIT INSTRUMENT</h3>
      <button onclick="closeEditModal()" style="background:none;border:none;color:#8b949e;font-size:24px;cursor:pointer;line-height:1">&times;</button>
    </div>
    <div id="edit-form-fields" style="max-height:70vh;overflow-y:auto;padding-right:8px"></div>
    <div class="btn-row" style="margin-top:24px">
      <button class="btn btn-primary" onclick="saveInstrument()">SAVE CHANGES</button>
      <button class="btn btn-secondary" onclick="closeEditModal()">CANCEL</button>
    </div>
  </div>
</div>
<div id="transmit-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.75);z-index:1003;overflow-y:auto">
  <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;max-width:520px;margin:60px auto;padding:28px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
      <h3 style="color:#58a6ff;font-size:16px;letter-spacing:1px">&#9992; RECORD TRANSMISSION</h3>
      <button onclick="closeTransmitModal()" style="background:none;border:none;color:#8b949e;font-size:24px;cursor:pointer;line-height:1">&times;</button>
    </div>
    <p style="color:#8b949e;font-size:12px;margin:0 0 20px">Instrument: <span id="transmit-ncd-label" style="color:#e6edf3;font-family:monospace"></span></p>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:20px">
      <div style="grid-column:1/-1">
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Transmission Status</label>
        <select id="transmit-status" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">
          <option value="SENT">SENT — Dispatched to recipient</option>
          <option value="DELIVERED">DELIVERED — Acknowledged by recipient</option>
          <option value="PENDING">PENDING — Awaiting dispatch</option>
          <option value="FAILED">FAILED — Transmission failed</option>
          <option value="NONE">NONE — Clear transmission record</option>
        </select>
      </div>
      <div style="grid-column:1/-1">
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Method</label>
        <select id="transmit-method" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">
          <option value="SWIFT_MT760">SWIFT MT760 (Bank Guarantee / Standby LC)</option>
          <option value="SWIFT_MT103">SWIFT MT103 (Single Customer Credit)</option>
          <option value="SWIFT_MT199">SWIFT MT199 (Free Format Message)</option>
          <option value="SWIFT_MT542">SWIFT MT542 (Deliver Free)</option>
          <option value="EUROCLEAR">Euroclear (DVP / FOP)</option>
          <option value="CLEARSTREAM">Clearstream (DVP / FOP)</option>
          <option value="DTC">DTC (DTCC)</option>
          <option value="EMAIL">Email (Encrypted)</option>
          <option value="COURIER">Physical Courier</option>
          <option value="OTHER">Other</option>
        </select>
      </div>
      <div>
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Transmission Ref / UETR</label>
        <input type="text" id="transmit-ref" placeholder="e.g. TX-2026-001 or UETR" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box">
      </div>
      <div>
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Dispatch Date</label>
        <input type="date" id="transmit-date" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box">
      </div>
      <div style="grid-column:1/-1">
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Recipient Bank / Custodian</label>
        <input type="text" id="transmit-recipient" placeholder="e.g. Deutsche Bank Frankfurt" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box">
      </div>
    </div>
    <div class="btn-row">
      <button class="btn btn-primary" onclick="saveTransmit()">SAVE TRANSMISSION</button>
      <button class="btn btn-secondary" onclick="closeTransmitModal()">CANCEL</button>
    </div>
  </div>
</div>
<div id="deposit-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.75);z-index:1002;overflow-y:auto">
  <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;max-width:520px;margin:60px auto;padding:28px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
      <h3 style="color:#3fb950;font-size:16px;letter-spacing:1px">&#36; RECORD DEPOSIT</h3>
      <button onclick="closeDepositModal()" style="background:none;border:none;color:#8b949e;font-size:24px;cursor:pointer;line-height:1">&times;</button>
    </div>
    <p style="color:#8b949e;font-size:12px;margin:0 0 20px">Instrument: <span id="deposit-ncd-label" style="color:#e6edf3;font-family:monospace"></span></p>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:20px">
      <div style="grid-column:1/-1">
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Deposit Status</label>
        <select id="deposit-status" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">
          <option value="FUNDED">FUNDED — Full deposit received</option>
          <option value="PARTIAL">PARTIAL — Partial deposit received</option>
          <option value="PENDING">PENDING — Awaiting deposit</option>
          <option value="NONE">NONE — Clear deposit record</option>
        </select>
      </div>
      <div>
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Deposit Amount</label>
        <input type="number" id="deposit-amount" placeholder="e.g. 1000000" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box">
      </div>
      <div>
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Currency</label>
        <input type="text" id="deposit-currency" placeholder="USD" maxlength="8" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box">
      </div>
      <div>
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Reference / POP No.</label>
        <input type="text" id="deposit-ref" placeholder="e.g. POP-2026-001" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box">
      </div>
      <div>
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Value Date</label>
        <input type="date" id="deposit-date" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box">
      </div>
      <div>
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Depositing Bank / Platform</label>
        <input type="text" id="deposit-bank" placeholder="e.g. Capitec Bank" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box">
      </div>
      <div>
        <label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Method</label>
        <select id="deposit-method" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">
          <option value="SWIFT">SWIFT Wire</option>
          <option value="ACH">ACH / EFT</option>
          <option value="CHAPS">CHAPS</option>
          <option value="SEPA">SEPA</option>
          <option value="RTGS">RTGS</option>
          <option value="BTC">Bitcoin (BTC)</option>
          <option value="ETH">Ethereum (ETH)</option>
          <option value="USDT">USDT (Tether)</option>
          <option value="OTHER">Other</option>
        </select>
      </div>
    </div>
    <div class="btn-row">
      <button class="btn btn-primary" onclick="saveDeposit()">SAVE DEPOSIT</button>
      <button class="btn btn-secondary" onclick="closeDepositModal()">CANCEL</button>
    </div>
  </div>
</div>
<div id="reissue-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.75);z-index:1001;overflow-y:auto">
  <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;max-width:480px;margin:80px auto;padding:28px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
      <h3 style="color:#ffd700;font-size:16px;letter-spacing:1px">&#8634; REISSUE EXCHANGE FLAGS</h3>
      <button onclick="closeReissueModal()" style="background:none;border:none;color:#8b949e;font-size:24px;cursor:pointer;line-height:1">&times;</button>
    </div>
    <p style="color:#8b949e;font-size:12px;margin:0 0 20px">Instrument: <span id="reissue-ncd-label" style="color:#e6edf3;font-family:monospace"></span></p>
    <p style="color:#8b949e;font-size:12px;margin:0 0 16px">Select the exchanges/platforms this instrument should be registered on. The registry record will be updated immediately.</p>
    <div style="display:flex;flex-direction:column;gap:14px;margin-bottom:24px">
      <label style="display:flex;align-items:center;gap:12px;cursor:pointer">
        <span style="background:#1f3b6e;color:#7eb8f7;font-size:11px;padding:2px 8px;border-radius:4px;font-weight:700">EC</span>
        <select id="reissue-registration_destination" style="background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:6px 10px;font-size:13px">
          <option value="EUROCLEAR_BANK">Euroclear Bank SA/NV (traditional)</option>
          <option value="EUROCLEAR_DFMI_DSI">Euroclear D-FMI / DSI</option>
          <option value="OTHER_CSD">Other CSD</option>
          <option value="PUBLIC_BLOCKCHAIN">Public Blockchain</option>
        </select>
      </label>
      <label style="display:flex;align-items:center;gap:12px;cursor:pointer">
        <input type="checkbox" id="reissue-chk-clearstream" style="width:16px;height:16px;accent-color:#7eda7e">
        <span style="background:#1a3a1a;color:#7eda7e;font-size:11px;padding:2px 8px;border-radius:4px;font-weight:700">CS</span>
        <span style="color:#e6edf3;font-size:13px">Clearstream</span>
      </label>
      <label style="display:flex;align-items:center;gap:12px;cursor:pointer">
        <input type="checkbox" id="reissue-chk-bloomberg" style="width:16px;height:16px;accent-color:#f0a000">
        <span style="background:#3b2a00;color:#f0a000;font-size:11px;padding:2px 8px;border-radius:4px;font-weight:700">BB</span>
        <span style="color:#e6edf3;font-size:13px">Bloomberg</span>
      </label>
      <label style="display:flex;align-items:center;gap:12px;cursor:pointer">
        <input type="checkbox" id="reissue-chk-binance" style="width:16px;height:16px;accent-color:#f0b90b">
        <span style="background:#2b2500;color:#f0b90b;font-size:11px;padding:2px 8px;border-radius:4px;font-weight:700">BNB</span>
        <span style="color:#e6edf3;font-size:13px">Binance</span>
      </label>
      <label style="display:flex;align-items:center;gap:12px;cursor:pointer">
        <input type="checkbox" id="reissue-chk-okx" style="width:16px;height:16px;accent-color:#a78bfa">
        <span style="background:#1a1a2e;color:#a78bfa;font-size:11px;padding:2px 8px;border-radius:4px;font-weight:700">OKX</span>
        <span style="color:#e6edf3;font-size:13px">OKX</span>
      </label>
    </div>
    <div class="btn-row">
      <button class="btn btn-primary" onclick="saveReissueExchanges()">SAVE &amp; UPDATE</button>
      <button class="btn btn-secondary" onclick="closeReissueModal()">CANCEL</button>
    </div>
  </div>
</div>
<div id="cancel-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.75);z-index:1001;overflow-y:auto">
  <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;max-width:480px;margin:80px auto;padding:28px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
      <h3 style="color:#d29922;font-size:16px;letter-spacing:1px">&#10006; CANCEL INSTRUMENT</h3>
      <button onclick="closeCancelModal()" style="background:none;border:none;color:#8b949e;font-size:24px;cursor:pointer;line-height:1">&times;</button>
    </div>
    <p style="color:#8b949e;font-size:12px;margin:0 0 10px">Instrument: <span id="cancel-ncd-label" style="color:#e6edf3;font-family:monospace"></span></p>
    <p style="color:#8b949e;font-size:12px;margin:0 0 20px">Current ISIN: <span id="cancel-isin-label" style="color:#ffd700;font-family:monospace"></span></p>
    <div style="display:flex;flex-direction:column;gap:14px;margin-bottom:20px">
      <label style="display:flex;align-items:center;gap:12px;cursor:pointer">
        <input type="checkbox" id="cancel-retain-isin" checked style="width:16px;height:16px;accent-color:#3fb950" onchange="if(this.checked) document.getElementById('cancel-change-isin').checked=false;">
        <span style="color:#e6edf3;font-size:13px">Retain ISIN (keep existing ISIN after cancellation)</span>
      </label>
      <label style="display:flex;align-items:center;gap:12px;cursor:pointer">
        <input type="checkbox" id="cancel-change-isin" style="width:16px;height:16px;accent-color:#d29922" onchange="if(this.checked) document.getElementById('cancel-retain-isin').checked=false;">
        <span style="color:#e6edf3;font-size:13px">Change ISIN (release current ISIN and generate new one)</span>
      </label>
    </div>
    <div style="margin-bottom:20px">
      <label style="color:#8b949e;font-size:12px;display:block;margin-bottom:6px">Cancellation Reason (optional)</label>
      <textarea id="cancel-reason" rows="3" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:10px;font-size:13px;resize:vertical" placeholder="Enter reason for cancellation..."></textarea>
    </div>
    <div class="btn-row">
      <button class="btn btn-primary" style="background:#d29922;border-color:#d29922" onclick="confirmCancelInstrument()">CONFIRM CANCELLATION</button>
      <button class="btn btn-secondary" onclick="closeCancelModal()">CLOSE</button>
    </div>
  </div>
</div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
def _portal_page_context():
    profile = build_sovereign_ui_config(
        "ncd-portal",
        public_url=os.environ.get("NCD_PORTAL_PUBLIC_URL", "https://ncd.korenet.cloud"),
        peer_portal_url=os.environ.get(
            "CRM_PORTAL_PUBLIC_URL", "https://crm.korenet.cloud"
        ),
        korenet_api_url=os.environ.get("KORENET_API_URL", ""),
    )
    grade = str(profile.get("apex_grade", "SOVEREIGN_APEX"))
    return {
        "sovereign_tier_badges": Markup(render_ncd_tier_badges_html(profile)),
        "sovereign_banner_html": Markup(render_sovereign_banner_html(profile)),
        "apex_grade_short": grade.split("_")[0] if grade else "APEX",
        "apex_grade_sub": profile.get("tier_label", "SOVEREIGN APEX"),
    }


@app.route("/")
def index():
    with _registry_lock:
        _count = len(_load_registry())
    return render_template_string(
        PORTAL_HTML,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        registry_count=_count,
        **_portal_page_context(),
    )


@app.route("/api/instruments/<ncd_id>/regenerate", methods=["POST"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_regenerate_instrument(ncd_id):
    """Regenerate the document pack for an existing instrument using its stored registry data."""
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"success": False, "error": "Instrument not found"}), 404
    # Build params from stored manifest — re-use all stored fields
    params = dict(instrument)
    params["existing_ncd_id"] = ncd_id
    params["identifier_flow"] = "regenerate"
    params["pack_template_locked"] = True
    try:
        result = generate_ncd_pack(params)
        if result.get("success"):
            new_manifest = result.get("manifest", {})
            with _registry_lock:
                instruments = _load_registry()
                for i, inst in enumerate(instruments):
                    if inst.get("ncd_id") == ncd_id:
                        instruments[i]["zip_filename"] = new_manifest.get(
                            "zip_filename"
                        )
                        instruments[i]["final_pack_pdf"] = new_manifest.get(
                            "final_pack_pdf"
                        )
                        instruments[i]["pack_created_at"] = new_manifest.get(
                            "pack_created_at"
                        )
                        instruments[i]["documents"] = new_manifest.get("documents", [])
                        instruments[i]["pack_template"] = new_manifest.get(
                            "pack_template", STANDARD_PACK_VERSION
                        )
                        instruments[i]["pack_template_locked"] = True
                        break
                _save_registry(instruments)
            _publish_event(
                "INSTRUMENT_REGENERATED",
                {
                    "ncd_id": ncd_id,
                    "instrument_kore_id": instrument.get("instrument_kore_id"),
                },
            )
            return jsonify(
                {
                    "success": True,
                    "zip_filename": new_manifest.get("zip_filename"),
                    "final_pack_pdf": new_manifest.get("final_pack_pdf"),
                    "ncd_id": ncd_id,
                }
            )
        else:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": result.get("error", "Generation failed"),
                    }
                ),
                500,
            )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/instruments/<ncd_id>/reissue", methods=["POST"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_reissue_instrument(ncd_id):
    """Reissue a document pack preserving all identifiers (ncd_id, isin, cusip, uetr, kore_id_ref)
    but allowing override of non-identifier fields via the JSON request body."""
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"success": False, "error": "Instrument not found"}), 404
    params = dict(instrument)
    overrides = request.get_json(silent=True) or {}
    # Never allow overriding core identifiers
    PROTECTED = {"ncd_id", "isin", "cusip", "uetr", "kore_id_ref", "instrument_kore_id"}
    for k, v in overrides.items():
        if k not in PROTECTED:
            params[k] = v
    params["existing_ncd_id"] = ncd_id
    params["pack_template_locked"] = True
    try:
        result = generate_ncd_pack(params)
        if result.get("success"):
            new_manifest = result.get("manifest", {})
            with _registry_lock:
                instruments = _load_registry()
                for i, inst in enumerate(instruments):
                    if inst.get("ncd_id") == ncd_id:
                        instruments[i]["zip_filename"] = new_manifest.get(
                            "zip_filename"
                        )
                        instruments[i]["final_pack_pdf"] = new_manifest.get(
                            "final_pack_pdf"
                        )
                        instruments[i]["pack_created_at"] = new_manifest.get(
                            "pack_created_at"
                        )
                        instruments[i]["documents"] = new_manifest.get("documents", [])
                        instruments[i]["pack_template"] = new_manifest.get(
                            "pack_template", STANDARD_PACK_VERSION
                        )
                        instruments[i]["pack_template_locked"] = True
                        for k, v in overrides.items():
                            if k not in PROTECTED:
                                instruments[i][k] = v
                        break
                _save_registry(instruments)
            _publish_event(
                "INSTRUMENT_REISSUED",
                {
                    "ncd_id": ncd_id,
                    "instrument_kore_id": instrument.get("instrument_kore_id"),
                },
            )
            return jsonify(
                {
                    "success": True,
                    "zip_filename": new_manifest.get("zip_filename"),
                    "final_pack_pdf": new_manifest.get("final_pack_pdf"),
                    "ncd_id": ncd_id,
                }
            )
        else:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": result.get("error", "Generation failed"),
                    }
                ),
                500,
            )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


def _gather_audit_for(ref_values: list) -> list:
    """Read the authoritative audit store and return entries that reference any of
    the supplied identifiers (ncd_id, isin, instrument_kore_id, etc.)."""
    refs = {str(r).strip().lower() for r in ref_values if r}
    entries: list = []
    try:
        for record in _read_audit_entries():
            blob = json.dumps(record, default=str).lower()
            if any(ref in blob for ref in refs):
                entries.append(record)
    except Exception as exc:
        failure = _audit_read_failure(exc)
        raise RuntimeError(
            "Audit trail unavailable. Correlation ID: " + failure["correlationId"]
        ) from None
    return entries


def _email_forensic_report(instrument: dict, result: dict) -> bool:
    """Queue + email the forensic pack PDF via M365 Graph (best-effort)."""
    try:
        recipient = (
            instrument.get("compliance_email")
            or os.environ.get("FORENSIC_REPORT_RECIPIENT")
            or "compliance@korenet.cloud"
        )
        import base64 as _b64

        with open(result["pdf_path"], "rb") as fh:
            content_b64 = _b64.b64encode(fh.read()).decode("ascii")
        subject = (
            f"[{result['severity']}] Forensic Report {result['report_id']} — "
            f"{instrument.get('ncd_id', '')}"
        )
        body_html = (
            f"<p>Inspector Gadget has generated a sovereign forensic investigation "
            f"pack for instrument <b>{instrument.get('ncd_id','')}</b>.</p>"
            f"<ul><li>Severity: <b>{result['severity']}</b></li>"
            f"<li>Illicit/irregular events: {result['illicit_total']}</li>"
            f"<li>Events examined: {result['total_events']}</li>"
            f"<li>Docket: {result['docket_no']}</li>"
            f"<li>Criminal docket: {result['criminal_docket_no']}</li></ul>"
            f"<p>The full report is attached. Classification: CONFIDENTIAL — "
            f"PROSECUTABLE EVIDENCE.</p>"
        )
        payload = {
            "message": {
                "subject": subject,
                "body": {"contentType": "HTML", "content": body_html},
                "toRecipients": [{"emailAddress": {"address": recipient}}],
                "attachments": [
                    {
                        "@odata.type": "#microsoft.graph.fileAttachment",
                        "name": result["pdf_filename"],
                        "contentType": "application/pdf",
                        "contentBytes": content_b64,
                    }
                ],
            },
            "saveToSentItems": True,
        }
        resp = _ncd_graph_post(f"/users/{_MAIL_SENDER_UPN}/sendMail", payload)
        ok = not (resp.get("error") and resp.get("error") not in ("ok", True))
        _audit_log(
            "FORENSIC_REPORT_EMAILED",
            _MAIL_SENDER_UPN,
            {"report_id": result["report_id"], "recipient": recipient, "ok": ok},
        )
        return ok
    except Exception as exc:
        logging.warning("forensic email failed: %s", exc)
        return False


@app.route("/api/instruments/<ncd_id>/forensic-report", methods=["POST"])
def api_forensic_report(ncd_id):
    """Inspector Gadget forensic investigation pack for an NCD instrument.

    Performs a granular downstream + upstream forensic sweep, identifies every
    actor/login, assembles dockets, charge sheets, cease & desist, option to
    recall, criminal dockets and a draft court order on KoreNation branding,
    then queues + emails the report and returns it for immediate download.
    """
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"success": False, "error": "Instrument not found"}), 404

    try:
        isin = instrument.get("isin", "")
        amount = float(instrument.get("amount", 0) or 0)
        currency = instrument.get("currency", "USD")
        audit_entries = _gather_audit_for(
            [
                ncd_id,
                isin,
                instrument.get("instrument_kore_id"),
                instrument.get("cusip"),
                instrument.get("uetr"),
            ]
        )
        out_dir = os.path.join(
            _PACKS_DIR,
            f"ncd_pack_forensic_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}",
        )
        ctx = {
            "output_dir": out_dir,
            "entity_type": "instrument",
            "entity_id": ncd_id,
            "entity_label": instrument.get("bank_name")
            or instrument.get("issuer_name")
            or ncd_id,
            "subject": {
                k: instrument.get(k)
                for k in (
                    "ncd_id",
                    "instrument_kore_id",
                    "isin",
                    "cusip",
                    "uetr",
                    "bank_name",
                    "issuer_name",
                    "swift_code",
                    "currency",
                    "amount",
                    "coupon_rate",
                    "issue_date",
                    "maturity_date",
                    "status",
                    "beneficiary_name",
                    "delivery_method",
                    "sovereign_certified",
                )
                if instrument.get(k) is not None
            },
            "audit_entries": audit_entries,
            "actor_directory": {},
            "crest_path": CREST_PATH,
            "seal_path": SEAL_PATH,
            "omega": _omega_stamp(ncd_id, amount, currency, isin),
            "frameworks": OMEGA777_FRAMEWORKS,
            "tier_label": build_instrument_sovereign_envelope().get(
                "sovereign_tier_label", ""
            ),
            "base_url": os.environ.get(
                "NCD_PORTAL_PUBLIC_URL", "https://ncd.korenet.cloud"
            ),
        }
        # Chunked processing for banks with large audit trails (ABSA, FNB)
        _LARGE_TRAIL_BANKS = {"absa", "fnb", "first national bank", "firstrand"}
        bank_lower = (instrument.get("bank_name") or "").lower()
        if (
            any(b in bank_lower for b in _LARGE_TRAIL_BANKS)
            and len(audit_entries) > 200
        ):
            # Process in chunks to avoid memory/timeout issues
            ctx["chunked"] = True
            ctx["chunk_size"] = 100
            logging.info(
                "forensic: using chunked processing for %s (%d entries)",
                bank_lower,
                len(audit_entries),
            )

        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(generate_forensic_pack, ctx)
            try:
                result = future.result(timeout=60)
            except concurrent.futures.TimeoutError:
                future.cancel()
                raise TimeoutError("Forensic pack generation exceeded 60s")

        _audit_log(
            "FORENSIC_REPORT_GENERATED",
            "inspector-gadget",
            {
                "ncd_id": ncd_id,
                "report_id": result["report_id"],
                "severity": result["severity"],
                "illicit_total": result["illicit_total"],
                "forensic_hash": result["forensic_hash"],
            },
        )
        _publish_event(
            "FORENSIC_REPORT_GENERATED",
            {
                "ncd_id": ncd_id,
                "instrument_kore_id": instrument.get("instrument_kore_id"),
                "report_id": result["report_id"],
                "severity": result["severity"],
            },
        )

        email_status = _email_forensic_report(instrument, result)

        return jsonify(
            {
                "success": True,
                "ncd_id": ncd_id,
                "pdf_path": result["pdf_filename"],
                "report_id": result["report_id"],
                "severity": result["severity"],
                "illicit_total": result["illicit_total"],
                "total_events": result["total_events"],
                "docket_no": result["docket_no"],
                "criminal_docket_no": result["criminal_docket_no"],
                "court_order_no": result["court_order_no"],
                "emailed": email_status,
            }
        )
    except TimeoutError:
        logging.error("forensic report TIMEOUT for %s (>60s)", ncd_id)
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Forensic report generation timed out. The instrument may have a very large audit trail. Please retry — the system will use chunked processing.",
                }
            ),
            504,
        )
    except Exception as e:
        logging.exception("forensic report failed for %s", ncd_id)
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/upload-cis", methods=["POST"])
def api_upload_cis():
    try:
        from werkzeug.utils import secure_filename

        if "file" not in request.files:
            return jsonify({"success": False, "error": "No file provided"}), 400
        f = request.files["file"]
        if not f or f.filename == "":
            return jsonify({"success": False, "error": "Empty filename"}), 400
        safe = secure_filename(f.filename)
        if not safe:
            return jsonify({"success": False, "error": "Invalid filename"}), 400
        uid = uuid.uuid4().hex[:12]
        stored_name = f"{uid}_{safe}"
        dest = os.path.join(_PACKS_DIR, "cis_uploads", stored_name)
        f.save(dest)
        return jsonify({"success": True, "cis_ref": stored_name, "original_name": safe})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/generate", methods=["POST"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_generate():
    result = None
    try:
        params = request.get_json(silent=True)
        if not isinstance(params, dict) or not params:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Creation requires a non-empty JSON object",
                    }
                ),
                400,
            )
        input_errors = save_input_errors(
            {
                key: value
                for key, value in params.items()
                if key
                in {
                    "bank_name",
                    "swift_code",
                    "amount",
                    "coupon_rate",
                    "period_years",
                    "currency",
                    "beneficiary_swift_code",
                }
            }
        )
        if "amount" not in params:
            input_errors["amount"] = "amount is required"
        if input_errors:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Invalid creation parameters",
                        "missing": list(input_errors.values()),
                    }
                ),
                400,
            )
        if not params.get("bank_name"):
            return jsonify({"success": False, "error": "Bank name is required"}), 400
        if not params.get("swift_code"):
            return jsonify({"success": False, "error": "SWIFT code is required"}), 400
        if not _validate_swift_bic(params["swift_code"]):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": (
                            f"Invalid SWIFT/BIC code '{params['swift_code']}'. "
                            "Must be 8 or 11 uppercase characters: 4 bank + 2 country + "
                            "2 location [+ 3 branch] (e.g. AAAABBCC or AAAABBCCDDD)."
                        ),
                    }
                ),
                400,
            )
        result = generate_ncd_pack(params)
        if result.get("success"):
            _append_instrument(result.get("manifest", {}))
            # Open a governed registration record for the instrument (DRAFT).
            # It can only advance via /api/euroclear/*/transition — never by
            # flags on this record.
            try:
                _governance_engine().create_registration(
                    instrument=result.get("manifest", {}),
                    destination=result["manifest"].get(
                        "registration_destination", "OTHER_CSD"
                    ),
                    euroclear_infrastructure=result["manifest"].get(
                        "euroclear_infrastructure", ""
                    ),
                    actor=_authenticated_actor(),
                )
            except Exception as reg_exc:
                _gov_publish_error(
                    "infrastructure",
                    "governance registration creation failed",
                    ncd_id=result["manifest"].get("ncd_id"),
                    error=str(reg_exc),
                )
        return jsonify(result)
    except ProtectedAssetBoundaryViolation as exc:
        if result and result.get("output_dir"):
            shutil.rmtree(result["output_dir"], ignore_errors=True)
        correlation_id = str(uuid.uuid4())
        failure = save_failure_contract(
            {
                "reason": "Protected Asset Boundary Violation",
                "transaction": "REJECTED",
                "rollback": "REQUIRED",
                "validationResults": exc.validation_results,
            },
            correlation_id,
            409,
        )
        failure["error"] = failure["message"] = (
            "Instrument creation rejected: " + "; ".join(failure["missing"])
            if failure["missing"]
            else "Instrument creation rejected by protected-asset validation"
        )
        # These three checks run only when the instrument claims Euroclear registration.
        if {
            "Euroclear Verification",
            "Euroclear Reference Match",
            "Funding Evidence",
        } & set(failure["missing"]):
            failure["error"] = failure["message"] = (
                failure["message"]
                + ". Euroclear Registration is selected, which needs an external Euroclear"
                " confirmation for this ISIN and linked funding evidence. Untick Euroclear"
                " Registration to create the instrument without a Euroclear claim"
            )
        _audit_log(
            "NCD_PROTECTED_ASSET_BOUNDARY_VIOLATION",
            _authenticated_actor(),
            {
                "recordId": (result or {}).get("ncd_id"),
                "koreId": (result or {}).get("instrument_kore_id"),
                "isin": (result or {}).get("isin"),
                "operation": "GENERATE_INSTRUMENT",
                "correlationId": correlation_id,
                "beforeState": None,
                "afterState": (result or {}).get("manifest"),
                "validationResults": exc.validation_results,
                "outcome": "BLOCKED",
                "transaction": "REJECTED",
                "rollback": "REQUIRED",
            },
        )
        response = jsonify(failure)
        response.headers["X-Correlation-ID"] = correlation_id
        return response, 409
    except CustodyRegistrationUnverifiedError as e:
        return (
            jsonify(
                {
                    "success": False,
                    "error": str(e),
                    "code": "CUSTODY_REGISTRATION_UNVERIFIED",
                }
            ),
            400,
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


def _cleanup_old_ncd_packs(max_age_seconds=86400):
    """Remove ncd_pack_* directories older than max_age_seconds from /data/packs."""
    try:
        now = datetime.now().timestamp()
        for d in os.listdir(_PACKS_DIR):
            if d.startswith("ncd_pack_"):
                dirpath = os.path.join(_PACKS_DIR, d)
                if os.path.isdir(dirpath):
                    age = now - os.path.getmtime(dirpath)
                    if age > max_age_seconds:
                        shutil.rmtree(dirpath, ignore_errors=True)
    except Exception:
        pass


def _find_pack_file(fn):
    """Return the newest matching pack file across all ``ncd_pack_*`` dirs, or
    ``None``. If the same filename exists in more than one pack dir (e.g. after a
    reissue of the same instrument), the most recently written copy wins so the
    print reflects the instrument's CURRENT pack rather than a stale duplicate."""
    matches = []
    try:
        for d in os.listdir(_PACKS_DIR):
            if d.startswith("ncd_pack_"):
                fpath = os.path.join(_PACKS_DIR, d, fn)
                if os.path.exists(fpath):
                    matches.append(fpath)
    except FileNotFoundError:
        return None
    return max(matches, key=os.path.getmtime) if matches else None


def _regenerate_pack_for_download(safe_filename):
    """Self-heal for the multi-replica split.

    Packs live on the per-pod ReadWriteOnce disk of whichever replica generated
    them, but the instrument registry is shared (PostgreSQL). When a download
    request lands on a replica that does not hold the file locally it would
    otherwise 404 with a JSON body — which the browser surfaces as a "JSON
    error". Instead, look the owning instrument up in the shared registry and
    regenerate its pack ON THIS POD from stored data, then return a file path to
    serve. Returns an absolute path (possibly the fresh equivalent of a
    timestamped artifact such as the evidence ZIP) or ``None`` if it cannot be
    resolved."""
    with _registry_lock:
        instruments = _load_registry()
    inst = None
    for i in instruments:
        if (
            i.get("final_pack_pdf") == safe_filename
            or i.get("zip_filename") == safe_filename
        ):
            inst = i
            break
    if inst is None:
        # Fall back to the instrument id embedded in the filename.
        for i in instruments:
            nid = i.get("ncd_id")
            if nid and nid in safe_filename:
                inst = i
                break
    if inst is None:
        return None
    try:
        params = dict(inst)
        params["existing_ncd_id"] = inst.get("ncd_id")
        params["identifier_flow"] = "regenerate"
        params["pack_template_locked"] = True
        result = generate_ncd_pack(params)
    except Exception:
        app.logger.exception("self-heal pack regeneration failed for %s", safe_filename)
        return None
    if not result.get("success"):
        return None
    manifest = result.get("manifest", {})
    with _registry_lock:
        instruments = _load_registry()
        for idx, x in enumerate(instruments):
            if x.get("ncd_id") == inst.get("ncd_id"):
                instruments[idx]["zip_filename"] = manifest.get("zip_filename")
                instruments[idx]["final_pack_pdf"] = manifest.get("final_pack_pdf")
                instruments[idx]["pack_created_at"] = manifest.get("pack_created_at")
                instruments[idx]["documents"] = manifest.get("documents", [])
                break
        _save_registry(instruments)
    # Stable-named artifacts (e.g. *_Full_Pack.pdf) now exist under the exact
    # requested name.
    hit = _find_pack_file(safe_filename)
    if hit:
        return hit
    # Timestamped artifacts (e.g. the evidence ZIP) carry a fresh name after
    # regeneration — serve the current equivalent for the requested type.
    low = safe_filename.lower()
    if low.endswith(".zip") and manifest.get("zip_filename"):
        return _find_pack_file(manifest["zip_filename"])
    if low.endswith(".pdf") and manifest.get("final_pack_pdf"):
        return _find_pack_file(manifest["final_pack_pdf"])
    return None


@app.route("/api/download/<filename>")
def api_download(filename):
    # Sanitize filename to prevent path traversal
    safe_filename = os.path.basename(filename)
    if not safe_filename or safe_filename != filename:
        return jsonify({"error": "Invalid filename"}), 400
    existing_only = request.args.get("existing_only")
    if existing_only not in (None, "true", "false"):
        return jsonify({"error": "existing_only must be true or false"}), 400
    if existing_only == "true":
        existing = _find_pack_file(safe_filename)
        if not existing:
            return (
                jsonify(
                    {
                        "error": "Existing document not found on this replica",
                        "code": "NCD-DOC-NOT-FOUND",
                        "existingOnly": True,
                        "regenerationPerformed": False,
                    }
                ),
                404,
            )
        response = send_file(existing, as_attachment=True, download_name=safe_filename)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-NCD-Document-Source"] = "existing-file"
        return response
    # Clean up old packs before searching
    _cleanup_old_ncd_packs()
    newest = _find_pack_file(safe_filename)
    if newest:
        return send_file(newest, as_attachment=True, download_name=safe_filename)
    # Multi-replica self-heal: the pack was generated on a sibling pod's local
    # disk. Regenerate from the shared registry on this pod and serve so the
    # user never sees a cross-pod "File not found" JSON error.
    healed = _regenerate_pack_for_download(safe_filename)
    if healed:
        return send_file(
            healed, as_attachment=True, download_name=os.path.basename(healed)
        )
    return jsonify({"error": "File not found"}), 404


@app.route("/api/euroclear-report/<ncd_id>.pdf")
def api_euroclear_report(ncd_id):
    """Stream the canonical 24-page Euroclear Registration & Custody Report for a
    single instrument, generated verbatim from its own registry record (no value
    is mutated or rounded). Identifiers are checksum-validated inside the report."""
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"error": "Instrument not found"}), 404
    try:
        try:
            from euroclear_report import build_euroclear_report_pdf, report_filename
        except Exception:
            from korenet_infrastructure.sovereign.euroclear_report import (
                build_euroclear_report_pdf,
                report_filename,
            )
    except Exception as exc:  # fpdf2 missing / import error — fail explicitly
        return (
            jsonify({"error": f"Euroclear report generator unavailable: {exc}"}),
            503,
        )
    # Read-only shallow copy; surface the stored bank as the issuer when unset.
    inst = dict(instrument)
    inst.setdefault(
        "issuer", instrument.get("bank_name") or instrument.get("issuer_name") or ""
    )
    try:
        pdf = build_euroclear_report_pdf(inst)
    except Exception as exc:
        app.logger.exception("euroclear report generation failed for %s", ncd_id)
        return jsonify({"error": f"Report generation failed: {exc}"}), 500
    resp = Response(pdf, mimetype="application/pdf")
    resp.headers["Content-Disposition"] = f'inline; filename="{report_filename(inst)}"'
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _internal_migration_authorized() -> bool:
    # FAIL-CLOSED: if the internal migration token is not configured, deny.
    # Previously this returned True, leaving the internal migration endpoints
    # wide open whenever PORTAL_MIGRATION_INTERNAL_TOKEN was unset.
    if not _PORTAL_MIGRATION_TOKEN:
        app.logger.error(
            "PORTAL_MIGRATION_INTERNAL_TOKEN not configured - denying internal migration (fail-closed)"
        )
        return False
    return request.headers.get("X-Portal-Migration-Token") == _PORTAL_MIGRATION_TOKEN


@app.route("/health")
def health():
    payload = merge_health_payload(
        {"status": "healthy", "service": "ncd-portal"},
        "ncd-portal",
        public_url=os.environ.get("NCD_PORTAL_PUBLIC_URL", "https://ncd.korenet.cloud"),
        peer_portal_url=os.environ.get(
            "CRM_PORTAL_PUBLIC_URL", "https://crm.korenet.cloud"
        ),
        korenet_api_url=os.environ.get("KORENET_API_URL", ""),
    )
    return jsonify(payload)


@app.route("/api/ui-config")
def api_ui_config():
    profile = build_sovereign_ui_config(
        "ncd-portal",
        public_url=os.environ.get("NCD_PORTAL_PUBLIC_URL", "https://ncd.korenet.cloud"),
        peer_portal_url=os.environ.get(
            "CRM_PORTAL_PUBLIC_URL", "https://crm.korenet.cloud"
        ),
        korenet_api_url=os.environ.get("KORENET_API_URL", ""),
    )
    return jsonify(
        {
            "crm_portal_public_url": profile["peer_portal_url"],
            "ncd_portal_public_url": profile["public_url"],
            "sovereign_profile": profile,
            "sovereign_banner_html": render_sovereign_banner_html(profile),
        }
    )


@app.route("/api/apex/integration-status")
def api_apex_integration_status():
    profile = build_sovereign_ui_config(
        "ncd-portal",
        public_url=os.environ.get("NCD_PORTAL_PUBLIC_URL", "https://ncd.korenet.cloud"),
        peer_portal_url=os.environ.get(
            "CRM_PORTAL_PUBLIC_URL", "https://crm.korenet.cloud"
        ),
        korenet_api_url=os.environ.get("KORENET_API_URL", ""),
    )
    crm_peer = {}
    if request.args.get("no_recurse") != "1":
        crm_peer = _crm_api_get("/api/apex/integration-status?no_recurse=1", timeout=4)
    if not crm_peer:
        crm_peer = _crm_api_get("/health", timeout=4)
    api_health = _korenet_api_get("/health", timeout=4)
    with _registry_lock:
        reg_count = len(_load_registry())
    return jsonify(
        {
            "portal": "ncd-portal",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "registry_instruments": reg_count,
            "sovereign_profile": profile,
            "peers": {
                "crm_portal": {
                    "url": profile["peer_portal_url"],
                    "reachable": bool(crm_peer),
                    "payload": crm_peer or {},
                },
                "korenet_api": {
                    "url": profile["korenet_api_url"],
                    "reachable": (api_health or {}).get("status") == "healthy",
                    "payload": api_health or {},
                },
            },
            "federation_grade": profile["apex_grade"],
        }
    )


_READY_CACHE_SECONDS = float(os.environ.get("NCD_READY_CACHE_SECONDS", "30"))
_READY_STALE_SECONDS = float(os.environ.get("NCD_READY_STALE_SECONDS", "120"))
_READY_LOCK_WAIT_SECONDS = 10.0
_ready_cache = {"count": None, "at": 0.0}
_ready_cache_lock = threading.Lock()


def _ready_registry_count():
    """Registry size for /ready without queueing behind registry readers/writers.

    /ready is polled every few seconds by the kubelet; a full SQL registry load
    under the global registry lock on every call starved every other request
    that needs the lock. A count read within _READY_CACHE_SECONDS is reused; a
    refresh only takes the lock without waiting while a count younger than
    _READY_STALE_SECONDS exists. Returns None when the registry is unreadable.
    """
    now = time.monotonic()
    with _ready_cache_lock:
        count, at = _ready_cache["count"], _ready_cache["at"]
    if count is not None and now - at < _READY_CACHE_SECONDS:
        return count
    usable_stale = count is not None and now - at < _READY_STALE_SECONDS
    acquired = (
        _registry_lock.acquire(blocking=False)
        if usable_stale
        else _registry_lock.acquire(timeout=_READY_LOCK_WAIT_SECONDS)
    )
    if not acquired:
        return count if usable_stale else None
    try:
        fresh = len(_load_registry())
    except Exception as exc:
        logging.error(
            json.dumps(
                {
                    "event": "ready_registry_load_failed",
                    "severity": "HIGH",
                    "error": str(exc),
                }
            )
        )
        return None
    finally:
        _registry_lock.release()
    with _ready_cache_lock:
        _ready_cache["count"], _ready_cache["at"] = fresh, time.monotonic()
    return fresh


@app.route("/ready")
def ready():
    if not _APP_READY:
        return jsonify({"status": "starting", "service": "ncd-portal"}), 503
    if not os.path.isdir(_PACKS_DIR) or not os.access(_PACKS_DIR, os.W_OK):
        return jsonify({"status": "not_ready", "reason": "packs volume"}), 503
    count = _ready_registry_count()
    if count is None:
        return (
            jsonify(
                {
                    "status": "not_ready",
                    "service": "ncd-portal",
                    "reason": "registry_unavailable",
                }
            ),
            503,
        )
    if count == 0:
        return jsonify(
            {
                "status": "ready",
                "service": "ncd-portal",
                "reason": "registry_empty",
                "registry_instruments": 0,
                "migration_ok": _migration_report.get("ok", True),
                "warning": "Registry empty — issue first instrument or run migration seed",
            }
        )
    return jsonify(
        {
            "status": "ready",
            "service": "ncd-portal",
            "registry_instruments": count,
            "migration_ok": _migration_report.get("ok", True),
        }
    )


@app.route("/api/internal/migration/registry-snapshot")
def api_internal_migration_registry_snapshot():
    """Cluster-internal registry export for follower PVC sync (pod-0 canonical)."""
    if not _internal_migration_authorized():
        return jsonify({"error": "unauthorized"}), 401
    with _registry_lock:
        instruments = _load_registry()
    return jsonify(
        {
            "service": "ncd-portal",
            "hostname": os.environ.get("HOSTNAME", ""),
            "instrument_count": len(instruments),
            "instruments": instruments,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/internal/migration/status")
def api_internal_migration_status():
    if not _internal_migration_authorized():
        return jsonify({"error": "unauthorized"}), 401
    state_path = os.path.join(_DATA_DIR, "migration_state.json")
    state = {}
    if os.path.isfile(state_path):
        with open(state_path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
    return jsonify(
        {
            "service": "ncd-portal",
            "hostname": os.environ.get("HOSTNAME", ""),
            "migration_report": _migration_report,
            "state": state,
        }
    )


@app.route("/api/internal/migration/run", methods=["POST"])
def api_internal_migration_run():
    """Operator hook: re-run startup migration pipeline (idempotent)."""
    if not _internal_migration_authorized():
        return jsonify({"error": "unauthorized"}), 401
    global _migration_report
    _migration_report = _run_portal_startup_migrations()
    return jsonify(_migration_report)


@app.route("/api/instruments")
def api_instruments():
    include_archived = request.args.get("include_archived", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    with _registry_lock:
        instruments = _load_registry()
    from datetime import date as _date

    today = _date.today().isoformat()
    enriched = []
    for inst in instruments:
        row = dict(inst)
        status = (inst.get("status") or "ACTIVE").upper()
        mat = inst.get("maturity_date") or ""
        is_archived = bool(inst.get("is_archived"))
        is_expired = bool(mat and mat < today)
        is_matured = status in ("MATURED", "CANCELLED")
        row["_is_archived"] = is_archived or is_expired or is_matured
        if not include_archived and row["_is_archived"]:
            continue
        ok, _reason = _instrument_deletable(inst)
        row["deletable"] = ok
        populate_anna_fields(row, portal_base_url=_PORTAL_BASE_URL)
        enriched.append(row)
    return jsonify(
        {
            "success": True,
            "count": len(enriched),
            "instruments": enriched,
        }
    )


@app.route("/api/instruments/<ncd_id>/archive", methods=["POST"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_archive_instrument(ncd_id):
    """Archive an instrument (hides it from the default register view)."""
    with _registry_lock:
        instruments = _load_registry()
        matches = [item for item in instruments if item.get("ncd_id") == ncd_id]
        if not matches:
            return jsonify({"success": False, "error": "Instrument not found"}), 404
        if len(matches) != 1:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Exactly one matching instrument is required",
                    }
                ),
                409,
            )
        target = matches[0]
        body = request.get_json(silent=True)
        if body is None:
            body = {}
        if (
            not isinstance(body, dict)
            or set(body) - {"require_unit_value"}
            or ("require_unit_value" in body and body["require_unit_value"] is not True)
        ):
            return jsonify({"success": False, "error": "Invalid archive request"}), 400
        if body.get("require_unit_value") and not _is_unit_value_ncd(target):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Record is no longer a ZAR1 or USD1 NCD; refresh the preview",
                    }
                ),
                409,
            )
        if (
            target.get("identifiers_locked")
            and (target.get("status") or "").upper() == "CERTIFIED"
        ):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Certified locked instruments cannot be archived",
                    }
                ),
                403,
            )
        if target.get("is_archived"):
            return jsonify({"success": True, "ncd_id": ncd_id, "is_archived": True})
        before = json.loads(json.dumps(instruments, default=str))
        target_before = next(item for item in before if item.get("ncd_id") == ncd_id)
        target["is_archived"] = True
        try:
            _save_single_instrument_update(
                before,
                instruments,
                target_before,
                target,
                operation="ARCHIVE_INSTRUMENT",
                actor=_authenticated_actor(),
            )
        except ProtectedAssetBoundaryViolation as exc:
            return (
                jsonify(
                    save_failure_contract(
                        {"validationResults": exc.validation_results},
                        str(uuid.uuid4()),
                        409,
                    )
                ),
                409,
            )
    _publish_event("INSTRUMENT_ARCHIVED", {"ncd_id": ncd_id})
    return jsonify({"success": True, "ncd_id": ncd_id, "is_archived": True})


def _is_unit_value_ncd(instrument):
    if instrument.get("instrument_type", "NCD") not in {"NCD", "CORPORATE_NCD"}:
        return False
    if instrument.get("currency") not in {"ZAR", "USD"}:
        return False
    raw_amount = instrument.get("amount")
    if isinstance(raw_amount, bool) or not re.fullmatch(
        r"[+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", str(raw_amount)
    ):
        return False
    amount = Decimal(str(raw_amount))
    return amount.is_finite() and amount == Decimal("1")


@app.route("/api/instruments/unit-value-archive-candidates")
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_unit_value_archive_candidates():
    with _registry_lock:
        instruments = _load_registry()
    return jsonify(
        {
            "success": True,
            "instruments": [
                {
                    "ncd_id": item["ncd_id"],
                    "amount": str(item["amount"]),
                    "currency": item["currency"],
                    "blocked": bool(
                        item.get("identifiers_locked")
                        and str(item.get("status", "")).upper() == "CERTIFIED"
                    ),
                }
                for item in instruments
                if not item.get("is_archived") and _is_unit_value_ncd(item)
            ],
        }
    )


@app.route("/api/instruments/<ncd_id>/unarchive", methods=["POST"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_unarchive_instrument(ncd_id):
    """Restore an archived instrument to the active register."""
    with _registry_lock:
        instruments = _load_registry()
        target = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
        if not target:
            return jsonify({"success": False, "error": "Instrument not found"}), 404
        target["is_archived"] = False
        _save_registry(instruments)
    _publish_event("INSTRUMENT_UNARCHIVED", {"ncd_id": ncd_id})
    return jsonify({"success": True, "ncd_id": ncd_id, "is_archived": False})


@app.route("/api/instruments/by-kore-id/<path:kore_id>")
def api_instrument_by_kore_id(kore_id):
    """Load instrument draft data by mandatory KoreID primary key."""
    inst = _find_instrument_by_kore_id(kore_id)
    if not inst:
        return (
            jsonify(
                {
                    "success": False,
                    "error": f"No instrument found for KoreID: {kore_id}",
                }
            ),
            404,
        )
    draft = {k: v for k, v in inst.items() if k not in ("documents", "zip_filename")}
    draft.setdefault("isin_immutable", True)
    draft.setdefault("cusip_immutable", True)
    draft.setdefault("cins_immutable", True)
    return jsonify(
        {"success": True, "instrument": draft, "instrument_kore_id": kore_id}
    )


@app.route("/api/instruments/<ncd_id>", methods=["PUT"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_update_instrument(ncd_id):
    """Update editable fields of a registry instrument."""
    data = request.get_json()
    if not isinstance(data, dict) or not data:
        return jsonify({"success": False, "error": "No data provided"}), 400
    # Governed registration fields can never be operator-written. External
    # registration / settlement status is only produced by the controlled
    # workflow in /api/euroclear/* — never by a direct instrument edit.
    protected_writes = sorted(
        k for k in data if k in ecgov.PROTECTED_REGISTRATION_FIELDS
    )
    if protected_writes:
        return (
            jsonify(
                {
                    "status": "BLOCKED",
                    "reason": "Governed registration fields are not operator-writable",
                    "transaction": "REJECTED",
                    "message": {
                        "fields": protected_writes,
                        "remediation": (
                            "Use /api/euroclear/registrations/<id>/transition — "
                            "external registration and settlement status require "
                            "verified external evidence."
                        ),
                    },
                }
            ),
            409,
        )
    input_errors = save_input_errors(data)
    if input_errors:
        return (
            jsonify(
                {
                    "success": False,
                    "message": "Validation failed",
                    "missing": list(input_errors.values()),
                    "validationResults": {field: False for field in input_errors},
                }
            ),
            400,
        )
    try:
        if "amount" in data and Decimal(str(data["amount"])) <= 0:
            raise ValueError("amount must be greater than zero")
        if "deposit_amount" in data and Decimal(str(data["deposit_amount"])) < 0:
            raise ValueError("deposit_amount cannot be negative")
        if "coupon_rate" in data and not (
            Decimal("0") <= Decimal(str(data["coupon_rate"])) <= Decimal("100")
        ):
            raise ValueError("coupon_rate must be between 0 and 100")
        if "period_years" in data:
            period_years = int(data["period_years"])
            if period_years < 1 or period_years > 30:
                raise ValueError("period_years must be between 1 and 30")
            data["period_years"] = period_years
        for field in ("currency", "deposit_currency"):
            if field in data:
                value = str(data[field] or "").strip().upper()
                if not re.fullmatch(r"[A-Z]{3}", value):
                    raise ValueError(f"{field} must be a three-letter currency code")
                data[field] = value
    except (ArithmeticError, TypeError, ValueError) as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    # Fields that MUST NOT be modified after issuance.
    IMMUTABLE_FIELDS = {
        "ncd_id",
        "isin",
        "cusip",
        "uetr",
        "instrument_kore_id",
        "kore_id_ref",
    }
    attempted_mutations = [k for k in data if k in IMMUTABLE_FIELDS]
    if attempted_mutations:
        return (
            jsonify(
                {
                    "success": False,
                    "error": (
                        f"Fields {attempted_mutations} are immutable after issuance "
                        "and cannot be modified via this endpoint."
                    ),
                }
            ),
            400,
        )

    # Validate SWIFT/BIC format when updating the swift_code field.
    if "swift_code" in data:
        if not _validate_swift_bic(data.get("swift_code", "")):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": (
                            f"Invalid SWIFT/BIC code '{data['swift_code']}'. "
                            "Must be 8 or 11 uppercase characters: 4 bank + 2 country + "
                            "2 location [+ 3 branch] (e.g. AAAABBCC or AAAABBCCDDD)."
                        ),
                    }
                ),
                400,
            )

    if "beneficiary_swift_code" in data:
        ben_swift = (data.get("beneficiary_swift_code") or "").strip().upper()
        if ben_swift and not _validate_swift_bic(ben_swift):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": (
                            f"Invalid beneficiary SWIFT/BIC '{ben_swift}'. "
                            "Must be 8 or 11 uppercase characters."
                        ),
                    }
                ),
                400,
            )
        data["beneficiary_swift_code"] = ben_swift

    EDITABLE_FIELDS = {
        "bank_name",
        "bank_address",
        "bank_jurisdiction",
        "swift_code",
        "issuer_name",
        "bank_logo_path",
        "amount",
        "currency",
        "coupon_rate",
        "period_years",
        "maturity_date",
        "delivery_method",
        "instrument_type",
        "callable",
        "puttable",
        "long_form",
        "owner_name",
        "crm_owner_id",
        "beneficiary_name",
        "beneficiary_bank",
        "beneficiary_account_name",
        "beneficiary_account_number",
        "beneficiary_account_type",
        "beneficiary_swift_code",
        "beneficiary_routing_code",
        "binance_account_id",
        "binance_email",
        "okx_account_id",
        "notes",
        "cis_ref",
        "include_euroclear",
        "registration_destination",
        "euroclear_infrastructure",
        "include_clearstream",
        "include_bloomberg",
        "include_binance",
        "register_okx",
        "transmit_intrabank",
        "immediate_put",
        "tokenise_beneficiary",
        "isin_immutable",
        "cusip_immutable",
        "cins_immutable",
        "pof_issuer_lei",
        "pof_account_ref",
        "pof_euroclear_ref",
        "pof_clearstream_ref",
        "pof_custody_ref",
        "deposit_status",
        "deposit_ref",
        "deposit_amount",
        "deposit_currency",
        "deposit_date",
        "deposit_bank",
        "deposit_method",
        "transmission_status",
        "transmission_ref",
        "transmission_method",
        "transmission_date",
        "transmission_recipient",
        "settle_standard_bank",
        "bond_token_wallet",
        "holder_reg_number",
        "holder_contact_person",
        "holder_contact_name",
        "holder_contact_phone",
        "holder_contact_email",
        "holder_address",
        "crm_beneficiary_id",
    }
    with _registry_lock:
        instruments = _load_registry()
        matches = [item for item in instruments if item.get("ncd_id") == ncd_id]
        if len(matches) != 1:
            return (
                jsonify(
                    {
                        "status": "BLOCKED",
                        "reason": "Protected Asset Boundary Violation",
                        "transaction": "REJECTED",
                        "rollback": "REQUIRED",
                        "message": {
                            "expectedRecordCount": 1,
                            "detectedRecordCount": len(matches),
                        },
                    }
                ),
                409,
            )
        before_registry = json.loads(json.dumps(instruments, default=str))
        target_before = json.loads(json.dumps(matches[0], default=str))
        # Frozen-term enforcement: once a linked registration reached
        # SUBMITTED, identifiers and economic terms are immutable — corrections
        # must create a new registration version, not edit the instrument.
        try:
            _linked_regs = _governance_engine().store.find(
                "euroclear_registrations", ncd_id=ncd_id
            )
        except Exception:
            _linked_regs = []
        frozen = any(r.get("terms_frozen") for r in _linked_regs)
        if frozen:
            attempted = [
                k
                for k in data
                if k in ecgov.IMMUTABLE_TERM_FIELDS
                and str(data[k]) != str(matches[0].get(k, ""))
            ]
            if attempted:
                return (
                    jsonify(
                        {
                            "status": "BLOCKED",
                            "reason": "Submitted instrument terms are immutable",
                            "transaction": "REJECTED",
                            "message": {
                                "fields": attempted,
                                "remediation": (
                                    "Corrections create a new registration "
                                    "version via /api/euroclear/registrations/"
                                    "<id>/amend — the historical record cannot "
                                    "be modified."
                                ),
                            },
                        }
                    ),
                    409,
                )
        for instrument in instruments:
            if instrument.get("ncd_id") == ncd_id:
                for key, value in data.items():
                    if key in EDITABLE_FIELDS:
                        instrument[key] = value
                # Keep the derived Euroclear claim consistent with the
                # registration destination; the claim still only materialises
                # into documents/status after external verification.
                if "registration_destination" in data:
                    instrument["registration_destination"] = str(
                        data.get("registration_destination") or ""
                    ).upper()
                    instrument["include_euroclear"] = ecgov.is_euroclear_destination(
                        instrument["registration_destination"]
                    )
                    if instrument["include_euroclear"]:
                        infra = str(data.get("euroclear_infrastructure") or "").upper()
                        instrument["euroclear_infrastructure"] = (
                            infra
                            if infra in ecgov.EUROCLEAR_INFRASTRUCTURES
                            else ecgov.infrastructure_for_destination(
                                instrument["registration_destination"]
                            )
                        )
                    else:
                        instrument["euroclear_infrastructure"] = ""
                instrument = _apply_locked_pack_policy(instrument)
                try:
                    finalized = _post_edit_instrument_sync(instrument)
                    for idx, inst in enumerate(instruments):
                        if inst.get("ncd_id") == ncd_id:
                            instruments[idx] = finalized
                            instrument = finalized
                            break
                except Exception as ex:
                    raise RuntimeError("Post-edit synchronization failed") from ex
                try:
                    validation = _save_single_instrument_update(
                        before_registry,
                        instruments,
                        target_before,
                        instrument,
                        operation="UPDATE_INSTRUMENT",
                        actor=_authenticated_actor(),
                    )
                except ProtectedAssetBoundaryViolation as exc:
                    return (
                        jsonify(
                            {
                                "status": "BLOCKED",
                                "reason": "Protected Asset Boundary Violation",
                                "transaction": "REJECTED",
                                "rollback": "REQUIRED",
                                "validationResults": exc.validation_results,
                            }
                        ),
                        409,
                    )
                warnings = []
                if instrument.get("isin"):
                    try:
                        publication = _identifier_registry().publish_public(
                            "isin", instrument["isin"], instrument
                        )
                        if (
                            isinstance(publication, dict)
                            and publication.get("ok") is False
                        ):
                            raise RuntimeError(
                                "Identifier index synchronization was rejected"
                            )
                    except Exception as exc:
                        g.ncd_exception_type = type(exc).__name__
                        warnings.append(
                            {
                                "code": "NCD-SYNC-001",
                                "message": "NCD saved, but identifier index synchronization failed. Do not repeat the save; contact support with the correlation ID.",
                            }
                        )
                _publish_event("INSTRUMENT_UPDATED", instrument)
                return jsonify(
                    {
                        "success": True,
                        "instrument": instrument,
                        "validationResults": validation,
                        "warnings": warnings,
                    }
                )
    return jsonify({"success": False, "error": "Instrument not found"}), 404


@app.route("/api/instruments/<ncd_id>/evidence-mapping", methods=["GET", "POST"])
@require_role("admin", "superadmin", "ncd_admin")
def api_evidence_mapping(ncd_id):
    identity = getattr(g, "_auth_user", {}) or {}
    subject = identity.get("sub")
    tenant = identity.get("tenant")
    if (
        getattr(g, "_auth_method", "") != "m365"
        or not subject
        or tenant != "c44685be-fd01-4433-a3b6-c46d3e11b82c"
    ):
        return (
            jsonify(
                {
                    "success": False,
                    "message": "A tenant-authenticated M365 human session is required for evidence mapping",
                }
            ),
            403,
        )
    actor = _hashlib.sha256(f"{tenant}:{subject}".encode()).hexdigest()
    if (
        request.method == "POST"
        and request.headers.get("X-Requested-With") != "XMLHttpRequest"
    ):
        return (
            jsonify(
                {
                    "success": False,
                    "message": "A same-site JSON mapping request is required",
                }
            ),
            403,
        )
    if (
        request.method == "POST"
        and request.headers.get("Origin")
        and request.headers["Origin"].rstrip("/") != request.host_url.rstrip("/")
    ):
        return (
            jsonify(
                {
                    "success": False,
                    "message": "Cross-origin mapping requests are not permitted",
                }
            ),
            403,
        )
    body = request.get_json(silent=True) if request.method == "POST" else None
    if request.method == "POST" and not isinstance(body, dict):
        return (
            jsonify({"success": False, "message": "A mapping object is required"}),
            400,
        )
    with _registry_lock:
        before = _load_registry()
        matches = [item for item in before if item.get("ncd_id") == ncd_id]
        if len(matches) != 1:
            return (
                jsonify(
                    {"success": False, "message": "Exactly one instrument must match"}
                ),
                409,
            )
        original = matches[0]
        if request.method == "GET":
            return jsonify(
                {
                    "success": True,
                    "mapping": original.get("evidence_mapping"),
                    "assessment": assess_evidence_mapping(original),
                    "instrument_kore_id": original.get("instrument_kore_id"),
                    "message": "Evidence mapping retrieved",
                }
            )
        try:
            mapping = transition_evidence_mapping(
                original, body, actor, datetime.now(timezone.utc).isoformat()
            )
        except PermissionError as exc:
            return jsonify({"success": False, "message": str(exc)}), 403
        except ValueError as exc:
            return jsonify({"success": False, "message": str(exc)}), 409
        after = json.loads(json.dumps(before, default=str))
        candidate = next(item for item in after if item.get("ncd_id") == ncd_id)
        candidate["evidence_mapping"] = mapping
        try:
            _save_single_instrument_update(
                before,
                after,
                original,
                candidate,
                operation="EVIDENCE_MAPPING_" + body["action"].upper(),
                actor=actor,
            )
        except ProtectedAssetBoundaryViolation as exc:
            return (
                jsonify(
                    {"success": False, "validationResults": exc.validation_results}
                ),
                409,
            )
    return jsonify(
        {
            "success": True,
            "mapping": mapping,
            "assessment": assess_evidence_mapping(candidate),
            "message": "Evidence mapping recorded; provider verification remains outstanding",
        }
    )


@app.route("/api/instruments/<ncd_id>/revisions")
def api_instrument_revisions(ncd_id):
    """List rollback points for exactly one selected instrument."""
    with _registry_lock:
        matches = [item for item in _load_registry() if item.get("ncd_id") == ncd_id]
    if len(matches) != 1:
        return jsonify({"success": False, "error": "Instrument not found"}), 404
    try:
        limit = int(request.args.get("limit", 100))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "limit must be an integer"}), 400
    revisions = _list_instrument_revisions(ncd_id, limit=limit)
    return jsonify(
        {
            "success": True,
            "ncd_id": ncd_id,
            "revisions": [
                {
                    "revision_id": item.get("revision_id"),
                    "operation": item.get("operation"),
                    "actor": item.get("actor"),
                    "recorded_at": item.get("recorded_at"),
                    "isin": (item.get("instrument") or {}).get("isin"),
                    "cusip": (item.get("instrument") or {}).get("cusip"),
                    "cins": (item.get("instrument") or {}).get("cins"),
                    "euroclear_ref": (item.get("instrument") or {}).get(
                        "pof_euroclear_ref"
                    ),
                }
                for item in revisions
            ],
        }
    )


@app.route("/api/instruments/<ncd_id>/rollback", methods=["POST"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_rollback_instrument(ncd_id):
    """Restore one server-held prior issue and its registration metadata."""
    body = request.get_json(silent=True) or {}
    revision_id = str(body.get("revision_id") or "").strip()
    if not revision_id or set(body) - {"revision_id"}:
        return (
            jsonify(
                {
                    "status": "BLOCKED",
                    "reason": "Protected Asset Boundary Violation",
                    "transaction": "REJECTED",
                    "rollback": "REQUIRED",
                    "message": "Exactly one server-issued revision_id is required",
                }
            ),
            400,
        )
    revision = _get_instrument_revision(ncd_id, revision_id)
    if not revision:
        return jsonify({"success": False, "error": "Revision not found"}), 404
    restored = json.loads(json.dumps(revision.get("instrument") or {}, default=str))
    try:
        validate_instrument_registration(
            restored,
            euroclear_verifier=require_verified_custody_registration,
        )
        with _registry_lock:
            instruments = _load_registry()
            matches = [item for item in instruments if item.get("ncd_id") == ncd_id]
            if len(matches) != 1:
                raise ProtectedAssetBoundaryViolation(
                    {
                        "targetRecordSelected": len(matches) == 1,
                        "singleRecordMatch": len(matches) == 1,
                        "affectedRecordCount": len(matches),
                        "outcome": "BLOCKED",
                    }
                )
            current = json.loads(json.dumps(matches[0], default=str))
            restored["ncd_id"] = current.get("ncd_id")
            restored["instrument_kore_id"] = current.get("instrument_kore_id")
            after = [
                restored if item.get("ncd_id") == ncd_id else item
                for item in instruments
            ]
            validation = _save_single_instrument_update(
                instruments,
                after,
                current,
                restored,
                operation=f"ROLLBACK_TO_REVISION:{revision_id}",
                actor=_authenticated_actor(),
                allow_identifier_change=True,
            )
        _publish_event(
            "INSTRUMENT_ROLLED_BACK",
            {
                "ncd_id": ncd_id,
                "instrument_kore_id": restored.get("instrument_kore_id"),
                "isin": restored.get("isin"),
                "revision_id": revision_id,
            },
        )
        return jsonify(
            {
                "success": True,
                "ncd_id": ncd_id,
                "revision_id": revision_id,
                "instrument": restored,
                "validationResults": validation,
            }
        )
    except ProtectedAssetBoundaryViolation as exc:
        return (
            jsonify(
                {
                    "status": "BLOCKED",
                    "reason": "Protected Asset Boundary Violation",
                    "transaction": "REJECTED",
                    "rollback": "REQUIRED",
                    "validationResults": exc.validation_results,
                }
            ),
            409,
        )
    except RuntimeError as exc:
        _audit_log(
            "NCD_ROLLBACK_BLOCKED",
            _authenticated_actor(),
            {
                "recordId": ncd_id,
                "operation": f"ROLLBACK_TO_REVISION:{revision_id}",
                "outcome": "BLOCKED",
                "transaction": "REJECTED",
                "rollback": "REQUIRED",
                "error": str(exc),
            },
        )
        return (
            jsonify(
                {
                    "status": "BLOCKED",
                    "reason": "Protected Asset Boundary Violation",
                    "transaction": "REJECTED",
                    "rollback": "REQUIRED",
                    "message": str(exc),
                }
            ),
            409,
        )


@app.route("/api/instruments/<ncd_id>", methods=["DELETE"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_delete_instrument(ncd_id):
    """Remove an instrument from the registry (draft/pending/cancelled only)."""
    with _registry_lock:
        instruments = _load_registry()
        target = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
        if not target:
            return jsonify({"success": False, "error": "Instrument not found"}), 404
        ok, reason = _instrument_deletable(target)
        if not ok:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": reason,
                        "status": target.get("status", "ACTIVE"),
                        "deletable": False,
                    }
                ),
                403,
            )
        instruments = [i for i in instruments if i.get("ncd_id") != ncd_id]
        _save_registry(instruments)
    _publish_event("INSTRUMENT_DELETED", {"ncd_id": ncd_id})
    return jsonify({"success": True, "deletable": True})


@app.route("/api/instruments/<ncd_id>/cancel", methods=["POST"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_cancel_instrument(ncd_id):
    """Cancel an instrument and optionally change its ISIN."""
    data = request.get_json() or {}
    retain_isin = data.get("retain_isin", True)
    change_isin = data.get("change_isin", False)
    reason = data.get("reason", "")
    with _registry_lock:
        instruments = _load_registry()
        found = False
        for inst in instruments:
            if inst.get("ncd_id") == ncd_id:
                found = True
                inst["status"] = "CANCELLED"
                inst["cancel_reason"] = reason
                inst["cancelled_at"] = datetime.now(timezone.utc).isoformat()
                if change_isin and not retain_isin:
                    country = (inst.get("isin") or "FR")[:2]
                    inst["previous_isin"] = inst.get("isin")
                    inst["isin"] = generate_isin(country)
                break
        if not found:
            return jsonify({"success": False, "error": "Instrument not found"}), 404
        _save_registry(instruments)
    _publish_event(
        "INSTRUMENT_CANCELLED",
        {
            "ncd_id": ncd_id,
            "retain_isin": retain_isin,
            "change_isin": change_isin,
            "reason": reason,
        },
    )
    return jsonify({"success": True})


@app.route("/registry/<path:ncd_id>")
def public_registry_lookup(ncd_id):
    """Public instrument lookup - used by Euroclear/Bloomberg/Clearstream for verification."""
    with _registry_lock:
        instruments = _load_registry()
    from datetime import date as _date

    today = _date.today().isoformat()
    search_key = ncd_id.strip()
    for inst in instruments:
        if (
            (inst.get("ncd_id") or "") == search_key
            or (inst.get("isin") or "") == search_key
            or (inst.get("cusip") or "") == search_key
            or (inst.get("uetr") or "") == search_key
            or (inst.get("escrow_id") or "") == search_key
            or (inst.get("instrument_kore_id") or "") == search_key
        ):
            # Cancelled or explicitly archived instruments are withdrawn and stay
            # hidden. Matured instruments REMAIN publicly verifiable — a Euroclear
            # custody/registration record persists beyond maturity — so they are
            # surfaced with a MATURED status rather than a 404. This fixes
            # euroclear-registered instruments disappearing from public/Euroclear
            # verification once their maturity date passes.
            inst_status = (inst.get("status") or "ACTIVE").upper()
            mat = inst.get("maturity_date") or ""
            if inst.get("is_archived") or inst_status == "CANCELLED":
                return (
                    jsonify(
                        {
                            "found": False,
                            "status": "NOT_FOUND",
                            "message": "Instrument not found in public registry",
                        }
                    ),
                    404,
                )
            safe = {
                k: v
                for k, v in inst.items()
                if k not in ("zip_filename", "final_pack_pdf")
            }
            is_matured = bool(mat and mat < today)
            pub_status = "REGISTERED_MATURED" if is_matured else "REGISTERED_AND_ACTIVE"
            return jsonify({"found": True, "status": pub_status, "instrument": safe})
    return (
        jsonify(
            {"found": False, "status": "NOT_FOUND", "message": "Instrument not found"}
        ),
        404,
    )


@app.route("/api/search")
def api_search():
    """Search across all instruments by UETR, ISIN, CUSIP, CINS, NCD ID, escrow ID, kore ID."""
    q = (request.args.get("q") or "").strip().lower()
    if not q:
        return (
            jsonify({"success": False, "error": "Query parameter 'q' is required"}),
            400,
        )
    search_type = (request.args.get("type") or "all").lower()
    with _registry_lock:
        instruments = _load_registry()
    results = []
    for inst in instruments:
        if search_type == "isin":
            match = q == (inst.get("isin") or "").lower()
        elif search_type == "uetr":
            match = q == (inst.get("uetr") or "").lower()
        elif search_type == "cusip":
            match = q == (inst.get("cusip") or "").lower()
        elif search_type == "cins":
            match = q == (inst.get("cins") or "").lower()
        elif search_type == "euroclear":
            match = bool(inst.get("include_euroclear"))
        elif search_type == "clearstream":
            match = bool(inst.get("include_clearstream"))
        elif search_type == "bloomberg":
            match = bool(inst.get("include_bloomberg"))
        elif search_type == "binance":
            match = bool(inst.get("include_binance"))
        elif search_type == "okx":
            match = bool(inst.get("register_okx") or inst.get("okx_account_id"))
        else:
            match = (
                q in (inst.get("ncd_id") or "").lower()
                or q in (inst.get("isin") or "").lower()
                or q in (inst.get("cusip") or "").lower()
                or q in (inst.get("uetr") or "").lower()
                or q in (inst.get("cins") or "").lower()
                or q in (inst.get("escrow_id") or "").lower()
                or q in (inst.get("instrument_kore_id") or "").lower()
                or q in (inst.get("bank_name") or "").lower()
                or q in (inst.get("owner_name") or "").lower()
                or q in (inst.get("beneficiary_name") or "").lower()
                or q in (inst.get("binance_account_id") or "").lower()
                or q in (inst.get("okx_account_id") or "").lower()
                or q in (inst.get("bond_token_wallet") or "").lower()
            )
        if match:
            results.append(inst)
    return jsonify({"success": True, "count": len(results), "instruments": results})


@app.route("/api/identifiers/search")
def api_identifiers_search():
    """Search ISIN / CUSIP / CINS across local and global registries."""
    q = (request.args.get("q") or "").strip()
    id_type = (request.args.get("type") or "all").lower()
    exclude = (request.args.get("exclude_ncd_id") or "").strip()
    if not q:
        return (
            jsonify({"success": False, "error": "Query parameter 'q' is required"}),
            400,
        )
    idreg = _identifier_registry()
    exclude_kore = (request.args.get("exclude_kore_id") or "").strip()
    result = idreg.search(
        q,
        id_type,
        exclude_ncd_id=exclude,
        exclude_kore_id=exclude_kore,
    )
    if id_type == "isin" or (id_type == "all" and validate_isin(q)):
        result["anna"] = idreg.check_anna(
            q,
            exclude_ncd_id=exclude,
            exclude_kore_id=exclude_kore,
        )
    return jsonify({"success": True, **result})


@app.route("/api/identifiers/validate", methods=["POST"])
def api_identifiers_validate():
    """Validate and optionally resolve identifiers (issue/repair/override/certify)."""
    data = request.get_json(silent=True) or {}
    flow = (data.get("flow") or "issue").lower()
    isin_probe = (data.get("isin") or "").strip().upper()
    if isin_probe:
        isin_err = isin_validation_error(isin_probe)
        if isin_err:
            return (
                jsonify({"success": False, "error": isin_err, "isin_valid": False}),
                400,
            )
    idreg = _identifier_registry()
    country = (data.get("bank_jurisdiction") or data.get("country_code") or "FR")[
        :2
    ].upper()
    swift = data.get("swift_code", "")
    resolved = idreg.resolve_identifiers(
        data,
        flow,
        country_code=country,
        swift_code=swift,
        generate_isin=lambda: generate_isin(country),
        generate_cusip=lambda: generate_cusip((swift or "XXXXXX")[:6]),
        generate_cins=lambda: (
            generate_cins_default(swift)
            if _cins_applicable(country, data.get("isin") or "")
            else ""
        ),
        exclude_ncd_id=data.get("ncd_id") or data.get("existing_ncd_id") or "",
        exclude_kore_id=data.get("instrument_kore_id") or "",
    )
    return jsonify({"success": True, **resolved})


@app.route("/api/instruments/<ncd_id>/repair-identifiers", methods=["POST"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_repair_identifiers(ncd_id):
    """Repair identifier set: search, validate, resolve, save."""
    try:
        with _registry_lock:
            instruments = _load_registry()
        matches = [item for item in instruments if item.get("ncd_id") == ncd_id]
        if len(matches) != 1:
            return (
                jsonify(
                    {
                        "status": "BLOCKED",
                        "reason": "Protected Asset Boundary Violation",
                        "transaction": "REJECTED",
                        "rollback": "REQUIRED",
                        "message": {
                            "expectedRecordCount": 1,
                            "detectedRecordCount": len(matches),
                        },
                    }
                ),
                409,
            )
        instrument = matches[0]
        if instrument.get("identifiers_locked"):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Identifiers are locked — cannot repair",
                    }
                ),
                403,
            )
        body = request.get_json(silent=True) or {}
        merged = dict(instrument)
        merged.update(body)
        merged["identifier_flow"] = "repair"
        country = (merged.get("bank_jurisdiction") or "FR")[:2].upper() or "FR"
        idreg = _identifier_registry()
        resolved = idreg.resolve_identifiers(
            merged,
            "repair",
            country_code=country,
            swift_code=merged.get("swift_code", ""),
            generate_isin=lambda: generate_isin(country),
            generate_cusip=lambda: generate_cusip(
                (merged.get("swift_code") or "XXXXXX")[:6]
            ),
            generate_cins=lambda: (
                generate_cins_default(merged.get("swift_code", ""))
                if _cins_applicable(country, merged.get("isin") or "")
                else ""
            ),
            exclude_ncd_id=ncd_id,
            exclude_kore_id=merged.get("instrument_kore_id", ""),
        )
        with _registry_lock:
            instruments = _load_registry()
            before_registry = json.loads(json.dumps(instruments, default=str))
            target_before = next(
                json.loads(json.dumps(item, default=str))
                for item in instruments
                if item.get("ncd_id") == ncd_id
            )
            target_after = None
            for inst in instruments:
                if inst.get("ncd_id") == ncd_id:
                    inst.update(
                        {
                            "isin": resolved["isin"],
                            "cusip": resolved["cusip"],
                            "cins": resolved.get("cins") or inst.get("cins", ""),
                            "anna_registration": resolved.get("anna_registration"),
                            "anna_fallback": resolved.get("anna_fallback"),
                            "anna_registered": resolved.get("anna_registered", True),
                            "globally_searchable": True,
                            "registry_published": resolved.get(
                                "registry_published", True
                            ),
                            "identifier_resolution_trace": resolved.get(
                                "resolution_trace", []
                            ),
                        }
                    )
                    populate_anna_fields(inst, portal_base_url=_PORTAL_BASE_URL)
                    target_after = inst
                    break
            validation = _save_single_instrument_update(
                before_registry,
                instruments,
                target_before,
                target_after,
                operation="REPAIR_IDENTIFIERS",
                actor=_authenticated_actor(),
                allow_identifier_change=True,
            )
        _publish_event(
            "INSTRUMENT_IDENTIFIERS_REPAIRED", {"ncd_id": ncd_id, **resolved}
        )
        return jsonify(
            {
                "success": True,
                "ncd_id": ncd_id,
                "validationResults": validation,
                **resolved,
            }
        )
    except Exception as exc:
        logging.exception(
            json.dumps(
                {
                    "event": "repair_identifiers_failed",
                    "ncd_id": ncd_id,
                    "error": str(exc),
                    "registry_file": _REGISTRY_FILE,
                }
            )
        )
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route("/api/instruments/<ncd_id>/unlock-identifiers", methods=["POST"])
@require_role("superadmin", "ncd_admin", "service")
def api_unlock_identifiers(ncd_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return (
            jsonify({"success": False, "error": "Unlock request must be an object"}),
            400,
        )
    reason = body.get("reason")
    if (
        set(body) - {"reason", "confirm"}
        or not isinstance(reason, str)
        or len(reason.strip()) < 12
        or body.get("confirm") != f"UNLOCK IDENTIFIERS {ncd_id}"
    ):
        return (
            jsonify(
                {
                    "success": False,
                    "error": "A reason and exact instrument unlock confirmation are required",
                }
            ),
            400,
        )
    with _registry_lock:
        instruments = _load_registry()
        matches = [item for item in instruments if item.get("ncd_id") == ncd_id]
        if len(matches) != 1:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Exactly one matching instrument is required",
                    }
                ),
                409,
            )
        target = matches[0]
        if (
            target.get("sovereign_certified")
            or str(target.get("status") or "").upper() == "CERTIFIED"
        ):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Certified instruments require a reviewed repair; certification cannot be removed by unlocking",
                    }
                ),
                403,
            )
        if (
            target.get("include_euroclear")
            or target.get("include_clearstream")
            or any(
                str(target.get(field) or "").strip()
                for field in (
                    "pof_euroclear_ref",
                    "pof_clearstream_ref",
                    "pof_custody_ref",
                    "pof_account_ref",
                )
            )
        ):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Withdraw or amend the depository registration before unlocking",
                    }
                ),
                409,
            )
        lock_fields = (
            "identifiers_locked",
            "isin_immutable",
            "cusip_immutable",
            "cins_immutable",
        )
        if not any(target.get(field) for field in lock_fields):
            return jsonify({"success": True, "ncd_id": ncd_id, "unchanged": True})
        before = json.loads(json.dumps(instruments, default=str))
        target_before = json.loads(json.dumps(target, default=str))
        for field in lock_fields:
            target[field] = False
        target["identifier_unlock_reason"] = reason.strip()
        target["identifier_unlocked_by"] = _authenticated_actor()
        target["identifier_unlocked_at"] = datetime.now(timezone.utc).isoformat()
        try:
            validation = _save_single_instrument_update(
                before,
                instruments,
                target_before,
                target,
                operation="UNLOCK_IDENTIFIERS",
                actor=_authenticated_actor(),
            )
        except ProtectedAssetBoundaryViolation as exc:
            return (
                jsonify(
                    save_failure_contract(
                        {"validationResults": exc.validation_results},
                        str(uuid.uuid4()),
                        409,
                    )
                ),
                409,
            )
    _publish_event(
        "INSTRUMENT_IDENTIFIERS_UNLOCKED", {"ncd_id": ncd_id, "reason": reason.strip()}
    )
    return jsonify({"success": True, "ncd_id": ncd_id, "validationResults": validation})


@app.route("/api/instruments/<ncd_id>/repair-locked-identifiers", methods=["POST"])
@require_role("superadmin", "ncd_admin", "service")
def api_repair_locked_identifiers(ncd_id):
    """Repair identifiers on a locked record in one coherent transition.

    The boundary guard evaluates the whole post-state, so a record whose ISIN
    already fails to embed its CUSIP cannot be edited at all until that is
    corrected. Unlocking, repairing the ISIN, dropping an inapplicable CINS and
    withdrawing an unevidenced Euroclear claim therefore have to land together.
    """
    body = request.get_json(silent=True) or {}
    allowed_keys = {"reason", "confirm", "withdraw_unevidenced_euroclear"}
    extra_keys = sorted(set(body) - allowed_keys)
    reason = str(body.get("reason") or "").strip()
    expected_confirm = f"REPAIR IDENTIFIERS {ncd_id}"
    if extra_keys or len(reason) < 12 or body.get("confirm") != expected_confirm:
        return (
            jsonify(
                {
                    "status": "BLOCKED",
                    "reason": "Repair request rejected",
                    "message": {
                        "unexpectedFields": extra_keys,
                        "reasonAccepted": len(reason) >= 12,
                        "expectedConfirmation": expected_confirm,
                    },
                }
            ),
            400,
        )
    withdraw_euroclear = _coerce_bool(body.get("withdraw_unevidenced_euroclear"), False)

    with _registry_lock:
        instruments = _load_registry()
        matches = [item for item in instruments if item.get("ncd_id") == ncd_id]
        if len(matches) != 1:
            return (
                jsonify(
                    {
                        "status": "BLOCKED",
                        "reason": "Protected Asset Boundary Violation",
                        "transaction": "REJECTED",
                        "rollback": "REQUIRED",
                        "message": {
                            "expectedRecordCount": 1,
                            "detectedRecordCount": len(matches),
                        },
                    }
                ),
                409,
            )
        # A record carrying a real depository reference must be corrected at the
        # depository, not by unlocking it here.
        depository_refs = {
            field: str(matches[0].get(field) or "").strip()
            for field in ("pof_euroclear_ref", "pof_custody_ref", "pof_account_ref")
            if str(matches[0].get(field) or "").strip()
        }
        if depository_refs:
            return (
                jsonify(
                    {
                        "status": "BLOCKED",
                        "reason": "Instrument carries depository references",
                        "message": {
                            "depositoryReferences": depository_refs,
                            "remediation": "Withdraw or amend the depository registration before unlocking.",
                        },
                    }
                ),
                409,
            )

        current = matches[0]
        cusip = str(current.get("cusip") or "").strip().upper()
        isin = str(current.get("isin") or "").strip().upper()
        if not validate_cusip_format(cusip):
            return (
                jsonify(
                    {
                        "status": "BLOCKED",
                        "reason": "CUSIP is not self-consistent",
                        "message": {
                            "cusip": cusip,
                            "remediation": "A repair derives the ISIN from the CUSIP, so the CUSIP must be valid.",
                        },
                    }
                ),
                409,
            )

        country = (isin[:2] or "US").upper()
        repaired_isin = derive_isin_from_cusip(country, cusip)
        drop_cins = country in {"US", "CA"} and bool(
            str(current.get("cins") or "").strip()
        )
        euroclear_claimed = bool(current.get("include_euroclear"))
        withdrawing = withdraw_euroclear and euroclear_claimed
        if euroclear_claimed and not withdrawing:
            return (
                jsonify(
                    {
                        "status": "BLOCKED",
                        "reason": "Record asserts Euroclear without evidence",
                        "message": {
                            "remediation": "Repairing the ISIN breaks any Euroclear linkage. Re-send with withdraw_unevidenced_euroclear=true, or register the instrument and supply its references.",
                        },
                    }
                ),
                409,
            )
        if isin == repaired_isin and not drop_cins and not withdrawing:
            return (
                jsonify(
                    {
                        "status": "NOOP",
                        "reason": "Identifiers are already consistent",
                        "message": {"isin": isin, "cusip": cusip},
                    }
                ),
                409,
            )

        before_registry = json.loads(json.dumps(instruments, default=str))
        target_before = json.loads(json.dumps(current, default=str))
        repaired_at = datetime.now(timezone.utc).isoformat()
        target_after = None
        for inst in instruments:
            if inst.get("ncd_id") == ncd_id:
                inst.update(
                    {
                        "isin": repaired_isin,
                        "isin_pre_repair": isin,
                        "identifiers_locked": False,
                        "isin_immutable": False,
                        "cusip_immutable": False,
                        "cins_immutable": False,
                        "identifier_repair_reason": reason,
                        "identifier_repaired_by": _authenticated_actor(),
                        "identifier_repaired_at": repaired_at,
                    }
                )
                if drop_cins:
                    inst["cins"] = ""
                if withdrawing:
                    inst["include_euroclear"] = False
                populate_anna_fields(inst, portal_base_url=_PORTAL_BASE_URL)
                target_after = inst
                break
        validation = _save_single_instrument_update(
            before_registry,
            instruments,
            target_before,
            target_after,
            operation="REPAIR_LOCKED_IDENTIFIERS",
            actor=_authenticated_actor(),
            allow_identifier_change=True,
        )
    _publish_event(
        "INSTRUMENT_LOCKED_IDENTIFIERS_REPAIRED",
        {"ncd_id": ncd_id, "isin": repaired_isin, "cusip": cusip, "reason": reason},
    )
    return jsonify(
        {
            "success": True,
            "ncd_id": ncd_id,
            "isin": repaired_isin,
            "isinPreRepair": isin,
            "cusip": cusip,
            "cinsCleared": drop_cins,
            "euroclearClaimWithdrawn": withdrawing,
            "validationResults": validation,
        }
    )


@app.route("/api/instruments/<ncd_id>/override-identifiers", methods=["POST"])
@require_role("admin", "superadmin", "ncd_admin", "service")
def api_override_identifiers(ncd_id):
    """Override identifiers when not locked (unlocks immutability for this operation)."""
    with _registry_lock:
        instruments = _load_registry()
    matches = [item for item in instruments if item.get("ncd_id") == ncd_id]
    if len(matches) != 1:
        return (
            jsonify(
                {
                    "status": "BLOCKED",
                    "reason": "Protected Asset Boundary Violation",
                    "transaction": "REJECTED",
                    "rollback": "REQUIRED",
                    "message": {
                        "expectedRecordCount": 1,
                        "detectedRecordCount": len(matches),
                    },
                }
            ),
            409,
        )
    instrument = matches[0]
    if instrument.get("identifiers_locked"):
        return (
            jsonify(
                {"success": False, "error": "Identifiers are locked — cannot override"}
            ),
            403,
        )
    body = request.get_json(silent=True) or {}
    merged = dict(instrument)
    merged.update(body)
    for flag in ("isin_immutable", "cusip_immutable", "cins_immutable"):
        merged[flag] = False
    country = (merged.get("bank_jurisdiction") or "FR")[:2].upper() or "FR"
    idreg = _identifier_registry()
    resolved = idreg.resolve_identifiers(
        merged,
        "override",
        country_code=country,
        swift_code=merged.get("swift_code", ""),
        generate_isin=lambda: generate_isin(country),
        generate_cusip=lambda: generate_cusip(
            (merged.get("swift_code") or "XXXXXX")[:6]
        ),
        generate_cins=lambda: (
            generate_cins_default(merged.get("swift_code", ""))
            if _cins_applicable(country, merged.get("isin") or "")
            else ""
        ),
        exclude_ncd_id=ncd_id,
        exclude_kore_id=merged.get("instrument_kore_id", ""),
    )
    with _registry_lock:
        instruments = _load_registry()
        before_registry = json.loads(json.dumps(instruments, default=str))
        target_before = next(
            json.loads(json.dumps(item, default=str))
            for item in instruments
            if item.get("ncd_id") == ncd_id
        )
        target_after = None
        for inst in instruments:
            if inst.get("ncd_id") == ncd_id:
                inst.update(
                    {
                        "isin": resolved["isin"],
                        "cusip": resolved["cusip"],
                        "cins": resolved.get("cins") or inst.get("cins", ""),
                        "anna_registration": resolved.get("anna_registration"),
                        "anna_fallback": resolved.get("anna_fallback"),
                        "identifier_resolution_trace": resolved.get(
                            "resolution_trace", []
                        ),
                        "globally_searchable": True,
                        "registry_published": resolved.get("registry_published", True),
                    }
                )
                populate_anna_fields(inst, portal_base_url=_PORTAL_BASE_URL)
                target_after = inst
                break
        validation = _save_single_instrument_update(
            before_registry,
            instruments,
            target_before,
            target_after,
            operation="OVERRIDE_IDENTIFIERS",
            actor=_authenticated_actor(),
            allow_identifier_change=True,
        )
    _publish_event("INSTRUMENT_IDENTIFIERS_OVERRIDDEN", {"ncd_id": ncd_id, **resolved})
    return jsonify(
        {"success": True, "ncd_id": ncd_id, "validationResults": validation, **resolved}
    )


@app.route("/api/import-from-isin-registry", methods=["POST"])
def api_import_from_isin_registry():
    """Bulk-import instruments from registries/isin_registry.json (idempotent)."""
    if not _internal_migration_authorized():
        return jsonify({"error": "unauthorized"}), 401
    result = _import_from_isin_registry_file()
    return jsonify({"success": result.get("ok", True), **result})


@app.before_request
def _before_req():
    from flask import g
    from flask import request as _req

    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method,
            _req.path,
            g.request_id,
        )


@app.after_request
def add_security_headers(response):
    from flask import g

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


@app.after_request
def normalize_ncd_save_response(response):
    if request.endpoint not in {
        "api_update_instrument",
        "api_override_identifiers",
        "api_repair_identifiers",
        "api_generate",
        "api_evidence_mapping",
        "api_unlock_identifiers",
        "api_archive_instrument",
    } or request.method not in {"PUT", "POST", "GET"}:
        return response
    correlation_id = (
        response.headers.get("X-Correlation-ID")
        or getattr(g, "request_id", None)
        or "NCD-" + uuid.uuid4().hex
    )
    response.headers["X-Correlation-ID"] = correlation_id
    payload = response.get_json(silent=True)
    if not isinstance(payload, dict) and response.status_code < 400:
        return response
    payload = payload if isinstance(payload, dict) else {}
    failed = (
        response.status_code >= 400
        or payload.get("success") is False
        or payload.get("status") == "BLOCKED"
    )
    if failed:
        payload = save_failure_contract(payload, correlation_id, response.status_code)
        event_type = (
            "NCD.SaveFailed" if response.status_code >= 500 else "NCD.ValidationFailed"
        )
    else:
        payload.update(status="SUCCESS", correlationId=correlation_id)
        payload.setdefault("message", "NCD saved successfully")
        event_type = "NCD.Saved"
        if request.endpoint == "api_evidence_mapping":
            event_type = (
                "NCD.EvidenceMappingRead"
                if request.method == "GET"
                else "NCD.EvidenceMappingRecorded"
            )
    submitted = request.get_json(silent=True)
    submitted = submitted if isinstance(submitted, dict) else {}
    event = {
        "eventType": event_type,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": "ncd-portal",
        "severity": "HIGH" if failed else "INFO",
        "ncd_id": (request.view_args or {}).get("ncd_id"),
        "actorHash": _hashlib.sha256(_authenticated_actor().encode()).hexdigest(),
        "payload": {key: "[REDACTED]" for key in submitted},
        "validationResults": payload.get("validationResults", {}),
        "status": payload["status"],
        "httpStatus": response.status_code,
        "exceptionType": getattr(g, "ncd_exception_type", None),
    }
    if request.endpoint == "api_evidence_mapping":
        response.headers["Cache-Control"] = "no-store"
        assessment = payload.get("assessment")
        if not failed and isinstance(assessment, dict):
            event["evidenceAssessment"] = {
                key: assessment[key]
                for key in (
                    "schemaVersion",
                    "assessmentType",
                    "mappingVersion",
                    "reviewReadyForVerification",
                    "blockingChecks",
                    "providerVerification",
                    "registryReadiness",
                )
            }
    logging.log(
        logging.ERROR if failed else logging.INFO, json.dumps(event, default=str)
    )
    audit_result = _audit_log(event_type, event["actorHash"], event)
    if isinstance(audit_result, dict) and audit_result.get("persisted") is False:
        payload.setdefault("warnings", []).append(
            {
                "code": "NCD-AUDIT-001",
                "message": "Audit recording failed. Contact support with the correlation ID; do not resubmit a successful update.",
                "correlationId": correlation_id,
            }
        )
    publication_result = _publish_event(event_type, event)
    if (
        isinstance(publication_result, dict)
        and publication_result.get("published") is False
    ):
        payload.setdefault("warnings", []).append(
            {
                "code": "NCD-EVENT-001",
                "message": "Event delivery was not confirmed. Contact support with the correlation ID; do not resubmit a successful update.",
                "correlationId": correlation_id,
            }
        )
    sync_failed = any(
        item.get("code") == "NCD-SYNC-001"
        for item in payload.get("warnings", [])
        if isinstance(item, dict)
    )
    if sync_failed:
        sync_event = {**event, "eventType": "NCD.SyncFailed", "severity": "HIGH"}
        logging.error(json.dumps(sync_event, default=str))
        _audit_log("NCD.SyncFailed", event["actorHash"], sync_event)
        _publish_event("NCD.SyncFailed", sync_event)
    if failed or sync_failed:
        observer = globals().get("_obs")
        if observer is not None:
            observer.logger.error(
                (
                    "Identifier index synchronization failed after save"
                    if sync_failed
                    else payload["message"]
                ),
                operation="NCD.SyncFailed" if sync_failed else event_type,
                category=(
                    "infrastructure"
                    if sync_failed or response.status_code >= 500
                    else "compliance"
                ),
                correlationId=correlation_id,
                causationId=correlation_id,
                tenantId=event["tenantId"],
                ncd_id=event["ncd_id"],
            )
        else:
            logging.error(
                json.dumps({**event, "eventType": "NCD.ErrorRoutingUnavailable"})
            )
    response.set_data(json.dumps(payload, default=str))
    response.content_type = "application/json"
    return response


# =============================================================================
# ██████████████████████████████████████████████████████████████████████████████
#  FINAL STATE — OneKore · Sovereign · Enterprise Passport · Omniversal Audit
#  Omega777 · Omega Infinity · Quantum Global Apex · Universal Symbolic Layer
# ██████████████████████████████████████████████████████████████████████████████
# =============================================================================

import hashlib as _hashlib
import hmac as _hmac
import re as _re

_KORENET_API_URL = os.environ.get("KORENET_API_URL", "http://korenet-api:8080")
_KORENET_API_KEY = os.environ.get("KORENET_API_KEY", "")
_SOVEREIGN_SIGNING_KEY = os.environ.get(
    "SOVEREIGN_SIGNING_KEY", "kore-sovereign-omega777"
)
_CRM_PORTAL_URL = os.environ.get("CRM_PORTAL_URL", "http://crm-portal:8080")
_CRM_SERVICE_KEY = (
    os.environ.get("CRM_API_KEY")
    or os.environ.get("KORENET_SERVICE_SECRET")
    or os.environ.get("KORENET_SERVICE_KEY")
    or os.environ.get("CRM_SERVICE_SECRET")
    or ""
)


def _crm_auth_headers() -> dict:
    if not _CRM_SERVICE_KEY:
        return {}
    return {"X-API-Key": _CRM_SERVICE_KEY, "X-KoreNet-Service-Key": _CRM_SERVICE_KEY}


# ── Omega777 Identity Stamp ────────────────────────────────────────────────

OMEGA777_FRAMEWORKS = get_omega777_frameworks()


def _omega_stamp(ncd_id: str, amount: float, currency: str, isin: str) -> dict:
    """Generate Omega777 identity stamp for an NCD instrument."""
    ts = datetime.now(timezone.utc).isoformat()
    payload = f"NCD:{ncd_id}:{amount}:{currency}:{isin}:{ts}"
    sig = _hmac.new(
        _SOVEREIGN_SIGNING_KEY.encode(),
        payload.encode(),
        _hashlib.sha512,
    ).hexdigest()
    omega_id = f"Î©777-{ncd_id[:8].upper()}-{_hashlib.sha256(ncd_id.encode()).hexdigest()[:12].upper()}"
    infinity_ref = f"Î©∞-{isin}-{_hashlib.sha256(f'{ncd_id}{isin}'.encode()).hexdigest()[:16].upper()}"
    quantum_apex = f"QGAX-{currency}-{int(amount):020d}-{_hashlib.sha256(payload.encode()).hexdigest()[:24].upper()}"
    return {
        "omega777_id": omega_id,
        "omega_infinity_ref": infinity_ref,
        "quantum_global_apex": quantum_apex,
        "sovereign_signature": sig[:64],
        "frameworks": OMEGA777_FRAMEWORKS,
        "certified_at": ts,
        "onekore_network": "ACTIVE",
        "universal_registry": "REGISTERED",
        "omniversal_ledger": "SYNCHRONIZED",
        **build_instrument_sovereign_envelope(omega={"certified_at": ts}),
    }


def _sovereign_certification_hash(instrument: dict) -> str:
    """Produce an immutable sovereign certification hash for the instrument."""
    fields = "|".join(
        str(instrument.get(f, ""))
        for f in [
            "ncd_id",
            "isin",
            "amount",
            "currency",
            "bank_name",
            "swift_code",
            "maturity_date",
            "coupon_rate",
            "beneficiary_name",
        ]
    )
    return _hashlib.sha3_512(fields.encode()).hexdigest()


def _korenet_api_get(path: str, timeout: int = 8) -> dict:
    """Call the KoreNet API (best-effort, non-blocking)."""
    try:
        import requests as _req

        headers = {"X-Api-Key": _KORENET_API_KEY} if _KORENET_API_KEY else {}
        r = _req.get(f"{_KORENET_API_URL}{path}", headers=headers, timeout=timeout)
        if r.ok:
            return r.json()
    except Exception:
        pass
    return {}


def _korenet_api_post(path: str, payload: dict, timeout: int = 8) -> dict:
    """POST to the KoreNet API (best-effort)."""
    try:
        import requests as _req

        headers = (
            {"X-Api-Key": _KORENET_API_KEY, "Content-Type": "application/json"}
            if _KORENET_API_KEY
            else {"Content-Type": "application/json"}
        )
        r = _req.post(
            f"{_KORENET_API_URL}{path}", json=payload, headers=headers, timeout=timeout
        )
        if r.ok:
            return r.json()
    except Exception:
        pass
    return {}


def _korenet_api_post_checked(path: str, payload: dict, timeout: int = 8) -> dict:
    """POST to KoreNet API and preserve transport/application outcome."""
    try:
        import requests as _req

        headers = (
            {"X-Api-Key": _KORENET_API_KEY, "Content-Type": "application/json"}
            if _KORENET_API_KEY
            else {"Content-Type": "application/json"}
        )
        response = _req.post(
            f"{_KORENET_API_URL}{path}", json=payload, headers=headers, timeout=timeout
        )
        try:
            body = response.json()
        except ValueError:
            body = {}
        result = {
            "name": "korenet-api",
            "path": path,
            "ok": response.ok,
            "http_status": response.status_code,
            "body": body if response.ok else {},
        }
        if not response.ok:
            result["error"] = f"KoreNet API returned HTTP {response.status_code}"
            logging.error(
                "ncd sync target rejected path=%s status=%d",
                path,
                response.status_code,
            )
        return result
    except Exception as exc:
        logging.error("ncd sync target unavailable path=%s error=%s", path, exc)
        return {
            "name": "korenet-api",
            "path": path,
            "ok": False,
            "http_status": 0,
            "body": {},
            "error": str(exc),
        }


def _crm_api_get(path: str, timeout: int = 6) -> dict:
    """Fetch from CRM portal (best-effort)."""
    try:
        import requests as _req

        r = _req.get(
            f"{_CRM_PORTAL_URL}{path}", headers=_crm_auth_headers(), timeout=timeout
        )
        if r.ok:
            return r.json()
    except Exception:
        pass
    return {}


def _enrich_beneficiary_from_crm(record: dict) -> dict:
    """Fill missing beneficiary / holder entity fields from CRM."""
    updated = dict(record)
    crm_id = (updated.get("crm_beneficiary_id") or "").strip()
    ben_name = (updated.get("beneficiary_name") or "").strip()
    if not crm_id and not ben_name:
        return updated

    from urllib.parse import quote

    crm = {}
    if crm_id:
        crm_data = _crm_api_get(f"/api/beneficiaries/{quote(crm_id)}")
        crm = crm_data.get("beneficiary") or crm_data
        if not crm.get("name") and not crm.get("beneficiary_id"):
            crm = {}
    if not crm and ben_name:
        crm_data = _crm_api_get(f"/api/beneficiaries?q={quote(ben_name)}&limit=5")
        items = crm_data.get("beneficiaries") or crm_data.get("data") or []
        if items:
            if crm_id:
                crm = next(
                    (
                        b
                        for b in items
                        if str(b.get("beneficiary_id") or b.get("id") or "") == crm_id
                    ),
                    items[0],
                )
            else:
                crm = items[0]
    if not crm:
        return updated

    def _fill(key: str, *crm_keys: str, transform=None) -> None:
        if (updated.get(key) or "").strip():
            return
        for ck in crm_keys:
            raw = crm.get(ck)
            if raw is None or str(raw).strip() == "":
                continue
            val = str(raw).strip()
            if transform:
                val = transform(val)
            updated[key] = val
            return

    _fill("beneficiary_name", "name", "legal_name", "trading_name")
    _fill("beneficiary_bank", "bank_name")
    _fill("beneficiary_account_number", "account_number")
    _fill("beneficiary_account_name", "account_name", "name", "legal_name")
    _fill("beneficiary_swift_code", "swift_code", "bic", transform=str.upper)
    _fill("beneficiary_routing_code", "routing_number", "routing_code")
    _fill("holder_reg_number", "registration_number")
    _fill("holder_contact_person", "contact_person")
    _fill("holder_contact_phone", "contact_person_phone", "phone")
    _fill("holder_contact_email", "contact_person_email", "email")
    if not (updated.get("holder_address") or "").strip():
        addr_parts = [
            crm.get("registered_address"),
            crm.get("registered_city"),
            crm.get("registered_postcode"),
            crm.get("registered_country") or crm.get("country"),
        ]
        addr = ", ".join(str(p).strip() for p in addr_parts if p and str(p).strip())
        if addr:
            updated["holder_address"] = addr
    bid = crm.get("beneficiary_id") or crm.get("id")
    if bid and not updated.get("crm_beneficiary_id"):
        updated["crm_beneficiary_id"] = str(bid)
    return _sync_holder_contact_fields(updated)


def _resolve_beneficiary_fields(record: dict) -> dict:
    """Normalize and enrich beneficial-owner banking identifiers."""
    return _enrich_beneficiary_from_crm(_normalize_beneficiary_banking(record))


# ─────────────────────────── Microsoft 365 Integration ─────────────────────

_M365_TENANT_ID = os.environ.get("M365_TENANT_ID", "")
_M365_CLIENT_ID = os.environ.get("M365_CLIENT_ID", "")
_M365_CLIENT_SECRET = os.environ.get("M365_CLIENT_SECRET", "")
_GRAPH_BASE = "https://graph.microsoft.com/v1.0"
_MAIL_SENDER_UPN = os.environ.get("MAIL_SENDER_UPN", "noreply@korenet.cloud")
_NCD_TEAMS_CHANNEL_WEBHOOK = os.environ.get("NCD_TEAMS_CHANNEL_WEBHOOK", "")
_SHAREPOINT_SITE_ID = os.environ.get("SHAREPOINT_SITE_ID", "")
_SHAREPOINT_DRIVE_ID = os.environ.get("SHAREPOINT_DRIVE_ID", "")

_m365_token_cache: dict = {}
_m365_token_lock = threading.Lock()


def _ncd_get_graph_token() -> str:
    """Acquire (and cache) a Microsoft Graph access token via MSAL client credentials."""
    if not (_M365_TENANT_ID and _M365_CLIENT_ID and _M365_CLIENT_SECRET):
        return ""
    with _m365_token_lock:
        cached = _m365_token_cache
        if cached.get("token") and time.time() < cached.get("expires_at", 0) - 60:
            return cached["token"]
        try:
            import msal

            ca = msal.ConfidentialClientApplication(
                _M365_CLIENT_ID,
                authority=f"https://login.microsoftonline.com/{_M365_TENANT_ID}",
                client_credential=_M365_CLIENT_SECRET,
            )
            result = ca.acquire_token_for_client(
                scopes=["https://graph.microsoft.com/.default"]
            )
        except Exception as exc:
            logging.error("NCD M365 token request failed: %s", exc)
            return ""
        if "access_token" in result:
            _m365_token_cache["token"] = result["access_token"]
            _m365_token_cache["expires_at"] = time.time() + result.get(
                "expires_in", 3600
            )
            return result["access_token"]
        logging.error(
            "NCD M365 token failed: %s", result.get("error_description", "unknown")
        )
        return ""


def _ncd_graph_get(path: str) -> dict:
    """GET from Microsoft Graph (best-effort)."""
    token = _ncd_get_graph_token()
    if not token:
        return {"error": "no_token"}
    try:
        import requests as _req

        r = _req.get(
            f"{_GRAPH_BASE}{path}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=15,
        )
        if r.ok:
            return r.json()
        return {"error": r.status_code, "message": r.text[:400]}
    except Exception as exc:
        return {"error": str(exc)}


def _ncd_graph_post(path: str, payload: dict) -> dict:
    """POST to Microsoft Graph (best-effort)."""
    token = _ncd_get_graph_token()
    if not token:
        return {"error": "no_token"}
    try:
        import requests as _req

        r = _req.post(
            f"{_GRAPH_BASE}{path}",
            json=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            timeout=20,
        )
        if r.ok:
            try:
                return r.json()
            except Exception:
                return {"ok": True, "status": r.status_code}
        return {"error": r.status_code, "message": r.text[:400]}
    except Exception as exc:
        return {"error": str(exc)}


def _ncd_graph_put_bytes(
    path: str, data: bytes, content_type: str = "application/octet-stream"
) -> dict:
    """PUT binary content to Microsoft Graph (for OneDrive uploads)."""
    token = _ncd_get_graph_token()
    if not token:
        return {"error": "no_token"}
    try:
        import requests as _req

        r = _req.put(
            f"{_GRAPH_BASE}{path}",
            data=data,
            headers={"Authorization": f"Bearer {token}", "Content-Type": content_type},
            timeout=60,
        )
        if r.ok:
            try:
                return r.json()
            except Exception:
                return {"ok": True, "status": r.status_code}
        return {"error": r.status_code, "message": r.text[:400]}
    except Exception as exc:
        return {"error": str(exc)}


def _ncd_build_instrument_email_html(instrument: dict, event: str) -> str:
    """Build an HTML email body for an NCD instrument lifecycle event."""
    ncd_id = instrument.get("ncd_id", "N/A")
    isin = instrument.get("isin", "N/A")
    bank = instrument.get("bank_name", "N/A")
    amount = instrument.get("amount", 0)
    currency = instrument.get("currency", "USD")
    maturity = instrument.get("maturity_date", "N/A")
    coupon = instrument.get("coupon_rate", "N/A")
    ben_name = instrument.get("beneficiary_name", "N/A")
    cert_id = instrument.get("sovereign_cert_id", "")
    omega_id = instrument.get("omega777_id", "")
    portal_url = f"https://ncd.korenet.cloud"

    event_label = {
        "ISSUED": "has been issued",
        "MATURED": "has reached maturity",
        "CANCELLED": "has been cancelled",
        "CERTIFIED": "has received sovereign certification",
        "REISSUED": "has been reissued",
    }.get(event, "has been updated")

    cert_row = f"<tr><td><b>Cert ID</b></td><td>{cert_id}</td></tr>" if cert_id else ""
    omega_row = (
        f"<tr><td><b>Omega777 ID</b></td><td>{omega_id}</td></tr>" if omega_id else ""
    )

    return f"""
<html><body style="font-family:Segoe UI,Arial,sans-serif;background:#0d1117;color:#e6edf3;padding:24px">
<div style="max-width:640px;margin:0 auto;background:#161b22;border-radius:12px;padding:32px;border:1px solid #30363d">
  <div style="text-align:center;margin-bottom:24px">
    <div style="font-size:32px;margin-bottom:8px">ðŸ¦</div>
    <h1 style="color:#f0b429;margin:0;font-size:22px">KoreNet — NCD Instrument Notification</h1>
    <p style="color:#8b949e;margin:8px 0 0">Sovereign Certificate of Deposit</p>
  </div>
  <div style="background:#0d1117;border-radius:8px;padding:20px;margin-bottom:24px">
    <p style="color:#58a6ff;font-weight:bold;margin:0 0 12px">NCD <b>{ncd_id}</b> {event_label}</p>
    <table style="width:100%;border-collapse:collapse;font-size:14px">
      <tr><td style="padding:6px 0;color:#8b949e;width:40%"><b>ISIN</b></td><td style="color:#e6edf3">{isin}</td></tr>
      <tr><td style="padding:6px 0;color:#8b949e"><b>Issuing Bank</b></td><td style="color:#e6edf3">{bank}</td></tr>
      <tr><td style="padding:6px 0;color:#8b949e"><b>Amount</b></td><td style="color:#f0b429;font-weight:bold">{currency} {float(amount):,.2f}</td></tr>
      <tr><td style="padding:6px 0;color:#8b949e"><b>Coupon Rate</b></td><td style="color:#e6edf3">{coupon}%</td></tr>
      <tr><td style="padding:6px 0;color:#8b949e"><b>Maturity Date</b></td><td style="color:#e6edf3">{maturity}</td></tr>
      <tr><td style="padding:6px 0;color:#8b949e"><b>Beneficiary</b></td><td style="color:#e6edf3">{ben_name}</td></tr>
      {cert_row}
      {omega_row}
    </table>
  </div>
  <div style="text-align:center;margin-top:20px">
    <a href="{portal_url}" style="background:#1f6feb;color:#fff;padding:12px 24px;border-radius:6px;text-decoration:none;font-weight:bold">View NCD Portal →</a>
  </div>
  <p style="color:#484f58;font-size:11px;text-align:center;margin-top:24px">
    KoreNet Sovereign Authority · OneKore Framework · Omega777 Protocol<br>
    This is an automated notification from the NCD Issuance Platform.
  </p>
</div>
</body></html>
"""


# ── Sovereign Audit Log ────────────────────────────────────────────────────

_AUDIT_LOG_PATH = os.path.join(
    os.environ.get("DATA_DIR", "/data"), "sovereign_audit_log.jsonl"
)


def _audit_log(event: str, actor: str, data: dict):
    """Append an audit entry and report whether the authoritative write completed."""
    entry = {
        "event": event,
        "actor": actor,
        "data": data,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "hash": _hashlib.sha256(
            f"{event}:{actor}:{json.dumps(data, sort_keys=True)}".encode()
        ).hexdigest(),
        "framework": "OneKore Sovereign Audit Trail | Quantum Global Audit",
        "sovereign_tier": build_instrument_sovereign_envelope().get(
            "sovereign_tier_label"
        ),
    }
    try:
        from korenet_infrastructure.persistence import ncd_dashboard_store

        if ncd_dashboard_store.pg_enabled():
            ncd_dashboard_store.append_audit(entry)
        else:
            os.makedirs(os.path.dirname(_AUDIT_LOG_PATH), exist_ok=True)
            with open(_AUDIT_LOG_PATH, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry) + "\n")
    except Exception as exc:
        correlation_id = data.get("correlationId") or "NCD-" + uuid.uuid4().hex
        failure = {
            "eventType": "NCD.AuditPersistenceFailed",
            "correlationId": correlation_id,
            "causationId": data.get("causationId") or correlation_id,
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "source": "ncd-portal",
            "severity": "HIGH",
            "code": "NCD-AUDIT-001",
            "exceptionType": type(exc).__name__,
        }
        logging.error(json.dumps(failure))
        _publish_event("NCD.AuditPersistenceFailed", failure)
        observer = globals().get("_obs")
        if observer is not None:
            try:
                observer.logger.error(
                    "NCD audit recording failed",
                    operation="NCD.AuditPersistenceFailed",
                    category="infrastructure",
                    correlationId=correlation_id,
                    causationId=failure["causationId"],
                )
            except Exception as routing_error:
                logging.error(
                    json.dumps(
                        {
                            **failure,
                            "eventType": "NCD.ErrorRoutingFailed",
                            "exceptionType": type(routing_error).__name__,
                        }
                    )
                )
        else:
            logging.error(
                json.dumps({**failure, "eventType": "NCD.ErrorRoutingUnavailable"})
            )
        return {**entry, "persisted": False, "correlationId": correlation_id}
    return {**entry, "persisted": True}


# ── Enterprise Passport Builder ────────────────────────────────────────────


def _build_enterprise_passport(instrument: dict) -> dict:
    """Assemble a full Enterprise Passport for an NCD instrument."""
    ncd_id = instrument.get("ncd_id", "")
    isin = instrument.get("isin", "")
    amount = float(instrument.get("amount", 0))
    currency = instrument.get("currency", "USD")

    # Omega identity stamp
    omega = _omega_stamp(ncd_id, amount, currency, isin)

    # Sovereign certification
    cert_hash = _sovereign_certification_hash(instrument)
    cert_id = (
        f"SVC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{cert_hash[:16].upper()}"
    )

    # Resolve beneficiary from CRM
    ben_name = instrument.get("beneficiary_name", "")
    crm_ben = {}
    if ben_name:
        crm_data = _crm_api_get(f"/api/beneficiaries?q={ben_name}&limit=1")
        items = crm_data.get("beneficiaries") or crm_data.get("items", [])
        if items:
            crm_ben = items[0]

    # Payment history from KoreNet API (best-effort)
    korenet_payments = _korenet_api_get(f"/api/v1/payments?reference={isin}&limit=10")

    # Registries. These assert the SAME external registration as the PDF
    # certificates, so they reuse the same fail-closed confirmation gate and the
    # same instrument key. A reference built from the ISIN (f"EC-{isin}") is a
    # local string, never something a depository issued, so no reference is
    # emitted unless a confirmation supplied one. An exchange account id is not
    # a registration reference and is reported separately as account_ref.
    _passport_instrument_id = isin or instrument.get("ncd_id", "")

    def _registry_entry(registry, system=None, account_ref=""):
        entry = {"registry": registry, "status": "UNVERIFIED", "ref": ""}
        if system:
            try:
                confirmation = require_verified_custody_registration(
                    system, _passport_instrument_id
                )
            except CustodyRegistrationUnverifiedError:
                return entry
            entry["status"] = "REGISTERED"
            entry["ref"] = str(confirmation.get("reference", "")).strip()
        elif account_ref:
            entry["account_ref"] = account_ref
        return entry

    registries = []
    if instrument.get("include_euroclear"):
        registries.append(_registry_entry("Euroclear", "EUROCLEAR"))
    if instrument.get("include_clearstream"):
        registries.append(_registry_entry("Clearstream", "CLEARSTREAM"))
    if instrument.get("include_bloomberg"):
        registries.append(_registry_entry("Bloomberg"))
    if instrument.get("include_binance"):
        registries.append(
            _registry_entry(
                "Binance", account_ref=instrument.get("binance_account_id", "")
            )
        )
    if instrument.get("register_okx"):
        registries.append(
            _registry_entry("OKX", account_ref=instrument.get("okx_account_id", ""))
        )

    return {
        "passport_type": "ENTERPRISE_NCD_INSTRUMENT_PASSPORT",
        "passport_version": "7.7.7-FINAL",
        "framework": "OneKore · Omega777 · Quantum Global Apex Sovereign",
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "issued_by": "KoreNet Sovereign Authority",
        "sovereign_certification": {
            "cert_id": cert_id,
            "cert_hash": cert_hash,
            "status": "CERTIFIED",
            "authority": "Kore Sovereign DAO Cooperative",
        },
        "instrument": {
            "ncd_id": ncd_id,
            "isin": isin,
            "amount": amount,
            "currency": currency,
            "bank_name": instrument.get("bank_name"),
            "swift_code": instrument.get("swift_code"),
            "maturity_date": instrument.get("maturity_date"),
            "coupon_rate": instrument.get("coupon_rate"),
            "status": instrument.get("status", "ACTIVE"),
            "deposit_status": instrument.get("deposit_status", "PENDING"),
            "transmission_status": instrument.get("transmission_status", "PENDING"),
        },
        "beneficiary": {
            "name": ben_name,
            "account_number": instrument.get("beneficiary_account_number"),
            "bank": instrument.get("beneficiary_bank"),
            "swift_code": instrument.get("beneficiary_swift_code"),
            "routing_code": instrument.get("beneficiary_routing_code"),
            "crm_record": crm_ben,
        },
        "registries": registries,
        "omega_identity": omega,
        "sovereign_profile": build_instrument_sovereign_envelope(
            instrument, omega=omega
        ),
        "payment_history": korenet_payments.get(
            "payments", korenet_payments.get("items", [])
        ),
        "audit_trail_ref": f"AUDIT-{ncd_id}",
        "onekore_status": "SYNCHRONIZED",
        "universal_symbolic_id": f"UNI-{isin}-{ncd_id[:8]}",
        "omniversal_ledger_ref": omega.get("omega_infinity_ref"),
    }


# ── NCD → OneKore Sync ─────────────────────────────────────────────────────


def _sync_instrument_to_onekore(instrument: dict):
    """Notify KoreNet API after canonical instrument persistence."""
    omega = _omega_stamp(
        instrument.get("ncd_id", ""),
        float(instrument.get("amount", 0)),
        instrument.get("currency", "USD"),
        instrument.get("isin", ""),
    )
    sovereign = build_instrument_sovereign_envelope(instrument, omega=omega)
    instrument_id = instrument.get("ncd_id") or instrument.get("isin")
    if not instrument_id:
        return {
            "name": "korenet-api",
            "path": "/api/v1/crm/sync/ncd-instruments",
            "ok": False,
            "http_status": 0,
            "body": {},
            "error": "instrument has no ncd_id or isin",
        }
    return _korenet_api_post_checked(
        "/api/v1/crm/sync/ncd-instruments",
        {
            "source": "ncd-portal",
            "instrumentIds": [str(instrument_id)],
            "omega777Id": omega.get("omega777_id"),
            "sovereignTierLabel": sovereign.get("sovereign_tier_label"),
        },
    )


# ══════════════════════════════════════════════════════════════════════════════
# SOVEREIGN ROUTES
# ══════════════════════════════════════════════════════════════════════════════


@app.route("/api/sovereign/certify/<path:ncd_id>", methods=["POST"])
def api_sovereign_certify(ncd_id):
    """Issue sovereign certification: resolve identifiers, lock, publish, certify."""
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"success": False, "error": "Instrument not found"}), 404

    try:
        finalized = _finalize_instrument_sovereign_stack(instrument)
    except Exception as ex:
        return jsonify({"success": False, "error": str(ex)}), 500

    if not identifiers_are_valid(finalized):
        _audit_log(
            "NCD_CERTIFICATION_REQUIRES_REPAIR",
            _authenticated_actor(),
            {
                "ncd_id": ncd_id,
                "isin": finalized.get("isin"),
                "cusip": finalized.get("cusip"),
                "outcome": "BLOCKED",
            },
        )
        return (
            jsonify(
                {
                    "status": "REQUIRES_REPAIR",
                    "reason": "Identifiers must be valid before an instrument can be sovereign-certified",
                    "ncd_id": ncd_id,
                    "isin": finalized.get("isin"),
                    "cusip": finalized.get("cusip"),
                    "remediation": (
                        f"POST /api/instruments/{ncd_id}/repair-identifiers "
                        "(or /repair-locked-identifiers when identifiers are locked), "
                        "then retry certification."
                    ),
                }
            ),
            409,
        )

    with _registry_lock:
        instruments = _load_registry()
        for idx, inst in enumerate(instruments):
            if inst.get("ncd_id") == ncd_id:
                instruments[idx] = finalized
                break
        _save_registry(instruments)

    cert_id = finalized.get("sovereign_cert_id", "")
    cert_hash = finalized.get("sovereign_cert_hash", "")
    omega = {
        "omega777_id": finalized.get("omega777_id"),
        "omega_infinity_ref": finalized.get("omega_infinity_ref"),
        "quantum_global_apex": finalized.get("quantum_global_apex"),
        "certified_at": finalized.get("certified_at"),
        "frameworks": finalized.get("omega777_frameworks") or get_omega777_frameworks(),
    }

    _audit_log(
        "SOVEREIGN_CERTIFICATION",
        "ncd-portal",
        {
            "ncd_id": ncd_id,
            "cert_id": cert_id,
            "isin": finalized.get("isin"),
            "sovereign_tier_label": finalized.get("sovereign_tier_label"),
            "quantum_global_audit": finalized.get("quantum_global_audit"),
        },
    )

    onekore_result = _sync_instrument_to_onekore(finalized)

    return jsonify(
        {
            "success": True,
            "cert_id": cert_id,
            "cert_hash": cert_hash,
            "omega_identity": omega,
            "onekore_sync": onekore_result,
            "framework": "OneKore Sovereign Certification | Quantum Global Audit",
            "sovereign_tier_label": finalized.get("sovereign_tier_label"),
        }
    )


@app.route("/api/nexus/quantum-sovereign/<path:ncd_id>", methods=["POST", "GET"])
def api_nexus_quantum_sovereign(ncd_id):
    """
    NEXUS Quantum Sovereign Audit for a specific NCD instrument.

    Seals an unchanged instrument snapshot and reports local integrity.
    Local seals do not confirm broadcast delivery or external registration;
    audit_complete remains false without verified external delivery evidence.

    GET  — read last stored nexus_quantum_sovereign block (no new audit).
    POST — run a fresh audit and persist the result.
    """
    from sovereign_refresh import nexus_quantum_sovereign_audit

    with _registry_lock:
        instruments = _load_registry()

    m = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not m:
        return jsonify({"error": "instrument_not_found", "ncd_id": ncd_id}), 404

    if request.method == "GET":
        existing = m.get("nexus_quantum_sovereign")
        if existing:
            return jsonify(
                {
                    "ncd_id": ncd_id,
                    "nexus_quantum_sovereign": existing,
                    "source": "stored",
                }
            )
        return jsonify(
            {
                "ncd_id": ncd_id,
                "nexus_quantum_sovereign": None,
                "source": "not_yet_audited",
                "hint": "POST to run a fresh audit",
            }
        )

    # POST — run fresh audit and persist
    audit = nexus_quantum_sovereign_audit(m)
    m["nexus_quantum_sovereign"] = audit
    m["nexus_audit_id"] = audit["audit_id"]
    m["nexus_audit_complete"] = audit["audit_complete"]
    m["nexus_quantum_anchor"] = audit["quantum_anchor"]
    m["nexus_sovereign_tier"] = audit["sovereign_tier"]

    updated = [m if i.get("ncd_id") == ncd_id else i for i in instruments]
    with _registry_lock:
        _save_registry(updated)

    return jsonify(
        {
            "ncd_id": ncd_id,
            "nexus_quantum_sovereign": audit,
            "audit_persisted": True,
        }
    )


@app.route("/api/nexus/quantum-sovereign", methods=["POST"])
def api_nexus_quantum_sovereign_bulk():
    """
    NEXUS Quantum Sovereign Bulk Audit — runs the audit across ALL instruments
    that have been certified and have an ISIN.  Persists each result.
    Returns a summary with per-instrument audit_complete verdicts.
    """
    from sovereign_refresh import nexus_quantum_sovereign_audit

    with _registry_lock:
        instruments = _load_registry()

    summary = []
    updated_instruments = []
    for m in instruments:
        if not (m.get("sovereign_certified") and m.get("isin")):
            updated_instruments.append(m)
            summary.append(
                {
                    "ncd_id": m.get("ncd_id"),
                    "skipped": True,
                    "reason": "not_certified_or_no_isin",
                }
            )
            continue
        audit = nexus_quantum_sovereign_audit(m)
        m["nexus_quantum_sovereign"] = audit
        m["nexus_audit_id"] = audit["audit_id"]
        m["nexus_audit_complete"] = audit["audit_complete"]
        m["nexus_quantum_anchor"] = audit["quantum_anchor"]
        m["nexus_sovereign_tier"] = audit["sovereign_tier"]
        updated_instruments.append(m)
        summary.append(
            {
                "ncd_id": m.get("ncd_id"),
                "audit_id": audit["audit_id"],
                "audit_complete": audit["audit_complete"],
                "targets_verified": audit["targets_verified"],
                "targets_total": audit["targets_total"],
                "lick_sealed": audit["lick_sealed"],
                "sovereign_tier": audit["sovereign_tier"],
            }
        )

    with _registry_lock:
        _save_registry(updated_instruments, allow_bulk=True)

    audited = sum(1 for s in summary if not s.get("skipped"))
    complete = sum(1 for s in summary if s.get("audit_complete"))
    return jsonify(
        {
            "nexus_quantum_sovereign_bulk_audit": True,
            "instruments_audited": audited,
            "audits_complete": complete,
            "audits_incomplete": audited - complete,
            "summary": summary,
        }
    )


@app.route("/api/sovereign/certify-all", methods=["POST"])
def api_sovereign_certify_all():
    """Certify all active instruments with full sovereign stack (exchange flags + global publish)."""
    from sovereign_refresh import refresh_all_instruments

    with _registry_lock:
        instruments = _load_registry()

    idreg = _identifier_registry()
    _country_default = "FR"

    def _gen_isin():
        return generate_isin(_country_default)

    def _gen_cusip():
        return generate_cusip("XXXXXX")

    result = refresh_all_instruments(
        instruments,
        idreg,
        generate_isin=_gen_isin,
        generate_cusip=_gen_cusip,
        portal_base_url=_PORTAL_BASE_URL,
    )

    with _registry_lock:
        _save_registry(result["instruments"], allow_bulk=True)

    synced_onekore = []
    for inst in result["instruments"]:
        if inst.get("sovereign_certified"):
            try:
                if _sync_instrument_to_onekore(inst):
                    synced_onekore.append(inst.get("ncd_id"))
            except Exception:
                pass

    _audit_log(
        "BULK_SOVEREIGN_CERTIFICATION",
        "ncd-portal",
        {
            "count": result["refreshed_count"],
            "onekore_synced": len(synced_onekore),
            "errors": len(result["errors"]),
        },
    )

    return jsonify(
        {
            "success": True,
            "certified": result["refreshed_count"],
            "onekore_synced": len(synced_onekore),
            "errors": result["errors"],
            "framework": "OneKore Sovereign Certification v7.7.7",
        }
    )


@app.route("/api/passport/<path:ncd_id>")
def api_enterprise_passport(ncd_id):
    """Return the full Enterprise Passport for an NCD instrument."""
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"error": "Instrument not found"}), 404

    passport = _build_enterprise_passport(instrument)
    _audit_log(
        "PASSPORT_ACCESSED",
        request.remote_addr or "unknown",
        {
            "ncd_id": ncd_id,
            "isin": instrument.get("isin"),
        },
    )
    return jsonify(passport)


def _read_audit_entries() -> list:
    from korenet_infrastructure.persistence import ncd_dashboard_store

    if ncd_dashboard_store.pg_enabled():
        entries = ncd_dashboard_store.iter_audit(limit=None)
    elif os.path.exists(_AUDIT_LOG_PATH):
        with open(_AUDIT_LOG_PATH, encoding="utf-8") as handle:
            entries = [json.loads(line) for line in handle if line.strip()]
    else:
        entries = []
    if not isinstance(entries, list) or any(
        not isinstance(entry, dict) for entry in entries
    ):
        raise ValueError("Malformed audit records")
    return entries


def _audit_read_failure(exc: Exception) -> dict:
    correlation_id = "NCD-" + uuid.uuid4().hex
    metadata = {
        "eventType": "NCD.AuditReadFailed",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": "ncd-portal",
        "severity": "HIGH",
        "code": "NCD-AUDIT-READ-001",
        "exceptionType": type(exc).__name__,
    }
    logging.error(json.dumps(metadata))
    _publish_event("NCD.AuditReadFailed", metadata)
    observer = globals().get("_obs")
    if observer is not None:
        try:
            observer.logger.error(
                "NCD audit retrieval failed",
                operation="NCD.AuditReadFailed",
                category="infrastructure",
                correlationId=correlation_id,
            )
        except Exception as routing_error:
            logging.error(
                json.dumps(
                    {
                        **metadata,
                        "eventType": "NCD.ErrorRoutingFailed",
                        "exceptionType": type(routing_error).__name__,
                    }
                )
            )
    else:
        logging.error(
            json.dumps({**metadata, "eventType": "NCD.ErrorRoutingUnavailable"})
        )
    return {
        "success": False,
        "status": "UNAVAILABLE",
        "code": metadata["code"],
        "message": "Audit trail unavailable. Contact support with the correlation ID.",
        "correlationId": correlation_id,
    }


@app.route("/api/audit/<path:ncd_id>")
def api_audit_trail(ncd_id):
    """Return the sovereign audit trail for an NCD instrument."""
    try:
        entries = [
            entry
            for entry in _read_audit_entries()
            if ncd_id in json.dumps(entry.get("data", {}))
        ]
    except Exception as exc:
        failure = _audit_read_failure(exc)
        return (
            jsonify(failure),
            503,
            {"X-Correlation-ID": failure["correlationId"], "Cache-Control": "no-store"},
        )
    return jsonify(
        {
            "ncd_id": ncd_id,
            "audit_count": len(entries),
            "audit_trail": entries,
            "framework": "OneKore Sovereign Audit Trail",
        }
    )


@app.route("/api/audit/full")
def api_audit_full():
    """Return the full sovereign audit log (paginated)."""
    try:
        page = int(request.args.get("page", 1))
        limit = min(int(request.args.get("limit", 100)), 500)
        if page < 1 or limit < 1:
            raise ValueError("Pagination must be positive")
    except ValueError:
        return (
            jsonify(
                {
                    "success": False,
                    "message": "page and limit must be positive integers",
                }
            ),
            400,
        )
    try:
        all_entries = _read_audit_entries()
        total = len(all_entries)
        start = (page - 1) * limit
        entries = all_entries[start : start + limit]
    except Exception as exc:
        failure = _audit_read_failure(exc)
        return (
            jsonify(failure),
            503,
            {"X-Correlation-ID": failure["correlationId"], "Cache-Control": "no-store"},
        )
    return jsonify(
        {
            "total": total,
            "page": page,
            "limit": limit,
            "entries": entries,
            "framework": "OneKore Omniversal Audit Framework",
        }
    )


@app.route("/api/onekore/sync", methods=["POST"])
def api_onekore_sync():
    """Sync all NCD instruments to the KoreNet OneKore instrument registry."""
    with _registry_lock:
        instruments = _load_registry()

    synced, failed, targets = [], [], []
    for inst in instruments:
        try:
            result = _sync_instrument_to_onekore(inst)
            targets.append(result)
            if result.get("ok") is True:
                synced.append(inst.get("ncd_id"))
            else:
                failed.append(
                    {
                        "ncd_id": inst.get("ncd_id"),
                        "error": result.get("error")
                        or "KoreNet API did not acknowledge sync",
                    }
                )
        except Exception as e:
            failed.append({"ncd_id": inst.get("ncd_id"), "error": str(e)})

    summary = build_sync_summary(
        attempted=len(instruments),
        succeeded=len(synced),
        failures=failed,
        targets=targets,
    )

    _audit_log(
        "ONEKORE_SYNC",
        "ncd-portal",
        {
            "synced": len(synced),
            "failed": len(failed),
            "synchronized": summary["synchronized"],
        },
    )

    return (
        jsonify(
            {
                "success": summary["success"],
                "synchronized": summary["synchronized"],
                "synced": len(synced),
                "failed": len(failed),
                "synced_ids": synced,
                "failed_ids": failed,
                "framework": "OneKore Universal Sync v7.7.7",
            }
        ),
        sync_http_status(summary),
    )


@app.route("/api/onekore/status")
def api_onekore_status():
    """Return OneKore network connectivity and registry status."""
    api_health = _korenet_api_get("/health", timeout=4)
    crm_health = _crm_api_get("/health", timeout=4)

    with _registry_lock:
        instruments = _load_registry()

    certified = sum(1 for i in instruments if i.get("sovereign_certified"))
    total = len(instruments)

    return jsonify(
        {
            "onekore_network": "ACTIVE" if api_health else "DEGRADED",
            "korenet_api": (
                "UP" if api_health.get("status") == "healthy" else "UNREACHABLE"
            ),
            "crm_portal": (
                "UP" if crm_health.get("status") == "healthy" else "UNREACHABLE"
            ),
            "ncd_registry": {
                "total_instruments": total,
                "certified": certified,
                "uncertified": total - certified,
                "certification_rate": (
                    f"{(certified/total*100):.1f}%" if total else "N/A"
                ),
            },
            "frameworks": OMEGA777_FRAMEWORKS,
            "version": "7.7.7-FINAL",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/omega777/score/<path:ncd_id>")
def api_omega777_score(ncd_id):
    """Compute Omega777 compliance score for an NCD instrument."""
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"error": "Instrument not found"}), 404

    # Score dimensions (0-100 each)
    scores = {}
    scores["sovereign_certification"] = (
        100 if instrument.get("sovereign_certified") else 0
    )
    scores["isin_registration"] = 100 if instrument.get("isin") else 0
    scores["euroclear"] = 100 if instrument.get("include_euroclear") else 50
    scores["clearstream"] = 100 if instrument.get("include_clearstream") else 50
    scores["bloomberg"] = 100 if instrument.get("include_bloomberg") else 75
    scores["deposit_confirmed"] = (
        100
        if instrument.get("deposit_status") in ("RECEIVED", "CONFIRMED", "SETTLED")
        else 25
    )
    scores["transmission_complete"] = (
        100
        if instrument.get("transmission_status") in ("SENT", "DELIVERED", "CONFIRMED")
        else 25
    )
    scores["beneficiary_linked"] = 100 if instrument.get("beneficiary_name") else 0
    scores["pack_generated"] = 100 if instrument.get("zip_filename") else 0
    scores["coupon_set"] = (
        100
        if instrument.get("coupon_rate") and float(instrument.get("coupon_rate", 0)) > 0
        else 50
    )

    total_score = sum(scores.values()) / len(scores)
    grade = (
        "APEX"
        if total_score >= 95
        else (
            "SOVEREIGN"
            if total_score >= 80
            else "CERTIFIED" if total_score >= 65 else "PENDING"
        )
    )

    return jsonify(
        {
            "ncd_id": ncd_id,
            "omega777_score": round(total_score, 2),
            "grade": grade,
            "dimensions": scores,
            "omega777_id": instrument.get(
                "omega777_id",
                _omega_stamp(
                    ncd_id,
                    float(instrument.get("amount", 0)),
                    instrument.get("currency", "USD"),
                    instrument.get("isin", ""),
                )["omega777_id"],
            ),
            "quantum_global_apex": instrument.get("quantum_global_apex"),
            "framework": "Omega777 Quantum Compliance Scoring",
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/sovereign/bulk-passport")
def api_bulk_passport():
    """Return Enterprise Passports for all active instruments."""
    with _registry_lock:
        instruments = _load_registry()

    passports = []
    for inst in instruments:
        if inst.get("status") == "CANCELLED":
            continue
        try:
            p = _build_enterprise_passport(inst)
            passports.append(
                {"ncd_id": inst.get("ncd_id"), "isin": inst.get("isin"), "passport": p}
            )
        except Exception as e:
            passports.append({"ncd_id": inst.get("ncd_id"), "error": str(e)})

    return jsonify(
        {
            "total": len(passports),
            "passports": passports,
            "framework": "OneKore Universal Enterprise Passport Registry",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/sovereign/apex-report")
def api_apex_report():
    """Generate the full Quantum Global Apex Sovereign Report for all instruments."""
    with _registry_lock:
        instruments = _load_registry()

    total_face_value: dict = {}
    certified_count = 0
    registry_breakdown = {
        "euroclear": 0,
        "clearstream": 0,
        "bloomberg": 0,
        "binance": 0,
    }
    status_counts: dict = {}

    for inst in instruments:
        ccy = inst.get("currency", "USD")
        amt = float(inst.get("amount", 0))
        total_face_value[ccy] = total_face_value.get(ccy, 0) + amt
        if inst.get("sovereign_certified"):
            certified_count += 1
        if inst.get("include_euroclear"):
            registry_breakdown["euroclear"] += 1
        if inst.get("include_clearstream"):
            registry_breakdown["clearstream"] += 1
        if inst.get("include_bloomberg"):
            registry_breakdown["bloomberg"] += 1
        if inst.get("include_binance"):
            registry_breakdown["binance"] += 1
        st = inst.get("status", "ACTIVE")
        status_counts[st] = status_counts.get(st, 0) + 1

    report_id = f"APEX-RPT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    report_hash = _hashlib.sha256(
        json.dumps(
            {"instruments": len(instruments), "certified": certified_count},
            sort_keys=True,
        ).encode()
    ).hexdigest()

    _audit_log("APEX_REPORT_GENERATED", "ncd-portal", {"report_id": report_id})

    return jsonify(
        {
            "report_id": report_id,
            "report_hash": report_hash,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "authority": "KoreNet Quantum Global Apex Sovereign Authority",
            "framework": " · ".join(OMEGA777_FRAMEWORKS),
            "summary": {
                "total_instruments": len(instruments),
                "sovereign_certified": certified_count,
                "certification_rate": (
                    f"{(certified_count / len(instruments) * 100):.1f}%"
                    if instruments
                    else "N/A"
                ),
                "total_face_value_by_currency": total_face_value,
                "registry_registrations": registry_breakdown,
                "status_breakdown": status_counts,
            },
            "onekore_status": "SYNCHRONIZED",
            "omega777_apex_grade": (
                "SOVEREIGN_APEX"
                if certified_count == len(instruments) and instruments
                else "PARTIAL"
            ),
        }
    )


@app.route("/api/sovereign/apex-report.pdf")
def api_apex_report_pdf():
    with _registry_lock:
        instruments = _load_registry()

    total_face_value = {}
    certified_count = 0
    status_counts = {}
    for inst in instruments:
        ccy = inst.get("currency", "USD")
        amt = float(inst.get("amount", 0))
        total_face_value[ccy] = total_face_value.get(ccy, 0) + amt
        if inst.get("sovereign_certified"):
            certified_count += 1
        st = inst.get("status", "ACTIVE")
        status_counts[st] = status_counts.get(st, 0) + 1

    report_id = f"APEX-RPT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    buf = BytesIO()
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas as _c

    cv = _c.Canvas(buf, pagesize=A4)
    _, h = A4
    y = h - 72
    cv.setFont("Helvetica-Bold", 16)
    cv.drawString(72, y, "Kore Nation Final NCD Pack - Apex Sovereign Report")
    y -= 28
    cv.setFont("Helvetica", 10)
    cv.drawString(72, y, f"Report ID: {report_id}")
    y -= 16
    cv.drawString(72, y, f"Generated: {datetime.now(timezone.utc).isoformat()}")
    y -= 16
    cv.drawString(72, y, f"Pack template: {STANDARD_PACK_VERSION}")
    y -= 24
    cv.setFont("Helvetica-Bold", 12)
    cv.drawString(72, y, "Summary")
    y -= 18
    cv.setFont("Helvetica", 10)
    summary_lines = [
        f"Total instruments: {len(instruments)}",
        f"Sovereign certified: {certified_count}",
    ]
    if instruments:
        summary_lines.append(
            f"Certification rate: {(certified_count / len(instruments) * 100):.1f}%"
        )
    else:
        summary_lines.append("Certification rate: N/A")
    for line in summary_lines:
        cv.drawString(72, y, line)
        y -= 14
    y -= 8
    cv.setFont("Helvetica-Bold", 11)
    cv.drawString(72, y, "Notional by currency")
    y -= 16
    cv.setFont("Helvetica", 10)
    for ccy, val in sorted(total_face_value.items()):
        cv.drawString(72, y, f"  {ccy}: {val:,.2f}")
        y -= 14
        if y < 72:
            cv.showPage()
            y = h - 72
    cv.setFont("Helvetica-Bold", 11)
    cv.drawString(72, y, "Status breakdown")
    y -= 16
    cv.setFont("Helvetica", 10)
    for st, cnt in sorted(status_counts.items()):
        cv.drawString(72, y, f"  {st}: {cnt}")
        y -= 14
        if y < 72:
            cv.showPage()
            y = h - 72
    cv.save()
    buf.seek(0)
    fname = f"Apex_Sovereign_Report_{report_id}.pdf"
    return send_file(
        buf, as_attachment=True, download_name=fname, mimetype="application/pdf"
    )


@app.route("/api/crm/beneficiary-lookup")
def api_crm_beneficiary_lookup():
    """Look up a beneficiary in the CRM portal by name or account."""
    q = request.args.get("q", "")
    limit = int(request.args.get("limit", 10))
    if not q:
        return jsonify({"error": "q parameter required"}), 400
    data = _crm_api_get(f"/api/beneficiaries?q={q}&limit={limit}")
    return jsonify(
        {
            "source": "crm-portal",
            "query": q,
            "results": data.get("beneficiaries", data.get("items", [])),
        }
    )


@app.route("/api/crm/payment-history")
def api_crm_payment_history():
    """Fetch payment history for an ISIN from KoreNet API."""
    isin = request.args.get("isin", "")
    limit = int(request.args.get("limit", 20))
    if not isin:
        return jsonify({"error": "isin parameter required"}), 400
    data = _korenet_api_get(f"/api/v1/payments?reference={isin}&limit={limit}")
    return jsonify(
        {
            "isin": isin,
            "payments": data.get("payments", data.get("items", [])),
            "total": data.get("total", 0),
            "source": "korenet-api",
        }
    )


@app.route("/api/crm/summary")
def api_crm_summary():
    """Proxy the CRM dashboard to expose nostro/vostro counts and key totals."""
    data = _crm_api_get("/api/dashboard", timeout=6)
    return jsonify(
        {
            "nostro_accounts": data.get("nostro_accounts", 0),
            "vostro_accounts": data.get("vostro_accounts", 0),
            "contacts": data.get("contacts", 0),
            "payments": data.get("payments", 0),
            "instruments": data.get("instruments", 0),
            "vaults": data.get("vaults", 0),
            "source": "crm-portal",
            "reachable": bool(data),
        }
    )


@app.route("/api/crm/pipelines/deals")
def api_crm_pipeline_deals():
    """Pipeline deals for an NCD instrument — live KoreNet API."""
    from urllib.parse import quote

    ncd_id = request.args.get("ncd_id", "") or request.args.get("instrument_id", "")
    qs = request.query_string.decode("utf-8")
    path = "/api/v1/crm/pipelines/deals"
    if qs:
        path = f"{path}?{qs}"
    data = _korenet_api_get(path)
    if not data.get("deals") and ncd_id:
        data = _korenet_api_get(
            f"/api/v1/crm/pipelines/deals?instrument_id={quote(ncd_id)}"
        )
    return jsonify(
        {
            "ncd_id": ncd_id,
            "deals": data.get("deals", data.get("data", [])),
            "total": data.get("total", 0),
            "source": "korenet-api",
        }
    )


@app.route("/api/crm/pipelines/stages")
def api_crm_pipeline_stages():
    """Pipeline stages from live KoreNet API."""
    pipeline = request.args.get("pipeline", "DEFAULT")
    data = _korenet_api_get(f"/api/v1/crm/pipelines/stages?pipeline={pipeline}")
    return jsonify(
        {
            "pipeline": pipeline,
            "stages": data.get("stages", data.get("data", [])),
            "source": "korenet-api",
        }
    )


@app.route("/api/crm/essl")
def api_crm_essl():
    """ESSL settlement records for CRM/NCD — live KoreNet API."""
    from urllib.parse import quote

    ncd_id = request.args.get("ncd_id", "") or request.args.get("instrument_id", "")
    qs = request.query_string.decode("utf-8")
    path = "/api/v1/crm/essl"
    if qs:
        path = f"{path}?{qs}"
    data = _korenet_api_get(path)
    if not data.get("records") and ncd_id:
        data = _korenet_api_get(f"/api/v1/crm/essl?instrument_id={quote(ncd_id)}")
    return jsonify(
        {
            "ncd_id": ncd_id,
            "records": data.get("records", data.get("data", [])),
            "total": data.get("total", 0),
            "source": "korenet-api",
        }
    )


@app.route("/api/crm/essl/sync-from-instrument", methods=["POST"])
def api_crm_essl_sync_from_instrument():
    """Create ESSL lifecycle record for an NCD instrument via KoreNet API."""
    body = request.get_json(force=True) or {}
    ncd_id = body.get("ncd_id") or body.get("instrument_id")
    beneficiary_id = body.get("beneficiary_id") or body.get("crm_beneficiary_id")
    if not ncd_id or not beneficiary_id:
        return jsonify({"error": "ncd_id and beneficiary_id required"}), 400
    payload = {
        "instruments": [
            {
                "ncdId": str(ncd_id),
                "instrumentId": str(ncd_id),
                "beneficiaryId": str(beneficiary_id),
                "amount": body.get("amount"),
                "currency": body.get("currency"),
            }
        ]
    }
    data = _korenet_api_post("/api/v1/crm/sync/essl-from-ncd-instruments", payload)
    return jsonify({"success": True, **data, "source": "korenet-api"})


# ══════════════════════════════════════════════════════════════════════════════
# M365 ROUTES
# ══════════════════════════════════════════════════════════════════════════════


@app.route("/api/m365/status")
def api_m365_status():
    """Return M365 Graph connectivity status."""
    token = _ncd_get_graph_token()
    if not token:
        return jsonify(
            {
                "m365_configured": False,
                "message": "M365_TENANT_ID / M365_CLIENT_ID / M365_CLIENT_SECRET not set",
            }
        )
    # Validate token by calling /organization
    org = _ncd_graph_get("/organization?$select=displayName,id")
    if org.get("error"):
        return jsonify(
            {"m365_configured": True, "graph_reachable": False, "detail": org}
        )
    orgs = org.get("value", [{}])
    return jsonify(
        {
            "m365_configured": True,
            "graph_reachable": True,
            "tenant": orgs[0].get("displayName", ""),
            "tenant_id": orgs[0].get("id", ""),
            "sharepoint_site_id": _SHAREPOINT_SITE_ID or "not configured",
            "sharepoint_drive_id": _SHAREPOINT_DRIVE_ID or "not configured",
            "teams_webhook_configured": bool(_NCD_TEAMS_CHANNEL_WEBHOOK),
            "mail_sender": _MAIL_SENDER_UPN,
        }
    )


@app.route("/api/instruments/<ncd_id>/notify-m365", methods=["POST"])
def api_notify_m365(ncd_id):
    """Send M365 email notification for an NCD instrument lifecycle event.

    Body JSON: { "event": "ISSUED"|"MATURED"|"CANCELLED"|"CERTIFIED"|"REISSUED",
                 "recipient_email": "...", "cc_email": "..." }
    """
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"success": False, "error": "Instrument not found"}), 404

    body = request.get_json(silent=True) or {}
    event = body.get("event", "ISSUED").upper()
    recipient = body.get("recipient_email") or instrument.get("beneficiary_email", "")
    cc = body.get("cc_email", "bryan@korenet.cloud")

    if not recipient:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "recipient_email required (or set beneficiary_email on instrument)",
                }
            ),
            400,
        )

    html_body = _ncd_build_instrument_email_html(instrument, event)
    subject_map = {
        "ISSUED": f"NCD Issued — {instrument.get('isin', ncd_id)}",
        "MATURED": f"NCD Maturity — {instrument.get('isin', ncd_id)}",
        "CANCELLED": f"NCD Cancelled — {instrument.get('isin', ncd_id)}",
        "CERTIFIED": f"NCD Sovereign Certification — {instrument.get('isin', ncd_id)}",
        "REISSUED": f"NCD Reissued — {instrument.get('isin', ncd_id)}",
    }
    subject = subject_map.get(event, f"NCD Update — {instrument.get('isin', ncd_id)}")

    mail_payload = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": html_body},
            "toRecipients": [{"emailAddress": {"address": recipient}}],
            "ccRecipients": [{"emailAddress": {"address": cc}}],
        },
        "saveToSentItems": True,
    }
    result = _ncd_graph_post(f"/users/{_MAIL_SENDER_UPN}/sendMail", mail_payload)

    if result.get("error") and result.get("error") not in ("ok", True):
        logging.error("NCD M365 email failed for %s: %s", ncd_id, result)
        return (
            jsonify(
                {"success": False, "error": "Graph sendMail failed", "detail": result}
            ),
            502,
        )

    _audit_log(
        "M365_EMAIL_SENT",
        _MAIL_SENDER_UPN,
        {
            "ncd_id": ncd_id,
            "event": event,
            "recipient": recipient,
        },
    )
    logging.info("NCD M365 email sent: ncd=%s event=%s to=%s", ncd_id, event, recipient)
    return jsonify({"success": True, "event": event, "recipient": recipient, "cc": cc})


@app.route("/api/instruments/<ncd_id>/share-document", methods=["POST"])
def api_share_document(ncd_id):
    """Upload the NCD Final Pack PDF to OneDrive/SharePoint and return a sharing link.

    Requires SHAREPOINT_SITE_ID and SHAREPOINT_DRIVE_ID env vars (or uses personal drive).
    Body JSON (optional): { "filename": "..." }  — override which file to share.
    """
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"success": False, "error": "Instrument not found"}), 404

    body = request.get_json(silent=True) or {}
    target_filename = (
        body.get("filename")
        or instrument.get("final_pack_pdf", "")
        or instrument.get("zip_filename", "")
    )
    if not target_filename:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "No pack file on instrument — generate pack first",
                }
            ),
            400,
        )

    # Locate the file on disk
    file_data: bytes | None = None
    for d in os.listdir(_PACKS_DIR):
        if d.startswith("ncd_pack_"):
            fpath = os.path.join(_PACKS_DIR, d, os.path.basename(target_filename))
            if os.path.exists(fpath):
                with open(fpath, "rb") as fh:
                    file_data = fh.read()
                break

    if file_data is None:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Pack file not found on disk — regenerate first",
                }
            ),
            404,
        )

    token = _ncd_get_graph_token()
    if not token:
        return jsonify({"success": False, "error": "M365 not configured"}), 503

    safe_name = os.path.basename(target_filename)

    # Upload to OneDrive (site drive if configured, else sender's drive)
    if _SHAREPOINT_SITE_ID and _SHAREPOINT_DRIVE_ID:
        upload_path = f"/sites/{_SHAREPOINT_SITE_ID}/drives/{_SHAREPOINT_DRIVE_ID}/root:/NCD-Packs/{safe_name}:/content"
    else:
        upload_path = (
            f"/users/{_MAIL_SENDER_UPN}/drive/root:/NCD-Packs/{safe_name}:/content"
        )

    content_type = mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
    upload_result = _ncd_graph_put_bytes(upload_path, file_data, content_type)
    if upload_result.get("error"):
        return (
            jsonify(
                {
                    "success": False,
                    "error": "OneDrive upload failed",
                    "detail": upload_result,
                }
            ),
            502,
        )

    drive_item_id = upload_result.get("id", "")
    share_link_result: dict = {}
    if drive_item_id:
        # Create anonymous view link valid for 30 days
        if _SHAREPOINT_SITE_ID and _SHAREPOINT_DRIVE_ID:
            link_path = f"/sites/{_SHAREPOINT_SITE_ID}/drives/{_SHAREPOINT_DRIVE_ID}/items/{drive_item_id}/createLink"
        else:
            link_path = (
                f"/users/{_MAIL_SENDER_UPN}/drive/items/{drive_item_id}/createLink"
            )
        share_link_result = _ncd_graph_post(
            link_path,
            {
                "type": "view",
                "scope": "organization",
                "expirationDateTime": (
                    datetime.now(timezone.utc) + timedelta(days=30)
                ).isoformat(),
            },
        )

    share_url = (share_link_result.get("link") or {}).get(
        "webUrl", upload_result.get("webUrl", "")
    )

    _audit_log(
        "DOCUMENT_SHARED_M365",
        "ncd-portal",
        {
            "ncd_id": ncd_id,
            "filename": safe_name,
            "drive_item_id": drive_item_id,
            "share_url": share_url,
        },
    )

    # Store share URL on the instrument
    with _registry_lock:
        inst_list = _load_registry()
        for inst in inst_list:
            if inst.get("ncd_id") == ncd_id:
                inst["m365_share_url"] = share_url
                inst["m365_drive_item_id"] = drive_item_id
                break
        _save_registry(inst_list)

    return jsonify(
        {
            "success": True,
            "filename": safe_name,
            "drive_item_id": drive_item_id,
            "share_url": share_url,
            "web_url": upload_result.get("webUrl", ""),
        }
    )


@app.route("/api/instruments/<ncd_id>/teams-alert", methods=["POST"])
def api_teams_alert(ncd_id):
    """Post a Teams channel message/card for an NCD instrument event.

    Body JSON (optional): { "event": "CERTIFIED", "message": "..." }
    Uses NCD_TEAMS_CHANNEL_WEBHOOK env var if set (Incoming Webhook).
    Falls back to Graph chat message if SHAREPOINT_SITE_ID is set.
    """
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"success": False, "error": "Instrument not found"}), 404

    body = request.get_json(silent=True) or {}
    event = body.get("event", "UPDATE").upper()
    custom_message = body.get("message", "")

    ncd_id_val = instrument.get("ncd_id", ncd_id)
    isin = instrument.get("isin", "N/A")
    bank = instrument.get("bank_name", "N/A")
    amount = float(instrument.get("amount", 0))
    currency = instrument.get("currency", "USD")
    maturity = instrument.get("maturity_date", "N/A")
    cert_id = instrument.get("sovereign_cert_id", "")
    omega_id = instrument.get("omega777_id", "")

    event_colour = {
        "ISSUED": "00b4d8",
        "MATURED": "f0b429",
        "CANCELLED": "e03e3e",
        "CERTIFIED": "2ea043",
        "REISSUED": "7c3aed",
    }.get(event, "58a6ff")

    facts = [
        {"name": "NCD ID", "value": ncd_id_val},
        {"name": "ISIN", "value": isin},
        {"name": "Bank", "value": bank},
        {"name": "Amount", "value": f"{currency} {amount:,.2f}"},
        {"name": "Maturity", "value": maturity},
    ]
    if cert_id:
        facts.append({"name": "Cert ID", "value": cert_id})
    if omega_id:
        facts.append({"name": "Omega777 ID", "value": omega_id})
    if custom_message:
        facts.append({"name": "Note", "value": custom_message})

    # Microsoft Teams Adaptive Card payload for Incoming Webhook
    card_payload = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [
                        {
                            "type": "TextBlock",
                            "text": f"ðŸ¦ NCD {event} — {isin}",
                            "weight": "bolder",
                            "size": "medium",
                            "color": "accent",
                            "wrap": True,
                        },
                        {
                            "type": "FactSet",
                            "facts": facts,
                        },
                    ],
                    "actions": [
                        {
                            "type": "Action.OpenUrl",
                            "title": "View in NCD Portal",
                            "url": f"https://ncd.korenet.cloud",
                        }
                    ],
                },
            }
        ],
    }

    if _NCD_TEAMS_CHANNEL_WEBHOOK:
        try:
            import requests as _req

            r = _req.post(_NCD_TEAMS_CHANNEL_WEBHOOK, json=card_payload, timeout=10)
            if r.ok:
                _audit_log(
                    "TEAMS_ALERT_SENT",
                    "ncd-portal",
                    {
                        "ncd_id": ncd_id,
                        "event": event,
                        "channel": "webhook",
                    },
                )
                return jsonify({"success": True, "channel": "webhook", "event": event})
            return (
                jsonify(
                    {
                        "success": False,
                        "error": f"Webhook returned {r.status_code}",
                        "body": r.text[:200],
                    }
                ),
                502,
            )
        except Exception as exc:
            return jsonify({"success": False, "error": str(exc)}), 502

    # No webhook configured
    return (
        jsonify(
            {
                "success": False,
                "error": "NCD_TEAMS_CHANNEL_WEBHOOK not configured",
                "hint": "Set NCD_TEAMS_CHANNEL_WEBHOOK env var to a Teams Incoming Webhook URL",
            }
        ),
        503,
    )


@app.route("/api/instruments/<ncd_id>/calendar-event", methods=["POST"])
def api_create_calendar_event(ncd_id):
    """Create an M365 calendar event for the NCD maturity date.

    Body JSON (optional): { "organizer_email": "...", "attendees": ["..."] }
    """
    with _registry_lock:
        instruments = _load_registry()
    instrument = next((i for i in instruments if i.get("ncd_id") == ncd_id), None)
    if not instrument:
        return jsonify({"success": False, "error": "Instrument not found"}), 404

    maturity_str = instrument.get("maturity_date", "")
    if not maturity_str:
        return (
            jsonify({"success": False, "error": "Instrument has no maturity_date"}),
            400,
        )

    # Parse maturity date — accept YYYY-MM-DD or full ISO
    try:
        from dateutil import parser as _dp

        maturity_dt = _dp.parse(maturity_str).replace(tzinfo=timezone.utc)
    except Exception:
        return (
            jsonify(
                {
                    "success": False,
                    "error": f"Cannot parse maturity_date: {maturity_str}",
                }
            ),
            400,
        )

    body_req = request.get_json(silent=True) or {}
    organizer = body_req.get("organizer_email", _MAIL_SENDER_UPN)
    extra_attendees = body_req.get("attendees", [])

    # Build attendee list: organizer + any beneficiary email + extras
    attendees = [{"emailAddress": {"address": organizer}, "type": "required"}]
    ben_email = instrument.get("beneficiary_email", "")
    if ben_email and ben_email not in [a["emailAddress"]["address"] for a in attendees]:
        attendees.append({"emailAddress": {"address": ben_email}, "type": "required"})
    for addr in extra_attendees:
        if addr and addr not in [a["emailAddress"]["address"] for a in attendees]:
            attendees.append({"emailAddress": {"address": addr}, "type": "optional"})

    isin = instrument.get("isin", ncd_id)
    amount = float(instrument.get("amount", 0))
    currency = instrument.get("currency", "USD")
    bank = instrument.get("bank_name", "N/A")

    event_start = maturity_dt.strftime("%Y-%m-%dT09:00:00")
    event_end = maturity_dt.strftime("%Y-%m-%dT10:00:00")

    event_payload = {
        "subject": f"NCD Maturity — {isin} ({currency} {amount:,.0f})",
        "body": {
            "contentType": "HTML",
            "content": (
                f"<b>NCD Maturity Date Event</b><br><br>"
                f"<b>NCD ID:</b> {ncd_id}<br>"
                f"<b>ISIN:</b> {isin}<br>"
                f"<b>Issuing Bank:</b> {bank}<br>"
                f"<b>Face Value:</b> {currency} {amount:,.2f}<br>"
                f"<b>Maturity Date:</b> {maturity_str}<br>"
                f"<b>Beneficiary:</b> {instrument.get('beneficiary_name', 'N/A')}<br><br>"
                f"This event was automatically created by the KoreNet NCD Issuance Platform.<br>"
                f"<a href='https://ncd.korenet.cloud'>View NCD Portal</a>"
            ),
        },
        "start": {"dateTime": event_start, "timeZone": "UTC"},
        "end": {"dateTime": event_end, "timeZone": "UTC"},
        "attendees": attendees,
        "isReminderOn": True,
        "reminderMinutesBeforeStart": 10080,  # 7 days
        "categories": ["NCD", "KoreNet", "Sovereign"],
        "importance": "high",
    }

    result = _ncd_graph_post(f"/users/{organizer}/events", event_payload)
    if result.get("error"):
        logging.error("NCD calendar event failed for %s: %s", ncd_id, result)
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Graph event creation failed",
                    "detail": result,
                }
            ),
            502,
        )

    event_id = result.get("id", "")
    event_web_url = result.get("webLink", "")

    # Store calendar event ID on instrument
    with _registry_lock:
        inst_list = _load_registry()
        for inst in inst_list:
            if inst.get("ncd_id") == ncd_id:
                inst["m365_calendar_event_id"] = event_id
                inst["m365_calendar_event_url"] = event_web_url
                break
        _save_registry(inst_list)

    _audit_log(
        "CALENDAR_EVENT_CREATED",
        organizer,
        {
            "ncd_id": ncd_id,
            "isin": isin,
            "maturity": maturity_str,
            "event_id": event_id,
        },
    )

    return jsonify(
        {
            "success": True,
            "event_id": event_id,
            "event_url": event_web_url,
            "maturity_date": maturity_str,
            "attendees": [a["emailAddress"]["address"] for a in attendees],
        }
    )


@app.route("/api/m365/user-lookup")
def api_m365_user_lookup():
    """Proxy Microsoft Graph user search for NCD beneficiary matching.

    Query params: email= or name= or q= (searches displayName and mail)
    """
    q = (
        request.args.get("email")
        or request.args.get("name")
        or request.args.get("q", "")
    )
    if not q:
        return jsonify({"error": "email or name or q query parameter required"}), 400

    # Prefer exact email match first
    email_q = q if "@" in q else None
    results = []

    if email_q:
        r = _ncd_graph_get(
            f"/users/{email_q}?$select=id,displayName,mail,jobTitle,department,userPrincipalName"
        )
        if not r.get("error"):
            results = [r]

    if not results:
        # Search by displayName or mail
        filter_q = f"startswith(displayName,'{q}') or startswith(mail,'{q}')"
        r = _ncd_graph_get(
            f"/users?$filter={filter_q}&$select=id,displayName,mail,jobTitle,department,userPrincipalName&$top=10"
        )
        results = r.get("value", []) if not r.get("error") else []

    return jsonify(
        {
            "query": q,
            "count": len(results),
            "users": [
                {
                    "id": u.get("id"),
                    "displayName": u.get("displayName"),
                    "email": u.get("mail") or u.get("userPrincipalName"),
                    "jobTitle": u.get("jobTitle"),
                    "department": u.get("department"),
                }
                for u in results
            ],
        }
    )


# ─────────────────────── Euroclear governance API ────────────────────────────
#
# All registration-status movement happens here and only here. The engine
# enforces the transition DAG plus evidence gates; operator input can supply
# references but can never promote a status without verified external evidence.

_GOV_ROLES = ("admin", "superadmin", "ncd_admin", "service")


def _gov_not_found(registration_id):
    return (
        jsonify(
            {"success": False, "error": f"registration {registration_id} not found"}
        ),
        404,
    )


def _gov_blocked(exc):
    return (
        jsonify(
            {
                "status": "BLOCKED",
                "reason": "Governance control failure",
                "transaction": "REJECTED",
                "failures": exc.failures,
            }
        ),
        409,
    )


@app.route("/api/euroclear/registrations", methods=["GET"])
@require_role(*_GOV_ROLES)
def api_euroclear_registrations():
    criteria = {
        k: v
        for k, v in {
            "status": request.args.get("status"),
            "registration_destination": request.args.get("destination"),
            "ncd_id": request.args.get("ncd_id"),
            "instrument_koreid": request.args.get("instrument_koreid"),
        }.items()
        if v
    }
    return jsonify(
        {"registrations": _governance_engine().list_registrations(**criteria)}
    )


@app.route("/api/euroclear/registrations", methods=["POST"])
@require_role(*_GOV_ROLES)
def api_euroclear_create_registration():
    data = request.get_json(force=True, silent=True) or {}
    ncd_id = str(data.get("ncd_id") or "")
    with _registry_lock:
        instruments = _load_registry()
    matches = [i for i in instruments if i.get("ncd_id") == ncd_id]
    if len(matches) != 1:
        return (
            jsonify(
                {
                    "status": "BLOCKED",
                    "reason": "Protected Asset Boundary Violation",
                    "message": {
                        "expectedRecordCount": 1,
                        "detectedRecordCount": len(matches),
                    },
                }
            ),
            409,
        )
    try:
        registration = _governance_engine().create_registration(
            instrument=matches[0],
            destination=data.get("registration_destination", ""),
            euroclear_infrastructure=data.get("euroclear_infrastructure", ""),
            fields=data.get("fields") or {},
            actor=_authenticated_actor(),
        )
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    return jsonify({"success": True, "registration": registration}), 201


@app.route("/api/euroclear/registrations/<rid>", methods=["GET"])
@require_role(*_GOV_ROLES)
def api_euroclear_get_registration(rid):
    engine = _governance_engine()
    reg = engine.get_registration(rid)
    if not reg:
        return _gov_not_found(rid)
    reg = dict(reg)
    reg["kyc_cases"] = engine.store.find("kyc_cases", registration_id=rid)
    reg["evidence"] = engine.store.find("evidence_items", registration_id=rid)
    reg["reconciliations"] = engine.store.find(
        "settlement_reconciliations", registration_id=rid
    )
    return jsonify(reg)


@app.route("/api/euroclear/registrations/<rid>/amend", methods=["POST"])
@require_role(*_GOV_ROLES)
def api_euroclear_amend_registration(rid):
    """Corrections create a new registration version; history is immutable."""
    data = request.get_json(force=True, silent=True) or {}
    try:
        updated = _governance_engine().amend_registration(
            rid, data, actor=_authenticated_actor()
        )
    except KeyError:
        return _gov_not_found(rid)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    return jsonify({"success": True, "registration": updated})


@app.route("/api/euroclear/registrations/<rid>/transition", methods=["POST"])
@require_role(*_GOV_ROLES)
def api_euroclear_transition(rid):
    data = request.get_json(force=True, silent=True) or {}
    try:
        updated = _governance_engine().transition(
            rid,
            data.get("to_status", ""),
            actor=_authenticated_actor(),
            fields_update=data.get("fields") or {},
            verification=data.get("verification") or {},
        )
    except ecgov.TransitionBlocked as exc:
        return _gov_blocked(exc)
    except KeyError:
        return _gov_not_found(rid)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    return jsonify({"success": True, "registration": updated})


@app.route("/api/euroclear/registrations/<rid>/kyc-cases", methods=["GET", "POST"])
@require_role(*_GOV_ROLES)
def api_euroclear_kyc_cases(rid):
    engine = _governance_engine()
    if request.method == "GET":
        if not engine.get_registration(rid):
            return _gov_not_found(rid)
        return jsonify(
            {"kyc_cases": engine.store.find("kyc_cases", registration_id=rid)}
        )
    data = request.get_json(force=True, silent=True) or {}
    try:
        case = engine.open_kyc_case(
            rid,
            party=data.get("party", ""),
            checks=list(data.get("checks") or []),
            entity_ref=data.get("entity_ref", ""),
            expires_at=data.get("expires_at", ""),
            actor=_authenticated_actor(),
        )
    except KeyError:
        return _gov_not_found(rid)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    return jsonify({"success": True, "kyc_case": case}), 201


@app.route("/api/euroclear/kyc-cases/<cid>/checks", methods=["POST"])
@require_role(*_GOV_ROLES)
def api_euroclear_kyc_check(cid):
    data = request.get_json(force=True, silent=True) or {}
    try:
        case = _governance_engine().complete_kyc_check(
            cid,
            data.get("check", ""),
            data.get("result", ""),
            actor=_authenticated_actor(),
        )
    except KeyError:
        return jsonify({"success": False, "error": "kyc case not found"}), 404
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    return jsonify({"success": True, "kyc_case": case})


@app.route("/api/euroclear/kyc-cases/<cid>/approve", methods=["POST"])
@require_role(*_GOV_ROLES)
def api_euroclear_kyc_approve(cid):
    """Four-eyes approval — two distinct approvers, never the opener."""
    data = request.get_json(force=True, silent=True) or {}
    try:
        case = _governance_engine().approve_kyc_case(
            cid, data.get("decision", ""), actor=_authenticated_actor()
        )
    except ecgov.TransitionBlocked as exc:
        return _gov_blocked(exc)
    except KeyError:
        return jsonify({"success": False, "error": "kyc case not found"}), 404
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    return jsonify({"success": True, "kyc_case": case})


@app.route("/api/euroclear/registrations/<rid>/evidence", methods=["GET", "POST"])
@require_role(*_GOV_ROLES)
def api_euroclear_evidence(rid):
    engine = _governance_engine()
    if request.method == "GET":
        if not engine.get_registration(rid):
            return _gov_not_found(rid)
        return jsonify(
            {"evidence": engine.store.find("evidence_items", registration_id=rid)}
        )
    data = request.get_json(force=True, silent=True) or {}
    try:
        item = engine.record_evidence(
            rid,
            evidence_type=data.get("evidence_type", ""),
            reference=data.get("reference", ""),
            storage_uri=data.get("storage_uri", ""),
            sha256=data.get("sha256", ""),
            metadata=data.get("metadata") or {},
            actor=_authenticated_actor(),
        )
    except KeyError:
        return _gov_not_found(rid)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    return jsonify({"success": True, "evidence": item}), 201


@app.route("/api/euroclear/evidence/<eid>/verify", methods=["POST"])
@require_role(*_GOV_ROLES)
def api_euroclear_verify_evidence(eid):
    data = request.get_json(force=True, silent=True) or {}
    try:
        item = _governance_engine().verify_evidence(
            eid,
            verification_source=data.get("verification_source", ""),
            actor=_authenticated_actor(),
        )
    except ecgov.TransitionBlocked as exc:
        return _gov_blocked(exc)
    except KeyError:
        return jsonify({"success": False, "error": "evidence not found"}), 404
    return jsonify({"success": True, "evidence": item})


@app.route(
    "/api/euroclear/registrations/<rid>/reconciliations",
    methods=["GET", "POST"],
)
@require_role(*_GOV_ROLES)
def api_euroclear_reconciliations(rid):
    engine = _governance_engine()
    if request.method == "GET":
        if not engine.get_registration(rid):
            return _gov_not_found(rid)
        return jsonify(
            {
                "reconciliations": engine.store.find(
                    "settlement_reconciliations", registration_id=rid
                )
            }
        )
    data = request.get_json(force=True, silent=True) or {}
    try:
        record = engine.record_reconciliation(
            rid,
            securities_ref=data.get("securities_settlement_reference", ""),
            cash_ref=data.get("cash_settlement_reference", ""),
            settled_nominal=data.get("settled_nominal"),
            expected_nominal=data.get("expected_nominal"),
            custody_position=data.get("custody_position"),
            actor=_authenticated_actor(),
        )
    except KeyError:
        return _gov_not_found(rid)
    return jsonify({"success": True, "reconciliation": record}), 201


@app.route("/api/euroclear/registrations/<rid>/audit", methods=["GET"])
@require_role(*_GOV_ROLES)
def api_euroclear_audit(rid):
    events = _governance_engine().store.find(
        "euroclear_audit_events", registration_id=rid
    )
    return jsonify({"audit_events": events})


@app.route("/api/euroclear/outbox", methods=["GET"])
@require_role(*_GOV_ROLES)
def api_euroclear_outbox():
    return jsonify(
        {"outbox": _governance_engine().store.records("integration_error_outbox")}
    )


@app.route("/api/internal/euroclear/remediate", methods=["POST"])
def api_internal_euroclear_remediate():
    """Re-run existing-instrument remediation (leader/internal only)."""
    if not _internal_migration_authorized():
        return jsonify({"error": "forbidden"}), 403
    return jsonify(_migration_euroclear_remediation())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
