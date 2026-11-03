"""
KoreNation Sovereign Bundle Verifier v7.7.7
============================================
Re-hashes every PDF in the sovereign bundle from disk, compares SHA-256 and
LICK document hashes against the notarisation_apostille_register.json, then
generates a signed Verification Report PDF (document #11 in the chain).

Run:
    cd Scripts/sovereignty_proof
    $env:KORE_LICK_HMAC_KEY = "<retrieve-from-koreconfigsa-keyvault>"
    python verify_bundle.py
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple
import uuid

# ── ReportLab ─────────────────────────────────────────────────────────────────
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ── Local ──────────────────────────────────────────────────────────────────────
_SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_SCRIPT_DIR))
from lick_signer import lick_document_hash, lick_sign  # noqa: E402

# ── Paths ──────────────────────────────────────────────────────────────────────
_ASSETS_ROOT = _SCRIPT_DIR.parent.parent / "assets"
KORELATION_LOGO = str(_ASSETS_ROOT / "branding" / "korelation_logo.png")
KORENATION_CREST = str(_ASSETS_ROOT / "branding" / "korenation_crest.png")
KORENATION_SEAL = str(_ASSETS_ROOT / "branding" / "korenation_seal.png")

_OUT_DIR = _SCRIPT_DIR / "sovereignty_proof_output"
_CERT_DIR = _OUT_DIR / "certificates"
_MANIFEST_PATH = _OUT_DIR / "sovereignty_proof_manifest.json"
_REGISTER_PATH = _CERT_DIR / "notarisation_apostille_register.json"

# ── Brand colours ──────────────────────────────────────────────────────────────
_NAVY = colors.HexColor("#003366")
_GOLD = colors.HexColor("#C9A227")
_NAVY_LIGHT = colors.HexColor("#1a3a6b")
_GREY_BG = colors.HexColor("#f5f5f5")
_PASS_GREEN = colors.HexColor("#1a7a3e")
_FAIL_RED = colors.HexColor("#c0392b")
_WARN_ORANGE = colors.HexColor("#d97706")

# ── Entity constants ───────────────────────────────────────────────────────────
KORENET_ENTITY = "Kore Collective (Pty) Ltd"
KORENET_SYSTEM = "KoreNation Omega Ultra v7.7.7"
KORENET_REG = "Registration No. 2020/118214/07 — Republic of South Africa"
KORENET_AUTHORITY = "KoreNation Sovereign Authority"

# ──────────────────────────────────────────────────────────────────────────────
# Hashing helpers
# ──────────────────────────────────────────────────────────────────────────────

def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _lick_file(path: Path) -> str:
    with open(path, "rb") as f:
        return lick_document_hash(f.read())


# ──────────────────────────────────────────────────────────────────────────────
# Canvas callbacks (branding)
# ──────────────────────────────────────────────────────────────────────────────

def _seal_watermark(canvas, doc):
    """Faded seal watermark centred on every page."""
    try:
        img = ImageReader(KORENATION_SEAL)
        canvas.saveState()
        canvas.setFillAlpha(0.06)
        w = 14 * cm
        x = (A4[0] - w) / 2
        y = (A4[1] - w) / 2
        canvas.drawImage(img, x, y, width=w, height=w, mask="auto")
        canvas.restoreState()
    except Exception:
        pass


def _header_footer(cert_id: str):
    def _draw(canvas, doc):
        _seal_watermark(canvas, doc)
        canvas.saveState()
        page_w, page_h = A4

        # ── Top bar ──────────────────────────────────────────────────────────
        canvas.setFillColor(_NAVY)
        canvas.rect(0, page_h - 1.4 * cm, page_w, 1.4 * cm, fill=1, stroke=0)
        canvas.setFillColor(_GOLD)
        canvas.rect(0, page_h - 1.55 * cm, page_w, 0.15 * cm, fill=1, stroke=0)

        canvas.setFont("Helvetica-Bold", 7.5)
        canvas.setFillColor(colors.white)
        canvas.drawString(1 * cm, page_h - 0.9 * cm, KORENET_ENTITY.upper())
        canvas.setFont("Helvetica", 6.5)
        canvas.drawRightString(
            page_w - 1 * cm,
            page_h - 0.9 * cm,
            f"Verification ID: {cert_id}",
        )

        # ── Bottom bar ───────────────────────────────────────────────────────
        canvas.setFillColor(_NAVY)
        canvas.rect(0, 0, page_w, 1.2 * cm, fill=1, stroke=0)
        canvas.setFillColor(_GOLD)
        canvas.rect(0, 1.2 * cm, page_w, 0.12 * cm, fill=1, stroke=0)

        canvas.setFont("Helvetica", 6)
        canvas.setFillColor(colors.white)
        canvas.drawString(1 * cm, 0.42 * cm, KORENET_SYSTEM)
        canvas.drawCentredString(
            page_w / 2, 0.42 * cm,
            "SOVEREIGN BUNDLE VERIFICATION REPORT — FOR OFFICIAL USE ONLY",
        )
        canvas.drawRightString(
            page_w - 1 * cm,
            0.42 * cm,
            f"Page {doc.page}",
        )
        canvas.restoreState()
    return _draw


# ──────────────────────────────────────────────────────────────────────────────
# Paragraph styles
# ──────────────────────────────────────────────────────────────────────────────

def _styles() -> Dict[str, ParagraphStyle]:
    return {
        "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=16,
                             textColor=_NAVY, spaceAfter=6, leading=20),
        "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11,
                             textColor=_NAVY, spaceBefore=8, spaceAfter=4, leading=14),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=8.5,
                               leading=12, spaceAfter=4),
        "small": ParagraphStyle("small", fontName="Helvetica", fontSize=7,
                                leading=10, textColor=colors.HexColor("#555555")),
        "mono": ParagraphStyle("mono", fontName="Courier", fontSize=7,
                               leading=10, textColor=colors.HexColor("#333333")),
        "gold": ParagraphStyle("gold", fontName="Helvetica-Bold", fontSize=8.5,
                               textColor=_GOLD, leading=12),
        "verdict_pass": ParagraphStyle("vp", fontName="Helvetica-Bold", fontSize=22,
                                       textColor=_PASS_GREEN, alignment=1),
        "verdict_fail": ParagraphStyle("vf", fontName="Helvetica-Bold", fontSize=22,
                                       textColor=_FAIL_RED, alignment=1),
        "centre": ParagraphStyle("centre", fontName="Helvetica", fontSize=8.5,
                                 alignment=1, leading=12),
        "centre_bold": ParagraphStyle("cb", fontName="Helvetica-Bold", fontSize=9,
                                      alignment=1, leading=13, textColor=_NAVY),
    }


# ──────────────────────────────────────────────────────────────────────────────
# Letterhead
# ──────────────────────────────────────────────────────────────────────────────

def _letterhead(S: Dict[str, ParagraphStyle]) -> List:
    items: List = []
    logo_row = []
    for img_path, w_cm in [(KORENATION_CREST, 2.8), (KORENATION_SEAL, 2.8)]:
        try:
            logo_row.append(Image(img_path, width=w_cm * cm, height=w_cm * cm))
        except Exception:
            logo_row.append(Paragraph("", S["body"]))

    title_cell = [
        Paragraph(KORENET_ENTITY.upper(), ParagraphStyle(
            "lh_title", fontName="Helvetica-Bold", fontSize=14,
            textColor=_NAVY, alignment=1, leading=18)),
        Paragraph(KORENET_REG, ParagraphStyle(
            "lh_reg", fontName="Helvetica", fontSize=7.5,
            textColor=colors.HexColor("#555555"), alignment=1, leading=10)),
        Paragraph("SOVEREIGN BUNDLE VERIFICATION REPORT", ParagraphStyle(
            "lh_sub", fontName="Helvetica-Bold", fontSize=10,
            textColor=_GOLD, alignment=1, leading=13, spaceBefore=4)),
    ]

    try:
        logo_img = Image(KORELATION_LOGO, width=3.2 * cm, height=2.4 * cm)
    except Exception:
        logo_img = Paragraph("", S["body"])

    t = Table(
        [[logo_row[0], title_cell, logo_row[1] if len(logo_row) > 1 else ""]],
        colWidths=[3.2 * cm, None, 3.2 * cm],
    )
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, 0), "LEFT"),
        ("ALIGN", (1, 0), (1, 0), "CENTRE"),
        ("ALIGN", (2, 0), (2, 0), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    items.append(t)
    items.append(HRFlowable(width="100%", thickness=2, color=_GOLD, spaceAfter=8))
    return items


# ──────────────────────────────────────────────────────────────────────────────
# Verification logic
# ──────────────────────────────────────────────────────────────────────────────

CheckResult = Dict[str, Any]  # {label, doc_type, filename, sha256_ok, lick_ok, status, notes}


def _check_file(label: str, doc_type: str, filename: str, stored_path: str,
                stored_sha256: str, stored_lick: str) -> CheckResult:
    path = Path(stored_path)
    result: CheckResult = {
        "label": label,
        "doc_type": doc_type,
        "filename": filename,
        "path": str(path),
        "stored_sha256": stored_sha256,
        "stored_lick": stored_lick,
        "sha256_ok": False,
        "lick_ok": False,
        "file_found": False,
        "actual_sha256": None,
        "actual_lick": None,
        "status": "FAIL",
        "notes": [],
    }
    if not path.exists():
        result["notes"].append("FILE NOT FOUND on disk")
        return result

    result["file_found"] = True
    actual_sha = _sha256_file(path)
    result["actual_sha256"] = actual_sha
    result["sha256_ok"] = (actual_sha == stored_sha256)
    if not result["sha256_ok"]:
        result["notes"].append("SHA-256 MISMATCH")

    actual_lick = _lick_file(path)
    result["actual_lick"] = actual_lick
    result["lick_ok"] = (actual_lick == stored_lick)
    if not result["lick_ok"]:
        result["notes"].append("LICK hash MISMATCH")

    if result["sha256_ok"] and result["lick_ok"]:
        result["status"] = "PASS"
    return result


def _collect_checks(register: Dict, manifest: Dict) -> List[CheckResult]:
    checks: List[CheckResult] = []

    # ── 1. Sovereignty proof PDFs (from manifest) ─────────────────────────────
    proof_labels = {
        "compliance_attestation": "Compliance Attestation",
        "self_sovereign_declaration": "Self-Sovereign Declaration",
        "technical_sovereignty_audit": "Technical Sovereignty Audit",
    }
    for doc_key, doc_entry in manifest.get("documents", {}).items():
        # manifest paths are relative to _SCRIPT_DIR
        rel_path = doc_entry["path"]
        abs_path = (_SCRIPT_DIR / rel_path).resolve()
        fname = abs_path.name
        nice = proof_labels.get(doc_key, doc_key.replace("_", " ").title())
        checks.append(_check_file(
            label=nice,
            doc_type="Sovereignty Proof",
            filename=fname,
            stored_path=str(abs_path),
            stored_sha256=doc_entry["sha256"],
            stored_lick=doc_entry["lick_hash"],
        ))

    # ── 2. Notarisation & Apostille certificates ──────────────────────────────
    doc_nice = {
        "compliance_attestation": "Compliance Attestation",
        "self_sovereign_declaration": "Self-Sovereign Declaration",
        "technical_sovereignty_audit": "Technical Sovereignty Audit",
    }
    for doc_key, doc_certs in register.get("certificates", {}).items():
        nice = doc_nice.get(doc_key, doc_key.replace("_", " ").title())
        for cert_type in ("notarisation", "apostille"):
            cert = doc_certs.get(cert_type, {})
            if not cert:
                continue
            checks.append(_check_file(
                label=f"{nice}",
                doc_type=cert_type.title() + " Certificate",
                filename=cert["filename"],
                stored_path=cert["path"],
                stored_sha256=cert["sha256"],
                stored_lick=cert["lick_hash"],
            ))

    # ── 3. Bundle cover ───────────────────────────────────────────────────────
    bc = register.get("bundle_cover", {})
    if bc:
        checks.append(_check_file(
            label="Sovereign Bundle Cover",
            doc_type="Bundle Cover",
            filename=bc["filename"],
            stored_path=bc["path"],
            stored_sha256=bc["sha256"],
            stored_lick=bc["lick_hash"],
        ))

    return checks


# ──────────────────────────────────────────────────────────────────────────────
# PDF report builder
# ──────────────────────────────────────────────────────────────────────────────

DOC_TYPE_ORDER = [
    "Sovereignty Proof",
    "Notarisation Certificate",
    "Apostille Certificate",
    "Bundle Cover",
]


def _type_seq(doc_type: str) -> int:
    try:
        return DOC_TYPE_ORDER.index(doc_type)
    except ValueError:
        return 99


def _verdict_box(all_pass: bool, n_pass: int, n_fail: int,
                 S: Dict[str, ParagraphStyle], cert_id: str, ts: str) -> List:
    verdict_text = "ALL DOCUMENTS VERIFIED — PASS" if all_pass else f"VERIFICATION FAILED — {n_fail} ISSUE(S) DETECTED"
    verdict_style = S["verdict_pass"] if all_pass else S["verdict_fail"]
    verdict_colour = _PASS_GREEN if all_pass else _FAIL_RED

    box_data = [
        [Paragraph(verdict_text, verdict_style)],
        [Paragraph(
            f"Verified: {n_pass} of {n_pass + n_fail} documents &nbsp;|&nbsp; "
            f"Verification ID: {cert_id} &nbsp;|&nbsp; {ts}",
            ParagraphStyle("vb_sub", fontName="Helvetica", fontSize=8,
                           textColor=colors.white, alignment=1))],
    ]
    box = Table(box_data, colWidths=["100%"])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), verdict_colour),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("ROUNDEDCORNERS", [6, 6, 6, 6]),
    ]))
    return [box, Spacer(1, 10)]


def _result_table(checks: List[CheckResult], S: Dict[str, ParagraphStyle]) -> List:
    header_style = ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=7.5,
                                  textColor=colors.white, alignment=1, leading=10)
    cell_style = ParagraphStyle("td", fontName="Helvetica", fontSize=7,
                                textColor=colors.HexColor("#111111"), leading=9)
    mono_style = ParagraphStyle("tdm", fontName="Courier", fontSize=5.8,
                                textColor=colors.HexColor("#333333"), leading=8)
    pass_style = ParagraphStyle("pass", fontName="Helvetica-Bold", fontSize=8,
                                textColor=_PASS_GREEN, alignment=1, leading=10)
    fail_style = ParagraphStyle("fail", fontName="Helvetica-Bold", fontSize=8,
                                textColor=_FAIL_RED, alignment=1, leading=10)
    warn_style = ParagraphStyle("warn", fontName="Helvetica-Bold", fontSize=7,
                                textColor=_WARN_ORANGE, alignment=1, leading=9)

    # Sort by type order then filename
    sorted_checks = sorted(checks, key=lambda c: (_type_seq(c["doc_type"]), c["filename"]))

    col_widths = [4.2 * cm, 3.2 * cm, 1.5 * cm, 1.5 * cm, 1.8 * cm]
    rows = [[
        Paragraph("Document", header_style),
        Paragraph("Type", header_style),
        Paragraph("SHA-256", header_style),
        Paragraph("LICK", header_style),
        Paragraph("Status", header_style),
    ]]
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), _NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _GREY_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#dddddd")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (2, 0), (4, -1), "CENTRE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]

    for i, c in enumerate(sorted_checks):
        row_idx = i + 1

        sha_ok = c["sha256_ok"]
        lick_ok = c["lick_ok"]
        found = c["file_found"]

        # Filename cell (truncated + type label)
        fname_short = c["filename"]
        if len(fname_short) > 52:
            fname_short = fname_short[:24] + "…" + fname_short[-24:]
        name_cell = [
            Paragraph(fname_short, mono_style),
            Paragraph(c["label"], ParagraphStyle(
                "tdl", fontName="Helvetica", fontSize=6.5,
                textColor=colors.HexColor("#444444"), leading=8)),
        ]

        if not found:
            sha_cell = Paragraph("—", warn_style)
            lick_cell = Paragraph("—", warn_style)
            status_cell = Paragraph("MISSING", fail_style)
            style_cmds.append(("BACKGROUND", (4, row_idx), (4, row_idx),
                               colors.HexColor("#fdecea")))
        else:
            sha_cell = Paragraph("✓ MATCH" if sha_ok else "✗ FAIL",
                                 pass_style if sha_ok else fail_style)
            lick_cell = Paragraph("✓ MATCH" if lick_ok else "✗ FAIL",
                                  pass_style if lick_ok else fail_style)
            if sha_ok and lick_ok:
                status_cell = Paragraph("✓ PASS", pass_style)
                style_cmds.append(("BACKGROUND", (4, row_idx), (4, row_idx),
                                   colors.HexColor("#e8f5e9")))
            else:
                status_cell = Paragraph("✗ FAIL", fail_style)
                style_cmds.append(("BACKGROUND", (4, row_idx), (4, row_idx),
                                   colors.HexColor("#fdecea")))

        rows.append([name_cell, Paragraph(c["doc_type"], cell_style),
                     sha_cell, lick_cell, status_cell])

    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle(style_cmds))
    return [t, Spacer(1, 8)]


def _hash_detail_table(checks: List[CheckResult], S: Dict[str, ParagraphStyle]) -> List:
    """Full hash detail for auditors — one row per document."""
    header_style = ParagraphStyle("th2", fontName="Helvetica-Bold", fontSize=7,
                                  textColor=colors.white, alignment=1, leading=9)
    mono_s = ParagraphStyle("tdm2", fontName="Courier", fontSize=5.5,
                            leading=7.5, textColor=colors.HexColor("#222222"))
    ok_s = ParagraphStyle("ok", fontName="Courier", fontSize=5.5,
                          leading=7.5, textColor=_PASS_GREEN)
    fail_s = ParagraphStyle("fl", fontName="Courier", fontSize=5.5,
                            leading=7.5, textColor=_FAIL_RED)
    na_s = ParagraphStyle("na", fontName="Courier", fontSize=5.5,
                          leading=7.5, textColor=_WARN_ORANGE)

    sorted_checks = sorted(checks, key=lambda c: (_type_seq(c["doc_type"]), c["filename"]))

    col_widths = [3.0 * cm, 2.4 * cm, 6.9 * cm]
    rows = [[
        Paragraph("Document ID", header_style),
        Paragraph("Hash Type", header_style),
        Paragraph("Computed Value (verified against register)", header_style),
    ]]
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), _NAVY_LIGHT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fafafa")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#e0e0e0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]

    for c in sorted_checks:
        # Extract cert ID from filename (part after last underscore minus .pdf)
        parts = c["filename"].replace(".pdf", "").rsplit("_", 1)
        doc_id = parts[-1] if len(parts) > 1 else c["filename"][:18]

        if not c["file_found"]:
            rows.append([
                Paragraph(doc_id, mono_s),
                Paragraph("SHA-256", mono_s),
                Paragraph("FILE NOT FOUND — cannot compute", na_s),
            ])
            rows.append([
                Paragraph("", mono_s),
                Paragraph("LICK", mono_s),
                Paragraph("FILE NOT FOUND — cannot compute", na_s),
            ])
        else:
            s = ok_s if c["sha256_ok"] else fail_s
            rows.append([
                Paragraph(doc_id, mono_s),
                Paragraph("SHA-256", mono_s),
                Paragraph(c["actual_sha256"] or "—", s),
            ])
            s2 = ok_s if c["lick_ok"] else fail_s
            rows.append([
                Paragraph("", mono_s),
                Paragraph("LICK-v7", mono_s),
                Paragraph(c["actual_lick"] or "—", s2),
            ])

    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle(style_cmds))
    return [t, Spacer(1, 6)]


# ──────────────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────────────

def generate_verification_report() -> None:
    print("[KoreNation] Starting sovereign bundle verification…")

    # Load register and manifest
    if not _REGISTER_PATH.exists():
        print(f"[ERROR] Register not found: {_REGISTER_PATH}")
        sys.exit(1)
    if not _MANIFEST_PATH.exists():
        print(f"[ERROR] Manifest not found: {_MANIFEST_PATH}")
        sys.exit(1)

    with open(_REGISTER_PATH, "r", encoding="utf-8") as f:
        register = json.load(f)
    with open(_MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    # Run all checks
    checks = _collect_checks(register, manifest)
    n_pass = sum(1 for c in checks if c["status"] == "PASS")
    n_fail = sum(1 for c in checks if c["status"] != "PASS")
    all_pass = n_fail == 0
    overall = "PASS" if all_pass else "FAIL"

    ts_now = datetime.now(timezone.utc)
    ts_str = ts_now.strftime("%Y%m%d%H%M%S")
    uid = uuid.uuid4().hex[:8].upper()
    cert_id = f"KNBV-{ts_str}-{uid}"
    ts_display = ts_now.strftime("%Y-%m-%d %H:%M:%S UTC")

    print(f"[KoreNation] Checked {len(checks)} documents: {n_pass} PASS / {n_fail} FAIL")
    print(f"[KoreNation] Verification ID: {cert_id}  Overall: {overall}")

    # ── Build PDF ──────────────────────────────────────────────────────────────
    out_path = _OUT_DIR / f"KoreNation_Bundle_Verification_{cert_id}.pdf"
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.2 * cm,
        bottomMargin=2.0 * cm,
    )

    S = _styles()
    hf = _header_footer(cert_id)
    story = []

    # ── Letterhead ─────────────────────────────────────────────────────────────
    story += _letterhead(S)
    story.append(Spacer(1, 6))

    # ── Cert meta table ───────────────────────────────────────────────────────
    meta_rows = [
        ["Verification Report ID", cert_id],
        ["Issued By", KORENET_AUTHORITY],
        ["Issued At", ts_display],
        ["System", KORENET_SYSTEM],
        ["Source Register", _REGISTER_PATH.name],
        ["Source Manifest", _MANIFEST_PATH.name],
        ["Bundle ID", register.get("bundle_cover", {}).get("bundle_id", "—")],
        ["Documents Checked", str(len(checks))],
        ["Overall Verdict", overall],
    ]
    kv_style = ParagraphStyle("kv", fontName="Helvetica", fontSize=8, leading=11)
    kv_bold = ParagraphStyle("kvb", fontName="Helvetica-Bold", fontSize=8,
                             textColor=colors.white, leading=11)
    meta_data = [[Paragraph(k, kv_bold), Paragraph(v, kv_style)] for k, v in meta_rows]
    meta_t = Table(meta_data, colWidths=[5 * cm, None])
    meta_style_cmds = [
        ("BACKGROUND", (0, 0), (0, -1), _NAVY),
        ("BACKGROUND", (1, 0), (1, -1), colors.white),
        ("ROWBACKGROUNDS", (1, 0), (1, -1), [colors.white, _GREY_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    # Highlight verdict row
    verdict_row = len(meta_rows) - 1
    if all_pass:
        meta_style_cmds.append(("BACKGROUND", (1, verdict_row), (1, verdict_row),
                                colors.HexColor("#e8f5e9")))
        meta_style_cmds.append(("TEXTCOLOR", (1, verdict_row), (1, verdict_row), _PASS_GREEN))
    else:
        meta_style_cmds.append(("BACKGROUND", (1, verdict_row), (1, verdict_row),
                                colors.HexColor("#fdecea")))
        meta_style_cmds.append(("TEXTCOLOR", (1, verdict_row), (1, verdict_row), _FAIL_RED))
    meta_t.setStyle(TableStyle(meta_style_cmds))
    story.append(meta_t)
    story.append(Spacer(1, 10))

    # ── Verdict banner ─────────────────────────────────────────────────────────
    story += _verdict_box(all_pass, n_pass, n_fail, S, cert_id, ts_display)
    story.append(Spacer(1, 6))

    # ── Verification summary table ─────────────────────────────────────────────
    story.append(KeepTogether([
        Paragraph("Document Verification Summary", S["h2"]),
        HRFlowable(width="100%", thickness=1, color=_GOLD, spaceAfter=6),
        Paragraph(
            "Each document in the sovereign bundle was independently re-hashed from disk. "
            "SHA-256 and LICK HMAC-SHA256 digests are compared against values recorded "
            "in the notarisation–apostille register at time of issuance.",
            S["body"],
        ),
        Spacer(1, 6),
    ]))
    story += _result_table(checks, S)

    # ── Full hash detail ───────────────────────────────────────────────────────
    story.append(KeepTogether([
        Paragraph("Full Hash Audit Detail", S["h2"]),
        HRFlowable(width="100%", thickness=1, color=_GOLD, spaceAfter=6),
        Paragraph(
            "Complete computed digest values for independent forensic verification. "
            "Values in green matched the register; red indicates deviation.",
            S["body"],
        ),
        Spacer(1, 6),
    ]))
    story += _hash_detail_table(checks, S)

    # ── LICK chain attestations ────────────────────────────────────────────────
    story.append(KeepTogether([
        Paragraph("LICK Chain Attestations (On Record)", S["h2"]),
        HRFlowable(width="100%", thickness=1, color=_GOLD, spaceAfter=6),
        Paragraph(
            "The following LICK HMAC-SHA256 attestations are recorded in the register "
            "and were produced at issuance. The register-level attestation covers the "
            "full certificates block and bundle cover entry.",
            S["body"],
        ),
        Spacer(1, 4),
    ]))

    reg_attest = register.get("lick_attestation", {})
    attest_rows = [
        ["Register Signature (base64)", reg_attest.get("signature", "—")],
        ["Register Digest (SHA-256)", reg_attest.get("digest", "—")],
        ["Register Signed At", reg_attest.get("signed_at", "—")],
        ["Sign Method", reg_attest.get("sign_method", "—")],
    ]
    attest_data = [[Paragraph(k, kv_bold), Paragraph(v, ParagraphStyle(
        "am", fontName="Courier", fontSize=7, leading=10))] for k, v in attest_rows]
    attest_t = Table(attest_data, colWidths=[5 * cm, None])
    attest_t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), _NAVY_LIGHT),
        ("ROWBACKGROUNDS", (1, 0), (1, -1), [colors.white, _GREY_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(attest_t)
    story.append(Spacer(1, 10))

    # ── Signatory block ────────────────────────────────────────────────────────
    story.append(KeepTogether([
        Paragraph("Verification Authority", S["h2"]),
        HRFlowable(width="100%", thickness=1, color=_GOLD, spaceAfter=8),
    ]))
    sig_rows = [
        ["BW Maiden", "Governor", "Kore Collective (Pty) Ltd"],
        ["KoreNation Compliance Bureau", "Digital Verification Authority", KORENET_AUTHORITY],
        ["Automated Integrity Engine", "Hash Verifier", KORENET_SYSTEM],
    ]
    sn_s = ParagraphStyle("sn", fontName="Helvetica-Bold", fontSize=8,
                          textColor=_NAVY, leading=11)
    sr_s = ParagraphStyle("sr", fontName="Helvetica", fontSize=7,
                          textColor=colors.HexColor("#555555"), leading=10)
    sig_data = []
    for name, role, org in sig_rows:
        sig_data.append([
            Table([[Paragraph(name, sn_s)], [HRFlowable(width="100%", thickness=0.5,
                   color=_NAVY, spaceAfter=2)], [Paragraph(f"{role}", sr_s)],
                   [Paragraph(org, sr_s)]],
                  colWidths=["100%"]),
        ])

    # Lay them out in a 3-column row
    sig_cols = [
        Table([[Paragraph(name, sn_s)], [HRFlowable(width="100%", thickness=0.5,
               color=_NAVY, spaceAfter=2)], [Paragraph(role, sr_s)],
               [Paragraph(org, sr_s)]], colWidths=["100%"])
        for name, role, org in sig_rows
    ]
    sig_table = Table([sig_cols], colWidths=[None, None, None])
    sig_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("BOX", (0, 0), (0, 0), 0.5, colors.HexColor("#cccccc")),
        ("BOX", (1, 0), (1, 0), 0.5, colors.HexColor("#cccccc")),
        ("BOX", (2, 0), (2, 0), 0.5, colors.HexColor("#cccccc")),
        ("BACKGROUND", (0, 0), (-1, -1), _GREY_BG),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 8))

    # ── Footer disclaimer ──────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=1, color=_NAVY, spaceAfter=6))
    story.append(Paragraph(
        f"This Verification Report was generated automatically by {KORENET_SYSTEM} on "
        f"{ts_display}. It constitutes a formal cryptographic integrity attestation under "
        f"the KoreNation Sovereign Authority framework. Hash verification uses LICK "
        f"HMAC-SHA256 v7 keyed protocol. This document is self-evidencing and does not "
        f"require external notarisation.",
        S["small"],
    ))

    # ── Build PDF ──────────────────────────────────────────────────────────────
    doc.build(story, onFirstPage=hf, onLaterPages=hf)
    print(f"[KoreNation] Verification Report PDF written → {out_path.name}")

    # ── LICK-sign the report PDF ───────────────────────────────────────────────
    with open(out_path, "rb") as f:
        pdf_bytes = f.read()
    pdf_sha256 = hashlib.sha256(pdf_bytes).hexdigest()
    pdf_lick = lick_document_hash(pdf_bytes)
    print(f"[KoreNation] Report SHA-256 : {pdf_sha256}")
    print(f"[KoreNation] Report LICK    : {pdf_lick}")

    report_payload = {
        "cert_id": cert_id,
        "filename": out_path.name,
        "issued_at": ts_now.isoformat(),
        "overall": overall,
        "n_checked": len(checks),
        "n_pass": n_pass,
        "n_fail": n_fail,
        "sha256": pdf_sha256,
        "lick_hash": pdf_lick,
        "checks": [
            {
                "filename": c["filename"],
                "doc_type": c["doc_type"],
                "label": c["label"],
                "file_found": c["file_found"],
                "sha256_ok": c["sha256_ok"],
                "lick_ok": c["lick_ok"],
                "status": c["status"],
                "actual_sha256": c["actual_sha256"],
                "actual_lick": c["actual_lick"],
                "notes": c["notes"],
            }
            for c in checks
        ],
    }
    lick_attest = lick_sign(report_payload)
    report_payload["lick_attestation"] = lick_attest

    # Write verification JSON
    report_json_path = _OUT_DIR / f"KoreNation_Bundle_Verification_{cert_id}.json"
    with open(report_json_path, "w", encoding="utf-8") as f:
        json.dump(report_payload, f, indent=2)
    print(f"[KoreNation] Verification JSON written → {report_json_path.name}")

    # ── Console summary ────────────────────────────────────────────────────────
    print()
    print("=" * 70)
    print(f"  SOVEREIGN BUNDLE VERIFICATION — {overall}")
    print("=" * 70)
    for c in sorted(checks, key=lambda x: (_type_seq(x["doc_type"]), x["filename"])):
        icon = "✓" if c["status"] == "PASS" else "✗"
        sha = "SHA✓" if c["sha256_ok"] else "SHA✗"
        lck = "LICK✓" if c["lick_ok"] else "LICK✗"
        print(f"  {icon} [{c['doc_type']:<26}] {sha} {lck}  {c['filename'][:55]}")
    print("=" * 70)
    print(f"  {n_pass}/{len(checks)} documents passed — Verification ID: {cert_id}")
    print("=" * 70)


if __name__ == "__main__":
    generate_verification_report()
